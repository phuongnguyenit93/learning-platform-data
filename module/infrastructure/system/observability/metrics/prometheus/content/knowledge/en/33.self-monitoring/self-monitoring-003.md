# Monitoring Head Series, Sample Append Rate, and TSDB Resources

## Lesson Objectives

A Prometheus instance that was steady at around 700,000 series in the Head suddenly spikes to 1.8 million; RSS memory climbs, samples appended per second also rise, the WAL bloats rapidly, and Grafana queries slow down. Yet on another system, Head series **barely increases**, while the sample append rate triples because the scrape interval was shortened. A third system keeps series and samples/s nearly constant, yet runs out of disk due to retention, WAL/`chunks_head`, and compaction.

These three scenarios require **three distinct observation groups and remediation paths**. You cannot look at a single `prometheus_tsdb_head_series` line or `up` indicator and conclude the TSDB is healthy.

This lesson belongs to the **Internal Monitoring** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module: operating Prometheus across its full lifecycle from scrape/discovery/relabeling, PromQL, recording/alerting rules, TSDB, and Grafana to performance and cardinality. The focus of this lesson is **self-monitoring Prometheus to identify ingest pressure, Head series count, churn rate, and whether enough RAM/CPU/disk remain to operate the TSDB early**.

After this lesson, you will be able to:

1. Accurately describe the pipeline **target scrape → relabeling → TSDB Head → WAL/chunks_head → persistent blocks → retention/compaction**.
2. Explain what Head series are and why this number **does not equal** active application series, metric name count, target count, or all historical series.
3. Read `prometheus_tsdb_head_series`, `prometheus_tsdb_head_chunks`, `prometheus_tsdb_head_series_created_total`, and `prometheus_tsdb_head_series_removed_total` to observe cardinality, churn, and GC/compaction.
4. Calculate ingest rate in `samples/s` using `rate(prometheus_tsdb_head_samples_appended_total[5m])`, handle the `type` label in newer Prometheus versions, and understand measurement limits.
5. Distinguish sample counts that are **exposed**, **scraped**, **post-metric-relabeling**, **successfully appended**, **sent by remote write**, and **queried**.
6. Use `/api/v1/status/tsdb`, `promtool tsdb analyze` (in authorized environments), and PromQL to identify metric families, label names, and label pairs driving cardinality.
7. Monitor Head chunks, WAL, blocks, compaction, and retention policies without mistaking blocks-only size for the entire disk footprint.
8. Analyze RSS/Go heap, CPU cores, filesystem/PVC available bytes, disk I/O, and query/rule contention alongside Head metrics.
9. Estimate disk capacity from ingestion rate × retention × bytes/sample, knowing formula limits and headroom for WAL/compaction.
10. Design Grafana dashboards, recording rules, and alerting rules **without false alarms** during Prometheus restarts, vanishing targets, or periodic retention cleanups.
11. Execute runbooks when Head series spike abnormally, sample throughput surges, WAL replay drags on, compaction fails, or PVC nears capacity.
12. Complete labs, production checklists, and exercises with worked solutions.

> **Scope, versions, and safety:** Metric names in this lesson reflect common Prometheus server TSDB metrics and may rename/add labels or be absent depending on version, configuration, and **Prometheus Agent mode**. Newer Prometheus releases also support configuring retention in `storage.tsdb.retention` inside the YAML file; equivalent CLI flags are marked deprecated in recent docs. Before applying, check `prometheus --version`, `/metrics`, `/api/v1/status/flags`, `/api/v1/status/config`, and documentation for your exact version. Never delete WAL/blocks, alter retention, or enable admin APIs in production solely to complete hands-on exercises.

## 1. Three-Dimensional Thinking: Series, Samples/s, and Resources

### 1.1. Three Non-Interchangeable Axes

| Axis | Question | Primary metric |
|---|---|---|
| **Head cardinality** | How many series currently belong to the TSDB Head? | `prometheus_tsdb_head_series` |
| **Ingestion throughput** | How many samples per second is the TSDB appending? | `sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))` |
| **Resource pressure** | Can RAM, CPU, disk, WAL/chunks, and compaction sustain the load? | `process_resident_memory_bytes`, filesystem/PVC metrics, `prometheus_tsdb_storage_blocks_bytes`, and failure metrics |

High Head series increases metadata/index/chunk overhead; high samples/s drives CPU, WAL/SSD I/O, and retention footprint; retention/disk capacity can exhaust even when neither of the first two axes rises.

### 1.2. Two Contrasting Patterns

**Pattern A — rising series, modest rise in samples/s:**

```text
Scrape every 60s:
  100,000 series → 500,000 series
  samples/s ≈ 1,667 → 8,333, if all remain active.

Yet if many new series are very short-lived:
  Head series can still climb rapidly,
  while samples/s does not rise proportionally.
```

**Pattern B — steady series, rising samples/s:**

```text
100,000 active series:
  scrape interval 30s → 10s
  samples/s ≈ 3,333 → 10,000.

Head series ≈ unchanged, yet WAL, CPU, and data generation rate climb.
```

Both calculations are **ideal estimates** assuming the exact same series appear on every scrape, with no scrape errors, metric relabeling, recording rules, stale markers, or other ingest sources.

### 1.3. Diagram of Measurement Points

```mermaid
flowchart LR
  T["Applications / exporters"] --> S["HTTP Scrape"]
  S --> R["Target + metric relabeling"]
  R --> A["TSDB Appender"]
  A --> H["Head: series + chunks"]
  A --> W["WAL / WBL (if applicable)"]
  H --> C["Block compaction"]
  W --> C
  C --> B[("Persistent TSDB blocks")]
  B --> Q["PromQL / Grafana"]
  H --> Q
  A --> X["Remote write pipeline (if enabled)"]
  M["Recording rules + OTLP/remote ingest"] --> A
```

This is a conceptual diagram, not a simple synchronous timeline: TSDB writes WAL for recovery, Head holds recent data with chunks memory-mapped; compaction produces blocks and cleans up conditionally. Remote write uses its own WAL/queue path and does not reflect samples rejected prior to append.

### 1.4. "One Metric" Is Not "One Series"

```text
http_requests_total{job="api",instance="a",method="GET",status="200"}
http_requests_total{job="api",instance="a",method="GET",status="500"}
http_requests_total{job="api",instance="b",method="GET",status="200"}
```

With the **same metric name**, there are **three series** due to distinct label sets. Classic histograms also have `_bucket{le="..."}`, `_sum`, and `_count`, creating many series per dimension combination. Learners must distinguish:

- Number of **metric names** (families).
- Number of **label names/label values**.
- Number of **unique series** (metric name + full label set).
- Number of **samples** per series over time.
- Number of **chunks** used to store samples.

### 1.5. Do Not Assume "Head Series Up" Means "CPU Always Scales Proportionally"

Actual cost also depends on:

- Write frequency and sample type (float vs native histogram).
- Metadata/label set bytes, index/postings, and chunk encodings.
- Churn: creating new series and then stopping updates.
- WAL compression, fsync, and disk throughput.
- Head compaction, mmap, and garbage collection.
- Query fan-out, regex matchers, recording/alerting rules.
- Go GC, allocator, caches, and kernel page cache.

Inspect **series + samples/s + churn + RAM + CPU + disk** together before making changes.

## 2. TSDB Head, WAL, and Blocks: Why the Same Series Count Has Different Costs

### 2.1. Head Is the Currently Ingested Portion of Data

Prometheus local TSDB typically writes new samples into the **Head** before they become persistent blocks. Head includes series metadata/index and chunk data that can reside in memory or be memory-mapped inside `chunks_head`. WAL enables recovery of data not yet persisted to blocks after a restart/crash.

This explains why:

- Head series correlates strongly with RAM/metadata, yet **is not** a RAM byte count.
- `chunks_head` consumes **disk**, despite having "head" in its name.
- WAL can grow with ingest rate before checkpointing/truncation.
- Older TSDB blocks remain on disk even when series are no longer in the Head.

### 2.2. A Typical Data Directory Layout

```text
/prometheus/
├── wal/
│   ├── 000000123
│   ├── 000000124
│   └── checkpoint.00000012/
├── chunks_head/
│   ├── 000001
│   └── 000002
├── 01H.../                 # block ULID
│   ├── meta.json
│   ├── index
│   ├── chunks/
│   │   └── 000001
│   └── tombstones
└── 01J.../                 # another block
```

Not every Prometheus version/mode has these exact directories or file counts. There may also be `wbl` for out-of-order blocks, snapshot/tmp, and other metadata. **Never manually delete or rename** TSDB contents while the process is running.

### 2.3. Blocks and Compaction Do Not Run Per Sample

Per Prometheus Storage documentation, new data is normally written into **roughly two-hour blocks**; background compaction merges blocks into longer spans. During compaction, **old and new blocks can coexist** during the transition, causing temporary spikes in disk usage.

Retention does not delete individual samples the instant their age expires:

- With time retention, **an entire block must be old enough** before deletion.
- With size retention, Prometheus removes **oldest blocks** based on the threshold.
- WAL/`chunks_head` and compaction peaks can exceed a blocks-only retention threshold.
- Cleanup is a background operation with latency and temporary high-water usage.

### 2.4. What Role Does the WAL Play?

The Write-Ahead Log stores records needed to recover Head data on crash/restart. Storage documentation describes WAL segments of **128 MiB by default**, keeping at least several segments and checkpointing/truncating across the Head lifecycle. WAL uses more disk than compressed blocks in many workloads due to its format and different retention window.

Consequences:

- WAL growth **does not mean** retention is misconfigured.
- Long WAL replay can slow Prometheus startup after an outage.
- WAL corruption can lose some recent data and requires investigation and backup per runbook.
- Never delete `wal` to "free disk immediately" while Prometheus is running: this risks data loss and corruption.

### 2.5. Associated Resources

| Component | Primary resource | Monitoring |
|---|---|---|
| Head series metadata | RAM/Go heap, GC, CPU | Head series + RSS/heap |
| Head chunks | Memory-map + `chunks_head` disk | `prometheus_tsdb_head_chunks`, `prometheus_tsdb_head_chunks_storage_size_bytes` |
| WAL/checkpoint | Disk space, write/fsync I/O, restart replay | Disk/PVC usage, WAL errors/replay duration |
| Compressed blocks | Disk, index IO | `prometheus_tsdb_storage_blocks_bytes`, loaded blocks |
| Compaction | CPU, temporary disk space, read/write IO | `prometheus_tsdb_compactions_failed_total`, duration |
| Query/recording | CPU, RAM/heap, temp buffers, disk reads | Query/rule self-metrics |

### 2.6. Agent Mode Differs from TSDB Server Mode

Prometheus **Agent mode** optimizes for scraping and remote-write and uses different storage/WAL behavior than a local queryable TSDB server. Several `prometheus_tsdb_head_*` or TSDB block metrics may be **absent**. Do not alert on "Head series missing" on an Agent if that architecture lacks an equivalent queryable Head. Use version-appropriate Agent storage/remote-write/queue metrics and separate dashboards by mode.

## 3. Setting Up Prometheus Self-Scrape Properly and Safely

### 3.1. Single-Instance Local Self-Scrape

A Prometheus server is permitted to scrape its own HTTP `/metrics`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets:
          - '127.0.0.1:9090'
        labels:
          component: prometheus
```

This is an **illustrative config running in the same network namespace as the Prometheus process**. If Prometheus is in Kubernetes, Docker, or another Pod, `127.0.0.1:9090` could point to the wrong container/process; pick the target based on actual topology. Each Prometheus HA replica should have its own target identity rather than using a load-balanced Service to randomly "self-scrape" across the cluster.

### 3.2. Why Is Self-Scrape Important?

Without scraping Prometheus itself, you have no time-series history for `prometheus_tsdb_head_series`, `prometheus_tsdb_head_samples_appended_total`, or `prometheus_tsdb_compactions_failed_total` in the local TSDB or remote backend. When an incident hits, dashboards could be blank right when needed.

**Yet self-scrape is not immune to all failures**: when Prometheus itself is down or the TSDB is read-only/full, it may fail to ingest self-metrics. For production, you must have an **external observer** or another Prometheus/HA replica monitoring `/ready`/`/healthy`, query freshness, volumes, and logs.

### 3.3. Avoid Confusing `up=1` with TSDB Health

```promql
up{job="prometheus-self"}
```

proves the most recent HTTP scrape of the endpoint succeeded; it **does not** guarantee:

- TSDB append is still accepting all samples from other jobs.
- Compaction is succeeding without errors.
- Disk still has enough space for the WAL.
- Query latency meets targets.
- Remote write continues succeeding.

A Prometheus instance can return 200 on `/metrics` while still experiencing disk pressure, queue backlog, or ingest errors.

### 3.4. Do Not Mix Self-Scrapes of Two HA Replicas

Example HA pair:

```text
prometheus-a:9090 → metrics of process A
prometheus-b:9090 → metrics of process B
```

If using `prometheus-metrics.service:9090` load-balanced across A and B, a single time series `prometheus_tsdb_head_series{instance="prometheus-metrics.service:9090"}` can alternate between values from both processes, causing artificial jumps. Scrape **each instance explicitly**, with appropriate `cluster`/`replica`/`pod` labels and an intentional label schema.

### 3.5. Securing the Self-Metrics Endpoint

Prometheus `/metrics` can expose configuration, hostnames, queues/backends, tenants/labels, and internal activity. Never open `--web.listen-address=0.0.0.0:9090` to the unauthenticated Internet just for Grafana access. Use NetworkPolicy/firewall, reverse proxy/TLS, auth, and appropriate query permissions. Never embed tokens inside labels.

### 3.6. Verifying Self-Scrape After Configuration

```bash
prometheus --version
promtool check config /etc/prometheus/prometheus.yml

