# Role of Min Interval, Min Step, and Data Source Limits

> **Chapter:** Time and Resolution  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Context:** Grafana queries metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. This lesson focuses on how **Min interval**, **Min step**, and per-data-source limits affect point counts, calculation windows, query cost, and incident visibility in Explore and dashboard panels.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **scrape interval**, **query step**, **data grouping interval**, **function window**, and **refresh interval**.
2. Explain how Grafana’s **Min interval** sets a floor for panel-calculated intervals and variables like **`$__interval`**, without changing raw collection cadence.
3. Explain how Prometheus data source/query **Min step** sets a floor for range query evaluation steps and interacts with **`$__rate_interval`** calculation.
4. Recognize differences among **Max data points**, **Min interval**, **Min step**, and backend-enforced limits.
5. Choose appropriate resolution between a 30-day overview dashboard and investigating a 30-second spike.
6. Read **Query Inspector** to verify step, query duration, series/point counts, errors, and backend limit effects.
7. Apply equivalent principles to Loki LogQL, Tempo TraceQL, and other data sources without assuming identical behavior.
8. Propose fixes when panels are slow, sparse, noisy, empty, or miss anomalies.

**Central question:** “At what level of detail does this chart represent data, is that boundary enforced in Grafana or at the data source, and is that detail sufficient for operational decisions?”

## 2. Five Clocks Commonly Lumped Together as “Interval”

Observability stacks involve several distinct cadences. Treating them as one leads you to adjust the wrong knob while the chart remains broken.

| Term | Where set | Meaning | Example |
|---|---|---|---|
| **Scrape interval** | Prometheus / job collection config | How often Prometheus polls samples from targets | 15 seconds |
| **Query step** | Sent by Grafana to backend range API | Spacing between expression evaluation timestamps in results | 30 seconds |
| **Min interval** | Grafana panel Query options, per data source | Minimum floor for auto-calculated interval/grouping, often affecting **`$__interval`** | 1 minute |
| **Range window** | Query expression | Lookback span of raw samples used per evaluation, e.g. **rate(counter[5m])** | 5 minutes |
| **Refresh interval** | Dashboard / browser | How often Grafana re-runs queries | 30 seconds |

There is also **Min step**, used specifically by Grafana with Prometheus to constrain query step and feed into rate-window calculation; alongside **backend query limits** such as timeouts, max series, max samples, max log lines, or retention.

For example, suppose an app is scraped every 15 seconds, a dashboard refreshes every 10 seconds, Grafana queries at 1-minute step, and PromQL uses a 5-minute rate window. The system **does not** collect fresh samples every 10 seconds just because the browser refreshes faster, nor does it use the entire dashboard range for `rate`.

~~~text
Exporter /metrics      : ●──15s──●──15s──●──15s──●──15s──●
Prometheus TSDB         : stores raw samples from successful scrapes
Grafana range query     :     x────30s────x────30s────x
PromQL rate(...[5m])    : at each x, computed from samples ~5m prior
Browser refresh         : re-runs the query on the chosen refresh schedule
~~~

**Principle:** Increasing query resolution cannot manufacture events the system never measured; lowering resolution can hide details of events that were measured.

## 3. What Is Min Interval in Grafana?

**Min interval** is a setting in a Grafana panel’s **Query options**, typically acting as a **lower bound** on automatically computed intervals, especially where expressions use **`$__interval`** or **`$__interval_ms`**.

Grafana usually computes interval from:

- Length of the displayed **time range**.
- Target point count, tied to panel width and **Max data points**.
- Other resolution constraints, including **Min interval** and data source rules.
- Plugin rounding or timestamp alignment rules.

Conceptually, letting **R** be time range length and **N** be target point count, the raw interval scales around **R/N**. Grafana rounds to clean steps; do not treat that division as an exact implementation formula across every version.

### 3.1. Example: Zoomed-In Panel

Suppose:

- Time range = **30 minutes** = 1,800 seconds.
- Target points = **600**.
- Initial estimate = **3 seconds/point**.
- **Min interval = 30 seconds**.

If the plugin applies Min interval to **`$__interval`**, the final value generally **will not drop below 30 seconds**, even though raw division suggests 3 seconds. Rounding/alignment may push the actual interval slightly higher.

This helps when queries aggregate over dynamic windows:

~~~promql
avg_over_time(
  service_queue_depth{service="checkout", env="prod"}[$__interval]
)
~~~

This computes, at each evaluation timestamp, the mean queue depth across samples in the **dynamic window**. When Min interval prevents the window from shrinking below 30 seconds, the query becomes less sensitive to few-second jitter.

**Important note:** Min interval affects **the window/interval passed into expressions** via relevant macros, or the grouping interval used by the data source; it is **not automatically a hard cap on raw samples** and **not a scraper configuration**.

### 3.2. When Should Min Interval Be Used?

