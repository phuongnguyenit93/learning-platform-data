# Grouping SQL Statements With `Statement.addBatch`

In **JDBC**, a program may need to execute tens, hundreds, or thousands of SQL statements to import data, update statuses, or delete old records. Calling `Statement.executeUpdate(...)` separately for each statement can increase the number of times the application communicates with the database. The **`Statement.addBatch(String sql)`** API lets you queue multiple update statements into a list and then instruct the driver to execute that list with **`Statement.executeBatch()`**.

This lesson belongs to the **Batch Processing** chapter. After studying it, you should be able to explain at which step an SQL statement is queued into a batch, at which step it is executed, how to read results via `int[]`, how to manage `commit/rollback`, and when to replace `Statement` with `PreparedStatement`. All examples use standard JDBC APIs, connections from a `DataSource`, and transactions on `Connection`.

> **Distinguish immediately:** **Batching** groups statements for convenient execution and can reduce communication overhead; a **transaction** decides which group of changes is confirmed or undone. Calling `addBatch()` does not automatically create an atomic transaction.

## 1. Why Group SQL Statements Into a Batch?

Suppose an inventory system has 500 new products. Executing each statement individually would look like this:

```text
Java                              JDBC driver / DBMS
 |                                       |
 |-- INSERT product 1 ------------------>|
 |<------------------ result ------------|
 |-- INSERT product 2 ------------------>|
 |<------------------ result ------------|
 |             ...                       |
 |-- INSERT product 500 ---------------->|
 |<------------------ result ------------|
```

With `Statement.addBatch(...)`, the application prepares the list of statements before executing them:

```mermaid
flowchart LR
    A["Create Statement"] --> B["addBatch(SQL 1)"]
    B --> C["addBatch(SQL 2)"]
    C --> D["addBatch(SQL 3)"]
    D --> E["executeBatch()"]
    E --> F["Driver / DBMS executes statements"]
    F --> G["int[] updateCounts"]
    G --> H{"Valid results?"}
    H -->|Yes| I["commit() if managing transaction"]
    H -->|No or error| J["rollback() if not yet committed"]
```

**Potential benefits:**

- Reduces the number of JDBC API calls the application must make and sometimes reduces network round trips between the driver and DBMS.
- Groups multiple data operations into a trackable unit of work that can be tied to a single transaction.
- For drivers that support batch optimizations, increases throughput for bulk data imports or mass updates.

**What the API does not guarantee:** The driver may send the entire batch using an optimized mechanism, or it may execute the statements one by one; batching **does not guarantee exactly one network round trip**. Batching also does not guarantee faster execution in every scenario, does not automatically roll back all statements when one fails, and does not replace transaction checks.

## 2. Essential `Statement` APIs

| API | Meaning | When it takes effect |
|---|---|---|
| `connection.createStatement()` | Creates a `Statement` object bound to a `Connection`. | Before queuing statements. |
| `statement.addBatch(String sql)` | Adds **one SQL statement** to the pending execution list. | SQL is not executed at the time it is added. |
| `statement.executeBatch()` | Submits the added statements to execute in order; returns `int[]` of affected row counts or result codes. | When the application explicitly requests batch execution. |
| `statement.clearBatch()` | Clears the statements currently waiting in the batch that have not yet run. | When discarding the current list; **does not undo already executed data**. |
| `statement.executeLargeBatch()` | Variant returning `long[]`, useful when row counts can exceed `int` range; driver-dependent. | When executing a batch with very large update counts. |
| `connection.commit()` | Confirms the current transaction on the connection when auto-commit is disabled. | After all required results have succeeded. |
| `connection.rollback()` | Requests undoing uncommitted changes on the connection. | When business logic fails and the transaction can still be rolled back. |

In JDBC, `Statement` is suitable for **complete SQL statements** whose content is controlled by the application. The SQL string is passed directly as a `String`:

```java
Statement statement = connection.createStatement();

statement.addBatch(
        "UPDATE inventory_item SET quantity = quantity + 2 WHERE id = 101");
statement.addBatch(
        "UPDATE inventory_item SET quantity = quantity + 1 WHERE id = 102");

// Neither UPDATE statement has been sent for execution yet.
int[] results = statement.executeBatch();
```

