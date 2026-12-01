# Connection Proxies and Session or Transaction State Constraints

Applications typically open many connections to a database to serve concurrent requests. If each client holds its own dedicated physical connection for a long time, the number of DB sessions can grow large, consuming memory and workers while increasing authentication, socket management, and scheduling overhead. A connection proxy or connection pooler sitting between the application and the DB reuses a bounded set of backend connections, queues requests when needed, and sometimes routes connections to appropriate nodes.

A proxy can accept hundreds or thousands of client connections while maintaining a smaller number of backend connections. To achieve this, it must decide which backend serves which client and for how long. That decision directly touches session and transaction state. A DB session may hold session variables, roles, search paths, temporary tables, cursors, prepared statements, advisory locks, or transaction state. If the proxy returns a backend to the pool and hands it to another client, leftover state can make the next request behave incorrectly or leak data across clients.

Within the scope of DATABASE_PERFORMANCE, this lesson explains pooling modes, backend affinity, the distinction between session state and transaction state, features requiring the same backend, reset and pinning mechanisms, routing/failover, and how to measure proxy effectiveness. The goal is to increase connection reuse while preserving application semantics and transactional correctness.

## 1. Connection proxies operate between the application and the DB

A simple architecture has three components:

```text
Application / connection pool
          |
          | frontend connections
          v
  Connection proxy / pooler
          |
          | backend connections
          v
       Database
```

A frontend connection is a connection from the application to the proxy. A backend connection is a physical connection from the proxy to the DB. These two connection types differ in lifecycle and count.

A proxy may perform one or more functions:

- Reuse backend connections to reduce creating new DB sessions.
- Cap total backend connections to a database or node.
- Queue clients when the backend pool is busy.
- Partition pools by database, user, tenant, or server group.
- Run node health checks and stop routing new connections to unhealthy nodes.
- Perform read/write routing or direct requests to primary/replicas by rule.
- Monitor client counts, backend counts, wait times, and pool utilization.

Not every proxy understands SQL. A TCP load balancer may simply forward bytes between endpoints; a DB-aware proxy understands the protocol or partial statements to manage connections, multiplexing, and routing. State preservation and error handling depend on the proxy type, DBMS, driver, and version.

### Proxies and application connection pools

Applications also usually maintain a driver-side connection pool. Both layers can coexist:

1. A request borrows a logical connection from the application pool.
2. The driver sends statements over a frontend connection to the proxy.
3. The proxy assigns a suitable backend connection for the request or transaction.
4. When the unit of work finishes, the backend can be returned to the proxy pool.
5. The application's logical connection can remain open for reuse.

The application pool and proxy pool govern different scopes. The application pool bounds connections from a single process/service and trims client-side connection creation costs. The proxy governs actual connections opened to the DB across all clients. If the two layers are misconfigured together, the application may queue in its own pool while the proxy still has idle backends, or the proxy may build huge queues even though each application appears to have free connections.

## 2. Three common pooling modes

Connection poolers commonly offer several modes for binding backends to frontends:

| Mode | How long is the backend held? | Characteristics |
|---|---|---|
| Session pooling | For the entire frontend session lifecycle | Preserves session semantics close to a direct connection; lower multiplexing |
| Transaction pooling | For one transaction; backend returned after COMMIT/ROLLBACK | Allows multiple clients to alternate across one backend for different transactions |
| Statement pooling | For one statement; backend returned after every statement | High multiplexing but strict constraints; unsuitable for multi-statement transactions |

Exact names and support details vary across products. Do not assume every proxy provides all three modes or identical behavior.

### Session pooling

In session pooling, a frontend client stays bound to one backend connection for the entire session. If the application runs:

```sql
SET search_path TO app_schema;
CREATE TEMP TABLE request_items (...);
PREPARE find_item AS SELECT ...;
```

subsequent commands on the same session can continue using that state. The proxy has little opportunity to reuse that backend for another client while the frontend stays open.

Advantages:

- Better compatibility with applications relying on session state.
- Temporary tables, cursors, session variables, and prepared statements persist over the backend session lifecycle just like a direct connection.
- Easy to hold advisory locks or session settings across multiple statements.

In exchange, if applications keep idle connections open in their pools for a long time, corresponding backends remain tied up even without running SQL. Required backend counts can approach the number of attached frontend sessions.

### Transaction pooling

In transaction pooling, the proxy assigns a backend when the client starts a transaction or issues a statement to execute, and holds that backend until the transaction finishes. After `COMMIT` or `ROLLBACK`, the backend returns to the pool and can serve another client.

Example:

```sql
BEGIN;
SELECT balance FROM accounts WHERE account_id = :id FOR UPDATE;
UPDATE accounts
SET balance = balance - :amount
WHERE account_id = :id;
COMMIT;
```

All statements inside the transaction must run on the same backend so locks, snapshots, and uncommitted changes remain intact. After `COMMIT`, the next transaction on the same frontend connection may receive a different backend.

