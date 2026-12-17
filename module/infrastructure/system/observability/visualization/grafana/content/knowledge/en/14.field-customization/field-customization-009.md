# Keeping Units and Presentation Consistent Across Grafana Panels

## 1. Why Should the Same Data Not Look Like Different Quantities?

When designing Grafana dashboards, learners often build each panel independently: **Stat** for latest error ratio, **Time series** for error ratio history, **Gauge** for resource utilization, and **Table** to compare services. If each panel picks its own units, precision, colors, reduction mode, or time window, on-call engineers may see **0.024**, **2.4%**, **2.4**, and **red/green colors** without knowing whether they describe **the exact same quantity**.

In the **Field Customization** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module, the goal is designing dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to investigate incidents. A dashboard with consistent units and presentation rules lets teams **compare across panels reliably**, spot anomalies, and drill down without guessing each chart's conventions.

After this lesson, learners will be able to:

1. Build a **display contract** for a metric group: quantity, source, raw unit, Grafana unit, formula, precision, and time semantics.
2. Synchronize **units, decimals, min/max, thresholds, colors, legends, display names, and value mappings** across panels sharing the same semantics.
3. Distinguish **visual consistency** from **measurement consistency**: matching colors, names, or units do not turn two distinct measurements into one.
4. Check **Range/Instant, Reduce, time range, step, variables, and transformations** to avoid comparing numbers from different contexts.
5. Configure field standard options, overrides, library panels/provisioning where appropriate, and verify with Explore, Table, and Query inspector.
6. Catch common pitfalls: multiplying percentages twice, mixing seconds/milliseconds, comparing one source's p95 with another's average, rounding to 0, masking `No data`, or assigning arbitrary threshold colors.

> **Principle:** Two panels are comparable only when they share **the same quantity definition, population, time window, and unit**; colors, names, decimals, axes, and layout should help viewers recognize that alignment. **Uniform styling cannot rescue inconsistent formulas.**

## 2. Four Layers to Align, Not Just One Unit Field

```mermaid
flowchart LR
    S[Source & instrumentation<br/>what does metric/log/trace mean?]
    Q[Query & calculation<br/>rate, sum, ratio, quantile]
    F[Data frame / Reduce<br/>series, time, values]
    P[Field presentation<br/>unit, decimals, name,<br/>thresholds, color]
    V[Panel + dashboard<br/>time range, links, access]
    S --> Q --> F --> P --> V
```

### Layer 1 — Measurement Definition at the Source

For instance, Prometheus counter `http_requests_total` at **ingress** may count differently from a counter of the same name inside the **service**. Loki counts **log lines**; Tempo stores **spans/traces** (subject to sampling). Labeling all three "Errors" does not mean they measure the same failed requests.

### Layer 2 — Query and Expression Producing the Quantity

Raw counters differ from `rate(counter[5m])`; `increase(counter[30m])` differs from `rate`; p95 differs from mean; error ratio differs from error count. Consistent charts require consistent **formulas and measurement points**, not merely consistent display units.

### Layer 3 — Time Range, Reduction, and Transformations

A Stat using `Last` can differ from a Gauge using `Max` despite identical PromQL and units. Two Time series using 5-minute vs. 30-minute rate windows react differently to spikes. Transformations like Calculate field, Reduce, Group by, and Join can produce **different displayed values** without modifying backend data.

### Layer 4 — Presentation and Interaction Rules

Units, decimals, axis min/max, field overrides, colors, and mappings primarily govern **how values are read**. Uniform rules keep viewers from mentally converting "seconds" in one panel and "milliseconds" in another, or assuming "red" always means equal urgency.

**Consistency does not mean every panel uses the same unit or color.** CPU cores, requests/s, seconds, and error ratios are **distinct** quantities; each needs its own unit and rules, applied **consistently everywhere that quantity appears**.

## 3. Establishing a "Display Contract" for a Metric Group

Before creating multiple panels, draft a table describing your team's quantities. Example of an **illustrative convention** for service `checkout`:

| Standard Metric | Calculation / Raw Value | Grafana Unit | Presentation to Keep Consistent |
|---|---|---|---|
| **HTTP throughput** | `sum(rate(http_requests_total[...]))`, requests/s | requests/s | 0–1 decimals depending on scale; legend "Traffic" |
| **HTTP 5xx ratio** | `5xx rate / all rate`, 0–1 ratio | **Percent (0.0–1.0)** | Usually 1–2 decimals; identical SLO thresholds |
| **HTTP p95 duration** | `histogram_quantile(...)`, seconds | **seconds** | Equivalent ms if formatter supports; shared rule across panels |
| **CPU usage** | `rate(container_cpu_usage_seconds_total[...])`, cores | CPU cores | Do not display % without a denominator |
| **Memory used** | A well-defined memory bytes metric | Bytes (SI/IEC per policy) | Same system e.g. MiB/GiB; never mix MB and MiB |
| **Queue utilization** | `queue_depth / queue_capacity`, 0–1 ratio | Percent (0.0–1.0) | Min=0, Max=1; thresholds tied to capacity |
| **Timeout log rate** | `rate(LogQL...[5m])`, log lines/s | log lines/s | Name explicitly includes "log", never "HTTP error rate" |
| **Scrape success** | `up`, 0 or 1 per target | Numeric/status | Map 1="Scrape OK", 0="Scrape failed"; No data separate |

