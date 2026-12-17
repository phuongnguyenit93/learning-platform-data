# Choosing Tooltips and Legends to Support Series Comparison

## Learning Objectives

After this lesson, learners can:

- Explain the distinct roles of **tooltips** (values at the inspected point) and **legends** (identifying, tracking, and summarizing series) in Grafana's **Time series** panel.
- Choose tooltip modes **Single**, **All**, or **Hidden** based on the operational question; apply appropriate value sorting, series counts, and time context.
- Choose **List** or **Table** legends, placement, and summary calculations like Last, Min, Max, and Mean without equating them to the value under the cursor.
- Format distinguishable series names from Prometheus labels or compatible query results, avoiding duplicate names, missing labels, and wrong units.
- Design a multi-series comparison chart that operators can use to isolate anomalies, open Explore, and investigate further with logs or traces.

## 1. Tooltips and Legends Answer Two Different Questions

A Time series panel in Grafana plots values along a time axis. For example, three lines show HTTP 5xx rates across routes in the checkout service:

| Series | Meaning |
| --- | --- |
| `checkout · /payments · 5xx/s` | HTTP 5xx error rate on the payments route |
| `checkout · /orders · 5xx/s` | HTTP 5xx error rate on the orders route |
| `checkout · /cart · 5xx/s` | HTTP 5xx error rate on the cart route |

When an on-call engineer asks **"Which line is /payments?"**, the answer is in the **legend**. When they ask **"At 14:12, how many errors per second did /payments and /orders have?"**, they need the **tooltip** at that timestamp. When they ask **"Over the past hour, which route had the highest error peak?"**, summary values in the legend or a dedicated query can answer.

These two components complement each other without replacing one another:

| Component | Answers Best | Information Scope |
| --- | --- | --- |
| **Legend** | Which series are displayed? What does this colored line represent? | Series identity and, if configured, statistics across data in the time range |
| **Tooltip** | At the cursor's timestamp, what value does this series or each series have? | Values and context at the inspected position on the chart |
| **Panel title/description** | What quantity is measured, and with which unit and formula? | Overall meaning of the panel and queries |

A multi-line chart whose legend says only `Series A`, `Series B` is hard to use no matter how nice the colors look. Likewise, a tooltip listing 30 lines with truncated labels wastes on-call time hunting for the critical signal. Therefore, design **series identity first**, then choose tooltip and legend behavior.

## 2. Understand Query Output Before Tuning the UI

Grafana receives time series from Prometheus, Loki LogQL metric queries, or other sources. Each series typically carries **labels** or **field metadata** for identification, such as `service`, `route`, `instance`, or `environment`.

Suppose Prometheus has the counter metric:

~~~text
http_requests_total{service="checkout",environment="production",route="/payments",status="500",instance="api-1"}
http_requests_total{service="checkout",environment="production",route="/payments",status="500",instance="api-2"}
http_requests_total{service="checkout",environment="production",route="/orders",status="500",instance="api-1"}
~~~

These are **three distinct series**, even though the first two share the same route. An aggregated query:

~~~promql
sum by (service, route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

returns one series per `(service, route)` pair, representing **HTTP 5xx requests/second**. Because the query aggregated by service and route, individual instances and individual 5xx status codes are no longer distinguished in the result.

When designing tooltips and legends, check the **labels remaining in the result**, not just labels on the raw metric. To compare by instance, adjust the query grouping first. You cannot restore per-instance lines by editing the legend template after aggregation discarded the label.

### 2.1. Workflow for Understanding a Series

~~~mermaid
flowchart LR
    M["Raw metric and labels"] --> Q["Query, filter, grouping"]
    Q --> F["Resulting series/fields"]
    F --> L["Legend: names and statistics"]
    F --> T["Tooltip: values at inspected time"]
    L --> I["Compare and isolate"]
    T --> I
    I --> E["Explore logs/traces when needed"]
~~~

**Query Ref ID** (like `A`, `B`) is the query identifier inside the panel; **data source UID** (like `metrics-prod`) identifies the connection; **legend name** is the series display name. These three concepts are distinct. One Query A can return many series, so `A` alone cannot identify them.

### 2.2. Units and Time Are Part of Identity

If the chart uses `rate(http_requests_total[5m])`, values have unit requests/second. With `increase(http_requests_total[5m])`, values are estimated request increments over a 5-minute window. Dividing errors by total requests and multiplying by 100 yields percent.

A tooltip reading simply `12` is insufficient. Viewers need to know whether it means **12 errors/s, 12 errors in 5 minutes, or 12%**. Configure units in field options and document the formula in the panel title/description so tooltips and legends stay consistent.

## 3. Choosing Tooltip Mode by Comparison Goal

Under Time series **Tooltip** settings, Grafana typically offers **Single**, **All**, and **Hidden**. Field names or extra options vary by version, visualization, and plugin.

### 3.1. Single: Focusing on the Inspected Series

**Single** shows info for one series closest to the user's cursor. Suitable when:

- Many lines appear, yet the operator wants to inspect one closely.
- Overlapping lines make an all-series tooltip excessively tall.
- Users mainly check an individual instance or route after identifying it in the legend.

**Example:** a panel has 40 instances and the operator focuses on `api-7`. Single reduces clutter compared to a 40-row tooltip.

**Limitation:** when comparing **multiple series at the exact same timestamp**, hovering across lines one by one makes it hard to verify values come from the same timestamp, especially in dense data. Prefer All or split out the subset to compare.

### 3.2. All: Comparing Multiple Series at One Timestamp

**All** displays all series with data relevant to the hovered X-axis position, placing values side by side.

Example hovering around **14:12** on an HTTP 5xx/s panel:

| Series | Illustrative Tooltip Value |
| --- | ---: |
| checkout · /payments · 5xx/s | 6.2 |
| checkout · /orders · 5xx/s | 1.8 |
| checkout · /cart · 5xx/s | 0.3 |

Here, `/payments` has the largest value around the cursor, making it the primary candidate for further investigation. **Numbers in this table are hypothetical examples illustrating tooltip reading**, not measured system telemetry.

**Use All when:**

- Comparing routes, services, clusters, or versions at the **same timestamp**.
- Finding which group surged highest during a spike.
- Comparing same-unit percentiles, such as p50 and p95 latency.

**Caveat:** All grows unwieldy if a chart has hundreds of series. Tooltip mode cannot fix high cardinality or a query returning excessive labels. Use filters, top N, grouping, or drilldown dashboards to keep series count meaningful.

### 3.3. Hidden: When Tooltips Get in the Way

**Hidden** suppresses tooltips during chart interaction. Consider when:

- The chart communicates overall shape or high-level trends, while exact figures live in another panel.
- Tooltips obscure key chart regions in a tight layout.
- A wallboard/kiosk display needs a clean, popup-free interface.

**Trade-off:** operators lose quick cursor value inspection. For incident-triage dashboards, Hidden is rarely the first choice unless a Table, Stat, or drilldown path supplies all needed numbers.

### 3.4. Quick Selection Table

| Task | First Mode to Try | Reason |
| --- | --- | --- |
| Read values of one specific instance | Single | Low clutter, focused on one line |
| Compare 3–10 routes during a shared error surge | All | Shows multiple series together at hover position |
| Track p50, p95, and p99 of a single service | All | Compares percentiles sharing the same unit |
| Dense chart with 100–200 instances | Single, while reducing series | All becomes huge and hard to scan |
| Kiosk overview needing no cursor numbers | Hidden if suitable | Keeps popups off the chart |
| Investigate an anomaly at an exact timestamp | All or Single, plus Explore | Tooltip guides; exact verification belongs at the source |

No single mode is "best" for every panel. Pick based on **series count, interactivity needs, and the operational question**.

## 4. Row Sorting and Tooltip Size

In Grafana versions supporting it, **All** tooltips may allow **Values sort order** such as unsorted, ascending, or descending, plus max height limits so tooltips do not cover the entire panel.

**Descending by value** helps spotlight the highest-error route or deepest queue at the cursor. **Ascending** helps find unusually low throughput or lowest success rates. **Default/unsorted order** fits when series must stay in a stable sequence for scanning across multiple timestamps.

However, sorting by value causes **row order in the tooltip to jump around as the cursor moves**. When tracking one route across timestamps, a shifting list becomes hard to follow. Keep series names crisp, and enable dynamic sorting only when finding extreme values is the main goal.

### 4.1. Handling Zero Values and Missing Data

Some settings let you hide zero values from tooltips or filter displayed items. When doing so, make sure hiding zeros does not trick viewers into thinking a series does not exist. Distinguish:

- **0:** a valid measurement equal to zero at a timestamp.
- **Null/No data:** no valid value at the inspected timestamp.
- **Series absent:** the query returned no matching series in the selected range.

A tooltip may omit a series when samples are missing, depending on the data source and interpolation/display options. Never conclude **"the service has zero errors"** simply because it is missing from the tooltip.

### 4.2. Timestamp Alignment When Comparing

Series may differ in scrape interval, query step, rate window, and ingest lag. An **All** tooltip creates a side-by-side snapshot near one X position, yet that does not guarantee all underlying raw samples were recorded at the exact same instant.

Inspect timestamps and intervals whenever high precision is required. Specifically:

- A `rate(counter[5m])` curve is an estimated rate over a **5-minute window** at each evaluation point, not events occurring solely in the hovered second.
- A point from LogQL `count_over_time(...[5m])` is likewise a window aggregate.
- Series with gaps or missing samples render or drop differently depending on Connect null values and plugins.

Tooltips support fast orientation; confirming root cause requires **raw queries, logs, and traces**.

## 5. Legend: List or Table, and Where to Place It?

Legends generally control **display mode**, **placement**, and accompanying **summary statistics**. For Time series, the two common modes are **List** and **Table**.

### 5.1. List: Compact for Identifying Lines

In **List** mode, the legend focuses on displaying each series name with its color indicator. Best when a panel has a few lines and the main goal is identifying which line means what.

Example:

~~~text
● checkout · /payments · 5xx/s
● checkout · /orders · 5xx/s
● checkout · /cart · 5xx/s
~~~

Dot colors here are illustrative only. Actual colors come from Grafana palettes, field config, and overrides.

### 5.2. Table: Comparing Summary Statistics Over the Viewed Range

In **Table** mode, the legend displays series names alongside calculated columns. Example:

| Series | Last (not null) | Min | Max | Mean |
| --- | ---: | ---: | ---: | ---: |
| checkout · /payments | 1.2 | 0.0 | 8.7 | 2.1 |
| checkout · /orders | 0.4 | 0.0 | 2.9 | 0.6 |
| checkout · /cart | 0.1 | 0.0 | 0.9 | 0.2 |

Numbers are hypothetical, sharing unit **HTTP 5xx requests/second**. The table shows `/payments` had the highest **Max** within the returned data of the selected time range. Yet **Last (not null)** does not have to equal the tooltip value at 14:12; it summarizes the series across the whole viewed window.

Table mode helps compare:

- **Last / Last (not null):** final point or most recent non-null returned value, depending on the reducer.
- **Min / Max:** smallest/largest value among the evaluated series points.
- **Mean:** arithmetic mean of returned points per the reducer; not automatically a time-weighted average.
- **Total / Sum:** sum of returned point values across the processed points—**not equal to total requests** if points represent requests/second.
- **Count:** number of values/points in the reduction, not application requests.

Exact calculation names and null handling vary by Grafana version. Check available reducers under Legend values / standard calculations in your running version.

**Important:** To get total HTTP 5xx requests over 1 hour, write a proper query such as `increase` on the counter over that interval, with accurate title and unit. Never sum requests/s points in the legend and call it "total errors in the hour," because step, point count, and spacing govern point sums.

### 5.3. Bottom vs. Right Placement

**Bottom** fits short legends or narrower panels. It preserves nearly full horizontal width for the plot, though long names wrap and consume vertical height.

**Right** fits Table legends with multiple columns or long series names, especially on wide monitors. However, placing the legend on the right **narrows the plot area**, which can alter automatic query resolution and reduce plotted points horizontally.

| Layout | Benefit | What to Verify |
| --- | --- | --- |
| List + Bottom | Compact, clean with few series | Do long names wrap and eat too much height? |
| List + Right | Readable names on wide screens | Is the plot area still wide enough? |
| Table + Bottom | Compare summary stats under chart | Is there enough vertical height for rows/columns? |
| Table + Right | Convenient for names plus several stat columns | Are plot width and column widths balanced? |

Never cram 100 series into a long scrolling legend. With too many names, revisit **filtering or splitting panels** before resizing the legend.

### 5.4. Legend Values Depend on Time Range and Data

Switching the time picker from **Last 15 minutes** to **Last 24 hours** changes Min, Max, Mean, and Last because the evaluated span changed. If Grafana adjusts query step or `$__rate_interval`, summary stats can also reflect different resolution/smoothing windows.

Therefore, when sharing a screenshot or claiming "Max of /payments was 8.7 errors/s," always include **time range, query, unit, and service/environment scope**. A Max across returned points **cannot guarantee catching a micro-spike shorter than the query step**.

## 6. Naming Legends After Remaining Query Labels

With the Prometheus plugin, the **Legend** field supports label templates such as:

~~~text
{{service}} · {{route}} · HTTP 5xx/s
~~~

When the query returns `service=checkout` and `route=/payments`, the display name formats from that pair. Using only:

~~~text
{{service}}
~~~

gives every checkout route **the exact same legend name**. Viewers can barely tell lines apart when palettes shift or lines cross.

### 6.1. When Grouping by Service, Show Only Service

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

Appropriate legend:

~~~text
{{service}} · HTTP 5xx/s
~~~

Do not reference `{{instance}}` or `{{route}}` after aggregation removed them. To compare routes, switch to `sum by (service, route)` first, then template by route.

### 6.2. When Comparing Environments, Keep Environment

~~~promql
sum by (environment, service) (
  rate(
    http_requests_total{
      service="checkout",
      environment=~"production|staging"
    }[$__rate_interval]
  )
)
~~~

Legend:

~~~text
{{environment}} · {{service}} · requests/s
~~~

Labeling both series `checkout requests/s` risks mistaking staging for production during triage. If a panel hard-filters production, the legend can omit environment, provided the panel title or variable states the scope clearly.

### 6.3. Multiple Queries in One Panel

Suppose Query A returns throughput and Query B returns HTTP 5xx/s, both in requests/second:

**Query A:**

~~~promql
sum by (service) (
  rate(http_requests_total{service="checkout",environment="production"}[$__rate_interval])
)
~~~

**Query B:**

~~~promql
sum by (service) (
  rate(http_requests_total{service="checkout",environment="production",status=~"5.."}[$__rate_interval])
)
~~~

If both use `{{service}}`, both display `checkout`. Give them distinct legends:

| Query | Suggested Legend |
| --- | --- |
| A | `{{service}} · all requests/s` |
| B | `{{service}} · HTTP 5xx/s` |

Sharing an axis and unit lets you compare magnitudes. Still, **5xx is a subset of all requests**, so never stack them as disjoint parts—that double-counts in total height.

To compare error ratio (%) alongside throughput (requests/s), use **two panels** because units and questions differ. An All tooltip mixing two units cannot establish a unified "larger vs. smaller" ordering by raw number alone.

## 7. Tooltips and Legends Must Match the Data Type

### 7.1. Counters and Rates

With counter `http_requests_total`, plotting cumulative counts produces an ever-climbing line that drops unexpectedly on restarts. To compare throughput, `rate` usually fits better:

~~~promql
sum by (route) (
  rate(http_requests_total{service="checkout"}[$__rate_interval])
)
~~~

Set legend `{{route}} · requests/s`; tooltips also display requests/s. Never call the value "total requests" merely because a tooltip number looks like a count.

### 7.2. Percentages and Error Ratios

To compare **HTTP 5xx rate (%) by route**, divide errors by total requests over the same scope:

~~~promql
100 *
sum by (route) (
  rate(http_requests_total{service="checkout",environment="production",status=~"5.."}[$__rate_interval])
)
/
sum by (route) (
  rate(http_requests_total{service="checkout",environment="production"}[$__rate_interval])
)
~~~

Panel title should be `Checkout – HTTP 5xx rate by route (%)`; legend shows the route. Choose the percentage unit matching this expression's 0–100 scale; do not multiply by 100 again in display settings.

**Denominator note:** A route with 1 error / 2 requests (50%) differs vastly from one with 100 errors / 10,000 requests (1%). An All tooltip showing only percentages can pull focus toward a low-traffic route. When prioritizing impact, pair with requests/s or a table showing request volume.

With a zero denominator, the ratio is undefined; if an error series does not exist, division may return No data instead of 0%. Never convert all missing data into "0% errors" arbitrarily.

### 7.3. Latency Percentiles

With a request duration histogram, **p50** and **p95** can share one panel because both share the latency unit:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[$__rate_interval])
  )
)
~~~

