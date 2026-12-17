# Choosing Absolute vs. Percentage Thresholds

A Grafana panel displays RAM usage as **8 GiB**. Is that value dangerous? If the machine has a 10 GiB limit, utilization is **80%**; if the machine has a 64 GiB limit, it is only **12.5%**. Both numbers are true, yet they answer **two different operational questions**. An 8 GiB threshold and an 80% threshold cannot be swapped interchangeably across all services.

In Grafana there is an even easier trap: the **Thresholds → Mode → Percentage** option on some panels means *positioning thresholds as a percentage of the axis/field's Min–Max range*, **not** automatically computing CPU, RAM, or error percentage from raw data. To build a percentage RAM utilization metric, you still have to compute **used / capacity** or query an existing ratio metric.

This lesson belongs to the **Metrics and Thresholds** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; using **Explore, panels, variables, transformations, cross-signal links, permissions, and provisioning** to analyze system incidents. This lesson helps you choose, configure, and test thresholds accurately against data semantics.

## 1. Learning Objectives

Upon completing this lesson, learners will be able to:

1. Distinguish **absolute metric thresholds**, **metric ratio (%) thresholds**, and **Grafana's Percentage threshold mode**.
2. Select thresholds grounded in operational questions, units, denominators, and real system limits.
3. Compute ratios in PromQL when needed, avoiding confusion between **0–1** data and **0–100** data.
4. Configure thresholds and colors for **Stat, Gauge, Bar gauge, Time series, and Table** where supported by the visualization.
5. Distinguish **panel colors/thresholds** from **Grafana Alerting, SLOs, and Prometheus recording/alerting rules**.
6. Verify boundary cases, missing denominators, zero values, **No data**, variable changes, and time-range changes.
7. Write acceptance criteria helping on-call engineers understand why a panel changed color and what to do next.

## 2. Three Different Meanings Often Called "Percentage Thresholds"

Before configuring, confirm which case your team means.

| Concept | Meaning | Example | Where to handle? |
|---|---|---|---|
| **Absolute metric threshold** | Compares metric value to a fixed mark in the same unit | p95 latency exceeds **0.5 seconds** | Query returns seconds; panel threshold value 0.5 |
| **Ratio (%) metric threshold** | Compares a ratio defined as **numerator/denominator** against a percentage mark | RAM used / RAM limit exceeds **80%** | Compute ratio in query/metric; compare to 80 if output is 0–100 |
| **Grafana Percentage threshold mode** | Color steps placed at a fraction of the configured/derived **Min–Max range** of the field | On a **0–200 GiB** scale, **80% of scale** equals **160 GiB** | Thresholds mode Percentage and field Min/Max |

Conceptual formula for **range-based Percentage threshold mode**:

\[
T = L + \frac{p}{100}(U-L)
\]

Where:

- \(L\): the **Min** value of the scale;
- \(U\): the **Max** value of the scale;
- \(p\): threshold entered on a **0–100%** scale;
- \(T\): actual boundary value in the metric's unit.

For example, **Min = 20**, **Max = 220**, and threshold **80%**:

\[
T = 20 + 0.8(220-20)=180
\]

This threshold is **180 units**, not the number 80, and not 80% of an external resource limit unless that limit has been mapped into Min/Max.

### 2.1. A Very Easy Example to Confuse

A `used_memory_bytes` metric returns **8,589,934,592 bytes**, equal to **8 GiB**. The user wants red when RAM usage exceeds 80% of the limit.

**Semantically correct approach:**

- Retrieve the real limit, e.g., **10 GiB** for that instance.
- Compute `100 × used / limit`, yielding **80**.
- Configure field unit **Percent (0–100)** and Threshold mode **Absolute** with color boundary at **80**.

If instead you switch to **Threshold mode Percentage** with an arbitrarily chosen Max of 16 GiB, 80% of the scale becomes **12.8 GiB**, not 8 GiB. Colors reflect percentage *of the display scale*, not necessarily *percentage of allocated RAM*.

**Key rule:** a display unit containing "%" and threshold mode "Percentage" are **two independent settings**. Never turn on Percentage mode merely because the field displays percentages.

## 3. When to Use Absolute Thresholds?

Absolute thresholds make sense when the **actual value in a specific unit** directly determines action. Examples:

- **API p95 latency:** exceeding 0.3 s or 300 ms per team-agreed target.
- **Pending jobs in queue:** exceeding 500 jobs requires adding workers.
- **Free disk space:** dropping below 20 GiB leaves insufficient room for a scheduled batch job.
- **Device temperature:** exceeding safe limits specified by manufacturer or operations.
- **Concurrent connections:** a backend with a verified fixed connection ceiling.

Absolute thresholds must share the **same unit** as the data being compared. If Prometheus returns duration in **seconds**, a 300 ms mark must be written as **0.3** in raw thresholds, or the query must consistently convert to ms.

