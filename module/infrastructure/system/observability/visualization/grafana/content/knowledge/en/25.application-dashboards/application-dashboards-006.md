# Monitoring Databases, Connection Pools, and Dependent Services

> **Chapter:** Application Dashboards  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Designing Grafana dashboards to monitor databases, connection pools, and services that an application depends on. This lesson combines metrics from application and database exporters, Loki logs, Tempo traces, variables, panels, transformations, alerts, and incident drill-down workflows.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish **application connection pools** from **open connections on the database server**.
2. Explain active, idle, pending, max, timeouts, and connection acquisition latency.
3. Calculate connection budgets across multiple service replicas, multiple pools, background workers, and multiple applications sharing a database.
4. Recognize pool saturation, database connection exhaustion, and query latency as related yet distinct problems.
5. Select appropriate metrics for PostgreSQL, MySQL, or compatible databases without assuming every exporter uses identical metric names.
6. Design dashboards following the flow: application health → pool → database → dependency → logs/traces.
7. Use PromQL to aggregate correctly by service, pool, database, instance, and region; distinguish gauges from counters.
8. Monitor latency, errors, throughput, locks, deadlocks, replication lag, and data freshness.
9. Use Grafana variables, transformations, annotations, and data links to move from aggregated signals to investigative queries.
10. Set alerts based on saturation, waiting, timeouts, and SLOs, accounting for sustained duration and impact severity.
11. Distinguish errors in the application pool, network, database engine, downstream services, and telemetry pipeline.
12. Complete a lab building a checkout dashboard with PostgreSQL/MySQL, connection pools, and a dependency such as Redis or an HTTP service.

**Central question:** "Is the application waiting for a connection, is the database running out of serving capacity, or is a slow dependency/query causing connections to be held too long?"

## 2. Why monitor pools and dependencies together?

An application may use a database connection pool to reuse connections instead of opening/closing one per request. When requests increase, the pool can open more connections up to its limit. If all connections are busy, new requests must wait.

However, a full pool alone does not prove the database is out of connections. A connection may be held too long due to slow queries, long-running transactions, lock contention, network delay, or the application failing to return connections to the pool.

Conversely, a database can approach its connection limit because multiple services/workers open pools simultaneously, even when each individual pool has not yet reported saturation.

### 2.1. Three layers to observe

| Layer | Question | Example metrics |
|---|---|---|
| **Application connection pool** | How many connections is the app using/waiting for? | active, idle, pending, max, timeout, acquisition latency |
| **Database server** | How many sessions/connections remain and what is it doing? | current connections, max connections, active/idle sessions, locks, transactions |
| **Dependency/request path** | Why is a request or query holding connections long? | DB query duration, dependency latency, errors, retries, trace spans |

### 2.2. A typical scenario

Checkout has 12 application replicas. Each replica has a pool max of 20 connections. If all pools open completely, the application can demand up to 240 connections from checkout alone. If payment, workers, reporting, and ops tools also share the database, total demand can exceed the server limit.

A dashboard showing only "checkout active connections = 15" can miss that 12 replicas are holding 180 connections total. You need both per-instance views and service totals.

### 2.3. Observation flow

~~~mermaid
flowchart TD
    A["Request / user impact"] --> B["Application metrics"]
    B --> C["Connection pool: active / idle / pending / max"]
    C --> D["Database server: sessions / locks / query load"]
    D --> E["Dependency metrics: cache / queue / HTTP"]
    B --> F["Trace: request and DB spans"]
    D --> G["Database logs / slow query logs"]
    E --> F
    F --> H["Correlate by service, instance, time, and trace ID"]
    G --> H
    H --> I["Verify root cause and action"]
~~~

## 3. How does a connection pool work?

A pool manages a set of physical connections to the database. A request acquires a connection from the pool, performs its operations, and then releases the connection back to the pool.

~~~mermaid
sequenceDiagram
    participant Req as Application request
    participant Pool as Connection pool
    participant DB as Database
    Req->>Pool: Acquire connection
    alt Free connection available
        Pool-->>Req: Return connection
    else Pool has capacity
        Pool->>DB: Open new connection
        DB-->>Pool: Connection established
        Pool-->>Req: Return connection
    else Pool is full
        Pool-->>Req: Wait in queue
    end
    Req->>DB: Execute query / transaction
    DB-->>Req: Result
    Req->>Pool: Release connection
~~~

Pools differ in scaling policies, minimum idle, lifetime, validation, timeouts, and how metrics are recorded. A common example is HikariCP in Java, though similar patterns appear across many runtimes and drivers.

### 3.1. Active connections

The number of connections currently borrowed by the application from the pool. Active rises when concurrency grows or connections are held longer.

High active is not always bad. If pool max is 100 and active hovers around 70 during peak hours with zero waiting/timeouts, that may be normal operation.

### 3.2. Idle connections

Connections that are open but not currently used by a request. Idle connections help the pool serve subsequent requests faster.

Low idle is not automatically an incident. If active is low, pending is 0, and latency is normal, the pool does not need to keep many idle connections open.

### 3.3. Pending/waiting threads

