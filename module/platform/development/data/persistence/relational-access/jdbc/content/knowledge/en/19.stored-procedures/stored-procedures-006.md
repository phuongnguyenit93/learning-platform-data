# Reading Multiple `ResultSet`s and Update Counts from a Procedure in JDBC

A stored procedure can perform several tasks in a single call: update order status, return an order header table, update line items, and return an item details table. When executing that procedure, JDBC may receive **multiple consecutive results**: a `ResultSet` from `SELECT`, an **update count** from `INSERT`/`UPDATE`/`DELETE`, or no more results. If an application only calls `CallableStatement.executeQuery()` and reads the first table, it risks skipping the remaining results.

In the **JDBC** module, **Stored Procedures** chapter, this lesson guides you through using `CallableStatement.execute()`, `getResultSet()`, `getUpdateCount()`, and `getMoreResults()` to traverse the **entire result stream**. We will build an order example with two `SELECT` statements interleaved with two `UPDATE` statements, read values from `ResultSet`, manage transactions with `Connection`, and handle differences across databases and JDBC drivers using standard APIs.

After this lesson, you will be able to:

- Distinguish a `ResultSet` table from the **affected row count** of a SQL statement.
- Write a loop to read mixed results, including when `execute()` or `getMoreResults()` returns `false`.
- Close each `ResultSet` at the right time without continuing to read after its cursor is closed.
- Map result tables with different schemas into different Java objects.
- Choose transaction policies and handle update counts, OUT parameters, driver errors, and unexpected outcomes.

## 1. Why Does a Single Procedure Call Produce Multiple Results?

Suppose an order management application needs to perform the following work:

1. Change an order's status to `REVIEWED`.
2. Return the reviewed order's details.
3. Mark the line items as reviewed.
4. Return the updated list of line items.

The procedure can execute a sequence of SQL statements in order:

```text
CALL review_order(101)
        |
        +-- UPDATE purchase_order        -> update count
        |
        +-- SELECT purchase_order        -> ResultSet #1
        |
        +-- UPDATE order_item            -> update count
        |
        +-- SELECT order_item            -> ResultSet #2
        |
        +-- End of procedure             -> no more results
```

An **update count** is the number of rows reported by the driver as affected by an update statement, not a `ResultSet` with a `count` column. For example, `UPDATE ... WHERE order_id = 101` may affect one row, while `UPDATE order_item ... WHERE order_id = 101` may affect three rows. Conversely, `SELECT ...` produces a `ResultSet` even when the query returns **0 rows**. Never infer the number of rows in a `SELECT` from the update count of another statement.

In the flow above, the application might receive results in the sequence `1 → ResultSet #1 → 3 → ResultSet #2`. This is only an **illustrative sequence**; whether the driver emits every update count, whether extra counts come from triggers, and how stored procedures execute depend on the DBMS, driver version, and configuration. Therefore, reading code must identify **the type of each result** instead of assuming the second item is always a data table.

## 2. Four APIs Governing Result Traversal

`CallableStatement` inherits the capabilities of `PreparedStatement` and `Statement`, and thus provides the following methods:

| API | Value or Effect | Proper Usage |
| --- | --- | --- |
| `boolean execute()` | Executes the procedure; `true` if the first result is a `ResultSet`, `false` if it is an update count or there is no result | Call **once** to begin the result stream |
| `ResultSet getResultSet()` | Gets the current `ResultSet` when the current result is a result table | Only read when the current state is a `ResultSet` |
| `int getUpdateCount()` | Gets the affected row count of the current result; `-1` if the current result is not an update count | Distinguish `0` (a valid count) from `-1` (not a count) |
| `boolean getMoreResults()` | Advances to the next result; returns `true` if the next result is a `ResultSet`, `false` if it is an update count **or** there are no more results | After calling, check `getUpdateCount()` if `false` is returned |

