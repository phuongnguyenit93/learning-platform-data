# Discovering Database Capabilities with `DatabaseMetaData` in JDBC

## 1. Why Does an Application Need to Ask the Database About Its Capabilities?

**JDBC (Java Database Connectivity)** is the standard Java API for working with relational databases. The same JDBC code can connect to many different database management systems (DBMS) through their respective drivers, but databases and drivers do not necessarily provide identical support for transactions, batch updates, `ResultSet` types, stored procedures, or catalog/schema organization.

For example, a data import tool might want to group thousands of `INSERT` statements into a batch; an administrative tool wants to list tables and columns; a repository wants to know whether it can request a bidirectional scrollable `ResultSet`. Hardcoding assumptions based on product name makes a program fragile when switching environments or changing drivers.

The **`java.sql.DatabaseMetaData`** interface lets an application **query the JDBC driver about the database product, supported features, limits, and data structures** of the current connection. It helps select execution strategies and build schema discovery tools with minimal product lock-in.

Examples of questions `DatabaseMetaData` can answer:

- What is the name and version of the current database product and driver?
- Are transactions, a specific isolation level, savepoints, batch updates, and generated keys supported?
- Can a scrollable/updatable `ResultSet` be requested?
- Which tables, columns, primary keys, and foreign keys are accessible?
- What are the case sensitivity and quoting rules for SQL identifiers?

`DatabaseMetaData` does not execute business queries and does not replace `PreparedStatement`. It is also **distinct from `ResultSetMetaData`**: the latter describes *the columns of a specific query result*.

## 2. Obtaining `DatabaseMetaData` from `Connection`

Basic usage flow:

```mermaid
flowchart LR
    A[DataSource] --> B[Connection]
    B --> C[DatabaseMetaData]
    C --> D[Product and driver info]
    C --> E[supports... methods]
    C --> F[ResultSet describing schema]
```

The example below uses a `DataSource` configured by the application; it works with plain JDBC and requires no separate framework:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class DatabaseInfo {
    public static void printProductInfo(DataSource dataSource)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();

            System.out.println("DB: "
                    + meta.getDatabaseProductName());
            System.out.println("DB version: "
                    + meta.getDatabaseProductVersion());
            System.out.println("Driver: "
                    + meta.getDriverName());
            System.out.println("Driver version: "
                    + meta.getDriverVersion());
            System.out.printf("JDBC version: %d.%d%n",
                    meta.getJDBCMajorVersion(),
                    meta.getJDBCMinorVersion());
        }
    }
}
```

`Connection.getMetaData()` returns information associated with the **current connection**. There is no separate `close()` method for `DatabaseMetaData`; the resources that need closing are the `Connection` and each `ResultSet` returned by metadata methods. Metadata methods should be called while the connection is still valid.

Version-related information has distinct meanings:

| Method | Meaning |
| --- | --- |
| `getDatabaseProductName()` | Database product name reported by the driver |
| `getDatabaseProductVersion()` | Database product version string |
| `getDriverName()` / `getDriverVersion()` | JDBC driver name and version |
| `getJDBCMajorVersion()` / `getJDBCMinorVersion()` | JDBC specification version supported by the driver |
| `getURL()` / `getUserName()` | Connection URL and account username according to the driver |

Do not write the connection URL or username directly to public logs: they can expose infrastructure details and sensitive configuration data. **The driver's JDBC version is not the same as the database server version.**

## 3. Checking Capabilities Before Choosing an Approach

The group of methods named `supports...` typically returns a `boolean`. They help an application detect product/driver capabilities rather than guessing from the database product name.

| Need | Method | How to Use the Result |
| --- | --- | --- |
| Use transactions | `supportsTransactions()` | Check whether the DBMS supports transactions |
| Choose isolation | `supportsTransactionIsolationLevel(level)` | Check whether the required isolation level is supported |
| Send multiple changes in a batch | `supportsBatchUpdates()` | Prefer `addBatch()/executeBatch()` when appropriate |
| Set a rollback point mid-transaction | `supportsSavepoints()` | Decide whether to use `Connection.setSavepoint()` |
| Retrieve keys generated after `INSERT` | `supportsGetGeneratedKeys()` | Check whether `getGeneratedKeys()` can be used |
| Scroll through results | `supportsResultSetType(type)` | Check `ResultSet` type such as `TYPE_SCROLL_INSENSITIVE` |
| Update via `ResultSet` | `supportsResultSetConcurrency(type, concurrency)` | Check a specific type/concurrency pair |
| Call stored procedures | `supportsStoredProcedures()` | Determine an appropriate implementation approach |
| Use `FULL OUTER JOIN` | `supportsFullOuterJoins()` | Avoid generating SQL that the DBMS does not support |

### Example: Collecting a Capability Record

The following snippet requires **Java 17+** because it uses a `record`:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class CapabilityProbe {
    public record Capabilities(
            String product,
            String databaseVersion,
            boolean transactions,
            boolean readCommitted,
            boolean batches,
            boolean savepoints,
            boolean generatedKeys,
            boolean scrollInsensitive,
            boolean updatableScrollInsensitive,
            boolean storedProcedures) {
    }

    public static Capabilities inspect(DataSource dataSource)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();

            return new Capabilities(
                    meta.getDatabaseProductName(),
                    meta.getDatabaseProductVersion(),
                    meta.supportsTransactions(),
                    meta.supportsTransactionIsolationLevel(
                            Connection.TRANSACTION_READ_COMMITTED),
                    meta.supportsBatchUpdates(),
                    meta.supportsSavepoints(),
                    meta.supportsGetGeneratedKeys(),
                    meta.supportsResultSetType(
                            ResultSet.TYPE_SCROLL_INSENSITIVE),
                    meta.supportsResultSetConcurrency(
                            ResultSet.TYPE_SCROLL_INSENSITIVE,
                            ResultSet.CONCUR_UPDATABLE),
                    meta.supportsStoredProcedures()
            );
        }
    }
}
```

