# Batch Execution and Managing `clearBatch` in JDBC

When writing thousands of records to a database, looping `executeUpdate()` row by row can create many round trips between the Java application and the database. JDBC **batch processing** lets you group update commands or parameter sets and send them for the driver to execute via `executeBatch()` or `executeLargeBatch()`.

However, a batch has **two different states to manage**: *the pending command list in the `Statement`* and *the changes already executed within the database transaction*. `clearBatch()` only clears the list of **unsent** commands. It does not replace `rollback()` and does not undo SQL statements that have already run.

This lesson belongs to the **Batch Processing** chapter of the JDBC module. The goal is to execute batches properly with `PreparedStatement`, understand exactly when to use `clearBatch()`, handle `BatchUpdateException`, and manage commit/rollback, chunking, and performance in a controlled manner.

## 1. Lifecycle of a JDBC Batch

For multiple SQL commands sharing the same structure, we typically use:

1. `connection.prepareStatement(sql)`: prepares the SQL statement with `?` placeholders.
2. `ps.setXxx(index, value)`: binds parameters for one record.
3. `ps.addBatch()`: adds **one parameter set** to the batch list.
4. Repeat steps 2–3 for subsequent records.
5. `ps.executeBatch()`: sends the list to the driver for execution; receives the result array.
6. `connection.commit()` or `connection.rollback()`: ends the transaction based on the outcome of the **entire business operation**.

```text
PreparedStatement                         Database
       |                                      |
setXxx(...)                                 |
addBatch()  ---> [parameter set #1]           |
setXxx(...)                                 |
addBatch()  ---> [#1, #2]                    |
setXxx(...)                                 |
addBatch()  ---> [#1, #2, #3]                |
       |                                      |
executeBatch() ----------------------------> | execute commands
       | <------------------------------- int[] updateCounts
       |                                      |
connection.commit() ----------------------> | confirm transaction
       |
```

**`addBatch()` does not mean SQL execution or commit.** When only `addBatch()` is called, commands sit in a queue managed by the `Statement`/driver. Even though the driver may have internal optimization strategies, the application must never assume an `addBatch()` operation has already been applied to the table.

**`executeBatch()` differs from `commit()`**: the former requests batch execution, while the latter confirms the transaction when `autoCommit=false`. Successful execution does not prove the data has been committed.

## 2. How `Statement` and `PreparedStatement` Differ in Adding Commands

JDBC supports two common batch forms:

| API | How commands are added | Suitable for |
|---|---|---|
| `Statement.addBatch(String sql)` | Adds a complete SQL string to the batch | A group of update commands with fixed, differing SQL structures |
| `PreparedStatement.addBatch()` | Records the current parameter set for the prepared SQL | Many rows using **the same SQL structure** |
| `Statement.executeBatch()` / `PreparedStatement.executeBatch()` | Executes pending entries and returns `int[]` | Both statement types |
| `Statement.executeLargeBatch()` | Executes batch and returns `long[]` | When affected row counts may exceed `int` range and driver supports it |
| `Statement.clearBatch()` | Removes pending entries | Discarding an unexecuted batch |
| `PreparedStatement.clearParameters()` | Clears currently bound parameter values | Resetting **current parameters**, not the already queued batch |

For `PreparedStatement`, write:

```java
String sql = "INSERT INTO product_tags(product_id, tag) VALUES (?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 1001L);
    ps.setString(2, "java");
    ps.addBatch(); // first parameter set

    ps.setLong(1, 1002L);
    ps.setString(2, "jdbc");
    ps.addBatch(); // second parameter set

    int[] counts = ps.executeBatch();
}
```

`PreparedStatement` is better suited when input comes from users because parameters are passed via `setXxx(...)`, avoiding manual string concatenation into SQL. Using `Statement.addBatch("INSERT ... " + userInput)` both invites data formatting bugs and introduces SQL injection risks if data is not handled properly.

Batching is normally meant for SQL statements returning **affected row counts**, such as `INSERT`, `UPDATE`, and `DELETE`. Do not add `SELECT` statements returning a `ResultSet` to a batch expecting a list of result sets. Drivers may reject operations that yield a `ResultSet` inside a batch.

