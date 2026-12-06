# Measuring Database, Cache, and External Service Load

Backstage is an application combining many backend plugins and integrated systems. A seemingly simple action on the portal—such as searching for a service in the Software Catalog, opening TechDocs, or running a Software Template—can trigger database queries, cache reads, Git provider calls, repository fetches, and interactions with multiple external services. When the portal slows down, Backstage CPU is not always the culprit; the bottleneck may sit in the connection pool, database queries, cache misses, DNS/TLS, API quotas, or downstream dependencies.

This lesson belongs to the **Observability and Performance** chapter of the DEVOPS_BACKSTAGE module. The module teaches building a developer portal with Backstage, combining Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience, alongside plugin development, DevOps tool integration, identity management, and secure portal deployment. Learners will measure database, cache, and external service load in a Backstage architecture; build baselines, read metrics/logs/traces, pinpoint bottlenecks, estimate capacity, and validate with controlled load tests.

## 1. Practical Objectives

After this lesson, learners will be able to:

1. Break a Backstage operation down into frontend, backend plugin, and dependency steps.
2. Measure database connection pools, query latency, active sessions, lock waits, and transactions.
3. Evaluate cache hit/miss ratios, latency, evictions, memory, and invalidation correctness.
4. Measure outbound connections to Git providers, Kubernetes APIs, object storage, identity providers, and other services.
5. Separate application latency from dependency latency.
6. Use metrics, structured logs, and distributed traces to pinpoint bottlenecks.
7. Estimate connection budgets, concurrency, and headroom.
8. Design load tests reflecting realistic developer portal behavior.
9. Propose safe tuning for pools, caches, timeouts, retries, and concurrency.
10. Verify improvements after changes using matching workloads and measurement windows.

## 2. Why Measure All Three Dependency Groups?

The Backstage backend typically relies on a database to store Catalog state, Scaffolder state, and plugin data; a cache to avoid repeated computation or queries; and outbound connections to fetch data from external systems.

~~~mermaid
flowchart TD
    U["Developer / Browser"] --> F["Backstage Frontend"]
    F --> B["Backstage Backend"]
    B --> P["Core and Plugin Services"]
    P --> DB[("Database")]
    P --> C[("Cache")]
    P --> G["Git Provider API"]
    P --> K["Kubernetes API"]
    P --> T["TechDocs Storage"]
    P --> I["Identity Provider"]
    P --> O["Other External Services"]
~~~

Symptoms can look identical while root causes differ:

- Exhausted database pool: requests wait for a connection even though actual queries are fast.
- Slow queries: connections are granted, but the database takes a long time to execute.
- Rising cache misses: requests fall back to hitting the database or calling external services more often.
- Stale cache: the portal responds quickly, but shows outdated metadata.
- Slow external APIs: the backend holds connections and workers longer, eventually draining the pool.
- Rate limits: Git providers return 429, and retries amplify load.
- DNS/TLS errors: connections fail before reaching the target application.

Looking solely at CPU or total request latency makes it hard to tell these cases apart. Measure each hop individually and link them via trace/correlation IDs.

## 3. Developer Portal Workload Model

Not every Backstage action generates the same load.

| Action | Potential backend work | Commonly involved dependencies |
| --- | --- | --- |
| Open Catalog entity | Read entity, relations, and metadata | Database, cache |
| Search Catalog | Query/filter/pagination | Database, search backend if configured |
| Refresh entity | Read repository, parse descriptor, process relations | Git provider, database |
| Open TechDocs | Look up metadata and fetch built docs | Database, object storage |
| Run Software Template | Create task, fetch skeleton, publish repository, register entity | Database, Git provider, Scaffolder actions |
| View Kubernetes plugin | Read cluster/resource state | Kubernetes API, cache |
| Sign in | Authenticate and sync profile/groups | Identity provider, database/cache |
| Open DevOps plugin | Fetch build/deploy/quality data | External tool APIs |

A portal can serve multiple user groups and workload patterns:

- Interactive load: opening pages, searching, navigating.
- Background load: Catalog refresh, provider sync, scheduled tasks.
- Burst load: onboarding campaigns or many templates running concurrently.
- Integration load: plugins calling Git, CI, Kubernetes, or cloud APIs.
- Administrative load: bulk entity imports, migrations, or reindexing.

Load measurement must cover both interactive requests and background workloads. A dashboard tracking only browser HTTP requests can miss provider syncs or background jobs pressuring the database.

## 4. Establishing SLIs and Baselines Before Tuning

A baseline is a set of measurements representing normal operating behavior prior to making changes. Do not pick an anomalous period or measure only when portal usage is minimal.

### SLIs to Monitor