- Source telemetry only exists at ~1-minute granularity, yet zooming in makes Grafana compute overly tiny grouping intervals.
- SQL/InfluxDB or time-grouped queries generate too many empty buckets when zoomed in.
- You want steadier grouping across panels with small point budgets.
- The backend has a natural sampling/recording cadence, and a floor avoids requesting pointless sub-interval buckets.

**Do not** crank Min interval up just to make every chart look “smooth”: brief spikes get averaged away. During short-incident triage, verify resolution matches event duration.

### 3.3. What Does Min Interval NOT Do?

Min interval **does not**:

1. Force Prometheus to scrape faster or slower.
2. Alter backend retention or stored granularity.
3. Replace choosing **`[5m]`** or **`$__rate_interval`** intentionally.
4. Guarantee identical query steps across all panels, since each data source and query can apply separate rules.
5. Guarantee complete data when a time range exceeds query/retention limits.

In Grafana, exact field names and UI locations vary by version and plugin; always verify the **actual query sent** rather than trusting UI labels alone.

## 4. What Is Prometheus Min Step?

**Min step** is a Prometheus data source / query setting controlling the **minimum step** for range queries. In Prometheus, **step** is the spacing between timestamps at which an expression is evaluated.

Suppose Grafana sends:

~~~text
start = 10:00:00
end   = 11:00:00
step  = 60s
query = up{job="prometheus"}
~~~

Prometheus evaluates the expression at 60-second intervals (where valid data exists)—it **does not scrape** every 60 seconds. Scraping may still run every 15 seconds.

If **Min step = 60s**, the actual evaluation step Grafana picks for that query normally will not fall below 60 seconds. However, final query step also depends on Max data points, time range, alignment, and Grafana/Prometheus plugin version.

### 4.1. Aligning Min Step with Collection Cadence

When Prometheus scrapes every **15 seconds**, matching **Min step** to that cadence avoids polling finer than source data supports. Raising Min step to **5 minutes** on a panel investigating a 30-second outage, however, risks stepping right over the spike.

**Min step is not a scrape interval control either.** If a Prometheus job actually scrapes every 60 seconds, setting Min step = 5 seconds cannot create samples between scrapes.

### 4.2. How Do Min Step and Min Interval Differ?

| Question | Min interval | Min step |
|---|---|---|
| Common scope | Grafana Query options; plugin-dependent | More specific to Prometheus query/data source |
| What does it constrain? | Auto-calculated interval or grouping; affects **`$__interval`** | Lowest evaluation step for Prometheus range queries |
| Relation to PromQL rate? | Changes expression only if **`$__interval`** is directly used | Can serve as reference **scrape interval** when computing **`$__rate_interval`** |
| Changes actual scrape interval? | No | No |
| Changes stored data? | No | No |
| Risk if too large | Coarsens buckets, hides variations | Sparse evaluation points, misses spikes |
| Risk if too small | Too many buckets, sample-starved windows | Extra evaluations adding no info, heavier queries |

How Min step is configured per query or in Query options varies by Grafana version. Verify directly in **Query Inspector** because plugins do not all interpret Min interval and Min step identically.

## 5. Max Data Points: Target Point Cap

**Max data points** is the target number of points per series Grafana aims for when calculating query resolution. It typically tracks panel pixel width, though it can be overridden explicitly.

Example:

| Time range | Max data points | Preliminary interval R/N |
|---|---:|---:|
| 15 minutes (900 s) | 300 | 3 s |
| 1 hour (3,600 s) | 600 | 6 s |
| 6 hours (21,600 s) | 600 | 36 s |
| 24 hours (86,400 s) | 600 | 144 s |
| 7 days (604,800 s) | 600 | 1,008 s (~16.8 m) |

These divisions illustrate **scaling trends**; Grafana applies rounding, interval floors, alignment, and data source rules before issuing queries.

### 5.1. Max Data Points vs. Backend Limits

Setting **Max data points = 600** does not mean the backend returns exactly 600 total points:

- With **100 series**, each series can hold hundreds of points—tens of thousands of samples total.
- Backends or plugins can return fewer points when data is absent.
- **Instant** queries follow different semantics from range queries.
- After receiving data, Grafana may run transformations or rendering caps.
- A backend can reject queries under server-side limits even when Max data points is small.

**Cost check:** with 1,000 series at 601 points each, the response holds ~**601,000 points** before overhead. Looking solely at “600” in the UI underestimates true load.

### 5.2. Do Not Optimize Point Counts at the Expense of Statistical Meaning

Ask: **“Does this resolution capture the signal needed to decide?”** A 30-day SLO dashboard can tolerate large steps; an incident dashboard needing to spot 30-second spikes must keep resolution and calculation windows small enough.

When smoothing is desired, separate:

- **Fewer evaluations:** increase query step.
- **Smoother expression:** widen **`rate()`**, **`avg_over_time()`**, or aggregation windows.
- **Coarser storage:** backend downsampling / retention tiers.

Each choice acts differently and cannot be swapped arbitrarily.

## 6. `$__interval`, `$__rate_interval`, and Scrape Cadence

In the Prometheus data source, two key variables serve different goals:

- **`$__interval`** typically represents the interval Grafana derives from range, panel width, and interval settings.
- **`$__rate_interval`** is the window Grafana computes specifically for **`rate()`** or **`increase()`** on Prometheus counters.

### 6.1. Why Not Always Use `rate(counter[$__interval])`?

When a panel is narrow or zoomed in, **`$__interval`** can drop well below the scrape interval. With **`rate(counter[10s])`** on a 15-second scrape, windows frequently lack **two samples** needed for a valid slope. Results turn blank or jittery.

Problem-prone query:

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", env="prod"
  }[$__interval])
)
~~~

More suitable pattern on many Prometheus dashboards:

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", env="prod"
  }[$__rate_interval])
)
~~~

In Grafana, **`$__rate_interval`** for Prometheus is commonly described as:

~~~text
$__rate_interval =
  max($__interval + scrape_interval, 4 × scrape_interval)
~~~

Here, **reference scrape_interval** comes from the query’s **Min step** if set, otherwise from the Prometheus data source’s scrape interval setting. Because this is the value **Grafana uses to compute the macro**, it must match the real collection cadence of the queried target.

**Panel Min interval should not be treated as a substitute for scrape interval in `$__rate_interval`.** Never raise Min interval thinking it fixes rate windows. Inspect the interpolated query and actual requests; exact interpolation rules vary by data source version.

### 6.2. Rate Window Calculation Example

Suppose:

- Actual scrape: **15s**.
- Grafana reference scrape interval: **15s**.
- Computed interval input: **30s**.

Then:

~~~text
max(30s + 15s, 4 × 15s)
= max(45s, 60s)
= 60s
~~~

The rate window stays at least **60 seconds** to retain enough samples and avoid gaps between scrapes.

If someone sets **Min step = 60s** even though the target scrapes every 15s, Grafana treats 60s as the reference cadence:

~~~text
max(30s + 60s, 4 × 60s)
= max(90s, 240s)
= 240s
~~~

This can **smooth rates across four minutes**, masking short shifts. Thus Min step influences more than Time series point counts—it can widen **`rate()`** windows when using `$__rate_interval`.

### 6.3. When to Use a Fixed Rate Window?

If on-call teams require a **consistent 5-minute window** across panels and alerts, write:

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", env="prod"
  }[5m])
)
~~~

Benefit: identical rate definition regardless of panel width or dashboard time range.

Limitation: a fixed 5m window averages out 10–20 second spikes, and newly started targets running for only a couple minutes may lack enough samples. State **5m rate** clearly in the panel title/description.

### 6.4. When Scrape Intervals Differ Across Jobs

One Prometheus server may scrape **job A every 15s** and **job B every 60s**. Yet a Grafana data source usually holds one global scrape interval setting, while query Min step is per-query.

Consequences:

- Querying job B with a 15s assumed scrape can produce windows too short and starved of samples.
- Setting Min step = 60s on job A over-smooths and coarsens points.
- Combining A and B in one expression requires checking alignment, lag, and safe window sizing.

**Solution:** know each target’s real scrape config; pick an appropriate Min step / rate window per query, or separate panels/queries with tailored resolution. Never rely on one global default blindly across jobs.

## 7. Hands-On Understanding of Query Step with Prometheus

Suppose Grafana connects to Prometheus scraping target **prometheus**.

Query:

~~~promql
up{job="prometheus"}
~~~

In a **Range query**, the expression is evaluated repeatedly by step. If the target is healthy, the line sits at 1; that does not mean a scrape happened at every pixel.

### 7.1. When Step Is Too Small

Prometheus scrapes every **15s**, while query step is **1s**:

- Grafana/Prometheus evaluates tightly spaced points.
- Repeated evaluations reuse the same latest scraped sample.
- Response payload and evaluation work grow.
- **True measurement resolution** stays fixed at scrape cadence.

Unless specifically required, a 1s step here adds load without useful observability signal.

### 7.2. When Step Is Too Large

Prometheus scrapes every **15s**, while query step is **5 minutes**:

- Few points on the panel—fine for long-term trends.
- A 30-second gauge spike strictly between evaluation steps can vanish.
- Even with **`rate(counter[1m])`**, a brief spike can slip between evaluation windows.

For instance, an error burst from **10:02:00 to 10:02:30** evaluated at 10:00 and 10:05 with **`rate(...[1m])`** can miss the spike because the 10:05 evaluation inspects **10:04–10:05**.

### 7.3. Step Is Not Sampling or Retention

