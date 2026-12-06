# Database Availability and Response Time Alerting

A database can become a bottleneck for an entire service even while the application is still running and endpoints are still returning HTTP 200. Database connections can fail per region; connection pools can be exhausted; queries can slow down due to locks or I/O; replicas can lag; and a write operation can time out even while the database still accepts read queries. Relying only on process status or HTTP 5xx rates can cause the on-call team to detect incidents late or fail to identify the root cause.

In `DEVOPS_ALERTING_STRATEGY`, database alerting needs to combine user-facing availability, response time, connection state, and internal database saturation signals. This lesson covers how to define SLIs, build safe probes, measure latency at the right boundaries, use metrics for connection pools and queries, design PromQL alerts, distinguish missing telemetry from a healthy database, and test the delivery path to the on-call team.

## 1. Distinguishing database process, availability, and business serving capability

A running database process is not enough to conclude that the database is available. The process may be alive yet unable to accept new connections, out of connection slots, blocked by locks, read-only due to failover, or unreachable from the application's region.

Distinguish between these layers:

- **Process/host health:** the host or container is running and the exporter can be scraped.
- **Connection availability:** the application or probe can resolve the endpoint, open a connection, authenticate, and complete the handshake.
- **Query availability:** a lightweight query with appropriate permissions can complete within the allowed time.
- **Read/write capability:** read or write operations required by the business can complete according to the primary/replica role.
- **User-facing availability:** business flows using the database complete successfully and meet the SLO.

These layers are related but not equivalent. `up == 1` in Prometheus usually only indicates that Prometheus can scrape the exporter target. It does not prove that the application can connect to the database or execute transactions properly. Likewise, a successful `SELECT 1` query proves basic connectivity and query execution, but it does not check business table permissions, data correctness, or write capability.

## 2. Defining the database monitoring scope

Before writing alerts, list the components and their roles:

| Component | What to verify | Alerting scope |
|---|---|---|
| Primary/writer | Accepts connections and writes per contract | Cluster, primary, region |
| Read replica | Serves read queries and meets freshness | Replica, region, or read pool |
| Connection pool/proxy | Allocates connections to the application | Service, pool, database endpoint |
| Database node | CPU, memory, disk, network, and process | Node/instance |
| Replication | Replica receives and applies changes fast enough | Primary-to-replica, cluster |
| Backup/restore path | Backups complete and can be restored | Cluster, backup job |
| Exporter/probe | Metrics and checks are still being updated | Target, job, probe location |

Do not collapse primary and replicas into a single "database up" state if the remediation actions differ. A failed replica may not affect writes or other replicas; a failed primary can affect the entire write path and trigger a failover. Keep meaningful labels such as `cluster`, `role`, `region`, `service`, and `instance` as needed for investigation, but do not put request IDs or dynamic query names into metric labels.

## 3. Defining an availability SLI for the database

An availability SLI should reflect the operations that the application needs to complete. A probe can measure successful checks over total valid checks:

\[
\text{Availability} = \frac{\text{Successful probes}}{\text{Total valid probes}}
\]

A successful probe should have a clear definition. For example, a writer check succeeds when a probe from the application network can resolve the endpoint, authenticate with an account having only the required permissions, open a connection, and complete a lightweight query within the deadline.

For systems that need to separate reads and writes, separate SLIs can be defined:

- **Connection availability:** connection and authentication succeed.
- **Read availability:** a representative read query completes properly.
- **Write availability:** a safe synthetic write transaction completes per contract.
- **Application database availability:** real business requests using the database complete properly.

Do not use a probe that writes real data into business tables on every cycle. If testing the write path is needed, use a dedicated test schema/tenant, idempotency keys, cleanable data, and transaction rollback when appropriate. For databases or engines that do not guarantee rolling back all side effects, use a dedicated probe table and a clear cleanup process.

## 4. Designing probes from the application perspective

A useful probe runs from a network and identity close to the real application. A probe running from an exporter host in the same database subnet may succeed while applications in another region cannot connect.

A basic probe can perform:

1. Resolve the hostname or endpoint.
2. Open a TCP/TLS connection to the right endpoint.
3. Authenticate using a securely managed secret.
4. Run a lightweight query such as `SELECT 1`.
5. Measure total duration and record the result.
6. Close the connection properly.

