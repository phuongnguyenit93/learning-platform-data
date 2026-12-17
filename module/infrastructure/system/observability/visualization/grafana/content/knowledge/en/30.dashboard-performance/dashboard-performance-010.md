# Measuring Dashboards with Many Variable Options and High Series Cardinality

> **Chapter:** Dashboard Performance  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

An operations dashboard has variables `environment`, `cluster`, `namespace`, `service`, `pod`, and `route`. When an on-call engineer opens the page, Grafana loads option lists for the variables, runs queries for multiple panels, processes data frames, and renders charts. A small service with a handful of pods loads fast; when selecting `All` in production, a single panel can return tens of thousands of time series. Users see loading spinners, query timeouts, or high browser memory consumption.

To optimize accurately, measure two distinct sizes that are often conflated:

- **Variable options cardinality:** the number of selectable values queried by Grafana and populated into a dropdown, e.g., 8,000 pods or 20,000 routes.
- **Time-series cardinality:** the number of unique metric series, each identified by its metric name and complete label-value set. For example, `http_requests_total{service="checkout",pod="checkout-7d9f",route="/orders/{id}",status="500"}` is one series.

Both types of cardinality relate yet **are not identical**. A variable holding 2,000 options does not mean panel queries return 2,000 series; conversely, picking a single `service=checkout` can match tens of thousands of series across pod, route, status, method, and other labels.

This lesson establishes a measurement methodology from dashboard initialization until panels finish: option count per variable, variable refresh duration, query fan-out, input/output series counts, data points, response bytes, backend duration, processing/rendering time, and concurrent multi-viewer load. Learners will establish baselines, vary one factor at a time, test Single/Multi/All states, and set dashboard performance budgets.

**Learning Outcomes:** distinguish variable options from time-series cardinality; estimate query workload; pinpoint slow variables; design dependent variables; understand Multi-value/All and refresh impacts; use Query Inspector, Stats, and Explore; optimize PromQL, `$__rate_interval`, Min step, and Max data points; control panel/query counts; apply recording rules/caching properly; measure dashboards under high-load scenarios; and produce reproducible before/after reports.

## 1. A Slow Dashboard Can Have Multiple Causes

When a dashboard takes 15 seconds to load, you cannot jump straight to blaming Prometheus. Total duration can come from:

1. **Variable queries:** Grafana fetches `environment`, `cluster`, `service`, `pod`, and `route` option lists before panels execute.
2. **Panel queries:** multiple panels and query targets fire against Prometheus/Loki/Tempo.
3. **Backend execution:** the datasource/backend selects series, reads data, and evaluates PromQL/LogQL/TraceQL.
4. **Data transfer:** large series and point counts inflate response payloads.
5. **Transformations:** Grafana joins, reduces, organizes fields, calculates, and reshapes data frames.
6. **Browser rendering:** the browser builds legends, axes, tooltips, table rows, logs, and DOM/canvas elements.
7. **Concurrency:** multiple viewers opening the dashboard, auto-refresh, or TV displays generate repeated load.

~~~mermaid
flowchart TD
    A["Open dashboard"] --> B["Load dashboard definition"]
    B --> C["Resolve template variables"]
    C --> D["Variable queries / option lists"]
    D --> E["Panel queries"]
    E --> F["Datasource / backend execution"]
    F --> G["Return series + data points"]
    G --> H["Transformations / expressions"]
    H --> I["Browser visualization"]
    I --> J["Dashboard ready"]
    K["Refresh / concurrent viewers"] --> C
    K --> E
~~~

### Measure Each Stage

| Stage | Question | Measurements to Record |
|---|---|---|
| Dashboard load | Does the UI receive configuration quickly? | Total load time, browser network |
| Variable load | Which dropdown takes the longest? | Option count, query duration, refresh mode |
| Panel query | Which query is slow? | Duration, query count, series/rows, response bytes |
| Backend | How long does the engine spend? | Query duration, timeouts, samples/series read if backend exposes |
| Transform | How much do rows grow/shrink? | Input/output frame rows and processing time if measurable |
| Render | How many series/points are plotted? | Series, points, table rows, browser CPU/memory |
| Concurrent load | How many users/refreshes? | Requests/s, query concurrency, p95 load time |

Never collapse everything into one “dashboard load time” figure. Pinpoint which stage contributes most.

## 2. Distinguish Variable Options, Series, and Data Points

| Quantity | Definition | Example |
|---|---|---|
| Variable options | Values returned for a variable query | 4,000 pod names |
| Selected values | Options actively chosen by the user | 1 pod, 20 pods, or All |
| Input series | Metric series matched by selector pre-aggregation | 30,000 series |
| Output series | Series remaining after `sum by`, `avg by`, `topk`... | 12 service series |
| Query steps | Evaluation timestamps in a range query | 720 steps |
| Returned samples | Estimated `output series × steps` | 12 × 720 = 8,640 samples |
| Response bytes | Transferred payload size | 1.8 MB |
| Rendered objects | Series/points/rows rendered by the browser | 12 series × 720 points |

### Cardinality Is More Than Option Count

A metric with label combinations:

~~~text
service_name: 20 values
pod:          40 values
route:        50 values
method:        5 values
status_code:   6 values
~~~

Theoretical maximum product:

~~~text
20 × 40 × 50 × 5 × 6 = 1,200,000 label combinations
~~~

Not every combination exists; this is an **upper bound for spotting risk**, not real series count. Selecting one service alongside All pods/routes/methods/statuses can still match tens of thousands of series.

### How Do Metric Series and Variable Options Relate?

A `pod` variable might list 40 pod names from metric `up`; another panel query can return 40 × 50 route/status combinations per pod. Conversely, a `service` variable might list only 20 options yet one service generates huge series counts via dynamic labels.

**Never treat dropdown option count as a proxy for backend cardinality.** Measure both.

## 3. Building a Test Dashboard with Many Variables

Example variable set:

| Variable | Example Options | Type | Dependencies |
|---|---:|---|---|
| `environment` | 3 | Query/Custom | None |
| `cluster` | 8 | Query | environment |
| `namespace` | 40 | Query | environment, cluster |
| `service` | 120 | Query | environment, cluster, namespace |
| `pod` | 4,000 | Query | service |
| `route` | 2,500 | Query | service |
| `status_code` | 6 | Custom/Query | None |

Numbers are illustrative lab data. Real dashboards should match existing instrumentation label names and values.

### Query Variables from Prometheus

Environment:

~~~text
label_values(up, environment)
~~~

Cluster by environment:

~~~text
label_values(up{environment="$environment"}, cluster)
~~~

Namespace by cluster:

~~~text
label_values(up{environment="$environment", cluster=~"${cluster:regex}"}, namespace)
~~~

Service by namespace:

~~~text
label_values(http_requests_total{environment="$environment", cluster=~"${cluster:regex}", namespace=~"${namespace:regex}"}, service_name)
~~~

Pod by service:

~~~text
label_values(http_requests_total{environment="$environment", service_name=~"${service:regex}"}, pod)
~~~

Route by service:

~~~text
label_values(http_requests_total{environment="$environment", service_name=~"${service:regex}"}, http_route)
~~~

`label_values` syntax is an example for Prometheus query variables; query editors and datasource types support differing query syntaxes. Verify real labels in Explore before creating variables.

### Measuring Variable Options

For each variable, record:

- Preview option count.
- Variable query duration.
- Refresh mode.
- Selected value count in test state.
- Whether Multi-value and Include All are enabled.
- What the `All` value actually interpolates to.
- Whether dropdown size degrades usability.

Do not merely write “variable loads fast/slow.” A 50,000-option dropdown can be both expensive to query and unusable even after the request completes.

## 4. Choosing Refresh Behavior Intentionally

Grafana query variables typically offer:

| Refresh | Behavior | When to Use |
|---|---|---|
| **Never** | Does not auto-refresh on dashboard load/time range change | Static/rarely changing lists updated through a separate workflow |
| **On dashboard load** | Re-queries when dashboard opens | Options must reflect fresh state upon opening |
| **On time range change** | Queries on dashboard load and when time range changes | Variable query genuinely depends on time range |

### Why Does Refresh Slow Loads Down?

If a dashboard has 7 sequentially dependent query variables, loading waits for parent options before issuing child variable queries. Picking `On dashboard load` runs those queries every open. Picking `On time range change` re-runs them whenever users adjust the time span, even though service/pod lists rarely depend on time range.

### Selection Rules

- `environment`/`cluster`/`namespace`/`service` rarely need time-range refresh unless queries depend on time range.
- `pod`/`route` can refresh on dashboard load if fresh lists are needed; consider caching or narrowing scope.
- Only variables containing time filters should use `On time range change`.
- Very large or slowly changing lists can use static/custom lists with an update process, or a lighter metadata source.
- Never set every variable to `On dashboard load` just to keep everything “always latest.”

### Before/After Measurement

| Case | Refresh Mode | Variable Queries per Load | Notes |
|---|---|---:|---|
| A | `On dashboard load` for all 7 variables | 7 | Baseline |
| B | Refresh only 3 genuinely dynamic variables | 3 | Compare load time |
| C | `pod`/`route` depend on `service`, not time | Refresh on load or parent change by design | Does not re-run when zooming time range |

This is an experimental matrix, not a guarantee that every version/plugin runs exact query counts; measure with Network/Query Inspector on your real instance.

## 5. Using Chained Variables to Narrow Options

Dependent variables (chained variables) restrict child dropdowns to values belonging to parent selections.

~~~text
environment
  └── cluster
       └── namespace
            └── service
                 ├── pod
                 └── route
~~~

Example without filtering:

~~~text
label_values(http_requests_total, pod)
~~~

can return every pod across all environments, clusters, and services.

Scoped:

~~~text
label_values(
  http_requests_total{
    environment="$environment",
    cluster=~"${cluster:regex}",
    namespace=~"${namespace:regex}",
    service_name=~"${service:regex}"
  },
  pod
)
~~~

### Chained Variables Are Not Free

If each variable query scans a huge metric, total cost remains high. Chained variables shrink returned option lists and downstream queries, yet each variable query itself still executes. You should:

1. Fetch options from lightweight, appropriate metrics/labels.
2. Filter by parent variables as early as possible.
3. Never turn raw paths/request IDs into dropdown options.
4. Avoid querying all values when users only need to select one service.
5. Measure execution time and option count per variable.
6. Verify that changing a parent updates children cleanly instead of leaving invalid stale selections.

## 6. Multi-Value and All Can Expand Queries Rapidly

Single variable:

~~~promql
http_requests_total{service_name="$service"}
~~~

When Multi-value is enabled, use a regex matcher and formatter:

~~~promql
http_requests_total{service_name=~"${service:regex}"}
~~~

When a user picks 20 services, the query matches the union of those 20 services. When selecting `All` with a custom All value of `.*`, the matcher can expand across every service in the datasource.

### Interpolation Rules

| Variable Config | Recommended PromQL Usage | Impact |
|---|---|---|
| Single value | `service_name="$service"` | One value |
| Multi-value | `service_name=~"${service:regex}"` | Multiple values |
| Include All, All = `.*` | `service_name=~"${service:regex}"` | Can match everything |
| Custom All = bounded value group | Matching regex | Scopes strictly to defined group |

Never use `=` with Multi-value when formatting can yield multiple values. Never build regex strings manually without escaping; use Grafana's formatters per query language.

### All Does Not Have to Mean All Data Everywhere

Define `All` explicitly per dashboard. For example, `All` for `cluster` should mean all clusters in the selected `environment`, not all clusters organization-wide. To enforce that, queries must retain environment/tenant matchers and backends must enforce authorization scope.

### Measure All States

1. Single: one service, one cluster.
2. Multi: 5 services, 3 clusters.
3. Large Multi: 20 services, 8 clusters.
4. All: every value in scope.
5. Custom: a predefined service group.

Record query duration, matched series, response bytes, and panel render time per state. **Treat `All` as its own workload**, never assuming it behaves like selecting a single option.

## 7. Why Many Options Make UX Sluggish

A variable with thousands of options incurs cost across multiple stages:

- Backend must query label values/metadata.
- Grafana must receive, process, and ship the list to the browser.
- The dropdown must search, filter, and render items.
- Users struggle to pick right entries, especially with long or similar names.
- When used across many panels, changing selection triggers a wave of queries.

### Variable Metrics to Measure

| Quantity | Unit | Meaning |
|---|---|---|
| `option_count` | options | List size |
| `variable_query_duration` | ms/s | Time to fetch options |
| `variable_response_bytes` | bytes | Option payload transferred |
| `refresh_count` | runs/dashboard load | Frequency variable query executes |
| `selected_value_count` | values | Active selected values |
| `downstream_query_count` | queries | Panel queries impacted on variable change |

