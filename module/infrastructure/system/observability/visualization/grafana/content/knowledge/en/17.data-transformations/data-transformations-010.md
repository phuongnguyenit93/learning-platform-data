# Inspecting Data Step by Step and Temporarily Disabling Transformations

## Learning Objectives

After completing this lesson, learners can:

- Explain the role of **transformations** in Grafana and distinguish **data returned by the backend**, **data frames after each transformation**, and **values displayed by the visualization**.
- Build a step-by-step inspection workflow for a transformation pipeline; use **Table view**, **Inspect/Query inspector**, transformation **Debug** tools where supported, and cross-checks in **Explore**.
- Temporarily **disable** a transformation to isolate the root cause of wrong data, then **re-enable it and run a final check** without accidentally saving a production dashboard missing a required transformation.
- Detect errors caused by transformation order, dropped rows, hidden columns, wrong join keys, lost labels, wrong reducers, wrong error-ratio units, and No data cases.
- Distinguish **disabling a transformation**, **hiding a series**, **disabling a query**, and **changing query conditions in the backend**.
- Verify a checkout incident-investigation table combining Prometheus metrics, Loki log data, and links to Tempo traces without over-interpreting beyond the evidence.
- Produce a reproducible verification log recording Ref IDs, data source UIDs, dashboard variables, time range, step-by-step input/output, and PASS/FAIL/NOT TESTED status.

## 1. Why Does a Panel Have Data Yet Still Show Wrong Results?

Suppose the checkout dashboard has a table "Request rate and HTTP 5xx rate by service." An on-call engineer sees:

| Service | Requests/s | HTTP 5xx/s | HTTP 5xx rate (%) |
| --- | ---: | ---: | ---: |
| checkout | 120 | 6 | 5.0 |
| payment | 40 | — | — |

They ask: **"Does payment have zero errors, or did the dashboard drop the result column?"**. Looking solely at `—` cannot answer that. At least four possibilities exist:

1. The Prometheus query returned no HTTP 5xx series for payment in the selected range.
2. The query returned data, yet a **Join** or **Filter** transformation dropped the payment row.
3. The HTTP 5xx field remains in the data frame, yet **Organize fields / field overrides** hid it.
4. The data source returned an error or lacked permissions while another query still returned requests/s.

Grafana does not simply plot the raw backend response verbatim. A panel can receive multiple queries, execute transformations in sequence, apply field options, and only then pass results to Stat, Table, Time series, Bar chart, or another visualization.

**Key lesson:** When a panel looks wrong, do not immediately tweak colors, thresholds, or field names. Identify **at which step the value was altered, dropped, or ceased to be present**.

> Transformations modify data **inside the Grafana panel processing pipeline**; they do not alter counters in Prometheus, log lines in Loki, or spans stored in Tempo.

## 2. The "Input → Transformation → Output" Model

Illustrative processing chain:

~~~mermaid
flowchart TD
    A["Prometheus/Loki/other backend"] --> B["Queries A, B... / response"]
    B --> C["Raw data frames: Time, Value, labels..."]
    C --> D["Transform 1: Labels to fields"]
    D --> E["Transform 2: Join by field"]
    E --> F["Transform 3: Add field from calculation"]
    F --> G["Transform 4: Organize / Filter"]
    G --> H["Field options / overrides"]
    H --> I["Table, Stat, Time series..."]
    I --> J["User sees values and drilldowns"]
~~~

This is a conceptual model. Actual frame shapes, transformation names, and engine behavior depend on Grafana version, data source type, query format, and configured order.

Define:

~~~text
D0 = Data returned by queries before transformations
D1 = T1(D0)
D2 = T2(D1)
D3 = T3(D2)
...
Dn = Data after the final transformation
V  = Visualization(Dn, field options, overrides)
~~~

When a value in `V` is wrong, ask two questions:

- **Wrong computation or dataset?** Inspect `D0 → D1 → ... → Dn`.
- **Right data, wrong rendering?** Inspect `Dn → V`: unit, decimals, display name, mappings, hidden fields, reducer, or chart axes.

### 2.1. A Data Frame Is More Than Just Values

Grafana typically represents results using **fields** with names, data types, value arrays, and metadata/labels. Example:

| Field | Type | Meaning |
| --- | --- | --- |
| `Time` | Time | Measurement or query evaluation timestamp |
| `Value` | Number | Metric value |
| `service` | String/label | Service group |
| `environment` | String/label | Environment |
| `trace_id` | String | Trace identifier if present in logs |

A transformation can modify **row counts, field counts, field types, names, labels, or values**, depending on its function. This explains why override rules matching old names or data links referencing old fields stop matching when the transformation chain changes.

### 2.2. Layers Are Not Equivalent

| Layer | What You Can Verify | What Cannot Be Concluded from That Layer Alone |
| --- | --- | --- |
| Backend query | Metrics/labels, log streams, trace results, query errors | Whether the final panel retains all fields |
| Pre-transformation data frames | Dataset actually received by the panel | Whether downstream join, calculate, or filter steps are accurate |
| Input/output of each transformation | Exact step that renamed, modified values, or dropped rows | Whether the data source will keep having data indefinitely |
| Visualization | Values, colors, labels, axes, and tooltips visible to responders | Whether hidden data truly does not exist at the source |

## 3. Before Debugging: Lock Down Test Conditions

Comparing before and after transformations is meaningful only when **query conditions stay constant**.

Record at least:

| Property | Example to Record |
| --- | --- |
| Dashboard and panel | `Checkout – Service details / Error rate table` |
| Data source UID | E.g., `metrics-prod`, not just display name |
| Query Ref IDs | `A` for requests/s, `B` for HTTP 5xx/s |
| Time range | 14:00–14:30 UTC+7, specific date; or equivalent absolute window |
| Variables | `environment=production`, `service=checkout,payment` |
| Query mode | Instant vs. Range; query format Table/Time series if applicable |
| Query step and window | Step 30s; `rate(...[5m])` or interpolated `$__rate_interval` |
| Data source errors | Yes/no; permissions/tenant |
| Transformation chain | Names and order T1, T2, T3... |

