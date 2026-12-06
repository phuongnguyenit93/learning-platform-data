# Distinguishing Base Column Names, Aliases, and Result Column Positions in JDBC

When querying relational data with **JDBC**, the result of a `SELECT` statement does not necessarily keep the table's column names and column order. A column can be given an **alias** with `AS`, the same base column can appear multiple times, or a result column can come from an expression with no single corresponding base column. Therefore, applications must distinguish three pieces of information:

1. **Base column name** (*column name*): the column name that the driver can determine from the query expression, typically accessed with `ResultSetMetaData.getColumnName(int)`.
2. **Result column label/alias** (*column label*): the presentation name chosen by the SQL query for the column, typically retrieved with `ResultSetMetaData.getColumnLabel(int)`.
3. **Column position in `ResultSet`** (*column index*): the column's order in the `SELECT` output list, starting at **1**, not its position in the table and not Java's 0-based array index.

This lesson belongs to the **Metadata** chapter of the **JDBC** module. We use `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, and `ResultSetMetaData` to read these properties, then apply them when mapping SQL results to Java objects, building dynamic reports, and handling `JOIN` results.

> **Important rule:** When retrieving a value by name, such as `rs.getString("customer_name")`, that string is interpreted as the **result column label**. For a column with `AS`, use the advertised alias itself; do not assume the table's physical name remains supported by the driver as a lookup key.

## 1. A SELECT Statement Creates a New "Result Table"

Suppose the database has a table:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    loyalty_points INTEGER
);
```

Physical columns of the table are declared in order:

| Position in Table Definition | Physical Column Name | SQL Type |
|---:|---|---|
| 1 | `id` | `BIGINT` |
| 2 | `full_name` | `VARCHAR(120)` |
| 3 | `loyalty_points` | `INTEGER` |

Now the application runs the query:

```sql
SELECT
    c.full_name AS customer_name,
    c.id AS customer_id,
    c.loyalty_points AS points,
    c.loyalty_points + 10 AS projected_points
FROM customer AS c
WHERE c.id = ?;
```

This `SELECT` returns **four columns** in the order specified by the application, even though the table has only three physical columns:

| Position in ResultSet | SELECT Expression | Result Column Label (`getColumnLabel`) | Base Column if Determinable |
|---:|---|---|---|
| 1 | `c.full_name` | `customer_name` | `full_name` |
| 2 | `c.id` | `customer_id` | `id` |
| 3 | `c.loyalty_points` | `points` | `loyalty_points` |
| 4 | `c.loyalty_points + 10` | `projected_points` | No single physical column |

In the table above, the last column is a **computed expression**. JDBC still lets you access it at position `4` or by label `projected_points`, but no single physical column name corresponds to it. For expressions, views, subqueries, or complex transformations, `getColumnName()` may be empty, a synthetic name, or carry driver-specific semantics.

**What can be predicted from SQL:** the label list `customer_name`, `customer_id`, `points`, `projected_points` and order 1–4. **What should never be assumed unconditionally:** that drivers across all DBMSs return the exact same base name for `getColumnName()` when a column is aliased or comes from an expression.

### Mapping Diagram

```mermaid
flowchart TD
    A["Table customer: id, full_name, loyalty_points"] --> B["SELECT / expression / AS"]
    B --> C["ResultSet: 4 columns in SELECT order"]
    C --> D["index 1, label customer_name"]
    C --> E["index 2, label customer_id"]
    C --> F["index 3, label points"]
    C --> G["index 4, label projected_points"]
    C --> H["ResultSetMetaData"]
    H --> I["getColumnLabel(i): result label"]
    H --> J["getColumnName(i): driver-reported name"]
    H --> K["getColumnCount(): 4"]
```

## 2. Three Core ResultSetMetaData APIs

After running `PreparedStatement.executeQuery()`, call:

```java
ResultSetMetaData metadata = rs.getMetaData();
```

Methods directly related to this topic:

| API | Returns | When to Use? |
|---|---|---|
| `getColumnCount()` | Number of columns **in the query result**. | Iterating all columns of a dynamic `ResultSet`. |
| `getColumnLabel(int column)` | Suggested label of the column; typically the `AS` alias if present, otherwise the result column name. | Displaying headers, building result structures by label, verifying alias contracts. |
| `getColumnName(int column)` | Column name per information the driver can provide. | When referencing the base name of a simple column; must verify driver behavior. |
| `getColumnType(int column)` | SQL type code in `java.sql.Types`. | Choosing how to read/format data. |
| `getColumnTypeName(int column)` | SQL type name provided by DBMS/driver. | Diagnostics or displaying technical metadata. |
| `getTableName(int column)` | Table name if determinable; may be an empty string. | Referencing column origin; does not replace schema inspection. |

The methods taking `column` above all use **1-based indexes from 1 to `getColumnCount()`**. Calling `getColumnLabel(0)` or `getColumnName(count + 1)` is out of bounds and normally throws `SQLException`.

Notably: `ResultSetMetaData` describes **the columns returned by the executing SQL statement**, not every column of the tables involved in the query.

### Is the Base Name Always Determinable?

No. The JDBC specification describes `getColumnName(int)` as the designated column's name, but deriving physical origin depends on what the DBMS and driver supply. Some drivers return the alias in both `getColumnName` and `getColumnLabel`; others distinguish the original name from the alias for simple columns. For `COUNT(*)`, `CASE`, aggregate functions, computed expressions, or view results, there may be no corresponding physical column name.

Therefore, **do not rely on `getColumnName()` as a mandatory basis for driver-independent DTO mapping**. When the application controls the SQL, define stable aliases and use `getColumnLabel()` or label-based getters.

## 3. Complete JDBC Example: Reading Label, Name, and Index

The example below uses the SQL from section 1. `DataSource` is supplied from application configuration; the result holds at most one customer because `id` is the primary key. The `customer` table and at least one valid row are needed to see printed row data.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ColumnMetadataDemo {
    private ColumnMetadataDemo() {
    }

    public static void inspectCustomer(DataSource dataSource, long id)
            throws SQLException {

        String sql =
                "SELECT "
                + "c.full_name AS customer_name, "
                + "c.id AS customer_id, "
                + "c.loyalty_points AS points, "
                + "c.loyalty_points + 10 AS projected_points "
                + "FROM customer AS c "
                + "WHERE c.id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setLong(1, id); // Bind condition via SQL parameter.

            try (ResultSet rs = ps.executeQuery()) {
                ResultSetMetaData md = rs.getMetaData();
                int columnCount = md.getColumnCount();

                System.out.println("Result column count: " + columnCount);

                for (int column = 1; column <= columnCount; column++) {
                    String label = md.getColumnLabel(column);
                    String name = md.getColumnName(column);
                    int jdbcType = md.getColumnType(column);
                    String typeName = md.getColumnTypeName(column);

                    System.out.printf(
                            "%d: label=%s, name=%s, JDBC type=%d (%s)%n",
                            column, label, name, jdbcType, typeName
                    );
                }

                if (rs.next()) {
                    // Read via AS labels defined in SELECT:
                    String customerName = rs.getString("customer_name");
                    long customerId = rs.getLong("customer_id");

                    int pointsValue = rs.getInt("points");
                    Integer points =
                            rs.wasNull() ? null : pointsValue;

                    int projectedValue = rs.getInt("projected_points");
                    Integer projectedPoints =
                            rs.wasNull() ? null : projectedValue;

                    System.out.println("Customer: " + customerId);
                    System.out.println("Name: " + customerName);
                    System.out.println("Points: " + points);
                    System.out.println("Projected points: " + projectedPoints);
                }
            }
        }
    }
}
```

With row data `(id=17, full_name='An', loyalty_points=50)`, the four **labels** specified by SQL will be `customer_name`, `customer_id`, `points`, and `projected_points` in order. For `name`, the program prints **the driver's actual value**; never write brittle tests asserting that column 4 must have a specific base name. As for the data, projected points equals `60`.

In the example, `loyalty_points` allows SQL `NULL`. When `loyalty_points IS NULL`, `NULL + 10` normally remains `NULL`; both `getInt(...)` calls return `0` for null values per JDBC, and `rs.wasNull()` distinguishes `NULL` from zero points. Always call `wasNull()` **immediately after the getter** being checked, before calling another getter.

### Why Call Metadata Before `rs.next()`?

Result structural metadata can be retrieved from `ResultSet.getMetaData()` **without moving to the first row**. Thus, the application can still inspect column count, aliases, and SQL types when the query returns **0 rows**.

By contrast, value-reading methods `rs.getString(...)` or `rs.getInt(...)` require the cursor to point to a valid row, normally after `rs.next()` returns `true`.

## 4. Reading by Position vs. Reading by Label

JDBC supports two ways to access values from a `ResultSet`:

```java
// By position in SELECT, starting at 1:
String nameByIndex = rs.getString(1);
long idByIndex = rs.getLong(2);

