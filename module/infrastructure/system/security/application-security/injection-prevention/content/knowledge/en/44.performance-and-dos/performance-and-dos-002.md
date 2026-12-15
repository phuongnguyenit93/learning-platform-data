# Query timeout (supplement 2)

## Learning objectives

After this lesson, you will be able to:

- Explain **query timeout** as a mechanism that enforces time limits on query operations and why it helps mitigate **Performance/Denial of Service (DoS)** risks when untrusted data influences query structure or execution cost.
- Distinguish between **end-to-end deadline**, connection acquisition wait time, network send/receive time, lock wait time, statement execution time, transaction lifetime, and overall API response time.
- Identify scenarios where **the client times out while the backend query keeps running**, consuming CPU/IO, holding locks, tying up pool connections, or continuing side effects after the caller has abandoned the request.
- Design layered time budgets and **cancellation propagation** from HTTP/gRPC → service → ORM/driver → DB/query engine → background worker, accounting for races and uncertain outcomes.
- Properly use timeout capabilities in **PostgreSQL**, **MySQL**, **MongoDB**, and other query services/ORMs; understand configuration scope, units, cancellation differences, and non-guaranteed boundaries.
- Distinguish **SQL/NoSQL injection** protection via binding and query-structure allowlists from **timeouts**: a query timeout bounds impact, **it does not make a string-concatenated query safe**.
- Define timeout contracts for search, report/export, GraphQL, API tools, and LLM agents; coordinate query limits, rate limits, pool limits, transaction boundaries, pagination, and resource quotas.
- Write unit/integration tests using synthetic data in isolated environments to verify deadline errors, query cancellation, rollback, avoiding retry storms, and not leaking SQL/stack traces/secrets in error responses.
- Build observability and runbooks for query timeout anomalies: metrics, tracing, error classification, user impact, detecting long-running queries, and safe incident response procedures.

This lesson belongs to the **Performance and DoS** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module focuses on injection risks when untrusted data is interpreted as commands, queries, or executable syntax—including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—alongside defenses via parameterization, output encoding, and context-aware testing. The lesson title **“Query timeout (supplement 2)”** is preserved as given; this supplement goes deeper into designing, enforcing, and verifying timeouts as a resource-limiting layer. `SPECIAL_NOTE` was provided empty.

## 1. The problem: a query can still be dangerous even if it does not return unauthorized data

A search API may accept `filter`, `sort`, and `pageSize` and construct a query. If the application lets users control raw SQL/NoSQL query grammar, the risk is not limited to unauthorized data reads. An unconstrained expression can cause the backend to:

- Scan huge numbers of rows or collections.
- Execute expensive joins or aggregations.
- Wait on locks inside a transaction.
- Hold connection pool slots across many concurrent requests.
- Consume excessive CPU, memory, and temporary sort disk files.
- Create backlogs in workers/reporting services.
- Run longer than the HTTP timeout and keep executing inside the database.

Even a **properly parameterized query** can consume heavy resources on valid inputs or suboptimal plans. Therefore, query timeout is **a consumption-control layer** operating alongside query structure controls, authorization, and bounded inputs.

**Important note:** timeouts do not replace parameter binding, allowlists, access control, or database privileges. They only establish execution time limits or cancellation mechanisms within what the underlying system supports.

## 2. Security goal: bounding work under verifiable budgets

A request needs a unified budget, not a collection of arbitrarily chosen timeouts:

~~~mermaid
flowchart TD
  U["Untrusted request / scheduled job"] --> V["Schema + authz + query-shape policy"]
  V --> D["End-to-end deadline + resource budget"]
  D --> P["Connection acquisition"]
  P --> Q["Parameterized / bounded DB query"]
  Q --> R["Structured result + safe error"]
  D --> C["Cancellation and cleanup"]
  Q -. "Exceeded budget" .-> C
  C --> O["Rollback or reconcile outcome"]
  R --> A["Audit / metric by bounded labels"]
  O --> A
~~~

A well-evaluated design meets these criteria:

1. Never embeds raw user data into query source.
2. Enforces time limits at the **server/query engine**, not only on the client.
3. Cancels/releases resources according to actual engine semantics.
4. Stops continuing execution once the request no longer needs results, unless the operation is a durable job with its own lifecycle.
5. Does not retry infinitely or multiply queries after the deadline expires.
6. Never returns raw queries, internal hosts, connection strings, parameters, or stack traces on timeout.
7. Has tests against real DB/driver behavior proving the timeout is enforced.

## 3. Timeouts, cancellations, deadlines, and quotas are distinct

| Concept | Question it answers | Example |
| --- | --- | --- |
| **Timeout** | How long may a single step wait or run? | Statement execution capped at 2 seconds |
| **Deadline** | By what timestamp must the entire request finish? | Request must complete before T |
| **Cancellation** | When no longer interested, how do we tell the backend to stop? | Send cancel signal to driver/DB |
| **Resource quota** | How many connections, CPU, memory, rows, or tokens may be used? | Max concurrent reports is N |
| **Rate limit** | How many requests per actor/time window? | Max requests/tenant/window |
| **Circuit breaker** | Should calls to a failing dependency pause? | Temporarily block when overloaded |
| **Backpressure** | When saturated, should more work be accepted? | Bounded worker queue |
| **Query complexity limit** | How complex may the query AST be? | GraphQL depth/cost cap |

These layers are **not equivalent**. HTTP 504 means the gateway timed out waiting, **not that the DB statement stopped**. A `LIMIT 100` clause reduces returned rows, but does not necessarily bound server-side scan, join, or aggregation cost.

## 4. Model of timeout types along the request path

~~~text
Client request
  ├─ Client-side deadline / abort
  ├─ Gateway request timeout
  ├─ App request deadline
  ├─ Pool acquisition timeout
  ├─ Driver socket/read timeout
  ├─ Database lock wait timeout
  ├─ Database statement/query execution timeout
  ├─ Transaction idle / overall lifetime limits
  └─ Response serialization / stream timeout
~~~

Distinctions:

- **Pool acquisition:** waiting for a free connection. Expiry can happen before the query is ever sent.
- **Connection/network timeout:** failure to connect or receive a response; query outcome may be **unknown** if the request reached the DB.
- **Lock wait timeout:** query blocked waiting on another transaction's lock.
- **Statement timeout:** the server cancels the statement via an engine-provided mechanism.
- **Transaction timeout:** limits transaction lifetime or idle-in-transaction state; may differ from statement timeout.
- **Application timeout:** handler stops waiting for results; the driver may keep executing.
- **Client timeout:** client stops waiting; does not cancel downstream work by default.

Reviewers must inspect the **exact library and version** to verify which phase a `timeout` setting governs. Never rely on a property named `timeout` without reading its semantics and claim the entire pipeline is protected.

## 5. Threat model of injection-induced query DoS

Elements of a finding:

~~~text
Source:
  request filter, sort, search term, GraphQL AST,
  stored report configuration, queued job, tool proposal

Boundary:
  untrusted data → query grammar / query planner

Sink:
  SQL statement, NoSQL aggregation, search DSL,
  LDAP/XPath filter, reporting engine

Execution identity:
  DB role / search service account / directory bind user

Possible effect:
  long-running query, CPU/memory exhaustion, lock contention,
  connection starvation, high cost, information disclosure

Defenses:
  typed query construction, authz, bounded grammar,
  query timeout, pool/concurrency limits, cancellation,
  safe errors, resource isolation and observability
~~~

Risk can arise **even without successful injection**: a legitimate but overly broad query can still be costly. Conversely, with true SQL injection, query timeouts **cannot stop** a fast unauthorized statement from completing. Always fix the data/syntax root cause first, and use timeouts to bound resources and support resilience.

## 6. Setting targets by SLO and workload instead of one fixed number for every query

Different workloads have different characteristics:

| Operation type | Characteristics | Strategy |
| --- | --- | --- |
| Interactive API ID lookup | Small query, needs low latency | Tight budget, index, and tenant predicate |
| Paginated search | Schema-bound filter/sort | Moderate budget, page size + complexity limits |
| Dashboard aggregation | May scan many rows | Bounded aggregation, cache/materialized views |
| Background report export | Long work, no HTTP wait | Dedicated worker/DB role, separate query timeout |
| Migration/batch maintenance | Approved admin task | Dedicated runbook, elevated role, and monitoring |
| Authentication/ACL lookup | Critical path, low latency | Conservative budget, fail-closed per policy |
| Tool-driven/LLM query | Model proposes params | Fixed operation registry + per-tool budget |

There is no universally right **2-second** or **30-second** threshold. Choose based on historical latency, SLOs, data size, transaction semantics, and backend cancellation capability. Numbers in this lesson are illustrative, **not universal production defaults**.

## 7. End-to-end budgets: deadlines must propagate downstream

Suppose an endpoint's **illustrative budget** is 4,000 ms. One allocation might look like:

~~~text
End-to-end budget                 4000 ms
  Authn / authz / validation       300 ms (budget)
  Connection acquisition           400 ms (budget)
  Query execution                 2200 ms (budget)
  Transform / serialization        500 ms (budget)
  Network / reserve                600 ms (budget)
~~~

This breakdown **illustrates budget allocation** and does not require each step to consume its full slice; when calling a downstream dependency, pass **remaining time**, rather than resetting a fresh 4,000 ms timeout at every hop.

If a request crosses 3 services and each sets an independent 4-second timeout, total execution can drag far too long due to cumulative latency and retries. Prefer propagating an **absolute deadline** or remaining time, reserving margin for cleanup and response writing.

For jobs not bound to an HTTP request, enforce deadlines on the **job lifecycle** with cancellation/expiry instead of holding HTTP connections open.

## 8. Units and clocks: milliseconds are not seconds

A simple but dangerous configuration bug:

~~~text
HTTP timeout config:       milliseconds
DB parameter:              milliseconds or engine-specific
Socket timeout:            seconds in some libraries
Queue visibility timeout:  seconds in some brokers
Feature config:            string "2s" or integer 2000
~~~

Never assume similarly named properties share the same unit. Review:

- Does the API accept `ms`, `s`, a duration string, or an absolute timestamp?
- Does `0` mean **disable timeout** or expire immediately? Library-dependent.
- What does `null/undefined` mean? Is there a default?
- Are negative or overflowing configs rejected?
- Do client and DB engine enforce maximum caps?
- Use a **monotonic elapsed clock** for measuring durations; wall-clock time can jump.
- Keep units consistent in traces/correlation metadata without mixing milliseconds and seconds.

A bug turning `2000 ms` into `2000 s` renders the protection meaningless. Add configuration tests against real runtime environments rather than testing only numeric helper math.

## 9. Client timeout does not equal database cancellation

~~~mermaid
sequenceDiagram
  participant C as Client
  participant A as API
  participant P as Pool/Driver
  participant DB as Database
  C->>A: Request
  A->>P: Query with deadline
  P->>DB: Execute
  Note over C,A: Client stops waiting
  C--xA: Abort / timeout
  A-->>P: Attempt cancel
  P-->>DB: Driver-specific cancel, if supported
  DB-->>P: Cancel acknowledged or result/race
  P-->>A: Known outcome / unknown outcome
  A->>A: Release/cleanup safely
~~~

Several races exist:

- The query finishes before cancel arrives.
- The driver does not support cancellation or lost the connection.
- The DB receives cancel while the statement is committing.
- The TCP socket closes, yet the server keeps working on the request for some time.
- The query aborts, leaving the transaction in an errored/unrolled-back state.
- The client drops off the network, while the backend intentionally continues a durable job per contract.

Therefore, **distinguish cancellation requested, acknowledged, and work actually stopped**. Never claim "the query was stopped" merely because the HTTP request aborted.

## 10. Query timeout does not automatically roll back transactions everywhere

A SQL transaction lifecycle:

~~~text
BEGIN
  statement A
  statement B (timeout/error)
  statement C?
COMMIT / ROLLBACK
~~~

If B times out, the outcome depends on the database and driver:

- In PostgreSQL, a statement error in a standard transaction puts the transaction in an aborted state; `ROLLBACK` is required before reusing the connection, unless managed via savepoints/appropriate transaction semantics.
- In MySQL/InnoDB, **statement rollback and full transaction rollback are not always the same**; understand error types, storage engines, and isolation behavior.
- In distributed services, commit outcomes may be **uncertain** if the client times out while the server is committing.
- In background workflows, external email/storage side effects do not roll back with a database transaction.

Code must define **cleanup, rollback, retry/idempotency, and reconciliation**. Query timeouts prevent runaway execution, not cross-system atomicity.

## 11. Locks and deadlocks: related but distinct timeouts

A statement can hang because of:

- Waiting on a row/table lock held by another transaction.
- A deadlock detected by the database.
- I/O contention or CPU scheduler delays.
- A schema migration holding locks.
- Pool exhaustion before even reaching the DB.
- A transaction staying idle while holding locks after a previous query completed.

Separate:

- **Lock wait timeout:** caps time spent waiting on locks.
- **Statement execution timeout:** caps total statement time per engine semantics.
- **Deadlock detector:** proactively aborts a victim; this is not merely a "timeout".
- **Idle-in-transaction timeout:** protects against connections holding open transactions without activity.
- **Pool wait timeout:** caps waiting for a connection in the application.

Do not fix every symptom by raising `statement_timeout`. If the root cause is a connection leak or lock-holding migration, raising timeouts can **increase** resource retention.

## 12. PostgreSQL: server-side `statement_timeout`

In PostgreSQL, `statement_timeout` sets the maximum duration for a statement; if exceeded, the server cancels the statement. Example configuration:

~~~sql
-- Illustrative: numbers reflect a specific service budget.
SET statement_timeout = '2500ms';

SELECT id, status
FROM orders
WHERE tenant_id = $1 AND id = $2;
~~~

In drivers supporting bound parameters, keep the query structure fixed and never concatenate tenant/order IDs into SQL source. `statement_timeout` **does not replace parameterization**.

In application environments:

- Set sensible defaults per DB role or **managed** session.
- Avoid `SET` on pooled connections if you might forget to reset it; timeouts can leak to subsequent requests.
- Prefer transaction-local `SET LOCAL` or equivalent driver/ORM scoping where appropriate.
- Verify how server roles, poolers (session vs transaction pooling), and prepared statements interact.
- Observe SQLSTATE `57014` (*query_canceled*) per driver/error source; do not assume every `57014` comes from the same timeout type.
- Never turn public timeout responses into leaks of SQL, parameters, or DB topology.
- Avoid setting broad DB-wide timeouts in config without assessing long-running jobs and migrations.

## 13. PostgreSQL: `SET LOCAL` and transaction-scoped timeouts

Node.js example using the `pg` driver **on a dedicated transaction connection**:

~~~js
async function loadReportWithTimeout(pool, principal, reportId) {
  const client = await pool.connect();
  try {
    await client.query("BEGIN");
    await client.query("SET LOCAL statement_timeout = '2500ms'");
    await client.query("SET LOCAL lock_timeout = '400ms'");

    const result = await client.query(
      `SELECT id, title
         FROM reports
        WHERE id = $1 AND tenant_id = $2`,
      [reportId, principal.tenantId]
    );

    await client.query("COMMIT");
    return result.rows[0] ?? null;
  } catch (error) {
    try {
      await client.query("ROLLBACK");
    } catch {
      // ROLLBACK failure: mark connection unhealthy in real code.
    }
    throw error;
  } finally {
    client.release();
  }
}
~~~