This short snippet illustrates the mechanism; in real usage, you must close the `Statement`, handle `SQLException`, and define the transaction boundary. Executing `addBatch(...)` in insertion order **does not mean** the entire batch is an atomic transaction.

### How Does `Statement.addBatch(String)` Differ From `PreparedStatement.addBatch()`?

Both handle batches, but their signatures and data-binding approaches differ:

| | `Statement` | `PreparedStatement` |
|---|---|---|
| How to add to batch | `addBatch("UPDATE ...")`: passes a complete SQL string each time. | `setXxx(...)` to bind values, then no-arg `addBatch()`. |
| SQL shape | Can mix different SQL statements, depending on DBMS/driver capabilities. | Usually the same parameterized SQL executed with many parameter sets. |
| Data from users | Do not concatenate dynamic data directly into the SQL string. | Uses `?` placeholders for binding; prevents SQL injection and literal-escaping bugs. |
| Optimization | Depends on driver and actual SQL. | Driver often has better opportunities to reuse the parameterized statement. |
| Suitable example | A few fixed update statements defined by the program. | Inserting or updating many records received from files, APIs, or users. |

This lesson focuses on **`Statement.addBatch(String sql)`**. The final section shows how to switch to `PreparedStatement` when values vary dynamically.

## 3. Baseline Example: Inventory Table and Three Fixed `INSERT` Statements

Create the sample table in a **test database**, using syntax compatible with the running DBMS:

```sql
CREATE TABLE inventory_item (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);
```

Depending on the DBMS, `CHECK` syntax and constraint support may vary. The table creation statement **should be run separately before the batch example**: some DBMSs auto-commit DDL such as `CREATE TABLE`, so you cannot assume DDL safely resides inside the same transaction as DML statements.

The example uses three `INSERT` statements with fixed values:

```sql
INSERT INTO inventory_item (id, sku, quantity)
VALUES (101, 'PEN-BLUE', 30);

INSERT INTO inventory_item (id, sku, quantity)
VALUES (102, 'NOTE-A5', 20);

INSERT INTO inventory_item (id, sku, quantity)
VALUES (103, 'PENCIL-2B', 40);
```

All three complete statements can be added to one `Statement`. For the example to succeed meaningfully, the table must **not already contain** those `id` or `sku` values; re-running the `INSERT` statements will trigger a duplicate key constraint violation. A production example typically receives dynamic data, so `PreparedStatement` should be used rather than hardcoding literals as shown here.

## 4. Complete Pattern: `addBatch`, `executeBatch`, `commit`, and `rollback`

Assume the application has configured a `DataSource dataSource` variable. The method below creates a transaction containing only those three `INSERT` statements, checks the results, and only then commits:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

public final class StaticInventoryBatch {
    private StaticInventoryBatch() {
    }

    public static void insertSampleRows(DataSource dataSource)
            throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                try (Statement statement = connection.createStatement()) {
                    statement.addBatch(
                            "INSERT INTO inventory_item (id, sku, quantity) "
                            + "VALUES (101, 'PEN-BLUE', 30)");
                    statement.addBatch(
                            "INSERT INTO inventory_item (id, sku, quantity) "
                            + "VALUES (102, 'NOTE-A5', 20)");
                    statement.addBatch(
                            "INSERT INTO inventory_item (id, sku, quantity) "
                            + "VALUES (103, 'PENCIL-2B', 40)");

                    // Only here does the driver begin processing the three SQL statements.
                    int[] counts = statement.executeBatch();

                    if (counts.length != 3) {
                        throw new SQLException(
                                "Batch result count does not match statement count");
                    }

                    for (int index = 0; index < counts.length; index++) {
                        int count = counts[index];
                        if (count != 1
                                && count != Statement.SUCCESS_NO_INFO) {
                            throw new SQLException(
                                    "INSERT #" + (index + 1)
                                    + " produced an unexpected result: " + count);
                        }
                    }
                }