Which raw samples exist in Prometheus depends on scraping and ingestion. Grafana **cannot resurrect** missing raw samples by lowering Min step. Conversely, a large step can temporarily mask a spike even while full samples remain in the backend—narrowing the range and lowering step intentionally usually reveals it.

For long-term dashboards, also check retention, recording rules, and remote storage downsampling. Older historical data may no longer exist at raw granularity past retention; never promise second-level zoom into last month’s metrics unless verified.

## 8. How Min Interval, Min Step, and Rate Window Interact Differently

Think of the three choices independently:

~~~mermaid
flowchart TD
    A["Time range + Max data points"] --> B["Grafana Auto interval"]
    C["Panel Min interval"] --> B
    B --> D["$__interval / time grouping"]
    B --> E["Suggested range query step"]
    F["Prometheus Min step"] --> E
    F --> G["Reference scrape for $__rate_interval"]
    H["Data source scrape interval"] --> G
    D --> I["Macros in PromQL if used"]
    G --> J["$__rate_interval"]
    I --> K["Evaluated expression"]
    J --> K
    E --> L["Evaluation timestamps"]
    K --> M["Grafana rendered chart"]
    L --> M
~~~

This conceptual map shows relationships; exact interval math and Min step behavior depend on Grafana/plugin versions and must be confirmed via actual query requests.

| What you want to change | Setting to inspect first | What to verify |
|---|---|---|
| Fewer plotted points over 30 days | Max data points, interval/step | Does it hide spikes we must catch? |
| Prevent buckets smaller than 1 minute | Panel Min interval | Does the macro/grouping actually use it? |
| Prevent Prometheus range queries evaluating finer than 15s | Query Min step | Does the actual request carry the expected step? |
| Avoid rate sample starvation when zooming in | `$__rate_interval` or sensible fixed window | Does reference scrape interval match the target? |
| Catch a 30s spike | Step, calculation window, time range, raw retention | Does the source even have dense enough samples? |
| Cut excessive series count | Labels/aggregation/filters, recording rules | Did we drop groups needed for triage? |
| Reduce overall backend load | Step, time range, series, query complexity, cache | Series/sample counts, query latency, resource usage |

## 9. “Per-Source” Limits Must Be Understood Individually

Not every data source shares Prometheus’s **step** or interprets **Min interval** the same way. Limits originate from data shapes, plugins, and backend servers.

### 9.1. Prometheus / PromQL

Common constraints:

- **Scrape interval** and minimum samples needed by functions like `rate()`.
- **Staleness / lookback**: an instant query returns no series once no valid sample sits inside lookback; never equate that with 0.
- **Query timeout**, sample limits, CPU/RAM pressure, and storage limits.
- **Retention**: raw samples older than retention cannot be queried.
- **Series count / cardinality**: high-cardinality labels like user ID or request ID explode series counts.
- **Recording rules / downsampling**: speed up long queries while altering granularity and metric semantics.

**Min step** never raises Prometheus’s sample limit. Fewer points reduce work, yet expensive expressions or excessive series still hit server limits.

### 9.2. Loki / LogQL

Loki uses two main query types:

1. **Log stream queries:** return timestamped log lines.
2. **Metric queries from logs:** use `rate()`, `count_over_time()`, or aggregations to produce numeric series.

Example metric query:

~~~logql
sum(
  rate(
    {service_name="checkout", env="prod"}
    | json
    | level="error"
    [5m]
  )
)
~~~

When plotting a Time series from this query, evaluation range and resolution matter much like metric queries. Yet if you want **every log entry from a 10-minute outage**, what matters most are:

- Exact time range covering the outage.
- **Line limit**, sort direction, and pagination in the UI/API.
- Label filters, stream cardinality, and scanned log volume.
- Query length, timeout, volume/chunk scan, and retention limits configured on Loki/tenant.

A log query returning “first 1,000 lines” does not mean only 1,000 lines occurred in that range. **Raising panel Min interval does not fix missing logs caused by line limits.**

### 9.3. Tempo / TraceQL

Tempo stores traces/spans structured differently from metrics. Example slow-trace search:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

For trace search queries across a window, check:

- **Start/end** bounds covering the trace.
- **Search limit**, timeout, backend limits, retention window.
- **Sampling**: not every request is traced.
- Returned trace/span count and accurate service/resource attributes.
- For **TraceQL metrics**, step/resolution has separate version- and config-dependent behavior.

Do not assume Prometheus Min step applies automatically to Tempo trace searches. Sparse trace search results usually reflect search limits or sampling, not a large interval.

### 9.4. SQL / InfluxDB and Other Compatible Sources

SQL data sources often use **GROUP BY time bucket** via Grafana macros; time-series databases may enforce **retention policies**, **continuous aggregates**, or fixed downsampling. Min interval in those setups usually governs bucket size when macros are used.

Conceptual example (**not valid SQL syntax**):

