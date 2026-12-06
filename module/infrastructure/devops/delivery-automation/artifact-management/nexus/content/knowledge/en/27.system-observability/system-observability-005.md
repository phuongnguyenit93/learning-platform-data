# Monitoring Database, Capacity, and Blob Store Latency

## 1. Objectives and Context

Sonatype Nexus Repository is a stateful artifact management service. A single package download request can traverse multiple components: reverse proxy, Nexus application, repository format handler, metadata/database, blob store, and network. Therefore, when downloads are slow or uploads fail, looking only at Nexus CPU or HTTP status codes is rarely enough to pinpoint the cause.

Three areas require continuous observation:
- **Database:** connection status, pool, queries, locks/waits, transactions, capacity, and backups.
- **Blob store:** used/available capacity, growth rate, I/O, read/write errors, cleanup/compaction operations, and blob access latency.
- **Service latency:** request latency, error rate, task duration, queue/backlog, and completion time of repository operations.

This lesson guides designing observability for Nexus Repository, focusing on monitoring the database, capacity, and blob store latency. Content belongs to the **Sonatype Nexus Repository** module: operating hosted/proxy/group repositories, Maven, npm, Docker registry, retention, CI/CD, backups, and troubleshooting.

**Scope:** Metric names, metrics endpoints, log fields, database engines/drivers, tasks, and blob store behaviors depend on the Nexus Repository version/edition and deployment model. Do not assume direct access to the internal database or that all metrics are exposed by default. Prioritize metrics/APIs/logs published by the product and deployment platform; verify documentation for the exact version before configuring collectors.

## 2. End-to-End Observability Model

An artifact download operation can pass through the following layers:

```mermaid
flowchart LR
    C["Client / CI"] --> P["Proxy / Load balancer"]
    P --> N["Nexus application"]
    N --> D["Database / metadata"]
    N --> B["Blob store"]
    N --> U["Upstream repository"]
    N --> M["Logs / metrics / audit"]
    D --> O["Observability platform"]
    B --> O
    N --> O
    P --> O
    O --> A["Dashboard / alert / runbook"]
```

Each layer answers a specific set of questions:
- Proxy: did the request reach Nexus, are TLS/routes stable, and how slow was the upstream response?
- Nexus: are request latency, status codes, formats, repositories, and tasks abnormal?
- Database: is the connection pool still able to serve, and are queries/transactions waiting?
- Blob store: is there enough space to write, and what are the read/write latency and error rate?
- Upstream: is a proxy repository slow because of Nexus or the remote registry?
- Observability: do metrics/logs have enough labels for correlation without leaking credentials or creating excessive cardinality?

Do not conclude the database is the root cause merely because requests are slow. Correlate timestamps, request IDs, repositories, operations, and metrics across all layers.

## 3. Identifying Data Sources Before Building Dashboards

Observability data can come from:
- Metrics endpoints or telemetry supported by your Nexus version.
- Nexus application logs, request/access logs, task logs, and audit logs.
- Reverse proxy/load balancer metrics and access logs.
- OS/container/VM metrics: CPU, memory, filesystem, network, disk IOPS.
- Database monitoring provided by the platform/DB service.
- Blob store backend metrics, such as object storage services or storage appliances.
- CI/client telemetry to cross-check restore/publish times.

| Source | Typical data | Operational question |
| --- | --- | --- |
| Nexus | Request rate, status, task duration, repository activity if exposed | Where is Nexus slow or failing? |
| Database | Connection usage, waits/locks, query latency, transactions, storage | Are metadata operations bottlenecked? |
| Blob store | Capacity, read/write latency, throughput, errors/timeouts | Can artifact bytes be read/written fast enough? |
| Host/container | CPU, heap/RSS, GC, disk/network | Are compute or host resources saturated? |
| Proxy/LB | Upstream time, TLS, request size, 4xx/5xx | Does latency appear before or after Nexus? |
| CI/client | Resolve/pull/push duration, retries, checksum errors | Are users actually impacted? |

