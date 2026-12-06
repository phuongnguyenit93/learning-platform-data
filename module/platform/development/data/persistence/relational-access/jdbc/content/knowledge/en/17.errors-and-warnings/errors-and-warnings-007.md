# Handling BatchUpdateException and Statement Update Counts

In **JDBC**, executing multiple write operations in a *batch* reduces round trips between a Java application and a relational database. Instead of calling `executeUpdate()` for each statement, the application adds multiple parameter sets via `PreparedStatement.addBatch()` and then calls `executeBatch()`. However, when a statement mid-batch fails, the application must know **which statements were processed, which failed, what can be concluded from the returned counts, and how to end the transaction**.

In the **Errors and Warnings** chapter, this lesson examines `java.sql.BatchUpdateException`, a subclass of `SQLException`. The focus is on `getUpdateCounts()`, the two special codes `Statement.SUCCESS_NO_INFO` and `Statement.EXECUTE_FAILED`, differences across drivers on error, and how to roll back and record diagnostics. Examples use `DataSource`, `Connection`, `PreparedStatement`, parameterized SQL, and standard JDBC APIs.

## 1. Why Must Batch Counts Be Handled Specially?

A batch of four inventory update requests might look like this:

| Position in Batch (Java Index) | Request | Expected Result |
| ---: | --- | --- |
| `0` | Deduct 2 units from product `101` | Updates 1 row |
| `1` | Deduct 1 unit from product `102` | Updates 1 row |
| `2` | Deduct 5 units from product `103` | May fail or have insufficient stock |
| `3` | Deduct 1 unit from product `104` | Updates 1 row |

If all statements complete, `executeBatch()` returns an `int[]` array in **the order statements were added via `addBatch()`**. With a driver capable of counting rows, an illustrative result is:

```java
int[] updateCounts = {1, 1, 1, 1};
```

If one statement fails, `executeBatch()` may throw `BatchUpdateException`. Unlike `executeUpdate()` which returns only a single count, this exception provides **count information for the items in the batch** for the application to analyze.

**Separate three concepts:** (1) whether the driver reported the statement executed or failed, (2) how many rows were affected, and (3) whether the transaction has `commit`ted or not. A statement with a count of `1` **has not necessarily committed**; conversely, a valid `UPDATE` can affect `0` rows because `WHERE` did not match, without any SQL error occurring.

## 2. Catching the Exception and Retrieving Update Counts

`BatchUpdateException` inherits from `SQLException`, so you can read `SQLState`, the DBMS-specific error code, and the next exception chain. In particular, it provides:

| API | Meaning |
| --- | --- |
| `BatchUpdateException.getUpdateCounts()` | `int[]` array recording results of batch statements per driver-supplied info when the error occurred. |
| `BatchUpdateException.getLargeUpdateCounts()` | `long[]` array for cases requiring large counts; typically used with `executeLargeBatch()` when supported by driver. |
| `SQLException.getSQLState()` | SQL state code, useful for standard and DBMS-specific error classification. |
| `SQLException.getErrorCode()` | Vendor-specific error code, if supplied by driver. |
| `SQLException.getNextException()` | Next SQL exception in the driver-created chain, which may contain detailed causes for failed items. |

Minimal example:

```java
import java.sql.BatchUpdateException;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;

try {
    int[] counts = statement.executeBatch();
    // Use counts to check business conditions.
} catch (BatchUpdateException failure) {
    int[] partialCounts = failure.getUpdateCounts();

    System.err.println("SQLState: " + failure.getSQLState());
    System.err.println("DBMS error code: " + failure.getErrorCode());
    System.err.println("Reported result count: "
            + (partialCounts == null ? 0 : partialCounts.length));

    // Rollback belongs to Connection/transaction management.
    throw failure;
}
```

In the snippet above, `statement` is a `PreparedStatement` already created and populated with batch items. The snippet illustrates only the error-catching branch; complete transaction management appears in section 5. When classifying errors, **catch `BatchUpdateException` before `SQLException`** because it is a subtype of `SQLException`.

## 3. Interpreting Each Element of getUpdateCounts()

An element of the result array has the following key values:

| Value | JDBC Meaning | Safe Interpretation |
| --- | --- | --- |
| `0` | Statement executed, zero rows affected (for update operations). | Not automatically an SQL error; `WHERE` may simply not have matched. Check whether business rules require 1 row. |
| `1`, `2`, … | Number of affected rows reported by driver. | Can verify expected row count; does not equate to `commit`. |
| `Statement.SUCCESS_NO_INFO` (`-2`) | Statement executed successfully, but driver cannot report row count. | Must not be treated as `0` or `1`; if knowing exact 1-row impact is mandatory, info is insufficient to confirm. |
| `Statement.EXECUTE_FAILED` (`-3`) | Statement failed; may appear in the exception's array when driver continues processing after error. | Mark failure at that exact position; do not count as success. |

Example checking each value:

```java
import java.sql.Statement;

static String describeCount(int count) {
    if (count == Statement.SUCCESS_NO_INFO) {
        return "Succeeded, row count unknown";
    }
    if (count == Statement.EXECUTE_FAILED) {
        return "Failed";
    }
    if (count >= 0) {
        return "Affected " + count + " row(s)";
    }
    return "Unrecognized value: " + count;
}
```

**Do not blindly sum all array elements** to calculate total rows: if `-2` or `-3` is present, summing produces nonsense numbers. Sum only non-negative values while separately recording the count of successes with unknown row count, failures, and positions without results.

### When the Driver Stops Immediately vs. Continues After Error

The JDBC specification allows drivers two ways to handle a failed statement in a batch:

**Case A — stop at failed statement:** If the statement at index `2` failed, the array may contain results only for preceding statements:

```java
int[] partialCounts = {1, 1};
```

In this case, `partialCounts.length == 2`. Position `2` caused an error; position `3` has no result reported in the array. **Do not automatically treat missing array positions as succeeded or committed.**

**Case B — continue after failed statement:** The driver keeps processing remaining statements and provides an element for each statement:

```java
int[] partialCounts = {
    1, 1, Statement.EXECUTE_FAILED, 1
};
```

In this case, element `2` explicitly notes failure, and element `3` reports the subsequent processing result. However, many DBMSs mark the entire transaction failed after an SQL statement fails; **do not infer from the count array that every statement reported as successful will persist in the DB after the transaction ends**.

When a driver continues after error, `getUpdateCounts()` has a length matching all statements in the batch and marks failed ones with `EXECUTE_FAILED`. When a driver stops at the first error, the array usually reflects only preceding successful statements. Therefore, **do not write logic depending on an assumption that all drivers choose the same behavior**.

## 4. Matching Counts to the Right Statements and Parameters

Element positions in `getUpdateCounts()` match the order of `addBatch()` calls on `Statement` or `PreparedStatement`. Array values are accessed using **0-based indices**, unlike `?` parameter indices in `PreparedStatement.setXxx(...)` which are **1-based**.

```java
String sql = "UPDATE inventory "
           + "SET available = available - ? "
           + "WHERE product_id = ? AND available >= ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    // Batch item 0: deduct 2 units of product 101.
    ps.setInt(1, 2);
    ps.setLong(2, 101L);
    ps.setInt(3, 2);
    ps.addBatch();

    // Batch item 1: deduct 1 unit of product 102.
    ps.setInt(1, 1);
    ps.setLong(2, 102L);
    ps.setInt(3, 1);
    ps.addBatch();

    int[] counts = ps.executeBatch();
    // counts[0] reflects request for 101, counts[1] reflects 102.
}
```

Keep an input list in **the exact same order** as the `addBatch()` calls if you need to report "request #3 had an issue." Use the index to look up **an internal request ID or product ID** when logging, avoiding logging full SQL with interpolated parameters, passwords, payment details, or personal data.

If a batch has an SQL condition like `available >= ?`, a count of `0` may be a business signal for "insufficient stock" or "product does not exist," **not a `BatchUpdateException`**. Consequently, even when `executeBatch()` returns normally, check whether `counts[i]` satisfies business conditions.

## 5. Complete Example: Rolling Back the Entire Batch on Error

Suppose the database has the table:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);
```

The application wants to deduct inventory across multiple requests, **accepting only when every request updates exactly one row**. If any statement violates an SQL constraint, fails to match, or the driver provides insufficient counts for verification, the entire transaction must `rollback`.

```java
import java.sql.BatchUpdateException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

public final class InventoryBatchService {
    private final DataSource dataSource;

