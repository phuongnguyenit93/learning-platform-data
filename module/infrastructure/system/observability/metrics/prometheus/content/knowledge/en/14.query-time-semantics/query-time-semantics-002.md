# Distinguishing Range Queries from Range Vector Selectors in PromQL

When viewing a 24-hour chart in Grafana, you see the expression <code>rate(http_requests_total[5m])</code> works even though inside it there is only <code>[5m]</code>. A colleague changes <code>[5m]</code> to <code>[24h]</code> thinking it has to match the dashboard time range. As a result, the chart becomes smooth and hides short load spikes. In another scenario, a learner puts <code>http_requests_total[5m]</code> directly into Graph mode and gets an error even though it is a valid PromQL expression.

Both confusions stem from two types of **time ranges with completely different roles**:

- **Range query**: an **execution request** type sent to Prometheus, for example HTTP <code>/api/v1/query_range</code> with <code>start</code>, <code>end</code>, <code>step</code>. It asks to **evaluate an expression multiple times** at consecutive timestamps to draw a graph.
- **Range vector selector**: a syntax **inside PromQL**, for example <code>http_requests_total[5m]</code>. At **a single evaluation timestamp**, it fetches the historical samples of each series within the 5-minute window before that timestamp.

In the **Query Time Semantics** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, this lesson connects time semantics with scrape interval, TSDB, PromQL queries, Grafana, recording/alerting rules, chart latency, and data read cost under high cardinality.

## 1. Objectives and the shortest answer

After this lesson, you can:

- Determine whether a time range belongs to the **API/chart layer** or the **PromQL data selector layer**.
- Correctly read the <code>start</code>, <code>end</code>, <code>step</code> parameters of a range query and <code>[5m]</code> of a range vector selector.
- Explain why <code>rate(metric[5m])</code> returns an **instant vector**, whereas an HTTP range query of that expression returns a JSON **matrix** result.
- Calculate which data falls within the window at each evaluation timestamp; understand Prometheus 3.x's left-open/right-closed rule.
- Avoid confusing <code>step</code> with <code>scrape_interval</code> or the <code>rate</code> window, and understand when a subquery <code>[30m:1m]</code> is truly needed.
- Diagnose empty graph lines, over-smoothed lines, strange points after restarts, or overly expensive queries.

**One sentence to remember:** <code>query_range</code> says **"at which timestamps should we compute?"**; whereas <code>[5m]</code> says **"at each of those timestamps, how far back should we look?"**.

## 2. Quick comparison table of three concepts containing the word "range"

| Concept | Where is it written? | What does it control? | Related result type |
|---|---|---|---|
| **Range query** | API <code>/api/v1/query_range</code>, Prometheus Graph mode, Grafana timeseries queries | Range of timestamps to evaluate: <code>start → end</code>, resolution <code>step</code> | API usually returns <code>resultType="matrix"</code> with multiple timestamp/value pairs |
| **Range vector selector** | PromQL: <code>metric{...}[5m]</code> | The **raw samples** in the time window before an evaluation timestamp | **Range vector** in the PromQL type system |
| **Subquery** | PromQL: <code>expr[30m:1m]</code> | Evaluates an **instant expression** repeatedly over a range inside PromQL | **Range vector** built from the inner evaluation results |

The following three patterns are clearly distinct:

~~~promql
# A. Instant vector expression; usable in /query or /query_range.
up{job="prometheus"}

# B. Range vector selector; readable via /query (instant query),
# but cannot be the root expression of /query_range.
up{job="prometheus"}[5m]

# C. Function taking a range vector, returning an instant vector;
# usable in both /query and /query_range.
avg_over_time(up{job="prometheus"}[5m])
~~~

**Do not deduce the PromQL data type solely from the HTTP API's JSON type.** An HTTP range query can return JSON <code>matrix</code> even though at each step, the expression <code>up</code> evaluates to an **instant vector**.

## 3. The time axis: the most important concept

Suppose we have a counter <code>http_requests_total{job="api",instance="api-1"}</code>, scraped by Prometheus **every minute**. Illustrative samples:

| Timestamp (UTC) | Counter value |
|---|---:|
| 12:00 | 100 |
| 12:01 | 112 |
| 12:02 | 124 |
| 12:03 | 136 |
| 12:04 | 148 |
| 12:05 | 160 |
| 12:06 | 172 |
| 12:07 | 184 |
| 12:08 | 196 |
| 12:09 | 208 |
| 12:10 | 220 |

Each minute the counter increases by 12, so the actual rate in this example is about **0.2 requests/second**.

~~~mermaid
flowchart TB
    A["Range query<br/>start=12:08, end=12:10, step=1m"] --> E1["Evaluate at 12:08"]
    A --> E2["Evaluate at 12:09"]
    A --> E3["Evaluate at 12:10"]
    E1 --> W1["Selector [5m]<br/>(12:03, 12:08]"]
    E2 --> W2["Selector [5m]<br/>(12:04, 12:09]"]
    E3 --> W3["Selector [5m]<br/>(12:05, 12:10]"]
    W1 --> R1["rate() → 1 sample/series"]
    W2 --> R2["rate() → 1 sample/series"]
    W3 --> R3["rate() → 1 sample/series"]
    R1 --> G["Result: chart points<br/>at 12:08, 12:09, 12:10"]
    R2 --> G
    R3 --> G
~~~

PromQL example:

~~~promql
rate(http_requests_total{job="api",instance="api-1"}[5m])
~~~

If sent as a range query from **12:08 to 12:10, step 1 minute**, Prometheus evaluates the expression **three times**:

| Evaluation timestamp <code>t</code> | Window of <code>[5m]</code> | Sample timestamps inside the window in this example |
|---|---|---|
| 12:08 | <code>(12:03, 12:08]</code> | 12:04, 12:05, 12:06, 12:07, 12:08 |
| 12:09 | <code>(12:04, 12:09]</code> | 12:05, 12:06, 12:07, 12:08, 12:09 |
| 12:10 | <code>(12:05, 12:10]</code> | 12:06, 12:07, 12:08, 12:09, 12:10 |

These are **overlapping sliding windows**. The <code>[5m]</code> selector does not mean the server returns one point **every 5 minutes**, and a range query with <code>step=1m</code> does not automatically shrink the <code>[5m]</code> window to 1 minute.

In this linear counter example, the evaluations yield a rate of roughly 0.2 requests/second. In real systems, <code>rate()</code> handles resets and boundary extrapolation; the result may not equal a simple difference of the two boundary values divided by time.

## 4. Range query: repeated evaluation request via <code>start/end/step</code>

A range query is an **execution mode** in Prometheus. HTTP API:

~~~http
GET /api/v1/query_range
POST /api/v1/query_range
~~~

Important parameters:

| Parameter | Meaning | Example |
|---|---|---|
| <code>query</code> | PromQL expression to evaluate at each timestamp | <code>rate(http_requests_total[5m])</code> |
| <code>start</code> | Start timestamp, **evaluated** if on the step grid | <code>2026-12-06T12:00:00Z</code> |
| <code>end</code> | End timestamp, **evaluated** if on the step grid | <code>2026-12-06T12:10:00Z</code> |
| <code>step</code> | Interval between two consecutive evaluation timestamps | <code>60s</code> or <code>60</code> |
| <code>timeout</code> | Execution budget for the query request, not scrape timeout | <code>30s</code> |
| <code>lookback_delta</code> | Overrides instant selector lookback for this request | Depends on server and API configuration |

Illustrative API call; replace timestamps with a range that actually has data on your server:

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=rate(http_requests_total{job="api"}[5m])' \
  --data-urlencode 'start=2026-12-06T12:00:00Z' \
  --data-urlencode 'end=2026-12-06T12:10:00Z' \
  --data-urlencode 'step=60s'
~~~

For a 10-minute range with a 1-minute step, the ideal timestamps evaluated are **12:00, 12:01, ..., 12:10**, totaling **11 steps**. If you want to observe starting from 12:08 only, change <code>start</code> to 12:08; **no** need to change <code>[5m]</code>.

When <code>end-start</code> is divisible by <code>step</code> and both ends align with the step grid, the number of evaluations is:

~~~text
N = floor((end - start) / step) + 1
~~~

If <code>end</code> does not align with the step grid, the last evaluation lies **before or at** <code>end</code>, not necessarily right at <code>end</code>. Evaluation timestamps are independent of raw scrape times: scraping every 15 seconds does not force a range query to have <code>step=15s</code>.

### A range query runs one expression multiple times

Suppose:

~~~promql
sum by (service) (rate(http_requests_total{job="api"}[5m]))
~~~

At each step <code>t</code> in the range query:

1. The PromQL engine evaluates the selector <code>http_requests_total[5m]</code> at timestamp <code>t</code>.
2. <code>rate(...)</code> produces a rate value for each valid series at that timestamp.
3. <code>sum by (service)</code> aggregates those instant values by service.
4. The engine records the output value at that step's timestamp in the result.
5. The engine advances to <code>t + step</code>.

**PromQL itself does not contain <code>start/end/step</code> from the request.** The API caller/Grafana decides the evaluation schedule. The exact same expression can be used for a one-hour, one-day, or one-week chart — the inner <code>[5m]</code> windows remain 5 minutes long at each step.

## 5. Range vector selector: fetching historical data at **one** point in time

A range vector selector has the form:

~~~promql
http_requests_total{job="api",status="200"}[5m]
up{job="prometheus"}[10m]
node_memory_MemAvailable_bytes{job="node"}[1h]
~~~

It starts with an **instant vector selector** choosing series by metric name and labels, then appends the window length in square brackets. For the expression <code>metric[5m]</code> at timestamp <code>t</code>, Prometheus selects raw samples falling in the interval:

~~~text
(t - 5 minutes, t]   in Prometheus 3.x and current documentation
~~~

That is, **the left endpoint is excluded, the right endpoint is included** when matching a sample timestamp. Prometheus 3.0 changed the left-boundary semantics compared to older versions; when comparing with articles/screenshots from Prometheus 2.x, verify the version before interpreting exact-boundary cases.

### The selector returns **multiple samples per series**, without computing a rate itself

If at 12:10 we request:

~~~promql
http_requests_total{job="api",instance="api-1"}[5m]
~~~

The range vector may contain one element for series <code>api-1</code>, carrying the samples <code>(12:06,172)</code>, <code>(12:07,184)</code>, ..., <code>(12:10,220)</code>. These are **the original raw samples**, not yet converted into a rate, average, or histogram quantile.

Functions such as:

~~~promql
rate(http_requests_total[5m])
increase(http_requests_total[5m])
avg_over_time(node_memory_MemAvailable_bytes[1h])
max_over_time(node_memory_MemAvailable_bytes[1h])
count_over_time(up[5m])
~~~

