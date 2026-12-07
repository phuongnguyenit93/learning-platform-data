# Lookback and Selecting the Latest Sample for an Instant Vector

## 1. The problem: why does a query at 12:00:40 still have a value from 12:00:30?

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, data is collected via scrapes, service discovery, and relabeling, stored as time series in TSDB, and then queried with PromQL to build recording/alerting rules and Grafana dashboards. Scrapes happen on each target's own schedule, while operators can query at **any point in time**. Consequently, PromQL evaluation timestamps usually **do not match** the timestamps of samples Prometheus ingested.

Suppose a target is scraped every 30 seconds:

```text
12:00:00   cpu_temperature_celsius{instance="node-a"} 60
12:00:30   cpu_temperature_celsius{instance="node-a"} 61
12:01:00   cpu_temperature_celsius{instance="node-a"} 62
```

You issue an **instant query** at **12:00:40**:

```promql
cpu_temperature_celsius{instance="node-a"}
```

Prometheus usually returns **61**, because the latest sample **no later than** 12:00:40 is the 12:00:30 sample. It **does not** linearly interpolate from 61 up to 62 and **does not** use the 12:01:00 sample from the future. This mechanism of picking one latest sample **looking backward** is the core of this lesson.

After this lesson in the **Query Time Semantics** chapter, learners can:

1. Explain the meaning of evaluation timestamp, instant vector selector, and **lookback delta**.
2. Compute by hand which sample is selected from a timestamp table when scrape times and query times do not coincide.
3. Distinguish **lookback expiration** from a **staleness marker**, `up=0` target, vanished target, and missing new samples.
4. Distinguish instant selector, range selector, instant query, and range query with `step`.
5. Use `timestamp()`, `time()`, `last_over_time()`, `absent_over_time()`, and the API to investigate "flat lines", data gaps, and non-firing alerts.

## 2. Foundational concepts: evaluation timestamp and data samples

A **time series** is identified by a metric name and a label set. Each sample in a series carries a timestamp and a value; the value may be a float or a native histogram depending on metric type.

```text
Series:
  cpu_temperature_celsius{instance="node-a",job="node-exporter"}

Stored samples (timestamp, value):
  (12:00:00, 60)
  (12:00:30, 61)
  (12:01:00, 62)
```

In an instant query, Prometheus takes **one evaluation timestamp** `t`. For an expression that is an *instant vector selector* such as `cpu_temperature_celsius{instance="node-a"}`, Prometheus finds one matching sample for **each series**. Standard rules:

- Only consider samples with timestamps **not after** `t`.
- Pick the **latest sample** still valid within the lookback limit (*lookback delta*).
- If no sufficiently recent sample is found, **do not return that element** in the instant vector.
- If a marker indicates the series is **stale**, do not fall back to an older sample before the marker as a fake current value.

By default in Prometheus, lookback delta is **5 minutes**. It can be adjusted via the server flag `--query.lookback-delta`; modern Prometheus API versions also support per-request overrides via `lookback_delta`. Always check the running version and configuration before assuming whether the default has been changed.

### 2.1. Distinguishing "latest sample" from "nearest sample in absolute distance"

Lookback here **does not find the sample closest in timestamp to `t` on both sides**. It finds the **latest sample before or at `t`**. For example:

```text
Sample A at 12:00:30, value 61
Evaluation timestamp: 12:00:59
Sample B at 12:01:00, value 62

At 12:00:59 → selects sample A, even though B is only 1 second away.
```

Reason: a query at a timestamp must not automatically use data occurring after that timestamp. This is especially important for historical comparisons, alert backtesting, or timeline incident investigations.

### 2.2. An instant vector has only one sample per series at the evaluation timestamp

If you query:

```promql
up{job="checkout"}
```

and Prometheus manages 3 targets for that job, the result can contain 3 elements, each carrying a different `instance` label set. **Instant vector** does not mean "only one single number"; it is a **set of series, each having at most one selected sample** at the evaluation timestamp.

Conversely, `sum(up{job="checkout"})` aggregates present elements into a total; if a target disappears from the query because of staleness or discovery removal, `sum` only adds the remaining present elements and does not infer the total number of replicas that ought to be monitored.