# Run only where authorized for HTTP read access to Prometheus.
curl -fsS 'http://127.0.0.1:9090/metrics'
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=prometheus_tsdb_head_series'
```

`promtool check config` only checks config syntax; it does not prove the TSDB Head metric has been self-scraped into a populated series. Check Prometheus Targets, error text, and current metric samples.

### 3.7. Supplementary Observation Sources

| Source | What else does it show? |
|---|---|
| Prometheus `/metrics` | TSDB, scrape, query, rule, and runtime |
| `/api/v1/status/tsdb` | Cardinality/head series and label breakdown |
| `/api/v1/targets` | Per-target last scrape duration/errors/scrape URL |
| `/api/v1/status/config`/`flags` | Effective config, retention, feature flags |
| Node exporter | Filesystem free bytes, disk IO/latency, CPU |
| Kubernetes kubelet volume metrics | PVC available/used/capacity when exported |
| Container/`kube-state-metrics` | Memory limits/restarts/PVC inventory |
| Process/Go metrics | RSS/heap/CPU, GC pressure |
| Logs | WAL replay, compaction, out-of-order/corruption, disk failures |

Never let a single Prometheus self-scrape be the **sole observation point** for an outage that causes that same instance to disappear.

## 4. `prometheus_tsdb_head_series`: What It Measures and What It Does Not

### 4.1. Exact Definition

```promql
prometheus_tsdb_head_series{job="prometheus-self"}
```

This is a **Gauge**: the number of series currently existing in the **TSDB Head** of one Prometheus process at measurement time. It is not a Counter and does not take `rate`. Head has its own lifecycle tied to ingest/GC/compaction; a new series is created the first time a new label set enters the Head and may remain for a while even after the exporter stops emitting samples.

### 4.2. Do Not Interpret "Head Series" as "Active at This Exact Second"

Example:

```text
10:00 exporter creates series {pod="api-a",request_id="req-001"}
10:00 exporter never emits another sample for that series
10:01 instant query on the application metric may no longer select this series
10:20 series may still sit in the TSDB Head until GC/compaction
```

Therefore:

- Head series can be **higher** than the number of series actively updated in a short window.
- A target going `DOWN` does not immediately remove all of its series from the Head.
- `prometheus_tsdb_head_series` can drop periodically during Head compaction/GC, which does not mean the high-cardinality root cause was fixed.
- Use query time ranges and ingest/churn context before drawing conclusions.

### 4.3. Head Series Differs from Retention History

```text
TSDB Head:    series IDs in the currently ingested/managed data window
TSDB blocks:  historical series stored across many ULID blocks
```

A series no longer in the Head may **still have historical samples** on disk within retention. Thus, do not use `prometheus_tsdb_head_series` to infer "total series stored over 30 days" or "series no longer queryable".

### 4.4. Head Series Differs from Target Count

One Node Exporter target can emit hundreds to thousands of series; one `kube-state-metrics` target can emit vastly more depending on resource counts and labels. Target count is only the number of HTTP scrape endpoints, **not directly representative of cardinality**.

```promql
count(up{job=~".+"})
```

This counts matching `up` series, typically close to discovered targets currently producing samples, **not** Head series. It is also subject to staleness/lookback if a target vanishes.

### 4.5. Head Series per Replica

```promql
prometheus_tsdb_head_series{job="prometheus-self",instance="prometheus-a:9090"}
```

In a Prometheus HA pair, A and B can have slightly different Head series counts due to scrape timing, target discovery, and GC; they do not have to match second-for-second. Still, if A has 1.2M and B has 0.3M for hours with identical config/targets, that is a reason to investigate drift.

Do not compute:

```promql
sum(prometheus_tsdb_head_series)
```

and call it **cluster-wide unique series**, because two HA replicas ingest the same logical data; the sum is **series slots across Prometheus processes**, not global distinct series after deduplication.

### 4.6. Normal Fluctuations in Head Series

Normally, Head series climbs gradually as more label sets are written, then drops during compaction/GC. When a dashboard shows a regular "sawtooth" pattern matching block cycles, distinguish it from **uncontrolled growth**:

- **Repeated sawtooth, stable baseline:** likely normal Head lifecycle.
- **Baseline/median rising daily:** likely target/series growth.
- **Rapid surge alongside `series_created/s` and memory:** suspect label cardinality/churn.
- **Sharp drop coinciding with target discovery failure:** do not treat as an improvement, as data may be lost.

### 4.7. Basic Queries

```promql
# Current series in Head:
prometheus_tsdb_head_series

# Maximum value per replica over 24 hours:
max_over_time(prometheus_tsdb_head_series[24h])

# 1-hour average to smooth Head lifecycle noise:
avg_over_time(prometheus_tsdb_head_series[1h])

# Absolute variation over 1 hour (measured over samples in window):
max_over_time(prometheus_tsdb_head_series[1h])
-
min_over_time(prometheus_tsdb_head_series[1h])

# Relative growth of the Gauge compared to 1h ago, guarding zero:
prometheus_tsdb_head_series
/
clamp_min(prometheus_tsdb_head_series offset 1h, 1)
```

The final query returns a **ratio** based on matching labels per replica, not automatically a percentage; multiply by 100 for %. If Prometheus restarted and the self-metric label set changed, vector matching may return empty. Offset values may not exist for a brand-new instance.

### 4.8. Do Not Use `rate` Directly on Head Series

```promql
# DO NOT use this to measure series created/s:
rate(prometheus_tsdb_head_series[5m])
```

`rate` is designed for Counters with reset correction; Head series is a Gauge that can legitimately decrease during GC. To measure the **series creation** rate, use the Counter `prometheus_tsdb_head_series_created_total`.

### 4.9. Native Histograms Change the Cost Model

Newer Prometheus releases can expose:

```promql
prometheus_tsdb_head_native_histogram_series
prometheus_tsdb_head_native_histogram_buckets
```

These two extra gauges, when supported by the version, help analyze pressure from native histograms. A single native histogram sample can hold many bucket entries, so **the same number of series** does not necessarily mean the same bytes/CPU as float series. Do not use `Head series` alone to compare two workloads with different metric types.

### 4.10. What If the Metric Is Missing?

If `prometheus_tsdb_head_series` is absent on an expected Prometheus:

1. Check server vs Agent mode.
2. Check `/metrics` directly to see if the metric exists.
3. Check self-scrape URL, target `up`, and metric relabeling.
4. Check Prometheus version and metric name.
5. Check whether the Grafana datasource points to the right self-scraping server/tenant.

Never write a recording rule fabricating Head series from `count(up)` and treat them as equivalent.

## 5. Series Creation/Removal Rate and the Churn Problem

### 5.1. Two Essential Counters

```promql
prometheus_tsdb_head_series_created_total
prometheus_tsdb_head_series_removed_total
```

- `created_total`: cumulative count of **series created in Head**.
- `removed_total`: cumulative count of **series removed from Head**.

These are **Counters since process startup**, resetting on restart. They differ from `prometheus_tsdb_head_series`, which is a gauge of currently present series.

### 5.2. New Series Creation Rate per Second

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
```

If this outputs `250`, then over the 5m window new Head series were created at an average rate of roughly **250 series/s** (subject to PromQL extrapolation and reset handling). This signals cardinality churn, though it does not identify which source job caused it.

### 5.3. Series Removal Rate

```promql
rate(prometheus_tsdb_head_series_removed_total[15m])
```

`removed_total` can jump in bursts during Head GC/compaction. Do not interpret a jump in this Counter as meaning the application just deleted every series.

### 5.4. Why `created-rate - removed-rate` Does Not Always Match Head Changes

In ideal terms, current series count reflects creations minus removals. However, in PromQL:

- Counters reset on restart.
- `rate` extrapolates across window boundaries and scrape timing.
- GC removals can cluster at the end of a window.
- Series/chunks are recreated as the Head lifecycle progresses.
- Samples at the start/end of a query may fall at different actual timestamps.

Therefore, do not demand that:

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
-
rate(prometheus_tsdb_head_series_removed_total[5m])
```

equal the **exact derivative** of `prometheus_tsdb_head_series` on a dashboard. Use it as a **symptom/estimate of net churn**, not an exact per-sample verification identity.

### 5.5. Detecting Short-Lived Series Created Rapidly Then Vanishing

For instance, an application attaches a `request_id` label:

```text
GET /api?request_id=a → new label set
GET /api?request_id=b → new label set
GET /api?request_id=c → new label set
...
```

`Head series_created_total` climbs rapidly even if requests/s barely changes. Such short-lived series consume metadata, WAL, and GC overhead. `prometheus_tsdb_head_series` can climb in steps/cycles while a single `http_requests_total` family accumulates huge numbers of label-value combinations.

### 5.6. Cardinality vs Churn Diagnosis

| Symptom | Most likely explanation |
|---|---|
| Head series steadily high; created-rate low | Large baseline cardinality with low churn |
| Head series rising steadily; created-rate rising | Growing target/metric dimensions or churn |
| Head series sawtoothing; created-rate high, removed-rate high in bursts | Short-lived series, Head GC |
| Head series flat; sample append-rate rising | Higher scrape frequency / samples per series |
| Head series rising, sample append-rate dropping | Many stale/short-lived series or ingest slowdown |

### 5.7. Relative Churn Index

Example:

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
/
clamp_min(prometheus_tsdb_head_series, 1)
```

The unit is **series created per second per existing Head series** (1/s). This is a **self-defined practical indicator**, not a standard churn ratio published by Prometheus. Use it to compare trends on the **same instance** over time; do not compare directly across systems with different GC/scrape profiles without normalization.

### 5.8. Tracking Churn Longer Than One Head Cycle

```promql
increase(prometheus_tsdb_head_series_created_total[6h])

increase(prometheus_tsdb_head_series_removed_total[6h])
```

Series creation/removal over 6h is easier to spot than 5m bursts; however, Counter resets can make `increase` slightly inexact due to extrapolation, and queries lacking sufficient history will be unreliable. In production, inspect **5m, 1h, and 24h** together.

### 5.9. Why High Churn Hurts Even If Average Head Series Is Low

Every new label-set identifier requires writing series metadata/index/WAL; old series do not vanish instantly; if many labels have long/unbounded values, memory overhead/GC and remote backend index churn remain large. When an app emits a new `request_id` every scrape, raising `retention.size` does not fix the root cause.

### 5.10. Where to Find the Source of Series Creation?

The Head-created Counter only has a **TSDB-instance-wide** view; it does not carry a `source_job` label because one Head ingests from many sources. To find the culprit:

1. Check when the change began and list recent deployments/new scrape jobs.
2. Query `/api/v1/status/tsdb` for top metric names and label pairs.
3. Check `scrape_samples_post_metric_relabeling` by job/instance.
4. Inspect exporter/raw `/metrics`, labels, and metric relabeling.
5. With proper authorization, run `promtool tsdb analyze` on valid data/snapshots.
6. Cross-check new jobs, recording rules, and OTLP/remote-write ingest sources.

Do not blame all series growth on one exporter just because it has many targets; locate the specific **metric families, labels, and timeline**.

## 6. Sample Append Rate into TSDB: The Most Important Metric

### 6.1. Counter `prometheus_tsdb_head_samples_appended_total`

```promql
prometheus_tsdb_head_samples_appended_total
```

This metric records **sample appends into the Head**. In many recent versions, it is a **Counter vector with a `type` label** distinguishing float/histogram sample types. Therefore, do not write queries assuming a single time series.

### 6.2. Total Sample Append Rate per Prometheus

```promql
sum without (type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
```

If self-metrics are scraped with proper `job/instance/cluster/replica` labels, `sum without(type)` preserves the remaining labels and sums all sample types per process. When the same Prometheus metric is scraped multiple times by different jobs, select the **right self-scrape source** first:

```promql
sum without (type) (
  rate(
    prometheus_tsdb_head_samples_appended_total{job="prometheus-self"}[5m]
  )
)
```

Note that `sum without(type)` keeps all labels other than `type`; **if the `replica` label identifies HA peers, do not drop it** when you want per-process load. Older exporters/Prometheus versions may lack `type`; the expression remains valid depending on the actual label set.

### 6.3. Viewing by Sample Type

```promql
sum by (instance, type) (
  rate(
    prometheus_tsdb_head_samples_appended_total{job="prometheus-self"}[5m]
  )
)
```

If the metric has `type="float"` and `type="histogram"` (or other version-specific values), the chart shows which sample type's traffic grew. **One native histogram sample** can contain many buckets and be heavier than a float sample; total **samples/s** does not equal total **bytes/s**.

### 6.4. Why Not Use `rate(prometheus_tsdb_head_series[5m])`?

A series is an **entity identity**, while a sample is a **measurement record**. One series can receive 1 sample every 60 seconds or 1 sample every 1 second. Hence:

```text
100,000 series × 1 sample / 15s ≈ 6,667 samples/s
100,000 series × 1 sample / 60s ≈ 1,667 samples/s
```

Two systems with the exact same Head series count can differ fourfold in throughput. The append metric is a Counter measuring write operations, not a series-count gauge.

### 6.5. Appended Samples/s Is Not Automatically Bytes/s

If you measure `10,000 samples/s`:

- Compressed TSDB blocks may average ~1–2 B/sample in workloads described in storage docs, yet this is **not** WAL size or total system footprint.
- Histograms/native histograms and series metadata have different costs.
- WAL segments, checkpoints, label index, memory-mapped Head chunks, and transient compaction require significantly more space.
- Ingest pressure also depends on serialization/compression CPU and fsync.

Do not multiply `samples/s × 1.5 B` and call it **actual disk write I/O**.

### 6.6. `rate` vs `irate`

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])

irate(prometheus_tsdb_head_samples_appended_total[5m])
```

- `rate` uses the entire window, suitable for stable dashboards and alerting.
- `irate` uses only the last two samples, sensitive to spikes and jitter; suitable for exploration, less suited for multi-minute alerts.
- For process Counters, both require **at least two samples** and handle counter resets.

### 6.7. Viewing Ingestion Across Multiple Timescales

```promql
# 5-minute average rate:
sum without(type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)

# 1-hour average rate:
sum without(type) (
  rate(prometheus_tsdb_head_samples_appended_total[1h])
)

# Approximate total sample appends over 24 hours:
sum without(type) (
  increase(prometheus_tsdb_head_samples_appended_total[24h])
)
```

`increase` uses extrapolation; long-term sums can suffer from restarts/data gaps. Inspect rates per process alongside target count and scrape interval to explain fluctuations.

### 6.8. When `samples_appended_total` Resets

A Prometheus restart resets the Counter to 0. If a dashboard uses:

```promql
delta(prometheus_tsdb_head_samples_appended_total[5m])
```

instead of `rate`, it can show negative or bogus spikes because `delta` is for Gauges. Use `rate`/`increase` and check restart indicators (`process_start_time_seconds`) when discontinuities appear.

### 6.9. Does Append Rate Include Recording Rules?

Recording rules create new series appended to the TSDB, so they can contribute to `samples_appended_total`. Likewise, an enabled OTLP receiver or remote-write receiver can add ingest. Therefore:

```text
TSDB append throughput
  ≠ only scraped samples from exporters
  ≠ only outgoing remote_write samples
  ≠ number of results returned by PromQL queries
```

To analyze properly, identify **all sources** writing into the process's TSDB.

### 6.10. "Successful Append" Differs from "Ingestion Attempts"

When receivers encounter duplicate timestamps, out-of-order timestamps, or samples that are too old, some samples can be rejected/dropped and corresponding Counters increment. Thus `samples_appended_total` reflects samples actually written per current metric logic, **not all attempts** from exporters/receivers.

Cross-check with:

```promql
rate(prometheus_tsdb_duplicate_samples_total[5m])
rate(prometheus_tsdb_out_of_order_samples_total[5m])
rate(prometheus_tsdb_too_old_samples_total[5m])
```

These metrics may carry a `type` label or vary in availability by version. Do not assume lost ingest means the target wasn't scraped.

## 7. From `scrape_samples_*` to Actual Append Rate: Finding Load Sources

### 7.1. Each Layer Has a Different Sample Count

```text
Exporter exposed samples
        │
        ▼
HTTP scrape + sample limits / timestamp validation
        │
        ├─ scrape_samples_scraped                 (Gauge/scrape)
        ▼
metric_relabel_configs
        │
        ├─ scrape_samples_post_metric_relabeling (Gauge/scrape)
        ▼
TSDB Appender
        │
        ├─ prometheus_tsdb_head_samples_appended_total (Counter)
        └─ rejected/dropped sample counters
```

`scrape_samples_scraped` and `scrape_samples_post_metric_relabeling` are attached per target by Prometheus; they represent **samples from the most recent scrape** (Gauge), **not cumulative Counters**. Conversely, `prometheus_tsdb_head_samples_appended_total` is a Counter across the entire TSDB process.

### 7.2. Right and Wrong Queries

```promql
# RIGHT: samples in the latest scrape of a specific target:
scrape_samples_scraped{job="node"}

# RIGHT: samples remaining after metric relabeling:
scrape_samples_post_metric_relabeling{job="node"}

# WRONG if you want samples/s:
rate(scrape_samples_scraped{job="node"}[5m])