The most common pitfall is that **`false` has two meanings**. For both `execute()` and `getMoreResults()`, `false` alone is not enough to conclude that the procedure has finished returning results: the current result may be a valid update count.

State determination rules:

| Current Result Flag | `getUpdateCount()` | Interpretation |
| --- | --- | --- |
| `true` | Do not need to call | Current result is a `ResultSet`; read via `getResultSet()` |
| `false` | `0` or a non-negative integer | Current result is an update count; record it even if `0` |
| `false` | `-1` | No more results for the current execution |

**Do not use `while (statement.getMoreResults())` as the sole loop condition.** That approach stops immediately upon encountering an update count, skipping every subsequent `ResultSet`.

### Standard JDBC loop for mixed results

```java
boolean isResultSet = call.execute();

while (true) {
    if (isResultSet) {
        try (ResultSet rs = call.getResultSet()) {
            while (rs.next()) {
                // Process each row of the current ResultSet.
            }
        }
    } else {
        int count = call.getUpdateCount();
        if (count == -1) {
            break; // Only now do we know there are no more results.
        }
        // Record the update count, even when count == 0.
    }

    isResultSet = call.getMoreResults();
}
```

Here `call` is a `CallableStatement` prepared with valid call syntax and parameters. The loop does not call `next()` on `CallableStatement`; `next()` belongs to `ResultSet`. Only while processing a `ResultSet` do you call `rs.next()` to advance through rows. **After each current result**, `getMoreResults()` moves to the next result.

## 3. Creating a Sample Procedure with Two Result Sets and Update Counts

Because procedure syntax is not completely standardized across DBMSs, the SQL below uses **Microsoft SQL Server T-SQL** as a runnable example. The Java JDBC calling code still illustrates the general API; when using PostgreSQL, MySQL, Oracle, or another DBMS, adapt the procedure definition, call syntax, and result-set mechanism to that product.

Create the two tables:

```sql
-- T-SQL example on SQL Server.
CREATE TABLE dbo.purchase_order (
    order_id     BIGINT NOT NULL PRIMARY KEY,
    order_status VARCHAR(20) NOT NULL
);

CREATE TABLE dbo.order_item (
    order_id   BIGINT NOT NULL,
    line_no    INT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity   INT NOT NULL CHECK (quantity > 0),
    reviewed   BIT NOT NULL DEFAULT 0,
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES dbo.purchase_order(order_id)
);
```

Assume the test environment has already inserted initial data:

```sql
INSERT INTO dbo.purchase_order (order_id, order_status)
VALUES (101, 'NEW');

INSERT INTO dbo.order_item
    (order_id, line_no, product_id, quantity, reviewed)
VALUES
    (101, 1, 501, 2, 0),
    (101, 2, 502, 1, 0),
    (101, 3, 503, 4, 0);
```

Define the procedure, executed as a **separate procedure-creation batch** on SQL Server (in SSMS/sqlcmd you can use `GO` to separate batches; `GO` is not a SQL statement sent verbatim via JDBC):

```sql
CREATE OR ALTER PROCEDURE dbo.usp_review_order
    @order_id BIGINT
AS
BEGIN
    -- SQL Server: allow sending affected row count messages.
    SET NOCOUNT OFF;

    UPDATE dbo.purchase_order
    SET order_status = 'REVIEWED'
    WHERE order_id = @order_id;

    SELECT order_id, order_status
    FROM dbo.purchase_order
    WHERE order_id = @order_id;

    UPDATE dbo.order_item
    SET reviewed = 1
    WHERE order_id = @order_id;

    SELECT line_no, product_id, quantity, reviewed
    FROM dbo.order_item
    WHERE order_id = @order_id
    ORDER BY line_no;
END;
```

The procedure declares no `OUT` parameters and does not `COMMIT` or `ROLLBACK` itself; the Java example owns the transaction. It always runs two `SELECT` statements in a fixed order. If `order_id` does not exist, each `SELECT` is still an **empty** result table; that is not the case of "the procedure returns no `ResultSet`."

