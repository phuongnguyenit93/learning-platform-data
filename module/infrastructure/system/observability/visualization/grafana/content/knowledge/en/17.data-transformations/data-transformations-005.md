# Selecting, Reordering, Hiding, and Renaming Fields

An on-call Grafana table displays columns `Time`, `service`, `environment`, `requests_per_second`, `http_5xx_ratio`, `trace_id`, and `debug_payload`. During an incident, responders want to immediately read **which service has the highest error rate**, preserve the ability to open a trace from any row, and avoid clutter from unnecessary technical columns.

The task seems simple: pick the needed fields, reorder, hide, and rename them. Yet applying the wrong transformation can cause dashboard authors to:

- Hide or drop the `Time` column before plotting a **Time series**.
- Reorder **rows** instead of **columns** (or vice versa).
- Remove `trace_id` that a **Tempo data link** relies on.
- Write a broad regex that accidentally captures fields added later.
- Rename a field without updating **field overrides** targeting the old name.
- Retain plausible-looking numbers belonging to **another service or environment**.

This lesson belongs to the **Data Transformations** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. In this module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources, using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze system incidents.

**Lesson objective:** operate accurately on **fields (columns)** of a data frame after querying, without sacrificing data semantics or traceability merely to make a table look compact.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **field**, **row**, **series**, **data frame**, **label**, and **display name**.
2. Use **Filter fields by name** to select fields to retain via manual lists, regex, or dashboard variables where supported.
3. Use **Organize fields by name** to **reorder columns, hide/show columns, and rename fields** under compatible input conditions.
4. Distinguish **column order** from **row order**: use **Sort by** to order rows by field value.
5. Use **Rename by regex** for consistent renaming, testing for collisions, regex bugs, and broken override matchers.
6. Understand the impact of transformation order, especially with **Labels to fields, Join by field, Reduce, and Organize**.
7. Preserve **units, thresholds, value mappings, data links, and identity keys** when renaming or hiding fields.
8. Verify differences among **hiding in UI only**, **removing a field from panel data**, and **not querying a field from the backend**.
9. Validate via **Explore, Query inspector, Inspect → Data**, Save/reload, and provisioning.

## 2. What Is a Data Field in Grafana?

Grafana receives query results as one or more **data frames**. Each frame contains **fields** with names, types, and value arrays; fields can carry **labels, metadata, and unit/config**.

Example tabular data frame:

| Time | service | environment | rps | error_ratio_pct | trace_id |
|---|---|---|---:|---:|---|
| 10:00 | checkout | production | 120 | 2.0 | abcd01 |
| 10:00 | payment | production | 80 | 0.5 | efgh02 |
| 10:01 | checkout | production | 130 | 3.0 | abcd03 |

**Fields** are the columns `Time`, `service`, `environment`, `rps`, `error_ratio_pct`, and `trace_id`. **Rows** are records for a point in time or entity.

A Prometheus Time series query can have a different data shape:

```text
Frame/series A
  Field: Time
  Field: Value, labels={service="checkout"}

Frame/series B
  Field: Time
  Field: Value, labels={service="payment"}
```

Here you see multiple series sharing the field name `Value` while differing in **labels**. Filtering by name `Value` will not isolate checkout alone. Inspect the final data frame, then choose the appropriate reshaping/identification method.

### 2.1. Field Types and Data Semantics

| Field | Common Type | Semantics | Risk When Selecting/Hiding/Renaming |
|---|---|---|---|
| `Time` | time | Observation timestamp | Dropping it prevents Time series from rendering |
| `service` | string/label | Service name | Dropping it makes services indistinguishable |
| `rps` | number | Requests/second | Renaming to `Requests` misleads readers into thinking it is a total count |
| `error_ratio_pct` | number | Error rate on 0–100 scale | Applying Unit Percent (0–1) creates a 100× error |
| `latency_seconds` | number | Duration in seconds | Renaming to `latency_ms` does not convert values to ms |
| `status` | string/number | HTTP code or health state | Mappings must match type and semantics |
| `trace_id` | string | Trace identifier | Must not be cast to number or dropped when needed by links |
| `debug_payload` | string | Potentially sensitive technical field | Hiding in panel **does not** replace backend authorization |

### 2.2. Questions Before Acting

Before selecting which fields to display, determine:

- **What decision must the on-call engineer make?** Service overview, error ranking, specific log lookup, or opening a trace?
- **What does each row represent?** A service at a timestamp, a pod, a log line, or a single call?
- **Which identity keys must remain?** `Time`, `service`, `cluster`, `tenant`, `trace_id`.
- **Which quantities carry units?** requests/s, log lines/5m, seconds, bytes, percentage.
- **Which fields are used by links/overrides?** Are there fields hidden from viewers that must still stay in the pipeline?
- **What is the final panel type?** Table, Time series, Stat, Logs, Trace, or State timeline?

There is no "one-size-fits-all default column set." A technical field may look redundant on an overview table yet be essential for drill-down.

## 3. Four Distinct Operations — Do Not Mix Them Up

| Requirement | Typically Suitable Transformation | Primary Change |
|---|---|---|
| Only **keep** a subset of query fields | **Filter fields by name** | Selects fields passed to the next step |
| **Reorder columns**, hide/show, manually rename | **Organize fields by name** | Organizes fields in a compatible dataset |
| Rename many fields by rule | **Rename by regex** | Replaces part or all of matching field names |
| **Sort rows** by field values | **Sort by** | Changes record order based on the chosen field |

In addition:

- **Filter data by values** filters **rows** by condition (e.g., `error_ratio_pct > 2`), not the column list.
- **Filter data by query refId** filters **results of queries A/B**, not columns by name.
- **Field override** controls units, colors, thresholds, display names, or visibility in a specific visualization; it is not equivalent to a data-frame-modifying transformation.
- **Query-side projection** such as SQL `SELECT service, rps` or PromQL aggregation drops data directly in the backend, outside Grafana's transformation stage.

### 3.1. Illustration with an Input Table

```text
Input:
Time   service   rps   error_pct   trace_id
10:00  checkout  120   2.0         id-1
10:00  payment    80   0.5         id-2
10:01  checkout  130   3.0         id-3

A. Filter fields by name:
   service | rps | error_pct
   (trace_id and Time are no longer in downstream data)

B. Organize fields by name:
   service | error_pct | rps | trace_id | Time
   (changes column positions; can hide unwanted columns)

C. Rename by regex:
   error_pct -> "HTTP 5xx (%)"
   (field values remain unchanged)

D. Sort by error_pct descending:
   10:01 checkout 3.0
   10:00 checkout 2.0
   10:00 payment  0.5
   (row order changes; column order does not necessarily change)
```

**Key check:** Sort by changes **row order** inside each frame based on a field, whereas Organize fields arranges **column/field order**. Even though UI elements may both use ordering terms, their targets differ.

## 4. Filter Fields by Name — Selecting Only Fields to Keep

Grafana supports Filter fields by name by **field name**, offering methods such as **regex**, **manual selection**, and **dashboard variable** depending on your version.

### 4.1. Selecting Fields from a List

Suppose a Table currently has:

