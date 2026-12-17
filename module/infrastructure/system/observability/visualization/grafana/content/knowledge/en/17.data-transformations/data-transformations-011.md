# Using Dashboard Variables Intentionally in Transformations

> **Chapter:** Data Transformations  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

In observability dashboards, on-call responders frequently want to **switch perspectives right inside one panel**: toggle between requests/s and error ratio, keep curves for only a few services, or focus a table on logs of a given severity. Duplicating a panel for every combination makes dashboards hard to maintain. Grafana lets you use **dashboard variables directly inside the configuration of certain data transformations**, dynamically changing the panel's output shape based on user selections.

However, **a variable inside a transformation is not the same as a variable inside a source query**. One variable may be interpolated into PromQL, LogQL, or SQL before data is returned; another may simply decide **which columns or rows of already-returned data** pass through to the visualization. Confusing these two layers leads to blank panels, prematurely dropped metrics, high query costs, or the false belief that hiding fields provides security.

This lesson progresses from a service-health table example to Prometheus Time series and Loki log tables; it explains two ways to use variables in **Filter fields by name**, regex value filtering, Multi-value/All handling, transformation ordering, input/output inspection, and limitations when building data links to Tempo.

**Learning outcomes:** Learners know how to pick the right variable types and names; interpolate variables into transformation text inputs; use **From variable** or regex to select fields; distinguish field filtering from row/source filtering; preserve key fields and timestamps; test Single/Multi/All, invalid values, and query changes; evaluate performance and permissions; and deliver controllable panels without breaking metric semantics.

## 1. Where Do Dashboard Variables Intervene in the Data Flow?

~~~mermaid
flowchart TD
    V["Dashboard variables: environment, service, kpi_field"] --> Q["Query interpolation if query uses variables"]
    Q --> DS["Prometheus / Loki / SQL / Tempo"]
    DS --> F["Returned data frames"]
    V --> I["Interpolation in transformation text inputs"]
    F --> T["Ordered transformations"]
    I --> T
    T --> P["Time series / Table / Stat"]
    P --> L["Data links to dashboards, Explore, logs/traces"]
~~~

Distinguish **two primary application points**:

| Application Point | Example | Effect |
|---|---|---|
| **In the source query** | `environment=~"${environment:regex}"` in PromQL | Backend receives a scoped query; non-matching data may not be returned |
| **In a transformation** | `Filter fields by name` with `${kpi_field:regex}` | Grafana picks fields from **already-returned results**; filtered fields do not proceed |
| **In title/field display** | `Service Health — $environment` | Updates display label only where interpolated in that context |
| **In data links** | Service and time range parameters on target dashboard | Preserves investigative context; does not alter access permissions |

Current Grafana documentation states that **text input fields in transformations accept variable syntax**, and variables are **interpolated before the transformation executes**. However, not **every control type** in every transformation is a text input: fixed field dropdowns, checkboxes, refId selectors, numeric inputs, or color pickers may behave differently. **Never assume every setting in every transformation accepts `$variable`**; test against the UI and output of your running version.

### Interpolation Does Not "Create a Field"

Suppose a query returns fields `service`, `request_rate`, `error_ratio`, and `p95_seconds`. A variable `kpi_field` set to `error_ratio` can **select that existing field**. It **cannot create** an `error_ratio` field if the query never returned one. If the field was renamed, dropped by an earlier step, or exists only as a label not yet converted to a field, name-based selection will match nothing.

**Core principle:** Use variables to drive a transformation only once you know the **input data frame**, **interpolated variable value**, and **expected output**.

## 2. Ask the Question Before Choosing Variables and Transformations

| User Requirement | Technical Priority | Why |
|---|---|---|
| Pick Environment/Cluster to reduce series from Prometheus | **Variable in source query** | Shrinks queried dataset and avoids mixing environments |
| Switch among Requests/s, HTTP 5xx, and p95 in one table | **Variable in Filter fields by name** | Data already contains all three columns; only visible fields change |
| Show multiple services in one wide Time series | **Variable + Filter fields by name**, if field names actually match | Picks curves already present in results |
| Pick specific log rows from a parsed table | **Filter data by values**, optionally using regex text with a variable | Filters already-returned rows without altering the Loki query |
| Keep only Query A or B results | **Filter data by query refId** via UI-supported selection | RefId differs from field name; do not assume text variable support |
| Compute p95 for the right service and time | **PromQL/histogram or semantically sound query** | Transformations cannot fix a flawed source calculation |
| Prevent users from viewing production | **Grafana/data source/backend permissions** | Variables are not an authorization boundary |

When the goal is **fetching less data at the source**, put selectors in the query first. When the goal is **changing how an already-valid dataset is viewed**, variable-driven transformations offer flexibility.

## 3. Sample Dataset: Service Health

Suppose the backend returns a tabular data frame with explicit field types:

| environment (string) | service (string) | request_rate (number) | error_ratio (number) | p95_seconds (number) | owner (string) |
|---|---|---:|---:|---:|---|
| staging | checkout | 125.7 | 0.024 | 0.82 | commerce |
| staging | payment | 68.2 | 0.004 | 0.24 | payments |
| staging | inventory | 41.0 | 0.000 | 0.12 | supply |
| staging | search | 23.5 | *null* | 0.42 | discovery |
| production | checkout | 180.0 | 0.070 | 1.90 | commerce |
| production | payment | 95.0 | 0.013 | 0.75 | payments |

These are **simulated numbers**, solely for testing transformation logic. `request_rate` is in requests/s; `error_ratio` uses scale 0–1; `p95_seconds` is in **seconds**. `null` is not 0% errors.

We want users to select:

1. **Environment** = staging or production: scopes **source rows**.
2. **KPI field** = request_rate, error_ratio, p95_seconds: controls **displayed columns**.
3. **Focus service** = checkout, payment, inventory, search: optionally selects **rows** of interest, only after clearly defining scope.

### Creating the Dashboard Variables

| Technical Name | Recommended Lab Type | Illustrative Values | Application Layer |
|---|---|---|---|
| `environment` | Custom or verified Query | staging, production | Source query |
| `kpi_field` | **Custom**, Single-value first | request_rate, error_ratio, p95_seconds | Field selection in transformation |
| `focus_service` | Custom/Query from catalog source | checkout, payment, inventory, search | Row filtering or query/legend |

For `kpi_field`, **technical values must match exact field names**; display labels can be friendlier (if the variable type supports Text/Value pairs), yet cannot substitute for exact field matching. Use an approved closed list rather than letting users type arbitrary regex.

**Do not build a roundabout Query variable to list fields** when three fixed fields suffice. A small Custom variable is easier to test and avoids an extra backend query just to ask whether viewers want RPS or p95.

## 4. Standard Approach: Filter Fields by Name with **From Variable**

Per Grafana documentation, **Filter fields by name** offers three selection methods: regex, manual selection, or **From variable**. From variable works well when users directly choose one or more existing fields.

### Steps in the Panel Editor

1. Create or open the **Service Health** panel and select **Table** visualization.
2. Run the query returning Section 3's fields; open **Table view** or **Inspect → Data** to verify field names and types.
3. In dashboard settings, create variable `kpi_field` with values **matching exact numeric field names**: `request_rate`, `error_ratio`, `p95_seconds`.
4. Open **Transformations → Add transformation → Filter fields by name**.
5. Enable **From variable** and select dashboard variable `kpi_field`.
6. Return to the dashboard and switch `kpi_field` across all three choices.
7. Inspect output for each value to confirm the transformation retains the expected field.

**Expected output at the field-selection layer:**

| Selected KPI Field | Expected Retained Numeric Field |
|---|---|
| request_rate | `request_rate` |
| error_ratio | `error_ratio` |
| p95_seconds | `p95_seconds` |
| error_ratio + p95_seconds (if Multi-value enabled) | Both `error_ratio` and `p95_seconds` |

**Limitation to remember:** Selecting `kpi_field` via From variable **does not automatically guarantee** `service` or `Time` is retained. That may be sufficient for a **Stat panel** already filtered to one service in its query; for a **Table** needing an identifier column, explicitly design how `service` is retained as shown next. Check your running version's actual output before concluding.

### When to Choose From Variable

- Learners want an **explicit field-selection list** without writing regex.
- Multiple visualizations on the dashboard share the same dynamic field choice.
- Meaningful business fields are few and stably named.
- Extra fields outside the selection are unnecessary, or another mechanism preserves them.

If `From variable` does not appear, check your Grafana version, transformation type, and editor mode. Do not arbitrarily rename source fields trying to force an unsupported feature to appear.

## 5. Flexible Approach: Regex with a Variable That Also Retains the Service Column

For Tables needing row identifiers, selecting only the KPI **without `service`** strips context from the numbers. An alternative uses **Regular expression** inside Filter fields by name to keep **identifier field + selected field**.

~~~regex
^(service|${kpi_field:regex})$
~~~

Breakdown:

| Component | Effect |
|---|---|
| `^` and `$` | Start/end anchors matching the **entire field name** |
| `service` | Always retains the identifier column |
| `|` | Or |
| `${kpi_field:regex}` | Dashboard variable value interpolated by Grafana in regex format |

### Example with Staging

When the source query already restricts `environment = staging` and `kpi_field=error_ratio`, filter output becomes:

| service | error_ratio |
|---|---:|
| checkout | 0.024 |
| payment | 0.004 |
| inventory | 0.000 |
| search | *null* |

Select `kpi_field=p95_seconds`:

| service | p95_seconds |
|---|---:|
| checkout | 0.82 |
| payment | 0.24 |
| inventory | 0.12 |
| search | 0.42 |

**Row counts do not change** simply because you switched fields. The transformation altered **column count/names**, not which services remain in the table. To both pick KPIs and filter services, add row filtering or query-level filters.

### Conditions to Satisfy

