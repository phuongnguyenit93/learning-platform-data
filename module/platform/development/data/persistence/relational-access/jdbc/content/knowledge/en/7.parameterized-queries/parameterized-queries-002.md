# Parameter Numbering and Positional Binding in JDBC

## 1. Why does parameter position matter?

In the **Parameterized Queries** chapter, `PreparedStatement` is the central tool of **JDBC (Java Database Connectivity)**, the Java API for accessing relational databases. Instead of concatenating data directly into an SQL string, we place question marks `?` at the positions where values should be passed and use `setXxx(index, value)` methods to bind parameters.

For example, suppose an application needs to find orders for a customer with a total amount of 500,000 VND or more:

~~~sql
SELECT id, customer_id, total_amount
FROM orders
WHERE customer_id = ? AND total_amount >= ?
~~~

The two `?` symbols represent **two separate parameters**. The first parameter is the customer ID, and the second is the minimum amount. Swapping their positions can cause a data type error, or worse, succeed while returning incorrect results.

After this lesson, you will be able to accurately determine the order of parameters in SQL, bind values at the right position and type, handle repeated parameters, `NULL` values, dynamic SQL, and common bugs when reusing a `PreparedStatement`.

## 2. Rule number one: JDBC counts parameters from 1

For `java.sql.PreparedStatement`, **parameter indices start at 1**, not at 0 like Java arrays. Read the SQL statement **from left to right**, numbering each `?` acting as a *parameter marker*:

~~~text
SQL:  SELECT id FROM orders
      WHERE customer_id = ? AND total_amount >= ? AND status = ?
                          [1]                    [2]            [3]

Java: ps.setLong(1, customerId);
      ps.setBigDecimal(2, minimumTotal);
      ps.setString(3, status);
~~~

If the SQL has three markers, you must bind parameters at indices **1, 2, and 3**:

| `?` Position | Corresponding SQL Expression | Java Value | Binding Call |
| --- | --- | --- | --- |
| 1 | `customer_id = ?` | `long customerId` | `ps.setLong(1, customerId)` |
| 2 | `total_amount >= ?` | `BigDecimal minimumTotal` | `ps.setBigDecimal(2, minimumTotal)` |
| 3 | `status = ?` | `String status` | `ps.setString(3, status)` |

Key points to remember:

- **The index depends on the `?` position in the SQL statement**, not on table column order, Java variable order, the order you mentally picture conditions, or column positions in `ResultSet`.
- **Each `?` is an independent position**, even if two positions must receive the same value.
- You can call setter methods in any order, but the **final value at each index** must match its corresponding marker before execution.
- `setXxx(0, ...)` is wrong because JDBC has no parameter 0. Using an index beyond the marker count also causes an error.
- Standard JDBC `PreparedStatement` uses **positional** parameters; it does not natively support named syntax like `:customerId` found in some frameworks.

> **Distinction:** `ResultSet.getString(1)` also counts columns from 1, but `ResultSet` column indices are **independent** of `PreparedStatement` parameter indices.

## 3. Complete example: three parameters at three positions

Suppose there is an `orders` table:

~~~sql
CREATE TABLE orders (
    id           BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    total_amount DECIMAL(15, 2) NOT NULL,
    status       VARCHAR(30) NOT NULL,
    note         VARCHAR(500)
);
~~~