Do not record credentials or tokens. If a dashboard uses a relative range like "Last 15 minutes," data shifts mid-debugging. For lab exercises or reproducible incident analysis, prefer **absolute time ranges**; if testing live data, record the exact check time.

### 3.1. Edit Only in Authorized Environments

- If a production dashboard serves on-call responders, consider **creating a test copy in Grafana** or working in Edit mode **without saving** until the original config is restored.
- If a dashboard is **provisioned**, check the source of truth and edit policy rather than assuming UI changes survive sync.
- Never bulk-delete transformations or overwrite a shared panel while another team is editing it.
- Never disable an alert rule just to debug panel colors: transformations and alert evaluation are separate mechanisms.

**Temporarily disabling to diagnose** is not **permanently deleting from the dashboard**.

## 4. Distinguishing Data-Inspection Tools in Grafana

Grafana provides inspection views at multiple levels. Exact naming and capabilities depend on version, plugins, and permissions.

### 4.1. Explore: Verify the Question Against the Backend

Open **Explore** with the matching data source UID, query, interpolated variables, time range, and tenant. Explore reveals **what PromQL/LogQL/TraceQL returns** before entering the panel's transformation chain.

Example:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      service=~"checkout|payment"
    }[5m]
  )
)
~~~

This is an illustrative query. If Explore shows both `checkout` and `payment` series while the Table panel displays only `checkout`, inspect **differences in panel queries, transformations, overrides, and visualization** instead of blaming the exporter.

### 4.2. Table View in the Panel Editor

For many panel types, **Table view** or tabular data view helps inspect fields and rows instead of staring at a chart.

However, Table view data **may already reflect panel processing steps**, rather than the raw response. To confirm what enters T1, use a view **before transformations** or the step debug tool rather than trusting the label "Table view" alone.

### 4.3. Inspect and Query Inspector

Areas like **Inspect → Data**, **Query inspector**, or **Panel inspect** can display:

- The query request after Grafana interpolates variables and macros.
- Data source UID or query metadata.
- Responses and backend error messages.
- Frame/field/row counts, depending on plugin and panel export mode.
- Execution timing or diagnostic info where supported.

Some UIs offer a toggle to **apply or bypass panel transformations** when viewing/exporting data. Never assume Inspect Data is always raw or always final: check **the active toggle state**.

### 4.4. Debugging a Single Transformation

In Grafana versions offering a **Debug** tool inside the transformations list, authors can inspect **input and output** for the selected transformation. This is especially valuable for wide tables or transformations emitting multiple data frames.

If your version lacks step-by-step input/output Debug, test using a **sandbox copy** enabling only up to T1, then up to T2, and comparing outputs. Never claim you verified step-by-step input/output when the UI only showed the final result.

## 5. Step-by-Step Verification Workflow for a Transformation Chain

Suppose a panel has:

~~~text
T1: Labels to fields
T2: Join by field (service)
T3: Add field from calculation
T4: Filter data by values
T5: Organize fields
~~~

Follow the **one change at a time** rule:

1. **Capture initial state in notes:** panel name, variables, time range, Ref IDs, data source UID, full transformation list, and visibility config.
2. **Inspect D0:** run A/B in Explore or view pre-transformation responses with available tools; record fields and representative rows.
3. **Inspect T1:** compare input/output; verify whether labels became columns or got renamed/dropped.
4. **Inspect T2:** check row counts, `service` key, and any dropped or duplicated rows after Join.
5. **Inspect T3:** hand-calculate a few rows to verify the formula and units.
6. **Inspect T4:** verify filter conditions, 0/null/NaN cases, and which rows were excluded.
7. **Inspect T5:** confirm whether a column was merely **hidden/renamed** or already disappeared earlier.
8. **Temporarily disable one suspect transformation** and observe changes; do not edit queries or variables simultaneously while isolating causes.
9. **Re-enable or fix that single step**, then re-verify the **entire chain**.
10. **Apply/Save per permissions** and reopen the dashboard once the final state is verified.

### 5.1. Step-by-Step Log Template

| Step | Input | Output | Rows | Conclusion |
| --- | --- | --- | ---: | --- |
| D0 / Query A | PromQL | service, requests/s | 3 | Includes checkout, payment, inventory |
| D0 / Query B | PromQL | service, 5xx/s | 2 | Missing `inventory` series |
| T1 / normalize | Two frames | Two tables with `service` column | 3 + 2 | Key names unified |
| T2 / Join | Two tables | One joined table | 2 | `inventory` dropped by inner join |
| T3 / Calculate | Two numeric columns | Adds `error_percent` | 2 | Row-by-row formula computed |
| T4 / Filter | Table with `error_percent` | Only rows > 1 | 1 | `payment` may be filtered out |
| T5 / Organize | Filtered table | Display columns | 1 | Columns renamed/hidden |

Numbers above are illustrative. **Do not automatically label Join wrong** solely because row count decreased; if the business requirement is showing only services with both metrics, inner join may be right. Correctness depends on **the question the table is designed to answer**.

### 5.2. Record Schema, Not Just Row Count

For instance, from T1 to T2 row count stays 3, yet `error_rate` changes from number to string. Checking only row counts misses that bug. At every step, inspect:

- **Field names** and types.
- Required labels/metadata.
- Rows and keys.
- Nulls, NaN, Inf, or gaps.
- Units and semantics.
- Sample values for the entities under investigation.

## 6. Temporarily Disabling a Transformation to Isolate Faults

**Disabling** a transformation is a diagnostic test: comparing results **with** and **without** $T_k$ under identical conditions.

