# Checking Support Capabilities Before Using Optional JDBC Features

## 1. The Problem: Same JDBC API, Different Support Capabilities

**JDBC (Java Database Connectivity)** provides standard interfaces for Java applications to connect to and work with relational databases. However, the presence of a method in `java.sql` or `javax.sql` **does not mean every JDBC driver and every database management system (DBMS) supports that method**.

For example, an application might want to:

- Use a **savepoint** to roll back only part of a transaction.
- Send **batch updates** to reduce round-trips with the database.
- Retrieve **generated keys** immediately after inserting a record.
- Create a **scrollable ResultSet**, or update through a cursor.
- Call a **stored procedure** or read multiple result sets from one call.
- Specify a concrete **transaction isolation level**.

These capabilities depend on the combination of the JDBC API, driver version, database, server version, and sometimes even session configuration. For instance, a driver supporting `ResultSet.TYPE_FORWARD_ONLY` may not support `ResultSet.TYPE_SCROLL_INSENSITIVE`; a DBMS with transactions may not permit every isolation level.

**Lesson objective:** Learn how to identify optional features, use metadata to query support capabilities, re-verify actual runtime behavior, build controlled fallback branches, and fail clearly when a required feature is unavailable.

## 2. Three Layers to Check

When using a JDBC feature, distinguish these three layers:

| Layer | Question | Example |
| --- | --- | --- |
| **JDBC API** | Does the Java version used by the application declare this method/constant? | `Connection.setSavepoint()` exists in the JDBC API. |
| **JDBC driver** | Does the specific driver implement this capability? | `DatabaseMetaData.supportsSavepoints()` reports savepoint support. |
| **DBMS + connection environment** | Can the server and current session configuration perform the requested operation? | Savepoints cannot be used validly when the connection is in auto-commit mode. |

~~~mermaid
flowchart TD
    A[Application wants to use a JDBC feature] --> B{Does the API have the method?}
    B -- No --> X[Choose another API or upgrade JDK]
    B -- Yes --> C[Read DatabaseMetaData from Connection]
    C --> D{Does driver report support?}
    D -- No / unknown --> E{Is the feature mandatory?}
    E -- Yes --> F[Fail fast with a clear message]
    E -- No --> G[Choose an appropriate fallback]
    D -- Yes --> H[Execute and verify actual behavior]
    H --> I{Works as expected?}
    I -- Yes --> J[Use the feature]
    I -- No --> K[Classify error and handle safely]
    K --> E
~~~

Two principles follow from this diagram:

1. **Metadata is a screening step**, not a guarantee that the feature works in every scenario. Actual behavior can still depend on statement type, permissions, transaction state, or DBMS limits.
2. **A fallback must preserve business correctness.** If business logic requires rolling back part of a transaction, you cannot silently replace it with rolling back the entire transaction or skipping rollback and treat them as equivalent.

## 3. Primary Tool: `DatabaseMetaData`

A `DatabaseMetaData` object describes capabilities of the driver and database that a `Connection` is connected to. Retrieve it via:

~~~java
try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData meta = connection.getMetaData();

    System.out.println("Database: " + meta.getDatabaseProductName());
    System.out.println("Database version: " + meta.getDatabaseProductVersion());
    System.out.println("Driver: " + meta.getDriverName());
    System.out.println("Driver version: " + meta.getDriverVersion());
    System.out.println("JDBC level: " + meta.getJDBCMajorVersion()
            + "." + meta.getJDBCMinorVersion());
}
~~~

In this example, `dataSource` is a preconfigured `javax.sql.DataSource` and `Connection` closes automatically upon exiting `try-with-resources`.

**Do not infer feature support solely from driver name or version.** `getJDBCMajorVersion()` / `getJDBCMinorVersion()` indicate the JDBC API level the driver declares, not that every optional feature is implemented. To query a specific capability, call the corresponding `supports...()` method.

### 3.1. Common Capability Checks

