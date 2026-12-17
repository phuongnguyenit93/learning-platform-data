# Choosing Charts by Data Meaning Rather Than Visual Effect

## Learning Objectives

After this lesson, learners can:

- Classify observability data by meaning: variation over time, current value, group comparison, distribution, state, event records, and component relationships.
- Choose the Grafana panel type suited to an operational question; explain why a visually appealing chart can still lead to wrong conclusions.
- Design displays for metrics, logs, and traces with clear units, time context, resolution, and filters.
- Recognize distortions caused by axes, colors, aggregations, missing data, high cardinality, or mismatched query context.
- Sketch a dashboard with a logical path from anomaly detection to investigation in Grafana Explore.

## 1. Why Choose Charts by Data Meaning?

A dashboard can be full of colors, gauges, and eye-catching effects yet still fail to help engineers answer the critical questions: **What problem is the system having, when did it start, who is affected, and what should be checked next?**

In Grafana, **visualization** is how data is encoded visually: position, length, lines, color, size, density, or state. Each encoding helps the human eye detect a different kind of pattern. For example:

- Continuous lines along a time axis help reveal **trends and inflection points**.
- Bars sharing a common baseline help **compare magnitudes across groups**.
- Heatmaps reveal **density and shifts in distribution**.
- Tables help **read exact values, labels, and specific records**.
- State timelines identify **which component transitioned from UP to DOWN and for how long**.

Putting the HTTP error rate inside a circular **gauge** lets viewers see the current value is high, but makes it very hard to tell when it started rising or whether it correlates with the latest deployment. Switching the same data to a **time series** with an annotation at deployment time makes the investigative question far easier to answer. Conversely, if the sole goal is checking whether the past 5-minute error rate crossed a threshold, a **Stat panel** with clear context and thresholds can outperform a wide chart.

Therefore, chart selection starts from **question → data nature → calculation → visualization type**, and only then colors and layout.

> **Principle:** Every panel should answer a concrete question. If the dashboard author cannot state that question in one sentence, revisit the panel's purpose before adding visual polish.

## 2. Read the Data Nature Properly Before Creating a Panel

### 2.1. Distinguishing Data Shapes

| Data shape | Example in observability | Typical question | Suitable visualization |
| --- | --- | --- | --- |
| **Time series** | Requests/second, CPU usage, p95 latency | How is the metric changing, and since when? | Time series |
| **Single summary value** | Error rate over 5 minutes, current SLI | What is the representative value in the active window? | Stat; occasionally Gauge |
| **Group comparison** | Errors by endpoint, queue depth by consumer group | Which group is largest, and by how much? | Bar chart, Bar gauge, Table |
| **Distribution** | Response time distribution, request size | Where do most samples cluster, and is there a long tail? | Histogram; Heatmap when time dimension is also needed |
| **Discrete state** | Pod ready/unready, connectivity check UP/DOWN | Which state occurred during which interval? | State timeline, Status history |
| **Multi-attribute records** | Logs with timestamp, service, level, trace ID | What specific events occurred? | Logs view, Table, Explore |
| **Relationships and call chains** | Traces of spans across API, database, queue | Which step slowed the request, and what is the parent–child tree? | Trace view in Explore; relationship visualization when appropriate |

Not every metric uses the same chart type. The same request-count counter can produce a throughput line over time, a ranked endpoint table, or a Stat showing an aggregated total. **The data transformation and the question determine the chart.**

### 2.2. Distinguishing Metric Types and Calculations

Sources like Prometheus store numeric measurements over time, yet their meanings differ markedly:

**Counter** increases monotonically under normal conditions and may reset when a process restarts. Example: total HTTP requests since application startup. Plotting raw counter values as an upward line rarely helps when asking about current traffic. Compute **rate** or **increase** over an appropriate time window.

**Gauge** moves up or down freely. Example: open connections, queue depth, memory currently in use. Gauge values can be plotted directly as a time series; do not blindly apply **rate** as with counters when the question asks for the instantaneous value.

**Histogram** stores distribution data in buckets or backend-supported histogram formats. They help calculate the share of requests under a threshold, estimate quantiles, or build latency heatmaps. An average does not substitute for a distribution.

