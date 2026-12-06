# Reading Catalogs, Schemas, Tables, and Columns Within the Required Scope in JDBC

In the **Metadata** chapter, a JDBC application sometimes needs to inspect database structure before performing CRUD operations: does table `customer` exist, what type is column `email`, which schema does the table belong to, or which catalog is the driver connected to? Instead of guessing from database names or running `SELECT *` to probe, JDBC provides `DatabaseMetaData` to query information about **catalogs, schemas, tables, and columns**.

The key point is to **read only the required scope**. Querying metadata across the entire server can return thousands of tables and columns, wasting resources and exposing information that the current feature does not need. This lesson focuses on scoping queries with the parameters of `getCatalogs()`, `getSchemas(...)`, `getTables(...)`, and `getColumns(...)`; it also explains the meaning of `null`, empty strings, search patterns, and differences across JDBC drivers.

## 1. What Are Catalog, Schema, Table, and Column?

A common mental model:

```text
JDBC Connection
└── Catalog (e.g., sales_db)
    └── Schema (e.g., public)
        ├── Table customer
        │   ├── id         BIGINT
        │   ├── email      VARCHAR
        │   └── created_at TIMESTAMP
        └── Table orders
            ├── id          BIGINT
            └── customer_id BIGINT
```

This is a conceptual model, **not a mandatory structure for every DB**. The names and roles of catalog/schema vary by DBMS:

| Concept | Meaning When Reading Metadata | Notes |
| --- | --- | --- |
| **Catalog** | Higher-level grouping or container for DB objects in the driver's model | Some DBs treat a database as a catalog; others do not use catalogs |
| **Schema** | Namespace for objects such as tables and views | Some DBs support multiple schemas per catalog; others do not support schemas |
| **Table** | Table, view, or table-like object type depending on `TABLE_TYPE` | `getTables` may return views/system tables too if not filtered |
| **Column** | Column belonging to a table/view | Has JDBC type, DB type, size, nullability, position, etc. |

Common examples: PostgreSQL typically treats a **database** as a catalog and `public` or an application-created schema as a schema. MySQL typically represents a **database** as a catalog and may not have an independent schema in metadata. Do not assume that catalog and schema names are always identical or always distinct.

The JDBC URL path or database name in the URL is **not enough** to infer how the driver exposes metadata. Read the actual values via `Connection` and `DatabaseMetaData`.

## 2. Starting from `DatabaseMetaData` of the Right `Connection`

`DatabaseMetaData` is obtained directly from an active connection:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import javax.sql.DataSource;

public void inspectConnection(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        DatabaseMetaData meta = connection.getMetaData();

        System.out.println("Current catalog: " + connection.getCatalog());
        System.out.println("Current schema: " + connection.getSchema());
        System.out.println("DB: " + meta.getDatabaseProductName());
        System.out.println("Driver: " + meta.getDriverName());
    }
}
```

The example uses `DataSource` to borrow a connection and `try-with-resources` to return it to the pool. `Connection.getSchema()` was added in JDBC 4.1; an older driver may not support it or may throw an error. `getCatalog()` and `getSchema()` can also return `null`; that does not mean the DB has no tables.

**Scoping principle:** If the application already knows the catalog/schema from deployment configuration, use those exact names when querying metadata. If unknown, verify the connection's catalog/schema or look up the catalog once in an admin tool; do not read all catalogs, schemas, and tables on every HTTP request by default.

## 3. Reading the Catalog List with `getCatalogs()`

`DatabaseMetaData.getCatalogs()` returns a `ResultSet` with column `TABLE_CAT`. Each row is a catalog name provided by the driver.

```java
try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData meta = connection.getMetaData();

    try (ResultSet catalogs = meta.getCatalogs()) {
        while (catalogs.next()) {
            String catalog = catalogs.getString("TABLE_CAT");
            System.out.println("Catalog: " + catalog);
        }
    }
}
```

The snippet assumes `java.sql.Connection`, `DatabaseMetaData`, `ResultSet` are imported and `DataSource dataSource` exists. `getCatalogs()` **has no scoping parameters**; therefore, call it only when you truly need to discover the catalogs visible to the driver. If the target catalog is already known, skip this enumeration step.

Not every DB returns a list of catalogs. An empty `ResultSet` is not sufficient to conclude the connection has no tables; the driver may not support the catalog concept or may not expose that list.

## 4. Reading Schemas Within the Needed Catalog

JDBC provides:

- `getSchemas()`: lists schemas as supported by the driver, which can be broad.
- `getSchemas(String catalog, String schemaPattern)`: requests schemas within a catalog and matching a name pattern, better suited when the scope is known.

```java
String selectedCatalog = connection.getCatalog(); // May be null.
String selectedSchema = "public";                  // Example app configuration.

