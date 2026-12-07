# Distinguishing Instant Queries and Range Queries in the HTTP API or UI

## 1. Why distinguish between evaluation time and display time range?

Prometheus is a time-series metrics collection system: applications/exporters expose data, Prometheus periodically **scrapes**, stores samples in the TSDB, and evaluates PromQL expressions. In the **OBSERVABILITY_METRICS_PROMETHEUS** module, that data is used to check `up` targets, analyze throughput/latency, build recording/alerting rules, and visualize in Grafana.

When querying Prometheus, there are two main modes:

- **Instant query:** evaluates a PromQL expression **at a single point in time**.
- **Range query:** evaluates **the same expression multiple times**, at evenly spaced timestamps from `start` to `end` by `step`.

You should not think of an instant query as "only reading today's latest metric", or a range query as "reading all raw samples". An instant query can evaluate **a point in the past** and use data from several minutes prior to that point when the expression contains `rate(metric[5m])`. Conversely, a range query with the expression `up` can produce a timeline even though the PromQL **does not contain** `[5m]`.

### Learning outcomes

After this lesson, learners can:

1. Choose `/api/v1/query` or `/api/v1/query_range` based on the goal.
2. Correctly configure `time` or the `start`/`end`/`step` tuple.
3. Explain why a **range query differs from a range vector selector**.
4. Read JSON results with `vector`, `matrix`, `value`, `values`, and labels.
5. Distinguish **query timestamp**, **scrape sample timestamp**, **lookback**, **staleness**, and **`rate()` window**.
6. Diagnose why the same expression gives different results in Table, Graph, Grafana, or the API.
7. Choose a reasonable display step to avoid slow queries, missed fluctuations, and unnecessary TSDB load.

## 2. Comparing instant queries and range queries

| Criterion | Instant query | Range query |
| --- | --- | --- |
| HTTP endpoint | `GET/POST /api/v1/query` | `GET/POST /api/v1/query_range` |
| Time to provide | `time` (optional) | `start`, `end`, `step` |
| Number of PromQL evaluations | Once at `time` | Once for each timestamp `start + n × step ≤ end` |
| When `time` is omitted | Uses the Prometheus server's current time | No mechanism to infer all three required parameters like instant |
| Allowed root expression types | Scalar, string, instant vector, range vector | Scalar or instant vector |
| Common result types | `scalar`, `string`, `vector`, or `matrix` | `matrix` (even when the root expression is an instant vector) |
| Common display | A status table at one point in time | A graph changing over time |
| Operational question | "At 10:00, which targets are down?" | "From 09:00–10:00, which targets were ever down?" |

**Memory tip:** instant/range here refers to **how the query is executed**, whereas scalar/string/instant vector/range vector are **PromQL expression value types**. Both sets of terms share the words "instant" and "range", but they are not equivalent.

```mermaid
flowchart TD
    E["One PromQL expression<br/>up{job=&quot;api&quot;}"] --> I["Instant query<br/>time=10:00"]
    E --> R["Range query<br/>start=09:00; end=10:00; step=1m"]
    I --> IE["Evaluated once<br/>at 10:00"]
    R --> RE["Evaluated repeatedly at 09:00,<br/>09:01, ... 10:00"]
    IE --> IV["Vector result<br/>one value per series"]
    RE --> RM["Matrix result<br/>multiple values per series"]
```

## 3. Instant query with HTTP `/api/v1/query`

Endpoint:

```text
GET  /api/v1/query
POST /api/v1/query
```

Main parameters:

| Parameter | Required? | Meaning |
| --- | --- | --- |
| `query` | Yes | PromQL expression to evaluate |
| `time` | No | Evaluation timestamp; RFC3339 or Unix timestamp (seconds) |
| `timeout` | No | Processing time limit; cannot exceed the server's effective limit |
| `limit` | No | Limits the number of returned series for vector/matrix; does **not** limit total CPU or samples read |
| `lookback_delta` | No | Overrides the lookback duration for this request |
| `stats` | No | Requests query statistics when supported by the server |

If `time` is omitted, Prometheus uses the server's current time. If `time` is provided in the past, the query is evaluated at that **historical timestamp**, not the timestamp when the HTTP request is made.

### Querying current state

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="api"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

`curl -G --data-urlencode` URL-encodes expressions containing curly braces, quotes, plus signs, and regex. The address `127.0.0.1:9090` here assumes Prometheus runs on the host where the command is typed or is published on loopback; from another container, the correct internal DNS/port must be used.

### Querying at a fixed historical timestamp

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="api"}' \
  --data-urlencode 'time=2024-01-01T00:01:00Z' \
  'http://127.0.0.1:9090/api/v1/query'
