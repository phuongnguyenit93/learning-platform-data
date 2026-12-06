# When Should You Group Multiple Operations Into a Batch in JDBC?

When working with a relational database through **JDBC (Java Database Connectivity)**, an application often needs to execute many statements with the same structure: importing thousands of products, recording events, updating inventory quantities, or synchronizing a list of records. Executing each statement individually is simple, but it can generate many round trips between the application and the database.

**Batch processing** lets you group multiple statement executions together and then pass that group to the JDBC driver for processing via the **executeBatch()** method. This approach can improve performance when the volume of operations is large enough and each operation does not need its result read immediately.

This lesson focuses on the practical questions: **when should you use a batch, when should you not, how do you choose a batch size, and what should you keep in mind regarding errors and transactions?**

## 1. Why Consider Batch Processing

Suppose a system needs to update inventory for 5,000 product SKUs. The row-by-row execution approach is:

~~~java
String sql = "UPDATE inventory SET quantity = quantity + ? WHERE sku = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    for (StockAdjustment item : adjustments) {
        statement.setInt(1, item.getDelta());
        statement.setString(2, item.getSku());
        statement.executeUpdate(); // Executes after each bind
    }
}
~~~

This snippet assumes the `connection` variable and the `adjustments` list already exist. With this approach, there are 5,000 `executeUpdate()` calls. Each call can incur communication overhead as well as processing overhead in the driver and the database. Network overhead is especially significant if the application and database are on different machines or in different network zones.

With a batch, the application adds each parameter set to the batch and then calls `executeBatch()`:

~~~java
String sql = "UPDATE inventory SET quantity = quantity + ? WHERE sku = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    for (StockAdjustment item : adjustments) {
        statement.setInt(1, item.getDelta());
        statement.setString(2, item.getSku());
        statement.addBatch();       // Adds the parameter set to the batch
    }
    int[] updateCounts = statement.executeBatch();
}
~~~

These updates share the same **SQL structure**, differing only in their `delta` and `sku` values. The JDBC driver receives the parameter sets to process as a batch; depending on the driver and database, this can reduce overhead compared to many individual calls.

**Note:** A batch does not guarantee exactly *one* network round trip or a single SQL statement. The driver may send each operation individually or optimize/combine them in its own way. Therefore, you should benchmark performance with your actual driver and database management system.

## 2. Cases Where You Should Use a Batch

A batch is usually appropriate when operations have **the same structure, independent outputs, and a sufficiently large count**.

| Scenario | Why is a batch useful? | Example |
| --- | --- | --- |
| Bulk data import | Many rows follow the same INSERT template, without needing immediate results per row. | Importing 20,000 validated products from a CSV. |
| Updating many records | Same UPDATE template, changing parameters per record. | Adjusting inventory for 2,000 SKUs. |
| Recording business events | Writing many events under one schema. | Persisting 1,000 shipping events from a queue. |
| Periodic data synchronization | Large volume that can be processed in chunks. | Synchronizing order statuses. |
| Bulk deletion by key | Same `DELETE WHERE id = ?` template. | Cleaning up expired records by a list of IDs. |

Several signs indicate that a batch is a sensible choice:

1. **Many similar operations:** The SQL stays the same; only the parameter sets bound to the question marks (`?`) change.
2. **No per-operation result needed immediately:** The application can wait until the batch finishes before checking the affected row counts.
3. **Significant repeated overhead:** Many JDBC calls or network latency account for a substantial portion of processing time.
4. **Errors can be managed as a group:** The application has already defined how to rollback, skip, fix, or retry when part of a batch fails.
5. **Clear resource bounds:** Each batch keeps memory usage, locks, and execution time under control.

**Example:** A job importing 50,000 rows might test batches of 100, 500, or 1,000 rows. The goal is to balance execution time, database load, and error recovery capability—not always to pick the largest batch.

## 3. When Should You Not Group Into a Batch?

A batch is not the right fit for every kind of workload:

- **Only one or a few operations:** The overhead of organizing a batch may bring no clear benefit.
- **Each step depends on the previous step's result:** For example, needing the generated ID of a newly created record to decide the next statement. Some drivers support generated keys with batches, but you should not assume every driver returns keys in the way and order the application expects.
- **Queries that need to read data immediately:** `executeBatch()` is mainly meant for statements that do not return a `ResultSet`; do not use it to bundle multiple `SELECT` statements expecting multiple `ResultSet` objects in the usual way.
- **Operations with different business logic:** If each operation needs its own processing branch or validation, batching can make error analysis harder.
- **A single SQL statement can handle the entire set of records:** For example, an `UPDATE` with a shared `WHERE` clause can be more efficient and clearer than updating each ID individually in a batch.
- **Long transactions cause problems:** An overly large batch can hold locks for a long time, grow the transaction log, consume memory, or contend with other transactions.