take a **range vector** and produce an **instant vector** (one value at the evaluation timestamp for each matching label set, if data is sufficient). That is the standard way to turn a data window into a single point for charting.

### <code>[5m]</code> is not a query that fetches a 5-minute chart

The difference:

~~~promql
# A: returns 5 minutes of raw samples at ONE timestamp t (range vector).
up{job="prometheus"}[5m]

# B: counts samples present in 5 minutes at ONE timestamp t (instant vector).
count_over_time(up{job="prometheus"}[5m])

# C: instant vector expression, which the caller can range-query
# from 00:00 to 01:00 with step 1m to produce 61 points.
count_over_time(up{job="prometheus"}[5m])
~~~

B and C are **the exact same expression**, differing only in the caller's execution **mode** and parameters. An expression like B can run against <code>/api/v1/query</code> and return **a single snapshot**, or against <code>/api/v1/query_range</code> and return **a series of snapshots**.

## 6. Two vector types in PromQL and HTTP API result types

PromQL has data types including **instant vector**, **range vector**, **scalar**, and **string**. In operational practice, instant/range vectors are the two most easily confused types.

| Expression | PromQL expression type at one <code>t</code> | Valid as the root result of a range query? |
|---|---|---|
| <code>up</code> | Instant vector | **Yes** |
| <code>http_requests_total</code> | Instant vector | **Yes** |
| <code>sum(rate(http_requests_total[5m]))</code> | Instant vector | **Yes** |
| <code>avg_over_time(up[5m])</code> | Instant vector | **Yes** |
| <code>up[5m]</code> | Range vector | **No** |
| <code>rate(http_requests_total[5m])[1h:1m]</code> | Range vector (subquery) | **No**, when left alone as the root expression |
| <code>max_over_time(rate(http_requests_total[5m])[1h:1m])</code> | Instant vector | **Yes** |
| <code>1 + 2</code> | Scalar | **Yes** per current range query semantics |

Current PromQL documentation specifies that **range queries only accept root expressions of type scalar or instant vector**. Thus a command:

~~~bash
# INVALID: root expression is a range vector.
curl --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up[5m]' \
  --data-urlencode 'start=2026-12-06T12:00:00Z' \
  --data-urlencode 'end=2026-12-06T12:10:00Z' \
  --data-urlencode 'step=60s'
~~~

may be rejected with a data type error. Fix it to an expression returning an instant vector:

~~~bash
# VALID: function takes a range vector and returns an instant vector.
curl --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=count_over_time(up[5m])' \
  --data-urlencode 'start=2026-12-06T12:00:00Z' \
  --data-urlencode 'end=2026-12-06T12:10:00Z' \
  --data-urlencode 'step=60s'
~~~

### Why does the API return <code>matrix</code> while the expression is still an instant vector?

The response from <code>/api/v1/query_range</code> typically contains:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {"job": "prometheus", "instance": "localhost:9090"},
        "values": [
          [1796558400, "1"],
          [1796558460, "1"],
          [1796558520, "1"]
        ]
      }
    ]
  }
}
~~~

This is **illustrative JSON showing the shape**, not live execution logs; timestamps and series must be substituted from your server. The <code>values</code> field contains **multiple points** per label set, so the API packages the result as a <code>matrix</code>. Yet the PromQL expression <code>up</code> remains an **instant vector at each evaluation**.

Conversely, calling <code>/api/v1/query?query=up%5B5m%5D</code> (an instant query with a range vector expression) can also return type <code>matrix</code>, this time because the **expression itself** selects multiple raw samples of a window. Therefore, from <code>resultType="matrix"</code> **alone**, you cannot infer whether the caller used <code>/query_range</code> or <code>metric[5m]</code>.

## 7. An HTTP instant query can still return a range vector

Endpoint:

~~~http
GET /api/v1/query?query=...&time=...
~~~

evaluates **once** at the <code>time</code> parameter; if <code>time</code> is omitted, the server's current time is used. It does not necessarily return only one sample if the root expression is a range vector.

Two illustrative requests:

~~~bash
# Query at one point in time; expression is an instant vector.
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}'

# Query at one point in time; expression is a range vector, packaged
# as historical samples, typically with resultType="matrix".
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}[5m]'
~~~

In the Prometheus expression browser UI, an expression returning a range vector can usually be viewed in Table/Console view, **not graphed directly like an instant-vector expression**. To graph the sample count in a window, or graph a rate, wrap the selector in an appropriate function such as <code>count_over_time(...)</code> or <code>rate(...)</code>.

**Common misconception:** "An instant query fetches data for a single minute." Incorrect. "Instant" refers to **the number of expression evaluations**; the expression inside can still look back 5 minutes, 1 hour, or use <code>offset</code> to read historical data.

## 8. <code>step</code>, <code>scrape_interval</code>, <code>[5m]</code>, and <code>lookback_delta</code>

These are four different durations:

| Concept | Where configured | Question | Example |
|---|---|---|---|
| <code>scrape_interval</code> | Prometheus scrape config | How often does Prometheus **collect a new sample** from the target? | <code>15s</code> |
| <code>step</code> | HTTP range query or chart mode | How often does the engine **re-evaluate the expression**? | <code>60s</code> |
| <code>[5m]</code> | Range vector selector in PromQL | How far back does each evaluation look? | <code>5m</code> |
| <code>lookback_delta</code> | Query config / API parameter | For an **instant vector selector**, how far before <code>t</code> can the latest old sample be to still be used? | Default typically <code>5m</code> |