```

`Z` denotes UTC. If Prometheus no longer stores data at that time, the result may be an empty vector; the request is still valid. You can replace `time` with a Unix timestamp in seconds:

```text
2024-01-01T00:01:00Z = 1704067260
```

To check the actual evaluation timestamp, use:

```promql
time()
```

The `time()` function returns a **scalar** representing the evaluation timestamp, which is not necessarily equal to the operator's current local clock.

## 4. Range query with HTTP `/api/v1/query_range`

Endpoint:

```text
GET  /api/v1/query_range
POST /api/v1/query_range
```

Three time parameters:

| Parameter | Meaning | Example |
| --- | --- | --- |
| `start` | Start timestamp, **inclusive** | `2024-01-01T00:00:00Z` |
| `end` | End timestamp, **inclusive if aligned with an evaluation step** | `2024-01-01T00:01:00Z` |
| `step` | Interval between **PromQL evaluations** | `30s`, or `30` (seconds) |

Example evaluating the `up` status of job `api` every 30 seconds for one minute:

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="api"}' \
  --data-urlencode 'start=2024-01-01T00:00:00Z' \
  --data-urlencode 'end=2024-01-01T00:01:00Z' \
  --data-urlencode 'step=30s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

The evaluation timestamps are:

```text
start = 00:00:00 UTC
step  = 00:00:30
end   = 00:01:00 UTC

Evaluation timestamps:
  00:00:00
  00:00:30
  00:01:00
```

**The same expression `up{job="api"}` is run three times**, at the three corresponding timestamps. A range query **does not require `up` to be a range vector** and does not require scrapes to happen at those exact three timestamps.

### Step count formula

When `start ≤ end` and `step` is positive, the expected number of evaluation timestamps is:

\[
N = \left\lfloor \frac{end-start}{step} \right\rfloor + 1
\]

For one hour and `step=15m`:

```text
N = floor(3600 / 900) + 1 = 5
Timestamps: 00:00, 00:15, 00:30, 00:45, 01:00
```

If the duration is **not evenly divisible** by `step`, the actual last timestamp is `start + n × step` **not exceeding** `end`; there is not automatically a point exactly at `end`.

For example, from 00:00 to 01:00, `step=17m` yields timestamps 00:00, 00:17, 00:34, 00:51; there is no 01:00. This is an important difference when comparing the "last value on the graph" with an instant query at `end`.

## 5. Same dataset: what results do instant and range produce?

Suppose Prometheus scrapes steadily every 15 seconds, and job `api` has one target. The samples below are **hypothetical data** for illustration, not metrics taken from a running environment.

| Timestamp (UTC) | `up{instance="api-1"}` | `http_requests_total{instance="api-1"}` |
| --- | ---: | ---: |
| 00:00:00 | 1 | 100 |
| 00:00:15 | 1 | 107 |
| 00:00:30 | 1 | 112 |
| 00:00:45 | 0 | No new application sample |
| 00:01:00 | 0 | No new application sample |

`up=0` is a sample generated by Prometheus when **the target is still tracked but the scrape failed**. When a scrape fails, `http_requests_total` may not receive a new sample and becomes stale to instant selectors. This differs from an application Counter resetting to 0 on its own.

### Instant query at 00:00:30

```text
/api/v1/query?query=up{job="api"}&time=2024-01-01T00:00:30Z

up{job="api",instance="api-1"} => 1
```

### Instant query at 00:01:00

```text
/api/v1/query?query=up{job="api"}&time=2024-01-01T00:01:00Z

up{job="api",instance="api-1"} => 0
```

### Range query from 00:00:00 to 00:01:00, step=30s

```text
up{job="api",instance="api-1"}:
  00:00:00 => 1
  00:00:30 => 1
  00:01:00 => 0
```

The three results are three PromQL evaluations. **Not all raw samples are required** to be present in the range response: the samples at 00:00:15 or 00:00:45 do not become separate points when `step=30s`.

Changing to `step=15s`, the evaluation timestamps include 00:00:15 and 00:00:45, so the chart can show the transition from `up=1` to `up=0` in greater detail. Changing `step` **does not cause Prometheus to re-scrape** or create new raw samples.

## 6. Reading JSON: `vector`, `matrix`, `value`, and `values`

The HTTP API returns JSON with the main envelope:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
```

The following examples are **illustrative JSON** based on the hypothetical dataset, using Unix timestamps in seconds.

### Instant query returning an instant vector

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "api",
          "instance": "api-1"
        },
        "value": [1704067230, "1"]
      }
    ]
  }
}
```

- `metric` is the series label set; it may include `__name__` depending on the expression.
- `value` is **a single pair** `[timestamp, "sample_value"]`.
- The first timestamp is the **evaluation timestamp** corresponding to the result, not necessarily the timestamp of the underlying scraped sample selected.
- Float values are represented as **strings in JSON** so special values such as `NaN`, `+Inf`, and `-Inf` can be transmitted.

If the expression is `sum by(job)(up{job="api"})`, the result is still a `vector`, even with only one element. A single-element instant vector **does not turn into a scalar** just because it has a single number.

### Range query returning a matrix

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "api",
          "instance": "api-1"
        },
        "values": [
          [1704067200, "1"],
          [1704067230, "1"],
          [1704067260, "0"]
        ]
      }
    ]
  }
}
```