~~~text
GROUP BY 1-minute buckets
  → average latency across rows inside each bucket

GROUP BY 1-hour buckets
  → average latency across 60 minutes, potentially masking a 30-second peak
~~~

Each plugin supports distinct macros and timezone rules. If a backend stores only 5-minute pre-aggregated buckets, setting Grafana interval to 5 seconds cannot reconstruct lost detail.

### 9.5. Cross-Source Comparison Table

| Source | Query target | Resolution limits to verify | Result limits to verify |
|---|---|---|---|
| Prometheus | Samples and PromQL expressions | Scrape, step, range window, staleness, retention | Series, samples, timeout |
| Loki logs | Log entries | Timestamp/ingestion, retention, time range | Line limit, query duration/volume, tenant limits |
| Loki metric queries | Series computed from logs | Range window, step, logs inside window | Series, query length, backend limits |
| Tempo search | Traces/spans | Trace timestamps, sampling, retention | Search limit, timeout, attributes |
| Tempo metrics (if supported) | Aggregated trace metrics | Feature-specific interval/step | Backend limits, sampling, cardinality |
| SQL / InfluxDB | Stored rows/points | Grouping bucket, precision, downsampling | Row limit, timeout, policy/retention |

**Rule:** Start from the data source’s semantics, then pick suitable Min interval / Min step—never assume “shrinking interval always gives more data.”

## 10. Common Traps Around Resolution and Limits

### 10.1. Smooth Panel Hides an Outage

An executive dashboard shows 30 days using ~30-minute steps and 30-minute averaging windows. Checkout fails for 90 seconds and recovers.

- With 30-minute averaging, the error spike is heavily diluted.
- With one gauge point every 30 minutes, the spike may fall completely between points.
- If the backend only keeps downsampled aggregates after some time, even zooming in later may not recover the spike.

**Fix:** keep long-range dashboards for trends/SLOs; for triage, switch to an incident dashboard with narrow time ranges, retained fine-grained samples, and appropriate step and rate windows.

### 10.2. Setting Min Interval to 1s on a 60s Scrape

Queries generate empty buckets or evaluate the same sample repeatedly. `rate()` over overly narrow windows fails to compute.

**Fix:** verify actual scrape cadence; use a wide enough rate window and sensible Min step. Lowering Min interval never improves raw sampling.

### 10.3. Setting Min Step to 5m to “Save Load” on Incident Panels

A 30-second error burst can slip between evaluation timestamps, especially with a 1-minute rate window. You query fewer points at the expense of missing spikes.

**Fix:** optimize labels/cardinality, narrow time ranges, and tune target point counts; preserve resolution aligned with the events you must detect.

### 10.4. Last Non-Null Masks Stale Data

A Stat panel using a Range query and **Last non-null** reducer can keep showing a 15-minute-old healthy sample after the pipeline stalled. Tweaking Min interval cannot fix stale samples.

**Fix:** inspect **sample timestamp**, target freshness, scrape health, and No data rules. Use Instant mode when the question asks for status at the end bound.

### 10.5. Loki Has Logs, Yet Panel Shows Only a Subset

A Loki query can hit its line limit. That has nothing to do with panel Min interval being too high.

**Fix:** check query line limit, label filters, narrow the time range, and inspect sort order/pagination. For counts, use log metric queries rather than counting returned UI lines.

### 10.6. Tempo Returns Very Few Traces

This is not caused by Prometheus Min step being too large. Likely culprits include missing instrumentation, aggressive sampling, collector/receiver failures, wrong search time range, search limits, or retention.

**Fix:** trace ingestion end-to-end, sampling rules, service attributes, and TraceQL search limits; for span metrics, check their own step/config separately.

## 11. Diagnosing with Query Inspector and Backend Evidence

Query Inspector is not only for previewing numbers; use it to confirm **what Grafana actually queried**.

### 11.1. Inspection Checklist for a Prometheus Panel

1. Open panel → **Edit** (or **Explore**) and select the Prometheus data source.
2. Record **time range**, panel size, and **Max data points**.
3. Check **Min interval** in Query options.
4. Check **Min step** if exposed in the Prometheus query editor.
5. Record the PromQL, especially **`[5m]`**, **`$__interval`**, **`$__rate_interval`**.
6. Open **Query Inspector** (or equivalent) to compare actual **step**, **start/end**, interpolated query, series/point counts, latency, and errors.
7. Change **only one** knob (Max data points, Min interval, or Min step), re-run, and record the actual difference.
8. Revert or keep the change once verified that the panel answers its operational question without overloading backends.

In some Grafana versions, Query Inspector shows internal Grafana request JSON / data frames rather than raw HTTP Prometheus URLs verbatim. What matters is tracing the **actual interval/step**, expanded variables, and returned results.

### 11.2. Suggested Comparison Log