An application can call `CapabilityProbe.inspect(dataSource)` at startup and store the result to decide which features to use. It is not necessary to call metadata methods again on every HTTP request.

**Interpreting results in context:**

- `supportsTransactions() == true` does not automatically enable transactions. You must check and configure `autoCommit` and call `commit()/rollback()` according to business requirements.
- `supportsTransactionIsolationLevel(Connection.TRANSACTION_READ_COMMITTED)` asks **whether an isolation level is supported**. It does not tell you which isolation level is currently active; read `connection.getTransactionIsolation()` to know the connection's state.
- `supportsResultSetType(...)` or `supportsResultSetConcurrency(...)` reports capability; a specific query may still fail to produce an updatable/scrollable result as expected. Check the actual result type received and handle `SQLException` when requesting the feature.
- `supportsGetGeneratedKeys()` does not guarantee that every table or every `INSERT` statement produces a generated key. You must request keys when preparing the statement and check the returned result.
- A method returning `false` is a signal for the application to avoid relying on that feature. A method returning `true` still needs to be paired with runtime error handling.

Example of requesting generated keys when supported by the driver:

```java
String sql = "INSERT INTO app_user(full_name, email, active) "
           + "VALUES (?, ?, ?)";

if (connection.getMetaData().supportsGetGeneratedKeys()) {
    try (var statement = connection.prepareStatement(
            sql, java.sql.Statement.RETURN_GENERATED_KEYS)) {
        statement.setString(1, "An");
        statement.setString(2, "an@example.test");
        statement.setBoolean(3, true);
        statement.executeUpdate();

        try (var keys = statement.getGeneratedKeys()) {
            if (keys.next()) {
                long generatedId = keys.getLong(1);
                System.out.println(generatedId);
            }
        }
    }
}
```

This snippet assumes the table has a database-configured auto-generated key and the `connection` variable is open. Syntax for creating auto-generated keys varies across DBMSs. When metadata reports lack of support or no key is returned, an appropriate business strategy is needed; never guess a new key.

## 4. Using Capability Support to Choose Batch vs. Individual Execution

Suppose an application imports many user records. We can try selecting batch execution when metadata reports support, and fall back to executing statements one by one when unsupported:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;
import javax.sql.DataSource;

public final class UserImporter {
    public record NewUser(
            long id, String fullName, String email, boolean active) {
    }

