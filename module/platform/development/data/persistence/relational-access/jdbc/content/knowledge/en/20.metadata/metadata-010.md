# Handling Search Patterns and Escape Characters in JDBC Metadata Lookups

A Java application can use `DatabaseMetaData` to find tables, columns, schemas, procedures, and other objects in a relational database. These APIs often take parameters named `tableNamePattern`, `schemaPattern`, or `columnNamePattern`. Although they look like ordinary object names, those parameters are **search patterns**, not necessarily exact literal names.

For example, when checking whether table `order_2026` exists, passing `"order_2026"` directly to `getTables(...)` can also return table `orderX2026` because the underscore character `_` in a pattern stands for **any single character**. If a table name contains `%`, results can be even broader than expected.

This lesson belongs to the **Metadata** chapter of the JDBC module. It covers using `%`, `_`, and `DatabaseMetaData.getSearchStringEscape()` properly; distinguishing exact object names from patterns; managing catalogs/schemas, letter casing, and `ResultSet` resources; and building lookup helpers usable with `DataSource` in Java applications.

## 1. What Is a Pattern in `DatabaseMetaData`?

Many metadata methods search for objects using rules **similar to SQL `LIKE`**. Two special characters matter:

| Character | Meaning in Search Pattern | Example | Result Scope |
|---|---|---|---|
| `%` | Stands for **zero or more characters** | `order%` | `order`, `orders`, `order_2026`, ... |
| `_` | Stands for **exactly one character** | `order_2026` | `order_2026`, `orderX2026`, `orderA2026`, ... |
| Ordinary character | Matches that character itself, per DB/driver rules | `orders` | Names matching the specified characters |
| Escape character + `%` or `_` | Requests matching a **literal % or _** | `order\_2026` if escape is `\` | Names containing an actual underscore at that position |

These are **JDBC search patterns**, not Java regular expressions. `.*`, `^`, or `$` carry no regex meaning in JDBC patterns. Likewise, `*` is not a standard JDBC metadata wildcard.

### Easily Confused Example

Suppose a database contains the tables:

```text
order_2026
orderX2026
orders
order%archive
```

When a driver uses `\` as its escape character, patterns mean:

| Pattern Passed to `getTables` | What Is Requested |
|---|---|
| `order%` | Names starting with `order` |
| `order_2026` | `order` + any single character + `2026` |
| `order\_2026` | Name with a **literal underscore**, exactly `order_2026` |
| `order\%%` | Names starting with literal `order%`, optionally followed by more characters |
| `order\%archive` | Exact name `order%archive` |

The table **assumes** escape is `\`. Do not hardcode this character for all DBMSs, because JDBC provides a method to ask the driver which escape to use.

**Core rule:** when the user supplies an **exact object name**, every wildcard character inside that name must be escaped. Keep `%` or `_` with wildcard meaning only when the feature intentionally performs a pattern search.

## 2. Obtaining the Escape Character from `getSearchStringEscape()`

`DatabaseMetaData.getSearchStringEscape()` returns the string defined by the driver to escape special characters in **metadata search patterns**.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

public final class MetadataEscapeDemo {
    private MetadataEscapeDemo() {
    }

    public static void showEscape(DataSource dataSource)
            throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData metadata = connection.getMetaData();

            String escape = metadata.getSearchStringEscape();
            System.out.println("Metadata search escape: [" + escape + "]");
        }
    }
}
```

