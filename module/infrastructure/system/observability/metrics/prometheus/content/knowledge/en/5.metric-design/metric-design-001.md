# Naming Metrics with Base Units and Suffixes Matching the Measurement Type

Does a dashboard showing `request_time = 250` provide enough information to conclude whether an API is fast or slow? No: the number 250 could be **250 milliseconds**, **250 seconds**, the total cumulative time processed since startup, or an instantaneous measured value. The more ambiguous a metric name is, the easier it becomes for anyone writing PromQL, alerting rules, and dashboards to miscalculate.

In the **Metric Design** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, this lesson guides you on naming metrics so consumers immediately recognize **the measured quantity, its base unit, and the measurement type**. This convention connects directly to the scrape pipeline, label organization, recording rules, TSDB storage, PromQL querying, and Grafana visualization. A clear name also helps control cardinality, avoid duplicate definitions, and reduce risk when changing instrumentation.

After this lesson, you will be able to:

- Choose **stable, human-readable names** for each quantity exposed by an application via `/metrics`.
- Convert durations, data sizes, and ratios to **base units** before emitting metrics.
- Use the proper suffixes for **Counter, Gauge, classic Histogram, Summary, and metric metadata**.
- Distinguish **metric names** from **labels**, avoiding dynamic values in names or unbounded labels.
- Inspect, query, and rename metrics while preserving the meaning of panels, rules, and historical data.

## 1. Metric Names Are a Data Contract

Prometheus stores time series identified by **the metric name and a set of labels**. A metric exported by an application under the name `api_http_requests_total` is scraped into a series such as:

~~~text
api_http_requests_total{job="api",instance="api-1:8080",method="GET",route="/orders",status="200"} 1528
~~~

The metric name states the **type of quantity**: the total number of HTTP requests observed. Labels describe the **classification dimensions**: method, route, status code, job, and instance. The timestamp is stored by Prometheus alongside the sample value.

If you rename `api_http_requests_total` to `api_request_count`, Prometheus treats them as **two differently named series**. Queries, recording rules, alerting rules, and panels using the old name will not automatically switch to the new name. Similarly, if you keep the same name while changing the unit from milliseconds to seconds, old and new data can become mixed within the same series or the same aggregation, creating a hard-to-detect shift in values.

**Core principle:** a metric name always represents **a quantity with a consistent meaning, a consistent unit, and a consistent measurement type**. Data type and unit may have separate metadata, yet a self-describing name remains essential because a large amount of PromQL and YAML is read directly during incident response.

## 2. A Readable Naming Formula

For common metric names, you can think in terms of the following structure:

~~~text
[namespace_] [subsystem_] <quantity> [_unit] [_type_suffix]

api_http_requests_total
api_http_request_duration_seconds
api_http_response_size_bytes
worker_jobs_in_progress
process_cpu_seconds_total
~~~

Spaces in the formula line are only there to separate components **for explanation** and do not appear in actual names. Prefix components are optional; there is no need to cram every piece of information into the name. The typical component order is:

1. **Domain or application**: `api_`, `worker_`, `payment_`. This prefix is called a *namespace* in many client libraries.
2. **Narrower scope if needed**: `http_`, `queue_`, `database_`. This can be called a *subsystem*.
3. **Specific quantity**: `request_duration`, `response_size`, `jobs_in_progress`, `cpu`.
4. **Base unit if applicable**: `_seconds`, `_bytes`, `_meters`, `_ratio`.
5. **Measurement type suffix when appropriate**: most commonly `_total` for a counter.

For example, `process_cpu_seconds_total` places the **unit `seconds` before `total`**, because it is a cumulative total of CPU time. Meanwhile, `http_requests_total` is an event counter with no physical unit, so it ends with `_total` directly after the quantity name.

### Valid Names vs. Recommended Names

Prometheus now supports metric names containing UTF-8 characters, but for convenience with PromQL, exporters, dashboards, and surrounding tooling, the traditional style should be preferred:

~~~text
^[a-zA-Z_:][a-zA-Z0-9_:]*$
~~~

In practice, metric names should be written in **lowercase with underscores**, such as `api_http_requests_total`. The colon `:` is reserved by convention for **recording rules** (for example, `job:http_requests:rate5m`), so do not put it in metric names exported directly by an application or exporter.