| Time | service | rps | error_pct | latency_p95_seconds | trace_id | internal_debug |
|---|---|---:|---:|---:|---|---|
| 10:00 | checkout | 120 | 2.0 | 0.35 | abcd01 | ... |

If the panel is for high-level error monitoring, you might select only:

```text
Time
service
rps
error_pct
latency_p95_seconds
```

Unselected fields will **no longer pass downstream as output columns of this transformation**. That simplifies the table, yet can break a data link relying on `trace_id`.

**Principle:** drop fields only after verifying no downstream pipeline step still depends on them.

### 4.2. Selecting by Regex

If field names follow a convention:

```text
checkout_rps
checkout_error_pct
payment_rps
payment_error_pct
checkout_trace_id
```

A regex to retain error-rate metrics:

```regex
^.+_error_pct$
```

This matches `checkout_error_pct` and `payment_error_pct`, while excluding `checkout_rps` and `checkout_trace_id`.

A regex keeping both RPS and error ratio:

```regex
^.+_(rps|error_pct)$
```

When using regex in transformations:

1. Check field names **exactly as they enter the transformation**.
2. Use `^` and `$` when matching full names.
3. Test at least one field that **must match** and one field that **must not match**.
4. Check whether the regex accidentally drops `Time`, `service`, or join keys.
5. If combining manual selection with regex, note that **fields matching the regex are still included** per current documentation, even when manually unchecked. Verify actual output.

Regex has no knowledge of **semantics**. A misnamed field `logs_rps` will be selected even if it measures log lines/s rather than requests/s.

### 4.3. Using a Dashboard Variable to Select Fields

In supported versions, **From variable** in Filter fields by name reads field names from a dashboard variable, allowing viewers to toggle displayed fields.

For example, a variable `visible_metrics` with values:

```text
checkout_rps
checkout_error_pct
checkout_latency_seconds
```

When viewers pick two values, Filter fields keeps those two fields (plus required key fields if configured accordingly).

Conditions to verify:

- The variable holds **actual field names**, not localized display labels.
- Do field names change when switching service/cluster/environment?
- Does the variable support Multi-value/All, and does Grafana's interpolation work with the transformation?
- If a field disappears because the source lacks data, does the panel show a clear state?
- Are **Time/key** fields preserved so the panel remains valid?
- Users cannot use variables to bypass data source permissions; backend authorization must still hold.

### 4.4. Filter Fields Is Not Filter Data by Values

Two frequently confused transformations:

**Filter fields by name:** picks columns `service`, `rps`, `error_pct`; rows still appear as long as selected fields remain.

**Filter data by values:** applies condition `error_pct ≥ 2`; rows with `0.5` are dropped, while column structure stays intact.

| Requirement | Choice |
|---|---|
| Stop table from showing `internal_debug` | Filter fields or Organize hide, depending on intent |
| View only services with error ratio ≥2% | Filter data by values |
| Keep all services but put high error ratios at the top | Sort by, descending |
| Keep only Query A results, not Query B | Filter data by query refId, where compatible |
| Prevent backend from returning sensitive fields | Edit query/permissions; do not rely on transforms |

**Do not title a table "All services" if rows below a threshold are filtered out.** Fewer rows in a table does not mean the system runs fewer services.

## 5. Organize Fields by Name — Reorder, Hide/Show, and Rename in One Step

According to Grafana documentation, **Organize fields by name** lets you **reorder, hide/show, and rename** fields from **a single query** in a panel. In multi-query scenarios, unify the data shape first or use another transformation; do not assume Organize operates arbitrarily across independent query results.

### 5.1. When to Choose Organize Fields

- A Table from SQL or Prometheus Instant already has **a single data frame** with multiple columns.
- You want columns ordered by reading flow: identity → error severity → latency → throughput.
- Technical columns should be hidden from the main view.
- A few individual fields need renaming without a pattern-wide regex.
- After Join or Labels to fields, the final output is verified as suitable for organizing by name.

### 5.2. Manual Column Ordering

Suppose a query returns:

| timestamp | error_ratio_pct | rps | service | p95_latency_seconds |
|---|---:|---:|---|---:|
| 10:00 | 2.0 | 120 | checkout | 0.35 |

With Organize fields, you can arrange:

| service | HTTP 5xx (%) | p95 latency | Requests/s | Time |
|---|---:|---:|---:|---|
| checkout | 2.0 | 0.35 | 120 | 10:00 |

**Purpose-driven ordering:**

1. Target identifier (service/cluster/pod).
2. Primary decision signal (error ratio).
3. Supporting metrics (latency/throughput).
4. Timestamps and detailed fields as needed.

In **Manual** mode, the UI lets you drag-and-drop fields into order. Reordering columns **does not change row values or row order**.

### 5.3. Auto Field Ordering Mode

Grafana may also provide **Auto** mode in Organize fields, with **OFF/ASC/DESC** options to sort fields by **field name or labels**, prioritizing the chosen criterion.

This helps when field lists vary dynamically by service, such as `checkout_rps` and `payment_rps`. However:

- Auto orders columns by **name/label**, not by row error ratio or RPS magnitude.
- Adding a new service can shift column positions.
- Schema or label changes can alter Auto ordering.
- Incident triage tables usually benefit from fixed key columns; prefer Manual when business priority matters.

### 5.4. Hiding/Showing Fields via the Eye Icon

In Organize fields, you can hide fields irrelevant to the main table. Yet distinguish **hiding in the visual output** from **preventing the backend from returning data**.

Example:

| Field | Show in Main Table? | Reason |
|---|---|---|
| `service` | Yes | Identifies the service |
| `error_ratio_pct` | Yes | Primary signal |
| `latency_seconds` | Yes | Latency cross-check |
| `request_id` | Yes or hidden per link | Used to investigate individual requests |
| `trace_id` | Depends on drill-down | ID to open Tempo |
| `internal_debug` | No | No value to on-call responders |

If a data link or downstream transformation **depends on** a hidden field, verify whether that field **remains accessible under your current setup**. Do not assume Organize hide always preserves field access for data links; you may need visualization-level column hiding that retains frame data, or link construction at another stage.

### 5.5. Renaming in Organize

Example renames:

```text
error_ratio_pct       -> HTTP 5xx (%)
p95_latency_seconds   -> p95 latency
rps                   -> Requests/s
```

Renaming **does not change calculations or underlying units**. Field `p95_latency_seconds` with value `0.35` still represents **0.35 seconds**; renaming it to `350 ms` without converting the data misleads viewers.

Set Standard options units to match the actual data and pick clear display names. After renaming, re-check **field overrides targeting old names or data links referencing old names**.

### 5.6. Multi-Query Limitations

A panel has Query A for Prometheus RPS and Query B for Prometheus error ratio. Both return separate frames; Organize fields by name is not an automatic join tool.

A valid workflow:

1. Query A/B so each returns accurate values.
2. Standardize join keys and units.
3. Apply **Join by field/Join by labels** or another appropriate transformation when combining into one table.
4. Check row/field cardinality and nulls after joining.
5. **Only afterward**, use Organize fields to reorder, hide, or rename columns in the unified dataset.