| Capability Group | `DatabaseMetaData` Method | Meaning When Returning `true` |
| --- | --- | --- |
| Transactions | `supportsTransactions()` | Driver/DBMS declares transaction support. |
| Isolation level | `supportsTransactionIsolationLevel(Connection.TRANSACTION_REPEATABLE_READ)` | Declares support for the specified isolation level. |
| Savepoints | `supportsSavepoints()` | Declares JDBC savepoint support. |
| Batch updates | `supportsBatchUpdates()` | Declares batch execution support. |
| Generated keys | `supportsGetGeneratedKeys()` | Declares support for retrieving generated keys via JDBC. |
| Scrollable cursor | `supportsResultSetType(ResultSet.TYPE_SCROLL_INSENSITIVE)` | Declares support for the requested ResultSet type. |
| Updatable cursor | `supportsResultSetConcurrency(type, ResultSet.CONCUR_UPDATABLE)` | Declares support for that **type + concurrency** pair. |
| Hold ResultSet across commit | `supportsResultSetHoldability(ResultSet.HOLD_CURSORS_OVER_COMMIT)` | Declares support for the requested holdability. |
| Stored procedures | `supportsStoredProcedures()` | Declares stored procedure call support. |
| Named callable parameters | `supportsNamedParameters()` | Declares support for `CallableStatement` methods using parameter names. |
| Multiple ResultSets | `supportsMultipleResultSets()` | Declares a single statement can return multiple ResultSets. |
| Multiple open ResultSets | `supportsMultipleOpenResults()` | Declares support for keeping multiple ResultSets open simultaneously from one statement. |
| Statement pooling | `supportsStatementPooling()` | Declares statement pooling support at the driver/DBMS level. |
| REF CURSOR | `supportsRefCursors()` | Declares JDBC REF CURSOR support (API available since JDBC 4.2). |

**Read the word "supports" carefully:** these methods provide driver-reported information about system capabilities, not a direct test on every SQL statement. If `supportsResultSetType(TYPE_SCROLL_INSENSITIVE)` returns `true`, the application should still verify the actual type with `ResultSet.getType()` after creating the statement.

**Distinction:** `supportsStatementPooling()` refers to **statement reuse** capability; it does not prove there is a **connection pool**. A connection pool like HikariCP manages `Connection`s and has its own metrics.

### 3.2. Checking Capabilities Must Use Matching Parameter Pairs

A common incomplete check:

~~~java
// Not enough to conclude a scrollable + updatable ResultSet can be created.
boolean scrollable = meta.supportsResultSetType(
        ResultSet.TYPE_SCROLL_INSENSITIVE);
~~~

If both scrolling and updating are required, check further:

~~~java
int type = ResultSet.TYPE_SCROLL_INSENSITIVE;
int concurrency = ResultSet.CONCUR_UPDATABLE;

boolean supported = meta.supportsResultSetType(type)
        && meta.supportsResultSetConcurrency(type, concurrency);
~~~

Similarly, having transaction support does not prove the database supports **every** isolation level. Call `supportsTransactionIsolationLevel(level)` with the exact level required by business logic.

## 4. Distinguishing `false`, Errors, and "Unknown"

In JDBC, many metadata methods return `false` to mean **not supported**. Some methods may also throw `SQLException` when metadata cannot be queried; some drivers throw `SQLFeatureNotSupportedException` when a specific method is unimplemented.

Never lump everything into `catch (SQLException) { return false; }`: doing so can disguise connection drops, permission errors, or server failures as "feature not supported."

| Outcome | Interpretation | Action |
| --- | --- | --- |
| `true` | Driver declares capability available. | Allow attempting the feature, then verify effective state/behavior. |
| `false` | Driver declares unsupported. | Use designed fallback or stop if mandatory. |
| `SQLFeatureNotSupportedException` | Driver does not support the called method or reports the operation unavailable. | Record as unverified/unavailable in context; do not attempt blindly. |
| Other `SQLException` | Problem occurred during lookup or execution, such as connection or permission failure. | Report error and follow retry/investigation policy; do not assume driver lacks the feature. |

A helpful three-state representation is:

~~~java
enum Support {
    YES, NO, UNKNOWN
}
~~~

**`UNKNOWN` is not `YES`.** If a feature is mandatory for business correctness, the application should stop with a clear message rather than silently proceeding without evidence of support.

