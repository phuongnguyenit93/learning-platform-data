# Reading Advertised Data Types and Limits in JDBC

In the **Metadata** chapter, a JDBC application needs not only to read table data, but also to know **which SQL types the database accepts, what type a column currently has, and what limits the DBMS advertises**. This information is useful when building admin tools, dynamic data importers, schema validators, form generators, multi-DBMS compatibility test suites, or evaluating a driver's capabilities.

JDBC provides standard APIs for Java to access relational databases via drivers and `DataSource`. Beyond `PreparedStatement`, `ResultSet`, and CRUD operations, two metadata groups are especially important:

- **`DatabaseMetaData`**: describes capabilities, SQL data types, table/column structures, and limits advertised by the DBMS/driver.
- **`ResultSetMetaData`**: describes the columns of **a specific query result**, including column labels and types of expressions in `SELECT`.

This lesson focuses on reading and **interpreting** that information accurately. Metadata is information provided by the driver/DBMS at query time; it is **not an absolute guarantee** that every configuration, table, privilege set, or query shares the exact same limits.

## 1. Choosing the Right Metadata Source

Different questions require different APIs:

| What You Want to Know | Appropriate API | Example |
| --- | --- | --- |
| Which SQL types does the DBMS/driver advertise? | `DatabaseMetaData.getTypeInfo()` | Are types named `DECIMAL`, `VARCHAR`, and their corresponding JDBC codes present? |
| What are the actual type, length, and nullability of a table column? | `DatabaseMetaData.getColumns(...)` | Is `catalog_items.title` `VARCHAR(120) NOT NULL`? |
| What types and labels do the columns of a `SELECT` result have? | `ResultSet.getMetaData()` | What column label and type does `SELECT price * quantity AS total` return? |
| What limits does the DBMS/driver advertise for table name length or column count? | `DatabaseMetaData.getMax...()` methods | What is the maximum number of columns in a table? |
| Does the DBMS support a particular feature? | `supports...()` methods | Are transactions, batching, or savepoints supported? |
| How does the driver describe the `?` parameters of a SQL statement? | `PreparedStatement.getParameterMetaData()` | What JDBC type does the first parameter have? |

**Do not substitute one source for another.** `getTypeInfo()` lists **SQL types the system claims to support**, but does not tell you how many characters column `title` is declared with. `getColumns()` describes **table columns**, but does not accurately describe the type of a computed expression `price * quantity` in a `SELECT` result. For query expressions, use `ResultSetMetaData`.

`ParameterMetaData` is a supplementary API, but the level of support and accuracy of `?` parameter info depends on the driver and query syntax; do not use it as the sole source for validating input data.

## 2. Obtaining `DatabaseMetaData` from a `Connection`

Starter pattern:

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

public final class MetadataIntro {
    public static void inspect(DataSource dataSource) throws SQLException {
        try (Connection conn = dataSource.getConnection()) {
            DatabaseMetaData meta = conn.getMetaData();

            System.out.println("DBMS: " + meta.getDatabaseProductName());
            System.out.println("DBMS version: " + meta.getDatabaseProductVersion());
            System.out.println("Driver: " + meta.getDriverName());
            System.out.println("Driver version: " + meta.getDriverVersion());

            System.out.println("Supports transactions: "
                + meta.supportsTransactions());
            System.out.println("Supports batch updates: "
                + meta.supportsBatchUpdates());
        }
    }
}
~~~

`Connection.getMetaData()` returns metadata tied to the **current connection**. Several properties reflect the server environment, driver, and connection configuration; therefore, two driver versions or two servers can return different results.

Use `try-with-resources` to close/return the connection promptly. Metadata methods can query system catalogs and incur I/O, so do not call them thousands of times per record. For schema discovery tools, metadata can be cached per **specific DBMS, schema, version, and refresh point**, invalidating the cache whenever table structures change.

> Many metadata calls are read-only and do not require a data-modifying transaction. However, catalog visibility still depends on access privileges, DBMS consistency, and driver behavior. There is no need to disable auto-commit just to run a few metadata calls.

## 3. Reading the Data Type List via `getTypeInfo()`

`DatabaseMetaData.getTypeInfo()` returns a `ResultSet`. Each row describes **one SQL type** advertised by the driver/DBMS. Commonly used columns include:

| Field Name in `ResultSet` | Meaning |
| --- | --- |
| `TYPE_NAME` | SQL type name advertised by DBMS/driver, e.g., `VARCHAR`, `DECIMAL`, `TIMESTAMP` |
| `DATA_TYPE` | JDBC type code, typically a constant from `java.sql.Types` |
| `PRECISION` | Maximum precision or size advertised by the driver; specific interpretation depends on the type family |
| `LITERAL_PREFIX`, `LITERAL_SUFFIX` | Characters surrounding SQL literals if any, such as quotes |
| `CREATE_PARAMS` | Parameters declared when creating the type, e.g., `length` or `precision,scale` |
| `NULLABLE` | Whether the type allows `NULL` per metadata |
| `CASE_SENSITIVE` | Whether the type is case-sensitive in comparisons |
| `SEARCHABLE` | Level of support for using the type in search conditions |
| `UNSIGNED_ATTRIBUTE` | Whether it is an unsigned type; value may be undetermined |
| `FIXED_PREC_SCALE` | Whether the type has fixed decimal digits, per metadata definition |
| `AUTO_INCREMENT` | Whether the type can be used for auto-increment columns |
| `MINIMUM_SCALE`, `MAXIMUM_SCALE` | Advertised scale range for the type |
| `NUM_PREC_RADIX` | Radix of the precision value, commonly 10 or 2 |

### Example: Printing Advertised Data Types

~~~java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;

static void listSupportedTypes(Connection conn) throws SQLException {
    DatabaseMetaData meta = conn.getMetaData();

    try (ResultSet rs = meta.getTypeInfo()) {
        while (rs.next()) {
            String typeName = rs.getString("TYPE_NAME");
            int jdbcType = rs.getInt("DATA_TYPE");
            String createParams = rs.getString("CREATE_PARAMS");

            int precision = rs.getInt("PRECISION");
            String precisionText = rs.wasNull()
                ? "not advertised" : Integer.toString(precision);

            int nullableFlag = rs.getInt("NULLABLE");
            String nullable = switch (nullableFlag) {
                case DatabaseMetaData.typeNoNulls -> "NO";
                case DatabaseMetaData.typeNullable -> "YES";
                default -> "UNKNOWN";
            };

            System.out.printf(
                "%s | JDBC=%d | precision=%s | params=%s | nullable=%s%n",
                typeName, jdbcType, precisionText,
                createParams, nullable
            );
        }
    }
}
~~~

The `ResultSet` returned from metadata is also a JDBC resource that must be closed. Field names like `TYPE_NAME` and `DATA_TYPE` are standardized column names for `getTypeInfo()` results, **not column names of a business table**.

### Values That Can Be SQL `NULL`

Some metadata fields lack a concrete value. With `ResultSet.getInt(...)`, SQL `NULL` is converted to `0`, so call `wasNull()` immediately after reading the value to distinguish them. With `getBoolean(...)`, SQL `NULL` can be returned as `false` and must likewise be checked with `wasNull()`.

Example:

~~~java
boolean unsigned = rs.getBoolean("UNSIGNED_ATTRIBUTE");
String unsignedText = rs.wasNull()
    ? "UNKNOWN"
    : Boolean.toString(unsigned);
~~~

Do not display `UNKNOWN` as `NO`: "no information" does not mean "definitely unsupported".

### `getTypeInfo()` Is Not a Table Creation Statement

For instance, metadata may show `DECIMAL` with `CREATE_PARAMS = "precision,scale"`. That suggests you might declare a type like:

~~~sql
unit_price DECIMAL(12, 2)
~~~

However:

- `TYPE_NAME` may be a **DBMS-specific name**, an alias, or a type with special behavior.
- A driver advertising a type **does not confirm** that every `CREATE TABLE` variant is valid for any precision/scale.
- Each DBMS may support different value limits, scales, collations, unsigned attributes, or auto-increment behavior.
- A data type may only be available in a specific version or when a particular extension/feature is enabled.

When generating DDL, verify the target DBMS's rules and never concatenate arbitrary user-provided type names into SQL.

## 4. Reading Real Column Types and Properties with `getColumns()`

Given the illustrative table:

~~~sql
CREATE TABLE catalog_items (
    id BIGINT PRIMARY KEY,
    title VARCHAR(120) NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL,
    note VARCHAR(500)
);
~~~

Depending on the DBMS, `getColumns(...)` may return metadata with equivalent values such as:

| Column | Declared SQL Type | Expected `COLUMN_SIZE` | `DECIMAL_DIGITS` | Nullable |
| --- | --- | ---: | ---: | --- |
| `id` | `BIGINT` | Depends on how driver describes precision | Usually 0 | NO |
| `title` | `VARCHAR(120)` | 120 characters | Usually not applicable | NO |
| `unit_price` | `DECIMAL(12,2)` | 12 precision digits | 2 scale digits | NO |
| `note` | `VARCHAR(500)` | 500 characters | Usually not applicable | YES |

The table illustrates field meanings; **it does not claim every driver outputs identical values**, especially for not-applicable/unknown values, numeric types, and DBMS-specific types.

### Parameters of `getColumns()`

~~~java
ResultSet columns = meta.getColumns(
    catalog,           // catalog, null means no filter
    schemaPattern,     // schema pattern
    tableNamePattern,  // table name pattern
    columnNamePattern  // column name pattern
);
~~~

`schemaPattern`, `tableNamePattern`, and `columnNamePattern` are **search patterns**, not merely exact name strings. Typically:

- `%` represents zero or more characters.
- `_` represents a single character.
- Use `DatabaseMetaData.getSearchStringEscape()` to escape both wildcards when they are **part of a real name**.
- Catalog/schema and identifier case-folding rules vary by DBMS.
- `null` for a qualifying filter parameter means "do not use this criterion to narrow results" per the JDBC contract.

If a table is named `order_items`, passing this string directly as a pattern can match other names because the underscore `_` is a wildcard. Escape it or verify the exact `TABLE_NAME` in the returned data.

### Column Metadata Fields to Know

| Field Name | Meaning |
| --- | --- |
| `TABLE_CAT`, `TABLE_SCHEM`, `TABLE_NAME`, `COLUMN_NAME` | Table/column identifiers |
| `DATA_TYPE` | JDBC type as a `java.sql.Types` integer code |
| `TYPE_NAME` | DBMS SQL type name |
| `COLUMN_SIZE` | Length/precision by type family; typically character count for string types, precision for numeric types |
| `DECIMAL_DIGITS` | Number of fractional digits or scale for applicable types |
| `NUM_PREC_RADIX` | Precision radix for numeric types |
| `NULLABLE`, `IS_NULLABLE` | `NULL` allowance: numeric code and string form |
| `COLUMN_DEF` | Default value if advertised; SQL `NULL` may mean no info available |
| `CHAR_OCTET_LENGTH` | Maximum length in **bytes** for character types, when available |
| `ORDINAL_POSITION` | Column position in the table, starting at 1 |
| `IS_AUTOINCREMENT` | Whether the column is auto-increment per metadata; may be `YES`, `NO`, or unknown |
| `IS_GENERATEDCOLUMN` | Whether the column is computed/generated per metadata; may be unknown |
| `REMARKS` | Description/comment if advertised by the driver |

**Do not confuse `COLUMN_SIZE` and `CHAR_OCTET_LENGTH`.** With Unicode strings, maximum character count and maximum storage byte count can differ. `VARCHAR(120)` is not a promise that every 120-character Unicode string fits in 120 bytes. When checking storage or transmission limits, combine encoding, collation, column type, and DBMS rules.

With `DECIMAL(12,2)`, precision 12 means total significant digits and scale 2 relates to fractional digits; it does **not** mean 12 bytes of storage. Temporal, binary, or LOB type families require interpreting `COLUMN_SIZE` according to driver/DBMS rules.

### Java Example Reading Table Columns

~~~java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;

