# Reading Results, Statistics, and Errors via Inspector

## 1. Why learn to read Query Inspector?

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners use Grafana to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible data sources. Alongside Explore, panels, variables, and transformations, knowing how to read **Query Inspector** and **Panel Inspect** turns vague remarks like “the chart is blank/slow/wrong” into evidence-based findings: which query executed, what the backend returned, where time was spent, and which stage altered the result.

This lesson belongs in the **Explore and Drilldown** chapter because inspection ultimately supports **drilling down from a dashboard symptom to concrete data and events**. A 5xx panel suddenly dropping to 0 could mean the system recovered—or it could mean a wrong `service` variable, an empty data source response, un-ingested data, or a transformation filtering out series. The inspector gives clues to tell these apart.

After this lesson, learners will be able to:

1. Open **Query Inspector in Explore** and **Inspect from a panel** when the UI/version and permissions allow.
2. Read results by **fields, data types, timestamps, values, labels, and row/series counts**; distinguish `0`, `null`, `No data`, and query errors.
3. Read **request/query** details and **execution statistics** returned by the data source, while understanding their limits.
4. Classify **syntax, DNS/network, authentication, timeout, empty data, and transformation/visualization** issues so you troubleshoot at the right layer.
5. Use data from Prometheus, Loki, and Tempo to **drill down** without drawing false conclusions from log counts, trace sampling, or aggregate graphs.

> **UI note:** Grafana changes tab names, placement, and counts across versions, plugins, and user permissions. This lesson uses common names such as **Query Inspector**, **Inspect**, **Data**, **Query**, **Stats**, and **JSON**. Some tabs or statistics may not appear in your specific environment; rely on the actual functionality and displayed data.

## 2. Where does the inspector sit in the data path?

A panel does not read raw rows directly from Prometheus/Loki/Tempo storage. Grafana uses a data source plugin/backend or proxy, receives query results, normalizes them into **data frames**, optionally applies transformations, and then renders a visualization.

```mermaid
flowchart LR
    A["Panel or Explore: query + time range + variables"]
    B["Grafana datasource/plugin/backend"]
    C["Prometheus / Loki / Tempo or other source"]
    D["Data frames and metadata"]
    E["Transformations"]
    F["Visualization: Time series / Table / Logs / Trace"]
    A --> B
    B --> C
    C --> B
    B --> D
    D --> E
    E --> F
    D -.-> G["Query Inspector / Inspect Data"]
    B -.-> H["Request info, errors, stats"]
```

Inspecting at each point answers a different question:

| Inspection point | What can you learn? | Limitations to remember |
|---|---|---|
| **Explore: results and Query Inspector** | Test query, received data, errors, and available execution info | Does not automatically apply the same variables, transformations, or overrides as a saved panel |
| **Panel menu → Inspect → Data** | Fields, rows/series, timestamps, and labels in the panel pipeline; some versions allow viewing before/after transformations | Exact state and options depend on version/visualization |
| **Panel menu → Inspect → Query / JSON** | Query configuration and request/response details where supported | Not every plugin exposes full raw HTTP or variable-substituted queries |
| **Panel menu → Inspect → Stats** | Available statistics on query duration, data/frames, or processing | Field names and measurement scopes vary; not application p95 latency |
| **Developer Tools → Network** | Actual HTTP requests from **browser to Grafana** or direct URLs if configured | Does not show HTTP requests **from Grafana server to the data source** |
| **Grafana and backend logs/metrics** | Server, proxy, data source, timeout, resource errors, request IDs | Requires system observability permissions and timestamp correlation |

**Key distinction:** seeing requests to `/api/ds/query` on the Grafana domain in DevTools means the browser sent the query to **Grafana**, not necessarily straight to Prometheus. Connectivity failures between the Grafana server and the data source usually require checking Grafana's backend/network.

## 3. Opening the inspector in Explore and from a panel

### 3.1. In Explore

1. Open **Explore**, choose the right data source, e.g., Prometheus.
2. Set the time range and query mode (Range/Instant if provided by the data source), enter a query, and run it.
3. Locate **Query Inspector** or **Inspect query** in the toolbar/query area for your version.
4. Inspect the available **request/query, response/data, stats, errors** sections and record useful evidence.
5. For comparisons, change **one condition at a time** (time range, label, query expression, step) and re-run.

Explore is the right environment to **test hypotheses**. Running queries here does not edit the dashboard's query, nor does it apply panel transformations automatically.

