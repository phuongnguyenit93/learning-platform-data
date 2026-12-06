# Handling Mixed Results of ResultSets and Update Counts

When using **JDBC (Java Database Connectivity)** to access relational databases, learners usually start with two ways of executing SQL: calling `executeQuery()` for a query returning data rows and calling `executeUpdate()` for an update statement returning the number of affected rows. However, a single execution can produce **multiple consecutive results**, including both `ResultSet` objects and **update counts** (the number of rows updated or affected by a statement).

This situation commonly arises when calling stored procedures, when a DBMS supports returning multiple result sets from a single execution, or when a driver/DBMS allows running statements that yield multiple result types. To handle this properly, JDBC provides a set of methods:

- `Statement.execute()`: starts execution and indicates the **type of the first result**.
- `Statement.getResultSet()`: retrieves the current `ResultSet` if the current result is a row set.
- `Statement.getUpdateCount()`: retrieves the current update count if the current result is an update count.
- `Statement.getMoreResults()`: advances to the next result.

The easiest mistake to make is thinking **`execute()` or `getMoreResults()` returning `false` means "failure" or "no more results"**. A `false` return value can mean the current result is an **update count**, even when that count is `0`.

This lesson in the **SQL Execution** chapter explains the step-by-step mechanism, how to write a loop that does not miss any results, resource management, and limitations that must be verified with the actual DBMS/driver.

## 1. What Can the Results of a Single SQL Execution Consist Of?

Imagine an order-processing procedure performing the following steps:

1. Return the list of items to process.
2. Update the order status.
3. Update inventory.
4. Return a summary table of the new status.

Depending on the DBMS, how the procedure is defined, and the driver, the application might receive an illustrative sequence of results like this:

~~~text
Result 1: ResultSet (3 order-detail rows)
Result 2: Update count = 1
Result 3: Update count = 0
Result 4: ResultSet (1 summary row)
End of results
~~~

**Note:** This is a hypothetical sequence to explain the API, not a promise that procedures on every DBMS will automatically emit an update count for every `UPDATE`. Some DBMSs/drivers suppress, merge, skip, or do not support multiple results; other systems may return additional messages or update counts. Always test the exact procedure and driver.

Two fundamental result types:

| Type | JDBC Representation | How to Retrieve | Example |
| --- | --- | --- | --- |
| **Row set** | `ResultSet` | `getResultSet()` | Two columns `order_id`, `status` with multiple rows |
| **Update count** | `int` (or `long` with large API) | `getUpdateCount()` (or `getLargeUpdateCount()`) | `0`, `1`, `25` |

A `ResultSet` can be **empty** and still be a valid `ResultSet`. Similarly, an **update count of `0`** is a valid result: the statement may have executed without affecting any rows.

An execution may also **produce no results** of either type. In that case, you must detect the end of the sequence using the exact JDBC contract.

## 2. Distinguishing `executeQuery`, `executeUpdate`, and `execute`

| Method | When to Use | Return Value | What Not to Infer |
| --- | --- | --- | --- |
| `executeQuery()` | SQL statement expected to return **a single `ResultSet`** | `ResultSet` | Not used as a loop to traverse multiple result types |
| `executeUpdate()` | `INSERT`/`UPDATE`/`DELETE` or SQL appropriate for an update count | `int` update count or `0` for some non-row-affecting statements | Cannot return a sequence of multiple `ResultSet` objects |
| `execute()` | SQL or procedure that may return an unknown result type or multiple results | `boolean` about the type of the **first result** | `false` does not mean an error |

For `execute()`:

- `true`: the current result is a `ResultSet`; call `getResultSet()`.
- `false`: the current result **is not** a `ResultSet`. You must call `getUpdateCount()` to find out whether it is an update count or there are no more results.
- If `getUpdateCount()` returns `-1` when there is no current `ResultSet`, the result sequence has ended.

When execution fails in the JDBC sense, the API normally **throws `SQLException`**. Therefore, never write `if (!statement.execute()) { throw ...; }` thinking `false` signals failure.

### Example: `execute()` Returns `false` Without an Error

~~~java
String sql = "UPDATE inventory SET quantity = quantity - 1 WHERE id = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 42L);

    boolean firstIsResultSet = ps.execute();
    // Normally: false, because UPDATE produces an update count.

    if (!firstIsResultSet) {
        int count = ps.getUpdateCount();
        System.out.println("Affected " + count + " rows");
    }
}
~~~

