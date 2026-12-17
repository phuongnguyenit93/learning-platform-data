# Distinguishing Data Changes from Field Formatting Options in Grafana

## 1. Objective: Did the Data Change or Only the Display?

In Grafana, two panels can both display **2.5%**, yet one panel holds the raw number `0.025` while the other multiplied the raw number to `2.5`. Conversely, a panel changing from `2.5%` to `3%` might simply be due to rounding configuration, even though **the measured values and query did not change**. On-call engineers need to know which operations alter values or datasets and which ones are purely display options.

This lesson belongs to the **Data Transformations** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. Learners design Grafana dashboards that query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources, combining Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

After this lesson, learners can:

1. Describe the flow **source → query → data frames → transformations → field configuration → visualization**.
2. Distinguish **changing numeric values**, **changing row/series counts**, **changing schema/field types**, and **changing display formatting only**.
3. Classify Grafana operations such as **Add field from calculation, Reduce, Group by, Join, Filter, Convert field type, Organize fields** vs. **Unit, Decimals, Display name, Value mappings, Thresholds, Overrides**.
4. Read PromQL, LogQL, and SQL examples to determine whether computation occurs **in the backend query or inside the panel**, without confusing log events/traces with aggregated metrics.
5. Verify values via Explore, Query inspector, Inspect data, and transformation order before interpreting a number in a panel.
6. Handle **No data, null, zero, stale samples, wrong units, and invalid aggregations**.

> **Decision point:** A display option can make a number "look different" and lead viewers to interpret it differently, but it typically **does not alter the numeric values in the data frame**. A query or transformation can produce new data for the panel, but it **does not write back** to Prometheus, Loki, Tempo, or the database.

## 2. Six Concepts to Separate Before Acting

| Concept | Meaning | Example |
|---|---|---|
| **Source data** | Values/events stored or exposed by the backend | Counter `http_requests_total`, Loki JSON log, Tempo trace |
| **Query result** | Data computed/filtered and returned by the backend | `rate(counter[5m])` returns requests/s; SQL `COUNT(*)` returns count |
| **Data frame** | Set of fields and rows/series received by Grafana, with data types and labels | `Time`, `service`, `Value`, or multiple numeric fields |
| **Transformation** | Step that **transforms the frame** inside the panel: compute, filter, join, group, cast, reshape | Calculate, Reduce, Join, Filter, Convert type |
| **Field configuration** | Defines **how a field is interpreted and presented** | Unit, Decimals, Display name, Thresholds, Value mappings |
| **Visualization** | How the panel renders the frame as a chart, table, or value | Time series, Table, Stat, Gauge, Logs |

```mermaid
flowchart LR
    A[Prometheus / Loki / Tempo / SQL<br/>source data]
    B[Backend query<br/>filter, rate, aggregate]
    C[Resulting data frame<br/>fields, labels, rows]
    D[Ordered transformations<br/>calculate / filter / join / reduce]
    E[Field config + Overrides<br/>unit / decimals / mappings / color]
    F[Visualization<br/>Table / Stat / Time series / Gauge]
    A --> B --> C --> D --> E --> F
```

In practice, a visualization can also apply a **calculation** when it needs to reduce a series down to a single value (for example, Stat selecting Last). This is still a **method for deriving the panel's representative value**, distinct from simply changing Unit or Decimals. Therefore, you must inspect **queries, transformations, and Value options**, not just the Transformations tab.

### 2.1. Three Types of "Data Changes" Inside a Panel

1. **Value changes:** calculating `error_percent = error_ratio × 100`; `requests_per_second = rate(counter)`; `duration_ms = duration_seconds × 1000`.
2. **Dataset changes:** filtering out rows, dropping series, grouping multiple pods into one service, Reducing 100 timestamps into one point, Joining two tables.
3. **Structure/type changes:** converting a table from long to wide, changing a field from string to number, renaming/reordering/hiding fields in the **data frame**.

A step in category 2 or 3 might **leave a remaining number unchanged** yet still change the resulting dataset used by the panel. Do not treat every transformation as arithmetic, nor treat every transformation as mere "cosmetics."

## 3. Quick Identification Table: Which Layer Does Each Action Belong To?

