# Traversing Multiple Results with `getMoreResults`

## 1. A Single SQL Execution Can Produce Multiple Results

In **JDBC (Java Database Connectivity)**, the Java API for accessing relational databases, an SQL call normally returns **one** row set (`ResultSet`) or **one** affected row count (*update count*). However, depending on the database, driver, and statement type, **a single execution** can produce **multiple consecutive results**.

For example, a stored procedure that generates a report might perform the following steps:

1. Return the list of orders to process: the first result is a `ResultSet`.
2. Update order statuses: the next result is an update count.
3. Return a summary list after the update: the final result is another `ResultSet`.

```text
Single CallableStatement.execute()
                  │
                  ▼
      ┌────────────────────┐
      │ Result 1           │  ResultSet: multiple rows
      └────────────────────┘
                  │ getMoreResults()
                  ▼
      ┌────────────────────┐
      │ Result 2           │  Update count: e.g. 4
      └────────────────────┘
                  │ getMoreResults()
                  ▼
      ┌────────────────────┐
      │ Result 3           │  ResultSet: multiple rows
      └────────────────────┘
                  │ getMoreResults()
                  ▼
             No more results
```

Here it is necessary to distinguish **traversing rows within one `ResultSet`** from **traversing multiple results of a single execution**:

- `resultSet.next()` moves the cursor to the **next row of the same `ResultSet`**.
- `statement.getMoreResults()` moves to the **next result of the same execution**; the new result can be a `ResultSet`, an update count, or no more results.

`getMoreResults()` **does not execute a new SQL statement**. It only helps read the results produced by the preceding `execute()` command.

## 2. Important Methods and Meaning of Return Values

`Statement`, `PreparedStatement`, and `CallableStatement` all provide mechanisms for working with multiple results via the `Statement` API.

| API | Meaning | Value to Check |
|---|---|---|
| `Statement.execute(String sql)` | Executes an SQL statement, allowing handling of the first result regardless of type | `true` if the **first result** is a `ResultSet`; `false` if it is an update count or there is no result |
| `PreparedStatement.execute()` | Executes a prepared SQL statement and checks the first result type | Same `true`/`false` convention as above |
| `CallableStatement.execute()` | Executes a stored procedure/function per driver-supported contract | Same `true`/`false` convention as above |
| `getResultSet()` | Retrieves the current `ResultSet` | Returns `ResultSet` when the current result is a row set; otherwise `null` |
| `getUpdateCount()` | Reads the affected row count at the current result | A **non-negative** integer if the current result is an update count; `-1` if the current result is a `ResultSet` or there are no more results |
| `getMoreResults()` | Moves to the next result, closing the current `ResultSet` by default | `true` if the **next result** is a `ResultSet`; `false` if it is an update count or results are exhausted |

The most important pitfall is: **`getMoreResults() == false` does not necessarily mean all results are exhausted.** `false` can also indicate that the next result is an update count.

Therefore, when receiving `false`, you must call `getUpdateCount()` next:

```text
getMoreResults() == false
           │
           ▼
    getUpdateCount()
           │
    ┌──────┴────────┐
    ▼               ▼
  >= 0             == -1
    │               │
    ▼               ▼
Update count    No more results
```

This rule also applies when `execute()` returns `false` for the **first** result. `getUpdateCount()` can return `0`: this is still **a valid update count**, not a termination signal.

## 3. Correct Traversal Algorithm: Read the Current Result, Then Advance

The general algorithm can be described as follows:

```text
hasResultSet = statement.execute(...)

LOOP:
    if hasResultSet == true:
        get statement.getResultSet()
        iterate each row with resultSet.next()
        close ResultSet when done reading
    else:
        count = statement.getUpdateCount()
        if count == -1:
            EXIT LOOP
        process count (even when count == 0)

    hasResultSet = statement.getMoreResults()
```

This is a loop **over results**, which internally can contain a loop **over rows** if a result is a `ResultSet`. This sequence never misses an update count that appears between two row sets.

A Java method can accept an established `Statement` and execute a **static, trusted** SQL statement:

```java
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

public static void processAllResults(Statement statement, String sql)
        throws SQLException {
    boolean hasResultSet = statement.execute(sql);
    int ordinal = 0;

    while (true) {
        ordinal++;

        if (hasResultSet) {
            try (ResultSet rs = statement.getResultSet()) {
                System.out.println("Result " + ordinal + ": ResultSet");

                while (rs.next()) {
                    // This example assumes each ResultSet has a first column.
                    System.out.println(rs.getObject(1));
                }
            }
        } else {
            int count = statement.getUpdateCount();
            if (count == -1) {
                break; // No more results.
            }

            System.out.println("Result " + ordinal +
                               ": update count = " + count);
        }

        hasResultSet = statement.getMoreResults();
    }
}
```

This snippet illustrates the traversal pattern; it assumes each row set has at least one column, and `sql` comes from controlled application code. Do not concatenate user data directly into the SQL string; for input parameters, use `PreparedStatement` or `CallableStatement` as appropriate.

Note: the `ordinal` variable simply numbers observed results. Upon reaching the termination state, the loop increments this variable once more before `break`, without printing an extra result. For business logic that needs to track exact counts, increment the counter after confirming the result type.

## 4. Example Using `CallableStatement` with a Stored Procedure

A common multi-result scenario is a stored procedure returning row sets along with update counts. Suppose the database already has a procedure `build_customer_report` taking `customer_id`, and the driver supports returning multiple results over JDBC.

The following Java example **does not assume a fixed number or type of results**. Each `ResultSet` can have a different list of columns, so `ResultSetMetaData` is used to read the available columns:

```java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class CustomerReportRunner {
    private final DataSource dataSource;

    public CustomerReportRunner(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void run(long customerId) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             CallableStatement call = connection.prepareCall(
                     "{call build_customer_report(?)}")) {

            call.setLong(1, customerId);

            boolean hasResultSet = call.execute();
            int resultNumber = 0;

            while (true) {
                if (hasResultSet) {
                    resultNumber++;
                    System.out.println("ResultSet #" + resultNumber);

                    try (ResultSet rs = call.getResultSet()) {
                        ResultSetMetaData metadata = rs.getMetaData();
                        int columnCount = metadata.getColumnCount();

                        while (rs.next()) {
                            for (int column = 1; column <= columnCount; column++) {
                                String label = metadata.getColumnLabel(column);
                                Object value = rs.getObject(column);
                                System.out.print(label + "=" + value + " ");
                            }
                            System.out.println();
                        }
                    }
                } else {
                    int count = call.getUpdateCount();
                    if (count == -1) {
                        break;
                    }

                    resultNumber++;
                    System.out.println("Update count #" + resultNumber +
                                       " = " + count);
                }

                hasResultSet = call.getMoreResults();
            }
        }
    }
}
```

`DataSource` is assumed to be pre-configured. The procedure, procedure declaration syntax, and ability to return multiple results depend on the DBMS; some drivers have specific rules when calling procedures or handling `OUT` parameters.

The code above has three key characteristics to remember:

1. **Call `execute()` only once.** All subsequent `getMoreResults()` calls read from that same execution.
2. **Finish iterating and close the current `ResultSet`** before advancing to the next result. This avoids holding resources unnecessarily.
3. **Check `getUpdateCount() == -1` when `hasResultSet` is `false`**, to distinguish an update result from the termination state.

`ResultSetMetaData.getColumnCount()` returns the column count; JDBC column indices start at **1**. If two row sets have different structures, reading metadata separately for each `ResultSet` prevents falsely assuming that all result sets share the same column count or column names.

## 5. Tracing a Result Sequence Step by Step

Suppose the procedure above returns in sequence:

- Row set A: two customers.
- Update count: `3` rows updated.
- Row set B: one summary row.
- No more results afterward.