### 3.1. Do not assume fixed metric names

Metric names and telemetry configuration vary by version/edition and deployment. Check Nexus documentation, supported endpoints, and the actual metrics exposed by the instance. If a metric is unavailable, use logs/monitoring from the corresponding database, storage, or proxy; do not invent assumed metric names when configuring dashboards.

Do not query or modify internal database tables with custom SQL for observability unless supported by documentation. Doing so can cause load, locks, or metadata corruption. Use vendor-supported APIs, tasks, logs, and monitoring tools.

## 4. Monitoring Database Health

The database stores metadata Nexus needs to manage components, assets, repositories, and related relationships. Database issues can manifest as slow logins/APIs, slow browsing, incomplete uploads, task backlogs, or unusual errors across multiple repository formats at once.

Metric groups to observe:

| Group | Signals | Meaning |
| --- | --- | --- |
| Availability | Database reachable, connection failures | Can Nexus maintain a stable DB connection? |
| Connection pool | Active/idle/max connections, waiters, acquire timeouts | Is the pool exhausted or holding connections too long? |
| Query latency | p50/p95/p99, slow query count if provided by DB tooling | Are queries abnormally slow? |
| Lock/wait | Lock wait time, deadlocks, blocked sessions | Are transactions blocking each other? |
| Transaction | Commit/rollback rate, long-running transactions | Are abnormally long transactions occurring? |
| Storage | DB data/index size, free space, growth | Is the database nearly out of space? |
| Health/replication | Replication lag/role/backup status if applicable | Are HA/backups meeting requirements? |

Specific metrics must come from the DB engine/service and configuration that the Nexus deployment actually uses. Do not mechanically apply parameters from PostgreSQL, OrientDB, or another database across all Nexus versions; verify your instance's supported database architecture.

### 4.1. Connection pool

Key signals:
- Active connections approaching configured limits.
- Rising waiters and connection acquisition times.
- Connection timeouts or connection refused errors.
- Unusually low idle connections under load.
- Connections held open while requests/tasks fail to finish.

If the pool is exhausted, Nexus requests may wait before performing metadata work. However, the root cause may be slow queries, locks, DB/network outages, or improper pool configuration—not necessarily just needing a higher max-connections limit.

Initial runbook:
1. Compare active/idle/max connections and waiters.
2. Correlate timestamps with request latency, task duration, and DB query waits.
3. Check DB availability, CPU, memory, storage, and network.
4. Check transactions/locks/slow queries via supported DB tools.
5. Identify workloads driving connection spikes: browse/search, uploads, cleanup, repair, or backups.
6. Do not raise connection limits before assessing DB load capacity.
7. If pool settings must change, use configurations supported by Nexus/DB documentation and test in staging.

### 4.2. Query latency, locks, and transactions

A few slow queries can inflate p99 even when the median looks healthy. Watch percentiles and the number of affected requests, not just averages. Lock waits/deadlocks can make a subset of operations stall while CPU stays low.

Correlate:
- Request start/end times.
- DB query/transaction waits in the same window.
- Background tasks such as cleanup, reconciliation, or backup.
- Traffic spikes in search/browse/metadata.
- Recent changes to version, indexes, repository count, or workload.

Do not kill sessions or alter indexes/schemas on guesswork. If DB intervention is required, follow vendor runbooks/recommendations with backups and approval.

### 4.3. Database storage and backups

Monitor data size, index size if applicable, free disk, growth rate, backup success, backup age, and restore tests. Rapid database growth can stem from component/asset metadata, audit/log retention, task history, or workload changes; analyze using supported tools.

A successful backup does not prove recoverability. Periodically verify:
- Backup jobs complete and are stored in an independent location.
- Database consistency per product guidance.
- Backups are compatible with the Nexus version and corresponding blob store snapshots.
- Restore tests pass in an isolated environment.
- RPO/RTO are validated through drill results.

