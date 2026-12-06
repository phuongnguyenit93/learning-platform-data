# Checking Identifier Rules, Case Sensitivity, and Schemas in JDBC

A JDBC repository that works properly on PostgreSQL can throw "table not found" when moved to Oracle, MySQL, or SQL Server, even though the SQL and table names look nearly identical. The root cause may lie in **SQL identifier rules**, **case handling**, **quoting characters**, or the **active schema/catalog**, rather than a connection failure.

For example, an unquoted table name `CustomerAccount` might be stored by the DB as `customeraccount` or `CUSTOMERACCOUNT`. Meanwhile, a quoted name `"CustomerAccount"` may be stored verbatim and treated as case-sensitive. If an application blindly calls `toUpperCase()`, wraps every name in double quotes, or assumes `schema` is synonymous with `database`, the code becomes hard to port across DBMSs.

This lesson belongs to the **Multi-Database Support** chapter of the **JDBC** module. Its goal is to use `DatabaseMetaData`, `Connection`, `PreparedStatement`, and standard APIs to inspect actual object names, determine naming rules, query the right table in the right schema, and prevent SQL injection when building dynamic table names.

After this lesson, you will be able to:

- Distinguish an **identifier** from a **data value** bound via `?`.
- Explain how **unquoted** and **quoted** identifiers can be processed differently by a DB.
- Inspect case, quoting, and schema/catalog rules using `DatabaseMetaData`.
- Locate the exact table/column via `getTables`/`getColumns` and understand metadata search patterns.
- Distinguish `catalog`, `schema`, default schema, and `search_path` across DBMSs.
- Construct SQL with schema/table names safely and verify connections reused from a pool.
- Design integration tests that uncover discrepancies across PostgreSQL, Oracle, SQL Server, MySQL/MariaDB, and H2.

## 1. How does an identifier differ from a parameter value?

In SQL, an identifier is the name of a schema, catalog, table, view, column, index, sequence, or other object. Consider the query:

```sql
SELECT account_id, email
FROM app_data.customer_account
WHERE account_id = ?;
```

| Component | Role |
| --- | --- |
| `app_data` | Schema name if the DBMS supports the corresponding structure |
| `customer_account` | Table name |
| `account_id`, `email` | Column names |
| `?` | Placeholder for the condition's **value** |

The application binds the value using `PreparedStatement`:

```java
String sql = """
        SELECT account_id, email
        FROM app_data.customer_account
        WHERE account_id = ?
        """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, 501L);
    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            System.out.println(result.getString("email"));
        }
    }
}
```

Conversely, `SELECT ... FROM ? WHERE ...` is **not a portable way to pass a table name**: `?` represents a data value and cannot replace structural SQL elements. This remains true even when calling `PreparedStatement.setString(...)`. If a table name must vary, choose from **permitted** names and build valid identifier syntax for the DB, while continuing to bind **values** with `?`.

## 2. Unquoted and quoted identifiers

An SQL identifier is primarily written in two ways:

1. **Unquoted identifier:** `customer_account`, `AccountId`.
2. **Quoted/delimited identifier:** `"CustomerAccount"`, `"AccountId"` on DBs using SQL-standard double quotes.

Two illustrative table-creation statements—**do not run them back-to-back** without checking for name collisions:

```sql
-- Unquoted: the DB may fold the name into a uniform case.
CREATE TABLE CustomerAccount (AccountId BIGINT PRIMARY KEY);

-- Quoted: the DB may preserve the exact case of the identifier.
CREATE TABLE "CustomerAccount" ("AccountId" BIGINT PRIMARY KEY);
```

On a DB that folds unquoted identifiers to lowercase, the first table may be stored as `customeraccount`, while the second preserves `CustomerAccount`. Then:

```sql
SELECT AccountId FROM CustomerAccount;        -- Looks up the unquoted name.
SELECT "AccountId" FROM "CustomerAccount";  -- Looks up the quoted name.
```

**Do not automatically wrap every identifier in quotes** in a legacy application. If a table was created unquoted and the DB folded the name to lowercase or uppercase, quoted SQL with mixed casing may fail to find the object.

### Double quotes are not single quotes

```sql
SELECT "email" FROM "customer_account" WHERE account_id = ?;
```

In DBs supporting SQL-standard double-quoted identifiers, `"email"` is a column name. `'email'` is normally a string literal. MySQL typically quotes identifiers with backticks and has SQL modes affecting double quotes; SQL Server supports bracket quoting and the `QUOTED_IDENTIFIER` setting. Do not swap quote characters arbitrarily when changing drivers.

## 3. How do common DBMSs differ?

| DBMS | Common Unquoted Rule | Quoted Identifier | Schema/Catalog Points to Check |
| --- | --- | --- | --- |
| **PostgreSQL** | Folds to **lowercase** | `"..."`; normally preserves and distinguishes case | Schemas such as `public`, `sales`, and `search_path` |
| **Oracle Database** | Folds to **uppercase** | `"..."`; preserves quoted name | Owner schema of the object; privileges and synonyms |
| **MySQL/MariaDB** | Database/table names are affected by `lower_case_table_names` and the OS; column rules may differ | Usually backticks; `"..."` depends on SQL mode | Databases are typically exposed as `catalog` in JDBC metadata |
| **SQL Server** | Case sensitivity can depend on collation and configuration | `[...]` or `"..."` depending on supported mode | Database/catalog and schema (e.g., `dbo`), per-user default schema |
| **H2** | Usually folds unquoted to uppercase by default, configurable | Supports quoted identifiers | Compatibility mode does not guarantee parity with production DBs |

