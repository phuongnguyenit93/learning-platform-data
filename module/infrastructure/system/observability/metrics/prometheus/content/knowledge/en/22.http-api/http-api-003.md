# Range Queries via /api/v1/query_range with start, end, and step

## 1. The problem: fetching Prometheus data for time-series charts

An admin application or Grafana dashboard needs to display the HTTP request rate of the `checkout` service from 09:00 to 10:00, with one point per minute. Instead of downloading every raw scrape sample and calculating manually, the client can call the **Prometheus HTTP API**:

~~~text
GET /api/v1/query_range
    ?query=<URL-encoded PromQL>
    &start=<start timestamp>
    &end=<end timestamp>
    &step=<interval between evaluations>
~~~

Example:

~~~bash
curl --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'start=2026-12-01T09:00:00+07:00' \
  --data-urlencode 'end=2026-12-01T10:00:00+07:00' \
  --data-urlencode 'step=1m'
~~~

Assuming Prometheus has data for the requested time window, the API returns JSON with `data.resultType="matrix"`, where each series contains timestamps and values **evaluated by PromQL at each timestamp**.

Three misconceptions commonly cause bugs:

1. **`query_range` does not mean “return all raw samples in the interval.”** It evaluates the same PromQL expression repeatedly at timestamps `start, start+step, ...`.
2. **`step` is not `scrape_interval`.** Scrape determines when data is collected; step determines the resolution of query results.
3. **`[5m]` in `rate(metric[5m])` is not the length of the whole query.** Each point on the graph is calculated from its own five-minute window, looking back from that evaluation timestamp.

This lesson belongs to the **HTTP API** chapter, module `OBSERVABILITY_METRICS_PROMETHEUS`. It connects Prometheus operations from time-series metrics, scraping, discovery/relabeling to PromQL, label design, recording/alerting rules, TSDB storage, Grafana, and query-cost/cardinality control.

### Learning objectives

After this lesson, you can:

- Send `GET` or `POST` requests to `/api/v1/query_range` with accurate `query`, `start`, `end`, `step`.
- Use RFC3339 or Unix seconds timestamps without confusing milliseconds and timezones.
- Calculate the number of evaluation steps and predict the last point when `end` does not divide evenly by `step`.
- Understand the relationship between range queries, instant queries, instant selectors, lookback, staleness, and range selectors.
- Explain the `matrix` JSON format, string-encoded values, and native histogram samples.
- Balance resolution between chart readability and CPU/TSDB cost.
- Interpret missing data, `success` status with `warnings/infos`, and HTTP error codes.
- Write practical queries for uptime, throughput, error ratio, and p95 latency.
- Distinguish historical range queries, display downsampling, and recording-rule precomputation.

## 2. Mental model: repeating an instant query across multiple timestamps

PromQL can be evaluated at **one timestamp** or **many timestamps**. For `/api/v1/query_range`, Prometheus behaves semantically equivalent to:

~~~text
for t = start; t <= end; t = t + step:
    vector_t = evaluate_promql(query, evaluation_time=t)
    append vector_t into returned time series
~~~

The snippet above is **pseudocode to understand semantics**, not a description of engine internals or a shell loop that users should run.

~~~mermaid
flowchart LR
    A["Client: query + start + end + step"] --> B["Prometheus /api/v1/query_range"]
    B --> C["Evaluate PromQL at t0"]
    B --> D["Evaluate at t0 + step"]
    B --> E["Evaluate at t0 + 2×step ..."]
    C --> F["Merge results by label set"]
    D --> F
    E --> F
    F --> G["JSON matrix: each series has values[]"]
    G --> H["Grafana / application chart"]
~~~

### 2.1. Five-timestamp example

Given:

~~~text
start = 2026-12-01T00:00:00Z
end   = 2026-12-01T00:04:00Z
step  = 60s
~~~

The evaluation timestamps are:

~~~text
00:00:00
00:01:00
00:02:00
00:03:00
00:04:00
~~~

**Both start and end are inclusive** if `end` falls on a step grid timestamp.

At each timestamp, an expression like `up{job="prometheus"}` returns **one current sample/series** (if the selector finds a valid sample). Those five results are collected into `values[]` of the corresponding series.

### 2.2. Number of evaluation timestamps

With `end >= start` and `step > 0`, ignoring server safeguard limits, the number of evaluations on the time grid is:

~~~text
N = floor((end - start) / step) + 1
~~~

If `start=00:00`, `end=00:05`, and `step=60s`, then N=6 (timestamps 00:00 through 00:05).

If `end=00:05:20`, still with `step=60s`, the last point is **00:05:00**; there is no 00:05:20 point because the next step 00:06:00 lies after `end`.

When `start=end`, one timestamp can be evaluated. If `end<start` or `step<=0`, the request is invalid. The existence of an evaluation timestamp **does not guarantee a sample will be returned** at that timestamp.

### 2.3. Range query vs. range vector

Three commonly conflated concepts:

| Concept | Example | Meaning |
| --- | --- | --- |
| **Range query** over HTTP | `/api/v1/query_range?start=...&end=...&step=...` | Repeatedly evaluates PromQL multiple times |
| **Range vector selector** in PromQL | `http_requests_total[5m]` | Set of samples **within 5 minutes before an evaluation time** |
| **Subquery** in PromQL | `(rate(http_requests_total[5m]))[1h:1m]` | Evaluates a sub-expression on a time grid inside PromQL |

The `query_range` endpoint requires the root expression to have type **instant vector or scalar**. A bare range vector like `up[5m]` is not a valid root result for API charting; wrap it in a function returning an instant vector:

~~~promql
avg_over_time(up[5m])
rate(http_requests_total[5m])
max_over_time(node_load1[1h])
~~~

Do not refer to `query_range` as a raw TSDB chunk download feature; results come from the **query engine**, not a dump of original points.

## 3. Required parameters: query, start, end, and step

The HTTP API provides two methods for the endpoint:

~~~http
GET /api/v1/query_range
POST /api/v1/query_range
~~~

Core parameters:

