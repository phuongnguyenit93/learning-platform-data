# Coordinating Batches With Commit and Rollback in JDBC

In the **Batch Processing** chapter, JDBC lets a Java application submit multiple SQL operations through a single `PreparedStatement` instead of executing each statement individually. Batching can reduce database round trips, but **`executeBatch()` does not mean `commit()`**. If a command in a batch fails, whether data is partially saved or completely undone depends on **transaction boundaries**, the `autoCommit` setting, and DBMS/driver behavior.

This lesson explains how to combine `addBatch()`, `executeBatch()`, `commit()`, and `rollback()` to perform safe batch CRUD using standard JDBC APIs, how to handle `BatchUpdateException`, and how to choose between one transaction spanning multiple batches versus committing each chunk individually.

## 1. Batches and Transactions Serve Two Different Roles

A **batch** is a set of SQL statements received and processed together by the driver. A **transaction** is a unit of work confirmed or discarded by the DBMS along commit/rollback boundaries.

| JDBC API | Effect | Key takeaway |
| --- | --- | --- |
| `PreparedStatement.addBatch()` | Adds the current parameter set to the pending queue | Does not mean SQL has run yet |
| `PreparedStatement.executeBatch()` | Executes the queued statements and returns `int[]` update counts | Does not establish atomicity for the *entire business operation* |
| `PreparedStatement.clearBatch()` | Clears pending statements from the statement's queue | **Does not undo** statements already run in the DB |
| `Connection.setAutoCommit(false)` | Lets the application define transaction boundaries | Must call `commit()` or `rollback()` to end |
| `Connection.commit()` | Confirms uncommitted changes in the current transaction | Cannot automatically enforce every business rule |
| `Connection.rollback()` | Discards uncommitted changes in the current transaction, if DBMS supports it | Does not undo previously committed transactions |

Basic batch pattern:

~~~java
String sql = "INSERT INTO audit_events (id, message) VALUES (?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 101L);
    ps.setString(2, "created");
    ps.addBatch();

    ps.setLong(1, 102L);
    ps.setString(2, "updated");
    ps.addBatch();

    int[] counts = ps.executeBatch();
    // Batch has been submitted. Whether the transaction commits
    // depends on autoCommit and the application's commit() call.
}
~~~

With `PreparedStatement`, each `addBatch()` stores the parameter set for that execution. `executeBatch()` typically empties the pending command queue after execution per the JDBC contract; to undo already executed data, use transactions rather than `clearBatch()`.

Drivers may merge or rewrite batch statements for optimization. Never assume "one API call" always maps to "one physical SQL statement" or "one transaction" on the DBMS side.

## 2. How `autoCommit` Changes Outcomes When a Batch Fails

### 2.1. When `autoCommit = true`

A fresh JDBC connection typically defaults to auto-commit enabled, though a `DataSource` or connection pool may adjust that configuration. With auto-commit on, SQL statements are automatically confirmed upon completion per JDBC rules.

For example, suppose you send 100 rows in a batch and a command in the middle hits a `UNIQUE` violation. **Preceding statements may already have been committed.** Different drivers and DBMSs execute batches differently; never rely on auto-commit to guarantee "all 100 rows are written or all are canceled."

`rollback()` cannot undo already committed parts. Moreover, calling `rollback()` while auto-commit is enabled is not valid usage under the JDBC API.

### 2.2. When `autoCommit = false`

The application controls the transaction:

~~~java
connection.setAutoCommit(false);
try {
    int[] counts = statement.executeBatch();
    // Validate counts and perform other business steps.
    connection.commit();
} catch (SQLException error) {
    connection.rollback();
    throw error;
}
~~~

In this example, the batch may have executed successfully, yet changes remain **uncommitted**. If a subsequent step fails, `rollback()` can discard uncommitted changes across the entire transaction. This requires transactional tables/engines; some DDL statements and DBMSs have implicit commit rules.

The snippet above is a short sketch illustrating the core idea. Real code must also manage the connection, handle rollback errors, handle uncertain commit outcomes, and restore pool state.