1. The actual data frame must have fields named `service` and `error_ratio`/`p95_seconds`; **do not mistake display labels for internal field names**.
2. Choose **Regular expression** input mode in the transformation. The example only works where that input supports regex syntax and interpolation.
3. If `kpi_field` is Multi-value, verify how `:regex` formats values in your Grafana version; multiple values are usually joined into an alternation group.
4. If using Auto/From variable instead of regex mode, do not paste a regex string into a field-picker box expecting it to work.

**Regex warning:** When field names contain dots, parentheses, or special characters, `:regex` escapes values properly; avoid using `:raw` casually. A Custom all value is not escaped the same way as regular list values; test All explicitly.

## 6. Multi-Value and Include All: Define Scope Explicitly

Start with Single-value for `kpi_field`. Only after verifying accuracy should you enable **Multi-value** and **Include All** if needed.

### Minimal Test Matrix

| KPI Field Selection | Interpolated Regex (Illustrative) | Expected Fields |
|---|---|---|
| request_rate | `^(service|request_rate)$` | service, request_rate |
| error_ratio | `^(service|error_ratio)$` | service, error_ratio |
| error_ratio + p95_seconds | `^(service|(error_ratio|p95_seconds))$` | service, error_ratio, p95_seconds |
| Default All with three values | Alternation matching all three (exact syntax varies by formatter) | service and all three KPI fields |

**Do not assume the interpolated string uses the exact parentheses shown** across every source/version. What matters is testing **the actual resulting field set**, not visually comparing regex strings against a fixed template.

### Why Can `Custom all value = .*` Be Dangerous?

With regex:

~~~regex
^(service|${kpi_field:regex})$
~~~

if All interpolates to `.*`, the expression becomes:

~~~regex
^(service|.*)$
~~~

That matches **every field**, including `owner`, `environment`, or other sensitive fields in the data frame. When All should cover only **the three approved KPIs**, leave **Custom all value blank** so Grafana joins only listed values, and verify output. Never use a broad wildcard for convenience while ignoring side effects.

### Adding a New KPI Later

When the backend adds `saturation_ratio`:

1. Verify the real metric/field exists with accurate units and scale.
2. Add it to the approved `kpi_field` list.
3. Configure field overrides for unit, decimals, and display label.
4. Test Single/Multi/All plus cases where a service lacks that metric.
5. Check other panels reusing the variable; do not assume the new field exists in every query/frame.

## 7. Filtering **Rows** via Variables Differs from Filtering **Columns**

`kpi_field` above controls **columns**. To focus on one or more services, you can:

- Filter **in the source query** via label/WHERE when data is large or scope needs tightening.
- Filter **post-query** via **Filter data by values** when reusing a small tabular result inside the panel.

### Using Filter Data by Values on a String Field

Suppose the Table has a `service` field and you want rows matching `focus_service`. In **Filter data by values**, configure:

~~~text
Filter type: Include
Match: All
Field: service
Condition: Regex
Expression: ^${focus_service:regex}$
~~~

If `focus_service=checkout`, staging results keep only the checkout row. Selecting checkout + payment keeps both. If service names contain dots or regex characters, use `:regex` and verify interpolation instead of unchecked `:raw`.

### `focus_service` Differs from `kpi_field`

| Variable | Target Controlled | Output That Changes |
|---|---|---|
| `kpi_field` | Field names | **Columns**: request_rate / error_ratio / p95_seconds |
| `focus_service` | Values of `service` field | **Rows**: checkout / payment / ... |
| `environment` | Source query filter | **Dataset returned by backend** |

On a data frame containing both staging and production, `service=checkout` retains **both checkout rows across both environments**. Therefore, **never drop the source environment selector** just because you added Filter data by values on service.

### When a Variable Inside a Numeric Input Does Not Work

Learners sometimes want a `latency_limit` variable inside **p95_seconds Greater** than a numeric cutoff. Per docs, variable syntax works in transformation **text inputs**; a numeric comparison control may not accept variable interpolation like a regex box. If your UI/version rejects `${latency_limit}`, do not try to force strings into numeric inputs.

Practical solution: apply the numeric threshold in the **source query** using backend-supported syntax/types, or use a transformation offering an appropriate text input and **verify the result**. Ensure units align and values are constrained; never interpolate raw text into unescaped SQL.

## 8. Source Query Example: Fetching Only the Selected Environment

A **hypothetical** PostgreSQL query on a summary table `service_health_current` with **one row per service/environment**:

~~~sql
SELECT
  service,
  request_rate,
  error_ratio,
  p95_seconds,
  owner
FROM service_health_current
WHERE environment = ${environment:sqlstring}
ORDER BY service;
~~~

`${environment:sqlstring}` in Grafana SQL queries interpolates to a **quoted/escaped string** like `'staging'`. **Do not wrap it in extra single quotes**, which would double-quote it. This table is only an illustrative schema and does not exist in Grafana by default.

Then apply `Filter fields by name` with regex:

~~~regex
^(service|${kpi_field:regex})$
~~~

For example, when Environment=staging and KPI field=error_ratio, the query returns **4 staging rows** and the transformation keeps `service` and `error_ratio`. When Environment=production, only production rows return. You do not need a separate SQL query per KPI.

