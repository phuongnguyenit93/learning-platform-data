# resets and changes to observe value resets or value changes

## 1. Objectives

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus collects metrics via scraping, discovery, and relabeling, stores them in TSDB, and uses PromQL for Grafana, recording rules, and alerts. This lesson explains the two functions `resets()` and `changes()` when observing data fluctuations.

Two seemingly similar questions have completely different meanings:

- **`resets(v range-vector)`:** counts how many times a **counter shows signs of resetting** between consecutive samples in a window.
- **`changes(v range-vector)`:** counts **every time a series' value changes** between consecutive samples.

A counter increasing from 100 to 110 is **one change**, but **not a reset**. A gauge dropping from 10 to 5 can be completely normal; using `resets()` on a gauge easily leads to wrong conclusions. The values returned reflect only **the samples Prometheus actually recorded**, not a complete log of every event that occurred inside the application.

**Learning objectives:** manually compute both functions on timestamped data; pick the right function for counter/gauge/`up`/histogram; write per-instance investigative PromQL; recognize limits caused by missed scrapes or merged labels; and verify expressions before placing them in alerting rules.

## 2. Distinguishing counter, gauge, and histogram

| Metric type | Semantics | Examples | Suitable investigative function |
| --- | --- | --- | --- |
| **Counter** | Increases or stays constant over time, though can drop on reset | `http_requests_total`, `process_cpu_seconds_total` | `resets()` to spot reset signs; `rate()`/`increase()` to measure throughput |
| **Gauge** | Can increase, decrease, or stay constant normally | `queue_depth`, `memory_usage_bytes`, `up` | `changes()` when counting value transitions |
| **Classic histogram** | Multiple float series `_bucket`, `_count`, `_sum` | `http_request_duration_seconds_count` | `resets()` on counter-like bucket/count series |
| **Native histogram** | Single histogram sample holding count and buckets, can be counter/gauge histogram | Native `http_request_duration_seconds` | Both functions supported; resets check internal components |

A `queue_depth` metric dropping from 9 to 4 may simply mean a worker processed 5 tasks. A Counter `http_requests_total` dropping from 1000 to 10 may mean the exporter or process restarted, **or that Prometheus is mistaking two backends for a single instance**.

For float series, PromQL does not store a separate runtime type distinguishing counters from gauges; the `_total` suffix is only a convention. Always read the metric definition in instrumentation/exporters before choosing a function.

## 3. Reference dataset: manual calculation

Suppose we have three independent series with six samples in a range:

| Timestamp | `http_requests_total` (counter) | `queue_depth` (gauge) | `up` (status) |
| --- | ---: | ---: | ---: |
| 12:00 | 95 | 5 | 1 |
| 12:01 | 100 | 5 | 1 |
| 12:02 | 105 | 7 | 0 |
| 12:03 | 4 | 7 | 0 |
| 12:04 | 12 | 7 | 1 |
| 12:05 | 15 | 8 | 1 |

**Note:** this table is an **independent reference per column**, not a single completely consistent scrape timeline. In a real system, if `up=0` due to a failed scrape, application metrics from that scrape usually have no new sample. We separate the columns intentionally to study counting logic; operational handling of failed scrapes is covered later.

### 3.1. Counter

```text
95  -> 100 : increase → changes +1, resets +0
100 -> 105 : increase → changes +1, resets +0
105 -> 4   : decrease → changes +1, resets +1
4   -> 12  : increase → changes +1, resets +0
12  -> 15  : increase → changes +1, resets +0

Result: resets = 1, changes = 5
```

### 3.2. Gauge and status

```text
queue_depth: 5 -> 5 -> 7 -> 7 -> 7 -> 8  : changes = 2
up:          1 -> 1 -> 0 -> 0 -> 1 -> 1  : changes = 2
```

| Function on corresponding data | Result | Why |
| --- | ---: | --- |
| `resets(http_requests_total[6m])` | **1** | Only the pair 105 → 4 decreased |
| `changes(http_requests_total[6m])` | **5** | All five consecutive pairs changed value |
| `changes(queue_depth[6m])` | **2** | Only 5 → 7 and 7 → 8 changed |
| `changes(up[6m])` | **2** | One transition to DOWN and one to UP |