## 3. Lookback delta: the window for searching past samples

Picture that at timestamp `t`, the selector searches backward across a past span of length `lookback delta`:

```text
                  sample search window (default 5 minutes)
         ◄────────────────────────────────────────────►
       t - 5m                                        t
         |--------------------------------------------|
   too old ×          ● 11:59:20    ● 12:00:00       ↑ evaluate 12:00:40

Select the latest sample to the left of t: 12:00:00.
```

If the latest sample is **more than 5 minutes** older than the evaluation timestamp, the selector does not return that series. **There is no infinite extension** of old values and no automatic filling of 0 for a series with missing data.

### 3.1. Example with a single series

Suppose series `queue_depth{queue="critical"}` has its last sample at **12:00:00**, value **7**, with no stale marker recorded after that sample, and the server uses the default 5-minute lookback:

| Query timestamp | Age of last sample | Result of `queue_depth{queue="critical"}` |
| --- | --- | --- |
| 12:00:00 | 0 seconds | **7** |
| 12:00:30 | 30 seconds | **7** |
| 12:02:00 | 2 minutes | **7** |
| 12:04:30 | 4 minutes 30 seconds | **7** |
| 12:06:00 | 6 minutes | **No element** |
| 12:10:00 | 10 minutes | **No element** |

This example intentionally avoids the **exact 5-minute** timestamp so it does not depend on boundary details. What matters is that a sample recent enough is used, and a sample too old vanishes from the instant vector.

**An operational consequence:** if an exporter actually stopped emitting samples yet Prometheus has not recorded a staleness marker, a dashboard may continue showing 7 **for a short while**, even though the application is no longer publishing new values. This is sample-selection behavior designed for discrete scrapes, not proof that the exporter is still running.

### 3.2. Lookback is not retention

| Concept | Question it answers | Example |
| --- | --- | --- |
| `scrape_interval` | How often does the scraper attempt to collect a new sample? | 15 seconds |
| `scrape_timeout` | How long at most to wait for one scrape? | 5 seconds |
| `lookback delta` | When querying at `t`, how old can a sample still be to be selected by an instant selector? | Default 5 minutes |
| `evaluation_interval` | How often are recording/alerting rules evaluated? | 30 seconds |
| TSDB retention | How long is historical data kept on disk? | e.g., 15 days |
| Grafana query `step` | Spacing between PromQL evaluation timestamps to draw a graph? | e.g., 1 minute |

A 2-day-old sample **can still be queried at its corresponding historical timestamp** if within retention. A 5-minute lookback does not mean Prometheus keeps only 5 minutes of data; it only determines how an instant selector picks samples **at one evaluation timestamp**.

## 4. Full timeline example with multiple scrapes

An instance `checkout-1:8080` is scraped every 30 seconds. Suppose `http_requests_total` samples are:

| Recorded timestamp | Counter |
| --- | ---: |
| 12:00:00 | 100 |
| 12:00:30 | 105 |
| 12:01:00 | 113 |
| 12:01:30 | 118 |

We run instant queries for the same expression:

```promql
http_requests_total{job="checkout",instance="checkout-1:8080"}
```

| Evaluation timestamp | Selected sample | Value |
| --- | --- | ---: |
| 12:00:05 | 12:00:00 | 100 |
| 12:00:29 | 12:00:00 | 100 |
| 12:00:30 | 12:00:30 | 105 |
| 12:00:44 | 12:00:30 | 105 |
| 12:01:15 | 12:01:00 | 113 |
| 12:01:31 | 12:01:30 | 118 |

Each query picks the **latest sample at or before** the query timestamp. The selector does not average across the interval and does not accumulate samples into a new value.

```mermaid
flowchart LR
    S1["12:00:00<br/>100"] --> S2["12:00:30<br/>105"]
    S2 --> S3["12:01:00<br/>113"]
    S3 --> S4["12:01:30<br/>118"]
    Q1["Query<br/>12:00:44"] -.->|"selects latest sample before query"| S2
    Q2["Query<br/>12:01:15"] -.->|"selects latest sample before query"| S3
```

**Display caveat:** line-charting tools may connect two points on a chart, looking like a straight segment between two timestamps. That is **UI rendering**; the instant selector itself does not interpolate a value of 109 at 12:00:45 when neighboring samples are 105 and 113.

