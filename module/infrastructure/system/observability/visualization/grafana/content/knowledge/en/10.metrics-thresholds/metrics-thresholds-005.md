# Using Gauge and Bar Gauge When a Reference Value Range Exists in Grafana

## 1. Goal: Turning a Number into a Level Relative to a Standard

In Grafana, **Gauge** and **Bar gauge** help operators not just read a number, but also evaluate **where that value stands within a meaningful reference scale**. For example: a queue is using 82% of its capacity, disk space remaining is 12%, or the HTTP error ratio exceeds the limit tolerated by the operations team.

This topic belongs to the **Metrics and Thresholds** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module: designing dashboards to query metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, cross-signal links, permissions, and provisioning to analyze incidents. Gauge and Bar gauge typically serve as the **status summary** layer, paired with Time series for history and Logs/Trace views to pinpoint root cause.

After this lesson, learners will be able to:

1. Identify metrics that have a reliable **lower bound, upper bound, or reference value zone**.
2. Distinguish **Gauge** from **Bar gauge**, **Stat**, **Time series**, and other visualizations.
3. Standardize formulas, units, min/max ranges, color thresholds, and good/bad directionality.
4. Choose **Reduce** or Instant queries to accurately represent one summary value.
5. Avoid confusing `0` with **No data**, stale values with current state, and color thresholds with real alerts.
6. Design a dashboard enabling drilldown from Gauge/Bar gauge into metrics, logs, and traces.

> **Core principle:** Before placing a value onto a Gauge, answer: **what does this measure, what is the unit, where do min/max come from, is higher good or bad, what standard backs the color thresholds, and which timestamp/window does the value belong to?** If you cannot answer these, Stat/Table/Time series may be more honest.

## 2. How Do Gauge and Bar Gauge Differ?

### 2.1. Gauge: A Few Core Metrics Against a Scale

**Gauge** typically displays a value along an arc or scale with a start point, end point, and colors indicating threshold bands. It works well when viewers need to immediately gauge a handful of KPIs: queue utilization, error ratio, remaining capacity, memory fill level, or a saturation metric with a clear scale.

For example, a queue with **82 pending jobs out of a capacity of 100 jobs** has 82% utilization. If the organization defines below 60% as normal, 60–85% as needing attention, and 85%+ as overload risk, Gauge highlights that 82% sits close to the danger boundary.

### 2.2. Bar Gauge: Comparing Multiple Entities on the Same Reference Scale

**Bar gauge** uses bars to show each value within a range, making it suitable when **comparing multiple services, pods, disks, or clusters** using the exact same definition and scale. For example, comparing queue utilization across 12 pods quickly spots which pod is near saturation.

Bar gauge is not a historical chart: each bar usually summarizes **one value/series/field** at evaluation time or via a specific Reduce operation. Never conclude a pod stayed at 95% for an entire hour just because its bar displays **Last = 95%**.

| Criterion | Gauge | Bar gauge |
|---|---|---|
| Primary goal | Emphasize the level of one or a few KPIs | Compare multiple entities on the same scale |
| How it reads | Value and position along an arc/scale | Value and bar length relative to min/max |
| Suitable count | Few core metrics to avoid clutter | More series/fields, provided labels remain readable |
| Good example | Queue utilization across all of checkout | Queue utilization per checkout pod |
| Strength | Prominent status cue, easy to scan | Spotting groups with unusually high/low values |
| Weakness | Many gauges consume excessive screen space | Too many bars, long labels, or mixed units create clutter |
| Cannot explain | When the value rose or for how long | History and why one entity is high |

### 2.3. When to Use a Different Visualization?

