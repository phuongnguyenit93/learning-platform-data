# Configuring Panel-Specific Relative Time and Time Shift

## 1. Why Does One Dashboard Need Multiple Time Perspectives?

When investigating the `checkout` service in Grafana, an operator may want to see **HTTP 5xx errors in the last 15 minutes**, **latency trends over 6 hours**, and **traffic during the same hour last week**. If every panel were forced to use one shared time range, at least one question would suffer: a short window supports fast triage but lacks context, while a long window reveals trends at the cost of smoothing out sudden anomalies.

Grafana lets you use a **shared dashboard time range** and, when appropriate, configure panel-level **Relative time** or **Time shift**. This lesson belongs to the **Time and Resolution** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. The module uses Grafana to query and visualize metrics, logs, and traces from **Prometheus, Loki, Tempo**, or compatible data sources, across Explore, panels, variables, transformations, signal linking, permissions, and provisioning for incident analysis.

After this lesson, you can:

1. Distinguish relative ranges, absolute ranges, and the actual time range queried by each panel.
2. Set **Relative time** so an individual panel views its own window.
3. Set **Time shift** so a panel views an earlier period.
4. Distinguish **panel Time shift** from **PromQL’s `offset` operator**.
5. Keep timestamps, timezones, and resolution consistent when comparing periods.
6. Verify configurations in the UI/Explore and diagnose unexpected results, including `No data`.

> **Key idea:** A panel’s time range is part of the **measurement definition**. Two panels running the same PromQL with different time ranges or time shifts are answering different questions.

## 2. Three Time Layers to Separate

| Layer | Typical setting | Scope of effect | Example |
| --- | --- | --- | --- |
| **Dashboard time range** | Time picker: `Last 6 hours` or absolute From/To | Standard panels on the dashboard | Whole dashboard views the last six hours |
| **Panel Relative time** | Query options → `Relative time` | Overrides the relative span for one configured panel | Error panel shows only the last 15 minutes |
| **Panel Time shift** | Query options → `Time shift` | Shifts a panel’s time window into another period | Traffic panel shows the same window last week |

These layers are separate from **in-query calculation windows**, such as `[5m]` in PromQL `rate()`. For example:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
```

- `Last 6 hours` sets the six-hour span of points plotted on the chart.
- `[5m]` computes the rate from samples in a **five-minute window at each evaluation timestamp**.
- `Time shift = 1w` instructs the panel to query a window shifted back one week.
- **Resolution / step** sets the spacing between evaluation timestamps forming the plotted points.

If you see `[5m]` and assume the panel displays only the last five minutes, you are confusing the **calculation window** with the **chart time range**.

### 2.1. Time Model with Concrete Examples

Suppose the system clock is **14:00 on May 12** (an illustrative anchor, not current wall time).

| Configuration | Expected effective time range |
| --- | --- |
| Dashboard `Last 6 hours`, no panel overrides | 08:00–14:00 on May 12 |
| Panel `Relative time = 15m`, no shift | 13:45–14:00 on May 12 |
| Panel `Relative time = 1h`, `Time shift = 1d` | 13:00–14:00 on May 11 |
| Panel inherits dashboard `Last 6 hours` and `Time shift = 1w` | Matching 6-hour window one week earlier |

Shifts in these examples assume fixed-duration semantics and a consistent timezone. When comparing *calendar days* across a daylight saving time (DST) boundary, “24 hours back” and “the same local hour yesterday” may not align identically.

```mermaid
flowchart TD
  D["Dashboard range: Last 6 hours"] --> P1["Panel A: inherits Last 6 hours"]
  D --> P2["Panel B: Relative time 15m"]
  D --> P3["Panel C: Relative time 1h + Time shift 1d"]
  P1 --> E1["Long trend: spot when degradation began"]
  P2 --> E2["Near-present state"]
  P3 --> E3["Same hour on the previous day"]
