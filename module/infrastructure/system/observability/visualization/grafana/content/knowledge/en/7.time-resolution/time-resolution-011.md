# Investigating Gaps, Sparse Data, and Comparing Time Ranges

When monitoring systems with Grafana, a **broken chart line**, an empty patch on a heatmap, or a panel displaying *No data* can mean very different things: the application truly generated zero events, an exporter stopped emitting samples, the collection pipeline broke, the query filtered the wrong labels, or sampling and rendering choices hid existing points. Likewise, comparing “today vs. yesterday” misleads viewers whenever the two windows differ in duration, resolution, or timezone.

This lesson belongs to the **Time and Resolution** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Learners use Grafana to query and visualize Prometheus metrics, Loki logs, Tempo traces, or compatible sources, combining **Explore, panels, variables, transformations, and signal links** to investigate incidents. Operational practice must also respect access permissions and dashboard provisioning workflows in real deployments.

After this lesson, learners can:

1. Distinguish **numeric 0**, **missing samples**, **null**, **query errors**, **sparse data**, and **visual rendering gaps**.
2. Trace time series end-to-end in order: **event time → ingest/scrape → query → data frame → panel**.
3. Use Grafana Explore and Query inspector to verify **time range, step, interval, labels, and returned payloads**.
4. Detect gaps across metrics, logs, and traces without fabricating fake fill values.
5. Compare two periods under **matching metric definitions, window lengths, filters, and resolution**, and use PromQL `offset` properly.

## 1. What Do Gaps on a Chart Tell You?

Imagine an *HTTP requests/s* panel for `checkout` over 30 minutes:

```text
Value
  80 |      /\             /\
  60 |  ___/  \___       _/  \___
  40 |_/          \_____/        \_
     +---------------------------------> Time
       10:00  10:05  10:10  10:15

Another case:
  80 |      /\             /\
  60 |  ___/  \_         _/  \___
  40 |_/        \       /        \_
     +----------   --------------------> Time
       10:00   10:05 10:10   10:15
                 ^ no continuous points
```

Two charts can look nearly identical if configured to **connect across missing points**, yet their meanings differ sharply:

- **Line drops to 0:** the query returned numeric 0 at those timestamps.
- **Line breaks:** at those timestamps, the series lacked valid samples or held `null`.
- **Line bridges across the blank:** the panel connected points before and after the gap; this **does not prove** the backend observed steady behavior in between.
- **Entire series absent:** the query returned no matching series at all, including when a target disappears from service discovery.
- **Query error:** the backend failed to execute the query; errors must never be read as “zero events.”

### 1.1. Six States to Distinguish

| State | Example | Valid conclusion |
|---|---|---|
| **Valid numeric 0** | `up=0` for a target still scraped whose scrape failed | Prometheus recorded a failed scrape at that timestamp |
| **Non-zero value** | `rate(request_counter[5m])=42` | Enough samples existed to compute rate over the query window |
| **No series** | Metric or label set never appeared in the queried span | Cannot conclude value is 0; investigate why the series is absent |
| **Null / missing points** | Joining two frames with unaligned timestamps | Post-transformation data lacks values at mismatched points |
| **Sparse data** | Sampled traces/spans or rare error logs | Long pauses between events may be completely normal |
| **Query / data source error** | HTTP 403, timeout, syntax error | No trustworthy output to judge system health |

**Principle:** *Unobserved* is not *observed as zero*, and neither equals *proven healthy*. During incident triage, a telemetry gap itself can indicate monitoring failure.

## 2. How Time Flows Through the Stack

Every point plotted in Grafana involves multiple timestamps:

- **Event time:** when the event actually occurred in the application.
- **Scrape / collection time:** when Prometheus scraped or an agent/collector received the log/span.
- **Ingest time:** when the backend persisted data, potentially lagging event time.
- **Query evaluation time:** when the backend evaluated an expression at requested timestamps.
- **Render time:** when the browser rendered the returned results.

```mermaid
flowchart LR
    A["Application emits event"] --> B["Exporter / Agent / Collector"]
    B --> C["Prometheus / Loki / Tempo"]
    C --> D["Grafana query: range, step, labels"]
    D --> E["Data frames + transformations"]
    E --> F["Panel visualization"]
    B -. "slow / broken pipeline" .-> X["Data gap"]
    D -. "filters / step / time range" .-> X
    E -. "null / join / span nulls" .-> X
```