| Operational question | Usually better choice | Reason |
|---|---|---|
| "What % of queue capacity is in use?" | **Gauge** | Has a capacity denominator and warning bands |
| "Which pod has the highest queue utilization?" | **Bar gauge** | Compares many pods on a 0–100% scale |
| "When did error rate change after deploy?" | **Time series** | Requires a time axis and progression |
| "What is the latest requests/s?" | **Stat** or Time series | Without a clear upper bound, Gauge invents an arbitrary scale |
| "List of 100 endpoints and many attributes?" | **Table** | Needs columns, pagination, filtering, and detailed comparison |
| "Which error log lines occurred?" | **Logs/Explore** | Needs individual event content, not a scale level |
| "Which span was slow in a specific trace?" | **Tempo Trace view** | Needs the request's waterfall structure |

## 3. When Does a Metric Truly Have a Reference Range?

A trustworthy Gauge needs a **justified scale**. That scale can be a physical limit, system configuration, operational target, or approved SLO boundary, but must never be invented solely to produce colors.

### 3.1. Four Types of Reference Ranges

| Range type | Example | Min/max and interpretation |
|---|---|---|
| **Ratio with natural denominator** | `used_bytes / capacity_bytes` | Ratio typically 0–1; with valid data, 1 means 100% capacity |
| **Configured limit** | `queue_depth / queue_capacity` | Capacity is system-configured and may vary across environments |
| **Operational/SLO target** | HTTP 5xx ratio vs. team commitment | 0–1 is the theoretical ratio domain; warning/critical thresholds must be justified |
| **Two-sided safe zone** | Temperature/pressure with an allowed band | Too low **or** too high can both be bad |

Distinguish **axis bounds** from **evaluation thresholds**:

- **Gauge Min/Max:** defines the full scale viewers compare against, such as 0–100% or 0–1. It answers "where on the scale does the value sit?".
- **Thresholds:** points where display switches state/color, such as 60% and 85%. They answer "when to pay attention or act?".
- **Target/SLO:** the business or operational basis for picking thresholds, not a property generated by the Gauge visual itself.

For instance, HTTP errors may only be tolerated at tiny levels like 1% or 3%; on a fixed 0–100% scale, a 3% error ratio occupies just a sliver of the Gauge despite already demanding action. In such cases, consider Stat/Time series with clear thresholds, or a scale showing the monitored range **while explicitly stating the visual max is not a 100% denominator**.

### 3.2. Conditions for Fair Multi-Bar Comparison

Bar gauge compares fairly only when entities share the **same formula, unit, data type, and time handling**. Comparing `0.8 CPU cores` of pod A against `80% CPU limit` of pod B is invalid because denominators differ. Likewise, comparing one pod's `rate(counter[1m])` with another's `rate(counter[15m])` causes distortion.

If hosts have different capacities, normalize to **utilization ratio against each host's capacity** rather than comparing raw used bytes directly when saturation is the goal.

## 4. Determine Unit and Good/Bad Direction Before Picking Colors

### 4.1. Two Ways to Represent Percentages in Grafana

Grafana commonly offers two percentage formatting modes:

| Query output | Meaning | Display unit | Example |
|---|---|---|---|
| `0.82` | Ratio 0–1 | **Percent (0.0–1.0)** | 82% |
| `82` | Percentage value 0–100 | **Percent (0–100)** | 82% |
| `250000000` | Bytes | **bytes** (SI/IEC per convention) | Displays chosen storage format |
| `0.8` from `rate(cpu_seconds_total[5m])` | CPU cores | **cores** | Not automatically 80% CPU |
| `0.250` from `_seconds` metric | Seconds | **seconds** | Equivalent to 250 ms |

**Unit controls display, not query math.** If the query multiplies by 100 to return 82, choosing **Percent (0.0–1.0)** causes a 100× error. In Gauge, min/max bounds and thresholds must also use **raw units matching the query output**, not merely the % symbol shown on screen.

Example: query returns `0.82`, unit Percent (0.0–1.0), Min=0, Max=1. An 85% threshold in **Absolute** mode has value **0.85**, not 85.

### 4.2. Is Higher Good or Bad?

