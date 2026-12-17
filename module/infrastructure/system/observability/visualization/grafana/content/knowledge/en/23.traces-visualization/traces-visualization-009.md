# Using TraceQL Metrics to Visualize Aggregated Results from Traces

## 1. Lesson Objectives

In the **Trace Visualization** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, Grafana connects to Tempo to query distributed traces, read spans, and analyze relationships across services. An individual trace reveals the path of a single request; when you need to see **trends across an entire group of spans**, you can use **TraceQL metrics** to aggregate trace data directly into time-series metrics.

TraceQL metrics extends TraceQL queries with aggregation functions such as `rate()`, `count_over_time()`, `avg_over_time()`, `quantile_over_time()`, and `histogram_over_time()`. This allows operators to answer:

- On which service is the rate of failing server spans rising?
- Which endpoint had high p95 duration over the past 30 minutes?
- Which downstream services receive the most calls from an endpoint?
- How did the duration distribution shift after a deploy?
- Which attributes distinguish an anomalous group of spans from the baseline?

After this lesson, learners can:

1. Explain how TraceQL metrics differs from TraceQL trace search and PromQL.
2. Define accurate span selection before applying metrics functions.
3. Use rate, count, sum, min, max, average, quantile, histogram, and compare functions.
4. Group results using `by()` on resource/span attributes and limit series with `topk`/`bottomk`.
5. Compute error ratios or derived metrics with arithmetic operations, keeping numerator/denominator on the same population.
6. Distinguish range queries, instant queries, and `step`; choose appropriate time ranges and granularity.
7. Visualize results in Grafana Explore/dashboards using Time series, Stat, Table, or Heatmap where appropriate.
8. Understand query time limits, processing cost, sampling, exemplars, and when metrics-generator/Prometheus is needed.
9. Verify a metric spike by opening specific traces rather than treating aggregated series as complete proof of root cause.

> **Scope:** Resource attribute names, span attributes, and data in queries are examples. Queries only return results if applications are instrumented, traces are shipped, and Tempo stores spans with matching attributes. Syntax and limits depend on Tempo/Grafana versions; cross-check docs for your deployed version.

## 2. What Is TraceQL Metrics?

**TraceQL** is Tempo's trace query language. A typical TraceQL query selects spans/traces matching conditions such as service, status, duration, or parent/child relationships. **TraceQL metrics** takes that selection and applies aggregation functions to return metrics, usually Prometheus-like time series.

TraceQL search example:

~~~traceql
{ resource.service.name = "checkout" && span:status = error }
~~~

The query above finds error spans belonging to the checkout service. It returns matching traces/spans for investigation.

Adding a metrics function:

~~~traceql
{ resource.service.name = "checkout" && span:status = error } | rate()
~~~

This query calculates the **number of matching spans per second** over time. The output is a metric series for visualizing error trends.

### 2.1. Processing Model

~~~mermaid
flowchart TD
    A[Trace data in Tempo] --> B[TraceQL span selection]
    B --> C[Metrics function]
    C --> D[Grouping / by attributes]
    D --> E[Time range + step]
    E --> F[Metric time series]
    F --> G[Grafana Time series / Stat / Table / Heatmap]
    G --> H[Exemplar or trace drilldown]
~~~

Metrics functions do not create a new permanent metric in Prometheus. Tempo computes them on trace data when the query runs; Grafana receives aggregated results for display.

### 2.2. Which Questions Does TraceQL Metrics Fit?

| Question | How Can TraceQL Metrics Help? |
|---|---|
| When did error spans increase? | Compute rate/count over time, grouped by service or route |
| Which endpoint has high p95? | Compute duration quantiles by route |
| Which downstream service receives the most calls? | Count/rate spans by service and span kind |
| How is duration distributed? | Build histograms over time or by group |
| How does an error group differ from baseline? | Use `compare()` to contrast selection with baseline |
| Which trace represents a spike? | Use exemplars when configured and supported |

TraceQL metrics is particularly useful when questions emerge from a trace dataset and require ad hoc aggregation on attributes already stored in spans without pre-defining separate metrics for each one.

## 3. Distinguishing TraceQL Metrics, TraceQL Search, and Metrics-Generator

Tempo offers two main paths for generating metrics from trace data: **TraceQL metrics** and **metrics-generator**. They address different needs.

