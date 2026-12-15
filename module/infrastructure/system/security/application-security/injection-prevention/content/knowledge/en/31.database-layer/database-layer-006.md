# Connection pool identity: identity and permission boundaries of database connections

## 1. What is connection pool identity?

**Connection pool identity** addresses how to determine the **security identity, privileges, and session state** of a database connection (DB connection) when that connection is **reused** across multiple requests, accounts, or tenants. In systems using a connection pool, the fact that a user has logged into the application **does not mean** each DB query executes under that user's own DB account.

For example, an API with users A and B:

```text
User A HTTP request ── principal A ──┐
                                     ├── application ── shared pool ── DB login app_runtime
User B HTTP request ── principal B ──┘
```

Usually both requests borrow **physical connections opened under a single service account**, such as `app_runtime`. The DB sees only the `app_runtime` login unless the application intentionally uses a context/role switching mechanism. If the application sets session variables, switches roles, selects a schema, or disables a policy for request A and then **returns the connection to the pool without restoring state**, request B may inherit A's state.

In the **Injection Prevention** module, connection identity directly determines **which privileges an injection flaw can exploit**. Prepared statements prevent data from becoming SQL syntax; **DB account least privilege** caps impact if a bug remains elsewhere. However, a pool reusing context improperly can create **cross-tenant data exposure** even when every query is parameterized.

### Learning objectives

After this lesson, the learner can:

1. Distinguish **authenticated application principal**, **database login/current role**, and **request/transaction-local tenant context**.
2. Explain why pooled connections retain certain **session state** across borrows, and the risks when that state affects queries or privileges.
3. Design **least-privilege database identities** separating runtime, migrations, read-only, admin, and batch jobs.
4. Use **transaction-scoped context** in PostgreSQL with clear limits, alongside RLS and object authorization.
5. Identify checkpoints for **PgBouncer**, MySQL, SQL Server, and ORM/driver pools.
6. Write safe code for **borrow → begin transaction → establish context → query → commit/rollback → release**.
7. Test that returning connections leaks neither tenant nor role, including across errors, timeouts, cancellations, and concurrency.
8. Evaluate **SQL injection blast radius** by actual DB privileges, rather than inferring from application roles.

## 2. Three identities that must not be conflated

| Identity/context | Typical source of trust | Rights and responsibilities |
| --- | --- | --- |
| **Application principal** | Authentication middleware verifying session/JWT/mTLS | Which user or workload is calling the API; which actions are permitted |
| **Database login / role** | Credential/TLS identity used to open the physical connection | Which DB operations are allowed at login/role level; resources a SQL injection could reach |
| **Request/transaction context** | App-created from verified principal with exact lifetime | Tenant ID, actor ID, audit context, RLS/session vars, or active query scope |

Example:

```text
Application principal: user-42 @ tenant-blue, role=editor
Database login:        app_runtime
Current DB role:       app_runtime (unless SET ROLE)
Transaction context:   app.tenant_id = tenant-blue
SQL authorization:     effective privileges of app_runtime + DB policies
```

**A `tenantId` value in a request body or HTTP header is not automatically a trusted identity.** It is accepted only after the application binds it to the principal and verifies tenant access rights. Using that value directly as RLS context without verification can grant access to another tenant's data.

### Questions to answer for every DB connection

1. **Who opened the connection?** Which account, credential, endpoint, and TLS policy?
2. **Who is using it?** Which request/worker/transaction borrowed the connection, and can it be shared concurrently?
3. **What is the current state?** Role, schema/search path, session settings, transaction, temporary tables, prepared statements, locks.
4. **What happens on return to the pool?** Commit/rollback, reset, close/discard, or reuse with prior state?
5. **If SQL injection occurs** in a statement, what does the DB actually permit the account to do?

These are **two parallel problems**: protecting identity/tenant context across the pool lifecycle, and bounding the service account's DB authority.

## 3. Threat model: source → connection → query → data

```mermaid
flowchart TD
    U["Client / webhook / queue: untrusted input"] --> A["Authentication + tenant authorization"]
    A --> B["Server-determined request context"]
    B --> P["Pool: borrow connection via service account"]
    P --> T["Begin transaction + scoped context"]
    T --> Q["Parameterized query / ORM"]
    Q --> R["Database privileges + row-level policy"]
    R --> D["Only authorized data/side effects"]
    T --> Z["Proper Commit / rollback branch"]
    Z --> L["Release; leave no leaked session identity"]
    U -.-> X["Never use raw tenantId/role as authority"]
    P -.-> Y["Never use DBA account for runtime"]
```

### Common adversaries and failure sources

- A client sends a forged `tenantId` or `role`; the app uses it as DB context.
- An endpoint still has SQL injection; the pooled DB account has overly broad `CREATE`/`ALTER`/`DROP` privileges.
- Tenant A's worker sets a session variable, and tenant B's request borrows the same physical connection.
- An exception exits a handler before `ROLLBACK`, returning a connection with an uncleaned transaction.
- A framework or pooler switches to a different backend connection after each statement, while code assumes session context remains.
- A migration/admin job and the runtime API share credentials or pools, giving normal requests excessive privileges.
- Connection failover/reconnect establishes a fresh session while the application assumes prior state persists.

### Evidence needed before calling something a vulnerability

Seeing the same DB username across multiple requests is a **standard design**, not automatically a vulnerability. A vulnerability arises when the account holds **excessive privileges**, an unauthorized request reads/modifies data, or session/role/tenant state is misapplied. Inspect **actual DB state and effective privileges**, rather than concluding from the account name alone.

## 4. How connection pools work and why identity persists

Physical DB connections incur network, TLS, authentication, and database memory/worker overhead. A **connection pool** keeps a set of connections ready to borrow, avoiding repeated creation costs.

```text
Request 1  → borrow conn#7 → SQL → release conn#7
Request 2  → borrow conn#3 → SQL → release conn#3
Request 3  → borrow conn#7 → SQL → release conn#7
```

**Release** usually only returns the logical handle to the pool; it **does not necessarily close the TCP connection or DB session**. Certain DB session state may persist depending on driver/pool and prior operations.

| State that may persist | Meaning | Risk if reused improperly |
| --- | --- | --- |
| Current role/authorization context | Active SQL role | Subsequent request gets wrong privileges |
| Session variables/custom settings | Tenant, actor, application tags | RLS or auditing uses wrong identity |
| Search path/current schema | How unqualified object names resolve | Queries unintended tables/functions |
| Session-level temporary tables | Temporary session data/objects | Data or resource mixing |
| Session advisory locks | Locks persisting outside transactions if unreleased | Deadlocks or resource starvation |
| Prepared statements and server-side handles | In-session statement state | Errors when pooler switches connections; policy check needed |
| Open transaction | Snapshot, locks, transaction-local context | Affects next request, holds connection |
| Session-level isolation/read-only settings | Read/write mode and isolation level | Unexpected results or operation rights |

**Never assume every pool fully resets all state** or that all DBs share identical reset semantics. Drivers/pools typically clear common JDBC/connection properties, yet session variables, user-defined state, temporary objects, and custom role changes must be verified in the exact runtime environment.

## 5. Session scope, transaction scope, and statement scope

A value "for request A" has a different lifetime from the physical connection:

```text
DB session:       [────────────── connection #7 ───────────────]
Transaction A:    [ BEGIN ... COMMIT ]
Transaction B:                         [ BEGIN ... ROLLBACK ]
Request A:        [────── A ──────]
Request B:                            [──── B ────]
```

If `SET` alters **session state** on connection #7, request B can inherit it unless the session is reset. If context is set strictly at **transaction scope** and the transaction ends properly, it generally does not survive into the next transaction.

| Scope | PostgreSQL example | Notes |
| --- | --- | --- |
| Statement | Query parameter `WHERE tenant_id = $1` | Explicit per statement, yet must be applied consistently on every query |
| Transaction | `SET LOCAL` or `set_config(name, value, true)` in a transaction | Must ensure queries share the transaction/connection and always terminate |
| Session | `SET app.tenant_id = ...` / `SET ROLE ...` | Can persist across requests; requires verified reset/discard |
| Pool/process | DSN credentials, pool factory, default role | Must isolate workloads with different trust boundaries |

**Choose transaction-scoped context** when passing tenant/actor to RLS/audits across multiple queries in one business transaction, provided the DB/driver/pooler supports it. Never use `SET LOCAL` as a "whole-request flag" when a request spans multiple transactions or runs statements outside a transaction.

## 6. Classic mistake: SET session variable then return connection

A multi-tenant API uses PostgreSQL Row Level Security (RLS) with session variable `app.tenant_id`. Lifetime-unsafe code might run:

```sql
-- Illustrates anti-pattern only; never run in a shared pool:
SET app.tenant_id = 'tenant-a';
SELECT id, total_amount FROM orders;
-- No RESET, and connection returns to the pool.
```

When tenant B borrows that physical connection next, if RLS relies on `current_setting('app.tenant_id', true)` and the app **forgets to set context** on one branch, the DB may read **`tenant-a`**.

### Why "always SET before querying" is not enough

- A new code path or raw query omits setting context.
- An exception/cancellation fires after `SET` and before `RESET`.
- Context is set on connection A, yet an ORM query runs on connection B.
- A pooler switches backend sessions between statements.
- A nested service calls the DB outside the transaction and gets another connection.

**Stronger approach:** transaction-scoped context with mandatory lifecycle management, guards on missing context, and independent business/object authorization. RLS does not replace verifying the caller is authorized for the tenant via authentication context.

## 7. Least privilege: how much does the connection-opening account matter?

