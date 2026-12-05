# Observing Redis or JDBC Data Without Excessive Scan Load

Spring Session stores sessions in a shared store such as Redis or JDBC so multiple application instances can read the same state. In operations, teams need to know session counts, creation/deletion rates, TTLs, storage usage, read/write latency, connection errors, and expired-session cleanup status. However, session stores often hold massive numbers of keys or rows changing continuously. A query that scans the entire Redis keyspace or reads the whole `SPRING_SESSION` table can consume CPU, I/O, bandwidth, and connections from the very data store serving user requests.

The safe observability principle is prioritizing aggregated metrics exposed by Redis/databases, application metrics, and bounded queries. Only use `SCAN` or batched listing queries when genuinely necessary for sampling or investigating a specific issue. Never run a full scan on a short recurring cadence to power a session-count dashboard. Observation must also avoid reading session payloads, because attributes can contain personal data, authentication state, or sensitive business information.

In `SPRING_SESSION`, this lesson presents how to observe Redis and JDBC layer by layer, how to use `INFO`, `SCAN`, database statistics, indexes, and slow-query metrics, how to budget inspection tasks, and common operational pitfalls. The goal is detecting trends and anomalies without turning the monitoring system into a new source of load.

## 1. Why scanning the entire session store is dangerous

A session store differs from a rarely changing lookup table. Every authenticated request can read the session; requests modifying attributes can rewrite the session; access activity can update access timestamps/TTLs; expired sessions or logouts can delete keys/rows and related indexes. As concurrent users increase, these operations scale with them.

A monitoring task scanning every session every few seconds can:

- Compete for CPU with request-path session reads and writes.
- Generate heavy I/O or network traffic between monitor and datastore.
- Raise p95/p99 latency even when no new users arrived.
- Increase JDBC connection pool pressure or Redis client/command load.
- Produce inconsistent results as sessions are continually added, updated, and deleted mid-scan.
- Accidentally read sensitive data if queries fetch all attributes or Redis hashes.

In particular, a dashboard showing "current sessions" should not default to enumerating every session ID. Look for aggregated metrics, estimates from datastore statistics, or counts from application event streams where accuracy requirements and semantics are well-defined.

## 2. Identify the question before choosing an observation method

Not every operational question requires the same query type:

| Question | Data to observe | Low-overhead method |
|---|---|---|
| Is Redis/the database healthy? | Availability, connections, CPU, memory, replication, storage | Native datastore metrics and lightweight health checks |
| Is the session store growing fast? | Estimated keys/rows, creation/deletion rates, memory/table growth | Aggregated time-series metrics, without scanning individual sessions |
| Are TTLs being set? | Keys with expiration, average TTL, expired count, expiry index | Redis `INFO`/metrics or database statistics and bounded queries |
| Are session reads/saves slow? | Latency, command/query duration, pool waits, error rates | Application metrics, Redis commandstats/slowlog, DB query statistics |
| Are many expired sessions uncleaned? | Expired/cleanup backlog, sample count of overdue rows/keys | Index on expiration and bounded batch queries |
| Does one user have too many sessions? | Principal index or bounded principal lookup | Supported index query, only when required by business workflows |
| Why did a specific session fail? | One identified ID, minimal metadata | Targeted single key/row lookup with exact filter, no payload dump |

A practical rule: metrics answer trends; tracing/logs pinpoint requests; bounded queries aid investigations; full scans belong only to planned maintenance tasks with dedicated budgets.

## 3. Layers of observability to combine

```mermaid
flowchart TD
    A[Spring Session applications] --> B[Application metrics and traces]
    A --> C[Redis or JDBC repository]
    B --> D[Dashboard and alerts]
    C --> E[Native datastore metrics]
    C --> F[Bounded diagnostic queries]
    E --> D
    F --> G[On-demand investigation]
    G --> D
```

Observe at least four layers:

1. **Application:** requests needing sessions, create/read/save/delete counts, repository latency, timeout/serialization errors, and session-not-found counts.
2. **Redis or database:** CPU, memory, connections, command/query latency, replication, evictions, I/O, and storage health.
3. **Spring Session:** namespace/schema, TTL, expiration behavior, repository errors, and event processing if the application uses session lifecycle events.
4. **Deployment platform:** application instance count, deployment version, network latency, pool saturation, and configuration changes.

