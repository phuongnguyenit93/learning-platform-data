# Releasing Savepoints and Checking Support in JDBC

In a long JDBC transaction, an application sometimes wants to try a group of operations and **return to a checkpoint** if the result is unsatisfactory, while keeping valid changes that occurred before that checkpoint. JDBC provides `Savepoint` for this kind of partial rollback. When the checkpoint is no longer needed, the application can call `Connection.releaseSavepoint(...)` to release it.

However, not every DBMS and JDBC driver supports savepoints or releasing savepoints in the same way. Therefore, beyond calling the right APIs, you need to know how to **check support**, manage the savepoint lifecycle, and choose a safe behavior when the driver does not support it.

This lesson belongs to the **Advanced Transactions** chapter of **JDBC**. Prerequisite knowledge includes `DataSource`, `Connection`, `PreparedStatement`, `SQLException`, `commit()`, and `rollback()`; the focus here is **`releaseSavepoint` and `DatabaseMetaData.supportsSavepoints()`**. The examples use standard JDBC APIs against a relational database, without needing an ORM.

After this lesson, you will be able to:

- Distinguish `rollback(savepoint)`, `releaseSavepoint(savepoint)`, and `commit()`.
- Determine when a savepoint can be created, used, and released.
- Check savepoint support using `DatabaseMetaData` and handle exceptions at execution time.
- Write a transaction with optional changes and release savepoints in the proper order.
- Choose how to handle unsupported release operations while still preserving transaction consistency.

## 1. A Savepoint Is a Marker Within a Transaction, Not an Independent Transaction

A `Savepoint` is a point recorded **inside the current transaction**. If needed, `Connection.rollback(savepoint)` can undo transactional changes performed **after** that marker, rather than undoing the entire transaction.

```text
BEGIN TRANSACTION
    INSERT order                       (A)
    SAVEPOINT before_note              (S)
    INSERT temporary note              (B)
    Check business rules
    ROLLBACK TO SAVEPOINT before_note  (undo B, keep A)
    INSERT mandatory order item        (C)
COMMIT                                  (save A and C)
```

A savepoint does not create an independent sub-transaction. `rollback(savepoint)` only steps back to the marker, while **the outer transaction remains active** and must be `commit()`ted or fully `rollback()`ed. Even after part of the work has been "accepted," an error in a later step can still cause the entire transaction to roll back.

In JDBC, common operations are:

```java
connection.setAutoCommit(false);

Savepoint checkpoint = connection.setSavepoint("before_optional_step");
// ... SQL statements using this same connection ...

connection.rollback(checkpoint);         // Step back to marker, if needed.
connection.releaseSavepoint(checkpoint); // Drop marker when no longer needed.

connection.commit();                     // End transaction successfully.
```

This snippet illustrates **API ordering**, not a complete business operation. `rollback(checkpoint)` only needs to be called when you actually want to discard changes after the marker; you do not have to roll back before every release.

## 2. What Does `releaseSavepoint` Actually Do?

`Connection.releaseSavepoint(Savepoint savepoint)` asks the database to remove the savepoint from the current transaction. It is a **transaction-marker management** operation, not an operation that confirms or undoes data.

| Operation | Data changes after savepoint | Transaction status | Savepoint reusability |
| --- | --- | --- | --- |
| `rollback(savepoint)` | Undoes changes after the marker according to DB semantics | Transaction stays open | Usually still usable; check driver/DB when building complex logic |
| `releaseSavepoint(savepoint)` | Does **not** automatically undo changes | Transaction stays open | Marker is released and can no longer be used for rollback |
| `commit()` | Confirms changes not rolled back | Ends current transaction | Savepoints from the old transaction are no longer valid |
| `rollback()` | Undoes all uncommitted changes | Ends current transaction | Savepoints from the old transaction are no longer valid |

For example, if you inserted a note row and then called `releaseSavepoint(beforeNote)`, **the note row remains in the transaction**. If a subsequent statement inserting a mandatory order item fails and the whole transaction calls `rollback()`, the note row is also undone. `releaseSavepoint` does not make data before or after the marker "committed."