### Role of `SET NOCOUNT` and the SQL Server driver

In SQL Server, `SET NOCOUNT ON` is often used to **suppress affected-row count messages** for DML statements inside a procedure. This example uses `SET NOCOUNT OFF` to illustrate update counts interleaved between tables. However, JDBC drivers may have different policies regarding row count messages from stored procedures, triggers, or multiple update statements (such as options returning only a final count). **Do not treat `[1, 3]` as a driver-independent guarantee** just because the procedure contains two `UPDATE`s. Check your driver version, update-count configuration, and run integration tests.

Some DBMSs also do not provide update counts in a strict "one count per DML statement in the procedure" stream like SQL Server. Java code should record whatever update counts the driver actually reports, whereas business logic needing **exact and stable counts** may need the procedure to return counts via `OUT` parameters or a dedicated `SELECT` table.

## 4. Complete Java Example: Reading Two `ResultSet`s and All Update Counts

The code below uses Java 17+ (for `record`). It wraps the call in **a single transaction**, reads the two tables sequentially, and collects any observed update counts. If a JDBC error, mapping error, missing result table, or missing order occurs, the application attempts to `rollback()`.

```java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

public final class OrderProcedureRepository {
    public record OrderSummary(long orderId, String status) {
        public OrderSummary {
            Objects.requireNonNull(status, "status");
        }
    }

    public record ItemSummary(
            int lineNo, long productId, int quantity, boolean reviewed) {}

    public record ReviewResult(
            OrderSummary order,
            List<ItemSummary> items,
            List<Integer> updateCounts) {
        public ReviewResult {
            Objects.requireNonNull(order, "order");
            items = List.copyOf(Objects.requireNonNull(items, "items"));
            updateCounts = List.copyOf(
                    Objects.requireNonNull(updateCounts, "updateCounts"));
        }
    }

    private final DataSource dataSource;

    public OrderProcedureRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    public ReviewResult reviewOrder(long orderId) throws SQLException {
        if (orderId <= 0) {
            throw new IllegalArgumentException("orderId must be positive");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                ReviewResult report;
                try (CallableStatement call = connection.prepareCall(
                        "{call dbo.usp_review_order(?)}")) {
                    call.setLong(1, orderId);
                    report = readAllResults(call);
                }

                // Only confirm changes once the entire stream has been read validly.
                connection.commit();
                return report;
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

    private static ReviewResult readAllResults(CallableStatement call)
            throws SQLException {
        boolean isResultSet = call.execute();
        int resultSetIndex = 0;
        OrderSummary order = null;
        List<ItemSummary> items = new ArrayList<>();
        List<Integer> counts = new ArrayList<>();

        while (true) {
            if (isResultSet) {
                resultSetIndex++;
                try (ResultSet rs = call.getResultSet()) {
                    if (rs == null) {
                        throw new SQLException("Expected a ResultSet");
                    }

                    if (resultSetIndex == 1) {
                        order = readOrder(rs);
                    } else if (resultSetIndex == 2) {
                        items = readItems(rs);
                    } else {
                        throw new SQLException(
                                "Unexpected ResultSet #" + resultSetIndex);
                    }
                }
            } else {
                int updated = call.getUpdateCount();
                if (updated == -1) {
                    break; // No more ResultSet or update count.
                }
                counts.add(updated); // 0 is also a valid count.
            }

            // false may indicate the next update count, not necessarily the end.
            isResultSet = call.getMoreResults();
        }

        if (resultSetIndex != 2) {
            throw new SQLException(
                    "Expected two ResultSets, got " + resultSetIndex);
        }
        if (order == null) {
            throw new SQLException("Order not found");
        }

        // counts only contains the update counts actually reported by the driver.
        return new ReviewResult(order, items, counts);
    }

    private static OrderSummary readOrder(ResultSet rs) throws SQLException {
        if (!rs.next()) {
            return null; // ResultSet exists but has 0 rows.
        }

        OrderSummary result = new OrderSummary(
                rs.getLong("order_id"),
                rs.getString("order_status"));

        if (rs.next()) {
            throw new SQLException("Expected at most one order row");
        }
        return result;
    }

    private static List<ItemSummary> readItems(ResultSet rs)
            throws SQLException {
        List<ItemSummary> results = new ArrayList<>();
        while (rs.next()) {
            results.add(new ItemSummary(
                    rs.getInt("line_no"),
                    rs.getLong("product_id"),
                    rs.getInt("quantity"),
                    rs.getBoolean("reviewed")));
        }
        return results;
    }
}
```

