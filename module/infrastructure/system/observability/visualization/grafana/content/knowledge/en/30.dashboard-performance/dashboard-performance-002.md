# Choosing a Refresh Interval Aligned with Operational Needs and Data Latency

A Grafana dashboard showing an **HTTP 5xx** metric from two minutes ago can make an on-call engineer suspect “the dashboard is lagging.” A common reflex is to change **Auto refresh** from 1 minute to 5 seconds. However, if Prometheus only scrapes every 30 seconds, remote-write adds another 45 seconds, or Loki/Tempo has not yet ingested the new events, a 5-second refresh mostly generates extra queries and **does not bring new data onto the screen correspondingly sooner**. Conversely, a dashboard whose data updates every 10 seconds but refreshes every 10 minutes can delay an on-call response to an incident.

This lesson belongs to the **Dashboard Performance** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The learning scope covers designing Grafana dashboards to query and visualize **metrics, logs, and traces from Prometheus, Loki, Tempo**, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. The focus here is **choosing a refresh interval aligned with operational needs and data latency**, balancing three goals: **useful freshness**, **query cost**, and **analytical correctness**.

> **Principle:** Choose the refresh interval based on **how fast new data can actually appear**, **the maximum delay viewers can tolerate**, and **the backend's load capacity**. Fast refresh does not replace scraping, ingestion, rule evaluation, or alerting. Always measure **event-to-visible latency** and query performance rather than deciding purely on the feeling that “the chart isn't moving.”

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **dashboard refresh interval**, manual refresh, Grafana Auto interval, live rendering, and datasource-driven refresh.
2. Distinguish **scrape interval**, rule evaluation interval, ingestion/remote-write delay, query step, PromQL range window, and dashboard time range.
3. Describe when an event becomes a queryable and visible data point in Grafana.
4. Estimate the additional latency introduced by dashboard refresh using a model with explicit assumptions.
5. Select appropriate intervals for **on-call overview, NOC screens, incident troubleshooting, logs, traces, daily jobs, and long-term reports**.
6. Properly use `$__interval` and `$__rate_interval` for Prometheus, avoiding shrinking the `rate()` window to match the refresh period.
7. Understand when **Now delay** helps exclude incomplete trailing data and when it creates artificial lag.
8. Estimate query requests per minute from panels, targets, viewers, and interval.
9. Use Query Inspector/Stats and Explore to evaluate duration, data volume, errors, and data freshness.
10. Recognize the differences between **No data, zero, stale, query timeout, clock skew, and ingestion delay**.
11. Analyze the differences among Prometheus metrics, Loki logs, and Tempo traces in a multi-signal dashboard.
12. Avoid confusing dashboard Auto refresh with **Grafana-managed alert evaluation** or recording rules.
13. Configure refresh in the UI and identify related settings in dashboard JSON and Grafana server config.
14. Design a lab to measure end-to-end latency, compare refresh intervals, and make defensible decisions.
15. Create a safety checklist before enabling continuous auto-refresh for multiple viewers.

## 2. Time Clocks That Must Be Distinguished

To avoid choosing the wrong refresh, name each interval accurately.

| Symbol | Parameter | Who Controls It? | Example |
|---|---|---|---|
| **R** | Dashboard auto-refresh interval | User/Grafana config, bounded by server policy | 30 s |
| **S** | Prometheus scrape interval | Prometheus/agent scrape config | 15 s or 30 s |
| **E** | Evaluation interval of recording/alert rules | Backend rule engine | 30 s |
| **L** | Data ingestion/transport latency | Collector, remote write, Loki/Tempo pipeline, backend | p95 20 s |
| **Q** | Query duration | Backend, Grafana proxy, network, query complexity | p95 2 s |
| **Δ** | Query step / output sample spacing | Grafana query settings, time range, backend | 15 s / 1 m |
| **W** | Range-vector/window for `rate()`, `increase()`, or LogQL range | Query author and macros | 5 m |
| **T** | Dashboard time range | Time picker, dashboard default, URL | Last 1 h |
| **D** | Now delay / end-time shift | Dashboard time settings | 1 m |

**These quantities are not interchangeable.** Setting `R = 5s` does not turn `S = 30s` into 5 seconds; changing `Δ` does not mean data is scraped more often; changing `W` can alter how the metric itself is calculated, not merely display speed.

### 2.1. Refresh Interval R

R is the period at which the dashboard performs auto-refresh in the UI. It affects **how frequently new data is requested**, without directly controlling telemetry collection systems.

### 2.2. Scrape Interval S

Prometheus pulls metrics on a scrape schedule. An event occurring right after a scrape may have to wait until the next scrape before it is reflected in collected metrics.

### 2.3. Ingestion Delay L

Data may pass through agents, queues, batch exporters, remote write, distributors, ingesters, and indexes before becoming queryable. If this pipeline is slow, frequent refreshes cannot bypass those stages.

### 2.4. Query Step Δ

Grafana may ask Prometheus to return one point every 15s, 30s, or 1m on the chart. Step determines **result resolution**, not the time between two Grafana query re-executions.

### 2.5. Range Window W

PromQL `rate(counter[5m])` uses 5 minutes of history to estimate the rate. W is distinct from R and Δ. Even if refreshed every 10 seconds, the formula still uses a 5-minute window on each evaluation.

## 3. Timeline: From Event to Visible Point

~~~mermaid
flowchart LR
    A["Application event<br/>event time"] --> B["Instrumentation / exporter"]
    B --> C["Scrape or push / batch"]
    C --> D["Transport + ingestion"]
    D --> E["Data ready to query"]
    E --> F["Grafana refresh<br/>query turn arrives"]
    F --> G["Query + render"]
    G --> H["Viewer receives signal"]
~~~

Suppose hypothetically a counter `http_requests_total` increments in an application at 10:00:01:

1. Prometheus just scraped at 10:00:00; the next scrape is scheduled for 10:00:30.
2. The 10:00:30 scrape captures the new counter value.
3. If queries run against a remote-write store, the update becomes queryable only after a certain transport/ingestion lag.
4. Grafana may have just refreshed right before the data became ready, forcing a wait until the next R cycle.
5. The query and browser need additional time to complete and render.

**No single clock R determines end-to-end latency.**

### 3.1. Approximate Model

In a simple case with periodic scraping, steady ingestion, and error-free queries, additional observation time can be modeled as:

\[
\text{Event-to-visible} \approx \text{Wait-to-scrape} + \text{Ingest lag} + \text{Wait-to-refresh} + \text{Query/render time}
\]

Under ideal conditions:
- `Wait-to-scrape` ranges from 0 to S, assuming no missed scrapes.
- `Wait-to-refresh` ranges from 0 to R, assuming the dashboard is open and refresh runs steadily.
- Query/render time varies with load.

Thus an **intuitive bound**, not a formal SLA, is approximately `S + L + R + Q` plus jitter. With clock skew, sampling, dropped telemetry, retries, queueing, caches, or browser throttling, latency can be much larger.

### 3.2. Why Not Mechanically Sum p95 Figures?

`p95(S) + p95(L) + p95(Q)` **does not automatically equal end-to-end p95**: distributions and dependencies across stages may differ. To state an observability SLA, measure directly from event timestamp to when data becomes visible or successfully queryable.

### 3.3. Numerical Illustration

Suppose:
- S = 30 s.
- L is typically 20 s.
- R = 60 s.
- Q and render = 2 s.

In a near-worst-case occurrence, a signal may take about `30 + 20 + 60 + 2 = 112` seconds to appear. Changing R from 60 s to 10 s reduces only the **refresh wait portion**, without eliminating S and L. Lowering R further to 5 s yields a theoretical maximum improvement of just 5 s on the refresh wait alone while potentially doubling query count.

