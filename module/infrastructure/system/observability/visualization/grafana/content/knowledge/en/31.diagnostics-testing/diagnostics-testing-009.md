# Testing Normal, Error, Sparse Data, and No-Data States

## 1. A Dashboard Can Look "Green" While Telemetry Is Lost

During an on-call shift, a Grafana dashboard monitoring Checkout shows:

- A green HTTP 5xx panel displaying `0`;
- A latency panel with no plotted line;
- A Logs panel showing `No data`;
- A Trace search panel returning an empty table;
- Another panel reporting `Query failed: context deadline exceeded`.

An on-call responder might assume the service is healthy because no errors appear. In reality, the datasource may have lost connectivity, metrics may not be scraped, logs may not be ingested, traces may be dropped by sampling, or the query may select the wrong time range.

These states are **not equivalent**:

- **Normal:** valid data is present, within scope, and matches expectations;
- **Zero:** query returns a meaningful numeric `0`;
- **Sparse data:** some measurements exist with gaps between them;
- **No data:** query succeeds yet returns no series, rows, logs, or traces;
- **Null / missing sample:** a field or point lacks a value at a specific position;
- **Query error:** query execution or evaluation failed;
- **Stale data:** results exist, yet timestamps/sample age fail freshness requirements;
- **Not tested:** no evidence exists yet to draw conclusions.

This lesson belongs to the **Diagnostics and Testing** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. Grafana is used to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; learners use Explore, panels, variables, transformations, cross-signal correlation, permissions, and provisioning to analyze incidents. The goal is to design and test dashboards across **normal, error, sparse, and no-data states**, reproduce each state safely, classify root causes, and verify outcomes from the operator's perspective.

> **Principle:** A panel is considered normal only when data is present, timely, from the right source, scoped to the right service/tenant, semantically accurate, and sufficiently fresh. **No data does not mean no errors.**

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Distinguish zero, empty results, null, sparse series, stale data, and query errors.
2. Build test matrices covering each state across each datasource.
3. Use Grafana TestData or synthetic telemetry to simulate scenarios without breaking production.
4. Use Query Inspector / Panel Inspector and Explore to inspect requests, responses, data frames, timestamps, and errors.
5. Inspect PromQL to detect absent series, unscraped metrics, or wrong filters.
6. Diagnose Loki empty results by stream labels, time range, retention, and ingestion pipelines.
7. Diagnose missing Tempo traces caused by trace ID, sampling, retention, time range, or ingestion.
8. Test the impact of variables, dashboard time ranges, transformations, and field options on displayed states.
9. Design visualizations that never conceal gaps, stale data, or source errors.
10. Distinguish panel states from Grafana Alerting states.
11. Record test evidence and verify results under the target recipient role.
12. Build regression checklists for changes to queries, datasources, labels, retention, and instrumentation.

## 2. State Model: Data Availability and Errors Are Two Separate Axes

### 2.1. State Classification Table

| State | Did Query Execute Successfully? | Result | Meaning |
|---|---|---|---|
| **Normal / has data** | Yes | Expected points/rows/logs/traces present | System can be evaluated via this metric |
| **Zero** | Yes | One or more numeric values equal 0 | Measured quantity is 0, not empty |
| **Sparse** | Yes | Intermittent points separated by gaps | Discontinuous or event-driven telemetry |
| **No data / empty** | Yes | Zero datapoints/series/rows | Insufficient evidence regarding system health |
| **Null / missing field** | Yes | A field or position lacks a value | Missing data or transformation gap |
| **Stale** | Yes | Results returned, yet too old | Data is not fresh enough for decisions |
| **Error** | No | Syntax error, timeout, 401/403/5xx, or plugin error | No valid result obtained |
| **Not tested** | Undetermined | Not yet tested | Must never be marked PASS or Normal |

### 2.2. First Decision Flowchart

```mermaid
flowchart TD
    A[Run query]
    B{Did query execute cleanly?}
    C[Error: auth, network, syntax, timeout]
    D{Results returned?}
    E[No data: time, labels, ingestion, retention]
    F{Timestamps/samples fresh enough?}
    G[Stale: check freshness and pipeline]
    H{Significant gaps present?}
    I[Sparse: check emission cadence and scraping]
    J{Value equals 0?}
    K[Zero: check meaning and denominator]
    L[Normal: compare against expected range]
    A --> B
    B -->|No| C
    B -->|Yes| D
    D -->|No| E
    D -->|Yes| F
    F -->|No| G
    F -->|Yes| H
    H -->|Yes| I
    H -->|No| J
    J -->|Yes| K
    J -->|No| L
```

This is a practical classification sequence; not every panel carries metadata to detect all states automatically. Dashboard authors must define **stale thresholds, gap tolerances, and expected ranges** per data type.

### 2.3. Two Parallel Axes to Verify

**Axis A — Measurement Validity:**

- Does the query use the right metric, labels, and aggregation?
- Are unit, population, and time range accurate?
- Is a valid denominator present?
- Was anything transformed into zero/null/empty unintentionally?

**Axis B — Telemetry Pipeline Health:**

- Is the application emitting metrics/logs/traces?
- Is the collector/agent scraping or receiving?
- Is the exporter/Alloy/OpenTelemetry Collector reporting errors?
- Is the backend ingesting and storing data?
- Can Grafana connect and query with sufficient permissions?

For example: an error ratio query returns `0%` while the scrape target lost connectivity. That is not healthy; it is **unverified due to missing updates**. Dashboards need freshness/telemetry-health panels to surface this state.

## 3. Building a Controlled Test Suite

### 3.1. Select Environment and Identities

Tests should run on:

- Staging/lab Grafana or an authorized test folder;
- Dedicated test datasources or deletable synthetic data;
- Viewer/Editor test identities matching real consumers;
- Defined time ranges and timezones;
- Recorded dashboard UIDs and variable selections;
- Backends where ingestion and query status can be observed.