| Metric/query returns | Target | Absolute mode threshold value |
|---|---|---:|
| Latency in seconds | Color warning when exceeding **300 ms** | **0.3** |
| Latency multiplied by 1,000, in ms | Mark **300 ms** | **300** |
| Disk free in bytes | Mark **20 GiB** | **21,474,836,480** bytes |
| Queue length in jobs | Mark **500 jobs** | **500** |
| Error ratio multiplied by 100 | Mark **1% errors** | **1** |
| Error ratio in 0–1 form | Mark **1% errors** | **0.01** |

Numbers and units in the table illustrate conversion only. **Do not adopt them as default production thresholds**: acceptable values must be grounded in SLOs, capacity, load, policy, and real testing.

### 3.1. Absolute Thresholds Still Require Knowing Danger Direction

Some metrics are **higher-is-worse**, like latency, error ratio, and queue depth. Others are **lower-is-worse**, like free disk bytes, ready replica count, or remaining telemetry sample count.

Thus the same "above 80 turns red" rule **does not fit** all metrics. For free space, red may be needed when **below** a safe floor. Configure **threshold steps, base color, and color bands** carefully against your Grafana version's actual rendering rules. When direction feels inverted, consider expressing the metric as **% used** instead of **% free** and state the definition explicitly.

### 3.2. Absolute Thresholds Can Be Unfair Across Entities

Suppose:

| Instance | RAM used | RAM limit | If red at 8 GiB |
|---|---:|---:|---|
| A | 8 GiB | 10 GiB | Triggers at 80% |
| B | 8 GiB | 64 GiB | Triggers at 12.5% |
| C | 6 GiB | 6 GiB | Never triggers 8 GiB despite hitting 100% |

The **8 GiB** threshold is an accurate absolute number, yet it is **unsuitable for assessing out-of-memory risk** across instances with different limits.

When operational action depends on **resource share consumed relative to a limit**, prefer computing the ratio against **each entity's actual limit**.

## 4. When to Use Metric Percentage Ratio Thresholds?

Use a ratio when operators need to know **utilization or affected share relative to a total/limit**:

- **RAM usage ratio:** used bytes / allocated limit bytes.
- **Disk usage ratio:** used space / total available space on that filesystem.
- **HTTP error ratio:** failed HTTP requests / total HTTP requests under the same definition.
- **CPU utilization:** usage relative to appropriate capacity/quota.
- **Success ratio:** successful requests / total requests.
- **Error budget consumed:** fraction of error budget spent within a well-defined SLO window.

Common formula:

\[
\text{Percentage (\%)} = \frac{\text{Numerator}}{\text{Denominator}}\times100
\]

To be valid, verify **what the denominator is**, whether it shares the exact timestamp/label set with the numerator, and how zero-denominator or missing-data cases are handled.

### 4.1. RAM Example: Computing Relative to Allocated Capacity

Assume an application exposes two illustrative gauges:

- `app_memory_used_bytes`: bytes currently used.
- `app_memory_limit_bytes`: corresponding byte limit.

If each service yields one series after label grouping, one way to compute **service total**:

```promql
100 *
sum by (service) (
  app_memory_used_bytes{environment="production"}
)
/
sum by (service) (
  app_memory_limit_bytes{environment="production"}
)
```

The output returns **0–100** when data and limits are compatible and services stay within limits. Exceeding limits can produce values above 100%; verify metric semantics. This query assumes all `used` and `limit` series represent the **same workload set**, are not duplicated by exporters, and exclude zero/undefined limits.

Use **Stat/Gauge/Time series** and configure:

- Unit: **Percent (0–100)**.
- Threshold mode: **Absolute**.
- Example steps: **70** warning, **85** danger; specific thresholds approved by the team.
- Gauge Min/Max: typically **0/100** if truly bounded as utilization; if exceeding 100 is possible, check display policy.

When needing to detect individual instances at risk of OOM, **summing by service** can hide a full instance. Compute the ratio **per pod/instance first**, then take max or show each entity separately.

### 4.2. HTTP Error Ratio Example: Error Percentage vs. Error Count

Assume an application has counter `http_server_requests_total` with labels `service` and `status`.

