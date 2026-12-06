# Restoring Transaction and Session State Before Reusing JDBC Connections

In a Java application using JDBC, a **connection pool** retains physical connections to the database so multiple requests can use them sequentially without setting up a new connection each time. In exchange, a request may receive the exact connection previously used by an earlier request. If transaction or session state has not been cleaned up, the next request can inherit **`autoCommit=false`, an unexpected isolation level, another tenant's schema, session time zone, held locks, or an unfinished transaction**.

This is not merely a performance issue: leftover state can cause **accidental commits, incorrect reads, cross-tenant data leaks, or hard-to-reproduce deadlocks**. This lesson belongs to the *Connection Pooling* chapter of JDBC, focusing on restoring state properly when returning and borrowing connections through `DataSource`.

Objectives after this lesson:

- Distinguish the **logical `Connection`** borrowed by the application from the underlying **physical connection/SQL session**.
- Know which state must be **rolled back**, which state needs to be **reset**, and which state the pool **cannot automatically detect**.
- Understand the safe cleanup order before a connection is reissued.
- Write JDBC transaction code that never leaves uncommitted data behind, handle `commit`/`rollback` failures, and verify pools with integration tests.
- Define responsibility boundaries among services, the JDBC driver, the connection pool, and the DBMS.

## 1. A Logical Connection Does Not Mean a New Physical Session

In unpooled JDBC usage, `DriverManager.getConnection(...)` may create a new physical connection, and `Connection.close()` usually closes the underlying resource. With a pooled `DataSource`, `getConnection()` typically returns a **logical handle** wrapping a physical connection managed by the pool. When calling `close()`, the application **returns the handle to the pool**, not necessarily tearing down the TCP/SQL session with the database.

```text
Request A                    Connection pool                   Database
    |                               |                              |
    | getConnection()               |                              |
    |------------------------------>|                              |
    |<--------- logical handle A ---|---- physical connection ---->|
    |                               |          (SQL session X)     |
    | setAutoCommit(false)          |                              |
    | UPDATE ...                    |                              |
    | close()                       |                              |
    |------------------------------>|  return connection to pool   |
    |                               |                              |
Request B                           |                              |
    | getConnection()               |                              |
    |------------------------------>|                              |
    |<--------- logical handle B ---|---- same SQL session X ----->|
    |                               |                              |
    | SELECT ...                    |                              |
```

Handles A and B are not the same open Java object, yet they may share **the same database-side session** over time. Therefore, `close()` carries two meanings to keep separate:

1. **For the application:** ends usage rights on the current logical `Connection`; do not keep using the handle after `close()`.
2. **For the pool:** reclaims/validates/restores or discards the underlying connection before issuing it to the next borrower, depending on implementation configuration and capability.

**Do not assume every pool resets all state**, nor assume the pool will always hand back the exact same physical connection. The pool may try creating a new connection if the old one is broken or expired.

## 2. Two State Scopes That Must Be Cleaned Separately

Issues when returning a connection typically fall into one of two categories.

### 2.1. Transaction State

An unfinished transaction can include:

- `INSERT`, `UPDATE`, or `DELETE` statements executed without `commit()`.
- Row/table locks, snapshots, and resources held in the transaction.
- Unreleased savepoints.
- Error state of a transaction after a `SQLException`.
- Changes performed by stored procedures within the same transaction.

If a transaction fails or is aborted, you must **explicitly `rollback()` on that exact `Connection`** before letting other work use that session. `clearWarnings()`, `clearBatch()`, or setting `autoCommit` back to `true` does not replace rollback.

### 2.2. Session State

Even after `commit()` or `rollback()`, a SQL session may still retain:

- Session time zone, e.g., PostgreSQL `TimeZone`, MySQL `time_zone`.
- `search_path`, default schema, role, or session authorization depending on DBMS.
- Variables/session options: statement timeout, lock timeout, SQL mode, search settings.
- Temporary tables, session-scoped objects, server-side prepared statements, cursors, or resources persisting across transactions depending on the product.
- Driver state and JDBC properties such as `autoCommit`, `readOnly`, `transactionIsolation`, `catalog`, `schema`, `holdability`, `networkTimeout`, `clientInfo`.

Some session changes are reverted by the DBMS along with a transaction, some persist past commit, and some are tracked separately by the JDBC driver or pool. **Rolling back a transaction does not mean restoring every session setting to defaults.**

### Scope Matrix