Transaction pooling boosts multiplexing when many clients hold frontend connections open while only a fraction are actively executing transactions. It also introduces a constraint: session state does not automatically follow the frontend client when the backend switches.

An autocommit statement may be treated as its own transaction. The backend may be held only while executing that statement. Therefore, two consecutive autocommit statements must not be assumed to run on the same backend session.

### Statement pooling

Statement pooling returns the backend after each statement. This mode suits independent operations that do not need multi-statement transactions or session state across statements. It normally disallows `BEGIN ... COMMIT` spanning multiple statements as a standard transaction.

Statement pooling can increase multiplexing, yet the application must be designed around independent statements without relying on session state. Features like temporary tables, cursors, session variables, or backend-bound prepared statements may not work as usual.

### Choosing a mode by semantics

Do not choose transaction pooling merely because it allows more clients. Inventory the features the application uses:

- If the application depends heavily on session state spanning transactions, session pooling is usually much easier to support safely.
- If most requests use short transactions with no session-state dependencies, transaction pooling usually utilizes backends better.
- If every statement is independent and no multi-statement transactions are needed, statement pooling may fit.

Some proxies support pinning or virtualization for certain session features. Verify these capabilities by exact product and version; never assume all state is emulated by the proxy.

## 3. Session state and transaction state

The core of pooling is distinguishing state bound to a backend session from state existing only within one transaction.

### Session state

Session state normally persists on a backend connection until changed, reset, or the session ends. Examples:

- Session variables or user variables.
- `SET ROLE`, `search_path`, default schema, timezone, collation, or session options.
- Temporary tables and data inside temporary tables.
- Server-side prepared statements.
- Session-bound cursors or portals.
- `LISTEN`/subscriptions or notification state.
- Session-level advisory locks.
- Sequence/session function state such as last-generated ID per connection.
- Package state or session contexts in certain DBMSs.

If a proxy switches a backend to another client without resetting or isolating state, the new client may inherit values from the prior client. If the proxy keeps a backend for an existing client while the client assumes state changed or switched, commands can fail or return wrong results.

### Transaction state

Transaction state belongs to an active open transaction:

- Snapshot or read view.
- Row locks, range locks, and write locks.
- Uncommitted changes.
- Isolation level and transaction characteristics.
- Savepoints.
- Transaction-local settings.
- Transaction-scoped advisory locks.

In transaction pooling, the proxy must keep the same backend throughout the transaction. Switching backends mid-transaction prevents the DB from seeing the same uncommitted changes, locks, and snapshot, breaking atomicity and isolation.

### Comparison table

| Feature | Typical state scope | Risk under transaction pooling |
|---|---|---|
| `BEGIN`/`COMMIT` and row locks | Transaction | Backend must be held throughout the transaction |
| `SET LOCAL` in PostgreSQL | Transaction | Safer for settings needed only within a transaction; reverts automatically on end |
| Session-level `SET search_path` | Session | May disappear or leak state when backend changes |
| Temporary tables | Session or transaction depending on creation/DBMS | May not exist on the backend assigned to the next transaction |
| Session variables | Session | May vanish or become visible to another client if not reset |
| Server-side prepared statements | Usually session | May not exist on a new backend unless the proxy tracks/virtualizes them |
| Session advisory locks | Session | Can hold the backend or keep locks alive beyond transactions |
| Transaction advisory locks | Transaction | Scoped to the transaction; a better fit where DBMS supports it |
| Cursors | Usually session/transaction bound | Should not continue fetching after the backend is returned |
| `LISTEN`/subscriptions | Session | Requires a dedicated connection or explicit proxy support |

Exact scopes can differ by DBMS and statement. Always check engine and proxy documentation before changing pool mode.

## 4. Backend affinity and transaction pinning

Backend affinity is the requirement that a client or unit of work continue using the same backend connection. In session pooling, affinity exists per session. In transaction pooling, affinity normally exists per transaction. Some proxies pin a client to a backend for longer when they detect state that cannot be safely multiplexed.

### Why is pinning needed?

A proxy needs pinning when the application uses a session-dependent feature that the proxy cannot migrate to another backend. Examples:

- Creating a temporary table and reusing it in a later transaction.
- Setting a session variable and reading it in a later statement.
- Holding a cursor across multiple fetches.
- Using session-level locks.
- Changing session settings not tracked or reset by the proxy.
- Using protocol-level prepared statements not managed by the proxy.

Pinning preserves semantics at the cost of reducing backend reuse. If many clients stay pinned for long periods, available backends shrink for other clients and pool waits can rise.

### Pinning can be non-obvious

An application may use an ORM or driver that automatically creates prepared statements, sets session options, or creates temporary tables. Developers see only a single query, yet the proxy may have to hold the backend longer than expected.

When diagnosing, inspect:

- Percentage of pinned clients and pin reasons if exposed by the proxy metrics.
- Backend connections bound long to a single frontend.
- Commands such as `SET`, `PREPARE`, `DEALLOCATE`, `CREATE TEMP`, `DECLARE CURSOR`, or advisory locks.
- Reset configuration and the feature list supported by the proxy.
- Driver, ORM, and statement cache behavior.

Do not disable pinning solely to increase multiplexing before identifying which features rely on backend affinity. Doing so can turn a performance issue into data corruption or transaction errors.

## 5. Safe session configuration under transaction pooling

When a setting is needed only for a single transaction, prefer transaction-scoped declarations over persistent session-state mutations.

### PostgreSQL SET LOCAL

Example:

```sql
BEGIN;
SET LOCAL search_path = app_schema;
SET LOCAL statement_timeout = '2s';

SELECT *
FROM orders
WHERE order_id = :order_id;
COMMIT;
```

`SET LOCAL` applies to the current transaction and automatically reverts when the transaction ends. This aligns better with transaction pooling when settings are needed only for one unit of work. Verify that the specific setting allows `SET LOCAL` and that statement ordering is appropriate.

### SQL Server and MySQL

Some session options can be set at the connection or session level. If the proxy runs a reset mechanism upon returning a backend, know exactly which options are reset. Otherwise, use transaction-scoped syntax or pass parameters directly inside statements where supported by the DBMS.

Never assume rollback automatically resets all session variables, temporary objects, or `SET` options. `ROLLBACK` ends the transaction, yet session state can persist.

### Avoid relying on values from prior sessions

A backend can be reused across different clients. Any required logic must be set explicitly in the proper scope:

- Pass `tenant_id` in predicates or a security context enforced by the DB/proxy.
- Set role or schema using transaction-local mechanisms where supported.
- Pass timezone, locale, and business parameters explicitly.
- Never assume a session variable was set by an earlier request.
- Never read a `last-insert-id` value from a different connection.

This also makes testing and reproducing bugs easier because outcomes do not depend on backend usage history.

## 6. Temporary tables, cursors, and prepared statements

These features commonly cause differences between direct connections and transaction pooling.

### Temporary tables

Temporary tables usually belong to a DB session. If the first transaction creates a temporary table and commits, the next transaction may get a different backend and fail to find the table. If the old backend is reused for another client, leftover temp tables or data can collide or leak unless cleaned properly.

PostgreSQL can create temporary tables with `ON COMMIT DROP` or `ON COMMIT DELETE ROWS`:

```sql
BEGIN;
CREATE TEMP TABLE request_ids (
    id BIGINT PRIMARY KEY
) ON COMMIT DROP;

INSERT INTO request_ids (id)
VALUES (101), (102), (103);

SELECT o.*
FROM orders AS o
JOIN request_ids AS r ON r.id = o.order_id;
COMMIT;
```

`ON COMMIT DROP` drops the temporary table when the transaction commits. This pattern fits when the table is used only inside one transaction and the proxy holds the backend throughout the transaction. Equivalent syntax and behavior vary across DBMSs; check specifics.

If a key set must span multiple transactions, consider CTEs, table-valued parameters, persistent staging tables keyed by `job_id`/`tenant_id` with explicit cleanup, or driver bulk input mechanisms.

### Cursors and streaming

Cursors usually depend on a session or transaction. If an application opens a cursor, commits, and keeps fetching in a subsequent transaction, a new backend may know nothing about that cursor. Some DBMSs support holdable cursors, yet you must still verify whether the proxy preserves affinity.

Streaming results can also keep a backend busy until the client reads everything or closes the result set. If the application processes rows slowly while holding a cursor, the backend connection remains occupied and shrinks pool capacity.

Best practices:

- Read results within a reasonable window.
- Close cursors/result sets when no longer needed.
- Avoid holding transactions open while the client processes data slowly.
- Use pagination/keyset reads or batching for large result sets.
- Verify cursor limits in both the proxy and driver.

### Prepared statements

Prepared statements can be managed at two layers:

- Client-side statement cache: the driver caches metadata or prepared statements in the application.
- Server-side prepared statements: the DB creates a statement object bound to the backend session.

Under transaction pooling, the backend can change between transactions. A server-side statement prepared on backend A does not automatically exist on backend B. Some modern proxies track and manage prepared statements using their own mechanisms; support depends on version, configuration, and protocol.

Options:

- Use prepared statements supported and properly configured in the proxy.
- Use session pooling if the application depends on server-side state that cannot be virtualized.
- Disable server-side statement caching in the driver if the proxy lacks support, while re-measuring parse/plan CPU cost.
- Avoid issuing manual `PREPARE` and assuming the statement survives across transactions if backends can switch.

Do not disable prepared statement caching by default without testing. Doing so can raise parse CPU and hurt performance; verify compatibility first.

## 7. Session variables, roles, and tenant security

