# Using `$__interval`, `$__range`, and Time Variables in Context

When viewing a Grafana dashboard over 15 minutes, 6 hours, or 7 days, users expect the same panel to keep answering the right operational question. Yet **the selected time window**, **the resolution at which data is queried**, and **the window length used by a query function** are three distinct concepts. Mixing them up causes charts to vanish on zoom, error ratios to get over-smoothed, or Stat panels labeled “period total” to display only the latest slice.

This lesson belongs to the **Time and Resolution** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Within the module, Grafana queries and visualizes metrics, logs, and traces across Prometheus, Loki, Tempo, or compatible sources; learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to investigate incidents. The core focus here is applying time variables such as `$__interval`, `$__range`, `$__from`, `$__to`, and `$__rate_interval` in their proper contexts.

After this lesson, you can:

- Distinguish time range, query step/resolution, scrape interval, `rate` or `count_over_time` window width, and collection lag.
- Explain how Grafana interpolates `$__interval`, `$__range`, and related variables, and know when **not** to use them.
- Write PromQL for request/s trends, error ratios, and total requests over the selected range; avoid confusing `$__interval` with `$__rate_interval`.
- Choose appropriate LogQL window lengths for counting logs without mistaking an empty point for a healthy system.
- Verify results when zooming, resizing panels, changing the time picker, using panel time overrides, or pivoting into Explore.
- Diagnose sample-starved queries, missing results upon zoom, unit mismatches, and mismatched aggregation windows.

## 1. Four Commonly Conflated Time Concepts

Suppose a panel named **Checkout request rate** covers 10:00 to 11:00:

| Concept | Question answered | Example | What determines it? |
| --- | --- | --- | --- |
| **Time range** | From when to when are we viewing data? | 10:00–11:00, 1 hour long | Dashboard time picker, URL, or panel override |
| **Query step / resolution** | How far apart are evaluated data points returned? | Every 15 seconds or 1 minute | Backend range query step, panel/data source settings |
| **Scrape / ingest cadence** | How often does telemetry emit or collect samples? | Prometheus scrapes every 15 seconds | Instrumentation, collector, scrape config |
| **Calculation window** | How much historical data feeds each computed value? | `rate(requests[1m])` | Query operator/function, e.g. `[1m]` |

These spans interact but never replace one another. Returning a point every 30 seconds **does not mean** Prometheus scrapes only every 30 seconds, nor does it mean `rate` inspects strictly 30 seconds of history.

```mermaid
flowchart TB
    T["Time picker: 10:00 - 11:00 (1 hour)"]
    T --> I["Grafana computes interval / suggests step"]
    T --> R["Dashboard query uses $__range = 1h"]
    I --> Q["Prometheus range query: evaluates at step points"]
    S["Scrape: raw samples every 15s"] --> Q
    W["rate window: [$__rate_interval] or [5m]"] --> Q
    Q --> P["Panel plots results over time"]
```

Switching the dashboard from 1 hour to 24 hours changes the time range. Grafana also generally proposes a larger interval so plotted points remain manageable. Prometheus’s scrape interval **does not change because of this**. The `rate` window only changes if bound to a dynamic variable such as `$__rate_interval`.

## 2. Map of Common Built-In Time Variables

Grafana provides **built-in variables** interpolated when building queries or links. They are not metric labels, OS environment variables, or native PromQL tokens.

| Variable | Meaning | Example when viewing 1 hour | When to use |
| --- | --- | --- | --- |
| `$__interval` | Interval Grafana computes to bound resolution by range, panel width, and config | Seconds to minutes | Dynamic bucket/window, plugin-dependent step |
| `$__interval_ms` | Same interval expressed in **milliseconds** | If interval = 30s, then 30000 | Queries/APIs requiring ms units |
| `$__range` | Duration of the entire selected range | `1h` | Computing totals/summaries over the whole chosen window |
| `$__range_s` | Duration of the entire range in **seconds** | `3600` | Divisions or math needing seconds |
| `$__range_ms` | Duration of the entire range in **milliseconds** | `3600000` | Queries/APIs needing ms |
| `$__from` and `$__to` | Start and end boundaries of the time range | Epoch **milliseconds** in default numeric format | Links or queries needing absolute time bounds |
| `$__rate_interval` | Window tailored for Prometheus `rate`/`increase` | Depends on interval and scrape interval | Range selector for Prometheus counters |

