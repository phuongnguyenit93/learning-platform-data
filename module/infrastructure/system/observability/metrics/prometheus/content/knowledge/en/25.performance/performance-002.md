# Active Series, Samples per Second, and Memory Consumption

A Prometheus instance is using 3 GiB of RAM and ingesting around 5,000 samples/second. After a deployment, RAM climbs to 6 GiB, yet the sample/second rate stays nearly flat. What happened? The application may have added a `request_id` label that raised the **number of distinct series**, or new series are continuously created and deleted, raising **series churn**. Conversely, shortening `scrape_interval` from 30 seconds to 15 seconds can nearly double samples/second while Head series count barely changes. If a heavy PromQL query causes large amounts of data to be held temporarily in memory, RAM climbs even when both TSDB quantities remain stable.

To operate Prometheus performance effectively, you must analyze **all three simultaneously**:

1. **Active series count** — how many label sets must be tracked, driving index, Head, and chunk costs?
2. **Samples ingested per second** — the ingestion throughput through appends, WAL/chunks, and processing work?
3. **Memory consumption** — actual process/container RAM, Go heap, Head/index, memory-mapped chunks, caches, queries, and other buffers?

This lesson belongs to the **Performance** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. The content builds on scrape architecture, discovery, relabeling, and metric design through TSDB, recording/alerting rules, PromQL, Grafana, and cardinality control. **There is no universal formula like "1 time series = X bytes of RAM" across all versions, workloads, and environments**: estimating requires measuring series, samples, churn, and memory consumers together.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **metric name**, **labelset/time series**, **sample**, and **scrape target**.
2. Explain why `prometheus_tsdb_head_series` represents **series managed by the Head**, not `up=1` targets or all series across historical blocks.
3. Calculate ingestion rate using `rate(prometheus_tsdb_head_samples_appended_total[5m])`, aggregating properly across labels when the metric carries `type`.
4. Compare **scraped** samples, samples **post metric relabeling**, and **actually appended** samples without mistaking a Gauge value for samples/second.
5. Use the `created_total` and `removed_total` Counters to detect **series churn**, especially when total Head series is not growing.
6. Distinguish **process RSS**, **Go heap allocated/in-use**, **container memory**, and disk/WAL; understand why they do not follow a simple linear relationship.
7. Predict sample throughput from series count and `scrape_interval` under explicitly stated assumptions.
8. Identify the impact of high-cardinality labels, native histograms, recording rules, scrape failures, and query load.
9. Design a Grafana dashboard, baseline, conditional alerts, and a RAM/ingestion investigation runbook.
10. Evaluate load-reduction measures targeting the true root cause without losing metrics or blinding alerts.

## 2. Three Quantities, Three Different Questions

| Quantity | Question | Metric or measurement source | Unit |
|---|---|---|---|
| **Head series** | How many series identities is the TSDB Head currently tracking? | `prometheus_tsdb_head_series` | series |
| **Sample append rate** | How many samples are being appended per second? | `rate(prometheus_tsdb_head_samples_appended_total[5m])` | samples/s |
| **Resident process memory** | How much resident RAM does the Prometheus process occupy? | `process_resident_memory_bytes{job="prometheus"}` | bytes |
| **Go heap allocated** | How many bytes are currently live-allocated on the Go heap? | `go_memstats_heap_alloc_bytes`, if exposed by exporter/version | bytes |
| **Container memory** | What RAM usage is the cgroup/container experiencing? | `container_memory_working_set_bytes` or other cgroup source | bytes |
| **Series churn** | How many Head series are created/removed per second? | `rate(prometheus_tsdb_head_series_created_total[5m])` and `removed_total` | series/s |

**Key takeaway:** a time series is the identity of a **label set**. It can accumulate thousands of samples over time while remaining **one series**. Conversely, a label with dynamic values produces many distinct labelsets, creating **many series**, each holding only a few samples. Both cases can consume similar throughput while having drastically different memory/index costs.

```mermaid
flowchart TD
    SRC["Exporter / Service Discovery / Relabel"] --> TS["Label set defining series"]
    SRC --> SAM["Scrape interval and samples over time"]
    TS --> HEAD["Head index + series state + chunks"]
    SAM --> APP["Append + WAL + chunks"]
    HEAD --> MEM["RAM: Go heap / mmap / RSS"]
    APP --> MEM
    APP --> DISK["Disk/WAL/blocks"]
    QUERY["PromQL queries, rule evaluation"] --> MEM
    REMOTE["Remote write queue/buffers"] --> MEM
    ENV["Go GC, allocator, cgroup, OS cache"] --> MEM
```

The diagram shows that **series count** and **samples/s** are two major drivers, yet **insufficient to explain RAM completely**. Concurrent queries, remote write, mmap, Go GC, and the OS also contribute.

## 3. How Do Time Series and Samples Differ?

Suppose an exporter emits:

```text
http_requests_total{job="checkout",instance="a",route="/orders",code="200"} 120
http_requests_total{job="checkout",instance="a",route="/orders",code="500"} 4
http_requests_total{job="checkout",instance="b",route="/orders",code="200"} 80
```

On the next scrape, the same three labelsets may increase to:

```text
http_requests_total{job="checkout",instance="a",route="/orders",code="200"} 135
http_requests_total{job="checkout",instance="a",route="/orders",code="500"} 5
http_requests_total{job="checkout",instance="b",route="/orders",code="200"} 94
```

There are still **three series**, yet now **six sample observations** across two scrapes. A sample typically consists of a **timestamp + float value**; with native histograms, a sample can be a composite histogram. The metric name is represented by the `__name__` label.

Changing `instance="a"` to `instance="a-v2"` creates **new series**, not merely an updated value on the old series. When pods cycle frequently, Head series count can climb during overlap windows even if ready replica count stays constant.

### 3.1. Three Easily Confused Terms

A **metric family** `http_requests_total` can contain tens of thousands of series due to labels. A **target** `checkout-a:8080` can expose thousands of series. A **sample** is one timestamped value belonging to one series. Therefore:

```text
1 target ≠ 1 metric family ≠ 1 series ≠ 1 sample
```

A `count(up)` does not replace `prometheus_tsdb_head_series`; a `rate(http_requests_total[5m])` measures **application requests/s**, not **samples/s appended by Prometheus**.

## 4. "Active" Can Mean Several Things

In performance discussions, "active series" may refer to:

| Interpretation | Example query/source | Meaning and limitations |
|---|---|---|
| **Series in Head** | `prometheus_tsdb_head_series` | Total series currently managed by Head, including some already stale/not yet GC'd |
| **Series with current sample at T** | `count({__name__=~"...",job="api"})` | Only series matching the selector at T that remain valid via lookback/staleness |
| **Series with samples in window** | `count(count_over_time(metric[5m]))` | Series with float or histogram samples recognized by count in the window; not the entire TSDB |
| **Series appearing in history** | `/api/v1/series` over a time range, TSDB blocks | May include disappeared series, not the currently active set |
| **Healthy targets** | `sum(up == 1)` | Number of targets currently scraped successfully, not series count |

**Do not call all of the above "active series count" and compare them directly.** When labeling graphs, explicitly state **Head series** or **instant matching series**, along with the Prometheus Server scope.

### 4.1. Head Is an Operational Window, Not Full Retention

The Head holds recent data for writing and querying; immutable blocks store older data. A series that only appeared several days ago may still be queryable in TSDB blocks yet **no longer reside in the current Head**. Conversely, a series in the Head may have just turned stale and return nothing for an instant query at the latest timestamp.

Thus `prometheus_tsdb_head_series` is an **indicator of Head/index cost**, not the count of unique series across total retention, nor the count of incrementing Counters.

## 5. Foundational Query: Series Count in the Head

```promql
prometheus_tsdb_head_series{job="prometheus"}
```

Each Prometheus Server has its own TSDB Head. In a cluster with two Prometheus replicas monitoring the same targets, each replica maintains its own series count. Do not add both replicas together and call it the **unique series count of the system**; most labelsets are likely duplicated.

To get the **peak Head series observed in one day**:

```promql
max_over_time(
  prometheus_tsdb_head_series{job="prometheus"}[1d]
)
```

To see the average of measured samples over one hour:

```promql
avg_over_time(
  prometheus_tsdb_head_series{job="prometheus"}[1h]
)
```

This is a **sample-weighted average**, not an exact time integral if scrape gaps or intervals change. Because the metric is a **Gauge**, it can go up and down; do not use `rate(prometheus_tsdb_head_series[5m])` to measure series creation rate. Use the `created_total` and `removed_total` Counters covered later.