// By result label defined with AS:
String nameByLabel = rs.getString("customer_name");
long idByLabel = rs.getLong("customer_id");
```

These lines assume `ResultSet` is positioned on a current row, for the SQL query in section 3. For that query, both pairs correspond to the same values.

| Criterion | By Index `rs.getXxx(int)` | By Label `rs.getXxx(String)` |
|---|---|---|
| Basis of lookup | Column position in the **`SELECT` list**. | Label/alias of the result column. |
| Starting index | `1`. | No index; pass a string. |
| Reordering `SELECT` | Easy to misread columns if indexes stay unchanged. | Usually unaffected as long as aliases remain unchanged. |
| Changing `AS` alias | Index still hits the same position if order did not change. | Code or label contract must be updated. |
| Dynamic query with unknown aliases | Useful: iterate from `1` to `getColumnCount()`. | Can be combined with metadata to read labels. |
| Business readability | `rs.getString(3)` is hard to read without checking SQL. | `rs.getString("customer_name")` expresses intent clearly. |

**Column position in `ResultSet` is NOT the column's physical position in the table.** Reordering expressions in `SELECT` changes the result column order accordingly. Never use `DatabaseMetaData` or schema inspection commands to deduce read indexes for a specific query.

### Example: Reordering SELECT

Two queries returning equivalent data in different positions:

```sql
-- A: full_name at index 1, id at index 2
SELECT full_name AS customer_name, id AS customer_id
FROM customer;

-- B: id at index 1, full_name at index 2
SELECT id AS customer_id, full_name AS customer_name
FROM customer;
```

In query B, `rs.getString(1)` reads data from `customer_id` (and may also depend on driver type conversion), not the customer name. Meanwhile, `rs.getString("customer_name")` remains accurate according to the advertised label.

Indexes are suitable when code intentionally processes columns sequentially and is maintained alongside the SQL string. Labels are suited for mapping specific fields, especially when multiple developers may edit the order of `SELECT` expressions.

## 5. Accessing by Name: JDBC Uses Column Label

Many `ResultSet` methods offer both overloads:

```java
rs.getString(1);                  // columnIndex
rs.getString("customer_name");    // columnLabel
rs.getObject(4);                  // columnIndex
rs.getObject("projected_points"); // columnLabel
```

The `String` parameter name in the API is **`columnLabel`**. If SQL has:

```sql
SELECT full_name AS customer_name
FROM customer;
```

then the defined label is `customer_name`. The code:

```java
rs.getString("customer_name"); // Relies on the SELECT contract.
```

is the clear way to read the data. Avoid relying on:

```java
rs.getString("full_name");     // Do not assume always valid after AS.
```

Some drivers might still accept the original name in certain cases; other drivers throw `SQLException` because that label is not found. Relying on behavior outside the `AS` label contract makes code non-portable.

### `ResultSet.findColumn(String)`

If you need to map a label to a column position:

```java
int position = rs.findColumn("customer_name"); // For sample SELECT: 1.
String value = rs.getString(position);
```

`findColumn` returns the **1-based position** of the column bearing the supplied label, or throws `SQLException` if not found. It does not return the physical column order in the table.

When queries use clear, unique aliases, `findColumn` is useful to verify structure before processing. With duplicate labels, label-based access becomes ambiguous; assign distinct aliases rather than trying to exploit duplicate-label selection rules.

### Are Column Names Case-Sensitive?

JDBC specifies that names/labels used in many name-based column accessors follow case-insensitive lookup semantics. However, DBMSs have rules for folding unquoted identifiers (`unquoted identifiers`) and preserving case for quoted identifiers (`quoted identifiers`), so labels reported by drivers and display formatting can vary. For maintainability, choose consistent aliases like `customer_id`, `customer_name` and use those exact strings in Java, rather than mixing casing or relying on names differing only by case.

## 6. JOINs and Two Columns Sharing the Same Label

The most common pitfall is a `JOIN` between two tables that both have an `id` column.

Suppose there is another table:

```sql
CREATE TABLE sales_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL
);
```

If you query:

```sql
SELECT c.id, o.id, c.full_name
FROM customer AS c
JOIN sales_order AS o ON o.customer_id = c.id
WHERE o.id = ?;
```

the first two columns can both carry the **label `id`**. Calling `rs.getLong("id")` is semantically ambiguous; by JDBC convention, when multiple columns share the same name/label, the first matching column is used, so the code could silently read `customer.id` instead of `sales_order.id`.

**Solution: assign explicit, non-duplicate aliases:**

```sql
SELECT
    c.id AS customer_id,
    o.id AS order_id,
    c.full_name AS customer_name,
    o.total_amount AS order_total