### Example: 15s scrape, 1m chart step, 5m rate window

~~~yaml
global:
  scrape_interval: 15s
~~~

Grafana/HTTP query:

~~~text
query = rate(http_requests_total[5m])
start = 12:00
end   = 12:10
step  = 1m
~~~

How to read it:

- Prometheus **intends** to collect target samples every 15 seconds; in practice, schedules may jitter or scrapes may fail.
- The engine produces a chart point roughly every minute.
- At each such point, the <code>rate</code> function uses samples within the past 5-minute window (about 20 successful scrapes if scraping steadily every 15 seconds).
- The windows overlap. Taking one point per 1m does not restrict <code>rate</code> to looking only at samples within that single minute.

**<code>step == scrape_interval</code> is not required.** Choosing a <code>step</code> smaller than the scrape interval can produce multiple points computed from **the same raw samples**, causing the chart line to have repeated-value segments; it does not create new physical observations.

### Does lookback apply to range selectors?

For an **instant vector** selector like <code>up</code>, Prometheus can pick the latest sample before or at <code>t</code> within the default 5-minute lookback, unless the series is stale. Hence <code>up</code> in a range query can display a value from an earlier scrape, even when the evaluation timestamp does not coincide with a sample timestamp.

For a **range vector** selector like <code>up[5m]</code>, the engine selects **samples inside the 5-minute window itself**; <code>lookback_delta</code> is not a second window added onto <code>[5m]</code>. The two ranges are not summed into "10 minutes".

Staleness markers, failed scrapes, and samples with exporter-provided timestamps can cause an instant selector to stop returning a series even though TSDB still holds history. An empty query does not mean old data equals 0.

## 9. Counter: <code>rate()</code> takes a range vector, not a range query as input

To calculate the request rate over 5 minutes:

~~~promql
rate(http_requests_total{service="checkout"}[5m])
~~~

The <code>[5m]</code> part supplies raw samples to <code>rate()</code>. The function computes the per-second average rate of increase, adjusts for Counter resets, and extrapolates to window boundaries. Therefore, values may be non-integers and may differ from <code>(last - first) / 300</code>.

To plot that rate over 6 hours, **keep the expression unchanged** and use a range query:

~~~text
query = rate(http_requests_total{service="checkout"}[5m])
start = 06:00
end   = 12:00
step  = 1m
~~~

Do not change <code>[5m]</code> to <code>[6h]</code>. If you change it, the question turns from **the recent rate over a 5-minute window at each point** into **the average rate over a 6-hour window at each point**, losing visibility into short-term fluctuations.

### When to choose <code>[1m]</code>, <code>[5m]</code>, <code>[30m]</code>?

| Rate window | Pros | Risks |
|---|---|---|
| <code>[1m]</code> | Sensitive to rapid fluctuations | If scrape is 30–60 seconds or has gaps, may lack sufficient samples; high noise |
| <code>[5m]</code> | Reasonable balance between stability and fluctuation detection | Still dampens very brief spikes |
| <code>[30m]</code> | Smooth, suited for slow trends | Hides short peaks, slow to detect changes |

There is no single right length for every job. Consider scrape interval, scrape failure rate, Counter volatility, SLO requirements, and alert reaction speed.

**Do not forget:** <code>rate(metric[5m])</code> requires **at least two valid samples** in the window to estimate the rate for a series. If a target was just created or the window is too short, the query may be empty even when <code>up=1</code>.

### Aggregation: always compute rate before summing Counters

Correct:

~~~promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Incorrect in standard syntax:

~~~promql
# WRONG: [5m] cannot be attached directly to the result of sum(...)
rate(sum by (service) (http_requests_total)[5m])
~~~

To feed an instant vector expression into a range window, you would need subquery syntax <code>[5m:...]</code>; however, **for Counter semantics**, you need <code>rate()</code> on each individual series **before** <code>sum()</code> so per-instance resets are detected. Aggregating Counters first and then computing the rate can create false spikes when a pod restarts.

## 10. Gauge: <code>avg_over_time</code> and <code>max_over_time</code> are also internal windows

For a Gauge such as <code>process_resident_memory_bytes</code>:

~~~promql
# Value observed at each evaluation timestamp.
process_resident_memory_bytes{job="api"}

# Average of raw samples in the past 15 minutes at each t.
avg_over_time(process_resident_memory_bytes{job="api"}[15m])

# Maximum sample in the past 15 minutes at each t.
max_over_time(process_resident_memory_bytes{job="api"}[15m])
~~~

When running <code>avg_over_time(metric[15m])</code> under a 24-hour range query, you get a **15-minute moving average line** over 24 hours. It does **not** mean a single average over the entire 24 hours, nor does the API turn every point into a 24-hour average.

To compute a single average over **exactly 24 hours** at the end timestamp:

~~~promql
avg_over_time(process_resident_memory_bytes{job="api"}[24h])
~~~

Send this expression via an **instant query at the desired end timestamp**; there is no need to construct a 24-hour range query if you only want a snapshot. Averaging here is based on the observed samples; if scrapes are irregular, <code>avg_over_time</code> does not automatically become a true time-weighted average. The dataset and statistical meaning must be considered.