These examples are illustrative; **there is no single fixed `$__interval` for every 1-hour dashboard**. Availability and interpolation rules depend on data source type, query editor, and Grafana version. Check the interpolated query in Query Inspector rather than assuming all backends accept identical syntax.

### Similar-Looking Tokens with Different Roles

| Token | Nature | Note |
| --- | --- | --- |
| `$__interval` | Grafana built-in variable | Usually changes as time range or panel width changes |
| `$interval` or `$window` | User-defined dashboard variable, if created | Has a value only when configured; not automatically built-in |
| `[5m]` in PromQL | Prometheus range selector | Fixed 5-minute calculation window at each evaluation timestamp |
| `step=30s` in range query API | Evaluation step spacing over time | Neither scrape interval nor `rate` window length |
| `$__timeFilter(...)` | Macro specific to certain SQL data sources | Not equivalent to `$__range`; syntax varies by plugin |

A query using `$__interval` runs in Grafana because Grafana expands the variable before calling the backend. Pasting that raw query into a standalone Prometheus UI fails because PromQL has no knowledge of Grafana variables.

## 3. How Grafana Calculates `$__interval`

Conceptually, the interval is estimated as:

```text
interval  ≈  (to - from) / resolution
resolution  ≈  target number of displayed points
```

`resolution` generally corresponds to panel width and **Max data points**; Grafana rounds intervals to clean steps and respects configured floors such as **Min interval**. This formula is a mental model; exact algorithms and rounding vary by data source, query options, and version.

Suppose a panel fits roughly 600 points:

| Time range | Raw division | Possible rounded interval |
| --- | --- | --- |
| 15 minutes = 900 s | 900 / 600 = 1.5 s | A few seconds |
| 1 hour = 3,600 s | 3,600 / 600 = 6 s | Around 5–10 seconds |
| 24 hours = 86,400 s | 86,400 / 600 = 144 s | A couple minutes |
| 7 days = 604,800 s | 604,800 / 600 = 1,008 s | Ten+ minutes |

These are **illustrative estimates**, not values Grafana guarantees across setups. Setting Min interval to 30 seconds, for example, prevents the panel from requesting intervals smaller than that floor wherever the option applies.

**What `$__interval` does NOT mean:**

- It does not mean Grafana collected one raw measurement per interval.
- It does not mean Prometheus changed its scrape schedule when you zoomed.
- It is not guaranteed to hold enough samples for `rate` or `increase`.
- It is not the duration of the entire dashboard range.
- It does not prove the query executed with millisecond precision.

### Max Data Points, Min Interval, and Min Step

In **Query options**, Grafana may expose Max data points and Min interval depending on query type/data source. Prometheus integration also uses **Min step / scrape interval** in its own context. Never lump all of these together as “data fetch speed.”

- **Max data points** guides target point count per result, shaping requested resolution.
- **Min interval** sets a lower bound on intervals for queries that apply it, preventing excessive empty buckets or overly dense backend calls.
- **Min step / scrape interval** in Prometheus integration ties to source sampling cadence and can influence `$__rate_interval`.
- **Actual scrape interval** is configured on Prometheus itself and cannot be changed by resizing a panel.

Dashboard tuning alone rarely solves metrics scraped too sparsely. When `rate` lacks samples, inspect scrape/target configuration and window choices before adjusting Max data points.

## 4. Using `$__range` for the Whole Selected Window

`$__range` represents the **full duration of the active time range**, such as `15m`, `1h`, or `7d`. Use it when asking **“Over the entire displayed window, how many events occurred?”** rather than plotting point-by-point progression.

Suppose Prometheus has an illustrative counter `http_requests_total` with labels `service`, `environment`, and `status`. Metric and label names are lab assumptions, not Grafana built-ins.

To view **estimated request growth across the entire selected range**:

```promql
sum(
  increase(
    http_requests_total{
      service="checkout",
      environment="lab"
    }[$__range]
  )
)
```

Set the query type to **Instant** in a Stat panel when you want a single value evaluated at the end of the range. When the dashboard selects 1 hour, this evaluates like `increase(...[1h])` at the end bound. Switching to 24 hours automatically scales the window to 24 hours. Because `increase` extrapolates across sample boundaries, counter results are not always exact integers.

If you run the same expression as a **Range** query, every point on the chart computes a lookback window **as long as the entire dashboard range**. It does **not** render a “cumulative running total starting from the left edge of the dashboard” as many assume. Always state clearly whether a query runs in Instant or Range mode.

### Period Total Errors and Whole-Range Error Ratio

Estimated total HTTP 5xx in the selected range:

```promql
sum(
  increase(
    http_requests_total{
      service="checkout",
      environment="lab",
      status=~"5.."
    }[$__range]
  )
)
```

**Whole-range** error ratio:

```promql
sum(
  increase(
    http_requests_total{
      service="checkout",
      environment="lab",
      status=~"5.."
    }[$__range]
  )
)
/
sum(
  increase(
    http_requests_total{
      service="checkout",
      environment="lab"
    }[$__range]
  )
)
```

This is a **traffic-weighted** ratio computed from numerator and denominator over the same window. It can differ from **averaging per-minute error ratios** when traffic varies sharply minute to minute.

**Edge case:** if total requests equal 0 or samples are missing, the ratio can be undefined or empty. Never turn empty results into `0%` without an explicit SLI policy.

### What Are `$__range_s` and `$__range_ms` For?

`$__range_s` is range duration in **seconds**, and `$__range_ms` is duration in **milliseconds**. For a 1-hour range, they expand to `3600` and `3600000`, respectively.

Given a reliable total count over the whole range, dividing by `$__range_s` yields average rate per second. Never feed raw seconds into a syntax expecting a duration like `5m`, or feed milliseconds where seconds are expected.

| Context | Expected type | Variable to use |
| --- | --- | --- |
| PromQL range selector `[...]` | Duration, e.g. `1h` | `$__range` |
| Arithmetic division by seconds | Number, e.g. `3600` | `$__range_s` |
| API requiring milliseconds | Number, e.g. `3600000` | `$__range_ms` |

Whole-range variables should not replace short windows in a trend chart meant to catch minute-level error spikes. The wider you zoom out, the more `rate(metric[$__range])` smooths over the entire period and hides brief anomalies.

## 5. `$__rate_interval`: Dedicated Window for Prometheus `rate` and `increase`

In Prometheus, functions like `rate()` and `increase()` need enough **counter samples** inside the window. Using `$__interval` directly as the range selector frequently fails when zooming in makes the interval shorter than the scrape interval.

Suppose Prometheus scrapes every **15 seconds**, while zooming makes Grafana compute `$__interval = 5s`:

```promql
rate(http_requests_total{service="checkout"}[$__interval])
```

After interpolation, this conceptually becomes `rate(...[5s])`. A 5-second window cannot reliably contain two samples, leaving gaps or blank charts that do not mean zero requests.

For the Prometheus data source, Grafana provides `$__rate_interval` to pick a safer window. By standard convention, it uses the larger of:

```text
4 x scrape_interval
interval + scrape_interval
```

The exact value depends on the scrape interval Grafana **knows from data source config / Min step**, rather than auto-detecting per-series actual scrape intervals. A wrong scrape interval config can still cause `$__rate_interval` to misbehave.

With a 15-second scrape interval, the 4× floor is roughly 60 seconds. If `$__interval = 5s`, `$__rate_interval` typically evaluates near 60 seconds; if `$__interval = 2m`, it widens to around 2m15s. Treat this as an illustrative calculation rather than a fixed guarantee across all versions/configs.

### Recommended Query for Request/s Trends

```promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
```

In Grafana, this requires dashboard variables `service` and `environment`; regex matching `=~` supports multi-value / All selections formatted with `:regex`. The unit is **requests/second**, not total requests per bucket.

To plot HTTP 5xx ratio over time, use the same window in both numerator and denominator:

```promql
sum(
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum(
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
```

Set the panel unit to **Percent (0.0–1.0)** when the query outputs ratios like `0.05` for 5%. To isolate spikes in a single region, add the `region` filter consistently to **both** numerator and denominator; filtering only one side breaks the ratio.

### Separating Three Window Types with One Question Each

| Question | Suggested query | Interpretation |
| --- | --- | --- |
| How is request rate changing over time? | `rate(counter[$__rate_interval])`, Range | Each point uses a window sized safely above scrape cadence |
| How many total requests occurred across the **entire selected range**? | `increase(counter[$__range])`, Instant | Single estimate spanning the whole chosen range |
| What was the average rate over the last 5 minutes? | `rate(counter[5m])`, Instant | Fixed 5-minute window independent of zoom |

`$__rate_interval` is built specifically for Prometheus queries supporting it; do not assume you can drop it into every other data source’s query language.

## 6. `$__interval` in LogQL: Dynamic Buckets and Log-Counting Windows

In Loki, LogQL can count matching logs within a **time window**. Using `$__interval` lets log-count graphs adapt granularity to the dashboard time range:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="lab"} |= "timeout" [$__interval]
  )
)
```

This returns **matching log lines in the lookback window at each evaluation point**, not total logs across the whole dashboard range. Adjacent evaluation windows overlap whenever step is smaller than window length; never sum those points together as a period total or you will double-count.

### When Dynamic Interval Becomes Too Short

If error logs are sparse and `$__interval` shrinks to a few seconds, most windows contain zero entries. Charts look sparse or empty even when errors occurred within 15 minutes. Conversely, overly wide windows blur spike onset times.

You can fix `[5m]` if you want consistent 5-minute error rates across every zoom level:

```logql
sum(
  rate(
    {service_name="checkout", environment="lab"} |= "timeout" [5m]
  )
)
```

LogQL `rate` over a log range returns **matching log lines per second** within the window; it is not Prometheus counter `rate`. To count **total matching logs across the entire selected range** using a backend-supported Instant metric query:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="lab"} |= "timeout" [$__range]
  )
)
```

Empty results can mean no matching streams/entries in the window, or wrong selectors, ingest lag, retention, or permissions. Never equate “no logs containing timeout” with “no request timeouts” unless application and logging pipelines guarantee emission.

### Which Window Suits Which Log Question?

| Goal | Reasonable window to try | Caveat |
| --- | --- | --- |
| See log volume shape across a full day | `[$__interval]` if range is meaningful | Depends on panel width; verify it is not too short |
| Compare 5-minute timeout frequency | `[5m]` | Consistent window across zoom levels |
| Count total error logs over selected range | `[$__range]` with Instant | Avoid summing overlapping Range points |
| Inspect specific events and request traces | Log stream query + time picker | Do not force raw log lines into metrics unnecessarily |

Label names `service_name` and `environment` are illustrative; use your Loki deployment’s real labels.

## 7. `$__from`, `$__to`, and Data-Source-Specific Time Variables

`$__from` and `$__to` represent the **two absolute endpoints** of the time range. By default, Grafana generally expands them to **Unix epoch milliseconds**. Formatting syntax such as `${__from:date:iso}` can render ISO strings or seconds, though exact formatters must be checked against your Grafana version and query type.

### Duration vs. Absolute Timestamps

| Question | Needed value | Use |
| --- | --- | --- |
| “How long a span are we viewing?” | Duration | `$__range` |
| “From which instant to which instant?” | Two timestamps | `$__from`, `$__to`, or plugin time macros |
| “How wide is each bucket?” | Interval / step | `$__interval` |
| “How far back does each rate point look?” | Sample-sufficient range selector | `$__rate_interval` or fixed window |

For SQL data sources, Grafana normally provides **plugin-specific macros** like `$__timeFilter(column)` or time-grouping macros. These generate properly typed SQL conditions for the backend, unlike splicing raw milliseconds blindly. Macro syntax and support vary across PostgreSQL, MySQL, Microsoft SQL Server, and other plugins; **never paste raw `$__from` into SQL without verifying units, column timestamp types, and supported macros**.