**Summary/quantile** and pre-computed percentiles require care when aggregating. Specifically, never compute system-wide p95 by averaging per-instance p95 values. With histograms, aggregate buckets properly before computing quantiles.

### 2.3. Checking Data Context

Before picking a panel, confirm:

1. **Units:** seconds or milliseconds, bytes or MiB, 0–1 ratio or 0–100 percentage?
2. **Granularity:** is each point one scrape sample, a 5-minute rate result, or an aggregate over the whole window?
3. **Scope:** production or staging, one instance or the whole service, all requests or one endpoint?
4. **Continuity:** can the data have gaps, counter resets, ingestion lag, or sampling?
5. **Scale and cardinality:** are there 5 groups or tens of thousands of label series?

A technically valid chart can still mislead viewers if these details are missing.

## 3. Chart Selection Workflow by Question

~~~mermaid
flowchart TD
    Q["What operational question needs an answer?"] --> T{"Need to see change over time?"}
    T -->|Yes| S{"Continuous values or discrete states?"}
    S -->|Continuous| TS["Time series"]
    S -->|Discrete states| ST["State timeline / Status history"]
    T -->|No| C{"Comparing groups?"}
    C -->|Yes| B["Bar chart / Table"]
    C -->|No| D{"Inspecting a distribution?"}
    D -->|Yes| H["Histogram"]
    D -->|No| R{"Inspecting records/traces or summary number?"}
    R -->|Records/traces| E["Logs / Table / Trace view"]
    R -->|Summary number| V["Stat; Gauge when scale is meaningful"]
    TS --> X["Verify units, calculations, labels, and time window"]
    ST --> X
    B --> X
    H --> X
    E --> X
    V --> X
~~~

This flowchart is a thinking starting point, not a rigid rule. To inspect **how a distribution changes over time**, consider a **heatmap** instead of a single-window histogram. When both trend and current value matter, pair a Stat next to a Time series or enable a sparkline where the panel supports it.

### 3.1. Time Series: For Evolution, Trends, and Time Correlation

**Use when:** tracking whether a metric rises, drops, oscillates, spikes, recovers, or shifts after an event.

Examples: requests/second, HTTP 5xx error rate, p95 latency, memory working set, queue depth.

**How to design:** X-axis is time; Y-axis has clear units; legend identifies service/endpoint; dashboard time picker controls the observation window. Match resolution to scrape interval and rate window. Annotations can mark deployments or configuration changes.

**Avoid:** cramming hundreds of lines by user ID; putting two incompatible units on one axis; plotting a monotonically increasing counter and labeling it throughput; bridging lines across missing-data gaps so telemetry appears continuous when it is not.

### 3.2. Stat and Gauge: For Well-Defined Summary Values

**Stat** works well to show *error rate over the last 5 minutes is 2.4%* or *ready pods right now is 11*. Panel titles should state the **time window or aggregation**. A Stat taking the last value versus one averaging the full window can differ substantially; pick the matching calculation.

**Gauge** is only helpful when the scale and bounds are meaningful, such as capacity utilization from 0–100%. When a metric has no clear upper bound (requests/second, orders, unbounded queue depth), an arbitrary 0–100 arc misleads viewers.

Green/yellow/red colors must map to defined operational thresholds, not aesthetic preference. **A red panel does not replace an alert rule**, because dashboards require someone looking at them while proactive alerting requires dedicated evaluation and notification routing.

### 3.3. Bar Chart and Bar Gauge: For Comparing Magnitude Across Groups

**Use when:** asking which endpoint has the most errors, which consumer group has the highest backlog, or which cluster has the most unready pods.

Bar lengths along a shared baseline enable fast comparison. Sort by value, prefer **top N** with stable labels, and explain ranking criteria. For bar charts showing absolute magnitude, the value axis should normally start at **0**, since truncating the axis exaggerates length differences.

Distinguish **most errors** from **highest error ratio**. An endpoint with 100 errors out of 100,000 requests has a different impact from one with 40 errors out of 50 requests. When groups have differing traffic volumes, consider showing both count and ratio, and avoid ranking purely by ratio on tiny sample counts.

