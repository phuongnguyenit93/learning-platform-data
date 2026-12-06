# Configuring Catalog, Schema, and Session Parameters

## 1. Where Catalog and Schema Fit in JDBC Architecture

**JDBC (Java Database Connectivity)** is the Java API allowing applications to access relational databases through a driver. After obtaining a `java.sql.Connection`, the application needs to know which **namespace** its SQL statements will target and which **session settings** are currently in effect.

Two key concepts for identifying data objects are:

- **Catalog**: a grouping level for data objects that JDBC exposes via catalog APIs. On some DBMSs, a catalog corresponds closely to a *database*.
- **Schema**: a namespace organizing objects such as tables, views, or procedures; typically nested inside a catalog or database depending on the DBMS model.

Illustrative example of a sales system hierarchy:

```text
Catalog: commerce
  ├── Schema: sales
  │     ├── orders
  │     └── order_items
  └── Schema: inventory
        └── products
```

In this model, the `orders` table belongs to the `sales` schema, while `products` belongs to `inventory`. When executing `SELECT * FROM orders`, the DBMS must determine the **current schema or name-resolution rules** to know which table is referenced.

> **Note:** The tree above is a conceptual model. Not every DBMS implements both levels identically or permits switching catalogs/schemas on an existing connection. Terminology and syntax depend on the DBMS and JDBC driver.

## 2. How Do Catalogs and Schemas Differ Across DBMSs?

JDBC provides uniform methods, yet the meaning of catalog/schema remains shaped by the DBMS:

| DBMS | Common Interpretation | Things to Keep in Mind |
|---|---|---|
| **PostgreSQL** | Catalog usually corresponds to the connected database; a database contains multiple schemas | Switching to another database normally requires a new connection; schema and `search_path` govern unqualified table lookup |
| **MySQL** | What is commonly called a database is often mapped by the driver as a catalog | Support for `setSchema()` and schema mapping depend on the driver; do not assume PostgreSQL behavior |
| **SQL Server** | A database is a catalog; schemas (such as `dbo`, `sales`) live inside a database | Multi-part names like `database.schema.table` may appear depending on context and permissions |
| **Oracle Database** | Schemas are tied to object owners; many setups do not use catalogs in the above sense | Do not assume the connected account has privileges or ability to switch the current schema |

Accordingly, `setCatalog("commerce")` and `setSchema("sales")` do **not** mean JDBC creates a catalog or schema. They are requests to change the connection's working context, if supported by the driver and DBMS. Creating databases, creating schemas, and granting permissions are separate operations.

## 3. Qualified and Unqualified Table Names

Suppose two schemas, `sales` and `archive`, both contain a table named `orders`:

```text
sales.orders        ← active orders
archive.orders      ← archived orders
```

When a statement simply writes:

```sql
SELECT order_id FROM orders;
```

The DBMS resolves `orders` using the current context, such as the default schema or schema search path. If the context is wrong, the statement can query the wrong table or report that the table was not found.

When the DBMS supports schema-qualified syntax, you can specify explicitly:

```sql
SELECT order_id FROM sales.orders;
```

Some DBMSs also support three-part names with catalog, schema, and table—such as `commerce.sales.orders`—yet **no single three-part naming syntax works across every DBMS**. Case sensitivity and identifier quoting rules can also vary.

For SQL that must access an exact table regardless of session settings, **qualified table names** often make code clearer. When selecting a schema/catalog dynamically from input, validate against an allowlist: `?` placeholders in `PreparedStatement` bind **values**, not schema, table, or column names.

## 4. JDBC Methods to Read and Set Catalog and Schema

`Connection` provides the following methods:

| Method | Meaning | Notes |
|---|---|---|
| `getCatalog()` | Reads the current catalog name reported by the driver | May return `null` if none exists or it is inapplicable |
| `setCatalog(String catalog)` | Requests changing the current catalog | May fail or not behave as expected if unsupported by DBMS/driver |
| `getSchema()` | Reads the current schema reported by the driver | May return `null` or throw if unsupported |
| `setSchema(String schema)` | Requests changing the current schema | Support and DBMS mapping depend on the driver |

`getSchema()` and `setSchema()` were added in JDBC 4.1. When running with an older JDBC driver or an incomplete implementation, you may receive `SQLFeatureNotSupportedException` (a subclass of `SQLException`). Operations can also fail due to permissions, nonexistent names, or database access errors.