A SQL injection in a query lets an attacker control SQL syntax **when a sink is improperly parameterized**; allowed actions are typically bounded by **the DB account running the query** and enforced DB policies. If the web API logs in as superuser/DB owner or an account with broad DDL privileges, the potential impact is much larger.

### Grouping accounts by function

| Identity | Necessary privileges | Privileges to avoid |
| --- | --- | --- |
| `api_runtime` | Only required `SELECT/INSERT/UPDATE/DELETE` on specific schemas/objects | Superuser, schema owner, `CREATE ROLE`, unnecessary `ALTER`/`DROP` |
| `report_reader` | Read-only on approved views/tables | Writes, out-of-scope PII read rights |
| `worker_runtime` | Specific batch operations, with quotas | Excessive access to schemas/system catalogs |
| `migration_runner` | Controlled DDL during deployment | Never use as runtime connection |
| `db_admin` / break-glass | Approved admin with audit and time bounds | Never store credentials in web applications |
| `tenant_admin` in app | Business permissions verified by backend | Never treat app role as DB superuser |

**Principle:** each service holds minimal DB rights to complete its task, and runtime/migration credentials remain separate. A service performing sharply different tasks can use **multiple pools with distinct credentials**, yet must never choose pools via raw client parameters for "authorization".

### Column, function, schema, and extension privileges also matter

Do not inspect table rights alone: stored procedures/functions, `EXECUTE` rights, views, schema creation, ownership, extensions, foreign data wrappers, and DB-specific file/network access can widen impact. Runtime roles must also be audited for **indirect privileges** and schema default privileges.

**Beware of SECURITY DEFINER / definer rights**: routines executing under owner/definer privileges can amplify SQL injection if they take unparameterized dynamic SQL or unvalidated inputs. Separately audit search paths and privileges of such functions.

## 8. PostgreSQL: inspecting database login, current role, and session context

PostgreSQL distinguishes several identity concepts. An inspection query on a connection:

```sql
SELECT
    session_user AS login_identity,
    current_user AS effective_role,
    current_role AS current_role_name,
    current_database() AS database_name,
    current_schema() AS schema_name;
```

Normally, `session_user` is the identity used to establish the session; `current_user` is the effective role for privilege checks, which can change via `SET ROLE` or routine context. `current_role` is synonymous with `current_user` in PostgreSQL. **Never infer the app principal from `current_user`** when all API requests share one DB account.

### States worth observing

```sql
SHOW search_path;
SHOW transaction_isolation;
SHOW default_transaction_read_only;
SELECT current_setting('app.tenant_id', true) AS tenant_context;
```

`current_setting(name, true)` inspects a custom setting without throwing an error when unset. With custom GUCs, certain reset scenarios can yield an empty string; thus policies **must not treat an empty string as a valid tenant**.

### SET ROLE requires its own privileges and lifecycle

```sql
-- Illustrative example of role switching in a permitted session.
SET ROLE reporting_reader;
SELECT current_user;
RESET ROLE;
```

Whether `SET ROLE` succeeds depends on membership/privileges and PostgreSQL version. On a pooled connection, if the app calls session-scoped `SET ROLE` without resetting, the next request can run under a different role. **Never treat "app user logged out" as equivalent to `RESET ROLE`**.

Avoid dynamically switching roles from client input. An easier-to-audit pattern is **separate pools per workload**: runtime API uses only its needed role, reporting jobs use a dedicated read-only role, and migrations use distinct credentials outside the runtime pool.

## 9. PostgreSQL Row Level Security (RLS) and tenant context

**Row Level Security** lets PostgreSQL restrict rows a role can view or modify using `USING` and `WITH CHECK` policies. In multi-tenant apps, RLS typically acts as a **defense in depth** layer complementing application authorization.

### Conceptual schema example

```sql
-- Run DDL under a separate migration/owner role,
-- NOT under the API runtime account.
CREATE SCHEMA IF NOT EXISTS app;

CREATE TABLE app.orders (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    amount_cents bigint NOT NULL CHECK (amount_cents >= 0)
);

ALTER TABLE app.orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.orders FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_orders_policy ON app.orders
    FOR ALL
    TO app_runtime
    USING (
        tenant_id =
        NULLIF(current_setting('app.tenant_id', true), '')::uuid
    )
    WITH CHECK (
        tenant_id =
        NULLIF(current_setting('app.tenant_id', true), '')::uuid
    );

GRANT USAGE ON SCHEMA app TO app_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE
    ON app.orders TO app_runtime;
```

**Example assumptions:** role `app_runtime` was created administratively and is **not** the table owner, superuser, or a `BYPASSRLS` role; the schema/table belong to a separate trusted owner. `FORCE ROW LEVEL SECURITY` subjects an ordinary owner to RLS where applicable, yet does not override superuser/`BYPASSRLS` privileges. This SQL illustrates policy only and does not replace checking column-level privileges, trigger/function behavior, or permissions on related objects.

### When tenant context is missing

If `app.tenant_id` is unset or an empty string, the comparison evaluates as non-true, so no rows match the policy. For non-UUID content, casting raises an error; **never fall back to a query exempt from RLS**. Fail-closed behavior must be tested with missing, empty, and malformed contexts.

### USING and WITH CHECK serve different roles

| Clause | Scope of meaning |
| --- | --- |
| `USING` | Existing rows the operation may view or target under the policy |
| `WITH CHECK` | New row values permitted after `INSERT` or `UPDATE` |

Restricting readable rows without checking row values **after update** can leave tenant/owner transfers unprotected. PostgreSQL policy syntax and default `WITH CHECK` rules vary by policy type; write them explicitly and test both `INSERT` and `UPDATE` to avoid misunderstandings.

### RLS does not replace authentication and tenant authorization

An API receiving:

```json
{"tenantId": "tenant-b"}
```

and placing that value directly into `app.tenant_id` can open tenant B's data if permissions are unchecked. The DB cannot inherently tell who the HTTP user is when all SQL runs as `app_runtime`. **Context must originate from an authenticated principal and backend-verified tenant membership policy**, never unchecked from request body/path.

## 10. Critical limitation: a custom PostgreSQL GUC is not an unforgeable identity

A setting like `app.tenant_id` is great for passing **application-determined context** to RLS. Yet a custom application setting **is not unforgeable proof at the DB level**.

If the application still has a SQL injection allowing arbitrary SQL execution under `app_runtime`, an attacker can attempt to **change the GUC within the same transaction/session**, depending on privileges and injection vector. That can undermine guarantees provided by a policy trusting the GUC alone.

### Layering defenses

1. **Block SQL injection at sinks:** parameterized statements, structured query builders, and allowlisted SQL identifiers.
2. **Verify app tenant context:** derive tenant from principal/authorization, not arbitrary JSON.
3. **Per-transaction RLS:** reduce fallout from queries accidentally missing `tenant_id`.
4. **Minimal DB runtime role:** not owner/superuser, no `BYPASSRLS`, and no DDL privileges.
5. **When stronger DB-side identity is needed:** consider per-principal/tenant DB roles/credentials or a trusted DB-side mechanism genuinely authenticating identity; evaluate how it interacts with pooling, proxies, and spoofing risks.
6. **Test assumptions:** if an arbitrary SQL statement runs as `app_runtime`, can it change `app.tenant_id`? If yes, document clearly that this is not a boundary against arbitrary SQLi.

**Distinction:** GUC-based RLS is a strong defense against **omitting tenant predicates in app-generated SQL** when context is properly set; it **does not guarantee** someone who can already run arbitrary SQL under the same DB role cannot alter that setting.

### Do not invent a "signed tenant context" and assume it is safe

If a design plans to pass a signed token into the DB for verification, evaluate where the DB function verifies the signature, who holds the key, whether the function is `SECURITY DEFINER`, whether the policy can be bypassed by other SQL, and how replay/expiration are handled. Never simply add an `app.is_admin=true` variable just because it sounds like "security context".

## 11. Transaction-local context with SET LOCAL and set_config

PostgreSQL supports changing settings scoped to the **current transaction** using `SET LOCAL` or `set_config(name, value, true)`.

```sql
BEGIN;
SELECT set_config(
    'app.tenant_id',
    '11111111-1111-4111-8111-111111111111',
    true
);

SELECT id, amount_cents FROM app.orders ORDER BY id;
COMMIT;
```

The third argument `true` to `set_config` means **local to the current transaction**. When the transaction ends cleanly, the local setting should not bleed into the next request's transaction.

### Why use `set_config`?

The setting name is a code-owned literal, while the tenant ID is passed **as a parameter**:

```sql
SELECT set_config('app.tenant_id', $1, true);
```

This makes parameterizing **the tenant value** cleaner than concatenating strings into `SET LOCAL app.tenant_id = '...'`. Never concatenate raw tenant IDs into SQL source, even when the value looks like a UUID.

### Invariants that must hold in code

- `BEGIN` actually starts a transaction on **the exact connection** executing the queries.
- `set_config(..., true)` runs **inside** the transaction and before policy-protected queries.
- Every related query uses the **same transaction handle**, never a global pool query call.
- Every success/error/cancel path executes **COMMIT or ROLLBACK** before release.
- On disconnect/failed rollback, **never reuse** a connection in an uncertain state.
- If a request spans multiple transactions, set context **for every transaction**.

A `SET LOCAL` run outside an application-controlled transaction **does not** establish reliable request-scoped identity. Understand exact lifecycles under autocommit or transaction pooling.

## 12. Node.js with pg Pool: one client, one transaction, one context

Example using `pg` (node-postgres). The function accepts an **authenticated `principal`** containing a service-verified tenant ID. Never call it with an arbitrary `tenantId` from a request body.