Do not back up only the database and assume artifact bytes are protected. Metadata and blob storage must be backed up and restored following Nexus's synchronized consistency procedures.

## 5. Monitoring Blob Store Capacity

The blob store holds artifact bytes. A repository may point to a dedicated blob store or share one depending on architecture. Capacity growth can come from new releases, snapshots, proxy caches, container layers, duplicate packages, metadata/overhead, or cleanup that has not yet reclaimed storage.

Metric group:

| Metric | Objective |
| --- | --- |
| Used bytes | How much capacity is consumed? |
| Free/available bytes | How much remains before hitting quota/full disk? |
| Capacity percentage | Fill level relative to usable capacity |
| Growth rate | Daily/weekly growth rate |
| Read/write throughput | Byte read/write rate |
| Read/write latency | Latency reading and writing blobs |
| IOPS/queue depth | Pressure on the storage backend |
| Error/timeout rate | Read/write errors, throttling, unavailability |
| Compaction/cleanup status | What state are cleanup and reclaim tasks in? |

Monitor each blob store individually if Nexus has multiple stores. System-wide aggregates can mask one nearly full store while another remains mostly empty.

### 5.1. Capacity percentage and headroom

Calculate fill level:

```text
capacity_used_percent = used_bytes / total_capacity_bytes * 100
headroom_bytes = total_capacity_bytes - used_bytes
```

Use actual writable capacity after subtracting reserved/system overhead, not just nominal volume size. If the backend is object storage, monitor quotas, request throttling, lifecycle policies, and cost; if block/filesystem storage, monitor free space, inodes, latency, and I/O saturation.

### 5.2. Growth rate and forecasting

Measure growth over a stable window:

```text
daily_growth = (used_bytes_today - used_bytes_7_days_ago) / 7
estimated_days_to_full = headroom_bytes / daily_growth
```

This formula is only a linear estimate; release cadence, retention, and cleanup can cause non-linear growth. Forecasts should include 30/60/90-day baselines, peak release seasons, and abnormal growth scenarios.

Example: if a blob store has 1.2 TB of headroom and grows at an average of 40 GB/day, rough division gives about 30 days until full. This is not an SLA; set action thresholds well before only a few days remain.

### 5.3. Analyzing capacity growth

Combine:
- Which repositories generate the most bytes?
- Which formats grow fastest: Docker layers, Maven releases, npm packages, Raw bundles?
- Is growth from valid releases, proxy cache, or temporary CI artifacts?
- Are cleanup policies running and selecting the right candidates?
- Does the blob store reclaim/compact after cleanup?
- Are duplicate packages/layers deduplicated by the backend?
- Are repeated uploads or retries creating multiple versions?

Do not conclude cleanup is broken just because filesystem usage does not drop immediately. Metadata/content cleanup and blob store compaction can be separate steps depending on backend/version.

## 6. Monitoring Blob Store Latency

The blob store is where artifact content is read and written. Even with a healthy database, download requests can still be slow if the storage backend has high latency, deep I/O queues, network bottlenecks, or throttling.

Signals to monitor:
- Blob read latency p50/p95/p99.
- Blob write latency p50/p95/p99.
- Read/write throughput.
- Operation errors/timeouts/retries.
- IOPS, queue depth, and saturation.
- Object storage request latency/throttling if using object storage.
- Filesystem latency, free space, and inodes if using local storage.
- Network RTT/throughput to the storage backend.

Not every Nexus version exposes per-blob latency metrics. You may need to combine Nexus logs/request times with storage backend telemetry or synthetic download/upload probes.

### 6.1. Separate baselines for reads and writes

The read path is typically affected by many concurrent client pulls and caching. The write path typically spikes during CI publish hours or Docker pushes. Measure reads and writes separately to identify:
- Slow downloads with normal uploads: check read backend, caches, network egress.
- Slow uploads with normal downloads: check write latency, quotas, backend throttling, and request bodies.
- Both slow: check storage saturation, host/network, or backend outage.
- Only one repository/format slow: check workload, connectors, and blob mappings.

