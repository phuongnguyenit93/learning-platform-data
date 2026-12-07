# Time Ranges, Evaluation Timestamps, and Window Boundary Sample Selection Rules

## Lesson Objectives

Two queries using the same metric and the same `[5m]` window can still return different results just because the **evaluation timestamp shifts by a few seconds**. A sample whose timestamp lies exactly on the **left boundary** may be excluded, while a sample exactly on the **right boundary** is kept. A value that looks fresh in Grafana can actually be an older sample Prometheus retrieved within the lookback window. These details determine the correctness of `rate()`, `increase()`, alerts, and dashboards.

This lesson belongs to the **Query Time Semantics** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, connecting scraped time-series data, target discovery, and relabeling with PromQL, recording/alerting rules, TSDB, and Grafana. The focus is not general PromQL syntax, but **exactly which timestamp is evaluated and which samples are selected**.

After this lesson, you can:

1. Distinguish scrape time, sample timestamp, evaluation timestamp `T`, window `[d]`, and display `step`.
2. Explain the `(T−d, T]` window rule in Prometheus 3.x and predict which samples are inside/outside the window.
3. Distinguish an instant selector with **lookback**, a range selector, an HTTP instant query, an HTTP range query, and a subquery.
4. Analyze staleness, missing data, and boundary samples when targets disappear or scrapes fail.
5. Explain why `rate()` and `increase()` are not always subtracting two points and dividing by the exact window length.
6. Use `offset`, `@`, `start()/end()`, and subqueries without conflating timestamps.
7. Write verification queries using `count_over_time`, `timestamp`, `time()`, and the API; design sensible windows for Grafana/rules.

> **Version scope:** The left-open, right-closed boundary rule in this lesson is aligned with **Prometheus 3.x**, specifically the 3.16 documentation and 3.0 migration guide. Prometheus 2.x previously had different boundary behavior when a timestamp matched the left boundary; when comparing historical results, you must confirm which query engine version is running.

## 1. Five time concepts that are very easy to confuse

A Prometheus system has multiple time axes coexisting.

| Concept | Notation/example | Meaning |
|---|---|---|
| **Scrape interval** | `15s` | How often Prometheus schedules fetching metrics from a target |
| **Sample timestamp** | `12:04:45.000Z` | Timestamp attached to the value stored in TSDB |
| **Evaluation timestamp** | `T = 12:05:00Z` | Timestamp at which PromQL is asked to compute a result |
| **Selector range** | `metric[5m]` | Data window relative to the selector's evaluation timestamp |
| **Query range step** | `step=30s` | Interval between evaluations of the root expression when graphing |

Two distinct times are especially important:

- **Sample timestamp:** accompanies the observation. Usually Prometheus attaches the timestamp at scrape time; some sources can emit explicit timestamps depending on protocol/configuration.
- **Evaluation timestamp T:** decided by the HTTP API, Grafana, inner expression, or rule scheduler. An instant query at 12:05:07 can pick a sample scraped at 12:05:00; the two timestamps **do not have to coincide**.

`scrape_interval` is not `step`. You can scrape every 15 seconds while Grafana queries every 60 seconds, or scrape every 30 seconds while plotting with a 5-second step. A step smaller than the interval typically creates multiple evaluation points reusing the same latest sample; it **does not cause Prometheus to scrape extra data**.

### 1.1. A timeline to use throughout the lesson

Suppose a counter has one sample exactly every minute, all in UTC:

| Sample timestamp | Value of `demo_requests_total` |
|---|---:|
| 12:00:00 | 100 |
| 12:01:00 | 110 |
| 12:02:00 | 130 |
| 12:03:00 | 135 |
| 12:04:00 | 150 |
| 12:05:00 | 160 |
| 12:06:00 | 175 |

These values are purely **illustrative data**, not a pre-existing series on the reader's Prometheus. They help calculate by hand what gets selected; the output of `rate()`/`increase()` also depends on interpolation/extrapolation algorithms.

~~~mermaid
flowchart LR
    A["12:00<br/>100"] --> B["12:01<br/>110"]
    B --> C["12:02<br/>130"]
    C --> D["12:03<br/>135"]
    D --> E["12:04<br/>150"]
    E --> F["12:05<br/>160"]
    F --> G["12:06<br/>175"]
~~~

In the diagram above, the time labels are sample timestamps; connecting lines only illustrate observation order, **not implying that Prometheus automatically interpolates a continuous curve between samples**.

## 2. Range selector: left-open, right-closed boundary

For the expression:

~~~promql
demo_requests_total[5m]
~~~

evaluated at timestamp `T`, Prometheus 3.x selects samples with timestamp `t` satisfying:

\[
T-5\,\mathrm{minutes} \;<\; t \;\leq\; T
\]

In general:

\[
\boxed{\text{Range}(T,d)=(T-d,\;T]}
\]

- **At exactly `T−d`:** the sample is **not selected**.
- **Slightly after `T−d`:** the sample **can be selected**.
- **At exactly `T`:** the sample **is selected**.
- **After `T`:** the sample is **not selected** for that selector.

### 2.1. Boundary table you can calculate by hand

Using the sample table from section 1:

| Evaluation timestamp | `[5m]` window | Selected samples | Sample count |
|---|---|---|---:|
| `T=12:05:00` | `(12:00:00, 12:05:00]` | 12:01, 12:02, 12:03, 12:04, 12:05 | **5** |
| `T=12:05:30` | `(12:00:30, 12:05:30]` | 12:01, 12:02, 12:03, 12:04, 12:05 | **5** |
| `T=12:06:00` | `(12:01:00, 12:06:00]` | 12:02, 12:03, 12:04, 12:05, 12:06 | **5** |
| `T=12:00:00` | `(11:55:00, 12:00:00]` | Only 12:00 in the illustrative dataset | **1** |

At `T=12:05:00`, the sample at exactly **12:00:00** is excluded even though it is exactly 5 minutes away from T. This is why many people expect `[5m]` to "grab all six samples from 12:00 to 12:05", yet in Prometheus 3.x the result has only **five samples**.

### 2.2. Distinguishing the chart view span from a range selector

If Grafana is viewing from 12:00 to 12:05, that does not mean the `metric[5m]` selector for every point reads the same 12:00–12:05 segment.

For example, a `query_range` has timestamps:

~~~text
T0 = 12:00, T1 = 12:01, ... , T5 = 12:05
~~~

At `T1=12:01`, `metric[5m]` reads `(11:56,12:01]`. At `T5=12:05`, it reads `(12:00,12:05]`. Each point on the graph is **a separate evaluation**.

### 2.3. Key change from Prometheus 2.x to 3.x