Many drivers return a string containing a single backslash (`\`), but that is an **example**, not a universal requirement across all drivers.

If the escape string equals `\`, a Java table name `"order_2026"` must be represented as a pattern containing **one runtime backslash before the underscore**. In Java source code, a backslash must be written as `\\` inside a string literal:

```java
String tableNamePattern = "order\\_2026";
// Runtime string contains: order\_2026
```

Do not confuse **escaping in Java source code** with **escaping in metadata searches**:

- `"\\"` in Java is a single runtime backslash character.
- `"order\\_2026"` in Java contains `order` + backslash + `_2026`; JDBC receives the backslash per the driver's convention.

In real code, **obtain the escape string from metadata and build patterns with a helper function**, rather than hand-writing string literals with backslashes and hoping they work on every database.

## 3. Helper Function to Build a Pattern for an Exact Name

When the input is a **literal name**, at least three kinds of substrings must be handled:

1. The escape string provided by the driver itself, if it appears in the name.
2. `%`.
3. `_`.

Processing order is critical: if you chain multiple `String.replace(...)` calls carelessly, a later replacement can re-escape escape characters added by an earlier one.

The helper below scans left to right; if it encounters the escape string itself inside the name, it writes **two copies of the escape string**, and if it encounters a wildcard character, it prepends the escape string.

```java
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.util.Objects;

public final class MetadataPatterns {
    private MetadataPatterns() {
    }

    /**
     * Converts a literal identifier into a search pattern
     * using the escape string provided by DatabaseMetaData.
     */
    public static String literal(String identifier, String escape)
            throws SQLException {

        Objects.requireNonNull(identifier, "identifier");

        // Case where the driver provides no usable escape string.
        if (escape == null || escape.isEmpty()) {
            if (identifier.indexOf('%') >= 0
                    || identifier.indexOf('_') >= 0) {
                throw new SQLFeatureNotSupportedException(
                        "Driver does not provide an escape for metadata patterns");
            }
            return identifier;
        }

        StringBuilder result = new StringBuilder();

        for (int i = 0; i < identifier.length();) {
            if (identifier.startsWith(escape, i)) {
                // An escape char/string belonging to the real name:
                // escape the escape string itself.
                result.append(escape).append(escape);
                i += escape.length();
                continue;
            }

            int cp = identifier.codePointAt(i);
            if (cp == '%' || cp == '_') {
                result.append(escape);
            }
            result.appendCodePoint(cp);
            i += Character.charCount(cp);
        }

        return result.toString();
    }

    /**
     * Search for names starting with a literal prefix:
     * only the trailing % acts as a wildcard.
     */
    public static String startsWith(String prefix, String escape)
            throws SQLException {
        return literal(prefix, escape) + "%";
    }
}
```

For example, if `escape` equals `"\\"`:

```java
String escape = "\\";

System.out.println(MetadataPatterns.literal("order_2026", escape));
// order\_2026

System.out.println(MetadataPatterns.literal("order%archive", escape));
// order\%archive

System.out.println(MetadataPatterns.startsWith("order_", escape));
// order\_%

System.out.println(MetadataPatterns.literal("team\\metrics", escape));
// team\\metrics   (two runtime backslashes, escaping the escape char itself)
```

**Compatibility note:** some drivers or DBMSs vary in how escaping applies to the escape character itself, especially when the escape string is multi-character. Test the helper against real metadata on your target DBMS. When the driver provides no escape, the function avoids silently turning input wildcards into broad searches; for names without wildcards, it can still pass the name directly.

This is a **search pattern** transformation, not a SQL-escaping function for building dynamic queries. Never use the output of `MetadataPatterns.literal(...)` instead of bind parameters or identifier quoting when writing SQL statements.

## 4. Which Methods Take Patterns and Which Take Exact Names?

Not all `String` parameters in `DatabaseMetaData` share the same semantics.

| Method | Pattern Parameters | Non-Pattern Parameters |
|---|---|---|
| `getTables(catalog, schemaPattern, tableNamePattern, types)` | `schemaPattern`, `tableNamePattern` | `catalog`, `types` |
| `getColumns(catalog, schemaPattern, tableNamePattern, columnNamePattern)` | `schemaPattern`, `tableNamePattern`, `columnNamePattern` | `catalog` |
| `getProcedures(catalog, schemaPattern, procedureNamePattern)` | `schemaPattern`, `procedureNamePattern` | `catalog` |
| `getFunctions(catalog, schemaPattern, functionNamePattern)` | `schemaPattern`, `functionNamePattern` | `catalog` |
| `getProcedureColumns(catalog, schemaPattern, procedureNamePattern, columnNamePattern)` | The three parameters suffixed with `Pattern` | `catalog` |
| `getSchemas(catalog, schemaPattern)` | `schemaPattern` | `catalog` |
| `getPrimaryKeys(catalog, schema, table)` | **No pattern parameters** | `catalog`, `schema`, `table` |
| `getIndexInfo(catalog, schema, table, unique, approximate)` | **No pattern parameters** | `catalog`, `schema`, `table` |
| `getImportedKeys(catalog, schema, table)` | **No pattern parameters** | `catalog`, `schema`, `table` |

**Only escape wildcards in parameters that are actually patterns.** For instance, `getPrimaryKeys(null, "public", "order_2026")` expects an exact table name; passing `"order\\_2026"` to `table` may cause the driver to look for a name literally containing a backslash.

Similarly, the `types` parameter of `getTables` is an array of object types like `"TABLE"`, `"VIEW"`; it is not a `LIKE` string. Inspect the table types supported by the driver via `getTableTypes()` if needed, as DBMSs may report distinct types.

### Rules for `null` and Empty Strings

For many metadata methods, JDBC defines special semantics:

- `catalog == null`: do not use catalog to narrow the search.
- `catalog.equals("")`: find objects **without a catalog**, when the driver/DB has that concept.
- `schemaPattern == null`: do not use schema to narrow the search.
- `schemaPattern.equals("")`: find objects **without a schema**.
- For other pattern parameters, `null` usually means no narrowing filter on that name; `""` is an empty pattern, not equivalent to `"%"`.

Read the contract of **each method** before applying a single rule across all parameters. Specifically, `getPrimaryKeys(...)` accepts `schema` and `table` as names, **not `schemaPattern`/`tableNamePattern`**.

For example, `getTables(null, null, "%", null)` can scan a vast number of tables and views visible to the application; whereas `getTables(null, "public", "orders", new String[]{"TABLE"})` is narrower, yet `orders` could still act as a pattern if another table name contains wildcards. When the application needs just one table, pass the known schema, table type, and **escaped name**.

## 5. Complete Example: Checking Whether a Table Exists by Exact Name

The following example uses `DataSource`, `DatabaseMetaData`, `getTables(...)`, and `MetadataPatterns.literal(...)` from section 3. Crucially, **schema and table names are both treated as literals**, and after receiving the `ResultSet`, the code verifies the returned names exactly to avoid broad matches or convention mismatches.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class TableMetadataLookup {
    private TableMetadataLookup() {
    }

    /**
     * catalog = null or schema = null means do not restrict
     * by the corresponding component.
     *
     * tableName must be the actual name as stored by the DB in metadata;
     * not a user-supplied wildcard pattern.
     */
    public static boolean existsTable(
            DataSource dataSource,
            String catalog,
            String schema,
            String tableName) throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();
            String escape = meta.getSearchStringEscape();

            String schemaPattern = schema == null
                    ? null
                    : MetadataPatterns.literal(schema, escape);

            String tablePattern =
                    MetadataPatterns.literal(tableName, escape);

            String[] types = {"TABLE"};

            try (ResultSet rs = meta.getTables(
                    catalog, schemaPattern, tablePattern, types)) {

                while (rs.next()) {
                    String foundCatalog = rs.getString("TABLE_CAT");
                    String foundSchema = rs.getString("TABLE_SCHEM");
                    String foundTable = rs.getString("TABLE_NAME");

                    boolean matchingCatalog = catalog == null
                            || catalog.equals(foundCatalog);
                    boolean matchingSchema = schema == null
                            || schema.equals(foundSchema);

                    if (matchingCatalog && matchingSchema
                            && tableName.equals(foundTable)) {
                        return true;
                    }
                }
            }
        }
        return false;
    }
}
```

Used as follows, once a `dataSource` configured for the driver/DB is provided:

```java
boolean exists = TableMetadataLookup.existsTable(
        dataSource,
        null,           // Do not restrict catalog
        "public",       // Actual schema (e.g., PostgreSQL)
        "order_2026");  // Match literal underscore
```

**Why re-verify `TABLE_NAME`?** `LIKE` pattern matching can be affected by database collation/matching rules and driver quirks. Re-checking the result against the application contract prevents returning `true` for a different name. The example above enforces **case-sensitive metadata name matching** using `String.equals()`. If the application intends case-insensitive matching, explicitly define the policy and DBMS identifier storage rules rather than blindly swapping in `equalsIgnoreCase`.

Also recognize that this is a **snapshot metadata check at lookup time**. A table could be added, dropped, or renamed afterward by another connection. Do not use `existsTable` to replace `SQLException` handling on actual SQL operations or as a DDL synchronization mechanism.

## 6. Prefix Search: Escape the Literal Part, Keep the Intentional Wildcard

Many admin UIs need to list all tables starting with `"audit_"`, such as `audit_events` and `audit_2026`. Passing `"audit_%"` directly causes `_` to match **any single character**, returning `auditXlogs` as well.

To mean "starts with literal string `audit_`", use:

```java
String escape = meta.getSearchStringEscape();
String tableNamePattern =
        MetadataPatterns.startsWith("audit_", escape);

// If escape = "\\", the runtime pattern will be:
// audit\_%
```

`startsWith` escapes `_` in the prefix and **appends only a single `%` at the end** to intentionally match trailing characters.

Sample function to list table names:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public final class TablePrefixSearch {
    private TablePrefixSearch() {
    }

    public static List<String> find(
            DataSource source, String schema, String literalPrefix)
            throws SQLException {

        List<String> found = new ArrayList<>();

        try (Connection connection = source.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();
            String escape = meta.getSearchStringEscape();

            String schemaPattern = schema == null
                    ? null
                    : MetadataPatterns.literal(schema, escape);
            String tablePattern =
                    MetadataPatterns.startsWith(literalPrefix, escape);

            try (ResultSet rs = meta.getTables(
                    null, schemaPattern, tablePattern,
                    new String[]{"TABLE"})) {

                while (rs.next()) {
                    String actualSchema = rs.getString("TABLE_SCHEM");
                    String actualName = rs.getString("TABLE_NAME");

                    if ((schema == null || schema.equals(actualSchema))
                            && actualName != null
                            && actualName.startsWith(literalPrefix)) {
                        found.add(actualName);
                    }
                }
            }
        }
        return found;
    }
}
```

Example invocation in an application:

```java
List<String> names = TablePrefixSearch.find(
        dataSource, "public", "audit_");
```

`List<String>` here holds only table names, so when searching across **multiple schemas**, duplicate names can appear. If the application needs full disambiguation, return a structure containing `TABLE_CAT`, `TABLE_SCHEM`, and `TABLE_NAME` rather than `TABLE_NAME` alone.

**Do not inject `clearParameters()`, `getMoreResults()`, or `Statement.executeQuery()` into this pattern:** these are `DatabaseMetaData` and `ResultSet` operations; the metadata API dispatches the right queries via the driver. When using `PreparedStatement` to query business data, continue binding parameters normally.

## 7. Filtering Columns with `getColumns()`: Escape Both Table Name and Column Name

`DatabaseMetaData.getColumns(catalog, schemaPattern, tableNamePattern, columnNamePattern)` supports patterns in all three parameters after catalog.

Suppose you want to look up the SQL type of column `created_at` in table `order_2026`. Passing those two names directly treats each underscore as a wildcard. Better:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;

public static void showColumnType(
        Connection connection,
        String schema,
        String table,
        String column) throws SQLException {

    DatabaseMetaData meta = connection.getMetaData();
    String escape = meta.getSearchStringEscape();

    String schemaPattern =
            MetadataPatterns.literal(schema, escape);
    String tablePattern =
            MetadataPatterns.literal(table, escape);
    String columnPattern =
            MetadataPatterns.literal(column, escape);

    try (ResultSet rs = meta.getColumns(
            null, schemaPattern, tablePattern, columnPattern)) {

        while (rs.next()) {
            String foundTable = rs.getString("TABLE_NAME");
            String foundColumn = rs.getString("COLUMN_NAME");
            String foundSchema = rs.getString("TABLE_SCHEM");

            if (!schema.equals(foundSchema)
                    || !table.equals(foundTable)
                    || !column.equals(foundColumn)) {
                continue;
            }

            int jdbcType = rs.getInt("DATA_TYPE");
            String databaseType = rs.getString("TYPE_NAME");
            int position = rs.getInt("ORDINAL_POSITION");

            System.out.println(
                    foundColumn + " at #" + position
                    + ": JDBC type=" + jdbcType
                    + ", DB type=" + databaseType);
        }
    }
}
```

The snippet above is a static method usable inside a Java class that relies on the `MetadataPatterns` helper defined earlier. Every `ResultSet` is closed via `try-with-resources`; `Connection` is owned by the caller and must be closed afterward. Results can include multiple same-named columns from different tables/schemas if pattern parameters are not narrowed properly.

To fetch **all columns of a table**, use `columnNamePattern = "%"` when you want an explicit match-all wildcard, or `null` when the method contract allows omitting column name filtering. Never pass `MetadataPatterns.literal("%", escape)` because that asks for a **column name containing a literal `%` character**, not all columns.

## 8. Catalog, Schema, and Identifier Case: Why Proper Escaping Might Still Find Nothing

### 8.1. Catalog Is Not Schema

In JDBC, `catalog` and `schema` represent different identifier levels, though how DBMSs use them depends on the database system.

- **PostgreSQL:** databases usually map to catalogs in metadata; schemas may be `public` or an application schema.
- **MySQL:** database names are usually exposed as catalogs, while schemas in metadata may not be used the same way as in PostgreSQL, depending on driver and settings.
- **Oracle:** schema names usually correspond to the owning user; catalog rules may differ.

Do not copy `catalog=null, schema="public"` across all DBMSs by default. Determine the actual catalog/schema values returned by the driver:

```java
DatabaseMetaData meta = connection.getMetaData();

try (ResultSet rs = meta.getTables(
        null, null, "order%", new String[]{"TABLE"})) {

    while (rs.next()) {
        System.out.println(
                "catalog=" + rs.getString("TABLE_CAT")
                + ", schema=" + rs.getString("TABLE_SCHEM")
                + ", table=" + rs.getString("TABLE_NAME"));
    }
}
```

This snippet intentionally uses a broad wildcard to **explore** during development; in normal requests, restrict the lookup scope. Do not assume `catalog=null` necessarily means "current database" on every driver: per the metadata contract, it usually means do not filter by catalog.

### 8.2. Uppercase, Lowercase, and Quoted Names

The same SQL `CREATE TABLE Orders (...)` can be stored by a DBMS in metadata as `ORDERS`, `orders`, or another value per DBMS rules. Quoted identifiers such as `"Orders"` in PostgreSQL/Oracle can preserve casing differently from unquoted identifiers.

JDBC allows asking the driver about identifier storage rules:

```java
DatabaseMetaData meta = connection.getMetaData();

System.out.println(
        "storesUpperCaseIdentifiers="
        + meta.storesUpperCaseIdentifiers());

System.out.println(
        "storesLowerCaseIdentifiers="
        + meta.storesLowerCaseIdentifiers());

System.out.println(
        "storesMixedCaseIdentifiers="
        + meta.storesMixedCaseIdentifiers());

System.out.println(
        "storesMixedCaseQuotedIdentifiers="
        + meta.storesMixedCaseQuotedIdentifiers());
```

These APIs describe database capabilities and rules for **identifiers**. For accurate lookups, pass **names in the form stored/displayed in metadata**. Do not blindly call `toUpperCase()` or `toLowerCase()` on every identifier, especially if the database supports case-sensitive quoted names.

### 8.3. `getIdentifierQuoteString()` Does Not Replace `getSearchStringEscape()`

These two APIs serve distinct purposes:

| API | What Is It Used For? | Example |
|---|---|---|
| `getSearchStringEscape()` | Escaping `%`, `_` wildcards in **metadata search patterns** | `order\_2026` if escape is `\` |
| `getIdentifierQuoteString()` | Asking for the delimiter quoting identifiers in DBMS SQL syntax | `"order_2026"` on a DB using quote char `"` |

For example, `getTables(null, "public", "\"order_2026\"", types)` does **not** mean look up table `order_2026` that was quoted in SQL: the double quotes here are treated as literal characters in the pattern, causing the lookup to fail to match.

Similarly, never use `getSearchStringEscape()` to turn a user-entered table name into SQL like `SELECT * FROM ...`. When constructing SQL with dynamic identifiers, whitelist/validate identifiers and quote/escape per the DBMS's SQL syntax; **data values** must go through `PreparedStatement` with `?`. That is a separate problem from metadata patterns.

## 9. `null`, `""`, and `"%"` for Pattern Parameters

Several metadata bugs stem from treating these three values as interchangeable.

| Value | Typical Intent in *Pattern* Parameters | Notes |
|---|---|---|
| `null` | **Do not use this attribute to narrow results** (if allowed by the method) | Useful when schema or name is unknown |
| `""` | Empty pattern or objects **without a schema** depending on parameter and API contract | Not synonymous with wildcard; may return nothing |
| `"%"` | Matches any applicable name string | Still a **pattern condition**; can cause broad metadata scans |
| `"_"` | Matches names exactly one character long | Not "all names" |
| `MetadataPatterns.literal("_", escape)` | Matches names containing a literal `_` | Requires driver escape support |

Example:

```java
// All table names across all schemas the driver allows querying:
meta.getTables(null, null, "%", null);

// Find table literally named "orders_2026" in a known schema:
meta.getTables(
        null,
        MetadataPatterns.literal("public", escape),
        MetadataPatterns.literal("orders_2026", escape),
        new String[]{"TABLE"});
```

`meta` and `escape` in this example come from `connection.getMetaData()` and `meta.getSearchStringEscape()`. When DBMSs use different catalog/schema conventions, choose appropriate values. Do not assume every database exposes names in the exact casing your code sends.

In particular, `types == null` in `getTables` requests no filtering by object type per the JDBC contract; do not confuse it with a null table name. An empty `types` array is also not necessarily equivalent to `null` across all drivers.

## 10. Table Names Containing the Escape Character Itself

An identifier can contain the very character the driver uses to escape metadata patterns, if the DBMS permits creating that name with appropriate quoting. For instance, on a driver whose escape is backslash, a table literally named `team\metrics` needs a pattern with **two runtime backslashes** so the backslash in the name is not interpreted as escaping the next character.

`MetadataPatterns.literal(...)` handles this case via:

```java
if (identifier.startsWith(escape, i)) {
    result.append(escape).append(escape);
    i += escape.length();
    continue;
}
```

The difference between **one** and **two** runtime backslashes is easily obscured by Java source literals, JSON, logs, or SQL tools. When debugging, inspect individual characters/code points rather than just staring at printed strings:

```java
String runtimePattern = MetadataPatterns.literal(
        "team\\metrics", "\\");

for (int i = 0; i < runtimePattern.length(); i++) {
    char ch = runtimePattern.charAt(i);
    System.out.printf("%d : U+%04X%n", i, (int) ch);
}
```

This example inspects the **runtime string** received by JDBC. When hand-writing a SQL `LIKE` literal in a database admin tool, additional SQL string literal escaping and `ESCAPE` clause rules may apply. That is why you should not deduce JDBC metadata escaping simply by copying a pattern from Java into a SQL console without accounting for database string syntax.

## 11. A Repeatable Test Example

On PostgreSQL (in an isolated test environment), create these tables:

```sql
CREATE SCHEMA IF NOT EXISTS metadata_lab;

CREATE TABLE metadata_lab."order_2026" (
    id BIGINT PRIMARY KEY,
    created_at TIMESTAMP
);

CREATE TABLE metadata_lab."orderX2026" (
    id BIGINT PRIMARY KEY
);

CREATE TABLE metadata_lab."order%archive" (
    id BIGINT PRIMARY KEY
);
```

Names are placed inside `"..."` to clearly demonstrate the differences; execute with privileges and schema suited to your test environment.

Next, test via JDBC:

| Metadata Query | Expected Result on Sample Data |
|---|---|
| `getTables(null, literal("metadata_lab", escape), "order_2026", {"TABLE"})` | May return **two** tables: `order_2026` and `orderX2026` |
| `getTables(null, literal("metadata_lab", escape), literal("order_2026", escape), {"TABLE"})` | Returns **one** table: `order_2026` |
| `getTables(null, literal("metadata_lab", escape), startsWith("order_", escape), {"TABLE"})` | Returns names starting with literal `order_` |
| `getTables(null, literal("metadata_lab", escape), literal("order%archive", escape), {"TABLE"})` | Returns the table with a literal `%` |
| `getColumns(null, literal("metadata_lab", escape), literal("order_2026", escape), literal("created_at", escape))` | Returns the exact `created_at` column of `order_2026` |

In the table, `escape` is the actual value from `getSearchStringEscape()` and `literal`/`startsWith` are the methods defined in section 3. These descriptions represent **test expectations** on drivers properly supporting escaping; always check the actual returned list rather than assuming.

You can use a JUnit test with a test `DataSource`:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

// Inside a @Test method with a configured test dataSource:
assertTrue(TableMetadataLookup.existsTable(
        dataSource, null, "metadata_lab", "order_2026"));

assertTrue(TableMetadataLookup.existsTable(
        dataSource, null, "metadata_lab", "order%archive"));

assertFalse(TableMetadataLookup.existsTable(
        dataSource, null, "metadata_lab", "orderZ2026"));
```

If the third assertion returns `true`, the code likely passed pattern `order_2026` without verifying actual `TABLE_NAME`, or is filtering names with wrong semantics. An extra test should use a schema containing `_`, such as `metadata_lab`, and add a second schema differing only at the wildcard position to ensure `schemaPattern` is also escaped.

## 12. Performance and Safety When Users Search Metadata

Metadata lookups are not only for IDEs or admin tools; a multi-tenant system may use metadata to verify schemas/tables before executing SQL. When accepting user input:

1. **Separate lookup modes.** "Exact name" mode must call `literal(...)`; "prefix" mode escapes the prefix before appending `%`. Never let user input silently act as a wildcard.
2. **Restrict catalog/schema and object types.** Avoid querying `getTables(null, null, "%", null)` on the hot path of an HTTP request when only one table is needed.
3. **Do not use metadata as an authorization mechanism.** Driver results depend on the DB account's privileges and DBMS policies; verifying existence does not mean an application user is permitted to access it.
4. **Close ResultSets promptly.** Metadata queries can hold underlying DB statements and resources; use `try-with-resources` for both `ResultSet` and connections.
5. **Avoid redundant metadata calls.** Relatively stable schema info can be cached if the application manages invalidation when migrations/DDL change.
6. **Log conservatively.** Log generated patterns, selected schema, driver version, and result counts if needed for diagnostics; never log connection credentials or sensitive data.
7. **Do not assume all names are visible.** Some DBMSs/drivers list only objects the user has privileges on, or handle system schemas differently.
8. **Do not concatenate table names from metadata directly into unchecked SQL.** Lookup results are still data; maintain an identifier allowlist/quoting policy when generating executable queries.

If you need extensive structural details, `DatabaseMetaData` offers specialized methods like `getColumns`, `getPrimaryKeys`, `getImportedKeys`, and `getIndexInfo`. Only APIs accepting pattern parameters need wildcard escaping; avoid writing a generic helper that blindly escapes **every** `String` parameter regardless of API.

## 13. Common Mistakes and Fixes

| Symptom | Common Cause | How to Fix |
|---|---|---|
| Searching `order_2026` also matches `orderX2026` | `_` interpreted as wildcard | Escape the name using `getSearchStringEscape()` |
| Searching a table with `%` returns many names | `%` matching multiple characters | Escape `%` in literal names |
| Table not found even though direct SQL queries work | Wrong catalog/schema or casing rules | Check `TABLE_CAT`, `TABLE_SCHEM`, `TABLE_NAME`, and driver identifier casing |
| Escaping works for `getTables`, but `getPrimaryKeys` misses the table | `table` parameter of `getPrimaryKeys` is an exact name | Pass the raw name without pattern escaping |
| Prefix `audit_` returns `auditXlogs` | Forgot to escape `_` in the prefix | `literal("audit_", escape) + "%"` |
| Name containing a backslash fails to match | Driver escape character appears inside the identifier | Escape the escape character itself; inspect the runtime pattern |
| Using `getIdentifierQuoteString()` as a `LIKE` escape | Confusing identifier quoting with search escaping | Use `getSearchStringEscape()` for metadata patterns |
| Using regex `.*` or glob `*` as wildcards | JDBC metadata uses `%` and `_` | Translate search intent to proper pattern syntax |
| API returns huge results / runs slowly | Using overly broad `%` without schema/type filters | Narrow search scope; avoid repeating on hot requests |
| Schema name contains `_` and lookup fails | Escaped table name only, forgot `schemaPattern` | Escape **every pattern parameter** derived from literal names |
| Metadata `ResultSet` fails after connection closes | Returning live result set outside resource scope | Materialize needed info before closing |
| Works in one environment, fails in another | Different driver, case-folding, or catalog/schema | Run integration tests and check per-DBMS metadata rules |

## 14. Checklist for JDBC Projects

Before shipping metadata lookup features in an application, verify:

- Is the input an **exact name**, a **literal prefix**, or an **intentional user-supplied pattern**?
- Did you call `DatabaseMetaData.getSearchStringEscape()` instead of hardcoding `\`?
- Are `%`, `_`, and the escape character itself escaped when present inside an object name?
- Have you identified which parameters **end in Pattern** and avoided escaping exact-name parameters by mistake?
- Are `null`, `""`, and `"%"` used per each method's contract?
- Are catalog, schema, and table types narrowed appropriately for the active DBMS?
- Have you accounted for case rules and quoted identifiers per real metadata?
- Are `ResultSet`/connection managed with `try-with-resources`, avoiding returning live `ResultSet`s from DAOs?
- Do you verify actual returned names (`TABLE_NAME`, `TABLE_SCHEM`, `COLUMN_NAME`) when business logic requires an exact name?
- Have you run tests with names containing `_`, `%`, escape characters, mixed casing, and distinct schemas on a real driver?

## Summary

- **`%`** stands for zero or more characters, and **`_`** stands for exactly one character in **JDBC metadata search patterns**.
- **`getSearchStringEscape()`** supplies the escape string for matching `%`/`_` literally; do not assume every driver uses backslash.
- **`getTables`, `getColumns`, and several other APIs accept pattern parameters**; meanwhile `getPrimaryKeys`, `getIndexInfo`, and `getImportedKeys` take exact object names.
- **Exact names must be escaped before passing to pattern parameters**. For prefix searches, escape the prefix first, then append the intentional `%`.
- **Identifier quoting and metadata pattern escaping are separate problems.** `getIdentifierQuoteString()` does not substitute for `getSearchStringEscape()`.
- **Catalog, schema, casing, and access privileges** all affect results; do not rely on patterns alone to verify exact names.
- **Close resources and test on real JDBC drivers** to avoid bugs caused by DBMS differences or partial metadata support.

Handling search patterns properly enables JDBC tools to look up tables, columns, and routines accurately, avoid overly broad metadata scans, and keep schema inspection logic reliable across different databases.
