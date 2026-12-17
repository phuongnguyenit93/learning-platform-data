# Using Overrides by Query or Value Characteristics

## Learning Objectives

After this lesson, learners will be able to:

- Explain **field overrides** in Grafana and distinguish them from **Standard options**, **queries**, **transformations**, **Value mappings**, **Thresholds**, and **alert rules**.
- Choose the right **matcher** to apply overrides by **Query Ref ID**, field name, regex-matched name, field type, or value characteristics where supported by the version.
- Configure unit, decimals, Display name, colors, axes, thresholds, value mappings, and data links for targeted fields without affecting others.
- Distinguish **setting display styles on a field** from **changing calculations or filtering real data**; avoid confusing 0–1 ratios with 0–100 percentages, or error counts with error rates.
- Verify scope and override ordering when a field matches multiple rules; handle scenarios where transformations rename or reshape fields.
- Use overrides to present outputs from Prometheus, Loki, or compatible sources, then open Explore and Tempo traces when investigating.

## 1. Why Are Overrides Needed in One Panel?

A single Grafana panel can receive multiple **data fields** from one or more queries. Fields do not necessarily share the same meaning or unit:

| Illustrative Field | Meaning | Appropriate Unit |
| --- | --- | --- |
| `checkout_requests_per_second` | Request rate | requests/s |
| `checkout_http_5xx_percent` | Percentage of HTTP 5xx over total requests | percent (0–100) |
| `checkout_p95_latency_seconds` | Estimated p95 latency | seconds |
| `scrape_status` | 0/1 scrape status code | Verified status labels |
| `trace_id` | Related trace identifier | String, not a numeric measure |

Using the same **unit**, **decimal places**, and **color** for all of them leads to misreading. For example, percentage `2.5` gets rendered as `2.5 requests/s` or a trace ID gets formatted like a number.

**Field overrides** apply one or more **custom presentation properties** to fields selected by a matching condition (*matcher*). As a result:

- The request-rate field can use requests/s.
- The error-ratio field can use %, colors, and distinct thresholds.
- The 0/1 status column can display "Scrape succeeded" / "Scrape failed".
- The trace ID column can become a link opening Tempo, if data and permissions allow.

> **Principle:** Overrides change **how results are presented**; they do not modify PromQL/LogQL, collect extra telemetry, edit numeric values in the backend, or create alert rules.

## 2. Standard Options, Overrides, and Real Data Live in Different Layers

Field configurations in a visualization follow this logical flow:

~~~mermaid
flowchart TD
    A["Prometheus / Loki / compatible data source"] --> B["Queries A, B, C... by Ref ID"]
    B --> C["Data frames: fields + labels + values"]
    C --> D["Transformations if configured"]
    D --> E["Default Standard options for fields"]
    E --> F["Field overrides by matchers"]
    F --> G["Visualization: Stat / Table / Time series..."]
    G --> H["On-call views, compares, and drills down"]
~~~

The diagram expresses a **design principle**, without promising every Grafana version executes each internal step in that exact order.

| Tool | Primary Effect | Example |
| --- | --- | --- |
| **Query (PromQL/LogQL...)** | Selects data and computes in the backend | `rate` of counter, grouped by route |
| **Transformations** | Transforms returned data inside the panel | Join by service, Rename fields, Reduce |
| **Standard options** | Default settings for fields in the panel | Default unit, decimals, or display name |
| **Field overrides** | Custom settings for fields **matching a matcher** | Only Query B uses percent |
| **Value mappings** | Displays discrete values/ranges with text and colors | `up=0` displays "Scrape failed" |
| **Thresholds** | Color zones/breakpoints by numeric value | Error rate above 5% turns warning color |
| **Alert rules** | Evaluates conditions on a schedule and sends statuses/notifications | Alert when errors exceed threshold long enough |

**Standard options are the baseline; overrides are intentional exceptions.** If all fields share one unit and presentation, overrides are unnecessary. When data carries differing semantics, trying to solve everything with global settings introduces errors.

### 2.1. Query Ref ID Is Not Data Source UID

A panel can contain:

~~~text
Data source UID = metrics-prod
Query Ref ID A  = requests/s
Query Ref ID B  = HTTP 5xx (%)
Query Ref ID C  = p95 latency
~~~

`metrics-prod` identifies **Grafana's connection to the backend**, whereas `A`, `B`, and `C` identify **queries within the panel**. The "Fields returned by query" matcher (when available) typically uses **Query Ref ID**, not the data source UID.

**One query can return many series.** If Query A groups by `route` and returns 20 series, an override matching Query A applies to all 20 resulting fields, not just a single curve.

## 3. Ways to Select Fields for Overrides