### 3.4. Histogram and Heatmap: For Understanding Distributions

**Histograms** group observations into value ranges to answer *how many requests took 0–100 ms, 100–500 ms, or over 1 second?* Inspecting the distribution reveals a small cluster of very slow requests even when the average looks stable. Label buckets and units clearly.

**Heatmaps** combine time and value buckets; color intensity shows observation count or density in each cell. They excel at answering *did tail latency emerge after 14:00?* Heatmaps work cleanly with histogram data. For cumulative buckets in Prometheus classic histograms, apply appropriate heatmap processing/formatting; never treat cumulative bucket values as independent per-bucket counts.

Never replace a distribution with a pie chart just to add color. Pie wedges make small slices hard to compare, and variation over time disappears completely.

### 3.5. State Timeline and Status History: For Discrete States

When data represents **UP/DOWN**, **ready/unready**, **active/standby**, or finite states over time, prefer horizontal state bands over continuous lines that imply values fluctuate between 0 and 1.

**State timeline** depicts how long each state lasted; **Status history** works well for inspecting states across discrete time slots or cells. Legends must explain colors and how **unknown/no data** is rendered. Never equate *no data* with *UP*.

### 3.6. Table, Logs, and Trace View: For Details or Structure

**Table** suits multi-field records, such as endpoints with request rate, error rate, and p95, or instances with status and version. Tables can sort, filter, and link to another dashboard or Explore where configured.

Logs typically hold timestamp, severity, message, service, and request ID. With Loki, use the logs visualization or **Explore** to search messages, filter labels, and view surrounding context. Forcing all logs into a count-over-time chart hides error details.

Traces capture **spans**, durations, parent–child relationships, and request paths. With Tempo, inspecting trace waterfalls in Explore explains slow steps far better than a bar chart listing a few span durations. Relationship panels or service graphs help only when data and configuration support them; topology cannot be reliably inferred from a single metrics table.

## 4. Grafana Examples: Same Data, Multiple Ways to Read It

Suppose a **checkout** application emits metrics to Prometheus, logs to Loki, and traces to Tempo. Metric and label names below are illustrative; real implementations must verify actual instrumentation, field names, and units.

### 4.1. Request Volume: From Counter to Throughput

The application exposes counter `http_requests_total` with labels `service`, `route`, `status`. For service-wide throughput over time in PromQL:

~~~promql
sum(
  rate(http_requests_total{service="checkout"}[$__rate_interval])
)
~~~

**Recommended chart:** Time series, unit requests/second.

`$__rate_interval` is Grafana's time variable for `rate`/`increase` queries against Prometheus, typically picking a window aligned with resolution and configured scrape interval. Check annotations and query inspector for the actual interval. On a counter, `rate` also handles counter resets per Prometheus semantics.

**Poor choice example:** Plotting raw `http_requests_total` and eyeballing slope to judge traffic. This breaks on app restarts and fails to compare cleanly in requests/second.

### 4.2. Error Rate: Summary Number or Fluctuation?

An HTTP 5xx error percentage query:

~~~promql
100 *
sum(
  rate(http_requests_total{service="checkout",status=~"5.."}[$__rate_interval])
)
/
sum(
  rate(http_requests_total{service="checkout"}[$__rate_interval])
)
~~~

**Recommended chart:** Time series to spot when error rate spikes; add a Stat summarizing **a clearly defined time window** if responders need a quick readout.

When using Stat, choose the proper series reduction calculation: *Last* takes the final data point, *Mean* averages points across the active window—neither equals total errors divided by total requests over the whole window. To get an exact 5-minute figure, use a fixed `[5m]` query and clarify evaluation time. When the denominator is 0, the ratio is undefined; render *No data* or handle explicitly rather than defaulting to 0%.

**Poor choice example:** A dramatic Gauge with a huge red zone that does not specify 5 minutes vs. 1 hour, hides onset time, and picks thresholds by gut feel.

### 4.3. Latency: p95 Line or Distribution?

If the app exports a **classic histogram** `http_request_duration_seconds_bucket`, service-wide p95 across instances can be queried with:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[$__rate_interval])
  )
)
~~~

