# Configuring `readOnly`, `catalog`, and `schema` in JDBC Connection Management

## 1. Three Configuration Properties on a Connection

**JDBC (Java Database Connectivity)** provides APIs in `java.sql` and `javax.sql` for Java to access relational databases. After obtaining a `Connection` object, an application can configure several properties that affect how the driver and database management system (DBMS) use that connection.

In **connection management**, three common properties are:

- **`readOnly`:** informs the driver that the application intends to use the connection primarily for reading.
- **`catalog`:** specifies the object naming scope at the catalog level as defined by the DBMS.
- **`schema`:** specifies the default schema namespace for resolving unqualified object names.

They serve three distinct purposes. A connection can be marked `readOnly=true` without changing its catalog/schema; conversely, changing schema **does not automatically** make queries read-only or grant extra permissions.

| Property | Setter Method | Getter Method | Purpose |
| --- | --- | --- | --- |
| Read-only hint | `Connection.setReadOnly(boolean)` | `Connection.isReadOnly()` | Signals read intent, which may enable optimizations or policy routing implemented by the driver/DBMS. |
| Current catalog | `Connection.setCatalog(String)` | `Connection.getCatalog()` | Selects the catalog/naming context at the level supported by the DBMS and driver. |
| Current schema | `Connection.setSchema(String)` | `Connection.getSchema()` | Selects the default schema for resolving table, view, and other object names. |

> **Important distinction:** These are properties of the **JDBC connection**, not an authorization mechanism. Having a driver report `readOnly` enabled does not replace SQL account privileges, DBMS-enforced read-only transactions, or database access controls.

## 2. How Do Catalog and Schema Differ?

JDBC models data naming hierarchy in levels *catalog → schema → object*, though exact meanings depend on the DBMS. An object name can be represented as:

~~~text
catalog.schema.table
~~~

Not every DBMS supports all three levels or uses the same separators. Many systems allow omitting catalog/schema and rely on the connection's default context.

~~~mermaid
flowchart TD
    C[Catalog: object scope] --> S1[Schema: sales]
    C --> S2[Schema: reporting]
    S1 --> T1[(orders)]
    S1 --> T2[(customers)]
    S2 --> T3[(monthly_summary)]
~~~

**Examples by DBMS family (for orientation):**

| DBMS | What Catalog Typically Corresponds To | What Schema Typically Corresponds To | Notes When Switching Context |
| --- | --- | --- | --- |
| PostgreSQL | The connected database. | Namespace inside the database, e.g., `public`, `sales`. | Cannot switch to another PostgreSQL database merely by changing schema; normally requires another connection to that database. |
| MySQL / MariaDB | The selected database. | The term *schema* is typically used nearly synonymously with *database*. | How the driver maps `setCatalog`/`setSchema` must be verified per specific version. |
| Microsoft SQL Server | Database within the instance. | Namespace inside the database, e.g., `dbo`, `sales`. | Switching databases and selecting default schema are different behaviors; check driver and account privileges. |
| Oracle Database | No simple mapping to database in the PostgreSQL sense. | Namespace tied to user/schema; current naming context can be chosen via DBMS mechanisms. | Do not infer service name, instance, or pluggable database from catalog name. |

These examples help build intuition, but **are not a guarantee** that `setCatalog` or `setSchema` works identically across all DBMSs. The JDBC API standardizes the calls; the driver and server determine the actual semantics and limits.

### 2.1. Unqualified vs. Qualified Names

Suppose you are working in the `sales` schema:

~~~sql
-- Unqualified name: depends on the object search context.
SELECT id, total_amount
FROM orders
WHERE id = ?;

-- Schema-qualified name: less dependent on default schema.
SELECT id, total_amount
FROM sales.orders
WHERE id = ?;
~~~

The name `sales.orders` can still be partially qualified if the DBMS uses multiple namespace levels. Fully qualified naming syntax, case sensitivity rules, and identifier quoting vary by DBMS.

