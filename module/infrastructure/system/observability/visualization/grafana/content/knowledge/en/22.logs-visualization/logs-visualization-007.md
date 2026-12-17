# Creating Metrics from Logs to Represent Frequency or Ratios

A Logs panel shows operators individual log lines: a request timeout, exception, payment declined, or retry attempt. When needing to answer **“how many errors per minute?”, “is the ERROR log rate rising or falling?”**, or **“among logged requests, what ratio returned 5xx?”**, reading lines one by one is not enough. Grafana can query Loki using **LogQL metric queries** to turn log events into aggregated numeric series such as **entry counts per window, entries per second, log bytes per second, averages, or quantiles of a numeric field**.

This lesson belongs to the **Logs Visualization** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches how to design Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. This lesson focuses on creating **metrics from logs to represent frequency or ratios**, understanding accurate units, and knowing the limits of log data for dashboards, SLIs/SLOs, or alerting.

> **Key takeaway:** A LogQL metric query computes **numeric results from logs at query time**. It does not automatically turn logs into durable stored Prometheus metrics. **Log lines/second is not automatically requests/second**, and **ERROR log line ratio is not automatically failed request ratio**. Accurate interpretation requires defining what a log event represents, whether sampling coverage is complete, and whether numerator and denominator share the same cohort.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **log queries** displaying events from **metric queries** aggregating logs into numeric data.
2. Use LogQL range aggregations such as **`count_over_time`**, **`rate`**, **`bytes_over_time`**, **`bytes_rate`**, **`sum_over_time`**, **`avg_over_time`**, and **`quantile_over_time`**.
3. Understand how to use **JSON/logfmt/regexp parsers**, pipeline filters, and **`unwrap`** to extract numeric fields.
4. Compute frequencies of ERROR logs, timeouts, retries, or business events by service, region, and environment.
5. Compute ratios from logs when numerator and denominator share the same event type, filters, window, and adequate coverage.
6. Distinguish **log-line rate**, **request rate**, **error-event ratio**, and **request error ratio**.
7. Control **label cardinality**, avoiding streams keyed by request ID, trace ID, or user ID.
8. Handle **No data, zero, parse errors, ingestion lag, duplicate logs, and sampling**.
9. Present log-derived metrics in Grafana Time series, Stat, Table, or Bar chart panels, while linking to Explore and Tempo.
10. Verify queries, units, time windows, performance, and alert conditions before publishing to operational dashboards.

## 2. How Do Log Queries and Metric Queries Differ?

### 2.1. Log Query: Inspecting Individual Events

~~~logql
{env="prod", service="checkout"} |= "timeout"
~~~

This query selects log streams with matching labels and filters lines containing the string `timeout`. In Grafana Explore/Logs, the result consists of **log entries** with timestamps, content, and labels. Viewers can read stack traces, messages, request context, or trace IDs.

### 2.2. Metric Query: Aggregating Multiple Events into Numbers

~~~logql
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"} |= "timeout" [5m]
  )
)
~~~

The result is the **count of log lines containing timeout in a 5-minute window**, aggregated by service. This is a numeric result suited for Time series or Stat panels.

~~~logql
sum by (service) (
  rate(
    {env="prod", service="checkout"} |= "timeout" [5m]
  )
)
~~~

The result is the **rate of matching log lines per second**, calculated over a 5-minute window.

### 2.3. Brief Comparison

| Query Type | Output | Used to Answer |
|---|---|---|
| **Log query** | Individual log lines | Which error occurred? What is the message? Which Trace ID? |
| **`count_over_time`** | Number of log entries in window | How many events occurred in 5 minutes? |
| **`rate(log-range)`** | Log entries per second | Is event frequency rising or falling? |
| **`bytes_over_time`** | Log bytes in window | How much log volume was generated? |
| **`bytes_rate`** | Bytes per second | What is the log generation byte rate? |
| **`unwrap` + `avg`/`quantile`** | Statistics on numeric log fields | What average/p95 duration was logged? |

### 2.4. Metric Queries Do Not Automatically Write Metrics into Prometheus

A LogQL metric query is evaluated by Loki from log data and returns a **numeric time series** to Grafana. Simply because a panel renders a metric line does not mean:

- A new metric was written to Prometheus.
- That metric has retention independent of log storage.
- Another service can scrape it like a Prometheus endpoint.
- The data was materialized into a recording rule.

If metrics are needed long-term or across multiple consumers, evaluate **Loki Ruler recording rules** or a dedicated metric pipeline suited to your architecture. Verify feature support and storage/evaluation behavior per deployed version and mode.

## 3. Before Writing LogQL: Define What a Log Event Represents

### 3.1. One Log Line May Not Equal One Request

One checkout request can emit:

~~~text
INFO request received
DEBUG validate cart
INFO call inventory
WARN retry inventory
ERROR payment timeout
INFO request completed status=503
~~~

Counting ERROR lines gives **one error log line**. Counting all log lines gives **six log lines**. Yet the request count is still **one**.

Therefore, these measurements differ:

- **ERROR log lines:** number of lines with level ERROR.
- **Failed operation events:** number of events representing a failed operation.
- **Failed request count:** number of requests ending in failure.
- **Request error ratio:** failed requests / total eligible requests.
- **Retry rate:** retries / time unit or total operations.

Do not name a panel **Request error rate** if the query only counts ERROR log lines.

### 3.2. Designing Structured Event Logs

~~~json
{
  "timestamp": "2026-12-08T06:30:00Z",
  "event": "request_completed",
  "service": "checkout",
  "env": "prod",
  "region": "apac",
  "route": "/orders",
  "method": "POST",
  "status_code": 503,
  "duration_ms": 820,
  "trace_id": "example-trace-id"
}
~~~

In this example, the **`request_completed`** event represents **one completed request**. If the application guarantees logging exactly one such event per eligible request, those events can serve as the basis for computing request counts and request error ratios from logs.

If the application logs this event multiple times for a single request due to retries or duplicate delivery, a logical request identifier and deduplication rules are needed. Never assume each `request_completed` line is a unique request unless instrumentation guarantees it.

### 3.3. Log Contract to Define

| Field | Question to Answer |
|---|---|
| `event` | Is this request started, completed, retry, or exception? |
| `service` | Is the service name standardized? |
| `env` | Do production/staging use consistent values? |
| `status_code` | Number or string? Is it the final response? |
| `duration_ms` | Unit in ms or seconds? Can values be null? |
| `route` | Route template or raw URL? |
| `trace_id` | Always logged? Is there sampling? |
| `request_id` | Any duplicates/retries? Need dedup? |
| `timestamp` | Event time or ingest time? |
| `sampling` | Are success logs dropped or only error logs kept? |

A log-derived metric is only as trustworthy as **the clarity of its event contract**. If the log schema changes, queries may keep running while counting wrong.

## 4. Choosing Labels and Controlling Cardinality

Loki organizes data into **log streams**, identified by label sets. Appropriate labels make stream selection fast; high-cardinality labels inflate stream counts and index/storage costs.

### 4.1. Commonly Useful Labels

~~~text
env="prod"
cluster="apac-1"
namespace="commerce"
service="checkout"
container="checkout-api"
region="apac"
~~~

These labels have relatively finite value sets and clear operational meaning.

### 4.2. Do Not Turn Every JSON Field into an Indexed Label

Avoid promoting fields that are nearly unique per event into labels:

- `request_id`
- `trace_id`
- `user_id`
- email
- session ID
- raw URLs with dynamic IDs
- free-form exception messages
- transaction UUIDs

Those fields can stay in the log body, structured metadata, or be extracted by parsers at query time when needed. Do not attach them as stream labels solely for `group by` convenience.

### 4.3. Distinguishing Stream Labels and Parsed Fields

- **Stream labels:** available to select streams in the selector.
- **Parsed fields/labels:** extracted from JSON/logfmt/regexp inside the pipeline.
- **Structured metadata:** metadata attached to log entries per ingestion config; query syntax depends on schema/version.

~~~logql
{env="prod", service="checkout"}
| json
| level="error"
~~~

`env` and `service` in the selector must exist as stream labels. `level` can be extracted by the parser from JSON and then used as a pipeline filter. Never put a parsed-only field into the initial selector as if it were guaranteed to be an indexed label.

### 4.4. Cardinality of Metric Query Output

Even without creating a new stream label, **`sum by (request_id)`** or **`sum by (trace_id)`** after a parser can produce one time series per ID. That makes results massive, slow, and hard to render.

Keep only dimensions suited for aggregation, such as **service, region, env, route template, and status class**. For investigating individual requests, use Logs/Trace views instead of generating thousands of series on overview dashboards.

## 5. Important Range Aggregations in LogQL

These functions accept a **log range or unwrapped range** and return numeric results. Distinguish functions operating on log entry counts/bytes from functions operating on unwrapped numeric fields.

| Function | Primary Input | Result | Example Use |
|---|---|---|---|
| `count_over_time` | Log range | Log entries in window | Error count in 5 minutes |
| `rate` | Log range | Log entries/second | ERROR log rate |
| `bytes_over_time` | Log range | Log bytes in window | Log data volume |
| `bytes_rate` | Log range | Bytes/second | Ingestion rate per stream |
| `sum_over_time` | Unwrapped range | Sum of numeric values | Total logged bytes/request sizes |
| `avg_over_time` | Unwrapped range | Numeric average | Average duration |
| `min_over_time` | Unwrapped range | Minimum value | Lowest logged duration |
| `max_over_time` | Unwrapped range | Maximum value | Highest logged duration |
| `quantile_over_time` | Unwrapped range | Quantile of values | p95 duration from logs |
| `rate_counter` | Unwrapped counter range | Rate of an unwrapped counter | Growth rate of a counter field in logs |
| `absent_over_time` | Log range | Signal when no entries exist | Detect a stream with zero logs in window |

Verify the exact list and behavior against your deployed Loki version. **`rate`** on a log range and **`rate_counter`** on an unwrapped counter have distinct semantics.

## 6. Counting Log Entries with count_over_time

### 6.1. Counting All Checkout Logs

~~~logql
sum(
  count_over_time(
    {env="prod", service="checkout"}[5m]
  )
)
~~~

