# DatabaseMetaData and Feature Support Discovery

## 1. What Is DatabaseMetaData Used For?

A Java application may connect to multiple database management systems (DBMS): PostgreSQL, MySQL, Oracle Database, SQL Server, or another DBMS. These systems share JDBC yet **do not share identical features, data types, limits, naming rules, schema metadata, and statement behaviors**. A JDBC driver may also supplement, emulate, or restrict a DBMS capability.

`java.sql.DatabaseMetaData` is the **standard contract** for an application to ask the driver/DBMS about:

- Database product name and version; driver name, version, and reported JDBC level.
- Support for transactions, savepoints, batch updates, generated keys, stored procedures, result-set types/concurrency, isolation levels, etc.
- How to use catalogs, schemas, identifier quoting, wildcard escaping, and name/type limits.
- Existing objects: catalogs, schemas, tables, views, columns, primary keys, foreign keys, indexes, data types, etc.
- Differences that affect schema admin tools, import/export utilities, code generators, and query builders running across multiple DBMSs.

**Remember:** a `DatabaseMetaData` object describes the capabilities of **the driver + DBMS pair currently used by this `Connection`**, not a universal truth across all drivers from the same vendor or every connection in a database cluster. Oracle Java SE 26 describes the API in this exact sense.

### Learning Objectives

1. Obtain `DatabaseMetaData` from an open `Connection` and read version info properly.
2. Branch logic based on `supportsTransactions`, `supportsBatchUpdates`, `supportsSavepoints`, `supportsResultSetType`, and `supportsResultSetConcurrency`.
3. Read tables/columns/keys from metadata `ResultSet`s; handle `null`, patterns, `getSearchStringEscape`, and resource closing.
4. Understand that **metadata reflects reported capabilities**, not a guarantee that every SQL statement or feature will always succeed.
5. Run a Java 17+ demo **without an external database** to test capability-detection logic; then use a real inspector with `DataSource` once a driver and database are configured.

### Position of the API in JDBC History

`DatabaseMetaData` has existed since **JDBC 1.1**, i.e., **before Java 6/JDBC 4.0**. Methods for generated keys, savepoints, JDBC versions, and holdability were added across various JDBC releases; JDBC 4.1 (Java 7) also added `getPseudoColumns` and `generatedKeyAlwaysReturned`. Therefore **never claim `DatabaseMetaData` was newly created in JDBC 4.0**.

This lesson belongs to the Java 6/JDBC track yet teaches only **contracts still supported in modern JDKs**. Examples use Java 17+ and try-with-resources (JDBC 4.1/Java 7+). Do not use `Class.forName` as a mandatory default step for every driver, and do not hardcode one vendor's behavior as a universal rule.

## 2. Obtaining Metadata from a Connection

Standard approach:

~~~java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import javax.sql.DataSource;

// Snippet inside a method receiving DataSource source:
try (Connection connection = source.getConnection()) {
    DatabaseMetaData meta = connection.getMetaData();
    System.out.println(meta.getDatabaseProductName());
    System.out.println(meta.getDriverName());
}
~~~

This is an **illustrative snippet**, not a standalone program with `main`; it requires a properly configured `DataSource` backed by a real driver/DBMS.

Typical flow:

~~~text
DataSource / DriverManager
        |
        v
Open Connection
        |
        +--> connection.getMetaData()
        |           |
        |           +--> DBMS and driver info
        |           +--> supports... (boolean)
        |           +--> getTables/getColumns/getPrimaryKeys...
        |                           |
        |                           v
        |                        ResultSet
        |                           |
        |                           v
        |                     Read + close cursor
        |
        +--> Use discovered capabilities to pick SQL/features
        |
        v
Close logical Connection (return to pool if pooled)
~~~

**Do not `new DatabaseMetaData()` yourself**: it is an **interface** implemented by the driver and returned via `Connection.getMetaData()`.

### 2.1. Lifetime and Cost

Some metadata calls may send queries to the DBMS over the network, especially methods listing schemas/tables/columns. Therefore:

- Retrieve metadata while the `Connection` is still valid.
- Close metadata `ResultSet`s via try-with-resources.
- Do not call `getTables(...)` on every request if the schema rarely changes.
- You may cache an **application-built snapshot**, with a refresh/invalidation policy when schema or driver versions change; never store an open `ResultSet` in a cache.
- Scope discovery to the necessary catalog/schema/table, because DB permissions and huge metadata catalogs can make full scans very expensive.
- Do not assume one connection's metadata describes **every other connection** when a system uses multiple tenants, pools, replicas, or driver versions.

### 2.2. DriverManager or DataSource?

`DatabaseMetaData` works on `Connection`s from both `DriverManager` and `DataSource`. In production applications, `DataSource` is generally preferred because it integrates configuration, pooling, and transaction management; `DriverManager` remains valid for small tools and labs.

Do not spin up dozens of physical connections just because this lesson discusses feature discovery, merely to probe each `supports...` flag. Instead use an appropriate connection from a pool/repository and measure metadata query cost on the real system.

## 3. Methods for Identifying the Database and Driver

| Method | Result | Key distinction |
| --- | --- | --- |
| `getDatabaseProductName()` | DBMS product name | Often vendor-branded; not a stable ID for picking all SQL |
| `getDatabaseProductVersion()` | DBMS version string | Usually vendor-specific; do not brittle-parse it to decide features |
| `getDatabaseMajorVersion()/getDatabaseMinorVersion()` | DBMS version components | Only the DB version, not the JDBC driver version |
| `getDriverName()` | JDBC driver name | Drivers or wrappers may report different names |
| `getDriverVersion()` | Driver version string | Not synonymous with DB server version |
| `getDriverMajorVersion()/getDriverMinorVersion()` | Driver version components | Read per driver |
| `getJDBCMajorVersion()/getJDBCMinorVersion()` | JDBC version the driver claims to support | Insufficient to prove every optional feature works |
| `getURL()` | JDBC URL | Can contain sensitive info; restrict logging |
| `getUserName()` | Database connection user name | Can reveal identities or business secrets; do not log casually |
| `getIdentifierQuoteString()` | DB's SQL identifier quote string | May be a space `" "` when quoting identifiers is unsupported |

Just because the JDK has newer JDBC APIs does not mean the active driver supports a given feature. Similarly, a driver claiming JDBC 4.x does not prove `SQLXML`, `RowId`, scrollable/updatable `ResultSet`s, or all transaction isolation modes are compatible.

### 3.1. Do Not Use Vendor Name as a Feature Flag When Specific `supports...` Exists

