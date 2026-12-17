# Creating Calculated Fields from Existing Fields

A Grafana dashboard has two numeric fields: `requests_per_second` and `errors_per_second`. The on-call engineer wants to display an additional **HTTP 5xx error ratio (%)**. If both fields genuinely belong to the same service, evaluation window, and request population, a derived field can be created with the **Add field from calculation** transformation without emitting a new metric from the application.

Yet even a simple calculation can still drive bad decisions. With 2 errors/s and 100 requests/s, the result is 2%. If the total requests field is missing, zero, or came from a different service after a Join, division is no longer trustworthy. If the new field is merely renamed with a “%” label without using the right unit scale, the chart also misleads readers.

This lesson belongs to the **Data Joining and Calculations** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. In this module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; and use **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze system incidents.

> **Principle:** A calculated field is meaningful only when its operands share the same observation level, timestamp, compatible units, and valid data. Transformations never recover lost metrics/logs/traces, never fix broken sources, and never turn a log line into a request.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish raw source fields, post-Join fields, calculated fields, and display-formatted fields.
2. Use **Binary operation, Unary operation, Reduce row, Cumulative functions, Window functions, and Row index** modes of Add field from calculation where supported by the version.
3. Set semantically accurate **Aliases**, and understand **Replace all fields** and the scope of **All number fields**.
4. Build verified additions, subtractions, multiplications, divisions, ratios, headroom metrics, unit conversions, and smoothing.
5. Distinguish **per-row** calculations from calculations **across multiple rows or timestamps**.
6. Choose the order **query → normalization/Join → calculation → organize/overrides → visualization**.
7. Explicitly handle **null, zero, No data, zero denominator, NaN, Inf, and query error**.
8. Avoid statistical pitfalls when averaging ratios, summing p95s, or summing sampled rates.
9. Cross-check against PromQL, LogQL, SQL, and backend results.
10. Validate using **Explore, Query inspector, Inspect → Data**, dashboard Save/reload, and provisioning.

## 2. Foundation: Fields and Data Frames

Grafana receives query results as **data frames**. Each frame holds fields with names, data types, value arrays, and possibly labels, metadata, and field configurations.

Table example:

| Time (UTC) | service | requests_per_second | errors_per_second |
|---|---|---:|---:|
| 10:00 | checkout | 100 | 2 |
| 10:00 | payment | 80 | 4 |
| 10:01 | checkout | 120 | 0 |
| 10:01 | payment | 0 | 0 |

If each row represents **one service at one point in time**, two numeric fields on the same row can be divided directly. The error ratios of the first three rows are **2%, 5%, and 0%** respectively; the last row is 0/0 and thus **undefined**.

Another Time series query may return multiple frames:

```text
Frame A:
  Time | Value
  labels = {service="checkout", metric="requests_rps"}

Frame B:
  Time | Value
  labels = {service="checkout", metric="errors_rps"}
```

Two fields named `Value` do not automatically appear in the **same row**. Reshaping or Joining on the proper key may be needed before applying Binary operation.

### 2.1. Pre-Calculation Data Contract

| Attribute | Question to Confirm | Example |
|---|---|---|
| Entity | Do both numbers belong to the same entity? | `service=checkout` |
| Scope | Same environment, cluster, tenant? | `production/cluster-a` |
| Time | Same evaluation point or record? | 10:00 UTC |
| Window | Same `rate()`/aggregation window? | `[5m]` |
| Unit | Requests/s, bytes, seconds, or logs/5m? | Requests/s |
| Population | Is numerator truly a subset of denominator? | 5xx within all HTTP requests |
| Type | True numeric field or numeric-looking string? | `120.0` differs from `"120 ms"` |
| Coverage | Missing series, sampling, nulls, query errors? | Missing 5xx series |
| Target shape | Time series, Table, Stat, or Gauge? | Error ratio over time |

**Identical field names do not guarantee matching data.** A `Value` labeled checkout and a `Value` labeled payment cannot be divided simply because their timestamps match.

### 2.2. Do Not Perform Arithmetic on IDs and Text

- `trace_id` is an identifier string; never Convert to number.
- `service_name`, `cluster`, and `http.route` are keys/labels.
- `log_message` is text, not automatically a counter.
- Timestamps have numeric technical representations, yet should never be added to requests/s.
- A string field `"250"` can be calculated only after type conversion and verifying real values.

## 3. Where Does Add Field from Calculation Sit?

```mermaid
flowchart LR
    A["Prometheus / Loki / Tempo / SQL"] --> B["Query A, B..."]
    B --> C["Raw data frames"]
    C --> D["Normalize / Join if needed"]
    D --> E["Add field from calculation"]
    E --> F["New field + source fields"]
    F --> G["Units / thresholds / data links"]
    G --> H["Table / Time series / Stat"]
    B --> I["Query inspector"]
    E --> J["Debug input/output"]
    H --> K["Inspect → Data"]
```

Per Grafana documentation, transformations execute **sequentially**; the output of one step becomes the input of the next. Each **Add field from calculation** card typically adds **one new field**, so multi-step formulas may require multiple transformation cards.

| Layer | Examples | Role |
|---|---|---|
| Backend query | PromQL `rate()`, SQL `SELECT a/b` | Select/normalize source data |
| Panel transformation | Binary, Reduce row, Join | Operate on returned data frames |
| Field options | Unit %, Decimals, Thresholds | Format and color |
| Visualization | Time series, Table, Stat | Render results |

Setting **Unit = milliseconds** does not convert `0.3` seconds into `300` ms inside the underlying field. Setting **Unit = Percent (0–100)** does not multiply `0.02` into `2` in the data frame.

## 4. Calculation Modes

In the panel editor, go to **Transformations → Add transformation → Add field from calculation**. Modes documented by Grafana include:

| Mode | Unit of Processing | Example | Pitfall |
|---|---|---|---|
| **Binary operation** | Two operands on the **same row** | `errors_rps / requests_rps` | Two fields are not aligned yet |
| **Unary operation** | One numeric field per row | `abs(drift)` | Discards meaningful sign |
| **Reduce row** | Multiple fields on the **same row** | Sum/Mean across compatible sensors | Confusing with reducing an entire series |
| **Cumulative functions** | First row up to current row | Running Total, Running Mean | Summing rates into counts |
| **Window functions** | A sliding window of adjacent rows | Moving Mean, Stddev, Variance | Confusing 3 rows with 3 minutes |
| **Row index** | Row position | Row number / rank | Mistaking positional percentile for p95 |