## 5. Complete Example: Building a JDBC Capability Report

The following example uses Java 17 or later. It inspects a practical set of features against the application's actual `DataSource`, without leaking connections or modifying data. Some features may be absent in older JDBC versions; the example compiles on a modern JDK containing all methods used below.

~~~java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import javax.sql.DataSource;

public final class JdbcCapabilityInspector {
    private JdbcCapabilityInspector() {}

    public enum Support {
        YES, NO, UNKNOWN
    }

    @FunctionalInterface
    private interface SqlBooleanCheck {
        boolean check() throws SQLException;
    }

    private static Support inspect(SqlBooleanCheck check)
            throws SQLException {
        try {
            return check.check() ? Support.YES : Support.NO;
        } catch (SQLFeatureNotSupportedException ex) {
            return Support.UNKNOWN;
        }
    }

    public record Capabilities(
            String database,
            String databaseVersion,
            String driver,
            String driverVersion,
            Support transactions,
            Support readCommitted,
            Support savepoints,
            Support batch,
            Support generatedKeys,
            Support scrollInsensitive,
            Support scrollUpdatable,
            Support storedProcedures,
            Support multipleResultSets) {}

    public static Capabilities read(DataSource dataSource)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();

            int scrollType = ResultSet.TYPE_SCROLL_INSENSITIVE;
            int update = ResultSet.CONCUR_UPDATABLE;

            return new Capabilities(
                    meta.getDatabaseProductName(),
                    meta.getDatabaseProductVersion(),
                    meta.getDriverName(),
                    meta.getDriverVersion(),
                    inspect(meta::supportsTransactions),
                    inspect(() -> meta.supportsTransactionIsolationLevel(
                            Connection.TRANSACTION_READ_COMMITTED)),
                    inspect(meta::supportsSavepoints),
                    inspect(meta::supportsBatchUpdates),
                    inspect(meta::supportsGetGeneratedKeys),
                    inspect(() -> meta.supportsResultSetType(scrollType)),
                    inspect(() -> meta.supportsResultSetConcurrency(
                            scrollType, update)),
                    inspect(meta::supportsStoredProcedures),
                    inspect(meta::supportsMultipleResultSets));
        }
    }
}
~~~

Usage after `DataSource` is configured:

~~~java
JdbcCapabilityInspector.Capabilities capabilities =
        JdbcCapabilityInspector.read(dataSource);

System.out.println(capabilities);

// Mandatory feature must have clear evidence.
if (capabilities.savepoints() != JdbcCapabilityInspector.Support.YES) {
    throw new IllegalStateException(
            "This feature requires JDBC savepoint support");
}
~~~

This code intentionally:

- Keeps `DataSource` as input so it inspects the application's actual driver and DBMS rather than opening a connection to a different database.
- Does not swallow all `SQLException`s: errors other than `SQLFeatureNotSupportedException` propagate to callers to handle.
- Only returns **self-reported capabilities**. It does not run tests for savepoints, DML, or stored procedures while reading metadata.
- Records DBMS/driver versions alongside results: the report is meaningful only for the environment and version that connection actually used.

**Important limitation:** `Capabilities` is read from **one connection**. If the pool routes across multiple DBMS versions, has failover, uses a database proxy, or spans heterogeneous tenant configurations, do not treat this result as globally invariant.

## 6. Example: Checking Scrollable `ResultSet` and Verifying Actual Type

Suppose a UI needs to read a result set and occasionally wants `ResultSet.previous()`. There are two policies:

- **Mandatory requirement:** If scrolling is unsupported, stop and clearly report the missing capability.
- **Optional optimization:** If supported, use a scrollable cursor; otherwise use `TYPE_FORWARD_ONLY` and process sequentially, provided business logic remains correct.

Example creating a statement and inspecting the actual result:

~~~java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public static void readUsers(Connection connection) throws SQLException {
    DatabaseMetaData meta = connection.getMetaData();
    boolean wantsScroll = meta.supportsResultSetType(
            ResultSet.TYPE_SCROLL_INSENSITIVE);

    int requestedType = wantsScroll
            ? ResultSet.TYPE_SCROLL_INSENSITIVE
            : ResultSet.TYPE_FORWARD_ONLY;

    try (PreparedStatement ps = connection.prepareStatement(
            "SELECT id, name FROM app_user ORDER BY id",
            requestedType,
            ResultSet.CONCUR_READ_ONLY);
         ResultSet rs = ps.executeQuery()) {

        int actualType = rs.getType();
        System.out.println("Requested type = " + requestedType);
        System.out.println("Actual type = " + actualType);

        while (rs.next()) {
            long id = rs.getLong("id");
            String name = rs.getString("name");
            System.out.println(id + ": " + name);
        }

        // Only call previous() if logic truly needs it and the actual type permits it.
        // With TYPE_FORWARD_ONLY, previous() is not guaranteed.
    }
}
~~~

If the driver **downgrades the request** (such as turning a scrollable cursor into forward-only), do not rely on `requestedType` to call `previous()`. Read `rs.getType()`, `rs.getConcurrency()`, and—when diagnosing—`ps.getWarnings()` to learn the actual ResultSet type.

**Do not try `previous()` on a forward-only cursor** and catch exceptions as a normal operational strategy. If business logic only needs a single pass over all rows, choosing forward-only from the start is clearer and more appropriate.

### 6.1. Holdability Is a Separate Capability

`ResultSet.HOLD_CURSORS_OVER_COMMIT` requests keeping the cursor open across commits. `ResultSet.CLOSE_CURSORS_AT_COMMIT` allows the cursor to close on commit.

~~~java
boolean holdable = meta.supportsResultSetHoldability(
        ResultSet.HOLD_CURSORS_OVER_COMMIT);
~~~

If that behavior is needed, besides checking metadata, verify `connection.getHoldability()` or `rs.getHoldability()` in use. Limit transactions that hold cursors open for long periods and understand server-side resource costs.

## 7. Example: Checking Savepoint Support Before Partial Rollback

Savepoints allow rolling back to a checkpoint within a transaction, but only when both driver and server support them. Furthermore, creating a savepoint when `autoCommit=true` is inappropriate: each statement may commit individually and there is no ongoing transaction to partially roll back.

~~~java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.Savepoint;
import java.sql.SQLException;

public static void useSavepoint(
        Connection connection) throws SQLException {

    DatabaseMetaData meta = connection.getMetaData();

    if (!meta.supportsTransactions()) {
        throw new IllegalStateException("Database does not support transactions");
    }
    if (!meta.supportsSavepoints()) {
        throw new IllegalStateException("Driver does not support savepoints");
    }
    if (connection.getAutoCommit()) {
        throw new IllegalStateException(
                "Must start transaction (autoCommit=false) first");
    }

    Savepoint checkpoint = connection.setSavepoint("before_optional_step");
    try {
        performOptionalStep(connection);
    } catch (SQLException ex) {
        connection.rollback(checkpoint);
        // Business error may still need to propagate even after rolling back.
        throw ex;
    } finally {
        // Some drivers/DBMSs have restrictions on releasing savepoints.
        // Only release per appropriate policy and transaction state.
    }
}
~~~

`performOptionalStep(Connection)` represents a business operation invoked by the application; it is omitted from the snippet so learners focus on **the capability check gate**. The method above assumes **the caller owns the transaction** and decides whether to commit or roll back the whole transaction; do not call `commit()` inside the helper.

**What is a proper fallback?** If a savepoint only avoids extra cost when a secondary step fails, you can redesign it as an independent transaction or skip the secondary step when requirements permit. If a savepoint is required to guarantee data integrity, **report incompatibility**. Rolling back the entire transaction and proceeding as if only part rolled back is a different behavior.

Note: after certain SQL errors, a DBMS may put the entire transaction into an aborted state (for instance, requiring full rollback before continuing). Checking savepoint support is not enough to guarantee every error can recover to the same checkpoint.

## 8. Example: Batch Updates and Generated Keys

### 8.1. Batch Updates

Before calling `addBatch()` / `executeBatch()` in a batch-requiring flow, check:

~~~java
DatabaseMetaData meta = connection.getMetaData();
boolean supportsBatch = meta.supportsBatchUpdates();
~~~

If batching is an optional optimization, the fallback branch can call `executeUpdate()` sequentially on the same `PreparedStatement`. The two options are only business-equivalent if you have verified transaction boundaries, update ordering, error handling, and atomicity requirements.

~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE inventory SET quantity = ? WHERE item_id = ?")) {
    if (supportsBatch) {
        for (InventoryChange change : changes) {
            ps.setInt(1, change.quantity());
            ps.setLong(2, change.itemId());
            ps.addBatch();
        }
        int[] counts = ps.executeBatch();
        // Check array length and SUCCESS_NO_INFO /
        // EXECUTE_FAILED values per driver and application contract.
    } else {
        for (InventoryChange change : changes) {
            ps.setInt(1, change.quantity());
            ps.setLong(2, change.itemId());
            ps.executeUpdate();
        }
    }
}
~~~

`InventoryChange` and `changes` are sample application-provided types/data. The example illustrates feature branching structure; production use requires wrapping in a transaction and checking update outcomes according to business requirements.

**Never automatically rerun the whole batch on a `BatchUpdateException`**. Some items may already have succeeded; blindly rerunning can create duplicate operations. Inspect `getUpdateCounts()`, transaction state, and idempotency before retrying.

### 8.2. Generated Keys

For inserts needing a database-generated ID returned:

~~~java
if (!meta.supportsGetGeneratedKeys()) {
    throw new IllegalStateException(
            "Generated key retrieval required; driver does not support it");
}

try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO app_user(name) VALUES (?)",
        Statement.RETURN_GENERATED_KEYS)) {
    ps.setString(1, "Lan");
    ps.executeUpdate();

    try (ResultSet keys = ps.getGeneratedKeys()) {
        if (!keys.next()) {
            throw new SQLException(
                    "INSERT ran but no generated key was returned");
        }
        long newId = keys.getLong(1);
        System.out.println("newId=" + newId);
    }
}
~~~

Besides `supportsGetGeneratedKeys()`, verify that **the INSERT statement, table schema, and DBMS actually generate a key**. Some DBMSs have alternative key-return mechanisms such as `RETURNING`, `OUTPUT`, or product-specific SQL; if choosing those, verify them rather than assuming portability across all DBMSs.

## 9. Stored Procedures, Named Parameters, and Multiple ResultSets

The following checks address distinct requirements:

~~~java
boolean procedures = meta.supportsStoredProcedures();
boolean namedCallableParams = meta.supportsNamedParameters();
boolean multipleResults = meta.supportsMultipleResultSets();
boolean multipleOpen = meta.supportsMultipleOpenResults();
~~~

- `supportsStoredProcedures()` refers to calling stored procedures, without guaranteeing every parameter/return type works.
- `supportsNamedParameters()` refers to using **parameter names in `CallableStatement`**. It does not mean arbitrary SQL text supports `:name` syntax (standard JDBC uses `?` for positional placeholders).
- `supportsMultipleResultSets()` indicates one execution can return multiple `ResultSet`s under supported mechanisms.
- `supportsMultipleOpenResults()` is a stronger requirement: being able to **keep multiple ResultSets open concurrently**. Do not conflate the two capabilities.

For example, if you only need to read results from a `CallableStatement` one by one, the application still must combine `getResultSet()`, `getUpdateCount()`, and `getMoreResults()` according to return state, since a procedure may interleave result sets and update counts. If you need `getMoreResults(Statement.KEEP_CURRENT_RESULT)` to keep earlier results open, check `supportsMultipleOpenResults()` first.

For REF CURSOR, check `supportsRefCursors()` on a supporting driver/JDK, then register parameters and read results per the target DBMS documentation.

## 10. Features Without a Corresponding `supports...()` Switch

Not every method on `Connection`, `Statement`, or `ResultSet` has a dedicated `DatabaseMetaData.supports...()` method. For example:

| Capability | Appropriate Way to Verify |
| --- | --- |
| `Connection.setNetworkTimeout(...)` | Read driver docs and test on a probe connection; may throw `SQLFeatureNotSupportedException`. |
| `Connection.createArrayOf(...)` | Check specific SQL types and driver docs; verify in a test environment, since array types are DBMS-dependent. |
| `Connection.createSQLXML()` | Check driver/server SQLXML support; test with sample data. |
| `ResultSet.getObject(index, SomeClass.class)` | Check the driver's Java–SQL type mapping for the target column. |
| `PreparedStatement.setQueryTimeout(...)` | Verify how the driver/server enforces timeouts on real queries. |
| `Connection.beginRequest()` / `endRequest()`, sharding APIs | Check JDK/JDBC 4.3, driver, and provider docs; do not assume active across all DBMSs. |

`DatabaseMetaData.getTypeInfo()` helps find SQL data types reported by the driver; `ResultSetMetaData` describes columns of a specific result; `ParameterMetaData` can describe `PreparedStatement` placeholders. These are **supplementary sources of information**, yet real mappings still must be tested with actual types, driver, and SQL.

Especially with `ParameterMetaData`, some drivers cannot determine parameter types before the SQL is fully prepared server-side. Do not force absolute dependence on that metadata when your data/SQL types are already known and suitable `setXxx` calls exist.

### 10.1. Testing a Feature Lacking Metadata with a Safe Probe

When no dedicated `supports...()` method exists:

1. Verify driver version, DBMS, and feature documentation.
2. Run a test **on a dedicated connection** in a test environment or controlled startup.
3. Use proper privileges and test data; avoid DDL/DML when only testing read or configuration features.
4. Catch `SQLFeatureNotSupportedException` specifically without masking other `SQLException`s.
5. Use the outcome to choose runtime execution paths; do not run expensive probes per row/record.

For example, when `setNetworkTimeout` is unsupported, choose an alternative timeout mechanism at the application, driver, or network layer. A `Statement` timeout does not necessarily substitute for a network connection timeout; consider the failure mode you want to bound.

## 11. Even After Checking Metadata, Verify Actual Results

### 11.1. ResultSets and Statements Can Be Downgraded

You may request `TYPE_SCROLL_INSENSITIVE` and `CONCUR_UPDATABLE`, yet the driver/DBMS may only provide a lower mode. Check:

~~~java
try (Statement st = connection.createStatement(
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_UPDATABLE);
     ResultSet rs = st.executeQuery(
             "SELECT id, name FROM app_user")) {
    System.out.println("type: " + rs.getType());
    System.out.println("concurrency: " + rs.getConcurrency());
}
~~~

A business-valid test must verify the **operations you intend to use**: cursor movement, whether row updates actually succeed, how commit affects them, and whether timeouts take effect. Do not merely print two numbers and assume every operation works.

### 11.2. Isolation and Transactions Depend on Context

~~~java
DatabaseMetaData meta = connection.getMetaData();
int expected = Connection.TRANSACTION_REPEATABLE_READ;

if (!meta.supportsTransactions()
        || !meta.supportsTransactionIsolationLevel(expected)) {
    throw new IllegalStateException(
            "Required transaction/isolation level is not supported");
}

connection.setTransactionIsolation(expected);

int actual = connection.getTransactionIsolation();
if (actual != expected) {
    throw new IllegalStateException(
            "Actual isolation level does not match requested");
}
~~~

Setting the isolation level should happen at **the connection/transaction owner**, before the transaction starts per DBMS rules; do not arbitrarily switch isolation levels mid-transaction. If using a pool or transaction framework, also follow how the framework manages and restores connection state. `getTransactionIsolation()` helps detect the reported level, yet concurrency scenarios still need testing if business logic relies on DBMS-specific isolation semantics.

### 11.3. Capabilities Can Depend on SQL Statements and Permissions

A driver may support generated keys, stored procedures, and batching in general, yet a specific command still fails because:

- The table lacks an auto-generated key column or the INSERT syntax returns no key.
- The account lacks privileges to execute the stored procedure or access the table.
- The DBMS forbids an operation inside the current transaction mode.
- The schema or data types are incompatible with the chosen mapping.
- The driver requires specific fetch, holdability, server-side cursor, or auto-commit settings.