In `matrix`, one element represents one **series label set**, with multiple timestamp/value pairs at the evaluation steps. A series may lack points at some steps because data is missing, stale, filtered by PromQL, or does not satisfy a condition.

### Scalar and string in an instant query

```promql
1 + 2
time()
```

A scalar instant result uses `resultType: "scalar"` and `result: [timestamp, "value"]`; strings have a similar format with `resultType: "string"` when there is a valid string expression.

**Native histograms:** An instant vector's JSON may contain the `histogram` key instead of `value`; a matrix may contain `histograms` alongside `values`. These keys represent the **sample type**, not a query error.

### Successful responses with warnings

Some queries, especially those involving incompatible native histograms or mixed sample types, can return `status="success"` **while also containing `warnings` or `infos`**. Operational clients should read those fields too, not only display `data.result`.

## 7. The biggest trap: `query_range` is not synonymous with a PromQL range vector

In PromQL:

- **Instant vector**: each series has one sample at an evaluation time.
- **Range vector**: each series has a set of raw samples in a `[5m]` window.

In the HTTP API:

- **Instant query**: runs **once** at `time`.
- **Range query**: runs **multiple times** at `step` intervals across `start…end`.

| PromQL expression and API | Root expression type | Common JSON type | Valid? |
| --- | --- | --- | --- |
| `up` via `/api/v1/query` | Instant vector | `vector` | Yes |
| `up` via `/api/v1/query_range` | Instant vector | `matrix` | Yes |
| `up[5m]` via `/api/v1/query` | Range vector | `matrix` | Yes |
| `up[5m]` via `/api/v1/query_range` | Range vector | — | **No**: range query does not accept a root range vector |
| `rate(http_requests_total[5m])` via `/api/v1/query` | Instant vector | `vector` | Yes |
| `rate(http_requests_total[5m])` via `/api/v1/query_range` | Instant vector | `matrix` | Yes |
| `5 * 2` via `/api/v1/query` | Scalar | `scalar` | Yes |
| `5 * 2` via `/api/v1/query_range` | Scalar | `matrix` | Yes |

Why does `up[5m]` in an instant query return `matrix`? It represents the **raw samples inside the window**, with real scrape timestamps.

Why does `up` in a range query also return `matrix`? It represents the **query values computed at multiple evaluation timestamps**, with timestamps generated by `start/step`. **Same JSON type name `matrix`, but the meaning of the time axis is different.**

### Illustrating two types of matrix that should not be conflated

```text
Instant query:
  query = up[1m]
  time  = 00:01:00
  => fetches raw samples in (00:00:00, 00:01:00]
     e.g., 00:00:15, 00:00:30, 00:00:45, 00:01:00

Range query:
  query = up
  start = 00:00:00
  end   = 00:01:00
  step  = 30s
  => evaluates at 00:00:00, 00:00:30, 00:01:00
```

In the example above, the range selector `[1m]` has an **open** left boundary and a **closed** right boundary: a raw sample exactly at 00:00:00 is excluded from the interval ending at 00:01:00. Do not understand a range selector as "all raw samples from start to end of the HTTP request".

## 8. `step` differs from `scrape_interval`, `evaluation_interval`, and `[5m]`

These are four independent quantities, even though all use time units.

| Parameter | Definition | Effect |
| --- | --- | --- |
| `scrape_interval` | Interval at which Prometheus sends HTTP GET `/metrics` | Frequency of **raw sample collection** |
| `evaluation_interval` | Interval for evaluating recording/alerting rules | Frequency of **rule evaluation** |
| `step` of `query_range` | Distance between two PromQL calculations when querying a graph | **Resolution of the result** |
| `[5m]` in `rate(counter[5m])` | Window of raw samples for each `rate` calculation | **Input dataset of the calculation** |
| `lookback_delta` | Window to search for the latest sample for an instant selector | Determines whether an old sample is still selected |