```

## 3. Relative vs. Absolute Time Ranges

### 3.1. Relative Time: A Window Sliding with Now

A **relative** range is evaluated against the current query time, e.g., `Last 5 minutes`, `Last 1 hour`, or `Last 24 hours`. As the dashboard auto-refreshes, the window **slides forward** with the clock.

For example, a panel tracking error rate over the last 15 minutes gradually drops old points and adds new ones. This suits live on-call monitoring, though opening the same dashboard at two different times returns different figures simply because wall-clock time moved.

**Strength:** always tracks present behavior. **Limitation:** hard to repeat an exact historical incident check unless you record absolute timestamps.

### 3.2. Absolute Time: Fixed From and To

An **absolute** range uses explicit start and end timestamps, such as **13:00 to 14:00 on May 12**. When revisiting a past incident or verifying metrics before/after a configuration change, pick an absolute range known to contain data.

**Crucial Grafana behavior:** panel-level **Relative time** and **Time shift** normally take effect only when **the dashboard uses a relative time range**. When the dashboard time picker switches to an **absolute range**, panel-level time overrides may **no longer apply**. This behavior should be verified against your Grafana version and data source, rather than assuming the panel is broken.

Therefore:

- To test panel overrides, start with the dashboard on `Last 6 hours` or another relative range.
- To reproduce a historical incident accurately, use an absolute range and verify actual queried timestamps; do not assume `Time shift` remains active.
- If you need a time shift **inside the query** while the dashboard uses an absolute range, consider query-language shift constructs (such as PromQL `offset`), and verify real sample timestamps.

### 3.3. Display Timezone and Timestamps

Grafana can display times in the browser timezone, a configured dashboard timezone, or UTC depending on dashboard settings and version. Meanwhile, telemetry is stored and queried by absolute instants.

If a viewer in Vietnam and a colleague in UTC open the same chart, they can see **different hour labels for the exact same timestamp**. Before comparing two screenshots or blaming a “7-hour shift,” check dashboard timezone, user timezone, query time range, and time formatting.

“Same day last week” comparisons can also be affected by DST in regions that change clocks. Where local clock accuracy matters, document the **timezone** and verify absolute start/end dates and times.

## 4. Setting Panel-Specific Relative Time

**Scenario:** the `Checkout Overview` dashboard views the last six hours for trend context. The `Current 5xx` panel needs to focus on the **last 15 minutes**.

Typical Grafana UI steps:

1. Open the dashboard and select the shared range **Last 6 hours**.
2. Click **Edit** on the target panel (ensure you have edit permissions).
3. Under **Query options** (or the equivalent panel time section for your version), locate **Relative time**.
4. Enter `15m`.
5. Run/apply the query and inspect the **panel’s effective range** and rendered chart.
6. Save the panel/dashboard; reload the dashboard to confirm the setting persisted.

Duration syntax typically uses short units such as `m` (minutes), `h` (hours), `d` (days), and `w` (weeks). `15m` represents the **last 15 minutes**. When working in a specific Grafana version, match the syntax accepted by its Relative time field.

### 4.1. What Does Relative Time Change?

If the panel uses Prometheus:

```promql
sum(rate(http_requests_total{
  service="checkout",
  environment="prod"
}[5m]))
```

When Relative time changes from `6h` to `15m`, **the PromQL stays identical**, but Grafana requests points for the **last 15 minutes** instead of 6 hours. `rate(...[5m])` still uses a five-minute rate window at each timestamp.

**Do not misread:** setting Relative time to `15m` does not mean each point represents total requests in 15 minutes; the unit remains **requests/s** because the query uses `rate()`.

### 4.2. Tuning by Operational Purpose

| Panel | Suggested lab Relative time | Reason |
| --- | --- | --- |
| Near-current error rate | `15m` | Quickly spot new regressions |
| p95 trend | `6h` | See when degradation began and how long it lasted |
| RPS / traffic | Inherit dashboard | Correlate multiple signals over the same timeframe |
| Weekly usage stats | `7d` if retention suffices | Observe broader multi-day patterns |
| Live incident logs | Short contextual window | Reduce log volume and improve relevance |

These durations are **design examples**, not universal values for every system. Scrape cadence, ingest speed, retention, SLOs, and incident characteristics dictate the right choices.

## 5. Setting Time Shift to Look into the Past

**Time shift** moves a panel’s queried window earlier relative to the range it would otherwise use. For example, setting `1w` typically supports viewing **the same time window one week ago**.

### 5.1. Panel Steps

1. Open the dashboard with a **relative time range**, such as `Last 1 hour`.
2. Select panel → **Edit**.
3. Under **Query options**, locate **Time shift**.
4. Enter `1w` to shift the window back by one week.
5. Verify the displayed timestamps/query window and returned data.
6. Update the panel title to reflect the shifted period, e.g., **“Checkout RPS — same hour last week”**, then Save.

Setting a Time shift like `1d` or `1w` **does not automatically create a second series** inside the panel. It shifts **that panel’s query window**. To compare *current* and *last week*, use two well-labeled panels or a query-level shift in a **separate query** such as PromQL `offset` (Section 6).

### 5.2. Combining Relative Time and Time Shift

Suppose the dashboard shows `Last 6 hours`, while one panel has:

```text
Relative time: 1h
Time shift:    1d
```

This panel targets **the matching one-hour window from yesterday**, rather than the last six hours. Changing Time shift to `1w` targets **the matching one-hour window from one week ago**.

| Relative time | Time shift | Intent |
| --- | --- | --- |
| `15m` | Unset | Observe near-present state |
| `1h` | `1d` | View the matching one-hour window yesterday |
| `6h` | `1w` | View the matching six-hour window last week |
| Inherit dashboard `Last 24h` | `1w` | View the matching 24-hour window last week |

**Interpretation warning:** if the dashboard switches to **absolute From/To**, panel-level time overrides may be ignored. Inspect the actual **effective time range** in Query inspector rather than assuming entered fields are active.

### 5.3. Time Shift Does Not Extend Retention

If Prometheus retains metrics for only 7 days, setting Time shift `30d` cannot conjure data from 30 days ago. The panel returns `No data` because older samples expired beyond retention. The same holds for Loki logs and Tempo traces.

**No data** can also stem from mismatched labels, a down source, sampling, permissions, or dashboard variables. Check each cause before assuming time shifting is broken.

## 6. Panel Time Shift vs. PromQL `offset`

Both mechanisms examine past windows, but they operate at different layers.

| Criterion | Panel Time shift | PromQL `offset` |
| --- | --- | --- |
| Where configured | Panel Query options | Inside each PromQL expression |
| Effect | Shifts the requested time range for the **panel** | Reads samples shifted earlier relative to each evaluation timestamp |
| Multi-query panels | Queries in the panel generally share the panel time override | Only the query with `offset` is shifted |
| Comparing current vs. past in one panel | Does not create two series by itself | Query A current + Query B `offset 1w` plot on the same evaluation axis |
| Dependency | Grafana layer; requires source/plugin range support | PromQL-specific syntax |
| When dashboard uses absolute range | Panel time overrides usually do not apply | Still applies inside valid PromQL at the chosen evaluation bounds |

### 6.1. PromQL Example for Current vs. Last Week

**Query A — current:**

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

**Query B — same evaluation bounds using samples from one week ago:**

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m] offset 1w
  )
)
```