The result is the total **log entries** in checkout streams over a 5-minute window, summed across matching streams.

### 6.2. Counting ERROR Logs

~~~logql
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"} |= "ERROR" [5m]
  )
)
~~~

This counts log lines containing the string `ERROR` in 5 minutes, grouped by service.

If JSON logs have a `level` field:

~~~logql
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | level="error"
    [5m]
  )
)
~~~

This filters by the parsed field. Confirm whether the data uses `error`, `ERROR`, `Error`, or another value.

### 6.3. Counting Timeouts or Retries

~~~logql
sum by (service) (
  count_over_time(
    {env="prod"}
      |= "timeout"
    [5m]
  )
)
~~~

~~~logql
sum by (service) (
  count_over_time(
    {env="prod"}
      | json
      | event="retry"
    [5m]
  )
)
~~~

Panel names should reflect the exact event:

- Timeout log lines / 5m
- Retry events / 5m

Do not call either one “request failures” if a single request can produce multiple timeouts or retries.

### 6.4. Windows Are Sliding Windows

When running a range query in Grafana, the expression:

~~~logql
count_over_time({service="checkout"}[5m])
~~~

is evaluated at multiple timestamps. Each point typically represents entries in the **5 minutes preceding that timestamp**. Adjacent windows can overlap. These are not pre-bucketed non-overlapping 5-minute buckets.

For example, the 10:05 point counts 10:00–10:05; the 10:06 point counts 10:01–10:06. Read the chart as a rolling count.

## 7. Log Entry Rate per Second with rate

### 7.1. From Count to Rate

~~~logql
sum by (service) (
  rate(
    {env="prod", service="checkout"} |= "ERROR" [5m]
  )
)
~~~

The result has unit **log entries/second** (matching log lines per second), estimated over a 5-minute window.

If the query returns 0.2, that means an average of about **0.2 matching log lines per second** over the window, equivalent to ~12 lines/minute. It does not mean the service only processed 0.2 requests/second.

### 7.2. Choosing an Appropriate Window

| Window | Advantage | Risk |
|---|---|---|
| `[1m]` | Fast reaction | High jitter, prone to No data when logs are sparse |
| `[5m]` | Balanced for operations | Smooths out very brief spikes |
| `[15m]` | More stable | Slower reaction |
| `[1h]` | Longer overview | Masks short peaks and recent shifts |

Choose the window to match your goal. Avoid using `[1m]` on every panel merely to feel real-time; ingestion lag and low log counts can make charts noisy.

### 7.3. Comparing count_over_time and rate

For the same log selector and window:

- `count_over_time(...[5m])`: number of entries in 5 minutes.
- `rate(...[5m])`: entries per second, estimated over 5 minutes.

To display **entries/minute**, multiply `rate` by 60:

~~~logql
60 *
sum by (service) (
  rate({env="prod", service="checkout"} |= "ERROR" [5m])
)
~~~

Set the matching Unit in Grafana, e.g., `logs/min`. Never multiply by 60 and still label the unit `logs/s`.

## 8. Log Volume with bytes_over_time and bytes_rate

Log frequency can spike from repeated errors, yet a single long stack trace can also inflate volume sharply even when line counts stay modest.

### 8.1. Volume in a Window

~~~logql
sum by (service) (
  bytes_over_time(
    {env="prod", service="checkout"}[5m]
  )
)
~~~

The result is log bytes over 5 minutes by service.

### 8.2. Byte Generation Rate

~~~logql
sum by (service) (
  bytes_rate(
    {env="prod", service="checkout"}[5m]
  )
)
~~~

The result is **bytes/second**. You can convert to MiB/s or select an appropriate unit in Grafana.

### 8.3. When to Use Byte Rate?

- Monitoring abnormal log volume.
- Detecting huge stack traces or oversized payloads.
- Estimating ingestion pressure.
- Comparing which services emit the most logs.
- Spotting debug logging accidentally left enabled in production.

**Byte rate is neither request count nor severity.** One large stack trace can consume more bytes than many short errors. Combine it with log counts and error-event rates to diagnose the cause.

## 9. Parsing JSON/logfmt/regexp and Filtering the Right Fields

### 9.1. JSON Parser

~~~logql
{env="prod", service="checkout"}
| json
| level="error"
~~~

The JSON parser extracts fields from logs for filtering. Missing fields or parse failures can alter results unexpectedly.

### 9.2. Logfmt Parser

~~~logql
{env="prod", service="checkout"}
| logfmt
| level="error"
~~~

Pick the parser matching the actual format; do not apply the JSON parser to logfmt or assume every message shares the same schema.

### 9.3. Regexp Parser

For text logs with a stable structure, fields can be extracted with a regexp parser:

~~~logql
{service="checkout"}
| regexp "status=(?P<status>[0-9]+) duration_ms=(?P<duration>[0-9]+)"
| status >= 500
~~~

The regexp parser works when formatting is predictable, yet breaks easily if log messages change. Prefer JSON/logfmt with clear schemas whenever possible.

### 9.4. Filtering Parser Errors

When using parsers, Loki can attach the **`__error__`** label to entries that fail to parse. If a metric query should only include cleanly parsed records, add the corresponding filter:

~~~logql
{env="prod", service="checkout"}
| json
| __error__=""
| level="error"
~~~

If excluding parser failures from the main metric, maintain a **separate metric counting parse errors**; otherwise, dashboards may look like error logs dropped simply because parsing started failing.

## 10. Unwrap: Creating Metrics from Numeric Fields in Logs

**`unwrap`** extracts a numeric value from a parsed field so range aggregations operate on **that value** instead of counting lines.

### 10.1. Average Duration

~~~logql
avg_over_time(
  {env="prod", service="checkout"}
    | json
    | unwrap duration_ms
    | __error__="" [5m]
)
~~~

The result is the **average duration in ms** across log entries with a valid `duration_ms` in the 5-minute window.

### 10.2. p95 Duration from Logs

~~~logql
quantile_over_time(
  0.95,
  {env="prod", service="checkout"}
    | json
    | unwrap duration_ms
    | __error__="" [5m]
)
~~~

The result is the 95th percentile of **durations recorded in logs**, which does not necessarily equal p95 from a Prometheus histogram. If logs are sampled or only slow requests are logged, this quantile can be biased.

### 10.3. Summing a Numeric Field

~~~logql
sum_over_time(
  {service="checkout"}
    | json
    | unwrap response_bytes
    | __error__="" [5m]
)
~~~

The result is the sum of `response_bytes` values in the window, provided each log entry has a valid meaning and consistent unit. If the field represents each request's response size, the sum can approximate total logged bytes; watch for sampling and duplicates.

### 10.4. Rate of a Counter Field Logged in Logs

If logs emit monotonically increasing counter snapshots, **`rate_counter`** can follow `unwrap` per the syntax and semantics supported by your Loki version:

~~~logql
rate_counter(
  {service="checkout"}
    | json
    | unwrap bytes_sent_total
    | __error__="" [5m]
)
~~~

Use only when the field is truly a **cumulative counter** with understood reset behavior. If each log merely reports the bytes of a single response, that is a gauge/event value rather than a counter; use an appropriate aggregation like `sum_over_time`.

### 10.5. Avoid Confusing Log p95 with SLI p95

- Prometheus histogram metrics are typically instrumented across all measured requests with defined buckets/observations.
- `quantile_over_time` on logs computes quantiles solely over log entries containing a valid duration field.
- Sampling, missing logs, retries, and log emission policies can make the log sample differ from actual traffic.

Clearly name the panel **p95 duration from completion logs** if the source is logs; never label it an official service latency SLI without proving coverage.

## 11. Creating Frequencies and Ratios from Log Events

### 11.1. Error Event Rate

Suppose JSON logs carry `event="request_completed"` and `status_code`. To count 5xx completion logs:

~~~logql
sum by (service) (
  rate(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
      | status_code >= 500
      | status_code < 600
    [5m]
  )
)
~~~

The result is **5xx request-completion log events/second**, provided each completion log represents one request and logs are emitted completely.

### 11.2. Error Event Count and Total Event Count

**Numerator:**

~~~logql
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
      | status_code >= 500
      | status_code < 600
    [5m]
  )
)
~~~

**Denominator:**

~~~logql
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
    [5m]
  )
)
~~~

Both sides share the exact same stream selector, event type, parser, and clean-parse filter. The numerator only adds the 5xx status condition.

### 11.3. Error Ratio from Completion Logs

~~~logql
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
      | status_code >= 500
      | status_code < 600
    [5m]
  )
)
/
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
    [5m]
  )
)
~~~

The raw result is a **0–1** ratio. In Grafana, choose **Percent (0.0–1.0)** so 0.05 displays as 5%.

**Only call this a request error ratio when a log contract guarantees one completion event per eligible request**, with no uneven sampling/dropping and no duplicates. If logs are merely exception lines, call it **error-event ratio** or **error-log-line ratio**.

### 11.4. Matching Scope on Both Sides

| Dimension | What Must Match Between Numerator and Denominator? |
|---|---|
| Stream | Same `env`, `service`, `cluster`/`tenant` |
| Event type | Same `request_completed` |
| Parser | Same JSON/logfmt schema and parse-error handling |
| Time | Same `[5m]` or identically defined window |
| Cohort | Same `route`, `method`, `region`, `version` if filtered |
| Unit | Same completion events or deduplicated request IDs |
| Sampling | Same sampling policy and coverage |

If the numerator counts ERROR logs while the denominator counts `request_completed`, the two sides do not share the same unit of observation.

## 12. No Error Logs: Zero or No Data?

### 12.1. Three States to Distinguish

| Situation | Interpretation |
|---|---|
| Query returns numeric 0 | Numeric result 0 per calculation |
| Query returns no series | No data: no matching log entries/streams/results |
| Query errors or times out | No valid result due to query failure |

A stream selector that exists yet has no lines matching `|= "ERROR"` may cause the query to return no series. Never assume the output automatically becomes 0.

### 12.2. Numerator Absent, Denominator Present

If the denominator has completion events while the numerator has zero 5xx events, under the instrumentation contract this can mean **zero errors in the window**. To produce a zero numerator carrying matching labels, vector matching can be used:

~~~logql
(
  sum by (service) (
    count_over_time(
      {env="prod", service="checkout"}
        | json
        | event="request_completed"
        | __error__=""
        | status_code >= 500
        | status_code < 600
      [5m]
    )
  )
  or on (service)
  (
    0 *
    sum by (service) (
      count_over_time(
        {env="prod", service="checkout"}
          | json
          | event="request_completed"
          | __error__=""
        [5m]
      )
    )
  )
)
/
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
    [5m]
  )
)
~~~

Use this only when the **denominator has sufficient data** and an absent numerator genuinely signifies zero error events. If both are absent, the result remains No data. If log ingestion stops, never force the entire ratio to 0%.

### 12.3. `absent_over_time`: Detecting Absence of Logs

~~~logql
absent_over_time(
  {env="prod", service="checkout"}[5m]
)
~~~

This can detect when no matching log entries arrive over 5 minutes. However:

- Low-traffic services can legitimately emit zero logs in a window.
- One silent stream does not prove the Loki ingestion pipeline is broken.
- If the selector only captures ERROR logs, having no errors can be healthy.
- Cross-check request volume or a periodic heartbeat/log event to detect an ingestion outage.

A better approach monitors a **heartbeat event** or dedicated telemetry health signal alongside request-volume metrics to confirm whether traffic exists.

### 12.4. Parse Errors and Missing Fields

If a query includes **`__error__=""`**, logs failing to parse are excluded from the metric. Build a separate panel for parse errors, missing fields, or schema drift. Otherwise, error event counts can appear to drop artificially after a format change.

## 13. Pipeline Filters: Optimizing Before Aggregating

A LogQL query typically follows these layers:

1. **Stream selector:** selects indexed labels.
2. **Line filters:** string or regex filtering on the log line.
3. **Parser:** JSON/logfmt/regexp.
4. **Label filters:** filters on parsed fields.
5. **Unwrap:** extracts numeric field if needed.
6. **Range aggregation:** computes count/rate/quantile.

### 13.1. Filter Streams Early

~~~logql
{env="prod", service="checkout"}
|= "ERROR"
| json
| level="error"
~~~

The selector shrinks the stream set first; the line filter shrinks log lines; the parser only runs on what remains. This order usually saves parsing work.

### 13.2. Avoid Overly Broad Selectors

~~~logql
{env=~".+"}
| json
| level="error"
~~~

A broad selector can scan huge numbers of streams and log volumes. Add stable, necessary labels such as `service`, `cluster`, `namespace`, and `env` whenever available.

### 13.3. Use Regex Intentionally

**`|~`** and regex label matchers can cost more than simple string filters. When searching for a fixed string, prefer **`|= "timeout"`** over broad regexes. When grouping statuses, parse status numerically and use a meaningful range filter.

### 13.4. Limit Windows and Series Counts

- Do not use `[30d]` across all logs on a continuously refreshing panel unnecessarily.
- Retain only required labels in `sum by`.
- Pick suitable dashboard time ranges and query steps.
- Avoid multiple nearly identical queries scanning the same streams.
- Check query stats/inspector and backend resources when queries run slowly.

## 14. Grafana Dashboard: Displaying Metrics from Logs

### 14.1. Choosing Visualizations by Question

| Question | Suggested Visualization | Unit |
|---|---|---|
| ERROR log rate over time? | **Time series** | `logs/s` |
| How many timeouts in 5 minutes? | **Stat** | `log entries` |
| Which service emits the most ERRORs? | **Bar chart/Table** | `log entries` or `logs/s` |
| How is log byte volume growing? | **Time series** | `bytes/s`, `MiB/s` |
| p95 duration logged in completion logs? | **Time series/Stat** | `ms` or `seconds` |
| Ratio of 5xx completion events? | **Stat/Time series** | `Percent (0.0–1.0)` |

### 14.2. Panel Titles Must State the Unit of Observation

Clear titles:

- Checkout ERROR log lines/s — 5m
- Request completion events 5xx ratio — 5m
- Loki bytes/s by service
- p95 duration from completion logs — 5m

Vague titles:

- Error rate
- Traffic
- Latency

If the panel counts logs, explicitly write **logs/events**; never label it `requests/s` when the query actually counts log entries.

### 14.3. Basic Panel Configuration

1. Open the dashboard and select **Add visualization**.
2. Choose data source **Loki**.
3. Switch the query editor to metric query mode if the UI provides that option.
4. Write LogQL containing a range aggregation.
5. Select **Time series**, **Stat**, or **Bar chart**.
6. Verify field names, legend, unit, and query type (Range/Instant).
7. Confirm time range and step.
8. Open **Query inspector** to inspect the interpolated query, execution time, and results.
9. Click **Apply**, then **Save dashboard**.
10. Re-open the dashboard and confirm queries/legends/units remain intact.

Control names and placement vary by Grafana/Loki plugin version. If the editor is in Logs mode, output may be log entries rather than metric series; check the preview before selecting the visualization.

### 14.4. Range and Instant Queries

