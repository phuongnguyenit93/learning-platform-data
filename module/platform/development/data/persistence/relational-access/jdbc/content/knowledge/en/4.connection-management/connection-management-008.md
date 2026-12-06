# Managing Session State When Reusing Connections

In **JDBC (Java Database Connectivity)**, a Java application connects to a relational database through a `Connection` object. In small programs, each operation may open and close its own physical connection. In web services or systems with many concurrent requests, repeatedly establishing connections is expensive, so applications typically use a **connection pool** to reuse them.

Reusing connections reduces DBMS session-creation overhead, but introduces a critical requirement: **one request must never inherit unintended session state from a previous request**. If a session retains an unfinished transaction, `autoCommit=false`, an old schema, a tenant-identifying session variable, a session lock, or a temporary table, subsequent operations can read or modify the wrong data, block, or behave unexpectedly.

This lesson in the **Connection Management** chapter explains what session state includes, how far a connection pool goes in handling it, and how to design safe borrow–return boundaries in JDBC.

## 1. Distinguishing `Connection`, DBMS Session, and Connection Pool

A call to `dataSource.getConnection()` usually returns a `Connection` object for the application to use. With a pool, the returned object may be a **logical connection proxy** backed by an existing physical connection.

| Component | Meaning | Typical Lifespan |
| --- | --- | --- |
| **JDBC `Connection`** | Java interface for executing SQL, controlling transactions, and managing connection properties | One unit of work or request |
| **Physical connection** | Actual communication channel between driver and DBMS | Spans multiple pool borrows |
| **DBMS session** | Server-side context tied to a connection; can hold session variables, roles, settings, and resources | Usually lives with the physical connection, depending on DBMS/architecture |
| **Connection pool** | Manages a collection of connections, lending and reclaiming them for reuse | Lifetime of the application or `DataSource` |

A pool can let requests sequentially share the same session:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant Pool as Connection pool
    participant DB as DBMS session S1
    participant B as Request B
    A->>Pool: getConnection()
    Pool-->>A: Logical JDBC Connection C1
    A->>DB: SQL and session state changes
    A->>Pool: C1.close()
    Note over Pool,DB: Pool returns S1 after reset handling per contract
    B->>Pool: getConnection()
    Pool-->>B: Logical JDBC Connection C2
    B->>DB: SQL on reused session S1
~~~

This explains why calling `Connection.close()` is mandatory even with a pool: normally that call **returns the connection to the pool**, rather than necessarily closing the physical socket. Without closing, the pool gradually runs out of allocatable connections; if returned with unhandled state, other requests can be affected.

> **Rule:** Treat every borrow of a `Connection` as temporary use of a stateful resource. The unit of work must finish its transaction and clean up session changes it made before the connection is reused.

## 2. What Does "Session State" Include?

There is no single JDBC API capable of reading or resetting every piece of state across all DBMSs. State can be grouped into two main categories.

### 2.1. Properties With APIs on `Connection`

| State | Common Read / Write API | Impact If Retained |
| --- | --- | --- |
| **Auto-commit** | `getAutoCommit()` / `setAutoCommit(boolean)` | New operations may unintentionally join a transaction or fail to commit |
| **Read-only** | `isReadOnly()` / `setReadOnly(boolean)` | Write queries may be rejected or routed differently depending on driver/DB |
| **Transaction isolation** | `getTransactionIsolation()` / `setTransactionIsolation(int)` | Other operations receive unexpected isolation; affects locks and consistency |
| **Catalog** | `getCatalog()` / `setCatalog(String)` | Catalog-unqualified SQL may target the wrong context |
| **Schema** | `getSchema()` / `setSchema(String)` | Schema-unqualified table names may resolve elsewhere |
| **Holdability** | `getHoldability()` / `setHoldability(int)` | Cursor behavior across commits may differ |
| **Network timeout** | `getNetworkTimeout()` / `setNetworkTimeout(Executor,int)` | Another request gets too short a timeout or waits too long |
| **Client info** | `getClientInfo()` / `setClientInfo(...)` | Old diagnostic/application metadata remains on the session |