# RIGHT: TSDB append samples/second:
sum without (type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
```

`rate` must be used on Counters, never on per-scrape Gauges. To **estimate** samples/s from scrape gauges, you need the interval, scrape success ratio, relabeling, and target count—not simply taking `rate` of a gauge.

### 7.3. Example Estimate from Scrape Gauges

Suppose 200 targets in `job="node"` each emit 1,500 samples after relabeling every 30 seconds:

```text
200 × 1,500 / 30s = 10,000 samples/s
```

An **estimate expression assuming a uniform 30s interval**:

```promql
sum(
  scrape_samples_post_metric_relabeling{job="node"}
)
/ 30
```

This is **not an exact absolute rate** when targets time out, per-target intervals differ, or data is stale. If Prometheus has other ingest sources, it also **cannot** equal total `TSDB append/s`.

### 7.4. Failed Target Scrapes Affect Estimates

A target with `up=0` can have `scrape_samples_scraped=0` on a failed scrape or other scrape metadata depending on version. A target dropped from discovery can **disappear entirely**, lowering the target count and gauge sum.

Therefore:

```promql
sum by (job) (up)

count by (job) (up)
```

help show how many targets are UP and how many `up` series remain. However, `count(up)` does not know how many targets **ought to exist** if discovery fails. Combine with expected inventory/`kube-state-metrics` or external blackbox checks.

### 7.5. Impact of Metric Relabeling

An exporter emits 6,000 samples per scrape; `metric_relabel_configs` drops an unused 50%:

```text
scrape_samples_scraped                 ≈ 6,000
scrape_samples_post_metric_relabeling ≈ 3,000
TSDB sample append                    ≈ 3,000 per valid scrape
```

Yet do not conclude Head writes dropped by 50% if:

- Recording rules generate additional samples.
- OTLP/remote receiver sources still write.
- Self-scrape or internal scrape metadata contributes.
- Native histograms have different sample semantics.
- Rejected/duplicate/out-of-order samples change.

### 7.6. Querying Which Jobs Have the Most Samples per Scrape

```promql
topk(
  10,
  sum by (job) (
    scrape_samples_post_metric_relabeling
  )
)
```

The result is **total samples in the latest scrape across targets in each job**, not total samples/s. A 15s-interval job and a 60s-interval job with equal samples-per-scrape differ fourfold in sustained load.

### 7.7. Querying "Heavy" Targets

```promql
topk(
  20,
  scrape_samples_post_metric_relabeling
)
```

Inspect `job`, `instance`, `namespace`, `pod`, and `scrape_duration_seconds` for the top targets. A target returning many samples is not automatically harmful high-cardinality; compare against expected cardinality/volume and resource SLOs.

### 7.8. Investigating "Samples/s Rose Yet Targets Did Not"

Walk through a checklist:

1. Which `type` of `prometheus_tsdb_head_samples_appended_total` increased?
2. Did `count(up)` change? Did `sum(up)` change?
3. Did `scrape_samples_post_metric_relabeling` per target increase?
4. Was `scrape_interval` lowered from 30s to 10s?
5. Were recording rules added or scheduled more frequently?
6. Was an OTLP/remote-write receiver enabled or did a new push workload appear?
7. Is there remote write queue/backpressure while local append remains normal?

A common mistake is looking only at `Head series` and overlooking a **frequency** change.

### 7.9. Native Histograms and Sample Count Conversion

A native histogram is stored as a single histogram sample carrying multiple buckets, unlike a classic histogram made of dozens or hundreds of `_bucket` float series. Consequently:

- Samples/s after switching to native may **drop**.
- Data bytes/CPU do not necessarily drop at the same ratio.
- Head native histogram bucket entries still carry cost.
- Analyze `type`, Head native histogram gauges, and disk metrics together.

Never build a capacity model solely from event counts/histogram observations or `_bucket` counts.

### 7.10. Remote Write Is Not the Sole Mirror of Local Append

Remote write ships samples to a backend; depending on architecture, Prometheus can have queue backlog while local TSDB append runs smoothly. In many setups, `prometheus_remote_storage_*` metrics track shards, pending/failed samples, and sends; exact names/labels vary by version/config.

```text
Local TSDB append/s = workload entering local Head.
Remote write send/s = traffic from local WAL/queue to remote.
Receiver ingest/s   = traffic the receiver successfully accepted/stored.
```

These three numbers diverge during retries, backpressure, drops, HA deduplication, or backend rejections. Never treat a remote-write dashboard as complete TSDB self-monitoring.

## 8. Analyzing Cardinality with `/api/v1/status/tsdb`

### 8.1. Why Do We Need the TSDB Status API?

The Head series Counter only states **how many**; the TSDB status API helps locate **which metrics own the series, which labels have many values, and which label pairs hold the most series**.

Prometheus exposes the endpoint:

```text
GET /api/v1/status/tsdb
```

On a server with read authorization:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb?limit=20'
```

`limit` caps the items returned per stats category (in supported versions), not the number of series scanned. Never expose this API publicly when labels contain tenant/hostname or internal details.

### 8.2. Response Structure

Simplified example (hypothetical values):

```json
{
  "status": "success",
  "data": {
    "headStats": {
      "numSeries": 1200000,
      "chunkCount": 2400000,
      "minTime": 1796000000000,
      "maxTime": 1796007200000
    },
    "seriesCountByMetricName": [
      {"name": "http_requests_total", "value": 420000},
      {"name": "container_cpu_usage_seconds_total", "value": 110000}
    ],
    "labelValueCountByLabelName": [
      {"name": "request_id", "value": 350000},
      {"name": "pod", "value": 1500}
    ],
    "memoryInBytesByLabelName": [
      {"name": "request_id", "value": 12000000}
    ],
    "seriesCountByLabelValuePair": [
      {"name": "job=api", "value": 490000}
    ]
  }
}
```

This is an **illustrative schema**; numbers are not real output. `minTime`/`maxTime` are **Unix epoch milliseconds** in the TSDB `headStats` API. Data fields are verified in docs, though versions may add or alter fields.

### 8.3. `headStats.numSeries` vs the Self-Metric

`headStats.numSeries` represents the same concept as `prometheus_tsdb_head_series`: series count in the Head. Both measurements can differ slightly because they are taken at **two different points in time**, not because Prometheus miscounts.

If they diverge significantly:

- Did the API hit replica A while PromQL queried replica B?
- Does the query datasource deduplicate/sum across replicas?
- Is heavy series churn happening between the two timestamps?
- Was the API routed by a proxy/tenant mapping to a different server?

### 8.4. Top Metric Names

`seriesCountByMetricName` shows which metric names own the most series in the Head. If `http_requests_total` holds 420,000 series, examine its dimensions:

```text
job × instance × method × status × route × customer_id × ...
```

A metric name producing many series is not inherently a bug; the question is whether it stems from expected bounded dimensions or cardinality explosion from unbounded labels.

### 8.5. Many Label Values Do Not Automatically Mean Many Series

`labelValueCountByLabelName` aggregates **distinct label values** per label name. For example, `pod` has 1,500 values, yet not every combination materializes; actual series count may be larger or smaller than multiplying all cardinalities.

A `request_id` label with 350,000 values is a **red flag** when metrics are scraped repeatedly. Conversely, an `instance` label in a system with 10,000 targets is an infrastructure property and should not be blindly stripped.

### 8.6. `memoryInBytesByLabelName` Is Not Full Heap Attribution

This API estimates label-value bytes per the endpoint's definition—**it is not equivalent to total Go heap bytes consumed by that label**. It omits many allocations, index structures, chunks, and GC overhead. Never sum this column and treat it as `process_resident_memory_bytes`.

### 8.7. Top Label-Value Pairs Can Point to a Job

`seriesCountByLabelValuePair` highlights dominant pairs:

```text
job=kube-state-metrics → 350,000 series
job=api                → 490,000 series
namespace=prod         → 700,000 series
```

When a pair appears in many series, **it does not prove** that pair caused high cardinality—it may simply be a grouping label shared across many metric families. Inspect top metric names and the dimensions of those metrics.

### 8.8. Ordered Investigation Steps

1. Capture `headStats.numSeries` and observation time.
2. Inspect top N `seriesCountByMetricName`.
3. Inspect `labelValueCountByLabelName` and `seriesCountByLabelValuePair`.
4. Find which metric family grew over time via PromQL/existing recording rules or before/after snapshots.
5. Inspect sample labels via `/api/v1/series` **constrained by matcher and time range**.
6. Review exporter instrumentation and metric relabeling.
7. Decide whether to remove/template the dimension at the **source**, or drop genuinely unneeded series at ingest.

Never run an unbounded query like `{__name__=~".+"}` across many days on an overloaded server just to "list all series"; that can worsen the outage.

### 8.9. Another API: `/api/v1/status/tsdb/blocks`

Recent Prometheus docs (since v3.6.0) introduce an **experimental** endpoint:

```text
GET /api/v1/status/tsdb/blocks
```

It returns loaded blocks with ULID, min/max timestamps, series/sample/chunk counts, and compaction metadata. Helpful when investigating blocks/retention, yet **not present in every version** and its schema may change; check version docs and avoid relying on it as a stable API in untested automation.

### 8.10. TSDB API Access Boundaries

Cardinality APIs can expose label values containing tenants or hostnames. Protect endpoints behind network/auth/tenant boundaries, and limit API dumps/logs during incidents. Do not paste full label sets into external tickets if sensitive information is present.

## 9. `promtool tsdb analyze`: Tracing High Cardinality from Data

### 9.1. What Does the Tool Do?

`promtool tsdb analyze` inspects TSDB block data and prints series/label cardinality statistics, such as top metric names/labels/churn depending on version options. It is an **investigative tool**, not a real-time exporter.

Reference syntax:

```bash
promtool tsdb analyze /path/to/prometheus/data
```

Run `promtool --help`/`promtool tsdb analyze --help` to verify flags and syntax for the binary you use.

### 9.2. Do Not Manipulate Production TSDB Carelessly

Prefer running against an authorized **snapshot/copy/read-only dataset** or per a resource-bounded runbook, avoiding extra I/O when Prometheus is already under pressure. Never move, delete, `chmod`, or edit blocks of an actively writing server just to run the analyzer.

### 9.3. Head and Blocks Provide Different Views

`/api/v1/status/tsdb` focuses on **Head** statistics. `promtool tsdb analyze` typically inspects selected **persisted blocks**, so:

- A series emitted only 10 minutes ago may appear in Head but not yet in an analyzed block.
- Old series may exist in persisted blocks even after Head GC removed them.
- Churn measured over historical blocks may not match instantaneous Head churn.

Do not expect both tools to produce identical lists when their time scopes differ.

### 9.4. Capture Evidence Before Fixing

Example incident table:

| Timestamp | Head series | Samples/s | Top metric family | Cardinality label | Deployed change |
|---|---:|---:|---|---|---|
| T-30m | 700,000 | 80,000 | api_http_requests_total | route=120 values | baseline |
| T+0 | 720,000 | 82,000 | api_http_requests_total | route=125 values | rollout new API |
| T+20m | 1,600,000 | 86,000 | api_http_requests_total | route=280,000 values | suspect raw URL label |

If the `route` label becomes a raw path like `/order/12345` instead of a route template `/order/{id}`, Head cardinality explodes even while request throughput barely changes.

### 9.5. Prioritize Fixing Instrumentation and Constraining Labels

Appropriate fixes by business need:

- Use **route templates** instead of raw URL paths.
- Avoid user/session/request IDs as metric labels.
- Reduce uncontrolled attributes in instrumentation.
- Keep only what is needed in `metric_relabel_configs` when source fixes cannot ship immediately; review data quality impact.
- For classic histograms, review label dimensions and bucket boundaries.
- Consider native histograms if compatible and beneficial for series/query performance—still measure bucket/cost impact.

Never try to solve high cardinality by deleting the WAL or raising memory limits indefinitely.

## 10. Head Chunks and Memory-Mapped Chunks

### 10.1. `prometheus_tsdb_head_chunks`

```promql
prometheus_tsdb_head_chunks
```

This is a Gauge of the number of chunks in the Head at observation time. It does not equal Head series: one series can span multiple chunks, older chunks can be memory-mapped from `chunks_head`, and sample types encode differently. Creation/removal/compaction cycles make chunk counts fluctuate.

### 10.2. `chunks_head` Storage Size

```promql
prometheus_tsdb_head_chunks_storage_size_bytes
```

Per the Prometheus TSDB implementation, this Gauge reflects **the on-disk size of the `chunks_head` directory**, not Go heap bytes. Example server:

```text
Head series:               1,200,000
Head chunks:               3,100,000
chunks_head disk size:     5.6 GiB
process RSS:              12.4 GiB
```

Do not compute `RSS - chunks_head disk size = Go heap`: memory-mapped pages can count toward RSS, while Go heap/index/caches and kernel page cache have their own accounting models.

### 10.3. Chunk Creation/Removal Rate

```promql
rate(prometheus_tsdb_head_chunks_created_total[5m])
rate(prometheus_tsdb_head_chunks_removed_total[15m])
```

These Counters describe chunk lifecycle. A burst of chunk removals can coincide with Head GC/compaction and **does not** prove the application reduced traffic. Correlate samples/s, Head series, and resource pressure together.

### 10.4. When Head Series Is Steady Yet Chunks Grow

With 100,000 series and scrape interval lowered from 60s to 10s:

- Head series can remain nearly flat.
- Ideal samples/s rises 6x.
- More chunks are created over the same time span.
- WAL/SSD I/O and block growth can rise.

That is why **Head series does not represent throughput**.

### 10.5. Mean Head GC Duration

`prometheus_tsdb_head_gc_duration_seconds` is typically a Summary in versions exposing it. Example 1h mean duration when events occur:

```promql
rate(prometheus_tsdb_head_gc_duration_seconds_sum[1h])
/
rate(prometheus_tsdb_head_gc_duration_seconds_count[1h])
```

If there are no GC observations, the denominator may be zero or absent; do not display that ratio as a real health reading. Require `increase(prometheus_tsdb_head_gc_duration_seconds_count[1h]) > 0` when interpreting.

### 10.6. Native Histograms Carry Distinct Costs

```promql
prometheus_tsdb_head_native_histogram_series
prometheus_tsdb_head_native_histogram_buckets
```

In supporting versions, native histogram series and bucket entry counts explain rising load **even when Head series count barely rises**. One histogram sample containing many bucket entries can weigh far more than a float sample; do not treat plain samples/s as bytes/s.

### 10.7. Chunks-per-Series Ratio

```promql
prometheus_tsdb_head_chunks
/
clamp_min(prometheus_tsdb_head_series, 1)
```

This is a custom ratio to track on **the same Prometheus** against its baseline. Never apply one fixed threshold across all clusters: it varies with series lifetime, scrape interval, sample encoding, and Head lifecycle.

### 10.8. Inspecting the Filesystem Only When Authorized

On a copy/snapshot or lab host:

```bash
du -sh /var/lib/prometheus/chunks_head
du -sh /var/lib/prometheus/wal
```

Do not repeatedly run `du` over large production TSDB directories when I/O is saturated. Prefer existing metrics and bounded checks.

### 10.9. Mmap Differs from a Go Heap Leak

Compare:

```promql
process_resident_memory_bytes
go_memstats_heap_alloc_bytes
prometheus_tsdb_head_series
prometheus_tsdb_head_chunks_storage_size_bytes
```

Go metrics can change across Go/Prometheus upgrades. If `go_memstats_heap_alloc_bytes` is absent, look for newer runtime metrics on `/metrics`. Do not attribute every RSS rise to a Head metadata leak.

## 11. WAL, Checkpoints, Replay, and Sample Write Errors

### 11.1. Why Does WAL Grow When Ingestion Increases?

WAL stores records to recover the Head after a crash. When samples/s increases, WAL writes and checkpoints increase, and startup replay time can lengthen. WAL does not necessarily shrink the moment an application stops emitting a new label.

```text
Ingestion ↑
  → WAL writes/segments ↑
  → checkpoint/truncation work ↑
  → disk I/O and startup replay pressure ↑
```

Per Storage docs, default WAL segments are around 128 MiB, at least a few segments are retained, plus checkpoints. Do not estimate WAL disk bytes from compressed TSDB block bytes.

### 11.2. WAL Corruption

```promql
prometheus_tsdb_wal_corruptions_total
```

Any increase in this Counter demands serious investigation:

- Disk/filesystem, volume errors, and pod/node restarts.
- WAL segment/checkpoint integrity and startup logs.
- Whether backups/snapshots/HA replicas/remote backends exist for recovery.
- Which time range of data is at risk of loss.

Never delete `wal` to "clear" an alert; uncompacted data may be lost.

### 11.3. WAL Truncation Duration

`prometheus_tsdb_wal_truncate_duration_seconds` is typically a Summary. Using `_sum` and `_count`, you can compute the average over a window when truncations happen:

```promql
rate(prometheus_tsdb_wal_truncate_duration_seconds_sum[1h])
/
rate(prometheus_tsdb_wal_truncate_duration_seconds_count[1h])
```

If no events occurred in 1h, the result may be empty/meaningless; do not turn that into a "missing truncate means broken" alarm without examining the Head lifecycle.

### 11.4. Checkpoint and Head Truncate Failures

```promql
prometheus_tsdb_checkpoint_creations_failed_total
prometheus_tsdb_checkpoint_deletions_failed_total
prometheus_tsdb_head_truncations_failed_total
```

These are error Counters in supporting TSDB versions. If they increment, inspect logs, permissions, available filesystem space, and data integrity. Never let `up=1` excuse these failures.

### 11.5. Memory-Mapped Chunk Corruption

```promql
prometheus_tsdb_mmap_chunk_corruptions_total
```

When corruption occurs, inspect backing disk, kernel logs, snapshots, and TSDB version; changing the scrape interval will not fix it.

### 11.6. Startup Data Replay Duration

```promql
prometheus_tsdb_data_replay_duration_seconds
```

This is a Gauge recording startup replay time in current implementations, **not** current scrape or query duration. If the server takes a long time to become `ready` on restarts and replay duration grows across deployments:

- Check WAL/checkpoint bytes.
- Check IOPS/disk latency and filesystem saturation.
- Check Head series/churn prior to restart.
- Check native histogram sample/bucket growth.
- Check RAM/CPU during replay.

### 11.7. Full Disk Usage Must Be Measured Outside the Head

Do not assume a single stable self-metric across all versions captures **all of WAL + `chunks_head` + blocks + tmp**. Combine:

```text
actual filesystem/PVC used & available
prometheus_tsdb_storage_blocks_bytes
prometheus_tsdb_head_chunks_storage_size_bytes
WAL/checkpoints from filesystem or dedicated measurements if available
```

`storage_blocks_bytes + chunks_head_bytes` **does not** equal total disk used.

### 11.8. Self-Monitoring Has Limits During Outages

While Prometheus has not finished starting up and is replaying WAL, self-scrape may **not be running**. Measuring downtime/replay requires an external observer (blackbox/other HA Prometheus), logs, and PVC/host metrics. "No self-metric" while the server is down does not mean "the metric returned to 0".

### 11.9. Safe Recovery Procedure

1. Assess impact on ingest/query and HA data availability.
2. Preserve evidence: logs, WAL error counters, disk metrics, last ready timestamp.
3. Verify exact TSDB path and volume health.
4. Per Prometheus Storage docs, take a valid backup/snapshot **before any destructive action**.
5. Never delete `wal` or blocks on an actively writing TSDB process; if recovery is unavoidable, follow an approved runbook.
6. Document the **exact lost time window** if corrupted WAL/blocks had to be discarded.

## 12. Persistent Blocks, Compaction, and Retention

### 12.1. `prometheus_tsdb_storage_blocks_bytes`

```promql
prometheus_tsdb_storage_blocks_bytes
```

This is a Gauge of **bytes in persistent TSDB blocks** per current implementations; it excludes WAL, checkpoints, `chunks_head`, and temp files. Thus, when the filesystem nears full while `storage_blocks_bytes` looks small, do not conclude "Prometheus is not using disk".

### 12.2. Loaded Blocks and Symbol Table

```promql
prometheus_tsdb_blocks_loaded
prometheus_tsdb_symbol_table_size_bytes
```

`blocks_loaded` is the count of blocks currently loaded by TSDB; `symbol_table_size_bytes` measures the symbol table size of loaded blocks per implementation. It is **not** total Go heap and does not encompass all series labels/Head overhead.

### 12.3. Compaction Failures

```promql
prometheus_tsdb_compactions_failed_total
```

This is a Counter of failed compactions. A query:

```promql
increase(prometheus_tsdb_compactions_failed_total[1h]) > 0
```

works well as an investigation signal, yet if the process dies and the series disappears it **will not fire**; combine with external health and disk alerts.

### 12.4. Compaction Does Not Run "Once per Second"

Initial blocks typically hold ~2h of data; background compaction creates longer blocks while temporarily keeping both source and destination blocks on disk. Hence:

- `storage_blocks_bytes` can fluctuate.
- Disk used can spike temporarily during compaction.
- If disk headroom is tight, compaction can fail even with retention configured.
- Never set alarms right at the retention threshold without `for` and headroom.

### 12.5. Time-Based and Size-Based Retention

In recent Prometheus releases, Configuration docs support:

```yaml
storage:
  tsdb:
    retention:
      time: 15d
      size: 80GB
```

**Verify your version** before using this YAML block. CLI configuration in earlier versions:

```bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.retention.time=15d \
  --storage.tsdb.retention.size=80GB
```

Recent CLI docs mark those two retention flags **deprecated**, because fields under `storage.tsdb.retention` replace them; when both are present, know the **actual precedence** of your binary. If both time and size retention are set, whichever limit triggers first removes older blocks.

### 12.6. Size Retention Does **Not** Enforce a Hard Cap on the Entire Disk

Per Storage docs:

- Retention deletes **persisted blocks**, without guaranteeing deletion of needed WAL/`chunks_head`.
- Old blocks coexist with new blocks during compaction.
- WAL/checkpoints can take significant space when samples/s is high.
- Actual disk usage can **exceed `retention.size`** briefly.

Never set retention size to **100% of the PVC**. Leave buffer for compaction and Head/WAL.

### 12.7. 15–20% Headroom Is a Starting Point, Not an SLA

Storage docs recommend capping size retention at about **80–85% of allocated disk**, reserving a **15–20% buffer** for compaction peaks. On a 200 GiB PVC, 80% ≈ 160 GiB, leaving ~40 GiB buffer before other overhead. Workloads with extra-large WAL/`chunks_head` may need a **larger** buffer.

### 12.8. Retention Cleanup Has Latency

Expired blocks are removed in the background, not per sample at exact expiration. Cleanup can lag by up to a few hours, and a block must be **completely expired** for time retention. Changing 30d → 15d does not guarantee an immediate 50% drop in disk used.

### 12.9. Retention Limit Self-Metrics

Some TSDB versions expose:

```promql
prometheus_tsdb_retention_limit_bytes
prometheus_tsdb_retention_limit_seconds
prometheus_tsdb_retention_limit_percentage
```

`0` on size/percentage can mean **that limit is disabled**, not "available disk = 0". Read effective config/flags; metric availability depends on release.

### 12.10. Retention Deletion Counters

```promql
increase(prometheus_tsdb_time_retentions_total[24h])
increase(prometheus_tsdb_size_retentions_total[24h])
```

These Counters reflect block deletions by retention reason. Zero events in 24h is **insufficient** to conclude retention is broken: blocks may not yet be old enough or size may not have hit the limit.

### 12.11. Blocks API (Experimental)

Prometheus API docs since v3.6.0 document `/api/v1/status/tsdb/blocks` showing ULIDs, min/max time, `numSeries`/`numSamples`/`numChunks`, and compaction metadata. Use only when supported by the server, and do not build production automation around an unverified experimental schema.

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb/blocks'
```

Never edit `meta.json` or active block data directly.

### 12.12. Lowering Retention Does Not Fix Head Cardinality

Changing retention shrinks **old blocks**, yet an exporter generating 1 million `request_id` labels in 30 minutes will still overload Head/WAL/GC. Fix instrumentation, block high-cardinality labels, and enforce a dimension policy; retention is **one** disk-management tool, not a real-time cardinality filter.

## 13. CPU, RSS/Go Heap, and Filesystem/PVC — The Resource Picture

### 13.1. Process RSS

```promql
process_resident_memory_bytes{job="prometheus-self"}
```

RSS is **resident memory of the process** (including multiple page types). It can rise when Head series/chunks/index/query buffers grow, yet **it does not equal Go heap**.

### 13.2. Go Heap

```promql
go_memstats_heap_alloc_bytes{job="prometheus-self"}
```

Heap metrics depend on runtime instrumentation/version. Inspect `go_memory_classes_*` if using newer Go runtime metrics; never add RSS + heap as two independent quantities, since heap is already part of process memory.

### 13.3. Container Memory Utilization in Kubernetes

In Kubernetes, if container metrics are available:

```promql
container_memory_working_set_bytes{
  namespace="monitoring",
  container="prometheus"
}
```

`working_set` is a cgroup/container statistic, not necessarily equal to process RSS or Go heap. If a Pod has sidecars, total Pod memory differs from the process metric. Understand cgroup v1/v2, exporter behavior, and actual limits.

### 13.4. CPU Cores Consumed by the Prometheus Process

```promql
rate(process_cpu_seconds_total{job="prometheus-self"}[5m])
```

Unit is **CPU seconds per second**, roughly corresponding to CPU cores in use (e.g., 1.7 means ~1.7 logical CPU cores on average). Do not call 1.7 "170% of the node" when the node has multiple cores; it is ~170% of **one core** by convention.

### 13.5. CPU Pressure Is Not Necessarily Caused by Ingestion

CPU can climb because of:

- High samples/s needing encoding/appending/WAL.
- Series creation/churn and Go GC.
- Recording/alerting rules running expensive PromQL.
- Grafana dashboards scanning huge series sets.
- Compaction or WAL replay.
- Native histogram bucket processing.
- Target discovery / scrape TLS / protocol overhead.

Comparing CPU only to append/s and Head series is insufficient; include query/rule duration, disk IO, and logs.

### 13.6. Available Disk via Node Exporter

On nodes/VMs with node exporter:

```promql
node_filesystem_avail_bytes{
  instance="node-a:9100",
  mountpoint="/var/lib/prometheus"
}

node_filesystem_size_bytes{
  instance="node-a:9100",
  mountpoint="/var/lib/prometheus"
}
```

Labels are **examples**; identify the **actual mountpoint holding `storage.tsdb.path`**. If TSDB sits in a subdirectory of the root filesystem, `mountpoint="/var/lib/prometheus"` will be empty because the real mountpoint is `/` or `/data`.

### 13.7. Computing Available Percentage

```promql
100 *
node_filesystem_avail_bytes{mountpoint="/data"}
/
node_filesystem_size_bytes{mountpoint="/data"}
```

Unit is **% available disk**, not % used. `avail_bytes` represents space usable by non-privileged processes per filesystem semantics; with reserved blocks, `free` and `available` differ.

### 13.8. Kubernetes PVC

If kubelet volume metrics are exposed:

```promql
kubelet_volume_stats_available_bytes{
  namespace="monitoring",
  persistentvolumeclaim="prometheus-data"
}

kubelet_volume_stats_capacity_bytes{
  namespace="monitoring",
  persistentvolumeclaim="prometheus-data"
}
```

Labels/resource names are illustrative. Depending on CSI/kubelet exporter, metrics may be absent or delayed; if not scraped, use another reliable storage telemetry source. **Never** replace a missing gauge with 0 and page for disk full.

### 13.9. Disk Used vs Retained Blocks

Example:

```text
PVC used:                        90GiB
prometheus_tsdb_storage_blocks: 67GiB
chunks_head:                      6GiB
WAL/checkpoints/other files:    ~17GiB
```

Hypothetical numbers; if a dashboard only shows 67 GiB, it misses 23 GiB. Do not treat `storage_blocks_bytes` as total volume usage.

### 13.10. Disk Throughput and Latency

On node exporter:

```promql
rate(node_disk_written_bytes_total{instance="node-a:9100"}[5m])

rate(node_disk_read_bytes_total{instance="node-a:9100"}[5m])
```

This is **device-level throughput**, not exclusive to Prometheus if disks are shared. Map the right device/mount; with cloud/CSI volumes, node exporter may not reflect true storage latency, requiring storage provider telemetry.

### 13.11. Memory Pressure and OOM

If Head series rises alongside RSS approaching the memory limit, Prometheus risks being OOMKilled. Conversely, if RSS climbs while Head series and samples/s are stable, investigate query/rule evaluation bursts, mmap pages, Go GC, histogram representations, and sidecars.

Do not make raising the memory limit your sole response when the root cause is unbounded labels.

### 13.12. Missing Metrics Are a State That Must Be Monitored

Self-metrics can vanish due to Agent mode, Prometheus version, metric relabeling, or self-scrape failure. Production dashboards should display a "telemetry present" status with exact instance identity; applying `or vector(0)` broadly to missing metrics can **mask an outage**.

## 14. Query Engine, Recording Rules, and Resource Contention

### 14.1. Ingestion and Queries Share the Same Process

A Prometheus server simultaneously appends samples, runs PromQL for Grafana, evaluates recording/alerting rules, and compacts TSDB. On an instance near CPU/RAM/disk saturation, slow queries can degrade ingest and compaction even if scrape volume stays constant.

Do not blame every CPU spike on Head cardinality; separate **write path**, **read path**, and **maintenance path**.

### 14.2. Observing the Query Engine

Prometheus server typically exports:

```promql
prometheus_engine_queries
prometheus_engine_query_duration_seconds
```

`prometheus_engine_queries` reflects active/waiting queries per metric/version; `prometheus_engine_query_duration_seconds` may be a Summary with a `slice` label for query phases. Inspect actual `/metrics` and **read label names** before building percentiles or averages:

```promql
rate(prometheus_engine_query_duration_seconds_sum[5m])
/
rate(prometheus_engine_query_duration_seconds_count[5m])
```

If `slice` exists, this returns **one result per slice** (per matching label set), not overall query time. Select the slice representing total/eval per version, or use API/query logs/tracing to examine actual query latency.

### 14.3. Recording Rules Write Real Samples

Example:

```yaml
groups:
  - name: api-rates
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (rate(http_requests_total[5m]))
```

Each evaluation produces recorded datapoints appended to the TSDB (whenever the expression yields a vector). If you add many recording rules emitting high-cardinality label sets or shorten evaluation intervals, sample append rate can rise **even with steady scrape input**.

### 14.4. Rule Evaluation Duration

Version-dependent metrics usually include:

```promql
prometheus_rule_group_last_duration_seconds
prometheus_rule_group_interval_seconds
prometheus_rule_group_iterations_missed_total
```

Compare group evaluation time against interval:

```promql
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
```

When the ratio approaches or exceeds 1 repeatedly and missed iterations climb, the rule group cannot finish before the next scheduled run. **Do not** treat this as proof of low disk retention; inspect query cost/series fan-out and CPU.

### 14.5. Alerting Rules Differ from Recording Rules

Alerting rules evaluate PromQL and track alert state/metadata, whereas recording rules create `record` series appended to the TSDB. Both consume query CPU, yet **do not contribute samples/s via the same mechanism**. Thus, when `samples_appended` climbs after a rule deploy, inspect **recording outputs** first.

### 14.6. Optimize Rules Before Scaling the Server

- Use specific label selectors instead of regexes scanning the entire Head.
- Avoid `sum by(user_id)` on unbounded labels when a service-level view suffices.
- Compute `rate` before `sum` for Counters.
- Use recording rules for repeated expensive queries, while measuring extra ingest cost.
- Avoid scheduling thousands of rules every few seconds solely for lower panel lag.
- Review query time ranges, steps, resolution, and `max_samples`/query concurrency limits.

### 14.7. Analyzing Incidents with Distinct Symptoms

| Symptom | Likely cause |
|---|---|
| Samples/s ↑, coinciding with rule changes | Recording outputs or scrape config changes |
| CPU ↑, samples/s steady, query duration ↑ | Grafana/query fan-out |
| CPU ↑, compaction duration ↑, disk busy | Compaction/storage IO |
| RSS ↑, Head series ↑ | Cardinality/churn driving memory pressure |
| RSS ↑, Head series steady, engine queries ↑ | Query buffers / parallel queries |
| Rule missed iterations ↑, Prometheus still UP | Query/rule overload |

### 14.8. Risk of Self-Monitoring Dashboards

A Grafana dashboard with 50 panels querying `{__name__=~".+"}` or `topk(10000, ...)` across the whole Head can slow down Prometheus itself. Prefer:

- **Pre-aggregated self-metrics**.
- Sensible dashboard refresh rates; avoid forcing 1s when scraping every 15s.
- Recording rules for expensive expressions where worthwhile.
- Avoiding continuous heavy cardinality API dumps inside Grafana.

### 14.9. Query Performance Depends on Series Distribution

Total Head series of 1 million can be distributed differently:

```text
Case A: 1,000 metric names, ~1,000 series each.
Case B: 1 metric name, ~1,000,000 series.
```

A query selecting a single metric name scans **all 1 million series** in Case B, unlike a query on a smaller metric. Optimization requires inspecting selectors and postings/index characteristics, not just total Head series.

### 14.10. Storage vs Query Bottleneck

If `prometheus_tsdb_compactions_failed_total` rises and available disk is low, prioritize storage health; if compaction is healthy while query duration rises, inspect query load. Both can happen concurrently, so investigative runbooks need layered evidence.

## 15. Capacity Calculations: Head, Samples/s, RAM, and Disk

### 15.1. Ideal Samples/s Formula

With `N` active series all scraped every `I` seconds, ideal samples/s:

\[
\text{ingestion samples/s} \approx \frac{N}{I}.
\]

With multiple jobs at different intervals:

\[
\text{scrape samples/s} \approx \sum_j \frac{S_j}{I_j},
\]

where `S_j` is the average sample count **after metric relabeling** per scrape cycle of job `j`. This is an estimate, excluding missed scrapes, recording rules, OTLP/remote write receivers, stale markers, and rejections.

### 15.2. Single-Instance Example

```text
Head series:               1,200,000
Assume all series active at 15s interval
Expected scrape throughput 1,200,000 / 15 ≈ 80,000 samples/s
Observed append rate:      81,500 samples/s
```

Differences can stem from self-scrape, recording rules, non-uniform targets/series, OTLP ingest, or rejected samples. Do not force both numbers to match and file a bug before analyzing sources.

### 15.3. Block Disk Formula per Prometheus Docs

Prometheus Storage docs use the estimate:

\[
\text{disk}_{blocks} \approx
\text{retention seconds}\times\text{samples/s}\times\text{bytes/sample}.
\]

The docs mention **roughly 1–2 bytes/sample** on average for compressed storage in certain workloads. This is strictly an **estimate**, excluding Head/WAL/`chunks_head`/index overhead/compaction peaks.

### 15.4. Example: 80,000 Samples/s for 15 Days

```text
80,000 samples/s × (15 × 86,400 s) × 1.5 bytes/sample
= 155,520,000,000 bytes
≈ 155.52 GB (decimal)
≈ 144.84 GiB (binary)
```

This estimates **bytes of compressed sample data inside blocks**, not final disk allocation. Real usage adds metadata/index/WAL/`chunks_head`/compaction reserve, native histogram sample sizes, and filesystem overhead.

### 15.5. If Scrape Interval Drops to 5 Seconds

Keeping active series at 1.2 million:

```text
At 15s: 1,200,000 / 15 = 80,000 samples/s
At 5s:  1,200,000 / 5 = 240,000 samples/s
```

Ideal throughput **triples**, and the block sample component nearly triples for the same retention/compression. RAM metadata does not immediately triple; chunks/WAL/CPU can shift substantially.

### 15.6. If Series Count Doubles

Keeping a 15s scrape interval:

```text
Old N: 1.2M series → 80k samples/s
New N: 2.4M series → 160k samples/s
```

If high-cardinality series are **short-lived receiving only one sample**, this steady-state formula can be **significantly off**; use actual `prometheus_tsdb_head_samples_appended_total` and `series_created` churn to compute.

### 15.7. Memory Bytes per Series Is Not Constant

There is no universal formula like:

```text
1 Head series = fixed 1 KiB RAM
```

Memory depends on label lengths, index/postings, chunks, native histograms, query caches, Go runtime, version, mmap, and other factors. Given a production baseline, you can **empirically estimate** via RSS/Head-series delta under comparable load, without turning that slope into a capacity guarantee across all clusters.

### 15.8. Choosing Memory Headroom

A design example:

```text
Current RSS p95:                12 GiB
Container memory limit:         20 GiB
Observed peak during compaction:17 GiB
Risk: only ~3 GiB left at peak; canary needed to measure further growth/queries.
```

Do not take Current RSS 12 GiB and assume "8 GiB spare" if compaction/query spikes hit 17 GiB. Use historical p95/p99/peak (accounting for scrape resolution) and target growth plans.

### 15.9. Total Volume Sizing

A capacity plan includes:

```text
Projected compressed blocks sample bytes
+ index/metadata measured overhead
+ WAL/checkpoint peak
+ chunks_head peak
+ compaction temporary peak
+ filesystem/volume safety buffer
= required provisioned volume
```

Setting retention size at 80–85% of disk per docs is a heuristic. If WAL/`chunks_head` can exceed the buffer during ingest bursts, increase disk or reduce load. What matters for alerts is **actual available bytes and time until exhaustion**, not just the blocks-size limit.

### 15.10. Rough Time-to-Full Estimate

If available disk is 40 GiB and **actual** average used growth is 2 GiB/day:

```text
time-to-full ≈ 40 GiB / 2 GiB/day = 20 days
```

However, growth is non-linear because block compaction and retention cause step changes. Use `predict_linear` on available bytes over an appropriately long window only as an **early warning**, requiring stable historical volume; do not trust a few-hour projection right after compaction.

### 15.11. Reducing Load by Root Cause

| Cause | Primary remediation |
|---|---|
| Unbounded label values | Fix instrumentation / controlled metric relabeling |
| Too many stable series | Trim unnecessary dimensions, shard targets, review exporters |
| High samples/s due to ultra-short interval | Raise scrape interval within SLO, optimize metrics |
| Recording rules generating too many samples | Trim label dimensions / adjust evaluation interval |
| WAL/`chunks_head` pressure | Reduce ingestion pressure, increase IOPS/space, check compaction health |
| Block retention too long | Adjust retention to data requirements and headroom |
| Slow queries | Narrow selectors, use recording rules, add query resources/capacity |

### 15.12. Do Not Scale One Prometheus Infinitely

When a server nears its limits, consider target sharding, HA replicas, suitable remote storage, or architectural changes; true sharding partitions targets rather than **just attaching a `shard` label**. Each shard has its own Head series/samples/s/TSDB, so monitor **per-shard** rather than treating the sum across replicas as a single local TSDB capacity.

## 16. Grafana Dashboard for TSDB and Head Health

### 16.1. A Layered Dashboard

Suggested dashboard panel groups:

| Group | Panel | PromQL/source | Goal |
|---|---|---|---|
| Availability | Self target UP / last sample | `up{job="prometheus-self"}` | Avoid confusing No Data with 0 |
| Head | Series in Head | `prometheus_tsdb_head_series` | Current cardinality |
| Churn | Created/s, removed/s | `rate(...created_total[5m])`, `rate(...removed_total[5m])` | Catch continuously changing labels |
| Ingestion | Appended samples/s by `type` | `rate(...samples_appended_total[5m])` | Throughput |
| Scrape | Post-relabel samples/target | `scrape_samples_post_metric_relabeling` | Find heavy jobs/targets |
| Head chunks | Chunk count, chunk storage bytes | `prometheus_tsdb_head_chunks`, `...chunks_storage_size_bytes` | Head data overhead |
| Storage | Blocks bytes, retention limits | `prometheus_tsdb_storage_blocks_bytes` | Block growth |
| Volume | PVC/node avail bytes, % | Kubelet/node exporter | Time before exhaustion |
| Process | RSS/heap/CPU | `process_*`, `go_*` | Resource saturation |
| Health | WAL/compaction failures | `increase(...failed_total[1h])` | TSDB integrity |
| Query/rule | Engine queries/rule duration | `prometheus_engine_*`, `prometheus_rule_group_*` | Read-path contention |
| Annotations | Deploys/restarts/retention changes | Deployment events/`process_start_time` | Explain inflection points |

### 16.2. Pick Datasource and Replica Labels Clearly

With HA Prometheus:

```text
cluster=prod-eu,replica=a
cluster=prod-eu,replica=b
```

Self-metrics of **both processes** must plot as **two separate lines**; never let global HA query deduplication drop one series when process labels match. If a query backend deduplicates by `replica` and you want **per-process** visibility, select a raw/replica-preserving datasource or assign backend-compatible distinct labels for process metrics.

Never sum Head series of A and B and call it "unique series in prod-eu", since both scrape the same targets.

### 16.3. Head Series Panel

```promql
prometheus_tsdb_head_series{job="prometheus-self"}
```

Legend should include `cluster`, `replica`, or `instance`; unit is **series**, not bytes. Plot 24h–7d to see Head/GC cycles and growth trends; establish a baseline before setting thresholds.

### 16.4. Created/s and Removed/s Panel

```promql
rate(
  prometheus_tsdb_head_series_created_total{job="prometheus-self"}[5m]
)

rate(
  prometheus_tsdb_head_series_removed_total{job="prometheus-self"}[5m]
)
```

Unit is **series/s**. If `removed` spikes, check Head compaction/GC and do not report "the app stopped emitting 500k series" merely because removals increased.

### 16.5. Appended Samples/s Panel

```promql
sum without (type) (
  rate(
    prometheus_tsdb_head_samples_appended_total{job="prometheus-self"}[5m]
  )
)
```

Unit is **samples/s**, not bytes/s. Add a panel broken down by `type` if the metric carries a `type` label:

```promql
sum by (instance, type) (
  rate(
    prometheus_tsdb_head_samples_appended_total{job="prometheus-self"}[5m]
  )
)
```

### 16.6. Panel: "Which Job Returns the Most Samples?"

```promql
topk(
  15,
  sum by (job) (
    scrape_samples_post_metric_relabeling
  )
)
```

Dashboard caption must read **"samples per latest scrape (across targets)"**, not "samples/s". When jobs have differing intervals, this is only a hint of large sources, not an exact ranking of ingest bytes.

### 16.7. RSS/Heap/CPU Panels

```promql
process_resident_memory_bytes{job="prometheus-self"}

go_memstats_heap_alloc_bytes{job="prometheus-self"}

rate(process_cpu_seconds_total{job="prometheus-self"}[5m])
```

Separate memory bytes and CPU cores onto **distinct panels/axes**; do not plot Head series and RSS on the same Y-axis in a misleading way.

### 16.8. Storage Bytes Panel

```promql
prometheus_tsdb_storage_blocks_bytes

prometheus_tsdb_head_chunks_storage_size_bytes
```

These two gauges measure only **part of disk usage**; an actual volume/PVC panel remains mandatory. Never sum them as "Total TSDB Bytes" while omitting the WAL.

### 16.9. Disk Headroom Panel

```promql
100 *
kubelet_volume_stats_available_bytes{
  namespace="monitoring",
  persistentvolumeclaim="prometheus-data"
}
/
kubelet_volume_stats_capacity_bytes{
  namespace="monitoring",
  persistentvolumeclaim="prometheus-data"
}
```

Unit %. Match only the exact PVC; if volume metrics are missing, the panel should display **No Data** with a missing-telemetry alert instead of forcing 100% or 0%.

### 16.10. Status Overlays Panel

The dashboard should annotate timestamps of:

- Prometheus/container restarts.
- Retention policy changes or PVC resizes.
- Scrape target additions/removals and interval changes.
- New instrumentation deploys / label changes.
- Added recording rules or remote ingest.
- Compaction/Head GC and TSDB WAL replays.

Without this timeline, viewers easily mistake a deployment-triggered jump for a chronic leak.

### 16.11. Choosing Observation Windows

| Window | Good questions |
|---|---|
| 5–15 minutes | Ingest spikes, CPU/IO, new series bursts |
| 1–6 hours | Head lifecycle, compaction/GC, WAL |
| 1–7 days | Drift/churn across deploys, retention growth |
| 15–30 days | Sizing, capacity, retention policy |

Do not assume `rate(...[5m])` on a 5m-scraped datasource always has two samples for stable calculation; choose windows matched to scrape interval, missing samples, and query resolution.

### 16.12. Distinguishing Panel Scope

Grafana variables should include:

```text
cluster
environment
prometheus instance/replica
shard
scrape job
namespace/pod (if appropriate)
```

Do not assume every metric has a `cluster` label; `external_labels` may appear only in a remote backend. Verify actual labels and avoid letting "All" on high-cardinality metrics scan across all tenants.

## 17. Recording Rules and Alerts When Head/TSDB Overloads

### 17.1. Why Use Recording Rules?

Frequently used `rate`/aggregations across many panels and alerts can be precomputed at a controlled interval. However, recording rules **create new samples**, so pick a small useful set instead of materializing all label combinations.

### 17.2. Illustrative Recording Rules

```yaml
groups:
  - name: prometheus-tsdb-self
    interval: 30s
    rules:
      - record: prometheus:head_series:count
        expr: |
          prometheus_tsdb_head_series{job="prometheus-self"}

      - record: prometheus:head_series_created:rate5m
        expr: |
          rate(
            prometheus_tsdb_head_series_created_total{
              job="prometheus-self"
            }[5m]
          )

      - record: prometheus:head_samples_appended:rate5m
        expr: |
          sum without (type) (
            rate(
              prometheus_tsdb_head_samples_appended_total{
                job="prometheus-self"
              }[5m]
            )
          )
```

This is a sample config; ensure rule labels/series names do not collide with other recording rules, and run `promtool check rules` before deploying. Metric fields/labels vary by version, so expressions could return empty. Never treat an empty vector as success.

### 17.3. Alerting on Head Cardinality Exceeding Budget

```yaml
      - alert: PrometheusHeadSeriesHigh
        expr: |
          prometheus_tsdb_head_series{
            job="prometheus-self"
          } > 1500000
        for: 20m
        labels:
          severity: warning
        annotations:
          summary: 'Prometheus Head series exceeded budget'
          description: 'Head series has exceeded 1,500,000 for at least 20 minutes; check cardinality, churn, and RSS.'
```

**1,500,000 is merely a hypothetical lab/capacity budget**, not a universal safe threshold. A 50,000-series system can already run out of RAM; a multi-million-series system runs fine with sufficient resources.

### 17.4. Alerting on Rapid Head Growth vs Baseline

```promql
prometheus_tsdb_head_series
/
clamp_min(prometheus_tsdb_head_series offset 1h, 1)
> 1.5
```

This flags current count > 150% of one hour prior (when labels match). Pros: catches baseline-relative growth; cons:

- Restarts/GC can skew the ratio.
- If self-metrics were absent an hour ago, series may fail to match and the alert stays silent.
- A 50% increase from 100 series is far less severe than a 50% increase from 1 million series.
- HA replicas can differ in timing.

Combine **absolute Head level** and `created-rate`. Use `for` against transients, with baselines calibrated per environment.

### 17.5. Alerting on Series Churn

```yaml
      - alert: PrometheusHeadSeriesChurnHigh
        expr: |
          rate(
            prometheus_tsdb_head_series_created_total{
              job="prometheus-self"
            }[15m]
          ) > 300
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: 'Head creating over 300 series/s sustained'
```

300 series/s is illustrative; calibrate thresholds to your instance's baseline alongside rollout schedules/GC. High churn even without rapid Head growth still signals TSDB/WAL/index pressure.

### 17.6. Alerting on Sample Append Rate

```yaml
      - alert: PrometheusHeadIngestRateHigh
        expr: |
          sum without (type) (
            rate(
              prometheus_tsdb_head_samples_appended_total{
                job="prometheus-self"
              }[5m]
            )
          ) > 120000
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: 'TSDB sample append-rate exceeded expected capacity'
```

This is a **capacity-budget** alert; 120,000 samples/s is not a universal limit. You may also want an alert for **unexpected append-rate drops** if discovery/ingestion failure drops data, provided you have an expected workload/traffic model—do not turn every low-traffic night into an outage.

### 17.7. Alerting on Compaction/WAL Faults

```yaml
      - alert: PrometheusTSDBCompactionFailed
        expr: |
          increase(
            prometheus_tsdb_compactions_failed_total{
              job="prometheus-self"
            }[1h]
          ) > 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: 'TSDB compaction recorded failures'

      - alert: PrometheusTSDBWALCorruption
        expr: |
          increase(
            prometheus_tsdb_wal_corruptions_total{
              job="prometheus-self"
            }[1h]
          ) > 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: 'Prometheus recorded WAL corruption'
```

Crucial point: if Prometheus goes **down** and self-scrape has no data, these expressions can go **absent**. You need external health/PVC monitoring, not only self-evaluated TSDB failure alerts.

### 17.8. Alerting on Disk Capacity from Node/PVC

```promql
100 *
kubelet_volume_stats_available_bytes{
  namespace="monitoring",
  persistentvolumeclaim="prometheus-data"
}
/
kubelet_volume_stats_capacity_bytes{
  namespace="monitoring",
  persistentvolumeclaim="prometheus-data"
}
< 15
```

A 15% threshold and `for: 15m` are starting examples that must be tuned to **WAL/`chunks_head`/compaction peaks** and PVC expandability. If TSDB sits on a node filesystem instead of a PVC, use the corresponding exporter.

### 17.9. Controlled Time-to-Full Forecasting

```promql
predict_linear(
  kubelet_volume_stats_available_bytes{
    namespace="monitoring",
    persistentvolumeclaim="prometheus-data"
  }[6h],
  24 * 3600
) < 0
```

This predicts negative available bytes within 24 hours based on 6h of data. It is **only a supporting alert**, because retention/compaction introduce step changes in used space. Never rely on it alone to auto-resize or delete data.

### 17.10. Alerting on Lost Self-Telemetry

```promql
absent_over_time(
  prometheus_tsdb_head_series{
    job="prometheus-self"
  }[15m]
)
```

This detects **zero matching self Head series over 15m**; it does **not** guarantee catching one missing HA replica while the other still emits. Per-replica detection requires expected inventory/blackbox or an external Prometheus with distinct labels.

### 17.11. Validate Rules Before Deploying

```bash
promtool check rules /etc/prometheus/rules/tsdb-self.yml
```

`promtool check rules` checks syntax/expressions, without proving metrics exist or thresholds fit your budget. Use lab/alert simulations and verify rule evaluation metrics after rollout.

### 17.12. Do Not Let Self-Alerts Break the Cluster with an Alert Storm

Each new label value creates churn; if an alert spawns one instance per series, Alertmanager can be flooded. For Head/TSDB capacity, usually alert **per Prometheus process/cluster/shard** with dashboard/runbook links rather than fanning out 1 alert per unbounded metric name/label pair.

## 18. Symptom-Based Incident Runbook

### 18.1. General Triage Flow

```mermaid
flowchart TD
  A["TSDB alert / abnormal dashboard"] --> B{"Are self-metrics still fresh?"}
  B -->|No| C["Check external health / ready / logs / disk / process"]
  B -->|Yes| D{"Head series rising?"}
  D -->|Yes| E["Created/s + TSDB status API + labels/metrics"]
  D -->|No| F{"Samples/s rising?"}
  F -->|Yes| G["Scrape interval / samples per target / recording / OTLP"]
  F -->|No| H{"Storage / RSS / query still pressured?"}
  H -->|Disk| I["WAL, chunks_head, blocks, retention, compaction"]
  H -->|CPU/RAM| J["Heap/RSS/mmap, query/rules, compaction, GC"]
  E --> K["Choose source-based mitigation, never delete WAL"]
  G --> K
  I --> K
  J --> K
```

Before acting: verify the exact **instance/shard/tenant**, onset time, and data freshness. A single Grafana datasource may show deduplicated results from two HA replicas; check raw self-metrics to avoid misreading per-process load.

### 18.2. Incident A — Head Series Jumps 700k → 1.8M

**Signs:**

```text
head_series ↑ rapidly
series_created_total/s ↑
RSS ↑
sample append/s may rise only slightly
```

**Investigation:**

1. Correlate onset timestamp with deploys/target discovery/metric changes.
2. Inspect `/api/v1/status/tsdb?limit=20` on the **exact Prometheus process**.
3. Record top metric names, label value counts, and top label pairs.
4. Look for raw URL paths, request IDs, user/session IDs, excessive Pod UIDs, or expanded histogram buckets/labels.
5. Compare samples-per-scrape by target/job and `series_created_total`.
6. Apply tested fixes to instrumentation/metric relabeling; watch `created/s` drop **before** the Head gauge drops via GC.

**Do NOT:** delete WAL/blocks, raise `retention.size`, or assume a Head drop proves the app fixed its labels.

### 18.3. Incident B — Samples/s Triples, Head Series Flat

**Signs:**

```text
head_series ≈ steady
head_samples_appended_total/s ↑3x
head_chunks_created_total/s ↑
WAL/disk IO ↑
```

**Investigation:**

1. Was scrape interval lowered 30s→10s, were exporters added, or were Gauges switched to native histograms?
2. Did `scrape_samples_post_metric_relabeling` per target/job increase?
3. Did recording rules increase evaluation cadence or output series?
4. Was an OTLP/remote-write receiver enabled with new push sources?
5. Are there duplicate scrape jobs or multiplexed exporter metrics?
6. Measure compaction pressure, CPU, and WAL/volume growth.

Mitigation may involve restoring interval, removing duplicate scrapes, trimming unused samples, or scaling/sharding—always weighing alert/SLO latency.

### 18.4. Incident C — Head Series Low Yet RSS Keeps Climbing

**Signs:**

```text
head_series ≈ steady
RSS ↑
Go heap may be ↑ or steady
query/rule duration may be ↑
```

**Investigation:**

- Go heap vs RSS; mmap chunks and file-backed pages.
- Prometheus query engine concurrency / expensive queries.
- Recording rule evaluation duration / missed iterations.
- Head chunks / native histogram buckets.
- Recent version upgrade and Go runtime behavior.
- Container memory limits, OOM events, and app/sidecar boundaries.

**Do not conclude memory leak** from a few minutes of rising RSS; correlate signals and, if needed, run authorized low-overhead profiling.

### 18.5. Incident D — PVC Nearly Full, `storage_blocks_bytes` Still Low

**Investigation:**

1. Check filesystem/PVC **available bytes** and the real mountpoint.
2. Check `chunks_head_storage_size_bytes`.
3. Measure WAL/checkpoints and temp directories through authorized channels.
4. Check compaction failures/IO errors and effective retention policy.
5. Check recent samples/s, especially bursts.
6. Verify whether non-Prometheus files share the volume.

**Do NOT:** delete active `wal`, treat `storage_blocks_bytes` as total used, or set retention size to 100% of PVC.

### 18.6. Incident E — `prometheus_tsdb_compactions_failed_total` Rising

Sequence:

1. Check TSDB/server logs for exact error messages.
2. Check available disk, write permissions, and PVC/node IO errors.
3. Check for version mismatches or corrupt blocks.
4. Check compaction memory/CPU pressure.
5. Verify data integrity and HA replica availability.
6. Take backup/snapshot before storage recovery steps; never manually delete block directories.

### 18.7. Incident F — Prolonged Startup Due to WAL Replay

```text
restart → /ready fails for many minutes
prometheus_tsdb_data_replay_duration_seconds on new startup ↑
WAL/checkpoints size large
```

Check replay stage logs, disk IOPS, Head series/churn before restart, and corruption errors. While Prometheus is not yet serving self-metrics, use external observers. Avoid repeated restarts that prolong outages and mask root causes.

### 18.8. Incident G — Sudden Drop in Head Series

Do not assume this is good:

- Did target discovery lose a namespace?
- Are scrape auth/TLS failing across targets?
- Did Prometheus restart and not yet ingest everything?
- Was it periodic Head GC/compaction?
- Were ingestion receivers / remote write disrupted?

Check `count(up)`, `sum(up)`, `scrape_samples_*`, append/s, Head-created/s, logs, and external target inventory. A Head GC drop **does not** mean active metrics were lost.

### 18.9. Incident H — Slow Grafana Queries While TSDB Ingest Is Normal

1. Is `process_cpu_seconds_total` rising?
2. Are `prometheus_engine_queries` and query duration rising?
3. Rule group durations / missed iterations?
4. Do dashboard queries use unbounded regexes, excessive resolution, or huge time ranges?
5. Are disk I/O / query blocks under pressure?
6. Did native histogram selectors or query cardinality change?

Fix query selectors and workload/caching/recording rules before blaming retention.

### 18.10. Incident I — Ingest Rejects

If these Counters increment:

```promql
prometheus_tsdb_duplicate_samples_total
prometheus_tsdb_out_of_order_samples_total
prometheus_tsdb_too_old_samples_total
```

then:

- Check source timestamps and single-writer identity.
- Check whether two collectors/HA replicas write the exact same label set.
- Check batch/retry queues, clock skew, and remote backend protocols.
- Check out-of-order acceptance window feature/config.
- Determine whether rejected samples leave **data gaps** requiring user notice.

Do not try to fix this by raising `--storage.tsdb.retention.time`; retention does not fix duplicate timestamps.

### 18.11. Incident J — Size Retention Does Not Keep Volume Below Threshold

This can be **expected Prometheus behavior**: retention deletes old blocks while WAL/`chunks_head` and compaction peaks remain. Inspect effective config/version, block stats, volume usage, and headroom; expand volume, cut ingestion, or tune size retention per policy without forcing cleanup by deleting open files.

### 18.12. Sample Incident Report

```text
INCIDENT_ID: prometheus-tsdb-incident-001
START_TIME_UTC: ...
PROMETHEUS_INSTANCE: cluster/shard/replica/job/instance
MODE/VERSION: server/agent, release
SELF_METRICS_FRESHNESS: ...
HEAD_SERIES_BASELINE / PEAK: ...
SERIES_CREATED_RATE / REMOVED_RATE: ...
HEAD_SAMPLES_APPENDED_RATE_BY_TYPE: ...
TOP_METRIC_NAMES_AND_LABELS: ...
PROCESS_RSS / CPU / HEAP: ...
BLOCK_BYTES / CHUNKS_HEAD_BYTES: ...
PVC_AVAILABLE / WAL_SIZE / IO: ...
COMPACTION/WAL_ERRORS: ...
CHANGES_IN_SCRAPE/RULES/OTLP: ...
MITIGATION: ...
DATA_QUALITY_GAPS: ...
FOLLOW_UP: instrumentation/cardinality/size/HA
```

A report saying "restarted Prometheus, dashboard is green again" is **incomplete** if it omits data quality impact, missing sample windows, and root-cause changes.

## 19. Controlled Lab: From Head Series to Capacity Table

> **Safety:** Perform only on a **dedicated lab or authorized instance**. Never enable admin endpoints, delete WAL/blocks, corrupt TSDB, open public ports, alter production retention, or generate millions of series as a test. If no lab Prometheus is available, use the **simulated data table** and perform PromQL/math analysis on paper; mark clearly NOT RUNTIME TESTED.

### 19.1. Objectives

Demonstrate on one instance:

1. `prometheus_tsdb_head_series` is a Gauge measuring Head cardinality.
2. `prometheus_tsdb_head_samples_appended_total` is a Counter optionally carrying `type`; `rate` gives samples/s.
3. `scrape_samples_scraped`/`scrape_samples_post_metric_relabeling` are **per-scrape** sample counts, not Counters.
4. `series_created_total`/`series_removed_total` reveal churn.
5. `/api/v1/status/tsdb` identifies metric names/label names driving cardinality.
6. `storage_blocks_bytes` differs from total filesystem usage; disk needs headroom for WAL/Head/compaction.
7. Grafana/PromQL and alerts must distinguish **No Data** from 0.

### 19.2. Lab Diagram

```mermaid
flowchart LR
  E["Lab exporter fixed labels"] --> P["Prometheus lab :9090"]
  P --> S["Self scrape /metrics"]
  S --> P
  P --> H["Head/WAL/chunks_head/blocks"]
  H --> API["/api/v1/status/tsdb"]
  H --> PR["PromQL API"]
  API --> R["Lab report"]
  PR --> R
  N["Node/PVC telemetry (optional)"] --> R
```

A lab exporter can be an existing app with bounded labels. There is no need to write an unbounded cardinality generator.

### 19.3. Step 0 — Check Environment

```bash
prometheus --version
promtool --version

promtool check config /tmp/prometheus-self-lab.yml
```

Without a Prometheus binary, use an organization-approved lab or simulated analysis; **never install/start production software just for exercises**.

### 19.4. Lab Prometheus Configuration

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: bounded-exporter
    scrape_interval: 30s
    static_configs:
      - targets: ["127.0.0.1:9100"]
```

Conditions:

- Prometheus and test exporter share a network namespace so `127.0.0.1` works.
- A real exporter listens on `:9100` serving Prometheus exposition.
- The exporter uses no raw user/request IDs or unbounded labels.
- Lab TSDB path is isolated, never touching production.

### 19.5. Step 1 — Check Target Health

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus-self"}'

curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="bounded-exporter"}'
```

Self target and lab exporter must show `up=1` when networking/config are valid. Otherwise there is no baseline for Head analysis. `up=1` still does not prove disk health; this is a **transport check**.

### 19.6. Step 2 — Capture Head Series

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=prometheus_tsdb_head_series'
```