Under **Overrides**, adding an override rule presents matcher choices. The names below are common across supporting versions; exact UI and available matchers vary by version or visualization type.

| Matcher | Selects Based On | When Useful | What to Watch Out For |
| --- | --- | --- | --- |
| **Fields with name** | Exact field name | A single `http_5xx_percent` column | Name may change after query/transform |
| **Fields with name matching regex** | Pattern in field name | Fields sharing prefix `latency_` | Overly broad regex matches unintended fields |
| **Fields with type** | Type: number, string, time... | All numeric fields sharing baseline style | Numbers may carry completely different units |
| **Fields returned by query** | Query Ref ID `A`/`B` | Query A throughput, Query B error rate | One query may return fields with mixed semantics |
| **Fields with values** (if available) | Value/reducer/condition supported by editor | Highlighting fields meeting data criteria | Which fields match can shift with time range and data |

Not every version exposes identical menu names. Check **actual matchers available in your editor** rather than relying on menu positions or names from another version's guide.

### 3.1. Matching by Exact Field Name

For example, a post-transformation Table has columns:

~~~text
service | requests_per_second | error_rate_percent | trace_id
~~~

If only `error_rate_percent` needs percent, use **Fields with name** and pick that exact column. The matcher name must match the field name visible at configuration time; check actual field metadata in Query inspector or the result table if needed.

This works well when **schemas are stable** and one field has a clear role.

### 3.2. Matching by Field Name Regex

Suppose a query returns:

~~~text
latency_p50_seconds
latency_p95_seconds
latency_p99_seconds
requests_per_second
~~~

A deliberate regex:

~~~regex
^latency_p(50|95|99)_seconds$
~~~

selects the three latency fields without matching request rate, allowing a shared seconds unit.

**Note:** Regex in this matcher evaluates against **field names**, not log line contents or metric values. It is not equivalent to `=~` in PromQL or `|~` in LogQL.

Avoid overly broad regexes like `.*` when a panel mixes units. If a pipeline renames fields, regexes can stop matching or match the wrong ones.

### 3.3. Matching by Field Type

A Table might contain three field types:

| Field | Typical Type | Presentation |
| --- | --- | --- |
| time | Time | Date/time per Grafana settings |
| service | String | Text |
| latency_ms | Number | milliseconds |
| error_percent | Number | percentage |

**Fields with type: Number** is handy for shared traits like decimals or general numeric formatting, yet **must not assign the same unit to every numeric column**, since milliseconds and percentage are incompatible.

Types come from Grafana data frames; a string column holding digits does not behave like a numeric field. Check actual types after transformations.

### 3.4. Matching by Query Ref ID

For example:

- Query **A** outputs throughput, unit requests/s.
- Query **B** outputs error ratio, unit percent (0–100).
- Query **C** outputs p95 latency, unit seconds.

When the panel preserves query provenance on outputs, a Query Ref ID matcher sets units across **all fields returned by each query**. This shines when series names vary dynamically by service/route while **the measurement semantics of each query stay fixed**.

However, if Query A returns both numeric values and string fields or mixed units, a Query A override may be too broad. In those cases, use field name/type matchers or restructure queries.

### 3.5. Matching by Value Characteristics: Use with Verification

Some versions offer **Fields with values** (or equivalent value/reducer-based field selection). For example, a multi-series dashboard might highlight fields **currently showing high values**.

When using this matcher:

1. Check carefully **which statistic** the editor evaluates: Last, Max, Min, or whichever reducer/condition is actually provided.
2. Verify whether the rule acts on the **whole field/series** or individual data points; do not assume only points exceeding a threshold change style.
3. Test across different time ranges and variables, since **which fields match** shifts as new data arrives.
4. Clearly document threshold breakpoints and units.

If the goal is **coloring individual cells or states by value**, usually look at **Thresholds/Value mappings** and visualization options rather than "Fields with values".

## 4. Base Scenario: Two Queries in the Same Checkout Panel

Suppose Prometheus has counter `http_requests_total` with labels `service`, `environment`, `status`. Operations wants to view checkout production throughput and HTTP 5xx ratio.

### 4.1. Query A — Request Rate

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[$__rate_interval]
  )
)
~~~

Output unit is **requests/second**. `120` means ~120 requests/s over the `rate` window.

### 4.2. Query B — HTTP 5xx Percentage

~~~promql
100 *
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[$__rate_interval]
  )
)
~~~

Because of `* 100`, output uses the **0–100 percent scale**. `2.5` means **2.5%**, neither `0.025%` nor 2.5 errors/s.

**Caution:** When denominator is 0 or error series are absent, the expression may fail to produce a meaningful ratio. An override setting unit percent **never fixes** NaN results, missing series, or broken SLI math.

