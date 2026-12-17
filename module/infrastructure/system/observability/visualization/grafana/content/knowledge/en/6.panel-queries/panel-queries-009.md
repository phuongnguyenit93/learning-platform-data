# Choosing Where to Filter and Aggregate Data Between the Backend and Grafana

When a Grafana panel displays a system's HTTP 5xx error rate, the design decision is not only **which chart to draw**, but also **where to filter, group, and compute**. You could pull thousands of series from the backend and use Grafana transformations to pick a few; or you could ask Prometheus, Loki, or a database to return pre-filtered, pre-aggregated results directly. Both approaches might look similar on a tiny dataset, yet they differ dramatically in load, correctness, access control, and reusability.

This lesson belongs to the **Panel Queries** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches how to build dashboards that query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; using Explore, panels, variables, transformations, signal links, permissions, and provisioning when analyzing system incidents. Here, the focus is dividing responsibilities across **backend query processing**, **Grafana post-query processing**, and **visualization**, keeping charts both accurate and resource-efficient.

> **Practical principle:** Filter scope and perform large, stable, semantically meaningful aggregations **at an appropriate backend** whenever supported; use **Grafana transformations** to prepare, format, merge, or compute over **reduced results** where that aids presentation and exploration. Handle cross-source cases separately—you cannot push a join down to a backend that does not hold both sources.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Describe the data path from panel query to backend, returned data frames, and transformation/visualization steps.
2. Distinguish **source-side filtering**, **source-side aggregation**, **post-query filtering**, and **presentation-only changes**.
3. Choose where to run common operations: scoping service/region, computing counter rates, error ratios, label grouping, log filtering, table joins, and field renaming.
4. Write illustrative queries in **PromQL, LogQL, and SQL**, and recognize when to pivot to Explore or Tempo for trace inspection.
5. Analyze trade-offs across performance, completeness, accuracy, cost, access control, and maintainability.
6. Practice comparing two processing approaches in Grafana using **Query inspector**, **Inspect → Data**, and transformations; explain why two outputs can differ.

## 2. Distinguishing processing layers inside a panel

### 2.1. Data path

~~~mermaid
flowchart LR
    U["Variables + time range<br/>in dashboard"] --> Q["Panel query"]
    Q --> B["Backend<br/>Prometheus / Loki / SQL / Tempo"]
    B --> R["Query output<br/>data frames"]
    R --> T["Grafana transformations<br/>filter / join / compute / reshape"]
    T --> P["Field options + visualization<br/>unit / axis / color / legend"]
    P --> O["Viewer's panel"]
~~~

This diagram is a **logical model**. Depending on data source type, plugin, version, and execution mode, part of query processing may pass through the Grafana server component; do not oversimplify everything into "SQL runs on server, Grafana runs purely in browser". What matters is **whether an operation shrinks data before the backend responds**, or **processes only data Grafana has already received**.

- **Backend/data source:** stores or retrieves telemetry; applies filters, grouping, aggregations, and math in supported languages like PromQL, LogQL, SQL, or TraceQL.
- **Panel query:** specifies source, expression, time range, resolution, and format; may contain multiple queries A/B/C.
- **Data frames:** fields, labels, timestamps, and values returned to Grafana by each query.
- **Transformations:** modify data frames post-query, e.g., filtering fields, reducing time dimensions, joining frames, computing new fields, or renaming.
- **Field options / overrides:** configure units, display names, thresholds, axes, colors, or decimal precision; typically do not modify raw backend-queried data.
- **Visualization:** Time series, Table, Stat, Logs, Trace view… render results according to matching structures.

### 2.2. Example: same question, two approaches

Need a panel for "**Checkout HTTP 5xx rate over the last 30 minutes**".

**Approach A:** Query Prometheus for every request counter series broken down by instance, route, status, and environment; then try filtering fields and dividing in Grafana.

**Approach B:** Ask Prometheus directly to compute **5xx requests/s ÷ total requests/s** scoped to checkout and env prod; Grafana receives **a single ratio series** and simply sets percentage units and visual thresholds.

Approach B is usually easier to verify, transfers far less data, and leverages PromQL's native counter math. Approach A might appear to work on tiny datasets, yet breaks easily due to series limits, mismatched labels, missing timestamps, or brittle transformation chains.