Grafana does not necessarily expose all of these on a single screen. Combine Query Inspector, browser Network/Performance, and backend telemetry.

### Internal Governance Thresholds

You can start with a lab budget:

| Option Count | Reference Tier | Action |
|---:|---|---|
| Under 50 | Small | Dropdowns usually feel snappy |
| 50–500 | Medium | Chained filters, search, check refresh |
| 500–2,000 | Large | Narrow scope, consider alternative selectors |
| Over 2,000 | Very large | Avoid loading all upfront; use scoped lookups or drilldown UI |

These are **lab reference thresholds**, not hard Grafana limits. Browsers, versions, datasources, label lengths, and variable counts alter practical limits. Set SLOs/thresholds from deployment measurements.

## 8. Time-Series Cardinality: Every Series Is a Label Combination

In Prometheus, each time series is uniquely identified by metric name plus its label/value pairs. Adding a label with many values multiplies series exponentially when combined with existing labels.

~~~text
http_requests_total{service="checkout",pod="checkout-7d9f",route="/orders/{id}",method="GET",status="200"}
http_requests_total{service="checkout",pod="checkout-7d9f",route="/orders/{id}",method="GET",status="500"}
~~~

These two lines are two separate series because the `status` label value differs.

### High-Cardinality Risk Labels

- `request_id`, `trace_id`, `user_id`, `session_id`.
- Raw URLs with dynamic IDs like `/orders/938472` instead of normalized `/orders/{order_id}`.
- Full SQL statements or dynamic error messages.
- Rapidly churning pod/container IDs if used outside bounded scopes.
- Labels combining arbitrary user-supplied strings.

Never put near-unique per-request identifiers into Prometheus labels merely for dashboard filtering convenience. Use logs/traces for those identifiers.

### Measuring Cardinality at the Backend

Use Prometheus UI/TSDB status or compatible admin tools to view series counts and label distributions. Some backends expose metrics such as `prometheus_tsdb_head_series`; exact names/availability vary across Prometheus-compatible services, Mimir, or Thanos. Verify actual backend metrics before putting them on monitoring dashboards.

### Distinguish Input vs. Output Series

- **Input series:** all series matched by the selector prior to aggregation.
- **Output series:** series remaining after the query finishes and returns results.
- **Rendered series:** series actually drawn by the visualization.

One query can read 100,000 input series, aggregate down to 10 output series, and draw 10 lines. A clean-looking chart **does not prove the backend processed only 10 series**.

## 9. Estimating Query Volume

For range queries, returned sample count can be estimated:

~~~text
steps ≈ (time_range / query_step) + 1
returned_samples ≈ output_series × steps
~~~

Example:

~~~text
Time range: 24h = 86,400 seconds
Step:       60s
Output series: 500

Steps ≈ 86,400 / 60 + 1 = 1,441
Samples ≈ 500 × 1,441 = 720,500
~~~

This estimates output points, **not the samples the backend must read**. Queries with `rate`, joins, subqueries, or aggregations read/evaluate far more samples than they return.

### Per-Panel Estimates

| Panel | Output Series | Steps | Approx. Samples |
|---|---:|---:|---:|
| Service RPS | 20 | 720 | 14,400 |
| Instance RPS | 800 | 720 | 576,000 |
| Route latency | 2,000 | 720 | 1,440,000 |
| Error ratio by status | 120 | 720 | 86,400 |
| **Total** | **2,940** | **720** | **2,116,800** |

Do not add sample counts from panels with different query ranges/steps as though they shared identical backend cost; use this table to screen workloads and locate panels needing deep profiling.

### Query Fan-Out

If a dashboard has 18 panels averaging 1.5 queries per panel:

~~~text
18 × 1.5 = 27 panel queries / dashboard load
~~~

With 40 concurrent viewers refreshing every 30 seconds, theoretical load reaches:

~~~text
40 × 27 / 30 = 36 query requests/second
~~~

This excludes variable queries, retries, alerting, cache hits, request batching, or optimizations. Use it as an initial sizing estimate; measure real requests on Grafana/backends.

## 10. Reproducible Baseline Measurements

One random measurement is insufficient for conclusions. Fix conditions:

- Grafana version, browser, and window dimensions.
- Dashboard UID and revision.
- Datasource UIDs, backend version, and dataset.
- Time range, timezone, refresh interval.
- Every variable's value, including Single/Multi/All state.
- Enabled panels, query targets, and transformations.
- Cache state (cold/warm) if controllable.
- Concurrent users and refresh cadence.

### Baseline Procedure

1. Open the dashboard at the selected time range.
2. Wait for variables to finish and record option counts.
3. Record dashboard load time until the last panel finishes.
4. Pick the slowest panel and open Query Inspector.
5. Record Query, Stats, returned rows/series, and bytes.
6. Repeat 5–10 times if workloads fluctuate; report median and p95 instead of just the fastest run.
7. Re-run with warm cache and document conditions clearly.
8. Change a single factor and re-run the identical test suite.
9. Compare both speed and numerical outputs; fast queries with wrong scope are never valid optimizations.

### Sample Baseline Table

| Run | Variable State | Max Options | Dashboard Load | Panel Query p95 | Response Size | Browser Memory |
|---|---|---:|---:|---:|---:|---:|
| 1 | Single | 4,000 | 4.2s | 1.1s | 3.2 MB | 380 MB |
| 2 | Multi 5 | 4,000 | 5.4s | 1.8s | 6.8 MB | 420 MB |
| 3 | Multi 20 | 4,000 | 8.9s | 3.9s | 18 MB | 610 MB |
| 4 | All | 4,000 | 16.5s | 9.2s | 52 MB | 980 MB |

Numbers are **hypothetical illustrative data**, not a Grafana benchmark. Also log concurrency and cache state for reproducibility.

## 11. Measuring Variable Queries Separately from Panel Queries

Variable queries typically execute during initialization or refresh. They can block dashboard startup while option lists resolve.

### How to Inspect

1. Open dashboard Settings → Variables.
2. Select each variable and click Preview values.
3. Record option count and query.
4. Watch browser Network during dashboard load; identify variable/metadata query requests where visible.
5. Use Query Inspector/Explore to re-run equivalent queries under identical conditions.
6. Compare timings when scoped by `environment`, `cluster`, `namespace`, and `service`.
7. Check refresh modes and execution counts upon changing time range/parent variables.

### Sample Inventory

