# Reading Column Labels and Column Types via ResultSetMetaData

A JDBC query can return multiple columns with different names, aliases, and data types. If an application assumes column names in advance or always guesses Java types from SQL names, writing report exporters, dynamic table viewers, or schema drift checks easily leads to bugs. **`ResultSetMetaData`** lets you inspect **the column structure of a query result** directly on the `ResultSet`, without manually parsing SQL strings.

In the **Metadata** chapter of the **JDBC** module, this lesson focuses on two key pieces of information: the **column label** returned by the query (`getColumnLabel`) and the **column SQL type** (`getColumnType`, `getColumnTypeName`). You will combine them with `DataSource`, `PreparedStatement`, `ResultSet`, and standard APIs to handle flexibly structured results while understanding metadata limitations across drivers and database management systems (DBMSs).

## 1. What Questions Does ResultSetMetaData Answer?

`java.sql.ResultSetMetaData` describes **the columns in the result set** of a query. You obtain it from `ResultSet.getMetaData()`:

```java
try (ResultSet rs = statement.executeQuery()) {
    ResultSetMetaData md = rs.getMetaData();
    int numberOfColumns = md.getColumnCount();

    for (int i = 1; i <= numberOfColumns; i++) {
        System.out.println(md.getColumnLabel(i) + " : "
                + md.getColumnTypeName(i));
    }
}
```

This is an **illustrative snippet inside a context that already has `statement`**, not a standalone Java class. `getColumnCount()` returns the total number of columns; `getColumnLabel(i)` provides the heading that should be used for display; `getColumnTypeName(i)` returns the data type name provided by the driver.

Notable points:

- **JDBC column indexes start at `1`**, not `0` like Java array/`List` indexes.
- Metadata describes **the columns selected by the SQL query**, not necessarily all columns of the underlying base table.
- You can call `getMetaData()` **before `rs.next()`**, even when the query returns **0 rows**, because column definitions and row count are separate.
- `ResultSetMetaData` reports the types and attributes advertised by the driver; it **does not read cell values itself**. To retrieve data, call `rs.next()` and `rs.getObject(i)` or typed getters.

Example query:

```sql
SELECT p.id AS product_id,
       p.name AS product_name,
       p.unit_price AS display_price
FROM products p
WHERE p.category_id = ?;
```

The result has three columns, regardless of how many other columns table `products` contains. The headers a screen or export file should display can be `product_id`, `product_name`, and `display_price` per the `AS` aliases.

## 2. Distinguishing Column Labels from Column Names

The two most easily confused methods are:

| Method | Meaning | When to Use |
| --- | --- | --- |
| `getColumnLabel(index)` | **Suggested display label** of the column in the result. Typically the `AS` alias if declared; otherwise, usually the column name. | Building table headers, CSV headers, field names in dynamic results. |
| `getColumnName(index)` | **SQL column name** reported by the driver. For a column originating from a single table, may be the original column name; for expressions/aliases, behavior varies across drivers. | Metadata analysis tools when source columns can be determined and driver behavior has been verified. |

Suppose we have SQL:

```sql
SELECT id AS product_id,
       unit_price AS listed_price,
       unit_price * 0.9 AS discount_price
FROM products
WHERE id = ?;
```

You can expect labels `product_id`, `listed_price`, and `discount_price`. In many drivers, `getColumnName` for the first two columns may return `id` and `unit_price`, whereas the expression column may have no clear original column name. **Do not assume every DBMS/driver returns a fixed `getColumnName` value for expressions or aliases.**

To build UI from SQL results, use `getColumnLabel` as the header. If the application needs to know which table a column came from, `getColumnTableName` is not a JDBC API: you can try `ResultSetMetaData`'s `getTableName(index)`, `getSchemaName(index)`, or `getCatalogName(index)`, though these methods may return empty strings when the origin is undetermined or the driver does not supply full metadata.

### Two Columns Can Share the Same Label

```sql
SELECT a.id AS id,
       b.id AS id
FROM accounts a
JOIN branches b ON a.branch_id = b.id;
```

Both columns have the label `id`. If you build a `Map<String, Object>` using the label as the key, the second value may overwrite the first. When exporting dynamic data, **preserve column indexes too** or enforce unique aliases such as `account_id` and `branch_id`.

Do not assume column labels always preserve the exact uppercase/lowercase written in SQL: how DBMSs and drivers normalize unquoted names can differ. When an API contract requires exact names, use explicit aliases and test actual output.

