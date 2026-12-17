# Mapping Values to Readable Status Labels

## Learning Objectives

After this lesson, learners will be able to:

- Explain **Value mappings** in Grafana: converting query output numbers or strings into **human-readable status labels and colors** for viewers.
- Distinguish the four common mapping types: **Value**, **Range**, **Regex**, and **Special**; choose the right one for real data.
- Distinguish **Value mapping**, **Thresholds**, **transformations**, and **alert rules** so presentation is not confused with query logic or alerting mechanisms.
- Configure mappings on Stat, Table, Gauge, or supporting visualizations; apply field overrides when multiple fields have different meanings.
- Handle **0**, **missing samples**, **null**, **NaN**, unknown values, and unit changes carefully.
- Verify status labels on dashboards against real data from Prometheus, Loki, Tempo, or compatible backends for incident investigation.

## 1. From Machine-Readable Values to Human-Understandable States

An observability system may emit values like `0`, `1`, `2`, `0.037`, or strings like `READY`, `DEGRADED`. Computers and APIs understand these values, yet on-call engineers should not have to memorize every status code convention while scanning a dashboard.

For example, in an HTTP check status table:

| Target | Raw value | Confirmed interpretation |
| --- | ---: | --- |
| checkout-api-1 | 1 | Scrape succeeded |
| checkout-api-2 | 0 | Scrape failed |
| checkout-api-3 | No sample | Unverified |

If a panel shows only `1` and `0` without explanation, viewers might read them as "service up" and "service dead". For the Prometheus `up` metric, the accurate interpretation is **whether the target scrape succeeded or failed**, not a direct conclusion that the application's business logic is healthy or broken.

Grafana provides **Value mappings** to specify how a value or value class renders as **text** and, in supported visualizations, **color**. For example:

~~~text
Raw value 1 -> "Scrape succeeded" (green)
Raw value 0 -> "Scrape failed"    (red)
Null value  -> "Missing data"     (neutral)
~~~

These are **panel presentation rules**; they do not modify values stored inside Prometheus or change how exporters collect metrics.

> **Key principle:** Before naming a state, confirm the **underlying data definition**. The exact same number `0` can mean "zero errors", "unreachable", "no running tasks", or "invalid state" across different metrics.

## 2. Where Does Value Mapping Sit in the Grafana Data Flow?

~~~mermaid
flowchart TD
    A["Backend: Prometheus / Loki / compatible source"] --> B["Query and labels"]
    B --> C["Data returned to panel"]
    C --> D["Transformations / reduce if any"]
    D --> E["Field with value, type, and metadata"]
    E --> F["Value mappings / field overrides"]
    F --> G["Stat, Table, Gauge, State timeline..."]
    G --> H["Operator reads status and opens Explore if needed"]
~~~

The diagram illustrates the conceptual flow. Internal processing order and how visualizations apply mappings may vary across Grafana versions.

Distinguishing related tools:

| Tool | What does it change? | Example |
| --- | --- | --- |
| **PromQL/LogQL/TraceQL** | Selects and computes data at the backend per query semantics | Computing HTTP 5xx ratio or finding log lines |
| **Transformations** | Modifies, joins, reduces, or sorts returned data inside the panel | Joining tables by service, adding calculated columns |
| **Value mappings** | Replaces the **displayed** value with corresponding status text/color | `0` rendered as "Scrape failed" |
| **Thresholds** | Defines value bands/cutoffs to drive colors and visualization marks | Error rate > 5% uses warning color |
| **Field options / overrides** | Sets unit, decimals, display name, and per-field rules | Field `error_rate` formatted as % |
| **Alert rules** | Evaluates conditions on schedule and triggers notifications if configured | Alerting when error rate stays high |

**Value mappings are not alert rules.** A red tile on a dashboard does not automatically send notifications. Likewise, mapping `0` to "OK" does not make PromQL or panel math treat `0` as the string "OK"; calculations still require proper numeric types and units.

### 2.1. What Happens When a Panel Has Many Points Over Time?