The number of requests or threads waiting to acquire a connection. This is a more important saturation signal than active count alone.

Prolonged pending can increase request latency, queueing, and application-level timeouts.

### 3.4. Maximum and minimum

- **Max:** upper limit of connections the pool can open.
- **Min:** minimum idle connections or maintained level depending on pool implementation.

Not every pool exporter emits both metrics. Check library docs and actual metric labels.

### 3.5. Acquisition latency and timeout

- Acquisition latency measures time spent waiting for a connection.
- Timeout counter counts how often a connection could not be acquired within the configured deadline.
- Connection creation latency can reflect network/authentication/database handshake overhead.

Do not confuse acquisition latency with SQL execution latency. A request might wait 500 ms on the pool while the query itself runs in 20 ms.

## 4. Distinguishing application pool metrics from database server metrics

This is the most important design distinction.

| Situation | Application pool | Database server |
|---|---|---|
| Pool waiting due to slow queries | Pending rises, active high | Active sessions/query duration may rise |
| Pool max too low | Pending rises even though DB has capacity | Current connections may remain low |
| Too many replicas with large pools | App total connections grow | Server connections approach max |
| Connection leak | Active climbs and idle drops long-term | App sessions held long/idle in transaction |
| Database restart | Acquisition errors/timeouts spike | Server availability or restart metrics change |
| Network/auth issue | Connection creation failures | DB may see no new sessions |
| Lock contention | Active connections held long | Lock waits/blocked sessions rise |

A dashboard should contain panels from both layers to distinguish these cases.

### 4.1. One pool metric does not represent the whole database

If each pod has its own pool, the `active` metric typically carries an `instance`/`pod` label. Querying only one instance can miss other replicas.

Similarly, a database server may be shared by multiple services. Server metrics do not tell you which pool holds the connections unless the exporter provides corresponding client attribution/labels.

### 4.2. Distinguish active session from active connection

The word "active" can carry different meanings:

- Application pool active: connection currently borrowed by the app.
- Database session active: backend session currently executing or in active state per DB definition.
- TCP connection established: socket connected, not necessarily running a query.

Do not share a generic panel title "Active connections" without stating the source and definition.

## 5. Metrics to collect from the connection pool

Metric names depend on library, exporter, instrumentation, and version. The names below are common schema examples for recognition, not mandatory standards.

### 5.1. Basic pool metric set

| Logical metric | Example possible name | Type | Meaning |
|---|---|---|---|
| Active | `hikaricp_connections_active` | Gauge | Connections currently borrowed |
| Idle | `hikaricp_connections_idle` | Gauge | Idle connections |
| Pending | `hikaricp_connections_pending` | Gauge | Threads/requests waiting for a connection |
| Max | `hikaricp_connections_max` | Gauge | Pool capacity |
| Min | `hikaricp_connections_min` | Gauge | Pool minimum |
| Timeout total | `hikaricp_connections_timeout_total` | Counter | Cumulative timeouts |
| Acquire duration | Histogram metric from instrumentation | Histogram | Time to acquire connection |
| Creation duration | Metric from pool/driver | Histogram/Gauge | Time to create connection |
| Usage duration | Metric from instrumentation | Histogram | Time connection is held |

In Micrometer or other exporters, names may carry different prefixes such as `jdbc_connections_*`, and tags may also differ. Always inspect actual metrics in Prometheus before writing the dashboard.

### 5.2. Labels to preserve

Usually you need to distinguish:

- `service`: logical service;
- `pool`: pool/datasource name;
- `instance` or `pod`: application replica;
- `environment`: prod/staging/lab;
- `region` or `cluster`: deployment zone;
- `database`: logical database or endpoint if available.

Do not combine distinct pools into a single line if their capacities or workloads differ.

### 5.3. Counters and gauges

- Active, idle, pending, max, min are gauges.
- Timeout total is a counter; use `rate()` or `increase()` to inspect newly occurring timeouts.
- Acquire duration is typically a histogram; use `histogram_quantile()` after properly aggregating buckets.
- Do not apply `rate()` to active/idle gauges.
- Do not sum raw counters before handling resets; compute `rate` per series first, then sum.

## 6. Calculating pool utilization and connection budgets

### 6.1. Pool utilization

A simple ratio:

\[
\text{Pool utilization} =
\frac{\text{Active connections}}{\text{Max connections}}
\times 100\%
\]

This ratio is only meaningful when numerator and denominator share the same pool, same instance, or are aggregated over the same scope.

Example: active 18, max 20 → 90% utilization.

However, 90% utilization for a few seconds is not necessarily an incident. Check pending, acquisition latency, timeouts, and request latency.

### 6.2. Total pool capacity by service

If every instance emits `active` and `max` with identical labels, you can calculate the service-wide ratio by summing active and max by service before dividing:

~~~promql
sum by (service, pool) (hikaricp_connections_active)
/
sum by (service, pool) (hikaricp_connections_max)
~~~

This is total utilization over capacity. It can mask a single saturated pod if other pods remain idle.

### 6.3. Finding the hottest instance

To find the pool instance with highest utilization:

~~~promql
max by (service, pool) (
  hikaricp_connections_active
  /
  hikaricp_connections_max
)
~~~

Verify input labels match cleanly across `pool` and `instance`. If the `max` metric lacks matching labels, normalize before dividing.

### 6.4. Database connection budget

Total theoretical capacity can be computed as:

\[
C_{\text{app}} =
\sum_{\text{service}}
(\text{replicas} \times \text{pool max per replica})
\]

Then add workers, migration jobs, reporting, admin tools, and other applications:

\[
C_{\text{total}} =
C_{\text{app}} + C_{\text{workers}} + C_{\text{other clients}}
\]

Constraint to satisfy:

\[
C_{\text{total}} <
C_{\text{database max}} - C_{\text{reserved}}
\]

In practice, account for autoscaling maximums, rolling deployments where old and new pods run concurrently, failovers, and administrative connections. Never configure total pool max equal to the database's exact `max_connections`.

### 6.5. Budget example

| Component | Max replicas | Pool max per replica | Capacity |
|---|---:|---:|---:|
| checkout | 12 | 20 | 240 |
| payment | 6 | 15 | 90 |
| worker | 4 | 10 | 40 |
| reporting | 2 | 8 | 16 |
| **Total app pools** | | | **386** |

If the database allows 400 connections and requires reserving 30 for admin/replication/maintenance, a 386 budget far exceeds usable application capacity. You must lower pool max, cap replicas, isolate workloads, or introduce an appropriate pooler/proxy.

This is an arithmetic example. Actual thresholds must follow DB configuration, reserved slots, workload, and architecture.

## 7. PromQL for connection pools

Examples below assume metric names and labels like HikariCP. If your environment uses different metric names, substitute verified names.

### 7.1. Active connections by service and pool

~~~promql
sum by (service, pool) (
  hikaricp_connections_active
)
~~~

Used to view total borrowed connections across replicas.

### 7.2. Idle connections

~~~promql
sum by (service, pool) (
  hikaricp_connections_idle
)
~~~

Low idle is only a supporting signal; read alongside active, pending, and max.

### 7.3. Pending connections

~~~promql
sum by (service, pool) (
  hikaricp_connections_pending
)
~~~

Sustained non-zero pending indicates the pool is queueing requests. Inspect max per instance to spot a single hot replica:

~~~promql
max by (service, pool) (
  hikaricp_connections_pending
)
~~~

### 7.4. Timeout rate

~~~promql
sum by (service, pool) (
  rate(hikaricp_connections_timeout_total[5m])
)
~~~

Unit is timeouts/second. Use `increase()` over a suitable window to count newly occurring timeouts.

### 7.5. Acquisition latency p95

If instrumentation emits histogram buckets for connection acquisition time:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, pool) (
    rate(db_client_connections_acquire_seconds_bucket[5m])
  )
)
~~~

The metric name in the example is a logical placeholder; replace with the real histogram. Keep the `le` label for classic histograms and aggregate by matching `service`/`pool` before computing the quantile.

### 7.6. Per-instance utilization

~~~promql
hikaricp_connections_active
/
hikaricp_connections_max
~~~

Legends should show service, pool, and instance/pod. With multi-pool setups or mismatched labels, verify vector matching before publishing.

## 8. Database server health

Pool metrics reveal application-side behavior. Add database exporter/telemetry to understand the server.

### 8.1. Connection/session counts

Monitor:

- current connections;
- max connections;
- sessions by state;
- connection attempts/failed connections;
- connection churn;
- number of `idle in transaction` sessions if provided by the database.

Do not assume every database defines active/idle identically or uses identical metric names.

### 8.2. Query throughput and transactions

Useful signals:

- transactions committed/rolled back;
- queries/operations per second;
- rows read/written;
- slow query count;
- query duration or statement statistics;
- deadlocks;
- lock waits;
- long-running transactions.

Counters need `rate`/`increase`. Gauges need current values and trends.

### 8.3. Locks and deadlocks

Lock contention can hold connections long even when database CPU is low. Monitor:

- blocked sessions;
- lock wait duration;
- deadlock counter/rate;
- long transactions;
- oldest transaction age if available.

When lock panels spike, drill down to queries/transactions via authorized database tools and trace/log context. Never expose SQL literals containing secrets or personal data on shared dashboards.

### 8.4. Cache/buffer efficiency

Cache hit ratio can be informative, provided you understand the database engine's formula and workload. A high ratio does not guarantee fast queries; queries can still be slow due to locks, I/O, CPU, or poor plans.

Do not directly compare cache hit ratios across different database engines or exporters with different semantics.

### 8.5. Replication and storage

For replicated databases, monitor:

- replication lag;
- replica health;
- replication slot/backlog if applicable;
- disk usage/free space;
- I/O latency;
- checkpoint/flush pressure.

Replica lag can affect read-after-write or read traffic even while the primary remains healthy.

## 9. PostgreSQL and MySQL: mapping exporters

Metric names depend on exporter, custom queries, version, and configuration. This table only suggests data groups to look for.