### 5.1. Net Change Is Not Series Creation Rate

```promql
delta(
  prometheus_tsdb_head_series{job="prometheus"}[1h]
)
```

`delta` on a Gauge estimates **net change in series count over one hour** (in series, which can be negative), not the number of series creation events. For example, creating 30,000 and removing 29,000 series in that hour yields a delta around +1,000, **failing to show the full churn**.

If you need a smoothed trend for reporting:

```promql
deriv(
  prometheus_tsdb_head_series{job="prometheus"}[1h]
)
```

Its unit is **series/second of a linear trend over the Gauge**. Do not substitute it for the actual rate of creation/deletion events.

## 6. Ingestion Rate: Samples Appended per Second

Internal metric exposed by the Prometheus TSDB:

```promql
prometheus_tsdb_head_samples_appended_total{job="prometheus"}
```

This is a **Counter** tracking cumulative samples appended to the Head over time. In modern versions, the metric may carry a `type` label distinguishing `float` and `histogram`. Therefore inspect the actual series first:

```promql
prometheus_tsdb_head_samples_appended_total
```

Then compute the rate:

```promql
sum by (job, instance) (
  rate(
    prometheus_tsdb_head_samples_appended_total{
      job="prometheus"
    }[5m]
  )
)
```

The result is **samples/s per Prometheus Server** (identified by `job,instance`), summed across sample types if the `type` label is present. Keep the `instance` label so Prometheus HA replicas are not mixed together.

### 6.1. Why Use `rate` Before `sum`?

Counters reset after restarts. With multiple series carrying `type`, summing raw Counters before taking `rate` can mask a reset or label type transition. The expression:

```promql
sum by (job, instance) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
```

handles Counter resets **per series**, then sums the rates. To view each sample type separately:

```promql
sum by (job, instance, type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
```

**Note:** `type` values can vary across versions; do not hardcode a `type="histogram"` filter before verifying series carry that label. If the metric is missing, inspect actual `/metrics` rather than reporting 0 samples/s.

### 6.2. "One Histogram Sample" Can Be Heavier Than One Float Sample

A native histogram can represent an entire distribution within a single composite sample; append events/s does not reflect byte size or bucket decoding/memory cost in the same way as floats. If total `samples/s` stays unchanged while the proportion of native histograms increases, RAM, CPU, WAL, and disk can still shift.

When your version exposes metrics for native histogram counts/buckets, also inspect:

```promql
prometheus_tsdb_head_native_histogram_series{job="prometheus"}
```

```promql
prometheus_tsdb_head_native_histogram_buckets{job="prometheus"}
```

These metrics exist in modern Prometheus releases, yet **should not be assumed present on every deployment**. Inspect actual output before building alerts.

## 7. Distinguishing "Scraped Samples" from "Appended Samples"

After each scrape, Prometheus typically exposes metrics tagged with the **target's** `job` and `instance`:

| Metric | Type | Interpretation |
|---|---|---|
| `scrape_samples_scraped` | Gauge | Samples returned by the exporter in the **last scrape** |
| `scrape_samples_post_metric_relabeling` | Gauge | Samples remaining **after metric relabeling** in that scrape |
| `scrape_series_added` | Gauge | Estimated new series added in that scrape |
| `scrape_duration_seconds` | Gauge | Duration of the scrape |
| `up` | Gauge | 1 if scrape succeeded, 0 if failed |

**`scrape_samples_scraped` and `scrape_samples_post_metric_relabeling` are not Counters**; they do not accumulate over time, and you **must not use `rate(scrape_samples_scraped[5m])`** to compute samples/s.

### 7.1. Estimating Samples/s from a Regularly Scraped Target

If one target has 2,000 samples after metric relabeling every 20 seconds:

```text
Expected rate ≈ 2,000 / 20 = 100 samples/s
```

For target groups with a fixed interval:

```promql
# Estimate assuming all targets in the job are scraped every 15 seconds.
sum by (job) (
  scrape_samples_post_metric_relabeling{
    job="checkout"
  }
) / 15
```

This is only a **theoretical estimate** assuming successful scrapes, a 15s interval, and relatively steady samples/scrape. It is not the actual append count because:

- Failed/timed-out scrapes will not produce the expected samples.
- Targets can have individual intervals; not every job uses 15s.
- Samples can be rejected due to timestamps, duplicates, out-of-order, or limits.
- Prometheus generates internal series such as `up` and scrape metrics.
- Recording rules also write samples into the local TSDB.
- Converted metrics or histogram samples carry different costs.

**Use the actual append Counter** to know total ingestion, and per-target metrics to isolate the **source**.

### 7.2. Comparing Pre- and Post-Metric Relabeling

```promql
scrape_samples_scraped{job="checkout"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout"}
```

If a target exposes 10,000 samples yet only 2,000 remain after relabeling, a large portion was dropped by policy. Before calling that a successful optimization, **verify that dropped metrics are not needed for SLOs/alerts**. Metric relabeling does not apply to certain scrape-generated series such as `up`, so do not simply assume every sample at every step is filtered identically.

### 7.3. Exceeding `sample_limit` Can Fail the Entire Scrape

```yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    sample_limit: 5000
    static_configs:
      - targets: [checkout-a:8080]
```

By Prometheus configuration, `sample_limit` caps **accepted samples per scrape after metric relabeling**. If exceeded, **the entire scrape can be marked failed**, rather than silently keeping the best 5,000 samples.

This is a valid **safety guardrail**, though it risks losing observability if set too low; `up==0` alerts and exporter/relabeling checks must accompany it. Never use `sample_limit` as a data-compression tool without documenting the policy and drop scope.

## 8. Why Can't RAM Be Derived Directly as "Series × Samples/s"?

A mental model:

```text
Process RSS
  ├─ Go heap: series metadata, index structures, allocations, GC
  ├─ Go runtime: stacks, internal pools, allocator overhead
  ├─ Resident memory-mapped Head chunks / TSDB block pages
  ├─ Query execution: vectors, postings, temporary buffers
  ├─ Remote write / WAL / HTTP buffers
  └─ Shared libraries, kernel accounting, and other process regions
```

**This is a logical breakdown**, not an exact arithmetic sum of Go heap metrics and RSS. Some mmap pages/buffers may overlap across metrics, while container working set uses different cgroup accounting.

### 8.1. Head Series and Index Cost

Each new labelset requires storing/identifying the series, indexing labels, and managing chunks. **Series count** drives RAM for index/Head structures. Yet per-series cost is not constant because:

- Label count and **label value lengths** differ.
- Chunk counts per series and sample frequency vary.
- Series creation/deletion rates and whether the allocator/GC has returned RAM vary.
- Sample format is float vs. native histogram.
- Prometheus version, CPU architecture, Go runtime, and index format differ.
- Head compaction, block cache, and active query tasks vary.

Therefore, claims like "one series = 3 KB RAM" are at best a **heuristic from one specific system/version**, not a universal design constant. Capacity estimates require **measuring with representative traffic, labelsets, and queries**.

### 8.2. Ingestion Rate Drives CPU/Disk/WAL and Some RAM

More samples/s causes more appends, encoding, WAL writes, and new data. However, if series count is stable, the TSDB compresses consecutive samples into chunks fairly efficiently. Conversely, many series each holding only a few samples usually incur higher per-sample overhead.

**Higher samples/second** can also increase RAM for buffers and query processing; **you cannot** assume RAM scales in exact proportion.

### 8.3. Queries Can Raise RAM Without Increasing Ingest

Example query:

```promql
sum by (job) (
  rate(http_requests_total{environment="production"}[7d])
)
```

The output might be just a few series, yet the engine must process massive sample counts across 7 days, especially with large ranges or subqueries. A 50-panel dashboard or many concurrent clients can create memory pressure **independent of current Head series count**.

**The first fix is not shortening retention or dropping metrics**, but investigating query cost, concurrent queries, selectors, and time range.

## 9. Observing RAM: RSS, Go Heap, and Container Memory

### 9.1. Process Resident Memory

```promql
process_resident_memory_bytes{job="prometheus"}
```

The value is the process's **resident bytes** reported by the exporter. For a Prometheus Server self-scraping `/metrics`, this is a useful direct measure of how much memory the process currently holds resident in RAM according to the OS.

Convert to GiB for easier reading:

```promql
process_resident_memory_bytes{job="prometheus"} / 1024^3
```

