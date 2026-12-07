# Missing-Data Alerts and Differences From Threshold Alerts

## Lesson Objectives

A dashboard showing 95% CPU and a dashboard **no longer showing CPU** are completely different signals. In the first case, monitoring **has data and detected a threshold breach**. In the second case, we do not even know actual CPU usage: the metric might have been renamed, the exporter stopped emitting, the target dropped out of service discovery, scrapes failed, a recording rule produced no output, or the monitoring system itself failed.

A dangerous mistake is writing `cpu_usage > 0.9` and assuming **no alert means CPU is healthy**. If the CPU series vanishes, that comparison returns an **empty vector**, meaning zero elements trigger the alert—even while observability is blind.

This lesson belongs to the **Alerting Rules** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. The content applies across Prometheus operations: scraping, service discovery, relabeling, label design, PromQL, recording/alerting rules, TSDB, Grafana, and performance/cardinality analysis. The focus is **detecting missing data with proper PromQL semantics** and layering complementary alerts rather than masking outages with fake zero fills.

After this lesson, you will be able to:

1. Distinguish **threshold violations**, **scrape failures**, **target discovery loss**, **metric absence**, **sparse samples**, and **stale business heartbeats**.
2. Explain why `metric > threshold` stays silent when metrics disappear and why `== bool` generates false alerts.
3. Correctly use `up == 0`, `absent()`, `absent_over_time()`, `present_over_time()`, `count_over_time()`, `unless on(...)`, and `time() - last_success_timestamp_seconds`.
4. Define what **is expected to exist** before sending a "missing data" alert, avoiding false alarms on optional or idle metrics.
5. Choose `for`, `keep_firing_for`, and historical windows based on scrape interval, batch cadence, SLAs, and noise levels.
6. Write YAML rules for each class of missing data, designing labels/annotations so responders immediately see **what is missing**.
7. Verify using Prometheus Expression Browser, API, `promtool check rules`, `promtool test rules`, and a safe practice workflow.

## 1. Four Scenarios That All Look Like "No Data" on a Dashboard

Suppose a Node Exporter target carries labels `job="node"`, `instance="node-1:9100"` and metric `node_memory_MemAvailable_bytes`.

| Scenario | `up` | Memory metric | Operational meaning |
|---|---|---|---|
| A. Healthy node, memory has samples | `up=1` | Has value, e.g., 8 GiB | Data present; threshold can be evaluated. |
| B. Scrape failed yet target still known | `up=0` | Metric may be stale/absent | Connectivity/exporter/scrape error; investigate target. |
| C. Target dropped from service discovery | **No current `up` series** | Metric absent | Cannot rely on `up==0` to catch vanished targets. |
| D. Scrape succeeds yet collector/metric vanished | `up=1` | Metric absent | Instrumentation, collector, config error, or metric rename. |

That is not all: a metric can still **receive fresh scrapes whose business value never updates** (e.g., a backup job stops running while the exporter keeps exposing the old last-success timestamp). Catching that requires checking the **actual business event timestamp**, not merely sample presence.

### 1.1. Four Questions to Keep Separate

```text
(1) Is the expected target still being scraped?
              ↓
(2) Are scrapes of that target succeeding?
              ↓
(3) Is the expected metric / business event updating?
              ↓
(4) Given data is present: does its value breach the alert threshold?
```

Never substitute one question for another. `up=1` proves **the latest target scrape succeeded**; it does not guarantee **every critical metric** is present or reflects a recent job run.

### 1.2. "No Alert" Means Absence of Evidence, Not Evidence of Health

Given alerting rule:

```yaml
- alert: NodeMemoryLow
  expr: node_memory_MemAvailable_bytes{job="node"} < 2 * 1024^3
  for: 5m
```

when the memory metric **disappears from the vector**, the expression returns no element for that target. That target's `NodeMemoryLow` alert returns to inactive/resolved per timing rules. That **does not mean memory recovered**.

Therefore reliable monitoring typically needs **at least two layers**:

- **Metric-value alerts**: data is present and violates a threshold.
- **Data-quality alerts**: required targets, metrics, or heartbeats stopped updating.

## 2. PromQL Semantics: Value 0, Empty Vectors, and Stale Samples

### 2.1. Scalar 0 Is Not an Empty Vector

Suppose at timestamp `t`:

```promql
http_request_error_fraction{job="checkout"}
```

When a sample exists:

```text
{job="checkout",instance="api-1"} 0
```

this means a **series is present** with float value 0.

When no sample exists:

```text
<empty vector: no elements>
```

this means **there is no element to evaluate** at that tick. You cannot infer "error fraction = 0%" simply from "no error fraction seen."

### 2.2. Standard Comparisons Act as **Filters**

```promql
http_request_error_fraction{job="checkout"} > 0.05
```

- If a sample is `0.10`, the result includes that series with value `0.10`.
- If a sample is `0.02`, the result **excludes** that series.
- If **no sample exists**, the result also **excludes** that series.

The last two produce the same empty vector despite **opposite operational risks**. A separate presence check is needed to tell them apart.

### 2.3. Never Use `bool` Alone as an Alert Threshold

```promql
http_request_error_fraction{job="checkout"} > bool 0.05
```

Comparing with `bool` outputs **0 or 1 for every present, validly compared element**:

```text
{job="checkout",instance="api-1"} 0   # condition false
{job="checkout",instance="api-2"} 1   # condition true
```

**Alerting rules treat any output element as an active alert regardless of whether its sample value is 0 or 1.** Thus:

```yaml
# WRONG: still alerts on series returning 0 from bool.
- alert: ErrorRateHighWrong
  expr: http_request_error_fraction > bool 0.05
```

The right approach is usually **no `bool`**:

```yaml
- alert: ErrorRateHigh
  expr: http_request_error_fraction > 0.05
```

Or if `bool` is required as an intermediate step, **filter down to 1 values**:

```promql
(http_request_error_fraction > bool 0.05) == 1
```

Even then, **missing series are never generated**; presence still requires separate alerts.

### 2.4. Prometheus Uses Lookback and Stale Markers

An instant-vector selector like:

```promql
node_memory_MemAvailable_bytes{job="node"}
```

selects the most recent sample prior to the evaluation timestamp within the **lookback window** (typically 5 minutes by default, configurable). When a metric stops being emitted or a target is removed, Prometheus records **staleness markers** under specific conditions to stop returning the series before lookback expires.

Key implications:

- Missing a sample in **one scrape** does not automatically mean "no sample in any query window."
- Instant selectors may still return the previous sample if no stale marker was written and it sits inside lookback.
- Once marked stale, the series is not selected at later timestamps; staleness markers **are not treated as valid numeric samples** in normal calculations.
- Range selectors like `metric[5m]` can still see valid raw samples **recorded prior to the stale event** if still within the window.
- Scrape failures, discovery loss, and lagged remote writes follow different timelines; compare timestamps carefully.

Never choose `[5m]` blindly just because default lookback is 5 minutes. Choose windows from **scrape interval, acceptable recovery delay, and alert semantics**.

## 3. Threshold Alerts: Meaningful Only When Series Are Present

### 3.1. CPU Utilization Example

If a recording rule outputs per-instance CPU busy fraction (float Gauge, 0 to 1):

```promql
instance:cpu_utilization:ratio_rate5m{
  job="node"
} > 0.90
```

Only instances whose utilization series **both exists and exceeds 90%** appear in the result. This recorded metric name is an **example**; create the real recording rule from raw Counter `node_cpu_seconds_total` before referencing it.

To compute busy ratio directly without relying on the example recording rule:

```promql
(
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{
      job="node",
      mode="idle"
    }[5m])
  )
) > 0.90
```

Adjust `job` and `instance` to match actual Node Exporter labels, noting `rate(idle)` disappears if raw samples are insufficient.

### 3.2. Memory Threshold Example

```promql
node_memory_MemAvailable_bytes{job="node"} < 2 * 1024^3
```

This asks: "is there a sample **under 2 GiB** at evaluation time?" It does **not** catch missing targets. A host actually down to 1 GiB whose exporter crashed **triggers no alert from this expression** once no sample is returned.

### 3.3. Distinguishing Current Level From Rate of Change

```promql
# Current threshold:
node_filesystem_avail_bytes{job="node",mountpoint="/var"}
  < 5 * 1024^3

# Rapidly shrinking space trend (Gauge, bytes/s):
deriv(node_filesystem_avail_bytes{
  job="node",mountpoint="/var"
}[6h]) < -(1024^3 / 3600)
```

Both expressions **depend on having valid data**. If the filesystem metric vanishes, neither becomes a "missing data error." An independent presence alert separates **actual disk state** from **lost disk telemetry**.

### 3.4. Why `metric == 0` Is Not an Absence Alert

```promql
some_queue_depth == 0
```

returns only series **currently holding a sample equal to 0**. If `some_queue_depth` is absent, the result is **empty**. Hence it asks "is queue depth 0?" rather than "has queue depth vanished?"

Likewise, `metric != 0` fails to catch missing series: with no sample, there is no element to compare.

## 4. Alerting on Scrape Failures with `up == 0`

### 4.1. How Prometheus Generates the `up` Metric

For a **scrape target currently discovered and monitored**:

- `up{job="node",instance="node-1:9100"} = 1` when the latest scrape **succeeded** from Prometheus's viewpoint.
- `up{...} = 0` when the latest scrape **failed**.
- If a target **leaves the active targets list**, Prometheus may no longer have a current `up` series for it.

In setups using proxies, gateways, or intermediate collectors, `up=1` on the **gateway** does not prove every upstream exporter is healthy. Know exactly which target Prometheus scrapes.

### 4.2. Standard InstanceDown Rule

```yaml
groups:
  - name: scrape-health.rules
    interval: 1m
    rules:
      - alert: NodeExporterScrapeDown
        expr: up{job="node"} == 0
        for: 3m
        labels:
          severity: warning
          category: observability
        annotations:
          summary: "Failed to scrape {{ $labels.instance }}"
          description: "Prometheus still knows the target yet recent scrapes failed. Check network, port, TLS/auth, exporter, and target status."
```

`for: 3m` ensures the alert transitions to **firing** only after the expression element stays present for three minutes across consecutive evaluations; beforehand it stays **pending**.

**Never** use `up == bool 0`. Doing so makes `up=1` emit 0, which still activates the alert because an element is present.

### 4.3. What `up == 0` Misses

```promql
up{job="node"} == 0
```

**will not** alert on:

- A target **never emitted by service discovery**.
- A target removed from service discovery, causing its `up` series to vanish.
- A workload stopping while a relabeled/renamed target leaves the old job behind.
- An application metric disappearing while the target still answers HTTP scrapes, keeping `up=1`.
- A batch job failing to run while Node Exporter keeps scraping cleanly.

If those cases matter, you need an **expected source** (inventory, desired state, or dedicated heartbeat) beyond `up`.

### 4.4. The Inverse Question: Does This Job Have Any Targets Left?

```promql
absent(up{job="node"})
```

If **zero `up` series exist for job node** at evaluation time, `absent` returns one element with value 1, usually carrying inferred `job="node"`. While **even one target** remains in the job, the expression returns an **empty vector**.

This checks **whether the entire job lost all targets**; it **cannot detect 1 target lost out of 100**. Detecting individual targets requires an expected target list, covered in Section 7.

## 5. `absent()`: Detecting Complete Absence of Matching Series

### 5.1. Syntax and Behavior

```promql
absent(node_memory_MemAvailable_bytes{job="node"})
```

`absent(v instant-vector)`:

1. Returns an **empty vector** if `v` contains **any** element (float or histogram).
2. Returns a **single-element instant vector with value 1** if `v` has **zero elements**.
3. Can **infer certain labels from the selector** (typically exact equality matchers) onto the output, though full reconstruction of missing labels is not guaranteed.

Examples:

```promql
# At evaluation time: are ALL node_memory... series for job node missing?
absent(node_memory_MemAvailable_bytes{job="node"})

# Completely missing metric for one specific target?
absent(node_memory_MemAvailable_bytes{
  job="node",instance="node-1:9100"
})

# Caution: detects only when ALL regex-matching instances are missing.
absent(node_memory_MemAvailable_bytes{
  job="node",instance=~"node-.*:9100"
})
```

In the final example, `absent` **does not emit one alert per missing regex-matched instance**; it only asks whether the entire matched set is empty.

### 5.2. Why `absent(sum(metric))` Usually Loses Labels

```promql
absent(sum(node_memory_MemAvailable_bytes{job="node"}))
```

When input metrics are missing, `sum(...)` returns no elements; `absent` returns 1, yet **cannot infer full labels from an aggregated expression**. Prometheus docs illustrate the output can be `{}`.

If alerts require explicit `job`, `cluster`, and `instance`, build an **expected-set source** rather than hoping `absent` constructs inventory.

### 5.3. Never Wrap Threshold-Filtered Expressions in `absent`

Anti-pattern:

```promql
absent(node_memory_MemAvailable_bytes{job="node"} < 2 * 1024^3)
```

This returns 1 whenever **no node is under 2 GiB**, meaning all nodes might be **completely healthy**, not missing memory metrics! Reason: `absent` inspects the **filtered result**, not raw metric existence.

To detect missing metrics, use `absent(metric_selector)`. To detect breached thresholds, use `metric < threshold` without wrapping it in `absent`.

### 5.4. Rule for a Mandatory Metric on a Fixed Target

```yaml
- alert: CriticalNodeMemoryMetricAbsent
  expr: |
    absent(node_memory_MemAvailable_bytes{
      job="node",
      instance="node-1:9100"
    })
  for: 5m
  labels:
    severity: warning
    category: observability
  annotations:
    summary: "Missing memory metric for node-1"
    description: "No node_memory_MemAvailable_bytes series for statically configured target. Check up, service discovery, and collector."
```

This rule works when the target **is always expected to exist**, keeps a stable instance name, and the metric is mandatory. With autoscaling targets, hardcoding an instance inside `absent` generates false alerts after legitimate instance replacement.

## 6. `absent_over_time()`: Missing Data Across an **Entire Window**

### 6.1. Syntax

```promql
absent_over_time(
  node_memory_MemAvailable_bytes{
    job="node",
    instance="node-1:9100"
  }[10m]
)
```

`absent_over_time(v range-vector)` returns **one element with value 1** if **no valid sample** exists for the selected series across the **entire 10-minute window**. If **at least one** sample (float or histogram) appears in the window, it returns an **empty vector**.

Difference from `absent`:

| Function | Question | Observation basis |
|---|---|---|
| `absent(metric)` | At the **current evaluation tick**, does the instant selector return any series? | Current presence, subject to lookback/staleness. |
| `absent_over_time(metric[10m])` | Were there **any raw samples over the past 10 minutes**? | Historical window presence. |

Suppose the last real sample arrived at 12:00 and updates stopped completely:

| Evaluation time | `absent_over_time(metric[10m])` |
|---|---|
| 12:05 | **Empty**: 12:00 still lies inside the range. |
| 12:09 | **Empty**: raw sample still inside the range. |
| After ~12:10 | Can return **1**, once the sliding window drops the old sample. |

Exact timing depends on range boundary rules, evaluation step, and the last sample's timestamp. Do not interpret `[10m]` as waiting **exactly** 10 wall-clock minutes when rules evaluate only once per minute.

### 6.2. Rule for a Fixed Critical Job

```yaml
- alert: CriticalJobMetricAbsentTenMinutes
  expr: |
    absent_over_time(
      batch_job_last_completion_timestamp_seconds{
        job="batch-metrics",
        task="nightly-sync"
      }[10m]
    )
  labels:
    severity: warning
    category: observability
  annotations:
    summary: "No heartbeat metric samples for nightly-sync in 10 minutes"
    description: "Check metric export, scrape target, relabeling, and pipeline. This does not confirm the job failed to run."
```

**Suitability warning:** if `batch_job_last_completion_timestamp_seconds` is only pushed/emitted **once per night** without repeated scraping, a 10-minute window is clearly **unsuitable**. Conversely, if Node Exporter's textfile collector serves the value on **every scrape**, this alert **never triggers** even if the batch fails for days, because fresh scrapes keep recording **the exact same old timestamp**. For batch jobs, check **the age of the last completion/success timestamp**; see Section 9.

### 6.3. `absent_over_time` Cannot Find Individual Missing Members of a Group

```promql
absent_over_time(node_memory_MemAvailable_bytes{job="node"}[10m])
```

does not create "one alert per node missing memory." As long as **one node still has samples** in 10 minutes, the expression returns empty. Finding each missing instance requires comparing an **expected set** against metric presence, as in Section 7.

### 6.4. `[10m]` and `for: 5m` Add Up Detection Delay

```yaml
- alert: CriticalMetricMissing
  expr: absent_over_time(my_required_metric{job="core"}[10m])
  for: 5m
```

Once the metric stops arriving, `absent_over_time` waits a **full 10-minute sample-free window** just to start returning 1; only then does the alert enter **pending** and wait another `for: 5m` before firing. Total detection time is roughly **15 minutes plus schedule offset**, not 5 minutes.

This may intentionally curb false positives, or be dangerously slow for critical outages. Choose window and `for` together against an explicit detection-time budget instead of stacking delays unintentionally.

## 7. To Know **Which Node Is Missing**: You Need an Expected Entity Set

This is the key concept for multi-instance systems.

### 7.1. Using `up` as a Baseline While Targets Are Still Scraped

Suppose every `job="node"` target **must** export `node_memory_MemAvailable_bytes`. To catch targets with `up=1` yet **no memory metric**:

```promql
(
  up{job="node"} == 1
)
unless on (job, instance)
(
  node_memory_MemAvailable_bytes{job="node"}
)
```

How it works:

1. LHS holds targets currently at `up=1`.
2. RHS holds existing memory series.
3. `unless on(job,instance)` keeps a **left-hand target** if **no memory series** on the right shares `(job,instance)`.
4. Output preserves **labels and values from LHS `up`**—so `$value` equals **1**, yet the alert triggers due to **missing matched metric**, not low `up`.

Example:

```text
up{job="node",instance="node-1:9100"} 1
up{job="node",instance="node-2:9100"} 1

node_memory_MemAvailable_bytes{job="node",instance="node-1:9100"} 8.1e9
# node-2 has no memory sample left
```

The `unless` query returns:

```text
{job="node",instance="node-2:9100"} 1
```