| Criterion | TraceQL Trace Search | TraceQL Metrics | Tempo Metrics-Generator |
|---|---|---|---|
| Goal | Find specific spans/traces | Aggregate spans into metrics at query time | Generate metrics continuously during span ingestion |
| Output | List of traces/spans and details | Time series or aggregated results | Metrics written to a Prometheus-compatible TSDB |
| Language | TraceQL | TraceQL + metrics functions | PromQL when querying TSDB |
| Pre-define metrics? | No | No | Configure processors/dimensions |
| Separate metric store | Not needed for trace search | No separate TSDB needed for TraceQL metrics | Yes, e.g., Prometheus/Mimir |
| Best suited for | RCA of one trace, finding specific errors | Ad hoc analysis, grouping spans, rapid investigation | Long-term dashboards, alerting, and metric retention |
| Notable limits | Depends on trace retention/search limits | Default max 24 hours per Tempo configuration | Depends on configuration, cardinality, and TSDB retention |

### 3.1. TraceQL Metrics Differs from PromQL

PromQL typically computes over time series scraped/written into a Prometheus-compatible backend. TraceQL metrics computes over **spans in Tempo**. Syntax shares similarities, yet the two languages are not drop-in replacements for each other:

- TraceQL selects spans by resource/span attributes and can use relationships between spans.
- TraceQL metrics applies aggregation functions directly onto the matched span set.
- PromQL operates on stored metric series with its own ecosystem of functions, recording rules, and alerting.
- A span does not necessarily correspond to one request; one trace can hold many spans.

### 3.2. When to Use Metrics-Generator?

Choose metrics-generator and Prometheus/Mimir when you need:

- Continuous metrics for long-term operational dashboards.
- Alerting and recording rules on stored metrics.
- Analysis over time ranges longer than TraceQL metrics limits.
- Metric retention aligned with TSDB retention and cost.
- Span metrics/service graph metrics across predefined dimensions.

TraceQL metrics better fits **flexible investigation for emerging questions**. You don't need to pre-create a metric family for every span attribute you want to analyze experimentally.

## 4. Prerequisites and Configuration

To run TraceQL metrics in Grafana:

1. Tempo must support and have TraceQL metrics enabled.
2. Grafana must have a Tempo data source pointing to the right Tempo backend.
3. Use Grafana Cloud or a supported Grafana version; current documentation cites Grafana 10.4 or later.
4. Trace data must contain the spans and attributes required by queries.
5. Users must have permission to query the right tenant/data source.

In Grafana, you do not need to create an extra Prometheus data source for TraceQL metrics. Queries run through the **Tempo data source**. To retain results long-term or alert on them, export metrics via metrics-generator to a Prometheus-compatible backend.

### 4.1. Checking the Tempo Data Source

1. Open **Connections → Data sources** or the Data sources page per your version's UI.
2. Select the Tempo data source.
3. Confirm URL/backend, authentication, and tenant headers match the environment.
4. Use **Save & test** if available.
5. Open **Explore** and select the right Tempo data source.
6. Run a simple trace search before trying metrics.

If TraceQL search finds no data, inspect data source, tenant, time range, and ingestion first. TraceQL metrics cannot aggregate spans that are not yet in Tempo.

### 4.2. Backend Tempo Configuration

Tempo's metrics configuration block sits under query frontend. Notable parameters include:

| Parameter | Meaning |
|---|---|
| `query_frontend.metrics.max_duration` | Maximum time range for metrics queries; current documentation cites a 24-hour default |
| `query_frontend.metrics.query_backend_after` | Threshold splitting queries between live-store and backend/object storage |
| `query_frontend.metrics.concurrent_jobs` | Number of metrics jobs that can run concurrently |
| `query_frontend.metrics.target_bytes_per_job` | Target data volume processed per job |
| `query_frontend.metrics.max_exemplars` | Maximum exemplars returned for metrics queries when configured |

Do not copy tuning values from another deployment. Configuration must be based on trace volume, backend storage, concurrency, timeouts, and actual resources.

### 4.3. Timeouts and Cost

TraceQL metrics can read and aggregate many spans; broad queries can run long. When tuning timeouts, inspect all layers:

- Reverse proxy/load balancer in front of Grafana.
- Grafana Tempo data source/proxy timeout.
- Tempo query timeout and HTTP read/write timeouts.
- Query frontend queue/concurrency and object storage load.

Increasing timeouts does not make queries more efficient. Narrow span selectors, time range, grouping dimensions, and step before raising timeouts.

## 5. Selecting the Right Spans Before Aggregating

Metric results are only meaningful if the input span set matches the question.

### 5.1. Resource Attributes and Span Attributes

In TraceQL:

- **Resource attributes** describe the span emitter or service/process, e.g., `resource.service.name`, `resource.deployment.environment`.
- **Span attributes** describe a specific operation, e.g., `span.http.route`, `span.http.status_code`, `span.http.target`.
- **Span fields** can include name, duration, status, kind, and standardized properties.

Example selecting spans from checkout production:

~~~traceql
{
  resource.service.name = "checkout"
  && resource.deployment.environment = "production"
}
~~~

Attribute names depend on instrumentation/semantic conventions. If data uses `deployment.environment` or another name, verify against trace details and actual schema.

### 5.2. Selecting Errors

~~~traceql
{
  resource.service.name = "checkout"
  && span:status = error
}
~~~

This selects spans with status error belonging to checkout. It is not necessarily the count of failed HTTP requests:

- One request may emit multiple failing spans.
- One trace may fail on both client span and server span.
- Retries may create multiple child spans.
- Sampling may prevent the span set from representing all traffic.

To treat results as request error rate, pick the span kind representing requests (typically server spans) and clearly define the population.

### 5.3. Selecting Server Spans to Approximate Request Rate

Illustrative example:

~~~traceql
{
  resource.service.name = "checkout"
  && span:kind = server
}
~~~

Only use this condition if spans are instrumented with appropriate span kinds and each server span represents one request per application convention. For RPC, messaging, or background jobs, the event definition to count may differ.

### 5.4. Selecting Endpoints via Route Templates

~~~traceql
{
  resource.service.name = "checkout"
  && span.http.route = "/checkout"
}
~~~

Prefer route templates or stable operation names. Using full URLs containing dynamic IDs can cause grouping to produce excessive series that are hard to interpret.

## 6. TraceQL Metrics Functions

TraceQL metrics currently supports the following primary aggregation functions. Functions are appended after a TraceQL query following the pipeline symbol `|`.

| Function | Result | Appropriate Question |
|---|---|---|
| `rate()` | Matching spans per second | Is span rate increasing/decreasing? |
| `count_over_time()` | Matching spans per interval | How many spans occurred in each time step? |
| `sum_over_time(attribute)` | Sum of numeric attribute values in interval | Total response bytes or custom numeric attribute? |
| `min_over_time(attribute)` | Minimum value in interval | Minimum duration? |
| `max_over_time(attribute)` | Maximum value in interval | Maximum duration? |
| `avg_over_time(attribute)` | Average value in interval | Average span duration? |
| `quantile_over_time(attribute, q...)` | Quantiles of attribute in interval | p50/p90/p99 duration? |
| `histogram_over_time(attribute)` | Value distribution across buckets in interval | Duration distribution? |
| `compare(selection)` | Compares selection group against baseline | Which attributes differ between error spans and normal spans? |

Additionally, you can use `by(...)` to group by attributes, `topk(k)`/`bottomk(k)` to cap series counts, comparison operators to filter metric points by threshold, and arithmetic operators to compute derived metrics.

### 6.1. Rate — Spans per Second

~~~traceql
{ resource.service.name = "checkout" } | rate()
~~~

The result is matching spans per second. If the query selects the exact server span representing a request, it can approximate request rate; if it selects all spans, the result is **span rate**, not request rate.

### 6.2. Count Over Time — Spans per Interval

~~~traceql
{ resource.service.name = "checkout" } | count_over_time()
~~~

This function counts matching spans within each interval determined by `step`. Do not confuse it with total spans in the entire trace store or total system requests.

### 6.3. Sum, Min, Max, and Average

Example summing response size:

~~~traceql
{ resource.service.name = "checkout" }
| sum_over_time(span.http.response.size)
~~~

Example average duration by status code:

~~~traceql
{ span:name = "GET /:endpoint" }
| avg_over_time(span:duration) by (span.http.status_code)
~~~

These functions require the chosen attribute to have numeric values and exist on matching spans. Spans missing the attribute may not contribute to the aggregation; do not assume missing values default to 0.

### 6.4. Quantile — p50, p90, p95, and p99

~~~traceql
{ span:name = "GET /:endpoint" }
| quantile_over_time(span:duration, .99, .95, .50)
~~~

The example computes p99, p95, and p50 of duration for matching spans in each interval. You can group by route or service:

~~~traceql
{ resource.service.name = "checkout" && span:kind = server }
| quantile_over_time(span:duration, .95) by (span.http.route)
~~~

Quantiles describe percentiles of the **selected span set**, not automatically end-user request percentiles. Pick the right span population and understand sampling before using as an SLI.

### 6.5. Histogram Over Time — Duration Distribution