Usage:

```java
OrderProcedureRepository repository =
        new OrderProcedureRepository(dataSource);

OrderProcedureRepository.ReviewResult result =
        repository.reviewOrder(101L);

System.out.println(result.order().status()); // REVIEWED
System.out.println(result.items().size());    // 3 with illustrative data.
System.out.println(result.updateCounts());    // Counts reported by driver.
```

If the driver reports all update counts from the T-SQL example, the list may be `[1, 3]`. If the driver does not report every count, the list may differ; the method **does not assume a fixed element count or fixed values** in `updateCounts`. If the procedure returns an unexpected extra `ResultSet`, the code intentionally throws an error instead of mapping a wrong table into the second table's structure.

### Design decisions in the example

| Decision | Reason |
| --- | --- |
| Calling `prepareCall("{call ...(?)}")` | Uses JDBC parameterized procedure syntax without concatenating IDs into SQL |
| `call.execute()` instead of `executeQuery()` | Procedure returns both tables and update counts |
| Calling `getMoreResults()` after **every** result | Avoids stopping prematurely when a count sits between two tables |
| Tracking `resultSetIndex` separately | Update counts do not shift the ordinal of the first/second **table** |
| Reading `order_id`/`order_status` and `line_no`/`product_id` by name | Readable mapping contract independent of column position |
| Returning `record` and `List.copyOf` | Data remains usable after `CallableStatement`/`ResultSet` close |
| Verifying exactly two `ResultSet`s | Detects procedure contract changes before committing |
| Closing `ResultSet` in each branch | Avoids keeping a cursor to an old table when moving to a new result |
| `commit()` after reading everything | Failure in a later result still has a chance to roll back writes |

Having `reviewOrder` read results and commit the transaction in the same method is only appropriate when the repository **owns the connection and transaction**. If a service layer already manages a larger transaction, pass the active `Connection` into the method and let the owning layer decide commit/rollback; the procedure and related SQL statements must share that same connection.

## 5. Do Not Confuse a `SELECT` Result with an Updated Row Count

Three cases must be distinguished:

| State Received | Example | Interpretation |
| --- | --- | --- |
| `ResultSet` with 3 rows | `SELECT ... FROM order_item` returns 3 rows | Must loop `rs.next()` to read **3 data rows** |
| `ResultSet` with 0 rows | `SELECT ... WHERE order_id = 999` | Still a valid `ResultSet`; `rs.next()` returns `false` |
| Update count equal to 0 | `UPDATE ... WHERE order_id = 999` matches no rows | A valid update result with count **0**, not an end-of-stream marker |

A `SELECT COUNT(*) FROM order_item WHERE order_id = ?` produces a **one-row `ResultSet`** containing the SQL count. It is not a JDBC update count. Likewise, `getUpdateCount()` does not tell you how many rows were returned in a preceding `ResultSet`.

If you need results that are easy to test and independent of whether the driver emits update counts, you can design the procedure to return **a summary table**:

```sql
-- A SELECT inside the procedure, SQL Server syntax.
SELECT
    @order_id AS order_id,
    (SELECT COUNT(*) FROM dbo.order_item WHERE order_id = @order_id)
        AS item_count;
```