### 6.1. Safe Procedure

1. In the panel editor, open the **Transformations** list.
2. Locate the suspect transformation and its exact position.
3. If your version provides a **toggle / eye icon / Disable transformation**, disable **only that single step**.
4. Inspect the output and record how fields/rows change.
5. **Re-enable it** before testing another step, or fix/remove it on a test copy under change review.
6. Verify the entire downstream chain after any edit; steps following $T_k$ may depend on $T_k$'s output schema.
7. Save the final configuration only after testing all expected states.

Icon names, toggle positions, and per-step disable support vary by Grafana version. If your version **does not support** disabling individual steps, use an authorized editable panel copy or step-by-step inspection—**never delete transformations directly from a live production dashboard just to test**.

### 6.2. What Do Test Results Prove?

| After Disabling $T_k$ | What You Can Infer | What You Cannot Infer Yet |
| --- | --- | --- |
| `payment` row reappears | $T_k$ or downstream steps relate to the missing row | $T_k$ is definitely wrong operationally |
| Percentage jumps from 500% to 5% | $T_k$ affects calculation/unit scaling | Source query is right across all time ranges |
| Panel reports missing-field error | Downstream steps depend on a field emitted by $T_k$ | Backend dropped the field |
| No visible change | $T_k$ has no effect on this particular dataset | $T_k$ is always useless and safe to delete |
| Query duration unchanged | Disabling $T_k$ did not alter backend query execution in this test | $T_k$ carries zero processing cost |

### 6.3. Disabling a Transformation Is Not Disabling a Query

**Transformations** normally run after queries return data. Disabling T4 does not automatically stop Queries A/B from running in Prometheus or Loki. To cut backend load, inspect **queries, time ranges, refresh intervals, filters, caching, and data source performance**, rather than disabling a panel step.

Similarly:

- **Hide field / Hide in visualization:** affects display only depending on panel capabilities.
- **Disable query:** prevents a query from running or participating in processing, depending on editor mechanics.
- **Remove transformation:** permanently alters the chain, unlike a temporary test.
- **Alert rule:** separate evaluation logic; not disabled merely because you toggled a panel transformation.

### 6.4. Never Save While in a Diagnostic State

If you disabled Filter to check why low-error services disappeared, a table might suddenly render hundreds of rows. Never hit Save and leave when:

- Title, units, scope, and permissions are unverified.
- You have not confirmed whether that Filter was an intentional requirement (e.g., Top N).
- Dependent calculations remain disabled or broken.
- Multi-value/All variable selections have not been tested.

Save only a **designed, verified, and reviewed configuration**, never a mid-debugging state.

## 7. Example A: Filter Drops Zero-Value Rows

Suppose a query returns:

| service | http_5xx_per_second |
| --- | ---: |
| checkout | 2.4 |
| payment | 0.0 |
| inventory | 0.0 |

After **Filter data by values** keeping `http_5xx_per_second > 0`:

| service | http_5xx_per_second |
| --- | ---: |
| checkout | 2.4 |

**Diagnostic problem:** On-call responder does not see `payment` in the Table.

### Step-by-Step Verification

1. In Query inspector or pre-Filter view, confirm `payment` exists with value `0.0`.
2. Inspect Filter condition: is `> 0` targeting the right numeric field?
3. Temporarily disable Filter; do `payment` and `inventory` reappear?
4. If yes, the missing rows are caused by **panel display/filtering rules**, not Prometheus missing series.
5. Re-enable Filter if the intended panel is "Services currently experiencing HTTP 5xx/s > 0."
6. Update title/description so viewers know it is a **filtered subset**, not "All services."

### Value 0 Differs from an Absent Row

If the original Query **did not return a `payment` row**, never assume "payment = 0 errors." There may be zero traffic, missing metrics, wrong labels, stale series, or an uninitialized 5xx counter. Fill 0 only when source semantics and data explicitly justify it.

**Note:** When filtering by value on a time series, verify whether the condition filters **rows/points or fields**. Generic labels do not guarantee identical filtering granularity across all frame types.

## 8. Example B: Join Drops Rows or Multiplies Row Counts

Suppose two instant queries return tables normalized to:

**Query A — requests/s**

| service | requests_per_second |
| --- | ---: |
| checkout | 120 |
| payment | 40 |
| inventory | 60 |

**Query B — HTTP 5xx/s**

| service | http_5xx_per_second |
| --- | ---: |
| checkout | 6 |
| payment | 1 |

### 8.1. Inner Join

Using Join by field `service` keeping only keys present in both sources yields:

| service | requests_per_second | http_5xx_per_second |
| --- | ---: | ---: |
| checkout | 120 | 6 |
| payment | 40 | 1 |

`inventory` vanished **after Join**, even though Query A had `inventory`'s requests/s. Temporarily disabling Join and viewing both source tables isolates the cause.

### 8.2. Outer Join

Choosing a join mode that retains keys present on only one side (where supported by your version) yields:

| service | requests_per_second | http_5xx_per_second |
| --- | ---: | ---: |
| checkout | 120 | 6 |
| payment | 40 | 1 |
| inventory | 60 | null |

Here `null` **does not automatically mean 0 HTTP 5xx/s**. Query B might omit series when no errors occurred, or it could be a missing metric or mismatched label.

### 8.3. Wrong Join Key

Suppose Query A groups by `service, environment` while Query B groups only by `service`. If `checkout` runs in both staging and production, joining solely on `service` can attach production results to staging or duplicate rows.

Before joining, verify:

- Queries share **the same environment, tenant, and time range**.
- The join key uniquely identifies the entity, e.g., `service + environment`.
- For time series, join on **Time** and matching labels rather than pairing samples from different timestamps.
- Check how many rows exist per key on each side; aggregate before joining if needed.
- Decide whether single-sided rows should be kept or dropped.

