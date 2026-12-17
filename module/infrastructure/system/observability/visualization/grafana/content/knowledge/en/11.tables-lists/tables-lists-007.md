# Distinguishing Grouped Bars from Stacked Bars in Grafana

## 1. Objective: Comparing Components or Viewing Totals and Composition?

On a dashboard, metrics are frequently broken down by **categories** such as service, endpoint, namespace, environment, or HTTP response class. The same data table can be visualized in two very different ways:

- **Grouped/clustered bars:** component bars **stand side by side** within each category. The goal is comparing **individual components**.
- **Stacked bars:** a category's components are **placed end-to-end** on a single bar. The goal is comparing **totals and contributing parts**. The **100% stacked** variant normalizes each category to 100% to compare **relative proportions**.

In the **Tables and Lists** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module, this is an important choice when building Grafana panels querying metrics from Prometheus, logs from Loki, traces from Tempo, or compatible sources—combining Explore, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

After this lesson, learners can:

1. Choose **grouped**, **stacked Normal**, or **stacked Percent** based on the operational question.
2. Prepare **category plus multiple numeric columns** data, distinguishing long vs. wide tables.
3. Determine when stacking and 100% normalization are **mathematically meaningful**.
4. Configure Bar chart, legend, axes, order, colors, units, and handle missing data.
5. Avoid confusing **grouped bars** with `GROUP BY` in queries; distinguish Bar chart from Bar gauge and bar-styled Time series.
6. Build a practical example from Prometheus, Loki, or SQL tables, and link out to Explore/Tempo when investigating incidents.

> **Rule of thumb:** **Grouped** answers “which service has more of component A?”; **stacked Normal** answers “which service has a larger total and which components contribute?”; **stacked 100%** answers “how do component shares differ across services?”.

## 2. One Table, Three Presentations

Suppose over the same 30-minute window, the system records HTTP response counts:

| Service | 2xx | 3xx | 4xx | 5xx | Total |
|---|---:|---:|---:|---:|---:|
| checkout | 190 | 10 | 30 | 20 | **250** |
| catalog | 280 | 10 | 8 | 2 | **300** |
| payment | 90 | 0 | 7 | 3 | **100** |

These numbers are **hypothetical study data only**. Assume each request is counted exactly once at the same measurement point, belongs to only one status class (2xx, 3xx, 4xx, or 5xx), and shares the same environment/time range. If that assumption fails, fix the source/query before picking a chart mode.

### 2.1. Grouped Bars: Components Placed Side by Side

Within each service, the 2xx, 3xx, 4xx, and 5xx bars share **the same value-axis baseline** side by side. As a result:

- You can compare **checkout 5xx = 20** directly with **catalog 5xx = 2**.
- You can compare **checkout 4xx = 30** directly with **payment 4xx = 7**.
- Viewers see each component clearly, though no single bar represents the totals 250, 300, 100.

Grouped bars fit best when the focus is **individual component values across multiple categories**.

### 2.2. Stacked Normal: Total Is Bar Height

Segments for each service are **stacked on top of one another**:

- checkout: `190 + 10 + 30 + 20 = 250`;
- catalog: `280 + 10 + 8 + 2 = 300`;
- payment: `90 + 0 + 7 + 3 = 100`.

Bar height shows the **total**, and colored segments show **contributions**. Catalog has the highest total requests in the example. However, the 5xx segment for each service rests on a different baseline height, making **direct visual comparison of 5xx values** harder than in grouped bars.

### 2.3. Stacked Percent: Normalized to 100%

Instead of heights 250, 300, 100, each bar normalizes to **100% of the sum of components within that service**:

| Service | 2xx share | 3xx | 4xx | 5xx | Total |
|---|---:|---:|---:|---:|---:|
| checkout | 76.0% | 4.0% | 12.0% | **8.0%** | 100% |
| catalog | 93.3% | 3.3% | 2.7% | **0.7%** | 100% |
| payment | 90.0% | 0.0% | 7.0% | **3.0%** | 100% |

