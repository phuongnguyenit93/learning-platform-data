# Choosing Relative or Absolute Time Ranges in Grafana

## 1. Why Does Time Selection Determine How a Dashboard Is Read?

A Grafana dashboard can run the same query and yield very different results when an operator selects **the last 15 minutes**, **the last 24 hours**, or **a fixed hour window on the day of an incident**. That is not necessarily because the backend changed: the **time range** determines which data is retrieved, which timestamps are evaluated, and what conclusions a viewer can draw.

In the **Time and Resolution** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module, the goal is to choose the right **relative time range** and **absolute time range** before analyzing metrics from Prometheus, logs from Loki, traces from Tempo, or compatible data sources. This skill continues to apply across Explore, panels, variables, transformations, data links, and incident investigation dashboards.

After this lesson, learners can:

1. Distinguish between a time range that **shifts with “now”** and a time range **fixed by two timestamps**.
2. Choose a rolling window or calendar day/week/month boundaries suited to the operational question.
3. Read and enter timestamps in the right timezone; explain why UTC values and on-screen local times can differ.
4. Apply a shared time range to panels and Explore; distinguish dashboard time from `rate()` calculation windows and resolution.
5. Preserve time context when linking metrics → logs → traces, sharing evidence, and reproducing incidents.

> **Principle:** For monitoring “right now,” prefer a **relative** range. For reviewing, correlating, and reporting **a past incident**, prefer an **absolute** range with explicit date, time, and timezone. In both cases, note the calculation window and data freshness before drawing conclusions.

## 2. Two Types of Time Ranges and the Effect of Refresh

### 2.1. Relative Time Range

A relative range uses expressions anchored to **query time** (typically `now`). For example:

- `From: now-15m; To: now` — the last 15 minutes.
- `From: now-1h; To: now` — the last 1 hour.
- `From: now-24h; To: now` — the last 24 hours.

If the initial load occurs at **10:00**, `now-1h → now` corresponds to **09:00–10:00**. When Grafana refreshes at **10:05**, the same selection is evaluated as **09:05–10:05**. The query range **shifts** even though the user did not change the preset.

Relative ranges are well suited for on-call dashboards, post-deployment checks, or tracking near-real-time metrics. When auto-refresh is enabled, Grafana keeps updating data inside the moving window. A relative range does not guarantee that samples near `now` are already available: collection, ingestion, or pipeline latency can still leave a gap at the trailing edge of the chart.

### 2.2. Absolute Time Range

An absolute range specifies **two concrete timestamps**: `From` and `To` with explicit date and time. For example, viewing an incident on December 8, 2026 in Vietnam time (UTC+07:00):

```text
From: 2026-12-08 09:50:00  (Asia/Ho_Chi_Minh, UTC+07:00)
To:   2026-12-08 10:20:00  (Asia/Ho_Chi_Minh, UTC+07:00)

UTC equivalent:
From: 2026-12-08T02:50:00Z
To:   2026-12-08T03:20:00Z
```

When the viewer returns to the dashboard an hour later, this range is still **09:50–10:20 on 2026-12-08**. Clicking refresh may re-run the query over the **same two bounds** and pick up backfilled or late-arriving data, but it **does not shift the window to the current time**.

Absolute ranges are suited for:

- Accurately reproducing a spike observed during an on-call shift.
- Comparing charts before and after a deployment or an event with a confirmed timestamp.
- Passing a fixed time segment from metrics to logs and traces.
- Sharing evidence so teammates look at the exact same timeframe.
- Writing post-incident reports where results do not drift to another day.

### 2.3. Visualizing the Difference

```mermaid
flowchart TD
    Q{Time question}
    Q -->|In the last N minutes/hours?| R[Relative: now-N → now]
    Q -->|On a confirmed date/time?| A[Absolute: fixed From → fixed To]
    R --> X[Refresh: window advances with now]
    A --> Y[Refresh: re-queries the same window]
    X --> M[Live monitoring dashboard]
    Y --> I[Incident investigation and reproduction]
```