## 4. Choosing Refresh Based on Decision Needs

Start from **the operational question**, not from the 5s/10s/30s dropdown.

### 4.1. What Is the Dashboard Used For?

- **Early incident detection:** needs changes visible fast enough to triage.
- **Live incident observation:** needs to track impact after mitigations.
- **Historical investigation:** focuses on accuracy and reproducibility, rarely needs refresh.
- **Periodic business tracking:** updates by minute/hour/day depending on job schedule.
- **NOC/TV display:** many screens may stay open long-term, balancing freshness and load.
- **Weekly/monthly reporting:** usually needs no auto-refresh.

### 4.2. Turning Needs into Measurable Targets

Instead of “update fast,” write:
- “Operational signals must be observable within about 2 minutes of occurrence under normal pipeline conditions.”
- “The dashboard only needs to reflect batch completion within 15 minutes after the scheduled run.”
- “During investigation, the on-call engineer is willing to refresh manually at verification checkpoints.”

From there, determine the **freshness budget** allocated to refresh after subtracting collection/ingestion/query latency.

### 4.3. Do Not Turn the Dashboard into the Sole Detector

Even with R = 10s, a dashboard still requires a viewer, queries must run, and data must exist. **Alert rules** are the detection channel independent of anyone watching the dashboard. Choose R for viewer experience; choose alert evaluation intervals separately per alerting architecture.

## 5. Why Refreshing Too Fast Sometimes Adds No Information

A Prometheus series scraped every 30 seconds typically has no new sample every 5 seconds. A 5-second refresh makes Grafana query repeatedly over nearly identical data.

### 5.1. Queries Return the Same Sample

For example, `up{job="checkout"}` is scraped every 30 seconds. If R = 5s, between two scrapes there may be around 6 refreshes with no new sample. The plotted line may shift due to evaluation time/range, yet that **does not prove the backend received a new observation**.

### 5.2. Queries Using `time()` Can Change Even When the Metric Does Not

~~~promql
time() - app_scheduled_job_last_success_timestamp_seconds{job="daily-report"}
~~~

The “age since last success” grows with evaluation time even if the scheduler has not run again. **A changing number in a Stat panel does not mean new measurement data arrived.**

### 5.3. Identical Queries Still Have Cost

Even with caching, the browser and Grafana still incur network work, request handling, rendering, and result processing. With many panels and viewers, costs can be significant; caching only offsets what is effectively cached.

### 5.4. UI Consequences

Frequent refreshes can cause:
- Open tooltips to update or close.
- Charts to re-render while a user is inspecting them.
- New queries to cancel in-flight queries in some UI flows.
- Browser lag when panels contain many series.
- On-call engineers mistaking query-window shifts for system fluctuations.

## 6. Why Refreshing Too Slowly Is Also Dangerous

If data is queryable after 10 seconds but the dashboard only refreshes every 5 minutes, the screen can hold stale state far longer than the backend actually requires.

### 6.1. Scenario

- Application error rate rises at 14:00:00.
- Data reaches Prometheus at 14:00:30.
- The 5-minute dashboard auto-refresh just ran at 14:00:20.
- The on-call engineer has not manually refreshed.

The screen may not show the new error trend until nearly 14:05:20 even though the backend already has the data. Independent alerting can signal earlier if properly configured.

### 6.2. Distinguish Quick Glance vs. Deep Analysis

An on-call overview dashboard might need R = 30s or 1m. A 30-day analysis dashboard typically needs R = Off with manual refresh on demand. One universal R across all dashboards is a poor choice.

## 7. Grounded Heuristic for Choosing R

There is no absolute optimal formula, but you can follow this order:

1. Measure **S** and the real cadence at which new data is generated.
2. Measure **L** p50/p95/p99 between event and backend queryability.
3. Measure **Q** for the heaviest queries on the dashboard.
4. Define **B**: maximum extra delay viewers tolerate after data is queryable.
5. Define **C**: datasource and Grafana query/CPU/network budget.
6. Choose R so it does not waste too many cycles on the same sample while staying within wait allowance B.
7. Load-test with multiple realistic viewers, re-measure, and adjust.

### 7.1. Conflicting Conditions

- If R is too long, updates feel sluggish.
- If R is too short, query load rises.
- If L is already large, changing R does not cure ingestion lag.
- If Q is very long, higher frequency can cause queries to overlap or cancel each other.

When timing requirements cannot be met, **improve collection, ingestion, queries, and alerting** instead of forcing R down to extremes.

### 7.2. Relative Guidelines, Not Rigid Rules

| Relationship | Implication |
|---|---|
| R much smaller than S | Many refreshes repeat the same data |
| R much smaller than L | May still wait on the data pipeline; consider lowering frequency |
| R close to Q p95 | Risk of queries not finishing before the next refresh |
| R too large relative to freshness budget | Viewers receive signals needlessly late |
| T very long and Δ large | Increasing refresh rarely improves analytical value |
| Backend overloaded | Prioritize reducing R frequency, query count/cardinality, and range |

`R >= L` is not always mandatory; in cases where post-ingest waiting must be minimized, R can be shorter than L. **What matters is verifying the incremental benefit against cost.**

## 8. Prometheus: Scrape Interval and Metric Freshness

Prometheus commonly uses `scrape_interval` values like 15s, 30s, or 1m; the actual number depends on the scrape job and agent.

### 8.1. Identify the Real Scrape Cadence

Do not infer it from Grafana settings if Prometheus actually scrapes differently. Check authorized backend/configs, target metadata, and actual sample series. Grafana's Prometheus datasource has a **Scrape interval** option that should reflect the true scrape schedule so query steps and rate windows are chosen properly.

### 8.2. Interpret `up` Correctly

~~~promql
up{job="checkout"}
~~~

- `1`: latest target scrape succeeded.
- `0`: target scrape failed.
- No series: target may not be discovered or data is absent, **not equivalent to 0**.
- `up=1` does not prove user-facing functionality is healthy.

A 5s-refreshing dashboard can still display the last `up` value while a new scrape has not occurred yet.

### 8.3. Sample Timestamp vs. Event Timestamp

Prometheus sample timestamps usually relate to scrape/evaluation time; application events can occur earlier. To track business-event latency, instrument an appropriate event timestamp gauge rather than relying solely on sample age.

### 8.4. Choosing R for a 30s-Scraped Metric

If S = 30s and on-call needs updates roughly every minute, R = 30s or 1m is usually worth trying before 5s. If there is a strict sub-minute requirement, measure L and Q to verify whether 10–15s delivers real benefit or just extra load.

## 9. PromQL: Refresh Differs from `$__interval` and `$__rate_interval`

In Grafana dashboards, macros make it easy for newcomers to mix up multiple “intervals.”

### 9.1. `$__interval`

`$__interval` relates to time range and chart/query resolution, roughly:

\[
\Delta \approx \frac{\text{Dashboard time range}}{\text{Target data points}}
\]

Target points typically relate to panel width and Max data points; Min interval/Min step can set a floor. **It does not mean how often Grafana refreshes.**

### 9.2. `$__rate_interval`

Grafana provides `$__rate_interval` for PromQL `rate()` and `increase()`. In Prometheus query context, the documentation describes:

\[
\text{rate interval} = \max(\$__interval + S,\; 4S)
\]

Here S is the scrape interval taken from per-query Min step if set, or the datasource Scrape interval. This heuristic ensures the window is wide enough to compute a rate, **not a refresh schedule**.

### 9.3. Correct Throughput Example

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="prod",
    service="checkout"
  }[$__rate_interval])
)
~~~