## 5. Where do instant queries and range queries differ?

Prometheus has two ways to evaluate queries via the API:

- **Instant query:** evaluates a PromQL expression **once at a single timestamp**, e.g., `12:00:44`.
- **Range query:** evaluates **the same expression multiple times** at evenly spaced timestamps from `start` to `end` per the `step` parameter.

A range query **does not change the definition of an instant selector**. At **each step**, if the expression contains an instant selector, it again picks the latest valid sample at that step.

Using section 4's raw data, a range query with `step=15s` may produce:

| Step timestamp | Selected raw sample | Instant selector value |
| --- | --- | ---: |
| 12:00:30 | 12:00:30 | 105 |
| 12:00:45 | 12:00:30 | 105 |
| 12:01:00 | 12:01:00 | 113 |
| 12:01:15 | 12:01:00 | 113 |
| 12:01:30 | 12:01:30 | 118 |

**Why can a chart have two identical points?** The range query runs at 12:00:30 and 12:00:45, yet in between the scraper recorded no new sample, so both steps pick the same 12:00:30 raw sample.

### 5.1. Distinguishing query `step` from `scrape_interval`

If Prometheus scrapes every 30 seconds while Grafana sends a range query with a 10-second step, there can be **multiple display points repeating the same raw sample**. Reducing `step` to 1 second does not generate a million observations from the application; it only increases how many timestamps PromQL evaluates.

If Grafana sets `step` to 2 minutes, results become sparser, even though Prometheus stored samples every 30 seconds. To observe short fluctuations, ensure both **scrape interval** and **query resolution** are appropriate; adjusting only one side may not suffice.

### 5.2. Sample API calls for verification

Instant query at an ISO 8601 timestamp:

```bash
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=http_requests_total{job="checkout"}' \
  --data-urlencode 'time=2026-12-06T12:00:45Z'
```

Range query:

```bash
curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=http_requests_total{job="checkout"}' \
  --data-urlencode 'start=2026-12-06T12:00:00Z' \
  --data-urlencode 'end=2026-12-06T12:02:00Z' \
  --data-urlencode 'step=15s'
```

Timestamps and labels in these commands are examples; results only appear if a real server holds data at those timestamps. The `Z` suffix denotes UTC; pay attention to timezones when comparing with timestamps displayed in Grafana or application logs.

**Easy mistake in returned JSON:** a range query usually attaches the **step timestamp** to result entries. That **does not prove the raw sample was scraped right at the step**. If you need the raw sample timestamp chosen by an instant selector, use `timestamp()` as shown in section 8.

## 6. Staleness: why does a series vanish **before** lookback expires?

**Lookback is only part of the story.** Prometheus has a mechanism to mark a series **stale** when a source stops exposing a metric, a scrape fails, or a target is removed from collection. A staleness marker indicates that the old value **should no longer be considered current**.

Suppose:

```text
12:00:00  queue_depth{queue="critical"} 7
12:00:30  queue_depth{queue="critical"} 8
12:01:00  stale marker (metric no longer returned by target)
12:01:30  instant query queue_depth
```

Even though the `12:00:30` sample is only **1 minute** before the query timestamp, the instant selector **does not** go back to grab 8 once it hits the stale marker at 12:01:00. The result is usually **no element**. If a new valid sample later arrives for the same series, the series can reappear.

```mermaid
flowchart TD
    Q[Instant selector at timestamp t] --> F{Sample before / at t?}
    F -->|No| N[Do not return series]
    F -->|Yes| S{Latest sample is stale marker?}
    S -->|Yes| N
    S -->|No| L{Sample within lookback?}
    L -->|No| N
    L -->|Yes| R[Return latest sample]
```

The diagram summarizes the behavior observed when an instant selector encounters data and markers while searching; exact details of when markers are written depend on how the target was lost and the Prometheus version.

### 6.1. Active target but failed scrape

If a target remains in the scrape pool yet its latest scrape fails, Prometheus typically records:

```promql
up{job="checkout",instance="checkout-1:8080"}
```