| Group | Suggested SLIs |
| --- | --- |
| User experience | HTTP latency p50/p95/p99, error rate, page/API success |
| Database | Pool acquire wait, query latency, active connections, lock wait |
| Cache | Hit ratio, miss rate, operation latency, evictions |
| External calls | Connect time, request latency, timeouts, 429/5xx |
| Background work | Task duration, queue age, provider refresh duration |
| Capacity | CPU, memory, file descriptors, sockets, DB connection budget |
| Correctness | Catalog freshness, entity processing errors, task completion |

### Recording Measurement Conditions

Every baseline should record:

- Start/end times and timezone.
- Backstage version and plugin versions.
- Number of backend replicas/processes.
- Database engine, size, and pool configuration.
- Cache implementation/topology.
- External provider quotas/regions.
- Active user count and request mix.
- Background refresh/task schedules.
- Any deployments or ongoing incidents.

Do not compare two runs where one used 1 backend replica and the other used 5 replicas without normalizing request volume and concurrency.

### Reading Percentiles Instead of Only the Mean

Mean latency can hide a slow subset of requests. Track p50, p95, and p99 alongside request counts. For histograms distributed across multiple instances, aggregate buckets before computing percentiles; never average per-instance p95 values.

## 5. Measuring the Database Connection Pool

The Backstage backend uses a database service so plugins can access the database. Many deployments use PostgreSQL with a connection pool managed by the database client. Pooling reuses connections and cuts connection setup cost, but setting the pool limit too low queues requests, while setting it too high can overload the database.

### Key Metrics

| Metric | Meaning | Signs to investigate |
| --- | --- | --- |
| Pool size / max | Maximum connections in the pool | Continuously hitting max |
| Active connections | Connections currently in use | Steadily rising or held long |
| Idle connections | Connections ready for reuse | Excessive compared to demand |
| Pending acquires | Requests waiting for a connection | Rising as traffic increases |
| Acquire wait p95/p99 | Time spent obtaining a connection | Rising even when query latency is flat |
| Connection create rate | Rate of opening new connections | Unusually high churn |
| Connection errors | Errors creating or using connections | Timeouts, refused, auth failures |
| Transaction duration | Time a transaction holds a connection | Long-running or hung transactions |

### Separating Pool Wait from Query Time

From the backend's perspective, database operation time can consist of:

\[
T_{db\_operation} = T_{pool\_wait} + T_{query} + T_{result\_handling}
\]

If pool wait rises while query time stays flat, increasing pool size is not necessarily the right fix; check for long-held connections, long-open transactions, or external calls placed inside transactions.

If query time rises while pool wait stays low, investigate query plans, indexes, locks, I/O, and database saturation.

### Estimating the Connection Budget

Approximate maximum total connections from the application:

\[
C_{app,max} = N_{replicas} \times P_{max}
\]

If Backstage runs 4 backend replicas and each has a pool max of 10, the application can open up to 40 connections for that pool. Add other pools, migration jobs, admin clients, monitoring, and shared applications using the same database.

Database budget:

\[
C_{db,total} = C_{backstage} + C_{plugins} + C_{jobs} + C_{other} + C_{admin}
\]

Never set pool max equal to PostgreSQL's total connection limit. The database needs connections for replication, maintenance, monitoring, and other workloads. Reserve headroom according to your capacity plan.

### Conceptual Configuration Example

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: postgres.internal
      port: 5432
      database: backstage
      user: backstage
      # Secret sourced from secret manager or env injection
    # Pool options depend on database client and Backstage version.
    # Set min/max only after verifying the active config schema.
~~~

This example illustrates database config structure, not a complete pool profile. Pool declarations and option names must be confirmed against your Backstage version, database client, and current config schema. Never put real passwords in committed configuration files.

## 6. Measuring PostgreSQL Load

With PostgreSQL, combine database statistics, query telemetry, and managed database dashboards.

### Connection States

~~~sql
SELECT
    state,
    COUNT(*) AS connections
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state
ORDER BY connections DESC;
~~~

This query shows session counts by state in the current database. You can also inspect `application_name`, `wait_event_type`, `wait_event`, and transaction duration to spot long-waiting sessions.

~~~sql
SELECT
    pid,
    application_name,
    usename,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS query_age,
    left(query, 160) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
  AND state <> 'idle'
ORDER BY query_start NULLS LAST;
~~~

Do not expose query text if it may contain sensitive data. Restrict access to these views and display only necessary fields.

### Transactions and Locks

~~~sql
SELECT
    pid,
    application_name,
    state,
    now() - xact_start AS transaction_age,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
~~~

Long-held transactions can exhaust the connection pool. In particular, inspect code that holds a transaction open while calling a Git provider, object storage, or an external API. Keep database transactions short and avoid wrapping slow network calls inside them without clear justification.

### Database-Level Counters

~~~sql
SELECT
    datname,
    numbackends,
    xact_commit,
    xact_rollback,
    blks_read,
    blks_hit,
    tup_returned,
    tup_fetched
