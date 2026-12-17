# Using `$__rate_interval` with Prometheus Based on Scrape Intervals

> **Chapter:** Time and Resolution  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to investigate system incidents.

When a user zooms closely into a Grafana chart, a PromQL query using `rate()` can abruptly return **No data**, even though both the service and Prometheus are running normally. The most frequent culprit is a **rate calculation window shorter than the collection cadence (scrape interval)**. Grafana’s built-in `$__rate_interval` variable is designed to pick a reliable lookback window for functions like `rate()`, `irate()`, and `increase()` on **counters**, factoring in both panel resolution and the configured scrape interval.

This lesson focuses on using `$__rate_interval` with a **Prometheus data source**. Learners will distinguish scrape interval, query evaluation step, and range-vector window; understand the variable’s formula; verify interpolated values; apply it to traffic, error, and histogram queries; and recognize limits of dynamic windows during incident triage.

**Expected outcomes:** Read PromQL charts across multiple time ranges without confusing collection cadence with display resolution; configure matching scrape intervals; explain why charts drop points, flatten out, or smooth peaks; and know when to keep a fixed window instead of a dynamic variable.

## 1. Three Time Spans You Must Never Confuse

A Prometheus panel in Grafana involves at least **three time parameters**:

| Concept | Meaning | Example |
|---|---|---|
| **Scrape interval** | How often Prometheus **polls samples** from a target | Every 15 seconds |
| **Query step / resolution** | Spacing between **evaluation timestamps** when Grafana runs a Prometheus range query | Evaluated every 30 seconds |
| **Range selector / lookback window** | Length of **historical sample window** inspected by functions like `rate(metric[...])` at each evaluation point | Uses the last 1 minute of samples |

Suppose a counter has samples at `10:00:00`, `10:00:15`, `10:00:30`, `10:00:45`, `10:01:00`. Evaluating:

```promql
rate(http_requests_total{service="checkout"}[1m])
```

at `10:01:00` tells Prometheus to use valid samples in the 1-minute lookback ending at that evaluation timestamp. The output is an **estimated per-second growth rate**, not the raw counter value at that timestamp. Evaluating a range query across multiple timestamps produces a **series of rate values** plotted as a Time series.

~~~mermaid
flowchart TD
    S["Scrape: produces samples every 15s"] --> TS["Timestamped counter samples"]
    TS --> E["Range query: evaluates at step timestamps"]
    E --> W["At each timestamp: rate() reads samples in lookback window"]
    W --> R["Output: requests/s over time"]
    R --> G["Grafana Time series"]
~~~

**A 30-second evaluation step does not mean Prometheus scrapes every 30 seconds.** Grafana can request evaluations at timestamps that do not align with scrape instants; PromQL functions consume whatever samples fall inside each window.

### Why Does `rate()` Need a Wide-Enough Window?

`rate()` requires **at least two samples** of a counter series inside its range vector to estimate a slope. If the window is shorter than the spacing between two samples, evaluation timestamps frequently hold zero or one sample, yielding **no output**. Even having barely two samples makes output highly sensitive to scrape jitter, a missed scrape, or counter resets.

For example, if a target is scraped every 15 seconds, writing:

```promql
rate(http_requests_total{service="checkout"}[10s])
```

uses a 10-second window that normally misses two consecutive 15-second samples. The chart goes blank or broken even while the counter steadily climbs. Increasing panel resolution **cannot make Prometheus create samples it never scraped**.

## 2. How Does `$__interval` Differ from `$__rate_interval`?

In panels using a **Prometheus data source**, Grafana exposes built-in resolution variables:

| Variable | Typical role | What to remember |
|---|---|---|
| `$__interval` | Estimated interval derived from time range and panel width/resolution; used for interval grouping where appropriate | **Can shrink below the scrape interval** when zoomed in |
| `$__interval_ms` | `$__interval` expressed in milliseconds | Used where ms integers are needed; never creates extra samples |
| `$__rate_interval` | Window computed specifically for **Prometheus rate queries** | Enforces a minimum multiple of Grafana’s known scrape interval plus overlap margin over query step |
| Query **Min step** | Minimum evaluation step floor, which can also **override the scrape interval used to compute `$__rate_interval`** for a Prometheus query | Should match the real scrape cadence of queried series |
| Panel **Min interval** | Constrains panel/step auto-calculation where applicable | **Does not directly replace** the scrape interval used for `$__rate_interval` |

Using `rate(metric[$__interval])` may work fine across 24 hours, yet zooming to 5 minutes shrinks `$__interval` to a few seconds and starves `rate()` below two samples. Using `rate(metric[$__rate_interval])` keeps the window above a safe floor derived from Prometheus’s scrape cadence.

**Do not mistake `$__rate_interval` for a custom dashboard variable.** It is a Grafana built-in variable for Prometheus, interpolated before sending the query. It is not native PromQL syntax and fails if pasted verbatim into the standalone Prometheus UI.

## 3. Formula for `$__rate_interval`

Per Grafana’s documented calculation for Prometheus:

```text
$__rate_interval = max($__interval + scrape_interval, 4 * scrape_interval)
```

Where:

- `$__interval` is the time resolution computed by Grafana for the query/panel.
- `scrape_interval` is the cadence **Grafana uses in the formula**, taken from the Prometheus query’s **Min step** if set, otherwise from the Prometheus data source’s **Scrape interval** setting. It must reflect the target’s actual scrape cadence.
- `max(a,b)` takes the larger value to avoid overly narrow windows.

The two branches solve two distinct problems:

1. **`4 × scrape_interval`:** provides a resilient minimum window against minor scrape timing drift or an occasional missed sample—safely above `rate()`’s strict two-sample minimum.
2. **`$__interval + scrape_interval`:** when panel resolution grows coarse, extends lookback one scrape interval past the step to create **overlap** between adjacent windows, reducing the risk of counter changes slipping across window edges.

### Hand-Calculated Examples

Suppose Grafana knows the scrape interval is **15 seconds**:

| `$__interval` | `$__interval + scrape` | `4 × scrape` | `$__rate_interval` |
|---:|---:|---:|---:|
| 5s | 20s | 60s | **60s** |
| 15s | 30s | 60s | **60s** |
| 30s | 45s | 60s | **60s** |
| 1m | 1m15s | 60s | **1m15s** |
| 5m | 5m15s | 60s | **5m15s** |
| 10m | 10m15s | 60s | **10m15s** |

If scrape interval is **30 seconds** and `$__interval = 10s`:

```text
max(10s + 30s, 4 * 30s) = max(40s, 120s) = 120s
```

Key point: **`$__rate_interval` can be much larger than `$__interval`**. That is intentional. It selects how much history feeds **each rate point**, not how far apart points sit on the X-axis.

### Why Do Overlapping Windows Matter?

Suppose `step = 60s` and scrape interval `= 15s`. With strictly non-overlapping 60-second windows, counter increments straddling window boundaries risk being undercounted or missed depending on sample selection. Using a `75s = 60s + 15s` window introduces ~15 seconds of overlap between successive evaluations so boundary samples are captured cleanly.

~~~text
time:          00s   15s   30s   45s   60s   75s   90s  105s  120s
scrape:         |-----|-----|-----|-----|-----|-----|-----|-----|
window @60s:  [=========== 75s lookback ===========]
window @120s:                     [=========== 75s lookback ===========]
                                      overlap about 15s
~~~

This diagram illustrates the overlap principle. In live systems, scrapes experience jitter, lag, or gaps; **the formula does not guarantee zero data loss** if collection breaks. It never replaces target-health monitoring or raw-sample verification.

## 4. Setting the Right Scrape Interval in Grafana

`$__rate_interval` is only as reliable as **Grafana’s knowledge of the queried series’ actual scrape interval**.

