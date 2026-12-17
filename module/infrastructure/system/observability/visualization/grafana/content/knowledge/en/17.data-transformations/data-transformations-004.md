# Filtering by Fields, Values, or Query Identifiers

> **Chapter:** Data Transformations  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

A Grafana panel can receive many data fields, thousands of observation points, or results from multiple queries **A, B, C**. Operators usually do not need to display everything: a service health table needs only a few columns; a log table needs only error events; an experimental chart might temporarily use only queries A and C. If the wrong filtering method is applied, learners can **hide a column while keeping unwanted rows**, **filter out data before aggregation**, or **mistakenly assume a query stopped running when only its output was hidden**.

This lesson focuses on three Grafana transformations: **Filter fields by name** (filtering fields/columns), **Filter data by values** (filtering rows or data points by condition), and **Filter data by query refId** (filtering data frames associated with a query identifier). Learners will examine data before and after each step, set the right transformation order, verify inside the panel editor/Inspect view, and know when to push filtering down to Prometheus, Loki, or the backend.

**Expected outcomes:** Distinguish all three filter types and their impact scopes; accurately choose include/exclude, Match all/any, regex, null, and numeric conditions; use refId A/B/C with accurate semantics; build verifiable pipelines; avoid confusing data hiding with security or query-load optimization.

## 1. Understand the Data Shape Before Choosing a Filter

In Grafana, a query returns one or more **data frames**. Each frame contains **fields**; each field has a name, data type, and sequence of values across corresponding rows. Time series, Tables, parsed logs, and trace results can each have different structures.

~~~mermaid
flowchart LR
    A["Prometheus, Loki, Tempo, SQL..."] --> Q["Query A / B / C"]
    Q --> F["Data frames"]
    F --> T1["Transform 1"]
    T1 --> T2["Transform 2"]
    T2 --> T3["Transform 3"]
    T3 --> V["Table / Time series / Stat..."]
~~~

Example tabular result data frame:

| environment | service | request_rate | error_ratio | p95_seconds | owner |
|---|---|---:|---:|---:|---|
| staging | checkout | 125.7 | 0.024 | 0.82 | commerce |
| staging | payment | 68.2 | 0.004 | 0.24 | payments |
| staging | inventory | 41.0 | 0.000 | 0.12 | supply |
| staging | search | 23.5 | *null* | 0.42 | discovery |
| production | checkout | 180.0 | 0.070 | 1.90 | commerce |
| production | payment | 95.0 | 0.013 | 0.75 | payments |

This is **simulated data**, not default Prometheus output. `request_rate` is in requests/second; `error_ratio` is a 0–1 ratio; `p95_seconds` is in seconds; `null` means no valid value exists in that cell, **not 0% errors**.

### Three Dimensions of Filtering

| Goal | Affected Target | Corresponding Transformation |
|---|---|---|
| Show only `service`, `error_ratio`, `p95_seconds` | **Fields / columns** | **Filter fields by name** |
| Keep only rows with `environment=staging` and `p95_seconds > 0.2` | **Rows / data points** | **Filter data by values** |
| Use only outputs from queries **A** and **C**, excluding **B** from display | **Frames/results by query refId** | **Filter data by query refId** |

These three transformations are **not interchangeable**. A field named `service` is not a query refId; query A is not a row; a row with `error_ratio=0.024` is not the entire series named `checkout`.

## 2. Choose the Right Tool Before Filtering

Not every need to "trim down data" calls for a transformation. Distinguish:

| Approach | Example | Where Does It Execute? | When to Prefer |
|---|---|---|---|
| **Source/query filtering** | PromQL label selector, LogQL stream filter, SQL WHERE | At the data source/backend per source semantics | To reduce fetched data, scope queries, and save resources whenever possible |
| **Filter fields by name** | Drop `owner`, keep only `service` and two metrics | Inside the panel's transformation pipeline | When only selected columns are needed for presentation |
| **Filter data by values** | Keep rows with p95 greater than 0.2 s | Inside the transformation pipeline | To filter already-returned results by an existing field |
| **Filter data by query refId** | Hide result B, keep A/C | Inside the transformation pipeline | When a panel has multiple queries needing display selection |
| **Field override / Hide in visualization** | Change color/unit or skip drawing a field | Visualization display settings | To customize presentation without changing upstream filtering logic |
| **Hide or disable query in editor** | Hide/Disable on Query B | Behavior may depend on Grafana and plugin | When intentionally managing queries; verify actual sent requests |

