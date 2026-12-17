# Using Field Overrides by Name, Regular Expression, or Field Type

## 1. Goal: Customize the Right Fields Without Distorting Metrics

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners build Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible datasources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to investigate incidents. Within the **Field Customization** chapter, *field overrides* let you define presentation settings **specifically for one or more fields** without modifying queries or forcing one global format onto every value in a panel.

A summary Table panel for service health might simultaneously include:

- `requests`: count of HTTP responses in the selected window, unit **count**.
- `error_rate_pct`: 5xx error ratio multiplied by 100, unit **% (0–100)**.
- `p95_duration_ms` and `p99_duration_ms`: response durations, unit **milliseconds**.
- `last_seen`: timestamp of the latest event, type **time**, not a throughput number.
- `service`: name of the observed entity, type **string**.

If **Unit = Percent** is placed in panel-wide *Standard options*, the `requests` column gets rendered as percentages; if **Unit = milliseconds** is set globally, `error_rate_pct` is misread. The solution is keeping sensible global defaults and using **Overrides** to target exact fields.

After this lesson, you will be able to:

1. Distinguish among **Standard options**, **Field overrides**, **Transformations**, and changing data inside the query.
2. Create rules matching **exact field name**, **regular expression**, and **data type (field type)**, and know when to use each.
3. Apply overrides for **unit, decimals, display name, thresholds, mappings, color, and visualization-specific options**.
4. Identify risks when **fields are renamed, two queries return identical field names, regexes are too broad, labels change, or multiple overrides target the same field**.
5. Verify in **Explore, Panel Inspect → Data/Query**, and the panel editor to prevent dashboards from looking polished while displaying misleading numbers or units.

> **Version Scope:** Exact menu items, matchers, and editable properties vary across Grafana versions, panel types, and plugins. Examples use common items such as **Overrides → Add field override**, **Fields with name**, **Fields with name matching regex**, and **Fields with type**. Verify exact options in the Grafana version you are running.

## 2. What Is a Field in Grafana and Where Do Overrides Apply?

Query outputs are typically represented in Grafana as **data frames**. Each frame holds **fields** with a data type, name, values, and associated metadata/labels. In a Table-formatted SQL query, fields correspond to columns. In a Prometheus Range query, fields typically include a time field and one or more numeric fields representing series; displayed names may derive from metric/labels or legend configuration.

```mermaid
flowchart LR
    A["Prometheus / Loki / SQL / other sources"] --> B["Query and time range"]
    B --> C["Data frames: fields, types, labels, values"]
    C --> D["Transformations if any"]
    D --> E["Field standard options + overrides"]
    E --> F["Table / Time series / Stat / Gauge"]
    F --> G["Operator reads units, colors, names, and links"]
```

A field override normally changes **presentation settings of the selected field**, such as display style, unit, thresholds, or column title. It **does not**:

- Turn `0.25 seconds` into **250 ms** in source data just by setting *Display name* to "Latency (ms)".
- Fix an error ratio computed with the wrong denominator.
- Synthesize new series when the datasource returns no data.
- Turn a `string` column holding `"12.5"` into a numeric field capable of reliable arithmetic in all contexts.
- Resolve DNS, 401/403, timeout, or datasource permission errors.

Some **Unit formatters** apply scaling during *display*; still, returned values and metric semantics must be verified in Inspect/Explore. Never rely on changing labels/units to mask a missing conversion in the query.

### 2.1. Three Distinct Layers of Change

| Layer | What Does It Change? | Example | When to Use |
| --- | --- | --- | --- |
| **Query / datasource** | Values, sample counts, grouping, formulas, sometimes field names | PromQL `rate()`, SQL `AS error_rate_pct` | Need to change **metric semantics** or grain |
| **Transformations** | Frame structure/values passed to the visualization | `Join by field`, `Reduce`, `Organize fields`, `Convert field type` | Need to join, filter, pivot, or reshape post-query data |
| **Field override** | Display settings for fields matching a rule | Set `ms` on `p95_duration_ms`; color errors on one column | Values are already right, but individual fields need distinct formatting |

All three layers can work together, provided you distinguish **broken data** from **wrong presentation**.

## 3. Two Configuration Scopes: Standard Options and Overrides

In the panel editor, **Standard options** (or general Field options) act as the baseline across fields: Unit, Min/Max, Decimals, Display name, Color scheme, etc., depending on the visualization. **Overrides** create rules targeting a subset of fields chosen via a matcher.

| Setting | Typical Scope | Example |
| --- | --- | --- |
| **Standard options / defaults** | Fields in the panel lacking more specific overrides | Format numbers with `2` decimals by default |
| **Override by name** | Field matching the exact selected name | `error_rate_pct` uses **Percent (0–100)** |
| **Override by regex** | Multiple fields matching a name pattern | `p95_duration_ms` and `p99_duration_ms` share **ms** |
| **Override by type** | Fields of a given type | All numeric fields use 2 decimals if appropriate |

A single field can satisfy **multiple rules**. For example, `error_rate_pct` is numeric, so it matches both a `number` type override and a by-name override for `error_rate_pct`. Inspect **which properties are set**, **rule ordering**, and the rendered panel result to avoid accidental overrides. Avoid designing multiple rules competing over the same property without clear reason.