| Parameter | Run A | Run B | Question to answer |
|---|---|---|---|
| Time range | 1 hour | 1 hour | Keep fixed for comparison |
| Max data points | 600 | 600 | Unchanged |
| Min interval | 15s | 60s | Did `$__interval` change? |
| Min step | 15s | 15s | How did Prometheus step behave? |
| PromQL | `rate(...[$__rate_interval])` | Same | Did the interpolated window change? |
| Points / series | From Inspector | From Inspector | Were points or key groups dropped? |
| Query duration | From Inspector | From Inspector | Is the load reduction worth the trade-off? |

During active incident triage, do not raise Min interval just to make graphs “prettier” before identifying spikes and meeting detection needs.

### 11.3. Symptom Triage Before Changing Settings

| Symptom | Hypothesis | Check first |
|---|---|---|
| Panel shows **No data** when zoomed in | Rate window too short; lacks two samples | Scrape interval, `$__rate_interval`, target health, range |
| Flat staircase / repeated identical values | Query step finer than raw sample cadence | Sample timestamps and sent step |
| Curve skips a spike | Step or aggregation window too coarse | Finer query, raw samples, retention |
| Query timeout | Too many series/points, heavy expression, backend cap | Inspector, metric cardinality, backend logs |
| Fewer series than expected | Filters, staleness, backend limits, label changes | Unfiltered query, target discovery, response |
| Fewer logs than expected | Loki line limit, wrong range, stream filter | Line limit, time range, labels |
| Trace missing despite metric spike | Sampling, ingestion lag, range, search limit | SDK/Collector, Tempo, attributes |
| Stat stays “healthy” while pipeline is dead | Last non-null / cached response | Sample timestamp, query mode, No data |

## 12. Lab: Verifying Changes to Min Interval and Min Step

### 12.1. Prerequisites

Assume your lab has Grafana connected to Prometheus, and Prometheus scrapes target **job="prometheus"** or equivalent. Use **`up`** because it exists in most setups; do not assume a `checkout` app is already instrumented.

If `job="prometheus"` does not exist, query **`up`** unfiltered first to discover real labels, then filter accordingly. If no Prometheus source or Inspector permission is available, document the lab limitation—never fabricate outputs.

### 12.2. Step 1 — Record Baseline Parameters

Open Explore or create a Time series panel with:

~~~promql
up{job="prometheus"}
~~~

Record:

- Time range **Last 1 hour**.
- Current **Max data points**.
- Panel **Min interval**.
- Prometheus query **Min step** (if present).
- Series count, point count, start/end/step, and query latency from Inspector.

`up=1` only proves Prometheus scraped that target at that sample; it does not prove all application functionality is healthy.

### 12.3. Step 2 — Change Only Min Interval

Keep expression, time range, Min step, and Max data points constant.

1. Set **Min interval = 15s** and re-run.
2. Set **Min interval = 1m** and re-run.
3. Observe **`$__interval`** (or query interval), point count, and actual step.
4. Explain why some queries are affected while queries without that macro or on other plugins may change less than expected.

Do not conclude point counts always drop exactly fourfold; rounding, data source rules, and Max data points all interact.

### 12.4. Step 3 — Change Only Min Step

Keep all other settings unchanged and test on the Prometheus query:

1. Set Min step near the real scrape interval, e.g., **15s** for a 15s scrape.
2. Set Min step to **1m** to restrict evaluation timestamps.
3. Record the sent step in Inspector and visual effect on the chart.
4. Explain why **Prometheus did not alter its scrape interval** after Min step changed.

For a flat **`up`** line at 1, the main visible change is **point count**, not dramatic curve reshaping.

### 12.5. Step 4 — Compare Rate Windows

If a demo service counter **`http_requests_total`** exists with valid labels, compare:

~~~promql
sum(rate(http_requests_total{service="checkout-demo"}[$__interval]))
~~~

and:

~~~promql
sum(rate(http_requests_total{service="checkout-demo"}[$__rate_interval]))
~~~

Record both windows after Grafana interpolation. When zoomed in on sparse scrapes, **`$__interval`** may lack samples for `rate`; **`$__rate_interval`** is designed to prevent this failure.

To compare against a fixed window, also run:

~~~promql
sum(rate(http_requests_total{service="checkout-demo"}[5m]))
~~~

Never compare queries where one filters staging and another filters production; match service, labels, and timeframe.

### 12.6. Step 5 — Investigating a Short Spike

In a lab, you can trigger a controlled burst of failed requests on a demo app. Record exact start and end timestamps.

1. Plot error rate over ~**30 minutes** with a step fine enough to show the spike.
2. Raise Min step too high, e.g., **5 minutes**, and observe whether the spike disappears.
3. Restore an appropriate step and compare.
4. Keep step fixed while widening the rate window; note how peak amplitude flattens.
5. If logs/traces exist, pivot in Explore to the same timeframe in Loki/Tempo for detailed evidence.