**Rule:** To avoid loading millions of log lines, do not fetch everything and then use Filter data by values to keep 20 rows. Filter in Loki or the source first. Transformations are useful for **shaping data for the panel**, not as a security boundary or guaranteed backend load reducer.

## 3. Filter Fields by Name: Keep Only the Fields Needed for Display

**Filter fields by name** removes unselected fields from the transformation step output. In a table, this typically corresponds to keeping specific **columns**; in a wide Time series, it can correspond to selecting series/fields to plot.

### 3.1. Steps in the Panel Editor

1. Open the dashboard → select **Edit** on the target panel.
2. Check the query and switch to **Table view** or **Inspect → Data** (depending on version) to read existing fields.
3. Go to **Transformations → Add transformation**.
4. Find **Filter fields by name**.
5. Choose the fields to keep via **manual selection**, or use a **regular expression** for patterned names.
6. Observe the result immediately after the transformation step and confirm required fields remain present.
7. To rename or reorder columns, add **Organize fields by name** in the next step when the output satisfies that transformation's prerequisites.

Example keeping `service`, `error_ratio`, and `p95_seconds` from the table in Section 1:

| service | error_ratio | p95_seconds |
|---|---:|---:|
| checkout | 0.024 | 0.82 |
| payment | 0.004 | 0.24 |
| inventory | 0.000 | 0.12 |
| search | *null* | 0.42 |
| checkout | 0.070 | 1.90 |
| payment | 0.013 | 0.75 |

**Result:** The row count remains **6**; only the column count drops from 6 to 3. Dropping `environment` from the table **does not remove the production rows**. This is a very common observation mistake.

### 3.2. Selecting by Regular Expression

To keep all fields named with a statistical pattern like `p95_...` or a defined set of fields, use regex. Example:

~~~regex
^(service|error_ratio|p95_seconds)$
~~~

Only the three **exact matches** are retained. For prefixed fields:

~~~regex
^latency_
~~~

The second regex keeps only names starting with `latency_`. Check matches against the **actual field names at that transformation step**; legend display labels may differ from internal field names after merges, renames, or Labels to fields.

**Do not use overly broad regex** like `.*error.*` without testing, as it may retain `error_ratio`, `error_message`, and `error_budget` despite their different semantics and types.

### 3.3. Using Dashboard Variables When Field Names Change

Grafana documentation supports **using dashboard variable syntax in text inputs of transformations**, including Filter fields by name. For example, if a data frame has fields named per service and the dashboard has variable `service`:

~~~text
${service}
~~~

Grafana interpolates this expression before applying the transformation. **Verify the actual output** when Multi-value or All is enabled: default variable formatting may differ from your intended regex; when using variables inside regex inputs, choose an appropriate formatter and inspect the interpolated string. Do not assume `All` means "keep every field" in all configurations.

If Prometheus data carries `service` as a **label** while the frame lacks a `service` field or per-service fields, Filter fields by name **does not automatically filter rows by label value**. Inspect the actual data frame and consider filtering in the query/label selector or reshaping the data first.

### 3.4. Do Not Drop Fields Still Needed for Calculations or Links

If a downstream **Filter data by values** checks `environment` but you filter out `environment` in the first step, the later transformation **loses the field to evaluate**. Similarly, dropping `Time` before plotting a Time series leaves the visualization without a valid time axis.

Keep fields used as **join keys, calculation operands, timestamps, or data links** until all dependent steps complete. Only then remove purely backstage fields from final presentation if appropriate.

## 4. Filter Data by Values: Filtering Rows by Condition

**Filter data by values** keeps or excludes **rows/data points** based on values in one or more fields. This is the primary choice for "show only services with high p95" or "keep only log rows with level=error" **on already-returned data frames**.

### 4.1. Include and Exclude

| Filter Type | Meaning | Example |
|---|---|---|
| **Include** | **Keep** rows matching conditions | Keep `environment=staging` |
| **Exclude** | **Drop** rows matching conditions | Drop rows where `status="debug"` |

In the panel editor:

1. Open **Transformations → Add transformation → Filter data by values**.
2. Choose **Filter type**: Include or Exclude.
3. Select the target field, comparison operator, and value.
4. If adding multiple conditions, choose **Match all** (AND) or **Match any** (OR).
5. Inspect the output table and reconcile dropped row counts with raw data.

### 4.2. Common Conditions