| Metric | High value usually means | Preferred direction |
|---|---|---|
| Queue utilization | Approaching queue capacity, saturation risk | **Lower** is usually better |
| Disk used % | Shrinking free space, disk-full risk | **Lower** is usually better |
| HTTP 5xx ratio | Increasing error response rate | **Lower** is better |
| Availability or success ratio | More successful requests in measured scope | **Higher** is better |
| Remaining capacity % | More headroom available | **Higher** is better |
| Ready pod count | More is not always better | Compare against **desired replicas** and context |
| Requests/s | Could be healthy traffic or overload | No fixed good/bad direction |

Therefore, **never blindly apply an 80%-red threshold to every metric**. Know the evaluation direction. For availability, **low** values may be red and **high** values green; for disk usage, the reverse. For temperature, the safe band may sit in the middle with both extremes colored red.

## 5. Configuring Thresholds in Grafana: Absolute vs. Percentage of Scale

Grafana provides field threshold configuration (colors and step boundaries), typically with **Absolute** and **Percentage** modes. UI labels and placement vary by version, but the core rules hold:

- **Absolute:** threshold uses the **actual field/query value**. E.g., a 0–1 ratio has warning at 0.60 and critical at 0.85.
- **Percentage:** threshold is computed as a **relative position inside the field's Min–Max range**. E.g., with Min=10, Max=30, a 75% scale threshold maps to value **25**, because `10 + 0.75 × (30-10) = 25`.

**Critical warning:** **Percentage threshold mode** is not the same as **unit Percent (0–1)**. If query values are a 0–1 ratio with Min=0, Max=1, Percentage=85 happens to correspond to 0.85; whenever Min/Max differ, 85 means a different value. For fixed business/operational thresholds, **Absolute** is usually much easier to audit.

### 5.1. Example: Queue Utilization Scale

Suppose a team adopts this illustrative policy:

| Raw query range | Displayed | Color | Operational meaning |
|---|---|---|---|
| `0 ≤ value < 0.60` | Under 60% | Green | Inside normal operating zone |
| `0.60 ≤ value < 0.85` | 60% to under 85% | Yellow | Monitor closely; potential buildup |
| `0.85 ≤ value ≤ 1` | 85% to 100% | Red | Near saturation; check capacity and throughput |

These are **illustrative thresholds**, not a universal standard from Grafana or for all queues. In Grafana you can configure:

- Unit: **Percent (0.0–1.0)**.
- Min: **0**; Max: **1**.
- Threshold mode: **Absolute**.
- Base color: **green**.
- Threshold at **0.60**: yellow; at **0.85**: red.

```mermaid
flowchart LR
    A["0.00 / 0%<br/>green"] --> B["0.60 / 60%<br/>yellow"]
    B --> C["0.85 / 85%<br/>red"]
    C --> D["1.00 / 100%<br/>full"]
```

If `value = 0.82`, Gauge/Bar gauge renders **82%** in yellow per the configuration above; you still cannot conclude it is "safe" or "needs scaling" without checking queue growth rate, drain rate, bursts, and backpressure.

### 5.2. Color Thresholds Are **Not** an Alert Rule

Gauge/Bar gauge thresholds are primarily **panel presentation settings**. A bar turning red **does not automatically send alerts**, nor does it mean Grafana Alerting evaluates that threshold.

Sending alerts requires a separate **alert rule** with its own query, condition, evaluation interval, pending period, No Data/Error handling, and routing/contact point matching your Grafana architecture. Never assume on-call engineers were paged just because a dashboard turned red. When building both a panel and an alert rule, align metric definitions, time windows, units, and threshold semantics.

### 5.3. Safe Zone in the Middle

Not every quantity is strictly "lower is better" or "higher is better". For an example equipment temperature with a reference band of **15–25°C**, you can set:

- **Base** red for below 15°C.
- Threshold at **15°C** switching to green.
- Threshold at **25°C** switching to red.