FROM pg_stat_database
WHERE datname = current_database();
~~~

These are cumulative counters since statistics were reset or the database started. To compute rates, take deltas over time and handle resets/restarts. Database-level `blks_hit` and `blks_read` do not fully replace OS or storage cache metrics.

### Query Performance

If `pg_stat_statements` is enabled and authorized for use, rank queries by total time or mean execution time:

~~~sql
SELECT
    calls,
    total_exec_time,
    mean_exec_time,
    rows,
    left(query, 160) AS query_sample
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
~~~

The `pg_stat_statements` extension must be installed/configured by a database administrator. Query text may contain sensitive details depending on how queries are constructed; enforce appropriate permissions and redaction.

### Bottleneck Indicators

- Active connections near the limit with rising pending acquires.
- Query p95 increasing alongside lock waits.
- Long-lived `idle-in-transaction` sessions.
- Rising rollbacks or deadlocks.
- Falling buffer/cache hits alongside rising I/O.
- One query dominating total execution time.
- High connection churn from pools constantly creating/tearing down connections.

Never raise connection limits or pool sizes before understanding the cause. More concurrent connections can increase context switching, memory usage, and lock contention.

## 7. Measuring Cache Hits, Misses, and Evictions

Backstage provides a cache service abstraction so plugins can store temporary data or computed results. Depending on configuration and plugins, the backend may use an in-memory implementation or a distributed cache service. Do not assume every Backstage instance uses Redis.

### Essential Cache Metrics

| Metric | Meaning | How to interpret |
| --- | --- | --- |
| Hits | Cache served the data | Rises for repetitive workloads |
| Misses | No matching entry found | Rises can increase DB/external load |
| Hit ratio | Hits divided by total lookups | Evaluate per cache scope and workload |
| Get/set latency | Time to read/write cache | Separate client vs. server latency if available |
| Evictions | Entries removed due to memory/policy | Spikes can cause miss storms |
| Expirations | Entries reaching TTL | Simultaneous expirations can cause thundering herds |
| Memory usage | Memory consumed by cache | Needs headroom for peaks |
| Connection count | Client connections to cache | Compare against cache server pool/limits |
| Errors/timeouts | Cache unreachable | Review fallbacks and dependency impact |

Hit ratio is commonly computed as:

\[
HitRatio = \frac{Hits}{Hits + Misses}
\]

This metric is meaningful only when hits and misses share the same cache scope, time window, and semantics. A high hit ratio does not guarantee correctness or freshness; check freshness and invalidation.

### Cache Key Design

Cache keys should:

- Include a namespace to prevent collisions between plugins.
- Include dimensions that affect the result.
- Contain no secrets or raw PII.
- Include a version when the schema/cached value changes.
- Have an appropriate TTL.
- Avoid unbounded key cardinality.

For example, keys can include plugin, entity reference, and version. Never cache data under a shared key if the output depends on user permissions or tenant scope; doing so can leak data between users.

### TTL and Invalidation

Long TTLs cut external calls at the cost of higher staleness risk. Short TTLs improve freshness but can create heavy load when many keys expire together. Combine TTL jitter, explicit invalidation on metadata changes, and cache stampede protection.

Caches should not be the system of record for Catalog ownership, identity, or authorization. When the cache is unavailable, fallbacks must preserve proper security semantics.

## 8. Measuring Redis When Redis Backs the Cache

If your cache backend uses Redis or a compatible service, monitor:

- `used_memory` and memory fragmentation.
- `connected_clients`.
- `blocked_clients`.
- `keyspace_hits` and `keyspace_misses`.
- Evicted keys and expired keys.
- Command latency and slow logs.
- Network throughput.
- CPU and persistence activity if enabled.

Some metrics can be retrieved via `INFO` in permitted environments:

~~~bash
redis-cli INFO stats
redis-cli INFO memory
redis-cli INFO clients
~~~

These commands illustrate Redis CLI usage. Managed services may restrict commands or expose metrics via cloud monitoring. Never run administrative commands in production without authorization and a runbook.

### Computing Hit Ratio from Counters

If the cache server exposes keyspace hits and misses:

\[
HitRatio = \frac{keyspace\_hits}{keyspace\_hits + keyspace\_misses}
\]

Compute deltas between scrapes to avoid misinterpreting cumulative counters after resets/restarts. Do not mix counters from separate clusters unless aggregated properly.

### Analyzing Evictions

Rising evictions can result from:

- Memory limits set too low.
- Growing cache key cardinality.
- Improper TTLs.
- Oversized cache values.
- A plugin writing unbounded cache entries.
- A workload burst filling the cache.

Before increasing memory, inspect the keyspace, TTLs, value sizes, and eviction policy. Adding memory costs money and will not fix a cache key leak.