```js
import { Pool } from "pg";

const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
  max: 10,
});

async function loadTenantOrder(principal, orderId) {
  if (!principal?.tenantId || !principal?.userId) {
    throw new Error("AUTH_REQUIRED");
  }
  // validateUuid/isAuthorizedTenant are tested application functions.
  if (!validateUuid(principal.tenantId) ||
      !validateUuid(orderId) ||
      !isAuthorizedTenant(principal, principal.tenantId)) {
    throw new Error("INVALID_OR_UNAUTHORIZED_CONTEXT");
  }

  const client = await pool.connect();
  let txStarted = false;
  let releaseAsBroken = false;
  try {
    await client.query("BEGIN");
    txStarted = true;

    await client.query(
      "SELECT set_config('app.tenant_id', $1, true)",
      [principal.tenantId]
    );

    const result = await client.query(
      "SELECT id, tenant_id, amount_cents " +
      "FROM app.orders WHERE id = $1 AND tenant_id = $2",
      [orderId, principal.tenantId]
    );

    await client.query("COMMIT");
    txStarted = false;
    return result.rows;
  } catch (error) {
    if (txStarted) {
      try {
        await client.query("ROLLBACK");
        txStarted = false;
      } catch {
        releaseAsBroken = true;
      }
    }
    throw error;
  } finally {
    // pg Pool can discard the connection when passed an Error on release.
    client.release(releaseAsBroken
      ? new Error("ROLLBACK_FAILED")
      : undefined);
  }
}
```

**Significance of the example:** `client.query` is used throughout from `BEGIN` to `COMMIT`/`ROLLBACK`. A very common mistake is calling `pool.query(...)` inside a transaction block, because the pool may draw **a different connection** lacking that tenant context.

This is illustrative code; `validateUuid` and `isAuthorizedTenant` must be backed by real validation/authorization. Production also requires error mapping, deadlines, logging, transaction isolation, and DB availability policies. If `BEGIN` itself fails due to a broken connection, the driver/pool must monitor and discard dead connections; do not rely on this snippet instead of driver documentation.

### Anti-pattern: BEGIN on client, SELECT on pool

```js
const client = await pool.connect();
await client.query("BEGIN");
await client.query(
  "SELECT set_config('app.tenant_id', $1, true)",
  [trustedTenantId]
);

// Wrong: may execute on a different physical connection.
const result = await pool.query("SELECT * FROM app.orders");
```

During review, trace the **connection/transaction handle** passed through services/repositories, rather than merely checking if `BEGIN` appears in code. Avoid global transaction contexts that concurrent requests could overwrite.

## 13. Java/Spring + HikariCP: transaction-bound JDBC connection

In many Spring Boot services, HikariCP manages physical connections while `@Transactional` and the transaction manager bind a transaction to the execution context. When properly sharing **one DataSource and transaction manager**, `JdbcTemplate` participates in the connection bound to the active transaction.

### Spring service example

```java
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderQueryService {
    private final JdbcTemplate jdbc;
    private final TenantAccessPolicy tenantPolicy;

    public OrderQueryService(JdbcTemplate jdbc, TenantAccessPolicy tenantPolicy) {
        this.jdbc = jdbc;
        this.tenantPolicy = tenantPolicy;
    }

    @Transactional(readOnly = true)
    public List<OrderView> loadOrders(AppPrincipal principal, UUID tenantId) {
        // Policy must rely on the authenticated principal.
        tenantPolicy.requireMembership(principal, tenantId);

        // Query runs inside the transaction on the Spring-managed connection.
        jdbc.queryForObject(
            "SELECT set_config('app.tenant_id', ?, true)",
            String.class,
            tenantId.toString()
        );

        return jdbc.query(
            "SELECT id, amount_cents " +
            "FROM app.orders WHERE tenant_id = ? ORDER BY id",
            (rs, rowNumber) -> new OrderView(
                rs.getObject("id", UUID.class),
                rs.getLong("amount_cents")
            ),
            tenantId
        );
    }
}
```

`AppPrincipal`, `TenantAccessPolicy`, and `OrderView` are application classes; the example shows **combining authentication/authorization, Spring transactions, and JDBC parameter binding**. `tenantPolicy.requireMembership` must verify rights without improperly depending on an unset RLS context; in a real system, the policy's own transaction/data access design also needs review.

### `@Transactional` traps

- **Self-invocation/proxy:** if a method on the same object calls another `@Transactional` method directly via standard proxy-based AOP, the transaction annotation may not take effect.
- **Multiple DataSources:** a repository using another DataSource may not participate in the transaction/connection holding the context.
- **Async/reactive:** thread-bound context does not automatically propagate across every async path; reactive transaction management uses separate mechanisms.
- **Exceptions:** Spring rollback rules depend on exception type and config; if a service swallows an exception and commits, transaction-local context clears yet business side effects can corrupt.
- **Outer transactions:** a method running inside an outer transaction might have already queried before tenant context was set; set context **before any RLS-protected query**.
- **Read-only flag:** `@Transactional(readOnly=true)` is not authorization and does not guarantee all database writes are blocked if driver/DB configuration does not enforce it as expected.

### HikariCP reset is not a tenant security policy

Connection pools may reset certain connection properties on return, such as autocommit/read-only/isolation depending on implementation. Never **assume HikariCP automatically RESETs every custom PostgreSQL GUC or role** set via raw SQL. Session state must have **explicit lifetimes** (transaction-local) and integration tests under the real configuration.

## 14. Python/psycopg 3: transaction context with pool

The `psycopg_pool` library in the psycopg 3 ecosystem manages connections. Example illustrating a connection and transaction context:

```python
import os
from uuid import UUID
from psycopg_pool import ConnectionPool

pool = ConnectionPool(
    conninfo=os.environ["DATABASE_URL"],
    min_size=1,
    max_size=10,
)

def load_order(principal, order_id: str):
    # validate_access is server policy, never taking tenant directly from JSON.
    tenant_id = UUID(str(principal.tenant_id))
    order_uuid = UUID(order_id)
    validate_access(principal, tenant_id, "orders:read")

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute(
                "SELECT set_config('app.tenant_id', %s, true)",
                (str(tenant_id),),
            )
            cursor = conn.execute(
                "SELECT id, amount_cents FROM app.orders "
                "WHERE id = %s AND tenant_id = %s",
                (order_uuid, tenant_id),
            )
            return cursor.fetchall()
```

`validate_access` is an application-defined authorization function. `conn.transaction()` handles commit/rollback for the block per library behavior, while `pool.connection()` manages borrow/return. Verify exact code and contracts against the psycopg 3/`psycopg_pool` version in use.

### Things never to forget

- Context must be set **before sensitive queries** in the transaction.
- Never call `pool.connection()` a second time from a helper to run a query needing the same RLS context.
- If a request spans two transactions, set context **both times**.
- Never use session-scoped `SET app.tenant_id` as a "faster" substitute.
- When a transaction is canceled or a connection errors, avoid retrying with contextless SQL.
- If using SQLAlchemy, Django ORM, or another library, understand its **actual transactions and connections** rather than copying psycopg patterns verbatim into an ORM.

### SQLAlchemy: do not confuse Session with a global tenant

SQLAlchemy's `Session` manages transactions and DB connections along a lifecycle; never share a mutable global Session across concurrent requests. If setting a tenant GUC, use reviewed transaction lifecycle/events and query on the exact connection participating in the transaction, using server-side principal context. Verify connection checkout, nested transactions, savepoints, and engine pooling on the real version.

## 15. Go database/sql: `*sql.DB` is a pool, `*sql.Tx` is a transaction

In Go, `*sql.DB` represents a **database handle backed by a connection pool**, not a single pinned physical connection. `db.QueryContext` and `db.ExecContext` may draw different connections, providing no guarantee that state set in one persists to the next.

When running multiple statements in **one transaction**, use `*sql.Tx`:

```go
package data

import (
    "context"
    "database/sql"
    "errors"
)

type Order struct {
    ID          string
    AmountCents int64
}

func ReadOrder(
    ctx context.Context,
    db *sql.DB,
    tenantID string,
    orderID string,
) (Order, error) {
    // Caller already authenticated principal and verified tenant membership.
    if !isValidUUID(tenantID) || !isValidUUID(orderID) {
        return Order{}, errors.New("INVALID_CONTEXT")
    }

    tx, err := db.BeginTx(ctx, nil)
    if err != nil {
        return Order{}, err
    }
    defer tx.Rollback() // No-op/error after successful Commit.

    if _, err := tx.ExecContext(
        ctx,
        "SELECT set_config('app.tenant_id', $1, true)",
        tenantID,
    ); err != nil {
        return Order{}, err
    }

    var order Order
    err = tx.QueryRowContext(
        ctx,
        "SELECT id, amount_cents FROM app.orders "+
            "WHERE id = $1 AND tenant_id = $2",
        orderID, tenantID,
    ).Scan(&order.ID, &order.AmountCents)
    if err != nil {
        return Order{}, err
    }

    if err := tx.Commit(); err != nil {
        return Order{}, err
    }
    return order, nil
}
```

`isValidUUID` validates syntax only; **tenant authorization must already have been performed** via the principal at the service layer, not just UUID grammar. `defer tx.Rollback()` is the standard `database/sql` cleanup pattern; after commit, rollback returns `sql.ErrTxDone` which can normally be ignored, yet **never reuse `tx` after an error**.

### Anti-pattern: SET via db, query via db

