# Execution Order and Input–Output Relationships Between Transformation Steps

A Grafana panel can query the exact right data and still display the wrong result if the **Transformations** chain is poorly ordered. For example, an on-call engineer wants to see **the two services with the highest HTTP 5xx rate**. Applying **Limit = 2** before **Sort by descending error rate** causes Grafana to keep the first two services in raw order and then sort only those two. Reordering to **Sort → Limit** allows the table to select the two services with the highest error rates from the received dataset. The issue is not colors or units—it is that **the output of one step becomes the input to the next**.

This lesson belongs to the **Data Transformations** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. In this module, Grafana is used to design dashboards that query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners also use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. This content focuses on **the pipeline model, input/output data types, ordering dependencies, and step-by-step verification** in the Grafana panel editor.

After completing this lesson, you will be able to:

- Interpret a transformation pipeline as an ordered sequence of functions rather than a list of independent toggles.
- Identify inputs and outputs at the level of **data frames, fields, rows, labels, and timestamps**.
- Choose the right order when combining **Labels to fields, Join by field, Add field from calculation, Organize fields, Filter, Sort by, Limit, and Reduce**.
- Detect when a step drops a field, changes grain, inflates/shrinks row counts, or leaves the next step without suitable data.
- Distinguish panel transformations from **source queries**, **Grafana server-side expressions**, **field options**, and **alerting**.
- Test edge cases including **null, No data, multiple frames, misaligned timestamps, division by zero**, and zoom-induced differences.
- Design a reproducible service-health table alongside lab exercises that reorder transformations to observe the effects.

## 1. The Most Important Principle: The Output of the Previous Step Is the Input to the Next

Grafana transformations process **data frames** received from queries or a preceding processing step. They produce intermediate structures or values consumed by the next step and ultimately by the visualization.

Suppose a panel has transformations configured in the following order:

```text
Query results A/B/C
  ↓
T1. Labels to fields
  ↓
T2. Join by field on service
  ↓
T3. Add field from calculation
  ↓
T4. Organize fields
  ↓
T5. Sort by
  ↓
T6. Limit
  ↓
Table panel + field options
```

Conceptually:

\[
D_0=\operatorname{QueryResults}(A,B,C),\qquad
D_i=T_i(D_{i-1}),\qquad
\operatorname{Panel}=\operatorname{Render}(D_n).
\]

This notation explains ordering; it is **not Grafana syntax**. Each `D_i` may consist of **one or more data frames**; individual transformations may read several frames, combine them, emit multiple frames, change field types, or reduce row counts. Not every transformation is a simple one-table-in, one-table-out mapping.

```mermaid
flowchart TD
    A["Query A: HTTP requests/s"] --> Q["Data frames from queries"]
    B["Query B: HTTP 5xx/s"] --> Q
    C["Query C: p95 latency"] --> Q
    Q --> T1["T1: Normalize labels into fields"]
    T1 --> T2["T2: Join by service"]
    T2 --> T3["T3: Calculate error_ratio from two columns"]
    T3 --> T4["T4: Select/rename columns"]
    T4 --> T5["T5: Sort descending by error_ratio"]
    T5 --> T6["T6: Limit Top 2"]
    T6 --> V["Table: two priority services for investigation"]
```

**If the step order changes, the output structure and value set can change.** Two transformations `T_a` and `T_b` are generally non-commutative:

\[
T_b(T_a(D))\neq T_a(T_b(D)).
\]

A few pairs might yield the same result on trivial datasets; never assume that holds for all frames.

## 2. Reading Inputs and Outputs at the Data Frame Level

Grafana does not simply pass a Markdown table from a query to a panel. Data typically flows through **data frames**, where each frame has **fields** such as Time, Value, labels, and metadata.

### 2.1. Frame, Field, Row, Series, Label

| Term | Meaning | Example |
| --- | --- | --- |
| **Data frame** | A result structure containing fields and corresponding values | Frame for a service's request rate |
| **Field** | A named column with a data type and optional labels/config | `Time`, `Value`, `service` |
| **Row** | Values at the same index position across fields in a frame | `checkout, 120` |
| **Time series** | A value field over time, typically with Time and labels | `requests/s` for `service=checkout` |
| **Labels** | Attributes attached to a series/field | `service`, `environment`, `instance` |
| **Ref ID** | Query identifier inside the panel | `A`, `B`, `C` |
| **Transformation** | Step receiving frames and emitting transformed results | Join, Reduce, Organize |

**Ref ID is not a column name.** Query `A` can return multiple series or fields. A transformation targeting A's numeric field must identify the returned field, rather than assuming "`A` is the sole numeric column." Default names like `Value`, `Value #A`, or specific aliases vary by data source and query format.

### 2.2. Instant Queries and Range Queries Produce Different Inputs

Example Prometheus query by `service`:

```promql
sum by (service) (
  rate(http_requests_total{environment="lab"}[5m])
)
```

In **Instant** mode, results typically correspond to one value per series at the **evaluation timestamp**. In **Range** mode, results include points across **multiple timestamps**. When building a "one row per service right now" Table, Instant mode or an explicitly chosen Reduce step is usually better suited than feeding every timestamp into a Join.

Do not treat `Last not null` on a range query as identical to Instant: it can hold **the last non-null value anywhere in the frame** even when recent samples are missing. For operational tables, telemetry freshness must be checked independently.

### 2.3. Each Step Has Its Own "Input Contract"

A transformation may require:

- **A numeric field** for arithmetic, or two numeric fields for division.
- **A key field** such as `service` to join.
- **A time field** to align by timestamp.
- **A single frame** to sort or organize columns, rather than multiple unmerged frames.
- **Explicit data types**: numbers for calculation, strings for keys, time for timestamp alignment.

If a preceding output dropped the key field, cast a number to string, or collapsed multiple rows into one, the next step may **fail to run, fail to show the field in its selector, or run with altered semantics**.

## 3. Running Example: Service Health Table

The goal is a table with **one row per service** and columns:

```text
service | requests_per_sec | errors_per_sec | error_ratio | p95_latency_seconds
```

In this lab example, all metrics are measured in the same **environment=lab** and over the same calculation window. The numbers below are **simulated to explain the pipeline**, not read from a production system.

### 3.1. Normalized Input Tables

Query A returns total request rate:

| service | requests_per_sec |
| --- | ---: |
| inventory | 80 |
| payment | 30 |
| checkout | 120 |
| catalog | 200 |

Query B returns HTTP 5xx rate:

| service | errors_per_sec |
| --- | ---: |
| inventory | 2 |
| payment | 0.6 |
| checkout | 6 |
| catalog | 0.2 |

Query C returns p95 latency in seconds:

| service | p95_latency_seconds |
| --- | ---: |
| inventory | 0.42 |
| payment | 0.25 |
| checkout | 1.2 |
| catalog | 0.13 |

In the example data, the initial order is intentionally **not sorted by error level**. For each row, the error ratio is the error rate divided by the total rate:

| service | requests/s | errors/s | error_ratio | p95 |
| --- | ---: | ---: | ---: | ---: |
| inventory | 80 | 2 | 2.5% | 420 ms |
| payment | 30 | 0.6 | 2% | 250 ms |
| checkout | 120 | 6 | 5% | 1,200 ms |
| catalog | 200 | 0.2 | 0.1% | 130 ms |

The two services with the highest error ratios are **checkout** and **inventory**. The pipeline must produce this exact result even when queries return rows in a different order.

### 3.2. Query A: Request Rate

Suppose Prometheus has counter `http_requests_total` with labels `service`, `environment`, and `status`:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="lab"
    }[$__rate_interval]
  )
)
```

Each service result has unit **requests/second**, not cumulative total requests. `rate` is computed on each counter series first, then `sum` aggregates by service so raw counters that reset independently are never summed directly.

### 3.3. Query B: HTTP 5xx Rate

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="lab",
      status=~"5.."
    }[$__rate_interval]
  )
)
```

The unit is **HTTP 5xx responses/second** per metric definition. An error rate of `0.6` is valid because `rate` returns an **estimated average rate**, not an integer event count in a single second.

If a service lacks a 5xx series because instrumentation only exports the series after an error occurs, Query B can **omit the row entirely**. Do not assume it equals 0; verify source and measurement semantics. This is why you must check **join mode** and null policies before computing ratios.

### 3.4. Query C: Classic Histogram p95

If `http_request_duration_seconds_bucket` is a classic histogram with label `le`:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="lab"
      }[$__rate_interval]
    )
  )
)
```

The result is **estimated p95 in seconds**, not milliseconds by default. Classic histograms must aggregate buckets properly before calculating quantiles; do not average per-pod p95s to derive a service-wide p95. Native histograms use different query approaches depending on the data source.

**Conditions for comparing columns A/B/C:** services must share the same environment/tenant, evaluation timestamp, and semantically equivalent windows; never let one query silently filter a different cluster or use a different timestamp.

## 4. Step Map and Input–Output Relationships

| Step | Required Input | Expected Output | Key Impact |
| --- | --- | --- | --- |
| **Query A/B/C** | Prometheus metrics and selectors | Multiple series/frames with labels and values | Defines measurements and source grain |
| **Labels to fields** (if needed) | Fields with `service` labels | `service` becomes a table field/column | May change frame/column count; verify merging |
| **Join by field** | Frames containing key field `service` | Single table combining metrics on the same row | May keep/drop rows or duplicate rows on wrong keys |
| **Convert field type** (if needed) | Numeric field stored as string | Proper Number field | Failed conversions can produce nulls |
| **Add field from calculation** | Two numeric fields `errors_per_sec` and `requests_per_sec` | Field `error_ratio = errors / requests` | Depends on presence, type, and semantics of both fields |
| **Organize fields** | Frame with columns to display | Select/rename/reorder columns | May hide or remove keys/fields needed downstream |
| **Sort by** | Numeric `error_ratio` field | Rows sorted from highest to lowest error | Determines row order; typically preserves row set |
| **Limit** | Sorted table | Keeps only first N rows | Discards rows beyond N |
| **Field options** | Final fields | Unit, decimals, thresholds, display names | Primarily affects presentation; does not alter source query |

Not every panel needs all of these steps. **The fewest steps that preserve semantics** are usually easier to maintain than a long pipeline with compensating transformations.

### 4.1. Sketching the Data Contract at Key Stages

```text
Before Join (conceptual):
  Frame A: service, requests_per_sec
  Frame B: service, errors_per_sec
  Frame C: service, p95_latency_seconds

After Join:
  Frame J: service, requests_per_sec, errors_per_sec, p95_latency_seconds

After Calculation:
  Frame K: service, requests_per_sec, errors_per_sec,
           p95_latency_seconds, error_ratio

After Organize:
  Frame O: service, requests_per_sec, errors_per_sec,
           error_ratio, p95_latency_seconds

After Sort descending by error_ratio:
  checkout, inventory, payment, catalog

After Limit 2:
  checkout, inventory
```

This is a **desired schema**, not a claim that Grafana automatically emits these exact field names. Names, frame counts, field types, and label representations depend on the data source, Query Format, and chosen transformations. Use **Inspect → Data** and step previews to confirm.

## 5. Labels to Fields Must Precede a Join Requiring a Key Column

Prometheus typically returns series with label metadata such as `service="checkout"`, whereas many table-joining operations require a **field named `service`**. When needed, **Labels to fields** turns labels into fields for downstream steps.

### 5.1. One Dataset Can Have Multiple Representations

Example input series:

```text
metric value: 120
labels: {service="checkout", environment="lab"}
refId: A
```

Tabular output that **may** be needed:

| service | Value |
| --- | ---: |
| checkout | 120 |

If Query B also returns `Value`, the two identically named fields must be **distinguished by source or renamed explicitly** before computing `errors/requests`. You can use query aliases, data source field naming options, or appropriate transformations; exact steps depend on version.

### 5.2. Do Not Assume Labels to Fields Always Produces Exactly One Frame

**Labels to fields** can involve internal merging/normalization steps depending on the data shape, creating extra columns or merging data differently than expected. With multiple query results:

1. Inspect the data shape immediately after Query A/B/C.
2. Enable Labels to fields only when you genuinely need labels converted into key fields.
3. Check **how many data frames** and which columns appear after this step.
4. Confirm the `service` field is stable, sufficiently distinct, and not dropped.
5. If tables are already properly formatted, **omit unnecessary steps** instead of converting back and forth.

### 5.3. Do Not Turn Labels into Overly Broad Keys

If two environments both have a `checkout` service, joining solely on `service` can mix lab and production. You then need a composite key `(environment, service)` or must restrict the query to **one environment**. Depending on version, Join by field may not directly support all composite key patterns; normalize/concatenate keys at the source or select a guaranteed single grain.

## 6. Join by Field Alters Row Counts and Table Structure

**Join** combines data from different frames by key. It frequently introduces **major structural changes** and is a common cause of errors in downstream calculations.

### 6.1. Join on Service, Not Time, When You Want One Row per Service

| Goal | Reasonable Key | Consequence of Wrong Key |
| --- | --- | --- |
| Current table: one row per service | `service` (with fixed environment scope) | Joining on Time can merge different services at one timestamp |
| Time-indexed table: one row per timestamp | `Time` | Joining on service can create many rows or obscure time alignment |
| Service × region table | Key containing both `service` and `region` | Joining only on service mixes regions |
| Logs by trace | `trace_id` if data truly has a valid key | Joining on service collapses many requests into one |

Prometheus **Instant** queries usually suit current-state tables. With **Range** queries, each service has many points over time; joining solely on service easily produces multiple rows or blurs timestamp relationships. Reduce to one value per service using an explicit rule, or design the join cleanly around time and grain.

### 6.2. Inner Join, Outer Join, and Missing Rows

Suppose Query A:

| service | requests_per_sec |
| --- | ---: |
| checkout | 120 |
| inventory | 80 |
| catalog | 200 |

Query B:

| service | errors_per_sec |
| --- | ---: |
| checkout | 6 |
| inventory | 2 |

With an **inner join** on `service`, `catalog` can disappear because it has no matching record in B:

| service | requests_per_sec | errors_per_sec |
| --- | ---: | ---: |
| checkout | 120 | 6 |
| inventory | 80 | 2 |

With an appropriate **outer join**, you can retain `catalog` and see:

| service | requests_per_sec | errors_per_sec |
| --- | ---: | ---: |
| checkout | 120 | 6 |
| inventory | 80 | 2 |
| catalog | 200 | — |

The blank cell indicates **missing data from Query B**; it must not automatically become `0 errors/s` unless instrumentation and source semantics prove that meaning. An inner join can make a table look "clean" while silently dropping the exact service missing telemetry.

### 6.3. Joining at the Wrong Grain Can Duplicate Rows

If A returns two rows for checkout by `instance` while B has only one row for checkout, joining on `service` can produce multiple checkout rows or unexpected results depending on join mode. For example:

```text
A:
  checkout, pod-1, 65 req/s
  checkout, pod-2, 55 req/s
