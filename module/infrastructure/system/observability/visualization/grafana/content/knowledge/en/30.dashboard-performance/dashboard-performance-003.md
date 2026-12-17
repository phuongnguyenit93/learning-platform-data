# Narrowing Time, Labels, and Groupings at the Source

A checkout service Grafana dashboard has 24 panels. On every open, the browser waits on multiple Prometheus queries, a logs panel searches across all Loki streams, and a top-routes table generates thousands of groups. The on-call engineer only needs checkout status over the last 15 minutes, yet the dashboard is querying 30 days and retaining dimensions such as pod UID, request ID, and user ID. Charts load slowly, Prometheus processes too many time series, Loki reads excessive data, and the output remains hard to read.

An effective solution usually starts **at the query source**: constraining the time range, picking selective labels, and aggregating down to only the required groups before sending data to Grafana. A clean-looking panel after a query returns millions of samples can still be expensive; hiding columns or applying transformations does not make the backend scan less data.

This lesson belongs to the **Dashboard Performance** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; learners use Explore, panels, variables, transformations, and signal linking for incident analysis. The focus here is **narrowing time, labels, and groupings at the source**, while measuring before/after impact.

After this lesson, you can:

- Explain why time range, query step, and sample count affect query duration and resource usage.
- Choose selective label selectors for Prometheus and Loki.
- Reduce cardinality and group count by keeping only the dimensions needed for operational questions.
- Apply PromQL aggregation in the right order, especially for counters and histograms.
- Bound Top N queries, avoiding querying all routes/instances when only prominent groups are needed.
- Narrow LogQL using stream labels, time range, and line filters before expensive parsing stages.
- Bound Tempo/TraceQL searches by service, status, duration, and incident window.
- Design Grafana variables/All so they do not accidentally expand query scope.
- Know when recording rules, query caching, or dashboard refresh adjustments apply.
- Distinguish datasource-side filtering from transformations that run after data is returned.
- Use Query Inspector and Explore to identify expensive queries and verify results.

## 1. Start from the Operational Question and Query Cost

### 1.1. A Fast Dashboard Must Answer the Right Question

Before editing queries, write down the question each panel needs to answer:

| Question | Needed Data | Typically Appropriate Scope |
| --- | --- | --- |
| Is checkout experiencing rising errors? | Error ratio/RPS | 15–60 minutes, by service |
| Which route has the most errors? | Error count/rate by route | 15–60 minutes, Top N routes |
| Is p95 latency breaching SLO? | Histogram buckets/quantile | 1–6 hours or per incident |
| Which pod is CPU-saturated? | CPU usage/limit by pod | 15–60 minutes, only that service's pods |
| Are there error logs around deploy time? | Loki logs by service/level | A few minutes around deploy |
| Which trace is slow? | TraceQL by service/duration | Incident window, limited attributes |

If the question only asks for service health, querying per user, request, or all spans is overly detailed. If debugging a specific request, service-level aggregates alone may fall short. **Granularity must match the decision the user needs to make.**

### 1.2. Four Primary Cost Sources

1. **Time and resolution:** longer time ranges and smaller query steps produce more evaluation points.
2. **Number of series/streams/spans:** broad selectors and high-cardinality labels increase the data that must be examined.
3. **Calculation complexity:** regexes, parsing, joins, histogram quantiles, subqueries, and heavy transformations can increase CPU/memory.
4. **Frequency and concurrency:** many panels, many queries, frequent refreshes, and many concurrent viewers multiply load.

A panel can be slow due to backend querying, network, Grafana transformations, or browser rendering. Measure the right layer before optimizing.

### 1.3. Estimating Dashboard Load

A simple estimate for query executions per second:

\[
QPS_{\mathrm{dashboard}}\approx
\frac{N_{\mathrm{viewers}}\times N_{\mathrm{queries\ per\ refresh}}}
{T_{\mathrm{refresh\ (seconds)}}}
\]

Illustrative example: 20 viewers, each refresh executes 18 queries, refreshing every 30 seconds:

\[
\frac{20\times18}{30}=12\ \text{query executions/second}
\]

This is only a rough estimate excluding dashboard load, query retries, cache hits, panel visibility, Explore, alerting, or backend query fan-out. It highlights that reducing query count and refresh frequency can matter just as much as optimizing a single expression.

### 1.4. Measure Before Changing

Record:

- Dashboard load time and per-panel time.
- Query duration, returned rows/series/points.
- Datasource and query type.
- Time range, step/max data points.
- Panel count and query count per panel.
- Query errors, timeouts, and No data states.
- Backend load level if operational dashboards/metrics exist for Prometheus, Loki, or Tempo.

Do not merely write “dashboard is slow.” Specify exact panels/queries and measurement timestamps so before/after comparisons are possible.

### 1.5. Prioritization Principles

Proceed in order:

1. Identify unnecessary panels or duplicate queries.
2. Constrain time range and resolution.
3. Narrow datasource selectors with selective labels.
4. Aggregate down to the genuinely needed group count.
5. Simplify parsing/expressions and move repeated calculations to recording rules when appropriate.
6. Tune refresh, caching, and concurrency.
7. Re-verify metric, SLI/SLO, and drilldown correctness.

Do not optimize merely for smaller timings if the new query drops errors or alters statistical meaning.

## 2. Narrowing Query Time and Resolution

### 2.1. Time Range Determines Which Data Is Examined

A dashboard query spanning 30 days ago to now examines far more data than the same query over 15 minutes. Use:

- **15–60 minutes:** triaging an active incident.
- **6–24 hours:** reviewing intraday changes or post-deploy behavior.
- **7–30 days:** trends, capacity, seasonality, and matching SLO windows.

These are guidelines, not hard limits. A 30-day SLO may need 30 days of data; a realtime panel does not need to query 30 days just because another dashboard uses that range.

Set the default dashboard range to fit its primary goal while letting users widen it when needed. Panel links to investigation dashboards should preserve the incident window if viewers need to reproduce a historical event.

### 2.2. Query Step and Max Data Points

For Prometheus range queries, Grafana sends the query along with the time span and resolution (step). A small step returns many points; a large step reduces points but may hide short spikes or make charts look smoother than reality.

Related settings in Grafana can include:

- **Max data points:** caps target points requested/displayed by the panel per resolution.
- **Min interval:** prevents queries from using an interval smaller than appropriate.
- **Query interval/step:** affects spacing between evaluation timestamps.
- **Time range:** `from`/`to` define the query window.

For example, a 1,000-pixel-wide panel does not need 100,000 points just to draw one line. Yet dropping to 10 points can lose critical spikes. Pick resolution to match the question and check behavior when zooming into short spans.

### 2.3. Using `$__rate_interval` for Counters