**Syntax note:** In PromQL, `^` is exponentiation; `1024^3` represents `1024³`. However, this expression **only converts units**; it does not mean all RSS is Go heap or belongs to the TSDB Head.

### 9.2. Go Heap Allocated

```promql
go_memstats_heap_alloc_bytes{job="prometheus"}
```

This Go runtime metric represents the bytes of live allocated heap objects as tracked by the allocator/GC. It does **not** measure total RSS; it does not fully include memory-mapped files, stack memory, or other native regions.

### 9.3. Go Heap In-Use / Sys

When the exporter exposes these metrics:

```promql
go_memstats_heap_inuse_bytes{job="prometheus"}
```

```promql
go_memstats_sys_bytes{job="prometheus"}
```

- `heap_inuse_bytes` approximates the heap spans currently held by the runtime for objects, **not necessarily only live object bytes**.
- `sys_bytes` represents memory obtained from the OS by the Go runtime across its managed areas, not exact total RSS.
- `go_memstats_*` metrics may be replaced or supplemented by other runtime metrics depending on Go/client version; **inspect actual `/metrics` first**.

For cgroup-based systems, compare against memory limits and working set using **ingested container metrics**, for example:

```promql
container_memory_working_set_bytes{
  namespace="monitoring",
  container="prometheus"
}
```

**Do not assume** `namespace` and `container` labels exist or that the name `prometheus` fits every deployment. cAdvisor/Kubelet metrics can emit duplicate series (such as empty/POD containers), so filter identity carefully before summing.

### 9.4. RSS Does Not Equal Container Working Set

A process's RSS measures only **that process's resident pages** as reported by the OS. Container memory may include caches, file-backed pages, tmpfs, and other processes depending on cgroup version and exporter. A container whose Prometheus RSS is 4 GiB while working set is 5 GiB **does not necessarily** have a 1 GiB leak: the two measurements have different scopes and accounting.

**To assess OOMKill risk**, look at **container memory usage vs. memory limit** and orchestrator events rather than Go heap alone.

## 10. Minimal PromQL Set for the Three Core Signals

Three essential panels on a Grafana dashboard:

**Panel A — Head series**

```promql
prometheus_tsdb_head_series{
  job="prometheus"
}
```

**Panel B — Appended samples/s**

```promql
sum by (job, instance) (
  rate(
    prometheus_tsdb_head_samples_appended_total{
      job="prometheus"
    }[5m]
  )
)
```

**Panel C — Process RSS (GiB)**

```promql
process_resident_memory_bytes{
  job="prometheus"
} / 1024^3
```

**Always select the exact same Prometheus Server** when comparing the three panels. For instance, if one Prometheus dashboard monitors **two** Prometheus Servers, use an `instance` variable to avoid reading series from different servers and inferring nonexistent correlations.

### 10.1. Quick Interpretation Table

| Head series | Samples/s | RSS | Priority hypothesis |
|---|---|---|---|
| Sharp rise | Nearly flat | Rise | Many new labelsets, few samples each; high cardinality/churn |
| Stable | Sharp rise | Small or moderate rise | Shorter scrape interval or more samples on existing series |
| Stable | Stable | Sudden spike | Query concurrency, Go heap/GC, mmap, cache, remote write buffers |
| Sharp drop | Sharp drop | Hasn't dropped yet | Lost scrape targets or relabel drop; Head memory not yet GC'd/truncated |
| Slight rise | Sharp rise | Sharp rise | Many new targets, many samples; query/remote buffers may also rise |
| Stable | Stable | Stable | Stable baseline; **does not prove all targets are healthy** |

**This table only suggests hypotheses.** A scrape config change can simultaneously add targets and shorten intervals; you cannot assign root cause solely from the direction of these three numbers.

## 11. Estimating Samples/s from Series and Scrape Interval

For series receiving a sample on **every successful scrape**, sharing interval `T` seconds with no other factors:

\[
R_{\text{expected}} \approx \frac{S_{\text{sampled}}}{T}
\]

Where:

- `S_sampled` is the number of series actually receiving **one sample per scrape**, not total Head series.
- `T` is the scrape interval in seconds.
- `R_expected` is in **samples/s**.

**Example A:**

```text
Series sampled per scrape = 60,000
Scrape interval = 15 seconds
Expected samples/s = 60,000 / 15 = 4,000 samples/s
```

**Example B:**

```text
Series sampled per scrape = 60,000
Scrape interval = 30 seconds
Expected samples/s = 60,000 / 30 = 2,000 samples/s
```

Simply changing the interval from 30s to 15s can **double the sample rate** without changing series identities. The impact on CPU, WAL, disk ingest, and network depends on the system; RAM is not guaranteed to double.

### 11.1. Multiple Jobs with Different Intervals

Given:

| Job | Sampled series/scrape | Interval | Estimated samples/s |
|---|---:|---:|---:|
| `node` | 20,000 | 15s | 1,333.3 |
| `application` | 50,000 | 30s | 1,666.7 |
| `batch` | 8,000 | 60s | 133.3 |
| **Total** | 78,000 | Mixed | **3,133.3** |

The right formula is:

\[
R_{\text{expected}} \approx \sum_{j=1}^{n}\frac{S_j}{T_j}
\]

Do not compute `78,000 / 15` when jobs have different intervals. Recording rule evaluations or self-generated series will also make actual appends differ from pure scrape estimates.

### 11.2. Why Can't Head Series Replace `S_sampled` in the Formula?

Suppose the Head has 80,000 series, yet over 30 seconds only 45,000 series are actively scraped. The remaining 35,000 series may be stale/churned or belong to disappeared targets. Computing `80,000 / 30` would **overestimate** actual incoming samples during that period.

**How to verify:** use per-target `scrape_samples_post_metric_relabeling` and the actual append Counter; never take Head series and assume every series gets a sample every cycle.

## 12. Conversely: Samples/s Does Not Determine Series Count

Consider two systems:

| System | Stable series | Scrape interval | Samples/s | Characteristics |
|---|---:|---:|---:|---|
| A | 30,000 | 10s | 3,000 | Many samples across a relatively small set of series |
| B | 90,000 | 30s | 3,000 | More series, sparser samples per series |

Both systems have **the same 3,000 samples/s**, yet B's Head/index metadata can be larger due to more labelsets. Regarding RAM, do not claim B always uses 3× the RAM of A because label lengths, chunks, queries, Go GC, and memory accounting differ.

**Estimation method:** use `series` to understand identity/index/Head cost, `samples/s` to understand ingest/WAL/CPU, and **measured actual RSS** to verify total memory.

## 13. Series Churn: When Head Series Is Stable Yet Pressure Rises

Counter metrics:

```promql
prometheus_tsdb_head_series_created_total{job="prometheus"}
```

```promql
prometheus_tsdb_head_series_removed_total{job="prometheus"}
```

Compute:

```promql
rate(
  prometheus_tsdb_head_series_created_total{
    job="prometheus"
  }[5m]
)
```

```promql
rate(
  prometheus_tsdb_head_series_removed_total{
    job="prometheus"
  }[5m]
)
```

Results are in **series created/s** and **series removed from Head/s**, not samples/s.

### 13.1. Example of High Churn with Low Net Change

In one hour:

```text
Head series at start of hour  250,000
New Head series created        72,000
Head series removed            70,000
Head series at end of hour    252,000

Net change:                    +2,000
Average series created:        20 series/s
Average series removed:        19.44 series/s
```

Looking only at `head_series`, it grew under 1%; yet the TSDB processed **72,000 new identities**. Churn can raise label/chunk/index/WAL overhead, increase memory allocations, and force historical queries to scan many short-lived series.