Anti-example:

~~~java
// Do not infer savepoint capability merely from product name.
boolean savepoints = meta.getDatabaseProductName().contains("VendorX");
~~~

This is an **anti-example snippet**, with `meta` being an existing `DatabaseMetaData` variable. That code breaks easily across driver versions, wrappers, or DBMS configurations.

Better:

~~~java
boolean savepoints = meta.supportsSavepoints();
~~~

Yet checking a feature flag is still only the **branch-selection step**: at execution time you may still receive `SQLException` or `SQLFeatureNotSupportedException` and must handle, roll back, or respond per business rules.

## 4. Discovering Transaction Support

Methods worth learning:

| API | Question answered |
| --- | --- |
| `supportsTransactions()` | Does the DBMS/driver support transactions? |
| `supportsSavepoints()` | Are JDBC `Savepoint`s supported? |
| `supportsTransactionIsolationLevel(int level)` | Is a specific isolation level supported? |
| `getDefaultTransactionIsolation()` | Default isolation level reported by metadata? |
| `supportsDataDefinitionAndDataManipulationTransactions()` | Can DDL and DML coexist in one transaction? |
| `supportsDataManipulationTransactionsOnly()` | DML-only transactions? |
| `dataDefinitionCausesTransactionCommit()` | Can DDL cause an implicit commit? |
| `dataDefinitionIgnoredInTransactions()` | Is DDL inside a transaction ignored? |

Isolation constants live in `java.sql.Connection`:

~~~java
Connection.TRANSACTION_READ_UNCOMMITTED
Connection.TRANSACTION_READ_COMMITTED
Connection.TRANSACTION_REPEATABLE_READ
Connection.TRANSACTION_SERIALIZABLE
~~~

These are **reference constants**, not a standalone source file.

### 4.1. Conditionally Choosing Savepoints

~~~java
if (meta.supportsTransactions() && meta.supportsSavepoints()) {
    // Can try transaction + savepoints with a real Connection.
} else {
    // Choose a workflow not relying on savepoints,
    // or report that the required feature is unsupported.
}
~~~

**Illustrative snippet**; `meta` is only metadata. Never assume "if savepoints are missing, just skip partial rollback and logic remains fine": if the application **requires** partial rollback, reject the operation or redesign transaction boundaries.

On a real connection, savepoints must be created inside a transaction and generally cannot be used under auto-commit. You can call `connection.setSavepoint()`, `rollback(savepoint)`, and `releaseSavepoint(savepoint)` if DB/driver support allows. Watch out for DDL semantics, nested operations, and framework transaction managers.

### 4.2. Metadata Does Not Replace ACID Testing

`supportsTransactions() == true` does not prove every use case gets the isolation/durability you imagine. A DB may implement MVCC, specific read phenomena, or distinct isolation semantics. Use `supportsTransactionIsolationLevel(...)` to verify API-level support, then run **integration tests** matching your workload with multiple connections, concurrent transactions, and network failures.

Do not change isolation levels on a connection just borrowed from a pool and forget to restore it or control transaction lifecycle; for framework-managed transactions, use the framework's corresponding API.

## 5. Batch Updates and Generated Keys

### 5.1. supportsBatchUpdates()

~~~java
boolean batching = meta.supportsBatchUpdates();
~~~

If `true`, the driver reports supporting batch updates, typically via `Statement.addBatch/executeBatch` and `PreparedStatement.addBatch/executeBatch`.

**Does NOT mean:**

- All SQL in the batch executes as an atomic transaction.
- The driver will run faster than every alternative.
- Every row yields an exact update count.
- The network driver collapses everything into one round-trip.
- An `executeBatch` failure makes the DB automatically roll back everything.

Batches can throw `BatchUpdateException`, with an update-count array containing special values `Statement.SUCCESS_NO_INFO` and `Statement.EXECUTE_FAILED` per contract. To guarantee atomicity, use an **explicit transaction** when supported, handle errors/rollbacks, and understand per-statement outcomes if the connection drops.

### 5.2. supportsGetGeneratedKeys()

~~~java
boolean generatedKeys = meta.supportsGetGeneratedKeys();
~~~

When `true`, the driver reports it can retrieve auto-generated keys after an insert, e.g., `Connection.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)` and `PreparedStatement.getGeneratedKeys()`.

**Does NOT mean** the DB always generates IDs, every statement returns keys, or key ordering/counts match across vendors. Exact schema, SQL, and driver support are required. `supportsGetGeneratedKeys` has been a JDBC capability **since JDBC 3.0**, not introduced in JDBC 4.0.

## 6. ResultSet: Type, Concurrency, and Holdability

### 6.1. supportsResultSetType

Key constants:

| Constant | Meaning |
| --- | --- |
| `ResultSet.TYPE_FORWARD_ONLY` | Cursor moves forward only; most common choice |
| `ResultSet.TYPE_SCROLL_INSENSITIVE` | Can scroll forward/backward; does not reflect external data changes as defined by type |
| `ResultSet.TYPE_SCROLL_SENSITIVE` | May reflect some external changes as supported by driver/DB |

Check:

~~~java
boolean canScroll = meta.supportsResultSetType(
        ResultSet.TYPE_SCROLL_INSENSITIVE);
~~~

**Do not infer scrollable = updatable.** A result set can be scrollable yet strictly read-only.

### 6.2. supportsResultSetConcurrency

To request the exact **combination** of type and concurrency, use:

~~~java
boolean canUpdateScrollable =
        meta.supportsResultSetConcurrency(
            ResultSet.TYPE_SCROLL_INSENSITIVE,
            ResultSet.CONCUR_UPDATABLE);
~~~

This is a **snippet** requiring `meta`. If `false`, use the simpler `TYPE_FORWARD_ONLY + CONCUR_READ_ONLY` if supported, or execute `UPDATE/DELETE` via `PreparedStatement` rather than an updatable `ResultSet`.

Even when `true`, updatability of a specific query depends on SQL (joins/aggregates), column types, primary keys, and the driver. Metadata describes **general support for the combination**, not a guarantee every query allows `updateRow()`.

### 6.3. Holdability

`supportsResultSetHoldability(int holdability)` and `getResultSetHoldability()` tell whether cursors can stay open across commit:

- `ResultSet.HOLD_CURSORS_OVER_COMMIT`.
- `ResultSet.CLOSE_CURSORS_AT_COMMIT`.

Do not use a cursor after transaction commit if the driver closed it. In tools reading large datasets, fetch strategy, transaction scope, and resource closing should be verified via driver/DB integration tests rather than trusting constant names alone.