**Design Principle:** use global defaults for **truly shared traits**; use specific matchers for **meaningful differences**. On a table mixing counts, %, and ms, never apply one **Unit** globally just because everything is numeric.

## 4. Illustrative Dataset: A Multi-Type Table

Suppose a `Checkout fleet overview` dashboard queries PostgreSQL and receives aggregated data for the chosen time range:

| service | requests | errors_5xx | error_rate_pct | p95_duration_ms | p99_duration_ms | last_seen |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| checkout | 4,000 | 120 | 3.00 | 450 | 870 | 14:20:05 |
| catalog | 12,000 | 24 | 0.20 | 95 | 140 | 14:20:08 |
| worker | 500 | 5 | 1.00 | 780 | 1,300 | 14:19:55 |

**Assumptions:** `requests` and `errors_5xx` are **response counts** in the same window, `error_rate_pct` is `100 × errors_5xx / requests`, the two percentiles are milliseconds computed from request events, and `last_seen` is the latest event timestamp. This sample is for exercise use only; real numeric tables must check ingest delay, labels, and timezone.

Expected field types:

| Field | Expected Type | Desired Unit / Display |
| --- | --- | --- |
| `service` | String | Service name; optional data link |
| `requests` | Number | Count; no time unit |
| `errors_5xx` | Number | Count; optional color highlight when high |
| `error_rate_pct` | Number | Percent (0–100), 2 decimal places |
| `p95_duration_ms`, `p99_duration_ms` | Number | Milliseconds; can share a regex |
| `last_seen` | Time | Timestamp in dashboard timezone |

PostgreSQL SQL example producing **stable** field names:

```sql
SELECT
  service,
  COUNT(*) AS requests,
  COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  ) AS errors_5xx,
  ROUND(
    100.0 * COUNT(*) FILTER (
      WHERE status_code BETWEEN 500 AND 599
    ) / NULLIF(COUNT(*), 0),
    2
  ) AS error_rate_pct,
  percentile_cont(0.95) WITHIN GROUP (
    ORDER BY duration_ms
  ) AS p95_duration_ms,
  percentile_cont(0.99) WITHIN GROUP (
    ORDER BY duration_ms
  ) AS p99_duration_ms,
  MAX(event_time) AS last_seen
FROM http_request_events
WHERE $__timeFilter(event_time)
  AND environment = 'prod'
GROUP BY service
ORDER BY errors_5xx DESC, service ASC;
```

Schema `http_request_events(event_time, environment, service, status_code, duration_ms)` is illustrative. With an SQL plugin, choose **Format: Table** when offered by the editor. **`AS` aliases** keep field names stable so overrides do not break when underlying datasource/transformation display names shift.

If SQL returns `duration_ms` as a string because source data is inconsistent, **a number-type override will miss it**; fix the query/cast properly or apply a verified type-conversion transformation. Setting Unit ms does not guarantee fixing a string field.

## 5. Matcher 1: Selecting a Field by Exact Name

**Fields with name** (under the add-override menu) selects a field matching the exact name you specify. It is the **clearest and narrowest** option when field names are controlled.

### 5.1. Example: Error Rate Must Be Percent

In a **Table panel** holding the Section 4 dataset:

1. Open the lab dashboard → panel → **Edit**.
2. Choose visualization **Table** and check preview data.
3. Open **Overrides** → **Add field override**.
4. Select matcher **Fields with name**, choosing `error_rate_pct` (the exact name Grafana receives).
5. Add **Unit = Percent (0–100)** and **Decimals = 2**.
6. Optionally set **Display name** to `5xx error rate (%)`.
7. Verify `requests` and `p95_duration_ms` are **not** converted to percentages.

Expected result: raw `3.00` in `error_rate_pct` renders as **3.00%**; it **does not** mean Grafana divided by 100 or altered the query. If the raw query returns `0.03` instead of `3.00`, select **Percent (0–1)** (if available) or adjust the query to match your team convention.

### 5.2. Example: One Important Field Needs Its Own Thresholds

Create an override targeting `errors_5xx` and add **Color/Thresholds** display options for Table if supported. Coloring by **absolute error count** can be useful, provided thresholds align with the time window and service traffic scale.

Do not apply `errors_5xx` thresholds to `error_rate_pct` as if they shared units. **120 errors over 30 minutes** does not equal **120%**. Apply SLO thresholds specifically to `error_rate_pct` on the verified scale.

### 5.3. When Exact Name Matchers Fall Short

- The query gains `p99_duration_ms` and you want it to share policy with `p95_duration_ms`.
- Each service emits its own field name, e.g., `p95_api_ms`, `p95_worker_ms`.
- A Prometheus query generates display names from labels/legends, so field names vary by selected service.
- Multiple frames from Query A and B share **identical field names** like `Value` or `Time` while needing different units.

Here **regex** or a **query-based** matcher (if supported by your version) fits better. Still, do not jump to broad regexes merely to avoid intentional field naming.