The Prometheus 3.0 migration guide explicitly states: **range selectors and lookback** now use **left-open, right-closed** windows; previously they were **closed on both ends**.

In older versions, when samples were 1 minute apart and aligned exactly with `[5m]` boundaries, a query could receive **six** samples. In 3.x, the sample on the left boundary is excluded, so you receive **five** samples in the corresponding regular case.

The impact is often easiest to spot in **subqueries**, because subquery timestamps and resolutions easily align exactly. You should not treat this sample count difference as TSDB data loss; often it is simply **the query engine's sample selection rule changing**.

### 2.4. Window length is not sample count

If scraping every 15 seconds, a 5-minute window of a steady series may contain around **20 samples**. However, that is not a fixed guarantee:

- Scrape timeouts/failures create gaps.
- Exporters with explicit timestamps or ingest delays.
- Targets discovered late or disappearing.
- A series starting to appear only after the app serves its first request.
- Subquery resolution and sample timestamps not being synchronized.

Therefore, do **not** define `[5m]` as "always fetch 20 samples" or "always fetch 21 samples". It is a **condition on timestamps**, not an operator fetching `N` elements.

## 3. Instant selector: fetching one sample via lookback

Unlike a range selector, an **instant vector selector** such as:

~~~promql
demo_requests_total
~~~

semantically returns only **one sample per series** at the evaluation timestamp. However, that sample may have **been scraped before T**. Prometheus usually looks for **the latest sample at or before T**, provided the sample is still within the **lookback delta** and the series has not been marked stale.

The default lookback is **5 minutes**; it can be changed with the `--query.lookback-delta` flag or the `lookback_delta` parameter per API query.

Example at `T=12:05:30`, from section 1's table:

~~~text
Selected sample: 12:05:00, value 160
Evaluation timestamp: 12:05:30
Sample age at T: 30 seconds
~~~

There is no sample at 12:05:30, yet the instant selector can still return 160. This is intentional behavior so series with staggered scrape times can still be aggregated at the same timestamp T.

### 3.1. Lookback boundary in Prometheus 3.x

If lookback delta is `5m`, a sample at **exactly `T−5m`** is excluded under the left-open, right-closed rule. For example, if there is only one sample at 12:00:00:

| T | Age of 12:00:00 sample | Selectable via 5m lookback? |
|---|---:|---|
| 12:04:59 | 4m59s | Yes, if no stale marker/other exclusion |
| 12:05:00 | Exactly 5m | **No** |
| 12:05:01 | 5m01s | No |

Do not increase lookback just to "force data to stay visible forever" when a source has failed. Overly long lookback causes dashboards to display stale values as current and can keep gauge-based alerts from reflecting fresh telemetry.

### 3.2. time() and timestamp() answer two different questions

~~~promql
time()
~~~

Returns the **Unix timestamp of evaluation timestamp T** as a scalar. With an API range query, `time()` changes at each evaluation step.

~~~promql
timestamp(demo_requests_total)
~~~

Returns the timestamp of the sample selected by the selector (numeric Unix seconds, per label set), **not simply T**. If the latest sample was selected at 12:05:00 and T=12:05:30, then `timestamp(...)` reflects 12:05:00.

To show the age of the sample the instant selector is using:

~~~promql
time() - timestamp(demo_requests_total)
~~~

The result is in **seconds**. Note that this is **the age of the sample's timestamp in TSDB**, not necessarily the age of the underlying content at the source if an exporter returns stale cached data while receiving a fresh scrape timestamp.

### 3.3. Dates, timezones, and units

- The Prometheus API accepts RFC3339 (e.g., `2026-12-06T12:05:00Z`) or Unix timestamps in **seconds**.
- Timestamps inside PromQL, such as from `time()` and `timestamp()`, also use **Unix seconds**.
- In Grafana, timestamps may be **displayed in the viewer's timezone**, while Prometheus's sample selection relies on absolute timestamps, independent of display formatting.
- `5m` in PromQL is **300 seconds**, `1h` is **3600 seconds**, `1d` is **24 hours**; do not confuse a 24-hour duration with a "calendar day" which can vary in some timezones due to DST.

To debug exact-boundary timestamps, prefer writing **UTC timestamps with the Z suffix** and testing the same expression at exact T, rather than comparing screenshots across two different timezones.

## 4. Staleness: why is a sample still in TSDB yet invisible to an instant query?

Prometheus marks a series **stale** if a metric previously appeared and is no longer returned by the target, or if the target is removed from discovery. After the stale marker, an instant selector **will not return the old sample** as a current value.

Example:

~~~text
12:03:00  queue_depth{queue="payments"} = 8
12:04:00  queue_depth{queue="payments"} = 9
12:04:45  series marked stale by Prometheus
12:05:00  instant query queue_depth{queue="payments"} → no element
~~~

The stale timestamp in this example is **for logical illustration**; it does not guarantee Prometheus writes a stale marker exactly 45 seconds after the last sample in all conditions.

### 4.1. No series, value 0, and NaN are three different things

| State | What does an instant query see? | Meaning |
|---|---|---|
| A sample equal to `0` | Vector element present, value 0 | An observed value equal to 0 |
| No valid sample found | Empty vector for that series | Metric missing, lost, or past lookback |
| Series is stale | Does not pick sample before stale marker as "latest" | Metric/target stopped appearing per staleness rules |
| Numeric sample is `NaN` | Sample has value NaN where applicable | Undefined data; not synonymous with absent |
| Target's `up=0` | Series `up` exists and equals 0 | Scrape of a known target failed |

A dashboard that "casts all no-data to 0" can hide alerts. For instance, losing a queue metric does not prove the real queue is empty.

### 4.2. Range selectors and stale markers

Range selectors used in `*_over_time` functions typically **ignore stale markers** and can still read real samples prior to the marker if they lie inside the window. Thus it can happen that:

- `queue_depth` (instant selector) returns no element at T because the series is stale.
- `last_over_time(queue_depth[5m])` still returns an **old value** within the 5 minutes before T.

This is not a contradiction: the two expressions have **different data selection rules**. `last_over_time` takes the last sample in the range window, not a guarantee that the source was active at T. When using it to build alerts, constrain source age or check presence separately rather than treating it as proof of freshness.

### 4.3. Exporters setting their own timestamps

Some exporters attach **explicit timestamps** to samples; staleness behavior for such series can differ. Per Prometheus documentation, series that stop appearing sometimes retain their last value for the lookback duration before disappearing, depending on `track_timestamps_staleness` and ingestion behavior.

Therefore, if two exporters stop emitting a metric at the same time yet one dashboard loses its series earlier than the other, inspect **source-provided timestamps**, scrape settings, and staleness before assuming PromQL is "adding wrong".

