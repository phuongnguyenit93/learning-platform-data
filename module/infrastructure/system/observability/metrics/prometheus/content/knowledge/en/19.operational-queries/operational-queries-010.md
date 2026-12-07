# Verifying Units, Labels, Windows, and Reference Data for Every Query

## Lesson Objectives

In the **Operational Queries** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, a PromQL expression that executes cleanly is not guaranteed to provide accurate operational numbers. Prometheus can return a perfectly valid numeric value while the on-call team draws the wrong conclusion because they skipped verifying **units**, **labels**, **windows**, and **reference data**.

For example: a chart says "95% CPU" while the query returns 0.95 cores; a dashboard says "5xx 3%" while the denominator comes from a different service; a "target lost" alert fails to fire because source series vanished; or p99 climbs because buckets were aggregated without `le`. None of these bugs trigger a **syntax error**.

After this lesson, you will be able to:

1. Write a **query contract** covering business goal, metric type, input/output units, label sets, target scope, windows, evaluation step, and reference checks.
2. Verify conversions for bytes/MB/MiB/GiB, seconds/milliseconds, request Counters to requests/s, 0–1 ratios to percentages, and CPU cores to % with matching denominators.
3. Use `by`, `without`, `on`, and `ignoring` to control dimensions and prevent wrong vector matching, double-counting, or cross-scope aggregation.
4. Distinguish `scrape_interval`, `evaluation_interval`, `[5m]`, query step, dashboard range, `offset`, `@`, lookback, and staleness.
5. Cross-check queries against **independent reference sources**: raw metrics, `up`, sample counts, exporter HELP/TYPE, access logs, inventory, deployments, and related system reports.
6. Run a structured verification flow **from raw selector → units → labels → windows → cross-check → Grafana/alerting**.
7. Write and validate queries for throughput, HTTP error ratios, latency histograms, CPU, memory, disk, target health, and recording rules.
8. Handle **zero, No data, NaN, Inf, stale series**, and queries returning fewer series than expected.
9. Practice on a live Prometheus or synthetic `vector()` expressions, then apply a PASS/FAIL review matrix before production.

**Core principle:** Every numerical result from PromQL must answer four questions—*what is being measured, in what unit, across which entities, and over what time range?* Only then ask *does an independent source corroborate it?*

## 1. Why Syntactically Valid Queries Still Fail in Operations

Consider four expressions Prometheus happily accepts:

```promql
http_requests_total

sum(http_requests_total)

rate(http_requests_total[5m])

sum(rate(http_requests_total[5m]))
```

All four start from one Counter, yet mean completely different things:

| Expression | Unit | Scope | Meaning |
| --- | --- | --- | --- |
| `http_requests_total` | cumulative requests | Per series by labels | Event count since Counter started/reset |
| `sum(http_requests_total)` | cumulative requests | All selected series | Sum of current Counters; misleading on process restarts |
| `rate(http_requests_total[5m])` | requests/second | Per series | Average per-second rate over a 5-minute window |
| `sum(rate(http_requests_total[5m]))` | requests/second | Selected series | Total rate after handling resets per Counter |

If a dashboard labels the fourth query "Requests per minute" without multiplying by 60, the chart has **wrong units**. If the selector omits job/service filters, the sum spans multiple apps—**wrong label scope**. If the SLO calls for a 30-minute error rate while the query uses `[1m]`, it has the **wrong window**. If logs show 50 requests in 1 minute while the dashboard reads 1,000/s, **cross-check** before assuming real load surged.

### 1.1. Four-layer verification model

```mermaid
flowchart TD
    A["Operational question<br/>SLI, capacity, health"] --> B["Layer 1: Units<br/>type + conversions"]
    B --> C["Layer 2: Labels<br/>identity + aggregation"]
    C --> D["Layer 3: Windows<br/>scrape + query + step"]
    D --> E["Layer 4: Cross-check<br/>raw metrics + independent source"]
    E --> F{"Data valid?"}
    F -->|Yes| G["Grafana / recording rule / alert"]
    F -->|No| H["Investigate source, logic, or scope"]
    H --> B
```

Never jump straight from "the query returned a number" to "ship to production." A small change in instrumentation, label names, service discovery, or scrape interval can keep a query **running cleanly** while silently shifting what dataset it returns.

### 1.2. Concise query contract

Document every important query in tickets, dashboard READMEs, or recording rule comments using fields like:

| Field | Example |
| --- | --- |
| Question | What is checkout's HTTP 5xx ratio? |
| Numerator | Rate of HTTP requests with 5xx status |
| Denominator | Rate of **all** HTTP requests in the same scope |
| Metric/type | `http_requests_total` / Counter |
| Source unit | Cumulative requests |
| Output unit | Ratio 0–1 or percentage 0–100 |
| Retained labels | `cluster`, `service` |
| Filter labels | `service="checkout"`, `status=~"5.."` |
| Window | 5 minutes for `rate` |
| Scrape cadence | 15 seconds, if matching current environment |
| Query step | 30 seconds for dashboard; separate rule interval |
| Reference data | Access logs, per-instance traffic Counters, `up`, inventory |
| Missing-data policy | Never report 0% when metrics are missing or traffic is absent |
| Owner | Team responsible for instrumentation and alerts |

Metric and label names here are **examples**; adapt them to your real system. Never adopt a sample PromQL query as a contracted SLI before inspecting actual HELP/TYPE metadata and labels.

## 2. Step 0: Verify Metric and Sample Type Before Computing

Before checking the four layers, confirm **inputs exist and carry expected semantics**.

### 2.1. Run raw selectors

```promql
http_requests_total{service="checkout"}

up{job="checkout"}

process_resident_memory_bytes

node_memory_MemAvailable_bytes
```

Open the **Table** tab or API output to inspect **each series' labels**. Note:

- Metric name and labels: `job`, `instance`, `cluster`, `service`, `route`, `status`, `pod`, etc.
- Actual sample type: float sample vs. native histogram.
- Metadata/exposition type: Counter, Gauge, Histogram, Summary.
- Spacing between samples and number of instances known to Prometheus.
- Target status under **Targets / Service Discovery**.

If the input selector is empty, do not wrap it in `sum(...)` and guess. Investigate metric names, labels, relabeling, targets, and scrape health.

### 2.2. Check HELP/TYPE at the exporter source

Exposition looks like:

```text
# HELP http_requests_total Total HTTP requests.
# TYPE http_requests_total counter
http_requests_total{service="checkout",route="/pay",status="200"} 1028

# HELP checkout_queue_depth Current jobs waiting in queue.
# TYPE checkout_queue_depth gauge
checkout_queue_depth{service="checkout"} 11
```

A **Counter** accumulates and resets on restarts. A **Gauge** moves up and down. Never run `rate` on a Gauge just because it holds numbers, and never use `count(metric)` to count requests. For Histograms, distinguish classic `_bucket`/`_sum`/`_count` from native histogram samples.

If an exporter renamed metrics during a rollout, queries may still return numbers from **old series or recording rules**. Always compare against the live scraped endpoint at inspection time.

### 2.3. Instant vector, range vector, and scalar

```promql
up                                 # instant vector
up[5m]                             # range vector
count_over_time(up[5m])            # instant vector: sample count in window
vector(1)                          # instant vector, single element
1                                  # scalar
rate(http_requests_total[5m])      # instant vector: requests/second
```

Functions and aggregations require specific input types. `sum(up[5m])` is invalid because `sum` expects an instant vector, while `sum(rate(counter[5m]))` has valid types. `count_over_time(up[5m])` counts **scrape samples**, not targets. Asking the right question requires picking the right operation.

### 2.4. Check multi-Prometheus / multi-tenant setups

Two Prometheus servers might scrape one exporter, or metrics flow through federation/remote-write into Mimir/Thanos. Clarify:

- Is the queried datasource raw Prometheus, federation, or a unified backend?
- Do `cluster`/`replica`/`prometheus` labels keep sources separated?
- Is one target scraped twice under two label sets?
- Does remote-read/deduplication alter sample counts, series counts, or timestamps?

Do not mistake two replicas of `http_requests_total` for twice the user traffic. Backend query scope and deduplication are part of the label contract.

## 3. Layer 1 — Verify Units and Conversions

Wrong units are a common bug because PromQL does not stop you from adding bytes to seconds or plotting ratios on a percent axis.

### 3.1. Common unit conversion table

| Metric or expression | Base unit | Required conversion |
| --- | --- | --- |
| `process_resident_memory_bytes` | bytes | `/ (1024 * 1024)` → MiB |
| `node_filesystem_size_bytes` | bytes | `/ (1024 ^ 3)` → GiB |
| `http_request_duration_seconds` | seconds / histogram samples | Float seconds `* 1000` → milliseconds |
| `rate(http_requests_total[5m])` | requests/second | `* 60` → requests/minute |
| `increase(http_requests_total[5m])` | estimated request increase in 5m | Not requests/second |
| `rate(process_cpu_seconds_total[5m])` | CPU-seconds/sec (~CPU cores used) | `* 100` → % of **one core**, not host % by default |
| `up` | 0 or 1 per target | Not time-based uptime percentage |
| `errors / requests` | 0–1 ratio | `* 100` → 0–100 percentage |
| `node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes` | 0–1 ratio | `* 100` if 0–100 percentage needed |

**MB differs from MiB:** 1 MB = 1,000,000 bytes, whereas 1 MiB = 1,048,576 bytes. GiB uses powers of 1024; GB uses powers of 1000. Pick the matching unit on Grafana axes.

### 3.2. Checking bytes → MiB, GiB formulas

```promql
process_resident_memory_bytes / (1024 * 1024)

node_filesystem_avail_bytes{mountpoint="/"} / (1024 ^ 3)
```

If the raw value is `2,147,483,648` bytes:

\[
\frac{2\,147\,483\,648}{1024^3} = 2\ \mathrm{GiB}
\]