try (ResultSet schemas = meta.getSchemas(
        selectedCatalog, selectedSchema)) {
    while (schemas.next()) {
        System.out.printf("catalog=%s, schema=%s%n",
                schemas.getString("TABLE_CATALOG"),
                schemas.getString("TABLE_SCHEM"));
    }
}
```

The snippet assumes `connection`/`meta` are still open. `TABLE_SCHEM` is the schema name; `TABLE_CATALOG` is the catalog containing the schema (if provided by the driver). Some drivers may not support the overload filtering by catalog/schema; handle `SQLException` or `SQLFeatureNotSupportedException` according to specific capabilities.

**Note on name patterns:** `schemaPattern` is a *search pattern*, not a plain identifier name. If a schema is named `tenant_01`, the `_` character may be interpreted as a wildcard for **any single character**. When an exact name is needed, escape wildcards as shown in section 6.

## 5. Reading Tables with `getTables(...)` and Filtering Table Types

API signature:

```java
ResultSet getTables(
        String catalog,
        String schemaPattern,
        String tableNamePattern,
        String[] types) throws SQLException;
```

| Parameter | Role | Usage Example |
| --- | --- | --- |
| `catalog` | Restricts catalog by name, **not a pattern** | `"sales_db"` |
| `schemaPattern` | Restricts schema using a search pattern | `"public"` |
| `tableNamePattern` | Restricts table name using a search pattern | `"customer"`, `"order_%"` |
| `types` | Retrieves only the requested table object types | `new String[]{"TABLE"}` or `{"TABLE","VIEW"}` |

Example reading only user tables in schema `public` whose names start with `customer_`:

```java
String catalog = connection.getCatalog();
String schemaPattern = "public";

try (ResultSet tables = meta.getTables(
        catalog, schemaPattern, "customer_%", new String[] {"TABLE"})) {
    while (tables.next()) {
        System.out.printf("%s.%s [%s]%n",
                tables.getString("TABLE_SCHEM"),
                tables.getString("TABLE_NAME"),
                tables.getString("TABLE_TYPE"));
    }
}
```

**Note:** `"customer_%"` in the example above is a pattern: `_` matches any single character and `%` matches a sequence of characters. If you need the **literal prefix `customer_`**, escape `_`. If you only need the exact `customer` table, pass the **escaped table name** as `tableNamePattern` to avoid scanning many tables.

Commonly used columns in the result:

- `TABLE_CAT`: catalog containing the table, may be `null`.
- `TABLE_SCHEM`: schema containing the table, may be `null`.
- `TABLE_NAME`: table/view name.
- `TABLE_TYPE`: object type, such as `TABLE` or `VIEW`.
- `REMARKS`: description, may be empty or `null` depending on driver/DB.

Do not assume every driver uses the exact types `TABLE`, `VIEW` or provides full system types. When you need to discover valid types, call `meta.getTableTypes()` and read column `TABLE_TYPE`. For normal features that only check one business table, there is no need to list system tables or all views.

## 6. Understanding `null`, `""`, `%`, and Escape Characters Properly

This is a very common source of bugs when querying metadata. **Catalog** and **pattern** parameters have different meanings:

| Value | For `catalog` | For `schemaPattern`, `tableNamePattern`, or `columnNamePattern` |
| --- | --- | --- |
| `null` | Do not use catalog to narrow the scope | Do not use the corresponding criterion to narrow the scope |
| `""` | Request objects **without a catalog** | Request objects **without a corresponding schema/name** per API semantics |
| `"%"` | Catalog name containing a literal `%`, if any | Wildcard: matches any sequence of characters, including empty |
| `"_"` | Catalog name containing a literal `_`, if any | Wildcard: matches exactly one character |

For `getTables` and `getColumns`, parameters with `Pattern` in their name use `LIKE`-like search syntax. When a table or schema name contains `_`, `%`, or the escape character, passing the name directly can make the query broader than intended.

Obtain the escape string from the driver via `meta.getSearchStringEscape()`. Example function converting an identifier into a pattern matching **that exact name**:

```java
import java.sql.SQLException;