### 3.2. In a dashboard panel

1. Open the dashboard and record **time range**, variables (e.g., `environment=prod`, `service=checkout`), and panel title.
2. From the panel menu (usually `...` next to the title), select **Inspect**; depending on Grafana version, you may see **Data**, **Stats**, **Query**, and **JSON**.
3. Under **Data**, inspect fields, series/labels, and values at the suspect timestamp. If available, compare data before and after transformations.
4. Under **Query/JSON**, check data source name, refId (`A`, `B`, ...), query type, time range/interval, and request content if shown.
5. Under **Stats**, read only the numbers actually provided, noting units and scope; never guess what an unlabeled number means.
6. If results are empty or errored, open the query in **Explore** (use the built-in action if available; otherwise copy carefully) to inspect raw data.

**Inspect is normally read-only**, making it safe for diagnosing without altering the dashboard. If Inspect is missing due to version or permissions, run the same query, filters, and time range in Explore and request appropriate viewer permissions if needed.

### 3.3. Before starting: record context

A brief notes table helps compare trials:

| Field | Illustrative example |
|---|---|
| Dashboard/panel | `Checkout overview / 5xx rate` |
| Data source | `Prometheus-prod` |
| Time range | `Last 30 minutes` |
| Variables | `environment=prod`, `service=checkout` |
| Query type | `Range` |
| Panel status | `No data` or line dropped to 0 |
| Detection time | 14:22, displayed timezone |
| Hypothesis | Missing series, wrong filter, or errors genuinely dropped |

You do not need full-screen captures just to compare a single change. When filing tickets, **scrub tokens, cookies, API keys, sensitive request payloads, user IDs, and trace IDs** if unnecessary; check sharing permissions before sending.

## 4. Reading results: fields, values, timestamps, and labels

Grafana organizes results into **data frames**. Each frame holds typed **fields** with metadata, such as time, number, string, and labels. One response can contain **multiple frames**. Returned shapes vary by data source and query mode, so never assume structure just because a panel renders a line chart.

### 4.1. Time series data example

Suppose Prometheus returns request rates across two series for 14:20–14:22 (illustrative numbers):

| time | service | request_rate_per_sec |
|---|---|---:|
| 14:20:00 | checkout | 100 |
| 14:20:00 | catalog | 180 |
| 14:21:00 | checkout | 95 |
| 14:21:00 | catalog | 200 |
| 14:22:00 | checkout | 0 |
| 14:22:00 | catalog | 190 |

In *long* format, `service` is a dimension; after normalization, Grafana may represent them as **two labeled fields** or **two frames**. Seeing two lines plotted is not enough to know how the data was structured before transformations.

Check:

- **Time field:** is it a proper time-typed timestamp matching the expected timezone and window?
- **Value field:** is it numeric with the right unit, computed by the backend or reduced inside the panel?
- **Series labels:** are `service=checkout` and `service=catalog` accurate? Are extra labels like `instance` or `route` splitting one service into many lines?
- **Point count:** 3 points per minute here is an illustrative schedule. A range query with a 1m step does not mean the source scrapes once every 1m.
- **Trailing 0:** a 0 value can be valid when there are no requests while scrapes continue; confirm sufficient underlying samples exist. Never assume 0 automatically means “healthy service.”

In **Inspect → Data**, seeing one frame with multiple numeric fields indicates *wide* format. Seeing one frame per service indicates **multi-frame**. Both render series properly; correctness depends on the query and metadata, not frame shape preference.

### 4.2. Distinguishing frequently confused states

| Symptom | Data meaning | Diagnostic direction |
|---|---|---|
| **`0`** | Query genuinely returned 0 at a timestamp | Check units, denominator, series, formula, and what emitted 0 |
| **`null`/blank cell** | Time/field structure exists, but value is missing at that slot | Check alignment, scrape gaps, joins, fill settings, query buckets |
| **`No data`/no series** | No results to display for current query/time range | Check labels, time range, permissions, retention, stale series; cannot assume 0 |
| **Query error** | Query or backend access path failed | Read error text, HTTP status, data source, and relevant logs |
| **`NaN`/`+Inf`** | Calculation yielded a non-finite value | Check division by zero, PromQL operators, and source data |

**Example:** an error rate chart dropping to 0 at the exact moment traffic drops to 0 happens when requests cease. With a 0 denominator, error rate is undefined; rendering it as 0% via fill or expressions can mask an outage. Read **both queries over the same window** before concluding.