Naming conventions do not mean every syntactic detail is strictly mandatory. Some other UTF-8 names are still accepted by the system and may require quoted syntax in PromQL; choosing ASCII plus underscores usually provides the broadest tooling compatibility.

**Do not put continuously changing variables into metric names:** use `api_http_requests_total{route="/orders"}` instead of `api_orders_http_requests_total`, `api_customers_http_requests_total`, and thousands of names generated per request. Labels are the way to represent bounded classification dimensions, while the quantity name must remain stable.

## 3. Base Units: One Measurement Has Only One Scale

In Prometheus, **names do not automatically convert units**. A series with the `_seconds` suffix will still contain the exact number emitted by the exporter. If an application writes milliseconds into a metric named `_seconds`, dashboards and alerts can be off by a factor of **1,000**. Therefore, convert units **before calling the metric recording function**.

| Quantity | Unit to Export | Suffix | Good Name Example | Avoid |
|---|---|---|---|---|
| Request duration | Seconds | `_seconds` | `api_request_duration_seconds` | `request_duration_ms` |
| Event timestamp (Unix epoch) | Seconds since epoch | `_timestamp_seconds` or common `_time_seconds` | `pipeline_last_success_timestamp_seconds` | `last_success_millis` |
| Memory, payload, capacity | Bytes | `_bytes` | `worker_buffer_size_bytes` | `worker_buffer_mb` |
| Distance | Meters | `_meters` | `robot_distance_meters` | `distance_km` |
| Temperature | Degrees Celsius | `_celsius` | `sensor_temperature_celsius` | `temp` |
| Electrical energy | Joules | `_joules` | `device_energy_joules_total` | `energy_kwh` |
| Fractional usage level | Ratio in [0, 1] | `_ratio` or a clear ratio name | `disk_usage_ratio` | `disk_usage_percent` |
| Open connections | Object count, no physical unit | Unit suffix may be omitted | `server_open_connections` | `server_open_connections_total` if it is a current value |
| Cumulative requests | Event count, no physical unit | `_total` | `api_http_requests_total` | `api_http_request_count` for a standalone counter |

These examples are design conventions, not an exhaustive list of all units. In particular, `requests`, `connections`, or `jobs` are **countable objects**, not physical units that must always sit at the end of a name. Do not create long, hard-to-read names just by forcing a suffix onto every noun.

### Example: Converting Milliseconds to Seconds

~~~python
# duration_ms received from a library or source device.
duration_ms = 240.0
duration_seconds = duration_ms / 1000.0

# The value exposed under the ..._seconds metric is 0.24, not 240.
REQUEST_DURATION.observe(duration_seconds)
~~~

Similarly, if a payload is returned by the application in KiB, convert it to bytes by multiplying by `1024` before recording `..._bytes`. Do not mix bytes, KiB, and MiB across targets sharing the same metric name.

### Ratios (0–1) and Percentages (0–100)

Suppose 42 out of 100 requests fail. Under the base ratio convention:

~~~text
error_ratio = 42 / 100 = 0.42
displayed on dashboard as percentage = 42%
~~~

If creating a gauge for the current ratio, it can be named `api_error_ratio`, and **the value must lie in the 0–1 range**. Grafana can select the percent (0–1) display unit to render 42%, or you can multiply by 100 in PromQL and select percent (0–100). Do not both multiply by 100 in PromQL and choose the 0–1 percent unit, or the dashboard will multiply twice.

To obtain a reliable HTTP error ratio over time, compute it in PromQL from the **source counter** rather than trying to maintain a sliding-average gauge in each replica:

~~~promql
sum(rate(api_http_requests_total{status=~"5.."}[5m]))
/
sum(rate(api_http_requests_total[5m]))
~~~

Division is only meaningful when the denominator has traffic and the metrics are instrumented consistently; if the denominator is 0, the ratio is undefined.

## 4. Counter: The `_total` Suffix Signals a Cumulative Total

A **Counter** records a monotonically increasing cumulative number, except for resets when a process restarts or state is reinitialized. Examples:

| Name | What Does One Increment Mean? | Appropriate Query |
|---|---|---|
| `api_http_requests_total` | One more request processed | Requests/sec via `rate()` |
| `worker_jobs_failed_total` | One more job failed | Failures over an interval via `increase()` |
| `api_response_bytes_total` | That many more bytes sent | Bytes/sec via `rate()` |
| `process_cpu_seconds_total` | Process consumed more CPU time | CPU seconds/wall-clock second via `rate()` |
| `device_energy_joules_total` | More energy consumed | `rate()` yields average power (watts) |

