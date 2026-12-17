# Transformations Process Returned Data to Fit Display Requirements

A Prometheus query returns three time series: requests per second, 5xx errors per second, and p95 latency. An on-call engineer wants a **Table** with one row per service and columns for **RPS**, **error rate (%)**, and **p95 (ms)**. However, the data returned from the query may be structured as multiple **data frames**, have a `service` label, have timestamps that do not align exactly, and have fields carrying different units. Simply switching the visualization from **Time series** to **Table** does not guarantee an accurate table.

In Grafana, **transformations** filter, organize, reshape, join, and perform calculations on **returned query results** to produce data frames suitable for the panel. Transformations do not replace the measurement source: they only operate on **the samples and fields already present in the query results**.

This lesson belongs to the **Data Transformations** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Learners design dashboards that query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible data sources, using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze system incidents.

> **Principle:** Define the operational question and the required display data structure **first**, then design the query and minimal transformation chain. If the query uses the wrong unit, a join duplicates rows, or telemetry is missing samples, a polished table can still lead to the wrong conclusion.

## 1. Learning Objectives

After completing this lesson, learners can:

1. Explain the flow **data source → query result/data frames → transformations → field options/overrides → visualization**.
2. Identify the components of a **data frame**: fields, field types, values, labels, timestamps, and metadata.
3. Choose the appropriate transformation for a question: **filtering, renaming, type conversion, splitting/merging series, field calculation, joining, grouping, reducing**.
4. Predict and test the impact of **transformation order**.
5. Distinguish **backend aggregation** (PromQL/LogQL/SQL) from **panel-level computation**.
6. Prepare valid data for **Time series, Table, Stat/Gauge, Pie, and State timeline**, and understand the limitations when displaying logs/traces.
7. Use **Explore, Query inspector, Inspect → Data, and the transformation debugger** to compare input and output at each step.
8. Detect errors involving units, nulls, mismatched timestamps, 1-to-n joins, missing series, dropped labels, and mismatched field selections.
9. Evaluate performance cost, access permissions, and reproducibility after Save/provisioning.

## 2. Data Frames Are the Data Unit That Grafana Transforms

Grafana represents query results as **data frames**. A frame contains **fields**; each field has a name, data type, and sequence of values. A numeric field can have its own **labels** and metadata. A query can return **one or more frames**, depending on the data source, query mode, and result format.

Example of a simple Time series frame:

| Time | requests_per_second |
|---|---:|
| 10:00 | 100 |
| 10:01 | 110 |
| 10:02 | 95 |

Another source might return multiple series with labels:

```text
series 1: Value {service="checkout", environment="production"}
series 2: Value {service="payment",  environment="production"}
```

And a compatible SQL query might return a table:

| service | requests | errors |
|---|---:|---:|
| checkout | 12000 | 120 |
| payment | 8000 | 40 |

All of these are valid data, but they have **different structures**. You cannot assume that a panel will automatically interpret each type the same way.

### 2.1. Important Field Types

| Field Type | Example | Display Role |
|---|---|---|
| **Time** | UTC Timestamp | X-axis of Time series or timestamps on State timeline |
| **Number** | 48.2; 0.05; 1048576 | Numeric charts, thresholds, calculations |
| **String** | `checkout`, `ERROR`, `trace_id` | Group names, states, IDs, log content |
| **Boolean** | `true`, `false` | Rule-based status |
| **Labels/metadata** | `service=checkout`, `pod=a` | Distinguishing series and grouping |

A numeric column stored as a **string** can cause calculations to fail. Conversely, a `trace_id` column consisting of hexadecimal characters is an **ID** and must not be cast to a number, as doing so can lose its identifier integrity.

### 2.2. Wide, Long, and Multiple Frames

**Wide:**

| Time | checkout_rps | payment_rps |
|---|---:|---:|
| 10:00 | 100 | 60 |
| 10:01 | 90 | 70 |

**Long:**

| Time | service | rps |
|---|---|---:|
| 10:00 | checkout | 100 |
| 10:00 | payment | 60 |
| 10:01 | checkout | 90 |
| 10:01 | payment | 70 |

**Multiple frames:**

```text
Frame A:
  Time | Value
  ...
  labels: service=checkout

Frame B:
  Time | Value
  ...
  labels: service=payment
```

These three shapes can express the same concept, but transformations such as **Labels to fields, Partition by values, Prepare time series, and Join by field** handle them differently. Do not pick a transformation just because its name sounds familiar; verify the **input shape** in the editor/Inspect view.

## 3. Where Do Transformations Fit in the Pipeline?

```mermaid
flowchart LR
    A["Prometheus / Loki / Tempo / SQL"] --> B["Query A, B..."]
    B --> C["Original data frames"]
    C --> D1["Transformation 1"]
    D1 --> D2["Transformation 2"]
    D2 --> D3["Transformation N"]
    D3 --> E["Field options / overrides"]
    E --> F["Time series / Table / Stat / Pie..."]
    B --> Q["Query inspector"]
    D1 --> X["Debug input/output"]
    D2 --> X
    D3 --> X
    F --> I["Inspect → Data"]
```

According to Grafana documentation, **transformations are applied in the order they appear**; the output of the previous step is passed to the next step. Order can determine correctness because a **Reduce** step that removes the time dimension prevents a subsequent Join by Time from having the same input data.

### 3.1. Distinguishing the Four Processing Layers

| Layer | Question | Example | Common Misconception |
|---|---|---|---|
| **Backend query** | What data should be retrieved/aggregated? | PromQL `rate()`, LogQL `count_over_time()`, SQL `GROUP BY` | Not all computations can be replaced by transformations |
| **Grafana panel transformation** | How should the result shape be reshaped? | Join, Filter fields, Group by, Reduce | Does not generate missing source data |
| **Field options/overrides** | How should fields be formatted, colored, and linked? | Unit, thresholds, value mappings, data links | Setting a unit does not fix measurement semantics |
| **Visualization** | How should users view the data? | Time series, Stat, Table, Pie | Selecting a panel does not guarantee a suitable data shape |

For example, selecting the `milliseconds` unit for a result of `0.3` seconds **does not make** the query return 300 ms. You must use the exact original unit and appropriate field unit formatter, or explicitly convert the value in a verified query/transformation.

### 3.2. Transformations Do Not Replace Ingestion or Access Control