| Name | Required | Format | Purpose |
| --- | --- | --- | --- |
| `query` | Yes | URL-encoded PromQL string over HTTP | Expression evaluated at every step |
| `start` | Yes | RFC3339 or Unix timestamp **seconds** | First evaluation timestamp, inclusive |
| `end` | Yes | RFC3339 or Unix timestamp **seconds** | Upper time bound, inclusive if aligned with step |
| `step` | Yes | Duration such as `15s`, `1m` or float seconds | Spacing between two evaluations |
| `timeout` | No | Positive duration such as `30s` | Query timeout, capped by server limit |
| `limit` | No | Integer, `0` disables limit via this param | Caps **number of returned series**, not points/series |
| `lookback_delta` | No | Duration such as `5m` or seconds | Overrides lookback for this query |
| `stats` | No | e.g., `true` or `all` on supporting servers | Adds query statistics to the response |

Some Prometheus versions add query-cost limiting parameters behind a feature flag; check OpenAPI/docs for **the exact running version** before using them. For basic practice, the first four parameters suffice.

### 3.1. `query` is a PromQL expression, not necessarily a bare metric name

You can pass a selector:

~~~promql
up{job="checkout"}
~~~

or a complex expression:

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

When sending over HTTP, you must URL-encode spaces, parentheses, curly braces, operators, and `+`/`&`/`=` characters that can appear in PromQL.

Using `curl --data-urlencode`, for example, avoids many errors caused by manual query-string concatenation.

### 3.2. `start` and `end` denote evaluation timestamps, not raw data fetch bounds

Example:

~~~text
start=2026-12-01T00:00:00Z
end=2026-12-01T01:00:00Z
step=1m
~~~

Prometheus evaluates **61 timestamps** (from minute 00 to minute 60). With `query=rate(http_requests_total[5m])`, the first timestamp 00:00 needs counter samples from **the 5 minutes before 00:00**.

Therefore, the engine may read data **prior to `start`** to compute PromQL windows. Reading data before the requested start is not a bug.

### 3.3. `step` is evaluation resolution

Valid parameter examples:

~~~text
step=30s
step=1m
step=120
step=0.5
~~~

Duration and numeric seconds forms have the same meaning when equivalent: `step=1m` equals 60 seconds; `step=120` equals two minutes.

Do not confuse:

~~~text
step=60      # 60 seconds
step=60s     # 60 seconds
step=60ms    # 0.06 seconds, very dense
~~~

Choosing a `step` that is too small can generate thousands to millions of evaluation timestamps, hitting API limits or timeouts. Choosing a `step` that is too large can miss brief spikes.

## 4. RFC3339 timestamps, Unix seconds, and timezones

### 4.1. Two ways to represent the same timestamp

Prometheus accepts timestamps:

~~~text
2024-01-01T00:00:00Z
1704067200
~~~

Both represent **2024-01-01 00:00:00 UTC**. The Unix timestamp here is **seconds since epoch**; fractional decimals may be used for sub-second precision.

Common mistake:

~~~text
1704067200000
~~~

This is typically Unix **milliseconds** from JavaScript/Java and will be interpreted as **seconds** if passed directly to the API—either a far-future timestamp or rejected. Before sending millisecond timestamps, you must **divide by 1000**.

### 4.2. Time in Vietnam

These two RFC3339 values refer to **the exact same point in time**:

~~~text
2026-12-01T09:00:00+07:00
2026-12-01T02:00:00Z
~~~

Since Vietnam uses UTC+07:00, either `+07:00` or converting to `Z` (UTC) works as long as the timestamp is formatted validly.

When building multi-region dashboards, prefer normalizing stored/transmitted timestamps to UTC and **converting display format only on the client**. Never send a timezone-less timestamp like “2026-12-01 09:00” assuming Prometheus knows the user's local time.

### 4.3. RFC3339 needs encoding in URLs

The `+` sign in timezone `+07:00` is commonly decoded as a space by form decoders if concatenated manually into a URL:

~~~text
start=2026-12-01T09:00:00+07:00
~~~

Therefore use:

~~~bash
curl --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'start=2026-12-01T09:00:00+07:00' \
  --data-urlencode 'end=2026-12-01T10:00:00+07:00' \
  --data-urlencode 'step=1m'
~~~

or use `Z` with the hour offset converted. Avoid “fixing” it by deleting `+07:00` without adjusting the hour, as that shifts the evaluation window by seven hours.

### 4.4. Retention and future data notes

A valid timestamp does not mean TSDB holds data at that timestamp. Querying further into the past than retention may return:

~~~json
{"status":"success","data":{"resultType":"matrix","result":[]}}
~~~

This **does not prove the metric never existed before**; data may have aged out of retention. Querying into the future likewise creates no future samples.

## 5. Basic practice with curl GET

Assume Prometheus Server is running locally on port 9090.

### 5.1. Query `up` health over five minutes

~~~bash
curl --fail-with-body --get \
  'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T00:05:00Z' \
  --data-urlencode 'step=1m'
~~~

**Compatibility note:** `--fail-with-body` requires a curl version supporting this flag. On older curl, you can substitute `--fail --silent --show-error`, though HTTP error body handling will differ.

This request evaluates `up{job="prometheus"}` at **six timestamps**:

~~~text
00:00, 00:01, 00:02, 00:03, 00:04, 00:05 UTC
~~~

Actual output depends on whether Prometheus holds data for 2026-12-01; the JSON examples below are **illustrative data**, not output from a live machine run.

### 5.2. Query throughput from a counter

~~~bash
curl --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'start=2026-12-01T09:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:00:00Z' \
  --data-urlencode 'step=1m'
~~~

At each minute T, `rate(...[5m])` estimates requests/second **over a five-minute window ending at T**. Do not take quantiles of a cumulative counter and call that throughput or latency.

If the application metric is `http_server_requests_seconds_count` (Micrometer/Spring Boot) instead of `http_requests_total`, update the metric name and labels according to the actual `/actuator/prometheus` output.

### 5.3. Inspecting responses concisely with jq