## 6. Matcher 2: Selecting Multiple Fields with Regular Expressions

**Fields with name matching regex** applies identical formatting to **a set of fields following a clear naming convention**.

In our sample table, `p95_duration_ms` and `p99_duration_ms` share milliseconds. You can use:

```text
^p9[59]_duration_ms$
```

Pattern breakdown:

- `^`: start of field name.
- `p9[59]`: matches `p95` or `p99`.
- `_duration_ms`: fixed part of the name.
- `$`: end of field name, preventing unwanted suffixes.

With **Unit = milliseconds**, both fields render in ms. If `p50_duration_ms` is later added, it is **excluded** because the pattern currently selects only p95/p99. To include every `_duration_ms` percentile, define a deliberate new regex and re-check scope rather than assuming everything starting with `p` is a duration.

### 6.1. Useful Regex Examples and Risks

| Illustrative Regex | Fields Matched If Present | Purpose | Risk |
| --- | --- | --- | --- |
| `^p9[59]_duration_ms$` | `p95_duration_ms`, `p99_duration_ms` | Shared ms unit for percentiles | Excludes p50 if added |
| `^.*_duration_ms$` | Any field ending in `_duration_ms` | Apply ms unit to durations | Could capture non-percentile durations; relies on strict convention |
| `^.*_pct$` | `error_rate_pct`, `cpu_usage_pct` | Apply Percent (0–100) if **all** truly use 0–100 | One `_pct` field carrying 0–1 breaks display |
| `^(errors_5xx|requests)$` | `errors_5xx` and `requests` | Shared 0 decimals for counts | Does not automatically distinguish thresholds/meanings of the two counts |
| `.*` | Nearly every field name | Only when intent is crystal clear | Easily alters time, string, and differently unit-ed numeric fields |

**Safety Rule:** prefer **`^...$`** to match conventions strictly; avoid `.*` when unrelated fields must keep their own settings.

Patterns containing `.`, `(`, `)`, `[`, `]`, or `+` in field names require **proper regex escaping** to match literally. For example, `http.requests/s` has a dot that acts as a wildcard unless escaped. Always test against the live field list in preview.

### 6.2. Do You Need Surrounding `/` Slashes?

In Grafana's regex input box, many versions accept **plain pattern strings** (e.g., `^p9[59]_duration_ms$`) without wrapping `/` delimiters used in some programming languages. Syntax and flags depend on the matcher/plugin; use the format accepted by the UI and **inspect which fields actually match** rather than assuming syntax from another tool.

### 6.3. Regex Is a "Field Selection Rule", Not Data Conversion

A regex `^.*_pct$` **does not convert** `0.25` into 25%. It only selects matching field names and attaches Unit/Decimals/Display options. If queries return mixed 0–1 and 0–100 ratios, **never share one regex** to mask the difference; standardize in the query or split into two verified naming groups/matchers.

## 7. Matcher 3: Selecting by Field Type

**Fields with type** selects fields having a specific Grafana data type, such as **Number**, **String**, or **Time** where supported. Type is inferred from datasource outputs and transformations, **not column names**.

Sample table:

| `Fields with type` Matcher | Fields Potentially Selected | Relatively Safe Properties | What to Avoid |
| --- | --- | --- | --- |
| **Number** | `requests`, `errors_5xx`, `error_rate_pct`, `p95_duration_ms`, `p99_duration_ms` | Default decimals, general numeric styles | **Unit = %** across all numeric fields |
| **String** | `service` | Alignment or Table column options if supported | Automatically attaching sensitive links to every string |
| **Time** | `last_seen` or Range query time field | Date/time formatting where supported | Turning timestamps into ms durations or hiding time from Time series |

### 7.1. Using the Number Matcher Selectively

In a table with multi-unit numeric fields, a **Number** type override can set default **Decimals = 2**, followed by specific overrides setting `0` decimals on counts and distinct Units on % and ms.

Even **Decimals = 2** can mislead: integer error counts like `1.00` look extrapolated, while `0.004%` rounds to `0.00%`. Prioritize metric characteristics over superficial visual uniformity.

### 7.2. Never Guess Type from Rendered Display

A field `"120"` returned as a string may look numeric in a table yet **is skipped** by a Number matcher. Conversely, an epoch integer timestamp from the backend may be Number rather than Time. Check **Inspect → Data** for actual fields and types, or adjust the query (`CAST(... AS DOUBLE PRECISION)`/`AS timestamp` per datasource).

When a **Convert field type** transformation runs, type-based matchers may select a different set of fields **post-transformation**. Verify this whenever editing the panel pipeline.

## 8. Choosing a Matcher with a Decision Rule

```mermaid
flowchart TD
    A["Field needs custom configuration"] --> B{"Stable field name and single field?"}
    B -->|"Yes"| C["Fields with name"]
    B -->|"No"| D{"Multiple fields share naming convention?"}
    D -->|"Yes"| E["Fields with name matching regex"]
    D -->|"No"| F{"All fields of same type need shared property?"}
    F -->|"Yes"| G["Fields with type"]
    F -->|"No"| H["Fix query/alias, transformation, or split panel"]
    C --> I["Verify properties, unit, labels"]
    E --> I
    G --> I
    H --> I
    I --> J["Inspect data, test panel, save and reload"]
```