In production, **do not return a broken connection to the pool as healthy** if rollback or connection state is untrustworthy; use the driver's release/destroy mechanism. This code only illustrates transaction-local config and bound parameters—it does not replace **pool acquisition** timeouts or HTTP deadlines.

`SET LOCAL` applies within the current transaction; therefore do not run it before `BEGIN` expecting it to persist for a later query. `lock_timeout` should be smaller than `statement_timeout` if you want to isolate lock waits specifically; setting it greater than or equal usually adds no benefit for the same statement.

## 14. PostgreSQL: preventing configuration leaks across connection pools

Pooled connections are reused across requests. If request A runs:

~~~sql
SET statement_timeout = '0';
~~~

in a session without resetting it, request B may inherit the non-default setting. In PostgreSQL, `0` disables `statement_timeout` rather than expiring immediately.

Strategy:

1. Configure appropriate role/database-level default timeouts for the service.
2. For operations with custom budgets, use **transaction-scoped settings** where feasible.
3. Run all statements in a transaction on the **same connection**—never mix `pool.query()` with `client.query()` when session state matters.
4. Manage transactions and pool resources via `try/catch/finally`.
5. If a timeout or I/O error leaves connection state uncertain, **destroy the connection** rather than returning it to the pool as healthy.
6. Test request A timing out followed by normal request B on the same pool; verify no leaked `SET`, no lingering transaction, and no leaked tenant context.
7. With poolers such as PgBouncer, account for session vs transaction pooling semantics when choosing how to apply settings.

**Do not treat an SDK `clientTimeout` flag as proof that the PostgreSQL server received `statement_timeout`.** Inspect effective server settings and run integration tests.

## 15. PostgreSQL: lock timeout, idle transactions, and transaction lifetime

PostgreSQL capabilities that can help depending on version and configuration:

| Mechanism | Target | Limitation |
| --- | --- | --- |
| `statement_timeout` | Limits a single statement | Does not limit a multi-statement workflow |
| `lock_timeout` | Stops a statement waiting too long on locks | Does not stop CPU-heavy execution after acquiring the lock |
| `idle_in_transaction_session_timeout` | Terminates sessions idle inside a transaction | Does not replace a statement deadline |
| `transaction_timeout` on supported PostgreSQL versions | Limits total transaction age | Not available by default in older versions |
| `deadlock_timeout` | Sets wait time before deadlock detection | Not a query execution limit |

`transaction_timeout` **is not present in all older PostgreSQL releases**; verify exact version and documentation before relying on it. Some parameters are governed by cluster or managed-service policy.

Mis-scoped timeouts can cancel migrations or maintenance jobs. **Runtime API roles** and **migration/admin roles** should carry separate budgets; never grant unlimited runtime timeouts to the API merely for operational convenience.

## 16. PostgreSQL: handling timeout errors accurately

In PostgreSQL, SQLSTATE `57014` indicates a canceled query, which may stem from `statement_timeout` or cancellation by caller/administrator. Do not assume every `57014` proves an intentional DoS attack.

The application should:

- Map driver errors to a stable **domain error category** such as `QUERY_TIMEOUT` when evidence shows a timeout.
- Distinguish `POOL_WAIT_TIMEOUT`, `LOCK_WAIT`, `QUERY_CANCELLED`, and `REQUEST_DEADLINE_EXCEEDED` in internal telemetry when available.
- Never include SQL text, bind params, stack traces, or tenant identifiers in public errors.
- Roll back or clean up transactions and connections into a safe state.
- Never blindly retry write operations when the outcome is uncertain.
- Check whether response streaming is still valid if the request has already aborted.
- Use tracing to inspect query class and duration without logging raw user query text.

**A SQLSTATE name is not an error-handling policy.** Cleanup ordering and state safety matter more than formatting a friendly error message.

## 17. MySQL: execution timeouts do not cover every statement type

MySQL offers `max_execution_time` and the `MAX_EXECUTION_TIME` optimizer hint in supported versions/configs. Crucially, this is **not a universal timeout for every statement type**; MySQL documents it primarily for eligible **read-only `SELECT` statements**.

Illustrative example:

~~~sql
-- Set session limit in milliseconds per service policy.
SET SESSION max_execution_time = 2500;

SELECT id, status
FROM orders
WHERE tenant_id = ? AND id = ?;
~~~

For updates, deletes, or stored routines, **verify specific semantics and use complementary budget mechanisms**. Never reason:

~~~text
max_execution_time is enabled
→ All INSERT/UPDATE/DELETE and all lock waits will be canceled
~~~

That conclusion is false. You must also consider `innodb_lock_wait_timeout`, engine/version-specific transaction or connection timeouts, and concurrency caps.

Proper prepared parameters and tenant scoping remain mandatory. Even a `SELECT` query that times out **may have consumed significant resources before stopping**.

## 18. MySQL: distinguishing lock wait from connection/session behavior

`innodb_lock_wait_timeout` in InnoDB governs waiting on row locks in supported situations; **it is not by default a full-transaction deadline or a limit on every lock type**.

Consequences:

- A statement may roll back on a lock wait timeout, while the enclosing transaction does not necessarily roll back under every configuration.
- The application must decide whether to roll back the transaction or retry the unit of work with **idempotency** and backoff.
- `Lock wait timeout exceeded` does not automatically imply SQL injection or intentional DoS.
- Using **session-scoped settings** with connection pools requires proper reset management so settings do not leak across requests.
- Server-side execution timeouts and driver socket/read timeouts are independent.
- DDL/migrations have different policies and impacts from read-only queries; do not apply one blanket setting across all workloads.

Exact error codes and SQLSTATE mappings must be checked on your actual driver and MySQL/MariaDB/engine version; never build handlers solely around substring matching on `error.message`.

## 19. MongoDB: `maxTimeMS` for eligible operations

MongoDB supports time limits on many query operations, notably **`maxTimeMS`** (milliseconds). Example using the Node.js MongoDB driver with schema-validated inputs:

~~~js
async function findOwnOrders(collection, principal, status) {
  if (status !== "PAID" && status !== "DRAFT") {
    throw new Error("Invalid status");
  }

  return collection.find(
    {
      tenantId: principal.tenantId,
      status
    },
    {
      projection: { _id: 1, status: 1, totalCents: 1 },
      limit: 50,
      maxTimeMS: 2500
    }
  ).toArray();
}
~~~

Check the documentation for your **actual driver and version** to confirm option placement and supported operations. Some operations have different timeout semantics; `maxTimeMS` does not guarantee an exact wall-clock cap or instant halt in every scenario.

Even more importantly:

- Never pass raw `req.body.filter` to `find`, because operator injection can execute **before the deadline**.
- `tenantId` must come from a verified principal.
- Cap projection, sort, page size, and aggregation complexity.
- Understand cursor/`getMore` behavior rather than assuming a timeout on `find` covers the entire stream.
- Enforce per-query/per-service concurrency and resource caps.
- Separate deadline errors from invalid filters, authz failures, and backend outages.

## 20. MongoDB: cursors, aggregations, and full-operation timeouts

An API may perform:

~~~text
find/aggregate
  → create cursor
  → fetch batch 1
  → fetch batch 2
  → transform each document
  → stream output to client
~~~

A single command's time limit is not automatically an **end-to-end deadline** across full cursor consumption and response serialization. Check:

- `maxTimeMS` placement across applicable commands and driver scopes.
- Cursor batch size and caps on total documents/bytes consumed by the app.
- What timeout/cancellation behavior applies to `getMore`.
- Whether client abort closes the cursor and releases pool resources.
- Whether aggregation stages like `$sort`, `$group`, or `$lookup` incur heavy memory/CPU costs.
- Whether timeouts propagate across remote shards/search pipelines in your version.
- For large exports, move to a background job with dedicated deadlines/quotas instead of an unbounded HTTP stream.