Metrics should carry low-cardinality labels such as application, environment, repository type, operation, and outcome. Never use session ID, user ID, cookie value, or principal as metric labels because value counts grow with users and can overload the metrics backend.

## 4. Observing Redis with aggregated metrics

Redis provides the `INFO` command to retrieve grouped statistics. This is usually a better starting point than listing keys:

```text
INFO server
INFO clients
INFO memory
INFO stats
INFO keyspace
INFO commandstats
INFO replication
```

Useful sections:

| Section | Usable information | Operational question |
|---|---|---|
| `server` | Version, uptime, relevant role | Did Redis recently restart or change version? |
| `clients` | Connected clients, blocked clients | Are connections spiking abnormally or clients blocking? |
| `memory` | Used memory, peak, fragmentation, eviction-related fields | Is the session store nearing memory limits? |
| `stats` | Total commands, keyspace hits/misses, expired/evicted keys | How is the cache/session workload shifting? |
| `keyspace` | Key count, keys with expiration, and average TTL per DB | Is the keyspace growing or TTL coverage changing? |
| `commandstats` | Call counts and CPU time per command | Which commands consume the most Redis time? |
| `replication` | Role, replica link, relevant replication offset/lag | Are replicas keeping up with the primary? |

Specific fields vary by Redis version and managed service. Collect at sensible intervals and track deltas/counter rates rather than looking only at raw cumulative totals. For instance, `expired_keys` is a cumulative counter; its rate of increase over a window is far more useful than a lifetime sum since server startup.

### 4.1. `INFO keyspace` is not an exact session count

`INFO keyspace` can report key counts per logical database and keys with expirations. However, a Redis database may contain many key types: sessions, indexes, caches, or other application data. Even if Spring Session uses a namespace prefix, total key counts do not automatically isolate session records.

In Redis Cluster, interpret metrics per node/shard. `INFO` from one node is not a cluster-wide snapshot. Do not sum primaries and replicas as if they were independent datasets; replicas hold copies of shards. Use managed-service metrics or collect per primary/shard to avoid double-counting.

### 4.2. `DBSIZE` is useful but does not count Spring Session exclusively

`DBSIZE` returns the key count in the Redis database served by that node. It is a fast aggregate gauge for a database, though:

- It does not filter by Spring Session's `redisNamespace`.
- It may include caches and keys from other applications.
- In Cluster mode, results must be interpreted per node and topology.
- It does not reveal per-key sizes or which sessions remain valid under application logic.

Use `DBSIZE` as a total-keyspace trend signal if the database is dedicated to sessions. If Redis is shared across applications, label the metric accurately as total DB keys rather than mislabeling it as "Spring Session count."

## 5. Never use `KEYS` in periodic monitoring

The `KEYS pattern` command scans for all matching keys and has complexity proportional to the total keys in the database. On a large keyspace, it can stall Redis noticeably and slow down all other requests. Because Redis executes commands on its server event loop, one heavy command impacts many clients at once.

Example to avoid in production monitoring:

```text
KEYS spring:session:*
```

Never place this command in health checks, scheduled jobs, dashboard refreshes, or actuator endpoints. To inspect a known key, query that exact key. If you must traverse the keyspace, use bounded batched `SCAN` within a strict budget and understand its limitations.

## 6. Using `SCAN` in a controlled manner

`SCAN` returns a cursor to iterate the keyspace incrementally. Example:

```text
SCAN 0 MATCH portal:session:* COUNT 200
```

The response contains the next cursor and a batch of keys. Keep calling with the updated cursor until cursor returns `0` if completing a full pass.

Characteristics to remember:

- `COUNT` is a hint for how many elements Redis aims to scan per step, not a hard limit.
- A single call can return fewer, more, or zero keys even before the cursor returns to `0`.
- A full `SCAN` pass still incurs total cost proportional to keyspace size.
- Keys can be added/deleted during iteration; results may contain duplicates and are not a consistent snapshot.
- `MATCH` filters output by pattern but does not turn a scan into an indexed lookup.
- Clients must track cursors properly and deduplicate if estimating counts.