### When Should You Avoid This Pattern?

- The backend only returns **one** metric efficiently and querying all KPIs at once is expensive.
- Data contains sensitive columns that must never reach viewers; restrict **SELECT at the source** and enforce permissions.
- The table contains millions of rows, overloading panel transformations.
- Metric/label schemas vary across services, making field selection unstable.

In those cases, use **per-KPI queries**, normalized data models, or dedicated dashboards. Variables in transformations do not have to solve every dynamic requirement.

## 9. Prometheus Example: Variable Selecting Service Curves on a Time Series

With Prometheus metrics, `service` usually appears as a **series label**, not a Table `service` column. To use `focus_service` inside Filter fields by name, you may need to **convert labels to fields** first.

Suppose `http_requests_total` has labels `environment`, `service`, and `status`. Hypothetical query:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
~~~

Set legend format by service where supported by the plugin:

~~~text
{{service}}
~~~

**Do not assume** every field after this query is actually named `checkout` or `payment`. Many formats return field `Value` with label `service`. Open **Inspect → Data** to inspect **field names, labels, and display names**.

### Converting Labels to Fields When Needed

In **Transformations → Labels to fields**, if the mode and version support **Value field name = service**, Grafana creates one field per **value of the `service` label**. Illustrative wide output:

| Time | checkout | payment | inventory |
|---|---:|---:|---:|
| 10:20:00 | 120 | 72 | 42 |
| 10:20:30 | 126 | 68 | 41 |
| 10:21:00 | 128 | 69 | 40 |

Then apply regex:

~~~regex
^(Time|${focus_service:regex})$
~~~

Note that the time field may carry a name other than `Time` depending on frame/transform—**substitute the actual field name**. Keep the time field when plotting **Time series**. Picking checkout + payment keeps Time and those two curves, excluding inventory.

**Important:** **Labels to fields** performs an internal merge when reshaping multiple series into a table. If a service runs in multiple clusters, multiple series share the same `service` name; preserve cluster scope in PromQL or aggregate appropriately to avoid merging unrelated workloads. To inspect two clusters separately, keep enough information in field names to distinguish them.

### When to Filter Directly in PromQL

If the dashboard already has `focus_service` and only needs data for selected services, the source query should usually filter directly:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${focus_service:regex}"
    }[$__rate_interval]
  )
)
~~~

Here the backend returns fewer series upfront instead of fetching all series and filtering fields later. This fits production dashboards with many services/instances and nontrivial query cost.

**Practical takeaway:** Variables in transformations fit when you **intentionally reuse a shared dataset already in the panel**, need post-query view switching, or want one shared selector across visualizations. Simply to reduce Prometheus data volume, **label selectors** are more direct.

## 10. Loki and Log Data: Selecting Fields After Parsing

Illustrative JSON log event:

~~~json
{
  "environment": "staging",
  "service": "checkout",
  "level": "error",
  "duration_ms": 950,
  "message": "payment timeout",
  "trace_id": "example-trace-id"
}
~~~

Loki uses matching stream labels to scope queries **at the source**:

~~~logql
{environment="staging",service="checkout"} | json | __error__ = ""
~~~

Loki does not guarantee JSON fields arrive in every data frame shape expected by Table transformations. In Grafana:

1. Open **Explore** to inspect log lines and parsed results.
2. For a Table, choose query formatting or **Extract fields** to unpack the JSON message into `level`, `duration_ms`, `trace_id`, etc.
3. Open **Inspect → Data** to check whether `duration_ms` is numeric or still string.
4. To spotlight a field, apply `Filter fields by name` with a variable holding a **safe pre-approved field list**.
5. To filter **rows by level**, use Filter data by values with supported regex/conditions; for large datasets, prefer LogQL filtering at the source.

### Never Accidentally Drop Investigation Fields

If a user selects only `duration_ms`, Filter fields by name can strip `Time`, `message`, `service`, and `trace_id`. Then:

- Without Time/Service, you cannot tell which event caused the 950 ms latency.
- A Tempo **data link** loses `trace_id` needed to construct the URL.
- Seeing an isolated number provides insufficient context for root-cause analysis.

Therefore, in log Tables define **invariant required fields** (typically Time, Service, Message, or correlation IDs) before enabling dynamic field selection. Write an explicit regex preserving those invariants, or separate **summary panels** from **detail panels**.

### Data Links to Tempo

Having a `trace_id` in a log does not guarantee Tempo holds the trace: it depends on instrumentation, sampling, retention, time range, and permissions. If variable-driven field selection drops `trace_id` or `service`, test live links on real data before handing off the dashboard.

## 11. Using Variables in Other Transformations: Know What Is Supported

Grafana documentation states that **text inputs** in transformations support variable interpolation, which does not mean every variable makes semantic sense in every transformation.