### 6.2. Synthetic checks

You can use a dedicated test repository with a small, fixed artifact:
1. Upload a payload with a known checksum using a restricted service account.
2. Measure PUT duration and HTTP status.
3. Download it back from the consumer endpoint.
4. Compute and verify the checksum.
5. Repeat on a low-frequency schedule.
6. Clean up probe artifacts via a dedicated policy.

Synthetic probes must avoid writing to release repositories and must not generate significant load. Use dedicated read/write credentials, restrict paths, and keep secrets out of probe logs.

## 7. Request Latency and User Impact

Database/blob store metrics only matter when tied to user-facing latency. Monitor request rate, response codes, request duration percentiles, payload size, endpoint/operation, repository, and client type where supported by telemetry.

A basic dashboard:
- Request rate per minute.
- p50/p95/p99 duration.
- 4xx/5xx rates.
- Upload/download throughput.
- Active connections and task backlog.
- Slow operations by repository/format.
- Proxy upstream latency if the repository fetches from a remote.

Do not label metrics with unbounded-cardinality values like raw paths, package versions, user IDs, or request IDs. Use bounded label sets such as format, operation, status class, and repository name; keep request IDs in logs/traces.

### 7.1. Proxy repositories depend on upstreams

Proxy repositories introduce remote requests and caching behavior. If only a proxy repository is slow:
- Compare local cache hits/misses if supported by metrics/logs.
- Compare upstream response latency and timeouts.
- Check DNS/network/TLS to the remote.
- Check connection pools and concurrent outbound requests.
- Distinguish initial fetches (cache miss) from subsequent cache serves.

Do not increase timeouts indefinitely when an upstream is slow; track error budgets and apply appropriate fallback policies.

## 8. JVM, Host, and Container Capacity

The database and blob store can come under pressure when the Nexus host/container lacks resources. Monitor:
- JVM heap used/committed/max and old generation.
- Garbage collection pauses/frequency.
- Process RSS and container memory limits/OOM events.
- CPU utilization/load and CPU throttling.
- Disk I/O, filesystem free space/inodes.
- Network throughput, retransmits, and socket errors.
- Thread/worker saturation if supported by telemetry.
- Container restarts, node health, and orchestration events.

High heap does not automatically mean a memory leak; observe post-GC trends and workload. Raising heap can reduce memory available for page cache/storage or cause host OOMs if total memory is insufficient.

When Nexus runs across multiple nodes, dashboards should group by node/instance to detect drift. A failing node can be hidden by cluster-wide averages.

## 9. Tasks, Queues, and Background Workloads

Nexus runs background tasks such as cleanup, repair/reconciliation, backup-related integrations, or repository maintenance depending on version/edition. Tasks can contend for DB connections, CPU, and blob store I/O with user requests.

Monitor:
- Task status, start/end times, and duration.
- Task failures/retries and error categories.
- Running/queued task counts if available.
- Cleanup candidate counts and items processed.
- Blob maintenance/compaction duration.
- Task overlaps with backups, migrations, and release hours.

Schedule heavy tasks outside peak hours when possible. Do not run multiple overlapping cleanup/repair/compaction tasks if documentation or system load forbids it. Before disabling a task long-term, assess the impact on storage/health and backup procedures.

## 10. Recommended Dashboard

An operational Nexus dashboard can be organized into four rows:

| Panel | Charts/metrics | Used to detect |
| --- | --- | --- |
| Service | Request rate, p95/p99, 5xx, throughput | User-facing degradation |
| Database | Connections, waiters, query latency, locks, free space | Metadata bottlenecks |
| Blob store | Used/free, growth, read/write latency, errors, IOPS | Storage capacity/performance |
| Runtime/tasks | Heap/GC/CPU/RSS, task duration/backlog, restarts | Host saturation/background contention |