### 4.3. Configuring Overrides by Query Ref ID

Illustrative setup:

| Rule | Matcher | Override Property | Value |
| --- | --- | --- | --- |
| Override 1 | Fields returned by query **A** | Unit | requests/sec |
| Override 1 | Fields returned by query **A** | Decimals | 1 |
| Override 2 | Fields returned by query **B** | Unit | percent (0–100) |
| Override 2 | Fields returned by query **B** | Decimals | 2 |
| Override 2 | Fields returned by query **B** | Thresholds | Error levels agreed by team |

In many cases it is better to **split A and B into two panels** because throughput and error ratio have different units. The single-panel example illustrates overrides; if combined in one panel, configure clear axes/legends and never compare raw heights across different units as if they shared one scale.

### 4.4. Two Easy-to-Hit Pitfalls

**Pitfall 1:** Setting Unit = percent in Standard options and overriding only Query A to requests/s. If Query B emits unexpected extra fields, they inherit percent by default. Set defaults only when valid for **the majority of fields**, and override exceptions.

**Pitfall 2:** Giving every field named `checkout` the same unit. Both A and B have `service="checkout"`, so legends can collide despite measuring different things. Matching solely by series name can apply rules wrongly. Matching by Query Ref ID is cleaner here, paired with distinct legends like `checkout · requests/s` and `checkout · HTTP 5xx (%)`.

## 5. Properties Commonly Overridden

Depending on visualization and version, Field overrides support the property groups below. Not every property has an effect on every panel type.

| Property | Effect | Example |
| --- | --- | --- |
| **Unit** | How value units are formatted | seconds, milliseconds, bytes, requests/sec, percent |
| **Decimals** | Displayed decimal places | 2 decimals for error ratio |
| **Display name** | Human-readable field name | "HTTP 5xx (%)" |
| **Color** | Series or field color | Highlight p95 or 5xx |
| **Thresholds** | Value breakpoints/zones rendered by color | 1%, 5% per agreed definition |
| **Value mappings** | Converts numbers/strings to status labels | `0 → Failed`, `1 → Passed` if metric defines this |
| **Min / Max** | Axis/gauge display bounds where supported | 0–100 for percentages |
| **Axis placement / scale** | Adjusts axes in Time series | Left axis for requests/s, right for % if unavoidable |
| **Line / fill / points / stacking** | Styles individual series where supported | Make error line stand out |
| **Hide in area / series visibility** | Shows/hides field in legend/tooltip/chart | Reduce noise in comparison views |
| **Data links** | Navigates from value/field to investigation views | Open Loki or Tempo from trace ID |

### 5.1. Units Only Change Presentation, Not Measurement Definitions

If a query returns `0.025` for 2.5% on a **0–1 fraction**, pick the fraction percent unit. If it returns `2.5` on **0–100 percent**, pick the 0–100 percent unit.

Changing Unit to percent **does not turn** error counts into error ratios. Ratios require proper **numerator/denominator** over matching scope, time, and zero-denominator handling.

For latency, querying `http_request_duration_seconds` yields **seconds**. If Grafana auto-converts when displaying milliseconds, avoid multiplying by 1,000 in the query while still claiming source seconds. Check tooltips, legends, and numeric axes after overriding.

### 5.2. Display Name: Do Not Erase Series Identity

Suppose a Prometheus query returns multiple routes. Overriding Display name to a static `Checkout 5xx` causes **all series to share one name**.

When metadata labels remain on fields, Grafana supports Display name interpolation variables where applicable, e.g.:

~~~text
${__field.name}
${__field.labels.service}
${__field.labels.route}
~~~

Exact behavior depends on data frames and version. With Prometheus, setting legend format `{{service}} · {{route}}` in the query editor also names series by labels.

If `sum by (service)` stripped the `route` label, `{{route}}` cannot display the route. **Overrides never recover labels dropped by query aggregation.**

### 5.3. Colors and Line Styles

You can pin a color for a key series or use a name-based palette for stable colors across reloads. However:

- Fixed colors do not indicate severity.
- Do not rely on color alone when legends are unclear.
- A red line is not automatically an **alert**.
- Stacking inclusive quantities (all requests and 5xx requests) **double-counts**.
- Line width, fill opacity, and point markers are **presentation** settings, not changes to metric resolution.

## 6. Overriding by Value Characteristics: Separating Three Goals

In practice, three different requirements are often loosely described as "color by value":