**These are general guidelines, not immutable rules for every version and driver.** In particular, on MySQL/MariaDB, `lower_case_table_names` affects **database/table** names according to the OS; do not assume column names, aliases, and triggers all follow one uniform rule. For SQL Server, do not conclude it is "always case-insensitive" without knowing the collation and configuration.

A design targeting multiple DBs should not rely on creating both `users` and `Users` as two separate tables. Simple, consistent names like `customer_account` and `account_id` significantly reduce the cost of switching DBMSs.

## 4. `DatabaseMetaData`: ask the DB/driver instead of guessing

`Connection.getMetaData()` returns `DatabaseMetaData`, the JDBC interface exposing driver/DB details. Key methods to know:

| API | What It Checks |
| --- | --- |
| `getIdentifierQuoteString()` | String used to quote identifiers; may return **a single space** if unsupported |
| `supportsMixedCaseIdentifiers()` | Whether the DB treats unquoted mixed-case identifiers as case-sensitive |
| `storesUpperCaseIdentifiers()` | Whether unquoted identifiers are stored in uppercase per DB contract |
| `storesLowerCaseIdentifiers()` | Whether unquoted identifiers are stored in lowercase |
| `storesMixedCaseIdentifiers()` | Whether unquoted identifiers are stored in mixed case while being case-insensitive |
| `supportsMixedCaseQuotedIdentifiers()` | Whether quoted identifiers distinguish mixed case |
| `storesUpperCaseQuotedIdentifiers()` | Whether quoted identifiers are stored in uppercase |
| `storesLowerCaseQuotedIdentifiers()` | Whether quoted identifiers are stored in lowercase |
| `storesMixedCaseQuotedIdentifiers()` | Whether quoted identifiers are stored in mixed case |
| `getSchemaTerm()`, `getCatalogTerm()` | Vendor's terminology for schema and catalog |
| `supportsSchemasInDataManipulation()` | Whether schema qualification is supported in DML |
| `supportsCatalogsInDataManipulation()` | Whether catalog qualification is supported in DML |
| `getSearchStringEscape()` | Escape string for metadata search patterns |

**Java 17+ example**, place this method inside a utility class:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import javax.sql.DataSource;

public static void printIdentifierRules(DataSource dataSource)
        throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        DatabaseMetaData meta = connection.getMetaData();

        System.out.println("DBMS: " + meta.getDatabaseProductName()
                + " " + meta.getDatabaseProductVersion());
        System.out.println("Driver: " + meta.getDriverName()
                + " " + meta.getDriverVersion());
        System.out.println("Quote: [" + meta.getIdentifierQuoteString() + "]");

        System.out.println("Unquoted case-sensitive: "
                + meta.supportsMixedCaseIdentifiers());
        System.out.println("Unquoted upper: "
                + meta.storesUpperCaseIdentifiers());
        System.out.println("Unquoted lower: "
                + meta.storesLowerCaseIdentifiers());
        System.out.println("Unquoted mixed: "
                + meta.storesMixedCaseIdentifiers());

        System.out.println("Quoted case-sensitive: "
                + meta.supportsMixedCaseQuotedIdentifiers());
        System.out.println("Quoted upper: "
                + meta.storesUpperCaseQuotedIdentifiers());
        System.out.println("Quoted lower: "
                + meta.storesLowerCaseQuotedIdentifiers());
        System.out.println("Quoted mixed: "
                + meta.storesMixedCaseQuotedIdentifiers());

        System.out.println("Schema term: " + meta.getSchemaTerm());
        System.out.println("Catalog term: " + meta.getCatalogTerm());
        System.out.println("Schema in DML: "
                + meta.supportsSchemasInDataManipulation());
        System.out.println("Catalog in DML: "
                + meta.supportsCatalogsInDataManipulation());
        System.out.println("Metadata escape: ["
                + meta.getSearchStringEscape() + "]");
    }
}
```

The code uses a `DataSource` preconfigured with the driver or pool; do not hardcode passwords. Metadata can be incomplete in some drivers or vary by version/configuration. **Never draw conclusions for every identifier type from a single case flag.**

### Unquoted and quoted have separate property groups

If `storesUpperCaseIdentifiers()` returns `true`, that describes **unquoted identifiers**—it does not mean names created as `"MixedCase"` are also stored in uppercase. For quoted identifiers, inspect the methods containing `Quoted`. Similarly, `supportsMixedCaseIdentifiers()` does not simply mean "you can type uppercase letters in a column name"; it describes how the DB treats case for unquoted identifiers.

## 5. Catalog and schema are not synonyms

A common hierarchy:

```text
Database server
  |
  +-- Catalog / database
        |
        +-- Schema
              |
              +-- Table
                    |
                    +-- Column