Thus values inside the safe band appear green while both unsuitable extremes appear red. This too is an example threshold; real physical/operational limits and sensor definitions are required. If "safe" depends on multiple conditions, a single Gauge may oversimplify.

## 6. Choosing Input Values: Instant, Range, and Reduce

Gauge/Bar gauge needs one or more **representative numeric values** and does not inherently answer "which timestamp is this value from?". If a query returns a time series, Grafana can compute a value via **Reduce**; if the query returns a point-in-time value, **Instant** mode can be used (when supported by the data source).

| Value retrieval method | Meaning | When appropriate | Pitfall |
|---|---|---|---|
| **Instant query** | Expression evaluated at one timestamp | Near-current status, comparing many services/pods | Instant of `rate(...[5m])` still uses 5m of samples |
| **Last** | Final value of series in query range | Current sample if series is fresh | Stale end value can mislead |
| **Last not null** | Final non-null value | When brief gaps are acceptable | Risks masking ingest gaps or scrape failures |
| **Mean** | Average of points returned by query | Quantities needing window average | Mean of rate points can depend on step/overlap; does not replace proper backend math |
| **Max** | Highest value in viewed range | Knowing observed peak/saturation | Not current state |
| **Min** | Lowest value in range | Tracking floor/lowest remaining capacity | Not current level |
| **All values** | Shows many points/fields depending on data and settings | Specialized analysis on compact data | Can generate far too many Gauges/Bar gauges |

In Grafana, **Value options/Show/Calculation** on Gauge and Bar gauge typically let you choose how data is reduced; names and layout vary by version. With multiple series, **Calculate** usually returns one value per field/series, ideal for comparison. If a Range query returns 60 points/series yet you only want 10 bars for 10 pods, avoid per-point display modes that explode bar counts into hundreds.

### 6.1. Example: "Last" and "Max" Yield Two Different Conclusions

Suppose checkout queue utilization over 15 minutes is:

| Timestamp | Utilization |
|---|---:|
| 10:00 | 40% |
| 10:05 | 95% |
| 10:10 | 58% |
| 10:15 | 52% |

**Last = 52%** answers "what is the level at the end point?"; **Max = 95%** answers "what was the peak in 15 minutes?". Naming the panel **Current queue** while using Max misleads viewers into thinking the queue is still nearly full. Using Last when scraping stopped at 10:10 can show a stale **58%**. Always document the Reduce method and check freshness.

### 6.2. Pairing Gauge with Time Series

An 85% Gauge reveals **current** saturation; an adjacent Time series reveals **how long** the queue stayed high, how fast it grew, and whether it recovered after intervention. A momentary red spike is completely different from remaining red for 30 minutes. For scaling or rollback decisions, inspecting both panels is far safer than relying on one Gauge alone.

## 7. Practical Example A: Gauge for Overall Checkout Queue Utilization

**Assume** the application exports two Prometheus gauges with stable labels:

- `checkout_queue_depth{service,environment,namespace,pod}`: pending job count.
- `checkout_queue_capacity{service,environment,namespace,pod}`: configured queue capacity.

Both metric names are **examples**. Before applying, verify in **Grafana Explore** that the metrics/labels exist, capacity is meaningful, jobs are not double-counted across pods, and all pods are scraped.

### 7.1. Computing the Service-Wide Ratio

If pods/shards have independent queues and summing items/capacities is valid:

```promql
sum(
  checkout_queue_depth{
    service="checkout", environment="prod"
  }
)
/
sum(
  checkout_queue_capacity{
    service="checkout", environment="prod"
  }
)
```

Meaning: **total pending jobs / total capacity** across the pods captured by the metrics. The query returns a **0–1 ratio under valid conditions**. If a pod fails to scrape, both numerator and denominator might shrink together, making the Gauge look "normal" despite incomplete coverage. If capacity is 0 or label scopes mismatch, division yields no useful result. Do not force such errors to 0.