### 13.2. Churn Rate Is Not a Counter Sample Rate

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
/
clamp_min(
  prometheus_tsdb_head_series,
  1
)
```

This expression gives the rate of **new series/s per Head series**, e.g. 0.0001/s. It is a **reference indicator** to compare the same Server over time, not a memory-leak probability or standard alert threshold. If Head series temporarily drops to 0, `clamp_min` prevents division by zero yet **does not make missing data valid**; scrape outage monitoring should have a separate alert.

### 13.3. Pod Churn vs. Request-ID Churn

**Legitimate churn:** rolling out 100 pods changes the `pod` label per replica, creating new series for a few minutes. **Problematic churn:** adding `request_id` per request continuously creates new series with traffic and compresses poorly.

Investigation requires inspecting which label names/values are growing and whether they have natural bounds. Do not strip `pod` from every metric if the system needs per-pod diagnostics; you may need to remove unneeded labels from **certain metric families** or use appropriate aggregation/recording rules.

## 14. Cardinality: Many Labels Drive Memory Cost

Maximum series count as the product of dimensions (when every combination appears):

\[
S_{\max}=\prod_{i=1}^{k}|\text{values of label }i|
\]

Example:

| Label | Hypothetical distinct values |
|---|---:|
| `method` | 4 |
| `route` | 50 |
| `code` | 5 |
| `instance` | 20 |
| **Maximum product** | **20,000 series** |

Adding `customer_id` with 10,000 values pushes the theoretical product to **200 million labelsets** in the full-combination case. In practice all combinations rarely occur, yet even a small fraction can trigger a cardinality explosion.

### 14.1. Anti-pattern: Label Values Containing Dynamic IDs

```text
http_requests_total{route="/users/10001",method="GET"} 1
http_requests_total{route="/users/10002",method="GET"} 1
http_requests_total{route="/users/10003",method="GET"} 1
```

Better for route-level monitoring:

```text
http_requests_total{route="/users/{id}",method="GET"} 3
```

This **illustrates normalizing the route label during instrumentation**, not summing distinct series after TSDB ingestion to reconstruct the original metric.

**Never put** emails, session tokens, request IDs, or raw URLs containing private info into labels; beyond RAM pressure, such data can leak via series/metadata APIs and secondary storage.

### 14.2. Do Not Confuse `topk` Across Values with Cardinality Sources

`topk(10, prometheus_tsdb_head_series)` only picks the **Prometheus Servers with the largest Head series count**. It does not tell you which ten metric names produce the most series. To find cardinality sources, use:

- `/api/v1/status/tsdb` (Head cardinality statistics).
- `promtool tsdb analyze` on a valid snapshot/copy when investigating blocks.
- `/api/v1/series`, `/api/v1/labels`, and `/api/v1/label/<name>/values` with bounded selectors/time scopes.
- `scrape_samples_post_metric_relabeling` and `scrape_series_added` to isolate targets.

**Do not use overly broad selectors** to list all series on production Prometheus. For example, `{__name__=~".*"}` violates the requirement for a matcher that does not match an empty string, and valid yet overly broad selectors can still create very expensive queries.

## 15. API to Read Cardinality Statistics and Identify Sources

Prometheus HTTP API provides:

```bash
curl --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/status/tsdb' \
  --data-urlencode 'limit=10'
```

Common fields:

| Field in `data` | Meaning |
|---|---|
| `headStats.numSeries` | Series tracked by Head per the API |
| `headStats.chunkCount` | Head-associated chunks |
| `seriesCountByMetricName` | Metric names with many series |
| `labelValueCountByLabelName` | Labels with many distinct values |
| `memoryInBytesByLabelName` | Estimated label-value byte statistic as defined by the API |
| `seriesCountByLabelValuePair` | Label/value pairs with high series counts |

**Do not interpret `memoryInBytesByLabelName` as the physical RAM occupied by that entire label.** Per API docs, the value may be calculated based on **label value lengths**, excluding Go object/index/allocator overhead. It helps locate labels with long or numerous values, **not sum up to derive Prometheus RSS**.

### 15.1. When Should You Query the Status API?

1. Before and after a rollout showing abnormal cardinality.
2. When `head_series` climbs rapidly without matching samples/s growth.
3. When `series_created_total` increases continuously.
4. When a metric family or label begins producing unexpected distinct values.

**Do not poll this endpoint in a tight 1-second loop** like a new scrape job; it is a statistics API whose cost can be high on a large Head. Use it during investigations, throttle frequency, and verify version/format.

## 16. Differences Between Process RAM, Head Memory, and Disk

Disk compression per float sample can be very small: Prometheus docs suggest **roughly 1–2 bytes/sample** for disk sizing in typical cases. **Never apply that figure to RAM per series.**

### 16.1. Disk Capacity Is a Different Problem

Estimate:

\[
\text{disk sample payload} \approx
\text{retention seconds}\times
\text{appended samples/s}\times
\text{bytes/sample}
\]

With 5,000 samples/s and 15-day retention:

```text
15 days = 1,296,000 seconds
Samples ≈ 5,000 × 1,296,000 = 6,480,000,000
Estimated payload at 1–2 bytes/sample ≈ 6.48–12.96 GB
```

This is a **sample storage estimate assuming compressible float samples**; total disk also includes WAL, index, Head chunks, compaction, churn, native histograms, and safety margin. It does **not** predict Go heap/RSS.

### 16.2. Head Blocks and WAL

New samples enter the Head; the WAL writes a recovery log. The Head has memory-mapped chunks in `chunks_head/`, whereas historical blocks have `chunks/` and `index`. Mmap/resident pages may show up in RSS/cgroup memory depending on OS page management.

Increasing disk/retention from 15d to 30d **does not mean RAM must double**: most older data lives in disk blocks. Still, longer historical queries, file caches, block index loading, and other workloads can raise query-time memory. RAM staying flat is not guaranteed.

### 16.3. Go GC Can Cause RSS to Lag Behind Churn

When the Head drops many series after cleanup, Go heap objects may be reclaimed by GC, yet the Go runtime/OS does not necessarily return every memory page immediately. RSS can **drop slowly or in steps**, so do not conclude "reducing labels had no effect" just because RSS did not fall within minutes.

**Observe over several hours with comparable workload**, checking heap allocated/GC, Head size, and query load; do not force GC or restart production Prometheus just to make a RAM chart look pretty.

## 17. Changing Scrape Interval: Trade-off Between Samples/s and Incident Detection

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s

scrape_configs:
  - job_name: api-critical
    scrape_interval: 15s
    static_configs:
      - targets:
          - api-1:8080
          - api-2:8080

  - job_name: batch-background
    scrape_interval: 60s
    static_configs:
      - targets:
          - batch-1:9090
```

This is a **lab illustration config** without production TLS/auth/discovery. `scrape_timeout` must not exceed the `scrape_interval` applied to the job. Choose intervals based on incident-detection SLOs, metric rate of change, and exporter/Prometheus capacity.

Raising interval from 15s → 60s can cut sample rate by roughly four times if series and scrape success stay steady; however:

- Alert expression `rate(counter[1m])` may have too few samples, especially after restarts/gaps.
- Short spikes can be missed.
- Sparse Grafana data may be unsuitable for latency/availability SLOs.
- Head series count does not necessarily drop proportionally; each series simply gets fewer samples.

**Do not increase scrape interval to fix high cardinality** when every request still generates a new labelset. In that case, fix metric design at the source.

## 18. Recording Rules, Exporters, and Native Histograms Also Affect Ingest

### 18.1. Recording Rules Create New Series

```yaml
groups:
  - name: api-traffic
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
```

On every evaluation, a recording rule can write samples to one or more **result series**. If `expr` keeps `route`, `instance`, or `user_id` labels, the number of recorded series can be huge. Hence `samples_appended_total` reflects valid internal write sources as well, not just exporter scrapes.

**Do not strip all labels to save RAM if doing so breaks business requirements.** Choose `sum by(...)` matching dashboard/alert dimensions, and clearly define output cardinality and expected labelsets.

### 18.2. One Classic Histogram Has Many Float Series

A classic histogram exposes `_bucket{le="..."}`, `_sum`, and `_count` series. With 20 bucket boundaries per label combination, histogram-related series multiply rapidly by buckets and labelsets.

Native histograms can reduce series count by representing multiple buckets inside **one composite histogram sample**, yet:

- RAM/CPU per sample differ from floats.
- Native histogram buckets/schemas still consume resources.
- PromQL functions and remote storage must support compatible sample types.
- Samples/s does not directly measure **bytes/s or histogram buckets/s**.

**Do not assume 1,000 histogram samples/s costs the exact same as 1,000 float samples/s.** Measure type-specific throughput, memory, and CPU after migration.

### 18.3. Exemplars, Remote Write, and Scrape-Generated Samples

Exemplars can accompany metric observations and require separate storage/buffers when enabled. Remote write usually requires queues/buffers/WAL reader; if the backend is slow, pressure can build differently from the Head series trend.

In **Prometheus Server mode**, the local TSDB still receives samples even when remote write is enabled; if you only want to scrape and push remotely via **Agent mode**, that is a different architecture from a local queryable TSDB. Do not switch modes or retention just to fix an RSS graph without understanding the impact on querying and alerting.

## 19. Operational Dashboard Should Align Three Axes on the Same Timestamp

Recommended dashboard per **Prometheus Server** with `job`, `instance`, and `environment/cluster` variables where those labels actually exist:

| Panel | Expression | Unit / interpretation |
|---|---|---|
| Head series | `prometheus_tsdb_head_series` | series |
| 1h Peak Head series | `max_over_time(prometheus_tsdb_head_series[1h])` | series |
| Samples appended/s | `sum by(job,instance)(rate(prometheus_tsdb_head_samples_appended_total[5m]))` | samples/s |
| Samples/s by type | `sum by(job,instance,type)(rate(prometheus_tsdb_head_samples_appended_total[5m]))` | float/hist samples/s if label exists |
| Created series/s | `rate(prometheus_tsdb_head_series_created_total[5m])` | series/s |
| Removed series/s | `rate(prometheus_tsdb_head_series_removed_total[5m])` | series/s |
| RSS | `process_resident_memory_bytes` | bytes (display GiB) |
| Go heap alloc | `go_memstats_heap_alloc_bytes` | bytes |
| Go heap in-use | `go_memstats_heap_inuse_bytes` | bytes |
| Head chunks | `prometheus_tsdb_head_chunks` | chunks |
| Native histogram series | `prometheus_tsdb_head_native_histogram_series` | series, version-dependent |
| Target scrape size | `scrape_samples_post_metric_relabeling` | samples/scrape |
| Target success | `up` | 1/0, verify expected inventory |
| Prometheus CPU | `rate(process_cpu_seconds_total[5m])` | CPU seconds/s, not CPU% unless normalized |
| Container memory | `container_memory_working_set_bytes` | bytes, verify target labels/identity |

### 19.1. Aligning Labels Across Panels

For example, the Prometheus Server self-scrapes `/metrics` with `job="prometheus"`, whereas `scrape_samples_post_metric_relabeling{job="checkout"}` belongs to **application targets**. Do not let a single Grafana `job` variable filter every panel at once and accidentally hide TSDB panels when picking an application job. Design variables clearly:

- `prometheus_instance`: Which Server is being inspected.
- `target_job`: Which application job is the ingestion source.
- `target_instance`: Which source target is increasing series/scrapes.

**Use a shared time range** when comparing peak RSS, Head series, and append rate. Do not compare 7-day max RSS against current 5-minute Head series and claim a linear relationship.

### 19.2. Add Event Annotations

In Grafana, annotate events such as:

- Application/exporter version deploys changing metric labels.
- Scrape config or metric relabeling updates.
- Enabling native histograms.
- Adding recording rules or heavy Grafana dashboards.
- Prometheus restarts, Go/runtime upgrades, or memory limit changes.

These markers help separate rollout regressions from legitimate workload shifts.

## 20. Conditional Alerting: Series, Throughput, and Memory

**There is no universal series or RAM threshold for every Prometheus instance.** A properly sized server ingesting 1 million series can run stably; a server with a low RAM limit can OOM at far less. The threshold examples below **are solely for practicing rule construction** and must be adapted to your baseline, replica count, SLOs, and resource limits.

### 20.1. Head Series Surge vs. Two Hours Ago

```yaml
groups:
  - name: prometheus-capacity-signals
    interval: 1m
    rules:
      - alert: PrometheusHeadSeriesGrowthUnexpected
        expr: |
          prometheus_tsdb_head_series{job="prometheus"}
            >
          1.5 * (
            prometheus_tsdb_head_series{job="prometheus"} offset 2h
          )
        for: 20m
        labels:
          severity: warning
        annotations:
          summary: "Unexpected Head series growth on {{ $labels.instance }}"
          description: "Current Head series is over 1.5x higher than 2 hours ago."
```

The expression compares the same **labelset** against its historical sample (`offset 2h`), not Server A against Server B. If there was no data two hours ago, the rule can **return no result**, so monitor `up` and inventory too; never treat empty = healthy.

### 20.2. Sample Append Rate Spike vs. Baseline

```yaml
groups:
  - name: prometheus-ingestion-signals
    rules:
      - alert: PrometheusSampleIngestionSpike
        expr: |
          (
            sum by (job, instance) (
              rate(
                prometheus_tsdb_head_samples_appended_total{
                  job="prometheus"
                }[5m]
              )
            )
            >
            1.8 *
            sum by (job, instance) (
              rate(
                prometheus_tsdb_head_samples_appended_total{
                  job="prometheus"
                }[5m] offset 1h
              )
            )
          )
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Sample append rate spiked on {{ $labels.instance }}"
          description: "Samples/s exceeded 1.8x the baseline from one hour earlier."
```

Note that `offset 1h` sits **after the range selector** `[5m]` in each `rate(...)` term. For Counters, apply `rate` before `sum` to handle per-series resets. The rule will **lack sufficient data** right after Prometheus starts up without an hour of history. Do not rely on it as the sole alert for abnormal ingestion.

### 20.3. Sustained High RSS

```yaml
groups:
  - name: prometheus-memory-signals
    rules:
      - alert: PrometheusProcessResidentMemoryHigh
        expr: |
          process_resident_memory_bytes{job="prometheus"}
            > 8 * 1024 * 1024 * 1024
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "RSS on {{ $labels.instance }} exceeded illustrative 8 GiB threshold"
          description: "Cross-check cgroup memory limit, Head series, churn, and query concurrency."
```

**The 8 GiB threshold is purely illustrative.** In production, prefer percentage utilization against the **actual container/pod memory limit** from a reliable exporter. Process RSS also does not directly equal cgroup working set.

### 20.4. Alert Separately on Missing Metrics and Scrape Coverage

```promql
up{job="prometheus"} == 0
```

`up=0` detects when a discovered target fails its scrape. When a target vanishes from discovery entirely, `up` may **have no series**, requiring an independent expected-inventory or blackbox check. If Prometheus itself stops, it **cannot evaluate its own alerts**; external monitoring is essential for the core monitoring system.

**Recommendation:** combine resource alerts with coverage-loss alerts; a threshold alert can fail to fire if scraping breaks and queries return empty.

## 21. Distinguishing Normal Fluctuation from Incidents

Metric shifts are not always bad:

| Event | Head series | Samples/s | RAM | Interpretation |
|---|---|---|---|---|
| Adding 10 steady scrape targets | May rise | Usually rises | May rise | Valid monitoring scope expansion |
| Raising scrape interval 15s → 60s | Nearly flat | May drop ~4x | Little change | Resolution vs. throughput trade-off |
| Rolling out new pods replacing old | Temporary rise/oscillation | May stay stable | Temporary rise | Series churn from label changes |
| Enabling `request_id` label | Sharp growth/churn | Slight change possible | High risk of sharp rise | Instrumentation cardinality bug |
| Adding job-level recording rule | Slight rise | Rises by eval rate | Slight rise possible | Cost traded for query speed |
| Adding recording rule by raw URL | Sharp rise possible | May rise | Sharp rise possible | Needs group label review |
| Native histogram rollout | Series may drop | Sample count ≠ byte size | May change | Measure bucket/encoding costs too |
| Opening 30-day query dashboard | Stable | Stable | Sharp rise possible | Query allocations/mmap, not ingest |
| Slow remote write backend | Usually stable | Local append may stay steady | May rise with queues | Investigate queue/buffer/lag separately |
| Prometheus restart | Metrics may fluctuate | Counter reset | RAM dips/climbs on replay | Analyze restart/WAL replay |

**Before concluding:** inspect deploy/config change timestamps, actual traffic, scrape quality, OOM events, and runtime logs alongside graphs.

## 22. Runbook A — RSS Rises, Head Series Rises, Samples/s Flat

**Typical symptom:** process memory climbs 3 GiB → 5 GiB, Head series climbs 100,000 → 220,000, appends stay at 5,000 samples/s.

1. **Confirm same Server:** `job,instance` for RSS and Head series must come from the same Prometheus, without mixing HA replicas.
2. **Check timing:** was there a rollout, exporter update, new rule, or relabeling change?
3. **Check churn rate:** did `rate(prometheus_tsdb_head_series_created_total[5m])` and `removed_total` climb?
4. **Inspect cardinality API:** `/api/v1/status/tsdb?limit=20` to locate top metric names and label names/value pairs.
5. **Isolate source:** check `scrape_samples_post_metric_relabeling` / `scrape_series_added` per target; inspect series with new labels.
6. **Check dynamic labels:** request ID, raw route, endpoint path, user ID, build timestamp, session ID, dynamic queue/task names.
7. **Check memory:** did `go_memstats_heap_alloc_bytes` climb with RSS? Any mmap/query load or native histograms?
8. **Fix at source:** normalize labels in instrumentation, drop unneeded dimensions, or reduce cardinality intentionally.
9. **Verify after fix:** do not expect RSS to drop immediately as Head/WAL/chunks/Go allocator take time to reclaim.
10. **Document:** before/after charts, new series count, samples/s, RSS, and dashboard/alert impact.

