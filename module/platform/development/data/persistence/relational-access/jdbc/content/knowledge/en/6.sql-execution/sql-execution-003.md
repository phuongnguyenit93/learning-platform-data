# Reading the Affected Row Count and Distinguishing It from Result Row Count

In **JDBC (Java Database Connectivity)**, when Java executes SQL on a relational database, the result of a statement can be **the number of rows affected by the statement** (*update count*) or **a data set to read** (*result set*). These are two different kinds of information. For example, an `UPDATE` might report affecting 3 rows, while a `SELECT` might return 3 records; the numbers happen to be equal, but their meaning and the JDBC APIs used to retrieve them are completely different.

This lesson belongs to the **SQL Execution** chapter and focuses on how to read update counts using `executeUpdate()`, `executeLargeUpdate()`, and `getUpdateCount()`, and how to distinguish them from the number of records retrieved from a `ResultSet` or the SQL aggregate function `COUNT(*)`. You will also encounter the special values `0`, `-1`, and batch execution results.

## 1. Two Types of SQL Results Easily Confused

Suppose the `orders` table has a simple structure:

~~~sql
CREATE TABLE orders (
    id          BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status      VARCHAR(30) NOT NULL
);
~~~

Consider two statements:

~~~sql
UPDATE orders
SET status = 'SHIPPED'
WHERE customer_id = 42 AND status = 'PAID';

SELECT id, status
FROM orders
WHERE customer_id = 42;
~~~

The `UPDATE` statement answers: **How many rows were reported as affected by the update operation?** JDBC provides the *update count* via `executeUpdate()` or an equivalent API.

The `SELECT` statement answers: **Which data rows are returned, and what are the values of each column?** JDBC provides a `ResultSet`, and we iterate over the rows with `next()`. To know how many rows are in the result, you can count while iterating or execute a separate counting query like `SELECT COUNT(*) ...`.

~~~text
                            SQL
                             │
              ┌──────────────┴─────────────┐
              │                            │
        INSERT / UPDATE / DELETE        SELECT
              │                            │
       executeUpdate()                executeQuery()
              │                            │
              ▼                            ▼
         int updateCount                ResultSet
         "how many rows affected?"     "which rows, what data?"
              │                            │
             0,1,2,...                  rows.next()
                                           │
                                     Count while iterating or
                                     separate COUNT(*) query
~~~

Quick comparison table:

| Question | Suitable API / SQL | Result | Meaning |
| --- | --- | --- | --- |
| How many rows did `UPDATE` affect? | `PreparedStatement.executeUpdate()` | `int` | Update count of the executed statement |
| How many records were returned from `SELECT`? | Iterate `ResultSet.next()` and count yourself | `int` / `long` counted by application | Number of times the cursor successfully moved to a row |
| How many records in the DB match the condition? | `SELECT COUNT(*) FROM ... WHERE ...` | A numeric value inside `ResultSet` | Number of records matching the SQL condition at execution time |
| Can a statement return a `ResultSet` or an update count? | `Statement.execute(...)`, then `getResultSet()` / `getUpdateCount()` | Depends on result type | Must check the result type before reading |
| Could the update affect more than the `int` limit? | `executeLargeUpdate()` | `long` | 64-bit update count, if supported by the driver |

There is no standard JDBC method named `ResultSet.getUpdateCount()`; update counts belong to **`Statement`**, whereas row data is read from **`ResultSet`**.

## 2. Getting the Affected Row Count with `executeUpdate()`