```

However, not every DB uses all levels identically:

| DBMS | Example Full or Qualified Name | Interpretation |
| --- | --- | --- |
| PostgreSQL | `sales.customer_account` | `sales` is a schema within the connected database |
| Oracle | `SALES.CUSTOMER_ACCOUNT` | `SALES` is the object owner's schema |
| SQL Server | `SalesDb.dbo.CustomerAccount` | `SalesDb` is the database/catalog, `dbo` is the schema |
| MySQL | `shop_db.customer_account` | `shop_db` is a database, typically mapped to catalog in JDBC |

`DatabaseMetaData.getTables(...)` uses these metadata columns:

- `TABLE_CAT`: catalog, may be `NULL` if not applicable.
- `TABLE_SCHEM`: schema, may be `NULL` if not applicable.
- `TABLE_NAME`: table name as reported by the driver.
- `TABLE_TYPE`: object type such as `TABLE` or `VIEW`, depending on the driver.

```java
try (Connection connection = dataSource.getConnection()) {
    System.out.println("Catalog: " + connection.getCatalog());
    System.out.println("Schema: " + connection.getSchema());
}
```

`Connection.getSchema()` is a JDBC 4.1 API; a driver may not support it or may return information insufficient to describe the **search path**. `getCatalog()` and `getSchema()` do not list every schema the account can read. To explore, use `DatabaseMetaData.getCatalogs()` and `getSchemas()` as supported by the driver.

## 6. Finding the real table name with `getTables()`

Before editing SQL due to a "table not found" error, inspect metadata to see how the DB reports the table name:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public static void listAccountTables(DataSource dataSource)
        throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        DatabaseMetaData meta = connection.getMetaData();
        try (ResultSet tables = meta.getTables(
                connection.getCatalog(),
                null,                       // Any schema within accessible scope.
                "%ACCOUNT%",                 // Search pattern, NOT an exact name.
                new String[] { "TABLE", "VIEW" })) {

            while (tables.next()) {
                System.out.println("catalog="
                        + tables.getString("TABLE_CAT")
                        + ", schema=" + tables.getString("TABLE_SCHEM")
                        + ", name=" + tables.getString("TABLE_NAME")
                        + ", type=" + tables.getString("TABLE_TYPE"));
            }
        }
    }
}
```

The `%ACCOUNT%` pattern is for **name discovery** and may miss matches if the driver uses different case-sensitive pattern rules. Once you know the actual name, narrow the search with appropriate catalog/schema/name patterns; never blindly take the first row if multiple schemas share the same table name.

**Metadata does not guarantee query permissions:** a table may appear even though the user lacks `SELECT` privileges, or an object accessed via a synonym/view might not appear as type `TABLE`. After learning the name, test appropriately qualified SQL using the application's own database account.

## 7. `%` and `_` in metadata search patterns

The name `audit_log` looks like a literal string, yet when passed into `getTables(..., tableNamePattern, ...)`, the `_` character can be interpreted as a **single-character wildcard**; `%` matches any sequence of characters. Consequently, the pattern `audit_log` can also match a similar name like `auditXlog` on DBs/drivers applying pattern matching.

**`DatabaseMetaData.getSearchStringEscape()`** returns the escape string used for wildcards in **metadata**. Do not assume it is always a backslash. A cautious helper for drivers reporting a **single-character escape string**:

```java
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

public static String exactMetadataPattern(
        DatabaseMetaData metadata, String name) throws SQLException {

    if (name == null) {
        throw new IllegalArgumentException("name must not be null");
    }
    String escape = metadata.getSearchStringEscape();

    if (escape == null || escape.length() != 1) {
        // Fail closed: do not guess escape rules when unknown.
        throw new SQLException(
                "Unsupported metadata pattern escape: [" + escape + "]");
    }

    char escapeChar = escape.charAt(0);
    StringBuilder pattern = new StringBuilder();
    for (int i = 0; i < name.length(); i++) {
        char ch = name.charAt(i);
        if (ch == '%' || ch == '_' || ch == escapeChar) {
            pattern.append(escapeChar);
        }
        pattern.append(ch);
    }
    return pattern.toString();
}
```

This helper is **not a built-in JDBC API** and intentionally rejects drivers with empty or multi-character escape strings. If a driver has special rules, write a dedicated adapter and test it. Even after escaping, compare the actual **`TABLE_NAME`** against the expected name because pattern and case handling can still vary.

| Location | Meaning |
| --- | --- |
| `statement.setString(1, value)` | Binds a **data value** to SQL |
| `getTables(catalog, schemaPattern, tableNamePattern, types)` | Searches for **object names via metadata patterns** |
| `FROM schema.table` | **SQL identifier** parsed by the DB parser |

Never use a metadata-pattern escaping helper to "sanitize" table names in SQL; those are two completely different contexts.

## 8. Exploring schemas and catalogs

When you do not know which catalog or schema contains an object, list what the driver exposes:

```java
try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData meta = connection.getMetaData();

    try (ResultSet catalogs = meta.getCatalogs()) {
        while (catalogs.next()) {
            System.out.println(
                    "Catalog: " + catalogs.getString("TABLE_CAT"));
        }
    }

    try (ResultSet schemas = meta.getSchemas()) {
        while (schemas.next()) {
            System.out.println(
                    "Schema: " + schemas.getString("TABLE_SCHEM")
                    + ", catalog: " + schemas.getString("TABLE_CATALOG"));
        }
    }
}
```

`getCatalogs`/`getSchemas` may return results filtered by permissions or omit certain object types. An empty result does not automatically mean the DB has no schemas or catalogs. Also distinguish:

- `null` for `catalog` or `schemaPattern` typically means **do not filter by that parameter** under the API contract.
- The empty string `""` can differ from `null`, for example requesting objects **without a catalog/schema**.
- `tableNamePattern` is a **pattern**, not an exact table name unless escaped.

On large databases, never call `getTables(null, null, null, null)` per request: metadata scans can be expensive and return huge numbers of objects. Run introspection at startup, during migrations, in diagnostic tools, or behind controlled caching.

## 9. Complete example: inspecting table and column names via JDBC metadata

When working across DBMSs, an **introspection** class can help determine:

- What name a table is stored under after being created **unquoted**.
- Which catalog/schema the table belongs to in metadata.
- Each column's name, `DATA_TYPE`, `TYPE_NAME`, and ordinal position.