| Goal | Tool to Check First | Reason |
| --- | --- | --- |
| **Select fields** because field statistics satisfy a condition | **Fields with values** matcher if supported | Selects entire fields/series by data or reducer |
| **Color values** when crossing numeric breakpoints | **Thresholds** in field config/override | Numeric breakpoints drive coloring in supporting visualizations |
| **Convert values into status labels** | **Value mappings** (Value/Range/Regex/Special) | Turns 0/1/2 or numeric bands into readable text/colors |

For instance, `error_rate_percent` has points `0.5`, `2.0`, `6.0`. To color `6.0` red while keeping `0.5` normal, examine **Thresholds and how the visualization colors points/cells**. A matcher picking fields with `Max > 5` (if supported) targets **the entire field**, not solely the `6.0` point.

### 6.1. Use Thresholds on the Right Scale

Suppose Query B from Section 4 outputs 0–100 error percent. The team adopts **illustrative thresholds**:

~~~text
Under 1%        → Within expectation
From 1% to <5%  → Needs attention
From 5% upwards → High impact
~~~

In Thresholds, numeric breakpoints are 1 and 5 on **0–100**. If the query were a 0–1 fraction, breakpoints must be 0.01 and 0.05. Never mix the two scales.

In a Stat panel, whether calculation picks **Last** or **Last (not null)** affects the displayed value and thus its color. Last (not null) can preserve stale values when telemetry drops; monitor **data freshness** and No data separately.

### 6.2. Value Mappings per Field, Not Every Value in the Table

Suppose a Table contains:

| instance | scrape_status | requests_per_second |
| --- | ---: | ---: |
| api-1 | 1 | 140.2 |
| api-2 | 0 | 0.0 |
| api-3 | 1 | 98.7 |

With Prometheus `up`, `1` is scrape succeeded and `0` is scrape failed. Use override **Fields with name: scrape_status** with Value mappings:

~~~text
1 → "Scrape succeeded" (color per convention)
0 → "Scrape failed"    (color per convention)
~~~

**Do not apply this mapping to `requests_per_second`.** `0.0` requests/s may mean zero observed traffic, not a failed scrape.

If the query returns no series for `api-2`, a Null mapping **cannot synthesize the missing `api-2` row**. Distinguish a null field cell from a completely missing row.

### 6.3. Regex Matchers vs. Regex Value Mappings

Consider two distinct rules:

- Field matcher regex `^latency_.*`: selects **field names** for latency to apply milliseconds.
- Value mapping Regex `^ERR_.*`: turns **string values** ERR_TIMEOUT or ERR_DB into "Application error" where supported.

Both use regular expressions, yet they operate on **completely different targets**. Never use a field-name regex to filter log lines or replace LogQL `|~`.

## 7. Ordering and Scope Across Multiple Overrides

One field can match multiple matchers at once, e.g.:

1. Default numeric fields use 2 decimals.
2. Query B rule sets unit percent (0–100).
3. Name regex `.*error.*` sets color red.
4. Specific field rule `checkout_http_5xx_percent` sets Display name "HTTP 5xx (%)".

When multiple rules set **the same property** (e.g., Color or Unit), the winner depends on how Grafana applies overrides and rule order in that version. Normally override order can determine the final value on collision, yet **never rely on guesswork**: inspect the rendered output field directly.

### 7.1. Conflict-Avoidance Principles

- Put truly shared defaults in **Standard options**.
- Create the **fewest rules** needed to convey clear meaning.
- Prefer **Query Ref ID** matchers for queries with uniform units/semantics.
- Prefer **field name** matchers for specialized Table columns.
- Use narrow regexes with start/end anchors where appropriate.
- Avoid volatile value-based rules when styling must stay consistent across time ranges.
- When overlapping rules are unavoidable, verify output step-by-step and document conventions.

### 7.2. Example of a Confusing Collision

One override sets **all numeric fields → bytes**, while another sets Query B → percent. If ordering causes bytes to overwrite percent, the panel shows `2.5 B` instead of `2.5%`.

Better: **never set bytes on all numeric fields** in a multi-unit panel. Apply bytes only to size fields, and percent only to Query B.

### 7.3. Changing Ref IDs or Editing Queries

If Query B is renamed to Ref ID D, a rule matching "Fields returned by query B" stops applying. Re-verify overrides whenever:

- Adding or deleting queries.
- Changing Ref IDs.
- Converting a query into expressions/transformations.
- Changing data source plugins or query formats.
- Copying panels across dashboards.

**Ref ID is a panel construct**, not a permanent backend business identifier.

## 8. Queries, Transformations, and Overrides: Common Failure Points

### 8.1. Post-Transformation Field Names and Counts May Differ

Suppose Query A and B return:

~~~text
Query A: {service="checkout"} 120 requests/s
Query B: {service="checkout"} 2.5 percent
~~~