with value **0** for the failed scrape. The exporter's business metrics may be marked stale and disappear from instant queries shortly afterward, even though earlier samples are still within the 5-minute lookback.

Do not infer:

> "If `up=0`, old metrics will definitely keep being returned for 5 minutes."

When a stale marker exists, that statement is false.

### 6.2. Target disappears from service discovery

When a Pod is deleted or a target is dropped by relabeling, Prometheus stops scheduling scrapes for it. Writing stale markers for the old series can **lag behind** the moment the target disappeared (in some situations by roughly a couple of scrape intervals). If Prometheus restarts before markers are written, lookback serves as a fallback to stop showing old samples after a period.

Therefore:

- **`up=0`:** usually indicates the target is still managed, yet the latest scrape failed.
- **Missing `up` for an instance:** the target may no longer be retained by discovery, the series became stale, or there was never a sample.
- **Missing business metric:** could be caused by scrape failure, instrumentation dropping the metric, target disappearance, or lookback expiration; multiple sources must be checked.

To know whether the monitored replica count is sufficient, compare **Status → Targets**, service discovery, and workload state sources (e.g., Kubernetes/kube-state-metrics). Counting `sum(up)` alone does not reliably detect targets dropped from discovery.

### 6.3. Distinguishing stale markers from retention expiration

Staleness **does not immediately delete** old data points from TSDB. You can still view history with an appropriate time-range query as long as data remains within retention, even if a current instant query returns no series. Retention decides how long historical data stays on disk; lookback/staleness decides which sample counts as current at an evaluation timestamp.

## 7. Instant selector vs range selector `metric[10m]`

An **instant selector**:

```promql
queue_depth{job="queue-exporter"}
```

returns at most one valid sample per series per lookback. A **range selector**:

```promql
queue_depth{job="queue-exporter"}[10m]
```

selects **samples within the 10-minute window** preceding and including the evaluation timestamp, without applying the instant selector's "keep only one latest sample" rule. A range vector contains multiple samples, suited for time-series analysis functions.

For a standard range selector, the interval is **left-open, right-closed**: a sample right at `t - 10m` is excluded, while a sample at `t` is included. A 7-minute-old sample **can appear in** `metric[10m]` even when an instant selector with a 5-minute lookback **does not** select it.

### 7.1. `last_over_time()` is not equivalent to default lookback

```promql
last_over_time(queue_depth{job="queue-exporter"}[10m])
```

This function picks **the latest sample in the 10-minute range** for each series. Suppose the last normal sample was at 12:00:00, and the query runs at 12:07:00:

- `queue_depth` may **not appear** because the last sample is past the 5-minute default lookback.
- `last_over_time(queue_depth[10m])` can still return the old value from **12:00:00**, because 7 minutes is still inside the 10-minute range.

That is not necessarily a bug; the query asked a **different** question: "what was the last sample in the past 10 minutes?" instead of "which sample is still considered current?".

**Risk:** if you substitute `last_over_time(metric[1h])` for an instant metric in health alerts, you can show "still has data" far too long after the exporter stopped. When displaying last values for historical analysis, pair them with **sample age** and clearly separate stale data from current values.

### 7.2. `present_over_time()` and `absent_over_time()`

```promql
present_over_time(queue_depth{job="queue-exporter"}[10m])
```

Returns **1 for series that have at least one sample** in the range; it does not state that the most recent scrape succeeded.

```promql
absent_over_time(queue_depth{job="queue-exporter"}[10m])
```

Returns a signal when **there are no matching samples across the entire window**. This checks for no data over a duration, rather than merely seeing an empty instant vector at a single point in time.

If a job has multiple instances, `absent_over_time(metric{job="..." }[10m])` may **not alert** when only one instance disappears while other instances still emit samples. To detect loss per instance, you need an **expected instance set** from discovery/workload state or specific target labels and matching presence checks.

### 7.3. `rate()` and `increase()` require multiple samples

```promql
rate(http_requests_total{job="checkout"}[5m])
```

`rate()` uses **samples in the range vector** to estimate counter rate per second and handles observed counter resets. For float counters, **at least two samples** in the window are required to compute a rate. If a target scrapes every 5 minutes and you query `rate(...[1m])`, many timestamps will lack enough samples, even though an instant selector can still return the latest counter value.