Do not batch operations simply because there is a loop. Identify whether **the bottleneck is the number of database interactions or the SQL statement itself**. If one set-based SQL statement handles the data well enough, consider that SQL statement first.

## 4. `Statement` or `PreparedStatement` for Batch Processing?

JDBC supports batching through both `Statement` and `PreparedStatement`:

| Criterion | `Statement` | `PreparedStatement` |
| --- | --- | --- |
| Adding operations | `addBatch(sql)` | Bind using `setXxx(...)`, then call no-arg `addBatch()`. |
| Statement structure | Can add different SQL strings. | One SQL structure, many parameter sets. |
| Passing varying data | Developer constructs the SQL string. | Bind values via `?` placeholders. |
| External input | Risk of SQL injection if strings are concatenated directly. | Separates values from SQL syntax at bindable positions. |
| Common use case | Static, predefined SQL statements. | Many `INSERT`, `UPDATE`, `DELETE` operations following one template. |

Example of batching with `Statement` using **fixed** SQL statements:

~~~java
try (Statement statement = connection.createStatement()) {
    statement.addBatch(
            "DELETE FROM session_tokens WHERE expires_at < CURRENT_TIMESTAMP");
    statement.addBatch(
            "DELETE FROM temporary_exports WHERE expires_at < CURRENT_TIMESTAMP");
    int[] counts = statement.executeBatch();
}
~~~

For data that varies by user or by record, **prefer `PreparedStatement`**. Placeholders only represent *values* at syntactically valid SQL positions: you cannot use `?` to replace table names, column names, or keywords.

## 5. Batch Workflow With `PreparedStatement`

~~~mermaid
flowchart TD
    A[Prepare SQL with ?] --> B[Create PreparedStatement]
    B --> C[Bind parameters for one record]
    C --> D[addBatch]
    D --> E{Batch size reached?}
    E -- Yes --> F[executeBatch]
    F --> G{More data?}
    G -- Yes --> C
    G -- No --> I[Check results and commit]
    E -- No --> H{More data?}
    H -- Yes --> C
    H -- No --> J[executeBatch final batch]
    J --> I
~~~

Key methods:

- **`setXxx(index, value)`:** Binds a parameter to a `?` position, with 1-based indexing.
- **`addBatch()`:** Adds the bound parameter set to the pending batch.
- **`executeBatch()`:** Executes the batch and returns an `int[]` array representing the result of each operation.
- **`clearBatch()`:** Discards pending operations if the application decides to cancel the batch.
- **`executeLargeBatch()`:** Variant returning `long[]` (JDBC 4.2), useful when row counts can exceed `int` limits; verify driver support.

When reusing a `PreparedStatement`, parameter values can remain from the previous bind. Therefore, **always bind all parameters for every record** before calling `addBatch()`, even when some values happen to be the same.

## 6. Complete Example: Updating Inventory in Batches

The following Java snippet updates inventory increments/decrements, groups up to `batchSize` operations per `executeBatch()` call, and uses a transaction so the entire run can be rolled back on error. `DataSource` is preconfigured by the application; the example assumes an `inventory` table with `sku` and `quantity` columns.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;
import javax.sql.DataSource;

public final class InventoryBatchWriter {
    private static final String SQL =
            "UPDATE inventory SET quantity = quantity + ? WHERE sku = ?";

    public static void apply(
            DataSource dataSource,
            List<StockAdjustment> adjustments,
            int batchSize) throws SQLException {

        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be greater than 0");
        }
        if (adjustments == null) {
            throw new IllegalArgumentException("adjustments must not be null");
        }
        if (adjustments.isEmpty()) {
            return;
        }

        try (Connection connection = dataSource.getConnection()) {
            boolean previousAutoCommit = connection.getAutoCommit();
            connection.setAutoCommit(false);

            try (PreparedStatement statement = connection.prepareStatement(SQL)) {
                int queued = 0;

                for (StockAdjustment item : adjustments) {
                    statement.setInt(1, item.getDelta());
                    statement.setString(2, item.getSku());
                    statement.addBatch();
                    queued++;

                    if (queued == batchSize) {
                        checkCounts(statement.executeBatch());
                        queued = 0;
                    }
                }

                // Do not miss the final batch when the element count is not divisible by batchSize.
                if (queued > 0) {
                    checkCounts(statement.executeBatch());
                }

                connection.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            } finally {
                connection.setAutoCommit(previousAutoCommit);
            }
        }
    }

    private static void checkCounts(int[] counts) throws SQLException {
        for (int count : counts) {
            if (count == Statement.EXECUTE_FAILED) {
                throw new SQLException("An operation in the batch failed");
            }
        }
    }

    public static final class StockAdjustment {
        private final String sku;
        private final int delta;

        public StockAdjustment(String sku, int delta) {
            this.sku = sku;
            this.delta = delta;
        }

        public String getSku() {
            return sku;
        }

        public int getDelta() {
            return delta;
        }
    }
}
~~~