**Recommended chart:** Time series, unit seconds or milliseconds converted accurately in the panel. Percentile p95 estimates the threshold below which roughly 95% of observations fall, with accuracy bounded by bucket layout and samples.

To see **how latency distribution evolves over time**, use a heatmap matched to the histogram buckets rather than only a p95 line. For a distribution over a single selected window, a histogram works better.

Never sum percentiles or average per-instance p95 values. For native histograms or other metric types, query syntax differs from the classic histogram example.

### 4.4. Which Endpoints Cause Errors?

To rank endpoints by **absolute error rate**:

~~~promql
topk(
  5,
  sum by (route) (
    rate(
      http_requests_total{
        service="checkout",
        status=~"5.."
      }[$__rate_interval]
    )
  )
)
~~~

**Recommended chart:** Bar chart or Table. Use normalized route labels like `/orders/{id}` instead of raw URLs with IDs to avoid high cardinality. State clearly that this is **errors/second**, not error ratio. When assessing per-endpoint severity, include total throughput and corresponding error ratio.

To see the top 5 errored endpoints **right now**, use an instant query or values calculated over the trailing window. To see **rankings shifting over time**, a time series or multi-window comparison fits better. A current top-5 table does not tell the incident timeline.

### 4.5. From Error Chart to Logs and Traces

When error rate rises, open **Explore** against Loki with the same service and time scope to search logs:

~~~logql
{service_name="checkout"} |= "timeout"
~~~

If logs contain a `trace_id` field, configure a data link/derived field or supported linking mechanism to open the matching trace in Tempo. In Tempo Explore, an illustrative TraceQL query is:

~~~traceql
{ resource.service.name = "checkout" }
~~~

**Recommended format:** Log lines or tables for events; trace view for spans and their relationships. Not all detailed data needs to become dashboard panels. Dashboards should give responders a fast context-preserving hop from **anomalous metric → relevant logs → relevant traces**. Actual linking depends on labels, trace context, sampling, data source config, and permissions; without trace IDs, direct linking cannot be guaranteed.

## 5. Designing Panels So Viewers Do Not Misinterpret

### 5.1. Name Panels by What the Number Means

Compare:

| Vague name | Clearer name | Why? |
| --- | --- | --- |
| Request | Checkout – Requests/second | Names service and unit |
| Error | Checkout – HTTP 5xx rate (%) | Names error type and measurement |
| Latency | Checkout – p95 latency (ms) | Distinguishes p95 from mean |
| CPU | Node CPU utilization (%) | Names subject and scale |
| Bad endpoints | Top 5 routes by 5xx/s | States ranking criterion |

Titles, descriptions, legends, and units should tell **what is measured**, **for which subject**, and **over what window**. If formulas or filters have special conditions, note them in the panel description.

### 5.2. Axes, Units, and Aggregations

- **Bar chart:** start magnitude axes at 0 when comparing bar lengths; sort consistently. Avoid truncating axes to exaggerate small differences.
- **Time series:** time axis must reflect true timestamps. Y-axis bounds may be set for a specific question, but never to hide fluctuations; log scales require clear justification and labeling.
- **Percentages:** distinguish 0–1 decimals from 0–100 percentages when setting units; avoid multiplying by 100 twice. Do not set thresholds before agreeing on the metric definition.
- **Stacking/summing:** stack only additive quantities like request rates by status; never stack p95 across services and call the sum system p95.
- **Comparison:** never put series with incompatible units on a single shared axis just to see them together. Split panels or clearly separate/label axes when justified.

### 5.3. Colors Must Carry Consistent Meaning

Color should encode only real relationships:

- Color by **severity**: e.g., errors above operational threshold turn warning colors.
- Color by **category**: use a stable palette to distinguish services, statuses, or clusters.
- Color by **state**: UP, DOWN, UNKNOWN must have legends and never reuse one color for opposite meanings.

Avoid saturated multi-color palettes purely for decoration. Viewers' eyes get drawn to the brightest color even if it is not the most important signal. Never use color as the sole channel; add labels, numbers, or shapes legible to viewers with color-vision deficiency.