A Time series panel has hundreds of points; a Stat panel typically displays one or more values reduced from the data using a **calculation** such as Last or Last (not null). If Stat picks the last point, the mapped label reflects **only the final value the panel uses**, not automatically "healthy for the entire hour".

In State timeline or status visualizations, discrete values can be rendered as colored and labeled state segments. However, showing **duration spans** depends on data, interpolation, and panel settings; mappings never synthesize missing samples or prove an event persisted between two scrapes.

## 3. Four Common Value Mapping Types

The configuration types below are standard Grafana concepts. Exact labels or UI details may change across versions, yet the design intent remains constant.

| Mapping type | Match condition | When to use? | Example |
| --- | --- | --- | --- |
| **Value** | Exact value | Discrete status codes | `0 → Failed`, `1 → Passed` |
| **Range** | Numeric interval | Operational severity based on continuous values | `0–1% → Normal` |
| **Regex** | String matching regular expression | Categorizing many patterned codes/strings | `^ERR_.* → Application error` |
| **Special** | Special values like null/NaN, when supported | Explicitly surfacing missing or invalid data | `Null → No data yet` |

### 3.1. Value: Mapping Discrete Values

Suppose an application exposes a custom metric `checkout_dependency_state` with documented semantics:

| Value | Metric meaning | Suggested label | Suggested color |
| --- | --- | --- | --- |
| 0 | Dependency normal | Operating normally | Green |
| 1 | Dependency responding slowly | Degraded performance | Yellow |
| 2 | Dependency unavailable | Outage | Red |

Here, Value mappings turn `0/1/2` codes into readable labels. These values, colors, and conventions are **specific assumptions of this illustrative metric**, not a universal standard for Grafana or OpenTelemetry metrics.

**Risk:** If another team defines `0` as "Down" and `1` as "Up", copying a `0 = Normal` mapping from an older dashboard will **invert the meaning**. Always check metric documentation and real data before applying.

### 3.2. Range: Mapping by Intervals

Suppose an `error_rate_percent` field is queried and scaled to **0–100**. The operations team agrees on illustrative bands:

| Percentage range | Label | Suggested color |
| --- | --- | --- |
| From 0 to under 1% | Within expected level | Green |
| From 1 to under 5% | Needs attention | Yellow |
| 5% and above | High impact | Red |

These are **illustrative lesson bands**, not default safety thresholds for real apps. Thresholds must come from SLOs, traffic, and impact agreed by operations.

When configuring Range mapping:

1. Confirm whether the numeric field is on a **0–100** or **0–1** scale.
2. Specify clearly which band owns boundaries 1% and 5% to avoid overlaps or gaps.
3. Test exact boundary values such as `0.99`, `1.00`, `4.99`, and `5.00`.
4. Handle out-of-range values, negatives, or values over 100 in case data becomes corrupted.

Never multiply by 100 in the query and then configure units/mapping logic as if values were still `0–1`. A raw ratio `0.05` means 5%, while `5` on a 0–100 scale also means 5%; their mappings must differ.

### 3.3. Regex: Mapping Patterned Strings

Suppose a status table from logs or a backend returns string values:

~~~text
ERR_TIMEOUT
ERR_DB
WARN_RETRY
OK
~~~

You can set a Regex rule:

~~~regex
^ERR_.*
~~~

to display values starting with `ERR_` as **"Application error"**. Another rule can match `^WARN_.*` as **"Warning"**.

Keep in mind:

- Regex should include **start anchors** and specific patterns to avoid unintended matches.
- This maps **values treated as strings**; it does not replace LogQL filters or parsers.
- Verify the field's data type and Regex mapping support on the chosen visualization.
- For detailed codes like `ERR_TIMEOUT` and `ERR_DB`, collapsing both into "Application error" hides useful distinctions. Allow viewing raw values in Table or Explore when investigating.

If the goal is **counting error logs**, use an appropriate LogQL query; do not wait until value mapping to classify log subsets for counting.

### 3.4. Special: Handling Special Data States