## 9. Measuring External Service Connections

Backstage plugins frequently call external services over HTTP/gRPC or SDKs:

- GitHub/GitLab/Bitbucket to read repositories, pull requests, and metadata.
- Kubernetes API to display clusters and resources.
- Object storage to fetch TechDocs or artifacts.
- Identity providers to authenticate and sync groups.
- CI/CD and quality tools for build/deployment status.
- Container registries and cloud APIs.
- SMTP or notification services.

### Outbound Time Breakdown

An outbound request can consist of:

\[
T_{outbound} =
T_{pool\_wait} + T_{dns} + T_{connect} + T_{tls} +
T_{server} + T_{transfer}
\]

Libraries do not always expose every component. When only total duration is available, use trace spans or client instrumentation to separate connect, TLS, server wait, and transfer.

### Metrics to Collect

| Metric | Meaning |
| --- | --- |
| Request count | Calls by dependency/operation |
| Request latency p50/p95/p99 | Client-side latency |
| Connect latency | TCP/TLS setup time |
| Connection pool wait | Time spent waiting for a connection |
| Active/idle connections | In-use and idle connections |
| Timeout count | Requests hitting deadline |
| Error rate | Network, protocol, or HTTP errors |
| 429/rate limits | Provider throttling |
| Retry count | Number of retry attempts |
| Circuit breaker state | Whether dependency circuit is open |
| Response bytes | Payload size and bandwidth |

Group metrics by dependency host/service and operation. Never put access tokens, URLs containing secrets, raw user IDs, or sensitive query strings into labels or logs.

## 10. Connection Pooling, Keep-Alive, and Socket Churn

Opening a new connection for every request increases DNS lookups, TCP handshakes, TLS handshakes, and file descriptor pressure. HTTP keep-alive or connection pooling reuses connections, though pools must still be bounded.

Monitor:

- Active/idle connection counts.
- Connection creation/close rates.
- Pool acquire wait.
- Connection lifetime.
- Stale connections/resets.
- Socket errors and file descriptor usage.
- DNS lookup latency/cache behavior.

### When the Pool Is Too Small

- Requests queue waiting for connections.
- Latency rises even though the dependency server is healthy.
- Throughput is throttled.

### When the Pool Is Too Large

- Dependencies face excessive concurrent requests.
- Idle connections consume resources.
- File descriptors and memory climb.
- Retries or bursts can amplify load.

Pool size must match concurrency, timeouts, and dependency quotas. Remember to sum per-replica pools across all backend replicas.

## 11. Timeouts, Retries, and Circuit Breakers

A slow external service can tie up workers and connections for extended periods. Set timeouts aligned with operation deadlines and end-to-end budgets.

### Timeout Layers

- Connection timeout: limits time to establish a connection.
- TLS handshake timeout: limits TLS negotiation if the client supports it separately.
- Request/read timeout: limits time waiting for a response.
- Overall deadline: limits total workflow duration.
- Pool acquire timeout: limits time waiting for a connection.

Never use infinite timeouts. Nor should timeouts be so tight that normal requests trigger unnecessary retries.

### Retry Policy

Retries apply only to transient errors and safely repeatable operations:

- Use exponential backoff and jitter.
- Cap retry counts and total deadline.
- Honor `Retry-After` when returned by the provider.
- Do not retry all 4xx errors.
- Do not retry non-idempotent writes without an idempotency key.
- Bound retry concurrency to avoid retry storms.

### Circuit Breakers

When a dependency fails continuously, a circuit breaker stops sending requests for a cooldown period before permitting probes. Expose circuit state and fallback behavior.

Fallbacks must never bypass authorization or serve stale data beyond policy. If no safe data exists to return, display a clear unavailable state.

## 12. Provider Rate Limits and Quotas

Git providers, cloud APIs, and Kubernetes APIs may throttle requests per token, user, organization, cluster, or time window.

Monitor:

- Remaining quota.
- Reset time.
- 429 response count.
- `Retry-After`.
- Request rate by plugin/operation.
- Number of repositories/clusters synced.
- Concurrency and batch size.

### Ways to Reduce Pressure

- Cache metadata appropriately.
- Use webhooks/events instead of tight polling where supported.
- Poll on schedules staggered across repositories/organizations.
- Use pagination and conditional requests/ETags.
- Limit concurrency.
- Refresh only necessary entities.
- Avoid synchronized retries right after an outage.

Avoid sharing one broad-scoped token across every plugin if identities/scopes can be separated. When provider quota is shared, allocate separate budgets between interactive requests and background syncs so a background job cannot starve developer-facing portal requests.

## 13. Correlating Database, Cache, and External Calls

Dependencies affect one another. A slow external API holds backend workers longer; rising cache misses increase database queries and outbound calls; a slow database slows cache refreshes.