If S = 30s, the `$__rate_interval` window is typically at least 2m per the formula above. Choosing R = 10s does not shrink the rate window to 10s.

### 9.4. Avoid Excessively Short `rate()` Windows

~~~promql
sum(
  rate(http_requests_total{service="checkout"}[10s])
)
~~~

With a 30s scrape interval, a 10s window may lack two samples, producing No data. **Do not fix this by increasing refresh**; fix the range window/scrape settings and verify the metric has data.

### 9.5. Recording Rules and Alert Rules

`$__rate_interval` is a Grafana macro in dashboard/query context, not a safe choice when writing Prometheus recording/alerting rules outside Grafana. For standalone rule engines, use an appropriate fixed window such as `[5m]`.

### 9.6. Min Step Differs from Min Refresh Interval

- Prometheus query **Min step** affects sampling interval and partially determines `$__rate_interval`.
- Panel **Min interval** affects query resolution.
- Grafana server `min_refresh_interval` restricts users from setting dashboard auto-refresh too frequently.

Do not raise Min step expecting the dashboard to refresh slower, and do not lower server min refresh to fix a `rate()` query missing samples.

## 10. When Is a “New” Value Still Old Data?

### 10.1. Re-Evaluated Expressions

PromQL can evaluate `time()` on each query; computed outputs can change even when the input metric has not changed.

### 10.2. Shifting Query Range

A `rate(counter[$__rate_interval])` series can change because the sliding window advances in time, not necessarily because the counter received a new sample.

### 10.3. Caching and Downsampling

Backends such as Thanos/Mimir or proxy/cache systems can serve cached or downsampled data. Refreshing does not guarantee querying a new sample if the pipeline/retention tier has not updated.

### 10.4. Delayed Data

A metric with an older timestamp ingested late may appear in historical portions upon refresh, rather than at the “now” edge the reader expects. Look at both **the data's timestamp** and **when it became queryable**.

## 11. Loki: Log Event Time and Ingestion Delay

Loki receives logs via agents/collectors/pipelines, which may add parsing, relabeling, batching, retries, and indexing.

### 11.1. Two Timestamps

- **Event time:** timestamp attached to the log event.
- **Ingestion/queryable time:** when the backend has received/indexed enough to query it.

A log written at 12:00:00 may reach Loki at 12:01:15. Looking at the dashboard at 12:00:30 and concluding “no errors” can easily be wrong.

### 11.2. LogQL Example

~~~logql
{env="prod", service="checkout"} |= "error"
~~~

This is a log query. If pipeline ingestion lags by 60s, refreshing the logs panel every 5s cannot make logs that have not arrived in Loki appear.

### 11.3. Log Rate and Range Window

~~~logql
sum by (service) (
  rate({env="prod", service="checkout"} |= "error" [5m])
)
~~~

`[5m]` is the window for computing log entries/s rate. It is **not** the dashboard refresh interval. If R = 30s, Grafana recomputes the 5m-window rate every 30s when auto-refresh is active.

### 11.4. Why Are Log Panels Often More Costly Than a Stat Metric?

Raw log queries may read many lines, parse structured fields, return text payloads, and sort results. This does not hold for every setup, but it is reason enough to measure Q, returned data size, and line limits. Do not assume “logs are always lightweight” when raising refresh rate.

### 11.5. Check Timestamp Ordering

When ingestion lags, newly discovered logs have older timestamps than the current moment being watched. Use Explore with the same time range and labels, and check event timestamp, time zone, and query order/direction settings.

## 12. Tempo: Trace Export, Sampling, and Queryability

Tempo typically receives spans via an OpenTelemetry Collector or equivalent pipeline. Spans may be batched/exported after request completion or on collector schedules; indexing/search also has latency.

### 12.1. Traces Are Not Necessarily Available Immediately After a Request

If a request finishes at 12:00:00, the Collector may not have sent the span immediately. A dashboard/Explore query at 12:00:05 not seeing the trace is insufficient to conclude tracing is broken.

### 12.2. Sampling Is an Independent Issue

If the system samples traces, a specific request may **not be retained** per policy. Neither a 1s nor a 1m refresh creates a trace dropped by sampling.

### 12.3. TraceQL Illustration

~~~traceql
{
  resource.service.name = "checkout"
  && duration > 500ms
}
~~~

If the backend has not received/indexed the spans yet, the query may not return the latest trace. Inspect the pipeline and specific trace ID when authorized.

### 12.4. Signals Derived from Traces Can Lag Even More

Service graphs or span-derived metrics may be computed from traces via a separate pipeline. Measure the latency of **each signal**, rather than using Tempo trace ingestion latency as a guaranteed proxy for trace-derived metrics.

### 12.5. Choosing R by Investigation Workflow

Trace search lists are usually queried intentionally by on-call engineers. Continuously refreshing heavy trace search queries may be unnecessary; **manual refresh in Explore** after waiting for pipeline ingestion can be more effective.

## 13. Putting Prometheus, Loki, and Tempo Side by Side

| Aspect | Prometheus | Loki | Tempo |
|---|---|---|---|
| Data source | Metrics, mostly via scrape or compatible ingestion | Log events | Spans/traces |
| Where delays occur | Scrape, remote write, rule evaluation, query storage | Agent, batch, push, ingest/index | Span completion, collector batch, sampling, ingest/index |
| Does faster refresh bring data sooner? | No | No | No |
| Typical query | `rate()`, instant/range vector | Log stream or LogQL metric query | Trace lookup/TraceQL |
| Common mistake | R too small vs. S, rate window too short | Confusing log ingestion delay with no errors | Confusing sampling/ingest lag with no traces |
| Verification | Prometheus Explore, sample timestamps | Loki Explore, event time | Tempo Explore, trace ID |
| Recommended period | Depends on S, L, Q, and operational needs | Depends on L, query cost, and incident window | Usually manual/specific queries for details; auto only when truly needed |

### 13.1. One Dashboard Can Have Multiple Latency Budgets

Putting metrics, logs, and traces on the same dashboard does not give all three sources the same update speed. Metrics may appear after 20s, logs after 60s, and traces after 90s. A single R of 10s cannot force all three sources into sync.

### 13.2. Preserve Context When Switching Signals

When metrics show a p95 spike:
1. Record the exact metric time range.
2. Wait and query Loki by event time, widening the window if ingestion lag is known.
3. Look up Tempo by appropriate trace ID/TraceQL.
4. Do not jump to “no logs/traces” if their pipelines have measurable latency.

## 14. Auto Refresh in the Grafana UI

According to Grafana documentation, dashboards have separate **Refresh dashboard** and **Auto refresh control**.

### 14.1. Manual Refresh

Select the **Refresh dashboard** icon to proactively re-run queries and update panels. Manual refresh is useful when:
- Verifying after a deploy.
- Analyzing a historical range.
- Avoiding automatic background load.
- Opening a dashboard only occasionally.

A manual refresh does not change the dashboard's auto-refresh interval configuration.

### 14.2. Auto Refresh

Open the dropdown next to Refresh and select an interval such as 30s, 1m, or 5m (choices can be customized per dashboard/server). When enabled, Grafana refreshes periodically according to policy and session state.

### 14.3. Off by Default Does Not Mean Zero Queries Ever

Current **Use dashboards** documentation states that Grafana **does not automatically auto-refresh dashboards by default**. However, panels, variables, Explore, live updates, or other interactions can still generate queries according to their behavior. Do not interpret “Auto refresh Off” as “Grafana never queries.”

### 14.4. Auto Interval