## 3. Comparing backend vs. Grafana filtering and aggregation

| Criterion | Done at backend | Done via Grafana transformation |
|---|---|---|
| **Input** | Backend data source accessible to query | Data frames already returned by the query |
| **Filtering by service, env, status** | PromQL/LogQL selectors, SQL `WHERE` | Filter fields/rows/values once matching data arrives |
| **Large aggregations across time/labels** | PromQL rate/sum, LogQL metric query, SQL `GROUP BY` | Reduce/Group by on already-fetched payloads |
| **Data transferred** | Can be tiny when query aggregates cleanly | Must fetch all fields/rows needed for processing first |
| **Source-native metric math** | Handles counter resets, histograms, log streams, SQL grouping | Error-prone if points, labels, windows, or schemas are missing |
| **Combining multiple backends** | Only where infrastructure/source supports it | Can join received frames if valid join keys exist |
| **Renaming, reordering, hiding fields** | Possible, often awkward in query text | Usually convenient for UI presentation |
| **Security** | Backend and data source permissions enforce boundaries | Panel filters **are not a security boundary** |
| **Reusability** | Recording rules, saved queries/views, reusable across panels | Tailored to a single panel or display layout |
| **Limits** | Bound by backend capacity, query load, retention/indexes | Bound by returned volume, Grafana memory/CPU, and frame schemas |

**Do not treat "backend is always faster" as a rigid law.** A sweeping PromQL/LogQL scan or an unindexed SQL query can still overload backends. Good engineering means **filtering and aggregating at the right site with selective queries and measured performance**.

### 3.1. Four easily confused operations

| Operation | What it actually does | Example |
|---|---|---|
| **Filter at backend** | Source query fetches only matching data | `{env="prod",service="checkout"}`, `WHERE env = 'prod'` |
| **Aggregate at backend** | Source computes and returns grouped output | `sum by (service) (rate(...))` |
| **Filter post-query** | Selects rows/fields from already-received frames | **Filter data by values**, **Filter fields by name** |
| **Hide in visualization** | Alters what viewers see or names/units | Field override, hide series, legend, unit |

Hiding a series from a chart **does not prove the backend stopped querying or returning it**. Likewise, hiding a field via transformation does not protect sensitive data at the source.

## 4. Filter as early as possible to bound scope

### 4.1. Prometheus: label selectors directly in the query

Suppose you have an illustrative counter `http_requests_total` with labels `env`, `service`, `status`, `region`. To view checkout's request rate in prod:

~~~promql
sum(
  rate(http_requests_total{
    env="prod",
    service="checkout"
  }[$__rate_interval])
)
~~~

Selectors `env="prod"` and `service="checkout"` apply as Prometheus chooses matching series. `rate` estimates counter growth while handling resets; `sum` combines matched series.

If instead you query every series and hide non-checkout services in Grafana, the backend still evaluates all series matched by the broader selector. In multi-service/multi-instance clusters, this raises payload size and processing cost.

**Important:** Filter on the right labels **before aggregating**. If you compute `sum(rate(http_requests_total[5m]))` without a `service` filter and then try filtering checkout in Grafana, `service` was already discarded by `sum` and **cannot be recovered from the total**.

### 4.2. Loki: stream selector first, pipeline filters after

Suppose Loki stores logs with stream labels `env`, `service`, and JSON body containing `level`. To read checkout error logs only:

~~~logql
{env="prod", service="checkout"}
  | json
  | level="error"
~~~

- `{env="prod", service="checkout"}` is the stream selector, using indexed stream labels to narrow the scan.
- `| json` parses log lines into fields for filtering.
- `| level="error"` retains lines with the expected field value.

For text logs with a distinct keyword, a line filter reduces how many lines must be parsed:

~~~logql
{env="prod", service="checkout"}
  |= "timeout"
  | json
~~~

In the second example, only lines containing `timeout` proceed to JSON parsing. However, **substring text filtering cannot replace all structured field checks**: avoid over-narrowing text filters in ways that silently drop important logs.

Never turn `request_id`, `trace_id`, or unnormalized per-request URLs into stream labels just for fast filtering. High-cardinality labels drive up storage/index cost; granular IDs belong inside log payloads and should be queried via appropriate mechanisms.

### 4.3. SQL: WHERE and GROUP BY before returning the table