If Join turns 3 rows into 9, look for **duplicate keys or a many-to-many join**. Changing Display name will never fix duplicated request numbers.

### 8.4. Join Diagnostic Log

~~~text
Query A: 3 service keys
Query B: 2 service keys
T2 Inner join: 2 service keys
T2 disabled: inspected both input tables
Conclusion: inventory dropped because no matching key exists in B
Decision: use outer join preserving null or keep inner join
          and update title per table specification
~~~

This is a conclusion **about the join**, not a conclusion about whether `inventory` is healthy or broken.

## 9. Example C: Calculation Produces the Wrong Error Rate

From the joined table:

| service | requests/s | HTTP 5xx/s |
| --- | ---: | ---: |
| checkout | 120 | 6 |
| payment | 40 | 1 |

To get percentage HTTP 5xx rate:

\[
\text{HTTP 5xx rate (\%)} =
100 \times \frac{\text{HTTP 5xx/s}}{\text{Requests/s}}
\]

Result:

| service | Calculation | Error Rate |
| --- | --- | ---: |
| checkout | `100 × 6 / 120` | 5% |
| payment | `100 × 1 / 40` | 2.5% |

### 9.1. Inspecting Add Field from Calculation

When using **Add field from calculation** (or equivalent arithmetic), check:

1. Did you pick the right **two numeric fields** as numerator and denominator?
2. Is the operation `errors / requests` or inverted?
3. Was `100` multiplied in **either query or transformation**?
4. Is the new field a **0–1 fraction** or a **0–100 percentage**?
5. How are nulls, zero denominators, and Inf/NaN handled?
6. Does the calculation run **row-by-row for the same service**, without dividing one service's errors by another's requests?

**Double-100 error:** If the query already returns `5` on a 0–100 scale and the transformation multiplies by 100 again, the panel shows 500. A percent unit override only changes formatting—it cannot repair a broken formula.

**Inverted division:** `requests/errors` for checkout equals 20, not 20%. Naming the panel "Error rate" does not fix inverted semantics.

### 9.2. Comparing Against Backend Prometheus Calculation

An independent check computes the ratio directly in PromQL, keeping `service`:

~~~promql
100 *
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{environment="production"}[5m]
  )
)
~~~

This example uses counter `http_requests_total` and string HTTP code label `status`. Confirm metric and label existence. When the numerator series is absent or the denominator is invalid, output may be empty or undefined; **never assume No data means 0%**.

Compare PromQL output directly against Add field from calculation in the Table over the same time range and window. If they diverge, check timestamp alignment, grouping, transformations, and units before blaming the backend.

## 10. Example D: Reduce Strips Time Context

A Time series has hypothetical points:

~~~text
14:00  0 HTTP 5xx/s
14:01  0 HTTP 5xx/s
14:02  12 HTTP 5xx/s
14:03  2 HTTP 5xx/s
14:04  0 HTTP 5xx/s
~~~

Different reducers answer different questions:

| Calculation | Illustrative Result | Question Answered |
| --- | ---: | --- |
| Last | 0 | What is the latest available point? |
| Max | 12 | What was the highest error rate among points? |
| Mean | 2.8 | What is the average of error-rate samples? |
| Total/Sum | 14 | Sum of **sample values**; not automatically total failed requests |

If a Table is built to **spot services that spiked**, Reducing via Last hides the 12 spike in the middle. Disabling Reduce or switching to Time series brings the spike back into view—which **does not mean Reduce had a bug**. Reduce accurately computed Last, yet Last answered **the wrong operational question**.

### 10.1. Last vs. Last (Not Null)

In some visualizations, `Last (not null)` picks the last valid value even when telemetry dropped out near the present. For health status, showing an old green value can mislead responders into thinking live data is healthy.

Distinguish:

- **Last value:** a value-selection rule.
- **Data freshness:** timestamp of the last sample relative to now.
- **Application health:** what the metric actually measures.

Never use a reducer plus value mappings as a substitute for monitoring **missing telemetry**.

### 10.2. Total of a Rate Is Not Automatically Total Events

If `rate` points are in requests/second, summing them adds rate samples; it is not total requests over the interval without proper time integration.

For Prometheus counters, when you need **request count growth over a window**, consider:

~~~promql
sum by (service) (
  increase(
    http_requests_total{
      environment="production",
      status=~"5.."
    }[$__range]
  )
)
~~~

Grafana interpolates `$__range` to the time range duration. Prometheus `increase` extrapolates at window boundaries and can return fractional counts. Never relabel a Total over `rate` samples as "requests" without verifying the formula.

## 11. Transformation Order Alters Results

A transformation chain is a **pipeline**. Reordering steps changes both schema and calculation results.

### 11.1. Filter Before or After Calculate?

Suppose columns are `service`, `requests_per_second`, and `http_5xx_per_second`.

**Approach 1:**

~~~text
Join -> Calculate error_rate_percent -> Filter error_rate_percent >= 5
~~~

Selects services with **error rate >= 5%**.

**Approach 2:**

~~~text
Join -> Filter http_5xx_per_second >= 5 -> Calculate error_rate_percent
~~~

Selects services with **error rate >= 5 errors/second**, not percentage >= 5%. The two yield different service sets.

### 11.2. Organize Fields Before or After Calculation?

If Organize fields or Filter fields by name drops `requests_per_second` before Add field from calculation, the error-rate step lacks a denominator. Disabling an earlier transformation can make the formula work again.

Do not simply say "the later step is broken"; check **whether the later step's input fields still exist**.

### 11.3. Rename Before or After Matchers?

Suppose Query A returns `Value` and Rename by regex renames it to `requests_per_second`. Downstream transformations or overrides still targeting `Value` stop matching.

When renaming, document both:

~~~text
Before: Value (Query A)
After:  requests_per_second
~~~

and check every downstream rule referencing field names.

### 11.4. Group by and Reduce Before Join?

If Query A has multiple instances per checkout while Query B is already aggregated by service, joining before aggregating produces multiple checkout rows. Depending on goal, **aggregate/Group by to the right grain** first before joining.

Group by may drop unpreserved `instance`/`route` labels; once dropped, Organize cannot **recover original detail** by renaming columns.

## 12. Transformations That Frequently Mislead During Debugging

| Transformation | Common Purpose | Input/Output Checks Required |
| --- | --- | --- |
| **Labels to fields** | Turns series labels into fields | Label names, keys, row counts, merge behavior |
| **Join by field** | Combines frames on shared field | Join key, join mode, dropped or duplicated rows |
| **Merge** | Merges data frames per supported rules | Overlapping fields, merge method, row semantics |
| **Filter fields by name** | Keeps/drops fields by name or regex | Were essential fields filtered out? |
| **Filter data by values** | Keeps/drops rows/points by condition | Zeros, nulls, threshold boundaries |
| **Organize fields** | Hides, renames, reorders columns | Was the field merely hidden or dropped earlier? |
| **Add field from calculation** | Creates derived fields | Right two operands, order, units, NaN |
| **Reduce** | Collapses multiple points into summary values | Last/Max/Mean/Total carry different meanings |
| **Group by** | Aggregates by one or more keys | Accidentally merging clusters/services/routes? |
| **Convert field type** | Casts fields to number/string/time... | Do values parse cleanly? Where did nulls arise? |
| **Rename by regex** | Pattern-based field renaming | Did regex rename unintended fields or create collisions? |
| **Prepare time series** | Standardizes time-series structure | Are timestamps, series, and labels still intact? |

Not every transformation appears in every Grafana version or applies to every data frame shape. When a step says "cannot apply" or emits no output, check **input shape/type** and transformation prerequisites first.

### 12.1. Counting Metrics to Spot Bugs

After each step, ask:

- **Frame count:** did it change?
- **Field count:** grew/shrank via rename, pivot, or filter?
- **Row count:** dropped or duplicated rows?
- **Distinct labels:** are service/cluster/route still present?
- **Timestamp count:** did reduce or join drop the time dimension?

A step can preserve row count while corrupting values. Therefore, checking **specific sample values** must accompany shape checks.

## 13. Prometheus Data: Exploring Real Metrics and Labels

In Prometheus Explore, an illustrative query:

~~~promql
sum by (service, environment) (
  rate(
    http_requests_total{
      environment="production",
      service=~"checkout|payment|inventory"
    }[5m]
  )
)
~~~

If the post-transformation data frame loses `environment`, check:

1. Did the original query retain `environment`?
2. Did another query variant use `sum` without `by`?
3. Did `Labels to fields` convert metadata as expected?
4. Did `Organize fields` hide the environment column?
5. Did `Filter fields by name` drop it?

**Never replace `environment="production"` with a hardcoded UI label and treat that as proof the query filtered production.** Check the post-interpolation request.

### 13.1. Instant vs. Range Affects Data Frames

A Prometheus query:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

in **Instant mode** typically yields one value per service at the evaluation time, whereas **Range mode** yields multiple timestamps.

Switching query format without adjusting transformations can break Join/Reduce/Prepare time series expectations. When a bug appears right after toggling Instant ↔ Range, inspect **frame shape first** before doubting the math.

### 13.2. Multi-Value Variable Failures

When dashboard variable `service` allows Multi-value, illustrative syntax:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Using exact matcher `service="$service"` with two selected values returns empty even when the backend has both services. **Transformations cannot fix this** because the failure happens in **query interpolation** before data reaches the panel.

## 14. Loki: Counting Logs or Viewing Raw Logs?

A log table may receive `Time`, `line`, `level`, `service_name`, and `trace_id` depending on parser/format pipeline support. Before applying transformations:

- Verify stream labels and actually parsed fields.
- Check which lines were excluded by log content filters.
- Distinguish **log line counts** from **request counts**.
- Verify time range, tenant, permissions, and retention.

### 14.1. LogQL Metric Query Example

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="production",service_name=~"checkout|payment"} |= "timeout" [5m]
  )
)
~~~

The result has unit **matching log lines within the 5-minute window**. If a downstream transformation renames the field to "Timeout requests," that is merely a display label; it **does not turn log counts into request counts**.

### 14.2. Example Where Filtering Drops Trace IDs

A raw log query:

~~~logql
{environment="production",service_name="checkout"} |= "ERROR"
~~~

can feed a Table with `trace_id` if present in logs. If **Organize fields** hides `trace_id` or **Filter fields by name** drops it, on-call responders may think no Tempo link exists.

Compare **raw logs and pre-transformation frames**. Even when trace IDs appear in some logs, coverage may be partial—never assume every request has a trace.

### 14.3. Empty Log Query vs. Empty Filter Transformation

A LogQL query with `|= "ERROR"` may return 0 rows because no matching message existed in scope. If the query returns 200 log lines while a transformation keeping `level="ERROR"` yields 0 rows, that is **the transformation condition's output**, not "Loki has no logs."

Check **both filters**: the filter applied in LogQL and the filter applied afterward in Grafana.

## 15. Tempo: Traces Usually Require Dedicated Views

Illustrative TraceQL:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Tempo returns trace/span search results per plugin and API behavior. Results are not automatically a `Time/Value` time series compatible with every Time series transformation.

When displaying a Table with `traceID`, `duration`, `service`, or span status:

1. Check **which fields and types** the plugin returned.
2. If casting duration, verify seconds vs. milliseconds.
3. When joining with other data, confirm a valid join key—such as a trace ID propagated from logs.
4. If a transformation hides `traceID`, keep trace navigation intact during investigation.
5. Never treat a capped trace-search Table as **actual request volume**.