Prometheus evaluates both expressions at **identical evaluation timestamps**, while Query B reads samples shifted one week earlier. Plotting both in one panel lets you compare **this week’s trend** against **last week’s baseline aligned by time of day/week**. Give them clear legends, such as **“Current”** and **“Last week (offset 1w)”**.

Do not read Query B’s point at 14:00 on the X-axis as **an observation generated at 14:00 today**; it comes from the corresponding window one week earlier. When exporting data to external reports, preserve the offset description so evaluation timestamps are not confused with source sample timestamps.

**Syntax note:** `offset 1w` is placed **after the range vector selector** `[5m]` in this example, e.g. `metric[5m] offset 1w`. Do not insert `offset` in arbitrary positions rejected by PromQL.

### 6.2. When to Use Two Panels vs. Two Queries

- **Two panels:** one current panel and one `Time shift = 1w` panel. Ideal when viewers must clearly see **which period each panel queries**, avoiding confusion over two timeframes sharing one axis.
- **One panel with Query A and B (`offset`):** ideal when **overlaying patterns aligned by time of day/week**, e.g., checking whether RPS at 14:00 this Tuesday differs sharply from 14:00 last Tuesday.
- **One panel mixing data sources:** only do this when outputs share compatible semantics and data types; time shift does not automatically reconcile metrics, logs, and traces into one unit.