## 7. Schema Discovery: Important Metadata Tables

One of the strongest applications of `DatabaseMetaData` is **discovering schemas of databases whose vendor is not known upfront**.

| API | Discovers | Common columns read from ResultSet |
| --- | --- | --- |
| `getCatalogs()` | Catalogs | `TABLE_CAT` |
| `getSchemas()` / `getSchemas(catalog, schemaPattern)` | Schemas | `TABLE_SCHEM`, `TABLE_CATALOG` |
| `getTableTypes()` | Table types | `TABLE_TYPE` |
| `getTables(catalog, schemaPattern, tableNamePattern, types)` | Filtered tables/views | `TABLE_CAT`, `TABLE_SCHEM`, `TABLE_NAME`, `TABLE_TYPE` |
| `getColumns(catalog, schemaPattern, tableNamePattern, columnNamePattern)` | Columns | `COLUMN_NAME`, `DATA_TYPE`, `TYPE_NAME`, `COLUMN_SIZE`, `NULLABLE`, `IS_NULLABLE`, `ORDINAL_POSITION` |
| `getPrimaryKeys(catalog, schema, table)` | Primary key | `COLUMN_NAME`, `KEY_SEQ`, `PK_NAME` |
| `getImportedKeys(catalog, schema, table)` | Foreign keys referenced by table | `PKTABLE_NAME`, `PKCOLUMN_NAME`, `FKTABLE_NAME`, `FKCOLUMN_NAME`, `KEY_SEQ` |
| `getExportedKeys(catalog, schema, table)` | Foreign keys from other tables referencing this table's PK | Corresponding PK/FK columns |
| `getIndexInfo(catalog, schema, table, unique, approximate)` | Indexes | `INDEX_NAME`, `NON_UNIQUE`, `ORDINAL_POSITION`, `COLUMN_NAME` |
| `getTypeInfo()` | Supported DB SQL types | `TYPE_NAME`, `DATA_TYPE`, and other type metadata |
| `getProcedures/getProcedureColumns`, `getFunctions/getFunctionColumns` | Stored procedures/functions | Name, schema, parameters, types |

### 7.1. Metadata ResultSets Have Their Own Column Contract

~~~java
try (ResultSet tables = meta.getTables(
        catalog, schemaPattern, "%", new String[]{"TABLE"})) {
    while (tables.next()) {
        String schema = tables.getString("TABLE_SCHEM");
        String table = tables.getString("TABLE_NAME");
        System.out.println(schema + "." + table);
    }
}
~~~

This is an **illustrative snippet** inside a method taking `meta`, `catalog`, and `schemaPattern`. Results in a real DB **depend on access permissions and existing schemas**. Never treat the fake demo's sample stdout as applicable to every DB.

`getTables(...)` returns a `ResultSet` defined by the metadata method, with **standard column labels**. Drivers may append vendor-specific columns. When metadata is unavailable for a request, the API may return an **empty `ResultSet`**; never take 0 rows as absolute proof the schema does not exist or that the application has permission to see all objects.

Columns `TABLE_SCHEM` and `TABLE_CAT` can be `null`. Use standard column labels rather than relying on column positions or assumptions about schema names.

### 7.2. Column Metadata: SQL Types and Nullability

`getColumns(...)` includes:

- `DATA_TYPE`: int code matching `java.sql.Types` constants, such as `Types.INTEGER`, `Types.VARCHAR`, `Types.BIGINT`.
- `TYPE_NAME`: **DBMS-specific** SQL type name, which can vary across vendors.
- `COLUMN_SIZE`, `DECIMAL_DIGITS`, `CHAR_OCTET_LENGTH`: size/precision by type; do not use one formula for all.
- `NULLABLE`: constants `DatabaseMetaData.columnNoNulls`, `columnNullable`, `columnNullableUnknown`.
- `IS_NULLABLE`: typically `YES`, `NO`, or empty string if unknown.
- `ORDINAL_POSITION`: column position in the table (1-based).

**Do not confuse** SQL `NULL` with Java `null` on a metadata field. When calling `getInt` on a metadata column that can hold SQL NULL, call `rs.wasNull()` to distinguish it from 0 when the contract requires it.

### 7.3. Key Metadata

`getPrimaryKeys` returns multiple rows if the primary key is composite, ordered/sequenced with `KEY_SEQ`. Never assume every table has a single-column PK.

`getImportedKeys` describes FKs where the given table is the **foreign-key table**; `getExportedKeys` shows where other tables reference this table's primary key. Handle composite keys, schemas/catalogs, and `UPDATE_RULE/DELETE_RULE` instead of naively joining two column names as strings.

### 7.4. Table Types Are Not Just TABLE

Some DBs return `TABLE`, `VIEW`, `SYSTEM TABLE`, `GLOBAL TEMPORARY`, or other vendor-specific names. To locate a specific kind, you can first read `getTableTypes()` and filter with `getTables(..., new String[]{"TABLE"})`. Omitting `types` or passing `null` means **do not restrict by table type**, which can return many unwanted objects.

## 8. Patterns, Catalogs, Schemas, and Identifier Quoting

Methods like `getTables/getColumns` accept `schemaPattern`, `tableNamePattern`, and `columnNamePattern`.

### 8.1. Distinguishing null, Empty String, and Wildcards

Per Javadoc:

| Argument | Meaning |
| --- | --- |
| `null` for catalog/schema criterion | **Do not use this criterion to narrow the search** |
| `""` for catalog/schema criterion | Find objects **without a catalog/schema** per corresponding contract |
| `"%"` in a *pattern* | 0 or more arbitrary characters |
| `"_"` in a *pattern* | Exactly one arbitrary character |
| `"customer%"` | Names starting with `customer` |
| `"customer_2026"` | `_` can act as a wildcard, **not a literal underscore** |

Avoid calling `getTables(null,null,"%",null)` on databases with millions of objects on every HTTP request. Scope permissions, schemas, table types, and row limits appropriately.

### 8.2. Escaping Literal Wildcards via getSearchStringEscape

If an actual table name is `order_%`, passing `"order_%"` directly treats it as a **pattern** and may match many other names. `meta.getSearchStringEscape()` reports the DBMS string used to escape metadata search wildcards. For example, the mock returns a backslash:

~~~text
Input literal:        order_%
Search pattern:       order\_\%
~~~

The function below appears in the runnable demo, also escaping the escape token itself if the literal contains it:

~~~java
static String literalPattern(DatabaseMetaData meta, String literal)
        throws SQLException {
    String escape = meta.getSearchStringEscape();
    if (escape == null || escape.isEmpty()) {
        throw new SQLFeatureNotSupportedException("No metadata pattern escape");
    }
    StringBuilder out = new StringBuilder();
    for (int i = 0; i < literal.length();) {
        if (literal.startsWith(escape, i)) {
            out.append(escape).append(escape);
            i += escape.length();
        } else {
            char ch = literal.charAt(i++);
            if (ch == '%' || ch == '_') out.append(escape);
            out.append(ch);
        }
    }
    return out.toString();
}
~~~

This is a **method snippet** inside `MetadataContractsDemo`. It shows how to escape wildcards **for metadata search patterns**, **not how to escape SQL values**.

If the driver returns an empty/unsupported escape string, never silently claim the pattern was escaped; reject pattern-based exact matching or implement an appropriate strategy like bounded scanning followed by application-side literal comparison.

### 8.3. getIdentifierQuoteString Is Not Universal SQL Escaping

`getIdentifierQuoteString()` returns the SQL identifier quote string (which may be `" "` when identifier quoting is unsupported). Some DBs use `"`, others use different delimiters.

**Do not mix up three things:**

1. **Metadata search pattern escaping:** `getSearchStringEscape()`, when names contain `%` or `_`.
2. **SQL identifier quoting:** table/schema/column names in SQL, following vendor/JDBC identifier rules.
3. **SQL value binding:** `PreparedStatement.setString/...?` to pass data, **never manual quoting/escaping via string concatenation**.

If a table or column name comes from user input, **never** simply wrap `getIdentifierQuoteString` around the input and assume it is safe; use allowlisting/validation and handle embedded quotes/qualified names per vendor. Modern JDK JDBC offers `Statement.enquoteIdentifier`/`isSimpleIdentifier` in newer releases, though you must still understand which identifiers they apply to and whether the driver supports them.

### 8.4. Catalogs and Schemas Vary Across Vendors

Some DBMSs use multiple catalogs while others focus on schemas; `Connection.getCatalog()` may return null. `Connection.getSchema()` is a **JDBC 4.1/Java 7** API, still valid in Java 17+, not new in JDBC 4.0.

If `schema` contains wildcard characters, passing it as `schemaPattern` requires escaping with `getSearchStringEscape`. Never take a schema name blindly and pass it to a *pattern argument* expecting an exact literal match. For simple inspectors, passing `null` for `schemaPattern` to skip filtering, limiting results, and filtering exact names in code can also work.

### 8.5. Identifier Case Rules

Key methods:

- `storesUpperCaseIdentifiers()`, `storesLowerCaseIdentifiers()`, `storesMixedCaseIdentifiers()`.
- `supportsMixedCaseIdentifiers()`, `supportsMixedCaseQuotedIdentifiers()`.
- `storesUpperCaseQuotedIdentifiers()`, `storesLowerCaseQuotedIdentifiers()`.

Table/column names may be stored by the DBMS in different casing than written in source text. For schema introspection, **never blindly call `toLowerCase(Locale.ROOT)` and treat it as the real name**. Read the actual names from metadata and understand DB quoted-identifier rules before constructing queries.

## 9. Java 17+ Demo: Self-Testing Metadata Without a Database Server

Not every learner has PostgreSQL/MySQL/Oracle Database handy. This demo builds a **fixture using Java dynamic proxies** to show how code reads `DatabaseMetaData` and `ResultSet`, branches on `supports...`, handles metadata patterns, and closes connections.

**Very clear scope:** `TrainingDB`, `FixtureDriver`, `jdbc=4.0`, and all flags/rows **are self-declared by the fixture**, **not measured from a real database**. The demo **does not** prove any vendor driver or server supports batches, savepoints, or transactions. It is a **contract/unit test for application code**, not an integration test.

### 9.1. File MetadataContractsDemo.java (Standalone, Runnable)

~~~java
import java.lang.reflect.*;
import java.sql.*;
import java.util.*;

public final class MetadataContractsDemo {
    private static void require(boolean ok, String detail) {
        if (!ok) throw new AssertionError(detail);
    }