These results hold only when the window contains all six samples. If queried at another timestamp, the set of samples in the window differs. For both functions, a large jump is **not** counted more than once merely because the delta is big: `5 → 6` and `5 → 600` are both **one change**.

## 4. How `resets()` works

```promql
resets(http_requests_total{job="checkout"}[15m])
```

`resets()` takes a **range vector** and returns an **instant vector** per series. For a float counter, whenever a new sample is **smaller than** the sample immediately preceding it in the range, Prometheus counts one reset:

```mermaid
flowchart TD
    A["Counter samples in range"] --> B["Compare two consecutive samples"]
    B --> C{"New sample smaller than previous?"}
    C -->|Yes| D["Add 1 reset"]
    C -->|No| E["Do not add"]
    D --> F{"More sample pairs?"}
    E --> F
    F -->|Yes| B
    F -->|No| G["Return reset count per series"]
```

**Exact meaning:** a value `resets=1` shows one decrease was **interpreted as a counter reset**. It does not prove a JVM restarted exactly once. A Counter may have been recreated within the same process, switched measurement sources, or inadvertently merged across replicas.

### 4.1. Comparing with `rate()` and `increase()`

```promql
rate(http_requests_total{job="checkout"}[5m])
```

```promql
increase(http_requests_total{job="checkout"}[5m])
```

`rate()` estimates the **per-second** speed, whereas `increase()` estimates the growth within the window. Both handle observed counter resets and may extrapolate to window edges. `resets()` only counts **reset occurrences**; it is not request count, increase amount, or downtime.

A `resets()` query suits investigating resets; to build throughput dashboards or SLIs, use `rate()`/`increase()`.

## 5. How `changes()` works

```promql
changes(queue_depth{job="worker"}[30m])
```

`changes()` also takes a range vector and returns an instant vector, but for float data it counts **every consecutive pair of unequal values**, regardless of increase or decrease.

```text
10 -> 10 -> 12 -> 12 -> 11 -> 11 -> 14
       0      +1     0      +1     0      +1

changes = 3
```

Common uses:

- `changes(up{job="api"}[30m])`: number of observed scrape UP/DOWN status transitions for targets.
- `changes(process_start_time_seconds{job="api"}[1h])`: number of times the **process start timestamp** exposed by the exporter changed.
- `changes(leader_state[15m])`: number of transitions in a leader-state metric, **if** the application actually exposes one.
- `changes(circuit_breaker_state[30m])`: observing state transitions of a circuit breaker with finite states.

**When not to use:** a gauge like `memory_usage_bytes` can change on almost every scrape, so a large `changes(memory_usage_bytes[30m])` does not prove a memory leak. Similarly, a counter with steady traffic increments on every scrape; `changes(http_requests_total[30m])` is not a requests/second metric.

### 5.1. Comparison table

| Float sample pair | `resets()` if treated as counter | `changes()` |
| --- | ---: | ---: |
| 100 → 100 | 0 | 0 |
| 100 → 110 | 0 | 1 |
| 110 → 3 | 1 | 1 |
| 3 → 4 | 0 | 1 |
| 4 → 0 | 1 | 1 |

Remember: **`resets` detects counter reset signals; `changes` counts value transitions**. If `resets` is called on a gauge, normal gauge decreases are still counted as resets.

## 6. Per-instance investigative PromQL queries

Suppose job `checkout` has multiple instances, each scraped directly with a stable `instance` label.

### 6.1. List series with counter resets

```promql
resets(http_requests_total{job="checkout"}[15m]) > 0
```

By default, the `> 0` comparison operator **filters** to series with positive reset counts and keeps the reset count value. If you want a 0/1 flag for **present series**, use:

```promql
resets(http_requests_total{job="checkout"}[15m]) > bool 0
```

Note that `bool` does not synthesize series that do not exist. A series dropped from service discovery may still be completely absent rather than appearing as 0.

### 6.2. Use `max` when identifying instances showing reset signs

```promql
max by (job, instance) (
  resets(http_requests_total{job="checkout"}[15m])
)
```

One restart can cause many counter series split by `route`, `method`, and `code` to drop simultaneously. `max by (job,instance)` takes the **largest** reset count across an instance's series, avoiding summing signals of the same reset into an inflated restart count.

To show only instances with signs of resets:

```promql
max by (job, instance) (
  resets(http_requests_total{job="checkout"}[15m])
) > 0
```