static String exactNamePattern(String name, String escape) throws SQLException {
    if (name == null) {
        return null; // Intentional: do not filter by this criterion.
    }
    if (escape == null || escape.isEmpty()) {
        if (name.contains("%") || name.contains("_")) {
            throw new SQLException(
                    "Driver does not provide escape for names containing wildcards");
        }
        return name;
    }
    return name.replace(escape, escape + escape)
               .replace("%", escape + "%")
               .replace("_", escape + "_");
}
```

With a driver using `\` as the escape character, the name `customer_order` must be passed as the pattern `customer\_order` so the underscore is interpreted literally. **Do not hardcode `\` for every DB**; use the string provided by the driver and test identifier names containing special characters.

This is **escaping for metadata searches**, not a SQL injection defense for executable SQL statements. If you later use the table name to construct a `SELECT`, `INSERT`, or `UPDATE` statement, table/column names are **identifiers** and cannot be replaced by `?` in `PreparedStatement`. Use an allowlist of permitted identifiers and identifier quoting rules appropriate to the DB, rather than concatenating user input directly into SQL.

## 7. Reading Columns with `getColumns(...)`

Provided API:

```java
ResultSet getColumns(
        String catalog,
        String schemaPattern,
        String tableNamePattern,
        String columnNamePattern) throws SQLException;
```

Example: catalog `sales_db`, schema `public`, and table `customer` are already known, and we need **all columns of that exact table**:

```java
String escape = meta.getSearchStringEscape();

try (ResultSet columns = meta.getColumns(
        "sales_db",
        exactNamePattern("public", escape),
        exactNamePattern("customer", escape),
        null)) { // null: do not filter further by column name in the chosen table.
    while (columns.next()) {
        System.out.printf("%d. %s — %s (%s)%n",
                columns.getInt("ORDINAL_POSITION"),
                columns.getString("COLUMN_NAME"),
                columns.getString("TYPE_NAME"),
                columns.getString("IS_NULLABLE"));
    }
}
```

The example uses `exactNamePattern(...)` from the previous section and assumes `meta` is still open. Catalog name `sales_db` is illustrative only; replace it with the actual catalog. If the DB does not have schemas, `schemaPattern` should be chosen according to driver semantics, such as `""` to request objects without a schema; `null` means **do not filter by schema**, so it is not synonymous with "current schema".

Important metadata columns:

| Returned Column | Meaning | Notes When Reading |
| --- | --- | --- |
| `TABLE_CAT`, `TABLE_SCHEM`, `TABLE_NAME` | Identifies the table containing the column | Used to verify the column belongs to the right object |
| `COLUMN_NAME` | Column name | May follow DB case sensitivity rules |
| `DATA_TYPE` | JDBC type code in `java.sql.Types` | Suitable for portable type handling |
| `TYPE_NAME` | Native type name provided by DB/driver | May differ across PostgreSQL, MySQL, SQL Server, etc. |
| `COLUMN_SIZE` | Size/precision according to JDBC definition of the type | Meaning depends on column type; may be SQL `NULL` |
| `DECIMAL_DIGITS` | Number of fractional digits for applicable types | May be `NULL` if not applicable |
| `NULLABLE` | Code `columnNoNulls`, `columnNullable`, `columnNullableUnknown` | Do not coerce unknown code to "NOT NULL" |
| `IS_NULLABLE` | String `YES`, `NO`, or empty string if unknown | Easy to display but must handle unknown |
| `COLUMN_DEF` | Default value if provided by driver | Syntax is not guaranteed identical across DBs |
| `ORDINAL_POSITION` | Column position in the table, starting at 1 | Used when presenting in schema order |

Some fields may contain SQL `NULL`. When calling primitive getters such as `getInt("COLUMN_SIZE")`, JDBC returns `0` for SQL `NULL`; you must call `wasNull()` **immediately after the getter call** if you need to distinguish a missing value from 0.

```java
int rawSize = columns.getInt("COLUMN_SIZE");
Integer size = columns.wasNull() ? null : rawSize;