Drill-down dashboards by repository/format/node help isolate issues. Overview dashboards should share a synchronized timeline with annotations for deployments, cleanups, backups, storage migrations, Nexus upgrades, and certificate rotations.

### 10.1. Baselines and percentiles

Capture baselines during off-peak hours, peak hours, release days, and cleanup windows. Use p95/p99 to catch tail latency; averages can mask a subset of very slow requests. Compare the same day of the week if workloads are cyclical.

Measure all of:
- Nexus request duration.
- DB acquire/query/transaction latency.
- Blob read/write latency.
- Proxy upstream latency.
- Client-side pull/push duration.

This breakdown identifies where time is spent instead of looking only at total request duration.

## 11. Alerting and Operational SLOs

Alerts should reflect impact and trends rather than firing on brief fluctuations. Thresholds must be established from real baselines and capacity; the levels below are starting examples for discussion only.

| Alert | Illustrative condition | Severity |
| --- | --- | --- |
| Blob store capacity warning | Used over 75% or projected days-to-full below threshold | Warning |
| Blob store critical | Used over 90% or insufficient headroom for releases | Critical |
| Database connection saturation | Sustained pool waiters/timeouts | Critical |
| Database latency | p95 above baseline across multiple windows | Warning/Critical by user impact |
| Blob write failures | Continuous rise in write errors/timeouts | Critical |
| Blob read latency | p95/p99 above SLO, failing/slow downloads | Warning/Critical |
| Nexus request errors | 5xx rate exceeds error budget | Critical |
| Backup stale/failure | No successful backup within RPO | Critical |
| Cleanup/compaction failure | Task failures or prolonged backlog | Warning/Critical by capacity |

### 11.1. Prometheus-style rule example

The metric names below are illustrative placeholders. Replace them with real metrics exposed by your exporter/Nexus/DB/storage; do not copy verbatim if those metrics do not exist.

```yaml
groups:
  - name: nexus-capacity
    rules:
      - alert: NexusBlobStoreCapacityHigh
        expr: nexus_blobstore_used_bytes / nexus_blobstore_capacity_bytes > 0.85
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Nexus blob store capacity is high"
          description: "Check growth rate, cleanup candidates and storage headroom."

      - alert: NexusDatabaseConnectionsSaturated
        expr: nexus_db_pool_waiters > 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Nexus database connection pool is saturated"
          description: "Check query latency, locks and database availability."
```

Rules also need handling for division by zero, missing metrics, and grouping by instance/store. Alerting on missing metrics is equally important: a downed exporter must not be interpreted as zero capacity usage.

### 11.2. SLOs

SLOs can be defined for:
- Read request success rate.
- Publish/write success rate.
- p95/p99 latency per operation.
- Repository endpoint availability.
- Backup freshness and verified restorability.

Separate download SLOs from upload SLOs if workloads and priorities differ. Choose measurement windows and error budgets matching internal SLAs; do not treat example thresholds in this lesson as service commitments.

## 12. Correlation and Root Cause Analysis

Example symptom chain:
1. CI Docker image publishing spikes suddenly.
2. Blob write latency and storage queue depth increase.
3. Nexus request p99 rises and uploads time out.
4. CI retries further amplify write load.
5. Database connection waiters increase as metadata commits wait.
6. Host network/storage saturation appears.

Do not fix this by increasing timeouts across all clients. Reduce retry amplification, inspect storage capacity/throughput, and throttle concurrency based on evidence.

Common correlation patterns:

| Symptom | Investigation direction |
| --- | --- |
| High DB waits, normal blob latency | DB queries/locks/connection pool |
| Slow blob reads, healthy DB | Storage reads, network egress, backend throttling |
| Blob write and DB latency rising together | Storage saturation, metadata transactions, workload spike |
| Nexus p99 rising while DB/blob normal | JVM/GC, proxy, thread saturation, upstream |
| Proxy formats slow, hosted normal | Remote upstream, cache misses, DNS/TLS |
| One node slow, others normal | Node resource/config/network drift |
| Rapid disk growth, stable requests | Retention/cleanup, release cadence, duplicate uploads |
| Cleanup succeeds, free space unchanged | Blob store maintenance/compaction, shared data |