~~~traceql
{ resource.service.name = "checkout" && span:kind = server }
| histogram_over_time(span:duration) by (span.http.route)
~~~

Histograms observe span duration distributions per interval and by route. They help when a single quantile cannot reveal distribution tails or shape shifts.

### 6.6. Compare — Selection vs. Baseline

~~~traceql
{
  resource.service.name = "checkout"
  && span.http.route = "/checkout"
}
| compare({ span:status = error })
~~~

`compare()` splits spans into **selection** (matching the passed filter) and **baseline** (remaining spans in the input set), then returns attributes for comparison. Use it to discover which attributes distinguish error spans from normal ones.

`compare()` is usually run as an **instant query** to receive a single result at the end of the time range; range queries can generate very large payloads. The function accepts optional parameters such as top N and selection window. Do not treat compare output as causal proof; it is a descriptive difference between two span groups.

## 7. Grouping with by()

Without `by()`, metrics functions typically aggregate all matching spans into one shared series/result. Add `by()` to split results across one or more span/resource attributes.

### 7.1. Grouping by Service

~~~traceql
{} | rate() by (resource.service.name)
~~~

Each service gets its own series. Use when identifying which service emits the most spans or shows abnormal growth.

### 7.2. Grouping by Route

~~~traceql
{
  resource.service.name = "checkout"
  && span:kind = server
}
| rate() by (span.http.route)
~~~

Results show server span rate by route. If routes are unnormalized, many series can appear for dynamic URLs; normalize instrumentation before grouping.

### 7.3. Grouping by Status

~~~traceql
{ span:name = "GET /:endpoint" }
| count_over_time() by (span.http.status_code)
~~~

This example shows span counts by HTTP status code per interval. To restrict to error spans, filter `span:status = error` before grouping; status code and span status are separate concepts.

### 7.4. Multiple Dimensions Increase Series Count

Grouping simultaneously by service, route, region, version, and status can generate huge numbers of series. Each value combination creates a distinct group; high cardinality makes results hard to read, slows queries, and inflates payloads.

Add dimensions only when answering a specific question. Prefer service/route/status; avoid grouping by request ID, trace ID, user ID, or raw URL.

## 8. Top K, Bottom K, and Threshold Filters

### 8.1. Top K

~~~traceql
{} | rate() by (resource.service.name) | topk(10)
~~~

Retains only the 10 series with the highest metric values. This simplifies dashboards with many services. Verify metric units and meaning before interpreting "top."

### 8.2. Bottom K

~~~traceql
{} | rate() by (resource.service.name) | bottomk(5)
~~~

Retains series with the lowest values. Bottom K is only useful when low values matter for the question; services with zero traffic may be absent due to having no spans rather than performing well.

### 8.3. Comparison Operators

~~~traceql
{} | rate() by (resource.service.name) > 10
~~~

Retains only data points with rates greater than 10 spans/second. Points failing the condition are excluded; if all points in a series are dropped, the series may vanish.

You can compare against duration:

~~~traceql
{ resource.service.name = "checkout" }
| max_over_time(span:duration) > 1s
~~~

Thresholds must match the attribute's unit; `span:duration` is a duration so values like `500ms` or `1s` work. Do not compare durations against unitless numbers that invite confusion.

## 9. Computing Error Ratio with TraceQL Metrics

A common application is computing the ratio of failing spans to total spans within the same population.

~~~traceql
100 * ({ span:status = error } | rate()) / ({} | rate())
~~~

This pattern calculates the percentage **error span rate / all span rate**. To interpret it as request error ratio, select the same span kind representing requests in both numerator and denominator—e.g., server spans when instrumentation guarantees one server span per request:

~~~traceql
100 *
(
  { span:kind = server && span:status = error } | rate()
)
/
(
  { span:kind = server } | rate()
)
~~~

### 9.1. Keep the Same Population and Grouping

If the numerator filters server spans while the denominator includes all span kinds, the ratio no longer measures the error ratio of a single population. Similarly, if the numerator groups by service while the denominator omits grouping or groups by another dimension, verify the arithmetic aligns series as intended.

Example grouping both by service:

~~~traceql
100 *
(
  { span:kind = server && span:status = error }
  | rate() by (resource.service.name)
)
/
(
  { span:kind = server }
  | rate() by (resource.service.name)
)
~~~

### 9.2. Check Meaning Before Naming Panels

Do not name a panel **HTTP request error rate** for a query counting all error spans if one request can create multiple spans. If unsure of instrumentation, use a more accurate title like **Error span rate**.

