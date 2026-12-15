# Checking Supported Capabilities with `DatabaseMetaData` in JDBC

## 1. Problem: JDBC Is Standard, Yet Every Driver and DBMS Has Different Capabilities

**JDBC** (`java.sql`) provides a relational database access API enabling Java applications to work with diverse DBMSs via JDBC drivers. However, an API existing in the specification **does not mean every driver and database version supports the exact same features**.

For example, an application may want to:

- Use `PreparedStatement.addBatch()/executeBatch()` to update multiple rows.
- Open a transaction, roll back to a `Savepoint`, or choose a specific isolation level.
- Request `RETURN_GENERATED_KEYS` when inserting records.
- Create a scrollable, updatable `ResultSet`, or keep cursors open after `commit()`.
- Call stored procedures, read multiple result sets, or use named parameters.
- Discover schemas, tables, columns, primary/foreign keys, and SQL types.

If you code for one database and assume another DBMS behaves identically, the application may hit `SQLFeatureNotSupportedException`, `SQLException`, altered cursor behavior, auto-committing DDL, missing generated keys, or subtler bugs.

**`DatabaseMetaData` is the official API for querying the capabilities of the connected *driver + database* pair.** Do not look solely at the DBMS product name. Oracle's Java SE 21 Javadoc states explicitly that metadata describes the **DBMS combined with its driver**; a driver may implement features itself atop what the DBMS natively offers. Thus, the same DBMS name with different drivers/versions can report differently; database settings, user privileges, and connection state also affect actual execution.

This lesson belongs to the parent topic **"JDBC"**, covering **"Checking Supported Capabilities with DatabaseMetaData"**.

**Special Note requirement:** only use knowledge **still applicable in current Java/JDBC**, without instructing reliance on outdated or legacy techniques/APIs. `DatabaseMetaData`, `Connection.getMetaData()`, `supportsBatchUpdates()`, `supportsTransactions()`, `supportsResultSetType()`, `supportsSavepoints()`, and related APIs are all actively supported Java SE APIs. The sample code uses **JDK 21**, `try-with-resources`, `DriverManager`, `Properties`, and `java.sql`; it does not depend on specific vendor tricks or legacy JDBC workarounds to fake a database.

### Learning Objectives

After this lesson, you should be able to:

1. Understand that metadata is a **capability report** for the driver/DBMS, not a guarantee an operation will always succeed.
2. Obtain `DatabaseMetaData` from an **open `Connection`** and close the connection per proper ownership.
3. Distinguish `true`, `false`, and **unknown due to a metadata query error**.
4. Know the methods checking transactions, savepoints, isolation, batching, generated keys, and cursor capabilities.
5. Know how `supportsResultSetType` differs from `supportsResultSetConcurrency` and `supportsResultSetHoldability`.
6. Distinguish a **capability check** from **feature probing with real work** and user permissions.
7. Choose safe fallbacks when a feature is reported unsupported; never silently downgrade when business semantics change.
8. Discover schemas, tables, columns, and keys via metadata `ResultSet`s, understanding search patterns and resource management.
9. Compile/run a Java 21 program **without a database** to verify metadata-based branching logic itself.
10. Know how to run **live JDBC mode** when the application has a driver JAR, URL, and credentials; never fabricate outputs for an unconnected DBMS.

## 2. Obtaining `DatabaseMetaData` from `Connection`

Standard starting point:

~~~java
try (Connection connection = DriverManager.getConnection(jdbcUrl, properties)) {
    DatabaseMetaData meta = connection.getMetaData();
    boolean supportsBatch = meta.supportsBatchUpdates();
    boolean transactions = meta.supportsTransactions();
    // Choose appropriate processing branch per business requirements.
}
~~~

This is an **illustrative code snippet**, requiring imports for `java.sql.Connection`, `DatabaseMetaData`, `DriverManager`, `Properties`, and declarations for `jdbcUrl`/`properties`. It needs a real JDBC driver and database, so it has **no fixed stdout**. The complete program in Section 11 adds a mock mode runnable using only the JDK.

Practical steps:

1. Provide the proper JDBC driver on the runtime/classpath per vendor instructions.
2. Open `Connection` via `DataSource` or `DriverManager`. In production, normally use a `DataSource`/pool and appropriate secret management.
3. Call `connection.getMetaData()` while the connection **remains open**.
4. Read product/driver/version details and the `supports...` flags needed by your logic.
5. If a metadata call throws `SQLException`, record the error; **do not convert the error to `false` as if the driver reported unsupported**.
6. Apply a proper fallback or fail fast if the feature is mandatory.
7. Even when metadata returns `true`, still handle SQL execution errors and verify runtime behavior.
8. Close application-owned resources with `try-with-resources`, especially `Connection`, `Statement`, and `ResultSet`.

`DatabaseMetaData` **is not a schema migration or permissions manager**. It is an interface describing capabilities, structure, and limits reported by the driver; it **does not open transactions**, save data, or guarantee the current user has permission to run any specific SQL.

### 2.1. Why Not Look Up Metadata by Database Name on the Internet?

Two environments using the same product may run **different versions**, different drivers, different database configurations, and different accounts. A feature comparison chart on the Internet should only be reference material; **metadata from the active connection** is a much more direct signal for JDBC branching decisions.

For instance, "PostgreSQL supports savepoints" is product-level knowledge, whereas the application must still consider the active driver and transaction semantics. Avoid hardcoding `if (productName.contains(...))` as a general solution when `supportsSavepoints()` already provides a standard query.

### 2.2. When to Read Metadata?

Usually read when initializing an integration module, building a capability matrix, or before enabling an optional feature. With pools targeting multiple databases/tenants, you may need snapshots **per target/driver/config**. Never apply a snapshot from database A to database B.

You do not need to re-query every `supportsX` for every row in a batch: some metadata queries can cost round-trips or driver work. Cache with an appropriate TTL/scope and invalidate whenever driver, server, connection properties, tenant, or deployment changes.

## 3. What Does `DatabaseMetaData` Describe?

The API has three useful groups:

| Group | Examples | Meaning |
| --- | --- | --- |
| Connection/driver/DBMS info | `getDatabaseProductName()`, `getDatabaseProductVersion()`, `getDriverName()`, `getDriverVersion()`, `getJDBCMajorVersion()` | Precisely identify the driver + DBMS *pair*; record in capability logs |
| Feature support answers | `supportsTransactions()`, `supportsBatchUpdates()`, `supportsSavepoints()`, `supportsResultSetType(int)`, `supportsGetGeneratedKeys()` | `boolean` for a JDBC-defined capability |
| Structural/descriptive discovery | `getSchemas()`, `getTables(...)`, `getColumns(...)`, `getPrimaryKeys(...)`, `getImportedKeys(...)`, `getTypeInfo()` | Returns `ResultSet` with rows describing DB objects |

Many methods start with **`supports`**, yet **not all metadata methods return booleans**. Some return `int` limits, `String`s, or metadata `ResultSet`s. Pick the right method for the question rather than inferring everything from a single broad flag.

### 3.1. Driver and Database Versions