Two semantically valid flows:

```text
Flow 1: keep optional changes
BEGIN -> A -> SAVEPOINT S -> B -> RELEASE S -> C -> COMMIT
Result: A, B, C are saved.

Flow 2: discard optional changes
BEGIN -> A -> SAVEPOINT S -> B -> ROLLBACK TO S -> RELEASE S -> C -> COMMIT
Result: A, C are saved; B is undone.
```

In both flows, if step C fails and the application calls a full `rollback()`, **none of A/B/C in the transaction are committed**, assuming all tables and statements participate properly in the transaction.

### When Should You Release a Marker?

Release it right after deciding you **no longer need to return to that marker**. In a long transaction with many trial steps, releasing unused markers can help the DB reduce the state it has to retain for savepoints. The benefit and implementation depend on the database.

Do not release a savepoint if the program might still need to `rollback(savepoint)` to that exact marker. Once released successfully, calling `rollback(savepoint)` or releasing the same object again is **using an invalidated marker** and may throw `SQLException`.

`Savepoint` is not `AutoCloseable`; it cannot be managed with `try (Savepoint point = ...)`. You must call `releaseSavepoint` explicitly when you want early release, or let the end of the transaction invalidate the markers. `try-with-resources` is still used for `Connection`, `PreparedStatement`, and `ResultSet`.

## 3. Checking Support Using `DatabaseMetaData`

JDBC provides `DatabaseMetaData.supportsSavepoints()` to ask the driver about the database's ability to use savepoints.

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import javax.sql.DataSource;

public static boolean canUseSavepoints(DataSource dataSource)
        throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        DatabaseMetaData metadata = connection.getMetaData();
        return metadata.supportsSavepoints();
    }
}
```

`true` indicates the DB/driver **reports savepoint support**; `false` means you should not design a flow that depends on partial rollback via savepoints in that environment. Querying metadata can throw `SQLException`, so metadata read errors must also be handled.

In a real transactional operation, you should check directly on **the connection that will run the statements**:

```java
import java.sql.SQLFeatureNotSupportedException;

try (Connection connection = dataSource.getConnection()) {
    if (!connection.getMetaData().supportsSavepoints()) {
        throw new SQLFeatureNotSupportedException(
                "The configured database/driver does not support savepoints");
    }

    connection.setAutoCommit(false);
    Savepoint marker = connection.setSavepoint("my_marker");
    // ... perform operations in transaction ...
    connection.releaseSavepoint(marker);
    connection.commit();
}
```

This snippet only demonstrates checking support and calling the APIs; code with multiple write operations still needs a `catch` block to roll back on failure (see the complete example later). Avoid checking support once on a dev DB and assuming every runtime environment behaves identically.

**Important limitation:** `supportsSavepoints()` is not a separate check for **`releaseSavepoint()`**. JDBC does not provide a standard metadata method named `supportsReleaseSavepoint()`. A driver may support creating and rolling back to savepoints while restricting the release operation or throwing an exception when called. Therefore, you must verify actual behavior with integration tests against the exact DB/driver version used.

### When Metadata Reports No Support

There are two common policies:

1. **Savepoints are a mandatory requirement:** stop the operation before performing DML and report a clear error, such as `SQLFeatureNotSupportedException`.
2. **Savepoints are only an optimization or optional operation:** design an alternative flow that can run safely without partial rollback, such as skipping the tentative write step entirely or rolling back the **entire** transaction if the optional step fails.

Do not handle `supportsSavepoints() == false` by pretending `rollback(savepoint)` succeeded. If business logic requires partial undo capability, lacking savepoints can **alter the correctness** of the workflow; an alternative business design or a supporting DB is needed.

## 4. Complete Example: Saving an Order, Trying a Note, and Releasing the Savepoint

Suppose an application creates an order and one mandatory order item. Additionally, the system attempts to add a proposed note. If accepted, the note is kept; if not, the note is rolled back to a savepoint, while the order and order item are still saved.

Example schema (actual syntax may need adjustment per DB):

```sql
CREATE TABLE sales_order (
    order_id    BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
);

