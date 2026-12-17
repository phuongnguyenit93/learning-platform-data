# Using Bar Charts to Compare Discrete Groups

## Learning Objectives

After this lesson, learners can:

- Explain why **Bar chart** in Grafana fits comparing **discrete categories** such as service, route, cluster, or status code, rather than replacing all time-based charts.
- Prepare data in the right shape—**a category field plus one or more numeric fields**—distinguishing multi-timestamp queries from single-value-per-group aggregates.
- Use PromQL and LogQL to aggregate metrics by group within a defined time window, choosing instant/table queries or appropriate transformations.
- Configure horizontal/vertical orientation, category names, sorting, grouped bars, stacking, value labels, colors, and tooltips so comparisons do not mislead.
- Avoid common mistakes: mixing units, double-counting when stacking, comparing unequal time windows, high-cardinality groups, or confusing No data with 0.
- Design a **drilldown** path from an anomalous bar to Grafana Explore, Loki logs, or Tempo traces for incident investigation.

## 1. What Questions Does a Bar Chart Answer?

In Grafana, **Bar chart** uses bar length to represent **numeric values across categories**. Each category is a distinct group, such as:

- API routes: `/payments`, `/orders`, `/cart`.
- Services: `checkout`, `inventory`, `payment`.
- Clusters or namespaces: `cluster-a`, `cluster-b`.
- HTTP code classes: `2xx`, `4xx`, `5xx`.
- Error types: `timeout`, `connection refused`, `rate limit`.

For example, operations wants to know: **"Over the past 30 minutes, which route produced the most HTTP 5xx errors?"**. A bar chart with `route` on the category axis and bar length equal to **HTTP 5xx count over 30 minutes** answers this directly.

| Route | HTTP 5xx in 30m (illustrative numbers) |
| --- | ---: |
| /payments | 128 |
| /orders | 42 |
| /cart | 11 |
| /catalog | 3 |

It is immediately clear that `/payments` has the largest error count **in the example**. However, a single Bar chart does not show which minute errors began, how long they lasted, or whether all users were affected. To see **progression over time**, add a Time series panel with an appropriate query.

> **Core point:** Bar chart compares **across categories**; Time series compares **changes over time**. When both questions matter, pair the two panels together.

## 2. Distinguishing Bar Chart from Similar Visualizations

| Visualization | Suitable data | Typical question |
| --- | --- | --- |
| **Bar chart** | Discrete categories with one or more numeric values | Which route has more errors in the selected range? |
| **Time series** | Values varying over time | When did HTTP 5xx rise and fall? |
| **Bar gauge** | One summary value per field/series, often showing level | Where does each instance's CPU stand right now? |
| **Histogram** | Sample distribution across **numeric value** buckets | Which latency range holds most requests? |
| **Table** | Multiple attributes or exact value lookups | Which route has what errors, request count, and error rate? |
| **State timeline** | Discrete states changing over time | Which service was degraded and during which intervals? |

### 2.1. Bar Chart Is Not Histogram

Both charts draw bars, yet their category axes mean different things. In a **Bar chart**, `checkout` and `inventory` are independent labels. In a **Histogram**, bars represent adjacent intervals of a single continuous quantity, such as latency buckets `0–100 ms`, `100–200 ms`.

If you have p95 latencies for three services, a Bar chart can compare **three p95 values** over an observation window; a Histogram is only meaningful when you have **a distribution of latency observations** to bin into buckets. You cannot reconstruct a valid histogram from three p95 numbers alone.

### 2.2. Bar Chart Does Not Automatically Compute Aggregates

If a Prometheus query returns thousands of time points per route, Bar chart does not automatically know you want **total errors over 30 minutes**. You must specify the aggregation function or reduce step so each group yields one meaningful number.

Specifically, **summing the sample points of a requests/second series** does not automatically produce total requests, because it depends on sample step spacing and mathematical meaning. For a properly instrumented **counter**, `increase` over the window is generally appropriate for estimating event growth across the range.

## 3. What Data Shape Does Bar Chart Need?

Typically, Grafana Bar chart requires a **string or time field** as the category axis and at least one **numeric field** for bar height/length. Multiple numeric fields can compare grouped value series within each category.

### 3.1. One Value per Group Table

Example output the panel expects:

| route | http_5xx_count |
| --- | ---: |
| /payments | 128 |
| /orders | 42 |
| /cart | 11 |

Here:

- `route` is the **category field**.
- `http_5xx_count` is the **numeric field**.
- One row corresponds to one route within the time range and query conditions.
- A longer bar means more HTTP 5xx errors **under the exact same definition**.

If returned data has numeric fields without a category field, the panel may lack the intended group labels. If the same route appears across multiple rows, check whether they are separate series needing joining, multiple timestamps, or duplicate data; do not blindly sum rows.

### 3.2. Multiple Values per Group Table

Suppose you want to compare HTTP status classes per route:

| route | 2xx requests | 4xx requests | 5xx requests |
| --- | ---: | ---: | ---: |
| /payments | 9,800 | 110 | 128 |
| /orders | 15,200 | 210 | 42 |
| /cart | 7,400 | 90 | 11 |

Each route is a category, and the three numeric columns are **three series**. With the same table, viewers can:

1. View **bars side by side** to compare individual status classes within each route.
2. View **stacked bars** to see composition and total requests per route, provided 2xx/4xx/5xx are **mutually exclusive** and cover the intended population.
3. View **percent stacking** to compare relative shares across routes, while keeping the **denominator** visible elsewhere because 5% of 10 requests differs from 5% of 100,000 requests.

Values in these tables are **illustrative figures**, not measurements taken in a live Grafana environment.

### 3.3. Diagram from Query to Chart

~~~mermaid
flowchart LR
    A["Metrics or logs in backend"] --> B["Filter right service, environment, time range"]
    B --> C["Aggregate by category"]
    C --> D["One meaningful number per group"]
    D --> E["Data frame: category + numeric fields"]
    E --> F["Grafana Bar chart"]
    F --> G["Sort, group, stack, legend, data links"]
    G --> H["Isolate anomalous group"]
    H --> I["Explore metrics, logs, traces"]
~~~

## 4. Prometheus Example: Comparing HTTP 5xx by Route

**Context:** The checkout service emits counter `http_requests_total` with labels `service`, `environment`, `status`, and `route`. Operations wants to compare HTTP 5xx counts across **the entire selected dashboard time range**.

Metric/label names are examples. Before using them in production, confirm the app emits those metrics and labels, and that `route` is normalized rather than containing ever-changing request IDs.

### 4.1. Querying Error Counts Over the Selected Window

~~~promql
sum by (route) (
  increase(
    http_requests_total{
      service="checkout",
      environment="production",
      status=~"5.."
    }[$__range]
  )
)
~~~

Explanation:

- `http_requests_total` is a **counter** incremented per request.
- `status=~"5.."` selects HTTP 5xx codes when labels store code strings like `500`, `502`.
- `$__range` is a Grafana macro representing the selected dashboard time span; Grafana must interpolate it before querying Prometheus.
- `increase(...[$__range])` estimates how much the counter increased over the window, handling counter resets per PromQL semantics.
- `sum by (route)` sums instance/status series sharing a route while preserving `route` as the category.

The result represents **estimated HTTP 5xx count in the window**, not errors/second or percentage error rate. Prometheus `increase` can extrapolate at window boundaries, so results can be non-integers even when real HTTP events are integers. Never arbitrarily round and claim it is an exact raw log or request count.

### 4.2. Choosing Instant Query for a Time Snapshot

To draw **one bar per route**, you need one value per route at the evaluation timestamp. In the panel's Prometheus query editor, select **Instant query** if supported by your version/plugin, and pick a result format compatible with Bar chart (such as Table if offered).

Key distinction:

| Query type | Typical returned data | Best suited for |
| --- | --- | --- |
| **Range query** | Multiple values across multiple timestamps per route | Time series to inspect change over time |
| **Instant query with increase(...[$__range])** | One value at evaluation time per route, computed over the full window | Bar chart to rank routes over the window |

If the panel still receives time series data, apply **reduce** or an appropriate transformation before rendering Bar chart. Never pick `Total` across `rate` samples just to get "total errors"; that sums rate samples rather than matching `increase` over the window.

### 4.3. Verify Data Shape

After running the query, inspect Grafana's data view or Query inspector to verify:

- Is there a `route` field holding category names?
- Is the error value field **numeric**?
- Is there exactly one value per route for the evaluation range?
- Do results include real routes from checkout production?
- Are routes with zero errors **absent** from the result?

When the source returns raw values with extra labels, transformations may be needed to convert labels into columns or keep only chart-relevant fields. Transformation names and sequence depend on data frame/plugin structure; inspect output after each step rather than guessing.

### 4.4. Set Accurate Names and Units

Suggestions:

| Component | Illustrative setting |
| --- | --- |
| Panel title | Checkout – HTTP 5xx by route (selected range) |
| Category / X-axis field | `route` |
| Numeric field | `5xx requests` |
| Unit | requests (count/events), not requests/s |
| Dashboard time range | Last 30 minutes, Last 1 hour... |
| Data source | Prometheus production, UID `metrics-prod` |
| Tooltip | Displays route, error count, and unit |
| Data link | Opens Explore for the incident route/time range |

Switching the dashboard from 30 minutes to 24 hours makes **the same route's bar longer** simply because the counting window grew. Never compare two snapshots with unequal windows as if they were the same rate.

## 5. Ranking and Limiting Categories with Top N

A service can have hundreds of routes; a Bar chart with 150 bars is unreadable. Choose group count and ordering around the investigation question.

### 5.1. Top 10 Routes with the Most HTTP 5xx

~~~promql
topk(
  10,
  sum by (route) (
    increase(
      http_requests_total{
        service="checkout",
        environment="production",
        status=~"5.."
      }[$__range]
    )
  )
)
~~~

When run as **instant**, it returns up to 10 routes with the highest values at that evaluation timestamp. This does not mean Prometheus only scanned 10 underlying series; the backend still evaluates the full aggregation before picking the top 10.

Using `topk` in a **range query** allows the top set to change at each timestamp. To produce a stable ranking over **the entire dashboard window**, use an expression yielding one value for the whole window and verify the query mode.

### 5.2. Sorting Bars

Once you have one value per group:

- **Descending:** quickly spots the most error-prone route at the start of the list.
- **Ascending:** useful when finding groups with unusually low throughput or low free resources.
- **By category name:** helpful when users look up a specific known item across views.

Where supported in the UI, use the **Sort by** transformation on the numeric column before display; source queries may also preserve order in some modes. Always verify **actual displayed bar order** because API return order or query-side sorts are not guaranteed to survive every transformation/visualization step.

If using `topk(10, ...)`, state **"Top 10"** clearly in the title. Categories excluded from the top 10 **do not necessarily** have a value of 0.

### 5.3. Top by Error Count vs. Top by Error Rate

Two hypothetical routes:

| Route | Total requests | HTTP 5xx | Error rate |
| --- | ---: | ---: | ---: |
| /payments | 10,000 | 100 | 1% |
| /admin | 10 | 5 | 50% |

By **error count**, `/payments` leads. By **error rate**, `/admin` leads. Both rankings answer different questions:

- **Error count:** scale of impact by event volume.
- **Error rate:** probability or share of failing requests in the observed sample.

During investigations, you normally need both **total traffic** and **error rate**, especially for small-sample groups. Never relabel an error count column as "Error rate (%)" or apply percentage thresholds to raw request counts.

## 6. Horizontal vs. Vertical Bars: Choose by Group Count and Label Length

### 6.1. Vertical Bars

Vertical bars work well with few categories, short labels, and when viewers compare bar heights easily—e.g., 3 environments or 4 HTTP code classes.

A vertical bar chart with its value axis starting at 0 gives an honest visual comparison of **bar height proportions**. Truncating the axis above 0 exaggerates small differences between groups; avoid doing so when comparing absolute magnitudes by bar length.

### 6.2. Horizontal Bars

Horizontal bars work well when category names are long, such as:

~~~text
POST /api/v1/orders
GET /api/v1/payments/{paymentId}
POST /api/v1/checkout/confirm
~~~

Labels stacked vertically along the category axis read much more cleanly than dozens of rotated long labels beneath vertical bars. For Top N routes or error classes, a **horizontal bar chart** is often a strong starting point.

In Grafana, options for orientation, label rotation, group width, or bar width depend on UI and version. Tune them so labels do not overlap and the plot area is not squeezed into illegibility.

### 6.3. Tooltips and Value Labels on Bars