**Selection rule:** If an application always runs against a stable schema, you can configure the schema when creating the connection or write the schema explicitly in SQL. If the same application accesses multiple tenants/schemas, ensure context does not leak from a previous request to the next.

## 3. Lifecycle of Properties on a `Connection`

A connection typically goes through these steps:

~~~mermaid
flowchart LR
    A[Acquire Connection from DataSource] --> B[Set readOnly / catalog / schema]
    B --> C[Create PreparedStatement]
    C --> D[Execute SQL and read ResultSet]
    D --> E[Close ResultSet / Statement]
    E --> F[Restore required state]
    F --> G[close / return to pool]
~~~

Timing of property changes matters:

1. **Set before creating the statements that need them.** A statement that is already prepared may bind to the schema/catalog at prepare time; changing schema afterward does not guarantee existing statements re-resolve names.
2. **Set `readOnly` before a transaction starts.** Per the JDBC contract, do not call `setReadOnly(...)` while inside an active transaction.
3. **Do not change catalog/schema mid-transaction as a substitute for transaction control.** Effectiveness can be undefined or vary across DBMSs. Select the context before performing work inside the transaction.
4. **Restore state before returning the connection to the pool.** Calling `close()` on a pooled connection typically returns the proxy to the pool rather than immediately closing the physical connection; leftover properties can affect another request if the pool does not reset them completely.

In applications using Spring or a transaction framework, configure these properties using the **same layer managing transactions and connections**, avoiding manual state changes while the framework holds the connection.

## 4. Setting `readOnly`: Only a Read-Intent Hint

### 4.1. How to Call It

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setReadOnly(true);

    System.out.println("Read-only hint = "
            + connection.isReadOnly());

    try (PreparedStatement statement = connection.prepareStatement(
            "SELECT id, name FROM app_user WHERE id = ?")) {
        statement.setLong(1, 101L);

        try (ResultSet rs = statement.executeQuery()) {
            if (rs.next()) {
                System.out.println(rs.getString("name"));
            }
        }
    }
}
~~~

Here `dataSource` is a `javax.sql.DataSource` configured with a JDBC driver. `getConnection()` allocates the connection; `setReadOnly(true)` signals read-only intent; `try-with-resources` ensures statement, result set, and connection closure.

**`isReadOnly() == true` only confirms the state reported by the JDBC driver**, not proof that the DBMS will block every `INSERT`, `UPDATE`, or `DELETE`. Depending on the driver, the flag may serve as an optimization hint, influence transaction/routing behavior, or be limited.

### 4.2. Why `readOnly` Is Not a Security Boundary

The following measures play different roles:

| Measure | Primary Purpose | Can It Replace Database Privileges? |
| --- | --- | --- |
| `Connection.setReadOnly(true)` | Hint or state setting per driver/DBMS. | **No.** |
| Account with only `SELECT` privilege | Restricts SQL permissions on the database side. | Is itself a privilege control measure. |
| DBMS-enforced read-only transaction | Restricts data-modifying operations per DBMS semantics. | Adds per-transaction control; does not replace account management. |
| Accessing a read-only replica | Directs read load to a database configured for reads. | Depends on operational setup and actual privileges. |

If an endpoint must strictly never modify data, **use least-privilege database accounts** along with appropriately protected transactions or endpoints. Do not rely on `setReadOnly(true)` to stop buggy code or attackers from performing writes.

### 4.3. When Should It Be Enabled?

- In read-only query operations, when the driver and infrastructure benefit from the hint.
- When a transaction framework requires explicitly defining a read flow, such as configuring a corresponding read-only transaction.
- When there is a read/write connection routing strategy **verified** to be compatible with the driver, proxy, and pool.

Do not assume that merely enabling `readOnly` makes the driver automatically route all requests to a read replica. Some solutions implement custom routing mechanisms, while others do not.

## 5. Setting `catalog`: Selecting Context at the Catalog Level