Support for these properties depends on the driver, JDBC version, and DBMS. Some methods may throw `SQLFeatureNotSupportedException`; `setReadOnly(true)` on many systems is only an optimization **hint** or session setting, not a strong authorization mechanism. Do not assume every driver resets all of these properties.

### 2.2. State Created by SQL Statements and the DBMS

Beyond `Connection` APIs, the DBMS may maintain state created via SQL statements or other actions:

- **Session variables / session parameters**, such as time zone, date format, timeouts, or application context variables.
- **Role / authorization context** changed mid-session, if supported by the DBMS.
- **Default schema / search path** set via SQL.
- **Temporary tables**, cursors, or temporary objects with session-scoped lifecycles.
- **Session-level advisory locks** or explicit application-held locks.
- **DBMS-side prepared statements** or other session resources created and managed by the driver/application.
- **Active transaction state**, including locks, uncommitted work, and aborted transaction state.

A pool may notice when you call `connection.setReadOnly(true)` and reset it upon return. However, if the application runs an SQL command altering a session variable, the pool **does not necessarily know** about the new state. The reset contract must be defined with both **the pool and the DBMS** in mind.

## 3. What Happens When Session State "Leaks"?

Suppose a pool has only one physical connection borrowed sequentially by two requests:

~~~text
Request A:
  borrows connection
  changes default schema to tenant_a
  SELECT ... FROM orders
  returns connection to pool

Request B:
  borrows the same connection
  SELECT ... FROM orders
  -> may read tenant_a if old schema remains
~~~

This scenario is especially dangerous if a multi-tenant system uses session state to assist data isolation. **Never treat leftover schema or session variables as proof that a tenant was authenticated.** Every request must be independently authenticated/authorized and establish valid context before operations; the DB system must also enforce matching permission boundaries.

Another example involving transactions:

~~~text
Request A:
  setAutoCommit(false)
  UPDATE account SET ...
  neither commits nor rolls back
  returns connection

Request B:
  borrows connection on same session
  SELECT ... or UPDATE ...
  -> may see old transaction, held locks, or wrong auto-commit behavior
~~~

Well-implemented pools usually attempt to roll back unfinished transactions and reset known JDBC properties before lending again. However, **do not rely on the pool to fix every mistake**, especially when state was altered via DBMS-specific SQL, when the connection is invalid, or when using custom pool/proxy setups.

## 4. Boundaries to Manage When Borrowing and Returning Connections

A practical mental model splits each usage into four phases:

~~~mermaid
flowchart LR
    A["Borrow: get Connection from DataSource"] --> B["Setup: apply needed config/transaction"]
    B --> C["Work: bind SQL, execute, read results"]
    C --> D["Finish: commit or rollback; close ResultSet/Statement"]
    D --> E["Cleanup: reset custom state; close() returns to pool"]
~~~

At these boundaries, carry out the following:

1. **Establish entry assumptions.** For example, the pool is configured with `autoCommit=true` and default isolation; or a framework manages transactions for the application. Each model needs an explicit contract.
2. **Modify properties before executing work.** For instance, read-only/isolation settings should be applied before a transaction starts if required by the driver.
3. **End transactions explicitly.** Commit on success; rollback on failure. Do not rely on `close()` as a business commit/rollback mechanism.
4. **Close `ResultSet` and `Statement`.** Cursors and statements can hold DBMS resources even while the connection stays alive.
5. **Restore state modified by the unit of work.** This includes JDBC properties and SQL session state if the pool does not guarantee resetting them.
6. **Return or discard the connection.** Valid connections return to the pool; connections with indeterminate state or severe network errors must go through the pool's discard/invalidation mechanism.

Never use one borrowed `Connection` concurrently across multiple requests/threads unless the driver and concurrency model have an explicit contract for it. Connections and transactions should normally belong to one unit of work at a time.

## 5. Transactions Are the First State to Handle

`autoCommit=true` is normally the default state of a new `Connection` in JDBC. When `autoCommit=false`, multiple SQL statements participate in one transaction until the application calls `commit()` or `rollback()`. Returning a connection to the pool with an unfinished transaction lets uncommitted changes and locks affect subsequent requests.

### Safe Example: Transaction Within the Connection-Borrow Scope