### 5.4. Time Range and Resolution Must Match the Question

In Grafana, the time picker and dashboard variables directly shape query results. Key differences to remember:

- **Last 1 minute** fits rapidly updating signals but can be noisy or sample-starved; **1 hour or 24 hours** suits trends and retrospectives.
- `rate` window, scrape interval, and returned step points must align. Picking a window shorter than the scrape interval creates gaps or noise.
- Stat reductions change with time range and calculation mode. **Current value**, **window mean**, and **aggregate ratio across the window** are three distinct concepts.
- When comparing against deployment timestamps, unify display timezones and verify exact markers; never assume all systems share one timezone implicitly.

### 5.5. Handling Missing Data and Outliers

**No data does not mean 0.** An empty panel can come from a stopped exporter, failed Prometheus scrape, changed labels, Loki ingest lag, Tempo sampling, or expired retention. Distinguish at least three cases: true zero, no samples, and unknown system state.

For anomalies, avoid connecting lines across gaps just to make charts look smooth. With rare spikes or skewed distributions, averages hide tails. If a chart filters outliers or uses downsampling, document that interpretation limit.

### 5.6. Variables, Transformations, and Signal Links

A shared dashboard may expose variables like `environment`, `cluster`, `service`, `namespace`. All related panels must apply filters consistently; a single panel missing `environment` creates contradictory incident clues.

Grafana **transformations** can reshape tables, join results, or compute post-query columns. Verify that aggregations make sense: joining tables of different granularities or computing ratios after improper reduction produces misleading numbers. When logic can be stated clearly in the source query, keep definitions transparent at the source and use transformations mainly for presentation or necessary shaping.

**Data links** and links across panels, dashboards, Explore, logs, and traces move investigators from overview to detail. Preserve time context and key labels (`service`, `environment`, `route`) across transitions. Never let a link silently drop into a different environment. Data source, folder, and dashboard permissions must permit viewers to access destinations.

## 6. Sample Dashboard Layout: Investigating Slow and Errored Checkout

Suppose at 14:15 an on-call engineer receives an alert: checkout p95 jumped from 250 ms to 1.8 s, and HTTP 5xx rate also rose. A useful dashboard helps the responder spot the problem, narrow scope, and verify—rather than showcasing chart variety.

| Position | Panel | Visualization | Question answered |
| --- | --- | --- | --- |
| Row 1 | Checkout throughput (req/s) | Time series | Did traffic shift at the same time? |
| Row 1 | Checkout HTTP 5xx (%) | Time series + summary Stat | When did errors begin rising; what is current level? |
| Row 1 | Checkout p95 latency (ms) | Time series | Did latency rise before, after, or with errors? |
| Row 2 | Top routes by 5xx/s | Bar chart or Table | Which endpoint generates the most errors? |
| Row 2 | Request duration distribution | Heatmap | Which time slice holds the slow requests? |
| Row 2 | Queue depth / connections | Time series | Are queues or connections backing up? |
| Row 3 | Service readiness | State timeline | Did any instance change state abnormally? |
| Row 3 | Entry to logs and traces | Data links to Explore | Which logs and spans confirm or rule out hypotheses? |

The top row focuses on **user impact**; lower rows support **isolation and verification**. Some services swap queue depth for database connection wait, consumer lag, or dependency latency. No panel is mandatory if the system emits no meaningful data for it.

**Sample investigation path:**

1. Responder sees errors and p95 rising together from 14:10 while throughput stays fairly steady.
2. Filter `environment=production`, `service=checkout`, and 14:00–14:30 so all panels cover the same scope.
3. Top-routes table shows most errors from `POST /payments`. Check that route's error ratio too so decisions do not rely on absolute count alone.
4. Heatmap shows many requests landing in 1–3 seconds after 14:10; queue depth rises concurrently. These are **suggestive clues**, not yet conclusions.
5. Open Loki Explore to inspect `checkout` timeout logs in the same window. Follow `trace_id` to Tempo and examine spans calling the payment API.
6. Compare multiple failed and succeeded requests; conclude slow dependency only when evidence aligns. After mitigation, confirm error and latency recovery on top-row time series while traffic remains representative.