**Avoid knee-jerk reactions:** raising RAM limits alone without fixing unbounded labels. More memory delays OOM but does not stop series count from growing with traffic.

## 23. Runbook B — Samples/s Rises While Head Series Is Nearly Flat

**Example:** Head series 120,000 → 123,000; appends 4,000 → 8,000 samples/s; RSS rises slightly.

1. Check if scrape interval changed from **30s → 15s** or scrapes increased via duplicate jobs.
2. Check new targets and before/after samples/scrape.
3. Cross-check `up` for scrape success; missing data cannot be inferred from low samples/s alone.
4. Check new recording rules, evaluation intervals, or new metric outputs.
5. Check native histogram migration: same sample rate can carry different per-sample cost.
6. Inspect ingest CPU, WAL disk I/O, scrape duration, and TSDB compaction.
7. If ingestion exceeds budget, evaluate raising scrape interval **selectively** and dropping unneeded metrics.
8. If throughput growth is legitimate, re-size CPU/WAL/disk/RAM for the new baseline instead of assuming a bug.

**Do not assume:** 2× samples/s ⇒ 2× RSS. Those are distinct measurements and workload-dependent.

## 24. Runbook C — RAM Rises While Both Series and Samples/s Are Stable

**This is a critical signal**, easily missed when watching only ingestion:

1. Identify which RAM climbed: process RSS, Go heap allocated, heap in-use, or container working set?
2. Check for 7–30 day `query_range` bursts, subqueries, multi-labelset joins, or increased Grafana panels.
3. Inspect query engine stats/logs, concurrent queries, and query timeout/resource limits.
4. Check remote write queue backlog and network to remote storage if configured.
5. Inspect GC/Go allocator/heap profile using approved procedures without blindly running heavy profiling in production.
6. Inspect mmap/file cache, page residency, TSDB compaction/replay, OOM/restarts if workload shifted.
7. If only container working set grew while RSS stayed flat, check file cache/cgroup accounting and other processes.
8. Collect diagnostics **before restarting** if safe; restarting can mask symptoms temporarily and add WAL replay load.
9. Once isolated, tune queries, queues, retention, TSDB, or application controls accordingly.

**Do not conclude "memory leak in Head" merely because RSS rose** when Head series and samples/s did not increase.

## 25. Runbook D — Head Series and Samples/s Drop Together

Dropping metrics can mean a successful optimization **or lost observability**.

| Possibility | Additional signal |
|---|---|
| Scrape targets vanished from discovery | Shrinking target list/expected inventory, `up` series missing |
| Exporter scrape errors | `up=0`, scrape duration/HTTP errors |
| New metric relabeling dropping many samples | `scrape_samples_post_metric_relabeling` drops relative to `scrape_samples_scraped` |
| `sample_limit` exceeded | Scrape marked failed rather than truncating samples |
| Increased `scrape_interval` | Samples/s drops, series may remain in Head |
| Recording rule disabled | New output series stop appending, then Head series drops per lifecycle |
| Intentional cardinality reduction | Created/churn drops, series count drops after a delay |
| Recent Prometheus restart | Counters reset, Head/replay shifts; check logs and `process_start_time_seconds` |

**Do not close an incident just because memory dropped.** If service metrics needed for alerts were lost via relabeling or timeouts, Prometheus uses less RAM at the expense of monitoring reliability.

## 26. Load-Reduction Actions: Choosing by Root Cause

| Measure | Primary impact | Trade-off |
|---|---|---|
| Normalize routes into templates | Series count/churn | Loses individual raw URLs — usually intended |
| Drop `request_id`/`user_id` from labels | Series count/churn/index RAM | Use logs/traces for detailed lookup |
| Filter unneeded metrics before ingest | Samples/s and series count | Risk of lost visibility; review SLOs/alerts |
| Selectively raise scrape interval | Samples/s, network/WAL | Lower resolution; `rate` may lack samples |
| Remove duplicate target scrapes | Series count and samples/s | Must keep HA/discovery accurate |
| Configure `sample_limit` | Prevents oversized scrapes | **Can fail entire scrape**, creating blind spots |
| Optimize query range/step/regex | Query RAM/CPU | May lose detail or alter query meaning |
| Lower query concurrency/budget | Peak query RAM | User query latency may increase |
| Group-level recording rules | Query CPU under repeated use | Adds stored series/samples and evaluation cost |
| Tune remote write queue | Buffers/network throughput | May increase lag/drops per policy on congestion |
| Scale CPU/RAM | Serving capacity | Does not solve unbounded labels |
| Shard scrape jobs across servers | Per-Server Head/ingest | Operational complexity, separate dedup/query layer |
| Adjust retention | Disk and historical query span | Not a direct way to lower Head RAM |

### 26.1. Distinguishing `metric_relabel_configs` and `write_relabel_configs`

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: [checkout-a:8080]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
```

This example drops `debug_*` metrics **before local TSDB ingestion**; it is inappropriate if dashboards/alerts need them. Every filter needs a reviewed allow/drop list and post-deploy monitoring of `scrape_samples_post_metric_relabeling`.

`write_relabel_configs` under `remote_write` only selects samples sent to a remote backend and **does not reduce local TSDB samples/s** in Server mode. Do not use it expecting `prometheus_tsdb_head_series` to drop.

### 26.2. Do Not Forget Self-Generated Metrics

Even when metric relabeling drops many exporter metrics, Prometheus still generates scrape series such as `up` and `scrape_duration_seconds`; you cannot see `scrape_samples_post_metric_relabeling=0` and conclude local ingestion from that target is strictly 0. Recording rules can also append samples independently.

## 27. Capacity Planning for RAM: Measuring Sensitivity on Real Workloads

**Never use disk bytes/sample as RAM bytes/series.** Instead:

1. Match Prometheus config, Go runtime, retention, target counts, query load, and memory limits to expected production.
2. Measure baseline Head series `S0`, append rate `R0`, process RSS `M0`, and peak container memory over a sufficiently long window.
3. Increase workload **in a controlled way** in staging/lab; e.g. add 20% realistic labelsets while holding query/ingest patterns steady where possible.
4. Measure Head series `S1`, sample rate `R1`, RSS `M1`, created/removed series, histogram types, and CPU/GC.
5. Estimate observed sensitivity `(M1-M0)/(S1-S0)` **strictly within the tested range and controlled conditions**.
6. Vary scrape interval separately to probe changes in `R` while `S` stays nearly constant.
7. Run representative query concurrency separately to measure peak RSS outside ingestion.
8. Add headroom for deployment churn, compaction, WAL replay, remote write backlog, and expensive queries.
9. Set alert thresholds by **% of container limit, RSS growth rate, Head/cardinality, and SLOs**.
10. Re-benchmark after upgrading Prometheus/Go/JDK exporters or changing histogram types.

### 27.1. Example: Sensitivity Is Not a Constant

Suppose a lab measures:

```text
Baseline:
  Head series = 100,000
  RSS = 1.8 GiB
  Samples/s = 4,000

After adding 20,000 steady series:
  Head series = 120,000
  RSS = 2.1 GiB
  Samples/s = 4,800