For instance, checkout has 20 5xx responses out of 250, so 5xx is **8%**. Catalog has 2 out of 300, roughly **0.67%**. Yet **all three bars render at equal height** despite very different total traffic. Looking only at a 100% chart, viewers cannot tell which service serves more requests.

```mermaid
flowchart TD
    Q{Which question needs an answer?}
    Q -->|Compare individual components| G[Grouped: bars side by side]
    Q -->|Compare totals and composition| S[Stacked Normal: sum heights]
    Q -->|Compare relative shares| P[Stacked Percent: every bar 100%]
    G --> A[Shared baseline per component]
    S --> B[Shows total, upper segments harder to compare]
    P --> C[Shows composition, hides absolute scale]
```

## 3. Decision Table: Grouped, Stacked Normal, and 100%

| Criterion | Grouped | Stacked Normal | Stacked Percent |
|---|---|---|---|
| Question | Which component is larger? | Which total is larger and what makes it up? | How do proportions differ? |
| Bar height | **Component** value | **Sum** of parts | **100%** of selected parts |
| Comparing same component across categories | Easiest, shared baseline | Harder for upper segments | Compares **shares** |
| Comparing absolute totals | Requires mental addition/table | Easiest if parts are additive | No: every bar fills 100% |
| Additivity requirement | Not needed for totals, but same scale/unit needed to compare | Mandatory if total is to be meaningful | Mandatory, non-negative, valid denominator |
| Primary risk | Too many bars, cluttered | Wrong totals from double-counting; small segments obscured | Hides absolute traffic; wrong ratios if parts are omitted |
| Suggested use | 5xx errors by service alongside other statuses | Total HTTP requests broken down by status | HTTP status mix by service |

**Terminology note:** `GROUP BY` in SQL or `sum by (...)` in PromQL is **source-side data grouping/aggregation**, not automatically **grouped bars**. Conversely, `Stacking: Normal` in Grafana is a **display setting** and does not change the `sum` formula inside a query.

## 4. Conditions for Meaningful Stacking

Stacked bar height represents a valid total only when components satisfy these conditions:

1. **Same unit:** all in requests, requests/s, bytes, etc.; never mix bytes with CPU cores.
2. **Same time window:** e.g., all counted over 30 minutes or `rate(...[5m])` at the same timestamp.
3. **Same population/scope:** same service, environment, region, tenant, and instrumentation point for comparison.
4. **No double-counting:** one request cannot belong to both 2xx and 5xx when classes are mutually exclusive.
5. **Complete coverage if labeled a total:** `2xx+4xx+5xx` may **omit 3xx**; it is only the sum of selected classes, not "all responses."
6. **Same calculation method:** do not stack raw counters with `increase` or `rate`.
7. **Missing data handling:** losing one status class or one pod artificially shrinks totals.

### 4.1. Example of Invalid Stacking

Someone builds a chart with:

- Gateway request rate: **120 requests/s**;
- Checkout server request rate: **118 requests/s**;
- Loki error-log rate: **5 lines/s**.

You must not stack all three and label the height **243 requests/s**, because requests may be counted **twice** at gateway and server, while log lines/s does not equal HTTP requests/s. All three are numbers, yet not parts of one total.

### 4.2. Percent Stacking Has a Per-Category Denominator

For service `s`, non-negative component values are `v₁, v₂, …, vₖ`. When total `T_s = v₁ + … + vₖ > 0`, the share of part `i` is:

\[
p_{s,i}=\frac{v_i}{T_s}\times 100\%
\]

**The denominator here is the sum of parts actually included in the chart.** If you drop 3xx from the series, 2xx/4xx/5xx still add up to 100%, yet that is **not** 100% of all HTTP responses. If only the `5xx` field remains in Percent stacking, every bar with a positive value shows 5xx as 100% of the **selected set**, not "100% HTTP error rate".

When `T_s = 0` or one component lacks data, you cannot infer an accurate share merely from colors appearing or vanishing. Inspect raw data and null policies.

### 4.3. Negative Values and Percentages