Do not apply <code>rate()</code> to a Gauge just because you want the chart to show "change per minute"; <code>rate</code> is for Counters. If you truly want the rate of change of a Gauge, choose an appropriate function like <code>deriv()</code> and interpret the unit as change per second.

## 11. Subquery: a range **inside** PromQL, yet distinct from a range selector

A subquery uses the syntax:

~~~text
<instant_vector_expression>[<range>:<resolution>]
~~~

Example:

~~~promql
rate(http_requests_total{job="api"}[5m])[30m:1m]
~~~

This is a **subquery**: at each outer evaluation point <code>t</code>, it evaluates the instant-vector expression <code>rate(...[5m])</code> across the 30 minutes prior to <code>t</code>, at a 1-minute resolution, and returns a **range vector of rate results**.

Because a subquery returns a range vector, an appropriate outer wrapping function is needed to yield a final expression of instant vector type:

~~~promql
# Highest 5m rate in the last 30 minutes.
max_over_time(
  rate(http_requests_total{job="api"}[5m])[30m:1m]
)

# Average of 5m rate values sampled every minute,
# over the last 1 hour.
avg_over_time(
  rate(http_requests_total{job="api"}[5m])[1h:1m]
)
~~~

Distinguish:

| Syntax | What does it do? |
|---|---|
| <code>metric[5m]</code> | Fetches **raw samples** in 5 minutes |
| <code>rate(metric[5m])</code> | Computes one **instant rate** at <code>t</code> |
| <code>rate(metric[5m])[30m:1m]</code> | Evaluates rate repeatedly in a 30-minute **subquery**, every 1 minute |
| <code>max_over_time(rate(metric[5m])[30m:1m])</code> | Takes the maximum rate among the subquery values |
| HTTP <code>query_range</code> of the final expression | Evaluates the **entire** final expression repeatedly over the outer range |

If the resolution is omitted in <code>[30m:]</code>, Prometheus uses the default subquery evaluation interval per configuration/engine, **not defaulting to the HTTP range query's <code>step</code>**. Specify the resolution explicitly when analytical meaning or query cost depends on it.

**Subqueries are not the default tool for drawing graphs.** Most charts only need a range query on an instant-vector expression like <code>rate(metric[5m])</code>. Use a subquery when you need to apply **a time-based aggregation over the output of an expression** (such as taking the max of a rate over 1 hour), not as a replacement for <code>query_range</code>.

## 12. <code>offset</code> and <code>@</code>: shifting time position inside an expression

The range query determines the outer evaluation timestamps, while PromQL also provides ways to shift or pin a selector's time:

~~~promql
# Rate of the 5-minute window at each t.
rate(http_requests_total{job="api"}[5m])

# 5-minute rate, looking back one week relative to each t.
rate(http_requests_total{job="api"}[5m] offset 1w)

# Select the 5-minute window ending at a fixed Unix timestamp.
rate(http_requests_total{job="api"}[5m] @ 1609746000)
~~~

In a range query:

- An expression **without modifiers** still shifts its window as <code>t</code> advances.
- <code>offset 1w</code> shifts the window **back 1 week** relative to each evaluation timestamp; it **does not** shift the result point timestamps back by one week.
- <code>@ 1609746000</code> pins the sample selection timestamp. When used in a range query, that pinned selector part may return the same value at many outer steps, if no other part of the expression depends on <code>t</code>.

Example:

~~~promql
# Compare current rate with the same time last week.
sum by (service) (rate(http_requests_total[5m]))
-
sum by (service) (rate(http_requests_total[5m] offset 1w))
~~~

This is the difference in **requests/second**, not a percentage. Ensure the labels after aggregation match for vector subtraction to succeed; if one side lacks a series, there may be no result for that label.

Do not blindly use <code>offset</code> to "fix timezones": Prometheus stores/evaluates timestamps based on real time (Unix/UTC), while display timezone is usually determined by Grafana/browser.

## 13. Grafana: Dashboard time range is not <code>[5m]</code>

In Grafana there are at least three concepts to distinguish:

| Component | Function | How to understand |
|---|---|---|
| **Time picker**: Last 6h, Last 24h, custom range | Determines <code>start/end</code> of the panel | **How far back to plot?** |
| **Query step / resolution** calculated by Grafana | Determines point density, related to Max data points/Min step/Min interval | **How often to place a point?** |
| **PromQL range selector**: <code>[5m]</code> | Determines the window for <code>rate</code>, <code>avg_over_time</code>... | **At each point, how many minutes of data are used?** |

Grafana provides helpful template variables:

~~~promql
# Works properly only when Grafana interpolates $__rate_interval;
# NOT a standard PromQL variable in the expression browser.
sum by (service) (
  rate(http_requests_total{job="api"}[$__rate_interval])
)

# Example using the display range duration for a single statistic;
# depends on panel configuration and where the variable is interpolated.
increase(http_requests_total{job="api"}[$__range])
~~~

<code>$__rate_interval</code> is calculated by Grafana to pick a rate window long enough relative to scrape interval/resolution; this helps avoid missing samples when zooming or changing step. <code>$__range</code> represents the time picker span, suitable for a **total over the entire displayed duration** when that is truly what you want.

**Note:** using <code>rate(metric[$__range])</code> on a timeseries panel can make every point an average of **nearly the entire displayed range**, creating an overly smoothed line. Using <code>$__rate_interval</code> for rate panels is usually more appropriate, though it must be tuned to the actual scrape interval and SLO goals.