A second query replaces `0.95` with `0.50` for p50, using distinct legends `checkout · p95 latency` and `checkout · p50 latency`. When the metric is in seconds, set display unit to seconds or convert to milliseconds consistently.

An All tooltip shows **the gap between p50 and p95 at the same timestamp**. If p95 climbs while p50 holds steady, a tail of slow requests exists; inspect distributions, logs, and traces before inferring root cause. Histogram percentiles also depend on bucket granularity and sample counts.

Do not place a seconds p95 query beside requests/s throughput on a single axis just to pack lines onto one chart.

### 7.4. Log Metrics and Trace Links

Loki can feed time series from LogQL queries:

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout",environment="production"} |= "timeout" [5m]
  )
)
~~~

Suitable legend: `checkout · log lines containing timeout / 5m`. This is a **count of log lines in a 5-minute window**, not failed requests or lines/second. When plotting multiple services, preserve `service_name` so legends distinguish them.

For **raw logs**, Explore/Logs view is the right place to read timestamps and messages; Time series tooltips do not replace reading logs. For **Tempo traces**, inspect spans in trace view to follow request execution. A TraceQL query like:

~~~traceql
{ resource.service.name = "checkout" }
~~~

is a trace search query and does not natively produce a numeric series for Time series. You can link from a metric point or a log containing a trace ID to Tempo when data sources, derived fields/correlations, and permissions are configured.