Options like **Show values**, tooltip modes, or value labels (when supported by the visualization) let engineers read exact numbers without estimating from axis ticks. With dozens of bars, however, printing numbers on every bar clutters the chart. Try:

- Showing numbers only in tooltips when categories are dense.
- Showing value labels for key groups when space permits.
- Pairing with a Table when exact multi-digit numbers and multiple attributes are needed.

Tooltips should clarify **category, measurement, unit, and scope**. Never let viewers think `128` means requests/s when the query used `increase` to count over the whole window.

## 7. Grouped Bars and Stacked Bars

When a table holds multiple numeric fields per category, bar arrangement directly shapes what question the chart answers.

### 7.1. Grouped Bars: Side-by-Side to Compare Individual Components

Suppose each route has counts for HTTP 2xx, 4xx, and 5xx. With **stacking off** (grouped bars), bars sit side by side so viewers can compare **5xx across routes** or **2xx vs. 4xx within a route**.

Best when series share a unit and viewers need to read each individual component's size.

### 7.2. Stacked Bars: Summing Mutually Exclusive Components

If 2xx, 4xx, and 5xx are **mutually exclusive** sets, stacked height represents the sum of selected parts, while colors show **composition**.

Avoid stacking:

- **Total requests** and **5xx requests** on the same bar: 5xx is already inside total, causing double-counting.
- **Error rate (%)** and **requests/s**: incompatible units.
- **p95 latency** and **p50 latency** to imply "total latency": percentiles are not additive parts.
- **Timeout log lines** and **HTTP 500s** as disjoint request sets: one request can emit multiple logs.

### 7.3. Percent Stacking: Viewing Share, Not Volume

With **100%/percent stacking** in supported versions, each group normalizes to 100% to show component shares. Two routes with vastly different request totals both render at equal 100% height/length.

For example:

| Route | Total requests | HTTP 5xx | 5xx ratio |
| --- | ---: | ---: | ---: |
| /payments | 10,000 | 100 | 1% |
| /admin | 10 | 5 | 50% |

Percent stacking makes `/admin` stand out due to its high error share. That is valid, but viewers must not infer `/admin` impacts more requests. Pair it with a total traffic panel or tooltip showing the denominator.

**Never use percent stacking to hide calculation errors.** First verify that components can be added meaningfully and are non-negative over a valid percentage scope.

## 8. From Query Data to Multiple Bars in Grafana

Results from Prometheus or Loki do not always arrive as a clean table with category in one column and numeric fields beside it. Query format adjustments or transformations may be needed.

### 8.1. With One Numeric Field

Conceptual workflow:

1. Run an **instant vector** or aggregated query yielding one value per `route` label.
2. Convert to Table format if needed, ensuring `route` is string-typed and value is numeric.
3. Use a transformation like **Organize fields** (where supported) to drop extra columns and rename `Value` to `HTTP 5xx requests`.
4. Select Bar chart and confirm category axis uses `route`.
5. Sort by error count, set bar orientation, and tune tooltips/legend.

You do not have to add transformations if the plugin already returns the right shape; unnecessary transformations make panels harder to maintain.

### 8.2. With Multiple Numeric Fields

Suppose query A returns HTTP 5xx by route and query B returns total requests by route. To obtain:

| route | total_requests | http_5xx_requests |
| --- | ---: | ---: |
| /payments | 10,000 | 100 |
| /orders | 15,000 | 40 |

You must **join on the exact `route` key** and ensure both queries share:

- Service and environment.
- Time range and calculation method such as `increase`.
- Route naming convention.
- Request population, excluding irrelevant statuses consistently if needed.

If a route lacks a 5xx series, joining can produce null or drop the row depending on join mode. Do not default to 0 blindly: **missing data and zero errors are distinct states**. To fill 0, prove total requests exist and that an absent error series truly means zero errors under source semantics.

### 8.3. Be Careful with Labels to Fields, Grouping to Matrix, and Join

Transformations such as **Labels to fields**, **Grouping to matrix**, **Join by field**, or **Organize fields** can reshape results into an appropriate table. Exact names/capabilities vary by version and data frame shape:

- Use **Labels to fields** to turn series label metadata into columns.
- Use **Grouping to matrix** or an appropriate pivot when long data has three fields (`route`, `status_class`, `count`) and needs one column per status class.
- Use **Join by field** to combine multiple query results on a verified category key.
- Use **Organize fields** to rename, reorder, or hide columns once the shape is correct.

Inspect outputs **after every transformation**, especially if multiple rows appear for the same route. Joining without a complete key or pivoting wrongly can multiply rows and severely skew chart totals.

## 9. Using LogQL to Compare Log Groups in Loki

Bar chart can also spotlight groups generating many error-signaling logs, provided **the unit is stated accurately**.

Suppose Loki stores streams labeled `environment` and `service_name`. To count **log lines containing "timeout" per service** over the selected range:

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="production",service_name=~".+"} |= "timeout" [$__range]
  )
)
~~~

When your Loki/Grafana version supports instant metric queries, you can return one value per service and plot a Bar chart keyed by `service_name`.

**Recommended title:** "Log lines containing timeout by service (selected range)".

Never call that chart **"Timeout requests"** if a single request can emit multiple log lines or the app skips logging certain failures. Log line counts reflect only **ingested records matching the query**.

### 9.1. Comparability Limits of Logs

Different services vary in traffic and logging verbosity. If Service A logs 10 lines per failing request while Service B logs 1 line, bar lengths do not directly reflect failed request counts.

When a service stands out, open Explore Loki to:

1. Inspect actual log messages and timestamps.
2. Verify `service`, `environment`, `namespace`, and `tenant` labels.
3. Find request IDs/trace IDs if collected by the pipeline.
4. Cross-check request counts and error rates in Prometheus before concluding impact severity.

Do not treat Bar chart categories as proof of access to every tenant's logs; results are bounded by credentials and granted data scopes.

## 10. Tempo and Traces: When Should You Use Bar Chart?

Tempo focuses on **searching and viewing traces/spans**, whereas Bar chart requires numbers already **aggregated by category**. A TraceQL search query like:

~~~traceql
{ resource.service.name = "checkout" }
~~~

does not inherently yield a table of requests per route for a Bar chart. It returns a trace search result list depending on API and plugin; search limits, sampling, retention, and permissions can make results non-representative of overall traffic.

If your infrastructure generates **span metrics** or service metrics from traces and writes them to a metrics backend like Prometheus or compatible storage, you can query those numeric series and compare by service, operation, or status. Verify metric names, aggregation semantics, and sampling scope; never assume Tempo builds every metric by default.

**Combining tools effectively:** Use Bar chart to spot the high-error group → open Time series to find when it spiked → Explore Loki for logs → Tempo to inspect traces with matching IDs. When switching sources, preserve time range, service, environment, tenant, and trace ID if available.

## 11. Checkout Investigation Scenario from Bar Chart

An on-call shift notices checkout's overall HTTP 5xx rate spiking. They need to identify **which route is most affected**.

### Step 1 — Pick Question and Unit

Ask: "Over the 30 minutes around the incident, which route has the most HTTP 5xx errors?". The unit is **failing requests in the window**, not errors/s.

### Step 2 — Prepare a Semantically Accurate Query

In Explore Prometheus, test `sum by (route)(increase(http_requests_total{service="checkout",environment="production",status=~"5.."}[30m]))`. When turning it into a shared panel, use `$__range` and an appropriate instant mode so each route yields one bar.

### Step 3 — Normalize Categories

Verify `route` contains template values like `/payments`, `/orders`, and `/cart`, not raw URLs with per-request IDs. If route is uninstrumented, do not arbitrarily group by another label and label it route.

### Step 4 — Render Top N

Select Top 10, sort descending; since route names are long, use horizontal bars. Tooltip shows route, error count, and time window; title reads "Top 10 HTTP 5xx by route – selected range".

### Step 5 — Cross-Check Traffic and Rate

The route leading in **error count** might have a lower error rate than a low-traffic route. Open a throughput panel or a Table joining requests, errors, and error rate (%) over the same scope to decide investigation priority.

### Step 6 — Pinpoint When It Spiked

From the standout route, use Time series with `rate` by route to see when the spike began. Bar chart aggregates across time and cannot show which specific minute errors concentrated in.

### Step 7 — Open Logs and Traces