Do not treat every Grafana Min interval/Min step option as the same Prometheus flag; these are datasource/panel-side controls, and exact computation may vary across plugin/datasource versions.

## 14. Lab A: observing the difference with a running Prometheus

This hands-on lab assumes a Prometheus instance at <code>http://localhost:9090</code>, configured to self-scrape with the label <code>job="prometheus"</code>. If unavailable, you can use any healthy job in your environment and replace the label in the examples.

### Step 1 — Verify data exists

~~~bash
curl -fsS 'http://localhost:9090/-/ready'

curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}'
~~~

For a target being scraped, you usually see <code>resultType: "vector"</code> and each instance having a sample of 0 or 1. If not seen, verify job name, target status, Prometheus address, and labels.

### Step 2 — An instant query with a range vector selector

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}[5m]'
~~~

Observe <code>resultType: "matrix"</code> and the raw timestamp/value pairs over 5 minutes (if data exists). This is **not an HTTP range query**, because the request goes to <code>/api/v1/query</code>, not <code>/query_range</code>.

### Step 3 — Convert the expression to an instant vector

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=count_over_time(up{job="prometheus"}[5m])'
~~~

The result is an **instant vector** with the count of <code>up</code> samples over the past 5 minutes. Assuming a 15-second scrape interval and no missed samples, this number is around 20 (the exact number depends on the evaluation timestamp and window rules). It is **not** the number of times the service was healthy; to measure success, inspect the <code>up</code> value or use <code>avg_over_time(up[5m])</code> over the available samples.

### Step 4 — Graph over 30 minutes, still keeping <code>[5m]</code>

Replace the timestamps with a **30-minute range that actually has data on your Prometheus**. API example:

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=count_over_time(up{job="prometheus"}[5m])' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:30:00Z' \
  --data-urlencode 'step=60s'
~~~

Expected:

- The API returns <code>resultType="matrix"</code> (even though the inner expression is an instant vector).
- With sufficient data, you receive **31 evaluation timestamps** from 00:00 to 00:30 at a 60-second step.
- At each timestamp, <code>count_over_time(up[5m])</code> counts samples in the **5 minutes near that timestamp**, not all samples across the chart's 30 minutes.
- If the chosen time range precedes when Prometheus started storing data, some or all steps may have no series. This is not a syntax error.

Try changing only <code>step=60s</code> to <code>step=120s</code>; the number of **evaluation points** changes, while the internal window remains **5 minutes**. Next, keep step 60s and change <code>[5m]</code> to <code>[10m]</code>; this time the internal window widens, while **the number of chart timestamps** stays the same.

### Step 5 — Reproduce the expression type error

~~~bash
# This is an intentionally invalid request, to observe the data type error.
curl -i --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="prometheus"}[5m]' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:30:00Z' \
  --data-urlencode 'step=60s'
~~~

Expected error: range query does not accept a root expression of type **range vector**. Fix by passing <code>[5m]</code> into a function such as <code>avg_over_time</code>, <code>count_over_time</code>, or <code>rate</code> matching the metric type and question.

## 15. Lab B: observing rate windows with a real counter

For the lab to have data, replace <code>http_requests_total</code> with a Counter **that actually exists in your Prometheus**, such as a Counter from a Java/Spring Boot application or properly instrumented exporter:

~~~promql
rate(http_requests_total{job="api"}[5m])
increase(http_requests_total{job="api"}[5m])
sum by (service) (rate(http_requests_total{job="api"}[5m]))
~~~

If you want to compare two different windows side by side:

~~~promql
# More sensitive to short-term load spikes/drops.
sum by (service) (rate(http_requests_total{job="api"}[5m]))

# Smoother, but has a reaction lag to fluctuations.
sum by (service) (rate(http_requests_total{job="api"}[30m]))
~~~

In Grafana, create two panels or two expressions with the **same start/end/step** and compare their shapes. Do not change <code>step</code>, <code>job</code>, and the rate window simultaneously; if multiple variables change, you cannot attribute differences to <code>[5m]</code>.

### Build an evaluation table by hand on paper

For the Counter increasing steadily by 12 per minute in section 3's table, at <code>t = 12:10</code>:

~~~text
query_range step = 60s  → one point at t=12:10 (and other t values)
metric[5m] at t=12:10   → raw samples at 12:06..12:10
rate(metric[5m])        → one instant rate near 0.2/s
query_range output      → combines rates from multiple evaluation timestamps
~~~

If an instance restarts at 12:08 and the Counter resets to 0, <code>rate()</code> is designed to handle resets. Taking raw first/last differences or summing Counters from multiple instances before computing the rate will easily yield wrong conclusions. Compare by <code>instance</code> labels before aggregating.

## 16. Practical errors and diagnosis