## 7. Panel Time Range and Query Resolution

**Window length** and **data point resolution** are related but distinct.

Suppose a time series spans `6h` and Grafana requests around 720 points: the suggested sampling step is roughly 30 seconds. Switching to `24h` with a similar point target shifts the step to around 120 seconds. This is a **simplified division illustration**; actual point counts depend on the data source, query options, and backend processing.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Dashboard / panel time range** | Overall span of data to view | `Last 6h` |
| **Step / interval** | Spacing between evaluation timestamps | 30s, 1m, 2m |
| **Max data points** | Target point count hint for the panel | 720 points |
| **Min interval** | Minimum step floor applied per source/setting | 15s, 1m |
| **PromQL range selector** | Sample window used at each evaluation point | `[5m]` |
| **`$__rate_interval`** | Grafana macro suited to Prometheus `rate()` | Window derived from scrape config/resolution |

### 7.1. Why Do Charts Look “Smoother” Over Longer Ranges?

Expanding from `Last 15m` to `Last 30d` typically enlarges step/resolution; some backends may also downsample or serve coarser tiers. Short error spikes can fade, especially if panels apply **average** or smoothing aggregations.

Do not conclude “the incident disappeared” just because a 30-day graph looks flat. Zoom back into a short range with proper resolution, inspect aggregations, and verify logs/traces around the suspected timestamp.

### 7.2. `$__rate_interval` and `rate()` Windows