| Variable | Query Scope | Options | Duration | Refresh | Multi/All |
|---|---|---:|---:|---|---|
| environment | global | 3 | 40ms | Never | Single |
| cluster | environment | 8 | 80ms | On load | Multi |
| namespace | cluster | 40 | 110ms | On load | Multi |
| service | namespace | 120 | 180ms | On load | Multi |
| pod | service | 4,000 | 1.8s | On load | Multi |
| route | service | 2,500 | 2.4s | On load | Multi |

Hypothetical lab numbers. When `route`/`pod` variables dominate load time and payloads, reconsider fetching all options before the user even selects a service.

### Avoid Expensive Variable Queries

- Never run unscoped `label_values(metric, label)` on a metric with millions of series.
- Pull options only from stable metrics/labels, avoiding sparse or needlessly high-cardinality metrics.
- Use chained variables to narrow scope.
- Enable time-range refresh only when queries truly depend on time range.
- Use custom lists when catalogs are small, stable, and maintained by an owner.
- When selecting from tens of thousands of objects, consider dedicated UI search/lookup or tiered drilldown.

## 12. Query Inspector: Inspecting Exact Requests and Results

In the panel editor, open **Query inspector** (or Inspect → Query/Stats depending on Grafana version). Helpful tabs:

| Tab | Information | Used For |
|---|---|---|
| Query | Post-interpolation query, time range, step, and request | Verifying variables and macros |
| Data/JSON | Raw responses/data frames | Counting series/rows/fields, inspecting values |
| Stats | Duration, query count, row count, response size per datasource support | Comparing query performance |
| Error | Execution errors if any | Separating syntax, timeouts, and permissions |

### Reading the Query Tab

Check:

- What duration did `$__rate_interval` resolve to?
- Do `$__interval`/step match time range and panel width?
- Did `${service:regex}` interpolate into a properly scoped regex?
- Did `All` drop `environment`/`cluster` matchers?
- Are unneeded queries still running on hidden panels?
- Does the query use overly long ranges or overly broad selectors?

### Reading the Stats Tab

Record:

- Query duration.
- Sent query count.
- Returned rows/series.
- Response size or bytes if displayed by datasource/Inspector.
- Backend time relative to total dashboard time.

Field names and granularity vary across datasources/plugins/Grafana versions. If a metric is absent, record N/A and gather it from backend telemetry rather than inferring series counts solely from row counts.

### Comparing Raw Data Against the Panel

If a panel plots only 10 lines, confirm in Query/JSON that it actually received 10 output series. Transformations can shrink rows after the backend already returned massive datasets; never judge query cost by the final visual alone.

## 13. Browser Performance: Separating Slow Queries from Slow Rendering

When Query Inspector shows fast query completion yet the dashboard feels slow, inspect browser behavior:

- Network: which requests take longest, which payloads are largest.
- Performance: main-thread work, scripting, layout, and rendering.
- Memory: heap/RAM growth when opening panels with many series/table rows.
- Console: plugin, transform, or rendering errors.
- Panel count: concurrent visualizations on screen.

### Diagnostic Symptoms

| Symptom | Possible Cause |
|---|---|
| Backend requests slow, browser waits | Query/backend/queue |
| Fast requests yet panels appear late | Data frame processing or rendering |
| Dropdowns slow ahead of panels | Variable options/refresh |
| High browser CPU opening tables | Excess rows/columns or transforms |
| Switching to All freezes the page | Output series/points or downstream query fan-out |
| Reopening dashboard is faster | Query/result caching likely hitting |

Never treat browser memory as an absolute metric across different machines. Compare on the same device/browser, viewport, and test suite.

## 14. Measuring Caching Effectiveness

Grafana may cache query results depending on datasource, caching config, and query type. For time-series queries, cache keys typically rely on datasource instance, query, and interval-rounded time range; TTL and mechanics depend on configuration.

### Testing Method

1. Record an initial load (cold or cache miss where identifiable).
2. Reload with identical dashboard/time range/queries.
3. Measure request count, response duration, and backend load.
4. Nudge a variable or time range slightly.
5. Check whether caching still hits.
6. Edit the query while keeping dashboard UID to observe cache key changes.
7. Record actual TTL and datasource/cache policies.

### Cache Caveats

- Caching can cut load without fixing bad query cardinality.
- Relative time ranges slide; Grafana may round intervals for reuse depending on query type.
- Non-time-series queries such as width-independent table/SQL queries cache differently.
- When near-realtime freshness is needed, overly long TTLs show stale figures.
- Never assume all Prometheus/Loki/Tempo plugins or deployments share identical caching behavior.

**A cache hit does not prove a query is optimized.** Measure both cold and warm paths, and verify data accuracy/freshness.

## 15. Optimizing PromQL Under High Series Counts

Start with clearly scoped selectors, then aggregate down to the exact granularity the dashboard needs to display.

### High-Dimensional Detailed Query

~~~promql
sum by (service_name, pod, http_route, method, status_code) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

This preserves many dimensions. With many pods, routes, methods, and status codes, output series explode fast.

### Service-Level Overview Query

~~~promql
sum by (service_name) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

This returns one series per service post-aggregation. Great for overviews, though unable to drill down by pod/route once those labels are dropped.

### Key Principles

1. Constrain `environment`, `cluster`, `namespace`, and `service` inside selectors.
2. Keep only labels required for panel goals.
3. Aggregate at the backend before sending large results to the browser.
4. Use dashboard variables to scope queries, avoiding `All` as default if scope is wide.
5. Never group by raw URLs, user IDs, request IDs, trace IDs, or error messages.
6. Use Top-N to cap displayed series where appropriate.
7. Never treat Top-N as the sole mechanism to lower input scan cost.

### Limits of `topk`

~~~promql
topk(
  10,
  sum by (service_name) (
    rate(http_requests_total[$__rate_interval])
  )
)
~~~

Returns at most 10 service series, keeping panels tidy. However, Prometheus still evaluates the expression over all matching input series before selecting the Top 10. Top-N cuts output and render cost; it **does not automatically guarantee** a matching drop in backend read/evaluation work.

### Computing Error Ratio Accurately

~~~promql
100 *
sum by (service_name) (
  rate(http_requests_total{status_code=~"5.."}[$__rate_interval])
)
/
sum by (service_name) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Divide summed errors by summed requests per service. Avoid unweighted averages of per-pod error ratios; a low-traffic pod would receive equal weight to a high-traffic pod under naive averaging.