In operations, the `rate()` window generally needs to be long enough relative to `scrape_interval`; a rule of thumb is starting at **at least roughly four times the interval** and tuning for smoothness and alert responsiveness. That is a range-selection heuristic, not the same concept as lookback delta.

### 7.4. Stale markers in range vectors

Functions operating on range vectors normally inspect **actual data samples in the span** and do not treat a stale marker as a normal float value. Thus a stale marker can make an **instant selector empty**, while `last_over_time(metric[10m])` still finds an actual sample before the marker if it falls within the range.

That is why you should not diagnose "Prometheus resurrected stale data" solely from a `last_over_time` output: the two expressions have different sample selection rules.

## 8. Inspecting original timestamps with `timestamp()` and `time()`

To tell whether a displayed value is a fresh sample or an old one, you can use:

```promql
timestamp(queue_depth{job="queue-exporter"})
```

The `timestamp()` function on an instant vector returns **the timestamp of the sample the selector picked**, in Unix epoch seconds. When querying at a timestamp that does not coincide with a scrape, that timestamp can be **older than the query time**.

```promql
time()
```

The `time()` function returns the **evaluation timestamp** of the PromQL expression in Unix epoch seconds. Hence one way to check **sample age**:

```promql
time() - timestamp(queue_depth{job="queue-exporter"})
```

For example, querying at 12:00:40 with latest raw sample at 12:00:30 → **10 seconds**. Querying at 12:02:00 when latest sample is still 12:00:30 → **90 seconds**, assuming no stale marker and still within lookback.

**Two important caveats:**

- Once an instant selector returns an **empty vector** (due to staleness or exceeding lookback), `timestamp(...)` also returns no element for that series. A sample-age check like `time() - timestamp(metric) > 120` cannot by itself detect every case where a series vanished completely: if there is no series, **there is no element left to compare**.
- The timestamp of a value in **`query_range` JSON output** is normally the **step** timestamp, not the timestamp `timestamp()` returns for the raw sample used at that step. Distinguish these two time layers before concluding "the sample was collected right at the step".

### 8.1. Example of diagnosing a lagging metric

Suppose you need to inspect sample age for a service:

```promql
time() - timestamp(app_pending_jobs{service="checkout"})
```

Some elements may show ages of 5–30 seconds, while another shows 170 seconds. This is a signal to investigate scrape interval differences, exporter data drops, or exporter-emitted timestamps.

If an instance does not appear, simultaneously inspect:

```promql
up{job="checkout"}
```

and **Status → Targets** plus discovery sources. `up` itself is a scrape-status metric generated by Prometheus; the timestamp age of `up` does not necessarily equal the age of business metrics if the exporter attaches its own timestamps.

## 9. Exporter timestamps and `honor_timestamps`

Normally, when an exporter provides no explicit timestamp, Prometheus attaches an appropriate collection timestamp during the scrape. However, an exposition format may contain source-supplied timestamps; how Prometheus handles them depends on `honor_timestamps` and ingestion behavior.

For example, an exporter recovers from cache and repeatedly serves samples with timestamps **10 minutes old**. The HTTP scrape can still succeed, while an instant selector at the current time **cannot find a sufficiently fresh sample**. The outcome may be:

- `up=1` because fetching the endpoint succeeded.
- Business metrics missing from instant queries because sample timestamps fall outside lookback.
- A historical range query can still locate the old samples if ingested.

This differs from an HTTP timeout and from a target dropped by relabeling. Setting `honor_timestamps: false` so Prometheus ignores exporter timestamps can be an option **only when consistent with metric semantics**; do not arbitrarily overwrite old event timestamps with scrape time and treat stale data as current state.

Do not reuse the exact same timestamp repeatedly for samples with changing values if doing so violates TSDB ingestion constraints. Inspect error logs and internal metrics when duplicate timestamp or out-of-order sample errors occur.

## 10. `offset`, `@`, and lookback: changing the **timestamp used to pick samples**

A selector with `offset` reads data at a past time relative to the evaluation timestamp:

```promql
queue_depth{job="queue-exporter"} offset 1h
```