In supporting versions, Special mapping typically lets you match special value types such as **Null** or **NaN**, and possibly booleans or empty strings depending on field type.

Example:

| Input value/state | Suggested label | Real meaning to verify |
| --- | --- | --- |
| Null inside a field | No sample | Field exists, value is absent |
| NaN | Invalid value | Calculation output is not a finite number |
| Boolean true | Condition met | Only when the field represents a true/false check |
| Boolean false | Condition not met | Do not infer healthy/unhealthy if undefined |

**Crucial distinction:** a *Null value reaching the visualization* is not the same as a **query returning zero series altogether**. Null mapping applies only when the panel receives a field/value matching the mapped condition. If a query returns no results at all, the whole panel may display **No data** via panel empty-state handling, rather than a custom "No sample" cell.

Therefore, test both cases: **a field containing null** and **no series/fields returned**. If monitoring missing telemetry is required, design explicit absence signals or rules rather than relying solely on Null mapping.

## 4. Classic Case: Prometheus `up` and Common Misconceptions

Prometheus emits the `up` metric for monitored scrape targets. In Explore:

~~~promql
up{job="checkout"}
~~~

Depending on time and configuration, each target has an `instance` label and value:

- `1`: latest target scrape succeeded.
- `0`: latest target scrape failed.
- **No series**: cannot be assumed equivalent to `0`, since missing series have different causes (target removed from scope, wrong job, selected time range, missing data...).

A Grafana table might display:

| Instance | Raw `up` | Mapped label |
| --- | ---: | --- |
| checkout-api-1:8080 | 1 | Scrape succeeded |
| checkout-api-2:8080 | 0 | Scrape failed |
| checkout-api-3:8080 | No series in query | **Not** an automatically generated row |

Creating two Value mappings for the `up` result field:

~~~text
Value 1 -> "Scrape succeeded" (green)
Value 0 -> "Scrape failed"    (red)
~~~

Never label `up=1` simply as "Application healthy", because `up` proves only that the scrape succeeded—an API can still return HTTP 500s or fail checkout transactions.

### 4.1. Choosing the Right Visualization

**Table:** ideal when viewing many targets simultaneously with `instance`, job, and status. Apply the mapping only to the **up value field**, not to every numeric column like port, timestamp, or request count.

**Stat:** suitable for one target or a few summary values. Know whether Stat uses **Last**, **Last (not null)**, or another reducer; with multiple series, check how the panel renders each series.

**State timeline/Status history:** suited for tracking 0/1 state transitions over time. Inspect how gaps/nulls render, and never bridge a data gap as "Scrape succeeded" simply because the prior sample was 1.

### 4.2. Follow-Up Investigation Questions

When a target shifts from "Scrape succeeded" to "Scrape failed", open Explore and check:

1. Was the target replaced or removed from scrape discovery?
2. Was it a timeout, TLS, network, authentication, or exporter error?
3. Are application requests/s, HTTP 5xx, and latency metrics still present?
4. Do Loki logs and Tempo traces distinguish instrumentation faults from business errors?

Status labels **guide where to look next**, rather than serving as complete proof of incident cause.

## 5. Mapping an Error Ratio into Three Readable Levels

Suppose checkout exposes counter `http_requests_total` with labels `service`, `environment`, and `status`. An illustrative PromQL query computing HTTP 5xx ratio as **0–100%**:

~~~promql
100 *
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[5m]
  )
)
~~~

Before deploying, confirm real metrics and labels, valid counter samples, and positive denominator (total request rate). If there are no requests or no error series, the output may be empty, infinite, or invalid depending on data and expression. **Never treat all empty results as 0% errors.**

For example, operations may agree on:

~~~text
0 <= HTTP 5xx rate < 1%     -> "Within expected level"
1% <= HTTP 5xx rate < 5%    -> "Needs attention"
HTTP 5xx rate >= 5%         -> "High impact"
No valid number             -> "Unverified"
~~~

In a **Stat** panel:

- **Value mappings / Range** convert numeric results into the labels above.
- **Color** distinguishes severity when supported by the visualization and color mode.
- **Unit** matches the computed % scale.
- **Reduce calculation** must fit: last point, point average, or full-window ratio have different meanings.

### 5.1. Why Not Apply One Fixed Band Everywhere?

A route with 1 failed request out of 2 requests has a 50% error ratio, yet its overall impact may be smaller than a route with 500 errors out of 10,000 requests (5%). When coloring "High impact" purely from a ratio, viewers also need **traffic volume**, duration, SLO, and business criticality.

Pair an **overview status Stat** with **Time series for error ratio and throughput**, plus data links to Explore to isolate routes or instances. Mappings improve readability; they do not replace understanding denominators, calculation windows, and metric reliability.

### 5.2. Mixing Up Percentages and Fractions

If the query **does not multiply by 100**, the result might be `0.03` meaning 3%. If a range mapping uses cutoffs `1` and `5` as though values were 0–100%, `0.03` gets labeled "Within expected level" even though errors are 3%.

Verify explicitly:

| Query data | Value representing 3% | 5% warning mark on matching scale |
| --- | ---: | ---: |
| Fraction `0–1` | 0.03 | 0.05 |
| Percent `0–100` | 3 | 5 |

At the same time, pick the matching Grafana unit so `3` does not display as `300%` under a 0–1 unit. After editing, test boundary values before saving the dashboard.

## 6. Value Mappings vs. Thresholds: When to Use Which?

Both can encode state with color, yet their goals differ.

### 6.1. Value Mapping Prioritizes Status Text

Example discrete field:

~~~text
0 -> "Normal"
1 -> "Degraded"
2 -> "Outage"
~~~

On-call engineers need to **read words** or state names. Value mapping fits because every numeric code has a clear textual meaning.

### 6.2. Thresholds Prioritize Position on a Numeric Scale

Example HTTP 5xx rate:

~~~text
< 1%      : green band
1% to 5%  : yellow band
>= 5%     : red band
~~~

When the goal is **seeing the exact numeric value alongside severity**, use thresholds to color Stat/Gauge/Time series while still letting viewers read `3.7%` instead of just "Needs attention". When the goal is a **compact status badge**, Range value mapping may fit better.

### 6.3. Never Assume Panel Colors Are Alerts

Color thresholds or color mappings **do not replace Grafana Alerting**. A red panel is only noticed when someone looks at the dashboard. Proactive notifications require an alert rule with:

- Clear query/expression and evaluation schedule.
- Threshold or SLO condition matching the data.
- Evaluation window, pending duration, and No data/execution error handling.
- Contact point, notification policy, or notification channel.

Never assume a Value mapping rule is automatically evaluated as an alert condition. **Alert logic must be defined and tested separately.**

### 6.4. Be Careful Combining Mappings and Thresholds

If the same field has both mapping colors and threshold colors, which color wins can depend on visualization, Color mode, or field settings. Check the live panel output directly instead of assuming one universal precedence rule across all visualizations/versions.

Design recommendation: enforce **one consistent message**. Never let "Outage" render in green or "Within expected level" render in red due to conflicting configuration layers.

## 7. Configuration Steps in the Grafana UI

Menu labels and placement vary by version and permissions. General workflow:

1. **Open the dashboard**, select a panel, or add a new panel.
2. **Select data source and query**. Run the query and verify raw values and units before styling.
3. **Choose the right visualization**: Stat for summary status, Table for many entities, State timeline/Status history for state changes over time, or another mapping-capable panel.
4. Under field configuration, locate **Value mappings** and click **Add value mapping** (or equivalent).
5. Pick **Value / Range / Regex / Special** matching the data type. Enter match rules, display text, and color if needed.
6. If the panel has multiple fields, use **Field overrides** to target the exact column or series being mapped. Do not apply one status rule to fields with different meanings.
7. Set **Unit**, decimals, calculation, color mode, and display options; verify the mapping renders properly on that visualization.
8. Test valid values, boundary values, invalid values, null, and total No data.
9. **Apply and Save dashboard** per UI workflow. Reopen the dashboard to confirm settings persisted beyond the Edit session.