Exact labels and visibility may vary by version and visualization; verify in the actual UI.

Common options include:

- **Field name:** field selected as operand.
- **Calculation / Operation:** the mathematical operation for that mode.
- **Alias:** new field name; should reflect quantity and unit.
- **Replace all fields:** hides other fields and displays only the newly calculated field in the rendered output.
- **All number fields:** applies the operation across multiple numeric fields in supported modes.
- **Window type/size:** trailing/centered and row count of the window.

Do not assume every mode exposes every option.

## 5. Binary Operation: Computing Two Operands on the Same Row

Suppose the table is:

| service | rps | error_rps |
|---|---:|---:|
| checkout | 100 | 2 |
| payment | 80 | 4 |
| inventory | 50 | 0 |

### 5.1. Division Producing a 0–1 Ratio

```text
Transformation: Add field from calculation
Mode: Binary operation
Field A: error_rps
Operation: /
Field B: rps
Alias: error_ratio
Replace all fields: OFF
```

Result:

| service | rps | error_rps | error_ratio |
|---|---:|---:|---:|
| checkout | 100 | 2 | 0.02 |
| payment | 80 | 4 | 0.05 |
| inventory | 50 | 0 | 0 |

For a ratio on **0–1**, an appropriate field unit is **Percent (0–1)** so 0.02 displays as 2%.

### 5.2. Multiplying by 100 to Produce 0–100 Percent

Add a second transformation:

```text
Mode: Binary operation
Field A: error_ratio
Operation: *
Number: 100
Alias: error_ratio_pct
```

| service | error_ratio | error_ratio_pct |
|---|---:|---:|
| checkout | 0.02 | 2 |
| payment | 0.05 | 5 |
| inventory | 0 | 0 |

Set the new field's unit to **Percent (0–100)**. Picking Percent (0–1) here makes the displayed value 100 times larger than intended.

### 5.3. Adding Two Fields Sharing the Same Unit Without Overlap

Suppose you have `http_rps=80` and `grpc_rps=20` for the same service, window, and non-overlapping requests:

\[
\mathrm{total\_rps}=\mathrm{http\_rps}+\mathrm{grpc\_rps}=100.
\]

**Never** add `total_http_rps` and `http_5xx_rps` when HTTP 5xx is already a subset of total; that double-counts. The transformation cannot tell which set is a subset—the designer must confirm instrumentation.

### 5.4. Subtraction for Headroom

| node | capacity_bytes | used_bytes |
|---|---:|---:|
| worker-a | 10737418240 | 6442450944 |

\[
\mathrm{free\_bytes}=\mathrm{capacity\_bytes}-\mathrm{used\_bytes}
=4294967296\;\text{bytes}=4\;\text{GiB}.
\]

If the two fields belong to different filesystems, subtraction is meaningless. If `free_bytes` goes negative, never use Abs to hide an anomaly.

### 5.5. All Number Fields Can Be Applied Accidentally

A frame contains:

```text
requests_rps        : number
error_ratio         : number
latency_seconds     : number
memory_bytes        : number
```

Multiplying **All number fields** by 100 corrupts throughput, latency, and memory bytes alike. Use it only on field groups proven to share the same unit and transformation requirement. If needed, filter/pick specific fields first, and test adding an unrelated numeric field that must remain untouched.

## 6. Unary Operation: Transforming a Single Field

**Unary operation** mode supports operations documented by Grafana such as **Absolute value (abs), Natural exponential (exp), Natural logarithm (ln), Floor, and Ceiling**.

### 6.1. Absolute Value

| service | clock_drift_seconds |
|---|---:|
| checkout | -0.08 |
| payment | 0.12 |

Configuration:

```text
Mode: Unary operation
Field: clock_drift_seconds
Operation: abs
Alias: absolute_clock_drift_seconds
```

Output is 0.08 and 0.12 seconds.

Useful when the question is purely “magnitude of clock skew,” though it hides **positive vs. negative drift direction**. Keep the original field for clock-skew investigation.

### 6.2. Floor/Ceiling Is Not Decimal Formatting

For 0.35:

- Floor = 0.
- Ceiling = 1.

If you merely want to display **0.35 s**, use field options Decimals instead of Floor/Ceiling, which discard precision.

### 6.3. Natural Logarithm

`ln(x)` yields a real value only when `x > 0`. For 0, negative numbers, or nulls, output may be NaN, Infinity, or missing depending on implementation. Check Inspect Data before attaching thresholds or “healthy” mappings.

## 7. Reduce Row: Aggregating Fields Within the Same Row

**Reduce row** inside Add field from calculation **differs** from the **Reduce** transformation applied across an entire time series.

Example:

| Time | checkout_http_rps | checkout_grpc_rps |
|---|---:|---:|
| 10:00 | 80 | 20 |
| 10:01 | 90 | 30 |

```text
Mode: Reduce row
Fields: checkout_http_rps, checkout_grpc_rps
Calculation: Sum/Total per UI
Alias: checkout_total_rps
```

Result:

| Time | checkout_total_rps |
|---|---:|
| 10:00 | 100 |
| 10:01 | 120 |

This is the sum **across request types/s at each timestamp**, **not total requests across two minutes**.

### 7.1. Mean of Sensors

| Time | sensor_a_c | sensor_b_c |
|---|---:|---:|
| 10:00 | 28 | 30 |
| 10:01 | 29 | 31 |

Row-wise Mean produces 29°C and 30°C when both sensors measure the same thing and can be combined unweighted.

Never use Reduce row Mean to combine CPU utilization with memory bytes, error ratio with RPS, or per-pod p95 latencies calling it service-wide p95.

### 7.2. Nulls and Function Choices

If one field is 100 and another is null, Sum/Mean handles nulls according to the calculation and version's rules. Regardless of whether output is 100 or null, never assume it is a complete sum. Check **coverage** before treating a missing field as 0.

### 7.3. Reduce Row vs. Reduce Transformation