Open Explore Loki with matching service, environment, route (if recorded), and a narrowed time window. Find related error codes or messages; if logs contain trace IDs, pivot to Tempo. Data links must point to the right Loki/Tempo UIDs and respect permissions.

### Step 8 — Document Limitations

Record time range, query, data source UID, unit, top-N rule, and any missing-data issues. The initial finding is **"the route with the most HTTP 5xx in queried telemetry"**, not automatically the incident's root cause.

## 12. Common Bar Chart Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using Bar chart to plot 10,000 timestamps | Cluttered bars, hard to read progression | Use Time series; aggregate first if grouping |
| Dropping category field | Bars lack clear route/service names | Convert labels to columns and pick category field |
| Summing `rate` points and labeling "total requests" | Wrong unit and semantics | Use `increase` over window or proper integration |
| Running range query with `topk` as full-window top N | Top set shifts at every step | Compute one value for the whole window before picking top |
| Comparing 30m production vs. 24h staging | Bar lengths reflect unequal scope/windows | Align time range, environment, and formula |
| Confusing HTTP 5xx count with error rate (%) | Misguided triage priority | Track numerator, denominator, and units |
| Stacking total requests with 5xx requests | Double-counts errors inside total | Stack only mutually exclusive components |
| 100% stacking without showing traffic volume | Tiny-sample groups look overly severe | Display total counts alongside shares |
| Coercing absent route series to 0 | Hides missing telemetry or broken query | Inspect missing series, No data, and zero-fill rules |
| Using raw URLs with request IDs as category | Huge cardinality, unreadable chart | Use normalized route templates |
| Aggregating away status/instance then needing subgroup details | Loss of granularity | Adjust grouping or link to detail dashboard |
| Mixing bytes, latency, and request count in one chart | Bar lengths lose shared scale meaning | Split panels by unit |
| Truncating numeric axis well above 0 when comparing bars | Exaggerates small differences | Use suitable scale; prefer zero baseline |
| Relying on color alone to distinguish groups | Hard to tell apart when colors shift or contrast is low | Keep clear category labels and tooltips |
| Leaving too many groups in chart/legend | Hard to locate important items | Top N, filtering, horizontal bars, and drilldown |
| Sharing screenshots without time range | Conclusions cannot be reproduced | State time range, service, environment, and formula |

## 13. Hands-On Walkthrough in Grafana

### Part A — Prepare HTTP 5xx Counts by Route

**Prerequisites:** Query access to Prometheus or compatible backend and an HTTP request counter with route/status labels. If metric names differ, substitute verified existing metrics; examples below do not imply every system uses `http_requests_total`.

1. Open Explore and choose an authorized metrics data source (lab or production).
2. Select a time range known to contain traffic, such as **Last 1 hour**.
3. Run PromQL `sum by (route) (increase(http_requests_total{service="checkout",environment="production",status=~"5.."}[$__range]))` in instant mode if available.
4. Check results and actual route labels; note any absent routes.
5. Turn the query into a new panel via Grafana's UI action or manual panel creation.
6. Select **Bar chart**, ensuring `route` is the category and numeric values exist.
7. Set title, unit, and tooltip accurately to "HTTP 5xx in selected range".

### Part B — Optimize Comparison

8. Rank descending by errors; limit Top 10 in query or post-aggregation where needed.
9. Switch to **horizontal bars** if route names are long; compare with vertical bars when only a few groups exist.
10. Inspect labels and bar values; show values only where readable without crowding.
11. Create a separate Table with total requests and HTTP 5xx to compare error count against traffic.
12. Change time range from 1 hour to 15 minutes; explain why ranks or values may change.

### Part C — Compare HTTP Status Classes

13. Prepare a table with 2xx, 4xx, and 5xx columns per route using appropriate queries/transformations.
14. Test **grouped bars** to compare classes within each route.
15. Test **normal stacking**; explain the requirement that groups must not overlap.
16. Test **percent stacking**; confirm viewers still have access to total requests and denominators.
17. Explain why "total requests" must not be stacked with "5xx requests".

### Part D — Drilldown and Verification

18. Pick the top failing route and open Time series/Explore to locate when errors spiked.
19. Search related logs in Loki for the same time range; if trace IDs exist, open Tempo.
20. Verify permissions, data source UIDs, environment, metric names, and labels across the investigation path.
21. Save and reopen the dashboard; confirm rendering does not rely on unsaved editor state.
22. Record PASS/FAIL/NOT TESTED for real data, sorting, stacking, drilldown path, and access permissions.

