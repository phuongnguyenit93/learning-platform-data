# Verifying Overrides After Field Renames or Transformations

A Grafana panel accurately displays HTTP 5xx ratio: the **error (%)** curve carries a percent unit, turns red above threshold, and links to Loki logs. Later, the dashboard author adds a **Rename by regex** transformation to rename `Value` to `5xx ratio`. Queries still run and points still plot, yet the next day on-call discovers the error curve is rendered as **requests/second**, thresholds stopped applying, and the data link vanished.

This is an easy-to-miss bug: **field overrides** bind to data fields identified by a criterion (matcher). When queries, labels, field names, or transformations change, that criterion can **stop matching**, **match too broadly**, or hit **a field with different semantics**. Everything still looks "plausible", yet units, axes, colors, thresholds, value mappings, or links are silently wrong.

This lesson belongs to the **Field Customization** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Learners design Grafana dashboards using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to query and visualize metrics, logs, and traces from **Prometheus, Loki, Tempo**, or compatible sources. The goal here is not memorizing UI clicks, but **establishing a regression-check workflow for field overrides after any change that alters data frame structure**.

> **Core Principle:** An override is valid only when **its matcher still hits the exact target field** and **the applied properties still match that field's semantics and unit**. Right display name alone is not enough; nice colors are not enough; a query returning data is not enough.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish among **raw data-source fields**, **post-transformation fields**, **display names**, and **field override matchers**.
2. Identify common field selection methods: **by name**, **by regular expression**, **by field type**, **by query**, and other matchers supported by their version.
3. Anticipate risks when adding **Organize fields by name, Rename by regex, Labels to fields, Join by field, Group by, Reduce, Add field from calculation**, and **Convert field type**.
4. Verify overrides across **units, decimals, min/max, axes, thresholds, value mappings, colors, and links** rather than looking solely at names.
5. Use **Explore, Inspect → Data, Query inspector**, the panel editor, and dashboard JSON to trace bugs.
6. Design narrow, maintainable matchers that survive label/variable changes without misapplying across unrelated series.
7. Sign off after Save, reload, and provisioning—including testing under Viewer permissions.

## 2. What Is an Override and Which Layer Does It Target?

A Grafana **data frame** typically holds **fields**, each with a name, type, value array, and optional labels, config, or metadata. For example, a Prometheus query returns:

| Logical Field/Series | Labels | Type | Sample Values |
|---|---|---|---|
| `Time` | — | time | 10:00, 10:01, 10:02 |
| `Value` | `service=checkout` | number | 52, 54, 57 |
| `Value` | `service=payment` | number | 30, 29, 34 |

Two numeric fields both named `Value` are still distinguished by **labels**. A transformation can pivot them into columns:

| Time | checkout_rps | payment_rps |
|---|---:|---:|
| 10:00 | 52 | 30 |
| 10:01 | 54 | 29 |
| 10:02 | 57 | 34 |

**Field overrides** apply presentation configs to fields satisfying a chosen **matcher**. Depending on visualization and version, they can configure:

- **Unit**, decimal places, display name, no-value text.
- **Min/Max**, axis placement, axis scale, line style, line width, fill opacity.
- **Thresholds**, color scheme, value mappings.
- **Data links**, actions, or panel-specific settings.
- Showing/hiding or ordering certain fields, depending on visualization type.

**Overrides do not alter raw data in Prometheus/Loki/Tempo.** For example, setting unit "milliseconds" does not turn a value measured in **seconds** into raw ms measurements; Grafana merely formats according to the declared unit. If query calculations or raw units are wrong, fix the query or apply an explicit transformation conversion.

### 2.1. Inspection Flow Diagram

```mermaid
flowchart TD
    A["Data source: Prometheus / Loki / Tempo / compatible"] --> B["Queries A, B... and raw data frames"]
    B --> C["Transformations in order"]
    C --> D["Final fields: name, type, labels, values"]
    D --> E["Each override's matcher"]
    E --> F{"Which fields match?"}
    F -->|Right field| G["Unit / threshold / axis / color / data links"]
    F -->|No match| H["Falls back to defaults or another override"]
    F -->|Wrong/multiple fields| I["Wrong color/unit/link"]
    G --> J["Panel renders"]
    H --> J
    I --> J
    J --> K["Inspect Data + Editor + Readback"]
    K --> E
```

This illustrates the **logical verification flow**. Details of config ordering and field-name display vary across versions and plugins, so always verify on the actual dashboard. The key point is that **transformations alter the fields handed to matchers**, while defaults/overrides govern how those fields render.

### 2.2. Defaults and Overrides

| Configuration Layer | Expected Scope | Example |
|---|---|---|
| **Standard options / Defaults** | Fields not overridden by a specific rule | Default unit `short`, 2 decimals |
| **Override 1** | Fields matching matcher #1 | `http_5xx_ratio_pct` → Percent (0–100) |
| **Override 2** | Fields matching matcher #2 | `latency_seconds` → Duration seconds |
| **Panel-specific options** | Visualization behavior | Tooltips, legends, Time series styling |

One field can satisfy multiple matchers. Whenever multiple overrides set **the same property**, check **effective precedence/order in your running Grafana version** rather than assuming fixed rules. Maintainable dashboards keep matchers **minimal in overlap**, or clearly document intentional layering.

## 3. Four Naming Layers Commonly Confused

A single metric curve can pass through four names:

1. **Source series/field name:** e.g., a Prometheus series carrying `service="checkout"` and field name `Value`.
2. **Post-transformation name:** `checkout_rps`, produced by Labels to fields or Rename by regex.
3. **Display name:** `Checkout • RPS`, shown by Grafana in legends, tooltips, or Tables.
4. **Matcher name/condition:** e.g., matching `checkout_rps` or regex `^checkout_.*$`.

Never assume **changing Display name** equals **renaming the field inside the data frame**. Depending on matcher and version, display names may be treated separately from internal field names. After any rename, inspect **which exact fields each matcher hits** in Grafana's editor/preview.

### 3.1. Example: One Metric Curve, Many Names

Suppose Query A is:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production"
    }[$__rate_interval]
  )
)
```

For service `checkout`:

| Stage | Name or Identifier | What Must Be Checked |
|---|---|---|
| Prometheus result | Metric value with label `service=checkout` | Labels / series identity |
| After Labels to fields | May become field `checkout` depending on config | Post-transformation field name and shape |
| After Rename by regex | `checkout_rps` | Is the final name truly as expected? |
| After Display name override | `Checkout requests/s` | Is the displayed name accurate? |
| Legacy override matcher | `Value` or old series name | Does it still match the final field? |

An old **by name** matcher can stop matching after a transformation; a broad regex can accidentally grab `checkout_errors_pct`. Guess nothing—read real data and previews.

## 4. Choosing Matchers Based on Field Stability

In Grafana's UI, **Overrides → Add field override → Fields with ...** offers field matchers. Exact names and availability depend on version and visualization.

| Common Matcher | Selects By | When Helpful | Risk After Refactor |
|---|---|---|---|
| **Fields with name** | Exact field name | One field with stable identity | Rename or labels alter name |
| **Fields with name matching regex** | Regular expression | Group of fields with strict naming convention | Overly broad regex grabs new fields |
| **Fields with type** | Type like numeric/string/time (if supported) | Shared formatting across same-type group | Hits all numeric fields despite mixed units |
| **Fields returned by query** | Query/ref ID like `A`, `B` when supported | Separates fields by originating query | Merge/join/reduce can obscure provenance/ref ID |
| **Other matchers** | Plugin/version capabilities | Specialized cases | Must check version docs and test directly |

### 4.1. Name Matcher: Precise but Brittle on Renames

Example:

```text
Matcher: Fields with name = checkout_errors_pct
Property: Unit = Percent (0–100)
Property: Thresholds = 1, 5
```

If a transformation renames the field to `checkout_error_ratio_pct`, the old matcher fails. The panel silently reverts to default unit or inherits another override.

Set matchers using **verified final names**, never guessed names.

### 4.2. Regex: Deliberate and Tightly Scoped

An illustrative regex targeting strictly two checkout percentage fields:

```regex
^checkout_(error_ratio|availability)_pct$
```

This avoids matching `checkout_requests_per_second` or `checkout_latency_seconds`. `^` and `$` anchor the entire name to the convention.

Overly broad regex:

```regex
checkout
```

matches everything containing "checkout"—traffic, latency, errors, and future fields. If the override sets Unit Percent, newly added fields get wrong units.

**Treat regex as a naming contract**, not a gamble to "hit at least one field". After every schema edit, verify both **fields that must match** and **fields that must not match**.

### 4.3. Type Matchers Do Not Solve Unit Differences

`requests_per_second`, `latency_seconds`, `error_ratio_pct`, and `memory_bytes` are all **numbers**. An override "All numeric fields → Unit Percent" corrupts the three non-percentage fields.

Type matchers work for shared non-semantic traits like decimals on a known group, never for **unit-specific semantics** like Unit, SLO thresholds, or data links.

### 4.4. Query/Ref ID Matchers: Stable in Some Cases, Fragile Across Transforms

If Query A returns throughput and Query B returns error ratio, **Fields returned by query B** styles Query B's series even as service names change dynamically with variables.

However, verify:

- Does Query B emit **one or multiple field types** with differing units?
- Do **Join by field / Merge / Group by / Reduce** preserve query provenance in the way the matcher expects?
- Did Query B's Ref ID shift from `B` to `C` while editing queries?
- Was a new Query B added, or was B split into expressions?

If you cannot prove the matcher still targets the right fields post-transformation, switch matchers or reorganize queries/panels.

## 5. Transformations That Commonly Break Overrides

Transformations modify **shape**, **field names**, **field types**, **labels**, or **frame counts**. Every one of those can disrupt matchers.

| Transformation | Common Change | Override to Re-Verify |
|---|---|---|
| **Organize fields by name** | Renames, hides, or reorders fields | By-name matchers, link/legend names, hidden fields |
| **Rename by regex** | Renames fields by pattern | By-name/by-regex matchers and post-rename names |
| **Labels to fields** | Turns labels into columns or regroups series | Name matchers, generated field types, service labels |
| **Join by field** | Combines multiple data frames by key | Colliding numeric names, provenance, post-join nulls |
| **Merge series/tables** | Combines compatible frames | Merged or renamed fields |
| **Group by** | Groups rows and computes new aggregations | New field names, units/thresholds of aggregates |
| **Reduce** | Collapses time series into summary values | Last/Mean/Max, field names, and display style |
| **Add field from calculation** | Creates a new numeric field | Unit, denominator, thresholds, new field matchers |
| **Convert field type** | Converts number/string/time/boolean | By-type matchers, threshold/data-link support |
| **Filter fields by name** | Drops selected fields | Orphaned overrides or accidental matches on remaining fields |
| **Partition by values** | Splits frames by categorical values | Display names, labels, series counts, and matchers |
| **Prepare time series** | Changes wide/long/multi-frame layouts | Series names/labels and override targets |

Exact option names vary across Grafana versions, and not every transformation fits every frame shape. Always inspect **data and field identities after the final step**, rather than guessing from transformation names.

### 5.1. Example: Rename by Regex Orphans an Override

Initially, a panel has field:

```text
checkout_error_ratio_pct
```

Old matcher:

```text
Fields with name = checkout_error_ratio_pct
Unit = Percent (0–100)
Thresholds = 1, 5
```

After a transformation renames it to:

```text
checkout_5xx_pct
```

Matching the old name **leaves the new field un-overridden**. The query still plots numbers; if the default unit is `short`, viewers see `2.4` instead of `2.4%` and may not notice the missing unit.

The fix is checking the **final field name**, updating the matcher accurately, or standardizing transformations to keep stable IDs/names per requirements.

### 5.2. Example: Labels to Fields Turns Labels into Columns

Before transformation:

| Time | Value | Labels |
|---|---:|---|
| 10:00 | 40 | `service=checkout` |
| 10:00 | 18 | `service=payment` |

After moving labels to fields, output may look like:

| Time | checkout | payment |
|---|---:|---:|
| 10:00 | 40 | 18 |

An override targeting `Value` no longer describes the two new columns. Adding a `.*` regex override to "save" the config risks hitting `Time` or unrelated numeric fields added later.

Safe steps:

1. Check exact field names after Labels to fields.
2. Pick a matcher tight enough for the intended group.
3. If columns share identical units and thresholds, use a controlled rename pattern like `^rps_(checkout|payment)$`.
4. If service names are dynamic, consider query-based matchers or splitting panels by quantity rather than hardcoding changing service lists.
5. Test adding **a new service** to confirm overrides still apply properly.

### 5.3. Join by Field Causes Name Collisions or Lost Provenance

Suppose Query A returns `requests_per_second` and Query B returns `errors_per_second`. Joining on `Time` or `service` can yield multiple numeric fields or auto-suffixed names to avoid collisions.

If both original queries emitted fields named `Value`, the transformation creates new names, leaving `by name = Value` ambiguous or unmatched.

Verify:

- Do join keys match in **type** and **values**?
- Do mismatched timestamps produce nulls?
- Post-join, which field is **requests** and which is **errors**?
- Did a 1-to-N join duplicate rows/values?
- Can query-based matchers still identify Ref ID/source metadata?
- Did a new field receive the wrong unit or data link?

**Fix broken joins before fixing matchers.** If frames drop rows or duplicate counts, recoloring only hides the bug.

### 5.4. Reduce Changes the Statistical Question

A Time series holds minute-by-minute `error_ratio_pct`. After **Reduce → Last**, the field represents the **final value**; after **Reduce → Max**, the **highest peak**; after **Reduce → Mean**, the **average of queried points**.

All three render as a Stat, yet they answer different questions. If a 5% threshold was designed for **current state**, switching to Max leaves the Stat red from an earlier spike even after recovery. A matching matcher is **not enough**: the reduction must fit operational intent.

### 5.5. Add Field from Calculation Creates a Field Needing New Semantics

Suppose two rate fields exist:

- `requests_per_second`: requests/s.
- `errors_per_second`: errors/s.

Computed field:

\[
\text{error ratio (\%)}=100\times\frac{\text{errors per second}}{\text{requests per second}}
\]

The new field must receive **Percent (0–100)** instead of inheriting req/s. If a broad regex previously matched every field containing `per_second`, careless naming could give the calculated field the wrong unit.

Verify: non-zero denominator; matching time windows, populations, and labels on both rates; missing data never turned into 0% automatically.

### 5.6. Convert Field Type Shifts What Type Matchers Target

An SQL `latency_ms` column arrives as string `"120"`. After Convert field type → Numeric, an override `Fields with type = number` starts matching it when it didn't before. If that override sets Unit Percent, latency turns into "120%" silently.

If conversion fails on `"N/A"` or `"120 ms"`, values become null; inspect Inspect Data for parse failures rather than reading null as zero latency.

## 6. Verifying an Override Requires Two Independent Tests

Sign off every override against **two questions**:

**Question A: Did the matcher select the right fields?**

- Are all target fields matched?
- Are any unrelated fields matched by mistake?
- Do post-transformation field names/types/labels match expectations?
- When adding a service or changing variables, does the matched set update as intended?

**Question B: Are the properties applied to those fields still valid?**

- Does Unit match the query's raw unit?
- Do Thresholds match 0–1, 0–100, seconds/ms, or bytes/GiB?
- Do Value mappings fit actual state or HTTP status semantics?
- Do Data links/URLs pass valid fields and labels?
- Do axis placement and scale avoid distorted comparisons?
- Does Color scheme render thresholds/value mappings as intended?

An override **hitting the wrong field** is a matcher bug. An override **hitting the right field with the wrong unit** is a config/semantic bug. Catch both separately.

### 6.1. Before/After Transformation Verification Matrix

Example dashboard `Checkout Operations`:

| Property | Before Change | Expected After Change | What to Test |
|---|---|---|---|
| Traffic field | `Value {service=checkout}` | `checkout_rps` | Has unit req/s |
| Error ratio field | Query B `Value {service=checkout}` | `checkout_5xx_pct` | Has unit Percent (0–100) |
| Error threshold | 1% and 5% on Query B | 1 and 5 on 0–100 field | Right colors at boundaries |
| Latency field | `duration_seconds` | `checkout_latency_s` | Unit seconds, thresholds in seconds |
| Log data link | Links to Loki by service/time | Still receives checkout/time | Opens Explore with exact filter |
| Trace link | Trace ID from log/derived field | Link appears only for real trace_id | No broken URLs or leaked tokens |
| Panel render | 3-metric Time series | Same semantics, clear names | No wrong axes/units |
| Metadata | Clear Query A/B provenance | Traceability preserved | Inspect and JSON align |

Results must be verified **against real data or an approved test environment**, not a screenshot of an empty panel.

## 7. Prometheus Example: RPS and HTTP 5xx Ratio

Suppose the app instruments counter `http_server_requests_total` with `service`, `status`, `environment` (illustrative metric/label names; substitute real metrics).

**Query A — throughput (requests/s):**

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      service=~"$service"
    }[$__rate_interval]
  )
)
```