FROM customer AS c
JOIN sales_order AS o ON o.customer_id = c.id
WHERE o.id = ?;
```

Then:

```java
long customerId = rs.getLong("customer_id");
long orderId = rs.getLong("order_id");
String customerName = rs.getString("customer_name");
java.math.BigDecimal total = rs.getBigDecimal("order_total");
```

Do not rely on `SELECT c.*, o.*` when mapping by label, because tables often share column names. Adding new columns to a table also alters the count and order of columns in `ResultSet`, making index-based code brittle.

### Detecting Duplicate Labels via Metadata

For dynamic queries used in report exports or mapping to `Map<String, Object>`, validate labels before reading rows:

```java
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;

// rs is a ResultSet obtained from a SELECT query.
ResultSetMetaData md = rs.getMetaData();
Set<String> normalizedLabels = new HashSet<>();

for (int column = 1; column <= md.getColumnCount(); column++) {
    String label = md.getColumnLabel(column);
    if (label == null || label.isEmpty()) {
        throw new SQLException("Column " + column + " lacks a valid label");
    }

    String normalized = label.toLowerCase(Locale.ROOT);
    if (!normalizedLabels.add(normalized)) {
        throw new SQLException("Duplicate column label: " + label);
    }
}
```

This is a **fail-fast rejection** policy for duplicate labels, suited to mappers where every label must be a unique key. It is not a mandatory JDBC rule: a `ResultSet` itself can validly contain multiple columns with the same label. If you must keep duplicate-labeled columns for display, store a **position-indexed list** or structures containing `index + label`, rather than forcing them into a `Map` where duplicate keys overwrite values.

## 7. Computed Columns, Aggregate Functions, and Literals

Not every column appearing in a result is a table column. For example:

```sql
SELECT
    COUNT(*) AS total_orders,
    SUM(total_amount) AS total_value
FROM sales_order
WHERE customer_id = ?;
```

`total_orders` and `total_value` are **labels of two aggregate expressions**, not physical column names. `getColumnLabel(1)` and `getColumnLabel(2)` reflect the explicit aliases; `getColumnName(...)` can return different values depending on the driver.

Similarly:

```sql
SELECT
    42 AS answer,
    CASE WHEN loyalty_points >= 100 THEN 'VIP' ELSE 'STANDARD' END
        AS customer_tier
FROM customer;
```

There are no physical columns named `answer` or `customer_tier`. Yet they have positions and labels in `ResultSet` just like any other column.

**Therefore, never design dynamic mapping logic assuming `getColumnName(i)` is always a field name in a table.** For reports, aggregate queries, or derived data, using `getColumnLabel(i)` as the heading is far more natural.

If the SQL author **omits aliases** on expressions, default labels are generated by the DBMS/driver under proprietary rules, which can be unreadable or change across versions. Always write `AS total_orders`, `AS customer_tier` to provide a stable contract.

## 8. Result Metadata Differs from Schema Metadata

JDBC has two API groups that are commonly confused:

- **`ResultSetMetaData`**: describes the **result columns** of a specific SQL query.
- **`DatabaseMetaData`**: describes driver/DBMS capabilities and **database structure** such as tables, columns, keys, and schemas.

For example, to inspect the actual columns of table `customer` per DBMS metadata, use `DatabaseMetaData.getColumns(...)`:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TableColumnInspector {
    private TableColumnInspector() {
    }

    public static void printCustomerColumns(DataSource dataSource)
            throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData db = connection.getMetaData();

            try (ResultSet columns = db.getColumns(
                    null, // catalog: no filter
                    null, // schemaPattern: no filter
                    "customer", // tableNamePattern
                    null // columnNamePattern: all columns
            )) {
                while (columns.next()) {
                    String tableName = columns.getString("TABLE_NAME");
                    String physicalName =
                            columns.getString("COLUMN_NAME");
                    int tableOrdinal =
                            columns.getInt("ORDINAL_POSITION");

                    System.out.printf(
                            "%s.%s at schema position %d%n",
                            tableName, physicalName, tableOrdinal
                    );
                }
            }
        }
    }
}
```