| Topic | PostgreSQL | MySQL |
|---|---|---|
| Sessions/connections | `pg_stat_activity` or corresponding exporter metrics | `Threads_connected`/current connection metrics |
| Max connections | server setting `max_connections` | global variable `max_connections` |
| Transactions | `pg_stat_database` counters | global status transaction/command counters |
| Locks/deadlocks | `pg_locks`, `pg_stat_database` deadlocks | InnoDB row lock/deadlock status |
| Query stats | `pg_stat_statements` if enabled | Performance Schema if enabled |
| Replication | `pg_stat_replication`, replay lag | replication status/replica lag |
| Storage | database size, relation/table metrics | table/database size, InnoDB metrics |

### 9.1. PostgreSQL

Some exporters emit metrics based on `pg_stat_database`, `pg_stat_activity`, `pg_locks`, `pg_stat_replication`, and `pg_stat_statements`. Exact metric names depend on exporter and custom query configs.

When exploring:

1. Identify which exporter is used.
2. Check metric names and labels in Prometheus.
3. Distinguish session states `active`, `idle`, and `idle in transaction`.
4. View deadlocks/transactions per database.
5. Check replication lag and query statistics if extensions/permissions are enabled.

Do not assume `pg_stat_statements` is enabled or that the exporter has permission to read all views.

### 9.2. MySQL

Exporters can provide metrics from global status, global variables, InnoDB status, and Performance Schema. Common groups to inspect include threads connected, max connections, aborted connects, slow queries, row lock time, and replication state.

Check:

1. Exporter version and metric names.
2. MySQL version/edition.
3. Exporter account permissions.
4. Whether Performance Schema/replication instrumentation is enabled.
5. Whether metric labels distinguish instance, role, database, and cluster.

### 9.3. Do not merge metrics with different semantics into one panel

You can build a conceptually unified dashboard, but units and semantics must be aligned first. For instance, PostgreSQL exporter's "connections active" and MySQL's "threads running" do not necessarily share the exact same definition. Clearly document the source and measurement on the panel.

## 10. Monitoring dependent services with RED metrics

The database is often just one of several dependencies. Applications may call Redis, Kafka, object storage, payment gateways, or internal HTTP services.

RED is a helpful perspective for every dependency:

- **Rate:** request/operation rate;
- **Errors:** error ratio or error count;
- **Duration:** latency.

### 10.1. Dependency table

| Dependency | Rate | Errors | Duration | Additional signals |
|---|---|---|---|---|
| PostgreSQL/MySQL | queries/transactions | connection/query errors | query/acquire latency | pool, locks, replication |
| Redis | commands/s | command errors/timeouts | command latency | connected clients, evictions, memory |
| Kafka/message broker | produce/consume rate | failures/retries | publish/consume latency | consumer lag, under-replicated partitions |
| HTTP dependency | requests/s | 4xx/5xx/timeouts | client request duration | retries, circuit breaker |
| Object storage | operations/s | failed requests | request duration | throttling, transfer bytes |

### 10.2. Rate and error ratio by dependency

If application instrumentation has a counter metric per dependency:

~~~promql
sum by (service, dependency) (
  rate(dependency_requests_total[5m])
)
~~~

Error rate:

~~~promql
sum by (service, dependency) (
  rate(dependency_requests_total{outcome="error"}[5m])
)
~~~

Error ratio must use matching grouping in numerator and denominator:

~~~promql
sum by (service, dependency) (
  rate(dependency_requests_total{outcome="error"}[5m])
)
/
sum by (service, dependency) (
  rate(dependency_requests_total[5m])
)
~~~

Metric names and the `outcome` label are illustrative; use your instrumented schema. If a counter records only errors without total requests, you cannot compute a valid ratio from that metric alone.

### 10.3. Dependency latency p95

With a bucketed histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, dependency) (
    rate(dependency_request_duration_seconds_bucket[5m])
  )
)
~~~

Ensure series share units and operation semantics and keep `le`. If multiple distinct operations exist, keep `operation` or filter to the right operation.

## 11. Dashboard design: panel order and questions

An application dashboard should guide the on-call engineer from user impact to the contributing component.

~~~text
[Variables: environment / region / service / database / dependency]
[Time range + refresh]

1. User impact
   - Request rate, error ratio, p95/p99
   - Availability / SLO burn
   - Freshness / No data

2. Application connection pools
   - Active / Idle / Pending / Max
   - Utilization by service/pool
   - Acquire latency p95
   - Timeout rate

3. Database server
   - Current sessions vs max
   - Active/idle/idle-in-transaction
   - Query rate and duration
   - Locks / deadlocks / long transactions
   - Replication lag / storage

4. Dependencies
   - RED by dependency
   - Redis / broker / HTTP client health
   - Retry / circuit breaker / queue lag

5. Investigation
   - Logs by service/database
   - Trace links and DB spans
   - Slow query / database console links
   - Runbook / deployment annotations
~~~

### 11.1. The top row must indicate impact

If pool pending increases while user-facing latency and errors stay normal, urgency differs from when checkout 5xx rises. The top row should show user experience signals before internal resource signals.