Grouped bars can represent positive and negative values when queries and axes permit. However, **100% stacking** suits **non-negative additive parts** such as requests, allocated bytes, or log counts. For profit/loss deltas, inbound/outbound flows, or negative values, verify rules and Grafana's stacking behavior for negatives rather than interpreting them as shares of a normal 100% total.

## 5. Preparing Data Frames: Wide vs. Long Tables

### 5.1. Wide Table: Ready Directly for Categorical Bar Chart

| service (string) | status_2xx (number) | status_3xx (number) | status_4xx (number) | status_5xx (number) |
|---|---:|---:|---:|---:|
| checkout | 190 | 10 | 30 | 20 |
| catalog | 280 | 10 | 8 | 2 |
| payment | 90 | 0 | 7 | 3 |

In Grafana Bar chart, `service` is the **category field** on the category axis, and the four `status_*` columns are **numeric fields**. Each field becomes a colored/legend series. Set `Stacking Off` for grouped; `Normal` or `Percent` when stacking.

Always verify such tables in **Table/Inspect data** when switching display modes. **Changing Stacking does not make broken math valid if the query already omitted or double-counted data.**

### 5.2. Long Table: Requires Intentional Pivoting

Some sources return:

| service | status_class | requests |
|---|---|---:|
| checkout | 2xx | 190 |
| checkout | 3xx | 10 |
| checkout | 4xx | 30 |
| checkout | 5xx | 20 |
| catalog | 2xx | 280 |
| catalog | 3xx | 10 |
| catalog | 4xx | 8 |
| catalog | 5xx | 2 |

This is **long** format. To produce four components under one service category, you can:

1. **Pivot in the backend query** to emit fields `status_2xx`, `status_3xx`, `status_4xx`, `status_5xx`.
2. Or apply an appropriate transformation such as **Grouping to matrix** (if supported by your Grafana version), setting row = `service`, column = `status_class`, cell value = `requests`.

**Before pivoting**, define how to handle multiple rows with the same `(service, status_class)` pair. If they come from non-overlapping pods, `sum` per pair may work. If multiple rows represent different timestamps, clarify whether you want **current values**, **window totals**, or **averages**. Pivoting does not automatically pick the right business rule.

### 5.3. Time-Series Data Is Not Automatically a Category Table

If results contain `Time, service, status, value` across hundreds of timestamps, a categorical Bar chart may produce excessive groups or require Reduce/Instant. When the question is "which minute did errors spike?", consider **Time series with Bars** rather than treating every timestamp as a service category.

## 6. When to Choose Grouped Bars?

Choose grouped when you want to **compare components against a shared baseline**:

- Comparing `5xx` counts across checkout, catalog, and payment.
- Comparing error counts by `error_type` across services in the same scope.
- Comparing requests/s by status class across clusters.
- Comparing independent component magnitudes when totals are not the focus.

In the example, checkout has 20 5xx responses while catalog has 2. With grouped bars, both 5xx bars start at 0, making the difference easy to spot. Yet if 2xx dwarfs 5xx, 5xx bars become tiny against the axis. Instead of arbitrarily truncating the axis, build **a separate panel for 4xx/5xx** with clear units/legend and keep overall traffic in another panel.

**Limitation:** 20 services × 8 components = **160 bars**, which is too crowded. Reduce groups, use Top N with clear rules, split by cluster, or use Table when viewers need search/multi-row reading.

## 7. When to Choose Stacked Normal?

Choose stacked Normal when you want to **compare totals and contributing parts**:

- Total requests per service broken down by status class.
- Total tasks across **mutually exclusive** states like `queued/running/done` when properly defined.
- Total allocated resources by workload group without double-counting.

Values must be **additive**. In our example, catalog's bar reaches 300, checkout 250, payment 100. When **total volume** matters more than exact share, Normal is better than Percent.

**Drawback:** upper segments do not share a common baseline. To compare 5xx across services cleanly, place 5xx at the bottom via series ordering, or add a dedicated grouped/Time series panel. Keep colors/legends consistent across panels to prevent confusion.

## 8. When to Choose Stacked Percent (100%)?

Choose Percent when you want to **compare composition across categories of different scales**:

- HTTP status class share across services.
- Job type shares within each queue when types are mutually exclusive.
- Log level mix (INFO/WARN/ERROR) across services, when proportions of stored logs are the actual question.

In the example, checkout has **8% 5xx**, catalog ~**0.67%**, and payment **3%**, while every bar stretches to 100%.

**Key hazard:** Service A has 1 failing request out of 2 (50%) and Service B has 200 failing requests out of 10,000 (2%). A has a higher percentage yet far smaller sample size and different impact than B. 100% stacking **hides the denominator**, so pair it with total requests in a Table, Stat, or tooltip.

Per-service 0–1 ratios calculated independently **should never be stacked** across services and called "100% system error rate." Percent stacking only makes sense when parts share **the same denominator within each category**.

## 9. Configuration in Grafana Bar Chart

Menu names vary across Grafana versions, but the general workflow is:

1. **Explore data first:** verify source, query, labels, units, time range, and additive components.
2. Create or edit a **panel**; select **Bar chart**.
3. Prepare the **category field** (e.g., `service`) and **numeric fields** (2xx, 3xx, 4xx, 5xx). If long-shaped, pivot via query or transformation.
4. Set **X-axis/category** properly. For horizontal bars, categories display along the corresponding axis; avoid letting `Time` become the category when comparing services.
5. Set **Stacking = Off** to view grouped bars side by side.
6. Switch **Stacking = Normal** to view totals and composition; switch to **Percent** to normalize to 100% (when supported by your version).
7. Pick **Orientation**: vertical for short labels, horizontal for long routes/services; tune **Group width/Bar width** if available to prevent crowded bars.
8. Set **value axis unit** to match raw data (requests, requests/s, logs/5m, etc.), consistent colors, and readable legends. Under Percent stacking, remember heights are normalized without mistaking the raw unit.
9. Configure **Show values/Tooltip**, category sort order, and thresholds if operationally justified. Add Table/Stat panels when totals must stay visible under Percent stacking.
10. Verify in **Table/Inspect data**; test switching service variables, time ranges, and simulating missing parts.
11. Save the panel with a description covering source, measurement point, included classes, what totals/shares mean, and missing-data handling.

```mermaid
flowchart LR
    E[Explore: verify query]
    D[Category + numeric fields table]
    C[Bar chart]
    M{Display goal}
    G[Off / Grouped]
    N[Normal / Stacked]
    P[Percent / 100%]
    E --> D --> C --> M
    M -->|Compare parts| G
    M -->|Compare totals| N
    M -->|Compare shares| P
```

### 9.1. Query Grouping Differs from Bar Grouping

Do not confuse:

- SQL `GROUP BY service` or PromQL `sum by(service,status_class)`: groups data **at the source**.
- Grafana `Stacking: Off`: displays **components side by side**.
- Grafana `Stacking: Normal/Percent`: displays **components stacked**.

A properly aggregated `GROUP BY` query can be rendered as grouped, Normal, or Percent over the **exact same data**. Conversely, choosing stacked does not make non-additive units stackable.

### 9.2. Value Axis and Colors

For non-negative counts, starting the value axis at **0** keeps bar heights honest. If 2xx overwhelms 5xx, split panels rather than truncating the axis to make 5xx look bigger. Under Percent stacking, bars typically span 0% to 100%.

Use consistent colors per status class across dashboards—for example, red for 5xx if policy dictates. **Bar color is not an alert rule**; alerting on 5xx ratio requires a separate Grafana Alerting configuration with query, evaluation interval, No Data/Error handling, and routing.

## 10. SQL Example: Creating a Wide Table with Conditional Aggregation

Suppose PostgreSQL has a hypothetical table `http_request_events` where each row represents **one unique request** with `created_at`, `service`, `status_class`. Query:

```sql
SELECT
  service,
  COUNT(*) FILTER (WHERE status_class = '2xx') AS status_2xx,
  COUNT(*) FILTER (WHERE status_class = '3xx') AS status_3xx,
  COUNT(*) FILTER (WHERE status_class = '4xx') AS status_4xx,
  COUNT(*) FILTER (WHERE status_class = '5xx') AS status_5xx
FROM http_request_events
WHERE $__timeFilter(created_at)
GROUP BY service
ORDER BY service;
```