    static String literalPattern(DatabaseMetaData meta, String literal)
            throws SQLException {
        String escape = meta.getSearchStringEscape();
        if (escape == null || escape.isEmpty()) {
            throw new SQLFeatureNotSupportedException("No metadata pattern escape");
        }
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < literal.length();) {
            if (literal.startsWith(escape, i)) {
                out.append(escape).append(escape);
                i += escape.length();
            } else {
                char ch = literal.charAt(i++);
                if (ch == '%' || ch == '_') out.append(escape);
                out.append(ch);
            }
        }
        return out.toString();
    }

    static ResultSet rows(List<Map<String, Object>> entries) {
        InvocationHandler h = new InvocationHandler() {
            int index = -1;
            boolean closed;

            public Object invoke(Object proxy, Method method, Object[] args)
                    throws Throwable {
                switch (method.getName()) {
                    case "next":
                        if (closed) throw new SQLException("ResultSet closed");
                        index++;
                        return index < entries.size();
                    case "getString":
                    case "getInt":
                        if (closed || index < 0 || index >= entries.size())
                            throw new SQLException("Cursor not on row");
                        Object value = entries.get(index).get((String) args[0]);
                        if ("getString".equals(method.getName()))
                            return value == null ? null : String.valueOf(value);
                        return value == null ? 0 : ((Number) value).intValue();
                    case "close": closed = true; return null;
                    case "isClosed": return closed;
                    default: throw new SQLFeatureNotSupportedException(
                            "Fixture ResultSet: " + method.getName());
                }
            }
        };
        return (ResultSet) Proxy.newProxyInstance(
                ResultSet.class.getClassLoader(), new Class<?>[]{ResultSet.class}, h);
    }

    static DatabaseMetaData fixture() {
        InvocationHandler h = (proxy, method, args) -> {
            switch (method.getName()) {
                case "getDatabaseProductName": return "TrainingDB";
                case "getDatabaseProductVersion": return "1.0-fixture";
                case "getDriverName": return "FixtureDriver";
                case "getDriverVersion": return "0.1";
                case "getJDBCMajorVersion": return 4;
                case "getJDBCMinorVersion": return 0;
                case "supportsTransactions": return true;
                case "supportsSavepoints": return false;
                case "supportsBatchUpdates": return true;
                case "supportsGetGeneratedKeys": return true;
                case "supportsResultSetType":
                    return (Integer) args[0] == ResultSet.TYPE_FORWARD_ONLY
                            || (Integer) args[0] == ResultSet.TYPE_SCROLL_INSENSITIVE;
                case "supportsResultSetConcurrency":
                    return (Integer) args[0] == ResultSet.TYPE_FORWARD_ONLY
                            && (Integer) args[1] == ResultSet.CONCUR_READ_ONLY;
                case "supportsTransactionIsolationLevel":
                    return (Integer) args[0] == Connection.TRANSACTION_READ_COMMITTED;
                case "getIdentifierQuoteString": return "\"";
                case "getSearchStringEscape": return "\\";
                case "getTables":
                    require("%".equals(args[2]), "Expected table pattern");
                    return rows(List.of(
                            Map.of("TABLE_SCHEM", "public",
                                   "TABLE_NAME", "customers", "TABLE_TYPE", "TABLE"),
                            Map.of("TABLE_SCHEM", "public",
                                   "TABLE_NAME", "orders", "TABLE_TYPE", "TABLE")));
                case "getColumns":
                    return rows(List.of(Map.of(
                            "COLUMN_NAME", "id", "TYPE_NAME", "BIGINT",
                            "DATA_TYPE", Types.BIGINT,
                            "NULLABLE", DatabaseMetaData.columnNoNulls)));
                case "getPrimaryKeys":
                    return rows(List.of(Map.of("COLUMN_NAME", "id", "KEY_SEQ", 1)));
                default:
                    throw new SQLFeatureNotSupportedException(
                            "Fixture DatabaseMetaData: " + method.getName());
            }
        };
        return (DatabaseMetaData) Proxy.newProxyInstance(
                DatabaseMetaData.class.getClassLoader(),
                new Class<?>[]{DatabaseMetaData.class}, h);
    }

    static Connection connection(DatabaseMetaData meta) {
        InvocationHandler h = new InvocationHandler() {
            boolean closed;
            public Object invoke(Object proxy, Method method, Object[] args)
                    throws Throwable {
                switch (method.getName()) {
                    case "getMetaData":
                        if (closed) throw new SQLException("Connection closed");
                        return meta;
                    case "close": closed = true; return null;
                    case "isClosed": return closed;
                    default: throw new SQLFeatureNotSupportedException(
                            "Fixture Connection: " + method.getName());
                }
            }
        };
        return (Connection) Proxy.newProxyInstance(
                Connection.class.getClassLoader(),
                new Class<?>[]{Connection.class}, h);
    }

    public static void main(String[] args) throws SQLException {
        Connection connection = connection(fixture());
        try (connection) {
            DatabaseMetaData meta = connection.getMetaData();
            System.out.println("database=" + meta.getDatabaseProductName());
            System.out.println("driver=" + meta.getDriverName());
            System.out.println("jdbc=" + meta.getJDBCMajorVersion()
                    + "." + meta.getJDBCMinorVersion());
            System.out.println("transactions=" + meta.supportsTransactions());
            System.out.println("savepoints=" + meta.supportsSavepoints());
            System.out.println("batch=" + meta.supportsBatchUpdates());
            System.out.println("generated-keys=" + meta.supportsGetGeneratedKeys());

            boolean scroll = meta.supportsResultSetType(
                    ResultSet.TYPE_SCROLL_INSENSITIVE);
            boolean updatable = meta.supportsResultSetConcurrency(
                    ResultSet.TYPE_SCROLL_INSENSITIVE, ResultSet.CONCUR_UPDATABLE);
            System.out.println("scroll-insensitive=" + scroll);
            System.out.println("scroll-updatable=" + updatable);
            require(scroll && !updatable, "Unsupported concurrency must be gated");

            boolean isolation = meta.supportsTransactionIsolationLevel(
                    Connection.TRANSACTION_READ_COMMITTED);
            System.out.println("read-committed=" + isolation);
            require(isolation, "Expected isolation support");

            String pattern = literalPattern(meta, "order_%");
            System.out.println("literal-pattern=" + pattern);
            require("order\\_\\%".equals(pattern), "Pattern escaping");

            try (ResultSet tables = meta.getTables(null, null, "%",
                    new String[]{"TABLE"})) {
                int count = 0;
                while (tables.next()) {
                    System.out.println("table=" + tables.getString("TABLE_SCHEM")
                            + "." + tables.getString("TABLE_NAME"));
                    count++;
                }
                require(count == 2, "Expected exactly two table metadata rows");
            }
            try (ResultSet columns = meta.getColumns(null, "public", "customers", "%")) {
                require(columns.next(), "No columns");
                System.out.println("column=" + columns.getString("COLUMN_NAME")
                        + ":" + columns.getString("TYPE_NAME"));
                require(columns.getInt("DATA_TYPE") == Types.BIGINT, "wrong SQL type");
                require(columns.getInt("NULLABLE") ==
                        DatabaseMetaData.columnNoNulls, "wrong nullability");
            }
            try (ResultSet keys = meta.getPrimaryKeys(null, "public", "customers")) {
                require(keys.next(), "no PK");
                System.out.println("pk=" + keys.getString("COLUMN_NAME"));
            }
        }
        require(connection.isClosed(), "try-with-resources did not close");
        System.out.println("closed=true");
        System.out.println("tests=PASS");
    }
}
~~~

### 9.2. Running from Terminal

Save the code above into `MetadataContractsDemo.java` in an empty folder, compile with JDK 17+:

~~~bash
javac -encoding UTF-8 --release 17 MetadataContractsDemo.java
java MetadataContractsDemo
~~~

**Exact stdout** tested with **OpenJDK 24**, compile target `--release 17`:

~~~text
database=TrainingDB
driver=FixtureDriver
jdbc=4.0
transactions=true
savepoints=false
batch=true
generated-keys=true
scroll-insensitive=true
scroll-updatable=false
read-committed=true
literal-pattern=order\_\%
table=public.customers
table=public.orders
column=id:BIGINT
pk=id
closed=true
tests=PASS
~~~

### 9.3. What the Tests Actually Prove

| Check | Meaning |
| --- | --- |
| `database=TrainingDB` and `driver=FixtureDriver` | Code reads product/driver names via the metadata API |
| `jdbc=4.0` | Fixture **reports** version 4.0; not a measurement of a vendor driver |
| `transactions=true`, `savepoints=false` | Code must distinguish transaction support from savepoint support |
| `batch=true`, `generated-keys=true` | Capability flags can be inspected, though no SQL was executed |
| `scroll-insensitive=true`, `scroll-updatable=false` | Type support **differs** from concurrency support |
| `read-committed=true` | API checks a specific isolation level |
| `literal-pattern=order\_\%` | Code handles `%`/`_` as literal characters in metadata search patterns |
| `table=public.customers`, `table=public.orders` | Reads `getTables` via `ResultSet.next/getString` |
| `column=id:BIGINT` | Reads schema columns and SQL type; asserts `Types.BIGINT` |
| `pk=id` | Reads primary key metadata |
| `closed=true` | Try-with-resources invokes `Connection.close()` |

