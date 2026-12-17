# Reusing Results When Multiple Panels Need the Same Query

## Goal and Opening Scenario

On the `checkout-api` operations dashboard, the SRE team places four panels side by side:

1. **HTTP requests/s by status class** — Time series splitting 2xx, 4xx, and 5xx.
2. **Total request rate** — Stat showing all requests/second.
3. **5xx ratio** — Stat/Time series showing 5xx errors relative to total requests.
4. **Status breakdown table** — Table showing 2xx/4xx/5xx and latest values.

If all four panels send nearly identical queries to Prometheus on every refresh, the system can spend four times the reading and computation effort on duplicate data. The issue is even starker when 12 panels on a dashboard all run an expensive LogQL query or hit the same high-cardinality set of time series.

Within the **Dashboard Performance** chapter, this lesson explains how to **reuse results when multiple panels need the same query**: choosing the right sharing boundary, using appropriate Grafana features, distinguishing result sharing from caching and precomputation rules, and measuring effectiveness instead of guessing.

The scope of module `OBSERVABILITY_VISUALIZATION_GRAFANA` is designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

### After This Lesson, You Can

- Explain why panels with similar queries can generate multiple requests, increase datasource pressure, and slow down dashboard loads.
- Distinguish **query results**, **dashboard variables**, **transformations**, **library panels**, **query caching**, and **recording rules**.
- Use Grafana's **Dashboard data source** to reference results from another panel **within the same dashboard**, where supported by your deployment version.
- Design a shared source with sufficient time resolution, dimensions, and fields for multiple consumer panels without distorting numbers.
- Build presentation-independent consumer panels from shared query results using Filter/Reduce/Join/Add field from calculation and verify correctness.
- Spot cases where sharing should **not** be used: differing time ranges, filters/tenants, steps, sources, or semantics.
- Know when to move computations to **Prometheus recording rules** or backend pre-aggregation instead of running transformations in the browser.
- Understand how **query caching** lowers backend cost without automatically collapsing all panels into one query.
- Measure query counts, latency, response size, data points, CPU/bandwidth, and SLI accuracy before/after.
- Design fallbacks, test No data/Error states, access permissions, panel dependencies, and Dashboard-as-Code workflows.

> **Key Conclusion:** “Reusing results” does not simply mean copying a PromQL snippet across panels. You need **one source query providing a shared result dataset** from which panels consume what they need, or backend cost reduction via caching/recording rules. Optimization succeeds only when both **performance and data semantics** remain accurate.

---

## 1. The Problem: Multiple Panels, Same Data, Repeated Query Executions

### 1.1. Default Behavior Must Be Measured on a Real System

Normally, each Grafana panel holds its own query configuration and refreshes on the dashboard/panel schedule. If three panels contain the same PromQL expression:

~~~promql
sum by (status_class) (
  rate(http_requests_total{
    service_name="checkout-api",
    environment="production"
  }[$__rate_interval])
)
~~~

the three panels **may** trigger three separate query calls. How much work the datasource actually does depends on Grafana version mechanics, plugins, caches/proxies, backends, and refresh timing.

**Do not assert that the server always runs N computations** based solely on panel count; inspect Query Inspector, network traffic, and datasource metrics. Even when backend results are cached, the browser may still process multiple data frames and each panel incurs its own transformation/rendering cost.

### 1.2. Where Does Cost Usually Live?

| Layer | Work Required | Cost Symptoms |
| --- | --- | --- |
| Browser/Grafana frontend | Sending requests, receiving frames, transforms, rendering | UI lag, rising memory/CPU, sluggish scrolling |
| Grafana server/proxy | Serving queries, managing datasource access, caching if enabled | Query throughput, latency, timeout errors |
| Prometheus/Mimir/metrics backend | Reading series, computing rate/sum/histogram | CPU, memory, query queue, execution time |
| Loki/logs backend | Finding streams, scanning chunks, parsing/filtering | Bytes/chunks scanned, query latency |
| Tempo/traces backend | Searching traces/TraceQL, returning span data | Search latency, returned trace/span volume |
| Network | Transferring requests/responses | Payload size, retries, bandwidth |
| Rendering | Drawing many series, points, tables | Frames, plotted point counts, FPS/interaction |

Optimizing one layer may not help another. For example, caching cuts Prometheus scans, yet 10 multi-row tables still render 10 times.

### 1.3. Three Questions You Must Answer

1. **Are the queries truly identical?** Same datasource, tenant, selector, time range, resolution, variables, and transformation assumptions?
2. **Can the result serve as a common source?** Do panels need the same data frames and differ mainly in visualization?
3. **Which cost dominates?** Backend execution, network transfer, browser transformations, or rendering?

Without clear answers, optimizing “by gut” can make dashboards more complex without making them faster.

### 1.4. Before and After Models

**Without result sharing:**

~~~mermaid
flowchart TD
    D[Dashboard refresh] --> P1[Panel A: Time series]
    D --> P2[Panel B: Total Stat]
    D --> P3[Panel C: 5xx Stat]
    P1 --> Q1[PromQL query]
    P2 --> Q2[PromQL query]
    P3 --> Q3[PromQL query]
    Q1 --> DS[(Prometheus)]
    Q2 --> DS
    Q3 --> DS
~~~

**Sharing results within the dashboard, if data is compatible:**

~~~mermaid
flowchart TD
    D[Dashboard refresh] --> SRC[Source panel: origin query]
    SRC --> DS[(Prometheus)]
    SRC --> A[Panel A: chart]
    SRC --> B[Panel B: Reduce / Stat]
    SRC --> C[Panel C: Filter / Calculate]
    SRC --> T[Panel D: Table]
~~~

Branches downstream of the source panel represent **data dependencies**. Consumer panels can have separate transformations and visualizations; that alone does not guarantee zero request/CPU cost. Verify actual behavior.

---

## 2. Distinguishing Mechanisms Often Lumped Together as “Reuse”

### 2.1. Overview Comparison Table

| Mechanism | What Is Reused? | Cuts Backend Queries? | Scope | Major Limitations |
| --- | --- | --- | --- | --- |
| **Dashboard data source** | Query results of source panel | Can cut duplicate queries when configured right | Panels **in the same dashboard** | Depends on source panel, shape/range/refresh |
| **Library panel** | Shared panel configuration | **Not by default** | Multiple dashboards | UI/config consistency; does not mean single query execution |
| **Dashboard variables** | Filter/query parameter values | Not by default | Dashboard and panels | Can generate extra variable queries |
| **Panel transformations** | Calculations/reshaping inside panel | Not automatically shared across other panels | Each panel receiving data frames | Browser/render cost, lacks omitted source data |
| **Query caching** | Cached query response | Can cut backend work | Depends on edition/plugin/cache scope | Expiry, key, stale behavior, permissions |
| **Prometheus recording rules** | Periodically evaluated expression saved as series | Cuts repeated heavy computation cost | Multiple dashboards/consumers | Storage/cardinality/lag/evaluation |
| **Materialized views/pre-aggregation** | Source-side aggregated data | Backend-dependent | Multiple clients | Freshness, maintenance, scope, and schema |
| **Shared query text/snippets** | Query expression strings | **No** | Code repository/templates | Avoids logic duplication only; still executes independently |

### 2.2. A Library Panel Is Not a Cache

Library panels let you share the same panel configuration across multiple dashboards. Updating the source library panel lets linked dashboards receive the updated config. However:

- Whenever a dashboard opens, each panel instance still has its own query and display lifecycle.
- There is no promise that 10 identical library panels produce exactly **one** query request.
- If performance is required, measure or use Dashboard data source/caching/recording rules per goal.
- Library panels govern **definition consistency**, not result-set sharing.

### 2.3. Variables Are Not “Source Query Results”

A `$service` variable helps multiple panels filter the same service. It does not hold the PromQL/LogQL results panels need. Moreover, query variables themselves may hit datasources on refresh per configuration.

Do not confuse **sharing inputs** with **sharing output data**.

### 2.4. Transformations Are Not Shared by Default

Grafana transformations such as `Reduce`, `Filter fields by name`, `Join by field`, and `Add field from calculation` apply to the data of the panel where they are configured.

Copying transformations to another panel when both panels have their own queries still sends two backend requests. When a consumer panel uses the Dashboard data source pointing to a source panel, the consumer's transformations operate on the referenced results.

Do not assume a consumer panel receives **post-transformation results from the source panel**: in common setups, the Dashboard data source reuses **the source's query result**, while each consumer's transformation/visualization pipeline runs independently. Verify via data frame inspection and your actual Grafana version.

### 2.5. Caching and Recording Rules Have Different Goals

**Cache:** a query can return faster if the request hits a matching cache key within TTL. It does not automatically merge N panels into one panel or allow mismatched time ranges/steps to share one response.

**Recording rule:** precomputes an expression periodically and stores a new metric; dashboards still query that metric on demand, yet each query is lighter. This is **computation reuse**, not automatic sharing of a single response across panels.

### 2.6. Choose Mechanisms by Question

- Need **the same results across panels in one dashboard** → consider **Dashboard data source** first.
- Need **the same panel config across dashboards** → library panels or dashboard templates, without assuming fewer queries.
- Need **the same heavy computation across dashboards/alerts** → recording rules or backend pre-aggregation.
- Have **repeated identical requests over time** → evaluate query caching if supported.
- Primary issue is **too many plotted points/series** → reduce cardinality, resolution, series, transformations, and layout; sharing backend queries alone may fall short.

---

## 3. Dashboard Data Source: Using Another Panel's Results

### 3.1. Concept