## 3. Three Kinds of Column Type Information

Beyond labels, `ResultSetMetaData` provides multiple ways to describe a column's type:

| API | Return Type | Role |
| --- | --- | --- |
| `getColumnType(index)` | `int` | **JDBC SQL type code** corresponding to `java.sql.Types` constants. |
| `getColumnTypeName(index)` | `String` | **Data type name reported by the DBMS/driver**, e.g., `VARCHAR`, `DECIMAL`, or a vendor-specific name. |
| `getColumnClassName(index)` | `String` | Fully qualified Java class name the driver expects to use when representing values via `ResultSet.getObject(index)`. |

Examples of common JDBC codes:

| Common SQL Type | `java.sql.Types` Constant | Typical Java Value When Read |
| --- | --- | --- |
| `INTEGER` | `Types.INTEGER` | `Integer` |
| `BIGINT` | `Types.BIGINT` | `Long` |
| `VARCHAR` | `Types.VARCHAR` | `String` |
| `DECIMAL` or `NUMERIC` | `Types.DECIMAL` or `Types.NUMERIC` | `BigDecimal` |
| `DATE` | `Types.DATE` | `java.sql.Date` via legacy mapping; can request `LocalDate` via `getObject(i, LocalDate.class)` when supported. |
| `TIMESTAMP` | `Types.TIMESTAMP` | `java.sql.Timestamp` via legacy mapping; can request `LocalDateTime` when supported by driver. |
| `TIMESTAMP WITH TIME ZONE` | `Types.TIMESTAMP_WITH_TIMEZONE` | Can use `OffsetDateTime` with supporting JDBC 4.2 drivers. |

The rows in this table are **common mapping examples**, not a guarantee that every driver returns the exact same Java class. Some DBMS-specific types (such as JSON, UUID, array, enum, geometry types) may be reported as `Types.OTHER` or have custom types; sometimes `getColumnClassName` does not match the Java class you expect. Therefore:

1. Use `getColumnType` when logic needs to check **standard JDBC type categories**.
2. Use `getColumnTypeName` when you want to **display or diagnose the native DBMS type name**.
3. Use `getColumnClassName` when you need the default object type advertised by the driver; if business logic needs a specific Java type, call a typed getter and verify support.

Never pass `getColumnTypeName()` into `Class.forName(...)`. Values like `NUMERIC` or `JSONB` are SQL type names, **not** Java class names. Nor should you assume every type code has a single unique Java class.

### Comparing Types Using Constant Codes

```java
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import java.sql.Types;

static boolean isDecimalColumn(ResultSetMetaData meta, int index)
        throws SQLException {
    int sqlType = meta.getColumnType(index);
    return sqlType == Types.DECIMAL || sqlType == Types.NUMERIC;
}
```

If an application requires a decimal currency column, this check is better than comparing against the string `"DECIMAL"`, because some DBMSs call that type `NUMERIC`, `NUMBER`, or another name. Still, a vendor-specific type may need a different identification strategy and testing against the actual driver.

## 4. Complete JDBC Example: Reading Labels, Names, and Types of Query Results

Suppose table `products` is created with an illustrative schema:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL,
    category_id BIGINT NOT NULL
);
```

The code below uses `DataSource` and `PreparedStatement` to run parameterized SQL, obtain `ResultSetMetaData`, print each column's description, and then read rows. It **does not depend on whether the query returns any data** to know the column count, labels, and types.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import javax.sql.DataSource;
import java.util.Objects;

public final class ProductMetadataReader {
    private final DataSource dataSource;

    public ProductMetadataReader(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void inspectCategory(long categoryId) throws SQLException {
        String sql = "SELECT id AS product_id, "
                   + "name AS product_name, "
                   + "unit_price AS display_price "
                   + "FROM products WHERE category_id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, categoryId);

            try (ResultSet rs = statement.executeQuery()) {
                ResultSetMetaData md = rs.getMetaData();
                int columns = md.getColumnCount();

                // Metadata can be read before rs.next(), even with 0 rows.
                for (int index = 1; index <= columns; index++) {
                    System.out.printf(
                            "#%d label=%s, name=%s, jdbcType=%d, "
                            + "dbType=%s, javaClass=%s%n",
                            index,
                            md.getColumnLabel(index),
                            md.getColumnName(index),
                            md.getColumnType(index),
                            md.getColumnTypeName(index),
                            md.getColumnClassName(index));
                }

                // Reading values is a separate step, not metadata.
                while (rs.next()) {
                    for (int index = 1; index <= columns; index++) {
                        Object value = rs.getObject(index);
                        System.out.printf("%s=%s%s",
                                md.getColumnLabel(index),
                                value,
                                index == columns ? "\n" : ", ");
                    }
                }
            }
        }
    }
}
```