So `2` means **2 GiB**, not 2 bytes and not 2 decimal GB.

**Operator precedence trap:**

```promql
process_resident_memory_bytes / 1024 * 1024
```

`/` and `*` share precedence and associate left-to-right. This returns near raw bytes, **not** MiB. Always use parentheses and verify with a hand-calculated sample.

### 3.3. Requests/second vs. requests in a window

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

yields **requests/second**. For requests/minute:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
) * 60
```

For Counter growth over the window:

```promql
sum by (service) (
  increase(http_requests_total{service="checkout"}[5m])
)
```

`increase` extrapolates just like `rate`, so it can return **non-integers** even though source counts are integers. Do not expect `increase(...[5m])` to equal exact log counts sliced on slightly different boundaries.

### 3.4. Ratio, percentage, and "percentage points"

For HTTP 5xx:

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

This is a **ratio**—e.g., 0.025 means 2.5%.

```promql
100 * (
  sum(rate(http_requests_total{status=~"5.."}[5m]))
  /
  sum(rate(http_requests_total[5m]))
)
```

gives **2.5** on a percent scale. In Grafana, if you select **Percent (0.0–1.0)**, pass the 0.025 ratio; if you select **Percent (0–100)**, pass 2.5. Multiplying by 100 in PromQL while choosing a unit that also multiplies by 100 renders 250%.

A **percentage point** is the arithmetic difference between two percentages (e.g., 2% to 4% is +2 percentage points), not a 100% relative increase. State units explicitly in SLO reports.

### 3.5. CPU: verify denominator and core count

```promql
rate(process_cpu_seconds_total{job="checkout"}[5m])
```

gives **average CPU cores used by the process**, estimated from CPU-seconds/second. Multi-threaded apps can exceed 1 core, returning values > 1.

```promql
rate(process_cpu_seconds_total{job="checkout"}[5m]) * 100
```

yields **% of a single CPU core**, so 250 means 2.5 cores. Never call 250% "250% host CPU" or turn 2.5/0.01 into an invalid state.

For **% of total host logical cores**, divide by the relevant core count matching host/container scope. For % of container CPU quota, divide by that exact container's quota/limit rather than mixing process CPU with another pod's quota.

### 3.6. Histograms: avoid wrong conversions on native samples

For a **classic histogram**, `le` boundaries and `_sum` use seconds when so instrumented; to show p95 in ms:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
) * 1000
```

`histogram_quantile` returns float seconds, so `*1000` cleanly converts to milliseconds.

For a **native histogram**, `native_histogram * 1000` does not convert the duration axis: it scales **bucket populations, count, and sum** per histogram operator semantics. Extract a float metric first (e.g., `histogram_avg(rate(...))` or `histogram_quantile(...)`), then convert units.

### 3.7. Unit verification with reference arithmetic

Pick one raw value at an exact timestamp:

- Raw memory `2,147,483,648` bytes → GiB query should return ~2.
- Raw Counter grew steadily by ~300 over 5 minutes → ~1 request/s (`rate` varies slightly with scrape timing/resets/extrapolation).
- Raw process CPU grew 75 CPU-seconds over 30 seconds → average ~2.5 cores.
- Raw error ratio 5/200 → 0.025 or 2.5%; never read as 2.5 requests/s.

Record **timestamp, labels, and window** on hand calculations so both sides compare apples to apples; never check a multi-instance aggregate using one sample from instance A alone.

## 4. Layer 2 — Verify Labels and Entity Scope

Labels define a time series' identity. A query can compute cleanly yet be wrong if it silently mixes `cluster`, `tenant`, `namespace`, `service`, `route`, or `status`.

### 4.1. Start with a table of live labels

Suppose an input Counter holds:

```text
http_requests_total{cluster="prod-a",service="checkout",instance="a",route="/pay",status="200"} 1200
http_requests_total{cluster="prod-a",service="checkout",instance="a",route="/pay",status="500"} 20
http_requests_total{cluster="prod-a",service="checkout",instance="b",route="/pay",status="200"} 800
http_requests_total{cluster="prod-a",service="checkout",instance="b",route="/pay",status="500"} 10
http_requests_total{cluster="prod-b",service="checkout",instance="a",route="/pay",status="200"} 350
```

Run read-only checks:

```promql
count(http_requests_total{service="checkout"})

count by (cluster,service) (http_requests_total{service="checkout"})

count by (cluster,service,instance,status) (
  http_requests_total{service="checkout"}
)
```

The sample data has **5 series**—not 5 requests, 5 targets, or 5 services. Because `instance="a"` repeats across both clusters, matching solely on `instance` mixes two distinct sources.

### 4.2. `sum by(...)` retains only listed labels

```promql
sum by (cluster, service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Each `(cluster,service)` pair emits one summed series, **collapsing** `instance`, `route`, and `status`. When debugging per-route errors, dropping `route` makes it impossible to see which route spiked.

To keep `route`:

```promql
sum by (cluster,service,route) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

For per-route error ratios, both numerator and denominator must keep `cluster,service,route` before dividing.

### 4.3. `without(...)` can preserve unwanted labels

```promql
sum without (instance) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

This drops `instance` while **keeping all other labels**, including `cluster`, `service`, `route`, `status`, and any newly introduced `pod_uid` or `team` label. It **is not equivalent** to `sum by(cluster,service)(...)`.

For long-lived dashboards and recording rules, explicit `by(...)` lists prevent surprise breakages whenever instrumentation or discovery adds new labels.

### 4.4. Vector–vector operations need exact matching

```promql
node_filesystem_avail_bytes{mountpoint="/"}
/
node_filesystem_size_bytes{mountpoint="/"}
```

When both metrics share **identical identity labels**, division pairs per filesystem and instance. If the numerator carries `fstype` while the denominator lacks it, default matching finds no pairs and returns an **empty vector**—not 0% space.

You can specify explicit match keys:

```promql
node_filesystem_avail_bytes{mountpoint="/"}
/
on(job,instance,device,mountpoint)
node_filesystem_size_bytes{mountpoint="/"}
```

**Use this only after verifying** each side has at most one series per key. A device/mountpoint can repeat across namespaces, containers, or clusters; add identity labels to avoid wrong matches or duplicate-series errors.

Never carelessly use `on(instance)` in multi-cluster setups or across metrics with multiple filesystems per instance. If the RHS has multiple series for one key, arithmetic throws many-to-many / duplicate-match errors.

### 4.5. `group_left` does not fix bad data

When an info metric supplies `team` absent from traffic rates, enrichment looks like:

```promql
sum by (job,instance) (rate(http_requests_total[5m]))
*
on(job,instance) group_left(team)
target_info
```

This requires `target_info` to have **exactly one series per `(job,instance)`** with value 1. If two info series appear for one key due to metadata churn or duplicate scraping, the join errors or multiplies wrongly; fix source metric identity first. Never use `group_left` to cover up an unreliable inventory metric.

### 4.6. Check for double-counting from HA, federation, and relabeling

With two HA Prometheus replicas scraping one target, a unified query backend sees two copies differing only by `replica`.

Running:

```promql
sum by (service) (rate(http_requests_total[5m]))
```

can **double traffic** if the backend does not deduplicate on `replica`. Before dropping `replica` in aggregation, verify Thanos/Mimir/Grafana Cloud deduplication behavior and source boundaries. "Dropping a label" does not deduplicate identical data; `sum` adds both copies.

Your reference here is the **scrape target list**, HA config, and backend query semantics, not just the query output table.

### 4.7. Label names are never normalized automatically

Instrumentation may use `status`, `code`, or `http_response_status_code` for the same concept. `{status=~"5.."}` will not match metrics labeled `code`. PromQL does not alias label names.

Check:

```promql
count by (status) (http_requests_total{service="checkout"})
count by (code)   (http_requests_total{service="checkout"})
```

Use selectors matching actual raw labels. A query returning empty because of a wrong label name easily turns into a false "0 errors" if wrapped in careless fallbacks.

## 5. Layer 3 — Verify Windows, Scrape Cadence, and Evaluation Steps

"5 minutes" on a dashboard could mean **5 minutes of history for `rate`**, "show only the last 5 minutes," or "plot one point every 5 minutes." Those are distinct concepts.

### 5.1. Five time concepts to keep separate

| Concept | Example | Controlled by | Proper meaning |
| --- | --- | --- | --- |
| `scrape_interval` | 15s | Prometheus job/global config | Expected interval between collected samples |
| Range selector | `[5m]` | PromQL expression | Samples in the 5-minute window ending at each evaluation time |
| `evaluation_interval` | 30s | Prometheus rule group/global | Evaluation cadence of recording/alerting rules |
| Query range step | 30s | Grafana / HTTP API caller | Spacing between evaluation timestamps on a range graph |
| Dashboard time range | Last 6h | Grafana user | Overall start/end span displayed |
| Dashboard refresh | 10s | Grafana | How often panels re-run queries; **does not trigger extra scrapes** |
| `lookback_delta` | Typically 5m by Prometheus default | Server/instant query override where supported | How far back an instant selector looks for the latest sample, respecting staleness |
| Exemplar/trace retention | Backend-dependent | Storage config | Not a PromQL range selector |

Example: `rate(http_requests_total[5m])` on a "Last 6h" dashboard with 30s step. Prometheus evaluates roughly **720 times** across 6 hours at 30-second steps, each reading a 5-minute window backward from its timestamp. Those windows **overlap**; it is not six hours split into non-overlapping 5-minute buckets.

### 5.2. Range selector boundaries and hand-calculation discrepancies

In current Prometheus 3.x, range selectors use **half-open intervals: open on the left, closed on the right**. At timestamp `t`, `metric[5m]` selects samples in `(t−300s, t]`.

Suppose scrapes land cleanly:

| Point | Relative timestamp | Counter value |
| --- | ---: | ---: |
| A | 0s | 100 |
| B | 15s | 115 |
| C | 30s | 130 |
| D | 45s | 145 |
| E | 60s | 160 |

Evaluating `metric[1m]` at 60s excludes sample A sitting **exactly on the left boundary** under current rules, selecting samples B–E. Older Prometheus releases differed in boundary behavior; the Prometheus 3.0 migration guide documents this change. Never validate queries on a modern server using assumptions from an older version.

**Important:** `rate` also extrapolates to window edges and handles resets, so it need not equal `(last−first)/60` from simple hand math. Exact validation requires inspecting actual samples, timestamps, Prometheus version, and algorithm rules.

### 5.3. Overly short windows: fewer than two samples

With `scrape_interval=15s`:

```promql
rate(http_requests_total[15s])
irate(http_requests_total[15s])
```

frequently fail to capture two samples due to boundary alignment and scrape jitter. Without enough samples, series are **dropped from output** rather than returning 0.

Check:

```promql
count_over_time(http_requests_total{job="checkout"}[1m])
```

This counts samples per series over 1 minute, **not requests**. Any series with `count=1` cannot produce a `rate(...[1m])` value.

**Choosing a range:** include multiple samples—typically several multiples of `scrape_interval` to survive jitter and missed scrapes. With 15s scrapes, try `[1m]`/`[5m]` depending on the question; with 60s scrapes, `[1m]` is unreliable.

### 5.4. Long windows smooth noise yet add detection lag

```promql
rate(http_requests_total[1m])
rate(http_requests_total[5m])
rate(http_requests_total[30m])
```

- `[1m]`: reacts quickly to short shifts, noisy at low traffic.
- `[5m]`: generally balanced for operations and alerts.
- `[30m]`: heavy smoothing; can hide spikes and post-rollout regressions.

No single "standard window" fits every SLI. Match the window to the question: **traffic trends, incident detection, error-budget burn, or capacity**.

### 5.5. `rate` and `irate` do not swap behavior just by changing range

```promql
rate(http_requests_total[5m])
irate(http_requests_total[5m])
```

`rate` uses all samples in the window to estimate average per-second growth, with reset handling and extrapolation. `irate` uses only the **last two samples** in the window. Changing `irate(...[5m])` to `irate(...[30m])` does not smooth the line if the last two samples remain identical.

`irate` helps inspect sharp bursts in Grafana. Per Prometheus docs, `rate` is preferred for **alerts** because `irate` jitter resets `for` timers and causes false positives/negatives. Always document window semantics in query reviews rather than relying solely on a `rate5m` suffix.

### 5.6. Query step can skip over spikes

Suppose `irate` spikes for 15 seconds around 12:00:45, while Grafana queries with `step=2m` and evaluation timestamps miss that 15-second peak. The chart **misses the spike completely** even though scraped samples exist in TSDB.

This is sampling aliasing in PromQL range queries. Decreasing `step` helps catch brief bursts, yet **never creates extra data between scrapes**. Balance resolution against query cost and point counts.

### 5.7. `offset`: comparing with the past requires identical windows

Comparing current rate against the **same time last week**:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)

sum by (service) (
  rate(http_requests_total{service="checkout"}[5m] offset 1w)
)
```

