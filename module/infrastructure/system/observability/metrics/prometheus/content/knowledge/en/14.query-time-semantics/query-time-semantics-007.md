# Using `offset` and the `@` Operator to View or Compare Data at Another Time

## 1. Why does evaluation time matter in PromQL?

When opening a Grafana dashboard and choosing "Last 6 hours", you often think Prometheus simply fetches data from the past six hours. Yet in PromQL there are two distinct concepts:

- **Expression evaluation time**: the timestamp at which Prometheus computes a query result, e.g., 10:00 or 10:05.
- **Data selection time**: the timestamp or time range of samples selected as input to the calculation.

By default, the two are tied together: at each step of a chart, Prometheus selects samples near that evaluation timestamp. However, when you need to view yesterday's values, compare traffic against a week ago, or pin a chart at a historical point, you must actively shift the **data selection timestamp** using:

- The `offset` modifier: shifts the sample selection point backward or forward by a **relative duration**.
- The `@` modifier: pins the sample selection point at an **absolute timestamp** or at the `start()`/`end()` bounds of the query.

This lesson belongs to the **Query Time Semantics** chapter in the **OBSERVABILITY_METRICS_PROMETHEUS** module. This knowledge continues Prometheus operations from scraping, service discovery, relabeling, and label design through PromQL queries, recording/alerting rules, TSDB, Grafana, performance, and cardinality. In operations, comparing the wrong timestamps can make you misjudge the impact of a deployment or write alerts misaligned with SLOs.

### After this lesson, you can

1. Explain how Prometheus reads samples at timestamp T and range selector data windows.
2. Write `offset 5m`, `offset 1d`, `offset 1w`, including `offset -5m` when genuinely needed.
3. Use the `@ <Unix timestamp>` operator to reproduce data at a known timestamp.
4. Use `@ start()` and `@ end()` properly in range queries without confusing them with X-axis transforms.
5. Understand combining `offset` and `@`, as well as syntax constraints of both modifiers.
6. Compare request rate, error ratio, and latency across current and historical windows.
7. Distinguish stale data, missing data, lookback delta, staleness, and series whose labels changed.
8. Test queries in Prometheus/Grafana before putting them into dashboards or alerts.

## 2. Foundations: instant queries, range queries, and data windows

### 2.1. Instant query evaluates at one timestamp

Suppose you run:

~~~promql
up{job="checkout"}
~~~

in the Prometheus UI and the evaluation timestamp is **10:00:00**. Prometheus searches for the latest qualifying `up` sample at or before 10:00:00 for each series.

By default, an *instant vector selector* looks for the latest sample within the **lookback delta** (typically 5 minutes, configurable), while obeying staleness rules. This is not value interpolation between two scrapes.

A series has samples:

~~~text
09:59:20  up=1
09:59:35  up=1
09:59:50  up=1
10:00:05  up=0
~~~

At 10:00:00, a normal instant selector picks the **09:59:50** sample, value **1**; the 10:00:05 sample lies in the future relative to evaluation time so it is not used yet.

### 2.2. Range vector selector fetches a historical span

Example:

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

When evaluated at **10:00**, the `[5m]` range selector grabs samples in the **5-minute window ending at 10:00**. `rate()` uses those samples to estimate per-second counter increase rate, handling resets and boundary extrapolation per Prometheus's algorithm.

This differs from:

~~~promql
http_requests_total{job="checkout"}
~~~

which only picks the single latest sample per series within lookback.

### 2.3. Range query is multiple evaluations along a time axis

A query via `/api/v1/query_range` or a Grafana dashboard typically evaluates **the same expression at multiple timestamps**:

~~~text
Chart timeline: 09:00 ---- 09:05 ---- 09:10 ---- ... ---- 10:00
                eval T1    eval T2    eval T3             eval Tn
~~~

At each step, the expression is computed again. Results carry timestamps matching **each evaluation step**, even though selectors inside the expression may read data from other times via `offset` or `@`. Distinguishing this is key to not misreading charts.

## 3. The `offset` modifier: shifting the data read window relatively

### 3.1. Basic syntax

~~~promql
# Read the current value of each series.
up{job="checkout"}

# Read each series' value 5 minutes earlier.
up{job="checkout"} offset 5m

# Read the rate of the 5-minute window ending 1 hour ago.
rate(http_requests_total{job="checkout"}[5m] offset 1h)

# Read the rate of the corresponding window one week ago.
rate(http_requests_total{job="checkout"}[5m] offset 1w)
~~~

Common duration units in PromQL include `ms`, `s`, `m`, `h`, `d`, `w`, `y`. `d` and `w` are **fixed durations**, not algorithms picking "previous business day" or "same local clock hour" accounting for DST.

### 3.2. What happens to timestamp T?

If the expression is evaluated at 10:00:

| Expression | Selected data timestamp/range |
| --- | --- |
| `up` | Near 10:00, per lookback |
| `up offset 5m` | Near 09:55, per lookback |
| `up offset 1h` | Near 09:00, per lookback |
| `rate(requests_total[5m])` | Window ending 10:00 |
| `rate(requests_total[5m] offset 1h)` | Window ending 09:00, roughly 08:55–09:00 |
| `rate(requests_total[1h] offset 1d)` | One-hour window ending around 10:00 yesterday |

~~~mermaid
flowchart TB
    T["Evaluation time T = 10:00"]
    A["requests_total[5m]<br/>09:55 → 10:00"]
    B["requests_total[5m] offset 1h<br/>08:55 → 09:00"]
    C["requests_total[1h] offset 1d<br/>09:00 → 10:00 yesterday"]
    T --> A
    T --> B
    T --> C
~~~

The diagram illustrates **window placement**. Selector ranges follow Prometheus's own boundary rules; do not rely on samples always existing right on both boundary timestamps.

### 3.3. `offset` does not bring historical data into the current TSDB

Prometheus **does not copy or rewrite historical data** just because you run a query with `offset`. The modifier only changes **which timestamp is read** during query evaluation.

Consequences:

- Historical data must still exist in TSDB or the remote backend the datasource queries.
- If data has expired past retention, `offset 30d` can return an empty result.
- If the label schema changed last week, current results and `offset 1w` results may belong to different label sets.
- Adding `offset` does not alter the real time of an event or the original scrape timestamp.

### 3.4. Placing `offset` in the right syntactic position

The `offset` modifier attaches directly to an **instant vector selector, range vector selector, or subquery**, not arbitrarily after a completed function call.

~~~promql
# Correct:
http_requests_total{job="checkout"} offset 1h

# Correct:
rate(http_requests_total{job="checkout"}[5m] offset 1h)

# Correct: shift the range vector's window, then compute rate.
sum by (service) (
  rate(http_requests_total[5m] offset 1d)
)

# Wrong (not a valid offset position on a function expression):
# rate(http_requests_total[5m]) offset 1h
# sum(rate(http_requests_total[5m])) offset 1d
~~~

To shift **the entire output of a computed expression**, you may need a **subquery** or must place the modifier on the relevant input selectors; you cannot move `offset` after an arbitrary expression and expect it to shift every part.

### 3.5. Negative offset: reading data after the evaluation timestamp

PromQL supports negative `offset`:

~~~promql
up{job="checkout"} offset -5m
~~~

It reads at **T + 5 minutes** instead of T − 5 minutes. This is useful when **evaluating a timestamp in the past** and wanting to inspect data at a later timestamp for before/after comparison.

For example: evaluating at 09:00 with `offset -5m` reads near 09:05, provided 09:05 data already exists in the backend.

If you query "right now" with `offset -5m`, the read timestamp lies **in the future relative to the present**, so normally there are no samples. This is not forecasting; Prometheus does not generate future data.

## 4. The `@` operator: pinning a query at an absolute timestamp

### 4.1. Unix timestamp syntax

`@` specifies the **data retrieval timestamp** in **Unix timestamp seconds**. Example:

~~~promql
# Timestamp 2024-01-01 00:00:00 UTC.
up{job="checkout"} @ 1704067200

# Request rate in the 5 minutes ending at that timestamp.
rate(http_requests_total{job="checkout"}[5m] @ 1704067200)
~~~

The timestamp can be seconds with fractional decimals. **Do not pass milliseconds** from JavaScript's `Date.now()` directly into `@`: that value is **1,000 times** larger than Unix seconds.

Example converting from epoch milliseconds in JavaScript:

~~~javascript
const timestampSeconds = Math.floor(Date.now() / 1000);
~~~

This code illustrates timestamp calculation; to reproduce data, you typically use a **fixed recorded timestamp** rather than calling `Date.now()` on every run.

### 4.2. How does it differ from choosing Time in the UI?

If you run an instant query:

~~~promql
up{job="checkout"}
~~~

and set the API/UI evaluation time to 2024-01-01 00:00 UTC, the entire expression evaluates at that timestamp.

By contrast:

~~~promql
up{job="checkout"} @ 1704067200
~~~

pins only **this selector** to the specified timestamp. Other selectors in the same expression can still read data at the active evaluation time.

Example:

~~~promql
up{job="checkout"} - up{job="checkout"} @ 1704067200
~~~

When run at the present time, the left side looks at current data while the right side looks at the sample near 2024-01-01 per lookback. Both sides undergo vector matching by labels; series missing on either side do not contribute to the difference.

**Warning:** `up` is a 0/1 gauge, so differences of 1, 0, or −1 can carry scrape-status meaning; for cumulative counters, **do not subtract two counter snapshots directly** to infer long-term throughput without accounting for resets.

### 4.3. `@` does not mean "fetch only a sample with this exact timestamp"

An instant selector at `@ 1704067200` picks **the latest sample at or before the timestamp** per lookback and staleness rules, without requiring the scraper to emit a sample on that exact second.