`SCAN` is less blocking than `KEYS`, yet not free. Never run continuous scan loops at high frequency just to update dashboard counters.

### 6.1. Choosing COUNT and cadence within a budget

A smaller `COUNT` makes each batch lighter at the cost of more round trips; a larger `COUNT` cuts round trips while returning larger batches per step. Start with small batches, measure duration, received bytes, CPU, and impact on request latency before tuning.

An inventory job should have:

- Low frequency, running during maintenance windows or on-demand for investigations.
- A hard maximum runtime cap per execution.
- A cap on keys/bytes processed per run when a full scan is not required.
- Pauses between batches to yield resources to primary traffic.
- Cancellation/timeouts and metrics for scan duration, scanned keys, and returned keys.
- Protection against multiple application instances running the job simultaneously.

If the goal is merely sampling, stop after a fixed number of batches or keys. Do not label that a total session count; name it a sample or estimate.

### 6.2. Example bounded scan loop

The following pseudocode illustrates a batched investigative task, not complete production code:

```java
long cursor = 0L;
int batches = 0;
int maxBatches = 20;
int countHint = 200;

while (cursor != 0L || batches == 0) {
    ScanResult<String> page = scan(cursor, "portal:session:*", countHint);
    inspectOnlyKeyNames(page.getResults());
    cursor = page.getCursor();
    batches++;

    if (batches >= maxBatches) {
        break; // Result is a sample, not a full inventory.
    }
    pauseBriefly();
}
```

Exact APIs depend on the Redis client (Lettuce/Jedis) and cursor representation. When cursors are represented as strings or objects, do not cast them to `long` like the pseudocode. Never run this loop on a request thread; run it in a resource-bounded background worker and avoid blocking event loops.

### 6.3. Redis Cluster requires scanning per primary

In Redis Cluster, `SCAN` on one node iterates only the keyspace managed by that node. For a cluster-wide inventory, use a cluster-aware client or scan each primary according to current topology. Never scan both primaries and replicas and add the counts, because replicas mirror primaries. During resharding or failover, topology can shift; inventory results are best-effort observations.

With Sentinel, know which primary the client targets. Sentinel locates the current primary; it does not turn `SCAN` into a whole-cluster or whole-replica-set scan automatically.

## 7. Inspect metadata only; never read session payloads

Spring Session Redis may store session data and attributes in keys/fields depending on repository and version. Internal layouts are not stable business APIs. Avoid writing monitors tightly coupled to internal key names, encodings, or layouts without compatibility guarantees.

When investigating a known key, stick to minimal metadata:

```text
TYPE portal:session:<known-id>
TTL portal:session:<known-id>
PTTL portal:session:<known-id>
MEMORY USAGE portal:session:<known-id>
```

These commands are examples only when you know the exact key format and type for your repository. Do not run them in bulk across every key during a scan. `MEMORY USAGE` has a cost proportional to key structure; sample only small counts.

Avoid `GET`/`HGETALL` or dumping full session attributes for monitoring. Payloads can hold `SecurityContext`, principals, CSRF state, personal data, or business data. Logging full session IDs also leaks bearer credentials. If correlation is needed, use a hashed/anonymized identifier and log only minimal metadata.

## 8. Using commandstats, slowlog, and latency tools

Redis provides tools for observing commands and latency:

```text
INFO commandstats
SLOWLOG GET 20
LATENCY LATEST
```

- `INFO commandstats` reveals which commands are called most or consume the most aggregate CPU.
- `SLOWLOG GET 20` fetches a bounded number of slow-log entries; configure `slowlog-log-slower-than` and `slowlog-max-len` per operational policy.
- `LATENCY LATEST` reports latency events recorded by Redis per configuration and version.

Do not invoke these diagnostic commands too frequently. Slowlogs can capture command arguments; verify redaction policies and access controls before sharing logs. Never paste session IDs, tokens, or serialized attributes into incident tickets or ops chat.

On managed Redis services, some commands may be restricted or return limited details. Prefer provider-supplied metrics and dashboards if they offer sufficient granularity. Do not try to work around command restrictions by inventing extra scan load.

## 9. Observing TTL and expiration

Session TTL lets the datastore evict sessions automatically after policy-defined inactivity. In Redis, monitor:

- Keys with expiration in `INFO keyspace`.
- `avg_ttl` if your Redis version reports it for that database.
- Delta of `expired_keys` over time.
- `evicted_keys` to distinguish natural expiration from memory-pressure eviction.
- Application events/metrics for session expired/deleted if instrumented.

Never equate `expired_keys` with user logouts. It is a Redis key-expiration counter and may include non-session keys. One session can also involve multiple keys/indexes; thus expired key counts do not necessarily equal expired session counts.

Keyspace notifications can drive `SessionExpiredEvent`/`SessionDeletedEvent` depending on configuration and repository. However, Pub/Sub notifications can be missed if listeners disconnect; never use event counts as the sole authority for active session counts or access revocation. Combine TTLs, repository state, and application metrics.

### 9.1. Distinguishing expiration from eviction

`expired_keys` increments when keys expire by TTL; `evicted_keys` increments when Redis drops keys under its eviction policy to free memory. If `evicted_keys` rises in a session store, users may lose sessions before their idle timeout. That is a capacity/policy incident requiring investigation.

Dashboards should plot both counters separately. Do not merge them under "expired sessions," because eviction is a memory/policy incident whereas expiration is expected lifecycle behavior.

## 10. Observing JDBC without reading entire tables

Spring Session JDBC typically uses a session metadata table and an attributes table, such as `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES`. Exact schemas depend on database dialect and Spring Session version. The metadata table usually contains primary ID, session ID, creation/access timestamps, max inactive interval, expiry time, and optionally principal name. The attributes table holds serialized payloads.

To observe, start with database-native statistics rather than running `SELECT *`:

- Estimated row counts and table/index sizes.
- Sequential scan vs. index scan counts.
- Buffer/cache hits, physical reads, and I/O waits.
- Lock waits, deadlocks, and transaction durations.
- Slow query counts and latencies by statement fingerprint.
- Connection pool active/idle/pending counts and acquire times.

PostgreSQL exposes statistics views like `pg_stat_user_tables`, `pg_stat_user_indexes`, and `pg_statio_user_tables`. MySQL exposes `information_schema.tables` (InnoDB row estimates are approximate) and Performance Schema summaries. Other engines have equivalent catalogs. Use estimates for trend dashboards without claiming them as exact session counts.

### 10.1. Estimated table statistics

PostgreSQL example:

```sql
SELECT
    relname,
    n_live_tup,
    n_dead_tup,
    seq_scan,
    idx_scan
FROM pg_stat_user_tables
WHERE relname IN ('spring_session', 'spring_session_attributes');
```

`n_live_tup` and `n_dead_tup` are statistical estimates, not exact row-by-row counts. Table names may be stored in lowercase depending on how the schema was created. Statistics views update periodically and can be reset per database configuration/maintenance. This lets you observe trends without reading session payloads.

### 10.2. Avoid frequent `COUNT(*)` on large tables

`SELECT COUNT(*) FROM SPRING_SESSION` may scan many index entries or table rows depending on engine, isolation level, and query plan. If the table is large and monitoring runs continuously, the count query itself can generate substantial I/O.

If an exact figure is required for a periodic report:

- Run off-peak or at long intervals.
- Measure execution time and logical/physical reads.
- Use appropriate transaction isolation and execution timeouts.
- Never run concurrently from every application instance.
- Compare against catalog estimates to confirm whether an exact count is truly necessary.

Real-time dashboards usually only need trends; estimated row counts or application counters fit better than full counts every few seconds.

## 11. Bounded and indexed JDBC queries

When investigating expired sessions, you may need to inspect a small sample of overdue rows. If the schema indexes `EXPIRY_TIME`, a filtered query with a row limit minimizes work:

```sql
SELECT PRIMARY_ID, EXPIRY_TIME
FROM SPRING_SESSION
WHERE EXPIRY_TIME < :cutoff
ORDER BY EXPIRY_TIME
FETCH FIRST 100 ROWS ONLY;
```

Row-limiting syntax varies across PostgreSQL, MySQL, Oracle, and other databases (`LIMIT`, `FETCH FIRST`, `TOP`). The example assumes the corresponding columns and index exist in your schema. Select only essential metadata; never join to the attributes table unnecessarily.