The example below **performs no DML** and does not alter the schema. It reads metadata from a single connection and closes every `ResultSet` after use. To avoid mixing `getTables` and `getColumns`, the code **collects matching tables first, closes the `getTables` ResultSet, and only then reads column details**.

**Illustrative file `JdbcIdentifierInspector.java`** (Java 17+):

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import javax.sql.DataSource;

public final class JdbcIdentifierInspector {
    public record TableRef(
            String catalog, String schema, String table) {
    }

    public record ColumnInfo(
            String name, int jdbcType,
            String sqlTypeName, int position) {
    }

    public record TableInfo(
            TableRef ref, List<ColumnInfo> columns) {
    }

    private final DataSource dataSource;

    public JdbcIdentifierInspector(DataSource dataSource) {
        this.dataSource =
                Objects.requireNonNull(dataSource, "dataSource");
    }

    public List<TableInfo> inspectUnquotedTable(
            String catalog, String schema, String table)
            throws SQLException {

        Objects.requireNonNull(table, "table");
        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();

            // Only for names CREATED UNQUOTED.
            String storedTable = foldUnquoted(meta, table);
            String storedSchema = schema == null
                    ? null : foldUnquoted(meta, schema);

            String tablePattern = escapePattern(meta, storedTable);
            String schemaPattern = storedSchema == null
                    ? null : escapePattern(meta, storedSchema);

            List<TableRef> candidates = new ArrayList<>();
            try (ResultSet rs = meta.getTables(
                    catalog, schemaPattern, tablePattern,
                    new String[] { "TABLE" })) {
                while (rs.next()) {
                    String actualCatalog = rs.getString("TABLE_CAT");
                    String actualSchema = rs.getString("TABLE_SCHEM");
                    String actualTable = rs.getString("TABLE_NAME");

                    // Exact comparison AFTER pattern lookup.
                    if (!storedTable.equals(actualTable)) {
                        continue;
                    }
                    if (storedSchema != null
                            && !storedSchema.equals(actualSchema)) {
                        continue;
                    }
                    if (catalog != null
                            && !catalog.equals(actualCatalog)) {
                        continue;
                    }

                    candidates.add(new TableRef(
                            actualCatalog, actualSchema, actualTable));
                }
            }

            List<TableInfo> result = new ArrayList<>();
            for (TableRef ref : candidates) {
                List<ColumnInfo> columns = columnsOf(meta, ref);
                result.add(new TableInfo(
                        ref, List.copyOf(columns)));
            }
            return List.copyOf(result);
        }
    }

    private static List<ColumnInfo> columnsOf(
            DatabaseMetaData meta, TableRef ref)
            throws SQLException {

        String schemaPattern = ref.schema() == null
                ? null : escapePattern(meta, ref.schema());
        String tablePattern = escapePattern(meta, ref.table());
        List<ColumnInfo> result = new ArrayList<>();

        try (ResultSet rs = meta.getColumns(
                ref.catalog(), schemaPattern, tablePattern, null)) {
            while (rs.next()) {
                if (!Objects.equals(
                        ref.catalog(), rs.getString("TABLE_CAT"))
                        || !Objects.equals(
                                ref.schema(), rs.getString("TABLE_SCHEM"))
                        || !ref.table().equals(
                                rs.getString("TABLE_NAME"))) {
                    continue;
                }
                result.add(new ColumnInfo(
                        rs.getString("COLUMN_NAME"),
                        rs.getInt("DATA_TYPE"),
                        rs.getString("TYPE_NAME"),
                        rs.getInt("ORDINAL_POSITION")));
            }
        }
        return result;
    }

    private static String foldUnquoted(
            DatabaseMetaData meta, String identifier)
            throws SQLException {
        if (meta.storesUpperCaseIdentifiers()) {
            return identifier.toUpperCase(Locale.ROOT);
        }
        if (meta.storesLowerCaseIdentifiers()) {
            return identifier.toLowerCase(Locale.ROOT);
        }
        return identifier;
    }

    private static String escapePattern(
            DatabaseMetaData meta, String name)
            throws SQLException {

        String escape = meta.getSearchStringEscape();
        if (escape == null || escape.length() != 1) {
            throw new SQLException(
                    "Unsupported metadata escape: [" + escape + "]");
        }
        char escapeChar = escape.charAt(0);
        if (escapeChar == '%' || escapeChar == '_') {
            throw new SQLException("Ambiguous metadata escape character");
        }

        StringBuilder pattern = new StringBuilder();
        for (int i = 0; i < name.length(); i++) {
            char ch = name.charAt(i);
            if (ch == '%' || ch == '_' || ch == escapeChar) {
                pattern.append(escapeChar);
            }
            pattern.append(ch);
        }
        return pattern.toString();
    }
}
```

Usage:

```java
JdbcIdentifierInspector inspector =
        new JdbcIdentifierInspector(dataSource);

// PostgreSQL: name created UNQUOTED in schema app_data.
var tables = inspector.inspectUnquotedTable(
        null, "app_data", "customer_account");

