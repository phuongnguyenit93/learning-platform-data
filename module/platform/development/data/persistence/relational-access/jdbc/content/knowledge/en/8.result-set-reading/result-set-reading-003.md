# Reading Columns by Index and by Label

When a Java application executes a `SELECT` statement using **JDBC (Java Database Connectivity)**, the JDBC driver returns the results as a `java.sql.ResultSet`. Each row contains columns in the **order returned by the query**. To read values, developers typically use one of two method forms:

- **By index:** `resultSet.getLong(1)`, `resultSet.getString(2)`, `resultSet.getBigDecimal(3)`.
- **By label:** `resultSet.getLong("order_id")`, `resultSet.getString("customer_name")`, `resultSet.getBigDecimal("total_amount")`.

Both approaches call `getXxx(...)` methods on the same `ResultSet`. The difference lies in **how the target column is identified**, not in executing two separate queries. Choosing the right approach makes code clearer, reduces bugs when editing `SELECT` statements, and maps SQL data accurately to Java objects.

## 1. The Cursor Must Move Before Reading Columns

Right after `executeQuery()`, the `ResultSet` cursor is normally positioned **before the first row**. You must call `next()` to move to a valid row; `next()` returns `true` when a new row is available and `false` when no rows remain.

```java
String sql = "SELECT id, full_name FROM customers ORDER BY id";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql);
     ResultSet rows = statement.executeQuery()) {

    while (rows.next()) {
        long id = rows.getLong(1);
        String name = rows.getString(2);
        System.out.println(id + ": " + name);
    }
}
```

The snippet assumes `dataSource` is configured and the `customers` table exists. If there are no rows, the loop body does not execute at all. Do not call `getString(...)` before the first `next()` or after `next()` returns `false`; attempting to read columns while the cursor is at an invalid position can throw `SQLException`.

Cursor position diagram:

```text
ResultSet created        next() = true         next() = true        next() = false
   before row 1      -->     row 1        -->      row 2      -->   after last row
   not readable              readable              readable         not readable
```

When a query may return a single row, use `if (rows.next())`. When you need to read all rows, use `while (rows.next())`. Choosing **index or label** only matters once the cursor is positioned on a readable row.

## 2. Reading by Index: `getXxx(int columnIndex)`

In JDBC, **column indices start at 1**, not at 0 like most Java arrays:

```sql
SELECT id, full_name, loyalty_points
FROM customers;
```

| Column in result | JDBC index | Example read method |
|---|---:|---|
| `id` | 1 | `rows.getLong(1)` |
| `full_name` | 2 | `rows.getString(2)` |
| `loyalty_points` | 3 | `rows.getInt(3)` |

```java
if (rows.next()) {
    long id = rows.getLong(1);
    String fullName = rows.getString(2);
    int points = rows.getInt(3);
}
```

**The index corresponds to the position in the column list returned by `SELECT`**, not the column order declared in the table. For example:

```sql
SELECT full_name, id, loyalty_points
FROM customers;
```

In the updated query, `getString(1)` reads `full_name`, while `getLong(2)` reads `id`. If you still use `getLong(1)`, the driver may report a type conversion error or attempt to parse the string into a number according to its own rules; the result no longer matches the original intent.

### Expressions and Computed Columns Also Occupy Positions

```sql
SELECT id, quantity * unit_price AS line_total, unit_price
FROM order_items;
```

Here, `getBigDecimal(2)` reads the **expression result** `quantity * unit_price`. The second column of the underlying table is unrelated to that position. Likewise, `COUNT(*)`, `CASE ... END`, or SQL functions also occupy a position when present in the `SELECT` list.

### When Is Reading by Index Appropriate?

Reading by index is convenient for very short queries, fixed result structures, or utility functions that process columns positionally. For a query returning a single column, such as `SELECT COUNT(*) ...`, `getLong(1)` is often clear and simple:

```java
try (PreparedStatement statement =
         connection.prepareStatement("SELECT COUNT(*) FROM customers");
     ResultSet rows = statement.executeQuery()) {
    if (rows.next()) {
        long total = rows.getLong(1);
        System.out.println(total);
    }
}
```