Never intentionally disconnect production Prometheus, Loki, or Tempo or halt ingestion just to capture screenshots. Never delete real metrics/logs/traces or query unauthorized tenants.

### 3.2. Using the Grafana TestData Datasource

Grafana includes a built-in **TestData datasource** to generate test data without external telemetry backends. Useful scenarios include:

| Scenario | Used to Test |
|---|---|
| **Random Walk** | Normal continuously varying time series |
| **No Data Points** | Query succeeds yet returns empty |
| **Datapoints Outside Range** | Points exist, yet fall outside dashboard time range |
| **CSV Content / CSV Metric Values** | Deterministic datasets testing zero, null, and multi-series |
| **Annotations** | Event markers overlaid on time series |
| **Logs** (if supported by scenario/version) | Log line and timestamp presentation |
| **Error scenario** (if present in version) | Panel/query error states |

Exact scenario names and inputs vary across Grafana versions. Open the query editor, pick available scenarios, and read their descriptions rather than assuming every version exposes identical options.

### 3.3. Synthetic Datasets Should Have Known Values

Simple CSV dataset for panel testing:

```csv
time,value
2026-12-08T09:00:00Z,0
2026-12-08T09:01:00Z,2
2026-12-08T09:02:00Z,0
2026-12-08T09:10:00Z,5
```

This dataset provides:

- Real zero values at `09:00` and `09:02`;
- A `2` at `09:01`;
- A gap from `09:02` to `09:10`;
- A `5` at `09:10`.

Use it to inspect line connections, null handling, tooltips, data point markers, and gap rendering. Timestamps here are illustrative lab values; substitute current test timestamps when running.

### 3.4. Define Expected Results Before Running

| Test ID | Scenario | Expected Result | Pass Criteria |
|---|---|---|---|
| T-N01 | Random Walk | Series and datapoints present | Right time range, renders cleanly |
| T-Z01 | CSV with value 0 | Displays `0` | Zero not converted to No data |
| T-S01 | CSV with gap | Gap clearly rendered | Not connected misleadingly |
| T-E01 | No Data Points | Zero datapoints returned | Renders No data/empty per design |
| T-R01 | Datapoints Outside Range | Query empty in current range | Diagnoses range, does not claim service down |
| T-Q01 | Invalid query syntax | Recognizable Error | Not rendered as zero/healthy |
| T-D01 | Unreachable lab datasource | Connection error / timeout | Error clearly separated from empty result |
| T-F01 | Outdated sample timestamp | Stale per freshness budget | Displays stale warning |

### 3.5. Record Context for Every Test

Each run should capture:

- Grafana version and edition;
- Dashboard UID, panel ID, and datasource UID;
- Query and selected variables;
- Time range and timezone;
- Scenario or test dataset;
- User role;
- Expected vs. observed results;
- Query Inspector stats/errors;
- Timestamp and tester name.

Never save tokens, cookies, passwords, or raw customer data in test evidence. Mask sensitive values in screenshots.

## 4. Inspecting Panels and Query Inspector

### 4.1. Do Not Start by Swapping Visualizations

When a panel renders wrongly or empty, check in order:

1. Does the panel target the right datasource?
2. Did the query execute and return a response?
3. Did the query use the right time range, step/interval, and variables?
4. Does the raw response contain data or empty frames?
5. Did transformations drop or alter the data?
6. Do field config, units, thresholds, or value mappings obscure results?
7. Does the visualization support the returned data frame shape?

A panel can appear blank because the query returned empty, a transformation filtered out all rows, or the visualization cannot interpret the data frame. Each requires a different fix.

### 4.2. Query Inspector in Panels and Explore

Query Inspector exposes requests, responses, and query stats:

- **Stats:** query duration, processing time, data/row/series counts;
- **Query:** raw request/response and dispatch timestamp;
- **JSON:** result JSON and data frame structure;
- **Data:** raw tabular data, inspectable/downloadable where permitted;
- **Error:** appears when queries error.

Tabs vary slightly across contexts and versions. Query Inspector does not bypass access control: you can only inspect/export data permitted to your role.

### 4.3. Inspector Workflow

1. Open the dashboard and select the target panel.
2. Open Edit or Inspect menu depending on version.
3. Re-run the query under recorded conditions.
4. Open Query Inspector.
5. Read Stats for timing, rows, and data volume.
6. Read Query for request and response.
7. Read JSON/Data to confirm whether raw response holds data.
8. Read Error if present.
9. Compare raw results against post-transformation and visual display.

### 4.4. Raw Response vs. Rendered Panel

| Raw Query Result | Post-Transformation | Panel Display | Diagnostic Direction |
|---|---|---|---|
| Rows present | Rows survive | Data visible | Check semantics and units |
| Rows present | 0 rows | No data | Transformation/filter dropped everything |
| Series present | Series present | Blank | Field mapping, axes, time field, panel config |
| Empty | Empty | No data | Query, time range, datasource, labels |
| Error | No valid frame | Error | Syntax, auth, network, timeout, backend |
| Old points present | Old points present | Line plotted | Evaluate freshness and staleness |

### 4.5. Successful Empty Response Differs from Query Error

An **empty response** can be a valid outcome when no data matches the query. An **error response** indicates query execution failed. Never map Errors to `0` via value mappings or transformations; that converts observability failures into fake healthy states.

## 5. Testing Normal State

### 5.1. Normal Requires an Expected Range

Never declare a state "normal" simply because a panel draws a line or shows green numbers. Each critical panel should document:

- What question the metric/log/trace answers;
- Target service, environment, tenant, and population;
- Unit and formula;
- Expected range or SLO;
- Time range and sample freshness;
- Scrape/ingestion cadence;
- Expected behavior during zero traffic.

