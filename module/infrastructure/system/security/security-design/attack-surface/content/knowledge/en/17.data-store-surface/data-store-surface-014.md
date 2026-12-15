# Connection pool: attack surface of reused database connections

A **connection pool** is a mechanism that manages a set of pre-established or on-demand database connections so multiple requests and tasks can reuse them. Rather than opening and closing a physical connection per request, an application borrows a connection from the pool, executes operations, returns it to the pool, and lets the pool manage connection lifecycles. This reduces handshake overhead, caps concurrent connections, and improves stability under heavy request volume.

Connection pools are also security and resource boundaries. A connection can retain session state, transactions, roles, schemas, configuration variables, temporary tables, prepared statements, or privileges set by an earlier request. If the application fails to release connections cleanly, rolls back failed transactions improperly, or fails to reset session state, subsequent requests can inherit unintended state. Oversized pools or unbounded wait queues can exhaust databases; pools using shared credentials erase accountability; credential rotation out of sync with active connections lets old privileges linger.

In managing the data-store attack surface, inventory pools per workload and database: initialization point, principal, credential source, maximum connections, replica counts, queue/wait timeouts, connection lifetimes, session resets, transaction handling, TLS, proxies, metrics, and owners. Evaluate both in-application pools and intermediary poolers/proxies. The goal is ensuring connections are reused within scope, state is sanitized, counts are bounded, and each workload's privileges remain controlled.

## How does a connection pool work?

A pool typically manages these states:

- **Idle connection:** an open connection not currently held by any request.
- **Borrowed / in-use connection:** a connection currently assigned to a request or worker.
- **Pending request:** a request waiting for a connection to be returned or created.
- **Connection creation:** the pool opens a new connection if below its ceiling.
- **Validation:** the pool verifies a connection is healthy and suitable before lending it out.
- **Return / release:** the application returns the connection to the pool after finishing work.
- **Eviction / close:** the pool closes connections that are expired, broken, or exceed configuration limits.

~~~mermaid
flowchart TD
    REQUEST[Request / worker task] --> BORROW[Borrow connection]
    BORROW --> AVAILABLE{Idle connection available?}
    AVAILABLE -->|Yes| VALIDATE[Validate connection]
    AVAILABLE -->|No| CAPACITY{Below pool maximum?}
    CAPACITY -->|Yes| CREATE[Create new connection]
    CAPACITY -->|No| WAIT[Wait in bounded queue]
    CREATE --> VALIDATE
    WAIT -->|Timeout| FAIL[Reject / timeout]
    WAIT -->|Connection released| VALIDATE
    VALIDATE -->|Healthy| USE[Run transaction / query]
    VALIDATE -->|Unhealthy| DISCARD[Discard and replace]
    DISCARD --> CREATE
    USE --> CLEANUP[Commit or rollback; reset session]
    CLEANUP --> RELEASE[Return to pool]
    RELEASE --> IDLE[Idle / available]
    IDLE --> BORROW
    POOL[Pool limits / metrics / lifecycle] -. control .-> BORROW
    POOL -. control .-> CREATE
    POOL -. control .-> RELEASE
~~~

Pools typically configure maximum limits, minimum or desired idle counts, acquisition wait timeouts, max lifetimes, and health validation policies. Parameter names differ across libraries. Never copy configuration values between drivers without checking each parameter's exact semantics.

A connection pool is not a database proxy. Application pools generally manage connections for one process or application instance. A pooler/proxy such as PgBouncer or a database proxy service accepts many client connections and multiplexes them onto fewer backend connections. Both layers may coexist and must be calculated together as one system.

## Why are connection pools part of the attack surface?

Pools control connection counts, connection identities, and state retained across requests. Misconfiguration or misuse can cause:

- **Resource exhaustion:** too many pools or oversized pools exceeding database limits.
- **Queue exhaustion:** unbounded waiting requests consuming threads, memory, and slots.
- **Connection leaks:** code failing to release connections, starving the pool even while the database is healthy.
- **Session state leakage:** subsequent requests receiving connections retaining state from prior requests.
- **Cross-tenant data exposure:** leftover roles, schemas, `search_path`, or session variables from a previous tenant.
- **Transaction leakage:** uncommitted/unrolled-back transactions holding locks or dirty state.
- **Credential persistence:** authenticated connections staying active after password rotation or revocation.
- **Stale connections:** connections outliving network, certificate, or credential lifetimes.
- **Pool poisoning:** broken or unsafe connection state returned to the pool.
- **Availability and cost impact:** retry storms, reconnect storms, or pool multiplication overloading databases and driving up costs.

A well-configured pool reduces DoS risk from uncontrolled connection opening, whereas a misconfigured pool acts as a load amplifier. Evaluate both connection counts and request behavior during pool exhaustion.

## Distinguishing application pools and database proxy poolers

| Component | Role | Surfaces to Control |
|---|---|---|
| Application connection pool | Reuses connections within one process or instance | Pool size, wait queues, timeouts, release, reset, and principals |
| Database proxy | Accepts app connections and forwards to database | Listeners, authentication, routing, TLS, identity mapping, and admin endpoints |
| Pooler | Multiplexes many client connections onto fewer backend connections | Pooling mode, session semantics, transactions, prepared statements, and resets |
| Cloud database proxy | Manages connections to managed DBs, optionally integrating IAM | Proxy identity, target DB, network path, TLS, quotas, and failover |
| Driver connection cache | Library or runtime connection caching mechanism | Lifecycle, concurrency, stale connections, and credential refreshes |

If an app runs 20 replicas, each with a max pool of 20 connections, behind a proxy with its own backend pool, total connections and queues must be calculated across both layers. Never treat one layer's pool cap as a system-wide limit.

### Proxy Pooling Modes

Poolers often support multiple modes:

- **Session pooling:** one client connection binds to a backend connection for the session lifetime. Better compatibility with session state at lower multiplexing density.
- **Transaction pooling:** backend connections are assigned for a transaction's duration, then may serve other clients. Avoid relying on session state persisting across transactions.
- **Statement pooling:** backend connections may be returned after each statement. This limits transaction/session features and suits only specific workloads.

Transaction or statement modes break application assumptions if code relies on temporary tables, session variables, session-level advisory locks, cursors, or prepared statements incompatibly. Check pooler docs and test the specific driver before switching modes.

## Calculating total system-wide connections

Pool size is typically configured per process, not application-wide. Across multiple replicas, worker processes, or background schedulers, maximum connections multiply.

Example:

- 8 API replicas, each with max pool size 12.
- 4 worker replicas, each with max pool size 6.
- Migration jobs opening up to 3 connections.
- Reporting service opening up to 5 connections.

Potential total limit:

\[
8 \times 12 + 4 \times 6 + 3 + 5 = 128
\]

This excludes DBAs, monitoring, replication, failover, administration, and other applications. Reserve headroom for operational tasks and load bursts.

In capacity models, account for:

- Maximum replicas during autoscaling or rollouts.
- Processes/workers per pod or VM.
- Max pool size per process and per database endpoint.
- Connections from migration, backup, reporting, and operational tools.
- Backend connections opened by proxies/poolers.
- Database connection limits and reserves for admin/replication.
- Spikes during rolling deployments or reconnect storms.

Never set pool maximums equal to the entire database limit. If every service claims full quota, the system oversubscribes. Allocate connection budgets per workload, prioritize critical services, and cap autoscaling based on database capacity.

## Pool sizes, queues, and timeouts

Three setting groups directly affect availability:

- **Pool maximum:** maximum concurrent connections the pool lends or maintains per library semantics.
- **Acquire / connection timeout:** how long requests wait to borrow or open a connection.
- **Idle / max lifetime:** how long idle or total-lived connections remain open before closure.

Raising pool maximums does not yield linear throughput gains. Databases saturate on concurrent query contention, locks, CPU, I/O, or context switching. Measure real load to find saturation points.