Session variables are often used to carry tenant, user, or application context. In a proxy architecture, know whether variables live on the frontend, proxy, or backend.

Unsafe example if backends can be reused:

```sql
SET app.tenant_id = 'tenant-A';
-- transaction ends, backend is returned to the pool
```

If this state is not reset, the next request might inherit `tenant-A`. If the proxy switches backends, a later statement might no longer see the variable at all. Both outcomes are dangerous.

### Passing tenant context safely

Prefer:

- Passing `tenant_id` as a parameter in SQL predicates.
- Using Row-Level Security or DB policies with context set and reset through a verified mechanism.
- Using transaction-local settings where supported by DBMS and proxy.
- Setting context right after transaction start and clearing/resetting before end if required.
- Testing two tenants alternating across the same backend to detect state leaks.

A PostgreSQL example with transaction-local settings and RLS must be backed by an explicit policy:

```sql
BEGIN;
SET LOCAL app.tenant_id = 'tenant-A';

SELECT *
FROM tenant_documents;
COMMIT;
```

The RLS policy must read the context appropriately and fail closed when context is missing or invalid. Never treat an arbitrary client-supplied session variable as a trusted identity if users can modify it directly.

### Roles and search_path

`SET ROLE`, `SET search_path`, and default schemas affect permissions and table name resolution. If these settings linger across backend borrows, they can cause wrong-schema access or unexpected privileges.

Set roles/schemas at transaction scope where supported by the DBMS, qualify schema names explicitly in SQL where appropriate, and confirm the proxy resets state properly. Never rely on a `search_path` or default schema left behind by a prior request.

## 8. Advisory locks, LISTEN/NOTIFY, and session-level features

Certain features are designed around long-lived sessions:

- PostgreSQL session-level advisory locks persist until unlocked or the session ends.
- Transaction-level advisory locks release automatically when the transaction ends.
- `LISTEN` registers notifications on a specific session.
- Cursors or subscriptions can span multiple statements.
- Some DBMSs have session-bound package state or contexts.

Under transaction pooling, prefer transaction-scoped mechanisms when business logic only needs locks within one transaction. PostgreSQL provides `pg_advisory_xact_lock` for locks that release automatically at transaction end:

```sql
BEGIN;
SELECT pg_advisory_xact_lock(:lock_key);

UPDATE inventory
SET reserved = reserved + :quantity
WHERE item_id = :item_id;
COMMIT;
```

If long-lived session-level advisory locks or `LISTEN` are required, use dedicated connections/session pooling or a separate component with an explicit lifecycle. Do not let a listener compete for backends against short transactional requests.

## 9. Resetting backends before reuse

When returning a backend to the pool, a proxy may execute a reset command to bring the session back to a clean state. The goal is preventing a prior client's state from affecting the next client.

Resetting may need to clear:

- Unfinished transactions.
- `SET` options and session variables.
- Temporary tables and temporary objects.
- Prepared statements.
- Cursors/portals.
- Advisory locks.
- Roles, schemas, and authorization contexts.
- `LISTEN`/subscriptions or session package state.
- Other resources created by the DBMS or extensions.

### Full reset vs. selective reset

A full reset can be safer yet costs CPU and time, and may wipe objects the application wanted to reuse. A selective reset is faster yet risks missing uncommon state.

For example, PostgreSQL offers `DISCARD ALL` to clear many session states, though it cannot run inside a transaction block and has its own restrictions. A pooler may configure a reset query suited to its pooling mode. Read your pooler version's documentation, because some reset queries run only in session pooling or only when explicitly enabled.

Do not blindly run `DISCARD ALL` after every transaction in application code without understanding its cost and which state needs to persist. Reset configuration belongs to the pooler architecture and must be tested alongside the driver.

### Rollback is not a session reset

`ROLLBACK` aborts uncommitted changes and ends the current transaction. It does not necessarily:

- Drop all temporary tables.
- Clear session variables.
- Deallocate all prepared statements.
- Release session advisory locks.
- Reset roles or `search_path`.
- Cancel `LISTEN`.

Therefore, separate two responsibilities: ensuring the transaction terminates cleanly, and ensuring the backend session resets per the pooler's contract.

### Failed resets

If a reset command fails, the proxy should evict the backend or mark it non-reusable per product mechanisms. Returning an unclean backend to another client elevates state-leak risk. Monitor reset errors, backend closes/reconnects, and pool eviction rates.

## 10. Transactions must stay pinned to one backend

Under transaction pooling, the proxy must guarantee all statements of a transaction run on the same backend. This is an atomicity and consistency requirement, not an optional optimization.

Example:

```sql
BEGIN;
UPDATE accounts
SET balance = balance - 100
WHERE account_id = 10;

UPDATE accounts
SET balance = balance + 100
WHERE account_id = 20;
COMMIT;
```