## 3. What Does `clearBatch()` Actually Clear?

`clearBatch()` is a method on `java.sql.Statement`, inherited by `PreparedStatement`. It **clears commands/parameter sets pending execution in that statement's batch**. It sends no new SQL and makes no change to the transaction on the connection.

Example:

```java
String sql = "UPDATE products SET price = ? WHERE id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setBigDecimal(1, new java.math.BigDecimal("120.00"));
    ps.setLong(2, 10L);
    ps.addBatch();                // Intended to update product 10

    ps.setBigDecimal(1, new java.math.BigDecimal("150.00"));
    ps.setLong(2, 11L);
    ps.addBatch();                // Intended to update product 11

    ps.clearBatch();              // Discards both UNEXECUTED entries

    ps.setBigDecimal(1, new java.math.BigDecimal("175.00"));
    ps.setLong(2, 12L);
    ps.addBatch();                // Only the new entry enters the batch

    int[] counts = ps.executeBatch();
    // This batch only requests updating product 12.
}
```

If the first two entries have not been passed to `executeBatch()`, `clearBatch()` prevents them from running on the next execute call. **It does not undo changes from previously executed batches.**

### Distinguishing `clearBatch()`, `clearParameters()`, and `rollback()`

| Operation | Scope of effect | Undoes already executed SQL? |
|---|---|---|
| `ps.clearBatch()` | The statement's **unexecuted** batch entry list | **No** |
| `ps.clearParameters()` | Parameters currently bound on `PreparedStatement` | **No** |
| `connection.rollback()` | **Uncommitted** changes in the connection's transaction, if DB supports transactions | **Yes**, within transaction scope |
| `connection.rollback(savepoint)` | Changes after a valid savepoint | **Yes**, for the portion of the transaction after the marker |
| `connection.commit()` | Confirms the current transaction | No; this operation finalizes changes |

Example:

```java
ps.setLong(1, 100L);
ps.setString(2, "ACTIVE");
ps.addBatch();

ps.clearParameters();  // Does not remove the entry already added with addBatch().

ps.setLong(1, 101L);
ps.setString(2, "INACTIVE");
ps.addBatch();

ps.clearBatch();       // Removes both queued parameter sets.
```

`clearParameters()` is especially useful when a statement's parameters vary conditionally, preventing accidental reuse of a stale parameter. However, it does not replace **explicitly binding all required parameters** for each entry.

### When Should You Call `clearBatch()`?

- When you have queued several entries and **decide to cancel the batch before executing**, such as when business validation detects that the entire batch is no longer valid.
- When you want to **build a fresh batch from scratch on the same statement**, discarding entries that were added but not yet run.
- When code intends to **reuse a statement after an abnormal situation** and needs to discard remaining pending batch items before starting a new pass; however, you must also check both the transaction state and prior execution results.

**After `executeBatch()`, the batch list is reset to empty per the JDBC contract.** Thus, in a normal chunked loop you do not need to call `clearBatch()` after every successful execution. Nor should `clearBatch()` be treated as a transaction recovery measure after `BatchUpdateException`: commands may already have run on the DB; you must handle rollback and connection state.

If a batch has failed and the outcome is unclear, the cleanest approach is usually to **roll back, close the statement/connection for that attempt, and start a fresh transaction** if retries are permitted—rather than just calling `clearBatch()` and rerunning on the same transaction.

## 4. Preparing the Example: Importing Multiple Orders

Use a simple relational table:

```sql
CREATE TABLE order_imports (
    order_id     BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    amount       DECIMAL(18, 2) NOT NULL,
    status       VARCHAR(20) NOT NULL
);
```

Each record has a unique `order_id`; inserting a duplicate key will fail on a DBMS with primary key constraints. In Java, we represent a row to import with a data class:

```java
import java.math.BigDecimal;

public final class OrderImport {
    private final long orderId;
    private final long customerId;
    private final BigDecimal amount;

    public OrderImport(long orderId, long customerId, BigDecimal amount) {
        if (amount == null || amount.signum() < 0) {
            throw new IllegalArgumentException("Invalid amount");
        }
        this.orderId = orderId;
        this.customerId = customerId;
        this.amount = amount;
    }

    public long getOrderId() {
        return orderId;
    }

    public long getCustomerId() {
        return customerId;
    }

    public BigDecimal getAmount() {
        return amount;
    }
}
```

When importing many rows, we choose `PreparedStatement` because every row uses the same SQL and differs only in parameter data.

## 5. Complete Example: `executeBatch()`, Chunking, and Transactions

To avoid holding tens of thousands of parameter sets in driver memory, the example below **executes every 250 rows** and then continues adding the next chunk. The entire import remains inside **one transaction**: committing only when all chunks succeed.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;

public final class OrderBatchImporter {
    private static final int CHUNK_SIZE = 250;

    private OrderBatchImporter() {
    }

    public static void importAll(
            DataSource dataSource, List<OrderImport> orders)
            throws SQLException {

        if (dataSource == null || orders == null) {
            throw new IllegalArgumentException("Missing import data");
        }

        String sql = "INSERT INTO order_imports " +
                "(order_id, customer_id, amount, status) " +
                "VALUES (?, ?, ?, ?)";

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try (PreparedStatement ps = connection.prepareStatement(sql)) {
                int pending = 0;

                for (OrderImport order : orders) {
                    ps.setLong(1, order.getOrderId());
                    ps.setLong(2, order.getCustomerId());
                    ps.setBigDecimal(3, order.getAmount());
                    ps.setString(4, "NEW");
                    ps.addBatch();
                    pending++;

                    if (pending == CHUNK_SIZE) {
                        executeAndCheck(ps, pending);
                        pending = 0;
                    }
                }

                if (pending > 0) {
                    executeAndCheck(ps, pending);
                }

                // ONLY commit if every chunk completed validly.
                connection.commit();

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

    private static void executeAndCheck(
            PreparedStatement ps, int expectedCommands)
            throws SQLException {

        int[] counts = ps.executeBatch();
        if (counts.length != expectedCommands) {
            throw new SQLException(
                    "Unexpected batch result count");
        }

        for (int count : counts) {
            if (count == Statement.EXECUTE_FAILED || count == 0) {
                throw new SQLException(
                        "An INSERT command wrote no rows");
            }
            if (count != 1 && count != Statement.SUCCESS_NO_INFO) {
                throw new SQLException(
                        "Unexpected updated row count: " + count);
            }
        }
    }
}
```

Calling from the service layer:

```java
List<OrderImport> orders = List.of(
        new OrderImport(1001L, 501L,
                new java.math.BigDecimal("125000.00")),
        new OrderImport(1002L, 502L,
                new java.math.BigDecimal("89000.00"))
);

OrderBatchImporter.importAll(dataSource, orders);
```

`List.of(...)` requires Java 9+. The `OrderImport` and `OrderBatchImporter` classes above can be placed in two corresponding Java files in the same package. `dataSource` is an object already configured by the application.

### Key Points of the Example

1. **Bind all parameters before each `addBatch()`.** With `PreparedStatement`, `addBatch()` records a parameter set for one SQL execution.
2. **`pending` counts the elements in the waiting batch.** After a successful `executeBatch()`, JDBC resets the queue; the application's counter must reset alongside it.
3. **The final remainder must be flushed.** If the list has 620 rows, there are two chunks of 250 and a final chunk of 120. Failing to call `executeBatch()` for the remainder drops 120 rows.
4. **No need for `clearBatch()` after a successful execute.** Misplacing `clearBatch()` *before* `executeBatch()` discards all pending commands.
5. **One transaction wraps all chunks.** Despite multiple `executeBatch()` calls, there is only one `commit()` at the end. If the third chunk fails, `rollback()` undoes changes from chunks one and two as well, provided the DBMS/storage engine supports transactions.
6. **An empty list creates no work.** If `orders` is empty, the loop adds/executes no batch; the transaction has no DML and completes normally.

The check requires each plain `INSERT` to write exactly one row or the driver to return `SUCCESS_NO_INFO`. That rule is **tied to this specific SQL**; do not copy it verbatim to `UPDATE` or `INSERT ... ON CONFLICT DO NOTHING`, where an update count of 0 can be a valid outcome.

### Why Not `commit()` Right After Each Chunk?

Committing per chunk keeps transactions smaller, but **changes business semantics**: if the fourth chunk fails, the three already committed chunks cannot be rolled back with the same import run. The example above chooses *all-or-nothing* for the entire list.

If business requirements accept **partial success**, you can commit per chunk, record progress, and implement a rerun/idempotency mechanism. That must be an explicit design decision, not an accidental side effect of chunking batches.

## 6. Reading the `updateCounts` Array Properly

`executeBatch()` returns `int[]`. Under the JDBC contract, elements correspond in order to the commands added to the batch. Possible values are:

| Value | Meaning |
|---|---|
| Non-negative integer (such as `0`, `1`, `5`) | Affected row count reported for that entry |
| `Statement.SUCCESS_NO_INFO` = `-2` | Command succeeded, but the driver did not provide a row count |
| `Statement.EXECUTE_FAILED` = `-3` | Command failed; typically appears in `BatchUpdateException.getUpdateCounts()` when the driver continues after an error |

Therefore, do not sum all elements in the array to calculate total rows when it contains `-2` or `-3`. Nor should `SUCCESS_NO_INFO` be interpreted as "succeeded with -2 rows."

Example aggregation helper only when row counts are **known accurately**:

```java
import java.sql.SQLException;
import java.sql.Statement;

public static long countAffectedRows(int[] counts) throws SQLException {
    long total = 0L;

    for (int count : counts) {
        if (count == Statement.SUCCESS_NO_INFO) {
            throw new SQLException(
                    "Driver did not provide exact row counts");
        }
        if (count == Statement.EXECUTE_FAILED || count < 0) {
            throw new SQLException("A batch command failed");
        }
        total += count;
    }

    return total;
}
```

If business logic only needs to know that **all SQL statements succeeded**, `SUCCESS_NO_INFO` can be accepted depending on the driver and requirements. If exact row counts are strictly required, you must verify driver capabilities and/or confirm results via keys, business codes, or appropriate verification queries.

### How Does `executeLargeBatch()` Differ?

`executeLargeBatch()` (JDBC 4.2) returns `long[]`, avoiding the `int` limit for very large update counts. Batch mechanics and transaction principles are the same, and `SUCCESS_NO_INFO` / `EXECUTE_FAILED` constants still need to be recognized when interpreting results. Actual support and practical benefits depend on the driver/DB version.

## 7. When `executeBatch()` Fails: Reading `BatchUpdateException`

A batch may contain three commands: insert order 1001, 1002, and insert 1001 again (violating the primary key). Depending on the driver/DBMS, the first few commands may already have been executed before the driver encounters the error. Hence, **a batch is not implicitly an atomic transaction**.

JDBC provides a dedicated exception:

```java
import java.sql.BatchUpdateException;
import java.sql.SQLException;
import java.sql.Statement;

public static void logBatchFailure(BatchUpdateException error) {
    int[] counts = error.getUpdateCounts();

    for (int i = 0; i < counts.length; i++) {
        int count = counts[i];
        if (count == Statement.EXECUTE_FAILED) {
            System.err.println("Element " + i + ": failed");
        } else if (count == Statement.SUCCESS_NO_INFO) {
            System.err.println("Element " + i +
                    ": succeeded, row count unknown");
        } else {
            System.err.println("Element " + i +
                    ": updated " + count + " rows");
        }
    }

    for (SQLException next = error; next != null;
         next = next.getNextException()) {
        System.err.println("SQLState=" + next.getSQLState() +
                ", vendorCode=" + next.getErrorCode() +
                ", message=" + next.getMessage());
    }
}
```

A driver may choose one of two behaviors when a batch element fails:

- **Stop at the failing element:** the array in `BatchUpdateException` may contain only results of commands processed before the error.
- **Continue after error:** the array may contain results corresponding to all elements, marking failed elements with `Statement.EXECUTE_FAILED`.

Even with `updateCounts`, those counts reflect execution progress/update reporting and **do not confirm the transaction committed**. On PostgreSQL, for example, an SQL error inside a transaction puts the transaction into an aborted state, requiring a rollback before continuing.

When *all-or-nothing* is required, the typical handling steps are:

1. Catch `BatchUpdateException` (a kind of `SQLException`) and capture `SQLState`, vendor error code, and `updateCounts` for diagnostics.
2. **Roll back the entire transaction**; preserve the original exception if rollback also fails.
3. Close/discard the current statement/connection according to pool rules.
4. Retry **the entire operation** only after verifying the error is retryable, the prior transaction did not commit, and the business operation is safe to rerun.

Example inside a `catch` block:

```java
catch (BatchUpdateException batchFailure) {
    logBatchFailure(batchFailure);

    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        batchFailure.addSuppressed(rollbackFailure);
    }

    throw batchFailure;
}
```

This is an illustrative `catch` branch that must reside inside a method having `connection` and a matching `try` block. In the complete code in Section 5, `catch (SQLException | RuntimeException)` already performs rollback for `BatchUpdateException` as well; there is no need for a second rollback.

**`clearBatch()` after an error is not enough to clean up data**: it only acts on the unexecuted queue and does not revert rows already inserted or updated back to their pre-transaction state. `rollback()` is what undoes uncommitted transaction changes.

## 8. Clear Illustration: `clearBatch()` Before vs. After `executeBatch()`

Suppose table `products(id, price)` already has data.

**Scenario A — deciding to discard a batch before sending:**

```java
try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE products SET price = ? WHERE id = ?")) {