Wait queues should be bounded with timeouts. When pools saturate, fail cleanly with backpressure rather than parking requests indefinitely. Retries need caps and backoff; synchronized retries trigger thundering herds hindering database recovery.

Parameters to inventory:

| Parameter | Meaning | Risk if Misconfigured |
|---|---|---|
| Maximum pool size | Max connections | Too large exhausts DB; too small grows queues |
| Minimum idle | Minimum idle connections retained | Too high wastes baseline connections across replicas |
| Acquire timeout | Time waiting for a connection | Too long ties up requests/threads; too short causes false errors under spikes |
| Connection timeout | Time to open a new connection | Too long queues requests; too short fails on transient network slowness |
| Idle timeout | Time keeping idle connections open | Too long wastes resources; too short causes reconnect churn |
| Max lifetime | Maximum age of a connection | Too long retains old sessions/certs; too short causes churn |
| Validation timeout | Time checking connection health | Too long slows borrows; too short drops healthy connections |
| Leak detection threshold | Threshold alerting on long-held borrows | Too low creates noise; does not auto-reclaim connections |
| Queue / pending limit | Max requests waiting for a connection | Unbounded queues exhaust memory and threads |
| Idle connection test | How idle connections are verified | Too frequent adds load; none risks serving stale connections |

Parameter names and behavior vary by driver/pool library. Read documentation for the exact deployed version rather than assuming identical names behave identically.

## Connection leaks and lifecycle management

Connection leaks happen when code borrows a connection and fails to return it—commonly due to exceptions, early returns, or unclosed resources. Over time, pools run dry and new requests stall even while the database remains healthy.

Safe patterns ensure release on every execution path:

~~~javascript
async function loadOrder(pool, orderId) {
  const client = await pool.connect();
  try {
    const result = await client.query(
      "SELECT id, status FROM orders WHERE id = $1",
      [orderId]
    );
    return result.rows[0] ?? null;
  } finally {
    client.release();
  }
}
~~~

In this Node.js `pg` example, `finally` guarantees the client returns to the pool even if the query throws. For transactions, roll back on errors before releasing; never return a connection stuck inside an open transaction.

~~~javascript
async function updateOrder(pool, orderId, newStatus) {
  const client = await pool.connect();
  let discardConnection = false;
  try {
    await client.query("BEGIN");
    await client.query(
      "UPDATE orders SET status = $1 WHERE id = $2",
      [newStatus, orderId]
    );
    await client.query("COMMIT");
  } catch (error) {
    try {
      await client.query("ROLLBACK");
    } catch {
      discardConnection = true;
    }
    throw error;
  } finally {
    client.release(discardConnection ? new Error("Connection state is uncertain after rollback failure") : undefined);
  }
}
~~~

This illustrates `pg-pool` semantics: the connection releases exactly once in `finally`; if rollback fails, passing an error instructs the pool to discard the connection rather than reuse uncertain state. Production code should preserve original errors, emit redacted logs, and test error/commit-failure branches for the exact library version in use.

## Session state leakage across requests and tenants

Reused connections can retain session state depending on database and driver. Examples:

- Current role or temporarily assumed roles.
- Current search path/schema.
- Session variables or application contexts.
- Temporary tables and temporary objects.
- Session-level advisory locks.
- Isolation levels, timezones, or session settings.
- Prepared statements, cursors, or transaction states.
- Context used for row-level security.

If Request A sets a tenant context and returns the connection without resetting, Request B may inherit A's context. Consequences include reading the wrong tenant's data, misapplying row-level security, or querying unexpected schemas.

### Protection Rules

1. Never rely on session state set once remaining accurate for subsequent requests.
2. Set request context inside the transaction using transaction-local mechanisms when supported by the database.
3. Commit or roll back before releasing.
4. Reset session state via driver/pooler-supported mechanisms.
5. Discard connections from the pool whenever clean state cannot be verified.
6. Never share one connection across two concurrent requests.
7. Explicitly test Tenant A and Tenant B reusing the same pool.