## 5. Reading Query/Request: what query actually ran?

In Query Inspector or **Query/JSON**, you may see fields describing query configuration, data source, `refId`, time range, interval/step, query type, and sometimes detailed request/response payloads. Exact fields vary across plugins and versions. Prioritize confirming:

| Question | Evidence to look for |
|---|---|
| **Right data source?** | Data source name/UID, type (Prometheus/Loki/Tempo), org/environment |
| **Right query?** | Visible PromQL/LogQL/TraceQL or SQL expression |
| **Variables substituted properly?** | Values used for `$service`, `$environment`, `$__interval`, if shown in request/query |
| **Right time range?** | Actual `from`/`to`, time picker, panel overrides, UTC/timezone |
| **Instant or Range query?** | Query mode and evaluation timestamps returned by backend |
| **Appropriate step/window?** | Step/range interval, `rate(...[5m])` window, max data points |
| **Backend returned data or error?** | Response/data frames, status/error codes, and available messages |

Example PromQL for checkout (assuming the exporter emits these metrics/labels):

```promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="prod"
  }[$__rate_interval])
)
```

If a panel uses `$service` instead of `checkout`, verify it resolves to **the exact service name**, not an improperly handled `All` value. With multi-select variables, `service="$service"` can fail or mismatch when multiple values are selected; `service=~"$service"` is commonly used with regex interpolation, but verify the final interpolated query and cardinality.

**Calculation window differs from time range:** `rate(...[5m])` means each point uses samples across a 5-minute lookback window, whereas a `Last 30 minutes` dashboard requests multiple evaluation points across 30 minutes. `$__rate_interval` is a Grafana helper variable for Prometheus rate windows, **not** the dashboard refresh rate.

Never assume Inspect always shows the verbatim HTTP request sent to Prometheus. A data source plugin may expose only Grafana-level configuration or queries. When you need wire-level proof, consult Grafana proxy and backend logs/metrics subject to operational permissions.

## 6. Reading Stats: query speed or application latency?

**Inspector statistics** help identify queries that return too much data, run slowly, or hit processing bottlenecks. Fields vary by data source and version and may include query/request duration, frame/series/row counts, or response/data statistics, though **not all fields are guaranteed to appear**.

Two illustrative observations:

| Query run | Time range | Series | Observed query duration |
|---|---|---:|---:|
| A | Last 15 minutes | 12 | 180 ms |
| B | Last 24 hours | 8,500 | 6.4 s |

Run B taking longer may reflect the wider range, high series count, caching differences, server load, or network lag. **Two numbers alone do not pinpoint the cause.** Compare using the same query, data source, step, and conditions.

In particular, never confuse these latencies:

- **Query/request duration:** time taken by Grafana or the plugin to fetch results, within the scope reported by Stats.
- **Application latency p95:** response time of the monitored application, computed from actual metrics/traces.
- **Ingestion lag:** how long after an event occurs before it becomes queryable.
- **Browser render time:** time spent by the browser processing frames, transformations, and drawing the visualization.

A checkout p95 panel displaying **1.4 seconds** while Query Inspector reports a **200 ms** request duration is not contradictory: the application is responding slowly while Prometheus answered the query quickly. Conversely, an 8-second Query Inspector time does not prove checkout is taking 8 seconds to serve users.

### 6.1. Finding the source of slowness

1. Compare the same query in **Explore** across short and long time ranges; inspect series/row counts and step.
2. Verify the query filters `service`, `route`, and `environment` properly. An overly broad selector spikes cardinality.
3. Check whether panel transformations or joins force the browser to process large datasets.
4. Cross-reference logs/metrics on the Grafana server, reverse proxy, and data source if permitted; check queues, timeouts, caches, and backend limits.
5. Optimize only after confirming the query semantics are right. Shrinking the time range or adding arbitrary filters just to make it “faster” can drop incident data.

**Caution:** Stats durations fluctuate with load, caching, and network conditions. Never use a single run as an SLA figure or overall backend benchmark.

## 7. Reading errors: separating query failures from missing data

An empty panel can correspond to a **successful query with zero matching series**, or a **failed query execution**. Each demands a different response.