Example:

~~~text
Cache misses increase
     |
     v
Database lookups increase
     |
     v
Pool acquire wait increases
     |
     v
Backend request latency increases
     |
     v
Client retries / user reloads
     |
     v
Load increases further
~~~

This is a load amplification loop. Simply enlarging pools or enabling retries can make the situation worse.

### Trace Analysis

Example trace:

~~~text
GET /api/catalog/entities
  backend request: 1,450 ms
    cache.get: 8 ms (miss)
    database.acquire: 520 ms
    database.query: 110 ms
    entity processing: 80 ms
    git provider call: 620 ms
    response serialize: 45 ms
~~~

In this example, database acquire wait and the Git provider call account for most of the duration. The 110 ms query time is not the primary bottleneck. Always check whether trace spans overlap before summing durations.

### Correlation Fields

Retain useful attributes:

- `trace_id`/`correlation_id`.
- plugin/service name.
- operation/route.
- dependency name.
- environment/region.
- result/status class.
- release/version.
- cache outcome.

Never put user IDs, full repository URLs with tokens, raw entity payloads, or sensitive query text into metric labels.

## 14. Metrics for the Backstage Backend and Plugins

Different Backstage versions, backend systems, and plugins expose different metrics. Do not assume a single standard metric name exists on every instance.

### Metric Groups to Instrument

**HTTP/backend**

- Request count by route/method/status class.
- Duration histogram.
- In-flight requests.
- Event loop/thread pool or worker utilization depending on runtime.
- Process CPU, memory, and event loop lag.

**Plugins**

- Catalog ingestion/refresh duration and processing errors.
- Scaffolder task count, duration, and step failures.
- TechDocs build/publish duration.
- Kubernetes/Git provider API call latency and errors.
- Background task queue age.

**Dependencies**

- Database pool wait/query duration.
- Cache hits/misses/latency.
- External request latency/errors/timeouts/rate limits.

### Instrumentation

Use built-in Backstage/plugin metrics instrumentation, Prometheus exporters, or OpenTelemetry instrumentation aligned with your organization's architecture. Before adding instrumentation, check which metrics/logs/traces plugins already emit to avoid duplicate collection or high cardinality.

### Recommended Dashboards

1. Portal overview: request latency/errors/throughput.
2. Database: pools, queries, locks, connections.
3. Cache: hit ratio, misses, latency, evictions, memory.
4. External dependencies: latency, errors, timeouts, quotas.
5. Background work: refresh, Scaffolder, TechDocs.
6. Runtime: CPU, memory, restarts, file descriptors.
7. User journeys: Catalog search, entity detail, template completion.

## 15. Secure Logging and Tracing

Metrics reveal trends; logs and traces isolate individual requests.

### Structured Logs

Include fields:

- `timestamp`.
- `severity`.
- `service`/`plugin`.
- `operation`.
- `trace_id`.
- `dependency`.
- `duration_ms`.
- `status`/`error_class`.
- `retry_attempt`.

Avoid logging:

- `Authorization` headers or access tokens.
- Passwords, private keys, cookies.
- Payloads containing PII or sensitive business data.
- URLs with signed query strings.
- Sensitive SQL bind values.

### Distributed Tracing

Traces should connect inbound requests through plugins and dependencies. Use bounded span attributes with consistent dependency and operation names. When calling external services, record status class and duration; never record secrets or full bodies.

### Sampling

Head-based sampling can miss failed requests when sampling rates are low. Tail-based sampling can retain slow/errored traces, but requires pipeline capacity. During incidents, raise sampling temporarily in a controlled manner for the affected route/dependency with an explicit end time.

## 16. Load Testing Backstage

Load tests must simulate user behavior and background workloads rather than hammering a single GET endpoint thousands of times.

### Workload Model

Example peak hour:

| Action | Request share | Characteristics |
| --- | ---: | --- |
| Catalog browse/search | 40% | Read-heavy, filters, and pagination |
| Entity detail | 25% | Entity, relations, and annotation reads |
| TechDocs | 15% | Metadata lookup and object storage |
| Plugin integrations | 10% | Outbound APIs |
| Scaffolder | 5% | Task creation and multi-step async work |
| Background refresh | 5% equivalent load | Polling/provider processing |

Percentages are illustrative. Collect actual traffic metrics or interview user teams to construct your workload mix. Never generate production load using real accounts or sensitive data.

### Scenarios

- Baseline: normal load over a sufficient duration.
- Peak: expected peak traffic.
- Burst: many developers opening the portal or running templates simultaneously.
- Soak: steady load over an extended duration to uncover leaks/churn.
- Dependency degradation: controlled slowdown of Git provider or database.
- Cold cache: empty cache or expired keys.
- Recovery: provider recovers and backlog drains.