    public InventoryBatchService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void reserve(List<Reservation> requests) throws SQLException {
        Objects.requireNonNull(requests, "requests");
        if (requests.isEmpty()) {
            return;
        }
        // Validate input before borrowing a Connection.
        for (Reservation request : requests) {
            Objects.requireNonNull(request, "Batch item must not be null");
            if (request.productId <= 0 || request.quantity <= 0) {
                throw new IllegalArgumentException("Invalid product ID or quantity");
            }
        }

        String sql = "UPDATE inventory "
                   + "SET available = available - ? "
                   + "WHERE product_id = ? AND available >= ?";

        try (Connection connection = dataSource.getConnection()) {
            // This example owns the transaction and expects pool to return autoCommit=true.
            if (!connection.getAutoCommit()) {
                throw new SQLException("Example requires autoCommit=true at start");
            }
            connection.setAutoCommit(false);

            boolean transactionEnded = false;
            Throwable originalFailure = null;
            try {
                try (PreparedStatement statement =
                             connection.prepareStatement(sql)) {
                    for (Reservation request : requests) {
                        statement.setInt(1, request.quantity);
                        statement.setLong(2, request.productId);
                        statement.setInt(3, request.quantity);
                        statement.addBatch();
                    }

                    int[] counts = statement.executeBatch();
                    if (counts.length != requests.size()) {
                        throw new SQLException("Missing update counts for batch");
                    }
                    for (int i = 0; i < counts.length; i++) {
                        // Business requirement: must confirm exactly 1 row.
                        // SUCCESS_NO_INFO (-2) is insufficient to confirm this.
                        if (counts[i] != 1) {
                            throw new SQLException(
                                    "Batch item at index " + i
                                    + " did not update exactly 1 row: " + counts[i]);
                        }
                    }
                }

                connection.commit();
                transactionEnded = true;
            } catch (BatchUpdateException failure) {
                originalFailure = failure;
                reportBatchFailure(failure, requests.size());
                transactionEnded = rollbackPreserving(connection, failure);
                throw failure;
            } catch (SQLException | RuntimeException failure) {
                originalFailure = failure;
                transactionEnded = rollbackPreserving(connection, failure);
                throw failure;
            } finally {
                if (transactionEnded) {
                    // Restore to true only after the transaction has ended.
                    try {
                        connection.setAutoCommit(true);
                    } catch (SQLException resetError) {
                        if (originalFailure != null) {
                            originalFailure.addSuppressed(resetError);
                        } else {
                            throw resetError;
                        }
                    }
                }
                // If commit/rollback outcome could not be confirmed,
                // do not force autoCommit=true; pool must manage broken connections.
            }
        }
    }

    private static boolean rollbackPreserving(
            Connection connection, Throwable failure) {
        try {
            connection.rollback();
            return true;
        } catch (SQLException rollbackError) {
            failure.addSuppressed(rollbackError);
            return false;
        }
    }

    private static void reportBatchFailure(
            BatchUpdateException failure, int batchSize) {
        int[] counts = failure.getUpdateCounts();
        int available = (counts == null) ? 0 : counts.length;
        System.err.println("Batch failed, SQLState="
                + failure.getSQLState()
                + ", vendorCode=" + failure.getErrorCode());

        for (int i = 0; i < batchSize; i++) {
            String result;
            if (i >= available) {
                result = "No count available; check error context";
            } else if (counts[i] == Statement.SUCCESS_NO_INFO) {
                result = "Succeeded, row count unknown";
            } else if (counts[i] == Statement.EXECUTE_FAILED) {
                result = "Failed";
            } else if (counts[i] >= 0) {
                result = "Row count: " + counts[i];
            } else {
                result = "Unrecognized code: " + counts[i];
            }
            System.err.println("Batch[" + i + "]: " + result);
        }
    }

    public static final class Reservation {
        public final long productId;
        public final int quantity;

        public Reservation(long productId, int quantity) {
            this.productId = productId;
            this.quantity = quantity;
        }
    }
}
```

Example calling the service (with `dataSource` already configured):

```java
import java.util.Arrays;