CREATE TABLE sales_order_note (
    order_id  BIGINT PRIMARY KEY,
    note_text VARCHAR(300) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES sales_order(order_id)
);

CREATE TABLE sales_order_item (
    order_id   BIGINT NOT NULL,
    line_no    INTEGER NOT NULL,
    product_id BIGINT NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES sales_order(order_id)
);
```

The example intentionally uses an `order_id` supplied by the caller to focus solely on **savepoints** without expanding into auto-generated key handling. In a real application, `order_id` could also come from `getGeneratedKeys()` on the same connection. A prerequisite is that the tables and storage engine support transactions.

Example file `OrderWithOptionalNoteWriter.java` (Java 17+):

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.Savepoint;
import java.util.Objects;
import javax.sql.DataSource;

public final class OrderWithOptionalNoteWriter {
    private final DataSource dataSource;

    public OrderWithOptionalNoteWriter(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    public void create(
            long orderId,
            long customerId,
            long productId,
            String proposedNote,
            boolean acceptNote) throws SQLException {

        if (orderId <= 0 || customerId <= 0 || productId <= 0) {
            throw new IllegalArgumentException("IDs must be positive");
        }

        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getMetaData().supportsSavepoints()) {
                throw new SQLFeatureNotSupportedException(
                        "Savepoints are required for this operation");
            }

            connection.setAutoCommit(false);
            try {
                insertOrder(connection, orderId, customerId);

                if (proposedNote != null && !proposedNote.isBlank()) {
                    Savepoint beforeNote = connection.setSavepoint("before_note");

                    // Try inserting the note inside the same transaction.
                    insertNote(connection, orderId, proposedNote);

                    if (!acceptNote) {
                        // Discard only the note; keep the order INSERT before the marker.
                        connection.rollback(beforeNote);
                    }

                    // Marker no longer needed; fail-fast behavior if
                    // the driver does not support release is analyzed below.
                    connection.releaseSavepoint(beforeNote);
                }

                // Mandatory step after release still belongs to the same transaction.
                insertRequiredItem(connection, orderId, productId);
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

    private static void insertOrder(
            Connection connection, long orderId, long customerId)
            throws SQLException {
        String sql = "INSERT INTO sales_order (order_id, customer_id) VALUES (?, ?)";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, orderId);
            statement.setLong(2, customerId);
            requireOneRow(statement.executeUpdate(), "sales_order");
        }
    }

    private static void insertNote(
            Connection connection, long orderId, String note)
            throws SQLException {
        String sql = "INSERT INTO sales_order_note (order_id, note_text) VALUES (?, ?)";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, orderId);
            statement.setString(2, note);
            requireOneRow(statement.executeUpdate(), "sales_order_note");
        }
    }

    private static void insertRequiredItem(
            Connection connection, long orderId, long productId)
            throws SQLException {
        String sql = """
                INSERT INTO sales_order_item
                    (order_id, line_no, product_id, quantity)
                VALUES (?, ?, ?, ?)
                """;
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, orderId);
            statement.setInt(2, 1);
            statement.setLong(3, productId);
            statement.setInt(4, 1);
            requireOneRow(statement.executeUpdate(), "sales_order_item");
        }
    }

    private static void requireOneRow(int count, String table)
            throws SQLException {
        if (count != 1) {
            throw new SQLException("Expected 1 inserted row in " + table
                    + ", got " + count);
        }
    }
}
```

Illustrative calls:

```java
OrderWithOptionalNoteWriter writer =
        new OrderWithOptionalNoteWriter(dataSource);

// Note is tentatively written, then canceled; order and item still commit.
writer.create(501L, 42L, 1001L, "Gift wrap", false);

// Note is written and kept; everything commits together.
writer.create(502L, 42L, 1002L, "Deliver after 6 PM", true);
```