Use synchronized timestamps across Nexus, DB, proxies, and storage. Clock skew can lead correlation to wrong conclusions.

## 13. Capacity Planning

Capacity planning is more than predicting disk usage. Evaluate simultaneously:
- Artifact ingest bytes/day by format.
- Retention windows and cleanup ratios.
- Blob deduplication/compression if supported by the backend.
- Database metadata growth.
- Backup/snapshot overhead.
- Peak concurrent downloads/uploads.
- Peak storage IOPS, throughput, and latency.
- Network egress and object storage request quotas.
- Replication/HA headroom if in the architecture.

Forecast at minimum across scenarios:
- Baseline: current growth and active retention.
- Growth: more teams/repositories/builds.
- Peak: large releases, multi-layer images, or retry-heavy incidents.
- Recovery: temporary space needed during restores/compactions/migrations.

Configure alerts on projected exhaustion instead of waiting for 100% filesystem usage. Maintain enough headroom for Nexus to handle metadata, logs, temp files, and backups/maintenance per architecture.

### 13.1. Capacity by repository format

Maven/npm often produce many small components/versions/assets; Docker produces large, potentially shared blobs/layers; Raw stores large team-managed files and paths. Track both object counts and bytes. One million small assets can create different metadata/index pressure than a handful of large images.

## 14. Symptom-Based Troubleshooting

| Symptom | Possible causes | What to check |
| --- | --- | --- |
| Nexus browse/API slow across multiple repositories | DB connections/queries/locks | Pool, query latency, waits, DB health |
| Large artifact downloads slow | Blob reads, network egress, or proxy | Read latency, throughput, queues, client path |
| Docker/npm uploads time out | Blob writes, quotas, body size, concurrent CI | Write latency, backend errors, proxy limits |
| 5xx rising while cleanup runs | Task competing for DB/storage | Task timeline, DB waits, I/O latency |
| Blob store nearly full | High ingest, retention not running, compaction pending | Growth, policy candidates, maintenance status |
| Free disk unchanged after cleanup | Blob maintenance incomplete | Blob store type/version, compaction task |
| Database pool timeouts | DB unavailable, slow queries, or pool sizing | Connections, locks, DB CPU/storage |
| p99 rising while average stable | Tail latency on one operation/node | Percentiles per endpoint/node/repository |
| Only proxy repositories slow | Remote upstream/cache misses | Upstream latency, DNS, TLS, network |
| Backup succeeds but restore fails | Unsynchronized metadata/blob backup or untested | Restore runbook, consistency, version compatibility |
| One node has high RSS/GC | Workload skew, memory pressure, config drift | Per-node JVM/host metrics |
| Metrics disappear | Exporter/permission/endpoint/config change | Scrape health and version support |

### 14.1. Database latency runbook

1. Identify timestamp, operation, repository, and redacted request ID.
2. Check p95/p99 request latency per instance.
3. Check DB connection usage, waiters, and timeouts.
4. Check query latency, locks/waits, and DB health via supported tools.
5. Cross-check running tasks and deployment/config changes.
6. Check DB CPU, memory, storage, and network.
7. Identify load-generating queries/workloads with DBA/vendor tooling.
8. Do not arbitrarily modify schemas/indexes or kill sessions.
9. Apply mitigation per approved runbook.
10. Verify request latency and DB waits return to baseline.

### 14.2. Blob capacity/latency runbook

1. Identify which blob store is affected.
2. Check used/free bytes, growth rate, and projected days-to-full.
3. Check read/write latency, throughput, IOPS, queue depth, errors, and throttling.
4. Cross-check repositories/formats generating load at that time.
5. Check cleanup policy/task results and candidate counts.
6. Check compaction/maintenance status per blob store backend/version.
7. Check deployment inventory and retention holds before deleting more data.
8. Expand capacity or throttle ingest per change process if headroom is low.
9. Test upload/download checksums using a probe artifact.
10. Record the incident, root cause, and capacity actions.