- **Range query:** Grafana evaluates the expression at multiple timestamps, fitting Time series.
- **Instant query:** evaluates at a single timestamp, fitting Stat or a current snapshot value when semantics match.

With `count_over_time(...[5m])`, a range query plots a rolling count curve over time. An instant query returns a single count over the 5-minute window ending at evaluation time.

### 14.5. Units, Legends, and Thresholds

- `rate(log-range)` → `logs/s`.
- `count_over_time` → `entries/window`.
- `bytes_rate` → `bytes/s`.
- `avg_over_time(unwrap duration_ms)` → `milliseconds`.
- 0–1 ratio → `Percent (0.0–1.0)`.

Thresholds only change severity display styling; they do not automatically create alert rules. Add a panel description stating the query window and event definition.

## 15. Variables and Query Windows

### 15.1. Filtering by Service/Environment

~~~logql
sum by (service) (
  rate(
    {env="$env", service=~"${service:regex}"}
      |= "ERROR"
    [5m]
  )
)
~~~

If multi-value is enabled, use Grafana-compatible regex formatting and verify the interpolated query. Numerator and denominator in a ratio must use identical variables and formatting.

### 15.2. Fixed Window and Dynamic Window

A **Fixed window `[5m]`** is easy to interpret and suited for comparisons or stable alerting.

A **Dynamic window** driven by dashboard resolution/interval helps charts adapt while zooming. However, changing the window changes the metric's semantics. When using a dynamic interval, document it clearly and apply the exact same window to both numerator and denominator.

### 15.3. Dashboard Time Range Differs from Range Selector

Dashboard Last 1 hour determines the interval Grafana requests; `[5m]` in LogQL determines the lookback window at each evaluation point. A range query over Last 1 hour with `[5m]` yields points where each point aggregates the preceding 5 minutes.

Do not assume dashboard Last 1 hour automatically changes `[5m]` to `[1h]`.

### 15.4. Do Not Use Variables for Access Control

`$service=checkout` is strictly a UI/query filter. Log read permissions remain enforced by Grafana/data source/Loki tenant and backend authorization. Hiding variables or restricting dropdown options does not protect out-of-scope data.

## 16. From Logs to Traces and Metrics: Linking Signals

A metric derived from logs reveals **event frequency or distribution**, yet rarely explains root cause on its own.

~~~mermaid
flowchart LR
    M["Log-derived metric<br/>ERROR logs/s rising"] --> L["Loki Logs<br/>read specific events"]
    L --> T["Trace ID / Tempo<br/>inspect spans and dependencies"]
    M --> P["Prometheus metrics<br/>request rate, error ratio, p95"]
    P --> C["Compare same service/env/time"]
    T --> C
~~~

### 16.1. From Metric Panel to Logs

When ERROR logs/s spikes:

1. Open Explore Loki.
2. Keep the exact service, env, region, and time range from the panel.
3. Look for messages, status codes, exceptions, or retry patterns.
4. Check whether one request emits multiple log lines.
5. Grab `trace_id` or correlation ID if authorized.

### 16.2. From Logs to Tempo

If logs carry a trace ID:

- Use the configured Grafana/Loki data link/derived field.
- Open the corresponding trace in Tempo.
- Inspect slow/errored spans, downstream dependencies, and durations.
- Verify access permissions and tenant; knowing a trace ID does not grant permission to read the trace.

### 16.3. Comparing with Prometheus

Place log event rates alongside:
- `http_requests_total` rate.
- HTTP 5xx request ratio.
- p95/p99 latency from histograms.
- scrape/ingestion health.

If ERROR log lines climb while request error ratio stays flat, the application may be logging the same failure repeatedly, retrying, or hitting errors that do not affect HTTP responses. Check event semantics before drawing conclusions.

## 17. Alerting and Recording: When Should Log Metrics Be Used Long-Term?

### 17.1. Grafana Alert Rules

A Loki metric query can power Grafana alerting when the data source/version/config supports alerting for that query type. Example:

~~~logql
sum(
  rate(
    {env="prod", service="checkout"}
      | json
      | level="error"
    [5m]
  )
)
~~~

You can trigger when the log error rate exceeds a threshold over a duration. Keep in mind:
- One request can generate multiple ERROR logs.
- The logging pipeline can drop or delay logs.
- Parse errors remove events from the query.
- Low traffic makes rates jittery.
- Broad queries consume significant resources.

### 17.2. Do Not Confuse Event Rate Alerts with Request Error Rate

If a rule checks **ERROR log lines/s > 2**, the alert message should explicitly state it measures log-line rate. To alert on request failure ratios, prefer dedicated request counters/SLOs or verified complete completion logs.

### 17.3. Recording Rules or Materialization

When multiple dashboards/consumers rely on the same log-derived signal:
- Check Loki Ruler/recording rules if supported by your deployment architecture.
- Or build a pipeline converting log events into metrics in a suitable telemetry backend.
- Define retention, evaluation interval, labels, and cost.
- Never assume an ad-hoc Grafana panel query is saved as a durable metric.

### 17.4. Permissions and Tenant

The alert evaluator/service identity may hold different permissions from dashboard viewers. Ensure rules query only approved tenants/scopes and notifications never leak sensitive log messages to external channels.