Metric names, labels, and formats here are **lesson assumptions**. Verify real environments in Explore before applying. Teams can maintain this table in internal documentation or dashboard guidelines.

### 3.1. Properties to Lock Down per Metric

A minimal "display contract" should state:

- **Meaningful name:** "HTTP 5xx ratio", not just "Errors".
- **Source and measurement point:** Prometheus at ingress vs. service; which Loki/Tempo pipeline.
- **Population:** service, environment, region, route, tenant, and included entities.
- **Formula:** numerator/denominator, aggregation, counter/histogram handling.
- **Calculation window:** `rate(...[5m])` or `$__rate_interval`, Instant vs. Range.
- **Raw unit and display unit:** 0–1 ratio, 0–100 percent, seconds, bytes, cores...
- **Precision:** decimal places and when tooltips must expose exact values.
- **Scale and thresholds:** min/max, good/bad direction, authority behind warning/critical levels.
- **No data/staleness:** when data is insufficient and whether the last sample counts as current.
- **Interactivity:** filter variables, data links, descriptions, permissions, and on-call actions.

Not every metric needs **color thresholds**. High traffic can mean healthy sales or anomalous overload depending on context; painting ">1000 req/s" red without capacity tests or SLOs misleads viewers.

## 4. Standardizing Units: Right Domain Before Visual Polish

### 4.1. 0–1 Ratios vs. 0–100 Percentages

This is the most common source of number mismatch when Stat, Gauge, Table, and Time series panels are built by different people.

| Query/Raw | Meaning | Right Unit | Viewer Reads |
|---:|---|---|---|
| `0.024` | 0–1 error ratio | **Percent (0.0–1.0)** | 2.4% |
| `2.4` | Multiplied by 100, 0–100 domain | **Percent (0–100)** | 2.4% |
| `0.024` | Error ratio, given Percent (0–100) | **Wrong choice** | 0.024% — 100x too low |
| `2.4` | Multiplied by 100, given Percent (0.0–1.0) | **Wrong choice** | 240% — 100x too high |

In the `error_ratio=0.024` example, if queries **do not multiply by 100**, all Stat, Gauge, Time series, and Table panels use **Percent (0.0–1.0)**. If a panel intentionally uses a `×100` query, document it clearly and use **Percent (0–100)** with matching thresholds.

**Unit is a presentation layer** and does not alter backend measurement definitions. Yet it directly shapes how on-call reads numbers, so "which unit for which raw value" rules must be cross-tested.

### 4.2. Seconds, Milliseconds, and Quantile Estimates

If a Prometheus metric ends in `_seconds`—such as classic histogram `http_request_duration_seconds_bucket`—`histogram_quantile()` typically returns **seconds**. Choose unit **seconds** so Grafana formats appropriately (displaying 0.25 s or 250 ms depending on formatter and settings).

Do not take raw `0.25 seconds` and select unit **milliseconds** hoping Grafana multiplies to 250 ms: assigning the wrong unit to raw data can make it read as 0.25 ms. To actively convert numbers into milliseconds for downstream computations, **multiply by 1000 in the query/transformations** and then set unit **milliseconds**.

When one dashboard shows p50/p95/p99, all must share:

1. Scope and unit (`seconds` or consistent real conversion).
2. Measurement type (e.g., server request duration) and matching evaluation window.
3. Valid quantile formula over instrumented histograms.
4. Clear notes that "p95" is not mean, max, or a single trace's duration.

If one panel shows **Prometheus p95 request latency** and another shows **a single 800 ms span in Tempo**, sharing unit milliseconds **does not make the two quantities equivalent**.

### 4.3. Bytes, Bits, SI, and IEC

For memory/disk sizes, raw values are usually **bytes**. Grafana offers byte display units in SI or IEC prefixes, e.g.:

\[
1\ \mathrm{MiB} = 1{,}048{,}576\ \mathrm{bytes},\quad
1\ \mathrm{MB} = 1{,}000{,}000\ \mathrm{bytes}
\]