To paginate an inventory, use keyset pagination on the primary key rather than large `OFFSET` clauses:

```sql
SELECT PRIMARY_ID, EXPIRY_TIME
FROM SPRING_SESSION
WHERE PRIMARY_ID > :lastSeenId
ORDER BY PRIMARY_ID
FETCH FIRST 100 ROWS ONLY;
```

Keyset pagination avoids skipping thousands or millions of rows as large `OFFSET` does. Even so, a full table traversal still has O(N) total cost while data mutates underneath. Unless a full audit is required, sample or stop once a fixed budget is reached.

### 11.1. Check indexes before running queries

Standard Spring Session schemas normally include indexes for session ID lookup and expiration cleanup; a principal index may exist depending on schema/repository. Never assume indexes are identical across all databases/versions. Inspect deployed DDL and query plans before designing monitors.

Use `EXPLAIN`/plan viewers to confirm the database uses the intended index. Note that `EXPLAIN ANALYZE` actually executes the statement on many engines; do not run it carelessly on heavy scan queries in production. Before adding any new index, measure write amplification, storage, and lock/build costs because Spring Session writes sessions frequently.

### 11.2. Principal queries must be bounded

If the application uses an indexed repository to look up sessions by principal, principal queries help investigate a specific account or support admin workflows. However, never run one query per user to build an aggregate dashboard. Use the index for its intended purpose, cap results, paginate, and enforce admin authorization.

Never export principal names, emails, or session IDs into metric labels. In investigative logs, minimize and anonymize identifying data.

## 12. Observing slow queries and JDBC connection pools

Session save/find/delete operations form part of database load. Monitor:

- Query latency p50/p95/p99 by statement fingerprint.
- Execution and error counts per repository statement.
- Connection pool active, idle, pending, and acquire timeouts.
- Transaction durations, lock waits, and deadlocks.
- Database CPU, buffer reads, disk I/O, and replication lag if applicable.
- Sizes of `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES` over time.

With HikariCP, pool metrics show connections in use and waiting threads. Do not immediately raise pool size upon seeing pending connections; first inspect query latency, database capacity, and long-held transactions. A larger pool can overload the database faster.

Slow query logs or Performance Schema should be configured with sensible thresholds and retention. Never log all statements with bind parameters when parameters contain session IDs or payloads. Use statement fingerprints and bind-value redaction.

## 13. Never read the attributes table for dashboards

`SPRING_SESSION_ATTRIBUTES` can contain serialized objects. Running `SELECT * FROM SPRING_SESSION_ATTRIBUTES` wastes resources and risks exposing data. Dashboards typically need only metadata:

- Estimated row count.
- Table/index size.
- Insert/update/delete rates.
- Query latency and I/O.
- Application serialization/deserialization errors.

If investigating a specific session, first verify authorization and session ID via secure channels; read only minimal metadata. Never deserialize payloads inside a periodic monitoring job.

## 14. Metrics from the Spring application

Datastore metrics tell you what Redis/the database is doing, but not always which Spring Session request path failed. The application should track aggregate metrics for:

- Requests restoring sessions vs. requests not using sessions.
- New session creations, saves, invalidations, and session-not-found outcomes.
- Latency of session lookup/save/delete if instrumented at the repository boundary.
- Connection, timeout, serialization, and repository operation errors.
- Expired/deleted events received if the application handles lifecycle events.
- TTL/last-access refresh counts and estimated payload sizes if safely measurable.

Do not assume every Spring Session version exposes all of these metrics out of the box. You can use Micrometer/Observation at the application boundary, datasource/Redis client instrumentation, or a controlled wrapper. When instrumenting the repository yourself, avoid altering semantics, avoid double-counting on retries, and never record session contents.

### 14.1. Naming metrics and safe tags

Conceptual metric examples:

```text
spring_session_operation_total{operation="find",outcome="success"}
spring_session_operation_total{operation="save",outcome="error"}
spring_session_operation_duration_seconds{operation="save"}
spring_session_lifecycle_total{event="created"}
```

These are illustrative names for custom instrumentation, not a claim that they are built-in metric names across all Spring Session versions. Restrict tags to application, environment, repository type, operation, and outcome. Never add high-cardinality or sensitive tags like `sessionId`, `principal`, `username`, `cookie`, or `attributeName`.