### 7.2. Configuring the Gauge

In the Panel editor:

1. Select **Prometheus** for the right environment; test the query in Explore first.
2. Use an **Instant** query for evaluation-time value, or Range with an appropriate Reduce method; document the choice.
3. Choose the **Gauge** visualization and title it **Checkout queue utilization – prod**.
4. Set unit **Percent (0.0–1.0)**, **Min=0**, **Max=1**. Do not multiply by 100 in the query when using this unit.
5. Choose **Absolute** thresholds with green Base, `0.60` yellow, and `0.85` red per the **illustrative policy**.
6. Write a description: numerator/denominator definition, metric emission points, timing, included pods, data limitations, and who approved the thresholds.
7. When the Gauge enters red, follow links to queue depth/throughput Time series and checkout Logs/Traces in the same window.

If capacity changes across deployments or autoscaling, the denominator must use **capacity from the same timestamp and same pod set**. Do not take a "desired config" capacity from another source without accounting for drift.

### 7.3. When Not to Use Gauge Here

If you only have `checkout_queue_depth=82` **without capacity**, you cannot conclude "82%". Use **Stat (82 items)** or **Time series (queue depth over time)**. Setting Min=0, Max=100 on a Gauge just "to make it look nice" invents **an imaginary standard**; 82 items in a queue could be tiny or huge depending on the system.

## 8. Practical Example B: Bar Gauge Comparing Utilization by Pod

Using the same two hypothetical gauges, group by `namespace` and `pod` before dividing:

```promql
sum by (namespace, pod) (
  checkout_queue_depth{
    service="checkout", environment="prod"
  }
)
/
sum by (namespace, pod) (
  checkout_queue_capacity{
    service="checkout", environment="prod"
  }
)
```

Each resulting series represents the **queue utilization of one namespace–pod pair**, provided both metrics share the same population and per-pod summation is valid. When a pod has multiple independent queues, `sum` is valid only if metrics do not double-count items or capacity. After aggregation, two vectors with identical label groups match by label; check for missing series on either side and zero capacity.

| namespace/pod | Query ratio | Displayed |
|---|---:|---:|
| commerce/checkout-a | 0.32 | 32% |
| commerce/checkout-b | 0.61 | 61% |
| commerce/checkout-c | 0.92 | 92% |
| commerce/checkout-d | 0.49 | 49% |

Values in the table are **simulated examples**, not output from a live system.

### 8.1. Configuring Bar Gauge for Comparison

1. Use a query returning **one numeric series per pod**, then select the **Bar gauge** visualization.
2. Choose **Instant** or Reduce **Last** as needed; with multiple series, verify bar count matches pod count rather than time-point count.
3. Use unit **Percent (0.0–1.0)**, Min=0, Max=1, and the same 0.60/0.85 thresholds across all bars.
4. Set display name/legend with sufficient identifiers (namespace and pod) without excessive length; sort by value if the UI/transformations support it and it helps on-call prioritization.
5. Choose **horizontal** orientation when pod names are long; consider vertical for a few columns with short names, depending on version.
6. Check color display mode and styling options (e.g., gradient/basic/LCD where available); colors should strictly reflect defined thresholds.
7. Limit displayed series or split dashboards by cluster/namespace to prevent hundreds of cluttered bars.
8. Add a data link from a red pod to a dashboard/Explore filtered to that exact pod and time range; then inspect CPU, memory, queue depth, and related logs.

**Do not automatically rename bars to just "service" when the query groups by pod**, because operators need to know which pod is affected. When pods have different capacities, percentages help compare saturation, while absolute job counts belong in tooltips or a separate panel.

### 8.2. Issues When Multiple Fields Have Different Scales

A Bar gauge can accept multiple numeric fields, but **never compare bar lengths across different units** merely because Grafana plots them together. For example:

- Pod A: queue 82 **items**.
- Pod B: CPU 0.82 **cores**.
- Pod C: error ratio 0.82 **(82%)**.

All three read "0.82 or 82" under different normalizations, yet they are **incomparable**. Build separate panels per metric and unit; for multi-metric dashboards, use separate Stat/Gauge panels or a Table with explicit columns/units.

## 9. Practical Example C: HTTP 5xx Ratio Thresholds

Assuming the system has counter `http_requests_total` with labels `service`, `environment`, and `status`:

```promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service="checkout",
    environment="prod"
  }[5m])
)
```

The query measures the **HTTP 5xx ratio across instrumented requests** in a 5-minute sliding window. To display **2%**, the query returns **0.02** with unit Percent (0–1).

Suppose the team's SLO defines warning at 1% and critical at 3% (these values are **illustrative only**): Absolute thresholds are **0.01** and **0.03**. Because operational error ratios are typically tiny relative to 100%, consider:

- **Stat** to display 2.0% with threshold coloring, easier to read than a 0–100% Gauge with a sliver filled;
- **Time series** to see when the error rate rose and how long it stayed elevated;
- **Gauge** only when there is a clear reason for the display range and viewers are told **whether Max is a display limit or a true limit**.

**Never use Gauge min/max to secretly turn a ratio into another metric.** If you narrow Max to 5% to make errors stand out, the label/description must state it is a **0–5% monitoring scale**, not "100% of total requests". The true error ratio always comes from the same valid numerator/denominator, independent of axes.

## 10. Situations Where Gauges Create False Illusions

| Symptom | Issue | How to handle |
|---|---|---|
| CPU `0.8` labeled "80%" | Query returns 0.8 **CPU cores**; CPU limit/capacity unknown | Identify denominator first or display **cores** |
| Queue depth=82, Max set to 100 | No verified capacity | Use Stat/Time series or fetch capacity metric |
| Error ratio 0.03 colored red at 3 | Absolute threshold in wrong raw unit | Use 0.03 when query returns 0–1 ratio |
| 90% green for disk used | Applied "higher is better" to a "higher is worse" metric | Set good/bad direction per metric |
| 99% availability colored red | Reused utilization thresholds | Define separate thresholds for availability |
| Bar gauge has hundreds of bars | High cardinality or All values showing every point | Reduce series, use Calculate/Instant, split groups |
| Gauge stays green after ingestion stops | Last not null grabbed stale sample, hiding current state | Track freshness and No data; never mask outages |
| Gauge "Last 1 hour" assumed current | Used Mean/Max on range while title says "current" | Clarify Reduce method or change query |
| Two bars both at 80%, one pod failing badly | Different capacity, traffic mix, or real load | Compare using identical formula, then view complementary metrics |
| Panel is red but nobody gets alerted | Thresholds are visual settings, not notifications | Create a separate alert rule and define No Data handling |
| Bar gauge hits Max even though query exceeds Max | Value outside display scale or visually capped | Check raw number; full bar does not mean exact equality to Max |
| Auto min/max set from latest data | Same number occupies different scale portions as data changes | Fix justified min/max to compare across views |

### 10.1. No Data Differs from 0 and Stale Values

Three situations must remain distinct:

1. **True 0:** query returns 0 over fresh data and a valid measurement.
2. **No data:** query returns no valid series/values; could be wrong labels, missing scrapes, retention, permissions, or stopped ingestion.
3. **Stale value:** Gauge uses Last/Last not null and picks an end point far in the past.

Never turn the latter two green automatically. Check the newest sample timestamp and pipeline health, such as `up` scrape status for Prometheus targets in the data. **No value** settings, value mappings, or transformations can display helpful messages, but avoid replacing **No data** with `0%` without justification.

### 10.2. Thresholds Are Only Valid When Scope Is Valid