When sampling, missing spans, or retries exist, trace-derived ratios can differ from metrics built from application counters. Document the source and population in the panel description.

## 10. Step, Time Range, and Query Type

TraceQL metrics returns results over time. Granularity and time window directly affect point counts, cost, and interpretation.

### 10.1. What Is Step?

`step` is the spacing between data points in a range query. For example:

- `step=15s`: one point every 15 seconds.
- `step=1m`: one point every minute.
- `step=5m`: one point every 5 minutes.

If unspecified, Tempo/Grafana may pick a dynamic step based on start/end and query settings. In Grafana Explore, open **Metrics options** to inspect or adjust Step when supported by the UI.

Smaller steps reveal rapid fluctuations while increasing point counts and query work. Larger steps smooth trends yet can mask short spikes.

### 10.2. Range Queries

Range queries return a series across the entire selected time range. Example:

~~~traceql
{ resource.service.name = "checkout" } | rate()
~~~

Choosing 30 minutes with a 1-minute step yields rate points per interval across that window. This suits **Time series** or trend panels.

### 10.3. Instant Queries

Instant queries return a single result at the end of the selected time range, fitting certain functions/comparisons or current Stat panels. `compare()` is usually recommended as instant because range output can grow large and exceed payload limits.

Do not confuse an instant query with a single trace search. It is still a metrics result evaluated at the end of the query window.

### 10.4. Time Range Limits

Under Tempo's current default configuration, metrics queries have a **24-hour maximum time range** via `query_frontend.metrics.max_duration`. This limit differs from TraceQL trace search, which by default can reach up to 168 hours (7 days).

If a dashboard needs 7 days, 30 days, or longer history, do not simply widen the panel time range assuming Tempo will accept it. Consider metrics-generator writing metrics to Prometheus/Mimir/TSDB for PromQL querying and appropriate retention.

## 11. Sampling, Exemplars, and Reliability

### 11.1. Trace Sampling Affects Results

TraceQL metrics aggregates spans stored in Tempo. If the system retains only a sample of traces, counts/rates/quantiles from stored data may not equal actual traffic. Head/tail or priority-based sampling policies can also skew the population.

Before using a metric as an SLI:

- Identify the sampling policy and retention rate.
- Check which spans are dropped.
- Compare against independent request counters/metrics if available.
- Document explicitly whether metrics reflect sampled traces or all spans.

Never treat stored span counts as actual request counts if sampling pipelines or instrumentation can drop or multiply spans.

### 11.2. Exemplars

Exemplars can link a metric point to a specific trace that contributed to that value. When configured, this is a helpful way to jump from an aggregate spike to a representative trace and inspect detailed spans.

TraceQL metrics supports exemplars for range queries. `query_frontend.metrics.max_exemplars` must be configured on the query frontend or appropriate query hints used if allowed by tenant/version. If no exemplars appear, check configuration and version before concluding traces do not exist.

### 11.3. Exemplars Do Not Represent the Entire Population

An exemplar is a reference trace for a metric point, not a list of every trace contributing to that value. Use it as an investigation starting point; then run trace searches by conditions/time range to examine other cases.

## 12. Visualizing TraceQL Metrics in Grafana

Metric results from Tempo can display as time series or appropriate summaries. Pick visualizations by output type and question.

| Question | Visualization | Configuration Notes |
|---|---|---|
| Span rate by service | Time series | Unit spans/sec, service legend |
| Error ratio | Time series or Stat | Percent (0–100), matching population |
| p95 duration by route | Time series | Accurate seconds/milliseconds unit matching data |
| Duration distribution | Heatmap if format/query returns compatible histogram | Bucket/time interpretation |
| Top services by span rate | Bar chart or Table | Top K, sort, legend |
| Single `compare` value | Table/Stat or compatible view | Instant query, selection vs. baseline |

### 12.1. Creating Queries in Explore

1. Open **Explore**.
2. Select the Tempo data source.
3. Select the TraceQL editor/query type in the available UI.
4. Switch to metrics query mode if shown; enter the TraceQL selector and metrics function.
5. Open Metrics options to inspect `step` and query type (range/instant) if present.
6. Run the query and verify results/labels.
7. Pick an appropriate visualization and save to a dashboard panel if needed.

Tab names and editor placement can change across Grafana versions. Use the right Tempo data source; TraceQL metrics does not run through a Prometheus data source.

### 12.2. Creating a Time Series Panel

