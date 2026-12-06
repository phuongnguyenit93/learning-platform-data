# Using `ParameterMetaData` and JDBC Driver Support Limitations

In JDBC, `PreparedStatement` lets you pass values into `?` placeholders in a SQL statement using `setLong`, `setString`, `setBigDecimal`, and other `setXxx` methods. When you need to inspect **how many parameters the statement has, which SQL type the driver infers for each parameter, or whether a parameter can accept `NULL`**, Java provides the `java.sql.ParameterMetaData` interface.

`ParameterMetaData` is useful when building diagnostic tools, checking driver compatibility, developing data access layers, or analyzing dynamic SQL. However, parameter metadata is **not an unconditionally reliable business contract**: many properties cannot be determined before executing the statement, some drivers do not fully implement the API, and a metadata call can trigger extra queries to the database.

This lesson belongs to the **Metadata** chapter of the **JDBC** module. We will use `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, and `SQLException` to distinguish parameter info from query data, examine practical write examples, and design strategies for handling drivers that do not return metadata. The goal is to know how to **use metadata appropriately while keeping SQL parameterization and CRUD operations safe**.

After this lesson, you will be able to:

- Obtain `ParameterMetaData` from `PreparedStatement` and iterate parameter positions starting at **1**.
- Understand `getParameterCount`, `getParameterType`, `getParameterTypeName`, `getParameterClassName`, `getPrecision`, `getScale`, `isNullable`, `isSigned`, and `getParameterMode`.
- Distinguish `ParameterMetaData`, `ResultSetMetaData`, and `DatabaseMetaData`.
- Handle `SQLFeatureNotSupportedException`, `SQLException`, and attributes not accurately inferred by the driver.
- Decide when to rely on schema/DDL and application rules instead of guessing parameter types from metadata.

## 1. What Does `ParameterMetaData` Describe?

Consider the SQL statement:

```sql
UPDATE product_catalog
SET product_name = ?, list_price = ?
WHERE product_id = ?;
```

The three `?` tokens are three **parameter markers** used in the order they appear in the statement:

| JDBC Position | Role | Expected App Type per Sample Schema |
| ---: | --- | --- |
| `1` | New value of `product_name` | `VARCHAR` → `String` |
| `2` | New value of `list_price` | `DECIMAL(12,2)` → `BigDecimal` |
| `3` | `product_id` used in the `WHERE` condition | `BIGINT` → `long` or `Long` |

The application binds values via `PreparedStatement`:

```java
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, "Mechanical Keyboard");
    statement.setBigDecimal(2, new BigDecimal("149.90"));
    statement.setLong(3, 501L);

    int affected = statement.executeUpdate();
}
```

Here, `ParameterMetaData` is unnecessary for executing the `UPDATE`: the application already knows the type contract from the **table structure** and **parameter semantics**. If you want to observe how the driver describes the three `?` markers, you can call:

```java
ParameterMetaData metadata = statement.getParameterMetaData();
int count = metadata.getParameterCount();
```

With a fully supporting driver and the SQL above, `count` is expected to be `3`. However, type/length/nullability details for each parameter **can be less reliable than the count of `?` markers**. The driver has to parse the SQL or ask the DB to infer appropriate value types; not every SQL expression provides enough context for that.

In particular, `ParameterMetaData` describes **the markers of the prepared SQL statement**, not the current Java values assigned to the statement via `setXxx`. Replacing `setString(1, "A")` with `setString(1, "B")` does not add parameters or alter marker order.

### Three Metadata Groups to Distinguish

| JDBC Metadata Type | Owning Object | Primary Question |
| --- | --- | --- |
| `ParameterMetaData` | `PreparedStatement` / `CallableStatement` | How many markers are in the statement **input**, and what does the driver know about them? |
| `ResultSetMetaData` | `ResultSet` | How many columns are in the query **output**, and what are their names/types/precision/scale? |
| `DatabaseMetaData` | `Connection` | Which features does the DB/driver support; what are the tables, columns, keys, procedures, and version? |

For example, `SELECT product_id, product_name FROM product_catalog WHERE product_id = ?` has **one** parameter marker but **two** returned columns. Accordingly, `ParameterMetaData.getParameterCount()` is expected to be `1`, while `ResultSetMetaData.getColumnCount()` is expected to be `2`.

## 2. Core Methods and Interpretation

`java.sql.ParameterMetaData` defines the following methods:

| Method | Returns | Meaning / Limitations to Remember |
| --- | --- | --- |
| `getParameterCount()` | `int` | Number of markers reported by the driver for the prepared statement |
| `getParameterType(index)` | `int` | SQL type code per `java.sql.Types` for the parameter at `index` |
| `getParameterTypeName(index)` | `String` | SQL type name advertised by driver/DB; may be vendor-specific |
| `getParameterClassName(index)` | `String` | Java class name metadata indicates is suitable when passing via `setObject` |
| `getPrecision(index)` | `int` | Parameter precision per metadata; `0` may mean not applicable |
| `getScale(index)` | `int` | Parameter scale per metadata; should not be treated as a business rounding rule |
| `isNullable(index)` | `int` | One of the three constants `parameterNoNulls`, `parameterNullable`, `parameterNullableUnknown` |
| `isSigned(index)` | `boolean` | Whether the numeric type is signed per metadata |
| `getParameterMode(index)` | `int` | Role `IN`, `OUT`, `INOUT`, or `UNKNOWN` reported by the driver |

Parameter-access methods (except `getParameterCount`) use indexes from **`1` to `getParameterCount()`**, not from `0`. Calling `getParameterType(0)` or an out-of-range index may throw `SQLException`.

### SQL Type and Java Class Are Not the Same Concept

Illustrative example:

```java
int sqlType = metadata.getParameterType(2);
if (sqlType == java.sql.Types.DECIMAL
        || sqlType == java.sql.Types.NUMERIC) {
    // Per metadata, parameter 2 uses a SQL decimal numeric type.
}