## 18. Practice A — Creating an ERROR Log Rate

**Goal:** Display production checkout ERROR logs per second.

1. Open Explore and select an authorized Loki data source.
2. Verify `env` and `service` stream labels.
3. Run log query `{env="prod", service="checkout"} |= "ERROR"` to confirm entries exist.
4. Switch to metric query.
5. Run:

~~~logql
sum by (service) (
  rate(
    {env="prod", service="checkout"} |= "ERROR" [5m]
  )
)
~~~

6. Select Time series, unit `logs/s`, legend `service`.
7. Toggle time range between Last 15 minutes and Last 1 hour.
8. Open Query inspector and verify the `[5m]` window stays unchanged.
9. Pick a spike timestamp and inspect the specific logs in Explore.

**Pass criteria:** Learner explains the number is **log entries/s**, not requests/s, and identifies the 5-minute query window.

## 19. Practice B — Computing 5xx Request Ratio from Completion Logs

**Lab conditions:** The application emits exactly one `request_completed` log event per completed request, logs are not sampled/dropped, and `status_code` is numeric.

Numerator:

~~~logql
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
      | status_code >= 500
      | status_code < 600
    [5m]
  )
)
~~~

Denominator:

~~~logql
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
    [5m]
  )
)
~~~

Ratio:

~~~logql
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
      | status_code >= 500
      | status_code < 600
    [5m]
  )
)
/
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
    [5m]
  )
)
~~~

1. Run numerator and denominator separately.
2. Confirm identical service, env, event type, parse-success filter, and `[5m]`.
3. Inspect sample logs to confirm each completion event represents one request.
4. Choose Unit `Percent (0.0–1.0)`.
5. Test windows with traffic and windows without traffic.
6. If the numerator is absent while the denominator is positive, display 0 only when the event contract confirms missing error events mean zero errors.
7. If the denominator is 0 or No data, display an undefined/missing-data state.

**Pass criteria:** Never label the ratio as request error ratio unless one event/request is guaranteed and sampling/duplicates are handled.

## 20. Practice C — p95 Duration from JSON Logs

1. Confirm logs have a numeric `duration_ms` field.
2. Test parsing with:

~~~logql
{env="prod", service="checkout"}
| json
| duration_ms > 0
~~~

3. Run:

~~~logql
quantile_over_time(
  0.95,
  {env="prod", service="checkout"}
    | json
    | unwrap duration_ms
    | __error__="" [5m]
)
~~~

4. Choose Time series, unit `milliseconds`.
5. Compare against a Prometheus p95 histogram if available.
6. Explain discrepancies caused by sampling, parser errors, log policies, duplicate events, or differing cohorts.

**Pass criteria:** Panel is explicitly titled **p95 duration from logs**, without claiming it as an official latency SLI unless coverage is proven.

## 21. Common Errors and How to Fix Them

| Symptom | Possible Cause | How to Check/Fix |
|---|---|---|
| Log query runs yet Time series shows no numbers | Using a log query instead of a metric query | Add a range aggregation |
| `count_over_time` is abnormally high | One request emits multiple log lines | Define event semantics, filter by event type |
| `rate` mistaken for `requests/s` | Function counts log entries | Rename panel to `logs/s` |
| Log error ratio lower than metrics | Uneven success/error sampling or missing completion events | Check coverage and use full metric counters |
| Error ratio higher than metrics | One request logs multiple ERRORs/retries | Deduplicate or define as error-event ratio |
| JSON query misses fields | Schema mismatch or parse failure | Inspect raw logs, check `__error__` |
| Numeric `unwrap` returns error | Field is string/null or unparseable | Check types, filter parse errors |
| p95 from logs is unstable | Small sample or sampling bias | Display sample volume, widen window, or use histograms |
| `count_over_time` returns No data when no ERRORs exist | No matching entries/series | Distinguish No data from 0 |
| `absent_over_time` fires on low-traffic services | Zero events in window is valid | Combine with request volume/heartbeat |
| `logs/s` spikes while `requests/s` is flat | Duplicate logging or repeated error logs | Compare event counts and request metrics |
| Query is slow | Broad selector, heavy parser/regex | Select labels first, line-filter early, narrow range |
| Cardinality explodes | Grouping by `trace_id`/`request_id`/`user_id` | Group only by bounded labels; inspect IDs in Logs/Traces |
| Byte volume rises while line count stays steady | Large stack traces/payloads | Use `bytes_rate`/`bytes_over_time` |
| Panel lacks clear unit | Wrong standard unit chosen | Specify `logs/s`, `entries/5m`, `bytes/s`, `ms`, or ratio |
| Range query chart shows rolling counts | Overlapping range windows | Explain window and step |
| Parse failures excluded causing error rate to drop | `__error__=""` drops parser-error records | Monitor parse errors separately |
| Ratio becomes 0 when denominator is 0 | Query/default mapping forces zero | Keep No traffic/undefined |
| Alert is too noisy | Tiny window, low log rate, event bursts | Tune window, pending duration, and volume condition |
| Alert fails to run with Loki query | Datasource/alerting config unsupported | Check plugin/version alerting support |
| Trace link fails to open | Missing trace ID, correlation, or permissions | Check derived fields and Tempo tenant |
| Dashboard consumes heavy resources | Broad log-scanning queries, rapid refresh | Optimize selectors, windows, refresh, and recording strategy |