| Field Type | Condition | Purpose |
|---|---|---|
| Any applicable type | **Is Null / Is Not Null** | Check for empty or populated values |
| Any applicable type | **Equal / Not Equal** | Compare equal / not equal to a value |
| Any applicable type | **Regex** | Match against a regular expression |
| String | **Contains substring / Does not contain substring** | Substring match in messages, typically case-insensitive |
| Number | **Greater / Lower** | Strictly greater / less than |
| Number | **Greater or equal / Lower or equal** | Threshold comparison inclusive of equality |
| Number | **In between** | Within a numeric range; inclusive of both bounds per docs |
| Time | **In between** | Filter timestamps within an interval |

Exact operator lists may vary across Grafana versions. **Conditions with invalid or incomplete configuration may be ignored**, per documentation; verify actual output rather than assuming every condition shown in the UI is active.

### 4.3. Include + Match All Example

Using the six-row table again, keep **staging** and **p95 greater than 0.2 seconds**:

~~~text
Filter type: Include
Match: All
Condition 1: environment Equal staging
Condition 2: p95_seconds Greater 0.2
~~~

Result:

| environment | service | request_rate | error_ratio | p95_seconds |
|---|---|---:|---:|---:|
| staging | checkout | 125.7 | 0.024 | 0.82 |
| staging | payment | 68.2 | 0.004 | 0.24 |
| staging | search | 23.5 | *null* | 0.42 |

Only **3 rows** remain; `inventory` was dropped because `0.12 <= 0.2`, and the two production rows were dropped due to environment. **The null value in `search`'s `error_ratio` remains**, because no condition targeted that field.

Adding **error_ratio Is Not Null** while keeping Match all leaves only **checkout and payment**. This can help build a table of "services with complete telemetry," yet it can also **hide `search`, which is missing error data**. Decide your goal before excluding nulls.

### 4.4. Match Any Means OR, Not AND

Keep rows that are **staging** **or** have **p95 > 1 second**:

~~~text
Filter type: Include
Match: Any
Condition 1: environment Equal staging
Condition 2: p95_seconds Greater 1
~~~

The result has **5 rows**: all four staging rows **plus** production `checkout` with p95 = 1.90 s. Production `payment` does not match. If a learner picked Match any while intending to view only slow staging services, the panel accidentally **pulled production into the results**.

**Match all** suits intersection conditions; **Match any** suits union conditions. With **Exclude**, verify carefully *whether rows matching all or any conditions are dropped*, because switching Include to Exclude flips the behavior of the **entire condition set**, not just one field.

### 4.5. Numeric Fields Must Actually Be Numbers

For `p95_seconds`, **Greater 0.2** applies when data contains `0.82` (seconds). If a query returns string `"820ms"`, it is not automatically numeric `0.82`. Handle conversion at the source or with appropriate type/unit transformations before filtering. **Setting Unit = seconds in a field override only changes display**; it does not turn arbitrary strings into numbers.

Similarly, `error_ratio=0.024` is **2.4%**. `error_ratio Greater 0.01` filters for error rates above 1%; if the query already multiplied by 100, the threshold must use the 0–100 scale. A nicely colored chart filtering on the wrong ratio scale leads to wrong operational decisions.

## 5. Null, Zero, NaN, and Dropping Data Points

Data states to distinguish:

| State | Example | Meaning |
|---|---|---|
| **Valid 0** | `error_ratio = 0` | Measured value of 0 per source definition |
| **null** | `error_ratio = null` | No value present in that field |
| **NaN / Inf** | Division by 0 or faulty processing | Non-finite value requiring verification |
| **No row/series** | Query returns no objects | Not equivalent to a row with value 0 |
| **Stale data** | Timestamp far in the past | May not describe current state |

If the goal is detecting **missing telemetry**, do not use `Is Null` exclusion to wipe missing-data rows from an overview table. You can build an **exception table** using *Include Is Null* to highlight systems lacking data, while the primary KPI table preserves the distinction between null and zero.

**Filter data by values does not modify metrics in Prometheus/Loki.** It changes the points passed to downstream panel steps. In Time series, dropping points can create **broken lines** or change line-connection behavior depending on visualization settings; do not treat missing points as proof the source stopped scraping.

## 6. Filter Data by Query RefId: Selecting A/B/C Results

In Grafana, each query in a panel typically has an identifier **A, B, C...**, called a **refId**. Some transformations can also emit data frames with their own refIds. **Filter data by query refId** keeps or excludes **results tagged with a query refId**, without examining individual row values.

### Example with Three Queries in One Panel

| RefId | Query and Result | Purpose |
|---|---|---|
| **A** | Prometheus: HTTP requests/second | Traffic curve |
| **B** | Prometheus: HTTP 5xx/second | Error count curve |
| **C** | Prometheus: p95 duration | Latency curve |

