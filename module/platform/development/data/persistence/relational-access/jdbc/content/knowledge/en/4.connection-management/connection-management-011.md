# Managing Session Information and Per-Request Access Context

## 1. Why Must Connection Management Tie Into Request Context?

In **JDBC (Java Database Connectivity)**, the Java API for accessing relational databases, an application calls `DataSource.getConnection()` to receive a `Connection` and execute SQL. In web applications or multi-user services, each request also carries its own context: the authenticated user, authorized organization/tenant, request trace ID, business permissions, time zone, or transaction scope.

For example, two requests hit the same API:

- Request A belongs to tenant `101`, allowed to view tenant `101`'s orders.
- Request B belongs to tenant `202`, allowed to view only tenant `202`'s orders.

If the application uses a connection pool, A and B **may sequentially use the same physical connection** to the database. Consequently, a change to schema, role, session variable, or transaction made by A can affect B if that state is retained improperly.

The goal of **managing session information and per-request access context** is to ensure every JDBC operation runs with **the right data, the right permissions, and the right effective scope**, then cleans up resources before serving the next request.

## 2. Distinguishing Three State Scopes

The word "session" easily causes confusion because applications and databases have several distinct lifespans.

| Scope | Who Owns It? | Example Information | When Does It End? |
|---|---|---|---|
| **Request context** | Web/service layer | Authenticated user, authorized tenant, request ID, deadline | When request processing finishes |
| **Logical `Connection` borrow** | JDBC-using code | `Connection`, `PreparedStatement`, query results, state needing restoration | When `Connection.close()` is called or exiting `try-with-resources` |
| **Physical DB session** | JDBC driver, DBMS, and possibly connection pool | Current schema, session variables, SQL roles, session settings | When the physical connection closes; in a pool, may span many borrows |
| **DB transaction** | Application code or transaction manager | Uncommitted changes, locks, and transaction-scoped settings | Upon `commit()` or `rollback()` |

One HTTP request can execute multiple queries or multiple transactions. One logical `Connection` can span a transaction; the underlying physical connection can be reused across many different requests. **There is no default one-to-one relationship among an HTTP request, a JDBC `Connection`, and a physical DBMS session.**

The diagram below depicts two sequential requests sharing one physical connection in a pool:

```text
HTTP request A              CONNECTION POOL                 HTTP request B
  tenant=101                       │                           tenant=202
       │                           │                               │
       ├── getConnection() ───────►│                               │
       │                  Logical Connection A                     │
       │                           │                               │
       ├── SQL for tenant 101 ─────┤──► Physical DB session #1     │
       │                           │                               │
       └── close() ───────────────►│                               │
                                   │   validate / clean up         │
                                   │◄──────── getConnection() ─────┤
                                   │         Logical Connection B  │
                                   ├──► Physical DB session #1 ◄───┤
                                   │           tenant 202          │
                                   │◄──────────── close() ─────────┘
```

**`Connection.close()` on a handle obtained from a pool usually returns the connection to the pool**, rather than necessarily closing the physical DB session. Therefore, closing the handle is mandatory yet insufficient on its own to guarantee all custom session values were cleared.

## 3. Classifying Context Information Before Passing It Into JDBC

Not every piece of request information belongs inside the database session.

| Information | Trusted Source and Usage | Management Recommendation |
|---|---|---|
| **Tenant ID** | Obtained from server-side authentication/authorization, never trusting raw client-declared IDs | Pass as a `PreparedStatement` parameter in query filters; if DB uses RLS, combine with matching RLS policies |
| **User ID / business role** | Authenticated and permission-checked by the server | Enforce in authorization layer; map to DB role/session context only when DB design requires it |
| **Request ID / trace ID** | Generated/normalized by application infrastructure | Record in logs/tracing; may set a **transaction-scoped** session variable if supported by DB |
| **Schema/catalog** | Value resolved from configuration or validated tenant mapping | Prefer qualified SQL or clear routing policies; call `setSchema`/`setCatalog` only when driver supports it |
| **Time zone, locale** | Standardized business configuration | Standardize storage types and time conversion; avoid arbitrarily altering session settings per request |
| **Transaction settings** | Business rules and transaction manager | Set `autoCommit`, isolation/read-only before transaction statements; commit/rollback explicitly |

For example, `tenantId` may appear in the URL `/tenants/202/orders`, yet the application **must authorize the caller's access** to tenant `202` before using that ID to query. `PreparedStatement` itself prevents SQL injection for **input values**, but does not verify whether the caller is authorized for that tenant.

In practice, a `RequestContext` class in the service layer can hold `authorizedTenantId`, `userId`, and `requestId`. The data-access layer should receive only verified and genuinely needed values. Never store a `Connection` inside a request context for use across arbitrary threads or across multiple requests.