Record value, timestamp, instance labels, and version. Keep collecting samples for at least a few minutes to observe Head gauge changes.

### 19.7. Step 3 — Measure Sample Append Rate

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum without(type) (rate(prometheus_tsdb_head_samples_appended_total[5m]))'
```

Before at least two self-scrapes complete or in the first few minutes, the query may be empty/unstable; do not report ingestion rate=0 from an empty vector. Wait for samples or use an appropriate window.

### 19.8. Step 4 — Measure Series Creation and Removal

```promql
rate(prometheus_tsdb_head_series_created_total[5m])

rate(prometheus_tsdb_head_series_removed_total[15m])
```

Record Head series too, not just created/removed rates. Head removal may not appear during a short lab due to GC lifecycle; that is **not** an error.

### 19.9. Step 5 — Compare Scrape Gauges

```promql
scrape_samples_scraped{job="bounded-exporter"}

scrape_samples_post_metric_relabeling{job="bounded-exporter"}

scrape_duration_seconds{job="bounded-exporter"}
```

Answer yourself: what is the expected contribution of one 500-sample target every 30s? Around `500/30 ≈ 16.7 samples/s` when all scrapes succeed; that is an estimate, not forced to match TSDB total append since self-scrape and other sources exist.

### 19.10. Step 6 — Capture Cardinality API

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/status/tsdb?limit=10'
```