`offset 1w` must attach directly to the **vector/range selector** (`metric[5m] offset 1w`), not arbitrarily after `sum(...)`. All inner calculations then read the matching window one week earlier.

**Cross-check notes:**
- Account for timezones and business calendars when matching "Monday at the same hour" across daylight saving time transitions.
- Deployments a week ago may have had different labels or service topologies.
- If a series existed at only one of the two timestamps, dividing the two vectors drops unmatched series.

### 5.8. `@` pins timestamps for reproducible investigations

When debugging historical incidents, avoid queries whose answers shift every time "now" advances:

```promql
rate(http_requests_total[5m] @ 1609746000)
```

`1609746000` is an illustrative historical timestamp; substitute your actual incident timestamp. `@` follows the vector/range selector and can combine with `offset` per Prometheus docs.

You can also use:

```promql
http_requests_total @ start()
http_requests_total @ end()
```

In range queries, `start()` and `end()` pin to the query range boundaries and **stay constant across all steps**. In instant queries, both equal the evaluation timestamp. These behave differently from normal step-evaluated selectors.

### 5.9. Staleness, lookback, and sample freshness

An instant selector `metric` returns the latest sample within lookback unless marked stale. When an exporter/target disappears, series stop being returned at evaluation time even though older data remains in TSDB.

To check the **age of the selected sample** in seconds:

```promql
time() - timestamp(up{job="checkout"})
```

Remember `up` is generated by Prometheus per scrape target: if a target remains active while scrapes fail, `up=0` still gets fresh timestamps. It **does not** prove upstream business data is fresh. To check upstream freshness, expose a dedicated timestamp Gauge like `last_success_timestamp_seconds` and query:

```promql
time() - last_success_timestamp_seconds{service="checkout"}
```

When a series disappears entirely, freshness queries on that series also go empty. Monitor **missing metrics/targets** separately.

### 5.10. Grafana `$__rate_interval` vs. native PromQL

Grafana supports `$__rate_interval` to pick a range wide enough for scrape interval and panel resolution:

```promql
rate(http_requests_total[$__rate_interval])
```

This is a **Grafana template variable**, not valid standalone PromQL in the Prometheus expression browser. When promoting a panel query to a recording rule or alert, replace it with an explicit duration (such as `[5m]`) and document why.

## 6. Layer 4 — Building Trustworthy Reference Data

Cross-checking does not mean "running another nearly identical query." You need a **relatively independent checkpoint** or raw underlying measurements to confirm conclusions.

### 6.1. Four layers of reference data

| Layer | Source | How to compare | Limitations |
| --- | --- | --- | --- |
| Raw samples | Raw exporter/TSDB metrics | Inspect Counter/Gauge/histogram buckets and timestamps | Same pipeline shares any instrumentation bug |
| Health / completeness | `up`, `count_over_time`, targets API | Verify sufficient samples and right targets | `up=1` does not prove metrics are right or complete |
| Business systems | Access logs, queue brokers, databases, order ledgers | Compare request/order/job totals for same scope and period | Logging/sampling/filters may differ in definitions |
| Inventory / config | Kubernetes replicas, CMDB, deployments, service discovery | Verify expected entities and labels | Desired state differs from actively scraped targets |

Best practice is **cross-checking two pipelines with independent definitions**—for instance, reverse-proxy access logs against application request counts, provided both align on retries, health checks, internal traffic, and status codes.

### 6.2. Comparing at the exact same timestamp

Suppose a dashboard reports a 5% error ratio at 13:00. If your verification checks 13:12 or the 12:45–13:00 span while the dashboard evaluated 12:55–13:00, the two numbers are not comparable.

A verification sheet should record:

```text
Query timestamp (UTC): 2026-12-06T06:00:00Z
Window:               5 minutes ending at query timestamp
Selector:             service="checkout", cluster="prod-a"
Grouping:             cluster, service
Expected unit:        fraction 0..1
Scrape interval:      15 seconds (from actual config)
Comparison:           access logs same service, same time, same traffic exclusions
Data quality:         targets UP; sufficient samples per counter
```

Timestamps and values above are a **template only**, never claimed to be live data from a learner's environment.

### 6.3. Counter resets complicate hand checks

When a process restarts, its Counter drops from 2,000 to 10. Naive `last−first` yields a negative number, whereas `rate`/`increase` adjust for resets visible in scraped samples.

Diagnostic checks:

```promql
resets(http_requests_total{service="checkout"}[1h])

rate(http_requests_total{service="checkout"}[5m])

increase(http_requests_total{service="checkout"}[5m])
```

When comparing against logs, account for downtime, unscraped requests just before/after restart, and multiple resets between scrapes. `rate` cannot reconstruct events that happened between scrapes if no sample captured the reset properly.

**Apply `rate` before `sum`** so each instance handles resets independently:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Never sum raw Counters across instances into a pseudo-Counter before taking `rate`, as growth on other instances hides individual resets.

### 6.4. When logs and Prometheus "disagree"

Common reasons for legitimate discrepancies:

- Reverse proxies count every HTTP request; apps only instrument requests reaching handlers.
- Logs record edge status; metrics record post-handler app status; internal retries change counts.
- Traces sampled at 10% cannot be compared directly to total request counts.
- Metrics scrape at discrete points and `rate` extrapolates boundaries; logs filter strictly by wall-clock timestamps.
- Caching/CDN/ingress reduces requests reaching the app compared to client requests.
- Health checks or `/metrics` scrapes are included in one source and excluded in the other.
- Process restarts, missed scrapes, or downscaling alter sample coverage.
- Metric `route` uses templates like `/users/{id}`, while logs record concrete user paths.

Therefore, cross-checks use **explained tolerances**, not demanding exact equality down to the last unit.

### 6.5. Minimum reference checks for an SLO query

For a "checkout 5xx ratio" SLI:

1. Query raw `http_requests_total` by `cluster,service,instance,status`.
2. Query `up` per instance and verify coverage.
3. Query `rate(...)` for numerator and denominator with **matching windows and scope**.
4. Test zero-traffic and missing-metric cases.
5. Compare against a known event window: deployment/load test, logged 5xx burst, or canary request.
6. Match dashboard output against the ticketed query at **the exact same timestamp**.
7. When converting to an alert, verify `for`, `evaluation_interval`, and behavior if an instance disappears.

## 7. Check Zero, No Data, NaN, and Inf Before Approving a Query

One of the deadliest mistakes is treating "no data" as "measured zero."

### 7.1. Four distinct states