**node-2 has no memory series**, yet thanks to the `up` baseline, the alert still carries `instance="node-2:9100"`.

### 7.2. Rule for Healthy Exporter Missing a Metric

```yaml
- alert: NodeMemoryMetricMissing
  expr: |
    (
      up{job="node"} == 1
    )
    unless on (job, instance)
    (
      node_memory_MemAvailable_bytes{job="node"}
    )
  for: 5m
  labels:
    severity: warning
    category: telemetry
  annotations:
    summary: "Node Exporter {{ $labels.instance }} is missing memory metric"
    description: "Scrape target is still up=1 yet node_memory_MemAvailable_bytes is missing for the same job/instance. Check collector, config, and metric name."
```

This rule only holds if **every target in job `node` is required to expose the memory metric**. If job `node` mixes different exporters or OSes lacking that metric, filter `up` to capable targets or split scrape jobs/capability labels.

### 7.3. Having Some Series for a Target Does Not Mean "All Dimensions Present"

For example, `node_filesystem_avail_bytes` emits multiple series across `device`, `mountpoint`, `fstype`. Query:

```promql
up{job="node"} == 1
unless on(job, instance)
node_filesystem_avail_bytes{job="node"}
```

catches **an instance with zero filesystem samples**, yet misses `/var` disappearing while `/` still reports.

To protect **specific fixed filesystems/mounts**, your baseline must also identify **expected mounts**:

```promql
expected_filesystem_info{job="node"} == 1
unless on (job, instance, device, mountpoint)
present_over_time(node_filesystem_avail_bytes{job="node"}[10m])
```

This pattern requires a dedicated `expected_filesystem_info` inventory metric carrying `(job,instance,device,mountpoint)` with value 1 per monitored filesystem. Adjust if mountpoints/devices are dynamic or identifying labels vary.

### 7.4. `present_over_time`: Requiring a Recent Raw Sample

```promql
present_over_time(
  node_memory_MemAvailable_bytes{job="node"}[10m]
)
```

returns **1 for each series with at least one raw sample in 10 minutes**, and nothing for series with zero samples in that window.

Combine with a baseline to catch metrics absent across a full 10-minute window while the target stays `up=1`:

```promql
(
  up{job="node"} == 1
)
unless on (job, instance)
present_over_time(
  node_memory_MemAvailable_bytes{job="node"}[10m]
)
```

This produces **one alert per node missing the metric entirely over the window**, whereas `absent_over_time(...)` returns at most **one** alert for the whole selector.

**Window caveat:** `present_over_time` needs only **one** raw sample in 10 minutes to consider it "present." It will not catch a 15-second scrape job yielding only 2 samples in 10 minutes. To monitor sample density, see `count_over_time` in Section 8.

### 7.5. Independent Expected Source: Catching Targets Dropped From Discovery

When a node vanishes from service discovery, **its `up` series can also vanish**. You cannot use the live `up` set as a baseline to detect missing `up`.

Suppose an independent inventory source emits:

```text
expected_scrape_target_info{cluster="prod-a",job="node",instance="node-1:9100"} 1
expected_scrape_target_info{cluster="prod-a",job="node",instance="node-2:9100"} 1
```

This is a **custom-designed instrumentation example** that must come from an **inventory source independent of the monitored targets**. If inventory vanishes alongside the node, the comparison loses its baseline.

Find expected targets **with no current `up` series at all**:

```promql
(
  expected_scrape_target_info{job="node"} == 1
)
unless on (cluster, job, instance)
up{job="node"}
```

If a target **currently has `up=0`**, the right side still has an element, so this query excludes it; that case is **scrape failed**, handled separately by `up==0`.

For a combined alert covering "target not scraping successfully" (both **`up=0`** and **missing `up`**):

```promql
(
  expected_scrape_target_info{job="node"} == 1
)
unless on (cluster, job, instance)
(
  up{job="node"} == 1
)
```

It keeps expected targets **lacking a matching `up=1` series**. However, combining them hides whether the fault is **scrape failure** or **discovery loss**; separate alerts with distinct names and severities usually guide diagnosis better.

### 7.6. For `unless` to Work, Labels Must Align Consistently

Never blindly write `on(cluster,job,instance)` if:

- Inventory uses `instance="node-1"` while `up` uses `instance="node-1:9100"`.
- One side carries `cluster` while the other omits it.
- Relabeling rewrites `instance` to an IP on one side and DNS on the other.
- Two tenants/clusters share `job,instance` and collide on an under-scoped key.

Standardize **identifying labels** at the source or pick aligned matching keys. Use:

```promql
count by (cluster, job, instance) (
  expected_scrape_target_info{job="node"}
) > 1
```

to catch **inventory duplicates** per logical key. `unless` supports many-to-many set semantics, yet duplicate inventory rows can emit redundant alerts or unwanted extra labels; ensure one inventory record per expected target.

## 8. Beyond "Present": Monitoring Sample Density

### 8.1. `count_over_time` Counts Raw Samples in a Window

```promql
count_over_time(
  node_memory_MemAvailable_bytes{job="node"}[10m]
)
```

With `scrape_interval=15s` and healthy scrapes, a 10-minute window typically holds around **40 raw samples** per series (exact count depends on sample timestamps and window boundaries).

If only 3 samples arrive in 10 minutes, the exporter or scrape pipeline suffered intermittent failures even if the very last scrape had `up=1`.

### 8.2. Rule Checking Missing **or Sparse** Metrics

Goal: for an `up=1` target, memory metrics should have **at least 10 samples** in 10 minutes:

```promql
(
  up{job="node"} == 1
)
unless on (job, instance)
(
  count_over_time(
    node_memory_MemAvailable_bytes{job="node"}[10m]
  ) >= 10
)
```

RHS keeps only series with **at least 10 samples**; `unless` flags any UP target **without a qualifying memory series**.

Advantages:

- Metric completely missing: no element on RHS → alert activates.
- Metric has only 3 raw samples: `>= 10` filters out RHS → alert activates.
- Metric has 10+ raw samples: RHS matches → target excluded from alert.

**The threshold of 10 is illustrative**, not universal. Pick it from scrape interval, expected sample count, maintenance windows, tolerated scrape misses, and ingest latency.

### 8.3. Why `count_over_time(metric[10m]) < 10` Is Not Enough

```promql
count_over_time(
  node_memory_MemAvailable_bytes{job="node"}[10m]
) < 10
```

This returns only series **with at least one sample** in the range whose count is below 10. If a series **has zero samples**, `count_over_time` **does not output a 0 element**, missing targets that lost the metric completely.

The safer pattern uses an **expected target baseline** and `unless` against qualifying series, as in Section 8.2.

### 8.4. Sample Count ≠ Business Job Runs

An exporter can re-serve Gauge `last_backup_success_timestamp_seconds` every 15 seconds, producing `count_over_time(...[10m])≈40` even when backups **haven't run for three days**. That proves the metric **is scraped frequently**, not that **backups succeed frequently**.

For cron/batch jobs, inspect the **business event timestamp** or real job completion counts, not just raw sample counts.

## 9. Business Heartbeats: Fresh Samples With Stale Values

### 9.1. The Problem With Cron, Backup, and Batch Jobs

A backup job runs daily at 02:00. Node Exporter's textfile collector or another exporter continuously emits:

```text
local_backup_last_success_timestamp_seconds{task="daily-backup"} 1796100000
```

This Gauge holds the **Unix timestamp (seconds) of the last successful backup**. Suppose the exporter serves this value every 15 seconds. If the backup **fails for two days**, Prometheus still writes **fresh** samples carrying the old Gauge value.

Queries like:

```promql
absent(local_backup_last_success_timestamp_seconds)

absent_over_time(local_backup_last_success_timestamp_seconds[1h])

count_over_time(local_backup_last_success_timestamp_seconds[1h])
```

all report data is present and scraped steadily. None **proves the backup ran recently**.

### 9.2. Computing the "Age" of Last Success

```promql
time() -
local_backup_last_success_timestamp_seconds{
  job="node",task="daily-backup"
}
```

Result is in **seconds since last success**, assuming the exporter outputs valid Unix seconds:

| Value | Interpretation |
|---:|---|
| `3600` | Last success was ~1 hour ago. |
| `90000` | Last success was ~25 hours ago. |
| `172800` | Last success was ~48 hours ago. |

Example detecting backups overdue past 26 hours:

```promql
time() -
local_backup_last_success_timestamp_seconds{
  job="node",task="daily-backup"
} > 26 * 3600
```

**This is a stale event/heartbeat alert**, not an **absent raw time-series** alert. If the timestamp Gauge itself disappears, the expression returns empty and needs a separate presence alert.

### 9.3. Keep Stale Heartbeat and Missing Metric Alerts Separate

```yaml
groups:
  - name: backup-heartbeat.rules
    interval: 1m
    rules:
      - alert: DailyBackupSuccessOverdue
        expr: |
          time() -
          local_backup_last_success_timestamp_seconds{
            job="node",task="daily-backup"
          } > 26 * 3600
        for: 10m
        labels:
          severity: warning
          category: backup
        annotations:
          summary: "Daily backup overdue on {{ $labels.instance }}"
          description: "Unix timestamp of last success is older than 26 hours; check scheduler, exit codes, and backup storage."

      - alert: BackupHeartbeatMetricMissing
        expr: |
          (
            up{job="node"} == 1
          )
          unless on (job, instance)
          present_over_time(
            local_backup_last_success_timestamp_seconds{
              job="node",task="daily-backup"
            }[10m]
          )
        for: 5m
        labels:
          severity: warning
          category: telemetry
        annotations:
          summary: "Missing backup timestamp metric on {{ $labels.instance }}"
          description: "Exporter is still scraping yet last_success metric had no samples for 10 minutes."
```