### Where the Parameter Comes From

1. **Live Prometheus:** Prometheus’s configuration and scrape setup dictate true collection cadence, via `global.scrape_interval` or job-specific overrides inside `scrape_config`.
2. **Prometheus data source in Grafana:** exposes a **Scrape interval** setting (or version-equivalent name). Grafana defaults to this when calculating `$__rate_interval` unless overridden at the query level.
3. **Panel Prometheus query:** **Min step** can specify a query-appropriate cadence. When set, Grafana uses it instead of the data source’s Scrape interval when computing `$__rate_interval`.

Hypothetical Prometheus configuration:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: checkout-api
    scrape_interval: 30s
    static_configs:
      - targets:
          - checkout:8080
```

When querying only `checkout-api` (scraped every **30 seconds**) while Grafana’s data source defaults to **15 seconds**, the formula picks a **60-second** floor instead of **120 seconds**. A 60-second window holds barely two 30s samples and breaks easily on a single missed scrape. Set an appropriate **Min step** (such as `30s`) on queries targeting that job, or organize data sources/queries by cadence.

**Never raise Min step solely to “make lines smoother.”** Min step affects step/resolution and widens `$__rate_interval`’s rate window. When a single query mixes jobs scraped at different intervals, pick a window safe for the slowest relevant series; no automatic setting magically optimizes mismatched jobs simultaneously.

### Verifying the True Scrape Interval

- If permitted, inspect Prometheus config and target/job status directly in Prometheus UI. Never guess cadence from a dashboard title.
- On a live target’s `up` series, `count_over_time(up{job="checkout-api"}[5m])` helps **estimate sample counts** over 5 minutes. A healthy 15-second scrape yields ~20 samples per 5m window, varying slightly by alignment, gaps, and evaluation instant. Note that `up=0` still counts as a **sample** for a failed scrape.
- Check **Query inspector** to see the interpolated query and step sent by Grafana. Inspector proves what Grafana requested, whereas true collection cadence must be verified against actual scrapes.
- With remote storage, federation, downsampling, or recording rules, **effective series cadence** may differ from the original target scrape interval. Base window sizing on the cadence of the data actually queried.

Note: **Panel Min interval** and **Prometheus query Min step** are related but distinct; changing Min interval should not be relied upon to update the `scrape_interval` input to `$__rate_interval`.

## 5. Applying `$__rate_interval` Properly in PromQL

### 5.1. Requests/Second from a Counter

Suppose the app exports `http_requests_total` with `service` and `env` labels:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      env="staging"
    }[$__rate_interval]
  )
)
```

Here `rate(...[$__rate_interval])` computes the **per-second** growth rate over Grafana’s chosen window. `sum` aggregates across series after each counter’s resets are handled individually. The resulting unit is **requests/second**, not “requests inside the window.”

To keep services separated for comparison:

```promql
sum by (service) (
  rate(
    http_requests_total{
      env="staging",
      service=~"checkout|payment"
    }[$__rate_interval]
  )
)
```

**Apply `rate` before `sum`**, because `rate` must detect counter resets per individual series. `rate(sum(http_requests_total)[...])` is invalid/inequivalent and requires a subquery; never sum raw counters before handling resets.

### 5.2. HTTP 5xx Error Rate and Error Ratio