## 15. Using events to track lifecycle while understanding limits

Spring Session can emit application events such as session created, expired, or deleted depending on repository and event listener configuration. Events help:

- Count application-layer session creation/deletion trends.
- Update secondary indexes or caches.
- Record logout/expiration activity per policy.
- Detect divergence between event rates and traffic.

However, event delivery is not automatically a durable audit log. Redis keyspace notifications over Pub/Sub can be missed if subscribers disconnect; JDBC cleanup jobs can delete rows in batches; listeners can fail or lag. Never rely on event counters for exact session counts without a reconciliation mechanism.

If event listeners perform side effects, make them idempotent because events may be redelivered or processed more than once depending on the mechanism. Never trigger a full scan from an event. Listeners should do minimal work or push a message onto a bounded pipeline.

## 16. Designing collection cadences and query budgets

Partition observability work by frequency and cost:

| Observation type | Example | Suggested starting cadence | Notes |
|---|---|---|---|
| Native metrics | Redis INFO, DB pool, CPU, memory | 15–60 seconds | Tune to cost and SLA; use exporters where available |
| Application metrics | Session save latency/error rate | 10–60 seconds | Collected in-process, without scanning the store |
| Slow query/slowlog | Top slow commands/queries | 1–5 minutes or on-demand | Cap entry count and retention |
| Indexed metadata queries | Sample overdue row counts | 5–15 minutes or as needed | Bound rows and execution time |
| SCAN inventory | Check sample key prefixes | On-demand or infrequent schedule | Enforce timeout, max batches, and rate limit |
| Full audit/reconciliation | Count reconciliation or data cleanup | Maintenance windows | Run a single worker with rollback/stop plan |

These cadences are only starting points. Measure against real data sizes and load. Define an explicit budget for monitoring: maximum commands/queries per minute, bytes read, max execution time, connections, and CPU allowed. Halt monitoring tasks when budgets are exceeded or primary system latency climbs.

Never run scheduled scans from every application instance. If a periodic diagnostic job exists, elect a single leader worker or run a dedicated monitoring service; use distributed scheduling/leases when single-runner execution must be guaranteed.

## 17. Avoiding load spikes when monitoring recovers

If a monitoring service loses connectivity and restarts, multiple jobs may catch up simultaneously, causing a thundering herd. Mitigations:

- Add jitter to collection schedules.
- Cap concurrency and queue lengths.
- Do not backfill every missed interval when stale points are no longer useful.
- Use timeouts, cancellation, and backoff.
- Separate monitoring credentials from application credentials; grant read-only least privilege.
- Use a circuit breaker or pause scans when Redis/the database is overloaded.

Monitoring must fail open with respect to business requests: if a dashboard cannot read metrics, session requests must never block waiting for monitoring. Never make a health endpoint run a full-table session count before reporting application health.

## 18. Dashboards and alerts should focus on trends

An operational session dashboard can be organized into groups:

**Application**
- Session find/save/delete p95/p99 latency.
- Repository error and timeout rates.
- Session create/invalidate/expired events per minute.
- Anonymous vs. authenticated requests by endpoint group.

**Redis**
- Used memory and memory headroom.
- Evicted keys and expired keys rates.
- Connected/blocked clients.
- Command latency, slowlog count, and commandstats.
- Replication health/lag and failover events.
- Keyspace size/expiration counts per database or shard.

**JDBC**
- Session table/index sizes and row estimates.
- Query latency and slow statement counts.
- Connection pool active/idle/pending.
- Lock waits/deadlocks and database I/O.
- Insert/update/delete rates on session tables.

Alerts should rely on baselines and SLOs: sustained latency rises, error rates breaching thresholds, shrinking memory headroom, evictions appearing, persistent connection pool pending queues, or growing expiry cleanup lag. Never apply a single universal session-count threshold to all applications; payloads, TTLs, and traffic patterns vary.

## 19. Common pitfalls and fixes