## 5. HTTP instant query and query_range: which evaluation timestamps are generated?

### 5.1. Instant query: evaluating one timestamp T

HTTP API:

~~~text
GET /api/v1/query?query=<PromQL>&time=<timestamp>
~~~

Example from an environment able to reach Prometheus:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=demo_requests_total' \
  --data-urlencode 'time=2026-12-06T12:05:30Z' \
  http://localhost:9090/api/v1/query
~~~

Prometheus evaluates the expression **once at 12:05:30 UTC**. When `time` is omitted, the API uses the server's current time when handling the query. The command is illustrative only: the metric `demo_requests_total` **does not exist by default** unless you instrument/ingest test data yourself.

### 5.2. query_range: multiple instant queries, not a root range vector

HTTP API:

~~~text
GET /api/v1/query_range?query=<PromQL>&start=<T0>&end=<Tend>&step=<d>
~~~

In the API, `start` and `end` are **inclusive**: if an evaluation timestamp falls exactly on start or end, it is included. Actual timestamps are generated as `start + k×step` with non-negative integer `k` and timestamp not exceeding `end`.

Number of timestamps for positive step:

\[
N=\left\lfloor\frac{T_{\mathrm{end}}-T_{\mathrm{start}}}{\mathrm{step}}\right\rfloor+1.
\]

Example:

~~~text
start = 12:00:00
end   = 12:05:00
step  = 2m

Actual timestamps:
12:00:00, 12:02:00, 12:04:00

No 12:05:00 timestamp because it does not lie on start + k×2m.
~~~

`end` is an inclusive bound, but **it does not force an extra final timestamp** if `step` does not evenly divide the start–end span. This is a very easy place to get confused when comparing "the value at 12:05" with a 2-minute-step graph.

Another example:

~~~text
start = 12:00
end   = 12:05
step  = 1m

Timestamps: 12:00, 12:01, 12:02, 12:03, 12:04, 12:05
Total: 6 evaluations.
~~~

All six evaluations use **the same PromQL expression**, but each fetches samples according to its own `T`.

### 5.3. Range queries differ in several ways from range vectors

| What you see | Mechanism | Example |
|---|---|---|
| **Instant vector selector** | Picks one sample/series via lookback at T | `up{job="api"}` |
| **Range vector selector** | Picks samples/series in `(T−d,T]` | `up{job="api"}[5m]` |
| **Range query API** | Generates multiple T values and evaluates root expression each time | `query_range?query=up&step=30s` |
| **Subquery** | Evaluates an inner expression at multiple internal T values, returning a range vector | `(sum(rate(x[5m])))[1h:1m]` |

`query_range` usually returns `data.resultType="matrix"` as JSON because the API packages results across multiple timestamps. That does **not** mean the root PromQL expression must be a range vector: the `query_range` endpoint supports roots of type **scalar or instant vector**.

### 5.4. When step is smaller than scrape interval

Suppose a target is scraped at:

~~~text
12:00:00: up = 1
12:00:30: up = 1
12:01:00: up = 0
~~~

If `query_range(up, step=10s)` runs from 12:00:00 to 12:01:00 with no other stale markers:

| T | Latest selectable sample | Value |
|---|---|---:|
| 12:00:00 | 12:00:00 | 1 |
| 12:00:10 | 12:00:00 | 1 |
| 12:00:20 | 12:00:00 | 1 |
| 12:00:30 | 12:00:30 | 1 |
| 12:00:40 | 12:00:30 | 1 |
| 12:00:50 | 12:00:30 | 1 |
| 12:01:00 | 12:01:00 | 0 |

That does **not** mean Prometheus performed seven scrapes. It evaluated seven times and used three previously ingested source samples.

When metrics look like repeated "stair steps", inspect Grafana's step, scrape interval, and how selectors use lookback before suspecting duplicate data.

## 6. How do functions operating on a range vector handle boundaries?

Some functions only need the samples inside the window, while others like `rate()` use additional **boundary extrapolation** logic.

Using the same counter dataset from section 1, at `T=12:05:00`:

~~~text
Window (12:00, 12:05]:

12:01  110
12:02  130
12:03  135
12:04  150
12:05  160
~~~

### 6.1. Functions operating directly on the sample set

| Expression at T=12:05 | Result on illustrative data | Meaning |
|---|---:|---|
| `count_over_time(demo_requests_total[5m])` | **5** | Five samples in the window |
| `first_over_time(demo_requests_total[5m])` | **110** | Value of the first sample *inside* the window |
| `last_over_time(demo_requests_total[5m])` | **160** | Value of the last sample in the window |
| `min_over_time(demo_requests_total[5m])` | **110** | Minimum selected value |
| `max_over_time(demo_requests_total[5m])` | **160** | Maximum selected value |
| `avg_over_time(demo_requests_total[5m])` | **137** | Arithmetic mean of the 5 values |
| `sum_over_time(demo_requests_total[5m])` | **685** | Sum of the 5 counter values; rarely a useful business metric |
| `changes(demo_requests_total[5m])` | **4** | Four value changes between consecutive samples |
| `present_over_time(demo_requests_total[5m])` | **1** | At least one sample exists in the window |

Average calculation in the table: `(110+130+135+150+160)/5 = 137`.

**Careful with meaning:** `avg_over_time` gives samples **equal weight**; it is not automatically a time-weighted average if spacing between samples is uneven. `sum_over_time` on a cumulative counter is also not the total requests that occurred over 5 minutes; for counters, look at `increase()` or `rate()`.

`present_over_time` returns 1 for series that have samples in the window; it does not fabricate a placeholder series if the metric is completely absent. To check for no series across the entire window, look at `absent_over_time()`.

### 6.2. Missing a sample on the left boundary does not mean rate cannot be computed

In the example:

~~~text
Window start: 12:00:00, value 100 excluded because it lies on the left boundary.
First sample in window: 12:01:00, value 110.
Last sample in window: 12:05:00, value 160.
Observed difference: 160 − 110 = 50 over 4 minutes.
~~~

Because `rate()` also **extrapolates to the boundaries** per Prometheus rules, the average rate can be estimated for the full 5-minute window even though the first sample lies after the left boundary.

For regular 60-second data, a non-resetting counter, and the example values, the typical result of the `rate()` algorithm is:

\[
\mathrm{rate}\approx\frac{50}{240}\approx0{.}2083\ \mathrm{requests/s}
\]

and `increase()` computes approximately:

\[
\mathrm{increase}\approx0{.}2083\times300\approx62{.}5.
\]