A Gauge showing 2% errors system-wide can hide a low-volume endpoint experiencing 100% errors. Conversely, a pod with two requests and one error shows 50% despite tiny traffic. When applying thresholds, verify:

- Denominator: requests, jobs, bytes, pods, or something else?
- Population: which service, route, region, namespace, tenant?
- Time: Instant, 5-minute rate, or 1-hour average?
- Coverage: are all instances scraped; are logs/traces sampled?
- Thresholds: derived from SLO, real capacity, or merely experimental?

Without standardization, identical red/green colors across panels do not ensure consistent operational priority.

## 11. How Do Logs and Traces Relate to Gauge/Bar Gauge?

Gauge and Bar gauge visualize **computed numeric values**, not log lines or span trees. Loki can generate a **metric query from logs**, e.g., lines containing "timeout" per second:

```logql
sum(
  rate(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

This query returns **log lines/s**. To put it on a thresholded Gauge, you need a **justified reference baseline** (such as a statistical baseline and threshold selection process); never set Max=100 and read "100 lines/s = 100%". One request can emit multiple timeout lines, so log count is not automatically error ratio.

Tempo stores **request traces/spans**. An 8-second trace belongs in **Trace view**, not a "p95 8s" Gauge. If your deployment uses metrics-generator/span metrics to derive metrics from traces, Gauge/Bar gauge can be used after verifying formula, sampling, population, aggregation window, and limitations. **Never extrapolate one found trace into a service-wide percentile.**

### From an Anomalous Gauge to Multi-Signal Investigation

```mermaid
flowchart TD
    G[Gauge / Bar gauge<br/>queue utilization 92%]
    M[Prometheus Time series<br/>queue depth, throughput]
    L[Loki Logs / Explore<br/>timeout, retry, backpressure]
    T[Tempo Trace view<br/>specific request by trace ID]
    H[Hypothesis<br/>about root cause and capacity]
    G -->|Preserve time range, service/pod| M
    M -->|Pick anomalous timestamp| L
    L -->|If trace_id present| T
    T --> H
