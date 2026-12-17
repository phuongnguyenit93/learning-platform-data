# Merging Multiple Tables or Series According to Actual Data Structure

## Lesson Objectives

A Grafana dashboard is monitoring `checkout-api`. Query A from Prometheus returns **HTTP requests/second**, Query B returns **HTTP 5xx requests/second**, and Query C from PostgreSQL returns the **service owner**. The designer wants a Table containing `service`, `request_rate`, `error_rate`, and `owner`. Placing the three results side by side and assuming “row 1 of A corresponds to row 1 of B” can assign **payment-api's errors to checkout-api** whenever row order or row counts differ. A clean-looking but misjoined table is far more dangerous than a panel showing an error.

In Grafana, several transformations support joining or organizing data, such as **Merge series/tables**, **Join by field**, **Join by labels**, and **Concatenate fields**. They do not share the same semantics. Some merge rows by **common fields**, some append fields into a wide table, some use **labels** to form keys, and joining by **Time** requires explicit handling of timestamps and resolution.

This lesson belongs to the **Data Joining and Calculations** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. Its scope covers designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; and using Explore, panels, variables, transformations, signal linking, permissions, and provisioning during incident investigation.

After this lesson, you will be able to:

1. Read **data frame** structure, field types, labels, identifier keys, and data granularity before mixing datasets.
2. Distinguish **key-based join**, **table merge**, **column concatenation**, **label-based join**, **row stacking**, and **cross-series calculations**.
3. Choose **Merge series/tables**, **Join by field**, **Join by labels**, or **Concatenate fields** accurately, rather than treating them as synonyms for the same operation.
4. Distinguish **Inner join** and **Outer join** and their impact on unmatched rows, nulls, and missing samples.
5. Prevent data duplication caused by non-unique keys or many-to-many joins; avoid aligning data by row position without a reliable key.
6. Normalize types, timestamps, labels, units, and aggregation levels before joining; compute ratios with valid denominators.
7. Know when to join in **PromQL/LogQL/SQL**, when it fits in Grafana, and when to use **data links** instead of forcing joins across logs/traces.
8. Diagnose results using **Explore, Query inspector, Inspect → Data**, comparing raw frames with post-transformation data.

> **Guiding principle:** Ask **“Do these two values refer to the same entity and the same time interval?”** before asking “which transformation should I use?”. Without proving that first, a join can yield data that is *syntactically clean yet semantically wrong*.

---

## 1. Grafana Data Is Not Always a SQL Table

Grafana typically receives query results from data sources as **data frames**: each frame consists of named, typed **fields** and arrays of values. One query can return one frame, multiple frames, a table, or multiple time series. A field can carry labels and metadata in addition to values.

### 1.1. Three Basic Shapes

**Tabular shape** — each row represents an entity/observation:

| service | environment | request_rate |
| --- | --- | ---: |
| checkout-api | prod | 84.7 |
| payment-api | prod | 32.4 |

**Time series shape** — each point has a timestamp and a measurement:

| Time (UTC) | checkout-api requests/s |
| --- | ---: |
| 10:00:00 | 80 |
| 10:01:00 | 85 |
| 10:02:00 | 91 |

**Long/narrow shape** — a table containing time, identifier dimensions, and values:

| Time (UTC) | service | request_rate |
| --- | --- | ---: |
| 10:00 | checkout-api | 80 |
| 10:00 | payment-api | 32 |
| 10:01 | checkout-api | 85 |
| 10:01 | payment-api | 31 |

The long shape works well for a Table, but not every join or visualization automatically treats `service` as a separate series. Sometimes **Prepare time series**, **Partition by values**, **Rows to fields**, or a query change is required to produce the right frame, depending on version and data type. Changing a field type or Display name does not automatically reshape a table.

### 1.2. “Same Row Count” Does Not Mean “Same Entity”

Two independent queries:

**Query A — Requests/s**

| service | request_rate |
| --- | ---: |
| checkout-api | 84.7 |
| payment-api | 32.4 |

**Query B — Errors/s**

| service | error_rate |
| --- | ---: |
| payment-api | 2.2 |
| checkout-api | 0.4 |

If two columns are joined **by row position**:

| service | request_rate | error_rate |
| --- | ---: | ---: |
| checkout-api | 84.7 | 2.2 |
| payment-api | 32.4 | 0.4 |

This table is **wrong**. The correct table must be:

| service | request_rate | error_rate |
| --- | ---: | ---: |
| checkout-api | 84.7 | 0.4 |
| payment-api | 32.4 | 2.2 |

You must join on the **`service` key**, not on row index or returned sort order.

### 1.3. Four Foundational Questions

Before adding a transformation, write down:

1. **What does one row or point represent?** A service, an instance, a route, a request, a span, or a time bucket?
2. **What is the identifying key?** `service`, `(service,region)`, `trace_id`, `job_id`, or `(service,Time)`?
3. **Is it unique by that key?** Does a service have one row, or multiple rows by pod/status/time?
4. **Do the measurements share the same timestamp/window/unit?** `requests/s` over 5 minutes is not automatically equivalent to a whole-day `COUNT(*)`.

If you cannot answer these yet, normalize the data or fix the query first.

---

## 2. Commonly Confused Data-Mixing Operations

| Actual Need | Tool Typically Considered | Critical Requirement |
| --- | --- | --- |
| Multiple tables share **common fields** and rows with matching keys should merge | **Merge series/tables** | Confirm the common fields actually form a key |
| Two tables need joining on a **specific field** such as `service` | **Join by field** | Check key uniqueness and Inner/Outer mode |
| Multiple time series identified by **labels** need a wide Table by label | **Join by labels** | Join label must exist and identify properly |
| Keep **fields** from multiple frames side by side without key-based matching | **Concatenate fields** | **Do not** assume rows at the same index are related |
| Extract one summary value per series before joining | **Reduce** then join | Calculation must be valid (Last/Mean/Max...) |
| Convert long/wide or organize series by labels | **Prepare time series / Labels to fields / Partition by values** depending on version | Shape must fit the visualization |
| Add a calculated metric from two aligned numeric fields | **Add field from calculation** | Both fields must share key/time and compatible units |
| Append **rows** with the same schema | `UNION ALL` query, controlled union steps, or backend | Appending rows differs from key-joining columns |
| Relate **a log event** to **a trace** | **Data link/correlation** or join on trace ID if suitable table exists | Trace ID must be real; permissions and time range must align |

This is an **option selection table**, not a guarantee that every transformation looks identical across all Grafana versions. Outer join types, field selectors, and cross-source capabilities depend on configuration and plugins.

### A Decision Flowchart

```mermaid
flowchart TD
  A["Multiple frames/queries to combine"] --> B{"Goal?"}
  B -- "Append rows with same schema" --> C["UNION ALL / normalize at source"]
  B -- "Add columns from another table" --> D{"Reliable shared key?"}
  D -- "Yes" --> E["Join by field or Merge<br/>check cardinality"]
  D -- "No" --> F["Do not join by row index;<br/>create key or keep separate panels"]
  B -- "Many labeled series into a Table" --> G["Join by labels<br/>or Reduce + normalize"]
  B -- "Place fields side by side" --> H["Concatenate fields<br/>do not infer row matching"]
  B -- "Calculate A/B" --> I["Align keys, time, units<br/>then Calculate or compute in backend"]
  E --> J["Inspect Data / verify rows"]
  G --> J
  H --> J
  I --> J
```

---

## 3. Merge Series/Tables: Merging by Common Fields

The **Merge series/tables** transformation is designed to merge multiple results into a single table/frame when rows share **common values in common fields**. It does not mean “sum all numbers” or “take the first row of this query and pair it with the first row of that query.”

### 3.1. Appropriate Example

Query A:

| service | environment | request_rate |
| --- | --- | ---: |
| checkout-api | prod | 84.7 |
| payment-api | prod | 32.4 |

Query B:

| service | environment | error_rate |
| --- | --- | ---: |
| checkout-api | prod | 0.4 |
| payment-api | prod | 2.2 |

The common fields with matching names and values are `service` and `environment`. A Merge can yield:

| service | environment | request_rate | error_rate |
| --- | --- | ---: | ---: |
| checkout-api | prod | 84.7 | 0.4 |
| payment-api | prod | 32.4 | 2.2 |

### 3.2. When Merge Is Dangerous

If Query B also has `region` while Query A does not:

**Query A**

| service | request_rate |
| --- | ---: |
| checkout-api | 84.7 |

**Query B**

| service | region | error_rate |
| --- | --- | ---: |
| checkout-api | ap-southeast-1 | 0.4 |
| checkout-api | eu-west-1 | 1.0 |

Joining solely on `service` is **semantically incomplete**: one side is **service-wide**, the other is **per-region**. Regardless of whatever table the UI produces, you must not treat `84.7` as the request rate of each region. You must:

- Aggregate errors up to the **same service level**, or
- Break down requests to **each region**, or
- Display in separate panels/notes if matching granularity is unavailable.

### 3.3. Shared Field Names Can Also Cause Errors

Two queries both return a field named `Value`, where:

- A: `Value = requests/s`.
- B: `Value = errors/s`.

Identical names **are not proof of identical quantities**. Create aliases `request_rate` and `error_rate` directly in the queries, or use Rename/Organize at the right stage. Every shared field used by Merge for identification should be an intentional **key**, not an accidental name collision.

### 3.4. Merge Testing Procedure

1. Open each query individually in Explore or Inspector and note field names and types.
2. Identify common fields: `service`, `environment`, `region`, `Time`, etc., if present.
3. Verify that matching key values **genuinely mean the same thing** and have compatible types.
4. Add **Merge series/tables** in Transformations.
5. Check before/after: how many rows, which fields appear, are there nulls?
6. Test a service present in only one source; observe whether data is kept or dropped.
7. Test a key with two rows; see if it gets mis-merged or multiplied.
8. If results are hard to predict, use **Join by field** with an explicit key or push the join down to SQL/backend.

**Note:** Merge is not a universal replacement for SQL Join; its semantics and shared-field scope must be verified on real data.

---

## 4. Join by Field: Joining on an Explicit Key

**Join by field** is appropriate when you want to select a specific field as the join key. Common variants include **Inner join** and **Outer join** with options for time series/tabular depending on the Grafana version.

### 4.1. Inner Join Keeps Keys Appearing on Both Sides

A — Requests/s:

| service | request_rate |
| --- | ---: |
| checkout-api | 84.7 |
| payment-api | 32.4 |
| catalog-api | 218.2 |

B — Errors/s:

| service | error_rate |
| --- | ---: |
| checkout-api | 0.4 |
| payment-api | 2.2 |

Inner join on `service` produces results for **services present in both A and B**:

| service | request_rate | error_rate |
| --- | ---: | ---: |
| checkout-api | 84.7 | 0.4 |
| payment-api | 32.4 | 2.2 |

**catalog-api disappears from the table**, yet there is no evidence catalog-api stopped running. It simply lacked a matching key in B. If B omits a series because an exporter only emits the counter after the first error, Inner join will **hide a healthy service or a service suffering telemetry loss**.

### 4.2. Outer Join Keeps Unmatched Keys

An appropriate tabular Outer join can retain catalog-api:

| service | request_rate | error_rate |
| --- | ---: | ---: |
| checkout-api | 84.7 | 0.4 |
| payment-api | 32.4 | 2.2 |
| catalog-api | 218.2 | null |

**null does not mean 0 errors/s**. A table showing `catalog-api, error_rate=null` must be interpreted as **no matching value from query B**. If the app does not initialize error counters, this may be normal; if a collector lost data, it may indicate an observability failure. An explicit convention is needed.

### 4.3. “Left Join” Is Not a Universal Option

SQL users are familiar with **LEFT/RIGHT/FULL JOIN**, yet the modes in Grafana's **Join by field** do not necessarily offer every SQL variant. Some versions list **Inner**, **Outer (time series)**, and **Outer (tabular)**.

If the business requirement is **“keep every row from inventory A, even when B has no value”**, the most reliable approach is usually a **LEFT JOIN in SQL** or a backend query that preserves a fixed inventory set. Do not assume UI Outer join defaults to left join or full join semantics across every version.

### 4.4. Joining on One Key When Multiple Keys Are Actually Needed

Example:

| service | region | request_rate |
| --- | --- | ---: |
| checkout-api | ap-southeast-1 | 80 |
| checkout-api | eu-west-1 | 25 |

Query B:

| service | region | error_rate |
| --- | --- | ---: |
| checkout-api | ap-southeast-1 | 0.2 |
| checkout-api | eu-west-1 | 1.0 |

If you join only on `service`, you risk pairing **both request rows with both error rows**, yielding four combinations. The right key is **`(service,region)`**, not `service` alone.

Solutions:

1. If the data is in SQL, join with **two conditions** `A.service=B.service AND A.region=B.region`.
2. If the UI only supports a single join field, consider generating a stable **composite key** in the query (or using multi-field mechanisms if supported and tested in your version).
3. Do not use arbitrary string concatenation if values can contain delimiters or empty strings. Use unambiguous encoding or canonical identifier keys.
4. Or aggregate both A and B up to the same service level if per-region comparison is unnecessary.

**A join key is an identity contract**, not whichever field happens to be easiest to click in a dropdown.

---

## 5. Cardinality: Why Can a Join Multiply Data?

Suppose A has **two rows** with `service=checkout-api`, and B has **three rows** for the same service.

A:

| service | pod | request_rate |
| --- | --- | ---: |
| checkout-api | pod-a | 40 |
| checkout-api | pod-b | 45 |

B:

| service | status | error_rate |
| --- | --- | ---: |
| checkout-api | 500 | 0.2 |
| checkout-api | 502 | 0.3 |
| checkout-api | 503 | 0.4 |

Joining on `service` without aggregation creates a **many-to-many** relation that can produce **2 × 3 = 6 rows**. Taking `SUM(request_rate)` over the result counts each pod three times; total request rate becomes **255** instead of **85**.

### 5.1. Cardinality Classification

| Relationship Type | Example | Consequence |
| --- | --- | --- |
| **1:1** | One row/service on A and one row/service on B | Usually straightforward to join |
| **1:N** | One service on A, many status codes on B | Repeats A's numbers across every status |
| **N:1** | Many pods on A, one inventory row on B | Inventory data repeats; acceptable if clearly understood |
| **N:M** | Many pods and many status codes for the same service | Prone to multiplying rows and sums |

Not every transformation handles duplicates explicitly like a SQL join. **Never rely on a specific duplicate-handling behavior without testing your Grafana version and data frames.** Regardless of how the engine merges, multiplies, or keeps rows, **non-unique keys signal that the model must be revisited**.

### 5.2. Choose Granularity Before Joining

To achieve a one-row-per-service dashboard:

**Step A:** Query A computes request rate **`sum by(service)`**.

**Step B:** Query B computes error rate **`sum by(service)`**, combining status codes per definition.

**Step C:** Join the two results on service, with at most one value/service on each side for the same timestamp/observation set.

If you want data by both pod and status code, the model needs a key/dimension that genuinely aligns both datasets. Keep two separate panels rather than forcing a meaningless many-to-many table.

### 5.3. Testing Uniqueness

Ask for each query:

- Is `service` unique in the current result?
- If not, is it due to `region`, `pod`, `status`, or `Time`?
- Are there `null` or empty keys?
- Do label values differ in letter case or whitespace?
- Could renamed entities or reused IDs cause false joins?

If a key is not unique, pre-join **Group by or query aggregation** is valid only if the aggregation logic makes sense. Do not take the Mean of an enum status or sum p95 latencies arbitrarily just to “collapse it into one row.”

---

## 6. Join by Labels: When Identity Lives in Time Series Metadata

Prometheus typically returns series carrying **labels** such as `service`, `region`, `instance`, and `route`. Those are not necessarily standalone tabular columns from the start.

Example:

```text
request_rate{service="checkout-api",region="ap-southeast-1"} 80
request_rate{service="payment-api",region="ap-southeast-1"} 30

error_rate{service="checkout-api",region="ap-southeast-1"} 0.4
error_rate{service="payment-api",region="ap-southeast-1"} 1.2
```