B:
  checkout, 6 errors/s
```

Before joining, bring A to **one row per service** using `sum by(service)` in Prometheus or a clearly defined aggregation. Simply **hiding the `instance` column** in the Table does not fix duplicated rows.

### 6.4. Joining Does Not Synchronize Time

If A has a 5-minute rate window evaluated at 10:05 while B has a value at 10:03, joining on `service` does not make the two measurements simultaneous. Likewise, if one source ingests with delay, a join cannot recover missing samples. Before computing cross-source ratios, align **evaluation timestamps and windows**.

### 6.5. When Should You Avoid Joining in the Panel?

If an error rate is a key KPI used across multiple places, compute it directly in PromQL or a recording rule so the query returns a single `error_ratio` series. This reduces panel-side alignment/joining steps and makes reuse in alerting straightforward. Panel transformations are best suited for **shaping data for display** or verified presentation calculations, not as the primary computation layer for all SLIs.

## 7. Add Field from Calculation Must Receive Properly Typed Fields

After joining, we have **two numeric fields on the same row**: `requests_per_sec` and `errors_per_sec`. **Add field from calculation** can now create a derived field from those existing fields.

Example formula:

\[
\operatorname{error\_ratio}
=\frac{\operatorname{errors\_per\_sec}}
       {\operatorname{requests\_per\_sec}}.
\]

Illustrative values:

| service | requests_per_sec | errors_per_sec | error_ratio |
| --- | ---: | ---: | ---: |
| inventory | 80 | 2 | 0.025 |
| payment | 30 | 0.6 | 0.020 |
| checkout | 120 | 6 | 0.050 |
| catalog | 200 | 0.2 | 0.001 |

### 7.1. Compute After Both Columns Are in the Same Frame

If Add field from calculation is placed **before Join**, A and B may still be in separate frames; `errors_per_sec / requests_per_sec` does not yet have both fields on **one properly keyed row**. The panel may prevent selecting one of the fields, emit multiple results, or apply the operation to an unintended field.

A testable chain:

```text
CORRECT FOR SAMPLE TABLE:
  Normalize → Join → Add field from calculation → Organize

RISKY WITHOUT VERIFICATION:
  Add field from calculation → Join
```

The fact that a version supports cross-frame calculations in certain modes **is no reason** to skip verifying that values align by key and timestamp.

### 7.2. Verify Number Type Instead of String

If an SQL, CSV, or JSON plugin returns `"120"` (string) instead of `120` (number), arithmetic may not behave as expected. Then:

1. Check the field type in Inspect → Data.
2. If supported, use **Convert field type** to produce a Number.
3. Check unparseable strings, decimal commas, and nulls.
4. Add calculations only after confirming both numerator and denominator are numeric.

Never rely on a Table **formatting a value like a number** to assume the field is already of type Number.

### 7.3. Zero Denominator, Null, or Missing Field

With requests/s = 0 and errors/s = 0, the ratio `0/0` is **undefined**. If `requests_per_sec` is null, division cannot yield a valid ratio either. Output may become NaN, non-finite, or null depending on data frames/transformations, and must be verified and displayed according to policy:

| Scenario | Reasonable Conclusion | Do Not Display As |
| --- | --- | --- |
| Requests/s > 0, measured errors/s = 0 | Error ratio = 0 per data | "No errors in any other system" |
| Requests/s = 0, errors/s = 0 | Undefined due to 0/0 | Automatically "0% errors" |
| Requests/s > 0, errors/s missing | Insufficient numerator information | Automatically "0% errors" |
| Requests/s missing or query error | Insufficient denominator information | Ratio treated as valid |

For **SLI/SLO**, compute from counters covering the same event set and window at the source, checking for missing samples rather than using No value = `0%` just to make the table look good.

### 7.4. Naming Calculated Fields and Setting Units

Rename the output to `error_ratio` or "5xx ratio" and set Unit **Percent (0.0–1.0)** when the formula yields `0.05` for 5%. Min=0, Max=1 is usually appropriate for ratio Gauges/Bar gauges. Units and thresholds affect **presentation**; they do not fix an upstream A/B calculation.

If the query or transformation already multiplied by 100 so the result is `5`, use 0–100 percent formatting. Never apply a threshold of `5` to a field still on a 0–1 scale and then conclude no alert condition occurred.

## 8. Organize Fields and Filter Fields: Order Right So Later Steps Do Not Break

**Organize fields** is typically used to select, rename, hide, and reorder fields in the final table. **Filter fields by name** keeps or drops fields by name or pattern. Both alter the **schema** received by subsequent transformations.

### 8.1. Recommended Order

```text
Join:
  service, requests_per_sec, errors_per_sec, p95_latency_seconds

Add calculation:
  service, requests_per_sec, errors_per_sec,
  p95_latency_seconds, error_ratio