The **Auto** option can choose a period based on **query time range and browser window width**; shorter ranges tend to refresh more often, longer ranges less often. This is a display/optimization mechanism, **not an ingestion latency gauge**.

### 14.5. Check Version-Specific Behavior

Background tab throttling, browser throttling, live mode, and Grafana policies can vary by version. If a dashboard runs on a TV or browser kiosk, measure actual refresh cadence instead of assuming exact schedule adherence every time.

## 15. Customizing Interval Options and Minimum Limits

Dashboard settings generally allow customizing Auto refresh options for viewers.

### 15.1. UI Steps

1. Open the dashboard with an account that has edit permissions.
2. Select **Edit**.
3. Open **Dashboard options → View all settings**.
4. Under **General → Time options**, find **Auto refresh**.
5. Enter the list of allowed intervals, e.g., `30s, 1m, 5m, 15m`.
6. Consider **Now delay** if the pipeline has known latency.
7. Save changes and reopen the dashboard.
8. Verify the Refresh dropdown shows only the intended options.
9. Verify the actual interval applied when selected.
10. Reload with a Viewer account to verify permissions and experience.

Menu names may vary across Grafana versions.

### 15.2. Server `min_refresh_interval`

In Grafana server configuration:

~~~ini
[dashboards]
min_refresh_interval = 30s
~~~

This setting **prevents users from setting auto-refresh lower than the specified minimum**. Current Grafana docs state the server default is **5s**, though admins can raise it to protect backends. This is a server setting, not a setting that changes Prometheus scrape intervals.

### 15.3. Dashboards Cannot Bypass Server Limits on Their Own

If the UI allows selecting an interval but server policy enforces a longer minimum, respect the instance's effective minimum. Do not try to lower the minimum or use URL hacks to bypass query load policies.

### 15.4. Designing Sensible Choices

- On-call metrics dashboard: can offer 30s, 1m, 5m.
- Logs/trace-heavy dashboard: 1m, 5m, 15m, or Off.
- Weekly trend dashboard: 15m, 1h, and Off; Off is usually sufficient.

These are initial review examples only; always base choices on S/L/Q and actual needs.

## 16. Now Delay: Handling Incomplete Trailing Data

Grafana dashboard time settings include **Now delay**, which shifts the “now” boundary back when selecting relative time ranges to avoid regions lacking data due to aggregation/ingestion delay.

### 16.1. Example

A dashboard selects **Last 1h → now** and sets Now delay = 1m. When querying at 12:00, the logical “now” boundary may shift back to roughly 11:59. The rightmost latest slice is hidden until the intentionally reserved lag passes.

### 16.2. When Now Delay Is Useful

- The backend normally completes aggregation after ~1 minute.
- Metrics come from a batch/recording pipeline with finalization delay.
- Viewers want charts with complete data and fewer trailing “drop-offs.”
- The dashboard is meant for steady analysis rather than second-by-second triage.

### 16.3. Side Effects

- Viewers **will not see the newest point even when data is already ready**.
- Too large a Now delay creates the impression that “the dashboard is always behind.”
- Can skew correlation across metrics, logs, and traces if each source has different lag.
- Even with R = 10s, end time remains shifted by D; refresh does not bypass D.

### 16.4. Do Not Use Now Delay to Fix Every No Data Issue

If a query has wrong labels, datasource errors, a down scrape target, or backend query timeouts, Now delay will not fix the root cause. First verify whether **trailing data is genuinely arriving late**.

### 16.5. Document Changes to D Clearly on the Dashboard

A dashboard labeled “Last 15m” with a 2m Now delay can make an on-call engineer think they are observing up to the present moment. Panel descriptions or dashboard text should disclose intentional display lag if it affects operational actions.

## 17. Time Range: Relative, Absolute, and Semi-Relative

### 17.1. Relative Range

`from=now-1h, to=now` is a sliding time window. Auto-refresh updates the start/end bounds and runs new queries to show recent behavior near the present.

### 17.2. Absolute Range

`2026-12-08 14:00 → 14:30` is a fixed time span for incident review. Repeatedly refreshing an unchanged range usually returns the same data, except for delayed/backfilled samples or source data edits. **Off + manual refresh** is usually the right choice.

### 17.3. Semi-Relative Range

One boundary is fixed, the other is `now`. The range widens over time; point/step requirements can change with window length. Avoid automatically setting rapid refreshes once the range spans days or weeks.

### 17.4. Panel Time Override

A panel can override the dashboard's time range or time shift. If a panel displays yesterday's data, a 5s refresh has little value. Yet another panel on the same dashboard may need current data; when picking a shared R, account for the **total load** including historical panels.

### 17.5. Time and Timezone

Timezone controls how timestamps are displayed, **not ingestion speed**. Avoid tweaking timezone to “fix” delayed data; check system/collector clocks and timestamp semantics.

## 18. Query Cost: Estimate Before Enabling Refresh

A dashboard has multiple panels, and each panel can have multiple targets. Background load scales with concurrent viewers.

### 18.1. Approximate Formula

\[
\text{Requests/min} \approx \text{Viewers} \times
\text{Panels} \times
\text{Queries/panel} \times \frac{60}{R \text{ (seconds)}}
\]

This formula assumes every viewer and panel refreshes steadily and every target fires an equivalent query. **This is a preliminary load model**, not an exact HTTP count: Grafana may batch requests, cache, cancel requests, or pause invisible panels; variables, annotations, and query fan-out can add load.

### 18.2. Example with 8 Viewers

Suppose:
- 24 panels.
- Average 2 query targets/panel.
- 8 viewers.
- R = 15s.

\[
24 \times 2 \times 8 \times (60/15) = 1536
\]

Equivalent to **1,536 target-query evaluations/minute** in the simple model.

If changed to R = 60s:

\[
24 \times 2 \times 8 \times (60/60) = 384
\]

About **384 evaluations/minute**, **4× fewer**. The freshness benefit of 15s must be justified before accepting that cost.

### 18.3. Not All Targets Cost the Same

A small PromQL instant vector can be lightweight; a high-cardinality histogram query, a multi-stream Loki regex, or a broad TraceQL search can be far heavier. Alongside query count, measure:
- Q p50/p95.
- Backend CPU/memory.
- Returned bytes/rows/time series.
- Query queue/timeouts.
- Cache hit ratio if applicable.
- Browser-side rendering latency.

### 18.4. Variable Queries and Annotations

A dashboard with query variables set to auto-refresh on time range change may issue extra queries when ranges shift or on refresh depending on variable settings. Annotation queries may run per panel/dashboard behavior. Never count only panels and assume zero load when dropdowns sit idle.

## 19. Query Duration Q and Period R

If a query typically takes 20s while the dashboard refreshes every 10s, users can see the next refresh fire before the prior request finishes. Exact behavior depends on browser/Grafana/backend, but performance readily degrades.

### 19.1. Check Heuristic

- R should give heavy queries enough time to complete in most runs.
- Observe Q p95, not just one lucky query run.
- If Q > R frequently, prioritize optimizing the query, increasing R, narrowing the range, reducing series, or using preaggregation.
- Do not switch all heavy panels to very fast cycles just to “keep updating continuously.”

### 19.2. No Fixed Ratio Applies to All Environments

There is no guaranteed rule that “R must equal 2×Q.” Systems with effective caching, different query fan-out, or fluctuating workloads require dedicated load testing. What must be avoided is **a cycle that increases load without improving freshness**.

### 19.3. Query Timeouts

If the backend returns timeouts, lowering refresh from 1m to 10s generates even more retries/requests. Fix the query first or increase capacity/timeouts per policy; never treat refresh speed as a cure for timeouts.