`SELECT 1` does not test full business functionality. For the read path, it can read a non-sensitive fixture record. For the write path, execute only a purpose-built probe transaction that can be verified and reverted safely.

Run probes from one or more locations representative of the application regions. If probing from every pod generates too much traffic, use a controlled set of canary probes and complement them with metrics from real clients. Set explicit timeouts; a probe must never hang indefinitely or create a connection storm when the database degrades.

Illustrative metrics:

```text
db_probe_attempts_total{
  cluster="orders-prod",
  role="writer",
  region="ap-southeast-1",
  result="success"
} 1

db_probe_duration_seconds_bucket{
  cluster="orders-prod",
  role="writer",
  region="ap-southeast-1",
  le="0.1"
} 42
```

The metric names are examples. `result` should only have a bounded set of values such as `success`, `connect_error`, `auth_error`, `query_timeout`, and `query_error`.

## 5. Measuring availability and detecting missing probe/exporter data

If `db_probe_attempts_total` is a counter incremented once per probe, the probe success rate can be calculated as:

```promql
sum by (cluster, role, region) (
  rate(db_probe_attempts_total{result="success"}[5m])
)
/
clamp_min(
  sum by (cluster, role, region) (
    rate(db_probe_attempts_total[5m])
  ),
  0.000001
)
```

Example alert when the rate stays low:

```yaml
groups:
  - name: database-availability
    rules:
      - alert: DatabaseProbeAvailabilityLow
        expr: |
          (
            sum by (cluster, role, region) (
              rate(db_probe_attempts_total{result="success"}[5m])
            )
            /
            clamp_min(
              sum by (cluster, role, region) (
                rate(db_probe_attempts_total[5m])
              ),
              0.000001
            )
          ) < 0.99
        for: 3m
        labels:
          severity: page
          team: database-platform
          signal_type: availability
        annotations:
          summary: "Database probe availability low"
          description: "Probe success below 99% at {{ $labels.cluster }}/{{ $labels.role }}/{{ $labels.region }}. Check connectivity, authentication, and query path."
          runbook: "/runbooks/database/availability"
```

The 99% threshold and `for: 3m` are examples only. If the counter has no samples in the window, the division may return no result; do not treat missing series as 100% availability. A separate alert is needed for a probe not running or metrics disappearing.

If the exporter is scraped by Prometheus, `up{job="database-exporter"} == 0` detects scrape failures. This expression only tells you that the exporter cannot be scraped. It does not replace a database connectivity probe from the application network. You can use `absent_over_time(db_probe_attempts_total[5m])` or an inventory/target discovery mechanism to detect disappearing probes, depending on deployment setup and expected series requirements.

## 6. Measuring response time at the right boundaries

The time a request spends waiting on a database usually consists of several parts:

- Waiting to acquire a connection from the pool.
- DNS, TCP/TLS, and authentication when opening a new connection.
- Network round trip.
- Database query planning and execution time.
- Waiting on locks, I/O, or other resources.
- Transferring data back to the client and decoding results.
- Transaction commit time.

If you only measure query time inside the database, you may miss connection pool wait time. If you only measure total time in the application, it is hard to tell whether the database engine or the pool/network is the bottleneck. Instrument separate spans or histograms to isolate the necessary stages.

Example metrics:

```text
db_client_operation_duration_seconds_bucket{service,operation,cluster,le}
db_pool_wait_duration_seconds_bucket{service,pool,cluster,le}
db_connection_establish_duration_seconds_bucket{service,cluster,le}
db_transaction_duration_seconds_bucket{service,operation,cluster,le}
```

`operation` must be a stable group such as `read`, `write`, `transaction`, or a bounded use-case name. Do not use raw SQL, query strings, parameters, customer IDs, or request IDs as labels.

## 7. Computing p95/p99 latency with histograms