```go
// Wrong: 2 db.Exec/db.Query calls can pick 2 different physical connections.
db.ExecContext(ctx, "SELECT set_config('app.tenant_id', $1, false)", tenantID)
db.QueryContext(ctx, "SELECT * FROM app.orders")
```

The third argument `false` to `set_config` also places the setting in **session scope**, creating leakage risks on connection reuse. Choose `*sql.Tx` and `true` inside an open transaction, and verify all repository methods use that exact `tx`.

## 16. PgBouncer: session pooling, transaction pooling, and statement pooling

PgBouncer is a popular pooler/proxy sitting between PostgreSQL clients and backend DB sessions. Using PgBouncer alongside an application-side pool creates **two pooling layers**. They do not guarantee the same physical PostgreSQL backend for every command, depending on **pooling mode**.

| Pooling mode | Binding between client and server backend | Implications for identity/session state |
| --- | --- | --- |
| **Session pooling** | Backend pinned for the client session's duration | Session state can persist during that time; verify reset/discard on return |
| **Transaction pooling** | Backend pinned for the duration of a transaction | Do not rely on session state between transactions; transaction-local context fits better |
| **Statement pooling** | Backend pinned per statement | Multi-statement transactions are unsupported here; do not use BEGIN + SET LOCAL + SELECT assuming transaction binding |

### Transaction pooling flow example

```text
App connection A ── BEGIN ── set_config(..., true) ── SELECT ── COMMIT
                          ↳ pinned by PgBouncer to same backend for transaction

App connection B ── BEGIN ── set_config(..., true) ── SELECT ── COMMIT
                          ↳ may reuse prior backend; old context must be gone
```

A **transaction-scoped RLS context** fits transaction pooling provided all statements truly run in the same transaction and policies do not depend on inter-transaction session state.

### Do not rely on session initialization regardless of pooling mode

An app might run `SET app.tenant_id = ...` upon opening a connection. Under PgBouncer transaction pooling, a "client connection" does not map 1:1 to a fixed PostgreSQL backend session; session settings are not guaranteed to exist as expected in each transaction.

### Prepared statements and session-bound features

Server-side prepared statements, cursors, temporary tables, advisory locks, and session-dependent features have varying support/limits depending on PgBouncer version/config. **Never claim transaction pooling always forbids or always supports prepared statements uniformly**; verify version, `max_prepared_statements` if available, and driver behavior.

### Test the real topology

When moving from direct PostgreSQL to PgBouncer, rerun integration tests for:

- Connection/transaction lifetimes.
- RLS tenant context and session cleanup.
- Prepared statements/cursors.
- Driver auto-commit and ORM connection management.
- Reconnects, failovers, timeouts, and transaction aborts.

Topology differences can make a unit test asserting "SET and SELECT on the same connection object" **insufficient to prove** they hit the same backend when a pooler runs in transaction/statement mode.

## 17. MySQL/MariaDB: connection identity and session variables

MySQL has its own account authentication/authorization mechanisms and **session-scoped** values. Across JDBC, SQLAlchemy, Node.js, or other drivers, session variables and role/state can affect identity/routing.

### Two identity functions easily misunderstood

```sql
SELECT USER() AS connection_user,
       CURRENT_USER() AS privilege_identity,
       DATABASE() AS current_database;
```

In MySQL, `USER()` reflects the user/host reported by the client on connect, whereas `CURRENT_USER()` identifies the account used by the server for privilege checks. Inside routines with **DEFINER** context, results can differ. **Never use these functions to identify HTTP users** when the application shares a single DB account.

### Session user variables are not unforgeable tenant identities

```sql
-- Illustrates session state, not an RLS policy.
SET @app_tenant_id = 'tenant-a';
SELECT @app_tenant_id;
```

Variable `@app_tenant_id` binds to the MySQL session. If a connection returns to the pool without resetting state, another request can see the old value. Furthermore, **user variables can be set by SQL executed by the same account**, so never treat them as authorization proof against SQL injection.

MySQL/MariaDB **do not provide an equivalent PostgreSQL RLS/GUC mechanism** with directly matching syntax. If an app uses views, stored procedures, policies, or query predicates to confine tenants, review routine/view privileges, caller authentication, and exact session variable semantics.

### Driver reset and reconnect

Some drivers support resetting server session/connection state via specific mechanisms, using a reset protocol or opening a fresh connection. **Never assume every pool executes the same reset** on release, or that all MySQL/MariaDB versions share an identical reset protocol. Test session state values on **reused physical connections** under the active version/driver.

### Reduce reliance on session variables for tenant queries

When queries need tenant filtering in the application, pass the **authorized tenant ID** as a parameter and verify explicitly in queries/services:

```sql
SELECT id, amount_cents
  FROM orders
 WHERE tenant_id = ?
   AND id = ?;
```

Using parameters blocks SQL syntax injection at value positions, yet **another query could still omit the tenant filter**. When stricter isolation is needed, consider separating DBs/schemas/user roles or verified product-level isolation rather than trusting a session variable unauthenticated by the DB.

## 18. SQL Server: EXECUTE AS, SESSION_CONTEXT, and pooling

Microsoft SQL Server supports `EXECUTE AS` to switch execution context per granted permissions, and `SESSION_CONTEXT` to store key-value state in the session. Both can participate in auditing/RLS, yet require reviewing pooling and driver semantics.

### Session identity

```sql
SELECT
    ORIGINAL_LOGIN() AS original_login_name,
    SUSER_SNAME() AS current_login_name,
    USER_NAME() AS current_database_user_name;
```

Results can vary under impersonation/execution context switching. These functions reflect **SQL Server security context**, not automatically the HTTP request principal.

### Example switching role/identity with permission

```sql
-- Run only in a session granted appropriate impersonation rights.
EXECUTE AS USER = 'report_reader';
SELECT USER_NAME();
REVERT;
```

If an exception occurs before `REVERT`, a reused connection might retain an **unintended execution context**, depending on driver and connection reset behavior. Never pick `EXECUTE AS` from a raw HTTP role or user-supplied name.

### SESSION_CONTEXT and SQL Server RLS

```sql
EXEC sys.sp_set_session_context
    @key = N'tenant_id',
    @value = N'tenant-a';

SELECT SESSION_CONTEXT(N'tenant_id');
```

This is a **session context value**. Applications can use it in policies/audits under verified assumptions, yet it does not prove the caller is authorized for that tenant. With a SQL injection able to run arbitrary statements, an attacker could manipulate session context depending on permissions and constraints. `@read_only` is an option with specific constraints/lifetime; never copy a configuration without inspecting pooling, MARS, and version.

### Connection reset behavior should not be assumed

Microsoft SQL drivers and connection pooling implementations have mechanisms to reset connections when logical handles close/reopen; exact state cleared (session context, impersonation, temporary tables, SET options) can depend on driver/SQL Server versions. **Test directly with the driver in use** and never turn a stored session setting into the sole authorization boundary.

### When an RLS predicate reads SESSION_CONTEXT

If a SQL Server RLS filter predicate reads `SESSION_CONTEXT(N'tenant_id')`, verify the source of `tenant_id`, permissions to modify it, pool mapping, execution context, cross-tenant access attempts, and retry behavior. Just like PostgreSQL GUCs, **app-set session context does not equal DB-authenticated identity**.

## 19. Oracle and application contexts: set and clear with exact scope

In Oracle, applications sometimes use **Virtual Private Database (VPD)**, application contexts, or client identifiers/audit functions to bind identity to a session. Especially with shared pools, the challenge is **ensuring context is set by trusted code and cleared properly**.

| Concept | What to inspect |
| --- | --- |
| DB login/schema | What rights does the runtime account hold; any unneeded DDL/DBA rights? |
| Client identifier | Used for tracing or policy input; who can set it? |
| Application context | How are namespaces/attributes protected; which trusted package sets context? |
| VPD policy | Which context builds the predicate; does missing context fail closed? |
| Connection pool | How do session tagging/reset/cleanup behave across release/reborrow? |
| PL/SQL definer rights | Can routines expand privileges or execute out-of-policy dynamic SQL? |

An API like `DBMS_SESSION.SET_IDENTIFIER` helps traceability, yet client identifiers **are not authentication tokens**. If VPD relies on an application context, verify how trusted code sets it and block unauthorized sources from spoofing it.

**Never assume** PostgreSQL `SET LOCAL`, MySQL user variables, SQL Server `SESSION_CONTEXT`, and Oracle application contexts share identical lifetimes or guarantees. Check your DB/driver docs and write integration tests matching your exact topology.

## 20. Multi-tenant identity: one pool or many pools?

No single choice fits every multi-tenant app:

| Model | Identity/pooling | Benefits | Risks/costs |
| --- | --- | --- | --- |
| Shared DB + shared schema | One runtime login/pool, tenant columns & RLS | Simple ops, shared connections | Flawed RLS/app context causes cross-tenant leaks |
| Shared DB + schema per tenant | Shared pool or separate roles/schemas, schema resolution | Clearer namespace separation | `search_path`/schema selection injection, many migrations |
| Database per tenant | Per-tenant pools/credentials or routing | Stronger isolation of data/privileges by design | Pool count, connections, secrets, lifecycle, and routing complexity |
| DB role per principal/tenant | Multiple DB identities or proxy authentication | DB distinguishes principals better | Role explosion, credential management, pooling fragmentation |
| Dedicated service pool per workload | Separate pools for read/write APIs, reporting, migrations | Limits privileges by sink | More pools; requires global connection governance |

### Never create a pool per request

Per-tenant pools can make sense in a **database-per-tenant** model, yet spinning up a new pool per HTTP request wastes connections, file descriptors, and memory and risks DoS. With many tenants, use a **bounded pool cache**, idle eviction, a global connection budget, and per-tenant quotas.