If a SQL data source has a hypothetical table `http_requests` with columns `ts`, `env`, `service`, `status`, push filters into the query. The example below targets **PostgreSQL and Grafana SQL time macros**, and must be adapted to your RDBMS and actual schema:

~~~sql
SELECT
  date_trunc('minute', ts) AS time,
  count(*) FILTER (WHERE status >= 500 AND status < 600) AS errors
FROM http_requests
WHERE $__timeFilter(ts)
  AND env = 'prod'
  AND service = 'checkout'
GROUP BY 1
ORDER BY 1;
~~~

This query illustrates counting 5xx requests per minute, assuming each row represents **one request** and `status` is numeric. If `status` is text, the schema differs, or your database lacks `FILTER`, adapt accordingly. Do not replace `$__timeFilter(ts)` with hand-concatenated date strings when built-in macros and safe variable handling exist.

**Why run this at the backend?** If the table holds millions of requests, you want one summarized row per minute returned rather than pulling millions of raw rows into a Table panel to run **Group by**.

### 4.4. Tempo: filter traces for investigation, do not force into arbitrary metrics

For Tempo supporting TraceQL, an investigation query can start with:

~~~traceql
{ resource.service.name = "checkout" && duration > 1s }
~~~

This query **locates matching traces/spans** within retained data and search limits. Traces may be sampled, carry separate retention, and are not guaranteed to cover all requests.

If the goal is **inspecting a slow trace**, filter in Tempo and open the trace view. If the goal is **counting traces/second**, use TraceQL metrics or trace-derived metrics only when **your Tempo version, configuration, and data source** explicitly support them; never treat UI search result counts as an exact system-wide traffic SLI.

## 5. Aggregate at the backend: preserve correct units and meaning

### 5.1. Counters: rate first, sum second

Example total requests/second across checkout instances:

~~~promql
sum(
  rate(http_requests_total{
    env="prod",
    service="checkout"
  }[5m])
)
~~~

With independent counters across multiple instances, standard practice is computing **rate per series first**, then **sum**. Do not sum raw counters across instances into one series and then take rate, because individual counter resets corrupt the result.

**HTTP 5xx error ratio** should divide **5xx request rate sum / total request rate sum** over the **same scope**:

~~~promql
sum(rate(http_requests_total{
  env="prod",
  service="checkout",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  env="prod",
  service="checkout"
}[5m]))
~~~

This returns a **0–1** ratio whenever the denominator exists and exceeds 0. In Grafana, pick **Percent (0.0–1.0)**; if multiplying by 100 in the query, pick **Percent (0–100)**. For **No data**, zero denominator, missing telemetry, or mismatched labels, inspect request volume before assuming a 0% error rate.

### 5.2. Grouping: preserve the dimensions needed for diagnosis

To know **which service has the most errors**, retain `service` while aggregating:

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="prod",
    status=~"5.."
  }[5m])
)
~~~

Using `sum(...)` without `by (service)` collapses all services into one grand total; Grafana then has no per-service breakdown left. Neither **Partition by values** nor a `service` variable can reconstruct individual services from a pre-summed total.

To see only the few services with the **highest error rate (errors/s)**, wrap with `topk` after grouping:

~~~promql
topk(
  5,
  sum by (service) (
    rate(http_requests_total{
      env="prod",
      status=~"5.."
    }[5m])
  )
)
~~~

**Note:** This returns top 5 by **errors/second**, not top 5 by **error ratio**. In range queries, top-5 membership can shift at each step, so total lines shown across the span may **exceed 5**. If the question asks which service has the highest error percentage, query the ratio per service alongside each service's traffic volume.

### 5.3. Never compute averages of averages or averages of percentiles

Suppose two regions report stats in the same window:

| Region | Success / total requests | Success rate |
|---|---:|---:|
| APAC | 990 / 1,000 | 99.0% |
| EU | 9 / 10 | 90.0% |

Taking an unweighted average **(99% + 90%) / 2 = 94.5%** is **wrong** for **overall traffic success rate**. The true traffic-weighted ratio is:

~~~text
(990 + 9) / (1000 + 10) = 999 / 1010 ≈ 98.91%
~~~

The same rule applies to error rates: **sum errors and sum requests first, then divide**, instead of averaging per-group ratios in Grafana. Even less can you average per-instance p95/p99 values to get service-wide p95/p99.