### 11.2. Pool panels must show both count and ratio

90% utilization on a pool max of 10 means 9 connections; 90% on a pool max of 200 means 180 connections. Displaying active, max, pending, and ratio keeps operators from interpreting ratios apart from capacity.

### 11.3. Break down by instance

A service total can hide one hot pod. Provide per-instance/pod drill-down without loading hundreds of series onto the overview by default. Use Top N, tables, or detail dashboards.

### 11.4. Attach deployment annotations

Mark rollouts, migrations, failovers, configuration changes, and maintenance. Annotations help compare change timing with pool saturation/query latency, though temporal overlap alone does not prove causation.

## 12. Grafana variables and labels

### 12.1. Common variables

- `environment`: prod/staging/lab;
- `region` or `cluster`;
- `service`;
- `database`/`database role`;
- `pool`;
- `dependency`;
- `instance`/`pod`.

Order variables parent-to-child when options depend on each other. When changing `environment`, verify `service`/`database`/`pool` options refresh and do not retain stale selections.

### 12.2. Distinguish pool from database

One service may have multiple pools: read/write, primary/replica, reporting, or tenant-specific. The `pool` variable must map to the real `pool` label; do not substitute the database name if the two concepts differ.

### 12.3. Multi-value and All

When multi-value is enabled, queries need compatible matchers, usually regex matchers rather than equality. Check interpolated queries in Query Inspector. All can expand across hundreds of pools/instances; limit scope or provide drill-down dashboards.

### 12.4. Do not use variables as security boundaries

Selecting `environment=prod` is not an authorization mechanism. RBAC, datasource permissions, tenant isolation, and database credentials must be enforced independently.

## 13. Transformations and pool comparison tables

A Table panel can combine:

- active connections;
- idle connections;
- max capacity;
- pending;
- timeout rate;
- acquisition p95.

### 13.1. Join by key, not by row order

If each query returns a frame, join by `service`, `pool`, and `instance` when comparing the same pool on the same replica. Do not join by row position because series ordering can change.

~~~text
Query A: service | pool | instance | active
Query B: service | pool | instance | max
Query C: service | pool | instance | pending
                         |
                    Join by fields
                         |
Table: service | pool | instance | active | max | pending
~~~

### 13.2. Keep identifying labels until the end

Do not hide `service`, `pool`, or `instance` before joining. Once joins and calculations are done, auxiliary fields can be reordered or hidden.

### 13.3. Reduce and Last

Pool active/max gauges often need current or last non-null values. However, if a panel uses Last not null, display freshness so viewers do not mistake stale values for live ones. For latency histograms, run time-based quantile queries or appropriate instant queries rather than arbitrarily Reducing to a value with an unclear window.

## 14. Alerting on pools and databases

Alerts should reflect impact and persistence, not just a momentary utilization spike.

### 14.1. Combined alert signals

| Alert concept | Suggested condition | Why |
|---|---|---|
| Pool waiting | Pending > 0 continuously | Requests are waiting for connections |
| Pool saturation | Sustained high utilization with pending/acquire latency | Capacity is nearly exhausted |
| Connection timeout | Timeout rate or increase exceeds baseline | Requests fail to acquire connections |
| DB connection exhaustion | Current connections near max and connection errors rising | Server struggles to accept more clients |
| Query latency | p95/p99 exceeds SLO for sustained duration | Database/dependency affects requests |
| Lock contention | Blocked sessions/lock wait/deadlocks rising | Transactions are blocked |
| Replication lag | Lag exceeds consistency/freshness requirement | Read replicas may be stale |
| Dependency error | Error ratio rises alongside user impact | Downstream affects application |

Thresholds must be based on SLOs, capacity testing, workload baselines, and database policy. Never apply a single fixed utilization number to every service.

### 14.2. Avoid alerting on active/max alone

95% active/max for a few seconds can be a harmless brief burst. Better alerts combine:

- `pending > 0`;
- rising acquire latency;
- occurring timeouts;
- rising user-facing latency/errors;
- condition persisting for a chosen duration.

### 14.3. Per-instance and service-wide alerts

- Per-instance alerts help spot hot pods.
- Service-wide alerts reflect total capacity and shared impact.
- Database server alerts catch shared resource limits.

Do not alert only on service totals; a single pod can saturate while others stay idle.

## 15. Logs and traces for connection pool investigation

Metrics detect saturation, while logs/traces usually reveal which requests waited and which queries held connections.

### 15.1. Trace spans

Database client instrumentation can emit spans for acquire/execute if supported by the library. Inspect:

- span duration;
- database system/name;
- operation;
- error status;
- peer/server;
- connection acquisition if instrumented separately;
- trace context across service boundaries.

Not all database instrumentation separates acquire time from SQL execution time.

### 15.2. Logs

Look for log patterns:

- connection acquisition timeout;
- connection validation failure;
- database unavailable;
- authentication failure;
- deadlock detected;
- query timeout;
- pool shutdown/reinitialization.

Never display passwords, connection strings with secrets, or sensitive SQL parameters on dashboards.

### 15.3. Data links

From pending/timeout panels:

- open Loki filtered by service, pool, instance, and time range;
- open Tempo by trace ID if exemplars or trace IDs exist;
- open runbooks on pool sizing/DB connection limits.

From DB trace spans:

- open logs within the span window;
- open the database dashboard by database/instance;
- preserve environment and region when target datasources have matching labels.

### 15.4. Correlation does not mean causation

Pool pending and DB latency rising together could share a common cause, or one could be a consequence of the other. Compare timestamps, query durations, lock waits, network metrics, and deployment changes before concluding.

## 16. Data freshness, No data, and telemetry discrepancies

A pool dashboard can keep showing the last value even after an exporter has stopped being scraped.

Check:

- `up` of the exporter/target;
- last sample timestamp;
- scrape errors;
- datasource query errors;
- whether pool metrics disappear when application replicas restart;
- whether the database exporter still has permissions and connectivity.

### 16.1. No data is not zero

If a pool metric disappears, it does not mean active connections = 0. The application process may have crashed, the exporter may have failed, or label selectors may be wrong.

### 16.2. Pool metrics and server metrics can have different delays

Application metrics might be scraped every 15 seconds; database metrics via an exporter might have a different scrape duration or run expensive queries. When comparing two panels, check timestamps and freshness.

### 16.3. Cardinality

Do not put raw SQL, query text, connection IDs, or request IDs into labels. Use normalized operation/query fingerprints if available. Keep labels like `service`, `pool`, `database`, `instance`, `region` within manageable bounds.

## 17. Case study: checkout latency spike caused by pool saturation

### 17.1. Phenomenon

After a release, checkout p95 rises from 220 ms to 1.8 s. Error ratio ticks up slightly. The pool dashboard shows:

- active connections near max;
- pending rising on several replicas;
- acquisition p95 rising;
- timeout counter starting to climb.

Database server current connections remain below `max_connections`.

### 17.2. Initial hypotheses

Pool max may be too low, connections may be held too long, queries may be slow, lock contention may exist, or a dependency may keep transactions open too long.

Do not conclude the database is out of connections solely from pool saturation.

### 17.3. Investigation

1. Compare active/max/pending across individual pods.
2. Check acquisition latency and timeout rate.
3. Open traces with long DB spans.
4. Check PostgreSQL/MySQL locks, active sessions, and long transactions.
5. Check deployment annotations and transaction boundary changes.
6. Check whether an HTTP/payment dependency is called while a transaction remains open.
7. Compare connection budget against actual replica count.

### 17.4. Hypothetical finding

Traces show checkout opens a transaction, calls a pricing service over HTTP inside the transaction, and only then releases the connection. Slow pricing responses hold connections open longer. The pool reaches max and new requests queue, even though the database server has not hit its total connection limit.

### 17.5. Remediation

- Shorten transaction scope;
- avoid holding connections while waiting on HTTP dependencies if architecture allows;
- optimize queries/locks;
- review pool sizing after measuring capacity;
- align timeouts with overall request deadlines;
- add pending/acquisition latency alerts;
- verify post-change using the same dashboard and workload.

Immediately raising pool max can push more connections onto the database and worsen the problem. Always check the connection budget and database capacity first.

## 18. Lab: creating a dashboard for pools and database dependencies

### 18.1. Prerequisites

- Grafana with a Prometheus datasource;
- exported application pool metrics;
- database exporter or compatible telemetry;
- Loki/Tempo if practicing drill-down;
- lab data or an authorized environment.

If the lab lacks HikariCP metrics, use equivalent metrics from the actual pool and record the mapping. Do not assume example metric names exist.

### 18.2. Step A — Discover pool metrics

In Prometheus Explore, look for metrics related to `active`, `idle`, `pending`, `max`, `timeout`, and acquisition duration.

Example check:

~~~promql
hikaricp_connections_active
~~~

Record actual labels: `service`, `pool`, `instance`, `environment`. If metrics are absent, note the missing instrumentation/exporter dependency.

### 18.3. Step B — Create pool panels

Create panels for:

1. Active connections by service/pool.
2. Idle connections.
3. Pending by instance.
4. Utilization active/max.
5. Timeout rate.
6. Acquisition latency p95 if histograms exist.

Set clear units, legends, and descriptions. Display max capacity beside active counts.

### 18.4. Step C — Add database server metrics

Select metrics actually available from the exporter:

- current sessions/connections;
- configured maximum;
- active/idle states;
- deadlocks/locks;
- transaction/query throughput;
- replication lag if applicable.

Create current/max panels and key time series. Note engine, exporter, and semantics.

### 18.5. Step D — Add dependency RED

If client dependency metrics exist:

~~~promql
sum by (service, dependency) (
  rate(dependency_requests_total[5m])
)
~~~

~~~promql
sum by (service, dependency) (
  rate(dependency_request_duration_seconds_count[5m])
)
~~~

The second query is only an example if the histogram metric has `_count`; choose queries matching actual metrics. Use histogram buckets for latency quantiles and separate error counters for error ratios.

### 18.6. Step E — Create variables