For DML statements that do not return a result set, the common pattern is:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderUpdates {
    private final DataSource dataSource;

    public OrderUpdates(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public int markShipped(long customerId) throws SQLException {
        String sql = """
                UPDATE orders
                SET status = ?
                WHERE customer_id = ? AND status = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setString(1, "SHIPPED");
            statement.setLong(2, customerId);
            statement.setString(3, "PAID");

            // Does not return a ResultSet: returns update count.
            int affectedRows = statement.executeUpdate();
            return affectedRows;
        }
    }
}
~~~

The code above uses Java text blocks (Java 15 or later). On older Java versions, replace the text block with a regular SQL string. The `DataSource` must be configured beforehand by the application, a matching driver must be on the runtime classpath, and the illustrative table must exist.

When calling:

~~~java
OrderUpdates updates = new OrderUpdates(dataSource);
int affectedRows = updates.markShipped(42L);
System.out.println("Reported affected row count: " + affectedRows);
~~~

Assuming matching rows exist and the database reports an update count of 3, the result will be `3`. If no rows satisfy `WHERE`, the result is normally `0`.

**Important condition:** JDBC defines the return value of `executeUpdate()` as the update count for DML statements where affected rows can be counted; for SQL statements that do not return row counts, such as some DDL statements, this API returns `0`. Therefore, do not use a `0` result to assert that the SQL statement did not run.

### Types of Statements Commonly Used with `executeUpdate()`

| SQL | Typical Usage | Update Count Meaning |
| --- | --- | --- |
| `INSERT` | `statement.executeUpdate()` | Number of rows reported as inserted |
| `UPDATE` | `statement.executeUpdate()` | Number of rows reported as updated/affected |
| `DELETE` | `statement.executeUpdate()` | Number of rows reported as deleted |
| DDL, such as `CREATE TABLE` | `statement.executeUpdate()` when supported by the driver | Usually returns `0` because there is no DML row count to count |
| Regular `SELECT` | Use `executeQuery()` | Retrieves `ResultSet`; do not use `executeUpdate()` to read rows |

Special statements such as `MERGE`, `UPSERT`, stored procedures, or `UPDATE ... RETURNING` may have different semantics and API support depending on the DB/driver. Do not force a single JDBC calling pattern across all vendor extensions.

## 3. Properly Understanding `0` from `executeUpdate`

`0` **is not necessarily an error**. For an update statement, it usually indicates that no rows were reported as affected. For example:

~~~sql
UPDATE orders
SET status = 'CANCELLED'
WHERE id = 999999 AND status = 'PENDING';
~~~

If there are no matching rows, the update count can be 0, and JDBC **does not automatically throw `SQLException`** for that reason alone. The application must decide whether this is a valid case or a business conflict.

Also distinguish three situations:

- **Row not found**: the `WHERE` condition matches no records.
- **Row exists, but another condition does not match**: e.g., `id` matches, but `status` has already moved away from `PENDING`.
- **Row already holds the assigned value**: with some DBs/drivers, the reported row count may reflect *matched rows* or *actually changed rows*, depending on configuration and DBMS semantics.

For instance, `UPDATE products SET price = 100 WHERE id = 1` when `price` is already `100` can yield different count interpretations across DBMSs or driver configurations. If the business logic needs to know **whether the row exists** or **whether the value actually changed**, design an appropriate SQL condition or supplementary query; do not over-infer from the count.

For DDL, `executeUpdate()` may return `0` even when the table was created successfully. Thus:

~~~java
int count = statement.executeUpdate("CREATE TABLE sample (id INT)");
// count == 0 does not mean CREATE TABLE failed.
~~~

This code is illustrative; DDL syntax and table creation privileges depend on the database. Success or failure of DDL is determined by whether the statement completes execution or throws an exception, not by whether count is greater than 0.

## 4. Reading a Result Set with `executeQuery()` and `ResultSet`

`executeQuery()` returns a `ResultSet` for queries that produce a data set:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderQueries {
    private final DataSource dataSource;

    public OrderQueries(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long countReturnedOrders(long customerId) throws SQLException {
        String sql = """
                SELECT id, status
                FROM orders
                WHERE customer_id = ?
                ORDER BY id
                """;

        long rowCount = 0L;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, customerId);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    long id = rows.getLong("id");
                    String status = rows.getString("status");

                    // The application actually stepped through one result row.
                    rowCount++;

                    // Row-by-row processing for illustration only.
                    System.out.println(id + " -> " + status);
                }
            }
        }

        return rowCount;
    }
}
~~~

Meaning of the calls:

- `statement.executeQuery()` returns a `ResultSet` and **does not return a row count**.
- `rows.next()` returns `true` when the cursor moves to a valid data row; `false` when no rows remain.
- `rows.getLong("id")` and `rows.getString("status")` read **column values in the current row**.
- The `rowCount` variable is **counted by the application itself**, not an update count obtained from JDBC.
- The loop may execute zero times if the query has no matching records. `ResultSet` is still a valid result, just empty.

For large results, iterating over everything just to count can consume time, hold connections, and transfer unnecessary data. In many situations, an aggregate `COUNT(*)` query or pagination design is more suitable.

### `ResultSet.getRow()` Is Not a Method to Get Total Row Count

`ResultSet.getRow()` returns the **current row position** starting from 1, or `0` when the cursor is not on a valid row. It **does not by itself tell you the total number of rows in the entire result**.

Some *scrollable* `ResultSet` instances support moving to the last row and using `getRow()` to obtain the final position. However:

- The default `ResultSet` is normally `TYPE_FORWARD_ONLY`, which does not support arbitrary `last()` calls.
- The driver may need to buffer or transfer a large amount of data to locate the last row.
- Moving the cursor affects subsequent reading state.
- Counting by iterating is not the same as "total records in the DB" if the query has `LIMIT`/`OFFSET` or other processing.

Therefore, when you need a count in the DB, prefer an explicit counting SQL query.

## 5. SQL `COUNT(*)`: One Result Row Containing One Count Value

To find out how many orders match a condition, you can ask the database directly:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE customer_id = 42 AND status = 'PENDING';
~~~

If 1,250 orders match, the query **returns one row** and the count column has the value `1250`.

~~~text
SELECT COUNT(*) ...                -- An aggregate query
          │
          ▼
       ResultSet
       ┌───────────┐
       │ count     │
       ├───────────┤
       │ 1250      │  ← One row containing the number 1250
       └───────────┘

Row count in ResultSet = 1
COUNT(*) column value  = 1250
Update count           = not applicable to this SELECT
~~~

Java pattern:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public static long countPending(DataSource dataSource, long customerId)
        throws SQLException {

    String sql = """
            SELECT COUNT(*)
            FROM orders
            WHERE customer_id = ? AND status = ?
            """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setLong(1, customerId);
        statement.setString(2, "PENDING");

        try (ResultSet rows = statement.executeQuery()) {
            if (!rows.next()) {
                throw new SQLException("COUNT(*) did not return a row");
            }
            return rows.getLong(1);
        }
    }
}
~~~

`getLong(1)` reads the first column's value; `COUNT(*)` often uses a wide integer type, so reading with `long` is more suitable than `int` in many cases. The returned SQL name and type may vary by driver, but the query/column-reading pattern remains as above.

**Two easily confused details:**

1. A plain `SELECT COUNT(*)` (without `GROUP BY` or a `HAVING` clause eliminating groups) returns **one row**, even when the number of matching records is 0.
2. `SELECT category, COUNT(*) FROM products GROUP BY category` returns **multiple rows**, each containing the count for **one group**. The number of rows in the `ResultSet` is then the number of groups, not the sum of the `COUNT(*)` values.

Counting first and running a `SELECT` afterward can also yield different results if data changes between the two queries. If consistency is required, place both inside a transaction with an appropriate isolation level, or use a DB-specific solution.

## 6. Comparison Through a Practical Scenario

Suppose there are five orders in `PENDING` status for customer 42:

| Step | SQL | API | Value Received |
| --- | --- | --- | --- |
| 1 | `SELECT COUNT(*) FROM orders WHERE customer_id=42 AND status='PENDING'` | `executeQuery()` | A `ResultSet` containing the number `5` |
| 2 | `UPDATE orders SET status='PAID' WHERE customer_id=42 AND status='PENDING'` | `executeUpdate()` | Update `int`, e.g., `5` |
| 3 | `SELECT id FROM orders WHERE customer_id=42 AND status='PAID'` | `executeQuery()` | `ResultSet` containing `id` rows (could be more than five rows) |

In step 1, **`5` is a value inside the result set**. In step 2, **`5` is the update count of a data-modifying statement**. In step 3, the row count can be greater than five if there were already `PAID` orders previously.

Even when step 1 and step 2 are run back-to-back, the two numbers are not guaranteed to be equal under all conditions: another transaction could modify data, `WHERE` conditions could differ, or the driver/DB could have different counting rules. Use the count as a signal, not as complete proof of data state.

## 7. `executeLargeUpdate()` and Integer Limits

`Statement.executeUpdate(...)` and `PreparedStatement.executeUpdate()` return `int`. If an operation may affect a very large number of rows (exceeding what `int` can represent), JDBC adds the `executeLargeUpdate()` API returning `long`:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

// Example: processing a large amount of data.
// The driver must support the JDBC large update API.
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "DELETE FROM old_events WHERE created_at < ?")) {

    statement.setTimestamp(1, cutoff);
    long affectedRows = statement.executeLargeUpdate();

    System.out.println("Affected rows: " + affectedRows);
}
~~~

`dataSource` and `cutoff` are supplied externally; do not delete real data while just studying the example. A driver may throw `SQLFeatureNotSupportedException` if large update methods are not supported; therefore verify the JDBC driver version when choosing this API.

**Choose the return type based on the problem:**

| Method | Return Type | Use When |
| --- | --- | --- |
| `executeUpdate()` | `int` | Updated row count fits within `int` range |
| `executeLargeUpdate()` | `long` | Need to represent counts larger than the `int` limit and supported by driver |
| `getUpdateCount()` | `int` | Reading the update count of the current result after `execute()` |
| `getLargeUpdateCount()` | `long` | The `long` count version of the current result if supported by driver |

Do not blindly cast `long` down to `int` when row counts can be large; casting loses information.

## 8. `Statement.execute()` and `getUpdateCount()`

An application does not always know in advance whether an SQL statement will return a data table or an update count. JDBC has the general-purpose method `Statement.execute(sql)`:

~~~java
boolean hasResultSet = statement.execute(sql);
~~~

The boolean value means:

- `true`: the **first result** is a `ResultSet`; read via `statement.getResultSet()`.
- `false`: the first result is an update count **or there is no result**; call `statement.getUpdateCount()` to distinguish.

Example:

~~~java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.Statement;
import java.sql.SQLException;

// sql is a statement controlled by the application, without direct input concatenation.
try (Connection connection = dataSource.getConnection();
     Statement statement = connection.createStatement()) {

    boolean hasRows = statement.execute(sql);

    if (hasRows) {
        try (ResultSet rows = statement.getResultSet()) {
            while (rows.next()) {
                System.out.println(rows.getObject(1));
            }
        }
    } else {
        int count = statement.getUpdateCount();

        if (count == -1) {
            System.out.println("No update count");
        } else {
            System.out.println("Affected row count: " + count);
        }
    }
}
~~~

### When Does `getUpdateCount()` Return `-1`?

Per the JDBC contract, `getUpdateCount()` returns the **affected row count of the current result**, or `-1` when **the current result is a `ResultSet` or there are no more results**.

Therefore, check the context:

| Current State | `execute(...)` / `getUpdateCount()` |
| --- | --- |
| Result is a `ResultSet` | `execute(...)` returns `true`; `getUpdateCount()` returns `-1` |
| Result is update count `0` | `execute(...)` returns `false`; `getUpdateCount()` returns `0` |
| Result is update count `n > 0` | `execute(...)` returns `false`; `getUpdateCount()` returns `n` |
| No current result | `execute(...)` may return `false`; `getUpdateCount()` returns `-1` |

**Do not confuse `-1` with "the query affected minus one row"**. It is a sentinel indicating **there is no update count at the current position**.

### When a Statement Returns Multiple Results

Stored procedures or DB-specific SQL may return multiple result sets and/or update counts. After processing the current result, use `getMoreResults()` to advance and continue checking `getUpdateCount()`:

~~~java
boolean hasRows = statement.execute(sql);

while (true) {
    if (hasRows) {
        try (ResultSet rows = statement.getResultSet()) {
            while (rows.next()) {
                // Read needed data.
                rows.getObject(1);
            }
        }
    } else {
        int count = statement.getUpdateCount();
        if (count == -1) {
            break; // No more results.
        }

        System.out.println("Update count: " + count);
    }

    hasRows = statement.getMoreResults();
}
~~~

`getMoreResults()` by default may close the current `ResultSet` when advancing; the example already closes the result set via `try-with-resources`. Multi-result support level depends on the DB/driver. In regular applications with a clear `SELECT` or `UPDATE`, prefer `executeQuery()` and `executeUpdate()` because they are easier to read.

## 9. Batch Execution: Each Statement Has a Count Value

With `PreparedStatement.addBatch()` and `executeBatch()`, JDBC returns an **`int[]` array**, not a single number:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.Statement;
import java.sql.SQLException;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "UPDATE orders SET status = ? WHERE id = ?")) {

    statement.setString(1, "SHIPPED");
    statement.setLong(2, 101L);
    statement.addBatch();

    statement.setString(1, "SHIPPED");
    statement.setLong(2, 102L);
    statement.addBatch();

    int[] counts = statement.executeBatch();

    for (int i = 0; i < counts.length; i++) {
        int count = counts[i];

        if (count >= 0) {
            System.out.println("Item " + i + ": " + count);
        } else if (count == Statement.SUCCESS_NO_INFO) {
            System.out.println("Item " + i + ": success, count unknown");
        } else if (count == Statement.EXECUTE_FAILED) {
            System.out.println("Item " + i + ": failed");
        }
    }
}
~~~

Meaningful values:

| Value | Constant | Meaning |
| --- | --- | --- |
| `0` or positive integer | Specific count | Number of rows reported as affected by the corresponding batch item |
| `-2` | `Statement.SUCCESS_NO_INFO` | The item succeeded, but the driver did not provide the affected row count |
| `-3` | `Statement.EXECUTE_FAILED` | The item failed (when the driver continues processing after an error and reports per-item results) |

When a batch encounters an error, `executeBatch()` may throw `BatchUpdateException`. The exception's `getUpdateCounts()` provides information about processed statements; depending on the driver, the array may contain only items that succeeded before stopping, or also include `EXECUTE_FAILED` when the driver continues executing after an error. If `executeLargeBatch()` is used, the result is `long[]` with corresponding sentinel values.

Do not blindly sum all elements of `counts`, because `-2` and `-3` are not negative row counts. If the system requires a batch to be "all succeed or nothing changes," wrap the statements in a managed transaction, handle rollback, and verify the actual driver/DB behavior.

## 10. Applying Update Counts to Business Logic Control

An update count is not just for logging; it is a useful signal for determining whether an operation actually matched the expected rows.

For example, an update request using **optimistic locking** based on a `version` column:

~~~sql
UPDATE products
SET price = ?, version = version + 1
WHERE id = ? AND version = ?;
~~~

Java pattern:

~~~java
public static boolean updatePrice(
        java.sql.Connection connection,
        long productId,
        int expectedVersion,
        java.math.BigDecimal newPrice) throws java.sql.SQLException {

    String sql = """
            UPDATE products
            SET price = ?, version = version + 1
            WHERE id = ? AND version = ?
            """;

    try (java.sql.PreparedStatement statement =
                 connection.prepareStatement(sql)) {

        statement.setBigDecimal(1, newPrice);
        statement.setLong(2, productId);
        statement.setInt(3, expectedVersion);

        int affected = statement.executeUpdate();
        if (affected > 1) {
            throw new java.sql.SQLException(
                    "Unexpected row count for primary key update: " + affected);
        }

        return affected == 1;
    }
}
~~~

Assuming `products.id` is the primary key: **`1`** usually indicates one row matched the id and version conditions, while **`0`** indicates no row matched (the record may have been deleted or its version changed). The caller needs to decide whether to report a conflict and possibly re-read the data.

Avoid programming like this:

~~~java
// Misleading if the statement could affect multiple rows.
if (statement.executeUpdate() > 0) {
    return true;
}
~~~

when business logic **requires exactly one row**. For an `UPDATE` by primary key and version condition, using `affected == 1` and handling `0` per business rules expresses intent more clearly.

### Count Does Not Replace Transactions

`executeUpdate()` returning a count does not mean the data has been permanently committed. If `autoCommit=false` and the transaction is rolled back after the statement reports `1`, that update can still be undone:

~~~text
connection.setAutoCommit(false)
    │
    ├── UPDATE ... → executeUpdate() returns 1
    ├── Another step fails
    ├── connection.rollback()
    └── Previously modified row is undone by the transaction
~~~

Therefore, when you need to guarantee integrity across multiple SQL steps, use explicit transactions, `commit()` on success, `rollback()` on failure, and close resources. In an application with a transaction manager, let the framework own the transaction boundary and use the update count only as the execution signal of the statement.

## 11. Statements That Return Rows While Modifying Data: A Special Case

Some DBMSs allow syntax such as:

~~~sql
UPDATE products
SET price = price + 10
WHERE id = 5
RETURNING id, price;
~~~

This is an example of **vendor-specific** syntax (such as PostgreSQL). The statement updates data while simultaneously returning **rows**. In this case, the appropriate API for reading results and driver support may differ from a standard `UPDATE`; check driver/DB documentation, and consider using `execute()` and then inspecting `getResultSet()`.

**Do not mechanically assume** that every statement starting with `UPDATE` must call `executeUpdate()` or cannot return rows. Conversely, a `SELECT` returning a count via `COUNT(*)` is still a query returning a `ResultSet`, even though the result contains an integer.

When you need to retrieve keys newly generated by an `INSERT`, JDBC also supports `Statement.RETURN_GENERATED_KEYS` and `getGeneratedKeys()`. `executeUpdate()` can return the inserted row count while `getGeneratedKeys()` returns a **`ResultSet` containing the keys**—these are **two results with separate meanings**:

~~~java
try (java.sql.PreparedStatement insert =
             connection.prepareStatement(
                     "INSERT INTO products(name) VALUES (?)",
                     java.sql.Statement.RETURN_GENERATED_KEYS)) {

    insert.setString(1, "Keyboard");
    int affected = insert.executeUpdate();

    try (java.sql.ResultSet keys = insert.getGeneratedKeys()) {
        if (affected == 1 && keys.next()) {
            long generatedId = keys.getLong(1);
            System.out.println("New ID: " + generatedId);
        }
    }
}
~~~

Key generation syntax and support level depend on the DB/driver; `connection` is an open connection passed from outside. `getGeneratedKeys()` does not turn the update count into a `ResultSet` row count, nor does it guarantee the key result contains the exact same number of rows as the count in all cases.

## 12. Common Mistakes and How to Handle Them

| Confusion | Consequence | Correct Approach |
| --- | --- | --- |
| Using `executeQuery()` for a normal `UPDATE` | Wrong result type, may throw `SQLException` | Use `executeUpdate()` for non-row-returning DML |
| Using `executeUpdate()` for a normal `SELECT` | Cannot read data rows, may throw an error | Use `executeQuery()` and iterate `ResultSet` |
| Seeing count `0` and treating it as an SQL error | Mishandles zero matching rows or successful DDL | Interpret according to statement type and business contract |
| Seeing `-1` from `getUpdateCount()` and treating it as minus one row | Incorrect metric reporting | Understand `-1` means no update count in the current state |
| Using `ResultSet.getRow()` to get total row count | Confuses current row index with total results | Count while iterating or query `COUNT(*)` |
| Treating `COUNT(*)` number as `ResultSet` row count | Confuses "one row holding a count" with "many data rows" | Read the column value from the aggregate result set |
| Adding `SUCCESS_NO_INFO` into a batch total | Negative math and wrong totals | Check sentinels before summing |
| Using update count to conclude data is committed | Ignores transactions/rollback | Manage transactions and check final outcome |
| Checking only `affected > 0` on primary-key update | Misses abnormal multi-row impact | Check `affected == 1` if business logic requires one row |
| Assuming `UPDATE...RETURNING` uses the same API as every `UPDATE` | Fails when query returns a row set | Check DB/driver features and choose API by result type |

## 13. Self-Check Questions

**Question 1.** `UPDATE orders ...` returns `2` from `executeUpdate()`. What does `2` mean?

It is the **update count reported by the driver for the executed statement**, usually meaning two rows were affected. It does not guarantee that a subsequent `SELECT` will return exactly two rows or that the transaction has committed.

**Question 2.** `SELECT COUNT(*) FROM orders` returns the number `500`. How many rows does the `ResultSet` contain?

For an aggregate query without `GROUP BY`, the `ResultSet` normally contains **one row** and one column with value `500`. Not 500 rows.

**Question 3.** Is `executeUpdate()` returning `0` a `SQLException`?

No. It can be a valid result when no DML rows matched, or for a DDL statement without an update count. SQL errors are reported via exceptions or corresponding error mechanisms.

**Question 4.** When `statement.execute(sql)` returns `false`, did the statement definitely affect 0 rows?

No. `false` only indicates that the first result **is not a `ResultSet`**. Call `getUpdateCount()`: `0` is a valid count, and `-1` indicates no current update count.

**Question 5.** When `executeBatch()` returns `[1, -2, 0]`, is the total affected rows equal to `-1`?

No. `-2` is `SUCCESS_NO_INFO`, meaning the batch item succeeded but the affected row count is unknown. We only know the other items have counts `1` and `0` respectively; an exact total cannot be computed for the whole batch.

**Question 6.** Why does optimistic locking typically check `affected == 1`?

Because for an update by primary key with a version condition, exactly one matching row indicates the record met the conditions when the statement ran. `0` can indicate the record changed or does not exist; more than one row is an anomaly requiring investigation.

**Key takeaway:** **`executeUpdate()` / `executeLargeUpdate()` returns the row count reported by a DML statement as affected; `executeQuery()` returns a `ResultSet` containing data rows; `SELECT COUNT(*)` returns a count value inside a `ResultSet`.** With general `execute()`, check the result type before reading `getUpdateCount()`; interpret `0` and `-1` in context. Always verify update counts against business requirements while managing transactions and JDBC lifecycles separately.