With a Prometheus histogram, sum the buckets by the dimensions you want to preserve and `le`, then compute the quantile:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, role, le) (
    rate(db_client_operation_duration_seconds_bucket[5m])
  )
)
```

This query estimates p95 by cluster and role over a 5-minute window. To compare per service or region, add the corresponding label to both the metric and `sum by`. Do not average per-pod p95 values to produce a cluster-wide p95; aggregate histogram buckets first and then compute the quantile.

Example p99 for pool wait time:

```promql
histogram_quantile(
  0.99,
  sum by (service, pool, le) (
    rate(db_pool_wait_duration_seconds_bucket[5m])
  )
)
```

Percentiles show tail latency, but they can fluctuate when the observation count is low. Look at them alongside request rate, sample count, and timeout errors. For low-traffic flows, synthetic probes or periodic histograms can provide an additional perspective.

## 8. Setting latency thresholds based on SLO and actionability

Thresholds should derive from the user journey's latency budget. For instance, if an API must meet a p95 under 300 ms, the database cannot consume the entire 300 ms because time is still needed for the application, network, and other dependencies.

Determine:

- The latency SLO of the API or transaction.
- The portion of the latency budget allocated to the database.
- Normal distribution by operation, time of day, and region.
- Operationally meaningful p95/p99 or timeout thresholds.
- Required sustained duration before paging and the required impact level.
- Minimum traffic conditions and how to handle missing data.

Example alert for p95 database operation exceeding 200 ms for 10 minutes:

```yaml
- alert: DatabaseOperationLatencyHigh
  expr: |
    histogram_quantile(
      0.95,
      sum by (cluster, role, le) (
        rate(db_client_operation_duration_seconds_bucket[5m])
      )
    ) > 0.2
  for: 10m
  labels:
    severity: warning
    team: database-platform
    signal_type: latency
  annotations:
    summary: "Database response time elevated"
    description: "p95 operation latency exceeded 200 ms at {{ $labels.cluster }}/{{ $labels.role }}. Check pool wait, queries, locks, and I/O."
    runbook: "/runbooks/database/latency"
```

The 200 ms threshold, 5-minute window, and `for: 10m` are illustrative values only. For financial transactions or flows with tight deadlines, the threshold may be lower; for batch workloads, a different threshold may fit better. Compare against the actual SLO and latency baseline before paging.

## 9. Monitoring connection pools and exhaustion risk

Applications typically use a connection pool to reuse connections. When connections in use approach the limit, new requests must wait or time out even if the database process is still healthy.

Signals to collect:

- Connections in use and pool limit.
- Idle connections and waiting connections.
- Connection acquisition wait time.
- Number of acquire timeouts or connection creation failures.
- Number of connections recycled, reset, or closed by the database.

Example pool utilization ratio:

```promql
max by (service, pool) (
  db_pool_connections_in_use
  /
  clamp_min(db_pool_connections_max, 1)
)
```

Illustrative alert:

```yaml
- alert: DatabaseConnectionPoolNearLimit
  expr: |
    max by (service, pool) (
      db_pool_connections_in_use
      /
      clamp_min(db_pool_connections_max, 1)
    ) > 0.9
  for: 10m
  labels:
    severity: warning
    team: service-owner
  annotations:
    summary: "Connection pool near limit"
    description: "Pool {{ $labels.pool }} of {{ $labels.service }} is above 90% utilization. Check pool wait, leaks, and query duration."
```

Do not page solely because pool usage is high for a few seconds if there is no impact. Combine it with p95 pool wait, acquire timeouts, and request latency. A persistently full pool may stem from an undersized configuration, a connection leak, long-running queries, or a database unable to keep up; the runbook should guide responders in distinguishing these causes.

## 10. Monitoring slow queries, locks, and deadlocks

Increased query latency can stem from plan changes, missing indexes, data growth, lock contention, long transactions, or slow I/O. Not every slow query warrants a page; group by operation type or bounded-cardinality query fingerprint.

Commonly useful signals:

- Query duration histogram by operation or query class.
- Number of queries exceeding a time threshold.
- Number of transactions waiting on locks and wait duration.
- Deadlock count/rate.
- Number of idle-in-transaction or overly long transactions.
- Active connections and waiting sessions.

With PostgreSQL, `pg_stat_activity` helps inspect sessions, wait events, and transactions. `pg_stat_statements` provides aggregated statistics by normalized query; the metric names exposed by exporters depend on configuration and version. With MySQL, Performance Schema and metrics from the corresponding exporter can be used. Do not assume metric names are identical across exporters.

Do not put full SQL text or bind parameters into Prometheus labels. Keep detailed query fingerprints, session IDs, transaction IDs, and SQL text in access-controlled database observability, logs, and traces.

## 11. Monitoring replication lag and read freshness

A read replica may still accept connections while its data lags behind the primary. In that case, queries succeed with low latency, but return stale results. This is a freshness/consistency failure, not a connection availability failure.

Measure replication lag with metrics appropriate to the engine and topology, and clarify what lag is being measured:

- Time from commit on the primary until the replica receives the log.
- Time until the replica applies the log.
- Timestamp/version lag of business data.

These quantities are not the same. A replica may have received the WAL/binlog without applying it yet; a metric that only measures receive lag may not reflect read visibility.

Example rule with an illustrative metric:

```yaml
- alert: DatabaseReplicaLagHigh
  expr: db_replication_apply_lag_seconds > 30
  for: 5m
  labels:
    severity: warning
    team: database-platform
  annotations:
    summary: "Database replica apply lag high"
    description: "Replica {{ $labels.instance }} is more than 30 seconds behind primary. Check replication health and read routing."