Usage example:

~~~java
List<InventoryBatchWriter.StockAdjustment> items =
        java.util.Arrays.asList(
                new InventoryBatchWriter.StockAdjustment("SKU-101", 5),
                new InventoryBatchWriter.StockAdjustment("SKU-102", -2),
                new InventoryBatchWriter.StockAdjustment("SKU-103", 8));

InventoryBatchWriter.apply(dataSource, items, 2);
~~~

With three operations and `batchSize = 2`, the code calls `executeBatch()` **twice**: the first batch has two operations, the second has one operation, and only then does it call `commit()`. This example distinguishes **batch size** from **transaction scope**: both JDBC batches still belong to the same transaction because they share the same `Connection` with `autoCommit = false`.

`checkCounts()` only detects the `EXECUTE_FAILED` code; it does not require the updated row count to equal 1. If every `sku` must exist, the application must add a business rule to handle a 0-row update result. If the driver returns `SUCCESS_NO_INFO`, an exact row count cannot be inferred from that result.

This transaction example assumes the database and table **support transactions and rollback** for these `UPDATE` statements. Restoring `autoCommit` in `finally` returns the configuration to its previous state when the connection is closed or returned to the pool.

## 7. Transaction and Batch Are Two Different Concepts

Batching relates to **how execution calls are grouped**; a transaction relates to **the scope of committing or rolling back data changes**.

| Execution approach | What happens on a mid-way error? | Suitable when |
| --- | --- | --- |
| Multiple separate statements, auto-commit on | Statements already committed are usually not rolled back with a later one. | Simple tasks where each statement is independent. |
| Batch, auto-commit on | Does not automatically roll back all succeeded operations; behavior depends on driver/DB. | Partial success is acceptable and a retry mechanism exists. |
| Batch inside one transaction | Changes can be rolled back if the DB supports it. | Requires **all-or-nothing** semantics. |
| Multiple batches, commit after each batch | Committed batches represent partial progress; a failure in a later batch does not undo earlier ones. | Very large imports with a safe resume mechanism. |

If business logic requires **all-or-nothing**, you can run multiple small batches within **one transaction** and commit once at the end as shown above. However, an overly large transaction can increase lock duration and recovery overhead.

If a synchronization job can be divided into independent batches, another strategy is to **commit after each batch**, record progress, and resume from the failed batch. In that case, you need mechanisms to prevent duplicate writes on rerun: unique keys, idempotency keys, or conditional updates suited to the business rules.

**Important:** `addBatch()` does not auto-commit; `executeBatch()` also does not create a transaction boundary independent of the `Connection` settings.

## 8. What If Part of a Batch Fails?

When an error occurs during batch execution, JDBC may throw **`BatchUpdateException`**, a subclass of `SQLException`. The exception may provide a result array via `getUpdateCounts()` (or `getLargeUpdateCounts()` for `long[]`):

~~~java
try {
    int[] counts = statement.executeBatch();
    // Inspect counts if per-statement statistics are needed.
} catch (java.sql.BatchUpdateException e) {
    int[] partialCounts = e.getUpdateCounts();
    System.err.println("Number of results received: " + partialCounts.length);
    throw e; // Let the transaction management layer decide on rollback.
}
~~~

| Element value | Meaning |
| --- | --- |
| Non-negative integer | Number of affected rows reported by the driver for the corresponding operation. |
| `Statement.SUCCESS_NO_INFO` (-2) | Succeeded, but the exact affected row count is unknown or not returned. |
| `Statement.EXECUTE_FAILED` (-3) | Operation failed; may appear when the driver continues after an error. |

After one statement fails, the driver **may stop immediately or continue with the remaining statements**. Therefore, the array from the exception may be shorter than the number of operations in the batch or contain `EXECUTE_FAILED` codes. You must never assume all operations before the error were committed or all operations after the error did not run.

A typical handling strategy is:

1. **Rollback the transaction** if the entire unit of work must succeed together and the database supports rollback.
2. **Log the necessary diagnostic details** (operation type, batch position, `SQLState`, error code), avoiding logging sensitive data verbatim.
3. **Classify the error:** Unique key violations or invalid data require fixing the input; connection errors or deadlocks may warrant retrying according to policy.
4. **Retry safely:** Determine commit state and ensure operations are safe to repeat, avoiding double-incrementing inventory or recording events twice.