The number 62.5 **does not mean half a request event existed**; it is an **estimate** of the increase across the window based on observed samples and extrapolation. Because scrapes rarely align with every boundary, `increase()` on a counter can yield non-integer results.

**Do not unconditionally substitute a formula subtracting two exact start/end values** for PromQL `rate()/increase()`; these functions also account for sample positions, resets, and extrapolation caps.

### 6.3. Why does rate need more than one sample?

A series with only **one sample** in `[5m]` does not provide enough information to compute a slope. With section 1's dataset at `T=12:00`, the window only contains sample 12:00, so:

~~~promql
rate(demo_requests_total[5m])
~~~

lacks enough points to return a rate for the illustrative series, even though `count_over_time(...)` can return **1**. The query may produce no result element; that does **not** mean the rate equals 0.

With subqueries or sparse scrapes, ensure the window contains enough data points under normal conditions and still leaves margin for a few missed scrapes. If a job scrapes every 60 seconds, a `[1m]` window in Prometheus 3.x is unsuitable for `rate()` when data aligns on minute boundaries.

### 6.4. irate and rate look at different parts of the window

`rate()` uses multiple samples in the window to compute the average rate; `irate()` uses **the last two samples** of the counter in the range vector, making it suited for spotting sudden spikes on charts, though usually too noisy for alerts.

For example at 12:05, the last two samples are:

~~~text
12:04  150
12:05  160
~~~

Assuming no reset:

\[
\mathrm{irate}\approx\frac{160-150}{60}=0{.}1667\ \mathrm{requests/s}.
\]

On this dataset, `irate()` ≈0.1667 and `rate()` ≈0.2083 are **not contradictory**: they weight data differently. For a rapidly changing counter, `irate` reacts to the final pair of samples, whereas `rate` smooths across the whole window.

### 6.5. Other functions have their own interpretations

- `increase(counter[5m])`: estimates total increase over 5 minutes; usually understood as `rate(counter[5m]) × 300`, with reset handling and extrapolation.
- `delta(gauge[5m])`: estimates the gauge difference between the start and end of the window, with extrapolation; do not use on counters merely because the output looks like subtraction.
- `idelta(gauge[5m])`: considers the last two samples for the instantaneous difference of a gauge.
- `resets(counter[5m])`: counts counter resets across observed samples; does not prove resets that occurred between scrapes without being observed.
- `avg_over_time(gauge[5m])`: average of gauge **samples**, not a continuous time-weighted average.
- `absent_over_time(metric[5m])`: produces a signal for **absence across the entire window** when no matching series exists.

Some functions with **native histogram samples** have special rules and may drop elements if the window mixes float and histogram samples. Read API annotations before concluding data was lost due to time boundaries.

## 7. An evaluation timestamp can shift time: offset and @

### 7.1. offset shifts the window relative to T

Normally:

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
~~~

At `T=12:05` selects samples in `(12:00,12:05]`.

Adding:

~~~promql
rate(http_requests_total{job="payment-api"}[5m] offset 1h)
~~~

At the same T, the selector reads data in `(11:00,11:05]`. **The root expression is still evaluated at T**; only the data read by that selector is shifted back 1 hour.

This can compare against the same hour yesterday:

~~~promql
sum by (job) (rate(http_requests_total[5m]))
-
sum by (job) (rate(http_requests_total[5m] offset 1d))
~~~

Requirement for the subtraction to produce elements: the two instant vectors after aggregation must match on label sets. If a series did not exist yesterday or a label name changed, an element may be dropped for not matching, not because the difference equals 0.

### 7.2. offset must be placed immediately after the selector

Correct:

~~~promql
sum(rate(http_requests_total[5m] offset 1h))
~~~

Syntax error:

~~~promql
sum(rate(http_requests_total[5m])) offset 1h
~~~

If you want to treat a complex expression as a time-shifted source, consider an **offset subquery** or write `offset` explicitly inside each selector.

### 7.3. @ pins the selector's timestamp

~~~promql
http_requests_total @ 1609746000
~~~

`@` pins sample selection to **Unix timestamp 1609746000** (2021-01-04 07:40:00 UTC). With a range selector:

~~~promql
rate(http_requests_total[5m] @ 1609746000)
~~~

the window lies in `(07:35,07:40]` of that reference date (UTC), **not** shifting with when you open Grafana.

They can be combined:

~~~promql
http_requests_total @ 1609746000 offset 5m
~~~

Then `offset` shifts **relative to the `@` timestamp**, not relative to local wall-clock time. This property helps reproduce results at a specific timestamp; however, if one branch is pinned while another varies with step, the comparison must be interpreted accurately.

### 7.4. @ start() and @ end() in query_range

In `query_range`, two special values `start()` and `end()` after `@` point to **the start and end timestamps of the `query_range` request**, held constant across all evaluation steps:

~~~promql
http_requests_total @ start()
~~~

~~~promql
rate(http_requests_total[5m] @ end())
~~~

For example with `start=12:00`, `end=12:30`, `step=1m`:

- The `metric @ start()` branch uses data selected at 12:00 **at every step**.
- The `rate(metric[5m] @ end())` branch always looks at the `(12:25,12:30]` window at every step.
- If using a selector without `@`, its window shifts with T at each step.

In an instant query, `start()` and `end()` in the `@` context both equal the instant query's evaluation timestamp. Do not confuse `end()` here with "fetch the latest sample in TSDB regardless of time".

## 8. Subquery: a window over an already computed expression

A subquery lets you evaluate an **instant vector expression** at multiple internal timestamps and collect the results into a **range vector**:

~~~text
<instant-vector-expression>[<range>:<resolution>]
~~~

Example:

~~~promql
avg_over_time(
  (
    sum by (job) (
      rate(http_requests_total[5m])
    )
  )[1h:1m]
)
~~~

Layer-by-layer interpretation:

1. At each subquery timestamp, `http_requests_total[5m]` selects samples within that timestamp's own 5-minute window.
2. `rate()` computes the request/second rate for each counter.
3. `sum by (job)` aggregates instances into job.
4. `[1h:1m]` collects the computed results at internal timestamps spaced one minute apart over one hour, forming a range vector.
5. `avg_over_time` averages the **rate values computed at the inner timestamps**; it does not directly recompute from raw counters in one pass.

### 8.1. Resolution is not scrape interval

- `scrape_interval=30s`: endpoint reading schedule.
- `[1h:1m]`: internal evaluation resolution of the subquery.
- `query_range step=2m`: evaluation resolution of the API's root expression.

The three values can be independent. The smaller the subquery resolution, the higher the internal step count and potential query cost. If `:<resolution>` is omitted, Prometheus uses the **global evaluation interval** as the default subquery resolution.