~~~java
DatabaseMetaData m = connection.getMetaData();
String product = m.getDatabaseProductName();
String productVersion = m.getDatabaseProductVersion();
String driverName = m.getDriverName();
String driverVersion = m.getDriverVersion();
int jdbcMajor = m.getJDBCMajorVersion();
int jdbcMinor = m.getJDBCMinorVersion();
~~~

This is an illustrative snippet with an existing connection. **`getJDBCMajorVersion` describes the JDBC spec version the driver claims to support**, not the running JDK version; `getDatabaseProductVersion` describes the DBMS, not the driver. Never confuse Java 21 with JDBC 21: version numbering and release cycles differ.

When debugging capability differences between staging/production, log product/driver/version **carefully**, avoiding logging passwords, full JDBC URLs containing secrets, or sensitive details.

### 3.2. Metadata Is Not a Permission Check

`supportsStoredProcedures()==true` does not prove the current user has `EXECUTE` permission on a given procedure. Likewise, `supportsTransactions()==true` does not prove an application transaction will succeed after arbitrary errors, and `supportsGetGeneratedKeys()==true` does not guarantee every statement kind or table will return keys.

An API capability check **is a prerequisite signal**, not a guarantee of data, permissions, isolation, or server availability.

## 4. Distinguishing Three Outcomes: YES, NO, UNKNOWN

A method like:

~~~java
boolean allowed = metadata.supportsBatchUpdates();
~~~

has two return values if it succeeds, yet can also throw `SQLException`. Consequently, integration logic often needs three states:

| Outcome | Meaning for Application | Safe Branch |
| --- | --- | --- |
| **YES** | Driver/DBMS reports support for the queried feature | Can **attempt to use** the feature and handle runtime errors |
| **NO** | Driver/DBMS reports not supporting this feature | Use fallback or fail fast if mandatory |
| **UNKNOWN** | Metadata could not be read due to error/implementation | Log cause, conservative fallback or fail fast; never assume YES |

In particular, **UNKNOWN is not NO**: the database may support it while the connection transiently failed, the driver threw `SQLFeatureNotSupportedException`, the metadata query hit a transport error, or the user lacked prerequisites to query. If a capability is **mandatory for correctness**, a fallback may not be acceptable; fail fast explicitly instead of silently disabling transactions/constraints.

Conceptual pattern:

~~~java
enum Support { YES, NO, UNKNOWN }

// SqlCheck is a functional interface accepting a boolean-returning operation
// that may throw SQLException. In the full runnable program, the interface is declared.
static Support probe(SqlCheck check) {
    try {
        return check.check() ? Support.YES : Support.NO;
    } catch (SQLException e) {
        // Production code should safely log SQLState and diagnostic context.
        return Support.UNKNOWN;
    }
}
~~~

This is an **illustrative snippet extracted from the sample program**, not standalone because `SqlCheck` is not declared here; see the full class in Section 11. Do not catch all `Exception`s and default to true/false: application programming bugs are not database capability results.

### 4.1. `SQLFeatureNotSupportedException`

This is an `SQLException` subclass indicating the JDBC driver does not support a particular API feature/operation. However, it **differs from a boolean false** return from metadata. In a multi-database adapter, both need explicit policies.

If a capability returns YES yet at runtime the driver throws `SQLFeatureNotSupportedException`, handle it as a **mismatch between reported and operational support**, log context, and take a suitable fallback; do not treat YES as an absolute guarantee.

### 4.2. `false` Differs from "Missing Permissions"

Metadata normally describes **DBMS+driver capabilities**, whereas permission errors concern a specific user/role/object. A database supporting transactional DML where the user lacks update privileges on a table does not mean "the DBMS does not support transactions".

### 4.3. Do Not Probe Destructively

Never test feature support by executing `DROP TABLE`, `ALTER TABLE`, or inserting/committing real rows into production tables just to see what the driver supports. If integration testing behavior is needed, use a **separate sandbox database and test transactions/data** with cleanup and proper permissions, avoiding irreversible side effects.

## 5. Transaction and Isolation Capabilities

Common questions:

| Question | `DatabaseMetaData` | Notes |
| --- | --- | --- |
| Does DBMS+driver support transactions? | `supportsTransactions()` | Does not automatically toggle auto-commit |
| Are JDBC savepoints supported? | `supportsSavepoints()` | Requires proper transaction policy |
| Is isolation level `READ_COMMITTED` supported? | `supportsTransactionIsolationLevel(Connection.TRANSACTION_READ_COMMITTED)` | Must check the exact expected level |
| Is `REPEATABLE_READ` supported? | `supportsTransactionIsolationLevel(Connection.TRANSACTION_REPEATABLE_READ)` | SQL semantics still depend on database |
| Default isolation? | `getDefaultTransactionIsolation()` | Not necessarily the current isolation of every connection |
| Can DDL and DML appear in the same transaction? | `supportsDataDefinitionAndDataManipulationTransactions()` | Important for schema migrations |
| Does DDL cause transaction commit? | `dataDefinitionCausesTransactionCommit()` | Do not assume DDL can be rolled back |
| Is DDL ignored inside transactions? | `dataDefinitionIgnoredInTransactions()` | Helps understand DB limitations |

### 5.1. Check Support Before Designing Logic

~~~java
DatabaseMetaData meta = connection.getMetaData();
if (!meta.supportsTransactions()) {
    throw new SQLException("This workflow requires transactions");
}
if (!meta.supportsTransactionIsolationLevel(
        Connection.TRANSACTION_READ_COMMITTED)) {
    throw new SQLException("READ_COMMITTED is required");
}
~~~

This is an illustrative snippet, not executing a transaction yet. **Do not fall back to auto-commit** if the business flow requires **atomicity**: a fallback that breaks atomic guarantees is worse than failing fast.

### 5.2. Supporting Transactions Does Not Mean a Transaction Is Open

In JDBC, a `Connection` typically starts in auto-commit mode per contract. To control transactions, call `setAutoCommit(false)` when appropriate, execute SQL, `commit` or `rollback`, and return the connection in the right state per pool lifecycle.

`supportsTransactions()==true` neither sets `autoCommit=false` nor rolls back automatically on exception. Do not conflate capability checking with transaction execution.

### 5.3. `getDefaultTransactionIsolation` Differs from `Connection.getTransactionIsolation`

- `meta.getDefaultTransactionIsolation()`: the **database's default** isolation level per JDBC metadata.
- `connection.getTransactionIsolation()`: the isolation level **on the current connection**.
- `supportsTransactionIsolationLevel(level)`: whether a **specific** level is supported.

Never confuse a default value with every level being supported. If a workflow demands `TRANSACTION_SERIALIZABLE` and metadata only reports `READ_COMMITTED`, do not silently downgrade isolation and claim equivalent guarantees.

### 5.4. Savepoints Do Not Replace Transactions

`supportsSavepoints()==true` allows designing `setSavepoint()`/`rollback(savepoint)` when transaction state permits. However, a `Savepoint` is not a full independent transaction: rolling back to a savepoint stays inside the outer transaction without committing business side effects.