Configuration example:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
```

Query:

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

with HTTP `query_range start=00:00, end=01:00, step=1m` means:

1. Prometheus collects the metric on a schedule of roughly **every 15 seconds**.
2. Every **1 minute**, the query engine selects Counter data from the **5 minutes prior** to the timestamp being evaluated.
3. `rate()` estimates the per-second rate of each Counter, then `sum by(job)` aggregates.
4. The range query returns about **61 values** per resulting series if the expression has continuous data at every step.
5. The rule `evaluation_interval=30s` **does not control** `step=1m` of this HTTP query.

**Changing `step` from 1m to 10s does not change `scrape_interval`**. The query has more result points, but it does not cause the TSDB to contain new samples between scrapes.

### `rate()` window too short

If `scrape_interval=30s` but you write `rate(counter[10s])`, there usually are not at least two samples in each window, so the result is empty or discontinuous. You need a window containing **at least two valid samples** and wide enough to tolerate a missed scrape; typically a multiple of `scrape_interval` is chosen, not derived purely from `step`.

### `step` too large

When `step=1h` for a 24-hour graph, only about 25 timestamps are evaluated; a 5-minute incident may not show up if the expression at those timestamps does not capture it. This does not mean the raw data is lost: you can re-query with a smaller `step` or use `max_over_time`/`min_over_time` depending on the question.

## 9. Query timestamp does not have to match sample timestamp

Prometheus evaluates an instant selector at an arbitrary timestamp. If there is no sample exactly at that timestamp, PromQL usually picks **the latest sample at or before the evaluation timestamp** if it is still within lookback and not stale.

Suppose only these samples exist:

```text
Scrape timestamps:
  10:00:00 -> up=1
  10:00:15 -> up=1
  10:00:30 -> up=1
```

Running:

```text
Instant query: query=up, time=10:00:22
=> usually uses value up=1 from the 10:00:15 sample

Range query: start=10:00:20, end=10:00:30, step=5s
=> evaluates at 10:00:20, 10:00:25, 10:00:30
=> may all return up=1 even though no scrape occurred at 10:00:20 or 10:00:25
```

The HTTP API sends the **evaluation point timestamp** for an instant-vector result, not necessarily the original scrape timestamp. To see the original sample timestamp selected by the selector, use:

```promql
timestamp(up{job="api"})
```

`timestamp(...)` returns an **instant vector** whose value is the Unix timestamp of the selected sample. By contrast:

```promql
time()
```

returns a **scalar** that is the evaluation timestamp. Comparing the two results shows how much older the sample being used is than the evaluation timestamp:

```promql
time() - timestamp(up{job="api"})
```

This expression is useful when investigating sample freshness, but it is not an exact measurement of total network latency or when the application originally emitted an event.

## 10. Lookback, staleness, and the difference between "0" and "no data"

An instant selector by default searches for the latest sample within the **lookback period**, typically **5 minutes**. This can be changed via `--query.lookback-delta` or the HTTP request's `lookback_delta` where supported by the version. However, having a sample within lookback **does not always guarantee the series is returned**: a **staleness** marker can render the series no longer valid at the evaluation timestamp.

| Phenomenon | What happens | Interpretation |
| --- | --- | --- |
| Target is still in discovery, but scrape failed | `up=0` is generated for the target; application metrics may become stale | Scrape failed; do not infer app Counter equals 0 |
| Target removed from discovery | The last old `up` series becomes stale; instant selector no longer returns it | **Missing target**, different from `up=0` |
| Metric has never been instrumented | Selector returns an empty set | No sample; does not automatically equal value 0 |
| Most recent sample is older than lookback | Instant selector has no element | Cannot assert current state |
| Historical query at a time when target was active | May return past values | Does not prove the target is currently active |

```promql
# Target is present, but scrape failed at the evaluation timestamp
up{job="api"} == 0

# No up series exists for the selector at the evaluation timestamp
absent(up{job="api"})

# In the past 15 minutes, was any up sample received?
count_over_time(up{job="api"}[15m])
```

`count_over_time` takes a **range vector** and counts the raw samples per series in the window. It does **not** count the number of range query evaluations or the number of times the target was UP.

### Graphs can have gaps even when the expression is correct

Suppose the API disappeared and Prometheus can no longer scrape it; the Graph may show **gaps**. Do not set "null as zero" on every Grafana panel to fill gaps, because doing so turns an observability failure into a fake 0 chart.

Additionally, if an exporter attaches explicit timestamps to samples, staleness/lookback behavior may differ from the usual case; check `honor_timestamps` and `track_timestamps_staleness` settings if confusing issues occur.

## 11. `offset` and `@`: selecting historical data in instant or range queries

`offset` and `@` are **PromQL modifiers**, not `start/end/step` parameters of the HTTP request.

### `offset`: reading data before the evaluation time

```promql
# At each evaluation timestamp, get the value from 1 hour ago
up{job="api"} offset 1h

# At each evaluation timestamp, use the 5-minute window from 1 hour ago
rate(http_requests_total{job="api"}[5m] offset 1h)
```

In an instant query at 10:00, `offset 1h` reads data around 09:00. In a range query from 10:00 to 11:00, the same expression reads around 09:00–10:00 for each step. Therefore, each point of the range query still has an evaluation timestamp in 10:00–11:00, while the data **is fetched from one hour earlier**.

### `@`: choosing a fixed timestamp

```promql
up{job="api"} @ 1704067200