`BackupHeartbeatMetricMissing` **assumes all `job="node"` targets must export `task="daily-backup"`**. If only certain hosts run backups, filter the `up` baseline by a capability label like `role="backup"` or use an independent expected-tasks inventory to avoid paging on non-backup hosts.

### 9.4. Why `timestamp(metric)` Differs From `*_timestamp_seconds` Values

```promql
timestamp(local_backup_last_success_timestamp_seconds)
```

returns the **timestamp of the sample selected by Prometheus** (when the sample was recorded per TSDB semantics). If an exporter serves an unchanged Gauge every 15 seconds, `timestamp(metric)` remains very fresh.

By contrast:

```promql
local_backup_last_success_timestamp_seconds
```

is the **business value**: Unix timestamp of the last successful backup. Thus:

```promql
# Age of the scraped metric sample:
time() - timestamp(local_backup_last_success_timestamp_seconds)

# Age of the business event:
time() - local_backup_last_success_timestamp_seconds
```

The two expressions **are not equivalent**. The first can stay tiny (metric scraped freshly) while the second grows huge (backup overdue).

If an exporter provides client-side sample timestamps instead of scrape timestamps, verify instrumentation semantics and `honor_timestamps` before interpreting sample freshness.

### 9.5. When a Job Has Never Succeeded

An exporter might initialize `last_success_timestamp_seconds = 0` before any run succeeds. Then `time() - 0` is huge and the overdue alert triggers—often fine if backups **should already have succeeded**.

However, newly deployed jobs need a **grace period** before their first run. You can use:

- A creation Gauge like `job_created_timestamp_seconds` to enforce SLA relative to deployment time.
- Expected schedules and rules skipping the initial run window.
- An explicit initial-state metric separating never-run vs. failed vs. succeeded.

Never pick `0` as "latest success" if it really means "never ran."

### 9.6. Using the Textfile Collector

With Node Exporter's textfile collector:

- Write Gauge `local_backup_last_success_timestamp_seconds` with Unix seconds **as the metric value**.
- Do not attach **client-side sample timestamps** to lines in `.prom` textfile files; Node Exporter textfile collector does not support sample timestamps that way.
- Write `.prom` files **atomically** so scrapes never read half-written files.
- Monitor `node_textfile_scrape_error` and `node_textfile_mtime_seconds` where available; they track file read errors and file mtime, **different** from success event age inside the Gauge.

A freshly scraped `.prom` file does not mean the cron job actually ran. If a script hangs and stops updating the file, `last_success` keeps the stale timestamp; only the stale-event alert catches it properly.

## 10. Choosing Alert Timings: Windows, `for`, `keep_firing_for`

### 10.1. Lifecycle of an Alerting Rule

```mermaid
stateDiagram-v2
    [*] --> Inactive
    Inactive --> Pending: expr starts returning series
    Pending --> Firing: condition holds for >= for
    Pending --> Inactive: expr stops returning series before for
    Firing --> Inactive: condition clears (no keep_firing_for)
    Firing --> Firing: keep_firing_for active after expr clears
```

Practical semantics:

- **Inactive:** no active alert instance for that label set.
- **Pending:** expression continuously returns an element yet has not reached `for`.
- **Firing:** expression held for `for` and can be sent to Alertmanager.
- **Resolved/inactive:** after the condition clears and any hold window finishes, Prometheus stops sending it as firing.

Prometheus **evaluates alerts by vector element presence**, not whether the element equals 1 or 0. Alert instance labels must stay stable to accumulate `for`.

### 10.2. `for` Dampens Noise Yet Adds Detection Lag

```yaml
- alert: NodeExporterScrapeDown
  expr: up{job="node"} == 0
  for: 3m
```

With a 1-minute evaluation interval and scrape failure beginning before 12:00:

| Evaluation time | Theoretical state |
|---|---|
| 12:00 | Condition appears → **pending**. |
| 12:01 | Still pending. |
| 12:02 | Still pending. |
| 12:03 | Condition persists → **firing**. |

If the exporter recovers with `up=1` at 12:02, `up==0` drops the element; that pending run ends with no firing alert.

### 10.3. `keep_firing_for` Holds Firing After Condition Clears

```yaml
- alert: NodeExporterScrapeDown
  expr: up{job="node"} == 0
  for: 3m
  keep_firing_for: 5m
```

`keep_firing_for: 5m` curbs **flapping** when `up` flips between 0 and 1, or when data drops briefly. It keeps the alert **firing** for the configured window after the condition last held.

Understand the trade-offs:

- It **never promotes an alert that hasn't met `for` into firing**.
- It **does not fix lost data**, nor replace dedicated telemetry alerts.
- It can keep alerting after recovery; responders must check timestamps and raw metrics for live status.

### 10.4. Choosing Timings by Signal Type

| Symptom | Example interval | Suggested expression | Timing guidance |
|---|---|---|---|
| Scrape failure | Scrape 15s | `up==0` | Few minutes `for` to ignore brief blips; match SLO. |
| Metric vanished from exporter | Scrape 15s | `up==1 unless metric` | `for` aligned with lookback/staleness. |
| Metric has zero raw samples | Scrape 15s | `absent_over_time(metric[10m])` | Triggers only after **full window** is sample-free; account for extra `for`. |
| Metric has too few samples | Scrape 15s | `up==1 unless count_over_time(metric[10m])>=N` | Pick N from expected scrapes minus tolerated misses. |
| Backup success overdue | Daily | `time()-last_success > 26h` | Align to schedule, max runtime, grace period. |
| Target lost from service discovery | Periodic inventory | `expected_info unless up` | Needs independent baseline; wait depends on autoscaling/maintenance. |

Never apply one `for: 5m` blindly across all signal types. Total scrape loss needs different urgency than a once-daily batch job.

### 10.5. One Rule for Missing Data — Avoid Shifting Labels

If an alert expression includes `pod_uid` or `container_id` changing on every rollout, it spawns **new alert instances**, resetting `for`. Consider alerting on durable logical labels (`cluster,namespace,service`) for service-level goals while keeping physical labels needed for diagnosis.

Never strip every label merely to cut alert counts, as that merges distinct targets into one ambiguous fault.

## 11. "Zero-Filling Missing Data" Can Mask Faults — Or Spawn False Alerts

### 11.1. Why `or vector(0)` Is Dangerous

```promql
my_metric or vector(0)
```

`vector(0)` is **an unlabeled element with value 0**. It knows nothing about missing `job`/`instance` labels. On a multi-series labeled vector, `or` creates **an extra unlabeled series** rather than filling 0 per missing target.

In an alert:

```yaml
# WRONG: result containing 0 is still treated as an active alert.
- alert: MyMetricHighWrong
  expr: my_metric or vector(0)
```

This rule can alert nonstop because at least one element comes from `vector(0)`, even while `my_metric` is healthy.

### 11.2. Zero-Fill Only Where Business Semantics Permit

Some metrics like error Counters don't emit series **for label combinations that never errored**. You may want to represent **0 errors** for an **active target** using an explicit baseline:

```promql
(
  sum by (job, instance) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
)
or on (job, instance)
(
  0 * up{job="api"}
)
```

When error series are absent while `up` sees the target, this synthesizes float 0 from the baseline. **Yet this is strictly conditional**, not proof of zero errors: if instrumentation broke or counters suddenly vanished, zero-filling **hides the outage**.

Also `0 * up` equals 0 even when `up=0`; so to mean "0 errors on successfully scraped targets," filter the baseline:

```promql
0 * (up{job="api"} == 1)
```

paired with a separate `up==0` alert.

### 11.3. Never Alert Directly on a `bool` Vector

```promql
my_metric == bool 0
```

returns **0 when `metric != 0`** and **1 when `metric == 0`**, yet **both are output elements**. To alert only when equal to 0, use:

```promql
my_metric == 0
```

or `(my_metric == bool 0) == 1` if `bool` is mandatory in an intermediate step.

### 11.4. Never Treat Grafana "No Data" as 0

Grafana offers display transforms/null handling (connect points, show zero, No value), which are **UI presentation options**—they do not turn missing Prometheus series into measured 0s.

A Grafana-managed alert has its own **No Data** / **Error** policies, separate from Prometheus alerting rules. Never conflate the two engines: verify whether an alert runs in **Prometheus** or **Grafana Alerting** and apply the right semantics.

## 12. Monitoring the Monitor: When Prometheus Itself Stops Running

### 12.1. Limits of Self-Monitoring

Every rule above is **evaluated periodically by Prometheus**. If Prometheus **shuts down**, rules stop running and zero new alerts leave that instance—even:

```promql
absent(up{job="prometheus"})
```

A dead Prometheus server cannot detect its own death. That is a fundamental limit of self-monitoring.

### 12.2. External Monitoring or HA

Options:

- **Another independent Prometheus** scrapes the primary Prometheus's health/metrics endpoint and alerts on `up==0` when expected.
- **External blackbox probe** (HTTP/TCP or API readiness) from an independent monitoring domain outside the same failure domain.
- **HA monitoring** with proper alert routing/dedup in Alertmanager to survive single-replica failure.
- **Watchdog / dead man's switch** sending a steady heartbeat through the alerting pipeline to an external monitor.

**Caution:** if both HA Prometheus replicas share one cluster, network, Alertmanager, or storage, a shared failure can still silence both. Separate failure domains per risk appetite.

### 12.3. A Watchdog Only Works If Something Checks for "Missing Heartbeat"

Example:

```yaml
- alert: Watchdog
  expr: vector(1)
  labels:
    severity: none
    category: monitoring-pipeline
  annotations:
    summary: "Heartbeat signal for alerting pipeline monitoring"
```

The rule continuously outputs one element, so `Watchdog` stays firing whenever Prometheus and its rule engine work.

**Watchdog firing alone does not prove the whole pipeline works.** An **external system** must expect the heartbeat through Alertmanager/integration and alert when **it stops arriving** within the allowed interval. Route Watchdog appropriately in Alertmanager so it doesn't wake on-call as a permanent incident.

### 12.4. Rule Evaluation Failures Are Also Loss of Observability

Even while Prometheus runs and scrapes succeed, alerting rules can **fail to evaluate** due to query errors, resource exhaustion, incompatible data, or slow rule groups.

Self-monitoring metrics like `prometheus_rule_evaluation_failures_total` and `rule_group_iterations_missed_total` (where exposed in your version/label set) reveal failed/skipped evaluations; inspect the Rules API, logs, and `prometheus_rule_group_last_duration_seconds` or equivalent version-specific metrics.

Never hinge critical alerts **solely** on a rule group prone to errors without independent monitoring.

## 13. Layered Sample Ruleset Separating Root Failure Modes

This example separates **distinct signals** instead of cramming everything into one alert. Adapt `job="node"`, `instance`, `cluster`, metric names, and thresholds to your real environment before using.

```yaml
groups:
  - name: node-observability-health
    interval: 1m
    rules:
      # Layer 1: Target still in discovery yet scrape fails.
      - alert: NodeExporterScrapeDown
        expr: up{job="node"} == 0
        for: 3m
        keep_firing_for: 2m
        labels:
          severity: warning
          failure_layer: scrape
        annotations:
          summary: "Scrape failed: {{ $labels.instance }}"
          description: "Check target status, /metrics endpoint, TLS/auth, and network."

      # Layer 2: Target up yet mandatory memory metric completely absent.
      - alert: NodeMemoryMetricAbsent
        expr: |
          (up{job="node"} == 1)
          unless on (job, instance)
          present_over_time(
            node_memory_MemAvailable_bytes{job="node"}[5m]
          )
        for: 2m
        labels:
          severity: warning
          failure_layer: metric
        annotations:
          summary: "Missing memory metric: {{ $labels.instance }}"
          description: "Node Exporter is still up, yet 5 minutes passed with no raw memory samples."

      # Layer 3: Metric exists yet sample count is too sparse for scrape interval.
      - alert: NodeMemoryTelemetrySparse
        expr: |
          (up{job="node"} == 1)
          unless on (job, instance)
          (
            count_over_time(
              node_memory_MemAvailable_bytes{job="node"}[10m]
            ) >= 20
          )
        for: 3m
        labels:
          severity: warning
          failure_layer: telemetry-quality
        annotations:
          summary: "Insufficient memory samples: {{ $labels.instance }}"
          description: "Memory data has fewer than 20 samples/10m or is completely absent."

      # Layer 4: Data present and genuinely breaches threshold.
      - alert: NodeMemoryAvailableLow
        expr: |
          node_memory_MemAvailable_bytes{job="node"} < 2 * 1024^3
        for: 10m
        labels:
          severity: critical
          failure_layer: resource
        annotations:
          summary: "Low available memory: {{ $labels.instance }}"
          description: "MemAvailable below 2 GiB continuously for 10 minutes. Check memory pressure and workload."

      # Layer 5: Entire job has zero up targets left (not per-node).
      - alert: AllNodeTargetsDisappeared
        expr: absent(up{job="node"})
        for: 5m
        labels:
          severity: critical
          failure_layer: discovery
        annotations:
          summary: "No remaining targets for job node"
          description: "Check scrape_config and discovery; if nodes are expected, inventory/SD may be broken."
```

### 13.1. Avoiding Overlapping Alerts

`NodeMemoryMetricAbsent` and `NodeMemoryTelemetrySparse` can **fire together** when an UP target loses the metric completely. That is valid PromQL, yet sends **two notifications for one cause**.

Operational choices:

- Keep one combined "sparse or missing" alert if they share a runbook, using `unless ... (count_over_time>=N)`.
- Keep both alerts with different severities/runbooks and configure Alertmanager grouping/inhibition to suppress the secondary one.
- Do not suppress "memory low" merely because metrics went stale if you still need visibility into severe pressure preceding data loss; base this on risk and SLOs.

### 13.2. `AllNodeTargetsDisappeared` Still Carries an Explicit Assumption

`absent(up{job="node"})` assumes **at least one target must always exist** in job node. For ephemeral workloads that legitimately scale to zero, this alert misfires.

To catch **individual nodes disappearing from discovery**, do not rely on that rule alone; use `expected_scrape_target_info unless up` as in Section 7.5. If inventory itself can fail, monitor the **inventory source** and run external monitoring.

### 13.3. Alert Labels vs. Annotations

`labels` (like `severity`, `failure_layer`, `team`, `cluster`) identify, route, and group alert instances; changing them impacts `for`, deduplication, and notification routes.

`annotations` carry explanations, remediation steps, and runbook links. Templates work well:

```yaml
annotations:
  summary: "Exporter {{ $labels.instance }} cannot be scraped"
  description: "Current up metric = {{ $value }} for job {{ $labels.job }}."
```

However, on `absent(...)` alerts, `instance` labels may **not exist**; `{{ $labels.instance }}` will render nothing useful. Design output labels around the question each alert asks, and never try to deduce a specific instance from global `absent`.

### 13.4. Alertmanager Handles Notifications, Not PromQL

Prometheus evaluates expressions and tracks pending/firing states. **Alertmanager** handles grouping, deduplication, inhibition, silences, and routing to on-call channels. A silence in Alertmanager can **withhold notifications** even while the alert stays firing.

So when debugging "no alert received," check every step:

1. Does the PromQL expression return output?
2. Is the rule inactive, pending, or firing?
3. Is the rule group evaluating cleanly?
4. Is the alert reaching Alertmanager?
5. Is Alertmanager routing cleanly, or hitting a silence, inhibition, or receiver error?

"No notification" does not equal "No active alert," and neither proves "Service healthy."

## 14. Investigation Workflow When a Dashboard Line Disappears

### Step 1 — Identify Datasource, Query, and Timestamp

Is the Grafana panel querying **raw metrics**, **recorded metrics**, a **remote backend**, or a **Grafana-managed alert**? A range query with a `step` behaves differently from an instant query at a single timestamp; sometimes a series disappears sparsely due to PromQL filtering rather than stopped scrapes.

Record:

- Metric name and full label selectors.
- Start/end/step and timezone.
- Last timestamp **with a raw sample** and first timestamp **without**.
- Exact Prometheus/backend instance queried.

### Step 2 — Check Whether the Target Is in Discovery

Inspect **Status → Targets**, or the HTTP API:

```bash
curl -fsS 'http://localhost:9090/api/v1/targets?state=active'
```

Inspect `job`, `instance`, target health, last scrape, and scrape error. If the target **is no longer in active targets**, check service discovery, relabeling, scrape configs, and workload lifecycle rather than searching only for `up==0`.

### Step 3 — Check `up` at the Exact Timestamp

```promql
up{job="node",instance="node-1:9100"}
```

| Result | Investigation direction |
|---|---|
| 1 | Latest scrape succeeded; inspect application metrics next. |
| 0 | Scrape failed; check endpoint/network/auth/timeout. |
| Empty | Target unseen/gone at query time, or wrong selector; check discovery/inventory. |

Note: if the target's real `instance` label is another DNS name or IP, empty query results may come from a **wrong selector**, not a vanished target.

### Step 4 — Check Raw Metric and Presence

```promql
node_memory_MemAvailable_bytes{
  job="node",instance="node-1:9100"
}

absent(node_memory_MemAvailable_bytes{
  job="node",instance="node-1:9100"
})

count_over_time(node_memory_MemAvailable_bytes{
  job="node",instance="node-1:9100"
}[10m])
```

Never check only `node_memory_MemAvailable_bytes < threshold`; under no data, it fires nothing without proving the threshold is safe.

### Step 5 — Separate Missing Raw Metrics From Recording Rule Failures

If raw metrics exist yet:

```promql
job:node_memory_available_bytes:avg5m
```

has no data, inspect the Rules page, evaluation errors, grouping labels, rule files, and whether raw samples existed long enough for the window.

Recording rules lose series due to empty outputs, vector matching errors, mixed sample types, group `limit`, or missed group iterations; never blame the exporter before checking.

### Step 6 — Check Query Mechanics and Labels

For multi-dimensional metrics:

```promql
node_filesystem_avail_bytes{job="node"}
```

inspect `device`, `mountpoint`, `fstype`, and other labels. A series disappearing from `mountpoint="/var"` when a mount renames or switches device is an **entity change**, not necessarily a downed host.

PromQL clauses like `sum by(...)`, `topk(...)`, and `on(...)` can **drop/split labels or filter out series**. If raw metrics exist yet the final expression is empty, check layer by layer.

### Step 7 — Check Alertmanager If the Rule Is Truly Firing

If Prometheus already displays the alert firing yet zero notifications arrive, inspect routes, silences, inhibition, and receivers. If Prometheus itself is down, rely on independent external monitoring instead of expecting internal rules to fire.

## 15. Commonly Confused Edge Cases

| Symptom | Question to ask | Suitable expression / fix |
|---|---|---|
| `up=0`, metrics missing | Did target scrape fail? | `up == 0` |
| `up` vanished with target | Is target still in desired inventory? | `expected_scrape_target_info unless on(K) up` |
| One node lost a metric, others still have it | Which node lost the metric? | `(up==1) unless on(K) metric` |
| Whole job has no metric left | Are there any series left at all? | `absent(metric{job="..."})` |
| Zero raw samples in past 10m | Is the window completely empty? | `absent_over_time(metric[10m])` |
| 1 sample in 10m when 40 expected | Is sample density adequate? | `count_over_time(metric[10m])` against expected baseline |
| Node up, memory dangerously low | Sample present and breaching threshold? | `node_memory_MemAvailable_bytes < threshold` |
| Backup stalled yet timestamp still scraped | How old is last success? | `time()-last_success_timestamp_seconds > deadline` |
| Grafana No Data yet Prometheus rule silent | Which engine runs the alert? | Separate Prometheus vs. Grafana Alerting and query type |
| Alert has value `0` yet stays firing | Was `bool` used in `expr`? | Use filtering comparisons, avoid raw `bool` output |
| All alerts stopped arriving | Is the monitoring pipeline alive? | External probe/HA/watchdog |
| Firing alert resolved when metric dropped | Did threshold query turn empty? | Run parallel telemetry presence alerts |
| One mount vanished while host keeps others | What is the expected mount key? | Per-filesystem inventory + `unless on(job,instance,device,mountpoint)` |

### 15.1. Case Study: Network Failure vs. Collector Failure?

Server `node-2` loses its memory metric for 15 minutes.

**Observation 1:**

```text
up{instance="node-2:9100"} = 0
node_memory_MemAvailable_bytes{instance="node-2:9100"} = absent
```

Proper conclusion: **scrape failure** is the primary lead. Insufficient evidence to blame the memory collector. Check port, HTTP response, TLS, exporter process, or network.

**Observation 2:**

```text
up{instance="node-2:9100"} = 1
node_memory_MemAvailable_bytes{instance="node-2:9100"} = absent
```

Proper conclusion: target scrapes succeed, yet the metric was dropped/renamed or the collector failed. Check collector config, exporter logs, metric names, `/metrics`, and relabeling (`metric_relabel_configs` may drop metrics post-scrape).

**Observation 3:**

```text
up{instance="node-2:9100"} = absent
expected_scrape_target_info{instance="node-2:9100"} = 1
```

Proper conclusion: **target no longer has a current `up` series despite still being expected in inventory**. Investigate discovery, target relabeling, and inventory drift. Do not claim `up=0` once `up` has disappeared.

### 15.2. Case Study: Overdue Batch Without Scrape Errors

A backup last succeeded at 01:00 three days ago. Node Exporter keeps returning HTTP 200 and exposing:

```text
up{job="node",instance="backup-1:9100"} 1
local_backup_last_success_timestamp_seconds{task="daily-backup"} <3-day-old timestamp>
```

`absent(metric)` and `absent_over_time(metric[10m])` **fail to catch overdue runs** while the metric is re-scraped every 15 seconds. The **right alert** checks `time() - last_success_timestamp_seconds`. Pair it with a telemetry alert to catch genuine metric loss too.

## 16. Testing Alerting Rules Instead of Checking Syntax Alone

### 16.1. Validating Config with `promtool check rules`

In a lab, save illustrative rules as `missing-data.rules.yml` and run:

```bash
promtool check rules missing-data.rules.yml
```

This verifies syntax and structure of the rules file; it **does not connect to Prometheus runtime**, simulate vanished targets, or verify semantic behavior. To test state and labels as samples vary, run **unit tests** or test on a lab Prometheus server.

### 16.2. Sample Rules Dedicated to Unit Testing

**Illustrative file `missing-data.lab.rules.yml`:**

```yaml
groups:
  - name: missing-data-lab
    interval: 1m
    rules:
      - alert: LabNodeExporterDown
        expr: up{job="node"} == 0
        for: 2m
        labels:
          severity: warning

      - alert: LabNodeMemoryMetricMissing
        expr: |
          (up{job="node"} == 1)
          unless on (job, instance)
          present_over_time(
            node_memory_MemAvailable_bytes{job="node"}[2m]
          )
        for: 1m
        labels:
          severity: warning
```

These two rules separate causes: **down** checks only `up=0`, while **metric missing** checks only `up=1` targets lacking memory samples over two minutes.

### 16.3. Sample Time-Based Alert Firing Test

**Illustrative file `missing-data.lab.test.yml`:**

```yaml
rule_files:
  - missing-data.lab.rules.yml
evaluation_interval: 1m

tests:
  # Test A: target goes down at 2m, for=2m → fires at 4m.
  - name: scrape-down
    interval: 1m
    input_series:
      - series: 'up{job="node",instance="node-a:9100"}'
        values: '1 1 0 0 0 0'
      - series: 'node_memory_MemAvailable_bytes{job="node",instance="node-a:9100"}'
        values: '1024x5'
    alert_rule_test:
      - eval_time: 3m
        alertname: LabNodeExporterDown
        exp_alerts: []

      - eval_time: 4m
        alertname: LabNodeExporterDown
        exp_alerts:
          - exp_labels:
              job: node
              instance: node-a:9100
              severity: warning

  # Test B: target stays up yet memory sample turns stale.
  - name: missing-memory
    interval: 1m
    input_series:
      - series: 'up{job="node",instance="node-b:9100"}'
        values: '1x6'
      - series: 'node_memory_MemAvailable_bytes{job="node",instance="node-b:9100"}'
        values: '1024 stale _ _ _ _ _'
    alert_rule_test:
      - eval_time: 4m
        alertname: LabNodeMemoryMetricMissing
        exp_alerts:
          - exp_labels:
              job: node
              instance: node-b:9100
              severity: warning
```

Run in the directory containing **both files**:

```bash
promtool test rules missing-data.lab.test.yml
```

Symbol meanings:

- `1x6` yields seven samples of value 1 at one-minute steps starting from t=0.
- `stale` simulates a staleness marker indicating the series went stale.
- `_` denotes a **missing sample at that step** in test notation.
- `for: 2m` requires the result to stay present for two minutes to transition from pending to firing.
- `exp_alerts: []` asserts **no corresponding firing alerts** at that timestamp.

**Example limitations:** exact transition timings should be executed with your deployed `promtool` version. These files are **for learners to run** in a lab, not claims that they were executed inside this lesson repository.

### 16.4. Testing "Metric Unseen" vs. "Value Equal to 0"

Given metric `demo_queue_depth`:

```text
t=0m: series {job="demo"} has sample value=0
t=1m: series has sample value=7
t=2m: series stale, no valid samples left
```

Expressions to distinguish:

```promql
# At t=0m: returns element 0 → if used directly as an alert, it alerts.
demo_queue_depth{job="demo"}

# At t=0m: returns element value=0; t=1m: empty; t=2m: empty.
demo_queue_depth{job="demo"} == 0

# Once series leaves instant selector: returns 1.
absent(demo_queue_depth{job="demo"})

# Once whole window has no raw samples: returns 1.
absent_over_time(demo_queue_depth{job="demo"}[5m])
```

Good unit tests assert **state transition timestamps**, **alert label sets**, and **persistence durations**, not merely "did the query return something."

### 16.5. Testing One Target Missing Out of Many

Suppose three nodes A, B, C all have `node_memory_MemAvailable_bytes`, then B loses the metric. Query:

```promql
absent(node_memory_MemAvailable_bytes{job="node"})
```

still returns **empty** because A and C have data. Unit tests should prove:

```promql
(
  up{job="node"} == 1
)
unless on (job, instance)
node_memory_MemAvailable_bytes{job="node"}
```

returns only B. This is why you must test both **entire-job loss** and **partial loss** alongside `absent(...)`.

### 16.6. Checking via HTTP API at the Same Timestamp

```bash
# Inspect expression at a specific timestamp.
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=(up{job="node"} == 1) unless on(job,instance) node_memory_MemAvailable_bytes{job="node"}' \
  --data-urlencode 'time=2026-12-01T12:00:00Z'

# Inspect current rule / alert states.
curl -fsS 'http://localhost:9090/api/v1/rules'
curl -fsS 'http://localhost:9090/api/v1/alerts'
```

In query API responses, check **`status`**, result data, and any backend `warnings` or `infos`. A response `status="success"` with `data.result=[]` proves only that the expression emitted nothing at that tick—not that all targets are healthy.