Distinguish an **unsupported feature** from an **SQL syntax error**, **permission error**, and **connection failure**. Each requires different handling.

## 12. Designing Safe Fallbacks and Error Handling

An optional feature needs **an explicit policy before running**. You can classify requirements as:

| Requirement Type | Example | Policy |
| --- | --- | --- |
| Mandatory for correctness | Savepoint needed to preserve a specific rollback boundary | `supportsSavepoints() != true` ⇒ fail fast; implement elsewhere or change design. |
| Performance optimization | Batch update instead of row-by-row updates | When unsupported, use sequential updates if transaction semantics and business outcome remain intact. |
| API convenience | Scrollable ResultSet to revisit rows | If business logic permits, switch to forward-only and bounded application buffering. |
| DBMS-dependent | Retrieving generated keys, REF CURSOR, named callable parameters | Verify with concrete DBMS; if needed, use tested alternative SQL or API. |
| No safe equivalent | Mandatory transaction or authentication feature | Report incompatibility; never silently skip the operation. |

### 12.1. Handling `SQLFeatureNotSupportedException`

`SQLFeatureNotSupportedException` is a subtype of `SQLException` used to signal an unsupported JDBC feature. Catch it specifically to explain the error:

~~~java
try {
    connection.setNetworkTimeout(executor, 5_000);
} catch (SQLFeatureNotSupportedException ex) {
    // Do not assume timeout was applied.
    // Execute defined fallback or fail fast.
    throw new IllegalStateException(
            "Driver does not support JDBC network timeout", ex);
}
~~~

Here `executor` must be an application-managed `java.util.concurrent.Executor`. This example only illustrates the handling branch; never create a thread pool per request just to set a timeout.

Some drivers throw a generic `SQLException` with a vendor SQLState/exception instead of `SQLFeatureNotSupportedException`. Consult driver docs and log `SQLState`/vendor error codes when investigating. **Never rely solely on error message text to trigger fallbacks**, as messages can vary by version or locale.

### 12.2. When Not to Fall Back Automatically?

Never fall back after an **uncertain side effect** has occurred. For instance: a batch fails midway, the driver reports connection loss right after an insert, or the transaction enters an error state. In such cases, re-executing the SQL statement can create duplicates.

To maintain correctness, require one of: guaranteed transaction rollback, idempotent requests, unique business keys, post-error state verification, or an explicitly designed higher-level retry workflow.

## 13. When to Check and Result Caching Strategy

Do not invoke batches of metadata methods on every query or every row. Capability checks can require server round-trips; repeating them increases latency and load.

A common strategy:

1. **At application startup:** Create/receive `DataSource`, acquire one connection, read required capabilities, and verify **mandatory** features. If missing, fail with a clear configuration error.
2. **At the start of transactions needing special behavior:** Verify effective state such as `autoCommit`, isolation, or ResultSet type as appropriate.
3. **At runtime:** Monitor unexpected errors; do not treat a metadata snapshot as immutable across failovers or upgrades.
4. **After changing driver, DBMS, pool config, or routing:** Re-run checks and integration tests.

Results may be cached **per concrete target configuration**, including DBMS, server version, driver version, and route characteristics. If one `DataSource` can reach multiple servers/tenants with differing capabilities, inspect each target group or apply their safe capability intersection.

Do not log passwords, tokens, or full connection URLs if URLs contain secrets. Log: DBMS name, driver version, logical datasource name, feature name, and support status.

## 14. Practical Workflow: Evaluating Capabilities Before Adding a New Feature

Suppose a Java service wants to optimize updates using batching, use savepoints to skip non-critical secondary steps, and retrieve generated keys from INSERTs.

**Step 1 — Define the nature of each requirement.** Batching is an optimization; savepoints serve partial rollback behavior; generated keys may be mandatory input for the next step. Specify upfront which cases allow fallback.

**Step 2 — Read metadata from the same `DataSource` used in production.** Inspect `supportsBatchUpdates()`, `supportsSavepoints()`, `supportsGetGeneratedKeys()`, and `supportsTransactions()`. Record driver/DBMS/version.