int nullability = columns.getInt("NULLABLE");
boolean nullable = nullability == DatabaseMetaData.columnNullable;
boolean unknown = nullability == DatabaseMetaData.columnNullableUnknown;
```

`size` is `Integer` so it can represent `null`. For `NULLABLE`, distinguish all three states; the two booleans in the example merely illustrate not collapsing `unknown` into `false`.

## 8. Complete Example: Describing Only the Requested Table

The following example takes a catalog, schema, and table name specified by the application. It queries `getTables(...)` to verify a single table/view, **closes that `ResultSet` first**, and only then calls `getColumns(...)` to avoid relying on the driver's ability to keep multiple metadata cursors open simultaneously. The result contains the information needed for schema display or JDBC mapping verification.

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class TableMetadataReader {
    private final DataSource dataSource;

    public TableMetadataReader(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public record ColumnInfo(
            String name,
            int jdbcType,
            String dbType,
            Integer size,
            int position,
            String isNullable) {}

    public record TableInfo(
            String catalog,
            String schema,
            String name,
            String type,
            List<ColumnInfo> columns) {}

    public Optional<TableInfo> describe(
            String catalog, String schema, String tableName)
            throws SQLException {
        if (tableName == null || tableName.isBlank()) {
            throw new IllegalArgumentException("Specific table name required");
        }

        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();
            String escape = meta.getSearchStringEscape();
            String tablePattern = exactNamePattern(tableName, escape);
            String schemaPattern = exactNamePattern(schema, escape);

            String foundCatalog;
            String foundSchema;
            String foundName;
            String foundType;

            try (ResultSet tables = meta.getTables(
                    catalog, schemaPattern, tablePattern,
                    new String[] {"TABLE", "VIEW"})) {
                if (!tables.next()) {
                    return Optional.empty();
                }
                foundCatalog = tables.getString("TABLE_CAT");
                foundSchema = tables.getString("TABLE_SCHEM");
                foundName = tables.getString("TABLE_NAME");
                foundType = tables.getString("TABLE_TYPE");

                if (tables.next()) {
                    throw new SQLException(
                            "Multiple tables matched; specific catalog/schema required");
                }
            }

            List<ColumnInfo> columns = new ArrayList<>();
            try (ResultSet rs = meta.getColumns(
                    foundCatalog,
                    exactNamePattern(foundSchema, escape),
                    exactNamePattern(foundName, escape),
                    null)) {
                while (rs.next()) {
                    // A null parameter may broaden query scope:
                    // only accept columns belonging to the verified table.
                    if (!Objects.equals(foundCatalog,
                                rs.getString("TABLE_CAT"))
                            || !Objects.equals(foundSchema,
                                rs.getString("TABLE_SCHEM"))
                            || !Objects.equals(foundName,
                                rs.getString("TABLE_NAME"))) {
                        continue;
                    }

                    int rawSize = rs.getInt("COLUMN_SIZE");
                    Integer size = rs.wasNull() ? null : rawSize;

                    columns.add(new ColumnInfo(
                            rs.getString("COLUMN_NAME"),
                            rs.getInt("DATA_TYPE"),
                            rs.getString("TYPE_NAME"),
                            size,
                            rs.getInt("ORDINAL_POSITION"),
                            rs.getString("IS_NULLABLE")));
                }
            }

            if (columns.isEmpty()) {
                throw new SQLException(
                        "No column metadata received for table " + foundName);
            }
            return Optional.of(new TableInfo(
                    foundCatalog, foundSchema, foundName,
                    foundType, List.copyOf(columns)));
        }
    }

    private static String exactNamePattern(String name, String escape)
            throws SQLException {
        if (name == null) {
            return null;
        }
        if (escape == null || escape.isEmpty()) {
            if (name.contains("%") || name.contains("_")) {
                throw new SQLException(
                        "Cannot escape name containing wildcards with this driver");
            }
            return name;
        }
        return name.replace(escape, escape + escape)
                   .replace("%", escape + "%")
                   .replace("_", escape + "_");
    }
}
```