                // Confirm all three INSERTs in the same transaction.
                connection.commit();

            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    // Do not mask the original batch or commit error.
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    public static int countSampleRows(DataSource dataSource)
            throws SQLException {
        String sql = "SELECT COUNT(*) FROM inventory_item "
                   + "WHERE id BETWEEN ? AND ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, 101L);
            ps.setLong(2, 103L);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("COUNT query returned no results");
                }
                return rs.getInt(1);
            }
        }
    }
}
```

Usage example:

```java
// dataSource is configured to connect to the test database.
StaticInventoryBatch.insertSampleRows(dataSource);
int total = StaticInventoryBatch.countSampleRows(dataSource);
System.out.println("Number of records from 101 to 103: " + total); // Expected 3
```

To understand the exact meaning of each line:

1. **One connection:** All three SQL statements are added to a `Statement` created from the same `Connection`. The local JDBC transaction is bound to this connection.
2. **Disable auto-commit:** `setAutoCommit(false)` is called before sending write statements so the application controls the commit point.
3. **Queue first, run later:** The three `addBatch(String)` calls only queue statements; `executeBatch()` executes the batch and returns results.
4. **Verification:** Since the example consists of three single-row inserts, a valid result per statement is typically `1`, or `SUCCESS_NO_INFO` when the driver confirms success without returning a specific row count.
5. **Commit:** Only after verification succeeds does `connection.commit()` confirm the transaction.
6. **Rollback:** If execution or verification throws an error, the `catch` block attempts to roll back the uncommitted changes.
7. **Resource cleanup:** `try-with-resources` closes `Statement` and `Connection` even if an exception occurs; closing JDBC objects does not replace an explicit `commit/rollback`.

The `countSampleRows` call uses a new connection to inspect committed data. If reading connections use special isolation levels or a read transaction already holds an older snapshot, the observed result also depends on DBMS rules. With a fresh read transaction after commit, the example expects exactly three corresponding rows.

> **Limitation of the example:** The error handling handles commit failures by attempting a rollback. If the connection drops right during `commit()`, the system sometimes **cannot tell for sure whether the DBMS committed the transaction or not**; calling `rollback()` cannot undo an already completed commit. For critical operations, you need request identification keys, idempotency, and reconciliation before retrying.

## 5. Understanding the `int[]` Result From `executeBatch()`

According to JDBC, `Statement.executeBatch()` returns an integer array where each element reflects the result of a statement in batch order upon normal completion. You should not rely solely on `counts.length` or the sum of elements to claim how many rows were written.

| Element in `int[]` | Meaning |
|---|---|
| `0` or positive integer | Number of rows affected by the statement, as reported by the driver/DBMS. `0` can be valid for an `UPDATE` matching no rows. |
| `Statement.SUCCESS_NO_INFO` (value `-2`) | Statement executed successfully, but the driver did not determine or return a specific update count. |
| `Statement.EXECUTE_FAILED` (value `-3`) | Statement failed; may appear in the array when the driver continues executing subsequent statements after an error. |
| Array shorter than added statements (on error) | The driver may have stopped processing at a failing statement; inspect `BatchUpdateException`. |

**Do not interpret `SUCCESS_NO_INFO` as "zero rows updated."** It indicates success without a specific row count.

For example, if a batch contains:

```sql
UPDATE inventory_item SET quantity = quantity + 2 WHERE id = 101;
UPDATE inventory_item SET quantity = quantity + 2 WHERE id = 999;
DELETE FROM inventory_item WHERE id = 103;
```

Suppose rows `101` and `103` exist while `999` does not; the result array might be `[1, 0, 1]`. All three statements can **succeed at the SQL level**, even though the second affected no rows. If business logic requires updating exactly one row for `id = 999`, the application itself must detect `0` and decide to roll back.

With different statement types, do not add `SUCCESS_NO_INFO (-2)` into a row total, because it is not a count. Nor should you treat an update count as proof that the transaction has committed; those are two separate states.

### When `BatchUpdateException` Occurs

If a statement in the batch fails, `executeBatch()` may throw **`BatchUpdateException`**, a subclass of `SQLException`. For example, the third `INSERT` violates the primary key; the two preceding statements may already have been executed by the DBMS inside the transaction before the failure occurred.

```java
import java.sql.BatchUpdateException;
import java.sql.Statement;