Subquery timestamps are usually aligned to the resolution's time grid, **not necessarily starting at the series' scrape timestamp**. Therefore, samples landing right on a boundary is a practical concern, not merely an academic example.

### 8.2. Special case when upgrading v2 → v3

An example from the Prometheus 3.0 migration guide:

~~~promql
rate(demo_requests_total[1m:1m])
~~~

Here `[1m:1m]` is a **1-minute subquery range, 1-minute resolution**. If subquery timestamps align on the minute, at T=12:05:

~~~text
Subquery window: (12:04,12:05]
Timestamp 12:04: excluded because it lies on the left boundary
Timestamp 12:05: selected
Only 1 element → rate lacks two samples
~~~

The expression can return **no data** for the series. On some 2.x versions with a closed left boundary, the corresponding case could include two timestamps and compute a rate. This is why you should not conclude "TSDB lost samples" solely because an old query now returns empty.

A simpler adjustment, **if the data genuinely has timestamps one minute apart**:

~~~promql
rate(demo_requests_total[2m:1m])
~~~

At T=12:05:

~~~text
Window: (12:03,12:05]
Timestamps 12:04 and 12:05 selected → 2 points available
~~~

Even so, `[2m:1m]` **does not guarantee** enough data when scrapes are missed, subquery timestamps have no samples, or retention lacks data. Windows generally need to be wider for operational resilience.

### 8.3. Why can subqueries be resource-intensive?

For instance, an API call has `query_range` from 12:00 to 13:00 with `step=1m`, while inside there is a subquery `[1h:15s]`. The engine must process many internal evaluation timestamps for each chart timestamp; some cases can reuse results, but **you should not assume the cost equals a single read**.

Reduce load by:

- Filtering metrics/labels before opening a wide range.
- Avoiding 1-second resolution on per-minute scraped data unless specifically required.
- Considering a recording rule for repeated `sum(rate(...))` calculations.
- Comparing results at a fixed timestamp T before running a full historical graph.
- Checking warnings/infos and query duration, and not ignoring histogram sample type errors.

### 8.4. Do not use anchored/smoothed directly on subqueries

Prometheus 3.16 includes **extended range selectors**, but documentation explicitly notes they are **not supported on subqueries**. For example, those modifiers apply to normal range selectors like `metric[5m]`; you cannot arbitrarily attach all new boundary syntax onto `(sum(rate(...)))[1h:1m]` and expect it to be valid.

To control subquery boundaries, prefer choosing the right **range/resolution**, understanding the `(T−d,T]` rule, and checking sample counts.

## 9. Two advanced boundary handling modes: anchored and smoothed

In Prometheus 3.16, official documentation describes two modifiers `anchored` and `smoothed` for certain range selectors. In this version they are **enabled by default**, without needing the `promql-extended-range-selectors` feature flag; older versions may differ.

These are advanced tools and **do not change** the default rule of `metric[5m]` unless a modifier is added. Distinguish the three mechanisms:

| Selection mode | Purpose | Key points |
|---|---|---|
| `metric[5m]` | Selects samples inside `(T−5m,T]` | Functions like `rate` perform their own extrapolation |
| `metric[5m] anchored` | Uses sample near/prior to the start boundary per anchored rules and last sample in range; no extrapolation | Needs enough samples; results differ from default extrapolated increase |
| `metric[5m] smoothed` | Interpolates values at boundaries from samples on both sides | May require a sample **after** the evaluation boundary when applicable |

### 9.1. anchored: increase based on actual samples near the boundaries

~~~promql
increase(http_requests_total{job="payment-api"}[5m] anchored)
~~~

`anchored` uses the closest sample at the **start of the window** within lookback (or the first sample inside the range if no suitable sample exists before the boundary), and the last sample in the range. Standard `rate()/increase()` interpolation/extrapolation is not applied.

According to 3.16 docs, `anchored` is supported with `resets`, `changes`, `rate`, `increase`, and `delta`. For `increase` on a float counter, the result is described as an **integer** rather than an extrapolated estimate that may have a fractional part.

**Do not conflate meanings:** `anchored` can use a sample prior to the left boundary to compute an observed difference; that is why its result **does not necessarily** equal the default `increase(metric[5m])`. When putting it into dashboards or rules, re-interpret and re-test thresholds.

### 9.2. smoothed: interpolating at the boundaries

~~~promql
rate(http_requests_total{job="payment-api"}[5m] smoothed)
~~~

With a range selector, `smoothed` uses samples **before and after each boundary** to estimate values at the start/end of the window. This approach can reduce bias from staggered scrapes, missed scrapes, and irregular timing.

According to 3.16 docs, `smoothed` range selectors support `rate`, `increase`, `delta`; `smoothed` can also be used with an **instant selector** to interpolate a value at the evaluation timestamp.

**Important constraint:** interpolating at the right boundary can require a sample **after timestamp T**. When evaluating a rule at "now", future samples have not yet been ingested. If you use `smoothed` directly in recording/alerting rules without shifting the evaluation timestamp into the past, results are often **underestimated**.

### 9.3. query_offset for rules using smoothed

Prometheus docs recommend using `query_offset` on the **rule group** to ensure necessary samples around the boundaries are already in storage.

Example of a rule group evaluated one minute behind:

~~~yaml
groups:
  - name: payment-rates-smoothed
    interval: 30s
    query_offset: 1m
    rules:
      - record: job:http_requests:rate5m_smoothed
        expr: |
          sum by (job) (
            rate(http_requests_total[5m] smoothed)
          )
~~~

`query_offset: 1m` shifts the **entire rule group's evaluation timestamp** back 1 minute relative to the rule schedule. It does not make Prometheus scrape faster or materialize unreceived samples. Choosing the offset should be based on scrape interval, ingest latency, and source stability; for critical alerts, documentation recommends at least one scrape interval and possibly more to tolerate missed scrapes.

**Distinguish:**

- Rule group `query_offset`: shifts the **rule evaluation timestamp** into the past.
- `metric offset 1m`: shifts the read timestamp of a **specific selector** inside an expression.
- `@ <timestamp>`: pins the selector's read timestamp.

Do not mix them without explicitly documenting the intent; a query layering multiple offsets can accidentally read overly stale data.

### 9.4. When should you use each mechanism?

- **Start** with standard `rate(counter[5m])` for dashboards and most alerts.
- When you need differences between samples near boundaries without extrapolation, try `anchored` and compare results.
- When scrapes are staggered and data on both sides of the window is accessible, `smoothed` can be helpful.
- For rules near real time, do not use `smoothed` while forgetting the lag needed for trailing samples.
- Document the Prometheus version and modifiers used in your query contract documentation, because feature availability changes across versions.