## 4. Safe Lifecycle of a Request Using JDBC

A common workflow consists of these steps:

1. **Authenticate and authorize before querying**: establish the caller's identity and which tenant the request may access.
2. **Acquire a connection when needed**: call `DataSource.getConnection()` within the work scope, avoiding holding an idle connection during non-DB processing.
3. **Configure the proper scope**: if transactions or session variables are needed, apply them on the newly borrowed connection **before** SQL statements that depend on that state.
4. **Execute SQL with verified context**: bind parameters via `PreparedStatement`, enforce permissions, and consistently use the same transaction when atomicity is required.
5. **Finalize the transaction**: `commit()` on success, `rollback()` on error; do not rely on `close()` to implicitly make business decisions.
6. **Restore or clear request-specific settings**, per DBMS, driver, pool, and transaction-manager contracts.
7. **Close resources**: close `ResultSet`, `Statement`, and `Connection`, preferring `try-with-resources` so the logical handle returns even if an exception is thrown.

```text
Authenticate request
      │
      ▼
Establish trusted tenant/user/context
      │
      ▼
Borrow Connection → Set needed transaction/context
      │
      ▼
Execute SQL with parameters and proper permissions
      │
      ├── Success ──► commit()   ──┐
      └── Failure ──► rollback() ──┤
                                   ▼
                      Clean up needed state
                                   │
                                   ▼
                        Close / return Connection
```

For simple read-only queries in default auto-commit mode, opening a manual transaction is not always necessary. For multi-statement operations that must succeed or fail together, manage transactions explicitly or use the framework's transaction manager.

## 5. Common DBMS-Independent JDBC Approach: Passing Tenant as an SQL Parameter

Suppose table `orders` has columns `id`, `tenant_id`, and `status`. The authentication layer has established `authorizedTenantId`; the repository uses that value to scope returned data.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    // authorizedTenantId must be verified by the service layer before calling.
    public List<String> findStatuses(long authorizedTenantId) throws SQLException {
        String sql = "SELECT status FROM orders " +
                     "WHERE tenant_id = ? ORDER BY id";
        List<String> statuses = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, authorizedTenantId);

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    statuses.add(rs.getString("status"));
                }
            }
        }

        return statuses;
    }
}
```

Key properties of this code to remember:

- **Data scope is explicit in SQL** via `WHERE tenant_id = ?`; no schema switching or session variable is needed to select the tenant.
- **Each method call acquires and returns its own `Connection`**; no connection is kept in a shared repository field.
- **`PreparedStatement` binds `tenant_id` as a value**, avoiding unsafe SQL string concatenation.
- `try-with-resources` closes the result set, statement, and connection upon completion, even on errors.

This is a query-scoping technique, **not a substitute for security architecture**. Every related read/write query must still enforce the right tenant and permissions; it can be reinforced with database permissions, row-level security (RLS), or an appropriate tenant-isolation architecture. Never treat adding a `WHERE` clause in one isolated API as proof that the entire system isolates tenants.

## 6. When Per-Request DB Session Variables Are Needed: Prefer Transaction Scope

Sometimes the DBMS, audit triggers, or observability systems need to know the request ID, application context, or authenticated role. Some DBMSs provide **session variables** or **transaction-local settings**. They differ significantly:

| Setting Type | Typical Scope | Risk with Connection Pooling |
|---|---|---|
| **Session-scoped setting** | May remain active until the physical DB session ends or is explicitly changed/reset | Subsequent requests may observe stale values if the pool does not clear them |
| **Transaction-scoped setting** | Only within the current transaction; ends at commit/rollback | Limits state carryover to later transactions, when using the proper DBMS mechanism |
| **Query parameter value** | Valid only within the submitted SQL statement | Does not mutate session state; convenient for business data |

When given a choice, prefer passing business data as **SQL parameters**, while auxiliary audit/tracing metadata should use **transaction-scoped settings** if supported by the DBMS. Avoid issuing session-scoped `SET` commands per request without a reliable state-reset mechanism.

### PostgreSQL Example: Setting Request ID Within a Transaction

PostgreSQL supports `set_config(name, value, is_local)`; passing `true` as the third argument scopes the value to **the current transaction**. The example below sets `app.request_id` so operations within the same transaction can look up that context. This is **PostgreSQL-specific syntax**, not generic SQL across all JDBC drivers.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderService {
    private final DataSource dataSource;

    public OrderService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public int markReady(long authorizedTenantId, long orderId,
                         String requestId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false); // Start explicit transaction usage.

            try {
                try (PreparedStatement context = connection.prepareStatement(
                        "SELECT set_config('app.request_id', ?, true)")) {
                    context.setString(1, requestId);
                    try (ResultSet result = context.executeQuery()) {
                        result.next(); // SELECT set_config returns one row.
                    }
                }

                int updated;
                try (PreparedStatement statement = connection.prepareStatement(
                        "UPDATE orders SET status = ? " +
                        "WHERE id = ? AND tenant_id = ?")) {
                    statement.setString(1, "READY");
                    statement.setLong(2, orderId);
                    statement.setLong(3, authorizedTenantId);
                    updated = statement.executeUpdate();
                }

                connection.commit();
                return updated;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        } // Logical Connection is closed/returned to pool.
    }
}
```