If Join is wrong or duplicates values, **stop at the Join step**. Do not try to polish the table with Organize before fixing the data.

## 6. Reordering Columns Is Completely Different from Sorting Rows

A services table:

| service | rps | error_pct |
|---|---:|---:|
| checkout | 120 | 3.5 |
| payment | 70 | 0.4 |
| inventory | 100 | 1.0 |

"Sorting/ordering" has at least three distinct meanings:

1. **Reorder fields/columns:** place `error_pct` ahead of `rps`, leaving row order unchanged.
2. **Sort rows:** sort the three rows descending by `error_pct`: checkout, inventory, payment.
3. **Sort field names automatically:** sort columns alphabetically or by labels, independent of data magnitudes.

### 6.1. Sort by — Sorting Rows

The **Sort by** transformation sorts rows within each data frame by a chosen field. Select `error_pct` and **descending** order (or Reverse if the UI uses a reverse toggle):

| service | error_pct | rps |
|---|---:|---:|
| checkout | 3.5 | 120 |
| inventory | 1.0 | 100 |
| payment | 0.4 | 70 |

**This sorts rows by value**; it does not change which column sits on the left.

### 6.2. SQL ORDER BY vs. Grafana Sort By

When querying an authorized SQL source with an appropriate table, sorting can happen in the backend:

```sql
SELECT service, rps, error_ratio_pct
FROM service_health_snapshot
WHERE environment = 'production'
ORDER BY error_ratio_pct DESC;
```

This SQL only illustrates a hypothetical table. For real SQL queries, verify schema, units, and access policies.

Comparing against Grafana Sort by:

- **SQL ORDER BY** sorts results processed inside the database.
- **Grafana Sort by** sorts rows **already returned by the query**.
- If the backend query applied `LIMIT 10` **before sorting by the right criterion**, Grafana cannot recover excluded rows.
- If a query returns multiple frames, verify which frame Sort by is sorting.

For large datasets, perform appropriate sorting, filtering, and aggregation in the backend to reduce data transferred to the panel.

### 6.3. Chronological Order Differs from Ranking

Time series require meaningful, properly ordered timestamps. Sorting descending by latency instead of Time can scramble row order and break Time series or downstream window calculations.

For ranking tables, sorting by latency or error ratio is useful. For time series, **keep Time ordered and semantically consistent** before window calculations.

### 6.4. Sort by + Limit: Only the Right Order Produces Top N

Suppose a query returns 50 services and responders want the **5 services with the highest error ratio**:

```text
Query returns all 50 services
        ↓
Sort by error_pct descending
        ↓
Limit 5
        ↓
Table: Top 5 by error ratio
```

Reversing the order to Limit 5 → Sort by merely sorts **the first five arbitrary/source-ordered rows**, **with no guarantee of Top 5 across all 50 services**.

Even when ordered properly, label it **Top 5 within the query result set**, not "Top 5 org-wide," if filtered by environment/service or if a data source lacks coverage.

### 6.5. Nulls, Numeric Strings, and Ordering

String values `"9"` and `"100"` sort lexicographically differently from numbers. Use **Convert field type** when a source returns numeric strings and parsing is verified.

When nulls exist:

- Check whether your version's Sort by places nulls first or last.
- Do not replace nulls with 0 just to get a neat sort order.
- Do not interpret an "empty field" as a "healthy service."

If a dashboard serves as an investigation list, consider showing *No data* explicitly for services missing telemetry instead of dropping them.

## 7. Rename by Regex — Rule-Based Naming Without Erasing Identity

A table has multiple dynamically generated names:

```text
request_rate{service="checkout"}
request_rate{service="payment"}
request_rate{service="inventory"}
```

You want legends to show only the service name without repeated prefixes. If field names follow a strict convention, **Rename by regex** can help.

### 7.1. Example Capturing Groups with Back-References

Suppose actual input field names have the pattern:

```text
service_checkout_rps
service_payment_rps
service_inventory_rps
```

Illustrative regex:

```regex
^service_(.+)_rps$
```

Replacement:

```text
$1
```

Output names:

```text
checkout
payment
inventory
```

`^` and `$` anchor the full name. `(.+)` captures the service segment; `$1` references that capture group in Rename by regex's replacement field.

### 7.2. Do Not Over-Shorten Names When a Panel Holds Multiple Quantities

If a panel contains:

```text
service_checkout_rps
service_checkout_error_pct
```

and you rename both to `checkout`, the two fields become **indistinguishable** or collide in name.

A safer convention:

```text
service_checkout_rps        -> checkout · RPS
service_checkout_error_pct  -> checkout · 5xx %
```

Distinct names allow units, overrides, and links to target the right field.

### 7.3. Regex Does Not Alter Values

If `checkout_latency_seconds` contains `0.35`, using Rename by regex to display `checkout_latency_ms` **does not multiply by 1000**. The field still holds 0.35 seconds.

You need an explicit mathematical conversion such as:

\[
\text{latency}_{ms}=\text{latency}_{s}\times1000,
\]

before applying the ms name/unit. Alternatively, keep seconds and set an appropriate **Unit** so Grafana formats duration; never attach a mismatched unit label.

### 7.4. Testing for Name Collisions

Regex test matrix:

| Input Name | Should Rename? | Expected Result |
|---|---|---|
| `service_checkout_rps` | Yes | `checkout` |
| `service_payment_rps` | Yes | `payment` |
| `service_checkout_error_pct` | No | Unchanged |
| `service_checkout_rps_backup` | No | Unchanged |
| `Time` | No | Unchanged |
| `trace_id` | No | Unchanged |

If the regex matches an unintended field, fix the pattern **before deploying dashboard-wide**. Use actual field names seen in Inspect Data rather than guessing how Grafana formats labels and field names.

### 7.5. Rename by Regex vs. Display Name Override

**Rename by regex** is a transformation that renames fields inside the pipeline using regex rules.

**Display name** in field options/overrides sets a **presentation label** for fields matching a matcher. How names apply and which name matchers read can vary by UI/version.

Safe workflow:

1. Check post-transformation field names and labels.
2. Pick transformation rename or display name for the right purpose.
3. Verify **override by name/regex/query** matches the intended field.
4. Inspect legends, tooltips, Table headers, and data links.
5. Save/reload and test adding a new service.

## 8. Hiding, Dropping, and Not Querying Fields: Three Different Scopes

**Hiding a field** to declutter a table **does not guarantee** the field was never fetched.

| Approach | Location | Intended Effect | Not Guaranteed |
|---|---|---|---|
| **Organize fields → Hide** | Transformation/panel | Field hidden per config | Does not stop backend query from returning the field |
| **Filter fields by name** | Transformation/panel | Field absent from downstream transform output | Does not delete field from the data source |
| **Field override/column visibility** | Display layer if panel supports | Hides field in visualization | Not a backend authorization control |
| **SQL SELECT needed columns** | Backend query | Excludes unneeded columns from SELECT | Still requires permission/JOIN/metadata checks |
| **PromQL returning only needed metrics** | Backend query | Reduces transferred metrics/labels if well designed | Does not secure secret labels/metrics if backend access is too broad |
| **RBAC/tenant/query authorization** | Grafana/data source/backend | Controls who can access data | Does not automatically make layouts readable |