A **Join by field** or **Labels to fields** transformation might yield a Table:

| service | Value #A | Value #B |
| --- | ---: | ---: |
| checkout | 120 | 2.5 |

Actual field names depend on plugin, format, and transformation. An override matching `Value` prior to transformation stops matching `Value #A` and `Value #B`.

**Verification flow:** run query → inspect Query inspector/data frame → apply transformation → check final field names/types → configure overrides → verify rendered cells/lines.

### 8.2. Query Matchers May Lose Granularity

In a joined panel, per-field query provenance may be preserved, altered, or obscured by transformations depending on data structure. If a Ref ID matcher behaves unexpectedly, switch to explicit post-transformation field-name matchers; never assume joined fields always retain predictable A/B provenance.

### 8.3. Display Name Cannot Fix a Broken Join

If Query A groups by `service` while Query B groups by `service, route`, joining solely on `service` multiplies rows or mixes route 5xx values. Renaming a column to "HTTP 5xx (%)" does not fix the math.

Verify **join keys, time granularity, service/environment/tenant scope, and units** before styling.

### 8.4. Transformations Can Drop Labels

PromQL:

~~~promql
sum by (service, route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[$__rate_interval]
  )
)
~~~

preserves `service` and `route` labels. If a transformation retains only a `Value` field and strips metadata, Display name `${__field.labels.route}` stops interpolating as expected. Inspect final field labels and names.

## 9. Presenting Multiple Units on Time Series

In a single Time series plotting throughput, error percentage, and latency, viewers instinctively compare **line heights** across incompatible units and draw wrong conclusions.

### 9.1. Prefer Separate Panels for Distinct Questions

Usually cleaner design:

| Panel | Query | Unit |
| --- | --- | --- |
| Checkout – Requests/s | A | requests/s |
| Checkout – HTTP 5xx rate (%) | B | percent (0–100) |
| Checkout – p95 latency (ms) | C | milliseconds with proper conversion |

On-call can compare trends along a **shared time axis** across panels without conflating magnitudes.

### 9.2. If Forced to Share One Panel

In Time series versions supporting axis overrides:

1. Assign separate units to A and B.
2. Assign dedicated axes (e.g., requests/s on left, % on right).
3. Label both axes and legends clearly.
4. Never stack non-additive quantities.
5. Check tooltips at multiple timestamps so readers see each unit.

**Dual axes can fabricate false visual correlations** as each axis auto-scales independently. Use them only when the benefit is clear and viewers understand the semantics—not merely to save space.

### 9.3. Min/Max Bounds

For 0–100 ratios, Min 0 and Max 100 preserve percentage perspective. Yet if errors typically fluctuate in 0–1%, a 0–100 axis hides small variations; separate panels, tooltips, and thresholds help. Narrowing axes too tightly exaggerates noise; always clarify comparison intent.

In **Gauge**, Min/Max directly control bar fill. Never set Max = 1 on a percentage field already multiplied by 100.

## 10. Overrides in Table: Multiple Columns, Multiple Meanings

Suppose an investigation Table for checkout has columns:

| service | requests_per_second | http_5xx_percent | scrape_status | trace_id |
| --- | ---: | ---: | ---: | --- |
| checkout | 120.4 | 2.5 | 1 | 4bf92f3577b34da6a3ce929d0e0e4736 |
| inventory | 56.8 | 0.6 | 1 | None |
| payment | 41.2 | 6.1 | 0 | 1af92f3577b34da6a3ce929d0e0e4736 |

*All data above is illustrative.* One trace ID in a table does not automatically represent the whole service; accurate semantics require noting which request and timestamp it belongs to. Placing a single trace ID into a service-level aggregate row demands careful data design.

### 10.1. Override Design per Column

| Matcher | Override | Value |
| --- | --- | --- |
| Fields with name `requests_per_second` | Unit, decimals | requests/s, 1 decimal |
| Fields with name `http_5xx_percent` | Unit, thresholds | Percent (0–100); illustrative breakpoints 1%, 5% |
| Fields with name `scrape_status` | Value mappings | 1 = Scrape succeeded; 0 = Scrape failed |
| Fields with name `trace_id` | Display name, data link | "Trace ID"; open matching trace in Tempo if present |
| Fields with name `service` | Display name | "Service" |

A **Fields with type: Number** override setting percent across the whole table breaks `requests_per_second` and `scrape_status`. Use **field name** matchers or sufficiently narrow rules.

### 10.2. Data Links from a Field

For `trace_id`, configure a Data link opening the trace by selected ID. Available context variables depend on visualization, field, and version; commonly used is the current field's raw value:

~~~text
${__value.raw}
~~~