| State | Appropriate Termination/Restoration | Notes |
|---|---|---|
| Uncommitted DML | `Connection.rollback()` | Execute before resetting `autoCommit` |
| Savepoints and transaction locks | End transaction via valid rollback/commit | Do not leave transaction open when returning to pool |
| `autoCommit=false` | End transaction then restore pool's expected config | Switching to `true` while transaction is active may **commit** |
| Isolation, read-only, catalog, schema, holdability | Restore via JDBC/pool API or verified policy | Know the pool's baseline values; do not guess |
| Session SQL like `SET search_path`/`SET TIME ZONE` | DBMS-appropriate SQL reset/session init | Pool does not necessarily detect `SET` SQL statements |
| Temporary tables, server-side prepared statements | DBMS-specific cleanup mechanism, or discard physical connection | Calling JDBC setters alone is insufficient |
| Network timeout, client info, warnings | Reset/clear as needed per driver/pool | Some features may be unsupported |
| Network error, failed rollback, unknown protocol state | **Do not return suspected broken session to a new borrower**; let pool evict per its mechanism | Never just call a setter and treat the connection as safe |

## 3. Why `autoCommit` Is an Easy Point of Data Corruption

Suppose A borrows a connection, disables auto-commit, updates a balance, and then hits an error:

```java
Connection connection = dataSource.getConnection();
connection.setAutoCommit(false);

try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE accounts SET balance = balance - ? WHERE id = ?")) {
    ps.setBigDecimal(1, new java.math.BigDecimal("50000.00"));
    ps.setLong(2, 1L);
    ps.executeUpdate();
}

// DESIGN FLAW: no commit, no rollback, no close.
```

If the handle is not closed, the pool suffers a **connection leak** and the transaction may hold locks. If `close()` is called without an explicit rollback, transaction cleanup behavior depends on the pool/driver; **never rely on `close()` as a substitute for an application's explicit rollback strategy**.

A common wrong “fix”:

```java
// WRONG if transaction currently has unconfirmed work:
connection.setAutoCommit(true);
```

Under the JDBC contract, switching `autoCommit` from `false` to `true` while a transaction is active can cause the current transaction to **commit**. The action intended as a “reset” confirms an update that should have been canceled.

Better:

```java
try {
    connection.rollback();      // Cancel uncommitted changes.
} catch (SQLException failure) {
    // Must not assume connection is still safe to reuse.
    throw failure;
}

// Only after the transaction has safely ended and when you actually
// own state restoration:
connection.setAutoCommit(true);
```

The snippet above illustrates **ordering**. In pooled applications, let the pool manage baseline state when it has a reliable mechanism; the application manages business transaction boundaries. Do not blindly change properties in `finally` when rollback failed or commit outcome is uncertain.

## 4. Roles of Application, Pool, Driver, and Database

| Component | Primary Responsibility | What Must Not Be Assumed |
|---|---|---|
| **Service/DAO** | Use the same connection within a transaction; call `commit` or `rollback`; close statements/result sets; return connection via `close` | That the pool can guess whether the business transaction succeeded |
| **Connection pool** | Issue/reclaim handles, track supported JDBC attributes, restore baseline, validate, and evict broken connections | That the pool understands every SQL `SET` or session variable executed via SQL |
| **JDBC driver** | Map `Connection` setters/getters to database/protocol; report errors, support restoration per features | That all drivers have identical reset/timeout behavior |
| **DBMS** | Manage transactions, locks, session settings, cursors, and temporary objects | That rollback erases all session data, including session-level configuration |

Division of responsibilities should be **documented as a deployment contract**. For example:

- The application must end transactions before returning connections.
- The pool is configured with a baseline of `autoCommit=true`, `readOnly=false`, and the corresponding default isolation level.
- Any per-tenant SQL session changes must be **transaction-scoped** or have a verified reset strategy.
- If safe recovery is impossible, the pool discards the physical connection instead of reusing it.

Avoid two extremes: “the application must manually reset every attribute regardless of the pool” and “the pool is 100% responsible, so services can leave transactions half-open.” Both cause failures in certain environments.

## 5. Safe JDBC Pattern for a Transactional Operation

Suppose an inventory table:

```sql
CREATE TABLE inventory (
    sku       VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

INSERT INTO inventory(sku, available)
VALUES ('BOOK-1', 20);
```