**HTTP 5xx rate (requests/s):**

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      status=~"5.."
    }[$__rate_interval]
  )
)
```

This is **errors per second**, not error ratio.

**5xx ratio as %:**

```promql
100 *
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production"
    }[$__rate_interval]
  )
)
```

This query matches intent when:

1. Both sides use the **same rate window** and same environment/service filters.
2. The counter truly covers the request set with well-defined HTTP statuses.
3. 5xx data and total requests share compatible label matching after `sum by (service)`.
4. The denominator is valid and has sufficient data in the query window.

If the error counter has never incremented, the **5xx series may be absent**, which differs from a confirmed 0 observation. Never replace empty results with 0% unless you prove total requests are still collected and instrumentation policy permits that interpretation.

### 4.3. Ranges 0–1 and 0–100: Two Representations of the Same Ratio

| Raw value | Meaning if 0–1 range | Meaning if 0–100 range |
|---:|---|---|
| 0.8 | 80% | 0.8% |
| 0.05 | 5% | 0.05% |
| 1 | 100% | 1% |
| 80 | Not 80%, but 80× ratio | 80% |

Grafana typically provides **Percent (0–1)** and **Percent (0–100)** under Standard options (exact UI names vary by version). Accordingly:

- If the query returns **0.8** to represent 80%, use unit **Percent (0–1)** and threshold **0.8** in **Absolute** mode.
- If the query returns **80**, use unit **Percent (0–100)** and threshold **80** in **Absolute** mode.

**Selecting a Percent unit changes display only**, not automatically turning a measurement into a mathematically valid ratio. Verify the query formula first.

## 5. Grafana's Percentage Mode: Percentage of Min–Max

In visualizations supporting **Thresholds → Mode**, the two common choices are **Absolute** and **Percentage**.

### 5.1. How Do Absolute and Percentage Compute Boundaries?

Suppose a numeric field represents used storage (GiB), axis from Min = 0 to Max = 200.

| Threshold input | Absolute mode | Percentage mode |
|---:|---:|---:|
| 50 | Mark **50 GiB** | Mark **100 GiB** (50% of 0–200) |
| 70 | Mark **70 GiB** | Mark **140 GiB** |
| 80 | Mark **80 GiB** | Mark **160 GiB** |
| 90 | Mark **90 GiB** | Mark **180 GiB** |

If Max changes to **100 GiB** while still using Percentage 80, the actual mark shifts from **160 GiB** to **80 GiB**. If Grafana infers Min/Max automatically from data, changing the time range, series, or panel type can shift threshold positions. Therefore, for operational thresholds with fixed meaning, **never rely on auto-scaled data bounds without testing**.

### 5.2. Example with Non-Zero Min

A test gauge uses Min = 20 and Max = 220:

```text
Raw value:       20       60       100      140      180      220
Scale percent:    0%      20%       40%      60%      80%     100%
                                                    ^
                                          Percentage threshold = 80%