If the panel only needs **A** and **B**, add **Filter data by query refId** and unselect **C**. Per Grafana UI documentation, **selected/highlighted** refIds are retained; **unselected/dimmed** refIds are excluded from display output. Check the preview because highlight colors and labels vary by theme and version.

### Step-by-Step Procedure

1. Identify a panel with two or more queries and note refIds **A/B/C**.
2. Open **Transformations → Add transformation → Filter data by query refId**.
3. Select the query refIds to retain.
4. Check preview/Inspect to confirm only frames from the selected refIds remain.
5. Temporarily re-enable filtered queries to confirm the change did not break the original queries.

**Important caveat:** This transformation is **not supported with Graphite** per Grafana documentation because Graphite does not support correlating outputs back to their originating queries. For other sources, still inspect the actual frame refId.

### Not a "Stop Query Execution" Button

**Filter data by query refId** operates on **results that have already reached the transformation stage**. Do not rely on it as a guarantee that the backend will **skip executing** queries B/C. To optimize load, inspect actual requests and consider editing queries, removing unneeded queries, tightening selectors, or using query Hide/Disable mechanisms appropriate for your version/plugin.

It also differs from **hiding a series via the legend**: the legend operates at the visualization layer, whereas refId filtering selects all results tied to a refId.

## 7. RefId After Merge/Join Is Not Guaranteed to Stay A or B

A subtle issue arises when a pipeline includes **Merge series/tables**, **Join by field**, **Join by labels**, or another transformation that outputs combined results:

~~~mermaid
flowchart TD
    A["Query A"] --> J["Join / Merge"]
    B["Query B"] --> J
    J --> R["New data frame"]
    R --> F["Filter data by query refId"]
    F --> V["Visualization"]
~~~

**The data frame after Merge/Join can have an auto-generated refId**, such as `merge-A-B` rather than `A` or `B`. If a query is renamed or returns no data, the auto-generated refId can change. A subsequent **Filter data by query refId** configured to keep `A` will no longer match as intended.

### Two Pipeline Designs

**Design A — Filter by query before Merge/Join**

~~~text
Queries A, B, C
  → Filter data by query refId (keep A, C)
  → Join / Merge if truly needed
  → Format / visualization
~~~

Suitable when you have **decided not to use B** in any downstream step.

**Design B — Keep the combined frame's refId stable**

~~~text
Query A + Query B
  → Merge series/tables (set static refId = service-health)
  → Filter data by query refId (select service-health)
  → Visualization
~~~

According to Grafana documentation, some transformations producing **a single output frame** allow setting a **static refId** (also called *transformation name* in the editor), including Merge series/tables, Join by field, Join by labels, Series to rows, and some Reduce modes. Check these constraints: the ID must not collide with other query/transform IDs and must not contain variables that change values. Not every transformation supports static naming, especially when output is not a single frame.

### Setting a Static RefId in the UI

1. Open the appropriate Merge/Join transformation.
2. If your editor version supports **changing transformation name/refId**, select the display name at the top of the transformation card.
3. Enter a fixed name such as `service-health`, distinct from existing refIds.
4. Check the output frame and any downstream filtering transformations.
5. Modify Queries A/B in a lab environment and confirm the refId remains stable.

**Do not assume static naming is present in every UI version.** If unsupported, prefer filtering by query **before** Merge/Join and verify actual refIds via preview/Inspect.

## 8. Combining All Three Transformations in One Scenario

**Context:** The Service health table has six rows as in Section 1. The on-call engineer wants to view **only staging services with p95 > 0.2 s**, showing only **Service, HTTP 5xx, p95**, without using an extra troubleshooting query.

### Suggested Pipeline Diagram

~~~mermaid
flowchart TD
    A["Query A: Service health"] --> Q["Filter data by query refId: keep A"]
    B["Query B: debug/troubleshooting"] --> Q
    Q --> R["Filter data by values:<br/>environment = staging AND p95_seconds > 0.2"]
    R --> C["Filter fields by name:<br/>service, error_ratio, p95_seconds"]
    C --> O["Organize fields: rename/reorder columns"]
    O --> T["Table panel"]
~~~

### Step-by-Step Actions