**Query B — HTTP 5xx ratio (%):**

```promql
100 *
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      service=~"$service",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      service=~"$service"
    }[$__rate_interval]
  )
)
```

Notes:

- Variable `$service` must exist with regex/multi-select interpolation matching dashboard configuration.
- Query B returns **0–100** when denominator and labels are valid. Without 5xx series or traffic, output may be empty/undefined; never substitute 0 by default.
- Shared labels/windows keep curves aligned, yet Query A and B still carry **different units**.
- When sharing one panel for RPS and error ratio, use **explicitly labeled dual Y-axes** or split into two panels to avoid misreading.

### 7.1. Query Override Before Transformation

Logical setup:

```text
Query A: throughput
Override A: Fields returned by query A -> Unit req/s

Query B: error ratio
Override B: Fields returned by query B -> Unit Percent (0–100)
Override B: Threshold 1, 5
```

This stays maintainable as services change, **provided** your Grafana version supports query matchers and post-transformation outputs retain query provenance.

### 7.2. After Transformations Create Named Fields

Suppose transformations emit fields:

```text
checkout_rps
payment_rps
checkout_5xx_pct
payment_5xx_pct
```

Use naming-convention matchers:

```regex
^.+_rps$
```

for **requests/s** throughput fields, and:

```regex
^.+_5xx_pct$
```