Record:

```text
headStats.numSeries
headStats.chunkCount
seriesCountByMetricName top 10
labelValueCountByLabelName top 10
memoryInBytesByLabelName top 10
seriesCountByLabelValuePair top 10
```

Verify `headStats.numSeries` is close to `prometheus_tsdb_head_series` around the same time, allowing small differences due to ongoing ingest/GC.

### 19.11. Step 7 — Test a Small, Bounded Label Count Increase

If authorized to modify the **lab exporter**: increase values of one test label from 2 to **10 fixed values** (no UUIDs per scrape). For example:

```text
demo_work_items{team="lab",zone="a"} 10
demo_work_items{team="lab",zone="b"} 20
...
demo_work_items{team="lab",zone="j"} 100
```

Expected:

- Distinct series for that metric rise from 2 to 10.
- `series_created_total` increases as new label sets are ingested.
- `head_series` may increase by more than 8 temporarily due to old series/other overheads; exact second-level equality is not required.
- `samples/s` rises slightly per interval, nowhere near 1000x.

Restore baseline if needed. Never simulate 1 million request IDs just to "prove" cardinality.

### 19.12. Step 8 — Test Increasing Frequency Without Changing Labels

In the lab, lower only the `bounded-exporter` scrape interval from 30s to 15s, keeping labels constant; check:

```text
Head series: approximately unchanged
Samples/s from job: approximately doubled (if exporter keeps samples/scrape steady)
Head chunks/WAL disk: may climb faster over time
```

Restore 30s after the test. Never alter production intervals just to generate charts.

### 19.13. Step 9 — Inspect Chunks and Blocks

```promql
prometheus_tsdb_head_chunks

prometheus_tsdb_head_chunks_storage_size_bytes

prometheus_tsdb_storage_blocks_bytes
```

If the lab has not run for a full block duration yet, `storage_blocks_bytes` may be tiny or absent; that is expected lifecycle behavior. Do not require waiting two full hours to pass if other checks succeed; mark block growth **NOT_YET_OBSERVABLE**.

### 19.14. Step 10 — Simulate Capacity on Paper

Suppose:

```text
Observed append: 20,000 samples/s
Retention:       7 days
Estimate:        1.5 bytes/sample compressed
```

Calculate:

```text
20,000 × (7 × 86,400) × 1.5
= 18,144,000,000 bytes
≈ 16.9 GiB compressed sample component.
```

Additional note: Head, WAL, index, compaction, and volume buffer still remain. Never recommend provisioning a PVC of exactly 16.9 GiB from that formula.

### 19.15. Step 11 — Inspect Process Memory/CPU