The `_total` suffix tells readers that the value is **cumulative**, not a rate. For instance, `api_response_bytes_total = 8000000` does not mean 8 MB/s of bandwidth; to get a rate, you must query:

~~~promql
sum by (job) (
  rate(api_response_bytes_total{job="api"}[5m])
)
~~~

The resulting unit is **bytes/second**; the base metric has the unit **bytes**. A dashboard tool can configure a time-based data transfer unit (bytes/s). If you use a unit like `_bytes_per_second` on the **base metric** while actually emitting a cumulative counter, the name will be wrong.

Example estimating the number of failed jobs over 15 minutes:

~~~promql
sum by (queue) (
  increase(worker_jobs_failed_total[15m])
)
~~~

`increase()` can return fractional values due to interpolation/extrapolation against scrape samples, even when the counter itself only increments by integers. When the system has multiple instances, compute `rate()` or `increase()` for **each individual series before aggregating**, so each counter reset is detected properly.

**Avoid confusing counters with gauges:** the number of **requests currently in progress** must decrease when a request finishes, so it must not be named `api_requests_in_progress_total`. In this case, use the Gauge `api_requests_in_progress`.

### Is the Suffix an Absolute Rule?

`_total` is the **recommended Prometheus convention for counter names**, especially in the classic metrics ecosystem. Different exposition formats and metadata conversion systems may represent family names differently; you should not infer the exact series name Prometheus receives solely from the internal name passed to a client library. Always inspect the `/metrics` endpoint and actual query results.

## 5. Gauge: Current Values Usually Do Not End with `_total`

A **Gauge** represents a value that can go up or down: number of open connections, number of jobs in a queue, RAM currently occupied, current temperature, or timestamp of the most recent event.

| Good Gauge Name | Meaning |
|---|---|
| `worker_jobs_in_progress` | Number of jobs currently running |
| `queue_depth` | Number of items waiting in the queue |
| `process_resident_memory_bytes` | Number of bytes of RAM currently in use |
| `sensor_temperature_celsius` | Current temperature |
| `pipeline_last_success_timestamp_seconds` | Time of most recent successful run, in Unix epoch seconds |
| `disk_usage_ratio` | Fraction of space currently used, in the range 0–1 |

In PromQL, gauge values are typically used directly and aggregated along appropriate dimensions:

~~~promql
# Total jobs currently running across workers.
sum by (queue) (worker_jobs_in_progress)

# Which processes are using more than 2 GiB of RAM?
process_resident_memory_bytes > 2 * 1024 * 1024 * 1024

# How long since a batch was last processed successfully? Unit: seconds.
time() - pipeline_last_success_timestamp_seconds
~~~

Do not use `rate(queue_depth[5m])` to measure job throughput: the rate of change of queue depth is not the number of jobs processed. To measure throughput, instrument a counter such as `worker_jobs_completed_total` and compute `rate()`.

Do not use `_total` for values that can decrease. Conversely, a gauge can sometimes carry `_seconds` or `_bytes` because those are **quantity units**, not type markers. For example, `process_resident_memory_bytes` is a gauge even though it ends with `_bytes`.

### Point-in-Time Timestamps Differ from Durations

- `pipeline_last_success_timestamp_seconds` (gauge) holds a point in time, such as a Unix timestamp.
- `pipeline_run_duration_seconds` (histogram or gauge depending on how it is measured) holds the **duration** of a run.
- `pipeline_run_duration_seconds_sum` (a series generated by a histogram/summary) holds the **sum of recorded durations**.

All three use seconds as the unit, yet they **do not share the same meaning**. The name must help query authors pick the right operation: use `time() - timestamp_metric` to get event age, and `rate(_sum)/rate(_count)` to find average duration across multiple observations.

## 6. Histogram and Summary: Generated Suffixes Are Part of the Metric Type

For observations such as request duration, response size, or job execution cost, a **classic histogram** is a common choice. The **base metric** name should describe the quantity and unit, for example:

~~~text
api_http_request_duration_seconds
~~~

A classic histogram with that base name emits multiple series:

~~~text
# TYPE api_http_request_duration_seconds histogram
api_http_request_duration_seconds_bucket{route="/orders",le="0.1"} 120
api_http_request_duration_seconds_bucket{route="/orders",le="0.3"} 174
api_http_request_duration_seconds_bucket{route="/orders",le="+Inf"} 200
api_http_request_duration_seconds_sum{route="/orders"} 44.6
api_http_request_duration_seconds_count{route="/orders"} 200
~~~

Meaning of each suffix:

| Suffix | Present in Which Metric Type? | Meaning |
|---|---|---|
| `_bucket{le="..."}` | Classic histogram | Total observations less than or equal to threshold `le`; buckets are **cumulative** |
| `_sum` | Classic histogram, Summary | Sum of observed **values**; unit is the base metric's unit |
| `_count` | Classic histogram, Summary | Total **count** of observations |
| `quantile` label on the base metric | Some Summaries | Client-calculated quantile; quantiles cannot be aggregated across replicas by averaging |

The suffixes `_bucket`, `_sum`, and `_count` have meanings **determined by the histogram/summary type**. Therefore, do not manually name a standalone counter `api_request_duration_seconds_count` if there is already a histogram with the same base name for counting requests. That easily causes family collisions and makes it hard to distinguish measurement sources.

**Do not add `_total` to the base metric name of a classic histogram.** Although buckets and count are cumulative counters, the standard names remain `api_http_request_duration_seconds_bucket` and `..._count`, generated by the instrumentation library.

### PromQL Examples Using the Suffixes Properly

~~~promql
# Observation rate per second.
sum(rate(api_http_request_duration_seconds_count[5m]))

# Average request duration, in seconds.
sum(rate(api_http_request_duration_seconds_sum[5m]))
/
sum(rate(api_http_request_duration_seconds_count[5m]))

# Estimated p95 from classic histogram, in seconds.
histogram_quantile(
  0.95,
  sum by (le) (
    rate(api_http_request_duration_seconds_bucket[5m])
  )
)
~~~

With `histogram_quantile()` on a **classic histogram**, you must preserve the `le` label in the aggregation and include the `+Inf` bucket. A percentile is only an **estimate based on bucket boundaries**. If you want to calculate the proportion of requests meeting a 300 ms SLO, you can divide the rate of the `le="0.3"` bucket by the rate of `_count`, because the bucket directly counts observations up to that threshold.

Newer **native histograms** store histogram data inside a single structured sample; they do not emit the same set of float `_bucket`, `_sum`, and `_count` series as a classic histogram. Choosing native histograms does not change the rule that **the base name must accurately describe the quantity and unit**, though you must use the PromQL functions appropriate to the actual sample type.

## 7. Metric Metadata and Other Potentially Confusing Suffixes

In addition to fluctuating measurements, systems often need to know software versions or build information. For an **info metric**, a gauge fixed at 1 with informational labels is a common representation:

~~~text
# HELP api_build_info Build metadata for the API process.
# TYPE api_build_info gauge
api_build_info{version="2.4.1",revision="a1b2c3"} 1
~~~

The `_info` name indicates metadata rather than a counter needing `rate()`. Only use labels with a reasonable number of values; avoid putting random file paths, long config strings, or secrets into metadata.

Some Prometheus libraries also emit a `_created` suffix for metric creation timestamps or other runtime-specific series. **Do not rename those internal series yourself** or treat `_created` as the default way to name every application timestamp. For business timestamps, a clear name like `api_last_refresh_timestamp_seconds` helps readers understand what point in time is being measured.

`_total`, `_bucket`, `_sum`, `_count`, and `_info` all carry conventions in the ecosystem, yet **seeing the same suffix does not guarantee two metrics share the same type**. Always also check type metadata, HELP, actual content, and how the instrumentation records values.

## 8. Choosing Names and Labels Without Exploding Cardinality

Metric names must describe **the quantity**, while labels describe **observation dimensions**. For example:

~~~text
# GOOD: one quantity, dimensions have bounded value sets.
api_http_requests_total{method="GET",route="/users/{id}",status="200"} 3254
api_http_requests_total{method="POST",route="/users",status="201"} 728

# AVOID: creating a separate name or label per request.
api_http_requests_user_573920_total 1
api_http_requests_total{user_id="573920",request_id="f73c..." } 1
~~~