For Prometheus and Loki, Grafana passes start/end timestamps and step in the query request context. You rarely need to embed `$__from` and `$__to` inside PromQL/LogQL text just to filter the time range; the time picker already handles that.

For Tempo, trace search spans and waterfall rendering are governed by UI/query requests. Do not assume all TraceQL constructs accept `$__interval` or `$__range` like PromQL; verify search syntax, trace lookup, and version/backend limits.

### Units and Timezones

Unix **milliseconds** differ from Unix **seconds** by a factor of 1,000. For example, `1700000000000` ms corresponds to `1700000000` s. Passing ms to an API expecting s points filters into the distant future or yields empty results.

The dashboard time picker can render local time or UTC. **Display timezone never alters absolute instants**: always record timezone-aware timestamps when correlating deployments, logs, and traces. If dashboards show local time while raw logs show UTC, a timezone offset can easily be misread as collection lag.

## 8. Which Outputs Should Change When Zooming or Resizing Panels?

A good dashboard adapts to zoom, yet you must know **what is supposed to change**.

Given a lab request counter over the same baseline period:

| Action | `$__range` | `$__interval` | `$__rate_interval` | Watch out for |
| --- | --- | --- | --- | --- |
| Switch 1h to 24h | Grows from 1h to 24h | Usually grows | Usually can grow | Very short peaks get smoothed out |
| Zoom 24h down to 15m | Shrinks | Usually shrinks | Floored by configured scrape cadence | `rate` must still hold enough samples |
| Drag panel wider only | Unchanged if time picker stays fixed | May shrink | May shrink with interval | More points, not more raw samples |
| Lower Max data points | Unchanged | Usually grows | May grow | Curve plots fewer points |
| Set large Min interval | Unchanged | Floored per setting | May be affected | Does not solve scrape issues |
| Switch Range to Instant | Not necessarily changed | No longer steps across points | Window still needs enough samples | Evaluates only at the evaluation instant |

If a panel plots ratios via `rate(counter[$__rate_interval])`, zooming adjusts **curve smoothness and smoothing width**, while still answering request rate over time. If a Stat panel uses Instant `increase(counter[$__range])`, switching 1h to 24h **changes the total’s time span**—by design.

### Panel Time Overrides and Time Shift

Grafana allows individual panels to use **Relative time** or **Time shift** depending on version and mode. Such panels query a different window from the global time picker, so interpolated time variables inside their query context can differ from neighboring panels.

A subtle trap is that **dashboard variable queries** may evaluate against the global dashboard time context rather than a panel-specific override. Never assume variable dropdowns and overridden panels share the exact same time bounds. Verify in **Query Inspector** and drilldown URLs.

When placing a “last week” panel next to “this week,” document time shift, timezone, units, query window, and alignment clearly. Never see two curves aligned on the X-axis and assume they belong to the same wall-clock instant.

## 9. Time Range, Resolution, and Incident Investigation Flow

Illustrative scenario: between 10:17 and 10:21, service `checkout` suffers elevated HTTP 5xx errors. An on-call engineer starts on a 24-hour dashboard, spots a small bump, and zooms into 30 minutes to inspect logs and traces.

### Layer 1 — Full-Day Overview

Time picker is `Last 24 hours`. Grafana computes `$__interval` at several minutes depending on panel width. When request/s queries use `$__rate_interval`, the rate window also grows. A 4-minute error burst gets **smoothed**, appearing lower than when zoomed to 30 minutes.

Do not conclude the data contradicts itself just because zooming raises the peak; compare **calculation windows and step**, not curve heights alone.

### Layer 2 — Zoom Around the Peak

Set the time picker to 10:00–10:45 and verify:

- Request/s, error ratio, and latency over the **exact same absolute range**.
- `rate` window holds enough samples relative to scrape interval.
- Deploy/alert annotations align in timezone and timestamp.
- Query labels `service`, `environment`, and `region` stay unchanged while zooming.

At this stage, `rate(...[$__rate_interval])` with accurate scrape config works well for error rate charts, or an intentional fixed window when strict cross-period comparability is required.