**Limitation:** `max` is not an exact counter of process restarts. Series can appear at different times or reset independently; some restarts lack enough samples to be detected.

### 6.3. When to use `count` or `sum`?

```promql
count by (job, instance) (
  resets(http_requests_total{job="checkout"}[15m]) > 0
)
```

The result is the **number of counter series** that experienced at least one drop on an instance, **not the number of restarts**. If one restart resets 40 label combinations, the result can be 40.

```promql
sum by (job) (
  resets(http_requests_total{job="checkout"}[15m])
)
```

This is the **total resets across all series**, not total machine/Pod restarts. Use this number only when you genuinely want to know the breadth of resets at the series level.

### 6.4. Use `changes(up)` when suspecting target flapping

```promql
changes(up{job="checkout"}[30m])
```

With `up` as a 0/1 state:

```text
1 -> 1 -> 0 -> 0 -> 1 -> 1   → changes = 2
```

Two transitions correspond to going DOWN and returning UP. That **does not** prove the JVM restarted twice: the metrics endpoint may have failed while the business process kept running. To filter targets changing state frequently:

```promql
changes(up{job="checkout"}[30m]) > 2
```

The `> 2` threshold is illustrative; tune it for desired sensitivity and actual scrape interval.

### 6.5. Corroborate with process start time

```promql
changes(process_start_time_seconds{job="checkout"}[1h])
```

`process_start_time_seconds` is typically a **timestamp gauge** that remains constant over a process's lifetime. A change here is supporting evidence that the exporter is advertising a new start time; verify with rollout events, container restarts, logs, and host status.

You can find instances showing **both** signals within the same hour:

```promql
(
  max by (job, instance) (
    resets(http_requests_total{job="checkout"}[1h])
  ) > 0
)
and on(job, instance)
(
  changes(process_start_time_seconds{job="checkout"}[1h]) > 0
)
```

Both signals appearing within the **same one-hour window** does not prove they happened at the **exact same timestamp**. If the exporter does not expose the start-time metric or misses samples, the expression can return empty even when a restart occurred.

## 7. Why compute per series before aggregating?

Two replicas A and B maintain independent counters:

```text
12:00 A = 100, B = 200  → total = 300
12:01 A = 5,   B = 305  → total = 310
```

A dropped from 100 to 5; B rose from 200 to 305. If you only look at the **sum** of the two instances, you see 300 → 310, **no sign of decrease**. A's reset is masked by B's growth.

Rule: apply `resets()` to each original series, **then** aggregate if needed. Likewise, for counter throughput, apply `rate()` before `sum()` so resets are handled individually per instance.

Do not delete or overwrite the `instance` label across distinct processes just to cut cardinality. If two backends have independent metrics sharing the same labels after relabeling, Prometheus can lose series identity or cause collisions. Once sources are merged **before ingestion**, PromQL cannot recover individual backend identities.

### 7.1. Load balancer hazard

```mermaid
flowchart LR
    P[Prometheus] -->|GET /metrics| LB[Load balancer]
    LB -->|scrape 1| A[Instance A: counter 10000]
    LB -->|scrape 2| B[Instance B: counter 800]
    LB -->|scrape 3| A2[Instance A: counter 10020]
    LB -->|scrape 4| B2[Instance B: counter 840]
```

If every scrape carries `instance="checkout-lb"`, Prometheus sees a single series jumping `10000 → 800 → 10020 → 840`. `resets()` will register decreases, yet neither A nor B restarted. The right approach is to scrape each Pod/VM/exporter individually, keep stable labels, and use PromQL to aggregate service-wide metrics.

## 8. Time windows and observability limitations

### 8.1. A restart may go undetected

```text
12:00:00  Prometheus scrapes counter = 100
12:00:10  Process restarts, counter resets to 0
12:00:50  Counter quickly rises back to 125
12:01:00  Prometheus scrapes counter = 130
```

The two samples Prometheus holds are **100 and 130**; there is no decreasing pair, so `resets()` can return **0** even though a restart happened. PromQL functions cannot know every change occurring between scrapes.

Conversely, if a counter restarts **twice between the same two scrapes** while Prometheus sees only one drop, `resets()` cannot count both events either.

### 8.2. A failed scrape does not equal a counter reset