Example reading the context reported by the driver:

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class SessionInspector {
    private final DataSource dataSource;

    public SessionInspector(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void printNamespace() throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            System.out.println("Catalog: " + connection.getCatalog());
            System.out.println("Schema : " + connection.getSchema());
        }
    }
}
```

This assumes `DataSource` is configured and the driver supports these methods. `getCatalog()`/`getSchema()` reflect **how the driver views the context**; they do not necessarily list an entire schema search path or every DBMS-specific session setting.

### Scoped Schema Change for a Single Task

The following example assumes the DBMS/driver supports `setSchema("sales")`, that the schema exists, and that it contains an `orders(order_id)` table. The application sets the schema before running an unqualified query, then restores the previous schema before returning the connection:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class SalesOrderReader {
    private final DataSource dataSource;

    public SalesOrderReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void printOrderIds() throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            String previousSchema = connection.getSchema();

            try {
                connection.setSchema("sales");

                try (PreparedStatement statement = connection.prepareStatement(
                        "SELECT order_id FROM orders ORDER BY order_id");
                     ResultSet rs = statement.executeQuery()) {

                    while (rs.next()) {
                        System.out.println(rs.getLong("order_id"));
                    }
                }
            } finally {
                connection.setSchema(previousSchema);
            }
        }
    }
}
```

`getSchema()` captures the prior value before modifying it. The `finally` block attempts to restore the schema even if the query throws an exception; `try-with-resources` then closes the `Connection`. This assumes the driver accepts restoring the initial schema value (including `null` if that was returned). In applications using connection pools or framework-managed sessions/transactions, adhere to the system's state-reset policy; failures restoring the schema should be logged and handled so they do not mask the original query exception.

If the driver does not support switching schemas, a common alternative is using schema-qualified table names in SQL, such as `sales.orders` on DBMSs supporting that syntax. **Do not blindly apply** `setSchema()` or vendor-specific SQL syntax across all database types.

## 5. Checking Support Capabilities with `DatabaseMetaData`

JDBC provides `java.sql.DatabaseMetaData` so applications can discover how the driver describes catalogs, schemas, and object names.

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

public static void printNameRules(Connection connection) throws SQLException {
    DatabaseMetaData meta = connection.getMetaData();

    System.out.println("Catalog term: " + meta.getCatalogTerm());
    System.out.println("Schema term : " + meta.getSchemaTerm());
    System.out.println("Catalog separator: " + meta.getCatalogSeparator());
    System.out.println("Schemas in DML: " +
            meta.supportsSchemasInDataManipulation());
    System.out.println("Catalogs in DML: " +
            meta.supportsCatalogsInDataManipulation());
}
```

Here, `connection` is an open JDBC connection. Other helpful methods include `getCatalogs()` and `getSchemas()` to inspect visible catalogs/schemas, or `getTables(catalog, schemaPattern, tableNamePattern, types)` to look up tables.

For instance, listing tables in a schema via metadata:

```java
try (ResultSet tables = connection.getMetaData().getTables(
        null, "sales", "%", new String[] {"TABLE"})) {
    while (tables.next()) {
        System.out.println(tables.getString("TABLE_NAME"));
    }
}
```

Here `connection` is an open connection and `ResultSet` is `java.sql.ResultSet`. The first argument `null` means **do not narrow the search by catalog**; `"sales"` is the schema name pattern, and `"%"` is the wildcard for table names in metadata search patterns. Results depend on permissions, the driver, and how the DBMS maps catalogs/schemas; `null` does not mean “a catalog literally named `null`”.

Metadata is useful for **inspecting support capabilities and real names**, yet it does not replace reading driver documentation to understand exactly how `setCatalog()` or `setSchema()` affects a session.

## 6. Session Parameters Beyond Catalog and Schema

A `Connection` also carries or influences several **database session properties**. These settings directly affect transactions, consistency, performance, and how SQL statements execute.

| JDBC Setting | Common API | Meaning and Notes |
|---|---|---|
| Auto-commit mode | `getAutoCommit()` / `setAutoCommit(boolean)` | When `true`, each statement may commit per JDBC rules; set `false` to manage transactions with `commit()` and `rollback()` |
| Transaction isolation level | `getTransactionIsolation()` / `setTransactionIsolation(int)` | Selects levels like `TRANSACTION_READ_COMMITTED` if supported by DBMS/driver; affects concurrency phenomena |
| Read-only hint | `isReadOnly()` / `setReadOnly(boolean)` | May help driver/DBMS optimize; **not a security permission enforcement mechanism** |
| Current catalog | `getCatalog()` / `setCatalog(String)` | Adjusts catalog context as supported by driver |
| Current schema | `getSchema()` / `setSchema(String)` | Adjusts schema context as supported by driver |
| Cursor holdability across commit | `getHoldability()` / `setHoldability(int)` | Controls whether `ResultSet` cursors close or stay open after commit, depending on result type and driver |
| Client info | `getClientInfo()` / `setClientInfo(...)` | Sets driver-supported client metadata; should not be used for authentication or authorization |
| Network timeout | `getNetworkTimeout()` / `setNetworkTimeout(Executor, int)` | Maximum wait time for certain `Connection` network operations; depends on driver and environment |

For isolation and holdability, constants are defined on `Connection` and `ResultSet`, such as `Connection.TRANSACTION_REPEATABLE_READ` and `ResultSet.HOLD_CURSORS_OVER_COMMIT`. Not every DBMS supports every option. You can query metadata via `supportsTransactionIsolationLevel(...)` or `supportsResultSetHoldability(...)`.

**Commonly misunderstood settings:**

- `setReadOnly(true)` is merely a JDBC hint of read-only intent; to prevent writes, enforce database permissions or appropriate access controls.
- `setClientInfo("ApplicationName", "order-service")` works only if the driver recognizes that property; it may throw `SQLClientInfoException`.
- `setNetworkTimeout(...)` is not the same as `Statement.setQueryTimeout(...)`. The former governs connection network operation wait times, whereas the latter requests an execution timeout on a statement per API/driver.
- Session properties such as timezone, date-time formatting locale, `search_path`, SQL roles, or optimizer settings **have no universal `Connection` API** across all DBMSs. They typically must be configured via driver properties, connection URLs, or vendor-specific SQL statements.

## 7. When to Change Settings and Transaction Boundaries

Set catalog, schema, isolation level, read-only hint, and auto-commit mode **before starting SQL operations that depend on those settings**. Changing certain properties mid-transaction may be rejected, take effect under special rules, or produce unpredictable behavior across drivers.

Example JDBC transaction with an explicit isolation level:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public void updateCustomer(DataSource dataSource, long id, String fullName)
        throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        // Configure before starting the transaction.
        connection.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
        connection.setAutoCommit(false);

        try {
            try (PreparedStatement statement = connection.prepareStatement(
                    "UPDATE customers SET full_name = ? WHERE id = ?")) {
                statement.setString(1, fullName);
                statement.setLong(2, id);
                statement.executeUpdate();
            }

            connection.commit();
        } catch (SQLException | RuntimeException failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                failure.addSuppressed(rollbackError);
            }
            throw failure;
        }
    }
}
```