## 16. Using `$__rate_interval`, `$__interval`, and Min Step Properly

Grafana calculates `$__rate_interval` using:

~~~text
max($__interval + scrape_interval, 4 × scrape_interval)
~~~

where scrape interval comes from per-query Min step if configured, otherwise from the datasource's Scrape interval setting. Match Grafana's scrape interval setting to Prometheus's real scrape interval.

### Why Not Use One Fixed Window Across All Dashboards?

- `[1m]` can be too short when scrape interval is 60s.
- `[5m]` may fit one system yet over-smooth or miss requirements in another.
- `$__interval` depends on time range and panel width; using it directly in `rate()` can create windows that are too small.
- Narrow panels compute different intervals than wide panels; identical queries can behave differently across layouts.

### Example

~~~promql
sum by (service_name) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Check Query Inspector to see what span the macro resolved to. If gaps or unexpected shifts appear:

1. Compare real scrape interval against datasource interval settings.
2. Inspect query Min step.
3. Inspect time range and panel width.
4. Compare Edit mode against dashboard view mode.
5. Set Min step explicitly only after defining desired data resolution.

### Recording Rules

Never use `$__rate_interval` in Prometheus recording rules. Recording rules evaluate on backend schedules lacking dashboard panel widths or time ranges; pick explicit fixed windows matched to scrape/evaluation intervals, e.g., `[5m]` by design.

## 17. Max Data Points, Min Interval, and Time Range

Grafana Query options can cap data points and set Min interval/Min step. These tune **resolution**, without replacing proper aggregation.

| Setting | Impact | When to Use |
|---|---|---|
| Max data points | Caps returned points per series if datasource supports | Long-range panels whose resolution exceeds pixel needs |
| Min interval / Min step | Sets floor on query step | Multi-day/week overviews to avoid overly dense queries |
| Query interval | Time spacing when aggregating data | Queries grouping/resampling over time |
| Dashboard time range | Total span queried | Bounded to match panel intent |

### Estimation

With a 7-day range and ~1,000 Max data points:

~~~text
7 days / 1,000 ≈ 10 minutes per step
~~~

Grafana adjusts per panel width and interval alignment. This estimates resolution; check Query Inspector for the exact step sent.

### Choose Resolution per Question

- 30-day overview: 5m/15m or matching resolution suffices to show trends.
- 30-minute incident review: smaller step needed to catch spikes.
- SLO burn-rate: step and rate window must align with SLO definitions.
- Current Stat panel: instant query works when matching intent, avoiding long range queries.
- Heatmaps/histograms: keep bucket/series structure intact; never drop resolution arbitrarily and distort meaning.

### Avoid Both Extremes

- Max data points too high: ships excessive samples and slows rendering beyond what panels can visibly plot.
- Min interval too large: brief spikes vanish or trends get overly smoothed.

Always weigh output and resolution against operational needs.

## 18. Controlling Panel Counts, Queries, and Refresh

Each panel can carry multiple targets, expressions, or transformations. A 30-panel dashboard with 2 queries each generates at least 60 query targets on load, before variables and repeated panels.

### Fan-Out Matrix

| Component | Count | Queries/Refresh | Total |
|---|---:|---:|---:|
| Query variables | 6 | 1 | 6 |
| Stat panels | 8 | 1 | 8 |
| Time series panels | 12 | 2 | 24 |
| Tables | 4 | 3 | 12 |
| Logs panels | 2 | 1 | 2 |
| **Total** | **32 panels + 6 vars** |  | **52** |

Table illustrates one load. Repeated panels, hidden panels, panel-specific refreshes, and plugin mechanics alter actual request counts.

### Ways to Cut Fan-Out

- Drop duplicate panels or display only when needed.
- Use collapsible rows for deep investigation sections; verify query behavior when collapsed per version.
- Avoid multiple query targets when a single aggregated query returns all needed fields.
- Use dashboard links to detail pages instead of loading everything on overviews.
- Slow auto-refresh on non-realtime dashboards.
- Skip unnecessary variable refreshes.
- Keep overview panels lean and move pod/route/logs/traces to detail dashboards.
- Audit repeated panels: repeating across 50 pods triggers severe query fan-out.

### Concurrency Math

With 50 concurrent viewers and 52 query targets per load:

~~~text
50 × 52 = 2,600 query target executions
~~~

If everyone refreshes every 30 seconds, theoretical average rate hits:

~~~text
2,600 / 30 ≈ 86.7 query executions/second
~~~

Excluding caching, deduplication, cancellation, batching, and query scheduling. Measure reality on Grafana/backends and test under projected concurrent viewer counts.

## 19. Transformations: Cut Data Before or After Transfer?

Grafana transformations operate on data frames returned by datasources. They help join, rename, reduce, calculate, and organize fields, yet **do not inherently lower backend cost**.

### Example Pipeline

~~~text
Prometheus query A: requests by pod
Prometheus query B: errors by pod
  → Join by pod
  → Add field calculation: errors / requests
  → Organize fields
  → Table
~~~

If A and B each return 20,000 rows, the browser downloads and joins huge frames. If the backend can compute the ratio directly and return one aggregated query, that path is far lighter.

### When Are Transformations Reasonable?

- Combining two datasources the backend cannot join natively.
- Formatting/renaming fields for tables.
- Computing derived fields over small result sets.
- Trimming fields/rows after queries are already well-scoped.
- Reshaping small payloads for visualization.

### When Should Logic Move to the Backend?

- Joining tens of thousands of rows in the browser.
- Computing aggregates easily handled by PromQL/recording rules.
- Sorting/Top-N after downloading full datasets.
- Reducing large series client-side when the backend supports aggregation.
- Heavy expressions repeated across multiple dashboards.

### Measuring Transformations

In Query Inspector Data/JSON:

1. Record rows/series returned by the datasource.
2. Record field counts before/after transforms if visible.
3. Compare query duration against panel completion time.
4. Disable a transformation in a lab copy to compare.
5. Confirm semantics, labels, and Data links remain intact.

Never delete a transformation just for speed if it alters numerical meaning.

## 20. Logs and Traces Can Also Weigh Down Dashboards

### Loki

A Logs panel can return thousands of log lines. Scope by environment/service/pod, bound time ranges, and set direction and line limits matching the goal. JSON/regex parsing across large volumes raises backend and processing costs. Avoid querying raw logs when an overview only needs error counts or rates.

Scoped query example:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}"}
  |= "error"
~~~