for **Percent (0–100)** and thresholds on error ratio fields.

**Safe only when** final field names reliably carry those suffixes, no unrelated field reuses them with another meaning, and the regex matcher works as expected. `^.+_rps$` breaks if a misnamed `logs_rps` or non-request metric appears later.

### 7.3. Testing Dynamic Service Additions

When dashboard variable `$service` supports multi-select:

1. Select only `checkout`.
2. Select only `payment`.
3. Select both.
4. Select *All* if available.
5. Check names/units/thresholds of every field each time.

This catches matchers that **work only for one fixed service** and break on new series. Also test changing labels or a service with zero data in the window.

## 8. Loki Example: Log Lines, Log Counts, and Field Links

Loki produces two distinct output types: **log lines** vs. numeric **metric queries**.

### 8.1. Log Queries and Derived Fields

Example log query:

```logql
{service_name="checkout"} |= "timeout"
```

Log entries may hold `timestamp`, `message`, `level`, `trace_id`. A **derived field** or data link can use `trace_id` to open Tempo if configured in the data source/panel and parsed cleanly.

If a transformation renames or drops `trace_id`, links referencing the old field break. Still, seeing a link icon in UI does not prove it opens the right trace. Test:

1. Verify `trace_id` exists in the data frame/log details.
2. Check field name after parsing/renaming.
3. Check the URL variable or field reference used by the link.
4. Open as an authorized user and verify matching trace/time range/tenant.

**Data links and derived fields live at different layers.** Never assume every Loki link is a panel override. Identify whether a link is a **data source derived field** or **panel field config** before editing.

### 8.2. Loki Metric Queries Have Their Own Units

Count timeout log lines over 5 minutes:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

Unit is **log lines in a 5-minute window**, not requests/s. Rate in logs/second:

```logql
sum by (service_name) (
  rate(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

Changing `count_over_time()` to `rate()` while leaving an override with unit "logs/5m" or 5-minute count thresholds miscalculates display even though the field name never changed.

**Changing an expression without changing the field name can still invalidate override semantics.** Always check **query units** alongside matchers.

### 8.3. Never Force Log Text into Metrics via Overrides

A string `message` field does not become a numeric metric by setting Unit "Count". To plot error counts over time, use a LogQL metric query or proper counting pipeline. Field overrides cannot reshape log frames into meaningful numeric series.

## 9. Tempo Example: Trace Field Changes and Data Links

Tempo returns specialized trace/span structures. Trace view fields do not automatically behave like numeric Time series fields.

Scenario:

- A Table panel has `trace_id`, `service_name`, `duration_ms` from a trace query.
- An override sets `duration_ms` to unit milliseconds.
- Another override builds a Tempo data link on `trace_id`.
- After a transformation, `trace_id` is renamed to `traceID`, and `duration_ms` is renamed to `duration_s` and divided by 1,000.

What must be updated:

| Item | Before | After | Check |
|---|---|---|---|
| Duration field | `duration_ms`, ms values | `duration_s`, seconds values | Unit seconds and converted thresholds |
| Link matcher | Field `trace_id` | Likely `traceID` | Matcher hits? URL variable right? |
| Display name | `Duration (ms)` | `Duration` or `Duration (s)` | No misleading label |
| Trace context | `service_name`, `trace_id` | May change/drop after Join/Reduce | Link passes exact ID? |
| Field type | String ID, number duration | Types intact? | Never parse ID as number |

Renaming `duration_ms` to `duration_s` **does not divide values by 1,000**. If `duration_s` still holds 420, viewers read 420 seconds instead of 420 ms. Verify real values and units in Inspect Data.

**Warning:** trace IDs are string identifiers, not numeric measures; never convert them to Numeric merely because they hold digits/hex. Derived trace ID fields must preserve exact formatting without stripping leading zeros, altering casing improperly, or truncating.

## 10. Override Properties to Re-Check After Renames/Transforms

### 10.1. Unit and Decimals

| Raw Value | Appropriate Unit | Common Mistake |
|---|---|---|
| `0.125` seconds | Seconds (duration), can display 125 ms | Setting `ms` while value stays 0.125 s |
| `125` milliseconds | Milliseconds | Setting Seconds without converting value |
| `0.8` representing 80% | Percent (0–1) | Using Percent (0–100) showing 0.8% |
| `80` representing 80% | Percent (0–100) | Using Percent (0–1) showing 8,000% |
| `1073741824` bytes | Bytes | Setting GiB as if already converted while raw is bytes |
| `42` requests/second | Requests/s | Getting Percent from accidental regex match |

Decimals only control display digits; they never restore precision lost during upstream query/aggregation rounding. Near thresholds, inspect raw values and comparison logic instead of rounded tooltip text.

### 10.2. Thresholds and Min/Max

An error ratio field is converted from **0–1** to **0–100** via `* 100`. If the previous 5% threshold was **0.05**, update it to **5** post-transformation (in Absolute mode on 0–100 data).

**Do not confuse Grafana Threshold Mode Percentage with a percentage-valued metric.** Percentage mode positions breakpoints relative to field Min/Max rather than comparing the computed HTTP error ratio directly. For 0–100 5xx SLIs, **Absolute = 5** is far clearer than Percentage mode without trusted Min/Max.

When transformations produce `null` or queries return no series, thresholds/mappings must not default to "healthy = 0%". Configure No data handling separately.

### 10.3. Axis Placement, Scale, and Overrides

If a Time series mixes throughput and error ratio, use **two axes** with distinct units or split into two panels. After renames, verify:

- Which series sits on the **left/right** axis?
- Are both axis units right?
- Do Min/Max/scale (linear/log) fit data semantics?
- Did a regex override put a log scale onto a ratio containing **0** values?
- Might viewers infer false causality from matching curve shapes across dual axes?

An override targeting the wrong axis can squash a curve flat even when queries return full data points.

### 10.4. Value Mappings and Colors

A Value mapping for `up` might define:

| Value | Text | Illustrative Color |
|---:|---|---|
| 1 | SCRAPE OK | Green |
| 0 | SCRAPE FAILED | Red |
| null | NO DATA | Gray / missing state |

After renaming the field or converting type from number to string `"1"`/`"0"`, numeric mappings may stop matching. Check both **field type** and **sample values**, not just the new name.

Across Status/State timeline vs. Table, a working Table mapping may render differently if another visualization consumes color schemes differently. Always test on the **final panel type**.

### 10.5. Data Links and Variables

A data link can reference:

- The clicked field's value.
- Another field's value **in the same row**, if supported by the link/panel syntax.
- Dashboard variables.
- Time range, data source, or passed context.

If a field is renamed, links referencing **explicit field names** stop resolving values. If a field is dropped by Reduce/Group by, trace ID or service ID may disappear from the current row.

Mandatory practice: **click and test the link after transformations**, rather than trusting the link icon's presence. The destination must open the right service, query, time range, and trace ID, respecting backend permissions. Never embed tokens/secrets in URLs.

## 11. Impact Matrix for Query or Transformation Edits

| Change | Matcher Impact Risk | Semantic Impact Risk |
|---|---|---|
| Rename `Value` → `RPS` | By-name may stop matching | If values unchanged, unit stays req/s |
| Change PromQL `rate()` → `increase()` | Field name may stay same | Requests/s becomes requests per window |
| Change `rate[5m]` → `rate[1h]` | Matchers usually unaffected | Smoothing changes; re-evaluate thresholds |
| Add `sum by(service)` | Series labels and names change | Shifts from global aggregate to per-service |
| Drop `service` from grouping | Label/display-name matchers change | Service identity lost |
| Apply Labels to fields | Column names change | Units may hold while field counts change |
| Rename by regex | Re-check by-name/by-regex | New names may become misleading |
| Join metrics with another table | Fields and provenance change | May multiply rows, add nulls, skew time |
| Convert string → number | By-type starts matching | Parse failures can create nulls |
| Add `×100` calculation | New name/field | 0–1 ratio turns 0–100; thresholds must update |
| Reduce Mean → Max | Names and row counts may change | Panel shifts from average to peak |
| Add a new service | Regex may gain/drop series | Colors/thresholds must fit new entity |
| Switch Table → Stat | Matchers may still hit | Values summarize via reduction |
| Switch Loki count → rate | Series names may stay | Units and thresholds differ between counts and logs/s |
| Rename trace ID field | Data link matcher may miss | Trace target becomes blank or broken |

This table explains why **regression checks** on field overrides are required after refactors, rather than merely checking that panels still render data.

## 12. Post-Change Override Verification Workflow

### Step 1 — Record Intent Before Editing

Write a compact table:

| Target Field | Source | Raw Unit | Intended Override | Current Matcher |
|---|---|---|---|---|
| Checkout RPS | Prometheus Query A | requests/s | Unit req/s, left axis | By Query A or explicit name |
| Checkout 5xx | Prometheus Query B | Percent 0–100 | Unit %, thresholds 1 & 5, right axis | By Query B or `_5xx_pct$` regex |
| Trace ID | Loki/Tempo/Table | string ID | Tempo data link | Exact trace ID field |
| Latency | Prometheus/Tempo metrics | seconds | Unit seconds, threshold 0.3 | Exact field name |

If raw units are unknown, inspect queries first. Recording the **current matcher** separates pre-existing bugs from refactor regressions.

### Step 2 — Run Queries in Explore

Select matching data source, time range, variables, and query mode:

- Prometheus: inspect **series labels**, Instant/Range, types/values.
- Loki: distinguish log lines vs. numeric metric queries, labels, and derived fields.
- Tempo: inspect trace/metric outputs, attributes, and trace IDs.
- Compatible SQL/JSON sources: inspect field names, types, and values.

Confirm the query **returns meaningful data** before inspecting colors.

### Step 3 — Inspect → Data Before/After Transformations

In the panel, open **Inspect → Data**. Depending on version, there may be a toggle to view data with/without transformations; otherwise temporarily disable transformations step-by-step in a test copy and watch outputs.

Record:

1. Frame count and field count.
2. Final field names and labels.
3. Types (time/number/string/boolean).
4. Sample values, nulls, series counts.
5. Remaining Ref IDs/source metadata.
6. Hidden or merged fields.
7. Units/semantics of newly calculated fields.

Do not merely glance at column headers in a Table; confirm underlying types and raw values.

### Step 4 — Open Panel Editor → Overrides

For **each override**:

1. Read the configured matcher.
2. Verify **which fields actually match** in preview/UI indicators.
3. Inspect applied properties: unit, thresholds, mappings, axes, colors, links.
4. Compare against your Step 1 plan.
5. Check whether other matchers hit the same fields.
6. Check non-matching fields to catch overly broad regexes.
7. Adjust matchers or transformations only once the cause is clear.

If a matcher hits zero fields, do not leave it around as undocumented "fallback config". Orphaned rules trick future maintainers into believing thresholds are active when they have no effect.

### Step 5 — Test Boundary Data

Test at least:

- An existing service/series.
- A new service or multi-selected variable.
- Normal, high, and exact-threshold values (in a test environment).
- Values `0`, `null`, **No data**, and query error.
- String fields containing digits.
- Short and long time ranges.
- Post-transformation fields sharing a type but differing in units.
- Data links on rows with valid trace IDs and rows missing trace IDs.

Never corrupt production data to "induce errors" just to test colors; use lab environments or approved snapshots.

### Step 6 — Save, Reload, and Review

1. Apply panel edits if required by UI.
2. **Save dashboard** (Apply inside panel editor does not save the dashboard).
3. Reload and confirm units/thresholds/links persist.
4. If managed via Git/provisioning, verify the authoritative source config is updated.
5. Test under target roles: Viewer/Editor, matching tenant and data sources.
6. Log the regression check results so the team knows which overrides were validated.

## 13. Reading Dashboard JSON When Overrides Fail to Match

Grafana stores field defaults and overrides in panel/dashboard JSON. Depending on version, the structure resembles:

```json
{
  "fieldConfig": {
    "defaults": {
      "unit": "short"
    },
    "overrides": [
      {
        "matcher": {
          "id": "byName",
          "options": "checkout_5xx_pct"
        },
        "properties": [
          {
            "id": "unit",
            "value": "percent"
          },
          {
            "id": "displayName",
            "value": "Checkout HTTP 5xx (%)"
          }
        ]
      }
    ]
  }
}
```

**This is an illustrative fragment, not a complete importable dashboard JSON.** It helps read:

- `defaults.unit`: default unit.
- `overrides[].matcher`: field selection rule.
- `properties[]`: properties applied to matched fields.
- `byName / checkout_5xx_pct`: illustrative matcher; verify actual field name.

If a transformation renames the field to `checkout_http_errors_pct` while JSON still says `"options": "checkout_5xx_pct"`, that immediately flags a matcher mismatch. However, **syntactically valid JSON does not prove UI matching succeeds**, since runtime matching depends on post-query/transform field names and metadata.

### 13.1. Checking Overwritten Configs via JSON

When panel renames are saved from UI, confirm:

- Saved to **the right dashboard UID**?
- Viewing a cloned panel with stale overrides?
- Did provisioning overwrite UI edits on reload?
- Do data source UIDs or query Ref IDs differ between staging and production?
- Are there matchers referencing nonexistent output fields?
- Is regex matcher syntax compatible with the current Grafana version?

If your workflow manages dashboards as code, UI-only edits are insufficient. Commit edits to the **source of truth** and verify on target instances post-deploy.

### 13.2. Version Control Review Rules

When reviewing field customization diffs, the diff should answer:

1. **What is the new field name and why did it change?**
2. **Which existing overrides are impacted?**
3. **Which fields do updated matchers hit?**
4. **Do units and thresholds still align with updated queries?**
5. **Which data links were re-tested after renaming?**
6. **Were variables/time ranges and No data cases tested?**

Reviewing field names alone without reviewing overrides is incomplete.

## 14. Investigation Scenario: 5xx Errors Drop to "0" After a Transformation Edit

A team owns dashboard `Checkout Operations`. Query B returned 5xx ratio and previously colored Stat red above 5%. After a refactor:

- A developer renamed `Value` to `HTTP error rate`.
- Added **Join by field** between throughput and error ratio.
- Added Reduce/Organize so Stat displays one column.
- Stat now displays green "0", while Loki shows numerous error logs.

### 14.1. Hypotheses to Verify

1. `byName = Value` matcher stopped matching; unit/thresholds were lost or wrongly inherited.
2. Time join mismatched timestamps, yielding `null` for error ratio.
3. A transformation replaced null with 0.
4. Reduce picked **Last non-null** or **Mean** contrary to intent.
5. Query B accidentally filtered the wrong service, environment, or time range.
6. Query returns 0–1 ratio while threshold remained 5 instead of 0.05.
7. An "all numeric fields" override forced wrong colors/units.
8. UI mapped No data → 0/healthy, masking missing data.

### 14.2. Evidence-Based Debugging Sequence

1. Lock an absolute time range around the Loki error logs.
2. Run Query B in **Explore**; inspect raw 5xx ratio and denominator.
3. Check Query inspector to verify Queries A/B executed with expected variables.
4. Inspect Inspect → Data prior to Join: are time/number/labels intact?
5. Inspect post-Join/Reduce: which numeric field turned null or got renamed; what reduction ran?
6. In Overrides, check the ratio field's matcher and any overrides shadowing it.
7. Fix query/transform if data is wrong; fix matcher if unmatched; fix unit/threshold if off-scale.
8. Ensure No data does not become 0.
9. Compare panel before/after on identical data; Save/reload.

**Premature conclusion to avoid:** "Because Stat is green, the service recovered." Color is merely the output of a data and config chain; if a series became null and coerced to 0, that is an observability failure, not recovery.

## 15. Designing Maintainable Overrides

### 15.1. Establish Semantic Field Naming Conventions

One convention:

```text
<service>_<metric>_<unit_or_semantic>
checkout_requests_rps
checkout_5xx_ratio_pct
checkout_latency_seconds
payment_requests_rps
payment_5xx_ratio_pct
payment_latency_seconds
```

This is only a **suggested convention**. Verify actual post-transformation names and whether service names contain special characters or hyphens. Short readable Display names can differ from underlying field names used for matching.

Consistent naming lets regexes like `^.+_5xx_ratio_pct$` target error ratios precisely without hitting latencies.

### 15.2. Choose One of Three Strategies

| Strategy | When Appropriate | Success Condition |
|---|---|---|
| **Fixed-name matcher** | Few key fields, stable structure | Renames update matchers in lockstep |
| **Schema-based regex matcher** | Many services sharing metric types | Standard names/units, narrow regex, tested on new fields |
| **Query/ref ID matcher** | Each query holds one uniform quantity | Transformations preserve provenance; ref IDs tested |

No single strategy fits every panel. When one panel mixes disparate data types, **splitting panels by quantity** keeps field customization far safer than complex regexes.

### 15.3. Never Use Overrides to Patch Broken Data

| Problem | Where to Fix It |
|---|---|
| Raw counter labeled "requests/s" | Use `rate()` or `increase()` properly in query |
| Latency field actually in ms yet named `_seconds` | Fix schema/query or verified conversion |
| Join mismatches causing missing values | Fix join/time alignment; do not color "healthy" |
| Wrong denominator in 5xx ratio | Fix PromQL and labels |
| Log lines lack numeric field | Use LogQL metric query for counts/rates |
| Truncated/badly cast Trace ID | Keep string ID and fix parsing |
| Matcher applies wrong unit | Fix matcher / field organization |
| Data link lost its field | Preserve or update field reference/link |
| Data source permission boundary | Enforce proper permissions; never embed tokens |

Overrides are **presentation tools**; they do not replace backend data modeling.

## 16. Lab Exercise: Induce an Override Bug and Fix via Inspect

### Prerequisites

Edit permissions on a **lab** dashboard in Grafana and a working Prometheus data source. Loki/Tempo steps are extensions if available. Do not modify production dashboards to reproduce bugs.

### Part A — Build a Panel with Semantic Overrides

1. In **Explore**, run PromQL for a real metric with at least two differently labeled series, e.g., `up` or a request counter.
2. Create a Time series panel and add an override for one field: **Display name**, **Unit**, and quantity-appropriate color/threshold.
3. Snapshot field names from Inspect → Data.
4. Record the current matcher and exact matched field.
5. Save the lab dashboard, reload, and confirm the override persists.

### Part B — Break It with a Rename

1. Add **Rename by regex** or **Organize fields by name** to rename one field in the lab panel.
2. Leave the old matcher unchanged.
3. Inspect the panel after the edit: did name, unit, thresholds, or color change?
4. Open Inspect → Data to record final field name and type.
5. In Overrides, check whether the old matcher still selects the field.
6. Update the matcher to the final name or adopt a more resilient strategy; re-verify after reload.

If your editor/version auto-updates matchers on rename, note **the verified auto-update behavior** rather than claiming breakage always happens.

### Part C — Test an Overly Broad Regex

1. Create or use two numeric fields with **different units**, e.g., requests/s and error ratio.
2. In a **test copy**, apply an overly broad regex matcher—e.g., matching all fields containing `checkout`.
3. Assign unit percent and observe whether requests/s is corrupted.
4. Replace with a narrow regex, e.g., `^checkout_5xx_ratio_pct$` or a suffix matching your real schema.
5. Verify **intended matches** and **excluded fields**.
6. Document the naming convention required so adding services does not break matchers.

### Part D — Test After Labels to Fields / Join / Reduce

1. On multi-series results by service, apply **Labels to fields** in a test copy.
2. Inspect generated column names, series counts, and override matchers.
3. If Queries A/B exist, test **Join by field** and observe nulls/colliding names; revert if the join lacks semantic validity.
4. Test **Reduce → Last** vs. **Reduce → Max**, noting why identical thresholds give different colors.
5. Build a **before/after** matrix: field name, unit, threshold, mapping, link.
6. Revert any nonsensical or simulated-bug configurations.

### Part E — Data Links and Other Sources

1. If Loki has JSON logs with `trace_id`, configure a Tempo link per environment capabilities.
2. Rename or drop the field in a **lab copy** and test whether the link still works.
3. Check whether the derived field belongs to the data source or panel override.
4. If Tempo span metrics exist, check a duration field and verify seconds/ms units after rename.
5. Never put tokens/secrets in links; test with the target user role.

### Part F — Save and Handover Verification

1. Save dashboard and reload.
2. Open Query inspector and Inspect → Data after Save.
3. If using provisioning/GitOps, inspect deployed JSON through authorized workflow and compare `fieldConfig` overrides.
4. Change variables and time ranges, testing matchers against new or absent series.
5. Document bug symptoms, remediation steps, and rationale for final matchers.

### Acceptance Sheet

| Code | Passing Condition |
|---|---|
| **AC-01** | Distinguishes raw field, post-transformation field, display name, and matcher |
| **AC-02** | Lists at least three matchers and each type's limitations |
| **AC-03** | Detects an unmatched override after rename and fixes it in lab |
| **AC-04** | Uses tight regex, proving unrelated fields do not inherit units |
| **AC-05** | Verifies field types/labels/values and frame counts in Inspect Data |
| **AC-06** | Catches semantic bugs from Reduce/Join/calculation even while matcher still hits |
| **AC-07** | Units/thresholds match 0–1/0–100, seconds/ms, count/rate |
| **AC-08** | Loki/Tempo data links open exact context after field changes |
| **AC-09** | 0/null/No data handled without turning into fake "healthy" states |
| **AC-10** | Save/reload, verifies JSON/provisioning and viewer permissions |
| **AC-11** | Provides before/after comparison matrix and clear keep/remove override decisions |

## 17. Post-Refactor Override Checklist

- [ ] Verified **source queries, units, time range, and variables** before editing panel.
- [ ] Inspected **final data frames** in Inspect → Data.
- [ ] Checked whether field names, types, labels, or frame counts changed.
- [ ] Confirmed **which fields every override matches** after Rename/Organize/Labels to fields/Join/Reduce.
- [ ] Eliminated **orphaned** overrides and **overly broad** regex matchers.
- [ ] Avoided type matchers forcing one unit across distinct quantities.
- [ ] For query matchers, verified ref IDs and provenance remain recognizable post-transformations.
- [ ] Verified **Unit, Decimals, Min/Max, Axis, Thresholds, Value mappings, Colors**.
- [ ] Cross-checked thresholds against **raw query values** without confusing ms/s or 0–1/0–100.
- [ ] Clicked and verified **data links**; all field references exist and pass valid contents.
- [ ] Tested **new series**, multi-select/*All*, environment switches, and time ranges.
- [ ] Tested **null, No data, 0, and query errors**.
- [ ] Confirmed transformations did not drop rows, duplicate data, or break aggregation semantics.
- [ ] Saved and reloaded dashboard, verifying overrides remain effective.
- [ ] If provisioned, reviewed dashboard JSON/`fieldConfig` and verified target instance.
- [ ] Tested with a user holding standard **data source query permissions**.
- [ ] Recorded clear evidence so reviewers understand why new matchers outperform old ones.

## 18. Self-Check Questions

1. Why can a query returning right numbers still cause wrong panel display after Rename by regex?
2. What is the difference among **field name**, **display name**, and **field override matcher**?
3. When should you choose by-name, regex, or by-query matchers?
4. Why is an "all numeric fields" matcher dangerous when a panel holds RPS, latency, and error ratio?
5. What mis-matches does `^.+_5xx_pct$` prevent? What risk remains if naming conventions change?
6. Why can Labels to fields make a `Value` matcher stop matching?
7. What errors besides field renames can Join by field introduce?
8. If a latency field switches from ms to seconds, which override properties must be inspected?
9. How can switching Stat from Last to Max trigger red thresholds even while query and matcher remain valid?
10. Why can Convert field type cause a numeric-type override to start applying to a field?
11. Does a trace ID data link still appearing in the menu prove it opens the right trace?
12. When a Loki metric query changes from `count_over_time()` to `rate()`, why must thresholds and units be reviewed?
13. How can an override match the right field yet still be semantically wrong?
14. When service-grouped fields vary dynamically with variables, how do you ensure matchers do not become orphaned?
15. Should you use Query inspector or Inspect Data to see post-transformation fields?
16. If JSON contains `matcher.id="byName"` with an old name, what should you verify before editing?
17. Why is clicking Save in the panel editor sometimes insufficient in provisioning/GitOps workflows?
18. Why must **No data** never be replaced by 0 just to stay green?
19. How do you prove a matcher edit will not accidentally affect a future field?
20. What evidence should accompany handing off a field-customization refactor to on-call?

## Key Takeaways

**After renaming fields or adding transformations, re-verify every field override.** A matcher can stop hitting old fields, unexpectedly capture new fields, or keep matching while units/thresholds/links no longer match query semantics.

A durable workflow is **verify query → inspect post-transformation data frames → confirm matchers → cross-check properties → test edge cases → Save/reload/provision**. Follow clear naming/regex conventions, avoid unnecessary matcher overlaps, keep units accurate, and click-test data links into metrics, logs, and traces. In Grafana, a panel that looks fine is not necessarily a panel **verified accurate after refactoring**.