~~~bash
curl --silent --show-error --get \
  'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T00:05:00Z' \
  --data-urlencode 'step=1m' \
  | jq '{
      status,
      warnings: (.warnings // []),
      infos: (.infos // []),
      resultType: .data.resultType,
      series: (.data.result | length)
    }'
~~~

Use `jq` to quickly check series count without flooding the terminal with full JSON. If JSON contains native histograms, payloads can be very large; do not log raw responses unboundedly in production.

## 6. Sending form-encoded POST to avoid overly long URLs

When expressions are long or proxies enforce URL length limits, the API supports `POST /api/v1/query_range` with body type:

~~~http
Content-Type: application/x-www-form-urlencoded
~~~

Example:

~~~bash
curl --request POST \
  'http://localhost:9090/api/v1/query_range' \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=sum by (service) (rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'start=2026-12-01T09:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:00:00Z' \
  --data-urlencode 'step=60s'
~~~

**Distinction:**

- With `GET`, `curl --get --data-urlencode` puts encoded parameters into the URL.
- With `POST`, omit `--get`; `--data-urlencode` sends parameters in the form body.
- Both invoke **the exact same semantic endpoint**, not a different query language.
- Do not send an arbitrary JSON body assuming this endpoint parses `query/start/end/step` from JSON; use form-encoded per the official interface.

Some deployments sit behind reverse proxies/auth gateways; check route, method policy, authentication, and rate limiting for that environment.

## 7. Reading matrix JSON responses

### 7.1. Response shape for float samples

An **illustrative** response (not reflecting live data from any specific Prometheus):

~~~json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "checkout",
          "instance": "checkout-a:9090"
        },
        "values": [
          [1704067200, "1"],
          [1704067260, "1"],
          [1704067320, "0"]
        ]
      },
      {
        "metric": {
          "__name__": "up",
          "job": "checkout",
          "instance": "checkout-b:9090"
        },
        "values": [
          [1704067200, "1"],
          [1704067260, "0"],
          [1704067320, "1"]
        ]
      }
    ]
  }
}
~~~

The timestamps above are Unix seconds corresponding to **2024-01-01 00:00, 00:01, 00:02 UTC**; suppose the query used `start/end/step` matching those three timestamps.

Fields:

- `status="success"`: request succeeded at the API layer.
- `data.resultType="matrix"`: range query result.
- `data.result[]`: list of **time series** in the result, each having label set `metric`.
- `metric`: label name/value pairs of the series after evaluating the expression.
- `values[]`: list of `[timestamp_seconds, "sample_value"]` pairs.
- Values `"1"` and `"0"` are **JSON strings**, so clients must parse them to numbers for arithmetic.

Why are sample values strings? JSON has no standard numeric representation for `NaN`, `+Inf`, and `-Inf`. Prometheus transmits float values as strings to preserve special cases.

### 7.2. Matrix results do not have to contain every step

For example, a series having samples only at 00:00 and 00:02:

~~~json
{
  "metric": {"job": "checkout", "instance": "checkout-a:9090"},
  "values": [
    [1704067200, "1"],
    [1704067320, "1"]
  ]
}
~~~

This **does not mean** Prometheus interpolates zero at 00:01. It may reflect that the selector found no valid sample at that step, the metric did not exist yet, or it became stale.

**Do not auto-fill zero for every missing slot** without understanding the metric: 0 requests/s differs from missing data, and `up=0` differs from a vanished target.

### 7.3. Completely empty results

~~~json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": []
  }
}
~~~

The only certain meaning: **the expression produced no time series across the requested evaluation range**. Possibilities:

- Wrong metric name/label selector.
- Data expired past retention.
- Metric had not started scraping yet.
- Series was stale or lacked valid samples at those steps.
- Expression used division/vector matching that yielded empty.
- Function needed range samples but lacked sufficient data.
- Result groups were dropped due to sample-type/bucket incompatibility with a warning.

Do not treat HTTP 200 + empty result as “metric equals 0.”

### 7.4. Native histograms in responses

Prometheus may return native histogram samples in the `histograms` field alongside or instead of `values`:

~~~json
{
  "metric": {"job": "checkout", "instance": "checkout-a:9090"},
  "histograms": [
    [
      1704067200,
      {
        "count": "100",
        "sum": "24.5",
        "buckets": [
          [0, "0", "0.1", "60"],
          [0, "0.1", "0.3", "30"],
          [0, "0.3", "1", "10"]
        ]
      }
    ]
  ]
}
~~~

This is a **simplified JSON shape example**, not to be taken as the full schema/valid values for all native histogram types nor used as real measurement data.

In the real schema, each bucket has a boundary rule (open/closed), two boundaries, and a count. A series in a matrix can have `values`, `histograms`, or **both at different timestamps**; at any single timestamp, only one sample type exists. Clients must support both when querying native histograms.

For p95 duration, most clients should call `histogram_quantile(...)` to obtain **float values over time**, rather than estimating p95 manually from raw native histograms in the API.

## 8. `step` does not create extra raw samples or change `scrape_interval`

### 8.1. Case where step is smaller than scrape interval

Suppose Prometheus scrapes `up` every 30 seconds:

~~~text
Raw scrape samples:
00:00:00 -> up=1
00:00:30 -> up=1
00:01:00 -> up=0
~~~

You send a range query with `step=10s`:

~~~text
Evaluation steps:
00:00:00
00:00:10
00:00:20
00:00:30
00:00:40
00:00:50
00:01:00
~~~

At many intermediate steps between scrapes, the instant selector `up` can **reuse the latest sample within lookback**. The result may be:

~~~text
00:00:00 -> 1
00:00:10 -> 1
00:00:20 -> 1
00:00:30 -> 1
00:00:40 -> 1
00:00:50 -> 1
00:01:00 -> 0
~~~

This is **not interpolating** six new samples. It evaluates the same selector at seven timestamps, picking the valid underlying raw samples.

Increasing resolution from 30s to 1s **does not create one-second precision** if the source is only scraped once every 30 seconds.

### 8.2. Case where step is larger than scrape interval

With 15-second scrapes and `step=5m`, each evaluation of `up` yields only one point per five minutes. During a long interval between two points, `up=0` could have occurred and recovered, yet a sparsely sampled graph may **not show the incident**.

To measure the scrape success ratio within each window, use a time-aggregating expression, such as:

~~~promql
avg_over_time(up{job="checkout"}[5m])
~~~

This is the **average of `up` samples in the five-minute window**, not absolute proof of per-second availability. If scrapes are interrupted long enough to leave few samples, the value also has bias; evaluate telemetry completeness separately.