```text
12:00  http_requests_total=100, up=1
12:01  scrape fails, up=0; no new application metric recorded
12:02  scrape recovers, http_requests_total=130, up=1
```

`changes(up[5m])` can record two status transitions; `resets(http_requests_total[5m])` can be 0 because the valid observed counter samples are 100 and 130.

### 8.3. Windows that are too short lack enough sample pairs

```promql
resets(http_requests_total[1m])
```

If the scrape interval is also 1 minute, the range often holds only one sample. **A single sample cannot show whether a drop occurred between two samples**. A result of 0 (if an element is returned) is not definitive proof the process did not restart.

Check sample count:

```promql
count_over_time(http_requests_total{job="checkout"}[15m])
```

Pick a window large enough to span multiple scrape cycles; for example, with a 15-second scrape you might start with `[5m]` or `[15m]` depending on the goal. The longer the window, the longer **an old reset keeps being counted across multiple evaluation timestamps**, so never sum points on a rolling-window graph as independent events.

### 8.4. Range vectors and sliding windows

An instant selector like `http_requests_total{job="checkout"}` normally picks **the newest valid sample** at evaluation time, governed by lookback and staleness rules. Meanwhile, `http_requests_total{job="checkout"}[15m]` gathers **multiple samples across a 15-minute window** so `resets()` and `changes()` can compare pairs.

Standard range selectors use an **open left, closed right** interval. Once the sample capturing a reset slides out of the window, the result can drop back to 0 even while TSDB retains history. In a Grafana range query, a single reset can be counted across multiple evaluation steps with overlapping windows: **do not sum points on a rolling-window chart to deduce restart counts**.

## 9. Missing data, staleness, and empty results

| Scenario | Appropriate interpretation |
| --- | --- |
| Multiple counter samples with no decreasing pair | `resets=0` is the observed result in range |
| Gauge with multiple identical samples | `changes=0` is the observed result |
| Only one sample in range | Insufficient pair to detect changes |
| Target disappears from discovery | No new scrapes; series may vanish from queries |
| Scrape fails, application metric stale | Instant query may be empty; range may still hold old samples |
| Selector matches no series | Empty vector, **not a numeric 0** |

Dashboards sometimes use:

```promql
sum(resets(http_requests_total{job="checkout"}[15m])) or vector(0)
```

This can be helpful if you have **explicitly defined no series = 0 events** for that metric. Yet it can also mask an entire job disappearing from discovery. **Do not use `or vector(0)` by default to erase no-data states.**

An independent check when **no matching metrics** exist for 10 minutes:

```promql
absent_over_time(http_requests_total{job="checkout"}[10m])
```

If a job has multiple instances, this only fires when **none of the matching series exist**; one missing instance is hidden by surviving instances. Compare actual active targets against expected replica counts for proper coverage.

### 9.1. `up` is a status, not a counter

`up=1` means the latest scrape succeeded; `up=0` means it failed. Use:

```promql
changes(up{job="checkout"}[30m])
```

to count 1 ↔ 0 transitions. Conversely:

```promql
resets(up{job="checkout"}[30m])
```

is not a restart counter: a 1 → 0 transition on a gauge is interpreted by `resets` as a float counter decrease. If a target is dropped from discovery, `up` may disappear instead of recording `up=0`. Thus tracking flapping and tracking target coverage are two separate tasks.

## 10. When is `changes()` useful for business/operational state?

Suppose an application instruments:

```text
leader_active{instance="node-a"} 1
leader_active{instance="node-b"} 0
```

If node A flips 1 → 0 → 1, `changes(leader_active{instance="node-a"}[30m])` can equal 2. However, if the exporter **drops the series entirely** when a node is no longer leader instead of publishing 0, the function may fail to observe the transition. For reliable `changes()`, the source should emit a stable series across states with clearly defined numeric values.

The name `leader_active` is only an illustrative metric, not a built-in Prometheus metric.

### 10.1. Small changes and large changes both count once

```text
A: 5 → 6
B: 5 → 600
```

Both yield `changes=1` if the range holds just those two samples. To catch a queue crossing an unacceptable ceiling, use a threshold:

```promql
queue_depth > 500
```

To see the net change between start and end of a window for a gauge, consider `delta(queue_depth[5m])` with extrapolation semantics; do not use `changes()` to infer total magnitude.