| Operation | Return Value | Current Result | Handling |
|---|---|---|---|
| `execute()` | `true` | `ResultSet A` | `getResultSet()` and read two rows |
| `getMoreResults()` call 1 | `false` | Update count `3` | `getUpdateCount()` returns `3`; do not stop yet |
| `getMoreResults()` call 2 | `true` | `ResultSet B` | `getResultSet()` and read one row |
| `getMoreResults()` call 3 | `false` | No more results | `getUpdateCount()` returns `-1`; terminate |

If the update count between two row sets is **`0`**, it must still be handled as a valid update result. Only **`-1` in a non-`ResultSet` position** allows concluding that results are exhausted under this model.

Another sequence might **start with an update count**. In that case, `execute()` returns `false`, while `getUpdateCount()` returns a non-negative number. Once processed, the program continues calling `getMoreResults()` to look for subsequent results. Never assume the first result of an execution is always a `ResultSet`.

## 6. Lifecycle of `ResultSet` When Calling `getMoreResults()`

Per the JDBC contract, **the no-argument `getMoreResults()` closes the current `ResultSet`** (if any) before moving to the next result. If the application needs to keep reading data from the previous row set, it must finish doing so before calling this method or choose an appropriate retention strategy.

`Statement` also provides a parameterized version:

```java
boolean hasNextResultSet = statement.getMoreResults(
        Statement.CLOSE_CURRENT_RESULT);
```

Constants controlling how old results are handled:

| `getMoreResults(int)` Parameter | Expected Behavior |
|---|---|
| `Statement.CLOSE_CURRENT_RESULT` | Closes the current `ResultSet` before advancing; equivalent to the default behavior |
| `Statement.KEEP_CURRENT_RESULT` | Keeps the current `ResultSet` open when advancing, if supported by the driver |
| `Statement.CLOSE_ALL_RESULTS` | Closes all `ResultSet` objects currently open from this statement before advancing |

Not every driver supports keeping **multiple `ResultSet` objects open concurrently** from the same statement. You can check using `connection.getMetaData().supportsMultipleOpenResults()`. If the driver does not support it, the method may throw `SQLFeatureNotSupportedException` when requesting an unimplemented feature.

In most application code, you should **finish reading and close each `ResultSet` immediately**, then advance. Avoid using `KEEP_CURRENT_RESULT` merely to hold data longer without a real need. If old results must be kept, the application must manage and close all retained `ResultSet` objects, not only the last one.

## 7. Checking Driver and Database Support

Not every database, driver, or statement type can return multiple results in a single `execute()`.

JDBC provides `DatabaseMetaData` methods to inspect capabilities:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