static void inspectTable(
        Connection conn, String schema, String table
) throws SQLException {
    DatabaseMetaData meta = conn.getMetaData();

    // Escape wildcards when schema/table names contain % or _.
    String escape = meta.getSearchStringEscape();
    String schemaPattern = schema == null
        ? null : asLiteralPattern(schema, escape);
    String tablePattern = asLiteralPattern(table, escape);

    try (ResultSet rs = meta.getColumns(
            null, schemaPattern, tablePattern, "%")) {

        while (rs.next()) {
            String actualTable = rs.getString("TABLE_NAME");
            if (!table.equalsIgnoreCase(actualTable)) {
                // Guard in case the driver does not escape patterns as expected.
                continue;
            }

            String column = rs.getString("COLUMN_NAME");
            int jdbcType = rs.getInt("DATA_TYPE");
            String sqlType = rs.getString("TYPE_NAME");

            int sizeValue = rs.getInt("COLUMN_SIZE");
            String size = rs.wasNull()
                ? "UNKNOWN" : Integer.toString(sizeValue);

            int scaleValue = rs.getInt("DECIMAL_DIGITS");
            String scale = rs.wasNull()
                ? "N/A" : Integer.toString(scaleValue);

            int nullable = rs.getInt("NULLABLE");
            String nullableText = switch (nullable) {
                case DatabaseMetaData.columnNoNulls -> "NO";
                case DatabaseMetaData.columnNullable -> "YES";
                default -> "UNKNOWN";
            };

            System.out.printf(
                "%s | JDBC=%d | SQL=%s | size=%s | scale=%s | nullable=%s%n",
                column, jdbcType, sqlType, size, scale, nullableText
            );
        }
    }
}

static String asLiteralPattern(String identifier, String escape) {
    if (identifier == null) {
        throw new IllegalArgumentException("Name must not be null");
    }
    if (escape == null || escape.isEmpty()) {
        // If driver advertises no escape, verify results
        // against the actual identifier after querying metadata.
        return identifier;
    }
    return identifier
        .replace(escape, escape + escape)
        .replace("%", escape + "%")
        .replace("_", escape + "_");
}
~~~

Usage example:

~~~java
try (Connection conn = dataSource.getConnection()) {
    inspectTable(conn, "public", "catalog_items");
}
~~~

`public` is an example schema in PostgreSQL; it is **not** the default schema name in every DBMS. If the DBMS does not use schemas this way, pass `null` or choose the appropriate catalog/schema.

In practice, also keep in mind:

1. If the driver returns case-normalized identifiers, metadata lookups may require the name **as stored in the catalog**; you can check `storesUpperCaseIdentifiers()`, `storesLowerCaseIdentifiers()`, or inspect `getTables(...)` when designing portable tools.
2. `equalsIgnoreCase` above only illustrates avoiding false table matches caused by wildcards; it is **not a standard identifier comparator for every DBMS**, especially for case-sensitive quoted names. Production tools should compare according to the DBMS's identifier rules.
3. Access privileges can restrict which schemas or tables are visible; an empty result **does not always prove a table does not exist**.
4. Metadata can be altered by running migrations; do not assume the schema stays immutable across long-lived caches.

## 5. `java.sql.Types` and DBMS SQL Type Names

The `DATA_TYPE` field typically holds a **JDBC code**, for example:

| Logical Type | Typical JDBC Code | Notes |
| --- | --- | --- |
| Short string | `Types.VARCHAR`, `Types.NVARCHAR` | Encoding/collation and exact limits vary by DBMS |
| Integer | `Types.INTEGER`, `Types.BIGINT` | Value range and unsigned support may differ |
| Decimal | `Types.DECIMAL`, `Types.NUMERIC` | Pay attention to precision/scale |
| Binary | `Types.VARBINARY`, `Types.BLOB` | Byte limits and streaming mechanisms |
| Date | `Types.DATE` | Typically calendar date, not synonymous with timestamp |
| Time | `Types.TIME`, `Types.TIME_WITH_TIMEZONE` | Timezone type support depends on DBMS/driver |
| Timestamp | `Types.TIMESTAMP`, `Types.TIMESTAMP_WITH_TIMEZONE` | Choose Java time APIs with matching semantics |
| Boolean | `Types.BOOLEAN`, `Types.BIT` | Some DBMSs map via other types |
| Extended types | `Types.OTHER` | Usually requires reading `TYPE_NAME` and driver docs |

You can map codes to names for logging or deciding how to bind values:

~~~java
import java.sql.Types;

static String jdbcTypeName(int type) {
    return switch (type) {
        case Types.VARCHAR -> "VARCHAR";
        case Types.NVARCHAR -> "NVARCHAR";
        case Types.INTEGER -> "INTEGER";
        case Types.BIGINT -> "BIGINT";
        case Types.DECIMAL -> "DECIMAL";
        case Types.NUMERIC -> "NUMERIC";
        case Types.DATE -> "DATE";
        case Types.TIMESTAMP -> "TIMESTAMP";
        case Types.TIMESTAMP_WITH_TIMEZONE -> "TIMESTAMP_WITH_TIMEZONE";
        case Types.OTHER -> "OTHER / DBMS-specific";
        default -> "JDBC type code " + type;
    };
}
~~~