Using the `acceptNote` flag is solely to clearly demonstrate the two branches of **keeping** and **discarding** a tentative change within the same transaction. In real business workflows, this decision might come from validation rules after a trial write or processing results inside the transaction; you do not always need to write and then roll back if you already know up front that the note will be omitted.

### Reading the Data Path

| Step | `acceptNote = false` | `acceptNote = true` |
| --- | --- | --- |
| `insertOrder` | Insert parent | Insert parent |
| `setSavepoint("before_note")` | Create marker after parent | Create marker after parent |
| `insertNote` | Insert tentative note | Insert note |
| `rollback(beforeNote)` | **Yes**: discard note | Not called |
| `releaseSavepoint(beforeNote)` | Release used marker | Release unneeded marker |
| `insertRequiredItem` | Insert mandatory item | Insert mandatory item |
| `commit()` | Save parent + item | Save parent + note + item |

Key point: in both cases, `releaseSavepoint` is **not a commit**. If `insertRequiredItem` fails, the `catch` block still calls a **full** `rollback()`, even though the marker was already released.

The example chooses a **fail-fast** policy when `releaseSavepoint` is unsupported: an `SQLException` from release triggers a full rollback. This policy is conservative and appropriate when the application has not verified how the driver handles that situation. If the database is verified to support savepoints but lacks a safe release operation, you can choose to omit the release call and let the marker expire when the transaction ends (section 6).

## 5. Savepoint Lifecycle and Common Usage Errors

A savepoint is meaningful only on the **`Connection` and transaction that created it**. `Savepoint` is not an identifier you can obtain from connection A and use on connection B.

| Situation | Consequence or how to handle |
| --- | --- |
| `setSavepoint()` when `autoCommit = true` | Not a valid context for a savepoint under JDBC; may receive `SQLException` |
| Calling `rollback(point)` after `releaseSavepoint(point)` | Marker has been released; cannot rely on it to go back |
| Calling `releaseSavepoint(point)` twice | Second call references an invalidated marker |
| Calling `rollback(point)` with a `Savepoint` from another connection | Wrong marker ownership; may receive `SQLException` |
| Reusing an old marker after `commit()` or full `rollback()` | Old transaction has ended; marker is no longer valid |
| Releasing a marker early while still needing to return to it | Loses ability to roll back to the marker; adjust release timing |
| Calling `releaseSavepoint` on an unsupported driver | May throw `SQLFeatureNotSupportedException` or another `SQLException` |

### Named vs. Unnamed Savepoints

Two ways to create a savepoint:

```java
Savepoint anonymous = connection.setSavepoint();
Savepoint named = connection.setSavepoint("before_note");
```

Both can be passed to `rollback(savepoint)` and `releaseSavepoint(savepoint)`. A named object can return its name via `getSavepointName()`, while an unnamed object can return its numeric identifier via `getSavepointId()`. Calling the getter that does not correspond to the savepoint type may throw `SQLException`; do not use `getSavepointId()` on a named marker to invent business logic. Naming conventions and name length limits depend on the DB. Marker names should be readable internal constants; avoid dynamically constructing names from user input.

### Multiple Nested Savepoints

```text
BEGIN
  operation A
  SAVEPOINT S1
  operation B
  SAVEPOINT S2
  operation C
  ROLLBACK TO S2  -- discard C
  RELEASE S2
  operation D
  RELEASE S1
COMMIT             -- save A, B, D
```

This is still **one transaction**. Rolling back to an earlier marker can invalidate markers created after it depending on DB semantics; releasing a marker can also affect inner nested markers depending on the product. For multi-marker flows, design a clear usage order, avoid holding onto stale `Savepoint` objects, and verify on the target DB.

## 6. Handling Driver Differences and Fallback When Release Is Unavailable

By design, **creating markers and rolling back partially** may be a business requirement, whereas **early release** is mainly a cleanup step for marker state. To support multiple DBs, separate these two requirements:

| Actual capability | Handling approach |
| --- | --- |
| Savepoints unsupported | Stop before DML if business logic requires partial rollback; or change the business flow |
| Both create/rollback and release supported | Call `releaseSavepoint` when the marker is no longer needed |
| Create/rollback supported, but release unsupported | May **omit calling release** and end the transaction normally, if safe behavior is verified on that DB/driver |
| Unknown SQL error during release | Treat as transaction error and perform full rollback rather than ignoring |

If releasing is optional and the driver version has been tested, the application can use a dedicated capability configuration to decide whether to call `releaseSavepoint`:

```java
// This configuration must be verified by integration tests for the target driver/DB.
boolean releaseSupported = configuration.isReleaseSavepointSupported();

Savepoint marker = connection.setSavepoint("after_required_step");
// ... optional SQL part and decision to roll back to marker if needed ...

if (releaseSupported) {
    connection.releaseSavepoint(marker);
}

// Even without release, the marker expires when the transaction ends.
```

`configuration` in the snippet is an illustrative application-provided configuration object, not a JDBC API. There is no standard JDBC metadata method that specifically confirms the release operation, so this value must rely on verified environment capabilities.

When calling the API, a driver might throw `SQLFeatureNotSupportedException` if it does not implement the feature. However, **do not catch every `SQLException` from `releaseSavepoint` and proceed to commit**: the error could come from a corrupted transaction, lost connection, or invalid savepoint object. Even when catching `SQLFeatureNotSupportedException` specifically, only continue if you have verified that calling the API did not put the server-side transaction into an error state. When unsure, full rollback and reporting the error is the safe choice.

Example of a policy that **must be verified** before use in a specific environment:

```java
try {
    connection.releaseSavepoint(marker);
} catch (SQLFeatureNotSupportedException unsupported) {
    // Only continue if the driver has been tested:
    // - the API did not put the server-side transaction into an error state;
    // - the transaction can still commit safely;
    // - leaving the savepoint alive until transaction end is acceptable.
    if (!knownSafeToOmitRelease) {
        throw unsupported;
    }
}
```

Here `knownSafeToOmitRelease` is also a configuration decision, not a built-in JDBC variable. Often the simpler and less surprising approach is to **not call** an operation known to be unsupported by the driver, rather than expecting an exception and assuming the transaction state remains healthy.

### When an Optional SQL Statement Fails

Another important condition: some DBs (for example PostgreSQL) put the transaction into an error state after a failed statement until you roll back to a savepoint or roll back the whole transaction. If an optional step can fail and the business logic wants to continue, you must prepare the marker **before** the statement and **only ignore errors known to be safe for recovery**.

```java
Savepoint beforeOptional = connection.setSavepoint("before_optional");
try {
    performOptionalSql(connection);  // May throw SQLException.
    connection.releaseSavepoint(beforeOptional);
} catch (SQLException failure) {
    // For unclassified errors, fail-fast is safer:
    // propagate the error to the transaction layer for full rollback.
    throw failure;
}
```

The snippet above illustrates a **fail-fast branch**, not an error-recovery pattern: `performOptionalSql` is an illustrative application method. When recovering from a known error—such as violating a specific optional constraint—the logic looks like this:

```java
Savepoint beforeOptional = connection.setSavepoint("before_optional");
try {
    insertOptionalRecord(connection);
} catch (SQLException failure) {
    if (!isExpectedRecoverableFailure(failure)) {
        throw failure; // Outer layer performs full rollback.
    }
    connection.rollback(beforeOptional); // Restore state before the optional step.
    // Record the skipped-optional branch at the business level.
}

connection.releaseSavepoint(beforeOptional); // If supported by driver.
```

Both `insertOptionalRecord` and `isExpectedRecoverableFailure` are illustrative internal application interfaces. `isExpectedRecoverableFailure` must rely on **specific DB error codes/constraints and business policy**, never treating every `SQLException` as ignorable by default. If `rollback(beforeOptional)` fails, the exception must also propagate so the outer layer attempts a full rollback. If release fails, apply the policy above; never silently ignore unknown SQL errors.