| Requirement | Appropriate policy |
| --- | --- |
| A single batch must succeed completely | `setAutoCommit(false)`, validate, `commit()` or `rollback()` |
| Multiple batches belong to one order | One transaction wrapping all batches and related SQL statements |
| Huge import accepting partial saves | Commit per chunk, persist checkpoints, design idempotency |
| An optional sub-group may fail | Consider `Savepoint` when DBMS supports it and business rules allow |

## 3. Business Example: Insert Order Lines Then Transition Status

Suppose order `id = 700` is in `DRAFT` status. The workflow has two mandatory steps:

1. Insert all product lines into `order_lines` using a JDBC batch.
2. Transition `orders.status` from `DRAFT` to `READY` once all lines have been inserted.

If any detail line fails or the order is no longer in `DRAFT` status, **the entire workflow must roll back**. Committing lines without updating the order status would leave inconsistent data.

Illustrative schema, on a transactional DBMS:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    FOREIGN KEY (order_id) REFERENCES orders(id)
);
~~~

Parameterized batch statement:

~~~sql
INSERT INTO order_lines (id, order_id, product_id, quantity)
VALUES (?, ?, ?, ?);
~~~

Status confirmation statement:

~~~sql
UPDATE orders
SET status = ?
WHERE id = ? AND status = ?;
~~~

If the `UPDATE` affects `0` rows, the application treats it as a **business error** because the status was no longer eligible or the order did not exist, even though SQL did not throw `SQLException`.

~~~mermaid
flowchart TD
    A["Get Connection and disable autoCommit"] --> B["addBatch order lines"]
    B --> C["executeBatch one or more times"]
    C --> D{"Batch results valid?"}
    D -- "No" --> R["rollback entire transaction"]
    D -- "Yes" --> E["UPDATE order to READY"]
    E --> F{"Exactly one row changed?"}
    F -- "No" --> R
    F -- "Yes" --> G["commit entire transaction"]
    R --> H["Retain no uncommitted data"]
    G --> I["Save both lines and status"]
~~~

**The business boundary is one order**, even if it processes thousands of lines and runs multiple batches.

## 4. Reading Update Counts Properly

After a batch succeeds, `executeBatch()` returns an `int[]` corresponding to the executed commands:

| Value | Meaning |
| --- | --- |
| `0` or non-negative integer | Affected row count, when the driver reports an exact count |
| `Statement.SUCCESS_NO_INFO`, i.e., `-2` | Command succeeded, but exact affected row count is unavailable |
| `Statement.EXECUTE_FAILED`, i.e., `-3` | Command failed when the driver continued processing after an error |

When a command fails, JDBC may throw `BatchUpdateException`, a subclass of `SQLException`. Under the JDBC contract, a driver may **stop immediately on error** or **continue trying remaining commands**:

~~~text
5-statement batch, 3rd statement fails:

Driver stops at statement 3:
  getUpdateCounts() = [1, 1]

Driver continues processing:
  getUpdateCounts() = [1, 1, EXECUTE_FAILED, 1, 1]
~~~

These arrays are examples, not guarantees for every driver. In particular, a value of `1` **does not prove the transaction committed**; it only describes the known execution result.

Technical diagnostics can be logged as follows:

~~~java
import java.sql.BatchUpdateException;
import java.sql.SQLException;
import java.sql.Statement;

static void inspectBatchError(BatchUpdateException error) {
    int[] counts = error.getUpdateCounts();

    for (int i = 0; i < counts.length; i++) {
        int count = counts[i];
        String result =
            count == Statement.EXECUTE_FAILED ? "FAILED" :
            count == Statement.SUCCESS_NO_INFO ? "SUCCESS_NO_INFO" :
            "updatedRows=" + count;
        System.err.println("Batch item " + i + ": " + result);
    }

    for (SQLException item = error;
         item != null;
         item = item.getNextException()) {
        System.err.printf(
            "SQLState=%s, vendorCode=%d%n",
            item.getSQLState(), item.getErrorCode()
        );
    }
}
~~~

Never log parameters containing sensitive data directly. Use `SQLState` and vendor codes for diagnostics; never infer full success from update counts alone.

If a batch may update row counts exceeding `int` limits, JDBC also offers `executeLargeBatch()` and `BatchUpdateException.getLargeUpdateCounts()`. For typical cases, `executeBatch()` and `int[]` suffice.