    public static void insertAll(
            DataSource dataSource, List<NewUser> users)
            throws SQLException {

        String sql = "INSERT INTO app_user "
                + "(id, full_name, email, active) VALUES (?, ?, ?, ?)";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            boolean useBatch =
                    connection.getMetaData().supportsBatchUpdates();

            for (NewUser user : users) {
                statement.setLong(1, user.id());
                statement.setString(2, user.fullName());
                statement.setString(3, user.email());
                statement.setBoolean(4, user.active());

                if (useBatch) {
                    statement.addBatch();
                } else {
                    statement.executeUpdate();
                }
            }

            if (useBatch && !users.isEmpty()) {
                statement.executeBatch();
            }
        }
    }
}
```

Here metadata influences the **execution strategy**, while the SQL statement and parameter binding still use `PreparedStatement`. However, batching does not guarantee faster execution, and `executeBatch()` can still throw `BatchUpdateException`. Do not catch a batch error and immediately re-run all statements, because part of the batch may have already executed; examine update counts and transaction state before deciding how to recover.

The example intentionally does not modify `autoCommit` on its own. If all records must succeed or roll back together, build an explicit transaction, check `supportsTransactions()`, and handle `commit()/rollback()` safely.

## 5. Discovering Tables and Columns Using Metadata Methods

Beyond the `supports...` group, `DatabaseMetaData` provides methods returning a `ResultSet` describing database structure:

| Method | Information Provided |
| --- | --- |
| `getCatalogs()` | Accessible catalogs |
| `getSchemas()` | Reported schemas |
| `getTableTypes()` | Table object types advertised by the driver |
| `getTables(...)` | Tables/views matching catalog, schema, name, and type filters |
| `getColumns(...)` | Columns, SQL type, size, nullability, position |
| `getPrimaryKeys(...)` | Columns participating in the primary key |
| `getImportedKeys(...)` | Foreign keys by which a table references another table |
| `getIndexInfo(...)` | Index information for a table |
| `getTypeInfo()` | SQL types supported by the DBMS/driver |

These methods do not automatically return `List<Table>` or domain objects; you still read the `ResultSet` using **standard JDBC-defined column names**.

### Listing Tables

The following example stores the required information in `TableInfo` so as not to return a `ResultSet` out of a closed connection:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class TableExplorer {
    public record TableInfo(
            String catalog, String schema, String name, String type) {
    }

    public static List<TableInfo> listTables(
            DataSource dataSource) throws SQLException {

        List<TableInfo> tables = new ArrayList<>();

        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();

            try (ResultSet rs = meta.getTables(
                    null, null, "%", new String[]{"TABLE"})) {
                while (rs.next()) {
                    tables.add(new TableInfo(
                            rs.getString("TABLE_CAT"),
                            rs.getString("TABLE_SCHEM"),
                            rs.getString("TABLE_NAME"),
                            rs.getString("TABLE_TYPE")
                    ));
                }
            }
        }
        return tables;
    }
}
```

Arguments of `getTables(catalog, schemaPattern, tableNamePattern, types)`:

- `catalog = null`: do not restrict by catalog.
- `schemaPattern = null`: do not restrict by schema.
- `tableNamePattern = "%"`: match any table name according to metadata pattern syntax.
- `types = {"TABLE"}`: request only type `TABLE`. Other types advertised via `getTableTypes()`, such as `VIEW`, can be used.

Actual results depend on the driver, account permissions, and how the DBMS defines `TABLE`. Do not assume this list contains every table on the entire server.

### Reading Columns of a Table

Commonly used columns in `getColumns(...)` results:

| Metadata Column Label | Content |
| --- | --- |
| `COLUMN_NAME` | Column name |
| `DATA_TYPE` | SQL type code per `java.sql.Types` |
| `TYPE_NAME` | Type name reported by the DBMS/driver |
| `COLUMN_SIZE` | Size or precision according to the data type |
| `NULLABLE` | `columnNoNulls`, `columnNullable`, or `columnNullableUnknown` |
| `IS_NULLABLE` | Text form `YES`, `NO`, or empty string when unknown |
| `ORDINAL_POSITION` | Column position in the table, starting at 1 |
| `COLUMN_DEF` | Default value if present and reported by the driver |