| Transformation | Variable Idea | When Appropriate / Avoid |
|---|---|---|
| **Filter fields by name** | **From variable** or regex `${kpi_field:regex}` | **Primary use case** for dynamic field selection |
| **Filter data by values** | Text regex on service/level names | Works on small data frames; check Include/Exclude, Match all/any |
| **Rename by regex** | Text regex input can use variables if matching configuration | Only for rule-based renaming; verify resulting names |
| **Add field from calculation** | Some text inputs/aliases may interpolate variables | Never assume numeric controls accept variables; set a fixed alias for stable names |
| **Filter data by query refId** | UI picker for query refIds A/B/C | **Do not assume the refId selector is a variable-interpolated text box** unless supported |
| **Group by / Join / Reduce** | Logic depends on fields and frame shapes | Check types, input frames, and schema changes |
| **Config from query results** | Configures units/thresholds from a metadata query | Uses **query result data**, not dashboard variable interpolation |

### Dynamic Alias Issues

Grafana docs for **Add field from calculation** note that using variables in transformations can cause **default aliases to change with variable values**. If downstream transformations, field overrides, or data links match by field name, changing variables can break matchers.

**Solution:** Assign an **explicit, fixed Alias** for any intermediate interface field—such as `selected_kpi`—and show the **selected metric name** in the panel title or description. Never let internal technical field names shift silently whenever viewers pick a different KPI.

### RefId Issues

Queries A/B/C have their own refIds. If a Merge/Join creates a new frame, its refId may change or be auto-generated. **A KPI-selection variable does not automatically become query refId A/B/C.** To control which query result displays, use UI-supported mechanisms rather than trying to inject refIds via text variables without a verified contract.

## 12. Transformation Order: Prerequisite for Dynamic Variables

Grafana applies transformations **in configured order**. Each step's output feeds the next. Consequently, even when variables interpolate cleanly, misordering transformations can still leave a panel blank.

### Sensible Pipeline for a Table

~~~mermaid
flowchart TD
    Q["Source query: valid environment only"] --> J["Join/Merge if multi-query and needed"]
    J --> R["Filter data by values: focus_service (if frontend filtering)"]
    R --> F["Filter fields by name: service + kpi_field"]
    F --> O["Organize fields / field options"]
    O --> T["Table panel"]
~~~

**Why filter rows before filtering fields?** If field filtering strips `service` before Filter data by values checks service names, the row filter loses its target field.

### Sensible Pipeline for Time Series

~~~text
PromQL scoped by environment
  → Labels to fields (Value field name = service, if needed)
  → Filter fields by name (Time + focus_service)
  → Time series with Unit requests/second
~~~

**Why Labels to fields first?** While fields are named `Value` with a `service` label, selecting fields named `checkout` matches nothing; only after converting the `service` label into named fields does the variable control curves properly.

### Pipeline-Breaking Mistakes

| Wrong Order | Possible Consequence | Fix |
|---|---|---|
| Filter fields drops `service` → Filter data by values on service | Missing condition field; rows fail to filter | Swap the two steps |
| Reduce → Filter data by values on original rows | Original rows already aggregated away | Filter before Reduce if selecting raw rows |
| Rename fields → Filter fields using old name | Regex fails to match | Update regex or filter before renaming |
| Filter fields drops `Time` → Time series | No valid time axis | Retain Time in field selection |
| Join/Merge → filter query refId A | RefId may have changed | Filter query before Join, or use supported static refId |
| Pick non-existent KPI field → Organize fields | Panel left without numeric fields | Check data/variables and handle No data |

With multiple queries, **Organize fields by name** usually expects compatible single-query/frame data; Join/Merge may be needed first. Never add a Join casually just because the UI allows it: keys must be exact to prevent row duplication or cross-environment collisions.

## 13. Reading Variable Formats Correctly: `$var`, `${var:regex}`, `${var:raw}`

In Grafana, variables can be written `$name` or `${name}`; extended `${name:format}` controls interpolation formatting.

| Syntax | Purpose | Caveat |
|---|---|---|
| `$kpi_field` | Default formatted value | With Multi-value, formatting depends on context/data source |
| `${kpi_field:regex}` | Formats multiple values as regex with proper escaping | Suited to regex boxes; still test All |
| `${kpi_field:raw}` | Skips data-source-specific escaping/formatting | Fragile when values hold regex metacharacters; use only when fully understood |
| `${environment:sqlstring}` | Quotes/escapes values for compatible SQL | Do not wrap in extra single quotes |
| `${focus_service:csv}` | Comma-separated list for multi-values | **Not regex** and does not make SQL injection-safe |
| `${__all_variables}` | Passes all dashboard variables in supported link features | Not a PromQL macro or transformation filter |

### Do Not Confuse "Display Text" with "Technical Value"

Suppose a variable displays **"HTTP 5xx"** while its value is **`error_ratio`**:

- Filter fields by name needs **`error_ratio`** to match the field.
- Panel title can use friendly text "HTTP 5xx".
- Unit must be **Percent (0.0–1.0)** when the field returns 0.024.

If you accidentally interpolate display text "HTTP 5xx" into a field-matching regex looking for `error_ratio`, filtering finds zero columns. Check **Text/Value** settings on variable types supporting split labels; never guess interpolated strings from dropdown labels.