Labels `TABLE_NAME`, `COLUMN_NAME`, and `ORDINAL_POSITION` here belong to the **ResultSet returned by `DatabaseMetaData.getColumns`**, per the JDBC metadata contract. Here `ORDINAL_POSITION` indicates the column order in the **table definition**, not the column index in an ordinary `SELECT`.

Note that `getColumns` uses **name patterns** and is subject to DBMS catalog/schema/case rules. If the table name is stored as `CUSTOMER` rather than `customer`, you may need to adjust `tableNamePattern`, catalog, and schema. `DatabaseMetaData` describes physical columns and schema characteristics, but cannot automatically map a computed `CASE` or `COUNT(*)` expression back to a source column.

| Goal | Appropriate API |
|---|---|
| How many columns does this SELECT return? | `rs.getMetaData().getColumnCount()` |
| What label does position 3 of SELECT carry? | `rs.getMetaData().getColumnLabel(3)` |
| Value of column aliased `customer_name` in the current row? | `rs.getString("customer_name")` |
| Which physical columns does table `customer` have? | `connection.getMetaData().getColumns(...)` |
| What position does column `full_name` hold in the table definition? | `ORDINAL_POSITION` from `DatabaseMetaData.getColumns(...)` |
| What label does expression `COUNT(*) AS total_orders` have? | `ResultSetMetaData.getColumnLabel(...)` |

## 9. How to Map Data to DTOs or API Responses

For SQL controlled by the application, treat aliases as the **output contract** between the SQL and Java layers.

```java
// Stable SQL:
String sql = "SELECT id AS customer_id, "
           + "full_name AS customer_name "
           + "FROM customer WHERE id = ?";

// Inside while (rs.next()):
long id = rs.getLong("customer_id");
String name = rs.getString("customer_name");
```

This keeps code maintainable when reordering `SELECT` items. At the same time, if the database is refactored from `full_name` to a concatenated expression `first_name` + `last_name`, the SQL layer can continue emitting alias `customer_name`, minimizing changes to the Java contract. Exact concatenation syntax depends on the DBMS; the idea here is **keeping output names stable**, not prescribing a specific SQL syntax.

### Dynamic Reporting Case

When users select fields for a report export and the application does not know the column list beforehand, iterate by position:

```java
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

// rs was obtained from a valid PreparedStatement.
ResultSetMetaData md = rs.getMetaData();
int columnCount = md.getColumnCount();

List<String> headers = new ArrayList<>();
for (int i = 1; i <= columnCount; i++) {
    headers.add(md.getColumnLabel(i));
}

while (rs.next()) {
    List<Object> values = new ArrayList<>();
    for (int i = 1; i <= columnCount; i++) {
        values.add(rs.getObject(i));
    }

    // headers and values follow the same SELECT order.
    System.out.println(headers);
    System.out.println(values);
}
```

This approach still preserves two columns with duplicate labels because **data is stored as positional lists**. If exporting to CSV, Excel, or JSON, the application must also define SQL type conversion, `NULL` handling, and name collision rules. For example, JSON objects require unique keys; in that case, reject or rename duplicate aliases before exporting.

Calling `ResultSetMetaData` **once per query structure** is generally enough; avoid repeatedly querying column info or searching labels inside large row loops unnecessarily.

### Handling SQL Contract Changes

Suppose a Java API uses `rs.getString("customer_name")`. If someone edits the SQL to:

```sql
SELECT full_name AS display_name FROM customer;
```

then Java code must also be updated. This is an **alias contract change**, even though the physical column name remains `full_name`. To reduce errors, teams should standardize label names and maintain integration tests against actual queries.

A simple verification can use `findColumn` to check expected labels after `executeQuery()`, even when the query returns 0 rows:

```java
ResultSetMetaData md = rs.getMetaData();
if (md.getColumnCount() != 2) {
    throw new SQLException("Query projection has changed");
}

rs.findColumn("customer_id");
rs.findColumn("customer_name");
// Throws SQLException if the driver cannot find the label.
```

However, if the query has duplicate-labeled columns, `findColumn` alone is insufficient to detect ambiguity. When uniqueness is required, use the metadata check shown in section 6.

## 10. Common Mistakes

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Thinking `getColumnName(i)` always equals the `AS` alias | Mapping code can become driver-dependent or fail on expressions. | Use `getColumnLabel(i)` when you need result labels. |
| Thinking `getColumnName(i)` is always the absolute physical name | Not guaranteed across views, expressions, joins, or different drivers. | Verify driver behavior; use `DatabaseMetaData` for schema info. |
| Using index 0 because Java arrays are 0-based | JDBC throws an invalid column index error. | Loop from `1` to `getColumnCount()`. |
| Using the table's `ORDINAL_POSITION` to read `ResultSet` | SELECT can reorder or add computed columns. | Rely on the actual projection order in SELECT. |
| Calling `getString("full_name")` when SQL says `AS customer_name` | Some drivers cannot find label `full_name`. | Read using `customer_name`. |
| `SELECT c.id, o.id` followed by `getLong("id")` | Duplicate label makes it unclear which ID is read. | Use `AS customer_id`, `AS order_id`. |
| Using `SELECT *` for stable DTOs | Schema changes alter columns/order and cause duplicate labels in JOINs. | List projections and aliases explicitly. |
| Thinking `getColumnCount()` is the table's column count | Count reflects only columns in the query result. | Use `DatabaseMetaData.getColumns` to inspect table schema. |
| Calling `getInt` on SQL `NULL` without checking `wasNull()` | Cannot distinguish `NULL` from 0. | Call `wasNull()` immediately after the getter. |
| Concatenating alias names from requests directly into SQL | Identifiers cannot be bound like values; risks SQL injection. | Choose aliases/expressions from an application allowlist. |

### Dynamic Aliases and SQL Safety

`PreparedStatement` protects **values** passed via `?`, such as `WHERE id = ?`. Placeholders cannot substitute for **column names**, **table names**, or **`AS` aliases**. Therefore, if a UI lets users choose display columns, the application must map valid choices to known SQL expressions rather than concatenating arbitrary user strings.

Example:

```java
// Pick column from a fixed allowlist in application code.
String selectedExpression;
switch (field) {
    case "name":
        selectedExpression = "full_name AS customer_name";
        break;
    case "points":
        selectedExpression = "loyalty_points AS points";
        break;
    default:
        throw new IllegalArgumentException("Unsupported field");
}

// After validating the expression, still bind WHERE values with ?.
String sql = "SELECT " + selectedExpression
           + " FROM customer WHERE id = ?";
```

This snippet illustrates selecting from trusted SQL strings. Never let `field` directly enter `SELECT` or `AS` without passing an allowlist.

## 11. Hands-On Verification with JDBC

Run these experiments on the test database and driver that your application actually uses. Results of `getColumnName`, SQL types, and identifiers can vary across DBMSs, so **record real observed values** instead of guessing.

### Exercise 1 — Base Name and Alias

Create table `customer`, insert a row, and run:

```sql
SELECT id AS customer_id, full_name AS customer_name
FROM customer
WHERE id = ?;
```

Iterate `ResultSetMetaData` and print `getColumnLabel(i)` and `getColumnName(i)` for each column. Record the driver and DBMS version. Explain why code calling `rs.getString("customer_name")` should rely on the label rather than assuming drivers accept `"full_name"`.

### Exercise 2 — Reordering Columns

Run in sequence:

```sql
SELECT id AS customer_id, full_name AS customer_name FROM customer;
SELECT full_name AS customer_name, id AS customer_id FROM customer;
```

Compare `getColumnCount()`, `getColumnLabel(1)`, and `getColumnLabel(2)`. Try reading by index and by label; note how indexes change while aliases stay the same.

### Exercise 3 — Expression Without a Base Name

Run:

```sql
SELECT COUNT(*) AS total_customers FROM customer;
```

Print `getColumnName(1)`, `getColumnLabel(1)`, and `getColumnType(1)`. Do not force `getColumnName(1)` to be a fixed string; observe what the actual driver reports, while the expected label is `total_customers`.