| State | PromQL example | Meaning |
| --- | --- | --- |
| Float sample equal to 0 | `vector(0)` | An element is present with value 0 |
| Empty vector | `nonexistent_metric_for_lab` | No matching elements at evaluation time |
| `NaN` | `vector(0) / 0` | Element exists, result undefined |
| `+Inf` | `vector(1) / 0` | Element exists from dividing by zero |
| Query error | Syntax/type error, timeout | No valid result; cannot assume 0 |
| Target DOWN | `up{job="checkout"} == 0` | Known target whose scrape failed |
| Target removed | `up` may be absent | Series absent at query time |

`sum`/`count` over an empty vector does not emit a 0 sample, so auto-filling zero in panels can hide discovery failures.

### 7.2. Error percentage with zero traffic

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

If numerator and denominator are both 0, ratio yields `NaN`; if selectors match nothing, output is empty. Never default to **0% errors** when requests are absent or telemetry drops.

In SLOs, "zero requests" may mean insufficient sample volume to evaluate—neither "100% success" nor "0% success." Define an explicit policy and independent traffic completeness signal.

### 7.3. `or vector(0)` has strict limits

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
or vector(0)
```

This adds an unlabeled 0 sample when the entire sum is empty, yet explains nothing about why data vanished. Worse, if the LHS carries labels while RHS has none, `or vector(0)` can emit an extra unlabeled series **alongside** LHS series under set matching.

In multi-service environments, per-service fallbacks require a **fixed service inventory** and clear rules for when 0 is valid. Never use zero fallback to paper over broken queries or vanished targets.

### 7.4. `up == 0` and `absent(up)` do not replace each other

```promql
up{job="checkout"} == 0

absent(up{job="checkout"})
```

- `up == 0` catches known targets failing scrapes.
- `absent(...)` fires only when **zero series** match the selector.
- If a job has 3 targets and 1 disappears from discovery while 2 stay UP, neither expression **catches the missing replica**.

Catching missing replicas requires comparing `count by(job)(up)` against an expected inventory from Kubernetes/CMDB or a reliable desired-replicas metric.

### 7.5. `bool` changes element presence

```promql
up == 0
up == bool 0
```

Non-`bool` comparisons **filter out** non-matching elements, whereas `bool` returns 1 or 0 for every element present. `count(up == bool 0)` counts all targets with `up`, not DOWN targets.

To count DOWN targets **including a 0 row when a job has targets and all are UP**:

```promql
sum by (job) (up == bool 0)
```

Yet if the job has zero `up` series, this still does not emit a 0 row—which is why completeness checks must stay separate from sums.

## 8. Operational Query Review Process

Run through this short workflow before shipping dashboards or alerts:

### Step A — Lock the question and business denominator

Write one precise sentence: "HTTP 5xx ratio of **checkout service in cluster `prod-a`, by route, over a 5-minute window**, counted from requests actually handled by the app."

Avoid vague descriptions like "checkout error rate" without specifying health checks, redirects, retries, or internal traffic.

### Step B — Verify sources and types

Run raw selectors; check HELP/TYPE, units, and labels. Confirm Counter, Histogram, or Gauge semantics. For histograms, identify **classic vs. native** before calling `histogram_quantile`.

### Step C — Mental unit check with one simple sample

Pick a raw Counter delta or Gauge sample to confirm conversions: bytes → GiB, seconds → ms, requests/s → requests/min, ratio → %.

### Step D — Inspect labels in tabular form

```promql
count by (cluster,service,instance,status) (
  http_requests_total{service="checkout"}
)
```

List identity labels to retain vs. collapse. For ratio numerators/denominators, confirm outputs match one-to-one after aggregation.

### Step E — Inspect windows and sample quality

Record `scrape_interval`, `evaluation_interval`, range, query step, and UTC timestamp. Run:

```promql
count_over_time(http_requests_total{service="checkout"}[5m])
resets(http_requests_total{service="checkout"}[1h])
```

Never assume `[5m]` guarantees sufficient samples for every series; one might have only 1 sample.

### Step F — Independent cross-check

Compare against an event or known baseline using access logs, Kubernetes inventory, or an independent metric. Verify at least one normal period and one failure/restart/scale event.

### Step G — Test edge cases

What happens on zero traffic? Zero denominator? A down target? A vanished target? A newly added label? Counter reset? `NaN`/`Inf`/empty vector? Duplicate HA data?

### Step H — Attach the contract to the dashboard/rule

Set matching units and legends. For alerts, record `for`, thresholds, owners, and missing-metric checks. For recording rules, ensure names express unit, dimensions, and window cleanly.

### Step I — Save query and evidence

Record raw PromQL, Prometheus version, datasource, UTC timestamp, units, retained/dropped labels, sample completeness, and cross-check outcome. This is the **minimum evidence bundle** for post-incident reviews.

### Step J — Monitor after deployment

A query reviewed today can silently break tomorrow when label names, SDK instrumentation, relabeling, scrape topology, or backend dedup change. Watch series counts, query warnings, alert coverage, and dashboard No data after rollouts.

## 9. Operational Case A — Verifying HTTP 5xx Ratio by Route

### 9.1. Define the question and denominator

"What is checkout's HTTP 5xx ratio in cluster `prod-a`, by route, over the past 5 minutes?" Both parts of the fraction must share **service scope, window, and dimensions**:

\[
\mathrm{ErrorRatio} =
\frac{\mathrm{rate}(\mathrm{5xx\ requests})}
{\mathrm{rate}(\mathrm{all\ requests})}
\]

**Query returning 0–100 percentage:**

```promql
100 *
(
  sum by (cluster, service, route) (
    rate(
      http_requests_total{
        cluster="prod-a",
        service="checkout",
        status=~"5.."
      }[5m]
    )
  )
  /
  sum by (cluster, service, route) (
    rate(
      http_requests_total{
        cluster="prod-a",
        service="checkout"
      }[5m]
    )
  )
)
```

Prerequisite: the real metric has `status`, `service`, `cluster`, and `route`. Never assume `status` if the source uses `code` or `http_response_status_code`.

### 9.2. Four-layer check

| Layer | Verification question |
| --- | --- |
| Units | Numerator and denominator are both requests/second; ratio is dimensionless; `*100` yields percentage |
| Labels | Both sides preserve `cluster,service,route`; are multiple instances or clusters accidentally merged? |
| Windows | Both use `[5m]` at the same evaluation timestamp; do scrapes provide at least two samples? |
| Cross-check | Do 5xx counts and total counts align reasonably with access logs for the same route and timeframe? |

### 9.3. Tabular arithmetic verification

Suppose at an evaluation timestamp, after per-Counter `rate` and `sum`:

| Route | Non-5xx requests/s | 5xx/s | Total requests/s |
| --- | ---: | ---: | ---: |
| `/pay` | 100 | 5 | 105 |
| `/cart` | 40 | 0 | 40 |

At `/pay`:

\[
100 \times \frac{5}{105} \approx 4.7619\%
\]

So if labels and samples are right, the query should return ~**4.76%**. At `/cart`, if a 5xx Counter series **genuinely exists** with rate 0, the result is 0%. However, if no 5xx series has ever been emitted for `/cart`, **the numerator is empty** and division emits no `/cart=0` row. That is the difference between **measured zero** and **absent data**.

### 9.4. Reference queries before alerting

```promql
# Inspect actual status label values.
count by (cluster,service,route,status) (
  http_requests_total{service="checkout",cluster="prod-a"}
)

# Denominator traffic rate.
sum by (cluster,service,route) (
  rate(http_requests_total{
    service="checkout",cluster="prod-a"
  }[5m])
)