The snippet below assumes the `DataSource`/pool is configured to lend connections in `autoCommit=true`, resets JDBC properties on return, and discards connections no longer safe to use. The application explicitly calls commit/rollback; it does not use `close()` in place of either.

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public class AccountRepository {
    private final DataSource dataSource;

    public AccountRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void deduct(long accountId, BigDecimal amount)
            throws SQLException {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                        "Pool did not provide expected autoCommit state");
            }

            connection.setAutoCommit(false);
            try {
                String sql = """
                    UPDATE account
                    SET balance = balance - ?
                    WHERE id = ? AND balance >= ?
                    """;
                try (PreparedStatement ps =
                             connection.prepareStatement(sql)) {
                    ps.setBigDecimal(1, amount);
                    ps.setLong(2, accountId);
                    ps.setBigDecimal(3, amount);
                    if (ps.executeUpdate() != 1) {
                        throw new SQLException(
                                "Account not found or insufficient balance");
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                    // If rollback fails, connection state is uncertain.
                    // Let the pool discard/invalidate it via its mechanism.
                }
                throw failure;
            }
        }
    }
}
~~~

The example uses Java 15+ **text blocks**. In projects using a transaction manager (such as a framework managing `@Transactional`), **do not create nested manual JDBC transactions inside a framework-managed connection**. When the framework owns the transaction, let the framework handle commit/rollback and connection borrow/return boundaries.

The snippet illustrates transaction boundaries; real applications must also address risks when `commit()` returns an error: sometimes it is uncertain whether the DBMS committed or not. Never automatically retry money-transfer/deduction operations when commit outcome is ambiguous without an idempotency design.

### Why Not Arbitrarily Call `setAutoCommit(true)` to Reset?

Per the JDBC contract, **changing auto-commit mode while a transaction is active can commit the current transaction**. Therefore, the following code is a serious bug:

~~~java
connection.setAutoCommit(false);
// UPDATE ...
// Forgot to rollback on error:
connection.setAutoCommit(true); // Can commit changes meant to be cancelled!
~~~

You must **commit or rollback first** before restoring auto-commit. If rollback fails due to connection/DBMS errors, the transaction state may be indeterminate; treat the connection as unsafe for reuse and use the pool's invalidation mechanism rather than running commands that could accidentally commit.

### `close()` Does Not Replace Commit/Rollback

Calling `connection.close()` with a pool may trigger pool-provided cleanup/rollback, yet **JDBC does not guarantee that closing a connection with an open transaction always equates to rollback across all drivers, DBMSs, and configurations**. Write explicit transaction termination logic, and treat pool-return rollback as an extra safety net.

## 6. Read-Only, Isolation, and Schema: Intentional Setup and Restoration

On a `Connection` fully managed by the application, you may need to adjust certain properties for specific tasks. Example of a reporting query:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public static long countActiveUsers(DataSource dataSource)
        throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        boolean originalReadOnly = connection.isReadOnly();

        try {
            connection.setReadOnly(true);
            String sql = "SELECT COUNT(*) FROM app_user WHERE active = ?";
            try (PreparedStatement ps =
                         connection.prepareStatement(sql)) {
                ps.setBoolean(1, true);
                try (ResultSet rs = ps.executeQuery()) {
                    rs.next();
                    return rs.getLong(1);
                }
            }
        } finally {
            connection.setReadOnly(originalReadOnly);
        }
    }
}
~~~

The example shows **save initial state → modify → use → restore**. However, in real pooled systems, verify `setReadOnly` support, appropriate transaction phase, and the pool's reset mechanism; some pools track JDBC properties automatically and reset them on return. When managed by a framework, it is usually better to declare read-only at the framework's transaction boundary to avoid two places controlling one connection.

For isolation, the same rule applies:

~~~java
int originalIsolation = connection.getTransactionIsolation();
try {
    connection.setTransactionIsolation(
            Connection.TRANSACTION_READ_COMMITTED);
    // Start and execute work under the requested isolation.
} finally {
    // Restore only after the transaction has ended.
    connection.setTransactionIsolation(originalIsolation);
}
~~~