| Operation | Primary Impact Group | Can Panel Raw Values / Frame Change? | Key Example |
|---|---|---|---|
| `Unit` | Field display | **Does not recalculate raw numbers** | `0.025` → displayed as `2.5%` |
| `Decimals` | Field display | **No** | Rounds `2.48%` to `2.5%` |
| `Display name` | Field display | **No** | Changes legend `http_5xx` to "HTTP 5xx ratio" |
| `Value mappings` | Field display | **No** | Raw `up=1` displays text "Scrape OK" |
| `Thresholds`, `Color scheme` | Field display | **No** | Colors red above threshold without modifying `Value` |
| `Min/Max`, axis, scale | Field display | **No** | Same number fills a different proportion of a Gauge |
| **Field overrides** applying the above options | Per-field display | **Generally no** | Ratio % and latency seconds in the same Table |
| **Add field from calculation** | Calculation transformation | **Yes** | `0.025 × 100 = 2.5` |
| **Reduce** transformation | Reduction transformation | **Yes** | 60 points/series reduced to Last or Max |
| **Group by** transformation | Grouping/aggregation transformation | **Yes** | Multiple per-pod rows aggregated into one per-service row |
| **Join by field / Merge** | Frame-combining transformation | **Yes**, structure/row count can change | Joins `service` with an owner table |
| **Filter data by values / Filter fields** | Filtering transformation | **Yes**, drops rows/fields | Keeps only services with high error ratios |
| **Convert field type** | Type-casting transformation | **Potentially** | String `"42"` becomes number 42; parse failure → null |
| **Organize fields by name** | Schema-organizing transformation | **Yes**, names/order/present fields can change | Renames/hides columns in the panel result frame |
| **Labels to fields / Prepare time series** | Reshaping transformation | **Yes**, frame format | Long labeled series to wide table or vice versa |
| **PromQL `rate/sum`, LogQL `count_over_time`, SQL `GROUP BY`** | Backend query | **Yes**, query result differs from raw | Produces numeric series/counts at the source |

**Note:** "Does not change raw numbers" refers to **numeric values in the frame**—it does not mean display settings are harmless. Wrong units, thresholds, or mappings can cause **wrong operational decisions** even when the backend returns accurate data.

## 4. Sample Dataset: Three Fields and Two Services

Suppose a query returns the following table for a single evaluation timestamp:

| service | error_ratio (raw) | p95_seconds (raw) | requests_per_second (raw) |
|---|---:|---:|---:|
| checkout | 0.025 | 0.320 | 120 |
| catalog | 0.004 | 0.145 | 85 |

This is an **illustrative dataset**; assume `error_ratio` is the ratio of HTTP 5xx responses to total HTTP requests for the same service, and `p95_seconds` is the percentile from an appropriate histogram. These values are not real production observations.

### 4.1. Case A — Formatting Changes Only

In a Table, configure Standard options or Overrides:

- `error_ratio`: Unit **Percent (0.0–1.0)**, Decimals **1**.
- `p95_seconds`: Unit **seconds**, appropriate Decimals.
- `requests_per_second`: Unit **requests/s** if the plugin provides that format.
- Display name: "HTTP 5xx ratio", "HTTP p95 duration", "HTTP throughput".

The panel can display:

| Service | HTTP 5xx ratio | HTTP p95 duration | HTTP throughput |
|---|---:|---:|---:|
| checkout | **2.5%** | **0.320 s** | **120 requests/s** |
| catalog | **0.4%** | **0.145 s** | **85 requests/s** |

The numbers inside the data frame **remain 0.025, 0.320, 120, 0.004, 0.145, and 85**. They are not multiplied by 100, multiplied by 1000, or divided over time by the Unit setting.

### 4.2. Case B — Computing a New Value

Use the **Add field from calculation** transformation with an operation equivalent to `error_ratio × 100` to create field `error_percent`:

| service | error_ratio | error_percent | p95_seconds |
|---|---:|---:|---:|
| checkout | 0.025 | **2.5** | 0.320 |
| catalog | 0.004 | **0.4** | 0.145 |

This produces a **new value at the frame layer after transformation**. The new field uses Unit **Percent (0–100)**, unlike the Percent (0–1) unit of `error_ratio`. Even if both fields render as `2.5%`, the numeric values used by subsequent calculations differ.

### 4.3. Case C — Filtering Rows Without Changing Numbers

Apply **Filter data by values** to keep only rows where `error_ratio >= 0.01`:

| service | error_ratio | p95_seconds |
|---|---:|---:|
| checkout | 0.025 | 0.320 |

The value `0.025` **does not change**, but `catalog` **has been removed from the panel's result frame**. This differs from coloring `catalog` gray: `catalog` remains in the data frame when only formatting changes. It also differs from restricting **data read permissions**: panel filtering does not prevent users authorized to query the backend from viewing `catalog` elsewhere.

### 4.4. Case D — Reducing History into a Single Value

Suppose `checkout`'s `error_ratio` across four historical timestamps is:

| Time | error_ratio |
|---|---:|
| 10:00 | 0.010 |
| 10:05 | 0.070 |
| 10:10 | 0.030 |
| 10:15 | 0.020 |

A Reduce transformation can return:

- **Last = 0.020 → 2.0%**.
- **Max = 0.070 → 7.0%**.
- **Mean = 0.0325 → 3.25%** (arithmetic mean of the four sampled ratios).

All three are formatted with the same Unit Percent (0–1), yet they answer **three different questions**. The `Mean` of per-step ratios does not automatically equal total 5xx divided by total requests across the entire interval if request volume varies between steps.

**Summary:** Changing Unit, Decimals, or Display name only alters how values are read; Add field from calculation, Filter, and Reduce alter **values, row sets, or the aggregation level** of the data the panel uses.