### Output Metrics

- Throughput and concurrency.
- p50/p95/p99 latency.
- Error/timeout rates.
- Pool wait and active connections.
- Cache hits/misses/evictions.
- External call rates and quotas.
- CPU/memory/file descriptors.
- Background task duration/queue age.
- Catalog freshness and Scaffolder completion.

## 17. Using k6 for Controlled HTTP Load

Minimal script example for a test environment:

~~~javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '2m', target: 5 },
    { duration: '5m', target: 20 },
    { duration: '2m', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<800'],
  },
};

export default function () {
  const response = http.get(
    'https://backstage-test.example.internal/api/catalog/entities?filter=kind=component',
    {
      headers: {
        Accept: 'application/json',
        // Token pulled from the test runner's secret environment.
      },
    },
  );

  check(response, {
    'Catalog responds successfully': (r) => r.status === 200,
  });

  sleep(1);
}
~~~

Adapt this example to your API, authentication, and k6 version. Never commit tokens into scripts. Confirm endpoints/filters in the test environment; avoid accidentally triggering import, refresh, or mutation APIs during load tests.

### Why HTTP Load Testing Alone Is Not Enough

A single Catalog GET does not cover:

- Git provider discovery/refresh.
- Multi-step Scaffolder tasks.
- TechDocs builds.
- Cache cold starts.
- Database migrations.
- Kubernetes plugin multi-cluster calls.

Add separate background workloads or plugin-specific test harnesses. Never run bulk repository-creation jobs against real organizations without a sandbox and cleanup plan.

## 18. Measuring Scaffolder and TechDocs Load

Both workloads can create bursts and multi-step asynchronous execution.

### Scaffolder

Monitor:

- Task submissions/minute.
- Concurrent tasks.
- Queue/wait duration.
- Step duration by action.
- Repository publish latency.
- Catalog registration latency.
- Task failures/retries.
- Backend worker/connection utilization.

A single template can call the Git provider many times. If 20 developers create services concurrently, outbound API and database loads can spike sharply.

Cap concurrency, apply per-user/team quotas if needed, and ensure actions implement retries/idempotency. When repository publishing succeeds but Catalog registration fails, do not create a second repository simply because the user clicked retry.

### TechDocs

Separate:

- Build generation time.
- Storage upload/download time.
- Metadata lookup time.
- Browser asset load time.
- Cache/CDN hit ratio if used.

When built docs are stored in object storage, opening TechDocs should normally not trigger a fresh build every time. Verify the builder/publisher strategy and cache behavior of your deployment.

## 19. Symptom-Based Bottleneck Analysis

| Symptom | Supporting signs | Investigation path |
| --- | --- | --- |
| High backend latency, high DB pool wait | Active connections near max | Pool sizing, transaction duration, leaks |
| High backend latency, high query time | Rising DB locks/I/O/CPU | Query plans, indexes, locks, storage |
| Rising cache misses alongside DB load | Eviction/TTL spikes | Cache size, key churn, TTL jitter |
| Portal slow when calling Git provider | Rising outbound latency/429s | Quota, concurrency, caching, polling |
| Request timeouts despite low backend CPU | High pool wait or network wait | Database/external dependencies |
| Growing Scaffolder task queue | Concurrent tasks exceed capacity | Step latency, worker/action capacity |
| Slow TechDocs opening | Object storage latency/cache misses | Storage, CDN, asset sizes |
| High CPU after cache hits drop | Repeated parsing/transforms | Cache effectiveness, CPU profiling |
| Rising connection resets | Socket churn or idle timeout mismatch | Keep-alive, pool lifetime, proxies |
| Memory growing over time | Cache growth or retained objects | Heap profiles, key cardinality, leaks |

Never draw conclusions from a single metric. Look for correlated evidence matching the same timestamp and operation.

## 20. Safe Tuning Order

Once the bottleneck is confirmed, change one small group of settings at a time to observe its impact.

### Database

- Shorten transactions.
- Remove external calls from transactions.
- Optimize queries/indexes after inspecting execution plans.
- Bound pagination and query fan-out.
- Tune pools within total connection budgets.
- Use read replicas where workloads and consistency permit.
- Monitor locks and connection churn.

### Cache

- Cache frequently read data that is not overly freshness-sensitive.
- Design namespaced keys with bounded cardinality.
- Choose TTLs matching freshness requirements.
- Add jitter and stampede protection.
- Cap value sizes and memory.
- Invalidate when source data changes.
- Never cache authorization decisions under the wrong scope.

### External Calls

- Reuse connections and enable keep-alive per client.
- Set deadline-aligned timeouts.
- Retry with backoff/jitter and idempotency.
- Limit concurrency and respect quotas.
- Cache metadata appropriately.
- Prefer webhooks/events over polling where available.
- Separate interactive budgets from background syncs.