This snippet is an **illustrative pattern**, not a complete transaction. Some drivers/DBMSs disallow changing isolation mid-transaction, or apply isolation changes per DBMS-specific rules. Therefore:

- Configure isolation **before** starting a managed transaction.
- Verify whether the DBMS/driver supports the desired isolation; do not assume `SERIALIZABLE` behaves identically across every DBMS.
- Restore it—or let the pool/framework reset it—**after the transaction finishes**.

`setSchema(...)` and `setCatalog(...)` can alter how unqualified SQL object names resolve. If multiple schemas must be accessed, it is often safer to organize a clear `DataSource`/access convention per scope or use controlled qualified object names. In multi-tenant systems, changing schema cannot replace permission checks and tenant isolation.

## 7. State Altered by SQL Does Not Vanish Automatically on Pool Return

This is the most easily overlooked risk category. For instance, an application uses DBMS-specific SQL to change search path, time zone, or role in the session:

~~~sql
-- PostgreSQL syntax example:
SET search_path TO tenant_a, public;
SET TIME ZONE 'Asia/Ho_Chi_Minh';
~~~

Session settings like these can **persist after the SQL statement finishes**, and a pool that only resets `Connection` properties may remain unaware of them. Subsequent requests borrowing the same physical connection can inherit the modified state.

Several ways to control this:

1. **Avoid long-lived session changes when unnecessary.** Prefer fixed datasource/connection initialization settings suited to the purpose.
2. **Prefer transaction scope** when supported by the DBMS, such as variables valid only within a transaction.
3. **Maintain matching reset procedures** for any session-level changes the application explicitly performs.
4. **Verify DBMS-specific characteristics**, as reset commands, temporary table/cursor lifecycles, and role mechanics differ.
5. **Mark connections unsafe** if reset success cannot be confirmed; the pool must destroy the physical session and create a fresh one per its configuration.

### PostgreSQL-Specific Example: Transaction-Scoped Context Variables

PostgreSQL supports `set_config(name, value, is_local)`. When `is_local = true` and the command executes inside a transaction, the configured value is scoped to **the current transaction** and restored per PostgreSQL rules when the transaction ends.

~~~java
// Must run after connection.setAutoCommit(false) and before business queries.
// This is a PostgreSQL-specific API, not portable SQL/JDBC.
String sql = "SELECT set_config('app.tenant_id', ?, true)";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, Long.toString(authenticatedTenantId));
    try (ResultSet rs = ps.executeQuery()) {
        rs.next();
    }
}
~~~

`authenticatedTenantId` must come from an **authenticated and authorized** context, never trusting raw client-supplied parameters directly. If using row-level security or session-variable-based authorization, DBMS policies must be designed so missing/invalid variables never broaden access; binding parameters prevents SQL injection, **not unauthorized access**.

Do not apply the `set_config` example to MySQL/SQL Server/Oracle without redesigning for that DBMS's syntax and session mechanisms.

## 8. Temporary Tables, Cursors, and Session Locks

Some state cannot be "reset" merely by `setAutoCommit(true)`, `setReadOnly(false)`, or `rollback()`:

| Session Resource | Risk Upon Returning Connection | What to Check |
| --- | --- | --- |
| **Temporary table** | Temporary tables or data may outlive a transaction/borrow per DBMS rules | `ON COMMIT` lifecycle, when dropped, whether session reset clears it |
| **Cursor / open result set** | Holds resources, blocks subsequent queries, or prevents proper pool reuse | Close `ResultSet`, `Statement`, handle streaming per driver |
| **Session-level advisory lock** | Lock can remain held past commit/rollback depending on DBMS | Pair acquire/release; distinguish session locks from transaction locks |
| **SQL session variables** | Previous request's variables affect logic, formatting, or authorization | Configure scope, cleanup, test re-borrowing |
| **Server-side prepared objects** | Consumes session resources; caching behavior varies by driver/pool | Close statements and understand prepared-statement caching |

For example, some DBMSs support **session locks** that persist across commits and are released only via an explicit command or when the physical connection closes. If the application forgets to release one before returning to the pool, calling `close()` on the proxy does not guarantee the physical session was destroyed, so the lock can linger.