### Per-user DB roles do not exempt authorization

Even if a system creates distinct database identities per user, you still must verify role membership, connection routing, resource scope, and SQL injection prevention. Never map raw user IDs to DB role names via string concatenation. Role/credential management is a separate security system, not just a `SET ROLE` call.

### Shared schema with RLS

This is common, yet demands:

- Every sensitive table/view has a policy and sensible default-deny.
- The app role cannot bypass RLS.
- Tenant identity originates from principal/authorization with a clear transaction lifetime.
- Queries still prefer explicit tenant predicates where practical.
- Data exports, analytics, migrations, and background jobs do not silently use elevated rights.

A "super-tenant" admin feature needs **a separate workflow and DB role/service** if global reads are required; never let a client simply pass `tenantId="*"` or `app.bypass_rls=true`.

## 21. Search path, schema resolution, and role/session hijacking

Identity is not just username; **schema/search path** can cause the exact same SQL text to resolve to different objects:

```sql
SHOW search_path;
SELECT current_schema();
```

If an application uses unqualified table/function names and lets clients influence `search_path`, an input resembling a tenant slug can change object resolution. In schema-per-tenant systems, this is **namespace selection**, not an innocent session variable.

### Principles

1. Never put raw tenant IDs/schema names into `SET search_path` via string concatenation.
2. When selecting schemas dynamically, map **business tenant ID → server-managed allowlisted schema identifier**, using proper DB identifier quoting/APIs.
3. Restrict `CREATE` privileges on schemas prioritized in `search_path`.
4. Review `SECURITY DEFINER` functions with a safe search path, disallowing untrusted schema overrides.
5. Set/restore session state along pool lifecycles and test cross-tenant transitions.
6. Whenever possible, use **fully qualified object names** for sensitive operations.

### SQL identifiers do not bind like values

```sql
-- Never use $1 as a schema/table name:
-- SELECT * FROM $1.orders;

-- Use allowlisted literal SQL object names,
-- never concatenating raw request strings into identifiers.
SELECT id, amount_cents FROM app.orders WHERE id = $1;
```

Prepared statements protect **values**, but do not provide a universal mechanism to bind SQL identifiers like table/schema/column names. When applications must select object structures dynamically, use mappings or query-builder APIs supporting identifier quoting and appropriate policies.

## 22. Session cleanup: RESET, DISCARD, rollback, and empirical testing

A safe connection pool needs a clear policy when a connection is returned. **No single RESET command clears every kind of state across every DB/driver.**

### Different cleanup operations

| Operation | Primary effect in PostgreSQL | Do not assume |
| --- | --- | --- |
| `ROLLBACK` | Ends uncommitted transaction, cancels transaction-local changes | Does not reset pre-existing session-level settings |
| `COMMIT` | Ends transaction, applies changes; ends local transaction settings | Does not roll back business mutations |
| `RESET ROLE` | Restores session role setting | Does not clear custom GUCs, temp tables, locks, or other state |
| `RESET ALL` | Resets many runtime configuration parameters to defaults | Does not clear all session state or business effects |
| `DISCARD ALL` | Broad session-state reset in PostgreSQL when allowed | Should not run casually inside a transaction; has overhead/constraints, must fit pooler |
| Pool reset hook | Driver/pool may reset certain properties or run custom statements | Depends on library/version/config and topology |

### Avoid patching bugs with arbitrary cleanup commands

Running `RESET ALL` or `DISCARD ALL` after every request can add overhead, break server-side prepared statements, or fail under the active pooling mode. First **eliminate session-scoped identity where unnecessary**: use transaction-local context, query parameters, fixed DB roles, and standard transaction handling.

When session state reset is needed for legacy reasons, design and verify every state type, including **exceptions, cancellations, and reconnects**. If reset fails, **evict/close** the connection instead of returning it to the pool with unknown identity.

### Rollback is necessary, not sufficient

`ROLLBACK` prevents an errored transaction from continuing, releases transaction locks, and clears local settings; it **does not clear** a session-level `SET app.tenant_id = ...` run outside a transaction or committed at session scope. That is why session vs. transaction scope must be separated from the design phase.

## 23. Authentication credentials, rotation, and connection lifetime

A pool can hold physical connections logged in **before credentials were rotated**. Updating `DATABASE_URL`, refreshing a vault secret, or changing a password does not necessarily disconnect **all open sessions** immediately.

### Two aspects to distinguish

1. **New connection authentication:** which credential is used when the pool opens fresh connections after rotation?
2. **Existing session lifetime:** are older connections still accepted by the server and holding effective privileges?

If procedures require immediate revocation, rotating a password alone may not terminate **active sessions**; DB-level session termination, privilege restriction, and controlled rollout are needed.

### Recommended operational flow

- Store DB credentials in a secret manager, never hardcoded/committed to source.
- Plan secret updates and pool drain/recreation so new connections pick up active credentials.
- Define when old credentials are revoked and inspect active connections.
- Keep TLS certificate verification enabled per DB/driver config; never use "disable verify" to work around connectivity errors.
- Monitor authentication failures, pool exhaustion, and credential expiration.
- Separate runtime, read-only, migration, and break-glass credentials; never let runtime services silently fall back to admin passwords.
- Guard logs, metrics, and diagnostic dumps so DSNs containing passwords or access tokens are never recorded.

**Never return an error containing a full connection string to the client.** An error like "cannot authenticate to `postgres://user:secret@db-host/...`" leaks secrets; logs should capture error class, component, request ID, and environment without exposing secrets.

## 24. Connection ownership, async jobs, and context propagation

A request may call the database from multiple service functions, queue jobs, or async callbacks. Never treat a **mutable global variable** like `currentTenantId` as a safe way to carry identity.

### Anti-pattern: global tenant variable

```js
// Broken in a server handling concurrent requests.
let currentTenantId = null;

async function handler(req) {
  currentTenantId = req.body.tenantId;
  await doSomethingAsync();
  return queryOrders(currentTenantId);
}
```

Requests A and B can overwrite each other. Worse, the tenant came from an unauthorized raw body. Pass an **immutable principal/context** into services, then obtain properly scoped connections/transactions.

### AsyncLocalStorage, thread locals, and contextvars

Request context propagation tools like Node.js `AsyncLocalStorage`, Java thread-locals/context propagation, or Python `contextvars` help with tracing and transaction orchestration. However:

- They **do not turn** a raw tenant ID into an authenticated identity.
- They **do not guarantee** an ORM query uses the right DB connection if code invokes another pool/engine.
- Context propagation can drop across queues, thread pools, worker processes, or third-party libraries.
- If attaching a `Transaction` object to context, bound its lifetime so it is never used after commit/release.
- Background jobs must verify **producer/workload identity, message authorization, and tenant policy** themselves, rather than inheriting request-scoped context from an already-ended request.

### Queue workers using a shared pool

A worker can process jobs for tenants A, B, and A sequentially. If job A sets a session variable and finishes, job B must **set its own context and never receive old context**. Never set session tenant state "once at worker startup" unless the pool/workload is genuinely dedicated and guaranteed single-tenant.

### Parallel queries inside the same transaction

A DB transaction normally binds to a single connection, and drivers restrict concurrent use. Never run parallel queries against the same connection unless the driver/protocol explicitly guarantees safe semantics; stick to supported transaction APIs and concurrency models. More importantly, **never share the same transaction/connection handle across different requests**.

## 25. When SQL injection occurs, connection identity dictates blast radius

Suppose a query still concatenates raw input:

```js
// Illustrates SQL injection anti-pattern only:
const sql = "SELECT id FROM app.orders WHERE status = '" +
  userStatus + "'";
```

The immediate bug is **SQL string construction**. If an attacker controls query syntax, the pooled DB account's privileges and callable functions/tables determine damage severity.

### Comparing risk by role

| Executing role | How far can risk expand? |
| --- | --- |
| Read-only on restricted view | Can read beyond UI logic within view/role scope; data exposure risk remains |
| Read/write on app tables | Can modify/delete data within privileges, if SQL injection permits |
| Schema owner or unnecessary `CREATE`/`ALTER` | Can create/alter objects, changing semantics of queries/routines |
| Role with `BYPASSRLS` or superuser | Can bypass multiple row-level restriction layers |
| Role with privileged routines/extensions/file/network rights | Can amplify impact depending on DB and configuration |

**Least privilege is defense in depth, not a SQL injection fix.** An unsafe query must still be parameterized, even when the account has only SELECT rights. Conversely, parameterization never justifies running runtime as superuser.

### Both parameterization and scope must be right

```sql
SELECT id, amount_cents
  FROM app.orders
 WHERE tenant_id = $1
   AND id = $2;
```

`$1` and `$2` are **SQL values**; passing them via parameter binding prevents input from altering SQL grammar. `tenant_id` must also come from the **tenant authorized for the principal**. A technically well-bound parameter holding someone else's client-sent tenant ID still creates an **authorization vulnerability**.

### Injection into dynamic identifiers is a separate problem

An endpoint taking `sortBy` from the client and concatenating it into `ORDER BY` cannot "bind a column name" as a value. Use a **mapping from business key to code-owned SQL literal**, e.g., `newest → created_at` and `amount → amount_cents`, alongside field-level policy. Never let callers choose arbitrary function/schema/table names and count on database roles to contain the fallout.

## 26. RLS, views, and SECURITY DEFINER: leave no escape hatches

In PostgreSQL, an RLS policy may cover a table, yet applications also use **views, functions, triggers, foreign tables, materialized views, and data exports**. Indirect access requires checking the effective account and object owner privileges.