- If an exporter fails to collect a metric, Grafana cannot transform missing data back into samples.
- If Loki fails to receive logs due to a broken agent, a Group by transformation cannot recreate log lines.
- If Tempo only retains sampled traces, transformations cannot reconstruct every unrecorded request.
- Transformations do not allow bypassing **data source or tenant permissions**; do not use Filter fields as a security mechanism for data that viewers are not authorized to query.
- Some tools or alerting engines have **separate query/expression pipelines**; do not assume panel transformations execute during alert evaluation or write back to the backend.

## 4. Choosing Transformations by Practical Question

| Question to Solve | Typically Suitable Transformation | What to Verify |
|---|---|---|
| Show only a few useful fields | **Filter fields by name** | Does it drop a field needed later? |
| Keep only rows matching value conditions | **Filter data by values** | Are nulls/other types dropped unintentionally? |
| Reorder, hide, or rename columns | **Organize fields by name** | Is the input a suitable single query/frame? |
| Rename fields by pattern | **Rename by regex** | Do names still match overrides/data links? |
| Turn time series labels into columns | **Labels to fields** | Does it create extra fields, duplicate timestamps, or merge? |
| Create a numeric field from two fields | **Add field from calculation** | Do both values share the same unit and key/time? |
| Aggregate rows by category | **Group by** | Does the aggregation function match the semantics? |
| Combine results with a common key | **Join by field** | Are there 1-to-n joins, dropped rows, or timestamp skew? |
| Results with the same structure need merging | **Merge series/tables** | Does merging on shared fields duplicate or drop rows? |
| Summarize each series into a single number | **Reduce** | Does Last, Max, Mean, or Total fit the question? |
| Convert numbers stored as strings to numbers | **Convert field type** | Parse errors, decimals, timezone, null? |
| Extract JSON fields from text | **Extract fields** | Are schema and field paths consistent? |
| Split each category into separate series/frames | **Partition by values** | How do series count/cardinality and field names change? |
| Select the first few rows/fields | **Limit / Sort by** | Does Top N hide important cases? |

Transformation names and options can vary across Grafana versions. This table helps you choose based on **desired input and output**, without requiring you to apply all of them.

## 5. Workflow in the Panel Editor

1. Open a dashboard with Edit permissions, select the target panel, and enter **Edit**.
2. In the **Queries** section, run a query already verified in Explore; note the data source, labels, and time range.
3. Switch to **Transformations** and add a transformation.
4. Check the **preview or Table/Inspect** before and after applying the transformation.
5. If additional steps are needed, add them to the chain and **place them in the right order**.
6. Use the **debug transformation** capability to inspect the input/output of each step when supported by the UI.
7. Temporarily **disable/enable** individual transformations to locate the step causing discrepancies; do not rush to delete them.
8. Once the data frame is right, configure **Standard options, field overrides, units, thresholds, and data links**.
9. Choose the appropriate visualization; re-read values in the tooltip and in Table data view.
10. **Save the dashboard**, reload, and confirm that queries, transformations, and field options remain intact.

Some versions also provide a capability to **filter transformations by query/ref ID** when a panel has multiple queries. Verify whether it still takes effect after transformations that have already combined results from multiple queries.

### 5.1. Start from a Lab Copy

If a production dashboard is actively used by on-call engineers, test transformations on a **copy or staging environment**. A transformation that drops the `service` field or turns null into 0 can produce misleading reports without displaying an obvious error.

### 5.2. Document Transformations as a Testable Pipeline

```text
Input:
  Query A → RPS by service
  Query B → Error RPS by service

1. Normalize field names/labels
2. Join by service and Time where appropriate
3. Calculate error_pct = 100 * errors_rps / total_rps
4. Filter/rename/reorder columns
5. Unit + threshold + visualization
```

If step 2 produces the wrong row count, step 3 can still compute a "clean-looking" number. Therefore, each step needs **correctness conditions and an expected output table**.

## 6. Transformation Order Determines the Result

Suppose there are three data points:

| Time | RPS |
|---|---:|
| 10:00 | 100 |
| 10:01 | 200 |
| 10:02 | 300 |

### 6.1. Reduce Before or After Time-Based Operations?

If you apply **Reduce → Mean** first, you get a single representative value of **200 RPS** and typically **no longer have the Time field** in the reduced output. You cannot subsequently pick the 10:01 point by filtering Time on the original series, because the time dimension is gone.

If you apply **Filter data by values** first to keep only the 10:01 row, and then Reduce → Mean, the result is **200**, but it **represents a single point in time** rather than the average of three points.

If you filter the two rows 10:00 and 10:01 before Reduce, Mean becomes **150**. The same transformation with **different order or input datasets** produces a different measurement.

### 6.2. A Non-Commutative Example

```text
A: [100, 200, 300]

Filter RPS >= 200 → [200, 300]
Reduce Mean      → 250

Reduce Mean      → 200
Filter RPS >= 200 → 200

250 != 200
```

The two pipelines are not equivalent. With production data, order can also change **denominators, units, series counts, nulls, and labels**.

### 6.3. When Should Reduce Be Used?

Reduce is typically useful for:

- **Stat:** a current value such as Last or Last non-null as defined.
- **Gauge/Bar gauge:** one value per service/instance.
- **Summary Table:** one row per series with Last, Min, Max, or Mean.
- **Aggregate reports:** needing a single summary number after confirming statistical rules.

**Do not use Reduce arbitrarily before Time series or State timeline** if you need to read history over time.

Note: **Reduce → Total** sums the input values of the field; it **does not integrate** request rate over time to produce total requests, nor does it turn an average of percentiles into the percentile of the larger set.

## 7. Filtering and Organizing Fields: Small Actions, Easy Loss of Context

### 7.1. Filter Fields by Name

Suppose an SQL query returns:

| timestamp | service | rps | error_pct | trace_id | debug_payload |
|---|---|---:|---:|---|---|
| 10:00 | checkout | 100 | 2 | abc123 | ... |
| 10:01 | payment | 70 | 0.5 | def456 | ... |

An on-call Table only needs `timestamp, service, rps, error_pct`; **Filter fields by name** can be used to keep those four fields.

**Risk:** if you intend to use `trace_id` for a data link to Tempo, dropping this field too early can leave the link without a value. Depending on the panel/data link type, keep the field in the data frame and **hide its display in a controlled manner** if it still needs to be referenced.

### 7.2. Organize Fields by Name

This transformation lets you **rename, hide/show, and reorder columns**, which is useful for Tables. Grafana documentation notes that **Organize fields by name** is intended for data from a **single query** under normal conditions; with multiple queries, normalize/merge the data appropriately first or choose another approach.

Example:

```text
rps               → Requests/s
error_pct         → 5xx errors (%)
timestamp         → Time
debug_payload     → hide
```

Renaming only makes the table easier to read; **it does not change the unit of the values**. After renaming, review **field overrides** and **data links** if they match by name.

### 7.3. Rename by Regex

When a panel has many fields with repeated prefixes, regex renaming can reduce legend noise:

```text
Before:
checkout.requests.rate
payment.requests.rate

After:
checkout RPS
payment RPS
```

Test the regex on at least one case that **should not be renamed**. If a pattern is too broad, it can mistakenly rename an error percentage to RPS. Do not use display names as a way to "normalize" metrics when the underlying query still carries a different quantity.

### 7.4. Filter Data by Values

Unlike filtering **columns**, this operation filters **rows** by field values. For example, keep only services whose error ratio exceeds a threshold.

However:

- Rows with null may be handled differently from rows with 0.
- Filtering by error ratio may drop services with missing data, making the Table look as though all remaining services are healthy.
- Selecting "only errors > 5%" is suitable for an **investigation focus table**, but the title must state "Services with error ratio >5%", not call it a list of all services.
- If alerting is required, panel transformations do not automatically create a Grafana Alerting rule.

## 8. Labels to Fields, Partition by Values, and Reshaping Data

### 8.1. Labels to Fields

Suppose Prometheus returns two time series:

```text
Time   Value {service="checkout"}
10:00  100
10:01  120

Time   Value {service="payment"}
10:00  60
10:01  75
```

An appropriate **Labels to fields** configuration can produce:

| Time | checkout | payment |
|---|---:|---:|
| 10:00 | 100 | 60 |
| 10:01 | 120 | 75 |

This shape is useful for:

- Comparing services as columns in a Table.
- Computing a total field when **the series share the same unit, non-overlapping populations, and time alignment**.
- Applying field overrides by final field name.

However, **there is no guarantee that all series share the same timestamps**. Actual output may contain nulls at unaligned points. Additionally, labels can collide after dropping dimensions; two series with different `cluster` values but the same `service` should not be merged into one if the goal is per-cluster visibility.

### 8.2. Partition by Values

A long table:

| Time | service | RPS |
|---|---|---:|
| 10:00 | checkout | 100 |
| 10:00 | payment | 60 |
| 10:01 | checkout | 120 |
| 10:01 | payment | 75 |

You can use **Partition by values** or another normalization method supported by the data source/plugin to split by `service`, producing corresponding series/frames.

Verify:

1. Does each row belong to the right service/group?
2. Does a single service have multiple rows at the same timestamp?
3. Are output names/labels stable when a new service is added?
4. After partitioning, does the panel produce too many series, hurting readability or increasing render cost?

### 8.3. Reshaping Data Must Preserve Label Semantics

In a multi-cluster system, pivoting only by `service` can merge:

```text
service=checkout, cluster=a
service=checkout, cluster=b
```

into a single `checkout` column. If those are two independent workloads, keep the `cluster/service` key or aggregate intentionally. A transformation that changes **shape** can unintentionally change the **unit of observation**.

## 9. Join by Field: Combining Data Does Not Mean Combining Correctly

**Join by field** uses a common field to combine multiple results. It is useful when a Table needs metrics from different queries, but it has many pitfalls.

Suppose the data has been shaped into tables keyed by `Time` for a fixed service:

**Query A — traffic:**

| Time | RPS |
|---|---:|
| 10:00 | 100 |
| 10:05 | 80 |
| 10:10 | 0 |

**Query B — errors:**

| Time | Errors/s |
|---|---:|
| 10:00 | 2 |
| 10:05 | 4 |
| 10:10 | 0 |

If joined by `Time` and timestamps match point-for-point, the post-join Table is:

| Time | RPS | Errors/s |
|---|---:|---:|
| 10:00 | 100 | 2 |
| 10:05 | 80 | 4 |
| 10:10 | 0 | 0 |

From this table, you can calculate an error-rate field when the denominator is positive.

### 9.1. Inner vs. Outer Join

Suppose Query B has skewed timestamps:

| Time | Errors/s |
|---|---:|
| 10:00 | 2 |
| 10:06 | 4 |
| 10:10 | 0 |

If joining on `Time` requires an **exact match**:

- **Inner join** keeps only keys present on both sides, such as 10:00 and 10:10.
- **Outer join** may keep both 10:05 and 10:06, creating nulls on the missing side.
- Exact behavior depends on the join mode and plugin/version.

Key takeaway: **10:05 is not automatically equivalent to 10:06**. Do not fix this by filling 0 when a metric is missing. You may need to standardize **query evaluation step, time buckets, and time range**, or compute the ratio directly in the backend.

### 9.2. 1-to-n Joins Duplicate Data

Example:

**Table A:**

| service | rps |
|---|---:|
| checkout | 100 |

**Table B:**

| service | pod | health |
|---|---|---|
| checkout | pod-a | UP |
| checkout | pod-b | UP |

Joining by `service` can create **two rows** carrying RPS=100:

| service | rps | pod |
|---|---:|---|
| checkout | 100 | pod-a |
| checkout | 100 | pod-b |

If you then run `sum(rps)`, you get **200** instead of 100. This is a **duplication error caused by a non-unique join key**, not an actual increase in throughput.

Remediation:

- Choose a key at the right granularity, e.g., `service+pod` if each metric is per pod.
- Aggregate B into one row per service before joining **if semantically valid**.
- Keep A at the service level and B at the pod level in **two separate panels** if they cannot be summed.
- Compare **row counts and totals** before and after the join.

### 9.3. Joining Across Multiple Data Sources Requires Extra Checks

You might want to join Prometheus RPS with Loki logs/s. The two queries can have:

- Different sampling/collection cadences.
- Different time buckets or evaluation steps.
- Late-arriving events in Loki.
- Label `service` in Prometheus versus `service_name` in Loki.
- Different retention or tenants.

A technically successful join **does not prove that two values share the same semantics**. In particular, **logs/s is not automatically equivalent to request errors/s**: one request can emit multiple logs or none at all.

## 10. Add Field from Calculation: Accurate Only When Keys and Units Match

Grafana supports **Add field from calculation** to derive a field from numeric fields. Supported modes may include **Binary operation, Reduce row, Unary operation, Cumulative functions, and Window functions**, depending on version.

Example joined table:

| Time | RPS | Errors/s |
|---|---:|---:|
| 10:00 | 100 | 2 |
| 10:05 | 80 | 4 |
| 10:10 | 0 | 0 |