```

The 80% boundary sits at **180**. It is not at **176** (80% of 220) because the scale begins at 20, not 0.

### 5.3. When Percentage Mode Is a Sensible Choice

Percentage threshold mode works when:

- You intentionally want steps placed at **a fraction of a display range with well-defined Min/Max**.
- A scale has **fixed, operationally meaningful bounds** and percentage of that scale is the exact question being answered.
- You want a uniform coloring rule by relative position within a consistent Min–Max band, verified against real series.

Example: a Gauge with Min = 0, Max = 200 where the team defines attention starting at **70% of the band**, i.e., 140 units. State clearly that **this is percentage of the scale**, not 70% of each instance's RAM limit unless Min/Max has been mapped to that exact limit.

### 5.4. When Not to Use Percentage Mode

- The metric is an **error ratio (0–100)** needing a 1% SLO-based threshold. Use **Absolute = 1**, do not default to Percentage = 1.
- Max capacity differs across pods while the panel uses **one shared Max** for all.
- Min/Max are inferred from series and change over time, making actual thresholds unstable.
- Negative/positive ranges or non-zero Min trick readers into assuming "% of capacity".
- You need a fixed unit value like 300 ms or 20 GiB.
- Switching to Percentage mode solely to get prettier colors without knowing the formula and domain.

**Best practice:** when a threshold expresses a concrete operational criterion, **compute the semantically right metric in the query** and apply an **Absolute threshold** to it. Pick Percentage mode only when genuinely targeting the Min–Max range.

## 6. Designing Thresholds Around Actions, Not Favorite Colors

Every threshold should stem from a **definition and an action**. Hypothetical examples for checkout:

| Metric | What on-call needs to know | Illustrative threshold | Action to consider |
|---|---|---|---|
| HTTP 5xx ratio (%) | How many requests are failing? | Attention ≥0.5%; critical ≥2% in chosen window | Open Explore, inspect logs/traces and recent changes |
| p95 latency (s) | What duration are 95% of requests under? | Attention ≥0.3 s; critical ≥0.5 s | Check downstreams and span timings |
| RAM used / limit (%) | Does the instance have memory headroom? | Attention ≥75%; critical ≥90% | Inspect pod/instance, OOMs, memory limits |
| Queue depth (jobs) | Is there a backlog to process? | Attention ≥300; critical ≥800 | Inspect enqueue/dequeue rates and worker count |
| Disk free (GiB) | Enough space for scheduled batch? | Warn if **below** 20 GiB | Check growth rate and cleanup schedule |

**Values in the table are illustrative, not default Grafana SLOs or operational policies.** Teams must validate thresholds with service owners, system capacity, incident history, and business definitions.

### 6.1. Valid Thresholds Must Bind to Units and Time Windows

An HTTP 5xx ratio of **2% over 1 minute** and **2% over a whole month** do not carry the same meaning. Depending on the query, a Time series point might come from a `rate(...[5m])` window, whereas a Stat might pick **Last**, **Mean**, or **Max** over many points.

When documenting a threshold, state it completely:

> "Checkout HTTP 5xx ratio, computed from counters over a 5-minute window, turns red when the displayed value reaches or exceeds 2% per team policy."

If the query window changes to 1 hour or the panel changes reduction, **threshold 2 may no longer represent the same risk**.

### 6.2. Never Apply an Aggregate Threshold to Individual Entities

Consider a dashboard for three pods:

| Pod | RAM used | RAM limit | Utilization |
|---|---:|---:|---:|
| checkout-1 | 5 GiB | 6 GiB | 83.3% |
| checkout-2 | 4 GiB | 12 GiB | 33.3% |
| checkout-3 | 3 GiB | 12 GiB | 25.0% |

Service-wide utilization is:

\[
\frac{5+4+3}{6+12+12}\times100=40\%
\]

Yet pod `checkout-1` is already at **83.3%**. A green **40%** service Gauge does not mean all pods are safe. If the operational goal is preventing per-pod OOMs, display **per-pod utilization** or the max of per-pod ratios over the same dataset.

**Ratio of sums** and **mean of individual ratios** also differ whenever denominators differ. Never run `avg()` across ratios and assume it equals the service-wide ratio.

## 7. Configuring Thresholds in Grafana

Menu names vary across **versions, visualizations, and plugins**. The core workflow across **Stat, Gauge, Bar gauge, Time series, and Table** normally spans query, field options, and threshold steps.

### 7.1. Start from a Verified Query

1. In **Explore**, pick the right Prometheus or relevant data source.
2. Run the metric query with dashboard-matching time range and variables.
3. Verify **raw unit and value range**: seconds/ms; bytes/GiB; 0–1/0–100 ratio; absolute count.
4. Note the meaning of **0**, **null**, absent series, and query errors.
5. Only when values make sense should you switch to the panel editor to set colors/thresholds.

If the query is wrong, thresholds just color **a wrong number**; they never fix underlying bugs.

### 7.2. Defining Colored Bands

Illustrative example for checkout error ratio already computed as **0–100%**, **Absolute** mode:

| Value band | Illustrative color | Meaning |
|---|---|---|
| Below 0.5% | Green | Within normal band per sample rule |
| From 0.5% to under 2% | Yellow/orange | Attention |
| 2% and above | Red | Requires investigation |

When setting threshold steps, configure **Base** for the first band, then add **0.5** and **2** steps with desired colors. Check behavior **at the exact boundary**, because rendering/mapping interactions should be tested in your specific Grafana version.

In Time series, you can color lines/areas or render **threshold lines/regions** depending on visualization and settings. In Stat/Gauge/Bar gauge, colors can apply to text, background, or bar/arc. **Thresholds define the value band logic, while Color scheme and Show thresholds control where colors appear.**

### 7.3. Field Overrides for Multi-Metric Panels

When one panel holds multiple fields with different thresholds, never share one default threshold set across all:

- **HTTP error ratio**: unit Percent (0–100); steps 0.5 and 2.
- **p95 latency**: unit seconds; steps 0.3 and 0.5.
- **Queue depth**: unit jobs; steps 300 and 800.

Use **Field overrides** targeting the exact series/field. Only combine metrics in one panel if viewers can clearly read each quantity; often splitting panels avoids colliding axes and threshold colors.

When matching overrides by field name, verify whether legend edits, labels, query Ref IDs, or transformations cause overrides to match the wrong series. Use stable names/labels and re-verify after provisioning.

### 7.4. Min/Max, Thresholds, and Colors Are Not the Same Thing

Three settings are often confused:

1. **Min/Max:** display bounds of a field/panel, affecting Gauge fill position or axis (and Percentage threshold mode).
2. **Threshold steps:** color boundaries under Absolute or Percentage mode.
3. **Color scheme/Value mappings:** how colors and mapped labels are picked and rendered in the panel.

For example, an error ratio Gauge has **Min = 0, Max = 100**, mode **Absolute**, threshold **2**. Having only 2% of the Gauge colored red is **not wrong**; it reflects a tight SLO metric. Switching mode to **Percentage** on a 0–100 range happens to keep boundary 2 at 2, solely by **coincidence because Min = 0, Max = 100**. On any other range, the meaning breaks.

### 7.5. Illustrative Dashboard JSON Fragment

This is a **conceptual fieldConfig snippet** for reading configuration, **not a complete importable dashboard JSON**. Exact structure/options vary by version and panel:

```json
{
  "fieldConfig": {
    "defaults": {
      "unit": "percent",
      "min": 0,
      "max": 100,
      "thresholds": {
        "mode": "absolute",
        "steps": [
          {"color": "green", "value": null},
          {"color": "orange", "value": 0.5},
          {"color": "red", "value": 2}
        ]
      }
    }
  }
}
```

Here:

- `unit: "percent"` displays percentages via field options; verify this unit corresponds to **0–100** data in your running version.
- `mode: "absolute"` compares steps **0.5** and **2** directly against raw field values.
- `min/max` define the chosen visualization bounds; in Absolute mode they do not scale thresholds into range percentages.
- `value: null` on **Base** represents the base band, not null source data.

When provisioning, save the configured dashboard via UI, inspect the real exported JSON, version-control it, and read back after deployment rather than copying an illustrative fragment straight into production.

## 8. End-to-End Example: Picking Thresholds for Checkout Operations

Suppose a team builds a dashboard to detect checkout failures. Three questions must be answered:

1. **How many requests are failing?**
2. **How slow are requests getting?**
3. **Is the system approaching memory limits?**

### 8.1. Panel A — HTTP Error Ratio

Illustrative PromQL:

```promql
100 *
sum by (service) (
  rate(http_server_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_server_requests_total{
    service="checkout"
  }[5m])
)
```

**Design:**

- Data source: Prometheus.
- Visualization: Time series for trend; add Stat if a current number is needed.
- Query returns ratio on **0–100**, when denominator is meaningful.
- Threshold mode: **Absolute**.
- Illustrative thresholds: 0.5% (attention), 2% (critical).
- Value unit: Percent (0–100).
- Handle zero-traffic / missing-error-series cases.

**Never do this:** see "%" in the panel and pick Percentage threshold mode without understanding Min/Max; or set threshold **0.02** when the query returns **2** for 2%.

### 8.2. Panel B — p95 Latency

With a classic histogram exposing matching bucket metrics:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout"
      }[5m]
    )
  )
)
```