A safer pattern: **bounded query plan + backend timeout + app iteration deadline + cursor cleanup**. Never just call `.limit(100)` and assume the query only ever reads 100 documents.

## 21. ORMs and query builders: which timeout API does what?

ORMs and query builders do not share one uniform timeout property. You may encounter:

- Timeout covering only **pool acquisition**.
- Timeout on the ORM promise/client wrapper.
- Settings sent to the database session.
- Driver-level socket/read timeout.
- A query-cancellation token or `AbortSignal`.
- An ORM-enforced transaction timeout.
- Raw query APIs that ignore options passed to the query builder.

Conceptual example:

~~~ts
type QueryBudget = {
  deadlineEpochMs: number;
  maxRows: number;
};

async function listOrders(
  principal: Principal,
  filters: AllowedFilters,
  budget: QueryBudget
) {
  const remainingMs = budget.deadlineEpochMs - Date.now();
  if (remainingMs <= 0) throw new DeadlineExceededError();

  return orderRepository.listVisible({
    principal,
    filters,
    limit: Math.min(budget.maxRows, 100),
    timeoutMs: remainingMs
  });
}
~~~

Here `timeoutMs` is an **application-owned repository adapter contract**, not a claim that every ORM natively honors a property with that name. The adapter must **translate it to the actual mechanism** of the driver/DB, backed by integration tests.

Use `Date.now()` when passing **absolute expiry** across clock-synchronized services; for measuring elapsed time within a single process, prefer a monotonic clock to avoid wall-clock jumps. Validate caller deadlines and never trust arbitrarily large `timeoutMs` values sent by clients.

## 22. Java/JDBC and query/transaction timeouts

In Java JDBC, `Statement.setQueryTimeout(int seconds)` is defined by the API; **the unit is seconds** and drivers decide how cancellation is implemented within spec limits. Illustrative example:

~~~java
try (PreparedStatement stmt = connection.prepareStatement(
    "SELECT id FROM orders WHERE tenant_id = ? AND id = ?"
)) {
    stmt.setQueryTimeout(3);
    stmt.setString(1, principal.tenantId());
    stmt.setString(2, orderId);
    try (ResultSet rs = stmt.executeQuery()) {
        if (rs.next()) {
            return rs.getString("id");
        }
    }
}
return null;
~~~

If you use `setQueryTimeout(3)`, test it against the **actual running driver + DB** to confirm whether it cancels the server statement, especially across proxies/networks. `Connection.setNetworkTimeout` is a different mechanism and **not identical** to execution timeout.

When using transaction managers/frameworks like Spring, verify transaction timeout propagation and semantics; a service-level annotation does not automatically cover stored procedures or every asynchronous query.

## 23. GraphQL: query depth/cost and resolver deadlines

A GraphQL query can be schema-valid yet very expensive:

~~~graphql
query($id: ID!) {
  order(id: $id) {
    id
    customer { id }
    lines {
      id
      product { name }
    }
  }
}
~~~

This example is benign; real cost depends on resolvers and data sources. For GraphQL:

- Enforce depth, alias, field complexity, and pagination/page-size limits.
- Give resolvers a budget derived from the **overall request deadline**, rather than resetting a fresh timeout per field.
- Scope DataLoader batching and DB queries by tenant/user.
- Distinguish static query-cost estimators from **actual runtime cost**.
- Propagate cancellation when the client aborts or the overall budget expires.
- Never turn raw GraphQL `args.filter` into SQL/NoSQL structure.
- Return safe errors/extensions without leaking DB queries.
- Test schema, resolvers, and authz together so new rules do not break data access controls.

**Query timeouts do not replace query complexity validation.** A request with many small fields can still blow the budget if every resolver gets its own separate timeout.

## 24. Search/analytics DSLs: constrain query structure before execution time

Search engines like Elasticsearch/OpenSearch and analytics stores offer query/request timeout settings depending on API and version. Yet a DSL allowing arbitrary operators, scripts, wildcards, or expressions can still impose severe load.

A contract should constrain operations:

~~~json
{
  "operation": "SEARCH_ORDERS",
  "filters": {
    "status": "PAID"
  },
  "sort": "NEWEST",
  "pageSize": 30
}
~~~

Do not expose raw JSON query DSLs if callers only need business filters. Use a server-owned AST/allowlist to:

- Restrict allowed fields and operators.
- Reject unsupported scripted queries or wildcards.
- Cap query complexity, indexes, max hits, and aggregations.
- Attach tenant/ACL filters server-side.
- Enforce backend query timeouts and per-tenant concurrency.
- Use circuit breakers/resource budgets for expensive aggregations.
- Avoid exposing internal query errors or index metadata to clients.

A timeout may abort an expensive backend query, but **does not recover resources already spent**; combining pre-execution cost limits is essential.

## 25. Timeouts in internal services: gRPC/HTTP propagation

A request may traverse:

~~~mermaid
sequenceDiagram
  participant U as Client
  participant G as API gateway
  participant S as Service A
  participant R as Report service
  participant DB as Database
  U->>G: Search request
  G->>S: Verified principal + deadline
  S->>R: Scoped operation + remaining budget
  R->>DB: Bounded query + server timeout
  DB-->>R: Rows / cancel / timeout
  R-->>S: Result or safe error
  S-->>G: Domain response
  G-->>U: API result
~~~

Principles:

1. An incoming client deadline **must never exceed server policy**.
2. Downstream calls receive **remaining budget**, never a longer fresh deadline.
3. Reserve margin for response serialization and cleanup.
4. Enforce user/tenant authorization at the service owning the resource.
5. Propagate cancellation via SDK/transport support while keeping DB-side enforcement.
6. Propagate tracing correlation IDs across hops without putting raw SQL or PII into span names.
7. With retries, never **multiply the full budget**.
8. Keep mesh/proxy/gateway timeouts aligned with app/DB timeouts so the front layer does not time out while the backend keeps running long work.

## 26. Never treat a client-provided timeout as permission to expand resources

An API receives:

~~~json
{
  "filter": {"status": "PAID"},
  "timeoutMs": 3600000
}
~~~

If the server blindly uses the request's `timeoutMs` as the statement timeout, the caller can raise its own resource ceiling. A better design:

~~~ts
const QUERY_BUDGETS_MS = Object.freeze({
  LOOKUP_ORDER: 1000,
  LIST_ORDERS: 2500,
  PREVIEW_REPORT: 5000
});

function effectiveTimeoutMs(
  operation: keyof typeof QUERY_BUDGETS_MS,
  requestRemainingMs: number
) {
  const policyMs = QUERY_BUDGETS_MS[operation];
  if (!Number.isFinite(requestRemainingMs) ||
      requestRemainingMs <= 0) {
    throw new Error("Deadline exceeded");
  }

  return Math.max(
    1,
    Math.floor(Math.min(policyMs, requestRemainingMs))
  );
}
~~~

These values are **illustrative**. In real code, verify `operation` is in an allowlisted enum and compute `requestRemainingMs` from a trusted server-side deadline. If the client requests a shorter timeout for UX reasons, the server may **reduce** the budget; never allow increasing it above policy.

## 27. Pool starvation: waiting for a connection is not yet a query timeout

With a finite connection pool:

~~~text
Many incoming requests
  → Pool wait queue
  → Limited active connections
  → Database statements
~~~

If queries hold connections too long, the pool queue grows and new requests time out **before any query begins**. Blindly raising pool size can shift the bottleneck from the application to the DB, making things worse.

Controls:

- Size max pool capacity based on DB capacity, app instance count, and workload.
- Enforce bounded acquisition wait times and bounded queues.
- Enforce per-principal/tenant concurrency/rate caps so one tenant cannot monopolize the pool.
- Enforce server-side query timeouts with cancellation to release connections quickly.
- Clean up cursors and streams in `finally`.
- Never hold DB connections while waiting on LLMs, email, HTTP calls, or user interaction unnecessarily.
- Separate pools/DB roles for interactive queries vs background reports where justified.
- Track `pool_active`, `pool_idle`, `pool_waiting`, `pool_acquire_duration`, and `query_duration`.