Assume table `orders(id, tenant_id, status)` exists, `authorizedTenantId` has been authorized, `requestId` is generated/normalized by the application, and transactions are managed directly here. Once `commit()` or `rollback()` ends the transaction, the value set by `set_config(..., true)` expires according to PostgreSQL rules.

**Limitations to note:** The snippet illustrates manual transaction management. In real systems, a connection pool must enforce policies restoring `autoCommit` and other properties before granting a new borrow. If a framework or transaction manager owns the transaction, use that mechanism to open the transaction and set context; never call `commit()`/`rollback()` directly in a way that breaks framework-managed transactions. Restoring `autoCommit` or session state also depends on the pool's contract.

Depending on design, the database can call `current_setting('app.request_id', true)` to read the request ID inside the transaction (e.g., in an audit trigger). This value serves strictly **designed tracing/coordination**; never treat a session variable writable by application code as proof of identity authentication or an independent security boundary.

## 7. When Context Is a Schema, Catalog, or SQL Role

Another architecture stores each tenant in its own schema or database. The application may then need to select the target schema/catalog or connect to the target database via a trusted mapping.

In JDBC, `Connection.getSchema()`, `setSchema(String)`, `getCatalog()`, and `setCatalog(String)` allow reading/requesting context changes when supported by the driver. However:

- Not every DBMS models catalogs/schemas identically; `setCatalog()` does not necessarily switch to another database.
- Some drivers do not support `setSchema()`; they may throw `SQLFeatureNotSupportedException` or behave specially.
- **Schema, catalog, and role names are identifiers**, so they cannot be passed as `?` placeholders in place of SQL table names. Select them from a trusted mapping/allowlist, never concatenating arbitrary input.
- Changing schema only alters object name resolution per DBMS rules; **it does not automatically grant or restrict permissions**. DB privileges and tenant-isolation policies must still be designed and verified.
- When sharing one pool across multiple schemas, ensure schema/role state is **restored or reset** before the connection is handed out again.

For example, a query `SELECT ... FROM sales.orders` with a schema-qualified name can avoid relying on default schema when the DBMS supports that syntax. In systems with separate databases per tenant, some architectures route requests to a **`DataSource` or pool configured for that specific database** instead of attempting to switch databases on an existing connection.

Specifically in PostgreSQL, `search_path` is also session state affecting table/function name resolution. If changing `search_path` is unavoidable, strictly control which schemas enter the search list and its effective scope. Never treat changing `search_path` as granting access permissions.

## 8. Connections, Transactions, and Threads: Do Not Share Across the Wrong Scope

An HTTP request's information typically flows through controllers, services, and repositories. Using `ThreadLocal` to hold request context appears in some frameworks, yet **`ThreadLocal` is not equivalent to JDBC session state**:

- `ThreadLocal` binds only to a Java thread; an async request can hop threads, and thread pools reuse threads across different requests.
- `Connection` manages access and transaction state. Never share one handle across concurrent tasks.
- A repository call opening a fresh `Connection` may receive a different physical connection from the previous call. If multiple operations must share a transaction, manage them on **the same transaction context** per framework contract or pass/hold the same `Connection` within the operation scope.
- A `Connection` that has been `close()`d is no longer valid for the current request, even though the underlying physical connection may remain alive in the pool.

Conceptually wrong example:

```java
// Do not do this: a Connection shared across requests.
class UnsafeRepository {
    private Connection sharedConnection;
    // Multiple threads/requests could concurrently change schema and transaction on this handle.
}
```

Keep the configured `DataSource` as the shared component, while borrowing `Connection` strictly for the scope of work. For framework-managed transactions, use the framework's repository and transaction APIs so all queries in the same transaction bind to the proper connection.

## 9. Handling Errors, Timeouts, and Request Cancellation

Context management must still function when a request fails mid-flight:

| Scenario | Potential Consequence | Resolution |
|---|---|---|
| SQL query throws `SQLException` | Transaction may need rollback; connection may no longer be valid | Rollback if managing the transaction; preserve root cause and close resources |
| Client disconnects or request expires | DB work may still be executing | Apply appropriate timeouts, framework/driver cancellation, and always return the connection when done |
| Pool has no idle connections | Request may wait and eventually timeout | Measure wait counts, inspect leaks, long transactions, and pool settings |
| Resetting session state fails | Next borrow may see wrong state | Mark/evict the connection per pool policy; never re-issue an uncleaned resource |
| DB communication lost during `commit()` | Uncertain whether the transaction committed | Never blindly retry writes; require idempotency and business-state reconciliation |