The example uses `record` and `List.copyOf` (Java 16+ is an appropriate baseline for both). Sample call:

```java
TableMetadataReader reader = new TableMetadataReader(dataSource);

// Replace catalog and schema names with the connection's actual scope.
reader.describe("sales_db", "public", "customer")
      .ifPresent(table -> {
          System.out.println("Table: " + table.name());
          table.columns().forEach(column ->
                  System.out.printf("%d %s %s%n",
                          column.position(),
                          column.name(),
                          column.dbType()));
      });
```

The example selects an exact table by name and rejects cases where multiple objects share the same name. If catalog/schema are `null`, the API can search a broader scope; therefore in production, pass a configured scope or retrieve it from the connection when reliable. Re-filtering `TABLE_CAT`/`TABLE_SCHEM`/`TABLE_NAME` prevents mixing columns when the driver returns broad results due to missing parameters.

The `types` list in the example uses `TABLE`/`VIEW`; on drivers with other type names, you may need to read `getTableTypes()` first or adjust the list per the product contract. When `Optional.empty()` is returned, distinguish between the table genuinely not existing versus restricted metadata permissions or different case sensitivity rules.

## 9. Case Sensitivity and Quoted Identifiers

Table names `customer`, `CUSTOMER`, and `"Customer"` are not necessarily equivalent across DBMSs. Some DBs normalize unquoted identifiers to uppercase or lowercase; quoted identifiers may preserve casing.

`DatabaseMetaData` provides methods describing identifier storage rules:

```java
System.out.println(meta.storesUpperCaseIdentifiers());
System.out.println(meta.storesLowerCaseIdentifiers());
System.out.println(meta.storesMixedCaseIdentifiers());
System.out.println(meta.supportsMixedCaseQuotedIdentifiers());
System.out.println(meta.getIdentifierQuoteString());
```

Do not automatically convert every name to uppercase or lowercase according to another DB's rules. If `getTables(...)` returns empty, verify the exact name and quoted identifier rules on the target DB; do not fix it by broadening the query to `%` across all schemas and taking the first result.

## 10. Distinguishing `DatabaseMetaData` and `ResultSetMetaData`

The two APIs serve different purposes:

| API | Question Answered | Scope |
| --- | --- | --- |
| `DatabaseMetaData` | Which catalogs, schemas, tables, and columns exist in the DB? | Database structure exposed by the driver |
| `ResultSetMetaData` | How many columns does **this SQL query's** result have, and what are their display names/types? | Columns in a specific result set, including expressions or aliases |

Example:

```java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT id, email AS contact FROM customer WHERE id = ?")) {
    ps.setLong(1, 42L);
    try (ResultSet rs = ps.executeQuery()) {
        java.sql.ResultSetMetaData columns = rs.getMetaData();
        for (int i = 1; i <= columns.getColumnCount(); i++) {
            System.out.printf("%s (%d)%n",
                    columns.getColumnLabel(i),
                    columns.getColumnType(i));
        }
    }
}
```

`ResultSetMetaData` in the example above describes two result columns and may show label `contact` instead of the original column name `email`. It does **not** tell you all columns of table `customer`. If you need to inspect the schema, use `DatabaseMetaData.getColumns(...)`.