## 22. Self-Check Questions

**Question 1.** Does `count_over_time({service="checkout"}[5m])` measure requests or log entries?

**Question 2.** What unit does `rate({service="checkout"} |= "ERROR" [5m])` have?

**Question 3.** Why is `ERROR log lines / all log lines` not automatically the request error ratio?

**Question 4.** When can a ratio derived from completion logs be called a request error ratio?

**Question 5.** What questions does `bytes_rate` answer, and what does it not answer?

**Question 6.** How does `unwrap duration_ms` differ from `count_over_time`?

**Question 7.** Why should `trace_id` or `request_id` stream labels not be created?

**Question 8.** What does `__error__=""` after a JSON parser do? Why should parse failures be tracked separately?

**Question 9.** Does a query returning No data when there are no error logs guarantee error count is 0?

**Question 10.** Is `absent_over_time` on an ERROR stream enough to prove Loki ingestion is healthy?

**Question 11.** One request retries three times and emits three ERROR logs. What is `rate(ERROR logs)` measuring?

**Question 12.** Why might p95 duration from logs differ from p95 in a Prometheus histogram?

**Question 13.** How do dashboard time range Last 1 hour and LogQL range `[5m]` differ?

**Question 14.** Does a metric query in a panel automatically write a new metric into Prometheus?

### Suggested Answers

1. **Log entries** matching the selector within a 5-minute window.
2. **Log entries/second**, not automatically `requests/s`.
3. One request can emit multiple log lines or zero logs; sampling and logging policies separate the two populations.
4. When a contract guarantees one completion event per eligible request, with no duplicates/drops/uneven sampling and identical cohorts.
5. Log data rate per second; it does not measure request counts or severity.
6. `unwrap` extracts a numeric field to compute statistics over its values; `count_over_time` counts log entries.
7. Very high cardinality creates excessive streams/index entries.
8. Excludes entries that failed parsing; a separate metric prevents schema drift from hiding silently.
9. **No.** It could be No data, a wrong selector, or missing ingestion.
10. **No.** The service might have low traffic; check heartbeat/request volume and telemetry health.
11. **Error log lines/s**, potentially three events for one request.
12. Log samples may suffer from sampling/drops/duplicates or cover a different cohort than metric observations.
13. Dashboard time range picks the queried interval; `[5m]` is the lookback window at each evaluation point.
14. **No.** It returns a numeric result from Loki; separate recording/materialization is needed for durable storage.

## 23. Checklist Before Saving the Dashboard

- [ ] I know whether the query returns **log entries** or **numeric metric series**.
- [ ] I clearly defined whether a log event represents a request, attempt, or operation.
- [ ] I chose the right range aggregation: `count`, `rate`, `bytes`, or `unwrap`.
- [ ] I set accurate panel titles and units: `logs/s`, `entries/5m`, `bytes/s`, `ms`, or ratio.
- [ ] I chose stable stream labels and scoped the range right in the selector.
- [ ] I avoided high-cardinality labels like `request_id`, `trace_id`, `user_id`.
- [ ] I filtered strings early before parsers where appropriate.
- [ ] I checked JSON/logfmt/regexp schemas and parse errors.
- [ ] I verified unwrap fields are numeric with clear units and accurate `__error__` filtering.
- [ ] For ratios, numerator and denominator share the same event type, cohort, parser, window, and sampling policy.
- [ ] I do not call a log-line ratio a request error ratio without a guaranteed one-event-per-request contract.
- [ ] I distinguish zero, No data, ingestion lag, and query errors.
- [ ] I do not rely on `absent_over_time` alone to prove ingestion health.
- [ ] I verified rolling windows and query step.
- [ ] I inspected multi-value/variables after interpolation.
- [ ] I placed the dashboard alongside Prometheus metrics and telemetry health.
- [ ] I checked links to Explore/Tempo and access permissions.
- [ ] I kept secrets and sensitive data out of labels and URLs.
- [ ] I checked query cost, refresh interval, and cardinality.
- [ ] I saved, reopened, and verified panels, legends, units, and links.

## 24. Takeaways

LogQL metric queries convert log events into **frequencies, counts, byte volumes, and statistics of numeric fields**. `count_over_time` counts entries in a window; `rate` computes entries per second; `bytes_over_time` and `bytes_rate` measure data volume; `unwrap` combined with `avg_over_time`, `quantile_over_time`, or related functions summarizes numeric fields. This complements log exploration, helping dashboards reveal trends and event concentrations.

Still, a metric's meaning starts with the **log contract**: what one line represents, whether all requests are logged, whether duplicates/retries/sampling occur, whether parsing succeeds, and whether numerator and denominator match cohorts. **Log lines/s is not requests/s; ERROR log ratio is not request failure ratio without a one-event-per-request contract; No data is not zero.** Combine log-derived metrics with Prometheus request metrics, telemetry health, and Tempo traces for investigation; use alerting/recording appropriately when durable signals are required.