```promql
process_resident_memory_bytes
go_memstats_heap_alloc_bytes
rate(process_cpu_seconds_total[5m])
```

Correlate on the same timeline with Head series/chunks/sample rate; do not label a single multi-minute change a memory leak.

### 19.16. Step 12 — If Node/PVC Telemetry Exists

```promql
node_filesystem_avail_bytes{mountpoint="/data"}

kubelet_volume_stats_available_bytes{namespace="monitoring"}
```

Pick an **actual populated source** and exact matcher; if the lab lacks node exporter/kubelet metrics, record `NOT_AVAILABLE`. Never fill in fake zeros.

### 19.17. Step 13 — Check WAL/Compaction Failure Counters

```promql
increase(prometheus_tsdb_wal_corruptions_total[1h])

increase(prometheus_tsdb_compactions_failed_total[1h])

increase(prometheus_tsdb_head_truncations_failed_total[1h])
```

In a healthy lab, expect no failure events (0 or absent series depending on version); **never intentionally induce WAL corruption** to test. If Counters exceed 0, investigate with the administrator.

### 19.18. Step 14 — Test a Small Recording Rule

If authorized to administer the lab, add a simple recording rule recording `prometheus:head_series:count` from the self-metric and verify:

- `promtool check rules` PASS.
- The new series appears in queries after an evaluation interval.
- Append rate increases **minutely**, matching one recorded series per interval.

Never add hundreds of rules in production.

### 19.19. Step 15 — Build a Dashboard

At least seven panels:

1. Head series.
2. Created/removed series per second.
3. Appended samples per second (by `type` if present).
4. RSS/Go heap/CPU.
5. `chunks_head` and blocks bytes.
6. Disk/PVC available percentage.
7. WAL/compaction failures and self-target health.

Use legends identifying the **Prometheus instance**; avoid "All replicas" when measuring the load of one specific TSDB.

### 19.20. Step 16 — Record Report and Roll Back Lab

| Measurement | Baseline | After 2→10 values | After 30→15s interval | Notes |
|---|---|---|---|---|
| Head series | (Measure) | (Measure) | (Measure) | GC lag applies |
| Created series/s | | | | Counter |
| Removed series/s | | | | May not shift immediately |
| Samples appended/s | | | | Scales with frequency |
| Samples per scrape | | | | Not a Counter |
| Head chunks bytes | | | | Disk |
| Blocks bytes | | | | Blocks may not exist yet |
| RSS/CPU | | | | Correlation, not causation |
| PVC available | | | | If telemetry exists |

Restore exporter labels/interval and save the comparison without deleting a running TSDB. When runtime execution is unavailable, compute simulated numbers and mark **SIMULATED**, never claiming a runtime PASS.

### 19.21. Lab Passing Criteria

Learners must state accurately:

- Head series does not equal targets, historical total, or active-this-second series.
- Series created/s and removed/s are not measured with `rate(head_series)`.
- Samples/s is measured via Counter `head_samples_appended_total`, distinct from scrape Gauges.
- `status/tsdb` finds top metric names/labels, not process RSS.
- `storage_blocks_bytes` excludes WAL/`chunks_head`.
- Retention is not a hard volume cap; headroom is required.
- Alerts must observe each Prometheus process individually and include an external monitor when self-metrics disappear.

## 20. Twenty Exercises with Solutions

**Convention:** Metrics mentioned are from Prometheus TSDB **server mode** and self-scraped with clear instance labels unless stated otherwise. Numbers are hypothetical for analytical practice; no production data or executed command output appears here.

### 20.1. Exercise 1 — Is Head Series the Number of Series "Active" Right Now?

`prometheus_tsdb_head_series=500000` at 10:00. An exporter just stopped emitting 100,000 series, yet the Head gauge has not dropped. Is the exporter definitely still sending?

**Solution:** No. Series remain in **Head metadata** for some time after their last ingested sample, until GC/compaction. Check `up`/scrape samples, raw series timestamps, and Head creation/removal trends. Head series is also not the count of historical series across all blocks.

### 20.2. Exercise 2 — How Many Series Does One Metric Name Have?

Metric `http_requests_total` has label combinations:

```text
instance = 5 values
method   = 3 values
status   = 4 values
route    = 10 values
```

Assuming **every combination actually occurs**, calculate the series count for this metric.

**Solution:** `5 × 3 × 4 × 10 = 600 series`. If not all combinations materialize, the real count is **smaller** than the product. One metric name does not equal one series.

### 20.3. Exercise 3 — What Does Adding `request_id` Do?

Before deploy, `http_requests_total` had 600 series. The app adds `request_id` with 100,000 distinct values in 10 minutes. Why is this risky?

**Solution:** Each new value creates a new label set/series, driving `series_created_total`, Head metadata, WAL, and index up sharply; many series receive only one sample. Remove `request_id` from metric labels and use tracing/logs for request-level identity. Raising retention will not fix the cause.

### 20.4. Exercise 4 — Identifying Gauge vs Counter

Given:

```promql
prometheus_tsdb_head_series
prometheus_tsdb_head_series_created_total
prometheus_tsdb_head_samples_appended_total
```

Choose which metrics should use `rate` to measure new series/s and samples/s.

**Solution:** Use `rate(prometheus_tsdb_head_series_created_total[5m])` and `rate(prometheus_tsdb_head_samples_appended_total[5m])` (aggregating `type` when computing total). `head_series` is a Gauge; `rate` on it does not measure created/s and applies inappropriate reset correction.

### 20.5. Exercise 5 — Computing Throughput from Series and Interval

Suppose 120,000 active series each emit one sample every 15 seconds with no rejections. Calculate ideal samples/s.

**Solution:** `120,000 / 15 = 8,000 samples/s`. This is a scrape-schedule estimate, not a live measurement. With recording rules, OTLP, or changing targets, `head_samples_appended_total` may differ.

### 20.6. Exercise 6 — Shortening Interval Without Changing Head

A job has 90,000 series; scrape interval drops from 30s to 10s without changing labels or samples per scrape. By what factor does expected samples/s increase?

**Solution:**

```text
Before: 90,000 / 30 = 3,000 samples/s
After:  90,000 / 10 = 9,000 samples/s
Factor: 3x
```

Head series can remain steady, while WAL/CPU/disk throughput triples.

### 20.7. Exercise 7 — Can `rate(scrape_samples_scraped[5m])` Be Called Ingestion/s?

A dashboard uses:

```promql
sum(rate(scrape_samples_scraped[5m]))
```

labeled "samples ingested per second". Is this right?

**Solution:** **No**. `scrape_samples_scraped` is a Gauge of samples from the most recent scrape, not a cumulative Counter. Use the `head_samples_appended_total` Counter for append/s; to estimate scrape input per job, use samples-per-scrape and actual interval alongside health/relabeling context.

### 20.8. Exercise 8 — Different Sample `type` Values

`prometheus_tsdb_head_samples_appended_total` has `type="float"` and `type="histogram"`. How do you compute total samples/s per Prometheus process without merging two HA replicas?

**Solution:**

```promql
sum without (type) (
  rate(
    prometheus_tsdb_head_samples_appended_total{
      job="prometheus-self"
    }[5m]
  )
)
```

This drops `type` while **preserving** `instance`/`replica` labels, assuming they exist on self-metrics. Never use bare `sum(...)` without grouping and call the HA total one TSDB's throughput.

### 20.9. Exercise 9 — Sudden Spike in Head Removed/s

`prometheus_tsdb_head_series_removed_total` jumps by 500,000 within minutes, and Head series drops. Can you assert target discovery lost 500,000 series right then?

**Solution:** **No**. Head GC/compaction removes stale series in batches. Check `count(up)`, expected target inventory, append/s, created/s, and logs. A removal wave does not prove the app stopped emitting at that exact minute.

### 20.10. Exercise 10 — High Churn Despite Steady Average Head

Head series hovers around 200,000 all day, yet `rate(series_created_total[5m])` fluctuates at 400–600 series/s. Can the system be considered healthy just because Head isn't growing?

**Solution:** No. The app may be generating short-lived series that get GC'd, keeping median Head steady while WAL/GC/index/remote storage suffer churn. Inspect TSDB API top labels, deploy timeline, and created/removed rates; bound dimensions at the source.

### 20.11. Exercise 11 — What Does the TSDB Status API Reveal?

`/api/v1/status/tsdb` returns:

```json
{
  "seriesCountByMetricName": [
    {"name": "api_requests_total", "value": 500000}
  ],
  "labelValueCountByLabelName": [
    {"name": "request_id", "value": 420000}
  ]
}
```

Assuming these two fields come from a truncated response, what is the first conclusion?

**Solution:** This is a strong signal to **audit `request_id` on metrics**, though it does not by itself prove it is the sole cause of all 500,000 `api_requests_total` series; inspect actual label sets and time scope. `status/tsdb` finds top metric names/labels, not total Go heap attribution.

### 20.12. Exercise 12 — Calculating Compressed Sample Bytes

Prometheus ingests **25,000 samples/s** continuously for **7 days**. Estimate with **1.5 B/sample**. Calculate bytes and approximate GiB.

**Solution:**

```text
25,000 × 7 × 86,400 × 1.5
= 22,680,000,000 bytes
≈ 21.12 GiB
```

This is a **compressed samples estimate**, not total TSDB disk: metadata/index, WAL/`chunks_head`, compaction peaks, and buffer are still needed.

### 20.13. Exercise 13 — Retention and PVC Capacity

With a 300 GiB PVC, you want to apply the Storage docs recommendation of max 80% volume for retention size. What approximate value and nominal buffer should you pick?

**Solution:** `300 GiB × 80% = 240 GiB` for block size retention and `60 GiB` nominal buffer. This is only a heuristic; if WAL/`chunks_head`/compaction peaks exceed the buffer, risk of filling remains. Never treat `retention.size=240GiB` as a 240 GiB total disk ceiling.

### 20.14. Exercise 14 — Why Doesn't `storage_blocks_bytes` Equal Disk Used?

On a PVC:

```text
Total used:            90GiB
storage_blocks_bytes:  67GiB
chunks_head_bytes:      6GiB
```

Where can the remaining 17 GiB come from?

**Solution:** Possibly WAL/checkpoints, temporary compaction files, or other files on the volume/filesystem. Never assert the 17 GiB is **solely** WAL; measure the actual directories/volume. `storage_blocks_bytes` only measures persisted blocks.

### 20.15. Exercise 15 — CPU Gauge or Rate?

`process_cpu_seconds_total` increases by 150 CPU-seconds over 60 seconds without resetting. What is the average CPU core usage?

**Solution:** `150 / 60 = 2.5 cores` on average. Use `rate(process_cpu_seconds_total[5m])` for monitoring; never read raw Counter 150 as "150% CPU".

### 20.16. Exercise 16 — Does High RSS Alone Prove a Head Leak?

RSS grows 8 GiB → 12 GiB while Head series stays at 200,000 and append/s is flat. Grafana recently deployed a dashboard running 1000-series regex queries across 50 panels. What is a sensible investigation path?

**Solution:** Check query engine concurrency/duration, Go heap vs mmap/file-backed RSS, GC, and resource limits. Dashboard queries consume buffers/CPU; steady Head series leaves "cardinality leak" unsupported. Reduce query fan-out/refresh and run authorized profiling if needed.

### 20.17. Exercise 17 — `up=1` Yet WAL Corruption Increments

`up{job="prometheus-self"}=1`, while:

```promql
increase(prometheus_tsdb_wal_corruptions_total[1h]) > 0
```

is true. What should you do?

**Solution:** Treat it as a critical integrity warning; inspect logs/storage volume, snapshots/backups/HA, and data loss scope. `up=1` only means HTTP self-scrape succeeded, not that WAL is healthy. Never delete WAL to "reset the Counter".