1. **Inspect data from A and B:** note field names, types, and row counts; confirm A holds the valid table data and B is not a required input for a dependent expression.
2. **Filter data by query refId:** keep **A**. If output resides in a refId other than A due to an earlier transformation, review the pipeline.
3. **Filter data by values:** Include + Match all, `environment Equal staging` and `p95_seconds Greater 0.2`.
4. **Filter fields by name:** keep `service`, `error_ratio`, `p95_seconds` after `environment` has already been used for row filtering.
5. **Organize fields by name:** rename to **Service**, **HTTP 5xx**, **p95 latency** and reorder; apply this only when the input shape satisfies single-query/frame requirements.
6. **Field overrides:** set Unit **Percent (0.0–1.0)** for `error_ratio` and **Seconds** for `p95_seconds`.
7. **Read the output:** three rows—checkout, payment, search. Search has `null` for `error_ratio` and **must not be assumed to be 0%**.

Formatted table:

| Service | HTTP 5xx | p95 latency |
|---|---:|---:|
| checkout | 2.4% | 0.82 s |
| payment | 0.4% | 0.24 s |
| search | *No data* | 0.42 s |

This table is **formatted from simulated data**, not real system inspection results.

### Why Does Transformation Order Matter?

If **Filter fields by name** runs first and drops `environment`, **Filter data by values** afterward can no longer check the staging condition. If **Join by field** combines A/B before **Filter data by query refId**, the refId may already have become a new frame name. If **Reduce** collapses multiple rows into one value before row filtering, the target rows no longer exist.

**Each transformation receives the output of the preceding transformation.** Therefore, each step must receive a compatible **input shape**. Changing order does not just alter display—it can alter *the unit of analysis*.

## 9. Filtering Time Series: Keep the Curve or Drop Points?

In Time series, data typically consists of timestamps and multiple numeric values. Clarify:

| Requirement | Appropriate Approach |
|---|---|
| Plot only checkout and payment | Filter `service` in PromQL/variable; or Filter fields by name if series names already became proper fields |
| Exclude all output of Query B | Filter data by query refId |
| Drop points below a tiny value | Filter data by values, understanding its impact on line continuity |
| View HTTP 5xx errors above a threshold over time | Time series/thresholds or properly computed analysis data; avoid deleting normal points if full history matters |
| Hide one series from legend | Visualization/legend configuration; **do not** treat as modifying the source query |

### Example with Two PromQL Queries

Query A (traffic):

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="staging",
      service=~"checkout|payment"
    }[$__rate_interval]
  )
)
~~~

Query B (5xx/second):

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="staging",
      service=~"checkout|payment",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

Metric and label names are hypothetical. A and B may share the unit **requests/second** while having different meanings; one Time series panel might need only A while another uses B. If both are plotted together, legends must **distinguish the measurement type**, not simply display `checkout` for two different curves.

When monitoring continuous error trends, **do not filter out points below a threshold** just to show "errors only when occurring"; gaps after transformation can be misread as telemetry stopping. Consider keeping the full line, adding thresholds/annotations, or creating a separate investigation panel.

## 10. Filtering Logs in Grafana: After Parsing or Directly in Loki?

LogQL generally provides strong source-side filtering. For example, to view checkout logs mentioning timeout:

~~~logql
{service="checkout",environment="staging"} |= "timeout"
~~~

If logs are JSON with a `level` field:

~~~logql
{service="checkout",environment="staging"} | json | level="error"
~~~

**Loki-side filters** should come first to limit transferred data. **Filter data by values** in Grafana is mainly useful when the query already returned a **data frame with clear fields**, such as parsed/extracted `level` or `duration_ms` columns, and viewers want to filter further on shared results.

### Example Log Rows Converted to a Table

| Time | service | level | duration_ms | message |
|---|---|---|---:|---|
| 10:20:10 | checkout | info | 82 | request completed |
| 10:20:15 | checkout | error | 950 | payment timeout |
| 10:20:20 | checkout | warn | 420 | slow downstream |
| 10:20:26 | payment | error | 800 | gateway timeout |

To view rows with `service=checkout` **and** `duration_ms > 400`, use Include + Match all. Result: **2 rows** (`payment timeout` and `slow downstream`), excluding the `payment` service row despite its 800 ms duration.

To view only checkout **errors**, add `level Equal error`, leaving **1 row**. Using Match any would accidentally include `payment` error logs.

### Notes on Source Limitations

- If Loki returns only the latest 1,000 log lines, transformations cannot find event #1,001 that the backend never sent.
- One request can emit multiple log lines. **Counting rows after filtering does not automatically equal failed requests.**
- If `duration_ms` is parsed as a string, convert its type before numeric comparison.
- A log line containing the text `"error"` does not necessarily have field `level="error"`.
- Sensitive metadata may still be sent to the browser even if you hide the column via transformation.