When the capability is NO/UNKNOWN and a workflow relies on rollback-to-savepoint, options are: design separate transactions, reject the workflow, or change the business approach. Do not simulate savepoints by "guessing prior state" without recovery guarantees.

## 6. Batch Updates and Generated Keys

### 6.1. `supportsBatchUpdates()`

~~~java
if (meta.supportsBatchUpdates()) {
    // Can choose PreparedStatement.addBatch()/executeBatch().
} else {
    // Handle statements individually via a fallback branch.
}
~~~

Illustrative snippet; `meta` is an active `DatabaseMetaData`. `supportsBatchUpdates()` indicates the driver/DBMS reports JDBC batch update support; it **does not tell you** that any SQL statement can be batched infinitely, every parameter set is valid, or a batch is inherently atomic.

**Do not equate batching with a transaction:** inside a transaction, batch execution can still partially succeed or throw `BatchUpdateException` providing update counts. Decide rollback/commit and retry/idempotency per business rules; never assume "batch=true" guarantees all-or-nothing.

### 6.2. `executeBatch` Does Not Guarantee Optimal Bulk SQL

A driver may implement batching client-side or server-side with differing performance; metadata only reports support, not that batching is always faster. Measure execution time, network round-trips, memory, and transaction contention on the real DB. Never submit unbounded batches, which risk excessive RAM, network payloads, and timeouts.

### 6.3. `supportsGetGeneratedKeys()`

`supportsGetGeneratedKeys()` reports whether the driver/DBMS supports retrieving auto-generated keys after running a statement, at least for SQL `INSERT` when true per Javadoc.

~~~java
if (meta.supportsGetGeneratedKeys()) {
    try (PreparedStatement insert = connection.prepareStatement(
            "INSERT INTO items (name) VALUES (?)",
            Statement.RETURN_GENERATED_KEYS)) {
        insert.setString(1, "sample");
        insert.executeUpdate();
        try (ResultSet keys = insert.getGeneratedKeys()) {
            if (keys.next()) {
                long id = keys.getLong(1);
                // Use ID per schema/driver contract.
            }
        }
    }
}
~~~

This **snippet requires a database and `items` table**, only illustrating the API. Creating/writing real tables has side effects: run only in permitted environments. `getGeneratedKeys` can return an empty `ResultSet` or behave differently depending on table/config; metadata=true does not replace actual verification.

**Fallbacks must preserve business correctness:** never fetch the ID via `SELECT MAX(id)` after INSERT under concurrent connections, as that races with other transactions. If JDBC generated keys are unsupported, consider DBMS-specific `RETURNING`, sequences, UUIDs, or suitable schema design, testing transactions and permissions separately.

### 6.4. Batching and Generated Keys Are Separate Features

`supportsBatchUpdates()==true` and `supportsGetGeneratedKeys()==true` **do not automatically guarantee** the driver returns generated keys for every element in a batch in the exact order/columns the application expects. Combining them requires testing on the specific driver/schema and having a fallback; metadata provides two separate flags, not proof for every combined usage.

## 7. `ResultSet` Capabilities: Must Check the *Exact Combination*

A `ResultSet` has independent dimensions:

1. **Type**: forward-only, scroll-insensitive, or scroll-sensitive.
2. **Concurrency**: read-only or updatable.
3. **Holdability**: whether the cursor survives commit or closes per policy.

| Check | Meaning |
| --- | --- |
| `supportsResultSetType(ResultSet.TYPE_SCROLL_INSENSITIVE)` | Supports scroll-insensitive result sets |
| `supportsResultSetType(ResultSet.TYPE_SCROLL_SENSITIVE)` | Supports scroll-sensitive result sets |
| `supportsResultSetConcurrency(type, ResultSet.CONCUR_UPDATABLE)` | Supports the **combination of type + updatable concurrency** |
| `supportsResultSetHoldability(ResultSet.HOLD_CURSORS_OVER_COMMIT)` | Supports keeping cursor open across commit |
| `getResultSetHoldability()` | Default holdability of database/driver per metadata |
| `ownUpdatesAreVisible(type)` | Whether updates made by the result set itself are visible |
| `othersUpdatesAreVisible(type)` | Whether updates from other transactions are visible |

### 7.1. A Type Boolean Alone Does Not Justify Requesting Updatable

~~~java
boolean scrollable = meta.supportsResultSetType(
        ResultSet.TYPE_SCROLL_INSENSITIVE);
boolean updatable = meta.supportsResultSetConcurrency(
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_UPDATABLE);
~~~

These snippets require an open `meta`. If `scrollable=true` yet `updatable=false`, do not request scroll-insensitive **updatable** assuming it is supported. Choose forward-only + read-only or another type/concurrency pair actually reported as supported.

### 7.2. Type and Concurrency Are Requests, Not Runtime Guarantees

Example creating a statement with requested modes:

~~~java
try (Statement statement = connection.createStatement(
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_READ_ONLY)) {
    int actualType = statement.getResultSetType();
    int actualConcurrency = statement.getResultSetConcurrency();
    // Inspect actualType/actualConcurrency and SQLWarnings when needed.
}
~~~

This snippet requires a JDBC connection. A driver may downgrade an unsupported request or throw an error per contract/implementation; the application must check **actual** values instead of relying solely on passed arguments. If an algorithm depends on `absolute(n)`, verify the result set is truly scrollable.

### 7.3. Holdability Is Another Axis

`supportsResultSetHoldability(ResultSet.HOLD_CURSORS_OVER_COMMIT)` answers whether cursors can survive commit. However, not every result set "automatically survives commit" merely because the driver reports support; you must request the appropriate holdability on the statement/connection and verify actual lifecycle behavior.

If code needs to read a cursor after transaction commit while metadata reports lack of support, read/buffer required data **before commit** or redesign the transaction; do not keep using the old cursor expecting the driver to allow it.

### 7.4. Visibility of Updates

Methods such as `ownUpdatesAreVisible(type)`, `othersUpdatesAreVisible(type)`, or `updatesAreDetected(type)` describe visibility/detection of changes per `ResultSet` type. Do not infer database isolation semantics solely from a cursor flag. Verify exact transaction isolation levels and business consistency requirements separately.

## 8. Stored Procedures, Multiple Results, and Advanced Features

| Capability | Method |
| --- | --- |
| Can stored procedures be used? | `supportsStoredProcedures()` |
| Can one `Statement.execute` return multiple result sets? | `supportsMultipleResultSets()` |
| Can one `CallableStatement` have multiple open result sets concurrently? | `supportsMultipleOpenResults()` |
| Does `CallableStatement` support named parameters? | `supportsNamedParameters()` |
| Are REF CURSORs supported? | `supportsRefCursors()` |
| Are outer joins supported? | `supportsOuterJoins()`, `supportsFullOuterJoins()` |
| Are `ORDER BY`, subqueries, correlated subqueries supported? | Corresponding `supports...` methods |