## 20. Use Query Inspector to Measure Instead of Guessing

Grafana **Panel Inspector / Query inspector** can provide duration, query count, rows/series, request, and response details.

### 20.1. Procedure

1. Open the dashboard.
2. Select the slow panel.
3. Open **Inspect → Query** or go to Panel editor → **Query inspector** depending on version.
4. Select the **Stats** tab.
5. Record query duration, data processing time, number of queries, and rows.
6. Open the **Query/JSON** tab to inspect the interpolated query.
7. Compare 15m time range vs. 6h/24h.
8. Test current R and a longer R in an authorized environment.
9. Check errors, timeouts, and warnings.
10. Record p95 across multiple runs or use appropriate backend telemetry rather than inferring from a single sample.

### 20.2. Browser Developer Tools

With appropriate permissions, the Network tab can help count requests, start times, response sizes, and cancellations. Use only when authorized, and avoid copying production query results containing sensitive data.

### 20.3. Explore

Use Explore to run an isolated query:
- Prometheus: inspect what `$__rate_interval` actually interpolates to.
- Loki: distinguish raw log queries from log metric queries.
- Tempo: test TraceQL/trace lookups.

Explore is often helpful to separate **query issues** from **dashboard refresh issues**.

## 21. Measuring True Data Freshness

To choose refresh based on latency, you need evidence of whether the backend already has new data.

### 21.1. Sample Age in Prometheus

Example:

~~~promql
time() - timestamp(up{job="checkout"})
~~~

This expression returns the age of the latest `up` sample at evaluation time, if the series exists. It helps reveal whether scrape data is recent. It **does not measure the exact time a business event was generated**, does not automatically return 0 when the series is absent, and does not replace target health.

### 21.2. Event Timestamp Gauge

If the application instruments:

~~~text
app_last_successful_event_timestamp_seconds{service="checkout"} 1796712000
~~~

then querying:

~~~promql
time() - app_last_successful_event_timestamp_seconds{service="checkout"}
~~~

indicates **time since the last event**, provided the metric accurately reflects event timestamps. Do not confuse this value with “delayed ingestion”: if no new event occurs, age keeps climbing even when scraping is healthy.

### 21.3. Measuring Event-to-Queryable

A reliable test:
1. Emit a synthetic test event with a timestamp/ID in a lab.
2. Record `t_event`.
3. Run backend queries at a suitable monitoring cadence and record `t_queryable` when the event first appears.
4. Record pipeline lag `t_queryable - t_event`.
5. Open Grafana and record `t_visible` when the panel refreshes and shows the event.
6. Separate two components: **pipeline latency** and **additional display latency**.

You do not need real production traffic if the environment disallows it; use simulated telemetry or authorized test workloads.

### 21.4. Using p50/p95/p99 Properly

Collect multiple events under normal and high load to observe the distribution:
- p50 for typical experience.
- p95 for a common threshold of worse latency.
- p99 for tail latency; requires enough samples.
- Max for investigating outliers, not equated with SLA.

## 22. No Data, Zero, Stale, and Delayed Ingestion

A high-frequency dashboard refresh makes display errors appear more often without helping diagnose them accurately.

| Symptom | Possible Explanation | What to Check |
|---|---|---|
| **Zero** | Measured value is 0 | Does a sample actually exist? |
| **No data** | Query returns no series | Wrong labels/time range, not ingested yet, or target lost |
| **Stale sample** | Data is no longer updating | Scrape/collector health and sample age |
| **Delayed ingestion** | Event occurred but is not yet queryable | Pipeline/batch/remote-write lag |
| **Query timeout** | Query did not finish | Q, cardinality, backend load |
| **Clock skew** | Timestamps differ across sources | NTP/collector/event timestamp |
| **Partial results** | Subset of targets/queries missing | Panel targets, query errors, shard failures |
| **Wrong step/window** | Samples too sparse for rate/graph | Δ, `$__rate_interval`, S |
| **Now delay too large** | Dashboard intentionally shifts `now` back | Time options D |
| **Cache** | Backend/proxy serves unchanged result | Cache TTL, query metadata |

### 22.1. `up=0` Differs from `absent(up)`

A failed target scrape can still produce `up=0`. When a target no longer emits series, queries can return No data. Do not map both identically to healthy or target down if operational goals require distinguishing them.

### 22.2. Null Gaps Should Not Be Connected by Default

If data arrives late or scrapes drop, “Connect null values” can draw a continuous line hiding the gap. Connect only with a clear reason and document the assumption.

### 22.3. Changing Refresh Does Not Fix Schema

If the Loki label is `app` while the query uses `service`, R = 5s still returns No data. If Tempo sampling drops a trace, refreshing will not recreate the span.

## 23. Suggested Starting Choices by Dashboard Type

The following values are **experimental starting points**, not SLAs or official Grafana defaults.

| Purpose | Assumed Data Cadence | Initial Trial R | Notes |
|---|---|---|---|
| **On-call service health** | Prometheus scrape 15–30s, small ingest lag | 30s–1m | Optimize queries, use independent alerting |
| **NOC/TV overview** | Metrics 30s–1m | 1m–5m | Many viewers; verify load |
| **Active incident handling** | New data useful every 15–30s | 15s–30s if backend tolerates | Use temporarily and measure Q/L |
| **Loki raw logs** | Ingest lag 30–90s | 1m–2m or manual | Avoid heavy queries repeating too frequently |
| **Tempo trace search** | Variable export/index lag | Manual, or 1m–5m if truly needed | Trace details on demand |
| **Batch job every 15 minutes** | Job events ≥15m apart | 5m–15m or manual | Separate freshness alert |
| **Daily scheduled jobs** | 1 run/day | 15m–1h or Off | Do not refresh every 5s waiting for one daily run |
| **Weekly capacity dashboard** | Long-term trend data | Off/manual | Long range, resource-heavy queries |
| **Historical incident report** | Absolute time range | Off/manual | Ensure reproducibility |
| **Demo dashboard with mock data** | No live input | Off/manual | Refresh does not change static mock data |

### 23.1. Why Do NOC/TV Screens Require Caution?

TVs stay on for long hours, multiple screens may run the same dashboard, and very fast refreshes multiply continuous load on the backend. Choose a low R only after testing cost at realistic viewer counts.

### 23.2. Why Might Incidents Use a Shorter R?

When changing configuration, rolling back, or scaling a service, on-call needs early feedback. However, if backend lag is 2 minutes, R = 5s still cannot evaluate a decision within 15s. Know your pipeline latency.

### 23.3. Why Can Daily Jobs Turn Off Auto-Refresh?

If a job runs once per day, R = 10s means 8,640 refresh cycles/day on an open tab, mostly with no new run. Alerting on expected cadence and refreshing manually when investigating is usually more sensible.

## 24. Monitoring Queues and Scheduled Jobs

A queue can have frequently changing depth while oldest-message age climbs steadily even with no new messages.

### 24.1. Queue Depth

~~~promql
sum by (queue) (
  app_queue_messages_ready{env="prod"}
)
~~~

If the exporter scrapes every 30s, a 5s refresh does not capture a fresh depth snapshot every 5s. Choose R based on queue SLA and sample cadence.

### 24.2. Oldest-Message Age

~~~promql
max by (queue) (
  app_queue_oldest_message_age_seconds{env="prod"}
)
~~~

If the age gauge is computed by the exporter at scrape time, it updates with S; fast chart refreshes between scrapes still hold the previous value. If the query computes age from a timestamp using `time()`, the value can rise between samples—distinguish the two patterns.

### 24.3. Scheduled-Job Freshness

~~~promql
time()
-
app_scheduled_job_last_success_timestamp_seconds{env="prod"}
~~~