Adding this `SELECT` to the procedure changes the output contract to **three result tables**; the mapper must be updated accordingly. This illustrates returning a count as **explicit data**, completely separate from driver-emitted update counts for `UPDATE`.

### Large update counts and `getLargeUpdateCount()`

`getUpdateCount()` returns an `int`. JDBC also provides `getLargeUpdateCount()` returning `long`, useful when a statement may affect more rows than `int` can hold. Code using `getLargeUpdateCount()` should pair with `getMoreResults()` and check `-1L` analogously; driver support may need verification. Do not use `executeLargeBatch()` to handle multiple tables returned from a stored procedure: that API is for **batch updates**, not traversing a mixed result stream.

## 6. How to Close and Keep Multiple ResultSets?

Under normal usage, `getMoreResults()` moves to the next result and **closes the current `ResultSet`** per the JDBC contract. The main example also uses `try-with-resources` for each `ResultSet`, ensuring each cursor is closed immediately after mapping. After advancing to the next result, do not retain the old `ResultSet` to call `next()` further; store mapped data in records, lists, or independent structures.

JDBC supports the variants:

```java
call.getMoreResults(java.sql.Statement.CLOSE_CURRENT_RESULT);
call.getMoreResults(java.sql.Statement.KEEP_CURRENT_RESULT);
call.getMoreResults(java.sql.Statement.CLOSE_ALL_RESULTS);
```

| Option | Intended Meaning |
| --- | --- |
| `CLOSE_CURRENT_RESULT` | Closes the current result table when moving to the next result |
| `KEEP_CURRENT_RESULT` | Attempts to keep the current table open when moving to the next table |
| `CLOSE_ALL_RESULTS` | Closes all open result tables of the statement |

Keeping multiple `ResultSet`s open simultaneously requires driver support for that capability. You can query `DatabaseMetaData.supportsMultipleOpenResults()`, though actual behavior must be tested. For most business cases, **reading, mapping to objects, and closing each table** is simpler and more reliable than keeping cursors open concurrently.

When a procedure returns multiple very large tables, collecting all rows into lists can consume excessive memory. Consider database-side pagination, callback-based streaming while the connection remains open, row limits, and configuring `fetchSize` per driver. `fetchSize` is a hint to the driver, not a guarantee of fetching that exact row count per batch. Never return a `ResultSet` tied to a statement that has just been closed outside the repository.

## 7. OUT Parameters and Return Status Differ from Update Counts

A procedure may declare **`OUT` or `INOUT` parameters**, or a DBMS-specific mechanism to return status via a return value. These values are **not** update counts and are not automatically a `ResultSet`.

JDBC uses `CallableStatement.registerOutParameter(...)` to register output parameters before execution:

```java
// Assume the DB procedure has one IN parameter and one OUT INTEGER parameter.
try (CallableStatement call = connection.prepareCall(
        "{call usp_with_status(?, ?)}")) {
    call.setLong(1, orderId);
    call.registerOutParameter(2, java.sql.Types.INTEGER);

    boolean isResultSet = call.execute();
    while (true) {
        if (isResultSet) {
            try (ResultSet rs = call.getResultSet()) {
                while (rs.next()) {
                    // Map the result table.
                }
            }
        } else if (call.getUpdateCount() == -1) {
            break;
        }
        isResultSet = call.getMoreResults();
    }

    int status = call.getInt(2); // OUT parameter, not update count.
    if (call.wasNull()) {
        // Handle OUT status = SQL NULL per the procedure contract.
    }
}
```

`usp_with_status` is a hypothetical procedure to illustrate the API, not the `dbo.usp_review_order` procedure defined earlier. For maximum compatibility across drivers, **drain all result sets and update counts before reading OUT parameters** when a procedure returns multiple results. How drivers pass, index, and supply OUT parameters/return statuses can depend on the DBMS; rely on the actual procedure signature.