For error trends, use suitable metrics or log-derived metrics instead of pulling all raw log lines onto overview dashboards. Ensure parsing pipelines never turn high-cardinality fields into stream labels.

### Tempo

Trace searches return huge span/trace volumes when filters are broad and time ranges are long. Bound service, operation, namespace, and time window; pivot via exemplar/trace ID from specific points when diving deep. Never query all traces across every service for 30 days on overview pages.

### Linking the Three Signals

- Overview: aggregated metrics, few series.
- Service detail: metrics by instance/operation, optionally Top-N.
- Incident investigation: logs/traces scoped to exact time range and service.

Preserve `environment`, `cluster`, `service`, and time range across drilldown links so detail dashboards never accidentally query the entire fleet.

## 21. Observing Prometheus and Datasource Backends

Dashboard performance must be cross-checked against backends. Measuring solely in the browser cannot tell whether time was spent in Grafana, queues, proxies, or Prometheus.

### Telemetry Sources

| Source | Metrics to Collect | Purpose |
|---|---|---|
| Grafana Query Inspector | Duration, query count, rows/response size | Compare individual panels |
| Browser Network | Request duration, payload bytes, waterfall | See serialization vs. parallel wait |
| Grafana server telemetry/logs | Datasource proxy requests, errors, queues/timeouts if exposed | Isolate proxy/server stages |
| Prometheus | Query duration, concurrency, samples/series, TSDB head series if exposed | Isolate engine/cardinality |
| Mimir/Thanos or compatible backend | Query frontend/engine latency, split/shard, caches, limits | Measure distributed backends |
| Loki | Query frontend/querier duration, bytes/lines/chunks, limits | Measure log queries |
| Tempo | Search duration, scanned spans/blocks, result counts, limits | Measure trace searches |

Metric/field names and observability vary by backend/version. Use only metrics actually exposed and verified via Explore/metrics endpoints; never assume every Prometheus-compatible service emits identical metric sets.

### Internal Prometheus Metric Examples

Some deployments expose TSDB/query-engine metrics such as:

- `prometheus_tsdb_head_series`: active series count in the head block in supported versions.
- `prometheus_engine_query_duration_seconds`: query execution duration distribution where exposed.
- `prometheus_engine_queries`: active running queries if exposed in the deployment.

Exact metric names may vary or be disabled across versions. Never treat them as the sole basis for dashboard SLIs; cross-check real backend query logs and metrics.

### Query Logs

Where backends support query logging, enable it in labs or per operational procedures to pinpoint:

- Slowest queries.
- Queries scanning the most samples/series.
- Which users/dashboards generate load.
- Repeated queries from refreshes or variable options.

Query logs can contain query strings, label values, and identifiers. Protect logs under data governance policies and keep tokens/PII out of queries and labels.

## 22. Setting a Performance Budget

Important dashboards should carry measurable thresholds rather than vague goals like “opens fast.”

### Illustrative Lab Budget

| Metric | Reference Target | How Measured |
|---|---|---|
| Dashboard ready p95 | ≤ 5s | Browser timing, fixed viewport |
| Largest variable options | ≤ 500 | Preview/response |
| Variable query p95 | ≤ 500ms | Query timing |
| Panel query p95 | ≤ 1.5s | Query Inspector Stats |
| Panel output series | ≤ 100 on overview | Query Inspector Data |
| Panel response size | ≤ 2 MB | Inspector/Network |
| Dashboard query targets | ≤ 30 per load | Network/Inspector |
| Browser memory delta | ≤ 200 MB | Browser Performance/Memory |
| Timeout/error rate | 0 in steady test | Grafana/backend logs |

These are **illustrative lab targets**, not Grafana defaults or official SLAs. Large dashboards, distributed backends, and realtime workflows may require distinct budgets. Teams must set targets matching their users, hardware, data, and criticality.

### How to Set Sound Budgets

1. Measure real baselines on production-like datasets.
2. Track p50/p95 and error rates rather than medians alone.
3. Set separate budgets for dashboard load, variable queries, and panel queries.
4. Record concurrency, time range, cache state, and browser.
5. Separate overview budgets from deep-dive dashboards.
6. Alert on sustained budget breaches rather than isolated spikes.
7. Never hit budgets by compromising accuracy or dropping critical data without owner approval.

## 23. Tiered Stress-Testing Methodology

Never start with `All` across full production. Use lab or staging datasets with controlled cardinality.

### Test Tiers

| Tier | Variable State | Time Range | Goal |
|---|---|---|---|
| L0 | Single service/pod | 15m | Measure small baseline |
| L1 | Single service, All pods | 1h | Measure instance cardinality |
| L2 | Multi 5 services | 6h | Measure multi-selection |
| L3 | Multi 20 services, All routes | 24h | Measure high cardinality |
| L4 | All services/clusters | 7d | Measure workload limits |
| L5 | L3/L4 with multiple viewers | 1h/24h | Measure concurrency and refresh |

### Variable Matrix

| Scenario | environment | cluster | service | pod | route |
|---|---|---|---|---|---|
| S1 | production | prod-a | checkout | 1 | 1 |
| S2 | production | prod-a | checkout | All | All |
| S3 | production | 3 clusters | 5 services | All | 10 routes |
| S4 | production | All | All | All | All |
| S5 | staging | stg-a | payment | All | All |

Selections are simulated; run S4 only when lab/staging infrastructure is sized for that workload.

### What Every Test Must Record

- Variable option counts and refresh durations.
- Selected values, `All` states, and query interpolations.
- Dashboard load p50/p95.
- Query counts and panel query p50/p95.
- Output series/rows, points, and response bytes.
- Backend CPU/memory/concurrency/timeouts if measurable.
- Browser CPU/memory and render completion.
- Query accuracy, data scope, and No data/errors.

### Controlling Test Conditions

- Use the same browser/viewport.
- Hold time range, datasource, and dataset constant when comparing.
- Separate cold-cache and warm-cache runs.
- Keep auto-refresh unchanged across comparative runs.
- Test identical concurrent user counts and time windows.
- Repeat trials and report median/p95.
- If shared non-lab backends are busy, postpone stress tests rather than impacting other workloads.

## 24. Lab Exercise: Measuring Dashboards from 3 Options to Thousands of Series

**Context:** Grafana plus Prometheus or compatible backend with request metrics by service/pod/route/status. Optionally add Loki/Tempo for Logs/Traces checks. Use approved lab or staging data. Never trigger cardinality explosions in production.