**Design:**

- Output from `..._seconds_bucket` is in **seconds**.
- Threshold mode: **Absolute**.
- Illustrative boundaries: 0.3 s and 0.5 s.
- Field unit: seconds/duration, allowing Grafana to format ms where appropriate.
- Use this query only when the source is a **classic histogram** with `le` buckets; native histograms or other instrumentation need corresponding expressions.
- Never average per-service p95s to claim a system-wide p95.

**Never do this:** enter threshold **300** when raw query values are **0.3 seconds**, even if the panel displays "300 ms". Thresholds evaluate against **raw values**, not post-formatting strings.

### 8.3. Panel C — RAM Utilization Ratio

Suppose illustrative per-pod metrics exist:

```promql
100 *
app_memory_used_bytes{
  service="checkout"
}
/
on(service, pod)
app_memory_limit_bytes{
  service="checkout"
}
```

This expression is valid as intended only if **metrics/labels are real**, each pod has a **valid one-to-one mapping**, and `service`, `pod` labels denote identical entities on both sides. If vector matching becomes many-to-many, limits are missing, or the source uses different labels, fix the query rather than patching panel colors.

**Design:**

- Display Bar gauge/Table per pod, or a Stat of **max pod ratio** when detecting endangered pods.
- Unit: Percent (0–100).
- Threshold mode: **Absolute**, illustrative steps 75 and 90.
- To show absolute bytes, place a separate panel for used/limit in bytes.
- Never convert dynamic per-pod resource limits into Percentage mode with **one arbitrary Max** across all pods.

### 8.4. Decision Matrix

| Panel | Data frame/query returns | Threshold mode to use | Reason |
|---|---|---|---|
| HTTP 5xx ratio | 0–100 (%) | **Absolute** 0.5 and 2 | Threshold on computed ratio, not % of scale |
| p95 latency | Seconds | **Absolute** 0.3 and 0.5 | Actual duration drives operational action |
| RAM used/limit | 0–100 (%) | **Absolute** 75 and 90 | Per-pod limit is already in denominator |
| Queue | Job count | **Absolute** per capacity | Actual counts |
| Simulated 0–200 Gauge with mark at 80% of band | Raw units 0–200 | **Percentage** 80 *if that is the exact goal* | Percentage of defined Min–Max band |
| Disk free bytes | Remaining bytes | **Absolute** with red at low values | Risk occurs near the minimum |

## 9. Thresholds and Alerting: Similar Threshold Idea, Different Responsibilities

Red in a Stat/Gauge/Time series is **panel presentation**. It **does not create a Grafana Alerting rule**, contact point, notification policy, silence, evaluation group, or on-call page.

### 9.1. Key Differences

| Question | Panel threshold | Alert rule |
|---|---|---|
| When evaluated? | Whenever the panel fetches data for display, per time range/query/reduction | On the alert evaluator's schedule and configuration |
| Primary effect | Coloring, threshold lines, visual readability | Generates alert states and can send notifications |
| Browser-dependent? | Someone must view the panel to see colors | Evaluated independently of whether any dashboard is open |
| Missing data state? | Depends on query, panel, mapping, and display policy | Has dedicated No Data/Error handling and evaluation rules |
| Configuration target | Panel/field options and thresholds | Rule expression, conditions, evaluation, routing, and permissions |
| Replaces SLO? | No | Does not replace SLO definitions; alerts must align with SLI/SLO |