# Check target scrapes.
up{job="checkout",cluster="prod-a"}
```

When comparing with access logs, align on **request** definitions: ingress vs. app, retries, health checks, internal calls, and raw path vs. route template. 10%-sampled traces cannot directly serve as total request counts without adjusting for sampling bias.

### 9.5. Avoid illusory ratios at sparse traffic

1 error in 2 requests gives 50%, whereas 1 error in 100,000 requests is 0.001%. The same ratio threshold means completely different impact when traffic is tiny. SLOs and alerts often add minimum traffic guards, multiwindow burn rates, and insufficient-data policies. Those are **operational business rules**, not built-in PromQL properties.

## 10. Operational Case B — Verifying p95 Latency from Histograms

### 10.1. Classic histograms: must keep `le`

A classic histogram can emit:

```text
http_request_duration_seconds_bucket{service="checkout",route="/pay",le="0.1"} 120
http_request_duration_seconds_bucket{service="checkout",route="/pay",le="0.5"} 920
http_request_duration_seconds_bucket{service="checkout",route="/pay",le="1.0"} 990
http_request_duration_seconds_bucket{service="checkout",route="/pay",le="+Inf"} 1000
http_request_duration_seconds_sum{service="checkout",route="/pay"} 225.0
http_request_duration_seconds_count{service="checkout",route="/pay"} 1000
```

Bucket counters are **cumulative by `le`**, not disjoint bins. Classic p95 across instances:

```promql
histogram_quantile(
  0.95,
  sum by (service, route, le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout"
      }[5m]
    )
  )
)
```

Review:

1. `_bucket` is a Counter; apply `rate` **before** `sum` to handle per-instance resets.
2. `sum by(service,route,le)` **retains `le`**, preserving classic histogram structure.
3. `histogram_quantile` returns **seconds** when durations are instrumented in seconds.
4. p95 is a **bucket-interpolated estimate** over 5 minutes, not an exact single event duration.
5. Verify `le="+Inf"` exists and observation counts are valid.

**Structurally broken classic histogram query:**

```promql
histogram_quantile(
  0.95,
  sum by (service,route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Here `le` was dropped, leaving the function without bucket boundaries.

### 10.2. Native histograms: different formula

If `http_request_duration_seconds` holds **native histogram Counter samples**:

```promql
histogram_quantile(
  0.95,
  sum by (service,route) (
    rate(
      http_request_duration_seconds{
        service="checkout"
      }[5m]
    )
  )
)
```

`le` is unnecessary because native histograms store bucket structure inside each sample. **Never use the native formula when the source only exposes classic `*_bucket` series**. If a series mixes float and native histogram samples inside the window, `rate` can drop elements with warnings. Inspect sample types and query annotations before concluding "p95=0".

### 10.3. Cross-check against observation count and mean

For classic histograms:

```promql
sum by (service,route) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service,route) (
  rate(http_request_duration_seconds_count[5m])
)
```

This returns **average duration (seconds)**, not p95. For non-negative durations, `_sum` acts like a Counter. If negative observations occur, `_sum` can shrink and standard Counter `rate(_sum)` becomes invalid.

Check histogram throughput:

```promql
sum by (service,route) (
  rate(http_request_duration_seconds_count[5m])
)
```

This usually matches request rate if instrumentation scopes align (internal calls, errors, middleware, excluded paths). Explain any gap between histogram counts and HTTP Counters.

### 10.4. Never average per-instance p95s

Wrong query for "service-wide p95":

```promql
avg by (service) (
  histogram_quantile(
    0.95,
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

This averages **per-series p95s**, not service-wide p95. Instances carry unequal traffic and distributions. For service p95, **aggregate bucket rates first, then compute the quantile**:

```promql
histogram_quantile(
  0.95,
  sum by (service,le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

### 10.5. Convert units only after obtaining float durations

```promql
histogram_quantile(
  0.95,
  sum by (service,le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
) * 1000
```

If raw p95 is 0.45 seconds, the panel should display ~450 ms. Never multiply bucket Counter values by 1000 hoping to change bucket units—that only scales observation counts, not the duration axis.

## 11. Operational Case C — Verifying CPU, Memory, and Filesystem

### 11.1. Host CPU: right cores and modes

Node Exporter exposes `node_cpu_seconds_total{mode="idle",cpu="..."}`. Per-instance busy fraction:

```promql
1 - avg by (instance) (
  rate(node_cpu_seconds_total{
    job="node",
    mode="idle"
  }[5m])
)
```

- `rate(idle CPU seconds)`: per-core idle fraction.
- `avg by(instance)`: average across sampled logical cores.
- `1 -`: 0–1 busy fraction; multiply by 100 for 0–100%.

If `instance` repeats across clusters, preserve `cluster`:

```promql
100 * (
  1 - avg by (cluster,instance) (
    rate(node_cpu_seconds_total{
      job="node",mode="idle"
    }[5m])
  )
)
```

**Cross-check:** verify CPU series count with `count by(cluster,instance)(node_cpu_seconds_total{mode="idle"})` against real core counts. If some cores are missing, the query still returns numbers averaged over the wrong scope.

### 11.2. Process CPU is not host CPU

```promql
rate(process_cpu_seconds_total{job="checkout"}[5m])
```

gives CPU-seconds/second—roughly cores consumed by the process, which can exceed 1 in multi-threaded apps. Never compare 2.5 cores directly against 0.75 host utilization and claim a contradiction—the two have different denominators.

For container CPU % against quota, divide container usage by the quota of that **exact `cluster/namespace/pod/container`**; never use total host cores as the denominator when measuring against a container cap.

### 11.3. Available memory vs. used memory

```promql
100 * (
  1 -
  node_memory_MemAvailable_bytes
  /
  node_memory_MemTotal_bytes
)
```

This is the fraction **no longer available per kernel estimates**, neither total process RSS nor `1 - MemFree/MemTotal`. Cross-check against `/proc/meminfo` on the **exact same host**, not container memory inside a cgroup.

### 11.4. Filesystem: available vs. free

```promql
100 * (
  1 -
  node_filesystem_avail_bytes{
    job="node",mountpoint="/",fstype!~"tmpfs|overlay"
  }
  /
  node_filesystem_size_bytes{
    job="node",mountpoint="/",fstype!~"tmpfs|overlay"
  }
)
```

`avail_bytes` shows space **available to non-root users**, which differs from `free_bytes` due to reserved blocks. Label the panel "unavailable (%)" or equivalent rather than claiming exact "disk used" across every OS tool.

Cross-check with `df` on the exact host/mount/device. Bind mounts, overlays, network filesystems, or one device mounted multiple times easily double-count if summing across all `node_filesystem_*`.

### 11.5. Vector matching with container resource limits

When dividing container memory by kube-state-metrics limits, match the **exact same container** by `cluster,namespace,pod,container` or true identity. Some sources add `node`, `unit`, or `resource`; filter dimensions cleanly before joining.

Never use bare `on(pod)` across namespaces or multi-container Pods. Empty outputs suggest mismatched labels, while duplicate-match errors point to multiple RHS series per key. Fix **label selection and source identity** rather than slapping `group_left` onto broken joins.

## 12. Operational Case D — Verifying Target Health and Inventory

### 12.1. `up` does not measure business health

```promql
up{job="checkout"}
```

`up=1` means only that Prometheus scraped the target successfully. The app can still return HTTP 500, drop DB connections, or stall requests. `up=0` means scraping failed for a target Prometheus **still tracks**; it does not prove external users cannot reach the service.

**Reference sources:** application SLIs, synthetic blackbox probes, ingress response codes, deployment health, traces, or real transaction tests.

### 12.2. Counting targets, UP, and DOWN

```promql
# Present up series (including value 0).
count by (job) (up)

# UP targets among known targets.
sum by (job) (up)

# DOWN targets, including a 0 row when targets exist and all are UP.
sum by (job) (up == bool 0)
```

For a job with `up=[1,0,1]`, these return **3**, **2**, and **1**. If all three targets leave discovery, aggregations return an **empty vector** rather than generating 0.

### 12.3. Cross-checking expected replica count

In Kubernetes, `count(up)` does not automatically equal ready Pods or desired replicas:

- One Pod may expose **multiple metrics endpoints**, producing multiple `up` series.
- A Pod failing discovery criteria may exist while never being scraped.
- Targets dropped in `relabel_configs` emit no `up`.
- kube-state-metrics/Deployment desired replicas and Prometheus targets measure **different concepts**.

To detect losing all targets of a job:

```promql
absent(up{job="checkout"})
```

This will not catch "missing 1 of 3 replicas" while 2 targets stay up. Enforcing a minimum of N targets requires a trustworthy **expected inventory**, matching identity labels, and explicit empty-job handling.

### 12.4. Inspecting the Targets API

When permitted to call the Prometheus API:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/targets' \
  --data-urlencode 'state=any'
```

Inspect `activeTargets`, `droppedTargets`, scrape URLs, and labels. Targets dropped by relabeling are never scraped and emit no `up` in normal queries—making this a crucial cross-check when target counts suddenly fall after a service-discovery change.

Include only necessary fields in internal tickets; the Targets API can contain internal network addresses, infrastructure configs, or sensitive labels.

## 13. Recording Rules and Alerting Rules Still Require All Four Layers

### 13.1. Recording rules: names must express rate and window

```yaml
groups:
  - name: checkout-operational-queries
    interval: 30s
    rules:
      - record: cluster_service:http_requests:rate5m
        expr: |
          sum by (cluster,service) (
            rate(http_requests_total{
              service="checkout"
            }[5m])
          )

      - record: cluster_service:http_errors:rate5m
        expr: |
          sum by (cluster,service) (
            rate(http_requests_total{
              service="checkout",status=~"5.."
            }[5m])
          )
```

These recording rules emit **requests/second** over a 5-minute window with output labels `cluster,service`. Naming a rule `requests_per_minute` without multiplying by 60 breaks the unit contract immediately. If `cluster` is absent on the source, series merge unexpectedly.

Before deploying rules to `prometheus.yml`, validate syntax with `promtool check rules <rule-file>` and follow change management; this lesson **runs no commands directly**.

### 13.2. Never divide two recording rules with different windows

```promql
cluster_service:http_errors:rate5m
/
cluster_service:http_requests:rate1h
```

Even when labels match, this divides a **5-minute error rate** by a **1-hour request rate**, not a same-window error ratio. Calling it a 5-minute 5xx ratio is a definitional bug.

For a 5xx ratio, numerator and denominator must match in window, source scope, grouping labels, and units. Never pair recording rules solely because their names share a `rate` suffix without checking definitions.

### 13.3. Alerts: threshold and `for` are two distinct windows

```yaml
groups:
  - name: checkout-alerts
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (cluster,service) (
              rate(http_requests_total{
                service="checkout",status=~"5.."
              }[5m])
            )
            /
            sum by (cluster,service) (
              rate(http_requests_total{
                service="checkout"
              }[5m])
            )
          ) > 0.05
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High checkout 5xx ratio in {{ $labels.cluster }}"
```

- `rate(...[5m])`: per-second average rate over a 5-minute window.
- `>0.05`: **5% threshold when output is a 0–1 ratio**, not 0.05%.
- `for:5m`: requires the **alert condition to remain true continuously** for 5 minutes across rule evaluations.
- `interval:30s`: rule group evaluation cadence, not the target's scrape interval.

If the denominator is zero, either side is empty, or metrics are missing, no alert element is emitted. Never equate "alert not firing" with "0% errors." Monitor scrape health, traffic completeness, and expected target lists.

### 13.4. Separate alerts for target loss and scrape failures

```yaml
groups:
  - name: checkout-scrape
    rules:
      - alert: CheckoutScrapeFailed
        expr: up{job="checkout"} == 0
        for: 2m

      - alert: CheckoutTargetsAbsent
        expr: absent(up{job="checkout"})
        for: 2m
```

- The first catches targets **still known to Prometheus whose scrapes fail**.
- The second catches when **no `up` series remain** in the selector.
- Neither catches "missing 1 of 3 replicas" while two remain.

### 13.5. Series cost of recording rules

A rule with `sum by(instance,route,status,user_id)` adds new TSDB series per label set—and churns wildly on dynamic IDs. Record only necessary rules, especially expensive repeated queries. Simple unit conversions like bytes→MiB can stay in Grafana unless a shared time-series contract demands them.

## 14. Grafana: Right Query Numbers, Wrong Visual Presentation

### 14.1. Panels need a display contract

| Panel attribute | Good example |
| --- | --- |
| Title | "Checkout HTTP 5xx ratio (%) — prod-a" |
| Unit | Percent (0–100) if PromQL multiplies by 100 |
| Legend | `{{cluster}} / {{service}} / {{route}}` when all three remain in output |
| Time range | Last 6h, explicit timezone |
| Min interval/step | Fits scrape interval and spike visibility |
| Description | `[5m]` window, denominator, reference source, and No data policy |
| Alert | Thresholds aligned to exact ratio/percent, paired with missing-metric monitoring |

Never set **Percent (0.0–1.0)** on a query that multiplies by 100; never set MiB on raw byte metrics. Grafana scales display units, yet cannot repair flawed PromQL math.

### 14.2. Variables and the "All" option

```promql
http_requests_total{service=~"$service"}
```

`$service` is a Grafana template variable, **not literal PromQL for the Prometheus expression browser**. Selecting "All" can expand into a huge regex per panel settings, quietly merging services the author never validated.

In reviews, inspect the **interpolated query after Grafana substitutes variables**, not only the raw template. Likewise, constrain `cluster`/`namespace` explicitly whenever one service name spans multiple environments.

### 14.3. Transformations cannot fix broken metrics

Grafana provides unit conversions, joins, reductions, renaming, and null handling. They improve readability yet **cannot repair**:

- Counter resets masked before `sum`.
- Vectors with mismatched labels.
- Histograms missing `le`.
- Targets dropped from service discovery.
- Missing data coerced to 0 without a policy.

When debugging, open **Inspect/Query** or Prometheus Explore to view raw queries and un-transformed responses.

### 14.4. `$__rate_interval` cannot be used verbatim in recording rules

```promql
rate(http_requests_total[$__rate_interval])
```

Grafana expands `$__rate_interval` using datasource settings and panel resolution. Recording and alerting rules evaluated by Prometheus require **explicit** PromQL ranges like `[5m]`; never paste Grafana variables into rule files.

If a dashboard interpolates `[2m]` while an alert evaluates `[5m]`, they can disagree **at the exact same timestamp**. Record the resolved window when comparing.

### 14.5. Range queries evaluate repeatedly

A "Last 24h" panel calls `/api/v1/query_range`, evaluating the expression at **many timestamps**, each reading its own lookback window. Comparing that against an instant query run "now" can show differences purely from timestamps and windows, not a dashboard bug.

Always compare using the same datasource/backend, post-interpolation query text, evaluation timestamp, and retained output labels.

## 15. Query Performance, Cardinality, and Reliability

### 15.1. Broader queries are harder to verify

```promql
sum(rate(http_requests_total[5m]))
```

can scan millions of series system-wide if unfiltered by service or cluster. Beyond query cost, it **strips every verification label**, making it impossible to trace which source caused a spike.

Start with narrow selectors:

```promql
http_requests_total{
  cluster="prod-a",
  service="checkout"
}
```

then check `count by(instance,route,status)(...)` and aggregate only intended dimensions.

### 15.2. Cardinality grows as labels change

A Counter with 20 instances × 50 routes × 5 statuses × 4 methods has a theoretical ceiling of **20,000 series** if all combinations occur. Adding `user_id`/`request_id` explodes series counts and slows queries. Never attach dynamic IDs to labels for per-request cross-checking; use logs, traces, or exemplars instead.

### 15.3. Query limits and timeouts are not empty vectors

The HTTP API can return:

- `status=success` and `data.result=[]`: query succeeded with zero elements.
- `status=error`, HTTP 400/422: bad query or parameters.
- HTTP 5xx/timeout: backend failed to return a valid answer.
- `warnings` or `infos`: elements dropped or histogram/query compatibility issues.

**Never turn timeouts into zero** in apps or dashboards. Without a valid result, you cannot assert the metric equals 0.

### 15.4. Separate query bugs from data bugs

When a query is slow or empty:

1. Run a narrower raw selector.
2. Check series count `count(...)`, sample count `count_over_time(...)`, and `up`.
3. Look for duplicate vector-matching errors, histogram sample incompatibilities, or query limits.
4. Check Prometheus query logs/metrics if enabled; never turn on heavy profiling casually in production.
5. Adjust `step`, time ranges, or recording rules deliberately rather than raising timeouts to mask runaway cardinality.

### 15.5. Reference data sources need validation too

Access logs, Ingress metrics, and Kubernetes inventory are not infallible either. Logs can sample, count retries, drop lines, or suffer clock skew; desired inventory can differ from available pods; scrape targets can differ from running pods. Every cross-check must record **scope, units, timestamps, and definitions** on both sides.

## 16. Hands-On Lab: Four-Layer Verification in Prometheus

The lab splits into two parts:

- **Part A:** Runs on any Prometheus supporting PromQL, requiring no custom exporter; uses `vector()` to verify units and data types.
- **Part B:** When Prometheus scrapes at least one target (usually self-scraping Prometheus), uses `up` and real metrics to check labels, sample freshness, windows, and the HTTP API.

**Prerequisites:** Access to Prometheus expression browser or Grafana Explore connected to Prometheus; HTTP API access if running API steps. No production config edits required. Application metric names in other sections are illustrative only.

### 16.1. Lab A1 — Hand-verifiable units

Run **each expression as an independent query**:

```promql
vector(2147483648)

vector(2147483648) / (1024 ^ 3)

vector(2147483648) / (1000 ^ 3)

vector(0.025)

vector(0.025) * 100

vector(2.5) * 60

vector(0) * 100
```

| Query | Type | Output and meaning |
| --- | --- | --- |
| `vector(2147483648)` | Instant vector | Hypothetical 2,147,483,648 bytes |
| `... / (1024 ^ 3)` | Instant vector | 2 GiB |
| `... / (1000 ^ 3)` | Instant vector | 2.147483648 GB |
| `vector(0.025)` | Instant vector | Ratio 0.025 |
| `vector(0.025) * 100` | Instant vector | 2.5 (when unit is %) |
| `vector(2.5) * 60` | Instant vector | 150 events/minute given 2.5 events/s input |
| `vector(0) * 100` | Instant vector | A **real** zero sample |

Check `resultType` and output labels, not just a single panel number. `vector(...)` returns an unlabeled one-element instant vector; it **does not** create TSDB Counter history.

### 16.2. Lab A2 — Distinguishing empty, zero, Inf, and NaN

```promql
vector(0)
vector(1) / 0
vector(0) / 0
nonexistent_metric_for_operational_lab
```

Expected:

- `vector(0)` returns one sample equal to 0.
- `vector(1) / 0` returns one `+Inf` sample.
- `vector(0) / 0` returns one `NaN` sample.
- Nonexistent metric returns an empty vector (assuming that name truly does not exist on the server).

**Never conclude empty=0.** If that hypothetical metric name happens to exist in your environment, pick another unused name.

### 16.3. Lab A3 — Constructing three targets to test labels and states

Build a simulated `up` instant vector with A=1, B=0, C=1 in a single query:

```promql
label_replace(vector(1), "instance", "lab-a", "__name__", ".*")
or
label_replace(vector(0), "instance", "lab-b", "__name__", ".*")
or
label_replace(vector(1), "instance", "lab-c", "__name__", ".*")
```

Here `label_replace` sets `instance` on a single-element `vector()` from an empty source string; `or` combines three distinct label sets. This lives **solely in query memory** and writes nothing to TSDB.

Expected output:

```text
{instance="lab-a"} 1
{instance="lab-b"} 0
{instance="lab-c"} 1
```

Aggregate over the same expression (written out in full, as PromQL has no user-defined `L`/`R` variables). Example:

```promql
count(
  label_replace(vector(1), "instance", "lab-a", "__name__", ".*")
  or label_replace(vector(0), "instance", "lab-b", "__name__", ".*")
  or label_replace(vector(1), "instance", "lab-c", "__name__", ".*")
)
```

**Answer:** 3—because B's value of 0 is still a present sample.

To count UP targets in the synthetic set:

```promql
sum(
  label_replace(vector(1), "instance", "lab-a", "__name__", ".*")
  or label_replace(vector(0), "instance", "lab-b", "__name__", ".*")
  or label_replace(vector(1), "instance", "lab-c", "__name__", ".*")
)
```

**Answer:** 2. Never confuse `count` with `sum` on 0/1 `up` metrics.

### 16.4. Lab B1 — Inspecting a Prometheus scraping live metrics

Run:

```promql
up

count by (job) (up)

sum by (job) (up)

sum by (job) (up == bool 0)
```

If the server scrapes only itself cleanly, expect `up=1`, `count(up)=1`, and `sum(up)=1`; exact counts depend on configured jobs. If `up` is empty, inspect Targets and scrape config. Do not add new jobs if the environment prohibits changes.

### 16.5. Lab B2 — Checking sample counts for the same target

```promql
count_over_time(up[5m])

time() - timestamp(up)
```

With steady 15s scrapes, 5 minutes holds roughly 20 samples depending on boundaries, timing, jitter, and missed scrapes—never demand an exact 20 on every run. `time()-timestamp(up)` is the **age of the selected `up` sample**, not how long the app has been healthy.

Also inspect:

```promql
min_over_time(up[5m])

avg_over_time(up[5m])
```

`min_over_time(up[5m])` drops to 0 if any scrape failed in the window. `avg_over_time(up[5m])` shows the fraction of **present scrape samples** with `up=1`, not user availability—especially if targets were dropped from discovery.

### 16.6. Lab B3 — Testing `rate` on a real Counter

When Prometheus scrapes itself, it usually exposes HTTP or process CPU Counters; depending on version/flags, try:

```promql
process_cpu_seconds_total

rate(process_cpu_seconds_total[5m])

rate(process_cpu_seconds_total[5m]) * 100
```

Verify at least two samples exist in the window, then explain:

- Raw Counter: cumulative CPU-seconds.
- `rate`: average CPU cores consumed.
- `*100`: percentage of one core, not host %.
- Cross-check: core count, process activity, scrape cadence, and Counter resets.

If that metric is absent in your setup, choose an existing Counter from exposition/Prometheus UI. **Never switch a query to call `rate` on a Gauge just to get a number.**

### 16.7. Lab B4 — Pinning timestamps via the API

With authorized Prometheus API access:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=count by (job) (up)' \
  --data-urlencode 'time=2026-12-06T00:00:00Z'
```

Replace `time` with a timestamp **where your server actually has data**. Pinning `time` lets you compare two queries at an identical instant rather than chasing a moving "now".

Example range query:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (up)' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:10:00Z' \
  --data-urlencode 'step=30s'
```

Here `start`/`end` bound the span (inclusive), and `step=30s` sets evaluation cadence—it **does not** alter the scrape interval.

Inspect HTTP status, `status`, `data.resultType`, `data.result`, `warnings`, and `infos`. `result=[]` on a successful query differs from HTTP/PromQL errors.

### 16.8. Lab B5 — Cross-check and evidence template

Record findings in a ticket using a template like:

```text
Lesson: operational-queries-010
Metric: process_cpu_seconds_total
Metric type: Counter (verify HELP/TYPE)
Scope: actual job/instance/cluster labels
Raw timestamp UTC: ...
Scrape interval: ...
Range selector: [5m]
Query step: ...
Expected output unit: CPU cores
Derived output unit: % of one CPU core when multiplied by 100
Input sample completeness: ...
Counter reset observed: yes/no/unknown
Reference source: process OS CPU accounting or another independent metric
Discrepancy explained: ...
Decision: PASS / NEEDS_FIX / INSUFFICIENT_DATA
```

**Important:** mark `INSUFFICIENT_DATA` if only one sample exists or identity labels are unclear. Never force PASS when Prometheus lacks sufficient data to validate.

## 17. Production Query Acceptance Matrix

Use this table as a review checklist or pull-request gate:

| Item | PASS when | FAIL / Needs fix when |
| --- | --- | --- |
| Metric source | Exact name, TYPE, HELP, instrumentation verified | Gauge treated as Counter or metric renamed |
| Units | Input, math, and display units align | Bytes labeled GiB; ratio multiplied by 100 twice |
| Scope | Exact service/cluster/route/namespace scoped | Environments or HA replicas mixed |
| Labels | Grouping and vector matching carry full identity | `on(instance)` collides across clusters; duplicate RHS |
| Window | Range matches scrape cadence and question | `[15s]` on 60s scrapes; alert needs 5m but uses 1m |
| Evaluation | Query timestamp/step/offset recorded | Comparing results from different timestamps |
| Freshness | Fresh samples present; staleness handled | Lost metrics shown as zero |
| Counters | `rate` before `sum`, resets handled | Summing raw Counters before `rate` |
| Histograms | Classic preserves `le`; native matches sample type | p95 from buckets lacking `le` |
| Baseline | Raw samples and independent baseline/event verified | Trusting an unverified aggregate query alone |
| Error states | No data, NaN, Inf, HTTP errors distinguished | Coercing all failures to 0 |
| Dashboard | Units, legends, variables, transforms accurate | Wrong percent unit or missing legend labels |
| Alerts | Thresholds, `for`, missing-metric alerts sound | Alert silent when data disappears |
| Cost | Query/cardinality/recording rules within budget | Huge fanout or dynamic labels |
| Documentation | Owner, query, timestamps, scope, decision saved | Numbers cannot be reproduced or explained |

A query lacking sufficient reference checks **should not be marked PASS**; if permissions or pipelines are incomplete, mark **INSUFFICIENT_DATA** to prevent false confidence.

## 18. Scenario Exercises with Answers

These exercises use hypothetical figures to test **measurement semantics**, without assuming those metrics exist in your environment.

### Exercise 1 — Bytes, MiB, or GB?

A Gauge `process_resident_memory_bytes` equals `1,073,741,824`. A dashboard runs:

```promql
process_resident_memory_bytes / (1024 ^ 3)
```

and labels it "Memory usage (GB)" showing 1.

**Question:** Is anything wrong?

**Answer:** Dividing by `1024³` yields **1 GiB**, not 1 GB. If the panel states GB (base 1000), divide by `/1000³`. Furthermore, this is process RSS, not total host memory or container limit. Cross-check against source metrics for the same process/instance.

### Exercise 2 — Rate 2.5 labeled "150 requests in 5 minutes"

```promql
rate(http_requests_total[5m]) * 60
```

returns 150. The panel says "150 requests in 5 minutes."

**Answer:** If raw `rate` is 2.5 requests/second, multiplying by 60 yields **150 requests/minute** on average, not cumulative requests over all 5 minutes. For window growth, consider `increase(http_requests_total[5m])`, accounting for extrapolation.

### Exercise 3 — Does 240% CPU mean a broken query?

```promql
rate(process_cpu_seconds_total[5m]) * 100
```

returns 240.

**Answer:** This can represent a process using **2.4 logical CPU cores** on average, i.e., 240% of one core. Exceeding 100 is not automatically an error. To express % of host or container quota, supply the matching denominator and identity labels.

### Exercise 4 — Error ratio across mismatched label groups

Numerator:

```promql
sum by (service,route) (
  rate(http_requests_total{status=~"5.."}[5m])
)
```

Denominator:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Division returns an empty vector or drops routes. Why?

**Answer:** Both sides lack identical label sets; default vector matching cannot pair `route` on the numerator with a denominator lacking `route`. For **per-route** error ratios, aggregate the denominator by `service,route`. For service-wide ratios, aggregate both by `service`. Never slap `group_left` onto mismatched numerator/denominator definitions.

### Exercise 5 — Series doubled after switching backends

After switching Grafana from a single Prometheus to a unified query backend, `sum(rate(http_requests_total[5m]))` nearly doubles while access-log traffic stays flat.

**Answer:** Check whether **two HA replicas** are being queried simultaneously with distinct `replica` labels without proper deduplication, or if jobs duplicate targets. Run raw `count by(cluster,job,instance,replica)(http_requests_total)` if those labels exist, and inspect Targets and backend dedup settings. Never multiply by 0.5 by hand and call the data fixed.

### Exercise 6 — Alert using `rate[1m]` with 60s scrapes

Rule:

```promql
sum(rate(http_requests_total[1m])) > 100
```

repeatedly produces no output.

**Answer:** With a 60s scrape interval, a 1m window risks holding fewer than two samples due to boundary rules and jitter. Verify with `count_over_time(...[1m])`, widen the range to several scrape intervals, and reassess detection goals. Never treat empty outputs as 0 requests/s.

### Exercise 7 — p95 from averaging per-Pod p95s

A dashboard calculates `avg by(service)(histogram_quantile(0.95, rate(bucket[5m])))`.

**Answer:** This computes the mean of per-series p95s, **not service-wide p95**. Aggregate bucket rates with `sum by(service,le)` first, then call `histogram_quantile(0.95, ...)`. For native histograms, apply `sum by(service)` on `rate(native_metric[5m])` matching the sample type.

### Exercise 8 — Query returns 0 while targets vanish from discovery

A team alerts with `up{job="checkout"} == 0`; when all targets vanish, the alert never fires.

**Answer:** `up==0` catches only targets that still have an `up` series and fail scrapes. When the selector returns empty, no alert element is produced. Use `absent(up{job="checkout"})` to catch full job loss, and compare against expected replicas to catch partial loss.

### Exercise 9 — Is No data equal to 0% errors?

With no traffic or unscraped HTTP metrics, the error ratio panel goes empty; a Grafana transformation turns it into 0.

**Answer:** Unjustified. It could mean zero requests, no 5xx series initialized yet, lost targets, or wrong selector labels. Check traffic denominator, `up`, raw Counters, sample counts, and logs. Depending on the SLO, zero traffic means "insufficient data," not 0% errors.

### Exercise 10 — Comparing yesterday's logs with today's metrics

A live rate query disagrees by 40% with yesterday's log snapshot. Can you conclude instrumentation is broken?

**Answer:** No. The two numbers cover different timestamps/windows and can differ due to traffic seasonality. Use `offset 1d` or `@` to align timestamps, check timezones, verify matching label/source scopes, and account for deployments. Document both windows and sample counts.

### Exercise 11 — Namespace dropped during aggregation

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

merges prod and staging because both use `service="checkout"`.

**Answer:** Retain `cluster,namespace` and filter to the right environment, e.g., `sum by(cluster,namespace,service)`. Verify raw label sets. If sources lack those labels, fix target relabeling or instrumentation rather than hoping PromQL guesses.

### Exercise 12 — Cross-checking host memory against `free` in a container

Someone compares `node_memory_MemAvailable_bytes` on the host with `free` inside a memory-capped container and spots a discrepancy.

**Answer:** The two measure **different scopes**; compare Node Exporter against `/proc/meminfo` on the same host, or pick container/cgroup memory metrics. Clarify timestamps, permissions, container visibility, and Linux memory accounting.

### Exercise 13 — Counter reset mistaken for negative traffic

An exporter Counter drops from 2000 to 10 after a restart. An analyst computes `(10-2000)/300` and reports negative traffic.

**Answer:** Counter resets are normal. Apply `rate`/`increase` per series before aggregating; check `resets(counter[...])`. Requests lost between scrapes across an unobserved reset cannot be reconstructed perfectly.

### Exercise 14 — 5-minute query step misses a 15-second spike

`irate` shows a spike in Explore at 15s step, yet a dashboard graph at 5m step misses it.

**Answer:** An overly coarse query step skips peaks falling between evaluation timestamps. Lower step/resolution to inspect bursts, keeping in mind raw data remains bounded by `scrape_interval` and a brief peak does not equal the 5-minute average load.

### Exercise 15 — Native histogram disappears mid-calculation

After a rollout, `rate(http_request_duration_seconds[5m])` returns fewer series than before.

**Answer:** The metric may have switched between float and native histogram samples mid-window, causing mixed sample types; `rate` can drop affected elements with a warning. Check Prometheus API `warnings`/`infos`, actual types, client versions, and matching histogram queries; never zero-fill missing results.

### Exercise 16 — Lower average memory "proves" improvement?

`avg by(service)(process_resident_memory_bytes)` drops 30% after a rollout.

**Answer:** Insufficient to prove lower memory usage. High-memory instances may have vanished from discovery, replica counts may have shifted, or source metrics changed. Cross-check `count by(service)(process_resident_memory_bytes)`, `up`, inventory, and per-instance distributions rather than trusting an average alone.

### Exercise 17 — Double percent scaling in Grafana

`100*(errors/requests)` returns 2.5, and the panel uses `Percent (0.0–1.0)`, rendering 250%.

**Answer:** The query already outputs **0–100**, while the panel expects a **0–1** ratio. Switch the panel unit to `Percent (0–100)` or drop `*100` in the query; do not touch source metrics.

### Exercise 18 — When to mark PASS?

A query has correct units, labels, and window, yet nobody verified source Counter type or compared against traffic logs; the team wants to mark PASS to ship faster.

**Answer:** Mark **INSUFFICIENT_DATA** or **NEEDS_REVIEW**, never PASS. At minimum, verify raw TYPE/HELP, completeness, and an appropriate cross-check. "Query ran without errors" does not mean "query is semantically accurate."

## 19. Runbook: What to Check First on Anomalous Queries

### 19.1. Symptom and first-check matrix

| Symptom | Likely cause | First check |
| --- | --- | --- |
| Values ~1024× too high | Confusing bytes/MiB or seconds/ms | Check HELP/TYPE units and conversion factors |
| CPU >100% | % of one core on multi-core process | Inspect raw `rate(process_cpu_seconds_total[5m])` |
| Error ratio >1 | Mismatched numerator/denominator scopes or corrupt data | Split numerator/denominator; check units and labels |
| Totals double after backend switch | HA replicas summed without dedup; duplicate scrapes | Check raw label sets, `replica`, and dedup settings |
| Series vanish after adding division | Label mismatch in vector matching | Run each side alone; check identity and duplicate keys |
| `rate` returns empty vector | Fewer than two samples, wrong selector, stale | Check `count_over_time` and `up` |
| Alert silent while source is failing | Missing metric treated as condition false | Check `absent`, `up`, and raw query |
| Query returns `NaN` | `0/0` or undefined arithmetic | Check denominator and input samples |
| Query returns `+Inf` | Dividing positive number by zero | Inspect denominator; never treat as finite |
| p95 wrong after aggregation | Dropped `le` or invalid buckets | Inspect raw `_bucket` and `sum by(le,...)` |
| p95 shifts after native migration | Different schema/sample type or resolution | Check histogram type and client version |
| Panel misses traffic bursts | Coarse query step or overly wide window | Compare raw Counter, `rate[1m]` vs. `rate[5m]`, and step |
| Historical query differs during postmortem | Different timestamp, timezone, range, or offset | Pin UTC time and exact query text |
| Memory drops after rollout | Instance set changed rather than optimization | Check `count` of series, per-instance values, inventory |
| Dashboard shows 0 while API is empty | Grafana "No data → 0" fallback | Inspect raw API response and source health |
| Query timeout or HTTP 5xx | High cardinality, heavy cost, backend overload | Narrow selector, inspect query status; never turn into 0 |
| `up=1` yet business fails | `up` covers scrape health only | Add independent SLI, synthetic probe, log, or trace checks |
| Ratio of two recording rules wrong | Different windows, units, or labels | Inspect `expr`/`record` definitions and `evaluation_interval` |

### 19.2. Twelve-step on-call procedure

1. **Record the exact UTC timestamp** and active query (including interpolated Grafana variables).
2. **Confirm datasource/backend** and HA dedup/federation/remote-read behavior.
3. **Run raw metric selectors** at that exact timestamp; inspect values and labels.
4. **Verify TYPE/HELP** at the exporter or metadata API; never guess from metric names.
5. **Write input/output units** down explicitly: requests/s, bytes, GiB, CPU cores, ms, ratio.
6. **List identity labels** kept vs. dropped, and required matching keys across divisions/joins.
7. **Verify scrape cadence and windows:** range selector, sample counts, query step, rule interval, `offset`.
8. **Check resets and staleness:** `resets`, `count_over_time`, `up`, `timestamp` where applicable.
9. **Distinguish zero / empty / NaN / Inf / query error** via raw API output.
10. **Cross-check an independent source** at matching scope and time (access logs, inventory, health probes).
11. **Test an edge case:** zero requests, restart, target DOWN, target removed, label change on rollout.
12. **Record verdict and owner:** PASS, NEEDS_FIX, or INSUFFICIENT_DATA; if fixing the query, re-verify all four layers and downstream alerts/dashboards.

### 19.3. Concise review report template

```text
QUERY_ID:
OWNER:
BUSINESS_QUESTION:
RAW_PROMQL:
DATASOURCE / VERSION:
METRIC / TYPE:
SOURCE_UNIT:
OUTPUT_UNIT:
LABEL_KEYS:
SELECTOR_SCOPE:
SCRAPE_INTERVAL:
RANGE_SELECTOR:
QUERY_STEP / RULE_INTERVAL:
EVALUATION_TIMESTAMP_UTC:
MISSING_DATA_POLICY:
COUNTER_RESET_CHECK:
INDEPENDENT_BASELINE:
EXPECTED_RANGE / TOLERANCE:
RESULT:
RISK / NEXT_ACTION:
```

When reporting back to on-call teams, state the **concrete fix** instead of just saying "the Prometheus query was wrong." For example: "Restricted denominator from all clusters to `prod-a` to match numerator, kept `le` in p95 aggregation, and changed panel unit from Percent 0–1 to 0–100" so teammates can reproduce and verify it.

## 20. Final Checklist: Is This Query Ready for Handoff?

- [ ] Query answers a specific operational question with a clear owner and output interpretation.
- [ ] Raw metric name and TYPE/HELP verified; Counter, Gauge, and Histogram not confused.
- [ ] **Source and output units** defined; MB/MiB, GB/GiB, and s/ms properly handled.
- [ ] For CPU, clearly specified whether output is cores, % of one core, or % of host/container quota.
- [ ] For ratios, numerator and denominator share units and scope; not multiplied by 100 twice.
- [ ] Label selectors match actual exporter label names (`status` vs. `code`).
- [ ] Explicitly verified which labels `by`/`without` keep or drop and their cardinality impact.
- [ ] Vector–vector operations have complete identity matching to avoid dropped series or duplicates.
- [ ] On HA/federated backends, deduplication verified so replicas are not summed twice.
- [ ] Window `[...]` fits the question; query step not confused with scrape interval.
- [ ] `count_over_time` confirms sufficient samples for `rate`/`irate`.
- [ ] `offset`/`@` understood and queries compared at matching evaluation timestamps/timezones.
- [ ] Counter resets handled per series before aggregation; no rates taken on summed pseudo-Counters.
- [ ] Classic histograms keep `le`; native histograms match verified sample types.
- [ ] Never averaging per-instance p95s to represent service-wide p95.
- [ ] Zero samples, empty vectors, `NaN`, `Inf`, stale series, and HTTP query errors kept distinct.
- [ ] Checked `up`, active/dropped targets, and expected inventory when data vanishes.
- [ ] Executed at least one independent **reference cross-check** or verification step.
- [ ] Never defaulting to 0% errors when traffic is absent or metrics vanish.
- [ ] Grafana panels use accurate units, legends, variable scopes, and transformations.
- [ ] Recording rule names express units, labels, and windows; series cost reviewed.
- [ ] Alert thresholds and `for` logic make sense, backed by separate missing-metric/scrape-failure alerts.
- [ ] Inspected raw API responses on No data, warnings/infos, errors, or timeouts.
- [ ] Tested query on at least one normal timestamp, one anomaly, and missing-data conditions where possible.
- [ ] Recorded evidence: raw query, UTC timestamp, datasource, source metrics, outcome, and verdict.
- [ ] Never marking PASS while key unit/type/scope/baseline checks remain missing.
- [ ] Clear understanding of why the query is **semantically accurate**, not merely syntactically valid PromQL.

## 21. References

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): data types, selectors, labels, range selectors, lookback, staleness, `offset`, `@`, and subqueries.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): arithmetic, vector matching, `on`/`ignoring`, `by`/`without`, `bool` comparisons, and aggregation operators.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `irate`, `resets`, `timestamp`, `count_over_time`, `histogram_quantile`, and histogram functions.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/api/v1/query_range`, `/api/v1/targets`, result types, timestamps, warnings/infos.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape intervals, evaluation intervals, relabeling, recording/alerting groups.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule group syntax and evaluation semantics.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): thresholds, `for`, and alerting expressions.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic histograms, buckets, quantiles, SLOs, and aggregation caveats.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): unit conventions, dimension labels, and cardinality.
- [Prometheus — Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/): Counter/Gauge semantics and metric selection.
- [Prometheus — Migration guide](https://prometheus.io/docs/prometheus/latest/migration/): PromQL and range selector changes in Prometheus 3.x.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): datasource config, queries, variables, and rate interval.
- [Grafana — Visualizations](https://grafana.com/docs/grafana/latest/panels-visualizations/): panel units, legends, transformations, and time-series display.