### Exercise 4 — JOIN Producing Duplicate Labels

Create table `sales_order` and query `SELECT c.id, o.id`. Inspect labels at positions 1 and 2, then call `rs.findColumn("id")` and observe which position is found. Fix the SQL to `c.id AS customer_id, o.id AS order_id`, and confirm both labels are distinct.

### Exercise 5 — Distinguishing ResultSetMetaData and DatabaseMetaData

For table `customer`, read `ORDINAL_POSITION` via `DatabaseMetaData.getColumns`, then run `SELECT full_name, id` and check positions in the `ResultSet`. Explain why the ordering from the two metadata sources need not match.

### Exercise 6 — Query Returning Zero Rows

Use `WHERE id = ?` with a non-existent `id`. Call `rs.getMetaData()` before `rs.next()` and print labels/count. Then test `rs.next()`: expect `false`, yet metadata still describes the projection.

### Exercise 7 — Dynamic Results, NULL, and Duplicate Labels

Build a utility that prints headers using `getColumnLabel` and values using `getObject(index)`. Test a `loyalty_points` column containing `NULL`, test two columns with the same alias, and define a clear policy for JSON object export: rename aliases, reject, or emit positional lists.

## 12. Self-Check Questions

**1. How does `getColumnLabel(2)` differ from `getColumnName(2)`?**

`getColumnLabel(2)` retrieves the label of the **second result column**, usually the `AS` alias; `getColumnName(2)` retrieves the column name per info supplied by the driver. With expressions or across different drivers, the base name may not be clearly determined.

**2. If a table has column `id` at physical position 1, but the query is `SELECT full_name, id`, does `rs.getLong(1)` read the ID?**

No. Position 1 of the `ResultSet` is `full_name`, not `id`. To read the ID, use position 2 or label `id` if the SQL sets no other alias.

**3. Does `rs.getString("customer_name")` look up a table column name or an alias?**

It looks up the **column label of the SQL result**. In `SELECT full_name AS customer_name`, the label is `customer_name`.

**4. Does `SELECT COUNT(*) AS total` have a base column named `total`?**

No. `total` is an alias for the aggregate expression. `getColumnLabel(1)` returns this label, while `getColumnName(1)` depends on the driver and how metadata is exposed.

**5. Can `ResultSetMetaData` be called when a query returns 0 rows?**

Yes. Metadata describes the query's projection, regardless of whether any data rows are present.

**6. Why is `SELECT c.id, o.id` followed by `rs.getLong("id")` dangerous?**

Because both columns have the label `id`. Accessing by label may pick the first matching column, failing to clarify whether customer ID or order ID is desired. Always use distinct aliases.

**7. Can `DatabaseMetaData.getColumns` replace `ResultSetMetaData`?**

No. One API describes columns in the schema, while the other describes columns of a **query result**, which can have aliases, expressions, and a completely different order.

## 13. Checklist for DAO Code and Result-Reading Tools

- Does the SQL list projections explicitly and give unique aliases to columns prone to collision in `JOIN`s?
- Does DTO code use `rs.getXxx("alias")` per a stable contract, without relying on the driver resolving base names after `AS`?
- When reading dynamic results, do loops iterate **from 1 to `getColumnCount()`** and fetch headings via `getColumnLabel(i)`?
- Do you avoid inferring physical columns from `getColumnName(i)` for aggregate functions, expressions, views, or unverified drivers?
- For the same table, do you distinguish `ORDINAL_POSITION` in schema metadata from column indexes in a `ResultSet`?
- Is there a policy for duplicate-labeled columns, especially when exporting to `Map` or JSON objects?
- For SQL `NULL` values, do primitive getters check `wasNull()` when business logic must distinguish absent values from 0?
- Are values in SQL conditions bound via `PreparedStatement`, and are dynamic column names/aliases checked against an allowlist?
- Are alias and projection changes verified by integration tests against the real DBMS/driver?

**Takeaway:** `getColumnLabel(i)` gives the **result column name advertised by SQL**, `getColumnName(i)` gives the **column name reported by the driver**, and `i` is the **1-based position in the SELECT list**, not the physical column order in the table. For DTOs, define stable aliases and access by label; for dynamic reports, iterate metadata and values by the same position; when inspecting schema, use `DatabaseMetaData` rather than guessing from a query result.