```

It is a mistake to take `0.3 GiB / 20,000` and declare "standard RAM per series = ~16 KiB." In that test, **samples/s also grew 20%**, alongside GC/mmap/chunk effects, so the RAM increase cannot be attributed solely to series metadata.

To isolate series count impact, keep sample rate, sample types, and query load nearly constant or use a multi-variable model. **No simple measurement guarantees full separation of runtime components.**

## 28. Lab Exercise A — Verifying the Series, Samples/s, RAM Triad

### Prerequisites

You need a **lab Prometheus Server or an authorized read-only endpoint** with permission to run PromQL; no production scrape config edits are needed. When `job="prometheus"` does not match the actual self-scrape job, substitute the observed job label.

### Step 1. Confirm Metrics Exist on the Server

```promql
up{job="prometheus"}
```

```promql
prometheus_tsdb_head_series{job="prometheus"}
```

```promql
prometheus_tsdb_head_samples_appended_total{job="prometheus"}
```

```promql
process_resident_memory_bytes{job="prometheus"}
```

**If any metric is missing**, check `/metrics`, version, and scrape labels; do not replace missing metrics with 0 or immediately blame the TSDB.

### Step 2. Calculate Samples/s

```promql
sum by (job, instance) (
  rate(
    prometheus_tsdb_head_samples_appended_total{
      job="prometheus"
    }[5m]
  )
)
```

Pick one `instance` and record all three values at the same timestamp:

| Timestamp | Head series | Samples/s | Process RSS (GiB) |
|---|---|---:|---:|
| T0 | *Read from environment* | *Read from environment* | *Read from environment* |
| T0 + 30 min | *Re-read* | *Re-read* | *Re-read* |

### Step 3. Observations

1. Is `head_series` a Gauge or Counter? **Gauge**.
2. Is `head_samples_appended_total` a Gauge or Counter? **Counter**.
3. Why use `rate` on the Counter instead of reading the raw total? Raw Counters grow with process uptime and reset on restarts.
4. If both `type="float"` and `type="histogram"` series exist, why use `sum by(job,instance)`? To sum throughput across both types for the **same** Server.
5. Does RAM increase by the exact same percentage as samples/s? Observe empirically; **do not assume**.
6. If data for a self-scrape target is absent, what should you check? `up`, targets, labels, exporter/version.

**Pass criteria:** explicitly record units and scope for every number. Never use series count to answer a samples/s question.

## 29. Lab Exercise B — Hand Calculations and Spotting Wrong Assumptions

A simulated system has:

```text
Scrape job A:
  Series receiving a sample every scrape: 24,000
  Interval: 15s
Scrape job B:
  Series receiving a sample every scrape: 36,000
  Interval: 30s
Scrape job C:
  Series receiving a sample every scrape: 12,000
  Interval: 60s

Recording rules:
  600 output series, evaluated every 60s
```

### Question 1: Estimated Samples/s

| Source | Formula | Result |
|---|---|---:|
| A | 24,000/15 | 1,600 samples/s |
| B | 36,000/30 | 1,200 samples/s |
| C | 12,000/60 | 200 samples/s |
| Recording rules | 600/60 | 10 samples/s |
| **Estimated total** | 1,600 + 1,200 + 200 + 10 | **3,010 samples/s** |

This assumes **every scrape succeeds**, every series receives one sample/scrape, every rule output produces one sample per cycle, and excludes self-generated metrics, staleness markers, duplicate/rejected samples, and other sources. Thus 3,010 is a **model estimate**, not an exact value that Counter appends/s must match.

### Question 2: Series Count

From the config above, total regularly sampled series across the listed sources can be estimated as `24,000 + 36,000 + 12,000 + 600 = 72,600 labelsets`, **assuming** no identity overlaps and all outputs exist.

**Yet must `prometheus_tsdb_head_series` equal 72,600?** No. The TSDB also holds self-generated metrics, stale/previous targets, rule outputs absent in some cycles, duplicate labelsets, or Head lifecycle artifacts. Never turn a reasonable estimate into an exact assertion on Head count.

### Question 3: Reducing Samples/s

If only job B changes from 30s to 60s:

```text
New job B sample rate = 36,000/60 = 600 samples/s
New total ≈ 1,600 + 600 + 200 + 10 = 2,410 samples/s
Reduction ≈ 600 samples/s ≈ 19.9%
```

Do not conclude Head series drops 19.9% or RAM drops 19.9%. Job B's labels did not change, though data becomes sparser and alert responsiveness may be affected.

### Question 4: Raising Cardinality Without Changing Sample Rate

If job A changes labels to produce 48,000 series where each new series only receives a sample on **half of the scrapes on average** (hypothetical), throughput may remain near 1,600 samples/s. Yet metadata/churn and memory pressure can still climb. This demonstrates that **samples/s does not uniquely determine cardinality**.

## 30. Lab Exercise C — Finding Abnormal Cardinality Sources via API

### Context

After a new release, Head series jumped 100,000 → 230,000 in 20 minutes; samples/s rose only 8%, while RSS rose 45%.

### Step 1: Measure Series Churn

```promql
rate(
  prometheus_tsdb_head_series_created_total[5m]
)
```

```promql
rate(
  prometheus_tsdb_head_series_removed_total[5m]
)
```

If created is very high while removed lags, Head count temporarily balloons. If both are high, continuous churn is occurring. Look at labels to find the source.

### Step 2: Inspect TSDB Status

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/status/tsdb' \
  --data-urlencode 'limit=20'
```

Inspect `seriesCountByMetricName` and `labelValueCountByLabelName`. If `route` grew from 40 values to 50,000, verify whether the new exporter uses raw URLs instead of route templates. **Do not sum `memoryInBytesByLabelName` to deduce exact RAM.**

### Step 3: Inspect Source Targets

```promql
topk(
  10,
  scrape_samples_post_metric_relabeling
)
```

```promql
topk(
  10,
  scrape_series_added
)
```

Note that `scrape_series_added` is a **per-scrape Gauge**, not a cumulative "created series in TSDB" Counter. It helps locate targets creating new series in recent scrapes; do not use `rate(scrape_series_added[5m])` as a reliable series-creation rate.

### Step 4: Inspect a Specific Metric

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  --data-urlencode 'start=2026-12-06T08:00:00Z' \
  --data-urlencode 'end=2026-12-06T09:00:00Z'