## 7. Transaction and Resource Considerations

### `releaseSavepoint` Does Not Release the `Connection`

A savepoint is a transaction marker, while `Connection`, `PreparedStatement`, and `ResultSet` are separate JDBC resources. Releasing a marker **does not** close statements or connections. You still need `try-with-resources` and should only close the connection after ending or attempting to end the transaction.

### Only Operate on a Connection You Own

The `OrderWithOptionalNoteWriter.create()` example opens the connection itself, turns off auto-commit itself, and takes responsibility for commit/rollback. If the application uses a transaction manager or the caller passes a connection already participating in a larger transaction, the repository must **not arbitrarily `commit`, full `rollback`, `close`, or change `autoCommit`**. Instead, the transaction-owning layer decides the boundaries, while inner functions may create savepoints and roll back to markers under a clear contract.

### Do Not Arbitrarily Enable `autoCommit` in `finally`

In JDBC, switching from `autoCommit = false` to `true` while a transaction is active can cause the transaction to be committed. Do not unconditionally use `setAutoCommit(true)` as a cleanup step if rollback just failed. With a connection pool, rely on the pool's connection management and reset contract; when transaction state is unknown, treat the connection as suspect and handle it via the pool's broken-connection eviction mechanism.

### Savepoints Do Not Change the Transaction Isolation Level

A savepoint does not raise the isolation level and does not replace locks, conditional `UPDATE`s, version checks, or uniqueness constraints under concurrent contention. `rollback(savepoint)` may affect locks acquired after the marker according to each DB's rules, and `releaseSavepoint` does not promise to release all locks or immediately return transaction resources to their prior level. If an operation requires correctness while multiple transactions update concurrently, design concurrency control separately.

### Do Not Use Savepoints to "Roll Back" Effects Outside the DB

Savepoints apply only to changes belonging to the transaction of a supporting database connection. They do not recall sent emails, written files, external API calls, or messages published to other systems. For operations spanning multiple systems, you may need an outbox, compensating actions, or another workflow design.

## 8. Practical Testing with the JDBC Driver

Because of differences across DBs/drivers, an integration test suite should verify both **reported support** and **actual behavior**. Test against the exact DB, driver, and table types that will run in deployment.

| Test case | How to test | Expected result |
| --- | --- | --- |
| Savepoint metadata support | Call `connection.getMetaData().supportsSavepoints()` | Returns value matching the test environment |
| Release while keeping changes | `INSERT A` → savepoint → `INSERT B` → release → commit | Both A and B exist |
| Rollback to marker then release | `INSERT A` → savepoint → `INSERT B` → rollback to marker → release → commit | A exists; B does not exist |
| Full rollback after release | Insert A/B → release → insert C causing error → full rollback | No rows from the transaction are committed |
| Using a released savepoint | Release then call `rollback(savepoint)` | Operation is rejected; must not rely on that marker anymore |
| Savepoints unsupported | Environment/driver reports false or rejects API | Operation requiring savepoints stops safely before DML |
| Release unsupported | DB/driver config does not implement release | Choose fail-fast, or omit release per tested policy |
| SQL error after marker | Trigger constraint violation **after** setting savepoint | Roll back to marker for expected error; unexpected error leads to full rollback |
| Commit failure or lost connection | Simulate failure at commit time | Caller receives error; do not assert commit definitely failed |

Example verification after calling `create(501L, 42L, 1001L, "Gift wrap", false)` successfully:

```sql
SELECT * FROM sales_order WHERE order_id = 501;
SELECT * FROM sales_order_note WHERE order_id = 501;
SELECT * FROM sales_order_item WHERE order_id = 501;
```