# For a range query, start() and end() are fixed timestamps of the entire range
up{job="api"} @ start()
up{job="api"} @ end()
```

When `@` points to a fixed timestamp, the steps of `query_range` may all read **the same data timestamp**, so a flat line on the graph is **valid behavior**, not Prometheus failing to run multiple times.

In an instant query, `start()` and `end()` equal the single evaluation timestamp. In a range query, they are the request's `start` and `end`, respectively, held constant across all steps.

### Do not confuse `time()` with `timestamp(metric)`

`time()` is the **evaluation** timestamp; `timestamp(metric)` is the timestamp of the **selected sample**. With `offset`/`@`, these two timestamps can intentionally differ.

## 12. Prometheus UI: what do Table and Graph use?

Prometheus has an expression browser at `/graph` (the interface may vary by version). According to official documentation:

- **Table:** used to view **instant query results** at one timestamp.
- **Graph:** used to view **range query results** over a time frame.

### Workflow for inspecting an `up` metric

1. Open the Prometheus UI in an authorized environment, e.g., `http://127.0.0.1:9090/graph`.
2. Enter `up{job="api"}` into the expression input.
3. In **Table**, inspect the `job`, `instance` labels and `0`/`1` values at one point in time.
4. Switch to **Graph**, select a display range such as **Last 1 hour**; the UI may adjust the number of steps to plot the data.
5. If a brief target downtime appears, narrow the time range or lower the step resolution as needed.

**Do not change the PromQL expression just because you switched from Table to Graph**: what matters is that the evaluation mode and timestamps change. An expression that returns valid results in Table but is empty in Graph can be caused by the selected time range, step, staleness, or lack of historical data within retention.

### When you want to look up a point in the past

Use the time picker option in Table (if supported by your UI version), or call the API `/api/v1/query?time=...`. You do not need to switch to Graph just because you want to query an old timestamp.

### When should you start from Table?

For new queries or high cardinality, check **Table first** to see the number of series, labels, and value types. After filtering/aggregating sufficiently, view Graph; plotting tens of thousands of series can cause heavy load on Prometheus and the browser.

## 13. Grafana: Query type, time range, and step can change chart shape

With a Prometheus data source, Grafana can use a **range query** for time-series panels and an **instant query** for tables, stats, or queries needing only one timestamp. Many Grafana versions allow selecting **Query type: Range, Instant, or Both**; naming and behavior can vary by UI/plugin version.

| Scenario | Mode to consider | Reason |
| --- | --- | --- |
| Stat "number of targets UP right now" | Instant | Needs one value at the latest timestamp |
| Chart of requests/second over 24h | Range | Needs multiple timestamps |
| Table of 10 instances' current RAM usage | Instant | One value/instance at the evaluation timestamp |
| Detecting a 5-minute latency spike during the day | Range, tune step / window | Too coarse a step can miss the spike |
| Comparing current load vs 1h ago | Instant with `offset` or two queries | Needs precise control of data timestamps |
| Periodic alerting rule | Instant evaluation at each rule cycle | Does not run `query_range` to fire |

### `$__interval` and `$__rate_interval`

Grafana has variables/macros interpolated before sending PromQL to the data source. Common ones:

- `$__interval`: resolution suited to the time range, panel width, and minimum query interval.
- `$__rate_interval`: `rate()` calculation window computed by Grafana to reduce the risk of a window that is too short relative to the scrape interval.

Example in Grafana:

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[$__rate_interval])
)
```

This is **Grafana macro syntax**, not a PromQL literal that Prometheus understands on its own when pasted directly into the UI. Grafana substitutes the macro with an actual duration before sending the query.

Do not confuse `$__interval` with `scrape_interval`: it relates to **presentation and query step**; if set too coarsely, the graph can miss short fluctuations. In Grafana, inspect **Query Inspector** to see the request sent, `start/end/step`, and the expression after macro interpolation.

### Stat panel taking the last value from a range differs from direct instant

A Stat panel may take **last non-null** from a **range query** instead of actually sending an instant query. When the range's last timestamp does not align with "now", or when there is stale data, the Stat value can differ from an instant query. Check the panel's query mode and reduction operation before concluding the metrics source is wrong.

## 14. HTTP API: GET, POST, error codes, limits, and security

Both `query` and `query_range` support **GET** and **POST**. For long expressions, POST with `application/x-www-form-urlencoded` helps avoid URL length limits on proxies/servers.

### GET with URL encoding

```bash
curl -fsSG \
  --data-urlencode 'query=sum(rate(http_requests_total{job="api"}[5m]))' \
  --data-urlencode 'time=2024-01-01T00:01:00Z' \
  'http://127.0.0.1:9090/api/v1/query'