The main drawback is **dependency on column order**. If you add, remove, or reorder columns in SQL without updating the mapping code, the application may read the wrong data. An index of `0` or greater than the result's column count is invalid and may throw `SQLException`.

## 3. Reading by Label: `getXxx(String columnLabel)`

The `String` parameter in JDBC column getters is the **column label of the result set** (`columnLabel`). A label can be the column name returned by the query or an alias set with `AS`.

```sql
SELECT id AS customer_id, full_name AS customer_name, loyalty_points
FROM customers;
```

The corresponding calls are:

```java
long id = rows.getLong("customer_id");
String name = rows.getString("customer_name");
int points = rows.getInt("loyalty_points");
```

Using labels lets readers immediately see the meaning of each value without counting positions. When that same query changes column order:

```sql
SELECT loyalty_points, full_name AS customer_name, id AS customer_id
FROM customers;
```

the calls `getLong("customer_id")`, `getString("customer_name")`, and `getInt("loyalty_points")` **still point to the right labels**. However, **renaming an alias** or removing a column from `SELECT` directly affects label-based reading code.

### Columns Aliased with `AS` Must Be Read by the Result Label

```sql
SELECT total_amount AS invoice_total
FROM invoices;
```

```java
BigDecimal total = rows.getBigDecimal("invoice_total"); // Clear, correct label.
```

Do not rely on `getBigDecimal("total_amount")` in this case: the JDBC API contract looks up the **column label**, and the column's label has been set to `invoice_total`. Some drivers may have extended lookup behavior using the original column name, but applications should write against the label declared by the query for portability across DBMSs.

Without `AS`, the label is usually the column name itself. For expressions like `COUNT(*)`, `SUM(...)`, or string concatenation, assign an explicit alias instead of relying on DBMS-generated expression names:

```sql
SELECT COUNT(*) AS customer_count
FROM customers;
```

```java
long totalCustomers = rows.getLong("customer_count");
```

### Labels Are Not `table.column` Paths

In a multi-table query, `o.id` in SQL specifies the `id` column belonging to table/alias `o`. However, the string passed to `getLong(String)` must generally be the **result label**, not the column name qualified with a table alias. To avoid confusion, proactively specify:

```sql
SELECT o.id AS order_id, c.id AS customer_id
FROM orders o
JOIN customers c ON c.id = o.customer_id;
```

```java
long orderId = rows.getLong("order_id");
long customerId = rows.getLong("customer_id");
```

Do not assume `getLong("o.id")` or `getLong("c.id")` works the same way as SQL column-qualification syntax.

## 4. A Complete Example: Same Result, Two Mapping Approaches

Suppose the `orders` table contains `id`, `customer_id`, `total_amount`, `status`, and the `customers` table contains `id`, `full_name`. The application needs to read paid orders along with customer names.

```sql
SELECT
    o.id           AS order_id,
    c.full_name    AS customer_name,
    o.total_amount AS total_amount
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = ?
ORDER BY o.id;
```

With this column list, the two groups of calls are equivalent with respect to the **selected columns**:

| Result position | Label | By index | By label |
|---:|---|---|---|
| 1 | `order_id` | `rows.getLong(1)` | `rows.getLong("order_id")` |
| 2 | `customer_name` | `rows.getString(2)` | `rows.getString("customer_name")` |
| 3 | `total_amount` | `rows.getBigDecimal(3)` | `rows.getBigDecimal("total_amount")` |