The computed age can increase on every refresh even though the job has not run. Scheduler freshness alerts must follow expected cadence and grace period, **not** dashboard refresh seconds.

### 24.4. Warning Thresholds and Refresh

Thresholds change panel colors when query results cross a boundary. They do not wake up the browser or send alerts without a separate alert rule. Too slow an R can delay color updates, but it does not replace an alerting system.

## 25. Refresh and Alerting Mechanisms

Grafana-managed alert rules and Prometheus alerting/recording rules have **evaluation schedules independent** of dashboard Auto refresh.

### 25.1. Common Mistake

“Setting dashboard refresh to 5s makes alerts fire every 5s”—**incorrect**. The alerting engine runs on its own interval, rule group, and pending period.

### 25.2. Consequences During Investigation

- An alert may be firing while the dashboard has not refreshed yet.
- A dashboard may show a change before the alert's pending period finishes.
- An alert may be delayed by ingest/rule evaluation/notification pipelines even if the dashboard refreshes fast.
- Delayed source data affects both dashboards and alerts if they share the same backend.

### 25.3. End-to-End Testing Is Required

If the requirement is “detect and notify errors in under two minutes,” measure event-to-alert-notification latency. Choosing R only addresses **an open screen**.

## 26. Auto Interval, Live Updates, and Browser Behavior

### 26.1. Auto Is Not an AI Guessing Backend Latency

Grafana Auto interval selects a value based on time range and browser width per UI documentation. It does not directly read Loki or Tempo percentile ingestion lag to decide.

### 26.2. Refresh Live Dashboards

Some versions include **Refresh live dashboards** to continuously update panels when the time range includes now. This setting can affect re-renders/tooltips. Do not assume every datasource emits live streams; verify behavior on the specific instance and plugin.

### 26.3. Streaming Differs from Polling

Push/live/streaming mechanisms (where supported by the environment) differ from repeated polling by R. If sub-second or few-second visibility is genuinely mandatory, evaluate end-to-end telemetry and streaming infrastructure rather than simply lowering R.

### 26.4. Background Tabs, Devices, Screens

Browsers may throttle timers in background tabs or under battery-saver modes. Kiosk dashboards must be tested in their actual operating environment. Never treat the UI display schedule as a hard real-time SLA.

## 27. Query Caching and Unchanged Data

Caching can improve performance when queries match and TTLs are suitable, but it does not make high-frequency refresh free.

### 27.1. When Caching Helps

- Many dashboards/viewers run identical queries.
- Time ranges are rounded/shared.
- Datasource/backend supports configured caching.
- Historical data changes little.

### 27.2. When Caching Is Ineffective

- Each viewer has different variables/time ranges.
- Queries have a constantly shifting `now` boundary.
- Results are huge or cardinality is high.
- TTL is too short.
- Log/trace search queries have highly varied keys/parameters.

### 27.3. Caching Can Delay Visibility of New Data

Depending on cache policy, an identical query can return a prior result. Choosing a short R alongside a long cache TTL may not reduce visible latency. Measure actual data freshness in the output.

### 27.4. Do Not Use Cache to Hide Expensive Queries

Also reduce panel count, series cardinality, range, and query complexity. Caching is a complementary technique, not a substitute for query design.

## 28. Dashboard JSON Configuration and Provisioning

In a Classic dashboard JSON, the `refresh` field can store the auto-refresh interval:

~~~json
{
  "uid": "checkout-ops",
  "title": "Checkout Operations",
  "refresh": "1m",
  "time": {
    "from": "now-1h",
    "to": "now"
  },
  "timepicker": {
    "refresh_intervals": [
      "30s",
      "1m",
      "5m",
      "15m"
    ]
  }
}
~~~

This snippet illustrates **how to read field meanings**, not a complete standalone importable JSON. Dashboard models and time settings differ across V1/V2 Resources; do not force `refresh` into every schema at the same path.

### 28.1. Distinguish Two Configuration Places

- Dashboard JSON: selected period and per-dashboard option list, depending on the model.
- Grafana server: `min_refresh_interval` is the global policy floor.

### 28.2. Provisioning and Source of Truth

Dashboards provisioned from Git/files can overwrite UI edits on the next sync. To change R durably, edit the artifact managed by the organization, review, and deploy. Do not merely change the dashboard dropdown while provisioning code reverts it.

### 28.3. Keep Environments Consistent

Do not test with a 5s refresh in staging and carry it blindly to production if production has more viewers, remote-write latency, or different datasources. R is an operational choice per environment and workload, not an immutable property of a template JSON.

## 29. Practical Process for Choosing R

You can use a 10-step workflow when designing or reviewing a dashboard:

1. State the purpose clearly: on-call, NOC, incident, batch, or historical.
2. State the requirement for “maximum acceptable lag for useful new data.”
3. Measure or verify S / effective event frequency for each source.
4. Measure L across the pipeline under normal and peak load.
5. Check dashboard T, D, variables, and query step Δ.
6. Inspect Q, bytes/rows/series, and error rates.
7. Estimate query load by viewers and target count.
8. Pick an initial trial R within budget.
9. Verify event-to-visible latency and browser/query load.
10. Document the decision, owner, review date, and triggers for change.

### 29.1. Decision Record

~~~text
Dashboard:
Owner:
Purpose:
Default time range:
Source: Prometheus / Loki / Tempo / Mixed
Scrape cadence (if applicable):
Ingest lag p50/p95:
Query duration p50/p95:
Expected N viewers:
N panels / N query targets:
On-call freshness budget:
Now delay D:
Proposed auto-refresh R:
Estimated queries/minute:
Event-to-visible test result:
Decision and review schedule:
~~~

### 29.2. When Should R Be Changed?

- Traffic or viewer count rises sharply.
- Backend/query workload changes.
- Scrape/ingest pipeline cadence increases or decreases.
- Dashboard shifts from on-call to historical reporting.
- Queries become heavier after adding histograms/labels.
- Users report stale data or browser lag.
- Organization `min_refresh_interval` policy changes.

## 30. Lab Exercise A — Comparing R with Scrape Interval

**Objective:** Observe that refreshing faster than scraping typically does not produce extra samples.

### 30.1. Setup

Have a demo Prometheus with a ~30s scrape target or equivalent test metric. Use an authorized lab environment only.

### 30.2. Execution

1. Create a Time series for `up{job="demo"}` or a periodically scraped gauge metric.
2. Set time range to Last 15m.
3. Record actual scrape interval and Prometheus datasource Scrape interval.
4. Set R = 5s if permitted by lab/server policy.
5. Over 2 minutes, record the number of refreshes and the number of genuinely new sample timestamps.
6. Repeat with R = 30s, keeping the same time range/panel.
7. Compare visible freshness and query count.
8. Reset R to Off or the lab standard.
9. Do not conclude from the chart shifting right that a new sample arrived.

**Pass Criterion:** Learner proves that **refresh count is not sample collection count**.

## 31. Lab Exercise B — Measuring Load with Multiple Panels

**Objective:** Estimate load by R and verify with Query Inspector.

### 31.1. Scenario

A hypothetical dashboard has:
- 12 panels.
- 2 query targets/panel.
- 5 concurrent viewers.

### 31.2. Calculation

- R = 10s: `12 × 2 × 5 × (60/10) = 720` target-query evaluations/minute per model.
- R = 60s: `12 × 2 × 5 × (60/60) = 120` evaluations/minute.
- Ratio: 6×.

### 31.3. Execution