## 17. Designing Runbooks and Triage Priorities

### 17.1. Failure-Layer Classification Prevents Wild Goose Chases

| Alert | Failure layer | Investigate first | Never conclude |
|---|---|---|---|
| `NodeExporterScrapeDown` | Scrape / network | Targets page, scrape error, exporter endpoint | "CPU/memory must be over threshold." |
| `AllNodeTargetsDisappeared` | Discovery / config | Scrape configs, service discovery, relabeling | "Every node died." |
| `NodeMemoryMetricAbsent` | Collector / instrumentation | Is metric at `/metrics`, metric relabeling, exporter flags | "Node is out of memory." |
| `NodeMemoryTelemetrySparse` | Sampling / scrape quality | Scrape interval, failures, pipeline lags | "App is reporting 0." |
| `DailyBackupSuccessOverdue` | Scheduler / business job | Schedule, exit code, last success, backup destination | "Exporter is down." |
| `NodeMemoryAvailableLow` | Real resource | Memory pressure, workload, leak, OOM | "Metric is missing." |
| External `Watchdog` missing | Monitoring pipeline | Prometheus, rule engine, Alertmanager, transport, receiver | "No incidents exist." |

### 17.2. Designing Severity

Suggestions, **not mandatory standards for every operations team**:

- **Critical:** loss of visibility across an entire critical production cluster, monitoring infrastructure stopped signaling, or telemetry loss for a critical SLO alert.
- **Warning:** a single exporter down briefly, a non-critical metric missing, or rising missing-sample rates.
- **Info:** a workload cleanly scaled to zero per schedule, or event-scoped data no longer needed after job completion.

Severity hinges on **recoverability, blast radius, SLOs, and needed human response**; never mark every metric absence critical.

### 17.3. Adding Contextual Runbook and Dashboard Links

Example:

```yaml
annotations:
  summary: "Node {{ $labels.instance }} lost memory metric"
  description: "Scrapes succeed yet memory collector stopped providing required samples."
  runbook_url: "https://docs.example.net/runbooks/node-metric-absent"
```

`runbook_url` here is an **illustrative URL**. In real deployments, point to genuine internal operational docs so on-call is never stranded on a placeholder link.

A minimal runbook needs:

1. **Expected entities** and metric meaning.
2. Paths to exporter `/metrics` and Prometheus Targets.
3. PromQL queries for `up`, raw metric selector, and presence test.
4. Labels separating cluster, namespace, service, instance.
5. Escalation triggers (cluster-wide loss, multi-job failures, lost inventory source).
6. When silencing is allowed (approved maintenance, valid autoscaling).

### 17.4. Alerts Do Not Replace Data Governance

Missing-data alerts cannot replace:

- **Change control over label and metric names** in instrumentation.
- **Consistency of scrape configs and discovery**.
- **Cardinality/retention budgets** preventing backend overload.
- **QA on recording rules** and vector matching.
- **Per-tenant access controls**.
- **Contingency runbooks** when monitoring goes completely offline.

A "green" dashboard built by turning No Data into zero looks prettier, yet is far riskier than one that clearly highlights **missing data**.

## 18. Practice Exercises with Solutions

**Common context:** assume Prometheus scrapes Node Exporter with `job="node"`. Metrics `expected_scrape_target_info` and `local_backup_last_success_timestamp_seconds` are **custom example metrics**, not standard built-ins on every Prometheus. Replace illustrative names and labels with real exporter data.

### 18.1. Exercise 1 — Value 0 vs. No Longer Existing

At 12:00, `demo_queue_depth{instance="a"} = 0`. At 12:05, the series went stale with no current raw samples.

**Question:** at 12:00 and 12:05, what does `demo_queue_depth == 0` return?

**Solution:** at 12:00, the expression returns **one element with value 0** because the filtering comparison matches. At 12:05, once stale, it returns no elements. **No element** differs from **an element equal to 0**.

### 18.2. Exercise 2 — `bool` in Alerts

A metric has `cpu_ratio=0.3` and an alert is written:

```yaml
- alert: CpuHighWrong
  expr: cpu_ratio > bool 0.9
```

**Question:** can the alert activate?

**Solution:** **yes**, because the expression returns sample **0** for the series not exceeding the threshold. Alerting rules act on **output vector presence**, not 0/1 values. Fix to `cpu_ratio > 0.9` or filter `bool` results with `==1`.

### 18.3. Exercise 3 — Scrape Failure and `up=0`

`up{job="node",instance="a"}=0` continuously for four minutes. Write an alert activating after at least three minutes.

**Solution:**

```yaml
- alert: NodeExporterScrapeDown
  expr: up{job="node",instance="a"} == 0
  for: 3m
```

This requires the target to remain discovered so `up` exists; if it vanishes from discovery, use another alert layer.

### 18.4. Exercise 4 — One Node Missing Out of 100

Job `node` has 100 targets. Node B loses `node_memory_MemAvailable_bytes` while 99 nodes retain it. Why doesn't:

```promql
absent(node_memory_MemAvailable_bytes{job="node"})
```

detect B?

**Solution:** `absent` only returns 1 when **zero series exist across the entire selector**. Since 99 nodes still emit the metric, `absent` returns empty. To catch B, compare against a baseline:

```promql
(up{job="node"} == 1)
unless on(job, instance)
node_memory_MemAvailable_bytes{job="node"}
```

assuming B remains `up=1` with matching labels.

### 18.5. Exercise 5 — `absent` vs. `absent_over_time`

A metric just went stale, yet its last valid sample was two minutes ago. With `[10m]`, does `absent_over_time(metric[10m])` immediately return 1?

**Solution:** **no** while the last sample remains inside the 10-minute window. `absent(metric)` can return 1 at the current instant once stale, whereas `absent_over_time` waits until **the entire window holds no valid raw samples**.

### 18.6. Exercise 6 — Why Doesn't `up==0` Catch a Removed Target?

A ServiceMonitor or target relabeling edit removes `node-3:9100` from active targets. No current `up{instance="node-3:9100"}` exists.

**Solution:** `up==0` only checks existing `up` elements equal to 0. It **cannot conjure series** for vanished node-3. Use an independent **expected target** list:

```promql
expected_scrape_target_info == 1
unless on (cluster, job, instance)
up
```

and confirm `cluster,job,instance` align across both sides.

### 18.7. Exercise 7 — Sparse Raw Samples

A target with a 15-second scrape interval yields only 3 memory samples over 10 minutes, with `up=1` on the latest scrape. Write a query catching targets lacking at least 10 samples.

**Solution:**

```promql
(up{job="node"} == 1)
unless on (job, instance)
(
  count_over_time(node_memory_MemAvailable_bytes{job="node"}[10m]) >= 10
)
```

Using only `count_over_time(metric[10m]) < 10` misses targets **with zero samples**; the `up` baseline catches both total loss and sparseness.

### 18.8. Exercise 8 — Sample Timestamp vs. Business Timestamp

A backup hasn't succeeded for 48 hours yet Node Exporter still exposes `last_success_timestamp_seconds` every 15 seconds.

**Question:** which expression detects backups overdue past 26 hours?

**Solution:**

```promql
time() -
local_backup_last_success_timestamp_seconds{
  job="node",task="daily-backup"
} > 26 * 3600
```

`time()-timestamp(metric)` stays tiny because samples are scraped freshly; it does not reflect **backup event age**.

### 18.9. Exercise 9 — `absent` on a Threshold-Filtered Expression

All nodes have >10 GiB available memory. What happens with:

```promql
absent(node_memory_MemAvailable_bytes{job="node"} < 2 * 1024^3)
```

**Solution:** the inner comparison returns zero elements because **all nodes are comfortably above the low threshold**, so `absent` returns 1 and fires a **false alert**. To alert on missing metrics, use `absent(node_memory_MemAvailable_bytes{job="node"})` or per-instance baselines. Never wrap threshold expressions in `absent` and call it "missing metric."

### 18.10. Exercise 10 — One Mount Vanishes While Other Mounts Remain

A host has filesystems `/` and `/var`. `/var`'s metric disappears while `/` remains.

**Question:** why doesn't `(up==1) unless on(job,instance) node_filesystem_avail_bytes` alert?

**Solution:** RHS still contains **a filesystem sample** for that job/instance, filtering the target out. Tracking individual mounts requires per-mount expected inventory carrying `job,instance,device,mountpoint` matched on **all identifying keys**:

```promql
expected_filesystem_info == 1
unless on(job, instance, device, mountpoint)
present_over_time(node_filesystem_avail_bytes[10m])
```

### 18.11. Exercise 11 — Why Do `for` and Range Absence Stack Delays?

An alert uses `absent_over_time(metric[10m])` and `for: 5m`. After the final sample, when can it fire?

**Solution:** after a **10-minute sample-free window**, the expression begins returning 1; then **another 5 minutes** of persistence are required to fire. Total lag is around **15 minutes** plus evaluation alignment, assuming no sample returns.

### 18.12. Exercise 12 — Does `keep_firing_for` Recover Lost Data?

An alert is firing; the expression stops returning series because the exporter lost the metric. What does `keep_firing_for: 5m` mean?

**Solution:** the alert **stays firing during the hold window** after the condition last held, avoiding false flapping/resolutions. It **never restores metrics** and can leave responders unsure whether the fault cleared or telemetry died. Maintain separate telemetry alerts.

