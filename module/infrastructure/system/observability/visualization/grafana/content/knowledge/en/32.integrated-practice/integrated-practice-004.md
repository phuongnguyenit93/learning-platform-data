# Building Stat, Time Series, Table, and Heatmap Panels for the Same Operational Problem

## 1. Objective: One Incident, Four Linked Perspectives

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze system incidents. Within the **Integrated Practice** chapter, this lesson guides you through building an operational dashboard with four visualization types: **Stat, Time series, Table, and Heatmap**, all solving a single problem.

Running scenario: the Checkout service shows rising latency and errors when calling a payment dependency. The on-call engineer must answer four questions:
1. **Stat:** Is Checkout's current HTTP 5xx ratio exceeding the threshold?
2. **Time series:** How has p95 latency fluctuated across the active time range?
3. **Table:** Which routes are generating the most 5xx errors?
4. **Heatmap:** How is the latency distribution shifting; is an abnormal slow-request band emerging?

All four panels must share a single Prometheus metric source and consistent label conventions; shared variables for environment/service; a shared dashboard time range; consistent metric definitions and units; and a drill-down path from metrics to logs/traces when deeper investigation is needed.

The expected outcome is that on-call opens the dashboard and immediately sees current status, trend, affected entities, and latency distribution; then drills deeper via Explore, Loki, or Tempo. **Four visualizations are four ways of answering distinct questions within the same operational context**, not four duplicates of a single query.

## 2. Problem Statement and Data Contract

### 2.1. Hypothetical Incident

During peak hours, Checkout has normal traffic volume, yet certain routes calling Payment are slow. Error ratio rises and p95 breaches SLO. The team needs to distinguish whether the whole service is degraded or only one route; whether latency rose uniformly or only a tail of requests slowed down; which routes concentrate errors; and whether logs and traces can be found for that exact service and time range.

### 2.2. Metric Contract

This lab assumes Prometheus scrapes these metrics:

| Metric | Type | Key Labels | Unit / Semantics |
| --- | --- | --- | --- |
| `http_requests_total` | Counter | `environment`, `service`, `route`, `status` | Cumulative total requests |
| `http_request_duration_seconds_bucket` | Classic histogram bucket counter | `environment`, `service`, `route`, `le` | Cumulative observations per bucket; duration in seconds |
| `http_request_duration_seconds_sum` | Counter | `environment`, `service`, `route` | Cumulative request duration in seconds |
| `http_request_duration_seconds_count` | Counter | `environment`, `service`, `route` | Total observation count |

This is an **illustrative metric contract**. If your real system uses different metric or label names, replace them with the schema verified in Prometheus. Never assume every application exports these exact metrics.

### 2.3. Labels to Keep and Labels to Avoid

- `environment`: environment such as `prod`, `staging`.
- `service`: stable service name, e.g., `checkout`.
- `route`: stable route template, e.g., `/orders/{id}`.
- `status`: status code or status group with consistent conventions.
- `le`: upper bound of each classic histogram bucket.

Do not use raw URLs containing order IDs, user IDs, emails, or request IDs as Prometheus labels. Rapid cardinality growth strains storage/queries and makes dashboards unsustainable. Always use route templates instead of concrete paths.

## 3. Designing Each Visualization's Role

| Visualization | Question | Data Shape | Typical Query Type |
| --- | --- | --- | --- |
| **Stat** | What is the current error ratio? | Single aggregated value | Instant |
| **Time series** | How does p95 change over time? | Timestamp + value | Range |
| **Table** | Top routes with highest 5xx rate? | One row per route | Instant + Table format |
| **Heatmap** | How does latency distribute across buckets and time? | Histogram buckets over time | Range + Heatmap format |

Selection guidelines: use Stat for one headline number with clear thresholds; Time series when trends and inflection timestamps matter; Table for comparing named entities that require sorting; Heatmap for tracking how a histogram distribution shifts over time.

Never pick a visualization merely because it looks appealing. Start from the operational question on-call needs to answer and the actual data shape returned by the data source.

## 4. Integrated Dashboard Layout

```text
+----------------------+--------------------------------------+
| Variables: env, service | Time range: Last 1 hour             |
+----------------------+--------------------------------------+
| Stat: 5xx ratio      | Time series: p95 latency             |
| current value        | trend over selected time range      |
+----------------------+--------------------------------------+
| Table: Top 10 routes | Heatmap: latency distribution        |
| by 5xx rate          | by bucket over time                 |
+----------------------+--------------------------------------+
| Drilldown: Loki logs / Tempo traces / Explore                  |
+----------------------------------------------------------------+
```