**Strict limitation:** the dynamic proxies in the demo implement only the exact methods used in the tests. It is **not a real JDBC driver**, has no DB connection, and `getTables/getColumns/getPrimaryKeys` only return fake data, not a full discovery engine. Do not copy these proxies into production or cite them as proof that any driver/database supports a feature.

### 9.4. Why Use a Mock Instead of Writing Fake "SQL Tests"?

Without a database, printing `supportsTransactions=true` and claiming a transaction committed is **wrong**. The lab only tests capability-detection logic and `ResultSet` handling. **Only integration tests with a vendor driver and real DB can verify** isolation behavior, SQL types, errors, physical connections, and metadata visibility.

## 10. Inspector for Use with a Real DataSource (Compiles Cleanly, Needs a DB to Run)

This is more production-oriented code: accepts a `javax.sql.DataSource` configured by the application/framework, opens a connection, prints several capability flags, and lists up to 10 tables in the current schema.

File `JdbcMetadataInspector.java`:

~~~java
import java.io.PrintStream;
import java.sql.*;
import java.util.Objects;
import javax.sql.DataSource;

public final class JdbcMetadataInspector {
    private JdbcMetadataInspector() {}

    public static void inspect(DataSource source, PrintStream out)
            throws SQLException {
        Objects.requireNonNull(source);
        Objects.requireNonNull(out);
        try (Connection connection = source.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();

            out.println("database=" + meta.getDatabaseProductName());
            out.println("database-version=" + meta.getDatabaseProductVersion());
            out.println("driver=" + meta.getDriverName());
            out.println("driver-version=" + meta.getDriverVersion());
            out.println("jdbc=" + meta.getJDBCMajorVersion()
                    + "." + meta.getJDBCMinorVersion());
            out.println("transactions=" + meta.supportsTransactions());
            out.println("savepoints=" + meta.supportsSavepoints());
            out.println("batch=" + meta.supportsBatchUpdates());
            out.println("generated-keys=" + meta.supportsGetGeneratedKeys());
            out.println("forward-read-only=" + meta.supportsResultSetConcurrency(
                    ResultSet.TYPE_FORWARD_ONLY, ResultSet.CONCUR_READ_ONLY));

            String catalog = connection.getCatalog();
            String schema = connection.getSchema(); // JDBC 4.1 (Java 7)
            out.println("catalog=" + catalog);
            out.println("schema=" + schema);

            try (ResultSet tables = meta.getTables(
                    catalog, schema, "%", new String[]{"TABLE"})) {
                int shown = 0;
                while (shown < 10 && tables.next()) {
                    out.println("table=" + tables.getString("TABLE_SCHEM")
                            + "." + tables.getString("TABLE_NAME"));
                    shown++;
                }
            }
        }
    }
}
~~~

Standalone compilation:

~~~bash
javac -encoding UTF-8 --release 17 JdbcMetadataInspector.java
~~~

**Verified compiling successfully on OpenJDK 24 with `--release 17`.** The file has no `main`, so it cannot run via `java JdbcMetadataInspector`. The application must construct/supply a vendor `DataSource` and call:

~~~java
// Illustrative snippet inside an application that created DataSource source:
JdbcMetadataInspector.inspect(source, System.out);
~~~

**No fixed stdout**: DB name, JDBC version, support flags, and table list depend entirely on the live connection. Never claim integration testing against a vendor DB when you have only compiled the code.

### 10.1. Intentional Limitations of the Inspector

- `connection.getSchema()` is from JDBC 4.1, valid with `--release 17`.
- `schema` is passed directly as a `schemaPattern`. If the real schema contains `_` or `%`, it must be **escaped with `getSearchStringEscape` before use as a pattern** to avoid matching extra schemas; alternatively pass `null` and filter bounded results. The inspector is a basic example and does not address every edge case yet.
- `getTables(..., new String[]{"TABLE"})` searches only type `TABLE`. If the DB uses other table types, `getTableTypes()` may be needed first.
- Capping display at 10 rows reduces output and client-side processing, **without guaranteeing the driver/DB performs at most 10 rows of network work**. Metadata queries can still be expensive.
- Do not print `getURL()` or `getUserName()`, as they may expose configuration details.
- Never cache `Connection`, `ResultSet`, or the metadata object itself beyond the connection lifetime.
- `try-with-resources` closes the metadata `ResultSet` and returns the connection to the pool/closes it per implementation.
- `getCatalog()`/`getSchema()` can return `null`; printing `null` to console is normal. Catalog/schema naming is inconsistent across DBMSs.

### 10.2. Integration Hints for Vendor Drivers

When using PostgreSQL, MySQL, Oracle Database, or SQL Server, pick an **official/supported modern JDBC driver** aligned with your Java and database server versions. Use the driver's `DataSource` or a framework-configured pool. Never copy a hypothetical JDBC URL, username, or password from a lesson into production data.

Create a separate integration test against a sandbox DB with sample schema/tables and appropriate read-only permissions, then invoke `inspect` or an equivalent helper. Compare flags and metadata rows in **the actual supported environment**.

## 11. Handling Feature Support Properly in Applications

### 11.1. Feature Gates with Fallback Branches

Conceptually sound pattern:

~~~java
if (meta.supportsBatchUpdates()) {
    // Can use addBatch()/executeBatch() if workload fits.
} else {
    // Execute PreparedStatements individually inside an appropriate transaction.
}
~~~

This is an **illustrative snippet**, with no real SQL/transactions. Even when `supportsBatchUpdates() == true`, `SQLException` handling is still needed at execution time. When false, you can run single statements, while **never silently losing atomicity requirements**.

### 11.2. Do Not Infer from JDBC Version

Anti-example:

~~~java
boolean supportsEverything = meta.getJDBCMajorVersion() >= 4;
~~~

This is an **anti-example snippet**. Several JDBC features are optional and depend on the DBMS, SQL type, schema, settings, and driver. If you need `SQLXML` or `RowId`, read vendor docs, check specific metadata where available, and **run integration tests on a real DB**.

### 11.3. Feature Support Also Depends on the Query