The Java 17+ example below uses a record to hold the data and reads **by label**:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class OrderReader {
    public record OrderView(long orderId, String customerName,
                            BigDecimal totalAmount) {}

    private final DataSource dataSource;

    public OrderReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<OrderView> findPaidOrders() throws SQLException {
        String sql = """
                SELECT o.id AS order_id,
                       c.full_name AS customer_name,
                       o.total_amount AS total_amount
                FROM orders o
                JOIN customers c ON c.id = o.customer_id
                WHERE o.status = ?
                ORDER BY o.id
                """;

        List<OrderView> orders = new ArrayList<>();
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, "PAID");

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    long orderId = rows.getLong("order_id");
                    String customerName = rows.getString("customer_name");
                    BigDecimal total = rows.getBigDecimal("total_amount");
                    orders.add(new OrderView(orderId, customerName, total));
                }
            }
        }
        return orders;
    }
}
```

In the same method, the three reads can be replaced with:

```java
long orderId = rows.getLong(1);
String customerName = rows.getString(2);
BigDecimal total = rows.getBigDecimal(3);
```

and still produce the same result **as long as the `SELECT` order does not change**. This example illustrates the difference in column identification; choosing `BigDecimal` for money and `long` for ID still needs to match the SQL type, value range, and nullability of the column.

## 5. Duplicate Labels in `JOIN`s: A Subtle Source of Bugs

When joining tables, multiple tables often have `id`, `name`, or `created_at` columns. Consider the query:

```sql
SELECT o.id, c.id, o.created_at, c.created_at
FROM orders o
JOIN customers c ON c.id = o.customer_id;
```

If the driver returns the short label `id` for both of the first two columns, calling `rows.getLong("id")` is **ambiguous in business intent**. According to the JDBC contract, if multiple columns share a matching label, label-based lookup selects **the first matching column**; the application may silently read the order ID when it wanted the customer ID.

The solution is to assign **unique, meaningful labels**:

```sql
SELECT
    o.id         AS order_id,
    c.id         AS customer_id,
    o.created_at AS order_created_at,
    c.created_at AS customer_created_at
FROM orders o
JOIN customers c ON c.id = o.customer_id;
```

```java
long orderId = rows.getLong("order_id");
long customerId = rows.getLong("customer_id");
```

**Do not use `SELECT *` in mapping code that requires a stable column contract** if you can list the needed columns. Adding a column or changing the table order in a `JOIN` can shift indices, create duplicate labels, or cause the application to load unnecessary large columns.

Setting clear aliases is also helpful when **using lightweight ORMs, row mappers, libraries that convert `ResultSet` to JSON**, or any logic that constructs field names from column labels.

## 6. Inspecting Indices, Labels, and Column Names with `ResultSetMetaData`

There is no need to guess the structure of a `ResultSet`. JDBC provides `ResultSetMetaData` to inspect the column count and details of each column:

```java
try (PreparedStatement statement = connection.prepareStatement(
         "SELECT id AS customer_id, full_name AS customer_name FROM customers");
     ResultSet rows = statement.executeQuery()) {

    ResultSetMetaData meta = rows.getMetaData();

    for (int i = 1; i <= meta.getColumnCount(); i++) {
        System.out.printf(
            "index=%d, label=%s, name=%s, type=%d%n",
            i,
            meta.getColumnLabel(i),
            meta.getColumnName(i),
            meta.getColumnType(i)
        );
    }
}
```

This snippet requires `import java.sql.ResultSetMetaData;`. Depending on the DBMS/driver, output may look similar to:

```text
index=1, label=customer_id, name=id, type=-5
index=2, label=customer_name, name=full_name, type=12
```

In this illustrative example, `-5` is `java.sql.Types.BIGINT` and `12` is `java.sql.Types.VARCHAR`; the type codes reported by an actual driver may vary depending on schema and driver.

| API | Meaning |
|---|---|
| `getColumnCount()` | Total number of columns in the result set |
| `getColumnLabel(i)` | Label used for display and lookup via `getXxx(String)`; typically the `AS` alias if present |
| `getColumnName(i)` | Column name as reported by the driver; may differ from the label, especially with aliases or expressions |
| `getColumnType(i)` | JDBC type code from `java.sql.Types` |
| `getColumnTypeName(i)` | SQL type name reported by the driver |

For queries containing computed expressions or aggregate functions, `getColumnName(i)` may be DBMS-dependent. **Use `getColumnLabel(i)` to check the label expected by the column-reading API**, and do not write portable logic that relies on the driver always reporting the original column name of an expression.

### `findColumn(String)`: Converting a Label to an Index

`ResultSet#findColumn("customer_name")` looks up a column position by label and returns its **1-based index**:

```java
int nameIndex = rows.findColumn("customer_name");
String name = rows.getString(nameIndex);
```

This method is useful for mappers or dynamic result structures. However, you do not need to call `findColumn()` before every `getString("customer_name")`: many drivers already implement label lookup caching, and choosing which optimization to use should be based on measurements with the actual driver.