For Prometheus counters, `rate()` needs enough samples inside the range vector. Grafana provides the `$__rate_interval` macro to pick a window matching the scrape interval and query resolution in compatible setups:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[$__rate_interval]
  )
)
```

This macro is no substitute for understanding the metric. Check scrape interval, datasource settings, and the interpolated query in Query Inspector. If the range is too short relative to scrape interval, `rate` can lack samples; if too long, brief spikes are smoothed out.

### 2.4. `$__interval` and `$__rate_interval` Are Not Identical

- `$__interval` typically represents a time interval/step matched to panel width and time range.
- `$__rate_interval` is tailored for counter `rate` range vectors, accounting for scrape interval.

Do not mechanically replace every `[5m]` with `$__interval`. If the query is `rate(counter[...])`, check the appropriate macro. If the query is `avg_over_time(gauge[...])`, the statistical question may call for a different window.

### 2.5. Choosing Instant vs. Range Query Type

A **Range query** returns a time series of points, suitable for Time series panels. An **Instant query** evaluates an expression at a single point in time, suitable for Stat panels or a current snapshot. Using a range query for a Stat panel can return many unnecessary samples; using Instant for a trend panel yields no history.

When users select a historical time range, Instant queries generally evaluate at the end of the range or per corresponding query options; check UI and Query Inspector to avoid misreading “current value” as wall-clock now.

### 2.6. Avoid Overly Long Ranges on Realtime Panels

A Last 30 days dashboard with 20 panels refreshing every 10 seconds repeatedly runs long queries even though viewers only watch the latest minutes. Consider:

- Shorter default range for realtime dashboards.
- 30–60 second refresh, or aligned with scrape/ingestion.
- Slower refresh or a separate dashboard for long-term trend panels.
- Disabling auto-refresh when second-by-second fresh data is unneeded.

### 2.7. Query Windows Must Match Semantics

Use clear titles:

- `5xx ratio — rolling 5m`
- `p95 latency — last 1h`
- `SLO availability — rolling 30d`
- `CPU usage — last 15m`

Two panels with the same dashboard time range but different range vectors/windows can answer different questions. Do not compare them as identical measurements.

## 3. Narrowing Label Selectors in Prometheus

### 3.1. Pick Labels That Define the Exact Scope

A Prometheus metric often carries many labels. Example:

```text
http_requests_total{
  environment="production",
  cluster="ap-southeast-1",
  namespace="commerce",
  service="checkout",
  route="/orders/{id}",
  method="POST",
  status_code="500"
}
```

If the question asks for production checkout error rate, dimensions like user ID, request ID, or pod hash are unnecessary. The selector should keep dimensions that isolate the exact environment/service:

```promql
http_requests_total{
  environment="production",
  service="checkout",
  status_code=~"5.."
}
```

If the dashboard has variables, replace static values with appropriate variables. Confirm label names match real instrumentation; do not assume every exporter uses identical `service`, `app`, or `job` names.

### 3.2. Equality Matchers Usually Narrow Better Than Broad Regexes

When the exact value is known, use an equality matcher:

```promql
http_requests_total{
  environment="production",
  service="checkout"
}
```

Regex matchers are useful for multi-value selections or intentional patterns:

```promql
http_requests_total{
  environment="production",
  service=~"checkout|inventory"
}
```

Avoid overly broad selectors like `service=~".*"` when the panel only needs one service. A regex matching every value does not narrow the series set; negative matchers or matchers on low-selectivity labels can also expand scope considerably.

The ordering of matchers inside braces is not a reliable optimization trick. What matters is **conditions that actually eliminate many series** and are supported by the system's labels/indexes.

### 3.3. Avoid Selectors Without a Metric Name

A query like:

```promql
{environment="production"}
```

can select many metric families across production. If a panel only needs HTTP requests, include the metric name:

```promql
http_requests_total{environment="production"}
```

The metric name is a vital constraint to avoid scanning unnecessary data. Only use generic selectors when intentionally exploring multiple metrics in Explore.

### 3.4. Missing Labels and Empty Values

In Prometheus, label matchers can match series lacking that label if the value is treated as empty per matcher semantics. Thus, the selector:

```promql
http_requests_total{region!="ap-southeast-1"}
```

can include series that have no `region` label at all. If the question requires only series that have a region, ensure the label is attached consistently or add an appropriate condition such as a non-empty matcher and verify actual semantics.

Do not rely on an inconsistently schema'd label to enforce production/staging or tenant boundaries.

### 3.5. Choose Selective and Stable Labels

A good selector typically includes:

- Controlled environment or tenant.
- Specific service/workload.
- Cluster/namespace if scoping is needed.
- Status class or operation if required by the question.

Do not add every label merely because it exists. Each added dimension can grow output group count; a high-cardinality dimension such as `request_id` can turn every request into a separate series.

### 3.6. Count Series Before Adding Group-By

To inspect cardinality, you can use counting expressions in PromQL, for example:

```promql
count by (service) (
  count by (service, route) (
    http_requests_total{environment="production"}
  )
)
```

This example counts route groups per service across current series. To see raw series count, use:

```promql
count(http_requests_total{environment="production"})
```

Counts are an observation at evaluation time, not a complete TSDB cardinality report. You can use Prometheus TSDB status/cardinality tools provided by administrators for deeper analysis.

### 3.7. Do Not Put Per-Event Identifiers into Metric Labels

Labels commonly avoided due to high cardinality:

- `request_id`, `trace_id`, `span_id`.
- `user_id`, `session_id`, `order_id`.
- URL paths containing real IDs such as `/orders/938273`.
- Raw SQL, exception messages, or free-form strings.

Replace them with route templates `/orders/{id}`, status class, service, environment, and dimensions with bounded value sets. Correlation IDs belong in logs/traces or exemplars per telemetry architecture.

## 4. Aggregating to the Right Group Count in PromQL

### 4.1. Each Label in `by(...)` Creates a Grouping Dimension

Query:

```promql
sum by (service, route, method, status_code) (
  rate(http_requests_total{environment="production"}[5m])
)
```

returns groups by service, route, method, and status. With 8 services, 400 routes, 5 methods, and 6 status codes, the theoretical group count can be huge (though not every combination exists).

If the question is only “which service has a high error rate?”, drop route/method from the output:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="production",
    status_code=~"5.."
  }[5m])
)
```

Reducing output dimensions cuts the series Grafana must process and on-call must read.

### 4.2. Allow-List Labels with `sum by(...)`

For overview dashboards, `sum by (service)` is usually clearer than `sum without (pod)` if inputs can gain new labels over time. `without` keeps every label except those listed; when instrumentation adds a new label, output groups can grow unintentionally.

For example:

```promql
sum without (instance, pod) (
  rate(http_requests_total{environment="production"}[5m])
)
```

can still keep `route`, `method`, `status_code`, and other labels. If you want one group per service, use:

```promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
```

Pick `by` or `without` based on the semantics you want to preserve; neither style is universally right for every query.

### 4.3. Compute `rate` Before Aggregating Counters

For counters, the usual correct order is:

```promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
```

Do not aggregate counters first and then apply `rate()` if aggregation loses per-series reset information. Taking `rate` per counter series first before summing lets Prometheus handle counter resets properly.

### 4.4. Keep Only Labels Needed for Subsequent Operations

Example error ratio by service:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="production",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
```

Both sides must share the same `service` grouping key so vector-matching division produces per-service results. Do not keep `pod` in the numerator without having it in the denominator unless vector matching is explicitly configured.

### 4.5. Histograms: Keep `le` Until Calculating Quantiles

For classic histograms, p95 by service:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
```