In PostgreSQL, `SET LOCAL` inside a transaction scopes values solely to that transaction. Ensure transactions always finish and RLS policies read context from protected sources. Never pass an unverified client-declared tenant value.

~~~sql
BEGIN;
SET LOCAL app.current_tenant = 'tenant-from-authenticated-context';
SELECT id, total
FROM app.orders
WHERE tenant_id = current_setting('app.current_tenant')::uuid;
COMMIT;
~~~

This illustrates session context scoping; ensure the tenant value is derived backend-side from an authenticated principal rather than untrusted payloads. Custom PostgreSQL settings can be overwritten by the session role; therefore, this pattern prevents accidental state bleed between transactions in a controlled app, yet is not a standalone tenant isolation boundary against an attacker able to run arbitrary SQL under the same DB role. Do not rely solely on GUC values to defend against SQL injection or cross-tenant access. For stronger isolation, consider per-tenant DB principals, DB/proxy-enforced identity mechanisms that application roles cannot spoof, or dedicated privilege and data-access function designs; still verify RLS and effective permissions via testing.

## Transaction boundaries and connection reuse

A transaction must start, commit, or roll back on the exact same connection. Returning a connection to the pool with an open transaction holds locks, retains snapshots, or bleeds unfinished transactions into the next request.

Pitfalls to avoid:

- Starting a transaction and returning early without rollback.
- Catching exceptions while forgetting rollback.
- Committing partial logic then retrying the full non-idempotent operation.
- Holding transactions open across external API calls or user input waits.
- Running queries on a different connection than the one holding the transaction.
- Using long-running transactions spanning unrelated tasks.

Keep transactions brief, perform external network calls outside transactions when feasible, and use outbox/inbox or appropriate workflows to coordinate databases with message brokers. On failure, release connections only after rollback succeeds or discard the connection.

## Credential rotation and connection pools

Changing a password, token, or certificate does not necessarily disconnect already-authenticated connections. Pools may keep reusing old connections until closed, idle-timed out, or reaching max lifetime. This matters during credential leaks or urgent revocations.

Determine:

- Does the pool read credentials only at startup or on every new connection?
- Do open connections keep working after credentials are revoked?
- Do expired tokens drop active connections or only new authentications?
- Will new certificates be used when opening subsequent connections?
- Can the pool refresh secrets and cycle connections by version?
- Is there a way to drain the pool and close old connections?
- Do proxies/poolers retain backend sessions after clients disconnect?

### Planned Rotation

- Create new credentials/certificates or update workload identity bindings.
- Update secret providers and confirm consumers read the new version.
- Open new connections using new credentials and verify the intended principal.
- Drain or cycle out old connections via max lifetime and capacity controls.
- Confirm no pooled connections remain on old credentials.
- Revoke old credentials and verify audits.

### Emergency Revocation

When credentials leak, assess whether attackers hold open sessions. Rotating a password stops new logins yet may not terminate active sessions. Coordinate disabling roles, terminating sessions, revoking tokens/certificates, blocking network paths, or halting workloads per response procedures. Before mass session termination, assess transaction impact and recovery steps.

## TLS, certificates, and proxy connections

Pools hold connections longer than single requests. Understand how drivers and proxies handle TLS, certificate rotation, and failover:

- Enable TLS for all sensitive connections.
- Clients verify database/proxy certificate chains and hostnames.
- Update CA bundles on schedule with overlap during CA rollovers.
- Never disable certificate verification as a temporary workaround.
- Clarify TLS termination across client-to-proxy and proxy-to-database hops.
- When using mTLS, map client certificate identities to proper principals.
- On endpoint failover or DNS changes, detect and replace stale connections.
- Never let pools reuse broken sockets or untrusted peers.

Encrypted connections do not guarantee authorization. Pools must use properly scoped principals, and databases must still authorize operations.

## Proxies, PgBouncer, and pooling modes

Poolers cut backend connection counts and let multiple apps share a database, while introducing an additional trust point and configuration layer:

- Listeners and admin consoles may become exposed unexpectedly.
- Proxy authentication and database authentication may diverge.
- Proxies may map many clients to one shared DB user, obscuring per-workload audits.
- Transaction pooling discards session state between transactions.
- Prepared statements, temporary objects, and advisory locks may break in certain modes.
- Backend pools can saturate while client connections still queue.
- Proxies may hold backend connections after client disconnects.
- Failover and DNS refreshes can spark reconnect storms.

Use distinct users/identities or trusted metadata to attribute callers where supported. Open admin endpoints strictly to authorized operators; manage proxy credentials separately; block direct backend connections that bypass proxy policies when controls depend on them.

## Serverless, autoscaling, and connection storms

Serverless functions or autoscaling workloads can spin up many instances rapidly. If each instance spawns its own pool, total connections can spike past database limits.

Scenarios:

- Scale-outs creating hundreds of pools simultaneously.
- Cold starts opening bursts of connections per instance.
- Rolling deployments running old and new versions side by side.
- Retries during database slowdowns piling up requests and connections.
- Functions leaking pools beyond invocations or creating a fresh pool per invocation.
- Failovers forcing every instance to reconnect simultaneously.

Mitigations:

- Budget connections against maximum replica counts, not averages.
- Use small pools for short-lived functions or place a proxy/pooler in front.
- Reuse pools across invocations when runtimes support stable process lifecycles.
- Cap concurrency and batch sizes.
- Use backoff with jitter on reconnects.
- Cap acquire timeouts and pending queues.
- Use circuit breakers or backpressure to stop retry storms.
- Monitor connection counts per service, instance, principal, and database.

Never spawn a new pool per request or invocation when runtimes can reuse pools. Conversely, do not leave pools/connections dangling after runtime teardown if unsupported by the platform.

## Pool exhaustion and availability protection

Pool exhaustion stems from slow queries, lock contention, leaks, undersized pool maximums, or traffic spikes. When pools fill, requests queue; unbounded queues exhaust memory/threads before the database recovers.

Controls:

- Cap pool sizes and total connection budgets.
- Enforce acquire timeouts and pending queue limits.
- Set appropriate query timeouts and transaction timeouts.
- Track active, idle, pending, wait times, and connection creation rates.
- Use bulkheads to separate critical pools from background task pools when needed.
- Cap worker and batch job concurrency.
- Apply backpressure instead of immediate retries.
- Prevent connection leaks with `finally`/`try-with-resources` and leak alerts.
- Fix slow queries and lock contention rather than blindly raising pool size.
- Reserve connection headroom for DBAs, monitoring, replication, and failover.

Pool timeouts are often symptoms rather than root causes. Correlate pool metrics with database CPU, I/O, active queries, locks, connection counts, and downstream latency.

## Observability and auditing of connection pools

Useful metrics:

| Metric | Meaning | Warning Signals |
|---|---|---|
| Active connections | Connections currently borrowed | Pegged near max or climbing steadily |
| Idle connections | Connections available | Too many across many replicas |
| Pending borrowers | Requests waiting for a connection | Sustained growth or never dropping to zero |
| Acquire wait time | Time spent obtaining a connection | Abnormal P95/P99 spikes |
| Acquire timeout count | Failed connection acquisitions | Spikes overall or by workload |
| Connection creation rate | Rate of opening new connections | Reconnect storms or churn |
| Connection lifetime | Age of connections | Connections outliving policy |
| Validation failures | Unhealthy connections detected | Stale sockets, failovers, or network drops |
| Leak warnings | Connections held too long | Missing releases or long transactions |
| Query / transaction duration | Connection hold duration | Slow queries starving pools |
| DB connection count | Total connections seen by database | Exceeding budget or unexplained growth |

Logs should capture service identity, database endpoint reference, pool name, request/correlation ID, acquire/release result, timeouts, and essential transaction state. Never log passwords, tokens, raw connection strings, or sensitive payloads.