for (var table : tables) {
    var ref = table.ref();
    System.out.printf("catalog=%s, schema=%s, table=%s%n",
            ref.catalog(), ref.schema(), ref.table());

    for (var column : table.columns()) {
        System.out.printf("  #%d: %s [%s / JDBC %d]%n",
                column.position(), column.name(),
                column.sqlTypeName(), column.jdbcType());
    }
}
```

### Limitations of the helper

1. `inspectUnquotedTable` relies on the flags for **storing unquoted identifiers**. For tables created with quotes, search for the **exact stored name** without calling `foldUnquoted`.
2. A DB may store mixed case while comparing identifiers case-insensitively. When neither `storesUpperCaseIdentifiers` nor `storesLowerCaseIdentifiers` is true, falling back to the input string **does not replace actual metadata discovery**.
3. `catalog` and `schema` can be `null`; multiple tables with the same name can exist across schemas, which is why the method returns a `List`.
4. Some drivers use metadata escape rules other than a single character; the helper **rejects** them instead of guessing.
5. `getColumns` may report names and types in vendor-specific ways; use `DATA_TYPE` and `TYPE_NAME` for inspection, but do not treat metadata as an exact mirror of DDL.
6. If the DB uses synonyms or views, handle those object types explicitly; this example searches only `TABLE`.
7. Metadata does not verify actual `SELECT`/`INSERT` permissions and does not guarantee table resolution when SQL omits the schema name.

Do not invoke the inspector on every request to decide SQL; metadata I/O can be slow. Run checks at startup or during diagnostics, scope the results clearly, and refresh them when schema migrations change.

## 10. Default schema, search path, and unqualified queries

Suppose two tables exist:

```text
sales.customer_account
archive.customer_account
```

An unqualified SQL query:

```sql
SELECT account_id
FROM customer_account
WHERE account_id = ?;
```

depends on **how the DB resolves names in the current session**. It might point to schema `sales` on one connection and `archive` on another.

### PostgreSQL

PostgreSQL uses `search_path` to determine schema lookup order for unqualified objects. You can inspect it:

```sql
SHOW search_path;
SELECT current_schema();

SELECT account_id
FROM sales.customer_account
WHERE account_id = ?;
```

`current_schema()` is useful, but it does not show the full `search_path` list. If an application changes `search_path` on a pooled session, subsequent requests can read the wrong schema if the pool does not reset it.

### Oracle

Unquoted names are normally folded to uppercase; the current schema, privileges, and synonyms affect how SQL resolves objects. Never assume `Connection.getSchema()` equals the username in every situation, or that synonyms are listed as real tables by `getTables(..., {"TABLE"})`.

### SQL Server

Identifiers can take the form **database.schema.table**. The database user's default schema, `dbo`, permissions, and case/collation can affect name resolution. When the application schema is well-defined, a qualified name like `dbo.CustomerAccount` or the target schema is much less ambiguous than a bare table name.

### MySQL/MariaDB

Names like `shop_db.customer_account` are typically **database.table**; databases are generally mapped through `TABLE_CAT` in JDBC metadata. Do not mechanically pass a database name into `schemaPattern` the way you would with PostgreSQL.

## 11. `Connection.setSchema()` and state in connection pools

JDBC provides `Connection.setSchema(String)` to change the current schema if supported by the DB/driver:

```java
try (Connection connection = dataSource.getConnection()) {
    String initial = connection.getSchema();
    connection.setSchema("sales");

    // Execute queries according to the DB's schema semantics.
    // ... PreparedStatement, ResultSet ...

    connection.setSchema(initial);
}
```

This is an illustrative example, **not an unconditionally portable recipe**: some drivers do not support `getSchema/setSchema`, `initial` can be `null`, and a single current schema may not represent a multi-entry search path.

### Risks when returning a connection to a pool

`Connection.close()` on a pool typically returns a **logical connection** to the pool without destroying the underlying physical session. If request A changes the schema, a session variable, or the search path and the pool does not reset it properly, request B borrowing the same connection may execute SQL against **A's schema**. This is especially dangerous in multi-tenant systems.

Mitigation strategies:

- Prefer explicit SQL qualification whenever schemas/tables are known ahead of time and privileges allow.
- If you must switch schemas per request, set and reset context using a pool/driver mechanism that has been tested.
- Do not rely on `close()` automatically resetting all session variables unless the pool guarantees it.
- For multiple tenants or privilege levels, consider separate DataSources/pools and clear authorization policies.
- Do not change the schema on a `Connection` owned by an external transaction manager without an explicit session/transaction contract.
- Test **exception**, rollback, and timeout paths to catch leaked session state.

Do not confuse `setSchema` with creating new tables or moving data between schemas. It changes the **resolution context**, not the physical data.

## 12. Building dynamic schema/table names: security and syntax are separate problems

Dynamic identifiers **cannot** be bound with `?`. To construct SQL safely, you must enforce all three simultaneously:

1. **Authorization/allowlist:** permit only application-approved tables and schemas; never take names directly from untrusted input.
2. **Valid SQL syntax:** quote each identifier component according to the dialect; never wrap `schema.table` in a single pair of quotes.
3. **Keep data in placeholders:** bind all search/update values with `PreparedStatement`.

Example helper accepting only **simple ASCII identifiers** and the two familiar symmetric quote styles:

```java
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;