    ps.setBigDecimal(1, new java.math.BigDecimal("100.00"));
    ps.setLong(2, 1L);
    ps.addBatch();

    ps.setBigDecimal(1, new java.math.BigDecimal("200.00"));
    ps.setLong(2, 2L);
    ps.addBatch();

    // Discard both unexecuted commands.
    ps.clearBatch();

    // Neither UPDATE from the two discarded entries runs.
}
```

**Scenario B — batch already ran and needs undoing:**

```java
connection.setAutoCommit(false);

try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE products SET price = price + ? WHERE id = ?")) {

    ps.setBigDecimal(1, new java.math.BigDecimal("10.00"));
    ps.setLong(2, 1L);
    ps.addBatch();

    ps.executeBatch();    // SQL has been requested to execute.

    ps.clearBatch();      // Does NOT undo the new price of product 1.
    connection.rollback(); // Undoes the uncommitted change.
}
```

Snippet B illustrates a successful flow on a transactional DB. In production code, wrap transactions in `try/catch/finally` or `try-with-resources` to roll back whenever any step fails; do not copy this short snippet as a complete error-handling pattern.

**Scenario C — clearing the batch to rebuild the list before executing:**

```java
ps.addBatch();   // Entry 1 already has parameters set.
ps.addBatch();   // Entry 2 already has parameters set.