The `le` label must remain when calling `histogram_quantile`. Dropping `le` during aggregation loses bucket boundaries and invalidates the calculation. Once the quantile is computed, results can be displayed by service without needing extra route/pod labels if the question does not require them.

### 4.6. Use Top N When the Question Truly Asks for “Most Prominent Groups”

Example Top 10 routes by request rate:

```promql
topk(
  10,
  sum by (route) (
    rate(http_requests_total{
      environment="production",
      service="checkout"
    }[5m])
  )
)
```

Top N limits returned series at each evaluation step, though the query must still evaluate the underlying data to determine the top entries. In range queries, membership can shift from step to step; the legend can show entries appearing/disappearing as routes move in and out of the Top 10.

If you want “Top 10 right now,” consider an Instant query. If you want trends of high-error routes across the whole window, explicitly define the ranking window/logic instead of assuming Top N yields a fixed list.

### 4.7. Avoid Grouping by Pod When the Dashboard Only Needs Service

Overview panel:

```promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
```

Instance detail panel:

```promql
sum by (pod) (
  rate(http_requests_total{
    environment="production",
    service="checkout"
  }[5m])
)
```

Match queries to each panel's question. Overview dashboards do not need hundreds of pod series; drilldown dashboards expand only when identifying problematic instances.

### 4.8. Recording Rules for Repeated Calculations

If multiple dashboards continuously calculate the same service request rate/error rate, Prometheus recording rules can pre-store aggregated results:

```yaml
groups:
  - name: service-dashboard
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (environment, service) (
            rate(http_requests_total[5m])
          )
      - record: service:http_errors:rate5m
        expr: |
          sum by (environment, service) (
            rate(http_requests_total{status_code=~"5.."}[5m])
          )
```

This is an example; verify label schema, rule evaluation interval, naming conventions, and Prometheus load. Recording rules trade repeated query compute for storing additional computed time series; they are **not free** and must be managed, reviewed, and tested like any other configuration.

### 4.9. Do Not Drop Dimensions Needed by the SLI Question

Over-reducing groups can hide problems:

- Merging all regions can mask a failing region.
- Merging all routes can dilute errors on one endpoint.
- Dropping status code can break error ratio calculation.
- Merging histogram buckets improperly can invalidate p95.

Before dropping a label, ask: “If this label disappears, can on-call still tell where action is needed?”

## 5. Cardinality: Reducing Series Count at Source Design

### 5.1. Cardinality Is the Number of Label Value Combinations

A metric with labels:

```text
environment: 3 values
service: 20 values
route: 200 values
method: 5 values
status_code: 6 values
```

has a theoretical maximum combination count of:

\[
3\times20\times200\times5\times6=360{,}000
\]

Not all combinations exist, yet the product shows how adding a dimension rapidly multiplies series. A new label with millions of values like `request_id` can push cardinality far beyond manageable limits.

### 5.2. Cardinality Differs from Displayed Group Count

- **Series cardinality:** number of time series in storage.
- **Query output cardinality:** number of series/rows returned by a query.
- **Panel groups:** number of groups seen by the viewer.

`sum by(service)` reduces query output series without deleting source series stored in Prometheus. For lasting cardinality reduction, fix instrumentation/labels or ingestion pipelines per policy.

### 5.3. Design Labels Around Stable Dimensions

Prefer:

- Service/workload.
- Environment/cluster/region if bounded in count.
- Route template or operation name.
- HTTP method.
- Status class or error category with a finite value set.

Avoid:

- Per-request/user/order IDs.
- Dynamic raw URLs/paths.
- Exception text, SQL statements, or messages.
- Exact timestamps, random values, or tokens.

### 5.4. Route Templates Instead of Real Paths

Do not emit:

```text
/orders/10001
/orders/10002
/orders/10003
```

Normalize to:

```text
/orders/{id}
```

Route templates group requests by endpoint and prevent every order ID from becoming a label value. If a framework records raw paths automatically, configure instrumentation to use route templates or a controlled-cardinality attribute.

### 5.5. Do Not Use Labels to Store Trace Context

Trace ID, span ID, request ID, and user ID are helpful for investigating a single request, yet should not become default metric labels. Use:

- Logs with structured fields.
- Distributed traces and span attributes.
- Exemplars to link metric samples to traces when the pipeline supports them.

When linking from metrics to traces, use exemplars/correlation or a suitable mechanism rather than turning every Trace ID into a time series.

### 5.6. Evaluate Label Cardinality at Each Layer

A label might have moderate values in Prometheus yet cause very high cardinality in Loki if used as a stream label. Loki indexes stream labels; placing trace ID/user ID into stream labels can create excessive streams and raise indexing cost. In Loki, keep labels stable and low-cardinality; high-cardinality metadata should live in structured metadata or inside the log line depending on architecture/version.

For Tempo, resource attributes/span attributes must also be considered when designing queries and indexing. Not every attribute is indexed identically; inspect backend configuration and version query capabilities.

## 6. Narrowing LogQL Directly in Loki

### 6.1. Start with Stream Selectors

Loki organizes logs into streams based on label sets. Query selectors should pick the exact service/environment/namespace:

```logql
{service_name="checkout", environment="production", namespace="commerce"}
```

Avoid opening all streams:

```logql
{}
```

Broad selectors force Loki to examine more data. Use stable indexed labels to narrow scope; label names depend on your ingestion pipeline—do not assume every Loki deployment uses `service_name`.

### 6.2. Use Line Filters Before Parsing When Possible

Example:

```logql
{service_name="checkout", environment="production"}
  |= "error"
  | json
  | level="error"
```

A simple string filter `|= "error"` can discard log lines before the JSON parser runs. Filtering solely on a JSON field forces the parser to process lines in the stream selector before evaluating the field condition. Benchmark queries against real log formats and keep semantics right: the word “error” inside a message does not guarantee error severity.

### 6.3. Choose the Right Line Filter Operator

Common line filters in LogQL:

- `|=`: contains substring.
- `!=`: does not contain substring.
- `|~`: matches regex.
- `!~`: does not match regex.

When matching a fixed string, prefer substring filters over complex regexes. Regexes can consume more CPU, especially when the query selects large log volumes.

### 6.4. Parse Once and Only When Needed

If a panel only counts logs containing the word `timeout`, parsing full JSON may be unnecessary:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="production"}
      |= "timeout" [5m]
  )
)
```

If severity must come from JSON:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="production"}
      |= "error"
      | json
      | level="error" [5m]
  )
)
```

These two queries answer different questions. Do not skip the parser if the exact condition is the JSON `level` field, yet do not parse every field when a substring suffices.

### 6.5. Keep Stream Labels Low-Cardinality

Loki stream labels should be stable dimensions with controlled value counts, such as:

- `service_name` or workload.
- `environment`.
- `cluster`/`namespace`.
- A few architectural workload/region components.

Avoid putting `trace_id`, `request_id`, `user_id`, `order_id`, or dynamic URL paths into stream labels. Each label combination can create a new stream, making indexing/compaction and queries expensive.