Expect **one** row in `sales_order`, **no** row in `sales_order_note`, and **one** row in `sales_order_item`. With `acceptNote = true`, the note is present as well. If the order-item insert fails after releasing the marker, query via another connection to confirm **none** of the rolled-back transaction's data exists.

Exceptions during `commit()` must be distinguished from errors in an ordinary statement. If the network drops right at commit time, the application may not know whether the DB committed; do not automatically retry a creation operation without a business key or appropriate duplicate-prevention (idempotency) mechanism.

## 9. Common Misconceptions

| Misconception | What to remember |
| --- | --- |
| "Releasing a savepoint commits the preceding part" | Release only drops the marker; the entire transaction can still roll back |
| "Releasing a savepoint deletes changes after the marker" | To undo, call `rollback(savepoint)` **before releasing** |
| "If `supportsSavepoints() == true`, release will definitely work" | Metadata does not test release separately; it may still fail depending on driver/DB |
| "Not releasing makes the transaction wrong" | Savepoints expire when the transaction ends; early release is useful but not always mandatory |
| "You can take a savepoint from connection A and roll back on B" | A savepoint belongs to the transaction and connection that created it |
| "Any `SQLException` after a savepoint can be ignored" | Only recover known errors and roll back to the proper marker before continuing |
| "Ignoring `releaseSavepoint` errors is safe because it's just cleanup" | An error may indicate a corrupted transaction; classify and verify |
| "Savepoints guarantee identical lock and DDL behavior on all DBs" | Products differ; rely only on tested behavior |

## 10. Exercises and Self-Check Questions

**Exercise 1 — Keep or discard data.** In a transaction, the application inserts A, sets savepoint S, inserts B, calls `releaseSavepoint(S)`, and then `commit()`. Is B saved? What if the final step is changed to a full `rollback()`?

**Answer:** Yes, B is saved if commit succeeds. On a full rollback, both uncommitted A and B are undone; releasing does not protect them from rollback.

**Exercise 2 — API ordering.** Fix the following incorrect snippet:

```java
Savepoint s = connection.setSavepoint();
insertOptionalRecord(connection);
connection.releaseSavepoint(s);
connection.rollback(s); // Wrong: s has already been released.
```

**Hint:** If you need to cancel the optional part, perform `rollback(s)` **before** `releaseSavepoint(s)`, or omit the rollback if you want to keep that part. Afterward, still commit or fully roll back.

**Exercise 3 — Feature support.** Why is checking `supportsSavepoints()` alone insufficient if an application must call `releaseSavepoint()` across different DBs?

**Answer:** JDBC has no separate metadata flag for release; supporting savepoint creation/rollback does not automatically guarantee release works properly. You must verify with integration tests and have a policy when unsupported.

**Exercise 4 — Identifying recoverable errors.** An optional `INSERT` causes a duplicate key error on a known constraint. The application wants to keep the parent operation and continue. What steps are required to proceed safely?

**Hint:** Set a savepoint before the `INSERT`, accurately classify the allowed business error, `rollback(savepoint)`, release the marker if supported, then continue with mandatory statements. If rolling back to the marker fails, perform a full rollback.

**Exercise 5 — No savepoint support.** A DB reports `supportsSavepoints() == false`. A feature requires partial undo while keeping data before the marker. Should you substitute a full `rollback()` and proceed as if the operation succeeded?

**Answer:** No. A full `rollback()` loses the work before the marker as well. You must change the processing flow or use a DB/driver that supports the requirement, and report an error when no equivalent option exists.

## Summary

In JDBC, `Savepoint` helps manage partial rollback points **inside** a transaction. `releaseSavepoint` removes a marker that is no longer needed, but **neither commits nor rolls back data**. Set savepoints after disabling `autoCommit`, use `rollback(savepoint)` when changes after the marker must be undone, release only when done with that marker, and continue managing the overall transaction with `commit()` or `rollback()`. Use `DatabaseMetaData.supportsSavepoints()` for general support checks; because there is no standard separate check for release, rely on integration tests and conservative exception handling on the exact deployment DB/driver.