InventoryBatchService service = new InventoryBatchService(dataSource);
service.reserve(Arrays.asList(
        new InventoryBatchService.Reservation(101L, 2),
        new InventoryBatchService.Reservation(102L, 1),
        new InventoryBatchService.Reservation(103L, 5)
));
```

Key takeaways from the example:

1. `setAutoCommit(false)` **before sending the batch** so all changes belong to the same transaction. If `autoCommit=true`, some statements may already have committed individually and a later `rollback` cannot undo previous commits.
2. When `executeBatch()` returns normally, the program still checks `counts.length` and each element. Here, both `0` and `SUCCESS_NO_INFO` fail to satisfy "definitely updated exactly one row."
3. When `BatchUpdateException` is thrown, the program reads `getUpdateCounts()` for diagnostics, attempts `rollback`, and rethrows the exception. **Do not retry just the item with a failed count inside a broken transaction.**
4. The `catch (SQLException | RuntimeException)` branch handles count-check failures, `commit` failures, and other JDBC errors. If rollback also fails, `addSuppressed` preserves the original error.
5. Only restore `autoCommit=true` after knowing the transaction ended with a successful `commit` or `rollback`. Errors when restoring configuration are attached to the original failure if present; with a real connection pool, rely on pool reset/eviction mechanisms.

**Important limitation:** if `commit()` throws a connection loss error, the `commit` outcome may be **indeterminate**. Even calling `rollback()` afterward does not let the application infer the transaction was definitely not committed. For critical business operations, you need a request identifier and checking/idempotency mechanisms before retrying. The example also assumes the application manages transactions directly; when using a framework transaction manager, delegate `commit`/`rollback` authority to that component.

## 6. Reading the SQLException Chain to Find the Root Cause

`getUpdateCounts()` only reveals **execution status**. To understand causes such as invalid foreign key, primary key duplicate, or connection drop, also inspect the `SQLException` chain:

```java
import java.sql.BatchUpdateException;
import java.sql.SQLException;

static void reportSqlExceptions(BatchUpdateException failure) {
    SQLException current = failure;
    int index = 0;
    while (current != null) {
        System.err.println("SQLException[" + index + "]: "
                + "SQLState=" + current.getSQLState()
                + ", vendorCode=" + current.getErrorCode());
        current = current.getNextException();
        index++;
    }
}
```

Examples of common `SQLState` classes: `23` (integrity constraint violation), `08` (connection error), and `40` (transaction rollback per standard SQL error classes). This is **not a complete mapping table for every driver**; many DBMSs have vendor-specific codes or rules. Classify errors based on the documentation of the DBMS in use, rather than relying solely on which position had count `-3`.

The `getNextException()` chain differs from `Throwable.getCause()` and the `getSuppressed()` list. During JDBC handling, you sometimes need to inspect all three sources to find the root error, detailed driver info, and errors arising during rollback/resource closing.

When integrating into a real logging system, log **event code, SQLState, vendor code, batch index, count, and correlation ID**. Avoid logging sensitive parameter data; `getMessage()` content sometimes includes SQL or driver-generated data values and must be vetted before logging.

## 7. When to Use executeLargeBatch and getLargeUpdateCounts?

Since JDBC 4.2, `Statement.executeLargeBatch()` returns `long[]` to represent row counts larger than `int` limits. When this method throws `BatchUpdateException`, you can read `getLargeUpdateCounts()`:

```java
import java.sql.BatchUpdateException;
import java.sql.Statement;