## 8. Hands-On Configuration in Grafana

Menu labels differ across versions and setups. For a Time series panel, the workflow is usually:

1. **Open the dashboard and Edit the panel.** Check data source UID, queries, time range, and variables before tweaking display settings.
2. **Inspect query output.** Verify series count, remaining labels, units, values, and time span. Use Query inspector or Explore if results look unexpected.
3. **Select Tooltip mode.** Try All to compare routes at one timestamp; try Single for dense charts or focusing on one line; use Hidden only with clear presentation justification.
4. **Choose tooltip sort order** if supported. For HTTP 5xx/s, descending spots the highest-error route; verify whether dynamic reordering makes tracking hard.
5. **Choose Legend mode.** Use List for quick identification, Table when Last/Min/Max/Mean matter. Keep only statistics that inform decisions; too many columns clutter the panel.
6. **Choose Legend placement** to fit layout. Bottom for compact panels, Right for wide screens with multi-column tables, verifying the plot remains readable.
7. **Name the series.** Use label-based legend templates or field Display name/overrides; verify no duplicate names arise from dropped labels.
8. **Test interactively.** Hover over anomalies, change time ranges, toggle variable selections, and compare numbers with Explore.
9. **Apply and Save dashboard** per UI. Reopen in view mode to verify settings persisted.