With **Prometheus classic histograms**, given `http_request_duration_seconds_bucket`, service-wide p95 is estimated from bucket rates summed by `le`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      env="prod",
      service="checkout"
    }[5m])
  )
)
~~~

This requires **classic histograms** with cumulative buckets and an `le` label. Native histograms or summaries require their own query syntax. You cannot reconstruct full distributions from pre-computed p95 scalars.

### 5.4. Loki: count logs at the backend

To monitor ERROR log line rate per second:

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

This is a **LogQL metric query**: Loki returns numeric time series suited to Time series panels. Fetching text log lines and counting loaded lines via transformation depends on **limits, time ranges, pagination, and query result caps**; never treat it as a complete count without verification.

One request can emit several ERROR logs, and an ERROR log need not correspond to an HTTP 5xx response. Therefore **ERROR log lines/s** and **HTTP 5xx requests/s** have distinct semantic units even though both end in "per second".

## 6. When should you process with Grafana transformations?

Transformations are well suited once the backend has returned **a small, clean dataset** that the panel needs to format, merge, or compute in a verifiable way.

| Need | Recommended approach | Why |
|---|---|---|
| Reorder columns, set display headers, hide technical columns | **Organize fields** or **Filter fields by name** | Pure UI concern, no need for another backend query |
| Derive a column from numeric fields of an aligned table | **Add field from calculation** | Convenient for small datasets with clear arithmetic |
| Compute **Last, Min, Max, Mean** over returned series | **Reduce** | Handy for Stat or Table when reducer semantics fit |
| Split a small long-format table into series by a field | **Partition by values** or equivalent | Shapes long-format results into distinct series |
| Merge two queries sharing **matching keys** | **Join by field** (where appropriate) | A single backend may not hold both sources |
| Break results by label and limit data at source | **Backend query with selectors/grouping** | Avoids shipping excess data |
| Count all error logs over 1h at high log volume | **LogQL metric query** | Avoids counting only UI-capped log lines |
| Compute service-wide error rate from counters | **PromQL rate + sum + division** | Counter resets, labels, and denominators need proper math |

### 6.1. Reduce changes time semantics

Suppose Prometheus returns a 60-point series of request rate over time. Applying **Reduce → Last** for a Stat panel turns that trajectory into **a single representative value at the end**. That is a solid UI pattern for KPIs.

Conversely, **Reduce → Mean** yields the **average of returned series values**, which does not automatically equal the exact request rate over irregular intervals or a traffic-weighted error rate. Resolution downsampling or missing points can skew it.

### 6.2. Joining data: distinguish two separate tasks

**Task 1 — Plot two lines on one Time series panel:** Both queries simply return numeric series; you normally **do not need a join**.

**Task 2 — Build a combined table/calculated column from two queries:** You may need **Join by field** or another transformation, yet you must verify **keys**, **timestamps**, **granularity**, **field labels**, and **missing rows**.

Suppose:

**Frame A (Prometheus)**

| Time | requests_per_s |
|---|---:|
| 10:00:00 | 100 |
| 10:00:15 | 120 |

**Frame B (Loki)**

| Time | error_logs_per_s |
|---|---:|
| 10:00:05 | 3 |
| 10:00:20 | 4 |

An exact join on `Time` yields **zero matching rows** here. Never join blindly by row position when measurement timestamps differ. Nor may you divide `error_logs_per_s / requests_per_s` and call it HTTP 5xx error rate: the numerator counts **log lines**, while the denominator counts **requests**.

### 6.3. Renaming or hiding does not lighten the query

- **Field override** alters names, colors, or units of series: source data was still queried under the original query.
- **Filter fields by name** in Grafana: drops fields after frames arrive; it does not mean the backend skipped reading those fields.
- **Limit/Filter data by values** post-query: if the backend already truncated results before returning, post-query math cannot resurrect dropped records.

Avoid pulling massive datasets into panels just so transformations can "clean them up for viewing". Fix the query first.

## 7. Dashboard variables and processing boundaries

A **dashboard variable** like `env`, `service`, or `region` lets viewers choose scope. Once interpolated into the query, the backend filters exactly what the query specifies.

Suppose `env` is single-select while `service` is multi-select. Prometheus:

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"$service"
  }[$__rate_interval])
)
~~~