**Step 3 — Run on an equivalent test environment.** Using a test table, verify `executeBatch()`, `setSavepoint()/rollback(savepoint)`, and `getGeneratedKeys()`. Test both success and intentional errors, then inspect table contents after rollback.

**Step 4 — Check real runtime conditions.** Verify `autoCommit=false` in the transaction, generated keys matching schema, `BatchUpdateException` handling, and that statements are not silently downgraded.

**Step 5 — Finalize execution paths.** When batching is unavailable, the application can update row by row inside an appropriate transaction. When savepoints are unavailable and business logic requires partial rollback, report incompatibility. When generated keys are unavailable, use an alternative only if a reliable key-retrieval strategy exists for that DBMS.

**Step 6 — Observe and maintain.** Record the capability report in redacted startup/health diagnostic logs and re-run tests after upgrading the driver, Java, or database.

Example report table:

| Feature | Metadata | Test on Target DBMS | Decision |
| --- | --- | --- | --- |
| Batch update | YES | PASS, results and transaction correct | Enable batching. |
| Savepoint | NO | Not run because metadata already reported unsupported | Halt feature requiring partial rollback. |
| Generated keys | YES | PASS with identity/auto-generated key table | Use `getGeneratedKeys()`. |
| Scrollable ResultSet | UNKNOWN | Not required by business logic | Use forward-only. |

The **YES/NO/UNKNOWN/PASS** outcomes in the table are illustrative only; actual environments must be measured directly.

## 15. Common Design Mistakes

- **Assuming JDBC 4.x includes every feature.** API level does not substitute for `supports...()` and real testing.
- **Using `supportsResultSetType()` to infer `CONCUR_UPDATABLE`.** Concurrency depends on the type + concurrency pair as well as the SELECT query itself.
- **Checking support while ignoring transaction state.** Savepoints, isolation, and holdability also depend on `autoCommit`, transactions, and DB configuration.
- **Treating every `SQLException` as "unsupported."** Network drops, pool exhaustion, and missing privileges are errors to investigate, not reasons to take a fallback path.
- **Probing failures with DML directly in production.** Capability probes can create data, hold locks, or consume connections; prefer read-only checks and test in dedicated environments.
- **Catching an error and rerunning DML blindly.** After a failed batch/insert, some operations may already have applied; retries require transactions and idempotency.
- **Caching capabilities forever even when the pool switches servers.** After failover or upgrades, capabilities can change; maintain refresh and testing strategies.
- **Failing to read back actual runtime state.** Metadata is a declaration; ResultSet type, isolation, and outcome behavior should be verified where used.

## 16. Checklist Before Using an Optional JDBC Feature

- [ ] Document the feature name, DBMS, and business goal: **mandatory** or merely an **optimization**.
- [ ] Verify the API exists on the running JDK; know the JDBC version requirements.
- [ ] Read `DatabaseMetaData` on a connection from the right `DataSource` and record driver/DBMS/version.
- [ ] Call the right `supports...()` method, including type/concurrency pairs or isolation levels when needed.
- [ ] Distinguish `YES`, `NO`, `UNKNOWN`, and `SQLException` caused by system errors.
- [ ] Check transaction state, privileges, data types, and related configurations.
- [ ] Verify actual behavior with representative SQL statements or test data.
- [ ] Read back effective state such as `ResultSet.getType()`, `getConcurrency()`, and `Connection.getTransactionIsolation()` where applicable.
- [ ] Define a fallback that **preserves business correctness**; fail fast if no safe option exists.
- [ ] Handle transactions/rollback, side effects, and retries appropriately on errors.
- [ ] Re-run tests after upgrading the driver, JDK, DBMS, or changing connection routes.

**Takeaway:** In JDBC architecture, a feature existing in a Java interface is only **an API call capability**. Before using an optional feature, consult `DatabaseMetaData`, evaluate connection/DBMS conditions, test actual behavior, and decide explicitly when fallbacks are allowed. Doing so keeps the same JDBC application running predictably across different DBMSs and Java environments.