## 7. Reading by Label Does Not Replace Choosing the Java Type

The index/label parameter specifies **which column** is read; the `getXxx` part specifies **how the SQL value is converted to Java**:

| Value to read | By index example | By label example | Notes |
|---|---|---|---|
| Large integer | `getLong(1)` | `getLong("order_id")` | Primitive `long` cannot store Java `null` |
| String | `getString(2)` | `getString("customer_name")` | SQL `NULL` normally becomes Java `null` |
| Exact monetary amount | `getBigDecimal(3)` | `getBigDecimal("total_amount")` | Keep `BigDecimal` in monetary calculations |
| SQL date | `getDate(4)` | `getDate("issued_on")` | `java.sql.Date`; can be converted to `LocalDate` |
| Value with target type | `getObject(4, LocalDate.class)` | `getObject("issued_on", LocalDate.class)` | Requires driver support for the target type mapping |

For example, if `total_amount` uses `DECIMAL(15,2)`, calling `getDouble("total_amount")` can introduce binary floating-point representation errors even though the column is identified correctly. Use `getBigDecimal("total_amount")` when decimal precision must be preserved.

When the DBMS or driver does not support the requested conversion, `getXxx(...)` may throw `SQLException`. Do not switch to an inappropriate Java type just to avoid updating column names or `SELECT` order.

## 8. Be Careful with SQL `NULL` and Primitive Getters

An `INTEGER` column `loyalty_points` may accept `NULL`. When using:

```java
int points = rows.getInt("loyalty_points");
```

JDBC returns `0` when the SQL value is `NULL`. Thus, looking at `points` alone cannot distinguish **no points yet** from **zero points**. You must call `wasNull()` **immediately after the getter being checked**:

```java
int rawPoints = rows.getInt("loyalty_points");
Integer points = rows.wasNull() ? null : rawPoints;
```

This rule also applies when reading by index:

```java
int rawPoints = rows.getInt(3);
Integer points = rows.wasNull() ? null : rawPoints;
```

`wasNull()` tells whether **the value of the column just read** was SQL `NULL`. If you call `rows.getString("customer_name")` and then call `wasNull()`, the check pertains to the `customer_name` read, no longer `loyalty_points`.

When the driver supports the target type, you can consider:

```java
Integer points = rows.getObject("loyalty_points", Integer.class);
```

For `String`, `BigDecimal`, and many other reference types, standard getters return Java `null` when the SQL value is `NULL`. Choosing index or label **does not change these NULL rules**.

## 9. Choosing Index or Label in Repository Design

| Criterion | Reading by index | Reading by label |
|---|---|---|
| Readability | Must cross-reference against the `SELECT` list | Column purpose is usually clear directly in code |
| Reordering columns | Must update index mappings | Usually unaffected if labels remain unchanged |
| Renaming alias / returned column name | Usually unaffected if position and type stay the same | Must update the corresponding label string |
| Single-column `COUNT(*)` query | `getLong(1)` is concise and clear | Needs an alias, e.g., `COUNT(*) AS total` |
| Multi-table `JOIN` query | Must track every position accurately | Should use unique aliases to avoid duplicate labels |
| Mapper handling dynamic schemas | Can iterate over metadata positions | Can look up by label or use `findColumn` |
| Performance | May reduce label-lookup overhead in some drivers | Drivers may cache mappings; differences require measurement |

**Practical recommendation:** for repositories writing explicit SQL and mapping many business fields, it is usually best to **use labels combined with explicit, unique aliases**. For simple queries, fixed projections, or positional data-processing algorithms, **using indices** is a reasonable choice.

Do not assume that reading by index is **always** significantly faster. Network, DBMS, query execution, reading large data, and object mapping costs are often larger than label-lookup cost. If performance is truly a bottleneck, measure on the specific JDBC driver and workload.

### Storing Label Names in Constants When Shared Across Places

```java
private static final String COL_ORDER_ID = "order_id";
private static final String COL_TOTAL = "total_amount";

long id = rows.getLong(COL_ORDER_ID);
BigDecimal total = rows.getBigDecimal(COL_TOTAL);
```