## 5. Field Configuration: When Does It Only Change Presentation?

### 5.1. Unit Is Formatting, Not a Fix for a Wrong Formula

| Raw Query | True Definition | Unit to Select | Mistake If Wrongly Selected |
|---|---|---|---|
| `0.025` | HTTP 5xx ratio, range 0–1 | **Percent (0.0–1.0)** | Percent (0–100) displays `0.025%` instead of `2.5%` |
| `2.5` | Error percent already multiplied by 100 | **Percent (0–100)** | Percent (0–1) displays `250%` |
| `0.320` | Duration seconds | **seconds** | Choosing milliseconds while raw is seconds causes misreading |
| `320` | Duration milliseconds already computed | **milliseconds** | Choosing seconds makes latency appear larger than reality |
| `1048576` | Bytes | **bytes**, choose SI/IEC clearly | Confusing MB with MiB or bits with bytes |
| `0.8` | CPU cores from CPU-seconds/s | **cores** | Does not automatically mean 80% CPU without knowing quota |
| `120` | Throughput requests/s already computed via rate | **requests/s** | Raw cumulative counters cannot be turned into rates via Unit |

**Percentages:** `0.025` → `2.5%` via the Percent 0–1 formatter is **formatting**. `0.025 × 100 = 2.5` via query or Calculate is a **data calculation**. Never multiply by 100 twice; Absolute thresholds must also match the **raw domain of the target field**: `0.03` for a 0–1 ratio field, `3` for a 0–100 percent field.

### 5.2. Decimals Only Round for Presentation

Suppose raw `0.02483` is a ratio:

| Decimals | Displayed Number Using Percent (0–1) | Raw in Frame |
|---:|---:|---:|
| 3 | Approximately **2.483%** | 0.02483 |
| 2 | Approximately **2.48%** | 0.02483 |
| 1 | Approximately **2.5%** | 0.02483 |
| 0 | Approximately **2%** | 0.02483 |

If the error ratio is very small, too few decimal places can render **0%** even when raw > 0. Never rely on rounded display values to claim "zero errors"; cross-check the query/raw value and pick precision appropriate for your SLO.

### 5.3. Display Name, Color, Thresholds, and Value Mappings

Common field options:

- **Display name:** gives a readable name to legends/columns; does not alter metric names or labels in Prometheus.
- **Color scheme:** chooses colors by series or field; does not modify values.
- **Thresholds:** assigns color zones by cutoff; cutoffs must use the same raw unit and have an operational basis.
- **Value mappings:** displays raw `1` as "Scrape OK" and raw `0` as "Scrape failed"; the underlying number remains 1/0 in the frame.
- **Min/Max:** changes the scale on a Gauge or axis; does not change actual numbers.
- **No value:** sets the text shown when a value is missing; does not generate missing data samples.

For example, with Prometheus `up`, a value mapping `1 → "Scrape OK"` **does not** mean all HTTP requests to the service succeeded; `up` reflects target scrape status. Mapping `No data → "Healthy"` hides telemetry failures and is misleading.

### 5.4. Field Overrides Are Not Transformations

In a Table containing both `error_ratio` and `p95_seconds`, do not apply Unit Percent to all numeric fields. Use **Overrides** to:

1. Match field `error_ratio`, set Percent (0–1), Decimals 1–2, and error-rate thresholds.
2. Match field `p95_seconds`, set seconds, and latency precision/thresholds.
3. Match `requests_per_second`, set requests/s.

Overrides primarily apply **presentation rules to selected fields**; they do not create new numeric fields or modify queries. Field names can change after transformations; if a regex matcher is too broad, an override can match the wrong field and display misleading numbers.

## 6. Transformations: Application Order Affects the Result

In the Panel editor, multiple transformations can be **ordered sequentially**. Conceptually, step `n+1` processes the frame produced by step `n`; therefore, **changing order can alter results or leave a step without a required field**.

```mermaid
flowchart TD
    Q["Query returns: service, error_count, request_count"]
    C["Calculate: error_ratio = error_count / request_count"]
    F["Filter: error_ratio >= 0.01"]
    O["Organize fields: rename, hide helper columns"]
    V["Field options: Unit Percent (0–1), Decimals, Color"]
    R["Table: display services exceeding threshold"]
    Q --> C --> F --> O --> V --> R
```

If you place Filter on `error_ratio` **before Calculate**, the `error_ratio` field does not yet exist, so filtering cannot work properly. If an Organize/Filter fields step removes `request_count` before Calculate, the subsequent division can fail or return null. This is not a Unit error.

### 6.1. Example Distinguishing Calculate and Reduce

Suppose time-series data for two services contains `error_count` and `request_count` at each timestamp:

| Time | service | errors | requests |
|---|---|---:|---:|
| 10:00 | checkout | 1 | 100 |
| 10:05 | checkout | 9 | 100 |
| 10:00 | catalog | 1 | 100 |
| 10:05 | catalog | 1 | 1000 |