```

The 30-second threshold and `for: 5m` are examples only. If the application requires read-your-writes, even small lag can produce wrong results; if the workload tolerates several minutes of eventual consistency, the threshold can be higher. When replica lag rises, read traffic may need to be shifted per policy, but do not automatically reroute to other replicas if doing so would overload the remaining nodes.

## 12. Monitoring database saturation and resources

Availability and latency usually degrade before a process stops completely. Saturation signals enable early detection:

- CPU utilization and CPU throttling.
- Memory pressure, cache hit/miss, and swapping.
- Disk utilization, IOPS, throughput, and queue depth.
- Storage capacity and data growth rate.
- Network throughput, retransmits, and packet loss.
- Checkpoints, WAL/binlog generation, and replication backlog.
- Connection count, worker/thread pools, and queue/wait events.

Do not page based solely on a single resource metric crossing a threshold without correlating it with impact. High CPU during a batch job can be normal; rising disk queue depth paired with rising query p99 and pool wait is much stronger evidence of user impact.

Combine signals along the causal chain:

```text
Disk I/O queue rises
        ↓
Query execution latency rises
        ↓
Connections held longer
        ↓
Pool wait and acquire timeouts rise
        ↓
API latency / error rate rises
```

Dashboards should place these signals on the same timeline so the on-call engineer can locate the starting point instead of troubleshooting each metric in isolation.

## 13. Distinguishing database failure from exporter/probe failure

When metrics disappear, never conclude that the database is healthy or down without identifying the source of the missing data.

Scenarios:

- `up{job="database-exporter"} == 0`: Prometheus cannot scrape the exporter.
- `up == 1` but connection probes fail: the exporter is alive while the database is not serving connections.
- Probes have no series: the probe job may have stopped, the target was removed, or labels changed.
- Exporter scrape times out due to heavy internal queries: the exporter may be overloaded or the database is responding slowly.
- Probes succeed from one region but fail from another: location-specific network, routing, or firewall issue.

Create an alert for missing telemetry separately from the database unavailable alert. For example:

```promql
absent_over_time(db_probe_attempts_total{cluster="orders-prod",role="writer"}[5m])
```

This expression detects when an expected series disappears only if the label selector and target are stably defined. With many clusters or dynamic targets, use inventory/target discovery to determine the expected set of probes. Without an inventory source, an absence alert may not know that a new target needs monitoring.

## 14. Distinguishing read failures from write failures

A database may continue serving reads while writes fail, or vice versa. A single generic probe can miss this difference.

Consider separate SLIs:

- `db_read_probe_success`: representative read query completes.
- `db_write_probe_success`: synthetic write transaction completes.
- `db_primary_role`: whether the current node holds the primary/writer role per topology.
- `db_replica_read_probe_success`: whether the replica serves reads.
- `db_replication_apply_lag_seconds`: apply lag.

Do not use a single admin account to probe every function. Use least-privilege identities and separate permissions for read/write checks. A write probe must be designed so that it produces no real side effects, touches no customer data, and does not hold long locks.

When a failover occurs, some probes may fail during the role-transition window. Define the target failover duration, new primary state, and system stability conditions before paging repeatedly. Do not silence all database alerts during failover; keep signals active for errors outside the expected scope.

## 15. Example combining latency and availability in rules

Critical database alerting can rely on multiple signals: sustained probe failures or p95 latency exceeding a threshold while traffic is present. Keep alerts separate if the remediation actions differ; combine them only when they lead to the same response.

Example availability and latency rules:

```yaml
groups:
  - name: database-service-alerts
    rules:
      - alert: DatabaseWriterUnavailable
        expr: min_over_time(db_probe_success{role="writer"}[2m]) == 0
        for: 1m
        labels:
          severity: page
          team: database-platform
        annotations:
          summary: "Database writer is not serving probes"
          description: "Check connectivity from the application, primary status, authentication, and failover."
          runbook: "/runbooks/database/writer-unavailable"

      - alert: DatabaseClientLatencyHigh
        expr: |
          histogram_quantile(
            0.95,
            sum by (cluster, role, le) (
              rate(db_client_operation_duration_seconds_bucket[5m])
            )
          ) > 0.2
        for: 10m
        labels:
          severity: warning
          team: database-platform
        annotations:
          summary: "p95 database client latency high"
          description: "Check pool wait, query latency, locks, and I/O before escalating."
          runbook: "/runbooks/database/latency"