If Panel A displays **MiB/GiB** and Panel B displays **MB/GB** silently, two numbers differ despite identical raw bytes. Adopt a reasoned convention (e.g., IEC for memory, SI or IEC for storage per platform) and keep it consistent across the metric group. Never label raw `bytes` as `Mb` (megabits).

### 4.4. CPU Cores Are Not Automatically CPU Percent

In Prometheus, `rate(container_cpu_usage_seconds_total[5m])` returns **CPU-seconds/second**, generally interpreted as **cores used**. `0.8` means ~0.8 core; this equals **80%** only if the appropriate denominator is **1 core**.

To show CPU utilization %, identify the container/pod/node capacity or quota and compute the ratio in the query/transformations. **Setting unit Percent 0–1 does not invent a denominator.** On panels comparing pods, a 1-core-limit pod and a 4-core-limit pod need explicit normalization when comparing saturation.

### 4.5. Count vs. Rate

| Query or Measurement | Right Unit | Panel Label Should Clarify |
|---|---|---|
| Raw counter `http_requests_total` | Cumulative count, with resets | "HTTP cumulative count" when actually needed |
| `rate(http_requests_total[5m])` | requests/second | "HTTP requests/s" |
| `increase(http_requests_total[30m])` | requests in 30m window (extrapolated) | "Requests over 30m" |
| Loki `count_over_time({selector}[5m])` | log lines in 5m | "Timeout log lines / 5m" |
| Loki `rate({selector}[5m])` | log lines/second | "Timeout log lines/s" |

Never label a 30-minute count in one panel and a per-second rate in another both as "Traffic". If comparing two measures, keep their distinct units visible and explain the conversion or window.

## 5. Standardizing Decimal Places Without Hiding Small Signals

**Decimals** is display formatting and usually leaves raw data-frame values unchanged. For raw error ratio `0.02483` with unit Percent (0.0–1.0):

| Decimals | Expected Display (Standard Rounding) | Raw |
|---:|---:|---:|
| 3 | 2.483% | 0.02483 |
| 2 | 2.48% | 0.02483 |
| 1 | 2.5% | 0.02483 |
| 0 | 2% | 0.02483 |

**Do not enforce "one decimal place on every panel" regardless of data type.** A 0.012 s p95 needs enough precision not to collapse into 0.0 s; a 0.004% error ratio rounds to 0% if truncated to one digit. Integer counts should not show meaningless trailing `.00`.

A practical policy:

- **Integer counts:** 0 decimals unless an average yields fractional estimates.
- **Percentages:** 1–2 decimals on overview dashboards; more digits when values are low and SLOs are tight.
- **Latency:** seconds with automatic prefixing or decimals suited to magnitude; never force everything to 0.0.
- **Bytes:** appropriate prefixing, usually 1–2 decimals if needed.
- **Auditable values:** offer Table/tooltip/Explore access for full raw precision rather than relying on rounded labels.

The goal is **comparable granularity for the same quantity**, not equal character counts across panels. On-screen precision never exceeds instrumentation precision.

## 6. Consistent Naming and Legends to Prevent Entity Confusion

Panel titles should express **quantity + entity + required calculation/context**, rather than vague words:

| Ambiguous Name | Suggested Name | Why |
|---|---|---|
| "Requests" | "HTTP requests/s by service" | Separates rate from cumulative count |
| "Errors" | "HTTP 5xx ratio – checkout" | Separates 5xx ratio from ERROR logs |
| "Latency" | "HTTP server p95 duration" | Specifies quantile and measurement point |
| "CPU" | "Container CPU usage (cores)" | Prevents misreading as % |
| "Timeouts" | "Loki timeout log lines/s" | Separates log lines from request counts |
| "Health" | "Prometheus scrape success" | `up` is not end-to-end application health |

Across panels, **legends** should apply consistent naming for service/region/route/pod. If three Time series plot "checkout", "catalog", "payment", standardize series names so colors and visual cross-referencing stay stable. If one source uses `service` and another `service_name`, map/filter intentionally; **changing Display name does not modify backend labels**.

### 6.1. Display Name vs. Transformation Renaming

**Display name** adjusts how a field name renders; it does not rename metrics, labels, or query values. Transformations like **Organize fields** can alias/hide/reorder fields inside the panel's output data frame, affecting downstream steps without altering backend schemas.

If one panel displays `checkout` and another displays `service=checkout`, standardize Display name/legend conventions so viewers do not think they are two distinct entities.

### 6.2. Purposeful Titles, Detailed Descriptions

Titles and legends must stay short for quick scanning; **Descriptions** can hold formulas, raw units, coverage, time windows, thresholds, and caveats. Do not cram full PromQL into titles. When linking to Explore, pass matching service/tenant/time range so viewers inspect the underlying query cleanly.