### 20.18. Exercise 18 — `predict_linear` Early Warning

PVC available drops from 50 GiB to 44 GiB in 6 hours; an operator extrapolates linearly at 1 GiB/h and reports 44 hours to full. Should this be trusted unconditionally?

**Solution:** **No**. Retention/compaction create step jumps and can drop used space sharply when blocks expire. Linear forecasting is useful as a secondary warning, combined with **actual available bytes, ingest rate, WAL/`chunks_head` peaks, and retention policy**.

### 20.19. Exercise 19 — Two HA Replicas

Prometheus A and B both scrape the same 100,000 series; each has `prometheus_tsdb_head_series ≈ 100000`. A dashboard runs:

```promql
sum(prometheus_tsdb_head_series)
```

yielding 200,000. Does that mean 200,000 unique cluster-wide application series?

**Solution:** No. That is the sum of **Head series counts across two TSDB processes**, each storing **a duplicate copy** of the same logical source for HA. For per-TSDB capacity, keep `replica`/`instance` separate; for unique application series via global dedup, use the proper query/data model rather than summing self Head gauges.

### 20.20. Exercise 20 — Missing Self-Metric and Alert

The Prometheus process goes completely down, emitting no self-metrics for 20 minutes. Alert:

```promql
prometheus_tsdb_head_series > 1500000
```

does not fire. Does that mean the process is healthy?

**Solution:** **No**. When data is absent, the expression returns an **empty vector**, not 0, and will not fire. You need an external observer checking `up`/`/ready`/PVC/logs or an `absent_over_time` rule with exact selector and per-instance expected inventory evaluated **independently of the downed server**.

### 20.21. Synthesis Exercise — Two Shards, Two Replicas, Rising Head and Disk

A cluster has two shards, each with two HA replicas:

```text
Shard 0:
  A: Head 700k → 1.4M, samples/s 80k → 83k, RSS 9→15GiB
  B: Head 710k → 1.42M, samples/s 81k → 84k, RSS 9→15GiB

Shard 1:
  A: Head ~600k, samples/s ~75k, RSS ~8GiB
  B: Head ~605k, samples/s ~76k, RSS ~8GiB

Shard 0 replica PVCs: available dropped 25GiB → 15GiB
Shard 0 TSDB API: top metric api_requests_total;
                  labelValueCount request_path 500k
Prior deployment: app changed route template to raw URL.
```

**Questions:**

1. Diagnose the most likely root cause?
2. Did actual request traffic double?
3. Should we delete WAL or reduce retention to fix it?
4. Should we sum Head series across all four processes to report unique cardinality?
5. Mitigation and post-mitigation verification?

**Sample solution:**

1. Very likely the new instrumentation emits **high-cardinality `request_path`** with raw URLs, pushing `series_created/s` and Head up on both replicas of shard 0. Both replicas being hit points to the shared data source, not broken HA deduplication.
2. Samples/s only rose by ~3–4%, so you **cannot** conclude request traffic doubled; Head grew from many short-lived/new labels.
3. No. Deleting WAL loses data, and lowering retention only affects old blocks without removing new labels entering the Head. Fix instrumentation back to route templates or apply reviewed metric relabeling.
4. No. Summing Head counts across HA processes counts duplicates and does not represent unique application series.
5. Deploy a canary fix, confirm `rate(series_created_total[5m])` drops, Head series drops over time via GC/compaction, RSS/CPU/chunks/WAL growth stabilizes, and PVC headroom recovers or is appropriately expanded. Check `/api/v1/status/tsdb` to verify label-value explosion has stopped without dropping labels needed for alerts/SLOs.

**Passing criteria:** clearly separate **cardinality growth** from **sample throughput growth**, identify the source via API labels, fix the source without destroying storage, and measure each shard/replica individually.

## 21. Production Checklist, Summary, and References

### 21.1. Self-Scrape and Data Freshness Checklist

- [ ] Prometheus server has a job self-scraping `/metrics` per instance/process or monitoring equivalent.
- [ ] Self target `up`/`lastScrape`/`lastError` are checked; never treat `up=1` as full TSDB health.
- [ ] Each Prometheus shard/HA replica has distinguishing labels; never scrape a load-balanced Service mixing A/B self-metrics.
- [ ] An external observer or another Prometheus monitors `/ready`, restarts, disk, and missing telemetry.
- [ ] Dashboards distinguish **No Data**, **target DOWN**, and **value=0**.
- [ ] `cluster`/`replica`/`instance` labels are preserved on raw datasources when viewing per-TSDB state.
- [ ] Metric availability is verified per server vs Agent mode and version.
- [ ] `promtool check config` runs on the effective config without replacing Targets and API verification.
- [ ] Self-monitoring endpoints are protected against unauthorized access.

### 21.2. Head Series and Cardinality Checklist

- [ ] `prometheus_tsdb_head_series` is understood as a **Head series gauge**, not unique historical or active-right-now count.
- [ ] Do not use `rate(head_series)` to measure series created/s.
- [ ] Use `rate(prometheus_tsdb_head_series_created_total[5m])` to detect churn.
- [ ] Interpret `series_removed_total` knowing Head GC/compaction; do not assume target failure from removal spikes.
- [ ] Inspect Head trends over both short and long windows; do not alert on normal sawtooth cycles.
- [ ] When Head grows, use `/api/v1/status/tsdb` top metric names/label names/label pairs to investigate.
- [ ] Unbounded label values such as `request_id`/`user_id`/raw URL are controlled.
- [ ] Keep only analytically/SLO-useful labels; do not strip `job`/`instance` or source identity carelessly.
- [ ] `promtool tsdb analyze`/snapshot workflows are authorized for deep incidents.
- [ ] Do not repeatedly run unbounded cardinality API dumps against overloaded production servers.
- [ ] Head native histogram series/bucket entries are monitored if using native histograms.

### 21.3. Samples/s and Ingest Source Checklist

- [ ] Use `rate(prometheus_tsdb_head_samples_appended_total[5m])` to measure append throughput.
- [ ] Verify the `type` label/sample types on the running version; sum intentionally when totals are needed.
- [ ] Do not use `rate(scrape_samples_scraped[5m])` or `rate(scrape_samples_post_metric_relabeling[5m])` as samples/s.
- [ ] Understand samples **scraped**, **post metric relabeling**, **appended to Head**, and **remote-written** need not match.
- [ ] Check scrape interval and target inventory changes when samples/s shifts.
- [ ] Check recording rules, OTLP/remote-write receivers, and duplicate scrape jobs.
- [ ] Monitor ingest rejects: duplicate/out-of-order/too-old counters when supported by version.
- [ ] Do not equate TSDB sample counts with application event counts.
- [ ] With native histograms, remember one sample does not weigh the same as a float sample.
- [ ] Maintain short/long baselines for samples/s and alert budgets matched to instance capacity.

### 21.4. Chunks, WAL, and Blocks Checklist

- [ ] `prometheus_tsdb_head_chunks`/`...chunks_storage_size_bytes` are tracked separately.
- [ ] Understand `chunks_head_storage_size_bytes` measures **on-disk `chunks_head`**, not Go heap.
- [ ] Never use `Head chunks × fixed bytes` as a total disk model.
- [ ] WAL/corruption/checkpoint/head truncation failure metrics are included in dashboards/alerts when supported.
- [ ] Startup `prometheus_tsdb_data_replay_duration_seconds` is correlated with external readiness/disk IO.
- [ ] Never delete WAL/checkpoints/blocks to "free disk" or reset Counters.
- [ ] `prometheus_tsdb_storage_blocks_bytes` is understood as **persistent block bytes**, not total PVC used.
- [ ] `prometheus_tsdb_blocks_loaded`/`symbol_table_size_bytes` match actual version semantics.
- [ ] Compaction failures are alerted; logs and disk/permissions/storage checks have runbooks.
- [ ] Time/size retention comes from effective config/flags for the running version.
- [ ] Buffer is reserved for WAL/`chunks_head` and compaction peaks; never set retention size to 100% of PVC.
- [ ] Prometheus Storage warnings on non-POSIX/NFS and backup/snapshot consistency are reviewed.
- [ ] If using `/api/v1/status/tsdb/blocks`, recognize it as an experimental API per current docs.

### 21.5. RAM, CPU, Disk, and Sizing Checklist

- [ ] Monitor RSS, Go heap/runtime metrics, and container memory limits **without double-counting**.
- [ ] Understand memory-mapped pages affect RSS without equaling Go heap.
- [ ] Measure CPU via `rate(process_cpu_seconds_total[5m])`, in cores.
- [ ] Monitor query engine/rule group durations to separate read-path contention from ingest pressure.
- [ ] Use actual filesystem/PVC `available_bytes` on the exact mountpoint/claim holding TSDB.
- [ ] Collect disk IO/latency telemetry when volumes risk saturation.
- [ ] Capacity models from `samples/s × retention seconds × estimated B/sample` are **estimates only**.
- [ ] Models also account for index/labels, WAL/checkpoints, `chunks_head`, compaction peaks, and filesystem buffer.
- [ ] Size retention at 80–85% of allocated disk per Storage docs is only a starting point, adjusted to observed peaks.
- [ ] Cardinality growth, scrape frequency increases, and query concurrency increases are evaluated **separately**.
- [ ] When scaling shards, target partitions are genuinely split rather than just setting an external `shard` label.
- [ ] Growth projections and time-to-full alerts rely on sufficient historical data, not just a single `predict_linear`.

### 21.6. Alerts, Dashboards, and Readiness Checklist

- [ ] Grafana plots Head, churn, append/s, chunks, blocks, RSS/CPU, disk headroom, and TSDB failures.
- [ ] Dashboard legends/source labels distinguish each Prometheus process.
- [ ] Never use `sum(head_series)` across HA replicas as unique application series.
- [ ] Alert thresholds come from actual memory/disk/ingest budgets, not blindly copying 1,500,000 series.
- [ ] Appropriate `for` durations filter transient compaction/GC noise without hiding critical corruption.
- [ ] Alerts do not use `or vector(0)` to convert missing self-telemetry into healthy zeros.
- [ ] External checks detect Prometheus down when self-evaluated alerts cannot run.
- [ ] Prometheus rule evaluation duration and missed iterations are monitored.
- [ ] Recording rules do not inadvertently create excessive new series.
- [ ] Deployment/retention/restart annotations appear on dashboards to explain shifts.
- [ ] Storage incidents follow an approved backup/recovery plan before any destructive action.
- [ ] After remediation, compare trends of **created/s**, Head series, samples/s, RSS, disk available, and data quality.

### 21.7. One-Table Summary

| What you need to know | First metric/API to check | Interpretation pitfall to avoid |
|---|---|---|
| Current Head series | `prometheus_tsdb_head_series` | Does not equal unique historical or active-now series |
| Series created per second | `rate(prometheus_tsdb_head_series_created_total[5m])` | Do not replace with `rate(head_series)` |
| Series removal | `rate(...series_removed_total[15m])` | Do not blame entirely on missing targets |
| TSDB append samples/s | `sum without(type)(rate(...samples_appended_total[5m]))` | Does not equal scrape count or network bytes |
| Per-target scrape samples | `scrape_samples_post_metric_relabeling` | **Per-scrape** Gauge, not a Counter |
| Top metric/label cardinality | `/api/v1/status/tsdb` | Not Go heap attribution |
| Head chunk bytes | `prometheus_tsdb_head_chunks_storage_size_bytes` | On-disk `chunks_head`, not Go heap |
| Persistent block bytes | `prometheus_tsdb_storage_blocks_bytes` | Excludes WAL/checkpoints |
| WAL corruption | `prometheus_tsdb_wal_corruptions_total` | `up=1` does not prove integrity |
| Compaction failures | `prometheus_tsdb_compactions_failed_total` | When process is down, self-alerts lose data |
| Memory pressure | `process_resident_memory_bytes` + heap | RSS does not mean heap leak |
| CPU pressure | `rate(process_cpu_seconds_total[5m])` | Unit is cores |
| Disk headroom | Node/PVC `available_bytes` | Never use blocks bytes instead of disk used |
| Retention policy | Effective config + retention metrics | Not a hard cap on total volume |

### 21.8. Six Principles Never to Confuse

**1. Head series is cardinality in the Head, not write speed.** A series can emit hundreds of samples or just one sample before going stale. Measure `Head series` and `Head samples appended/s` side by side.

**2. Series churn differs from steady series count.** Head created/removed Counters can be high while the Head Gauge barely climbs due to short-lived series. That still carries real cost.

**3. Scrape samples are per-scrape Gauges; TSDB append is a Counter.** Use `rate` on Counters, never on `scrape_samples_scraped`. Account for recording rules and push sources if enabled.

**4. Blocks bytes is not total disk usage.** WAL, checkpoints, `chunks_head`, and compaction peaks require disk buffer; size retention does not guarantee the disk cannot fill.

**5. RAM and CPU pressure have multiple sources.** Head metadata/chunks, Go heap, mmap pages, compaction, rules, and queries all contribute. Never assume every RSS spike is a leak or every CPU spike is higher samples/s.

**6. Self-monitoring needs an external observer.** When Prometheus crashes, self-metrics and self-evaluated alerts vanish. Production needs external health and disk/PVC telemetry outside the failing TSDB itself.

### 21.9. Official Prometheus Documentation

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB layout for blocks/WAL/`chunks_head`, 2h blocks, WAL segments, compaction, disk capacity approximation, size/time retention, 80–85% headroom, backups, and filesystem limitations.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `metric_relabel_configs`, `storage.tsdb.retention`, and version-specific settings.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): TSDB path, WAL compression, retention flag deprecations, and runtime flags.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/status/tsdb`, `limit`, `headStats`, `seriesCountByMetricName`, `labelValueCountByLabelName`, `/api/v1/targets`, `/api/v1/status/config`, and experimental blocks status.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `irate`, `avg_over_time`, `predict_linear`, `resets`, `absent_over_time`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, evaluation timestamps, and staleness.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing PromQL and recorded series.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, labels/annotations, and alert evaluation.
- [Prometheus — Naming metrics and labels](https://prometheus.io/docs/practices/naming/): bounded cardinality design and metric units.
- [Prometheus — Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/): metric dimensions and stable instrumentation.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config`, `check rules`, `tsdb analyze`, and TSDB inspection tools.

### 21.10. Additional References on TSDB and Infrastructure

- [Prometheus TSDB source — Head metric definitions](https://github.com/prometheus/prometheus/blob/main/tsdb/head.go): definitions, types, and Help strings for `prometheus_tsdb_head_series`, `...series_created_total`, `...samples_appended_total`, and chunks/native histogram/WAL Counters; **match Git tag to your binary version**.
- [Prometheus TSDB source — DB metrics](https://github.com/prometheus/prometheus/blob/main/tsdb/db.go): `prometheus_tsdb_storage_blocks_bytes`, loaded blocks, compaction failures, and retention metrics; source code reflects implementation details that may change.
- [Prometheus TSDB format](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/README.md): persisted block/chunks/index/meta/WAL layout.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC/PV lifecycle and volume capacity.
- [Kubernetes — Resource management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): container memory/CPU limits and OOM behavior.

**Conclusion:** To monitor TSDB resources reliably, always examine **all three axes together**: *Head series and churn* for identity size and volatility, *samples appended per second* for actual write load, and *RAM/CPU/WAL/chunks_head/blocks/PVC* for endurance. All alerts and capacity plans must rely on **per-Prometheus-process data**, empirical thresholds, and end-to-end evidence—never on a single counter or gauge alone.