Organize:
  service, requests_per_sec, errors_per_sec,
  error_ratio, p95_latency_seconds
```

If Organize/Filter removes `errors_per_sec` before calculating `error_ratio`, Add field from calculation loses its input. If `service` is dropped before Join, there is no join key left. Presentation-level field hiding **must not precede steps that still depend on that field**, unless using a dedicated internal-retention mechanism that has been verified.

### 8.2. Renaming Can Break Downstream Field References

Suppose Calculate references `requests_per_sec`. If an earlier Organize step renames the field to "Requests/s", the calculation may continue looking for the old name or require updating its field selector depending on version. Establish **a stable set of technical names** for calculation steps, then apply human-readable names at the end.

Likewise, Field overrides targeting field names can stop matching after renames/transformations. Simply renaming "p95_latency_seconds" to "p95 (ms)" **does not multiply by 1000**; both unit and value must be converted accurately.

### 8.3. Some Transformations Require Single-Frame Input

**Organize fields by name** is designed in many contexts for a single result frame and may warn or fail to behave as intended when the panel still has multiple frames. When a panel has separate queries A/B/C:

1. Determine first whether you truly need to **Join/Merge** into one frame.
2. Check the frame count after Join.
3. Only then apply Organize to rename or hide columns.

Do not try to use Organize as an **implicit Join**. It does not understand relationships by `service`.

### 8.4. Which Fields Should Be Retained for Drilldown?

You may hide technical fields from the final Table (e.g., environment or service ID) while data links still need those identifiers. **Removing a field from the transformation output** can leave the link with no value to interpolate. Before dropping a field:

- Identify whether the link uses dashboard variable `${service}`, field `service`, or a series label.
- Test the link on at least two different rows or services.
- Retain necessary keys until all calculations and data links are verified.
- Never include sensitive data in fields solely for links when access permissions do not allow it.

## 9. Sort by → Limit: The Classic Non-Commutative Example

Return to the post-calculation output (unsorted source order):

| Initial Order | service | error_ratio |
| ---: | --- | ---: |
| 1 | inventory | 2.5% |
| 2 | payment | 2% |
| 3 | checkout | 5% |
| 4 | catalog | 0.1% |

**Goal:** display **the two services with the highest error ratio**.

### 9.1. Wrong: Limit 2 Then Sort by

1. `Limit = 2` keeps **inventory** and **payment**.
2. `Sort by error_ratio descending` sorts only those two rows.

Result:

| service | 5xx ratio |
| --- | ---: |
| inventory | 2.5% |
| payment | 2% |

**Checkout at 5% was dropped before sorting**, so it can never reappear in the later step. This Top 2 table is wrong, even though each displayed number is accurate.

### 9.2. Right: Sort by Then Limit

1. `Sort by error_ratio descending` sorts all four rows.
2. `Limit = 2` keeps the top two rows after sorting.

Result:

| service | 5xx ratio |
| --- | ---: |
| checkout | 5% |
| inventory | 2.5% |

This is the true **Top 2** within the queried row set. However, if the Prometheus query already used `topk`, the Table can only choose from **what the backend sent**; Sort/Limit cannot recover services excluded at the source.

### 9.3. Verify Data Type and Sort Direction

- `error_ratio` must be a Number, not a string `"5%"`, for numeric sorting.
- Choose **descending** for highest first, **ascending** for lowest first.
- Define how null/NaN are ordered: a missing value must not silently sort to the top as the worst error rate without an explicit policy.
- Title the panel "Top 2 services by measured 5xx ratio" or equivalent, never "All services."

## 10. Reduce, Group by, and Transformations That Change Grain

Some transformations do not merely rename fields—they **change row counts and the unit of observation**. Misplacing them can break Joins or alter statistical meaning.

### 10.1. Reduce: Many Points into One Result

A range query might return:

| Time | service | requests/s |
| --- | --- | ---: |
| 10:00 | checkout | 100 |
| 10:01 | checkout | 120 |
| 10:02 | checkout | 80 |

Suppose you want "average requests/s across **the points returned by the query** in the interval." An appropriate Reduce Mean on the selected series yields `100 req/s`. However:

- This is the arithmetic mean of **returned samples/points**, which may not be an exact time-weighted average if measurement intervals or query steps are uneven.
- Reduce Total of the three points `100 + 120 + 80 = 300` **is not 300 requests**, because each point is **requests/second**.
- Reduce Last not null can retain a stale number if samples stop near the end of the range; to claim "current," verify freshness.

**Reduce** has different modes/output shapes across versions, such as **Series to rows** or **Reduce fields**, meaning subsequent steps may see a new table with fields `Field`, `Last`, `Mean`, etc. Place Organize, Join, or Calculation steps according to the **actual post-Reduce schema**, not the pre-Reduce schema.

### 10.2. Reduce Before or After Join?

Suppose two range queries A and B return data per service. Two designs can be valid if clearly defined:

**Design 1 — Reduce per service first, then Join by service**

```text
A range (service × time) → Reduce A by service
B range (service × time) → Reduce B by service
→ Join on service → Calculate ratio from the two reduced values
```

This design requires a Reduce/transform approach that preserves the `service` key and correlates by service. It is generally **not equivalent** to computing a ratio at each timestamp and averaging.

**Design 2 — Join on Time + service, compute ratio per timestamp, then Reduce**

```text
A range + B range
→ Align timestamp and service
→ Calculate ratio at each point
→ Reduce over the ratio series
```

Design 2 answers a different question. It produces **the average of per-point ratios** rather than the traffic-weighted error ratio. When traffic varies across timestamps, the two approaches give very different results.

### 10.3. Example Error When Averaging Ratios

Across two time intervals:

| Interval | Requests | Errors | Error ratio |
| --- | ---: | ---: | ---: |
| Minute 1 | 10 | 1 | 10% |
| Minute 2 | 1,000 | 20 | 2% |

The simple mean of the two ratios is:

\[
\frac{10\%+2\%}{2}=6\%.
\]

But the ratio computed over **total events** is:

\[
\frac{1+20}{10+1000}
=\frac{21}{1010}
\approx 2.08\%.
\]

Thus, **Mean(error_ratio series)** is not always equal to **Sum(errors) / Sum(requests)**. When defining period-wide SLIs, prefer computing from **counters/increases or totals sharing the same scope** at the source rather than chaining Means with different semantics.

### 10.4. Group by Can Drop Detailed Key Columns

**Group by** groups rows by one or more fields and applies aggregations to other fields. Example data by `service + route`:

| service | route | errors_per_sec |
| --- | --- | ---: |
| checkout | /orders | 4 |
| checkout | /payments | 2 |
| inventory | /stock | 1 |

Group by `service` with **Sum errors_per_sec** yields:

| service | errors_per_sec |
| --- | ---: |
| checkout | 6 |
| inventory | 1 |

After this step, `route` no longer identifies a unique row. A subsequent step trying to Join on `route` will lack the key or have the wrong grain. **Group first if the goal is service-level; keep `route` if the goal is route-level.**

### 10.5. Do Not Confuse Aggregations with Different Meanings

- **Sum(rate per pod)** can yield total service rate if pods count non-overlapping requests.
- **Mean(p95 latency per pod)** is not service-wide p95.
- **Count(rows)** after a Limit counts only the retained rows, not all rows from the source.
- **Reduce Total** of a rate series is not total events over the time range.
- **Sum of per-pod gauge Maxes** does not necessarily equal the peak total gauge across the service at any single point in time.

Choosing transformation order must start from **"what does one final row/series represent?"**, not merely what is available in the dropdown.

## 11. Filters and Conditions: Early vs. Late Produces Different Results

Steps such as **Filter fields by name**, **Filter data by values**, **Filter data by query RefID**, or equivalent filtering mechanisms (names and features vary by version/plugin) each have distinct effects:

- **Filter fields:** changes schema; can drop a field needed by Join/Calculation.
- **Filter rows by values:** changes the set of objects/observations before or after a calculation.
- **Filter by query Ref ID:** selects frames from a set of query results before other transformations process them.

### 11.1. Filtering on a Derived Condition Must Follow Calculation

Goal: display only services with `error_ratio >= 0.02`. If `error_ratio` does not exist before Add field from calculation, Filter data by values **has no field to filter on**. An appropriate order is:

```text
Join → Calculate error_ratio → Filter error_ratio >= 0.02
     → Sort descending → Limit