| Criterion | Relative | Absolute |
|---|---|---|
| How it is specified | Expressions such as `now-1h`, `now` | Full date/time or corresponding UTC timestamp |
| Do the endpoints shift? | Yes, if anchored to `now` and re-evaluated | No, unless the user explicitly changes them |
| Auto-refresh | Commonly used to monitor incoming data | Re-runs the same range; may pick up late-arriving data |
| Reproducibility | Poor if only `now-1h` is recorded without actual bounds | Good if exact date/time and timezone are recorded |
| Typical use | NOC, live dashboards, post-deploy monitoring | Incident review, postmortems, log/trace correlation |
| What to watch out for | “Latest” changes continuously | Fixed bounds may fall outside retention |

## 3. Relative Syntax, Rolling Windows, and Calendar Boundaries

Grafana supports entering relative time expressions such as `now-5m`, `now-1h`, and calendar-aligned rounding forms such as `now/d`. Depending on the version, data source, configuration field, and time picker UI, expressions can be chosen from presets or entered in custom mode.

### 3.1. Common Rolling Windows

| From | To | Meaning | When to use |
|---|---|---|---|
| `now-5m` | `now` | Last 5 minutes | Observing newly emerging symptoms |
| `now-15m` | `now` | Last 15 minutes | Monitoring after a restart/deploy |
| `now-1h` | `now` | Last 60 minutes | Reviewing the context of a short handling window |
| `now-6h` | `now` | Last 6 hours | Inspecting load variations within a shift |
| `now-24h` | `now` | Exact last 24 hours | Comparing progression over a 24-hour window |
| `now-7d` | `now` | Last 7 × 24 hours | Analyzing a rolling seven-day history |

**Example:** at 10:30 on 08/12, selecting `now-24h → now` means starting at 10:30 on 07/12. It does **not** mean “all of yesterday.” If you need calendar-day reporting, use day boundaries.

### 3.2. Rounding to Calendar Boundaries

Expressions with `/d`, `/w`, `/M` suffixes round to the start of the day, week, or month according to how Grafana handles time and the configured timezone. Confirm the timezone selection and week-start definition in your specific environment when comparing reports.

| From | To | Interpretation |
|---|---|---|
| `now/d` | `now` | From the start of the current day until now |
| `now-1d/d` | `now/d` | The previous calendar day (yesterday) |
| `now-7d/d` | `now/d` | The previous seven calendar days, excluding today so far |
| `now/w` | `now` | From the start of the current week until now |
| `now/M` | `now` | From the start of the current month until now |

These patterns describe **time intervals**; whether a single data point right on the end bound is included depends on the specific API/query. For SQL event-counting reports, the common convention is a half-open interval `[from, to)` to avoid double-counting events on the boundary.

**Important comparison:**

- `now-1d → now`: **rolling 24 hours** (can start mid-day).
- `now-1d/d → now/d`: **yesterday’s calendar day**.
- `now/d → now`: **today up to now**, not a full day.

Do not treat these ranges as equivalent just because they all contain “day.” In timezones with daylight saving time (DST), a calendar day can be **23 or 25 hours** long, whereas a rolling 24-hour window is always 24 hours. Keep timezones consistent when computing daily statistics.

## 4. Timezones: Local Display vs. Actual Instant

Grafana typically stores and passes timestamps as absolute instants convertible to UTC, while the time picker and chart axes can display **browser timezone**, **dashboard timezone**, or **UTC**, depending on configuration. The same timestamp can appear as different clock times while still referring to **a single instant**.

Example:

| Representation | Same instant |
|---|---|
| UTC | `2026-12-08T03:05:00Z` |
| Asia/Ho_Chi_Minh (UTC+07:00) | `2026-12-08 10:05:00` |

This is a **7-hour display difference**, not skewed metrics or logs. However, if a collector, application, or SQL query stores a timestamp in the wrong timezone and tags it as UTC, that offset is a real pipeline bug and cannot be fixed by changing the dashboard timezone.

### Timezone Verification Checklist Before Locking an Absolute Range

1. Check the active timezone in the dashboard/time picker (browser, UTC, or an explicitly set timezone).
2. Confirm the incident time in a reference source: deployment system, incident notice, or logs with explicit offsets.
3. Convert at least one timestamp to UTC; verify it against a log or trace with a known timestamp.
4. Enter From/To into the time picker using a consistent timezone; state the offset explicitly when sharing reports.
5. When two people in different timezones compare notes, prefer **ISO 8601 with an offset or `Z`** to avoid ambiguity.

**SQL note:** a `timestamp without time zone` column does not carry offset metadata. Standardize the storage convention and how macros convert time ranges; never assume every database always interprets “2026-12-08 10:05” as UTC or Vietnam time.