try {
    int[] counts = statement.executeBatch();
    // Validate results before committing.
} catch (BatchUpdateException failure) {
    int[] partialCounts = failure.getUpdateCounts();

    for (int index = 0; index < partialCounts.length; index++) {
        int count = partialCounts[index];
        if (count == Statement.EXECUTE_FAILED) {
            System.err.println("Statement #" + index + " failed");
        } else if (count == Statement.SUCCESS_NO_INFO) {
            System.err.println("Statement #" + index
                    + " succeeded with unknown row count");
        } else {
            System.err.println("Statement #" + index
                    + " has update count = " + count);
        }
    }

    // The transaction layer must roll back if business logic requires all-or-nothing.
    throw failure;
}
```

This snippet only illustrates **reading diagnostic output** from `BatchUpdateException`; it assumes `statement` is already created and an outer transaction handles rollback. The `index` values in the example are 0-based, matching the array indices.

Behavior after an error is allowed to differ across drivers:

- Some drivers **stop immediately** upon hitting a failing statement; `getUpdateCounts()` only contains results for statements completed before the error.
- Some drivers **continue** executing the remaining statements; `getUpdateCounts()` may contain an element for every statement, using `EXECUTE_FAILED` at failing positions.
- Per-statement results are not proof that changes are committed. With an open transaction, the application may still need to roll back.
- Some DBMSs put the entire transaction into an aborted/error state after one statement fails; the application cannot continue executing normal SQL in that transaction until a rollback occurs.

When diagnosing, log `SQLState`, the DBMS vendor code (`getErrorCode()`), chained exceptions if any, and corresponding input line info while avoiding sensitive data in logs. Do not assume that only the statement marked as failed needs attention.

## 6. Batch and Transaction: Two Separate Control Layers

This is the most error-prone part when writing JDBC applications:

| Configuration | When a batch statement fails | What guarantee must you understand? |
|---|---|---|
| Auto-commit enabled | Statements executed before the error may already be committed depending on driver/DBMS behavior. | **There is no** general guarantee that all statements roll back automatically. |
| `autoCommit = false`, DB supports transactions | Uncommitted changes can be undone with `rollback()`; the transaction may require rollback after an error. | Application must manage transaction completion; avoid implicitly committing DDL. |
| `autoCommit = false`, but table/engine lacks transaction support or statement auto-commits | `rollback()` may not undo everything that happened. | Must verify actual transactional capability of the DBMS. |
| One batch runs on `Connection A`, another operation on `Connection B` | `rollback()` on A does not roll back changes committed or in progress on B. | Local JDBC transactions are scoped to a single connection. |

**Do not execute DDL inside the same business batch just because `Statement` accepts arbitrary SQL strings.** On many DBMSs, `CREATE TABLE` or `ALTER TABLE` can trigger an implicit commit. When atomicity across multiple CRUD operations is required, stick to DML statements on tables that support transactions.

### General Pattern for Required "All-or-Nothing" Batch Processing

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        try (Statement st = connection.createStatement()) {
            // addBatch(...) for application-controlled SQL statements.
            // executeBatch() and validate update counts.
        }

        connection.commit();
    } catch (SQLException | RuntimeException error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
}
```

This is the transaction skeleton, while the complete example in Section 4 shows the concrete statements and checks. **Once a batch has committed**, calling `clearBatch()` or `rollback()` afterward cannot undo the confirmed changes. To reverse committed business work, an appropriate compensating transaction is required.

## 7. When Is `clearBatch()` Used?

`statement.clearBatch()` **clears the list of SQL statements waiting to be executed** from the `Statement`. It is useful when deciding to cancel a batch before calling `executeBatch()`, or when reusing the object after an error while ensuring no stale statements remain.

```java
try (Statement statement = connection.createStatement()) {
    statement.addBatch("UPDATE inventory_item "
            + "SET quantity = quantity + 1 WHERE id = 101");
    statement.addBatch("UPDATE inventory_item "
            + "SET quantity = quantity + 1 WHERE id = 102");

    boolean cancelBeforeExecute = true;
    if (cancelBeforeExecute) {
        statement.clearBatch(); // Discards the 2 UNEXECUTED statements.
    }

    // At this point the batch list no longer holds those two statements.
}
```

`clearBatch()` **does not** undo changes from an `executeBatch()` that already ran, and certainly does not roll back committed data. The mechanism to undo uncommitted changes in a transaction is `Connection.rollback()`.