Requirement: reserve a quantity and only commit if exactly one row was updated. The example below uses `DataSource`; each call borrows its own logical connection and returns it via `try-with-resources`:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class InventoryService {
    private InventoryService() {
    }

    public static void reserve(
            DataSource source, String sku, int quantity)
            throws SQLException {

        if (source == null || sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException("Invalid input data");
        }

        String sql = "UPDATE inventory "
                + "SET available = available - ? "
                + "WHERE sku = ? AND available >= ?";

        try (Connection connection = source.getConnection()) {
            connection.setAutoCommit(false);

            try {
                try (PreparedStatement ps =
                             connection.prepareStatement(sql)) {
                    ps.setInt(1, quantity);
                    ps.setString(2, sku);
                    ps.setInt(3, quantity);

                    int changed = ps.executeUpdate();
                    if (changed != 1) {
                        throw new SQLException(
                                "SKU does not exist or insufficient stock");
                    }
                }

                connection.commit();

            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    // Preserve original exception and record transaction cleanup failure.
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        } // Returns handle to pool; does not close physical connection by default.
    }
}
```

Invocation example:

```java
InventoryService.reserve(dataSource, "BOOK-1", 3);
```

If successful, quantity goes from 20 to 17. If stock is insufficient, `UPDATE` affects 0 rows, the service rolls back, and does not treat the operation as successful.

**Points to understand:**

1. `setAutoCommit(false)` is called before performing DML.
2. All SQL belonging to the same business operation runs on **one `Connection`**, without opening new connections inside DAO helpers.
3. `PreparedStatement` is always closed whether execution succeeds or fails.
4. The success path ends with `commit()`; the failure path attempts `rollback()` and preserves rollback failures via `addSuppressed(...)`.
5. `Connection.close()` runs on exiting try-with-resources; that returns the handle to the pool. **There is no manual `setAutoCommit(true)` in `finally`**, because the pool owns the baseline reset policy.

### 5.1. If `commit()` Reports an Error

If connectivity drops after sending `COMMIT`, the client may **not know** whether the database committed or not. Calling rollback in `catch` is only a state-cleanup attempt; its success or failure does not prove the request was not processed.

For critical operations, require a unique `request_id`/transaction ID, anti-duplication constraints, and an **outcome reconciliation** mechanism before automatically retrying. If the connection becomes unreliable, the pool/driver layer must have a way to detect, evict, or replace it. Do not keep using the same handle to issue further business SQL.

### 5.2. Why Not Manually Restore All Setters in `finally`?

Some snippets write:

```java
// Avoid blind resets in finally blocks:
connection.setReadOnly(false);
connection.setTransactionIsolation(
        Connection.TRANSACTION_READ_COMMITTED);
connection.setAutoCommit(true);
```

This is **not the right baseline for every pool**:

- The pool may be configured with a different transaction isolation level.
- JDBC `setReadOnly(...)` may be restricted while inside a transaction.
- If rollback did not succeed, `setAutoCommit(true)` can affect an unfinished transaction.
- Setter calls can also throw `SQLException`, masking the original error if handled carelessly.

The transaction owner must end its work explicitly. Restoring baseline on connection return/borrow must follow the contract of the pool/driver in use, not unverified hardcoded values.

## 6. JDBC Properties Needing a Baseline

When preparing to return a connection, the pool must care about properties a borrower could have modified. Which properties are tracked/restored varies across implementations.

| JDBC Property | API Example | Why Care? |
|---|---|---|
| Auto-commit | `getAutoCommit()` / `setAutoCommit(...)` | Prevent the next borrower from running with an unexpected transaction mode |
| Read-only | `isReadOnly()` / `setReadOnly(...)` | Affects query strategy or write restrictions, driver-dependent |
| Isolation | `getTransactionIsolation()` / `setTransactionIsolation(...)` | Affects dirty/nonrepeatable/phantom reads and serialization failures |
| Catalog | `getCatalog()` / `setCatalog(...)` | Changes referenced database/catalog scope |
| Schema | `getSchema()` / `setSchema(...)` | Can dictate how unqualified table names resolve |
| Holdability | `getHoldability()` / `setHoldability(...)` | Affects cursor lifecycle across commits |
| Network timeout | `getNetworkTimeout()` / `setNetworkTimeout(executor, ms)` | Next borrower may time out unexpectedly or wait too long |
| Client info | `getClientInfo()` / `setClientInfo(...)` | Can label session/application, driver-dependent |
| SQL warnings | `getWarnings()` / `clearWarnings()` | Avoid reading stale warnings; does not replace rollback |
| Type map | `getTypeMap()` / `setTypeMap(...)` | Rare, but can affect custom SQL type mappings |

Do not assume all getters/setters are supported or have identical effects across every driver. `setReadOnly(true)` is often a **hint**, not an authorization control replacing `GRANT/REVOKE`. `Connection.setSchema(...)` does not necessarily reset every session setting such as `search_path` modified via a dedicated SQL statement.

The baseline expected by a pool can be viewed as part of operational configuration: driver version, standard isolation level, auto-commit, read-only, default schema/catalog, and managed init SQL. **Never capture the state of an already dirty connection as the baseline to “restore back to.”**

### Still-Live JDBC Objects

Besides connection properties, a request may create `Statement`, `PreparedStatement`, `CallableStatement`, `ResultSet`, or `Savepoint`. Never return a live `ResultSet` outside the scope where the statement/connection is already closed; close properly via `try-with-resources`.

`Statement.clearBatch()` only clears **unexecuted** commands in the batch; it does not roll back already executed DML. `ResultSet.close()` frees results but also does not end a transaction. A connection pool may track/close some leaked statements, but you should not write careless code relying on it to clean up after you.

## 7. SQL Session Changes Difficult for Pools to Auto-Detect

In many pools, changes via `Connection.setXxx(...)` APIs are easier to track than changes executed via raw SQL commands. Example:

```sql
-- PostgreSQL: session-level changes
SET TIME ZONE 'Asia/Ho_Chi_Minh';
SET search_path TO tenant_a, public;
SET statement_timeout = '3s';
```

If a transaction containing these `SET` commands **commits**, the session configuration can persist into subsequent transactions. After request A returns the connection, request B borrowing that same session might:

- Interpret timestamps or current dates in A's time zone.
- Execute `SELECT * FROM orders` against tenant A's schema.
- Have its statement timeout capped at 3 seconds even though B needs a longer query.

The most dangerous area is **tenant isolation**: leaked `search_path`, role, or schema can lead to querying the wrong tenant's tables, not merely degrading performance.

A pool that only tracks `Connection.setSchema(...)` may **not know** the application directly executed `SET search_path ...`. Likewise, a pool cannot automatically parse every `SET` command of every DBMS to restore state.

### JVM Time Zone Is Not Database Session Time Zone

Distinguish:

- `ZoneId.systemDefault()` and `-Duser.timezone` affect JVM defaults.
- SQL session time zone is determined by DBMS/driver/session commands.
- Server-configured time zone may only be the **default for new sessions**.

Changing one of the three does not automatically synchronize the other two. Therefore, when working with dates/times over JDBC, inspect the time zone of the **newly borrowed connection** and use `Instant`/`OffsetDateTime` or `LocalDateTime` matching column semantics instead of relying on session defaults.

## 8. Scoping Session Settings to a Transaction: PostgreSQL `SET LOCAL`

One way to reduce session-leak risk is using **transaction-local configuration** when supported by the DBMS. In PostgreSQL, `SET LOCAL` sets a value only for the scope of the current transaction; when the transaction ends, the transaction-local change ceases to apply.

Example for a tenant request whose schema is **preconfigured/allowlisted**, never concatenating schema names directly from external input:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;

public final class TenantOrderReader {
    private TenantOrderReader() {
    }

    public static List<Long> loadTenantAOrderIds(
            DataSource source) throws SQLException {

        List<Long> result = new ArrayList<>();

        try (Connection connection = source.getConnection()) {
            connection.setAutoCommit(false);

            try {
                try (Statement session = connection.createStatement()) {
                    // PostgreSQL, fixed schema name trusted by the application.
                    session.execute("SET LOCAL search_path TO tenant_a, public");
                    session.execute("SET LOCAL TIME ZONE 'UTC'");
                }

                String sql = "SELECT id FROM orders ORDER BY id";

                try (PreparedStatement ps = connection.prepareStatement(sql);
                     ResultSet rs = ps.executeQuery()) {

                    while (rs.next()) {
                        result.add(rs.getLong("id"));
                    }
                }

                connection.commit();

            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }

        return result;
    }
}
```

**Conditions:** schema `tenant_a` and table `orders` must exist, and the connecting account must have appropriate permissions. This code uses a fixed tenant to avoid turning schema names into dynamic SQL. In real multi-tenant systems, map tenant IDs to schemas via an allowlist/DBMS identifier quoting, design proper permissions/row-level security, and test tenant boundaries independently. `SET LOCAL` only reduces cross-transaction *state* retention; it **does not replace data access control**.

Benefits:

1. `setAutoCommit(false)` creates a transaction scope for subsequent SQL.
2. `SET LOCAL` executes **inside** that transaction.
3. Both data queries and temporary config changes reside in the same transaction.
4. When `commit()` or `rollback()` finishes, values set only via `SET LOCAL` revert to the prior session state.

**Note:** If the session was already modified earlier by a plain `SET`, `SET LOCAL` only overrides temporarily and does not necessarily “heal” an already contaminated baseline. A pool session init/reset strategy and real testing are still needed. Furthermore, `SET LOCAL` outside an appropriate transaction may not behave as expected.

## 9. Session Initialization and Session Reset Are Two Different Tasks

When a pool **creates a new physical connection**, it can run initialization SQL to establish a baseline:

```sql
-- Illustrative baseline for a PostgreSQL application:
SET TIME ZONE 'UTC';
SET search_path TO app, public;
SET statement_timeout = '15s';
```

However, running init SQL **only once at physical connection creation** does not mean settings automatically return to those values after every borrow. If a request runs `SET statement_timeout='1s'` and commits, the session can remain altered until the next reset.

There are three common design approaches:

| Approach | Pros | Limitations |
|---|---|---|
| Initialize baseline on new connection creation | Clear initial setup | Does not handle changes made by previous borrowers |
| Use transaction-local settings like `SET LOCAL` | Automatically expires when transaction ends | Applies only to supported DBMS/settings and does not erase pre-existing dirty state |
| Controlled reset before return or before borrow | Can clean long-lived changes | Must understand DBMS and ensure reset succeeds; may add overhead and affect caching |

### 9.1. PostgreSQL `RESET`, `RESET ALL`, and `DISCARD ALL`

PostgreSQL provides dedicated commands:

```sql
RESET TIME ZONE;
RESET search_path;
RESET statement_timeout;
RESET ALL;
```

`RESET ALL` restores many runtime configuration settings (GUCs) to session-applicable defaults, but **does not mean clearing every session object/state**: temporary tables, certain cursors, prepared statements, and other states must be considered separately.

`DISCARD ALL` is a broader session cleanup operation covering many PostgreSQL session resource types, but **cannot execute inside a transaction block**. It has overhead and can drop prepared statements/caches relied upon by the driver/pool, so it is not a command to add casually to every request.

Even with `RESET ALL`, you must know where “defaults” come from: role/database/server settings may differ from the application's required baseline. If the pool ran `SET TIME ZONE 'UTC'` at connection creation and later runs `RESET TIME ZONE`, the restored value may be the **default supplied by the server/role/database**, not necessarily the `UTC` set by init SQL.

Therefore, if an application uses init SQL differing from DB defaults, choose a reset that **restores the application's actual baseline**, rather than assuming `RESET ALL` always suffices.

### 9.2. MySQL and Other DBMSs

MySQL has session variables such as `time_zone`, `sql_mode`, `autocommit`, and many session config options. Drivers or pools may support a dedicated **reset session/connection** mechanism; reset scope, cleared objects, and prepared statement preservation must be checked against the driver/server version.

Do not run PostgreSQL's `DISCARD ALL` on MySQL, or assume `SET LOCAL` shares the same syntax/semantics across all DBMSs. To guarantee clean state, verify the design on the **actual DBMS, driver version, and pool in production**.

### 9.3. Why Not Write a Single “Reset Everything” SQL for All Systems?

A single SQL statement may fail to cover:

- `SET ROLE`/session authorization commands.
- Temporary tables, DB-side prepared statements, open cursors.
- Session-level advisory locks, distinct from transaction locks.
- Custom variables created by applications/extensions.
- Settings at the connection or driver layer not represented as SQL session variables.

For example, PostgreSQL `pg_advisory_lock(...)` acquires a **session-level** advisory lock; transaction commit/rollback **does not automatically release** this lock. A separate unlock or terminating the physical session is required. This is why even a “rolled-back” connection can still hold dangerous resources.

## 10. Safe Connection Cleanup Ordering

When designing or integrating a connection pool, you can follow this responsibility diagram. This is a **logical flow**, not pseudocode calling every setter on every driver directly:

```mermaid
flowchart TD
    A["Application finishes work"] --> B{"Transaction in unfinished state?"}
    B -- "Yes or unsure" --> C["Rollback per JDBC/DBMS contract"]
    B -- "No" --> E["Clean ResultSet, Statement, and internal state"]
    C --> D{"Rollback succeeded, protocol still reliable?"}
    D -- "No" --> X["Evict physical connection, record error"]
    D -- "Yes" --> E
    E --> F["Reset JDBC attributes to pool baseline"]
    F --> G["Reset non-JDBC session state or verify scoped"]
    G --> H{"Reset/validation meets requirements?"}
    H -- "No" --> X
    H -- "Yes" --> I["Return physical connection to idle state"]
    I --> J["Next borrower receives new logical Connection"]
```

Important points:

1. **Do not use `setAutoCommit(true)` before rolling back an unfinished transaction.**
2. If rollback fails due to connection loss or unknown session state, **do not attempt to continue using that session**; ask the pool to evict it via a supported mechanism.
3. Only restore JDBC attributes once the transaction has a safe outcome and the driver accepts the corresponding setters.
4. Restoring session state caused by SQL `SET` and other session objects requires its own strategy, not just calling `Connection.setSchema(...)`.
5. You can check liveness via `Connection.isValid(timeout)`, but **a live connection does not mean a clean session**.

When using an existing pool, the application **should not reimplement the entire reset flow** if the pool already manages that part. Read the implementation contract, configure properly, test key behaviors, and instruct the pool to evict connections when needed.

## 11. State Mutation in SQL: Detection and Prevention

### 11.1. Session Contamination via Schema Name

Request A:

```sql
SET search_path TO tenant_a, public;
SELECT id FROM orders;
-- Transaction commits, yet session-level search_path may remain active.
```

Request B later borrows the same physical connection and runs:

```sql
SELECT id FROM orders;
```

If B expects `tenant_b` or `app` while the session still has `tenant_a`, the unqualified SQL query can reference the wrong table.

Reduce risk by:

- Using explicitly schema-qualified table names whenever possible.
- Setting tenant context within a transaction via supported mechanisms, such as PostgreSQL `SET LOCAL`.
- Configuring baseline/reset at the pool, **never sharing state across requests**.
- Using proper DB permissions so tenant A cannot read tenant B's data.
- Testing two consecutive borrowers on the same physical session.

### 11.2. Session Contamination via Isolation

Request A changes:

```java
connection.setTransactionIsolation(
        Connection.TRANSACTION_SERIALIZABLE);
```

Request B assuming it is on `READ_COMMITTED` may encounter many serialization failures or different snapshot behavior. Conversely, if isolation is lowered, B may fail to uphold expected data invariants.

Distinguish the **database default**, the **pool's configured baseline**, and the **transaction level required by a service**. When a business flow needs a specific level, set it explicitly before starting the transaction; use `getTransactionIsolation()` to verify in tests.

### 11.3. Session Contamination via Timeouts

One borrower sets a very small timeout and never resets it. The next borrower gets unexpected timeout `SQLException`s.

Different timeout layers:

- `Statement.setQueryTimeout(seconds)`: statement property, does not reset the entire SQL session.
- `Connection.setNetworkTimeout(executor, milliseconds)`: JDBC-side connection network timeout, driver-dependent.
- `SET statement_timeout` or `SET lock_timeout` in PostgreSQL: session or transaction SQL config.
- Pool acquisition timeout and transaction timeout belong to other infrastructure layers.

Resetting network timeout does not reset PostgreSQL's `statement_timeout`. Identify **the exact timeout type** being modified.

## 12. Inspecting State on Borrow and After Return

To catch real bugs, measure both JDBC attributes and session state on the actual issued connection.

Java inspection example:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;

public final class BorrowStateProbe {
    private BorrowStateProbe() {}

    public static void printState(DataSource source)
            throws SQLException {

        try (Connection connection = source.getConnection()) {
            System.out.println("autoCommit = "
                    + connection.getAutoCommit());
            System.out.println("readOnly = "
                    + connection.isReadOnly());
            System.out.println("isolation = "
                    + connection.getTransactionIsolation());
            System.out.println("catalog = "
                    + connection.getCatalog());
            System.out.println("schema = "
                    + connection.getSchema());
            System.out.println("holdability = "
                    + connection.getHoldability());
            System.out.println("networkTimeout = "
                    + connection.getNetworkTimeout());
        }
    }
}
```

**Note:** `getSchema()` or `getNetworkTimeout()` may not be supported by some drivers; `SQLFeatureNotSupportedException` should be handled in real versions. Do not turn printing every getter into a mandatory health check if an API is unnecessary for business logic and unsupported by the driver.

PostgreSQL session inspection:

```sql
SELECT current_setting('TimeZone')          AS session_time_zone,
       current_setting('search_path')       AS session_search_path,
       current_setting('statement_timeout') AS session_statement_timeout;
```

Run the SQL on **the newly borrowed connection**, not via another SQL client assuming the result applies to the session being issued by the pool.

### 12.1. Combined Java and PostgreSQL Probe Example

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

public static void printPostgresSession(DataSource dataSource)
        throws SQLException {

    String sql = "SELECT "
            + "current_setting('TimeZone') AS tz, "
            + "current_setting('search_path') AS path";

    try (Connection connection = dataSource.getConnection();
         Statement st = connection.createStatement();
         ResultSet rs = st.executeQuery(sql)) {

        if (rs.next()) {
            System.out.println("TimeZone: " + rs.getString("tz"));
            System.out.println("search_path: " + rs.getString("path"));
        }
    }
}
```

The method above can live inside a Java class; `dataSource` is already configured with a pool and the SQL is valid on PostgreSQL only. Do not run this probe on every production request if it adds unnecessary round trips. It is useful in **integration tests or diagnostics**.

### 12.2. A Real Reuse Verification Test

To confirm a pool does not leak state to another borrower:

1. In an isolated test environment, configure the pool with **at most one available physical connection** and run no competing tasks.
2. Borrow A; modify `setReadOnly`, isolation, or session settings, then return the connection per the scenario being tested.
3. Borrow B; measure JDBC attributes and actual `current_setting(...)` values.
4. Confirm the correct baseline or confirm the policy forcing eviction and fresh session creation was applied.
5. Repeat with rollback failures, abandoned transactions, and simulated network errors.

The two returned handles do not necessarily share the same Java identity. Even when pool size is capped at one, it can still **evict and recreate** the physical connection; that is also valid behavior to clean state. To verify the exact same session was reused, on PostgreSQL you can observe `pg_backend_pid()` in a test environment; backend IDs can also be reused after process termination, so conclusions must be tied to the test window.

Tests intentionally leaving transactions open or leaking `SET` commands **must only run in isolated environments**. Real services remain obligated to roll back explicitly.

## 13. Testing Procedures for Dangerous Failures

| Scenario | How to Reproduce in Test | What to Verify |
|---|---|---|
| No commit/rollback after DML | Intentionally exit scope with unresolved transaction | Pool rolls back or discards connection; new borrower does not see uncommitted data |
| Changing `autoCommit=false` | Set on A, close A, borrow B | B receives proper pool baseline; new transaction is not accidentally chained |
| Changing isolation/read-only | Set non-baseline value | B receives expected level or pool rejects/evicts when reset fails |
| Changing SQL session TimeZone/search_path | Run session-level `SET` and commit | State from A does not affect B; if pool doesn't auto-reset, application workflow must solve it |
| Using `SET LOCAL` | Start transaction, set local, then commit/rollback | Temporary setting does not persist to next transaction |
| Session-level advisory lock | Acquire DB-supported session-scoped lock | Lock does not block borrower B after cleanup or connection replacement |
| Failed rollback | Simulate DB/network error during rollback | Connection is not reported clean; pool evicts or quarantines broken connection |
| `commit()` loses response | Drop network after sending commit | Do not auto-retry business operation at risk of duplication; reconcile state |
| Statement/ResultSet leak | Forget closing resources in controlled test | Pool/monitor detects it; fix code to `try-with-resources` |
| Continuous borrow loop | Hundreds/thousands of sequential turns | No growing connection leak, no unintended state accumulation |

Measure before/after in tests using real SQL, not just `assertTrue(connection.isValid(3))`. `isValid` confirms connection liveness per the driver; it does not confirm isolation, schema, time zone, or role are right.

## 14. Common Mistakes When Resetting Pooled Connections

| Wrong Practice | Risk | Right Practice |
|---|---|---|
| Only calling `Connection.close()` without ending transaction | Transaction cleanup depends on pool; may hold locks/state | Transaction owner commits/rolls back explicitly, then closes |
| Calling `setAutoCommit(true)` to “clean” a failed transaction | Can commit unapproved data | Roll back first; do not reuse when rollback fails |
| Believing `rollback()` resets all session `SET`s | Session-level settings may remain | Use transaction-local settings or verified SQL resets |
| Believing the pool automatically understands `SET search_path` | Pool may not track this SQL command | Architect proper tenant scoping/resets |
| Comparing only `getSchema()` and ignoring `search_path` | JDBC schema and SQL search path may differ in meaning | Verify SQL session state as well |
| Resetting to a hardcoded isolation level | Wrong configured baseline | Restore expected value from pool config |
| Calling `RESET ALL` and treating session as brand new | Temporary tables, advisory locks, and other state may remain | Use proper cleanup mechanisms or evict physical connection |
| Running `DISCARD ALL` mid-transaction | PostgreSQL rejects the command | Understand transaction boundaries and driver resources |
| Calling `clearWarnings()` to fix a failed transaction | Does not fix transaction/lock errors | Roll back in proper scope, preserve original error |
| Using `connection.isValid()` to prove clean state | A live connection can still carry old configuration | Test baseline attributes + session state |
| Sharing `Connection` across requests/threads | Mixes transactions and session state | One handle per work scope, using a pool |
| Believing the pool always keeps the exact same physical connection | Flawed tests or missed bugs | Test borrow/return and measure backend/session when needed |
| Retrying immediately when `commit()` reports network loss | May duplicate an already committed operation | Use idempotency key and reconciliation |
| Forgetting to clean cursors/ResultSets | DB/driver resources may stay held | `try-with-resources`, short scopes |

## 15. Observability, Performance, and Operations

Strict state restoration can add round trips or forfeit driver cache benefits. A broad session reset command can destroy server-side prepared statements, cursors, and optimizations built up on the physical connection. Conversely, insufficient reset causes serious business bugs. Choose **an accurate policy rather than always picking the heaviest reset**.

Useful metrics:

- **Active/idle/pending** connection counts, borrow wait time, pool wait timeouts.
- Connection leaks and excessively long-held transactions.
- Rollback/commit failures, validation failures, evicted/replaced connections.
- Prepared/in-doubt sessions (if XA is used in the environment).
- Lock waits, deadlocks, query timeouts, and sessions holding locks long.
- Signs of session contamination: wrong schema, wrong time zone, different isolation/read-only baseline.
- Reset failure rate and latency cost from resets.

Operational principles:

1. **Choose a pool small enough to meet load**, rather than growing size to mask connection leaks.
2. **Do not run round-trip checks of every setting on every query** unnecessarily; use integration tests, selective telemetry, and borrow/reset checks per policy.
3. **Keep transactions short**, close `ResultSet`/statements early, do not make slow HTTP calls inside transactions.
4. **Configure clear baselines** and record driver/DBMS/pool versions when investigating incidents.
5. **Do not handle reset failures by allowing further borrows**; if a session cannot be proven safe, evict/reconnect.
6. **Do not depend on undocumented implementation details** of a pool. Different pools have different reset, transaction rollback, statement caching, and connection eviction policies.

### Should You Use a `DataSource` or Build Your Own Pool?

In standard JDBC applications, using a proven pool configured via `DataSource` is far better than building your own. Writing a safe pool requires handling multiple layers concurrently: transaction cleanup, session resets, timeouts, cancellation, validation, eviction, credential rotation, reconnection, monitoring, and rare failure paths.

Because each pool product has different configuration APIs, this lesson does not assume one generic “reset session” property name. Check the specific capabilities of your project's pool/driver and write integration tests expressing the expected contract.

## 16. Pre-Production Checklist for Connection Pools

1. **Transaction ownership:** does the service layer clearly define who commits/rolls back each business flow?
2. **No blind resets:** have you avoided `setAutoCommit(true)` on unfinished transactions?
3. **JDBC baseline:** are auto-commit, read-only, isolation, catalog/schema, holdability, and required attributes verified?
4. **Session SQL:** are there `SET` commands, roles, search paths, time zones, timeouts, or temp objects unseen by the pool?
5. **Tenant isolation:** if sharing physical connections across tenants, are proper schema/role/security scopes applied and leak-tested?
6. **Connection failure:** when rollback, commit, validation, or reset fails, does the pool evict untrusted connections?
7. **Resources:** are `ResultSet`, `Statement`, and logical `Connection` closed promptly?
8. **Verification:** have you tested borrow A → alter state → return → borrow B on the real DBMS/driver/pool?
9. **Scalability:** have you measured reset overhead, connection churn, latency, and lock contention under load?
10. **Idempotency:** if commit outcome is unknown, is there reconciliation by request ID instead of blind retry?

## Key Takeaways

- **Closing a logical `Connection` does not necessarily close the physical SQL session.** The pool may reuse the same session for another request.
- **`rollback()` is used to abort uncommitted transactions**; `clearBatch()`, `clearWarnings()`, and `setAutoCommit(true)` do not replace it.
- **Resetting JDBC attributes differs from resetting SQL session state**. `SET search_path`, `SET TIME ZONE`, roles, temp tables, or session-level locks may go undetected by the pool.
- **PostgreSQL `SET LOCAL`** binds session config to a transaction, but does not erase an already dirty baseline and does not apply verbatim across all DBMSs.
- **Rollback/reset failures must remove suspected broken connections from reuse** rather than handing them to the next borrower.
- **`Connection.isValid()` only reports liveness**, not that the session is clean.
- **Measure on real pool/driver/DBMS** because reset behavior, physical connection management, and cleanup overhead differ across products.

Restoring transaction and session state is what makes a connection pool genuinely safe, not merely faster. When each business flow **ends transactions explicitly**, the pool **restores a reliable baseline**, and the application **controls DBMS-specific session state**, physical connections can be reused without dragging along the previous request's data or configuration.