For a normal single `UPDATE` statement, `executeUpdate()` should be used because its intent is more direct. This example only illustrates why `false` is not an error.

## 3. The Result Cursor Mechanism of `Statement`

After calling `execute()`, the `Statement`/`PreparedStatement`/`CallableStatement` object points to the **first result**, if any. The result-retrieval methods operate on the **current result**, rather than returning the entire sequence at once.

~~~mermaid
flowchart TD
    A["boolean hasResultSet = statement.execute()"] --> B{"hasResultSet?"}
    B -->|"true"| C["getResultSet(); process/close ResultSet"]
    B -->|"false"| D["int count = getUpdateCount()"]
    D --> E{"count == -1?"}
    E -->|"Yes"| F["End of sequence"]
    E -->|"No"| G["Process update count, including 0"]
    C --> H["hasResultSet = getMoreResults()"]
    G --> H
    H --> B
~~~

Two stopping conditions must be combined:

1. `getMoreResults()` (or the initial `execute()`) returns `false`.
2. `getUpdateCount()` returns `-1`.

**Only when there is both no current `ResultSet` and the update count is `-1` do you know all results have been traversed.** If an update count of `0` is encountered, process it and continue calling `getMoreResults()`.

The loop can be described by state:

| `hasResultSet` | `getUpdateCount()` | Interpretation | Action |
| --- | --- | --- | --- |
| `true` | No need to call | Current `ResultSet` exists | Retrieve and iterate `ResultSet` |
| `false` | `0` | Update count of 0 exists | Record result, continue |
| `false` | Other non-negative integer | Update count exists | Record result, continue |
| `false` | `-1` | No more current result/update count | Stop |

Do not use `getUpdateCount() == 0` to detect termination. A valid `UPDATE ... WHERE ...` statement can easily affect 0 rows.

## 4. Standard Loop to Process All Results

The following example uses **`CallableStatement`** to invoke a hypothetical procedure `process_order(?)`. The `{call ...}` escape syntax is JDBC syntax for stored procedures; whether the procedure returns multiple results and how procedures are created depend on the DBMS.

~~~java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;

public final class MixedResultReader {
    private MixedResultReader() {}

    public static void processOrder(Connection connection, long orderId)
            throws SQLException {

        // Assumes the DBMS has a matching procedure and the driver supports mixed results.
        String sql = "{call process_order(?)}";

        try (CallableStatement cs = connection.prepareCall(sql)) {
            cs.setLong(1, orderId);
            boolean hasResultSet = cs.execute();
            int partNumber = 0;

            while (true) {
                if (hasResultSet) {
                    partNumber++;
                    try (ResultSet rs = cs.getResultSet()) {
                        ResultSetMetaData meta = rs.getMetaData();
                        int columnCount = meta.getColumnCount();
                        System.out.println("Part " + partNumber + ": ResultSet");

                        while (rs.next()) {
                            for (int column = 1; column <= columnCount; column++) {
                                if (column > 1) {
                                    System.out.print(" | ");
                                }
                                System.out.print(rs.getObject(column));
                            }
                            System.out.println();
                        }
                    }
                } else {
                    int updateCount = cs.getUpdateCount();
                    if (updateCount == -1) {
                        break; // No more ResultSet or update count.
                    }

                    partNumber++;
                    System.out.println(
                            "Part " + partNumber
                            + ": update count = " + updateCount);
                }

                // Advance to the next result; false can still be an update count.
                hasResultSet = cs.getMoreResults();
            }
        }
    }
}
~~~

Flow of this example:

1. `cs.execute()` runs the procedure and returns the type of the first result.
2. If it is a `ResultSet`, `getResultSet()` retrieves it and the `rs.next()` loop reads all rows; `try-with-resources` closes it.
3. If it is not a `ResultSet`, `getUpdateCount()` gets the affected row count. `-1` means finished, while `0` is still a valid update count.
4. `getMoreResults()` moves to the next result and the loop continues.
5. `CallableStatement` is closed when leaving the outer block.

The example reads columns using `getObject(column)` to stay independent of the illustrative procedure's schema; real applications should read typed methods such as `getLong`, `getString`, and `getBigDecimal`, and map to DTOs. Printing raw data to the console is suitable only for learning and could expose sensitive information in production.