Avoid high-cardinality metric labels like user ID, tenant ID, or request ID if they risk overwhelming monitoring backends. Use controlled logs/traces or aggregate by service, environment, and operation.

## Designing a connection pool inventory

Each pool needs a separate record by workload and database endpoint, as two instances of the same service may use different configs or principals.

| Field | Details to Record |
|---|---|
| Pool ID | Pool identifier |
| Application / workload | Owning service, worker, function, or job |
| Owner | Accountable team |
| Environment | Dev, staging, production, or other environment |
| Database endpoint | Cluster, host reference, database, and region |
| Driver / pool library | Library name and version |
| Principal / identity | DB role, workload identity, or proxy identity |
| Credential source | Secret manager, IAM token, certificate, or proxy |
| Pool maximum / minimum | Max connections and minimum idle |
| Replica / process count | Max instances/processes and autoscaling ceiling |
| Connection budget | Portion of DB quota allocated to the workload |
| Acquire / connect timeout | Wait times for borrowing and opening connections |
| Queue limit | Max waiting requests and full-queue behavior |
| Idle / max lifetime | Policy for closing idle or aged connections |
| Validation / leak detection | Health validation and leak detection settings |
| Transaction / reset | Rollback, session reset, and tenant context handling |
| Proxy / pooling mode | Proxy, pooler, session/transaction/statement mode |
| TLS / certificate | TLS, hostname verification, CA, and rotation |
| Retry / backpressure | Retries, jitter, circuit breakers, and concurrency caps |
| Metrics / audit | Active/idle/pending, waits, timeouts, DB audits, and alerts |
| Lifecycle / evidence | Active/deprecated, config reference, tests, and verification date |

Never store secret values or raw connection strings in the inventory. Use secret references and redacted configs. Clarify whether pools are instantiated once per process or per request—a critical distinction for connection budgeting.

## Workflow for discovering and assessing connection pools

### 1. Define Scope

List database clusters, endpoints, proxies, workloads, processes, pods, serverless functions, environments, and owners. Include API runtimes, workers, migrations, reporting, backups, monitoring, and admin tools.

### 2. Discover Pool Implementations

Inspect source code, dependencies, runtime configs, deployment manifests, and proxy settings to locate pool initialization. Document driver/library versions, pool lifecycles, per-process vs. per-request instantiation, and credential sources.

### 3. Calculate Connection Budgets

Record pool max/min, replica ceilings, process counts, autoscaling, rolling deployments, and auxiliary connections. Sum maximum system-wide connections and compare against database limits, proxy backend limits, and operational headroom.

### 4. Evaluate Queues and Timeouts

Verify acquire timeouts, connect timeouts, pending queues, idle timeouts, max lifetimes, validation, and retries. Check backpressure, concurrency, query timeouts, and saturation behavior.

### 5. Evaluate Sessions and Transactions

Inspect all session state, roles, schemas, tenant contexts, temporary tables, prepared statements, transactions, and advisory locks. Confirm release/reset across success and exception paths; verify no prior request state leaks to later requests.

### 6. Evaluate Identities, Credentials, and TLS

Verify principals, secret sources, token/certificate lifetimes, server certificate verification, proxy identities, and rotation behavior. Check whether old connections survive revocation and how pools drain.

### 7. Test and Observe

Use test databases and test workloads. Verify pool limits, wait timeouts, leak warnings, rollbacks, resets, tenant isolation, credential rotation, failover, and reconnect backoff. Correlate pool metrics with database metrics.

### 8. Record and Update Inventory

Document pool ID, workload, endpoint, principal, library, connection budget, timeouts, resets, proxy mode, TLS, owner, evidence, and priority. Update whenever replicas, drivers, pool configs, proxies, credentials, or database limits change.

## Example: multi-tenant API using a PostgreSQL pool

An API serves multiple tenants over one application pool to PostgreSQL. Each request authenticates at the app layer, and the backend resolves tenant from the verified principal. Connections are borrowed, open a transaction, set transaction-local tenant context, run queries, and commit/roll back before returning.