```

### POST range query

```bash
curl -fsS -X POST \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=sum(rate(http_requests_total{job="api"}[5m]))' \
  --data-urlencode 'start=2024-01-01T00:00:00Z' \
  --data-urlencode 'end=2024-01-01T01:00:00Z' \
  --data-urlencode 'step=1m' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

**POST is not a mechanism to modify the TSDB.** Both endpoints execute read queries; Prometheus HTTP reload/admin endpoints are a separate group that require separate access control.

### Error codes to understand

| HTTP status | Common context |
| --- | --- |
| `2xx` | API processed successfully; data may be **empty**, and warnings may still accompany it |
| `400` | Missing parameter, invalid `step`, out-of-order timestamps, or wrong parameter type |
| `422` | Unexecutable expression or invalid PromQL type for the context |
| `503` | Query timed out or canceled per API mechanism |
| `401/403` | Authentication/authorization at Prometheus, reverse proxy, or gateway depending on deployment |

Do not rely on HTTP 200 to conclude "target is healthy": an `up{job="api"}` query can return an **empty vector** with `status: success`.

### `limit` does not guarantee a lightweight query

`limit=100` caps the number of **returned** series; it does not necessarily reduce the number of series/samples the engine had to look up or process to compute the result. To reduce cost, choose tight selectors, reasonable time ranges/steps, use recording rules, and configure server-side query limits.

### Access permissions for observability data

The HTTP query API can expose service names, hostnames, internal addresses, organizational labels, and infrastructure indicators. Do not expose port 9090 directly to the Internet without proper auth/TLS/firewall or reverse proxy; avoid placing credentials in URLs, shell history, or logs.

## 15. Performance: small `step` and long time frames can be very expensive

Suppose a dashboard wants to plot 24 hours:

| `step` | Expected evaluation timestamps (`24h/step + 1`) |
| --- | ---: |
| 10s | 8.641 |
| 15s | 5.761 |
| 1m | 1.441 |
| 5m | 289 |
| 1h | 25 |

This is the number of **evaluation timestamps**, before multiplying by the number of resulting series and the amount of raw samples `rate()` must read. If there are 5,000 series and `step=15s` over 24 hours, the result could contain up to roughly **28.8 million timestamp/value pairs** if series have data at every step — very heavy for the backend, network, and browser.

Rough estimation example:

```text
24 hours = 86,400 seconds
step = 15 seconds
steps = 86,400 / 15 + 1 = 5,761

5,000 series × 5,761 steps = 28,805,000 potential result points
```

This is an **estimate of returned points**, not the exact number of raw samples read from TSDB or bytes of RAM. Factors such as lookback, range selectors, chunk compression, native histograms, subqueries, remote read, and caching affect actual cost.

### Guidelines for choosing resolution

1. Query only **the labels/series needed for viewing**, rather than the entire cluster on every panel.
2. Keep `step` close to the needed display resolution; do not request thousands of points for a panel a few hundred pixels wide without a specific analytical goal.
3. For Counter rates, choose `[5m]` or a window long enough for multiple scrapes; do not mechanically set the window equal to `step`.
4. When you need to catch brief spikes, reduce `step` or use an appropriate over-time function and inspect raw data.
5. If an expensive expression is shared by many panels/alerts, consider a **recording rule** to precompute it and query the result.
6. Read `stats` and warnings in the HTTP API to spot slow/sample-heavy queries when supported by the server.
7. Do not rely on `limit` as the sole cost-protection mechanism.

### Recording rules do not depend on a dashboard's range query

Prometheus typically evaluates recording/alerting rules **on each tick according to the rule group's `evaluation_interval`**. A dashboard can use `query_range` to plot the history of that recording rule. If the recording rule only runs every 1 minute, a range query with `step=10s` **does not generate new recorded values every 10 seconds**; it merely evaluates the selector of the pre-recorded series at denser timestamps.

## 16. Common discrepancy scenarios and troubleshooting

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Table shows `up=1`, but Graph has many `0` points | Instant checks one timestamp; Graph spans earlier scrape failures | Compare time range and historical target state |
| Graph is empty, yet current instant query has the metric | Historical range is outside retention, wrong step/time range, or query hits timestamps without data | Set start/end near present, inspect raw metric |
| Historical instant query differs from "now" value | `time` is a past timestamp | Check `time()` and query parameters |
| Graph has identical values across many steps despite sparse scrapes | Instant selector uses the latest sample within lookback | Compare `timestamp(metric)` with `time()` |
| Graph breaks off when target is deleted | Staleness / series no longer exists | Service Discovery, `up`, lookback |
| `rate()` is empty even though raw Counter has one sample | Window lacks at least two valid samples | Widen `[5m]`, check scrape interval |
| `query_range` with `metric[5m]` returns an error | Root expression is a range vector | Use an instant query for raw range, or `rate(metric[5m])` for range query |
| Chart misses a 2-minute spike | `step` too coarse or aggregation window smooths it out | Narrow time range, lower step, inspect raw metric |
| Two Grafana panels give different results | Different query type, reduce function, `$__rate_interval`, or timezone | Query Inspector, inspect final PromQL |
| API returns 200 and `result: []` | Selector matches nothing, series is stale, or no data at timestamp | Query `up`, Targets, verify labels/time |
| HTTP 400 on range query | Missing `step`, out-of-order times, or invalid format | Verify `start/end/step` |
| Query timeout on Graph | Too many series/steps, wide range window, or heavy subquery | Narrow scope, increase step reasonably, use recording rules |
| Graph shifted in hours compared to logs | UI timezone differs from UTC, parsing timestamp without offset | Use RFC3339 with `Z` or explicit timezone offset |
| Last point of Graph differs from instant query | `end` does not align with last step; lookback, panel reduction | Compare exact evaluation timestamps |