### 8.1. Columns Used by Data Links

A Table has `trace_id`, yet responders only want to see `service, status, duration` and click to open Tempo.

You may hide `trace_id` **if** your configured data link mechanism can still reference the row's value. Implementation depends on version and panel:

- Verify whether Organize hide keeps the field accessible at the link layer or drops it.
- Where a hide-display option exists that **retains the field for links**, test that exact behavior on your live instance.
- Test links on **at least two rows** with distinct trace IDs.
- If links receive blank/wrong IDs, change your field organization or link strategy.

**Never assume every hide method preserves field references.**

### 8.2. Sensitive Fields Must Be Handled at the Source

Suppose `debug_payload` contains a bearer token or personal data. Selecting Hide in Organize or using Filter fields in the panel **is not adequate security**: the data may already have been queried and transmitted through intermediate layers before presentation.

Minimize or strip sensitive data **at the application, collector, backend, query, and access-control layers** per organizational policy. Avoid embedding secrets, session IDs, or private payloads in dashboard JSON, data links, URLs, and logs.

## 9. Transformation Order: Selecting or Hiding Too Early

Grafana executes transformations **in order**, passing each step's output as the next step's input. This is critical whenever a Filter drops a key or a Rename changes a name referenced downstream.

### 9.1. Typical Pipeline Diagram

```mermaid
flowchart TD
    A["Explore: query right scope & units"] --> B["Data frames: field names/types/labels"]
    B --> C{"Need Join / Labels to fields / Calculation?"}
    C -->|Yes| D["Normalize and execute steps needing raw keys"]
    C -->|No| E["Select final fields"]
    D --> E
    E --> F["Rename / Organize fields"]
    F --> G["Sort rows or order columns per goal"]
    G --> H["Field options / Overrides / Data links"]
    H --> I["Table / Time series / Stat"]
    I --> J["Inspect → Data & Save/readback"]
```

This diagram is a **design guide**, not a mandatory order for every panel. For instance, to Sort by a field hidden from the final table, you may need **Sort by before dropping the field**. To Join two tables on `service`, you must **keep `service`** until Join completes.

### 9.2. Example: Sort Before Filtering Out a Field

Input:

| service | error_pct | internal_priority |
|---|---:|---:|
| checkout | 2.0 | 10 |
| payment | 4.0 | 30 |
| inventory | 3.0 | 20 |

Goal: table shows `service` and `error_pct`, sorted by **internal_priority descending**.

**Meaningful pipeline:**

```text
Query result
  ↓
Sort by internal_priority DESC
  ↓
Filter fields: service, error_pct
  ↓
Organize: service | error_pct
```

If Filter fields removes `internal_priority` **before** Sort by, the sort step lacks its key field, causing errors or failing to sort.

**Transparency:** if viewers cannot see the sort key, the title/description should state "Sorted by internal priority" so readers do not assume it is ranked by error rate.

### 9.3. Example: Rename Before Filtering with an Old Regex

Input field `checkout_5xx_pct`; Rename by regex turns it into `checkout_error_ratio_pct`.

If a later Filter fields by name still matches `^.+_5xx_pct$`, the field is dropped. Fixes:

- Move Filter before Rename if appropriate; or
- Update the Filter regex to match the **post-rename name**.

Do not "fix" it by loosening the regex to `.*`, which can pull in unrelated fields.

### 9.4. Join Before Organize When Using Multiple Queries

Suppose Query A returns:

| service | rps |
|---|---:|
| checkout | 120 |
| payment | 80 |

Query B returns:

| service | error_pct |
|---|---:|
| checkout | 2 |
| payment | 0.5 |

If both sources have a unique `service` key and shared scope, **Join by field** can yield:

| service | rps | error_pct |
|---|---:|---:|
| checkout | 120 | 2 |
| payment | 80 | 0.5 |

Then use Organize to arrange:

| Service | HTTP 5xx (%) | Requests/s |
|---|---:|---:|
| checkout | 2 | 120 |
| payment | 0.5 | 80 |

**Do not reorder, hide, or rename away `service` before Join** expecting Grafana to correlate records implicitly. If labels/fields across A and B differ in name, standardize them explicitly before Join.

### 9.5. One-to-Many Join Pitfall

If Query B returns **two pods** per service while Query A has one total RPS per service, Joining on `service` can duplicate RPS across multiple rows. Organize cannot fix this. Adjust join keys/aggregations or split panels.

For every Join:

- Compare row counts before and after.
- Check key uniqueness.
- Reconcile metric totals and units.
- Check nulls from unmatched keys/timestamps.
- Run Organize only once the data frame has valid semantics.

## 10. Prometheus Practical Problem: Per-Service RPS Table

Suppose an application exporter exposes counter `http_server_requests_total` with labels `environment` and `service`. This is an illustrative metric: verify actual names/labels in Explore.

