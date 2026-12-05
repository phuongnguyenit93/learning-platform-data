# JDBC, Connection Pools, and Extra Load from Concurrent Node Access

When deploying Spring Session JDBC across multiple instances, every application node reads and writes sessions to a single shared database. Each JVM maintains its own connection pool, so the database load is the sum of all pools, all incoming requests, and background tasks. A HikariCP configuration that behaves reasonably on one machine can overload the database when instance counts grow, or when autoscaling or rolling deployments run extra nodes concurrently.

The design should start from a **database-level connection budget**, then allocate per node based on the maximum number of replicas that can run simultaneously. Account for connections reserved for business queries, migrations, schedulers, administrative tools, and headroom. You must also measure the number of session operations per request, connection hold times, and cleanup schedules to understand actual load.

## 1. Multi-Node Model Sharing One JDBC Repository

With Spring Session JDBC, each application node has its own `DataSource` and connection pool. These pools do not share connection objects with one another; they open independent connections to the database.

```mermaid
flowchart TD
    LB[Load balancer] --> N1[Application node A]
    LB --> N2[Application node B]
    LB --> N3[Application node C]
    N1 --> P1[HikariCP pool A]
    N2 --> P2[HikariCP pool B]
    N3 --> P3[HikariCP pool C]
    P1 --> DB[(Shared relational database)]
    P2 --> DB
    P3 --> DB
    DB --> S1[SPRING_SESSION]
    DB --> S2[SPRING_SESSION_ATTRIBUTES]
```

For example, three nodes each configured with `maximumPoolSize=15` can open up to 45 connections from this application alone. Scaling to 8 nodes raises the maximum to 120. The database does not distinguish one large pool from many small pools; it sees the aggregate connections from all clients.

Spring Session JDBC enables sharing sessions across instances, yet that shared access also means every instance adds read/write load against the same schema, indexes, transactions, and connection budget.

## 2. How Does a Single Request Generate JDBC Session Load?

Not every HTTP request needs to touch the session. However, when a request uses `HttpSession`, the Spring Session filter and repository may look up the session, load attributes, update metadata, and save changes when the request completes.

Operations that commonly contribute to load:

- Looking up the session by `SESSION_ID` when a request carries a valid cookie.
- Reading attributes from `SPRING_SESSION_ATTRIBUTES`.
- Updating `LAST_ACCESS_TIME` or timeout metadata per repository policy.
- Inserting/updating attributes when the application mutates the session.
- Deleting the session and attributes on logout or invalidation.
- Looking up sessions by principal when multi-session management features are active.
- Cleaning up expired sessions.

The exact SQL statement count depends on Spring Session version, `SaveMode`, `FlushMode`, request type, and repository implementation. Do not assume each request always uses one connection or emits exactly one SQL query. Observe query logs/metrics in a test environment under a production-like workload.

### Impact of Session Size

Sessions containing many attributes or large objects increase serialization time, bytes written, and SQL execution duration. If a request modifies one small field while the repository has to rewrite many attributes, write amplification can rise noticeably.

Keep sessions small; avoid storing large entities, lazy-loaded object graphs, transaction payloads, or business caches. Store only identifiers and concise state needed for web flows; authoritative data belongs in business schemas.

## 3. Each Node Has an Independent Connection Pool

HikariCP manages connections for each `DataSource` inside each JVM. Key settings to consider:

| Property | Meaning |
|---|---|
| `maximumPoolSize` | Maximum number of connections the pool can allocate |
| `minimumIdle` | Minimum number of idle connections the pool tries to maintain |
| `connectionTimeout` | Maximum time a thread waits to borrow a connection from the pool |
| `idleTimeout` | Time an idle connection may be retired when pool size exceeds `minimumIdle` |
| `maxLifetime` | Maximum lifetime of a connection before the pool replaces it |
| `validationTimeout` | Maximum time to validate connection liveness |
| `leakDetectionThreshold` | Threshold to log warnings when a connection is held too long for diagnostics |

These properties apply per pool. With multiple nodes, multiply by the maximum number of nodes that can run simultaneously, including during deployments.

## 4. Calculating the Connection Budget at the Database Level