### Backend/Runtime

- Scale replicas when workloads scale horizontally.
- Bound task/background concurrency.
- Monitor CPU/memory and event loop/worker utilization.
- Never scale the app to mask database or provider bottlenecks.
- Keep dashboards and alerts per dependency.

## 21. Evaluating Cache Correctness and Consistency

Caching improves latency, yet causes bugs when keys or invalidations are wrong.

### Questions to Answer

- How stale can the data be?
- Does the cache key include tenant/permission scope?
- What invalidates the cache when a Catalog entity changes?
- Is the cache shared across multiple replicas?
- When the cache is unavailable, will fallbacks overload the DB?
- Is cache stampede protection in place?
- Can the cache be safely cleared on schema changes?

### Cache Stampedes

When multiple requests miss a key whose TTL just expired simultaneously, all of them may hit the database/external service. Mitigations:

- Single-flight/request coalescing.
- TTL jitter.
- Stale-while-revalidate when data and policy allow.
- Short locks with timeouts.
- Background refresh.
- Concurrency caps toward data sources.

Never return stale metadata if it could affect access permissions or security decisions.

## 22. Capacity Planning and Headroom

Capacity planning must account for total load from interactive requests, plugin calls, and background jobs.

### Database Connection Budget

Suppose:

- 3 backend replicas.
- Each replica has pool max 8.
- 2 background worker pools, each with 4 connections.
- 5 connections reserved for admin/monitoring/migrations.

Then:

\[
C_{expected,max} = 3 \times 8 + 2 \times 4 + 5 = 37
\]

The figure 37 excludes other applications sharing the database. Compare against the DBA-approved connection budget and keep headroom for bursts/recovery.

### Outbound Concurrency

If each backend replica can issue 20 concurrent outbound requests to a Git provider and 4 replicas run, peak concurrency can reach 80 requests. Check against provider quotas, connection pools, and requests spawned per user action.

### Headroom

Size headroom based on:

- Expected peak traffic.
- Background refresh schedules.
- Recovery/retry bursts.
- Rolling deployment surges.
- Loss of a replica or dependency.
- Managed service quotas and limits.

Do not apply a fixed headroom percentage to every system. Choose based on SLOs, load variance, and dependency scaling behavior.

## 23. Actionable Alerting

Alerts should indicate which dependency is impacting users and what to inspect first.

| Alert | Suggested condition | Action |
| --- | --- | --- |
| DB pool saturation | Sustained pending acquires, active near max | Inspect transactions, queries, and pool budget |
| DB query latency | p95/p99 above baseline | Check query stats, locks, and I/O |
| Cache miss spike | Miss rate rises alongside downstream load | Check TTLs/evictions/key churn |
| Cache unavailable | Rising errors/timeouts | Check cache service and fallback load |
| External API throttling | Rising 429s or depleted quota | Reduce concurrency, adjust backoff and polling |
| External timeouts | Timeouts/latency exceed budget | Check DNS/connect/server latency |
| Scaffolder queue delay | Rising task wait | Check worker/action capacity |
| Catalog refresh delay | Entity freshness exceeds target | Check providers/API quotas/database |
| Connection churn | Abnormal open/close rate | Check keep-alive and pool lifecycle |

Alert thresholds should derive from baselines and SLOs. Use duration windows and error budget/burn rates where suitable; avoid firing on brief non-impactful spikes.

## 24. Lab: Finding Bottlenecks When Catalog and Scaffolder Are Slow

**Scenario:** Developers report Backstage is slow at the start of the workday. Catalog search hits 2.5 seconds at p95, and repository-creating Scaffolder tasks often wait a long time. Backend CPU is below 50%, yet database connection counts and Git provider API latency show signs of climbing.

### Part A — Collect a Baseline

1. Record Backstage version, plugin versions, and backend replicas.
2. Record request rate, p50/p95/p99, and error rate.
3. Record database pool max, active, idle, and pending acquires.
4. Record query latency, lock waits, and transaction age.
5. Record cache hits/misses/evictions and operation latency.
6. Record Git provider request rate, p95, 429s, timeouts, and connection reuse.
7. Record Catalog refresh and Scaffolder task durations per step.

### Part B — Analyze the Database

1. Check whether pending acquires rise alongside request latency.
2. Compare pool wait against query duration.
3. Use `pg_stat_activity` to locate long transactions and wait events.
4. If `pg_stat_statements` is available, rank queries by total time/calls.
5. Identify queries or plugin operations causing fan-out.
6. Estimate the connection budget across multiple replicas.

**Question:** If pool wait accounts for 600 ms while queries take only 80 ms, what must you investigate before raising pool max?

### Part C — Analyze the Cache