```

If you filter by `errors_per_sec > 2` **before calculation**, you are answering a different question: "services with error rate above 2/s," not "services with error ratio >= 2%."

### 11.2. Filtering One Field Before Join Can Alter the Row Set

Suppose A has services checkout/inventory/payment, while B has only checkout/inventory. If you apply a filter keeping only certain frames/rows of A and then perform an inner Join:

- Some services may be dropped before the Join.
- Remaining services may still be dropped because B lacks a corresponding entry.
- Missing rows in the final Table do not prove those services do not exist or have zero errors.

If the goal is a complete table of expected services, use an **inventory/catalog source** or query complete data and choose the right Join type. A transformation keeping only "rows with errors" can be useful for a priority table, provided the title and scope state this clearly.

### 11.3. Filter by Query Ref ID Must Be Placed at the Right Stage

A panel has Queries A/B/C. If the goal is to **Join all three**, applying Filter by query Ref ID to keep only A **before Join** removes B/C from the pipeline, leaving no errors/p95 fields.

Conversely, when a panel should display **only Query C**, filtering out A/B at the start of the pipeline makes sense. Placing this filter after frames have already been joined may not behave as expected because the merged result no longer retains Ref ID structure/metadata the same way.

**Principle:** filtering by Ref ID acts on **query result sets**, not as a column-selection tool for "`errors_per_sec`" inside an already-joined table. Always check whether the filter matches the frames present at that stage.

### 11.4. Source Filtering vs. Panel Filtering Differ in Cost

Example Prometheus query:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="lab",
      service=~"checkout|inventory"
    }[$__rate_interval]
  )
)
```

Selecting only two services at the **source** reduces the series queried and transferred compared to pulling all services and applying Filter data by values in the panel. Transformations operate on **already-received results**, so hiding rows post-query does not reduce the work Prometheus performed.

However, do not filter at the source too early if you lose visibility into which services **were excluded from Top N** or lost telemetry. Data completeness and performance must be balanced with clearly documented scope.

## 12. Time Is Also an Input Key

Many transformation bugs happen because authors assume two values sharing `service` are ready to be divided. For time series, they also carry **timestamps and calculation windows**.

### 12.1. Example: Query A and Query B With Unaligned Timestamps

Query A:

| Time (UTC) | service | requests_per_sec |
| --- | --- | ---: |
| 10:00:00 | checkout | 100 |
| 10:01:00 | checkout | 120 |
| 10:02:00 | checkout | 80 |

Query B:

| Time (UTC) | service | errors_per_sec |
| --- | --- | ---: |
| 10:00:30 | checkout | 5 |
| 10:01:30 | checkout | 6 |
| 10:02:30 | checkout | 2 |

If you Join on **Time** requiring exact timestamp matches, these points do not overlap; the result may contain many nulls or unmatched rows. If you Join solely on `service`, you can create combinations that do not correspond to the same point in time. You cannot arbitrarily divide `5/100` or `6/120` and treat it as a ratio at a unified timestamp.

### 12.2. Decide Between Two Approaches

**Approach A — Compute at the same timestamps in the source:** use the same data source and query range options/step, or evaluate a single PromQL expression where numerator and denominator share timestamps:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="lab",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="lab"
    }[$__rate_interval]
  )
)
```

**Approach B — Normalize time series before joining:** where supported by the source/version, use a well-defined resampling/alignment mechanism. Depending on the setup, Grafana server-side **Resample Expressions** or appropriate data-processing steps can align timestamps, but that is a **different processing layer** from panel transformations and must be verified before calculation.

A simpler approach for a current-status table is using **Instant queries** at the same evaluation timestamp and then joining on `service`, as in the running example.

### 12.3. Query Step Differs from Rate Window

- **Step:** spacing between evaluation points of a range query.
- **Rate window:** lookback interval used by `rate(counter[5m])` or `rate(counter[$__rate_interval])` to estimate rate.
- **Dashboard time range:** full From/To interval chosen by the responder.
- **Ingest/scrape cadence:** actual arrival rate of raw samples into the backend.

Panel Joins/Reduces **cannot fix** a rate window that is too short for the scrape interval or a series with missing samples. When zooming changes `$__rate_interval` or step, final Table values can shift because **query inputs changed**, even if transformations stayed identical.

### 12.4. "Last" Must Be Interpreted in Time Context

`Last` typically selects the final value of the returned data. `Last not null` can pick the last valid sample at an older timestamp. When building a "current service status" Table, include a freshness column or inspect the last timestamp for reliability. If no metrics arrived between 10:10 and 10:20, do not present the 10:10 value as the "10:20 status" without noting it clearly.

## 13. Transformations on Logs/Traces: Different Schema and Grain from Metrics

Grafana can transform tables from Loki or trace/search data sources when data is returned in suitable fields. However, **log line counts**, **span counts**, **request counts**, and **service counts** are not the same grain.

### 13.1. LogQL: Parse First, Then Organize/Count

Suppose Loki holds JSON log lines for checkout with fields `route`, `status`, `duration_ms`, and `trace_id`. Example query:

```logql
{service_name="checkout", environment="lab"}
  | json
  | status >= 500