A Grafana query can be written as:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[$__rate_interval]
  )
)
```

`$__rate_interval` selects an appropriate `rate()` window using Grafana/Prometheus configuration rather than hard-coding `[1m]` even when scrapes are slow. Still:

- It **does not replace** the panel’s time range.
- The `rate()` window still affects sensitivity to sudden spikes.
- Macro values can change when resolution or source settings change.
- When comparing this week vs. last week, verify whether **both expressions share the same calculation window**.

On a dashboard monitoring brief symptoms, a short panel range paired with an overly long `rate()` window can dilute an error spike; a window shorter than the scrape interval can leave queries starved for samples.

## 8. Effects on Prometheus, Loki, and Tempo

### 8.1. Prometheus: Metrics Over Time

For Prometheus, time range sets the **evaluation timestamps** Grafana requests. Time shift or `offset` retrieves samples from earlier periods. `rate()`, `increase()`, and histogram quantiles must be read in light of **calculation window**, labels, and units.

For example, using the same `http_requests_total` metric:

- “RPS last 15 minutes” detects fresh anomalies.
- “RPS 6 hours” identifies when the trend shifted.
- “RPS same hour last week” checks periodicity.

A request-rate difference between two days **does not prove** a deploy caused an error; check traffic mix, calendar schedules, other changes, and data source behavior.

### 8.2. Loki: Logs by Event Timestamp

A Loki query in Explore or a Logs panel might be:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

If the dashboard shows only the last 15 minutes, timeouts from two hours ago won’t appear even though Loki still stores them. Expanding or shifting the time range surfaces logs matching the metric’s error timestamp.

To count matching logs per window:

```logql
sum(
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

The result is **matching log lines per five-minute window**, not failed HTTP requests. When shifting time, Loki retention and actual log labels determine whether data appears.

### 8.3. Tempo: Traces and Search Windows

Traces carry span timestamps. When searching Tempo, an appropriate time range **limits the search scope**; a specific trace ID can be opened directly if still retained and permitted by access controls.

A trace from 13:10 does not become a “current” trace merely because a panel uses Time shift. When jumping from a time-shifted metrics panel to Explore/Tempo, pass the **actual incident timestamp** and trace ID if known. Notably, depending on how data links are configured, links might pass the dashboard range instead of the panel’s effective override range—always **check the target page’s time range**.

### 8.4. Signal Links Must Preserve Time Context

```mermaid
flowchart LR
  A["Panel: Error rate<br/>Same hour last week"] --> B["Data link"]
  B --> C["Loki Explore<br/>Last week's time range"]
  C --> D["Tempo trace<br/>real trace_id"]
```

A proper transition preserves **service**, **environment**, **effective time range**, and correlation IDs if available. A link opening Loki on the current “Last 15m” when the source chart showed last week can return `No data`, misleading the investigator.

## 9. Lab 1: Three Panels with Different Windows

**Lab assumptions:** Grafana has a Prometheus data source and counter `http_requests_total` with labels `service`, `environment`, and `status`, plus enough historical retention to test time shifting. Metric/label names are illustrative—inspect Explore and substitute real ones from your environment.

**Goal:** build a dashboard with three panels answering three distinct questions.

| Panel | Question | Time configuration |
| --- | --- | --- |
| **A — RPS trend** | How has traffic changed over the last six hours? | Inherit dashboard `Last 6h` |
| **B — Recent 5xx** | Did errors rise in the last 15 minutes? | `Relative time = 15m` |
| **C — Yesterday’s RPS** | What was traffic in the matching 1-hour window yesterday? | `Relative time = 1h`, `Time shift = 1d` |

### Step 1 — Set the Shared Range

In the time picker, choose `Last 6 hours`. Note the active timezone. Turn auto-refresh off or keep it on per lab rules; if auto-refresh is enabled, relative windows continue sliding forward.

### Step 2 — Panel A Inheriting the Dashboard Range

Create a Time series panel with PromQL:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Set unit to requests/s and title to **Checkout RPS — 6 hours**. Leave Relative time and Time shift blank. Verify the curve plots data across the six-hour span.

### Step 3 — Panel B Viewing the Last 15 Minutes

Create a Time series panel for HTTP 5xx/s:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
```

Under Query options, set `Relative time = 15m` and leave Time shift blank. Title it **Checkout 5xx/s — 15 minutes**. If no 5xx series exists, do not automatically label it “0 errors”; verify how the metric emits data, labels, and timestamps.

### Step 4 — Panel C Viewing One Hour Yesterday

Duplicate Panel A’s RPS query into Panel C. Set `Relative time = 1h` and `Time shift = 1d`. Set the title to **Checkout RPS — same hour yesterday**.

Check the displayed timestamps / query window: it should target the matching hour yesterday while the dashboard uses a relative time range.

### Step 5 — Save and Verify

Save the dashboard, reload the page, and confirm each panel kept its Relative time/Time shift. Use **Query inspector / Panel inspect** (depending on Grafana version) to inspect request bounds and returned data. If you switch the dashboard to an **absolute** range, note how panel overrides behave; never treat differences as data bugs before checking the effective query range.

**Pass criteria:** A, B, and C have accurate titles and questions; A covers six hours, B covers 15 minutes, C covers one hour yesterday; queries/units are valid and learners can explain why the three panels can display different numbers.

## 10. Lab 2: Comparing Current vs. Last Week in One Panel

**Goal:** plot two time series on the same evaluation axis—one for current traffic and one using last week’s samples.

### Step 1 — Choose the Dashboard Time Range

Select `Last 2 hours` where both current data and data from one week ago are available. On the comparison panel, **do not enable panel-level Time shift**, since we want both datasets inside the same panel.

### Step 2 — Create Query A and Query B

Set **Query A** to current request rate PromQL:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Set **Query B** to the same formula with `offset 1w`:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m] offset 1w
  )
)
```

Set legends A = **“Current”**, B = **“Last week (shift 1w)”**. Using the same metric, filters, requests/s unit, and `rate()` window makes the comparison meaningful.

### Step 3 — Check Results

If A has data while B is empty, check Prometheus retention: last week’s data may have expired. If both curves look similar, that alone does not prove there is no incident; inspect error rate, latency, and user impact as well.

### Step 4 — Interpret the Chart Correctly

Curve B is **aligned onto current evaluation timestamps** via `offset`. Readers must check the legend or description to know B shows historical data. When exporting the chart into a report, clearly mark one curve as “last week” so both are not mistaken for measurements from the same day.

## 11. Verifying Query Ranges with Explore and Inspector

Whenever unsure which window a panel queries, verify with observations and query payloads rather than guessing from curve shapes.

### 11.1. Details to Record

| Item | Value to verify |
| --- | --- |
| Dashboard time picker | Relative or absolute; From/To |
| Timezone | Browser/UTC or dashboard timezone |
| Panel Relative time | e.g., `15m`, `1h`, or blank |
| Panel Time shift | e.g., `1d`, `1w`, or blank |
| Data source and query | PromQL/LogQL/TraceQL or compatible |
| Query interval / step | Evaluation resolution |
| Query range selector | `rate()`, `count_over_time()` window if present |
| Effective query start and end | Timestamps sent to the data source |
| Retention | Is historical data still retained? |

### 11.2. Verification Workflow

1. Open the panel with overrides and record Relative time / Time shift.
2. Open **Panel inspect / Query inspector** (if supported) to inspect the query/request, timestamps, and status.
3. Open **Explore** with the same data source, select an **absolute range matching the panel’s effective timeframe**, and run the exact query to compare.
4. If results differ, compare **step**, **interval**, aggregations, variables, labels, **instant/range** mode, and transformations/field options.
5. Check historical retention; a query returning `No data` for last week does not prove Time shift failed.

**Do not assume Explore automatically carries every panel time override** when opened via a link or navigation button. Always verify From/To in Explore before comparing.

## 12. Common Pitfalls and How to Handle Them

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Set `Relative time = 15m` but panel still shows 6h | Dashboard uses absolute From/To; changes unsaved; Grafana/plugin behavior | Switch dashboard to relative range, check Query options and inspect |
| Set `Time shift = 1w` but chart is blank | Data too old, expired retention, no matching samples | Query that exact last-week range in Explore |
| Yesterday’s chart looks identical to today | Shift not active, or traffic pattern changed very little | Verify actual query timestamps instead of eyeballing curves |
| Today vs. last week comparison is off by one hour | DST, timezone, or fixed duration vs. local calendar schedule | Record absolute timestamps and timezone; decide comparison semantics |
| Graph looks overly “smooth” over one week | Large step, downsampled data, or long calculation window | Narrow time range; check interval/step and query |
| Panel RPS drops strangely after changing range | Different `rate()` window, missing samples, scrape gaps | Check `[5m]` or `$__rate_interval` and sample quality |
| Time series misses a short spike | Low resolution, smoothing aggregation | Zoom into a short range, inspect logs and units |
| Time-shifted panel opens Loki Explore showing current logs | Data link passes dashboard range or drops effective shift | Inspect link definition and target time range |
| PromQL offset returns numbers but gets misread | Reading evaluation timestamp as last week’s event time | Clearly label “offset 1w” in legend/description |
| Yesterday same hour had low traffic, today has high | Real traffic shift or business schedule difference | Compare matching business days, deploys, SLOs, and other signals |
| Viewers think two panels share the same time range | Panel titles omit override info | State “15m,” “yesterday,” “last week” in titles |
| Saved dashboard loses overrides after redeployment | Provisioning / JSON file was not updated | Update the managed config source and verify after sync |

## 13. Designing Readable Multi-Timeframe Dashboards

When panels on one dashboard use time overrides, viewers can easily get confused about why a panel disagrees with the global time picker. Design practices:

- **Put the timeframe in the title:** “HTTP 5xx — 15m”, “Checkout p95 — 6h”, “RPS — same hour last week”.
- **Avoid gratuitous overrides:** if two metrics must be correlated side by side, keep them on the same range by default; override only with clear purpose.
- **Separate comparison from investigation:** a last-week panel spots anomalies; investigating a real incident requires opening logs/traces at the actual occurrence timestamp.
- **Keep units consistent:** request rate remains requests/s across different time ranges; error ratios require aligned numerators, denominators, and windows.
- **Preserve context across links:** pass the right service, environment, and **effective timestamps** so Explore does not open in an unrelated timeframe.
- **Test with dashboard consumers:** can an on-call operator tell at a glance whether two panels depict the same moment or two different periods?
- **Account for permissions and provisioning:** viewers must have access to telemetry in the shifted window; for file-provisioned dashboards, UI edits may be overwritten on sync.

Time shift **is not alerting**. A dashboard comparing “same hour last week” does not mean alert rules compare against last week; alerting has its own queries, thresholds, and evaluation windows that must be configured and verified independently.

## 14. Quick Check Exercises

**Scenario A.** Dashboard is on `Last 24 hours`. A panel has `Relative time = 15m` and blank `Time shift`. What does the panel intend to show?

**Suggested answer:** the last 15 minutes near now, provided the dashboard range is relative and the override applies. It is not the “first 15 minutes” of the 24 hours.

**Scenario B.** Dashboard is on `Last 6 hours`. A panel has `Relative time = 1h` and `Time shift = 1w`. What does the panel intend to show?

**Suggested answer:** the matching one-hour window one week ago, not the last hour near now. Verify timestamps sent to the data source and retention.

**Scenario C.** A learner wants to plot today’s RPS and last week’s RPS in **one panel** along the current time axis. Which approach should they choose?

**Suggested answer:** write two PromQL queries with identical filters where last week’s query uses `offset 1w`, and set clear legends. Panel-level Time shift alone does not produce two series (current vs. past).

**Scenario D.** The dashboard uses absolute From/To, and a learner edits Time shift with no visible change. Is Prometheus broken?

**Suggested answer:** insufficient evidence. Panel time overrides generally do not apply when the dashboard uses an absolute range. Check Query inspector first and test with a relative time picker.

**Scenario E.** A panel views `Last 7d` with `rate(...[5m])`; a learner says “because the chart spans seven days, rate is averaged over seven days.” True or false?

**Suggested answer:** false. `Last 7d` selects the span of evaluation timestamps; `[5m]` is the rate calculation window at each point. Step/resolution is yet another parameter.

## 15. Pre-Save Dashboard Checklist

1. Is the dashboard using a **relative** or **absolute** time range? Do viewers understand panel override limits?
2. Does each panel’s Relative time match its question (e.g., immediate detection vs. trend)?
3. Is Time shift clearly noted in the panel title/description, and is historical retention sufficient?
4. Have you avoided confusing panel Time shift with PromQL `offset` or `[5m]` rate windows?
5. Do compared queries align on labels, environment, service, units, and metric types?
6. When the range changes, do step, max data points, and `$__rate_interval` alter metric semantics unexpectedly?
7. When jumping to Loki/Tempo, does the time range preserve the **shifted timeframe**?
8. Could timezone or DST distort local-hour comparisons?
9. Has `No data` been distinguished from zero, down sources, and expired retention?
10. Has the dashboard been saved/reloaded or updated in provisioning, and verified via Explore/inspector?

## 16. Summary

**Relative time** lets an individual panel view a different near-present window from the dashboard; **Time shift** shifts a panel’s window to a past period; and **PromQL `offset`** shifts individual queries so two periods can be compared along the same evaluation axis.

Using these controls effectively requires separating **time range**, **calculation window**, **resolution**, and **timezone**. When dashboards connect Prometheus, Loki, and Tempo, carrying the exact effective timestamp from metric panels to logs and traces matters just as much as plotting the right curve. A trustworthy dashboard always tells operators **which timeframe they are viewing, whether data suffices for a conclusion, and which timestamp to investigate next**.