### 10.1. Throughput Query

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production"
    }[5m]
  )
)
```

The result is **requests/second** by service over a 5-minute window, not total requests in 5 minutes.

When run as **Instant**, the query yields one number per service at the evaluation time, ideal for a current ranking Table. When run as **Range**, it yields multiple points over time; getting one row per service requires knowing which reduction is used (Last, Max, Mean, etc.).

### 10.2. Building the Ranking Table

Workflow:

1. Run the query in Explore and confirm `service` labels.
2. Create a Table panel, using Instant if you want a current snapshot.
3. With multiple series/frames, apply appropriate formatting/transformations so each service becomes **one row** or clearly labeled value.
4. Set Sort by **RPS descending**.
5. For Top N, **Limit N only after Sort**, or use query-side `topk` appropriately.
6. Use Organize/Field options to label columns **Service** and **Requests/s**.
7. Test adding a new service, multi-select variables, and *No data*.

A backend option for **Top 5** at evaluation time:

```promql
topk(
  5,
  sum by (service) (
    rate(http_server_requests_total{
      environment="production"
    }[5m])
  )
)
```

Do not interpret a multi-timestamp Range `topk()` Time series as a fixed ranking table: the top set can shift at every timestamp. For "current Top 5," use Instant appropriately and verify actual output.

### 10.3. Environment or Service Variables

If the dashboard defines `$environment` and `$service`, an expression might be:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

Valid only when variables are defined, selectors match real labels, and Multi-value/All interpolate properly as regex.

When switching `$service` from `checkout` to `payment`:

- Label-derived field names created by transformations can change.
- A hardcoded filter regex `checkout.*` can leave the panel blank.
- Manual Organize may reference field names that no longer exist.
- Overrides targeting old names may stop matching.
- A table description saying "Top checkout" becomes inaccurate.

**Test at least three states:** single service, multiple services, and *All* if enabled.

### 10.4. Should You Hide the Environment Label?

If a query returns only one fixed environment, a repeated `environment` column in the Table may be unnecessary. However, **the panel/dashboard title must state the environment explicitly** so viewers do not mistake staging for production.

If the query can return multiple environments, do not hide `environment` when service names overlap across environments.

## 11. Loki Practical Problem: From Log Fields to an Investigation Table

Loki queries **log lines** with timestamps, labels, and messages. Illustrative query:

```logql
{service_name="checkout"} | json | level="ERROR"
```

Prerequisites: the log source actually carries label `service_name` and JSON field `level`. The query returns **log events**, not automatically numeric time series. Depending on plugin/format, parsed fields may appear in data frames/Log details and require extra steps to display as a Table.

### 11.1. Example Table After Parsing

Suppose a compatible source produces a table:

| Time | service | level | message | trace_id | request_id | raw_json |
|---|---|---|---|---|---|---|
| 10:12 | checkout | ERROR | gateway timeout | trace-a | req-1 | ... |
| 10:13 | checkout | ERROR | validation error | trace-b | req-2 | ... |

Investigation table goal:

| Time | Service | Level | Message | Trace |
|---|---|---|---|---|
| 10:12 | checkout | ERROR | gateway timeout | Open trace |
| 10:13 | checkout | ERROR | validation error | Open trace |

Workflow:

1. Verify log timestamp, service, and parsed fields in Explore.
2. Retain `trace_id` if used for a Tempo data link.
3. Organize to rename and reorder columns.
4. Hide technical fields only via a method that preserves link values.
5. For newest logs first, Sort by `Time` descending in the **Table**.
6. Test links across rows, checking trace ID, tenant, and retention.

### 11.2. Counting Logs Requires a Metric Query, Not Renaming

If on-call engineers need a table of **error log counts over 5 minutes** by service:

```logql
sum by (service_name) (
  count_over_time(
    {service_name=~".+"} | json | level="ERROR" [5m]
  )
)
```

The result is **the count of matching log lines within a 5-minute window**. Renaming the field to `Error requests` **does not turn log lines into failed HTTP requests**. One request can emit multiple logs.

For logs/s rate, use LogQL `rate()` and assign matching names/units. Field selection/renaming only organizes output; it does not change counting semantics.

### 11.3. Be Careful When Hiding Message

In a logs table, `message` is often the primary evidence. Do not hide it simply because it is long; configure wrapping or controlled truncation in display options while keeping full original text accessible during investigation. Handle sensitive data at the source and via access control.

## 12. Tempo: Trace IDs, Duration Fields, and Transformation Limits

Tempo stores traces and spans; the Trace view has its own hierarchical relationships and durations, unlike a regular numeric metrics table. Column selection/hiding/renaming is mostly helpful when **the source returns a Table of trace-search results** or a compatible dataset with fields like:

| trace_id | service_name | duration_ms | root_span | error |
|---|---|---:|---|---|
| 9b08... | checkout | 420 | POST /pay | true |
| 6f20... | payment | 85 | POST /auth | false |

Actual shapes and fields vary by data source/version. Never assume every Tempo result supports **Organize fields** like an SQL Table.

### 12.1. `trace_id` Is an Identity

Do not convert `trace_id` to a number, reformat hex IDs as numbers, or truncate key characters. If you want a shorter column label, use **Display name: Trace** or a link label while preserving the **exact underlying ID**.

When building a Data link from trace ID:

- Before hiding: verify field value and format.
- After hiding/renaming: click the link to confirm it opens that exact trace.
- If the link interpolates the field name, update it to the new name or use a stable reference.
- Test with a Viewer account, matching tenant and retention.

### 12.2. Duration and Units Cannot Be Changed by Renaming

`duration_ms=420` means 420 ms. Renaming it to `duration_seconds` without dividing by 1000 yields **wrong results**. If the field is actually in seconds and merely misnamed, fix both name and unit without multiplying again.

For **sampled** traces, Sort by duration descending ranks only **received trace results**, not necessarily "the slowest traces across all of production."

### 12.3. Do Not Alter Span Relationships via Organize

A Trace view displays a parent/child tree. Selecting/hiding fields in a Table **does not** verify causal dependencies between services. To inspect service dependencies, use evidence-backed service graph/Node graph data; to inspect a single request, use Trace view.

## 13. Configuring Field Options and Overrides After Renaming

Once fields are organized, verify **units, thresholds, colors, axes, mappings, and data links**. Renaming in a transformation can cause an old override matcher to **stop matching** or **match a different field**.

### 13.1. Example of a Broken Matcher

Before Rename:

```text
Field name: checkout_error_pct
Override:
  Fields with name = checkout_error_pct
  Unit = Percent (0–100)
  Threshold = 2