| Clues in Inspector / message | Likely issue category | Diagnostic action |
|---|---|---|
| Query succeeded, `frames=[]` or 0 rows/series | Unmatched filters/labels/time range; no events; retention/staleness | Run minimal query, widen time range, check targets/labels/tenant |
| `parse error`, `bad_data`, `syntax error` | Invalid PromQL/LogQL/SQL | Check error position/syntax; run small query and add conditions incrementally |
| `401 Unauthorized` | Missing or invalid credentials | Check data source credentials, tokens, and expiration |
| `403 Forbidden` | Insufficient read permissions or policy denial | Check RBAC/tenant/data source permissions and gateway rules |
| `connection refused`, `no such host` | URL/port/DNS unreachable from the component sending the request | Check networking **from the Grafana backend** when queries are proxied |
| `timeout`, `context deadline exceeded` | Heavy query, overloaded backend, network/proxy timeout | Narrow test scope, inspect stats, check backend and timeout limits |
| `502/503/504` | Proxy or upstream failure/unavailability/timeout | Check reverse proxy and data source logs/health |
| `x509` / certificate error | Grafana backend or browser does not trust target certificate | Identify request origin and configure proper CA/hostname |
| Frames exist, yet panel still shows `No data` | Transformation/filter/field mapping, visualization, or unit mismatch | Compare data before/after transformations, check field types |
| Data exists, yet values are all `0`/`null` | Wrong query/math/fill/metric definition | Check raw samples, denominator, labels, sample counts, alignment |

Not every plugin returns identical HTTP codes or error strings. Messages may be wrapped by Grafana's proxy or the data source; **classify using observed evidence**, not by expecting one exact string.

### 7.1. Why “No data” does not mean a healthy system

Suppose you run:

```promql
sum(rate(http_requests_total{
  service="checkout", status=~"5.."
}[$__rate_interval]))
```

Having no 5xx series could mean **no errors occurred**, or that the exporter does not emit series for that status until triggered, the `status` label is named differently, scrapes failed, the service filter is wrong, or the backend has no samples. Query **total requests** over the same scope:

```promql
sum(rate(http_requests_total{
  service="checkout"
}[$__rate_interval]))
```

If total requests are also missing, you cannot infer “0% errors” from the first query. Only when clear traffic exists and you understand how the exporter emits counters and status codes can you reasonably interpret the absence of 5xx in the observed window.

## 8. Practicing Inspector with Prometheus

### 8.1. Minimal query to check the data source

In **Explore**, select an authorized Prometheus data source, choose `Last 15 minutes`, and test:

```promql
up
```

`up` is `1` when a target scrape succeeds and `0` when it fails (for existing target series). It is a **scrape** signal, not a guarantee of application health. If the data source has no `up` series yet can query the Prometheus API, test with:

```promql
vector(1)
```

`vector(1)` returns an instant vector of value 1 at the evaluation timestamp. In a **Range query**, Grafana evaluates it repeatedly and draws a flat line; it **measures no service state whatsoever**.

Open **Query Inspector** and record the data source, query type, time range, and available Stats. Inspect the returned data: is there a time field, `job`/`instance` labels, how many series, and when was the latest sample?

### 8.2. Intentionally inducing “no data”

Change the query to a label selector that does not exist in your practice environment, such as:

```promql
up{job="__job_does_not_exist__"}
```

A valid query can return an **empty result** without raising a parser error. In Inspector, observe the difference between a **successful request with zero series** and a failed request. If your system somehow has a job with that name (very unlikely), pick another non-matching value.

### 8.3. Controlled syntax error test

In **Explore**, intentionally enter an unclosed parenthesis:

```promql
sum(rate(
```

Run the query to observe the parse error; note **where the error appears** and check whether Inspector shows additional error/status details. Then **restore a valid query** so broken expressions are never left in a dashboard. This is a diagnostic exercise in a practice environment requiring no infrastructure or data source changes.

### 8.4. From query to panel

Once verified in Explore, place the query in a **Time series** panel if you have edit rights on a practice dashboard. Set an appropriate title and unit, then open **Inspect → Data** to compare with Explore. If they differ, check panel time overrides, query options, variables, transformations, and display settings rather than assuming the data source changed on its own.

## 9. Reading data and errors with Loki

Loki returns either **log streams** (timestamp, log line, labels) or aggregated **metric time series** via LogQL. Pick the right query type before interpreting results.

Example finding checkout timeout logs if streams carry `service_name`:

```logql
{service_name="checkout"} |= "timeout"
```

In Explore/Inspect, verify:

- Do stream labels actually match `service_name="checkout"`? If your environment uses `app`, `service`, or another tenant, the query can succeed yet return empty.
- Individual log timestamps, timezone, ingest lag/retention. Late-arriving lines may miss an initial query.
- Log content literally containing `timeout`; `|=` is substring filtering, not a universal definition of all failed requests.
- Returned line count may be capped by `line limit`/query window; never equate displayed lines with total system events.

To inspect **the rate of log lines containing “timeout”**, use a LogQL metric query:

```logql
sum by (service_name) (
  rate({service_name="checkout"} |= "timeout" [5m])
)
```

This returns a **numeric time series** per service in **log lines/second**. Do not relabel it as **failed requests/second** without a verified mapping: one request can emit multiple logs, retries repeat logs, or failures may go unlogged.

If Loki reports a parse error after adding `| json` or field filters, check log formatting and whether fields actually parse. If the query succeeds with zero logs, verify selector, tenant, and time range before widening the search.

## 10. Reading results with Tempo and trace drilldown

Tempo stores **traces and spans** with parent–child relationships, attributes, start/end timestamps, and durations. Returned data may be a **list of matching traces** or details of a single trace, depending on query and data source features. Illustrative TraceQL when a service is instrumented:

```traceql
{ resource.service.name = "checkout" }
```

Where search is supported, Explore shows trace ID, service, timestamp, and duration, letting you open a trace to see **which span took the time**. To investigate rising checkout p95, start from metrics/time series and look up traces within the anomalous window.

**Read Inspector within its limits:** not every Tempo query produces numeric “time series,” nor does every Grafana version expose identical Query/Stats tabs for trace searches. Trace data usually requires **Trace view**, not just a time/value table. A missing trace may reflect sampling, retention, ingest/search lag, tenant/permissions, or overly tight filters; **not finding a trace does not prove the request never existed**.

If logs carry `trace_id` and derived fields/data links are configured, you can jump from a log line into Tempo. After clicking, verify the trace ID, data source permissions, time range, and confirm it truly belongs to the same request. Preserve `service`, `environment`, and timestamp context when drilling down.

## 11. Separating query issues from transformation/visualization issues

A misleading scenario: **Explore returns data, yet the panel stays blank or shows different numbers**. Separate three stages:

1. **Raw query:** what frames/series/fields did the data source return?
2. **Transformations:** what did filters, joins, reduce, organize fields, labels-to-fields, or time-series preparation alter?
3. **Visualization:** is the panel using Time series, Table, Stat, Logs, or another type; do field types and units match?

For example, a Prometheus query returns two series `service=checkout` and `service=catalog`, each with 20 points. A **Reduce → Last** transformation turns both series into two static values. If a **Time series** panel then shows no historical lines, the data source may still be healthy; **the time axis was reduced away** at the panel layer.

Another example: joining two series on mismatched timestamps produces many `null` cells; filling zeros makes an error chart drop to 0 despite missing samples. In Inspect Data, compare **before and after transformations** when supported; otherwise, temporarily disable transformations on a practice copy or run the raw query in Explore.

| Raw result | After processing | Interpretation to verify |
|---|---|---|
| 2 series × 20 points | 2 final numbers | Reduce/Stat may leave only a snapshot |
| 2 series with offset timestamps | Wide table with many `null`s | Alignment/Join; do not blindly fill zero |
| 20 routes, valid 5xx% | Only 1 route remains | Filter/limit/top N in query or transformation |
| 10,000 log rows | Table shows only a few hundred rows | Data source/UI caps, pagination, or filters |
| Field `duration_seconds` | Panel displays `ms` with unchanged numbers | Unit/scaling not configured to match raw data |

Transformations **cannot fix** DNS failures, 401/403 errors, syntax errors, or missing backend ingestion. Fix issues at the failing layer before shaping output.

## 12. From Inspector to drilldown: investigating a checkout incident

Suppose at **14:20** a dashboard shows checkout error rate and p95 response latency rising. Investigation can follow this flow:

```mermaid
flowchart TD
    A["Dashboard: error rate/p95 rising"]
    B["Inspect panel: data, query, stats, errors"]
    C{"Query valid with matching data?"}
    D["Fix filter/time range/datasource/transformations"]
    E["Explore Prometheus: split by route, status, traffic"]
    F["Explore Loki: filter error logs in same window"]
    G["Tempo: open trace of affected request"]
    H["Cross-check spans, dependencies, deploys and verify hypothesis"]
    A --> B
    B --> C
    C -->|No| D
    D --> B
    C -->|Yes| E
    E --> F
    F --> G
    G --> H
```