Goal: a table where each row is a `service` with `request_rate` and `error_rate` fields. **Join by labels** can combine multiple results/series into a wide table based on the label you select, depending on frame structures and Grafana options.

### 6.1. Matching Labels Matter More Than Matching Series Names

If Query A has labels:

```text
service="checkout-api", region="ap-southeast-1"
```

and Query B only has:

```text
service="checkout-api"
```

joining on service may mix **one region** with the **entire service**, depending on query aggregation. If you want a table by service+region, both results must share the same level and retain all required labels.

### 6.2. A Practical Workflow

1. Run both Prometheus queries with the **same environment, time range, and point-in-time semantics**.
2. Verify labels in Explore/Inspect Data.
3. If **one value/series** is needed for a Table, select Instant query or Reduce with an appropriate calculation and check freshness.
4. Add **Join by labels** and pick the join label if supported by the current transformation.
5. Name output fields clearly: `request_rate`, `error_rate`.
6. Check services appearing on only one side.
7. Check whether remaining labels cause unexpected duplicate or split rows.
8. Verify units, nulls, zeros, and row counts.
9. If computing an error ratio, ensure both numerator and denominator refer to the **same service and same window**.

### 6.3. When Labels Have Not Become Fields Yet

Operations such as **Labels to fields** convert label metadata into columns before performing a tabular join. In some pipelines, this transformation performs internal merges, so always inspect the output—especially when labels are inconsistent across series.

If the output grows overly complex, prefer **adjusting the PromQL query** to preserve the exact labels needed and letting Grafana render separate series or normalize into a clear shape.

### 6.4. Do Not Join on `job` If You Actually Need `instance`

Two instances sharing `job="checkout-api"` can be in different states. Joining CPU by `job` with error rate by `instance` is a mismatch. The right key may be `(job,instance)`, though cardinality and measurement intent must be verified.

---

## 7. Concatenate Fields: Placing Fields Side by Side, Not a Key-Based Join

**Concatenate fields** is used to combine fields from multiple frames into a single set of fields for display. It is useful when data is already **positionally aligned** or when multiple columns need to be brought into one panel.

Remember, however:

- **It does not prove row N across two frames refers to the same entity.**
- It is not a business-key join.
- When row counts or timestamps differ, inspect how the transformation constructs rows and nulls in your version.
- If data is unaligned, placing columns side by side creates a “spurious correlation” table.

### 7.1. Misleading Example

A:

| service | requests |
| --- | ---: |
| checkout-api | 80 |
| payment-api | 30 |

B:

| service | errors |
| --- | ---: |
| payment-api | 1 |
| checkout-api | 3 |

If concatenated, the fields sit side by side, yet there is **no guarantee payment-api's errors land on payment-api's row in A**.

The right approach when one row/service semantics are required: use Join by field on service or normalize queries. Concatenate is only suitable when **per-row correspondence is unnecessary** or row alignment is firmly guaranteed externally.

### 7.2. When Is It Reasonable?

- A set of fields intentionally aligned by position under a verifiable data contract.
- Combining separate fields from frames into one visualization without requiring a business join key.
- An intermediate processing step, after which schema and row counts must still be verified.

When building an incident investigation dashboard, **never choose Concatenate simply because the output resembles the wide table you want**.

---

## 8. Time Series: Joining by Time Is Harder Than Joining by Service Name

### 8.1. Two Queries with Non-Overlapping Timestamps

Query A — Requests/s:

| Time | request_rate |
| --- | ---: |
| 10:00:00 | 80 |
| 10:01:00 | 85 |
| 10:02:00 | 91 |

Query B — Error rate:

| Time | error_rate |
| --- | ---: |
| 10:00:30 | 0.4 |
| 10:01:30 | 0.2 |
| 10:02:30 | 0.5 |

Nearby points **do not have equal timestamps**. An exact-match join on Time may yield no pairs containing both values.

Do not implicitly assume `10:00:00` and `10:00:30` are the same point. For rate metrics, each point also represents a **time window** (e.g., 5 minutes), not just an isolated instant.

### 8.2. Inner and Outer When Joining Time

**Inner join on Time** usually keeps only timestamps present in both sets.

**Outer join on Time** can keep the union of timestamps and fill missing values with null; this reveals misalignment rather than hiding one query.

| Time | request_rate | error_rate |
| --- | ---: | ---: |
| 10:00:00 | 80 | null |
| 10:00:30 | null | 0.4 |
| 10:01:00 | 85 | null |
| 10:01:30 | null | 0.2 |

Depending on version and type, **Outer (time series)** supports merging frames by timestamp. Still, **null does not mean zero**, and you must not arbitrarily divide `error_rate / request_rate` across values from two different timestamps.

### 8.3. Deliberately Align Resolution

You may need to:

- Use the **same data source query time range** and step where appropriate.
- Unify **interval/rate window** in PromQL.
- Standardize UTC/timezone and ensure the Time field actually has type Time.
- Convert epoch seconds vs. milliseconds accurately.
- Perform aggregation/rollups in the backend using defined buckets.
- Sort properly by time and handle gaps explicitly.

**Do not use a “fill null with previous value” option** to conclude errors and requests occurred at the same time if the sources have different latency or sampling. Forward-fill, interpolation, and resampling are **assumptions about the real world**, not just formatting; they must be justified.

### 8.4. Do Not Join Multiple Services Solely on Time

If Query A has 100 service series and Query B has 100 series, both at Time 10:00, joining on Time can create a frame with many fields or duplicated names without **confirming which numbers belong to the same service**.

The semantic key is usually **`(service,Time)`** or **`(service,region,Time)`**; you need appropriate frame structures or backend operations. Never combine a measurement from checkout-api with one from payment-api just because their timestamps match.

### 8.5. Instant vs. Range

An **Instant query** retrieves values evaluated at a single timestamp (suited for snapshot Tables), though the source may use the latest sample within a lookback limit; it is not necessarily an observation created at that exact second.

A **Range query** produces a sequence of points across an interval. When joining:

- Do not pair an Instant A with a Range B and treat them as sharing the same time domain.
- Do not take the Mean of two series simply because each has one number after Reduce if their windows or freshness differ.
- If `$__rate_interval` varies with step, verify both queries share the same window definition before computing ratios.

---

## 9. Normalizing Keys and Types Before Joining

### 9.1. String Differs from Number

SQL Table A has a String `service_id` `"00123"`; B has the number `123`. Casting A to Number can strip leading zeros. If `00123` is an identifier code, **keep String** on both sides and establish a valid mapping.

When a join key is a genuine numeric identifier, you may Convert field type appropriately; however, ensure there is no precision overflow, null, or invalid String values.

### 9.2. Strings with Whitespace or Casing Differences

`"checkout-api"` differs from `"Checkout-API"` or `"checkout-api "` under exact matching. Upstream/query normalization rules are needed if the business considers them the same entity.

Do not automatically lowercase trace IDs, secrets, or case-sensitive IDs without knowing the contract.

### 9.3. Composite Key

A `service+region` key must be handled unambiguously. Naive concatenation:

```text
service + "-" + region
```

can cause unintended collisions if components contain `-`. With SQL, prefer joining on two separate columns. If forced to generate a composite key at the source, use an escaped/length-prefixed format or canonical identifier and test uniqueness.

### 9.4. Time Field

SQL results often have a `time` field; Prometheus has `Time`; Loki log records have timestamps. Similar names are insufficient: verify **Time type**, epoch scale, and common instant.

Never use Display name to “fix” a wrong timestamp. If needed, Convert field type with format and timezone checks; prefer normalizing at the source.

### 9.5. Units Are Not Part of the Key, Yet Affect Calculations

A join can align rows properly and still produce a wrong ratio:

- Query A returns `duration_seconds = 0.42`.
- Query B returns `duration_ms = 420`.

Both represent the same duration in **different units**. To subtract or compare, normalize numbers to one unit. Setting a Unit formatter **does not modify expressions in Add field from calculation**.

---

## 10. Post-Join Calculations: Same Meaning, Same Level, Same Time

A common calculation is **error ratio**:

\[
\text{Error ratio}
=
\frac{\text{HTTP 5xx requests/s}}{\text{All HTTP requests/s}}
\]

Conditions:

- Numerator and denominator share the **same service/region/route scope**.
- Same time interval or acceptable rate logic.
- Same request event class; do not mix log counts with HTTP request counts when sampling/dropping occurs.
- Denominator is valid and greater than 0.
- Know how missing 5xx series should be handled; null does not automatically equal 0.

### 10.1. After Joining Two Fields

| service | requests_per_second | errors_per_second |
| --- | ---: | ---: |
| checkout-api | 80 | 0.4 |
| payment-api | 30 | 1.2 |

With an appropriate calculation:

| service | requests_per_second | errors_per_second | error_ratio |
| --- | ---: | ---: | ---: |
| checkout-api | 80 | 0.4 | 0.005 |
| payment-api | 30 | 1.2 | 0.04 |

Multiply by `100` only if you want a 0–100 numeric output; if keeping `0.005` and `0.04`, select **Unit Percent (0.0–1.0)** to display **0.5%** and **4%**.

### 10.2. When the Denominator Is 0

If `requests_per_second = 0`:

- Do not divide by 0 or display “0% errors” as if there were traffic.
- Leave the ratio **null/undefined** or apply an explicit business policy.
- Distinguish **no requests** from **no telemetry**.

Showing “N/A — no traffic” is better than an uncontextualized 0% on most SLO dashboards.

### 10.3. Computing in PromQL May Be Better Than Joining in Grafana

If all metrics come from Prometheus with consistent labels and definitions, consider calculating within a single PromQL expression to keep matching logic close to the source:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout-api|payment-api",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout-api|payment-api"
    }[$__rate_interval]
  )
)
```

PromQL uses **vector matching on output labels**. Here both sides use `sum by(service)`, avoiding mismatched `status` labels. Still:

- If the 5xx series is missing, the result may **omit the service** rather than defaulting to 0.
- If the denominator is 0, division will not yield a valid SLI ratio.
- If the two sides use different windows/filters, division remains wrong.
- If one side loses telemetry, missing series must not be interpreted as zero errors.

When data may be incomplete, design an additional scrape/telemetry health panel or dedicated policy.

### 10.4. When Add Field from Calculation Fits

In Grafana, **Add field from calculation** operates on numeric fields already inside a data frame. It fits when:

1. Fields are already **joined cleanly as one row/service or one timestamp**.
2. Both are already Number and in matching units.
3. Inputs have no duplicates producing multiple results for the same key.
4. Null/0 handling is intentional.
5. The new output has a clear name and Unit.

A calculation cannot detect **“payment-api's error_rate landed on checkout-api's row.”** Verify the join before calculating.

---

## 11. SQL: Perform Joins in the Backend When Keys Are Multi-Part or Data Is Large

In PostgreSQL, SQL Joins are often clearer than transformations when joining on **multiple keys**, needing strict control of **LEFT/INNER JOIN**, or handling millions of rows.

### 11.1. Example Model

Table `service_requests_5m`:

| bucket_start | service | region | request_count |
| --- | --- | --- | ---: |
| 10:00 | checkout-api | ap-southeast-1 | 1200 |
| 10:00 | payment-api | ap-southeast-1 | 600 |

Table `service_errors_5m`:

| bucket_start | service | region | error_count |
| --- | --- | --- | ---: |
| 10:00 | checkout-api | ap-southeast-1 | 18 |
| 10:00 | payment-api | ap-southeast-1 | 30 |

The key must include **bucket_start, service, region**. Joining solely on service can pair different time buckets, different regions, and multiply numbers.

### 11.2. Controlled Join Query

```sql
SELECT
  r.bucket_start AS "time",
  r.service,
  r.region,
  r.request_count,
  e.error_count,
  CASE
    WHEN r.request_count > 0
      AND e.error_count IS NOT NULL
      THEN e.error_count::double precision
           / r.request_count
    ELSE NULL
  END AS error_ratio
FROM service_requests_5m AS r
LEFT JOIN service_errors_5m AS e
  ON  r.bucket_start = e.bucket_start
  AND r.service = e.service
  AND r.region = e.region