Suggested layout: top row holds dashboard variables and time picker; second row holds Stat and Time series; third row holds Table and Heatmap; panel links or data links handle Logs/Traces/Explore.

Placing Stat prominently provides an instant status signal. Time series reveals trends. Table identifies which route to investigate. Heatmap reveals how latency distribution shifts over time.

You do not need to force this exact layout on every screen. Test panel widths, heights, and readability on laptops and on-call displays.

## 5. Preparing Shared Dashboard Variables

Create two variables:
- `environment`: environment selector, e.g., `prod` and `staging`.
- `service`: service selector; default value `checkout`.

If your Prometheus data source supports label-values query variables, populate `service` from a metric carrying `environment`, for example:

```text
label_values(
  http_requests_total{environment=~"$environment"},
  service
)
```

Variable query syntax differs across Grafana/plugin versions; use the appropriate Query type or Builder in your actual instance. Never treat this snippet as a PromQL expression to run inside a panel.

Enable Multi-value if multiple services need comparison; Include All if viewing multiple services together; set Custom all value to `.*` when using regex matchers; use `=~` for variables that may hold multiple values; and set explicit defaults so the dashboard does not query all of production unexpectedly on load.

Example shared selector:

```promql
{environment=~"$environment", service=~"$service"}
```

When only single fixed values are allowed, equality matchers work too. When using multi-value/All, inspect the interpolated query in Query Inspector to ensure regex expansion stays within bounds.

## 6. Standardizing Time Range and Query Behavior

All four panels share the dashboard time picker, e.g., `Last 1 hour`. Avoid panel-level time overrides unless there is an explicit operational reason and it is clearly documented.

| Panel | Query Type | Rationale |
| --- | --- | --- |
| Stat | Instant | Fetch value at the end of the selected range |
| Time series | Range | Return time-indexed series points |
| Table | Instant | Return one current value per route |
| Heatmap | Range | Return bucket distribution across time |

In the Prometheus query editor: **Instant** returns the latest sample at evaluation time within the range; **Range** returns series points across range/step; **Time series** is the default chart format; **Table** formats data for Table visualization; **Heatmap** converts Prometheus cumulative histogram buckets into regular buckets ordered by bucket boundaries.

Option labels may vary by Grafana version. After configuring, open Query Inspector to confirm Type, Format, range, step, and the actual executed query.

## 7. Panel 1 — Stat: Current 5xx Error Ratio

### 7.1. Question and Formula

Stat answers: **within the evaluated rate window, what fraction of requests returned 5xx status codes?**

```promql
(
  sum(
    rate(http_requests_total{
      environment=~"$environment",
      service=~"$service",
      status=~"5.."
    }[$__rate_interval])
  )
  or vector(0)
)
/
sum(
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
```

Explanation: the numerator sums 5xx request rates in the selected environment/service; `or vector(0)` sets numerator to zero when no 5xx series exist while total traffic exists; the denominator sums total request rates over the same scope/window. The output is a **0–1 fraction**, e.g., `0.025` represents `2.5%`.

Only use `or vector(0)` when the metric contract is verified and missing 5xx series truly means zero errors. If scraping fails, the `status` label is missing, or selectors are wrong, this fallback masks telemetry failures and creates a fake 0%. Always verify total request rate, scrape health, and positive controls; if missing telemetry cannot be distinguished from zero errors, let the panel show No data.

When there is zero total traffic, the denominator is absent or zero; never force the result to `0` because zero traffic is not the same as healthy error-free traffic. Display No data/N/A and check the metric source if needed.

### 7.2. Panel Configuration

1. Add visualization → choose **Stat**.
2. Select the Prometheus data source.
3. Paste the error ratio query.
4. Query Type: **Instant**.
5. Format: Time series or whichever format matches your plugin's instant response.
6. Value options: display a single value; if the query returns a range instead of Instant, deliberately choose Last/Last not null.
7. Unit: **Percent (0.0–1.0)**.
8. Decimals: 2.
9. Title: **Checkout — 5xx error ratio**.
10. Description: **Ratio of 5xx / total requests over rate interval; raw value is a 0–1 fraction.**

### 7.3. Thresholds and Colors

Illustrative thresholds: normal below 1% (raw `< 0.01`); warning from 1% to under 5% (raw `0.01–0.05`); critical from 5% upward (raw `>= 0.05`).