~~~javascript
async function listOrders(pool, authenticatedPrincipal) {
  const client = await pool.connect();
  let discardConnection = false;
  try {
    await client.query("BEGIN");
    await client.query(
      "SELECT set_config('app.current_tenant', $1, true)",
      [authenticatedPrincipal.tenantId]
    );
    const result = await client.query(
      "SELECT id, status, total FROM app.orders ORDER BY created_at DESC"
    );
    await client.query("COMMIT");
    return result.rows;
  } catch (error) {
    try {
      await client.query("ROLLBACK");
    } catch {
      discardConnection = true;
    }
    throw error;
  } finally {
    client.release(discardConnection ? new Error("Connection state is uncertain after rollback failure") : undefined);
  }
}
~~~

This uses `set_config` with a third parameter of `true` to scope the setting strictly to the PostgreSQL transaction. Tenant ID must come from the verified principal controlled by the backend. Pair with appropriate RLS policies, database grants preventing callers from disabling policies, and guaranteed transaction termination. Connections release once; failed rollbacks cause the pool to discard the connection.

### Scenarios to Verify

| Scenario | Expected Outcome |
|---|---|
| Tenant A borrows connection then returns to pool | Transaction closes; A's context no longer holds |
| Tenant B reuses same connection | Accesses only B's data per new principal/context |
| Query throws exception | Rollback succeeds before release |
| Rollback fails | Connection discarded from pool |
| Request holds connection too long | Leak warning/timeout and telemetry recorded |
| Load exceeds pool max | Bounded queue; controlled request timeout or backpressure |
| Credentials rotated | New connections use new credentials; old connections drain on schedule |
| Database failover | Broken connections discarded and reconnects use backoff |

## Prioritizing connection pool risks

Factors when ranking:

- Can total pool capacity exceed database/proxy connection limits?
- Does the pool have unbounded queues or overly long timeouts?
- Are there connection leaks, long transactions, or slow queries?
- Are session state, tenant contexts, or roles reset cleanly?
- Do multiple tenants or services share principals/connections?
- Do old connections stay active after credential rotation/revocation?
- Are pools created per request or per serverless invocation?
- Can retries/reconnects trigger storms after failover?
- Is proxy pooling mode compatible with application session features?
- Do metrics distinguish pool exhaustion from database saturation?

| Priority | Indicative Signals | Action |
|---|---|---|
| Critical | Session/tenant state bleeds across requests, revoked rights stay active, or pool disrupts database | Isolate affected workloads/connections, block misrouted access, handle sessions/credentials per incident workflow |
| High | Pool multiplication exceeds budget, unbounded queues, leaks, or unrolled-back transactions | Cap capacity, fix lifecycle handling, and add backpressure |
| Medium | Timeouts, lifetimes, resets, metrics, or rotation incomplete | Complete settings and verify on schedule |
| Low | Budgets, resets, timeouts, identities, and monitoring clear | Maintain periodic reviews |

This is a reference framework. Actual priorities reflect data sensitivity, availability impact, cross-tenant exposure, and lingering privileges.

## Testing and verification after remediation

Tests must prove pools bound resources and never mix state across requests:

- Total connections at maximum replica scale stay within allocated budgets.
- Pools are not recreated per request when process reuse is intended.
- When full, pending queues and acquire timeouts behave properly.
- Every code path returns connections across success, exception, and cancellation.
- Transactions commit/roll back before release.
- Broken connections or failed rollbacks are discarded from the pool.
- Session state, roles, schemas, tenant contexts, and temporary state do not leak to subsequent requests.
- Tenants A and B reusing the pool cannot cross-read data.
- Pools never use over-privileged principals.
- TLS verifies certificates and hostnames.
- Credential rotation shifts new connections to new credentials and drains old ones.
- Revocation handles active sessions per policy.
- Proxy pooling modes work properly with prepared statements, temp objects, and transactions.
- Failovers cause no reconnect storms; retries use backoff/jitter.
- Metrics capture active, idle, pending, waits, timeouts, leaks, and DB connection counts.
- Logs contain no passwords, tokens, or connection strings.