A **pool wait timeout** does not prove expensive SQL injection is occurring; it can stem from leaks, locks, network outages, or background job surges. Diagnose accurately before tuning timeouts.

## 28. Little's Law: why slow queries inflate waiting work

A rough quantitative model uses:

\[
L = \lambda W
\]

Where:

- \(L\) is the average number of work items in the system in steady state.
- \(\lambda\) is the average arrival/completion rate (in matching time units).
- \(W\) is the average time a request stays in the system.

For illustration, in a steady system receiving 20 requests/s averaging 0.1 s each, average in-flight requests are roughly 2. If a path slows to 2 s at the same arrival rate, average in-flight work rises to around 40. This is **not a direct connection pool sizing formula**, because a request may hold a connection for only part of its lifetime and traffic is bursty.

Practical lesson: **raising max wait times does not fix the root cause when arrival rate exceeds capacity**. Combine timeouts, concurrency limits, backpressure, query optimization, and reducing expensive query shapes.

## 29. Retry storms: request timeouts can multiply query volume

An uncontrolled chain:

~~~text
Client timeout after 2 s
  → retry 1
  → retry 2
  → retry 3
  → each backend query runs 10 s
  → DB concurrency multiplies
~~~

Key safeguards:

1. Cap retry counts and total retry budget.
2. Never retry once the **deadline has expired**.
3. Retry only transient errors on compatible operations.
4. Use exponential backoff + jitter per policy.
5. Restrict retries to **one layer** across gateway/SDK stacks to prevent retry multiplication.
6. Use idempotency keys and reconciliation for writes/side effects.
7. Use circuit breakers/backpressure to shed work when dependencies are overloaded.
8. Monitor `retry_attempts` and **backend query invocations**, not only HTTP request counts.

When a database query keeps running after a client timeout, retries pile up additional work even though the caller thinks the first call failed. This is why both query cancellation and DB-side timeouts are necessary.

## 30. For write queries, timeouts can leave outcomes uncertain

Consider an API updating order status:

~~~text
API sends UPDATE
  → DB applies data change
  → network times out before API receives response
~~~

The application cannot conclude whether the `UPDATE` rolled back without verifying transaction outcome. Blind retries can:

- Double-deduct inventory or double-charge costs.
- Send notifications or emails twice.
- Re-execute a business transition that is no longer valid.
- Hold locks or trigger new deadlocks.
- Cause divergence between the DB and external services.

Mitigations:

- Wrap an appropriate unit of work in a **transaction** and roll back on confirmed errors.
- Require an **idempotency key** bound to user/operation/resource/request body when writes may be retried.
- Use **unique constraints and version/precondition checks** to prevent duplicates.
- When timing out during commit, **reconcile state** via a safe status query rather than blindly re-issuing the write.
- For external side effects, consider the outbox pattern and idempotent consumers.
- Re-verify row count, tenant/owner scope, and authorization on both original and retry paths.
- Test failures at multiple points (pre-send, mid-query, post-commit) in isolated environments.

**Query timeouts do not provide exactly-once semantics.** They bound wait time, not distributed transaction uncertainty.

## 31. Cancellation propagation from HTTP `AbortSignal`

In Node.js, `AbortController`/`AbortSignal` can carry deadlines/cancellation to APIs **if those APIs support it**. The example below illustrates orchestration, without claiming a specific DB driver cancels automatically:

~~~js
async function runBoundedLookup(repository, principal, id, signal) {
  if (signal.aborted) {
    throw new Error("Request cancelled");
  }

  // The repository adapter MUST be implemented to honor signal,
  // or configure statement timeout at the DB.
  const controller = new AbortController();
  const timer = setTimeout(
    () => controller.abort(new Error("Deadline exceeded")),
    2500
  );

  try {
    return await runBoundedLookup(
      repository, principal, id, controller.signal
    );
  } finally {
    clearTimeout(timer);
  }
}
~~~

**Do not use `Promise.race` with a timer and conclude the query was canceled.** `Promise.race` may simply stop awaiting while underlying DB work keeps running. Verify that the repository/driver honors the signal, plus server-side timeouts and connection/transaction cleanup.

When an HTTP client disconnects, the application can proactively abort downstream calls **if the request no longer needs to continue**; however, for accepted durable jobs with an async contract, disconnect does not automatically mean cancel. Distinguish user-facing requests from durable work.

## 32. Proper cancellation must not leak connections or transactions

Steps to track:

~~~mermaid
flowchart TD
  D["Deadline/abort fired"] --> S["Signal cancellation to driver"]
  S --> A{"Cancellation confirmed?"}
  A -->|"Yes"| R["Rollback/reset connection state"]
  A -->|"No / unknown"| X["Mark connection unusable if needed"]
  R --> P["Release healthy connection"]
  X --> P2["Destroy connection, reconcile state"]
  P --> M["Safe error + metric"]
  P2 --> M
~~~

Actual mechanics depend on the DB and driver:

- Client cancellation may use **a separate control connection** or protocol-level cancel packet.
- Drivers may not support cancellation or may not distinguish server completion from cancellation.
- After network errors, connection state may be **untrustworthy**.
- Aborted transactions require `ROLLBACK` before reuse.
- Cursors must be closed; streams must be disposed.
- Query results arriving after abort may be discarded per request state, but side effects must be reconciled.
- Avoid double-release and races when cancellation, response, and cleanup occur close together.

Integration tests should monitor pool active/waiter counts across many cancellations to catch resource leaks.

## 33. Background queries and exports: do not use HTTP timeouts as job lifecycles

A long export should not keep an HTTP request open for minutes hoping a timeout protects it. Pattern:

~~~mermaid
flowchart LR
  U["User requests export"] --> API["Validate + authorize + enqueue"]
  API --> A["202 Accepted + jobId"]
  API --> Q["Queue"]
  Q --> W["Worker: job TTL + query timeout"]
  W --> DB["Scoped DB read / export"]
  W --> ST["Private storage + result"]
  ST --> POLL["Authorized status/download endpoint"]
~~~

Requirements:

- Cap or throttle concurrent jobs per tenant.
- Set a job deadline and **operation sub-deadlines**.
- Enforce worker resource limits and retry budgets.
- Enforce DB read role and tenant/owner scope, never raw query source.
- Align queue visibility/lease timeouts with processing time and heartbeats.
- Ensure idempotency for exports and object storage writes.
- Cap rows/bytes/format and enforce download authorization.
- Support policy-driven job cancellation covering both pending and running states.
- When a job times out, record explicit states (`TIMED_OUT`, `CANCELLED`, `FAILED`, `RETRYING`), never marking it completed.
- Never leak query text, raw report parameters, or private paths.

**Moving an HTTP request to a background job does not solve DoS** if workers run unconstrained and queues can fill without bounds.

## 34. Query timeouts in SQL/NoSQL injection paths: defense in depth

An unsafe search route:

~~~js
// Dangerous: client input directly becomes query structure.
const filter = req.body.filter;
const result = await collection.find(filter).toArray();
~~~

Adding:

~~~js
collection.find(filter, {maxTimeMS: 2500});
~~~

may bound some execution work, but **does not fix NoSQL operator injection**.

Correct approach:

1. Parse JSON against a schema with `additionalProperties: false` or equivalent strictness.
2. Enforce typed domain enums and ranges.
3. Never allow raw keys, operators, or SQL fragments into the query.
4. Attach tenant/resource authorization from the verified principal.
5. Build a server-owned query structure with bound parameters/typed APIs.
6. Apply policy-defined backend query timeouts.
7. Apply pool/concurrency/rate limits and paging/row/size budgets.
8. Handle cancellation, rollback, and safe error mapping.
9. Run regression tests with synthetic data against a real integration DB.