| Operation | Data Dimension | Example |
|---|---|---|
| Reduce row Sum | Multiple fields on **one row** | HTTP RPS + gRPC RPS at 10:00 |
| Reduce transformation Mean | Multiple points in **one field** | Average RPS across the dashboard range |
| Cumulative Total | First row through current row | Accumulated `completed_jobs` |

Confusing these three yields nice-looking numbers with wrong units.

## 8. Cumulative Functions: Accumulating in Row Order

**Cumulative functions** mode operates over the **current row and all preceding rows**, offering functions documented as **Total** and **Mean**.

Suppose `completed_jobs` is the count of jobs completed **in each distinct minute**:

| Time | completed_jobs | Cumulative Total | Cumulative Mean |
|---|---:|---:|---:|
| 10:00 | 2 | 2 | 2 |
| 10:01 | 3 | 5 | 2.5 |
| 10:02 | 1 | 6 | 2 |
| 10:03 | 4 | 10 | 2.5 |

Conditions:

1. Each row represents a non-overlapping interval.
2. The field is an additive count, not raw counter samples.
3. Row order is verified, typically **ascending Time**.
4. No duplicated data or missing intervals coerced to fake zeros.

### 8.1. Do Not Replace PromQL Increase with Cumulative Total of RPS

With three RPS points: 100, 200, 100, cumulative total gives 100, 300, 400. Yet **summing requests/second values is not total requests**, because duration between points is missing.

With Prometheus counters, use counter-aware queries like `increase(counter[1h])` to estimate the one-hour increase. Never use `abs(counter(t2)-counter(t1))` as a reset workaround.

### 8.2. Sorting Can Change Cumulative Meaning

If you Sort by RPS descending before Cumulative Total, “running” follows the sorted order rather than time. To accumulate over time, verify row ordering before applying cumulative functions.

## 9. Window Functions: Computing Over a Window of Rows

**Window functions** mode supports **trailing** windows (current row is the end point) or **centered** windows (window centered on the current row). Operations documented by Grafana include **Mean, Stddev, and Variance**.

Example:

| Time | error_ratio_pct |
|---|---:|
| 10:00 | 1 |
| 10:01 | 5 |
| 10:02 | 3 |
| 10:03 | 6 |
| 10:04 | 2 |

With **trailing window size 3**, at 10:02:

\[
\mathrm{moving\_mean}(10{:}02)=(1+5+3)/3=3.
\]

At 10:03:

\[
(5+3+6)/3 \approx 4.67.
\]

Handling of windows at the **start/end of a series** and with nulls depends on implementation; inspect actual outputs rather than assuming three elements always exist.

### 9.1. Three Rows Do Not Equal Three Minutes

If timestamps are 10:00, 10:01, 10:10, a 3-element window spans **ten minutes**. To compute a “last 3 minutes” metric, use a time-based query/window or regulated resampling.

### 9.2. Moving Mean of Ratios Is Not the Overall Ratio

| Interval | Requests | Errors | Ratio |
|---|---:|---:|---:|
| A | 1000 | 10 | 1% |
| B | 10 | 1 | 10% |

Mean(1%,10%) = **5.5%**. Yet the ratio across all requests:

\[
(10+1)/(1000+10)\times100\%\approx1.089\%.
\]

For a request error ratio SLI, compute **sum(errors)/sum(requests)** over the same population rather than taking a moving mean of ratios with uneven denominators.

### 9.3. Stddev and Variance

- Stddev shares the original field's unit.
- Variance carries squared units.
- Results are sensitive to window size, missing samples, outliers, and implementation details.
- Never treat high variance as a service outage without a grounded baseline/threshold.

## 10. Row Index: Positional Index Is Not a Metric Percentile

**Row index** mode appends a row position field; the **As percentile** option per documentation can express position as a percentage of total rows.

If you Sort descending by latency and add Row index, the new field can serve as a **rank within the currently viewed dataset**. However:

- Row index is affected by Sort, Filter, and Limit.
- Positional index does not prove p95 latency quantiles.
- Top 5 among sampled traces is not Top 5 across all production if tracing is sampled.
- Whether numbering starts at 0 or 1 must be verified in your version if relied on by logic.

If you need p95 of a duration distribution, use histogram/distribution data and proper quantile calculations.

## 11. Alias, Replace All Fields, and Preserving Verifiability

### 11.1. Aliases Should Reflect the Real Metric

Good naming examples:

```text
error_ratio            # ratio 0..1
error_ratio_pct        # percentage 0..100
free_capacity_bytes    # bytes
used_capacity_pct      # percentage 0..100
duration_seconds       # seconds
moving_mean_rps        # requests/s over a window
running_completed_jobs # cumulative counts
```

Avoid aliases like “Health” or “Score” without defining how they are calculated. When dashboard variables appear in calculations, Grafana may interpolate default aliases; set an explicit alias when you want stable names regardless of variable selections.

### 11.2. Replace All Fields Can Drop Time/service/trace_id

While building, keep **Replace all fields = OFF** so both operands and the derived field remain visible.

Turn it ON only after confirming the final visualization **does not need** source fields. A Stat displaying one number may look cleaner; however, Time series needs **Time** to plot, Tables need `service`, and Tempo data links need `trace_id`.

If enabling it causes a panel to lose data, check Inspect Data first: do the required fields still exist?

### 11.3. Aliases and Field Overrides

If an existing field override matches by name `error_ratio_pct`, changing the alias to `http_5xx_pct` breaks the matcher. Re-verify units, thresholds, colors, and data links after any field rename or transformation change.

## 12. Transformation Order and the “Same Row” Requirement

A Binary operation calculates **row by row**. It does not automatically match two series sharing service/time across two separate data frames.

Example:

**Query A**

| Time | service | requests_rps |
|---|---|---:|
| 10:00 | checkout | 100 |
| 10:00 | payment | 80 |

**Query B**

| Time | service | errors_rps |
|---|---|---:|
| 10:00 | checkout | 2 |
| 10:00 | payment | 4 |

Joining solely on **Time** can produce **cross-service pairs** or multiplied rows. The logical key is **Time + service** (plus environment/cluster if needed). Some Join by field modes allow picking only one field; do not assume the UI supports SQL-style multi-key joins in all versions.

### 12.1. Reference Pipeline