The following method finds orders for a customer by minimum amount and status:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderSearch {
    private final DataSource dataSource;

    public OrderSearch(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void printOrders(long customerId, BigDecimal minimumTotal,
                            String status) throws SQLException {
        String sql = """
                SELECT id, customer_id, total_amount, status
                FROM orders
                WHERE customer_id = ?
                  AND total_amount >= ?
                  AND status = ?
                ORDER BY id
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, customerId);        // customer_id = ?
            ps.setBigDecimal(2, minimumTotal); // total_amount >= ?
            ps.setString(3, status);          // status = ?

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    long id = rs.getLong("id");
                    BigDecimal total = rs.getBigDecimal("total_amount");
                    System.out.println(id + ": " + total);
                }
            }
        }
    }
}
~~~

This example uses Java 17 (text blocks `"""` are available since Java 15) and a configured `DataSource`. A call:

~~~java
OrderSearch search = new OrderSearch(dataSource);
search.printOrders(
        42L,
        new BigDecimal("500000.00"),
        "PAID");
~~~

places **42** into marker 1, **500000.00** into marker 2, and **PAID** into marker 3. `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` after the query finishes.

**How to self-check:** read the SQL first, list the markers in order of appearance, then match each `setXxx` call against that list. Do not guess the order based on variable names.

## 4. Every marker must be bound to an appropriate value

### 4.1. Missing a setter call

~~~java
String sql = "SELECT id FROM orders WHERE customer_id = ? AND status = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 42L);
    // Forgot ps.setString(2, "PAID").
    try (ResultSet rs = ps.executeQuery()) {
        // May throw SQLException because parameter 2 is not set.
    }
}
~~~

An unbound marker prevents the statement from executing properly under the JDBC contract; the driver typically reports a missing parameter error. **Do not** assume an unbound marker automatically becomes SQL `NULL`.

### 4.2. Using index 0 or out-of-range index

~~~java
String sql = "SELECT id FROM orders WHERE customer_id = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    // Wrong: there is no parameter 0.
    // ps.setLong(0, 42L);

    // Wrong: SQL only has one question mark.
    // ps.setLong(2, 42L);

    // Correct:
    ps.setLong(1, 42L);
}
~~~

### 4.3. Swapping positions with matching data types

A dangerous bug occurs when two markers share the same type, for example:

~~~sql
UPDATE orders
SET status = ?
WHERE status = ?
~~~

~~~java
// May execute with no syntax or type error, but the logic is reversed!
ps.setString(1, "PENDING");
ps.setString(2, "PAID");
~~~

This snippet changes `PAID` orders back to `PENDING`. If the goal was to change `PENDING` to `PAID`, the values must be in the opposite order. This shows that JDBC only knows *parameter positions and types*, not your business intent.

### 4.4. Binding the same parameter repeatedly

On a prepared statement, calling `setXxx` multiple times for the same index before execution updates the value at that position with the latest call:

~~~java
ps.setString(1, "PENDING");
ps.setString(1, "PAID"); // Position 1 now has value "PAID".
~~~

This is not how you bind a new parameter. To bind the second marker, you must pass **index 2**.

## 5. Same value appearing multiple times still requires binding multiple positions

Suppose you deduct money from an account while checking its current balance inside the same `UPDATE` statement:

~~~sql
UPDATE account
SET balance = balance - ?
WHERE id = ? AND balance >= ?
~~~

The SQL has **three** markers. The amount value appears at marker 1 and marker 3, but JDBC **does not automatically know that both markers share the same value**:

| Marker | Purpose | Value to Bind |
| --- | --- | --- |
| 1 | Amount to deduct | `amount` |
| 2 | Account ID | `accountId` |
| 3 | Minimum required balance | `amount` |

~~~java
String sql = """
    UPDATE account
    SET balance = balance - ?
    WHERE id = ? AND balance >= ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setBigDecimal(1, amount);
    ps.setLong(2, accountId);
    ps.setBigDecimal(3, amount); // Same amount, separate marker.

    int updatedRows = ps.executeUpdate();
    if (updatedRows != 1) {
        throw new SQLException("Account not found or insufficient balance");
    }
}
~~~

Checking `balance >= ?` within the `UPDATE` statement also lets the database validate and modify the balance as an atomic operation depending on DBMS semantics, avoiding the "read balance, check in Java, then update" pattern that is prone to concurrency races. Transaction rules across multiple SQL statements still need to be managed separately.

## 6. Choosing `setXxx` to match the data type

Having the right position with the **wrong type** can still cause conversion errors, data loss, or unexpected results. Common mappings include:

| Java Data | Method | Common SQL Column Type |
| --- | --- | --- |
| `long` | `setLong(index, value)` | `BIGINT` |
| `int` | `setInt(index, value)` | `INTEGER` |
| `String` | `setString(index, value)` | `VARCHAR`, `CHAR` |
| `BigDecimal` | `setBigDecimal(index, value)` | `DECIMAL`, `NUMERIC` |
| `boolean` | `setBoolean(index, value)` | `BOOLEAN` if supported by DBMS |
| `java.sql.Date` | `setDate(index, value)` | `DATE` |
| `java.sql.Timestamp` | `setTimestamp(index, value)` | `TIMESTAMP` |
| SQL `NULL` value | `setNull(index, sqlType)` | Type specified by `java.sql.Types` |

Example with `LocalDate`:

~~~java
java.time.LocalDate createdOn = java.time.LocalDate.of(2026, 11, 16);
ps.setDate(1, java.sql.Date.valueOf(createdOn));
~~~

With JDBC 4.2 and a driver that supports `java.time` mappings, `ps.setObject(1, createdOn)` may also be appropriate. Non-standard or vendor-defined types may require specific SQL types or binding approaches.

### 6.1. Binding SQL NULL at the right position and type

If a condition is `? IS NULL` or an updated column is nullable, distinguish Java `null` from the literal string `"null"`. Example updating an optional note:

~~~java
String sql = "UPDATE orders SET note = ? WHERE id = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    String note = null;
    if (note == null) {
        ps.setNull(1, java.sql.Types.VARCHAR);
    } else {
        ps.setString(1, note);
    }
    ps.setLong(2, 42L);
    ps.executeUpdate();
}
~~~

`setNull(1, Types.VARCHAR)` binds **SQL NULL** for marker 1. You cannot omit the setter call just because the Java value is `null`. Some drivers support `setObject(index, null)`, but explicitly specifying the SQL type avoids cases where the parameter type cannot be inferred.

**Note:** `WHERE note = NULL` or `WHERE note = ?` with a marker bound to SQL `NULL` is **not equivalent** to `WHERE note IS NULL` in SQL three-valued logic. When searching for NULL values, use `IS NULL` or construct an expression appropriate for your DBMS.

## 7. Dynamic SQL changes parameter ordering

A common requirement is searching orders with several **optional** conditions. When clauses containing `?` are added or removed, the indices of subsequent markers shift as well. Do not hardcode `setString(3, ...)` if the current query only has two markers.

The method example below belongs in an appropriate Java class and only concatenates **fixed SQL fragments controlled by the developer**; user data is still passed via `setXxx`:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public void searchOptionalFilters(
        DataSource dataSource,
        Long customerId,
        BigDecimal minimumTotal,
        String status) throws SQLException {

    StringBuilder sql = new StringBuilder(
            "SELECT id, total_amount FROM orders WHERE 1 = 1");

    if (customerId != null) {
        sql.append(" AND customer_id = ?");
    }
    if (minimumTotal != null) {
        sql.append(" AND total_amount >= ?");
    }
    if (status != null) {
        sql.append(" AND status = ?");
    }
    sql.append(" ORDER BY id");

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps =
                 connection.prepareStatement(sql.toString())) {

        int index = 1;
        if (customerId != null) {
            ps.setLong(index++, customerId);
        }
        if (minimumTotal != null) {
            ps.setBigDecimal(index++, minimumTotal);
        }
        if (status != null) {
            ps.setString(index++, status);
        }

        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                System.out.println(rs.getLong("id"));
            }
        }
    }
}
~~~

What `index++` does: it uses the current index value for binding, **then increments it by 1**. When `customerId` is absent but `minimumTotal` is present, `total_amount >= ?` becomes marker **1**. If `status` is also present, it receives marker **2**:

| Enabled Conditions | SQL Markers in Order | Indices to Bind |
| --- | --- | --- |
| Only `customerId` | `customer_id = ?` | `customerId → 1` |
| Only `minimumTotal` and `status` | `total_amount >= ?`, `status = ?` | `minimumTotal → 1`, `status → 2` |
| All three | `customer_id = ?`, `total_amount >= ?`, `status = ?` | `1, 2, 3` respectively |
| No optional conditions | No markers | Do not call `setXxx` |

If there are many complex conditions, you can store a list of *parameter binder* objects matching each clause in the exact order they are appended to the SQL. The key rule is to **build the SQL and bind values in the exact same order**.

## 8. `IN` lists do not auto-expand from a single question mark

In standard JDBC, **one `?` represents one parameter**, and does not automatically expand a `List<Long>` into multiple placeholders:

~~~sql
-- Wrong if you expect to pass a List<Long> directly and have JDBC expand it:
SELECT id FROM orders WHERE id IN (?)
~~~

If there are three IDs, the standard approach is to generate three markers:

~~~sql
SELECT id FROM orders WHERE id IN (?, ?, ?)
~~~

Example generating the exact number of placeholders for the list size, then binding left to right:

~~~java
List<Long> ids = java.util.List.of(10L, 20L, 30L);
if (ids.isEmpty()) {
    return; // For "filter by ID", no IDs means no results.
}

String placeholders = String.join(
        ", ", java.util.Collections.nCopies(ids.size(), "?"));
String sql = "SELECT id FROM orders WHERE id IN (" + placeholders + ")";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (int i = 0; i < ids.size(); i++) {
        ps.setLong(i + 1, ids.get(i));
    }
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong(1));
        }
    }
}
~~~

This snippet assumes imports, the `connection` variable, and enclosing method context already exist. `i` is the Java list index (starting at **0**), while `i + 1` is the JDBC parameter marker index (starting at **1**). Concatenating `?` here is safe because only fixed symbol strings are joined, never user-supplied ID values.

Some DBMSs/drivers support SQL arrays or table-valued parameters to pass sets of values, but syntax and APIs differ; **you cannot assume `IN (?)` turns into `IN (?, ?, ?)`**.

## 9. Reusing a `PreparedStatement`: rebind all parameters

A `PreparedStatement` can be executed multiple times with different values. Parameter values **may persist** across executions, so all positions should be rebound for each dataset to avoid accidentally reusing values from the previous run.

~~~java
String sql = "UPDATE orders SET status = ? WHERE id = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    String[] statuses = {"PAID", "CANCELLED"};
    long[] ids = {10L, 11L};

    for (int i = 0; i < ids.length; i++) {
        ps.setString(1, statuses[i]); // Marker 1.
        ps.setLong(2, ids[i]);        // Marker 2.
        ps.executeUpdate();
    }
}
~~~

If a parameter may be absent on one iteration, you must still explicitly bind a typed `NULL` or call `clearParameters()` and rebind everything. `clearParameters()` clears the bound values on the statement; **it does not replace required parameter binding**:

~~~java
ps.clearParameters();
ps.setString(1, nextStatus);
ps.setLong(2, nextId);
ps.executeUpdate();
~~~

With batch updates, binding every parameter set completely before `addBatch()` is equally important:

~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE orders SET status = ? WHERE id = ?")) {
    for (long id : new long[]{10L, 11L, 12L}) {
        ps.setString(1, "ARCHIVED");
        ps.setLong(2, id);
        ps.addBatch();
    }
    int[] updateCounts = ps.executeBatch();
}
~~~

Each parameter set must be fully bound so batch entries do not accidentally pick up values from the previous iteration. When the batch is committed still depends on `autoCommit` mode, transactions, and the DBMS, not on parameter numbering.

## 10. Limitations and security notes

`PreparedStatement` protects passing **values** via binding and prevents SQL injection caused by concatenating input data directly into SQL syntax:

~~~java
// Avoid: user input can alter SQL syntax.
String sqlUnsafe = "SELECT id FROM orders WHERE status = '" + userStatus + "'";

// Prefer: data is passed as a parameter.
String sqlSafe = "SELECT id FROM orders WHERE status = ?";
try (PreparedStatement ps = connection.prepareStatement(sqlSafe)) {
    ps.setString(1, userStatus);
}
~~~

However, `?` markers **cannot replace** table names, column names, SQL keywords, or entire clause fragments:

~~~sql
-- Cannot bind a column name for ORDER BY as an identifier:
SELECT id FROM orders ORDER BY ?
~~~

The query above (if accepted by the DBMS) typically treats `?` as a **value**, not as "select column by the passed-in name". If users are allowed to pick a sort field, map that choice to a set of allowed constant column names and concatenate **only the controlled column name** into the SQL. Use `setXxx` for all comparison values.

**`?` characters inside string literals or DBMS-specific syntax** may be treated differently from parameter markers by the driver. Do not count all `?` characters by raw string scanning when SQL contains literals, comments, or special operators; determine actual markers according to SQL syntax and driver documentation.

## 11. Diagnosing parameter position errors

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Error for parameter index `0` | Bringing Java 0-based array indexing to JDBC | The first marker is always 1. |
| "parameter index out of range" error | Binding an index larger than the marker count | Recount actual markers in the SQL from left to right. |
| Missing parameter error | A `?` was left unbound, or `clearParameters()` was called without rebinding everything | Match every marker against a setter before `execute...`. |
| Query returns wrong rows with no SQL error | Swapped values between two markers of the same type | Write out an `index → SQL expression → Java variable` map. |
| Precision loss or conversion error | Using `setString` or `setInt` for incompatible data | Use the matching setter and check the SQL column type. |
| NULL comparison does not match | Omitting the setter or using `= NULL` | Bind typed `setNull` and use `IS NULL` when needed. |
| Index error in dynamic SQL | Removing a condition while keeping hardcoded indices | Build SQL and bind conditionally in the same order; use `int index = 1`. |
| `IN (?)` query accepts only one value | Assuming JDBC expands a list into multiple markers | Generate the right number of `?` or use a DBMS-specific feature. |
| Next execution uses values from previous run | Reusing a statement without binding all positions | Rebind all parameters, or call `clearParameters()` then rebind. |

JDBC provides `PreparedStatement.getParameterMetaData()` and `ParameterMetaData.getParameterCount()` to query parameter information **when supported by the driver**. This is a diagnostic aid, not a guarantee that every driver returns complete metadata:

~~~java
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    int count = ps.getParameterMetaData().getParameterCount();
    System.out.println("Parameter count: " + count);
}
~~~

Avoid logging all bound values directly in production environments, especially passwords, tokens, personal identifiers, or financial data. You can log the query name, parameter count, `SQLState`, and parameter position in controlled diagnostic environments.

## 12. Practice exercises

**Exercise 1 — Fill in the missing indices.** Given the SQL:

~~~sql
SELECT id FROM orders
WHERE status = ? AND customer_id = ? AND total_amount BETWEEN ? AND ?
~~~

Bind `"PAID"`, `42L`, `100000.00`, and `500000.00`. Answer:

~~~java
ps.setString(1, "PAID");
ps.setLong(2, 42L);
ps.setBigDecimal(3, new BigDecimal("100000.00"));
ps.setBigDecimal(4, new BigDecimal("500000.00"));
~~~

**Exercise 2 — Find the bug.** What is wrong with the snippet below?

~~~java
String sql = "DELETE FROM orders WHERE customer_id = ? AND status = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "CANCELLED");
    ps.setLong(2, 42L);
    ps.executeUpdate();
}
~~~

**Answer:** marker 1 is `customer_id`, so it must call `setLong(1, 42L)`; marker 2 is `status`, so it must call `setString(2, "CANCELLED")`. Both SQL and Java have two parameters, but their positions are swapped.

**Exercise 3 — Dynamic SQL.** When `customerId` is absent but `status="PAID"` is present, determine the index of `status` in the example in Section 7. Answer: **1** if no preceding optional condition is enabled, or **2** if `minimumTotal` is enabled before it.

**Exercise 4 — Repeated marker.** Write the three setter calls for `UPDATE account SET balance = balance - ? WHERE id = ? AND balance >= ?`. Ensure the amount is bound at both markers **1** and **3**, and the account ID at marker **2**.

## 13. Checklist for using `PreparedStatement`

- **Read SQL from left to right** to determine what value each `?` marker actually represents.
- **Number parameters starting at 1**, independent of Java array indices, table column order, and `ResultSet` columns.
- **Bind every marker**, including markers that receive the same value or SQL `NULL`.
- **Choose the right setter and SQL type**, especially for currency, date/time, and nullable types.
- **When changing SQL dynamically**, update the binding order accordingly; use an index counter when appropriate.
- **When reusing or batching**, always rebind all parameters for each dataset.
- **Use `?` only for values**; all table names, column names, and dynamic SQL structures must come from an allowlist.
- **Execute and handle `SQLException`**, check updated row counts, and close resources properly according to their lifecycle.

**Takeaway:** in JDBC, **the 1st `?` marker corresponds to index 1, the 2nd `?` marker to index 2, and so on**. The order of appearance of markers in the SQL statement dictates where you must bind values using `PreparedStatement.setXxx(index, value)`. Getting the count, position, and type of each parameter right is fundamental to running parameterized queries correctly and safely.