1. Count actual panels and query targets.
2. Record peak-hour viewers if permitted.
3. Calculate both refresh scenarios.
4. Open Query Inspector to record Q, rows/series, and query size.
5. Evaluate caching/variable/annotation effects.
6. Test in the lab if safe load simulation is available.
7. Select R within backend budget.
8. Note model limitations; avoid claiming exact precision.

**Pass Criterion:** Distinguish query-count estimate from measured backend load and explain why raising R from 10s to 60s reduces query evaluations.

## 32. Lab Exercise C — Diagnosing Late-Appearing Logs

**Objective:** Separate Loki ingestion lag from dashboard refresh lag.

### 32.1. Scenario

A hypothetical log has:
- Event time = 12:00:00.
- Queryable time in Loki = 12:01:10.
- Dashboard R = 10s.

### 32.2. Questions

1. At 12:00:30, does lowering R to 1s make the log appear?
2. After 12:01:10, how much extra wait can R introduce?
3. If visibility is still delayed by several minutes, what else should be checked?

### 32.3. Procedure

1. Generate an authorized test log event.
2. Record the event timestamp.
3. Check in Loki Explore when it becomes queryable at the backend.
4. Open the dashboard and record when the log first appears.
5. Compare the three timestamps: event, queryable, visible.
6. Check time range, timezone, and query direction.
7. Choose R based on actual lag rather than “refreshing super fast.”
8. Turn off auto-refresh after the lab.

**Hint:** R can add up to nearly one cycle of wait after queryability under steady refresh; there is no real-time guarantee when browser/backend are slow.

## 33. Lab Exercise D — Diagnosing Tempo and Sampling

**Objective:** Avoid confusing a missing trace with a dashboard bug.

1. Generate a demo trace with a lab-shareable trace ID.
2. Record when the request completes.
3. Confirm whether the Collector sent spans and check sampling policy.
4. Use Tempo Explore to look up the trace by ID.
5. If not visible yet, wait per measured pipeline ingestion; do not spam high-frequency queries.
6. Once queryable, record the timestamp.
7. Compare with the dashboard panel/trace link.
8. If the trace does not exist due to sampling policy, describe why refreshing cannot resolve it.
9. Verify the data link preserves the correct service and time range.

**Pass Criterion:** Learner identifies **sampling, export lag, queryability, and display refresh** as four separate issues.

## 34. Lab Exercise E — Now Delay and Range Window

**Objective:** Compare right-edge dashboard behavior when trailing data is incomplete.

1. Use demo metrics scraped at a known S.
2. Create a request rate panel:

~~~promql
sum by (service) (
  rate(http_requests_total{env="demo"}[$__rate_interval])
)
~~~

3. Set T = Last 15m, R = 30s.
4. Record the newest data point and query step.
5. Test Now delay = 0 and observe any trailing null/gap if present.
6. Test Now delay = 1m in the lab and observe the shifted end time.
7. Inspect the actual interpolated `$__rate_interval` value in Query Inspector.
8. Compare present data with truly newest data.
9. Distinguish whether Now delay “smooths out an incomplete edge” or hides fresh actionable data.
10. Restore the dashboard to its initial configuration.

**Pass Criterion:** Do not treat Now delay as a way to speed up ingestion; understand why it shifts the right edge of the chart back.

## 35. Synthesis Scenario: Checkout Alert Arrives Before Dashboard

### 35.1. Observation

The checkout team just deployed. An alert fires at 14:02:00 for rising error ratio. On-call opens the dashboard:
- Metrics panel has fresh data up to 14:00:50.
- Logs panel shows errors only up to 14:00:15.
- Trace search finds no trace for a request occurring at 14:01:30.
- Dashboard has R = 5m and Now delay = 1m.

### 35.2. Mistakes to Avoid

- Concluding the alert is false merely because the dashboard has not shown the data yet.
- Switching all panels down to R = 5s without measuring the pipeline.
- Assuming Loki and Tempo have the same latency as Prometheus.
- Labeling it “No traces exist” before checking sampling or export lag.

### 35.3. Investigation Procedure

1. Confirm alert evaluation time and source query.
2. Check dashboard time range/Now delay.
3. Trigger one manual refresh and note query timestamp.
4. Use Prometheus Explore to check the newest sample.
5. Use Loki Explore to verify event time and ingest queryability.
6. Use Tempo TraceQL/trace ID to check whether spans reached the backend.
7. Inspect Query Inspector Q/errors for each panel.
8. If the backend already has data while UI lags, consider R = 30s/1m for the on-call dashboard.
9. If the backend lags, prioritize fixing the collection/ingest pipeline.
10. Keep alert rules independent, and update the runbook documenting each signal's latency.

### 35.4. Conclusion

A very short R does not guarantee Prometheus, Loki, and Tempo show new data simultaneously. Incident needs must be served by **freshness observability**, **query performance**, and **independent alerting**, not just a refresh dropdown.

## 36. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Verification Direction |
|---|---|---|
| 5s refresh yet chart only gets new samples every 30s | Prometheus S = 30s | Check sample timestamps, scrape config |
| Error ratio changes between refreshes while counter has not risen | Sliding range window/evaluation | Check `rate()` and query time |
| New data appears one minute late | Remote write/ingest lag | Measure event-to-queryable |
| Grafana disallows selecting 1s | `min_refresh_interval`/policy | Check server config |
| Auto interval differs from fixed 30s | Auto depends on range/width | Choose explicit interval if needed |
| Query `rate()[10s]` returns No data | S larger than W | Use `$__rate_interval` / fix W |
| Dashboard very slow with many viewers | Query load scales with viewers/R | Compute cost and measure Q |
| Panel times out on continuous refresh | Heavy query or backend overload | Optimize query/increase R |
| Old Loki logs appear late | Delayed ingestion, old event timestamp | Compare event vs. queryable |
| Tempo trace missing despite rapid refresh | Sampling or export/index delay | Check pipeline and trace ID |
| Panel appears healthy while service fails | Not refreshing, mis-mapped No data, or time shift | Check T/R/D/last sample |
| Chart line missing trailing point | Lag, query step, or now boundary | Check Now delay/S/L/Δ |
| Graph bridges across missed scrapes | Connect null values | Display gap appropriately |
| Dashboard shows No data yet Prometheus has metric | Wrong variable/label/UID/time range | Query Inspector/Explore |
| Query repeatedly sends identical data | R smaller than cadence/caching | Increase R or fix query |
| TV dashboard lags | Many series, render/query cost | Reduce panels/cardinality, increase R |
| 30-day report still refreshes every 5s | Misaligned R for purpose | Switch to Off/manual |
| Alert firing while dashboard unchanged | Independent evaluation or dashboard lag | Compare alert vs. scrape/refresh |
| Now delay = 2m hides new data | D too large | Lower or remove D after verification |
| UTC/local time off by hours | Timezone/clock skew | Check timestamps/timezone/NTP |
| JSON edited R yet UI reverts | Provisioning/Git Sync overwrites | Edit source of truth |
| Grafana backend queries fast yet UI lags | Rendering/browser load | Check series count/DOM/panels |
| Query Inspector shows huge rows | High cardinality or long time range | Aggregate/filter/reduce returned data |
| No data only on logs panel | Loki source/label/tenant/ingest lag | Test Loki separately |
| Absolute time range still refreshes | Auto still enabled in UI/config | Turn Off if live/backfill not needed |
| No new samples seen after ingestion finished | Cache TTL, query range, or step | Check cache/query parameters |

### 36.1. Priority Troubleshooting Order

1. **Is data being generated?**
2. **Is it queryable in the backend yet?**
3. **Are dashboard queries using the right source, time range, labels, and units?**
4. **Is refresh occurring, and is it fast enough for the budget?**
5. **Are queries and rendering overloaded?**
6. **Is alerting operating independently?**

