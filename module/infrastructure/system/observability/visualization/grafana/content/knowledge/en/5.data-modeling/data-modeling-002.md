# Data fields, value types, labels, and display configuration

## 1. Why understand the data model before building a dashboard?

The same query result can be displayed by Grafana as a time series line, table, stat, or gauge. However, a panel is only meaningful when the builder understands **what fields the data contains, what type each field has, which objects the labels distinguish, and whether the display unit is appropriate**.

For example, a query returns `0.035`. If that is an **error rate as a fraction of 1**, the panel can display `3.5%`; if the unit is mistakenly configured as **Percent (0–100)**, viewers instead read `0.035%`. Two charts can use the exact same input numbers yet lead to completely different operational decisions.

This lesson belongs to the **Data Modeling** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. The module scope is designing Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources, combining Explore, panels, variables, transformations, signal linking, permissions, and provisioning for incident analysis. Therefore, we examine the data model from both sides: **the source emitting signals** and **the result a Grafana panel receives to display**.

After this lesson, learners will be able to:

1. Distinguish **field**, **field type**, **field value**, **field label**, and **field configuration** in Grafana results.
2. Inspect metrics/logs/traces queries to identify **measurement units**, **timestamps**, **grouping labels**, and **context fields**.
3. Choose the display type suited to the data: time series, stat, table, logs, or trace waterfall.
4. Apply **standard options**, **field overrides**, **value mappings**, and **transformations** purposefully.
5. Avoid misleading mistakes such as confusing `0` with `No data`, changing the display unit without changing the measurement, or using labels with excessively high cardinality.

## 2. From source data to data frames in Grafana

Grafana communicates with **data source plugins**. Each plugin queries a data source and provides results in a form Grafana can process. A core model in Grafana is the **data frame**: a collection of **fields** with the same number of elements, where each field has a name, data type, array of values, and associated metadata.

```mermaid
flowchart LR
  S["Data source<br/>Prometheus / Loki / Tempo / SQL"] --> Q["Data source query<br/>Query and time range"]
  Q --> F["Data frame(s)<br/>Fields · Types · Values · Labels"]
  F --> T["Transformations<br/>Restructure results if needed"]
  T --> C["Field configuration<br/>Units · Decimals · Mappings · Overrides"]
  C --> V["Visualization<br/>Time series · Stat · Table · Logs"]
```

Not every plugin and query produces the same number of frames or the same field layout. A time series query may return multiple series; a table query may return numeric and string columns; logs/traces results also have specialized structures suited to Explore. The diagram above illustrates the **conceptual processing flow**, not a claim that every plugin goes through the exact same transformation steps.

### 2.1. Example of a tabular data frame

Suppose a result has been normalized into the following table:

| Time | service | environment | requests_per_second | error_ratio |
| --- | --- | --- | ---: | ---: |
| 10:00:00 | checkout | prod | 120 | 0.012 |
| 10:01:00 | checkout | prod | 135 | 0.035 |
| 10:02:00 | checkout | prod | 128 | 0.018 |

In this tabular view:

- `Time` is a **time field**.
- `service` and `environment` are **string fields**.
- `requests_per_second` and `error_ratio` are **numeric fields**.
- Rows hold specific **values** at each timestamp.

If a Prometheus query returns time series results, `service="checkout"` and `environment="prod"` are usually attached to **labels of a series** rather than appearing as two string columns in every row. Distinguishing these two representations helps prevent confusion between **series labels** and **a field displayed as a column**.

### 2.2. Example of a metrics series with labels

A series is identified by metric name and label set, for example:

```text
http_requests_total{
  service="checkout",
  environment="prod",
  instance="checkout-01",
  status="200"
}
```

Series values change over time, while the label set identifies the **specific object the series measures**. When a query uses `sum by (service)`, Grafana receives results aggregated by service, so labels like `instance` and `status` may no longer exist in the returned series.

**Key takeaway:** returned data determines what information is available. If the query already dropped `instance`, a field override or ordinary transformation **cannot recover the original instance values**. To break down by instance, you must modify the query or use another result source.

## 3. Field: name, data type, values, labels, and metadata