A dashboard built this way may have fewer panels than a decorative dashboard, yet takes responders from initial signal to verification queries swiftly and consistently.

## 7. Designs That Commonly Mislead

| Poor design choice | Why it misleads | Fix |
| --- | --- | --- |
| Using gauges for every metric | Hides time history; bounds may be arbitrary | Use Time series for trends, Stat/Gauge when value and bounds are meaningful |
| Pie chart for dozens of endpoints | Hard to compare small slices and read labels | Pick ranked top-N Bar chart or Table |
| Bar chart with truncated axis to amplify gaps | Bar lengths distort proportions | Start at 0 when encoding magnitude by bar length |
| Plotting raw counter labeled "requests/second" | Values are not rates and distort on resets | Compute `rate` or `increase` properly |
| Plotting CPU %, latency ms, and req/s on one axis | No shared unit for comparison | Split panels, set accurate units; compare across aligned time |
| Stacking percentiles or non-additive series | Total height has no statistical meaning | Stack only additive quantities; separate percentiles |
| Viewing average latency alone | Hides slow request cohorts | Add p95/p99 and histograms/heatmaps |
| Showing 0 when an exporter stops reporting | Creates false impression of health | Keep No data/unknown visible and monitor telemetry health |
| Label URLs with per-request IDs | Explodes series count, hurts readability and cost | Normalize routes and keep specific IDs in logs/traces |
| Intuition-based red/green coloring | Unstable thresholds and status meaning | Tie colors to documented operational criteria |
| Pretty dashboard with no drill-down | Cannot verify root causes | Add context-preserving links to Explore, logs, and traces |

## 8. Practice: Picking Charts for Each Scenario

For each scenario below, write the operational question, choose the visualization, specify calculation/unit, and name one pitfall to avoid.

1. A service handles millions of HTTP requests; on-call needs to know if traffic spiked after a deploy.
2. Operations wants the five endpoints with the highest error ratio without overlooking low-volume groups.
3. p95 latency rose while average latency barely moved; need to see when the distribution tail shifted.
4. Several instances transitioned from ready to unready one by one over 20 minutes.
5. One checkout request took 4 seconds; need to find which database query or HTTP span took most of the time.
6. The dashboard shows `0` for error rate while Prometheus lost scrape connectivity to the service.

**Comparison hints:**

- Scenario 1: Time series of `rate` or `increase` from counter; mark deployment timestamp with an annotation.
- Scenario 2: Bar chart or Table with **total requests**, **error count**, and **error ratio** columns; set a minimum sample threshold when ranking by ratio.
- Scenario 3: p95 time series paired with heatmap/histogram; verify buckets, sample size, and units.
- Scenario 4: State timeline or Status history, distinguishing DOWN from missing data.
- Scenario 5: Trace view in Explore/Tempo to examine spans and dependencies; use matching logs for extra context.
- Scenario 6: Do not coerce missing data to 0; check scrape status, telemetry freshness, and render No data/unknown explicitly.

## 9. Checklist Before Sharing a Dashboard

- [ ] Every panel answers a concrete operational question.
- [ ] Chart type fits time series, group comparison, distribution, state, or event records.
- [ ] Metric, calculation, unit, and aggregation are clearly documented.
- [ ] Time range, resolution, filter variables, and environment stay consistent.
- [ ] Labels, legends, axes, and colors are clear and avoid false correlations.
- [ ] No data, counter resets, low sample counts, and sampled data are handled appropriately.
- [ ] Viewers have a path from summary numbers to Explore, logs, and traces when needed.
- [ ] Appropriate access permissions and consistent change management (e.g., versioning/provisioning where required) are in place.

## 10. Key Takeaways

**Grafana dashboard design is designing how decisions are made from data.** Time series show *when*; bar charts show *which group*; histograms and heatmaps describe *distributions*; state timelines show *states*; logs and traces supply *detailed evidence*. Select calculations and visualizations by what the data means, keep query context clear, and build clear investigative paths. Colors and visual polish help only insofar as they make that information easier to scan, accurate, and actionable.