For real SLOs, panel colors and alerts should share the **metric definition**, though they may require different windows, pending durations, or notification policies. A 2% red threshold on a dashboard **does not mean** paging on-call on a single breach point.

### 9.2. Avoiding "Panel Turned Red but Nobody Got Notified"

If the team needs active on-call notifications, define **a separate alert requirement**: metric and evaluation window, threshold, pending duration, No Data/Error handling, routing labels, contact point, owner, and test procedure. Never treat saving panel colors as completing alerting.

Conversely, if users only need **situational observation** when opening dashboards, not every visual threshold needs an alert rule.

## 10. With Loki and Tempo, Define the Metric Before Applying Thresholds

### 10.1. Loki: Log Lines vs. Log Counts

A LogQL log-line query:

```logql
{service_name="checkout"} |= "timeout"
```

Returns log lines with message, timestamp, and labels — **not numbers** for a Gauge threshold.

To count timeout logs per 5 minutes:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

The output is the **number of matching log lines in a 5-minute window**. You can set an **absolute threshold** on log count/window when operationally justified. For logs/second, use LogQL `rate()` and thresholds in logs/s.

To get a "log error ratio", do not arbitrarily divide error logs by traffic: **one request can emit multiple logs or none**. Define the exact denominator and event relationship before calling it a failed request percentage.

### 10.2. Tempo: A Specific Trace Is Not a Ratio Metric

A trace in Tempo contains spans, durations, and parent–child trees. You can inspect traces to debug slow requests after a metric crosses a threshold; however, **a trace waterfall is not a Time series metric** for service-wide percentage thresholds.

Only if your infrastructure has **span metrics, service graph metrics, TraceQL metrics**, or a compatible mechanism generating numeric time series can you pick thresholds based on that series' definition and unit. This capability depends on version, backend, instrumentation, and pipelines; connecting Tempo to Grafana alone does not automatically create every metric.

### 10.3. Navigating from Thresholds to Evidence

Suppose the error ratio panel turns red:

1. Preserve **time range and service** at the breach timestamp.
2. Open **Explore** to verify PromQL.
3. Use a **data link/dashboard link** to filter Loki logs for the same service and time.
4. If logs contain a **trace ID** and Tempo still retains the trace, open it to examine slow/failed spans.
5. Return to the dashboard and record investigation findings.

A threshold is a **prompt to inspect**, not standalone proof of root cause. Correlate logs and traces to identify the underlying cause.

## 11. Verifying Thresholds Against Edge Cases

This is the most crucial step before handoff. Never test only with one huge value that turns the panel red.

### 11.1. Test Matrix for 0–100 Error Ratio, Absolute Mode

Assume green Base, orange from 0.5, red from 2:

| Query value | Expected display per sample rule | What to verify |
|---:|---|---|
| 0 | Green | Is it a true 0 or artificially filled missing series? |
| 0.49 | Green | Value right below step |
| 0.5 | Orange per band definition | Behavior **exactly on the boundary** |
| 1.99 | Orange | Middle band |
| 2 | Red per band definition | Behavior on red boundary |
| 5 | Red | Upper band |
| null / no series | **Never treat as green by default** | Empty state, no data handling |
| Query error | Displays/signals error | Data source and permissions |

These thresholds are examples only. In your real Grafana version, test boundary values to ensure threshold steps, base color, and color scheme behave as expected—especially with value mappings or transformations.

### 11.2. Test Matrix for Percentage Threshold Mode

Test config **Min = 20**, **Max = 220**, Percentage threshold = **80**:

| Raw value | Position in range | Note |
|---:|---:|---|
| 20 | 0% | Bottom of scale |
| 100 | 40% | Below 80% mark |
| 160 | 70% | Below 80% mark |
| 179.9 | Near 80% | Close to boundary |
| 180 | 80% | Exact boundary per formula |
| 200 | 90% | Past boundary |
| 220 | 100% | Top of scale |

If the environment auto-computes Min/Max, record the **actual Min/Max** during testing. Never write "Percentage 80 equals 180" without specifying both endpoints of the band.

### 11.3. Cases That Cause Panels to Mis-Evaluate

- Query returns **0.8**, unit is **Percent (0–100)**, Absolute threshold 80 → actually comparing 0.8 against 80, off by 100× from the 80% goal.
- Query returns **80**, unit is **Percent (0–1)** → displayed number becomes 8,000% while raw value is unchanged.
- Query returns latency in **seconds**, user enters threshold 300 because panel renders "300 ms" → threshold inflated 1,000×.
- Query takes the **average** of RAM ratios across all pods when trying to find near-OOM pods → small-pod risk is hidden.
- Gauge uses Percentage mode with Min/Max auto-scaling by time range → color boundaries shift without any operational policy change.
- Stat uses reduction **Mean** instead of **Last** or **Max** → colors reflect a different statistical question.
- On *No data*, a value mapping prints "Healthy" or fills 0 by default → masks telemetry collection failure.