To inspect a specific trace, keep `trace_id` when building a Tempo data link, and hide its display only after confirming the link mechanism retains access to the value. Having a trace ID also does not guarantee Tempo still retains the trace due to sampling/retention.

## 11. Filtering by Query RefId with Expressions and Dependencies

A Grafana panel can use Queries A/B and an **Expression** C computed from A and B. Example:

~~~text
Query A: HTTP 5xx per second
Query B: HTTP requests per second
Expression C: A / B
~~~

If you want to display only **C** (error ratio) and hide source curves A/B, distinguish:

1. **Hiding outputs from visualization**: can be done via appropriate mechanisms after Expression C computes and its output refId is preserved.
2. **Stopping execution of A or B**: deprives C of **inputs** and can cause it to fail.
3. **Filtering A/B data frames before Expression runs**: evaluation order between Queries/Expressions and transformations may not follow a naive diagram; verify directly in the panel.

**Do not use Filter data by query refId to "disable queries A/B"** when Expression C depends on them. Query dependencies and display selection play different roles.

If the goal is simply viewing error ratio in a single panel, you can compute it directly in one verified PromQL query and avoid an A/B/C pipeline. When A/B/C are reused or transparency is needed, document each query's role and preserve inputs.

## 12. Transformation Limitations: Performance and Security

### 12.1. Post-Query Filtering Does Not Guarantee Reduced Source Load

Suppose an SQL source returns **100,000 rows** and the panel uses Filter data by values to keep 100 rows. The backend and network may still serve all 100,000 rows. Instead use:

~~~sql
-- Illustrative SQL, not a built-in Grafana schema.
SELECT service, error_ratio, p95_seconds
FROM service_health
WHERE environment = 'staging'
  AND p95_seconds > 0.2;
~~~

to fetch less data directly at the source. With Prometheus use label selectors/aggregations; with Loki use stream selectors and pipeline filters; with Tempo use appropriate queries/attributes—never expect a huge result set to become lightweight simply by hiding fields.

### 12.2. Column Filtering Is Not Redaction

**Filter fields by name** prevents `user_email` or `access_token` from rendering in a Table, yet if the backend already returned those fields to Grafana, the data may still appear in inspect tools, logs, network traffic, or other accessible panels. Never treat transformations as security controls.

To restrict sensitive data, apply **data minimization** at the source, data source/backend/tenant permissions, masking/anonymization, and proper logging hygiene.

### 12.3. Reordering Transformations Can Alter Semantics

Suppose you want the **total errors** across all services, then want to display only high-error groups. If you **filter out low-error services before Sum**, the sum is lower than the system total. This is not a Grafana bug—it is the difference between:

~~~text
Filter rows → Sum
Sum → Filter aggregated results
~~~

The two pipelines answer **two different questions**. Explicitly state the denominator/dataset used before evaluating ratios or thresholds.

## 13. Inspecting Each Step via Inspect and Transformation Previews

To diagnose a pipeline, follow a consistent procedure:

1. **Write down the question:** "Keep staging rows with p95 > 0.2 s and show three columns" rather than "clean up the table."
2. **Check raw results:** run the query in Explore or open **Inspect → Data** in its pre-transformation state if offered by the UI; record fields, types, row/frame counts, and refIds.
3. **Temporarily disable transformations:** Grafana docs describe the **eye** icon on each transformation card to disable individual steps. Use this in a lab to isolate the step causing changes, then re-enable.
4. **Apply one transformation at a time:** immediately inspect the resulting table/output after that step. Do not add five steps before troubleshooting.
5. **Check conditions:** Include/Exclude, Match all/any, comparison operators, nulls, regex, and data types.
6. **Check order:** was any field dropped before being used? What refId did Merge/Join produce?
7. **Compare source data:** if the panel shows No data, run the source query with the same time range and labels to locate where data is missing.
8. **Check final output:** Table/Time series panel, legends, units, links, and displayed counts.
9. **Measure performance:** query duration/response size and panel latency; do not equate post-filter row counts with backend load.
10. **Save and reload:** verify transformations and overrides persist, especially for provisioned dashboards.

### Apply Transformation To: Targeting a Specific Query

Current Grafana documentation describes an **Apply transformation to** option when a panel has **multiple queries/sources**: you can pick which query receives a given transformation. This is **not** equivalent to Filter data by query refId:

- **Filter data by query refId** determines **which frames remain in the output**.
- **Apply transformation to** determines **which source a specific transformation operates on** when supported by the UI.