**Cardinality** is the number of distinct combinations of metric name and labels: each combination creates a separate series. With 6 `route` values, 3 `method` values, 5 `status` values, and 10 `instance` values, one counter can produce up to `6 × 3 × 5 × 10 = 900 series` when all combinations appear. For a classic histogram with 10 finite buckets, plus `+Inf`, `_sum`, and `_count`, the same label set can generate `900 × 13 = 11,700 series`.

Practical guidelines:

- Use `route="/users/{id}"` instead of the actual path such as `/users/573920`.
- Use `status="200"` or `status_class="2xx"` depending on analysis needs; never attach request IDs, session IDs, email addresses, or confidential data.
- Keep metric names consistent across replicas. Values of `instance`, `pod`, and `cluster` may differ because those are proper classification dimensions of the data.
- Do not use a single metric with `unit="seconds"` for some series and `unit="milliseconds"` for others: to aggregate the same quantity, you must **standardize the unit before export**.
- Do not embed labels into the name like `api_get_requests_total` when `api_http_requests_total{method="GET"}` can be used.
- Keep HELP describing **where in the processing flow** an observation is counted, especially when a name like `requests_total` could mean requests received, requests completed, or requests sent.

In practice, some labels such as `job` and `instance` are added by Prometheus during scraping; service discovery and relabeling can add or modify target labels, and metric relabeling can filter samples before storage. **Those steps do not replace the instrumentation's responsibility to emit the right name and the right unit.**

## 9. Synchronous Python Instrumentation Example

The following example simulates an API with three separate quantities: **total requests** (Counter), **requests in progress** (Gauge), and **request duration** (Histogram). The `prometheus_client` library is installed in the test environment; this snippet illustrates metric organization rather than building a full HTTP server.

~~~python
import time
from prometheus_client import Counter, Gauge, Histogram

REQUESTS = Counter(
    "api_http_requests_total",
    "Number of HTTP requests completed by the API.",
    ["method", "route", "status"],
)

IN_PROGRESS = Gauge(
    "api_http_requests_in_progress",
    "Number of HTTP requests currently being processed.",
    ["route"],
)

DURATION = Histogram(
    "api_http_request_duration_seconds",
    "Duration of completed HTTP requests in seconds.",
    ["route"],
    buckets=(0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.0, 5.0),
)


def handle_checkout():
    route = "/checkout"   # fixed route template, never a URL containing an ID
    start = time.monotonic()
    status = "200"
    IN_PROGRESS.labels(route=route).inc()
    try:
        # ... actual business processing ...
        return {"ok": True}
    except Exception:
        status = "500"
        raise
    finally:
        duration_seconds = time.monotonic() - start
        DURATION.labels(route=route).observe(duration_seconds)
        REQUESTS.labels(
            method="POST", route=route, status=status
        ).inc()
        IN_PROGRESS.labels(route=route).dec()
~~~

Place this code inside an application that exposes a `/metrics` endpoint supported by the client library and ensure every request passes through the same measurement point. `time.monotonic()` is suitable for computing **duration**; do not use a Unix timestamp from `time.time()` and confuse it with duration. This snippet also illustrates only two generic success/error branches; in a real application, attach the exact response status, including HTTP 4xx and errors handled before entering the handler.

**One easy surprise:** some client libraries, including Python's, normalize how **counter family names** are stored internally. Even when creating a Counter with a name ending in `_total`, the observed series exported via `/metrics` still uses the `..._total` name. Whenever you need certainty, inspect the exposition output rather than inferring from Python class or variable names.

### From Exporter Through Prometheus to Grafana

~~~mermaid
flowchart LR
    C["Instrumented application<br/>Name, HELP, type, unit"] --> E["HTTP /metrics<br/>Exposition"]
    P["Prometheus<br/>Scrape + labels + TSDB"] -->|"GET /metrics"| E
    E -.->|"Samples"| P
    P --> Q["PromQL<br/>rate, sum, histogram_quantile"]
    Q --> G["Grafana<br/>display units and panels"]
    Q --> R["Recording/alerting rules"]
~~~

Prometheus **does not fix wrong units during scraping**. If an exporter emits a duration of 500 under a `_seconds` suffix, querying `rate(_sum)/rate(_count)` will also yield the wrong number. Selecting a display unit in Grafana only affects the UI; it does not turn a semantically wrong metric into valid data.