Grafana includes a built-in **Dashboard data source** (shown in the datasource picker as “Dashboard” or according to your version's UI). Instead of querying Prometheus/Loki directly, a consumer panel selects **results from another panel in the current dashboard**.

Example:
- Panel A holds the origin query and displays Time series.
- Panel B picks **Dashboard** → **Use results from panel: Panel A**, then Reduces to Stat.
- Panel C also picks Panel A and filters status groups into a Table.
- Panel D picks Panel A and computes derived values from compatible frames.

Goal: **one origin query** supplies data frames for multiple visualizations instead of repeating identical queries across panels.

### 3.2. Important Conditions

1. **Same dashboard:** do not treat this feature as a general service sharing arbitrary query results across separate dashboards.
2. **Source panel exists:** source must hold an origin query for a supported datasource and return useful frames.
3. **Compatible frame shape:** consumers can present/compute only from fields/labels actually present in source results.
4. **Sensible timing/refresh:** test dashboard refresh, time picker, variables, and loading states.
5. **Source does not fail:** if the source query errors or returns no data, all dependent panels may lose data together.
6. **Avoid dependency cycles:** the source panel should query a real datasource; avoid Panel A referencing Panel B while Panel B references Panel A.
7. **Measure before/after:** verify backend requests and render timings on your deployed version rather than relying on theory.

### 3.3. What Cannot Be “Fabricated” from Source Data

A consumer panel can only compute from available fields/labels and resolution. If the source returns:

~~~text
Time    total_requests_per_second
10:00   120
10:01   130
~~~

you cannot accurately derive per-minute `5xx requests/s` from the `total` column alone. Even if successful request counts existed, the source may already have aggregated away the `status_class` label.

For panels to reuse a source for total, 5xx rate, and breakdown, the source must retain **enough granularity**, or separate queries/recording rules are needed.

### 3.4. Source Results and Per-Consumer Transformations

Suppose the origin query returns series by `status_class`. The source panel plots Time series, while consumers:
- Apply `Filter fields by name` or `Filter data by values` as needed.
- `Reduce` to Last to show the latest value.
- `Labels to fields` to turn series into columns if frame shape fits.
- `Add field from calculation` to compute ratios or totals after proper alignment/joining.
- `Organize fields` to reorder or hide display columns.

**Important:** Transformation names and required steps depend on frame shape and Grafana version; inspect frames in Inspect and never hardcode a pipeline blindly without testing.

### 3.5. Limits of “Hidden” Source Panels

A tempting idea is placing the source panel inside a collapsed row or hiding it completely so viewers never see it. However, if hiding/collapsing alters lifecycle, lazy loading, or refresh behavior of the source panel in your Grafana version/plugin, dependent panels may fail to update as expected.

Safer approach:
- Make the source panel a genuinely useful panel, e.g., “Requests by status.”
- If placed in a collapsible row, **test both collapsed and expanded states**, refresh, and time picker.
- Never assume an unrendered panel always executes queries.
- If you need a data source fully decoupled from UI layout, consider recording rules/backend shared queries instead of hidden panels.

---

## 4. Designing the Shared Source Before Creating Dependent Panels

### 4.1. Build a “Data Contract” for the Source Panel

Document:

| Attribute | Must Specify |
| --- | --- |
| Datasource | Type, UID, organization/tenant |
| Query | Exact PromQL/LogQL/SQL/TraceQL |
| Time range | Dashboard window or override |
| Query type | Range query or instant |
| Step/resolution | Sample spacing, max data points, min interval |
| Label dimensions | Service, environment, status, instance ... |
| Fields | Time, numeric values, string labels |
| Unit | Requests/s, %, ms, bytes... |
| Expected cardinality | How many series/frames, max points |
| Freshness | Scrape/ingest cadence, refresh/TTL |
| No data/error | State and dependency behavior |
| Consumers | Which panels consume it and what they require |

This is a **query design artifact**, not a mandatory Grafana schema feature.

### 4.2. Do Not Prematurely Optimize with One “Giant Query”

If a source pulls every service, instance, path, status, and method and pushes them to the browser for filtering, a single backend query can cost more than four lean queries. The returned payload may hold thousands of series, millions of points, and data certain panels/viewers do not even need.

**Principle:** share the **useful intersection** among panels. Do not force every panel on a dashboard onto one single source.

### 4.3. Keep Enough Dimensions for Consumers

Example origin query:

~~~promql
sum by (status_class) (
  rate(http_requests_total{
    service_name="checkout-api",
    environment="production"
  }[$__rate_interval])
)
~~~

Output can include time series by `status_class`:
- 2xx rate.
- 4xx rate.
- 5xx rate.

This set fits:
- Plotting breakdown by status class.
- Summing total requests/s.
- Extracting 5xx rate.
- Building a status table via transformation.

Yet if another panel needs histogram latency, this source query **contains no buckets** and requires a separate query.

### 4.4. Time Resolution Matters

If the source panel has low `Max data points` or a large `Min interval`, reused results may be sparse. A Stat panel taking `Last` may look fine, while a Time series needing fine detail may lose spikes.

Conversely, a source carrying dense points for one detailed panel can force Stat/Table consumers to process unnecessarily large payloads.

A sensible balance can be:
- Panels sharing the **same resolution** use one source.
- High-resolution detail panels stay separate for drilldown.
- Overview panels use recording rules/appropriate aggregations.
- Avoid sizing `Max data points` solely for one small panel when consumers need higher fidelity.

### 4.5. Instant and Range Data Are Not Equivalent

A Prometheus instant query returns values at a single evaluation timestamp. A range query returns a series of points over time. A Time series panel requires history; history cannot be reconstructed from an instant value.

Conversely, a Stat panel taking the last point from a range result can work, yet must account for range window, last non-null semantics, and freshness rather than treating frame reduction as identical to an instant query at “now.”

### 4.6. Units and Semantic Types

If the source returns `requests/s`, consumer panels must preserve that unit. Do not switch unit to `requests` after `Reduce`; reducing a rate series does not convert a rate into total requests over the window.

Similarly:
- `0.025` is a fraction, typically displayed as `2.5%` with the right unit.
- `250` milliseconds does not become seconds just by changing the Unit setting.
- `Last` differs from `Mean`, `Max`, and `Total`.
- `sum over time` of rate samples does not automatically equal total request count; it depends on sample spacing/integration.

### 4.7. Assign Clear Ownership to the Source Panel

Name the origin panel clearly, such as “HTTP request rate by status (shared source),” with a description stating:
- Active query.
- Consumer panels.
- Datasource UID.
- Guidance not to alter labels/time resolution arbitrarily.
- Owner.
- How to test after changes.

You do not need “(shared source)” in the visible title if it clutters UX; keep it in the panel description and Dashboard-as-Code docs.

---

## 5. Step-by-Step Setup: One Source Panel, Multiple Consumers

### 5.1. Prepare Environment and Data

In an authorized Grafana staging or test dashboard:

- Working Prometheus datasource.
- HTTP request counter with `status_class` label (or substitute your actual metric/label).
- Dashboard with time picker and required variables.
- Edit permissions on the test dashboard.
- Access to Query Inspector to observe requests/responses.
- Do not use an Admin account as a proxy for every Viewer when dashboards span multiple tenants.

Pick an easy-to-verify time range, e.g., Last 1 hour, with `service=checkout-api` and `environment=production` if valid test data exists.

### 5.2. Step A — Create the Source Panel

1. Open dashboard → **Add visualization** or panel editor depending on Grafana version.
2. Select the real Prometheus datasource.
3. Build a query returning series by status class, e.g.:

~~~promql
sum by (status_class) (
  rate(http_requests_total{
    service_name=~"$service",
    environment=~"$environment"
  }[$__rate_interval])
)
~~~

4. Choose **Time series** and give a clear title, e.g., `HTTP request rate by status`.
5. Set the proper Unit: `requests/sec` or Grafana's equivalent rate unit.
6. Verify the legend shows `status_class` rather than just query ref `A`.
7. Save the dashboard, keeping panel ID stable.
8. Check time range, labels, and response to confirm the source yields needed frames.

**Practical note:** `status_class` is an illustrative label; if instrumentation provides only `status_code` such as 200/404/500, plan how to group codes properly instead of swapping label names blindly without conversion rules.

### 5.3. Step B — Create a Consumer Panel via Dashboard Data Source

1. Add a new panel or duplicate an existing panel and edit its datasource.
2. In datasource selection, choose **Dashboard** (the built-in Dashboard data source).
3. Locate **Use results from panel** or the equivalent field in your version.
4. Select source panel `HTTP request rate by status`.
5. Inspect the actual data frames and labels received by the consumer.
6. Choose another visualization, e.g., **Stat**.
7. Add appropriate transformations to Reduce/Calculate from source data.
8. Set Display name, Unit, and No value cleanly.
9. Save, reopen the dashboard, and confirm the consumer displays data.

If the UI lacks the Dashboard datasource or options differ, check Grafana version/feature docs; never select Prometheus and copy the query thinking results are shared.

### 5.4. Step C — Create a Table Panel

1. Create a third panel, selecting **Dashboard** data source.
2. Pick the same source panel.
3. Choose **Table** visualization.
4. Inspect raw query frames: is each status class a separate series or a field?
5. Apply `Labels to fields` or `Series to rows` where fitting frame shape/version.
6. Use `Reduce` or calculation mode if the table should display only the latest point.
7. Keep `status_class` and value columns with `requests/s` unit.
8. Avoid arbitrarily converting null to zero; a missing status class may reflect missing series rather than zero rate.
9. Save and cross-check Table numbers against the Time series at the same timestamp.

### 5.5. Step D — Create a Panel Requiring Calculation

The fourth panel aims to display total request rate or 5xx ratio. Two paths exist:

- **Option 1:** transform from source results if sufficient data exists, with proper alignment and denominator checks.
- **Option 2:** keep a dedicated Prometheus query or recording rule for the SLI if browser-side calculation is too complex or error-prone.

Option 1 is **not automatically superior**. If the source returns rounded values or lacks aligned timestamps/labels, summing/dividing frames in the browser may diverge from native PromQL.

### 5.6. Step E — Measure and Compare

Before switching consumers to the Dashboard data source:
- Record Prometheus query request count and latency.
- Record panel count, refresh interval, and time range.
- Record time until dashboard is readable.
- Check frame/series counts and payload sizes.

After switching:
- Open Query Inspector on both source and consumers.
- Observe requests hitting the real datasource.
- Cross-check values, labels, and timestamps.
- Toggle variables or change time range to test refresh.
- Test source No data, Error, and Loading states.
- Test with an appropriately scoped Viewer account.

Claim “reduced query traffic” only with real measurements.

---

## 6. Handling Data Frames Properly Across Multiple Consumers

### 6.1. One Result Set Can Contain Multiple Frames/Series

Grafana represents datasource outputs as **data frames**. A Prometheus range query by `status_class` may return multiple series, each with:
- A time field.
- A numeric value field.
- Labels such as `status_class=2xx`.
- Plugin-dependent field/unit/metadata attributes.

A Table may want labels turned into columns; a Stat expects a numeric field. “Sharing results” requires understanding frame shape, not just looking at charts.

### 6.2. Inspect Before Transforming

On a consumer panel:
1. Open Inspect/Query Inspector or the Data tab.
2. Check data frame count.
3. Check field names and field types.
4. Check series labels.
5. Check timestamps and point counts.
6. Identify nulls/missing points.
7. Only then configure transformations.

Avoid blindly “adding Join then Reduce” without knowing what rows the Join will generate.

### 6.3. Reduce: Operations Must Match Intent

| Reduction | Meaning | Interpretation Risk |
| --- | --- | --- |
| Last/Last non-null | Latest value / latest present value | May be an old sample |
| Mean | Arithmetic mean of returned points | Differs from time-weighted average under uneven steps |
| Max | Maximum value in series | Does not represent current state |
| Min | Minimum value | Does not represent whole period |
| Sum/Total | Sum of values in frame | Not total requests if source is a rate |
| Count | Number of values/rows | Not business request count unless data semantics match |

For example, `Sum` of `requests/s` across 60 one-minute points **is not** total requests in an hour unless integrated over time. This is a common mistake when reusing a rate source query for a “Total requests” Stat.

### 6.4. Joins and Alignment

To calculate `5xx / total` at each timestamp via transformations, series must align in time and dimensions.

Illustrative example:

~~~text
time     rate_2xx   rate_4xx   rate_5xx
10:00       95         4          1
10:01      110         8          2
10:02       80         5          0

total = rate_2xx + rate_4xx + rate_5xx
ratio = rate_5xx / total
~~~

If series have skewed timestamps or 5xx lacks a series, an outer join can introduce nulls; calculations will fail or break unless handled intentionally.

Check:
- Joining by `Time` or exact key.
- Do timestamps share identical step/evaluation points?
- Does a missing series mean “zero errors” or “not instrumented”?
- Are series duplicated due to ungrouped labels?
- Is the denominator strictly greater than zero?
- Does the ratio preserve fractional precision properly?

### 6.5. Never Calculate Ratios from Rounded Rates

If individual status rates are rounded in the UI (e.g., 1 decimal place), deriving ratios from formatted numbers is inaccurate. Grafana transformations should operate on raw numeric fields, leaving display formatting for the final rendering step.

For formal SLIs, computing numerator/denominator in Prometheus or recording rules usually preserves cleaner semantics and avoids fragile frame-layout dependencies.

### 6.6. Distinguish “Total by Service” from “Total by Status”

If the source query uses:

~~~promql
sum by (service_name, status_class) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
~~~

it returns series per service and status class. If a consumer wants a **system-wide** error ratio, define:
- Should services be combined?
- Are services weighted by request volume or averaged across per-service ratios?
- Do all services share identical labels and coverage?
- Are any instances missing telemetry?
- Must environment/tenant separation stay intact?

Averaging per-service `error ratio` values **does not equal** the ratio of total errors to total requests when traffic varies across services.

### 6.7. Transformations Have Browser Cost

A source query returning 1,000 series × 5,000 points pushes 5 million points into the browser. Adding 6 consumer panels running separate Filter/Join/Reduce chains burns heavy CPU/RAM.

In such cases:
- Cut cardinality in PromQL or at the datasource.
- Lower time resolution sensibly.
- Use recording rules.
- Keep only useful series.
- Move some panels to detail dashboards.

Cutting request count alone will not resolve frontend bottlenecks.

---

## 7. End-to-End Example: Requests, Errors, and Breakdown

### 7.1. Operational Requirements

The `checkout-api` dashboard needs:
- Time series of request rates by status.
- Stat of latest total requests/s.
- Stat of 5xx requests/s.
- Breakdown Table by status class.
- Error ratio over time for SLI evaluation.

### 7.2. Source Data

Expected verified query output:
- `2xx`, `4xx`, `5xx` series in the same environment/service.
- Aligned timestamps, suitable sample density.
- Unit `requests/s`.
- Status classes emit series or have consistent zero initialization.
- Freshness verified.

### 7.3. Consumption Diagram

~~~mermaid
flowchart TD
    PROM[(Prometheus)] --> Q[Panel 1: Rate by status]
    Q --> TS[Panel 1 Time series display]
    Q --> ST[Panel 2: Total rate Stat]
    Q --> ERR[Panel 3: 5xx rate Stat]
    Q --> TB[Panel 4: Status Table]
    Q -. weigh accuracy .-> RATIO[Panel 5: Error ratio]
    PROM -. dedicated PromQL / recording rule .-> RATIO
~~~

### 7.4. When Should Panel 5 Use Its Own Query?

If the error ratio panel is a critical SLI, an illustrative PromQL query might be:

~~~promql
sum(
  rate(http_requests_total{
    service_name="checkout-api",
    environment="production",
    status_class="5xx"
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service_name="checkout-api",
    environment="production"
  }[5m])
)
~~~

Guard against zero denominators, absent 5xx series, and missing targets. The query may return empty/NaN/Inf depending on data/expression; **never force it to zero/Healthy** without proof of traffic and coverage.

A dedicated query is often preferable when:
- A fixed evaluation window is required.
- Results must be independent of a source panel or UI layout.
- Alerting/recording rules must match the panel identically.
- Browser-side alignment/Join bugs must be avoided.
- Ratio must display at a different step.
- The source lacks needed dimensions.

### 7.5. Design Conclusion

The goal is not necessarily “5 panels, 1 query.” A better goal is:
- Share **genuinely equivalent queries**.
- Keep dedicated queries for SLIs with distinct semantics.
- Push broadly reused calculations to recording rules where appropriate.
- Show data that is fresh enough, properly scoped, and never falsely Healthy.
- Measure query load and render time before/after.

---

## 8. What Happens When the Source Panel Changes?

### 8.1. Changing the Query Expression

If someone edits the source panel from:

~~~promql
sum by (status_class) (...)
~~~

to:

~~~promql
sum(...)
~~~

the source panel still displays a single total line. Yet consumers expecting `status_class` lose that dimension: the Table, 5xx filter, and error ratio break.

This is a **breaking change to the data contract** across panels.

### 8.2. Changing Panel ID or Deleting the Source

If consumers reference the source panel by ID/selection and the source is deleted, duplicated under a new ID, or refactored in JSON:
- Consumers may fail to locate the source.
- Consumer datasource configs may retain stale references.
- After restore/import/provisioning, dependencies can break.

Keep panel IDs stable when consumers exist, and re-test every dependent panel after source edits.

### 8.3. Changing Variables

If the source query uses `$service` while a consumer hardcodes `checkout-api` in its title, picking `payment-api` changes the numbers while the title stays wrong. That is a **display context bug**.

When sharing results, check:
- Source variables refresh properly.
- Panel titles/legends use dynamic context appropriately.
- No consumer hardcodes the wrong environment/service.
- Data links preserve variables/time ranges.

### 8.4. Refresh and Lifecycle

A source panel in Loading or Query error state can cause multiple consumers to show varying No data/Loading/Error states temporarily. Test:
- Changing time range.
- Clicking Refresh.
- Selecting different variables.
- Opening the dashboard via an absolute-range link.
- Opening during datasource timeouts.
- Opening in a Viewer session rather than Editor.

Reuse creates a **shared dependency point**: less duplication, yet wider blast radius when the source fails.

### 8.5. Data Frame Compatibility Must Be Tested

If the source switches from time series by `status_class` to a table by `status_code`, consumer transformations may:
- Fail to find fields.
- Return No data.
- Produce wrong nulls/sums.
- Trigger incorrect value mappings.
- Lose legends.

Dashboard-as-Code documentation should map dependencies and verify minimum required field names/types/labels.

---

## 9. Choosing In-Dashboard Sharing vs. Recording Rules

### 9.1. Single-Dashboard Scenario

If four panels on one dashboard share the exact same request-rate query and differ only in visualization, Dashboard data source is a sensible candidate:
- Origin data is fetched once per intent.
- Each panel handles presentation independently.
- No backend metrics config changes required.
- Introduces dependency on the source panel and browser transformations.

### 9.2. Multi-Dashboard and Alert Scenario

If the same CPU-heavy histogram p95 calculation appears across 30 dashboards and 12 alert rules, Dashboard data source alone **does not** eliminate duplication **across** dashboards.

In that case, consider:
- Prometheus recording rules.
- Pre-aggregation/recording rules in a compatible metrics backend.
- Appropriate backend query caching.
- Label cardinality optimization and recording metric naming.

### 9.3. When Are Recording Rules Beneficial?

Recording rules fit when:
- Expressions are stable and reused in many places.
- Computation aggregates heavily over many series.
- Dashboards and alerts need identical precomputed output.
- You have access to configure Prometheus/Mimir/compatible backends.
- Extra stored series and evaluation cadence are acceptable.

Not suitable when:
- Queries depend on arbitrary per-user dashboard variables.
- Output cardinality is huge.
- Computing a one-off ad hoc query.
- Ownership of backend rules is unclear.

### 9.4. Prometheus Recording Rule Example

~~~yaml
groups:
  - name: checkout-dashboard-rates
    interval: 30s
    rules:
      - record: checkout:http_requests:rate5m_by_status_class
        expr: |
          sum by (environment, status_class) (
            rate(http_requests_total{
              service_name="checkout-api"
            }[5m])
          )
~~~

This is an example rule file loaded by a compatible Prometheus backend via appropriate configuration; it is not dashboard provisioning YAML. Verify real metric and label names, naming conventions, permissions, rule evaluation interval, high availability, and deployment lag.

Once active, Grafana queries:

~~~promql
checkout:http_requests:rate5m_by_status_class{environment="production"}
~~~

This reads precomputed series instead of re-running raw `rate()+sum` on every panel. Panels may still query this metric independently; recording rules **reduce computation cost**, without guaranteeing a single network request.

### 9.5. Recording Rule Costs

Recording rules increase:
- Stored series count.
- Periodic evaluation cycles and compute overhead.
- Cardinality governance needs.
- Latency: rules might evaluate every 30s while a dashboard refreshes every 5s.
- Rule lifecycle management and semantic drift risk if formulas change.

Never record `status_code`, `user_id`, `request_id`, or high-cardinality labels into a recording metric just so panels can “filter freely”; that can spike storage and query load.

### 9.6. SLI Consistency and Recording Rules

If error ratio feeds both dashboards and alerts:
- Define numerator/denominator and windows explicitly.
- Choose consistent label aggregations.
- Update alerts and dashboards through the same review process.
- Test no traffic, no data, and missing series.
- Document SLI definitions and recording metric name/version.
- Never average per-service percentages instead of computing traffic-weighted ratios when business semantics require total request ratio.

### 9.7. Never Replace a Recording Rule with a “Query Variable”

Dashboard variables can sometimes store a query/expression string or list of values. That is not equivalent to a datasource-side recording rule; every panel still sends expensive queries once interpolated. Always use the right layer.

---

## 10. Query Caching: Cuts Work, Yet Must Respect TTL and Cache Keys

### 10.1. Query Caching Is Not Dashboard Data Source

Both mechanisms solve problems at different layers:

- **Dashboard data source**: a consumer panel reuses results from a source panel **inside the dashboard**, avoiding sending the same query to the real datasource where suitable.
- **Query caching**: when a request matches cache conditions, the system can return a stored response instead of re-executing at the backend; this does not inherently stop panels from firing requests.

Exact caching features depend on Grafana edition/plan, datasource plugin, deployment topology, and configuration. Do not assume every Grafana OSS instance has full UI query caching.

### 10.2. Cache Keys Are Central

Two visually similar queries do not necessarily share a cache key. Factors that can affect keys depending on implementation:
- Datasource UID, credentials, organization/tenant context.
- Query text and request model.
- Absolutized vs. relative time range.
- Step/interval/max data points.
- Variable interpolation.
- Format and query type.
- Permissions and scoping to prevent data from one user/tenant leaking to another.

Never glance at identical PromQL strings and assume a cache hit. Verify behavior on your running plugin/edition.

### 10.3. TTL and Freshness

Suppose cache TTL is 60 seconds:
- A dashboard refreshing every 10 seconds may see stale cached responses within TTL if caching applies.
- Realtime triage dashboards may need higher freshness.
- Daily capacity planning dashboards usually tolerate more lag.

**Cache optimization must respect freshness SLAs.** Never set long TTLs on realtime operational panels without measuring acceptable lag.

### 10.4. How to Test Caching

1. Pick a stable query with consistent parameters.
2. Open Query Inspector or backend query metrics.
3. Run once and measure cold latency/backend work.
4. Re-run with genuinely equivalent requests.
5. Watch for hit/miss indicators if exposed.
6. Vary time range/step/service to observe key sensitivity.
7. Wait past TTL and verify expiry/refresh.
8. Confirm permissions/tenant isolation never leak cached data.
9. Document version/plan/plugin and evidence-backed findings.

### 10.5. Never Use Caching to Mask Overly Heavy Queries

If a query is prohibitively expensive on a cache miss:
- The first load after TTL expiry remains slow.
- A different service or variable still incurs full cost.
- Shifting time ranges frequently yields low hit rates.
- Peak-hour backends may still time out.

More durable solutions include cutting cardinality, tightening query selectivity, optimizing range/step, or adding recording rules.

---

## 11. Loki: Reuse Log Metric Queries or Raw Logs?

### 11.1. Two Distinct Use Cases

**Logs panels** typically need log entries with timestamps, stream labels, and messages. **Metrics-from-logs panels** use LogQL metric queries such as `count_over_time` or `rate` to produce numeric time series.

Example:

~~~logql
sum by (level) (
  count_over_time({
    service_name="checkout-api",
    environment="production"
  }[5m])
)
~~~

One panel can plot entry counts by level; another wants total entries over the same window. If both need the **exact same numerical dataset**, sharing frames like Prometheus and transforming can be considered.

### 11.2. Raw Log Lines Differ from Metric Results

A Logs panel needs:
- Log bodies.
- Per-entry timestamps.
- Stream labels.
- Context and trace IDs.

A LogQL metric query returning entry counts over time **cannot reconstruct log bodies** for a Logs panel. Conversely, a UI-capped Logs panel does not provide a complete dataset to compute exact hourly error totals.

Therefore, never force one shared source between:
- Errors per minute count panel.
- Panel displaying the latest 100 raw log lines.

They are semantically different queries.

### 11.3. Beware Expensive Log Scans

An overly broad LogQL query can:
- Scan vast chunks/bytes.
- Run costly JSON/regex parsers.
- Return massive numbers of streams.
- Delay panel rendering significantly.

Reusing results can cut duplicate runs, yet if one source tries to pull a million lines to satisfy three panels, cost can actually climb.

**Principle:** keep source scope tight, use backend metric-from-log aggregations where needed, and load raw logs only on drilldown.

### 11.4. Loki Caching and Recording Rules

Some Loki deployments support query-frontend caching and ruler/recording rules for metric queries depending on backend config. Exact features depend on version and infrastructure; never assume dashboard LogQL metric queries materialize automatically.

If used:
- Review log selectors/tenants.
- Review retention and ingestion delay.
- Measure cache hit rates/query latency.
- Watch label cardinality.
- Preserve drilldown paths to original log lines.

### 11.5. Avoid Exposing Log Data via Broad Sources

If a source panel fetches raw logs across multiple services/tenants and consumers filter in the browser, sensitive data has already crossed from backend to client. UI transformations **are not data isolation**.

Query and share only data the viewer is authorized to see, enforcing tenant/backend access controls and data minimization.

---

## 12. Tempo: Do Not Arbitrarily Reuse Every Trace Query

### 12.1. Search Differs from Trace ID Lookup

Panels may need:
- Duration statistics from metrics.
- Exemplars holding Trace IDs.
- Searching traces by service/attributes.
- Looking up a specific trace and rendering its spans.

These needs do not share the same data shape. Search metadata cannot construct a full span tree; metric histograms contain no raw traces.

### 12.2. Reuse Only When Result Sets Truly Fit

If multiple panels need the **exact same Tempo search result set** and your Grafana/plugin version supports frame reuse from a source panel, you can test Dashboard data source. However:
- Query formats differ from Time series/Stat.
- Search results carry trace-count limits.
- Sampling/retention affect dataset completeness.
- Traces may arrive after ingestion lag.
- Viewer/tenant permissions must allow access.
- Measure both Tempo and browser costs.

**Never assume every Tempo query returns frames compatible with every visualization.** Inspection and validation are mandatory.

### 12.3. When Are Metrics Better?

To display:
- Requests/s.
- Error ratio.
- p95 latency.
- Traffic trends.

prefer application/RED metrics from Prometheus or compatible metrics backends instead of searching all traces and computing client-side. Tracing aids investigating specific requests; it does not replace properly scoped, covered metrics.

### 12.4. Sampling Breaks “Counts from Traces”

If only 5% of traces are retained, counting trace search results is not actual request count. Reusing search results across multiple panels **does not fix** that bias.

When dashboards display SLIs, data sources and sampling assumptions must be documented explicitly.

### 12.5. Cross-Signal Links Are Navigation, Not Result Reuse

A data link from Time series to Loki, then to Tempo preserves **context**, not a shared query result set across Prometheus/Loki/Tempo.

Do not conflate:
- Carrying the same Trace ID during investigation.
- Sharing a dashboard variable.
- Sharing a cache.
- Reusing an exact query result.

These are four distinct concepts.

---

## 13. SQL and Compatible Sources: Boundaries Between Backend and Panel

### 13.1. One SQL Query Can Serve Multiple Visualizations

Example hourly aggregation query:

~~~sql
SELECT
  date_trunc('hour', event_time) AS time,
  service_name,
  COUNT(*) AS events
FROM application_events
WHERE event_time >= :from_time
  AND event_time < :to_time
GROUP BY 1, 2
ORDER BY 1, 2;
~~~

`:from_time`/`:to_time` merely illustrate parameterization; specific Grafana SQL datasources use their own macro/parameter syntax. Never copy this verbatim to production if your plugin uses different syntax.

If one panel plots events over time and another uses Reduce for totals from the same frame, Dashboard data source can help—**provided** the query result retains enough data and consumer transformations stay semantically valid.

### 13.2. CTEs Do Not Share Results Across Separate Panel Requests

A Common Table Expression inside **one SQL statement** structures logic within that statement. It does not create a shared cache across 5 independent panel queries.

Nor can you assume a DB engine always materializes a CTE or executes it once; query optimizers may inline or materialize depending on engine/version/query.

### 13.3. Materialized Views and Rollups

If multiple dashboards run the same expensive aggregation over a large table, consider:
- Materialized views.
- Summary tables.
- Incremental aggregations.
- Backend caching or appropriate read replicas.

These cut backend cost yet require:
- Refresh/freshness policies.
- Indexes and query plans.
- Data permissions/row filtering.
- Double-counting prevention.
- Late-arriving data handling.
- Clear ownership of aggregation jobs.

### 13.4. Consistent Time and Units

In SQL data:
- Timezone conversions can skew buckets.
- Hourly/daily date truncation can shift boundaries.
- Nulls and missing rows can be mistaken for zero.
- Panels might apply different Reduce functions.

A shared result set works only when all consumers agree on identical time semantics.

---

## 14. How to Tell If a Shared Query Actually Reduced Load

### 14.1. Separate Three Core Metrics

1. **Requests reaching the datasource:** did calls from Grafana to backend drop?
2. **Backend processing cost:** did total query duration/CPU/scanned bytes drop?
3. **User experience:** did time-to-usable, interactivity, and browser CPU/RAM improve?

Cutting request count while inflating payload size 10× may worsen user experience.

### 14.2. Measure with Query Inspector

In panel editor/Inspect, Query Inspector can show:
- Query request parameters.
- Datasource responses.
- Query timings if reported by the plugin.
- Data frames/series/rows.
- Query errors or warnings.

Tab names and fields vary by Grafana version and plugin; do not assume all datasources report identical metrics.

### 14.3. Measure Network and Backend

Where browser DevTools is allowed:
- Observe POST/GET calls to Grafana datasource query endpoints.
- Compare request counts and response sizes.
- Caution: Grafana can batch multiple panel queries or proxy through shared endpoints; **one HTTP request does not always equal one backend query**.

Pair this with datasource metrics:
- Prometheus query count/duration/engine metrics.
- Loki query-frontend metrics and bytes scanned where available.
- Tempo search/query backend metrics.
- Appropriate Grafana server metrics/logs.

Metric names vary by version/deployment; use metrics actually exposed rather than guessing.

### 14.4. Separate Timing Milestones

Track separately:
- DOM/dashboard shell ready.
- First query completion.
- Source panel rendered.
- Consumer panels rendered.
- Dashboard fully interactive.
- Time after switching service/environment variables.

A backend speedup may shorten query latency while row layout and JS transforms keep UI lag high.

### 14.5. Measure Under Equal Conditions

A valid benchmark needs:
- Same dashboard version and viewer.
- Same service/environment/tenant.
- Same absolute time range for stable datasets.
- Same refresh interval/step/max data points.
- Same Grafana/backend versions, or document differences.
- Separate **cold cache** and **warm cache** trials.
- Enough repeated runs to avoid single-request noise.
- Recording both query cost and whether SLI numbers match.

### 14.6. Sample Benchmark Table

| Metric | Before | After | Interpretation to Verify |
| --- | ---: | ---: | --- |
| Panels needing same dataset | 4 | 4 | UX still retains all needed panels |
| Origin queries sharing expression | 4 | 1 | Design target only; measure reality |
| Backend evaluations/refresh | Measured | Measured | Caching/batching may alter expectations |
| Response bytes | Measured | Measured | Shared source might be larger |
| p95 query duration | Measured | Measured | Is backend actually faster? |
| Dashboard usable time | Measured | Measured | End-to-end browser timing |
| Browser memory | Measured | Measured | Are transformations heavy? |
| SLI consistency | PASS/FAIL | PASS/FAIL | Never trade accuracy for speed |

Do not treat placeholder labels in this table as real test results.

### 14.7. Query Load Reduction Formulas Are Estimates

If N panels fire the same query every `R` seconds, **theoretical** requests per minute are:

\[
Q_{\text{before}} \approx N \times \frac{60}{R}
\]

If all use one shared source executing once per cycle:

\[
Q_{\text{after}} \approx 1 \times \frac{60}{R}
\]

For example, four panels at 30s refresh → ~8 requests/min before and 2 after, **only in the simple model**. Reality includes batching, caching, variable-change refreshes, error retries, disabled/hidden panels, plugin behavior, and differing range requests. Measure actual traffic.

---

## 15. Time Range, Refresh, Variables: Conditions That Break Reuse

### 15.1. Time Range Overrides

One panel needs 1 hour for recent trends; another needs 24 hours for a daily average. Even with identical PromQL text, **results are not equivalent** due to differing time ranges.

Choose:
- Separate queries.
- Appropriate recording rules.
- Or a wider source **only if** cost, resolution, and math are verified.

Never force a 24-hour panel to derive numbers from a 1-hour source.

### 15.2. Min Interval and Step

If two panels require:
- Detailed time series every 15 seconds.
- Overview every 5 minutes.

One range query at 15s step transfers extra data for the overview panel. One source at 5m step loses key spikes for the detailed panel.

Choose resolution to fit the most critical consumer while balancing payload; sometimes **two resolution-matched sources** beat a single source.

### 15.3. Differing Refresh Cadences

A near-realtime panel may need 10s refresh; a summary report panel may need only a few minutes. If a shared source runs at the fastest refresh rate, backend and browser pay that cost across consumers. If the source runs too slowly, the realtime panel turns stale.

Match freshness requirements to function rather than forcing everything onto one cadence just to unify queries.

### 15.4. Variables and Query Interpolation

When `$service` changes:
- Source must re-run properly.
- Consumers must display fresh results instead of old numbers under a new title.
- Query variables may trigger separate requests.
- Multi-value/All can spike cardinality.
- Label selectors must preserve environment and permissions.

Test at minimum:
- Single service.
- Multi-service.
- All.
- Service with no data.
- Different authorized environment/tenant.

### 15.5. Ad Hoc Filters

A panel with extra ad hoc filters or custom scoping may not match a shared source's result. If a consumer wants only one failing instance while the source aggregated across the service and dropped the `instance` label, the consumer cannot filter back down to that instance.

### 15.6. Caching Must Respect Time and Tenant Boundaries

Matching URL/PromQL alone does not make a cache entry valid across users with different permissions or datasource tenant contexts. Use only caching designed for those boundaries by the backend/plugin; **never share user A's response with user B** via local storage or workarounds bypassing security.

---

## 16. Cardinality, Response Size, and Browser Limits

### 16.1. “One Query” Is Not Always Cheap

Query:

~~~promql
rate(http_requests_total[5m])
~~~

places no service/environment constraints and can return huge numbers of series. Compared to specific queries:

~~~promql
sum by (status_class) (
  rate(http_requests_total{
    service_name="checkout-api",
    environment="production"
  }[5m])
)
~~~

the first single query can be vastly heavier even though it runs only once.

### 16.2. Trade-Off Between Aggregating Early and Late

Aggregating too early:
- Shrinks data.
- Yet strips dimensions consumers need for filtering.

Aggregating too late:
- Keeps many dimensions.
- Yet pushes heavy cost to the browser.
- Can expose overly broad raw labels.
- Prone to join, duplicate, and missing-series bugs.

Pick the **aggregation point** where data suffices for consumers without excess bloat.

### 16.3. Match Data Type to the UI

If a dashboard only needs:
- Total rate.
- Error ratio.
- p95 latency.

avoid shipping per-request IDs/trace spans or raw log lines to the browser for client-side aggregation. Backend data models should supply those signals as suitable metrics/recording rules.

### 16.4. Chart Limits

Grafana offers `Max data points`, `Min interval`, query range/resolution, and visualization-specific limits. They can trim payloads or rendering work, yet:
- Setting max points too low can hide spikes.
- Downsampling can alter min/max readings.
- Switching from raw series to aggregated series alters semantics.
- Large multi-row tables with long labels can still lag.

Measure both incident-detection fidelity and speed.

### 16.5. Never Mix Unrelated Units Just to Share One Source

Metrics like:
- CPU percentage.
- Requests/s.
- Error ratio.
- Latency milliseconds.

should not be crammed into one “all-KPI” query/frame just because multiple panels sit together. Keep semantics/units/scopes clear; sharing within compatible groups eases maintenance.

---

## 17. Security, Permissions, and Viewing Shared Sources

### 17.1. Consumer Panels Do Not Create New Security Boundaries

A consumer using Dashboard data source receives data from the source panel. If the source query spans multiple tenants or sensitive log fields and consumers only filter via transformations:
- Sensitive data already reached the browser.
- The datasource query exceeded required scope.
- UI filters/hidden columns do not enforce data-level authorization.

Restrict data scope at the source and backend/tenant level, never solely in consumer panels.

### 17.2. Test with a Viewer Account

A dashboard working for an Editor may fail for a Viewer lacking datasource/tenant permissions or Explore access. Verify:
- Dashboard folder permissions.
- Datasource permissions/RBAC per Grafana edition.
- Source panel queries execute under the proper identity.
- Consumers behave cleanly when the source returns Error/Access denied.
- Never publish public snapshots to bypass permissions.

### 17.3. Editing the Source Affects Every Consumer

If an owner edits a source query to widen scope:
- Shared Tables and Stats may accidentally query other tenants.
- Consumers receive no automatic alert that scope widened.
- Review source queries as shared dependencies.

Dashboard-as-Code PRs should state explicitly “Source panel A feeds panels B/C/D”; reviewers must check both source diffs and downstream transformations.

### 17.4. Never Store Credentials in Dashboard JSON

Dashboard-as-Code may hold datasource UIDs, PromQL/LogQL, and panel references, yet must never contain:
- API tokens.
- Grafana session cookies.
- Datasource passwords.
- Loki auth headers.
- Cloud access keys.

Keep secrets in dedicated secret/authorization mechanisms governed by policy.

### 17.5. Recording Rules Need Backend Ownership

Adding recording rules creates new series and increases cluster-wide compute/storage cost. Never treat adding rules as a mere dashboard layout tweak; obtain metrics-backend owner approval and test cardinality, evaluation latency, and retention.

---

## 18. Dashboard-as-Code: Making Dependencies Manageable Configuration

### 18.1. Why Review Panel IDs?

A consumer references a source panel within the same dashboard. When exported to JSON or provisioned:
- Panel IDs may be embedded in the source reference.
- Refactoring/duplicating can change IDs.
- Deleting the source breaks consumers.
- Moving panels across dashboards breaks the same-dashboard model.

Code generators and migrations should preserve stable identities rather than renumbering all panels on every JSON export.

### 18.2. Illustrative Dependency Manifest

~~~yaml
dashboard: checkout-overview
shared_queries:
  - source_panel: http-requests-by-status
    source_datasource: prometheus-main
    consumers:
      - total-requests-stat
      - errors-5xx-stat
      - requests-status-table
    contract:
      metric_unit: requests_per_second
      dimensions: [status_class]
      time_range: dashboard
      resolution: shared
~~~

This is a **documentation manifest**, **not an official Grafana provisioning schema**. Actual panel IDs and references must be verified in dashboard JSON/panel editors per version.

### 18.3. PR Checklist for Source Query Changes

A PR modifying a shared source query should note:
- Source panel ID and title.
- Number of consumers.
- Input datasource and tenant scope.
- Labels/fields before and after.
- Time/step/refresh assumptions.
- Before/after performance benchmarks.
- SLI/No data behavior tests.
- Light/dark mode and Viewer smoke tests.
- Rollback steps if consumers display wrong data.

### 18.4. Never Use Dashboard UIDs for Cross-Dashboard Result Sharing

Even if dashboards A and B share a Library panel or datasource UID, Dashboard data source does not share query results between A and B. Use recording rules/backend aggregations/caching to share computation across dashboards.

### 18.5. Updates and Rollback

If a shared source breaks in production:
1. Record dashboard UID, source panel ID, and commit.
2. Inspect Query Inspector on both source and consumers.
3. Separate backend errors, transformation bugs, and broken links.
4. Revert source/consumer config through the owning deployment flow.
5. Deploy a known-good artifact.
6. Read back Grafana's actual running state.
7. Re-verify consumer panels and Viewer permissions.
8. Never assume rollback succeeded merely because a Git revert merged.

---

## 19. Failure Modes: When Reuse Causes Errors or Slowdowns

### 19.1. Source Returns Empty Results

If the source panel returns No data, consumers cannot “infer” valid zeros. Check:
- Did the query succeed with zero series, or did it error?
- Does the selector match the right service/environment/tenant?
- Was there traffic in the time range?
- Is telemetry fresh and complete?
- Do consumers map `No value = 0`?

Never let a pretty green dashboard of `0` Stats mask a Prometheus target scrape failure.

### 19.2. Source Panel Hits a Query Error

When Prometheus times out or Loki errors, one failing source fails all its consumers together. This is a dashboard-level **single point of dependency**, not necessarily a wider backend outage.

Runbook:
1. Inspect the error in the source's Query Inspector.
2. Compare against Explore/direct query if permitted.
3. Distinguish datasource outage, query cost, and interpolation bugs.
4. Check whether consumers emit misleading messages.
5. If the source is too expensive, cut cardinality or split queries by role.
6. If permissions are missing, fix authorization rather than opening sources publicly.

### 19.3. Source Has Fresh Data Yet Consumers Look “Stuck” on Old Values

Possible causes:
- Panel/query refresh lifecycle.
- Dashboard variable changed while consumer title/transform failed to update properly.
- Unsuitable cache TTL.
- Source panel skipped querying while collapsed/hidden in your version.
- Transformation uses `Last non-null` and pulls an older sample.

Inspect sample timestamps, refresh timing, and actual frames instead of just Stat colors.

### 19.4. Data Duplicated After Join

If two frames lack unique join keys, a Join generates multiple rows for the same timestamp/service. A downstream Stat sum then double-counts.

Fix:
- Define a unique key.
- Keep enough dimensions prior to Join.
- Compare row counts before/after.
- Cross-check one specific timestamp against the origin query.
- Never treat full outer join as an “automatic fix for all nulls.”

### 19.5. Source Aggregated Too Early

If the source returns only `sum(rate(...))` while consumers need status/instance splits, that detail is gone. No transformation, color, or variable can restore it.

Fix: redesign the source query to keep needed dimensions, or accept a second query to balance cost.

### 19.6. Source Returns Too Much Data

If a source pulls every instance/status/path:
- The browser receives many series no single panel needs completely.
- Each consumer runs CPU-heavy transformations.
- Dashboard usable time rises.
- Viewers may receive data beyond their scope.

Fix: group queries by shared scope/resolution, pre-aggregate at the backend, use recording rules, and trim raw sources.

### 19.7. Query Caching Makes Incident Views Stale

With poorly chosen TTLs:
- On-call clicks Refresh yet sees an old sample.
- “Last updated” reflects browser refresh time, not sample timestamp.
- Viewers conclude recovery happened too late or too soon.

Fix: define panel freshness SLOs, verify cache behavior, display sample age, and consider disabling cache on realtime alerts.

### 19.8. Reusing Across Different Time Ranges

Panel A queries 15 minutes; Panel B wants 24 hours. If B reads A's frame and computes a daily mean:
- Data is missing.
- Math produces plausible-looking numbers over the wrong span.
- Users cannot tell unless titles disclose the window.

Fix: dedicated queries/recording rules with the right window. Never equate “same metric name” with “same result.”

### 19.9. Changing UID/Datasource or Panel ID During Provisioning

Changing source panel IDs in JSON breaks consumer references. Changing datasource UIDs can point sources to the wrong tenant or datasource.

Fix: test UIDs, panel IDs, query frames, tenant/permissions, and data links post-deploy; keep a proven rollback artifact.

### 19.10. Caching and Data Authorization

Never cache or share data across users/tenants via custom hacks unaware of authorization. Caches must honor dataset and permission boundaries; panel transformations are UI-only and never enforce security.

---

## 20. Case Study 1 — Four Panels Running the Same PromQL

### Context

The `checkout-api` dashboard has:
- Time series requests by status.
- Stat total requests/s.
- Stat 5xx requests/s.
- Breakdown table.

All four run the same `sum by (status_class) (rate(...))` query, each applying its own Reduce/Filter.

### Observation

With a fixed time range, Query Inspector and backend metrics show query executions scaling with panel count and refresh interval. The UI also lags when changing the `service` variable.

### Solution

1. Keep one Time series source holding the origin query.
2. Switch the other three panels to Dashboard data source.
3. Point **Use results from panel** to the source.
4. Keep each consumer's transformations.
5. Verify totals and 5xx match at 3 timestamps.
6. Measure query count/latency, payloads, and browser CPU.
7. Test No data and variable changes.

### Lesson

The best fit for result sharing is **panels in the same dashboard needing identical frames and time span**. Call it an optimization only after numbers and benchmarks confirm.

---

## 21. Case Study 2 — Fewer Queries Yet Slower Browser

### Context

An SRE pulls all requests across 200 services × 100 instances × 5 status codes into one source query, then points 10 panels at it via Dashboard data source to filter client-side.

### Result

The backend sees fewer query requests, yet responses are huge, the browser runs heavy transformations, and the dashboard takes a long time to become usable.

### Analysis

- Overly broad source.
- High cardinality.
- Aggregation pushed onto the browser.
- Unneeded data transferred over the network.

### Solution

1. Narrow service/environment properly at the datasource.
2. Aggregate by dimensions consumers genuinely need.
3. Split sources by panel group.
4. Use recording rules for heavy repeated calculations.
5. Lower max data points sensibly.
6. Measure browser CPU/memory and time-to-usable.

### Lesson

Fewer requests do not equal lower load; **response size and frontend processing** are part of performance.

---

## 22. Case Study 3 — Library Panel Does Not Reduce Query Load

### Context

A team places a `CPU usage` Library panel on 20 dashboards, believing all 20 dashboards share a single PromQL execution.

### Problem

Library panels share configuration, with no default guarantee that query results are shared across dashboard instances.

### Solution

- Keep library panels for config consistency.
- Measure actual query load.
- Evaluate recording rules for heavy repeated CPU calculations.
- Evaluate supported caching if requests match.
- Cut needlessly fast refreshes.
- Separate critical dashboards from rarely opened reporting dashboards.

### Lesson

**Config reuse ≠ result reuse ≠ computation reuse.** Each technique has distinct goals and limits.

---

## 23. Case Study 4 — Wrong 5xx Ratio from Missing Series

### Context

The source returns 2xx and 4xx series. No 5xx series exists because instrumentation creates it only upon the first error. A consumer panel runs Join, replaces nulls with zero, and reports 0% error ratio.

### Risk

The panel looks healthy without proving metric coverage and denominator validity.

### Solution

1. Check source query and `up` target.
2. Verify metric initialization behavior.
3. Distinguish “zero errors” from “missing telemetry.”
4. For critical SLIs, calculate in PromQL/recording rules with explicit semantics.
5. Show No data/Unknown when evidence is missing.
6. Test both real 5xx and zero request traffic.

### Lesson

Transformations must never turn **missing data** into a **healthy service** verdict.

---

## 24. Case Study 5 — Confusing LogQL Metric Queries with Raw Logs

### Context

A dashboard has a LogQL `count_over_time` panel counting errors per minute and a Logs panel needing the 50 latest error log lines. The author forces the Logs panel to consume the metric panel to avoid a second query.

### Problem

Metric results contain counts, not messages, trace IDs, or structured log metadata. Raw log bodies cannot be recovered through visualization settings.

### Solution

- Keep metric queries for counting/trend visuals.
- Let panels computing different views of the same counts share frames if shapes align.
- Keep a dedicated raw logs query for investigations.
- Add data links from error rate to Loki Explore matching time/service.
- Never use “visible log lines” as the denominator for all errors.

### Lesson

Reuse works only when **semantics and data types** align.

---

## 25. Case Study 6 — Changing Panel ID Breaks Downstream Panels

### Context

A Dashboard-as-Code generator outputs updated JSON numbering panels sequentially by layout order. Adding one panel at the top shifts the source panel ID, while consumers still point to the old ID.

### Symptom

The source panel renders fine. Consumers using Dashboard data source return No data or fail to find their source.

### Solution

1. Diff dashboard JSON before/after.
2. Restore stable IDs or update references deliberately.
3. Maintain a source → consumers inventory.
4. Add CI lint checks for unintended ID changes.
5. Deploy to staging, test refresh/variables and hidden rows.
6. Promote to production only after PASS.

### Lesson

Data-sharing relationships are **version-controlled dependencies**, not trivial UI details.

---

## 26. Case Study 7 — Collapsing the Source Stops Consumer Updates

### Context

To save screen space, a source panel is moved into a collapsible row. In a specific Grafana/plugin setup, when the row is closed, the source query does not execute or update as consumers expect.

### Symptom

Consumers stay Loading, show No data, or hold stale samples when users refresh the dashboard.

### Solution

1. Verify behavior with Query Inspector/network in real Grafana.
2. If the source must run continuously, keep it as a useful panel in an always-visible area.
3. Split sources by consumer group and explore alternative source mechanisms if needed.
4. If data feeds many dashboards, consider recording rules.
5. Test collapsed/expanded rows, time picker, refresh, and variable changes.
6. Document constraints clearly in the dashboard description.

### Lesson

Never rely on “hidden” panels without testing lifecycle; a layout tweak can silently alter data correctness.

---

## 27. Case Study 8 — Cache Hides Fresh System Signals

### Context

A dashboard shows recovery status every 10 seconds, yet query caching has a TTL longer than on-call tolerates. When 5xx rises again, the panel briefly keeps showing stale healthy values.

### Analysis

- Caching was tuned for reporting rather than incident triage.
- UI refresh does not guarantee the backend returned a fresh sample.
- Last sample timestamp was not displayed.

### Solution

1. Define dashboard freshness requirements.
2. Measure actual cache TTL/hit behavior.
3. Lower or disable caching on time-sensitive panels where possible.
4. Display telemetry timestamps/freshness.
5. Separate historical reports from realtime panels.
6. Test against changing data and cache expiry.

### Lesson

Caching is good when it **saves cost without compromising operational decisions**; freshness is always part of dashboard SLOs.

---

## 28. Practice A — Building a Dashboard Data Source from One Source Panel

**Objective:** Keep accurate results across three panels while demonstrating reduced duplicate queries to Prometheus.

### Prerequisites

- Staging Grafana or test dashboard.
- Prometheus datasource with query permissions.
- Metric with multiple series/labels sharing aligned timestamps.
- Edit permissions and Query Inspector.
- No confidential customer data.

### Steps

1. Create dashboard `Shared Query Lab`.
2. Pick a fixed time range or a Last 1 hour span containing data.
3. Add a source Time series panel querying by `status_class`.
4. Record expression and series count in Inspect.
5. Create a Stat with the same origin query and a Reduce transformation.
6. Create a Table with the same origin query converting labels to columns.
7. Measure baseline: query executions/refresh and response times.
8. Switch the Stat's datasource to **Dashboard**.
9. Point **Use results from panel** to the source Time series.
10. Switch the Table to the same Dashboard datasource and source panel.
11. Inspect frames/fields/labels on both consumers.
12. Cross-check values against baseline at matching time ranges and variables.
13. Record request count/backend cost and browser render time afterward.
14. Change time range, service variable, and click Refresh.
15. Safely test source No data and a query error.
16. Document comparison results and observed limitations.

### Results Sheet

| Check | Baseline | Shared | PASS/FAIL |
| --- | --- | --- | --- |
| Source query accurate | Record query | Unchanged | |
| Series and label counts | Record counts | No needed dimensions lost | |
| Stat unit accurate | Record value | Semantics intact | |
| Table records accurate | Record value | No duplicates/missing rows | |
| Backend query count | Measured | Measured | |
| Query latency | Measured | Measured | |
| Dashboard usable time | Measured | Measured | |
| Variable changes | Works | Works | |
| No data/error | Distinct state | Distinct state | |

**Pass Criterion:** Consumer panels use the shared source, match baseline numbers, and show **measured evidence** of query cost change; close-looking yet numerically wrong results fail.

---

## 29. Practice B — Picking the Aggregation Point to Prevent Browser Overload

**Objective:** Compare an overly wide source against a query aggregated to required dimensions.

### Problem

A dashboard has 5 panels tracking request rate, error count, and status breakdown across 12 services. The original source retains `instance`, `pod`, `route`, `method`, and `status_class`.

### Steps

1. Write down the business question for each panel.
2. List the labels each consumer genuinely needs.
3. Estimate label combinations/series when retaining all labels.
4. Run an authorized test query; record series/points.
5. Identify dimensions safe to aggregate in Prometheus.
6. Create a test query using `sum by (service_name, status_class)` if sufficient for consumers.
7. Measure query duration, response bytes, and browser CPU.
8. Test Time series and Table consumers against the new source.
9. Verify ability to distinguish service/status remains intact.
10. Test an instance-level panel; confirm it needs a dedicated query or drilldown.
11. Compare performance selecting one service vs. multiple services.
12. Set acceptable thresholds for series/points.
13. Document source schema and owner for Dashboard-as-Code review.

### Pass Criterion

Learners explain **why keeping fewer labels lowers cost** and **why needed dimensions must not be aggregated away**. Propose a reasonably sized shared source instead of “one giant query.”

---

## 30. Practice C — Recording Rules vs. Dashboard Data Source

**Objective:** Distinguish sharing one response **inside a dashboard** from precomputing expressions **at the backend**.

### Preparation

Use staging Prometheus or a test backend permitting recording rule configuration. Never edit production rules without authorization.

### Steps

1. Pick a PromQL aggregation reused across multiple test dashboards.
2. Record baseline query duration and series count.
3. Review semantics and cardinality.
4. Author a clearly named recording rule aggregating by required dimensions.
5. Validate and deploy the rule file through backend workflow.
6. Wait for rule evaluation and verify the new metric exists.
7. Create a dashboard panel querying the recorded metric instead of the raw query.
8. Compare time range/step, values, and lag against the original query.
9. Check sample freshness relative to evaluation interval.
10. Create a second test dashboard using the same recorded metric.
11. Confirm both dashboards retain independent query lifecycles.
12. Inside one dashboard, add Dashboard data source for two consumers reading the recorded metric's results.
13. Measure backend/query counts and browser response times across options.
14. Test No data/missing rule metric scenarios.
15. Evaluate added rule compute/storage cost.
16. Document optimal selection by workload: few panels vs. many dashboards/alerts.

### Pass Criterion

Produce a table showing **recording rules reduce repeated calculation cost**, while **Dashboard data source reduces duplicate result fetches within a single dashboard**; understand both complement each other rather than competing.

---

## 31. Practice D — Benchmarking, Failure Injection, and Rollback

**Objective:** Verify improvements hold up reliably even when the shared source fails.

### Steps

1. Pick a staging dashboard with three to four panels sharing a query.
2. Fix absolute time range, service, environment, and browser zoom.
3. Record Grafana/backend versions, browser, datasource UID, and refresh interval.
4. Measure baseline with independent queries (multiple trials).
5. Deploy the Dashboard data source version via authorized process.
6. Measure warm/cold behavior if caching applies.
7. Measure backend query count/duration, response bytes, and browser time.
8. Cross-check all SLI values/units across panels.
9. Change time range and variables; record new request counts.
10. Temporarily use a non-matching selector in the test source to trigger No data.
11. Confirm all consumers reflect missing data instead of painting fake Healthy states.
12. Inject a controlled query error in staging and observe downstream errors.
13. Rename/drop a field **in the test copy** to verify transformation dependency.
14. Restore the source query.
15. Test collapsed/visible row states if the source sits in a row.
16. Revert dashboard definition to the known-good revision if tests reveal breakage.
17. Verify source/consumers post-rollback via readback/UI.
18. Write conclusions backed by measurements and observed failures.

### Post-Practice Decision Sheet Template

| Criterion | Pass? | Evidence |
| --- | --- | --- |
| Backend queries reduced | PASS/FAIL | Query inspector + datasource metrics |
| Total latency/bytes did not spike significantly | PASS/FAIL | Benchmark |
| UI usable time acceptable | PASS/FAIL | Browser measurements |
| SLIs and labels accurate | PASS/FAIL | Compared at matching timestamps with Prometheus |
| No data/error displayed honestly | PASS/FAIL | Failure injection |
| Variables/time refresh working | PASS/FAIL | Test scenarios |
| Viewer permissions proper | PASS/FAIL | Viewer identity |
| Real rollback verified | PASS/FAIL | Version readback |

**Pass Criterion:** Reports go beyond “fewer queries” to prove accurate data and resilient behavior when the shared source or datasource fails.

---

## 32. Synthesis Exercise — Picking a Strategy for a 12-Panel Dashboard

### Prompt

A `payments` operations dashboard has:
- 4 panels running the same Prometheus `http_requests_total` query by status.
- 2 panels calculating p95 latency from histogram buckets.
- 2 panels using LogQL metric queries to count errors.
- 1 Logs panel displaying the latest 100 log lines.
- 1 panel searching traces in Tempo.
- 1 Table panel aggregating instance resource metrics.
- 1 panel showing telemetry pipeline health.

The dashboard has 6 variables, refreshes every 10 seconds, and often takes 15 seconds for all panels to load. On-call complains of browser sluggishness. The organization runs Grafana OSS in some environments and Grafana Cloud/Enterprise in others, so caching capabilities vary. The dashboard is provisioned via JSON and alerts link to specific panel IDs.

**Requirements:**

1. Group panels by **identical result set**, not merely identical datasource.
2. Pick at least one group suited for Dashboard data source.
3. Identify panels needing separate queries due to distinct data/semantics.
4. Recommend whether to use recording rules for p95 latency or error aggregations.
5. Explain why LogQL metric results cannot replace the raw Logs panel.
6. Propose how to measure query/backend cost and browser render cost.
7. Set refresh/step/TTL according to needed freshness.
8. Audit cardinality and backend-aggregatable data.
9. Plan testing when changing service/environment variables.
10. Ensure SLI/no-data semantics stay intact.
11. Ensure shared sources do not sit in rows causing unwanted lifecycle issues.
12. Evaluate RBAC/tenant permissions and sensitive data inside results.
13. Note impacts on panel IDs, data links, and dashboard JSON.
14. Write a rollback plan if the source query fails.
15. Prioritize implementation from cheapest to most complex.

### Reference Guidance

A sound solution could:
- Use one Prometheus source by status for the four consumers sharing dimensions/step.
- Keep a dedicated source for latency histograms, moving repeated p95 bucket math to recording rules if justified.
- Never mix the raw Logs panel with LogQL count metrics.
- Share LogQL metric results only where two consumers need the exact same frames.
- Keep the Tempo trace query separate unless result shape/scope match.
- Verify the resource-metrics Table source carries distinct required dimensions.
- Slow down refreshes on non-realtime panels or split dashboards by task.
- Evaluate query caching **only on supported editions/plugins**.
- Benchmark and cross-check SLI values, freshness, and No data/Error states.
- Keep panel IDs stable across deployments and test alert links.

### Proposal Table

| Panel Group | Possible Strategy | Why |
| --- | --- | --- |
| HTTP requests by status | Dashboard data source | Same frames and time range |
| Latency histogram p95 | Separate query/recording rule | Distinct metric semantics, potentially costly |
| LogQL error counts | Can share separate frames | Eligible only with identical metric queries |
| Raw Logs | Separate query/drilldown | Needs raw log lines, not just counts |
| Tempo search | Separate query | Search results and sampling differ from metrics |
| Resource Table | Aggregate at right scope | Different dimensions |
| Telemetry health | Separate query | Must stay independent to detect source data loss |

**Grading Focus:** Learners explain trade-offs, cite benchmark evidence, and plan failure controls. Do not reward “1 query for every panel” if it loses data or inflates resource usage.

---

## 33. Self-Check Questions

### Question 1 — Essence
How does “reusing query results” differ from “copying query text”?

### Question 2 — Query Requests
Can we conclude four panels with identical PromQL definitely make the backend run four times?

### Question 3 — Dashboard Data Source
Where does Grafana's Dashboard data source pull results for a consumer panel?

### Question 4 — Scope
Is Dashboard data source an arbitrary result-sharing mechanism across two different dashboards?

### Question 5 — Library Panel
Do Library panels automatically merge multiple panel instances into one query execution?

### Question 6 — Variables
Does a shared dashboard variable hold the PromQL results for panels?

### Question 7 — Transformations
Why does copying a transformation to another panel not reduce query requests?

### Question 8 — Recording Rules
What do Prometheus recording rules allow you to reuse?

### Question 9 — Caching
At what layer does query caching differ from Dashboard data source?

### Question 10 — TTL
Why is a long TTL unsuitable for realtime incident dashboards?

### Question 11 — Data Frames
What must be checked before choosing a panel as a shared source?

### Question 12 — Cardinality
Why can a single source query “pulling all services” be slower than multiple focused queries?

### Question 13 — Labels
If the source query aggregated away `status_class`, can a consumer recover the 5xx breakdown?

### Question 14 — Time Range
Can a 24-hour panel take data from a 1-hour source query and report daily statistics?

### Question 15 — Resolution
Why do a source's `Max data points`/`Min interval` affect consumers?

### Question 16 — Instant vs. Range
Can an instant query supply full historical time series for a consumer?

### Question 17 — Reduce
Why doesn't summing multiple `requests/s` samples automatically equal total requests in the window?

### Question 18 — Last Non-Null
What risk arises when using `Last non-null` on a source frame if data goes stale?

### Question 19 — Error Ratio
What must be checked when computing `5xx / all requests` from source frames?

### Question 20 — Missing Series
When no 5xx series exists, can we default error ratio to 0% Healthy?

### Question 21 — Loki
Does LogQL `count_over_time` hold raw log messages to build a Logs panel?

### Question 22 — Tempo
Why should trace search counts not serve as request counts under sampling?

### Question 23 — Inspect
Which tools and metrics prove backend queries actually dropped?

### Question 24 — Browser
If backend query count dropped yet the browser slowed down, what factors should be inspected?

### Question 25 — Panel Source
How are consumers affected if a source panel is deleted or its ID changes?

### Question 26 — Collapsed Rows
Should we hide a source panel inside a collapsed row assuming it always refreshes?

### Question 27 — Permissions
Does a consumer transformation filtering `service=checkout` enforce data authorization for that service?

### Question 28 — Caching Support
Can we assume Grafana OSS/Cloud/Enterprise and all datasource plugins share identical query caching?

### Question 29 — Rollback
In Dashboard-as-Code, does a Git revert automatically verify consumers recovered?

### Question 30 — Completion
When is a query-reuse optimization considered truly successful?

---

## 34. Reference Answers

1. Reusing results means consumers receive data frames already queried by the source; copying text only duplicates expressions so each panel may still issue independent requests.
2. No. Batching, caching, versions, and datasource behavior alter backend work; measure with Query Inspector and datasource metrics.
3. From **a source panel's query results within the same dashboard** via Dashboard data source and panel selection.
4. No. Standard scope is panels inside **the same dashboard**; cross-dashboard reuse needs recording rules/backend caches.
5. No. Library panels reuse panel configuration, without sharing result sets across instances by default.
6. No. Variables supply parameters/filters; variable queries themselves can emit requests.
7. Transformations run within a panel's data frame lifecycle and do not share backend queries across separate panels.
8. A periodically evaluated backend calculation stored as a new metric/series so multiple consumers query lightly.
9. Dashboard data source shares results across panels; query caching stores matching responses to cut backend execution on cache hits.
10. Returned data can be older than freshness SLOs even though the dashboard UI just refreshed.
11. Datasource/tenant, query, fields/labels, time range, step, series count, payload, units, freshness, permissions, No data/Error, and consumers.
12. High-cardinality dimensions, large payloads, and heavy transformations can overload backend, network, and browser.
13. No. Aggregated-away dimensions cannot be reconstructed accurately from totals.
14. No. The source covers only 1 hour and lacks samples for 24-hour statistics.
15. They govern sampling/time resolution and payload; consumers needing spikes or fine timelines may lack points.
16. No. Instant queries return values at one evaluation timestamp, lacking historical samples.
17. Rates have units of requests/second; summing rate samples does not integrate requests over time.
18. An old trailing sample may appear as current state; add freshness/No data checks.
19. Aligned timestamps, numerator/denominator, labels, null/missing 5xx, denominator > 0, fraction/percent units, and coverage.
20. No. Verify metric initialization, telemetry health, and traffic; No data is not zero errors.
21. No. Metric results hold numbers by time/labels, lacking raw log messages to populate a Logs panel.
22. Sampling retains only a subset of requests, so trace search counts do not reflect total population.
23. Query Inspector, browser Network where allowed, and backend metrics/logs for query executions, durations, and bytes scanned; measure before/after.
24. Response bytes, series/point counts, transformations, joins, render complexity, browser CPU/RAM, and layout.
25. Consumers lose source references or receive wrong frames; preserve panel IDs/dependency references and test post-deploy.
26. No. Test lifecycle/refresh in your Grafana version/plugin; prefer visible sources or backend shared computation.
27. No. Panel filters are UI/transformation-level; tenant/datasource/backend permissions must enforce data boundaries.
28. No. Caching varies by edition/plan, plugin, version, and configuration; verify actual capabilities.
29. No. Deploy the rollback artifact, read back actual state, and test source/consumers/links/permissions.
30. When data/SLIs stay accurate, No data/Error/freshness hold, measured query/backend or UX cost improves, permissions are not widened, and rollback is verified.

---

## 35. Checklist Before Sharing Query Results Inside a Dashboard

### A. Verify the Right Need

- [ ] Identified which panels send identical or equivalent queries.
- [ ] Clarified purpose and audience for each panel.
- [ ] All consumers truly need the same result/field set, not just the same datasource.
- [ ] Source panel has clear business semantics.
- [ ] Differing time ranges/steps/tenants evaluated for separate queries.
- [ ] Did not sacrifice SLIs or needed granularity just for “one query.”
- [ ] Did not treat Library panels or variables as automatic query-execution sharing.

### B. Dashboard Data Source

- [ ] Running Grafana version includes built-in Dashboard data source and proper setup.
- [ ] Source panel queries a real datasource with verified data.
- [ ] Consumer panels properly select **Use results from panel**.
- [ ] Source and consumers sit **within the same dashboard**.
- [ ] No circular source references.
- [ ] Panel IDs/links not altered accidentally.
- [ ] No untested reliance on hidden/collapsed source panels.
- [ ] Source query/fields/dimensions documented for consumers.
- [ ] Consumers keep accurate transformations, units, and field names.
- [ ] Source No data/Error surfaces honestly across all consumers.

### C. Data Semantics

- [ ] Field names, data types, and labels are accurate.
- [ ] Timestamps and steps fit.
- [ ] Instant and range queries not conflated.
- [ ] Rate distinct from count; summed rate samples not treated as total requests.
- [ ] Error ratio uses matching numerator/denominator.
- [ ] Missing status classes or instances not wrongly turned into zero.
- [ ] Join keys unique and do not duplicate numbers.
- [ ] Missing series/partial coverage detectable.
- [ ] Units/decimals/value mappings retain meaning.
- [ ] Time range overrides accounted for.
- [ ] Cardinality/point/response-size limits confirmed.

### D. Backend and Cache

- [ ] Real datasource/query cost measured.
- [ ] If caching is used, version/edition/plugin verified.
- [ ] Cache hit/TTL meets freshness SLOs.
- [ ] Cache does not mix tenants/permissions.
- [ ] Recording rules considered when heavy math spans multiple dashboards.
- [ ] Recording rule evaluation lag/cardinality/storage accounted for.
- [ ] Source query does not pull broader data than needed.
- [ ] Loki metric queries not misused as raw Logs.
- [ ] Tempo searches not misused as request counts under sampling.
- [ ] SQL/materialized view refresh and time semantics clear.

### E. Benchmark

- [ ] Baseline exists with matching service/time range/variables.
- [ ] Warm/cold cache tested where relevant.
- [ ] Query count or backend execution rate measured.
- [ ] Latency and response bytes measured.
- [ ] Browser CPU/RAM or dashboard usable time measured if UI-bound.
- [ ] Trials repeated to avoid single-run bias.
- [ ] Source and consumer values cross-checked at specific timestamps.
- [ ] Single/multi/All variable states tested.
- [ ] Refresh, time picker, and source query errors tested.
- [ ] Grafana, datasource, and plugin versions recorded.

### F. Security and Lifecycle

- [ ] Source query respects permission/tenant scope.
- [ ] Not relying on consumer filters to protect sensitive data.
- [ ] Verified under an appropriate Viewer identity.
- [ ] No tokens/credentials embedded in dashboard JSON.
- [ ] Source owner and change reviewers designated.
- [ ] Dashboard-as-Code diffs verify panel IDs and datasource UIDs.
- [ ] Rollback artifact and post-deploy readback exist.
- [ ] Query errors never mapped to Healthy/zero.
- [ ] Documentation states when queries must remain separate.

---

## 36. One-Minute Decision Table

| Designer Observation | Consider First | Why |
| --- | --- | --- |
| Three Stats/Tables/Time series need the **exact same frames** in one dashboard | Dashboard data source | Avoids repeating queries and lets each panel transform independently |
| Ten dashboards show the **same panel config** | Library panel | Config consistency; does not cut query execution by default |
| Twenty dashboards and alerts share **one heavy PromQL math** | Recording rule/backend aggregation | Precomputes at source for many consumers |
| Many equivalent requests over time | Query caching if supported | Cuts backend work on cache hits |
| One query returns excessive series/points | Aggregate early, cut labels, split sources | Cuts payload and frontend CPU |
| One panel needs 24h, another needs 15m | Separate queries/sources per window | Cannot derive 24h from 15m |
| One panel needs raw logs, another needs log counts | Keep two data shapes/queries | Metric counts lack log messages |
| One panel needs trace search, another needs RED metrics | Specialized queries | Sampling/trace format differs from metrics |
| Source fields/labels changed | Contract review and consumer tests | Prevents silent downstream breakage |
| Source sits in a collapsed row | Test lifecycle or relocate source | Never assume queries always execute |
| Cache TTL causes stale data | Lower/disable cache per freshness SLO | Optimization never compromises decisions |
| Backend fast yet UI slow | Optimize transformations/visualization | Bottleneck sits post-query |

**Quick Rule:** If inside the same dashboard, sharing the same source dataset, and differing only in **view**, try Dashboard data source. If differing in **semantics**, **scope**, **time**, or **query source**, keep queries separate or reuse computation at the backend appropriately.

---

## 37. Summary and References

### 37.1. Three Layers of Reuse

**Layer 1 — Inside one dashboard:** Use Dashboard data source when multiple panels need identical query results. The source panel queries the backend; consumer panels reference result frames and apply their own transformations/rendering.

**Layer 2 — Query/backend layer:** Use recording rules, materialized views, or backend aggregations to precompute heavy math reused across dashboards/alerts. This cuts computation cost without automatically merging all HTTP requests.

**Layer 3 — Caching and config:** Query caching cuts backend work on repeated requests depending on edition/plugin/TTL. Library panels and variables manage configuration/context, **not result reuse by themselves**.

### 37.2. Invariants to Preserve When Optimizing

- **Same result:** identical datasource/tenant, fields, labels, time range, and resolution.
- **Same meaning:** rate, count, ratio, aggregation, and units unchanged.
- **Fresh enough:** refresh/TTL/evaluation interval satisfies freshness needs.
- **Secure scope:** consumer filters never replace backend authorization.
- **Operational resilience:** source No data/Error surfaces clearly, downstream tested with rollback ready.
- **Measured improvement:** query cost, payloads, and UI responsiveness genuinely improve.

### 37.3. End-of-Lesson Decision Flow

~~~mermaid
flowchart TD
    A[Multiple panels need data?] --> B{Same result frames, time, and tenant?}
    B -- No --> C[Keep separate queries or group by scope/resolution]
    B -- Yes --> D{Same dashboard?}
    D -- Yes --> E[Try Dashboard data source]
    D -- No --> F{Repeated heavy calculation?}
    F -- Yes --> G[Recording rule / backend pre-aggregation]
    F -- No --> H[Query caching if supported and TTL fits]
    E --> I[Check frames, transforms, No data/Error]
    C --> J[Benchmark]
    G --> J
    H --> J
    I --> J
    J --> K{Better performance and accurate numbers?}
    K -- No --> L[Adjust strategy or rollback]
    K -- Yes --> M[Review, deploy, and monitor]
~~~

### 37.4. Official References

- [Grafana — Dashboard data source](https://grafana.com/docs/grafana/latest/datasources/dashboard/)
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/)
- [Grafana — Library panels](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/manage-library-panels/)
- [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/)
- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/)
- [Grafana — Dashboard provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/#dashboards)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Grafana Loki — LogQL metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/)
- [Grafana Loki — Query optimization](https://grafana.com/docs/loki/latest/query/optimize/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/)

Option names, caching capabilities, supported data frame types, and panel behaviors may change by **Grafana version, edition, datasource plugin, and actual deployment**. Examples serve learning purposes only; cross-check documentation for your running version.

### 37.5. Closing Message

A fast dashboard reporting wrong SLIs or hiding No data is dangerous. Conversely, an accurate dashboard firing dozens of duplicate queries and stalling during incidents is also inadequate.

**Reliable workflow:** Identify shared datasets → choose reuse layer → keep enough fields/time resolution → measure backend and browser → verify semantics and permissions → test failures/recovery → deploy under control.

Following those steps ensures result reuse genuinely helps Grafana **reduce query cost, boost consistency, and preserve incident investigation power**.