Loki, assuming matching labels exist:

~~~logql
sum by (service) (
  rate({env="$env", service=~"$service"} |= "timeout" [5m])
)
~~~

Here variables act as a **query-templating mechanism**, while filtering/aggregation runs in the **backend on the interpolated expression**. Grafana does not automatically infer `sum by (service)` merely because users picked multiple services.

**Multi-value/All note:** With regex matcher `=~`, Grafana interpolates multi-select choices into regex; verify actual formatting/escaping in Query inspector since behavior depends on variable config and plugin. Never use `=` with a multi-value regex string expecting wildcard matching. Avoid letting **All** sweep all of production when a panel is meant for one service.

**Security:** Variables and dashboard filters are not enforceable permissions. Users allowed to run arbitrary queries can use Explore or another panel to query beyond dashboard filter bounds. Enforce access controls at **data source/backend, organization, tenant, and RBAC layers**; never rely on hiding panel fields as protection.

## 8. When multiple backends participate together

Mixed data source lets one panel run query A against Prometheus and query B against Loki, each returning its own results. Grafana receives multiple frames for visualization or transformations to handle.

~~~mermaid
flowchart TD
    G["Panel: Mixed"] --> A["Query A → Prometheus<br/>5xx requests/s"]
    G --> B["Query B → Loki<br/>ERROR log lines/s"]
    A --> DA["Frame A: numeric series"]
    B --> DB["Frame B: numeric series"]
    DA --> TS["Time series<br/>two curves over time"]
    DB --> TS
    DA --> J["Transformations if needed<br/>and valid keys exist"]
    DB --> J
    J --> TB["Table / calculated fields"]
~~~

**Assign processing by operation type:**

- Filter service/status and compute request rates: **Prometheus**.
- Filter streams, parse logs, and count ERROR logs: **Loki**.
- Inspect a request's span tree: **Tempo trace view / Explore**, after filtering by attributes or trace ID.
- Adjust legends, label "HTTP 5xx/s" and "ERROR log lines/s": **Grafana**.
- Merge two small tables with compatible keys and timestamps: consider **Grafana transformations**.
- Perform heavy statistical joins across large datasets from two sources: use an **appropriate data pipeline/aggregation layer**, not panel joins.

If traces are sampled, counting Tempo traces cannot substitute for Prometheus request counts. If Loki has ingest lag, log curves can trail metric curves. Two curves rising together show **temporal correlation for further investigation**, not causal proof.

## 9. Criteria for deciding where processing runs

Before creating a query or transformation, ask six questions:

1. **Where does the operation make sense?** Counter resets, histogram buckets, log stream selectors, and SQL aggregations carry semantics best handled by backends.
2. **What is the data volume before vs. after?** If a backend holds millions of events and the dashboard needs 30 points, shrink at the source.
3. **Is granular detail needed downstream?** When inspecting sample logs or traces, Explore/Logs/Trace view beats premature aggregation.
4. **Are keys, labels, and timestamps aligned for combining?** Join only when matching rules and null/missing-data handling are explicit.
5. **Which layer has permissions and capability?** A backend cannot query data it does not manage without dedicated integration; panel filters never replace authorization.
6. **Is the query reused or run frequently?** When many dashboards share one metric, consider recording rules, materialized views, or shared aggregation layers per your architecture.

### Quick selection table

| Problem | Preferred site | Avoid doing solely via |
|---|---|---|
| Filter metrics to prod/checkout | Prometheus label selector | Hiding series in legend |
| Compute HTTP errors/s from counter | PromQL `rate`, `sum` | Subtracting raw counter points without reset handling |
| Compute system-wide error ratio | Sum numerator/denominator at backend, then divide | Averaging per-instance ratios |
| Filter ERROR logs for a service | Loki stream selector + pipeline | Fetching broad logs and text-filtering in Table |
| Count ERROR logs over time | Loki `rate/count_over_time` | Counting rows shown in Logs panel |
| SQL errors per minute | `WHERE + GROUP BY` in SQL | Fetching every event and grouping in Grafana |
| Rename, reorder, format columns | Grafana transformations/field options | Over-complicating queries just for UI polish |
| Join two small tables across backends | Grafana transformations if keys align | Joining by row index or undefined "close enough" timestamps |
| Investigate slow request trace | Tempo/Explore/trace view | Assuming all traces turn into time series metrics |
| Shared SLI across dashboards | Backend query/recording rule per architecture | Copy-pasting complex formulas into many panels |