1. Compare hit ratio before and during peak hours.
2. Check misses by plugin/cache namespace.
3. Check evictions, expirations, and memory.
4. Correlate cache misses with database query rate.
5. Identify keys with synchronized TTLs or rising cardinality.
6. Verify cache invalidation after Catalog refreshes.

**Question:** If hit ratio drops simultaneously with rising database load, what data distinguishes a cache cold start from key churn?

### Part D — Analyze Outbound Connections

1. Group requests by Git provider operation.
2. Measure connect time, request latency, 429s, and retries.
3. Inspect connection pooling/keep-alive.
4. Compare interactive calls against background refreshes.
5. Check whether many repositories refresh concurrently.
6. Propose staggered polling or concurrency caps.

**Question:** Why can increasing retries when the Git provider returns 429 make Scaffolder even slower?

### Part E — Test One Change

Pick one change backed by a clear hypothesis—such as lowering refresh concurrency or adding caching for repeatedly read metadata. Before changing:

- Record the baseline and measurement window.
- Define success metrics.
- Identify risks and rollback steps.
- Modify only one configuration group.

After changing:

1. Re-run an equivalent workload.
2. Compare p95/p99 and error rate.
3. Compare DB pool/query, cache, and outbound metrics.
4. Check Catalog freshness and Scaffolder success.
5. Verify no stale data or permission leakage occurs.
6. Keep the change only if results improve without violating SLOs.

### Part F — Write Conclusions

Document:

- Primary bottleneck and supporting evidence.
- Related dependencies.
- Impact on developer journeys.
- Change tested.
- Before/after results.
- Remaining risks.
- Owner and follow-up actions.

## 25. Daily Operations Checklist

- [ ] Backend request latency/error/throughput are normal.
- [ ] Database pool acquire wait is not climbing persistently.
- [ ] Active connections remain within budget.
- [ ] Query latency and lock waits are stable.
- [ ] Cache hits/misses/evictions match baseline.
- [ ] Cache memory and connections maintain headroom.
- [ ] External API latency/errors/429s stay within quota.
- [ ] DNS/TLS/connect errors are not increasing.
- [ ] Catalog refresh and entity freshness meet targets.
- [ ] Scaffolder task queue and step durations are normal.
- [ ] TechDocs build/publish and object storage are operational.
- [ ] Logs/traces contain no secrets or policy-violating PII.

## 26. Common Mistakes

| Mistake | Consequence | Better practice |
| --- | --- | --- |
| Looking only at backend CPU | Misses pool wait and network wait | Measure each dependency |
| Looking only at DB connection counts | Hides whether connections are active, idle, or waiting | Combine pool wait, queries, transactions, and locks |
| Raising pool max arbitrarily | Overloads database or exhausts connections | Calculate total budget across replicas |
| Using mean latency | Tail latency stays hidden | Track p95/p99 and sample counts |
| Aggregating all external APIs | Hides which provider is slow | Group by dependency/operation |
| Retrying all errors | Retry storms and quota exhaustion | Timeouts, backoff, jitter, idempotency |
| Caching everything | Stale data, permission leakage, memory growth | Cache per freshness/security semantics |
| Watching only hit ratio | Misses evictions, staleness, or key churn | Watch latency, evictions, freshness, and memory |
| Load-testing a single endpoint | Fails to reflect Catalog/Scaffolder/TechDocs | Model user journeys and background jobs |
| Running uncontrolled tests in production | Impacts users and provider quotas | Use test environments, rate caps, and cleanup |
| Logging full requests/responses | Leaks tokens or sensitive data | Use structured logs and redaction |
| Scaling backend to mask dependencies | Increases connections and outbound pressure | Fix the root bottleneck first |

## 27. Lab Completion Criteria

Learners complete the lesson when they can:

1. Draw a dependency map for a Backstage user journey.
2. Establish baselines and SLIs for database, cache, and external calls.
3. Read connection pool wait and distinguish it from query latency.
4. Use PostgreSQL statistics to inspect connections, transactions, locks, and queries.
5. Evaluate cache hits/misses, evictions, TTLs, and invalidation.
6. Measure outbound connections, DNS/TLS, timeouts, retries, and rate limits.
7. Correlate metrics/logs/traces by operation and dependency.
8. Calculate connection budgets and concurrency across backend replicas.
9. Design load tests for Catalog, Scaffolder, TechDocs, and background refreshes.
10. Diagnose bottlenecks with evidence prior to tuning.
11. Test one change and compare before/after results.
12. Protect secrets, PII, authorization, and cache correctness throughout observability.

Backstage performance depends on the entire path from developer action through backend plugins to databases, caches, and external services. Measuring pool wait, query time, cache behavior, and outbound latency separately reveals exactly where requests wait; combining them with realistic workloads, capacity budgets, and business outcomes lets teams optimize the true bottleneck without overloading dependencies or compromising portal correctness and security.