Set thresholds using **raw fractions** when the unit is Percent (0.0–1.0). Never enter `1` and `5` as if raw data were already scaled 0–100.

Colors only aid quick state recognition; never use colors to replace labels, titles, or units. Set real thresholds per service SLOs rather than copying example values into production policy.

### 7.4. Verifying Stat

- Select `prod` and `checkout`.
- Set time range to 1h.
- Cross-check raw numerator/denominator in Explore.
- Confirm raw `0.025` displays as `2.5%`.
- Temporarily select an environment without traffic to verify No data/N/A appears.
- Select an environment with traffic and zero 5xx to verify zero numerator displays `0%`.

Stat shows **a single status at evaluation time**; it does not replace historical time series.

## 8. Panel 2 — Time Series: p95 Latency Over Time

### 8.1. Question and Formula

Time series answers: **how did Checkout request p95 latency change across the time range?**

With a classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      environment=~"$environment",
      service=~"$service"
    }[$__rate_interval])
  )
)
```

Explanation: `rate` handles counter resets on each bucket series; `sum by (le)` aggregates buckets across instances/routes in the selected service; `le` is preserved so `histogram_quantile` has bucket boundaries; the resulting p95 unit is **seconds** because the underlying bucket metric measures seconds.

This assumes a classic histogram. If the data source uses native histograms or a different schema, adjust the query accordingly.

### 8.2. Panel Configuration

1. Add visualization → **Time series**.
2. Select the Prometheus data source.
3. Paste the p95 query.
4. Query Type: **Range**.
5. Format: **Time series**.
6. Unit: **seconds (s)**; Grafana can auto-scale prefixes appropriately.
7. Title: **Checkout — P95 request latency**.
8. Description: **P95 computed from classic histogram aggregated by le; unit seconds.**
9. Legend: service name or clear label expression.
10. Keep line width and fill moderate; avoid overcrowding with too many series.

If you prefer displaying milliseconds, multiply the result by `1000` and select milliseconds unit—performing conversion once only. Keeping seconds usually aligns cleanly with metric conventions.

### 8.3. Thresholds and Reading Trends

If the latency SLO is 300 ms, the threshold on raw seconds is `0.3`, not `300`. You can draw a threshold line at `0.3 s` and document the SLO clearly.

Reading the chart: a sustained upward slope suggests progressive degradation; short spikes may reflect transient hiccups; gaps indicate missing samples/no data rather than automatic zeros; abnormally flat lines warrant checking scraping, query step, aggregation, and stale data.

Never conclude p95 is healthy solely from an average line or current Stat. P95 is a quantile, not average latency.

## 9. Panel 3 — Table: Top 10 Routes by Highest 5xx Rate

### 9.1. Question and Query

Table answers: **which routes are generating the most 5xx errors per second at the end of the time range?**

```promql
topk(
  10,
  sum by (route) (
    rate(http_requests_total{
      environment=~"$environment",
      service=~"$service",
      status=~"5.."
    }[$__rate_interval])
  )
)
```

The query returns up to 10 routes ordered by 5xx error rate at evaluation time. Unit is **errors/second**.

This ranks by errors per second, **not error ratio**. A high-traffic route can have higher 5xx/s than a low-traffic route despite having a lower error ratio. To rank by error ratio, query both numerator and denominator per route and handle error-free routes explicitly.

### 9.2. Panel Configuration

1. Add visualization → **Table**.
2. Select the Prometheus data source.
3. Paste the Top 10 query.
4. Query Type: **Instant**.
5. Format: **Table**.
6. Title: **Checkout — Top routes by 5xx rate**.
7. Unit of the Value field: errors/second from available units.
8. Rename/display name of Value to `5xx/s`.
9. Rename label `route` to `Route`.
10. Sort descending by `5xx/s` if needed.

If the data source plugin produces an unexpected frame structure, open Inspect Data to check fields/labels. Use Organize fields to rename/hide columns once you understand the frame. Never use a Limit transformation instead of backend Top N if your goal is limiting returned rows.

### 9.3. Limitations of Top 10

- Top 10 is evaluated at the end of the range via an Instant query.
- Routes outside the Top 10 do not appear.
- Routes with zero 5xx may have no row.
- A low-traffic route with a very high error ratio might be excluded.
- For overall error ratio, rely on Stat; for per-route history, run a separate Range query.

The table is a **target-localization tool**, not a complete catalog of every route.

## 10. Panel 4 — Heatmap: Latency Distribution Over Time

### 10.1. Question and Query

Heatmap answers: **which latency bands are requests clustering in, and how is that distribution shifting over time?**

With classic histogram buckets:

```promql
sum by (le) (
  rate(http_request_duration_seconds_bucket{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
```

Key characteristics: `le` holds each histogram bucket's upper bound; every evaluation timestamp carries a bucket distribution; `rate` turns bucket counters into observation rates over time; the result feeds a time-by-latency-bucket heatmap.

### 10.2. Query and Visualization Configuration

1. Add visualization → **Heatmap**.
2. Select the Prometheus data source.
3. Paste the histogram bucket query.
4. Query Type: **Range**.
5. In the Prometheus query editor, select Format: **Heatmap**.
6. Grafana's Prometheus data source converts cumulative histogram buckets into non-cumulative buckets and sorts them by bucket boundary.
7. Y-axis unit: **seconds** since the source metric is `_seconds_bucket`.
8. X-axis represents time.
9. Choose a color scheme that highlights high-density bands clearly.
10. Set title: **Checkout — Request latency distribution**.

**Never feed the Time series p95 query into a Heatmap.** P95 is a single scalar quantile per timestamp, stripping away the bucket distribution. Heatmap requires histogram bucket data.

### 10.3. How to Read a Heatmap

- X-axis: time.
- Y-axis: latency bucket/boundary.
- Color: intensity/density of observations in that bucket per time slice.
- Darker bands shifting upward into higher latency buckets: more requests are slowing down.
- A thin band at high latency: potential tail latency/outliers.
- Blank cells: potentially zero observations, query gaps, or bucket/data issues.

Heatmap **does not directly plot p95**. Read it alongside the p95 Time series: Time series tracks a specific quantile, while Heatmap shows distribution shape.

### 10.4. Classic Histogram vs. Native Histogram

The query above applies to classic histograms carrying `le`. For native histograms, query/format behavior may differ by Prometheus, Grafana, and backend versions. Never fabricate an `le` label for native histograms; follow data source documentation and examples for the actual histogram type collected.

If histogram buckets are absent at the source, you cannot reconstruct reliable latency distributions from averages or p95 alone. Instrument histograms or an appropriate distribution source.

## 11. Why Must All Four Panels Share the Same Scope?

If Stat filters `service="checkout"`, Time series selects all services, Table filters `staging`, and Heatmap queries only the last 15 minutes, viewers cannot conclude they describe the same incident.

| Property | Stat | Time series | Table | Heatmap |
| --- | --- | --- | --- | --- |
| Datasource | Prometheus | Prometheus | Prometheus | Prometheus |
| Environment | `$environment` | `$environment` | `$environment` | `$environment` |
| Service | `$service` | `$service` | `$service` | `$service` |
| Dashboard time range | Shared | Shared | Shared | Shared |
| Rate window | `$__rate_interval` | `$__rate_interval` | `$__rate_interval` | `$__rate_interval` |
| Query type | Instant | Range | Instant | Range |
| Output unit | Fraction/percent | Seconds | Errors/s | Bucket rate + seconds |

Panels need not share the same output grain, yet they must maintain **consistent scope and semantics**. If any panel uses a time override or extra filter, state it explicitly in its title/description.

## 12. Placing Transformations Properly

Transformations reshape data frames for presentation. For example: Organize fields renames Route, 5xx/s, and hides unnecessary columns; Sort by orders rows by errors/s; Filter by value trims displayed rows; Labels to fields promotes labels to columns where frame shapes match; Join by field combines multiple queries on a shared key when grains match.

Best practices:
1. Prefer filtering, aggregation, and Top N inside PromQL/the data source.
2. Use transformations to polish schema/formatting.
3. Never join queries by route if each query returns multiple timestamps without handling time alignment.
4. Check for duplicate keys before Join by field.
5. Inspect Data before/after every transformation.
6. Never use Limit transformations to hide a query pulling excessive series/rows.

For example, the Table currently shows `Time`, `route`, and `Value`. Use Organize fields to hide `Time` on an Instant query if unneeded by readers, and rename `Value` to `5xx/s`. If `Time` helps explain freshness, retain it or mention it in the description.

## 13. Consistent Colors, Units, and Thresholds

Each panel needs a title naming the metric and subject; a description explaining query/aggregation/window; a unit matching raw results; thresholds scaled to raw values; consistent color semantics; and non-misleading legends/column names.

Examples: Stat uses 0–1 raw fraction, unit Percent (0.0–1.0), thresholds `0.01` and `0.05`; Time series uses raw seconds, unit seconds, SLO threshold `0.3` for a 300 ms SLO; Table uses raw errors/second, unit errors/s, never mislabeled as error percentage; Heatmap uses seconds bucket boundaries where cell intensity reflects rate/count per query format, never labeling cell units as p95.

Avoid reusing a single green-yellow-red palette across different semantics. In Heatmap, color denotes distribution density; in Stat, threshold color denotes status against targets. Document this in legends/descriptions wherever readers could misinterpret it.

## 14. Linking from the Dashboard to Logs and Traces

The four panels show **where and when** a problem occurred; logs and traces uncover the cause.

### 14.1. Data Links from Stat / Time Series

Create panel links to a Logs/Explore dashboard; pass selected environment/service; pass the active time range; open a Loki query filtered by service and severity if supported by the target dashboard; preserve timezone/absolute time context.

### 14.2. Data Links from Table

For a route showing high 5xx rate, pass `service`, `route`, and `environment`; open the Logs dashboard with matching selectors; if a trace ID appears in log results, pivot to Tempo by trace ID.

Never assume metric counters carry trace IDs; trace IDs belong in logs/traces rather than Prometheus labels due to cardinality. Open Logs by service/route/time first, then extract the trace ID from a log entry.

### 14.3. Heatmap Drill-Down

Heatmap helps pinpoint an anomalous time slice or latency bucket. From that window, on-call opens Logs/Explore or zooms into Time series. If adding per-cell data links, verify your visualization/plugin exposes timestamp/value context; do not assume every panel link carries cell coordinates.

## 15. Query Inspector and Inspect Data: Verifying Four Data Shapes

Verify every panel independently:

| Panel | Inspect Verification |
| --- | --- |
| Stat | Single instant value, raw fraction, right labels |
| Time series | Timestamps + p95 seconds; `le` preserved prior to `histogram_quantile` |
| Table | At most 10 rows, `route` label, and errors/s |
| Heatmap | Range data with `le` buckets; Format=Heatmap and ascending bucket boundaries |

Query Inspector reveals interpolated queries after variables; query type Instant/Range; time range from/to; step/interval; format and response; and data source/plugin errors.

Inspect Data reveals data frames, fields/labels, raw values, and transformation outputs.

If Heatmap renders a single line or Table renders an unexpected single row, inspect data shape and Format before tweaking colors or visualizations.

## 16. Optimizing Performance While Preserving Meaning

Keep route/series counts moderate in overviews; use `$__rate_interval` suited to scrape cadence; cap Tables via PromQL `topk`; never use raw request URLs as labels; avoid refreshing faster than ingestion updates without cause; set Max data points and Min interval appropriately for range and panel width; watch Heatmap CPU/memory cost when bucket/point counts are high; never replace histograms with averages when tail latency matters; and keep drill-down links for deep queries rather than loading all logs/traces on dashboard open.

Heatmaps in particular can be heavy because they plot many buckets across time. Balance time range, query step, bucket count, and outlier visibility. Never drop buckets so aggressively that tail latency vanishes.

## 17. Reading the Dashboard During an Incident

Suppose the dashboard shows Stat 5xx ratio jumping to 6.2%; Time series p95 rising from 180 ms to 900 ms; Table showing `/payments/authorize` with the highest 5xx/s; and Heatmap showing observation density shifting into higher latency buckets.

Workflow:
1. Confirm `environment`/`service` are right.
2. Select the incident time window on the dashboard.
3. Use Time series to pinpoint spike start and end times.
4. Use Table to identify the affected route.
5. Use Heatmap to see whether tail latency distribution shifted concurrently.
6. Open the Logs dashboard filtered by service/route/time.
7. Locate a trace ID in the logs.
8. Open the corresponding Tempo trace.
9. Compare timestamps, status, span durations, and service labels.
10. Record evidence and update the incident timeline.

Do not conclude the payment dependency is the root cause solely from p95/Heatmap. Verify using traces, logs, or dependency metrics.

## 18. Case Study: One Dashboard, Four Panels, One Evidence-Backed Conclusion

### 18.1. Baseline

During a normal hour, 5xx ratio is 0.2%, p95 is 180 ms, Top route 5xx/s is low, and Heatmap concentrates in low latency buckets. During a hypothetical incident hour, 5xx ratio reaches 6.2%, p95 hits 900 ms, route `/payments/authorize` has the highest 5xx/s, and Heatmap develops a dense band between 0.5 and 1.0 seconds.

These numbers are simulated data for learning how to read dashboards, not recommended thresholds for all services.

### 18.2. Analysis

| Evidence | What Can Be Concluded | What Cannot Yet Be Concluded |
| --- | --- | --- |
| Stat 5xx ratio rose | Overall error ratio increased in scope/window | Which route caused the errors |
| Time series p95 rose | Tail latency rose over time | Which dependency slowed down |
| Table top route | Route with highest absolute error rate | Whether it has the highest error ratio |
| Heatmap shifted to higher buckets | Latency distribution worsened, heavier tail | Root cause |

### 18.3. Confirming with Logs/Traces

Open Loki for `service=checkout`, route `/payments/authorize`, and the incident window; find timeout/5xx logs and copy a trace ID; open the Tempo trace; inspect the Payment dependency call span for duration/errors; compare failing traces with successful ones; if traces are missing, check sampling, retention, tenant, and instrumentation before concluding no requests occurred.

Example conclusion: the panels pinpoint the authorize route as the hot spot; traces confirm the payment dependency span accounts for most elapsed time and throws timeouts. This provides far stronger evidence than guessing root cause from charts alone.

## 19. Step-by-Step Hands-On Lab

Run this on a Grafana sandbox or an editable copy of a dashboard. You need a Prometheus data source matching the metric contract in Section 2; if classic histogram buckets are missing, use a test dataset or mark Heatmap unverified.

### Step 1 — Verify Source Data

In Explore, confirm `http_requests_total` carries `environment`/`service`/`route`/`status` labels; confirm `http_request_duration_seconds_bucket` carries `le`; verify metric types/cadence and inspect raw samples; ensure `route` is a route template; record data source UID and active environment.

### Step 2 — Create Dashboard and Variables

Create a new dashboard; add `environment` variable; add `service` variable; enable Multi-value/All if needed; set defaults to `prod` and `checkout` in your sandbox; test interpolation with a sample query; set time range to Last 1 hour.

### Step 3 — Build Stat

Add Stat panel; enter the error ratio query from Section 7; set Type Instant; choose Percent (0.0–1.0); configure thresholds on raw fractions; test zero traffic and missing 5xx series cases; cross-check numerator/denominator in Explore.

### Step 4 — Build Time Series

Add Time series; enter the `histogram_quantile` query from Section 8; set Type Range and Format Time series; keep `le` in aggregation; set unit seconds; add a `0.3` seconds SLO threshold if appropriate for the lab; inspect spikes and No data gaps.

### Step 5 — Build Table

Add Table; enter the `topk` 10 routes query from Section 9; set Type Instant and Format Table; set unit errors/s; rename fields `Route` and `5xx/s`; sort descending; confirm query returns at most 10 routes and understand the ranking basis.

### Step 6 — Build Heatmap

Add Heatmap; enter the classic histogram bucket query from Section 10; set Type Range; choose Format Heatmap in the Prometheus query editor; verify `le` buckets convert/sort cleanly; set Y-axis unit seconds; inspect X-axis time and color intensity; compare against the p95 Time series.

### Step 7 — Synchronize Scope

Verify `environment`/`service` variables match across all four panels; confirm shared dashboard time range; remove unintended panel time overrides; verify shared rate windows; open Query Inspector for every panel.

### Step 8 — Polish Presentation

Write titles/descriptions explaining metrics and aggregations; set units, decimals, and thresholds to matching scales; keep only needed Table columns; pick a Heatmap palette showing density clearly; keep Time series legends concise; never reuse Stat threshold colors to interpret Heatmap density.

### Step 9 — Configure Drill-Down

Add panel or data links from the dashboard to Logs/Explore passing environment/service/time; link Table routes to Logs filtered by route/time; link log trace IDs to Tempo traces; verify Viewer role can open destination dashboards.

### Step 10 — Test and Save

Use a positive control containing known traffic, latency, and errors; use a negative control with an empty environment; confirm No data is never turned into misleading zeros; test `All` and a specific service; test `15m`, `1h`, and `24h` ranges; reload dashboard as Viewer; save dashboard and record UID; document queries, units, thresholds, and test results.

## 20. Acceptance Criteria

| Check | Expected Result |
| --- | --- |
| Stat | Raw fraction error ratio displays accurate percentage; no-traffic never fakes 0% |
| Time series | p95 over time, seconds unit, and matching-scale threshold |
| Table | At most 10 routes by 5xx/s, accurate unit, clear sort order |
| Heatmap | Histogram buckets over time, seconds boundaries, meaningful color intensity |
| Variables | All four panels update consistently on environment/service changes |
| Time range | All four panels share range without unintended overrides |
| Query Inspector | Queries interpolate cleanly with right Type/Format |
| Data shape | Stat scalar; Time series range; Table rows; Heatmap histogram buckets |
| Drill-down | Logs/Tempo receive accurate service/time/trace context |
| Permissions | Viewer views panels and accesses only authorized data |
| No data | Missing data is never equated with zero |
| Performance | Query/render times and series/bucket counts suit an overview dashboard |

Never sign off using screenshots alone. Verify query results, data shapes, units, variable interpolation, and no-data behavior.

## 21. Common Troubleshooting Table

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Stat shows 0% despite zero traffic | Query forces No data to zero or wrong denominator | Check total rate and no-traffic semantics |
| Stat shows 250% | Query multiplied by 100 while unit expects fraction (or vice versa) | Align raw value and percent unit |
| Stat shows multiple tiles | Query retains extra labels or Show All values selected | Aggregate to single value or configure Stat reducer |
| Time series has no data | Wrong metric/labels or histogram not scraped | Check Explore and metric contract |
| p95 always 0 | Missing/wrong buckets, window too short, or sparse samples | Check buckets, rate window, and sample count |
| p95 rises while Heatmap stays flat | Scope/query/format mismatch or heatmap lacks histogram buckets | Compare selectors, Type, Format, and raw data |
| Heatmap shows one line | Query Format still Time series or wrong frame shape | Select Format Heatmap and inspect response |
| Heatmap Y-axis not seconds | Unit/metric schema differs from assumption | Inspect bucket boundaries and metric name |
| Heatmap very slow | Too many buckets/points/wide time range | Narrow time range/step intentionally |
| Table shows no routes | No 5xx series or wrong `route` label | Inspect selectors and raw metric |
| Table returns over 10 rows | `topk` missing from query or another transformation applied | Inspect interpolated query |
| Table sorts incorrectly | Wrong sort field or misnamed unit/field | Sort on raw `5xx/s` Value field |
| Table shows paths with IDs | Instrumentation emits raw URLs as labels | Switch to route templates in instrumentation |
| Selecting service leaves one panel unchanged | Panel missing variable matcher | Check query selector on that panel |
| All fails | All custom value incompatible with regex matcher | Check `.*`, `=~`, and interpolation |
| Panel time range drifts | Panel time override or different relative time | Remove override / align range |
| Query Inspector shows error | Data source/plugin/query syntax | Read error details and test query in Explore |
| Data link opens wrong service | Link passes wrong variable/field | Inspect URL and field context |
| Logs exist but Tempo lacks trace | Sampling, retention, tenant, or wrong trace ID | Check trace ID, tenant, and sampling |
| Viewer sees No data | Data source permissions or tenant access | Check Viewer permissions and data source |
| Dashboard loads slowly | High cardinality/buckets/overly fast refresh | Reduce scope, step, series, and refresh rate |

## 22. Pre-Release Checklist

- [ ] All four panels solve one operational problem and share one scope.
- [ ] Metric contract verified in Prometheus.
- [ ] Route labels use stable route templates.
- [ ] `environment`/`service` variables have clear defaults and All behavior.
- [ ] Stat query is Instant and aggregates to a single value.
- [ ] Stat error ratio uses numerator/denominator in the same scope/window.
- [ ] Stat unit Percent (0.0–1.0) matches raw fraction.
- [ ] Stat thresholds match raw value scale.
- [ ] Time series query is Range and applies `histogram_quantile` to classic buckets.
- [ ] `le` label preserved in aggregation before `histogram_quantile`.
- [ ] Time series seconds unit or millisecond conversion applied once only.
- [ ] Table query is Instant, Format Table, with Top N done at the data source.
- [ ] Table unit is errors/s, not mislabeled as error percentage.
- [ ] Heatmap query uses histogram bucket data, never p95 scalar.
- [ ] Prometheus Format Heatmap enabled for classic cumulative buckets.
- [ ] Heatmap bucket unit and color intensity explained.
- [ ] All four panels share `environment`/`service` and time range.
- [ ] No unintended time overrides exist.
- [ ] Query Inspector and Inspect Data checked.
- [ ] Transformations do not mask query/data-shape errors.
- [ ] No data and zero are distinguished.
- [ ] Data links preserve service, environment, time, and trace context.
- [ ] Logs/Tempo drill-down works under Viewer permissions.
- [ ] Tested positive/negative controls, All, and multiple time ranges.
- [ ] Dashboard has clear titles/descriptions/units/thresholds.
- [ ] Query/render performance fits overview goals.
- [ ] Ownership and dashboard update workflow defined.

## 23. Self-Assessment Questions and Suggested Answers

**Question 1 — Stat:** Why does an error ratio of `0.025` need the Percent (0.0–1.0) unit to display `2.5%`?

**Question 2 — No data:** Why shouldn't Stat be forced to `0%` when total request rate has no data?

**Question 3 — Time series:** Why must `le` be preserved inside `sum by` before `histogram_quantile`?

**Question 4 — Table:** Is a Top 10 routes query by `5xx/s` identical to Top 10 routes by error ratio?

**Question 5 — Heatmap:** Why can't a scalar p95 query serve as input to a latency distribution Heatmap?

**Question 6 — Prometheus format:** What does Format Heatmap do to classic cumulative histogram buckets?

**Question 7 — Query type:** Why do Stat/Table typically use Instant, while Time series/Heatmap use Range?

**Question 8 — Variables:** When a variable supports Multi-value/All, why is the regex matcher `=~` typically used?

**Question 9 — Cardinality:** Why avoid raw URLs or trace IDs as Prometheus labels?

**Question 10 — Scope:** If Table filters `prod` while Heatmap filters `staging`, what goes wrong when reading the dashboard?

**Question 11 — Drill-down:** Why shouldn't you assume Prometheus metrics always contain trace IDs?

**Question 12 — Acceptance:** Beyond screenshots, what must be checked to prove a dashboard is accurate?

### 23.1. Suggested Answers

1. `0.025` is a fraction; the 0–1 formatter renders it as `2.5%`.
2. Zero traffic/missing metrics does not mean healthy error-free traffic; `0` masks missing telemetry.
3. `le` holds histogram bucket upper bounds; dropping it destroys the distribution structure needed for quantiles.
4. No. `5xx/s` measures absolute error rate; error ratio requires dividing by total request rate per route.
5. P95 is only a single quantile per timestamp; Heatmap needs multiple buckets to display the distribution.
6. The data source converts cumulative buckets into discrete buckets and orders them by bucket boundary for Heatmap rendering.
7. Instant returns one sample/series at evaluation time; Range returns multiple points across the time range for trends/distributions.
8. A regex matcher matches single values, multiple values, or All values like `.*`.
9. Raw URLs/trace IDs create massive cardinality, inflating series counts and storage/query costs.
10. Panels no longer share the same scope; they cannot be read together as four views of one incident.
11. Trace IDs live in log/trace context; adding them as metric labels explodes cardinality and instrumentation rarely emits them there.
12. Check queries, Type/Format, data frames, units, thresholds, variable interpolation, time ranges, no-data behavior, links, and Viewer permissions.

## 24. Official Grafana Documentation

The documentation pages below describe these visualizations and how the Prometheus data source formats data. Option names may change across Grafana versions; check docs matching your deployed version.

- [Stat visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/stat/) — single value display, reducers, thresholds, and sparklines.
- [Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/) — plotting values by timestamp.
- [Table visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/table/) — tabular rows/columns, field styling, and data links.
- [Heatmap visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/heatmap/) — histogram distributions over time and bucket settings.
- [Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/) — Instant/Range type and Time series/Table/Heatmap formats.
- [Introduction to histograms and heatmaps](https://grafana.com/docs/grafana/latest/fundamentals/intro-histograms/) — histogram buckets, density, and pre-bucketed data.
- [Configure data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/) — linking dashboards/panels while preserving context.
- [Configure standard options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/) — units, display names, and how formatters affect rendering.

## 25. Summary: Each Panel Answers One Question, Together Forming One Workflow

An effective operational dashboard coordinates four visualizations: **Stat** shows current state and threshold breaches; **Time series** shows when an incident started, grew, or subsided; **Table** identifies which route/service needs immediate investigation; **Heatmap** shows how the latency distribution and tail behavior are shifting.

To make them tell a single coherent story: share the same data source, variables, and time range; match query type/format to data shape; align units and thresholds with raw values; aggregate at the data source whenever possible and use transformations only to polish presentation; verify queries using Query Inspector and Inspect Data; build links to Loki/Tempo for root-cause evidence; and validate against known data plus No data scenarios.

**Remember:** Stat, Time series, Table, and Heatmap are not four ways to decorate one query. They are four tools answering four distinct operational questions. Sharing scope, time, and metric definitions lets on-call move smoothly from anomaly detection to target identification, distribution understanding, and opening the exact logs and traces needed to find the root cause.