**Do not confuse** `supportsMultipleResultSets` with `supportsMultipleOpenResults`. One checks whether multiple result sets can be returned by a single `execute`, while the other checks whether **multiple result sets can stay open simultaneously from one `CallableStatement`**. Those are two distinct contracts.

With `supportsNamedParameters()`, stored procedure parameter names must match the actual schema/procedure and the account must have execute privileges. Reported driver support does not allow calling nonexistent parameter names.

`supportsRefCursors` and other modern APIs belong to JDBC; enable them only when the specific driver/DBMS supports them. Do not build a "portable" adapter by hardcoding that every database shares the same cursor or stored-procedure grammar.

### 8.1. SQL Grammar Also Needs Feature-Level Checks

`supportsFullOuterJoins()` does not mean every `JOIN` variation is supported. `supportsConvert(fromType, toType)` answers whether the JDBC scalar function `CONVERT` is supported for a pair of SQL types defined by `java.sql.Types`, **not** a general question about all `CAST`s or vendor-specific conversions.

A portable SQL generator must combine metadata, SQL dialect mapping, feature tests, and fallbacks, rather than merely swapping database names in the URL.

## 9. Schema Discovery via Metadata `ResultSet`

`DatabaseMetaData` does not only have `supports...` methods. It also exposes database structural information:

- `getCatalogs()`, `getSchemas()`: exposed catalogs and schemas.
- `getTableTypes()` and `getTables(catalog, schemaPattern, tableNamePattern, types)`: object types and matching tables/views.
- `getColumns(catalog, schemaPattern, tableNamePattern, columnNamePattern)`: columns, SQL types, and nullability metadata.
- `getPrimaryKeys(catalog, schema, table)`: primary key columns.
- `getImportedKeys(catalog, schema, table)`: foreign key columns of the table referencing other primary keys.
- `getExportedKeys(...)`: other tables referencing this table's primary key.
- `getIndexInfo(...)`: indexes and statistics per arguments.
- `getTypeInfo()`: SQL types described by the driver.
- `getProcedures(...)`, `getProcedureColumns(...)`: stored procedures and parameters.

These methods return a **`ResultSet` with standard columns per Javadoc**; extra vendor-specific columns may also appear. If a metadata type is unavailable, Javadoc states an **empty ResultSet** may be returned; therefore "no table found" may be caused by filters/schema/permissions/driver rather than proving the table does not exist.

### 9.1. Example: Reading Table Names

~~~java
DatabaseMetaData metadata = connection.getMetaData();
try (ResultSet rs = metadata.getTables(
        connection.getCatalog(), null, "%", new String[] { "TABLE" })) {
    while (rs.next()) {
        String schema = rs.getString("TABLE_SCHEM");
        String table = rs.getString("TABLE_NAME");
        // Process (schema, table) pair within current account scope.
    }
}
~~~

This is **illustrative code that only runs against a real database**, without connection setup or fixed stdout. `getTables` can return many tables and some drivers use different table types/casing; adjust catalog, schema, and `types` for your target. **Close the metadata `ResultSet`** using try-with-resources because it can hold driver/network resources.

### 9.2. Patterns and `null` Differ from Empty Strings

For many metadata methods taking `...Pattern` parameters:

- `%` matches 0 or more characters;
- `_` matches exactly one character;
- `null` in a pattern normally means **do not use this criterion to narrow the search**;
- `""` in catalog/schema parameters can mean **objects without a catalog/schema** per the method's contract.

Example:

~~~java
try (ResultSet rs = metadata.getColumns(
        null, null, "orders", "%")) {
    while (rs.next()) {
        String name = rs.getString("COLUMN_NAME");
        int sqlType = rs.getInt("DATA_TYPE");
        String typeName = rs.getString("TYPE_NAME");
        // Choose mapping matching driver/schema.
    }
}
~~~

Illustrative code; does not create or alter tables. If the application must search for literal `%` or `_` characters in a name, look up `getSearchStringEscape()` on metadata instead of concatenating wildcards arbitrarily. Do not confuse metadata patterns with SQL parameters; never use unvalidated input as an identifier.

### 9.3. Recognizing Identifier Rules

`getIdentifierQuoteString()` returns the quote string/character supported by the DBMS for identifiers; it may be a space if quoting is unsupported. Methods `storesUpperCaseIdentifiers()`, `storesLowerCaseIdentifiers()`, `supportsMixedCaseIdentifiers()`, and their quoted-identifier variants describe casing behavior.

Do not blindly convert all table names to uppercase/lowercase based on experience from another DBMS. Never concatenate untrusted table/column names into SQL: `PreparedStatement` bind parameters apply **only to values**, not SQL identifiers, so dynamic table names require allowlists and dialect-appropriate quoting.

### 9.4. Metadata Queries Are Not Always Cheap

`getTables("%")` on a database with thousands of schemas/tables can return huge row counts or incur expensive round-trips. Query only the needed schemas/tables, use specific patterns, close the ResultSet, and cache snapshots appropriately. Do not run a schema metadata scan before every INSERT.

## 10. Designing a Proper "Capability Matrix"

A multi-DBMS application can structure it as:

~~~text
Connection to DBMS with real JDBC driver
              |
              v
        DatabaseMetaData
              |
              v
     Query needed features
              |
              v
        YES / NO / UNKNOWN
              |
       +------+-------+
       |              |
   Supported      NO / UNKNOWN
       |              |
       v              v
    Try feature     Fallback / fail-fast
       |              |
       v              v
 Validate actual result / log operational errors
~~~

**Do not scan every method of `DatabaseMetaData` just to build a giant object** when the application only needs batching and generated keys. Query on demand, because some methods may return huge datasets or exhibit vendor-specific quirks.

### 10.1. Choosing Fallbacks by Criticality

| Feature | If YES | If NO/UNKNOWN |
| --- | --- | --- |
| Batch updates | Try `addBatch/executeBatch`, handle partial errors | Execute statements individually, watch throughput; keep separate transaction policy |
| Generated keys | Try `RETURN_GENERATED_KEYS` and inspect ResultSet | Use another ID strategy like UUID/sequence/DB-specific returning if allowed, never `SELECT MAX(id)` |
| Savepoints | Can try `setSavepoint` inside transaction | Roll back entire transaction or fail if partial rollback is required |
| Scrollable ResultSet | Try requesting scroll type | Use forward-only cursor or bounded materialization |
| Updatable ResultSet | Only try valid type+concurrency pair | Use explicit `UPDATE ... WHERE ...` inside transaction |
| Hold cursor across commit | Try only if reported supported | Read/buffer data before commit or change workflow |
| Required isolation level | Select level when supported and verify connection state | Fail fast if mandatory for business; never silently weaken consistency |
| Named parameters | Use feature when stored procedure/driver support | Use positional parameters when driver/procedure contract allows |

### 10.2. False/Unknown Does Not Mean Running Any Fallback "Just to Get By"

If business logic requires atomic rollback and the DBMS lacks transactions, running individual SQL statements with auto-commit can **break correctness**. In that case, report the feature unavailable and do not run half the workflow.

Similarly, if an app requires a scrollable result set to reread data multiple times, a forward-only fallback is only valid if the app has suitable buffering/rewind logic. A valid fallback must preserve **business semantics**, not merely avoid throwing an exception.