Missing traces may stem from sampling, search limits, retention, missing instrumentation, wrong resource attributes, tenant mismatch, or permissions. Disabling a panel transformation cannot recover traces the backend never stored.

### 15.1. Linking Metrics → Logs → Traces

~~~text
Prometheus: HTTP 5xx spikes by service/route
    ↓
Grafana: inspect panel queries and transformations
    ↓
Loki: ERROR logs for same service, environment, and time range
    ↓
Log contains trace_id (if collected)
    ↓
Tempo: open real trace to inspect spans and dependencies
~~~

This investigative path works only if **data source UIDs, permissions, tenants, labels, and trace context** align. Never construct links to nonexistent trace IDs.

## 16. When Data Is Missing: Where Is the Fault?

A transformation can emit an empty frame, yet the empty frame alone does not explain why.

| Symptom | Distinction to Make | Next Step |
| --- | --- | --- |
| Query returns **0 rows/series** | No matching samples, wrong filter, or permissions? | Explore, labels, time range, query errors |
| Query has rows, Filter returns 0 | Did the Filter condition drop everything? | Debug / temporarily disable Filter |
| Queries A/B have data, Join returns 0 | Do keys match and is join mode right? | Compare both sides, keys, and types |
| Field hidden by Organize | Does the field exist right before Organize? | Check visibility configuration |
| **Null** after outer join | Missing value on one side, not automatically 0 | Inspect source and join semantics |
| **NaN/Inf** in calculated field | Division by 0, invalid value, or wrong type | Inspect operands and calculation rules |
| Query **error/timeout** | Not a measured 0 | Check backend errors and permissions |
| Stat shows only stale value | Using Last not null? Is data fresh? | Inspect timestamps and telemetry quality |
| Visualization hides a series | Caused by legend or overrides? | Inspect visibility and data frame |

### 16.1. Prometheus `up == 0` Differs from an Absent Series

~~~promql
up{job="checkout"}
~~~

`up=0` is an active sample indicating a failed target scrape. An **absent `up` series** can mean the target dropped out of scope, stale data, wrong selector, or missing backend data. Filling null with 0 conflates the two.

To check sample presence in a window:

~~~promql
count_over_time(
  up{job="checkout",instance="api-1:9090"}[5m]
)
~~~

This counts **present `up` samples**, including `0`; it does not count successful scrapes alone. When zero samples exist, the result itself may be absent. Detecting missing expected targets requires an inventory or explicit `absent()` check on the target entity.

### 16.2. Debugging Cannot Always "Rewind" Collapsed Data

If the original query ran `sum without (instance)` or `sum by (service)`, dropping `instance`, no downstream transformation can recover `instance` by disabling later steps. You must edit the **source query** if the task needs detail aggregated away upfront.

Conversely, when the source query retains all labels yet Join/Organize strips them, the fault is in transformations. Distinguishing these lets you fix **the right layer**.

## 17. Controlled Testing and Performance

### 17.1. Change Only One Factor at a Time

To test whether T3 breaks the error ratio, hold constant:

- Queries A/B and Ref IDs.
- Data source UID.
- Absolute time range.
- Variables `environment`, `service`, `cluster`.
- Query step/window where possible.
- All remaining transformations.

Then **disable only T3**, inspect the difference, and re-enable it. Changing All to one service or 1h to 24h at the same time means differences no longer isolate T3.

### 17.2. Do Not Confuse Disabling with Backend Load Optimization

Disabling Rename or Organize does not necessarily shrink data returned by Prometheus. In some cases, transformations over huge data frames hurt Grafana/browser performance, yet backend query cost must still be measured independently.

Metrics to watch:

- Query latency and backend-returned series count.
- Row/field counts entering transformations.
- Panel render duration or UI responsiveness.
- Refresh interval and concurrent panels/repeated rows.
- Behavior when switching dashboard variables to Multi-value or All.

Reducing rows **after** the backend query does not guarantee **the backend read less data**. To cut source load, push appropriate filtering/aggregation into the query when semantically sound and permission-safe.

### 17.3. When a Panel Has Many Transformations

If a panel accumulates 12–15 steps and becomes hard to debug:

1. Verify each step is genuinely needed.
2. Consolidate or remove redundant steps in a test copy **only after** understanding their effect.
3. Prefer a cleaner source query schema when the backend can compute the answer directly.
4. Keep field names consistent, avoiding repeated rename-then-regex-match loops.
5. Document why non-obvious joins, fills, and filters exist.

Never wipe all transformations and rebuild by guesswork on an operational panel.

## 18. Checkout Investigation Scenario: From Broken Table to Real Root Cause

**Hypothetical scenario:** A "Checkout errors" dashboard queries Prometheus: Query A computes requests/s and Query B computes 5xx/s by service. Variable `service` selects `checkout, payment, inventory`. The Table displays only `checkout` and `payment`; on-call suspects `inventory` lost telemetry.

### Step 1 — Record the Scope

~~~text
Dashboard: Checkout errors
Time range: 2026-12-08 14:00–14:30 (UTC+7) [illustrative]
Environment: production
Service: checkout, payment, inventory
Data source: metrics-prod [illustrative UID]
Queries: A=requests/s, B=HTTP 5xx/s
Transforms: Labels to fields -> Join -> Calculate -> Filter -> Organize
~~~

Not real measurement data; all UIDs and timestamps illustrate logbook documentation.

### Step 2 — Inspect Raw Queries A and B

Observed results:

~~~text
A: checkout 120; payment 40; inventory 60  (requests/s)
B: checkout 6;   payment 1                (HTTP 5xx/s)
~~~

Thus `inventory` **exists in Query A yet is absent in B**. We cannot yet conclude `inventory` had zero errors or lost telemetry.