Quick guide:

- **Exact name** to set a specific unit/threshold on `error_rate_pct`.
- **Regex** when `p95_duration_ms` and `p99_duration_ms` share the same nature.
- **Type** when a property genuinely applies to **every Number** or **every String** in the panel.
- **Fix aliases/queries or use another matcher** when names are dynamic, regex cannot isolate the right set, or multiple queries collide on field names.

The aim is not the maximum number of overrides, but **the fewest rules with predictable scope**.

## 9. Ordering and Overlap Across Multiple Overrides

Suppose three rules exist:

1. **Type = Number** → Decimals = 2.
2. **Regex = `^p9[59]_duration_ms$`** → Unit = ms.
3. **Name = `error_rate_pct`** → Unit = Percent (0–100), Decimals = 2.

In Section 4's table, numeric fields match Rule 1, while `p95_duration_ms`/`p99_duration_ms` also match Rule 2 and `error_rate_pct` matches Rule 3. Because different properties are configured, the rule set remains clear.

Problems occur when one field matches two rules **both setting Unit or both adjusting colors**. For instance:

- **Regex `^.*_pct$`** → Unit = Percent (0–100).
- **Name = `cpu_usage_pct`** → Unit = Percent (0–1).

If `cpu_usage_pct` actually holds 0–1 values, these two decisions conflict. Grafana resolves overlapping rules per version configuration/ordering; never rely on vague guesses like "this rule always wins" without checking the panel. **Reduce conflicts** by separating naming conventions or excluding special fields from regexes, then verify the final output in preview and field config.

### 9.1. Re-Verify Specialized Rules After Adding New Fields

Regex `^.*_duration_ms$` matches two latency columns today. Tomorrow the query adds `queue_wait_duration_ms`; the override automatically picks it up. That can be **desirable** if units match, yet p95 latency color thresholds may be wrong for queue wait.

Whenever adding queries/columns, **re-test matchers**; never save and assume existing columns stayed unaffected.

### 9.2. "Matching One Field" Is Not Always "Matching One Series"

In Time series, a Prometheus query can return multiple series from labels. Grafana-generated field names may include **service, instance, region, or legend format**, changing with query mode/transformations. Do not assume a field-name matcher equals selecting a Prometheus label in all scenarios. Identify the exact names matchers inspect **after datasource/transformation normalization**.

## 10. Field Names, Display Names, Aliases, and Labels: Common Confusions

### 10.1. Raw Name and Display Name Are Not Always Identical

An SQL query returns column alias `error_rate_pct`. In the panel, you set **Display name = 5xx rate (%)**. When changing queries, legends, or transformations, the **field name used for matching** and the **name shown in headers/legends** may differ or shift across versions.

**Safe practices:**

1. In **Inspect → Data**, record returned fields and labels.
2. In the override editor, check the list of fields actually offered by **Fields with name**.
3. Attach overrides to the **name recognized by the panel**, verifying in preview that the intended field changes.
4. Avoid chaining "override changes Display name → regex matches renamed text" without verifying execution order in your version.

If field names shift, stabilizing **SQL aliases** or **Prometheus legends** is far more maintainable than writing regexes around arbitrary display strings.

### 10.2. Prometheus: Query A, B, and Series Labels

PromQL computing request rate by service:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

The query returns multiple series differentiated by `service`. Depending on datasource and legend settings, Grafana may generate names like `checkout`, `catalog`, or strings containing metrics/labels. Name or regex matchers can match **unexpected sets** if legend changes from `{{service}}` to another format.

If **all request rates** share `req/s`, setting **Standard options** on a panel containing only request-rate series is simplest. If a panel mixes **request rates** and **p95 latency**, prefer **splitting panels** or organizing clear names/refIds before using overrides. Nice colors cannot fix mixed Y-axes.

### 10.3. Query Ref ID and Colliding Field Names

Two queries in the same panel can both return field `Value`. Matcher **Fields with name = Value** will apply to **multiple fields** without distinguishing Query A (request rate) from Query B (error ratio).

Some Grafana versions offer matchers like **Fields returned by query** targeting a specific query refId (e.g., A/B). When available, it scopes overrides before applying units. Even then, verify scope and precedence; **Fields returned by query** is distinct from the three core matchers focused on in this lesson.

**Recommendation:** assign meaningful series/aliases (`http_requests_per_second`, `http_error_rate_pct`) or split panels by unit rather than overusing `Value`.

## 11. Common Override Properties and Their Boundaries