This assumes `customers(id, full_name)` exists, `DataSource` is properly configured, and the DBMS supports `TRANSACTION_READ_COMMITTED`. It illustrates configuring settings **before** the transaction, committing on success, and rolling back on failure. When session properties must be restored before returning to a pool, coordinate with the pool library or transaction manager; do not toggle auto-commit arbitrarily mid-stream. Under JDBC, toggling `autoCommit` can end/commit the active transaction.

**Scope of effect:** `setSchema()` affects subsequent SQL statements on **that specific connection**, not all connections across the application. Likewise, `setTransactionIsolation()` is a per-connection attribute, while system defaults may be set by the DBMS or framework. Opening a new connection may start with different defaults or with defaults configured by the pool.

## 8. Session-Altering SQL Commands: Powerful Yet Vendor-Specific

Beyond standard APIs, many DBMSs offer vendor syntax to modify session state. Examples:

| DBMS | Example Statement | Notes |
|---|---|---|
| PostgreSQL | `SET search_path TO sales, public` | Adjusts schema lookup order for unqualified names; consider security risks of schemas on the search path |
| PostgreSQL | `SET LOCAL statement_timeout = '3s'` | Applies within the current transaction when used properly; expires when the transaction ends |
| MySQL | `SET SESSION time_zone = '+00:00'` | Changes the MySQL session timezone, affecting how certain temporal values are handled |
| SQL Server | `USE SalesDb` | Selects a database for the session in SQL Server syntax, if permitted |
| Oracle Database | `ALTER SESSION SET CURRENT_SCHEMA = SALES` | Changes the schema used to resolve unqualified names; does not grant extra privileges |

These are **DBMS-specific illustrative examples**, not portable SQL usable across all drivers. Some DBMSs also provide JDBC URL or `Properties` parameters at connection creation to set session defaults. Parameter names, timezone/role support, and evaluation order depend on the driver.

PostgreSQL example executing a session-configuration statement via JDBC:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "SET search_path TO sales, public")) {
    statement.execute();
    // Subsequent SQL statements on this connection see the updated search_path.
}
```

This assumes `dataSource` and the schemas are properly set up. On pooled connections, **`SET`-style settings can persist after returning the handle** if the pool does not reset that session state. Therefore, avoid applying long-lived `SET` commands carelessly on shared connections. Design explicit session initialization/cleanup policies, or use transaction-scoped settings when offered by the DBMS and appropriate.

Schema and role names are **security-sensitive identifiers or configuration values**; never concatenate unvalidated input directly into SQL statements that switch schemas, roles, or session parameters.

## 9. Connection Pools and the Risk of Session State Leakage

Applications typically borrow a `Connection` from a pooled `DataSource`. Calling `close()` returns the logical handle to the pool; **the underlying physical connection may be reused** for another request. Consequently, session configuration becomes critical:

```text
Request A                       Connection pool                  Request B
    │                                 │                              │
    ├── borrow Connection ───────────►│                              │
    ├── setSchema("sales")            │                              │
    ├── execute query                 │                              │
    └── close() ─────────────────────►│                              │
                                      ├── inspect / reset state      │
                                      └─────────────────────────────►│ borrow
                                                                     │
                                                  Expected: default schema