To calculate the HTTP error percentage:

\[
\text{Error ratio (\%)}=100\times\frac{\text{Errors/s}}{\text{RPS}}.
\]

Expected output:

| Time | RPS | Errors/s | 5xx ratio (%) |
|---|---:|---:|---:|
| 10:00 | 100 | 2 | 2 |
| 10:05 | 80 | 4 | 5 |
| 10:10 | 0 | 0 | **undefined** |

For the 10:10 row, `0/0` **does not equal 0%**. You must define a No Data/zero-traffic policy and display it appropriately.

### 10.1. Illustrative Calculation Pipeline

```text
Query A: Request RPS
Query B: HTTP 5xx RPS
       ↓
(Align time/labels for the same service)
       ↓
Join by field (Time)
       ↓
Add field from calculation:
  error_ratio = errors_rps / requests_rps
       ↓
Add field from calculation:
  error_ratio_pct = error_ratio * 100
       ↓
Filter / Organize
       ↓
Unit: Percent (0–100), SLI-aligned thresholds
```

Depending on the UI, you can create a new field from two fields using **Binary operation**, then multiply by 100 in a subsequent calculation; or compute the ratio in the backend. Do not assume the editor accepts arbitrary multi-level algebraic expressions in a single box like SQL.

### 10.2. Backend Computation Is Often Preferable for Multi-Series SLIs

In Prometheus, with appropriate counters and labels, you can compute directly:

```promql
100 *
sum by (service) (
  rate(http_server_requests_total{
    environment="production",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_server_requests_total{
    environment="production"
  }[5m])
)
```

This example assumes the metric and labels are instrumented as shown. When numerator and denominator share the same definition, computing the ratio in the backend avoids joining results that may have been **resampled or transformed** differently in Grafana.

However:

- If the 5xx counter has no series, the numerator may be absent rather than automatically 0.
- A 0 or missing denominator produces a result unsuitable for labeling healthy.
- The ratio must preserve the same window, labels, and scope.
- Metric names and status labels can differ across applications.
- With histogram percentiles, you cannot average p95 values and call it the p95 of the entire request set.

### 10.3. Window/Cumulative Functions Differ from Rate and Counter Increase

A **Window function** transformation can compute a moving average over **returned points**. It is not equivalent to PromQL `rate()` computed from **raw counter samples in the backend**.

- Panel Window Mean generally uses the queried input values according to the configured row count/window condition.
- PromQL `rate(counter[5m])` accounts for counter resets and sample timestamps within the window.
- `increase(counter[1h])` estimates the counter increase over a window.
- Cumulative Total on rate data can produce a sum with mismatched units if time is not handled properly.

Therefore, do not replace `increase()` with Reduce Total over RPS points expecting "total requests."

## 11. Group by: Aggregating Rows Requires a Grouping Unit

Suppose an SQL source or parsed log table returns:

| service | status | requests |
|---|---|---:|
| checkout | 200 | 900 |
| checkout | 500 | 20 |
| payment | 200 | 500 |
| payment | 500 | 10 |

If the goal is total requests per service, you can **Group by service** and **Sum requests** (depending on the chosen format/aggregation):

| service | total_requests |
|---|---:|
| checkout | 920 |
| payment | 510 |

However, distinguish between:

- **Group by in Grafana** aggregates **the rows already received by the panel**.
- **`sum by(service)` in PromQL** aggregates time series in the backend at each evaluation timestamp.
- **SQL `GROUP BY`** typically executes before Grafana receives the data.

The choice depends on the data source, cardinality, result size, and aggregation scope. For large datasets, **push appropriate aggregations down to the backend** whenever possible to reduce transfer volume and render load.

### 11.1. Duplicate Data Makes Group by Wrong

If each request emits two log events and you Group by row count, you may count **two rows for one request**. If an SQL JOIN duplicates records, summing in Grafana merely sums the duplicated rows and cannot fix the source bias.

Before using Group by, confirm **what unit a single row/series represents** and which columns are genuinely **additive**.

### 11.2. Do Not Arbitrarily Group by Quantiles

Per-pod p95 latency values cannot simply be summed or averaged into a service-wide p95. You need proper distribution/histogram data in the backend to compute a global percentile.

Similarly, per-pod error ratios must be **weighted by the denominator** to obtain the error ratio across all requests—do not use `avg(error_ratio_pct)` when pods receive different traffic volumes.

## 12. Extract Fields and Convert Field Type for Logs/JSON

Structured Loki log:

```json
{
  "timestamp": "2026-12-08T03:10:00Z",
  "service": "checkout",
  "level": "ERROR",
  "latency_ms": "230",
  "trace_id": "9b08a82b7b754b1dbdd0c19ff1d04af2",
  "message": "payment gateway timeout"
}
```

Depending on the Loki data source, query parser, and panel data frame, fields may appear as **log line text** or already parsed into fields/labels.

### 12.1. Parse Logs Before Building a Table

In Loki Explore, an example LogQL query:

```logql
{service_name="checkout"} | json | level="ERROR"
```

This query filters **log lines**; it does not automatically return a numeric time series for Time series/Gauge. To build a **Table**, you can use parsed fields or **Extract fields** where the data frame contains suitable JSON text; verify in practice because Logs data does not look like a standard JSON table across all panels and versions.

Desired table after parsing:

| Time | service | level | latency_ms | trace_id |
|---|---|---|---:|---|
| 03:10 | checkout | ERROR | 230 | 9b08... |

### 12.2. Convert Field Type: Parsing Differs from Unit Conversion

If `latency_ms` is the string `"230"`, Convert field type → Numeric can turn it into the number 230. However:

- Type conversion **does not convert 230 ms into 0.23 seconds**.
- Strings like `"230 ms"` may not parse as valid numbers in every format.
- Values such as `"N/A"` or null need an explicit handling policy.
- `trace_id` must remain a full string to avoid losing digits/characters during conversion.
- Log timestamps may carry a timezone; parsing the wrong timezone causes misaligned joins.

After conversion, apply **Unit: milliseconds** for the 230 ms value if the field represents that quantity. If you want seconds, convert the **actual value** by dividing by 1000 and updating the unit/field name accordingly.

### 12.3. To Count Error Logs, Use a LogQL Metric Query