Some DBMSs have syntax for calling functions or receiving a return status such as `{? = call ...(?)}`. Never assign the number returned by `executeUpdate()` or `getUpdateCount()` as a "business status code" unless the procedure explicitly defines it that way. If you need **exact** update counts from individual steps, declare explicit `OUT` parameters such as `updated_orders` and `updated_items`, or return a summary table instead of relying on driver count notifications.

## 8. Transactions and Errors When a Procedure Both Reads and Writes

A stored procedure containing multiple statements **does not automatically guarantee** that all changes form an atomic operation across all DBMSs and configurations. If `Connection` has `autoCommit = true`, the DML statements inside the procedure and commit/rollback behavior may follow DB-specific semantics. When business logic requires "updating the order and line items together atomically," clarify **who owns the transaction** and verify against the specific DB.

In the Java example, we explicitly call:

```java
connection.setAutoCommit(false);
try {
    // Call the procedure and consume all results using CallableStatement.
    connection.commit();
} catch (SQLException | RuntimeException failure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        failure.addSuppressed(rollbackFailure);
    }
    throw failure;
}
```

This works when the procedure **does not commit itself** and the tables participate in the connection's transaction. If the procedure catches/swallows SQL errors, issues `COMMIT` itself, or opens an independent connection/transaction, `rollback()` on the caller side may not undo those changes. That is why a transaction contract must be agreed upon between Java application code and DB procedure code.

Never ignore an error while reading a result table after a write has occurred. If the mapper throws `SQLException` because a column name changed or a data type is wrong, the example's proper behavior is to roll back the entire transaction rather than returning a partially populated object while committing the writes that already ran.

When a connection drops right at `commit()`, the commit outcome may be **indeterminate from the Java side**; attempting `rollback()` afterward does not prove the transaction failed to commit. If re-invoking the procedure could produce duplicate effects, you need unique request keys, intentional update conditions, and reconciliation before retrying. This is especially important for procedures with `INSERT`, counter increments, or financial postings.

### `SQLException` and recovery conditions

- `CallableStatement.execute()`, `getMoreResults()`, `getResultSet()`, and `getUpdateCount()` can all throw `SQLException` on driver/DB errors.
- Missing procedure name, wrong parameter signature, insufficient execute privilege, or changed column types are contract errors that must be fixed, not retried indefinitely.
- Timeouts, locking errors, or serialization failures may warrant rolling back and retrying the **entire transaction** if the DB classifies them as transient and the business operation is safe to re-execute.
- Some procedures use `SELECT` to report errors as data; the application must read and check them per the procedure contract rather than expecting an automatic JDBC exception.
- Database notices/warnings may appear as `SQLWarning` on the statement or connection; warnings do not automatically equate to a `ResultSet` or update count.

`Statement.setQueryTimeout(...)` can bound execution time depending on driver support, though it does not replace network timeout or DB lock timeout policies. Never close the connection while still intending to use a `ResultSet`; a result's lifetime is always bounded by its statement and connection.

## 9. Driver Capabilities and Differences

Before relying on a multi-table stream, you can query some capabilities advertised by the driver:

```java
try (Connection connection = dataSource.getConnection()) {
    var meta = connection.getMetaData();
    System.out.println("Stored procedures: "
            + meta.supportsStoredProcedures());
    System.out.println("Multiple ResultSets: "
            + meta.supportsMultipleResultSets());
    System.out.println("Multiple open ResultSets: "
            + meta.supportsMultipleOpenResults());
}
```

`supportsMultipleResultSets()` and `supportsMultipleOpenResults()` answer **two different questions**: whether multiple result tables can be received from a single execution, and whether multiple tables can remain open at the same time. The main example requires **multiple tables, but not keeping them open simultaneously**. Metadata only reflects what the driver reports; it does not replace integration tests against the real procedure and driver configuration.

Points to verify per DBMS:

| Aspect | Why Can It Differ? |
| --- | --- |
| Procedure creation/call syntax | `CREATE PROCEDURE`, `CALL`, `EXEC`, anonymous blocks, or `REF CURSOR` are not uniform |
| How multiple tables are returned | Some DBs emit multiple `ResultSet`s from `SELECT`; others require cursors/OUT parameters or dedicated APIs |
| Update count reporting | `SET NOCOUNT`, triggers, driver options, or DB rules can alter how many counts are visible |
| Table and count ordering | Depends on statements in the procedure, conditional branches, and driver; adding a new `SELECT` can break the contract |
| OUT parameters | Registration, indexing, SQL types, and when they become readable differ |
| Procedure transactions | Some DBs allow procedures to manage transactions; others restrict this when the caller has an active transaction |
| Timeout/streaming | Drivers may buffer all results or stream incrementally; limits and settings vary |

For public APIs, **version the result contract** if a procedure change could add/remove a `SELECT`, change column aliases, or reorder tables. Adding a diagnostic `SELECT` inside a procedure can accidentally become **`ResultSet` #1** (or another numbered result) and cause the existing mapper to misinterpret it. Use logging or an appropriate status mechanism instead of mixing debug output into the data stream callers rely on.

## 10. Common Pitfalls When Traversing Multiple Results

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| Calling `executeQuery()` on a procedure that also returns update counts | Fails to process all results properly; driver may throw an error | Use `execute()` and a mixed-result loop |
| Writing `while (call.getMoreResults())` | Stops immediately upon hitting an update count between two tables | After `false`, check `getUpdateCount() != -1` before concluding results are finished |
| Assuming `execute() == false` means the procedure returned nothing | Skips the first update count and subsequent tables | Read `getUpdateCount()` and continue with `getMoreResults()` |
| Using `getUpdateCount() == 0` as the end-of-results signal | Loses subsequent results when an `UPDATE` affects 0 rows | Only `-1` in the non-`ResultSet` state signals the end |
| Mixing up `SELECT COUNT(*)` with update counts | Confuses query row results with DML affected row counts | Read `SELECT COUNT(*)` as a normal `ResultSet` |
| Not closing `ResultSet` before advancing | Holds resources too long or reads from an invalidated cursor | Map and close each table before calling `getMoreResults()` |
| Mapping every table with the same mapper | Type mismatches when order table and line-item table have different columns | Use distinct mappers based on the table-order contract |
| Hardcoding the exact number of counts the driver must return | Fragile code due to `NOCOUNT`, triggers, or driver settings | Record actual counts; use OUT parameters for stable counts |
| Reading OUT parameters before consuming tables | May force driver buffering or skip results; DB-dependent behavior | Prefer consuming all tables/counts first, then reading OUT |
| Calling `commit()` before finishing reads | Subsequent mapper errors cannot roll back already-committed writes | Validate and read the entire result contract before committing |

## 11. Testing Against a Real Database and Driver

Because this feature depends heavily on the DBMS and driver, an **integration test** should invoke a real stored procedure and verify both DB state and Java results:

| Case | Outcome to Verify |
| --- | --- |
| Order 101 with three items | Two result tables: 1-row order table, 3-row item table |
| Update count appears before first table | Loop still identifies the first table and reads its contents |
| Update count appears between two tables | `getMoreResults() == false` does not terminate the loop early |
| `UPDATE` affects 0 rows | Count `0` is recorded if provided by driver, not treated as end of results |
| `SELECT` returns 0 rows | `ResultSet` still exists; `rs.next()` returns `false` |
| Driver omits some update counts | Both tables are still mapped properly; counts list only contains what was reported |
| Procedure adds an unexpected result table | Code reports a contract error and rolls back per example policy |
| Procedure omits the second table | Code detects the missing `ResultSet` and does not commit |
| Column alias changes | Mapper raises a clear error, transaction is rolled back if uncommitted |
| An `UPDATE` inside the procedure fails | Caller receives `SQLException`; transaction is rolled back if DB permits |
| Insufficient privileges or wrong signature | Execution error is propagated cleanly to the caller |
| Procedure uses `OUT` parameters | OUT values are verified after consuming all tables/counts |