If the query is evaluated at 13:00:00, that selector searches for samples around **12:00:00**, still applying valid sample selection within lookback **measured from the shifted timestamp**. `offset 1h` **does not** mean "extend the last value for 1 hour".

A common pattern:

```promql
sum(rate(http_requests_total{job="checkout"}[5m]))
/
sum(rate(http_requests_total{job="checkout"}[5m] offset 1h))
```

This compares the near-current request rate with the rate 1 hour earlier. The `[5m]` window and `offset 1h` carry two distinct meanings: **range length** and **how far back the selector's evaluation timestamp is shifted**.

### 10.1. `@` fixes the timestamp for a selector

```promql
queue_depth{job="queue-exporter"} @ 1609746000
```

`1609746000` is an **illustrative** Unix timestamp. The selector is evaluated at this fixed timestamp, even if the enclosing expression is queried from another time. Special forms `@ start()` or `@ end()` pin the timestamp to the start/end of a range query:

```promql
queue_depth{job="queue-exporter"} @ end()
```

When analyzing query-time semantics, explicitly note **which timestamp is used for each selector**. A range query dashboard with many steps whose selector is pinned with `@ end()` can return the same source value at every step, making viewers think the data never changed.

## 11. Configuring lookback and limits to consider

Default Prometheus flag:

```text
--query.lookback-delta=5m
```

This is a **Prometheus process flag**, not a field under `global:` in `prometheus.yml`. Do not configure it like this:

```yaml
# Invalid: this is NOT a global option in prometheus.yml.
global:
  query.lookback-delta: 10m
```

Some newer API versions support a per-query `lookback_delta` request parameter:

```bash
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=queue_depth{job="queue-exporter"}' \
  --data-urlencode 'lookback_delta=10m'
```

This illustrative command requests a 10-minute lookback **for that query**, if the running server version supports the parameter. Check the API docs for your exact version and system configuration permissions.

**Do not mechanically raise lookback** to "fix" an empty dashboard:

- If scrape interval is too large, the solution may be **scraping more frequently** or building a pipeline suited to slow sources.
- If a target was removed from discovery, raising lookback does not recreate the target.
- If a staleness marker exists, raising lookback will not make an instant selector ignore the marker to revive old values.
- If an exporter keeps returning overly old timestamps, raising lookback can hide the fact that data is no longer current.
- Long lookback can increase lookup work, alter alert outcomes, and cause viewers to mistake stale values for current status.

Adjust only after measuring the root cause and clearly defining what "value is still fresh" means for each metric group.

## 12. Commonly confused operational scenarios

| Symptom | Likely valid explanation | How to distinguish |
| --- | --- | --- |
| Graph has flat segments between scrapes | Multiple steps pick the same raw sample | Compare `time()` with `timestamp(metric)` |
| Instant query disappears after a few minutes | Latest sample exceeded lookback, no marker | Check last sample time and delay |
| Metric disappears right after one failed scrape | Staleness marker | Check `up`, scrape error, timeline |
| `up=0` while business metric does not appear | Scrape failed, business series became stale | Check Status → Targets and exporter logs |
| No `up=0` for deleted replica | Target left discovery/scrape pool | Compare active targets with expected replica count |
| `last_over_time(metric[1h])` has data yet instant metric is empty | Range function reads historical samples; instant selector does not treat sample as current | Check `timestamp(metric)` when present and raw range |
| Scrape `up=1` yet other metrics empty | Stale exporter timestamp, meter not yet emitted, or metric relabel drop | Check `/metrics` body, timestamps, config, and series |
| Alert fires briefly then resolves when source disappears | Expression becomes an empty vector rather than continuing to return matching samples | Design dedicated no-data/scrape alerts and suitable `absent_over_time` |
| `rate(...[1m])` empty while instant metric still shows | Only one sample in range, insufficient to compute float counter rate | Increase window for enough samples, check scrape interval |
| Grafana shows current timestamp yet TSDB table shows old sample timestamp | Result timestamp is the evaluation step | Query `timestamp(metric)` to find raw sample time |

### 12.1. Do not use `or vector(0)` to hide missing targets

A common pattern:

```promql
sum(rate(http_requests_total{job="checkout"}[5m])) or vector(0)
```