To prevent issues, identify upfront **which resources bind to the transaction and which bind to the session**. Exercise particular caution with SQL creating temporary tables, switching roles, opening manual cursors, or acquiring session-scoped advisory locks.

## 9. Who Is Responsible for Reset: Application, Pool, or Framework?

Exact responsibilities depend on the stack. Never assume every connection pool resets the exact same set of properties or at the exact same moment.

| Owner | Responsibility to Define |
| --- | --- |
| **Business / DAO code** | End transactions it manages; close `ResultSet`/`Statement`; clean up custom session state it created |
| **Transaction manager** | Coordinate commit/rollback, bind connections to thread/request, and reset transaction state per contract |
| **Connection pool** | Manage borrow–return, validate/evict broken connections, reset JDBC properties supported by the pool |
| **DBMS / driver** | Accurately implement session, transaction, reset command, cursor semantics, and limits |

Clarify responsibilities in key setups:

- Projects using a transaction framework: **service** marks transaction boundaries, **framework** holds the connection until commit/rollback, then returns it to the pool. DAOs must not close framework-provided connections outside the contract.
- Plain JDBC projects: business methods may call `getConnection` themselves, manage commit/rollback, and `close()` via `try-with-resources`.
- Projects using SQL/temporary session state: even when a framework manages transactions, the application must still define how that state returns to baseline.

### "Reset to Default" Requires a Concrete Baseline

The baseline consists of the values agreed upon by the pool/framework and application for each use: such as `autoCommit=true`, read-only false, configured isolation, default schema/catalog, no active transaction, and no leftover session variables from prior requests.

Do not assume "default" means fixed values like `READ_COMMITTED` or schema `public` across every DBMS. A project may intentionally use a different isolation level or schema. **A proper reset restores the agreed baseline configuration**, not necessarily some arbitrary DBMS default.

## 10. When Errors Happen During Cleanup

An SQL error can leave a transaction in an **aborted/failed** state that rejects further SQL until rolled back (depending on DBMS). Network drops can also happen right during commit/rollback. In such cases:

1. **Preserve the original business error**, while recording rollback/cleanup errors using `addSuppressed` or appropriate logging.
2. If rollback fails, **do not assume the connection is safe to return to others**; use the pool's invalidate/evict/physical-close mechanism per contract.
3. If commit outcome is unknown due to network error, **do not automatically retry non-idempotent operations**. Verify business state or use idempotency keys.
4. When an SQL command altering session state fails mid-way, verify on the DBMS whether the state took effect; do not assume an error means all session changes were reverted.
5. Log safely: error type, SQLState, vendor code, connection/pool metrics; do not log passwords or sensitive data.

Example attaching a rollback exception without losing the original cause:

~~~java
try {
    // SQL statements and connection.commit().
} catch (SQLException | RuntimeException original) {
    try {
        connection.rollback();
    } catch (SQLException rollbackError) {
        original.addSuppressed(rollbackError);
        // Pool must be notified to evict the unsafe connection,
        // using the API of the connection pool library in use.
    }
    throw original;
}
~~~

This snippet only illustrates error preservation; `connection` is declared outside. There is no single universal **pool invalidate** API across all JDBC `DataSource`s; marking a broken connection depends on the pool library or framework. `Connection.abort(Executor)` is a different API and should not be blindly called on every connection proxy without understanding the pool contract.

## 11. Inspecting State When Acquiring a Connection

During development/diagnostics, you can inspect basic JDBC properties before and after a unit of work:

~~~java
import java.sql.Connection;
import java.sql.SQLException;

public static void printJdbcState(Connection connection)
        throws SQLException {
    System.out.println("autoCommit=" + connection.getAutoCommit());
    System.out.println("readOnly=" + connection.isReadOnly());
    System.out.println("isolation=" +
            connection.getTransactionIsolation());
    System.out.println("catalog=" + connection.getCatalog());
    // getSchema() only when supported by driver/JDBC version.
    System.out.println("schema=" + connection.getSchema());
}
~~~

This program cannot read every DBMS-specific session variable or lock, and some methods may be unsupported by a given driver. For long-term telemetry, log only necessary info; schema names, catalogs, or session contexts may contain sensitive details.

### Two-Borrow Reuse Testing