Error rate (errors/second):

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      env="staging",
      status=~"5.."
    }[$__rate_interval]
  )
)
```

Error ratio, returning a **0–1 fraction**:

```promql
sum(rate(http_requests_total{service="checkout",env="staging",status=~"5.."}[$__rate_interval]))
/
sum(rate(http_requests_total{service="checkout",env="staging"}[$__rate_interval]))
```

In Grafana, pick unit **Percent (0.0–1.0)** when the query outputs ratios. If you multiply by `100` in the query, use **Percent (0–100)**. Never display `0.02` as `0.02%` when the query did not multiply by `100`.

**Warning:** if traffic is zero or no 5xx series exist in the range, denominator or numerator can be empty/undefined. `$__rate_interval` only tunes the calculation window; it **does not turn “No data” into 0 errors** or solve zero-traffic ratio semantics.

### 5.3. P95 Latency from a Classic Histogram

Suppose the source exports bucket metric `http_request_duration_seconds_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout",
        env="staging"
      }[$__rate_interval]
    )
  )
)
```

`rate` runs **on each bucket counter**, then sums across `le` before passing to `histogram_quantile`. The output is **estimated p95 in seconds** from the buckets. Pick seconds as the unit; Grafana can format values into milliseconds cleanly.

For p95 **per service**, keep `service` in the aggregation: `sum by (service, le)(...)`. **Native histograms** use different queries from classic histograms; do not append `_bucket` to native metrics lacking classic bucket series.

### 5.4. Do Not Blindly Apply to Gauges, Logs, or Traces

Never apply `rate()` to gauges like temperature, used memory, or queue depth when you want the current level. For gauges:

```promql
process_resident_memory_bytes{job="checkout-api"}
```

is already a timestamped numeric measurement; use Time series or Stat with bytes unit. `$__rate_interval` does not make memory readings “more accurate.”

Likewise, `$__rate_interval` is documented for **Prometheus queries**, not as a universal automatic window for Loki LogQL or Tempo trace lookups. On multi-signal dashboards, use it on Prometheus counter rates while giving Loki and Tempo their own native query/range semantics. Keep incident timestamps aligned across all three to correlate signals.

## 6. Zooming, Panel Width, and Statistical Meaning

`$__interval` normally changes whenever a user:

- Picks 15 minutes, 1 hour, 1 day, or 7 days in the dashboard time picker.
- Brushes/zooms onto a chart sub-range.
- Resizes panel width or changes **Max data points** where Grafana uses them to compute resolution.

Because `$__rate_interval` incorporates `$__interval`, the rate window also scales. Example:

| Context | Example `$__interval` | Scrape interval | Computed rate window |
|---|---:|---:|---:|
| Close 15m view, wide panel | 5s | 15s | 60s |
| 1-hour view | 30s | 15s | 60s |
| 1-day view | 2m | 15s | 2m15s |
| 7-day view | 10m | 15s | 10m15s |

These `$__interval` values are **illustrative only**, not fixed values Grafana produces for every layout or configuration. For the same metric, two panels of different widths can receive different resolutions.

### What a “Smoothed” Curve Means

With a 60-second `rate()` window, a 20-second error burst appears as a sharp peak. Over multiple days when the window widens to 10 minutes, that same burst gets **averaged** over ten times as much time and looks far lower. This is a **change in measurement semantics**, not just pixel density.

Therefore:

1. Long-term overview dashboards should keep reasonable resolution to avoid overwhelming series/point counts.
2. When investigating brief incidents, narrow the time range to shrink the rate window and reveal bursts.
3. When strict cross-range comparability of a “5-minute average rate” is required, use a **fixed `[5m]` window**, provided it safely spans the scrape cadence and matches statistical requirements.
4. Never title a panel `5-minute error rate` if its query uses `[$__rate_interval]` and can expand to 10 minutes. Name it `HTTP 5xx rate (adaptive window)` or explain it in the description.

**Distinction:** `$__rate_interval` picks a **sample-safe window for rate**, not a guarantee that every spike survives. To catch sub-30s bursts when scraping every 30s, revisit collection cadence, instrumentation, and monitoring goals—increasing Grafana plot points alone cannot help.

## 7. `rate`, `irate`, `increase`: Do Not Swap Their Meanings

| Function | Output | Best fit | Notes with `$__rate_interval` |
|---|---|---|---|
| `rate(counter[window])` | Average growth **per second** over window | Traffic, error rates, counter velocity; relatively steady alerts | Useful default for rate panels |
| `irate(counter[window])` | Instantaneous rate estimated from the **last two samples** in window | Highlighting fast-moving chart spikes | Still needs ≥2 samples; much noisier than `rate`; large windows mainly widen search for the final pair |
| `increase(counter[window])` | Estimated total counter increase over window (extrapolated per PromQL semantics) | Asking how many events occurred in a **defined period** | `$__rate_interval` makes the window vary with zoom; no longer a fixed “5-minute count” |

Examples:

```promql
sum(irate(http_requests_total{service="checkout"}[$__rate_interval]))
```

Fits fast-twitch visual inspection when noise is acceptable. For error-rate alerting, `rate()` over an explicit window is usually preferred.

```promql
sum(increase(http_requests_total{service="checkout"}[5m]))
```

Represents estimated total increase **over 5 minutes** at each evaluation timestamp. Do not swap `[5m]` for `[$__rate_interval]` while keeping the title “Requests in the last 5 minutes” if the variable can expand to 1 minute or 20 minutes.

Crucially, alert evaluations and recording rules running inside Prometheus/alerting backends need **concrete range selectors**; never rely on frontend variables like `$__rate_interval` since Prometheus cannot evaluate unexpanded Grafana macros.

## 8. How to Verify `$__rate_interval` Expanded Correctly

### Step A — Verify Target Scrape Cadence

In your lab environment, look up the `scrape_interval` of the queried job—for instance, `checkout-api` scraped every 15 seconds. Compare it against the **Scrape interval** configured on the Prometheus data source and query **Min step** if set.

Do not judge query correctness just because data source “Save & test” succeeded: that checks connectivity, whereas scrape cadence must be verified against config and live samples.

### Step B — Inspect Query Before and After Interpolation

In Grafana:

1. Open **Explore → Prometheus** or a comparable panel query editor.
2. Enter:

   ```promql
   sum(rate(http_requests_total{service="checkout"}[$__rate_interval]))
   ```

3. Select a 1-hour time range and run the query.
4. Open **Query inspector / Inspect** (exact name varies by version) to view the query and request sent to Prometheus. Locate where `[$__rate_interval]` expanded into a concrete duration, e.g., `[1m]` if formula and config yield that result.
5. Zoom in short and zoom out long, re-run, and compare expanded range selectors alongside step.

Record **the actual observed values**; do not claim every environment must expand to 1 minute, because results depend on scrape interval and resolution settings.

### Step C — Compare All Three Forms

Using the same metric, labels, and time range, build three queries:

```promql
# A: adaptive rate window
sum(rate(http_requests_total{service="checkout"}[$__rate_interval]))
```

```promql
# B: panel-resolution window
sum(rate(http_requests_total{service="checkout"}[$__interval]))
```

```promql
# C: fixed 5-minute window
sum(rate(http_requests_total{service="checkout"}[5m]))
```

**Note:** these are three separate queries; lines starting with `#` are PromQL comments where supported by the editor. Remove comment lines if your editor rejects them.