A valid link requires:

- Valid Tempo UID/data source.
- A real, well-formatted trace ID within an authorized tenant.
- Navigation/URL mechanism supported by version and plugin.
- No tokens or credentials embedded in the URL.

**Never build a link around a hypothetical trace ID and mark it PASS.** Test opening an actual trace, and rely on Grafana-supported Explore/trace views instead of fragile plugin/version-specific paths.

### 10.3. Value Mapping Does Not Alter Calculations

Even if `scrape_status=0` displays as "Scrape failed", averaging 0/1 values in compatible queries/transformations still operates on raw numbers; the text is display-only. Do not treat that text as proof of application downtime when the metric measures only scraping.

## 11. Overrides with Loki Logs and Tempo Traces

### 11.1. LogQL Metric Query: Log Line Count Units

Example:

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout",environment="production"} |= "timeout" [5m]
  )
)
~~~

The value is **log lines containing "timeout" in a 5-minute window**, not requests/s and not necessarily timed-out requests. If Query D generates this, an override matching Ref ID D can assign Display name and an appropriate count unit.

If a panel combines **Prometheus throughput** and **Loki `count_over_time`**, the two quantities differ semantically. Prefer separate panels, or label names/axes/tooltips unmistakably if combined.

### 11.2. Raw Log Lines and the Level Field

A Table built from a log parser may contain:

~~~text
timestamp | service_name | level | message | trace_id
~~~

An override with **Fields with name: level** and Value mappings can turn `ERROR` into "Error", `WARN` into "Warning". However:

- Mappings work only if `level` actually exists in the data frame.
- Value-mapping regex on **`level` values** differs from field-name matchers.
- Log colors do not constitute confirmed SLOs or business severity.
- For `message`, preserve raw log visibility so evidence is never lost.

To filter ERROR logs, use LogQL; overrides do not filter rows in Loki.

### 11.3. Tempo and the Trace ID Field

An illustrative TraceQL query:

~~~traceql
{ resource.service.name = "checkout" }
~~~

typically returns matching traces or spans rather than numeric Time series suited to all Time series overrides. When displaying trace result tables with `traceID`, `duration`, or `service`:

1. Verify data type and duration unit (seconds, milliseconds...).
2. Target exact fields via name/regex matchers for Display name or data links.
3. Never treat trace ID as a metric label; avoid high cardinality.
4. Check Tempo sampling, retention, and permissions before concluding an empty link means zero requests occurred.

## 12. Workflow for Configuring Overrides in Grafana

Menu locations vary by Grafana version. Conceptual workflow:

1. **Open the panel editor.** Select the right data source UID and confirm query Ref IDs.
2. **Run queries and inspect outputs.** Identify fields, labels, types, units, and series counts via Table view/Explore/Query inspector where supported.
3. **Set minimal Standard options.** Apply shared unit/decimals only when valid for all or most fields.
4. **Open Overrides.** Create an override rule and choose an appropriate matcher: Ref ID, name, regex, type, or value-based matcher if available.
5. **Add override property.** Configure properties to override: Unit, Display name, Color, Thresholds, Value mappings, Axis, Data links...
6. **Verify impact immediately on the panel.** Check exactly which curves/columns changed; saving successfully does not prove correctness.
7. **Add further rules if needed.** Avoid overlapping rules setting the same property. If unavoidable, inspect the final result.
8. **Test diverse data.** Vary time range, variables, multi-series, missing data, and boundary values.
9. **Apply and Save dashboard.** Reopen in view mode to confirm persistence.
10. **Verify under real roles.** Data links and data sources must work with on-call permissions, not solely Admin accounts.

### 12.1. Choosing Matchers by Requirement

| Requirement | First Matcher to Consider |
| --- | --- |
| Every series from Query B uses % | **Fields returned by query B** |
| Only `error_rate_percent` needs color thresholds | **Fields with name** |
| All `latency_*_seconds` columns use seconds | **Fields with name matching regex** |
| String fields need shared styling | **Fields with type: String** if property applies meaningfully |
| Only fields whose Max exceeds a limit get highlighted | **Fields with values** if supported and truly appropriate |
| Discrete 0/1 values need status labels | Override exact field, then set **Value mappings** |
| Error values above 5% change color | Override exact field, then set **Thresholds** |

## 13. Verify Against Real Data: Do Not Rely Only on Color

After configuring, cross-check at least:

**Data Questions**

- Reading the right data source UID, environment, tenant, and time range?
- Is the Prometheus query `rate`, `increase`, or a ratio? Does Unit match the expression?
- Do Queries A/B/C return multiple series or missing data?
- Is the Loki output log lines/5m or logs/s? For trace searches, which fields are in the table?