### 8.3. Lookback delta and staleness

Instant selectors typically use the latest sample **within the lookback window** (Prometheus defaults typically to around 5 minutes) at evaluation time, subject to staleness markers. If a series stops being exposed and its sample becomes too old or marked stale, it can disappear from the range query starting at some step.

This explains why:

- A series can have **gaps** in `values[]`.
- A series removed from discovery can stop appearing even though TSDB still holds older samples.
- Merely reducing `step` cannot recover absent or stale data.
- Overriding `lookback_delta` for a query can change whether old samples are used, but does not fix scrape failures or turn stale data into fresh data.

**Do not inflate lookback excessively to hide telemetry errors** if the dashboard informs real-time operational decisions.

## 9. `step` and the window in `rate(metric[W])` are two separate controls

### 9.1. Explaining with a timeline

Query:

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

API parameters:

~~~text
start = 09:00
end   = 09:10
step  = 1m
~~~

Prometheus evaluates:

~~~text
t=09:00 -> rate over [08:55, 09:00]
t=09:01 -> rate over [08:56, 09:01]
t=09:02 -> rate over [08:57, 09:02]
...
t=09:10 -> rate over [09:05, 09:10]
~~~

The intervals above are **intuitive descriptions**, not exact boundary rules for every function. In PromQL, range selectors generally include samples in a half-open (open-start, closed-end) window.

By choosing `[5m]`, each point represents the estimated average request rate over a five-minute window, updated every `step=1m`.

### 9.2. Changing step does not change rate window length

If you change to:

~~~text
step=10s
~~~

while keeping:

~~~promql
rate(http_requests_total[5m])
~~~

the point count increases roughly sixfold over the same time span compared to `step=1m`, yet **each point still uses a 5-minute window**.

If you change the range selector to `[1m]` while keeping `step=1m`, each point uses **one minute of counter samples**. With sparse scrapes or jitter, there may be too few samples to compute `rate` or results will be noisier.

### 9.3. Guidelines for choosing a rate window

Do not apply one fixed formula to every system. Some operational guidelines:

- The rate window must contain **enough counter samples** for a meaningful estimate.
- Usually it needs to be multiple times larger than `scrape_interval` to tolerate jitter/missed scrapes; many dashboards use a few minutes or more.
- Long windows smooth the rate curve but react more slowly to spikes.
- Short windows react quickly but are noisier and risk missing data.
- In Grafana, `$__interval` relates to query resolution; `$__rate_interval` is designed to pick a range for `rate` based on interval and scrape settings. They **are not the same variable** and cannot be swapped arbitrarily.

### 9.4. Do not assume step=60s turns rate into requests/minute

`rate(counter[5m])` yields values in **units/second**, regardless of whether `step` is 10s, 60s, or 5m. The `step` parameter controls **spacing between points**, not the value's unit.

If you need requests/minute, multiply `rate` by 60:

~~~promql
60 * sum(rate(http_requests_total[5m]))
~~~

Be sure to label the converted unit clearly and recognize it remains an estimated average rate, not an exact count per individual minute. If you need the count of events in a one-minute window, consider `increase(counter[1m])` and sample sufficiency conditions.

## 10. Practical queries for operational dashboards

The following metric names are illustrative; verify against your exporter, Micrometer/Spring Boot, or system recording rules.

### 10.1. Checking target scrape success

~~~promql
up{job="checkout"}
~~~

At each step, 1 usually means scrape succeeded and 0 means scrape failed. If a series **is absent**, do not assume 0: the target may have vanished from service discovery.

If the goal is detecting when the whole job vanishes:

~~~promql
absent(up{job="checkout"})
~~~

This function returns a sample of 1 when **no series exist** for the job at the evaluation timestamp. If one Pod remains, it will not detect another missing Pod; per-instance monitoring requires inventory/desired replicas.

### 10.2. Request/s traffic

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Result is requests/s per service. Apply `rate` **before** `sum` to handle counter resets per individual series.

### 10.3. HTTP 5xx ratio

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout",status=~"5.."}[5m])
)
/
on(service)
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

This yields a ratio from 0 to 1 when series align and the denominator has traffic. If no 5xx series has ever been created, the numerator may be empty; **it does not automatically return a 0 ratio**. A zero denominator also requires careful handling.

On charts, the `service` label is preserved only if the input metrics actually carry that label. If metrics only have `job`/`instance`, update the grouping accordingly.

### 10.4. P95 request duration from a classic histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout"
    }[5m])
  )
)
~~~

Keep `le` so the classic histogram retains bucket boundaries. Result is in **seconds** if duration is measured in seconds. It only works properly when instrumentation exposes suitable histogram buckets; many apps do not enable HTTP histograms by default.

### 10.5. P95 from a native histogram

If the corresponding metric contains native histogram samples:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds{job="checkout"}[5m])
  )
)
~~~

Do not group by classic `le` for native histograms. Incompatible histogram schemas can cause a service's result element to be dropped with a warning; API `status=success` does not guarantee every service has a p95.

### 10.6. Comparing against the previous day

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
-
on(service)
sum by (service) (
  rate(http_requests_total[5m] offset 1d)
)
~~~

At each step T, the right-hand side evaluates the metric at T−1 day. Both sides vector-match on `service`, so if a service was renamed or lacks historical series, the result can be empty for that service.

`query_range` still repeats this expression across steps; `offset` is a modifier **inside PromQL**, not a substitute parameter for `start/end`.

## 11. Choosing step based on duration, display width, and cost

### 11.1. Output size estimate

For a one-day range:

~~~text
range = 24 hours = 86,400 seconds
step = 60 seconds
N ≈ 86,400 / 60 + 1 = 1,441 evaluation points
~~~

If the expression yields **200 series** present at every step, the returned float points can be approximately:

~~~text
200 × 1,441 = 288,200 points
~~~

JSON payload size, processing memory, network transfer, and rendering time can be substantial. Changing step to 5 minutes:

~~~text
N = 86,400 / 300 + 1 = 289 points/series
200 × 289 = 57,800 points
~~~