Create `environment`, `service`, `pool`, `database`, and `dependency` variables from real labels. Test single-value, multi-value, and All. Verify interpolated queries and prevent All selections from overloading the dashboard.

### 18.7. Step F — Add comparison Table

Join `active`, `max`, and `pending` by `service`/`pool`/`instance`. Check:

- join by field labels;
- do not join by row order;
- rows missing data are not treated as zero;
- sort by utilization or pending;
- link from rows to detailed dashboards/Explore.

### 18.8. Step G — Test a saturation scenario in the lab

Use an authorized load test or prepared fixture to generate high concurrency in the lab environment. Observe:

- active approaching max;
- whether pending appears;
- how acquisition latency changes;
- whether the timeout counter increases;
- whether database sessions/locks increase;
- whether user-facing latency is affected.

Never generate load or hold transactions open in production for lab exercises.

### 18.9. Step H — Verify permissions and freshness

Test as Viewer. Verify panels do not leak SQL/credentials. Create or simulate an exporter No data case in the lab and check that the dashboard clearly shows Unknown/stale rather than fake zeroes.

## 19. Quick troubleshooting

| Symptom | Possible cause | Check |
|---|---|---|
| Active near max, pending = 0 | Brief burst or pool sized just right | Check duration and user latency |
| Active near max, pending rising | Pool saturation | Acquisition latency, timeouts, query duration |
| Pool pending rising, DB connections low | Low pool max, wrong pool metrics, or connection creation failing | Pool config, network/auth, per-instance metrics |
| DB connections near max, pool utilization low | Other clients/pools or admin/workers | Client attribution, all services, connection budget |
| Active climbing steadily, idle falling | Connection leak or long-held transactions | Pool leak detection, long transactions, traces |
| Timeouts rising while active low | Connection creation/auth/network issue or metric mapping | Creation failures, DB availability, labels |
| Query latency rising, pool normal | DB engine, locks, I/O, or query plan | DB metrics, slow queries, DB trace spans |
| Pool saturated on one pod | Traffic imbalance or replica-specific issue | Per-instance request rate, pool metrics |
| DB exporter No data | Exporter down/permissions/scrape failure | `up`, exporter logs, credentials policy |
| Replication lag rising | Replica overload/network/replication issue | Replica metrics, I/O, WAL/binlog flow |
| Redis latency rising | Cache saturation/network/large commands | RED, connected clients, slow operations |
| Kafka lag rising | Low consumer throughput or broker issue | Produce/consume rate, partition lag |
| HTTP dependency timeouts | Downstream latency, retries, circuit breaker | Trace spans, error rate, retry metrics |
| Table join shows wrong values | Joined by row order or missing labels | Join by service/pool/instance |
| Utilization > 100% | Active/max mismatch labels/units or wrong metric semantics | Query Inspector, raw series, pool mapping |
| Dashboard shows zero when exporter drops | No data zero-filled | Freshness, `up`, null handling |

## 20. Common mistakes

| Mistake | Why it is wrong | Right approach |
|---|---|---|
| Calling pool active "database active sessions" | Two different measurement layers | Name panels after their sources |
| Viewing only service totals | One pod can be saturated | Provide per-instance drill-down |
| Alerting only on active/max | Doesn't tell if requests are waiting | Combine pending, acquire latency, timeouts, and SLOs |
| Increasing pool max whenever pending appears | Can exhaust DB connections | Calculate connection budget and find why connections are held |
| Summing max across services without autoscaling | Actual capacity can exceed expectations | Account for max replicas and rolling overlaps |
| Averaging pod utilizations | Hides hot pods | Inspect max and per-instance distribution |
| Applying `rate()` to `active` gauge | Wrong semantics | Use gauge value or suitable delta |
| Using raw timeout counter | Doesn't show rate of new occurrences | Use `rate()`/`increase()` |
| Treating example metric names as universal | Exporters/versions differ | Discover real metrics |
| Merging read/write pools | Capacities and workloads differ | Preserve `pool` label |
| Treating low DB connections as healthy | Pool max might be too low or app failing to connect | Cross-check acquire failures and user impact |
| Counting logs instead of error rate | One request can emit many logs | Use request metrics |
| Assuming high cache hit ratio means good queries | Does not reflect locks, CPU, or I/O | Check multiple signals |
| Treating No data as zero | Exporter/target may be missing | Show Unknown/freshness |
| Defaulting dashboard to All | Queries can be overly broad | Sensible default scope, separate drill-down |
| Giving everyone Admin to view logs | Violates least privilege | Use RBAC and datasource permissions |
| Concluding deploy caused issue from annotation alone | Temporal correlation is not causation | Compare traces, queries, locks, and changes |
| Holding connections during HTTP dependency calls | Ties up pool while waiting | Shorten transaction/connection scope |
| Monitoring only DB server | Misses app-side pool waits | Collect application pool metrics too |

## 21. Self-assessment exercises

### Exercise A — Distinguishing the two layers

A service has pool active=18, max=20, pending=5. The database server has 150 connections out of max=500. Can we conclude the database is out of connections? What else must be checked?

### Exercise B — Connection budget