**Override Questions**

- Do matchers hit exact target fields or spill onto unrelated columns?
- Does changing Ref ID break any rule?
- Do multi-value variables produce series names missed by regexes?
- Do rules overwrite the same property and corrupt unit/color?
- Do data links preserve trace IDs and permissions when opening Tempo?

**Viewer Experience Questions**

- Do tooltips/legends display consistent units and semantics?
- Are Null/No data ever colored green or turned into 0 without basis?
- Are visual color thresholds clearly separated from live alert rules?
- Does the dashboard stay legible on narrow screens or with more series?

### 13.1. When a Field Disappears

For example, `error_rate_percent` may disappear when Query B returns no error series or has an invalid denominator. An override on that name cannot synthesize data. The panel may show only Query A or No data depending on query/visualization.

Never read Query A's green status as proof Query B has zero errors. Inspect Query inspector and raw source states.

### 13.2. When Metric Definitions Change

If a release switches latency from seconds to milliseconds or renames `http_status` to `status_code`, overrides may silently keep running with wrong units or stop matching altogether. Review queries, overrides, thresholds, legends, and links together whenever instrumentation changes.

## 14. Dashboard Provisioning and Maintainability

In dashboards managed via JSON/provisioning, overrides belong to panel configuration. **Illustrative snippet**:

~~~json
{
  "fieldConfig": {
    "defaults": {
      "decimals": 2
    },
    "overrides": [
      {
        "matcher": {
          "id": "byFrameRefID",
          "options": "B"
        },
        "properties": [
          {
            "id": "unit",
            "value": "percent"
          }
        ]
      }
    ]
  }
}
~~~

This is an **illustrative fragment**, not a complete dashboard nor a guarantee that every version/plugin accepts those exact matcher IDs or unit codes. **Build rules in your target Grafana UI, export actual JSON, and review** before deploying via provisioning.

### 14.1. Deliberate Change Management

- Document the rationale for each rule and field semantics in dashboard descriptions or team docs.
- Keep rules minimal, field/query names stable, and avoid regexes spanning mixed units.
- For provisioned dashboards, update the **configuration source** per team workflow rather than UI-only edits.
- After editing queries or transformations, verify rendering and matching conditions.
- Test configurations in staging/test against properly scoped data sources prior to release.
- When promoting across environments, verify data source UIDs and permissions; valid matchers fail if backends differ.

## 15. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting Unit percent in Standard options for all numeric fields | Requests/s or seconds get labeled % | Use query/field rules matching semantics |
| Query Ref ID is B, override targets A | Colors/units land on wrong series | Align Ref IDs and output fields |
| Using regex `.*` to set milliseconds | All fields, including bytes and %, get altered | Constrain regex by naming convention and intent |
| Using Number matcher across mixed units | All numbers look alike, causing misreads | Match by name or Ref ID |
| Assuming "Fields with values" colors single points | May restyle entire fields | Use thresholds matching display behavior |
| Changing Display name without fixing broken query | Good label over bad numbers | Fix query, scope, and source units |
| After Join, fields become `Value #B` | Old name matchers stop firing | Inspect post-transformation output |
| Changing Ref ID without updating rules | Overrides stop applying | Audit overrides when editing queries/expressions |
| Two rules set conflicting Units | Unpredictable output without checks | Minimize, order rules, and test output |
| Same Display name across 20 routes | Colliding legends hinder triage | Keep distinguishing labels in query/legend |
| 0–1 ratio uses 0–100 thresholds | Wrong state colors | Verify ×100 scaling and units |
| Treating `up=0` and `requests/s=0` as identical | Confuses scrape failure with zero traffic | Map by field and semantics |
| Multi-axis Time series tooltip omits units | Mis-compared magnitudes | Split panels or label axes/legends clearly |
| Hiding a series and assuming it stops querying | Backend may still query/compute it | Filter in the query to reduce load |
| Red threshold color mistaken for an alert | No proactive paging | Configure separate alert rules |
| Trace ID link uses legacy URL format | Opens wrong page or 404 | Test links against actual plugin/UID/role |
| No data colored normal | Masks telemetry outage | Separate null, 0, absent, and query errors |
| Editing provisioned dashboard rules only in UI | Next provisioning sync overwrites edits | Edit the managed source config |

## 16. Guided Practice Exercise

**Context:** Grafana connects to Prometheus monitoring checkout, Loki for logs, and Tempo for traces. Metric names, data source UIDs, and labels below are **lab placeholders**; without backends, write the design plan and mark untested items **NOT TESTED**.

### Part A — Override by Query Ref ID