### 7.1. In Table: Map Only the Status Column

Suppose a query or transformation returns:

| instance | scrape_status | requests_per_second |
| --- | ---: | ---: |
| api-1 | 1 | 120.5 |
| api-2 | 0 | 0.0 |
| api-3 | 1 | 95.2 |

Apply mapping:

~~~text
Field: scrape_status
  1 -> "Scrape succeeded"
  0 -> "Scrape failed"
~~~

**Do not** apply this mapping to `requests_per_second`: there, `0.0` means zero requests measured, not scrape failure. Use a Field override matching field name `scrape_status` to prevent mix-ups.

After setup, check the appropriate cell display mode (e.g., text color or background color) if you want mapping colors visible; color support depends on version and visualization. Label text should remain clear even without color.

### 7.2. In Stat: Pick the Right Calculation

If a query returns `1, 1, 0, 1` over time, a Stat using `Last` displays `1 → Scrape succeeded`. That **does not mean every scrape in the window succeeded**, since a `0` occurred earlier.

If the question is "Were there any scrape failures in the past 15 minutes?", **change the calculation or query**, e.g.:

~~~promql
min_over_time(up{job="checkout"}[15m])
~~~

For a target with sufficient data, if a `0` sample occurred inside the window, the min will be `0`. Yet when **no samples exist** in the window, the expression may return no series and must not be assumed equal to `1`. Furthermore, `min_over_time` cannot detect failures occurring between scrapes without samples.

Title the panel **"Continuous scrape success over 15m?"** if its true definition is the minimum of `up` in the window, mapping `1 → "No scrape failures recorded"`, `0 → "Scrape failure occurred"`. That title is far more accurate than "Service always healthy".

### 7.3. In State Timeline: Preserve Time Semantics

When discrete 0/1/2 state metrics are emitted over time, map them to:

~~~text
0 -> "Operating"
1 -> "Degraded"
2 -> "Outage"
~~~

When reading state bands, check how the panel handles **gaps**, nulls, and missing segments. A long green bar might come from holding the last state or connecting points per panel settings, rather than proving the application reported "Operating" at every second.

To conclude exact downtime duration, you need an explicit state definition, collection granularity, and duration calculation method.

## 8. Combining Mappings with Explore, Logs, and Traces

Value mappings often live on overview panels, yet incident investigation still moves from **status** to **evidence**.

### 8.1. Metrics: Spotting Service Degradation

For example, a Stat showing checkout status via `checkout_dependency_state` or Prometheus error ratio. When it shows "Degraded", operators pivot to Time series of HTTP 5xx, p95 latency, and throughput to determine **when it started and what scope is affected**.

### 8.2. Logs: Reading Actual Events in Loki

Illustrative Explore query:

~~~logql
{service_name="checkout", environment="production"} |= "timeout"
~~~

If a Loki log stream or table has a string field `level` holding `INFO`, `WARN`, `ERROR`, you can map them to "Info", "Warning", "Error" in a supporting table. Still, mapping level labels **does not alter log content** or incident severity.

To chart error log counts over time, use a LogQL metric query:

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout",environment="production"} |= "ERROR" [5m]
  )
)
~~~

The output unit is **matching log lines in a 5-minute window**, not failed request ratio. Set the proper name and unit before applying thresholds or status labels.

### 8.3. Traces: Pinpointing Slowness in Tempo

Illustrative TraceQL query:

~~~traceql
{ resource.service.name = "checkout" }
~~~

This finds matching traces if the system instruments that attribute. For a given trace, inspect spans, durations, and dependency trees in Explore/Tempo. A Stat mapping never replaces span waterfalls or automatically deduces root cause.

A helpful investigation path is:

~~~text
Stat "Degraded"
   -> Time series HTTP 5xx and latency
   -> Explore Loki by service/time range
   -> Trace ID in logs (if present)
   -> Tempo Trace view
~~~