### 10.3. Avoid Speculative Feature Usage in Production

When metadata reports NO, do not keep invoking the feature and catching errors on every request; that generates network load and log noise. When metadata is UNKNOWN, choices must have deadlines/retry policies and may fail fast to avoid silently incorrect behavior. You can run small integration probes in a controlled environment with a fixture schema to verify reporting.

## 11. Complete Java 21 Example: Deterministic Mock and Optional Real JDBC

The program below has **two modes in a single class**:

1. **No arguments:** creates a **mock `DatabaseMetaData`** via Java `Proxy`. The fixture models an imaginary database/driver `FixtureDB/FixtureDriver`. It intentionally has:
   - Transactions YES.
   - Savepoints **UNKNOWN** because `supportsSavepoints()` throws `SQLException`.
   - Batch updates YES.
   - Generated keys NO.
   - Scroll-insensitive YES yet scroll-updatable NO.
   - Hold cursors over commit NO, repeatable-read YES.
   - Stored procedures, multiple results, named parameters NO.

   The program prints **20 fixed lines**, verifying that branching selects batching, rejects savepoints when unknown, selects scrollable read-only, and uses the generated-keys fallback. **This is not a measurement of any real DBMS.**
2. **`--live`:** reads `JDBC_URL` from the environment; optionally reads `JDBC_USER` and `JDBC_PASSWORD`. Connects for real via `DriverManager` and runs **the exact same `inspect` function** on `connection.getMetaData()`. This mode requires a compatible JDBC driver (vendor JAR) and an accessible database; output **varies by driver/DBMS** and has no fixed stdout.

The program shows how **the same branching logic** operates on mock metadata and live metadata, instead of hardcoding database names to decide features. It uses `LinkedHashMap` when collecting flags and a separate `order` array when printing so it **never depends on `Map.copyOf()` iteration order**. The `Proxy` API is used strictly in the simulator/self-test, **never to spoof capability reports in production**.

### 11.1. Runnable File

Create file `src/main/java/demo/JdbcCapabilityExample.java`:

~~~java
package demo;

import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Properties;

public final class JdbcCapabilityExample {
    private JdbcCapabilityExample() {}

    private enum Support { YES, NO, UNKNOWN }

    @FunctionalInterface
    private interface SqlCheck {
        boolean check() throws SQLException;
    }

    private record Snapshot(
            String product, String driver, String jdbcVersion,
            Map<String, Support> features) {}

    private static Support probe(SqlCheck check) {
        try {
            return check.check() ? Support.YES : Support.NO;
        } catch (SQLException e) {
            return Support.UNKNOWN;
        }
    }

    private static Snapshot inspect(DatabaseMetaData metadata)
            throws SQLException {
        Map<String, Support> flags = new LinkedHashMap<>();
        flags.put("transactions", probe(metadata::supportsTransactions));
        flags.put("savepoints", probe(metadata::supportsSavepoints));
        flags.put("batch-updates", probe(metadata::supportsBatchUpdates));
        flags.put("generated-keys", probe(metadata::supportsGetGeneratedKeys));
        flags.put("scroll-insensitive",
                probe(() -> metadata.supportsResultSetType(
                        ResultSet.TYPE_SCROLL_INSENSITIVE)));
        flags.put("scroll-updatable",
                probe(() -> metadata.supportsResultSetConcurrency(
                        ResultSet.TYPE_SCROLL_INSENSITIVE,
                        ResultSet.CONCUR_UPDATABLE)));
        flags.put("hold-cursors-after-commit",
                probe(() -> metadata.supportsResultSetHoldability(
                        ResultSet.HOLD_CURSORS_OVER_COMMIT)));
        flags.put("repeatable-read",
                probe(() -> metadata.supportsTransactionIsolationLevel(
                        Connection.TRANSACTION_REPEATABLE_READ)));
        flags.put("stored-procedures", probe(metadata::supportsStoredProcedures));
        flags.put("multiple-results", probe(metadata::supportsMultipleResultSets));
        flags.put("named-parameters", probe(metadata::supportsNamedParameters));

        return new Snapshot(
                metadata.getDatabaseProductName(),
                metadata.getDriverName(),
                metadata.getJDBCMajorVersion() + "."
                        + metadata.getJDBCMinorVersion(),
                Map.copyOf(flags));
    }

    private static String choose(Support flag, String yes, String fallback) {
        return flag == Support.YES ? yes : fallback;
    }

    private static void show(Snapshot snapshot) {
        System.out.println("database=" + snapshot.product());
        System.out.println("driver=" + snapshot.driver());
        System.out.println("jdbc=" + snapshot.jdbcVersion());
        String[] order = {
            "transactions", "savepoints", "batch-updates", "generated-keys",
            "scroll-insensitive", "scroll-updatable",
            "hold-cursors-after-commit", "repeatable-read",
            "stored-procedures", "multiple-results", "named-parameters"
        };
        for (String key : order) {
            System.out.println(key + "=" + snapshot.features().get(key));
        }
        Map<String, Support> f = snapshot.features();
        System.out.println("batch-path=" + choose(
                f.get("batch-updates"), "TRY_BATCH", "INDIVIDUAL_EXECUTION"));
        System.out.println("savepoint-path=" +
                (f.get("transactions") == Support.YES
                 && f.get("savepoints") == Support.YES
                 ? "TRY_SAVEPOINT" : "NO_SAVEPOINT_FALLBACK"));
        System.out.println("cursor-path=" + choose(
                f.get("scroll-insensitive"), "TRY_SCROLLABLE", "FORWARD_ONLY"));
        System.out.println("update-path=" +
                (f.get("scroll-insensitive") == Support.YES
                 && f.get("scroll-updatable") == Support.YES
                 ? "TRY_UPDATABLE" : "READ_ONLY"));
        System.out.println("keys-path=" + choose(
                f.get("generated-keys"), "TRY_GENERATED_KEYS",
                "DB_SPECIFIC_FALLBACK"));
    }

    private static DatabaseMetaData fixture() {
        return (DatabaseMetaData) Proxy.newProxyInstance(
                DatabaseMetaData.class.getClassLoader(),
                new Class<?>[] { DatabaseMetaData.class },
                (proxy, method, args) -> switch (method.getName()) {
                    case "getDatabaseProductName" -> "FixtureDB";
                    case "getDriverName" -> "FixtureDriver";
                    case "getJDBCMajorVersion" -> 4;
                    case "getJDBCMinorVersion" -> 3;
                    case "supportsTransactions", "supportsBatchUpdates" -> true;
                    case "supportsSavepoints" ->
                        throw new SQLException("Mock metadata unavailable", "0A000");
                    case "supportsGetGeneratedKeys", "supportsStoredProcedures",
                         "supportsMultipleResultSets", "supportsNamedParameters",
                         "supportsResultSetHoldability",
                         "supportsResultSetConcurrency" -> false;
                    case "supportsResultSetType" ->
                        ((Integer) args[0]) == ResultSet.TYPE_SCROLL_INSENSITIVE;
                    case "supportsTransactionIsolationLevel" ->
                        ((Integer) args[0]) == Connection.TRANSACTION_REPEATABLE_READ;
                    default -> throw new UnsupportedOperationException(
                        "Fixture does not model: " + method.getName());
                });
    }