## 15. Practice Scenarios

**Scenario A.** Both Nexus UI and REST API are slow, while blob read/write latency is normal.

**Answer:** Check database connection pool, query latency, locks/waits, and transactions; correlate with background tasks and JVM. There is no evidence yet that the blob store is the bottleneck.

**Scenario B.** Small JAR downloads are fast, while large Docker image pulls are slow.

**Answer:** Compare read throughput, blob latency, queue depth, and network egress; examine image layers, concurrency, and backend throttling. Inspect the client/proxy download path.

**Scenario C.** A blob store reaches 88% utilization and grows by 50 GB/day.

**Answer:** Forecast days-to-full, check release cadence, format growth, cleanup candidates, and headroom. Plan capacity before reaching critical levels; do not delete releases merely to lower percentages.

**Scenario D.** Cleanup task succeeds, yet volume free space barely increases.

**Answer:** Verify deleted cleanup items and check separate blob store compaction/maintenance. Do not delete blobs directly.

**Scenario E.** CI retries continuously as publishes time out.

**Answer:** Inspect write latency, backend errors, and proxy timeouts. Throttle concurrency/backoff; avoid retry storms that further overload storage/DB.

**Scenario F.** Pool waiters increase whenever cleanup runs.

**Answer:** Correlate task duration with DB queries/locks, connection pools, and storage. Adjust schedules/concurrency or resources after identifying the bottleneck; do not simply raise pool max.

**Scenario G.** DB backup is green, yet blob store restore lacks artifacts.

**Answer:** Backups must cover both metadata and blob content via a Nexus-consistent procedure. Verify snapshot timing, backup chains, and restore tests; record actual RPO/RTO.

## 16. Observability Acceptance Checklist

- [ ] Architecture diagram covers Nexus, proxies, database, and blob stores.
- [ ] Verified version/edition and supported metric sources.
- [ ] Dashboards exist for DB availability, connection pool, query latency, locks/waits, and storage.
- [ ] Dashboards exist for blob used/free, growth, read/write latency, throughput, and errors.
- [ ] Request p50/p95/p99, 4xx/5xx, and throughput are monitored.
- [ ] Host/container CPU, memory, GC, disk, network, and node-level views are available.
- [ ] Cleanup/compaction/backup task statuses and durations are tracked.
- [ ] Synthetic upload/download probes exist with checksums and restricted credentials.
- [ ] Metric labels avoid high cardinality and contain no secrets/PII.
- [ ] Clocks are synchronized for accurate cross-system correlation.
- [ ] Capacity alerts rely on headroom/growth projections rather than waiting for full disks.
- [ ] DB pool, query/lock, and blob I/O alerts tie back to user impact.
- [ ] Runbooks exist for DB latency, blob latency/capacity, and accidental cleanup.
- [ ] Database and blob store backup/restore are tested together as one procedure.
- [ ] Capacity forecasts account for format, retention, and release cadence.
- [ ] Owners/on-call, escalation paths, and periodic dashboard reviews are established.

## 17. Conclusion

Effective Nexus monitoring requires combining database, blob store, application, proxy, and client perspectives. The database reflects metadata processing capability; the blob store reflects capacity to store and serve artifact bytes; request latency shows the end impact on developers and CI/CD. Observe connection pools, queries/locks, capacity and growth, blob read/write latency, task durations, and host capacity using metric/log sources supported by your version.

Use percentiles, baselines, and timestamp correlation to distinguish DB bottlenecks, storage saturation, slow upstreams, or JVM/host pressure. Configure alerts before headroom runs out, test synchronized metadata and blob backup/restore, and run cleanup/compaction per product guidance. When dashboards are paired with runbooks, owners, and capacity forecasts, operations teams can catch degradation early and resolve incidents while protecting artifact integrity.