## 11. Native histogram: reset rules involve more than one dropping number

When Prometheus uses **native histograms**, a single sample holds count, buckets, and schema metadata instead of one float value. For a **counter histogram**, `resets()` checks signals such as:

- Total observation **count** decreases.
- Any bucket's observation count decreases, including the zero bucket if present.
- A bucket that previously held observations disappears.
- Zero-bucket width narrows, or schema changes **incompatible** with a valid resolution downgrade.
- Switching between float samples and histogram samples within the same series counts as a reset under current Prometheus semantics.
- Switching between counter-type and gauge-type native histograms also counts as a reset; this does not make `resets()` an appropriate function for gauge histograms.

**Note:** a histogram's **sum** can decrease if negative observations exist. That is not necessarily a reset; Prometheus evaluates native histogram resets using bucket/count structure and schema rather than sum alone.

For a metric genuinely ingested as a **native histogram**:

```promql
resets(http_request_duration_seconds{job="checkout"}[30m])
```

For a **classic histogram**, `_bucket`, `_count`, and `_sum` are separate float metrics. To check resets in observation count:

```promql
resets(http_request_duration_seconds_count{job="checkout"}[30m])
```

Or inspect the total bucket:

```promql
resets(http_request_duration_seconds_bucket{
  job="checkout",le="+Inf"
}[30m])
```

Never drop the `le` label with metric relabeling: it identifies bucket boundaries and preserves classic histogram structure.

### 11.1. `changes()` on native histograms

`changes()` counts whenever **the histogram value changes** between samples. Transitions float → histogram or histogram → float count as changes. However, changing only the type **counter histogram ↔ gauge histogram** while all remaining values are identical is **not** counted as a change per current Prometheus documentation.

Traffic histograms normally update buckets/counts on almost every scrape; thus a high `changes(native_histogram[30m])` does not prove restarts.

To get the observation rate of a **native counter histogram**:

```promql
histogram_count(
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
```

This expression applies only to native histograms. For classic histograms, use `rate(http_request_duration_seconds_count[5m])`. Upgrading Micrometer/Prometheus client versions or switching float ↔ histogram types can elevate `resets`/`changes` due to **representation changes**, not necessarily JVM restarts.

## 12. Runbook for investigating unexpected `resets()` spikes

```mermaid
flowchart TD
    A["resets(metric[15m]) > 0"] --> B{"Is metric truly a counter?"}
    B -->|No| C["If gauge: check changes, delta, and thresholds"]
    B -->|Yes| D{"Does target have stable instance identity?"}
    D -->|No| E["Inspect load balancer, discovery, relabeling"]
    D -->|Yes| F{"Evidence of process restart?"}
    F -->|Yes| G["Correlate process start time, Pod events, and logs"]
    F -->|No| H["Inspect exporter, meter recreation, client change"]
    G --> I["Check window and impact on rate/increase"]
    H --> I
```

Practical steps:

1. **Open raw series:** identify metric name, float/native histogram type, and `job/instance/route` labels. Pinpoint the exact dropping sample pair.
2. **Measure sample count:** check `count_over_time(...[15m])`, `scrape_interval`, and scrape failures.
3. **Correlate scrape status:** inspect `up`, `scrape_duration_seconds`, Status → Targets, and `lastError`.
4. **Verify discovery/relabeling:** does the scraper target individual Pods/VMs/exporters? Is it scraping via a load balancer or colliding `instance` labels?
5. **Confirm lifecycle:** compare `process_start_time_seconds`, Pod restarts, deployment rollouts, process logs, and host events.
6. **Check instrumentation:** does a library recreate counters within the same process? Did a metric type change during an upgrade?
7. **Assess impact and rollback:** inspect `rate/increase`, Grafana panels, recording/alerting rules; compare before and after config changes.

### 12.1. Runbook query kit

```promql
# Find resets per series
resets(http_requests_total{job="checkout"}[30m])
```

```promql
# Highest reset count observed per instance
max by (job, instance) (
  resets(http_requests_total{job="checkout"}[30m])
)
```

```promql
# Did process start time change?
changes(process_start_time_seconds{job="checkout"}[30m])
```

```promql
# How many times did scrape status flip?
changes(up{job="checkout"}[30m])
```

```promql
# Sample count present in range
count_over_time(http_requests_total{job="checkout"}[30m])
```