### Points to inspect

1. Is the runtime login a **table owner** or a `BYPASSRLS` role?
2. How do views enforce permissions/row policies in your running PostgreSQL version (owner/invoker behavior, options if any)?
3. What dynamic SQL, search path, and EXECUTE permissions do `SECURITY DEFINER` functions have?
4. Can a trigger or function update another tenant's data even after the initial `UPDATE` was RLS-filtered?
5. Do analytics/export jobs use an RLS-bypassing role to aggregate across tenants?
6. Do error/debug endpoints run queries on an admin/migration pool?
7. Do policies have proper **USING** and **WITH CHECK** for the relevant operations?

**Never take an RLS-blocked SELECT as proof that INSERT/UPDATE/DELETE and other routines are also blocked.** Test every operation under actual privileges.

### High-privilege database functions

A `SECURITY DEFINER` routine can be legitimate for performing a controlled operation. However, if it accepts raw SQL fragments, table names, or determines tenant from untrusted input, running under definer privileges enlarges the **blast radius**. Enforce **fixed SQL or parameterization, input schemas, safe search_path, minimal EXECUTE grants, and auditing**.

### Do not use RLS as a substitute for all authorization

RLS is a DB-level data filter, yet a user may be allowed to **read** an order without being allowed to **edit** it, or allowed to edit notes without changing prices. Such field/action-level requirements usually still need domain policies and matching SQL column grants/command APIs.

## 27. Observability and auditing: how to know which identity is running?

A good log separates three fields:

```json
{
  "eventType": "db.order.read",
  "requestId": "req-91aa",
  "actorId": "user-42",
  "tenantId": "11111111-1111-4111-8111-111111111111",
  "dbPool": "api-runtime",
  "dbRole": "app_runtime",
  "outcome": "allowed"
}
```

`actorId` and `tenantId` must originate from trusted context, never raw request bodies. `dbRole` can be verified via DB introspection in bounded diagnostics, without firing an extra metadata query on **every** business query unnecessarily.

### What should be logged when a pool has issues?

- Pool name/version, datasource, driver, DB vendor/version, and pooling mode.
- Active/idle/waiting connection counts; saturation and timeouts.
- Transaction abort/rollback errors, connection invalidation, and eviction.
- Context policy version and operation type, **never** passwords/DSNs.
- "Missing tenant context" or policy rejection events.
- Cross-tenant read/update attempts from tests or substantiated signals.

**Never log raw SQL with full sensitive parameters** by default; queries can contain PII, tokens, or financial data. Use structured logs, query template IDs, and redaction. When forensic detail is needed, govern access, retention, and retrieval.

### Metrics cardinality

Never use raw user IDs, tenant IDs, or SQL text as unbounded metric labels. Track pool saturation by service/pool/workload and count RLS errors by category, while correlation IDs live in access-controlled logs/traces.

### Database-side audits do not replace the application

DB audits observe roles/statements, yet if a pool shares `app_runtime`, the DB **cannot distinguish HTTP users by itself**. Per-actor auditing requires trusted context propagation or reliable event correlation. An `application_name`/client identifier set by the connection itself is helpful for observability within a defined trust boundary, not standalone proof of the caller.

## 28. Connection pool identity test matrix

Tests need to observe **actual DB identity**, **tenant context used in queries**, **actual database rows accessed**, and **connection state on reuse**. Merely observing HTTP `200` or `403` does not prove a clean pool.

| Category | Test scenario | Expected outcome |
| --- | --- | --- |
| Baseline tenant A | Principal A reads order A | Returns only permitted A data |
| Baseline tenant B | Principal B reads order B | Returns only permitted B data |
| Wrong tenant in body | Principal A sends `tenantId=B` | App policy denies, never sets DB context to B |
| Wrong tenant in header | Header `X-Tenant-ID=B` | Not treated as authenticated identity |
| Valid-format ID, unauthorized | Principal A requests order B | Error/no rows per policy |
| Physical reuse A→B | Pool size=1, request A then B | B sees none of A's context/data |
| Reuse B→A→B | Three requests over one connection | Zero cross-tenant leaks in any direction |
| Missing context | RLS query without setup | Default deny or controlled error |
| Empty context | `app.tenant_id = ''` | Does not match tenant UUID or policy rejects |
| Malformed context | Non-UUID context | Does not bypass RLS; controlled error |
| Transaction commit | Local context set then commit | Next transaction does not use A's context |
| Transaction rollback | Local context set then rollback | Next transaction does not use A's context |
| Exception mid-queries | Second query throws | Rollback, clean release or evict |
| Cancel/timeout | Request canceled mid-transaction | Never returns connection with active transaction |
| Rollback failure | Driver reports rollback error | Connection does not return to healthy pool |
| Set session state (legacy) | `SET app.tenant_id=A` then release | Reset/discard verified; no leak |
| SET ROLE (legacy) | Switch to reporting role then release | Role restored or separate pools used |
| Search path | Switch schema for request A | B does not resolve objects via A |
| Transaction handle mismatch | Context set on client A, query runs on pool B | Test catches connection mismatch/policy error |
| Async requests A/B | Interleaved requests | Context not overwritten via global variable |
| Nested helper/repository | Query called from deep service | Uses the right transaction handle |
| ORM implicit transaction | Lazy load/query outside outer tx | Does not drop tenant context |
| Pool reconnect | DB session replaced mid-request | Context re-established in exact transaction |
| PgBouncer session mode | Server session reuse | Actual cleanup verified |
| PgBouncer transaction mode | Transaction-local context | Context lasts within transaction, not across |
| PgBouncer statement mode | Multi-statement transaction pattern | Unsupported pattern not deployed |
| Prepared statement/driver update | Driver behavior changes | No cross-tenant access or silent query bugs |
| RLS SELECT | Read A under context B | Row A invisible |
| RLS INSERT | Insert row for another tenant | `WITH CHECK` rejects |
| RLS UPDATE | Try changing tenant/owner | Cannot bypass `WITH CHECK`/domain policy |
| RLS DELETE | Delete row outside tenant | Denied per policy |
| Table owner/bypassrls | Runtime role privilege audit | Runtime lacks owner/BYPASSRLS/superuser |
| SECURITY DEFINER | Routine called by app role | Neither exposes nor modifies out-of-policy data |
| Migration pool | Runtime attempts DDL | Lacks privileges |
| Read-only pool | Reporting query attempts write | Denied by DB |
| SQL injection regression | SQL metacharacter input | Remains query parameter, cannot alter syntax |
| SQL injection blast radius | What privileges does the role hold? | No privileges beyond need |
| Rotation | Credential rotated, old sessions alive | Drain/revoke plan and tests exist |
| Pool saturation | Many competing requests | Bounded waits/timeouts; never drops authorization |
| Error logging | Pool/SQL error contains DSN/password | Never leaks credentials or query PII |
| Worker/queue | Job tenant A then B | Each job receives verified policy/context |
| DB audit | `current_user` identical for A and B | Never mistakes DB login for HTTP principal |

### Categorizing outcomes correctly

**Identity safety:** no role/tenant state from a prior caller bleeds into the next caller.

**Privilege boundary:** SQL runs only under fitting DB permissions; migration/admin identities are never used at runtime.

**Authorization:** callers can view/modify only authorized data even when SQL/RLS are properly configured.

**Injection prevention:** data cannot alter SQL syntax, and if any SQL injection slips through, DB privileges are no broader than necessary.

A test verifying only `current_user = app_runtime` on requests A and B is normal yet **does not prove tenant isolation**. Conversely, checking only that a query contains `WHERE tenant_id = $1` does not prove every query/side effect carries matching filters.

## 29. Safe PostgreSQL testing with transactions and fixtures

This is a lab exercise for an **isolated test/staging database** containing two tenants and dummy data. The goal is not exploiting SQL injection, but verifying **default denial when context is missing** and zero leakage across transactions.

### Sample data

```text
Tenant A UUID: 11111111-1111-4111-8111-111111111111
Tenant B UUID: 22222222-2222-4222-8222-222222222222

Order A: tenant A, amount_cents=1000
Order B: tenant B, amount_cents=2000

DB runtime role: app_runtime, not table owner/BYPASSRLS
```

Assume fixtures were seeded by an appropriately privileged **migration/fixture owner role**. When testing as `app_runtime`, never switch to an admin role just to "make the query run", as that stops testing the RLS boundary.

### SQL verification steps

```sql
-- Transaction for A:
BEGIN;
SELECT set_config(
  'app.tenant_id',
  '11111111-1111-4111-8111-111111111111',
  true
);
SELECT id, tenant_id FROM app.orders ORDER BY id;
COMMIT;

-- Next transaction, no context set:
BEGIN;
SELECT NULLIF(current_setting('app.tenant_id', true), '') AS tenant;
SELECT id, tenant_id FROM app.orders ORDER BY id;
ROLLBACK;

-- Transaction for B:
BEGIN;
SELECT set_config(
  'app.tenant_id',
  '22222222-2222-4222-8222-222222222222',
  true
);
SELECT id, tenant_id FROM app.orders ORDER BY id;
COMMIT;
```

Expected **under the illustrative policy in section 9**: transaction A returns only order A; the contextless transaction returns zero rows; transaction B returns only order B. If any discrepancy appears, inspect leftover session settings, role/table owner bypasses, policy composition, grants, test fixtures, and connection topology.

**Note:** PostgreSQL RLS can be bypassed or have altered semantics via privileged roles, routines, or other policies. Tests must connect using the **exact runtime role**; running as owner/superuser invalidates production fidelity.