```

**Caution:** `/api/v1/series` can return a massive volume of labels. Only run with narrow selectors and short time ranges on authorized environments; consider a staging copy or smaller metric to check label patterns.

### Step 5: Conclusion

Propose up to two directions:

- Fix instrumentation so `route` uses templates like `/orders/{id}`, removing dynamic request/user IDs.
- If a `debug_*` metric is unnecessary for SLOs/alerts, drop it with reviewed `metric_relabel_configs` and monitor before/after.

Do not roll out broad drop policies to production before knowing which dashboards/alerts consume the metric. After fixing, re-measure **created/s, Head series, append rate, and RSS** under comparable traffic.

## 31. Lab Exercise D — Analyzing Memory Across Scenarios

### Scenario A: Head Series Rises

```text
Head series:        100,000 → 200,000
Appended samples/s: 4,000 → 4,200
Go heap alloc:      1.2 GiB → 2.1 GiB
RSS:                2.6 GiB → 4.0 GiB
```

**Reasonable hypothesis:** new/high-cardinality metric labels, especially if created series/s rose; check TSDB status, label values, and recent deploys. **Do not conclude with certainty** that all new RSS belongs to the Head, since queries/GC/mmap also contribute.

### Scenario B: Throughput Rises

```text
Head series:        120,000 → 121,000
Appended samples/s: 4,000 → 8,000
Go heap alloc:      1.2 GiB → 1.3 GiB
RSS:                2.5 GiB → 2.7 GiB
```

**Reasonable hypothesis:** shortened scrape interval or higher sample output on existing series. This is a clear counterexample: **samples/s doubled yet RSS only rose 8%** (in the illustrative data); there is no fixed RAM multiplier.

### Scenario C: Queries Consume Memory

```text
Head series:        120,000 → 120,500
Appended samples/s: 4,100 → 4,080
Go heap alloc:      1.3 GiB → 3.0 GiB
RSS:                2.5 GiB → 5.2 GiB
Event: 30-day query_range dashboard, 20 panels × multiple users
```

**Reasonable hypothesis:** query engine allocations/concurrency; inspect query stats/logs rather than editing labels/ingestion first. Still verify remote write, compaction, and Go runtime.

### Scenario D: RSS Drops Yet Monitoring Breaks

```text
Head series:        300,000 → 100,000
Appended samples/s: 8,000 → 2,000
RSS:                6.0 GiB → 3.0 GiB
up{job="checkout"}: some targets 0 or missing
```

**Do not treat this as a successful optimization.** Check targets, scrape timeouts/`sample_limit`, discovery, and metric relabeling. RAM may have dropped because Prometheus **is no longer collecting enough metrics**.

### Submission Table

| Scenario | Primary hypothesis | Additional evidence needed | What must NOT be inferred |
|---|---|---|---|
| A | High cardinality | TSDB status + churn + labels | RSS rose solely because of Head |
| B | Scrape interval / ingestion change | Job configs + per-target samples | RSS must double |
| C | Query memory | Query stats/concurrency/logs | TSDB ingest has a leak |
| D | Missing coverage | Targets + `up` + relabeling | Low RAM means healthy |

## 32. Common Troubleshooting Table

| Symptom | Possible cause | Fix |
|---|---|---|
| `prometheus_tsdb_head_series` climbs rapidly | Dynamic labels, new targets, recording rules, churn | Inspect TSDB stats and series created/removed |
| Head series flat while RSS climbs | Query allocations, Go GC, mmap, remote write buffers | Compare Go heap vs. RSS, query logs, queues |
| Appended samples/s empty | Missing metric, wrong selector, too few Counter samples | Check `/metrics`, `up`, `rate` window |
| `rate(head_series[5m])` looks strange | Applied `rate` to a Gauge | Use `delta`/`deriv` for trends or `created`/`removed` Counters |
| `rate(scrape_samples_scraped[5m])` negative/positive | Applied Counter rate to a per-scrape Gauge | Inspect Gauge directly and scrape interval |
| Samples/s rises without series count rising | Shorter scrape interval, recording rules | Check config and append breakdown |
| Series drop yet alerts vanish | Targets down/discovery drop/metric relabeling | Check coverage; do not treat lower RAM as success |
| `sample_limit` turns `up=0` | Scrape exceeded sample limit | Fix instrumentation/relabeling or baseline-backed limit |
| RSS exceeds container limit while Go heap is low | mmap/native/file cache/other process accounting | Check cgroup metrics and process breakdown |
| Go heap alloc rises after restart | Replay/Head rebuild/GC settling | Monitor over time, check replay logs |
| Series created/s rises on pod rollout | Legitimate pod-label changes | Correlate release events, verify stabilization post-rollout |
| Sustained high series created/s | Raw request ID/URL, ephemeral labels | Fix instrumentation, bound cardinality |
| Histogram series drop without RAM dropping | Native hist sample larger than float | Check sample types/buckets, actual memory |
| Query OOM despite low ingestion | Broad range or high query concurrency | Optimize PromQL, step, selectors, budgets |
| Disk grows despite steady RAM | Sample rate/retention/WAL/compaction | Size disk separately; do not delete WAL |
| CPU climbs with samples/s | More appends/scrapes/serialization | Check CPU, scrape interval, exporter behavior |
| Two HA replicas each show 500K series | Overlapping targets scraped by two servers | Do not add into 1M unique if deduplicated |
| `/api/v1/status/tsdb` is slow | Large Head; stats API is resource-intensive | Call selectively; do not poll frequently |
| RSS drops very slowly after label fix | Head/chunks/Go allocator/GC lifecycle | Measure across compaction and longer windows; avoid arbitrary restarts |
| Rate spikes after reset | Counter reset, insufficient data in window | Use `rate` properly, inspect raw values/timestamps |

## 33. Knowledge Check Questions

1. **What metric type is Head series?** Gauge.
2. **What metric type is appended samples total?** Counter.
3. **How are samples/s calculated from the Counter?** `rate(prometheus_tsdb_head_samples_appended_total[5m])` summed across required labels.
4. **Is `scrape_samples_scraped` a Counter?** No, a Gauge for the most recent scrape.
5. **Does `count(up)` equal Head series count?** No, it counts visible `up` series, not all metrics.
6. **What does raising scrape interval from 15s to 30s do?** It can nearly halve samples/s if all other conditions remain equal.
7. **Is series count guaranteed to drop when interval rises?** No; label identities remain the same.
8. **What can adding a `request_id` label cause?** High cardinality/churn and higher index/Head/WAL overhead.
9. **Why can RAM rise while appends/s stays stable?** Queries, buffers, Go heap/GC, mmap, churn/labels.
10. **Does `process_resident_memory_bytes` equal Go heap alloc?** No.
11. **Does container working set equal process RSS?** Not necessarily.
12. **High series created and removed with steady Head series indicates what?** High churn with small net change.
13. **Does one histogram sample cost the same as a float sample?** Cannot be assumed.
14. **Is `memoryInBytesByLabelName` in TSDB status the exact RAM used by that label?** No.
15. **Does reducing `--storage.tsdb.retention.time` immediately lower Head RAM?** No; it primarily governs block lifecycle.
16. **Does `write_relabel_configs` lower Head series?** Not directly; it filters the remote write path.
17. **Can `metric_relabel_configs` reduce local ingestion?** Yes, though information loss must be reviewed.
18. **Does exceeding `sample_limit` simply keep the first N samples?** No; the entire scrape can be marked failed.
19. **Is lower RSS after a deploy enough to declare a good optimization?** No; check coverage and SLOs.
20. **Why not apply disk's 2 bytes/sample to RAM?** Disk compression and Head/Go heap/mmap have different structures and costs.
21. **Do two Prometheus HA replicas with 100K series each definitely represent 200K unique series?** No.
22. **Can RAM rise during long `query_range` calls while ingestion is stable?** Yes, from temporary query allocations.
23. **Where should you look to identify high-cardinality metric families?** `/api/v1/status/tsdb`, metadata APIs, and `promtool tsdb analyze` on a snapshot.
24. **Can a stale series still reside in the Head?** Yes, depending on Head lifecycle and timing.
25. **When RAM hits thresholds, what is the first step?** Identify the source across RSS/heap/head/samples/churn/query/coverage before picking a fix.

## 34. Checklist for Putting the Performance Dashboard into Production

| Item | Pass criteria |
|---|---|
| Data source | Prometheus Server exposes self-metrics and is scraped reliably |
| Server labels | `job,instance` distinguish each Prometheus Server/replica |
| Head | `prometheus_tsdb_head_series` panel with meaningful baseline and peak |
| Ingestion | `rate(head_samples_appended_total[5m])`, summed across `type` when present |
| Sample type | Verified float/native histogram and label schema per version |
| Scrape | `scrape_samples_scraped` and `post_metric_relabeling` per target |
| Coverage | `up`, expected inventory, checks for missing targets/metrics |
| Churn | Created/removed rates, deployment/rollback markers |
| Process RAM | RSS in bytes and GiB, not confused with Go heap |
| Go runtime | Heap alloc/inuse/sys where metrics exist |
| Container RAM | Cgroup memory and limit, accurate pod/container selectors |
| Query memory | Concurrency, query durations, max-samples/errors |
| Remote write | Queue/backlog/latency if a remote backend exists |
| Cardinality | TSDB status by metric/label-value, checking dynamic labels |
| Scrape policy | `scrape_interval`/`sample_limit` reviewed without hiding vital metrics |
| Recording rules | Controlled output cardinality and evaluation cost |
| Histograms | Classic vs. native compared by series/sample-size/bucket count |
| Disk | Retention/WAL/blocks budget kept separate from RAM budget |
| Alerts | Thresholds tied to baseline and memory limit, with `for` and missing-data path |
| Capacity | Headroom for rollouts, queries, replay, GC, and mmap |
| Validation | Rehearsed scenarios A–D with measurements from a real system |
| Change management | Before/after records when altering instrumentation/relabeling/intervals |
| Security | No sensitive IDs in labels; access control on metadata APIs |

## 35. Official References

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): Head/WAL/blocks, retention, disk `samples × bytes/sample` formula, and local storage limits.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): series identity via metric name/labels and samples over time.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `up`, `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling`, `scrape_series_added`.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/): label and cardinality management to avoid RAM/CPU/disk overhead.
- [Prometheus — HTTP API, TSDB stats](https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-stats): `/api/v1/status/tsdb` and label-value/cardinality statistics.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `delta`, `deriv`, `max_over_time`.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_interval`, `sample_limit`, `metric_relabel_configs`, and `write_relabel_configs`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): new series created by rule evaluation and label grouping principles.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): condition expressions, `for`, and labels/annotations.
- [Prometheus — PromQL HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): query endpoints, metadata APIs, and statistics.
- [Prometheus — Query log](https://prometheus.io/docs/guides/query-log/): investigating expensive PromQL queries and overhead/privacy considerations.
- [Prometheus — TSDB Head metrics source](https://github.com/prometheus/prometheus/blob/main/tsdb/head.go): names and meanings of Head Counters/Gauges per source version.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): histogram samples/buckets and distinct costs compared to float samples.
- [Go Prometheus exporter metrics](https://pkg.go.dev/github.com/prometheus/client_golang/prometheus/collectors): Go runtime and process collector metrics per client version.

**Remember:** **Head series** measures how many labelsets the Head manages; **appended samples/s** measures how fast data enters the TSDB; **process RSS/Go heap/container memory** measure distinct memory scopes. There is no universal multiplier from series or samples/s to RAM. Accurate diagnosis requires watching **all three axes**, supplemented by **series churn, scrape coverage, native histogram types, and query/remote-write workloads**, measured on the **same Prometheus Server over the same time window**, before tuning metric labels, scrape intervals, queries, or resources.