### Phase A — Setup and Baseline

1. Record Grafana version, datasource UID, backend version, and scrape interval.
2. Create a lab dashboard with variables `environment`, `cluster`, `namespace`, `service`, `pod`, `route`.
3. Pick one low-pod-count service for baseline.
4. Add an RPS panel aggregated by `service`.
5. Add an RPS panel by `pod`.
6. Add a request rate panel by `route`/`status`.
7. Open Query Inspector; record Query/Data/Stats.
8. Record time range, step, output series, response bytes, and durations.
9. Record browser load time and memory before/after.
10. Repeat baseline 5 times; record median and p95.

### Phase B — Measure Variable Options

11. Open each variable and click Preview values.
12. Record option counts and query durations.
13. Record current refresh modes.
14. Enable `On dashboard load` on a lab variable; re-measure request count and load time.
15. Enable `On time range change` on a time-filtered variable; shift time range and count re-runs.
16. Switch `pod` to a chained query depending on `service`.
17. Compare option counts and response durations.
18. Note which variable consumes the most time.

### Phase C — Measure Single/Multi/All

19. Select one service, one pod; run test L0.
20. Select All pods for that service; run L1.
21. Select 5 services; run L2.
22. Select 20 services/All routes if lab data allows; run L3.
23. Select All across all variables only if lab-approved; run L4.
24. Inspect interpolated queries and verify `environment`/`cluster` matchers stay intact.
25. Compare output series, steps, samples, bytes, and p95.
26. Confirm No data/zero and query errors are not misinterpreted.

### Phase D — Optimize Queries and Resolution

27. Compare `group by service` against `group by service/pod/route/status`.
28. Drop unneeded labels on overviews; measure output series and response size.
29. Add Top-N to ranked tables; note output shrinks while backend inputs still require processing.
30. Use `$__rate_interval` and confirm scrape interval accuracy.
31. Raise Min step for multi-day overviews; compare resolution.
32. Cap Max data points and measure bytes/render.
33. Test a recording rule for a repeated expression if lab supports it.
34. Compare cold/warm caches if query caching exists.
35. Confirm before/after numerical meaning stayed unchanged.

### Phase E — Panels, Transformations, and Concurrency

36. Count panels/query targets on the dashboard.
37. Temporarily hide or offload detail panels to another dashboard; measure query fan-out.
38. Compare browser Join over large data against backend aggregation.
39. Open the dashboard across multiple tabs or approved test viewers.
40. Run L3 at the lab's target viewer count.
41. Record backend query concurrency, timeouts, and browser memory.
42. Lengthen refresh interval and measure requests/s reduction.
43. If Loki/Tempo exist, test bounded log lines/spans over tight scope and time range.

### Phase F — Report and Acceptance

44. Compile baseline and optimized metrics in one table.
45. Identify the top three contributors to slowness.
46. Propose variable refresh/scope changes.
47. Propose suitable query aggregations/recording rules.
48. Identify which panels belong on drilldown dashboards.
49. Re-run correctness, data scope, and time range checks.
50. Document performance budget, test limits, and follow-up monitoring items.

### Evidence to Submit

| Evidence | Criteria |
|---|---|
| Dashboard variable inventory | Options, queries, refresh modes, Multi/All |
| Query Inspector | Interpolated queries, steps, Stats, responses |
| Cardinality measurement | Input/output series, steps, samples |
| Browser measurement | Load time, CPU/memory, network |
| Baseline vs. optimized | Matching conditions, p50/p95 included |
| Query correctness | Intact semantics and proper scope |
| Stress test matrix | L0–L5, concurrency, and cache state |
| Backend observation | Query durations/limits/series if exposed |
| Final budget | Targets and measurement methods defined |
| Limitations | Unavailable metrics/backend features noted clearly |

Steps 33–35, 43, and backend-specific measurements apply only where lab privileges/setup allow; otherwise record `NOT AVAILABLE` instead of guessing.

## 25. Troubleshooting: Slow Dashboards or Resource Exhaustion

| Symptom | Possible Cause | Action |
|---|---|---|
| Dashboard slow before panels start | Many query variables or huge option lists | Measure variables individually, chain/scope, fix refresh |
| Pod dropdown loads thousands of options | Query fetches all pods | Chain on service/namespace, tiered lookup |
| Changing time range reloads dropdowns | Variable set to refresh on time range change | Use only when query depends on time range |
| Selecting Multi slows queries | Many selected values widen selectors | Cap selections, aggregate, test workload |
| All causes backend timeouts | Overly broad selector/high cardinality | Scope environment/cluster/service, split dashboards |
| Panel plots few series yet query is slow | Backend processes huge input series pre-aggregation | Narrow selectors, recording rules, query design |
| Topk cuts lines yet query stays slow | Backend still evaluates candidate set | Filter inputs, recording rules, pre-aggregate |
| Time series shows gaps after resolution edit | Mismatched min step/scrape interval/rate window | Check `$__rate_interval` and Query Inspector |
| Slow queries on long ranges | High steps/samples and series | Raise Min step, lower Max data points, bound range |
| Panel sluggish despite fast query | Transforms/render/browser | Check Network/Performance, cut rows/series |
| Table lags on open | Excess rows/fields | Filter, limit, top-N, drilldown |
| Variable preview fast yet dashboard load slow | Multiple variables running concurrently or sequentially | Inspect Network/waterfall and refresh |
| Dashboard reload faster than first open | Cache hit | Measure cold/warm, verify freshness |
| Query variables fire too often | Unneeded On dashboard load / time range change | Pick appropriate refresh modes |
| High browser memory | Too many points/series/log lines | Cut output and panel count |
| High Prometheus query duration | High cardinality/input scans or costly expressions | Aggregate, selectors, recording rules |
| Loki logs panel too heavy | Broad time range/excess raw lines | Scope labels, limit lines, metricize overviews |
| Tempo search timeout | Wide search, many spans/long range | Filter service/operation and narrow range |
| Dashboard has many repeated panels | Each repetition adds load | Cut options/repetitions, move to detail |
| Many viewers overload backend | Query fan-out × concurrency × refresh | Cache if suitable, slower refresh, precompute |
| Small response yet panel lags | Transformations or browser render | Isolate stages, reduce transforms/visual elements |
| Series count climbs abnormally | Dynamic labels/cardinality drift | Locate offending label, normalize instrumentation |

### Diagnostic Order