Example inspecting the structure of table `app_user`. The code below uses `literalPattern` to avoid mistaking `_` or `%` in a table name for wildcard characters:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class ColumnExplorer {
    public record ColumnInfo(
            String name, int sqlType, String typeName,
            int nullable, int ordinalPosition) {
    }

    public static List<ColumnInfo> listColumns(
            DataSource dataSource,
            String catalog,
            String schema,
            String tableName) throws SQLException {

        List<ColumnInfo> columns = new ArrayList<>();

        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();
            String tablePattern = literalPattern(
                    tableName, meta.getSearchStringEscape());

            try (ResultSet rs = meta.getColumns(
                    catalog, schema, tablePattern, "%")) {
                while (rs.next()) {
                    columns.add(new ColumnInfo(
                            rs.getString("COLUMN_NAME"),
                            rs.getInt("DATA_TYPE"),
                            rs.getString("TYPE_NAME"),
                            rs.getInt("NULLABLE"),
                            rs.getInt("ORDINAL_POSITION")
                    ));
                }
            }
        }

        return columns;
    }

    private static String literalPattern(
            String literal, String escape) throws SQLException {
        if (escape == null || escape.isEmpty()) {
            if (literal.contains("%") || literal.contains("_")) {
                throw new SQLException(
                        "Driver does not provide a way to escape metadata patterns");
            }
            return literal;
        }

        StringBuilder pattern = new StringBuilder();
        for (int i = 0; i < literal.length();) {
            if (literal.startsWith(escape, i)) {
                pattern.append(escape).append(escape);
                i += escape.length();
                continue;
            }
            char ch = literal.charAt(i++);
            if (ch == '%' || ch == '_') {
                pattern.append(escape);
            }
            pattern.append(ch);
        }
        return pattern.toString();
    }
}
```

`getSearchStringEscape()` provides the escape string used in **metadata search patterns**. This method differs from SQL identifier quoting (`getIdentifierQuoteString()`). In the example, if the driver provides no escape and the name contains wildcard characters, the code throws a clear error to avoid returning the wrong table; a general discovery tool could instead fetch a broader list and filter by exact name in Java.

When calling `listColumns(...)`, pass the `catalog`, `schema`, and `tableName` obtained from `getTables()` to reduce dependence on identifier case rules.

### Primary Keys, Foreign Keys, and Indexes

Other methods take an **exact table name**, not a `tableNamePattern`:

```java
DatabaseMetaData meta = connection.getMetaData();

try (ResultSet keys = meta.getPrimaryKeys(
        catalog, schema, tableName)) {
    while (keys.next()) {
        System.out.println(
                "PK column: " + keys.getString("COLUMN_NAME")
                + ", order: " + keys.getShort("KEY_SEQ"));
    }
}

try (ResultSet foreignKeys = meta.getImportedKeys(
        catalog, schema, tableName)) {
    while (foreignKeys.next()) {
        System.out.println(
                foreignKeys.getString("FKCOLUMN_NAME")
                + " -> "
                + foreignKeys.getString("PKTABLE_NAME")
                + "."
                + foreignKeys.getString("PKCOLUMN_NAME"));
    }
}
```

This snippet assumes `connection` is open and `catalog`, `schema`, `tableName` have already been determined. `getImportedKeys()` returns the foreign keys that the current table uses to **reference other tables**. To find other tables referencing the current table, use `getExportedKeys(...)`.

## 6. Distinguishing `catalog`, `schema`, and Pattern

These three concepts are easily confused because each DBMS organizes namespaces differently:

- **Catalog**: a higher-level grouping in the JDBC metadata model, which may correspond to a database in some DBMSs.
- **Schema**: a namespace containing tables, views, and related objects according to the DBMS's organization.
- **Pattern**: a search string used for certain arguments such as `schemaPattern`, `tableNamePattern`, `columnNamePattern`; `%` matches multiple characters, `_` matches one character.

In metadata APIs, `null` usually indicates **no filter constraint applied**, whereas an empty string has a specific meaning of objects **without a catalog/schema** for the corresponding parameters. `null`, `""`, and `"%"` cannot be substituted arbitrarily.

Object names can also differ in casing. `storesUpperCaseIdentifiers()`, `storesLowerCaseIdentifiers()`, and `storesMixedCaseIdentifiers()` help inspect storage rules for **unquoted** identifiers. For quoted identifiers, JDBC provides the corresponding `stores...QuotedIdentifiers()` methods. Reusing names returned from metadata is more reliable than manually converting to lowercase or uppercase.

`getIdentifierQuoteString()` only provides the identifier quote delimiter reported by the DBMS; it is not a replacement for `PreparedStatement`. `PreparedStatement` binds **data values**, not table names or column names; when building dynamic SQL from object names, restrict allowed names and quote safely per product/driver.

## 7. Limitations of Metadata Discovery

`DatabaseMetaData` provides a common inspection surface, but you must understand these boundaries:

1. **The driver is the reporter.** Two drivers or two driver versions for the same server can differ in metadata completeness. Some methods throw `SQLException` if information cannot be retrieved.
2. **Access permissions affect object lists.** An account lacking privileges may not see certain tables/columns or may not be permitted to operate on them even if metadata describes them.
3. **Advertised support does not mean every statement works.** For instance, whether a `ResultSet` is updatable also depends on the SQL statement, table structure, and statement configuration.
4. **Metadata has a cost.** Scanning all tables, columns, and indexes can generate many system queries; limit scope and cache with an appropriate TTL rather than scanning on every request.
5. **Schemas change over time.** After a migration, cached entries can go stale; refresh when inspecting the current structure.
6. **It does not automatically guarantee full SQL portability.** Support methods help with branching and compatibility decisions, but SQL syntax, SQL types, DDL, and transaction behavior must still be tested on the actual DBMS.

When reading numeric limits such as `getMaxConnections()`, check each method's contract: many limits return `0` when **unknown or unlimited**, which should not be immediately interpreted as a capacity of zero.

## 8. How Do `DatabaseMetaData`, `ResultSetMetaData`, and `ParameterMetaData` Differ?

| API | Obtained From | Question Answered |
| --- | --- | --- |
| `DatabaseMetaData` | `connection.getMetaData()` | What capabilities does the database/driver have, and what tables and columns exist? |
| `ResultSetMetaData` | `resultSet.getMetaData()` | How many columns does **this query's** result have, and what are their labels/types? |
| `ParameterMetaData` | `preparedStatement.getParameterMetaData()` | What parameter information is available for the statement's placeholders? |

For example, to know what column labels and types `SELECT id, email FROM app_user` returns, `ResultSetMetaData` is the right API:

```java
try (PreparedStatement statement = connection.prepareStatement(
        "SELECT id, email FROM app_user");
     ResultSet rs = statement.executeQuery()) {

    java.sql.ResultSetMetaData resultMeta = rs.getMetaData();
    for (int index = 1; index <= resultMeta.getColumnCount(); index++) {
        System.out.printf("%s -> %d%n",
                resultMeta.getColumnLabel(index),
                resultMeta.getColumnType(index));
    }
}
```

JDBC column indexes start at **1**. `ParameterMetaData` capabilities also depend on the driver and statement; do not assume every parameter has an accurate type prior to binding or execution.

## 9. A Practical Application Workflow

Suppose you are building a data import tool that runs across multiple DBMSs:

1. Open a connection from `DataSource` and gather product/driver information using `DatabaseMetaData`; log non-sensitive details.
2. Query `supportsTransactions()`, `supportsBatchUpdates()`, and the required isolation level; choose a supported execution path.
3. If data needs to be mapped to an existing table, use `getTables()`, `getColumns()`, and `getPrimaryKeys()` to discover its structure.
4. Use `PreparedStatement` to import data, manage transactions per business requirements, and handle runtime errors.
5. Test with the target driver and DBMS, especially when using batches, rollbacks, generated keys, or schema changes.

```mermaid
flowchart TD
    A[Initialize JDBC connection] --> B[Read DatabaseMetaData]
    B --> C{Batch supported?}
    C -->|Yes| D[PreparedStatement.addBatch and executeBatch]
    C -->|No| E[PreparedStatement.executeUpdate one by one]
    D --> F[Check results and handle errors]
    E --> F
    B --> G[getTables/getColumns if schema discovery is needed]