**`DATA_TYPE` does not contain declared length.** Two columns `VARCHAR(50)` and `VARCHAR(500)` can share the same code `Types.VARCHAR`; to tell them apart, read `COLUMN_SIZE` from column metadata.

**`TYPE_NAME` is not a Java type.** One SQL type name can map to different Java object types depending on the driver, configuration, and retrieval method. For temporal data, you might use `ResultSet.getObject(index, LocalDate.class)` or `LocalDateTime.class` when supported by the driver; inspect the actual SQL type and timezone semantics before choosing.

## 6. Reading Query Result Metadata with `ResultSetMetaData`

`DatabaseMetaData.getColumns(...)` describes table structure, whereas `ResultSetMetaData` describes **the columns actually returned by a SELECT query**. It is useful when:

- Building a dynamic result table viewer.
- Handling SQL queries with aliases, joins, or computed expressions.
- Generating schemas for data export formats.
- Inspecting column types before calling `ResultSet.getObject(...)`.

Example using the `catalog_items` table above:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;

static void inspectQuery(Connection conn) throws SQLException {
    String sql = """
        SELECT id, title AS item_name,
               unit_price, unit_price * 2 AS double_price
        FROM catalog_items
        WHERE id = ?
        """;

    try (PreparedStatement ps = conn.prepareStatement(sql)) {
        ps.setLong(1, -1L);

        try (ResultSet rs = ps.executeQuery()) {
            ResultSetMetaData columns = rs.getMetaData();

            for (int i = 1; i <= columns.getColumnCount(); i++) {
                System.out.printf(
                    "%d | label=%s | name=%s | JDBC=%d | SQL=%s"
                    + " | precision=%d | scale=%d | Java=%s%n",
                    i,
                    columns.getColumnLabel(i),
                    columns.getColumnName(i),
                    columns.getColumnType(i),
                    columns.getColumnTypeName(i),
                    columns.getPrecision(i),
                    columns.getScale(i),
                    columns.getColumnClassName(i)
                );
            }
        }
    }
}
~~~

In the example above, `id = -1` may match no records, yet metadata still describes **the columns of the query result**, without requiring a real data row to be read.

Points to remember:

- **`ResultSetMetaData` column indexes start at 1**, not 0.
- `getColumnLabel(i)` is the display label, typically reflecting aliases like `item_name` or `double_price`. `getColumnName(i)` is the column name per metadata; for expressions, return values vary by driver.
- `getColumnType(i)` returns the JDBC type code, while `getColumnTypeName(i)` returns the SQL type name advertised by the driver.
- `getPrecision(i)` and `getScale(i)` must be interpreted according to the data type; they do not mean the same thing for all types.
- `getColumnClassName(i)` is the Java class name used when fetching the value via `getObject(i)` under the driver's mapping; it **does not guarantee** the same type as a targeted `getObject(i, SomeClass.class)` call.
- `isNullable(i)` returns `columnNoNulls`, `columnNullable`, or `columnNullableUnknown`. For computed expressions, JDBC may be unable to determine `NULL` allowance with certainty.

If an exporter uses `getColumnLabel(i)` as JSON/CSV column names, handle duplicate aliases and format consistently; do not assume labels are unique.

## 7. Reading Limits via `DatabaseMetaData.getMax...()`

In addition to data types, `DatabaseMetaData` has many methods reporting **limits advertised by the DBMS/driver**.

| API | Advertised Information | Commonly Used By Apps To |
| --- | --- | --- |
| `getMaxColumnNameLength()` | Maximum column name length | Warn when generating column names from schemas |
| `getMaxTableNameLength()` | Maximum table name length | Validate auto-generated names |
| `getMaxColumnsInTable()` | Maximum columns in a table | Check table generator limits |
| `getMaxColumnsInSelect()` | Maximum columns in a SELECT list | Optimize query builders |
| `getMaxColumnsInIndex()` | Maximum columns in an index | Check multi-column index designs |
| `getMaxTablesInSelect()` | Maximum tables participating in a SELECT | Warn on very large join queries |
| `getMaxStatementLength()` | Maximum SQL statement length, typically in characters per JDBC contract | Assess overly long dynamic SQL generation |
| `getMaxCharLiteralLength()` | Maximum character literal length | Avoid generating overly long literals in SQL |
| `getMaxBinaryLiteralLength()` | Maximum binary literal length | Warn against embedding raw binary directly in SQL |
| `getMaxRowSize()` | Maximum row size advertised by DBMS, in bytes | Evaluate wide row designs |
| `doesMaxRowSizeIncludeBlobs()` | Rule for counting BLOBs in the reported row size | Interpret `getMaxRowSize()` |
| `getMaxConnections()` | Maximum active connections as advertised | Perform preliminary resource planning |
| `getMaxStatements()` | Maximum statements open concurrently as advertised | Observe statement resource limits |