Both `UPDATE`s and `COMMIT` must hit the same backend. If the proxy switched backends after the first `UPDATE`, the second statement might not see uncommitted changes or belong to the original transaction.

### Autocommit and multiple statements

When autocommit is enabled, each statement is normally its own transaction per DBMS semantics. If an application needs multiple statements to be atomic together, open an explicit transaction. Never assume sending multiple statements in a single API call always forms one transaction; drivers and DBMSs can handle this differently.

### Savepoints

Savepoints are transaction state. `SAVEPOINT`, `ROLLBACK TO SAVEPOINT`, and `RELEASE SAVEPOINT` must execute on the same backend within the corresponding transaction. Backends cannot switch between these operations.

### Long transactions reduce multiplexing

A backend is held from transaction start until commit/rollback, even when the client pauses between SQL commands. If the application waits on the network or performs CPU work inside a transaction, the backend remains occupied. Transaction pooling cannot reuse a backend while a transaction is open.

Thus, a proxy can raise the client-to-backend ratio without eliminating the need for short transactions. Place transaction boundaries tightly around the reads/writes needing atomicity and never hold transactions while waiting on users or external services.

## 11. Routing between primary and replicas

Some proxies route read queries to replicas and write queries to the primary. Routing can rely on user, database, query rules, read-only transactions, or SQL parsing. Accuracy depends on the proxy.

Constraints:

- Write transactions generally must run on the primary.
- Statements within the same transaction must follow a consistent routing policy.
- Reading immediately after writing may require read-your-writes; replicas have apply lag and can return stale data.
- Session state on the primary does not automatically appear on replicas.
- A query with side effects or calling a write function may not be recognized as read-only simply from the `SELECT` keyword.
- Temporary objects or prepared states are generally not shared across nodes.

### Read-your-writes

Example:

```sql
BEGIN;
UPDATE orders
SET status = 'PAID'
WHERE order_id = :order_id;
COMMIT;

SELECT status
FROM orders
WHERE order_id = :order_id;
```

If the `SELECT` is routed immediately to a replica that has not applied the change, the application may observe stale status. Solutions include reading from primary for a time window, using a consistency token/LSN if supported by the system, or waiting for the replica to catch up. Never assume a proxy guarantees read-your-writes automatically unless that feature is enabled and verified.

### Session affinity during routing

A frontend session may be bound to the primary or a specific replica due to state or routing policy. If the proxy switches nodes between statements, session variables, temporary tables, or cursors may not exist on the new node. Separate dedicated connections for listeners, long-lived sessions, or workflows requiring node affinity.

## 12. Failover and dropped connections

A proxy can detect a failed node and stop sending new connections to it. However, failover cannot transparently migrate an in-flight transaction to another node with all its locks, snapshots, and uncommitted changes intact.

When a backend is lost:

- In-flight transactions may roll back or leave commit outcomes ambiguous to the client.
- Frontend connections may receive errors, close, or require reconnection.
- Prepared statements, temporary tables, and session state on the old backend are lost.
- Connection pools must discard the broken backend and open new connections.
- The application may need to retry the entire unit of work.

### Ambiguous COMMIT outcomes

If the connection drops right when sending `COMMIT`, the application may not know whether the DB committed before losing connectivity. Never blindly retry a non-idempotent operation. Use idempotency keys, transaction identifiers, or business outcome tables to check whether the operation already applied.

### Retries must align with transaction boundaries

If a transaction fails midway, the application normally must start a fresh transaction and replay the entire business unit. Never resume from the last statement on a different backend when earlier statements belonged to the lost transaction.

Retries require:

- Classifying retryable errors.
- Capping attempts and using backoff with jitter.
- Ensuring operations are idempotent or protected against duplicates.
- Never retrying validation or configuration errors endlessly.
- Logging request ID, transaction, node, and failover timestamp.

## 13. PgBouncer and proxy behavior examples

PgBouncer is a popular connection pooler for PostgreSQL offering session, transaction, and statement pooling modes.

### Inspecting pools

Common PgBouncer admin commands:

```sql
SHOW POOLS;
SHOW CLIENTS;
SHOW SERVERS;
SHOW STATS;
```

General meaning:

- `SHOW POOLS`: client counts, backend counts, waiting clients, and pool state by database/user.
- `SHOW CLIENTS`: frontend connection status.
- `SHOW SERVERS`: backend connection status.
- `SHOW STATS`: transaction/query counts and average wait times per pool statistics.

Column and field names can vary by version. Use the PgBouncer admin console with appropriate privileges; these are not SQL queries executed against the business database.

### Resets and prepared statements

PgBouncer configures reset queries and prepared statement support depending on version and settings. Under transaction pooling, never assume all session-level state is preserved or automatically emulated. Check documentation for your deployed version regarding:

- Which reset command runs when returning a server connection.
- Whether the reset query runs in the active pooling mode.
- How protocol-level prepared statements are tracked/virtualized.
- Which features force a client to hold onto a server connection.
- How cancels, reconnects, and lost servers are handled.