```

After Rename by regex, the field becomes `checkout_5xx_ratio_pct`. If the matcher still says `checkout_error_pct`, unit and threshold no longer apply.

Check:

1. Final field name in **Inspect → Data** or the editor.
2. Matchers/regex in **Overrides**.
3. Which fields are currently matched.
4. Actual field options rendered in the panel.
5. Behavior at thresholds and after Save/reload.

### 13.2. Field Name and Display Name Are Not Always the Same

A field has:

```text
Internal field name: Value
Labels: service=checkout, status=5xx
Display name: Checkout · 5xx (%)
```

If a transformation selects by name `Value` and multiple series share that name, it cannot tell which status you want. You may need:

- Grouping/query design to emit distinct series.
- Labels to fields/Prepare time series to create distinct names/labels.
- Appropriate matchers by query/field name/regex.
- Direct inspection of selected fields.

**Do not guess field identity from legend text**; inspect both labels and data shape.

### 13.3. Units and Thresholds Depend on Raw Values

| Metric/Field | Raw Value | Interpretation | Keep Consistent |
|---|---:|---|---|
| `error_ratio` | 0.05 | 5% (0–1 scale) | Percent (0–1), threshold 0.05 |
| `error_ratio_pct` | 5 | 5% (0–100 scale) | Percent (0–100), threshold 5 |
| `latency_seconds` | 0.25 | 250 ms | Seconds/duration, threshold 0.3 s for a 300 ms cutoff |
| `rps` | 120 | 120 requests/s | Unit requests/s |
| `memory_bytes` | 1073741824 | 1 GiB | Unit bytes |
| `log_count_5m` | 40 | 40 log lines/5m | Window count, not logs/s |

Avoid confusing **Grafana's Percentage Threshold Mode** (relative to Min/Max range) with **a metric already expressing a percentage**. For a 0–100 error ratio, most cases need **Absolute threshold=2**, not Percentage mode merely because the field displays `%`.

### 13.4. Do Data Links Still Work After Hiding/Renaming?

A link from `trace_id` or `service` may reference the field name to fetch its value. If the name changes or the field is dropped from the pipeline, the URL can become empty or pull the wrong value.

Test:

- Links from two different rows generate **two distinct trace IDs** as expected.
- Environment, service, and time range travel with the link.
- No secrets or tokens are embedded in URLs.
- Viewers have permissions on the target Tempo/Loki/Prometheus source.
- Rows without a trace ID are handled gracefully without opening a stale trace.

## 14. Case Study: "Top 5 Failing Services" Table After a Refactor

**Context:** The `Checkout Operations` dashboard previously used a Table with columns:

```text
service, error_ratio_pct, rps, p95_latency_seconds
```

After a query update, the data frame adds `cluster` and new field names. A developer wants to:

- Keep only production.
- Rank by error ratio.
- Display the top five services.
- Move `service` first.
- Hide internal columns.
- Preserve data links to logs.

### 14.1. Illustrative Source Data

| service | cluster | error_ratio_pct | rps | p95_latency_seconds | log_query_ref |
|---|---|---:|---:|---:|---|
| checkout | prod-a | 4.2 | 120 | 0.48 | checkout |
| inventory | prod-a | 0.8 | 90 | 0.12 | inventory |
| payment | prod-a | 3.5 | 75 | 0.38 | payment |
| search | prod-a | 0.1 | 200 | 0.09 | search |
| notification | prod-a | 1.5 | 40 | 0.15 | notification |
| billing | prod-a | 2.8 | 65 | 0.29 | billing |

All metrics and numbers are **simulated data** for this lesson. If a service spans multiple clusters, decide whether to rank **per cluster/service** or aggregate service-wide across clusters with valid semantics first.

### 14.2. Reasonable Pipeline

1. **Query** fetches only production over the same evaluation window.
2. Verify each row is a unique **service/cluster**, with no join duplicates.
3. If `log_query_ref` is used to build a link, retain the field in a way that keeps it accessible to the link.
4. **Sort by** `error_ratio_pct` descending.
5. **Limit** 5 rows (given 6 source rows, yielding Top 5 within the chosen scope).
6. **Organize fields**: order `service, error_ratio_pct, p95_latency_seconds, rps` and hide technical fields appropriately.
7. **Rename** headers to Service, 5xx ratio (%), p95 latency, Requests/s.
8. Set **units/thresholds** and test data links.
9. Save/reload and reconcile against the source data frame.

### 14.3. Expected Table

| Service | HTTP 5xx (%) | p95 latency (s) | Requests/s |
|---|---:|---:|---:|
| checkout | 4.2 | 0.48 | 120 |
| payment | 3.5 | 0.38 | 75 |
| billing | 2.8 | 0.29 | 65 |
| notification | 1.5 | 0.15 | 40 |
| inventory | 0.8 | 0.12 | 90 |

`search` is absent from Top 5 because its error rate is only **0.1%**, not because the service does not exist. **This ranks by error ratio**, not absolute error count: 4.2% at 120 RPS carries different operational weight than 2.8% at 65 RPS. For prioritization, also display throughput and errors/second.

### 14.4. Mistakes to Avoid

- Limit 5 before Sort → can drop `billing` despite high errors.
- Filter fields drops `error_ratio_pct` before Sort → removes sort key.
- Hide `service` → loses row identity.
- Rename `p95_latency_seconds` to "p95 (ms)" without converting values → wrong unit.
- Rename `error_ratio_pct` while forgetting to update field override → missing colors/thresholds.
- Take an unweighted mean of per-pod error ratios and label it service error ratio → wrong denominator.
- Leave `log_query_ref` visible if it contains sensitive internal info → handle at source/permissions and UI.
- Skip testing as a Viewer → data links may fail to open.

## 15. Verification Workflow Using Explore and Inspect

### Step 1 — Fix the Context

Record dashboard UID, data source, `environment`, `service`, time range, timezone, and query mode. For metrics, distinguish **Instant** from **Range**.

A "current ranking" table uses Instant queries or an appropriate Reduce step; a logs table is typically an event list over a time range—do not treat these two inputs as identical.

### Step 2 — Inspect the Raw Query in Explore

Check:

- Field names and types.
- Labels/series identities.
- Raw numeric values and units.
- Missing series or nulls.
- Row or series counts before transformations.
- Query errors or permission restrictions.

If the query is wrong, do not use Rename to "patch" field semantics.

### Step 3 — Use Query Inspector

In the panel, open **Inspect → Query / Query inspector** depending on version:

- Queries A/B and data source UID.
- Interpolated variables or visible query request.
- Time range, interval/step, Instant/Range.
- Query response, errors, and returned volume.

Ensure the panel and Explore share the exact same context; otherwise field comparisons can mislead.

### Step 4 — Inspect Each Transformation

In the **Transformations** tab:

1. Verify the transformation name.
2. Check input fields entering that step.
3. Compare output fields after selection, filtering, or renaming.
4. Check **row count** after Sort/Limit; Sort should never drop rows.
5. Check **field order** after Organize; reordering columns should never alter values.
6. Confirm fields needed by data links remain available when required.
7. Temporarily disable transformations one by one to isolate faults if supported by UI.
8. Check transformation **order**.

Some Grafana versions offer step-by-step input/output debugging. If yours does not, disable steps sequentially in a panel copy to observe.

### Step 5 — Inspect → Data

Verify the final data:

| Check | Question |
|---|---|
| Field names | Are final names accurate after renaming? |
| Field types | Are numbers still numbers and Time still time? |
| Field order | Are key columns placed prominently for readability? |
| Row order | Is Sort by targeting the right field and direction? |
| Row count | Did Filter/Limit remove only the intended rows? |
| Labels | Are service/cluster/namespace still distinguishable? |
| Null/No data | Was missing data turned into 0 or dropped entirely? |
| Units | Do raw values match unit formatters? |
| Links | Are link field values still present and tied to the right row? |
| Overrides | Do matchers still target the right fields after renaming? |

If Inspect Data is **right** while the panel still renders wrongly, inspect **field options/overrides, column visibility, value mappings, and visualization-specific options**.

### Step 6 — Save, Reload, and Test as Recipients

- Save the dashboard, not just Apply inside the panel editor.
- Reload using a clean URL or the exact URL with test variables.
- Test with a Viewer role having data source access.
- If provisioned, check the source-of-truth file and post-deploy state.
- Test data links to Loki/Tempo over the same time range.

## 16. Handling Dynamic Fields and Dashboard Variables

Dashboard variables let one panel serve multiple services, yet also cause **the set of field names to change**.

### 16.1. A Field Can Disappear When Changing Services

Suppose Labels to fields produces:

```text
checkout_rps
payment_rps
inventory_rps
```

Filter fields by name is hardcoded to keep `checkout_rps`. Switching the service variable to `payment` leaves the table empty.

Appropriate options:

- Use a naming-convention regex, e.g., `^.+_rps$`.
- Use a dashboard variable in Filter fields by name where compatible.
- Avoid dynamic pivoting if a long/tabular **service + rps** Table is easier to maintain.
- Test when a service has no metrics in the selected time range.

### 16.2. Include All Does Not Guarantee All Fields Are Present

An *All* variable selection only covers options returned after environment/tenant filters. A service may still return no series even when included in the selection.

Distinguish:

- **Field absent because no data exists**.
- **Field excluded by Filter fields by name**.
- **Field hidden by Organize hide**.
- **Field absent because Labels to fields/Join changed shape**.
- **Field renamed** by Rename by regex.

Each cause requires a different fix; never assume the backend query failed.

### 16.3. Identity Collisions After Dropping Labels

If a metric has two series:

```text
{service="checkout", cluster="prod-a"}
{service="checkout", cluster="prod-b"}
```

and a transformation renames both to `checkout`, you create two fields with **the same display name**. To keep responders from getting confused, keep `cluster` in labels/names or aggregate intentionally in the backend first.

**A clean name does not replace a unique key.**

## 17. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Verification Step |
|---|---|---|
| "Missing Time column" in Time series | Filter/Organize dropped Time | Inspect input/output and field types |
| Table rows are in the wrong service order | Reordered columns without sorting rows | Check Sort by and sort values |
| Top 5 data is not actual Top 5 | Limit before Sort or wrong query-side limit | Compare source data and pipeline order |
| Column has new name but old/wrong unit | Rename does not alter values; stale override | Check unit and matcher |
| Regex selects too many fields | Unanchored pattern or dynamic names | Test regex with fields that should and should not match |
| Regex misses fields | Rename preceded Filter, changing names | Check field names entering each transform |
| Two columns both named `checkout` | Dropped distinguishing label, regex collision | Check labels and field identities |
| Organize refuses to apply | Multiple query results not properly unified | Verify single-query input; Join if needed |
| Sort by lacks target field | Field filtered/hidden/reduced prior to sort | Reorder steps or retain key |
| Numeric sort orders strangely | Numeric field is actually a string | Inspect type; apply valid Convert field type |
| Hiding `trace_id` breaks links | Field reference no longer accessible | Test live links; pick a retention-safe hiding method |
| Table shows only one service after variable change | Hardcoded field name/filter regex | Check options, field names, and variable |
| Table has no rows while Explore does | Transformation filtered rows/fields or incomplete join | Disable steps and compare counts |
| Log count displays "requests/s" | Misnamed semantics / wrong override | Check LogQL count/rate and units |
| Tempo trace ID loses characters | Cast ID to number or mishandled string | Keep ID string intact |
| Missing data displays as 0% | Fill null/mapping or absent series | Distinguish null, zero, No data |
| Query is slow with many fields | Fetching excessive data before panel filtering | Push appropriate filtering to backend |
| Viewer sees different output from Editor | Different data source/tenant permissions or URL defaults | Test actual role and inspect query |
| Save/reload loses changes | Forgot to Save dashboard or provisioning overwrote | Check dashboard JSON and source of truth |

## 18. Performance, Security, and Provisioning

### 18.1. Filter in the Panel or in the Backend?

If a query returns **100,000 log lines** yet the panel only needs five fields, Filter fields by name **does not reduce the log volume sent by the backend** ahead of transformations. Whenever possible, design source queries/pipelines to return only the needed scope, minimizing sensitive exposure and cost.

For Prometheus, reduce cardinality with justified selectors and aggregations; for Loki, use valid label selectors and LogQL filters; for SQL, SELECT only needed columns. Do not drop fields required for drill-down or downstream calculations.

### 18.2. Hiding/Renaming Is a Presentation Choice, Not Governance

- `trace_id` is a correlation ID, not sensitive by default, though associated payload data may be sensitive per policy.
- Fields like `customer_email` or tokens should never be queried and merely hidden.
- Renaming `secret_token` to `debug` does not make the data less sensitive.
- Data source/backend RBAC and tenant boundaries must be enforced independently of dashboard variables and transformations.

### 18.3. When Dashboards Are Managed via Provisioning/GitOps

Field organization and transformations are stored inside **dashboard JSON**, alongside queries, field options, and links. After any edit:

1. Review the source configuration file through an authorized workflow.
2. Review transformation order and final field names.
3. Cross-check override and link matchers.
4. Verify dashboard UIDs and data source UIDs across environments.
5. Deploy/reload and compare results against a test baseline.
6. Test Viewer permissions and dynamic services/variables.

**Do not judge solely by valid JSON syntax**; verify that post-query/post-transform fields actually align with the saved configuration.

### 18.4. Illustrative Configuration Fragment

This is a **conceptual example**, not complete dashboard JSON ready for import:

```json
{
  "transformations": [
    {
      "id": "sortBy",
      "options": {
        "sort": [
          {"field": "error_ratio_pct", "desc": true}
        ]
      }
    },
    {
      "id": "organize",
      "options": {
        "indexByName": {
          "service": 0,
          "error_ratio_pct": 1,
          "rps": 2
        },
        "renameByName": {
          "service": "Service",
          "error_ratio_pct": "HTTP 5xx (%)",
          "rps": "Requests/s"
        }
      }
    }
  ]
}
```

**Note:** actual JSON shapes and `options` in transformations **depend on version and panel**; the snippet above only illustrates what gets persisted. **Export JSON generated by your own Grafana instance** and read it back instead of copying fragments into production.

## 19. Lab Exercise: Selecting, Reordering, Hiding, and Renaming Fields with Verification

### Lab Prerequisites

Access to Grafana with permissions to create/edit a **test** dashboard. Use an authorized Prometheus data source, or a compatible SQL/TestData source providing valid tables; Loki/Tempo are optional extensions if logs/traces are collected. Do not modify production data to manufacture errors.

### Part A — Inspect Data Before Transforming

1. In Explore, run a query with at least three fields or series.
2. Record data source, time range, labels/field types, and row count.
3. Create a Table panel without transformations yet.
4. Open **Inspect → Data** and save the raw data table.
5. Write down the operational question: "which service has the highest error rate?" or "which error log is newest?"
6. Decide which fields to **display**, **retain as join/link keys**, and **exclude at the source**.

### Part B — Filter Fields by Name

1. Add **Filter fields by name**.
2. Manually select a subset of fields and record field counts before and after.
3. Test regex `^.+_(rps|error_pct)$` on data following that naming convention; if unavailable, construct matching lab names first.
4. Include a field that must not match, such as `checkout_trace_id`.
5. Confirm `Time` and `service` keys remain if required by the panel.
6. If dashboard variables exist, test From variable and multi-select per instance capabilities; inspect the final output.
7. Disable the filter to confirm which fields were removed.

### Part C — Organize Fields by Name

1. With a suitable single-query source, add **Organize fields by name**.
2. Set **Manual** and reorder columns: service → error ratio → latency → throughput → time.
3. Test **Auto** if supported by your version; note differences between ordering by field name/labels vs. Manual ordering.
4. Hide an unwanted field, such as `internal_debug` in lab data.
5. Rename headers with accurate semantics and units.
6. Test data links/matchers if a field was hidden or renamed.
7. Save the lab copy temporarily, reload, and verify column order.

### Part D — Sort by and Pipeline Order

1. Prepare at least six service rows with varying error ratios.
2. Add **Sort by error ratio descending** and inspect rows.
3. Add **Limit 5 after Sort** and verify Top 5.
4. Swap Limit before Sort in the lab copy and record the wrong result.
5. Test sorting by a field and then using **Filter fields** to drop that field; confirm why Sort must precede dropping the key.
6. Test string values `"100"` and `"9"`, apply verified Convert to Numeric, and compare sort order.
7. Revert intentional mistakes or keep only for demonstration.

### Part E — Rename by Regex and Overrides

1. Create field names `service_checkout_rps` and `service_payment_rps`.
2. Apply regex `^service_(.+)_rps$`, replacement `$1`.
3. Test a non-matching field such as `service_checkout_error_pct`.
4. Intentionally create a name collision where two fields receive the same name after rename in the lab copy; detect and fix it.
5. Update Field overrides to match the new names if needed.
6. Verify units, thresholds, legends, tooltips, and links for each field.
7. Save/reload and confirm matchers remain valid.

### Part F — Loki/Tempo and Links

1. If Loki has JSON logs, inspect fields `Time`, `level`, `message`, `trace_id`.
2. Build a Table organizing columns for investigation.
3. Hide `trace_id` via one approach and click the link to Tempo; if the link fails, switch to a method that keeps the field reference accessible.
4. Verify `trace_id` remains an intact string.
5. Sort by Time newest-first on the logs Table, noting why this order should not be forced onto a Time series.
6. Verify two different trace IDs open two distinct traces when within retention and permissions.

### Part G — Final Acceptance

1. Use Query inspector to inspect the executed query and variables.
2. Inspect Data before/after each transformation or disable steps one by one.
3. Change service, environment, time range, and Multi-value/All if available.
4. Test null/No data without turning them into fake green/0.
5. Save and reload the dashboard.
6. For provisioning, verify source-of-truth and post-deploy state.
7. Test with an appropriately authorized Viewer account.

### Acceptance Criteria Sheet

| Code | Acceptance Criterion |
|---|---|
| **AC-01** | Distinguish field, row, series, data frame, label, and display name |
| **AC-02** | Use Filter fields by name to keep required columns without dropping key identifiers |
| **AC-03** | Explain the difference between Filter fields and Filter data by values |
| **AC-04** | Use Organize to reorder, hide, and rename columns on compatible inputs |
| **AC-05** | Distinguish Manual/Auto column ordering from Sort by row ordering |
| **AC-06** | Place Sort by and Limit in the right order for Top N within results |
| **AC-07** | Rename by regex while preserving identity, avoiding collisions and wrong units |
| **AC-08** | Re-check overrides after renaming so units/thresholds remain accurate |
| **AC-09** | Link fields remain referenceable after hiding or renaming |
| **AC-10** | Demonstrate differences among hide, filter, and backend query projection |
| **AC-11** | For multiple queries, understand Organize limits and verify Join first |
| **AC-12** | Catch bugs when dynamic variables/labels alter field names |
| **AC-13** | Distinguish No data/null/zero without producing fake healthy signals |
| **AC-14** | Use Explore, Query inspector, and Inspect → Data to audit the pipeline |
| **AC-15** | Save/reload/provisioning and Viewer permissions are tested |
| **AC-16** | With Loki/Tempo, avoid mistaking log counts for request counts or casting trace IDs to numbers |

## 20. Pre-Handover Checklist for Tables/Panels

- [ ] Defined the **operational question** and unit for every field.
- [ ] Checked **raw data frames** in Explore/Inspect.
- [ ] Know which fields to **keep for display** vs. **keep as join/link keys**.
- [ ] Filter fields by name does not remove `Time` or needed identity keys.
- [ ] Field-selection regex tested on both matching and non-matching names.
- [ ] Organize fields applied only on compatible inputs (especially single-query constraints).
- [ ] **Column order** and **row order** verified separately.
- [ ] Sort by targets a field with the right type, unit, and direction.
- [ ] Limit/Top N applied **after establishing the right dataset and sort criterion**.
- [ ] Rename by regex causes no duplicate names and drops no critical labels.
- [ ] Did not merely rename fields to pretend seconds became milliseconds or rates became counts.
- [ ] Field overrides/thresholds/mappings/axes match final post-transformation field names.
- [ ] Data links to logs/traces work after hiding/renaming.
- [ ] Null, No data, and zero are properly distinguished.
- [ ] Changing service/environment/cluster variables does not drop columns unexpectedly.
- [ ] Reconciled row counts, field counts, and values before and after transformations.
- [ ] Panel hide/filter is not used to protect sensitive data.
- [ ] Checked performance/cost if backend returns many fields/rows.
- [ ] Dashboard Save/reload works; provisioning reviewed and read back.
- [ ] Viewer permissions on target data sources verified and links leak no secrets.

## 21. Self-Check Questions

1. How do a field and a row differ inside a Grafana data frame?
2. Why can multiple Prometheus series share the name `Value` while differing in labels?
3. On what unit of data does Filter fields by name operate compared to Filter data by values?
4. When should you use regex to select fields instead of a static field list?
5. Why can a regex that fails to match `Time` break a Time series?
6. What operations does Organize fields by name support, and what common limitation applies with multiple queries?
7. How do Manual order and Auto order in Organize differ?
8. Does Sort by reorder **rows** or **columns**?
9. Why must Sort by precede Limit when computing Top 5?
10. What happens if a sort key is removed by Filter fields before Sort runs?
11. Can renaming change `0.35 seconds` into `350 ms` using Rename by regex alone?
12. Why can an overly broad regex rename a percentage error field to "RPS"?
13. Can two fields sharing the same display name represent two different series? What else must you check?
14. After Rename, why can a field override by name stop applying?
15. If you hide `trace_id` via Organize, can you assume data links will still read it?
16. Why must sensitive fields be removed at the backend/permissions layer rather than merely hidden?
17. When should a logs Table Sort by Time descending, whereas a Time series keeps chronological order?
18. How does a Prometheus Instant query differ from a Range query for a current service ranking table?
19. Why is Loki `count_over_time()` not the number of failed HTTP requests if it only counts log lines?
20. Should a numeric/hex trace ID be cast via Convert field type to number?
21. When Grouping/Joining across multiple data sources, which join keys and row cardinalities must you verify?
22. Why is a Top 5 table by error ratio not the same as Top 5 by absolute error count?
23. Why does a successfully constructed Grafana link not prove the target query has the right service and time range?
24. At which verification stage do Query inspector and Inspect → Data differ?
25. When changing a dashboard variable leaves a table blank, how do you distinguish missing data, Filter dropping the field, and Rename causing a mismatch?
26. After saving a dashboard, why must you still check provisioning/GitOps?
27. When should field selection/sorting move to the backend query instead of transformations?

## Key Takeaways

**"Selecting, reordering, hiding, and renaming fields" are distinct operations.** Filter fields by name selects columns to keep; Organize fields by name reorders, hides/shows, or renames on compatible inputs; Rename by regex renames by rule; Sort by **sorts rows by field value**, not column position. Step order can drop sort keys, break data links, or break field overrides.

Follow the sequence **accurate query → verify data frames → intentionally select fields → order columns/rows per goal → rename without breaking semantics → verify overrides and links → Save/readback**. With Prometheus, Loki, and Tempo, always preserve units, time, labels, and permissions; **a tidy panel is trustworthy only when responders can verify the numbers and context of every field**.

## References

- [Grafana Docs — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): Filter fields by name, Organize fields by name, Rename by regex, Sort by, transformation order, and debugging.
- [Grafana Learning Path — Organize fields by name](https://grafana.com/docs/learning-paths/data-transformation/organize-by-fields/): reordering, hiding/showing, and renaming fields.
- [Grafana Docs — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/): query/transformation editor and data frames.
- [Grafana Docs — Panel inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): inspecting panel data and queries for verification.