| Property (Panel-Dependent) | Example | Used For | Cannot Solve |
| --- | --- | --- | --- |
| **Unit** | ms, Percent (0–100), requests/s | Assigning readable display units | Wrong multiplication/division or wrong metric |
| **Decimals** | 0 for count, 2 for % | Controlling displayed rounding | Increasing true data accuracy |
| **Display name** | `5xx error rate (%)` | Readable column/legend labels | Fixing source labels or field names |
| **Color scheme** | From thresholds or fixed | Highlighting valid abnormal signals | Identifying missing/NaN data quality |
| **Thresholds** | Warn when error rate ≥ 5% | Highlighting value zones per policy | Creating Grafana-managed alert rules |
| **Value mappings** | `null` → "No data" if supported | Readable discrete states | Turning no-data into valid measurements |
| **Min/Max** | Gauge 0–100 | Meaningful bar/cell scaling | Guaranteeing backend data stays bounded |
| **Data links** | Service → drilldown dashboard | Transferring investigation context | Guaranteeing matching service/time range |
| **Column alignment / cell type** | Right-align numbers, show count bars | Readable Table layout | Proper sorting/aggregation on wrong types |
| **Axis settings / Line style** | Axes, strokes, fills on Time series | Separating distinct series | Creating trends without a time field |

**Not every property applies to every panel.** Cell display belongs to Table, while line width belongs to Time series. An override only works if the chosen visualization consumes that property.

### 11.1. Unit Must Match the Real Measurement

If `p95_duration_ms=450`, Unit milliseconds fits because raw is already ms. If the source returns `p95_duration_seconds=0.45`, two options are valid: display seconds with Unit seconds, or ensure **explicit conversion** to ms before naming the field `p95_duration_ms`. Never rename Display name to "ms" while leaving raw at 0.45.

For percentages:

- Query returns `0.025` meaning 2.5% → Percent formatter for **0–1**.
- Query returns `2.5` meaning 2.5% → Percent formatter for **0–100**.

Confusing them causes a **100x** distortion while the panel still looks clean. Inspect raw field values and display units together.

### 11.2. Thresholds Do Not Define "No Data"

An override coloring `error_rate_pct >= 5` red only has meaning when the field contains **valid measured numbers**. When queries return no series, `null`, `NaN`, or datasource errors, use explicit **No data / error** handling. Never coerce `null` to `0` to pass green thresholds.

Likewise, **panel thresholds are not alerts**: Grafana-managed alert rules have independent evaluation intervals, no-data/error policies, and notifications—they do not trigger simply because an override paints red.

## 12. Practice 1: Three Matchers on One Table Panel

Practice on an editable dashboard or training copy. If lacking the illustrative PostgreSQL schema, use a datasource providing equivalent fields and meanings. Never edit production provisioning files for exercises.

### Step 1 — Inspect Data Before Customizing

In **Explore**, run the SQL query from Section 4 or equivalent. Verify:

- `service` is string.
- `requests`, `errors_5xx`, `error_rate_pct`, `p95_duration_ms`, `p99_duration_ms` are numbers.
- `last_seen` has valid timezone/timestamp type.
- Checkout ratio = `100 × 120 / 4000 = 3%`; checkout p95 = `450 ms`; catalog count = `12,000`.

### Step 2 — Create Table and Baseline Standard Options

Add a **Table panel** keeping all fields visible. Keep Standard options neutral—default numeric rendering, without forcing % or ms onto all numeric fields.

Check if preview applies any transformation to reorder/hide fields; if so, record **post-transformation field names** before writing matchers.

### Step 3 — Exact-Name Override for Error Rate

Go to **Overrides → Add field override → Fields with name → error_rate_pct**, adding:

- **Unit:** Percent (0–100).
- **Decimals:** 2.
- **Display name:** `5xx rate (%)`.
- **Thresholds:** test breakpoints **1%** and **5%** with demo data; enter `1` and `5` for the 0–100 scale, not 0.01 and 0.05.

Demo thresholds are not production SLOs. If you only want renaming and units initially, omit thresholds first to isolate changes.

### Step 4 — Regex Override for p95/p99

Add a new override with **Fields with name matching regex**, entering:

```text
^p9[59]_duration_ms$
```

Set **Unit = milliseconds** and **Decimals = 0 or 1** as needed. Verify *both* `p95_duration_ms` and `p99_duration_ms` show ms while `requests` stays unchanged. If p95 and p99 need different thresholds, do not share thresholds merely because units match; add separate specific overrides if needed.

### Step 5 — Type Override for Number

Add a **Fields with type = Number** rule and test a non-semantic property such as default decimals. Observe which fields are matched. For Count columns needing integers, create a targeted override `^(requests|errors_5xx)$` with **Decimals = 0**, while **avoiding uncontrolled decimal overlap** and checking the final result.

The goal of this step is seeing **the Number matcher select all numeric fields**, not claiming all numeric fields should share one unit.

### Step 6 — Compare the Three Matchers

Record:

| Field | Exact Name `error_rate_pct` | Regex p95/p99 | Type Number |
| --- | --- | --- | --- |
| `service` | No | No | No |
| `requests` | No | No | **Yes** |
| `errors_5xx` | No | No | **Yes** |
| `error_rate_pct` | **Yes** | No | **Yes** |
| `p95_duration_ms` | No | **Yes** | **Yes** |
| `p99_duration_ms` | No | **Yes** | **Yes** |
| `last_seen` | No | No | No, if Grafana receives type Time |

Where field types deviate from expectations, return to the query/transformations to investigate. Do not tweak matchers to hide wrong field types.

### Step 7 — Panel Readback