### 6.6. Structured Metadata and Log Line Fields

High-cardinality metadata may still be needed for investigations. Depending on Loki version and ingestion schema, consider structured metadata or keeping values in JSON log lines instead of making them stream labels. Filtering behavior and performance differ:

| Data Location | Purpose | Considerations |
| --- | --- | --- |
| Stream labels | Select streams via index | Keep cardinality low and stable |
| Structured metadata | Store extra metadata where supported by Loki | Useful for correlation/high-cardinality metadata, not a stream label index |
| Log line JSON | Hold event payload and fields | Parse/filter after stream selector; parsing has cost |

Do not move a field to structured metadata without verifying the schema/features of the running Loki version.

### 6.7. Limit Time Range and Returned Lines

Loki queries are also affected by `from`/`to`. Choose a narrow enough incident window, cap Explore/Logs view results to what on-call needs to read, and avoid querying an entire day of logs for a realtime panel.

If the goal is error-count trends, use a metric query such as `count_over_time` instead of fetching hundreds of thousands of log lines for the browser to count. If the goal is reading specific entries, pick the window and selector first, then limit displayed lines.

### 6.8. Count Logs by Service/Level Instead of Returning All Lines

Example error count by service over 5 minutes:

```logql
sum by (service_name) (
  count_over_time(
    {environment="production"}
      |= "error" [5m]
  )
)
```

This is an illustrative query; it counts the substring `error`, without guaranteeing accurate severity semantics. If JSON logs have a standard `level`, use parser/field filters for accurate counting. Grouping solely by service reduces output series count.

### 6.9. Avoid Unbounded Queries with Dashboard Variables

A Loki variable `service=All` can open all streams if the custom All value is a catch-all regex. That may make sense in ad hoc Explore, but overview dashboard panels should have a clear default service/environment or bounded scope.

When using multi-value selectors, confirm the variable formatter fits regexes and real label values. Do not use raw string interpolation to build LogQL from untrusted inputs.

## 7. Narrowing Trace Queries in Tempo

### 7.1. Traces Are Costly When Searched Too Broadly

A trace can contain many spans and attributes. Searching across long time ranges, many services, and unselective filters can return large result sets or examine many trace records. Start with:

- Incident time window.
- Resource service name.
- Environment/cluster if recorded.
- Error status or duration threshold when appropriate.
- Operation/span name if narrowing is needed.

### 7.2. TraceQL Example Scoped by Service and Errors

```traceql
{ resource.service.name = "checkout" && status = error }
```

This is a TraceQL example; actual resource attributes may differ. Set the time range in Grafana Explore/Tempo query context before searching.

### 7.3. Bound Trace Duration to Find Slow Traces

```traceql
{ resource.service.name = "checkout" && trace:duration > 1s }
```

A duration threshold focuses on traces exceeding a limit, though it does not prove a trace failed. Choose thresholds per SLO or baseline; a batch service may normally have long traces.

### 7.4. Resource Attributes vs. Span Attributes

`resource.service.name` describes the service at resource scope. Span attributes such as operation, HTTP route, or database system sit at span scope depending on instrumentation. Pick the proper scope so queries do not miss.

Do not assume an attribute is indexed just because it exists in spans. Tempo search/index settings and version affect filterability/performance; check backend capabilities.

### 7.5. Sampling and Retention Affect Results

Not finding a trace does not necessarily mean the request never happened:

- Sampling may not have kept that trace.
- The trace may not be ingested yet.
- Retention may have expired older traces.
- Wrong trace ID/tenant/datasource.
- Mismatched attribute name or query scope.

Dashboards should clearly show search time window and source. Do not treat “No traces found” as proof of “No traffic.”

### 7.6. Opening a Specific Trace vs. Searching Traces

If you already have a Trace ID from logs/exemplars, opening the trace directly by ID can be more accurate than a broad search. When looking for slow trace groups, use TraceQL with appropriate service/time range and filters. The two workflows serve different goals; do not feed a Trace ID into a Prometheus label filter.

### 7.7. Keep Correlation Without Creating Metric Cardinality

Trace IDs help jump from logs to traces and back. Keep them in log fields/trace context or supported correlation mechanisms. Do not put trace IDs into Prometheus labels or Loki stream labels just for dashboard filtering convenience.

## 8. Limiting Groups and Data Returned to Grafana

### 8.1. Group Only by Dimensions Viewers Need

Example:

| Panel | Appropriate Grouping | Avoid |
| --- | --- | --- |
| Service overview | service | pod, request_id, user_id |
| Route health | route template | raw path, order_id |
| Instance diagnostics | pod/instance of one service | all services in cluster |
| Dependency overview | dependency/service | span_id, trace_id |
| Logs error count | service/level | each message as a group |
| Latency distribution | bucket + service or needed route | unrelated labels |

When drilldown is needed, create detail panels/links. Do not turn an overview dashboard into an inventory table of every telemetry object.

### 8.2. Top N Cuts Output Yet Must State Ranking Basis

A Top 10 routes panel can rank by error count, error rate, request rate, or p95. Each metric produces a different list:

- Top by error count: routes with the most absolute errors.
- Top by error ratio: routes with high error percentage, possibly low traffic.
- Top by request rate: highest-traffic routes.
- Top by p95: routes with high tail latency.

Panel titles should state the ranking metric and time window. Consider showing request volume alongside so a route with one request and one error is not mis-prioritized.

### 8.3. Do Not Group by Labels That Serve No Decision

A query returning 2,000 series may render, yet legends/tooltips become unusable and Grafana must process many data frames. Before grouping, ask:

- Does on-call need each individual value?
- Can we aggregate by service/route first?
- Can Table/Explore drilldown provide detail when needed?
- Is one panel mixing dimensions of vastly different cardinality?

### 8.4. Transformations Do Not Reduce Already-Executed Query Cost

Grafana transformations process data after the datasource returns results. For example:

- Filter data by values.
- Organize fields.
- Reduce.
- Join by field.
- Labels to fields.

They can cut displayed rows or improve table readability, yet if Prometheus/Loki already returned millions of samples, the backend has already paid most of that cost. Filter/aggregate in PromQL/LogQL/TraceQL first, using transformations for remaining presentation steps.

### 8.5. Split Panels by Granularity

A well-structured dashboard can separate:

1. Overview: service-level metrics and a few key statuses.
2. Endpoint detail: route-level rates/errors/latency.
3. Instance detail: pod/instance resource signals.
4. Logs/Traces: open Explore per incident.

On-call only runs detailed queries when needed. Panels can use variables to narrow service/route instead of always querying all services/pods.

### 8.6. Limit Result Size and Field Payloads

For Tables/Logs/Traces, avoid returning oversized fields or unneeded content. Cap row/log-line counts in the UI to match interaction needs, and use data links to open details. However, client-side display limits do not necessarily cap backend scans; query and datasource limits must still be checked.

## 9. Variables Must Not Accidentally Widen Query Scope

### 9.1. Query Variables Should Be Scoped by Parent Selectors