**An unauthorized query can easily complete below the timeout**, so time limits never replace authorization or injection prevention.

## 35. Time budgets for OS commands, templates, XPath/LDAP, and parsers

Although this lesson focuses on query timeouts, **other interpreters** share similar time/resource semantics:

| Interpreter | Risk | Limits to inspect |
| --- | --- | --- |
| OS command | Process holds CPU/files/FDs | Spawn timeout, kill grace period, OS cgroups/UID |
| Template engine | Loops/recursion/helpers exhaust resources | Render time, depth, output bytes, helper quotas |
| LDAP directory | Overly broad filter, network hang | Search time/result size limits, bind role |
| XPath/XML | Expensive expression, entity expansion | Parser limits, execution budget, external entities disabled |
| CSV/PDF renderer | Huge input, memory/IO exhaustion | File/row/output caps, timeouts |
| GraphQL/resolver | Nested queries, N+1 fan-out | Complexity budgets, per-operation timeout |
| LLM tool executor | Repeated searches/calls | Tool-call quota, call deadline, action allowlist |

Do not equate an **outer wrapper timeout** with the underlying interpreter actually stopping. If a renderer runs in a subprocess, enforce process timeouts and manage child trees, temp files, non-privileged identities, and output caps per OS/engine.

## 36. LLM agents and tool-driven queries: deadlines do not grant authority

An agent may propose an action:

~~~json
{
  "tool": "search_reports",
  "arguments": {
    "reportType": "MONTHLY",
    "limit": 30
  }
}
~~~

The backend must ensure:

- Model output is only a **proposal**, never authority.
- Schema, operation registry, and `reportType`/`limit` enums/ranges are validated.
- Principal/tenant/resource/action authorization is verified inside the tool executor.
- The server chooses timeout/concurrency budgets per tool code, never from model text.
- Total tool calls, retries, and LLM token budgets are capped.
- Query adapters use typed/parameterized backend queries, never raw model-generated SQL.
- User task cancellation stops the workflow while handling already-accepted side effects explicitly.
- Structured audits log `toolCode`, decision, and duration without logging full prompts or private documents.

**Prompt injection can coerce a model into proposing expensive work**, so abuse controls must live in the policy/tool gateway. Telling the model in a prompt "do not run long queries" does not replace backend timeouts.

## 37. Allocating query budgets by user, tenant, and system

A policy can distinguish:

~~~text
Principal type:
  end user / background service / privileged maintenance

Operation:
  ORDER_LOOKUP / ORDER_SEARCH / REPORT_EXPORT

Budgets:
  max query duration
  max concurrent operations
  max pages/rows/bytes
  max retries and job TTL

Context:
  authenticated tenant + resource scopes
  feature flag / incident mode
~~~

Limits typically need to be **tighter on customer-controlled inputs**, while never treating `admin` as unlimited. High-privilege service accounts can become **confused deputies** if untrusted input triggers queries without business authorization.

In multi-tenant systems, a noisy tenant's traffic spike must not exhaust all pool connections. Use queue isolation, token buckets, per-tenant semaphores, or workload-specific DB pools as needed.

**Least privilege** remains a separate layer: DB roles should access only necessary tables/fields/operations; timeouts cap duration, they do not make overly broad read/write privileges safe.

## 38. How rate limiting, load shedding, and circuit breakers work together

Role comparison:

| Control | What it blocks | What can still slip through |
| --- | --- | --- |
| Request rate limit | Too many requests from a caller | A single very expensive query |
| Concurrency limit | Too many simultaneous queries | A long-running query occupying one slot |
| Query timeout | Queries running/waiting past deadline | Many short queries and fast side effects |
| Complexity/AST limit | Dangerous query shapes pre-execution | Bad indexes or legitimate data skew |
| Circuit breaker | Continuing DB calls when dependency is failing | Queries already inside the DB |
| Load shedding | Dropping excess work under overload | Stored/background jobs |
| Read replica/isolation | Isolating critical traffic impact | Replicas can still saturate |
| Authorization | Out-of-scope queries | Authorized queries that are expensive |
| Data/syntax separation | Query-source injection | Valid queries can still be costly |

Effective defense is **compositional**: shrink the input space first, cap concurrency and cost, enforce backend timeouts/cancellation, and control errors/retries to avoid self-amplification.

## 39. Error handling: separating timeouts from other faults and returning safe responses

Errors arise at multiple layers:

| Source | Application error category | Interpretation |
| --- | --- | --- |
| Pool lacked free connection in time | `POOL_ACQUIRE_TIMEOUT` | Query may never have been sent |
| DB statement exceeded budget | `QUERY_TIMEOUT` | Backend may have canceled the statement |
| Lock wait exceeded limit | `LOCK_WAIT_EXCEEDED` | Another transaction is blocking |
| Request/client deadline expired | `REQUEST_DEADLINE_EXCEEDED` | Backend may still be executing |
| App sent cancel on user abort | `QUERY_CANCELLED` | Need to know acknowledgment state |
| Network/read timeout | `BACKEND_OUTCOME_UNKNOWN` | Cannot assume query rolled back |
| Rate/concurrency cap reached | `RESOURCE_LIMIT_EXCEEDED` | Can reject before hitting sink |
| DB authz/permissions failure | `RESOURCE_NOT_AUTHORIZED` | Not a time budget issue |

Never copy `error.message`, SQL text, bind values, connection strings, stack traces, or raw driver errors into HTTP responses. A safe public response:

~~~json
{
  "code": "QUERY_TEMPORARILY_UNAVAILABLE",
  "message": "Unable to complete the request at this time.",
  "requestId": "req_test_7c9d"
}
~~~

HTTP status depends on contract: `504 Gateway Timeout` usually reflects gateway/downstream timeout semantics; `503 Service Unavailable` can signal temporary backend unavailability; `429 Too Many Requests` fits rate/quota limits. Do not mechanically map every query timeout to `504`, and never leak DB/lock details that help callers probe internals.

## 40. Observability: knowing which layer timed out

A low-data structured event:

~~~json
{
  "event": "db.query.budget_exceeded",
  "operationCode": "ORDER_SEARCH",
  "queryShapeId": "orders-search-v3",
  "reasonCode": "STATEMENT_TIMEOUT",
  "durationBucketMs": "2000-3000",
  "poolWaitBucketMs": "0-50",
  "requestId": "req_test_7c9d",
  "backendRole": "read_api"
}
~~~

Key practices:

- `queryShapeId` comes from a **server-owned registry**, never raw caller-supplied query text.
- `operationCode`, error categories, and duration buckets use allowlisted values.
- Use histograms/counters for queue time, pool acquisition, statement time, cancellation attempts, and completed/unknown outcomes.
- Per-tenant metrics require access control and cardinality/sensitivity limits; avoid raw tenant IDs in public metric labels.
- Logs and traces **must not record full SQL, parameters, JWTs, prompts, secrets, or emails** by default.
- Distributed tracing from request to DB/worker helps debugging, though correlation IDs never grant authorization.
- Monitor `pool_waiters`, active connections, idle-in-transaction counts, lock waits, and retry counts.
- Proof of server cancellation must come from DB/driver events and metrics, not only browser timeout logs.

A drop in dashboard timeouts after raising a limit can be a **bad sign** if resource consumption climbed; watch throughput, tail latency, CPU/IO, and pool saturation together.

## 41. Runbook for sudden query timeout spikes

A safe procedure:

~~~text
1. Detect:
   Timeout rate, p95/p99 latency, pool wait, DB CPU/IO,
   lock waits, active statements, retry counts.

2. Scope:
   Which queryShapeId, operation, service, version,
   tenant/workload class, region, and recent changes?