### 5.1. Calling and Reading Back

~~~java
try (Connection connection = dataSource.getConnection()) {
    String originalCatalog = connection.getCatalog();
    System.out.println("Original catalog: " + originalCatalog);

    connection.setCatalog("appdb");

    System.out.println("Current catalog: "
            + connection.getCatalog());
}
~~~

This example illustrates API usage. The name `appdb` is meaningful only if the target DBMS/driver supports such a catalog and the account has access privileges.

Some drivers do not support changing catalog via JDBC or only support it within the current scope; they may **ignore the request** or report an error depending on the contract and implementation. Therefore, **read back the value and test query behavior**, rather than assuming `setCatalog("appdb")` always switches physical databases.

### 5.2. Do Not Confuse Catalog with JDBC URL

The JDBC URL usually specifies the database/server when establishing the connection:

~~~text
jdbc:postgresql://db.example.com:5432/appdb
jdbc:mysql://db.example.com:3306/appdb
jdbc:sqlserver://db.example.com:1433;databaseName=appdb
~~~

In PostgreSQL, the database is chosen when opening the connection; you cannot use `setCatalog` to turn the same connection into a connection to a different PostgreSQL database. If business logic needs another database, you normally must select the appropriate URL or `DataSource`.

In DBMSs that support selecting the current database after connecting, `setCatalog` can affect unqualified names. However, never use it as a mechanism to switch servers, swap credentials, or bypass permissions.

## 6. Setting `schema`: Selecting the Default Namespace

### 6.1. How to Call It

~~~java
try (Connection connection = dataSource.getConnection()) {
    String originalSchema = connection.getSchema();
    System.out.println("Original schema: " + originalSchema);

    connection.setSchema("sales");
    System.out.println("Current schema: "
            + connection.getSchema());

    try (PreparedStatement ps = connection.prepareStatement(
            "SELECT id, total_amount FROM orders WHERE id = ?")) {
        ps.setLong(1, 501L);

        try (ResultSet rs = ps.executeQuery()) {
            if (rs.next()) {
                System.out.println(rs.getBigDecimal("total_amount"));
            }
        }
    }
}
~~~

`Connection.setSchema(String)` and `getSchema()` have been available since **JDBC 4.1 (Java 7)**. A driver may not support schemas or may map them specially; check the documentation and readback values. For some drivers, changes may be ignored if the feature is unsupported.

**Important point:** Changing schema can affect unqualified table, view, sequence, or procedure names in SQL. It **does not create the schema**, does not grant access permissions to the schema, and does not guarantee changing name resolution for previously prepared statements.

### 6.2. Using Schema as Tenant Isolation?

Suppose tenants A and B have two different schemas: `tenant_a` and `tenant_b`. Switching schemas lets SQL reuse the table name `orders`, but **does not by itself guarantee data isolation**.

A secure multi-tenant design simultaneously requires:

- Binding the tenant from authentication and enforcing access control in the DBMS.
- Selecting the schema from a validated allowlist/routing map, never trusting raw user-supplied input directly.
- Restoring context when returning the connection to the pool; preventing tenant A from accidentally reading tenant B's schema.
- Testing failure, timeout, rollback, and pool connection-reuse scenarios.
- Checking how the framework caches statements, table names, and metadata per schema.

In JDBC, `PreparedStatement` `?` placeholders apply to **data values**, not directly to schema/table names. When SQL must include identifier names, use a trusted mapping or proper DBMS identifier quoting; never concatenate strings from arbitrary input.

## 7. Integrated Example: Setting All Three Properties and Querying

The following example demonstrates the sequence borrow connection → save initial state → configure → query → restore. It targets a driver/DBMS **confirmed to support `getSchema/setSchema` and `getCatalog/setCatalog`** on the target namespace.