## 10. Recording Rule Naming Convention

Metrics **exported by applications** should have direct names like `api_http_requests_total`. Metrics **created by recording rules** are recommended to follow this structure:

~~~text
level:metric:operations
~~~

Where:

- `level` indicates the aggregation level (for example, `job`, `cluster`).
- `metric` keeps the original quantity name, usually dropping `_total` once a counter has been converted into a rate.
- `operations` describes the operations applied, following a consistent convention across the system.

Example:

~~~yaml
groups:
  - name: api_metric_naming
    rules:
      - record: job:api_http_requests:rate5m
        expr: |
          sum by (job) (
            rate(api_http_requests_total[5m])
          )

      - record: job:api_http_request_duration_seconds:mean5m
        expr: |
          sum by (job) (
            rate(api_http_request_duration_seconds_sum[5m])
          )
          /
          sum by (job) (
            rate(api_http_request_duration_seconds_count[5m])
          )
~~~

Both recording rules retain the `job` label because of `sum by (job)`. If breakdown by `route` is also needed for operations, consider adding `route` to both the level name and the `sum by` clause according to your organization's convention. Never assign the same rule name to two quantities with different units.

The `:rate5m` part communicates that the result is the **rate** of the counter over a 5-minute window. A rate has units derived from the original quantity **divided by seconds**: `api_http_requests_total` becomes requests/second, while `process_cpu_seconds_total` becomes CPU-seconds/second. This is why `_total` is not automatically appended to a **recording rule containing a rate**.

## 11. Pre-Implementation Design Review Process

An API team plans to export four metrics with these initial names:

~~~text
responseTimeMs
httpErrors
usersOnSite_total
api_http_request_duration_seconds_count
~~~

Walk through the following decisions:

| Initial Name | Issue | Name to Consider | Type |
|---|---|---|---|
| `responseTimeMs` | Uses camelCase, unclear whether multiple observations exist, unit is milliseconds | `api_http_request_duration_seconds` | Histogram if distribution is needed |
| `httpErrors` | Unclear whether cumulative or instantaneous | `api_http_requests_total{status="500"}` | Counter with status label |
| `usersOnSite_total` | `_total` implies a counter, yet users can leave the system | `api_active_sessions` | Gauge |
| `api_http_request_duration_seconds_count` | Collides with histogram sub-series; uses count without a distribution | `api_http_requests_total` if counting requests independently | Counter |

These are **proposals for a hypothetical instrumentation model**; you should not rename metrics en masse without knowing who is querying the old metrics. Before applying changes, designers must answer:

1. **What event corresponds to one metric write?** Request received, completed, failed, or cancelled?
2. **Which measurement type reflects the event?** Cumulative Counter, current Gauge, or Histogram/Summary observing a distribution?
3. **What unit is the recorded data in?** Seconds, bytes, 0–1 ratio, object count, or timestamps?
4. **Can the value decrease?** If yes, do not call it a Counter.
5. **Which labels are truly needed in PromQL?** Do they have finite value sets and stay uniform across replicas?
6. **Does the name cause suffix collisions?** Especially `_total`, `_bucket`, `_sum`, `_count`, and `_info`.
7. **How much does the series count increase?** Count by label combinations, especially for Histograms.
8. **Which dashboards, alerts, and recording rules will use this name?** A new name must have a rollout and transition plan.

## 12. Safely Renaming a Metric or Changing Its Unit

Renaming a metric changes the **data contract**; Prometheus does not retroactively rename historical data. A reference operational workflow:

1. **Inventory consumers.** Search for the metric name across PromQL, recording rules, alerting rules, Grafana dashboards, reports, and autoscaling tools if any.
2. **Finalize the new contract.** Specify meaning, unit, type, label list, HELP, and example series. If the unit changes, document the conversion formula explicitly.
3. **Dual-emit with a time limit.** During the transition window, the application can emit both old and new names with matching semantics or clear unit conversion. Measure the series overhead and avoid double counting when querying both names.
4. **Migrate queries and rules.** Update recording rules, alerting rules, and Grafana; verify the conversion factor over the same time window and same label grouping. Never average old values in milliseconds together with new values in seconds.
5. **Stop emitting the old name.** Once no consumers remain and the transition window has elapsed, remove the old instrumentation. Historical data stays according to TSDB retention policies; dashboards needing multi-year continuity may require separate expressions or migration tooling.