If the application uses `SET`, temporary tables, `LISTEN`, cursors, or advisory locks, test each feature under the exact target pool mode.

## 14. Proxies in the MySQL ecosystem and managed services

ProxySQL, cloud database proxies, and managed services such as RDS Proxy each handle multiplexing, session pinning, routing, and resets in their own ways. Some products detect session-state-mutating commands and pin the frontend to a backend; some features apply only to specific engine/driver versions.

### ProxySQL

ProxySQL manages hostgroups, connection pools, and query rules for MySQL. You can inspect statistics tables in its admin schema, such as pool stats and processlist. When evaluating multiplexing, check:

- Client connections vs. backend connections.
- Active and idle backend counts.
- Queued requests.
- Whether query rules route primary/replica traffic accurately.
- Which session features disable connection multiplexing.
- Reset and reconnect errors.

Admin table names, columns, and multiplexing capabilities vary by version. Consult documentation for your exact installed version.

### RDS Proxy and managed proxies

Managed proxies can handle connection pooling, health checks, and failover automatically. Certain session states or statements can cause connection pinning, lowering multiplexing efficiency. Monitor pinning metrics and backend connection utilization if exposed by the service.

Having a proxy manage connections does not alter DB transaction semantics. Long transactions still hold backends; failovers can still abort in-flight transactions; session state is supported only within documented product limits.

### Oracle DRCP and connection pooling

Oracle Database Resident Connection Pooling (DRCP) shares server processes/sessions across clients through a connection broker using Oracle's mechanism. Connection class and purity attributes define how sessions may be reused and with what state level. Some Oracle client-side pools also support session tagging and callbacks to inspect or reinitialize state upon borrowing; distinguish client-pool features from database-side DRCP mechanisms.

DRCP has different semantics and configuration than TCP/SQL-aware proxies. Understand session purity, connection class, state reset mechanisms, and driver behavior before tuning session counts.

## 15. Measuring proxy and connection pool performance

To tell whether a proxy helps the system, measure both frontend/backend sides and end-to-end latency.

### Frontend metrics

- Total client connections.
- Active, idle, and backend-waiting clients.
- Time waiting to acquire a backend (pool wait/acquire wait).
- Throttled or rejected client counts.
- Connection churn, reconnects, and authentication latency.

### Backend metrics

- Total backend connections and in-use/idle backend counts.
- Pool utilization by database/user/hostgroup.
- Backend connection lifetime and creation rate.
- Backend transaction age.
- Pinned sessions and pin reasons if available.
- Reset failures, server disconnects, and health-check failures.

### DB metrics

- Active sessions, open transactions, and idle-in-transaction sessions.
- CPU, I/O, memory, workers, and lock waits.
- Transaction/query throughput.
- Commit latency, log/WAL activity, and replication lag.
- Sessions hitting limits or waiting on resources.

### Application metrics

- Connection acquire time from the application pool.
- Connection hold time.
- Transaction duration.
- Query latency p50/p95/p99.
- Request timeouts, retries, and connection errors.
- Requests waiting in worker/thread pools.

Never rely solely on the frontend-to-backend ratio to declare a proxy effective. A proxy with high multiplexing yet long pool waits or higher p99 can still degrade user experience.

## 16. Using Little's Law to estimate backend demand

Little's Law for a stable system:

```text
L = λ × W
```

Where `L` is the average number of items inside the measured boundary, `λ` is throughput, and `W` is the average time an item occupies the resource.

Suppose a system executes 80 transactions per second:

| Average backend hold time | Estimated average busy backends |
|---:|---:|
| 100 ms | 8 |
| 250 ms | 20 |
| 500 ms | 40 |
| 1,000 ms | 80 |

If the proxy has only 50 backend connections available for that pool, a 1-second backend hold time exceeds pool capacity at 80 transactions/sec. Queues will form or requests will time out. Cutting backend hold time from 1 second to 250 ms drops average demand from roughly 80 to 20 backends, assuming throughput and scope stay constant.

This estimate uses backend occupancy time, not SQL CPU time alone. An open transaction waiting on application logic still occupies a backend under transaction pooling. Measure distributions and bursts because averages hide traffic peaks and p99.

### Distinguishing time intervals

- Pool acquire time: time waiting for the proxy to assign a backend.
- Backend hold time: time a backend stays bound to a client.
- SQL execution time: time the DB spends executing statements.
- Transaction duration: time from `BEGIN` to `COMMIT`/`ROLLBACK`.
- Request duration: total request processing time in the application.

If backend hold time far exceeds SQL execution time, transactions may include application pauses or slow result consumption. If acquire time is high while backend utilization is low, inspect pool partitioning, user/database limits, routing, or backend health. If backend utilization is high and hold times are long, shorten transactions and address pinning before merely increasing pool size.

## 17. Designing short transactions to leverage proxies