### Step 3 — Debug Join

T2 uses an inner join on `service`, keeping only `checkout` and `payment`. Temporarily disable T2 and compare input frames, then re-enable.

**Technical conclusion:** `inventory` is missing because the join matched on a key absent on one side.

### Step 4 — Decide the Intended Design

If the table needs **all services with traffic**, choose a join mode retaining keys from Query A (if supported by your version), showing null for `inventory` 5xx/s.

If the table needs **only services present in both A and B**, keep inner join and update the panel title to state that scope.

Never replace null with 0 just to make a table look "neat."

### Step 5 — Debug Calculate

For checkout: `6 / 120 × 100 = 5%`; payment: `1 / 40 × 100 = 2.5%`. If the Table shows 500% and 250%, check the ×100 multiplication and field unit.

Compare against a direct PromQL ratio over the equivalent source to spot formula bugs inside transformations.

### Step 6 — Debug Filter

T4 keeps only rows where `error_percent >= 5`. After this step, `payment` (2.5%) disappears even though B had data. Disabling Filter makes `payment` reappear.

**Technical conclusion:** T2 dropped `inventory` at Join; T4 dropped `payment` at Filter. Two rows "disappeared" at **two different steps**, not because Prometheus lacked data for both.

### Step 7 — Fix Title and Drilldown Paths

If the goal is displaying only high-error services:

~~~text
Title: Services with HTTP 5xx rate >= 5% in selected window
Note: Omitted services do not necessarily have a 0% error rate.
~~~

For `checkout` exceeding threshold, open Time series to pinpoint when errors spiked, check Explore Loki for ERROR logs, and open Tempo if trace IDs exist. Never treat red table thresholds as a root-cause conclusion.

### Step 8 — Restore State and Verify

Re-enable any disabled transformations, apply agreed fixes, verify step-by-step input/output across the full chain, save per process, and reopen the dashboard. If permissions or test data are missing, mark **NOT TESTED** instead of PASS.

## 19. Lab Exercise: Step-by-Step Inspection and Temporary Disabling

**Prerequisites:** A Grafana lab where you are allowed to edit panels, with a compatible Prometheus data source. If real metrics are unavailable, simulate input tables using an approved test source while documenting clearly which parts are not backend-verified. Loki/Tempo are helpful extras, not mandatory for every step.

### Part A — Set Up Source Data

1. Create Query A returning requests/s by `service` and Query B returning HTTP 5xx/s by `service` from real lab metrics.
2. Pick an absolute time range containing traffic.
3. Record UID, Ref IDs, labels, and frame shapes.
4. Capture both raw result tables from Explore/Inspect prior to transformations.
5. Flag any service present in A yet missing in B.

### Part B — Build a Transformation Chain

6. Convert labels into fields / normalize tables as needed.
7. Join on `service`. Record row counts before and after.
8. Create an error-rate field via `100 × 5xx/s / requests/s`.
9. Add a Filter keeping error rates >= an illustrative cutoff, e.g., 5%.
10. Use Organize fields to rename or hide columns for display.
11. Record (via notes or lab tools) schemas and one sample row after each step.

### Part C — Debug and Disable

12. Select the Filter transformation and temporarily disable it if supported by your version.
13. Check which services reappear and explain why.
14. Re-enable Filter, then temporarily disable Join in your lab copy.
15. Check whether steps after Join report missing fields; explain schema dependencies.
16. Restore Join and Filter and re-verify the full chain.
17. If your Grafana version lacks per-step disable toggles, use a revertible test panel copy and mark toggle testing **NOT SUPPORTED** instead of deleting steps blindly in the original panel.

### Part D — Verify Values and Units

18. Using hypothetical checkout `120 requests/s` and `6 HTTP 5xx/s`, calculate the rate by hand.
19. Intentionally break the ×100 factor in a controlled lab copy to observe the effect, then fix it.
20. Test zero denominator or missing series; record differences among 0, null, NaN, and No data.
21. Test Reduce Last and Max on a series with a spike to contrast the questions answered.

### Part E — Logs and Traces

22. In Explore Loki, find ERROR logs for the same service/time range; distinguish LogQL filtering from post-query Filter transformations.
23. If a Table includes `trace_id`, hide it via Organize and verify whether the field remains present in the input prior to that step.
24. With a real trace ID and Tempo access, open the matching trace. If no trace is found, list sampling, retention, query, or tenant as hypotheses to verify.

### Part F — Post-Save Acceptance

25. Restore or apply the final agreed transformation chain; ensure nothing was accidentally left disabled.
26. Test single-service, multi-service, and All variable states if supported.
27. Verify under a Viewer role and reopen the dashboard after Save.
28. Mark PASS/FAIL/NOT TESTED for each step and attach non-sensitive verification numbers.

### Acceptance Table

| Check | Evidence | Result |
| --- | --- | --- |
| D0 | Queries A/B and pre-transformation schemas verified | PASS / FAIL / NOT TESTED |
| T1 | Labels/fields converted accurately | PASS / FAIL / NOT TESTED |
| T2 | Join mode and key avoid unintended row drops/duplication | PASS / FAIL / NOT TESTED |
| T3 | Error rate matches formula and units | PASS / FAIL / NOT TESTED |
| T4 | Filter drops exact rows per condition | PASS / FAIL / NOT TESTED |
| T5 | Organize/visibility does not hide mandatory fields | PASS / FAIL / NOT TESTED |
| Disable | Controlled disable/enable isolates effects | PASS / FAIL / NOT TESTED |
| Query inspector | Data source, variables, time range, errors verified | PASS / FAIL / NOT TESTED |
| Missing data | 0, null, absent, and query error not confused | PASS / FAIL / NOT TESTED |
| Save/reload | Final configuration persists and works | PASS / FAIL / NOT TESTED |

## 20. Self-Assessment Questions and Hints