This reduces output points by roughly fivefold. **This is the output point count**, not the total engine cost. With `rate(...[5m])`, sliding windows may read many source samples per evaluation; expressions with heavy vector matching or histograms can cost much more than simple selectors despite identical output point counts.

### 11.2. Pixel-based step heuristic

A 1,000-pixel-wide dashboard rarely needs 100,000 points **per series** for a static chart. A reference formula:

~~~text
step_seconds ≈ (end_seconds - start_seconds) / target_points_per_series
~~~

For example, 6 hours = 21,600 seconds, targeting ~720 points/series:

~~~text
21,600 / 720 = 30 seconds/point
~~~

This is a **heuristic**, not a Prometheus rule. Brief fluctuations need proper windows and aggregations; sparse steps can miss gauge spikes.

### 11.3. Small steps do not recover absent data

If scrape interval is 30s and you pick step 1s, the dashboard gets more evaluation points, not 30× more scrapes. For gauges, points can repeat values; for `rate`, heavily overlapping windows keep adjacent points very close.

Conversely, a large step does not automatically compute “max within each step bucket”; if you need peak values per window, write expressions like `max_over_time(metric[5m])` instead of just setting `step=5m`.

### 11.4. Cardinality affects series count independently of step

A metric with a `uri` label containing order IDs or `user_id` can spawn huge numbers of series. Increasing `step` to reduce points **does not reduce the underlying series stored in TSDB** and does not fix cardinality at the source.

Proper solutions:

- Normalize URIs into route templates, e.g., `/orders/{orderId}`.
- Avoid request/user/order ID labels.
- Aggregate on appropriate keys like `service` and bounded `route`.
- Use recording rules for frequently repeated queries.
- Monitor active series, query samples, and remote storage costs.

## 12. Optional parameters and result limits

### 12.1. `limit` only caps the number of returned series

Example:

~~~bash
curl --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T01:00:00Z' \
  --data-urlencode 'step=1m' \
  --data-urlencode 'limit=10'
~~~

`limit=10` requests returning **at most 10 series**. It **does not** mean “10 points per series” and is not a full pagination mechanism. With 500 targets, you cannot treat 10 returned series as the full system state.

Do not rely on `limit` to reduce the volume of data read/computed in all cases; it mainly caps the returned result. Use appropriate selectors and aggregations to reduce actual work.

### 12.2. `timeout` does not exceed the server's maximum limit

Example:

~~~text
timeout=20s
~~~

If the server enforces a smaller query timeout, the client parameter **cannot raise permissions beyond the server limit**. If a query is canceled or times out, the API may return an error; do not turn errors into an empty matrix.

### 12.3. `lookback_delta` modifies instant selectors

Example:

~~~text
lookback_delta=10m
~~~

allows instant selectors to look back further than the default configuration for that specific request. It is not `step`, does not increase raw sample count, and cannot restore samples marked stale.

Changing lookback can make charts display old data as current. Understand the intent before setting this option in a client.

### 12.4. `stats=all` aids cost inspection

~~~bash
curl --silent --show-error --get \
  'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by(job)(rate(http_requests_total[5m]))' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T01:00:00Z' \
  --data-urlencode 'step=1m' \
  --data-urlencode 'stats=all' \
  | jq '{status, stats: .data.stats, warnings: (.warnings // [])}'
~~~

Statistics may include evaluation time, logical samples read/accessed, and series touched, depending on version and features. Use them to compare two queries serving equivalent goals, **not** as exact physical TSDB bytes read across all backends.

Some versions have advanced cost/limit parameters requiring feature flags; do not treat them as invariant specifications across Prometheus versions.

## 13. HTTP status, errors, warnings, and infos

### 13.1. Successful JSON structure

~~~json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": []
  },
  "warnings": [
    "Example non-fatal query warning"
  ],
  "infos": [
    "Example info-level annotation"
  ]
}
~~~

The English strings in the example are **illustrative content only**, not actual Prometheus messages. Both `warnings`/`infos` fields can be **completely absent** when there are no annotations.

**Important:** a query can succeed while **some output vector elements are dropped**, for instance when native histogram bucket layouts are incompatible or sample types are mixed improperly. Clients should read `warnings/infos` and verify completeness of expected services.

### 13.2. Common HTTP error codes

| HTTP status | Common error type | Example/guidance |
| --- | --- | --- |
| `400 Bad Request` | Missing parameter or invalid value | Missing step, invalid timestamp, negative step |
| `422 Unprocessable Entity` | Expression cannot be executed | Invalid expression type or execution error |
| `503 Service Unavailable` | Query timed out/aborted | Query too heavy, server overloaded, or client canceled |
| Non-`2xx` | May occur before API handler runs | Reverse proxy, authentication, network, gateway |

An error response can look like:

~~~json
{
  "status": "error",
  "errorType": "bad_data",
  "error": "example invalid request description"
}
~~~

This is an **illustrative schema**, not a verbatim message for a specific parameter. When a request fails, the HTTP body may contain detailed JSON, though proxies can return other error content.

### 13.3. Writing clients that distinguish three error classes

1. **HTTP/network error**: request did not reach Prometheus or API rejected it; report error, retry with backoff if appropriate.
2. **HTTP success with `warnings/infos`**: query may be incomplete or have sample type issues; collect annotations.
3. **HTTP success, empty result**: valid query returned no result time series; could be genuine lack of data or semantics producing an empty vector.

Do not lump all three cases into “Prometheus returned 0.”

### 13.4. Query error debugging workflow

- Check HTTP status first.
- If JSON `status="error"`, inspect `errorType` and `error`.
- If `status="success"`, inspect `warnings/infos`.
- Verify `data.resultType="matrix"`.
- Count `data.result` and `values[]` lengths for key series.
- Use `/api/v1/query` at a specific timestamp to verify the expression.
- If needed, narrow labels/range/step to isolate the problem.

## 14. Comparing `/api/v1/query` with `/api/v1/query_range`

| Aspect | Instant query | Range query |
| --- | --- | --- |
| Endpoint | `/api/v1/query` | `/api/v1/query_range` |
| Time | Single `time` (omissible for server time) | `start`, `end`, `step` |
| Per time series | One sample at evaluation time | Multiple samples across evaluation times |
| Result type | `vector`/`scalar`/`string` (or `matrix` for range vectors) per expression | `matrix` for valid expressions |
| Purpose | Check current state or one specific timestamp | Graph curves, historical data on a time grid |
| Underlying data read | Can read ranges if PromQL uses `[W]` | Can read ranges at **every step** if PromQL uses `[W]` |