Constants can reduce label typos and centralize mapping updates. However, an alias remains **a contract between the SQL query and the result-reading code**; Java constants cannot automatically verify alignment when SQL changes.

## 10. Common Errors and How to Resolve Them

| Symptom | Possible cause | Resolution |
|---|---|---|
| `getString(0)` throws `SQLException` | Mistaking JDBC column indices as 0-based | Start from 1; check `getColumnCount()` |
| `getLong(2)` reads the wrong ID | Column order in `SELECT` changed | Fix index mapping or use alias/label |
| `getString("display_name")` reports column not found | SQL does not return label `display_name` | Add `AS display_name` and check `getColumnLabel()` |
| `getLong("id")` returns wrong table's ID in a `JOIN` | Multiple columns share label `id` | Assign unique labels `order_id` and `customer_id` |
| `getLong("o.id")` cannot find column | Confusing SQL `table.column` reference with result label | Read by `AS order_id` or the corresponding index |
| Numeric getter returns `0` even though data is missing | SQL `NULL` is converted to primitive default value | Call `wasNull()` immediately after the getter |
| Reading `ResultSet` after closing `PreparedStatement` | `ResultSet` depends on live statement/connection | Consume results inside `try-with-resources` |
| Indices unchanged but mapped results wrong after `SELECT *` | Projection changed due to schema or JOIN | List required columns explicitly and use stable labels |
| `getObject("date_col", LocalDate.class)` rejected | Driver unsupported or column incompatible with target type | Check column type, driver, version, and appropriate mapping |

When unsure what columns an SQL statement actually returns, temporarily print **`getColumnCount()` and each `getColumnLabel(i)`** in development; do not guess the result set structure from table names or old code.

## 11. Applied Scenarios

**Scenario 1 — Projection change:** Originally the SQL is `SELECT id, name, price FROM products`, and the mapper reads `getLong(1)`, `getString(2)`, `getBigDecimal(3)`. Later the SQL changes to `SELECT name, id, price`. What needs to be updated? → The indices of `id` and `name` must be swapped. If the mapper reads by labels `id` and `name`, changing the order has no effect as long as the labels stay the same.

**Scenario 2 — Both tables have `id`:** `SELECT o.id, c.id FROM orders o JOIN customers c ...`. Is `getLong("id")` guaranteed to read the customer ID? → No. By the duplicate-label lookup rule, it selects the first matching column. Use `AS order_id`, `AS customer_id` and read the exact label.

**Scenario 3 — Aggregate function:** `SELECT COUNT(*) FROM orders`. What is the cleanest way to read the result? → `getLong(1)` is concise since there is only one column. If you prefer reading by label, add `AS order_count` and call `getLong("order_count")`.

**Scenario 4 — SQL NULL:** `getInt("discount_percent")` returns `0`. Can you be sure the database value is 0? → No. Call `wasNull()` immediately after `getInt(...)` or use `getObject(..., Integer.class)` if supported by the driver.

**Scenario 5 — Metadata:** Query `SELECT total * quantity AS line_total FROM order_items`. Which API tells you the string to pass to `getBigDecimal(String)`? → `ResultSetMetaData#getColumnLabel(i)` gives the label `line_total`; `getColumnName(i)` is not guaranteed to provide a clear original column name for an expression.

**Scenario 6 — Mapping optimization:** A loop reading 100,000 rows calls `getString("customer_name")` many times. Must every call be switched to `getString(2)`? → No. Identify the bottleneck first and measure on the actual driver; label-based code preserves business clarity, and many drivers optimize label lookup.

## Key Takeaways

In JDBC, **reading by index `getXxx(int)` identifies a column by its 1-based position in the result set**, while **reading by label `getXxx(String)` identifies a column by the label returned by SQL, typically an `AS` alias**. Both require the `ResultSet` cursor to be positioned on a valid row, an appropriate getter type, and proper handling of SQL `NULL`. For queries with many columns or `JOIN`s, assign unique, meaningful aliases and inspect `ResultSetMetaData` when needed; for simple queries, indices may be concise enough. Most importantly, maintain **a consistent contract between the SQL column list and the Java result-mapping code**.
