# Designing a Health Dashboard for the Monitoring System

## 1. The Problem: When Monitoring Breaks, Who Catches It?

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus collects time series via scraping, service discovery, and relabeling; stores data in TSDB; evaluates PromQL, recording, and alerting rules; and integrates with Alertmanager, Grafana, and remote storage. Yet a monitoring system is only useful as long as **the monitoring pipeline itself is still working**.

For instance, at 10:00, the payments service Grafana dashboard still shows normal latency. At 10:12, on-call finally discovers that Prometheus lost Kubernetes API read permissions at 09:55; the charts were showing stale past samples. `up` for a few previously active targets still renders across the time range, Alertmanager received no new alerts, and the dashboard lacks any panel warning that **the monitoring feed was lost**.

A solid health dashboard must answer questions in order:

1. **Is the system alive?** Prometheus, Grafana, Alertmanager, Collector/Agent, remote backend, and query endpoint.
2. **Is data arriving?** Target inventory, scrape success rate, data freshness, completely missing series, and timestamps.
3. **Is data being processed properly?** TSDB ingestion, WAL, cardinality, query/rule evaluations, recording/alerting outputs.
4. **Are alerts reaching recipients?** Prometheus -> Alertmanager -> notification integration.
5. **Are history and the query path healthy?** Retention, storage, remote write queue, query latency/errors.
6. **If Prometheus/Grafana dies completely, does anyone else know?** A watchdog outside the failure domain.

**Definition of health:** never equate `process_up=1`, `up=1`, or a loading Grafana UI with users **receiving complete, accurate, and timely metrics and alerts**.

### Learning Objectives

After this lesson, you will be able to design a **meta-monitoring dashboard** separate from application dashboards, organize panels by operational action, write PromQL accurately with labels and intervals, detect **No Data** and data age, pinpoint bottlenecks across scrape/SD/TSDB/query/rules/remote write, select out-of-band external monitoring, build drilldowns and runbooks, conduct controlled canary and outage drills, and sign off against SLOs.

> **Scope:** Queries and metric names below follow common Prometheus and ecosystem conventions; exporters, Collector, Alertmanager, and Grafana may alter metric names or labels across versions. **Always verify actual metrics before deploying to production.** Never disrupt production monitoring merely to test dashboards.

## 2. Meta-Monitoring Mindset: Watching the Watcher

```mermaid
flowchart LR
    APP["Applications / exporters"] -->|"Metrics response"| P["Prometheus Server"]
    P -->|"Rules & alerts"| AM["Alertmanager"]
    AM -->|"Notifications"| ON["On-call"]
    P -->|"Remote Write"| RB["Remote backend"]
    G["Grafana"] -->|"PromQL"| P
    C["Collector / Agent"] -->|"OTLP or Remote Write"| RB
    W["Independent watchdog"] -->|"Blackbox checks"| G
    W -->|"Blackbox /ready + API"| P
    W -->|"Separate notifications"| ON
```

**Note:** An exporter returns HTTP responses to scrapes **initiated by Prometheus**. The watchdog must have **sufficiently independent storage, evaluation, and notification paths**; if everything shares the same node, PVC, or Alertmanager, a shared outage silences both monitoring and monitor-of-monitoring.

### Internal vs External Monitoring Layers

| Measurement Source | What It Measures | What It Cannot Guarantee |
| --- | --- | --- |
| Prometheus self-scraping `/metrics` | TSDB/head, query/rules process self-metrics | Cannot alert when Prometheus itself dies |
| A second Prometheus scraping the primary | Independent process availability, latency/metrics | Cannot ensure full data correctness without inventory |
| Blackbox probe from an independent zone | HTTP/TLS/DNS/network reachability of UI/API | Does not prove sample freshness or alert delivery |
| Grafana dashboard | Visual aggregation and decision-making | Unavailable if Grafana, datasource, or query path breaks |
| Synthetic/canary metrics | End-to-end telemetry continuity | Depends on canary generator and contract |
| Notification heartbeat | Signal reaching configured on-call target | Does not prove every service metric is complete |

## 3. Five Health Layers Along a Sample's Journey

```mermaid
flowchart TD
    T["1. Target existence / discovery"] --> S["2. Scrape success / sample freshness"]
    S --> I["3. TSDB ingestion / WAL / retention"]
    I --> R["4. PromQL & recording/alerting rules"]
    R --> O["5. Notification / query visibility"]
    I --> RW["Remote write / long-term query"]
    W["Independent monitor"] --> T
    W --> O
```

**Independent failure layers**:

- Target stays in inventory, scrape hits HTTP 403 -> `up=0`.
- Target disappears from discovery -> **no current `up` series exists**, not necessarily `up=0`.
- `up=1`, yet the exporter stops updating a custom metric -> the app is not necessarily healthy.
- Prometheus scrapes cleanly, yet rule evaluations time out -> alerts and recording data become unreliable.
- Prometheus TSDB writes fine, yet the remote queue stalls -> local and global views diverge.
- Alertmanager receives an alert, yet SMTP/webhook fails -> on-call never receives the page.
- Dashboard panel displays data, yet sample timestamps are stale -> viewers draw wrong conclusions.

Each scenario needs **different panels and tracing paths**, never collapsed into a single green "Healthy" badge.

## 4. Defining Platform Observability SLIs and SLOs

Appropriate **SLIs**, selected per operational contract:

| SLI | Observation Unit | Measurement Method | Example Target |
| --- | --- | --- | --- |
| Query API availability | External HTTP probes | Successful / total synthetic checks | >=99.9% per 30 days |
| Scrape success | Scrapes or target-time slots | `up`/scrape metrics with inventory | >=99.5% target-time slots |
| Data freshness | Age of representative metric sample | `time()-timestamp(metric)` | p99 age under 120s |
| Completeness | Expected targets/series with data | External inventory vs actual | Zero clusters lost > 5m |
| Rule availability | Evaluations succeeded / scheduled | Failure and missed iteration metrics | >=99.9% daily |
| Alert delivery | Synthetic alert -> delivery ack | End-to-end canary | Under 5m |
| Remote freshness | Sample age visible remotely | Sender timestamp + receiver query | p99 under 180s |
| Query latency | HTTP/PromQL latency | Server/query proxy histograms | p95 under 2s for query class |

**Thresholds are illustrative.** Before building panels, specify target scope/denominators, time horizons, regions, maintenance windows, **No Data** accounting, and on-call ownership.

### Why Separate Three Data SLIs?

1. **Liveness:** the pipeline responds.
2. **Freshness:** samples update recently.
3. **Completeness:** all targets and series **expected to exist** are present.

Measuring freshness only on surviving series misses a cluster losing all series. Measuring only `up` misses a vanished custom metric. Measuring query HTTP 200 misses incomplete data.

## 5. Who Reads the Dashboard and What Action Do They Need?

| Audience | First Question | Needed View |
| --- | --- | --- |
| On-call L1 | Is monitoring having a critical outage? | Contextual status, missing data, and runbooks |
| Prometheus platform SRE | Is the bottleneck scrape, TSDB, rules, or query? | Per-instance/job drilldowns, logs, node/PVC |
| Service owner | Are application SLIs measured accurately and completely? | Service/namespace coverage and freshness |
| Data platform | Is remote write / long-term storage lagging or dropping? | End-to-end delivery and retention |
| Incident commander | Which data is trustworthy right now? | Data validity banner and degraded capabilities |

**A good dashboard accelerates decisions**, not just displaying 40 charts. Put the most actionable signals at the top and drilldowns below.

## 6. Overall Layout: Four Display Tiers

```text
+------------------------------------------------------------------+
| ROW 1 — TRUST: Probe | Data age | Coverage | Alert delivery     |
+------------------------------------------------------------------+
| ROW 2 — COLLECTION: Up heatmap | Missing | SD | Scrape duration  |
+------------------------------------------------------------------+
| ROW 3 — PROM CORE: Ingest | Series | WAL | Rules | Query latency  |
+------------------------------------------------------------------+
| ROW 4 — DEPENDENCIES: Remote queue | AM | Grafana | PVC/CPU/DNS   |
+------------------------------------------------------------------+
```

### Visual Rules

- **Top row:** fits in one screen, renders **Unknown/No Data** visibly, never paints empty queries green.
- **Trends:** use time series when growth rate or volume matters.
- **Bottlenecks:** top-k tables or heatmaps with labels identifying targets/instances.
- **Missing:** actual vs expected table; never display 0 when measurements are absent.
- **Incidents:** annotate deployments, restarts, config reloads, and retention edits.
- **Navigation:** every panel links to drilldowns, logs, `/targets` / `/rules` pages, or runbooks.

## 7. Label Conventions for Multi-Prometheus Dashboards

Suppose you have labels:

```text
environment="prod" | "staging"
cluster="hcm-a" | "hcm-b"
replica="0" | "1"
job="prometheus" | "alertmanager" | "node-exporter"
instance="prometheus-0.monitoring:9090"
namespace="monitoring"
```

These are **examples**—do not assume every deployment sets them. `cluster`/`environment` may be attached by `external_labels`, remote write, or a query aggregator, and may be absent in local queries.

| Label | Purpose | Notes |
| --- | --- | --- |
| `cluster` | Identifies failure domain | Never drop in global aggregations |
| `replica` | Identifies HA copy | Never mix two TSDBs when debugging |
| `job` | Scrape target group | Not necessarily a business service name |
| `instance` | Single target endpoint | Pod/IP may change upon reschedule |
| `namespace` | Kubernetes scope | May be absent on bare metal |
| `remote_name`/`url` | Remote write queue | Version-dependent labels; inspect self-metrics |

**Never call `sum(up)` availability:** it counts currently up targets without an expected denominator and can double-count HA duplicates.

## 8. Grafana Variables: From Cluster Down to Instance

In Grafana, create **Query** variables backed by the Prometheus datasource:

| Variable | Query Type | Source / Label | Options |
| --- | --- | --- | --- |
| `datasource` | Datasource | Prometheus-compatible | Pick right backend |
| `cluster` | Label values | `cluster` label on `up`/inventory | Multi-value + All |
| `job` | Label values | `job` scoped by cluster | Multi-value |
| `instance` | Label values | `instance` scoped by job | Multi-value |
| `namespace` | Label values | `namespace` on service metrics | Optional outside Kubernetes |

```promql
up{cluster=~"$cluster",job=~"$job",instance=~"$instance"}
```

Grafana expands multi-value/All selections into regexes, so use `=~` rather than `=`. Validate that variables cannot leak cross-tenant access through the datasource. If a source metric lacks `cluster`, filtering `cluster=~"$cluster"` returns empty results; standardize labels or build a dedicated datasource panel rather than treating empty as 0.

Source: [Grafana Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).

## 9. Display Ranges, Step, and `$__rate_interval`

Inside a Grafana dashboard panel:

```promql
rate(prometheus_tsdb_head_samples_appended_total[$__rate_interval])
```

`$__rate_interval` is tailored for `rate()`/`increase()` and scales with step and scrape interval: conceptually `max($__interval + scrape_interval, 4*scrape_interval)`. Configure the **datasource scrape interval or Min step** accurately; if too short, `rate()` can return empty due to having only one sample.

### Never Use Grafana Variables in Rule Files

```promql
# Grafana panel:
rate(prometheus_tsdb_head_samples_appended_total[$__rate_interval])

# Recording/alerting rule in Prometheus:
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

Rule evaluation **has no Grafana macro** `$__rate_interval`. Also, setting Grafana auto-refresh to 5s against a 30s self-metrics scrape interval does not create six fresh real samples—it only increases query load against stale data.

Source: [Grafana — Use rate interval](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).

## 10. Tier-0 Signals: Checking Outside Prometheus

A dashboard querying Prometheus itself **cannot prove** Prometheus is healthy if Grafana cannot query it at all. Run an independent monitor:

```text
External Probe A:
  GET https://prometheus.example.invalid/-/ready
  TLS valid + HTTP 200