### 8.1. Suggested Configuration Example

| Component | Illustrative Setting |
| --- | --- |
| Panel | Checkout – HTTP 5xx/s by route |
| Source | Prometheus production, UID `metrics-prod` |
| Query | `sum by (service, route) (rate(...[$__rate_interval]))` |
| Visualization | Time series |
| Unit | requests/second |
| Tooltip mode | All |
| Tooltip sort | Descending when hunting top offender |
| Legend mode | Table |
| Legend placement | Right when screen is wide enough |
| Legend name | `{{service}} · {{route}}` |
| Legend values | Last (not null), Max; optionally Mean if helpful |
| Drilldown | Data link/Explore Loki with matching time range, service, and environment |

This is a starting baseline. When a panel has too many routes, switch to top N or a separate Table instead of keeping hundreds of rows in tooltips/legends.

## 9. Investigation Scenario: Three Routes Generating Errors Together

Suppose during an on-call shift, the checkout panel shows three lines: `/payments`, `/orders`, and `/cart`. Illustrative HTTP 5xx/s values:

| Timestamp | /payments | /orders | /cart |
| --- | ---: | ---: | ---: |
| 14:00 | 0.1 | 0.1 | 0.0 |
| 14:05 | 0.2 | 0.1 | 0.0 |
| 14:10 | 3.7 | 0.6 | 0.2 |
| 14:12 | 6.2 | 1.8 | 0.3 |
| 14:15 | 2.4 | 0.8 | 0.1 |
| 14:20 | 0.3 | 0.2 | 0.0 |