## 7. Aligning Colors and Thresholds with Operational Semantics

Consistent colors mean **the same color conveys the same operational meaning within the same metric class**, not "redder means bigger" everywhere.

| Quantity Type | Direction to Watch | Example Display Rule |
|---|---|---|
| HTTP 5xx ratio | Higher is worse | Green → yellow → red above approved error thresholds |
| Disk used % | Higher is worse | Yellow/red when nearing full |
| Availability/success ratio | Lower is worse | Red → yellow → green as target is met |
| Remaining capacity % | Lower is worse | Red when remaining capacity is very low |
| CPU cores / requests/s | No universal threshold | Color by series or capacity-backed thresholds once verified |
| Scrape success | 0/1 per target | 0 = scrape failed, 1 = scrape succeeded; missing separate |

### 7.1. Set Thresholds in **Raw** or Post-Transform Values

Suppose an **illustrative** rule for 5xx ratio is: under 1% normal, ≥1% attention, ≥3% critical.

If queries return **0–1 ratios**, configure Standard options:

- Unit: **Percent (0.0–1.0)**.
- Threshold mode: **Absolute**.
- Base: green; warning: `0.01` yellow; critical: `0.03` red.

If queries or Calculate field multiply by `100` to return **0–100 percents**, keep the same intent while updating:

- Unit: **Percent (0–100)**.
- Absolute Thresholds: **1** and **3**, not 0.01/0.03.

**Thresholds and Units must share the same value domain.** If Stat uses warning 0.01 while Gauge uses warning 1 when both queries return 0.024, panel colors contradict each other despite both displaying 2.4%.

### 7.2. Percentage Thresholds Differ from Unit Percent

Grafana lets you pick **Absolute** or **Percentage** threshold mode. **Percentage thresholds** measure relative position between field **Min and Max**, not "HTTP error percent". On a 10–30 scale, 75% equals raw **25**.

For auditable fixed SLOs, use Absolute in **raw units** consistently. In Gauge/Bar gauge, align Min/Max too: one Gauge with Max=0.05 and another with Max=1 for the same 2.4% ratio show starkly different fill levels despite both reading "2.4%".

### 7.3. Series Identity Colors vs. Status Colors Are Different Conventions

- **Series colors:** a fixed color identifying `checkout` across charts.
- **Threshold/status colors:** value-driven colors shifting green → yellow → red.

If pinning checkout's color while also using threshold colors on the same panel, decide which takes priority: in Time series, threshold-colored lines erase series identity; in Stat/Gauge, threshold colors work well. **Never apply one convention blindly across all visualizations without testing readability.**

Color must never be the sole cue: use titles, numbers, threshold markers, legends, and descriptions so color-vision-deficient viewers still understand.

### 7.4. Panel Thresholds Are Not Alert Rules

A panel turning red **does not trigger** Grafana Alerting notifications. Alert rules manage their own queries, Reductions, evaluation intervals, pending periods, No Data/Error handling, and routing. When building both, align **quantity, window, and threshold semantics**, and verify compatibility explicitly.

Never repeat red coloring merely for "high values" when a metric lacks defined good/bad bounds.

## 8. Aligning Time Range, Step, Query Type, and Reduction

Two panels with identical units still cannot be compared if they **represent different points in time**.

| Component | Example Difference | Consequence |
|---|---|---|
| **Dashboard time range** | Panel A uses Last 15m; Panel B overrides to Last 24h | Comparing "current" values misleads |
| **Instant vs. Range** | Stat uses Instant; Time series uses Range | Single evaluation point differs from historical curve |
| **Reduce** | Stat `Last`, Gauge `Max` over 1h | Gauge stays red from a past spike while Stat recovered |
| **Rate window** | `rate(counter[1m])` vs. `rate(counter[15m])` | Same requests/s unit, different spike sensitivity |
| **Step / max data points** | 30s/point vs. 5m/point | Different smoothing and visible peaks |
| **Timezone** | UTC vs. Asia/Ho_Chi_Minh | Different clock labels for identical timestamps |
| **Refresh** | 10s vs. 1m, differing ingest lag | "Latest" points differ in freshness |

### 8.1. Comparing Two Visualizations of the Same Metric

Suppose **Time series – Checkout 5xx ratio** uses a Range query with `rate(...[$__rate_interval])`, next to **Stat – Checkout 5xx ratio current**.

To compare final values cleanly:

1. Ensure both share Prometheus data source/tenant, selectors, population, and formula.
2. Check Stat's Instant evaluation time vs. Time series' final point; they can differ by step/refresh.
3. Verify no hidden time override, time shift, or undocumented Mean/Max Reduce exists.
4. Set identical Unit Percent (0–1), decimals, and thresholds; if numbers still diverge, debug queries/data before blaming formatting.