To inspect data after a successful call, open a fresh connection and query:

```sql
SELECT order_id, order_status
FROM dbo.purchase_order
WHERE order_id = 101;

SELECT order_id, line_no, reviewed
FROM dbo.order_item
WHERE order_id = 101
ORDER BY line_no;
```

Expect order status `REVIEWED` and all three line items with `reviewed = 1`. For rollback tests, trigger an error **inside the transaction after an `UPDATE` has run**, or intentionally alter the result-table count contract in an isolated test environment, then inspect the data from another connection. Never check only `SQLException` while ignoring the final database state.

When testing driver variations, toggle update-count reporting settings in a test environment and observe `getMoreResults()` and `getUpdateCount()` after each result. Record the driver/DB identifiers and versions with test results to avoid false conclusions during upgrades. Never rely on the result count from one DB to assume all other DBs produce the exact same stream.

## 12. Self-Check Exercises

**Exercise 1 — Traversing the result stream properly.** A procedure returns `update count = 1`, Table A, `update count = 0`, Table B. If code uses `while (call.getMoreResults())`, which tables could be skipped? Write the correct stopping condition.

**Hint:** It could stop right at the first count or the count between the two tables. Iterate via `execute()`/`getMoreResults()` and stop only when **not a `ResultSet` and `getUpdateCount() == -1`**.

**Exercise 2 — Distinguishing two zeros.** An `UPDATE` reports update count `0` and a `SELECT` returns an empty `ResultSet`. Why are they not equivalent, and which API handles each?

**Hint:** Count `0` is a DML result; an empty `ResultSet` still has column metadata and `rs.next() == false`. Use `getUpdateCount()` for the first and `getResultSet()` for the second.

**Exercise 3 — Two tables with different structures.** The first table returns `order_id, order_status`, and the second returns `line_no, product_id, quantity, reviewed`. Design two separate `record` types and determine when `resultSetIndex` should increment.

**Hint:** Increment the index only when receiving a **`ResultSet`**; update counts are not tables and do not increment `resultSetIndex`.

**Exercise 4 — Checking driver assumptions.** A driver does not return update counts for `UPDATE` statements inside a stored procedure. How can you still reliably confirm the number of order rows processed?

**Hint:** Change the procedure contract to return explicit counts via `OUT` parameters or a `SELECT` table, then test against the target DB.

**Exercise 5 — Adding a diagnostic `SELECT`.** Someone modifies the procedure by adding `SELECT 'DEBUG' AS message` before the order query. What can happen to a mapper that treats `ResultSet #1` as order details?

**Hint:** The mapper will fail on wrong column aliases or wrong table shape. Keep output contracts stable and use appropriate logging mechanisms.

**Exercise 6 — Transaction boundaries.** A procedure updates an order and its line items; the mapper reading the second table hits a `SQLException`. Why must `commit()` be placed **after** the loop finishes reading all results if partial success must be avoided?

**Hint:** A failure in a later table must still be able to trigger `rollback()` for uncommitted writes in the same transaction, assuming the procedure does not commit independently.

## Summary

When a stored procedure returns multiple tables and update counts, use **`CallableStatement.execute()`** to start, **`getResultSet()`** for tabular results, **`getUpdateCount()`** for DML counts, and **`getMoreResults()`** to advance to the next result. A `false` return from `execute()`/`getMoreResults()` does not automatically mean results are exhausted; stop only when there is no `ResultSet` and the update count equals `-1`. Map each table according to its exact column contract, close `ResultSet`s promptly, and manage `Connection`/transactions explicitly. Finally, verify how your DBMS and driver emit update counts, OUT parameters, multiple tables, and rollbacks before relying on them in production code.