## 12. Permissions, Provisioning, and Reproducibility of Thresholds

Color thresholds can be saved inside dashboard configuration along with field options/overrides, yet operations still require governance:

| Role / Aspect | What to confirm |
|---|---|
| **Dashboard viewer** | Has folder/dashboard and data source access; can read colors, labels, units |
| **Panel editor** | Has edit access to the right dashboard; changes undergo review |
| **Data source admin** | Queries metrics/logs/traces against the right tenant and scope |
| **Provisioning/GitOps** | Thresholds, Min/Max, units, overrides, UIDs, and data source mappings live in primary source config |
| **Dashboard variables** | When switching environment/service/pod, do thresholds still make sense? |
| **Alerting** | Independent alert rules exist if truly required; never inferred from panel colors |
| **Documentation policy** | Has an owner, threshold approver, adjustment date/rationale, and rollback plan |

In provisioned environments, editing thresholds in the UI can be overwritten on the next Git-driven deployment. After making changes, **Save**, commit the config to the primary source of truth, and **readback** on the target instance.

Never place Prometheus/Loki/Tempo credentials, tokens, or sensitive data in dashboard JSON or documentation. Thresholds and dashboards do not replace backend data authorization policies.

## 13. Decision Workflow for Choosing Thresholds

```mermaid
flowchart TD
    A["Operational question and action to support"] --> B{"Is metric in the right unit and definition?"}
    B -->|No| C["Fix query / instrumentation / labels"]
    C --> B
    B -->|Yes| D{"Does risk depend on absolute level or ratio to total/limit?"}
    D -->|Absolute level| E["Use raw metric; Absolute threshold in same unit"]
    D -->|Ratio| F["Compute valid numerator/denominator in query"]
    F --> G["Unit Percent (0–1 or 0–100)"]
    G --> H["Absolute threshold matching query values"]
    D -->|Position in Min–Max band| I["Define meaningful fixed Min/Max"]
    I --> J["Consider Percentage threshold mode"]
    E --> K["Test boundaries, zero, null, No data"]
    H --> K
    J --> K
    K --> L{"Does panel support right on-call decision?"}
    L -->|No| M["Adjust metric/threshold/visualization"]
    M --> K
    L -->|Yes| N["Save, readback, permissions, provisioning, sign-off"]
```

The diagram stresses: **metric definition precedes color configuration**. If you do not know what a quantity represents, switching threshold modes cannot create a trustworthy threshold.

## 14. Lab Exercise: Configuring and Comparing Both Threshold Modes

### Lab Prerequisites

Working Grafana and Prometheus data source with permission to edit a test dashboard. Loki/Tempo are optional extensions if ingested data is present. Metric names like `http_server_requests_total` and `app_memory_used_bytes` are **hypothetical**; substitute real metrics present in your lab.

### Part A — Test Absolute Thresholds for Error Ratio

1. Open **Explore** and identify a query returning a valid error ratio on **0–100** (use the sample PromQL if matching metrics exist).
2. Record **time range, service, unit, rate window, series count, and sample values**.
3. Create Stat and Time series panels from the query with unit **Percent (0–100)**.
4. Configure **Threshold mode Absolute**; green Base, 0.5 orange, 2 red per the example.
5. Verify values below/at/above thresholds. If the lab lacks data right on boundaries, use an approved safe test source or test fixture; **never alter production series just to trigger colors**.
6. Test *No data* behavior by choosing an empty range; verify it does not falsely render 0%.

### Part B — Switch Modes While Keeping Min/Max to Observe the Difference

1. On an independent test panel, select a metric with clear numeric values and set **Min = 20, Max = 220**.
2. Set **Absolute threshold 80**; record the real boundary as 80.
3. Switch to **Percentage threshold 80**; record the corresponding boundary as 180.
4. Use Inspect → Data to verify **query values did not change**, only color/band rules shifted.
5. Temporarily change Max to 120; observe the Percentage 80 boundary shift to **100** per `20 + 0.8×(120-20)`.
6. Restore original settings and write a conclusion on when Percentage mode is unsuitable for fixed thresholds.

### Part C — Absolute Capacity vs. Capacity Percentage Thresholds

1. Find a metric pair for used capacity and limit on the same entity, or use a provided test dataset.
2. Create a **used bytes** panel with bytes unit and an illustrative absolute mark.
3. Separately compute **100 × used / limit** per pod or service matching business meaning.
4. Create a Gauge/Bar gauge with **Absolute threshold 80 or 90** on the 0–100 result.
5. If multiple pods have different limits, compare colors of both approaches and explain why the ratio approach fits resource exhaustion risk better.
6. Test missing or zero limits; do not fabricate a safe 0 ratio.