```

The metrics in the example are conventional names that must be mapped to real exporters and instrumentation. `db_probe_success` must be updated periodically; if the series disappears, a `min_over_time` alert cannot substitute for a missing-telemetry alert. The 200 ms threshold and sustained duration are examples only. Check p95 by role/cluster and volume before deciding severity.

## 16. Choosing thresholds with SLOs and burn rate

If the database is a dependency of an API, the primary SLO should usually be measured at the user journey or API level, not solely at the database. Database-specific SLIs help locate the cause; user-facing SLIs show whether users are actually impacted.

Examples:

- API availability drops and database probes fail: strong evidence the database is causing impact.
- API latency rises, pool wait rises, and database query latency is normal: pool or connection management may be the cause.
- Database p99 rises while the API SLO remains healthy: may warrant a warning to investigate capacity, not yet a page.
- Replica lag rises but read flows do not require fresh data: may warrant a ticket or monitoring alert.

For latency SLOs, multi-window alerting can detect both fast and sustained degradation. Burn rate thresholds must be based on the service target and error budget, rather than applying one number to every database. Avoid paging just because p99 spikes for one minute when traffic is low and user-facing SLIs remain stable; equally, do not wait too long when critical transactions are already timing out.

## 17. Routing and alert content

Alert labels should support routing and grouping:

```yaml
labels:
  service: orders
  cluster: orders-prod
  role: writer
  region: ap-southeast-1
  severity: page
  team: database-platform
  signal_type: availability
```

Annotations should tell the on-call engineer the scope, impact, and first step:

```yaml
annotations:
  summary: "Database writer unavailable for Orders"
  description: "Probes from ap-southeast-1 are failing continuously. Verify primary, network, connection limit, and failover status."
  runbook: "/runbooks/database/writer-unavailable"
  dashboard: "/d/database/orders-prod"