A valuable test intentionally mutates state during **borrow A**, returns the connection, and verifies the baseline during **borrow B**:

~~~text
Setup:
  Test pool size 1 (or ensure two borrows hit the same physical connection).
  Define baseline: autoCommit, isolation, readOnly, schema, and session state.

Borrow A:
  Borrow connection.
  Modify JDBC properties and a safe-to-test SQL session variable.
  Execute query.
  Finish transaction/cleanup per design and close().

Borrow B:
  Borrow connection again.
  Read JDBC properties.
  Verify SQL/session state via a DBMS-appropriate query.
  Confirm none of A's state remains.

Failure pass:
  Trigger an SQL error mid-transaction.
  Ensure rollback/broken-connection eviction is handled.
  Borrow again and verify the system still functions properly.
~~~

A pool size of 1 makes reusing one connection likely, though not guaranteed if the pool evicts broken/aged connections or proactively creates new ones. When proving **the same session** is reused, check a safe DBMS-provided session identifier in tests.

Additional scenarios to test:

| Scenario | Expectation |
| --- | --- |
| Request A changes `readOnly` and finishes | B receives the specified configuration |
| A changes isolation | B does not inherit non-contract isolation |
| A rolls back due to SQL error | B sees no uncommitted changes and holds no old locks |
| A changes schema/search path via SQL | B does not retain A's schema if design requires a different baseline |
| A sets a tenant context variable | B cannot read A's tenant data via leftover state |
| A hits network error during commit | System does not re-borrow a connection with ambiguous state |
| A leaves open cursor/statement | Cleanup finishes or pool leak detection catches it |

## 12. Common Design Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Failing to call `close()` on pooled connections | Pool exhaustion, requests wait and timeout | Use `try-with-resources` or let transaction manager coordinate |
| Believing proxy `close()` always closes the physical session | SQL variables/session locks persist | Define session lifecycle and actual reset mechanisms |
| Setting `autoCommit=false` and forgetting commit/rollback | Unfinished transaction, lingering locks and changes | Finish transactions explicitly in every branch |
| Resetting `autoCommit=true` when rollback success is uncertain | Can commit changes meant to be cancelled | Rollback/commit first; discard connection if state is indeterminate |
| Changing isolation or read-only mid-transaction | Driver error or unexpected behavior | Configure before transaction, restore after transaction |
| Using SQL `SET ...` assuming pool auto-resets it | Next request inherits previous request's settings | Use transaction scope or DB-specific cleanup |
| Treating session variables as sole authentication source | Cross-tenant access risk if state leaks or is miscontrolled | Authenticate/authorize separately, validate state setup, protect in DB |
| Sharing one `Connection` across concurrent requests | Interleaved transactions and state, hard-to-reproduce bugs | Each unit of work borrows its own connection |
| Relying on large pool size to hide leaks | Failures surface later yet still exist | Close resources and monitor active/idle/leak metrics |

## 13. Practical Checklist for a JDBC Feature

When preparing a data-access feature for a shared environment:

1. **Identify the transaction owner:** plain JDBC code or framework transaction manager?
2. **Define the pool baseline:** auto-commit, isolation, read-only, catalog/schema, timeouts, and reset behavior.
3. **List all session state changes:** both `Connection` `setXxx` calls and SQL `SET` commands, tenant variables, temporary tables, or session locks.
4. **Design short lifespans:** borrow connections only when needed; never hold across requests or threads.
5. **Create explicit transaction exit paths:** commit on success, rollback on failure; handle indeterminate connections separately.
6. **Clean up secondary resources and state:** close result sets/statements, restore changes not guaranteed to be reset by the pool.
7. **Close logical connections properly:** return to pool via `close()` or delegate to the owning framework.
8. **Test A → B reuse on the same session:** covering both success and failure paths, including DBMS-specific SQL variables.
9. **Monitor at runtime:** active connections, wait times, long-running transactions, rollback errors, and evicted connections.

**Key takeaway:** a pool reuses **connections and potentially DBMS sessions**, so session state must be treated as managed state. When applications finish transactions cleanly, restore modified state, and return connections properly, subsequent requests can reuse JDBC resources without being affected by prior work.