## 14. Three Common Pitfalls with Variables in Transformations

### 14.1. "Every Time I Switch KPI, the Numbers Change!"

If the query returns three distinct metrics, switching from `p95_seconds` to `error_ratio` **is supposed to change the numbers**—never misread that as "latency dropped from 0.82 to 0.024." Always update **units, panel titles, and descriptions** dynamically or explicitly.

**How to avoid:** With KPIs carrying different units, attach units via **per-field overrides by name**. If a Stat panel renders a single dynamically selected field and all fields share one display name after renaming, verify whether overrides still match and units remain right. Often **three dedicated panels** are clearer than one KPI-switching panel.

### 14.2. "All Displays Unapproved Extra Columns"

If `Custom all value = .*` sits inside a field-selection regex, every column appears—including raw metadata. Keep approved KPI lists and leave Custom all value blank where appropriate; test with extra fields like `debug_payload` present.

### 14.3. "Right Variable Selected, Yet No Data"

Inputs may lack the field, differ in casing, query a different data source, aggregate `service` away, or change schema in an earlier transformation. **Variables do not infer equivalence** between `p95_seconds` and `latency_p95_ms`. Inspect inputs/outputs and align contracts.

## 15. Systematic Checks via Debug Transformation and Inspect

Grafana docs describe the **Debug** button (bug icon) on transformation cards to inspect step **input and output**, alongside an **eye** icon to temporarily disable steps while debugging. Exact UI icons/positions vary by version.

### 10-Step Verification Workflow

1. Write down the **goal**: "When KPI field = error_ratio, Table shows only Service and HTTP 5xx in staging."
2. Record **all variables**: Name, Type, Current value, Multi-value/All, Refresh.
3. Open **Explore/Inspect → Data** to inspect the raw frame: field names, labels, types, rows, time range, query refIds.
4. Run the panel with **transformations temporarily disabled** to confirm source data is sound.
5. Re-enable the first transformation and open **Debug transformation** to inspect input/output.
6. Verify interpolated variable values via preview/field matching; if the editor hides raw interpolated regex, test controlled inputs and compare remaining fields.
7. Repeat for each transformation **in order**, especially after Labels to fields, Merge/Join, and Rename.
8. Test Single/Multi/All; record remaining field/row counts, nulls, and Time.
9. Open **Query inspector** to check queries sent to the data source and latency; this separates **source-side filtering** from **output filtering**, though not every version prints transformation interpolations there.
10. Save, reload, and re-test variable combinations; for provisioning, export configurations from the target version per organizational workflow.

### Input/Output Verification Table

| State | Known Input | Expected Output |
|---|---|---|
| Source environment = staging | 4 rows, fields service/request_rate/error_ratio/p95_seconds/owner | 4 staging rows |
| KPI field = error_ratio | 4 staging rows, 5 fields | 4 rows, 2 fields: service + error_ratio |
| KPI field = p95_seconds | Same input | 4 rows, 2 fields: service + p95_seconds |
| KPI field = error_ratio + p95_seconds | Same input | 4 rows, 3 fields |
| Focus service = checkout | 4 staging rows | 1 checkout row before field filtering |
| Focus service = nonexistent | 4 staging rows | 0 rows; explain No data clearly |

**A test PASSES** only when **results are semantically valid** and no key fields were dropped unexpectedly—not merely when the panel shows no error banner.

## 16. Performance and Permissions: Dynamic Transforms Do Not Replace Sound Queries

### Cost

If the backend returns 100,000 rows and 20 columns and Filter fields by name keeps only 2 columns, most query and network transfer cost **already occurred**. Check Query inspector and backend metrics rather than assuming load shrank because the Table looks narrow.

With hundreds of services in Prometheus, selecting All can pull huge series sets before field filtering; use `service=~"${focus_service:regex}"` **directly in PromQL** when the goal is limiting source scope.

### Permissions

A Custom variable listing only `staging` does not stop users with data source query rights from opening Explore to read production. Likewise, hiding a sensitive field via Filter fields by name **is not redaction**. Data may already have reached the browser or remain accessible via other queries.

To restrict access, enforce **Grafana/data source/backend permissions**, filter sensitive data at the source, and ensure links do not leak secrets or sensitive trace attributes in URLs. Never store passwords, tokens, or internal secrets in dashboard variables.

### Maintainability

When dashboards are managed via provisioning/Git, variables and transformations belong together in **dashboard configuration** and must be reviewed together. Whenever renaming fields, adding services, or upgrading Grafana:

- Review variable selectors and default values.
- Review Filter fields by name/regex, field overrides, and query labels.
- Review transformation order, static refIds if used, units, and Data links.
- Test KPI tables and detail panels under target viewer permissions.
- Sync changes back to the managed config source rather than letting the next deploy overwrite UI edits.

## 17. Common Errors and How to Fix Them