Never set `maximumPoolSize` equal to the database's entire `max_connections` on each node. First determine how many database connections can be allocated to the session application after subtracting other consumers.

A simple budgeting formula:

\[
P_{node} \leq \left\lfloor\frac{C_{db}-C_{reserve}-C_{other}-C_{headroom}}{N_{peak}}\right\rfloor
\]

Where:

- `C_db`: usable database connection limit.
- `C_reserve`: connections reserved for DBAs, health/monitoring, migrations, and operational tasks.
- `C_other`: connections allocated to other applications, workers, or services.
- `C_headroom`: buffer for traffic spikes or connection replacement.
- `N_peak`: peak concurrent application nodes, including both old and new replicas during rolling deployments.
- `P_node`: maximum pool size per node.

### Allocation Example

Suppose the database allows up to 160 connections. You reserve 30 connections for admin and migrations, 20 for other services, and 20 for headroom. The Spring Session application can run up to 9 nodes during autoscaling/rolling deployments.

| Item | Connections |
|---|---:|
| Database limit | 160 |
| Admin and migrations | 30 |
| Other services | 20 |
| Headroom | 20 |
| Maximum budget for this application | 90 |
| Peak node count | 9 |
| Max pool size per node | 10 |

With `maximumPoolSize=10`, the 9-node peak totals 90. With 5 normal nodes, the maximum total is 50. During a deployment that temporarily scales to 9 nodes, total connections stay within budget.

This is only an initial safety cap. Actual optimal pool size also depends on connection hold time, database CPU/I/O, locking, latency, and measured throughput. Never enlarge the pool merely because requests are waiting; a larger pool can push more concurrent queries into the database and worsen contention.

## 5. Estimating Concurrency from Query Rate and Connection Hold Time

A useful estimate applies Little's Law to connection busy time:

\[
C_{busy} \approx \lambda_{db} \times W_{connection}
\]

Where `λ_db` is JDBC operations per second and `W_connection` is average connection hold time per operation in seconds. This estimates average concurrency, not a mandatory maximum pool size.

Example:

- 200 requests/second hit session-backed endpoints.
- On average, each request triggers 2 JDBC session operations requiring a connection.
- Operation rate is roughly 400 operations/second.
- Each operation holds a connection for an average of 20 ms, or 0.02 seconds.

\[
C_{busy} \approx 400 \times 0.02 = 8
\]

Roughly 8 busy connections are needed on average for session operations under these assumptions. Traffic spikes, latency distributions, slow queries, long transactions, and other business queries can push concurrency higher. Measure p95/p99 and peak windows, then verify the database can sustain that concurrency.

If requests hold connections too long due to locks or missing indexes, growing the pool may simply queue more queries behind locks. Prioritize reducing connection hold time and tuning query plans before raising limits.

## 6. Configuring HikariCP per Node

Example Spring Boot configuration for one node:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/appdb
    username: ${SESSION_DB_USERNAME}
    password: ${SESSION_DB_PASSWORD}
    hikari:
      maximum-pool-size: ${SESSION_DB_POOL_MAX:10}
      minimum-idle: ${SESSION_DB_POOL_MIN_IDLE:2}
      connection-timeout: 2000
      validation-timeout: 1000
      idle-timeout: 600000
      max-lifetime: 1740000
  session:
    jdbc:
      initialize-schema: never
    timeout: 30m