Example `service` variable fetching services for the selected environment:

```text
label_values(
  http_requests_total{environment="$environment"},
  service
)
```

This is an illustrative query variable format for Prometheus datasources. Exact syntax and Query type choices in the UI vary across Grafana versions. What matters is pulling the service list from the **selected environment**, rather than fetching all services across the entire system.

### 9.2. Chained Variables

Example:

```text
environment → cluster → namespace → service
```

Each child variable should depend on its parent to shrink option lists and keep panel queries from scanning too broadly. When production is selected, the service list should come only from the matching production/cluster/namespace.

Check variable refresh behavior:

- **On dashboard load:** refreshes options when opening the dashboard.
- **On time range change:** only needed when options truly depend on the time span.

Do not refresh variable queries on every time range change if the service list does not depend on time; that adds query overhead.

### 9.3. Multi-Value Requires an Appropriate Regex Matcher

If a variable allows multiple services, PromQL queries usually need a regex matcher:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="$environment",
    service=~"${service:regex}"
  }[$__rate_interval])
)
```

Do not use `service="$service"` when the variable expands into multiple values. With regex formatting, Grafana escapes values per variable format; still inspect the actual query after interpolation.

### 9.4. Include All Can Expand to All Data

A `service` variable with Include All and Custom all value `.*` can build a selector matching every service:

```promql
service=~"${service:regex}"
```

When All is selected, the selector can be vastly broader than a single service. Do not set All as default on dashboards with expensive queries if users normally inspect one service.

Options:

- Set a specific default service/namespace.
- Allow All only on overview dashboards with sensible limits.
- Split overview and drilldown dashboards.
- Restrict time range or group-by when All is selected.
- Add warnings in descriptions if All generates broad queries.

### 9.5. Do Not Overuse Catch-All Regex Variables

A variable allowing arbitrary regex input can make selectors unselective. If users enter `.*` or broad patterns, queries can fetch huge volumes. Use query variables with controlled options and limit free-form regexes on on-call dashboards unless needed.

### 9.6. Repeated Panels and Rows Multiply Query Count

A panel repeated across 20 services can generate 20 panel instances; if each runs 3 queries, one refresh can trigger roughly 60 query executions for that section (depending on Grafana handling/caching). Repeating across every pod/route quickly produces a heavy dashboard.

Repeat only over a small, meaningful set. For many values, use a Table/Top N or a filtered detail dashboard instead of repeating panels for everything.

### 9.7. Datasource Variables Must Not Unintentionally Alter Scope

A datasource variable allows switching Prometheus/Loki/Tempo or staging/production. When a user selects All or a different datasource, query semantics, labels, permissions, and latency can change. Set defaults and options to match dashboard intent; check datasource UIDs and access permissions rather than assuming all datasources are equivalent.

## 10. Configuring Panels and Dashboards to Reduce Query Overhead

### 10.1. Reduce Duplicate Panels and Queries

A 30-panel dashboard is not necessarily better than a 12-panel dashboard. You should:

- Remove panels that support no decision.
- Combine panels sharing the same query that differ only in presentation when sensible.
- Use recording rules for heavy, repeated calculations at the backend.
- Separate overview pages from deep-dive pages.
- Avoid repeating identical queries across multiple panels without reason.

Grafana may offer caching/deduplication in certain datasources/workflows, yet do not assume identical queries always execute only once. Check Query Inspector and backend load.

### 10.2. Align Refresh Interval with Data Cadence

If Prometheus scrapes every 30 seconds, refreshing the dashboard every second usually yields no newer data and only generates extra requests. Choose refresh based on:

- Scrape interval and recording rule interval.
- Log/trace ingestion latency.
- Actual realtime needs of on-call.
- Backend load and concurrent viewers.

A triage dashboard might refresh every 30 seconds; a trend reporting dashboard might refresh every few minutes or disable auto-refresh. These are examples; measure in your environment.

### 10.3. Panel Interval and Max Data Points

Set Min interval/Max data points to match:

- Panel width.
- Default time range.
- Spike granularity needed.
- Scrape interval and datasource resolution.

If step is much larger than scrape interval, data is downsampled at query level; short spikes may disappear. If step is too small over long ranges, point count and query time grow. Check both zoomed-out and zoomed-in views.

### 10.4. Match Query Type to Visualization

| Visualization | Typically Suitable Query | Goal |
| --- | --- | --- |
| Current Stat | Instant | Single value at evaluation time |
| Time series | Range | Series of points over time |
| Top services Table | Instant or appropriately aggregated range | Current/varying ranked list |
| Logs | Loki range query | Log lines in window |
| Traces search | Tempo query/TraceQL over range | Find matching traces |

Do not stick with a query type solely because it is the editor default. Check returned data volume and semantics.

### 10.5. Leave Transformations for Remaining Presentation

If you need to join RPS and p95 by service, it is better to query two sets already aggregated by the same `service` key. Do not fetch all instance series and then drop pods with a browser transformation if the query can aggregate at the datasource.

Transformations remain useful to:

- Rename fields and reorder columns.
- Reduce a series to a single value.
- Join two small results by key.
- Hide technical fields unneeded by viewers.

Maintain correct data frames, join keys, units, and null semantics. Transformations can produce wrong outputs or consume high memory if inputs are too large.

### 10.6. Query Caching When Appropriate

Some Grafana deployments/datasource plugins support query caching or have caching layers at reverse proxies/backends. Caching helps when multiple users run identical queries/time ranges and data does not shift constantly.

Note:

- Not every datasource or edition supports caching the same way.
- Realtime queries with data changing every few seconds may see few cache hits.
- Different time ranges/variables yield different cache keys.
- Long TTLs can cause dashboards to display stale data.
- Caching does not fix overly broad query scopes or high cardinality.

Check actual cache configuration and metrics before expecting caching to reduce load.

### 10.7. Recording Rules Do Not Replace Every Query

Recording rules are useful for frequent, repetitive calculations shared across dashboards/alerts. However, do not create recording rules for every ad hoc filter or label combination, because recording rules themselves increase series cardinality and storage.

Pick dimensions in recording rules around a stable contract, e.g., `environment`/`service`/route template if routes are bounded. Let uncommon filters or deep investigations run in dashboards/Explore when needed.

### 10.8. Repeated Panels, Collapsed Rows, and Lazy Workflows

Rows can be organized so on-call expands detail sections when needed. However, a collapsed UI does not always guarantee the backend skips running queries; query behavior depends on Grafana version, panel visibility, and refresh settings. Verify empirically before relying on collapsed rows as an optimization.

### 10.9. Limiting Concurrent Queries Protects Backends Yet Adds Wait Time

Grafana/datasources/backends may enforce concurrency limits, query timeouts, or queues. Limits set too low make panels wait; limits set too high risk overloading backends. This is an operational setting for owners/administrators to tune, not a substitute for good queries.

### 10.10. Separate Realtime Dashboards from Long-Term Analysis

A realtime dashboard should have:

- Short time range.
- Few panels/queries.
- Just-enough service/route grouping.
- Refresh matched to ingestion.
- Links to detail when needed.

A long-term capacity/SLO dashboard should have:

- Multi-day/week range.
- Aggregated queries/recording rules.
- Slow refresh.
- Minimal raw logs/traces.

Separating the two goals keeps on-call from paying long-range query costs every time they open the realtime view.

## 11. Measuring Queries with Grafana Query Inspector and Explore

### 11.1. What Does Query Inspector Reveal?

Open panel menu → Inspect/Query inspector (menu name depends on Grafana version) to view request and response details sent/received by the panel. Observable items include:

- Query after Grafana interpolates variables/macros.
- Datasource/query type and request parameters.
- From/To, interval/step, max data points.
- Response frames, series/rows, and execution timing reported by the datasource.
- Query errors, timeouts, or oversized responses.
- Request/response details and query statistics if supported by the datasource.

Not every plugin returns the same statistics. Query Inspector is the starting point to see **what Grafana actually sent**, not a replacement for backend profiling/monitoring.

### 11.2. Inspect Queries After Variable Interpolation

For example, a dashboard source has:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="$environment",
    service=~"${service:regex}"
  }[$__rate_interval])
)
```