## 5. Selecting in the Grafana UI: Dashboards and Explore

Exact control positions and button labels vary by Grafana version, but the general workflow is as follows.

### 5.1. Using a Relative Range in a Dashboard

1. Open the dashboard containing the metrics/logs panels to monitor.
2. Open the **time picker** (usually near the top of the dashboard).
3. Choose a preset like **Last 15 minutes** or enter **From `now-15m`, To `now`**.
4. Apply and verify that the panels update to the new range.
5. Pick a refresh interval when live updates are needed; the refresh interval should match scrape/ingest cadence and query cost.
6. Check the time picker label and timezone; record the observation timestamp if you may need to revisit the incident later.

### 5.2. Using an Absolute Range for Investigation

1. Start from a suspected timestamp, for example errors appearing at **10:05, 08/12/2026, UTC+07:00**.
2. Open the time picker and choose **Absolute time range** (or the custom range input section).
3. Enter **09:50–10:20 on the same date** in the displayed timezone; this gives a 15-minute buffer before and after 10:05.
4. Apply, inspect the metrics curve; if needed, narrow down by brushing/zooming on the chart, then record the final From/To.
5. Open Explore with the same range to correlate logs and traces; do not assume Explore inherits every dashboard adjustment unless opened via a context-carrying link.
6. Save both bounds and the timezone in investigation notes or data links so colleagues can reproduce the exact same scope.

### 5.3. Commonly Confused Time Controls

| Control | What does it change? | What does it NOT automatically change? |
|---|---|---|
| **Dashboard time picker** | Shared From/To range used by configured panels | `rate()` semantics, backend retention, data collection behavior |
| **Auto-refresh** | How often the dashboard/queries re-run | Does not make scraping or ingestion faster |
| **Chart zoom / brush selection** | Narrows From/To to inspect a segment | Does not turn an error segment into matching traces or logs |
| **Explore time picker** | Search/query range in Explore | Does not stay synced with the dashboard if changed independently |
| **Panel relative time / time shift** | Can override or shift a single panel’s window | Does not automatically synchronize all panels |
| **Query step / max data points** | Resolution or number of returned data points | Not equivalent to expanding or narrowing From/To |
| **Range selector in PromQL/LogQL** | Data window used to compute each point | Not equivalent to the displayed dashboard range |

If one panel shows “Last 24 hours” while the dashboard is set to “Last 1 hour,” check **panel time override** or **time shift**. Note carefully: in some Grafana behaviors/versions, **a panel’s relative time override does not apply when the dashboard time range is absolute**. Always verify the actual query range sent rather than guessing from panel titles.

## 6. Distinguishing Time Range, Calculation Window, and Resolution

When selecting “Last 1 hour,” learners often assume every point on the chart summarizes the whole hour. In reality, **three distinct time concepts** can be active at once:

1. **Dashboard/Explore range (`From–To`):** the slice of history displayed and queried, e.g., `09:00–10:00`.
2. **Query calculation window:** e.g., `rate(counter[5m])` uses samples in the **5 minutes preceding each evaluation timestamp**.
3. **Step/resolution:** the number of seconds between query evaluation timestamps, e.g., ~30 seconds, depending on range length and panel/backend settings.

```mermaid
flowchart TB
    D[Dashboard range<br/>09:00 → 10:00]
    S[Query step<br/>09:00, 09:00:30, 09:01, ...]
    W[rate counter 5m<br/>lookback window at each point]
    G[Time series<br/>result points by timestamp]
    D --> S --> W --> G
```

Prometheus example with a counter `http_requests_total` (illustrative metric name):

```promql
sum(
  rate(
    http_requests_total{service="checkout",environment="prod"}
    [5m]
  )
)
```

- If the dashboard selects **1 hour**, Grafana evaluates the query at multiple timestamps across that hour.
- At **10:00**, `rate(...[5m])` estimates the request-per-second rate from counter samples in the window before 10:00.
- Data prior to **From** may still need to be read by the backend to compute windows for points near the start of the range.
- Changing the dashboard to **6 hours** does not turn `[5m]` into `[6h]`; resolution/step may change according to Grafana rules.