public static String quoteSimpleIdentifier(
        DatabaseMetaData meta, String approvedName)
        throws SQLException {

    if (approvedName == null
            || !approvedName.matches("[A-Za-z_][A-Za-z0-9_]*")) {
        throw new IllegalArgumentException(
                "Only approved simple identifiers are accepted");
    }

    String raw = meta.getIdentifierQuoteString();
    String quote = raw == null ? "" : raw.trim();
    String backtick = Character.toString((char) 96);

    if (!quote.equals("\"") && !quote.equals(backtick)) {
        throw new SQLFeatureNotSupportedException(
                "Quote style requires DB-specific support: [" + raw + "]");
    }

    return quote + approvedName.replace(quote, quote + quote) + quote;
}
```

This function has **intentional** limits—read carefully:

- It expects names from an **allowlist or trusted configuration** and does not replace authorization. The regex only restricts characters; a syntactically valid name can still point to forbidden data.
- It rejects names containing dots, spaces, Unicode, or embedded quotes. Such names are not necessarily invalid in the DB; they are simply outside the scope of this simple helper.
- SQL Server's `[name]` delimiter has **different opening and closing characters**; this helper does not guess them. Use a dedicated dialect adapter when a driver uses that style.
- When quoting names that contain quote characters, escape according to DBMS rules; this example covers simple names only.
- If the DB stores an unquoted table in uppercase while the code quotes a lowercase name, SQL may fail to find the table. **Quoted names must match the actual stored name**, not what the developer assumed by typing it.

**Assembling a qualified name properly:**

```java
// connection is already open; both names come from config/allowlist.
DatabaseMetaData meta = connection.getMetaData();
String schema = "sales";
String table = "customer_account";

String qualified = quoteSimpleIdentifier(meta, schema)
        + "." + quoteSimpleIdentifier(meta, table);
String sql = "SELECT account_id, email FROM " + qualified
        + " WHERE account_id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, requestedId);
    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            // Map results.
        }
    }
}
```

This snippet assumes you are inside a method with an open `Connection` and `requestedId`. Only **verified identifiers** are concatenated, while `requestedId` is still bound with `setLong`. On MySQL, the prefix before the dot can be a **catalog/database**, and not every DBMS supports schema qualification identically.

**Do not do this:**

```java
// Wrong: inserts user input directly into SQL structure.
String sql = "SELECT * FROM " + request.getParameter("table");

// Wrong: parameter markers are not table names.
String sql2 = "SELECT * FROM ? WHERE account_id = ?";
```

### Monthly partition tables

If an application must query one of `event_2026_10`, `event_2026_11`, or `event_2026_12`, validate the name against an explicit allowlist before assembling SQL:

```java
Set<String> permitted = Set.of(
        "event_2026_10", "event_2026_11", "event_2026_12");
if (!permitted.contains(requestedTable)) {
    throw new IllegalArgumentException("Unknown partition");
}

String qualified = quoteSimpleIdentifier(meta, schema)
        + "." + quoteSimpleIdentifier(meta, requestedTable);
String sql = "SELECT event_id FROM " + qualified
        + " WHERE event_id > ?";
```

`Set` is `java.util.Set`; the snippet assumes `meta`, `schema`, and `requestedTable` are managed by the application. When the DB supports native partitioning, **a single logical table** with partition pruning usually keeps SQL much cleaner than dynamically constructing per-month table names.

## 13. Column names, aliases, and `ResultSetMetaData`

Case issues do not happen only with tables. Suppose a schema was created with quoted identifiers:

```sql
-- Example on a DB supporting SQL-standard double quotes:
CREATE TABLE "CustomerAccount" (
    "AccountId" BIGINT PRIMARY KEY,
    "DisplayName" VARCHAR(120)
);

SELECT "AccountId", "DisplayName"
FROM "CustomerAccount";
```

If a repository writes `SELECT accountid, displayname FROM customeraccount`, the unquoted names may be folded and fail to match the quoted names. The fix is not randomly changing `getString("DisplayName")` to `getString("displayname")`: first, **the SQL must reference the right columns**.

### Aliases stabilize the mapping contract

```sql
-- DB using SQL-standard double quotes.
SELECT "AccountId" AS "account_id",
       "DisplayName" AS "display_name"