A short transaction returns the backend to the pool promptly:

```sql
BEGIN;

SELECT quantity
FROM inventory
WHERE item_id = :item_id
FOR UPDATE;

UPDATE inventory
SET quantity = quantity - :requested
WHERE item_id = :item_id
  AND quantity >= :requested;

COMMIT;
```

This is a simplified example; the application must check affected row counts and handle insufficient inventory within the same transaction. Never call external services, wait on users, or process files between taking row locks and committing.

### Reading outside transactions, verifying inside transactions

When computation or external service calls are required, perform them before starting a short transaction to re-read the version and validate conditions:

1. Read required data and its version.
2. Perform non-DB work.
3. Begin transaction.
4. Perform conditional update checked against the version.
5. If zero rows updated, re-read and resolve conflict.
6. Commit.

Validate this pattern against business invariants. Do not move steps outside a transaction if the result must stay atomic with DB mutations.

### Avoid holding connections unnecessarily

- Acquire connections late, right before DB access is needed.
- Return connections promptly once the unit of work finishes.
- Close result sets/cursors early.
- Never keep transactions open while processing data in the application.
- Use batching or pagination for large results.
- Set sensible timeouts for acquire, statement, and transaction durations.

## 18. Pool configuration and resource limits

Pool size must balance concurrency, DB resources, and queuing. Sizing too small increases acquire waits; sizing too large floods the DB with sessions and contention.

Limits to review:

- Max client connections at the proxy.
- Backend pool size per database/user/hostgroup.
- Total maximum backends across all pools.
- DB connection limits and reserves for admin/replication/jobs.
- Per-instance pool size in the application.
- Replica count and connection distribution.
- Number of long transactions and pinned session ratio.

A proxy may create separate pools per database/user pair. Therefore, total actual backends can equal the sum across many pools rather than a single global limit. Sum across the entire proxy and cluster.

### Backpressure and queuing

When the backend pool fills up, the proxy can queue clients. Bounded queues protect the DB from excessive sessions, yet overly long queues make requests time out at the application layer. Practices:

- Configure queue limits and acquire timeouts aligned with SLOs.
- Fail fast when requests cannot complete within remaining deadlines.
- Throttle background requests to prioritize interactive traffic.
- Track queue age and p95/p99 acquire time.
- Do not enlarge pool size if the DB is already saturated on CPU/I/O or hot locks.

Backpressure must propagate clearly to the application so retries stay controlled. Immediate retries against a full queue only amplify load.

## 19. Common pitfalls when migrating from direct connections to a proxy

### Disappearing session state

The application issues `SET` or creates a temporary table in one transaction, then reuses it in the next. The new backend lacks the old state, causing failures or silent default fallbacks. Fix: switch to transaction-local state, re-apply per transaction, or use session pooling for workloads requiring affinity.

### Session state leaking across clients

A backend is reused after an incomplete reset. The next client inherits the prior client's role, schema, timezone, tenant context, or session variables. Fix: verified reset/cleanup, explicit context setup, and testing alternating clients on the same backend.

### Transactions split across multiple backends

The proxy or application uses statement pooling for a multi-statement workflow. Statements no longer share one transaction. Fix: switch to appropriate transaction pooling or session pooling and verify transaction affinity.

### Prepared statements missing on a new backend

The driver caches server-side statements per session, yet the proxy assigns a different backend. Fix: enable proxy prepared-statement support, adjust driver caching, or pick an appropriate pool mode after measuring.

### Excessive backend pinning

A session feature prevents the proxy from returning backends to the pool. Busy backends climb despite low SQL activity. Fix: identify the pin trigger, shorten session-feature usage, or isolate affinity-dependent workloads to a dedicated pool.

### Long-open transactions

The application waits on HTTP calls or runs CPU work between SQL statements. Backends stay occupied even while no query executes. Fix: shorten transactions and use version checks/outbox/workflows where semantics allow.

### Read/write routing returning stale data

A post-write read routes to a lagging replica. Fix: route read-your-writes to primary or use a system-supported consistency token.

### Failover causing duplicate execution

The client loses connectivity during commit and retries a non-idempotent operation. Fix: use idempotency keys and verify status before re-applying.

## 20. Safe proxy rollout workflow