**Per-timestamp error ratio** for checkout: 1%, 9%; for catalog: 1%, 0.1%.

If you want the **error ratio across the entire two-point window**, sum the counts by service first, then divide:

- Checkout: `(1+9)/(100+100) = 0.05 = 5%`.
- Catalog: `(1+1)/(100+1000) ≈ 0.001818 = 0.1818%`.

Conversely, taking the **Mean of the two ratios**:

- Checkout: `(1%+9%)/2 = 5%` (coincidentally equals the total ratio because both timestamps had equal denominators).
- Catalog: `(1%+0.1%)/2 = 0.55%` — **markedly different** from the true overall ratio of 0.1818%.

Therefore, **Reduce Mean(error_ratio)** is not generally equivalent to **sum(errors)/sum(requests)**. Even though both outputs show Unit %, the difference lies in the **formula/transformations**, not the formatter.

### 6.2. Filter, Group by, and Join Do Not Automatically Prove Data Is "Right"

- **Filter data by values:** removes rows failing the condition; this can hide healthy services from the dashboard without deleting backend data.
- **Group by:** combines rows/series by field and aggregates; you must know whether the data is additive.
- **Join by field:** merges tables on `service`/`pod`; if the key is non-unique, it can duplicate rows or join mismatched contexts.
- **Labels to fields / Prepare time series:** reshapes wide/long or labels/fields; do not assume every newly created cell shares the same time window.
- **Convert field type:** parsing `"42"` from string to number enables arithmetic, but invalid parses produce null/NaN.

**Every operation above requires inspecting the output data frame**, not just checking whether the panel "looks nicer." Adding a calculated field can also increase the number of displayed series unexpectedly if helper fields are not properly organized or hidden.

## 7. Details of Common Transformations and Pitfalls

### 7.1. Add Field from Calculation

This feature creates a numeric field via binary/unary operators or row-level calculations, depending on the modes supported by your Grafana version.

For example, from `used_bytes` and `capacity_bytes`, derive:

\[
\text{used\_ratio}=\frac{\text{used\_bytes}}{\text{capacity\_bytes}}
\]

If `used_bytes=800` and `capacity_bytes=1000`, the new field is `used_ratio=0.8`. Apply Unit Percent (0–1) to display 80%. **Simply changing the Unit of `used_bytes=800` to Percent will not produce 80%.**

You need rules for `capacity_bytes=0`, missing fields, duplicate rows, and time-varying capacity. Creating a derived field in Grafana does not store it in backend metrics for other panels to reuse automatically; for consistent reuse, consider queries, recording rules, or precomputed sources depending on your architecture.

### 7.2. Reduce Transformation vs. Visualization Value Options

The **Reduce transformation** replaces multi-point/multi-series results with aggregated values according to the chosen calculation. Meanwhile, a Stat/Gauge panel can display a calculation such as **Last**, **Min**, or **Max** directly from a series without adding a separate Reduce transformation to the chain.

Both **change how the representative value read by viewers is determined**, unlike setting Decimals. However:

- The Reduce transformation modifies **the frame processed by subsequent steps in the panel**.
- Visualization Value options may only pick **a representative number for rendering**, without necessarily creating a new field in the frame at that stage of the pipeline.

Therefore, inspect both **Transformations** and panel **Value options/Calculation** during verification, especially for Stat, Gauge, and Bar gauge panels.

### 7.3. Group by

To get total requests/s per service from per-pod data, `sum` is usually valid if pods count non-overlapping requests at the same instrumentation point. However, for p95 latency computed **individually per pod**, averaging pod p95 values and labeling it "service-wide p95" is **statistically invalid**.

To compute a service-wide p95, aggregate from proper **distribution/histogram buckets**, typically in the metrics backend. Panel Group by cannot reconstruct a distribution from isolated p95 numbers.

### 7.4. Join by Field

Suppose Query A returns `service,error_ratio` and Query B returns `service,owner`. Joining on `service` can produce:

| service | error_ratio | owner |
|---|---:|---|
| checkout | 0.025 | commerce |
| catalog | 0.004 | platform |

**Conditions:** each table must have a consistent `service` key and meaningful row/key cardinality. If B has **two owner rows for checkout**, the join can duplicate rows or alter results depending on join mode. If A returns 60 timestamps per service, joining with B can produce many time-indexed rows; decide whether you want a snapshot or history.

When combining different sources, check permissions and tenants. A Grafana Join **does not protect** sensitive data returned by the backend; it is purely a panel-level processing step.

### 7.5. Filter Fields / Filter Data by Values

Some operations filter **fields/columns**, while others filter **rows/values**. For example:

- `Filter fields by name` keeps only `service,error_ratio`, removing other fields from the frame.
- `Filter data by values` keeps rows where `error_ratio >= 0.01`.