**Success is defined by business rules.** For example, if a batch of `UPDATE WHERE id = ?` must modify exactly one record each, a count of `0` is an error even though JDBC throws no exception. If the driver only returns `SUCCESS_NO_INFO`, you lack concrete row-count evidence; add post-condition verification if business rules require it.

## 5. Complete Java Pattern: Multiple Batches, One Transaction

The example below uses Java 17+, `DataSource`, and `PreparedStatement`. To bound the number of parameter sets kept in memory, the program calls `executeBatch()` every 250 rows. **All batches and the `UPDATE orders` statement still belong to one transaction**, committing only when all steps succeed.

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;
import java.util.Objects;

public final class OrderBatchService {
    private static final int BATCH_SIZE = 250;
    private final DataSource dataSource;

    public OrderBatchService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public record LineInput(long id, long productId, int quantity) {}

    public void insertLinesAndFinalize(
            long orderId, List<LineInput> lines
    ) throws SQLException {
        if (orderId <= 0 || lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException(
                "Invalid order or line list"
            );
        }
        for (LineInput line : lines) {
            if (line == null || line.id() <= 0 ||
                    line.productId() <= 0 || line.quantity() <= 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }

        try (Connection conn = dataSource.getConnection()) {
            boolean originalAutoCommit = conn.getAutoCommit();
            conn.setAutoCommit(false);

            boolean transactionEnded = false;
            Throwable originalFailure = null;

            try {
                String insertSql = """
                    INSERT INTO order_lines
                        (id, order_id, product_id, quantity)
                    VALUES (?, ?, ?, ?)
                    """;

                try (PreparedStatement insert =
                         conn.prepareStatement(insertSql)) {
                    int pending = 0;

                    for (LineInput line : lines) {
                        insert.setLong(1, line.id());
                        insert.setLong(2, orderId);
                        insert.setLong(3, line.productId());
                        insert.setInt(4, line.quantity());
                        insert.addBatch();

                        if (++pending == BATCH_SIZE) {
                            int[] counts = insert.executeBatch();
                            validateCounts(counts, pending);
                            pending = 0;
                        }
                    }

                    if (pending > 0) {
                        int[] counts = insert.executeBatch();
                        validateCounts(counts, pending);
                    }
                }

                String updateSql = """
                    UPDATE orders SET status = ?
                    WHERE id = ? AND status = ?
                    """;

                try (PreparedStatement update =
                         conn.prepareStatement(updateSql)) {
                    update.setString(1, "READY");
                    update.setLong(2, orderId);
                    update.setString(3, "DRAFT");

                    if (update.executeUpdate() != 1) {
                        throw new SQLException(
                            "Order is no longer in DRAFT status"
                        );
                    }
                }

                conn.commit();
                transactionEnded = true;

            } catch (SQLException | RuntimeException error) {
                originalFailure = error;
                try {
                    conn.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;

            } finally {
                // Only toggle autoCommit after commit/rollback has completed.
                if (transactionEnded) {
                    try {
                        conn.setAutoCommit(originalAutoCommit);
                    } catch (SQLException restoreError) {
                        if (originalFailure != null) {
                            originalFailure.addSuppressed(restoreError);
                        } else {
                            // A restore failure after commit does not mean
                            // the work was not saved.
                            throw restoreError;
                        }
                    }
                }
            }
        }
    }

    private static void validateCounts(
            int[] counts, int expected
    ) throws SQLException {
        if (counts.length != expected) {
            throw new SQLException("Unexpected batch result count");
        }

        for (int count : counts) {
            if (count == Statement.SUCCESS_NO_INFO) {
                // Driver confirmed success without reporting row count.
                continue;
            }
            if (count != 1) {
                // Example requires each INSERT to add exactly one row.
                throw new SQLException(
                    "Unexpected INSERT result: " + count
                );
            }
        }
    }
}
~~~

Points to note:

1. **Same connection:** the service layer obtains one `Connection`, and every `PreparedStatement` in the workflow uses it. A DAO receiving a connection from the service must not `commit()` or close that connection on its own.
2. **Batch size differs from transaction size:** 600 lines with batch size 250 will invoke `executeBatch()` three times (250, 250, 100), followed by a single `commit()`.
3. **Catch both SQL and Java errors:** a runtime exception before commit also requires rolling back the transaction.
4. **Validate results:** `0` or `EXECUTE_FAILED` does not meet the contract, so throw to trigger rollback. `SUCCESS_NO_INFO` is treated as success, though it is insufficient to verify exact row counts.
5. **Rollback before restoring auto-commit:** if rollback also fails, do not switch back to `true` lest remaining transaction work accidentally commit.
6. **`try-with-resources`:** closes statements and returns/closes the connection promptly; closing does not replace an explicit `rollback()`.

The code assumes `DataSource` provides an isolated connection for the business unit, tables support transactions, and the service owns the transaction. Production applications must also add resource limits, timeouts, driver compatibility checks, idempotency verification, and broken-connection recovery policies.

### What If the Final Batch Fails?

Suppose there are 600 lines:

~~~text
Chunk 1: 250 INSERTs → executeBatch succeeds → uncommitted
Chunk 2: 250 INSERTs → executeBatch succeeds → uncommitted
Chunk 3: 100 INSERTs → one command violates UNIQUE
          → BatchUpdateException
          → roll back the entire transaction

Result: none of the uncommitted data from all 600 lines is kept.
~~~

If chunk 3 succeeds but `UPDATE orders` returns `0`, the outcome must also roll back because business rules require transitioning the order to `READY` alongside the line items.

**Distinction to remember:** `executeBatch()` returning normally does not confirm the transaction; a failure in a subsequent business step can still cause all batch changes to roll back.

## 6. What Should You Do When `BatchUpdateException` Occurs?

For **all-or-nothing** requirements, stop processing, log the error, and require the transaction owner to roll back.

~~~java
try {
    int[] counts = insert.executeBatch();
    validateCounts(counts, expectedCount);
} catch (java.sql.BatchUpdateException error) {
    inspectBatchError(error);
    throw error; // Caller rolls back the entire transaction.
}
~~~

Do not filter for `1` results and proceed to commit, as that breaks atomicity. Furthermore, some DBMSs mark a transaction as *aborted* after an SQL error, causing subsequent statements to be rejected. Only continue if you have an explicit recovery strategy for that specific DBMS.

### When Business Rules Allow Partial Skipping

Not every batch requires all-or-nothing. For independent tasks, you can:

- Validate input and deduplicate records before submitting.
- Split groups into independent transactions; persist success/failure state per group.
- Use DBMS-specific ignore-duplicate or upsert SQL, if that is the desired contract.
- Create a `Savepoint` before an **optional** section, roll back that section on permitted errors, and then continue the outer transaction.

**Do not swallow all unique errors:** skip only conflict types explicitly permitted by business rules. For deadlocks or serialization errors, you normally must end the old transaction and retry the full business unit in a fresh transaction.

## 7. Two Commit Strategies for Very Large Datasets

### A. One Transaction Across Multiple Chunks

~~~text
setAutoCommit(false)
  executeBatch(chunk 1)
  executeBatch(chunk 2)
  ...
  executeBatch(chunk 20)
commit()
~~~

If chunk 20 fails, the application rolls back all 20 uncommitted chunks. Suitable when **the entire import must be atomic**, such as an order that cannot have missing line items.

Trade-off: long transactions hold locks, MVCC versions, log space, and connection resources longer. Shrinking batch size only reduces pending statements per flush; it **does not shorten the transaction** if commit still happens only at the end.

### B. One Transaction per Chunk

~~~text
Chunk 1: begin → executeBatch → commit
Chunk 2: begin → executeBatch → commit
...
Chunk 20: begin → executeBatch → commit
~~~

If chunk 13 fails, the 12 previously committed chunks **cannot be rolled back** by chunk 13's transaction. In exchange, each transaction is smaller, enabling checkpoints and resuming from an incomplete segment.

| Criterion | One spanning transaction | Commit per chunk |
| --- | --- | --- |
| Full atomicity | Satisfied if DBMS supports it | No |
| Rollback when final chunk fails | Undoes all uncommitted changes | Undoes only the current chunk's transaction |
| Lock/resource hold time | Potentially longer | Typically shorter |
| Recovery after interruption | Usually reruns the entire unit | Resumes from committed checkpoint |
| Idempotency requirement | Needed when commit outcome is uncertain | Needed for every chunk and resume flow |
| Suitable for | Tightly coupled data | Independent data tolerating partial success |

**Batch size** is the number of commands per send; **transaction size** is the amount of work between two commit/rollback points. One transaction can include many `executeBatch()` calls.

### How Do You Choose Batch Size?

There is no fixed number that works best for every DBMS. Start with a few hundred commands and measure in practice:

- `executeBatch()` duration and DBMS round-trip time.
- Driver memory holding parameter sets.
- Transaction duration, lock waits, deadlocks, and rollback cost.
- Parameter sizes, driver packet/SQL parameter limits.
- Driver batch rewriting capability and how it returns update counts.
- Requirements for retrieving generated keys and reconciling input/output records.

Multi-row SQL or dedicated DBMS bulk-load tools can outperform JDBC batching, though you must re-evaluate transaction semantics and error handling.

## 8. Checkpoints and Idempotency When Committing per Chunk

If an application imports 10,000 rows in 20 chunks, it needs a way to know which chunks **already committed** and which remain to be processed.

Example:

~~~text
import_id = IMP-2026-001
chunk 1 = COMMITTED
chunk 2 = COMMITTED
chunk 3 = FAILED
chunk 4 = NOT_STARTED
~~~

A reliable design:

1. Each row has a stable key such as `(import_id, source_row_number)` backed by a `UNIQUE` constraint in the DB.
2. Write the checkpoint **inside the same transaction** as the chunk data, so a checkpoint never reports success before the data is actually saved.
3. If the connection drops during `commit()`, use a fresh connection to reconcile the checkpoint and business keys.
4. Retry safely using deduplication keys or idempotency logic—never rerun blindly.
5. When committed work from earlier chunks must be canceled, use explicit compensating actions or data corrections; `rollback()` cannot rewind finished transactions.

This is also why an in-memory Java counter should never serve as a durable checkpoint: the process can crash after the DB commits but before the counter is saved.

## 9. Can Savepoints Skip Optional Chunks?

Yes, but only when supported by the DBMS/driver and **business rules permit discarding the optional section**.

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Savepoint;

static void tryOptionalPart(Connection conn) throws SQLException {
    if (conn.getAutoCommit()) {
        throw new SQLException("Savepoint requires a manual transaction");
    }

    Savepoint beforePart = conn.setSavepoint();

    try {
        executeOptionalBatch(conn);
    } catch (SQLException expectedOptionalFailure) {
        // Catch only errors explicitly permitted to be skipped by business rules.
        conn.rollback(beforePart);
    }

    // The caller still decides whether to commit/roll back the outer transaction.
}
~~~

`executeOptionalBatch(conn)` is an illustrative helper sharing the same connection without committing on its own. In real code, inspect the error type rather than swallowing any `SQLException`. If rolling back to the savepoint fails or the DBMS aborts the entire transaction (e.g., certain deadlocks), **do not proceed to commit**.

You can check `DatabaseMetaData.supportsSavepoints()` and call `releaseSavepoint()` where appropriate. `releaseSavepoint()` does not commit the transaction.

For **mandatory** rows, savepoints are not an escape hatch to ignore failures and commit the remaining work anyway.

## 10. Rollback Failures and Uncertain Commit Outcomes

An error at `executeBatch()` and an error at `commit()` mean very different things:

- **Batch error before commit:** if the connection is still healthy and rollback succeeds, uncommitted changes of the transaction can be undone.
- **Rollback also fails:** you cannot assume the DBMS discarded all data; log the error and treat the connection as untrustworthy.
- **Commit fails due to network loss:** the DBMS may have committed while the response failed to reach Java. An `SQLException` from `commit()` does not prove the transaction was not saved.

~~~text
Java App                Network                 Database
    |                      |                       |
    |------ COMMIT ------->|------ COMMIT -------->|
    |                      |                   Committed
    |                      X   Lost response       |
    |<---- SQLException ---|                       |
~~~

Therefore, **do not immediately retry the entire batch** when the commit outcome is unknown. Reconcile using an idempotency key or business key over a new connection.

Additionally, calling `Connection.setAutoCommit(true)` while an unresolved transaction remains open can cause that transaction to commit. Do not place it unconditionally in `finally` after a failed `rollback()`.

A local JDBC transaction only controls SQL participating in that connection's transaction. It **does not automatically undo** sent emails, processed HTTP calls, or external system side effects. For cross-system work, use transactional outbox, idempotency, or proper compensating workflows.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming one `executeBatch()` is automatically atomic | Data may be partially saved after an error | Manage transactions explicitly |
| Calling `clearBatch()` after error to "roll back" | Clears only the pending queue; does not undo executed writes | `Connection.rollback()` |
| Ignoring `BatchUpdateException.getUpdateCounts()` | Lacks diagnostic information | Inspect counts, `SQLState`, and vendor code |
| Treating `SUCCESS_NO_INFO` as an error | Misinterprets results | Understand it means success with unknown row count |
| Not checking update count `0` | Misses business errors | Verify post-conditions |
| Thinking all chunks share a transaction automatically | Earlier chunks may already have committed | Verify where `commit()` is placed |
| Letting a DAO open its own connection | Rollback fails to cover the entire workflow | Pass the shared connection from the service |
| Always resetting `autoCommit` to true in `finally` | May commit an unrolled-back transaction | Resolve transaction state safely first |
| Retrying right after a `commit()` error | Risks inserting duplicate records | Reconcile and use idempotency keys |
| Stuffing millions of rows into one batch | Increases memory and driver-limit risks | Split into measured batches/chunks |
| Holding a transaction open across slow HTTP calls | Increases lock holds, timeouts, deadlocks | Keep transactions short |

## 12. Practice Scenarios

**Scenario 1.** A batch of 100 `INSERT` statements runs with `autoCommit = true`, and statement 40 fails. Can you call `rollback()` to reliably undo the first 39 statements?

**Answer:** No. Some earlier statements may already have committed; rollback cannot undo finished transactions. To achieve atomicity, open a manual transaction before the first statement.

**Scenario 2.** There are three `executeBatch()` calls in the same transaction; the third call fails, and all three must succeed together. How should this be handled?

**Answer:** Roll back the entire transaction, including the uncommitted work from the first two batches. Do not merely call `clearBatch()` or skip the failing statement.

**Scenario 3.** `executeBatch()` returns `SUCCESS_NO_INFO` for a command. Can you conclude the command failed?

**Answer:** No. The driver reported success without providing an exact row count. If business logic requires a count, perform additional verification.

**Scenario 4.** A batch `UPDATE` returns `0` rows for one entry; the rule requires every entry to modify exactly one row. What do you do?

**Answer:** Treat it as a business failure, throw an exception, and roll back the entire transaction if all-or-nothing semantics are required.

**Scenario 5.** The first 12 chunks committed, and chunk 13 fails. Can you roll back the first 12 chunks?

**Answer:** No. Each committed chunk is a completed transaction; you need checkpoints, a partial-success design, and compensating operations if you must revert prior state.

**Scenario 6.** 600 rows are split by batch size 250, with `commit()` called only at the end. How many transactions are there?

**Answer:** If all share one connection with `autoCommit = false`, all 600 rows can belong to **one transaction** even though `executeBatch()` is called three times.

**Scenario 7.** After `commit()`, the application receives a network error. Should you immediately rerun the whole batch?

**Answer:** No. The outcome may be uncertain; the DBMS may have committed. Reconcile business keys or checkpoints and apply idempotency before retrying.

**Scenario 8.** Can you use a savepoint to skip a failing chunk and still commit the outer transaction?

**Answer:** Only when the failing part is genuinely optional, the savepoint was created before the failure, the DBMS supports recovery, and rolling back to the savepoint succeeds. Never use this to skip mandatory steps.

## Key Takeaways

- **`addBatch()` queues commands, `executeBatch()` executes them, and `commit()` confirms the transaction.** Batch size and transaction size are distinct concepts.
- To make **multiple batches atomic together**, use one `Connection` with `autoCommit = false`, validate results, then commit; on mandatory failures, roll back the entire transaction.
- **`BatchUpdateException` does not prove no commands ran.** Update counts assist diagnostics, while transactions determine which changes survive.
- **`clearBatch()` does not roll back data**, and `SUCCESS_NO_INFO` does not mean failure.
- **Committing per chunk** is suitable only when partial success is accepted and backed by checkpoints/idempotency.
- **After an uncertain commit failure, never retry blindly**; reconcile and guard against duplicate writes.