1. Add a new visualization to the dashboard.
2. Select the Tempo data source and a TraceQL metrics query.
3. Use `by()` to split series by service/route if needed.
4. Set Unit matching output: spans/sec, percent, seconds, or the attribute's unit.
5. Set clear legends matching grouping dimensions.
6. Check query step and time range.
7. Give a title stating scope and population, e.g., **Checkout — server span p95 by route**.

### 12.3. Units and Titles

| Query Output | Suggested Unit |
|---|---|
| `rate()` | spans/sec |
| `count_over_time()` | spans per step interval |
| `quantile_over_time(span:duration, .95)` | seconds or Grafana-supported duration unit |
| `avg_over_time(span.http.response.size)` | bytes if attribute is in bytes |
| Error ratio multiplied by 100 | Percent (0–100) |

Grafana Unit only formats values; it does not automatically rescale units or alter calculations. If a query returns seconds and you want milliseconds displayed, convert the numeric values or choose a formatter with accurate conversion per data source/field settings.

## 13. TraceQL Metrics Examples for RED Investigation

Assume instrumentation creates server spans with service name resource attribute, deployment environment, and route/status/duration span attributes.

### 13.1. Rate by Service

~~~traceql
{ span:kind = server } | rate() by (resource.service.name)
~~~

Counts server spans per second by service. Interpret as request rate only when each request generates exactly one server span in the selected population.

### 13.2. Error Span Rate

~~~traceql
{ span:kind = server && span:status = error }
| rate() by (resource.service.name)
~~~

Tracks error server span rates by service. Compare against total rate and open representative traces when exemplars exist.

### 13.3. Error Ratio by Service

~~~traceql
100 *
(
  { span:kind = server && span:status = error }
  | rate() by (resource.service.name)
)
/
(
  { span:kind = server }
  | rate() by (resource.service.name)
)
~~~

Output is the percentage of error server spans over total server spans within the same service grouping. Set Unit **Percent (0–100)**.

### 13.4. p95 Duration by Route

~~~traceql
{
  resource.service.name = "checkout"
  && span:kind = server
}
| quantile_over_time(span:duration, .95) by (span.http.route)
~~~

Outputs p95 duration of server spans by route. If a span lacks the route attribute, that group may not appear; verify semantic conventions and instrumentation.

### 13.5. Top Downstream Services by Rate

~~~traceql
{
  resource.service.name = "frontend"
  && span:kind = client
}
| rate() by (span.peer.service)
| topk(10)
~~~

This example assumes `span.peer.service` is present and describes the downstream peer. If data uses `peer.service`, `server.address`, or another attribute, substitute the actual field. To understand causal relationships between services, trace search with structural operators or service graph may fit better.

## 14. Lab: Building an Aggregated Dashboard from Traces

### 14.1. Preparation

Required:

- Grafana with a connected Tempo data source.
- Tempo with TraceQL metrics enabled.
- Trace data in the lab time range containing resource/service attributes, span kind, status, and duration.
- Explore and lab dashboard create/edit permissions.

If real traces are absent, use a demo environment with simulated data. Do not assume example attribute names exist automatically.

### 14.2. Step 1 — Verify Spans

In Explore, select Tempo and run a trace search:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Open a result and confirm resource service name, span kind, status, duration, and route attributes. Record exact actual attribute names.

### 14.3. Step 2 — Create Span Rate

~~~traceql
{ resource.service.name = "checkout" && span:kind = server }
| rate()
~~~

Select a 30-minute range and sensible step, e.g., 1 minute. Verify results carry spans/sec units. If no data returns, check span kind and resource attributes first.

### 14.4. Step 3 — Group by Route

~~~traceql
{ resource.service.name = "checkout" && span:kind = server }
| rate() by (span.http.route)
~~~

Compare routes. If too many series appear, review route cardinality or filter a few endpoints under investigation.

### 14.5. Step 4 — Add Error Ratio

~~~traceql
100 *
(
  { resource.service.name = "checkout" && span:kind = server && span:status = error }
  | rate()
)
/
(
  { resource.service.name = "checkout" && span:kind = server }
  | rate()
)
~~~

Verify numerator/denominator share the same service, span kind, and time range. Set Unit Percent (0–100). If there are no error spans, observe how the UI displays No data/0 and do not automatically assume missing series means zero errors.

### 14.6. Step 5 — Add p95

~~~traceql
{ resource.service.name = "checkout" && span:kind = server }
| quantile_over_time(span:duration, .95) by (span.http.route)
~~~

Choose Time series, set duration unit, and legend by route. Compare p95 over time and spot routes with fluctuations.

### 14.7. Step 6 — Visualize