In the data frame model, a field can be understood via these properties:

| Property | Meaning | Example |
| --- | --- | --- |
| **Name** | Field name provided by the data source or transformation | `Time`, `Value`, `latency_p95_seconds` |
| **Type** | Value type that Grafana uses for processing | time, number, string, boolean |
| **Values** | Observations in the field | `120`, `135`, `128` |
| **Labels** | Metadata identifying the series, when present | `service=checkout`, `environment=prod` |
| **Config / display metadata** | Rules for presenting the field | unit, display name, decimals, thresholds |
| **State / nulls** | Data can be missing or invalid at certain positions | `null` when no observation exists |

In practice, keep these clearly separate:

- **Field type** describes the processable data format. Numeric fields can be inputs for math or numeric axes; time fields define the X-axis of a time series.
- **Field labels** describe the target object or grouping dimension, not the measured value itself.
- **Field configuration** determines how viewers **read** values. Assigning `milliseconds` does not multiply a result measured in seconds by 1,000; units and conversions must be kept consistent.
- **Panel visualization** determines presentation style and interactive behavior. The same numeric field can be plotted as a time series or reduced to a single representative value in a stat panel.

### 3.1. Common field types

| Type | Suitable data | Common usage | Common mistake |
| --- | --- | --- | --- |
| **Time** | Timestamps | X-axis for time series, log timestamp | Wrong timezone, mistaking timestamp for string |
| **Number** | RPS, errors, CPU, latency, ratios | Time series, stat, bar, gauge, calculations | Wrong unit, incorrect sums/averages |
| **String** | Service, route, message, status text | Table column, entity name, event info | Treating string `"42"` as number `42` |
| **Boolean** | True/false state | Table or value mapping to On/Off | Mistaking Boolean for a continuous number |
| **Other specialized types/structures** | Plugin results, traces, or complex data | Appropriate visualization/Explore view | Assuming every result has `time + number` shape |

Do not treat Prometheus's `Counter`, `Gauge`, and `Histogram` as three different Grafana **field types**. Those are **metric semantics at the source**. When a query produces a numeric value, Grafana still relies on understanding how it was aggregated from the source metric so it is not displayed misleadingly.

### 3.2. Null, No data, NaN, and zero

The following four cases are not equivalent:

| State | Possible meaning | Interpretation |
| --- | --- | --- |
| **0** | Observation with a value of zero | May truly be zero errors, or a calculation returning 0 |
| **null** | A cell/position has no value | Could be a missing sample, missing field, or join outcome |
| **No data** | Query or panel received no matching data | Check source, time range, filters, permissions |
| **NaN / ±Inf** | Undefined or infinite numeric result | Can arise from operations like division by 0 |

For example, the ratio `errors / requests` is undefined when the denominator is 0. If the panel automatically replaces missing data with 0% errors, viewers may mistakenly assume the system is healthy. Review the calculation semantics and how missing states are presented.

## 4. Labels: grouping dimensions and series identity

A **label** is a key–value pair, such as `service="checkout"`, `environment="prod"`, `cluster="hcm-1"`. Labels help filter, group, and compare data. For time series metrics, **each distinct combination of labels can create a separate series**.

### 4.1. Labels in Prometheus

Suppose metric `http_requests_total` has labels:

```text
service="checkout"
environment="prod"
instance="checkout-01"
route="/checkout"
status="200"
```

To view throughput by `service` and `route`:

```promql
sum by (service, route) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

The result is **requests/s for each combination of service and route**. Because the aggregation only keeps `service` and `route`, labels `instance` and `status` no longer exist in the resulting series.

To compare instances, change the grouping to `sum by (service, instance)`. To compute an error rate, define numerator and denominator with the same filter scope; **you cannot derive an error rate from a total-requests series alone once the `status` label has been dropped**.

### 4.2. Labels in Loki and fields extracted from logs

Loki uses **stream labels** to organize and select log sets. Example:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

In JSON logs, fields like `level`, `duration_ms`, and `trace_id` can be extracted for filtering/display without turning every field into an index label:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

Distinguish **stream labels used to select data** from **fields parsed from the content of each log event**. Although a parser can create labels during LogQL execution, that does not mean every field was already an index label at ingest time. Fields like `trace_id` usually have highly varied context values; turning them into per-request index labels can cause cardinality to spike sharply.

Counting error log occurrences does not automatically equal the number of failed requests, since a single request can emit multiple logs or none at all.

### 4.3. Attributes in Tempo and relationship to labels

A distributed trace contains spans, typically carrying **resource attributes** such as service name and **span attributes** such as HTTP method, status code, or database operation. You can think of them as descriptive dimensions for searching/investigating, but avoid calling all of them **metric labels**. Indexing, querying, and cost characteristics of traces can differ from Prometheus and Loki.

In Explore with Tempo, learners typically search traces by service and relevant attributes/spans, then open the **trace waterfall** to inspect step order and durations. If logs contain `trace_id`, properly configured data links can open the corresponding trace. This field serves **event correlation**, not as a label creating a dedicated metric series per request.

### 4.4. Choosing labels purposefully

| Context field | Where to place it, depending on source | Reason |
| --- | --- | --- |
| `service`, `environment` | Metric labels, Loki stream labels, resource attributes | Stable, useful for filtering and grouping |
| `cluster`, `region` | Appropriate labels or attributes | Blast-radius analysis |
| Normalized `route` | Metric label if bounded in count | Latency and error breakdown by API |
| `status_code` | Metric label when appropriate | Build error ratios by response code group |
| `trace_id`, `request_id` | Log fields, trace context | Correlate individual requests without creating separate metric series |
| `user_id`, URLs with dynamic IDs | Usually should not be metric/index labels | High cardinality risk and sensitive data exposure |

**Cardinality** is the number of distinct label combinations. For example, 10 services × 3 environments × 100 instances × 20 routes × 5 status groups could theoretically create a huge number of series if every combination occurs. High cardinality increases storage load, cost, and query complexity; choose labels based on operational questions rather than attaching every collectible field.

## 5. Data types and metric semantics drive the query

Before configuring a panel, identify whether a metric is a **counter, gauge, or histogram** and what its native unit is. This is a property of the source data, not a visualization toggle.

| Source metric | Meaning | Usually appropriate query | Result unit |
| --- | --- | --- | --- |
| Counter `http_requests_total` | Cumulative request count | `rate()`, `increase()` | Requests/s or requests in window |
| Gauge `requests_in_flight` | Requests currently in flight at measurement time | Instant value, `sum by (...)` if meaningful | Requests |
| Classic histogram `http_request_duration_seconds_bucket` | Cumulative buckets of duration | `histogram_quantile()` over aggregated bucket rates | Seconds |
| Counter by status | Request count by response code | Numerator/denominator from rates with same scope | Fraction of 1 or % |

### 5.1. Using correct semantics when choosing numeric fields

Assume the metrics and labels below **are already instrumented in the lab**.

**Throughput RPS:**

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
```

This is a per-second rate; choose panel unit **requests/s**. If the query returns a cumulative counter yet is labeled “requests/s”, the dashboard is semantically wrong.

**HTTP 5xx error ratio:**

```promql
sum(rate(http_requests_total{
  environment="prod",
  service="checkout",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  environment="prod",
  service="checkout"
}[5m]))
```

The result is on a **0–1 scale** when there is a valid denominator. Choose **Percent (0.0–1.0)** so the panel formats `0.035` as `3.5%`; if you multiply by 100 in PromQL, you must choose **Percent (0–100)**. Avoid multiplying by 100 **twice** or forgetting to scale in both query and config. If there is no traffic or no matching error series, handle empty/undefined results according to real data; do not default to inferring 0%.