To compare the same expression at a single timestamp:

~~~bash
# Single timestamp:
curl --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=2026-12-01T00:03:00Z'
~~~

~~~bash
# Timestamps 00:00, 00:01, 00:02, 00:03:
curl --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T00:03:00Z' \
  --data-urlencode 'step=1m'
~~~

Semantically, the value at 00:03 from `query_range` should match the instant query value at 00:03 if config/query/backend/data did not change during querying. JSON outputs differ because one is a vector and the other is a matrix.

**Do not** use a range query to request a time range while omitting `step`; it is a required parameter.

## 15. Grafana dashboards: time range, step, and “resolution”

Grafana typically calls the Prometheus datasource with `query_range` when a panel plots a curve over time. Factors affecting point count and calculation:

- **Dashboard time range:** corresponds to `start/end`.
- **Panel width/max data points:** affects resolution and chosen `step`.
- **Min interval / datasource scrape settings:** can affect minimum interval.
- **`$__interval`:** represents query resolution in the dashboard.
- **`$__rate_interval`:** interval for `rate/increase` functions factoring in scrape interval to avoid too few samples.
- **Query semantics:** `rate(...[5m])`, histograms, aggregations, and modifiers determine each point's value.

### 15.1. Two panels with the same metric but different steps

If both use:

~~~promql
rate(http_requests_total[5m])
~~~

but:

~~~text
Panel A: 1 hour, step=15s
Panel B: 7 days, step=10m
~~~

Panel A has more points and captures finer fluctuations. Panel B is sparser and may miss a brief peak; it **does not** automatically compute max/avg within each 10-minute interval. Both still calculate `rate` over a 5-minute window if the expression keeps `[5m]`.

### 15.2. Display “No data” states explicitly

Grafana can show 0, No data, or gaps on a graph. With `up`, `0` means the target is known but scrape failed, whereas **No data** can mean the target vanished, metrics stopped, retention expired, or the query failed to match.

For on-call dashboards, represent missing telemetry clearly using `absent(...)` alerts or inventory/target coverage rather than coercing every missing point to zero.

### 15.3. Comparing results after changing max data points

Changing panel width or max data points can cause the client to change `step`. For queries using dynamic `$__interval` or `$__rate_interval` inside the expression, this change can **simultaneously alter the PromQL window**, resulting in different rate values rather than just fewer points.

When debugging, record **the PromQL after macro substitution**, `start/end/step`, and actual scrape settings—not just the panel title.

## 16. Long-range queries: chunking and stitching results safely

### 16.1. Why split time ranges?

A seven-day query with `step=10s` has over 60,000 evaluation steps per series. With thousands of series, the API response and query engine can overload.

Options include:

- Increasing `step` to match actual needed resolution.
- Filtering series via labels and aggregating.
- Using verified recording rules.
- Splitting the time interval into chunks, keeping the exact same PromQL and `step`.

### 16.2. Inclusive boundaries easily cause duplicates

Suppose using two requests:

~~~text
Part A: 00:00 to 01:00, step=1m
Part B: 01:00 to 02:00, step=1m
~~~

Because `end` is **inclusive**, timestamp 01:00 is returned in **both parts**. The client must deduplicate by **label set + evaluation timestamp**, not sum the two boundary points.

An alternative is starting Part B at 01:01 with `step=1m` if keeping the same minute grid. However, when `step` has odd values or splits at arbitrary times, the best approach is **preserving a global step grid and deduplicating**.

### 16.3. Do not change step between parts and stitch blindly

If Part A uses `step=1m` and Part B uses `step=90s`, evaluation times are no longer on the same grid. Stitching can introduce gaps, phase shifts, or uneven point spacing, corrupting downstream calculations if code assumes fixed intervals.

For `rate()`, the engine still needs to read samples prior to each chunk's `start` to evaluate boundary windows. Splitting a range query into chunks **should not** change PromQL semantics at overlapping evaluation times, assuming data/engine remain unchanged between requests.

### 16.4. Enforce client-side point budgets

A client can enforce:

~~~text
max_series = 200
max_points_per_series = 2000
estimated_points = max_series × max_points_per_series
~~~

These are **client design limits**, not default API parameters. When exceeding the data budget, ask the user to narrow scope, increase `step`, or use an aggregated query. Do not treat `limit=200` as a complete substitute for CPU/byte budgets.

## 17. Security and reliability when exposing query_range to applications

### 17.1. Never expose Prometheus directly to the Internet

The Prometheus API can expose metrics and labels containing internal names (cluster, service, instance, region). Depending on configuration, the same server may also host management or metadata endpoints.

When building systems for end users:

- Route through a reverse proxy/gateway with authentication, authorization, and TLS.
- Enforce permissions by tenant/service if the backend supports it; single Prometheus instances do not natively enforce fine-grained per-series authorization like multi-tenant systems.
- Set quotas for duration, step, series count, and query complexity.
- Do not log tokens or full responses containing sensitive data.
- Restrict CORS/hosts and management endpoints per deployment model.

### 17.2. Validate user inputs

If a backend endpoint receives `start/end/step/query` from a UI, check:

~~~text
start and end are valid timestamps
start <= end
step > 0 and not smaller than allowed minimum
(end-start)/step <= evaluation points budget
query is within scope/allowlist valid for the user's permissions
timeout and series budget within limits
~~~

Do not concatenate raw user input directly into URLs without encoding. For user-chosen dates/times, normalize timezones to UTC before computing if supported by the client.

### 17.3. Smart retries

On HTTP 503 timeout/abort:

1. Record the error and query context (excluding secrets).
2. Reduce range/resolution or optimize the query.
3. Retry with backoff and bounded attempts when the cause is transient.
4. Avoid firing multiple heavy retries concurrently, which worsens Prometheus overload.

For HTTP 400 due to invalid `step`, retrying the identical request does nothing; fix the parameters.

## 18. Common errors and how to handle them