For example, a `0%` error ratio is meaningful only when traffic exists and numerator/denominator evaluate accurately. Without traffic, ratio may be undefined / No data rather than automatically `0%`.

### 5.2. Checking Normal State for Metrics

Example request rate query:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
```

Verify:

1. Is `http_requests_total` truly a counter?
2. Do `service`/`environment` labels exist with matching values?
3. Does the query window contain enough samples for `rate()`?
4. Are series emitted by all expected instances?
5. Are output values genuinely requests/second?
6. Does total traffic align with independent sources?
7. Does switching the service variable update the panel cleanly?

### 5.3. Checking Normal State for Logs

Example LogQL:

```logql
{service_name="checkout", environment="production"}
```

Expectations:

- Matching streams exist;
- Timestamps fall within the time range;
- Log lines parse and render accurately;
- Volume histogram and log rows align sensibly;
- Filtering by severity or Trace ID works where fields exist;
- Data links preserve service, time, and trace context.

### 5.4. Checking Normal State for Traces

For Tempo, pick a known test trace ID:

```text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
```

This is an illustrative W3C Trace Context trace ID; use it only when ingested into your test backend. Expectations:

- Trace is found within expected time range and tenant;
- Full Trace ID matches;
- Root span and child spans form an accurate tree;
- Service/resource/span attributes appear;
- Durations and timestamps are reasonable;
- Links from logs/exemplars open the trace directly.

### 5.5. Checking Normal State with Independent Cross-Checks

Never validate a panel solely against its own query. Cross-check with an independent source:

- Prometheus expression browser or API within permitted scope;
- LogCLI or Loki test query;
- Verified trace ID fixture;
- Service health endpoint or test transaction;
- Known deployment events/annotations.

If two sources use different definitions, document the difference before comparing numbers.

## 6. Testing Zero (`0`) and No-Data States

### 6.1. Zero Is a Real Value

| Result | Meaning |
|---|---|
| `http_5xx_total = 0` | Series exists and counter value is 0 |
| Error ratio = `0%` with request denominator > 0 | Requests were observed with zero errors in that population |
| Query returns empty vector | No matching series exist |
| Panel has null field | Field exists, yet lacks a value at that spot |
| Query times out | Execution failed; no valid result |

These states are not interchangeable.

### 6.2. PromQL: Absent Series Differ from Zero-Valued Series

Prometheus `absent()` returns a 1-element vector with value 1 if the input vector has zero elements, or an empty vector if any element exists. `absent_over_time()` applies the same check across a range vector over a window.

Example detecting an absent metric:

```promql
absent(up{job="checkout"})
```

If `up{job="checkout"}` has no series, output can be a single sample of `1`. If the series exists with value `0`, `absent()` returns an empty vector because the series is present.

Example detecting a persistently absent metric:

```promql
absent_over_time(
  http_requests_total{
    service="checkout",
    environment="production"
  }[10m]
)
```

This detects when a series had zero samples over a 10-minute window. Use specific labels and watch cardinality; never run `absent()` on overly broad selectors to infer an entire service stopped.

### 6.3. Do Not Blindly Add `or vector(0)` Everywhere

Example:

```promql
sum(rate(http_requests_total{status_code=~"5.."}[5m]))
or vector(0)
```

This helps show zero when no error series exist yet, but it can also conceal a **complete telemetry outage**. If the total request metric vanishes as well, displaying zero errors does not prove system health.

A sounder design monitors in parallel:

- Error count/ratio;
- Total request volume;
- `up`/scrape health or telemetry heartbeat;
- Sample freshness;
- Query status.

Display `0%` only when both denominator and telemetry health are reliable.

### 6.4. Testing Zero and Empty Independently

| Test | Input | Expected |
|---|---|---|
| Z01 | Counter series exists with value 0 | Displays `0` |
| Z02 | Error counter exists with rate = 0 | Displays `0` errors/s |
| Z03 | Error series absent while total requests exist | May display `0` errors per policy |
| N01 | Total requests metric absent | No data / telemetry warning |
| N02 | Selector matches no labels | Empty result, not zero |
| E01 | Syntax error in query | Error |

### 6.5. Units and Value Mappings

Never use value mappings to turn `null`, `No data`, `N/A`, or errors into `0`, `OK`, or `Healthy`. Value mappings only format/label real values; they do not fix broken queries. For zero values:

- Ensure units are accurate;
- Base thresholds on SLIs/SLOs;
- Ensure tooltips show sample values and timestamps;
- Document population/denominator in panel descriptions where needed.

## 7. Testing Sparse Data

### 7.1. What Is Sparse Data?

Sparse data contains intermittent points without continuous coverage. Common scenarios:

- Metrics emitted only when events occur;
- Hourly batch jobs;
- Logs written only on errors;
- Sampled traces;
- Long scrape intervals;
- Temporary collector disconnects;
- New labels appearing only after a deployment.

Sparse data is not automatically an error. Know the **expected emission cadence** and **maximum acceptable gap**.

### 7.2. Connecting Lines Can Mislead

Grafana time series can draw connecting lines across gaps depending on null handling settings. For event-based metrics, interpolated lines mislead viewers into thinking measurements were continuous across the gap.

Inspect:

- Null value mode: connected, null, or null as zero depending on visualization/version;
- Point visibility;
- Tooltips and timestamps;
- Min interval / step;
- Dashboard range;
- Scrape/ingestion interval.

When gaps must stay visible, configure null handling explicitly and test with synthetic data containing clear gaps.

### 7.3. Deliberate Gap Testing

Using the CSV dataset from Section 3:

1. Open the panel over a range covering `09:00–09:10`;
2. Confirm both zero points render as zero;
3. Confirm the `09:02–09:10` gap is not filled as zero;
4. Toggle null modes and observe the visual differences;
5. Enable point markers to identify where actual samples reside;
6. Confirm tooltips do not fabricate intermediate samples;
7. Document the chosen mode and rationale.

### 7.4. Sparse Data in Prometheus

Prometheus instant vector selectors return series only if the latest sample falls within the lookback period. When samples grow too old, series vanish from instant queries—this differs from value `0`.

In range queries, outputs depend on step and sample spacing. Check:

- Scrape interval;
- Staleness markers and lookback behavior;
- Missing scrape targets;
- Whether `rate()` windows span enough samples;
- Min step / Max data points;
- Query time range.

Never fix lost scrape pipeline data by extending lookback or appending `or vector(0)`.

### 7.5. Event-Based Metrics and Counters

Metrics incremented only on events may emit no new samples during idle windows. Distinguish:

- "No events occurred" (normal business idle state);
- "Exporter stopped sending samples" (telemetry failure);
- "Series went stale" (freshness issue);
- "Query selector mismatched" (filter/label bug).

Add a dedicated heartbeat or scrape health metric to verify the source remains alive.

## 8. Testing Query Errors

### 8.1. Common Error Categories

| Category | Example | Symptom |
|---|---|---|
| Syntax | Invalid PromQL/LogQL/TraceQL | Parse error / 400 |
| Datasource unavailable | Backend down, connection refused | Timeout / connection refused |
| Authentication | Expired credentials | 401 |
| Authorization | Missing query/tenant permissions | 403 / access denied |
| Query limits | Too many series/bytes/concurrent queries | 429 / limit exceeded |
| Query timeout | Overly wide range / expensive query | Deadline exceeded / timeout |
| Plugin / data frame | Plugin crash or invalid response schema | Panel error / invalid data |
| Transformations | Bad Join/Reduce/field reference | Fails to render or wrong values |
| TLS / DNS | Certificate/hostname/DNS failure | TLS handshake / x509 / resolve error |

### 8.2. Separating Query Errors from Visualization Errors

If raw query responses return data yet the panel fails to render:

1. Check Data/JSON in Query Inspector;
2. Verify the data frame holds valid time and value fields;
3. Check transformations;
4. Check field overrides, units, and thresholds;
5. Confirm the panel type supports the returned data shape;
6. Cross-check temporarily with a Table visualization in a lab copy.

If raw responses are empty, switching visualizations will not create data.

### 8.3. Start Simple, Then Add Complexity

For Loki:

```logql
{service_name="checkout"}
```

Once streams appear, add a line filter:

```logql
{service_name="checkout"} |= "timeout"
```

Only then add parsers and field filters:

```logql
{service_name="checkout"} |= "timeout" | json | level="error"
```

If the initial stream selector is empty, do not stack parsers yet; verify labels, time range, and ingestion first.

### 8.4. Controlled Error Testing

In TestData or a lab:

- Use an invalid query syntax to confirm panel Error rendering;
- Use a non-existent test datasource or unreachable test URL if environment permits;
- Use a test role lacking query permissions to confirm 403 handling;
- Trigger a safe lab limit/timeout using controlled bounds;
- Never shut down production backends or overload live systems.

### 8.5. Errors Must Never Be Masked as Normal

Never:

- Map errors to `0`;
- Supply fallback series turning panels green when datasources fail;
- Use `Keep last value` without showing timestamps/freshness;
- Delete failing error panels that on-call needs;
- Apply green thresholds to empty results;
- Suppress `Error` states in Alerting merely to reduce notifications.

## 9. Testing No Data in Prometheus

### 9.1. Causes to Separate

| Cause | How to Check |
|---|---|
| Time range lacks samples | Widen range in a controlled manner |
| Wrong/renamed metric name | Browse metric names or run simpler query |
| Overly strict label filter | Drop matchers one by one to find the culprit |
| Empty or mis-interpolated variable | Query Inspector → Query |
| Scrape target down | `up` and target health |
| Stale series / no recent samples | Sample timestamp and scrape interval |
| Metric never emitted yet | Instrumentation / service code |
| Wrong datasource / tenant | UID, endpoint, org/tenant |
| Aggregation drops series | Test sub-expressions separately |

### 9.2. Scrape Target Check Example

```promql
up{job="checkout"}
```

Results:

- `1`: target scraped cleanly at the latest sample;
- `0`: target exists, yet scraping failed;
- Empty: no matching series; target/job may not be discovered, labels differ, or samples went stale.

Never declare a service healthy from `up=1` alone: it confirms only that scraping succeeded, not that application logic or SLIs are healthy.

### 9.3. Checking Absent Metrics

```promql
absent(http_requests_total{service="checkout"})
```

If this returns a vector with value `1`, the selector matches zero series. Check further:

- Was the metric renamed or versioned?
- Does the service have traffic and instrumentation?
- Did the label change from `service` to `service_name`?
- Is the metric initialized only after the first request?
- Are scrape targets and exporters still running?

## 10. Testing No Data and Empty Results in Loki

### 10.1. Common Causes

A LogQL query can succeed yet return empty because:

- Stream selector matches no labels;
- Time range contains no logs;
- Logs expired past retention;
- Log ingestion stopped or lagged;
- Label schema changed;
- Query filters dropped all matching lines;
- Tenant header or scope is wrong.

### 10.2. Start from the Stream Selector

Simple query:

```logql
{service_name="checkout"}
```

If data appears, add a filter:

```logql
{service_name="checkout"} |= "error"
```

Only then add a parser:

```logql
{service_name="checkout"} |= "error" | json | level="error"
```

If the base selector is already empty, inspect stream labels via label browser or series/labels queries supported by the datasource.

### 10.3. Check Ingestion

Useful Loki metrics include:

- `loki_discarded_samples_total` – count of discarded log samples by reason;
- `loki_discarded_bytes_total` – volume of discarded bytes by reason.

Inspect the `reason` label to catch rate limits, validation errors, or discard causes. If older logs are rejected, check timestamps, clock skew, and old-sample age limits.

### 10.4. Separating No Data from 400 / 429 / 500

| Response | Interpretation |
|---|---|
| HTTP 200, empty results | Valid query, zero matching log lines |
| HTTP 400 | Invalid LogQL syntax, API mode, or missing required labels |
| HTTP 401 / 403 | Auth, tenant, or permission issue |
| HTTP 429 | Query/ingestion limit or rate limit exceeded |
| HTTP 5xx | Backend, query, storage, or internal error |
| Timeout | Heavy query, slow backend, or network issue |

Exact HTTP codes depend on the error and responding tier; read response bodies and logs rather than relying on status codes alone.

## 11. Testing No Data and Missing Traces in Tempo

### 11.1. Why Can a Trace Not Be Found?

A missing Trace ID does not automatically prove Tempo is broken. Causes include:

- Wrong or truncated Trace ID;
- Trace dropped by head/tail sampling;
- Collector/exporter failed to ingest trace;
- Trace expired past retention;
- Time range in TraceID lookup too narrow;
- Wrong tenant or datasource;
- Non-existent attribute name/value in TraceQL;
- Trace search capped by query parameters or backend capacity.

### 11.2. Diagnostic Workflow

1. Confirm Trace ID is complete and properly formatted.
2. Widen the time range within retention bounds.
3. Confirm the right Tempo datasource and tenant.
4. Run a broad query to verify recent traces are ingesting:

```traceql
{ } | count() > 0
```

5. If traces exist yet the specific ID is missing, check sampling and ingestion pipelines.
6. Check attributes and scope in TraceQL; attribute names are case-sensitive.
7. Confirm links from Loki/Prometheus pass the exact Trace ID and time context.

### 11.3. No Error Spans Does Not Mean No System Errors

Sampling policies retain or drop traces selectively. An empty trace search does not represent the entire request population. Combine:

- Metrics error rates and latency;
- Logs carrying Trace IDs;
- Sampling configuration;
- Collector/exporter health;
- Tempo ingestion/search metrics.

### 11.4. Trace View vs. Trace Search Are Two Distinct Tests

| Check Type | What to Verify |
|---|---|
| Trace ID lookup | Is the Trace ID stored and retrievable? |
| Search query | Do TraceQL attributes and filters match? |
| Waterfall view | Are span trees, timestamps, and durations accurate? |
| Data link | Does clicking from logs/exemplars open the exact trace? |
| Retention | Is the trace still within storage retention? |
| Sampling | Is there a valid policy reason why a trace is absent? |

## 12. Freshness, Stale Data, and Time Range

### 12.1. No Data Is Not Stale Data

- **No data:** zero results returned;
- **Stale:** results exist, yet are too old;
- **Sparse:** some fresh points interspersed with gaps;
- **Error:** failed to fetch valid results.

A panel showing the last value from 30 minutes ago is not empty, yet it is far too stale for an incident dashboard refreshing every 30 seconds.

### 12.2. Tracking Sample Age

When the source provides timestamps, calculate data age:

\[
\text{Sample age} = \text{now} - \text{last timestamp}
\]

Set freshness budgets per panel type. Examples:

| Panel | Illustrative Freshness Budget | When Exceeded |
|---|---|---|
| Incident error rate | 30 seconds | Stale / check scraping |
| Request rate | 60 seconds | Stale data warning |
| Capacity trend | 5 minutes | Acceptable depending on workload |
| Deployment history | Per event cadence | Check event source |
| Trace search | Per ingestion/retention | Do not infer from empty traces |

These numbers are lab examples; production budgets must reflect real scrape/ingestion delays and SLOs.

### 12.3. Inspecting Dashboard Time Range

Grafana supports both dashboard-wide time ranges and panel-specific time overrides. Check:

- Are `from`/`to` accurate?
- Does browser/dashboard timezone skew interpretation?
- Does the panel define its own time range override or time shift?
- Do queries use built-in `__from`, `__to` variables in the right format?
- Does the relative time range cover when the event occurred?
- Do logs/traces suffer from ingestion lag or clock skew?

### 12.4. Time Range Changes Can Empty Variables

Variable queries may refresh on dashboard load or time range change. If a variable depends on time, a new range may return an empty option list, causing dependent panels to go empty. Check Preview values and variable queries before concluding the datasource has no data.

## 13. Testing Variables and Transformations

### 13.1. Variables

For variables such as `service`, `environment`, `cluster`, and `namespace`:

1. Verify default values;
2. Preview values and inspect returned options;
3. Select a single value;
4. Select multiple values;
5. Select `All`;
6. Change the time range;
7. Check dependent/chained variables;
8. Open Query Inspector to confirm variable interpolation.

Empty variables can break query selectors or generate invalid queries. Never use hardcoded defaults to mask a failing variable query.

### 13.2. Transformations

| Transformation | Error Cases to Test |
|---|---|
| Reduce | Last/Mean/Max hiding gaps or picking wrong timestamp |
| Filter data by values | Filtering out every row |
| Join by field | Missing keys or key mismatches |
| Merge series/tables | Merging series with differing labels |
| Organize fields | Hiding critical fields |
| Group by | Aggregation dropping service/tenant dimensions |
| Add field from calculation | Division by 0/null creating NaN/empty |

Compare data frames before and after transformations. If raw responses contain data yet panels stay empty, locate the first transformation dropping rows or fields.

### 13.3. Field Options and Visualization

Test:

- Units and decimals;
- Min/Max;
- Thresholds;
- Value mappings;
- Null value mode;
- No value text;
- Tooltips and legends;
- Axes and scales;
- Field overrides.

Ensure Error, No data, and Stale states are never rendered to look Healthy.

## 14. Testing Grafana Alerting: Normal, No Data, and Error

### 14.1. Alert States Differ from Panel States

Grafana Alerting evaluates states such as:

| Alert State | Meaning |
|---|---|
| Normal | No Alerting, Pending, No data, or Error condition active |
| Pending | Condition met, pending period not yet elapsed |
| Alerting | Condition persisted past pending period |
| Recovering | Condition cleared, still within keep-firing period |
| No Data | Query executed cleanly yet returned zero datapoints or all null values |
| Error | Query or evaluation errored or timed out |

Dedicated No Data / Error state handling applies to **Grafana-managed alert rules**. External alerting systems may follow different semantics.

### 14.2. No Data and Error Are Two Separate Cases

- **No Data:** query executed successfully with zero datapoints;
- **Error:** query failed to execute, timed out, or failed evaluation.

Grafana-managed alert rules can configure how No Data and Error map: emit dedicated states, route to Alerting, route to Normal, or keep last state. Never choose Keep last state without supplementary checks for prolonged telemetry loss.

### 14.3. Testing Pending Periods and Recovery

For each alert rule:

1. Start with normal baseline data;
2. Trigger a controlled threshold breach;
3. Verify Pending state and transition to Alerting;
4. Restore normal values;
5. Verify Recovering / keep-firing if configured;
6. Trigger a No Data scenario;
7. Trigger an Error scenario in the lab;
8. Verify notifications and alert labels.

Never break production solely to test alert lifecycles.

### 14.4. Dashboards Do Not Replace Alerting

Dashboards run only when opened or refreshed by a user. Alert rules evaluate on independent schedules. A panel showing No data does not fire notifications unless an alert rule is configured appropriately.

## 15. End-to-End Test Matrix for Metrics, Logs, and Traces

### 15.1. State Matrix

| State | Prometheus | Loki | Tempo | Dashboard Expectation |
|---|---|---|---|---|
| Normal | Fresh series, valid query | Logs present | Valid Trace ID | Displays data accurately |
| Zero | Meaningful numeric 0 | Business-valid zero matching lines | Traces may be absent due to sampling | Never confuse zero with empty |
| Sparse | Event-based / gapped series | Event-driven logs | Sampled traces | Renders gaps/freshness accurately |
| No data | Selector matches no series | Empty stream/query | Trace not found | Shows No data with diagnostic cues |
| Error | Timeout/syntax/auth | 400/429/5xx/auth | Query/connection error | Shows Error, never Healthy |
| Stale | Outdated samples | Old logs or ingest lag | Trace outside expected window | Shows freshness warning |

### 15.2. Cross-Signal Investigation Flow

```mermaid
flowchart LR
    A[Prometheus metrics]
    B[Grafana panel]
    C[Loki logs]
    D[Tempo trace]
    E[Root cause / runbook]
    A --> B --> C --> D --> E
    B -->|No data/error| F[Query Inspector]
    C -->|Empty/error| F
    D -->|Trace missing| F