Create three panels:

| Panel | Query | Visualization |
|---|---|---|
| Server span rate | `rate()` by service | Time series |
| Server error ratio | Error rate / total rate | Time series or Stat |
| p95 by route | `quantile_over_time()` | Time series |

Give titles stating service, span population, and units. Note in the description that metrics are computed from spans stored in Tempo and may be affected by sampling.

### 14.8. Step 7 — Drilldown

If the metrics range query has exemplars configured, open an exemplar where p95/error rate spikes to inspect a specific trace. If absent, run a TraceQL search with the same service, route, status, and time range to find representative traces.

Cross-check trace start time and duration, parent/child spans, dependency/client spans, error status/events, and attributes related to release/environment.

**Expected outcome:** the dashboard shows aggregate trends; learners can open a real trace to explain an anomaly and state limitations from sampling/retention.

## 15. Performance and Query Limits

TraceQL metrics can be expensive because it reads and aggregates spans over selected time windows and dimensions.

### 15.1. Ways to Reduce Cost

1. Limit time range; start with 15–30 minutes.
2. Add specific resource/span selectors before metrics functions.
3. Group only by necessary dimensions.
4. Avoid grouping by high-cardinality attributes.
5. Choose a step matching panel resolution.
6. Use `topk()` to reduce series count when needed.
7. Monitor query timeouts, query frontend queues, and backend load.
8. Only rely on sampling when error margins are understood, and avoid using sampled results as exact SLIs without evaluation.

### 15.2. Sampling Does Not Equal Complete Data

Sampling cuts processing time on large trace volumes, yet alters result representativeness. If comparing across services or versions, ensure sampling policies do not introduce bias between groups.

### 15.3. When to Switch to Metrics-Generator?

| Need | Suitable Path |
|---|---|
| Ad hoc investigation of one endpoint over 30 minutes | TraceQL metrics |
| Experimenting with grouping by a new span attribute | TraceQL metrics |
| Continuous RED dashboards, 90-day retention | Metrics-generator → Prometheus/Mimir |
| Error budget alerting | SLI metrics in TSDB/alerting stack |
| Querying 7 days or 30 days | Stored metrics in TSDB if exceeding TraceQL metrics limit |
| Inspecting a trace representing a spike | TraceQL metrics + exemplars/trace search |

## 16. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Check |
|---|---|---|
| TraceQL search has data yet metrics query errors | TraceQL metrics disabled or unsupported by Tempo version/config | Check query frontend metrics config |
| Metrics query returns No data | Selector uses wrong attribute, spans uningested, empty time range | Open trace details and verify fields |
| Rate lower than request counter | Span sampling, span population differs from request population | Compare sampling and select server spans |
| Abnormally large error ratio | Numerator/denominator differ in span kinds or grouping | Ensure identical selector/population |
| p95 shifts when changing route grouping | Different populations/groupings | Verify route field and span counts per group |
| Query timeout | Wide time range, many spans, high cardinality | Narrow selector/range/grouping, check timeouts/backend |
| Range query returns too much data | Step too small or large `compare` output | Increase step, use instant for `compare` |
| Dashboard shows only one series | Missing `by()` or grouping attribute absent | Check query and attribute presence |
| `topk` returns fewer than k series | Insufficient groups with data after filtering | Check selection and time range |
| Exemplars not showing | `max_exemplars` unconfigured, no exemplars, or UI/data source unsupported | Check query frontend and range query |
| Metrics query over 24h rejected | Hits default/configured `max_duration` | Use TSDB/metrics-generator for long history |
| Results differ from metrics-generator | Different pipeline, sampling, dimensions, timing, and retention | Compare identical span populations and configs |
| Wrong duration unit | Attribute/formatter uses different unit | Check span duration and Grafana Unit |
| Service name mismatch | Different resource attribute name/value | Check trace details and semantic conventions |

### 16.1. Investigation Workflow When Metrics Look Abnormal

~~~mermaid
flowchart TD
    A[Metric spike / dip] --> B[Check query, time range, and step]
    B --> C[Check span selection and grouping]
    C --> D[Check sampling, retention, and ingest]
    D --> E{Exemplar present?}
    E -->|Yes| F[Open representative trace]
    E -->|No| G[TraceQL search same service/route/time]
    F --> H[Read parent-child spans and attributes]
    G --> H
    H --> I[Cross-check metrics-generator / Prometheus if needed]
~~~

## 17. Self-Check Exercises

### Exercise A — TraceQL Search or TraceQL Metrics?