External Probe B:
  GET https://grafana.example.invalid/login
  TLS valid + expected HTTP response

External Probe C:
  POST/GET PromQL API query for a deliberately generated canary metric
  sample age and expected identity meet SLO
```

### Comparing Endpoints

| Endpoint | Verifies | Does Not Prove |
| --- | --- | --- |
| `/-/healthy` | Web handler/process alive | TSDB complete or all targets scraping cleanly |
| `/-/ready` | Server ready to serve traffic | Alerts reach on-call or data is complete |
| `/api/v1/query` | Query API responds | Expected series exist |
| `/metrics` | Self-metrics exposed | Fresh application data arriving |
| Synthetic canary SLI | End-to-end path verified | Every application series is intact |

External monitors should test the **real user path** (DNS, ingress, TLS, auth, query) alongside an internal path to isolate gateway failures from Prometheus failures.

## 11. Status Panels: Healthy, Degraded, Unavailable, Unknown

| State | Example Criteria | Action |
| --- | --- | --- |
| **Healthy** | Probes/queries OK, freshness & coverage within SLO, alert delivery healthy | Monitor |
| **Degraded** | One replica/queue impaired while serving continues; scrape failures above warning | Triage |
| **Unavailable** | Critical failure on query path or alert delivery | Page on-call |
| **Unknown** | Insufficient data to decide, datasource failure, missing inventory | Check watchdog |

**Unknown is not Healthy.** Never value-map null to 0 and color it green. With 100 targets, one business-critical target down while 99 minor targets stay up must never be masked by a 99% score.

## 12. Per-Panel Contract: Question, Data, Threshold, and Action

| Attribute | Example |
| --- | --- |
| Question | "Which cluster lost more than 10% of expected targets?" |
| Owner | Observability platform |
| Source | `up` and independent inventory metric |
| Window | 5m + current inventory |
| Unit | %, count |
| Missing data | Show Unknown and trigger independent alert |
| Threshold | Warning 2%, Critical 10% (illustrative) |
| Drilldown | Prometheus `/targets`, CNI/DNS logs, runbook |

If a panel turns red and the responder has no idea **what to check first**, that panel does not belong on the top row.

## 13. From Target Discovery to Coverage: Using the Right Denominator

### Current Target Health Table

```promql
up{job=~"$job",instance=~"$instance"}
```

`up=1`: target scraped cleanly on the latest sample. `up=0`: scrape attempted and failed. **A target dropped from discovery does not necessarily become `up=0`**; its series goes stale and disappears from instant vectors.

### Counting Only Currently Discovered Targets

```promql
count by (job) (up)

sum by (job) (up == bool 1)

100 * sum by (job) (up)
  / clamp_min(count by (job) (up), 1)
```

The third query measures **the percentage among currently discovered targets**, not coverage against true inventory. If a service expects 10 targets, 9 vanish from SD, and 1 stays `up=1`, this query reports **100%**!

### An Independent Denominator Is Required

Suppose the platform emits a dedicated inventory metric:

```text
monitoring_expected_target{
  cluster="hcm-a",
  job="checkout",
  instance="checkout-1.apps:8080"
} 1
```

This can come from a controller reading desired state **independently of the Prometheus discovery being audited**. Never generate expected inventory via `count(up)` from the very series that might disappear.

```promql
# Expected targets absent from current up series.
monitoring_expected_target
  unless on (cluster, job, instance) up
```

This example **only works when inventory and `up` share identical identity labels** without duplicate HA collisions. If `instance` changes with PodIPs, match on another stable `service`/`workload`/`target_id` contract instead of inconsistent identities.

## 14. Coverage Splits Into Discovery, Scrape, and Metric Presence

A health dashboard needs three numbers:

| Coverage | Denominator | Answers |
| --- | --- | --- |
| **Discovery** | Expected entities | Are all services/nodes being discovered? |
| **Scrape** | Discovered targets/attempts | Are HTTP scrapes and metric parses succeeding? |
| **Metric presence** | Expected SLI metric families | Is the service actually exposing required metrics? |

### Expected vs Discovered Example

```promql
sum by (cluster, job) (monitoring_expected_target)

count by (cluster, job) (up)
```

Both metrics must carry matching `cluster`, `job` labels and **avoid double-counting across HA scrapers**. If global queries read two replicas, deduplicate or pin one replica before counting.

### Missing Family Differs From Missing Target

A target at `up=1` may change instrumentation so `http_requests_total` disappears. To verify **a family on a known job**:

```promql
absent(http_requests_total{job="checkout"})
```

When zero series match the selector, `absent` returns one series valued at `1`. **It does not emit per-instance alerts for individual missing instances** while another instance still exposes the metric. Per-instance validation requires inventory vector matching or per-identity rules.

## 15. Scrape UP Panels: Down Table First, Ratio Second

### Currently Down Targets Table

```promql
up == 0
```

**Table** panel showing `cluster,job,instance,namespace`, sorted by outage duration (if backed by a recording rule), with data links to `/targets` and exporter logs. Pair with a **State timeline** panel for status transitions.

### Success Ratio per Job

```promql
100 * avg by (cluster, job) (up)
```

Because `up` is 0/1, `avg` over present instant series yields the UP percentage among discovered targets. It omits disappeared targets and **is not a time-based availability SLO**.

### Historical Target Ratio

```promql
100 * avg_over_time(up{job="node-exporter"}[1h])
```

This yields the ratio of **sampled scrape outcomes** over 1h per target while the series remains present. If the series disappears entirely, the query goes empty—never map empty to 100%.

## 16. Freshness Panels: Sample Age Is Not Event Age

### Age of Currently Present Samples

```promql
time() - timestamp(up{job="prometheus"})

time() - timestamp(http_requests_total{job="checkout"})
```

`timestamp(v)` returns the **timestamp of the sample read by the instant selector**, not the timestamp of the underlying business event.

### Two Easily Confused Cases

1. Prometheus scrapes the exporter normally while the exporter returns a **stale value** for a business gauge. Sample timestamp stays fresh; transport freshness is fine while **business event freshness is stuck**.
2. The series disappears completely past lookback/staleness; `time()-timestamp(metric)` **returns empty**, rather than an infinitely growing age.

If the app exposes a gauge `app_last_processed_event_timestamp_seconds` holding Unix event time:

```promql
# This is actual business event age from the metric value.
time() - app_last_processed_event_timestamp_seconds
```

Never use `time()-timestamp(up)` to claim application job logic is processing fresh events.

## 17. Dashboards Must Separate No Data, Stale, and Zero

| State | Example | Display |
| --- | --- | --- |
| Value = 0 | `up=0` from failed scrape, metric exists | Red / failed |
| No Data | Target vanished from SD, query empty | Unknown/Missing |
| Stale | Sample un-updated past threshold yet still queryable | Warning/Critical by age |
| Valid 0 | `queue_depth=0` and scrape succeeded | Green, backed by fresh timestamp |
| Evaluation error | PromQL HTTP error/timeout | Separate Query Error state |
| Maintenance | Pre-approved, time-bounded | Gray/Suppressed while still tracked in coverage |

Prometheus uses a **default lookback delta around 5 minutes** for instant vectors without explicit stale markers, though metrics do not always persist for a full 5 minutes. Staleness markers, explicit timestamps, and subquery semantics all play a role; avoid interpolating straight lines over missing gaps.

### Self-Checking a Known Labelset

```promql
absent(up{job="prometheus",instance="prometheus-0:9090"})
```

Suitable for **one strictly known identity**. It cannot auto-detect arbitrary new or vanished fleet members without an external inventory.

## 18. Scrape Duration: Tight Against Timeout Risks Data Gaps

```promql
scrape_duration_seconds{job=~"$job"}

scrape_timeout_seconds{job=~"$job"}

100 * scrape_duration_seconds{job=~"$job"}
  / clamp_min(scrape_timeout_seconds{job=~"$job"}, 0.001)
```

Display **p95/p99 per target/job** or top-k ratios, not just fleet-wide averages. `scrape_duration_seconds` records each observed scrape rather than a multi-scrape histogram; to get p95 over time per target:

```promql
quantile_over_time(
  0.95,
  scrape_duration_seconds{job="node-exporter"}[1h]
)
```

### Headroom

If scrape timeout is 10s while p95 scrape duration sits at 9.7s, any latency spike turns into scrape failures. Never inflate timeouts right up against `scrape_interval` to mask slowness; inspect endpoint payload size, CPU, networking, TLS handshakes, DNS, and scrape scheduling.

## 19. Scrape Samples: Payload Size and Source Quality

```promql
# Samples scraped before metric relabeling.
scrape_samples_scraped{job=~"$job"}

# Samples retained after metric relabeling.
scrape_samples_post_metric_relabeling{job=~"$job"}

# Samples filtered out, sharing the scrape target labelset.
scrape_samples_scraped - scrape_samples_post_metric_relabeling
```

### Suggested Displays

- **Top 10 targets by samples scraped:** spot exporters emitting millions of series.
- **Samples post-relabel trend:** catch unexpected relabel drop rule edits.
- **Scrape errors table:** correlate `up` with HTTP/relabel logs.
- **Request duration vs payload size:** inspect correlation without assuming payload size is always the sole cause.

Sample counts pre/post relabel **are not network bytes**, do not capture series churn cardinality directly, and do not prove business metrics are complete. Drops after relabeling still yield `up=1`.

## 20. Service Discovery: Track Source Changes, Not Just `up`

When Kubernetes API watches fail, Prometheus may stop seeing new targets or hold stale lists. Include discovery signals beyond `up`:

```promql
# Example self-metrics: verify exact metric and labels in live /metrics.
prometheus_sd_discovered_targets

# Some versions expose refresh failure counters:
increase(prometheus_sd_refresh_failures_total[10m])
```

**Not every discovery mechanism emits identical self-metrics.** For Kubernetes, check list/watch failure metrics, logs, and external inventory; generic refresh counters do not cover every streaming watch error.

### Recommended Panels

| Panel | Unit | Catches |
| --- | --- | --- |
| Discovered targets by `config`/mechanism | count | Did SD drop an entire group? |
| SD refresh errors and K8s watch failures | errors/10m | API/RBAC/network/timeout |
| Active vs expected targets | count/% | Disappeared namespace or cluster |
| Target churn | new/removed targets | Normal rollout vs discovery flapping |

When `up` stays constant while `prometheus_sd_discovered_targets` drops, immediately inspect selectors, relabeling, RBAC, DNS, node rescheduling, and Kubernetes API events.

## 21. Config Reload: "Prometheus Still Running" Does Not Mean New Config Loaded

Prometheus exposes reload metrics such as:

```promql
prometheus_config_last_reload_successful

time() - prometheus_config_last_reload_success_timestamp_seconds
```

`prometheus_config_last_reload_successful` equals 1 if the latest load succeeded and 0 if it failed. The timestamp gauge records **last successful reload time**, not the timestamp of the GitOps source commit.

### Do Not Alert Solely Because No Reload Happened Recently

A stable server untouched for weeks is **normal**; a large `time() - last_reload_success` is not an error by itself. Compare **desired config version/time** against runtime loaded config via ConfigMap hashes, deployment annotations, or external inventory.

### Sensible Panels

1. Last reload success per `instance`.
2. Desired release/version vs observed process version.
3. Time of last successful reload vs last GitOps change.
4. Active target/rule counts before and after reload.
5. Alert when `prometheus_config_last_reload_successful == 0` persists past a few minutes.

## 22. TSDB Ingestion: Samples/s Actually Written

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])

increase(prometheus_tsdb_head_samples_appended_total[1h])
```

If a server normally appending 40,000 samples/s suddenly drops to 4,000/s, possible causes include:

- Multiple targets dropped via discovery/network failure.
- Metric relabel edits dropping 90% of metrics.
- Exporters lowering sampling or stopping emission.
- Receiver/ingest pipeline dropping data.
- Genuine workload drop from autoscaling or maintenance.

**Do not alert on "ingest rate dropped 90%" without context on expected workload.** A dev cluster quiet on weekends differs from production. Annotate deployments and changes, group by cluster/job, and cross-check expected target counts.

### Head Append Rate Is Not Business Events/s

One HTTP Counter records one sample every 15s representing thousands of requests; `prometheus_tsdb_head_samples_appended_total` counts **TSDB samples**, not business requests.

## 23. Active Series, Cardinality, and Memory Pressure

```promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_series_created_total[5m])

rate(prometheus_tsdb_head_series_removed_total[5m])

process_resident_memory_bytes
```

### Useful Panels

- **Current active series:** Gauge/Stat per Prometheus instance.
- **Series created/removed per second:** catch churn from Pod hashes, URLs, or request IDs.
- **Memory vs active series:** plot on shared timelines to spot correlation without assuming strict linearity.
- **Series count vs ingestion rate:** steady samples/s paired with climbing series count suggests label explosion.
- **Top metrics by cardinality:** query `/api/v1/status/tsdb` or TSDB self-metrics where permitted and supported.

**A series removed from head does not automatically mean lost history**; head chunks follow lifecycle compaction. Never infer data loss solely from rising `head_series_removed_total`.

## 24. Memory: RSS, Head Chunks, and Query Peaks

Prometheus uses RAM for head/index structures, active queries, and remote-write caches/buffers.

```promql
process_resident_memory_bytes
process_virtual_memory_bytes
go_goroutines
```

In Kubernetes, pair with:

```promql
# Requires cAdvisor/container metrics scraped with matching labels.
container_memory_working_set_bytes{
  namespace="monitoring",
  container="prometheus"
}
```

### Do Not Confuse Memory Metrics

- Process RSS differs from container memory working set.
- OS page cache and mmapped TSDB chunks separate the two metrics.
- Memory limits are an **OOM cutoff**, not desired operating usage.
- Wide queries and large aggregations trigger **transient spikes** hidden by 1m downsampling.
- High cardinality can cause OOMs long before disks fill.

Display **RSS, container working set, memory limit, and OOM/restart events** alongside annotations for deployments or new scrape jobs. Never hardcode a 2Gi threshold for every Prometheus.

## 25. WAL, Head Chunks, and TSDB Blocks: Three Distinct Disk Consumers

```promql
prometheus_tsdb_wal_storage_size_bytes

prometheus_tsdb_head_chunks_storage_size_bytes

prometheus_tsdb_storage_blocks_bytes
```

### Why Three Panels?

| Component | Issues to Catch |
| --- | --- |
| WAL | Write buffering and crash recovery; grows with ingest/retention dynamics |
| Head chunks | Active head data and memory-mapped chunk size |
| Blocks | Compacted historical blocks governed by retention and compaction |

Actual filesystem usage also includes **metadata, local snapshots, temporary compaction artifacts, and overhead**. Never sum these three self-metrics as a substitute for `df`/PVC volume stats.

**WAL/head files are not wiped instantaneously on reaching retention limits**; cleanup follows TSDB cycles. When disks near capacity, follow proper volume expansion, cardinality reduction, or retention runbooks—never manually delete the `wal` directory.

## 26. PVC / Filesystem: Monitoring Free Disk With Expansion Headroom

On Kubernetes when kubelet volume stats are exposed:

```promql
kubelet_volume_stats_available_bytes{namespace="monitoring"}

kubelet_volume_stats_capacity_bytes{namespace="monitoring"}

100 * (
  1 -
  kubelet_volume_stats_available_bytes{namespace="monitoring"}
  /
  kubelet_volume_stats_capacity_bytes{namespace="monitoring"}
)
```

### Select Only Prometheus PVCs

If the monitoring namespace holds multiple PVCs (Grafana, Alertmanager, Loki), filter `persistentvolumeclaim` by **actual claim names** instead of assuming `prometheus.*`:

```promql
kubelet_volume_stats_available_bytes{
  namespace="monitoring",
  persistentvolumeclaim=~"prometheus-.*"
}
```

**Some CSI drivers do not expose kubelet volume stats**; No Data panels need fallback metrics from storage providers or node exporters—never interpret missing volume metrics as 0 bytes used.

## 27. Disk Growth, Capacity, and Time-to-Full

```promql
# Bytes changed per second over 6h; can go negative during cleanup.
deriv(kubelet_volume_stats_used_bytes{
  namespace="monitoring"
}[6h])

# Available bytes (for low-disk alerting).
kubelet_volume_stats_available_bytes{
  namespace="monitoring"
}
```

### Avoid Mechanical Extrapolation

TSDB disk usage fluctuates across compaction and retention cleanups; a naive 1h `predict_linear` can be wildly off. Reliable capacity forecasting spans multiple compaction cycles, workload seasonality, and actual growth trends.

Annotate **retention edits, new scrape jobs, releases, and new labels** on the dashboard to explain step changes in disk or series counts.

### Thresholds

80–85% PVC usage may work as a warning on small steady workloads, whereas 70% is already critical if growing 200Gi/day with hours left to resize. Prioritize **absolute headroom + growth rate + response time** over a rigid percentage.

## 28. Compaction / WAL Recovery: Metrics and Behavior to Remember

Version-dependent self-metrics:

```promql
increase(prometheus_tsdb_compactions_failed_total[30m])

increase(prometheus_tsdb_wal_corruptions_total[24h])

process_start_time_seconds
```

**Verify exact metric names on your version.** Some compaction/WAL errors surface only in logs or different metrics; missing error metrics never guarantees healthy TSDB.

### Key Restart Panels

1. Last process start time.
2. Pod/container restart counts and `OOMKilled` events.
3. Time from Pod start until `/-/ready`.
4. WAL replay logs/duration metrics if exposed.
5. Ingest and query gaps around restart windows.

**A single restart does not automatically imply data loss** because the WAL supports recovery; however, crash loops caused by disk/permission/memory issues halt scraping and cause data gaps.

## 29. Query API: Latency, Errors, and Correct Answers

### Latency Layers

```text
Grafana -> Ingress/TLS/Auth -> Query frontend (if present)
         -> Prometheus HTTP handler -> PromQL engine
         -> TSDB blocks/head -> response
```

**One aggregate p95 latency** cannot isolate whether the bottleneck sits in the proxy, engine, or storage. Split panels:

| Panel | Source | Catches |
| --- | --- | --- |
| Query HTTP 2xx/4xx/5xx rates | Gateway/server HTTP instrumentation | Auth failures, timeouts, overload |
| API p95 latency | HTTP handler histogram/summary if present | Query service SLO |
| Engine query duration | `prometheus_engine_query_duration_seconds` if exposed | Expensive PromQL |
| Concurrent queries | Prometheus engine self-metrics | Saturation |
| Synthetic fixed query | Independent watchdog | End-to-end latency and accuracy |

```promql
# Query throughput only when handler label matches your version.
sum by (code) (
  rate(prometheus_http_requests_total{
    handler=~".*/api/v1/query.*"
  }[5m])
)
```

Never rely solely on the query above as a detector; `handler` names vary or proxies omit per-path labels. HTTP 200 proves transport success, **not that expected data is intact**.

## 30. Query Load: Dashboards Themselves Can Overload the System

A meta-monitoring dashboard running 50 panels, each firing whole-TSDB regex queries every 5 seconds, can induce query saturation—defeating its own purpose.

### Guardrails

- Keep the top row to 4–6 panels backed by **cheap, well-scoped queries**.
- Use 30–60s auto-refresh for most health panels if SLOs permit.
- Set sensible step/resolution on 24h/7d trends instead of forcing 1s steps.
- Configure query limits, timeouts, and rate limits in datasources, proxies, or servers per version.
- Never run `{__name__=~".*"}` on every dashboard load to count series.
- Precompute repeated expensive aggregates with recording rules (after measuring rule cost).
- Check Grafana Query Inspector and Prometheus query logs whenever panels lag.
- Constrain `All` template variables in massive fleets to avoid query fanout spikes.

**Refresh rates must match SLOs, not decorative "real-time" refreshes.** Fast alerts belong in Prometheus/Alertmanager rules, not someone keeping a dashboard open.

## 31. Recording/Alerting Rules: Loaded Rules and Failures

Prometheus evaluates recording and alerting rules in groups, each using its own `interval` or global `evaluation_interval`.

```promql
# Rule evaluation failure rate.
rate(prometheus_rule_evaluation_failures_total[5m])

# Groups failing evaluations in 15m.
increase(prometheus_rule_evaluation_failures_total[15m]) > 0

# Missed evaluations due to slow evaluation.
increase(prometheus_rule_group_iterations_missed_total[15m])
```

**Never judge rule health solely by counting `ALERTS`.** A rule may fail to load, lose upstream input series, or evaluate late so alerts never fire on time.

### Two Failure Classes to Separate

| Failure | Impact | Where to Check |
| --- | --- | --- |
| Rule parse/load/reload failure | New rule set never applied | Config reload status, `/rules` API, GitOps state |
| Runtime evaluation failure/timeout | Missing recording points, delayed/missed alerts | Evaluation failures, missed iterations, duration |

Source: [Prometheus recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/).

## 32. Rule Evaluation Duration vs Interval

```promql
prometheus_rule_group_last_duration_seconds

prometheus_rule_group_interval_seconds

100 *
prometheus_rule_group_last_duration_seconds
/
clamp_min(prometheus_rule_group_interval_seconds, 0.001)
```

Build a **Top-10 groups table** sorted by duration/interval ratio. A group taking 28s inside a 30s interval signals danger even before throwing errors. If evaluation overruns into the next scheduled cycle, Prometheus **misses iterations**, creating gaps in recording rules.

### Notes

- Each group's `last_duration` is a **gauge of the latest run**, not a p95 histogram.
- For 1h p95 per group, use `quantile_over_time(0.95, prometheus_rule_group_last_duration_seconds[1h])`.
- Keep `rule_group` and `instance` distinct; summing ratios across unrelated groups makes no sense.
- Never lengthen `evaluation_interval` merely to hide heavy queries; that slows alert detection and coarsens recording data.

## 33. Rule Last Evaluation Time: Are Rules Still Running?

Useful across many versions:

```promql
time() - prometheus_rule_group_last_evaluation_timestamp_seconds
```

This reports **age since a rule group's last evaluation**, distinct from `last_duration`. If a 30s group shows an age of several minutes, the rule engine may be bogged down, the group disabled, Prometheus unavailable, or self-metrics stale.

### Proper Comparison

```promql
(
  time() - prometheus_rule_group_last_evaluation_timestamp_seconds
)
/
clamp_min(prometheus_rule_group_interval_seconds, 0.001)
```

Valid when both metrics share **identical labels for one-to-one vector matching**; verify on live data before alerting. Labelsets can vary across versions/backends—apply `on(rule_group,instance,...)` or normalize via recording rules if needed.

**No Data from a deleted rule group causes the metric to vanish entirely.** Cross-check an expected rule group inventory and `/api/v1/rules` to distinguish intentional removal from runtime failures.

## 34. Are Recording Rule Outputs Actually Fresh?

Rule engine success does not guarantee a recording rule emits data: the expression can evaluate to an **empty vector** if upstream metrics vanish.

Suppose the rule is:

```yaml
groups:
  - name: service-sli
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))
```

Panel:

```promql
job:http_requests:rate5m

time() - timestamp(job:http_requests:rate5m)
```

**When output disappears, the age query goes empty too.** Maintain an expected job/recording series inventory alongside rule evaluation status. Never force recording rules to zero on missing input unless metric semantics explicitly permit zero.

### Avoid Expensive Repeated Queries