| Symptom | Likely Cause | Fix |
|---|---|---|
| Selecting KPI leaves panel blank | Variable value does not match field name | Inspect → Data; fix Value/matcher |
| Only KPI column remains, service name lost | From variable selected only KPI field | Use regex preserving `service` or adjust layout |
| Selecting All exposes `owner`/`debug_payload` | `Custom all value = .*` matched everything | Remove broad wildcard; use approved list |
| Multi-value shows only one field | Wrong regex interpolation/formatter or editor mode | Use `:regex` inside regex mode; test single and multi |
| KPI `HTTP 5xx` fails to match `error_ratio` | Passed display text instead of value | Separate Text/Value properly and inspect output |
| Filter data by values lacks `service` field | Field removed by earlier step | Reorder steps to keep key until row filtering finishes |
| Time series loses time axis | Filter fields dropped `Time` | Retain Time and plottable numeric fields |
| PromQL has `service` label, no `checkout` field | Series uses `Value` field with `service` label | Use Labels to fields with Value field name, or filter in query |
| Picking p95 still shows percent unit | Field override applies one unit broadly | Override per field; check names after renames |
| Selecting `checkout` shows both staging and prod | Row filter checks service without environment scope | Add environment selector at source |
| Service missing a KPI vanishes from panel | Field absent or null | Distinguish missing vs. zero; inspect raw results |
| Changing variable leaves panel unchanged | Transformation does not reference variable or refresh off | Check name/regex, Save/Reload, debug input/output |
| RefId filter breaks after Merge/Join | RefId changed | Filter before Join or use supported static refId |
| Panel receives huge payload despite two columns | Transformations do not restrict backend queries | Push filters to PromQL/SQL/LogQL when needed |
| Tempo data link lacks trace ID | Field selection dropped correlation key | Retain `trace_id` through link generation; test live links |
| Edits revert after reload | Provisioning/Git overwrote UI changes | Edit and deploy via managed source |
| Dropdown lists deleted field | Custom variable not updated with schema | Update variable list; check Default/All |
| Field-name regex fails to match | Case, spaces, renames, escaping | Anchor `^...$`; check names at exact step |
| Entering variable in threshold Number box fails | Control is not an interpolated text box | Move logic to query or supported config path |

**Short diagnostic sequence:** current variable → interpolated query → raw frames → earlier transformations → regex/From variable → later transformations → field overrides/units → data links → permissions and performance.

## 18. Capstone Lab: Dashboard Switching KPIs by Selection

**Context:** An SRE team wants a staging **Service Health Table** sharing one validated dataset while letting viewers switch displayed KPIs without duplicating panels. If Prometheus/Loki/Tempo are present, optional extensions link signals in the lab environment.

### Part A — Prepare Data and Variables

1. In an accessible data source, confirm a table or data frame with at least `service`, `request_rate`, `error_ratio`, and `p95_seconds` using non-sensitive data. If `service_health_current` does not exist in your live system, use an **equivalent** lab query or dataset—do not assume the illustrative SQL table exists.
2. Record field names, types, units, and row counts in **Inspect → Data**. Staging sample data has **4 rows**.
3. Create `environment` variable for staging/production, wired into the source query per data source syntax.
4. Create Custom variable `kpi_field`: `request_rate`, `error_ratio`, `p95_seconds`. Set Single-value and default `error_ratio`.
5. Create `focus_service` matching the source list; default `checkout`.

### Part B — Test From Variable

6. Create a Table panel and apply Filter fields by name with **From variable = kpi_field**.
7. Cycle through all three values and record remaining fields. Observe whether `service` disappears.
8. Decide: use a KPI-only Stat panel or switch to regex to retain Table identifiers.

### Part C — Test Dynamic Regex and Multi-Value

9. In a lab panel copy, configure Filter fields by name in **Regular expression** mode:

~~~regex
^(service|${kpi_field:regex})$
~~~

10. Select `request_rate`, `error_ratio`, and `p95_seconds` one by one. Verify `service` plus one KPI appear each time.
11. Enable Multi-value and pick `error_ratio + p95_seconds`: expect **3 columns** with proper units.
12. Enable Include All **without** blindly setting Custom all value `.*`. Verify exact retained fields.
13. Add an unlisted `debug_note` field to the lab frame (if possible) and confirm All does not expose it automatically. Never alter data outside authorized lab scope.

### Part D — Combine Row Filtering

14. Add Filter data by values *before* Filter fields by name: Include + Regex on `service` using:

~~~regex
^${focus_service:regex}$
~~~

15. Select `checkout`, `payment`, and both. Check row counts; in the staging sample, expect **1, 1, 2**.
16. Swap the two transformations in a lab copy to observe the breakage, then restore the right order.
17. Test a nonexistent `focus_service`; distinguish **0 rows** from filtering vs. **source query No data**.

### Part E — Extend to Metrics, Logs, and Traces

18. With live Prometheus, write PromQL with environment/service selectors, using `Labels to fields` only when per-service fields are needed.
19. With live Loki, fetch parsed JSON logs; when choosing display fields via variable, **preserve Time, Service, and trace keys** needed for investigation.
20. If Tempo and valid trace IDs exist, test a data link to a trace; record clearly if inaccessible due to sampling, retention, or permissions.
21. Open Query inspector and Debug transformation to verify **where filtering occurs**; roughly compare latency for single-value vs. All.