FROM "CustomerAccount"
WHERE "AccountId" = ?;
```

```java
try (ResultSet rs = statement.executeQuery()) {
    while (rs.next()) {
        long id = rs.getLong("account_id");
        String displayName = rs.getString("display_name");
        // Map into application DTO/record.
    }
}
```

A column's `ResultSet` label and its **original SQL column name** can differ. JDBC provides `ResultSetMetaData.getColumnLabel(index)` and `getColumnName(index)` to inspect them:

```java
ResultSetMetaData metadata = rs.getMetaData();
for (int i = 1; i <= metadata.getColumnCount(); i++) {
    System.out.println(
            "label=" + metadata.getColumnLabel(i)
            + ", name=" + metadata.getColumnName(i));
}
```

When SQL uses an alias, `getColumnLabel` generally reflects the name used to read from the result set, whereas `getColumnName` aims to return the underlying column name when available. **Do not assume these two methods always return the same string.** JDBC defines its own label-lookup rules, which do not necessarily mirror all case-sensitivity rules of DB SQL identifiers.

In multi-table `JOIN` queries, assign **unique aliases** to every mapped column. If two joined columns are both named `id`, `rs.getLong("id")` can pick the first one or cause confusion; explicit aliases like `customer_id` and `order_id` are much safer.

## 14. Diagnostic workflow for "table/column not found" errors

When a DAO suddenly fails with a table/column not found error, do not blindly wrap SQL identifiers in `toUpperCase()`. Check systematically in order:

| Step | Question | How to Verify |
| --- | --- | --- |
| 1 | Are DBMS, server, database, and user right? | `getDatabaseProductName`, `getDatabaseProductVersion`, `DataSource` config |
| 2 | Have schema migrations run in the target DB? | Migration history and `getTables`/`getColumns` |
| 3 | Was the table created unquoted or quoted? | Actual DDL and `TABLE_NAME` from metadata |
| 4 | What are the case-storage rules? | `storesUpperCaseIdentifiers`, `storesLowerCaseIdentifiers`, and real tests |
| 5 | How are identifiers quoted? | `getIdentifierQuoteString`, SQL dialect/session config |
| 6 | Are catalog and schema correct? | `TABLE_CAT`, `TABLE_SCHEM`, `getCatalog/getSchema` |
| 7 | How does unqualified SQL resolve names? | Default schema, `search_path`, privileges, and user |
| 8 | Is metadata treating `%` or `_` as wildcards? | `getSearchStringEscape` and exact-match checks |
| 9 | Does the user have privileges on the object? | Run qualified SQL using the application user |
| 10 | Is the pool leaking a previous request's schema? | Test borrowing, changing, returning, and re-borrowing a connection |

Symptoms can stem from very different causes:

- **Table exists, but SQL cannot find it:** different default schema, wrong quoted case, missing privileges, or table is in a different database.
- **Metadata sees the table, but SQL fails:** table is in another schema, missing privileges, synonym/view has another type, or incompatible session SQL mode.
- **Metadata does not see the table:** wrong catalog, wrong schema pattern, unescaped wildcards, incomplete driver metadata support, or object is not of type `TABLE`.
- **Query runs, but returns unexpected data:** an unqualified name resolved to a same-named table in another schema; this is a far worse data risk than a clear exception.

Never catch every `SQLException` and try querying accessible schemas one by one. Doing so can mask configuration mistakes or accidentally read another tenant's data. It is better to **fail fast** with an explicit catalog/schema, log non-sensitive context, and fix the root cause.

## 15. Multi-DB/driver integration testing

Mocking `DatabaseMetaData` verifies that your helper invokes the right API calls, but **does not prove real DBMS behavior**. Critical tests must run against the actual target DB products, versions, and JDBC drivers, ideally in CI.

| Scenario | Setup | What to Verify |
| --- | --- | --- |
| Lowercase unquoted table | Create `customer_account` | Name is stored and `SELECT` works as expected by DB |
| Mixed-case unquoted table | Create `CustomerAccount` unquoted | DB folds/stores name matching metadata flags |
| Mixed-case quoted table | Create `"CustomerAccount"` if DB supports it | Quoted name matches case; wrong case fails predictably |
| Special quoted column | Create `"AccountId"` | Query and alias/`getColumnLabel` behave correctly |
| Table name with underscore | Have `audit_log` and a similar name | Escaping metadata pattern prevents false positives |
| Name with literal `%` | Quoted table containing `%` if supported | `getSearchStringEscape` and exact match locate the right table |
| Two schemas with same table | Create `sales.customer_account`, `archive.customer_account` | Qualification selects the intended table |
| Different default schemas | Two connections/sessions with different contexts | No table mix-up on unqualified SQL |
| Catalog vs. schema | MySQL, SQL Server, or equivalent DBs | `TABLE_CAT`/`TABLE_SCHEM` match reality |
| Different permissions | Two database users | Metadata and actual SQL verified separately |
| Schema switch with connection pool | Borrow A, change context, return, borrow B | Schema A never leaks to B |
| Invalid client table name | Pass name outside allowlist | Rejected **before constructing SQL** |
| DB/driver upgrade | Re-run the same test suite | Catches naming/case/metadata changes |

### Read-only metadata test

Assume your test environment migration creates an **unquoted table** named `customer_account`. You can check metadata and match strictly:

```java
try (Connection connection = testDataSource.getConnection()) {
    DatabaseMetaData meta = connection.getMetaData();

    String expectedName = "customer_account";
    if (meta.storesUpperCaseIdentifiers()) {
        expectedName = expectedName.toUpperCase(Locale.ROOT);
    } else if (meta.storesLowerCaseIdentifiers()) {
        expectedName = expectedName.toLowerCase(Locale.ROOT);
    }

    String pattern = exactMetadataPattern(meta, expectedName);
    boolean found = false;

    try (ResultSet rs = meta.getTables(
            connection.getCatalog(), null,
            pattern, new String[] { "TABLE" })) {
        while (rs.next()) {
            if (expectedName.equals(rs.getString("TABLE_NAME"))) {
                found = true;
                System.out.println(
                        "Schema: " + rs.getString("TABLE_SCHEM"));
            }
        }
    }

    if (!found) {
        throw new AssertionError(
                "Expected table was not reported: " + expectedName);
    }
}
```

This illustration assumes `java.sql`, `java.util.Locale`, and the `exactMetadataPattern` helper from Section 7 are available. In a multi-schema environment, extend this test to verify **the exact catalog/schema** rather than checking only the table name. If `storesUpperCaseIdentifiers`/`storesLowerCaseIdentifiers` do not fully capture the DB's rules, inspect the actual DDL and reported metadata in that environment.

After the metadata check, run at least one **qualified `SELECT`** with parameters bound via `PreparedStatement` to verify real access rights and name resolution. Tests that create schemas/tables or alter `search_path` must run in a **dedicated test database/schema**, never on production. Do not assume DDL or session state rolls back like regular row data.

### Checking consistency with a connection pool

A test can:

1. Borrow a connection and record its initial schema and catalog.
2. Change the schema using a pool/driver-supported mechanism.
3. Close the logical connection and borrow a connection from the pool again.
4. Execute unqualified and qualified SQL against a **test-only** table.
5. Verify that the schema was reset or session behavior adheres to the pool contract.
6. Repeat for cases where SQL throws `SQLException` and when a transaction rolls back.

Do not assert that the test always gets back the **exact same physical connection** when the pool holds multiple connections; to observe physical reuse precisely, configure the test pool and approved monitoring tools in the test environment.

## 16. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Always uppercasing table names | Fails for PostgreSQL/quoted names | Check metadata and actual creation style |
| Always lowercasing table names | Oracle unquoted names may be uppercase | Keep conventions and per-DB adapters |
| Always wrapping names in `"..."` | Some SQL modes/dialects quote differently | Use verified quote strings/dialects |
| Quoting `schema.table` as one identifier | DB treats the dot as part of the name | Quote each component individually |
| Using `?` for table or column names | Not the purpose of parameter markers | Bind values only; validate SQL structure separately |
| Concatenating table names from HTTP input | SQL injection or unauthorized access | Allowlists and authorization |
| Passing names with `_` unescaped to `getTables` | Search pattern may match unintended tables | `getSearchStringEscape` and exact matching |
| Calling `getTables` without schema filtering and taking the first row | May pick a table from the wrong schema | Specify catalog/schema and inspect all matches |
| Treating catalog and schema as identical | MySQL/PostgreSQL/SQL Server differ | Map concepts per DBMS |
| Assuming `getSchema` reflects the full `search_path` | Unqualified SQL may resolve elsewhere | Inspect session state and qualify names |
| Changing schema and returning connection to pool unreset | Context leaks across requests/tenants | Manage session reset and test pool reuse |
| Checking only metadata without executing SQL | Missing privileges, synonyms, or SQL modes still fail | Run real SQL with the application user |
| Duplicate column names in JOINs with unclear labels | `ResultSet` maps the wrong column | Use explicit aliases, check `getColumnLabel` |
| Using H2 compatibility mode in place of all targets | Case, quoting, schema, and SQL dialect differ | Integration test on real DBs/drivers |
| Running metadata introspection on every request | Expensive I/O, slow, hard to cache | Inspect at startup, migration, or diagnostics |

## 17. Self-check exercises

**Exercise 1 — Identifiers vs. parameters.** In `SELECT id FROM customer_account WHERE email = ?`, which part is bound via `setString`? Can `?` replace the table name?

**Answer:** `?` represents the email value, not an identifier. The table name must be written into the SQL or built from an allowlist and properly quoted.

**Exercise 2 — PostgreSQL and uppercase.** A table is created with unquoted `CREATE TABLE CustomerAccount (...)`. Why might `FROM "CustomerAccount"` fail while `FROM customeraccount` succeeds?

**Answer:** PostgreSQL normally folds unquoted names to lowercase; quoted names are treated as case-sensitive and require an exact match.

**Exercise 3 — Oracle.** A table is created unquoted as `customer_account`. What might `TABLE_NAME` in metadata return on a standard Oracle DB?

**Answer:** Typically `CUSTOMER_ACCOUNT`. Distinguish this from objects created with quotes and verify metadata against the real DB.

**Exercise 4 — MySQL.** Why shouldn't you automatically pass `schemaPattern = "shop_db"` to `getTables` to find tables in database `shop_db`?

**Answer:** MySQL typically maps databases to catalogs in JDBC metadata; check `TABLE_CAT`, `TABLE_SCHEM`, and the driver behavior.

**Exercise 5 — Wildcards.** A table name `audit_log` is passed as a pattern to `getTables`. What is the risk?

**Answer:** `_` can be interpreted as a single-character wildcard. Use `getSearchStringEscape` and compare against the actual `TABLE_NAME`.

**Exercise 6 — Pool and schema.** Request A switches schema to `sales` and returns the connection. Request B borrows it and queries `customer_account`. What risk can occur?

**Answer:** If the session is not reset, B may accidentally access the table in `sales`. Configure session reset, qualify names, or isolate DataSources by policy.

**Exercise 7 — Component-wise quoting.** Why is `"sales.customer_account"` different from `"sales"."customer_account"` on DBs using standard quoted identifiers?

**Answer:** The first is **one identifier** containing a dot; the second consists of **two identifiers**: schema and table.

**Exercise 8 — Controlling dynamic names.** An API receives `tableName` directly from a client. Is calling a quoting helper alone secure enough?

**Answer:** No. Quoting ensures identifier syntax, not authorization; enforce an allowlist/authorization and never splice raw user input into SQL.

**Exercise 9 — Metadata sees the table, SQL does not.** `getTables` returns the table under `archive`, yet `SELECT * FROM customer_account` reports it does not exist. What should you check?

**Hint:** Default schema/`search_path`, privileges, catalog, quoting, and how unqualified SQL resolves names; try `archive.customer_account` in the appropriate dialect.

**Exercise 10 — H2 and production.** Why do passing tests on H2 not prove a repository works on SQL Server and PostgreSQL?

**Answer:** Case-folding rules, schema/catalog structure, quoting, collation, SQL dialects, and JDBC drivers differ. Run integration tests on each target DBMS.

## Summary

To **verify identifier rules, case sensitivity, and schemas** in multi-DBMS JDBC applications, distinguish **unquoted vs. quoted identifiers**, read case and quoting flags from `DatabaseMetaData`, and confirm real table and column names using `getTables` and `getColumns`. Do not equate catalogs with schemas, do not treat `%` or `_` in metadata patterns as literal characters without escaping, and do not assume unqualified SQL always resolves to the right schema. When building dynamic SQL, accept identifiers only from trusted configuration or allowlists, quote **each component** according to the dialect, and always bind **data values** with `PreparedStatement`. Finally, test against the real target DBMSs and drivers—including session state when connection pools reuse connections—to prevent "table not found" errors, case mismatches, and accidental cross-schema data access.