If renaming from `api_http_request_duration_ms` to `api_http_request_duration_seconds`, do not treat this as a mere string change: **sample values must also be divided by 1,000** at the source. If emitting both in parallel for a period, verify that each request is recorded **once per metric** over the same scope and does not trigger duplicate alerts.

### Common Symptoms Observed After Renaming

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Empty Grafana panel | Panel still uses the old name | Query the new name directly in Prometheus; update the dashboard |
| Alert suddenly jumps 1,000x | Incorrect ms-to-seconds conversion or unadjusted threshold | Check raw samples, HELP, actual unit, and threshold |
| Requests/sec doubles | Recording rule sums both old and new names during dual-emission | Inspect PromQL and select only one verified source |
| Cannot compute p95 | Histogram changed to gauge/counter, losing `le` buckets | Check `_bucket`, `_sum`, `_count`, and metric type |
| Sharp rise in TSDB/RAM | Dynamic labels or dual metrics running too long | Inventory series by metric/label and end the transition period |
| `rate()` on a gauge gives confusing results | `_total` used on the wrong measurement type | Inspect instrumentation and use a real counter if throughput is needed |

## 13. Practice Exercises

**Exercise 1 — Choosing a name by unit.** An application measures payment processing time as 850 milliseconds and needs to store the latency distribution to compute p95. The base metric name should be **`payment_request_duration_seconds`**, type **Histogram**, and the value passed to `observe()` is **0.85**. With a classic histogram, the client will generate sub-series ending in `_bucket`, `_sum`, and `_count`.

**Exercise 2 — Distinguishing Counter and Gauge.** There are 17 open connections, and this number can rise or fall; you should use a **`server_open_connections` Gauge**. If you want to measure the number of connections **accepted since startup**, use a **`server_connections_accepted_total` Counter**. The two metrics are not equivalent.

**Exercise 3 — Computing rate.** The metric `worker_output_bytes_total` is a counter of total bytes written. Write PromQL to compute bytes/second by queue:

~~~promql
sum by (queue) (
  rate(worker_output_bytes_total[5m])
)
~~~

**Exercise 4 — Interpreting a ratio.** A gauge `disk_usage_ratio` has the value `0.83`. When displayed as a percentage, the result is **83%**, not 0.83% and not 8,300%. Select the proper display unit type on the dashboard.

**Exercise 5 — Cardinality.** A counter has three labels: `region` (3 values), `method` (4), and `status` (5), scraped from 6 instances. When every combination appears, the maximum number of series is roughly **3 × 4 × 5 × 6 = 360**. If you add a `user_id` label with 100,000 values, the potential combinations jump to **36 million**; avoid putting this label into metrics.

**Exercise 6 — Catching a metric naming bug.** A system exports `job_duration_seconds_total`, but its value is the duration of **the job that just finished**, overwritten after each run. The `_total` suffix is wrong because this is not a cumulative sum. If only the most recent run's duration is needed, switch to a gauge such as `job_last_duration_seconds`; if a distribution across multiple runs is needed, use a histogram `job_duration_seconds`.

## 14. References

- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): prefixes, base units, suffixes, and labeling principles.
- [Prometheus – Data model](https://prometheus.io/docs/concepts/data_model/): time series identity, metric name characters, and colon naming conventions.
- [Prometheus – Metric types](https://prometheus.io/docs/concepts/metric_types/): Counter, Gauge, classic/native Histogram, and Summary.
- [Prometheus – Writing client libraries](https://prometheus.io/docs/instrumenting/writing_clientlibs/): rules for Counter, Gauge, Histogram, Summary, and metadata.
- [Prometheus – Recording rules naming](https://prometheus.io/docs/practices/rules/): `level:metric:operations` structure for series derived from PromQL.

A good metric name tells you **what quantity is being measured, which application owns it, what unit it uses, and whether the value is cumulative**. Emit time in seconds, data in bytes, and ratios on a 0–1 scale; use `_total` only when it is genuinely a Counter, and let client libraries generate histogram/summary suffixes according to type. When names, units, and labels stay consistent from exporter to Prometheus, calculations in PromQL, alerting rules, and Grafana dashboards can be understood, verified, and operated reliably.