Resolving in this order avoids optimizing the wrong layer.

## 37. Self-Check Questions

**Q1.** How do R and S differ?

**Q2.** Does S = 30s and R = 5s guarantee a new sample every 5s?

**Q3.** If data ingestion lags by 90s, can a 1s refresh make an event queryable at second 10?

**Q4.** What is query step Δ, and how does it differ from R?

**Q5.** What duration does `[5m]` in `rate(counter[5m])` represent?

**Q6.** From what inputs is `$__rate_interval` calculated?

**Q7.** Why can `rate(counter[10s])` return No data when S = 30s?

**Q8.** Why does `time() - last_success` change even when the scheduled job has not run again?

**Q9.** Does Grafana's Auto interval directly rely on Loki ingestion lag?

**Q10.** What does Now delay = 1m help with, and what are its side effects?

**Q11.** What risk arises when query p95 = 20s and R = 10s?

**Q12.** What variables appear in the query evaluations/min estimation formula?

**Q13.** Why does query count alone fail to capture full backend cost?

**Q14.** Should a weekly dashboard auto-refresh every 5s?

**Q15.** In Explore, how do you recognize a query returning No data due to an overly small rate window?

**Q16.** How do event time and queryable time differ in Loki?

**Q17.** Why might a missing trace be unrelated to refresh?

**Q18.** Why can an alert fire before a dashboard displays the error?

**Q19.** Does merely increasing R (slowing refresh) solve backend ingestion delay?

**Q20.** When choosing R, why measure actual event-to-visible latency instead of summing stage p95 values?

### Suggested Answers

1. R is how often Grafana asks again; S is how often Prometheus collects.
2. No; multiple refreshes reuse the old sample.
3. No; the event is not yet queryable in the backend.
4. Δ is output sample spacing based on query/range/width, not refresh cadence.
5. W = 5 minutes of lookback history to compute rate at each evaluation.
6. `$__interval` and scrape interval/Min step; formula `max(Δ+S, 4S)`.
7. Insufficient samples within 10s to estimate rate.
8. `time()` advances whenever the query is re-evaluated.
9. No; Auto mainly follows range and browser width.
10. Shifts `now` back to avoid incomplete trailing data, but can hide fresh signals.
11. Queries may not finish before the next refresh, increasing load/cancellations.
12. Viewers, panels, targets/panel, and `60/R`.
13. Queries vary in cost and Grafana/backends involve caching and batching/fan-out.
14. Usually no; Off/manual is appropriate for long ranges.
15. Check Query Inspector, interpolated range window, and real sample cadence.
16. Event time is when the log occurred; queryable time is when Loki has ingested enough to query it.
17. The span may have been dropped by sampling or not yet exported/indexed.
18. Alert evaluation is independent of browser refresh schedules and ingestion paths may differ.
19. No; it only reduces query load without fixing the pipeline.
20. A sum of stage percentiles does not automatically equal the end-to-end percentile, and stages have dependencies.

## 38. Pre-Release Dashboard Checklist

- [ ] I know whether the dashboard serves live, incident, batch, or historical monitoring.
- [ ] I clearly recorded the freshness budget needed by on-call.
- [ ] I confirmed the real scrape interval rather than inferring from R.
- [ ] I measured Prometheus/Loki/Tempo ingestion lag where possible.
- [ ] I distinguish event timestamp, sample timestamp, and queryable time.
- [ ] I know query duration Q and p95 at typical time ranges.
- [ ] I do not confuse refresh with query step Δ.
- [ ] I do not confuse refresh with range window W.
- [ ] PromQL `rate()` uses a window with enough samples; `$__rate_interval` is appropriate.
- [ ] Prometheus datasource Scrape interval/Min step matches the backend.
- [ ] I checked time range T and panel time overrides.
- [ ] I checked Now delay D and the implications of shifting `now`.
- [ ] Auto refresh is enabled only where genuinely needed.
- [ ] Custom intervals do not violate min-refresh policy.
- [ ] I estimated query load by panels/targets/viewers/R.
- [ ] I have a plan to control TV/kiosk and multi-viewer dashboards.
- [ ] I checked cache/query batching instead of assuming queries are free.
- [ ] I measured returned rows/series/bytes and browser render overhead.
- [ ] I distinguish zero, No data, stale, and delayed ingestion.
- [ ] I do not use color/value mapping to hide missing telemetry.
- [ ] Loki ingest lag and event time were checked separately.
- [ ] Tempo sampling/export/index lag were checked separately.
- [ ] Multi-signal dashboards do not assume equal latency across all sources.
- [ ] Query Inspector and Explore verified target data.
- [ ] Alert evaluation and pending periods are configured independently.
- [ ] I tested multiple R values and recorded actual benefit/cost.
- [ ] Dashboard JSON/provisioning contains the proper refresh options.
- [ ] I tested with a Viewer account and realistic time ranges.
- [ ] I saved and reopened the dashboard; not overwritten by source of truth.
- [ ] The R decision has an owner and review schedule when workload changes.

## 39. Official References

The following Grafana docs serve as references for UI and mechanics; cross-check against your deployed version:

1. **Use dashboards:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/use-dashboards/ — Refresh dashboard, Auto refresh, Auto interval by time range and browser width.
2. **Modify dashboard settings:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/modify-dashboard-settings/ — Auto refresh options, Now delay, and Refresh live dashboards.
3. **Configure Grafana (`[dashboards] min_refresh_interval`):** https://grafana.com/docs/grafana/latest/setup-grafana/configure-grafana/ — server-level auto-refresh limit, current default 5s.
4. **Troubleshoot dashboards:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/troubleshoot-dashboards/ — avoiding overly frequent refreshes and handling performance issues.
5. **Prometheus template variables:** https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/ — `$__rate_interval`, `$__interval`, scrape interval, and Min step.
6. **Prometheus query editor:** https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/ — Query options, Min step, and legend.
7. **Prometheus troubleshooting:** https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/ — wrong scrape interval and rate queries returning No data.
8. **Panel Inspector:** https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/ — Stats, request/response, errors.
9. **Explore Query inspector:** https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/ — measuring query duration and inspecting raw requests.
10. **Dashboard JSON model:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/view-dashboard-json-model/ — `refresh`, `time`, and `timepicker` fields in the corresponding model.

Do not treat example intervals in this lesson as defaults or official SLAs for every Grafana instance. Versions, plugins, editions, and backend configurations may vary.

## 40. Key Takeaways

**The refresh interval only controls how often Grafana actively updates its view, not when telemetry is generated, scraped, ingested, or indexed.** Prometheus must be read with scrape interval and rate windows in mind; Loki requires distinguishing event time from ingestion delay; Tempo requires accounting for span export, sampling, and search/index latency. Query step, range window, Now delay, and alert evaluation are separate settings and must never be lumped together as “dashboard refresh.”

**The best interval is one that brings useful new information at an acceptable cost.** Shortening R only trims the wait between when data becomes queryable and when the dashboard asks again; if the backend does not have data yet, polling continuously mostly adds load. For historical/batch dashboards, Off or long intervals are typically best; for on-call/incidents, test 30s–1m or faster when backed by evidence and backend capacity.

**Measure first, decide second.** Record S/L/Q, time range, panel/target count, and viewer count; use Explore and Query Inspector to measure data freshness, query duration, and load. Test event-to-visible latency rather than merely watching whether the chart “moves.” Finally, keep alerting independent and document the setting's purpose/owner: a trustworthy dashboard is **fresh enough for decisions, light enough to operate, and clear enough never to mask data latency**.