When production/checkout is selected, the actual query must reflect those values and the rate interval macro must resolve to a valid range. If an `All` variable expands to a broad regex, the real query may be larger than expected.

Read the post-interpolation query to catch:

- Empty variable values.
- Equality matchers misused for multi-value variables.
- `All` regexes matching every service.
- Wrong datasource UID or query type.
- Overly wide or overly small time range/step.

### 11.3. Comparing in Explore

When a panel query is slow:

1. Copy the actual query from Inspector.
2. Open Explore with the exact same datasource.
3. Set the same time range and query mode.
4. Run the query and note duration/result size if available.
5. Change **one factor** (time range, selector, or grouping).
6. Compare results and confirm semantics did not shift unintentionally.

If the query is fast in Explore yet the dashboard stays slow, check panel transformations, concurrent panels, repeated rows, dashboard refresh, and browser rendering.

### 11.4. Separating Backend Queries from Frontend Rendering

A dashboard can be slow even when each backend query is fast because:

- Many queries run concurrently.
- Large responses travel over the network.
- Grafana processes transformations.
- The browser renders thousands of points/rows/series.
- Visualization plugins or tooltips/legends process large payloads.

If query duration is low while panel rendering lags, reduce groups/points and inspect transformations/rendering. If query duration is high, optimize selectors/time/aggregation at the datasource first.

### 11.5. Check Datasource-Specific Statistics

**Prometheus:** check query duration, samples/chunks if available, cardinality/TSDB status, and server load. Administrative metrics/query logs may require admin privileges.

**Loki:** check bytes/lines processed, streams/chunks, query range, and query stats if returned by your version. If selectors pick too many streams, optimize stream labels first.

**Tempo:** inspect traces/spans found, search duration, and TraceQL predicates; verify time range, index/search config, and ingestion/retention.

Do not directly compare backend metrics with different definitions. For example, Loki “lines processed” is not equivalent to Prometheus “samples scanned.”

### 11.6. Small Aggregation Output Does Not Mean Small Input

Query:

```promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
```

may return only a few service series, yet Prometheus still has to examine all source series matching the selector to compute the sum. If the selector matches millions of series, grouping down to one service does not erase initial reading cost.

Therefore, combine:

1. Selective selectors.
2. Keeping only needed dimensions.
3. Recording rules for repeated calculations.
4. Instrumentation changes when source cardinality is too high.

### 11.7. Do Not Draw Conclusions from a Single Run

Query caches, backend load, network, and ingestion vary across runs. Measure multiple times under identical conditions; report median and p95 if enough samples exist. Compare before/after with matching time range, variables, datasource, and roughly equivalent cache state.

## 12. Controlled Benchmarking and Optimization Workflow

### 12.1. Record Baseline

Select one dashboard and a representative time window. Record:

| Metric | Baseline |
| --- | --- |
| Dashboard load time | … |
| Slowest panel/query | … |
| Median query duration | … |
| p95 query duration (if measurable) | … |
| Total queries per refresh | … |
| Returned series/rows/points | … |
| Time range and step | … |
| Datasource/backend | … |
| Query errors/timeouts | … |
| Backend CPU/memory or query load | … |

If backend metrics are unavailable, record `NOT_AVAILABLE` rather than guessing.

### 12.2. Change One Factor Group per Round

A test sequence:

1. Narrow time range from 30 days to 1 hour if the goal is triage.
2. Adjust step/max data points appropriately.
3. Add environment/service selectors.
4. Reduce group-by from service/route/pod/status to needed service or route.
5. Switch Top N to a query with clear ranking.
6. Order Loki parsing/filters properly.
7. Scope TraceQL by service/status/duration/time.
8. Reduce refresh, panel count, and duplicate queries.

After each step, re-measure and compare data accuracy.

### 12.3. Verify Accuracy Before Accepting Faster Results

For instance, the prior query grouped by service/route/status. The new query groups only by service. Service totals may be accurate, yet on-call can no longer see which specific route is failing. That is not a successful optimization if the panel must support route-level decisions.

Cross-check:

- Total request rate before/after.
- Error counts/ratio over the same event population.
- Histogram quantiles retaining proper buckets.
- Time range and units.
- No data/zero behavior.
- Are high-impact routes/services still visible?

### 12.4. Fair Comparisons

When benchmarking:

- Keep datasource, time range, and variable selections constant.
- Keep query mode/step/max data points constant.
- Measure multiple times and note cache state if known.
- Avoid comparing a warm-cache run against a cold-cache run.
- Record backend load and measurement timestamps.
- Use the same dashboard/plugin version when possible.

Do not claim a 10× speedup based on a single run.

### 12.5. Set Performance Targets

Each dashboard can set internal targets:

- Target load time.
- p95 query duration.
- Maximum overview panels/queries.
- Returned series/rows cap.
- Minimum refresh interval.
- Backend resource or timeout thresholds.

Numbers must reflect infrastructure and criticality. There is no universal millisecond/series threshold fitting every Grafana deployment.

### 12.6. Post-Deployment Monitoring

After optimization:

1. Monitor dashboard loads and query errors.
2. Watch Prometheus/Loki/Tempo resource usage.
3. Check concurrent viewer counts and refresh traffic.
4. Gather on-call feedback: is any necessary detail missing?
5. Re-review when instrumentation adds new labels or services.

Query optimization is not one-and-done; metric schemas and system scale evolve over time.