Comparison:

- When zoomed very tight, **B** can return No data / gaps if `$__interval` shrinks below sample spacing.
- **A** generally stays stable thanks to its scrape-based floor.
- **C** preserves identical 5-minute window semantics across all time ranges, yet smooths short bursts even when zoomed in.
- When zoomed far out, **A** can widen past 5 minutes and render smoother curves than **C**.

Do not expect dramatic differences on every dataset: scrape cadence, metric behavior, step, caching, and point budgets all influence results.

## 9. Typical Errors and Root Causes

| Symptom | Causes to check | How to fix |
|---|---|---|
| `rate(metric[$__interval])` goes empty on zoom | Window narrower than sample cadence; fewer than two samples | Switch to `$__rate_interval` and verify scrape interval |
| `rate(metric[$__rate_interval])` still empty | Wrong metric/labels; target down; stale series; misconfigured interval; too few samples | Inspect `up`, target config, raw counter, and inspector |
| Traffic suddenly looks flat over 7 days | Rate window grew with resolution | Note window explicitly; drill down to incident or fix `[5m]` when 5m rate is needed |
| Chart shows heavy sawtooth / jagged spikes | Window too short, scrape jitter, counter resets, real bursty traffic | Compare `rate` vs. `irate`; check raw series and scrape health |
| Two panels on same metric disagree | Different time range, `$__interval`, Min step, Max data points, or labels | Compare interpolated queries and query options |
| Histogram p95 near 0 or nonsensical | Unit mismatch, missing buckets, wrong `le` aggregation, too-short window | Verify `_bucket` metric, histogram query, and unit |
| Huge numbers from `increase` | `$__rate_interval` widened when zoomed out | Use a fixed range selector when counting growth over a fixed period |
| Zero HTTP 5xx visible | No 5xx series emitted yet, wrong status regex, or missing data | Verify labels and data completeness; never assume 0 blindly |
| `$__rate_interval` fails in Prometheus UI | Grafana variable unexpanded outside Grafana | Substitute concrete duration or copy interpolated query into Prometheus UI |
| Dashboard queries feel sluggish | Excessive series, huge range, tiny step, duplicate panel queries | Optimize selectors/aggregation/step; inspect Inspector and backend |