1. **Inventory application session usage.** Find `SET`, session variables, temp tables, cursors, prepared statements, advisory locks, `LISTEN`, and connection-specific functions.
2. **Inventory transactions.** Audit autocommit, `BEGIN`/`COMMIT`, savepoints, isolation levels, and external pauses.
3. **Verify proxy capabilities.** Read exact-version docs on pool modes, pinning, resets, prepared statements, routing, and failover.
4. **Segment workloads.** Separate short transactional requests from listeners, long sessions, streaming reports, or affinity-bound tasks.
5. **Choose pool mode.** Pick session, transaction, or statement pooling by semantics, not multiplexing ratio alone.
6. **Configure resets and timeouts.** Ensure proper rollback, reset, acquire timeouts, idle timeouts, and health checks.
7. **Test state isolation.** Alternate multiple clients/tenants across the same backend and verify zero lost or leaked state.
8. **Test concurrency.** Run realistic loads with short/long transactions, hot keys, prepared statements, and temporary objects.
9. **Test failover.** Sever backends mid-query and at commit time; verify errors, retries, and idempotency.
10. **Measure before/after.** Compare frontend/backend connections, pool waits, backend hold times, DB CPU/I/O, transaction latency, and p95/p99.
11. **Roll out in phases.** Start with one client group or workload, monitor pinning and errors, then expand.
12. **Keep a rollback path.** Retain tested direct/session pool configurations or rollback plans if the app depends on unsupported proxy features.

## 21. Design example: high-frequency short API requests plus long-lived listener

An application has two workload types:

- Order-processing API: each request reads/writes inside a transaction lasting a few tens of milliseconds.
- Notification listener: maintains a continuous connection to receive events.

If both share one transaction pool, the listener can tie up a backend long or rely on session features unsupported by transaction pooling. Separate them:

| Workload | Appropriate connection | Reason |
|---|---|---|
| Short transactional API | Transaction pooling | Backend returns after every COMMIT/ROLLBACK |
| Long-lived `LISTEN` listener | Dedicated session connection/pool | Subscriptions are bound to a session |
| Streaming reporting job | Separate pool or bounded session affinity | Prevents starving API backends |
| Admin/migration tasks | Dedicated administrative connection | Not constrained by normal application pools |

Separate pools allow independent limits and priorities. The listener still needs to reconnect and re-issue `LISTEN` after failover; the application must reconcile potentially missed notifications during disconnects against durable state.

## 22. Proxy operations checklist

| Question | What to verify |
|---|---|
| Is the proxy TCP pass-through or a DB-aware pooler? | Clear understanding of protocol and SQL awareness |
| What is the active pool mode? | Session, transaction, statement, or custom mode |
| Do transactions stay on the same backend? | Tested `BEGIN`/`COMMIT` and rollback |
| Does the application use session state? | Complete list of `SET`, temp tables, cursors, prepared statements, locks, listeners |
| Is state reset cleanly? | Tested state leakage between alternating clients |
| Which features trigger pinning? | Metrics or logs showing pin reasons |
| Is backend hold time close to transaction duration? | Measured non-DB waits |
| Are pool waits increasing? | Tracking acquire latency, queue age, and timeouts |
| Does routing preserve read-your-writes? | Explicit primary/replica policy |
| Can failover leave commit outcomes ambiguous? | Idempotency and full-transaction retries in place |
| Do total backends fit within DB capacity? | Summed across all pools plus reserves |
| Did p95/p99 and throughput improve? | Baseline and measurements on identical workloads |

## 23. Common mistakes

- **Assuming a frontend connection always maps to one backend:** true only in certain pool modes or when pinned.
- **Using transaction pooling while relying on session variables:** state may be absent on the next transaction's backend.
- **Assuming `COMMIT` resets the entire session:** the transaction ends, yet session state can remain.
- **Using temporary tables across multiple transactions:** backends can switch between transactions.
- **Holding cursors or streaming results too long:** backends stay occupied even with low DB CPU.
- **Disabling prepared statement caches without measuring:** can spike parse/plan CPU without solving the real issue.
- **Disabling pinning solely to boost multiplexing:** can break application semantics.
- **Enlarging backend pools when the DB is already saturated:** increases sessions, contention, and context switching.
- **Routing every `SELECT` to replicas:** can violate read-your-writes or hit functions with side effects.
- **Assuming a proxy can migrate active transactions on failover:** in-flight transactions cannot transfer intact to another backend.
- **Retrying immediately after connection errors:** can cause duplicate writes if `COMMIT` had already succeeded.
- **Monitoring only total connections:** misses backend hold time, pool waits, pinning, and transaction age.

## 24. Decision principles

A connection proxy improves backend connection sharing by deciding when to grant, hold, and return backends. Session pooling pins backends per frontend session; transaction pooling pins backends per transaction; statement pooling pins only per statement and tightly restricts multi-statement workflows. Selection must reflect how the application uses session state, transactions, prepared statements, temporary objects, and connection-bound features.

Inventory session state, keep every transaction on the same backend through `COMMIT`/`ROLLBACK`, use transaction-local settings where appropriate, reset backends before reuse, and isolate workloads needing session affinity. Measure frontend/backend connections, pool waits, backend hold time, pinning, transaction age, and p95/p99 to confirm the proxy genuinely improves efficiency rather than shifting queues to another layer.

A proxy does not replace short transaction design, idempotency, or consistency rules. A sound setup must boost connection reuse while preventing cross-client state leakage, preserving transactions, and handling backend switches cleanly during routing or failover.