| Symptom | Usually caused by | How to check |
|---|---|---|
| <code>metric[5m]</code> works in Table but Graph reports an error | Range vector is invalid as the root of a range query | Use <code>rate/avg_over_time/count_over_time(...)</code> |
| Selecting "Last 7d" on dashboard makes the chart very smooth | Using <code>rate(metric[7d])</code>, confusing dashboard range with rate window | Keep an appropriate rate window such as <code>[5m]</code> |
| Chart has many points with repeated values | <code>step</code> smaller than scrape interval, no new samples in between | Check scrape interval, step, and raw timestamps |
| <code>rate(metric[1m])</code> is occasionally empty | Window has fewer than two samples or scrapes failed | Use a longer window with justification, check <code>up</code> |
| <code>up</code> exists but <code>up[5m]</code> contains few samples | Some scrapes failed, target just enabled, or duration not long enough | Check <code>scrape_samples_scraped</code>, Targets, timestamp |
| Historical range query returns empty | Past retention, wrong start/end/timezone, wrong labels | Check TSDB retention, UTC, and instant query at that timestamp |
| <code>avg_over_time(metric[5m])</code> is empty | No samples in window, stale series, or selector mismatch | Check raw selector, metrics path, and labels |
| <code>rate()</code> query spikes after pod restart | Counters aggregated before rate or Gauge used as Counter | Compute rate per-series before aggregation and check resets |
| Grafana panel differs from expression browser | Different step, datasource, labels, timezone, template variables, or query mode | Inspect actual <code>query_range</code> request, output, and dashboard resolution |
| 90-day Graph is very slow | Long range, too small a step, wide range selector/subquery, many series | Reduce series, increase step reasonably, use recording rules |
| Series lost yet line shows old points | Staleness/lookback, window still holds historical samples | Check <code>up</code>, <code>absent</code>, scrape timestamps, and TSDB data |

**Do not convert every "no data" into 0.** In particular, a range selector can have zero samples because the target has never exposed the metric or was dropped; a value of "0" describes a different state. In alerting, separate absence and scrape-status conditions are needed.

## 17. Performance: long ranges, dense steps, wide windows, many labels

Query cost depends on many factors, especially:

- **Number of evaluation timestamps** of the range query, increasing as the range lengthens or <code>step</code> shrinks.
- **Number of series** matched by the selector, growing sharply when label filters are too broad/cardinality is high.
- **Number of raw samples in each window**, growing when <code>[range]</code> is wider or scrape interval is shorter.
- **Levels of subqueries/aggregations** and whether overlapping windows can be reused.
- **Storage duration and execution location** (local Prometheus TSDB, remote read, multi-backend query systems), sample/timeout limits.

Rough estimate for a chart:

~~~text
number of steps ≈ floor((end-start)/step) + 1

raw samples/window/series ≈ range_selector / scrape_interval
    if scrapes are regular, with no missing samples
~~~

These two calculations are only for **estimating load**. The engine may reuse data across overlapping windows, optimize execution, and prune series/staleness; do not take the product of those two numbers as an "exact disk read count".

### Cost-reduction strategies

1. Use well-scoped label selectors: <code>job</code>, <code>service</code>, <code>environment</code>, and relevant labels.
2. Use <code>sum by(...)</code>/<code>without(...)</code> intentionally to reduce output series count, remembering that aggregation still has to read the input series.
3. Do not set <code>step=1s</code> for 30 days if you only need a trend line on a screen a few hundred pixels wide.
4. Do not use <code>[24h]</code> for every <code>rate()</code> just because you are viewing 24h; choose the window according to the question and scrape frequency.
5. Minimize unnecessary nested subqueries; consider recording rules for frequently used, expensive expressions.
6. Check Query/Stats (if supported by your version), query logs, and Prometheus limits, especially when many users run dashboards concurrently.
7. Manage cardinality **from instrumentation and relabeling**, rather than expecting a larger step to always fix excessive series cost.

Recording rules produce precomputed series every <code>evaluation_interval</code>; a range query on a recorded series can be lighter when the original expression is very expensive. In return, recording rules add ingest/storage cost and reduce the ability to arbitrarily change aggregations once some labels have been dropped.

## 18. Recording rules and alerting rules: do not run HTTP range queries

Prometheus rule evaluation evaluates expressions **at each evaluation timestamp of the rule group**. Thus, an alert:

~~~yaml
groups:
  - name: api-alerts
    interval: 30s
    rules:
      - alert: ApiErrorRatioHigh
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api",status=~"5.."}[5m])
          )
          /
          clamp_min(
            sum by (service) (
              rate(http_requests_total{job="api"}[5m])
            ),
            0.000001
          ) > 0.05
        for: 10m
~~~

has **three distinct durations**:

- <code>interval: 30s</code>: roughly every 30 seconds the rule group is evaluated once.
- <code>[5m]</code>: at **each evaluation**, <code>rate()</code> looks back over 5 minutes of samples.
- <code>for: 10m</code>: the alert condition must persist continuously long enough per alerting semantics; this is **not** a rate window and not an HTTP range query.

For real alerts, check scenarios with absent samples, ultra-low traffic, and scrape health; <code>clamp_min</code> prevents division near 0 when the series is present, but does not materialize absent series. The 5% error ratio is only an **illustrative threshold** and must be agreed upon per SLO.

Similarly, a recording rule:

~~~yaml
groups:
  - name: api-recording
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="api"}[5m])
          )
~~~

writes a precomputed value at each evaluation timestamp. When plotting the recorded series in Grafana with a range query, the engine reads the recorded series and evaluates at the chart's <code>step</code>; there is no need to recompute the entire <code>rate</code> query from raw Counters on every view.

## 19. Self-assessment exercises with answers

### Exercise 1 — Reading two scopes

Range query <code>start=12:00</code>, <code>end=12:10</code>, <code>step=2m</code> and expression <code>rate(requests_total[5m])</code>. How many evaluations occur and how far back does each look?

**Answer:** six times at 12:00, 12:02, 12:04, 12:06, 12:08, 12:10; each uses **5 minutes of raw samples** prior to that timestamp.