Assume table `app_user(id, name)` exists in schema `sales` of catalog `appdb`, and the pool returns connections with `autoCommit=true`.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class JdbcConnectionSettings {
    private JdbcConnectionSettings() {}

    public record UserRow(long id, String name) {}

    public static List<UserRow> findUsers(
            DataSource dataSource,
            String targetCatalog,
            String targetSchema,
            long minId) throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                        "Example requires connection in autoCommit=true; "
                        + "do not manually alter a managed transaction state");
            }

            boolean oldReadOnly = connection.isReadOnly();
            String oldCatalog = connection.getCatalog();
            String oldSchema = connection.getSchema();

            try {
                // Select namespace before creating statements.
                connection.setCatalog(targetCatalog);
                connection.setSchema(targetSchema);

                // Configure before executing SQL/transaction.
                connection.setReadOnly(true);

                // Readback to detect the driver's actual context.
                System.out.println("readOnly=" + connection.isReadOnly());
                System.out.println("catalog=" + connection.getCatalog());
                System.out.println("schema=" + connection.getSchema());

                List<UserRow> result = new ArrayList<>();

                try (PreparedStatement ps = connection.prepareStatement(
                        "SELECT id, name FROM app_user WHERE id >= ?")) {
                    ps.setLong(1, minId);

                    try (ResultSet rs = ps.executeQuery()) {
                        while (rs.next()) {
                            result.add(new UserRow(
                                    rs.getLong("id"),
                                    rs.getString("name")));
                        }
                    }
                }

                return List.copyOf(result);
            } finally {
                // Data has been read and statements closed before resetting.
                // Restore namespace to the exact original catalog/schema.
                connection.setCatalog(oldCatalog);
                connection.setSchema(oldSchema);
                connection.setReadOnly(oldReadOnly);
            }
        }
    }
}
~~~

Usage:

~~~java
List<JdbcConnectionSettings.UserRow> rows =
        JdbcConnectionSettings.findUsers(
                dataSource, "appdb", "sales", 1L);

System.out.println("Row count: " + rows.size());
~~~

### 7.1. Assumptions to Know Before Using the Example

1. **Target supports namespace switching.** In PostgreSQL, `setCatalog("appdb")` cannot switch databases if the connection was not opened to that database. If the target is already in the URL, only set catalog when truly needed and permitted by the driver.
2. **No framework-managed transaction is active.** The example requires `autoCommit=true` to avoid changing `readOnly` mid-transaction; when using Spring/JTA, delegate connection settings to the transaction management layer.
3. **Readback alone is insufficient to prove data comes from the right schema.** A driver may return normalized values or ignore changes; test actual queries/schemas in the target environment.
4. **State restoration can fail.** The simple `finally` block keeps the idea clear; in production, handle restoration errors carefully so reset failures do not mask the primary exception, and ensure the pool evicts connections whose state is no longer reliable.
5. **Unbounded row count.** This is an API example; real queries need pagination or business limits when data is large.

**Specifically:** A pool may automatically reset some properties, but **do not assume every pool resets catalog and schema**, especially when the driver manages namespaces via custom session state. If an application must switch context per request, verify the behavior of the exact pool and driver version.

### 7.2. Reset Order and Error Preservation

When restoring, if schema depends on catalog, restore catalog first and then restore schema. Only once all states are restored or the connection is safely discarded is the connection fit to serve another request/tenant.

In production code, extract a dedicated restoration helper to:

- Attempt restoring necessary properties even if one step fails.
- Preserve the original SQL exception, adding restoration failures as `suppressed exceptions` when appropriate.
- Mark/invalidate the connection when session state can no longer be trusted.
- Let the framework transaction/pool manager handle resets if it has an explicit support contract.

If switching schema/catalog is merely to set a default for the entire application, the simpler option is declaring **the context when configuring DataSource/URL/pool** using driver-supported options, avoiding constant switching on every query.

## 8. Checking Support and Available Namespaces

JDBC provides `DatabaseMetaData` to inspect driver/database capabilities before relying on a feature.