**An Instant query using `rate(counter[5m])` still evaluates over a 5-minute window**, just at a single timestamp. And if `$__rate_interval` adapts to panel resolution, two panels may compute over different windows; inspect the interpolated query.

### 8.2. Last, Last Not Null, Mean, and Max Mean Different Things

Suppose error ratios across four timestamps are 1%, 7%, 3%, 2%:

- **Last = 2%**: final point available.
- **Max = 7%**: highest peak in the window.
- **Mean = 3.25%**: simple average of the four ratios in this example.

Never title a Max panel "Current error ratio". Also, **the mean of per-step ratios does not necessarily equal the overall window error ratio**, since request counts vary at each step. For a whole-window error ratio, compute **total errors / total requests** over the same population—never rely on Reduce Mean.

**Last not null** can hold old values if the backend stops sending samples. Distinguish "Last known" from "current"; add freshness or scrape status checks on operational dashboards.

## 9. Standardizing Presentation Across Visualizations

### 9.1. Stat: Summarize One Value with Clear Semantics

Stat suits latest KPIs or fixed-window totals. Lock down **Calculation**, Unit, Decimals, and thresholds; state clearly whether values are `Last`, `Max`, `Sum`, or directly computed in the query.

### 9.2. Gauge/Bar Gauge: Consistent Reference Scales

For a 0–1 queue utilization ratio:

- Share **Min=0, Max=1** across pods/services using the same metric.
- Share warning/critical thresholds when capacity and policy align.
- Display every bar/gauge with Unit Percent (0–1).

If Panel A uses Max=1 and Panel B uses Max=0.8, both can print 60% with completely different bar fills. Avoid auto-max when on-call needs direct visual comparison across entities, unless differences are explicitly labeled.

### 9.3. Time Series: Lines and Axes Must Support True Comparison

- Keep series colors/legends consistent for the same quantity.
- Configure axes with **units**, thresholds, and sensible scales; for 0–1 ratios, choose meaningful axis bounds instead of arbitrary auto min/max.
- **Never stack** p95s, independent ratios, or metrics with different units.
- Never use **dual axes** without explanation: requests/s and error ratio can appear to share slopes purely from axis scaling.
- Leave missing-data gaps visible when scrape gaps matter; do not connect across nulls as if data were continuous.

When comparing a single service over time, splitting **throughput**, **error ratio**, and **p95 duration** into separate time-synced Time series panels is far clearer than three differently scaled curves on one chart.

### 9.4. Table: Standardize **Per Field**, Not Table-Wide

A Table might contain:

| service | request_rate | error_ratio | p95_seconds | memory_bytes |
|---|---:|---:|---:|---:|
| checkout | 120 | 0.024 | 0.325 | 1073741824 |
| catalog | 85 | 0.006 | 0.142 | 536870912 |

Never set Unit Percent across the entire table. Use **field overrides**:

- `request_rate`: requests/s.
- `error_ratio`: Percent (0.0–1.0).
- `p95_seconds`: seconds.
- `memory_bytes`: bytes (explicit SI/IEC convention).

Overrides apply Standard options to **fields matched by name/regex/type**, depending on Grafana version. They format fields without **turning 0.325 seconds into raw 325 milliseconds**. When variables/transformations rename fields, re-verify matchers.

### 9.5. Bar Chart and Top N: Uniform Units and Domains

For grouped/stacked categorical bars, stack only **additive** quantities sharing unit, time window, and population. If two panels plot `requests/s by route`, keep a zero baseline, shared unit, and identical grouping/math; never compare a 30-minute count against a 5-minute rate under the same "Traffic" label.

## 10. Configuring Standard Options and Overrides in Panel Editor

Grafana's UI evolves across versions, yet the configuration flow stays consistent:

1. **Start in Explore:** verify data source, metrics, labels, raw units, time range, and queries. Inspect real numbers before formatting.
2. **Set panel title and description** following team conventions.
3. Under **Field / Standard options**, select Unit, Decimals, Display name, Min/Max, Color scheme, Thresholds, and No value suited to the visualization.
4. For multi-field panels, add **Overrides** per field or semantically uniform group (matching by name/regex/type where available).
5. Ensure **colors/scales/thresholds** match peer panels depicting **the same quantity and policy**.
6. Check **Value options/Calculation** when visualizations reduce Range data into one value; document Last/Max/Mean.
7. Open **Inspect/Table** to compare data-frame values with formatted text; Query inspector checks exact sent queries, timing, and responses depending on plugin/version.
8. Test multiple dashboard variables, time ranges, and No data cases; verify matchers hold as series sets shift.
9. Save the dashboard in the right folder, checking viewer permissions and drilldown links.
10. For **provisioned** dashboards managed as code, commit changes to the version-controlled source instead of leaving UI-only edits to be overwritten.