```promql
# Request rate per instance
sum by (instance) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

Lines starting with `#` are illustrative comments in documentation; if your PromQL environment rejects comments, run only the expression. Also verify metric names against your actual exporter.

## 13. Designing recording and alerting rules

### 13.1. Alerting on signs of counter resets

Illustrative Prometheus rules file:

```yaml
groups:
  - name: checkout-observability
    interval: 30s
    rules:
      - record: checkout:http_counter_resets:max15m
        expr: |
          max by (job, instance) (
            resets(http_requests_total{job="checkout"}[15m])
          )

      - alert: CheckoutUnexpectedCounterReset
        expr: checkout:http_counter_resets:max15m > 0
        for: 0m
        labels:
          severity: warning
        annotations:
          summary: "Counter decreased on instance {{ $labels.instance }}"
          description: "Inspect process start time, rollouts, scrape URL, and instance labels."
```

This alert is an **investigative signal**, not proof of a severe application fault. A single reset remaining inside the 15-minute window keeps the expression positive across **multiple evaluation cycles**. Never treat every rule evaluation while firing as a new restart event.

### 13.2. Alerting on target flapping

```yaml
groups:
  - name: scrape-stability
    rules:
      - alert: ScrapeTargetFlapping
        expr: changes(up{job="checkout"}[30m]) >= 4
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Target {{ $labels.instance }} changed scrape state repeatedly"
```

The condition requires at least four UP/DOWN transitions within a **30-minute window**. `for: 5m` is how long the condition must persist before firing, **distinct from** the `[30m]` range in PromQL. If a target is dropped from service discovery, this alert has no series to evaluate, so verify expected target/replica counts separately.

### 13.3. Choosing the right query for throughput

**Requests per second:**

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

**Estimated total request increase over 5 minutes:**

```promql
sum by (service) (
  increase(http_requests_total{service="checkout"}[5m])
)
```

**Counter reset count:**

```promql
resets(http_requests_total{service="checkout"}[5m])
```

The three queries answer **three different questions**. Never use `changes(http_requests_total[5m])` as a throughput indicator; a counter can increment by thousands of requests between two scrapes while `changes` only increases by one for that sample pair.

## 14. Common mistakes

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| High `resets(queue_depth[15m])` | Using counter function on a gauge | Use `changes` or gauge comparisons/thresholds |
| High `changes(http_requests_total[30m])` | Counter increments on nearly every scrape | Use `rate`/`increase` for throughput |
| Logs show restart but `resets=0` | Reset happened between scrapes without an observed drop | Check raw samples, scrape cadence, and process start time |
| Many counters reset together, looking like multiple restarts | Multiple method/route/code series belong to one process | Use `max by(instance)` and correlate real events |
| Resets jump after putting an LB in front of scrapes | Multiple backends return independent counters under one label | Scrape individual instances with stable labels |
| `up` flips while counter keeps rising | Metrics endpoint failed and recovered; process didn't necessarily restart | Track `changes(up)` separately |
| Empty `resets` result | Wrong selector or no samples left in range | Inspect `up`, Targets, discovery, lookback |
| Native histogram reports reset after upgrade | Schema/bucket/type changed | Check Prometheus version, client, sample types |
| Recording rule reports 1 across multiple runs | One reset remains in rolling window | Do not sum evaluations as new events |
| Alert never fires when metric is missing | Reset expression returns empty instead of 0/1 | Add separate no-data and discovery coverage alerts |

## 15. Practice exercises and answers

### Exercise A — Counting on a float counter

Suppose six consecutive samples exist:

```text
http_requests_total: 10, 18, 18, 3, 8, 8
```

**Question:** if the window covers all six samples, what are `resets` and `changes`?

**Answer:** `resets=1` at pair 18 → 3; `changes=3` at 10 → 18, 18 → 3, and 3 → 8. The two unchanged pairs are not counted.

### Exercise B — Is a dropping gauge a restart?

```text
active_connections: 12, 9, 9, 15, 8
```

**Answer:** `changes=3` (12 → 9, 9 → 15, 15 → 8). Calling `resets` on a gauge would count two decreases as "resets", which is not evidence of restarts: active connections rise and fall normally.

### Exercise C — Scrape UP/DOWN

```text
up: 1, 1, 0, 0, 1, 0, 1
```