## 17. Step-by-step hands-on lab with Prometheus UI and API

Assume Prometheus is scraping job `api` and `up{job="api"}` has data. If your environment uses a different job name, substitute the corresponding selector. Do not run commands that affect production data; the examples below are **read-only**.

### Step 1 — View Table at the current time

```promql
up{job="api"}
```

**Expected:** one row per selected target at the query timestamp, with labels `job`, `instance` and sample `0`/`1`. If empty, inspect targets rather than immediately concluding everything is DOWN.

### Step 2 — View Graph over the last hour

Keep the same expression `up{job="api"}`, switch to Graph, and select Last 1 hour. **Expected:** a timeline of observed states; this is the result of multiple evaluations, not a single instant vector drawn as an "always constant series".

### Step 3 — Pin a timestamp to compare

Call the instant API with `time`:

```bash
curl -fsSG \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=2024-01-01T00:00:30Z' \
  'http://127.0.0.1:9090/api/v1/query'
```

**Expected:** scalar value `1704067230`, even if the TSDB holds no metrics from 2024, because `time()` does not read a historical series.

### Step 4 — Call the range API with the same expression

```bash
curl -fsSG \
  --data-urlencode 'query=time()' \
  --data-urlencode 'start=2024-01-01T00:00:00Z' \
  --data-urlencode 'end=2024-01-01T00:01:00Z' \
  --data-urlencode 'step=30s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

**Expected:** a matrix containing a sequence of values corresponding to the three evaluation timestamps; each point has its corresponding timestamp as its value. This is a great **TSDB-independent** range query test to distinguish "running multiple times" from "fetching raw samples in a range vector".

### Step 5 — Observe an actual data window

```promql
up{job="api"}[5m]
```

Use an instant query/Table to view the raw samples in the window; do not send this expression directly as the root of `query_range`. Compare the sample timestamps with the steps in the Graph of `up{job="api"}`.

### Step 6 — Change range query resolution

Over a 1-hour range, run `up` with `step=15s` and then `step=5m`. **Expected:** the number of evaluation timestamps and JSON point count differ; the scrape schedule and raw data in TSDB **do not change**.

### Step 7 — Counter rate

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

Run on Table and Graph. **Expected:** Table gives the rate at one point in time; Graph gives the rate recomputed at each step. The `[5m]` window is applied **independently for each step** of the Graph.

### Step 8 — Check sample freshness

```promql
time() - timestamp(up{job="api"})
```

If the number of seconds is unusually large, inspect `scrape_interval`, target status, scrape timestamps, and lookback. Do not assume "stale sample means the host is definitely DOWN"; observation pipelines have their own limits.

## 18. Exercises and solutions

### Exercise 1 — Counting steps in a range query

**Prompt:** `start=10:00:00`, `end=10:02:00`, `step=45s`. How many evaluation timestamps are there?

**Answer:**

```text
10:00:00
10:00:45
10:01:30