After `executeBatch()` completes, the list of processed statements is normally cleared by the driver according to the JDBC contract. However, after a batch fails, build an explicit handling flow: roll back rather than silently reusing the failed statement; if reuse is unavoidable, reset the queue with `clearBatch()` and verify the driver's transaction state.

## 8. Limits on the Types of SQL Allowed in a Batch

`Statement.addBatch(String sql)` can accept different SQL strings, but **`executeBatch()` is designed for statements that do not produce a `ResultSet`**. Common examples are `INSERT`, `UPDATE`, `DELETE`, and certain DDL statements supported by the driver/DBMS.

**Do not use a batch to bundle `SELECT` queries returning record sets:**

```java
statement.addBatch("SELECT * FROM inventory_item"); // Inappropriate.
statement.executeBatch(); // May throw BatchUpdateException.
```

If you need to read many rows, use a properly filtered query and process the `ResultSet` via `executeQuery()`. If paged processing is required, consider query pagination, streaming, and fetch size according to driver capabilities. That is a **data-reading** technique, distinct from `Statement` batching for update commands.

For SQL statements that return data (for example, some `INSERT ... RETURNING` variants), check the driver documentation. Statements returning a result set are generally unsuitable for `Statement.executeBatch()`; do not assume you can retrieve a `ResultSet` for each statement in a batch.

## 9. When Values Vary Per Record: Use `PreparedStatement`

`Statement.addBatch(String)` takes complete SQL strings. When inserting data read from CSVs, input forms, or APIs, concatenating user values into a `String` to construct SQL can lead to **SQL injection**, quote-escaping bugs, and DBMS-specific date/number formatting dependencies.

Instead, create a **`PreparedStatement` once with `?` placeholders**, bind each set of values using `setXxx(...)`, and call **no-argument `addBatch()`**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

long[] ids = {201L, 202L, 203L};
String[] skus = {"BOOK-A", "RULER-B", "PAPER-C"};
int[] quantities = {12, 9, 25};

String sql = "INSERT INTO inventory_item "
        + "(id, sku, quantity) VALUES (?, ?, ?)";

try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            for (int i = 0; i < ids.length; i++) {
                ps.setLong(1, ids[i]);
                ps.setString(2, skus[i]);
                ps.setInt(3, quantities[i]);

                // Do not pass SQL into this method.
                ps.addBatch();
            }

            int[] counts = ps.executeBatch();
            if (counts.length != ids.length) {
                throw new SQLException("Result count mismatch");
            }
            for (int count : counts) {
                if (count != 1 && count != java.sql.Statement.SUCCESS_NO_INFO) {
                    throw new SQLException("Unexpected INSERT count: " + count);
                }
            }
        }

        connection.commit();

    } catch (SQLException | RuntimeException error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
}
```

This is **`PreparedStatement` batching**, included to clearly distinguish the two APIs. The sample arrays have matching lengths and contents provided in the code. A real application must validate input data, verify key uniqueness, and inspect results when business rules require exact row counts.

The difference lies in these lines:

```java
// Statement: passes a complete SQL string each time.
statement.addBatch("DELETE FROM inventory_item WHERE id = 301");

// PreparedStatement: SQL is prepared when creating ps;
// each step only adds a bound parameter set.
ps.setLong(1, 301L); // Assuming ps was created with SQL containing ?.
ps.addBatch();         // No String parameter.
```

Do not mistakenly call `PreparedStatement.addBatch(String sql)`: the purpose of `PreparedStatement` is to use the pre-prepared SQL, while the `String` overload belongs to `Statement` semantics and is not supported for this usage.

## 10. Batch Size and Practical Performance

A batch that is too small may not justify the grouping effort; a batch that is too large can consume excessive memory, hold transactions open too long, generate large logs, increase lock contention, or exceed driver/DBMS limits. **There is no single "optimal" statement count that applies to every application.**

You can start benchmarking with sizes such as **100, 500, or 1,000** records in a production-like environment, then observe speed, memory, latency, lock waits, and error recovery. These are only **experimental baselines**, not fixed configuration rules.

With `Statement.addBatch(String)`, the list also holds the SQL strings themselves, so very large batches can consume substantial application memory. You can split execution into smaller **chunks**:

```java
// Illustration: sqlCommands is a List<String> containing only trusted static SQL.
// Transaction, rollback, and statement closing are managed by an outer block.
int pending = 0;