```mermaid
flowchart TD
    A["Query A: requests_rps"] --> C["Normalize labels/time/field names"]
    B["Query B: errors_rps"] --> C
    C --> D["Join at right level/key or compute at backend"]
    D --> E{"Nulls, duplicates, unit mismatch?"}
    E -->|Yes| F["Fix data/keys/coverage"]
    E -->|No| G["Binary: errors_rps / requests_rps"]
    G --> H["Binary: ratio × 100"]
    H --> I["Alias + Unit Percent 0–100"]
    I --> J["Inspect Data and panel"]
```

### 12.2. Inner and Outer Join Before Calculation

If A has request RPS for payment while B lacks error RPS for payment:

- **Inner Join** can drop payment completely.
- **Outer Join** can keep payment with `errors_rps=null`.
- Never treat null as 0% errors without proof.

A null result field can be the **accurate representation of unknown data**.

### 12.3. One-to-Many Joins

Joining a service-level RPS metric with multiple pod-health rows on service can **repeat RPS multiple times**. If Reduce/Group by Sum follows, totals inflate.

Proper workflow:

1. Decide whether each output row represents a **service** or a **pod**.
2. Aggregate both sides to the same level if business rules permit.
3. Compare row/key counts before and after Join.
4. Perform Calculations only on field pairs referring to the same entity.

### 12.4. Filtering Too Early

If Filter fields by name removes `requests_rps` before division, Binary operation loses its operand. Likewise, enabling Replace all fields after an intermediate step drops fields needed by the next step.

Typically:

```text
Queries → Convert/Join cleanly → Calculate ratio → Calculate ×100
→ Organize/filter output → Field options → Visualization
```

This is a guideline; final ordering must follow the actual data shape.

## 13. Null, Zero, NaN, and Infinity: Minimum Rules

| Denominator RPS | Numerator Error RPS | Expected Result | Interpretation |
|---:|---:|---|---|
| 100 | 2 | 2% | Both fields valid, same scope |
| 80 | 0 | 0% | Only when 0 is genuinely valid |
| 0 | 0 | **Undefined** | Zero denominator |
| 0 | 3 | **Invalid** | Numerator > 0 when denominator is 0 |
| 100 | null | **Unknown** | No reliable error figure |
| null | 2 | **Unknown** | No total request figure |
| 100 | -1 | **Anomalous** | Check counter/reset/instrumentation |
| 100 | 150 | 150% mathematically, **suspect semantics** | Possible mismatched population or double-counting |

**Critical distinction:** a query returning **value 0**, a query returning **no series**, a field receiving **null after Join**, and a **query error** are four distinct states.

### 13.1. Distinguishing Causes of Missing Data

| State | Check Needed |
|---|---|
| Valid 0 | Backend returned 0 within the same scope/window |
| Null | Was source field null or caused by Outer Join? |
| No series | Does metric exist; do labels/time range match? |
| Query error | Timeout/permission/syntax/backend? |
| Delayed | Scrape/log ingest/trace ingest lagging? |
| Insufficient samples | Sampling/retention/cardinality limit? |

Never use a value mapping “No data = 0%” colored green just to make a table look complete.

### 13.2. Why Not Use Abs to Fix Negative Values?

If a negative error rate stems from broken counter handling, Abs merely flips negative numbers positive and **masks the bug**. With Prometheus, use `rate()`/`increase()` to handle counter resets properly instead of subtracting raw counters and taking Abs.

### 13.3. Debugging Division

1. Open Inspect → Data and read both operands **on the same row**.
2. Test 100 and 2, expecting 0.02 and then 2%.
3. Test 0/0 and null/100.
4. Observe NaN/Inf/null outputs in your actual Grafana version.
5. Verify value mappings and units do not mask differences.
6. Save only after No Data rules are clear.

## 14. Prometheus Example: HTTP 5xx Error Ratio

Suppose the application exposes counter `http_server_requests_total`, with labels `service`, `status`, and `environment`. Metric/label names are illustrative; verify them on the real backend.

**Query A — requests/s:**

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