```

Test every link under the recipient's role. If one source lacks data, document whether it is expected sampling/retention or a telemetry outage.

### 15.3. Positive and Negative Tests

**Positive tests:**

- Metrics query returns data for expected service/environment;
- Logs link returns matching streams and time range;
- Trace link opens exact Trace ID;
- Viewer can access the dashboard and authorized sources;
- Variable filters operate cleanly.

**Negative tests:**

- Invalid query syntax displays Error;
- Unreachable test datasource displays error;
- Unauthorized Viewer receives access denied;
- Out-of-scope selectors return no data;
- Empty time ranges are recognized as empty;
- No data never maps to healthy zero.

Run negative tests only against approved test identities and datasets.

## 16. Ordered Diagnostic Workflow

### 16.1. Start from Observation, Do Not Edit Immediately

1. Record panel UID/ID, datasource, query, and variables.
2. Record time range, timezone, and when the user observed the issue.
3. Classify output as zero, empty, sparse, stale, or error.
4. Open Query Inspector to inspect request, response, and stats.
5. Check datasource Save & Test and query permissions.
6. Run the simplest possible query in Explore.
7. Check telemetry pipeline and backend health.
8. Check transformations and field config.
9. Retest under a real user role.
10. Edit only the identified failing layer and run regression tests.

### 16.2. General Decision Tree

```mermaid
flowchart TD
    A[Panel has an issue]
    B{Error response present?}
    C[Check auth/network/syntax/limits]
    D{Raw response has rows/series?}
    E[Check query, time range, labels, tenant]
    F{Raw data accurate, panel wrong?}
    G[Check transformations, fields, visualization]
    H{Data fresh enough?}
    I[Check ingestion/scrape/staleness]
    J[Compare SLI against expected range]
    A --> B
    B -->|Yes| C
    B -->|No| D
    D -->|No| E
    D -->|Yes| F
    F -->|Yes| G
    F -->|No| H
    H -->|No| I
    H -->|Yes| J