You need to find one specific trace with a timeout error. A colleague wants to see error spans per second by service over 30 minutes.

**Answer:** for a specific trace, use TraceQL search; for error span rate trends, use TraceQL metrics with `rate()` and `by(resource.service.name)`.

### Exercise B — Is Span Rate Request Rate?

A trace has 1 server span, 2 client spans, and 4 internal spans. Query `{} | rate()` returns 7 spans per trace in that population. Can you call it 7 requests?

**Answer:** no. That is span count; a single trace/request can contain multiple spans. Select server spans representing requests if instrumentation guarantees that semantics.

### Exercise C — Writing a p95 Query

Compute p95 duration of server spans for service checkout by route.

**Answer:**

~~~traceql
{ resource.service.name = "checkout" && span:kind = server }
| quantile_over_time(span:duration, .95) by (span.http.route)
~~~

### Exercise D — Wrong Population in Error Ratio

Numerator uses error spans of all kinds; denominator uses server spans. Why is the result not a request error ratio?

**Answer:** numerator and denominator use different populations and span counts per request are unequal. Both must select the same span kind representing requests.

### Exercise E — Step Too Small

A 24-hour dashboard uses a 1-second step, returning excessive points and timing out. How to fix?

**Answer:** increase step to match needed resolution, narrow time range, or use metrics-generator/TSDB if long history and continuous querying are required.

### Exercise F — Quantiles and Sampling

TraceQL metrics p99 drops after a sampling policy change. Can you conclude the system got faster?

**Answer:** not yet. Sampling can shift the population; compare sampling policies, span counts, instrumentation, and independent metrics before concluding.

### Exercise G — TraceQL Metrics or Metrics-Generator?

The team needs alerts when error ratio exceeds SLO over 30 days and 13-month historical retention. What should be used?

**Suggested answer:** metrics-generator writing metrics to Prometheus/Mimir/TSDB, then PromQL/recording rules/alerting with appropriate retention. TraceQL metrics suits ad hoc investigation within bounded time ranges.

### Exercise H — Missing Exemplars

A p95 time series displays normally yet has no exemplars. List causes to check.

**Answer:** query frontend lacks `max_exemplars` configuration, no exemplars were returned, query is instant instead of range, tenant/version/UI unsupported, or no matching traces exist at data points.

### Completion Checklist

- [ ] Distinguish TraceQL search, TraceQL metrics, and metrics-generator.
- [ ] Select the right spans before applying metrics functions.
- [ ] Know rate/count/sum/min/max/avg/quantile/histogram/compare.
- [ ] Use `by()` and `topk()` to group/reduce series counts.
- [ ] Compute error ratios over the same span population.
- [ ] Explain step, range queries, and instant queries.
- [ ] Know the default 24-hour limit of TraceQL metrics.
- [ ] Understand sampling effects and exemplar limits.
- [ ] Choose appropriate visualizations and Units.
- [ ] Open specific traces to verify metric spikes.
- [ ] Know when to switch to metrics-generator and a Prometheus-compatible TSDB.

## 18. Official References

- [Grafana Tempo — TraceQL metrics](https://grafana.com/docs/tempo/latest/metrics-from-traces/metrics-queries/).
- [Grafana Tempo — Configure TraceQL metrics](https://grafana.com/docs/tempo/latest/metrics-from-traces/metrics-queries/configure-traceql-metrics/).
- [Grafana Tempo — TraceQL metrics functions](https://grafana.com/docs/tempo/latest/metrics-from-traces/metrics-queries/functions/).
- [Grafana Tempo — Metrics from traces](https://grafana.com/docs/tempo/latest/metrics-from-traces/).
- [Grafana Tempo — Solve problems with TraceQL metrics queries](https://grafana.com/docs/tempo/latest/solutions-with-traces/solve-problems-metrics-queries/).
- [Grafana — Write TraceQL queries in Grafana](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-editor/).
- [Grafana — TraceQL query examples](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-query-examples/).
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/).
- [Grafana Tempo — Metrics-generator](https://grafana.com/docs/tempo/latest/metrics-from-traces/metrics-generator/).

**Remember:** TraceQL metrics turns a **meaningful span selection** into aggregated metrics to observe trends, groupings, and quantiles directly on Tempo data. Results are only as accurate as the selected span population; span rate is not automatically request rate, and sampling can make numbers diverge from real traffic. Pick sensible step/time ranges, check the 24-hour limit, and use metrics-generator when long-term retention or alerting is needed. When spotting a spike, open an exemplar or run a trace search to verify with concrete spans.