### Completion Criteria

- **One bar per group** with numeric values sharing a **consistent unit**.
- Queries produce values defined over the **same time range**, without mistakenly summing rate points.
- Able to explain why the leading group by **error count** may differ from the leading group by **error rate**.
- Stacking is used only on meaningfully additive, non-overlapping components.
- Chart has clear title, category labels, tooltips, and investigation links others can follow.

## 14. Self-Assessment Exercises

### Exercise 1 — Choose Visualization

Given four requests:

1. Find which service had the most HTTP 5xx in the past 15 minutes.
2. See which minute checkout's HTTP 5xx rate spiked over 6 hours.
3. Inspect the latency distribution of 100,000 requests across latency buckets.
4. Compare `timeout` log line counts across five services in 1 hour.

Choose among Bar chart, Time series, and Histogram. Explain why one request might also need Table or Explore.

**Hint:** 1 and 4 fit Bar chart after aggregating by service; 2 fits Time series; 3 fits Histogram given actual distribution data. Log line count does not automatically equal failing request count.

### Exercise 2 — Audit Formula

A panel uses `sum by (route)(rate(http_requests_total{status=~"5.."}[5m]))` with title "HTTP 5xx count in 1 hour".

1. What is wrong with the title?
2. To keep the query, what title and unit fit better?
3. To get **HTTP 5xx count across the entire 1 hour**, how should the query change?
4. Why does summing 120 `rate` points spaced 30 seconds apart not automatically equal request count?

**Hint:** `rate` returns requests/s; `increase` over the target counting window fits better. Window length and sampling semantics must stay explicit.

### Exercise 3 — Grouped vs. Stacked

A table has `route`, `total_requests`, and `http_5xx_requests`.

1. Should these two fields be stacked? Why?
2. To build a valid stacked chart, which metric groups are needed?
3. With percent stacking, what extra info do viewers need to avoid misjudging low-traffic groups?

**Hint:** Total already includes 5xx, so do not stack them directly. Split into mutually exclusive parts, such as success vs. error under an agreed definition.

### Exercise 4 — Investigate Empty Results

Bar chart shows only `/payments` and `/orders`, omitting `/cart`.

List at least four valid hypotheses before concluding `/cart` had zero errors: query/filter, metric/label mismatch, time range, absent series, Top N cutoff, permissions, ingest lag, or transformation drop. State how to check each hypothesis.

## 15. Bar Chart Design Checklist

- [ ] Primary question is **comparing groups**, not tracking change over time.
- [ ] Category field is clear, stable, and unique; numeric fields have accurate units.
- [ ] Each bar is computed over the same scope, time range, and unit.
- [ ] Query aggregates properly to one value per group where needed.
- [ ] Verified raw data, Instant/Range query mode, and transformations.
- [ ] Legend, title, axis, and tooltip never confuse **count**, **rate**, and **percentage**.
- [ ] Sorting/Top N makes sense; omitted groups are not misread as 0.
- [ ] Horizontal bars chosen when labels are long or groups are numerous.
- [ ] Grouped/stacked used only when fields can be meaningfully compared/summed.
- [ ] Percent stacking paired with total sample context when needed.
- [ ] Checked missing data, nulls, cardinality, and behavior under time-range changes.
- [ ] Links provided to Time series and Explore Loki/Tempo for investigation.
- [ ] Verified data source UIDs, permissions, and persisted state after saving dashboard.

## 16. Key Takeaways

**Bar chart compares discrete categories using bar length; the meaning of every bar depends entirely on the underlying query and unit.** In Grafana, shape data into **category + numeric value(s)**, aggregate cleanly over a consistent time range, and only then pick orientation, sorting, Top N, grouped, or stacked modes. Never use Bar chart instead of Time series when the question is "when"; never stack overlapping sets or turn error counts into error rates simply by renaming the chart.

A strong Bar chart helps on-call engineers immediately spot notable routes, services, or error classes, understand how measurements are computed, and jump into Explore to verify details in Prometheus, Loki, and Tempo. **A chart is only the doorway to investigation; root-cause conclusions require checking live telemetry, access scopes, and system context.**