### Layer 3 — Inspect Logs and Traces

Open Loki Explore over a tight range around 10:17–10:21 to read error lines. Log stream queries rely on time picker and labels; if building a log metric trend, pick a meaningful window such as `[1m]` or `[5m]`.

If logs carry trace IDs, open traces in Tempo. Traces may arrive late or be sampled out; **not seeing a trace at that timestamp** does not prove no error happened. Keep service/environment/time range aligned and account for ingestion lag differences across sources.

### Layer 4 — Quantify Total Impact

Return to the dashboard, set the incident bounds 10:17–10:21, and run an Instant `increase(...[$__range])` query to estimate **failed requests during the incident**. Compare with total requests over the same range to get the overall incident error ratio.

This answers **“how many requests were impacted during the outage?”**, whereas Range `rate` answers **“when did the error rate shift?”** Both matter and neither replaces the other.

## 10. Common Configuration Mistakes

| Symptom | Likely cause | How to check and fix |
| --- | --- | --- |
| `rate` vanishes when zooming in | `[$__interval]` shorter than sample spacing | Use `$__rate_interval` for Prometheus; verify scrape cadence |
| Error peak shrinks over long time ranges | Wider interval/step/window smooths spike | Compare interpolated queries and windows at the same instant |
| Total-requests Stat shifts unexpectedly | Used `increase(...[$__range])` as Range or wrong reducer | Use Instant for whole-range total; check numerator/denominator |
| Error ratio goes blank in zero-traffic hours | Denominator 0 or absent series | Separate 0/0 from telemetry loss; show traffic alongside |
| LogQL overcounts when summing chart points | Overlapping `count_over_time` windows | Use Instant `[$__range]` for period totals |
| SQL query returns nothing | Confused `$__from` ms vs. Unix seconds or timezone | Use plugin-native time filter macros; inspect generated SQL |
| Two “simultaneous” panels are out of sync | Panel time override, time shift, step, or ingest lag | Check Query Inspector and actual timestamps |
| Grafana shows No data when “All” is selected | Broken variable interpolation or regex matcher | Inspect expanded variables and actual labels |
| Query works in Grafana but fails in Prometheus UI | Pasted raw `$__rate_interval` or `$__range` | Replace with concrete durations when testing outside Grafana |
| Wider panel looks different from narrow panel | `$__interval` changed with resolution | Fix calculation window when strict comparison is needed |
| 7-day range loads very slowly | Too many points, high cardinality, wide log scans | Filter labels, tune step/window, drill down carefully |

### Quick Pre-Edit Sanity Check

Before editing a query, ask four questions:

1. **What is the true query range?** Absolute From/To and timezone?
2. **What should each point represent?** Per-second rate, bucket count, or whole-period total?
3. **What is the source’s real sample cadence?** Scrape interval, ingest lag, sampling, retention?
4. **How did Grafana expand its variables?** Interval, rate interval, query step, dashboard variables, and panel time overrides?

Once all four are answered, decide cleanly among `$__interval`, `$__range`, `$__rate_interval`, or a fixed window.

## 11. Verifiable Practice on Grafana

### Preparation

Use a Grafana lab instance with Prometheus and an active request counter such as `http_requests_total`. If Loki/Tempo are available, practice logs and traces as well; otherwise treat those steps conceptually and explicitly note they were not executed live. Never alter scrape intervals or induce production outages.

### Part A — Observing Time Variables

1. Create a Time series panel querying a populated lab metric.
2. Record current time range, Max data points, Min interval, and configured scrape cadence.
3. Test 15m, 1h, and 24h in the time picker; inspect **Query Inspector** / query info to record interpolated `$__interval` and step each time.
4. Keep the time picker fixed while resizing the panel or changing Max data points; record whether interval changes.
5. Note why an interval smaller than scrape cadence does not generate extra source measurements.

### Part B — Comparing `$__interval` and `$__rate_interval`