### Part D — Operational Verification

1. Inspect queries and data frames using **Explore, Query inspector, and Inspect → Data**.
2. Switch service, environment, and time range if dashboard variables exist; do thresholds remain valid?
3. Add a panel description documenting **unit, calculation window, and color band meaning**.
4. If an alert is needed, write separate requirements for evaluation, No Data, routing, and contact point; never assume red creates an alert.
5. Save the dashboard, reload, and verify thresholds/field overrides persist. For provisioned labs, check the deployed configuration.
6. If Loki/Tempo exist, jump from a breached panel to related logs/traces; distinguish threshold colors from root-cause evidence.

### Acceptance Sheet

| ID | Pass criterion |
|---|---|
| **AC-01** | Names the three types: absolute metric, ratio metric (%), and Percentage mode of Min–Max scale |
| **AC-02** | Explains why metric 0.8 differs from 80 when paired with percentage units |
| **AC-03** | Picks threshold 0.3 for a latency metric in seconds when policy is 300 ms |
| **AC-04** | Correctly computes Percentage 80 with Min=20, Max=220 as 180 |
| **AC-05** | Uses `used/limit` ratio to avoid unfair absolute thresholds across pods |
| **AC-06** | Verifies panel rendering on boundary, zero, null, No data, and query error |
| **AC-07** | Distinguishes color-changing thresholds from a Grafana Alerting rule |
| **AC-08** | Saves and reloads dashboard, confirming unit/field overrides/Min/Max/threshold mode remain intact |
| **AC-09** | Documents operational actions tied to color bands and real data sources |

## 15. Pre-Handoff Threshold Checklist

- [ ] Viewers know **what the metric measures** and which direction (up/down) is bad.
- [ ] Query has the **right unit** and expected labels/service/environment.
- [ ] For ratios (%), **numerator, denominator, time window, and 0–1 vs. 0–100 scale** are agreed.
- [ ] **Absolute vs. Percentage threshold mode** is deliberately selected; Percentage mode is not confused with computing a ratio.
- [ ] When using Percentage mode, **Min/Max are meaningful and reproducible**, with conversion marks documented.
- [ ] When using absolute thresholds, values match the **raw output unit** (seconds/ms, bytes/GiB).
- [ ] Checked **per-pod/instance thresholds** instead of sum/average when failure happens at individual entities.
- [ ] Tested **below/at/above boundary** values and confirmed colors/legends/field overrides.
- [ ] Tested **0, null, zero denominator, absent series, and query error**.
- [ ] Tested across changes in **variables, time range, reduction, and transformations**.
- [ ] Documented **which action corresponds to each color band**, avoiding color-only cues without labels.
- [ ] Separated **dashboard thresholds** from **alert rules** when notifications are needed.
- [ ] Saved, reloaded, and verified **permissions/provisioning**, with an assigned threshold owner.

## 16. Self-Check Questions

1. Why does Percentage threshold mode not automatically compute RAM usage relative to its limit?
2. With Min = 20 and Max = 220, how many units does Percentage threshold 80 equal?
3. An error ratio query returns 0.8 for 80%. Which unit and Absolute threshold should be configured?
4. Another query returns 80 for 80%. Why cannot the configuration from question 3 be kept unchanged?
5. If raw p95 latency is in seconds, does entering threshold 300 represent 300 ms?
6. When pods have different memory limits, when should a `used/limit` ratio be used?
7. Why can averaging RAM usage percentages across pods hide an endangered pod?
8. When there is no 5xx series yet traffic exists, can you assume error ratio is always 0%? What else must be proven?
9. If a Gauge changes color after changing time range while the query stayed fixed, which Min/Max and threshold mode should you check?
10. Does red in a panel automatically send an alert to on-call?
11. When should a threshold be placed **below** a value rather than above?
12. In LogQL, do `count_over_time()` and `rate()` share the same unit?
13. Why is one Tempo trace insufficient to calculate a service-wide error rate?
14. Which verification step catches a field override applying the wrong threshold to a series?
15. When deploying dashboards via provisioning, how do you confirm thresholds remain intact on the target instance?

## Takeaways

**Absolute thresholds** compare against a value in the same unit. **Thresholds on percentage ratio metrics** require a metric that already computes *numerator / denominator* properly. **Grafana's Percentage threshold mode** positions steps by **percentage of the Min–Max range**—it never automatically turns bytes into capacity percent, failed requests into error ratio, or traces into metrics.

Follow **operational question → metric definition and unit → formula → threshold → presentation → verification**. Pretty color bands never compensate for a broken query or missing data, and panel thresholds never replace alerts. Only when units, value bounds, thresholds, and associated actions are all crystal clear does a dashboard reliably guide incident analysis.