## 10. Practice: measuring the difference between queries and transformations

This lab uses **Grafana + Prometheus** with the `up` metric (typically emitted by Prometheus when scraping targets). Add Loki if logs exist in your environment. You do not need extra data sources or deployment changes to observe these principles.

### 10.1. Preparation

- Ensure Explore access and edit permissions in a practice folder; verify Prometheus is queryable.
- Set time range to **Last 1 hour**; if `up` is unavailable, pick a reliable labeled counter in your lab and adjust questions accordingly.
- Use a draft dashboard you own; never edit live production dashboards used by on-call teams.
- Record panel name and type, series count, query duration, and **No data/error** status for comparison.

### 10.2. Part A — Filtering/aggregating inside Prometheus

1. Create a **Time series** panel and pick Prometheus.
2. Add query A counting successfully scraped targets per `job`:

~~~promql
sum by (job) (up)
~~~

3. Note series count per job; each active job value yields one group.
4. Add query B (or swap A in a draft panel) returning only the grand total:

~~~promql
sum(up)
~~~

5. Compare: query B returns one total and drops the `job` dimension. This is a **backend output change**, not hiding a field.
6. Check **Inspect → Data** for actual frame/field counts; do not guess frame counts from query or series counts. Use **Query inspector** (if available) to inspect sent expressions and request/response payloads.

**Limitation:** `sum(up)` counts targets scraped successfully among currently present series, not expected target count. Value `0` differs from **No data**; never infer health when metrics are absent.

### 10.3. Part B — Post-query field filtering

1. Restore query `sum by (job) (up)`.
2. In the draft panel, apply a transformation such as **Filter fields by name** or another applicable transform to keep only one job's field/series if frame shape allows.
3. Compare Query inspector against before: **the PromQL query did not change**, even though fields/series reaching the visualization changed.
4. Disable the transformation. If field filtering only hides columns rather than isolating individual series due to frame/label layout, inspect **Inspect Data/JSON** to read the schema and pick a fitting transformation; never assume every job is a wide column.
5. Note: did hiding fields in Grafana stop the backend from returning other jobs? **No**, unless you changed the query itself.

**Lesson:** Transformations operate on **already-fetched outputs**, fitting presentation rather than shrinking query scope.

### 10.4. Part C — Testing Reduce

1. Use range query `sum(up)` over 1 hour.
2. Add transformation **Reduce** with **Last** (or choose Stat with **Last** calculation depending on UI).
3. Observe how a Time series turns into a scalar suited to Stat.
4. Compare **Last** vs. **Mean** of returned values. Both answer **two distinct questions**.
5. Remove the transformation to return to a time curve. To keep edits, click **Apply → Save dashboard → reload** to verify persistence.

### 10.5. Part D — If Loki is available

1. Pick Loki in Explore and locate a stream with real labels, e.g., `{service="checkout"}` if present.
2. Run a log events query; inspect log entries.
3. Run a **LogQL metric query** over the same scope so the backend computes events over time:

~~~logql
sum(rate({service="checkout"} |= "ERROR" [5m]))
~~~

4. Compare **displayed line count** against **matching lines/second rate**. If logs do not contain `ERROR`, adjust the filter to match real log formatting.
5. If placing the metric query into a Time series panel, set clear units/names such as **ERROR log lines/s**.

### 10.6. Observation sheet

| Experiment | Did query change? | Did data source work change? | Did transformation change? | What to observe |
|---|---|---|---|---|
| `sum by (job) (up)` → `sum(up)` | Yes | Yes, dropped `job` during aggregation | Not needed | Group/series count and labels |
| Keep query, add Filter fields | No | Not from this filter | Yes | Post-transform fields, raw data unchanged |
| Keep query, add Reduce → Last | No | Not from this Reduce | Yes | Time dimension collapsed or shape changed |
| LogQL log query → `rate` query | Yes | Yes, Loki computes numeric rate | Not needed | Output turns from log text to time series |

Never benchmark query speed from a single run when caches, backend load, or time ranges vary. To compare performance reliably, keep **the same time range, same variables, and same data source** across repeated test-environment runs.