### 10.1. Illustrative Field JSON Example

The JSON below shows the **concept of field configuration**, not a complete importable dashboard. In common Grafana versions, field config holds `defaults` and `overrides`; exact unit IDs and properties must be verified on your deployed version:

```json
{
  "fieldConfig": {
    "defaults": {
      "unit": "percentunit",
      "decimals": 2,
      "min": 0,
      "max": 1,
      "thresholds": {
        "mode": "absolute",
        "steps": [
          { "color": "green",  "value": null },
          { "color": "yellow", "value": 0.01 },
          { "color": "red",    "value": 0.03 }
        ]
      }
    },
    "overrides": []
  }
}
```

This is an **illustrative** convention for **one 0–1 error ratio field** with 1% warning and 3% critical; do not copy verbatim for latency/throughput or every company. In multi-field panels, avoid setting default `percentunit` across everything and use specific overrides (e.g., `error_ratio`, `p95_seconds`).

### 10.2. Decision Flow When One Panel Diverges from Peers

```mermaid
flowchart TD
    A[Two panels display differently]
    B{Same source, population,<br/>and formula?}
    C[Align query, labels,<br/>measurement point, rate window]
    D{Same time range, step,<br/>Reduce, and freshness?}
    E[Check Instant/Range,<br/>Last/Max, scrape delay]
    F{Raw values share domain<br/>and unit?}
    G[Check x100, seconds/ms,<br/>bytes, cores]
    H[Compare Standard options,<br/>Overrides, colors/thresholds]
    I[Cross-check Explore, Inspect,<br/>and panel descriptions]
    A --> B
    B -->|No| C --> I
    B -->|Yes| D
    D -->|No| E --> I
    D -->|Yes| F
    F -->|No| G --> I
    F -->|Yes| H --> I
```

## 11. Prometheus Example: Same Error Ratio Across Stat, Time Series, and Table

Suppose the app instruments counter `http_requests_total` with `service`, `environment`, and `status` labels (illustrative; verify exact names/labels in Explore).