`supportsResultSetConcurrency(TYPE_SCROLL_INSENSITIVE, CONCUR_UPDATABLE)` describes general support for the combination. It does not prove a `JOIN GROUP BY` query produces an updatable `ResultSet`. If an application relies on updatable cursors, test the exact SQL shapes, permissions, and column/primary key types rather than checking only the flag.

### 11.4. Metadata Calls Can Fail

`DatabaseMetaData` methods typically declare `throws SQLException`. Some drivers throw `SQLFeatureNotSupportedException` when a feature is unimplemented. In multi-DB tools, distinguish:

- **Unsupported feature:** choose a safe fallback or report clearly.
- **Connection/permission error:** do not treat it as "the database has no tables".
- **Empty `ResultSet` returned:** may mean no objects exist, overly narrow filters, permissions, or unavailable metadata.
- **Metadata conflicts with execution:** prioritize execution error handling and include vendor + driver version in redacted diagnostics.

Never write `catch(SQLException e) { return Collections.emptyList(); }` across all metadata errors, as that destroys the ability to tell "no results" apart from "cannot access".

## 12. Security and Operations When Discovering Schemas

### 12.1. Metadata Is Sensitive Information

Table names, column names, procedures, constraints, and schemas can expose internal architecture. Never build an open HTTP endpoint returning `getTables(null,null,"%",null)` to arbitrary users. Authentication, authorization, rate limits, scope filters, and output minimization are required.

### 12.2. Metadata Is Not an Authorization Oracle

`getTablePrivileges/getColumnPrivileges` can help display privileges, yet **they are not an oracle guaranteeing access**: drivers, database roles, row-level security, and execution context still govern access. A table being "listed" does not mean the current user can `SELECT`/`UPDATE` all rows.

### 12.3. SQL Patterns Differ from SQL Injection

When a user enters `"customers_2026"` and the application passes it to `getTables`, the immediate issue is **pattern widening** (`_` is a wildcard). Use `getSearchStringEscape` when literal matching is needed.

When building actual SQL such as `SELECT * FROM <table>`, the issue is **SQL identifier injection**; identifier allowlisting, standard quoting, and permissions are required. `PreparedStatement` `?` placeholders protect **values**, not identifiers. Never substitute metadata wildcard escaping for SQL escaping.

### 12.4. Cost and Availability

Schema discovery can issue numerous system queries, locks/round trips depending on the DB. Run metadata scans inside bounded startup/migration/admin workflows or caches, never scanning the entire DB per request. If the connection drops while iterating a `ResultSet`, handle `SQLException` and close resources immediately instead of leaving cursors hanging.

### 12.5. Do Not Log Secrets

`DatabaseMetaData.getURL()`, `getUserName()`, driver exceptions, and server diagnostics can reveal hosts, accounts, or even connection strings. Log minimally, redact credentials, store secrets in a secret manager, and never send raw details to end users.

## 13. Common Mistakes

| Mistake | Why it is wrong | Correct approach |
| --- | --- | --- |
| Treating `DatabaseMetaData` as a new JDBC 4.0 API | It existed since JDBC 1.1 | Learn history accurately and use supported contracts |
| "JDBC version 4+" means every feature works | Optional capabilities and vendor differences exist | Use specific `supports...` + integration tests |
| Calling `supportsResultSetType` and assuming updatable | Type differs from concurrency | Also call `supportsResultSetConcurrency(type, mode)` |
| Using `isValid` instead of metadata | `isValid` only checks connection health | Use `connection.getMetaData()` for capability/discovery |
| `supportsBatchUpdates()==true` means batches are atomic | Batch support does not guarantee transaction boundaries | Manage transactions and batch errors separately |
| `supportsSavepoints()==false` yet creating savepoints anyway | DB/driver reported no support | Valid fallback or disallow savepoint-dependent features |
| Reading `getColumns` by arbitrary column index | Metadata `ResultSet`s have standard labels | Use `COLUMN_NAME`, `DATA_TYPE`, `TYPE_NAME`, etc. |
| Confusing SQL type names with Java types | `TYPE_NAME` is vendor-specific; `DATA_TYPE` is a `Types` code | Determine mappings via metadata/docs |
| Calling `getTables(null,null,"%",null)` in UI requests | Scan can be huge and leak schema | Scope table types/schemas, cache, and enforce access control |
| Treating `"customers_2026"` as a literal name in patterns | `_` is a wildcard | Escape via `getSearchStringEscape()` |
| Using `getIdentifierQuoteString` to escape SQL values | Identifier quoting differs from value binding | Use `PreparedStatement` for values; allowlist identifiers |
| Assuming catalog/schema always exist | DBMSs have different namespace models | Handle `null` and use metadata methods |
| Forgetting to close metadata `ResultSet`s | Cursors/resources can leak | Try-with-resources |
| Letting a `ResultSet` outlive its connection | Cursors depend on connections | Read and map into DTOs/immutable snapshots |
| Returning empty list on every `SQLException` | Hides permission/network errors | Distinguish empty vs. failure |
| Testing mocks and claiming real DB support | Mocks reflect programmer-defined data | Integration test with vendor driver and DB |
| Using Java 17 and calling try-with-resources a Java 6 feature | It arrived in JDBC 4.1/Java 7 | Keep API timelines distinct |
| Relying on `TABLE_SCHEM` never being null | Some DBs have no schemas | Handle nullable labels |
| Directly inserting user identifiers into SQL | SQL injection/invalid identifiers | Allowlist, quote/validate per DB |
| Treating metadata as definitive permission checks | Effective rights depend on roles/RLS/context | Separate authorization and execution policies |

## 14. Checklist for Testing with a Real Database

When you have a JDBC driver + test database, verify at minimum:

1. **Connection:** `DataSource.getConnection()` succeeds; `getMetaData()` is non-null, connection closes cleanly.
2. **Identity:** DB name, driver, and JDBC version recorded as redacted diagnostics.
3. **Transactions:** `supportsTransactions` and `getDefaultTransactionIsolation` match expectations; test commit/rollback across two connections.
4. **Savepoints:** if `supportsSavepoints`, test creating, rolling back, and releasing within a transaction.
5. **Batch:** `supportsBatchUpdates` matches `executeBatch` on a sample schema; handle partial results/`BatchUpdateException`.
6. **Generated keys:** if supported, insert into a schema with generated IDs, retrieve keys, and verify.
7. **ResultSet modes:** test advertised type and concurrency combinations with appropriate queries.
8. **Schemas/catalogs:** `getCatalogs/getSchemas/getTableTypes` reflect expected objects/permissions.
9. **Tables/columns:** create a table containing `_` and test `getSearchStringEscape`; verify `DATA_TYPE`, `COLUMN_SIZE`, and nullability.
10. **Composite primary/foreign keys:** check `KEY_SEQ` and table/column names on both sides.
11. **Limitations:** test an unsupported feature, observe the `SQLException` type and fallback.
12. **Connection pooling:** metadata from logical connections and `ResultSet` lifecycles do not leak on connection return.
13. **Read permissions:** restricted users do not see out-of-policy sensitive tables (verified empirically per DB).
14. **Driver upgrades:** re-run when upgrading JDK/driver/database versions, noting metadata changes.
15. **Performance:** measure time/round trips for full discovery vs. catalog/schema/table-scoped queries.