Example:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout"} | json | level="ERROR" [5m]
  )
)
```

This returns the count of **matching log lines within the 5-minute window**. If you need logs/second, use `rate()` in LogQL. Again, the number of error logs **does not automatically equal** the number of failed requests because one request can emit multiple logs or none.

Use Grafana Transformations after this query to **organize series, name groups, pick the last value, or build a Table** where appropriate; do not change count semantics into a request ratio without a valid denominator.

## 13. Tempo and Trace Data: Do Not Force Traces into Time Series via Transformations

Tempo stores **traces and spans**, which have parent–child relationships, timestamps, and attributes. A trace waterfall can be displayed in the Trace view; it is **not** a standard numeric time-series data frame that can be directly joined with RPS and plotted as two lines on a Time series panel.

### 13.1. Distinguishing Three Result Types

| Result | What Can You Do in Grafana? | What Not to Infer |
|---|---|---|
| **Trace search results** | Search traces, filter, open specific traces | Do not assume it covers every request across the system |
| **Trace view with spans** | Read latency, errors, and parent-child relationships | Do not treat it as continuous service health status |
| **Span/TraceQL metrics when backend supports** | If returning numeric series, use Time series/Stat/Table after checking units | Do not treat sampled counts as full traffic without verifying sampling |

Example TraceQL query for traces by service:

```traceql
{ resource.service.name = "checkout" }
```

This query does not automatically produce a `requests_per_second` table. To obtain span-based metrics, you need a query/metrics pipeline supported by your Tempo deployment and version; check sampling, retention, attributes, and units.

### 13.2. Using Transformations to Build a Trace Investigation Table

If a **compatible source** already returns a table containing `trace_id`, `service`, `duration_ms`, and `error`, you can:

1. Filter fields to keep the readable columns.
2. Convert field type for duration if it is a valid string.
3. Sort by `duration_ms` to inspect slow requests.
4. Use a **data link** on `trace_id` to open Tempo.
5. Set the right unit and verify raw values in Inspect.

However, if the table only contains **sampled traces**, do not title it "Top 100 slowest production requests" without noting sampling limitations. Some truly slow traces may not be present in the collected set.

## 14. Choosing a Visualization Based on the Final Data Shape

| Visualization | Target Data Shape | Potentially Useful Transformations | What to Avoid |
|---|---|---|---|
| **Time series** | Time field + one or more numeric fields over time | Labels to fields, Prepare time series, filter | Reduce dropping Time, converting Time to string |
| **Stat** | One representative number or one meaningful number per series | Reduce Last/Max/Mean depending on goal | Confusing Last with Max, turning No data into 0 |
| **Gauge/Bar gauge** | Numeric values with clear Min/Max range | Reduce, Group by, Organize | Inconsistent 0–1 vs. 0–100 units/ranges |
| **Table** | Rows/columns with clear names, types, and keys | Join, Group by, Organize, Convert | 1-to-n joins, filtering out needed fields, name collisions |
| **Pie chart** | **Non-overlapping** parts of a positive total | Group by category, appropriate Reduce | Using Total of multiple RPS points as total requests |
| **State timeline** | Time/state series or start/end intervals | Convert field type, prepare/pivot data | Connecting nulls as UP or extending states indefinitely |
| **Status history** | Discrete state samples over time | Normalize time/state fields | Merging samples in a way that hides sampling density |
| **Logs/Explore** | Log lines with timestamp, labels, and text | Extract/filter on compatible data frames | Treating raw log lines as numeric metrics without proper query |
| **Trace view** | Trace/span structure | Appropriate Tempo query | Stripping span relationships to force-plot as a metric data frame |
| **Node graph** | Edges `id/source/target`, optional nodes | Join, Rename, Organize matching schema | Inferring edges from co-occurring service names without evidence |

### 14.1. A Valid Calculation Does Not Guarantee a Valid Final Panel

If the output is `0.98`, the viewer needs to know whether it represents:

- 98% CPU utilization (0–1 data).
- 0.98% error ratio.
- 0.98 seconds latency.
- 98% availability.
- A dimensionless index.

**Transformations only produce fields and values**; assigning **units and semantics** must still be verified against the query and metric definitions.

## 15. Debugging the Pipeline Systematically

### 15.1. Explore: Check the Source First

Open **Explore** with the right data source and run the query on its own to answer:

- Does the query have syntax errors, timeouts, or permission issues?
- Are the time range, tenant, and environment right?
- What fields and labels are in the data frame?
- What unit do the counter, gauge, or rate values have?
- Are any series missing due to filters?

Do not start by changing the visualization before the query returns valid data.

### 15.2. Query Inspector: Inspect the Actual Request

In the panel, open **Inspect → Query / Query inspector** depending on version:

- The query text or request sent to the backend.
- Interpolated variables, if shown by the UI.
- Instant/Range mode, time range, interval/step.
- Response errors, latency, and returned data.
- Ref IDs of Query A/B.

**Query inspector** reveals the query layer, whereas the **transformations debugger/Inspect Data** reveals the transformation layer. The two tools answer different sets of questions.

### 15.3. Debug Each Transformation

Per Grafana documentation, transformation steps in the panel editor can provide **debug input/output** and a **disable** toggle to isolate issues.

Workflow:

1. Confirm the output of Query A/B before transformations.
2. Enable each transformation in order.
3. For each step, inspect frame/field/row counts, names/types/labels, and sample values.
4. Note what changed compared to the input.
5. If the output is wrong, disable that step to see where the error begins.
6. Reorder steps **only after understanding** the dependencies between them.
7. Once the pipeline is right, check overrides and the visualization.
8. Save/reload and re-test edge cases.

### 15.4. Inspect → Data: Inspect the Final Data

**Inspect → Data** typically shows the panel data after transformations; field options/overrides are **not necessarily** applied in raw view. In supported versions, you can toggle formatted vs. unformatted view/export and select the result set when multiple queries exist.

Record:

| Criterion | What to Verify |
|---|---|
| **Frames** | How many frames exist after the pipeline? |
| **Fields** | Are names/types/labels accurate? |
| **Rows** | Did the row count change unexpectedly? |
| **Time** | Timestamp type, timezone, and alignment |
| **Null** | Caused by missing backend samples or by join/filter? |
| **Units** | What do the raw values represent? |
| **Group/aggregate** | Were totals multiplied, divided, or dropped? |
| **Links/overrides** | Do matchers/field references still apply accurately? |

If intermediate outputs cannot be viewed in your version, try **disabling transformations one by one in a panel copy** and reading the results sequentially.

### 15.5. A Quick Diagnostic Flowchart

```mermaid
flowchart TD
    A["Panel shows wrong result or No data"] --> B{"Explore/query returns valid data?"}
    B -->|No| C["Fix query, data source, labels, permissions, time range"]
    B -->|Yes| D{"Input data frames have right type/shape?"}
    D -->|No| E["Fix query format or apply valid parse/convert"]
    D -->|Yes| F["Debug each transformation in order"]
    F --> G{"Which step breaks rows/fields/values?"}
    G -->|Join| H["Check keys, join type, time alignment, 1-n"]
    G -->|Reduce/Group| I["Check aggregation function and units"]
    G -->|Filter/Rename| J["Check dropped fields, names, and metadata"]
    G -->|Calculation| K["Check zero denominator, units, nulls"]
    H --> L["Final Inspect Data"]
    I --> L
    J --> L
    K --> L
    L --> M{"Data right, display still wrong?"}
    M -->|Yes| N["Check panel type, unit, override, threshold, link"]
    M -->|No| O["Save, reload, verify"]
    N --> O