**p95 latency from a classic histogram:**

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[5m])
  )
)
```

Because the native metric is in **seconds**, the result is in seconds. You can display it in milliseconds using a **verified formatting/scaling option**, or multiply by 1000 in the query and set unit milliseconds. Do not slap an `ms` symbol onto `0.8` meaning `0.8 seconds` and assume it became `800 ms`. If using a Grafana unit family that auto-scales time units, verify with a known example that the displayed number keeps the right semantics.

**Do not average per-instance p95 values** to compute a service-wide p95: quantiles must be calculated from histogram data or sufficient observations at the aggregated scope. Native histograms have their own syntax and behavior; do not blindly copy classic histogram queries.

## 6. Choosing result shape for display: time series vs. table

### 6.1. Time series results

Time series require **timestamps and values over time**. For an RPS metric by `service`, multiple series may appear:

| Time | checkout RPS | payment RPS |
| --- | ---: | ---: |
| 10:00 | 120 | 115 |
| 10:01 | 135 | 127 |
| 10:02 | 128 | 121 |

A *wide* representation has one time field and multiple numeric fields. A *long* representation can have `time`, `service`, and `value` columns that need proper identification/conversion to draw multiple series. Exact conversion behavior depends on data source type and available transformations.

**Time series** fits trend-related questions: when errors started rising, how long p95 stayed elevated, how service RPS evolved. Without a properly typed timestamp, Grafana may not render as expected; a timestamp column typed as string does not automatically become time just because the column is named `time`.

### 6.2. Tabular results

Tables fit when you need to **read individual records** or compare multiple attributes at once:

| route | request_rate | error_ratio | p95_seconds |
| --- | ---: | ---: | ---: |
| `/checkout` | 120 | 0.035 | 0.81 |
| `/cart` | 85 | 0.008 | 0.24 |
| `/catalog` | 210 | 0.004 | 0.15 |

Each field can be configured individually:

- `request_rate` → unit requests/s.
- `error_ratio` → Percent (0.0–1.0).
- `p95_seconds` → duration/seconds, appropriately rounded.
- `route` → text; add a route-scoped data link if a detail dashboard exists.

Note the table above is just a **ready-made illustrative result**. To build a real table from multiple queries or multiple frames, determine how to join by `route`, how to handle missing values, and align time ranges.

### 6.3. When to use Stat, Gauge, or Bar chart?

- **Stat:** the on-call engineer needs one representative value such as current error ratio; explicitly state whether the panel uses **last**, **mean**, **max**, or another reduction. “Last not null” does not mean “at the current moment” if data stopped updating.
- **Gauge:** values with a **meaningful scale/bounds**, such as capacity utilization or percentages; min/max must match the unit. Do not set max=100 for a 0–1 value.
- **Bar chart or table:** rank routes, environments, or clusters by a defined metric. Avoid ranking solely by p95 when a route has very few requests, as low-sample results can be noisy.
- **Logs/trace waterfall:** event records and span chains typically need dedicated Explore interfaces to preserve timestamps, messages, and span relationships.

## 7. Field configuration: interpreting a value accurately

In the panel editor, **Standard options** and related settings can be applied per field. Menu names and locations may vary across Grafana versions or visualization plugins, but the semantic principles stay the same.

| Setting | Effect | Good example | Pitfall to avoid |
| --- | --- | --- | --- |
| **Display name** | Friendly name for field/series | `Checkout error rate` | Name describing a different metric than the query |
| **Unit** | Format numbers and units on the panel | Percent for ratios, seconds for latency | Wrong scale unit; assuming changing the symbol changes the measurement |
| **Decimals** | Number of decimal places shown | `3.5%` instead of `3.53271%` | Over-rounding hides small changes |
| **Min / Max** | Axis or display domain bounds per visualization | 0–100 for 0–100% scale | Truncating data range making charts look artificially flat |
| **Thresholds** | Highlight notable levels with colors/lines | Error rate > agreed operational threshold | Arbitrary thresholds without SLO/definition |
| **Value mappings** | Map values or ranges to display labels | `true` → `Healthy` when matching field meaning | Mapping `null` → `Healthy` and hiding missing data |
| **No value** | Text shown when there is no value to display | `No data` / `Unknown` | Assuming missing data means 0 |
| **Data links** | Open another dashboard/Explore/URL with context | From error series to logs for current service and time | Link drops labels and time range |
| **Color / style** | Emphasize state or distinguish series | Consistent colors by threshold and context | Treating red/green colors as proof of root cause |

### 7.1. Unit is presentation; the measurement still must be verified

For example, ratio `0.035` is interpreted very differently depending on configuration:

| Query value | Configuration | Expected reading |
| ---: | --- | --- |
| 0.035 | Percent (0.0–1.0) | 3.5% |
| 3.5 | Percent (0–100) | 3.5% |
| 0.035 | Percent (0–100) | 0.035% — wrong if expecting 3.5% |
| 350 | Milliseconds | 350 ms, if source actually returns milliseconds |
| 0.35 | Seconds | 0.35 s; equivalent to 350 ms in meaning |

For durations, some Grafana unit options **automatically scale presentation by magnitude**. Read a known test value and confirm the conversion logic; do not rely on the unit name while ignoring the native unit of the metric.

### 7.2. Thresholds and value mappings do not replace alerting

Thresholds highlight a value in the UI, such as turning red when error rate exceeds 1%. That **does not mean** Grafana has created an alert rule, evaluation schedule, or notification channel. Operational alerting requires configuring dedicated alerting with an appropriate query, evaluation window, condition, and routing.

Value mapping also only controls **display**. If source data returns `null`, mapping it to “OK” does not make the service healthy. Missing-data states should be handled transparently.

## 8. Field overrides: applying settings to the exact fields needed

**Overrides** let you select a group of fields by criteria and apply specific settings. This is useful when a table or time series contains fields of different types.

For instance, a table has three numeric fields: `requests_per_second`, `error_ratio`, `p95_seconds`. You cannot set **one shared unit** and still interpret all three accurately. Instead, you can:

1. Keep general standard options at sensible defaults.
2. Create an override targeting `requests_per_second` → requests/s.
3. Create an override for `error_ratio` → Percent (0.0–1.0), appropriate decimals.
4. Create an override for `p95_seconds` → seconds; thresholds per agreed targets.
5. Verify each table column or each series whenever field names/labels change.

Depending on visualization and version, fields can be matched by **exact name**, **regex name match**, **field type**, **query/ref ID**, or supported conditions. Regex matchers are flexible but can accidentally match too many fields after a query changes; always verify the applied scope.

**Order and scope of configuration matter:** when a field receives multiple options, field-specific/override settings can supersede general options; if multiple overrides match, the result depends on how Grafana evaluates rules. Inspect the actual field config and preview rather than assuming one override always wins across versions.

### 8.1. Series names must preserve label context

Suppose a dashboard has multiple `http_requests_total` series by `service`. If all of them are renamed to “Request rate”, the legend may show lines that are **hard to tell apart**. Display names should preserve context like `checkout — prod`, `payment — prod`, or use series-based labels when returned data contains suitable labels.

A nicely formatted display name **does not change the identity of a series in Prometheus**. If you need to compare by `route`, you must keep `route` in the query result or provide the corresponding field, not merely add the word “Route” to the display name.

## 9. Transformations: restructuring results before display

**Transformations** run on data already returned by the data source so the panel can filter, combine, organize, or compute derived values. This is a Grafana-side processing step for presentation; it **does not modify original data** in Prometheus, Loki, or Tempo.

| Need | Often suitable transformation | Note |
| --- | --- | --- |
| Hide technical fields, reorder or rename columns | **Organize fields** | May expect a suitable frame; re-check names after query changes |
| Convert series labels to table columns | **Labels to fields** | Can only expose labels still present in the result |
| Pick one summary value from many points | **Reduce** | Last, max, and mean have different semantics |
| Keep only certain fields | **Filter fields by name** | Regex/field names may break when the source query changes |
| Compute a field from existing fields | **Add field from calculation** | Ensure consistent units, scope, and row alignment |
| Join results by a key field | Appropriate **Join by field / Merge** | Avoid joining wrong entities, mismatched timestamps, or duplicating rows |
| Normalize data types when needed and supported | **Convert field type** | Invalid strings can turn into missing values |

### 9.1. Example: from per-route series to an operations table

Suppose Prometheus returns RPS values per route with `service` and `route` labels. To build a table:

1. Query metrics by `route`, preserving analysis labels with `sum by (service, route)`.
2. Pick an appropriate result mode, e.g., **instant query** when you want one representative value at view time; exact mechanics depend on the data source/query editor.
3. Use **Labels to fields** if needed to turn `service` and `route` into columns.
4. Use **Organize fields** to hide unnecessary columns, assign clear names, and reorder.
5. Use **field overrides** for RPS, error ratio, and latency; do not apply a single unit to all fields.
6. When combining multiple queries, confirm results are joined on **both route and service**. Joining only by route can mix up different environments.

**Common mistake:** joining an RPS table keyed by `(service, route)` with a p95 table keyed by `(route)` and implicitly assuming the same scope. Before joining, verify keys and filter conditions on both sides.

### 9.2. When should calculations happen in the data source instead of transformations?

Calculations requiring awareness of metric types, time windows, or source labels should generally happen at the source:

- Computing `rate()` of a counter in Prometheus.
- Computing p95 from a histogram at the desired aggregation scope.
- Filtering logs by labels and content before shipping excessive data to the panel.
- Selecting relevant traces/spans in Tempo.

Transformations are suited for **presenting and combining results already computed properly**. They cannot restore a label dropped by the query, reconstruct uncollected logs, or fix a ratio with the wrong denominator.

## 10. Linking data across panels, Explore, logs, and traces

The field and label model also determines the ability to **navigate from an anomalous signal to concrete evidence**.

For example, when the error rate of `service="checkout"` rises:

1. From the metrics panel, open a data link to a detail dashboard or Loki Explore.
2. Pass **service, environment, and time range** to the target via appropriate variables/filters.
3. In Loki, filter logs by service, time, and relevant fields; if a log contains a valid `trace_id`, open the trace in Tempo.
4. In Tempo, inspect spans to see which dependency the request called and which step was slow.

```mermaid
flowchart LR
  M["Prometheus<br/>Error rate by service"] -->|service + environment + time| L["Loki Explore<br/>Contextual logs"]
  L -->|trace_id| T["Tempo Explore<br/>Trace waterfall"]
  M -->|Another data link| D["Detail dashboard<br/>Route and latency"]