| Symptom | Possible cause | Fix |
|---|---|---|
| Redis latency spikes on every dashboard refresh | Dashboard executes `KEYS` or full `SCAN` | Remove full scans from short intervals; use INFO metrics and bounded sampling |
| Displayed session count exceeds reality | Counting all Redis keys, including indexes/caches or replicas | Separate keyspace from session records; filter namespace and topology |
| Scan returns duplicates or fluctuating counts | Keyspace mutates during `SCAN` | Deduplicate for samples; never treat scans as exact snapshots |
| `SCAN MATCH` still consumes high CPU | `MATCH` is not an index; full iteration still walks the keyspace | Lower cadence, stop early, or use other metrics |
| `expired_keys` does not equal expired sessions | One session has multiple keys; DB holds other keys | Label metric accurately as key expiration count; pair with app events/metrics |
| JDBC dashboard drives high I/O | `COUNT(*)`/`SELECT *` scanning large tables | Use catalog statistics, indexed queries, and row limits |
| Overdue queries remain slow | Missing proper index or plan ignores index | Check DDL/EXPLAIN; weigh write overhead before adding indexes |
| Session attributes leak into logs | Slow query/command logs include payloads or parameters | Redact, logging only statement fingerprints and minimal metadata |
| JDBC pool pending count climbs | Slow queries, long transactions, or undersized pool | Inspect DB latency/locks before enlarging the pool |
| Metrics suffer cardinality explosion | Session ID/user ID used as labels | Remove identifying labels; aggregate by operation/outcome |
| Event counts fall below actual expirations | Disconnected listeners or non-durable notifications | Treat events as signals; add reconciliation and TTL metrics |
| Monitor overloads datastore after restart | Multiple catch-up jobs fire simultaneously | Add jitter, single-worker coordination, concurrency caps, and backoff |

## 20. Safe investigation workflow

When alerted that the session store is growing or slowing down:

1. Check application metrics: session find/save latency, error rate, request rate, and instance count.
2. Check Redis/database CPU, memory, connection counts, I/O, and network latency.
3. For Redis, read relevant `INFO` sections, compare counter deltas, and check replication/evictions.
4. For JDBC, inspect table/index statistics, query latency, pool metrics, and slow statements.
5. Verify Spring Session's namespace/schema; never infer session counts from total keys/rows if other data shares the store.
6. If an inventory is needed, run `SCAN` or indexed queries with small batches, timeouts, and an overall time budget.
7. Fetch only metadata for the specific keys/rows under investigation; never dump attributes or security contexts.
8. Reconcile application events against datastore statistics, keeping in mind event delivery may be incomplete.
9. Track the monitoring task's own cost: duration, bytes, command/query counts, and latency impact.
10. Stop or throttle observation if it adds load to the primary system.

## 21. Monitoring design checklist for Spring Session

- [ ] Use native Redis/database metrics before considering any full scan.
- [ ] Distinguish Redis key counts, session record counts, and active user counts.
- [ ] Never use `KEYS` in production monitoring.
- [ ] When using `SCAN`, enforce appropriate COUNT hints, timeouts, batch limits, pauses, and deduplication.
- [ ] For Redis Cluster, scan per primary according to topology; never add replicas.
- [ ] For JDBC, prefer catalog statistics, indexed queries, and bounded results.
- [ ] Avoid running frequent `COUNT(*)` on large tables.
- [ ] Never read full session attributes to power dashboards.
- [ ] Collect session operation latency/errors at the application boundary.
- [ ] Never use session IDs, user IDs, cookies, or principals as metric labels.
- [ ] Separate expiration from eviction, and event delivery from exact session counts.
- [ ] Restrict monitoring privileges and protect slowlog/query logs.
- [ ] Run scan jobs from a single worker with clear schedule, concurrency, and budget limits.
- [ ] Alert when monitoring itself consumes excessive CPU, I/O, network, or connections.

Observing Spring Session safely does not require reading every session. Redis `INFO`, command statistics, database catalog views, query metrics, connection pool metrics, and application instrumentation supply most signals needed for dashboards. `SCAN` and indexed JDBC queries should only run in bounded batches when investigating. Avoid `KEYS`, `SELECT *`, or full-table counts on short cadences, and never dump session attributes or user identifiers into logs or metrics. By separating aggregated metrics, diagnostic queries, and full audits, operations teams can spot trends, abnormal TTLs, and datastore bottlenecks without adding load to the session store serving the application.