### `No data` Is Not `0`

When Prometheus omits a series because `rate()` lacked samples, Grafana displays **No data**. That differs from returning a series valued at `0` requests/second. Never tack on `or vector(0)` purely to hide configuration bugs without checking series and label semantics: a naive fallback can emit unlabeled series or mask genuine telemetry loss.

### Long Windows Cannot Fix Broken Pipelines

`$__rate_interval` is a query-window selection technique—it **cannot recover** lost metric samples. If exporters crash, scrapes drop repeatedly, labels churn, or counters are mis-instrumented, fix ingestion/instrumentation. Wider windows may collect enough samples to draw a line while hiding real outages underneath.

## 10. Lab: Using Accurate Scrape Intervals and Observing Zoom Effects

**Scenario:** a Grafana dashboard monitors service `checkout` via Prometheus. Some targets scrape every 15 seconds while another job may scrape every 30 seconds. Learners must build a request-rate chart usable from 15 minutes out to 24 hours and explain every shift.

### Prerequisites

- Accessible Grafana with a **Prometheus data source** and permission to create/edit panels in a lab folder.
- An actively incrementing counter; if `http_requests_total` is absent, substitute a valid counter and record real labels/metrics.
- Confirmed scrape interval of the target job from Prometheus config or admin UI—never guess from chart lines.
- Familiarity with opening **Explore**, **Query inspector**, and adjusting **time range**, **Max data points** / **Min step** where exposed.

### Procedure

1. **Inspect raw data:** run `http_requests_total{service="checkout"}` in Explore. Observe raw counter progression and timestamps before computing rates.
2. **Confirm scrape interval:** record the job’s scrape cadence and the value set in Grafana’s data source / query Min step; note whether they match.
3. **Create Query A:** `sum(rate(http_requests_total{service="checkout"}[$__rate_interval]))`; save as Time series, unit requests/second, description “Grafana adaptive rate window.”
4. **Create Queries B & C for comparison:** `[$__interval]` and `[5m]` with identical filters; keep queries separate rather than summing them together.
5. **Inspect at 15m, 1h, and 24h:** record `$__interval`, actual interpolated range selector, and visual smoothness from Query inspector.
6. **Test Min step in lab:** if a job scrapes every 30s while default is 15s, set a matching Min step and observe Query A’s window change. Never modify production dashboards arbitrarily.
7. **Check missing-data scenarios:** inspect a window with target downtime / missed scrapes if available. Explain why `$__rate_interval` neither invents data nor proves health.
8. **Check query load:** check series count, query latency, or payload size in inspector. Over long ranges, avoid forcing tiny steps purely for denser lines.
9. **Add error ratio / p95:** apply `$__rate_interval` consistently across `rate()` calls on matching series types; verify labels, units, and aggregations.
10. **Summarize findings:** write a short note explaining how you chose interval settings, what shifted on zoom, and when `[5m]` is the better choice.