## 10. Rule evaluation: rule scheduler's T can differ from Grafana's T

In Prometheus, `global.evaluation_interval` (or `groups[].interval`) determines how frequently recording/alerting rules are evaluated. For example:

~~~yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s
~~~

If a rule runs every 30 seconds, the following can occur:

~~~text
12:04:30  scrape completes and ingests
12:05:00  rule evaluation begins
12:05:02  new scrape just ingested
~~~

At the 12:05:00 rule evaluation, the 12:05:02 scrape data is **not used** because that sample lies after timestamp T. When you open Grafana a few seconds later and query at 12:05:10, an instant selector can see the new sample. Thus, the two results can differ without either query being wrong.

### 10.1. Recording rules have their own evaluation timestamps

~~~yaml
groups:
  - name: payment-traffic
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
~~~

A recording rule produces a **new series at the timestamps when the rule runs**. When Grafana queries `job:http_requests:rate5m`, it is looking at a series of **precomputed** results, rather than forcing the engine to recompute from raw counters at every `step` Grafana picks.

Therefore, a recording rule graph and a raw query graph may differ slightly in timestamps, windows, and smoothness. When reconciling them, use the **same T**, account for `evaluation_interval` and `query_offset`, and do not merely compare two panels at different zoom levels.

### 10.2. Alerting rules and the `for` window

Example:

~~~yaml
groups:
  - name: payment-alerts
    interval: 30s
    rules:
      - alert: PaymentHTTPErrorRateHigh
        expr: |
          sum by (job) (
            rate(http_requests_total{job="payment-api",code=~"5.."}[5m])
          ) > 2
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "High 5xx error rate over 5 minutes"
~~~

There are **two different time spans**:

- `[5m]`: input data window **for each evaluation**.
- `for: 2m`: requires the alert condition to keep matching elements for **a sufficient duration** before firing.

`for` does not tell Prometheus to take a 2-minute range vector for the alert condition; it tracks the condition state across rule evaluation cycles. If the expression becomes an empty vector or the condition stops holding, the pending alert may reset.

If you need to detect Prometheus itself going down or metrics disappearing because a target left discovery, you must add external monitoring/HA or an absence alert; a rule relying solely on `rate(...) > threshold` may never fire when data disappears.

### 10.3. Ingest delay and `query_offset`

In ingestion pipelines using remote write, collectors, or scrapes with delay, a rule evaluating exactly at T may miss samples that just occurred but have not yet been stored. `query_offset` allows the rule to **read far enough in the past that data has finished ingesting**.

Trade-off: rule results are computed from slightly older data and alert latency increases. Choose the smallest offset that satisfies SLOs and measured ingest latency; do not use it to mask a chronically slow exporter indefinitely.

## 11. Verifying boundary rules with PromQL and the HTTP API

In a test environment, you can use PromQL to inspect **sample counts**, **selected timestamps**, and **evaluation timestamps**. Metric names in the examples must be replaced with metrics that actually exist in your Prometheus.

### 11.1. Three queries to run side by side

Suppose a target has metric `up{job="prometheus"}`:

~~~promql
up{job="prometheus"}
~~~

Returns an instant vector with scrape health near T.

~~~promql
timestamp(up{job="prometheus"})
~~~

Returns the timestamp of the selected `up` sample.

~~~promql
time() - timestamp(up{job="prometheus"})
~~~

Returns sample age (seconds) at evaluation timestamp T. If the value is near 10 seconds and the scrape interval is 15 seconds, that can be normal. If the value grows persistently, check scrapes and staleness.

**Limitation:** This is the timestamp of the **sample in TSDB**; an exporter can return stale cached metrics while receiving a fresh timestamp on each scrape. To measure **source** age, a dedicated source timestamp metric is needed.

### 11.2. Inspecting sample count in a window

~~~promql
count_over_time(up{job="prometheus"}[5m])
~~~

For example with steady 1-minute scrapes, in Prometheus 3.x when T aligns with the minute and data is complete, the sample count in `[5m]` is usually **5**, not 6.

Related queries:

~~~promql
first_over_time(up{job="prometheus"}[5m])
~~~

~~~promql
last_over_time(up{job="prometheus"}[5m])
~~~

~~~promql
present_over_time(up{job="prometheus"}[5m])
~~~

Do not use `first_over_time` and `last_over_time` to determine timestamps directly: they return the **values** of the first/last samples. To investigate raw timestamps, use `timestamp()` on an instant selector or inspect raw samples via range API/data export at the appropriate timestamp and T.

### 11.3. API: forcing identical evaluation timestamps

Illustrative commands for Prometheus running on localhost:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'time=2026-12-06T12:05:00Z' \
  http://localhost:9090/api/v1/query
~~~

Compare sample age at the **same T**:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=time() - timestamp(up{job="prometheus"})' \
  --data-urlencode 'time=2026-12-06T12:05:00Z' \
  http://localhost:9090/api/v1/query
~~~

Sample count in the window at that T:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=count_over_time(up{job="prometheus"}[5m])' \
  --data-urlencode 'time=2026-12-06T12:05:00Z' \
  http://localhost:9090/api/v1/query
~~~

Note: timestamp `2026-12-06T12:05:00Z` is an example; your machine may not have data at that timestamp or may use a different job name. Substitute a timestamp with real data to observe.

### 11.4. API: verifying the end point of query_range

~~~bash
curl -G -fsS \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'start=2026-12-06T12:00:00Z' \
  --data-urlencode 'end=2026-12-06T12:05:00Z' \
  --data-urlencode 'step=2m' \
  http://localhost:9090/api/v1/query_range
~~~

By `query_range` definition, the evaluation timestamps are **12:00, 12:02, 12:04 UTC**. If you want an exact 12:05 timestamp, use `step=1m` or issue an instant query at 12:05. When reading the JSON response:

- `data.resultType="matrix"`: data packaged across multiple timestamps.
- `values`: array of `[evaluation timestamp, value]` pairs.
- `warnings` and `infos`: annotations when issues arise such as incompatible histogram types.
- A series may lack elements at some timestamps due to lookback/staleness; do not insert 0 when interpreting.

### 11.5. Version-aware verification

For "on the boundary, off by one sample" issues:

1. Confirm the version of the **Prometheus server executing the query** and any backend data source if using a proxy/long-term storage.
2. Run instant queries at a **fixed T**, avoiding "now" across two checks.
3. Inspect raw sample timestamps and place them next to `T−d`, `T`.
4. Use `count_over_time(metric[d])` to verify range element counts.
5. If you recently upgraded v2→v3, read the migration guide and check whether a sample coincides exactly with the left boundary.
6. Only then conclude collection failure, lost samples, or wrong retention.