Do not cause a real outage. If no demo app is available, analyze a confirmed historical series or work through the scenario conceptually without claiming an end-to-end live run.

### 12.7. Acceptance Criteria

| Outcome to prove | Evidence |
|---|---|
| Separate scrape from query step | Show target scrape stays fixed while query step changes in Inspector |
| Understand Min interval | Observe macro/interval floor or explain why a plugin ignores that macro |
| Understand Min step | Demonstrate changed evaluation step on Prometheus range queries |
| Understand rate window | Explain `$__rate_interval` and minimum samples required by `rate` |
| Recognize data source limits | Separate timeouts/series/log limits/sampling from genuine data absence |
| Choose appropriate detail | Detect spikes or explain risks of overly coarse step/window |

**Pass standard:** go beyond saying “Min interval smooths graphs” or “Min step is scrape interval”; show **which request parameter changed**, why, and how it shapes operational decisions.

## 13. Real-World Scenario: 30-Day SLO Dashboard vs. 40-Second Outage

A service management dashboard shows 30-day success rate. Because the span is long, Grafana picks a relatively large step. An on-call engineer receives an alert that **checkout failed for 40 seconds**, yet the overview dashboard shows no spike.

~~~mermaid
flowchart TD
    A["Alert: errors spiked for 40s"] --> B{"Does long-term dashboard show spike?"}
    B -->|No| C["Check step, calculation window, and retention"]
    B -->|Yes| D["Isolate failure timeframe"]
    C --> E{"Do fine raw samples still exist?"}
    E -->|Yes| F["Open Explore / shorter range / smaller step"]
    E -->|No| G["Check stored tiers / recording rules / downsampling"]
    F --> D
    G --> H["Document evidence limits; inspect related alerts/logs/traces"]
    D --> I["Break down by region/version, open Loki/Tempo"]
    I --> J["Correlate impact and likely root cause"]
~~~

### 13.1. Why Do Two Views Tell Different Stories?

- The **30-day** dashboard answers **long-term trends and SLO compliance**, often using aggregations, large steps, or downsampled storage.
- The **incident** dashboard answers **what happened in those 40 seconds**, needing finer time resolution plus total impacted request counts.
- With a 5-minute rate window, even a 15-second step smooths a 40-second spike.
- If Prometheus scrapes only once per minute, a 40-second gauge spike can be missed completely depending on scrape timing.
- If the alert evaluates a different expression from the dashboard, compare **SLI definitions**, not just chart shapes.

### 13.2. Decisions to Support

Do not drop interval reflexively. Ask:

1. **Are enough samples present?** Check scrape interval, staleness, ingestion delay.
2. **What is the query computing?** Instant vs. Range, rate window, aggregations.
3. **Was detail lost to step or storage?** Narrow the range; check raw/historical retention.
4. **Are backend or response limits hit?** Check inspector, errors, series/log/trace caps.
5. **Is corroborating evidence available?** Loki logs, Tempo traces, request volume, deployment annotations.
6. **What action does the evidence justify?** Isolate scope, check dependencies, follow rollback runbooks, or verify recovery.

**Min interval and Min step tune how queries run**; they do not replace analyzing telemetry quality.

## 14. Mistakes to Avoid

| Mistake | Why it is wrong | Right practice |
|---|---|---|
| “Min interval is the scrape interval” | One lives in Grafana, the other in collector/backend | Verify scrape cadence and grouping floors separately |
| “Min step makes Prometheus sample every 5s” | Min step only affects query evaluation step | Change scrape config in job definitions if needed and allowed |
| “Tiny `$__interval` makes `rate()` more accurate” | Risks sample starvation and noisy spikes | Use `$__rate_interval` or a sensible fixed window |
| “Max data points=600 means the whole panel fetches 600 samples” | Multiple series multiply sample counts | Estimate points × series and inspect responses |
| “A smooth graph means a healthy system” | Smoothing hides brief outages | Inspect narrow ranges, raw samples, and logs/traces |
| “Lowering Min step always gives more data” | Backend cannot invent raw samples | Compare scrape vs. step and watch query cost |
| “Panel misses logs because Min interval is too high” | Often caused by line limits or filters | Check log line limit, source query, and time range |
| “Tempo lacks traces because of Min step” | Trace search depends on ingest/sampling/limits | Check Tempo, SDK, Collector, and TraceQL |
| “One threshold fits all data sources” | Each backend has distinct cadences and caps | Configure per source type and operational question |
| “Small Min step guarantees no missed spikes” | Range windows, retention, and collection gaps still hide events | Check the full telemetry pipeline |
| “Smaller Min interval makes queries lighter” | Finer intervals can create more buckets/points | Measure query duration and payload size |
| “No visible data means 0 errors” | Could be timeout, staleness, or zero traffic | Separate No data, source errors, and zero traffic |