```

Do not put connection strings, usernames/passwords, query text containing sensitive data, or request IDs into labels or notifications. Dashboard links should open to the right cluster, role, and time range. If an error occurs in only one region, keep `region` in the alert identity or notification grouping so recipients do not misjudge the scope.

## 18. Building runbooks by symptom type

Runbooks should guide the on-call engineer in distinguishing common causes:

**Database unavailable:**

1. Check probes across multiple regions and exporter scrape status.
2. Identify primary/replica roles and failover status.
3. Check DNS, network, TLS, authentication, and connection limits.
4. Verify that the application can connect with the appropriate identity.
5. Execute failover or recovery per approved procedure; never promote a replica manually without confirming topology and fencing.

**High latency:**

1. Compare application operation latency against pool wait and database query latency.
2. Check query classes, lock waits, deadlocks, and long-running transactions.
3. Cross-reference CPU, memory, disk queue, I/O, and network.
4. Identify deploys, migrations, batches, or traffic spikes near the start time.
5. Choose mitigation per the runbook; do not kill sessions or queries arbitrarily without assessing transactions and impact.

**Replica lag:**

1. Distinguish receive lag from apply lag.
2. Check replication health, network, and write volume.
3. Check whether the application is reading from the lagging replica.
4. Adjust read routing per policy and remaining capacity.
5. Confirm freshness has recovered before closing the incident.

Runbooks should specify read-only commands, required permissions, approvers for mutating actions, and rollback conditions.

## 19. Testing database alerts safely

Testing should verify metrics, rules, and receivers without putting data at risk:

1. **Probe succeeds:** connection and lightweight query complete; availability alert does not fire.
2. **Connection refused/timeout:** probe records the right result and alert fires per threshold.
3. **Exporter down:** `up` or exporter health alert detects it separately; not confused with database down.
4. **Probe series missing:** missing telemetry alert detects that a target stopped sending metrics.
5. **Latency increases:** histogram reflects p95/p99 and alerts over the proper window.
6. **Pool near exhaustion:** pool usage and wait latency rise; recipients are guided to inspect the pool.
7. **Lock contention:** query/transaction wait rises and alerts do not rely on raw SQL labels.
8. **Replica lag:** receive/apply lag are distinguished; alert preserves the right region/instance.
9. **Failover:** probe recognizes writer role changes; does not generate unexpected duplicate pages.
10. **Resolved:** probe recovers and the resolved notification reaches the right receiver.
11. **Receiver failure:** webhook or paging provider failures are logged and have a fallback handling path.
12. **No traffic:** the system does not conclude the database is healthy merely because there are no errors; independent probes continue running.

Use staging, test databases, or approved fault injection. Do not exhaust connection pools, hold long locks, kill the primary, or generate heavy load on production just to test alerts. If a failover drill is needed, run it under a separate plan with an owner, window, and recovery plan.

## 20. Cardinality and telemetry cost

Database telemetry can generate high cardinality if labeled by SQL text, dynamic tables, tenants, users, or transaction IDs. Limit labels to the dimensions needed for investigation and routing:

- `cluster`, `role`, `region`, `service`, `pool`.
- `operation` or `query_class` with a finite value set.
- Normalized `result` or `error_class`.
- `instance` when targeting specific nodes and node count is bounded.

Place detailed query fingerprints, session IDs, transaction IDs, and SQL text in logs/traces or a database observability system. Apply appropriate sampling, retention, and access controls. Do not raise scrape frequency too high if the exporter queries themselves impose significant load on the database.

## 21. Common mistakes

- **Using `up` as database availability:** `up` usually only measures exporter target scraping.
- **Running only `SELECT 1`:** the probe does not verify read/write permissions or the business path.
- **Measuring query time while ignoring pool wait:** users still wait a long time even if database execution is fast.
- **Using only average latency:** p95/p99 tail latency can be bad while the average stays low.
- **Paging solely on high CPU:** must correlate with latency, error rate, or impactful saturation.
- **Not separating primary and replicas:** a failing node can be masked inside cluster-wide aggregation.
- **Not detecting missing metrics:** a stopped probe/exporter can create a false sense of health.
- **Using the same thresholds for reads and writes:** the two paths have different SLOs and actions.
- **Ignoring replication apply lag:** a replica may receive logs without making new data visible yet.
- **Using SQL text as a label:** cardinality and data exposure risk increase sharply.
- **Triggering automatic failover on a single probe failure:** can cause split-brain or wrong role transitions without verifying topology.
- **Silencing all alerts during maintenance:** can hide incidents outside the maintenance scope.

## 22. Pre-release checklist

For each database cluster and role, confirm:

- Is availability measured from the application perspective and separated across process, exporter, connection, query, and read/write?
- Do probes have timeouts, least-privilege credentials, and safe queries?
- Are probes run from the application regions that need protection?
- Does the SLI have a clear denominator and a separate alert for missing telemetry?
- Is latency split across pool wait, connection, query, and transaction where needed?
- Are p95/p99 computed from properly aggregated histogram buckets?
- Are thresholds tied to SLOs, baselines, traffic, and impact level?
- Are connection pools, locks, deadlocks, replication lag, and resource saturation covered by suitable signals?
- Do primary and replicas have separate alerts/routes when remediation differs?
- Do labels have bounded cardinality and contain no SQL text or dynamic IDs?
- Do runbooks cover investigation steps, permissions, and safe failover conditions?
- Have probes, rules, resolved notifications, and receivers been tested end-to-end?

Database availability and response time alerting must reflect both connectivity and completion time for operations the application depends on. When probes run from the right perspective, latency is split across pool and query, saturation/replication signals are placed in SLO context, and missing telemetry is detected separately, the on-call team can distinguish a truly unavailable database from an exporter error or local bottleneck and act within the right scope.