### Question 1

A Table shows 3 services in Query A yet only 2 after Join. Can you conclude the third service has zero traffic?

**Hint:** No. Check join mode, keys, and Query B data; if Query A had traffic, a row dropped by Join does not negate Query A's data.

### Question 2

Disabling Filter brings zero-error rows back. Should you permanently delete Filter?

**Hint:** Depends on goal. A "Top erroring services" table may need Filter; an "All services status" table should not silently hide rows responders expect to see.

### Question 3

Disabling Add field from calculation causes a downstream Filter to stop working. Why?

**Hint:** Filter depends on the derived field created by the disabled step. This is a **pipeline schema dependency**, not Prometheus losing a metric.

### Question 4

Reduce Last yields 0 while the Time series before Reduce spiked to 12. Is the query wrong?

**Hint:** Not necessarily. Last and Max answer different questions. If the question is "Did any spike occur?", Last is unsuitable.

### Question 5

A Table displays 500% instead of 5%. Is changing the percent unit enough to fix it?

**Hint:** No. Check 0–1 vs. 0–100 scale, ×100 factors, numerator/denominator selection, and field mapping; unit only changes formatting.

### Question 6

A `trace_id` column does not appear in the Table. Can you conclude logs lack trace context?

**Hint:** Not yet. Check raw logs, parsers, Filter fields, and Organize fields first. Even when trace IDs exist, check Tempo permissions and sampling.

### Question 7

Does disabling a Filter transformation make Prometheus execute the query more lightly?

**Hint:** Not automatically. The backend query usually still runs and returns data; to cut source load, optimize PromQL, scope, and time range.

## 21. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Inspecting only the final visualization | No idea which layer dropped data | Inspect D0 and step-by-step input/output |
| Treating Table view as raw response | May already include transformations | Check Inspect mode and compare Explore |
| Disabling three transformations at once | Cannot isolate root cause | Disable one step at a time and record state |
| Deleting transformations in production to test | Risks losing critical logic | Use toggle or an editable sandbox panel copy |
| Forgetting to re-enable before Save | Dashboard saved in broken state | Use final checklist and reopen to verify |
| Disabling Join breaks Calculate, blaming backend | Downstream depends on Join schema | Inspect Calculate's input fields |
| Inner join drops a service, assumed zero traffic | Wrong conclusion about data | Compare A/B inputs; choose right join mode |
| Joining solely on service across two environments | Row duplication or cross-env mix-up | Use full keys and consistent scope |
| Filtering `> 0` while titling "All services" | Viewers assume full coverage | Update title or adjust filter condition |
| Renaming field before a name-based rule reads it | Rule stops matching | Check names after every rename |
| Using Total of rate as request count | Wrong units | Use window-appropriate counter math |
| Multiplying by 100 twice | Error rate displays 500% | Recalculate by hand; check 0–1 vs. 0–100 |
| Changing unit to "fix" a wrong formula | Underlying data stays wrong | Fix calculation or query |
| Unconditionally turning post-join nulls into 0 | Masks missing telemetry | Verify semantics and telemetry quality |
| Assuming Query B still runs while disabled | Missing error signal | Inspect Ref IDs/requests |
| Assuming disabling a transform disables alerts | Misses separate alert rules | Inspect Grafana Alerting independently |
| Concluding Tempo has no traces because Table hid `trace_id` | Confuses hidden display with missing telemetry | Check raw fields, logs, and TraceQL |
| Re-running with shifting live time ranges | Results cannot be compared | Use absolute time ranges while debugging |
| Testing only one service, never All | Join/filter breaks at higher series counts | Test single/multi/All and labels |
| Turning errors/No data green | Masks observability outages | Handle missing-data states separately |

## 22. Pre-Sharing or Pre-Handover Checklist

- [ ] Verified Service, Environment, Data source UID, and matching permissions.
- [ ] Recorded Query Ref IDs, interpolated queries, time range, and query mode.
- [ ] Verified D0 schema and row/series counts using appropriate tools.
- [ ] Every transformation has a clear business purpose and justified order.
- [ ] Recorded input/output for steps changing cardinality, schema, or values.
- [ ] Verified join keys and join mode without accidentally mixing environments/clusters.
- [ ] Calculated fields match formula and units; checked zero-denominator cases.
- [ ] Reduce uses a calculation matching the operational question.
- [ ] Filters do not silently exclude groups claimed by an "all" title.
- [ ] Organize/overrides do not hide critical fields from Table/tooltips.
- [ ] Every temporarily disabled step has been re-enabled or replaced by reviewed config.
- [ ] Tested nulls, absent series, No data, and query errors without forcing everything to 0.
- [ ] Reconciled source data in Explore with matching UID, time range, and tenant.
- [ ] Tested Multi-value/All variables and chained variables.
- [ ] Links to logs/traces use real IDs and leak no secrets.
- [ ] Dashboard saved under proper permissions and reopened cleanly.
- [ ] If provisioned, edits were applied to the managed configuration source.
- [ ] Unrun tests marked NOT TESTED, never PASS.

## 23. Key Takeaways

**To find where data went wrong, inspect every "input → transformation → output" boundary rather than staring at the final chart.** Backend queries, data frames, joins, calculations, filters, field overrides, and visualizations are separate layers. A row disappearing after Join or Filter **does not prove** Prometheus lacks the metric; a field hidden by Organize **does not prove** Loki lacks logs; a trace missing from a Table **does not prove** Tempo never stored it.

**Temporarily disabling a transformation is a diagnostic test to isolate root cause, not a default fix.** Keep time range, variables, and queries fixed, disable one step, read the output, then re-enable it or fix the logic and verify the full chain. In Grafana dashboards used for observability and incident investigation, data accuracy and being able to explain **why a row or value appears** matter far more than a neat Table or a permanently green Stat panel.