### Submission Evidence

| Evidence | Pass criterion |
|---|---|
| PromQL Queries A/B/C | Clearly distinguishes `$__rate_interval`, `$__interval`, and `[5m]` |
| Verified scrape interval | States exact job/series and verification source |
| Query inspector across ≥2 ranges | Shows actual interpolated range selectors, not guesses |
| Hand calculation table | Computes `max($__interval + scrape, 4 × scrape)` accurately for ≥2 cases |
| Zoom-in / zoom-out visuals | Explains No data or smoothing using sample structure |
| Unit / aggregation setup | Requests/s, error ratio, and p95 carry accurate units |
| Min step commentary | Explains why it must align with scrape interval |
| Limitations note | Does not treat adaptive intervals as a fix for lost telemetry |

### Self-Check Questions

1. Prometheus scrapes every 15s; Grafana computes `$__interval=10s`. What is `$__rate_interval` and why?
2. Prometheus scrapes every 30s; Grafana computes `$__interval=2m`. What duration does the variable expand to?
3. Why can `rate(counter[$__interval])` go blank on close zoom even when `up=1`?
4. What distinguishes **scrape interval**, **query step**, and **range-vector window**?
5. Why does the formula include both `4 × scrape_interval` and `$__interval + scrape_interval`?
6. Does replacing `[5m]` with `[$__rate_interval]` inside `increase()` preserve the meaning “increase over 5 minutes”?
7. Grafana thinks scrape is 15s while the job actually scrapes every 60s. What failure can occur and where do you fix it?
8. Viewing 7 days hides a 20-second error burst. Can you conclude the outage never happened?
9. Will `$__rate_interval` run verbatim in the standalone Prometheus UI without Grafana?
10. Why can lowering Max data points alter the smoothness of a query using `$__rate_interval`?

## 11. Rules for Operational Dashboards

1. **Start from real data:** verify counter names, labels, scrape cadence, and collection health.
2. **Use `$__rate_interval` for Prometheus counter rates** when charts must adapt across zoom levels, especially to avoid sample-starved windows.
3. **Keep Grafana informed of real scrape cadences:** verify data source Scrape interval and query Min step, especially across jobs with differing cadences.
4. **Never equate rate window with query step:** a plotted point can reflect a multi-minute average rate even when adjacent points sit seconds apart.
5. **Keep fixed windows for fixed metric definitions:** when SLOs, incident analysis, or reports require 5-minute rates, hard-code the interval and document its semantics.
6. **Verify before optimizing:** use Query inspector and live Prometheus metrics to inspect range, step, series counts, lag, and No data causes.
7. **Never let resolution adjustments hide evidence:** when metrics look abnormal, pivot over the exact same time range to Loki logs and Tempo traces via configured signal links.

**Key takeaway:** `$__rate_interval` lets Grafana choose **a rate calculation window suited to scrape cadence and resolution**, rather than creating extra samples or redefining metrics. Mastering its formula, scrape-interval inputs, and sample-starvation failure modes keeps Prometheus dashboards readable across zoom levels while preserving rigor during incident investigation.

### Official References

- [Grafana — Prometheus template variables, `$__rate_interval`](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).
- [Grafana blog — Rate interval for Prometheus rate queries](https://grafana.com/blog/2020/09/28/new-in-grafana-7.2-rate-interval-for-prometheus-rate-queries-that-just-work/).
- [Prometheus — Query functions: `rate()`, `irate()`, `increase()`](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Prometheus — Querying basics: range vectors and time](https://prometheus.io/docs/prometheus/latest/querying/basics/).