### Example: Reading and Presenting Limits

~~~java
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

static void printLimits(DatabaseMetaData meta) throws SQLException {
    printLimit("Column name", meta.getMaxColumnNameLength());
    printLimit("Table name", meta.getMaxTableNameLength());
    printLimit("Columns in table", meta.getMaxColumnsInTable());
    printLimit("Columns in SELECT", meta.getMaxColumnsInSelect());
    printLimit("Tables in SELECT", meta.getMaxTablesInSelect());
    printLimit("SQL statement length", meta.getMaxStatementLength());
    printLimit("Connections", meta.getMaxConnections());
    printLimit("Open statements", meta.getMaxStatements());
    printLimit("Row size (bytes)", meta.getMaxRowSize());

    System.out.println(
        "Max row size includes BLOBs: "
        + meta.doesMaxRowSizeIncludeBlobs()
    );
}

static void printLimit(String label, int value) {
    // Per the contract of many getMax... APIs:
    // 0 means unlimited or unknown.
    String text = value == 0
        ? "unlimited or unknown"
        : Integer.toString(value);
    System.out.printf("%s: %s%n", label, text);
}
~~~

### Why `0` Does Not Mean a Limit of Zero

For many `DatabaseMetaData.getMax...()` methods, a value of **0** means **no advertised limit or the limit is unknown**. Therefore:

~~~text
getMaxColumnsInTable() = 0

WRONG: "No columns may be created at all."
RIGHT: "Metadata does not specify a positive concrete limit;
        it may be unlimited or unknown."
~~~

Do not write conditions such as `if (columnCount > maxColumns)` when `maxColumns == 0`; it could reject every valid case. Treat `0` as **insufficient information to enforce a threshold**.

When metadata returns a positive value, that still does not guarantee a table right at that threshold can be created: further constraints may come from column types, data size, encoding, row format, indexes, server configuration, privileges, or resource limits.

### Units and Semantics Matter Greatly

- **Identifier** length is not always measured by the DBMS the same way as display string length; Unicode or special character handling can differ.
- `getMaxRowSize()` is measured in bytes in the JDBC contract, but you must check rules for BLOBs/LOBs and the DBMS's storage layout.
- `getMaxStatementLength()` is the advertised limit on SQL statement length, **not** a formula for optimal batch size.
- `getMaxConnections()` is not the number of connections currently free in the pool, nor does it guarantee the application can open that many under the current server configuration.
- `getMaxStatements()` does not mean the number of `PreparedStatement`s cached automatically or the number of queries in one transaction.
- `getMaxCharLiteralLength()` describes literals **embedded in SQL**; with `PreparedStatement`, values passed via parameters can have separate transport limits and SQL types.

Treat limit metadata as **planning signals or warnings**, then verify against documentation, actual configuration, and controlled testing on the target DBMS.

## 8. Asking About Capability Support Can Matter More Than Numeric Limits

If an application needs transactions, batching, or savepoints, check capability support first:

~~~java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

static void printCapabilities(Connection conn) throws SQLException {
    DatabaseMetaData meta = conn.getMetaData();

    System.out.println("Transactions: "
        + meta.supportsTransactions());

    System.out.println("Batch updates: "
        + meta.supportsBatchUpdates());

    System.out.println("Savepoints: "
        + meta.supportsSavepoints());

    System.out.println("Serializable: "
        + meta.supportsTransactionIsolationLevel(
            Connection.TRANSACTION_SERIALIZABLE
        ));

    System.out.println("Forward-only ResultSet: "
        + meta.supportsResultSetType(
            java.sql.ResultSet.TYPE_FORWARD_ONLY
        ));
}
~~~

`supports...()` methods describe **advertised capabilities**, not guarantees that every table or specific SQL statement supports the feature. For example:

- The DBMS/driver reports transaction support, yet a table using a storage engine without rollback support may not roll back as expected.
- The DBMS reports batch support, yet optimization level or generated-key retrieval during batches can vary.
- `supportsSavepoints()` does not tell you **every kind of error** can recover to a savepoint; deadlocks can cause the DBMS to abort the entire transaction.
- A driver reports `TRANSACTION_SERIALIZABLE` support, yet actual implementation and conflict behavior can differ from another DBMS.

Also avoid changing the isolation level or auto-commit in the middle of an active transaction just to "probe" a feature, as that can alter transaction boundaries.

## 9. Practical Application: Schema Validation for Dynamic Data Imports

Suppose an application receives a CSV file with three columns:

~~~text
title,unit_price,note
Keyboard,890000.00,Wired edition
Mouse,240000.00,
~~~

Requirement: import into table `catalog_items` without exceeding type limits or violating `NOT NULL`.

A sound workflow:

1. **Discover schema** via `getColumns(...)`, reading `COLUMN_NAME`, `DATA_TYPE`, `TYPE_NAME`, `COLUMN_SIZE`, `DECIMAL_DIGITS`, `NULLABLE`.
2. **Map CSV columns** to an allowlist of importable column names; never take arbitrary user-supplied column names and concatenate them directly into SQL.
3. **Pre-validate** required inputs: `title` is non-empty, `unit_price` is a valid decimal number, `note` may be `NULL`.
4. **Measure length according to column semantics** and appropriate encoding/DBMS rules. Do not assume Java `String.length()` equals visible user characters or storage bytes.
5. **Parameterize** values using `PreparedStatement`, e.g., `setString`, `setBigDecimal`, `setNull` with the matching `java.sql.Types`.
6. **Execute within a transaction** per business requirements; use `executeBatch()` if needed, but verify update counts and roll back on mandatory errors.
7. **Let the DBMS enforce final constraints**. Metadata and Java validation provide clear error reporting, but do not replace `NOT NULL`, `CHECK`, `UNIQUE`, foreign keys, or server-side checks.

Value-binding example:

~~~java
import java.math.BigDecimal;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;

static void bindCatalogItem(
        PreparedStatement ps,
        long id,
        String title,
        BigDecimal unitPrice,
        String note
) throws SQLException {
    ps.setLong(1, id);
    ps.setString(2, title);
    ps.setBigDecimal(3, unitPrice);

    if (note == null) {
        ps.setNull(4, Types.VARCHAR);
    } else {
        ps.setString(4, note);
    }
}
~~~

Corresponding SQL template:

~~~sql
INSERT INTO catalog_items (id, title, unit_price, note)
VALUES (?, ?, ?, ?);
~~~

**Do not derive all validation solely from metadata.** For instance, `COLUMN_SIZE = 120` on a string does not specify exactly how graphemes are counted or what byte limit the DBMS enforces. Default price fields or monetary precision also require domain-specific business rules.

If the schema can change during import, you need a migration synchronization strategy, schema version check, or scheduled import window. Metadata read earlier may already be stale by the time `INSERT` executes.

## 10. Common Pitfalls

| Misconception | Why It Is Wrong | How to Handle |
| --- | --- | --- |
| `getTypeInfo()` tells the exact type and length of **every existing column** | It describes SQL types advertised by the DBMS | Use `getColumns()` for table columns |
| `DATA_TYPE` is the SQL name like `VARCHAR` | It is a JDBC integer code | Read `TYPE_NAME` as well; use `java.sql.Types` |
| `COLUMN_SIZE` is always in bytes | For character types it is usually characters; for numbers, precision | Interpret by type family and use `CHAR_OCTET_LENGTH` when appropriate |
| `DECIMAL_DIGITS` has a uniform meaning across all types | Not applicable to many types or means something else | Check JDBC type and `wasNull()` |
| `NULLABLE = 0` means unknown | In `getColumns()`, 0 is `columnNoNulls` | Use `DatabaseMetaData.column...` constants |
| `getMax...() == 0` means the DBMS does not support it | Many methods use 0 for unlimited/unknown | Do not enforce a zero threshold |
| Positive metadata limits guarantee capability on every table | Configuration, engine, encoding, and resources can impose further limits | Test in the target environment |
| `ResultSetMetaData.getColumnName()` always equals the SELECT alias | Aliases usually appear in column label | Use `getColumnLabel()` for display |
| Metadata does not need closing | `getTypeInfo()` and `getColumns()` return a `ResultSet` | Close with `try-with-resources` |
| Table name passed to `getColumns()` is an exact name | It is a pattern; `_` and `%` are wildcards | Escape patterns and verify the actual name |
| Driver supports batch so the whole batch commits atomically | Batching and transactions are separate mechanisms | Manage `autoCommit`, `commit()`, `rollback()` |
| Metadata is enough to protect data from SQL injection | Metadata only describes, it does not protect dynamic SQL | Whitelist identifiers, parameterize values |