### Testing the application with pool size=1

One way to force connection reuse in a lab is configuring a pool with **max size = 1** and running A → B → A sequentially. With PgBouncer, also check **backend identity** and pooling mode; an app pool size of 1 does not always mean one PostgreSQL backend if a transaction pooler sits in between.

Never deploy max size=1 to production just for testing. The aim is deterministic **borrow/release lifecycles** in an isolated environment.

## 30. Node.js regression test: tenant context does not survive COMMIT/ROLLBACK

The test below requires a **separate test database** configured with the RLS policy from section 9 and runtime role `app_runtime`. Never run it with production credentials.

```js
import assert from "node:assert/strict";
import { after, test } from "node:test";
import { Pool } from "pg";

const A = "11111111-1111-4111-8111-111111111111";
const B = "22222222-2222-4222-8222-222222222222";

// Test setup must supply TEST_DATABASE_URL of a staging/ephemeral DB,
// never production DATABASE_URL.
const testPool = new Pool({
  connectionString: process.env.TEST_DATABASE_URL,
  max: 1,
});
after(async () => {
  await testPool.end();
});

async function assertTenantVisible(client, tenantId) {
  const result = await client.query(
    "SELECT DISTINCT tenant_id FROM app.orders ORDER BY tenant_id"
  );
  assert.ok(result.rowCount > 0, "Test fixture must contain a row per tenant");
  assert.ok(result.rows.every(row => row.tenant_id === tenantId));
}

test("SET LOCAL context lives only within the transaction", async () => {
  const client = await testPool.connect();
  try {
    await client.query("BEGIN");
    await client.query(
      "SELECT set_config('app.tenant_id', $1, true)", [A]
    );
    await assertTenantVisible(client, A);
    await client.query("COMMIT");

    await client.query("BEGIN");
    const noContext = await client.query(
      "SELECT id FROM app.orders"
    );
    assert.equal(noContext.rowCount, 0);
    await client.query("ROLLBACK");

    await client.query("BEGIN");
    await client.query(
      "SELECT set_config('app.tenant_id', $1, true)", [B]
    );
    await assertTenantVisible(client, B);
    await client.query("ROLLBACK");

    await client.query("BEGIN");
    const afterRollback = await client.query(
      "SELECT id FROM app.orders"
    );
    assert.equal(afterRollback.rowCount, 0);
    await client.query("ROLLBACK");
  } finally {
    client.release();
  }
});
```

### Making the test strong enough

- Run with **fixtures genuinely containing at least one order per tenant**; if the table is empty, `every` assertions pass vacuously.
- Create and clean up fixtures using an appropriately privileged test-setup role, never giving `app_runtime` DDL rights.
- The test uses `try/finally` for release; in a real suite, add rollback-on-exception/evict on rollback failure.
- Test separately the scenario where **request A returns the connection to the pool and request B borrows it again**, rather than only reusing one client object sequentially like the example.
- Test `INSERT`/`UPDATE`/`DELETE` under `USING`/`WITH CHECK`, not just reads.
- If the client driver returns `tenant_id` in another type (UUID string/object), normalize expectations per test contract.
- Never run such an RLS test inside an **outer** transaction automatically opened by a test runner framework that masks the transaction boundaries you intend to evaluate.

### Testing context leaks on exceptions

In a separate fixture, deliberately throw an exception **after setting tenant context** and verify the handler invokes rollback and a subsequent request sees no stale context. Use repository/connection spies in unit tests and a small pool size in integration tests. **No destructive DB errors are needed**; a safely rollbackable business or query error suffices.

## 31. Testing SQL permissions rather than trusting role names

A crucial requirement is that the runtime account holds no unneeded admin/DDL rights. In PostgreSQL, inspect using observation queries:

```sql
SELECT
    current_user,
    session_user,
    rolcanlogin,
    rolsuper,
    rolbypassrls,
    rolcreatedb,
    rolcreaterole
FROM pg_roles
WHERE rolname = current_user;
```

`pg_roles` supplies role metadata; the query may need adjustment by version and observation permissions. `rolsuper`, `rolbypassrls`, `rolcreatedb`, and `rolcreaterole` should be `false` for a standard API runtime role unless an explicitly reviewed exception exists.

### Do not rely solely on boolean role attributes

Roles also hold **table grants, schema grants, memberships, function execute privileges, and object ownership**. A non-superuser role that owns a table or holds `EXECUTE` on a dangerous definer routine can still violate expected policies.

### Try negative permissions in a test environment

In staging, verify `app_runtime` **cannot** create/drop schemas/tables or alter admin tables, via policy checks or safe test statements inside isolated transaction/fixture tests. Never run destructive DDL in a shared DB. Controlled permission-inspection/test roles can verify that a grant does not exist.

**Rule:** the privilege list must derive from the service's assigned tasks, not "whichever role makes all tests pass". If a permission test fails, fix the grant/migration plan or service design, rather than elevating the web API runtime to owner/admin.

## 32. Self-assessment scenarios

### Scenario A — Tenant A returns connection, tenant B reads next

An app runs `SET app.tenant_id = 'tenant-a'` before each request, yet an error branch skips `RESET`. The pool hands A's physical connection to B. A repository in B forgets to set context.

**Analysis:** This is a **session-state leak across a connection pool**. Use transaction-local context with a mandatory lifecycle or verified reset/discard; RLS without context must fail closed, and each request must verify tenant from the authenticated principal. Test with pool size=1 to observe A→B.

### Scenario B — Client chooses tenant via header

The API authenticates user A in tenant A, yet passes `X-Tenant-ID` from the request into `set_config('app.tenant_id', ...)`. The caller sends tenant B.

**Analysis:** Prepared statements and `SET LOCAL` can both be syntactically sound while **authorization is still broken**. Before setting DB context, the backend must verify the user has access rights to tenant B. Headers are client-supplied data, not a verified principal.

### Scenario C — Same DB role across all requests

Monitoring logs `current_user = app_runtime` for both user A and B. Someone flags this as a vulnerability because the DB does not use per-user usernames.

**Analysis:** Shared service accounts are a common pattern. Identical DB login names alone are not a bug. Inspect **least privilege, application authorization, tenant isolation, RLS context, and pooling state**. If the DB must distinguish actual callers, design an authenticated DB-side identity mechanism.

### Scenario D — SET LOCAL executed outside a transaction

A handler runs `SELECT set_config('app.tenant_id', $1, true)` via an autocommit pool query, then runs `SELECT` via another pool query.

**Analysis:** The local context does not span the `SELECT` as intended. Use **one explicit transaction** and a single connection/transaction handle for all statements. When context is missing, RLS should deny rather than falling back to an unrestricted query.

### Scenario E — Spring `@Transactional` has no effect

A service calls its own `@Transactional` method via `this.loadOrders()`, assuming the Spring proxy always opens a transaction.

**Analysis:** With typical proxy-based transaction management, self-invocation bypasses the advice. The context-setting query may run in autocommit. Ensure calls cross a real transaction boundary and test with the production driver/DataSource.

### Scenario F — PgBouncer transaction pooling and session SET

An app runs `SET search_path = tenant_a` when opening a logical app connection, then reuses it across transactions; PgBouncer runs in transaction pooling mode.

**Analysis:** Session state is no longer stably bound to the logical client connection across transactions. Move to a transaction-bound design or properly isolated schema/role architecture, and test actual backend mapping. Never rely on app pool "on connect" hooks to establish identity across transactions.

### Scenario G — DB account is table owner

The RLS policy is syntactically right, yet the runtime role is also the table owner and `FORCE ROW LEVEL SECURITY` is unset.

**Analysis:** A PostgreSQL table owner can generally bypass RLS, letting queries see out-of-policy data. Separate migration/table owner from runtime roles; review `FORCE ROW LEVEL SECURITY`, BYPASSRLS/superuser, and grants. Test under **the actual runtime role**, not the owner migration account.

### Scenario H — SQL injection and RLS relying solely on app.tenant_id

An app uses transaction-local tenant context and RLS, yet another raw SQL sink lets an attacker manipulate SQL as `app_runtime`.

**Analysis:** A custom PostgreSQL GUC cannot stop tampering if arbitrary SQL can change it. Parameterization and safe SQL construction remain primary; GUC-based RLS is defense in depth under bounded assumptions. Restrict DB permissions and consider stronger DB-side identity if the threat model warrants it.

### Scenario I — Single pool for migrations and API

To simplify deployment, the web service uses credentials with `CREATE`/`ALTER`/`DROP` because the migration runner uses the same credentials.

**Analysis:** If the web API has a SQL injection or logic bug, the blast radius widens dramatically. Separate **migration identity/credentials** from the runtime pool; audit grants/schema ownership, and keep admin credentials out of the runtime environment.

### Scenario J — Transaction rollback fails

The application catches an error, calls `ROLLBACK`, and the driver reports a network disconnect. Code still calls `release()` returning the connection as "healthy".

**Analysis:** When uncertain whether transaction/session state was cleared, never reuse the connection. The pool/driver must **evict/close** broken connections. Test failure paths with controlled fault injection in staging.

### Scenario K — MySQL uses @tenant_id as permission proof

A stored routine checks `@tenant_id` and assumes the caller is authorized to read that tenant, while the app account can run `SET @tenant_id` itself.

**Analysis:** A user variable is session-set state, not HTTP principal authentication. Enforce trusted identity + authorization, restrict account grants, scope queries, and use a DB-side mechanism with a genuine trust boundary where needed.

### Scenario L — SQL Server EXECUTE AS without REVERT