if (!isImportStillAllowed()) {
    ps.clearBatch();
    // Can choose not to run SQL or queue a different batch.
}
```

Snippet C is pseudocode explaining a pre-execution decision; in real `PreparedStatement` code, bind the proper parameters before each `addBatch()`. `isImportStillAllowed()` represents an application-provided business check.

Once `executeBatch()` has succeeded, the old list has already been reset. Adding new entries with `addBatch()` forms a new batch group; calling `clearBatch()` at that point affects only **the new unexecuted group**.

## 9. Optimal Batch Chunking Without Breaking Transactions

Batches that are too small cause too many DB round trips; batches that are too large increase memory, internal SQL length, lock hold times, and error-handling cost. Choosing a size is a **measurement problem**, with no universally right number.

Variables to evaluate:

- **Driver characteristics:** some drivers offer *rewrite batched statements* settings or multi-value `INSERT` optimizations; others send commands sequentially. Never assume all drivers pack every batch into one network trip.
- **DBMS limits:** limits on parameters per statement, packet size, SQL length, statement timeout, or transaction size can differ.
- **Record size:** rows containing large JSON/text payloads have different costs than rows with a few integers.
- **Indexes, triggers, FKs:** batch inserts may still maintain indexes, fire triggers, and check constraints per row.
- **Transaction:** multiple `executeBatch()` calls in one transaction give all-or-nothing, but large transactions can hold locks, grow WAL/redo logs, and strain resources.
- **Feedback granularity:** needing to know exactly which row failed requires extra diagnostics; large batches can complicate recovery.

You can start testing with 100, 250, or 500 entries per chunk and measure throughput, p95 latency, network trips, memory usage, lock duration, and failure rate on a realistic system. These are **benchmark starting values**, not a JDBC standard.

**Remember to separate "chunk" and "transaction":**

```text
One transaction for the entire import
  chunk 1: addBatch * 250 -> executeBatch()
  chunk 2: addBatch * 250 -> executeBatch()
  chunk 3: addBatch * 120 -> executeBatch()
  -------------------------------------------------
  commit() once when all 620 rows succeed