## 15. Self-Assessment Exercises

### Exercise A — Identifying Parameters

Prometheus scrapes every **15 seconds**. Dashboard displays **Last 1 hour**, browser refresh is **10 seconds**, actual query step is **30 seconds**, and PromQL uses **`rate(counter[5m])`**.

Identify:

1. Which component creates raw samples and how often?
2. Which component sets the evaluation timestamp sequence for the panel?
3. How many minutes does each `rate` point look back?
4. Does a 10-second browser refresh generate more raw samples?
5. To observe a 20-second event, which source and query conditions must you check?

**Hint:** 15s scrape; 30s range query step; 5m rate window per point; refresh only repeats queries. Catching the spike depends on raw samples, rate window, step, and metric type.

### Exercise B — Comparing Min Interval and Min Step

A panel has a 30-minute range, 600 target points, Min interval 30s, and Prometheus query Min step 1m. Distinguish:

- Preliminary interval from range/points.
- Floor from Min interval.
- Floor from Prometheus range query Min step.
- Why actual query step can end up at 1m even though the preliminary interval is only seconds.
- Does Min step cause Prometheus to scrape every 1m?

**Hint:** preliminary interval 3s; interval floor 30s; step floor 1m; actual scrape unchanged. Final behavior depends on rounding and plugin version, so check Inspector.

### Exercise C — Calculating `$__rate_interval`

Suppose the input interval is 30s and reference scrape is 15s. Compute:

~~~text
max(30s + 15s, 4 × 15s) = ?
~~~

Now suppose Min step is set to 60s and Grafana uses it as reference scrape. Compute:

~~~text
max(30s + 60s, 4 × 60s) = ?
~~~

Explain why setting Min step too large over-smooths queries even when actual scraping remains 15s.

**Answer:** 60s and 240s, per the assumptions and formula covered.

### Exercise D — Dashboard Per Source

Given three data sources:

- Prometheus for request metrics, scraped every 15s.
- Loki holding logs with a per-query line limit.
- Tempo with trace sampling and search result caps.

Name **one effective adjustment** and **one ineffective adjustment** for each symptom: Time series has too many points, error logs are incomplete, a known request’s trace cannot be found.

**Hint:** tune step or filtering for Prometheus; adjust log limits/range/labels for Loki; check sampling/ingest/search/trace ID for Tempo. Prometheus Min step will not fix missing traces.

### Exercise E — Acting on Missing Spikes

A 7-day dashboard fails to show a 40-second outage that triggered an alert. Outline a 5-step investigation plan covering **query step**, **range window**, **scrape cadence**, **retention/downsampling**, and **Loki/Tempo**. Explain what evidence suffices to confirm the incident occurred even when the overview dashboard didn’t show it clearly.

### Exercise F — Verifying via Query Inspector

In a live Grafana environment, take a Prometheus panel and record **before/after** changing Min step while keeping data source, query, time range, and variables fixed. Report sent step, series count, total points (if visible), query duration, and impact on spike visibility.

**Pass criterion:** report real Inspector data; if Inspector access is restricted, document the limitation and explain why step cannot be verified by eye alone.

## 16. Pre-Tuning Resolution Checklist

- [ ] Clearly defined the question: long-term trend vs. short spike, status vs. deep investigation.
- [ ] Recorded time range, refresh interval, and Max data points.
- [ ] Verified actual scrape/ingest cadence of the target source.
- [ ] Distinguished Min interval from Min step and where each is configured.
- [ ] Inspected **`$__interval`**, **`$__rate_interval`**, and function windows.
- [ ] Checked **actual step** in Query Inspector where available.
- [ ] Accounted for series count, total points, and query cost—not just points per line.
- [ ] Checked for No data, staleness, or query errors rather than ignoring blank charts.
- [ ] Accounted for retention/downsampling limits on historical resolution.
- [ ] For Loki, checked line limits and scanned log volume.
- [ ] For Tempo, checked sampling, timestamps, and search limits.
- [ ] Compared before/after changes under identical query, time range, and filters.
- [ ] Confirmed the new granularity still supports operational decisions without hiding anomalies.
- [ ] For shared dashboards, documented interval/step choices and ownership.

## 17. Key Takeaways

**Min interval** sets a floor for Grafana’s auto-calculated intervals and grouping; **Min step** sets a floor on Prometheus range query evaluation steps and can affect **`$__rate_interval`**; **Max data points** guides target point counts; while **scrape interval** and **backend limits** govern raw data and query capacity. They interact, yet **they are not the same resolution dial**.

When a dashboard misses spikes or runs slowly, trace the chain: **what the source stored → which window the query computes → what step/interval Grafana sent → what limits the backend applied → how the panel aggregates and renders results**. Pick resolution just fine enough for your question and verify against live queries before judging system health.