## 11. Incident scenario: 5xx spikes after deployment

A production checkout dashboard shows 5xx rates jumping after a 14:05 deploy. The engineer needs to see which route concentrates errors, whether timeout logs correlate, and which request warrants a trace inspection.

**Sensible division of labor:**

1. **Prometheus:** filter `env=prod`, `service=checkout`, compute `5xx rate / total rate`; apply `sum by (route)` on both numerator and denominator to break down by route alongside per-route throughput.
2. **Loki:** use stream selectors to narrow to prod checkout, filter timeout/ERROR messages per real log structure; to chart log rate over time, compute `rate` in LogQL.
3. **Grafana:** render aggregated series, refine legends, set units (`%`, `requests/s`, `log lines/s`); use transformations if assembling a compact summary table.
4. **Explore/Tempo:** pivot from logs carrying `trace_id` or exemplars to inspect spans and dependencies; never join logs and traces purely by approximate timestamps assuming they belong to the same request.
5. **Verification:** temporal correlation alone does not prove the deployment or a dependency caused the outage. Verify versions, config diffs, request cohorts, and before/after behavior.

**Example 5xx ratio grouped by route** using an illustrative counter with normalized `route` label:

~~~promql
sum by (route) (
  rate(http_requests_total{
    env="prod",
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum by (route) (
  rate(http_requests_total{
    env="prod",
    service="checkout"
  }[5m])
)
~~~

This groups by `route` at the backend; accuracy requires matching labels across numerator/denominator and pairing with per-route traffic. Very low-traffic routes can swing wildly in error percentage; place throughput beside it. Use parameterized route templates like `/orders/:id`, never raw URLs containing per-request IDs as metric labels.

**Mistake to avoid:** Reducing each route's ratio to its latest value and applying Grafana **Mean** to produce "overall checkout error rate". Each route carries different traffic volume; an unweighted mean misrepresents total requests.

## 12. When should you optimize deeper at the backend?

When multiple dashboards rely on the same verified metrics, consider shared backend aggregation mechanisms:

- **Prometheus recording rules:** pre-compute and store time series from scheduled expressions, eliminating repeated heavy evaluations; watch new cardinality, labels, evaluation interval, and storage cost.
- **SQL views/materialized views or aggregate tables:** pre-aggregate by time/service in the database where appropriate; monitor refresh lag and aggregation accuracy.
- **Loki recording rules/metric derivation** when supported and configured in your deployment; do not assume every Loki setup offers identical capabilities.
- **Trace-derived metrics** via instrumentation pipelines; mind sampling biases and representativeness.
- **Index/retention/tenant boundaries** should be managed by backend owners; never alter system-wide retention or indices just to speed up one panel.

Optimization pays off only after identifying **which queries are slowest, heaviest, and most frequent**. Query inspector, response timings, backend load metrics, and dashboard responsiveness guide verification. Never trade away SLI accuracy to shave off a few milliseconds.

## 13. Common mistakes and fixes

| Symptom | Possible cause | Fix |
|---|---|---|
| Panel is slow despite drawing one line | Backend fetches massive series before panel filtering/hiding | Narrow selector/`WHERE` and aggregate at source |
| Total query cannot be split by service | `sum` dropped the `service` label | Use `sum by (service)` or keep grouping dimension |
| System-wide error ratio looks wrong | Unweighted average of per-instance/route ratios | Sum numerator and denominator over same scope, then divide |
| Counter rate looks nonsensical | Manual raw delta or summing counters before `rate` | Run `rate` per counter series first, then `sum` |
| Panel log count differs from LogQL metric | Counted capped/returned log rows or mismatched filters | Use `count_over_time/rate` with exact scope in Loki |
| Table cells turn null after Join by field | Timestamps/keys across frames do not match | Check join type, granularity, timestamps, and missing rows |
| Query A data disappears after transforms | Filter fields/Reduce dropped fields or time | Disable transformations one by one; inspect inputs |
| Series hidden yet query stays heavy | Overrides/legend only change rendering | Narrow query at source rather than hiding visually |
| "No data" rendered as 0 | Absent series, bad filter, scrape/ingest gap | Check backend, time range, labels; distinguish null from 0 |
| Multi-value service selects wrongly | Used `=` instead of regex matcher or bad interpolation | Check variable, `=~` where appropriate, Query inspector |
| Table schema differs from expectation | Query format or transformations reshaped schema | Check Inspect Data before/after transformation |
| Loki query slow despite text filter | Overly broad stream selector scanning too much data | Narrow labels and time range; inspect parsers/filters |
| User sees restricted figures | UI filter mistaken for access control | Enforce access controls at backend/data source/tenant |
| Dashboard numbers shift on reopen | Time range/variables changed or backend ingested new data | Save and verify time range, variables, queries, and source |
| Cross-source join leads to wrong conclusion | Differing units or mismatched populations | Clarify units and definitions; do not infer causality from coincidence |

## 14. Self-check questions

**Question 1.** A PromQL query pulls request counters from 2,000 instances, yet the panel only needs total HTTP 5xx/s in prod. Where should you filter/aggregate and why?

**Question 2.** Why can **Filter fields by name** not replace Prometheus's `service="checkout"` selector when trying to cut queried data volume?

**Question 3.** A dashboard has 4 routes: three handle 1,000 requests each, and one handles 2 requests that both error. Should overall service error rate equal the mean of the four route error rates?

**Question 4.** You have two numeric time-series frames from Prometheus and Loki whose timestamps are offset by 10 seconds. Must you join them to plot both on one Time series panel? If computing a ratio between them, what extra conditions apply?

**Question 5.** Does selecting only service `checkout` via a dashboard variable guarantee users cannot read logs from service `payment`?

**Question 6.** A LogQL query is capped at 1,000 log lines; Grafana counts 1,000 lines. Can you conclude there were exactly 1,000 errors in that hour? What should you do?

### Suggested answers

1. Filter `env`/`status` labels and apply `rate` then `sum` inside Prometheus; the backend returns a tiny payload and handles counter resets properly.
2. Filter fields operates only on frames already received by Grafana; the backend already scanned and returned series for the wider query, yielding no source-side reduction.
3. **No.** Divide total failed requests by total requests over the same scope. An unweighted average exaggerates the low-traffic route.
4. **No join is needed** to plot two lines. Computing a cross-source ratio requires shared unit definitions, identical population scope, valid timestamp alignment, and explicit null policies.
5. **No.** Variables are UI selection and query interpolation aids, not access control. Permissions must be enforced at the data backend.
6. **No.** The query hit a cap/time-window/filter limit; use a LogQL metric (`count_over_time` or `rate`) with the right filter in Loki, and verify ingestion and labels.

## 15. Pre-save panel design checklist

- [ ] Can trace **query → backend → frames → transformations → visualization**.
- [ ] Know which selectors/`WHERE` clauses run at source and which field filters run post-query.
- [ ] Filtered properly on **env, service, region, route** before aggregating when breaking down by those dimensions.
- [ ] Used `rate` and histogram functions matching metric types without averaging arbitrary percentiles.
- [ ] Computed ratios with **aligned numerator/denominator scope and proper traffic weighting**.
- [ ] Distinguished **HTTP error requests/s** from **ERROR log lines/s**.
- [ ] Applied transformations only to small frames with compatible schemas/keys.
- [ ] Verified timestamps, field labels, units, nulls, and No data across joins/reducers.
- [ ] Never used panel filters or dashboard variables as data access controls.
- [ ] Checked performance via Query inspector and monitored backend load.
- [ ] Selected visualization matching data nature: metrics, logs, or traces.
- [ ] Chosen a sound time range, verified data source permissions, saved, and reopened the dashboard to confirm configuration.

## 16. Key takeaways

The **backend** should handle meaningful filtering and aggregation over large raw datasets: series selection, counting/rate math, label grouping, counter resets, histograms, log events, and SQL grouping. **Grafana transformations** excel at preparing and combining **already-received data** for a panel: renaming fields, reducing, adding derived columns, merging small tables with valid keys, or reshaping frames for visualization. **Field options** govern visual presentation without trimming backend cost.

Whenever a panel shows odd results or runs slowly, inspect **the actual query sent to the source**, **pre/post-transformation data**, **labels, and timestamps** before tweaking display options. Putting computation in the right layer keeps Grafana dashboards both accurate and fast during incident triage across Prometheus metrics, Loki logs, and Tempo traces.