~~~java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public static void inspectNamespaces(DataSource dataSource)
        throws SQLException {

    try (Connection connection = dataSource.getConnection()) {
        DatabaseMetaData meta = connection.getMetaData();

        System.out.println("DBMS: "
                + meta.getDatabaseProductName());
        System.out.println("Driver: "
                + meta.getDriverName());

        System.out.println("Catalog term: "
                + meta.getCatalogTerm());
        System.out.println("Schema term: "
                + meta.getSchemaTerm());
        System.out.println("Catalog separator: "
                + meta.getCatalogSeparator());

        System.out.println("Catalog in DML: "
                + meta.supportsCatalogsInDataManipulation());
        System.out.println("Schema in DML: "
                + meta.supportsSchemasInDataManipulation());

        System.out.println("Current catalog: "
                + connection.getCatalog());
        System.out.println("Current schema: "
                + connection.getSchema());

        try (ResultSet catalogs = meta.getCatalogs()) {
            while (catalogs.next()) {
                System.out.println("Catalog: "
                        + catalogs.getString("TABLE_CAT"));
            }
        }

        try (ResultSet schemas = meta.getSchemas()) {
            while (schemas.next()) {
                System.out.println("Schema: "
                        + schemas.getString("TABLE_SCHEM"));
            }
        }
    }
}
~~~

**Meaning of the methods:**

| Metadata | Helps Answer | Does Not Prove |
| --- | --- | --- |
| `getCatalogTerm()` / `getSchemaTerm()` | What terminology the DBMS uses for each namespace level. | Every catalog/schema can be switched between freely. |
| `getCatalogSeparator()` | Catalog separator in qualified names according to the driver. | Identifier syntax is identical across DBMSs. |
| `supportsCatalogsInDataManipulation()` | Whether catalog can be used when naming objects in DML statements. | `setCatalog()` will switch physical databases. |
| `supportsSchemasInDataManipulation()` | Whether schema can be used when naming objects in DML statements. | `setSchema()` is always implemented or effective. |
| `getCatalogs()` / `getSchemas()` | List of namespaces advertised/visible via metadata. | Current user has privileges on every object inside them. |
| `getCatalog()` / `getSchema()` | Connection context reported by the driver. | Existing prepared statements automatically switch context or have no permission issues. |

`DatabaseMetaData.getSchemas()` also has overloads accepting catalog/schema patterns for filtering. Returned lists depend on driver version and account privileges, so do not conclude a schema does not exist solely from an empty result without further evidence.

**Version note:** `getSchema()`/`setSchema()` were introduced in JDBC 4.1. Some drivers may throw `SQLException`/`SQLFeatureNotSupportedException` when an operation is unsupported, or ignore the setting depending on contract. Code must handle compatibility for the target driver.

## 9. Configuration Order When Using Transactions

These properties interact with transactions in different ways:

| Operation | When Should It Be Executed? | Risk If Changed Mid-Transaction |
| --- | --- | --- |
| `setReadOnly(true/false)` | **Before the transaction starts.** | Violates the JDBC contract or raises `SQLException`. |
| `setCatalog(...)` | Before preparing and starting the SQL flow needing the target catalog. | No guarantee current statements/transactions use the new context as intended. |
| `setSchema(...)` | Before preparing and executing SQL statements using the target schema. | Can cause inconsistent behavior between old and new statements. |
| `setAutoCommit(false)` | When the transaction owner decides to open a logical transaction. | Framework may already manage transactions; manually changing state causes conflicts. |
| `commit()`/`rollback()` | Per business boundaries and transaction-management framework. | Arbitrary state changes can break atomicity. |

Example ordering **only when the application manages transactions manually, without a framework owning the connection**:

~~~java
try (Connection connection = dataSource.getConnection()) {
    // Newly borrowed connection; SQL work has not started yet.
    connection.setReadOnly(true);
    connection.setSchema("reporting");

    connection.setAutoCommit(false);
    try {
        // SELECT statements in the read transaction.
        readReport(connection);
        connection.commit();
    } catch (SQLException | RuntimeException ex) {
        connection.rollback();
        throw ex;
    }
}
~~~

