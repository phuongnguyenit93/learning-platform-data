# Reading returned data before choosing a panel type

> **Chapter:** Data Modeling  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to investigate system incidents.

When a query in Grafana returns data, the next step should not be immediately picking the flashiest chart type. You need to inspect **which fields the data contains, which field is time, whether types are numeric or string, how many rows/series exist, whether values are missing, and whether units are right**. Only after reading the structure and meaning of the result can learners choose Time series, Stat, Table, Logs, Trace view, or another visualization.

For example: for the same checkout system, a result of "42 requests/second at 10:00" fits a time series chart; a log `{"level":"error","trace_id":"..."}` needs to be viewed as an event; while a trace with many spans needs an interface showing hierarchy and duration. Forcing all three into one panel type can lose investigative context.

**Learning objectives:** After this lesson, learners can read results in Explore and Panel inspector, identify data types and **Grafana data frame** structures, distinguish time series/table/log/trace, spot common discrepancies before plotting, use transformations only when genuinely needed, and justify why each panel type is chosen.

## 1. Data flow from query to panel

Grafana typically sends queries to a **data source** (Prometheus, Loki, Tempo, or compatible system), receives results, converts them into displayable data structures, applies transformations (if any), and only then uses a visualization to render. Depending on plugin and query format, internal conversion steps may vary; what matters is inspecting **data at the boundary before rendering**.

~~~mermaid
flowchart TD
    Q["Question to answer"] --> D["Data source + query"]
    D --> R["Result: fields / rows / series / metadata"]
    R --> I["Inspect data: Inspect / Explore"]
    I --> C{"Are data types and meaning right?"}
    C -->|"No"| F["Fix query, filter, time, labels, unit"]
    F --> D
    C -->|"Yes"| T["Transformation if needed"]
    T --> V["Choose visualization and field options"]
    V --> X["Verify panel against question and raw data"]
~~~

Each layer has a distinct responsibility:

| Layer | Function | Example to verify |
|---|---|---|
| **Data source / query** | Select and aggregate source data | Computing rate, count, or percentile? |
| **Query result** | Return structured values | Are `Time`, `Value`, `service`, and right labels present? |
| **Transformation** | Filter, join, reduce, or sort results | Did it drop timestamps, turn numbers to strings, or duplicate rows? |
| **Visualization** | Encode data into lines, bars, stat boxes, tables, waterfalls... | Does the visual form match the nature of the data? |
| **Field options** | Units, decimals, legends, thresholds, colors, mappings | Is `0.02` a 2% ratio or a count of 0.02? |

A plausible-looking visual **does not prove the query is right**. If a query miscounts requests, aggregates wrong labels, or has timezone skew, a visualization can still draw a pretty chart that leads operators to the wrong conclusion.

## 2. Grafana data frames: how to read fields and rows

Grafana uses the **data frame** concept to represent data for visualizations. You can picture a frame as a collection of **fields (columns)** with equal value counts by row position; each field has a **name, data type, value array**, and sometimes labels, display config, or metadata. A single query can return **multiple frames**.

Illustrative hypothetical data frame after querying a metric:

| Time | service | requests_per_second |
|---|---|---:|
| 10:00:00 | checkout | 42 |
| 10:00:00 | payment | 15 |
| 10:01:00 | checkout | 55 |
| 10:01:00 | payment | *null* |

Read with concrete questions:

- **Time:** timestamp representing the observation point; know display timezone and query range.
- **service:** grouping field; not a measurement unit.
- **requests_per_second:** numeric field, quantity measured in requests/second.
- **null:** a missing value at that point; **does not mean 0 requests/second**.
- **Multiple services at the same timestamp:** one row per time–service pair; when plotting, determine whether each service stays a separate series or gets aggregated.

### Common field types

| Type | Example | How to think when building panels |
|---|---|---|
| **Time** | `2026-12-08T10:00:00Z` | Time axis or event-ordering field |
| **Number** | `42`, `0.017`, `850.5` | Can plot on numeric axis, sum/mean/last, assign unit |
| **String** | `checkout`, `"timeout"` | Grouping label, log message, status name |
| **Boolean** | `true`, `false` | Status/flag, usable with value mapping |
| **Other plugin-specific types/structures** | Composite fields, labels, metadata, trace attributes | Check specific format and visualization support |

**A field name does not guarantee its field type:** a column named `latency_ms` might contain strings `"850 ms"` rather than the number `850`. If typed as string, calculations like mean or p95 will not work as expected. Fix at the source or convert types cleanly before computing; do not merely rename the axis.