String databaseType = metadata.getParameterTypeName(2);
String javaClass = metadata.getParameterClassName(2);
```

`getParameterType` returns the **SQL code**; `getParameterClassName` returns the **Java class** name suggested by metadata for `setObject`. For instance, a `DECIMAL` parameter may pair with `java.math.BigDecimal`, though you must not assume every driver returns this exact value for every SQL statement.

When the type is already known from the schema, choosing `setBigDecimal(2, price)` is usually clearer than reading a class name and dynamically building Java converters. `Types.DECIMAL` is a JDBC constant; names like `DECIMAL`, `NUMERIC`, `NUMBER`, or vendor-defined types can be represented differently across drivers.

### Nullability: Three States, Not a Boolean

`isNullable(index)` uses constants from `ParameterMetaData`:

```java
int nullable = metadata.isNullable(2);

if (nullable == ParameterMetaData.parameterNoNulls) {
    System.out.println("Driver reports NOT NULL");
} else if (nullable == ParameterMetaData.parameterNullable) {
    System.out.println("Driver reports nullable");
} else if (nullable == ParameterMetaData.parameterNullableUnknown) {
    System.out.println("Driver cannot determine nullability");
}
```

`parameterNullableUnknown` means **unknown**; do not interpret it as "allows NULL". Even if the driver returns `parameterNullable`, that does not replace the table's schema and constraints. For example, a marker inside `COALESCE(?, column_name)` can be handled differently from a marker assigned directly to a `NOT NULL` column.

When a value genuinely needs to write SQL `NULL`, pick the type from the column contract and call `setNull(index, Types.VARCHAR)` or `setObject(index, null, Types.VARCHAR)` per supported API and driver behavior. There is no need to query `getParameterType` before every write statement.

### Precision, Scale, and Sign

Suppose the schema contains `list_price DECIMAL(12, 2)`. Metadata for a parameter bound directly to this column **may** report precision `12` and scale `2`. Those two values are not guaranteed to always be reported that way, especially with arithmetic expressions, `CAST`, operators, procedures, and drivers with incomplete type inference.

```java
int precision = metadata.getPrecision(2);
int scale = metadata.getScale(2);
boolean signed = metadata.isSigned(2);
```

If `precision == 0` or `scale == 0`, do not jump to conclude "driver bug" or "numeric type has no decimal places": per the API, `0` can indicate the metric is **not applicable**; in some environments it also appears when metadata lacks detail. To verify whether data fits `DECIMAL(12,2)`, use the **column definition** and `BigDecimal` with business rounding policies; never use an unclear `scale` from metadata as a monetary calculation rule.

`isSigned` reflects only whether the type can represent signed numbers per metadata, **not** whether the business column allows negative values. A `DECIMAL(12,2)` column can have `CHECK (list_price >= 0)` even though the numeric type itself supports negative numbers.

### Parameter Mode

`getParameterMode(index)` can return:

```java
ParameterMetaData.parameterModeIn
ParameterMetaData.parameterModeOut
ParameterMetaData.parameterModeInOut
ParameterMetaData.parameterModeUnknown
```

The `?` markers in a `PreparedStatement` used for `INSERT`, `UPDATE`, or `WHERE` clauses are normally **input parameters**. Mode is more relevant when inspecting a `CallableStatement` invoking a stored procedure with `IN`, `OUT`, and `INOUT` parameters. Still, `getParameterMode` can also return `UNKNOWN` or be unsupported. When calling real procedures, use the known procedure signature and `registerOutParameter(...)` with the right type rather than expecting metadata to always auto-discover every OUT parameter.

## 3. Reading Metadata Safely

To inspect SQL markers, an experimental program can create a `PreparedStatement`, obtain `ParameterMetaData`, and print information by index:

```java
import java.sql.Connection;
import java.sql.ParameterMetaData;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ParameterMetadataDemo {
    private ParameterMetadataDemo() {}

    public static void inspect(DataSource dataSource) throws SQLException {
        String sql = """
                UPDATE product_catalog
                SET product_name = ?, list_price = ?
                WHERE product_id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            ParameterMetaData metadata = statement.getParameterMetaData();
            int count = metadata.getParameterCount();
            System.out.println("Parameter count = " + count);

            for (int index = 1; index <= count; index++) {
                System.out.println("Parameter #" + index);
                System.out.println("  SQL type code: "
                        + metadata.getParameterType(index));
                System.out.println("  SQL type name: "
                        + metadata.getParameterTypeName(index));
                System.out.println("  Java class: "
                        + metadata.getParameterClassName(index));
                System.out.println("  Precision: "
                        + metadata.getPrecision(index));
                System.out.println("  Scale: "
                        + metadata.getScale(index));
                System.out.println("  Nullable code: "
                        + metadata.isNullable(index));
                System.out.println("  Parameter mode code: "
                        + metadata.getParameterMode(index));
            }
        }
    }
}
```

This is an **exploratory example**, not mandatory code for production write paths. On a fully supporting driver, it can print three parameters. On a driver that does not support a metadata method, the call can throw `SQLFeatureNotSupportedException` or another `SQLException`. Specifically, a successful `getParameterMetaData()` call **does not guarantee** every getter on the metadata object is supported.

In exploratory programs, record the **DB name, DB version, driver name, and driver version** (readable via `Connection.getMetaData()`) to compare results across environments. Do not copy printed values from a single machine into documentation as a universal requirement for all DBMSs.

## 4. Practical Example: `INSERT` Still Runs When Metadata Is Unavailable

The primary purpose of `PreparedStatement` is **safe parameterized data binding**, whereas introspection is optional. A repository should derive its data type contract from the schema and remain usable even when the driver does not return `ParameterMetaData`.

Suppose the table has the structure:

```sql
CREATE TABLE product_catalog (
    product_id   BIGINT PRIMARY KEY,
    product_name VARCHAR(120) NOT NULL,
    list_price   DECIMAL(12, 2) NOT NULL,
    description  VARCHAR(500) NULL,
    CHECK (list_price >= 0)
);
```

`product_id`, `product_name`, and `list_price` are required values. `description` may be `NULL`. These rules come from the **schema**, without waiting for `ParameterMetaData.isNullable()` to decide.

Illustrative file `CatalogWriter.java` (Java 17 or later for SQL text blocks):

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.ParameterMetaData;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import java.util.Objects;
import javax.sql.DataSource;

public final class CatalogWriter {
    private static final String INSERT = """
            INSERT INTO product_catalog
                (product_id, product_name, list_price, description)
            VALUES (?, ?, ?, ?)
            """;

    private final DataSource dataSource;

    public CatalogWriter(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    public void insert(
            long id, String name, BigDecimal rawPrice, String description)
            throws SQLException {

        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(rawPrice, "rawPrice");

        if (id <= 0 || name.isBlank() || name.length() > 120) {
            throw new IllegalArgumentException("Invalid product ID or name");
        }

        // Do not auto-round price: only allow stripping trailing zeros.
        final BigDecimal price;
        try {
            price = rawPrice.setScale(2, RoundingMode.UNNECESSARY);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException(
                    "Price cannot be represented exactly with scale 2", ex);
        }

        if (price.signum() < 0 || price.precision() > 12) {
            throw new IllegalArgumentException("Price exceeds DECIMAL(12,2)");
        }
        if (description != null && description.length() > 500) {
            throw new IllegalArgumentException("Description is too long");
        }

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(INSERT)) {

            // Optional step: observation only, does not govern parameter binding.
            inspectParameterCountIfAvailable(statement);

            // Primary step: based on known schema and placeholder order.
            statement.setLong(1, id);
            statement.setString(2, name);
            statement.setBigDecimal(3, price);

            if (description == null) {
                statement.setNull(4, Types.VARCHAR);
            } else {
                statement.setString(4, description);
            }

            int affected = statement.executeUpdate();
            if (affected != 1) {
                throw new SQLException(
                        "Expected one inserted product, got " + affected);
            }
        }
    }

    private static void inspectParameterCountIfAvailable(
            PreparedStatement statement) {
        try {
            ParameterMetaData metadata = statement.getParameterMetaData();
            System.out.println("Driver reports parameter count: "
                    + metadata.getParameterCount());
        } catch (SQLException inspectionError) {
            // Metadata is for observation only. Do not mask executeUpdate errors.
            // Real apps should use a logger instead of System.err.
            System.err.println("Parameter metadata unavailable: "
                    + inspectionError.getClass().getSimpleName());
        }
    }
}
```

How to call:

```java
CatalogWriter writer = new CatalogWriter(dataSource);
writer.insert(
        501L,
        "Mechanical Keyboard",
        new BigDecimal("149.90"),
        null);
```

The example calls `inspectParameterCountIfAvailable` **to illustrate fallback capability**. In ordinary production code, the introspection step can be omitted entirely because all four placeholders are already known. If metadata is unsupported, the write method still binds all parameters and executes. Conversely, if `setLong`, `setNull`, or `executeUpdate` throws `SQLException`, the error **is still propagated to the caller**; never confuse ignoring an optional metadata error with ignoring a data-write error.

Additionally, printing only the exception class name rather than full SQL or user values helps limit data exposure in logs. When deeper diagnostics are needed, use controlled logging and avoid writing passwords, access keys, personal data, or secret values to messages.

### Why Not Automatically Pick a Setter from Metadata?

Suppose `getParameterType(3)` reports `Types.OTHER` or throws an exception. That **does not mean** the `list_price` column turned into another Java type or that you should call `setObject(3, price.toString())`. The application knows `list_price` is `DECIMAL(12,2)`, so it still uses `setBigDecimal(3, price)`. When `description` is `NULL`, the application knows the column is `VARCHAR`, so it calls `setNull(4, Types.VARCHAR)`.

`ParameterMetaData` can be used for **comparison, warnings, logging, and tooling checks**. It should not be the sole foundation for a data-type conversion mechanism in an application that already has a clear schema. For genuinely dynamic query platforms, define fallback rules, test drivers, and handle schema contracts carefully.

## 5. When Is It Hard for a Driver to Determine Parameter Types?

Not every `?` appears in a position where a SQL type can be clearly inferred. Consider these cases:

| Illustrative SQL | Potential Difficulty |
| --- | --- |
| `INSERT INTO t(amount) VALUES (?)` | Usually has context from column `amount`; support level still depends on DB/driver |
| `SELECT * FROM t WHERE id = ?` | Type can be inferred from `id`, though driver may not parse or query the DB |
| `SELECT ?` | Standalone marker with no target column to infer type from |
| `SELECT * FROM t WHERE ? IS NULL` | Expression provides no clear type for the marker; some DBs even reject preparing the statement without a type cast |
| `SELECT COALESCE(?, name) FROM t` | Function, expression, and DB coercion rules can make the parameter type ambiguous |
| `SELECT ? + ?` | Numeric types and result depend on DB type-inference rules |
| `CALL do_work(?, ?)` | Procedure signature, IN/OUT modes, call syntax, and inconsistent metadata support |

Some DBMSs allow adding an explicit `CAST` to resolve ambiguity, such as `CAST(? AS DECIMAL(12,2))`. Syntax and expression type inference must be tested on the real DBMS. This is a solution for the **SQL contract**, not a trick to force every driver to return full `ParameterMetaData`.

In particular, not every question mark in SQL text is a parameter marker. A `?` inside a **string literal** does not become a parameter:

```sql
SELECT product_name
FROM product_catalog
WHERE product_name = '?' OR product_id = ?;
```

Under standard SQL syntax, only the second `?` is a marker. However, some DBs have operators using `?` or custom syntax that require parsing according to the driver's own rules. Never count `?` characters with Java string operations to replace `getParameterCount()`; that fails to distinguish literals, comments, operators, or vendor syntax.

## 6. Lack of Support Is a Scenario to Plan For

`PreparedStatement.getParameterMetaData()` and methods on the returned object may throw `SQLFeatureNotSupportedException` or `SQLException` when the driver does not support it, cannot infer metadata, or encounters an error communicating with the DB. Some drivers only support counting markers without providing type/precision/nullable details.

| Situation | Interpretation | How to Handle |
| --- | --- | --- |
| `getParameterMetaData()` throws `SQLFeatureNotSupportedException` | Driver does not implement the requested feature | Skip optional metadata step; bind parameters per SQL contract |
| `getParameterCount()` works, type getters throw exceptions | Partial support | Use only verified properties; do not treat the rest as mandatory |
| `getParameterType` returns generic or vendor-specific type | Insufficient info to infer setter | Take type from schema/DDL or SQL statement contract |
| `isNullable` returns `parameterNullableUnknown` | Driver cannot determine nullability | Rely on schema and application rules |
| `getPrecision` or `getScale` reports `0` | May be inapplicable or lack detail in context | Do not deduce business precision from it |
| Metadata retrieval is slow despite simple SQL | May require extra round trips to ask the server | Measure; avoid calling per row when unnecessary |
| DB/driver upgrade changes metadata | Parsing and type description rules may have changed | Re-run integration tests and record versions |

**JDBC does not provide a standard `DatabaseMetaData.supportsParameterMetaData()` flag guaranteeing all methods are available.** Do not invoke an imagined method of that name. Test the specific calls you plan to use and handle `SQLException` appropriately. Other metadata flags such as `supportsBatchUpdates()` or `supportsStoredProcedures()` answer different questions and do not replace checking `ParameterMetaData`.

One way to check **individual attributes** in a diagnostic tool is to isolate each call, because the first getter succeeding does not guarantee the next getter will work:

```java
ParameterMetaData pm = statement.getParameterMetaData();
int count = pm.getParameterCount();

for (int index = 1; index <= count; index++) {
    try {
        System.out.println("#" + index + " type="
                + pm.getParameterType(index));
    } catch (SQLException typeError) {
        System.out.println("#" + index + " type unavailable");
    }

    try {
        System.out.println("#" + index + " nullability="
                + pm.isNullable(index));
    } catch (SQLException nullableError) {
        System.out.println("#" + index + " nullability unavailable");
    }
}
```

This is **driver investigation** logic. If `getParameterMetaData()` or `getParameterCount()` throws an exception, the enclosing block must handle that too; this snippet assumes the first two calls succeeded. Never install an introspection loop on every CRUD call just to emit identical metadata logs.

### Exceptions Must Be Distinguished by Purpose

- **Optional metadata error:** if it does not affect SQL correctness, it can be logged and execution can proceed using schema-determined setters.
- **Statement preparation or execution error:** must be propagated to the caller; never hide it under a "driver does not support metadata" label.
- **Parameter contract design error:** e.g., forgetting `setXxx` for a marker, wrong index order, or binding a price exceeding column size; fix the application or input data, never ignore it just because metadata seems imprecise.

## 7. Parameter Counts, Typed `NULL`, and `CallableStatement`

### Counting Markers Helps but Does Not Replace Contract Checks

Suppose an `INSERT` has four `?` markers. When the driver returns an accurate count, it can catch mismatches between SQL and parameter setup:

```java
ParameterMetaData pm = statement.getParameterMetaData();
int actualCount = pm.getParameterCount();

if (actualCount != 4) {
    throw new IllegalStateException(
            "Expected 4 SQL parameters, driver reported " + actualCount);
}
```

This check is only suitable **when the program requires it and driver accuracy has been verified**. If metadata is optional as in `CatalogWriter`, log a warning rather than rejecting a valid write just because the driver reports an unusual value. Even if the count of four markers is right, the method might still bind **the wrong type or wrong position**; `getParameterCount()` alone cannot verify all of that.

In dynamic queries constructed by a builder, a more reliable design is for the **builder to produce the SQL and the corresponding list of parameter values/types together**, then bind from that list. That way the application knows the parameter count from its own structure, while metadata acts as an optional cross-check where supported.

### Binding Typed `NULL`

Suppose `description` in SQL is `VARCHAR(500) NULL`:

```java
if (description == null) {
    statement.setNull(4, java.sql.Types.VARCHAR);
} else {
    statement.setString(4, description);
}
```

Do not pass `Types.NULL` as the column type simply because you are passing `null`. `Types.NULL` is merely the JDBC SQL type code for a `NULL` literal; many DBs need the **specific target column type** to handle markers. With untyped `setObject(index, null)`, inference behavior can be inconsistent, especially in ambiguous SQL expressions. Using the schema's target type improves portability.

### Stored Procedures with `IN`, `OUT`, `INOUT`

With a `CallableStatement`, the driver may advertise `getParameterMode(index)`. Nevertheless, procedure invocation logic should still derive from the known signature:

```java
// Suppose the stored procedure has IN BIGINT and OUT INTEGER.
try (CallableStatement call = connection.prepareCall(
        "{call get_product_status(?, ?)}")) {
    call.setLong(1, productId);
    call.registerOutParameter(2, java.sql.Types.INTEGER);
    call.execute();

    int status = call.getInt(2);
    if (call.wasNull()) {
        // Handle SQL NULL per OUT parameter contract.
    }
}
```

`get_product_status` is a hypothetical procedure illustrating the API, not part of the `product_catalog` DDL above. Do not rely on `ParameterMetaData.getParameterMode()` as the sole mechanism to decide `registerOutParameter`: metadata can return `parameterModeUnknown`, and OUT parameter delivery varies across DBMSs. If a procedure also returns multiple `ResultSet`s or update counts, process those results per the `CallableStatement` contract before expecting OUT parameters to be ready on all drivers.

## 8. Comparing `ParameterMetaData` Against the Actual Schema

An inspection tool can combine three different information sources:

```text
Application contract / migration
          |  Column type, nullable, precision, scale
          v
    PreparedStatement
          |  getParameterMetaData()
          v
    Driver metadata  ------>  Comparison report
          ^                         |
          |                         v
 Connection.getMetaData()    Verify via integration tests
          |
    DatabaseMetaData
          |  getColumns(...)
          v
    DB column info
```

`DatabaseMetaData.getColumns(catalog, schemaPattern, tableNamePattern, columnNamePattern)` returns a `ResultSet` containing column info such as `DATA_TYPE`, `TYPE_NAME`, `COLUMN_SIZE`, `DECIMAL_DIGITS`, and `NULLABLE`. This describes **table columns**; it is not identical to how the driver interprets markers inside a specific SQL expression. For example, two `?` markers compared with a `DECIMAL` column may sit inside operations whose intermediate types differ from storage types.

To compare, you need the schema/catalog name and DB case rules; they are not fully standardized across products. Use `try-with-resources` for the metadata `ResultSet` just as for normal query results.

Example retrieving column info (illustrating API usage only):

```java
var dbMeta = connection.getMetaData();

try (ResultSet columns = dbMeta.getColumns(
        connection.getCatalog(),
        null,
        "product_catalog",
        "list_price")) {

    while (columns.next()) {
        System.out.println("SQL type: " + columns.getInt("DATA_TYPE"));
        System.out.println("Type name: " + columns.getString("TYPE_NAME"));
        System.out.println("Column size: " + columns.getInt("COLUMN_SIZE"));
        System.out.println("Decimal digits: "
                + columns.getInt("DECIMAL_DIGITS"));
    }
}
```

In a real DB, `getColumns` may return no rows if the catalog, schema pattern, or table name does not match; adjust parameters according to how the DB stores identifiers. The example is not meant to "fetch default data regardless of DB"; it illustrates the **schema verification path** when cross-checking parameter metadata.

### `ResultSetMetaData` Reflects Output Only

```java
String query = "SELECT product_id, list_price FROM product_catalog "
        + "WHERE product_id = ?";

try (PreparedStatement statement = connection.prepareStatement(query)) {
    statement.setLong(1, 501L);

    try (ResultSet rs = statement.executeQuery()) {
        ResultSetMetaData resultMeta = rs.getMetaData();
        System.out.println(resultMeta.getColumnCount()); // Expected: 2.
    }

    ParameterMetaData parameterMeta = statement.getParameterMetaData();
    System.out.println(parameterMeta.getParameterCount()); // Expected: 1, if supported.
}
```

`ResultSetMetaData` does not tell you how to bind `?`, and `ParameterMetaData` does not tell you the row values of `SELECT`. The two APIs address opposite directions of a query. The snippet above illustrates metadata usage in a supporting environment; if the sole goal is reading data, calling `getParameterMetaData()` after execution is unnecessary.

## 9. Compatibility, Performance, and Security

### Do Not Assume Metadata Is Free

To return marker type info, the driver may need to parse the SQL or send a metadata request to the server. This can add latency, especially when an application prepares many distinct SQL statements or creates many statements per request. When optimizing CRUD hot paths, **measure actual timings** before calling `getParameterMetaData()` in the hot path.

If schemas and SQL statements are static, data access code usually already knows the placeholder count and parameter types. In that case, `getParameterMetaData()` fits **diagnostics, compatibility checks, and developer tooling** better. When building a genuinely dynamic query engine, metadata can be cached by SQL statement/schema version where proven safe, while handling schema, driver, and connection config changes.

### Metadata Does Not Replace Parameterized SQL

Suppose code wants to change the column name from `product_name` to `description`. A `?` placeholder represents a **value**, not a table/column name or arbitrary SQL syntax:

```java
// RIGHT: fixed SQL, user-supplied value bound via setter.
String sql = "SELECT product_id FROM product_catalog WHERE product_name = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, userInput);
    try (ResultSet rs = statement.executeQuery()) {
        // Read result rows.
    }
}
```

`ParameterMetaData` does not inspect for SQL injection, perform escaping, or make concatenating values into SQL safe. Continue using `PreparedStatement` and `setXxx`. If the application selects column names dynamically, use an **application-controlled allowlist**; never pass an arbitrary user-supplied column string into the SQL structure.

### Do Not Treat Metadata as an Input Validation Tool

Even if the driver reports parameter 2 is `DECIMAL(12,2)`, that does not explain **monetary rounding rules**, valid ranges, or non-negativity requirements on products. For instance, `DECIMAL(12,2)` allows negative numbers at the SQL type level, while `CHECK (list_price >= 0)` rejects negative prices. Business rules must be checked in Java and enforced via DB constraints.

Similarly, marker `isNullable` does not replace column `NOT NULL`. `getParameterClassName` does not guarantee a given Java class converts cleanly in every environment. For dates/times, JSON, arrays, UUIDs, or DB-specific types, always test actual **JDBC getter/setter + driver** combinations rather than relying only on type names in metadata.

## 10. Testing Support Against the Target Driver

A practical test matrix should cover both SQL statements with easy type inference and difficult ones, comparing results on the exact deployment DB/driver:

| Case | How to Test | What to Verify |
| --- | --- | --- |
| Four-parameter `INSERT` | `getParameterCount()` on sample SQL | Does the driver return `4`? |
| `UPDATE` SQL with `DECIMAL(12,2)` | Read `getParameterType/Precision/Scale` | Reported accurately, generically, or unsupported? |
| Marker bound to `NOT NULL` column | Call `isNullable(index)` | Returns `parameterNoNulls` or `parameterNullableUnknown`? |
| Marker in `WHERE ? IS NULL` | Prepare statement and inspect metadata | Does the DB accept the SQL and infer a type? |
| `SELECT ?` statement | Inspect marker type | Is `CAST` needed to establish type? |
| Partial metadata support | Try each getter of `ParameterMetaData` | Which getters throw `SQLException` or `SQLFeatureNotSupportedException`? |
| Without metadata | Bind values with `setXxx`, `executeUpdate` | CRUD still succeeds per known schema |
| `description = null` | `setNull(4, Types.VARCHAR)` | Can a row be inserted and `NULL` read back properly? |
| Price exceeding scale or precision | Validate in Java/DB before and during write | Rejected per business contract? |
| Driver version upgrade | Re-run the same SQL test suite | How does metadata or prepare/execute behavior change? |

When running tests, record DBMS name/version, JDBC driver name/version, and each getter's status. Do not only assert **no exception thrown**: a driver can return `UNKNOWN`, `0`, or generic types and still be completely valid under limited metadata support.

Errors to distinguish in test reports:

- **`SQLFeatureNotSupportedException`**: the requested feature or call is not implemented by the driver.
- **Other `SQLException` when reading metadata**: may stem from invalid SQL, connection, permissions, server, or driver-specific limits; preserve SQLState/error code for diagnosis.
- **`SQLException` during `setXxx` or `executeUpdate()`**: data execution error; cannot be attributed solely to unsupported metadata.
- **Deviation from schema**: may stem from SQL expressions, DB type inference, or how the driver represents types; investigate before applying auto-fix logic.

To keep tests meaningful, combine **integration tests on a real DB** with unit tests for Java data validation. Mocking `ParameterMetaData` can test exception-handling branches, but cannot prove how the real driver infers parameter types.

## 11. Common Design Mistakes

| Practice | Why It Is Problematic? | How to Fix |
| --- | --- | --- |
| Indexing `getParameterType(0)` | JDBC parameters are 1-based | Iterate from `1` to `getParameterCount()` |
| Counting `?` in string to count markers | Ignores literals, comments, or vendor operators | Rely on SQL builder or verified `getParameterCount` |
| Assuming all getters work because `getParameterMetaData` works | Drivers can support metadata partially | Guard each needed attribute and handle errors |
| Always choosing setters from `getParameterTypeName` | Vendor-specific or undetermined types | Base on schema, DDL, and contract `setXxx` |
| Treating `parameterNullableUnknown` as nullable | "Unknown" differs from "allows NULL" | Check column constraints and input rules |
| Treating `scale = 0` as meaning integer column | `0` may mean inapplicable or lack detail | Check schema and actual data types |
| Using `setObject(index, null)` for all types | Some DBs need target SQL type to infer `NULL` | Use `setNull(index, Types.X)` per schema |
| Running introspection on every CRUD request | Adds overhead and sometimes extra round trips | Use only for diagnostics or after benchmarking |
| Swallowing all `SQLException`s assuming they are metadata errors | Can hide real SQL execution failures | Fall back only for optional metadata steps; preserve write errors |
| Trusting `getParameterMode` to auto-discover all OUT parameters | Procedure/driver may omit modes | Use explicit procedure signatures and `registerOutParameter` |
| Using metadata to check SQL injection safety | Metadata does not parameterize data | Keep using placeholders and setters |

## 12. Self-Check Exercises

**Exercise 1 — Counting parameters.** Given the query:

```sql
SELECT product_id, product_name
FROM product_catalog
WHERE list_price >= ? AND product_name = ?;
```

What is `ParameterMetaData.getParameterCount()` expected to return? What is `ResultSetMetaData.getColumnCount()` expected to return?

**Answer:** There are two parameter markers and two result columns. The two numbers being equal here **is merely a coincidence**; they describe two different data directions.

**Exercise 2 — Do not infer from metadata.** The driver returns `parameterNullableUnknown` for `product_name`'s marker, while the schema declares `product_name VARCHAR(120) NOT NULL`. May the application insert `NULL` because metadata did not forbid it?

**Answer:** No. `UNKNOWN` does not permit bypassing a `NOT NULL` constraint; rely on the schema and input validation.

**Exercise 3 — Support limits.** `getParameterMetaData()` succeeds and `getParameterCount()` returns `4`, but `getParameterType(3)` throws `SQLFeatureNotSupportedException`. Must the `INSERT` statement be aborted if price is already known to be `DECIMAL(12,2)`?

**Answer:** No, if metadata is only for observation and the application already has the right type contract. Use `setBigDecimal(3, price)` and execute; errors during the write step must still be handled normally.

**Exercise 4 — Precision and scale.** Why is `getScale(3) == 0` insufficient to conclude that the price column has no two decimal places?

**Answer:** That is **parameter** metadata, which may be inapplicable or incomplete. Cross-check the `DECIMAL(12,2)` schema and verify on the DB/driver.

**Exercise 5 — Typed `NULL`.** `description` is `VARCHAR(500) NULL`. When the Java value is `null`, should you call `setNull(4, Types.VARCHAR)` or read `getParameterClassName(4)` and dynamically pick another type?

**Answer:** Call `setNull(4, Types.VARCHAR)` per the schema. Metadata is not the type decision source when the SQL contract is clear.

**Exercise 6 — Testing drivers.** A framework dynamically builds `INSERT` statements and wants to use metadata to check every parameter. Describe how it should behave if driver A returns full types, driver B returns only counts, and driver C throws an exception on `getParameterMetaData()`.

**Hint:** Have the SQL builder track the known list of types/values, use metadata as an optional check while reporting support level. Do not break schema-based parameter binding on drivers B/C; test thoroughly and never suppress execution errors.

**Exercise 7 — `CallableStatement`.** Why is `getParameterMode(2) == parameterModeUnknown` insufficient to conclude parameter 2 cannot be `OUT`?

**Answer:** `UNKNOWN` only tells you metadata could not determine the mode. Rely on the procedure signature and call `registerOutParameter` when the parameter is actually OUT.

## Summary

`ParameterMetaData` in JDBC lets you inspect the **count, type, precision, scale, nullability, and mode** of `?` markers on a `PreparedStatement` or `CallableStatement`. Use **1-based** parameter indexes, understand unknown values, and remember `getParameterMetaData()` may be only partially supported by drivers. For standard CRUD, the source of truth for data types and constraints remains the **schema, SQL statements, and application rules**; continue binding values with `setXxx` and managing `Connection`/`SQLException` properly. Use metadata for exploration, cross-checks, and dynamic tooling when genuinely needed, and verify the getters you depend on against the exact deployed DBMS and JDBC driver.