`readReport(connection)` is an application-defined data-reading helper. The snippet focuses on **configuration ordering**; in pooled systems, add restoration of `autoCommit`, `readOnly`, and `schema` per the pool/driver contract. Since `rollback()` itself can fail, production systems must preserve the primary exception and attach rollback errors to diagnostic info.

**A nuance:** Some DBMSs treat read-only transactions as a distinct server-level SQL mode, separate from the `Connection.setReadOnly(true)` hint. To guarantee a transaction performs no writes, verify DBMS enforcement mechanisms and database privileges instead of inferring from the API.

## 10. Managing State in a Connection Pool

In web applications, `DataSource` normally uses a connection pool. Suppose two requests serve two tenants:

~~~text
Request A: borrows Connection #7 -> setSchema("tenant_a") -> query -> close()
Request B: borrows Connection #7 -> query without setSchema -> might see tenant_a
~~~

If the pool/driver does not reset schema, B can run SQL under A's namespace. This is a **leaked session state** bug.

Design safeguards:

1. **Prefer fixed namespace configuration** on a `DataSource` when all connections share the same catalog/schema.
2. **With multiple tenants**, ensure every connection borrow sets the full context before SQL statements, even after errors.
3. **Verify reset** upon return to the pool. Dedicated pool/framework hooks for schema/catalog may be needed, not just calling `close()`.
4. **Enforce data access isolation at the DBMS**, such as per-tenant accounts or appropriate row-level security policies. `setSchema` is not an authorization wall.
5. **Test under concurrent load**, where multiple requests reuse a physical connection; do not test solely on fresh connections.
6. **Align with transaction lifecycle** so schema/catalog is never changed mid-transaction.

### 10.1. Avoid Caching Context Beyond Connection Lifespan

Never store `Connection` in a static variable shared across requests or threads. Never reuse a `PreparedStatement` created under schema A to query tenant B assuming that changing schema updates the already-prepared statement.

For statement caches, understand that caches tie to the connection, SQL string, schema/catalog metadata, and driver name resolution; misconfigured pools/drivers can yield unexpected results. When namespaces can vary, choose explicit management and back it with integration tests.

## 11. Verification After Configuration

After calling `setReadOnly`, `setCatalog`, or `setSchema`, perform at least these checks:

1. **Read back JDBC state** via `isReadOnly()`, `getCatalog()`, and `getSchema()`.
2. **Run a verification query** against a known table/view in the target namespace, using an account and privileges equivalent to production.
3. **Verify actual semantics** when features matter, such as read-only routing, default schema, read/write permissions, and unqualified table resolution.
4. **Verify lifecycle through the pool:** close/re-borrow connections, inject errors mid-flow, and run multiple tenants concurrently.
5. **Log appropriately:** logical datasource name, driver/database version, normalized state; never log passwords or URLs containing secrets.

For example, do not rely solely on:

~~~java
connection.setSchema("sales");
assert "sales".equals(connection.getSchema());
~~~

That check can be a useful configuration signal, yet it **does not prove** that `SELECT * FROM orders` accessed the intended business table, especially when schema search paths, synonyms, statement caches, or name resolution rules differ.

To prevent mixing data between two schemas sharing table names, use distinct test data across schemas A/B and verify that interleaved A/B requests return their own data across repeated pool reuse.