### Fields, labels, and display names

In metrics, many series share the same metric name while differing in **labels**: `service="checkout"`, `env="staging"`, `instance="api-1"`. Grafana can represent labels inside field metadata or as columns depending on query format and plugin. **Display names** in legends can be constructed by Grafana from metric name and labels; they are not necessarily the actual field name.

Example of two series with the same metric name:

~~~text
http_requests_total{service="checkout",instance="api-1"}
http_requests_total{service="checkout",instance="api-2"}
~~~

These are two distinct series. If you intend to plot **total** checkout traffic, aggregate properly in the query; if you intend to compare instances, keep `instance`. Hiding the instance name in the legend does not add their values together.

## 3. Four common result shapes

### 3.1. Wide time series

Each row has one timestamp, with multiple numeric columns representing series:

| Time | checkout | payment |
|---|---:|---:|
| 10:00 | 42 | 15 |
| 10:01 | 55 | 12 |
| 10:02 | 49 | 16 |

With this data, **Time series** displays two lines `checkout` and `payment` along the same time axis. There is no need to sum the two columns if the question is "which service saw rising load?".

### 3.2. Long time series

Each row contains timestamp, label, and value; timestamps may repeat:

| Time | service | value |
|---|---|---:|
| 10:00 | checkout | 42 |
| 10:00 | payment | 15 |
| 10:01 | checkout | 55 |
| 10:01 | payment | 12 |

This shape is convenient for grouping or plotting from tabular outputs. Depending on plugin and panel, Grafana may convert long format into series automatically or need an appropriate transformation. **Inspect how each field is recognized first**; do not assume every string column automatically splits into separate series.

### 3.3. Event table

| timestamp | service | level | message | trace_id |
|---|---|---|---|---|
| 10:01:12 | checkout | error | payment timeout | abc123 |
| 10:01:15 | checkout | info | retry scheduled | def456 |

Here, each row is an **event**. **Table** or **Logs** views preserve messages and trace IDs; line charts are unsuitable until a **time-based aggregation** such as error log count per 5 minutes is defined.

### 3.4. Traces and spans

| trace_id | span_id | parent_span_id | service | duration_ms |
|---|---|---|---|---:|
| tr-001 | s1 | *null* | checkout | 780 |
| tr-001 | s2 | s1 | inventory | 45 |
| tr-001 | s3 | s1 | payment | 620 |

A trace has **parent–child** relationships among spans. To find which step made a request slow, use the **trace viewer** in Explore or a compatible visualization to inspect ordering, durations, and span attributes. Plotting only `duration_ms` while dropping `parent_span_id` loses critical context. The table above is **illustrative**, not Tempo's required wire format.

## 4. Reading data in Explore and Panel inspector

### Step 1 — Start from the question and query

Example question: "Did Checkout's 5xx error rate rise when p95 increased?" First identify sources:

- **Prometheus:** request rate, error rate, p95 if an appropriate histogram exists.
- **Loki:** error logs, timeouts, messages with trace IDs.
- **Tempo:** request traces showing which span caused delay.

Open **Explore**, select the right data source, set a time range covering the event, and run a simple query known to have data. Explore is ideal for verifying metrics/labels/log fields before locking them into a dashboard.

### Step 2 — Switch to raw data or table view

Before picking a panel type, check results in **Table** view when supported by the data source, inspecting field names, types, row counts, labels, and concrete values. Use Explore's source-specific detail tools: log lines, parsed fields, trace IDs, or waterfalls.

For an existing panel, open the panel menu and go to **Inspect** or **Query inspector** (names and placement vary by Grafana version). Useful sections:

| Area to inspect | Used to verify |
|---|---|
| **Query** | Actual sent query, interpolated variables, time range/interval when shown |
| **Data** | Data frames/fields and values received by panel; CSV export if UI supports it |
| **Response / request details** | API errors, query info, and payloads when provided by plugin |
| **Stats** | Latency, row/series counts, and execution stats when available |
| **Before/after transformations toggle** | View original vs. post-processing results if supported by Grafana version |

Not every data source or version shows identical tab names or detail levels. If inspector lacks details, return to Explore or adjust data presentation to verify **the raw query before transformations**.

### Step 3 — Answer eight minimum questions