Do not read changes in a large chart as sole evidence: Grafana/Thanos/Mimir/remote query may have separate resolutions/data paths and differ from the local Prometheus PromQL version.

## 12. Common operational misunderstandings

### 12.1. 1-minute rate query returns empty even though target is UP

Suppose:

~~~yaml
global:
  scrape_interval: 1m
  evaluation_interval: 1m
~~~

And the dashboard uses:

~~~promql
rate(http_requests_total{job="api"}[1m])
~~~

With samples spaced exactly 1 minute apart, at minute-aligned T, the `(T−1m,T]` window usually has only **one sample**. `rate()` lacks two points to compute a rate, so it emits no element for the series.

**Fix:** Increase the range to `[3m]`, `[5m]`, or an appropriate value so multiple samples are regularly present even if one scrape is missed. Do not just shrink Grafana's step: step does not create more real samples.

### 12.2. Shifting the timestamp by 1 second changes the count

Suppose a series has samples at `12:00:00, 12:01:00, 12:02:00, 12:03:00, 12:04:00, 12:05:00`.

- At `12:05:00`: `[5m]` contains 12:01...12:05, **5 samples**.
- At `12:04:59`: `[5m]` contains 12:00...12:04, **5 samples**.
- At `12:05:01`: `[5m]` contains 12:01...12:05, **5 samples**.

In this regular data, the count **stays constant**, while the **selected sample set** changes as T crosses a scrape timestamp. In irregular data or with missed scrapes, the sample count itself can change abruptly. Conclusion: "shifting T by one second changes the count" **does not always happen**; what to inspect is which sample just crossed the left/right boundary.

### 12.3. Grafana displays identical values repeatedly

If `step=5s` while scrape interval is 30s, multiple `query_range` points can pick the same sample via lookback. With a gauge, the chart looks like stair steps; with a counter using `rate()`, each timestamp has its own window so the result depends on multiple samples present in each window.

**Do not** read the number of points plotted by Grafana as the number of scrapes or original observations. To find the true resolution, check `scrape_interval`, timestamps in TSDB, and the datasource step configuration.

### 12.4. Metric disappeared yet last_over_time still displays

The target stopped exposing `queue_depth` at 12:04:30, and the series became stale. At 12:05:

~~~promql
queue_depth{queue="payments"}
~~~

may have no elements left.

~~~promql
last_over_time(queue_depth{queue="payments"}[5m])
~~~

can still return the last value from 12:04 or earlier if that sample falls inside the window. Treat it as the **most recent historical data**, not current health; pair it with `up`, data age, or an expected-presence alert.

### 12.5. Counter reset and windows with few points

If a counter drops after a restart:

~~~text
12:01  950
12:02  980
12:03   20    # reset
12:04   50
12:05   80
~~~

`rate(counter[5m])` has logic to detect resets between consecutive samples inside the window. However, if the window only contains samples **after the reset**, the query cannot infer the history prior to the reset. If the series also changed its `instance` label or missed samples, reset detection becomes harder.

**Rule:** Apply `rate()` to each counter series before `sum()` by service. Do not sum raw counters of multiple replicas before computing rate; one replica's reset can be masked by another replica.

### 12.6. Why doesn't an alert fire at the exact time users expect?

An alert with:

~~~yaml
expr: rate(http_requests_total[5m]) > 10
for: 2m
~~~

does not mean "10 requests/s for exactly 7 minutes" or "firing exactly two minutes after a single first failed request".

Separate:

- **The `[5m]` window** computes rate at each evaluation timestamp.
- **The rule interval** determines when the condition is checked.
- **`for: 2m`** requires the alert to sustain the condition long enough across evaluations.
- **Scrape interval, ingest delay, and `query_offset`** determine which samples are present at each timestamp.

A gap with no data or a temporarily unmet condition can reset the pending state. Inspect the Rules/Alerts tab, query the expression at **the exact rule timestamp**, and compare against expected metric availability.

### 12.7. Picking a one-day window that is not a calendar day

~~~promql
increase(http_requests_total[1d])
~~~

is a **24-hour window relative to T**, not automatically "from 00:00 to 23:59:59 in the user's timezone".

When generating calendar-day reports, you must determine the corresponding T, timezone, DST rules (if any), aggregation frame, and data completeness. Do not infer "yesterday" simply from `[1d]` in a query evaluated at 15:00.

## 13. Hand-calculation exercises and result explanations

Exercises use hypothetical data and do not require a live Prometheus. All timestamps are UTC and follow **Prometheus 3.x** semantics.

### Exercise A — Selecting samples at boundaries

There are samples at `10:00, 10:01, 10:02, 10:03, 10:04, 10:05`. At `T=10:05`, query:

~~~promql
demo_requests_total[5m]
~~~

**Answer:** Selects `10:01, 10:02, 10:03, 10:04, 10:05`. Sample 10:00 lies on the left boundary so it is excluded. Total **5 samples**.

### Exercise B — Crossing the boundary by one second

At `T=10:05:01`, with the same minute-aligned samples above, what does `demo_requests_total[5m]` select?

**Answer:** Window `(10:00:01,10:05:01]`; takes `10:01...10:05`. Sample 10:00 is already outside the interval. No sample is automatically added at 10:05:01.

### Exercise C — Lookback vs range selector

There is only one sample `queue_depth=7` at 10:00, with no stale marker. Default lookback is 5 minutes. At 10:04:59 and 10:05:00, what does the instant selector return?

**Answer:** 10:04:59 can return 7; 10:05:00 does **not** select the sample right on the 5-minute left boundary. If a stale marker existed earlier, the series could disappear sooner.

### Exercise D — How many timestamps does `query_range` have?

~~~text
start = 10:00
end   = 10:07
step  = 3m
~~~

**Answer:** `10:00, 10:03, 10:06`; total **3** timestamps. `end=10:07` is inclusive but does not generate a separate timestamp because it is not on the `start + k×3m` grid.

### Exercise E — `*_over_time` functions and `increase`

Counter samples at `T=12:05`:

~~~text
12:00  100
12:01  110
12:02  130
12:03  135
12:04  150
12:05  160
~~~

How many samples are in `[5m]`? What are the values of `first_over_time`, `last_over_time`, and `avg_over_time`?

**Answer:** There are 5 samples (12:01...12:05). `first=110`; `last=160`; `avg=(110+130+135+150+160)/5=137`. Do not use `160−100=60` as a default substitute formula for `increase()`, because sample 100 lies outside the range and `increase` performs extrapolation.

### Exercise F — Subquery with only one point

At T=12:05, with regular 1-minute data, evaluate:

~~~promql
rate(demo_requests_total[1m:1m])
~~~

**Answer:** The subquery only selects timestamp 12:05 in `(12:04,12:05]`. `rate()` lacks two samples, so there is no rate for the series. Widening the range like `[2m:1m]` can yield two timestamps in regular data, though a wider window should be chosen to withstand missed scrapes.

### Exercise G — Distinguishing `offset` from `@` timestamps

At T=12:05, how do these two expressions differ?

~~~promql
rate(demo_requests_total[5m])
rate(demo_requests_total[5m] offset 1h)
~~~

**Answer:** One expression reads `(12:00,12:05]`; the offset expression reads `(11:00,11:05]`. Both produce results for query timestamp T, but the selectors' source data differs.

### Exercise H — Stale and `last_over_time`

The series became stale at 12:04:45, with the last prior sample at 12:04. At 12:05, an instant query can be absent yet `last_over_time(metric[5m])` still returns 1 value. Is there a contradiction?

**Answer:** No. The instant selector respects the stale marker and does not pull old values past the stale marker; the range function can still read real samples inside the window and ignores the marker. The last value in a range **does not prove the source is still healthy at T**.

### Exercise I — Choosing a boundary calculation mode

You need to estimate the counter rate over 5 minutes on a dashboard viewing history, and want to reduce the impact of staggered scrapes. There are three options: `rate(metric[5m])`, `rate(metric[5m] smoothed)`, and `increase(metric[5m] anchored)`.

**Solution guidance:** Start with standard `rate`; try `smoothed` if data exists on both sides of the boundaries and the backend supports it; `anchored` suits when you need an observed-sample difference without extrapolation. These options are **not equivalent** and require verifying thresholds, units, and sample availability. If using `smoothed` in rules, consider `query_offset`.

## 14. Troubleshooting table for query-time issues

| Symptom | Likely cause | Verification step |
|---|---|---|
| `rate(metric[1m])` empty despite metric existing | Window has only 1 sample; left boundary excluded | `count_over_time(metric[1m])` at the same T |
| v2 and v3 results differ when sample sits on boundary | Boundary rule changed from left-closed to left-open | Check migration guide and raw timestamps |
| Range graph has no point at `end` | `step` does not evenly divide `end−start` | Compute `start+k×step`; run instant query at `end` |
| Gauge value repeats across multiple points | Query step smaller than scrape interval, instant selector uses lookback | `time()-timestamp(metric)` and raw timestamps |
| Graph shows old values after source stopped refreshing | Cached data / explicit timestamps or `last_over_time` | Inspect source timestamps and stale behavior |
| Instant query absent yet range function still returns a value | Series is stale, range still holds real samples | Check `last_over_time`, `up`, stale timestamp |
| `increase()` outputs decimals | Function extrapolates to window boundaries | Inspect sample timestamps, resets, and function docs |
| Chart changes when adjusting step | Evaluation T of each point differs; corresponding windows shift | Compare expressions at the same T and same range |
| Rule fires later than expected | Evaluation interval, `for`, scrape/ingest delay, `query_offset` | Inspect rule evaluation timestamps and state transitions |
| `smoothed` in rule gives low rate | Missing future sample past right boundary | Use suitable `query_offset` or standard `rate` |
| 24h graph does not match calendar day | `[1d]` is 24h relative to T | Identify timezone and start/end-of-day timestamps |
| `offset`/`@` branch fails to match series | Different labels or metric did not exist at reference time | Query each side with labels and timestamps |
| Counter restart causes wrong numbers | `rate` after summing raw counters or window missed reset | `rate` per series before summing, test `resets()` |
| Native histogram disappears in query | Range mixes float/histogram or incompatible layout | Inspect query warnings/infos, sample type, and migration time |

## 15. Checklist before putting a query into a dashboard or alert

- [ ] Clearly recorded **T**, timezone, and meaning of sample timestamps.
- [ ] Know scrape interval, evaluation interval, query step, and that they are **not the same value**.
- [ ] Applied Prometheus 3.x's `(T−d,T]` range rule; samples right on the left boundary are **not** selected.
- [ ] For instant selectors, understand the 5-minute default lookback and check for staleness.
- [ ] Distinguish a sample equal to **0**, a **NaN** sample, an **absent** series, and a stale marker.
- [ ] Do not treat `last_over_time` as proof that the data source is still fresh.
- [ ] Verified `query_range` timestamps `start+k×step`; `end` is inclusive but does not always produce a point.
- [ ] Window for `rate()/increase()` typically holds **at least two samples**, with safety margin for missed scrapes.
- [ ] `rate()` is computed per counter before summing, accounting for resets and boundary extrapolation.
- [ ] Do not treat `avg_over_time` as a time-weighted average if scrape data is irregular.
- [ ] `offset` is placed right on the selector; `@` and `start()/end()` target the intended timestamps.
- [ ] Subquery range/resolution are not overly short or small; verified v3 left-boundary effects.
- [ ] If using `anchored`/`smoothed`, verified version support and understood differences vs standard `rate`.
- [ ] If using `smoothed` in rules, accounted for trailing samples past the boundary and `query_offset`.
- [ ] Compared raw queries and recording rules at the **same T**, not just on two graphs.
- [ ] Know when to alert on missing data and why `for` differs from `[5m]`.
- [ ] Used `timestamp()`, `time()`, `count_over_time()`, or the HTTP API to verify time-related suspicions.

**Key takeaway:** In Prometheus 3.x, a `[d]` window at timestamp T selects samples in **`(T−d,T]`**. Instant selectors use **lookback and staleness**, while range queries generate multiple **independent T timestamps**. When analyzing an anomalous query, trace from **T → window boundaries → sample timestamps → function type → extrapolation or interpolation → result** before blaming errors on TSDB or the exporter.

## References

1. [Prometheus 3.16 — Querying basics: range boundaries, lookback, staleness, offset, @, and subqueries](https://prometheus.io/docs/prometheus/3.16/querying/basics/)
2. [Prometheus — Migration guide 3.0: range window left-boundary change](https://prometheus.io/docs/prometheus/latest/migration/)
3. [Prometheus — Query functions: rate, increase, count_over_time, last_over_time, timestamp](https://prometheus.io/docs/prometheus/latest/querying/functions/)
4. [Prometheus — HTTP API: query and query_range](https://prometheus.io/docs/prometheus/latest/querying/api/)
5. [Prometheus — Recording rules: query_offset and evaluation interval](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
6. [Prometheus — Alerting rules: for and keep_firing_for](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
7. [Prometheus 3.16 — Feature flags: extended range selectors](https://prometheus.io/docs/prometheus/3.16/feature_flags/)
8. [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/)