### 18.13. Exercise 13 — Separating Severities for Target Down vs. Metric Missing

An API target fails scrapes (`up=0`). Simultaneously, the missing-memory expression returns nothing because its baseline filters `up==1`.

**Solution:** this is intentional design: prioritize the **scrape-down alert** instead of piling on secondary memory-missing alerts caused by scrape failure. Only check collector completeness once `up=1` recovers.

### 18.14. Exercise 14 — `absent_over_time` on a Daily-Only Batch Metric

A metric is pushed **once per day** and not re-served between runs. Is:

```promql
absent_over_time(batch_job_completed_total[10m])
```

appropriate?

**Solution:** usually **no**, because the metric has zero raw samples between runs even when the job works normally. Use a **cadence-matched window** or a continuously scraped Gauge storing **last completion/last success Unix seconds**, paired with an SLA-matched freshness alert.

### 18.15. Exercise 15 — Is Autoscaling to Zero a Lost Target?

A worker service scales to zero on schedule, and `absent(up{job="worker"})` returns 1.

**Solution:** the query works mechanically, yet the **alert is semantically wrong** when zero workers are wanted. Compare against desired replicas or time-aware inventory. Alerts should ask "is an expected target missing?", rather than assuming every job runs 24/7.

### 18.16. Exercise 16 — Alertmanager Silences

Prometheus shows `NodeExporterScrapeDown` firing, yet on-call receives no notification. Can you conclude Prometheus stopped running?

**Solution:** no. Inspect Alertmanager routes, grouping, inhibition, silences, receivers, and delivery errors. Prometheus evaluates alerts; Alertmanager delivers notifications. Firing never proves delivery succeeded.

### 18.17. Exercise 17 — What Is `Watchdog` For?

An always-firing `Watchdog` alert uses `expr: vector(1)`. What does it prove?

**Solution:** it proves **on the Prometheus side**, rules can generate periodic signals while running. To verify the **entire pipeline**, an **external system** must watch for that signal arriving via Alertmanager. Checking Watchdog inside Prometheus alone fails to test external delivery.

### 18.18. Exercise 18 — Threshold Alert Vanishes After Exporter Dies

Before 12:00, `node_memory_MemAvailable_bytes < 2GiB` was firing. From 12:00 onward, the exporter fails scrapes and memory samples go stale. Should the resolved threshold alert be read as recovered memory?

**Solution:** **no**. The threshold rule dropped output due to missing metrics, not rising memory. Inspect `up==0`, presence, sample history, and exporter status. `keep_firing_for` can guard against short-term false resolves, yet you must **keep separate telemetry alerts**.

### 18.19. Exercise 19 — Checking `cluster` Labels in Inventory Matching

Expected inventory carries `{cluster="prod-a",job="node",instance="10.0.0.1:9100"}`, while `up` has only `job` and `instance`. Query uses `unless on(cluster,job,instance)`.

**Solution:** mismatched `cluster` labels prevent **matching the same physical target**, triggering false "missing target" alerts. Normalize `cluster` labels or choose a verified unique matching key; **never drop `cluster` unconditionally** if two clusters reuse identical instance addresses.

### 18.20. Exercise 20 — When a Rule Fails to Evaluate

A recording rule computing request rates stops updating. Raw Counters still exist and `up=1`. Is the exporter down?

**Solution:** insufficient evidence. Inspect rule evaluation status, logs, missed group iterations, query errors, grouping labels, and group `limit` overruns. "Missing data" alerts may need to monitor **recorded metrics** alongside raw metrics and scrape health.

### 18.21. Failure-Chain Hands-On Lab

In a **lab environment**, without disrupting production:

1. Run a sample exporter and verify `up=1` alongside a scraped Gauge metric.
2. Create two alerts: one on Gauge threshold, one on `up==0`.
3. Simulate Gauge **breaching threshold**; record pending/firing after `for`.
4. Stop the exporter from returning the Gauge while still returning HTTP 200; verify `up=1`, raw metric absent, and `(up==1) unless metric` activating.
5. Restore the metric; watch the missing-metric alert return inactive once valid samples arrive.
6. Stop the exporter or break the scrape endpoint in lab; confirm `up=0` while the threshold alert loses data.
7. Temporarily drop the target from service discovery; observe live `up` disappearing rather than equaling 0, comparing against inventory if present.
8. Test `absent_over_time(metric[5m])` and time the lag until the window truly contains zero raw samples.
9. Serve a fixed success-timestamp Gauge while scraping regularly; verify `time()-last_success` grows even though `count_over_time` remains high.
10. Run `promtool check rules` and `promtool test rules` on synthetic series (including `stale` and `_`).
11. Contrast `for` and `keep_firing_for`; record when alerts go pending, firing, and resolved.
12. Compare Prometheus Alerts with Alertmanager notifications and test silences/inhibition strictly inside the lab environment.

**Completion criteria:** learners demonstrate **five distinct failure modes**—threshold breach, scrape down, discovery loss, metric missing while up, and overdue business heartbeat—with distinct PromQL, timestamps, alert labels, and diagnostic paths for each.

## 19. Pre-Deployment Checklist for Missing-Data Alerts

- [ ] Identified **which metrics/targets are mandatory** and under what conditions (including autoscaling/maintenance).
- [ ] Separated **resource threshold** alerts from **missing-data** alerts.
- [ ] Know `up=0` means **scrape failed while target remains in discovery**, not vanished target.
- [ ] When catching discovery loss, maintain an **expected set** independent of monitored targets.
- [ ] Never use `absent(metric{job="..."})` to verify **every single instance** has metrics.
- [ ] Use `absent` for missing **across selector at tick**; `absent_over_time` for missing **across entire window**.
- [ ] For per-target presence alerts, use **baseline + `unless on(match_labels)`** with verified labels on both sides.
- [ ] For multi-dimensional metrics like filesystems, define **full expected keys** (`device`, `mountpoint`, etc.).
- [ ] When tracking sample density, use `count_over_time` without expecting missing series to output 0.
- [ ] For batch/cron/backup, compare **`time()` against business timestamp values**, not merely `timestamp(metric)` or presence.
- [ ] Separated **absent metric** from **stale event value** when root causes differ.
- [ ] Never use `metric > bool threshold` or `metric == bool 0` directly as alerts.
- [ ] Never zero-fill missing data with `or vector(0)` without semantic baselines and business rules.
- [ ] Range `[Xm]`, `for`, `keep_firing_for`, and evaluation interval keep detection latency acceptable.
- [ ] Alert labels stay stable and granular; annotations supply diagnostic guidance and runbooks.
- [ ] Accounted for metric renames, label changes, disabled collectors, relabeling drops, and targets leaving SD.
- [ ] Verified rule state and Alertmanager delivery: firing alerts can still be silenced or fail delivery.
- [ ] Deployed **external Prometheus/Alertmanager monitoring** or a dead man's switch for monitor outages.
- [ ] YAML rules pass `promtool check rules` and lab tests covering `pending/firing/no-data`.
- [ ] Checked selectors, cardinality, expected inventory sources, and duplicate-alert risks across failure layers.

## 20. Core Takeaways

**Threshold alerts tell you only that existing data violated a condition; they never prove data is continuously collected.**

Foundational expressions:

```promql
# 1. Known target failing scrapes:
up{job="node"} == 0

# 2. Entire job has zero up series:
absent(up{job="node"})

# 3. Entire selector lacks samples for 10 minutes:
absent_over_time(required_metric{job="node"}[10m])

# 4. Target up yet mandatory metric absent:
(up{job="node"} == 1)
unless on(job, instance)
required_metric{job="node"}

# 5. Target up yet metric lacks sufficient samples in 10 minutes:
(up{job="node"} == 1)
unless on(job, instance)
(count_over_time(required_metric{job="node"}[10m]) >= 10)

# 6. Target vanished from discovery while still in inventory:
expected_scrape_target_info == 1
unless on(cluster, job, instance)
up

# 7. Batch success metric present yet overdue:
time() - last_success_timestamp_seconds > 26 * 3600
```

Names `required_metric`, `expected_scrape_target_info`, and `last_success_timestamp_seconds` are **simulated names**, not guaranteed built-ins on real Prometheus servers. Replace them with verified exporter/inventory metrics.

Reliable alerting demands an **expected entity set**, **stable identity keys**, **sample timing awareness**, **metric semantics**, and **monitoring the alerting pipeline itself**.

## 21. References

- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, `keep_firing_for`, labels/annotations, pending/firing, Alertmanager.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `absent`, `absent_over_time`, `present_over_time`, `count_over_time`, `timestamp`, and `time`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range selectors, lookback, staleness, evaluation timestamps, and labels.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): comparison filtering, `bool`, `unless on(...)`, `or`, `and`, and vector matching.
- [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule group evaluation, limit, query offset, and missed evaluations.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules`, `alert_rule_test`, `promql_expr_test`, `stale` and `_` syntax.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant queries, range queries, `/api/v1/targets`, `/api/v1/alerts`, and `/api/v1/rules`.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape jobs, discovery, relabeling, and collection intervals.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/): routing, silencing, inhibition, grouping, and receiver notifications.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): stable labels and cardinality to prevent duplicate alerts or broken matches.