1. **What does the query return?** Time series, table, logs, traces, or multiple frames?
2. **What does each row/point represent?** One measurement, one event, one service, one span, or an aggregated value?
3. **Which time field is authoritative?** Do timestamps share resolution and timezone?
4. **Which fields are numeric?** Are units seconds, milliseconds, bytes, requests/second, or ratios?
5. **Which labels are grouping?** Should we aggregate or keep per service/instance/status?
6. **Are there missing/non-finite values?** Do `null`, `NaN`, `+Inf`, `-Inf`, and gaps appear?
7. **Is data volume reasonable?** Are there millions of logs, thousands of series, or overly sparse samples?
8. **Does the query match the question?** For instance, errors/second differs from error percentage.

Only once these questions are answered should you finalize visualization type and transformations.

## 5. Distinguishing No data, 0, null, and non-finite data

This is one of the most critical skills when reading incident dashboards.

| Symptom | Possible meaning | Action required |
|---|---|---|
| **No data** | Query returned no series/rows in range; missing target, wrong label, or not yet ingested | Check source, time range, labels, permissions, filter conditions |
| **0** | Valid measurement equal to 0 | Display 0 if real, e.g., 0 requests/second |
| **null** | No value for a field at that position | Fill 0 only if data definition allows; consider leaving a gap |
| **NaN** | Calculation has no finite numeric value, e.g., certain divide-by-0 cases | Check denominator, input data, and formula |
| **+Inf / -Inf** | Infinite result from calculation or source semantics | Check query before setting thresholds/axes |
| **Stale un-updated points** | Collector/target stopped sending, query holds old value, or wrong time range | Check last timestamp, scrape/ingestion, and current time |

**Do not replace all missing values with 0** just to make a chart look continuous. In observability, telemetry loss gaps may be failure signals that need detection. Likewise, connecting points across an absent interval can trick viewers into thinking the system was healthy throughout.

For a 5xx/second metric, if zero `status=~"5.."` series existed during the window, Prometheus may return **no series** rather than a series of 0s. Any zero fallback must be designed and verified per calculation semantics, avoiding turning missing telemetry into a "no errors" report.

## 6. Query mode affects data shape

The exact same Prometheus metric can return different results depending on **Range** vs. **Instant** query:

| Mode | Purpose | Expected shape |
|---|---|---|
| **Range query** | View changes over time, e.g., last 1 hour | Multiple timestamps and values per series |
| **Instant query** | View value at a single evaluation timestamp | One value per series at evaluation time; representable as table or stat |

Example:

~~~promql
sum by (service) (
  rate(http_requests_total{env="staging"}[5m])
)
~~~

With **Range**, data has multiple timestamps per `service`, suiting **Time series**. With **Instant**, data reflects one timestamp, convenient for **Stat**, **Bar gauge**, or **Table** to compare services.

Note: **Stat can still use Range** and take `Last (not null)`; an Instant query is not strictly mandatory for Stat. Choose the query mode matching goal and cost: if only current values are needed, an Instant query avoids loading full history.

### Reading counters properly

~~~promql
http_requests_total{service="checkout"}
~~~

This query returns a **cumulative counter**. If a line climbs from 1,000 to 100,000, you cannot conclude the service is receiving "100,000 requests/second". To compute requests/second, use:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

`rate()` handles counter resets per PromQL semantics and computes average rate over the window. Verify **unit is requests/second**. To get **total requests over a window**, consider `increase()` with an explicit range instead of renaming `rate` to "total".

### Reading latency metrics and percentiles