A legacy routine switches to a broad-privilege user to read reports, yet an exception skips the `REVERT` cleanup path. The connection returns to the pool.

**Analysis:** This is an **execution context cleanup** risk. Restrict dynamic impersonation, use separate pools/credentials per workload, and verify connection reset behavior on the actual SQL Server driver. Never rely solely on the browser finishing the request.

### Scenario M — Worker processes job A then job B

A queue consumer runs continuously with one pool, storing context in a global `currentTenantId`. Job A schedules an async callback, and job B sets the global to tenant B before A's callback resumes.

**Analysis:** Context collides in the application before reaching the DB. Pass principal/workload context per job, validate producer/tenant, use separate transaction objects, and avoid global mutable state. Test interleaving/cancellation.

### Scenario N — Reporting role separated, yet broad stored procedure remains

`report_reader` only has SELECT on one view, yet holds `EXECUTE` on a definer routine returning raw rows from all tenants.

**Analysis:** Checking a simple table grant list is insufficient. Review **indirect privileges**, SECURITY DEFINER/function execution, views, search paths, schema ownership, and callable routines. SQL injection in reporting can reach past the view if a routine widens scope.

### Scenario O — Password rotation completed yet old sessions remain

The secret manager updates the password and the app reloads config, yet the pool still holds active older physical sessions.

**Analysis:** Rotating credentials for **new connections** does not automatically terminate already-authenticated sessions. Drain/recreate pools and enforce session revocation policies when immediate revocation is required, plus test failovers and prevent admin credential fallback.

### Scenario P — RLS blocks SELECT yet cross-tenant INSERT succeeds

The team wrote only `SELECT` tests for the policy; `INSERT`/`UPDATE` operations have different policies or lack proper `WITH CHECK`.

**Analysis:** Test permissions **per operation type**, existing row state, and new row values. RLS policies and domain-level authorization must cover both reads and writes. Passing a SELECT test does not mean mutations are protected.

## 33. Connection pool identity review checklist

### Identity and provenance

1. Are **HTTP principal**, **DB login/current role**, and **request/transaction tenant context** defined separately?
2. Is DB context derived from a trusted principal/membership, never directly from raw `tenantId`/`role` in requests?
3. If a request accesses multiple tenants, does every operation verify rights and bound scope explicitly?
4. Is `current_user`, `SESSION_CONTEXT`, a custom GUC, or a client identifier ever treated as standalone HTTP authentication proof?
5. Are all database access paths known: HTTP, cron, queues, workers, caches, analytics, migrations, and admin?

### Privileges and secrets

6. Does the runtime pool use a **least-privilege role**, not owner/superuser/DBA?
7. Do migration/admin/read-only/reporting workloads have separate credentials and pools as needed?
8. Have table/schema/function/view privileges, default grants, and DB role memberships been reviewed?
9. Does the runtime account have `BYPASSRLS` or indirect access to privileged routines?
10. Are credentials managed by a secret manager with rotation, session revocation/drain, and TLS verification?
11. Is there zero fallback to a privileged account when connecting as the runtime role fails?

### Context lifetime and pools

12. Is the connection's **logical handle** distinguished from the physical DB session/backend?
13. Do requests use the exact **transaction handle** from context setup through queries and commit/rollback?
14. Are tenant contexts/roles transaction-scoped where appropriate, rather than unreset session settings?
15. Do session-level `SET ROLE`, custom GUCs, `search_path`, temp tables, or locks have verified cleanup policies?
16. Does rollback/commit occur on all exception, timeout, cancellation, and retry paths?
17. If rollback or reset fails, is the connection **evicted** instead of reused?
18. Do ORM transaction boundaries actually work (proxies/self-invocation, multiple DataSources, async)?
19. Are poolers like PgBouncer documented and tested for their pooling mode/version/driver behavior?
20. Does the pool have a global size budget, max wait, idle lifetime, leak detection/metrics, and bounded retries?

### Database isolation and injection

21. Do PostgreSQL RLS policies have appropriate `USING` and `WITH CHECK` for reads/writes?
22. Does the runtime role avoid bypassing RLS via ownership, `BYPASSRLS`, superuser, or out-of-policy views/routines?
23. If RLS depends on a custom GUC, is **the risk of SQL injection spoofing the setting** documented?
24. Does missing/malformed tenant context fail closed, including after reconnects or session resets?
25. Are SQL values parameterized and dynamic identifiers backed by mappings/allowlists?
26. Do `SECURITY DEFINER`/definer-rights routines have fixed search paths, minimal execute grants, and safe query construction?
27. Are object-level and field/action-level authorization enforced in the business service, not solely via DB roles/RLS?
28. Do reporting/export/batch jobs have separate tenant scopes and audit policies?

### Testing and operations

29. Are **A→B→A** reuse tests run on the same reused physical connection?
30. Are missing context, empty context, malformed context, and wrong tenant body/header tested?
31. Are SET LOCAL + COMMIT and SET LOCAL + ROLLBACK followed by fresh-transaction queries tested?
32. Are exceptions/cancellations/rollback failures/pool reconnects and post-release DB rights tested?
33. Are RLS SELECT/INSERT/UPDATE/DELETE, nested repositories, and cross-tenant writes tested?
34. Are tests run under the exact PgBouncer session/transaction pooling mode in use?
35. Do tests confirm the runtime role cannot run DDL or out-of-scope definer routines?
36. Do integration tests run against the **actual DB user/driver/version**, not just mocked Query APIs?
37. Are logs/metrics recorded for pool saturation, rollbacks, session contamination, and policy rejections without leaking credentials/PII?
38. Are regression tests rerun when upgrading DB, driver, pool, or ORM versions, or changing topology/rotating credentials?
39. Do risk reports distinguish **normal shared DB logins**, **pool state leaks**, **SQL injection**, **authorization failures**, and **RLS bypasses**?

## 34. Remediation workflow when cross-request identity confusion is detected

If a tenant B request reads tenant A's data, act along an **evidence chain**, rather than inserting a random `RESET`:

```mermaid
flowchart TD
    A["Cross-tenant data or anomalous DB role detected"] --> B["Identify request/tenant, query, connection/pool"]
    B --> C{"DB session state leaked?"}
    C -->|"Yes"| D["Isolate code path/pool, rollback/evict, fix transaction scope"]
    C -->|"No or unclear"| E["Check auth, RLS, query predicates, views/functions"]
    D --> F["Review DB privileges and affected data scope"]
    E --> F
    F --> G["Regression tests on real topology"]
    G --> H["Reduce privileges, raise monitoring, and assess data incident"]
```

### Minimal investigation workflow

1. **Stop unauthorized access** via approved mitigations; avoid destroying forensic traces.
2. Record affected request IDs, DB accounts, pooler modes, query templates, transactions, and identities **without exposing secrets**.
3. Determine whether the root cause was **forged source context**, **transaction/pool contamination**, **RLS bypass**, **query missing tenant predicate**, or **broken authorization**.
4. Verify which data classes/rows could have been accessed or modified; never infer from a single error/status.
5. Fix the root boundary: separate credentials, explicit transactions, principal-derived context, RLS, and parameterized queries.
6. Test all exception/rollback branches, concurrent requests, workers, and upstream poolers.
7. Execute security incident handling per organizational policy if customer data may have been exposed.

### Matching the fix to the root flaw

| Primary flaw | Where to fix? |
| --- | --- |
| Request uses client-chosen tenant | Authentication/authorization + context generation |
| Tenant context persists in pooled session | Transaction scope/cleanup/connection eviction |
| Queries run outside transactions | Transaction propagation and repository APIs |
| Overprivileged runtime DB account | DB grants/roles, separate migration/admin pools |
| SQL injection | Parameterization + structural allowlists |
| RLS bypass via owner/definer/view | DB ownership, policy, and routine privilege review |
| Pooler behaves differently than expected | Pooling mode + driver/ORM integration |
| Audit sees only `app_runtime` | Trusted actor correlation; never confuse DB user with HTTP principal |

## 35. Summary

**Connection pool identity is the intersection of authentication, DB privileges, session state, and transaction lifecycles.** One physical connection can serve many users/tenants over time; the application must ensure **privilege context from a prior request is never inherited by the next**.

Practical principles:

- **Separate three identity layers:** verified application principal, DB login/current role, and per-operation tenant context.
- **Least-privilege DB account:** never use owner/admin/migration credentials in the web API pool; audit indirect rights via views/functions too.
- **Transaction-scoped context where fitting:** set via parameters on the exact connection/transaction executing queries, then commit/rollback before release.
- **Never treat custom session variables as unforgeable tokens:** PostgreSQL GUCs, MySQL user variables, SQL Server SESSION_CONTEXT, and client identifiers carry specific trust assumptions and do not replace SQL injection prevention.
- **RLS is defense in depth:** verify owner/BYPASSRLS, `USING`/`WITH CHECK`, fail-closed missing context, and application authorization.
- **Respect pooling topology:** PgBouncer/ORM/drivers have distinct semantics; never set session state on one connection and query on another.
- **Do not overlook failure paths:** exceptions, timeouts, async, retries, failed rollbacks, reconnects, and credential rotation all affect identity lifecycles.
- **Test real state:** force A→B reuse, verify data and permissions, and write cross-tenant negative tests rather than reading HTTP statuses alone.

**Remember:** *A pool manages connection resources; it does not automatically manage application user permissions.* Security identity must be **established at the right boundary, kept to the exact lifetime, used on the right connection, and verified before every sensitive operation**. When SQL injection or session contamination strikes, **DB permissions** determine the blast radius — so privilege restriction and identity separation must always accompany parameterization and authorization.