This expression can be helpful when **it is explicitly defined that having no series equals 0 traffic** on an aggregate chart. However, if every target is dropped from discovery, it still produces a **normal-looking 0**, hiding data loss. Do not use this trick by default for SLIs, health alerts, or error ratios, where "unknown" and "zero errors" are two different states.

### 12.2. Query-time sample selection cannot fix mixed-source labels

If two application instances are scraped through a shared load balancer and both get labeled `instance="checkout-lb"`, the instant selector sees only a single mixed series. Lookback cannot tell which backend a sample came from. To fix this, scrape **each instance individually** preserving identifying labels; then use `sum by (...)` in PromQL to aggregate intentionally.

## 13. 7-step workflow to investigate a missing or lagging metric

Suppose Grafana stops displaying `app_pending_jobs` for several minutes. Proceed in order:

1. **Identify evaluation time:** instant table at current time or historical range query? Check timezone, `start/end/step`, `offset`, and `@` if present.
2. **Query the raw selector:** run `app_pending_jobs{job="queue-exporter"}`, comparing the current result with the timestamp right before data disappeared.
3. **Check sample age:** run `time() - timestamp(app_pending_jobs{job="queue-exporter"})`. If no series exists, use a range query like `last_over_time(...[15m])` to locate the most recent historical sample.
4. **Check scrapes:** inspect `up{job="queue-exporter"}`, `scrape_duration_seconds`, and error messages in **Status → Targets**.
5. **Check discovery:** if targets are missing, inspect service discovery and target relabeling, comparing against expected instance count. Do not treat `up=0` and missing `up` as the same phenomenon.
6. **Check exposition/ingest:** hit the endpoint from the appropriate network; see whether the metric is still emitted by the exporter, has explicit timestamps, metric relabeling, or duplicate/out-of-order errors.
7. **Decide the fix:** restore the target/exporter, adjust scrape cadence, fix timestamps/labels, or adjust query/range if requirements were genuinely wrong. Only change `--query.lookback-delta` with clear evidence and rationale.

### 13.1. Diagnostic query set

```promql
# Target scrape status
up{job="queue-exporter"}
```

```promql
# Currently active business series
app_pending_jobs{job="queue-exporter"}
```

```promql
# Sample age of currently present series, in seconds
time() - timestamp(app_pending_jobs{job="queue-exporter"})
```

```promql
# Latest value within 15 minutes, possibly stale historical data
last_over_time(app_pending_jobs{job="queue-exporter"}[15m])
```

```promql
# Were any samples seen in the last 15 minutes?
present_over_time(app_pending_jobs{job="queue-exporter"}[15m])
```

```promql
# No samples at all for the selector across the full 15 minutes
absent_over_time(app_pending_jobs{job="queue-exporter"}[15m])
```

If a PromQL UI rejects comment lines, paste only **the expression part**, omitting lines starting with `#` in the examples.

## 14. Hands-on exercises: calculate by hand then verify on Prometheus

### 14.1. Exercise A — picking the latest sample

Assume 5-minute lookback, no stale markers:

```text
queue_depth{queue="urgent"}
11:50:00 -> 3
11:51:00 -> 5
11:52:30 -> 8
11:54:00 -> 6
```

Predict the instant selector result at:

1. 11:51:30
2. 11:53:00
3. 11:55:00
4. 12:00:00

**Answer:**

| Query timestamp | Selected sample | Result |
| --- | --- | --- |
| 11:51:30 | 11:51:00 | **5** |
| 11:53:00 | 11:52:30 | **8** |
| 11:55:00 | 11:54:00 | **6** |
| 12:00:00 | 11:54 sample is past 5 minutes | **No element** |

There is no interpolation step. An instant query at 11:53:00 does not average 11:52:30 and 11:54:00.

### 14.2. Exercise B — stale marker beats lookback

Suppose:

```text
12:00:00  connection_pool_active 10
12:01:00  connection_pool_active 12
12:01:30  stale marker
12:02:00  instant query
```

**Question:** Does the query at 12:02:00 return 12? Why?

**Answer:** **No.** The 12:01:00 sample is only 1 minute old, yet the 12:01:30 marker indicates the series is no longer considered current. Lookback does not reach back past the marker for an old sample.