Use test databases, mock data, and bounded workloads. Never induce heavy load or exhaust connections in production. For capacity tests, agree on concurrency, duration, stop thresholds, and test-environment owners beforehand.

## Maintaining the inventory across the lifecycle

Connection pools change when apps scale, add workers, swap drivers, introduce database proxies, or update credentials. Update the inventory when:

- Adding or removing APIs, workers, migration jobs, or serverless functions.
- Changing replica counts, process counts, autoscaling ceilings, or rollout strategies.
- Changing pool libraries, drivers, versions, or lifecycles.
- Changing pool max/min, acquire timeouts, queues, idle timeouts, or max lifetimes.
- Changing database endpoints, proxies, poolers, or pooling modes.
- Changing principals, secret providers, tokens, certificates, or TLS trust bundles.
- Changing session resets, transaction helpers, tenant contexts, or RLS policies.
- Changing database connection limits, failover, or replication topologies.
- Detecting leaks, pool exhaustion, reconnect storms, or session state leakage.

Review pool configs during code reviews and IaC/deployment reviews. Track drift between app configs and live database capacity. When retiring a service, close pools, revoke principals/secrets, remove proxy mappings, and confirm no lingering connections or sessions remain.

Useful metrics include connection budget per workload, pools created per process/request, active/idle/pending counts, acquire wait P95/P99, timeout rates, connection creation rates, leak warnings, connection age, DB peak utilization, sessions surviving rotation, and detected tenant/session leaks.

## Common misconceptions

- **Pool max is total app connections.** It is usually a per-process or per-instance cap; multiply by replicas and workers.
- **Bigger pools always increase throughput.** Databases often saturate on CPU, I/O, or locks before handling more concurrent queries.
- **Releasing a connection guarantees a clean session.** Session state and transactions can persist unless reset/rolled back.
- **Changing a password instantly drops all connections.** Authenticated sessions may keep running depending on the database.
- **Pool timeouts are always pool bugs.** Slow queries, locks, or database saturation can also drain pools.
- **Transaction pooling fits every app.** Session-level state, temp tables, and prepared statements may misbehave.
- **Leak detection fixes connection leaks automatically.** It normally only alerts; code must still release properly.
- **One pool shared across tenants is always safe.** Safe only when session/transaction contexts are strictly isolated and reset.
- **Serverless handles small requests so needs no budget.** Scale-outs and cold starts can cause connection storms.
- **Enabling TLS is enough.** Clients must still verify server certificates and hostnames.
- **Proxies eliminate all connection risks.** Proxies introduce listeners, identity mappings, pooling modes, and admin rights needing protection.
- **Zero timeout alerts mean a healthy pool.** Track pending counts, wait times, active, idle, and DB saturation.

## Self-check

1. What problems do connection pools solve, and what security risks do they introduce?
2. Distinguish application pools from database proxies/poolers.
3. Why must pool maximums be multiplied by replica and process counts?
4. How do pool exhaustion, connection leaks, and reconnect storms differ?
5. How can session state leakage expose tenant data?
6. Why must transactions be committed or rolled back before releasing a connection?
7. How does credential rotation affect already-open connections?
8. Which session features may break under transaction pooling?
9. Which metrics distinguish pool saturation from database saturation?
10. Which changes should trigger a review of the connection pool inventory?

## Conclusion

Connection pools manage resources and state between applications and databases. Safe governance requires summing connections across all replicas/processes, bounding queues and timeouts, ensuring every code path releases connections, rolls back transactions, and resets session state. Pay particular attention to tenant context, roles, credential rotation, TLS, proxy pooling modes, and behavior during failover or autoscaling. When pools tie to dedicated workload identities, explicit connection budgets, thorough telemetry, and lifecycle-tracked inventories, organizations reduce resource exhaustion, state bleed, and keep database access strictly within scope.