## 12. Common Errors and Diagnostics

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| `setReadOnly(true)` yet writes still succeed | Driver treats it as a hint, DBMS does not enforce read-only, or account still has write privileges. | Database privileges, transaction mode, driver docs. |
| `setReadOnly()` throws `SQLException` | Changed mid-transaction, unsupported by driver, or invalid connection state. | Auto-commit, transaction lifecycle, SQLState, and driver docs. |
| `setCatalog("x")` does not switch database | DBMS does not support switching databases via this API or driver ignores it. | `getCatalog()`, JDBC URL, DBMS capabilities and limits. |
| `setSchema("x")` does not change SQL results | Driver ignores it, statement was prepared earlier, SQL uses qualified names, or search path differs. | `getSchema()`, prepare timing, actual query, driver settings. |
| Table exists yet `table not found` | Wrong catalog/schema, identifier case sensitivity, table name, or privileges. | Fully qualified name, metadata, account/grants. |
| Tenant B request sees tenant A data | Leaked session context from connection pool, under-qualified SQL, or authorization bug. | State reset, pool reuse test, tenant authorization in DBMS. |
| Changing namespace breaks transaction | Changed mid-transaction or framework transaction controls connection. | Timing of setter, commit/rollback, transaction owner. |
| `getSchema()` unsupported | Legacy driver/JDBC API level or unimplemented method. | Java runtime, driver version, and provider guide. |

When handling `SQLException`, log **`SQLState` and vendor error code** if helpful. Never attempt to "fix" errors by catching everything and ignoring namespace state; that can cause queries to run against the wrong database/schema.

## 13. Three Practice Scenarios

### 13.1. Read-Only Reporting Service

**Requirement:** A reporting API only executes `SELECT` on table `reporting.monthly_summary`.

A suitable design uses a `DataSource` with a read-only account, configures schema `reporting` on the connection, and, if supported by the driver, uses `setReadOnly(true)`. Prefer schema-qualified queries when logic/schema is stable. Verify the DBMS rejects writes via account privileges; do not treat the read-only flag as a security certification.

### 13.2. Multi-Tenant Application Using One Schema per Tenant

**Requirement:** Tenants A/B have namespaces `tenant_a`/`tenant_b` sharing identical table structures.

The design must decide the DBMS isolation level, then implement context propagation and restoration aligned with the connection/transaction lifecycle. Test interleaved A–B–A requests on the same pool and check for namespace leakage when exceptions occur. Dedicated pools or datasources per tenant may be warranted depending on security and load requirements.

### 13.3. Application Connecting to Two PostgreSQL Databases

**Requirement:** A service must read from database `sales_db` and database `analytics_db` on the same PostgreSQL server.

Use connections with **corresponding JDBC URLs/`DataSource`s** for each database. `setSchema("analytics")` only switches namespaces *within the currently connected database*; `setCatalog("analytics_db")` does not turn a PostgreSQL connection on `sales_db` into a connection to another database. If cross-database aggregation is needed, the application must adopt an appropriate architectural solution and examine transaction boundaries across sources.

## 14. Project Adoption Checklist

- [ ] Clearly distinguish **readOnly**, **catalog**, and **schema** semantics in the target DBMS.
- [ ] Verify JDBC driver version and support for `getSchema/setSchema` and `getCatalog/setCatalog` when needed.
- [ ] Configure state **before preparing SQL** and before starting transactions per the JDBC contract.
- [ ] Never use `setReadOnly(true)` in place of SQL privileges or DBMS read-only transaction policies.
- [ ] Verify `getCatalog()`, `getSchema()`, and run an actual test query; never trust readback alone.
- [ ] Never pass client-supplied tenant/schema values directly into SQL names or connection context.
- [ ] Understand clearly which properties the framework/pool manages and resets upon `Connection.close()`.
- [ ] Handle errors during state setup/restoration; never return an untrusted connection for another request.
- [ ] Test transactions, statement caches, mid-request failures, and pool reuse.
- [ ] For distinct physical databases, choose the matching URL/`DataSource` rather than assuming `setCatalog` switches servers/databases.

**Key takeaway:** `Connection.setReadOnly()` conveys read-access intent; `setCatalog()` and `setSchema()` change naming context according to driver and DBMS capabilities. Configure them **early in the connection lifecycle**, verify actual behavior, and ensure state restoration when connections are reused to preserve correctness, security, and operational reliability in JDBC applications.