## 13. Common Mistakes When Narrowing Time, Labels, and Groups

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Dashboard slow even though each panel shows one series | Aggregation output is small yet selector still scans many source series | Narrow labels/time range, check query stats and cardinality |
| Short spikes vanish after raising step | Resolution too coarse | Reduce step/Max data points appropriately and check time window |
| `rate()` returns No data | Range vector too short or missing samples | Check scrape interval and `$__rate_interval` |
| `All` service query slow | Include All expands selector | Specific default service, limit time/grouping, or split dashboard |
| Regex `.*` does not reduce query cost | Matcher hits nearly every value | Use equality or selective regex |
| Top N routes shift continuously | Ranking re-evaluated at every step | Specify top-by/time window; consider Instant for snapshots |
| Per-service error ratio skewed | Numerator/denominator have different grouping or event population | Use identical grouping keys and population |
| p95 drops abnormally after aggregation | Dropped `le` label or mis-aggregated histogram | Keep `le` until `histogram_quantile()` |
| Summing counters before `rate` yields odd results | Loses per-series counter reset detection | Apply `rate()` first, then sum |
| Table still heavy after hiding many columns | Backend already returned too many rows | Filter/group in PromQL/LogQL first |
| Loki query reads many chunks | Overly broad stream selector | Pick stable indexed labels, bound time |
| Loki parser slow | Parsing many lines before string filter | Place line filter before parser when semantics match |
| Loki has millions of streams | High-cardinality stream labels | Move identifiers to structured metadata/log fields per schema |
| TraceQL returns too many traces | Wide time range or missing service filter | Bound time/resource attributes/status/duration |
| No traces found yet logs exist | Sampling, ingestion delay, retention, or wrong Trace ID | Check Tempo datasource/tenant and sampling |
| Repeated panels multiply excessively | Variable contains many services/pods/routes | Limit selection, use Table/Top N/drilldown |
| Frequent refresh yields no fresh data | Refresh faster than scrape/ingestion | Align with data cadence |
| Fast in Query Inspector yet dashboard slow | Many panels, transformations, or browser rendering | Check panel concurrency, response size, and rendering |
| Recording rules inflate storage | Generating too many label combinations | Cut dimensions; record only shared calculations |
| Short time range yet query remains slow | High cardinality/regex/expensive expression | Inspect selector, parser, grouping, and query stats |
| Dashboard fast yet numbers missing | Optimization dropped needed route/status/region | Restore dimensions per question and verify semantics |
| No data treated as zero | Null/empty replaced by 0 | Preserve No data state and check telemetry |

### 13.1. Diagnostic Order

1. Identify the slowest query/panel.
2. Check time range, step, and query mode.
3. Inspect the post-interpolation query.
4. Count series/groups and check label cardinality.
5. Check grouping and order of operations.
6. For Loki, inspect stream selector/line filters/parsers.
7. For Tempo, inspect service scope/time range/index/search.
8. Evaluate panel count, repeats, refresh, and transformations.
9. Compare backend duration against frontend/render time.
10. Change one factor and re-benchmark.

## 14. Hands-On Lab: Optimizing the Checkout Dashboard at the Source

### 14.1. Objectives and Prerequisites

Optimize a lab dashboard for the checkout service, from Prometheus metrics to Loki logs and Tempo traces if those datasources are available. Objectives:

- Overview dashboard uses a short time range and sensible refresh.
- PromQL selects only the target environment/service and groups by needed dimensions.
- No request/trace/user IDs in metric labels or Loki stream labels.
- Top N routes limits output with a clear ranking metric.
- LogQL uses stream selectors and line filters before parsing where appropriate.
- TraceQL includes proper service/time/status/duration filters.
- Variables do not accidentally widen queries via All or multi-value.
- Query Inspector provides before/after evidence.
- Metrics and semantics remain accurate after optimization.

Prerequisites:

- Lab Grafana with dashboard edit permissions.
- Prometheus datasource with sample request counter/histogram metrics, or provided test data.
- Loki/Tempo are optional; if unavailable, mark `NOT_VERIFIED`.
- Access to Query Inspector and Explore; backend statistics may require administrator privileges.
- Do not run heavy load benchmarks on production or alter real instrumentation without approval.

### 14.2. Hypothetical Baseline Scenario

Assume the dashboard has:

| Property | Before Optimization |
| --- | --- |
| Panels | 24 |
| Queries per refresh | 38 |
| Default time range | Last 30 days |
| Refresh | 10 seconds |
| PromQL output | service + route + pod + status |
| Loki selector | `{}` |
| Tempo search | no service filter |
| Service variable | Include All by default |
| Repeated panels | repeated across all pods |

These figures are a lab scenario, not representative of a real Grafana deployment.

### Part A — Measure Baseline

1. Record Grafana version, dashboard UID, folder, and datasource UIDs.
2. Pick a baseline time range and note timezone explicitly.
3. Record dashboard refresh interval.
4. Count panels and queries in the dashboard.
5. Pick the 3 slowest panels; record query duration/result size from Inspector if available.
6. Record actual PromQL queries after variable/macro interpolation.
7. Record returned series/rows/points if Inspector supports it.
8. Record Loki/Tempo query scope and response time if available.

### Part B — Narrow Time and Resolution

9. Identify which panels serve realtime triage and which serve long-term trends.
10. Set a 1-hour default time range for the lab triage dashboard.
11. Keep a separate panel or separate dashboard for longer SLO/capacity windows if needed.
12. Choose query step/Max data points based on panel width and needed spikes.
13. Verify Min interval is no smaller than appropriate for the scrape interval.
14. Replace counter range vectors with `$__rate_interval` where compatible with the datasource.
15. Confirm Instant query type for Stat snapshots and Range for Time series.
16. Record `from`/`to`, step, and new results in the benchmark sheet.

### Part C — Narrow PromQL and Group Count

17. Check real metric names and label schema in Explore.
18. Add selective environment/service selectors.
19. Remove labels from dashboard queries that do not serve the question.
20. Switch aggregation to `sum by(service)` for overview panels where appropriate.
21. Keep `rate()` before summing counter series.
22. For histograms, keep the `le` label until calling `histogram_quantile()`.
23. Create Top 10 routes using the chosen ranking metric; state count/rate/ratio clearly.
24. Compare group counts and verify critical routes still appear.

### Part D — Reduce Cardinality and Optimize Loki/Tempo

25. List labels with dynamic values such as `request_id`, `trace_id`, `user_id`, raw path.
26. Note which labels are metric labels, Loki stream labels, or trace attributes.
27. Propose route templates instead of raw paths for metrics.
28. For Loki, replace `{}` with an appropriate service/environment stream selector.
29. Add a string line filter before parsers when semantics hold.
30. Parse JSON only if fields like `level`/`status` are needed.
31. Verify TraceQL includes the service resource attribute and incident time range.
32. If using TraceQL search, add appropriate status/duration thresholds; confirm No traces is not confused with No traffic.

### Part E — Optimize Variables, Panels, and Refresh

33. Scope `service` variable options by `environment`/`cluster`.
34. Verify multi-value uses the proper matcher/formatter.
35. Check whether Include All creates a broad regex; set an appropriate default selection.
36. Reduce repeated panels by pod/route; switch to Table/Top N when appropriate.
37. Lower refresh interval based on scrape/ingestion cadence and on-call goals.
38. Review transformations; move filters/aggregations to the datasource where possible.

### Part F — Re-Measure and Hand Off

39. Open Query Inspector, record actual queries and post-optimization timings.
40. Re-run with identical time range, variables, and datasource to compare.
4. Compare query duration, series/rows/points, and backend load if available.
42. Cross-check RPS/error ratio/p95 and verify no required dimensions were lost.
43. Check No data/zero, Explore links, logs/traces, and All/multi-value.
44. Complete the results sheet, clearly stating PASS/FAIL/NOT_VERIFIED and proposing next changes.