```

**Conditions for linking to work:**

- Labels/field names across sources must have a **mapping convention**. Prometheus having `job` does not automatically mean Loki has `service` with the same value.
- Logs must carry a properly formatted `trace_id`; the trace must still exist in the backend and the user must have access permissions.
- Data links must pass the right context and encode values properly when constructing URLs. Adding a link button alone does not create relationships between signals.
- Dashboard variables change display scope, **not access control**. Permissions must be enforced in Grafana and the underlying data systems.

## 11. Practice: build two panels and one table from the data model

**Scenario:** the operations team wants to monitor `checkout` in `prod`. Prometheus has metric `http_requests_total` with labels `service`, `environment`, `route`, `status`. These are **hypothetical data** that learners should substitute with real names in the lab.

### Step 1 — Explore input data

In **Explore**, select the Prometheus data source and test a total query:

```promql
sum(rate(http_requests_total{
  service="checkout",
  environment="prod"
}[5m]))
```

Verify the query returns data in the view range, the unit is requests/s, and there are no data source errors. If data is missing, check metric names/labels before building panels.

### Step 2 — Create a Requests/s by route panel

Use PromQL:

```promql
sum by (route) (
  rate(http_requests_total{
    service="checkout",
    environment="prod"
  }[5m])
)
```

Select **Time series** and configure:

- Display name or legend including `route` info.
- Unit requests/s.
- Time axis matching the dashboard time range.
- Avoid rendering too many dynamic routes; consider a table or top-N filter based on the operational question.
- Optional data link to Explore logs filtered by `checkout` and the time range.

**Expected result:** one line per valid route; values have unit requests/s and can be verified in Explore.

### Step 3 — Create an Error ratio panel for checkout

Use a ratio query:

```promql
sum(rate(http_requests_total{
  service="checkout",
  environment="prod",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout",
  environment="prod"
}[5m]))
```

Choose **Time series** or **Stat** depending on the question. For a 0–1 ratio, set **Percent (0.0–1.0)**. If using Stat, verify whether the reduction is **Last not null** or another option and confirm data freshness. Do not set a 1% threshold as a universal rule if the team has no corresponding SLO or business requirement.

**Expected result:** ratio data with the right unit and transparent display when there is no traffic or no error series exists.

### Step 4 — Create a per-route breakdown table

Create a Table panel using the per-route RPS query or compatible additional results. In the editor, inspect the actual data frame/field names, consider **Labels to fields** and **Organize fields** to create `route` and `requests/s` columns. If adding per-route error ratio, compute it with the same scope and select exact join keys. Use overrides so each numeric field has the correct unit.

**Expected result:** learners can identify which route has high traffic and do not confuse the RPS column with error ratio.

### Step 5 — Verify meaning, not just UI

Try each in turn:

1. Change time range from 15 minutes to 1 hour and see if the data changes reasonably.
2. Simulate a no-data situation by picking a targeted range; confirm the panel does not label missing data as “0 errors”.
3. Cross-check the query in Explore with displayed names/labels in the panel.
4. If using variables, select a different service/environment and confirm the label matcher receives the right value.
5. If Loki/Tempo are available, follow a data link from a series and check that the target receives the right context.
6. Save the dashboard, reload the page, and confirm field options and overrides persist; for provisioned dashboards, check the configuration source per lab workflow.

## 12. Common data modeling mistakes

| Symptom | Possible cause | Approach |
| --- | --- | --- |
| Error value is 0.035 but panel displays 0.035% | Confusing 0–1 vs. 0–100 percent scale | Check if query multiplied by 100 and check chosen unit |
| p95 = 0.8 but panel shows 0.8 ms | Native metric is seconds, wrong display unit | Use seconds or perform a verified conversion to ms |
| A chart has thousands of series | Dynamic labels or query retains too many dimensions | Choose labels purposefully, normalize routes, aggregate properly |
| Every series is named “Latency” | Display name strips distinguishing labels | Keep key service/route/instance info in legend |
| Table joins RPS and p95 incorrectly | Missing join key or different time ranges | Verify keys, filters, time alignment |
| Numeric field is string so cannot plot | Data source/parser returns `"12.5"` instead of number | Check source schema; convert type if supported |
| Panel is empty though Explore has data | Variables, transformations, overrides, or ranges differ | Compare query and data frame step by step |
| Graph draws a line across missing samples | Null handling masks gaps | Configure missing-value handling per semantics |
| “No data” displays as “Healthy” | Value mapping or default masks missing data | Use an unknown state, check ingestion |
| Logs have trace IDs but trace won't open | Link unconfigured, bad trace ID, or retention expired | Check log field, data link, Tempo source, and permissions |
| Turn label into column name but values are missing | Label was dropped by aggregation | Update query to retain required dimension |
| Dashboard exposes out-of-scope data to viewers | Assuming variables restrict access | Configure permissions and protect data sources at the proper layer |

## 13. Checklist before sharing a dashboard

For each panel, answer in order:

- **Measurement name:** What does this field represent—cumulative counter, rate, gauge, ratio, or quantile?
- **Type and unit:** Is the data number/string/time; do native unit and display unit match?
- **Scope:** Which service, environment, route, time range, and grouping labels does the query filter?
- **Labels:** Do series in the legend distinguish entities properly; are there unstable/high-cardinality labels?
- **Missing values:** Are Null, NaN, No data, and 0 handled transparently?
- **Calculations:** Are ratio numerator/denominator, histogram method, stat reduction, and join keys correct?
- **Presentation:** Do Time series, table, stat, and field overrides serve the operational question?
- **Investigation path:** Can logs/traces be opened with the right context and permissions?
- **Persistence:** Is the dashboard Saved or managed properly via provisioning; does field config survive reload?
- **Verifiability:** Can you rerun the query in Explore and explain why the panel shows that exact value?

## 14. Summary

Data fields (*fields*) tell Grafana what **name, type, and values** a piece of output has; labels identify the **entity or grouping dimension**; field configuration and overrides determine **how users see and read the data**. Transformations help normalize and organize results for display, but they do not replace semantically valid queries at the source.

Understanding the relationship among **metric semantics, field types, labels, units, and visualization** is essential for building reliable dashboards. When metrics from Prometheus, logs from Loki, and traces from Tempo carry linkable context, Grafana not only plots charts but also helps operators move from anomalous numbers to concrete incident evidence.