An evidence-based investigation follows these steps:

1. **Verify the symptom in metrics:** Inspect panel confirms real values, Range query type, and the right time range. Compare **RPS** alongside **5xx rate** so zero traffic is not misread as zero errors. Check which routes/statuses are affected rather than only service totals.
2. **Select the incident window:** narrow the time range around 14:20, preserving timezone and `environment=prod`. Note any deployment or traffic shifts.
3. **Test in Explore:** start with the original query, then change **one breakdown dimension at a time** (e.g., `by (route)` or `by (instance)`). Watch series counts and query cost in Inspector.
4. **Inspect Loki logs:** filter by service, time range, and timeout or 5xx-related messages. Confirm which logs actually tie to impacted requests instead of inferring error rate from line counts.
5. **Open Tempo traces:** using trace IDs/exemplars/links, inspect slow request spans to see which dependency is waiting. Never equate absent traces with absent errors.
6. **Verify root cause:** cross-reference metrics, logs, and traces with deploys, connection pools, or queues. After mitigation, check **error rate, p95, traffic, and ingest lag** to confirm recovery.

At each query iteration, Inspector helps record **new evidence**. The goal is not “making every panel green,” but determining what actually happened.

## 13. Case study: panel shows “No data” while Explore shows series

A dashboard defines `$environment` and `$service`. The **Checkout errors/s** panel displays `No data` for 20 minutes. An operator opens Explore, runs the query without an `environment` filter, and sees data. Those two outputs **do not contradict each other**: they are running different filters.

A structured comparison:

| Evidence | Panel | Explore test |
|---|---|---|
| Data source | `Prometheus-prod` | Verify if same data source is selected |
| Time range | `Last 20 minutes`, possibly with override | Might be set to `Last 1 hour` |
| Filter | `environment="$environment"` | No environment filter |
| Selected variable | Could be `staging` or nonexistent value | No variable used |
| Query type | Range | Might be Instant |
| Transformations | Could filter fields/Reduce | Explore usually lacks the same transformation pipeline |

First, check **Inspect → Query/JSON** to see the actual query and resolved variable values if displayed; then run **the exact same query and time range** in Explore. If `environment` is set to `staging` while data only exists for `prod`, an empty result is expected. Switch the variable to the real value **in a practice environment with proper permissions**, verify series appear, and check whether transformations subsequently drop them.

A variation: Query Inspector shows frames/series exist, yet **Inspect → Data after transformations** is empty because of Filter data by values. Fixing DNS or data source tokens will not solve that; you must fix the panel's filter/field mapping condition.

**Evidence-based conclusion:** “Query A with label/environment and time range X returns 0 series; Query B in Explore with different filters returns N series; once filters match, both results align.” That is a verifiable report, unlike “Grafana bugs out sometimes.”

## 14. Guided practice: reading results, stats, and errors

This practice requires no infrastructure modification rights. Use **Explore** and existing practice dashboards; edit panels only if authorized. If Prometheus is unavailable, use an appropriate data source and adapt query syntax and interpretation accordingly.

### Step 1. Run a valid query

Open Explore with Prometheus and run `up` or `vector(1)`. Set `Last 15 minutes` and Range query type. Open Query Inspector and record what your environment displays for data source, query, time range, fields/series, and statistics.

### Step 2. Test an empty-result query

Run `up{job="__job_does_not_exist__"}` and check whether the response throws a parser error or simply returns empty. Switch to an existing `job` label if known, comparing series counts and labels. Explain why “empty” is insufficient to conclude a network outage.

### Step 3. Test a syntax error

Run `sum(rate(` in Explore and observe the error. Record the message and where it appears. Restore the original query. Never edit production dashboards to test syntax errors.

### Step 4. Compare short and long queries

With a valid query, keep expression and data source identical and run `Last 15 minutes` followed by `Last 24 hours`. Inspect available Stats, sample/series counts, execution duration, and step. Propose a hypothesis for the difference **without** asserting root cause lacking further evidence.

### Step 5. Compare a panel and Explore

On a practice dashboard, pick a panel with data. Open Inspect → Data, then open Explore with the same query, time range, and labels. If results differ, inspect transformations, variables, panel time overrides, and query type. Document **at least one adjustment** that makes them match.