If 30 panels independently compute `sum(rate(...[5m]))` over millions of series, a source recording rule cuts query cost. Yet recording rules also consume evaluation CPU and TSDB samples—budget and benchmark both sides.

## 35. Alerting Rules: Pending/Firing Does Not Equal Delivery

Prometheus produces synthetic series:

```promql
ALERTS{alertstate="pending"}

ALERTS{alertstate="firing"}

count by (alertname, severity) (ALERTS{alertstate="firing"})
```

**Limitation:** `ALERTS` contains only active pending/firing alerts—**zero rows does not mean zero problems**. Rules may be unloaded, queries empty, Prometheus dead, or alerts deduplicated downstream.

### Recommended Panels

| Panel | Displays | Investigates |
| --- | --- | --- |
| Firing alerts count | Stat by severity | Current incident volume |
| Pending alerts | State timeline | Alerts approaching `for` |
| Expected heartbeats | Inventory / last-seen | Are rules alive? |
| Rule evaluator failures | Counter increase | PromQL errors/timeouts |
| Alertmanager notification failures | Counter increase | Delivery failures |

**An alert firing in Prometheus has not necessarily notified on-call**—verify Alertmanager and external delivery.

## 36. Prometheus -> Alertmanager: Checking the Handoff Link

Prometheus pushes alerts to Alertmanager via HTTP API. Versions expose self-metrics covering discovered Alertmanager targets and notification requests:

```promql
# Exact names and labels vary by Prometheus version.
prometheus_notifications_alertmanagers_discovered

rate(prometheus_notifications_errors_total[5m])
```

**Verify against `/metrics` on your exact version.** Operator deployments or backend Rulers expose different self-metrics; never copy queries straight into production alerts without confirming presence.

### Separate Four Failure Points

1. Prometheus rule is not firing.
2. Rule fires, but Prometheus cannot reach Alertmanager (DNS/network/TLS).
3. Alertmanager receives it, yet routes, silences, or inhibitions drop/suppress it.
4. Alertmanager sends, yet the external receiver fails or lacks true acknowledgment.

Therefore `ALERTS` panels and `alertmanager_notifications_total` **cannot substitute for each other**.

## 37. Alertmanager: Active Alerts and Notification Delivery

Common metrics set:

```promql
alertmanager_alerts

rate(alertmanager_notifications_total[5m])

increase(alertmanager_notifications_failed_total[15m])

increase(alertmanager_alerts_invalid_total[15m])
```

**Check the `integration` label** to separate Slack, webhook, PagerDuty, or email where implemented.

### What Counters Cannot Tell You

Rising `alertmanager_notifications_total` confirms Alertmanager executed outbound notifications as instrumented; **it does not prove on-call read the page or that the external system processed it**. Zero active alerts can mean **no incidents—or a completely dead alert pipeline**.