These are not equivalent to **hiding a field via Field override/Column display** in a Table. Visual hiding may omit a field from rendering while the data still exists in the query result/response; filtering via transformation modifies the input frame for later steps, yet **is still not a security control**.

### 7.6. Convert Field Type and Timestamp Data

SQL/JSON can return:

```json
{
  "site": "hanoi-edge",
  "time": "2026-12-08T03:05:00Z",
  "queue_depth": "42"
}
```

To plot a Time series, you need a **properly typed Time field** and **numeric values**. Convert field type can parse `queue_depth` into number 42 and `time` into Time; invalid parses may produce null. Setting Unit "items" on string `"42"` **does not mean** Grafana has converted the string to a number.

When parsing timestamps, verify timezone and format; `03:05Z` corresponds to `10:05` in UTC+07:00. With the wrong timezone, a chart can shift an incident's timestamp even though the query returned the record.

### 7.7. Organize Fields: Formatting or Transformation?

**Organize fields by name** is grouped under transformations because it can **rename, hide, and reorder fields in the resulting frame**. It does not necessarily change numeric values, yet it **changes the displayed data structure** and can affect downstream transformations or field matching.

**Display name** in Standard options only sets a field's display label; it does not change raw metric names or data source schemas. Similarly, **hiding a column in a Table** to reduce clutter does not delete that column from the SQL database or block read permissions on it.

In some versions, Organize fields has constraints regarding frame/query counts; when data contains multiple frames, Merge/Join appropriately first or use another transformation. Never assume rename/organize behaves identically across all visualizations and versions.

## 8. Transform in the Backend or in the Panel?

An important design question: **should you compute in Prometheus/SQL/LogQL first, or pull more data and transform in Grafana?**

| Criterion | Backend Query/Aggregation | Grafana Transformation |
|---|---|---|
| Data sent over network | Can be **much smaller** if aggregated at source | May require downloading many rows/series |
| Reusability | Queries/recording rules can be reused across architectures | Typically tied to a specific panel |
| Calculation semantics | Backend understands counter resets, histograms, indexes, and time | Must manually preserve units, time alignment, and field shape |
| Cost | Backend executes the query; often engine-optimized | Adds processing in Grafana/browser and data transfer |
| Cross-source joins | Difficult if sources are separate | Transformations can join data frames after retrieval |
| Risks | Broad/high-cardinality queries still cause load | Wrong joins, duplicates, invalid Reduce, nulls, or wrong field types |

**Practical rule:** compute what **belongs to metric/backend semantics** where those semantics are understood—for example, counter `rate`, `histogram_quantile`, log filtering/counting, or SQL `GROUP BY`. Use Grafana transformations to **shape data for visualization, join small tables, compute auxiliary fields, or select readable fields**. Always weigh cardinality, limits, and verifiability.

**Note:** "Computed in the backend" does not mean backend stored data was modified. PromQL/LogQL queries typically return **computed results only**; persisting long-term results via recording rules or changing instrumentation is a separate workflow.

## 9. Prometheus: From Counter to a Meaningful Error Ratio

Suppose an application exposes counter `http_requests_total` with labels `service`, `environment`, and `status`. All metric and label names below are **hypothetical learning examples** and must be verified in Explore.

### 9.1. Computing Throughput in the Query

```promql
sum by (service) (
  rate(
    http_requests_total{environment="prod"}[5m]
  )
)
```

This is a **query-layer data transformation**: cumulative counter → requests/second over a 5-minute window → summed by service. **You cannot simply apply Unit requests/s to raw `http_requests_total`** to obtain throughput.