    public static void main(String[] args) throws SQLException {
        if (args.length == 0) {
            System.out.println("mode=MOCK_NOT_REAL_DB");
            show(inspect(fixture()));
            return;
        }
        if (args.length != 1 || !"--live".equals(args[0])) {
            throw new IllegalArgumentException("Use no args or --live");
        }
        String url = System.getenv("JDBC_URL");
        if (url == null || url.isBlank()) {
            throw new IllegalArgumentException("Set JDBC_URL for --live");
        }
        Properties credentials = new Properties();
        String user = System.getenv("JDBC_USER");
        String password = System.getenv("JDBC_PASSWORD");
        if (user != null) {
            credentials.setProperty("user", user);
        }
        if (password != null) {
            credentials.setProperty("password", password);
        }
        try (Connection connection =
                     DriverManager.getConnection(url, credentials)) {
            System.out.println("mode=LIVE_DB");
            show(inspect(connection.getMetaData()));
        }
    }
}
~~~

### 11.2. Compiling and Running Without a Database

From the directory containing `src`, using **JDK 21**:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/JdbcCapabilityExample.java
java -cp out demo.JdbcCapabilityExample
~~~

This is a standard Java program requiring no third-party JDBC driver JAR for **mock mode** because the `DatabaseMetaData` interface is already in the JDK's `java.sql` module.

**Exact stdout of mock mode on Java 21:**

~~~text
mode=MOCK_NOT_REAL_DB
database=FixtureDB
driver=FixtureDriver
jdbc=4.3
transactions=YES
savepoints=UNKNOWN
batch-updates=YES
generated-keys=NO
scroll-insensitive=YES
scroll-updatable=NO
hold-cursors-after-commit=NO
repeatable-read=YES
stored-procedures=NO
multiple-results=NO
named-parameters=NO
batch-path=TRY_BATCH
savepoint-path=NO_SAVEPOINT_FALLBACK
cursor-path=TRY_SCROLLABLE
update-path=READ_ONLY
keys-path=DB_SPECIFIC_FALLBACK
~~~

### 11.3. Reading the Results

- `mode=MOCK_NOT_REAL_DB`: intentionally distinguishes fake metadata from a real DBMS.
- `database=FixtureDB`, `driver=FixtureDriver`, `jdbc=4.3`: these are **fixture values**, not conclusions about any live server.
- `transactions=YES`: the mock reports transactions, yet it **does not actually open a transaction**.
- `savepoints=UNKNOWN`: the fixture throws `SQLException`; `probe` does not coerce it to NO.
- `batch-updates=YES`: the algorithm picks `TRY_BATCH`; real execution must still handle `BatchUpdateException`.
- `generated-keys=NO`: the algorithm does not blindly call `RETURN_GENERATED_KEYS` assuming success; it selects a dedicated fallback.
- `scroll-insensitive=YES` yet `scroll-updatable=NO`: accepts scroll type without enabling updatable; `update-path=READ_ONLY`.
- `hold-cursors-after-commit=NO`: does not promise cursors survive commit.
- `repeatable-read=YES`: metadata reports support for this isolation level; no real transaction was created.
- `stored-procedures=NO`, `multiple-results=NO`, `named-parameters=NO`: examples simulating unsupported combinations.
- `savepoint-path=NO_SAVEPOINT_FALLBACK`: **UNKNOWN is handled conservatively**, without trying partial rollback as if guaranteed supported.
- `cursor-path=TRY_SCROLLABLE`: "TRY" emphasizes that a capability check does not guarantee a given statement yields the requested cursor.

### 11.4. Running Against a Real Driver/Database