### 14.3. Results Sheet

| Item | Before | After | Result |
| --- | --- | --- | --- |
| Dashboard load time | … | … | PASS / FAIL |
| Panels / queries | … | … | PASS / FAIL |
| Time range / step | … | … | PASS / FAIL |
| Slowest query | … | … | … |
| PromQL selectors/grouping | … | … | PASS / FAIL |
| PromQL output series | … | … | PASS / FAIL |
| Histogram/SLI correctness | … | … | PASS / FAIL |
| Loki streams/lines processed | … | … | PASS / FAIL / NOT_VERIFIED |
| Tempo search scope | … | … | PASS / FAIL / NOT_VERIFIED |
| Variable All/multi-value | … | … | PASS / FAIL |
| Refresh interval | … | … | PASS / FAIL |
| Backend CPU/memory/query load | … | … | PASS / FAIL / NOT_AVAILABLE |
| Query errors/timeouts | … | … | PASS / FAIL |
| No data vs zero behavior | … | … | PASS / FAIL |
| Dashboard data correctness | … | … | PASS / FAIL |
| Conclusion | … | … | PASS / FAIL / NOT_VERIFIED |

**Pass Criterion:** the dashboard reduces query scope and group count at the source per operational questions, provides before/after Inspector evidence, and preserves event population, histogram semantics, investigable routes, and No data/zero states. If lacking privileges or datasources to measure the backend, record `NOT_VERIFIED` instead of claiming reduced Prometheus/Loki/Tempo load.

## 15. Self-Assessment Questions

**1. Why does narrowing the time range usually speed up queries?**  
Because the backend evaluates data over a shorter window, typically reducing the samples/chunks/spans it must examine.

**2. What are the pros and cons of a small query step?**  
It preserves high resolution and catches brief spikes, yet increases evaluation points, response size, and query cost.

**3. How does `$__interval` differ from `$__rate_interval`?**  
`$__interval` is typically a step/resolution based on panel/time range; `$__rate_interval` is designed for counter rate range vectors and accounts for scrape interval.

**4. Why use an equality matcher when the exact service is known?**  
It pins down one specific value; broad regexes like `.*` do not narrow the selected series set.

**5. Why is the metric name selector important?**  
It restricts the query to the required metric family instead of selecting many metric families via a generic selector.

**6. Why does `sum by(service)` not automatically reduce cardinality in Prometheus storage?**  
It reduces **query output** series, while source series remain in TSDB; reducing storage cardinality requires fixing instrumentation/labels or pipelines.

**7. Why must counters have `rate()` applied before `sum`?**  
So Prometheus detects resets per individual counter series before aggregating.

**8. Why must `le` be preserved when computing histogram quantiles?**  
`le` represents bucket boundaries; dropping it before `histogram_quantile()` destroys the histogram structure needed for calculation.

**9. Does Top N prevent the backend from examining input data?**  
No. It limits returned results at each evaluation step, while the backend must still evaluate qualifying data to find the top entries.

**10. Why is `sum by(service)` usually better for overview dashboards than grouping by pod?**  
Overviews need service health; grouping by pod creates far more series and belongs on drilldown pages.

**11. Why should `request_id` or `trace_id` not be placed in Prometheus labels?**  
They have near-per-request cardinality, potentially creating enormous numbers of time series.

**12. What characteristics should Loki stream labels have?**  
Stable, bounded value counts, useful for selecting streams; avoid dynamic/high-cardinality IDs.

**13. Why might a line filter run before a JSON parser in LogQL?**  
It can discard many log lines before the parser processes them; however, filter semantics must remain accurate.

**14. Why should TraceQL include service/time filters?**  
To bound trace searches by service and incident window, cutting irrelevant results.

**15. Does finding no traces mean the service had no requests?**  
No. It could be sampling, ingestion delay, retention, tenant, or wrong attributes/query.

**16. Why can Include All slow down a dashboard?**  
It can widen selectors to all services/streams, increasing data and groups to process.

**17. What risk comes with repeating panels across 100 pods?**  
It multiplies panels and queries, raising backend and browser load; use Table/Top N/drilldown instead.

**18. Can Grafana transformations replace PromQL/LogQL filtering?**  
No. Transformations run after the datasource returns data; filtering and aggregating at the datasource reduces cost earlier.

**19. When are recording rules useful?**  
When an expensive/repeated calculation is shared across many dashboards/alerts with stable dimensions; they also consume compute/storage and must be governed.

**20. What must be verified before concluding a dashboard is optimized?**  
Compare equal time ranges/variables/datasources, query durations, and result counts; confirm metric/SLI semantics, ensure no needed data is lost, and inspect backend load if available.

## 16. References and Version Caveats

Official sources for detailed lookup:

1. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, label matchers, instant/range queries.
2. [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `histogram_quantile`, `count_over_time`, and PromQL functions.
3. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing frequently used query expressions.
4. [Prometheus — TSDB status API](https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-stats): inspecting TSDB statistics when authorized.
5. [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): query type, interval, and Prometheus datasource settings.
6. [Grafana — Query inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): inspecting query requests/responses and panel data.
7. [Grafana — Variables](https://grafana.com/docs/grafana/latest/dashboards/variables/): query variables, multi-value, All, and chained variables.
8. [Grafana Loki — Log queries](https://grafana.com/docs/loki/latest/query/): stream selectors, line filters, parsers, and LogQL.
9. [Grafana Loki — Cardinality](https://grafana.com/docs/loki/latest/get-started/labels/cardinality/): designing labels and avoiding high cardinality.
10. [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/): resource/span selectors, duration, and trace search.
11. [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/): transformations and data frame processing.
12. [Grafana — Query caching](https://grafana.com/docs/grafana/latest/administration/data-source-management/#query-and-resource-caching): caching and datasource/deployment-dependent limits.

**Version Caveats:** menu names for Query Inspector, Query options, variable query types, datasource query statistics, Loki structured metadata, Tempo search/indexing, and query caching may differ by Grafana/datasource version, edition, and backend configuration. Read documentation for your running version; do not assume every plugin exposes identical metrics or caching behavior. Metric names, labels, UIDs, thresholds, and numbers in this lesson are illustrative examples; verify actual instrumentation/schema and SLOs in your environment before deploying.

## Key Takeaways

**Dashboard performance optimization starts at the query source.** Pick the right time range and step; use selective label selectors; aggregate to the right group count; preserve counter and histogram semantics; avoid high cardinality from request/user/trace IDs. For Loki, bound stream labels and filter early before parsing where appropriate; for Tempo, narrow time/service/status/duration. Grafana variables, All, and repeated panels can expand scope or multiply query counts. Transformations improve presentation but do not replace datasource-side filtering. Use Query Inspector/Explore to measure real queries, benchmark under matching conditions, and verify SLI/No data before accepting faster results. **A dashboard is truly optimized only when it queries less data while still answering the operational question accurately.**