## 11. Practice and Self-Check Questions

**Scenario A.** You receive `DATA_TYPE = Types.VARCHAR` for two columns, one length 50 and one length 500. How do you distinguish them?

**Answer:** Read `COLUMN_SIZE` for each column using `DatabaseMetaData.getColumns(...)`. `DATA_TYPE` carries no declared length information.

**Scenario B.** `getMaxColumnsInTable()` returns `0`. Should a one-column table be rejected?

**Answer:** No. A value of `0` here can mean unlimited or unknown, not a limit of zero. Check documentation or test on the DBMS if a threshold must be known.

**Scenario C.** `SELECT unit_price * 2 AS double_price` needs to emit a JSON column named `double_price`. Where should the name come from?

**Answer:** `ResultSetMetaData.getColumnLabel(i)` reflects the label/alias. `getColumnName(i)` may differ for query expressions.

**Scenario D.** `VARCHAR(120)` reports `COLUMN_SIZE = 120`. Is it guaranteed to store any 120-character Unicode string in 120 bytes?

**Answer:** No. Character size and byte size differ. Consider encoding and DBMS rules; `CHAR_OCTET_LENGTH` can provide extra information when advertised by the driver.

**Scenario E.** `getColumns(null, null, "user_data", "%")` returns table `userXdata` as well. What is the likely cause?

**Answer:** `_` in `tableNamePattern` is a single-character wildcard. Use `getSearchStringEscape()` to escape it when looking up a literal underscore, then verify `TABLE_NAME`.

**Scenario F.** The driver returns SQL `NULL` in `DECIMAL_DIGITS`. You call `getInt()` and get 0. Can you conclude the scale is definitely 0?

**Answer:** No. You must call `wasNull()` immediately after `getInt()` to distinguish SQL `NULL` from an actual numeric 0.

**Scenario G.** `getTypeInfo()` returns type name `NUMERIC`. Can you immediately generate `CREATE TABLE ... NUMERIC(10000, 5000)`?

**Answer:** No. Metadata advertises the type and creation parameters, but precision/scale limits and exact syntax depend on the DBMS. Verify supported limits and test the SQL on the target system.

**Scenario H.** The DBMS reports `supportsBatchUpdates() = true`. Can you omit `commit()` when you want all 1,000 rows to be atomic?

**Answer:** No. Batching supports batched execution, whereas transactions define the commit/rollback unit. For atomicity, use a transaction-capable connection and manage `autoCommit = false`.

**Scenario I.** `getColumns(...)` does not return the requested table. Can you conclude the table does not exist?

**Answer:** Not necessarily. It could be due to wrong catalog/schema, identifier casing rules, wildcard patterns, or metadata access permissions. Check lookup parameters and environment before concluding.

## Summary

- **`DatabaseMetaData.getTypeInfo()`** reports advertised SQL data types; **`getColumns()`** reports the type, size, and properties of table columns.
- **`ResultSetMetaData`** describes the output structure of a `SELECT`, including aliases and computed expressions; use `getColumnLabel()` for display labels.
- **`DATA_TYPE` is a `java.sql.Types` code**, while `TYPE_NAME` is the DBMS SQL type name. Always pair with `COLUMN_SIZE`, `DECIMAL_DIGITS`, and nullability info when needed.
- **`COLUMN_SIZE` is not implicitly bytes**. For strings and Unicode, also inspect encoding and `CHAR_OCTET_LENGTH` when available.
- **Many `getMax...()` methods return 0 when no limit exists or it is unknown**; do not treat that as disallowing usage. Positive advertised limits still need checking against the target DBMS configuration.
- **Metadata only assists with discovery and pre-checks**. DBMS constraints, parameterized SQL, transactions, and real testing still determine the safety of CRUD operations.