The mock lab in section 9 **does not replace this checklist**. Only real tests confirm the capabilities of a specific DBMS and driver under real schemas/permissions.

## 15. Self-Assessment Questions

**Question 1.** Is `DatabaseMetaData` created by the DB server or the JDK itself?

**Answer:** It is a standard JDBC interface; the **driver** implements and returns it via `Connection.getMetaData()`. Results describe the combination of driver + DBMS and current connection.

**Question 2.** Can you simply inspect `getJDBCMajorVersion() == 4` and enable savepoints and generated keys for every database?

**Answer:** No. Use `supportsSavepoints`, `supportsGetGeneratedKeys`, and integration tests on a real DB. JDBC version does not prove each optional capability.

**Question 3.** Does `supportsResultSetType(TYPE_SCROLL_INSENSITIVE) == true` imply `CONCUR_UPDATABLE`?

**Answer:** No. Check the `supportsResultSetConcurrency(type, concurrency)` pair separately; even when true, a specific query might not be updatable.

**Question 4.** When `getTables` returns an empty `ResultSet`, can you conclude for certain that no matching tables exist?

**Answer:** No. Check catalog/schema/pattern/type filters, access permissions, metadata availability, and query errors; 0 rows does not explain the reason.

**Question 5.** Why must a name like `customer_2026` be escaped when passed to `getTables`?

**Answer:** The parameter is a **pattern**, where `_` matches any single character. Use `getSearchStringEscape()` to represent a literal underscore.

**Question 6.** Can `getSearchStringEscape()` be used to prevent SQL injection in a `SELECT`?

**Answer:** No. It is for **metadata search patterns**; SQL values use prepared-statement parameters, and identifiers need validation/allowlisting and DBMS-appropriate quoting.

**Question 7.** How do `DATA_TYPE` and `TYPE_NAME` returned by `getColumns` differ?

**Answer:** `DATA_TYPE` is the code matching `java.sql.Types`, whereas `TYPE_NAME` is the DBMS-specific type name. Do not assume all vendors support every SQL type identically.

**Question 8.** Why must metadata `ResultSet`s be closed?

**Answer:** They can hold cursors and driver/server resources. Use try-with-resources while the connection is open and copy long-lived data into immutable snapshots.

**Question 9.** If the demo prints `transactions=true`, does that mean it tested committing a transaction?

**Answer:** No. That came from a dynamic proxy fixture with no DB. Run integration tests with a real database.

**Question 10.** Is `Connection.getSchema()` from JDBC 4.0/Java 6?

**Answer:** No. That API was added in **JDBC 4.1/Java 7**; it is valid in `--release 17` examples, though it should not be mislabeled as a Java 6 API.

### Hands-on Exercises

1. Change the fixture's `supportsSavepoints` to true; write a test selecting the savepoint branch without claiming the mock performs DB savepoints.
2. Change the fixture's `supportsResultSetConcurrency(TYPE_SCROLL_INSENSITIVE, CONCUR_UPDATABLE)` to true, then write a feature gate selecting the corresponding query mode.
3. Add an empty metadata `ResultSet` and assert the code throws no exceptions in `while (rs.next())`.
4. Add a `getImportedKeys` mock with two composite FK columns and test `KEY_SEQ`/`FKCOLUMN_NAME`.
5. Pass `"order_%\\draft"` into `literalPattern` and assert the escape token, `_`, and `%` are all escaped.
6. Using a `DataSource` and sandbox database, create a table with an underscore in its name; compare `getTables` results before and after escaping.
7. Try `getTableTypes()` on a real DB and fetch both `TABLE` and `VIEW`; do not assume table type names are identical across vendors.
8. Write a `TableInfo` DTO for metadata rows, read all data inside try-with-resources, and **close the `ResultSet` before returning the list**.
9. Set up a pool and test `getMetaData` on a logical connection; verify no cursors/connections are held longer than needed.
10. Build a comparison table of `getJDBCMajorVersion` vs. `supportsBatchUpdates`/`supportsSavepoints` for two modern JDBC drivers across two different DBMSs and explain the differences.

## 16. Official References Still Applicable

- [Java SE 26 — DatabaseMetaData](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/DatabaseMetaData.html): contract for DB/driver feature discovery, metadata result sets, search patterns, `supports` methods.
- [Java SE 26 — Connection](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): `getMetaData`, transactions, isolation, `getCatalog/getSchema`.
- [Java SE 26 — ResultSet](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html): cursor, getters, and lifecycle.
- [Java SE 26 — Statement](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Statement.html): batch operations, generated keys, query modes.
- [Java SE 26 — PreparedStatement](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): parameter binding and batches.
- [Java SE 26 — SQLException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html): SQLState, vendor code, exception chaining.
- [Java SE 26 — SQLFeatureNotSupportedException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLFeatureNotSupportedException.html): unsupported feature contract.
- [Java SE 26 — DatabaseMetaData package context](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/package-summary.html): JDBC 4.x history and feature origins.
- [Java SE 26 — javax.sql.DataSource](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/DataSource.html): connection factory for applications.
- [Java SE 26 — Types](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Types.html): SQL type codes returned via `DATA_TYPE`.
- [Java SE 17 — DatabaseMetaData](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/DatabaseMetaData.html): API cross-reference for `--release 17` compilation.

**Remember:** `DatabaseMetaData` is the tool for **discovering the capabilities and DB structure of an actual driver/DBMS pair**. Use `supports...` to choose valid branches, `getTables/getColumns/getPrimaryKeys` to read schemas, `getSearchStringEscape` for metadata patterns, and **close metadata `ResultSet`s** in the right lifecycle. Reported support must still be verified with real SQL operations in integration tests; never rely on JDBC version or a mock to guarantee production features.