Example:

~~~text
23:59:45  up=1
00:00:00  no scrape at this exact second
00:00:15  up=0
~~~

At `@ 1704067200` (00:00:00 UTC), the selector can return **1** from 23:59:45. The 00:00:15 sample lies after the timestamp and is not considered.

If the series lacks a sample close enough to the timestamp or was stale, the result can be empty. Thus distinguishing **value 0** from **missing series** remains crucial in historical analysis.

## 5. `@ start()` and `@ end()` in range queries

### 5.1. Two special timestamps

Besides numeric Unix timestamps, the `@` modifier supports:

- `start()`: the **start** timestamp of the range query.
- `end()`: the **end** timestamp of the range query.

For an **instant query**, both `start()` and `end()` resolve to the **instant query's evaluation timestamp**.

Suppose Grafana runs a range query from 09:00 to 10:00 with a 5-minute step. Consider three expressions:

~~~promql
# Each point reads the value at that point's timestamp.
up{job="checkout"}

# Every point reads the value at 09:00.
up{job="checkout"} @ start()

# Every point reads the value at 10:00.
up{job="checkout"} @ end()
~~~

On the chart:

| X-axis timestamp | `up` | `up @ start()` | `up @ end()` |
| --- | --- | --- | --- |
| 09:00 | Value at 09:00 | Value at 09:00 | Value at 10:00 |
| 09:05 | Value at 09:05 | Value at 09:00 | Value at 10:00 |
| 09:10 | Value at 09:10 | Value at 09:00 | Value at 10:00 |
| … | … | Same pinned 09:00 data | Same pinned 10:00 data |
| 10:00 | Value at 10:00 | Value at 09:00 | Value at 10:00 |

**Important:** `@ start()` and `@ end()` do not change where points are displayed on the X-axis; they pin the **data read timestamp** of the selector. Therefore the exact same value can repeat across every step of the chart, often appearing as a horizontal line.

### 5.2. One application: comparing each point against the start-of-range value

Suppose you want to see the current request rate relative to the request rate at the start of the dashboard window:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
-
sum by (service) (
  rate(http_requests_total[5m] @ start())
)
~~~

Meaning:

- Left side: at each range query step, computes the request rate using the 5-minute window ending at that step.
- Right side: at every step, computes the request rate of the **same 5-minute window ending at the range query's start time**.
- The result is the absolute difference in requests/second relative to the chart's starting baseline, per `service`.

At the first step, the difference is usually near 0 when both sides share the same sample set. Subsequent steps reflect divergence from baseline. If a service lacked data at the start of the span, that series may **fail to match the baseline** and drop out of the result.

### 5.3. Why can `@ end()` be misleading?

Example:

~~~promql
rate(http_requests_total[5m] @ end())
~~~

In a range query, every point inspects the **same 5-minute window ending at `end`**. It is **not** a graph of how the rate changed across the selected span.

Use it when you genuinely want a **fixed reference point at the end of the span**, such as comparing each timestamp against "end-of-period level". Do not use it in place of a normal historical query to plot trends.

### 5.4. Shifting a chart window in Grafana vs pinning `@`

If you want to overlay "today" and "yesterday" lines on the same X-axis, `offset 1d` usually expresses this far more naturally than `@ end()`: at **each step**, `offset` reads the corresponding window from yesterday, showing historical variation over time. By contrast, `@ end()` pins to a single timestamp.

## 6. Combining `@` and `offset`

### 6.1. Can they be used together?

Yes. PromQL allows both modifiers on the same selector or subquery:

~~~promql
http_requests_total{job="checkout"} @ 1704067200 offset 5m
~~~

And in reversed order:

~~~promql
http_requests_total{job="checkout"} offset 5m @ 1704067200
~~~

Both forms have the **exact same meaning**: read the value **5 minutes before timestamp 1704067200**, i.e., timestamp 1704066900.

This is especially important: **the order in which `@` and `offset` appear does not change the timestamp calculation**. Do not assume "offset after `@` is the only valid form", or "`@` applies to the offset result"; the two modifiers combine to determine the read timestamp.

### 6.2. Mental model via formula

Let:

- `T`: current query evaluation timestamp.
- `A`: fixed timestamp in the `@` modifier, if present.
- `Δ`: positive offset; if no offset is present, `Δ = 0`.

The end timestamp of the data selection window is generally understood as:

~~~text
Without @:     data_time = T - Δ
With @ A:      data_time = A - Δ
~~~

If `Δ` is negative, subtracting a negative shifts the read timestamp to a **later** time.

For a range selector `[W]`, data is fetched over an interval of length `W` **ending at `data_time`**. For an instant selector, Prometheus picks the latest sample at or before `data_time` per lookback/staleness.

### 6.3. Example with `start()` and offset

~~~promql
rate(http_requests_total[5m] @ start() offset 1d)
~~~