WHERE $__timeFilter(r.bucket_start)
ORDER BY r.bucket_start, r.service, r.region;
```

Meaning:

- **LEFT JOIN** keeps every row in the requests table, even when errors lacks a row.
- `e.error_count = NULL` means no matching value; **never auto-convert to 0**.
- The ratio is computed only when the denominator is positive and error count was observed.
- `time` must be returned by the data source as an appropriate time field.

**Warning:** This example assumes pre-aggregated 5-minute tables. Confirm that `service_errors_5m` genuinely inserts an `error_count=0` row when there are no errors if the business needs to distinguish 0 from missing data.

### 11.3. Duplicates in the Source Can Still Multiply Rows

If the errors table has **two rows** for the same `bucket_start,service,region` due to an ETL retry, LEFT JOIN generates two corresponding rows. Downstream SUMs can inflate total requests.

Therefore:

- Enforce unique constraints where data is designed to have one row/key.
- Or aggregate each table down to one row/key before joining.
- Verify row counts and totals before and after joining.
- Do not fix duplicates by picking an arbitrary record without knowing the business semantics.

### 11.4. SQL CAST and Timezones

If one table stores `bucket_start` as String and the other as `timestamptz`, normalize types and timezones. Never join string `"2026-12-08 10:00"` with a UTC timestamp assuming equivalence.

For large datasets, prefer parsing/casting in queries/views or at ingestion rather than pulling all rows into Grafana and using Convert field type.

---

## 12. Mixing Prometheus Metrics with a SQL Inventory Table

An on-call dashboard needs to add **team owner** information for each service.

Prometheus instant results (e.g., after Reduce/Labels to fields):

| service | error_ratio |
| --- | ---: |
| checkout-api | 0.038 |
| payment-api | 0.061 |

SQL inventory:

| service | team | tier |
| --- | --- | --- |
| checkout-api | checkout-team | 1 |
| payment-api | payments-team | 1 |
| catalog-api | catalog-team | 2 |

### 12.1. Goal of the Join

Viewers want:

| service | team | tier | error_ratio |
| --- | --- | ---: | ---: |
| checkout-api | checkout-team | 1 | 0.038 |
| payment-api | payments-team | 1 | 0.061 |
| catalog-api | catalog-team | 2 | null |

This is an **inventory-driven** model: the expected service list comes from SQL, while the metric is an attribute that may be missing.

### 12.2. Why Not Inner Join?

If catalog-api has no recent metric due to a broken collector, Inner join **removes catalog-api from the table**. The dashboard hides the exact entity that needs alerting.

A tabular Outer join can retain unmatched rows, yet does not always strictly express “keep all of inventory A” like a LEFT JOIN. To guarantee correctness:

- Use a backend **LEFT JOIN** where data is integrated and permissions allow; or
- Use a separate inventory table and a telemetry completeness panel rather than forcing sources with differing permissions/access into one table;
- If using Grafana transformations, explicitly test services present on only one side and handle nulls.

### 12.3. Access Permissions and Data Source Federation

Grafana can combine results from multiple data sources at the visualization layer if queries return compatible data frames. This **does not mean** one data source inherits read permissions from another. Every query must be independently authorized, and transformations must never bypass tenant isolation.

If the SQL inventory belongs to another tenant or lacks permissions, the panel should display the appropriate permission/query error. Never fabricate team names or copy sensitive data just to make a table look complete.

### 12.4. Test Edge Cases

- Metric present, inventory missing row (new service).
- Inventory present, metric missing (lost telemetry).
- One service with multiple team owners in table (N:1 violated).
- Same service name in two environments: include `environment` in key or scope.
- Prometheus metric has multiple instances: reduce/aggregate to service before joining owner.
- Metric timestamp is stale: do not interpret as current state.

---

## 13. Loki Logs: Joining Events Differs from Joining Metrics

Logs are typically **events**, not a single current value per service. A service can emit thousands of log lines in a minute.

Example:

```json
{
  "timestamp": "2026-12-08T03:10:05Z",
  "service": "checkout-api",
  "request_id": "req-123",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "error": "payment timeout"
}
```

### 13.1. Joining Log Events with Request Info

Suppose Query A is error logs and Query B is SQL request metadata. If both share a **unique `request_id` or a defined relationship**, joining on `request_id` may make sense.

However:

- Logs may record multiple lines for the **same `request_id`**.
- SQL may contain multiple retries/attempts for a request.
- Not all logs include a trace/request ID.
- The data source may return logs as text/streams rather than a table with a `request_id` field.
- Joining by nearby timestamps is **not enough to prove the same request**.

If an accurate linked table is required, **extract fields**, normalize keys, and verify cardinality first. At high volume, joining in a dedicated backend/ETL or using data links is usually more appropriate.

### 13.2. LogQL Metrics for Time Series Shape

Example counting error logs by service in a 5-minute window:

```logql
sum by (service) (
  count_over_time(
    {environment="prod"} |= "payment timeout" [5m]
  )
)
```

The output is **matching log lines** in the window, **not HTTP requests/s**. Do not join it with HTTP request rate and divide to call it “HTTP error rate” when logs can have multiple lines per request, sampling, or drops.

To correlate log spikes with error rate metrics, place two Time series side by side or in linked panels. Comparing over the same time window aids investigation, yet **does not turn log count into error request count**.

### 13.3. When “Merge” Loses Event Meaning

A Merge based on `service` has an insufficient key if each service has 100 log events. To link a log to a request, use `request_id`/`trace_id` and understand 1:N/N:M relationships. If the goal is aggregation, aggregate logs by the **same window, labels, and unit** before comparing.

---

## 14. Tempo Traces: Use Data Links When Direct Joins Lack Clear Semantics

Trace data forms a tree of **traces → spans** with many attributes. One trace ID can have dozens or hundreds of spans. Not every Tempo query automatically returns a tabular frame with **one row/trace**.

### 14.1. Joining on Trace ID Requires Distinguishing Trace and Span

Suppose a log event has `trace_id`, and a span search table has:

| trace_id | span_id | duration_ms |
| --- | --- | ---: |
| trace-a | span-1 | 20 |
| trace-a | span-2 | 180 |
| trace-a | span-3 | 40 |

Joining the log with the spans table solely on `trace_id` can yield **three rows** for one log event, or more if there are multiple log lines per trace. Summing log counts after joining will multiply the result.

Clarify the goal:

- Inspect a specific trace? Use a **Data link** to open the trace in Tempo.
- One value/trace? Define how spans are selected/aggregated (root span? trace duration? error status?) before joining.
- Service-wide latency distribution? Use properly designed **metrics/tracing metrics**, not just an average of found spans.

### 14.2. Data Links Are Usually Safer and Clearer

From a Loki logs Table:

1. Keep `trace_id` intact as a String.
2. Create a Data link to Tempo/Explore using the ID from the **clicked row**.
3. Preserve appropriate time range and tenant/data source context.
4. Confirm `trace_id` exists in the data frame after transformations.
5. If a trace is not found, check sampling, ingestion, retention, permissions, or broken link syntax.

This preserves **one event → open trace to investigate**, instead of forcing an N:M join into a Table.

### 14.3. Avoid Inferring Causality from a Join

A table joining a metric spike with a slow trace span may suggest correlation, yet **joining on timestamp/ID does not prove causation**. Finding root cause requires inspecting span order, retries, dependencies, deployment events, and instrumentation quality.

---

## 15. Wide, Long, and Multi-Frame Time Series

### 15.1. Wide Format

| Time | checkout-api | payment-api |
| --- | ---: | ---: |
| 10:00 | 80 | 30 |
| 10:01 | 85 | 34 |

One Time field, multiple numeric fields. Suited to many Time series visualizations.

### 15.2. Long Format

| Time | service | request_rate |
| --- | --- | ---: |
| 10:00 | checkout-api | 80 |
| 10:00 | payment-api | 30 |
| 10:01 | checkout-api | 85 |
| 10:01 | payment-api | 34 |

This is an events/observations table with an identifier column. To create one series per service, a pivoted query or series-formatting transformations may be needed depending on version.

### 15.3. Multi-Frame

A data source returns multiple separate frames:

```text
Frame A: Time, request_rate   labels: service=checkout-api
Frame B: Time, request_rate   labels: service=payment-api
```

This format preserves labels in metadata. Transformations such as **Labels to fields**, **Prepare time series**, or **Join by labels** can reorganize frames for Table/Time series display.

**Important:** Reshaping is not calculating. A wide table merely indicates fields live in the same frame; it does not prove the series were queried with the same interval or units.

### 15.4. Choose the Right Visualization Before Mixing

- **Time series:** Can display multiple separate series **without joining** into a Table.
- **Table:** Usually needs fields joined into columns by key or Reduced to one row/service.
- **Stat:** Can Reduce each series individually without complex joins.
- **Bar chart:** Needs properly structured categories and numeric values.
- **State timeline:** Needs identity and state over Time, never average enum codes.

If the goal is merely placing requests/s and error ratio on the same dashboard, **two panels sharing the same time range** are often clearer and less risky than a complex join-and-calculate pipeline.

---

## 16. Workflow for Configuring Transformations in Grafana

General practical steps:

1. Open the dashboard and click **Edit panel**.
2. Carefully review queries A/B/C and their data sources.
3. Open **Query inspector** to check requests/responses, errors, field names, and timestamps.
4. Open **Inspect → Data** or preview, noting frame/row/field counts prior to transformations.
5. Define the target: one row/service or series over time?
6. If needed, add **Convert field type** for keys or numbers, or **Labels to fields/Prepare time series** to build the right structure.
7. If one value/series is needed, choose **Reduce** or Instant query with verified freshness.
8. Add **Merge series/tables**, **Join by field**, **Join by labels**, or **Concatenate fields** matching the defined problem.
9. Immediately check the output after the join step: keys, row counts, nulls, duplicates, and units.
10. Only then add **Add field from calculation**, **Group by**, **Sort by**, or **Organize fields** if needed.
11. Configure Unit, Decimals, Display name, field overrides, thresholds, and links on the exact fields.
12. Test `environment/service/region` selections, multi-select/All, varying time ranges, missing data, and single-source errors.
13. Save the dashboard; if provisioned, export JSON and validate in staging.

### 16.1. Recommended Order for Snapshot Table Joins

```mermaid
flowchart LR
  A["Queries A/B<br/>raw frames"] --> B["Normalize types,<br/>aliases, labels"]
  B --> C["Reduce / Group<br/>one row per key"]
  C --> D["Join / Merge<br/>on verified key"]
  D --> E["Check nulls,<br/>duplicates, rows"]
  E --> F["Add field<br/>from calculation"]
  F --> G["Organize / Unit /<br/>Display name"]
  G --> H["Table / Stat"]
```

Not every pipeline requires every step; the goal is that **every step has an explainable reason**.

### 16.2. Recommended Order for Time Series Joins

```mermaid
flowchart LR
  A["Range Queries"] --> B["Normalize Time,<br/>step, and labels"]
  B --> C["Define join level:<br/>Time / service / region"]
  C --> D["Join/Prepare time series<br/>or compute in PromQL"]
  D --> E["Check gaps,<br/>nulls, and time alignment"]
  E --> F["Calculate only if data<br/>truly matches"]
  F --> G["Time series / Table"]