1. Determine whether delay sits in variables, backend queries, transfer, transforms, or browser.
2. Inspect variable options and post-interpolation queries.
3. Measure input/output series and query steps.
4. Narrow selectors and pick proper aggregations.
5. Tune resolution/time range.
6. Cut query fan-out/refresh.
7. Re-measure against identical baseline while checking correctness.

## 26. Performance Measurement Report Template

~~~text
Dashboard title / UID: [title / UID]
Grafana version: [version]
Datasource UIDs: [Prometheus / Loki / Tempo]
Backend version: [version]
Browser + viewport: [browser / size]
Test dataset: [lab/staging]
Time range: [from/to]
Refresh interval: [interval]
Concurrent viewers: [count]
Cache state: [cold/warm/unknown]

Variables:
  environment: [options / selected / refresh]
  cluster: [options / selected / refresh]
  namespace: [options / selected / refresh]
  service: [options / selected / refresh]
  pod: [options / selected / refresh]
  route: [options / selected / refresh]

Baseline:
  dashboard load p50/p95: [values]
  variable load p50/p95: [values]
  panel query p50/p95: [values]
  panel query count: [count]
  input/output series: [counts]
  query steps/samples: [counts]
  response bytes: [bytes]
  browser CPU/memory: [values]
  backend concurrency/timeout: [values]

Optimization:
  changes: [variables / query / resolution / panel count]
  before vs after: [measurements]
  correctness test: [PASS/FAIL]
  data scope test: [PASS/FAIL]
  regression test: [PASS/FAIL]

Budget:
  dashboard p95: [target]
  variable options/query: [target]
  panel query p95: [target]
  output series/response size: [target]

Limitations / open issues: [details]
Owner / reviewed at: [team / date]
~~~

This template is a lab reporting form. Never include tokens, sensitive raw log lines, or personal data in evidence.

## 27. Self-Check Questions

1. How do variable options and time-series cardinality differ?
2. Why can a variable with few options still trigger a query returning many series?
3. What components uniquely identify a time series?
4. Why are `request_id`/`trace_id` unsuitable as Prometheus labels?
5. At which stage do chained variables reduce workload, and why are they not free?
6. When should you use `On dashboard load` vs. `On time range change`?
7. How should multi-value variables be interpolated in PromQL?
8. How can `All` with regex `.*` expand query scope?
9. Why are variable defaults not data authorization?
10. Distinguish input series, output series, and rendered series.
11. Why can a panel plotting just 10 series still make Prometheus process massive data?
12. How do you estimate returned samples from output series and query steps?
13. Why does query fan-out grow with many panels and targets?
14. Does `topk` limit input scanning or only output?
15. When should recording rules be used?
16. Which values does `$__rate_interval` depend on?
17. Why should datasource scrape interval match the actual scrape interval?
18. How do Max data points and Min step affect resolution?
19. Why can setting Min step too high hide spikes?
20. What do Query Inspector's Query/Data/Stats tabs help identify?
21. How do you distinguish a slow backend from slow browser rendering?
22. Where do transformations execute, and when should logic move to Prometheus?
23. Why does a cache hit not prove a query is optimized?
24. What should be measured when testing Single/Multi/All?
25. How do you estimate query requests/second from viewers, queries, and refresh?
26. When should Logs/Traces live on detail dashboards instead of overviews?
27. Why are response bytes and browser memory important metrics?
28. Which conditions must stay constant in a reproducible baseline?
29. Why compare p50/p95 across multiple runs?
30. Which conditions must PASS before accepting dashboard optimizations?

## 28. Pre-Release Checklist for Multi-Variable, High-Cardinality Dashboards

1. **Variable inventory:** record options, queries, refresh modes, and selected counts.
2. **Scope variables:** child variables depend on parents; avoid loading all pods/routes upfront.
3. **Refresh:** disable time-range refresh if queries do not depend on time.
4. **Multi-value/All:** use proper formatters; inspect interpolated regexes and scope.
5. **Variable UX:** large dropdowns support search/drilldown without fetching tens of thousands of options needlessly.
6. **Cardinality:** measure input/output/rendered series instead of inferring from option counts.
7. **Label hygiene:** never group by raw URLs, request IDs, trace IDs, or user IDs.
8. **PromQL:** narrow selectors, right-level aggregation, recording rules for heavy repeated queries.
9. **Top-N:** use to limit output/rendering without treating it as an input filter substitute.
10. **Rate interval:** accurate scrape interval; inspect `$__rate_interval` in Query Inspector.
11. **Resolution:** Max data points/Min step match time range and observation goals.
12. **Query fan-out:** count panels, targets, variables, and repeated panels.
13. **Refresh/concurrency:** test projected concurrent users and refresh cadences.
14. **Transformations:** check row counts before/after; avoid joining oversized data in the browser.
15. **Browser:** measure Network, CPU, memory, and render times.
16. **Caching:** measure cold/warm, TTL, and freshness.
17. **Loki:** scope logs, cap time range/lines, and keep stream label cardinality sensible.
18. **Tempo:** filter service/operation/time; avoid fleet-wide trace searches.
19. **Backend:** measure query duration, limits, and series/samples if exposed.
20. **Correctness:** optimization never breaks SLIs/SLOs, aggregations, or data scope.
21. **Baseline:** identical versions, dataset, time range, browser, cache state, and concurrency.
22. **Report:** log p50/p95, response bytes, series, query counts, and limitations.
23. **Budget:** performance targets defined for overviews and investigative dashboards.
24. **Regression:** re-run the Single/Multi/All matrix before publishing.

**Key Takeaways:** A dashboard with many variables and high series counts must be measured along both axes: **the cost of querying/selecting variable options** and **the cost of querying/rendering time series**. Use variables to narrow scope, aggregations and recording rules to trim repeated workloads, Min step/Max data points to tune resolution, and measure Query Inspector, backend, and browser together. Declare optimization successful only when the dashboard is faster **and** metrics, time ranges, access controls, and logs/traces links remain accurate.

### Official References

- [Grafana — Add template variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/).
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).
- [Grafana — Prometheus query editor and high-cardinality queries](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/).
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/).
- [Grafana — Query inspector in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/).
- [Grafana — Panel inspector and query performance](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/).
- [Grafana — Prometheus data source configuration and interval behavior](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/).
- [Grafana — Data source caching](https://grafana.com/docs/grafana/latest/administration/data-source-management/).
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/).
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).
- [Grafana Loki — Log queries](https://grafana.com/docs/loki/latest/query/log_queries/).
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/).