**Answer:** `changes(up[...])=4` from four state transitions 1 → 0, 0 → 1, 1 → 0, 0 → 1. There is no basis to claim the application restarted four times.

### Exercise D — One restart, multiple counter series

Instance A has two `http_requests_total` series distinguished by `method`. Both reset once when process A restarts. Instance B has two series with no resets.

**Question:** Can `sum(resets(http_requests_total[30m]))` equal 2? Does that mean two restarts?

**Answer:** It can equal 2 because **two series** dropped. That is not two restarts. To inspect per instance:

```promql
max by (instance) (
  resets(http_requests_total[30m])
)
```

The result can be A = 1, B = 0. To confirm a single restart, correlate with `process_start_time_seconds`, container events, or logs.

### Exercise E — Missed restart between two scrapes

Prometheus only records:

```text
12:00:00  counter = 120
12:01:00  counter = 125
```

Yet the exporter actually restarted at 12:00:20 and the counter already grew from 0 to 125 before the next scrape.

**Answer:** `resets` may return **0** because the two observed samples show no decrease. This is a sampling limitation, not proof of no restart. Cross-check with process start-time metrics or logs.

### Exercise F — Classic or native histogram?

You observe an exporter returning:

```text
http_request_duration_seconds_bucket{le="0.1"} 100
http_request_duration_seconds_bucket{le="0.5"} 180
http_request_duration_seconds_bucket{le="+Inf"} 200
http_request_duration_seconds_count 200
```

**Question:** which function observes resets in the measurement count?

**Answer:** this is a **classic histogram**, so use:

```promql
resets(http_request_duration_seconds_count[30m])
```

If Prometheus genuinely ingests a **native histogram** named `http_request_duration_seconds`, you can use `resets(http_request_duration_seconds[30m])` with full histogram reset rules. Never copy native expressions onto systems exposing only classic `_bucket/_count/_sum` series.

### Exercise G — Choosing queries by goal

| Goal | Expression |
| --- | --- |
| Requests/second | `rate(http_requests_total[5m])` |
| Request increase in 5 minutes | `increase(http_requests_total[5m])` |
| Did Counter drop in 15 minutes? | `resets(http_requests_total[15m]) > 0` |
| How many UP/DOWN flips? | `changes(up[30m])` |
| Did process start time change? | `changes(process_start_time_seconds[1h]) > 0` |
| How many tasks currently in queue gauge? | `queue_depth` |
| Metric had zero samples in 10 minutes? | `absent_over_time(metric[10m])` |

## 16. Pre-production checklist

| Question | Verification condition |
| --- | --- |
| Is the metric type right? | Confirm counter/gauge/native histogram from instrumentation |
| Is the function right? | Counter resets → `resets`, value changes → `changes` |
| Does the window hold enough samples? | Multiple valid sample pairs given the scrape interval |
| Is the instance label preserved? | No mixing sources via LB or relabeling |
| Are resets confused with restarts? | Correlated with start time, logs, and infra events |
| Is missing data handled? | Checked `up`, discovery, and separate no-data alerts |
| Are sliding windows understood? | One reset gets counted across multiple query steps |
| Are native histograms present? | Verified sample type and version-specific function behavior |
| Is the alert safe during normal rollouts? | Tested in staging with sensible thresholds and suppression |

## 17. Conclusion

**`resets()` counts times a counter shows reset signs; `changes()` counts every time a series' value changes.** Both consume a range vector and rely strictly on **the actual samples Prometheus collected**. For float counters, a drop between consecutive samples counts as a reset; for gauges, drops are normal; for native histograms, reset detection inspects buckets, count, and schema.

To use both functions reliably, scrape each instance individually, preserve identifying labels, choose windows with enough samples, avoid equating every reset with a restart, and never sum resets across multiple series as a process event count. Combine results with `up`, service discovery, `process_start_time_seconds`, logs, and reference data before building recording/alerting rules and Grafana dashboards.

### Official references

- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): definitions of `resets()`, `changes()`, `rate()`, `increase()`, and native histograms.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range vectors, series labels, evaluation timestamps, and staleness.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic histogram series and limits of sum with negative values.
- [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): details of reset detection on count/bucket/schema.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert expressions and `for` semantics.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `job`, `instance`, and the `up` metric.