## 11. Portability and Performance Limitations

- **There is no single catalog/schema hierarchy:** the same call can return different catalog/schema names or `null` depending on DB/driver.
- **Metadata can be incomplete:** drivers may omit `REMARKS`, `COLUMN_DEF`, precision, or hidden schemas; account privileges also affect which objects are visible.
- **`TABLE_TYPE` names differ:** do not assume all systems classify views, materialized views, or system tables the same way.
- **Metadata is not always instantaneous:** when an application modifies the schema via migrations, caches at the application/driver layer or session level may need refreshing. Do not use stale info to infer the current schema.
- **Broad queries are expensive:** avoid `getTables(null, null, "%", null)` and `getColumns(null, null, "%", "%")` on frequent execution paths. Use specific catalog/schema/table arguments and read only the needed columns.
- **Do not treat metadata as an authorization mechanism:** seeing or not seeing an object in metadata does not prove an account can execute `SELECT`/`UPDATE`; access control must be enforced by the DB.
- **Do not construct manual SQL just to read column names:** `getColumns` returns structural info without running `SELECT *`. When reading actual data is needed, still use `PreparedStatement` with parameterized values and validated SQL identifiers.

In an application that checks structure at startup, metadata can be read once for a **known set of tables**, cached with a clear lifecycle, and refreshed after migrations. However, metadata from two DBs or two tenants should not be shared solely because table names match.

## 12. Practice Exercise: Checking Scope

Suppose a customer management application uses catalog `sales_db`, schema `public`, and table `customer`:

1. Obtain `DatabaseMetaData` from a `DataSource` connection. Print the driver name, DB, current catalog/schema, and note the possibility of `null` values.
2. Call `getCatalogs()` only if the catalog is unknown. Since `sales_db` is known, pass the catalog parameter directly to `getSchemas(...)` and `getTables(...)`.
3. Call `getSchemas("sales_db", "public")` and inspect `TABLE_CATALOG`/`TABLE_SCHEM`; then use `getTables("sales_db", "public", "customer", new String[]{"TABLE"})`.
4. Call `getColumns(...)` for **that exact table** and print `COLUMN_NAME`, `DATA_TYPE`, `TYPE_NAME`, `COLUMN_SIZE`, `DECIMAL_DIGITS`, `IS_NULLABLE`, and `ORDINAL_POSITION`.
5. Create a test table `customer_log` or `order_item` containing `_`. Compare search results when passing the name directly versus passing the name produced by `exactNamePattern(...)`; identify unintended wildcard expansion.
6. Try passing `schemaPattern=null` and `schemaPattern=""` on the test DB to understand the difference; record the behavior and whether the DB has a schema concept.
7. Switch the connection account or DB driver in a test environment. Compare table lists, column types, and identifier storage conventions; do not conclude that one DB's result is a universal rule for all JDBC drivers.

**Self-Check:**

- Why is `getTables(null, null, "%", null)` usually unsuitable for an API that only needs to check the `customer` table?
- In `getColumns(...)`, what is the difference between `columnNamePattern=null` and `columnNamePattern="%"` when all columns of a known table are needed?
- Why does the name `order_item` require escaping `_` when passed to a parameter containing `Pattern`?
- When `TABLE_SCHEM` is `null`, can you conclude that `schemaPattern=null` searches only the current schema?
- Why can `ResultSetMetaData` from `SELECT email AS contact` not replace `DatabaseMetaData.getColumns(...)`?
- Why must `wasNull()` be called immediately after `getInt("COLUMN_SIZE")`?

**Takeaway:** To read database structure via JDBC, start from `Connection.getMetaData()`, identify the exact **catalog → schema → table → column** layout as actually provided by the driver, and restrict `getSchemas`, `getTables`, and `getColumns` to the business scope. Distinguish `null` from empty strings and wildcards, escape identifiers when using `Pattern` parameters, close `ResultSet`s promptly, and verify differences across DBs before relying on metadata for CRUD operations or administrative tools.