In a range query starting at 09:00 today, every step reads the **5-minute window ending at 09:00 yesterday**. The result is a **fixed** baseline, not a varying traffic line from 09:00 yesterday to 10:00 yesterday.

Compared with:

~~~promql
rate(http_requests_total[5m] offset 1d)
~~~

The second expression selects the 5-minute window **corresponding to each step of yesterday's chart**, suitable for comparing hourly traffic profiles.

## 7. Comparing now against yesterday and last week

### 7.1. Comparing request rate at the same clock hour

Suppose counter metric `http_requests_total` has label `service`. Current query:

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Querying the corresponding time frame **24 hours earlier**:

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m] offset 1d)
)
~~~

Both results still render on the **current evaluation time axis** when run as a range query. Semantically, the `offset 1d` line shows historical values shifted in **plot position**, without altering original sample timestamps in TSDB.

### 7.2. Absolute difference

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
-
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m] offset 1d)
)
~~~

Example at 10:00:

~~~text
checkout: today 120 requests/s
checkout: yesterday 100 requests/s
=> difference = +20 requests/s
~~~

If the result is negative, current traffic is lower than at the same time yesterday.

**Label matching requirement:** both sides of the subtraction are instant vectors. PromQL matches by corresponding label sets; using identical `sum by (service)` ensures consistent `service` keys. If the `service` label was renamed or completely absent in the past, series will not match and the result may be empty.

### 7.3. Percentage change vs baseline

~~~promql
100 *
(
  sum by (service) (
    rate(http_requests_total{job="checkout"}[5m])
  )
  -
  sum by (service) (
    rate(http_requests_total{job="checkout"}[5m] offset 1d)
  )
)
/
clamp_min(
  sum by (service) (
    rate(http_requests_total{job="checkout"}[5m] offset 1d)
  ),
  1e-9
)
~~~

This formula calculates percentage increase/decrease relative to the historical baseline. `clamp_min(..., 1e-9)` avoids division by 0, yet **does not make the percentage meaningful if historical traffic was near 0**.

In production dashboards, add a **sufficient baseline condition** or display "insufficient data to compare" when baseline is 0/absent. For example, keep only services whose baseline exceeds 5 requests/s:

~~~promql
(
  (
    sum by (service) (rate(http_requests_total{job="checkout"}[5m]))
    -
    sum by (service) (rate(http_requests_total{job="checkout"}[5m] offset 1d))
  )
  /
  sum by (service) (rate(http_requests_total{job="checkout"}[5m] offset 1d))
)
and on(service)
(
  sum by (service) (
    rate(http_requests_total{job="checkout"}[5m] offset 1d)
  ) > 5
)
~~~

The result is a fractional change ratio (e.g., `0.2` is +20%), without multiplying by 100 in the second formula. The `and` operator checks **presence** of right-side series filtered by `> 5`; it does not treat a sample of 0 as boolean false.

### 7.4. Comparing the same hour one week ago

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[10m])
)
-
sum by (service) (
  rate(http_requests_total{job="checkout"}[10m] offset 1w)
)
~~~

Compared with yesterday, `offset 1w` often fits services with **day-of-week** traffic cycles. However, keep in mind:

- `1w` is exactly **7 × 24 hours**, not an algorithm for "same weekday same local clock hour".
- Holidays, marketing campaigns, outages, or seasonal schedule shifts can make historical baselines unrepresentative.
- Some timezones have **daylight saving time (DST)**, so "same local hour" can drift when using fixed 24-hour/7-day spans.
- If an application was first deployed three days ago, `offset 1w` has no data to compare against.

## 8. Practical examples: p95 latency and error rate

### 8.1. Comparing p95 via classic histogram

Suppose a Java Spring Boot application emits a **classic histogram** `http_server_requests_seconds_bucket` with labels `service` and `le`.

Current p95 by service:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

p95 at the same timestamp one hour ago:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket[5m] offset 1h)
  )
)
~~~

p95 difference:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
-
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket[5m] offset 1h)
  )
)
~~~

The output unit is **seconds**, not percent. Both sides must share the `service` label after `histogram_quantile()` to match properly.

**Note:** the difference between two p95 values is the difference between **two quantiles**, not the percentage of requests that became slower. Do not average per-Pod p95 values to infer service-wide p95; aggregate buckets by `service,le` first and then compute the quantile.

If using **native histograms**, aggregation syntax and metric names can differ; verify sample type/Prometheus version rather than assuming the classic histogram query above applies to every project.

### 8.2. Comparing HTTP error rates

Current 5xx ratio:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

5xx ratio at the same timestamp yesterday:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m] offset 1d)
)
/
sum by (service) (
  rate(http_requests_total[5m] offset 1d)
)
~~~

Both formulas require care when **no 5xx series exists** on one side. In PromQL, having no series after `sum by (service)` **does not automatically equal 0 errors**; if you need to show a 0 error ratio when a service has traffic but no 5xx series yet, build a fallback aligned to the denominator's label set.