### 9.2. Computing HTTP 5xx Ratio in the Query

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
```

The query returns a **0–1 ratio** when numerator and denominator share the same population, exist, and have a valid denominator. To display `2.5%` when raw is `0.025`, simply use Unit **Percent (0.0–1.0)**. If you want a new field `error_percent=2.5`, multiply by 100 **in the query or transformation** and choose Unit **Percent (0–100)**.

**Checks to perform:** a metric might exclude errors occurring before ingress; scraped instances might be incomplete; a service with zero requests makes division undefined; a query returning no series does not prove a 0 error rate.

### 9.3. Histogram p95 Should Not Be Computed from Per-Pod p95s

With a classic histogram `http_request_duration_seconds_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{environment="prod"}[5m]
    )
  )
)
```

This is a backend calculation over buckets, typically outputting **seconds**. To switch display between seconds and milliseconds, match the raw numbers with the right Unit; to produce a **new numeric milliseconds value**, perform an actual conversion (such as multiplying by 1000 before downstream use).

Do not replace this formula with a **Mean(p95 by pod)** transformation and call it service p95. Using the same Unit seconds cannot rescue an invalid statistical operation.

## 10. Loki: Log Events Differ from Aggregated Numeric Series

LogQL:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

returns **log records**, suited for the Logs visualization/Explore. Field options can change how timestamps, levels, or text are displayed, but cannot turn events into an error rate.

To get the **count of log lines containing timeout per 5-minute window**:

```logql
sum(
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

To get **timeout log lines per second**:

```logql
sum(
  rate(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

These two metric queries produce **new values with different units**: lines/window versus lines/s. Do not attach Unit "requests/s" to them unless guaranteed that one log line equals one request; a single request can emit multiple logs or none.

For a table by log level, you can parse the JSON `level` field and aggregate in LogQL/pipeline or in the data frame where supported. However, `level="error"` and `status=~"5.."` are distinct concepts. Renaming Display name to "ERROR log ratio" does not supply a denominator to form a ratio.

## 11. Tempo: Formatting a Span Does Not Turn Traces into Service-Wide Metrics

A TraceQL query searching for traces of a service:

```traceql
{ resource.service.name = "checkout" }
```

Tempo returns traces/spans subject to search capabilities, time range, and sampling/retention. A **span duration of 800 ms** is the duration of that specific span; switching the formatter from milliseconds to seconds makes viewers read **0.8 s**, **without turning it into the service-wide p95**.

Only if your deployment has an appropriate span metrics/metrics-generator pipeline writing into a metrics backend can you compute time series like throughput and latency percentiles over a **defined measured population**. You must verify sampling, resource attributes, duplicate spans, and population; do not apply Reduce/Mean over a handful of retrieved traces to infer production p95.

**Drilldown:** A Prometheus p95 Time series shows a spike → open Loki logs for the same `service` and time range → if logs contain `trace_id`, open the Tempo Trace view. Changing panel presentation options does not automatically link metrics, logs, and traces; proper telemetry context and data links are required.

## 12. SQL and Tabular Data: Query Aggregation vs. Table Formatting

Suppose PostgreSQL has a table `http_request_events` containing one row per request, with `created_at`, `service`, and `status_code`. Example query:

```sql
SELECT
  service,
  COUNT(*) AS request_count,
  COUNT(*) FILTER (WHERE status_code BETWEEN 500 AND 599) AS error_count,
  COUNT(*) FILTER (WHERE status_code BETWEEN 500 AND 599)::numeric
    / NULLIF(COUNT(*), 0) AS error_ratio
FROM http_request_events
WHERE $__timeFilter(created_at)
GROUP BY service
ORDER BY service;
```

This is **PostgreSQL in Grafana**; table, columns, and data are hypothetical, and the `$__timeFilter` macro must be supported by the plugin. The query already computes **request_count, error_count, and error_ratio** in the backend. Unit Percent (0–1) merely **displays** `error_ratio`; there is no need to multiply by 100 in SQL when using the matching formatter.

If you return `request_count,error_count` and use Grafana **Add field from calculation** to divide, the computation occurs at the panel layer. Results can match under valid data, but execution location, intermediate frame shape, and reusability differ. Check `request_count=0`, nulls, and numeric types rather than assuming division is always meaningful.

When a data source holds **millions of events**, aggregate by `service` in the backend rather than pulling every event into Grafana for Group by when the goal is a small Table. Also grant the database account read-only/least-privilege access.

## 13. Verifying Properly Using Explore, Inspect, and Step-by-Step Checks

When a value on a Stat panel differs from a Time series or Table, **do not tweak Units or colors to force two panels to match**. Check step by step:

1. **Source Explore:** run an equivalent query; verify data source/tenant, labels, time range, and raw results.
2. **Query inspector:** view the actual sent query (including interpolated variables/macros if available), response, and query status depending on version/plugin features.
3. **Panel data frame:** open Inspect data/Table and check field names, data types, row/series counts, and timestamps.
4. **Transformations:** check **step-by-step order**; temporarily disable/compare intermediate outputs if supported by the editor. Pay special attention to Join, Reduce, Calculate, Convert type, and Filter.
5. **Value options:** for Stat/Gauge/Bar gauge, check display calculations (**Last, Max, Min, Mean**) and timestamps; do not confuse them with a Reduce transformation.
6. **Field config/Overrides:** verify which fields receive Unit, Decimals, Display name, Mappings, Thresholds, and Min/Max.
7. **No data/staleness:** check the last sample, missing query results, data source errors, and ingestion/trace sampling coverage.
8. **Cross-check with sample data:** test two or three cases with known raw values, threshold boundary values, and zero-denominator cases.
9. **Document the panel clearly:** metric/source, formula, time window, Reduce mode, raw unit, limitations, and variable names.

**Note:** In some Grafana versions, Inspect data has an option for data with/without transformations applied; defaults and exact buttons vary. Never assume any Inspect table is automatically the raw response. When you need independent input values, cross-check the query in Explore and Query inspector.

### 13.1. Sequence for Finding the Root Cause When a Value Looks Wrong

```mermaid
flowchart TD
    A[Panel value differs from expectation]
    B{Is raw query in Explore accurate?}
    C[Check data source, scope,<br/>query, time, denominator]
    D{Is frame after transformations accurate?}
    E[Check order, Join,<br/>Calculate, Reduce, Filter]
    F{Is panel calculation accurate?}
    G[Check Last/Max/Mean,<br/>timestamp, freshness]
    H[Check Unit, Decimals,<br/>Mappings, Thresholds, Overrides]
    I[Compare raw data → frame → display<br/>and save description]
    A --> B
    B -->|No| C --> I
    B -->|Yes| D
    D -->|No| E --> I
    D -->|Yes| F
    F -->|No| G --> I
    F -->|Yes| H --> I
```

## 14. Pitfalls When Transforming Data

| Symptom | Common Cause | How to Verify |
|---|---|---|
| Error ratio 0.025 displays as 0.025% | Unit Percent (0–100) used instead of (0–1) | Inspect raw value, set right Unit, do not multiply by 100 arbitrarily |
| Error ratio becomes 250% | Multiplied by 100 in query/Calculate while still using Unit Percent (0–1) | Inspect post-transform field and Unit |
| Time series shows only one point | Reduce transformation or Instant query | Check steps/Query type and frame |
| Stat "current" is higher than last Time series point | Stat uses Max 1h while Time series uses Last, or different range/window | Check Value options, query, and time override |
| Table suddenly drops a service | Filter data by values or Join dropping rows | Compare before/after transformations and join mode |
| Request total doubles after Join | Non-unique key, 1-to-n relationship | Check row/key counts and group before joining |
| CPU 0.8 labeled "80%" | Cores formatted with Unit % without capacity | Identify denominator and compute actual ratio |
| Service p95 is unusually low/high | Averaged per-pod p95s or wrong bucket population | Query proper histogram at the source |
| A field turns into null | Convert field type parse failure, empty string, or division by 0 | Check type/format/values before converting |
| No data turns into green 0 | Fill null/value mapping hides missing telemetry | Distinguish real 0 from missing data |
| Logs display "requests/s" | LogQL query is log lines/s with wrong field Unit | Fix name/unit; do not equate logs with HTTP requests |
| A field formats wrongly when variable changes | Overly broad override matcher or changing field name | Check field names, labels, and overrides |

### 14.1. Do Not Turn No Data into "Healthy"

Distinguish three cases:

- **0:** a query over valid data returns numeric zero.
- **Null/No data:** missing values/series, possibly due to scrape/ingest issues, filters, retention, permissions, or wrong query.
- **Stale:** the last sample is old, even though Reduce `Last not null` still displays a number.

Filling null with 0 via transformation **alters the frame**, whereas value mapping null to the text "0" **alters the display**. Both can **mislead on-call responders** unless missing samples are proven to mean zero events. Maintain separate missing/freshness indicators and data source checks.

### 14.2. Field Color Is Not an Alert Rule

Panel thresholds control **color/display formatting**; they do not create notification rules. Alerting has its own queries, reductions, evaluation, pending period, and No Data/Error handling. If a dashboard turns red while no Alerting rule exists—or uses a different expression/time window—**you cannot assume an alert was sent**.

## 15. Security and Configuration Lifecycle

### 15.1. Transformations Are Not Access Control Tools

If a query returns emails, tokens, or sensitive attributes and you use **Organize fields/Filter fields** to hide them from a Table, the data may still exist in the query response, Inspect view, exports, or data links depending on configuration. **Exclude sensitive fields in the query/source and enforce data source/backend/tenant permissions**.

Dashboard variables like `environment` and `service` only parameterize queries; they do not stop users who can edit URLs or queries from trying values outside the dropdown. Folder/dashboard and data source permissions must be configured organizationally, not simulated via colors or hidden columns.

### 15.2. Provisioning and Review

For dashboards provisioned from JSON or managed as code, **transformations** and **fieldConfig.defaults/overrides** are two configuration layers with distinct purposes. During code review, clearly note:

- **Query/transformation changes:** can alter datasets, formulas, row counts, Reduce behavior, and resource usage.
- **Field display changes:** unit, decimals, title/legend, thresholds, mappings, and colors; can alter interpretation or on-call decisions even when raw data is unchanged.
- **Permission/source changes:** cannot be substituted by either of the above.

Do not hand-author transformation JSON unsupported by your Grafana version. During upgrades, exported/imported/provisioned dashboards must be re-checked for step order, schema, field matching, and rendering; older configurations may behave differently in newer plugins.

## 16. Lab Exercise: Finding Where Data Actually Changed

**Hypothetical scenario:** an SRE team has a `checkout` dashboard with Prometheus metrics, Loki logs, and Tempo traces. Initially, a Table receives `service, error_count, request_count, p95_seconds` from a properly pre-aggregated table source. Learners must create two displays of the **same error ratio** without confusing Units with division.

### Part A — From Source Data to New Fields

1. Prepare the table:

   | service | error_count | request_count | p95_seconds |
   |---|---:|---:|---:|
   | checkout | 5 | 200 | 0.320 |
   | catalog | 2 | 500 | 0.145 |

2. In Explore or Panel editor, verify numeric fields and source time/filter types.
3. Use **Add field from calculation** to compute `error_ratio = error_count/request_count` (if the source supports direct query computation, compute in the query too and compare).
4. Cross-check new raw values: checkout `5/200 = 0.025`; catalog `2/500 = 0.004`.
5. Set **Unit Percent (0.0–1.0)** for `error_ratio`, Decimals 1; verify display shows 2.5% and 0.4% while the frame still holds ratios.
6. Create `error_percent = error_ratio × 100`, Unit Percent (0–100); verify identical displayed text with new raw values 2.5 and 0.4.

### Part B — Changing Row Counts, Transformation Order, and Reduce

7. Add a Filter for `error_ratio >= 0.01`; the table keeps only checkout. Explain why raw 0.025 is unchanged while the panel's dataset changed.
8. Move Filter before the Calculate step that creates `error_ratio`; observe why you must restore the order or filter on an existing field.
9. Test Reduce Last/Max on a series with four error-ratio points (1%, 7%, 3%, 2%); explain why the representative values differ.
10. Add an owner table and Join on `service`; intentionally include two owner rows for checkout in simulated data, inspect the row-duplication risk, and make the key unique.
11. Use Organize fields to reorder/hide helper columns; compare against simply changing Display name or hiding columns visually, noting the difference at the frame level.

### Part C — Metrics, Logs, Traces, and Failure Observability

12. Create a Time series from PromQL `rate(http_requests_total[5m])`; compare against the raw counter to prove that changing Unit does not compute a rate.
13. Query Loki for both **timeout log records** and a **`count_over_time` metric query**; state the units (events vs. lines/window).
14. Open a Tempo trace and inspect span duration; explain why Reduce over a few spans cannot serve as service-wide p95.
15. Test missing data: `request_count=0`, a service with No data, or a stale sample; verify the panel does not automatically display a healthy 0%.
16. Link from a 5xx spike Time series to Loki logs for the same `service`/time range and to Tempo via `trace_id` if available, checking backend permissions and retention.
17. Save the dashboard with documentation: queries, ordered transformations, raw/displayed values, units, thresholds, and data limitations.

### Completion Criteria

| Competency | Evidence |
|---|---|
| Distinguish layers | Identify query result, data frame, transformations, field options, and rendering |
| Compute fields | Calculate checkout 5/200=0.025, catalog 2/500=0.004 |
| Format | Display 2.5% from raw 0.025 without multiplying by 100 |
| Modify data | Produce raw 2.5 via Calculate, or modify frames via Reduce/Filter per goal |
| Order | Explain why filtering on an uncreated field cannot precede Calculate |
| Join | Verify keys, cardinality, and duplicated rows |
| Metrics/logs/traces | Do not confuse counters/rates, log lines/requests, or span duration/p95 |
| Missing data | Distinguish null, No data, 0, and stale |
| Operations | Cross-check via Explore/Inspect and ensure proper permissions/provisioning |

## 17. Self-Check

1. `error_ratio=0.025` displays `2.5%` via Unit: is there a ×100 calculation inside the data frame?
2. If Add field from calculation multiplies by 100, should you select Unit Percent (0–1) or Percent (0–100)?
3. A Filter transformation keeps only services with error ratio > 1%: do the raw values of remaining rows change? Does the panel's dataset change?
4. Why can Reduce Mean of ratios across multiple timestamps differ from `sum(errors)/sum(requests)`?
5. Why does Organize fields belong to transformations even when it only renames, hides, or reorders?
6. What risk arises when joining two tables on `service` if one table has multiple rows for the same key?
7. Does selecting Unit requests/s on a raw counter produce throughput?
8. A trace has an 800 ms span. Can you call this the service's p95 latency by changing the Unit?
9. Why is hiding an email column in a Table not a data security measure?
10. When Stat and Time series show different numbers, which layers should you inspect before adjusting thresholds?

**Hints:** (1) No, the formatter only changes presentation; (2) Percent 0–100 because the new raw value is 2.5; (3) remaining numbers do not change, but rows/frames do; (4) denominators at each timestamp differ; (5) it alters frame structure, unlike field display; (6) row duplication/incorrect matching; (7) no, `rate` is required; (8) no; (9) responses/permissions may still expose email; (10) query, time, transformations, calculation, raw Unit, and config.

## 18. Key Takeaways

Grafana **Transformations** operate on **post-query data frames**: they can compute new fields, filter rows, alter schemas, reduce series, group, or combine multiple results. **Field options/Overrides** primarily operate on **presentation**: Unit, Decimals, Display name, Color, Thresholds, Value mappings, and Min/Max. Both layers can alter what viewers perceive, but only queries, transformations, and appropriate reductions **alter the values/datasets computed for the panel**; neither layer writes back to backend metrics, logs, or traces. For accurate incident analysis, verify **source → query → pre/post-transformation frames → value calculation → formatter → visualization**, while keeping units, denominators, time ranges, No data, permissions, and cross-signal drilldown paths explicit.