A blank chart can originate at **any layer**. Before tweaking colors or line thickness, verify what the backend actually stored.

### 2.1. Scrape Interval, Query Step, and Refresh Interval Are Three Different Things

| Parameter | Where | Meaning | Example |
|---|---|---|---|
| **Scrape interval** | Prometheus / agent or collection pipeline | Cadence of metric sampling from targets | 15 seconds |
| **Query step** | Range query to Prometheus / backend | Spacing between **query evaluation timestamps** | 30 seconds, 1 minute |
| **Grafana interval / min interval** | Panel and query options | Resolution hint for queries/macros; can influence step | `$__interval` |
| **Refresh interval** | Dashboard | How often Grafana **re-submits queries** | 30 seconds |
| **Rate window** | PromQL expression | Sample lookback window used by `rate()` | `[5m]` or `[$__rate_interval]` |
| **Retention** | Prometheus / Loki / Tempo backend | How long historical data is kept | Infrastructure-dependent |

Example: a metric is scraped every **15 seconds**, the dashboard refreshes every **30 seconds**, the range query evaluates at a **1-minute** step, and each `rate()` point uses samples from the **prior 5 minutes**. Refreshing the dashboard more often neither creates more scrapes nor adds historical granularity.

**Step is not simply “grab one raw sample and discard the rest.”** Each range query point evaluates the expression at a timestamp. `rate()` reads all samples inside its window around that tick, whereas an instant vector selector picks the latest valid sample according to lookback/staleness rules.

### 2.2. Why Can Lengthening the Time Range Hide Short Peaks?

Switching a panel from **15 minutes** to **7 days** usually prompts Grafana to pick a larger step to bound point counts and rendering cost. Brief incidents get smoothed out or disappear compared to zooming into a narrow slice.

Exact impact depends on metric type and operation:

- On **gauges**, sparse evaluation timestamps can step straight past fluctuations occurring between ticks.
- On **counters**, `rate()` averages across its window; wider windows dilute brief bursts.
- On **histograms/quantiles**, aggregation and window width affect peak visibility too.
- On **log lines**, filters or line limits truncate visibility—unrelated to metric query step.

When suspecting an incident lasting tens of seconds, **zoom into the suspected window** and inspect step/windows matching raw telemetry frequency rather than cramming a week into one thin line.

## 3. Gaps in Prometheus: Failed Target, Missing Series, or Short Window?

### 3.1. Reading `up` Accurately

Prometheus typically generates `up` for scrape targets:

- `up=1`: that scrape succeeded.
- `up=0`: that scrape failed while the target remained configured/discovered.
- **No `up` series:** target may be unconfigured, dropped from service discovery, outside the time range, filtered by wrong labels, or missing data entirely.

Example:

```promql
up{job="checkout"}
```

In Explore, run a **Range** query across the incident window per `instance`. Mixed `up=0` and `up=1` show Prometheus actively tracking scrape successes and failures. If no series returns, inspect target config and discovery metadata in Prometheus before assuming targets are healthy.

Note: `up` measures **scrape reachability**. `up=1` does not guarantee requests are succeeding or logs/traces are flowing.

### 3.2. Using `count_over_time()` to Count Recorded Samples

Example for a labeled target:

```promql
count_over_time(
  up{job="checkout"}[10m]
)
```

This counts **samples recorded in 10 minutes** for each existing `up` series. At a steady 15-second scrape, expect roughly 40 samples in 10 minutes, varying slightly with alignment, config changes, and scrape behavior. Avoid hard-coding one rigid threshold across all systems.

For targets still tracked, failed scrapes still emit `up=0` samples, so **count can stay high even when the app fails scrapes**. Sample count checks *sample presence*, never replacing reading `up` values directly.

Additionally, when **the entire series is absent**, `count_over_time()` returns no series at all—it never synthesizes a zero row.

### 3.3. Using `absent_over_time()` to Detect Completely Missing Series

Example when job `checkout` is always expected to report:

```promql
absent_over_time(
  up{job="checkout"}[10m]
)
```

In Prometheus, this returns a vector valued at **1** when **zero matching series exist** inside the 10-minute window; when valid data exists, it returns an **empty vector**. Never mistake an empty vector here for a query error.