*This table illustrates tooltip and legend interaction only; it is not live telemetry.*

### 9.1. Question 1: When Did Errors Start Rising?

Examine the time series along the time axis over 13:55–14:25. Tooltips help read 14:10, 14:12, and 14:15. If the panel uses a 5-minute `rate` window, values at these marks are estimated rates over **lookback windows**, not exact errors occurring inside one single second.

### 9.2. Question 2: Which Route Spiked Highest at 14:12?

Select **Tooltip: All**, optionally sorted descending. At 14:12, `/payments` has the largest value in this example. Yet **highest errors/s does not always mean highest error rate** when request volumes differ across routes. Cross-check throughput or error rate (%) when prioritizing triage.

### 9.3. Question 3: Which Route Had the Highest Peak Over the Whole Span?

Select **Legend: Table** with the **Max** column for the active time range. `/payments` shows the highest peak in the sample table. Still, Max over returned points can miss a micro-spike shorter than the query step or falling between scrapes; when in doubt, zoom in and inspect detailed telemetry.

### 9.4. Question 4: Where to Investigate Next?

Select `/payments` and the relevant timeframe, then open Explore Loki filtered by service, environment, and error message. If logs carry a trace ID and links are configured, pivot to Tempo to inspect spans. Tooltips and legends help **pick the right target**, without proving root cause on their own.

### 9.5. What If `/payments` Does Not Appear in the Tooltip?

Do not rush to conclude `/payments` recovered to zero errors. Check:

- Does the `/payments` series exist in the query output?
- Does the query filter the right route/status/environment?
- Does the data source hold data for this time range and tenant?
- Is there a gap from failed scrapes, No data, or insufficient samples for `rate`?
- Is a setting hiding zero values or filtering certain series out of the tooltip?
- Did a transformation or field override rename or hide the series?

An absent line differs from a validly measured zero.

## 10. Mistakes That Make Tooltips and Legends Misleading

| Issue | Consequence | Improvement |
| --- | --- | --- |
| Legend shows only `checkout` across routes | Multiple lines share the same name | Use `{{service}} · {{route}}` when both labels remain |
| Query uses `sum by (service)` yet legend uses `{{route}}` | Series names missing or broken | Keep route in `by (...)` if needed, or update legend |
| All tooltip with 200 instances | Huge tooltip covers plot area | Reduce series, group by service, or use Single |
| Tooltip Hidden when hunting spike timestamps | Cannot read values on hover | Pick All or Single as needed |
| Descending tooltip sort unnoticed | List order shifts under cursor, hard to track one series | Check names; consider stable order |
| Reading Legend Mean as cursor value | Confuses range summary with single-point value | Distinguish legend calculation from tooltip |
| Using Legend Total on requests/s and calling it total requests | Wrong unit and math | Use `increase` query or proper integration for the question |
| Reading Max over 7 days with huge query step | Short peaks may be missed | Zoom in, inspect step and scrape interval |
| Comparing p95 latency (ms) and throughput (req/s) numerically in All | Values do not share units | Split panels or clearly state axes/units |
| Treating an absent series as zero | Hides missing data or permission errors | Check No data, query, and ingestion status |
| Label contains request ID or dynamic URL | High cardinality and unreadable legend | Normalize routes; use logs/traces for per-ID detail |
| Right legend consumes most of the panel | Plot becomes cramped | Switch to Bottom or trim columns/names |
| Fixed Display name applied across all fields | Every line gets the same name despite labels | Use label templates or targeted overrides |
| Tooltip shows wrong environment due to wrong UID | Investigates wrong system | Verify UID, URL, environment variable, and permissions |