floor(120 / 45) + 1 = 3
```

There is no 10:02:00 timestamp because it does not fall on the step sequence starting from `start`.

### Exercise 2 — Does a range query need a range selector?

**Prompt:** You want to plot `up` over 6 hours. Must you use `up[6h]` in `query_range`?

**Answer:** No. Use `query=up` with `start/end/step`. `up[6h]` is a root **range vector**, invalid in `query_range`. If you want to inspect raw samples over 6 hours at one point in time, use `/api/v1/query` with `query=up[6h]`.

### Exercise 3 — Same PromQL, different JSON

**Prompt:** `query=up` returns `resultType=vector` via `/query` but returns `matrix` via `/query_range`. Did PromQL change type?

**Answer:** No. PromQL `up` is an instant vector at every step. The range API aggregates those evaluations into a JSON matrix to plot history.

### Exercise 4 — 30-second scrape interval, 5-second step

**Prompt:** If `scrape_interval=30s` and `step=5s`, does the range query generate additional metric samples every 5 seconds?

**Answer:** No. Prometheus still scrapes on a 30-second schedule. At the 5-second steps, the instant selector may re-select the same most recent sample within lookback. Thus there are more result points, but no additional raw samples.

### Exercise 5 — Counter rate has no value at the start of a chart

**Prompt:** A service just started and only has one Counter sample. `rate(counter[5m])` returns empty at some steps.

**Answer:** `rate()` typically needs at least two valid samples in the window to estimate a rate. Wait for enough scrapes or choose an appropriate window; do not force empty data to 0 and interpret it as zero throughput.

### Exercise 6 — Target missing in Table, yet present in yesterday's Graph

**Prompt:** Currently, `up{instance="old-pod"}` returns no value; the Graph from the previous day still has a line.

**Answer:** The target may have been removed from discovery and marked stale, while historical data remains stored. This is not a contradiction, nor does it prove the target is currently DOWN with value 0.

### Exercise 7 — Two timestamps picking different sample times

**Prompt:** There is a sample `up=1` at 10:00:15, and a query at 10:00:22 returns 1. Why can the JSON timestamp be 10:00:22?

**Answer:** For an instant selector, the engine selects the nearest prior sample within lookback to **evaluate at 10:00:22**. The vector result carries the evaluation timestamp; use `timestamp(up)` to obtain the timestamp of the selected raw sample.

### Exercise 8 — Grafana Stat differs from Graph's last point

**Prompt:** A Stat panel displays 1, while the Graph's last point displays 0. Is Prometheus wrong?

**Answer:** Not enough evidence. Check whether Stat calls an instant query or uses last non-null from a range; whether Graph's last step coincides with "now"; and whether selectors, timezone, dashboard variables, and query macros match.

### Exercise 9 — `offset` and `query_range`

**Prompt:** Which time interval's data does `up offset 1h` over a range query from 10:00–11:00 represent?

**Answer:** Data is selected shifted back by one hour at each step, corresponding to 09:00–10:00, while the **evaluation/display** timestamps remain in 10:00–11:00.

### Exercise 10 — Calculating result point count

**Prompt:** 200 series with continuous data, a 2-hour range query, `step=1m`. What is the maximum number of points?

**Answer:** `floor(7200/60)+1=121` timestamps; at most `200 × 121 = 24,200` timestamp/value pairs, assuming every series has a result sample at every timestamp. This is not the number of raw samples Prometheus scraped or the TSDB read.

## 19. Checklist before releasing a query or dashboard

1. Is the goal **a single point in time** or **changes over an interval**?
2. Did you pick the right `/api/v1/query` or `/api/v1/query_range`?
3. For an instant query, is `time` the current time or the intended historical timestamp?
4. For a range query, are `start/end` RFC3339/Unix timestamps with the right timezone, `start ≤ end`, and `step > 0`?
5. Did you compute the number of evaluation timestamps and remember `end` does not have to match the last step?
6. Did you distinguish `query_range` from a PromQL **range vector** `metric[5m]`?
7. Is the root expression of the range query a valid **scalar or instant vector**?
8. Does the `rate(...[5m])` window contain enough samples relative to `scrape_interval`?
9. Did you distinguish **display step**, **scrape interval**, **rule evaluation interval**, and **lookback**?
10. When comparing points, did you distinguish **evaluation** timestamps from **source sample** timestamps?
11. Did you properly evaluate `up=0`, **absence**, staleness, and missing targets?
12. Have Grafana Query type, time range, timezone, `$__interval`, and `$__rate_interval` been verified via Query Inspector?
13. Is the JSON result `vector` or `matrix`, and does the application read `value`/`values` properly?
14. Are `warnings`/`infos` read when using native histograms or complex expressions?
15. Are overly broad queries, too many series, or overly dense steps prevented?
16. When using `offset`/`@`, are the displayed result timestamps interpreted accurately?
17. Is there a plan for recording rules if the same heavy calculation is queried continuously?
18. For alerting rules, did you remember rules are evaluated instantaneously per cycle rather than via `query_range`?

**Conclusion:** An **instant query** answers "what is this expression equal to **at one point in time**?", while a **range query** answers "how does that expression change **across multiple points in time**?". Both use **the same PromQL**; the difference lies in the time parameters and number of evaluations. By mastering `time`, `start/end/step`, lookback, staleness, and `rate()` windows, operators can accurately read Prometheus/Grafana graphs, design alerting rules, and avoid confusing empty data with a value of 0.

### Official references

- [Prometheus – HTTP API: Instant queries and Range queries](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus – Querying basics: Query evaluation, staleness, lookback](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Expression browser: Table and Graph](https://prometheus.io/docs/visualization/browser/)
- [Prometheus – PromQL functions: rate, timestamp, time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – PromQL operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Grafana – Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