**Important:** This loop is the correct JDBC algorithm for result navigation, but it does not guarantee every DBMS will emit the sequence "ResultSet, update count, ResultSet." A real procedure and a supporting driver are required; the example cannot run as-is if `process_order` is not defined in the DB.

## 5. Tracing a Result Sequence Step by Step

Suppose a stored procedure is reported by the DBMS in the following order:

~~~text
ResultSet #1   : has 2 rows
Update count #2: 1
Update count #3: 0
ResultSet #4   : has 1 row
End
~~~

The table below traces the loop:

| Step | `hasResultSet` Value | API Result | Action | Done? |
| --- | --- | --- | --- | --- |
| After `execute` | `true` | `getResultSet()` has 2 rows | Read and close row set | No |
| After `getMoreResults` call 1 | `false` | `getUpdateCount() = 1` | Record 1 affected row | No |
| After `getMoreResults` call 2 | `false` | `getUpdateCount() = 0` | Record 0 affected rows | No |
| After `getMoreResults` call 3 | `true` | `getResultSet()` has 1 row | Read and close row set | No |
| After `getMoreResults` call 4 | `false` | `getUpdateCount() = -1` | Stop | Yes |

This is a good mental check: **receiving `false` twice in a row can still represent two different update counts**. If you stop on the first `false`, you lose all remaining results.

Another sequence might **start with an update count** or **start with an empty `ResultSet`**. The standard algorithm still handles it because it checks the current result type rather than assuming a fixed order.

## 6. Common Loop Mistakes

### Mistake A — Treating `execute() == false` as Failure

~~~java
// Semantically wrong: false may simply be an update count.
if (!statement.execute(sql)) {
    throw new IllegalStateException("SQL failed");
}
~~~

JDBC signals execution failures using `SQLException`. The `boolean` return value of `execute` pertains to the **type of the first result**.

### Mistake B — Stopping as Soon as `getMoreResults()` Returns `false`

~~~java
// Wrong: skips update counts in the middle of the sequence.
boolean hasResultSet = statement.execute(sql);
while (hasResultSet) {
    try (ResultSet rs = statement.getResultSet()) {
        // ...
    }
    hasResultSet = statement.getMoreResults();
}
~~~

This snippet only reads consecutive `ResultSet` objects. If the sequence begins with an update count, the loop does not run at all; if an update count appears mid-sequence, it stops too early.

### Mistake C — Treating Update Count `0` as Finished

~~~java
// Wrong: 0 is a valid affected row count.
int count = statement.getUpdateCount();
if (count <= 0) {
    return;
}
~~~

The correct stopping condition in the result-traversal pattern is `count == -1` **in the non-`ResultSet` branch**.

### Mistake D — Forgetting to Advance to the Next Result

~~~java
// Wrong: may loop infinitely on the same result/update count.
while (true) {
    int count = statement.getUpdateCount();
    if (count == -1) {
        break;
    }
    System.out.println(count);
    // Missing statement.getMoreResults().
}
~~~

`getUpdateCount()` is a method that **reads** the current result. It does not advance to the next result. `getMoreResults()` performs the transition.

### Mistake E — Calling `getResultSet()` After Every `getMoreResults()`

If `getMoreResults()` returns `false`, the result may be an update count. `getResultSet()` usually returns `null` in that case; never call `rs.next()` without first confirming there is a row set.

## 7. `ResultSet` Lifecycle When There Are Multiple Results

A `ResultSet` may be tied to server-side cursors and resources. When moving to the next result, you must determine what to do with the current row set.

Per the JDBC contract, the **no-argument `getMoreResults()`** method closes the current `ResultSet` by default when moving to the next result. However, you should **close it explicitly** with `try-with-resources` immediately after finishing reading so the code has clear resource boundaries.

JDBC also provides an overload:

~~~java
boolean nextIsResultSet =
        statement.getMoreResults(Statement.CLOSE_CURRENT_RESULT);
~~~

Standard options:

| Constant | Meaning |
| --- | --- |
| `Statement.CLOSE_CURRENT_RESULT` | Closes the current `ResultSet` when advancing |
| `Statement.KEEP_CURRENT_RESULT` | Keeps the current `ResultSet` open if supported by the driver |
| `Statement.CLOSE_ALL_RESULTS` | Closes all `ResultSet` objects previously opened by this statement before advancing |