`Statement.setQueryTimeout(int)` requests bounding statement execution duration; `Connection.setNetworkTimeout(...)` affects certain network operations and depends on driver support. They **do not automatically terminate the whole request**, do not replace application-level deadlines, and do not guarantee instant cancellation on the server.

When transactions are involved, identify which layer owns each timeout (request, pool acquisition, transaction, statement, network) and how rollback is handled. Avoid holding a connection while waiting on external API calls or running long CPU computations if that work does not need DB resources.

## 10. Observing and Testing Context Leakage Across Requests

Useful metrics when operating a connection pool include **active borrowed connections**, **idle connections**, **borrow wait time**, **connection hold duration**, **timeouts**, and **broken connection counts**. These can be correlated with request IDs in application logs to pinpoint transactions or requests holding connections too long.

However, never output passwords, tokens, SQL containing sensitive data, or full session contexts into logs. Request IDs for log correlation should be generated/normalized by the server, avoiding blind trust in arbitrary client-sent strings.

An essential integration test for multi-tenant systems:

1. Configure a small pool, such as max one physical connection, to increase the chance of reusing the same DB session across two sequential borrows.
2. In request A, use tenant `101`, set request context or a test schema, execute a query, and finish the work.
3. In request B, use tenant `202`, borrow next, and verify B sees only its authorized data; confirm it does not inherit context meant only for A.
4. Repeat the test when request A fails and rolls back, when timing out, and when the pool must evict a broken connection.
5. If using DBMS-specific session settings, directly inspect that parameter per DBMS conventions after the transaction ends and during the new borrow.

The expected outcome is **no A-specific information affects B**. Do not test solely on a developer machine with a single request: context leakage bugs typically surface only when physical connections are reused or requests interleave.

## 11. Common Misconceptions

| Misconception | Why Is It Dangerous? | Correct Approach |
|---|---|---|
| "Every HTTP request always gets a brand-new physical DB session." | Pools can reuse old sessions carrying session state | Distinguish request context, logical borrow, transaction, and physical session |
| "`close()` always clears all database `SET` settings." | Many DBMS-specific session settings can persist | Use transaction scope or verified resets |
| "A Tenant ID in the URL is an authorized tenant." | Clients can tamper with IDs to access other tenants' data | Authenticate and authorize before passing IDs to JDBC |
| "`PreparedStatement` guarantees authorization." | It binds values; it does not enforce access control | Enforce authorization in the application layer and/or DBMS |
| "Session variables can serve as proof an identity was authenticated." | Session variables can be mutated by any code owning the connection | Design proper authentication, DB permissions/RLS, and trusted context sources |
| "Calling `setSchema()` alone isolates tenants." | Schema does not replace access privileges and still risks pool leaks | Verify mapping, permissions, and reset policies |
| "`ThreadLocal` automatically propagates to all async tasks." | Requests can switch threads or threads get reused | Propagate context per framework contract, clean up on exit |
| "If write SQL hits a connection error, just resend immediately." | The statement/transaction may already have executed on the DB | Use idempotency, reconciliation, and conditional retries |

## 12. Synthesis Scenario

A rental application stores bookings for multiple tenants in a shared table `bookings(booking_id, tenant_id, status)`. Request A is authenticated for tenant `10`, and request B for tenant `20`. Both requests run sequentially and the pool has one physical connection.

**Question 1:** Can B reuse the DB session that A just used?

**Yes.** Each request receives a different logical `Connection` handle, yet the pool can hand out the same physical connection again.

**Question 2:** If A sets session variable `app.tenant_id = '10'` using a session-scoped setting and returns the connection without resetting, what issue could B face?

**Context leakage risk.** If B or DB access policies rely on that value, B may be processed under the stale context. B must re-establish the appropriate context via a verified mechanism, or the system should use transaction-scoped settings that expire automatically when the transaction ends.

**Question 3:** What is the DBMS-independent option to scope queries by tenant?

After authorizing access, pass `authorizedTenantId` into `PreparedStatement` and consistently filter with `WHERE tenant_id = ?`; simultaneously design necessary DB-side protections so missing the filter on another access path cannot leak data.

**Key takeaway:** In JDBC, access context must come from an authenticated request and be applied within **the appropriate unit-of-work/transaction scope**. A logical `Connection` can return to the pool while the physical DB session persists. Therefore, binding parameters properly, ending transactions, closing connections, and controlling leftover session state are tightly coupled parts of safe connection management.