3. Classify:
   Pool exhaustion / blocking lock / slow plan /
   workload spike / network issue / unsafe query shape.

4. Contain:
   Reduce concurrency, shed load, disable custom queries
   or high-risk features if injection/DoS is suspected;
   do not indiscriminately terminate transactions.

5. Investigate:
   Use safe query stats/plans and authorized DB tooling;
   preserve minimal telemetry; avoid sensitive raw payload logs.

6. Remediate:
   Fix data-to-syntax paths, query shapes, indexes, resource
   limits, transaction scopes, pool leaks, and retry loops.

7. Verify:
   Regression + integration tests on isolated fixtures,
   verify cancellation/rollback/pool health.

8. Recover:
   Staged rollout, observability, rollback/forward-fix plan.
~~~

Never run "heavy test queries" directly against production to prove a timeout works. When terminating a specific query/transaction is necessary, follow an **authorized runbook**, identify the exact PID/session/workload, and assess side effects first.

## 42. Unit test: server policy bounds time per operation

A test using `node:test` and plain JS:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

const BUDGETS_MS = Object.freeze({
  ORDER_LOOKUP: 1000,
  ORDER_SEARCH: 2500,
  REPORT_PREVIEW: 5000
});

function queryTimeoutMs(operation, remainingMs) {
  if (!Object.hasOwn(BUDGETS_MS, operation)) {
    throw new Error("Unknown operation");
  }
  if (!Number.isFinite(remainingMs) || remainingMs <= 0) {
    throw new Error("Deadline exceeded");
  }

  return Math.max(
    1,
    Math.floor(Math.min(BUDGETS_MS[operation], remainingMs))
  );
}

test("caller cannot inflate operation budget", () => {
  assert.equal(queryTimeoutMs("ORDER_LOOKUP", 999999), 1000);
  assert.equal(queryTimeoutMs("ORDER_LOOKUP", 150), 150);
});

test("unknown operation and expired deadline are rejected", () => {
  assert.throws(() => queryTimeoutMs("RAW_SQL", 1000));
  assert.throws(() => queryTimeoutMs("ORDER_SEARCH", 0));
  assert.throws(() => queryTimeoutMs("ORDER_SEARCH", NaN));
});
~~~

This tests the **budget policy**, not whether the driver or DB obeys it. Pair with repository adapter and real DB integration tests proving the limit is enforced at **backend execution**, not merely by the app stopping its wait.

## 43. Unit test: data binding stays intact alongside timeouts

A repository adapter can receive the budget via a dedicated options object:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

async function lookupOrder(db, principal, id, budgetMs) {
  return db.query(
    `SELECT id FROM orders
       WHERE tenant_id = $1 AND id = $2`,
    [principal.tenantId, id],
    {timeoutMs: budgetMs}
  );
}

test("query path preserves syntax regardless of value", async () => {
  const captured = [];
  const fakeDb = {
    async query(sql, values, options) {
      captured.push({sql, values, options});
      return {rows: []};
    }
  };

  const principal = {tenantId: "tenant_A"};
  const id = "O'Reilly {{ 7 * 7 }}";
  await lookupOrder(fakeDb, principal, id, 2500);

  assert.equal(captured.length, 1);
  assert.ok(!captured[0].sql.includes(id));
  assert.deepEqual(captured[0].values, ["tenant_A", id]);
  assert.equal(captured[0].options.timeoutMs, 2500);
});
~~~

**This uses an application-defined mock repository API**, not a claim that Node `pg` supports `db.query(sql, values, {timeoutMs})` with identical semantics. A production adapter must translate `timeoutMs` into a supported driver/DB mechanism, preserve SQL parameter binding, and pass integration tests.

Test both invariants simultaneously: **time is bounded by policy** and **untrusted values never alter SQL structure**.

## 44. PostgreSQL integration test: does the timeout actually happen at the server?

In an **isolated test database** with an authorized role, you can use a synthetic timed query that avoids touching real data:

~~~sql
BEGIN;
SET LOCAL statement_timeout = '100ms';
SELECT pg_sleep(0.3);
ROLLBACK;
~~~

This is an **illustrative fixture for an authorized test environment**, never to be run in production. With these settings, the statement is expected to be canceled before `pg_sleep` finishes when server enforcement is active. After an error inside a transaction, the test harness must issue `ROLLBACK` so the connection can be safely reused.

A proper test should:

1. Connect using the application DB role or an equivalent test role.
2. Apply the server-side timeout inside the transaction via the implementation mechanism.
3. Execute a synthetic query expected to exceed the threshold.
4. Assert the **server error category/SQLSTATE and elapsed bound** within CI timing tolerance.
5. Roll back and verify connection state/reset.
6. Run a subsequent simple bound query to confirm the pool remains healthy.
7. Verify zero lingering active statements or resource leaks after cancellation.

Avoid overly tight wall-clock assertions in CI due to scheduler and DB jitter. Pick fixtures with comfortable margins, and never run DoS/load tests against shared databases.

## 45. Integration test: timeout inside a write transaction and rollback

A test must prove **zero unauthorized partial state**:

~~~text
Given:
  synthetic account A with balance/state x
  transaction using app role and scoped authorization
  one statement within transaction reaches timeout

When:
  repository reports timeout

Then:
  code performs ROLLBACK/marks transaction aborted
  state remains consistent with transaction semantics
  connection is usable or destroyed safely
  no external notification/email is sent from failed path
  retry policy does not duplicate the business operation
~~~

Design notes:

- Use DB fixtures and deterministic lock/test synchronization rather than flaky timing races.
- Run in an isolated environment—never touch production rows or `UPDATE` real data.
- Assert both **before/after DB state** and **outbound action spies**.
- Test retries after timeout/commit uncertainty using idempotency keys.
- If using an outbox, assert outbox records publish/commit with exact semantics.
- Query the verification state on a separate connection from the aborted one.

A test that checks only exception messages without verifying database state **does not prove safe rollback**.

## 46. Testing client abandonment: does the backend actually stop?

An end-to-end test outline:

~~~text
Given:
  test request with a known slow DB operation
  app/driver supports cancellation and server timeout
  tracing captures queryShapeId and operation duration

When:
  client aborts request before DB operation finishes

Then:
  application propagates cancellation where appropriate
  database stops statement by cancellation or timeout budget
  worker does not start unnecessary dependent tasks
  pool connection/transaction released or invalidated safely
  no unauthorized side effects occur
~~~

If the driver lacks cancellation support, **server-side query timeout is the minimum safeguard** bounding residual execution; verify it via DB telemetry. A client-side `AbortController` may only abort `fetch`, **leaving the server query running** unless the backend wires cancellation through.

Do not equate **an error response** with **successful cancellation**. Keep observing active DB queries, pool resources, and side effects after the request closes.

## 47. Testing against retry storms and pool starvation

A **bounded, authorized** load test suite should verify:

- Concurrency caps are enforced before acquiring a DB connection.
- When the pool is full, new requests are rejected or **boundedly queued**, never accumulating indefinitely.
- Pool acquisition timeouts return safe errors without leaking queries, stacks, or connection strings.
- After query timeouts, connections and transactions are cleanly disposed/reset.
- Expired request deadlines stop further retries.
- Retry attempts per operation stay within budget.
- Clients/UI do not immediately retry infinitely on `429/503/504`.
- One tenant cannot exhaust total capacity if the architecture enforces per-tenant isolation.
- P95/p99 and error rates are monitored, not only aggregate averages.
- Changing timeouts does not trigger a **thundering herd** when many requests expire simultaneously.

Use a **small number of concurrent synthetic requests** with clean shutdown/cancellation against an isolated DB; this is a **resilience test**, never an attempt to overload an unauthorized system.

## 48. Case studies: diagnosing timeout failures by scenario