This is a **PostgreSQL example in Grafana**, not valid for Prometheus/Loki/Tempo. `$__timeFilter(created_at)` pulls dashboard time bounds when supported by the plugin; verify timezone and timestamp types. Table/column names are illustrative; query accounts should hold read-only privileges as needed.

Results return `service` and four numeric columns ready for Bar chart. Switch Off ↔ Normal ↔ Percent without **rewriting the underlying counts**. If status classes outside 2xx–5xx exist, these four columns **do not sum to all requests**; include the extra group or state what was excluded.

### 10.1. Why Aggregate at the Source?

With millions of events, avoid shipping every row to Grafana just to transform into four columns. SQL `COUNT(*)` per service bounds returned payload size, keeps panels fast, and makes formulas easy to audit. For dashboard service variables, use plugin-supported macros/escaping rather than unsafe raw string concatenation.

## 11. Prometheus Example: Grouping Status by Service

Suppose `http_requests_total` is a **counter** with labels `service`, `environment`, and `status_class`. Note that `status_class` is **hypothetical**; many real systems only emit `status` with codes like `200`, `404`, `500`.

To compare HTTP response rates at a point in time by service and status class:

```promql
sum by (service, status_class) (
  rate(
    http_requests_total{environment="prod"}[$__rate_interval]
  )
)
```

Result unit is **requests/second** over the rate window. In Grafana:

1. Select **Instant query** if you want the Bar chart to compare services at the evaluation timestamp (Instant of `rate` still samples across the lookback window).
2. Inspect labels and series in Explore; switch to Table format or appropriate transformations.
3. With long data (`service,status_class,value`), use **Grouping to matrix** if available to pivot into a wide table.
4. Configure Bar chart with category `service` and fields per status class; compare all three Stacking modes.

**Do not confuse `rate()` with `increase()`:** `rate(counter[5m])` returns requests/s, whereas `increase(counter[30m])` estimates **requests gained in 30 minutes**. Never stack 2xx computed with `increase[30m]` onto 5xx computed with `rate[5m]`, or onto cumulative raw counters.

If `status_class` does not exist, build queries using actual labels (e.g., selectors `status=~"2.."`, `status=~"3.."`...) and combine/pivot by service; do not assume Grafana invents status classes. If a service only had 2xx responses, the 5xx series may be **absent**; verify whether that is missing data or genuinely zero errors before filling 0.

### 11.1. Do Not Stack Independently Computed Error Ratios

A common mistake is taking `5xx_ratio` for checkout and catalog and **stacking** them as "system-wide error rate". Two ratios have different denominators, so summing or unweighted averaging **does not yield the overall error rate**. Compute **total 5xx requests/s / total all requests/s** at the same measurement point and population.

## 12. Loki and Tempo Examples: Limits of Grouping and Stacking

### 12.1. Loki Can Produce Log Counts by Level

If Loki streams have `service`, `environment` labels and JSON logs carry a `level` field, an illustrative metric query is:

```logql
sum by (service, level) (
  count_over_time(
    {environment="prod"}
      | json
      | level=~"info|warn|error"
    [5m]
  )
)
```

The result is **log line count in a 5-minute window** by service/level, assuming actual labels and parsers match. Once normalized/pivoted into a table, use grouped to compare `ERROR` across services, Normal for total INFO/WARN/ERROR, and Percent to compare log-level mix.

Remember **the total here is total selected log lines**, not total HTTP requests. One request can emit many logs, zero logs, or logs can come from background jobs. Logs can also be dropped, delayed, or past retention. Never call ERROR log share the **HTTP 5xx ratio**.

### 12.2. Tempo Does Not Automatically Produce Request Breakdown Tables

Tempo stores traces containing spans per request, start times, durations, and parent/child links. To plot "requests by service/route" from traces, you need **properly generated trace metrics** with defined sampling, dataset, and measurement points. Never sum span durations across a trace and call it "total request latency" across services.