**Query B — HTTP 5xx/s:**

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      service=~"${service:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
```

The `$service` variable must be defined, and `:regex` is appropriate when supporting multi-select/All. Verify selectors, service naming, and matching time ranges.

### 14.1. Comparison with Computing Directly at the Backend

```promql
100 *
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      service=~"${service:regex}",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      service=~"${service:regex}"
    }[5m]
  )
)
```

This PromQL formula can be used to cross-check the `error_ratio_pct` field at the same timestamp, labels, and window.

**Limitation to remember:** if Query B lacks a series because no HTTP 5xx ever occurred, PromQL vector matching may omit that service's ratio; never treat an absent series as 0 automatically. If denominator is 0 or there is no traffic, the ratio requires a dedicated policy.

### 14.2. Why Rate Must Be Used with Counters

Raw counters can **reset on process restarts**. Subtracting raw counters in Grafana does not handle resets/intervals like PromQL `rate()`/`increase()`. To compute traffic ratios, use semantically valid rates/counts first before creating derived fields.

### 14.3. Utilization and Headroom Example

If the backend has two properly scoped gauges:

```text
capacity_bytes
used_bytes
```

then:

\[
\mathrm{used\_pct}=100\times\frac{\mathrm{used\_bytes}}{\mathrm{capacity\_bytes}}
\]

\[
\mathrm{free\_bytes}=\mathrm{capacity\_bytes}-\mathrm{used\_bytes}.
\]

Capacity must be >0, both fields must belong to the same filesystem/node, and quota must not be mixed with usage from a different level.

### 14.4. Do Not Average p95s

Per-pod p95 latencies **cannot be simply Averaged or Summed** into service-wide p95. If classic histogram data is available, use:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Metric/bucket names are illustrative. If the histogram measures seconds, output is in seconds. Verify histogram rules and underlying data on the backend.

## 15. Loki Example: Log Count Differs from Request Count

A log query:

```logql
{service_name="checkout"} |= "timeout"
```

returns **log lines**, not numeric requests/second. To get timeout log counts over five minutes:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

The result is **log lines/5m**. For log lines/second rate:

```logql
sum by (service_name) (
  rate(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

### 15.1. Valid Calculation from Log Metrics

Suppose you have verified:

- `error_log_lines_per_second`.
- `all_log_lines_per_second`.

Both metrics share the same service, pipeline, window, and population; you can compute:

\[
\mathrm{error\_log\_share\_pct}
=100\times\frac{\mathrm{error\_log\_lines/s}}{\mathrm{all\_log\_lines/s}}.
\]

Naming it **“Error log line share”** is accurate. Never rename it to **“HTTP request error ratio”** because one request can emit multiple or zero logs.

### 15.2. From JSON Logs to Numbers

Log example:

```json
{
  "service": "checkout",
  "level": "ERROR",
  "latency_ms": "240",
  "trace_id": "9b08a82b7b754b1dbdd0c19ff1d04af2"
}
```

When a data source produces a tabular data frame from JSON:

1. Use **Extract fields** if fields are still JSON text.
2. Use **Convert field type** on `latency_ms="240"` to convert to numeric 240 when parsing is valid.
3. Use Binary operation `latency_ms / 1000` if `latency_seconds=0.24` is needed.
4. Set unit seconds or milliseconds accordingly.
5. Keep `trace_id` as string for Tempo links.

Never convert hex IDs to numbers or change units merely by renaming.

## 16. Tempo: Calculating Duration When Tabular Span Data Exists

Tempo stores **traces/spans** in a specialized structure. A Trace view is not by default a tabular data frame usable by Add field from calculation. Compute only when the data source/plugin yields valid tabular fields.

Example table with one span per row:

| trace_id | span_id | start_ms | end_ms |
|---|---|---:|---:|
| t-01 | s-01 | 1000 | 1250 |
| t-02 | s-02 | 2000 | 2410 |

\[
\mathrm{duration\_ms}=\mathrm{end\_ms}-\mathrm{start\_ms}.
\]

Expect 250 ms and 410 ms **when timestamps share the same clock reference, unit, and span**.

### 16.1. Calculating Duration Cannot Ignore Clocks/Identity

- Never mix nanoseconds, microseconds, and milliseconds.
- Never subtract start of span A from end of span B.
- Never use Abs if duration is negative due to bad data or clock skew.
- Never treat root span duration as equal to the sum of all child span durations.

### 16.2. Summing Spans Can Multiply Elapsed Time

```text
root span : [0 ms ------------------- 500 ms]
child A   :   [50 ms ----- 250 ms]
child B   :       [180 ms ----- 380 ms]
```

Summing root + A + B exceeds 500 ms because spans are nested and overlapping. **End-to-end request latency does not equal the Sum of all span durations**.

### 16.3. Sampling Skews System-Wide Inferences

A set of sampled traces is not all production requests. Cumulative Count or Row index on sampled traces describes only the **observed set**, not system-wide throughput or p95.

To aggregate metrics from traces, inspect the metrics-generator/collector pipeline, sampling, labels, and coverage; never use field calculation to extrapolate uncollected traffic.

### 16.4. Preserve Trace ID for Links

If you compute `duration_seconds` and enable Replace all fields, dropping `trace_id`, Tempo data links lose their parameter. Test links on two rows with different trace IDs, verifying backend permissions and retention.

## 17. SQL: Conditional Calculations When Backend Permits

A compatible SQL source can calculate ratios and guard denominators right in the database:

```sql
SELECT
  service,
  requests_per_second,
  errors_per_second,
  CASE
    WHEN requests_per_second > 0
         AND errors_per_second IS NOT NULL
    THEN 100.0 * errors_per_second / requests_per_second
    ELSE NULL
  END AS error_ratio_pct
FROM service_rates;
```

The `service_rates` table is illustrative and runs only if it actually exists. Computing in the backend lets you explicitly enforce **positive denominator and both metrics present**, and reuse the logic across dashboards.

In the panel, Add field from calculation does not necessarily offer full conditional expression languages like SQL CASE. When problems require complex policies, compute in an appropriate backend/query/expression instead of emulating logic via chains of value mappings.

### 17.1. Comparing Calculation Locations

| Criterion | Backend PromQL/LogQL/SQL | Grafana Add Field |
|---|---|---|
| Data processed | Directly at source or compatible backend | Already-queried data frames |
| Counter reset logic | PromQL `rate`/`increase` fit naturally | Does not replace counter semantics |
| Multi-key joins | SQL/backend can express clearly | Depends on transformation/frame shape |
| Reuse across dashboards/alerts | Usually better when centrally managed | Mostly bound to one panel |
| Lightweight prototyping of derived fields | Possible, requires query edit | Convenient inside panel |
| Large data cost | Can reduce network load via pre-aggregation | May transfer many rows/series first |
| Visual inspection | Explore/backend query | Transformation debugger/Inspect |

## 18. Cross-Source Calculations: When Do They Make Sense?

| Operands | Valid Derived Field? | Conditions |
|---|---|---|
| HTTP error RPS + total HTTP RPS | Error ratio | Same service/population/time |
| CPU used + CPU capacity | Utilization | Same node, unit, capacity >0 |
| Error log lines/s + all log lines/s | Error log line share | Same LogQL pipeline/time |
| HTTP RPS + timeout log count/5m | **Not** an HTTP error ratio | Different units and populations |
| Span end - start for same span | Duration | Same timestamp unit / span identity |
| Trace summary + multiple log lines | Can attach metadata | 1–n; never Sum repeated durations |
| pod A p95 + pod B p95 | **Does not** yield service p95 | Must aggregate distributions |
| Service RPS + per-pod errors | **No** unless levels are normalized | 1–n join / mismatched denominator |

### 18.1. Label Names Do Not Automatically Match

Prometheus may use `service`, Loki `service_name`, Tempo `resource.service.name`. Merely renaming fields to share a name does not make `checkout` equal `checkout-api`, or align clusters/tenants. An explicit mapping contract is needed before Joining.

### 18.2. Offset Time Steps Leave Missing Divisions

A has timestamps 10:00, 10:05, 10:10; B has 10:00, 10:06, 10:10. With Outer Join on Time, nulls appear at 10:05 and 10:06. Row-wise calculation should not interpolate nearest points without an explicit resampling policy.

### 18.3. Data Permissions

A Viewer may query Prometheus while lacking permission for Loki/Tempo. Missing data from an unauthorized backend is a **query/permission problem**, not 0. Transformations never bypass tenant access controls.

## 19. Averaging Ratios: A Common Statistical Mistake

| service | Requests | Errors | Error ratio |
|---|---:|---:|---:|
| checkout | 1000 | 10 | 1% |
| payment | 10 | 1 | 10% |

Mean of the two ratios = 5.5%. Yet the error ratio over all requests is:

\[
\frac{\sum errors}{\sum requests}\times100\%
=\frac{11}{1010}\times100\%\approx1.089\%.
\]

For a system-wide SLI:

1. Sum errors over the same population.
2. Sum requests over the same population.
3. Divide **total errors / total requests**.
4. Verify non-zero denominator and complete data.
5. Never use Reduce row Mean of ratios if aiming for the system-wide request error ratio.

Averaging ratios can still be useful when explicitly defined as the **unweighted mean of per-service ratios**, provided it is never labeled as the overall request error ratio.

## 20. Units, Thresholds, and Overrides for the New Field

| New Field | Value Range | Appropriate Unit | What to Check |
|---|---|---|---|
| `error_ratio` | 0–1 | Percent (0–1) | 0.02 = 2% |
| `error_ratio_pct` | 0–100 | Percent (0–100) | 2 = 2% |
| `free_capacity_bytes` | Bytes | Bytes/IEC | 4294967296 = 4 GiB |
| `duration_seconds` | Seconds | Seconds | 0.3 s = 300 ms |
| `duration_ms` | Milliseconds | Milliseconds | Was the number actually converted? |
| `absolute_clock_drift_seconds` | Seconds, non-negative | Seconds | Original sign intentionally dropped |
| `running_completed_jobs` | Count | Count | Do not confuse with requests/s |
| `moving_mean_rps` | Requests/s | Requests/s | Window size/step documented |

### 20.1. Percent (0–1) Is Not Percent (0–100)

Given 0.025:

- On a 0–1 ratio scale ⇒ 2.5%.
- On a 0–100 scale ⇒ 0.025%.

Never decide from field names alone; inspect the actual arithmetic.

### 20.2. Threshold Percentage Mode Does Not Automatically Equal SLO %

Grafana has threshold modes by absolute value or percentage of the Min/Max range. A field `error_ratio_pct` on 0–100 with a 5% error threshold may need **Absolute = 5**, not the axis Percentage mode.

### 20.3. Aliases Can Orphan Existing Matchers

If a field override matches by name `error_ratio_pct` and the alias changes to `http_5xx_pct`, check which field the matcher actually selects. Also re-verify color, thresholds, axes, data links, and legends.

### 20.4. No Data Must Never Masquerade as Healthy

If a value mapping renders null as “0% / green,” the dashboard reports healthy even while Query B times out. Use **Unknown / No data** when sources are incomplete.

## 21. Choosing a Visualization After Calculation

| Goal | Suitable Panel | Required Data Shape |
|---|---|---|
| Error ratio over time | Time series | Time + numeric ratio, clear labels |
| Latest error figure | Stat | Single meaningful value/reduction |
| Used capacity % | Gauge | Numeric value, sensible min/max |
| Multiple services and metrics | Table | One row per service/key |
| Compare multiple entities | Bar chart | Single quantity with shared unit |
| Status indicator | State timeline | Time/state or properly shaped intervals |
| Individual trace | Trace view/Tempo | Spans with parent-child links |

**Never enable Replace all fields unconditionally**: Time series can lose Time, Tables lose `service`, and Tempo links lose `trace_id`.

A panel showing “Error ratio 5%” must clarify which service, which time, where numerator/denominator come from, and whether data is complete. Retain data links or detail Tables to aid investigation.

## 22. Verification Workflow with Explore and Inspect

### Step 1 — Verify Sources

In **Explore** with the right data source:

1. Run Query A and B separately.
2. Record environment, cluster, service, time range, tenant.
3. Check types/labels/units.
4. Confirm counter vs. gauge, Instant vs. Range, step.
5. Distinguish zero, No series, query error.

### Step 2 — Check Calculation Inputs

- Open **Query inspector** to check queries/ref IDs, interpolated variables (if shown by UI), interval/step, and backend errors.
- Open **Inspect → Data** to see actual frames, fields, and rows.
- With multiple queries, check Join / Labels to fields first.
- Verify numerator and denominator share the same service/time.

### Step 3 — Create One Field and Verify by Hand

```text
Input : requests_rps = 100, errors_rps = 2
Binary / → error_ratio = 0.02
Binary *100 → error_ratio_pct = 2.0
Unit: Percent (0–100)
```

If results differ, check for wrong operand selection, bad join, string type, unit mismatch, or nulls.

### Step 4 — Debug Step by Step

Per Grafana Docs, some versions let you inspect **input/output** of each transformation via a debug icon. Otherwise, disable steps sequentially on a panel copy.

Illustrative log:

| Step | New Field | Expected | Check |
|---|---|---|---|
| Query | rps/error_rps | 100/2 | Labels/service right |
| Join | One row with both numbers | 100/2 | No duplication |
| Binary / | error_ratio | 0.02 | No division by 0 |
| Binary ×100 | error_ratio_pct | 2 | Right field chosen |
| Field options | Percent (0–100) | 2% | Accurate thresholds |
| Visualization | Table/Time series | Right service/time | Drill-down works |

### Step 5 — Test Edge Cases

- `errors_rps = 0` and `rps > 0`.
- `errors_rps = 0`, `rps = 0`.
- `errors_rps` null, `rps > 0`.
- `rps` null, `errors_rps > 0`.
- Query errors and missing series.
- Numeric-looking string fields.
- Join with duplicate keys or offset timestamps.
- Adding services / switching Multi-value and All variables.
- Renaming Alias without updating overrides.
- Enabling Replace all fields and dropping keys.

### Step 6 — Save and Readback

1. Apply panel.
2. **Save dashboard**.
3. Reload with the same time range and variables.
4. Check Inspect Data and field options.
5. If using GitOps/provisioning, verify source of truth and deployed dashboard.
6. Test Viewer permissions for Prometheus/Loki/Tempo and target data links.

## 23. Investigation Scenario: Payment Shows 0% Errors When Metric B Is Lost

**Context:** A Service Health dashboard has Query A measuring RPS and Query B measuring 5xx RPS.

**Query A:**

| service | rps |
|---|---:|
| checkout | 100 |
| payment | 80 |
| inventory | 50 |

**Query B:**

| service | error_rps |
|---|---:|
| checkout | 2 |
| inventory | 5 |

Query B **omits payment**. After **Outer Join**, payment has `rps=80/error_rps=null`. If a subsequent transformation runs **Replace null with 0**, Binary operation computes `0/80=0`, and Stat colors it green.

`0/80` is arithmetically right, yet **there is no evidence confirming `errors_rps` equals 0**.

### 23.1. Investigation Steps

1. Open Explore for Query B filtered strictly to payment in the same window.
2. Check whether it returns a 0 series, no series, or an error.
3. Inspect Query inspector: right metric/status/environment/data source?
4. Check debugger: which step turned null into 0?
5. Temporarily remove the zero-fill in a lab copy and check the ratio field.
6. Verify instrumentation and query permissions.
7. Mark payment **Unknown** for the error metric if evidence is lacking.
8. If a valid rule exists inferring 0 when 5xx series are absent, define it explicitly at the backend and test both backend errors and missing scrapes.
9. Fix value mappings and thresholds so Unknown is never colored green.
10. Save/reload and re-test when Query B fails.

Appropriate conclusion: **“Traffic is observed on payment, but there is insufficient data to determine its error ratio. Check the error metric source.”**

## 24. Performance, Security, and Reusability

### 24.1. Do Not Pull Massive Data Only to Filter Later

If queries return thousands of series or numerous log lines, post-query transformations still tax network, memory, and rendering. When reasonable:

- Filter and aggregate in Prometheus/LogQL/SQL.
- Retain labels/keys needed for calculations.
- Avoid exploding cardinality with unnecessary request ID labels.
- Use Query inspector to monitor performance and errors.
- Consider shared recording rules / backend SLIs if multiple dashboards rely on them.

### 24.2. Panel Calculations Do Not Become Grafana Alerting Rules Automatically

A ratio field inside a panel is not evaluated through the same pipeline by Grafana Alerting. When alerting is required, design supported queries/expressions/rules with explicit No Data/Error policies. A red Stat does not mean an alert rule is configured.

### 24.3. Hiding Fields Does Not Replace Access Control

Transformations process **already-queried** data. Never rely on Replace all fields, Filter fields, or Organize hide as a secrecy mechanism. Never query secrets or sensitive request bodies only to hide them in the Table. Backend/data source authorization and tenant boundaries provide true access control.

### 24.4. Provisioning

Dashboards managed via GitOps store **transformation order, operations, field Aliases, Replace all fields, ref IDs, and field options** in panel JSON. After changes:

- Review calculation logic and step order.
- Validate JSON schema against the target Grafana version.
- Verify field names and override matchers.
- Deploy and read back on the target instance.
- Test with an actual Viewer role.
- Never assume UI Saves persist if provisioning overwrites them.

## 25. Hands-On Lab: Creating and Verifying Calculated Fields

### Prerequisites

Grafana with Edit rights on a **test** dashboard, and a data source capable of producing a multi-column table (SQL/compatible TestData or normalized Prometheus). Replace illustrative metrics/labels with verified ones from Explore. Never modify production to simulate failures.

### Part A — Error Ratio

Data:

| service | requests_rps | errors_rps |
|---|---:|---:|
| checkout | 100 | 2 |
| payment | 80 | 4 |
| inventory | 50 | 0 |
| notification | 0 | 0 |

1. Build a Table panel and confirm both numeric fields sit on the same row.
2. Add field from calculation, Binary `errors_rps / requests_rps` → Alias `error_ratio`.
3. Keep Replace all fields OFF.
4. Add Binary `error_ratio * 100` → Alias `error_ratio_pct`.
5. Set Percent (0–100).
6. Confirm 2, 5, 0; notification's `0/0` must be **undefined**.
7. Test a red threshold >5% if required by the lab; never color Unknown green.

### Part B — Headroom

| node | capacity_bytes | used_bytes |
|---|---:|---:|
| worker-a | 10737418240 | 6442450944 |

1. Create field `free_bytes=capacity_bytes-used_bytes`.
2. Expect 4294967296 bytes = 4 GiB.
3. Create field `used_ratio=used_bytes/capacity_bytes`.
4. Multiply by 100 → `used_pct=60`.
5. Verify bytes, percent, and thresholds.
6. Test `capacity=0` and missing fields; never display a fake 0% utilization.

### Part C — Reduce Row vs. Series Reduce

| Time | http_rps | grpc_rps |
|---|---:|---:|
| 10:00 | 80 | 20 |
| 10:01 | 90 | 30 |

1. Reduce row Sum across the two columns → 100, 120 RPS.
2. Try Reduce transformation Mean on `total_rps` across both rows → 110 RPS.
3. Explain **100/120** is protocol-summed rate per timestamp, while **110** is the two-timestamp mean.
4. Never call Reduce Total of 100+120 equal to 220 requests.
5. Verify Time remains if rendering Time series.

### Part D — Cumulative and Window

| Time | completed_jobs |
|---|---:|
| 10:00 | 2 |
| 10:01 | 3 |
| 10:02 | 1 |
| 10:03 | 4 |

1. Cumulative Total → 2, 5, 6, 10.
2. Cumulative Mean → 2, 2.5, 2, 2.5.
3. Trailing Window Mean size 3 at 10:02 → 2.
4. Sort by `completed_jobs` before Cumulative; observe how order/accumulation changes.
5. Test uneven timestamps; explain why window 3 means three rows, not automatically three minutes.

### Part E — Join and Missing Data

**A:**

| service | rps |
|---|---:|
| checkout | 100 |
| payment | 80 |

**B:**

| service | errors_rps |
|---|---:|
| checkout | 2 |

1. Outer Join by service.
2. Verify `payment.errors_rps=null`.
3. Create ratio; payment must be Unknown.
4. Switch to Inner Join; payment may vanish.
5. Test a one-to-many join with pod rows and explain why RPS repeats.
6. Never fill missing values with 0 without a data contract.

### Part F — Loki and Tempo (if available)

1. Use LogQL metric queries for error log lines and total log lines over the same window.
2. Compute **error log line share**, never calling it HTTP error ratio.
3. If JSON logs contain `latency_ms` as string, parse/convert properly.
4. Compute `latency_seconds=latency_ms/1000`.
5. Keep `trace_id` as string and test linking to Tempo.
6. Never sum overlapping spans; never treat sampled traces as all requests.

### Part G — Acceptance

1. Use Query inspector to verify queries, variables, and time range.
2. Use Inspect Data and debugger to check each field.
3. Hand-calculate at least three rows.
4. Test 0/null/No data/query errors.
5. Change variables/steps/time ranges.
6. Save/reload.
7. If provisioned, read back post-deploy.
8. Test Viewer account and data links.

### Acceptance Sheet

| Code | Passing Criterion |
|---|---|
| **AC-01** | Distinguishes source fields, post-Join fields, calculated fields, and display options |
| **AC-02** | Explains Add field from calculation modes and how they process rows |
| **AC-03** | Computes 2% error ratio from 2/100 with matching unit scale |
| **AC-04** | Distinguishes Percent (0–1) and Percent (0–100) |
| **AC-05** | Explains Reduce row differs from whole-series Reduce |
| **AC-06** | Applies Cumulative in valid row order |
| **AC-07** | Explains row-count Windows do not automatically equal time intervals |
| **AC-08** | Does not sum RPS into requests or average p95s into overall p95 |
| **AC-09** | Preserves Unknown for nulls, missing series, and zero denominators |
| **AC-10** | Joins on right service/time without multiplying rows |
| **AC-11** | Alias/unit/thresholds/links remain valid after calculation |
| **AC-12** | Replace all fields does not accidentally drop Time/service/trace_id |
| **AC-13** | Explore/Query inspector/Inspect Data match independent calculations |
| **AC-14** | Loki logs and Tempo traces are not misattributed request semantics |
| **AC-15** | Save/reload/provisioning and Viewer permissions are verified |

## 26. Pre-Handover Checklist

- [ ] New field clearly answers a documented operational question.
- [ ] Both operands belong to the right service/pod, environment/tenant, and time range.
- [ ] Units, windows, and populations of each field match.
- [ ] If Joined, keys and cardinality were verified.
- [ ] Correct mode selected among Binary/Unary/Reduce row/Cumulative/Window/Row index.
- [ ] Raw counters not used instead of counter-aware `rate`/`increase`.
- [ ] Rates not arbitrarily summed into counts.
- [ ] Mean of p95s or unweighted mean of ratios not substituted for proper aggregation.
- [ ] Sort/order verified for cumulative/window operations.
- [ ] Null, No data, 0, query error, NaN/Inf distinguished.
- [ ] No division performed when denominator is 0 or missing.
- [ ] Alias reflects unit and semantics.
- [ ] Percent (0–1) and Percent (0–100) not swapped.
- [ ] Replace all fields does not drop required Time/keys/links.
- [ ] Overrides/thresholds/axes/data links match the new field.
- [ ] Input values and query sources remain traceable.
- [ ] Cross-checked at least three rows with independent calculations.
- [ ] Tested `service/environment` variables, time ranges, and Multi-value selections.
- [ ] Performance acceptable without over-querying huge datasets just for one small field.
- [ ] Dashboard Save/reload and provisioning read back cleanly.
- [ ] Viewer has source/target permissions; URLs expose no secrets.
- [ ] Alerting/SLO metrics use governed sources with dedicated No Data policies.

## 27. Self-Check Questions

1. Why might two `Value` fields from two queries not be directly usable in Binary operation?
2. Does Add field from calculation execute in Prometheus or in the Grafana panel?
3. Along which data dimension does Binary operation differ from Reduce row?
4. Why might error ratio % require two calculations: division and multiplying by 100?
5. When do you select unit Percent (0–1) vs. Percent (0–100)?
6. Does Alias alter underlying numerical measurements?
7. How can Replace all fields break Time series or data links?
8. Why is All number fields risky when numeric fields use differing units?
9. What information can Abs clock drift conceal?
10. How does `Floor(0.35)` differ from formatting 0.35 with Decimals?
11. How does Reduce row Sum of HTTP + gRPC RPS differ from total requests in an hour?
12. How does Sort affect Cumulative Total?
13. Why does summing RPS points not yield request counts?
14. Does a Window Mean of size 3 automatically represent a three-minute average?
15. Why can Mean of per-service ratios diverge from the system-wide request error ratio?
16. Is Row index As percentile equivalent to p95 request latency?
17. Why is 0/0 not a 0% error ratio?
18. Does an absent 5xx series prove 0 errors?
19. How does a 1–n join distort ratios?
20. Does Loki `count_over_time` count requests or log lines?
21. When is subtracting `end - start` valid for span duration?
22. Why does the sum of nested span durations differ from end-to-end duration?
23. When should calculations happen in the backend rather than in transformations?
24. Which two different questions do Query inspector and Inspect Data answer?
25. If a Stat stays green when Query B drops out, which transformation should you inspect?
26. Why can changing an alias orphan an override matcher?
27. Does a UI Save override GitOps provisioning permanently?
28. Does a panel calculation automatically become an alert expression?
29. Besides output values, what evidence is needed to accept a new calculated field?
30. When is it better to display two metrics side by side instead of building a ratio?

## Key Takeaways

**Add field from calculation creates derived fields from existing fields.** Binary/Unary operate row by row; Reduce row aggregates multiple fields in one row; Cumulative/Window depend on row ordering and windows; Row index reflects position, not business quantiles.

A trustworthy pipeline is **valid queries → matching entity/time/unit → clean Join/transforms → valid calculation → explicit null/0 handling → accurate field options → proper visualization → readback verification**. With Prometheus, respect counter resets and histograms; with Loki, separate log lines from requests; with Tempo, respect trace/span trees and sampling bounds.

**A calculated field is complete only when responders can trace back to its operands, hand-verify a row, recognize missing data, and cross-check the same query in Explore/Inspect.**

## References

- [Grafana Docs — Transform data / Add field from calculation](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): Binary, Unary, Reduce row, Cumulative, Window, Row index modes; Alias, Replace all fields.
- [Grafana Learning Path — Create an Add field from calculation transformation](https://grafana.com/docs/learning-paths/data-transformation/add-field-from-calculation/): creating calculated fields in the panel editor.
- [Grafana Docs — Panel inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): Inspect Data/Query and output verification.
- [Prometheus Docs — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): arithmetic and label-based vector matching.
- [Prometheus Docs — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`.
- [Grafana Loki Docs — Metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/): log `rate` and `count_over_time`.