public static void printMultiResultCapabilities(Connection connection)
        throws SQLException {
    DatabaseMetaData metadata = connection.getMetaData();

    System.out.println("Multiple ResultSets from one execute: " +
            metadata.supportsMultipleResultSets());
    System.out.println("Keep multiple ResultSets open simultaneously: " +
            metadata.supportsMultipleOpenResults());
}
```

These two capabilities are **different**:

- `supportsMultipleResultSets()` relates to receiving **multiple result sets** from the same execution.
- `supportsMultipleOpenResults()` relates to **keeping multiple result sets open concurrently** while moving across results.

For an application needing mixed results of `ResultSet` and update counts, you must still verify the actual behavior of the stored procedure/statement with the driver, even if metadata reports support for multiple results. Some drivers emit or omit certain update counts depending on configuration; do not rely on fixed result positions when business requirements do not guarantee them.

If you truly need to run multiple independent SQL statements, an alternative is to **execute each statement with a separate `PreparedStatement`**, managing transactions as required. Do not infer from a driver's support for `getMoreResults()` that you can concatenate `SELECT ...; UPDATE ...; SELECT ...` into a single command and run it identically across all DBMSs. Accepting multiple statements in one SQL string and related security settings are **driver/DBMS-specific features**.

## 8. Distinguishing from `executeQuery()`, `executeUpdate()`, and Batching

| API | Primary Use Case | Relationship to Multiple Results |
|---|---|---|
| `executeQuery()` | When a single tabular result is expected | Returns `ResultSet` for a standard execution; not a general choice for mixed sequences |
| `executeUpdate()` | When affected row count is expected, e.g., `INSERT`/`UPDATE`/`DELETE` | Returns update count for an eligible statement; not a way to traverse a multi-type sequence |
| `execute()` | When the first result type is unknown in advance or the statement may return multiple results | Combines `getResultSet()`, `getUpdateCount()`, and `getMoreResults()` |
| `executeBatch()` | Executes a group of statements added via `addBatch()` | Returns an array of update counts or status codes per the batch contract; not traversed with `getMoreResults()` |

One `ResultSet` with **many rows** is not **multiple `ResultSet` objects**. For instance, `SELECT * FROM orders` returning thousands of records is still normally **one** `ResultSet` result; the proper processing loop is `while (rs.next())`.

Conversely, a stored procedure may execute two separate `SELECT` statements, producing two independent result sets; when supported by the driver, `getMoreResults()` is used to move from the first set to the second.

For systems that can update a number of rows exceeding the `int` limit, JDBC also has APIs like `getLargeUpdateCount()` (returning `long`) and `executeLargeUpdate()`. When dealing with very large update counts, check the driver/JDBC version and pick the appropriate API instead of assuming every count fits in `int`.

## 9. Common Implementation Mistakes

| Code or Wrong Assumption | Consequence | Fix |
|---|---|---|
| `while (statement.getMoreResults()) { ... }` | Loop stops immediately when the next result is an update count | After each `false`, check `getUpdateCount()`; terminate only on `-1` |
| `if (!statement.execute(sql)) return;` | Drops the first update count or subsequent results | Check `getUpdateCount()` when `execute()` returns `false` |
| `if (statement.getUpdateCount() == 0) break;` | Drops results following an update count of `0` | `0` is a valid value; termination marker is `-1` |
| Using only `rs.next()` to reach "the second result table" | `next()` only iterates rows within a single result set | Use `getMoreResults()` to move to another result |
| Keeping old `ResultSet` and calling default `getMoreResults()` | Old `ResultSet` may already be closed | Read/close the old set first, or use a retention mechanism if supported |
| Assuming all drivers support multiple results | Procedure works on one DB but behaves differently on another | Check metadata, driver docs, and integration tests |
| Concatenating dynamic SQL from user input to form multiple statements | Risk of SQL injection and driver-dependent behavior | Use controlled statements and bind values via `PreparedStatement` |
| Forgetting to close `ResultSet`/`Statement`/`Connection` | Leaks cursors, statements, and connection pool resources | Use `try-with-resources`; close each result when no longer needed |

## 10. Exercise: Tracing `getMoreResults()`

Suppose a stored procedure call produces the following sequence:

```text
Result 1: update count = 0
Result 2: ResultSet with 3 rows
Result 3: update count = 5
Result 4: Empty ResultSet (0 rows)
End
```

Predict the return values of the key calls:

| Call | Return Value | Explanation |
|---|---|---|
| `execute()` | `false` | The first result is update count `0` |
| `getUpdateCount()` after `execute()` | `0` | There is a valid update result |
| `getMoreResults()` call 1 | `true` | Moves to `ResultSet` with 3 rows; use `next()` to iterate |
| `getMoreResults()` call 2 | `false` | Moves to update count `5`; not finished yet |
| `getUpdateCount()` after call 2 | `5` | Process affected row count |
| `getMoreResults()` call 3 | `true` | Moves to empty `ResultSet`; `getResultSet()` is still a valid result set |
| First `rs.next()` on set 4 | `false` | No rows in the current set, **does not mean** the result sequence has ended |
| `getMoreResults()` call 4 | `false` | No next result set after the empty result set |
| `getUpdateCount()` after call 4 | `-1` | Result sequence has ended |

**Remember:** With multiple results in JDBC, `execute()` and `getMoreResults()` only indicate **whether the current result is a `ResultSet`**. When receiving `true`, read the row set via `getResultSet()` and `next()`. When receiving `false`, read `getUpdateCount()` to distinguish **a valid update count** from **end of results (`-1`)**. Always manage the `ResultSet` lifecycle and check driver support before relying on multi-result behavior in an application.