## 11. Pre-Save Panel Checklist

- [ ] **Panel title** states the metric, measurement, service, and unit clearly.
- [ ] **Data source UID** points to the right backend and environment.
- [ ] **Query and aggregation** preserve the labels needed to distinguish series.
- [ ] **Legend** gives each series a distinct name rather than relying on color alone.
- [ ] **Tooltip mode** fits series count and comparison task; tested hovering key timestamps.
- [ ] **Last, Min, Max, Mean, Total** values (if enabled) are understood in terms of time span and units.
- [ ] **Total** stat on a rate series is not misused as total event count without proper conversion.
- [ ] Panels are split when units or meanings differ; No data and 0 are kept distinct.
- [ ] Time range, query step, rate window, and live data have been verified.
- [ ] A path exists to open Explore/logs/traces for verification when needed.
- [ ] Layout stays readable across panel widths, variable changes, and saved reloads.

## 12. Practice Exercises

### Exercise A — Designing for Routes

Suppose Prometheus has an HTTP requests counter with labels `service`, `environment`, `route`, `status`. Do the following:

1. Write an HTTP 5xx requests/s query by route for checkout production.
2. Choose panel title, unit, and legend format to distinguish at least three routes.
3. Pick Tooltip Single vs. All if comparing three routes at a single timestamp; explain why.
4. Pick Legend List vs. Table if finding the highest-peaking route over one hour; name the calculation column used.
5. Explain why the Max column depends on time range and step.

**Hint:** `sum by (service, route)(rate(...[$__rate_interval]))`, tooltip All, and legend Table with Max make a solid baseline. Verify labels left after aggregation and unit requests/s.

### Exercise B — Diagnosing Display Bugs

A panel has two queries:

~~~text
A = total requests/s for checkout
B = HTTP 5xx requests/s for checkout
~~~

Both have legend `checkout` and tooltip All. Do the following:

1. Explain why the two tooltip rows cannot be told apart by name.
2. Give A and B new legends while preserving the shared unit.
3. Explain why the two series should not be stacked as independent components.
4. Propose placing HTTP 5xx rate (%) in another panel and identify the denominator to compute.

### Exercise C — Multi-Signal Investigation

A panel displays timeout log-line counts per 5 minutes across several services. At 14:12, tooltip All shows checkout highest.

1. Name the panel and legend so viewers know it **counts log lines**, not failed HTTP requests.
2. Configure legend Table with Last and Max; explain how those two numbers differ from the tooltip at 14:12.
3. Propose a data link to Explore Loki carrying the same service, environment, and time range.
4. If logs contain a trace ID, describe opening the trace in Tempo, including required data source UID and permissions.
5. List at least two reasons logs/traces might not be found even when the tooltip shows a count spike.

### Self-Evaluation

A submission meets requirements when the learner explains **tooltips for single-timestamp comparison** vs. **legends for series identification and summary**, reads units accurately, aggregates properly, and never mistakes No data for 0. Learners must proactively cap series count, preserve necessary labels, and verify values in Explore.

## 13. Key Takeaways

**Tooltips answer "at the inspected timestamp, what is the value?", whereas legends answer "which line is which, and how did it behave over the whole range?".** In Grafana Time series, pick **Single** to focus on one series, **All** to compare multiple series, and **Hidden** when hover popups are unnecessary. Pick **List** for quick identification, **Table** for Last, Min, Max, or Mean, and place Bottom or Right to suit available space.

Reliable comparison starts with **an accurate query, preserved labels, right unit, and meaningful time range**. Colors, tooltips, and legends only clarify what data already represents; they cannot fix wrong math or recover missing source telemetry. When spotting an anomalous curve, carry the time range, service, and matching labels into Explore, cross-checking Loki logs and Tempo traces before concluding incident root cause.