### Step 6. Drill down across signals

If Loki is available, run a LogQL query matching **real labels** and inspect timestamps, log lines, and returned line counts. If Tempo is available with instrumented traces, open a trace via a provided link/trace ID and inspect spans and dependencies. Do not fabricate data or secrets just to finish this step.

### Step 7. Record diagnostic findings

Write a short report following this structure:

| Item | Sample content |
|---|---|
| **Symptom** | Panel `Checkout errors/s` shows `No data` |
| **Context** | Data source, dashboard, time range, variables, query type |
| **Inspector** | Inspected query, series/field count, presence of errors, available Stats |
| **Comparison** | Equivalent query output in Explore, before/after transformations |
| **Hypothesis** | Wrong filter or missing samples in the window |
| **Verification step** | Set `environment` to valid value, check `up` and traffic |
| **Outcome** | Whether series returned; remaining unknowns and next step |

A solid diagnostic report states **observation → hypothesis → verification test → outcome**, rather than just pasting error screenshots.

## 15. Common mistakes

| Mistake | Consequence | How to avoid |
|---|---|---|
| Treating `No data` as `0` | Can mask scrape gaps or broken ingest pipelines | Inspect response frames, query status, and source samples |
| Only changing chart colors/types when queries fail | Still lacks valid data | Check Query Inspector and test in Explore first |
| Treating Stats request time as app p95 | Diagnoses the wrong slow layer | Separate query duration from application latency metrics |
| Comparing Explore and panel with mismatched time ranges/variables | Concludes Grafana is “inconsistent” | Align data source, query, time range, step, and labels |
| Thinking `/api/ds/query` in DevTools means browser calls Prometheus directly | Debugs DNS/CORS on the wrong host | Understand browser → Grafana → data source |
| Looking only at an average, ignoring labels and series counts | Hides failures concentrated on one route/pod | Inspect frames/labels and group meaningfully |
| Forgetting panel transformations | Misses why series were reduced or dropped | Compare before/after transformations or test raw query |
| Using log line count as failed request count | Double-counts or misses errors | Recognize log line units and correlate with metrics/traces |
| Seeing no trace in Tempo and concluding the request never ran | Ignores sampling, retention, or search lag | Check scope, trace ID, and ingestion pipeline |
| Copying raw requests/responses containing credentials | Leaks sensitive data | Share only necessary evidence, redact tokens/cookies/IDs |
| Using a single Stats run to benchmark backend performance | Skewed by caching, load, and timing | Repeat controlled measurements and check backend metrics |

## 16. Checklist and self-check questions

Before declaring a panel right or wrong, check:

- [ ] Do I know whether I am viewing **Explore Query Inspector** or **Panel Inspect**, and are the queries truly identical?
- [ ] Did I record the exact **data source, time range, variables, query type, and step/rate window**?
- [ ] Can I distinguish **empty data, 0 values, null, NaN, and execution errors**?
- [ ] Did I inspect **fields, data types, timestamps, labels, and frame/series/row counts**?
- [ ] Do I understand **what scope Stats measures**, and avoid calling query duration application latency?
- [ ] Did I compare data before and after **transformations** when a panel differs from Explore?
- [ ] Can I plan the next step across **Prometheus, Loki, and Tempo** using aligned time ranges and links?
- [ ] Did I keep **credentials and sensitive data** out of investigation reports?

**Question 1:** PromQL `up{job="nonexistent"}` returns zero series without a parse error. Can you conclude Prometheus or Grafana has a network failure? What else would you check?

**Question 2:** A checkout p95 panel shows 900 ms; Query Inspector reports a 60 ms request duration. What distinct processes do these two numbers measure?

**Question 3:** Explore returns 50 points for a series, yet a panel only displays the final value. What steps reveal whether a **Reduce** transformation or **Stat** visualization caused the difference?

**Question 4:** Loki finds 120 lines containing `timeout` while HTTP error metrics count only 30 failed requests. Why can't you say one of the two data sources must be wrong based solely on those counts?

**Question 5:** Tempo cannot find a trace for an errored request. Name at least three causes to check before concluding the trace was lost.

**Key takeaway:** the inspector lets you ask **“What did Grafana request, what did it receive, how long did it take, where did errors occur, and what changed after the query?”**. When those answers are cross-checked across panels, Explore, metrics, logs, and traces, drilldown becomes an evidence-driven investigation workflow.