If you need to keep multiple `ResultSet` objects open simultaneously, check:

~~~java
boolean supportsMultipleOpenResults =
        connection.getMetaData().supportsMultipleOpenResults();
~~~

Do not keep multiple row sets open merely for convenience when most applications can read, map, and close each result individually. **`KEEP_CURRENT_RESULT` is not guaranteed to be available on every driver**, and long-lived open cursors can hold DBMS resources or block statement/connection reuse.

### Why Finish Reading or Close `ResultSet` Before Advancing?

Some drivers **stream data over the network** instead of loading all rows into memory. If the application is halfway through reading the first result set and calls `getMoreResults()`, the driver may have to discard/drain the remaining rows or exhibit driver-specific behavior. For large queries, that operation can waste time, network bandwidth, and resources.

The safe design is: decide whether the business logic needs all rows; intentionally read/close the current set; and only then advance to the next result. Never keep a cursor after closing the statement or connection.

## 8. Can `PreparedStatement` Be Used Instead of `CallableStatement`?

Yes. The methods for managing multiple results are defined on `Statement` and also apply to `PreparedStatement`/`CallableStatement` when supported by the driver:

~~~java
String sql = "/* specific SQL supported by the DBMS to return multiple results */";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    boolean hasResultSet = ps.execute();
    while (true) {
        if (hasResultSet) {
            try (ResultSet rs = ps.getResultSet()) {
                while (rs.next()) {
                    // Read current result.
                }
            }
        } else {
            int count = ps.getUpdateCount();
            if (count == -1) {
                break;
            }
            // Handle update count, including 0.
        }
        hasResultSet = ps.getMoreResults();
    }
}
~~~

This skeleton example has no concrete SQL because **the ability to return multiple result types varies across DBMSs**. With `PreparedStatement`, bind all parameters via `setXxx` before calling `execute()` as usual.

Do not assume that simply concatenating:

~~~sql
SELECT ...;
UPDATE ...;
SELECT ...;
~~~

will let every driver execute and return three results in one call. Some drivers **disallow multiple statements in one command**, some require special configuration, and enabling multi-statement execution can carry security implications. Prefer DBMS-appropriate APIs, stored procedures with clear contracts, or splitting statements into separate calls managed within a transaction.

## 9. `CallableStatement`: Mixed Results and OUT Parameters

Stored procedures can also return **OUT parameters** alongside `ResultSet` objects and update counts. These are three distinct information channels:

- **`ResultSet`:** a tabular dataset with rows and columns.
- **Update count:** the affected row count of an update-type result.
- **OUT parameter:** a value assigned by the procedure to an output parameter.

Illustrative example of a procedure with an input parameter and an integer output parameter:

~~~java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;

public static int executeProcedure(Connection connection, long orderId)
        throws SQLException {
    // Run only if the DBMS has a procedure with the corresponding input/output contract.
    String call = "{call process_order_with_status(?, ?)}";
    try (CallableStatement cs = connection.prepareCall(call)) {
        cs.setLong(1, orderId);
        cs.registerOutParameter(2, Types.INTEGER);

        boolean hasResultSet = cs.execute();
        while (true) {
            if (hasResultSet) {
                try (ResultSet rs = cs.getResultSet()) {
                    while (rs.next()) {
                        // Process each row.
                    }
                }
            } else {
                int updateCount = cs.getUpdateCount();
                if (updateCount == -1) {
                    break;
                }
                // Process update count.
            }
            hasResultSet = cs.getMoreResults();
        }

        return cs.getInt(2); // OUT parameter, after processing results.
    }
}
~~~

The example reads **results/update counts first, OUT parameters afterward**, which suits many drivers and procedures. However, some DBMSs have different rules, or a procedure cannot simultaneously return all of these result types in this manner. Check driver documentation regarding `CallableStatement`, OUT parameters, and multiple result sets.

Do not treat an OUT parameter as an update count. The value returned by `cs.getInt(2)` comes from the parameter registered via `registerOutParameter`, not from `getUpdateCount()`.

## 10. What Are the Limitations of Update Counts?

`getUpdateCount()` returns an `int` for the **current update result**. Under the JDBC contract, `-1` is used when there is no current update count (for example, when positioned at a `ResultSet` or when results are exhausted). Therefore:

- `0` can indicate a valid statement that affected no rows.
- `1` can indicate one row was affected.
- Some DBMSs distinguish between "matched rows" and "rows whose values actually changed"; how counts are reported can depend on the driver/configuration.
- Some non-DML statements may produce an update count of `0` or no count per DBMS rules.
- An update count **is not** a generic success/failure status code for all business logic.

If the system might update more rows than the `int` limit, newer JDBC provides `getLargeUpdateCount()` returning `long` and corresponding methods such as `executeLargeUpdate()`. Driver support must be verified; do not replace `getUpdateCount()` with a cast to `long` and assume the limit has been removed.

### Do Not Confuse with Batch Update Counts

`executeBatch()` returns an **array of counts** corresponding to the statements in the batch:

~~~java
int[] counts = statement.executeBatch();
~~~

In a batch, JDBC may use special values such as `Statement.SUCCESS_NO_INFO` (executed successfully but row count unknown) and `Statement.EXECUTE_FAILED` (statement failed in the applicable batch reporting mode). These values **are not** the `-1` stopping rule of the `getUpdateCount()` loop, and when a batch errors out, `BatchUpdateException` may occur.

Do not use a `getMoreResults()` loop to replace handling the batch result array. The two APIs have different result models.

### Do Not Confuse with Auto-Generated Keys

When executing an `INSERT` and needing to read new keys, JDBC provides `getGeneratedKeys()`, typically used together with `Statement.RETURN_GENERATED_KEYS` as supported by the driver:

~~~java
String sql = "INSERT INTO customer (name) VALUES (?)";
try (PreparedStatement ps = connection.prepareStatement(
        sql, Statement.RETURN_GENERATED_KEYS)) {
    ps.setString(1, "Lan");
    ps.executeUpdate();
    try (ResultSet keys = ps.getGeneratedKeys()) {
        if (keys.next()) {
            long newId = keys.getLong(1);
            System.out.println(newId);
        }
    }
}
~~~

`getGeneratedKeys()` is a **separate** mechanism for retrieving generated key values; never assume this result set will appear as an element in the `getMoreResults()` sequence. Support, types, and number of key columns depend on the DBMS/driver.

## 11. Transactions and Errors When Handling Multiple Results

A single `execute()` call can trigger data changes. Receiving a `ResultSet` or an update count **does not mean all changes have been committed according to business requirements**. Transactions must be managed across appropriate boundaries.

With `autoCommit=false`, if a procedure performs multiple modifications, the application must decide to `commit()` once all results have been processed and all business conditions are met. If reading a result set, update count, or OUT parameter fails midway, `rollback()` is normally needed to abort the transaction within what the DBMS permits.

~~~java
boolean originalAutoCommit = connection.getAutoCommit();
connection.setAutoCommit(false);
try {
    // Call procedure and iterate through the entire result sequence.
    // Check business conditions before accepting.
    connection.commit();
} catch (SQLException | RuntimeException failure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        failure.addSuppressed(rollbackFailure);
    }
    throw failure;
} finally {
    // Restore only after the transaction has been explicitly handled.
    connection.setAutoCommit(originalAutoCommit);
}
~~~

This is a pattern illustrating transaction boundaries, not a self-contained runnable snippet since `connection` is declared outside. If using a framework transaction manager, let the framework own commit/rollback. Restoring state when rollback/commit fails must follow the connection pool's mechanism; never assume the connection is still safe for reuse.

**DBMS note:** stored procedures can have their own transaction rules; some statement types perform an implicit commit or do not run inside transactions the way you expect. Verify those semantics before assuming `rollback()` always cancels every effect.

### Errors Appearing After Several Results

A procedure may return the first row set and then raise an error while executing a subsequent part. Therefore:

- Successfully receiving the first `ResultSet` **does not prove** subsequent results succeeded.
- `SQLException` can arise in `execute()`, `ResultSet.next()`, `getMoreResults()`, `getUpdateCount()`, or other calls, depending on the driver.
- Do not conclude business success merely because a positive update count was received from one step.
- Thoroughly traverse and verify all results required by the business contract before completing the transaction.

## 12. Checking DBMS and JDBC Driver Support

JDBC defines a common API, but it does not guarantee every driver produces and reports every kind of result sequence.

`DatabaseMetaData` provides the following methods:

~~~java
import java.sql.DatabaseMetaData;

DatabaseMetaData meta = connection.getMetaData();

System.out.println("supportsMultipleResultSets="
        + meta.supportsMultipleResultSets());
System.out.println("supportsMultipleOpenResults="
        + meta.supportsMultipleOpenResults());
~~~

These two capabilities are distinct:

- `supportsMultipleResultSets()` indicates whether the driver supports returning **multiple result sets** from a single execution.
- `supportsMultipleOpenResults()` indicates whether multiple `ResultSet` objects from one statement can be kept open simultaneously.

Even when the driver returns `true`, a specific procedure is not guaranteed to automatically emit update counts in the order you expect. Conversely, metadata alone cannot describe all limitations of stored procedures, driver configurations, streaming modes, or DBMS versions.

When this capability is needed in production, run an integration test **on the exact driver and DBMS version being deployed**, executing a well-defined procedure that:

1. Returns a `ResultSet` with data.
2. Has a step producing an update count (if the DBMS/driver supports reporting it).
3. Has a step affecting 0 rows.
4. Returns another `ResultSet`.
5. Ends the result sequence.

Record the sequence the driver actually emits, including cases where it merges or suppresses counts. If the DBMS has no way to provide such a sequence, design a different contract (such as a combined result set or OUT parameters) instead of relying on unsupported behavior.

## 13. Testing the Loop and Expected Outcomes

With a controllable mixed-result source in a test environment, verify at least these cases:

| Case | Result Sequence to Simulate/Test | Expectation |
| --- | --- | --- |
| Single result set only | `ResultSet → end` | Read all rows, do not erroneously use update count |
| Single update count only | `3 → end` | Record 3 affected rows |
| Update count of 0 | `0 → end` | Record 0, still advance to end |
| Empty row set | `ResultSet (0 rows) → end` | Recognize ResultSet type properly, do not treat as immediately ended |
| Mixed and interleaved | `ResultSet → 2 → 0 → ResultSet → end` | Record all four parts in exact order |
| Starts with update count | `1 → ResultSet → end` | Do not skip the subsequent ResultSet |
| Procedure throws error mid-way | `ResultSet → SQLException` | Capture error, manage rollback/cleanup |
| Driver does not support multiple results | Single result or feature error | Handle per driver contract, do not expect nonexistent results |

With the Java loop, you can record `partNumber` and result type in order to compare against the procedure contract; do not write sensitive content to logs. Ensure `ResultSet`, `Statement`, and `Connection` are closed across all branches.

### Self-Assessment Questions

1. Why is `execute()` returning `false` not an error?
2. When `getMoreResults()` returns `false`, why must `getUpdateCount()` still be called?
3. How does an update count of `0` differ from `-1`?
4. Why should the current `ResultSet` be read or closed before moving to the next result?
5. How do `getGeneratedKeys()` and `executeBatch()` differ from the `getMoreResults()` mechanism?
6. What must be verified before assuming a stored procedure on a DBMS will return update counts interleaved with result sets?

## 14. Checklist for Applying to JDBC Code

1. Choose `executeQuery()` or `executeUpdate()` if only a single known result type is needed; use `execute()` when a mixed sequence must be handled.
2. Read the `boolean` from `execute()`/`getMoreResults()` as a **flag indicating whether the current result is a `ResultSet`**.
3. If it is a `ResultSet`, call `getResultSet()`, read, and close the row set.
4. If it is not a `ResultSet`, call `getUpdateCount()`; **only `-1` marks the end**.
5. For `0` or positive update counts, process the result and call `getMoreResults()` to continue.
6. Ensure each current result is processed exactly once; do not loop infinitely by forgetting `getMoreResults()`.
7. Close `ResultSet`/`Statement` within their lifecycle; check streaming and support for multiple open results.
8. Distinguish update counts, batch counts, generated keys, and OUT parameters.
9. Manage commit/rollback for the entire business unit; handle errors that can occur after several results.
10. Test the exact result sequence on the target DBMS/driver planned for deployment.

**Remember the two-step rule:** after each `execute()` or `getMoreResults()`, if the result is `true`, read `ResultSet`; if `false`, read `getUpdateCount()`. **Stop only when there is no `ResultSet` and the update count equals `-1`.** This is the key to accurately handling mixed results in JDBC without missing subsequent updates or datasets.