When investigating a service with rising 5xx, Bar chart can pivot to **Explore on Loki** for the same service/time range, then open **Tempo Trace view** via log trace IDs if present. That is **drilldown**, not a reason to stack log lines, request metrics, and span counts on one bar.

## 13. Distinguishing Bar Chart, Bar Gauge, and Bar-Styled Time Series

| Panel type | Primary axis / subject | When to use | What not to confuse |
|---|---|---|---|
| **Bar chart (grouped/stacked)** | Categories: service, route, status | Compare components/totals/shares across categories | Does not show progression over time automatically |
| **Bar gauge** | Value of each field vs. min/max/thresholds | CPU/disk/queue utilization per pod against capacity | Bar represents level vs. scale, not parts of a total |
| **Time series displaying Bars** | Timestamp | Requests/s per minute, error counts per time bucket | Time axis differs from category axis |
| **Table** | Rows–columns, multi-attribute | Read exact numbers, filter, sort many services | Pairs well with stacked Percent to show denominators |
| **Stat** | One or a few summary values | Total requests or headline 5xx ratio | Cannot show multi-component breakdown |
| **Logs** | Event lines and timestamps | Inspect error details | Not aggregated numeric metrics |
| **Trace view** | Span structure of one trace | See which dependency span slowed a request | Not system-wide error proportions |

For multi-dimensional operations, pairing **stacked Normal or Percent**, **Table/Stat** for totals, and **Time series** for history works well. Do not force one panel to answer every question.

## 14. Common Mistakes When Building Grouped or Stacked Bars

| Symptom | Common cause | Fix |
|---|---|---|
| Grouped chart has too many unreadable bars | Too many services × components | Enforce rule-based Top N, split panels, or use Table |
| Stacked total looks abnormally high | Two sources double-count requests, or overlapping classes | Audit population/instrumentation points and class definitions |
| Percent chart shows 100% errors on every bar | Only `5xx` field included in stacking | Add denominator/all parts or compute separate error ratio |
| Shares look identical yet error counts differ hugely | 100% stacking hides total traffic | Add totals in Table/Stat |
| 5xx color suddenly disappears | Series filtered out, label changed, or no data | Check Explore/Inspect, separate 0 from null |
| Service lacks 3xx yet chart draws all colors | Pivot filled 0 or query created synthetic series | Verify meaning of missing values before zero-filling |
| Stacked chart sums bytes with requests/s | Incompatible units | Split panels, do not stack |
| Query runs yet categories are timestamps | Multi-point Range result not reduced/pivoted | Choose Instant or intentional aggregation |
| CPU and error ratio stacked together | Both use % yet have different denominators | Never stack independent ratios |
| Tooltip shows 5xx count labeled as "%" | Unit does not match query | Set unit to requests or requests/s; Percent only for real shares |
| Comparing unequal time ranges | One side counts 5m, another counts 1h | Align windows or switch to consistent rate units |
| Red color assumed to mean active alert | Color/threshold is presentation only | Build dedicated alert rules if notifications are needed |

### 14.1. Three Distinct States

- **True 0:** query has sufficient data and computes 0 for that component, e.g., zero 5xx in measured requests.
- **Null:** a cell/field lacks a valid value; may stem from unrecorded source data or transformations.
- **No data:** query returns no rows/series for the service in scope; may stem from filters, ingest, permissions, or retention.

Never replace null/No data with 0 solely to make every bar show all colored segments. If zero-filling is strictly required for pivoting, verify **absence of a status class truly means 0 events** given the measurement and source semantics.

## 15. Hands-On: Three Ways to Present the Same Dataset

**Context:** operations wants to compare HTTP statuses across checkout, catalog, and payment in `prod` after a deploy. They have Prometheus (`http_requests_total`), Loki (JSON logs), and Tempo (traces). Use the Section 2 illustrative data first to confirm reading conventions; move to real data only after verifying metric/label names.

### Part A — Prepare Data