```

## 10. Common Mistakes and Exercises

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Assuming every driver supports a feature | Failures in other environments | Check `supports...` and handle runtime errors |
| Calling `getTables()` without closing `ResultSet` | Holds JDBC resources too long | Close every metadata `ResultSet` with `try-with-resources` |
| Using `"_"` in `tableNamePattern` as a literal character | Returns unwanted objects | Use `getSearchStringEscape()` or filter by exact match |
| Confusing `null` with `""` for catalog/schema | Filters the wrong objects | Read the parameter contract for each method |
| Reading schema lists without considering privileges | Missing tables in results, misinterpreting the system | Verify account/permissions and environment |
| Using database product name as the sole condition for all branches | Coupled to product and version | Prefer metadata capabilities and real testing |
| Writing connection URL/username directly to logs | Leaks infrastructure details | Log only needed fields and mask sensitive info |

**Practice Exercises:**

1. Write a program that prints the database name, driver, and flags: `supportsTransactions()`, `supportsBatchUpdates()`, `supportsSavepoints()`, `supportsGetGeneratedKeys()`.
2. Use `getTables(null, null, "%", new String[]{"TABLE"})` to fetch tables visible to the account; pick a table and use `getColumns()` to print `COLUMN_NAME`, `TYPE_NAME`, `NULLABLE`, `ORDINAL_POSITION`.
3. Try a table with an underscore in its name, and compare search results when passing the name directly to `tableNamePattern` versus escaping the pattern properly.
4. Test two different driver/DBMS configurations (if available), noting similarities and differences in transaction support, batching, or catalog/schema layout. Do not make assumptions about return values without testing.

**Takeaway:** `DatabaseMetaData` is a tool for *discovering the capabilities and structure* of a JDBC connection. From that data, an application can choose an appropriate execution strategy, but it still must use the corresponding JDBC APIs, handle `SQLException`, manage resources, and verify behavior against the real database.