Source: [Grafana — Meta monitoring for Alertmanager](https://grafana.com/docs/grafana/latest/alerting/set-up/meta-monitoring/).

## 38. Alertmanager HA: Cluster Health, Failed Peers, and Silence Integrity

For HA Alertmanager clusters:

```promql
alertmanager_cluster_members

alertmanager_cluster_failed_peers

alertmanager_cluster_health_score
```

Display **every Alertmanager instance** instead of just `max(...)`. If 3 members are expected and one node sees only 1 peer, suspect a network partition or gossip failure.

### Failure Modes

- HTTP port `9093` responds while gossip port `9094` is firewalled.
- Replicas diverge on silences or inhibitions due to unconverged gossip.
- Routing config is misconfigured on one replica.
- One integration goes down while others continue succeeding.

Combine Alertmanager/Grafana UI checks (if available), cluster self-metrics, config reload status, and policy-compliant **synthetic notification tests** for full verification.

## 39. Alert Delivery Canary: End-to-End, Without Self-Referential Loops

One pipeline verification method emits a periodic named **alert canary** routed to an authorized test receiver with acknowledgment:

```text
Canary generator (independent)
  -> synthetic metric/alert rule
  -> Prometheus evaluator
  -> Alertmanager
  -> test webhook receiver
  -> independent confirmation signal
```

### Canary Contract

| Attribute | Example |
| --- | --- |
| Frequency | Every 10 minutes |
| Expected delivery | Under 2 minutes |
| Alert label | `alertname="MonitoringDeliveryCanary"` |
| Route | Dedicated integration, never pages real on-call every run |
| Completion | Receiver confirms fresh ID/timestamp |
| Failure | Independent watchdog pages on-call after N failures |

**Canaries must never spam real on-call rotations.** Isolate routes, rate-limit runs, and enforce opt-in notification policies. Never intentionally fire real production SLO alerts just to test, and never treat Alertmanager HTTP 200 as full end-to-end delivery.

## 40. Remote Write: Backlog, Shards, and Receiver Lag

Prometheus Remote Write streams WAL samples through per-destination queues/shards to remote backends. Include at least:

```promql
prometheus_remote_storage_samples_pending

prometheus_remote_storage_shards

prometheus_remote_storage_shards_desired

prometheus_remote_storage_shards_max
```

### Panel for Stalled Delivery

```promql
# Age of latest sample successfully sent by queue.
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

**Note:** metric names/labels vary across Prometheus/Agent versions, and stopped remote writes can leave series stale. Small `samples_pending` **does not prove the receiver ingested and made data queryable**.

Source: [Prometheus Remote Write tuning](https://prometheus.io/docs/practices/remote_write/).

## 41. Remote Write: Never Mis-Sum Queues or HA Copies

With two destinations `remote_name="long-term"` and `remote_name="archive"`, each queue keeps separate backlog/timestamps. Across two Prometheus HA replicas sending to the same backend, queues diverge per `replica`.

### Good Summary Table

| Replica | Remote Destination | Pending Samples | Latest-Sent Age | Errors/Retries |
| --- | --- | ---: | ---: | --- |
| prometheus-0 | long-term | 1,000 | 30s | 0/5m |
| prometheus-1 | long-term | 4,000 | 120s | 5/5m |
| prometheus-0 | archive | 800 | 45s | 0/5m |

**Synthetic numbers.** A fleet-wide `sum(samples_pending)` helps gauge RAM capacity, but **hides which specific queue is nearing data loss**. Top-level health should surface worst-destination lag and break out by replica/destination.

### How Dangerous Is a Remote Backlog?

Per Prometheus Remote Write documentation, if a receiver stays down beyond the WAL retention window the sender holds, unsent samples can **be lost permanently**. Never promise infinite buffering or equate remote write HTTP ACKs with remote query visibility SLOs.

## 42. Remote Backend Freshness Differs From Sender Highest-Sent Timestamp

Sender metric:

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

tracks the latest sample timestamp acknowledged at send time. However:

- The remote backend may **ACK yet lag on indexing/querying**.
- Gateways may buffer data internally.
- Query frontends/caches may return stale data.
- Write relabeling may drop subsets of metrics before send.
- One heartbeat queue does not prove all service metrics arrive completely.

### End-to-End Test

Instrument a canary metric carrying explicit identity and timestamp, **query it directly from the remote datasource**, and compare the latest sample/value with the sender. Place two panels on the global dashboard:

1. **Sender delivery lag** (local Prometheus).
2. **Receiver visibility lag** (remote query API).

Having only one of the two leaves half the failure chain invisible.

## 43. Grafana: Reachable UI Differs From Healthy Datasource

Grafana may serve its shell/UI normally while the Prometheus datasource returns timeouts or HTTP 502. Separate the health checks:

| Component | Probe | Interpretation |
| --- | --- | --- |
| Grafana web/login | External HTTP/TLS probe | Ingress/UI alive |
| Grafana process `/metrics` | Self-scrape metrics if enabled | Backend Go process/requests |
| Datasource query | Synthetic PromQL via Grafana proxy | Auth, datasource, networking |
| Direct Prometheus query | Probe bypassing Grafana | Separates Grafana vs Prometheus failures |
| Dashboard render | Synthetic check on key panels | Variables, queries, permissions |

### Typical Scenario

Grafana UI returns HTTP 200 and direct Prometheus queries return HTTP 200, yet queries **via Grafana** hit HTTP 403: suspect datasource credentials, tenant ACLs, or Grafana proxy auth. Do not add Prometheus CPU when auth is broken.

### Avoid Circular Self-Monitoring Loops

Never rely on a Grafana alert rule querying Grafana's own datasource as the **only** alarm for Grafana outages. Maintain an independent evaluator and notification path.

Source: [Grafana — Meta monitoring](https://grafana.com/docs/grafana/latest/alerting/set-up/meta-monitoring/).

## 44. Grafana Self-Metrics, Datasource Errors, and Dashboard Provisioning

Depending on version, Grafana can expose metrics at `/metrics` when enabled. Watch:

- HTTP request rates, statuses, and latency.
- Datasource query requests and errors.
- Alerting evaluations and notification failures (if using Grafana Alerting).
- Plugin/backend performance.
- Process CPU, RSS, goroutines, and container restarts.
- Provisioning/reload errors from logs and APIs.

**Never copy a metric name absent from your installed build.** Check live `/metrics`, version, and plugin instrumentation before authoring panels; display "unsupported/unavailable" cleanly rather than fake zeros when uninstrumented.

### Careful Dashboard Placement

Do not store Grafana self-metrics solely in a Prometheus that Grafana cannot query during Prometheus outages and pretend that setup is independent. Route watchdogs directly to Grafana and use an independent health store.

## 45. OpenTelemetry Collector: Accepted, Sent, and Queued Points

When pipelines run OTel Collector/Agent:

```promql
# Common names; verify against your exact version.
rate(otelcol_receiver_accepted_metric_points[5m])

rate(otelcol_receiver_refused_metric_points[5m])

rate(otelcol_exporter_sent_metric_points[5m])

rate(otelcol_exporter_send_failed_metric_points[5m])

otelcol_exporter_queue_size
```

### Watch Three Stages

1. **Accepted:** Collector accepts metric points from SDKs/receivers.
2. **Sent:** Exporter delivers points to backend.
3. **Visible:** Backend queries surface fresh series and timestamps.

Accepted rising while sent drops to 0 -> debug exporter/queue/receiver. Sent rising while backend queries show nothing -> check tenant mapping, timestamps, pipeline transforms/filters, and indexing/query lag.

**Do not expect `accepted = sent` every exact second** due to batching, filtering, retries, histogram translation, or sampling. Compare over wide enough windows on matching units.

## 46. Agent Mode and Edge Clusters: No Local PromQL for Full Self-Inspection

Prometheus Agent scrapes and forwards via WAL, yet **does not provide full local TSDB querying, recording rules, or alerting rules like server mode**. Central dashboards cannot assume Agents expose `/api/v1/query`.

### Design Pattern

- Run an **independent scraper/monitor** collecting Agent health metrics.
- Watch Agent scrape/remote-write self-metrics where exposed.
- Track receiver visibility lag and expected cluster coverage remotely.
- During WAN outages, size Agent WAL buffers realistically against RPO—never promise infinite retention.
- If local paging at the edge is required during WAN splits, run an independent evaluator near the source.

**Central dashboards cannot distinguish a healthy disconnected edge from a dead edge during WAN splits**; the edge Agent may keep scraping locally while central backends stay blind until the link returns.

## 47. Prometheus HA: Two Replicas Are Not Automatically One Unified Source

```mermaid
flowchart TD
    T["Targets"] --> P0["Prometheus replica 0"]
    T --> P1["Prometheus replica 1"]
    P0 --> D0["TSDB / PVC 0"]
    P1 --> D1["TSDB / PVC 1"]
    D0 --> Q["HA-aware query / dedup"]
    D1 --> Q
    Q --> G["Global dashboard"]
```

### Mandatory Per-Replica Panels

| Goal | Query / Metric | Why |
| --- | --- | --- |
| Active replica count | Inventory vs `up{job="prometheus"}` | A lost replica can stay hidden |
| Per-replica scrape success | `avg by (replica)(up)` after source filter | Spots asymmetry between replicas |
| Per-replica head series | `prometheus_tsdb_head_series` | Prevents false summation |
| Per-replica rule errors | Evaluation failures / missed | Spots degraded ruler |
| Per-replica remote queue | Pending / lag | Catches one lagging HA writer |
| Per-replica readiness | Independent probe | Load balancers mask single down instances |

**Never `sum` `up` across two HA replicas and treat it as unique target count.** Deduplicate or preserve `replica` labels when comparing.

### Another Hazard

Round-robin Kubernetes Services send successive Grafana queries to alternating replica TSDBs, creating slight jitter on recent samples. HA queries should use HA-aware deduplication or intentional source pinning.

## 48. Federation: Tracking Data Freshness Across Tiers

With leaf -> regional -> global Federation:

```text
App/exporter --15s--> Leaf --60s--> Regional --120s--> Global
```

`/federate` snapshots instant vectors at scrape time rather than **copying full raw history**. Global views see sparser, multi-hop-delayed samples.

### Per-Hop Panels

```promql
# Is the federation scrape link up?
up{job=~"federate-.*"}

# How fresh is the federated metric at this tier?
time() - timestamp(job:http_requests:rate5m)
```

**Audit `honor_timestamps` and label propagation.** If parent tiers re-stamp timestamps on scrape, `time()-timestamp` looks falsely fresh even when leaf data is stale; carry an explicit source event timestamp metric to detect upstream stalls.

### Completeness

Global tiers need an **independent expected cluster/region list**. If cluster B loses every sample, `absent(metric)` stays silent while cluster A still emits it; compare actual vs expected inventory.

## 49. Kubernetes & Infrastructure Health: Where to Look When Prometheus Slows

Infrastructure dependencies:

| Component | Signals | Failure Impact |
| --- | --- | --- |
| Prometheus Pod | Restarts/OOM, Ready, CPU/RSS | Process crashes, slow startup |
| Node | CPU pressure, disk I/O, memory pressure | Rising scrape and query latency |
| PVC | Available/capacity, mount/attach errors | TSDB fails writes or recovery |
| DNS | Resolution failures/latency | Targets/API/remote write fail DNS |
| Kubernetes API | List/watch errors, 401/403 | SD drops targets |
| CNI / NetworkPolicy | Denied flows, packet loss/latency | Prometheus cannot scrape |
| TLS / certs | Expiry, handshake failures | Scrape/remote/auth breaks |

### Do Not Pick Root Causes by Chart Correlation Alone

Disk usage climbing alongside query latency does not prove disk caused the latency. Cross-check timestamps against WAL activity, compactions, query concurrency, node I/O, and logs before tuning.

## 50. Security of the Meta-Monitoring Dashboard Itself

Platform health dashboards often expose:

- Labels holding hostnames, IPs, node names, and service/tenant IDs.
- Remote write URLs, queue names, namespaces, and routing topology.
- Error logs, alert annotations, or links with query strings/tokens.
- Fleet-wide datasource selectors.

### Controls Required

1. Restrict Grafana folders and datasource ACLs per team.
2. Require authentication/authorization on Query APIs—never leave public.
3. Never embed credentials inside titles, tooltips, variables, or data links.
4. Never embed bearer tokens in URL links; rely on authenticated gateway sessions.
5. Keep PII and secrets out of metric labels.
6. Bound high-cardinality template variables like `pod`/`instance` and restrict `All` across isolated tenants.
7. Control who can edit panels, alert rules, annotations, and datasources.

**A health dashboard is a privileged operational tool revealing internal topology**, never an unauthenticated public status page.

## 51. Core Panel Design Table — From Symptom to Drilldown

| Row | Panel | PromQL / Source | Panel Type | Action |
| --- | --- | --- | --- | --- |
| Trust | External API probe | Watchdog `probe_success` | Stat | Check ingress/DNS/TLS |
| Trust | Last sample age | `time()-timestamp(metric)` | Stat/heatmap | Check stale/dropped metrics |
| Trust | Expected vs actual targets | Inventory `unless` `up` | Table | Debug SD |
| Trust | Synthetic alert delivery age | Ack metric from independent receiver | Stat | Debug Alertmanager |
| Collection | `up==0` top targets | `up` | Table | `/targets` & logs |
| Collection | Scrape p95 / timeout | `scrape_duration_seconds` | Heatmap/table | Exporter/network |
| Collection | Scraped vs post-relabel samples | Scrape self-metrics | Trend | Relabel/cardinality |
| Core | Samples appended/s | TSDB head append counter | Trend | SD/ingest |
| Core | Active series / churn | TSDB head metrics | Trend | Labels/pods |
| Core | WAL/blocks & free PVC | TSDB + kubelet | Trend/stat | Storage |
| Core | Rule duration / interval | Rule group gauges | Table | Slow queries |
| Core | Rule evaluation failures / missed | Rule counters | Stat/table | Ruler |
| Core | Query HTTP errors / p95 | Proxy & engine | Trend | Query tuning |
| Delivery | Remote samples pending / sent age | Remote self-metrics | Trend | Receiver/network |
| Delivery | Alertmanager delivery failures | AM metrics | Table | Routes/integrations |
| Delivery | Grafana datasource synthetic check | Independent probes | Stat | Datasource/ACL |

### Don't Cram 16 Panels Into One Row

Keep the Trust row to 4–6 glanceable panels fitting on one screen. Group remaining panels into collapsible rows with **data links** carrying target, cluster, and time range straight to drilldowns.

## 52. Grafana Provisioning: Dashboards Must Be Reviewable as Code

Health dashboards should live in GitOps/Provisioning/versioned APIs so un-audited manual edits never silently break alerts or panels.

### Minimal Provisioned Datasource Schema (Illustrative)

```yaml
apiVersion: 1
datasources:
  - name: Prometheus-Platform
    type: prometheus
    access: proxy
    url: http://prometheus-query.monitoring.svc.cluster.local:9090
    isDefault: false
    jsonData:
      timeInterval: 30s
```

**Do not apply this snippet verbatim to production Grafana:** configure tenants, credentials, TLS, and version-specific fields. Ensure `timeInterval` aligns with scrape interval so `$__rate_interval` computes valid windows.

### Source of Truth Standards

- Stable dashboard UIDs with version metadata and owner tags.
- Explicit datasource UID mapping per cluster and environment.
- Provisioned dashboard JSON reviewed via PR diffs like application code.
- Documented rationale/SLOs behind panel thresholds and alerts.
- Folder ACLs separated from public/share links.
- Consistent label/variable conventions across environments.
- Embedded "last verified" metadata and runbook links.

## 53. Lightweight Recording Rules for Dashboard Aggregates

Example rules covering **present Prometheus targets** (not claiming full inventory):

```yaml
groups:
  - name: monitoring-dashboard
    interval: 1m
    rules:
      - record: monitoring:scrape_targets_seen:count
        expr: count by (cluster, job) (up)
      - record: monitoring:scrape_targets_up:count
        expr: sum by (cluster, job) (up)
      - record: monitoring:scrape_discovered_success:ratio
        expr: |
          sum by (cluster, job) (up)
          /
          clamp_min(count by (cluster, job) (up), 1)
      - record: monitoring:tsdb_samples_appended:rate5m
        expr: |
          sum by (cluster, instance) (
            rate(prometheus_tsdb_head_samples_appended_total[5m])
          )
```

### Two Prerequisites

1. All source series must **carry `cluster`**. If local Prometheus omits it, `by(cluster)` lumps series into a blank label bucket; standardize labels first.
2. `monitoring:scrape_discovered_success:ratio` reflects **ratio among discovered targets**, not completeness against desired inventory. Name and describe panels explicitly so nobody misreads it.

### Validating Rule Files

```bash
promtool check rules ./monitoring-dashboard.rules.yml
```

This checks syntax only, not whether real input metrics exist or produce meaningful results under deployment labels.

## 54. Alerting Rules: Alerts You Should Not Omit

Examples using **common Prometheus metrics** with illustrative lab thresholds:

```yaml
groups:
  - name: prometheus-platform-critical
    interval: 1m
    rules:
      - alert: PrometheusConfigReloadFailed
        expr: prometheus_config_last_reload_successful == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus failed to load new configuration"

      - alert: PrometheusRuleEvaluationFailures
        expr: increase(prometheus_rule_evaluation_failures_total[5m]) > 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Prometheus rule evaluations failing"

      - alert: PrometheusRuleIterationsMissed
        expr: increase(prometheus_rule_group_iterations_missed_total[10m]) > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Rule group missed scheduled evaluations"

      - alert: PrometheusTSDBSeriesTooHigh
        expr: prometheus_tsdb_head_series > 1000000
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Active series exceeded planned capacity"
```

**These are not universal production thresholds.** `1,000,000` series is an example requiring benchmarking against memory, CPU, and PVCs. If a metric vanishes entirely, comparison expressions return **empty vectors** and stop firing; pair them with independent availability and inventory checks.

## 55. Alerting for Missing Sources: Avoiding the `absent` Trap

Simple alert for a **strictly known** Prometheus identity:

```yaml
groups:
  - name: independent-prometheus-watch
    rules:
      - alert: PrometheusMainMissing
        expr: absent(up{job="prometheus-main",instance="prometheus-main:9090"})
        for: 3m
        labels:
          severity: critical
        annotations:
          summary: "Primary Prometheus up series is missing"
```

**Place this rule in an independent Prometheus/evaluator**, never solely inside the primary Prometheus itself. It detects when a fixed identity disappears, with caveats:

- If `instance` changes across reschedules, update inventory or match a stable identity label.
- If any peer series still matches a broad selector, `absent` will not flag one missing replica/cluster.
- If the independent Prometheus also dies, nothing evaluates this rule; add an external watchdog for catastrophic domain loss.
- Still keep a separate `up=0` alert for reachable scrape failures:

```promql
up{job="prometheus-main"} == 0
```

**Missing and down are distinct alerts:** a target disappearing from discovery never produces `up=0`.

## 56. Safe Rollout Sequence for Meta-Monitoring Dashboards

Never launch a 50-panel dashboard and enable pages on every threshold simultaneously. Roll out incrementally:

```mermaid
flowchart TD
    A["Inventory stack, identities, SLA/SLO"] --> B["Standardize metric contract"]
    B --> C["External probes + expected inventory"]
    C --> D["Grafana top row with explicit No Data"]
    D --> E["Collection / TSDB / rules panels"]
    E --> F["Delivery: remote + Alertmanager"]
    F --> G["Test missing/down/stale/data gaps"]
    G --> H{"Any false-green / false-page?"}
    H -->|Yes| I["Refine queries/thresholds and retest"]
    H -->|No| J["Canary, GitOps, and on-call handoff"]
```

### Pre-Rollout

1. Document versions and topology of Prometheus, Operator, Grafana, Alertmanager, and Collectors.
2. Document owners, on-call rotations, retention, scrape/eval intervals, expected targets, and Alertmanager routes.
3. Inventory live self-metrics **from actual targets**; remove queries referencing unsupported metrics.
4. Document datasources, external labels, HA replica identities, and remote backend quirks.
5. Define **thresholds + duration + No Data behavior** per SLI.
6. Provision via source of truth with team peer review.

### During Canary

1. Run the health dashboard in staging or a small cluster first.
2. Reconcile top-level states manually against `/targets`, `/rules`, Alertmanager UI, and logs.
3. Run positive/negative drills against a **lab** instance/metric—never induce production outages.
4. Confirm `All` template variables do not trigger massive query fanouts.
5. Measure memory and query CPU overhead added by dashboard refreshes.
6. Verify runbook links and escalation paths.

### Post-Rollout

Observe across multiple scrape/evaluation cycles and at least one controlled deployment. Sign off only when the dashboard **catches simulated faults cleanly without noisy false positives under steady traffic**.

## 57. Lab A — Inventory and Health Panels for Three Prometheus Instances

**Simulated lab environment:**

```text
prometheus-0 (cluster=lab-a, replica=0) :9090
prometheus-1 (cluster=lab-a, replica=1) :9090
prometheus-2 (cluster=lab-b, replica=0) :9090

Expected instances from independent controller: 3
```

### Step 1 — Presence Query

```promql
up{job="prometheus"}

count by (cluster) (up{job="prometheus"})
```

### Step 2 — Independent Inventory (Illustrative)

```text
monitoring_expected_target{cluster="lab-a",job="prometheus",instance="prometheus-0:9090"} 1
monitoring_expected_target{cluster="lab-a",job="prometheus",instance="prometheus-1:9090"} 1
monitoring_expected_target{cluster="lab-b",job="prometheus",instance="prometheus-2:9090"} 1
```

### Step 3 — Find Identities Missing From Queries

```promql
monitoring_expected_target
  unless on (cluster, job, instance) up
```

### Acceptance

- With all three `up` series present, missing list is empty.
- If `prometheus-1` drops from discovery, missing list outputs instance 1.
- If `prometheus-1` remains scraped with `up=0`, **missing list stays empty** while the down table shows instance 1.
- If the inventory generator dies, monitor **inventory freshness**; otherwise stale expected entries vanish too.

**Question:** Can you derive expected count via `count(up)`? **No**, because the inventory's purpose is detecting targets missing from `up`.

## 58. Lab B — One Target Down, One Target Missing From Discovery

**Scenario:** Initially 4 targets under `job="checkout"`, all `up=1`.

| Target | New Situation | `up` Series |
| --- | --- | --- |
| checkout-1 | Healthy | 1 |
| checkout-2 | HTTP 500/timeout | 0 |
| checkout-3 | Dropped by SD | Absent from instant vector |
| checkout-4 | Healthy | 1 |

### Naive Calculation

```promql
100 * avg(up{job="checkout"})
```

Reports **2/3 = 66.7%** across the 3 discovered targets, missing the 4th expected instance.

### Contract-Accurate Calculation

Expected = 4, scraping OK = 2, one down, one missing.

```text
Discovered coverage = 3/4 = 75%
Scrape success among discovered = 2/3 ≈ 66.7%
End-to-end expected scrape availability = 2/4 = 50%
```

These are three distinct numbers and **all three matter**. Even when `avg(up)` hits 100% because broken targets vanished from SD, independent inventory flags the loss.

### Key Takeaway

Never use one success percentage panel to substitute for both discovery completeness and scrape quality. Always pair panels with their **exact denominator**.

## 59. Lab C — Designing a No Data Panel Instead of Coercing to Zero

Suppose you monitor recording metric `job:http_requests:rate5m{job="checkout"}`.

### Case 1 — Metric Value Equals 0

```text
Current timestamp: 10:00
Value: 0 requests/s
Source scrape: Healthy
Expected: checkout currently has zero traffic
```

This is a **valid zero** when business behavior allows idle traffic.

### Case 2 — Metric Has Zero Series

```text
Query response: empty vector
Possible causes: rule not evaluating, service missing, labels changed, idle traffic + broken instrumentation
```

Never force Case 2 into zero via:

```promql
# Never apply blindly to critical alerts.
job:http_requests:rate5m or vector(0)
```

`or vector(0)` emits a single unlabeled series when the left side is empty, **masking data loss** without emitting per-job or per-instance zeros.

### Proper Pattern

1. Value panel displays No Data visibly.
2. Presence panel uses `absent(job:http_requests:rate5m{job="checkout"})` for a known job.
3. Inventory panel checks against expected services.
4. Independent alert evaluator detects lost Prometheus or source instances.

**Acceptance check:** When disconnecting the lab metric source via approved controls, the panel must transition to **Unknown/Missing**, never green.

## 60. Lab D — Sample Age vs Business Event Age

An application exposes two metrics:

```text
app_heartbeat{service="payments"} 1
app_last_processed_event_timestamp_seconds{service="payments"} 1790000000
```

### Queries

```promql
time() - timestamp(app_heartbeat{service="payments"})

time() - app_last_processed_event_timestamp_seconds{
  service="payments"
}
```

### Simulated Scenario

Prometheus scrapes cleanly every 15s, yet the app last processed work 1 hour ago:

- Sample freshness of `app_heartbeat` is 0–15s.
- Event age of `app_last_processed_event_timestamp_seconds` is ~3600s.

**Conclusion:** the metrics pipeline is fresh while business processing is stuck. Never substitute `time()-timestamp(metric)` for `time()-metric_value` when the gauge value stores the event's Unix timestamp.

### When the Metric Disappears

If `app_heartbeat` drops out of instant vectors, the age query turns empty. Rely on independent presence/inventory checks rather than setting age = 0s.

## 61. Lab E — Slow Rule Group vs Evaluation Interval

Suppose:

```text
group A: interval 30s, last duration 12s
group B: interval 30s, last duration 28s
group C: interval 60s, last duration 8s
```

### Calculating Ratios

```text
group A = 12/30 = 40%
group B = 28/30 ≈ 93.3%
group C =  8/60 ≈ 13.3%
```

### Panel

```promql
100 *
prometheus_rule_group_last_duration_seconds
/
clamp_min(prometheus_rule_group_interval_seconds, 0.001)
```

**Group B needs urgent attention** even without active errors. If duration exceeds 30s, the next scheduled cycle may be skipped; inspect `prometheus_rule_group_iterations_missed_total`.

### Question

Can you judge all groups using `sum(group last durations) / sum(intervals)`? **No**, because groups evaluate independently on distinct schedules. Inspect per-group distributions and top offenders.

### Optimization Direction

Review rule expressions, input cardinality, lookback windows, regex matchers, and recording dependencies. Do not merely stretch `evaluation_interval` and delay alerting.

## 62. Lab F — Remote Write Queue Backlog and Visibility

Suppose two remote destinations exist:

| Destination | Pending Samples | Last Sent Sample Age | Remote Query Canary Age |
| --- | ---: | ---: | ---: |
| long-term | 2,000 | 30s | 45s |
| archive | 500,000 | 20m | 25m |

### Questions

1. Which destination faces data loss risk?
2. Can `sum(samples_pending)` prove all remotes healthy?
3. Does low last-sent age prove data is queryable remotely?

### Answers

1. **archive**: heavy backlog and 20m last-sent lag.
2. No—split by destination and replica; summing hides broken paths.
3. No—backends can ACK before data becomes queryable, or write relabeling may drop series.

### Sample PromQL

```promql
prometheus_remote_storage_samples_pending

time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

**Acceptance:** Query canary metrics **against the remote backend**, not only sender `sent` counters.

## 63. Lab G — Alert Delivery: Four Distinct Outcomes

A synthetic lab alert flows through:

```text
Prometheus rule
    -> Alertmanager API
    -> Route/group/inhibit/silence
    -> Test webhook receiver
    -> Acknowledgment event
```

### Distinguishing Outcomes

| Scenario | `ALERTS` | Alertmanager Received? | Receiver Ack? |
| --- | --- | --- | --- |
| Rule not evaluating | Absent / missing | No | No |
| Rule firing, HTTP link to AM broken | Firing | No | No |
| AM receives, intentionally silenced | Firing | Yes | No (expected if silenced) |
| AM sends and receiver acks | Firing | Yes | Yes |

**Do not page on every "missing Ack":** silences/maintenance are valid states when annotated with clear ownership.

### Lab Workflow

1. Create a canary alert routed to an authorized test receiver.
2. Ensure real on-call never gets paged.
3. Inspect `ALERTS`, AM API/status, and receiver acks.
4. Simulate missing acks to prove the **independent** watchdog alerts.
5. Record firing-to-ack latency for delivery SLOs rather than tracking counts alone.

## 64. Lab H — Total Primary Prometheus Outage Recovery Drill

**Perform only in sandbox/staging** with a dedicated test Prometheus and independent monitor. Never stop production Prometheus for training drills.

### Pre-Drill

- Record `prometheus-main` identity and external labels.
- Verify the independent monitor scrapes/probes the primary path.
- Ensure an independent test notification route is ready.
- Record expected targets/series and delay thresholds.
- Capture a baseline "healthy" dashboard snapshot.

### During Drill

Using an **approved lab method** to simulate network or process failure, observe:

1. Independent `up{job="prometheus-main"}` flips to 0 or vanishes.
2. `/-/ready` probe fails.
3. Grafana datasource queries report errors / No Data.
4. Local Prometheus stops emitting alerts; independent monitor pages via its isolated route.
5. Test Alertmanager/receiver catches the synthetic missing-monitor alert once threshold expires.

### Post-Recovery

1. Prometheus returns Ready, finishes WAL replay, and scrapes fresh samples.
2. Audit data gaps and series coverage from the outage window.
3. Recording rules resume output and alert delivery recovers.
4. Grafana queries return, showing **real historical gaps**.
5. Record RTO/RPO, root cause, and improvements—never interpolate graphs to cosmetically hide gaps.

**Acceptance:** Watchdog continues operating and alerting even while both primary Prometheus and Grafana fail, with zero circular dependencies.

## 65. Runbook A — Whole Dashboard Shows No Data or Grafana Returns 502

**Symptom:** Multiple panels go blank together, datasource error banners appear, or Grafana login fails to load.

### Three-Point Triage

1. Does the **Grafana frontend** return expected HTTP/TLS responses to external probes?
2. Can the **Grafana datasource proxy** connect and authenticate queries?
3. Does the **Prometheus API** answer a simple read-only query over an authorized internal path?

```bash
# Only in a lab or authorized endpoint; never log tokens.
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(1)'
```

### Interpretation

| Signal | Likely Cause | Next Step |
| --- | --- | --- |
| Grafana UI fails, Prometheus API healthy | Grafana/Ingress/TLS | Grafana logs, gateway, restarts/OOM |
| Grafana UI OK, datasource HTTP 401/403 | Token/RBAC/tenant | Datasource credentials and ACLs |
| Grafana UI OK, datasource 502/504 | Network/proxy/upstream | Service DNS, Pods, endpoints |
| Prometheus `/-/ready` fails | Process/TSDB startup | WAL replay, disk, memory |
| Prometheus `vector(1)` OK, metric panels blank | Metric selector/SD/labels/rules | Inspect `/targets`, `/rules` |

**Never value-map query errors to 0:** that represents "Unknown", not zero incidents.

## 66. Runbook B — High `up`, Yet an Entire Cluster or Service Vanished

**Symptom:** Aggregate scrape success sits at 99–100%, while application teams report missing metrics.

### Procedure

1. Fetch expected target/cluster/service inventory **outside `up`**.
2. Inspect active targets/series per `cluster,job,instance` on Prometheus.
3. Run `monitoring_expected_target unless on(...) up` using stable identities.
4. Inspect SD errors and `/service-discovery` / `/targets`.
5. Compare Pod/Service labels, namespace selectors, annotations, port names, and relabel configs.
6. Check Kubernetes API list/watch 401/403 errors and DNS/egress connectivity.
7. Under Federation, walk **leaf -> regional -> global** to isolate where series stopped.
8. After fixing, query critical business metric families directly—not just `up=1`.

### Trap

If inventory comes from the same broken Prometheus, both expected and actual disappear together -> dashboard stays "green". Host inventory in another failure domain or pull from an authoritative controller/API.

## 67. Runbook C — Samples Exist, Yet Freshness Breaches Threshold

**Symptom:** `up=1` and Grafana plots lines, while `time()-timestamp(metric)` climbs or canary heartbeats turn stale.

### Layer Isolation

1. **Scrape source:** check last scrape timestamp/duration; is the exporter emitting fresh values?
2. **Timestamp:** does the exporter emit explicit stale timestamps? Did `honor_timestamps` change?
3. **Application value:** is the metric a business-event timestamp gauge rather than just sample timestamp?
4. **Rule output:** is the recording group evaluating with non-empty inputs and fresh outputs?
5. **Federation:** is a parent tier scraping too infrequently, re-stamping, or dropping sources?
6. **Remote write:** are queue lag and receiver visibility age climbing?
7. **Grafana:** are time range, step, caching, and refresh settings valid?

**Never lengthen query lookback to "bring back old samples"** and call the dashboard healthy. That only stretches stale data visually. Surface a stale banner and fix the source.

## 68. Runbook D — Unusual Drop in Ingestion / Scrape Rate

**Symptom:** `rate(prometheus_tsdb_head_samples_appended_total[5m])` drops 80% while Prometheus remains Ready.

### Investigation Order

1. Target inventory counts: expected vs discovered.
2. Down `up` targets and scrape error messages.
3. Samples scraped vs post-metric-relabel to catch filter changes.
4. Service discovery updates and deployment events.
5. Exporter instrumentation edits (renamed or removed metrics).
6. Changes to scrape interval, relabeling, `sample_limit`, or `target_limit`.
7. CPU/network saturation, scrape timeouts, and process restarts.
8. For OTLP/Agent pipelines, inspect Collector accepted/sent/failed points and receiver errors.

### Distinguishing Legitimate Load Drops

Scheduled downscaling from 100 Pods to 10 Pods legitimately reduces samples/s. Pair expected inventory and maintenance annotations to prevent false positives without ignoring real drops.

## 69. Runbook E — Rapid Growth in TSDB Cardinality and Memory

**Symptom:** Active head series double, RSS climbs, queries stall, Pods hit OOMKill.

### Isolating the Source

1. Correlate growth timestamps with new metrics, Operator edits, or SDK deployments.
2. Measure `prometheus_tsdb_head_series` alongside created/removed rates.
3. Inspect top metric names/label pairs via TSDB status API where authorized and supported.
4. Look for `request_id`, raw URL paths, IP/tenant/Pod UIDs, or histogram bucket explosions.
5. Check `scrape_samples_post_metric_relabeling` and per-job sample rates.
6. Audit recording rules emitting high-cardinality outputs.
7. For OTLP, audit `promote_all_resource_attributes` and dynamic resource labels.
8. Correlate RSS, WAL/head size, and query concurrency.

### Remediation

Fix source instrumentation and allowlist label contracts first instead of blindly throwing RAM at it. When filtering via `metric_relabel_configs`, remember payloads still cross the network and never blindly drop SLI-critical metrics.

**Never delete TSDB/WAL on a live server to force immediate memory relief.** That risks data loss and breaks recovery.

## 70. Runbook F — Nearly Full Disk, TSDB Compaction, or WAL Errors

**Symptom:** High PVC usage, `no space left on device` logs, or compaction failures.

### Checklist

1. Confirm free filesystem space on the **exact PVC**; verify kubelet metrics work.
2. Break down space across blocks, WAL, head chunks, and local snapshots.
3. Review time/size retention settings, growth trend, and compaction schedules.
4. Compare active series/churn/appends after recent deployments.
5. Verify `--storage.tsdb.path` and actual volume mount source of truth.
6. Plan online/offline PVC resize per CSI and Operator workflow.
7. Verify availability of HA peers or remote backends prior to storage edits.
8. After recovery, query historical ranges and inspect compaction errors and WAL replay.

**Never manually delete WAL directories or block files while Prometheus runs.** Retention cleanup takes time and causes temporary disk amplification; shortening retention alone does not guarantee instant free space.

## 71. Runbook G — Slow Rule Groups or Missed Evaluations

**Symptom:** `prometheus_rule_group_last_duration_seconds` approaches interval, gaps appear in recording rules, alerts delay.

### Investigation Order

1. Inspect the top groups table by duration/interval ratio and labels.
2. Check missed iterations and evaluation failure counters against query spikes.
3. Open `/rules` or `/api/v1/rules` to inspect group evaluation health.
4. Audit PromQL expressions in slow groups: oversized lookbacks, wide windows, many-to-many joins, high cardinality.
5. Check TSDB head series, CPU/RAM/disk I/O, and query concurrency.
6. If rules evaluate against a remote query backend, inspect remote latency and caches.
7. Consider pre-aggregation via source recording rules or query restructuring.
8. Verify output freshness and alert timing afterward.

### What Not to Do

Do not just bump `evaluation_interval` or alert `for` to silence missed iterations; that slows outage detection and hides underlying data bottlenecks.

## 72. Runbook H — Alert Firing, Yet On-Call Receives No Notification

**Symptom:** `ALERTS{alertstate="firing"}` is active while no page reaches on-call.

### Pipeline Verification

1. **Which Prometheus** fired the rule, and are external labels valid?
2. Are there HTTP/TLS/DNS errors between `Prometheus -> Alertmanager`?
3. Did Alertmanager receive that exact alert identity?
4. Do routing matchers hit the expected receiver, or did silences/inhibitions suppress it?
5. How are `notifications_total` and `notifications_failed_total` moving per integration?
6. Are HA Alertmanager gossip peers healthy with identical configs?
7. What HTTP status does the external receiver return, and is there end-to-end acknowledgment?
8. Does the synthetic canary route still pass?

### Pitfall

Rising `alertmanager_notifications_total` does not prove a human read the page. Maintain response/ACK tracking without spamming humans during drills. If both Prometheus and Alertmanager go down together, the watchdog must alert through an independent channel.

## 73. Runbook I — Rising Remote Write Backlog or Lagging Global Dashboards

**Symptom:** Local queries show fresh data while remote backends or global Federation show stale data.

### Branching

**If using Remote Write:**

1. Inspect `samples_pending` and latest-sent timestamp age per `replica/remote_name`.
2. Check HTTP codes, receiver quotas/429s, TLS/auth, and network egress.
3. Compare desired vs max shards and sender memory pressure.
4. Check WAL retention/reader lag and whether old samples risk truncation.
5. Query the test canary from the remote backend to separate ACK from query visibility.

**If using Federation:**

1. Check `up` on federation links and `scrape_duration_seconds`.
2. Compare metrics across leaf, regional, and global tiers (labelsets and timestamps).
3. Audit multi-hop scrape intervals, `honor_timestamps`, and re-stamping.
4. Audit match selectors, recording rules, and expected cluster inventory.

**Never inflate retries/queues indefinitely or change dashboard steps** to cover missing data; pinpoint where samples stopped moving.

## 74. Runbook J — Meta-Monitoring Dashboard Triggers High Query Load and No Data

**Symptom:** Opening the Grafana meta-dashboard spikes Prometheus CPU, causes HTTP 503/504, and blanks out panels.

### Inspection

1. Grafana Query Inspector: which panel sends expensive queries or overly tiny steps/ranges?
2. Any `{__name__=~".*"}` or fleet-wide `count by` across all labelsets?
3. Is auto-refresh faster than scrape/evaluation intervals?
4. Do wide `All` regexes fan out across thousands of instances?
5. Are queries attempting accidental many-to-many `target_info` joins?
6. Are query duration, engine concurrency, and container CPU/RAM spiking?
7. Are repeated aggregates backed by recording rules?
8. Are datasource/query gateway rate limits and timeouts tuned properly?
9. After optimization, re-verify query API SLOs and panel accuracy.

### Shedding Load

Use sane refresh rates, scoped variables, recording rules for heavy recurring aggregates, lean top rows, and separate drilldowns. **Never strip out independent probes and critical alerts just to lower load.**

## 75. Self-Assessment Exercises (30 Questions With Answers)

### Exercise 1 — Prometheus Self-Scrapes With `up=1`: Is Monitoring Resilient?

**Answer:** Not yet. If Prometheus dies, it cannot evaluate or send alerts; you need an independent watcher, freshness/completeness checks, and end-to-end notification validation.

### Exercise 2 — What Do `/-/healthy` and `/-/ready` Measure?

**Answer:** Process/web health and readiness to serve HTTP traffic; they do not prove targets scrape completely, rules evaluate accurately, or alerts reach on-call.

### Exercise 3 — 10 Expected Targets, Only 1 Discovered With `up=1`: What Is `avg(up)`?

**Answer:** **100% among discovered targets** (1/1), whereas expected coverage is only **10%** (1/10). Detecting the 9 missing targets requires an independent inventory.

### Exercise 4 — How Do `up=0` and a Missing `up` Series Differ?

**Answer:** `up=0` means the target was scraped and failed; a vanished series can stem from lost SD, staleness, relabel drops, or label/query changes. Compare against expected inventory.

### Exercise 5 — Does `absent(metric)` Flag a Single Missing Instance While Peers Exist?

**Answer:** No. `absent(metric)` emits a series only when **zero matching series remain**, missing individual lost instances unless backed by an identity inventory.

### Exercise 6 — Does Low `time()-timestamp(up)` Prove the App Processes Fresh Events?

**Answer:** No. That measures scrape sample age, not business event age. With an application event-time gauge, compute `time()-app_last_processed_event_timestamp_seconds`.

### Exercise 7 — Are Value 0 and No Data Equivalent?

**Answer:** No. Zero can be a legitimate measurement; No Data means an observation gap. Never blindly coerce via `or vector(0)` just to keep dashboards green.

### Exercise 8 — Why Doesn't a 5s Grafana Refresh Force 5s Scrapes?

**Answer:** Dashboard refresh only triggers more PromQL reads without altering Prometheus `scrape_interval` or rule evaluation intervals, wasting query CPU.

### Exercise 9 — Where Should `$__rate_interval` Be Used?

**Answer:** Inside Grafana Prometheus panels for `rate`/`increase`; **never** in Prometheus recording/alerting rules, which require fixed durations.

### Exercise 10 — Should Multi-Select `job` Variables Use `=` or `=~`?

**Answer:** Use `=~"$job"` because Grafana formats multi-value selections as regex patterns; enforce datasource permissions/injection hygiene too.

### Exercise 11 — What Does `prometheus_tsdb_head_samples_appended_total` Count?

**Answer:** TSDB samples appended per second—not business HTTP requests or target scrapes.

### Exercise 12 — What Does Rising `prometheus_tsdb_head_series` Alongside Memory Suggest?

**Answer:** Growing active cardinality or label churn. Inspect series created/removed rates, sample rates, label edits, and deploys; never immediately assume data loss.

### Exercise 13 — Why Doesn't Summing WAL + Head + Blocks Metrics Equal PVC Usage?

**Answer:** PVC usage also includes metadata, compaction temp files, snapshots, and filesystem overhead, and metric scopes vary by version. Check real volume stats.

### Exercise 14 — Is `prometheus_config_last_reload_successful=1` From 30 Days Ago an Error?

**Answer:** Not by default. If config has not changed, 30 days is fine. Compare desired release/config hash against active runtime state.

### Exercise 15 — Rule Evaluation Duration = 29s on a 30s Interval: Is There Risk?

**Answer:** Yes—96.7% utilization leaves almost no headroom; monitor missed iterations and slow queries rather than masking it by raising the interval.

### Exercise 16 — A Rule Group Has Zero Errors, Yet Its Recording Metric Vanished: Why?

**Answer:** The expression may return an **empty vector** due to missing upstream series. Check recording freshness, expected inventory, rule status, and inputs.

### Exercise 17 — Does `ALERTS{alertstate="firing"}` Mean On-Call Was Paged?

**Answer:** No. It only shows Prometheus rule state; verify Prometheus -> Alertmanager -> routes/integrations -> receiver acknowledgment.

### Exercise 18 — Does Rising Alertmanager `notifications_total` Confirm Delivery SLO?

**Answer:** Not necessarily. It tracks outbound notification attempts/dispatches per instrumentation, not guaranteed end receipt or human reading; verify with synthetic acks.

### Exercise 19 — Can Alertmanager HA Have Healthy HTTP Yet a Cluster Partition?

**Answer:** Yes. Inspect `alertmanager_cluster_members`, failed peers, gossip health, and silences/configs; HTTP 9093 health does not guarantee gossip 9094 works.

### Exercise 20 — Does Remote Write `samples_pending=0` Prove Complete Remote Data?

**Answer:** No. The queue might be inactive, metrics missing, data relabeled out, or receiver ACKs outpacing query indexing. Verify latest-sent timestamps and remote query canaries.

### Exercise 21 — Do Sender Highest-Sent Age and Remote Visibility Age Differ?

**Answer:** Yes. Highest-sent reflects sender progress, while remote backends add their own ingestion, indexing, query, and cache lag.

### Exercise 22 — Two HA Replicas Each Hold 100k Active Series; `sum(head_series)` = 200k. Is That 200k Unique Logical Series?

**Answer:** No. That counts total footprint across two TSDB copies, not deduplicated logical series.

### Exercise 23 — Does 15s -> 60s -> 120s Federation Reconstruct 15s Resolution Globally?

**Answer:** No. `/federate` captures instant samples per parent scrape rather than copying raw history, losing short spikes and counter reset fidelity.

### Exercise 24 — Could a Dashboard Stay Green When `up` Series Vanish?

**Answer:** Yes, if panels coerce No Data into 0/healthy. Enforce Unknown/Missing visual states plus external watchdogs and inventory checks.

### Exercise 25 — A Collector Reports Accepted=100k and Sent=80k: Were 20k Definitely Lost?

**Answer:** Not yet clear; batching, queues, filters, or temporality can create instantaneous deltas. Inspect wider windows, queue growth, retries/drops, and remote queries.

### Exercise 26 — Grafana UI Loads Fine While Datasource Queries Fail With 403: Add Prometheus CPU?

**Answer:** No. HTTP 403 is an auth/authorization error; inspect datasource credentials, reverse proxies, and tenant ACLs.

### Exercise 27 — Does `absent(up{job="prometheus"})` Inside Prometheus Itself Guarantee Paging on Crash?

**Answer:** No. Once Prometheus dies, its rule engine stops evaluating. Host availability alerts on an independent monitoring stack and notification path.

### Exercise 28 — Should You Create 40 Panels Querying Every Series Every 5 Seconds?

**Answer:** No. Heavy query costs can cause self-DoS. Prioritize focused top rows + drilldowns, scrape-aligned refresh intervals, recording rules, and query limits.

### Exercise 29 — `/-/ready` Returns 200 While App Metrics Are 1 Hour Stale: What Is Health?

**Answer:** The process may be Ready while **data freshness fails SLO**. The dashboard must show Degraded or Unknown, never Healthy.

### Exercise 30 — What Must Meta-Monitoring Dashboard Acceptance Prove?

**Answer:** Accurate measurement of availability **and** freshness/completeness; clear distinction among missing/down/zero; drilldowns across scrape/TSDB/rules/remote/Alertmanager; independent detection when Prometheus/Grafana fail; and acceptable false positives and query overhead.

## 76. Health Dashboard Acceptance Checklist

### Architecture & Ownership

1. Are Prometheus, Agent, Collector, Alertmanager, Grafana, and remote backend topologies accurately documented?
2. Is it clear which datasource each environment's dashboard queries?
3. Does an independent watchdog monitor primary Prometheus outages?
4. Does the independent watchdog alert over a path outside the critical shared failure domain?
5. Does every health panel group have a clear owner, on-call rotation, and runbook?
6. Is Query API availability SLO defined via synthetic checks?
7. Does the freshness SLO cleanly separate sample age from business event age?
8. Does the completeness SLO rely on an independent expected-inventory denominator?
9. Is the alert delivery SLO tested end-to-end rather than stopping at Alertmanager HTTP API?
10. Are Maintenance, Unknown, Degraded, and Unavailable policies clearly documented?

### Labels, Variables, and Intervals

11. Do `cluster`, `replica`, `job`, and `instance` keep consistent semantics across datasources?
12. Do debugging views avoid summing/averaging HA replicas together?
13. Do multi-value / `All` template variables use `=~` instead of `=`?
14. Are `cluster` filters kept off metrics that lack that label?
15. Are datasource and query permissions isolated per tenant?
16. Do Grafana datasource `scrapeInterval` / Min step match Prometheus config?
17. Do `rate`/`increase` panels use `$__rate_interval` properly?
18. Do recording/alerting rules use fixed ranges without Grafana template variables?
19. Are panel refresh rates throttled sensibly relative to scrape/eval intervals?
20. Do query time ranges and steps fit underlying data resolution and retention?

### Target Discovery, Scraping, and Missingness

21. Is there an expected vs discovered targets table per cluster/job?
22. Is `up=0` cleanly separated from a vanished `up` series?
23. Does total source/inventory loss render as Unknown?
24. Do teams know `absent()` detects an empty selector, not individual missing members?
25. Does a target scrape-error table include full label identity and `/targets` links?
26. Are scrape durations compared against timeouts, including historical p95?
27. Are samples scraped compared before and after metric relabeling?
28. Are service discovery refresh and list/watch errors tracked?
29. Is discovered scrape success distinguished from expected target coverage?
30. Are critical targets protected from being masked by large-fleet averages?
31. Is essential SLI metric-family presence checked alongside target `up`?
32. Can operators trace missing service data to labels, SD, relabeling, or ports?

### Freshness and Data Correctness

33. Do `time()-timestamp(metric)` panels track both sample age and missing series?
34. Do business event timestamp gauges use `time()-metric_value` where appropriate?
35. Are `or vector(0)` coercions avoided on critical panels so No Data never turns green?
36. Are deployments, config reloads, and restarts annotated for label/resolution changes?
37. Are staleness/lookback behaviors and gaps kept visible when targets disappear?
38. Does a canary metric flow end-to-end through collection and querying?
39. Under Federation, are freshness and completeness checked across leaf -> regional -> global?
40. Under Remote Write, are sender progress and remote visibility separated?

### Prometheus Core / TSDB and Querying

41. Are samples appended/s and capacity baselines tracked per cluster?
42. Are active series and series created/removed rates visible?
43. Are RSS, container memory working set, and OOM/restart events displayed?
44. Are WAL, head, and blocks sizes shown alongside real filesystem/PVC free space?
45. Are disk growth trends, headroom, resize procedures, and retention policies documented?
46. Are TSDB compaction and WAL errors monitored via live metrics and logs?
47. Are process startup, WAL replay, and `/-/ready` checked rather than Pod Ready alone?
48. Are Prometheus query HTTP 4xx/5xx and p95 latencies tracked via valid routes/labels?
49. Does a synthetic PromQL API probe run independently of Grafana?
50. Are query concurrency, expensive regexes, and dashboard datasource load capped?

### Rules and Alert Delivery

51. Are config reload success and desired-vs-runtime versions surfaced?
52. Are rule evaluation failures and missed iterations tracked?
53. Are group durations/intervals displayed with a top-expensive-groups table?
54. Are rule group last evaluation times checked against an expected groups inventory?
55. Are recording rule outputs independently verified for freshness and presence?
56. Is firing `ALERTS` state kept distinct from Alertmanager notification delivery?
57. Are Alertmanager notification failures, invalid alerts, and routes/silences monitored?
58. In HA Alertmanager setups, are peer counts, failed peers, and gossip tracked?
59. Are synthetic alert delivery canaries paired with receiver acknowledgments?
60. Does an external paging path remain intact if both Alertmanager and Prometheus fail?

### Remote, Grafana, and Rollout

61. Are remote write pending samples, shards, and last-sent age tracked per destination?
62. Is a remote backend canary queried to measure visibility lag?
63. If running OTel Collectors/Agents, are accepted/sent/failed points and queues tracked?
64. Is Grafana UI HTTP 200 separated from datasource query health?
65. Are dashboards provisioned from source control with stable UIDs and owners?
66. Do panels and thresholds include runbook links and target-level drilldowns?
67. Have missing, down, stale, and alert-delivery lab tests passed safely in staging?
68. Have simulated Prometheus/Grafana outages in staging proven the independent watchdog alerts?
69. Were query load, false positives, and No Data verified prior to turning on production alerts?
70. Will sign-off happen only when **healthy means fresh, accurate, and complete data**, Unknown never masks as Healthy, and monitoring failures cannot fall silent?

## 77. Conclusion: Only Call It "Healthy" When Data Is Measured and Trustworthy

A monitoring system's health dashboard should never stop at CPU, RAM, one `up` tile, or a Ready probe. Observability platform survival spans five layers:

1. **Existence:** Prometheus, Grafana, Alertmanager, Collectors, and query paths operate cleanly under independent watchdogs.
2. **Collection:** Expected targets are discovered, scrapes succeed, and critical metric families appear.
3. **Data quality:** Samples are fresh with accurate timestamps and labels; gaps and No Data render visibly rather than green.
4. **Processing:** TSDB, WAL, compaction, cardinality, rule evaluations, and PromQL remain unsaturated and complete.
5. **Delivery:** Alerts reach receivers and on-call, remote backends serve timely queries, and Grafana renders truth.

A strong operating flow:

```text
Independent watchdog  --> Health, alert delivery, and data trust
         |
         v
TOP ROW: Probe | Freshness | Coverage | Notification
         |
         v
Scrape/Discovery --> TSDB/Rules/Queries --> Remote Write/Alertmanager
         |
         v
Actionable drilldowns + runbooks + SLO/owner
```

**Decision rule:** Whenever a panel goes empty, ask "missing source or zero incidents?" before painting it green. Whenever an alert fires, ask "do we have delivery acknowledgment?". Whenever Prometheus dies, ask "which surviving watchdog reports it?". Whenever a remote sender reports success, ask "do remote queries see the new sample yet?".

Sign off on the dashboard only once it provides **fault detection, root-cause localization, end-to-end verification, and zero hidden gaps**. Calibrate all SLOs and thresholds against your real topology and resources.

### Official Documentation and References

- [Prometheus — Monitoring basics and concepts](https://prometheus.io/docs/introduction/overview/)
- [Prometheus — Data model and metric labels](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus — Querying basics: lookback and staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Querying functions: rate, increase, absent, timestamp, quantile_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Recording rules: evaluations, missed iterations and validation](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules and synthetic ALERTS series](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Configuration and self-scrape](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Storage: TSDB, WAL, head chunks, compaction and retention](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Remote Write tuning: queues, shards, pending samples](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Management API: healthy and ready](https://prometheus.io/docs/prometheus/latest/management_api/)
- [Prometheus — HTTP API: query, rules, targets, TSDB status](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Federation: hierarchy, timestamp and sample density](https://prometheus.io/docs/prometheus/latest/federation/)
- [Prometheus — Security model: Prometheus and exporters](https://prometheus.io/docs/operating/security/)
- [Grafana — Prometheus template variables and rate interval](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/)
- [Grafana — Prometheus data source troubleshooting](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/)
- [Grafana — Meta monitoring for alerting and Alertmanager](https://grafana.com/docs/grafana/latest/alerting/set-up/meta-monitoring/)
- [Grafana — Provision Grafana](https://grafana.com/docs/grafana/latest/administration/provisioning/)
- [OpenTelemetry — Collector observability and configuration](https://opentelemetry.io/docs/collector/configuration/)
- [Kubernetes — Volume monitoring and Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — Configure startup, readiness and liveness probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Prometheus Operator — Monitoring Prometheus, runbooks and mixins](https://prometheus-operator.dev/)
- [Prometheus — Official Prometheus mixin alerts and recording rules](https://github.com/prometheus/prometheus/tree/main/documentation/prometheus-mixin)