One combined approach when the metric covers one service or you have a consistent label schema:

~~~promql
(
  sum by (service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  or on(service)
  (
    0 * sum by (service) (
      rate(http_requests_total[5m])
    )
  )
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

The `0 * total traffic` term creates 0 **for services that have total traffic**, and `or on(service)` supplies 0 only when no matching 5xx series exists. It **cannot** invent a series for a service missing telemetry entirely; monitor missing data separately.

When comparing current error rates against history, ensure **both sides** have appropriate no-errors/no-data handling before taking the difference.

## 9. Limits of historical data: lookback delta, staleness, and retention

### 9.1. Offset cannot rescue deleted data

Suppose you query:

~~~promql
up{job="checkout"} offset 60d
~~~

If Prometheus retains only 15 days of data, requesting 60 days ago normally returns **no samples**. Likewise, `@` cannot access timestamps outside retention unless you query a backend with sufficient retention.

If Grafana uses another datasource (local Prometheus Server, Thanos/Mimir/Cortex/VictoriaMetrics...), historical span and certain implementation details may differ. Identify **which backend actually executes PromQL** and what data it still holds.

### 9.2. Instant vector selectors use lookback delta

Example:

~~~promql
temperature_celsius{job="sensor"} @ 1704067200
~~~

An instant selector does not scan all of history to find "the last time data ever existed before this timestamp" even if hours earlier. It requires a sample close to the timestamp within lookback delta (usually 5 minutes) and not marked stale.

By contrast:

~~~promql
max_over_time(temperature_celsius{job="sensor"}[1h] @ 1704067200)
~~~

reads data over the **one-hour window ending at 1704067200**, which can find a sample older than 5 minutes if it falls inside that window and qualifies. The two expressions serve different purposes:

- Instant selector: "near that exact moment" state per lookback.
- Range function: aggregation across the entire specified historical window.

### 9.3. Staleness does not mean 0

When a target stops being scraped and leaves the target list, Prometheus marks its series **stale** to stop treating old samples as current data. Instant selector output can disappear after a staleness event.

Therefore:

~~~promql
up{job="checkout"} offset 1h
~~~

can:

- Return 1 if an hour ago the target was scraping successfully.
- Return 0 if the target was known yet failing scrapes at that timestamp.
- Return empty if the target was absent/stale or had no samples within lookback.

When comparing past vs present, these three outcomes **cannot be collapsed** simply into 0/1.

### 9.4. `@` pins the read time but does not force series to exist

At a very old timestamp, a series might have had different labels, a different metric name, or never existed. For example:

~~~text
Last week: http_requests_total{service="checkout",instance="pod-old"}
Now:       http_requests_total{service="checkout",instance="pod-new"}
~~~

Subtracting directly per instance:

~~~promql
rate(http_requests_total[5m])
-
rate(http_requests_total[5m] offset 1w)
~~~

usually fails to match `instance` if the Pod was renamed. When the goal is comparing **service-wide**, aggregate across dynamic labels:

~~~promql
sum by (service) (rate(http_requests_total[5m]))
-
sum by (service) (rate(http_requests_total[5m] offset 1w))
~~~

This enables per-service comparison, though it does not solve cases where **the `service` name itself changed**, or where metric names differ between instrumentation versions. Standardize label schemas, use recording rules, or build a verified migration strategy.

## 10. Distinguishing `offset`, `@`, `time()`, and `timestamp()`

These four tools are time-related yet serve distinct purposes.

| Tool | Purpose | Example |
| --- | --- | --- |
| `offset 1h` | Shifts the selector's data read point back by one hour | `up offset 1h` |
| `@ 1704067200` | Pins the selector at a Unix timestamp | `up @ 1704067200` |
| `time()` | Returns the **evaluation** timestamp of the expression, in Unix seconds | `time() - process_start_time_seconds` |
| `timestamp(v)` | Returns the timestamp of the corresponding float sample in instant vector `v` | `timestamp(up)` |

### 10.1. `time()` does not shift with `offset`

Suppose a query is evaluated at 10:00:

~~~promql
time() - timestamp(up{job="checkout"} offset 1h)
~~~

Meaning:

- `time()` still represents **10:00**.
- `timestamp(up offset 1h)` is the actual timestamp of the `up` sample chosen **near 09:00**.
- The difference can be roughly **3,600 seconds**, plus the gap between 09:00 and the selected scrape.

Do not conclude `time()` also shifted to 09:00. The `offset`/`@` modifiers attach to **selectors/subqueries**, and do not automatically alter the evaluation time of every function in the expression.

### 10.2. When to use `timestamp()` for diagnosis?

Example:

~~~promql
timestamp(up{job="checkout"} @ 1704067200)
~~~

The result shows the actual timestamp of the selected sample, which can be **smaller** than 1704067200 because scrapes do not necessarily happen on that exact pinned second.

This helps explain why a selector at a fixed timestamp returned a value from the prior scrape. For certain sample types/operations, results also depend on how functions handle floats or histograms; prioritize checking input sample values and types.

### 10.3. Do not substitute `timestamp(metric)` for business time

With Pushgateway, a batch job can push results at 02:00 and the gateway serves the same value until 10:00. When Prometheus scrapes at 10:00, `timestamp(metric)` usually reflects the **10:00 scrape sample**, not when the batch finished.

Business timestamps should be exposed as gauges like `batch_last_run_timestamp_seconds` or via Pushgateway's dedicated `push_time_seconds` metric. Those are **values holding Unix time**, not the technical timestamp of the sample.

## 11. Precautions when using `@` and `offset` in recording/alerting rules

### 11.1. Alerting when traffic drops sharply compared to last week

Suppose `http_requests_total` has label `service`. You want to alert when current traffic drops by more than 50% compared to the same time a week ago, **only when baseline exceeds 5 requests/s**.

~~~yaml
groups:
  - name: checkout-traffic-history
    interval: 1m
    rules:
      - alert: CheckoutTrafficDropVsLastWeek
        expr: |
          (
            sum by (service) (
              rate(http_requests_total{job="checkout"}[5m])
            )
            <
            0.5 * sum by (service) (
              rate(http_requests_total{job="checkout"}[5m] offset 1w)
            )
          )
          and on(service)
          (
            sum by (service) (
              rate(http_requests_total{job="checkout"}[5m] offset 1w)
            ) > 5
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Traffic for {{ $labels.service }} dropped vs last week"
          description: "Current traffic < 50% of one-week-ago baseline for at least 10 minutes."
~~~

**Explanation:**

- Both sides of the comparison produce instant vectors keyed by `service`.
- The right side uses `offset 1w` to obtain last week's same-hour baseline.
- `and on(service)` keeps results only when the baseline **truly exceeds 5 requests/s**.
- Writing `<` **without `bool`** is right for alerting because it filters out non-violating series.
- `for: 10m` requires the expression to stay satisfied across the specified span, rather than changing the `[5m]` read range.

**Limitation:** if all current metrics for a service vanish, the left expression can be empty and not alert. Add independent alerts for `up==0`, lost targets/telemetry, or zero traffic with suitable logic. An incident coinciding with a different holiday period may require a more flexible baseline.

### 11.2. Why shouldn't you pin an old timestamp in a long-lived rule?

Example:

~~~promql
rate(http_requests_total[5m] @ 1704067200)
~~~

If placed inside a recording rule running every minute, the selector always reads **the same data at 2024-01-01**. A new output may be recorded on each rule evaluation, yet its value **never advances with real time**. It is not a "one day ago right now" baseline; it is a **permanently frozen** baseline.

In rules needing a sliding comparison, prefer `offset 1d` or `offset 1w` and confirm retention is long enough. Use fixed-timestamp `@` in retrospective analyses, incident studies, or when you genuinely want a fixed baseline and understand its impact.

### 11.3. Risks from data delay, scrapes, and query load

When comparing with `offset`, you read **at least two data spans** and often run multiple aggregations. If the query runs over many high-cardinality series, latency and scanned data volume can rise.

- Use recording rules for repeated complex rate/aggregation calculations where needed, remembering that recording rules emit new series rather than deleting raw ones.
- Do not omit `job`, `service`, or cluster partitioning labels if doing so causes the query to accidentally scan all workloads.
- Review scrape interval, Grafana step, and rate windows; windows too small relative to scrape interval will miss samples.
- With remote storage, verify the backend supports history/retention at both windows.
- Use `query_range` with a sensible step; do not drop `step` to tiny values when only a 24-hour report is needed.

## 12. Testing with the Prometheus API and Grafana

### 12.1. Running the same expression at two evaluation times

Before using `offset`, you can call the instant query API with the `time` parameter:

~~~bash
# Query timestamp pinned at 2024-01-01 00:00:00 UTC.
curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=1704067200'
~~~

This changes the **evaluation time of the whole query**. Compare with `up{job="checkout"} @ 1704067200` run at the current time: in the second case only the selector carrying `@` is pinned, while other parts can still use the active evaluation time.

The API example assumes Prometheus is accessible on loopback and still holds data at the requested timestamp.

### 12.2. Running verification queries

In the Prometheus UI in Table mode, compare:

~~~promql
# Data at the evaluation timestamp.
up{job="checkout"}

# Data at 1 hour prior.
up{job="checkout"} offset 1h

# Data at an absolute Unix timestamp.
up{job="checkout"} @ 1704067200

# Actual timestamp of the sample selected at the absolute timestamp.
timestamp(up{job="checkout"} @ 1704067200)

# Current 5-minute rate.
rate(http_requests_total{job="checkout"}[5m])

# 5-minute rate ending one hour ago.
rate(http_requests_total{job="checkout"}[5m] offset 1h)
~~~

These examples **do not guarantee data** on every system. If your environment was not running in 2024, `@ 1704067200` will be empty. When testing for real, use a timestamp within retained data that has corresponding samples.

### 12.3. Visualizing in Grafana

One panel can plot two lines:

~~~promql
# Query A: current traffic over time.
sum by (service) (rate(http_requests_total{job="checkout"}[5m]))
~~~

~~~promql
# Query B: traffic at corresponding timestamps 24 hours earlier.
sum by (service) (rate(http_requests_total{job="checkout"}[5m] offset 1d))
~~~

Set legends like `current - {{service}}` and `previous day - {{service}}` to avoid confusing the two lines. Query B is plotted on the **current time axis** along the panel's evaluation steps yet reads samples from yesterday; label it clearly as **axis-shifted history for comparison**.

Grafana also has built-in panel/time-shift features. Distinguish **datasource/panel time shift** from PromQL's `offset` modifier: both shift data backward, so applying both together can accidentally double-shift. When debugging, inspect the **actual query sent to the backend** and its time range.

### 12.4. Controlled test scenario

A brief procedure:

1. Pick a steadily scraped counter metric with at least one week of history if testing `offset 1w`.
2. Evaluate the expression without modifiers over a 1-hour span.
3. Add `offset 1h` and observe the curve changing along the same steps.
4. Substitute `@ start()` for `offset` and observe the baseline pinned across all points.
5. Try `@ end()`; confirm every point reads the same end-of-period window.
6. Compare `rate(...[5m])` and `rate(...[5m] offset 1h)`; inspect labels used for matching.
7. View the expression in Table mode when data is absent; distinguish empty from 0.
8. Check query load and latency before placing into a high-refresh-rate panel.

## 13. Common errors and troubleshooting

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| `offset 1w` query has no data | Retention shorter than one week, newly created series, or old labels differed | Check retention, when metric started, and label schema |
| Entire `@ end()` chart is a horizontal line | Selector pinned at end of range query | Use `offset` if you want a historical profile varying per step |
| `@ start()` returns the exact same value across points | Data pinned to start of span | Expected semantics; switch to selector without `@` to plot trends |
| Using `@` with a 13-digit number yields empty | Passed epoch milliseconds instead of seconds | Divide ms timestamp by 1000 |
| `rate(metric[5m]) offset 1d` parse error | Placed `offset` after the function call | Write `rate(metric[5m] offset 1d)` |
| Today-minus-yesterday difference is empty | Current and historical labels do not match | Aggregate to stable keys like `service` and inspect each side alone |
| Data looks current despite `offset` | Misread legend/time axis, compared when flat, or confused with panel time shift | Inspect actual query sent, timestamps, and selection span |
| `up offset 1h` returns 1 even though target is currently down | One hour ago target was healthy | Compare with current `up`; `offset` does not reflect current health |
| Query `@ A` picks sample a few seconds before A | Instant selector picks latest sample in lookback | Inspect `timestamp(metric @ A)` |
| Expression returns No data instead of 0 | Series absent/stale, mismatch, or missing samples in window | Check Targets, TSDB, and each query branch; use `absent()` when needed |
| Traffic drop alert does not fire when service loses all telemetry | No current vector to compare against history | Design separate alert for lost targets/telemetry |
| Tiny baseline makes % change huge | Dividing by a near-zero number | Add a minimum traffic condition |
| Week-over-week comparison shifts by "local clock hour" | `offset` is a fixed duration, unaware of calendars/DST | Define reference timezone and handle at the appropriate analysis layer |
| Current and old p95 lack matching labels | Service label or bucket aggregation changed | Standardize labels, use consistent `sum by(service,le)` |
| Query very slow after adding `offset` | Reads multiple spans, high-cardinality URI/user_id labels | Reduce source cardinality, filter labels, use sensible recording rules |
| `time()` unchanged after adding `offset` to selector | `time()` uses evaluation time, unaffected by that `offset` | Use `timestamp(selector)` to inspect selected sample time |

An effective diagnostic technique is to run **each side** of a comparison expression first, verify labels, values, and real timestamps, and only then combine both sides with `-`, `/`, or comparison operators.

## 14. Self-check exercises with answers

### Exercise 1 — Shifting the data read timestamp

Suppose the query evaluates at 14:00 and the expression is:

~~~promql
rate(api_requests_total[10m] offset 2h)
~~~

Which data window is read?

**Answer:** the 10-minute window ending around **12:00**, i.e., roughly **11:50–12:00** the same day.

### Exercise 2 — Understanding `@`

Given the expression:

~~~promql
up{job="checkout"} @ 1704067200
~~~

What time is timestamp 1704067200, and must a sample exist at that exact timestamp?

**Answer:** 2024-01-01 00:00:00 UTC. No, an instant selector can pick the latest sample **before or at** that timestamp within lookback if not stale.

### Exercise 3 — Combining modifiers

Do these two expressions have the same meaning?

~~~promql
http_requests_total @ 1704067200 offset 1h
http_requests_total offset 1h @ 1704067200
~~~

**Answer:** Yes, both read at 1704067200 − 3600 = **1704063600**, or 2023-12-31 23:00:00 UTC. Modifier order does not change this timestamp.

### Exercise 4 — `start()` and `end()`

A range query runs from 09:00 to 10:00. Does the expression:

~~~promql
rate(http_requests_total[5m] @ start())
~~~

fetch different windows at 09:05 and 09:55?

**Answer:** No. Both steps fetch the 5-minute window ending at **09:00**, because `start()` pins to the start of the range query.

### Exercise 5 — Present vs past comparison

Write an expression computing the request rate difference by `service` compared to one day ago.

**Answer:**

~~~promql
sum by (service) (rate(http_requests_total[5m]))
-
sum by (service) (rate(http_requests_total[5m] offset 1d))
~~~

Both sides must have data and share the `service` label at comparison time.

### Exercise 6 — Missing data and mismatched labels

Suppose last week a series had `instance="pod-abc"`, while today it has `instance="pod-xyz"`. Why can `rate(metric[5m]) - rate(metric[5m] offset 1w)` return empty?

**Answer:** This is an operation between two instant vectors; PromQL matches by label sets. Two different `instance` values do not match. If the goal is comparing the whole service, apply `sum by(service)` on both sides and confirm the `service` name is stable.

### Exercise 7 — Does negative offset forecast?

Does an instant query at "now":

~~~promql
up offset -10m
~~~

forecast the target's state 10 minutes from now?

**Answer:** No. It merely requests data **10 minutes in the future relative to evaluation time**. Because future data does not exist yet, the result is normally empty. Negative offset is useful when evaluating a historical timestamp and wanting to read data **later than that timestamp**.

### Exercise 8 — Fixing a wrong alert

An engineer uses:

~~~promql
sum by(service)(rate(http_requests_total[5m] offset 1w)) > 100
~~~

to alert on "current traffic exceeds 100 requests/s". What is wrong?

**Answer:** The expression checks **traffic from one week ago**, not current traffic. Remove `offset 1w` if the goal is monitoring current levels; keep `offset` only as the baseline term when designing a comparison alert.

### Exercise 9 — Distinguishing `time()` from an old sample

Suppose you evaluate at 10:00 and `metric offset 1h` picks a sample at 08:59:50. Expression:

~~~promql
time() - timestamp(metric offset 1h)
~~~

returns roughly how many seconds?

**Answer:** About **3,610 seconds**, not 10 seconds, because `time()` is 10:00 while the sample's timestamp is 08:59:50.

## 15. Checklist before production use

- [ ] Clearly know whether the query evaluates at an instant time or across a `query_range` span.
- [ ] Know `offset` shifts the read timestamp relative to each evaluation step.
- [ ] Know `@` pins the read timestamp absolutely or at `start()`/`end()`.
- [ ] Use epoch **seconds**, not confusing them with milliseconds.
- [ ] Place modifiers directly after a valid selector/range selector/subquery.
- [ ] When combining `@` and `offset`, confirm the final timestamp is A − Δ.
- [ ] Understand `@ start()` and `@ end()` create a fixed baseline across a range query.
- [ ] Do not confuse the dashboard's time axis with raw sample timestamps.
- [ ] Preserve `rate()` semantics for counters; do not subtract counter snapshots arbitrarily.
- [ ] Aggregate on stable labels when comparing current vs historical data, avoiding ephemeral Pod IDs.
- [ ] Verify historical data remains within backend retention.
- [ ] Check lookback, staleness, and missing data; do not treat No data as 0.
- [ ] Do not divide by a near-zero baseline for percentage change without a guard.
- [ ] Do not use a fixed timestamp in sliding alert/recording rules unless intentional.
- [ ] Have independent alerts for scrape failures, lost targets, or missing telemetry.
- [ ] When using Grafana time shift, avoid accidentally combining it with `offset` and double-shifting.
- [ ] Assess impact on query load, TSDB, remote storage, and cardinality.
- [ ] Reconcile results in Table, Graph, and API before deploying alerts.

**Core takeaway:** `offset` shifts **the data read timestamp relatively** to each evaluation time; `@` pins **the data read timestamp at an absolute point** or at a range query boundary. Neither modifies raw TSDB data nor fabricates samples when data is missing. To reliably compare present against history, simultaneously choose appropriate windows, maintain stable labels, verify retention/staleness, and understand how PromQL matches vectors before writing alerts or dashboards.

## References

- [Prometheus — PromQL basics: offset, @, instant/range vectors](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — PromQL operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — PromQL functions: rate, timestamp, histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — HTTP API: query and query_range](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/)