If chunk 3 fails: rollback() -> uncommitted changes
from chunks 1, 2, and 3 are all undone.
```

If you need to process millions of records and cannot keep a very long transaction open, consider an **each-chunk-with-checkpoint** import design. In that case, you must explicitly model partial success states, batch IDs, resume mechanisms, and idempotency; atomicity across the whole import file is no longer preserved.

## 10. Common Mistakes With `clearBatch` and Batch Execution

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `clearBatch()` right before `executeBatch()` thinking it "frees memory" | Clears the very entries about to be sent | Only clear when you genuinely want to **discard** unexecuted entries |
| Thinking `clearBatch()` undoes already executed SQL | Data has already changed in DB and may be committed | Use `rollback()` if changes belong to an uncommitted transaction |
| Confusing `clearParameters()` with `clearBatch()` | Old batch remains or new parameters go missing | Pick the API matching the state you want to clear |
| Forgetting to flush the remainder | Rows short of a full final chunk never execute | If `pending > 0`, call `executeBatch()` |
| Not setting `autoCommit(false)` when all-or-nothing is needed | Batch may partially succeed and commit | Manage an outer transaction wrapping the whole batch |
| Assuming `updateCounts` contains only positive numbers | Misreads `SUCCESS_NO_INFO` and `EXECUTE_FAILED` | Check both JDBC constants and interpret accurately |
| Retrying only failed commands after a batch error | Data may be duplicated or left inconsistent | Roll back and evaluate retrying the entire business operation |
| Committing after every chunk when the whole import must succeed | Already committed chunks cannot be rolled back | Wrap all chunks in one transaction |
| Not closing statement/connection | Resource leaks, locks held open | Use `try-with-resources` and explicit transaction termination |
| Batching `SELECT` queries expecting result sets | Driver may reject because batching returns no `ResultSet` | Use `executeQuery` separately; do not mix `SELECT` in DML batches |
| Treating `addBatch()` as saved data | Returns success before SQL executes | Wait for `executeBatch()`, verify results, then commit |
| Relying on the batch list after an error as DB state | Unknown which commands ran or committed | Use `BatchUpdateException` for diagnostics and transactions to decide outcome |

## 11. Capturing Generated Keys and Retries: Advanced Notes

### 11.1. Generated Keys

If a table uses auto-increment keys, JDBC provides `Statement.RETURN_GENERATED_KEYS` and `getGeneratedKeys()`. Whether all keys are returned accurately in a batch, as well as their order and completeness, **depends on the driver/DBMS**, especially when rewrite mode is enabled. Before designing ID mapping by batch element order, verify behavior on the exact driver version in use.

Another option is for the application to generate stable identifiers or fetch IDs via a verified DB mechanism, provided it meets architectural and deduplication requirements.

### 11.2. Retrying on Error

In cases such as deadlocks or serialization failures, it is sometimes possible to retry the entire transaction **after confirming the previous transaction was aborted** and business data is safe to replay. Never retry blindly when `commit()` reports a network error because the previous attempt **may already have committed**. For large imports, a unique `import_id` and result-checking logic help avoid duplicate inserts.

### 11.3. Different SQL Statements in One Batch

`Statement.addBatch(String sql)` allows adding different update statements, but mixing multiple SQL shapes in one batch can reduce optimization benefits and make results harder to interpret. For operations with different structures belonging to the same business action, you can use **multiple `PreparedStatement` objects, each with its own batch**, and place all of them in a single `Connection`/transaction when appropriate. Do not confuse a batch with a transaction: one transaction can span multiple statements and batches.

## 12. Testing Against a Real Driver and Database

A test suite should verify both **the batch queue** and **transaction state**.

1. **Successful execution:** add 3 parameter sets then call `executeBatch()`. Verify the `updateCounts` array and row count after `commit()`.
2. **`clearBatch()` before execute:** add 3 entries, call `clearBatch()`, add 1 new entry, and execute. Only the new entry runs.
3. **`clearParameters()`:** add the first parameter set to the batch, call `clearParameters()`, bind a new set, and add it. Both added entries remain in the queue.
4. **Multiple chunks:** import 620 rows with chunk size 250. Confirm 620 rows are committed without dropping the remainder.
5. **Failure in the final chunk:** cause a duplicate key at row 600 using one transaction for the entire import. Verify after rollback that none of the rows from earlier chunks remain.
6. **Row counting:** test with a driver that may return `SUCCESS_NO_INFO`; validation logic must not treat `-2` as an error or a negative row count.
7. **Batch update matching 0 rows:** test an `UPDATE` with a non-existent ID to verify 0 rows can be a valid outcome depending on business rules.
8. **Rollback failure:** simulate an `SQLException` during rollback; ensure the original exception is preserved with the rollback failure attached as suppressed.
9. **Auto-commit and partial success:** in an isolated test environment, contrast `autoCommit=true` with `false`. Never assume the driver will roll back the whole batch in auto-commit mode.
10. **Performance:** run the same dataset at different chunk sizes, measure end-to-end time, and verify data accuracy/consistency rather than optimizing solely by API call count.

Record the **DBMS**, **JDBC driver version**, **batch/rewrite settings**, **autoCommit**, **chunk size**, **exact SQL**, and **query results after commit/rollback** for comparison. A test that only checks `executeBatch()` does not throw an exception is insufficient to prove business data correctness.

## 13. Pre-Production Batch Checklist

- Have you clearly distinguished `addBatch()`, `executeBatch()`, `clearBatch()`, `clearParameters()`, and `rollback()`?
- Did you choose parameterized `PreparedStatement` when many rows share the same SQL structure?
- Have you decided whether **one batch is part of a transaction** or the entire import is one transaction?
- Do you flush the final remainder and choose a reasonable chunk size?
- Do you check `updateCounts` and `BatchUpdateException` handling `SUCCESS_NO_INFO` / `EXECUTE_FAILED`?
- On error, do you roll back uncommitted changes and close resources cleanly?
- If retries are needed, do you ensure the previous attempt did not commit and prevent duplicate processing?
- Have you measured throughput/latency and verified behavior on the real driver and DBMS?

## Key Takeaways

- **`addBatch()`** queues a statement or parameter set in the statement's queue.
- **`executeBatch()`** requests execution of the queue and returns a row-count array; after the call, the batch list is reset per the JDBC contract.
- **`clearBatch()`** discards **unexecuted** entries; it does not undo written data.
- **`clearParameters()`** clears only currently bound parameters, not parameter sets already added to the batch.
- **`rollback()`** undoes **uncommitted** changes in the connection's transaction.
- **`BatchUpdateException`** can show what the driver processed; all-or-nothing behavior still requires an explicit transaction.
- **Chunking optimizes memory/performance; splitting transactions changes business atomicity.**

Understanding execution timing and the role of `clearBatch()` helps JDBC applications import data in bulk effectively, avoiding dropped commands and never confusing clearing a queue with rolling back a transaction.