1. Build a Time series panel with Query A from Section 4.1, then add Query B from Section 4.2.
2. Confirm Ref IDs **A** and **B**; verify data source UID.
3. Keep Standard options minimal; add override **Fields returned by query A** setting unit requests/s.
4. Add override **Fields returned by query B** setting unit percent (0–100), 2 decimals.
5. Open tooltips on real request data and explain why the two magnitudes should not be compared on one axis.
6. Split into two panels or test left/right axes if supported; record pros/cons of each approach.

### Part B — Override by Name and Regex

7. Build a Table with `service`, `requests_per_second`, `error_rate_percent`, `scrape_status`.
8. Use **Fields with name** to assign units to numeric columns with distinct meanings.
9. Configure Value mappings for `scrape_status`: 1 = scrape succeeded; 0 = scrape failed.
10. If the table includes `latency_p50_seconds` and `latency_p95_seconds`, use regex `^latency_p(50|95)_seconds$` to set unit seconds.
11. Confirm unrelated numeric columns did not receive latency units.
12. Rename a field via transformation and observe whether the matcher still hits.

### Part C — Testing Value Conditions

13. If your version offers **Fields with values**, add a rule selecting fields by value/reducer supported in the editor; record which fields are selected.
14. Change the time range to check whether the selected field set shifts.
15. Compare with **Thresholds** coloring values over breakpoints, explaining the difference between selecting fields and coloring values.
16. Test 0, null, missing series, and a threshold boundary value.

### Part D — From Fields to Logs/Traces

17. Build a Table or panel containing an authorized real trace ID field.
18. Add a data link to that field and test opening the trace in Tempo using real UID/permissions if available.
19. In Explore Loki, inspect logs for the same service, environment, and time range; note if trace IDs are absent due to sampling.
20. Test under a Viewer role, then Save the dashboard and reopen in normal view mode.

### Self-Assessment Questions

1. Why do Query A and Query B need different units even when both carry `service="checkout"`?
2. When is a Ref ID matcher better than a name matcher, and vice versa?
3. Why does field matcher regex `^latency_.*` not filter log lines containing the word "latency"?
4. Does selecting fields via **Max > 5** (if supported) mean every point in the field exceeds 5?
5. Why do Thresholds and Value mappings not replace alert rules?
6. If a transformation renames a column, what must be re-verified in overrides?
7. Why can mapping null to 0 or setting unit percent never fix a query returning no data?

### Completion Criteria

| Criterion | Expected Evidence |
| --- | --- |
| Scope | Each override matches only its intended fields/queries |
| Unit | Requests/s, percent, and latency stay separated |
| Value | Status codes and boundaries present accurately |
| Data | Checked raw data, post-transformation outputs, and No data |
| Navigation | Field links to logs/traces open right context when permitted |
| Maintainability | Rules hold across query/variable edits or are updated together |
| Validation | PASS/FAIL/NOT TESTED backed by clear evidence |

## 17. Pre-Save Panel Checklist

- [ ] Know every field's meaning, unit, and true data scale.
- [ ] Identified query Ref IDs and data source UID without confusing the two.
- [ ] Used Standard options only for genuinely shared properties.
- [ ] Chosen Ref ID/name/regex/type/value matchers with exact scope.
- [ ] No overly broad regexes or overlapping rules corrupting Unit/Color/Display name.
- [ ] Re-verified post-transformation field names and types.
- [ ] Never used Display name to mask broken query math or missing labels.
- [ ] Thresholds match exact units and scales; never confused with alert rules.
- [ ] Value mappings applied only to fields sharing the same state contract.
- [ ] Colors, axes, legends, and tooltips stay clear across multiple series or units.
- [ ] Null, No data, and query errors are never colored "healthy" without basis.
- [ ] Data links point to valid Grafana/Tempo/Loki with proper permissions and context.
- [ ] Tested multiple time ranges, variables, and empty-series cases.
- [ ] Saved dashboard, reopened, and updated provisioning source if provisioned.

## 18. Key Takeaways

**Field overrides let a single Grafana panel present diverse fields faithfully to their semantics.** Pick **Query Ref ID** matchers when measurements tie cleanly to each query; **name/regex/type** matchers when data structures identify target columns or groups; and **value characteristics** only where supported by your version and verified directly. Only then configure units, colors, thresholds, status labels, and links.

Remember the boundaries among **selecting fields**, **reformatting displayed values**, **changing data via queries/transformations**, and **evaluating alerts**. Overrides never recover lost labels, fix broken math, invent missing series, or grant query access. A reliable panel ties cleanly to Prometheus/Loki/Tempo sources, displays clear units and scope, verifies cleanly in Explore, and preserves meaning as dashboards evolve.