There are 10 checkout replicas with pool max 24 each; 5 payment replicas with pool max 16 each; workers up to 30 connections; reporting up to 20. Compute theoretical capacity. If database `max_connections=400` and `reserved=40`, how much capacity is available to applications? How much headroom remains?

**Answer:** 10×24 + 5×16 + 30 + 20 = 340. App budget is 400−40 = 360. Remaining headroom is 20 connections under these assumptions; still need to factor in other clients and rollout overlap.

### Exercise C — Choosing alerts

Pool utilization hits 96% for 10 seconds with pending=0, timeout=0. A week later, utilization stays at 88% for 10 minutes while pending climbs steadily and acquisition p95 breaches SLO. Which situation warrants alerting? Explain.

### Exercise D — PromQL queries

Write queries for:

1. Total active connections by service/pool.
2. Maximum pending by instance.
3. Timeout rate by service.
4. Total utilization by service/pool.
5. Instance with highest utilization.

State which labels must be preserved and the conditions for active/max division to match properly.

### Exercise E — Slow query or small pool?

Traces show acquire 600 ms, SQL execute 15 ms. Pool active is near max, pending is climbing. Propose hypotheses and list panels/logs to inspect before increasing pool size.

### Exercise F — Low database server connections

Pool timeouts increase while current DB connections remain low. List at least four possible causes: pool max, connection creation, authentication, network, datasource mapping, or app lifecycle.

### Exercise G — Dependency holding connections

A transaction opens a connection and calls HTTP pricing for 800 ms before committing. Why can the pool saturate even when SQL queries are fast? Propose a transaction scope change and how to verify it with traces.

### Exercise H — PostgreSQL and MySQL metrics

Why shouldn't you use the same metric name and threshold for active sessions across PostgreSQL and MySQL if exporters define them differently? Describe how to document schema, units, and sources on the dashboard.

### Exercise I — Table transformations

Query A returns `active` by service/pool/instance; Query B returns `max` with the same labels but in a different series order. Why is joining by row position wrong? Identify the proper join keys.

### Exercise J — No data

The exporter disappears and the active connections panel shows 0 due to zero-fill. Explain the risk and how to use `up`, freshness, and null/No data states to avoid falsely reporting a healthy database.

### Exercise K — Dependency RED

Redis request rate is steady and error ratio is low, yet p99 latency spikes sharply. List supporting metrics such as connected clients, evictions, command duration, network, and slow operations to inspect.

## 22. Acceptance checklist for database and dependency dashboards

- [ ] Distinguishes application pool metrics from database server sessions.
- [ ] Includes active, idle, pending, max, and timeouts if instrumentation supports them.
- [ ] Includes acquisition latency or connection creation latency if available.
- [ ] Includes required `service`, `pool`, `instance`/`pod`, and `environment` labels.
- [ ] Verified actual metric names of the pool library/exporter.
- [ ] Pool utilization is calculated over matching labels/capacity.
- [ ] Includes service-wide panels and per-instance drill-down.
- [ ] Connection budget accounts for max replicas, workers, and other clients.
- [ ] Accounts for reserved connections and rolling deployment overlap.
- [ ] Includes database current connections vs. max.
- [ ] Includes query/transaction throughput and latency.
- [ ] Includes locks, deadlocks, and long transaction signals if backend provides them.
- [ ] Includes replication lag/storage when architecture uses replicas.
- [ ] Dependency RED metrics preserve accurate service/dependency labels.
- [ ] Histogram quantiles preserve `le` label and proper units.
- [ ] Counters use `rate()`/`increase()`; gauges do not use `rate` arbitrarily.
- [ ] Single/multi/All variables tested for interpolation.
- [ ] Table transformations join by `service`/`pool`/`instance`.
- [ ] Legends and titles distinguish pools from the database server.
- [ ] No data, stale samples, zero, and query errors are distinguished.
- [ ] Includes links to Loki/Tempo/runbooks with proper time range and scope.
- [ ] Includes annotations for deploy/migration/failover.
- [ ] Alerts combine pending, acquisition latency, timeouts, and user impact.
- [ ] Alert thresholds rely on baselines/SLOs/capacity tests, not generic numbers.
- [ ] Tested as Viewer with proper datasource permissions.
- [ ] Does not expose secrets or sensitive SQL parameters.
- [ ] Includes lab or test evidence per-instance and service-wide.
- [ ] Dashboard provisioning and datasource UIDs verified in the target environment.

## 23. Remember

**Pool saturation, database connection exhaustion, and dependency latency are three distinct states.** Pool metrics tell you whether the app has connections to serve requests or is waiting; database metrics tell you how much server capacity remains and how sessions/queries behave; dependency RED metrics and traces help locate components holding connections open too long.

A good dashboard must include both service-wide and per-instance views, show active/idle/pending/max/timeout alongside user impact, compute connection budgets against max replicas and shared clients, and connect to database locks, query latency, logs, and traces. Verify metric names against real exporters, preserve right labels, and distinguish No data from zero. When a pool fills up, find why connections are held before raising limits; any pool size change must be checked against database server capacity.