1. In Explore, choose the right source, verify actual status classes, environment, tenant, time range, and instrumentation.
2. Build a wide table `service, status_2xx, status_3xx, status_4xx, status_5xx`. Use SQL `COUNT FILTER` or Prometheus queries + pivot after choosing Instant.
3. Verify totals: checkout = 250, catalog = 300, payment = 100; cross-check against independently queried totals if available.
4. Confirm all four groups measure requests **over the exact same time span** or requests/s at the same evaluation time.

### Part B — Compare Visualizations

5. Create a Bar chart with `service` as category and the four numeric fields as series.
6. Set **Stacking Off**: point out checkout 5xx=20 > catalog 5xx=2; note pros/cons of grouped bars.
7. Set **Normal**: identify tallest bar (catalog=300) and why height equals the sum of segments.
8. Set **Percent**: compute checkout 5xx = 20/250 = 8%; catalog ~0.67%; payment = 3%; note lost total scale info.
9. Add a Table or Stat showing totals so viewers do not assume equal-height 100% bars share equal traffic.

### Part C — Edge Cases and Drilldown

10. Remove field 3xx; explain why Percent still draws 100% bars while no longer representing all requests.
11. Replace catalog's `status_5xx` of 2 with **null**, then compare with **0**. Note differences in query, transformation, and interpretation.
12. Add a new service with only 2 requests where 1 returns 5xx (50%); compare impact/rate against checkout's 8% and explain why denominators matter.
13. Test Prometheus data in **requests/s** instead of counts; update units and avoid directly comparing counts with rates.
14. From the service with rising 5xx, open Explore and Time series across an absolute window around the spike; inspect Loki logs and Tempo trace IDs if supported. Explain why log line counts do not automatically equal 5xx counts.
15. Save the dashboard with clear title, description, legend, time range, reasonable query cost, and read permissions; when managed via provisioning, commit changes through version control.

### Acceptance Criteria

| Competency | Evidence |
|---|---|
| Mode distinction | Grouped compares parts, Normal compares totals/composition, Percent compares shares |
| Math accuracy | Checkout=250, catalog=300, payment=100; checkout 5xx=8% |
| Data prep | Understands category field, numeric fields, and long/wide pivots |
| Validity | Consistent unit/time/population, non-overlapping parts, valid denominators |
| No data | Distinguishes null, 0, and missing service from results |
| Grafana UI | Configures Stacking Off/Normal/Percent, cross-checks with Table |
| Drilldown | Preserves service/time range when pivoting to Loki/Tempo |

## 16. Self-Check

1. If you only need to compare **5xx requests/s** across 12 services, is grouped or stacked better? Why?
2. To see **total traffic** alongside 2xx/3xx/4xx/5xx mix by service, which mode fits and what additivity conditions apply?
3. Checkout has 20/250 5xx errors, catalog 2/300. Which service has more absolute errors, and which has a higher error share?
4. Why does removing 3xx still produce 100%-tall Percent bars that no longer reflect all responses?
5. Why can't you stack **CPU cores, memory bytes, and error ratio** in one bar?
6. When a status cell is null, can you always fill it with 0?
7. If the horizontal axis shows **time by minute**, which chart type should you consider before a categorical Bar chart?
8. Why doesn't `ERROR` log count from Loki automatically equal HTTP 5xx count from Prometheus?

**Hints:** (1) grouped so the same component shares a baseline; (2) Normal when classes are mutually exclusive and exhaustive; (3) checkout leads on both in the example, though denominator still matters; (4) Percent normalizes over remaining included parts; (5) incompatible units/denominators; (6) no, it could mask lost telemetry; (7) Time series with Bars; (8) one request can emit multiple or zero error logs.

## 17. Key Takeaways

**Grouped bars** support direct component comparisons across categories; **stacked Normal bars** highlight totals and composition; **stacked Percent bars** highlight shares while hiding absolute scale. In Grafana, Stacking is a **display setting** distinct from backend query grouping/aggregation. Stack only components sharing the same unit, time window, and population, with no double-counting and full coverage. With Prometheus, Loki, and Tempo, understand metrics, logs, and traces before turning them into bars; verify with Table, Time series, and Explore, then drill down by service and timestamp during incident analysis.