Grafana provides context-aware variables/macros such as `$__interval`, `$__range`, and `$__rate_interval`. When writing PromQL with `rate()`, `$__rate_interval` is usually appropriate because it accounts for scrape interval and resolution to avoid overly short windows; still, you must verify actual data, Min interval settings, and statistical intent. `$__range` represents the dashboard range duration and is not automatically suitable for every `rate()`.

### 6.1. A Longer Time Range Does Not Always Yield “More Accurate” Numbers

For example, switching from **Last 30 minutes** to **Last 30 days** can cause Grafana to lower point density or the backend to use downsampling/retention tiers. The graph looks smoother because short-term detail is lost; a 20-second spike can become hard to spot. To investigate a specific instant, **narrow down with an absolute range** around that timestamp and check whether the backend still retains fine-grained samples.

### 6.2. Why Does Changing From/To Sometimes Still Show No Recent Data?

- **Scrape interval:** Prometheus only has samples at scrape cadence; querying right up to `now` may miss the newest sample.
- **Ingestion delay:** Loki logs or Tempo traces may become queryable after event generation time.
- **Retention:** an old absolute range may fall outside storage retention.
- **Sampling:** Tempo may not store every request, even when the search range is right.
- **Timezone/clock skew:** event timestamps from a host with a skewed clock may land outside the expected range.
- **Cardinality and filters:** a query with the wrong label or tenant returns nothing even when the time range is valid.

Therefore, adjusting the time picker is a verification step, not a cure-all for pipeline issues.

## 7. Applying This to Prometheus, Loki, and Tempo

### 7.1. Prometheus: Metrics in Rolling Windows or Fixed Bounds