```

These are illustrative values, not defaults to copy verbatim. `maximum-pool-size` must be derived from peak node count and the database budget. `minimum-idle` also multiplies by node count; for instance, 9 nodes × 2 idle connections creates around 18 minimum idle connections if every pool maintains that floor.

`max-lifetime` should be lower than any connection lifetime limit enforced by the database, proxy, or network infrastructure, with a safe margin. `connection-timeout` must align with request latency budgets; waiting too long holds web threads and grows request queues. Do not set timeouts so low that short traffic bursts cause false failures, nor so high that threads block indefinitely.

### Managing Secrets and Endpoints

Never put database usernames/passwords into committed config files. Use a secret manager or managed environment variables. All nodes must connect to the exact same database/schema with the same required DML privileges.

If using primary/replicas, session operations require read-after-write consistency. Reading from a lagging replica can cause the next request to miss a newly created session, update, or logout. Only use read replicas if your repository and topology guarantee fitting consistency; by default, ensure session reads and writes hit the same consistent data source.

## 7. Accounting for Node Count During Rolling Deployments and Autoscaling

Steady-state serving node count is rarely the peak node count. During rolling deployments, the orchestrator may start new nodes before stopping old ones. Autoscaling can also add replicas within minutes under load spikes.

For example, a deployment with 6 normal replicas, `maxSurge=2`, and capacity to autoscale 1 extra replica can run more than 6 nodes concurrently during transitions. Use the peak concurrent count from orchestrator settings and real operational scenarios when sizing pool budgets.

If each node is configured with a 20-connection pool assuming 6 nodes, normal total is 120. When a rollout spikes to 8 nodes, the total reaches 160; if the database allocates only 140 connections to the app, deployments can trigger pool timeouts even without increased user traffic.

Size pools for peak replica counts and test rollouts in staging. Under autoscaling, adding nodes scales total connections nearly linearly even when aggregate requests/second stays flat.

## 8. `minimumIdle` and the Impact of Multiple Pools

`minimumIdle` sets the floor of idle connections each pool tries to keep warm. Setting it too high per node lets cluster-wide idle connections consume a large fraction of the database budget.

For example, 12 nodes each with `minimumIdle=10` can hold roughly 120 idle connections. Those connections still consume database capacity limits even when executing zero queries.

If traffic varies sharply, you can set `minimumIdle` lower than `maximumPoolSize` so pools scale up and down with demand. However, measure connection creation latency and load patterns; creating new connections too frequently also carries overhead. HikariCP can be configured as a fixed-size or elastic pool depending on your goals.

Do not assume `minimumIdle=0` is always best or that pools must always stay full. Pick a floor suited to peak traffic, connection setup cost, and cluster-wide connection limits.

## 9. Shared JDBC Sessions and Query Costs

Spring Session tables typically consist of `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES`. The repository looks up the session row by session ID, then reads or writes associated attributes.

Key indexes in the standard schema typically include:

- Unique index on `SESSION_ID` for session lookup by ID.
- Index on `EXPIRY_TIME` to support expired-session cleanup.
- Index on `PRINCIPAL_NAME` for session lookup by user when needed.
- Composite primary key on `SESSION_PRIMARY_ID` and `ATTRIBUTE_NAME` in the attributes table.

Missing indexes or mismatched schema versions can slow queries, lengthen connection hold times, and cause pool saturation. Before enlarging pools, inspect execution plans, rows scanned, index usage, and query durations.

### Do Not Query Session Tables Directly in Business Code

Applications should use `HttpSession`, Spring Session APIs, or the provided repository. Custom SQL modifying session tables can bypass serialization, metadata, principal indexes, and lifecycle hooks. If reporting or admin tooling is needed, use supported APIs or controlled read-only queries without mutating internal structures directly.

## 10. Extra Load from Cleanup and Background Tasks

Beyond user requests, the database receives load from expired-session cleanup, schedulers, migrations, and admin tasks. With multiple nodes, decide which nodes run cleanup and at what cadence.

If every node runs a heavy cleanup task simultaneously without coordination, they can scan and delete the same ranges concurrently, generating unnecessary SQL load and lock contention. How to organize cleanup depends on your Spring Session version's cleanup mechanism and scheduler architecture:

- Confirm which cleanup tasks are enabled and their actual cron/interval schedule.
- Avoid running multiple full-table cleanups concurrently when unnecessary.
- Use a leader scheduler, distributed lock, or coordinated job scheduler if single execution is desired.
- If cleanup is partitioned, ensure nodes neither delete overlapping ranges nor leave gaps.
- Monitor deleted row counts, runtime duration, lock waits, and I/O load.

Do not add an ad-hoc SQL deletion job for session rows without understanding its relationship to the attributes table and repository expiration logic. Use Spring Session's built-in cleanup mechanism or a thoroughly tested maintenance/migration job.

## 11. Pool Exhaustion and Request Queuing

Pool exhaustion occurs when every connection in the pool is busy and incoming requests must wait. If no connection returns before `connectionTimeout`, HikariCP throws a connection acquisition timeout error.

Common symptoms:

- Rising `pending threads` waiting for a connection.
- Increasing connection acquisition times.
- Spiking request p95/p99 latency, followed by timeouts or 5xx responses.
- Hikari active connections pinned at `maximumPoolSize` for sustained periods.
- The database may be busy running queries, waiting on locks, or idle while connections are held too long in app code.

A pool timeout does not mean the database is down. Connections may be held too long by extended transactions, code holding connections across external service calls, slow queries, or leaks.

### Do Not Cure Pool Exhaustion by Raising Limits Indefinitely

Increasing `maximumPoolSize` may relieve short-term queuing, yet if the database has already hit CPU, I/O, or lock limits, adding connections only increases query contention. Diagnose why connections are busy first:

1. Slow session queries or missing indexes.
2. Transactions/connections held across code paths that do not need the database.
3. Connection leaks or code paths failing to close resources.
4. Overlapping cleanup jobs running concurrently.
5. Multiple new nodes booting simultaneously and opening pools in unison.
6. Increased database or network latency.

## 12. Connection Lifetime, Validation, and Database Failover

Database proxies, firewalls, or load balancers may close idle connections after a timeout. HikariCP's `maxLifetime` should be set below infrastructure limits so the pool proactively replaces connections before external components sever them.

`validationTimeout` and connection validation help detect dead connections. Never set validation timeout longer than connection timeout. For failover, verify that the driver and pool can evict broken connections, open fresh connections, and recover requests according to a safe retry policy.

Never blindly retry all session write operations indefinitely. A write may have reached the database while the response was lost; non-idempotent retries can duplicate effects. Bound retries, add backoff, and evaluate operation semantics.

During database failover, all nodes can detect broken connections simultaneously and open new connections at once—creating a connection storm. Mitigate this with sensible pool limits, backoff, controlled rollouts, and monitoring connection creation rates.

## 13. Transactions and When Sessions Are Saved

In the Servlet stack, Spring Session typically persists sessions along the request lifecycle, usually as the filter finishes handling the request. Business transactions in controllers/services may commit or roll back at a different time than session saving.

Do not assume business table updates and session updates share the same transaction merely because they use the same `DataSource`. That depends on the transaction manager, repository configuration, and filter/transaction ordering.

Example: a service updates an order inside `@Transactional`, then the request ends and Spring Session saves attributes. If the business transaction rolls back while the session was updated through another path, session state can diverge from business reality. Therefore:

- Never keep authoritative transaction state solely in the session.
- Never rely on the session to guarantee atomicity across business tables.
- If a business action requires transactionality, keep all consistent state within the same database transaction.
- Inspect transaction boundaries and session-save error handling at the end of requests.
- Define how to handle cases where the business commit succeeds while session save fails, or vice versa.

## 14. Schema Sharing and Access Permissions Across Nodes

All nodes must use a compatible schema and interpret session layout identically. Items to align:

- Same database/catalog and schema name.
- Same Spring Session table names or table-name configuration.
- Same migrated schema version prior to rollout.
- Compatible serialization of session attributes across application versions.
- Same principal name mapping and column types.
- Synchronized system clocks for consistent expiry calculations.
- DB account granted the required SELECT/INSERT/UPDATE/DELETE privileges.

Schema migrations should run as a controlled deployment step before new nodes use the updated schema. Never let every booting node race to execute DDL on startup. For rolling deployments, apply expand/contract if schema changes could affect running legacy nodes.

If node A and node B point to two different schemas or database endpoints, users may log in on A and miss their session on the next request to B. This is typically a topology configuration error rather than a cookie issue.

## 15. Monitoring Pools per Node and the Database Overall

Inspecting metrics from a single node is insufficient to understand aggregate database load. Track both per-node metrics and cluster totals.

### Per-Node HikariCP Metrics

- Active connections.
- Idle connections.
- Pending threads waiting for a connection.
- Maximum pool size and minimum idle.
- Connection acquisition time.
- Connection usage duration.
- Timeout counts and leak detection warnings.
- Connections created/closed over time.

### Database Metrics

- Total open connections and connections by application/user.
- Active queries, query latency, and top SQL by total time.
- CPU, memory, disk I/O, and buffer/cache hit ratios.
- Lock waits, deadlocks, and transaction durations.
- Rows read/updated/deleted in session tables.
- Cleanup job duration and affected row counts.

### HTTP/Session Layer Metrics

- Request rate for session-using endpoints.
- p50/p95/p99 latency.
- Session create/read/save/delete counts.
- Session size and attribute counts.
- Repository, serialization, and timeout errors.
- Rate of requests failing with pool timeouts.

Label metrics by instance/pod to spot a node with an abnormally busy pool while also viewing cluster totals. Never put session IDs or sensitive principals in metric labels due to cardinality and data-exposure risks.

## 16. Multi-Node Load Testing

Testing a single node does not capture aggregate load when all nodes share a database. Scenarios should simulate peak replica counts and deployment behavior.

A test plan:

1. Provision a database matching production engine/version with migrated Spring Session tables.
2. Run multiple application instances, each with its own pool and distinct metric identity.
3. Create sessions on node A, then send requests carrying the same cookie through nodes B/C.
4. Ramp up request rate and active session count gradually.
5. Mix read-only session workloads, small attribute updates, and large-session workloads.
6. Enable cleanup under controlled conditions and measure additional load.
7. Trigger a rolling deployment to temporarily increase node count.
8. Test autoscaling up to maximum replica count.
9. Simulate slow queries, lock waits, and database connection limits.
10. Simulate database failover or network interruptions.
11. Observe Hikari active/idle/pending counts, DB connections, query latency, and HTTP p95/p99.
12. Verify pool timeouts and session errors stay within acceptable thresholds.

Record request rates, session operations per request, busy connections, acquisition wait times, query times, and errors. Adjust pool sizes in small steps while observing the database; never tune solely from a single throughput figure.

## 17. Common Issues and Troubleshooting

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| Database hits connection limit after scaling out | Sum of all node pools exceeds budget | Recalculate `N_peak × maximumPoolSize` plus other service pools |
| Pool timeouts on a single node | Slow query, connection leak, or skewed traffic | Inspect per-node active/pending counts and usage duration |
| Pool timeouts cluster-wide | Database overload, locks, or insufficient connection budget | Check DB CPU, active queries, lock waits, and total connections |
| New deploy overloads the DB | Old and new nodes run concurrently and open pools | Account for max surge and cap pools for peak replicas |
| Many idle connections | High `minimumIdle` across many nodes | Sum minimum idle across nodes and tune based on measurements |
| Session queries grow slower over time | Missing index or bloated session table | Inspect execution plans, indexes, and cleanup |
| Cleanup causes spikes | Multiple schedulers run together or batch size too large | Coordinate cleanup and throttle batch sizes |
| One node sees the session, another misses it | Different DB/schema/table/serialization or replica lag | Compare datasource settings and read/write paths |
| DB failover triggers connection storm | All pools reconnect at once | Cap pools, add backoff, and watch connection creation rates |
| Session save fails at end of request | DB timeout or transaction/serialization error | Monitor repository exceptions and define response/error policy |

## 18. Deployment Checklist

- Derive the connection budget from the database limit and all shared clients.
- Use peak node count across autoscaling and rolling deployments to divide pool budgets.
- Deliberately configure `maximumPoolSize`, `minimumIdle`, `connectionTimeout`, `maxLifetime`, and validation.
- Do not scale pools beyond the database's query/lock processing capacity.
- Measure session operations and connection hold times under production-like workloads.
- Keep sessions small, keep schema indexes intact, and coordinate cleanup.
- Confirm every node uses the same database/schema, serializer, and compatible schema version.
- Run migrations before rollout; never let individual nodes race on DDL.
- Monitor per-node Hikari metrics alongside aggregate DB metrics.
- Test scale-out, rolling deployments, cleanup, pool exhaustion, and DB failover.
- Do not rely on sessions for business transaction guarantees.
- Protect DB secrets and never put session IDs in logs or metric labels.

When multiple nodes share Spring Session JDBC, every node brings its own connection pool and all pools draw from the same database limit. Pool sizes must be calculated from peak replica counts, session workload, connection hold time, and headroom for other services. Combining budgeted pool sizing, proper schemas/indexes, coordinated cleanup, and cluster-wide metrics lets the system scale without turning the database into a bottleneck as instance counts grow.