To use `--live`, the application must have a **compatible JDBC driver JAR** on the runtime classpath (or supplied via the application/build tool's dependency graph), along with URL, credentials, and a real DB connection.

On **PowerShell**, set environment variables per your system's secrets policy, then run with the properly installed driver JAR:

~~~powershell
$env:JDBC_URL = "jdbc:yourvendor:yourdatabase"
$env:JDBC_USER = "your_user"
# JDBC_PASSWORD must come from a secret manager or managed environment.
java -cp "out;vendor-driver.jar" demo.JdbcCapabilityExample --live
~~~

On **Linux/macOS**, the classpath separator is a colon instead of a semicolon:

~~~sh
JDBC_URL="jdbc:yourvendor:yourdatabase" JDBC_USER="your_user" \
  java -cp "out:vendor-driver.jar" demo.JdbcCapabilityExample --live
~~~

Strings `yourvendor:yourdatabase` and `vendor-driver.jar` **only illustrate URL and path syntax**, not an immediately connectable JDBC driver. Configure according to your actual vendor and secrets storage mechanism. Never pass passwords in command-line arguments or log full URLs containing credentials; environment variables must also be governed by policy since they may be visible to privileged processes/admin tools.

Live mode **does not write/alter tables**, yet opening a connection and querying metadata still generates network traffic and is subject to DB access rules. It may throw `SQLException` if the URL is wrong, the driver is missing, authentication fails, or metadata cannot be read. Automated verification **only confirms mock stdout and compilation**, without fabricating live output.

### 11.5. Intentional Limitations of the Demo

- The `Proxy` fixture implements **only the methods called by `inspect`**; calling other methods on the fixture throws `UnsupportedOperationException`. That is **mock test** behavior, not information about real JDBC drivers.
- `probe` catches `SQLException` and returns UNKNOWN without logging `SQLState` in order to keep sample output deterministic; production code must log diagnostic context without leaking secrets.
- The snapshot covers core capabilities, not a complete catalog of every JDBC method.
- Fallback selection logic only prints **decision labels**, executing no SQL (to avoid side effects).
- Live mode opens a real connection without running `INSERT`/`UPDATE`; metadata can still vary across drivers/environments.
- Never use a mock snapshot to decide production features; always read from an actual `Connection`.

## 12. Interpreting "Feature Supported" in Real Systems

### 12.1. Check Both Versions and Capabilities

`getDatabaseProductName()`/`getDriverVersion()` help monitor environments, yet `if ("SomeDB".equals(product))` should not replace capability checks. Driver updates, server upgrades, or connection configs can alter behavior while the product name stays unchanged.

Tie capability snapshots to target database, driver/version, and measurement timestamp; invalidate caches after upgrades, configuration changes, or operational errors.

### 12.2. Capability Checks Do Not Replace Integration Tests

Metadata may report YES yet:

- A specific SQL statement does not qualify, e.g., a complex query is not updatable.
- The current user lacks permissions on the table/procedure.
- The database object does not exist or resides in another schema.
- The driver actually downgrades statement type/concurrency.
- A driver version has a bug or changed configuration.
- The connection drops after metadata was read.
- Nominal isolation levels map differently from required business guarantees.

Thus, for critical features, **metadata + integration tests on the real driver + runtime error handling** form an essential triad. When false/unknown, choose a fallback only if it preserves business correctness.

### 12.3. A Metadata Snapshot Is Not Distributed Consensus

If an application has a connection pool pointing to multiple DB endpoints, capabilities across endpoints can differ. A snapshot read from one connection is not proof that every replica/shard runs the exact same driver/server version. In multi-tenant/multi-cluster setups, check the exact target and never apply a global capability flag without a uniform contract.

### 12.4. Metadata Errors Can Be Transient

An `SQLException` when querying `supports...` may reflect a network issue, DB state, or driver limitation. Policies may allow bounded retries **per error classification**, without retrying indefinitely or defaulting to YES. If the feature is mandatory for correctness, failing fast with a specific reason is usually safer than silently taking a weaker path.

## 13. Metadata for Code Generators and Schema Migrations

An ORM/schema tool may use metadata to build portable SQL:

- `getTables` and `getColumns` to discover column names/types.
- `getPrimaryKeys`/`getImportedKeys` to discover keys.
- `getTypeInfo` and `supportsConvert` to map SQL data types.
- Identifier quote/casing methods to generate valid object names.
- Transaction/DDL capability methods to determine migration boundaries.

However, **metadata is not an SQL parser** and does not mean all DDL can be rolled back. A migration tool must understand DBMS SQL dialects and transaction semantics. When schema changes trigger auto-commit, JDBC `Connection.rollback()` does not necessarily undo executed DDL.

### 13.1. Do Not Run Arbitrary Migrations Based on Metadata

Reading `getTables` is discovery; it **does not authorize** an application to automatically run `ALTER TABLE` or grant privileges. If a table appears missing, it may be due to schema patterns, permissions, or metadata visibility rather than proof a new table must be created.

### 13.2. How Much Metadata Is Enough to Read?

For a service that only needs batch inserts and generated keys, two capability flags suffice for the initial decision; there is no need to scan thousands of tables/columns per request. For a migration tool, schema metadata may be central to the job, yet still requires caching, filters, and proper resource closing.

## 14. Security and Operations When Reading Metadata

- **Do not log credentials** from connection properties, environment variables, or JDBC URLs containing passwords.
- **Do not let clients directly pick driver classes/JDBC URLs** for the server to open arbitrary connections, preventing SSRF/secret leakage and unauthorized endpoints.
- Metadata can expose sensitive schema/table/procedure names; export reports only within authorized permissions and scopes.
- Use `PreparedStatement` for SQL **values**; never treat the metadata quote string as a sanitizer for arbitrary identifiers.
- For dynamic table/column names, use allowlists and dialect-correct identifier quoting/escaping.
- If a JDBC driver reports an unsupported capability, do not sneak untested native SQL into a portable code path.
- Only use connections within the application's lifecycle; with connection pools, return connections properly (close the logical handle) to avoid leaking the pool.
- Classify driver/network/authentication/permission errors and report info without leaking secrets.
- If diagnostic logs are needed, record product/driver **selectively**, avoiding exposing entire schema introspection publicly.
- Enforce least privilege: overly broad introspection permissions pose security risks.
- The "mock" section in this lesson never contacts a real database; never treat `FixtureDB` values as security/feature evidence.

## 15. Common Pitfalls and Fixes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Assuming every DBMS has a feature because the JDBC interface declares it | JDBC standardizes the API, not every optional capability | `DatabaseMetaData.supportsX` and integration tests |
| Hardcoding solely by DBMS name | Driver/version/config may differ | Use connection metadata |
| Treating `supportsTransactions` as having opened a transaction | Does not change auto-commit | Manage `setAutoCommit`/`commit`/`rollback` separately |
| Calling `setSavepoint` confidently when savepoints are UNKNOWN | UNKNOWN is not YES | Conservative fallback or fail fast |
| Mapping any metadata exception directly to NO | Loses root error cause | Distinguish YES/NO/UNKNOWN and log |
| Catching all `Exception` as UNKNOWN | Masks application bugs | Catch `SQLException` for JDBC queries |
| Assuming batch=YES means atomic | Batching does not equal transaction | `BatchUpdateException`/update counts/rollback policy |
| Assuming generated keys=YES means every INSERT returns keys | Depends on table/statement | Inspect ResultSet and schema contract |
| Fetching ID via `SELECT MAX(id)` | Races with concurrent transactions | Use sequence/UUID/valid RETURNING |
| Checking only `supportsResultSetType` before creating updatable | Need type+concurrency pair | `supportsResultSetConcurrency(type, concurrency)` |
| Not checking requested vs actual cursor type | Driver may downgrade | Read `Statement.getResultSetType`/`getResultSetConcurrency` |
| Treating holdability as uniform across all statements | Holdability is a separate dimension | `supportsResultSetHoldability` and runtime check |
| Confusing multiple result sets with multiple open results | Two different contracts | Call the right method |
| Confusing default isolation with current connection isolation | May be changed after opening | `Connection.getTransactionIsolation` |
| Assuming DDL rolls back like DML | DDL may auto-commit/stay outside transaction | DDL metadata methods + integration tests |
| Not closing metadata ResultSet | Leaks network/driver resources | Try-with-resources |
| Calling broad `getTables(null, null, "%")` on every request | Expensive/unnecessary | Narrow patterns and cache |
| Confusing `null` with empty string in schema filters | Different outcomes | Read parameter contract |
| Concatenating untrusted identifiers into SQL | Injection/quoting errors | Allowlist and dialect-correct quoting |
| Logging full JDBC URL/secrets | Leaks sensitive info | Secret management and selective logging |
| Testing mocks and claiming real driver support | Mocks only check branching logic | Live tests on real driver/DB |
| Failing open when capability is UNKNOWN and feature is critical | Breaks correctness | Fail fast with helpful diagnostics |

## 16. Exercises with Answers

**Q1.** Where is `DatabaseMetaData` obtained from?  
**Answer:** `Connection.getMetaData()` on an active JDBC connection.

**Q2.** Does metadata reflect a DBMS independently of its driver?  
**Answer:** No. It reflects the **DBMS combined with the JDBC driver** on that connection.

**Q3.** Is `getJDBCMajorVersion()` the JDK major version?  
**Answer:** No. It is the JDBC specification version supported by the driver.

**Q4.** What do you query to know if `executeBatch` can be used?  
**Answer:** `supportsBatchUpdates()`; even if true, execution errors must still be handled.

**Q5.** If batch=true, are all updates atomic?  
**Answer:** No. Transaction management and partial batch results are separate concerns.

**Q6.** What do you query before using savepoints?  
**Answer:** `supportsSavepoints()`, alongside checking transactions and current connection state.

**Q7.** If metadata throws `SQLException` when checking savepoints, should it be treated as false?  
**Answer:** No. Record **UNKNOWN**, and use a conservative fallback or fail fast if the feature is critical.

**Q8.** Does `supportsTransactions()==true` disable auto-commit?  
**Answer:** No. You must manage `Connection.setAutoCommit(false)`/commit/rollback.

**Q9.** Are default isolation and current connection isolation always identical?  
**Answer:** No. Metadata's `getDefaultTransactionIsolation` differs from `Connection.getTransactionIsolation`.

**Q10.** What does `supportsTransactionIsolationLevel(Connection.TRANSACTION_REPEATABLE_READ)` check?  
**Answer:** Support for a requested isolation level.

**Q11.** How many checks are needed for scroll-insensitive updatable?  
**Answer:** `supportsResultSetType(TYPE_SCROLL_INSENSITIVE)` and `supportsResultSetConcurrency(TYPE_SCROLL_INSENSITIVE, CONCUR_UPDATABLE)`.

**Q12.** If `supportsResultSetType` is true, is actual Statement type guaranteed to match?  
**Answer:** No. Specific drivers/statements may differ; inspect actual type/concurrency and handle warnings/errors.

**Q13.** Can a ResultSet always be kept across commit?  
**Answer:** Query `supportsResultSetHoldability(HOLD_CURSORS_OVER_COMMIT)` and request the right holdability; never assume by default.

**Q14.** Does `supportsGetGeneratedKeys()==true` mean keys are always returned?  
**Answer:** No; execute with the right API and check `getGeneratedKeys` and the schema.

**Q15.** Should you fetch an ID after INSERT via `SELECT MAX(id)`?  
**Answer:** No, it races with other connections.

**Q16.** Are `supportsMultipleResultSets` and `supportsMultipleOpenResults` the same?  
**Answer:** No. Respectively, multiple result sets from one execute vs multiple result sets open concurrently from a CallableStatement.

**Q17.** Does `supportsStoredProcedures` being true prove permission to call a procedure?  
**Answer:** No; permissions and procedure existence are separate.

**Q18.** What type does `getTables` return?  
**Answer:** A `ResultSet` containing metadata rows, which must be closed after use.

**Q19.** What does `%` mean in metadata patterns?  
**Answer:** Matches 0 or more characters; `_` matches exactly one.

**Q20.** Do `null` and `""` in schema filters always mean the same thing?  
**Answer:** No; null typically omits the filter, while an empty string can target objects without a schema.

**Q21.** If a table does not appear in metadata, is it guaranteed not to exist?  
**Answer:** No; it could be due to permissions, catalog/schema filters, table type, or driver behavior.

**Q22.** Does `getIdentifierQuoteString` replace PreparedStatement value binding?  
**Answer:** No. Identifier quoting and value binding are two separate tasks.

**Q23.** Does the mock in Section 11 prove what any real DBMS supports?  
**Answer:** No. It only tests the branching algorithm against assumed capability values.

**Q24.** What does `--live` mode require?  
**Answer:** A compatible JDBC driver JAR, JDBC URL, credentials, and an accessible database.

**Q25.** After a database upgrade, should an old capability snapshot be reused indefinitely?  
**Answer:** No; caches need clear scope/lifecycle and invalidation.

**Q26.** If a critical feature is unsupported, is it good to fall back silently with weaker consistency?  
**Answer:** No. Fail fast or choose an alternative that preserves the business contract.

## 17. Implementation Checklist

- [ ] Clearly identify required features and corresponding business requirements.
- [ ] Have the proper JDBC driver and connection to the target current DBMS.
- [ ] Obtain metadata via `connection.getMetaData()`; do not guess solely from DBMS name.
- [ ] Record product/driver/version without exposing secrets.
- [ ] Query the exact `supportsX` for each feature; never infer all capabilities from one flag.
- [ ] For transactions, check `supportsTransactions`, isolation, and DDL behavior when relevant.
- [ ] For savepoints, understand transaction state and fallback/abort policies.
- [ ] For batching, handle partial failures/`BatchUpdateException`.
- [ ] For generated keys, inspect actual returned keys; never use `SELECT MAX(id)`.
- [ ] For cursors, check type, concurrency **together**, and holdability.
- [ ] For stored procedures, distinguish named parameters, multiple results, and call permissions.
- [ ] Distinguish YES/NO/UNKNOWN when metadata throws.
- [ ] If UNKNOWN on a critical feature, fail safe rather than assuming YES.
- [ ] When metadata reports YES, still handle runtime `SQLException` and validate behavior.
- [ ] When metadata reports NO, ensure fallbacks preserve business semantics.
- [ ] For schema introspection, use proper filters and read patterns per contract.
- [ ] Close `ResultSet`/`Statement`/`Connection` per ownership/`try-with-resources`.
- [ ] Never run SQL that mutates production data to "test support".
- [ ] Never use mock fixtures as evidence about a real database.
- [ ] Run integration tests on the exact deployed driver/DBMS/version/configuration.
- [ ] Cache capability snapshots per database/driver/tenant and invalidate on upgrades.
- [ ] Never log secrets or sensitive full JDBC URLs.
- [ ] Validate dynamic SQL identifiers with allowlists/dialect-correct quoting, and bind values via prepared statements.
- [ ] Use only current JDBC APIs; eliminate outdated/legacy workarounds.
- [ ] If starting in a JDK-only environment, use mocks to test branching without faking a real DB connection.

## 18. Official Still-Applicable Documentation Sources

- [Oracle Java SE 21 — DatabaseMetaData](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/DatabaseMetaData.html): driver+DBMS contract, `supports...` methods, patterns, metadata `ResultSet`, and JDBC capabilities.
- [Oracle Java SE 21 — Connection](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Connection.html): `getMetaData`, transaction state, isolation, statements, savepoints.
- [Oracle Java SE 21 — DriverManager](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/DriverManager.html): obtaining JDBC connections via available runtime drivers.
- [Oracle Java SE 21 — ResultSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/ResultSet.html): TYPE, CONCUR, holdability constants, and lifecycle.
- [Oracle Java SE 21 — Statement](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Statement.html): `RETURN_GENERATED_KEYS`, `getResultSetType`, `getResultSetConcurrency`, and execution.
- [Oracle Java SE 21 — PreparedStatement](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/PreparedStatement.html): parameter binding and batching.
- [Oracle Java SE 21 — BatchUpdateException](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/BatchUpdateException.html): partial batch update counts when execution fails.
- [Oracle Java SE 21 — SQLFeatureNotSupportedException](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/SQLFeatureNotSupportedException.html): `SQLException` subclass for unsupported features.
- [Oracle Java SE 21 — SQLException](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/SQLException.html): SQLState/vendor error code, exception chaining.
- [Oracle Java SE 21 — Proxy](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/reflect/Proxy.html): mock metadata interfaces for deterministic tests; does not replace connection integration tests.

**Conclusion:** `DatabaseMetaData` is the standard tool allowing a JDBC application to ask **its active driver and DBMS** whether individual features are supported. It aids portable code design yet **does not replace** permissions, connection state, integration tests, and execution error handling. Query the right methods (especially combinations of `ResultSet` type/concurrency/holdability), distinguish NO from UNKNOWN, choose fallbacks that preserve correctness, and use metadata `ResultSet`s in a controlled manner. This is current JDBC practice, free of obsolete/legacy assumptions.