6. Write two test PromQL queries on the **same counter**: one with `rate(metric[$__interval])`, one with `rate(metric[$__rate_interval])`. Run strictly in the lab and document the real metric name.
7. Zoom tightly around recent data. Compare where the first query turns empty/sparse against scrape cadence; do not treat empty as 0.
8. Record scrape interval, expanded `$__interval`, and expanded `$__rate_interval`; explain why the second window is safer for `rate`.
9. If both look identical, explain the conditions under which both already have enough samples rather than forcing artificial failures.

### Part C — Comparing Trends and Whole-Range Totals

10. Create a Range panel plotting `rate(http_requests_total[$__rate_interval])` over time.
11. Create a Stat panel using Instant `increase(http_requests_total[$__range])` with an appropriate single-value reduction.
12. Switch the time range from 1 hour to 6 hours: document how the Stat value and Time series shape change.
13. Label panels explicitly: “requests/s over time” vs. “estimated requests in selected range”—never name both **Requests**.
14. If samples are missing, record No data and likely causes; never coerce zeros just to draw a chart.

### Part D — Logs, Time Macros, and Drilldowns

15. In Loki, run `count_over_time(log-selector[$__interval])` then `[5m]`; explain how dynamic vs. fixed counting windows behave.
16. With the same time range, test Instant `count_over_time(log-selector[$__range])` for total matching logs in the period, if supported by your backend/plugin.
17. When pivoting from a metric panel to logs/traces, verify the link preserves time range and `environment`/`service` labels; compare timestamps and timezones.
18. If an SQL data source is present, identify its plugin time-filter macro, test a valid lab filter, and document the column’s timestamp type.

### Results Worksheet Template

| Time range | Panel width / Max data points | `$__interval` | `$__rate_interval` | Scrape interval | Notes |
| --- | --- | --- | --- | --- | --- |
| 15 minutes | … | … | … | … | Enough samples for `rate`? |
| 1 hour | … | … | … | … | Were error spikes smoothed? |
| 24 hours | … | … | … | … | Point count and load speed? |

**Pass criteria:** learners explain how time range, step, scrape, and calculation window differ; apply `$__rate_interval` for Prometheus rates, `$__range` for selected-window totals, and `$__interval` when dynamic resolution is truly desired. They can inspect interpolated queries and recognize zoom- or resize-induced shifts.

## 12. Self-Check Questions

**1. Does `$__interval = 10s` mean Prometheus collects metrics every 10 seconds?**  
No. It is computed by Grafana for display/query context. Collection cadence comes from scrape config.

**2. Should `rate(counter[$__interval])` be used on every Prometheus dashboard?**  
No. When interval drops below scrape cadence, `rate` can starve for samples. `$__rate_interval` is built to choose a safer window when scrape interval is configured accurately.

**3. Do `$__range` and `$__interval` both change when a panel is widened?**  
Usually no. If the time picker stays fixed, `$__range` stays unchanged, while `$__interval` may shrink as the panel widens.

**4. Does `increase(counter[$__range])` in a Time series plot a cumulative running total from the left edge to each point?**  
No. At each point it looks back across a window equal to the entire selected range. To get a period total at the end bound, use Instant mode with appropriate aggregation.

**5. When should `$__range_s` be used instead of `$__range`?**  
When a query/API or calculation needs **numeric seconds** rather than a duration string like `1h`. Keep seconds vs. milliseconds straight.

**6. Why verify the time picker when jumping from a metric panel to logs?**  
To inspect events at the exact same instant. If a link drops the range or alters timezone/filters, missing logs may simply reflect wrong filtering.

**7. A 24-hour graph looks flatter than a 30-minute graph—is the data wrong?**  
Not necessarily. Step, interval, and calculation windows smooth curves. Inspect expanded queries, source samples, and identical timestamps before concluding.

## Key Takeaways

**`$__range` states “how long a span we are viewing”; `$__interval` states “what resolution bucket to request”; `$__rate_interval` picks a sample-safe Prometheus rate window; `$__from`/`$__to` mark absolute endpoints.** Each serves a distinct purpose. When designing a Grafana dashboard, clarify the operational question first—trend over time, period total, event frequency, or trace at a specific timestamp—then verify interpolated queries, source cadence, units, time ranges, and missing data so zooming and drilldowns support incident triage instead of distorting measurements.