Do not treat `executeBatch()` throwing an exception as proof that all changes were automatically undone; the application must manage the transaction properly.

## 9. How Do You Choose a Batch Size?

There is no single optimal `batchSize` for every application. Batches that are too small lose the benefit of reducing calls; batches that are too large increase memory usage, execution time, database load, and error recovery cost.

| Size | Potential advantages | Trade-offs to watch |
| --- | --- | --- |
| Small, e.g., 20–100 | Easier error control, less data buffered in memory. | More `executeBatch()` calls. |
| Medium, e.g., 200–1,000 | Reasonable starting point for benchmarking. | Must check actual driver/DB limits. |
| Large, several thousand or more | May further reduce overhead on some systems. | Risk of timeouts, packet/parameter limits, long locks, high memory usage. |

These ranges are only **experimental starting values**, not a JDBC standard. Benchmark with data and an environment close to production:

- Test multiple `batchSize` values and measure total duration, throughput (records/second), latency, CPU, and memory.
- Monitor statement limits, packet sizes, parameter counts, transaction logs, and lock contention.
- Test mid-batch failures, rollbacks, retries, and recovery after process interruption.
- Observe the impact on other queries: a large batch may speed up imports while increasing latency for active user transactions.

If the data is larger than available memory, **stream or chunk reads**, build a bounded batch, execute it, and then read the next chunk. You do not need to load millions of records into a `List` at once to use JDBC batching.

## 10. Batching Is Not the Same as SQL Bulk Operations

There are three ways to process many records, chosen according to requirements:

~~~sql
-- (A) Run multiple times, one parameter set each:
INSERT INTO products (id, name) VALUES (?, ?);

-- (B) One SQL statement with multiple rows, if supported by the DB:
INSERT INTO products (id, name)
VALUES (?, ?), (?, ?), (?, ?);

-- (C) One SQL statement affecting an entire set of data:
UPDATE products SET active = FALSE WHERE expired_at < ?;
~~~

With approach (A), the application can use `PreparedStatement.addBatch()` to process multiple parameter sets for the same SQL. Approach (B) is a **multi-row insert**: one SQL statement with multiple rows, requiring the matching number of placeholders and checking DB limits; some drivers can rewrite batches into a similar form automatically. Approach (C) is **set-based SQL**: the database itself operates on the set of rows matching a condition.

If business logic can be expressed as a single set-based SQL statement, approach (C) is usually worth considering first because relational databases are optimized for set processing. Batching is especially useful when each row has different parameter values or data arrives record-by-record from the application.

## 11. Common Mistakes

| Mistake | Fix |
| --- | --- |
| Calling `executeBatch()` after **every** `addBatch()` | Execute only when the batch size is reached or data ends. |
| Not running the final batch when the element count is not divisible | After the loop, call `executeBatch()` if pending items remain. |
| Assuming a batch automatically creates an atomic transaction | Manage `autoCommit`, `commit`, and `rollback` explicitly. |
| Using a giant batch thinking it is always fastest | Bound the operation count and measure actual performance. |
| Assuming `updateCounts[i]` is always a row count | Handle `SUCCESS_NO_INFO` and `EXECUTE_FAILED`. |
| Ignoring partial execution state on error | Handle `BatchUpdateException`, transactions, and a retry strategy. |
| Concatenating user data into SQL with `Statement.addBatch(sql)` | Use `PreparedStatement` and bind parameters for variable data. |
| Retrying a batch blindly after a connection error | Check transaction state and idempotency before retrying. |
| Expecting multiple `ResultSet` objects from `executeBatch()` | Use an appropriate query mechanism when reading `SELECT` results. |
| Relying unconditionally on generated keys in batches | Verify driver/DB support and how keys map back to each record. |

## 12. Self-Check Questions

1. Why can 10,000 individual `executeUpdate()` calls be slower than grouping them into batches?
2. When should you use a single `UPDATE` affecting multiple rows instead of batching multiple `UPDATE` calls by ID?
3. How do `addBatch()` and `executeBatch()` differ?
4. If you want to roll back **all** 20 batches when the 18th batch fails, how should the transaction be structured?
5. What do `SUCCESS_NO_INFO` and `EXECUTE_FAILED` mean?
6. Why should you not choose `batchSize = 100000` just because there are 100,000 records?
7. If the connection drops after sending an inventory-increment batch, why can retrying the batch immediately cause incorrect totals?

**Remember:** You should group multiple JDBC operations into a batch when they share a similar structure, have a sufficiently large volume, and can have their results handled as a group. Batching helps reduce repeated overhead, but its effectiveness depends on the driver and database. Use `PreparedStatement`, bound the batch size, define clear transaction boundaries, handle partial results, and benchmark performance before deploying to production.