| Symptom | Typical cause | Fix |
| --- | --- | --- |
| API returns 400 | Missing `start/end/step`, invalid timestamp or step | Check required params and `step>0` |
| HTTP 422 | Expression cannot execute or invalid result type | Check PromQL, test as instant query |
| HTTP 503 | Query timeout/cancel | Reduce range, increase step, optimize selector/aggregation |
| Query returns empty matrix | No samples/wrong selector/outside retention | Check metric, labels, Targets, and retention |
| Point at `start` but none at exact `end` | `end` does not fall on step grid from `start` | Compute `floor((end-start)/step)` |
| 01:00 appears twice when merging chunks | Inclusive `end` and next chunk starts at boundary | Deduplicate by labels + timestamp |
| Timestamps shifted by 7 hours | Sent Vietnam local time without offset or misconverted | Use RFC3339 `+07:00` or UTC `Z` |
| Timestamps far in the future | Passed Unix milliseconds instead of seconds | Divide by 1000 before sending |
| Query `+` turned into space | Manual URL concatenation without encoding | Use `--data-urlencode` |
| Changing step increases points without more detail | Sparse scrape; instant selector reuses sample | Understand scrape vs. step, pick accordingly |
| Changing step from 1m to 10m loses spike | Query grid too coarse | Use smaller step or `max_over_time` |
| `rate()` always No data | Window too short, <2 samples, or metric not a counter | Increase range, check scrape, verify metric |
| Range query rejects `up[5m]` | Root expression is a range vector | Use `avg_over_time(up[5m])` |
| Output shows `"0"` but app treats as text | JSON sample value is a string | Parse numerically, handle `NaN/Inf` |
| Series has gaps in `values` | Staleness/lookback/missing samples | Do not auto-fill zero |
| High-latency alert lacks p95 after rollout | Missing histogram/schema incompatibility | Check raw histogram, `warnings/infos` |
| `limit=10` query is still expensive | Output series limit does not ensure low computation | Reduce selector cardinality, range, and step |
| One panel has too many series | `uri/user_id` labels or overly granular per-instance | Group by service/template, normalize labels |
| GET URL gets 414 or proxy blocks | Query string too long | Send form-encoded POST |
| Grafana numbers differ from curl | Macros/range/step/timezone differ | Inspect actual PromQL, `start/end/step`, and datasource |
| API success yet a service is missing | Warn-level partial result or matcher/filter | Read `warnings/infos`, count expected series |
| API returns 0 points at some steps | Selector lacked sample or expression empty at that step | Check instant query at exact timestamp |
| Historical query misses data that once existed | TSDB retention expired | Check retention, long-term storage if present |
| API returns 401/403 from proxy | Missing authentication/authorization | Check credentials and gateway policy |
| Native histogram results missing when client parses `values` | Ignoring `histograms[]` in JSON | Support `histogram` or query function returning float |
| Many identical points at 1s step | Instant gauge scraped 15/30s + lookback | Do not treat as 1-second measurements |
| Query with `offset 1d` is empty | Out of retention or labels changed | Inspect history, relabeling, and series names |

## 19. Runbook for investigating a “No data” graph

### Step 1 — Record the actual request

Record four parameters:

~~~text
query=<full PromQL, macros expanded if any>
start=<RFC3339 or Unix seconds>
end=<RFC3339 or Unix seconds>
step=<seconds or duration>
~~~

Verify timezone, span length, and estimated timestamp count.

### Step 2 — Check HTTP status and annotations

Use curl and inspect the response:

~~~bash
curl --silent --show-error --get \
  'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'start=2026-12-01T09:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:00:00Z' \
  --data-urlencode 'step=1m' \
  | jq '{status, errorType, error, warnings: (.warnings // []), infos: (.infos // []), data: .data}'
~~~

Do not rely solely on `status=success` if groups could be dropped and the server emitted warnings.

### Step 3 — Check an instant query at an empty point

~~~bash
curl --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=2026-12-01T09:30:00Z'
~~~

If the instant query is also empty, suspect source/no-data/labels or retention. If instant has samples while range does not, compare steps, exact expression, and parameters.

### Step 4 — Check targets/discovery

~~~promql
up{job="checkout"}
~~~

If `up=0`, scrapes are failing; if no series exist, the target may have left discovery or the matcher is wrong.

Use UI Targets/Service Discovery to verify post-relabeling labels instead of guessing from service names in docs.

### Step 5 — Check range functions and rate conditions

If `up` has samples but `rate(http_requests_total[5m])` is empty, verify:

- Is the counter metric being exposed?
- Are there at least two samples in the window?
- Does the scrape interval fit the range?
- Are `job,namespace,service` labels right on the counter?
- Did counter resets, Pod restarts, or relabeling change series identity?

### Step 6 — Check aggregation/vector matching

If both sides of an error ratio have data yet division yields empty, check label sets, `on(...)` keys, and denominator presence. If using histograms, check `le`/schema and warnings.

### Step 7 — Tune resolution after verifying data

If the query is too heavy: narrow time span, increase `step`, choose better aggregation, and create intentional recording rules. **Do not** blindly raise lookback, timeout, or `limit` to paper over data issues.

## 20. Hands-on exercises with answers

### Exercise 1 — Count evaluation steps

Given:

~~~text
start=00:00
end=00:10
step=2m
~~~

How many evaluation timestamps?

**Answer:** 6 timestamps: 00:00, 00:02, 00:04, 00:06, 00:08, 00:10. Both boundaries are inclusive when aligned to the grid.

### Exercise 2 — End not divisible by step

Given:

~~~text
start=00:00:00
end=00:05:20
step=60s
~~~

What is the last timestamp?

**Answer:** 00:05:00. There is no 00:05:20 timestamp because it does not lie on the 60-second grid starting from `start`.

### Exercise 3 — Unix seconds

Is `1704067200` seconds or milliseconds? What time does it correspond to?

**Answer:** Unix **seconds**, corresponding to 2024-01-01 00:00:00 UTC. `1704067200000` is typically milliseconds and must not be passed raw into API parameters.

### Exercise 4 — Vietnam time

What UTC time corresponds to `2026-12-01T09:00:00+07:00`?

**Answer:** `2026-12-01T02:00:00Z`.

### Exercise 5 — Step vs. rate window

What does `rate(http_requests_total[5m])` with `step=1m` compute at step 09:10?

**Answer:** Estimated requests/second from samples in the five-minute window ending at 09:10, not only requests occurring exactly at 09:10 or across the entire query hour.

### Exercise 6 — Range vector root

Why is sending `query=up[5m]` to `/api/v1/query_range` inappropriate?

**Answer:** `up[5m]` is a **range vector**, not a valid root expression type for `query_range`. Use `avg_over_time(up[5m])` or an appropriate function producing an instant vector.

### Exercise 7 — Compute response load

How many evaluation points per series in one day at `step=1m`? If 200 series always have data, roughly how many float points?

**Answer:** 1,441 points/series, totaling roughly **288,200 points**.

### Exercise 8 — No data differs from 0

`up{job="checkout",instance="a"}` has no sample in a range query at step 10:00. Can you fill `0` and conclude the scrape failed?

**Answer:** No. `up=0` is a sample where Prometheus knows the target and scrape failed; no sample can mean dropped/stale target, retention expiry, or wrong selector. Check Targets, labels, and absence.

### Exercise 9 — Switching GET to POST

Why is POST useful for a long PromQL query, and what body format is required?

**Answer:** Avoids proxy/server URL limits; send `application/x-www-form-urlencoded` data with `query,start,end,step`.

### Exercise 10 — Matrix and value types

In JSON:

~~~json
{"values":[[1704067200,"0.5"]]}
~~~

Is `"0.5"` a JSON string or JSON number? What should the client do?

**Answer:** It is a **JSON string**, which must be parsed into a number for math, handling `NaN/+Inf/-Inf` when present.

### Exercise 11 — Comparing the same timestamp with an instant query

A range query with `step=1m` has a point at 09:30, and an instant query uses `time=09:30` with the same expression. Are both semantically equivalent?

**Answer:** Yes, assuming data, configuration, query, and backend did not change. A range query just evaluates the expression at multiple timestamps and collects them into a matrix.

### Exercise 12 — Duplicate point when splitting chunks

Part A ends at 01:00, Part B starts at 01:00, same step. Why does point 01:00 appear twice?

**Answer:** Because `start` and `end` are inclusive. Clients must deduplicate by label set and timestamp, or design chunks without overlapping timestamps.

### Exercise 13 — Successful query with warning

API returns `status="success"` but includes `warnings` and lacks checkout series. Can we say checkout had no bad latency?

**Answer:** No. The query may have returned **partial** results with a group dropped due to histogram/sample-type incompatibility. Check warnings, raw metrics, and coverage.

### Exercise 14 — Does increasing step fix high cardinality?

A service has a `uri` label containing dynamic order IDs, creating millions of time series. Changing `step` from 1s to 1m fixes the ingest problem?

**Answer:** No. It only reduces evaluation/output points; underlying series are still scraped/stored. Normalize labels at the source and redesign the metrics.

### Exercise 15 — Throughput unit

Does `rate(counter[5m])` return requests/s or requests per step?

**Answer:** Requests/**second**, independent of `step`. `step` is the evaluation timestamp resolution.

## 21. Checklist before using query_range in production

- [ ] Use the proper `/api/v1/query_range` endpoint for time-grid queries.
- [ ] Pass all of `query`, `start`, `end`, `step`.
- [ ] Ensure `start<=end`, `step>0`, and point count is within budget.
- [ ] Know that both `start` and `end` are inclusive if aligned to the grid.
- [ ] Compute `floor((end-start)/step)+1` and actual endpoint timestamp.
- [ ] Use RFC3339 with timezone or Unix **seconds**, never confusing milliseconds.
- [ ] URL-encode PromQL and `+` signs in timezones using libraries/curl.
- [ ] Use form-encoded POST when queries get too long, not arbitrary JSON.
- [ ] Understand `query_range` is **multiple instant evaluations**, not a raw sample dump.
- [ ] Use only valid instant-vector/scalar root expressions, not bare range vectors.
- [ ] Do not confuse `step` with `scrape_interval` or `[W]` windows.
- [ ] Choose a rate window with enough samples, accounting for jitter/missed scrapes.
- [ ] Remember `rate()` returns units/second regardless of `step`.
- [ ] Check lookback/staleness when gaps appear in `values[]`.
- [ ] Distinguish `No data`, value 0, and HTTP errors.
- [ ] Parse `values[][1]` numerically from string, handling `NaN/Inf`.
- [ ] If querying native histograms, support `histograms[]` or convert via queries returning floats.
- [ ] Read `warnings`/`infos` and do not treat `status=success` as guaranteed complete data.
- [ ] Use `stats` and query profiling appropriately when tuning load.
- [ ] Know `limit` caps **output series**, not points/series.
- [ ] Enforce range, step, cardinality, and point budgets at client/gateway.
- [ ] Split chunks on a stable time grid and deduplicate boundary points.
- [ ] Keep metric/label schemas consistent when comparing `offset` or stitching.
- [ ] Never fix missing data by coercing to 0 or blindly raising lookback.
- [ ] Use recording rules for expensive repeated queries where justified.
- [ ] Secure the API with authentication, TLS, proxy, and access controls.
- [ ] Retry with bounds/backoff without adding pressure when Prometheus is overloaded.
- [ ] Validate expressions in Prometheus UI Table/Graph and compare against Grafana's actual requests.
- [ ] When metric names change post-deploy, inspect raw metrics and scrape status.

**Remember:** `/api/v1/query_range` is not simply “read all data from start to end.” It **evaluates PromQL on a time grid** defined by `start`, `end`, and `step`. `step` determines evaluation count and output resolution; `[5m]` in PromQL determines the data window for each calculation; `scrape_interval` determines when Prometheus collects original samples. Only by combining all three concepts with timezones, staleness, JSON matrices, and query limits can you build reliable dashboards and operational clients.

## References

- [Prometheus — HTTP API: Range queries, start/end/step params, and JSON matrix](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Querying basics: range query, instant query, lookback, staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Query functions: rate, increase, avg_over_time, and histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Query operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Native Histograms specification](https://prometheus.io/docs/specs/native_histograms/)
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/)
- [Grafana — Prometheus query editor and rate interval](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