A Time series panel showing the 5xx error ratio of `checkout` can use:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[$__rate_interval]
  )
)
```

Assuming the metric and labels exist, the result is a **0–1 ratio** and the panel unit is set to **Percent (0.0–1.0)**. With a relative range `now-1h → now`, the on-call engineer watches the error ratio over the last hour. When a spike is spotted at 10:05, switching to the absolute range **09:50–10:20** enables correlation with logs and traces.

**Watch the query type:** a Prometheus **Range query** evaluates the expression at multiple timestamps to draw a line. An **Instant query** evaluates once at a single timestamp; it is **not** equivalent to querying all values over a range. If an Instant expression contains `rate(...[5m])`, it still needs samples from the 5-minute window prior to the evaluation timestamp. Setting From/To does not automatically turn an Instant query into a historical chart.

If the denominator is 0 or data is missing, the ratio may be unusable. **Do not interpret No data as a 0% error rate.**

### 7.2. Loki: Use a Range Wide Enough for Both Event Time and Ingest Time

In Explore, select Loki and search for `checkout` logs:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

When investigating the 10:05 spike, setting the absolute range **09:50–10:20** surfaces related logs from the same period. The query only works if `service` and `environment` are valid **stream labels** and the log line contains `timeout`. If the app logs `Timeout` or uses a JSON field, adjust the filter. Log timestamps set by the pipeline may differ from when Loki received the data; do not assume ingestion lag automatically shifts event timestamps.

Loki can also produce numeric series from logs, such as `timeout` lines per second:

```logql
sum(
  rate(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

The dashboard range controls **evaluation timestamps**; `[5m]` controls the **log-rate calculation window** at each point. The unit here is **log lines/second**, not HTTP requests/second. Over very long ranges, log-scanning queries can be expensive, so choose selectors, time range, and resolution carefully.

### 7.3. Tempo: Searching Traces by Incident Window or Trace ID

A simple TraceQL expression to find traces for the matching service:

```traceql
{ resource.service.name = "checkout" }
```

When searching traces by attributes, the **time range** narrows the scan across stored data. However, even with an exact range, a trace may be missing due to **sampling**, broken trace context, missing search attributes, or expired retention. If you already have a **trace ID** from a log line, use direct trace ID lookup as supported by the data source/plugin; do not infer that a given trace must appear in every attribute search.

**A trace’s timespan** may cover multiple spans across services and cross boundary timestamps; leave a **buffer** around the suspected minute instead of querying a single exact minute. Trace start/end bounds and span timestamps must be compared with metrics/logs in the same timezone.

### 7.4. SQL and Other Data Sources

With SQL plugins supporting Grafana macros, you can filter queries by the selected time range. PostgreSQL example:

```sql
SELECT
  $__timeGroupAlias(created_at, '5m'),
  COUNT(*) AS orders_in_bucket
FROM orders
WHERE $__timeFilter(created_at)
GROUP BY 1
ORDER BY 1;
```

This is an example for a **Grafana-supported PostgreSQL data source**, not generic SQL syntax for Prometheus/Loki/Tempo. `$__timeFilter` injects the time picker range into the query, while `$__timeGroupAlias` builds 5-minute buckets; verify timestamp column types, timezones, and consistent timezone handling across every layer. `orders_in_bucket` is **orders per bucket**, not orders/second.

## 8. Linking Signals While Preserving Investigation Bounds

An incident investigation dashboard is valuable when the on-call engineer can jump from an anomalous chart to logs and traces for the **exact time and entity**. That is why time ranges must be passed deliberately when configuring data links, derived fields, and Explore links.

```mermaid
flowchart LR
    M[Prometheus<br/>5xx spike at 10:05]
    T[Absolute window<br/>09:50 → 10:20<br/>UTC+07]
    L[Loki<br/>timeout logs]
    R[Tempo<br/>trace_id / span waterfall]
    M --> T --> L
    L -->|trace_id| R
```

Example workflow:

1. The dashboard starts on **Last 1 hour**, showing `checkout` error rate spiking at 10:05.
2. Switch to **Absolute 09:50–10:20 (2026-12-08, UTC+07:00)**. Double-check the time and timezone.
3. In Explore, use the **same two bounds** to search matching logs; verify `service` and `environment` labels match the metrics.
4. From a log containing `trace_id`, open the trace in Tempo if links, permissions, and retention allow.
5. When sharing, record **From/To in ISO 8601 or UTC**, along with system details, queries, and caveats (sampling, data lag).
6. When revisiting the incident days later, use the same absolute bounds; if traces have expired beyond retention, document that limitation instead of arbitrarily shifting the range until something appears.

**Watch out for links:** a dashboard URL may encode a relative range (`now-1h`) or an absolute range (epoch timestamps), depending on how it was created and shared. When a recipient opens a relative URL on another day, they see **the last hour of the day they opened it**, not the hour of the original incident. Verify the actual URL/link before putting it into a postmortem.

## 9. Comparing Two Periods: Same Duration Is Not Enough

When analyzing “before vs. after deploy,” we often need two comparable windows:

| Question | Appropriate time design | Additional conditions |
|---|---|---|
| Is the symptom still happening in the last 30 minutes? | `now-30m → now` | Refresh, ingest lag, environment labels |
| When did the 10:05 incident start and end? | Absolute 09:50–10:20, zoom further if needed | Event bounds, timezone, retention |
| How many requests occurred yesterday? | `now-1d/d → now/d` in reporting timezone | Request count metric, day boundaries |
| Was load higher over the past 24 hours? | `now-24h → now` | Same formula, unit, resolution |
| Compare before/after a 10:00 deploy | Two absolute windows before and after deploy | Same length, traffic mix, day of week, measurement point |
| Compare the same hour last week | Time range and time shift if plugin/panel supports it | Day-of-week differences, holidays, DST |

**Duration alone cannot prove causality.** Comparing an error ratio during an hour with 10,000 requests against an hour with 10 requests easily misleads statistical confidence. Queries can be affected by version changes, traffic volume, labels, instrumentation points, and retention; keep those conditions consistent or state differences explicitly.

## 10. Common Time-Selection Mistakes and Fixes

| Symptom | Likely causes to check | How to handle |
|---|---|---|
| Dashboard does not show the 10:05 spike | Viewing a relative range hours later; spike slid out of window | Switch to an absolute range around the confirmed date/time |
| Logs appear shifted by exactly 7 hours vs. metrics | UTC vs. Asia/Ho_Chi_Minh display; or wrong pipeline timestamp parsing | Convert bounds to UTC and check source timezone parsing |
| Relative “24h” differs from “yesterday” report | Rolling 24h differs from calendar day | Use `now-1d/d → now/d` boundaries when yesterday is meant |
| Refresh does not show newer hours | Dashboard is in absolute mode, or auto-refresh is off | Check time picker mode and refresh state |
| Gap right next to `now` | Samples not scraped/ingested yet, clock skew, or missing series | Check pipeline, lag, scrape health, and timestamps |
| Older range has no logs/traces | Retention, sampling, tenant, or filter labels | Verify storage retention and exact trace ID/labels |
| Extending the range hides a small spike | Larger step/downsampling or point-limit aggregation | Narrow to an absolute range; check resolution and retention |
| 1h PromQL renders but `rate` is erratic | `rate()` window too short relative to scrape interval; missing samples | Check scrape interval, consider `$__rate_interval` |
| Two panels on the same dashboard show different times | Panel time override, time shift, or separate query type | Check query inspector and actual query range sent per panel |
| Shared “Last hour” link looks different to a teammate | Relative link opened at a different wall-clock time | Share/open an absolute link with explicit endpoints |
| Alert fired at 10:05 but dashboard shows nothing | Alert uses a different evaluation schedule/window/source, or ingest lag | Compare alert rule, evaluation timing, and exact alert query |

### Effective Troubleshooting Sequence

1. State the question clearly: **near-present** or **fixed historical segment**?
2. Verify current **From/To** and **timezone** on the dashboard.
3. Check whether panels have unexpected **overrides, time shift, or Instant/Range mode**.
4. For metrics, separate **dashboard range / step / `rate()` window** into three distinct parameters.
5. In Explore, run a minimal query, start with a reasonably wide range, then narrow around the known timestamp.
6. Check **scrape, ingest lag, sampling, retention**, and host clocks if data is still missing.
7. Once the timestamp is confirmed, **lock an absolute range** and share both the query and timezone for reproduction.

## 11. Practice Lab: From On-Call Dashboard to Incident Report

**Hypothetical scenario:** the `checkout` operations team in `prod` uses Grafana connected to Prometheus, Loki, and Tempo. An on-call engineer notices an error-rate increase at **10:05 on 2026-12-08 Vietnam time (UTC+07:00)**; previously, the dashboard was set to **Last 30 minutes** with 1-minute auto-refresh. An error log contains a trace ID, though trace lookup may not succeed due to retention/sampling.

### Lab Tasks

1. Set `From=now-30m, To=now`. Explain how this range moves after 10 minutes of refreshes; explain why data might still be absent even when the time picker already covers `now`.
2. Switch to **From=2026-12-08 09:50, To=2026-12-08 10:20**, timezone `Asia/Ho_Chi_Minh`. Convert both bounds to UTC; explain why this range is suitable for finding related logs and traces.
3. In Explore with Prometheus, run `rate(http_requests_total[5m])` or an equivalent real metric; identify which part is the **30-minute range** and which part is the **5-minute calculation window**.
4. In Loki, filter `checkout` logs over the same absolute range. Compare log counts from `count_over_time(...[5m])` and `rate(...[5m])`, stating the exact unit of each result.
5. In Tempo, look up the trace by `trace_id` from the log or by service/time range depending on plugin capabilities; distinguish “not found due to wrong time” from “absent due to sampling/retention.”
6. Create two shareable links: one keeping `now-30m → now` and one saving absolute bounds. Explain why the second link is appropriate for an incident report, and check how the timestamps display when opened under UTC.
7. Select yesterday’s calendar day using `now-1d/d → now/d`; compare it against `now-24h → now` and describe when the two selections produce different results.

### Completion Criteria

| Criterion | Must demonstrate |
|---|---|
| Relative and absolute | Correctly explain shifting with `now` vs. fixed bounds |
| Syntax | Correctly choose rolling window, today-to-date, and yesterday by calendar |
| Timezone | Convert 09:50–10:20 UTC+07 to **02:50–03:20 UTC** on the same date |
| Query semantics | Distinguish From/To from `[5m]` in PromQL/LogQL |
| Signals | Use consistent bounds across metrics–logs–traces and understand ingest lag/sampling |
| Sharing | Incident report link preserves fixed bounds with date and timezone |
| Verification | Know when to inspect step, refresh, retention, and query inspector |

## 12. Key Takeaways

**Relative time ranges** (`now-15m → now`) fit monitoring an actively evolving system; **absolute time ranges** (explicit From/To dates and times) fit reproducing and sharing a specific event. **Displayed clock times depend on timezone**, **refresh is distinct from resolution**, and **query calculation windows are distinct from the dashboard time range**. In Grafana, when investigating an incident across Prometheus, Loki, and Tempo, pin down the incident timestamp, convert it to an absolute range with an appropriate buffer, verify panels have no unexpected overrides, and correlate metrics–logs–traces in the same context while accounting for ingest lag, sampling, and retention limits.