```

Note that the time axis may be constructed by the data source/plugin; never force series onto the same row index when steps or timestamps differ.

---

## 17. Data Frame Schema Is a Contract, Not Decoration

A join can silently “stop working” after a small query tweak:

- `service` alias changed to `app`.
- `instance` label dropped by `sum by(service)`.
- `request_rate` renamed back to `Value`.
- `Time` changed from timestamp to String.
- Query A switched from Instant to Range.
- Variable `region=All` causes series count to spike.
- SQL returns two rows/service because a new `environment` appeared.

### 17.1. Why Aliases Matter

A matcher or Join by field selects `service`; if a transformation renames it to `Service` before the join step, the config may fail to match.

To reduce risk:

1. In queries, use **stable technical names**: `service`, `region`, `request_rate`, `error_rate`.
2. Keep keys intact until joining finishes.
3. Apply friendly **Display names** only after joining.
4. Re-check schema whenever queries or aliases change.
5. During provisioning, review diffs on `transformations` and `fieldConfig`.

### 17.2. Identical Names Do Not Guarantee Identical Units

`Value` in Query A might be **requests/s**, while in Query B it is **bytes**. If Merge/Join yields a shared `Value` field or unclear suffixes, fix the query/transforms so each quantity has a distinct name.

Each numeric field should have:

- Name and unit.
- Metric definition.
- Calculation window.
- Labels/key.
- Missing-data policy.
- Data freshness.

That is the necessary input for a trustworthy join.

---

## 18. Null, No Data, and Missing Data After Joining

### 18.1. Null Is Not 0

After an Outer join:

| service | request_rate | error_rate |
| --- | ---: | ---: |
| checkout-api | 84.7 | 0.4 |
| payment-api | 32.4 | null |

Do not automatically apply `error_rate=null → 0` just to compute `0%`. Error_rate may be missing because:

- 5xx metric was never initialized.
- Wrong selector/label.
- Scrape has no sample yet.
- Query B failed or timestamps misaligned.
- Service never emitted that error class.
- Join key did not match.

Know the reason before establishing a 0/missing policy.

### 18.2. Rows Dropped by Inner Join Do Not Mean Entities Vanished

If a service lacks results from Query B, Inner join drops it from the table even though A has full data. The dashboard should describe **“Services with both metrics present”** if Inner join is intentional.

If the dashboard is meant to catch services disappearing from monitoring, use an **inventory-driven coverage check**. An Inner join is rarely appropriate as proof of completeness.

### 18.3. No Data When One Source Errors

A data source can return 403, timeout, or query errors. Never let an Outer join with data from another source give the impression that both sources are healthy.

- Check individual query errors in the inspector.
- Surface source data status.
- Never turn error-induced nulls into 0.
- Alerting needs dedicated rules and No Data behavior, independent of a transformed Table.

### 18.4. Staleness

Joining a metric **fresh at 10:05** with an inventory table updated yesterday can be fine, whereas joining an `error_rate` **last seen at 09:00** with a `request_rate` at 10:05 to compute a current error ratio is wrong. Check timestamps and freshness before calculating.

---

## 19. Detecting Join Errors with Verification Metrics

A reliable join should have minimum sanity checks.

### 19.1. Row Counts

Suppose:

- A: 3 services, one row per service.
- B: 2 services, one row per service.
- Inner join on service: expect **2 rows**.
- Full/Outer tabular keeping keys from both sides: expect **3 rows** in this example.

If the result has 6 or 9 rows, suspect **duplicate keys/cardinality**. If zero rows remain, check field types, aliases, labels, and time alignment.

**These are conceptual expectations for the respective join operations**; for specific transformations, inspect actual output to see how the selected mechanism behaves.

### 19.2. Totals

If table A has `request_rate = 80 + 30 = 110 req/s`, after joining into a one-row-per-service Table, total `request_rate` **must not increase** simply because an `error_rate` column was added. If it turns into 220 or 330, rows may have multiplied on a non-unique key.

### 19.3. Known Pairs

Build a small test dataset:

| service | A | B |
| --- | ---: | ---: |
| alpha | 10 | 100 |
| beta | 20 | 200 |

Reverse Query B's order so beta precedes alpha. After a proper join, alpha must still pair with 100 and beta with 200. Otherwise, you joined by position.

### 19.4. Missing Pairs

Add service gamma only in A. Observe:

- Inner join: gamma absent by design.
- Appropriate Outer: gamma has A and null B.
- Concatenate: must inspect, as it **does not guarantee row-alignment semantics**.

### 19.5. Duplicates

Add two alpha rows in B. The output must be inspected and explained; until resolved, the table cannot be used for sums or ratios.

---

## 20. Query Inspector and Inspect Data: Locating the Faulty Layer

Use this diagnostic chain whenever join output misses expectations.

### Step 1 — Capture Context

Record dashboard/panel, data source UID, query refId A/B, `environment/service/region`, time range, timezone, step/interval, and active transformations.

### Step 2 — Verify Each Query

In Query inspector/Explore:

- Which fields and how many rows/series does Query A return?
- Which fields and how many rows/series does Query B return?
- What type is the join key field?
- Do labels/timestamps match?
- Did the query error, or succeed with empty results?
- What are the values and units of each field?

### Step 3 — Inspect Data Frames Before Joining

Depending on UI, Inspect Data may already show transformed data; if raw/after-transformation toggles exist, compare both. Or temporarily disable relevant transformations to view source frames.

**Never call a post-merge Table a raw Prometheus response.** Know which layer you are viewing.

### Step 4 — Test Only the Join Step

Temporarily remove Add field from calculation/Sort/Organize to leave only Join/Merge. Compare:

- Row count.
- Unique keys.
- Missing rows.
- Duplicated/renamed fields.
- Timestamp alignment.

### Step 5 — Restore Steps One by One

Re-add calculation, filter, sort, and field overrides step by step. If a field disappears, identify the exact transformation that dropped it.

### Step 6 — Independent Cross-Check

Run an equivalent query at the source or use SQL/PromQL to compute a control number. Never judge calculation correctness from a screenshot alone.

### Step 7 — Save Evidence

In the incident ticket or dashboard review, record **source queries, keys, join type, cardinality, row counts, time range, and null policy**. Never just write “fixed transformation.”

---

## 21. Case Study: Dashboard Blames 5xx Errors on the Wrong Service

### Context

A production dashboard has a Table:

| service | request_rate | error_rate | error_ratio |
| --- | ---: | ---: | ---: |
| checkout-api | 84.7 | 2.2 | 2.6% |
| payment-api | 32.4 | 0.4 | 1.2% |

Yet Explore shows:

- checkout-api error_rate = **0.4 req/s**.
- payment-api error_rate = **2.2 req/s**.

The Table **misaligned rows because Query B's sort order differed from Query A's**. The numbers remained plausible, making it hard to spot via colors and thresholds alone.

### 21.1. Investigation

1. Open Query inspector for A and B; compare raw pairs.
2. Confirm Query A has 2 rows and B has 2 rows, but **service order is reversed**.
3. Check transformations: Concatenate fields was used instead of joining by service, or the key field was dropped before joining.
4. Remove positional concatenation and choose **Join by field = service** or a proper backend join.
5. Verify uniqueness of each query: one row/service.
6. Only after a valid join, compute `errors/requests`.
7. Cross-check the ratio against PromQL with matching labels and time range.

### 21.2. Expected Table After Fix

| service | request_rate | error_rate | error_ratio |
| --- | ---: | ---: | ---: |
| checkout-api | 84.7 | 0.4 | ≈0.47% |
| payment-api | 32.4 | 2.2 | ≈6.79% |

Clearly, the priority service to investigate shifted from checkout to payments. A join bug can lead to **misrouting an incident to the wrong team**.

### 21.3. Additional Checks

- Side B only emits error metrics when errors occur; handle null/missing separately.
- If multiple regions exist, include region in the key or aggregate to the same level.
- Verify exact time windows.
- Use a data link to Loki logs filtered by the **row's service** and time range.
- From a log with a trace ID, open Tempo to inspect the failing request's path.
- Do not declare “root cause” solely from the corrected table; the table only points where to investigate.

---

## 22. Case Study: A Service Vanishes Due to Inner Join

### Context

A SQL inventory table lists three services: checkout-api, payment-api, catalog-api. Prometheus currently returns metrics only for the first two. The designer selected **Inner join** to add an error ratio column to the inventory.

### Observation

The post-join Table shows only checkout-api and payment-api. On-call engineers mistakenly assume catalog-api **is no longer deployed**.

### Reality Could Be

- Catalog-api is still in inventory but lost scrapes.
- Prometheus query filtered the wrong environment.
- New service has not emitted error metrics.
- Query covers a time range without samples.
- One backend has an update delay.

### Remediation

1. Confirm inventory is an authoritative source for expected services.
2. Do not use Inner join if the table is responsible for reporting missing telemetry.
3. Consider an appropriate Outer join and inspect unmatched rows.
4. If exact “preserve all inventory” semantics are required, use a backend LEFT JOIN or a separate completeness monitor.
5. Show `metric_status: present/missing` or meaningful nulls, **never force to 0% errors**.
6. Provide investigation links to `up`, scraper health, and labels if available.
7. Test with a new service and a service deliberately returning no series.

### Lesson

**Join mode is an operational choice.** Inner join makes sense when comparing services that have both measurements, yet is usually wrong for **counting expected services or detecting lost observability**.

---

## 23. Case Study: Joining on Time Produces an Empty Error Ratio

### Context

Query A returns request rate every minute at `10:00,10:01,10:02`. Query B returns error rate at `10:00:30,10:01:30,10:02:30`.

The user applies Join by field on `Time`, Inner mode, then computes `error_rate/request_rate`. The output has zero rows or only a few accidental matches.

### Diagnosis

1. Inspect raw timestamps from both sources in Inspect Data.
2. Confirm Time type (UTC instant), not String.
3. Check Query options: step, min interval, instant/range.
4. Inspect `rate` windows and how evaluation timestamps are aligned.
5. Do not use arbitrary `nearest row` tricks to treat points 30 seconds apart as the same instant.
6. If both A and B come from Prometheus and measure the same HTTP requests, consider **computing the ratio in PromQL** for consistent vector labels and steps.
7. If coming from two separate sources, define a justified bucket/resample policy before joining.

### Improvement

- Compute at the backend with matching time windows, or display two separate series.
- For properly bucketed data, join on timestamps/bucket keys following the same convention.
- Keep nulls when samples are missing; do not fill with 0 just to make the chart solid.
- Document alignment conditions in the panel description/runbook.

---

## 24. Guided Hands-On Exercises

### Exercise A — Merging Tables by Service

**Setup** two queries returning table A: `service,request_rate` and B: `service,error_rate`, each with one row/service.

**Tasks:**

1. Note row order on each side.
2. Deliberately reverse B's row order.
3. Apply **Merge series/tables** and observe the result.
4. Apply **Join by field = service** and compare.
5. Add a service present only in A; compare Inner/Outer as supported.
6. Record row counts and null values after each step.

**Passing criterion:** Do not join by position, and explain why a service missing on one side does not automatically have `error_rate` 0.

### Exercise B — Labels and Multiple Prometheus Series

**Setup** request/error rate queries by `service` or `region`.

**Tasks:**

1. Observe labels on each frame in Inspect.
2. Use Instant/Reduce queries to create a snapshot if aiming for one row/service.
3. Test **Join by labels** when supported by structure/version.
4. Change one query from `sum by(service)` to `sum by(service,region)`.
5. Explain why the two sides are no longer at the same level.
6. Fix by aggregating both sides to the same labels before joining.

**Passing criterion:** Join key reflects semantics, not merely field names.

### Exercise C — Time Join with Gaps

**Setup** two time series with timestamps offset by 30 seconds.

**Tasks:**

1. Try Inner join on Time.
2. Observe remaining row count.
3. Try an appropriate Outer mode and record null counts.
4. Do not use fill zero.
5. Propose a time-alignment policy or split into separate panels.

**Passing criterion:** Do not collapse nearby timestamps into the same observation without a convention.

### Exercise D — SQL Composite Keys

**Setup** two metric tables with `(bucket_start,service,region)`.

**Tasks:**

1. Run JOIN on `service` alone and observe duplication.
2. Run JOIN on all three keys.
3. Count rows and total requests before/after.
4. Test a missing errors row.
5. Explain the difference between null and 0 in the result.

**Passing criterion:** Totals do not inflate due to duplicates or incomplete keys.

### Exercise E — Logs to Traces via Data Link

**Setup** a Loki logs Table with fields `service`, `trace_id`, and `message`.

**Tasks:**

1. Verify raw logs contain a trace ID.
2. Keep `trace_id` as String.
3. Create a Data link to Tempo from the row.
4. Inspect a log request that has multiple spans.
5. Explain why joining logs with every span by trace ID can multiply rows.
6. Check time range, tenant/permissions, and missing traces.

**Passing criterion:** Choose the appropriate linking mechanism rather than forcing tracing data into a join table at the wrong granularity.

---

## 25. Data Mixing Troubleshooting Table

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Error rate attached to wrong service | Concatenate/positional merge instead of key | Join on `service` and verify pairs |
| Total requests jump after join | Duplicate key or N:M | Aggregate to one row/key, check cardinality |
| Service vanishes from Table | Inner join drops unmatched key | Use Outer/LEFT if inventory retention is needed |
| Many nulls after Join by Time | Timestamps differ in step/offset | Normalize time/step; do not blindly fill zero |
| Merge produces unexpected rows | Shared fields are not a real key | Use explicit aliases/keys; inspect shared fields |
| Join by labels does not match | Query labels at different levels or stripped by aggregation | Normalize labels and grain |
| Query A has 1 row/service, B has many | `status`/`region` labels unaggregated | Aggregate B to the same level before joining |
| `Value` column is ambiguous | Both queries share the same field name | Alias `request_rate`, `error_rate` |
| Join key is String in A, Number in B | Incompatible types | Normalize safely without corrupting IDs |
| Post-transformation Table lacks `trace_id` | Filter/Organize fields dropped it | Inspect transform output; preserve required identities |
| 0% ratio even though B lacks data | Null forced to 0 or fallback | Check missing policy / telemetry completeness |
| Time series has no points | Inner join finds no matching timestamps | Inspect raw times; change alignment strategy |
| Data source 403, Table shows only other source's columns | Permission/query error on one side | Fix permissions per policy; do not treat null as zero |
| SQL join has duplicates | Multiple rows/key in database | Unique constraint/aggregate; check totals |
| Log count treated as requests | Wrong unit/counted entity | Keep log lines and HTTP requests distinct |
| Trace join multiplies log events | One trace has many spans | Data link or trace aggregation at proper grain |
| Changing variable misjoins table | A/B use different filter scopes | Align environment/service/region/time |
| Panel adds query with wrong results | Old RefId, schema, transformations | Audit pipeline before cloning to prod |
| Null field displayed as “Healthy” | Bad No value / Value mapping | Change display text; separate null/missing |
| Dashboard loads too slowly | Fetching many series/rows and joining in Grafana | Filter/aggregate at source; limit cardinality |

---

## 26. Self-Check Exercises

### Question 1 — Right Key

Query A returns `service,request_rate` ordered checkout then payment. Query B returns `service,error_rate` ordered payment then checkout.

**Ask:** Can you Concatenate and trust rows match automatically? Which tool is better?

### Question 2 — Inner and Outer

A has services `alpha,beta,gamma`. B has only `alpha,beta`.

**Ask:** How many keys will Inner join on service yield? If detecting gamma's missing metric is needed, what should you do?

### Question 3 — N:M

A has two rows for checkout-api by `pod`; B has three rows for checkout-api by `status`.

**Ask:** How many pairs might a join on service produce? What happens to `SUM(request_rate)`?

### Question 4 — Multiple Keys

Two tables contain `service` and `region`, with the same service appearing in two regions.

**Ask:** Is the `service` key enough? What is a reliable way to handle it?

### Question 5 — Merge

Queries A and B share `service`, but both also have a `Value` field representing two different quantities.

**Ask:** Why does a shared field name pose a risk? How should it be fixed?

### Question 6 — Join by Labels

A has labels `service,region` while B has only `service` because of `sum by(service)`.

**Ask:** Can B be joined with each region of A and interpreted as that region's error rate?

### Question 7 — Time Mismatch

A has timestamp `10:00:00`, B has `10:00:30`.

**Ask:** Will Inner join on Time reliably match them? Should 0 be auto-filled to compute ratios?

### Question 8 — Error Ratio

After joining, checkout-api has `request_rate=80` and `error_rate=0.4`.

**Ask:** What are the corresponding fractional error ratio and percentage?

### Question 9 — Zero Denominator

Payment-api has `request_rate=0`, `error_rate=null`.

**Ask:** Can you report 0% HTTP errors? Which cases must be distinguished?

### Question 10 — PromQL

When dividing two metrics in PromQL, side A retains the `status` label while side B has only `service`.

**Ask:** What must be done for vector matching at the right grain?

### Question 11 — Inventory

SQL inventory contains catalog-api, yet Prometheus has no series for catalog-api in the past 5 minutes.

**Ask:** Is Inner join appropriate when the dashboard must detect lost telemetry?

### Question 12 — Log Counting

Loki returns `count_over_time(... |= "timeout" [5m])=20` and Prometheus returns 100 HTTP requests in the window.

**Ask:** Can you compute “20% timeout requests” by dividing 20/100?

### Question 13 — Tracing

A log row contains a `trace_id` pointing to a trace with five spans.

**Ask:** What is the risk of joining the log on `trace_id` with all spans? When is a Data link better?

### Question 14 — Long vs. Wide

A table has `Time,service,request_rate` with multiple rows sharing the same Time.

**Ask:** Is Join by field always required to plot a Time series by service?

### Question 15 — Field Name

A SQL query changes the `service` alias to `app`, while the Join by field transformation still selects `service`.

**Ask:** How do you diagnose this?

### Question 16 — Timezone Changes

SQL returns local UTC+07 timestamps without timezone metadata, while Prometheus returns UTC.

**Ask:** Why does joining by Time easily break? What is the right fix?

### Question 17 — No Data

Query B returns 403 while Query A returns data.

**Ask:** If the final table still shows column A, can you conclude B has no events/metrics?

### Question 18 — Row-Order Reversal Test

You test a join by reversing row order in one query and the final table remains correct.

**Ask:** Why is this test valuable yet insufficient?

### Question 19 — Provisioning

A dashboard imported from another environment has Query C returning an extra `environment` field while Queries A/B lack it.

**Ask:** What must be verified before running Merge in production?

### Question 20 — Calculation

A dashboard computes `p95_latency_seconds + error_rate` and sets Unit to milliseconds.

**Ask:** What is the semantic error?

---

## 27. Reference Answers

1. **No.** Row order is not a key. Use **Join by field = service** or Merge with verified common fields, and validate the output.
2. Inner join has **two keys: alpha, beta**. To spot gamma missing a metric, use an inventory-driven Outer/LEFT strategy or completeness panel; distinguish null from 0.
3. It can generate **2 × 3 = 6 pairs** in an N:M model. SUM requests post-join can be tripled; aggregate to the same grain first.
4. **Insufficient.** The key is usually **`(service,region)`**, or aggregate both sides to one row/service. In SQL, join on both fields.
5. `Value` is an accidental name collision for different semantics. Set explicit aliases `request_rate` and `error_rate`; confirm shared fields used for merging are genuine keys.
6. **No.** B may be a service-wide rate. To get per-region rates, query B at the same grain/labels or aggregate A up to service.
7. Inner Time join produces no pairs if timestamps differ. **Do not** fill zero without justification; align time/step by policy or keep two separate series.
8. `0.4 / 80 = 0.005`, equivalent to **0.5%**.
9. **No.** A 0 denominator makes the ratio undefined; null errors may also indicate a missing metric. Check traffic, source coverage, and display policy.
10. Aggregate/preserve labels at the same grain—e.g., **`sum by(service)`** on both sides—then check missing/zero; never force mismatched label joins.
11. **Not recommended.** Inner join drops catalog-api. Use Outer/LEFT or an inventory-driven completeness panel and inspect scrapes/labels.
12. **Cannot infer directly.** 20 log lines do not necessarily mean 20 requests; logs may have multiple lines/request, sampling, drops, or different filters.
13. One log can become five rows, skewing counts/sums. A Data link opening the specific trace is usually clearer when investigating an individual trace.
14. **Not necessarily.** You can use Time series/label preparation or an appropriate query/visualization; Join by field does not establish series identity by itself.
15. Check Inspector Data and the transform editor, confirm the final field name, fix the alias/matcher per contract, and test a service with data.
16. Two timestamps correspond to the same instant only when timezones are explicit. Normalize to UTC/timezone at the source/query first; never join local-time strings against UTC by guesswork.
17. **No.** 403 is an access error. Resolve permissions/tenant/query status; never interpret it as 0 or valid No data.
18. It catches positional row-index joins. However, you still need to test duplicate keys, missing values, timezones, types, multi-select, and N:M.
19. Inspect shared schema, real keys, whether `environment` belongs to the grain, row counts, nulls, and Merge behavior before deploying; do not let a new field cause mis-merges.
20. **Nonsensical.** p95 is duration in seconds and error_rate is requests/s; adding them has no meaningful physical unit. Unit milliseconds does not cure an invalid formula; display separately or choose a well-defined formula.

---

## 28. Pre-Save Checklist for Multi-Table or Multi-Series Panels

- [ ] Defined **what entity and time interval** each row/series represents.
- [ ] Identified the **real join key**, not merely matching field names.
- [ ] Verified whether the key is **unique** or has a 1:1, 1:N, N:1, or N:M relationship.
- [ ] Never joined by row index/returned order without a data contract guaranteeing it.
- [ ] Clear decision on when to use Merge, Join by field, Join by labels, or Concatenate fields.
- [ ] When needing to **append rows** rather than join columns, chose an appropriate method such as backend UNION.
- [ ] When multi-key joins are needed, used SQL/reliable composite keys or adjusted aggregation level.
- [ ] Queries A/B/C share the **same environment, service, region, and time range scope** when compared.
- [ ] Distinguished Instant/Range, time step, window, and timestamp freshness.
- [ ] Time fields have valid types, timezones, and epoch units.
- [ ] Numeric fields have proper types and units without confusing bytes/bits or seconds/ms.
- [ ] Prometheus labels share the same **grain** before Join by labels.
- [ ] SQL field names/aliases and post-transformation schemas still match.
- [ ] Verified row/series counts before and after joining.
- [ ] Tested **reversing row order** in one query to catch position-based misjoins.
- [ ] Tested **missing keys, duplicate keys, and null values**.
- [ ] Did not convert null from missing sources to 0 without justification.
- [ ] Did not use Inner join for a completeness dashboard without stating its limits.
- [ ] Every post-join calculation uses valid measurements, denominators, and units.
- [ ] Did not add metrics with different units or take the Mean of enum status codes.
- [ ] When logs and metrics appear in the same Table, distinguished log events from HTTP requests.
- [ ] Trace IDs remain Strings, untouched by N:M joins or Convert Number.
- [ ] Included data links to Loki/Tempo when drill-down is clearer than direct joining.
- [ ] Checked Query inspector, Explore, and Inspect Data before/after transformations.
- [ ] Tested performance with many series, multi-select, and All variables.
- [ ] Data source/tenant permissions verified independently; transformations do not replace security.
- [ ] Provisioning JSON/transformations are version-controlled and tested in staging on schema changes.
- [ ] Panel title, description, and Unit **accurately** reflect post-join data.

---

## 29. Summary and References

Mixing multiple tables or series in Grafana is a **data-modeling problem first, and a transformation choice second**. Differences between tools carry operational weight:

- **Merge series/tables:** Combines data on shared fields; verify those fields truly identify the same record.
- **Join by field:** Joins on an explicit key field; Inner/Outer controls whether unmatched rows are kept or dropped.
- **Join by labels:** Useful when series identity resides in labels; requires matching grain and corresponding labels.
- **Concatenate fields:** Places fields from frames side by side; does not validate positional row correspondence.
- **Reduce/Prepare time series/Labels to fields:** Prepares data shape and granularity; not arbitrary substitutes for joins.
- **Add field from calculation:** Meaningful only after fields are properly aligned by key, time, and unit.

For metrics, consider computing in PromQL or SQL when a single query holds sufficient context. For logs and traces, do not force numerous events/spans into a joined table when **drill-down via data links** suffices. When a final table looks fine yet numbers look suspicious, walk back through **Query inspector → data frames → join key → cardinality → null/time alignment → calculation** to locate the faulty layer.

Official documentation for version-specific reference and related tools:

- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Join by field](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#join-by-field)
- [Grafana — Merge series/tables](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#merge-series-tables)
- [Grafana — Join by labels](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#join-by-labels)
- [Grafana — Concatenate fields](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#concatenate-fields)
- [Grafana — Data frames](https://grafana.com/developers/plugin-tools/key-concepts/data-frames)
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Prometheus — Operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [PostgreSQL — Table expressions and joins](https://www.postgresql.org/docs/current/queries-table-expressions.html)