**A — HTTP returns 504 after two seconds, yet DB CPU keeps climbing.**

*Analysis:* The gateway/client timed out, but the backend query likely kept running. Verify DB-side statement timeouts, cancellation propagation, and retry behavior.

**B — A MongoDB search endpoint sets `maxTimeMS`, yet slows down under concurrent users.**

*Analysis:* Per-query time limits do not replace concurrency/rate limits, proper indexes/query shapes, or pool capacity. Also check for raw filter objects and missing tenant scoping.

**C — PostgreSQL `statement_timeout` was `SET` on a session, and later unrelated requests time out too early.**

*Analysis:* Session state leaked across the pool. Use transaction-local settings or proper role defaults and driver-appropriate cleanup/reset.

**D — Report export uses only an HTTP timeout, and the worker still generates the file after the browser closes.**

*Analysis:* This may be intentional if exports are durable jobs; ensure a job deadline, explicit cancellation contract, idempotency, and separate status tracking.

**E — An `UPDATE` inside a transaction hits a network timeout; the client retries and creates duplicate events.**

*Analysis:* Uncertain outcome combined with missing idempotency. Check commit state, outbox/external effects, and retry policy.

**F — An LLM tool proposes an expensive query due to document content.**

*Analysis:* Prompt injection only succeeds in causing impact if the executor permits it. Tool policy must bound action/resource/query shape with server-owned timeouts and quotas.

**G — A team raises query timeout from 3 to 30 seconds; errors drop, yet throughput collapses.**

*Analysis:* Longer timeouts hold connections longer, inflating queues. Inspect capacity, query plans, CPU/locks, concurrency, and user SLOs rather than error counts alone.

**H — An application strips all quotes from search terms to prevent injection-related query timeouts.**

*Analysis:* Mangling valid input neither fixes query concatenation nor limits query complexity. Use bound values, typed query structures, and resource limits.

## 49. Anti-patterns in timeout design

| Anti-pattern | Why it fails | Replacement |
| --- | --- | --- |
| Only setting a gateway timeout | DB can keep running | DB-side statement timeout + cancellation |
| `Promise.race` with a timer | Stops waiting, does not necessarily stop work | Driver cancel + server budget |
| Letting clients pick huge timeouts | Callers inflate their own resources | Server-owned per-operation policy |
| Same timeout for every workload | Interactive and batch needs differ | Separate operation/job budgets |
| Retrying every timeout error | Multiplication, duplicate side effects | Bounded retries + idempotency |
| Thinking `LIMIT 100` is enough | Query can still scan/sort massively | Query complexity/indexes + timeout |
| Using `maxTimeMS` to fix operator injection | JSON still picks query grammar | Typed/allowlisted filters |
| Assuming prepared SQL prevents DoS | Valid queries can still be expensive | Quotas, plans, concurrency, budgets |
| Session `SET` without reset | Settings leak across requests | Transaction-local / role defaults |
| Returning broken connections to the pool | Corrupts subsequent requests, leaks resources | Proper rollback/destroy lifecycle |
| Closing TCP and assuming rollback | Outcome may be unknown | Reconcile + DB telemetry |
| Raising timeouts to silence alerts | Increases saturation and tail latency | Fix root cause and capacity |
| Logging raw SQL/params on timeout | Data/secret exposure | Safe query shape IDs |
| Killing all DB sessions on error | Risks data and availability loss | Scoped, approved incident response |
| Fuzzing timeouts in production | Causes outages and data corruption | Synthetic isolated tests |

## 50. Query timeout review and implementation checklist

- [ ] Identified untrusted sources, query grammar, interpreters, and permission scopes.
- [ ] Disallowed untrusted input from becoming SQL/NoSQL/search DSL source.
- [ ] SQL/NoSQL queries use bound values or typed/allowlisted structures.
- [ ] Queries enforce tenant/owner/ACL scope from verified principals, not raw bodies.
- [ ] Server-managed per-operation timeout policies are defined.
- [ ] Verified timeout units, `0`/`null` semantics, and maximum caps.
- [ ] End-to-end deadlines and remaining-budget propagation exist across hops.
- [ ] Pool acquisition, statement, lock, network, and transaction timeouts are distinguished.
- [ ] Timeouts are enforced **on the backend/query engine** where supported.
- [ ] Client aborts propagate to the driver/backend where APIs support it.
- [ ] `Promise.race`/HTTP timeouts are not confused with server query cancellation.
- [ ] For PostgreSQL, `SET LOCAL`/role defaults and pooler semantics are verified.
- [ ] For PostgreSQL, post-timeout transaction errors roll back or destroy connections properly.
- [ ] For MySQL, verified which statements `max_execution_time` actually governs.
- [ ] For MongoDB, verified `maxTimeMS` behavior across operations, cursors, and `getMore`.
- [ ] ORM adapters translate timeout configs to actual driver/DB mechanisms rather than ignoring options.
- [ ] GraphQL enforces depth/cost/pagination limits and resolver deadlines.
- [ ] Search/analytics enforce bounded DSLs, index/aggregation limits, and timeouts.
- [ ] Background jobs enforce deadlines/TTLs, bounded worker pools, and cancel semantics.
- [ ] Connection pools, queues, and concurrency limits have appropriate budgets.
- [ ] Retry policies never reset overall deadlines and never blindly retry writes.
- [ ] Write operations use transactions/idempotency/reconciliation for unknown outcomes.
- [ ] NoSQL/template/OS/LLM tools enforce server-owned capability/time/resource limits.
- [ ] Public errors never leak raw SQL/params/stack traces/secrets.
- [ ] Metrics track allowlisted `queryShapeId`, operation, error category, and durations.
- [ ] Tested cancellation, lock waits, and pool exhaustion in isolated environments.
- [ ] Unit tests prove servers reject client-inflated timeouts.
- [ ] Integration DB tests prove actual query cancellation and pool cleanup.
- [ ] Cross-tenant tests confirm zero unauthorized data leakage even on timeouts/partial results.
- [ ] Negative tests assert zero unauthorized side effects and safe rollback.
- [ ] Tracing/correlation distinguishes client timeouts from backend cancellations.
- [ ] Incident runbooks cover containment, query inspection, and rollback/forward fixes.
- [ ] Post-deploy observability tracks p95/p99, pool waiters, active queries, lock waits, and retries.

## 51. Takeaways

- **Query timeout is an execution budget guardrail, not a fix for SQL/NoSQL injection.** Fix query shape, parameter binding, and authz first; use timeouts to mitigate DoS and resource exhaustion.
- **Know which layer a timeout belongs to.** Client, gateway, pool, network, lock, statement, and transaction timeouts have distinct semantics.
- **Timing out while waiting does not mean the query stopped.** Cancellation requested, acknowledged, and outcome confirmed are separate states.
- **Budgets must propagate end to end.** Never reset the full budget at every hop and never let callers or models raise limits above policy.
- **Database-specific behavior matters:** PostgreSQL `statement_timeout`/`SET LOCAL`, MySQL `max_execution_time` statement scope, and MongoDB `maxTimeMS` semantics vary by operation and driver.
- **Write timeouts can leave uncertain outcomes.** Transaction rollback, idempotency, state reconciliation, and outboxes may be required.
- **Valid queries can still be expensive.** Pair timeouts with pagination, query complexity limits, indexing, concurrency caps, rate limiting, load shedding, and pool health.
- **Measure the right signals to diagnose accurately:** pool waits, lock waits, active queries, retries, DB CPU/IO, and cancellation receipts alongside HTTP statuses.
- **Test against a real backend in an isolated environment** to prove timeouts are enforced and pool/transaction cleanup works—not only timer unit tests.
- A resilient architecture combines **typed query construction + verified authorization + backend-enforced deadlines + cancellation/cleanup + bounded concurrency + idempotent recovery + safe telemetry**.