Usage example once the application has configured `dataSource`:

```java
ProductMetadataReader reader = new ProductMetadataReader(dataSource);
reader.inspectCategory(10L);
```

**Explanation:**

- `prepareStatement(sql)` creates a query with a `?` parameter; `setLong(1, categoryId)` passes the value safely, avoiding string concatenation into SQL.
- `executeQuery()` returns a `ResultSet`. `rs.getMetaData()` retrieves column descriptions **for this result**, not the column list of every table in the schema.
- The metadata loop runs from `1` to `getColumnCount()` **inclusive of the last column**. The row loop uses `rs.next()` and `rs.getObject(index)` to fetch values.
- `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` even if a `SQLException` occurs. With a connection pool, `close()` usually returns the connection to the pool.
- `getColumnLabel(index)` is printed for headings; `getColumnName(index)` is for reference. Exact values of `getColumnName`/`getColumnTypeName` depend on the driver.

This is a teaching example about metadata. In production systems, do not dump all query data or sensitive error contents to stdout/logs. For binary columns, `Blob`, `Clob`, or very large result sets, `String.valueOf(rs.getObject(index))` can be useless or resource-heavy; choose getters and value-handling strategies suited to each SQL type.

## 5. Exploring Precision, Scale, and Nullability Further

Two columns sharing `Types.DECIMAL` can differ greatly in digit count and fractional digits. `ResultSetMetaData` also describes:

| Method | Content |
| --- | --- |
| `getPrecision(index)` | Precision reported by the driver; for numeric types, usually total significant digits. |
| `getScale(index)` | For decimals, usually digits to the right of the decimal point. |
| `isNullable(index)` | `NULL` allowance state: `columnNoNulls`, `columnNullable`, or `columnNullableUnknown`. |
| `isAutoIncrement(index)` | Whether the column is reported by the driver as auto-incrementing. |
| `isSigned(index)` | Whether a numeric column is signed per driver metadata. |
| `getColumnDisplaySize(index)` | Suggested display width (in characters) reported by the driver; not a mandatory UI width. |
| `getTableName(index)` / `getSchemaName(index)` | Source table/schema name if determined by the driver; may be an empty string. |

Example:

```java
import java.sql.ResultSetMetaData;
import java.sql.SQLException;

static void describeColumn(ResultSetMetaData md, int i)
        throws SQLException {
    String nullability;
    switch (md.isNullable(i)) {
        case ResultSetMetaData.columnNoNulls:
            nullability = "NOT NULL";
            break;
        case ResultSetMetaData.columnNullable:
            nullability = "nullable";
            break;
        default:
            nullability = "unknown";
    }

    System.out.printf(
            "%s: %s, precision=%d, scale=%d, %s%n",
            md.getColumnLabel(i),
            md.getColumnTypeName(i),
            md.getPrecision(i),
            md.getScale(i),
            nullability);
}
```

For `unit_price DECIMAL(12,2)`, metadata **usually** reports precision `12` and scale `2`. Do not apply that interpretation blindly to every type: `getPrecision`/`getScale` follow conventions depending on data type, driver, and DBMS; some details may be undetermined. `isNullable` also allows an **unknown** state, especially for expression columns or computed results.

If the program needs to know whether an actual value **is `NULL`**, read the value from `ResultSet`: `Object value = rs.getObject(i); if (value == null) ...`. `isNullable` metadata only states whether the column **may** contain `NULL` according to the driver, not whether the current row's value is `NULL`.

## 6. Using Metadata to Build Dynamic Tables or Data Exports

A generic SQL exporter can construct the column list from metadata first, then read rows by index:

```java
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

static List<String> columnHeaders(ResultSet rs) throws SQLException {
    ResultSetMetaData md = rs.getMetaData();
    List<String> headers = new ArrayList<>();
    for (int i = 1; i <= md.getColumnCount(); i++) {
        headers.add(md.getColumnLabel(i));
    }
    return headers;
}

static List<Object> readCurrentRow(ResultSet rs) throws SQLException {
    ResultSetMetaData md = rs.getMetaData();
    List<Object> values = new ArrayList<>();
    for (int i = 1; i <= md.getColumnCount(); i++) {
        values.add(rs.getObject(i));
    }
    return values;
}
```

`columnHeaders(rs)` can be called before `rs.next()`; `readCurrentRow(rs)` may only be called after `rs.next()` returns `true`. Both are **utility snippets** usable inside a Java class, assuming `ResultSet` is open. The lists preserve **column order and count**, even when two columns share the same label; if using a `Map`, you must resolve duplicate labels yourself.

For CSV or web tables, metadata only helps **determine headers and types**; it does not complete safe exporting:

- CSV requires escaping commas, quotes, newlines, and specifying encoding. If values can start with `=`, `+`, `-`, or `@`, apply a policy against **CSV formula injection** when opened in spreadsheet tools; mitigation details depend on export format and target software.
- HTML UIs must escape dynamic values and labels before rendering; column labels are not sanitized content.
- `BLOB`, `CLOB`, `ARRAY`, DBMS-specific types, and timezone-aware timestamps require appropriate serializers; do not assume every `getObject` has a friendly `toString`.
- When result sets are very large, stream **row by row**, keep connection usage bounded, and do not collect all records into a `List` just because metadata is available.

**Security boundary:** Metadata does not make an arbitrary SQL query safe. `PreparedStatement` parameterizes **values**, not table/column names or SQL fragments. When an application lets users pick display fields, map selections from an **allowlist**, never concatenating user-provided column names directly into `SELECT`.

## 7. Metadata Remains Useful When Queries Return 0 Rows

Suppose you need to know a report's structure before fetching data. With SQL:

```sql
SELECT id AS product_id,
       name AS product_name,
       unit_price AS display_price
FROM products
WHERE 1 = 0;
```

The result normally has **0 rows**, yet still defines three columns. Java code can read:

```java
try (PreparedStatement ps = connection.prepareStatement(sql);
     ResultSet rs = ps.executeQuery()) {
    ResultSetMetaData md = rs.getMetaData();
    System.out.println(md.getColumnCount()); // 3
    for (int i = 1; i <= md.getColumnCount(); i++) {
        System.out.println(md.getColumnLabel(i));
    }
    System.out.println(rs.next()); // false: no rows
}
```

In this example, `connection` and `sql` are set up in an outer scope. Using a zero-row query helps verify the **result shape**. However, it is still an executed query: table privileges, SQL syntax, and DBMS logic are still evaluated; never execute SQL supplied by untrusted users.

On some drivers, `PreparedStatement.getMetaData()` can also provide result metadata **before execution**, though it may return `null` if the driver cannot supply it. When more predictable behavior is needed and running the query is safe, getting metadata from the actual `ResultSet` after `executeQuery()` is usually easier to rely on.

## 8. Distinguishing ResultSetMetaData from the Other Two Metadata Types

JDBC has metadata APIs whose purposes are easily confused:

| API | Obtained From? | What Does It Describe? |
| --- | --- | --- |
| **`ResultSetMetaData`** | `ResultSet.getMetaData()` | Number of columns, labels, types, and attributes of **columns in a query result**. |
| **`DatabaseMetaData`** | `Connection.getMetaData()` | DBMS/driver capabilities and structural info like tables, columns, keys, schemas, advertised limits. |
| **`ParameterMetaData`** | `PreparedStatement.getParameterMetaData()` | Info about **`?` parameters** if supported by the driver. |

For example: to print the header of `SELECT a.id AS customer_id`, use `ResultSetMetaData.getColumnLabel(1)`. To find existing columns in table `customers`, use `DatabaseMetaData.getColumns(...)`. To ask how many `?` parameters a `PreparedStatement` has, use `ParameterMetaData.getParameterCount()` if supported. Do not use `getColumnCount()` to count query parameters.

**Result labels are not the base table structure:** a `SELECT` may contain `JOIN`, expressions, `COUNT(*)`, `CAST`, arithmetic, and aliases. `ResultSetMetaData` describes the **output of a query**, and cannot fully replace `DatabaseMetaData` when building migration tools or schema inventories.

## 9. Driver/DBMS Limitations and Error Handling