Prerequisites: matching data source UIDs, permissions, environment, labels, and trace context links. Without a trace ID or when sampling drops a request, opening the exact trace cannot be guaranteed.

## 9. Avoiding Misleading Viewers with Labels and Colors

| Mistake | Why dangerous? | How to fix |
| --- | --- | --- |
| Mapping `0` to "OK" without reading metric docs | Some metrics use 0 for failure | Verify semantics of each field |
| Mapping `up=1` to "Application healthy" | Only proves scrape succeeded | Label "Scrape succeeded"; track business SLIs separately |
| Converting all nulls to "OK" | Hides missing data or ingest faults | Label "Unverified"; inspect collection pipeline |
| Treating a query returning no series as a Null cell | Null mapping cannot fire without a field/series | Handle panel No data state separately |
| Using thresholds 1 and 5 on 0–1 data | Wrong percentage mapping | Align scales, units, and test boundaries |
| Coloring red in Value mapping and assuming alerts run | No proactive notifications sent | Configure and test a separate alert rule |
| Using Last not null to show "OK" after telemetry stops | Retains stale values and hides outages | Check data freshness and No data policy |
| Applying one status mapping to all table columns | A `0` throughput column gets read as failure | Use field overrides targeting exact columns |
| Using color only, hiding text | Inaccessible and unclear in print/screenshots | Display explicit labels; color is supplemental |
| Overlapping or gapped Range bands | Boundary values get unpredictable labels | Check every boundary value and rule order |
| Overly broad Regex string mapping | Distinct failures collapse into "Error" | Write specific regexes; keep raw values accessible |
| Status from one target titled as whole service | Misjudges blast radius | Match title to scope or write proper aggregate query |
| Green mapping on error ratio with no traffic | Misses tiny sample size / zero requests | Display throughput and sample counts alongside |

### 9.1. Color Conventions Should Be Consistent

An intuitive convention is:

- **Green:** normal or meeting defined criteria.
- **Yellow/orange:** needs attention or degraded.
- **Red:** critical breach or outage.
- **Gray/neutral:** unknown, missing samples, or unverified.

This is a display convention, not a health guarantee. If your organization uses another palette, keep it consistent with a legend. Never rely on color as the sole communication channel due to color-vision differences and grayscale screenshots.

## 10. Operational Scenario: Checkout Status Codes

Suppose the application emits `checkout_dependency_state`:

~~~text
checkout_dependency_state{dependency="payment",environment="production"} 0
checkout_dependency_state{dependency="inventory",environment="production"} 1
checkout_dependency_state{dependency="fraud",environment="production"} 2
~~~

The development team confirms:

| Raw value | Mapping text | Mapping color |
| --- | --- | --- |
| 0 | Operating normally | Green |
| 1 | Degraded | Yellow |
| 2 | Outage | Red |
| Null | Unverified | Gray |

In Grafana:

1. Use **Table** to list each dependency and its raw/status field.
2. Apply **Value mappings** to the status field, not the dependency name column.
3. Set a **field Display name** like "Dependency status" to avoid ambiguous `Value` columns.
4. Verify three dependencies produce three rows; if a query aggregates them into one number, mapping cannot recover lost dependencies.
5. When payment shifts to "Outage", open dependency time charts and checkout impact metrics to inspect progression.
6. Open Explore Loki/Tempo in the same environment and time range to find payment errors and related request traces.

### 10.1. What If the App Emits Code 3 Outside the Spec?

Never map `3` by guesswork to "Normal" or "Outage". Check the new code's meaning and update metric docs/mappings in a controlled way. While unclear, a neutral fallback label or showing the raw value exposes the unexpected code better than hiding it.

### 10.2. What If Payment Stops Returning a Series?

Having no payment row in the Table is **different** from having a payment row with value 0. Inspect ingestion, labels, time range, targets, retention, and permissions. If product requirements demand every dependency always appear even when telemetry drops, design an **entity catalog source** or appropriate synthetic query; Value mappings do not manufacture missing rows.

## 11. Pre-Sharing Dashboard Checklist