```

If the pool fails to restore settings and application code does not clean up, Request B might inadvertently query the schema Request A selected. Similarly, a connection might carry over `autoCommit=false`, isolation level, read-only mode, client info, timeouts, or DBMS-specific `SET` values.

A practical workflow should follow these principles:

1. **Configure defaults at pool creation**: account, database, schema, isolation, and application-appropriate defaults.
2. **Scope changes narrowly**: only adjust catalog/schema/session attributes when a task truly needs them, before starting queries or transactions.
3. **End transactions explicitly**: `commit()` or `rollback()` before finishing the borrow; do not assume `close()` commits as desired.
4. **Restore modified state** or rely on verified pool reset mechanisms. Pay special attention to DBMS-managed `SET` parameters, as pools may only reset selected JDBC properties.
5. **Close handles via `try-with-resources`** to prevent connection leaks; never use a closed handle or share one handle concurrently across requests.
6. **Verify with integration tests**: borrow a connection, change schema or a setting, return it, borrow again, and verify expected state against the actual DBMS, driver, and pool.

In systems using a framework transaction manager, connection configuration may be owned by the framework. Respect the framework's transaction lifecycle and conventions to avoid configuring session state in ways that conflict with managed transactions.

## 10. Diagnosing Catalog, Schema, and Session Configuration Errors

| Symptom | Possible Cause | What to Check |
|---|---|---|
| `Table not found`, `relation does not exist` | Default schema or search path differs from expectations | Print `getCatalog()`/`getSchema()` if supported; check qualified names, permissions, and actual names |
| `setSchema()` throws `SQLFeatureNotSupportedException` | Driver does not support that API or feature | Read driver docs; consider schema-qualified SQL or DBMS-specific config |
| `setCatalog()` does not switch to another database | Catalog mapping limits or connection policy | Check driver capabilities; opening a new connection to the target DB may be required |
| Query succeeds in Request A, fails in B | Pooled connection session state was not reset | Check schema, `search_path`, transaction, read-only, and session `SET` values after borrowing |
| `setTransactionIsolation()` fails | Isolation level unsupported or changed at wrong time | Check `DatabaseMetaData`, DB config, and transaction boundaries |
| `setReadOnly(true)` still allows writes | Read-only may only be a JDBC hint | Enforce DBMS permissions; never rely on this flag for security |
| Inconsistent query durations | Timeouts or session settings differ across connections | Check `setQueryTimeout`, `setNetworkTimeout`, and DBMS-specific timeouts |

When investigating, record the driver, DBMS, `getCatalog()`, `getSchema()` (if supported), auto-commit state, isolation level, `SQLException` details, and when the connection was borrowed from the pool. Only log allowed configuration details; never store passwords, tokens, or sensitive parameter values.

## 11. Thought Exercise: Two Schemas Both Having an `orders` Table

Suppose a database supports schemas `sales` and `archive`, each containing an `orders` table. Two tasks A and B share one connection pool:

1. A borrows a connection, calls `setSchema("archive")`, and runs `SELECT * FROM orders`.
2. A calls `close()` to return the logical handle to the pool.
3. B borrows a connection and runs `SELECT * FROM orders`, intending to read the `sales` table.

**Question:** Is B guaranteed to query `sales.orders`?

**Answer:** No. If B receives the same physical connection and A's schema state was not restored, B risks reading `archive.orders`. Conversely, the pool might have reset the state or handed out a different physical connection; you cannot deduce the outcome merely from A calling `close()`.

**Prevention:** B can use the qualified query `SELECT * FROM sales.orders` if the DBMS supports it, or the application can ensure the desired schema is properly set/restored and that the pool resets state under a tested contract. Choosing between these approaches depends on multi-tenant design, DB account privileges, and driver capabilities.

**Key takeaway:** Catalog and schema define the **object name resolution context**, while auto-commit, isolation, read-only, and session settings govern **how SQL operations behave**. In JDBC, `Connection` is where you interact with these settings, yet exact behavior is determined by the DBMS, driver, and connection pool. Configuring explicitly before use, ending transactions cleanly, and verifying state restoration help avoid querying the wrong schema and hard-to-reproduce bugs.