Some metadata results depend heavily on the driver:

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| `getColumnLabel` matches alias, but `getColumnName` is not the expected base column name. | Query has expressions/`JOIN` or driver maps aliases differently. | Use label for display; test base column properties on the specific driver if truly needed. |
| `getColumnTypeName` returns a name different from DDL. | DBMS normalizes/names data types differently or uses vendor-specific types. | Use `getColumnType` to branch on standard codes when suitable; use type name for diagnostics. |
| `getColumnClassName` returns a different class from the desired Java type. | Driver chooses a different default `getObject` mapping or supports a specialized SQL type. | Use explicitly typed getters, test the driver; avoid arbitrary casts. |
| `getTableName`/`getSchemaName` returns empty string. | Column is an expression, origin is undetermined, or driver lacks info. | Accept incomplete metadata; use `DatabaseMetaData` when table schema is required. |
| `isNullable` returns `columnNullableUnknown`. | Driver cannot determine result nullability. | Do not infer column is definitely `NOT NULL`; handle `NULL` when reading rows. |
| `SQLException` or `SQLFeatureNotSupportedException` when calling metadata. | Feature unsupported or connection/statement error. | Capture `SQLState`/error code, check driver version and metadata usage. |
| Results change after upgrading DBMS/driver. | Name/type mapping or schema changed. | Verify column contracts in integration tests against the exact deployment system. |

In application code, catch `SQLException` at data access boundaries, preserve the cause, and use `getSQLState()`/`getErrorCode()` for classification. Do not ignore metadata errors and silently export data under the wrong columns. Closing `ResultSet` or `Connection` too early also causes subsequent metadata calls to fail; gather needed structural info while resources remain open.

### Checking the Column Contract When the App Needs a Stable Shape

Metadata can help detect early if someone alters a SQL query's aliases or data types:

```java
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import java.sql.Types;

static void assertExpectedColumns(ResultSetMetaData md)
        throws SQLException {
    if (md.getColumnCount() != 3
            || !"product_id".equals(md.getColumnLabel(1))
            || !"product_name".equals(md.getColumnLabel(2))
            || !"display_price".equals(md.getColumnLabel(3))) {
        throw new SQLException("Query result shape has changed");
    }

    int type = md.getColumnType(3);
    if (type != Types.DECIMAL && type != Types.NUMERIC) {
        throw new SQLException("display_price is not a decimal type");
    }
}
```

The example above targets a **product query with three agreed-upon aliases**, not a universal rule set. The application must explicitly decide whether to accept other equivalent DBMS types. If the system supports multiple DBMSs, maintain integration tests for each driver to verify returned labels and types match the application contract.

## 10. Practice Exercises

Suppose a JDBC service executes:

```sql
SELECT c.id AS customer_id,
       c.full_name AS customer_name,
       COUNT(o.id) AS order_count
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.id
WHERE c.active = ?
GROUP BY c.id, c.full_name;
```

Answer for yourself:

1. What does `getColumnCount()` return? What are the valid column indexes in a metadata loop?
2. What label should `getColumnLabel(2)` return? Why should `getColumnName(2)` not be used to decide UI headers across all drivers?
3. Which methods determine the type of `order_count`? Can you assume it is always `Types.INTEGER` and `Integer.class`?
4. If the query returns zero rows, can you still read column count, labels, and types with `ResultSetMetaData`?
5. If two columns both have label `id`, what risk occurs when exporting directly into a `Map<String, Object>`? How would you change the SQL or output data structure?

**Suggested Answers:** (1) `3` columns, indexes `1`, `2`, `3`. (2) `customer_name` per the `AS` alias; base/expression column names are not a portable header contract across drivers. (3) Use `getColumnType(3)` and `getColumnTypeName(3)`; `COUNT` is often a larger integer type depending on DBMS and driver, so do not force `Integer` by default. (4) Yes, metadata describes result structure even when `rs.next()` returns `false`. (5) Duplicate keys overwrite values; use distinct aliases or keep columns indexed positionally.

**Takeaway:** `ResultSetMetaData.getColumnLabel(i)` returns the **display column label**, typically based on `AS`; `getColumnType(i)` returns the **`java.sql.Types` JDBC code**, and `getColumnTypeName(i)` returns the **driver-reported SQL type name**. Always iterate columns from `1` to `getColumnCount()`, distinguish metadata from row values read via `ResultSet`, and test driver differences whenever your application depends on specific labels or types.