### Part F — Acceptance and Handover

22. Save and reload the dashboard; test all variable values and confirm transformation order and overrides persist.
23. Switch Environment to production and back to staging; confirm zero cross-environment mixing.
24. Verify units: `error_ratio` as percent (0–1), `p95_seconds` as seconds, `request_rate` as requests/second.
25. If provisioned, commit changes to the managed source configuration within authorized scope and re-verify post-deploy.

### Evidence Submission Table

| Evidence | Acceptance Criterion |
|---|---|
| Input data frame | Lists field names/types/units and source row counts |
| KPI field variable | Values match real field names identically |
| From variable | Retains selected field; notes ID/Time preservation limits |
| Field selection regex | Retains `service` and selected KPI; rejects unlisted fields |
| Multi-value/All | Selects multiple KPIs cleanly without expanding `.*` outside approved list |
| Row filter | Focus service filters rows accurately within scope |
| Transformation order | Filters rows before dropping condition fields; retains Time/IDs as needed |
| Prometheus/Loki (if present) | Distinguishes query variables from transformation variables |
| Numeric formatting | Each KPI uses its right unit without confusing seconds, ms, and percentages |
| Debug | Captures before/after input/output for a transformation |
| Performance/permissions | Does not mistake field hiding for guaranteed load reduction or security |
| Readback | Selections and reload remain accurate |

### Self-Assessment Questions

1. Why does using `$kpi_field` in a transformation not mean Grafana changed the backend query?
2. Distinguish **From variable** from **variable-based regex** in Filter fields by name.
3. When `kpi_field=error_ratio` and you need service names displayed, why must the regex include `service`?
4. With Multi-value selecting `error_ratio + p95_seconds`, how many output fields are expected if `service` is also kept?
5. Why can `Custom all value = .*` expose more fields than intended?
6. Why is a Prometheus label `service="checkout"` not automatically a field named `checkout`?
7. What role does `Labels to fields` play before filtering fields by service?
8. If Filter fields by name removes `Time`, what can happen to a Time series?
9. To filter `checkout` in staging rather than production, what condition must be guaranteed in the query or pipeline?
10. What is the unit of `error_ratio=0.024` if it renders as 2.4%?
11. If selecting `p95_seconds` still renders Percent on the panel, should you fix the variable, query, or field options?
12. When a variable value matches no fields, how do you distinguish query No data from a filter dropping every field?
13. Why is variable interpolation in a numeric input box not guaranteed to behave like a regex text box?
14. Filter fields by name dropped `owner` from the Table. Does that prove the backend did not return `owner`?
15. To reduce Prometheus load, is a PromQL selector or post-query field filtering more appropriate?
16. After Rename/Merge, why can a regex or refId filter stop matching?
17. Why must a Tempo data link be tested with a valid trace ID and proper permissions?
18. On a provisioned dashboard, what must you re-verify after editing variables?

## 19. Operational Dashboard Deployment Checklist

1. **Write the exact goal:** selecting fields, rows, entire queries, or display formatting only?
2. **Pick a valid data source:** verify labels, field types, and units.
3. **Name variables clearly:** technical name, display label, Current value, Single/Multi/All.
4. **Use From variable for explicit field picks**, regex when preserving key/Time fields alongside dynamic KPIs.
5. **Keep approved choice lists:** never open overly broad All wildcards.
6. **Interpolate in context:** `:regex` for regex, `:sqlstring` for SQL; do not mix formatters.
7. **Enforce scope at the source:** prevent unintended mixing across environment/cluster/service.
8. **Order transformations carefully:** fields needed for filters, calculations, and links must survive until used.
9. **Keep units accurate:** requests/s, percent (0–1), and seconds carry distinct semantics.
10. **Handle null and No data cleanly:** never equate missing telemetry with 0 or healthy.
11. **Test every variable state:** Single, Multi, All, nonexistent values, reload, and time range changes.
12. **Debug step by step:** gather evidence of transformation inputs/outputs and source queries.
13. **Measure real load:** frontend filtering does not automatically shrink backend queries.
14. **Never treat hidden fields as security:** restrict data and enforce permissions at the source.
15. **Test cross-signal links:** data links to Loki/Tempo preserve service, time range, and permissions.
16. **Maintain config as code:** if using dashboard JSON/provisioning/Git, update and re-verify variables, transformations, and overrides.

**Key takeaway:** Dashboard variables in transformations work best when they **drive an intentional display change over well-understood data**. Know which fields are selected, what the variable interpolates to, where in the pipeline the transformation runs, and what **remains unchanged** in the source query. A well-built dashboard lets on-call engineers pivot fluidly while preserving accurate units, scope, data integrity, and drilldown paths.

### Official References

- [Grafana — Transform data: Dashboard variables in transformations, Filter fields by name, and Debug](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/).
- [Grafana — Variable syntax and advanced formatting](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/).
- [Grafana — Add variables, Multi-value, and Include All](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/).
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-overrides/).
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