**Follow-up question:** Can `last_over_time(connection_pool_active[5m])` at 12:02:00 return 12?

**Answer:** **Possibly yes**, because the function works on actual samples inside the 5-minute range and can pick the 12:01:00 sample; that does not prove the value 12 is current.

### 14.3. Exercise C — range query with step smaller than scrape

Suppose scrapes occur at:

```text
12:00:00 -> 100
12:00:30 -> 110
12:01:00 -> 125
```

A range query evaluates the instant selector at steps 12:00:00, 12:00:15, 12:00:30, 12:00:45, 12:01:00.

**Answer in order:** 100, 100, 110, 110, 125. There are five query result points even though TSDB holds only three raw samples; no two new samples were emitted by the exporter at 12:00:15 and 12:00:45.

### 14.4. Exercise D — comparing instant, `last_over_time`, and `rate`

Suppose a counter has samples:

```text
12:00:00 -> 100
12:01:00 -> 120
Afterward no samples or stale markers.
```

At 12:08:00 with 5-minute lookback:

1. `http_requests_total`: **no element**, because the latest sample is 7 minutes old.
2. `last_over_time(http_requests_total[10m])`: can return **120**, because the 12:01 sample falls within 10 minutes.
3. `rate(http_requests_total[5m])`: **insufficient samples**, because range 12:03–12:08 does not contain two samples.
4. `absent_over_time(http_requests_total[5m])`: can return **1** for absence across the range, with labels produced by the selector/function.

**Explanation:** the first three expressions read different types and windows; you cannot simply swap `metric` for `last_over_time(metric[10m])` and treat it as restoring current state.

### 14.5. Exercise E — designing an alert for missing metrics

A dashboard displays:

```promql
app_pending_jobs{job="queue-exporter"}
```

The team wants an alert when **there are no `app_pending_jobs` samples at all for 10 minutes**, not when the gauge value equals 0.

Suitable expression for the **whole selector**:

```promql
absent_over_time(app_pending_jobs{job="queue-exporter"}[10m])
```

However, if the job has multiple instances, the expression may not fire when **just one instance** disappears. When monitoring per instance, you need an expected target/replica set and an appropriate reconciliation rule. You cannot fully deduce the list of instances that ought to exist solely from a set of series that have already disappeared.

## 15. Key summary to remember

| Question | Answer |
| --- | --- |
| Which sample does an instant selector pick? | **The latest sample no later than the evaluation timestamp**, close enough per lookback and not excluded by staleness |
| Default lookback? | **5 minutes**, adjustable via flag and corresponding API parameter |
| Is lookback the same as retention? | **No**: lookback determines the current sample; retention keeps history |
| Does a range query compute differently from an instant query? | **No** in PromQL semantics: it repeats evaluation at multiple `step`s |
| Does a small `step` create extra scrape samples? | **No**; multiple steps may pick the same TSDB sample |
| Is there interpolation between two scrapes? | **No for standard instant selectors** |
| What does a stale marker do? | Can make a series **disappear before lookback expires** |
| Are `up=0` and absent `up` the same? | **No**: scrape failure differs from a target no longer in data/discovery |
| Is `last_over_time(metric[10m])` the same as `metric`? | **No**: the function can pull a 10-minute-old sample even when the instant selector is empty |
| How do you inspect the age of the selected sample? | `time() - timestamp(metric)`, though it cannot catch already-vanished series |

**Core message:** Prometheus does not need a sample at every single second a user queries. Instant selectors use **the latest valid past sample** to bridge the gap between collection cadence and evaluation cadence. However, lookback is only a search bound: **staleness markers**, target loss, and exporter timestamps determine whether that data still means "current". To debug accurately, examine **query time, raw timestamp, scrape schedule, stale markers, and selector type** rather than merely increasing lookback duration.

### Official references

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vector selectors, lookback, staleness, `offset`, `@`, and query-time semantics.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/api/v1/query_range`, `time`, `start/end/step`, and `lookback_delta`.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `timestamp()`, `time()`, `last_over_time()`, `present_over_time()`, `absent_over_time()`, `rate()`.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): meaning of `job`/`instance` labels and the `up` metric.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_interval`, `scrape_timeout`, service discovery, and target relabeling.