```

### 16.3. Test Record Template

```text
Test ID:
Dashboard UID / Panel ID:
Grafana version:
Datasource UID / backend version:
User role:
Query:
Variables:
Time range / timezone:
Expected state:
Observed state:
Query Inspector evidence:
Backend / ingestion evidence:
Root cause:
Fix / owner:
Regression cases:
Final result: PASS / FAIL / BLOCKED / NOT TESTED
```

## 17. Symptom-Based Troubleshooting

| Symptom | Common Causes | First Step |
|---|---|---|
| Panel No data | Time range, selector, labels, retention | Query Inspector + minimal query |
| Panel Error | Syntax, auth, timeout, network, plugin | Error tab and datasource test |
| Unexpected panel zero | True 0 counter, empty mapped to zero, zero denominator | Inspect raw response and denominator |
| Line bridges across gap | Null mode, step, sparse samples | Enable point markers; inspect raw timestamps |
| Stale unchanging value | Stale scrape, ingestion lag, cache | Check sample age and pipeline health |
| Empty variable dropdown | Variable query, time refresh, permissions | Preview values and Query Inspector |
| Loki query empty | Labels, time, retention, ingestion | Minimal selector and label browser |
| Loki 400 | LogQL syntax or missing required matchers | Simplify query |
| Loki 429 | Rate or query limits | Check query range, volume, limits |
| Missing Tempo trace | ID, sampling, retention, ingestion | Check Trace ID + widen range + recent trace query |
| Tempo TraceQL empty | Attribute/scope/case-sensitive value | Search builder / attribute inspection |
| Viewer sees No data, Admin sees data | Permissions, tenant, identity | Check datasource grants and backend scope |
| Slow query | Wide range, high cardinality, excessive rows/series | Stats, shrink range, aggregate |
| Dashboard has data, SLI wrong | Wrong query semantics, units, aggregation | Compare against SLI definition |

## 18. Dashboard Acceptance Checklist for Clear States

### 18.1. Data States

- [ ] Normal state has data and defined expected ranges.
- [ ] Zero is tested separately from empty results.
- [ ] Sparse data renders gaps and null handling accurately.
- [ ] No data simulated with TestData or test datasets.
- [ ] Errors simulated safely.
- [ ] Stale data exposes a freshness indicator.
- [ ] No data, Error, and null are never mapped to Healthy.

### 18.2. Datasources and Queries

- [ ] Datasource UID, endpoint, and tenant are accurate.
- [ ] Query syntax and semantics verified.
- [ ] Query Inspector request/response verified.
- [ ] Single/Multi/All variables and dependent refreshes work cleanly.
- [ ] Transformations do not unintentionally filter out rows or fields.
- [ ] Time range, timezone, step, and min interval are appropriate.
- [ ] Backend ingestion, scraping, and retention checked where needed.

### 18.3. Correlation and Permissions

- [ ] Metrics → Logs → Traces links operate cleanly.
- [ ] Viewers / on-call responders access permitted sources and tenants.
- [ ] Negative scope tests verified in a test environment.
- [ ] Explore/Inspect/export permissions align with policy.
- [ ] Raw data evidence redacted.

### 18.4. Alerting and Operations

- [ ] Alert Normal, Pending, Alerting, and Recovering states tested.
- [ ] No Data and Error alert behaviors explicitly defined.
- [ ] Telemetry pipeline outage detection is in place.
- [ ] Dashboard description explains how to interpret No data, zero, and stale states.
- [ ] Owner and runbooks exist for datasource/ingestion failures.

## 19. Lab: Testing Four States and Investigating an Empty Panel

### 19.1. Lab Scenario

You receive a Checkout dashboard containing:

- HTTP request rate and 5xx ratio from Prometheus;
- Recent logs from Loki;
- Trace lookups from Tempo;
- Variables `service` and `environment`;
- Data links connecting metrics, logs, and traces.

A user reports "the dashboard is blank." You do not yet know whether it reflects a normal idle state, missing data, or an error.

### Part A — Test Preparation

1. Create a test folder/dashboard or use the assigned lab dashboard.
2. Record Grafana version, UID, datasource UIDs, and user role.
3. Add the TestData datasource if permitted in the lab.
4. Select Random Walk, No Data Points, and Datapoints Outside Range.
5. Build a CSV with zero and a gap per Section 3.
6. Record expected results for every panel.

### Part B — Testing Normal and Zero

7. Use Random Walk to confirm panels render normal data.
8. Use the zero-containing CSV to confirm zero renders accurately.
9. Build a PromQL query returning `0%` 5xx ratio while denominator carries traffic.
10. Cross-check total requests to prove a valid population exists.
11. Record query, unit, threshold, and timestamp.

### Part C — Testing Sparse and No Data

12. Use the gapped CSV to test null handling modes.
13. Enable point markers to distinguish real samples from connecting lines.
14. Run the No Data Points scenario.
15. Run the Datapoints Outside Range scenario.
16. Shift dashboard time range to test data falling outside range bounds.
17. Confirm No data never maps to 0/Healthy.

### Part D — Testing Errors

18. Enter invalid query syntax in a test panel.
19. Confirm Error rendering differs from No data.
20. Test an unreachable test datasource if supported by the environment.
21. Test with an unauthorized test role to confirm access denied behavior.
22. Use Query Inspector to capture request/response/error details.

### Part E — Investigating Prometheus

23. Check `up{job="checkout"}`.
24. Check metric `http_requests_total`.
25. Use `absent()` to simulate missing series.
26. Remove label matchers one by one to find filtering conditions.
27. Compare sample age against the freshness budget.

### Part F — Investigating Loki

28. Run stream selector `{service_name="checkout"}`.
29. Add filter `|= "error"`.
30. Inspect label browser/series and tenant.
31. Check ingestion metric `loki_discarded_samples_total`.
32. Check retention and timestamps.
33. Use Query Inspector Stats to record bytes, chunks, and duration.

### Part G — Investigating Tempo

34. Look up a valid fixture Trace ID.
35. Widen the time range.
36. Run `{ } | count() > 0` in the test environment.
37. Check sampling and retention.
38. Test the link from log `trace_id` to Tempo.

### Part H — Regression and Reporting

39. Re-run under a Viewer identity.
40. Test Single/Multi/All variable selections.
41. Mark PASS / FAIL / BLOCKED / NOT TESTED.
42. Document root cause and layer-appropriate fix.
43. Build a regression checklist to prevent recurrence.
4. Present how the dashboard separates Normal, Zero, Sparse, No data, Error, and Stale states.

### 19.2. Deliverables

- State test matrix;
- Redacted screenshots/snapshots;
- Query Inspector evidence;
- Tested queries, variables, and time ranges;
- Root-cause report;
- Regression checklist;
- Recommendations for improving No data / stale / error panel visibility.

### 19.3. Grading Rubric

| Competency | Points | Criteria |
|---|---:|---|
| State differentiation | 20 | Zero/empty/null/sparse/stale/error |
| TestData / synthetic data | 10 | Safe reproduction, clear expectations |
| Query Inspector / Explore | 15 | Reads request, response, stats, errors |
| Prometheus diagnostics | 15 | `up`, selectors, `absent`, sample age |
| Loki diagnostics | 10 | Labels, time range, ingestion, retention |
| Tempo diagnostics | 10 | Trace ID, sampling, retention, TraceQL |
| Alerting states | 10 | Normal/No Data/Error/pending/recovery |
| Evidence and regression | 10 | Complete records, owner, role testing |
| **Total** | **100** | Passing score 80+ with zero critical false-healthy gaps |

## 20. Self-Check Questions

1. How does Zero differ from No data?
2. Is a successful query returning empty an Error?
3. How does Null differ from an empty vector?
4. How can a sparse series mislead viewers when Grafana connects lines?
5. Why must a `0%` error panel also check its denominator?
6. How do `absent()` and `absent_over_time()` differ?
7. Why can `or vector(0)` mask a telemetry outage?
8. What does `up=1` prove, and what does it not prove?
9. Why does empty `up` differ from `up=0`?
10. What causes a Loki query to return empty?
11. How do you distinguish an empty Loki result from HTTP 400/429/5xx?
12. What bugs does `loki_discarded_samples_total` help uncover?
13. Why might a valid Trace ID not be found in Tempo?
14. How do sampling and retention affect trace searches?
15. What do Query Inspector Stats, Query, JSON, Data, and Error tabs provide?
16. If raw data contains rows yet the panel is blank, what do you check next?
17. Why check transformations before changing visualizations?
18. How can a variable query refreshing on time range leave a panel empty?
19. How does Stale data differ from No data?
20. What factors determine a freshness budget?
21. How do Grafana Alerting No Data and Error differ?
22. Which alert rule types support dedicated No Data/Error states?
23. Why can Keep last state mask a prolonged datasource outage?
24. How do you safely simulate No data?
25. Why should you never disconnect production backends to test Error states?
26. Does a panel displaying No data automatically fire an alert?
27. Why test under a Viewer role rather than Admin alone?
28. When should you use TestData Random Walk vs. No Data Points?
29. Why test Datapoints Outside Range?
30. What evidence suffices to conclude a dashboard properly distinguishes all states?

**Answer hints:** (1) zero is a real measured value, No data means zero points; (2) no; (3) null is a missing value at a field/position, empty vector has no series; (4) creates false impression of continuous measurements; (5) zero traffic cannot evaluate a meaningful ratio; (6) instant vs. range; (7) absent metrics display as zero; (8) scrape target responded, does not prove application health; (9) empty means no series, 0 means series exists with failed scrape; (10) labels/time/retention/ingestion/tenant; (11) HTTP status and error responses; (12) discarded log counts by reason; (13) sampling, retention, ingestion, time range, tenant; (14) traces may be dropped or expired; (15) stats/request/response/data/error; (16) transformations, field config, visualization; (17) raw data may be filtered out downstream; (18) empty variable produces empty queries; (19) stale has outdated results; (20) scrape/ingest cadence and SLOs; (21) empty query vs. failed evaluation; (22) Grafana-managed; (23) old state keeps masking failures; (24) TestData; (25) avoid live outages; (26) no; (27) different permissions; (28) normal vs. empty; (29) time-range edge cases; (30) expected/observed, Inspector, timestamps, sources/roles, and regression checks.

## 21. Key Takeaways

**Testing normal, error, sparse, and no-data states** is fundamental to reliable operational dashboards. Always separate **zero, empty, null, sparse, stale, and error** before drawing conclusions about the underlying system. Query Inspector reveals requests, responses, data frames, timestamps, and errors; Explore isolates queries per datasource. For Prometheus, inspect series, labels, `up`, `absent()`, and sample freshness. For Loki, inspect stream selectors, time ranges, retention, and ingestion/discard metrics. For Tempo, inspect Trace IDs, sampling, retention, tenants, and time ranges.

Never use value mappings, transformations, or zero fallbacks to turn missing-data states into Healthy. Test safely with TestData or synthetic telemetry, define expected outcomes for each state, test Viewer access, and test alert lifecycles. A trustworthy dashboard tells on-call responders whether they are looking at **a normal measurement, a genuine zero, sparse data, stale data, missing data, or a query error**—and points toward the next diagnostic step.

## 22. Official References

Use the following official documentation to verify UI controls and semantics. Exact menus, features, and error messages vary by Grafana and backend version:

1. [Grafana – Troubleshoot queries](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/troubleshoot-queries/)
2. [Grafana – Query inspector in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/)
3. [Grafana – The panel inspect view](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/)
4. [Grafana – Troubleshoot general data source issues](https://grafana.com/docs/grafana/latest/datasources/troubleshooting/)
5. [Grafana – No Data and Error states](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/nodata-and-error-states/)
6. [Grafana – Troubleshoot dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/troubleshoot-dashboards/)
7. [Grafana Loki – Troubleshoot log queries](https://grafana.com/docs/loki/latest/query/troubleshoot-query/)
8. [Grafana Loki – Troubleshoot log ingestion](https://grafana.com/docs/loki/latest/operations/troubleshooting/troubleshoot-ingest/)
9. [Grafana Tempo – Troubleshoot data source issues](https://grafana.com/docs/grafana/latest/datasources/tempo/troubleshooting/)
10. [Prometheus – Query functions: absent and absent_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
11. [Grafana – TestData data source](https://grafana.com/docs/grafana/latest/datasources/testdata/)

When applying in production, consult documentation matching your running version and verify live data, permissions, retention, and your organization's telemetry pipelines.