```

Syntax/filter behavior depends on the actual parsed data type of `status` and LogQL support. The result may be **log entries** rather than pre-populated `route/status/duration_ms/trace_id` columns in a Table. Before applying Organize/Sort, inspect the schema in Inspect → Data and use **Extract fields** or equivalent steps where needed.

A conceptual chain:

```text
Loki logs → Parse/extract actual fields
          → Convert status/duration to Number (if needed)
          → Filter status >= 500
          → Organize: Time, route, status, duration_ms, trace_id
          → Sort by Time
          → Table or log list
```

If you apply **Limit 100** before sorting by timestamp, the result may be 100 records in source order, **not guaranteed** to be the 100 newest logs overall. Furthermore, Loki can enforce **line limits and backend filters before the data frame reaches Grafana**, so even Sort → Limit in the panel selects only from what the backend returned.

**Do not treat Table row count as total failed requests** if the application can emit multiple logs or drop logs per request. To count matching logs, a LogQL metric query like `count_over_time` returns **log line counts**, not automatically HTTP error counts.

### 13.2. Tempo: Finding Traces Does Not Mean Finding Every Request

Example TraceQL:

```traceql
{ resource.service.name = "checkout" }
```

A trace search result may contain Trace ID, start time, duration, and other attributes depending on Grafana/Tempo version. Transformations can help filter/organize a result table returned by the plugin, but **cannot reconstruct** spans/requests dropped by sampling or outside retention.

**Ordering issue:** Filter data by values on `duration` is meaningful only after the duration field exists with the proper type and unit. Sorting by duration before converting to Number can produce lexicographical ordering like `"900"` vs. `"1200"`, resulting in wrong order. When schemas vary, always verify parsing/type conversion steps.

### 13.3. Avoid Arbitrary Joins Between Metrics and Traces/Logs

A metric row per `service` can summarize **thousands of requests**; a log row or trace row is typically **one specific event or trace**. Joining the two solely on `service` can multiply rows and mislead responders into thinking one trace represents all requests.

To link signals, usually use **data links/drilldown** to move from service metrics to logs in the same time window, and from a log with a valid `trace_id` to Tempo. Join directly only when you have **compatible keys and grain**, such as records sharing a trace ID with matching permissions and semantics.

## 14. Transformation Order and Dashboard Performance

A semantically valid pipeline can still be overly expensive if frame/row counts are huge.

### 14.1. Cost Changes Based on Transformation Placement

| Approach | Impact |
| --- | --- |
| Filter `environment` directly in PromQL | Reduces data the backend must retrieve/return when optimized properly |
| Fetch many series then Filter in panel | Backend already returned data; filter only shrinks inputs to later steps |
| Group by at source before transfer | Can reduce cardinality and transferred rows/series |
| Join very large frames before reducing grain | Can generate large intermediate results and slow the panel |
| Place Limit 10 before Sort to save cost | Can produce **wrong Top 10**; never trade correctness for speed |
| Sort then Limit from sufficient results | Correct Top N within received data, though backend may still return many rows |

For true Top N at large scale, consider sorting/limiting directly in the source query—such as PromQL `topk` with an appropriate expression—and verify the business question and query limits. A "Top N from query" table does not automatically prove every service across the organization was measured completely.

### 14.2. Some Computations Belong Near the Source

**Error ratios**, **request rates**, **histogram buckets**, and **SLOs/SLIs** often benefit from being defined in Prometheus or recording rules when reused across multiple places. This helps:

- Avoid repeating Join/Calculate across dozens of panels.
- Validate formulas before choosing Formats/Units.
- Reuse the same formula in Grafana-managed alert rules where supported.
- Test queries in Explore and share them with teammates.

Panel transformations are suited for **adjusting layout, presentation, and lightweight panel-level processing**. Just because a field appears in a Table does not mean Grafana-managed alerting can see it.

### 14.3. Panel Transformations Differ from Server-Side Expressions

| Layer | Conceptual Execution Location | Example | Relationship to Alerting |
| --- | --- | --- | --- |
| **Data source query** | Backend like Prometheus/Loki/Tempo | PromQL `rate`, LogQL `count_over_time` | Can be used in alert rules per data source/rule capabilities |
| **Grafana server-side expressions** | Grafana expression layer where supported | Math, Reduce, Resample | Can be used in Grafana-managed alerting per configuration |
| **Panel transformations** | Panel data/display pipeline | Join, Organize, Filter, Sort, Add field | Do not automatically become alert rule evaluation steps |
| **Field options** | Panel field formatting layer | Unit, Min/Max, No value, display thresholds | Do not define alert logic |

Do not confuse the **Reduce transformation** in a panel with the **Reduce expression** in alerting just because the names look similar. The two mechanisms have different data models and execution scopes. When a dashboard and an alert show different numbers, check queries, evaluation times, windows, and reduction behavior at each respective layer.

### 14.4. Watch for Variations Across Provisioning

Dashboards may be deployed via JSON/provisioning. After upgrading Grafana or plugins:

- Query Format/Instant/Range changes can alter frame schemas.
- Post-transformation field names, aliases, and Ref IDs can change.
- A transformation may fail to find an expected field.
- Join/Organize in newer versions may emit extra/fewer columns or alter display.
- Data links can lose key fields if a transformation drops them.

A successful JSON import does not guarantee every step's **input/output contract** remains intact. Check **Inspect → Data** and a reference dataset after deployment.

## 15. Step-by-Step Testing Workflow in Grafana

Menu items such as **Edit panel**, **Transformations**, **Inspect → Data**, **Query Inspector**, and the ability to temporarily disable individual transformations may vary across Grafana versions. Follow these principles instead of memorizing button positions.

### 15.1. Before Adding Transformations

1. **Write down the target output**: one row per service with RPS, 5xx ratio, and p95.
2. **Inspect Queries A/B/C independently** in Explore or the query inspector.
3. Record **frame counts**, field names/types, labels, timestamps, and row/series counts for each query.
4. Confirm the sources measure the same environment, time range, service grain, and units.
5. Cross-check at least **two services** and one missing-data case.

### 15.2. After Each Transformation: Check Input/Output Contracts

Keep a checklist table:

| Step | Frames Before → After | Fields Before → After | Rows Before → After | What to Verify |
| --- | --- | --- | --- | --- |
| Labels to fields | … | labels → `service` column | … | IDs/labels remain intact |
| Join by field | … | A/B/C → combined table | … | No unintended row drops or duplication |
| Convert field type | … | string → number | … | No unexpected nulls |
| Add calculation | … | adds `error_ratio` | … | 6/120 = 0.05 for checkout |
| Organize | … | rename/select columns | … | No deletion of fields needed for links |
| Sort by | … | same fields | … | Checkout appears before inventory |
| Limit | … | same fields | N → 2 | Only true Top 2 remain |

If a step does not let you view intermediate results directly, temporarily **disable** later steps or test on an isolated lab panel copy within permitted boundaries, checking each stage; avoid editing active on-call production dashboards.

### 15.3. What Makes a Good Reference Test Dataset?

Testing only complete, clean rows easily misses bugs. Include at minimum:

- A **high-traffic, high-error** service: checkout.
- A **medium-traffic, moderate-error** service: inventory.
- A **low-traffic, distinct-ratio** service: payment.
- A service **missing data in Query B**: to test outer/inner joins.
- A service with **zero denominator**: to test 0/0 and null handling.
- A `requests_per_sec` field stored as **string** in a test case: to test Convert type.
- A **skewed timestamp** case between A and B when testing range queries.

This is test data, not a suggestion to alter counters or drop production telemetry.

## 16. Investigation Scenario: Wrong Top 2 After Adding a Transformation

**Hypothetical scenario:** an operations team has a dashboard prioritizing services for investigation. On-call engineers ask to display only **the two services with the highest HTTP 5xx rate**. A team member sets Limit = 2 first to cut row counts, then adds Sort by descending `error_ratio`.

### Step 1 — Recognize an Implausible Result

The final table shows inventory and payment, yet checkout's detail dashboard reports a 5xx rate of 5%. The team suspects a Prometheus bug or data lag. Before querying broadly, check **transformation order**.

### Step 2 — Inspect Pre-Limit Results

Queries A/B return all four services; Join and Calculation yield:

```text
inventory: 2.5%
payment:   2.0%
checkout:  5.0%
catalog:   0.1%
```

The arithmetic is right. The bug occurred at **Limit placed before Sort**; checkout was discarded when Limit ran.

### Step 3 — Reorder

Move Sort by `error_ratio` descending ahead of Limit. New result: checkout 5%, inventory 2.5%. Do not adjust units or thresholds to "mask" the issue when the underlying data is valid.

### Step 4 — Check Another Failure Mode: Service Dropped After Join

Suppose `catalog` has no series in Query B. Under inner join, it disappears from the table. Reordering Sort/Limit will not restore `catalog`; check upstream **Join type, Query B, and instrumentation**. Both issues manifest as "missing service in table," but their root causes sit at **different steps**.

### Step 5 — Drilldown

From the checkout row, open Explore on the Prometheus query with the same environment/time range to verify RPS and 5xx rate, then open Loki logs for checkout around the anomaly. If valid log/trace IDs exist, open Tempo to inspect a specific request. Keep service selection and absolute timestamps when handing off to the next shift.

### Step 6 — Scope-Accurate Conclusion

**Proven:** the previous pipeline picked the wrong Top 2 because Limit ran before Sort. **Not yet proven:** that checkout's root cause lies in a specific dependency. Continue inspecting metrics, logs, and traces at the exact timestamp to test technical hypotheses.

## 17. Lab Exercise: Building and Verifying a Six-Step Pipeline

### Preparation and Scope

Use a **Grafana lab** with a Prometheus instance holding properly instrumented counters and histograms, or a simulated source producing tables A/B/C as in Section 3. Do not touch production or induce outages to simulate missing data. If the example metrics do not exist in your environment, substitute **verified real metrics**; if using sample data, mark it clearly as **SIMULATED** rather than reporting it as backend-verified.

Final goal: **Table Top 2 services by HTTP 5xx ratio**, including `service`, `requests_per_sec`, `errors_per_sec`, `error_ratio`, and `p95_latency_seconds`, with consistent units and scope.

### Part A — Inspect Query Results Before Transforming

1. Create a Table panel in Grafana lab and select the right Prometheus data source UID.
2. Add Query A computing request rate per service; use **Instant** if you want one number per service at the evaluation timestamp.
3. Add Query B computing 5xx rate per service, matching Query A's environment and rate window.
4. Add Query C computing p95 latency from a classic histogram per service if the metric exists.
5. In Inspect → Data or your version's query data inspector, record field names, labels, data types, frame counts, and row counts for each query. If Queries A/B/C return multiple timestamps, note that Range mode is active and decide between Reduce or switching to Instant.
6. Check two services in Explore; verify `rate` uses a valid counter, has sufficient scrape samples, and queries do not mix environments/clusters.

### Part B — Normalize Schema and Join

7. If `service` exists only in series labels, use **Labels to fields** or an appropriate query format to expose key field `service`; check **actual output** before continuing.
8. Differentiate the Value fields of A/B/C via aliases or plugin-supported renaming to establish stable names `requests_per_sec`, `errors_per_sec`, `p95_latency_seconds`.
9. Apply **Join by field** on `service`. Pick the join mode intentionally; in a lab with all three tables complete, verify **one row per service**.
10. Simulate Query B missing service `catalog` and observe the difference between inner join and outer join where supported. Note explicitly that a blank cell does not mean errors/s = 0.
11. Test a multi-instance service: the rate query must aggregate to service grain rather than merely hiding the instance column in the Table.

### Part C — Calculate and Present

12. Use **Add field from calculation** after Join to compute `errors_per_sec / requests_per_sec`, naming the new field `error_ratio`.
13. With sample data, verify checkout `6/120 = 0.05`, inventory `2/80 = 0.025`, payment `0.6/30 = 0.02`, catalog `0.2/200 = 0.001`.
14. If a field is a string, apply **Convert field type** before calculation and document any parse failures.
15. Use **Organize fields** after Calculation to select/rename/reorder columns; do not delete fields needed downstream or by data links.
16. Set units: Requests/s and Errors/s as rates, error ratio as Percent (0.0–1.0), p95 latency in seconds or displayed as ms with proper unit conversion.
17. Test a row with requests/s = 0 or null; error ratio must be handled as undefined when no valid denominator exists.

### Part D — Reverse Order to Observe Failures

18. Place **Limit = 2** before **Sort by error_ratio descending**. Using the exact input order from Section 3, record the wrong output `inventory + payment`.
19. Reorder to **Sort by error_ratio descending → Limit = 2** and record the right output `checkout + inventory`.
20. Test **Organize dropping `errors_per_sec` before Add Calculation** in the lab copy and observe the error/invalid field selector; revert to the right order.
21. Test **Filter data by values `error_ratio >= 0.02`** before and after Calculation; explain why placing it before the field exists cannot express the same condition.
22. If the source has range data, test Reduce Mean **after** computing per-timestamp ratios and compare against the ratio of total counts/increases over the period; document the statistical question each answers.

### Part E — Context and Performance Checks

23. Create a data link from `service` to a detail dashboard or Explore; confirm `service`, `environment`, and `From/To` pass accurately without passing display text by mistake.
24. If Loki is available, open log lines for the selected service and time range; if Tempo and real trace IDs exist, open a trace to inspect a specific request.
25. Change the time range from 15 minutes to 6 hours; record the interpolated rate window, row count, frame count, and value reliability. Do not assume all differences stem from transformations.
26. If the panel is slow, inspect source queries, label cardinality, frames being joined, and intermediate row counts; optimize by aggregating/filtering at the source **without changing the Top 2 question**.
27. Save/reload the panel; if the dashboard is managed via provisioning, re-verify schemas/Ref IDs/field names in a permitted lab environment.

### Step-by-Step Transformation Tracking Sheet

| # | Step | Required Input | Verified Output | Status |
| ---: | --- | --- | --- | --- |
| 0 | A/B/C | Queries sharing time range and environment | Frames + labels + values | PASS/FAIL |
| 1 | Labels to fields (if needed) | `service` in labels | `service` field and Value field | PASS/FAIL/SKIP |
| 2 | Join by field | Key `service`, one row/key | Joined A/B/C table without row duplication | PASS/FAIL |
| 3 | Convert type (if needed) | Numeric or numeric-string fields | Valid Number | PASS/FAIL/SKIP |
| 4 | Add field from calculation | Two rate fields on the same row | Arithmetically accurate `error_ratio` | PASS/FAIL |
| 5 | Organize | All fields needed for presentation | Accurate names/units/columns | PASS/FAIL |
| 6 | Sort by | Numeric `error_ratio` | Rows sorted descending by ratio | PASS/FAIL |
| 7 | Limit | Sorted table | Accurate Top 2 | PASS/FAIL |
| 8 | Drilldown/Inspect | Rows and source carry context | Reproducible queries/links | PASS/FAIL |

Mark `SKIP` when a step is unnecessary because the data source already provides the required schema; **do not add transformations just to pad step count**.

### Lab Summary Sheet

| Item | Result to Record |
| --- | --- |
| Grafana version and data source UID | … |
| Absolute time range and timezone | … |
| Query Ref IDs and Instant/Range mode | … |
| Calculation window, step, scrape interval | … |
| Grain of each row | … |
| Schema after each transformation | … |
| Rows dropped/duplicated after Join? | Yes/No, cause |
| Output of `Limit → Sort` | … |
| Output of `Sort → Limit` | … |
| Handling of zero denominator and missing fields | … |
| Units, thresholds, data links | … |
| Interpolated query and Explore evidence | … |
| Execution status | PASS / FAIL / NOT_VERIFIED |

**Completion criteria:** another engineer can read the input/output tables at each step, reproduce the accurate `error_ratio` and Top 2, identify at least **two cases where reordering changes the outcome**, and avoid confusing null with 0, rate with count, or panel transformations with alert expressions.

## 18. Self-Check Questions

**1. Why is "Transformations are an ordered chain" important?**  
Because each step receives the **already-modified result** from the preceding step. A deleted field, Limit-truncated rows, or a grain reduced earlier cannot automatically be recovered later.

**2. To get the Top 3 by error ratio, should Sort or Limit come first?**  
Put **Sort descending by `error_ratio` first**, then **Limit = 3**; putting Limit first sorts only the three rows selected in input order.

**3. Both Queries A and B have `service` labels, yet Join reports missing field `service`. What should you inspect?**  
Inspect the **actual data frames**: `service` may still be a series label rather than a field. Use an appropriate query format or Labels to fields, then verify after conversion.

**4. Why can joining on `service` across two Range queries go wrong?**  
Because each service has multiple timestamps in each query. Matching solely on `service` can pair points from different timestamps, duplicating rows or invalidating division; align on time × service grain, synchronize timestamps, or use Instant mode appropriately.

**5. Query B omits `catalog`; inner join drops `catalog`. Can you conclude `catalog` had zero errors?**  
No. Query B may lack the series due to instrumentation or missing data. An outer join reveals the blank cell without turning it into `0 errors/s`.

**6. Should Organize drop `errors_per_sec` before calculating `error_ratio`?**  
No, if Add field from calculation still needs that field. Only rename or hide after all calculation steps have used it.

**7. Is Reduce Mean of per-minute error ratios equal to the overall error ratio for the entire period?**  
Not necessarily. When traffic fluctuates, the mean of ratios does not equal total errors divided by total requests. Define proper weighting and measurement goals.

**8. Why might Convert field type be required before Add field from calculation?**  
Because data can arrive as strings. Arithmetic requires valid Numbers; unparseable strings can produce nulls or errors.

**9. Does setting Field options No value to `0%` fix a `0/0` division?**  
No. It only alters display text and can mask an undefined ratio.

**10. The query runs fine, yet the panel becomes slow after Join. Which layer should you investigate?**  
Inspect frame/row counts, cardinality, grain, and source-side aggregation/filtering; joining overly granular data can create huge intermediate row sets.

**11. Why can a Table after Sort/Limit still miss a high-error service?**  
Because the service could have been filtered/top-k'd by the backend query, dropped by an inner join due to a missing series, or excluded by a Filter before Sort. Check **all preceding steps**.

**12. Does a Grafana-managed alert automatically evaluate a panel's Add field from calculation?**  
No. Alerting evaluates the queries/expressions configured on the alert rule; it does not copy panel transformation pipelines.

**13. A Logs Table shows 100 error rows. Can you call that 100 failed requests?**  
No. Line limits may apply, and a single request can emit multiple logs or none; use reliable event counts/populations.

**14. When should you remove a transformation?**  
When the data source already returns the desired schema or the computation is better/more reusably performed at the source. Short pipelines with clear input/output contracts are easier to maintain.

## Key Takeaways

**Transformation order is part of data semantics.** Each step reads existing data frames/fields/rows and emits new input for the next step; not all transformations can be swapped. When joining multiple queries into a table, **normalize keys and types → Join at the right grain → calculate once columns align → organize fields → Sort then Limit**. For time series, also align timestamps, steps, and calculation windows. For missing data, preserve the distinction among **0, null, No data, and query errors**. Inspect **intermediate results and schemas at every step**, apply accurate names/units, and cross-check signals across Explore, Loki, and Tempo during investigations. A sound pipeline does more than render data—it lets responders **prove what inputs produced the final result, in what order, and under what limitations**.