Use **Inspect → Data** to compare raw values against formatted display, confirming 3%, 450 ms p95, 870 ms p99, and 4,000 count. **Apply** changes and **Save dashboard** if authorized; reload to verify overrides persisted. For Git/provisioned dashboards, follow source update workflows or use a practice copy.

## 13. Practice 2: Multi-Series Time Series and Labels

In **Time series**, this Prometheus query returns one series per service:

```promql
sum by (service) (
  rate(
    http_requests_total{environment="prod"}[$__rate_interval]
  )
)
```

If every series is **requests/s**, Standard options Unit = **requests/second** may suffice. Still, practice:

1. Format legend by `service` (if supported by the editor). Observe rendered series names.
2. Create an exact-name override, e.g., on the field named `checkout` in your Grafana instance; customize **line width or color** if supported.
3. Create a regex override `^checkout$` targeting that same series name if the field name matches.
4. Change legend format or service variable in the practice copy; check whether the override still matches.
5. In **Inspect → Data**, examine labels/fields and confirm the query did not alter values simply due to line styling.

**Note:** some sources/transformations expose the field name as `Value` with labels instead of just `checkout`. The matcher examples in steps 2/3 apply **only if actual field names match**. Always inspect the field list in the editor rather than treating this illustrative name as a rigid Prometheus rule.

### 13.1. Do Not Use Overrides to "Compare" Quantities with Different Units

If Query A outputs `req/s` and Query B outputs `p95 latency ms` on one Time series, field overrides can assign separate Units and axes. However, strongly consider **splitting panels** or clearly labeling a secondary axis. Overlaying two incompatible quantities on one Y-axis does not become valid solely via colors or legends.

For % error rates, compute numerator/denominator accurately in PromQL:

```promql
100 *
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

Results are valid only when counters/labels exist, service/time windows match, denominator is positive, and missing series are handled properly. An Override Unit = % **never fixes broken division**.

## 14. Field Overrides with Loki, Tempo, and Specialized Visualizations

### 14.1. Loki: Log Lines/s vs. Log Entry Tables

A Loki log query returns **log lines** with timestamp, labels, and message; a LogQL metric query returns numbers:

```logql
sum by (service_name) (
  rate({service_name="checkout"} |= "timeout" [5m])
)
```

This is **log lines/second**, not automatically **failed requests/second**. When plotting LogQL metric results in Time series, units should reflect log lines/s. Overrides by series regex or Number type can adjust decimals/colors, but must never mislabel business units.

When displaying log entries as a **Table** (if supported), a **String** type matcher selects multiple fields such as message, level, and labels. Never attach a data link injecting raw text of **every** string field; that risks leaking sensitive messages or building invalid URLs. Link only verified ID/key fields.

### 14.2. Tempo: Trace ID and Duration Fields Serve Different Roles

Tempo returns trace/span records or search results. In a Table displaying string trace IDs and numeric durations, use overrides to format duration in the right unit or attach trace ID links where supported.

Do not equate **trace duration** with **span duration** or service-wide p95 latency. Fields may share names like `duration` while differing in meaning and unit, making `^duration$` or Type Number too broad. Use explicit query aliases (`trace_duration_ms`, `span_duration_ms`) or separate tables.

Do not convert trace IDs into numbers or assume from field regexes that Tempo captures every request; sampling and search lag can make returned traces differ from total traffic.

## 15. Data Links, Display Names, and Access Permissions

Field overrides can attach **data links** to fields in supported visualizations. For example, a Table's `service` field can open a drilldown dashboard filtered to that service, or a trace ID can open Tempo if datasource and permissions exist.

Before configuring data links:

1. Identify **which exact field carries the link key** (service, region, route, or trace ID).
2. Choose an **exact-name** matcher when only one column should link, avoiding a String matcher hitting every text column.
3. Preserve **time range, environment, namespace, and label context** via Grafana variables supported by your version. Never hardcode service names or static time windows when dashboards use variables.
4. Verify **URL encoding** and variable syntax in preview; labels with `/`, spaces, or special characters must encode safely.
5. Verify **viewer permissions** on target dashboards, Loki/Tempo/Prometheus. Seeing a link does not guarantee datasource access.
6. Never place **API tokens, cookies, personal emails, sensitive IPs, or raw log messages** into shared URLs merely for drilldown convenience.

A regex override selecting multiple fields can accidentally attach **the same data link** to unrelated fields. Prefer **Field with name = service** or another verified specific matcher.

## 16. Overrides in Dashboard JSON and Provisioning

When dashboards are managed via **Git/provisioning**, overrides reside under **`fieldConfig.overrides`** in panel JSON. An **illustrative structural snippet** (not a full dashboard file) looks like:

```json
{
  "fieldConfig": {
    "defaults": {
      "decimals": 2
    },
    "overrides": [
      {
        "matcher": {
          "id": "byName",
          "options": "error_rate_pct"
        },
        "properties": [
          {
            "id": "unit",
            "value": "percent"
          },
          {
            "id": "decimals",
            "value": 2
          }
        ]
      },
      {
        "matcher": {
          "id": "byRegexp",
          "options": "^p9[59]_duration_ms$"
        },
        "properties": [
          {
            "id": "unit",
            "value": "ms"
          }
        ]
      }
    ]
  }
}
```

Identifiers like `byName`, `byRegexp`, and `unit` reflect common structure; exact IDs or values vary by Grafana version, plugin, and export format. **Do not treat snippets as ready-to-deploy configs.** Inspect JSON exported by **your running Grafana version**, test visually, and deploy via review/provisioning workflows.

### 16.1. What to Review in JSON Changes

- Does the name matcher still match after SQL/legend edits?
- Might regex match extra fields returned by new queries?
- Do Unit IDs/threshold values match 0–100 or 0–1 scales?
- Do overrides contain conflicting properties?
- Are internal URLs or tokens exposed in data links?
- Could provisioned dashboards be overwritten on reload?
- Do learners have permission to save directly, or should they work on a copy?

**Do not edit dashboard files outside assigned scope** during this lab. In real systems, maintainers update the Git source of truth and verify after provisioning syncs.

## 17. Troubleshooting: Why Is an Override Not Working as Expected?

| Symptom | Possible Cause | How to Check/Fix |
| --- | --- | --- |
| Override on `error_rate_pct` does nothing | Field renamed by alias/transformations, or matcher targets wrong field | Inspect field list in editor/Inspect; check aliases |
| Regex `^p95_.*$` selects too many fields | Shared prefix across different units | Anchor regex with unit suffix; inspect matched list |
| Regex matches nothing | Pattern/escape error, different field name, labels baked into name | Compare against real names; test known exact pattern |
| Type Number skips `"120"` column | Datasource returns string | CAST in query or use verified Convert field type |
| Both Count and Error rate turn into % | Unit Percent set in Standard options or overly broad Type Number override | Move Unit to specific name/regex matchers |
| `p95_duration_ms` shows `0.45 ms` instead of `450 ms` | Query returns seconds or alias/label is wrong | Verify conversion and field name, not just Unit |
| Both Queries A/B get Unit changed | Both share field name `Value` | Use distinct aliases/legends or query-based matcher |
| Changing Display name breaks another override | Match name vs. display name / evaluation order changed | Check actual panel output; stabilize query aliases |
| Wrong unit appears after new transformation | Transformation altered name or type | Check before/after transformations; update matcher |
| Field matches two rules and shows odd colors | Conflicting properties across rules | Reduce overlap; check order and each property |
| Threshold color shows "green" on No data | Mapping/zero-fill or broken formula | Inspect raw query; distinguish 0 from no-data |
| Time series still shows no lines | Query lacks time/numeric field or was reduced | Inspect DataFrame and query, not just overrides |
| Data link opens wrong service | Link attached to wrong field, variables mis-passed | Inspect generated URL; test labels/time range |
| Config lost after reload | Forgot to Save dashboard or provisioning overwrote it | Check permissions and management source |
| Regex hits new fields after deploy | Naming convention expanded unexpectedly | Review regex on schema/query changes and regression test |

### 17.1. A Controlled Diagnostic Method

When discrepancies occur, do not change multiple properties at once. Follow these steps:

1. Open **Explore** with the original query, time range, and variables.
2. Use **Panel Inspect → Data** to inspect fields, types, labels, values, frame counts, and timestamps.
3. If transformations exist, compare **before and after outputs** if supported, or test on a copy.
4. Temporarily **remove one override** or switch to an exact-name matcher in a practice copy; see if the target field updates properly.
5. Re-introduce regex/type rules step by step and check competing properties.
6. **Save and reload** to ensure durability; if provisioned, update the authorized configuration source.

If the datasource returns **No data/401/timeout**, debug queries/network/permissions first. Field overrides cannot fix those.

## 18. Case Study: One Regex Corrupts Units Across a Dashboard

An SRE team has a checkout health Table with fields:

```text
requests
errors_5xx
error_rate_pct
cpu_usage_pct
p95_duration_ms
p99_duration_ms
```

Initially, both `error_rate_pct` and `cpu_usage_pct` used **0–100** data; a regex override `^.*_pct$` with **Percent (0–100)** rendered accurately. After an exporter update, `cpu_usage_pct` switched to a **0–1 ratio** without renaming the field. The query returned `0.85` for **85%**, yet the table with Percent (0–100) showed `0.85%`.

Viewers thought CPU was idle and deprioritized node checks. **The regex still matched by name accurately**; the flaw was that **naming conventions no longer guaranteed the data scale**.

Investigation steps:

1. In **Inspect → Data**, confirm raw `cpu_usage_pct=0.85` while `error_rate_pct=3.0`.
2. Check backend metric definitions and query formulas (CPU utilization on 0–1 scale).
3. Pick one of two fixes:
   - **Normalize to 0–100 in the query** so `cpu_usage_pct` stays accurate.
   - Or rename the alias to `cpu_usage_ratio`, add an **exact-name** override with Percent (0–1), and narrow `^.*_pct$` to fields genuinely using 0–100.
4. Verify every matched field after the change, not just the two columns at hand.
5. Save the dashboard per permissions/Git and re-test against a real high-CPU scenario.

**Lesson Learned:** overrides do not "understand" what a field name means. A regex can be syntactically right yet **semantically wrong** if upstream units/scales change. Manage **metric definitions and field naming conventions** as a dashboard contract.

## 19. Comprehensive Lab Exercise and Acceptance Criteria

Build a Table and a Time series from authorized Prometheus/SQL data:

### Task A — Multi-Unit Table

1. Display `service, requests, errors_5xx, error_rate_pct, p95_duration_ms, p99_duration_ms, last_seen`.
2. Set exact-name override on `error_rate_pct` → Percent (0–100), 2 decimals.
3. Set regex override `^p9[59]_duration_ms$` → ms.
4. Use **Number** matcher for a sensible shared property; explain why you should not apply one global Unit to all numeric fields.
5. Temporarily rename `p99_duration_ms` to `p99_seconds` in a **practice query** and explain why the regex stops matching; restore the standard name/definition.

### Task B — Time Series and Labels

1. Run a PromQL request-rate query by `service`; plot only `req/s`.
2. Add a name/regex override highlighting one service via line style if supported.
3. Change variables or legend format and check if the rule still matches the right series.
4. Open Inspect/Explore to prove **raw request rates did not change** just from styling changes.

### Task C — Investigating an Anomaly

1. A panel shows `CPU = 0.85%` while raw telemetry is ratio `0.85`.
2. Identify which matcher applies Percent (0–100), recording field type, name, and raw unit.
3. Fix the query/alias or override to match the scale and prove output is **85%**, not **0.85%**.
4. Explain why setting a red threshold at 80 **makes no sense** when the field is a 0–1 ratio unless scales align.

### Acceptance Criteria

| Check | Expected Result |
| --- | --- |
| Table has at least two fields with different units | Percent/ms are not forced across all numbers |
| Exact-name matcher | Affects only the intended field |
| Regex matcher | Selects the intended group without leaking to out-of-scope fields |
| Type matcher | Targets actual types; avoids mis-selecting time/string |
| Units | Raw `3.0` error rate renders `3%`; raw `450` p95 renders `450 ms` |
| Transformations and labels | Post-transform structure verified to prevent broken matches after renames |
| Data links and permissions | No tokens/sensitive raw IDs exposed; opens right context |
| Configuration readback | After Save/reload, panel retains matchers/units and is not overwritten by provisioning |

## 20. Checklist and Self-Assessment Questions

Before finishing a panel with field overrides, verify:

- [ ] Do I know that **the query returns accurate values, units, scales, labels, and time range**?
- [ ] Have I distinguished **Standard options**, **Overrides**, and **Transformations**?
- [ ] Did I use **by name** when a specific field has a stable alias?
- [ ] Did I use **by regex** only when fields share a reliable naming convention and a narrow pattern?
- [ ] Did I use **by type** only when a property genuinely suits every field of that type?
- [ ] Did I check whether regex matches unexpected fields or misses new fields?
- [ ] Have I checked for **rule conflicts**, especially Unit, Decimals, Thresholds, and Color?
- [ ] Do I know how **raw values** differ from **formatted values**, especially 0–1 ratios vs. 0–100 percents?
- [ ] Did I avoid using overrides to hide **No data, null, NaN, query errors, or missing series**?
- [ ] Can I explain matcher behavior when **two queries share `Value`** or legends change?
- [ ] Did I use **Explore/Inspect** to verify field types, labels, timestamps, and transformations?
- [ ] Do data links pass valid keys, time ranges, and permissions without leaking sensitive data?
- [ ] Was the dashboard **Saved/reloaded** or updated in provisioning per permissions?

**Question 1 — Matchers:** Given fields `requests`, `errors_5xx`, `error_rate_pct`, `p95_duration_ms`, and `p99_duration_ms`, pick suitable matchers to apply **ms only to the two percentiles** and **% only to the error rate**. Explain why using Type Number with Unit = ms is wrong.

**Question 2 — Regex:** Regex `^.*_pct$` selects `error_rate_pct` and `cpu_usage_pct`. If the second field unexpectedly switches from 0–100 to 0–1 while keeping its name, what display error occurs? Give two verifiable fixes.

**Question 3 — Name Collision:** Query A returns `Value` = req/s, Query B returns `Value` = %. Why does exact-name matcher `Value` fail to distinguish the two queries reliably? How would you design field names/panels or matchers instead?

**Question 4 — Type:** A field `last_seen` displays timestamps, yet Inspect shows type number (epoch milliseconds). To make a Time-type matcher select it, what must you check/fix? Why is setting Display name to "Last seen" insufficient?

**Question 5 — Incident:** After adding a `Reduce` transformation, `p95_duration_ms` fields disappear from a Time series panel. Outline a workflow from Explore → Inspect → transformations → overrides to distinguish missing fields/time series from an unmatched regex.

**Key Takeaway:** **Field overrides are only trustworthy when matchers select the right fields.** Match by **name** for precision, by **regex** for groups with stable naming conventions, and by **type** for genuinely shared properties. Values, units, denominators, and time must be verified at the query/data frame first; colors, names, and formatting are strictly the final presentation layer.