try {
    long[] counts = statement.executeLargeBatch();
    for (long count : counts) {
        if (count == Statement.SUCCESS_NO_INFO) {
            System.out.println("Succeeded, row count unknown");
        } else if (count >= 0) {
            System.out.println("Row count: " + count);
        }
    }
} catch (BatchUpdateException failure) {
    long[] counts = failure.getLargeUpdateCounts();
    // Interpret in exact batch order; EXECUTE_FAILED is still -3.
    throw failure;
}
```

Here `statement` is a `Statement` or `PreparedStatement` loaded with a batch. Use `getLargeUpdateCounts()` when handling results of `executeLargeBatch()` to avoid depending on `int[]` when row counts may be large; the driver must still support the relevant APIs. Special values `SUCCESS_NO_INFO` and `EXECUTE_FAILED` retain the same meaning.

When using `executeLargeBatch()`, inspect all `long` values thoroughly and handle errors/rollback just like `executeBatch()`; the snippet above illustrates reading large counts only.

## 8. Common Pitfalls When Handling Batch Errors

| Mistake | Why Is It Dangerous? | Correct Practice |
| --- | --- | --- |
| Reading `getUpdateCounts()` and treating every missing position as definitely failed. | Array may be truncated when driver stops; missing results cannot replace rollback/commit status. | Explicitly record "no count available," check driver behavior and transaction state. |
| Treating `-2` as `0` rows. | `SUCCESS_NO_INFO` means the command **succeeded** without an exact row count. | Handle as an unknown-count result. |
| Treating `-3` as a negative row count when summing totals. | `EXECUTE_FAILED` is a failure code, not a quantity. | Branch on `Statement` constants before aggregating. |
| Catching only `SQLException` and ignoring `BatchUpdateException` counts. | Loses position/parameter-set details reported by the driver. | Catch the subtype first, inspect `getUpdateCounts()`, then rethrow or report upward. |
| Calling `commit` even when one statement failed while others succeeded. | Can result in a partially applied batch. | If business rules require all-or-nothing, use one transaction and roll back completely. |
| Leaving `autoCommit=true` and thinking prior commands can be rolled back. | Some commands may already have committed individually. | Set manual transaction **before** batch if atomicity is needed. |
| Assuming normal `executeBatch()` means exactly one row updated. | `0` and `SUCCESS_NO_INFO` may fail business rules. | Validate each count against expectations. |
| Blindly retrying after connection/`commit` error. | May duplicate effects when commit outcome is unclear. | Use idempotency mechanisms, state checks, and bounded retries. |
| Reusing the old batch after error without controlling state. | May repeat already executed statements or lose clear ordering. | Close/recreate statement; if retrying, create a **new transaction** with re-verified input data. |
| Logging all parameters, interpolated SQL, and business data. | Exposes sensitive information in logs. | Log reference IDs, indices, and error codes; protect sensitive data. |

### How Does BatchUpdateException Differ from SQLWarning?

`SQLWarning` represents a JDBC warning and is normally read via `getWarnings()` on `Connection`, `Statement`, or `ResultSet`. Warnings **do not mean a batch failed**. Conversely, `BatchUpdateException` is an exception signaling an error during batch processing and typically requires an explicit rollback or recovery decision. Do not ignore the exception just because other statements in the batch have positive counts.

To manage warnings, use `clearWarnings()` according to the JDBC processing lifecycle to avoid re-reading stale warnings; do not use it to "erase" or recover a failed transaction.

## 9. Practice Scenario and Self-Check

Suppose an application has four `UPDATE` statements in a batch and requires **all of them to update exactly one row**. After `executeBatch()`, the program catches `BatchUpdateException`.

**Case 1:**

```java
int[] counts = {1, 1};
```

**Case 2:**

```java
int[] counts = {1, Statement.SUCCESS_NO_INFO,
                Statement.EXECUTE_FAILED, 1};
```

Answer the following:

1. For case 1, what does the count array definitely say about the first two commands? Can you conclude the fourth command ran, or that all changes committed?
2. For case 2, what do the three values `1`, `-2`, and `-3` mean? Which position did the driver report as failed?
3. Why does `SUCCESS_NO_INFO` not satisfy the rule "definitely updated exactly one row," even though JDBC considers that statement executed successfully?
4. If `executeBatch()` does not throw an exception but returns `{1, 0, 1, 1}`, should the service `commit` or `rollback` under the given rule?
5. If `rollback()` also throws `SQLException`, how do you preserve both the original batch error and the rollback error?

**Guided answers:** (1) The driver reports the first two statements processed with count `1`; the remaining positions have no counts in the exception, and none can be assumed committed. (2) `1`: row count; `-2`: succeeded with unknown row count; `-3`: failed at index `2`. (3) SQL success does not prove exact row count; business logic must decide whether an unknown result is acceptable. (4) `rollback`, because the second item updated `0` rows, violating the condition. (5) Use `addSuppressed(rollbackError)` on the original exception, then rethrow the original exception.

**Remember:** `BatchUpdateException.getUpdateCounts()` is a **per-item batch diagnostic tool**, with `Statement.SUCCESS_NO_INFO = -2`, `Statement.EXECUTE_FAILED = -3`, and non-negative numbers as reported row counts. Error handling differs among drivers, so preserve command order, read array length accurately, check the `SQLException` chain, and terminate transactions explicitly. **Counts do not replace `commit`/`rollback`**, and rollback is the right choice when business rules require the entire batch to succeed together.