Suppose the source has classic histogram `http_request_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

This is an **estimate of p95 processing duration** from the histogram, typically in **seconds** if instrumentation uses seconds. Set unit `seconds` in Grafana; do not read `0.8` as `0.8 ms`. To display in milliseconds, Grafana can auto-format the value when field unit is configured properly without multiplying inside the query.

**Native** histograms use different query syntax than classic `_bucket`. Before using heatmaps/percentiles, check metric type and actual buckets, as quantile accuracy depends on bucket distribution.

### Distinguishing ratio from percent

~~~promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

A returned value like `0.02` means **ratio 0.02 = 2%**, so choose the percent unit for **0.0–1.0**. If the query multiplied by `100`, use the percent unit for **0–100**. Choosing the wrong scale causes the dashboard to show 0.02% when the true value is 2%.

If the denominator has no traffic or data, output can be empty/non-finite; inspect query and "zero-traffic" definition before inferring 0% error rate.

## 7. Reading logs before choosing Logs vs. aggregated charts

Logs typically carry **event** semantics: timestamp, level, stream labels, message text, and optionally JSON-parsed fields. LogQL example for Loki:

~~~logql
{service="checkout",env="staging"} | json | level="error"
~~~

This query assumes streams carry `service` and `env` labels and log bodies are JSON containing `level`. Results normally fit **Logs** in Explore, or Table when comparing extracted fields. Not all logs are JSON, and stream labels differ from fields parsed from payloads.

If the question changes to **"How many error logs per minute?"**, you may need a **metric query** from logs:

~~~logql
sum(
  count_over_time(
    {service="checkout",env="staging"} | json | level="error" [1m]
  )
)
~~~

This is the **count of error log lines in a 1-minute window** observed at evaluation timestamps; run in Range mode, it fits Time series. It **does not automatically equal failed request count**: one request can write multiple error lines, or none at all. Define the metric clearly before placing log counts on a dashboard next to HTTP 5xx.

Before picking a visualization, check:

- Do log timestamps fall within the incident window? Ingest timestamp and event timestamp can differ.
- Is `level` a stream label or a post-parse JSON field? Is the query filtering at the right stage?
- Do log lines have `trace_id`/`request_id` to open matching traces?
- Does the data contain tokens, emails, PII, or secrets that must be restricted in dashboards/links?
- Is output capped by line limit or query range? Never conclude "there were only 100 errors" just because the UI shows the first 100 lines.

**Choose Logs** when reading event progression and context; **Time series** when the query builds a valid time-indexed numeric quantity; **Table** when auditing and comparing multiple fields.

## 8. Reading traces before choosing display types

With Tempo, you can search traces by service attributes when TraceQL is supported:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Search results return a list of traces; open one to inspect spans, durations, services, statuses, and attributes. Before concluding a service is slow, read:

| Field/relationship | Meaning during investigation |
|---|---|
| **trace ID** | Identifier of the entire request path |
| **span ID / parent span ID** | Relationship between execution steps |
| **start time / duration** | Ordering and time spent in each step |
| **service name** | Service emitting the span; should align with logs/metrics |
| **span attributes / status** | Endpoint, dependency, error, or context, if emitted |

Traces are usually best viewed in **trace viewer/waterfall** because parent–child structure matters more than a list of numbers. To plot "hourly p95 of payment span", you need a **well-defined derived/aggregated metric** (such as pipeline-generated span metrics), not merely switching raw trace visualization to Time series.

Note on **sampling**: not all requests have traces when sampling is active. One slow trace shows that request's behavior; it does not prove overall p95 across all requests unless aggregation accounts for sampling and coverage.

## 9. Visualization selection table from data structure

| Question | Required data shape | Visualization to consider | Mistake to avoid |
|---|---|---|---|
| "When did traffic change?" | Timestamp + numeric values over time | **Time series** | Plotting raw counter as requests/s |
| "What is the current value?" | One number or points with clear reduction | **Stat** | Using Max yet naming it Current |
| "Which service has the most errors?" | Service category + error count/rate | **Bar chart**, **Bar gauge**, **Table** | Comparing raw counts across services with vastly different traffic without context |
| "What did the specific log say?" | Timestamp + message + event metadata | **Logs**, **Table** | Using line charts for text messages |
| "Where was this request slow?" | Trace + related spans and durations | **Trace view** | Plotting duration alone and losing parent/child |
| "What is the response-time distribution?" | Histogram/buckets or suitable raw observations | **Heatmap**, **Histogram**, or quantiles | Confusing aggregated histograms with raw sample lists |
| "When did node status change?" | Time + status per node/series | **State timeline**, **Status history** | Putting status strings on numeric axes without mapping |
| "What are the detailed labels and figures?" | Table with category and value columns | **Table** | Drawing hundreds of unreadable series |
| "Did value cross a defined threshold?" | One current value with meaningful unit/threshold | **Gauge**, **Stat** | Arbitrary thresholds or omitted units |

These are **selection guidelines**, not rigid rules for every plugin. Supported data frames, field types, and query options vary across Grafana versions.

## 10. Using transformations after understanding data

Transformations help when queried data is semantically accurate yet its **shape** is inconvenient for the panel. Examples:

| Transformation | Need | What to verify |
|---|---|---|
| **Organize fields** | Rename, reorder, hide table columns | Do not assume hiding columns removes sensitive data from the source |
| **Filter fields by name** | Keep only columns needed for display | Did you accidentally drop timestamp or numeric field? |
| **Filter data by values** | Keep rows matching conditions | Field types, conditions, and null handling |
| **Labels to fields** | Turn series labels into fields/columns | Expanding columns, joins, and label counts can make data overly wide |
| **Reduce** | Collapse time series to last, mean, min, max... | Does reduction match question and time range? |
| **Group by** | Aggregate records by category | Avoid double-counting or losing distribution meaning |
| **Join by field** | Combine two tables on a shared key | Are keys unique, do timestamps align? |
| **Convert field type** | Convert numeric/timestamp strings to usable types | Do inputs share consistent format, how are invalid values handled? |

### Example: from time series to Stat

Suppose Prometheus query returns:

| Time | checkout_rps |
|---|---:|
| 10:00 | 42 |
| 10:01 | 55 |
| 10:02 | 49 |

To display the **latest value in the window**, configuring Stat to take **Last (not null)** yields `49` requests/second. Choosing `Mean` yields roughly `48.67` requests/second; choosing `Max` yields `55` requests/second. The three numbers answer **three different questions**. You cannot just change the title to give them the same meaning.

### Example: joining by service

Two results:

| service | rps |
|---|---:|
| checkout | 100 |
| payment | 30 |

| service | error_ratio |
|---|---:|
| checkout | 0.02 |
| payment | 0.01 |

You can **join by field `service`** to produce:

| service | rps | error_ratio |
|---|---:|---:|
| checkout | 100 | 0.02 |
| payment | 30 | 0.01 |

If the second table has multiple rows per service by endpoint or instance, a direct join can **multiply rows**. Aggregate to shared keys or use multi-key joins before combining. If one table reflects 10:00 and the other reflects 10:30, joining by `service` **is not enough** to claim both values occurred simultaneously.

**Processing order matters:** dropping `Time` via Organize/Filter before a Time series removes the time axis. Running Reduce too early leaves no time series for subsequent steps. When getting "No data" after transformations, temporarily disable transformations and inspect the raw result.

## 11. Checking labels, cardinality, and visual readability

Series counts typically grow with label combinations. A metric with 4 services × 3 environments × 50 instances × 20 status/route groups can generate a huge number of series; plotting them all on one Time series slows dashboards and makes legends unreadable.

Before selecting a panel, decide the **useful granularity**:

1. **Service-wide:** use `sum(...)` or suitable aggregation in the query.
2. **Compare services:** keep `service` label with `sum by (service)(...)`.
3. **Isolate instances:** keep `instance` when drilling down, using dedicated panels or variables.
4. **Never use request/user identifiers as metric labels** if they cause excessive cardinality; look up request details in logs/traces when appropriate.
5. **Separate overview and deep-dive dashboards** when series/field counts exceed readability.

Specifically, `sum by (service)(rate(...))` over time yields one series per service; accidentally adding `instance` to the aggregation spawns many series. **Changing the legend alone** does not reduce queries or backend series.

## 12. Real-world scenario: p95 spiked yet the table looks normal

**Context:** On-call sees the `Checkout health` dashboard has a p95 Time series spiking to 1.2 seconds at 10:20, yet the "Latency current" table displays 0.3. Inspect returned data before concluding the dashboard contradicts itself.

### Investigation workflow

1. **Verify queries and time:** check if both panels use the same data source, service, environment, and time range. Check `rate()` window and quantile calculation.
2. **Check actual timestamps in results:** Time series shows p95 point-by-point, whereas Stat/Table may reduce the entire range using `Last (not null)`; if the 1.2-second spike already passed, a latest value of 0.3 seconds can be completely accurate.
3. **Check units:** does the p95 panel use seconds or milliseconds? Did one panel multiply by 1,000 in the query while keeping unit seconds?
4. **Check aggregation:** does the p95 panel use `histogram_quantile` with `le` and identical service/route filters? The table might compute `avg` instead of p95—two distinct quantities.
5. **Read data frames:** inspect `Time`, numeric fields, labels, and points around 10:20, including nulls/gaps.
6. **Disable transformations to compare:** if the table uses Reduce or join, compare against pre-processing source data.
7. **Drill into signals:** if the p95 spike is real, open logs in that time range and a related Tempo trace (if available) to find slow spans; avoid treating presentation errors as backend root-cause evidence.

**Possible conclusions:** Both panels are accurate yet answer different questions (historical peak vs. current value); or one panel uses the wrong unit/aggregation. The distinguishing evidence lies in **results and reduction settings**, not chart appearance alone.

## 13. Hands-on lab: choosing panels based on returned data

Suppose the team has Grafana with Prometheus holding HTTP metrics for `checkout`, Loki holding JSON logs, and Tempo holding matching traces. Do not manually inject fake data into production; use a lab environment or authorized test data.

### Part A — Metrics

1. In Explore/Prometheus, run:

   ~~~promql
   sum by (service) (
     rate(http_requests_total{env="staging"}[5m])
   )
   ~~~

2. Inspect data in **Time series** and **Table** views (if available). Record fields, labels, series count, time range, unit, point interval, and null status.
3. Choose **Time series** to compare traffic over time across services. Create a separate **Stat** for `checkout`, explicitly setting `Last (not null)` or using a fitting Instant query.
4. Run:

   ~~~promql
   sum(rate(http_requests_total{service="checkout",env="staging",status=~"5.."}[5m]))
   /
   sum(rate(http_requests_total{service="checkout",env="staging"}[5m]))
   ~~~

5. Read raw values and configure the corresponding percent unit. Document behavior when the denominator has no traffic.

If your system lacks these metrics/labels, adapt queries to instrumentation **verified in Explore** and note actual metric/label names. Do not assume queries run verbatim in every lab.

### Part B — Logs

1. Run a LogQL query on real log lines, e.g.:

   ~~~logql
   {service="checkout",env="staging"} | json
   ~~~

2. Point out differences among timestamp, stream labels, JSON-parsed fields, and log message content.
3. Pick **Logs** when reading individual events. To observe error trends over time, write a query counting logs per interval and check count units; do not feed string log payloads directly to a Y-axis.

### Part C — Traces

1. In Explore/Tempo, search and open a checkout trace if data exists; inspect trace ID, span ID, parent–child links, and durations.
2. Explain why **trace view** fits locating slow steps and why a trace search table is insufficient to derive service-wide p95.
3. If logs contain trace IDs, verify actual values and navigate to the matching trace via configured links; if data is missing, state which instrumentation/pipeline prerequisites are needed.

### Completion checklist table

| Criterion | Evidence required |
|---|---|
| Reads result shape | Lists time, fields, labels, series/row counts, and numeric/string types |
| Picks panel matching question | Explains why Time series, Stat, Logs, Table, or Trace view was chosen |
| Understands aggregation | Distinguishes counter, rate, count, ratio, p95; sets Reduce properly |
| Handles missing values | Distinguishes No data, 0, null, and non-finite values |
| Sets accurate units | seconds/milliseconds, requests/s, percent 0–1 or 0–100 |
| Verifies transformations | Demonstrates data before and after transform remains valid |
| Drills into incidents | Preserves time range/service context into logs/traces when supported |

### Self-assessment questions

1. A frame has `Time` and two numeric fields `checkout`, `payment`. Which panel type suits viewing trends?
2. A query returns 20 JSON log lines. Can we conclude the service had exactly 20 failed requests? Why?
3. Stat displays `54` yet the latest Time series point is `41`. Which two checks help pinpoint the discrepancy?
4. Why should `null` not be replaced with `0` across every operational dashboard?
5. How should `0.025` be displayed as a percentage if the query returns a 0–1 ratio?
6. For the same counter metric, when is `rate()` needed instead of plotting the counter directly?
7. When joining two tables by `service`, what conditions prevent row multiplication and time mismatch?
8. A trace has a 600 ms payment span; can that be treated as payment's p95 latency? Why?

## 14. Reusable panel-selection workflow

When starting a new panel, follow this order:

1. **Write the question:** track a trend, read a current value, rank categories, or investigate an event?
2. **Pick source and test query:** Prometheus for metrics; Loki for logs; Tempo for traces, or another compatible source.
3. **Read real results:** frame count, fields, types, time, labels, rows, series, nulls, and query errors.
4. **Verify meaning:** counter/rate, count/ratio, average/percentile, seconds/milliseconds, label scope, and timing.
5. **Select visualization:** Time series, Stat, Table, Logs, Trace view, Bar chart... matching shape and question.
6. **Add only necessary transformations:** filter, reduce, convert types, or controlled joins; compare input vs. output.
7. **Test across multiple time ranges and services:** check whether the dashboard holds up when variables change, load rises, or data is absent.
8. **Attach investigation context:** document query/unit, data links, Explore drilldowns to logs/traces where fitting; enforce data access permissions.

**Final rule:** **read the data first, pick the panel second**. Grafana offers many visualizations, yet dashboard quality depends primarily on how well the designer understands the data, preserves accurate units and aggregation levels, separates missing data from real values, and maintains context when pivoting from metrics to logs and traces.