```

Data links, Loki derived fields, and metric exemplars (when telemetry carries them and plugins support them) can take on-call engineers from Gauge/Time series to logs/traces. Preserve the exact **time range, environment, service, namespace/pod, and trace ID**; ensure viewers have permissions to query target backends. If a link shows `No data`, check retention, sampling, and permissions before concluding the request never happened.

## 12. Dashboard Design and Configuration Management

### 12.1. Illustrative Layout

| Position | Panel | Role |
|---|---|---|
| Top row | **Gauge: Checkout queue utilization** | One focal saturation metric |
| Top row | **Stat: HTTP 5xx ratio** | Clear error ratio with dedicated thresholds |
| Second row | **Bar gauge: Queue utilization by pod** | Identify nearly full pods |
| Second row | **Time series: Queue depth / throughput** | Inspect trend and change timing |
| Drilldown | **Logs / Tempo links** | Verify errors by event and request |

Do not cram CPU cores, 5xx ratio, and queue depth into one Bar gauge, because viewers lack a shared scale for comparison. Across environments, use variables like `service`, `environment`, and `namespace` while checking query interpolation; **variables are not a tenant authorization boundary**.

### 12.2. Steps in the Panel Editor

1. **Explore first:** verify metrics, labels, units, capacity, and calculated outputs.
2. **Write the query:** deliberately use Instant or Range/Reduce. Check series count and sample timestamps.
3. **Select Gauge/Bar gauge:** based on metric count and comparison goal.
4. **Select fields:** numeric field to display, clear name, documented Reduce method.
5. **Set unit + Min/Max:** use the same raw unit family as the query; avoid arbitrary auto-ranging when comparing across time or entities.
6. **Configure thresholds:** choose Absolute or Percentage, base/steps, and colors per good/bad direction; apply field overrides if fields have distinct definitions.
7. **Test boundaries:** check values just below, equal to, and above thresholds; compare raw Explore output with rendered color.
8. **Check missing/stale:** actively test No data, null, scrape delay, and stale values.
9. **Add description and links:** document source, numerator/denominator, time window, thresholds, and paths to Time series/Logs/Tempo.
10. **Verify permissions and save:** verify dashboard/data source view permissions; if provisioned, manage dashboard JSON/YAML in a repository with review. Never store tokens/secrets inside panel configs.

### 12.3. Thresholds Need Ownership and Lifecycle

Color thresholds are an **operational decision**, not decoration. Record the owner/team, rationale, SLO or capacity test source, applicable environment, review date, and exceptions. When autoscaling or workload profiles change, capacity/baselines shift and thresholds must be re-evaluated. Dashboard edit permissions and provisioning workflows prevent accidental unreviewed edits to production thresholds.

## 13. Hands-on Exercise: Two Panels from One Metrics Source

**Hypothetical scenario:** the `checkout` service runs four pods in namespace `commerce` of the `prod` environment. Prometheus collects per-pod `checkout_queue_depth` and `checkout_queue_capacity`; some requests also emit timeout logs and traces. The on-call team wants to know if the overall queue is nearly full and which pod to inspect first.

### Tasks

1. **Verify source:** in Explore, verify both metrics exist, check `service`, `environment`, `namespace`, `pod` labels, and scrape health. Note if any pod lacks series.
2. **Write Gauge query:** compute total queue depth divided by total capacity as in section 7; state conditions for summation to be valid and what happens if denominator is 0.
3. **Configure Gauge:** unit Percent (0–1), Min=0, Max=1; illustrative policy warning 0.60, critical 0.85. Explain why the Absolute threshold is 0.60 rather than 60.
4. **Write Bar gauge query:** group by `namespace,pod` as in section 8. Verify four series return and configure one bar per pod.
5. **Verify:** suppose the ratios are 0.32, 0.61, 0.92, 0.49. Identify which bar is green/yellow/red per policy and propose an investigation order.
6. **Test Reduce:** compare Last/Last not null against Max over a 15-minute window. If a pod spiked to 95% and returned to 52%, why is calling Max "current queue" wrong?
7. **Check No data:** suppose pod `checkout-c` stopped scraping after 10:05. Describe how to display this without misleading viewers and what signals to check before concluding the pod is healthy.
8. **Add drilldown:** from a red pod, open queue depth/throughput Time series at the same timestamp, find timeout logs, and follow trace IDs into Tempo when available.
9. **Describe threshold governance:** state who must approve warning/critical thresholds before production rollout and why a red panel does not automatically send an alert.

### Self-Check Answer Key

| Case | Reasonable outcome |
|---|---|
| Queue utilization 0.32 | 32%, **green** per illustrative policy |
| Queue utilization 0.61 | 61%, **yellow** |
| Queue utilization 0.92 | 92%, **red**; investigate capacity, workers, and throughput |
| Queue utilization 0.49 | 49%, **green** |
| Query 0.82 with unit Percent (0–1) | Displays **82%**, red threshold starts at raw 0.85 |
| Capacity does not exist | Cannot label queue depth as utilization ratio |
| One pod `No data` | Do not treat as 0; check scrape and sample timestamps |
| Gauge turns red | Does not create an alert; a separate alert rule is needed to notify |

## 14. Takeaways

**Gauge** fits when highlighting a few values against a **justified reference level**; **Bar gauge** fits when comparing multiple entities sharing the same quantity and scale. Their reliability lies in **measurement definitions, denominators, units, min/max, thresholds, timing, and telemetry coverage**, not in color styling. Threshold configuration is a **status display mechanism**, not an alert rule. Pairing Gauge/Bar gauge with Time series, Explore, Logs, and Tempo Trace view enables operators to move from current anomaly magnitude to timeline and concrete evidence, while avoiding coercing No data to 0 or reusing one threshold across incompatible measurements.