**Critical scope limit:** this query only asks “is there at least one `up{job="checkout"}` series?” It **does not** detect losing one specific instance while sibling instances in the same job remain alive. To monitor an expected instance, filter by that `instance` label or compare against an authoritative inventory / service discovery list.

### 3.4. Lookback and Staleness Can Complicate Chart Reading

Prometheus instant vector queries pick the newest sample according to **lookback** and **staleness** rules. Default lookback is commonly **5 minutes**, though configurable, and staleness markers alter behavior depending on collection setups.

Consequences:

- A sudden drop-off may not appear empty immediately at the instant scraping stops because evaluations still match a prior sample inside lookback.
- Once marked stale or outside lookback, the series disappears from results.
- Range functions like `rate()` and `count_over_time()` inspect **samples inside the window** under different rules from instant selectors.

Therefore, never hunt for brief gaps solely via an instant-query Stat panel. Use a **range query** over the period and inspect per-instance samples.

### 3.5. Short `rate()` Windows Cause *No data*

Counters require enough samples inside the window to estimate a rate. With a 30-second scrape and `rate(counter[15s])`, most evaluation timestamps lack enough samples.

In Grafana, consider:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      service="checkout"
    }[$__rate_interval]
  )
)
```

Grafana’s `$__rate_interval` helps keep the rate window aligned with query resolution and configured scrape interval. Even so, **the macro cannot restore lost scrapes**, nor does it replace verifying true scrape intervals, data source settings, Min step, and whether ≥2 valid samples exist.

For strictly reproducible cross-period comparisons, use a verified fixed window such as `rate(metric[5m])`.

### 3.6. Do Not Blindly Fill Missing Series with 0

Example expression:

```promql
sum(
  rate(http_server_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
```

If no `status=5xx` series exists yet, the output can be an empty vector rather than 0, depending on exporter instrumentation. Appending `or vector(0)` draws a 0 line, yet risks masking dead collectors/exporters or missing labels—and unlabeled `vector(0)` can break label matching by `service`.

Fill 0 only when business rules and **independent evidence confirm telemetry is alive** (e.g., total traffic series is present and the metric spec guarantees absent error series means zero errors). For SLIs and alerts, state missing-data policies explicitly instead of defaulting blanks to zero.

## 4. Sparse Data in Loki: Is Zero Logs an Error?

Logs are **event-driven**: lines appear only when applications emit events. A healthy service may write zero error logs for hours. Plotting sparse error logs differs fundamentally from plotting periodically scraped metrics.

### 4.1. Two LogQL Query Types Answering Different Questions

**Querying raw log entries:**

```logql
{service_name="checkout"} |= "timeout"
```

Returns matching log lines inside the selected time range, if any. Empty gaps between lines simply indicate **periods without matching entries**—not necessarily a broken log pipeline.

**Querying timeout log counts per 5-minute window:**

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

This is a LogQL metric query returning **matching log lines inside each 5-minute window**—not requests/second and not every application failure unless all failures log identically.

Depending on Loki version/configuration, windows with no matching streams can return **absent series** rather than continuous zeros. Inspect real responses in Explore without assuming output shapes.

### 4.2. Separating “No Errors” from “No Logs”

If LogQL filtering `"error"` returns nothing, at least four possibilities exist:

1. No logs matching that substring occurred in the range.
2. Logs use a different format, e.g., `"ERROR"` or JSON `level="error"`.
3. The agent/collector failed to tail or ship logs.
4. Wrong `service_name` label, tenant, time range, or expired retention.

To judge **log pipeline health**, check corroborating evidence: overall log volume, heartbeat logs if configured, or collector/agent health metrics. Never rely on “no error logs” alone as proof ingestion is working.

### 4.3. Event Time and Ingest Time Can Diverge

Loki can receive logs late due to buffers, queues, retries, or stalled shippers. Depending on pipeline config, log timestamps reflect either **application event time** or **collector receive time**. Therefore:

- Recently ingested logs can sit **outside `Last 15 minutes`** if carrying old event times.
- Misconfigured timezone or timestamp parsing can make logs appear missing in the expected window.
- Short gaps can backfill once delayed logs arrive; re-check during active incidents.
- Never manually shift timestamps or add hours just to force entries into view.

When troubleshooting, widen the time range and check raw timestamps and actual stream labels in Explore.

## 5. Sparse Data in Tempo: Tracing and Sampling

Traces are often **sampled** by rate or policy. When only a fraction of requests emit stored traces, timestamps without traces **do not prove** traffic was zero.

You can search Tempo traces by service if TraceQL and matching attributes are enabled:

```traceql
{ resource.service.name = "checkout" }
```

Sparse or empty results can stem from:

- Target requests are uninstrumented.
- Sampling dropped requests inside that window.
- Collector/receiver outages, queue stalls, or wrong tenant.
- Traces expired beyond retention.
- `resource.service.name` is missing or spelled differently.
- Search filters are too narrow or access controls restrict visibility.

### 5.1. Be Careful Comparing Trace Counts Across Periods

Never assume “40 traces this week vs. 100 last week” means traffic dropped 60%. Sampling rates, instrumentation logic, retention, and search result limits may have changed. To compare **total request volume or system-wide p95 latency**, rely on consistent Prometheus metrics or systematically generated span metrics.

Trace views excel at inspecting **one specific transaction**; metric and log dashboards establish incident scope before pivoting via derived fields, data links, or exemplars to a `trace_id`.

## 6. Grafana Settings That Create or Hide Gaps

Even with intact backend data, panels render differently depending on query and display settings:

| Setting / action | Visible effect | Risk |
|---|---|---|
| **Time range picker** | Queries only the user-selected span | Looking in a range outside the incident |
| **Query step / interval** | Spacing between evaluation timestamps | Coarse steps miss brief fluctuations |
| **Min interval / min step** | Floors query resolution per data source/panel | Floors prevent finer zoom detail |
| **Max data points** | Guides point density limits for rendering | Alters step / point sparsity |
| **Refresh** | Re-runs queries periodically | Refresh never recovers lost backend samples |
| **Connect null values / Span nulls** | Connects or breaks lines across missing points | Bridging gaps hides missing observations |
| **Show points** | Renders individual evaluated markers | Exposes sparse data clearly |
| **Transformations** | Join, Reduce, fill, filter, type conversion | Can introduce nulls, drop rows, or coerce empty to 0 |
| **Timezone / time shift** | Shifts displayed clock labels or queried windows | Misaligns hours/days in comparisons |
| **Variables** | Filters service, cluster, environment | Wrong selection empties the panel |

**Helpful inspection trick:** in Time series panels, temporarily enable **Show points** and turn off connecting null values to expose missing timestamps clearly (exact setting labels vary by version). This only **makes gaps visible**—it does not modify Prometheus data.

### 6.1. Gaps Introduced by Transformations

Two queries return frames:

| Query A Time | Requests/s |
|---|---:|
| 10:00:00 | 40 |
| 10:00:15 | 45 |

| Query B Time | Errors/s |
|---|---:|
| 10:00:05 | 2 |
| 10:00:20 | 3 |

Using **Join by field** on Time when timestamps must match exactly leaves both frames unjoined, producing empty tables or `null` columns depending on join type. That **does not mean** backend metrics disappeared.

Fix the semantics: align both queries to the same evaluation step/grid, compute ratios directly in the backend query, or apply well-defined resampling. Avoid blindly carrying forward nearest neighbors if doing so distorts incident numbers.

### 6.2. Empty Values Have Distinct Origins

In Inspect → Data:

- **No frames:** query/backend returned nothing.
- **Frame present with zero rows:** schema exists, no points in range.
- **Rows containing `null`:** transformations or source gaps created nulls.
- **Numeric `0` values:** real zeros or a fill/mapping rule turned empties into 0.
- **Finite numbers yet no visible line:** check field types, field options, overrides, and visualization config.

Identify **which stage introduced the gap** before editing queries or filling blanks.

## 7. Comparing Two Periods: Ensure “Apples-to-Apples” Conditions

Claims like “this week’s request rate looks better than last week’s” mean nothing unless you confirm **which metric and which two windows are compared**.

Before overlaying two curves, verify:

1. **Same metric definition:** counter, error ratio, or p95; identical denominator logic and units.
2. **Same entity scope:** identical service, instance, cluster, environment, tenant, and labels.
3. **Comparable periods:** equal duration or matching calendar rhythm (e.g., same weekday).
4. **Identical or compatible calculation windows:** same `rate[5m]` / aggregation; never equate an instant value with a 24-hour average.
5. **Complete data coverage:** both ranges sit inside retention with no major ingest outages or sampling/instrumentation shifts.
6. **Timezone and calendar alignment:** UTC, local time, DST transitions if relevant, weekday vs. weekend.
7. **Adequate resolution:** fine enough to reveal real fluctuations without inventing uncollected samples.

### 7.1. Relative, Absolute, and Calendar Windows

- **Relative:** `Last 1 hour`, `Last 24 hours`, `Last 7 days`. Advances with current time on refresh.
- **Absolute:** e.g., `2026-12-01 10:00` to `2026-12-01 11:00` in the chosen timezone. Ideal for incident review and reproducible results.
- **Calendar:** “yesterday,” “last week,” “start of day to end of day” depend on timezone and time-picker rounding rules.

Comparing **10:00–11:00 today** against **10:00–11:00 the same weekday last week** differs from any arbitrary 24-hour-ago slice. Specify whether you are comparing **equal durations** or **matching user behavior cycles**.

### 7.2. Using PromQL `offset` to Compare on the Same X-Axis

Suppose a panel compares current requests/s against the same hour **7 days ago** using two queries in one Time series panel.

**Query A — current:**

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      service="checkout",
      environment="production"
    }[5m]
  )
)
```

**Query B — same evaluation ticks 7 days earlier:**

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      service="checkout",
      environment="production"
    }[5m] offset 1w
  )
)
```

In PromQL, `offset 1w` instructs the range selector to read samples **shifted one week earlier** relative to each evaluation timestamp, plotting historical values aligned on the current X-axis for direct visual comparison. Use clear legends such as **“Current”** and **“Same hour 7 days ago”**.

**Limits to verify:**

- The backend must retain data at least one week back across the entire queried range.
- Both queries must keep identical filters, math, and labels; watch out for variables mixing staging and production.
- Using fixed `[5m]` keeps windows comparable. If using interval macros, verify both queries expand identically.
- `offset 1w` shifts strictly by **7 × 24 hours**, not adjusting for “same local clock hour” across DST changes.
- Values shown under “now” on curve B come from **one week ago**; never label curve B as “live.”

Likewise, use `offset 1d` for one day prior or other PromQL/backend-supported durations.

### 7.3. Comparing via Panel Time Shift or Absolute Ranges

Some Grafana setups support panel-level **time shift / relative time overrides** or query/data-source time shifts. When using them, verify:

- Does Time shift apply to the **entire panel**, one query, or another display layer?
- When the dashboard switches to **absolute** ranges, do overrides remain active? Many overrides apply only to relative ranges.
- Do URL links / Explore drilldowns pass the original range, shifted range, and timezone accurately?
- Does backend retention cover the shifted period?

If tooling cannot overlay two ranges cleanly, use two separate panels with **explicit absolute ranges**, clear labels, and summary comparison tables. Never overlay curves without annotating how timestamps were aligned.

## 8. Comparing Ratios, Totals, and Latency: Three Different Readings

Different metric types follow different comparison math.

### 8.1. Throughput: Requests/Second vs. Total Requests

```promql
sum(
  rate(http_server_requests_total{
    service="checkout"
  }[5m])
)
```

Returns **average per-second rate** over 5 minutes—well suited for watching load rise and fall over time.

To estimate **total request growth across a 1-hour span** with valid counter data:

```promql
sum(
  increase(http_server_requests_total{
    service="checkout"
  }[1h])
)
```

`increase()` estimates total growth over the window while handling counter resets; it is not simple endpoint subtraction when resets occur. Never compare **a 1-hour total** directly against **an instantaneous RPS rate** to declare which period had higher scale.

When comparing totals across unequal durations, normalize by duration or explicitly state how many hours each total spans.

### 8.2. Error Ratio: Watch Denominators and Gaps

Example HTTP 5xx percentage ratio:

```promql
100 *
sum(
  rate(http_server_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_server_requests_total{
    service="checkout"
  }[5m])
)
```

To compare with last week, apply `offset 1w` **consistently to both numerator and denominator**. Never divide last week’s errors by today’s traffic.

Check upfront:

- Is the denominator populated and non-zero?
- Are specific HTTP 4xx codes counted as errors under the SLI definition?
- Do numerator and denominator share compatible label sets?
- When 5xx series are absent, is *0% errors* or *No data* the evidence-backed policy?

When denominators drop out or backends miss traffic, plotting “0%” misleads readers. Keep **No data** until an explicit, evidence-backed missing-data policy is established.

### 8.3. P95 Latency: Match Histograms and Windows

With a **classic histogram** exposing buckets:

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

Output is in **seconds** per the metric name. To compare with last week, put `offset 1w` inside the bucket selector while keeping identical aggregation and window. Native histograms or other instrument types require matching query forms.

**Never take the arithmetic mean of per-minute p95 values** and call it “hourly p95”: the 95th percentile of all requests does not equal the average of sub-window percentiles. Aggregate p95 strictly from underlying distribution/histogram data per statistical rules.

## 9. Spotting Distortion from “Chart Sampling” During Comparisons

Suppose a 1-hour span contains a **40-second** error burst:

- Panel A plots **1 hour** at a 15-second step with a 2-minute rate window.
- Panel B plots **7 days** at a 5-minute step with a 10-minute rate window.

With the exact same backend and outage, A shows a sharp peak while B shows a mild ripple. That comes from **calculation window and query step**, not a milder incident.

### 9.1. Three Variables to Pin When Comparing

1. **Time range / coverage:** do both compared spans hold complete data?
2. **Evaluation step:** at what ticks is the expression evaluated?
3. **Aggregation window:** how many minutes of samples feed `rate()`, `increase()`, or `count_over_time()`?

One subtler variable: **series set**. If new pods rolled out between periods, the instance sets differ; total throughput might climb simply because more pods exist, not because per-pod throughput rose.

### 9.2. Should You Force Step Down to 1 Second?

Not automatically. If Prometheus scrapes every 30 seconds, forcing a 1-second step multiplies **query evaluations** without creating extra physical samples—raising backend cost with no real observability gain.

Pick resolution based on:

- Time range length and panel width.
- Source sample frequency.
- Shortest incident duration you must catch.
- Metric calculation window.
- Backend limits and cost.

To catch multi-second events when metrics scrape once per minute, improve instrumentation/sampling or consult existing logs/traces. Grafana cannot manufacture uncollected detail.

## 10. Step-by-Step Workflow for Investigating a Real Gap

**Scenario:** from 10:05 to 10:10, the “checkout requests/s” panel shows no line. An on-call engineer assumes traffic dropped to zero and declares customer impact over.

Never draw that conclusion before inspecting the source.

### Step 1 — Lock Time Context

Switch to an **absolute** range spanning the gap, e.g., 10:00–10:15, recording date and timezone. Record environment, cluster, service, instance, and data source UID; avoid changing variables mid-comparison.

### Step 2 — Open Explore with Minimal Queries

Check:

```promql
up{job="checkout"}
```

and the raw counter if present:

```promql
http_server_requests_total{service="checkout"}
```

If `up=0`, Prometheus reports scrape failures. If `up` returns no series, inspect target discovery and metric availability. If the counter has regular samples while the rate panel is blank, check the rate window and series continuity.

### Step 3 — Check Sample Density

```promql
count_over_time(
  up{job="checkout"}[10m]
)
```

Compare against real scrape cadence. To check **total series absence** for the job:

```promql
absent_over_time(
  up{job="checkout"}[10m]
)
```

Never use job-level `absent` to prove a specific pod stayed up; filter by the expected `instance` label when needed.

### Step 4 — Inspect Query and Inspect Data

On the blank panel, compare the variable-expanded query against Explore. Check:

- Time range, Instant/Range mode, step, and `rate()` window.
- Frame, series, and sample counts.
- Whether `null` values appeared after Join by field or transformations.
- Whether the panel connects across nulls or replaces nulls with another value.
- Whether `time` and numeric field types are valid.

If Explore returns data while Inspect Data drops rows **after a transformation**, fix the transformation rather than chasing the scrape pipeline.

### Step 5 — Check Loki and Tempo as Corroborating Evidence

In Loki:

```logql
{service_name="checkout"} |= "timeout"
```

Also view general service logs in the same time range if available. If logs are absent, check agents, labels, and tenants instead of assuming zero traffic. If logs hold trace IDs and Tempo retains those traces, inspect trace timestamps and downstream spans.

### Step 6 — Conclude Based on Evidence

| Observed evidence | Valid conclusion | Next step |
|---|---|---|
| Sustained `up=0` and missing counter scrapes | Scrape/endpoint outage; blind spot on metrics | Inspect target, network, exporter, Prometheus |
| Regular `up` and counter samples, yet rate panel lacks points | Rate window, step, or query context mismatch | Compare raw samples; tune window/step |
| Explore succeeds, Inspect Data drops rows after join | Transformation key/shape mismatch | Fix join/resampling or query structure |
| Logs also stop and collector logs errors | Simultaneous log pipeline failure | Inspect collector, queue, ingestion |
| Traces sparse with sampling enabled | Cannot prove requests didn’t occur | Rely on metrics/logs for volume sizing |
| Counters and logs look normal; only one panel fails | Dashboard configuration issue likely | Fix panel and capture before/after evidence |

Incident conclusions should clearly state **confirmed evidence, missing evidence, and confidence**. “No data visible” is a finding requiring investigation, not proof to close an incident.

## 11. Verifiably Comparing an Incident Against Normal Baseline

Suppose an outage occurred today 10:00–11:00 and you want to compare the same hour one week earlier.

### 11.1. Build a Comparison Matrix Before Plotting

| Attribute | Window A — incident | Window B — baseline |
|---|---|---|
| Time | 10:00–11:00 on incident day | Same hour, 7 days earlier |
| Timezone | Verified | Identical to Window A |
| Environment | production | production |
| Service | checkout | checkout |
| Query | Defined RPS, error ratio, p95 | Exact same expression with valid offset |
| Rate window | 5 minutes | 5 minutes |
| Query step | Aligned as closely as possible | Aligned as closely as possible |
| Coverage | Verify per-instance samples | Verify per-instance samples |
| Label set | Confirm deployment/instance versions | Confirm deployment/instance changes |

If either window suffered an ingestion gap, document that the comparison is constrained rather than estimating exact percentage improvements from incomplete points.

### 11.2. Read Results Without Ignoring Completeness

Suppose Window A shows a higher error ratio than B; verify:

1. Did both windows genuinely carry traffic?
2. Were metrics complete across all service instances in both windows?
3. Was error ratio computed using identical definitions?
4. Did traffic mix, deployments, routing, sampling, or labels shift over the week?
5. Were spikes flattened differently by step or rate window?
6. Do logs/traces corroborate root cause or reflect only a sampled subset?

A **percentage delta** computed from incomplete telemetry can mislead decisions worse than temporarily stating “insufficient data.”

## 12. Operational Checklist for Gaps and Period Comparisons

- [ ] Recorded **date, time, timezone, and absolute bounds** of the investigated range.
- [ ] Confirmed **data source, tenant, role, environment, cluster, and dashboard variables**.
- [ ] Separated **No data, null, numeric 0, and query errors**; avoided default zero-filling.
- [ ] Checked **scrape/collection cadence**, target health, and backend retention.
- [ ] For Prometheus, tested **`up`, `count_over_time()`, and `absent_over_time()`** with expected labels.
- [ ] Verified `rate()` windows hold enough samples and step fits the event duration.
- [ ] Checked **Explore** first, then compared **Query inspector** and **Inspect → Data**.
- [ ] Checked whether **transformations, connect null values, or field overrides** masked gaps or injected nulls.
- [ ] For Loki, separated **low event frequency** from **broken ingestion**; checked labels and timestamps.
- [ ] For Tempo, accounted for **sampling, trace IDs, retention, and search behavior**.
- [ ] When comparing two periods, matched **metric definition, aggregation, window, step, and labels**.
- [ ] Noted whether `offset` represents a **fixed duration shift** vs. local calendar schedule.
- [ ] Backed baseline vs. gap conclusions with evidence and documented caveats.
- [ ] Committed verified panel queries and display rules through org permissions / provisioning.

## 13. Practice Lab: Short Report on Gaps and Comparisons

### Prerequisites

Access to Grafana, a Prometheus data source, and Explore permissions. If Loki/Tempo exist in your lab, complete the extension steps. Labels like `job="checkout"` are illustrative—substitute real instrumented labels. Never fabricate data if backends lack coverage.

### Part A — Detecting Series Presence and Absence

1. Open Explore with Prometheus, select **Last 1 hour**, and switch to Range query.
2. Run `up`, pick a populated real `job` or `instance`, and record the target’s scrape interval.
3. Run `count_over_time(up{job="checkout"}[10m])` with your real label filter; compare sample count against the scrape schedule.
4. Run `absent_over_time(up{job="checkout"}[10m])` and explain why output is empty or 1. Test with a job **known not to exist** in the lab to observe missing-series output.
5. Select an absolute range covering a past scrape failure if available; confirm the difference between `up=0` and **no series**.

### Part B — Measuring Step and Calculation Window Effects

1. Pick a populated counter and run `rate(counter[5m])` (substituting the real metric name).
2. Plot the exact same query on Time series over **15 minutes** and **24 hours**.
3. In Query inspector, record actual step/interval for each run and returned point counts if exposed.
4. Compare against a different scrape-safe rate window; explain why smoothness or peak amplitude shifted.
5. Enable Show points and disable connecting nulls to check for real gaps. Never coerce missing data to zero.

### Part C — Comparing Current Week vs. Last Week

1. Using the same metric and service aggregation, test over **Last 1 hour**.
2. Create Query A with `rate(metric[5m])` and Query B with `rate(metric[5m] offset 1w)`, keeping identical filters and labels.
3. Set legends **Current** and **7 days ago**; document the exact temporal meaning of curve B.
4. Check retention coverage and sample sufficiency. If historical data is absent, record “not comparable” with the reason.
5. Compare RPS or error ratio under equivalent conditions; never compare p95 by averaging per-minute p95 values.

### Part D — Extending to Loki and Tempo

1. In Loki, run a log query using real labels and a `count_over_time()` metric query.
2. Compare a range with events against a quiet range; describe when sparsity is normal vs. when to suspect collector failure.
3. If Tempo has data, open a valid trace ID; observe spacing between traces and check sampling config if permitted.
4. Use Explore/data links to view logs and traces alongside the suspected metric window. Never estimate total request count from found trace counts.

### Acceptance Criteria

| Code | Pass condition |
|---|---|
| **AC-01** | Accurately distinguishes `up=0`, absent series, null, numeric 0, and query errors |
| **AC-02** | Explains with examples how scrape interval, query step, rate window, and refresh differ |
| **AC-03** | Uses Explore/Inspect to identify at least one gap cause or confirm zero gaps in the lab |
| **AC-04** | Explains job/instance scope limits of `count_over_time()` and `absent_over_time()` |
| **AC-05** | Builds matching current and `offset 1w` queries preserving units, labels, and windows |
| **AC-06** | Verifies retention, completeness, and sampling changes when comparing periods |
| **AC-07** | Never coerces missing data to 0; identifies “insufficient evidence” cases |
| **AC-08** | Where Loki/Tempo exist, distinguishes sparse logs/traces from missing metric scrapes |

## 14. Self-Check Questions

1. Why does a blank chart panel not mean the service received zero traffic?
2. What distinguishes a 15-second scrape interval, a 1-minute query step, and a 30-second refresh interval?
3. How does `up=0` differ from finding no `up` series at all?
4. Why can `count_over_time(up[10m])` stay high even when scrapes are failing?
5. Does `absent_over_time(up{job="checkout"}[10m])` reliably detect one vanished instance if sibling instances remain healthy?
6. What happens when a `rate()` window is shorter than the real sample cadence?
7. Why does connecting lines across null values fail to recover lost data?
8. Why does zero `"timeout"` logs in Loki fail to prove the logging pipeline is healthy?
9. Why is the count of traces found in Tempo not a reliable measure of request volume?
10. What does `offset 1w` mean on a panel’s shared time axis, and when must DST be considered?
11. Why should you never average per-minute p95 values to report hourly p95?
12. If last week’s metrics have a 20-minute gap, what caveat must you record before claiming error ratio improved?

## Key Takeaways

**Data gaps, sparse events, and numeric zero are three distinct states.** In Grafana, trace issues along the path **collection → backend → query/time range/step → data frames/transformations → visualization**. Prometheus exposes scrape failures and absent series; Loki holds discrete event logs; Tempo traces depend on instrumentation, sampling, and retention.

When comparing periods, align **metric definitions, label sets, calculation windows, resolution, timezones, and data completeness**. A smooth chart never proves continuous observation; a comparison is only trustworthy when both periods offer equivalent underlying evidence.