```

## 16. Common Errors and How to Detect Them

| Symptom | Common Cause | Priority Check |
|---|---|---|
| Table row count doubles | One-to-many join on a non-unique key | Check keys and row counts before/after |
| Time series loses Time | Reduce applied too early or invalid Convert field type | Check transformation output right before panel |
| Error rate is blank | Numerator has no series, mismatched labels, zero denominator | Compare PromQL and source tables |
| Stat shows green 0% with no traffic | Fill null=0, wrong value mapping, 0/0 division | Inspect raw Data and No data policy |
| Labels are missing | Group/Join/Organize dropped identifying fields | Compare label/field lists before/after |
| One service is summed across multiple clusters | Aggregation keeps only service, drops cluster | Preserve proper environment/cluster/service keys |
| Pie chart is always 100% after Top N | Filtering out groups changed the denominator | Compare slice sum to source total |
| Values drop/spike unexpectedly after Group by | Sum of rates, percentiles, or duplicate rows | Verify additivity |
| Logs count shown as requests/s | Swapped LogQL count→rate or wrong unit override | Check query and units |
| Tempo link loses trace ID | Filter/Organize/Reduce dropped the field | Check field reference and URL |
| Percentage field displays bytes | Override matcher targets old name/broad regex | Check fieldConfig and final field names |
| Transform does not run on Query B | Filter by query/ref ID, ref ID changed | Check ref IDs and transformation filter |
| Debug shows unexpected input | Previous step altered the result | Check pipeline order |
| Results differ on every refresh | Relative time range, changing options/labels | Fix absolute range and variables |
| Query is slow when joining multiple sources | Returning too many rows/series before transforming | Push filtering/aggregation down to backend |
| Dashboard looks fine to author, blank for others | Different data source/tenant permissions, variable defaults | Test with a Viewer account |

## 17. Preserving Accuracy and Performance

### 17.1. Do Not Use Transformations to Hide Missing Data

Distinguish:

- **0**: a valid numeric value confirmed by the backend/calculation.
- **null**: a field has no value at a given row/timestamp.
- **No series**: the query returned no matching series.
- **Query error**: data cannot be trusted for conclusions.
- **No events**: may be normal behavior for Loki/tracing, but does not automatically equal a healthy system.

Replacing null with 0 can make an error-ratio panel look green when the metric pipeline is down. Only use fill operations with a **clear business rule and verified full source collection**.

### 17.2. Preserve Units Through the Pipeline

An example flowing through multiple transformations:

```text
Prometheus:
  http_request_duration_seconds_bucket
       ↓ rate()/histogram_quantile()
  p95 latency (seconds)
       ↓ Add calculation × 1000
  p95 latency (milliseconds)
       ↓ Unit = milliseconds
  Panel Table / Time series