The "Apply transformation to" option may be constrained after Merge/Join steps because the input is already the output of an earlier step. If you do not see it in the UI, check your Grafana version and pipeline shape rather than assuming per-query targeting is unavailable.

## 14. Common Errors and How to Resolve Them

| Symptom | Causes to Check | Resolution |
|---|---|---|
| Dropped `environment` column yet still seeing production rows | Used **Filter fields by name** instead of filtering rows | Add Filter data by values before dropping the column |
| Empty table after filtering for staging | Wrong field/value name, case mismatch, regex, or source truly lacks staging | Inspect raw data and verify each condition |
| Filter data by values does not list `p95_seconds` | Field was hidden/renamed/converted in an earlier step | Reorder transformations and check field names |
| Queries A/B/C still run even though Filter data by query refId hid B | Filtering output does not stop query execution | Optimize at query/editor/backend and measure requests |
| After Merge, filtering for refId A stops working | Output refId became `merge-A-B` or another ID | Filter before Merge or set static refId where supported |
| Match any results include production rows | OR used instead of AND | Select Match all or rewrite conditions |
| Null rows disappear and viewers assume everything is healthy | Include Is Not Null dropped missing-data rows | Retain nulls or build a separate missing-telemetry table |
| Numeric sorting/comparison is wrong | Field is string `"820ms"` | Convert type and unit at source or before filtering |
| Regex keeps unintended columns | Unanchored regex or unexpected field names | Inspect names and anchor with `^...$` where needed |
| Only one field left, Time series fails to plot | Dropped Time field or incompatible value type | Keep required timestamp and numeric fields |
| Filter does not reduce Prometheus latency | Transformation runs post-query | Push selectors/aggregations into PromQL |
| Logs panel has fewer rows than expected events | Loki query/line limits dropped rows before transform | Check source query, time range, and limits |
| Query variable used in field regex fails on All | Incorrect interpolation/regex formatter | Inspect interpolated value and variable settings |
| Expression C errors after hiding A/B | Disabled input queries instead of hiding output | Preserve inputs for expression and verify evaluation order |
| Tempo link fails to open | Dropped trace ID field too early, missing data/permissions | Keep correlation key; check data link and source |
| Sensitive data remains viewable | Hiding fields via transform is not access control | Filter/mask at source and enforce backend access control |

**Debugging order:** source query → data frames/refIds → first transformation → field/row filters → Merge/Join/Reduce → visualization/overrides → links/permissions. Do not tweak colors or layout when the fault lies in the dataset.

## 15. Lab Exercise: Filtering Across Three Dimensions in One Panel

**Lab context:** Grafana connected to a Prometheus data source or a tabular source prepared with the results from Section 1. Learners must build a Table panel showing staging services with p95 > 0.2 seconds, plus a two-query Time series panel to test refId filtering.

### Part A — Verify Source Data and Fields

1. Inspect the input data frame; record **6** rows, **6** fields, and each field's name and type.
2. Confirm `error_ratio` is a 0–1 ratio and `p95_seconds` is in seconds, not milliseconds.
3. Predict the remaining row count after each condition before touching the UI.

### Part B — Filter Values and Fields

4. Choose **Filter data by values**: Include + Match all; `environment Equal staging`, `p95_seconds Greater 0.2`.
5. Confirm **3 rows** remain: checkout, payment, and search in staging.
6. Switch to Match any, observe why production `checkout` can appear, then switch back to Match all.
7. Add **Filter fields by name** to keep `service`, `error_ratio`, and `p95_seconds`.
8. Swap the order of the two transformations in a **lab panel copy**; explain why dropping `environment` first breaks row filtering.
9. Optionally use Organize fields to set display names, then field overrides for percent and seconds.
10. Test adding `error_ratio Is Not Null`; explain why `search` disappears and why this does not prove `search` has a 0 error rate.

### Part C — Filter Queries by RefId

11. Create two Prometheus queries A (requests/s) and B (HTTP 5xx/s), or use two distinct verifiable sample datasets.
12. Add **Filter data by query refId**, keeping only A; inspect the result, then re-enable B.
13. Check Query inspector: is B still sent to the backend? Record the observed behavior instead of guessing.
14. Test Merge/Join where applicable and inspect the output refId. If supported by your version, set a static refId and test filtering after Merge.
15. If Expressions are available, test an A/B → C setup and confirm disabling input sources differs from hiding output.

### Part D — Extending to Logs