- [ ] Verified the definition of each raw value from instrumentation or API, never guessing from field names.
- [ ] Chose the right mapping type: Value, Range, Regex, or Special.
- [ ] Verified unit and 0–1 vs. 0–100 scale before configuring Range.
- [ ] Kept text concise, unambiguous, and honest about what the metric actually measures.
- [ ] Tested 0, boundary values, out-of-range values, null, NaN, and complete No data.
- [ ] When multiple fields exist, applied mappings only to target fields via overrides.
- [ ] Selected visualization-supported coloring consistent with text labels.
- [ ] Verified Stat uses the right calculation and does not mask stale failures or missing telemetry.
- [ ] Cross-checked data in Explore with matching UID, time range, labels, environment, and tenant.
- [ ] Did not confuse color mappings/thresholds with a configured alert rule.
- [ ] Added links or paths to metrics, logs, and traces when status requires deep verification.
- [ ] Saved dashboard and reopened it under a realistic viewer role to confirm behavior.

## 12. Practice Exercises

### Exercise A — Mapping Discrete Status Codes

A hypothetical `queue_processor_state` field defines `0 = IDLE`, `1 = RUNNING`, `2 = FAILED`.

1. Create a Table or Stat displaying this field.
2. Configure three **Value mappings** with accurate English labels.
3. Assign consistent colors; explain why `IDLE` does not necessarily have to be red.
4. Test value 3 and null, describing appropriate behavior.
5. Explain the difference between "no valid value" and "query returned no series".

**Reference hint:** `0 → Idle`, `1 → Running`, `2 → Failed`; colors must reflect operational meaning. Value 3 requires confirming the new definition; null should be marked unverified, not mapped to normal.

### Exercise B — Mapping Error Ratio

PromQL provides checkout error ratio as a **0 to 1 fraction** with hypothetical results:

~~~text
0.004
0.016
0.075
null
~~~

1. Define three status bands corresponding to under 1%, 1% to under 5%, and 5% and above.
2. Write the boundaries **matching the 0–1 scale**.
3. State the label/color of each value under your bands.
4. Explain why null cannot default to 0% errors.
5. Explain how tiny denominator counts can cause sharp error-ratio swings.

**Reference hint:**

| Value | Percentage | Label |
| --- | ---: | --- |
| 0.004 | 0.4% | Within expected level |
| 0.016 | 1.6% | Needs attention |
| 0.075 | 7.5% | High impact |
| null | Unknown | Unverified |

### Exercise C — Diagnosing a Real-World Panel

A Stat panel queries `up{job="checkout"}`, maps `1 → Healthy`, `0 → Down`, and uses **Last (not null)**. After the exporter stops sending data, the panel remains green for a while.

1. List at least three reasons viewers could be misled.
2. Propose more accurate labels for the `up` metric.
3. Explain why data freshness and No data behavior must be checked.
4. Suggest an additional Time series or State timeline to inspect scrape history.
5. Describe the path from anomalous status to logs/traces to verify business impact.

**Hint:** Distinguish scrape success, business health, last non-null point, absent series, and collection timestamps. Never conclude the app is healthy purely from a green Stat.

### Self-Evaluation

A solution meets expectations when the learner **does not invert code meanings**, **does not mix up percentage scales**, **does not hide missing data**, scopes mappings to the right field, and understands that display colors/text neither configure alerts nor alter source data.

## 13. Takeaways

**Value mappings turn technical values into readable status labels without altering underlying data.** Use **Value** for discrete codes, **Range** for defined numeric bands, **Regex** for patterned strings, and **Special** for special values where supported by the visualization. Always confirm metric semantics, data types, units, boundaries, and missing-data scenarios before labeling anything "Normal", "Degraded", or "Outage".

In Grafana, mappings and thresholds help operators scan dashboards quickly; alert rules, backend queries, and Explore links serve distinct purposes. When an abnormal status label appears, follow up across metrics, logs, and traces for the exact service, environment, and time window rather than treating panel colors as the final verdict on root cause.