```

If you omit the × 1000 step while naming the field `latency_ms` and setting unit milliseconds, the chart is wrong. If you multiply by 1000 twice, the values are 1,000 times larger than reality.

Explicitly document units at **queries, intermediate fields, and field options**, especially for bytes/MiB/GiB, seconds/ms, 0–1 ratios/0–100 percentages, and counts/rates.

### 17.3. Push Computation to the Backend When Warranted

Transformations process **data already transferred to Grafana**, so if a query returns millions of raw log lines or thousands of series before filtering:

- It consumes network and memory.
- It can hit Max data points limits or timeouts.
- It makes cardinality or n-to-n joins hard to control.
- It easily produces incomplete output because the backend already truncated the results.

Where possible, prefer **query-side filtering/aggregation** (PromQL, LogQL metric queries, SQL aggregates) to return only what is needed. However, do not drop labels/keys required for joins or drill-down.

### 17.4. Panel Transformations Are Not a Canonical Data Store

If multiple dashboards and alerts need **the same SLI formula**, consider defining it in the backend, recording rules, or a shared model instead of manually repeating the formula in multiple panel transformations. Know:

- Who owns the formula?
- Is it tested when labels or time ranges change?
- Does alert evaluation use the same logic?
- Are changes versioned and reviewed?

A transformation living solely inside panel configuration is hard to reuse or reconcile with alerting if each place interprets it differently.

## 18. Dashboard Variables, Ref IDs, and Order Dependencies

### 18.1. Variables Can Change the Set of Fields

For example, when `$service` selects `checkout`, Labels to fields creates a `checkout` column. When `payment` is selected, that column disappears and a `payment` column appears.

A **Filter fields by name** hardcoded to keep `checkout` can leave the panel blank when switching to payment. If using a naming-convention regex, test **both new fields and fields that must not match**.

### 18.2. Ref IDs Can Change After Merge/Join

In modern Grafana versions, some transformations generate a **ref ID** derived from input queries. For instance, merging queries A and B can produce a derived ID. If a query is added/removed or returns no data, the output ref ID can change, causing a subsequent **Filter data by query refId** transformation to miss the right source.

Grafana documentation describes the **ability to set a static ref ID** for certain transformations, such as Merge series/tables, Join by field, Join by labels, Series to rows, and some Reduce modes. Only use this when supported by your UI/version, and ensure IDs are **unique** and follow a durable convention.

### 18.3. Scope Transformations to the Right Query

When a panel has Query A (Prometheus throughput) and Query B (Loki log rate):

- A generic rename can affect fields from both sources.
- A per-query filter can lose effect after a join merges the frames.
- A ratio calculation across numbers from two sources must not be performed unless the metrics share the same entity and definition.
- Data sources, tenants, and access permissions must remain explicit.

Note: **chained transformations form a pipeline**, not independent scripts that can be swapped arbitrarily.

## 19. Provisioning, Field Overrides, and Access Control

A Grafana dashboard can store transformations in panel JSON alongside queries and field configuration. When managing dashboards via files or GitOps/provisioning, treat transformation changes as changes to **display logic and potentially metric logic**.

### 19.1. Conceptual Configuration Fragment

```json
{
  "targets": [
    {"refId": "A"},
    {"refId": "B"}
  ],
  "transformations": [
    {
      "id": "joinByField",
      "options": {
        "byField": "Time",
        "mode": "outer"
      }
    }
  ]
}
```

**This is an illustrative fragment, not complete panel JSON ready for import.** Actual `options` names and shapes vary by Grafana version and join type. After configuring in the UI, use **Inspect → JSON / dashboard export** to see the exact structure saved by your instance.

### 19.2. Reviewing Changes by Pipeline

Before merging a dashboard JSON change, reviewers should verify:

1. Is the transformation order logical?
2. Does any transformation add or drop rows, fields, or labels?
3. Are join keys and cardinality clear?
4. Does reduction still match the Stat/Gauge/Time series intent?
5. Do final field names break overrides or data links?
6. Do thresholds/units still match values after calculations?
7. Is the distinction among zero, null, and No data preserved?
8. Do links to Loki/Tempo preserve the right context?
9. Do data source UIDs, tenants, and permissions work in the target environment?
10. Has Save/reload and readback been verified on the target instance?

Do not treat successful dashboard rendering as the sole proof. Require at least an **input/output value comparison table**.

### 19.3. Data Security

Transformations are **not a security layer** for hiding sensitive fields already queried into the client/panel. If a field contains secrets or personal data, **do not query or permit returning that field in the first place** per policy. Hiding columns in a Table or using Filter fields by name does not replace authorization, access controls, and backend data restrictions.

## 20. Investigation Scenario: 5xx Rate Doubles After a Join

**Context:** The `Checkout Operations` dashboard retrieves RPS and error RPS by service. An engineer adds a pod health table query and joins on `service` to display it in a Table. After the change, total RPS in the table doubles, while the original Prometheus Time series remains unchanged.

### 20.1. Illustrative Input

**RPS from Prometheus:**

| service | rps |
|---|---:|
| checkout | 100 |
| payment | 60 |

**Pod health:**

| service | pod | healthy |
|---|---|---|
| checkout | checkout-a | true |
| checkout | checkout-b | true |
| payment | payment-a | true |

Joining by `service` can create two checkout rows each with RPS=100. A subsequent Group by step sums checkout RPS to **200**.

### 20.2. Step-by-Step Verification

1. Fix the time range and variables; capture the original RPS table from Explore.
2. Check Query inspector: do the queries use the right data sources and labels?
3. Debug the Join transformation: **input rows = 2 + 3**, how many rows and keys are in the output?
4. Note that `checkout` appears twice.
5. Disable Group by/Sum to isolate why RPS increased.
6. Decide the desired granularity: one row per **service** or one row per **pod**?
7. If one row per service, aggregate pod health into **one result per service** before joining using a meaningful rule, such as ready pods vs. expected pods; do not retain duplicated service RPS per pod to sum later.
8. If the goal is per pod, obtain **per-pod** RPS metrics and use the corresponding join key—do not copy service-level RPS onto each pod and label it pod load.
9. After fixing, reconcile total RPS with the original query: 100+60=160, not 260.
10. Save/reload, test multi-service variables and No data conditions.

**Conclusion:** The Join technically performed a valid match on the `service` key, but the output had **the wrong unit of analysis**. You must fix the key/aggregation, not just change Table units or colors.

## 21. Lab Exercise: From Raw Query to a Panel with a Valid Data Frame

### Lab Prerequisites

Access to Grafana with permissions to edit a **test** dashboard and an authorized Prometheus data source. Loki/Tempo are optional extensions if the backend collects logs/traces. Metric and label names in the examples are hypothetical; verify them in Explore.

### Part A — Identifying Data Frames

1. Open Explore and run a PromQL query returning multiple series by service, such as `up` or `rate(http_server_requests_total[5m])` if the metric exists.
2. Switch between Table and Time series views to inspect frames, fields, timestamps, and labels.
3. Record field types, units, series counts, and first/last values.
4. Create a Time series panel from the result without adding transformations yet.
5. Open Query inspector to view the query request and time range.
6. Open Inspect → Data and save a "before" table.

### Part B — Filtering, Renaming, and Reshaping

1. Add **Labels to fields** if the multi-series source has suitable labels.
2. Inspect fields after this step, especially service/cluster names and nulls.
3. Test **Filter fields by name** to keep only required columns; explain which fields were dropped.
4. Add **Organize fields by name** when the input is compatible, renaming and reordering columns.
5. Re-check field overrides/units and data links if present.
6. Reverse the transformation order in a lab copy and note what changes; then restore the right order.

### Part C — Join and Calculation

1. Prepare two queries with the same **service and time alignment**: one for RPS and one for errors/s (using real metrics or provided lab data).
2. Write down the expected table containing Time, RPS, and Errors/s.
3. Add **Join by field** on the appropriate key; check Inner/Outer modes if supported by the UI.
4. Use **Add field from calculation** to compute the ratio then ×100, or use a backend ratio query for comparison.
5. Verify 100 RPS and 2 errors/s yield 2%; 80 RPS and 4 errors/s yield 5%.
6. Test RPS=0 and errors=0; the result must be treated as **undefined**, not defaulted to 0%.
7. Test misaligned timestamps and note nulls after the join; do not fill 0 without an explicit rule.

### Part D — Reduce, Group, and Panel Selection

1. Take a Time series and test Reduce → Last; check whether the Time field remains.
2. Test Reduce → Max; compare the result with Last and explain the different questions answered.
3. With a valid category/count table, test Group by category/Sum and build a Table or Pie chart.
4. Prove that Pie slices are non-overlapping and sum to the total; when using Top N, explicitly note the denominator.
5. Test a State timeline with available state data, distinguishing time/state from null.
6. Remove any transformations that are meaningless for the final panel.

### Part E — Loki and Tempo (if data is available)

1. With Loki, test a LogQL log query to inspect raw logs and a `count_over_time()` metric query.
2. Use Table/Time series only where appropriate for the result shape; do not treat raw log lines as numeric data frames.
3. With JSON logs, test Extract fields/Convert field type on compatible lab data.
4. Keep `trace_id` as a string and test the data link to Tempo after filter/organize steps.
5. With span metrics or TraceQL metrics, verify sampling and units before aggregating.
6. Do not turn a single trace into service-wide throughput.

### Part F — Acceptance & Handover

1. Use the transformation debugger to inspect **step-by-step input/output** if supported by your version.
2. Disable each step individually and re-enable it; identify the first step that alters row counts or values.
3. Test multi-select/*All* dashboard variables, different time ranges, No data, and nulls.
4. Compare final numbers against the original query or an independent calculation, noting any discrepancy.
5. Save and reload the dashboard; verify transformations, field options, and links.
6. If using provisioning, verify the deployed configuration and confirm target viewers have data source permissions.

### Acceptance Criteria Sheet

| Code | Acceptance Criterion |
|---|---|
| **AC-01** | Accurately explain the roles of queries, data frames, transformations, field options, and visualization |
| **AC-02** | Distinguish wide/long/multiple frames and time/number/string/label types |
| **AC-03** | Select Filter/Organize/Labels to fields for a specific Table requirement |
| **AC-04** | Explain by example why Filter → Reduce differs from Reduce → Filter |
| **AC-05** | Join on the right key and detect 1-to-n joins that inflate row counts/totals |
| **AC-06** | Compute error-rate fields in the right unit and handle zero denominators/No data transparently |
| **AC-07** | Distinguish Reduce Last, Max, Mean, and Total by operational question |
| **AC-08** | Avoid semantically invalid aggregations for percentiles and rates |
| **AC-09** | Know when to use panel transformations vs. pushing computation down to PromQL/LogQL/SQL |
| **AC-10** | Use Explore, Query inspector, Inspect Data, and step-by-step transformation debugging |
| **AC-11** | Ensure units, overrides, and data links still point to the right fields after transformations |
| **AC-12** | Changing variables/time ranges does not silently drop series or alter denominators |
| **AC-13** | Save/reload/provisioning and Viewer permissions are verified |
| **AC-14** | For Loki/Tempo, distinguish log events/traces from validly computed numeric series |

## 22. Pre-Handover Checklist for Panels with Transformations

- [ ] Clearly documented the **question** the panel is meant to answer.
- [ ] Original query returns data for the right service, environment, tenant, and time range.
- [ ] Identified raw data frames: **fields/types/labels/rows**.
- [ ] Each transformation has a clear purpose and defined **input/output conditions**.
- [ ] Transformation order is justified; Reduce is not run before Time/keys are no longer needed.
- [ ] Filters do not drop fields needed for joins, links, or verification.
- [ ] Joins use keys of the right type/unit of observation without unintended 1-to-n duplication.
- [ ] Group by and Reduce use aggregation functions with valid **semantics**.
- [ ] For percentages, numerator and denominator share the same scope/window and a valid denominator.
- [ ] **No data/null** is not filled with 0 without an explicit rule and evidence.
- [ ] Conversions do not confuse **seconds/ms**, **bytes/GiB**, or **0–1/0–100**.
- [ ] Critical labels such as service, cluster, and pod are not merged improperly.
- [ ] Final data frame matches the chosen visualization.
- [ ] Field overrides/thresholds/axes/links still match fields after renames/transformations.
- [ ] Debugged input/output for at least Join/Reduce/Calculation steps.
- [ ] Reconciled final numbers against the original query or an independent calculation.
- [ ] Tested changing variables, time ranges, multi-select, *All*, and missing-data cases.
- [ ] Series/row counts and query costs stay within operational requirements.
- [ ] Dashboard Save/reload works; provisioning and access permissions are verified.
- [ ] Transformations are not used as a substitute for backend authorization.

## 23. Self-Check Questions

1. Why might the same Prometheus result require different transformations for a Table versus a Time series?
2. What components does a Grafana data frame contain besides values?
3. What is the difference between wide, long, and multiple frames?
4. At which processing layer do transformations differ from field overrides?
5. Why does Grafana applying transformations **in order** matter?
6. When Reduce removes Time, what problem occurs in a subsequent timestamp-based Join?
7. How do Filter fields by name and Filter data by values differ?
8. Why is Organize fields by name not a general-purpose way to combine multiple queries?
9. How can Labels to fields drop or mismerge cluster information?
10. When joining Table A (one row per service) with Table B (two pod rows for the same service), why can RPS double?
11. Outer join preserves unmatched rows, but what null-related risk does it introduce?
12. When calculating error ratio, why is 0 errors/s divided by 0 RPS not equal to 0%?
13. Can Add field from calculation replace PromQL `rate()` on a raw counter? Why or why not?
14. Does Reduce → Total on RPS values automatically produce total requests over an hour?
15. Why should you not average p95 latency across multiple pods?
16. If Convert field type turns `"230"` into a number, does it automatically convert ms to seconds?
17. Is a LogQL query returning log lines a numeric time series for a Gauge?
18. Why is a Tempo trace not automatically a per-minute total traffic series?
19. When a panel misses series after a variable change, should you check Explore or Inspect first?
20. What different questions do Query inspector and the transformation debugger answer?
21. Why can hiding or filtering out `trace_id` break a data link?
22. Under what scenario can a transformation be syntactically valid yet operationally wrong?
23. Why should heavy aggregations be pushed down to the backend whenever possible?
24. Is a dashboard saved via the UI guaranteed to remain intact when re-provisioned from Git?
25. Why does hiding a sensitive column in a Table not replace data source permissions?

## Key Takeaways

**Transformations process returned query results to fit display requirements; they do not replace measurement and cannot make missing or flawed data accurate.** Understand the input data frame, choose the transformation sequence intentionally, check join keys, units, and calculations, and only then configure panel display options.

A reliable workflow is **accurate query → valid frame → verified transformation input/output → accurate field options → appropriate visualization → Save/readback**. With Prometheus, prefer computing rates and ratios from counters with sound semantics; with Loki, distinguish log lines from log metrics; with Tempo, preserve trace/span semantics and only use numeric metrics when actually provided by the backend. A panel can look polished and still report wrong numbers, so **verifying via Explore, Query inspector, Inspect Data, and step-by-step outputs** is mandatory.

## References

- [Grafana Docs — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): transformation capabilities, order of application, input/output debugging, disabling, and transformation types.
- [Grafana Docs — The panel inspect view](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): Inspect Data, Query, JSON, data frames, and data export for verification.
- [Grafana Docs — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/): query flow, transformations, and processing choices in the panel editor.
- [Grafana Learning Path — Plan your transformations](https://grafana.com/docs/learning-paths/data-transformation/plan-transformations/): choosing Group by, Calculation, Join, and Organize for your use case.