16. If Loki is available, fetch JSON logs for a lab service and parse into a Table with `level` and `duration_ms`.
17. Filter using Include + Match all, e.g., `level Equal error` and `duration_ms Greater 400`; compare against filtering in LogQL.
18. Check log line limits and time range; record how many events were returned before transformations.
19. If `trace_id` exists, test a data link to Tempo (if configured); do not treat transformations as a fix for sampling/retention.

### Part E — Handover

20. Save, reload, and document the final transformation pipeline in order.
21. Capture evidence of the **raw frame**, **output after each step**, and final table using the same data and time range.
22. Clearly distinguish what is filtered in the backend from what is filtered only in the panel.

### Evidence to Submit

| Evidence | Acceptance Criterion |
|---|---|
| Source data | States fields, types, row counts, source/query refIds |
| Filter data by values | Explains Include + Match all and produces the exact 3 illustrative rows |
| Filter fields by name | Keeps the three target columns without mistaking it for row deletion |
| Match any comparison | Explains how production rows can slip in |
| Null/zero | Does not turn missing data into 0 |
| RefId filter | Keeps only selected output and recognizes queries may still run |
| Merge/Join | Explains refId changes and static refId where supported |
| Transform order | Ensures fields needed for calculations/filters are not dropped too early |
| Loki (if present) | Filters log rows on valid fields while accounting for line limits |
| Performance/security | Distinguishes display filtering from backend data reduction |
| Readback after save | Pipeline and output remain accurate after reload |

### Self-Assessment Questions

1. Why does removing the `environment` field from a Table not remove production rows?
2. Distinguish **field**, **row**, and **query refId** with a practical example.
3. In Filter data by values, how does **Include + Match all** differ from **Include + Match any**?
4. In the simulated table, why is `search` kept when filtering `p95 > 0.2` yet dropped if `Is Not Null` is added for `error_ratio`?
5. Why should you not filter out all points below a threshold in a Time series when trying to inspect incident progression?
6. If Query B is excluded from output by Filter data by query refId, can you conclude Prometheus did not execute Query B?
7. After Joining A and B, why might a Filter data by query refId keeping only A stop working?
8. When should you use a static refId on a transformation, and what are the naming constraints?
9. What must be checked when a multi-select `service` variable is used in a field-filtering regex?
10. How can dropping `Time` too early affect a Time series?
11. A latency column is the string `"820ms"`. Why should `Greater 400` not be applied directly without type conversion?
12. If Loki returns only 1,000 lines, can a transformation locate line #1,001?
13. If you need to reduce data transfer and protect sensitive fields, where should filtering happen?
14. Queries A/B feed Expression C: when you want to plot only C, how do you avoid breaking its dependencies?
15. Why must every transformation change be verified with before-and-after data?

## 16. Operational Dashboard Checklist

1. **Start from the question:** do you need to reduce fields, rows, or query outputs?
2. **Inspect source shape:** names, types, timestamps, labels, refIds, and data volume.
3. **Filter fields to reduce columns/series:** Filter fields by name using manual selection or anchored regex.
4. **Filter rows by value conditions:** Filter data by values with intentional Include/Exclude and Match all/any.
5. **Filter query outputs by refId when needed:** Filter data by query refId without assuming queries stopped executing.
6. **Maintain proper order:** never drop fields or refIds needed by downstream steps before calculations complete.
7. **Handle types/units before numeric comparisons:** do not mix seconds, milliseconds, and 0–1 ratios.
8. **Preserve null/zero semantics:** missing data differs from 0; filters do not fix broken telemetry.
9. **Check frames after Merge/Join:** refIds can change; use static refId where appropriate and supported.
10. **Prefer backend filtering to reduce load:** PromQL/LogQL/SQL filter at source, while transformations prepare panel display.
11. **Do not treat hidden fields as security:** enforce access controls and minimize sensitive data at the source.
12. **Verify step by step:** Inspect/preview, row counts, field counts, interpolated queries, time range, and link URLs.
13. **Test changes:** dashboard variables, new queries, empty data, Grafana upgrades, and provisioning.

**Key takeaway:** These three filters address **three distinct dimensions** of query results. **Filter fields by name** keeps the right *fields*; **Filter data by values** keeps the right *rows/points*; **Filter data by query refId** keeps the right *query outputs*. Designing pipelines in the right order and verifying with real data keeps dashboards readable without letting operators confuse hidden data with nonexistent data.

### Official References

- [Grafana — Transform data (Filter fields by name, Filter data by values, Filter data by query refId)](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/).
- [Grafana — Query and transform data, A/B/C identifiers](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-overrides/).
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