for (String trustedSql : sqlCommands) {
    statement.addBatch(trustedSql);
    pending++;

    if (pending == 500) {
        int[] counts = statement.executeBatch();
        validateCounts(counts); // Application-defined validation method.
        pending = 0;
    }
}

if (pending > 0) {
    int[] counts = statement.executeBatch();
    validateCounts(counts);
}
```

`validateCounts` represents result validation under business rules, not a JDBC method. When you want **one transaction across all chunks**, call `connection.commit()` **once at the end** after verifying all results; if any chunk fails, roll back the entire uncommitted transaction. If business rules allow partial completion, you can commit per chunk, but then you must design recovery and handling for data already confirmed in previous chunks.

Points to measure and consider:

- **Database round-trip time:** Does the driver optimize grouped statements or still send them sequentially?
- **Batch size and payload:** Long SQL strings, parameter counts, and server limits can increase memory cost.
- **Transaction duration:** Holding a transaction open too long can impact resources/locks and trigger deadlocks or timeouts.
- **Indexes and constraints:** Each statement still updates indexes and checks constraints; batching does not bypass that cost.
- **Retries:** If a 1,000-statement batch fails halfway, you may need to roll back and rerun the whole set; you must know the input source, idempotency key, and commit state.
- **Driver:** Check `DatabaseMetaData.supportsBatchUpdates()` and verify the actual driver/database version in use; driver-specific optimizations are not universal JDBC guarantees.

Example basic capability check:

```java
try (Connection connection = dataSource.getConnection()) {
    boolean supportsBatch =
            connection.getMetaData().supportsBatchUpdates();
    System.out.println("Driver supports batching: " + supportsBatch);
}
```

This metadata method reports what the driver claims to support, but real performance and error behavior must be verified experimentally. If the environment does not support batching, the application should choose an appropriate execution and transaction strategy rather than assuming `executeBatch()` always works.

### Batching vs. Dedicated Bulk Import

When importing millions of rows, a DBMS bulk loader API (such as `COPY`, `LOAD DATA`, or a DBMS loading utility) can be faster than JDBC batching, though it typically comes with vendor-specific syntax, permissions, and processing rules. Evaluate based on throughput targets, transaction control, and DBMS coupling; this lesson uses the standard JDBC API.

## 11. Common Errors and How to Avoid Them

| Error | Consequence | Fix |
|---|---|---|
| Calling `addBatch()` and thinking the SQL has executed | Data is not updated because statements are only queued. | Call `executeBatch()` once enough statements are added. |
| Not handling `BatchUpdateException` | Partially executed or unexecuted statements may be overlooked. | Read `getUpdateCounts()` to diagnose and roll back if atomicity is required. |
| Treating every negative element in `int[]` as a failure | `SUCCESS_NO_INFO = -2` means success with unknown row count. | Distinguish `SUCCESS_NO_INFO` and `EXECUTE_FAILED` constants. |
| Summing `int[]` directly to compute total records | The `-2` code is not an affected row count. | Aggregate while checking status codes; accept that the exact total may be unknown. |
| Concatenating user input into `Statement.addBatch(sql)` | Can cause SQL injection and SQL literal errors. | Use `PreparedStatement` with `?` parameters. |
| Assuming a batch is always atomic | Some statements may commit or the DBMS may not fully support rollback. | Disable auto-commit, use transactions and transactional engines, and avoid auto-committing DDL. |
| Using `clearBatch()` to undo | Only clears pending statements; does not affect already executed statements. | Use `connection.rollback()` for uncommitted changes. |
| Batching `SELECT` queries returning a result set | An update batch may throw an error. | Use `executeQuery()` and `ResultSet` for read queries. |
| Using overly large batches | Increases memory, locks, and latency; hard to retry. | Split into chunks, benchmark size, and align commit scope with business rules. |
| Retrying immediately after a `commit()` network failure | Commit status may be undetermined, risking duplicate records. | Design unique request IDs and reconciliation/idempotency workflows. |

## 12. Hands-On Verification Exercises

Run these on a test database that supports transactions, avoiding intentional error tests on real data. Before each run, prepare isolated test data so previous runs do not interfere:

**Exercise 1 — Distinguish queuing and running.** Create a `Statement`, call `addBatch` with two `INSERT` statements, and do **not** call `executeBatch` yet. Observe via a `SELECT` on another connection: no changes appear from statements that were only queued. Continue to execute the batch, inspect `int[]`, commit, and read again.

**Exercise 2 — Error on the third statement.** Put three `INSERT` statements in a batch, intentionally using a duplicate primary key `id` for the third statement. With auto-commit off, catch `BatchUpdateException`, print `getUpdateCounts()` elements, and roll back. Open a new read transaction to verify that the first two `INSERT` statements were not retained if rollback succeeded and the table supports transactions.

**Exercise 3 — Non-matching `UPDATE`.** Run a batch updating an existing `id` and a non-existent `id`. Observe the difference between count `0` and `SUCCESS_NO_INFO`. Enforce a business rule that "every statement must update one row" and handle elements other than `1`.

**Exercise 4 — `clearBatch`.** Add three statements, then call `clearBatch()` before `executeBatch()`. Verify the list was cleared: none of the original three writes occur. Do not use this exercise to conclude `clearBatch` can undo already executed SQL.

**Exercise 5 — `Statement` vs. `PreparedStatement`.** Import 500 records using both approaches: fixed SQL strings generated by the application and parameterized SQL with `PreparedStatement`. Record timings and results for your driver. Untrusted input must always go through `PreparedStatement`; never construct SQL by concatenating user strings just to benchmark speed.

**Exercise 6 — Batch size and commit scope.** Benchmark batches in chunks of 100/500/1,000 records. Compare two models: committing once for all chunks versus committing after each chunk. Try inducing an error in the final chunk to see that the second model preserves already committed chunks, whereas the first model can roll back uncommitted changes if the DB supports it.

### Self-Check Questions

1. **Does calling `Statement.addBatch(String sql)` immediately update the DBMS?** — No. It adds the SQL statement to the batch; execution happens at `executeBatch()`.
2. **Is `Statement.SUCCESS_NO_INFO` an error?** — No. It means the statement succeeded, but the updated row count was not determined.
3. **If `executeBatch()` throws `BatchUpdateException`, can you assume no SQL statements ran?** — No. The driver may have executed several statements, or even continued running after the error. You must inspect `getUpdateCounts()` and the transaction state.
4. **If a user provides product names, should you use `Statement.addBatch(sql)` or `PreparedStatement.addBatch()`?** — Use `PreparedStatement` with `?` placeholders and bind parameters to avoid unsafe SQL concatenation.
5. **Does a successful `executeBatch()` mean the data is committed?** — It depends on auto-commit and transaction boundaries. With `autoCommit=false`, the application still needs to call `commit()`.
6. **Can `clearBatch()` undo changes already committed to the DB?** — No, it only clears pending statements in the batch; committed changes require a compensating business operation or transaction if reversal is needed.

## 13. Checklist for DAO/Repository Adoption

Before introducing batch processing into your data access layer, verify:

- Are you using **`Statement.addBatch(String)`** for trusted fixed SQL and **`PreparedStatement.addBatch()`** for dynamic parameter sets?
- Do all statements sharing a transaction run on **the same `Connection`**, against transactional tables, with `setAutoCommit(false)` called before writing?
- Have you actually called `executeBatch()`, and checked `int[]` according to each statement's semantics—especially `SUCCESS_NO_INFO` and update counts of `0`?
- If `executeBatch()` or business validation fails, do you roll back and capture enough `BatchUpdateException` info to pinpoint the failing record?
- Have you avoided SQL returning a `ResultSet`, avoided auto-committing DDL inside DML transactions, and avoided calling `clearBatch()` as a rollback substitute?
- Are batch size and commit scope measured against your actual driver/DBMS and workload, with idempotency/reconciliation when retrying after uncertain commit outcomes?

**Conclusion:** `Statement.addBatch(String sql)` **queues SQL statements**, while `Statement.executeBatch()` **executes** the queued statements and returns result info. To ensure updates are confirmed or undone together, the application must manage the **transaction** via `Connection`, inspect `int[]`/`BatchUpdateException`, and invoke `commit/rollback` at the right time. For dynamic data, `PreparedStatement` with parameterized SQL is usually the safer and more appropriate choice for batching.