### Exercise 2 — Why doesn't <code>metric[5m]</code> graph directly?

**Answer:** it is a **range vector** expression, whereas an HTTP range query requires a root expression of type scalar or instant vector. Use a function that turns a range vector into an instant vector (such as <code>rate</code> for a Counter, <code>avg_over_time</code> for a Gauge), and then graph it.

### Exercise 3 — Does seeing a JSON matrix guarantee a range query?

**Answer:** no. An instant query <code>/api/v1/query</code> can return <code>matrix</code> if the root expression is <code>metric[5m]</code>. To know the execution mode, check the **endpoint and parameters**, not just <code>resultType</code>.

### Exercise 4 — 10-second step with 30-second scrape interval

**Answer:** Prometheus evaluates the expression more frequently than samples are collected. It does not generate new samples between scrapes; for an instant selector, multiple evaluation timestamps can end up using the same latest sample within lookback.

### Exercise 5 — 5-minute selector at 12:10

Suppose Prometheus 3.x has samples at exactly 12:05, 12:06, 12:07, 12:08, 12:09, 12:10. Which timestamps does <code>metric[5m]</code> at 12:10 select?

**Answer:** 12:06, 12:07, 12:08, 12:09, 12:10; it does **not** select 12:05 because of the left-open, right-closed window <code>(12:05, 12:10]</code>.

### Exercise 6 — Dashboard viewing 24 hours; should the rate window also be 24 hours?

**Answer:** not necessarily. The dashboard range determines **how far back to draw**, while the rate window determines **the sensitivity/smoothness of each point**. With a 15-second scrape, a window of a few minutes is usually a reasonable starting point for observing fast-changing traffic, then tuned to real requirements.

### Exercise 7 — Is <code>rate(sum(counter)[5m])</code> valid?

**Answer:** syntactically invalid for attaching a range selector to an aggregation. Even if rewritten as a subquery, for a Counter you should compute <code>rate</code> per instance first and then <code>sum</code> to handle resets accurately.

### Exercise 8 — What is a subquery for?

**Answer:** used when you need to evaluate an instant-vector expression repeatedly **inside PromQL**, such as finding the maximum of a 5-minute rate over 1 hour:

~~~promql
max_over_time(rate(http_requests_total[5m])[1h:1m])
~~~

The final expression is an instant vector and can be passed into an outer range query if you want to graph that sliding maximum over time.

### Exercise 9 — Is a query with no samples equal to 0?

**Answer:** no. It can happen because the target does not yet exist, labels do not match, data is stale, or the window has no samples. Distinguish empty/absent from a real 0, especially when building alerts.

### Exercise 10 — Alert <code>for: 10m</code> and <code>rate(...[5m])</code>

**Answer:** <code>[5m]</code> is the window for calculating rate at each rule evaluation; <code>for: 10m</code> is the condition on how long the alert state must persist, **not** making rate look back 10 minutes and **not** running the <code>query_range</code> API.

## 20. Operational checklist and official references

Before concluding a chart/alert is wrong because of "range":

| Must verify | Practical question |
|---|---|
| Endpoint | Are we calling <code>/query</code> or <code>/query_range</code>? |
| Expression type | Is the root an instant vector/scalar or a range vector? |
| Query time range | Do <code>start/end</code> contain data and use the right timezone? |
| Step | Is it too small/too large for the resolution needed? |
| Selector window | Does <code>[5m]</code> have enough raw samples and fit the question? |
| Scrape interval | How far apart do actual samples appear; are there missing scrapes? |
| Lookback/staleness | Can an instant selector still pick a valid sample? |
| Counter semantics | Did we <code>rate</code> before <code>sum</code>; are there restarts/resets? |
| Subquery | Is it truly needed; are resolution and cost controlled? |
| Cardinality/TSDB | How many series does the query match; is it overloaded or past retention? |
| Alerting | Are rule evaluation interval, <code>[window]</code>, and <code>for</code> properly distinguished? |

Official documentation:

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): PromQL data types, instant/range vector selectors, window rules, <code>offset</code>, <code>@</code>, subqueries, staleness.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/query</code> and <code>/api/v1/query_range</code>, start/end/step parameters, and vector/matrix results.
- [Prometheus — Query examples](https://prometheus.io/docs/prometheus/latest/querying/examples/): examples where raw range selectors cannot be graphed directly and subquery syntax.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>increase</code>, <code>avg_over_time</code>, <code>max_over_time</code>, <code>count_over_time</code>, <code>histogram_quantile</code>.
- [Prometheus — 3.0 Migration Guide](https://prometheus.io/docs/prometheus/latest/migration/): major change to left-open boundaries for range selectors/lookback since Prometheus 3.0.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): running expressions on a rule evaluation schedule and storing aggregated series.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): query type, resolution, and rate interval variables when using a Prometheus datasource.

**Conclusion:** a **range query** is a request to **evaluate an expression from <code>start</code> to <code>end</code>, spaced by <code>step</code>**. A **range vector selector** is syntax to **fetch raw samples within <code>[window]</code> looking back from each evaluation timestamp**. They combine to produce a time-sliding chart line, but do not replace each other. When you need to analyze an expression's output across multiple points in time **inside PromQL**, use a **subquery**. Distinguishing these three layers helps read PromQL accurately, design correct rates/alerts, avoid overly heavy TSDB queries, and avoid losing critical signal peaks in Grafana.