PromQL calculating **HTTP 5xx ratio by service**:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[$__rate_interval])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[$__rate_interval])
)
```

Outputs a **0–1 ratio** where denominator exists and is non-zero; each service uses identical numerator/denominator scope. Verify instrumentation covers all responses at the same point, `status` labels exist, and targets are not missing scrapes. **Never treat No data as 0% errors.**

### 11.1. Panel A — Time Series "HTTP 5xx ratio by service"

Use **Range query**, unit **Percent (0.0–1.0)**, appropriate precision, clear `service` legend. Keep consistent axes, thresholds, and shared dashboard time range. This panel answers **"when did error ratio rise, and for how long?"**

### 11.2. Panel B — Stat "Checkout HTTP 5xx ratio – current"

Filter `service="checkout"`, use Instant or Reduce **Last** per goal, identical formula/scope, unit Percent (0–1), decimals, and thresholds. If Stat is red while Time series ends green, compare interpolated queries, Instant evaluation time, rate windows, panel overrides, time shifts, and freshness—**never tweak colors to force them to match**.

### 11.3. Panel C — Table "HTTP 5xx ratio by service"

Use a query returning one value per service in a Table with `service` and `error_ratio`. Override `error_ratio` with **Percent (0–1)**, matching decimals/thresholds. If the Table also has `request_rate`, give it its own requests/s unit rather than inheriting percent.

### 11.4. Do Not Mix Absolute and Relative Errors

A service with 20 errors out of 200 requests (10%) vs. 100 errors out of 10,000 requests (1%) answer different questions:

- **Error ratio:** the first service is worse proportionally.
- **Absolute error count:** the second produces more failed responses.

Coloring "20 requests" and "10%" both red without clear titles/units misleads triage priorities. Display **error ratio, absolute error rate/count, and traffic denominator** together when assessing impact.

## 12. Loki and Tempo: Keeping Semantics Aligned Across Signal Links

### 12.1. Loki: Error Log Lines Are Not HTTP 5xx Requests

LogQL metric query example:

```logql
sum by (service) (
  rate(
    {environment="prod", service="checkout"}
      |= "timeout"
    [5m]
  )
)
```

Result is **log lines/second** containing `timeout` from Loki. Do not title this **"HTTP errors/s"** unless proven each log line maps 1:1 to a failed HTTP request, and never apply 1%/3% HTTP 5xx ratio thresholds to log lines/s.

Keep titles and units distinct:

- Prometheus: `HTTP 5xx requests/s` or `HTTP 5xx ratio %`.
- Loki: `Timeout log lines/s` or `Log ERROR lines/5m`.
- Tempo: one trace has span durations; not automatically service-wide p95.

### 12.2. Tempo: One Trace Duration Does Not Replace Service p95

A TraceQL search by service:

```traceql
{ resource.service.name = "checkout" }
```

One trace might show an 800 ms span; unit milliseconds makes sense for reading it. Yet never call **one trace's** `800 ms` **p95 service latency**. p95 requires statistical aggregation across a representative request set—from Prometheus histograms or verified span metrics accounting for sampling/scope.

### 12.3. Drilldowns Preserve Context

A coordinated dashboard passes **time range**, `service`/`environment`, `route`/`pod` when available, and `trace_id` (if logs contain it and Tempo supports it) via data links/derived fields/exemplars. Across sources, label names can differ; map them accurately and check permissions/retention.

**Consistent units do not synchronize missing data.** Prometheus scrapes on intervals, Loki ingests logs with lag, and Tempo samples traces. Dashboards must respect these limits rather than treating shared colors as proof they measure the exact same events.

## 13. No Data, Zero, Stale Values, and Unknown States

A consistent display policy must handle **missing data** uniformly:

| State | Possible Meaning | Recommended Presentation |
|---|---|---|
| **True 0** | Valid query and source return 0 | Display 0 with proper unit |
| **No data** | No valid series/values in range | Clearly show missing data; never label "OK" |
| **Null or NaN** | Missing sample or undefined math | Keep distinct state; inspect division/scrape |
| **Last known but stale** | Old value from before pipeline stopped | Show sample timestamp or freshness indicator |
| **Tiny value rounded to 0** | Too few decimals | Increase precision / view raw |

Do not configure Panel A `No data → 0%`, Panel B `No data → "healthy"`, and Panel C to hide missing series silently. Good observability conventions expose **uncertainty**: valid data, missing data, or query/connection errors.

For `up`, mapping 1 → "Scrape OK", 0 → "Scrape failed" describes **target scraping**, not end-to-end request success. Never map 1 → "Service completely healthy" without end-to-end checks.

## 14. Sustaining Consistency as Dashboards Evolve

### 14.1. Shared Conventions and Reuse

Teams can use:

- **Display checklists/contracts** per KPI documenting name, unit, raw domain, thresholds, and time window.
- **Library panels** if enabled and suitable for reusing one panel across dashboards. Library panels keep config consistent, though host dashboard variables, time ranges, permissions, and data sources still require verification.
- **Dashboards as JSON/provisioning code** to review/diff field config, queries, and transformations before production rollout.
- **Code review** distinguishing cosmetic edits from measurement edits: changing `decimals` has far narrower impact than editing an error denominator or swapping `rate()` for `increase()`.

Avoid endlessly duplicating dashboards/panels with unowned manual edits: color, unit, and formula conventions will drift.

### 14.2. Permissions and Sensitive Data

Display consistency does not replace **data source, dashboard/folder, tenant, and secrets permissions**. Hiding an email column in a Table via transformations does not protect PII if query responses still contain emails. Strip/restrict sensitive fields at the source/query and enforce backend permissions.

Never place tokens, passwords, or personal addresses in legends, tooltips, panel descriptions, data links, or dashboard JSON. When provisioning, manage data source secrets securely instead of hardcoding them in dashboards.

### 14.3. Post-Change Testing

Whenever modifying field config, queries, thresholds, or transformations on a shared KPI:

1. Compare **raw query results** before/after in Explore.
2. Compare **post-transformation data frames** and **formatted display**.
3. Test values **below, equal to, and above** thresholds.
4. Test No data, zero-denominator ratios, missing series, and stale samples.
5. Test service/region/environment variables and viewer permissions.
6. Verify Stat, Gauge, Table, and Time series share units, decimals, policies, and scope.
7. Verify separate alert rules still match KPI definitions and thresholds.
8. Record changes/threshold rationales in review/provisioning history.

## 15. Lab Exercise: Standardizing a Dashboard with Three Presentation Bugs

**Hypothetical Context:** a `prod` checkout dashboard has panels built by three team members:

- **Panel A — Time series "5xx ratio":** Prometheus query returns `0.024`, yet unit is Percent (0–100), displaying **0.024%**.
- **Panel B — Stat "Errors":** same raw ratio `0.024`, unit Percent (0–1), displays **2.4%**, yet warning threshold uses raw `1` instead of `0.01`.
- **Panel C — Table:** columns `error_ratio` (raw `0.024`) and `p95_seconds` (raw `0.325`); the author applied Percent (0–1) to **all numeric fields**, making latency read **32.5%**.

No real system incident occurred in this illustrative dataset; errors are strictly in query/field configuration.

### Part A — Investigate and Fix

1. Use Explore to verify the Prometheus query returns raw `0.024` as **5xx rate / all request rate** over the same population.
2. Fix Panel A to Unit **Percent (0.0–1.0)** so it displays ~**2.4%**; do not multiply by 100 in the query.
3. Keep Panel B's Unit and update **Absolute** thresholds per illustrative policy: warning `0.01`, critical `0.03`. Explain why raw 0.024 sits in warning rather than critical.
4. In Panel C, use **field overrides**: `error_ratio` → Percent (0–1); `p95_seconds` → seconds. Verify latency **0.325 s** is not displayed as 32.5%.
5. Unify titles/legends: "Checkout HTTP 5xx ratio" on A/B, "HTTP server p95 duration" on latency; document sources/time windows.

### Part B — Synchronize Time and Calculations

6. Suppose Stat B uses **Max over 1h**, whereas Time series A uses Range over 15m. Why is a value mismatch not a formatting bug? Pick matching Reduce/time ranges and state them clearly in titles or descriptions.
7. Switch one panel's rate window from 5m to 15m while keeping another at 5m. Observe differences during spikes; explain why identical requests/s or % units still do not guarantee direct comparability.
8. Test **No data**: suppose a panel mapped null to 0. Change it to an explicit missing-data state and add freshness/scrape checks as needed.

### Part C — Link Metrics, Logs, and Traces

9. Add a Loki panel "Checkout timeout log lines/s" from a LogQL metric query. Do not assign requests/s unit or 5xx ratio thresholds to it.
10. Add data links to Loki logs preserving service/time range; from logs with `trace_id`, link to Tempo if permissions and data exist.
11. Open an 800 ms trace. Distinguish single trace/span duration from 0.325 s p95 metric; place them in separate appropriately unit-ed views.
12. Capture shared field config conventions in version-controlled dashboard/provisioning files or team docs; change one unit and confirm all three panels stay aligned.

### Passing Criteria

| Area | Required Evidence |
| --- | --- |
| Unit | Raw 0.024 renders as 2.4%, not 0.024% or 240% |
| Thresholds | 1%=0.01 warning, 3%=0.03 critical on 0–1 domain |
| Overrides | Ratio and duration in Table carry separate units |
| Time semantics | Explains Instant/Range, Last/Max, rate window, and time overrides |
| Semantics | Never labels log lines/s as HTTP 5xx requests/s |
| Missing data | Does not hide No data as 0 or "healthy" |
| Governance | Consistent rules across panels with proper review/provisioning |
| Drilldown | Preserves time, service, and permissions into Loki/Tempo |

## 16. Knowledge Self-Check

1. Two panels both display **2.4%**, yet one query returns 0.024 and the other returns 2.4. Which Units must be set and why do Absolute thresholds differ?
2. Why is sharing Unit seconds insufficient to compare **p95 latency** against **one specific trace's duration**?
3. A dashboard shows memory `1073741824 bytes`. Why can using MiB/GiB in one panel and MB/GB in another confuse viewers?
4. CPU rate is `0.8 cores`. Can you assign Percent 0–1 to display 80% without knowing quota?
5. Stat shows Max 1h = 7% while Time series ends at 2%. Do the numbers contradict each other, or answer two different questions?
6. Why does a "Scrape OK" panel not prove the service has zero HTTP 5xx errors?
7. If one panel maps No data to 0%, how does that undermine shared conventions?
8. Why does a red Stat tile not mean Grafana sent an alert?
9. When changing the service variable, why must regex field overrides be re-verified?
10. Which layers must be compared when someone reports "two panels show different numbers"?

**Hints:** (1) Percent 0–1 for 0.024 and Percent 0–100 for 2.4; thresholds must match raw scale; (2) different populations/statistics; (3) SI vs. IEC; (4) no; (5) different Reduce/time range; (6) measures scrape only; (7) hides telemetry gaps; (8) alert rules are independent; (9) field names/labels can change; (10) source, query, frame/transform, display, and time settings.

## 17. Key Takeaways

**Keeping units and presentation consistent across panels** means preserving **the same quantity definition, denominator, population, time window, raw unit, and display rules** across Stat, Gauge, Bar gauge, Time series, Table, and related dashboard sections. Units, decimals, titles, legends, thresholds, min/max, and colors govern how viewers read outputs, whereas queries, Reduce, and transformations can produce **different values**. To compare accurately, start from data rather than colors: check **source → query → frame → field config → panel**, separate No data from 0, and use Explore plus Loki/Tempo drilldowns to verify incidents. Display policies should be reviewed and managed consistently through docs, library panels, or provisioning instead of ad-hoc per-author conventions.
