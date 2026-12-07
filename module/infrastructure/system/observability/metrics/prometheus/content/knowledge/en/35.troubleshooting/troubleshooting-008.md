# Counter Resets, Too-Short Rate Windows, and Unexplained Data Spikes

## Objectives, Scope, and Opening Scenario

In the **Troubleshooting** chapter of module **OBSERVABILITY_METRICS_PROMETHEUS**, operators use Counters, scraping, and PromQL to track request rates, application errors, bytes transferred, retries, latency, and infrastructure health. When a Prometheus/Grafana chart suddenly spikes or vanishes, it can stem from **real traffic**, a **Counter reset on process restart**, a **too-short `rate()` window**, **missed scrapes**, **changed series labels**, **overlapping HA scrapes**, or **wrong aggregation ordering**.

This lesson answers three questions: **did the Counter value truly reset; are there enough samples inside each window to compute a rate; and is a chart spike proof of a real event or an artifact of sampling/querying?**

After this lesson, learners can:

1. Distinguish Counters from Gauges; understand restarts, resets, wrap-arounds, instrumentation bugs, and label shifts.
2. Explain `rate`, `increase`, `irate`, and `resets` on a Counter **per individual series**.
3. Accurately read the differences among **cumulative totals**, **average rates**, **estimated instantaneous rates**, and **event counts over an interval**.
4. Know that `rate`/`increase` require at least two samples and extrapolate to window boundaries.
5. Choose range selectors holding multiple scrape samples; avoid confusing `scrape_interval`, `evaluation_interval`, Grafana `step`, and `$__rate_interval`.
6. Use `up`, `count_over_time`, `resets`, `process_start_time_seconds`, and API/target data to classify anomalies.
7. Spot broken `rate(sum(counter))` queries and explain why `sum(rate(counter))` is required.
8. Separate genuine bursts from scrape jitter, missed scrapes, target restarts, false resets, HA overlap, TSDB/downsampling, and dashboard aliasing.
9. Inspect individual Counters before concluding a service's total request rate.
10. Compute error ratios, histogram latency, and throughput without double-counting traffic or mis-aggregating quantiles.
11. Write recording/alerting rules with sound windows and data-quality guards.
12. Use `promtool test rules` with steady, reset, and scrape-gap fixtures to verify expectations.
13. Compare raw samples against PromQL instant/range queries at identical timestamps.
14. Execute an ordered runbook, read-only staging lab, exercises with answers, and acceptance checklist.

**Scope:** Focuses on Prometheus Server, time-series data model, scraping, discovery/relabeling, PromQL, TSDB, Grafana, and recording/alerting rules. Agent mode lacks a local PromQL query engine; if metrics flow to Thanos/Mimir/Cortex or remote storage, identify the **query owner** and backend dedup/downsampling behavior. Examples use **hypothetical** data rather than production observations. Task `SPECIAL_NOTE` is empty; no extra constraints outside the prompt are added.

## 1. Four Symptom Types to Classify Immediately

### 1.1. All Look Like "Spikes" Yet Have Different Causes

| Symptom | Observed behavior | First suspicion | Verification |
| --- | --- | --- | --- |
| Raw Counter plunges abruptly | 90,000 → 700 | Restart/reset or target switch | `resets`, `process_start_time_seconds`, pod restarts |
| `rate` vanishes | Panel No data when zoomed in | Window holds 0–1 samples, stale/scrape gap | `count_over_time`, `up`, scrape interval |
| `irate` spikes sharply for a few steps | 0 → 120/s → 0 | Real burst, jitter, or last two samples only | Raw timestamps/values, compare `rate[5m]` |
| `rate` impossibly huge | Jumps hundreds-fold on rollout | Collision between two exporters, false reset, label collision | `instance`, `pod`, `job`, SD/relabel |
| Service total dips then climbs | Instance lost or changed labels | Target churn, restart, missing series | Per-instance rates, `up`, `present_over_time` |
| Non-integer `increase` | 12.7 events | Extrapolation, not fractional Counter storage | `rate * window_seconds`, raw samples |
| Histogram p99 jumps out of proportion to QPS | Tail latency shift or bucket issues | Bucket reset, low traffic, quantile error | `rate(_bucket)`, `_count`, histogram config |
| Panel changes across zoom levels | Peaks appear/disappear on zoom | Query step, `$__rate_interval`, resolution/downsample | Grafana Query Inspector, API step |

**Do not rush to raise all timeouts, slap on `clamp_min`, or smooth graphs.** First establish metric type, raw samples, timestamps, and query execution path.

### 1.2. Diagnostic Flowchart

```mermaid
flowchart TD
    A["Grafana shows spike / No data"] --> B{"Raw Counter still has series?"}
    B -->|No| C["up / target / stale / relabel / retention"]
    B -->|Yes| D{"Did Counter decrease?"}
    D -->|Yes| E["resets + process_start_time + restart / false reset"]
    D -->|No| F{"Window has >=2 samples?"}
    F -->|No| G["scrape interval / missed scrape / rate window"]
    F -->|Yes| H{"Computed rate per series before sum?"}
    H -->|No| I["Switch to sum(rate(...)) / check HA dedup"]
    H -->|Yes| J["Compare rate/irate, timestamps, step, traffic / deployment"]
    E --> J
    G --> J
    J --> K["Classify real burst, missing data, reset, or artifact"]
```

### 1.3. Minimum Incident Evidence

Record:
- UTC time, panel/datasource, query expression, query range, and actual `step` sent.
- Metric type `counter`/`gauge`/`histogram`/`summary` via `/metrics` and instrumentation.
- `job`, `instance`, `cluster`, `namespace`, `pod`, and `replica` where applicable.
- Actual scrape interval/timeout, target `up`, and sample timestamps.
- Raw values **before and after the spike**, not solely screenshots of aggregated curves.
- Process/Pod restarts and config/relabel/deployment events.
- Prometheus version, backend, and whether HA dedup/downsampling applies.

A PNG showing only a `rate` line without labels or timestamps is rarely **sufficient evidence** for a conclusion.

## 2. What a Counter Is and How Resets Differ from Real Decreases

### 2.1. The Counter Contract

A Counter measures a **cumulative total** of events or processed amounts: `http_requests_total`, `bytes_sent_total`, `retries_total`. For **a single time series identified by one labelset**, a Counter:
- Increases or stays constant while the process continues running.
- May reset back to a small value when the process/exporter restarts or resets state.
- Does not represent instantaneous "currently active" levels like open connections, free RAM, or queue depth.

Example:

```text
# job="api", instance="pod-a:8080"
UTC       http_requests_total
10:00:00  1000
10:00:15  1015
10:00:30  1030
10:00:45    20  <-- process restart/reset happened between scrapes
10:01:00    35
```

At 10:00:45 the Counter drops `1030 → 20`. `rate()` detects **a decrease between adjacent float samples** and adjusts for the reset algorithmically. This is not "-1010 requests."

### 2.2. A Counter Reset Does Not Prove a Process Restart

A Counter value can drop due to:
- Application or exporter restart.
- A stateful exporter keeping old labels while re-reading a newer database/log offset.
- An instrumentation library resetting counters on deploy/reload.
- Source A and Source B sharing the same Prometheus labelset (target identity collision), interleaving values from unrelated logical Counters.
- Broken instrumentation: the metric is non-monotonic.
- System/device counter wrap-around or sampling change (instrumentation-dependent).

**`resets(metric[...]) > 0` proves only that PromQL observed decreases**, not that Kubernetes restarted the container. Cross-check `process_start_time_seconds`, Pod status, exporter logs, and targets/labels.

### 2.3. A Drop on a New Labelset Is Not a Reset of the Old Series

Two series:

```text
http_requests_total{instance="pod-a",version="v1"}  1030
http_requests_total{instance="pod-a",version="v2"}    20
```

are **two distinct labeled series**, not one series decreasing. `sum(...)` may look like a drop while `v1` goes stale and `v2` starts; per-series `resets` reads 0. Inspect **series identity and label churn** before claiming "Counter reset yet `resets()` missed it."

### 2.4. Do Not Use `delta`/`deriv` as a Counter Fix

- `delta(v[...])` and `idelta(v[...])` are for **Gauges**, not Counters.
- `deriv(v[...])` (linear regression slope) also targets Gauges and does not adjust for Counter resets.
- `rate`, `irate`, `increase`, and `resets` are the functions designed for Counters.
- A genuine Gauge can legitimately fall `1030 → 20`, making `rate(gauge)` **misinterpret the drop as a Counter reset** and output nonsense.

If a metric can validly decrease, fix its **metric type/instrumentation** before writing PromQL.

### 2.5. Resets and Unscraped Events Between Scrapes

Suppose at t0 sample = 1000; between t0 and t1 the process serves 80 more requests and restarts, and before t1 the new process serves 20 requests:
- Sample at t1 = 20.
- Prometheus sees **1000 → 20** yet cannot know 80 **pre-restart** requests occurred.
- Reset compensation adds the observable post-reset delta onto the pre-reset sequence.
- No math on just those two samples can **recover events that happened unscraped**.

This is a measurement limit of scraping, not a `rate()` bug. If exact totals are needed for billing/audits, use event logs, durable counters, or transactional stores; metric scraping is observability telemetry, not a financial ledger.

## 3. `rate`, `increase`, `irate`, and `resets`: Right Question, Right Function

### 3.1. `rate(counter[W])` Is the Average Rate Over the Window

```promql
rate(http_requests_total{job="api"}[5m])
```

Unit: **requests/second per series**. Prometheus:
1. Selects samples in the range vector per series.
2. Computes increases while compensating drops treated as resets.
3. Extrapolates toward window edges as needed, accounting for uneven spacing/misses.
4. Divides by window duration to return an **average rate**, not an exact instantaneous rate.

`rate` requires **at least two samples** in the window. With 0 or 1 sample, that series emits no `rate` output (not rate 0).

### 3.2. `increase(counter[W])` Is the Estimated Increase Over the Window

```promql
increase(http_requests_total{job="api"}[5m])
```

Semantically equivalent to `rate(counter[5m]) * 300`, multiplying by the 5-minute window in seconds with reset adjustment and extrapolation. **A result like 12.7 is normal**, even when Counters increment strictly by integers. Do not `round()` it and call it an exact billing count.

Use `increase` when asking "roughly how many requests/errors in 5 minutes?"; use `rate` for recording rules/alerts and per-second throughput.

### 3.3. `irate(counter[W])` Reacts Strictly to the Last Two Samples

```promql
irate(http_requests_total{job="api"}[5m])
```

`irate` uses **the last two samples in the range vector** to estimate short-term rate. `[5m]` sets how far back to **search for the latest two samples**, not an average across 5 minutes.

Benefit: catches brief bursts falling between the final two scrapes. Drawbacks:
- Highly sensitive to scrape jitter and missed scrapes.
- Produces spiky, noisy curves.
- Inside alerts using `for`, noise repeatedly resets pending timers.
- A burst disappears as soon as two newer quiet samples arrive.

Per [PromQL functions documentation](https://prometheus.io/docs/prometheus/latest/querying/functions/), use `rate` for alerting and slow-moving counters; use `irate` for graphing fast-changing Counters when viewers understand its volatility.

### 3.4. `resets(counter[W])` Counts Observed Decreases

```promql
resets(http_requests_total{job="api"}[1h])
```

If a float Counter inside the window holds:
- `100 → 120 → 5 → 25 → 7`,
- `resets` returns **2** when the evaluation window covers all of them.

`resets` counts **decreases between consecutive observed samples**; it neither reads Kubernetes events nor counts unscraped restarts between scrapes. If a process restarts and surpasses its prior count before the next scrape, the drop goes **unseen**.

Native histograms use richer reset rules than tracking a single float bucket ([PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)).

### 3.5. Quick Selection Table

| Function | Question answered | Unit | Samples needed | Typical use |
| --- | --- | --- | --- | --- |
| `rate(x[5m])` | Average increase per second? | events/s | ≥2 | Dashboards, recording/alerts |
| `increase(x[5m])` | Estimated total events over 5 minutes? | events | ≥2 | Observational reports |
| `irate(x[5m])` | Rate between last two samples? | events/s | ≥2 | Burst debug / volatile charts |
| `resets(x[1h])` | How many Counter drops observed? | count | ≥2 | Detect resets / false resets |
| `count_over_time(x[5m])` | How many samples exist in window? | samples | ≥1 | Coverage diagnostics |
| `changes(x[1h])` | How many value changes occurred? | count | ≥2 | Distinct from `resets`; Gauges too |
| `max_over_time(x[1h])` | Highest raw sample value in range? | raw Counter value | ≥1 | **Not** peak request rate |

### 3.6. Why `max_over_time(raw_counter[1h])` Does Not Measure "Peak QPS"

A raw Counter is cumulative, so its maximum sample normally sits right at the end of the hour before reset. It **does not** measure rate. To find the peak of a defined **windowed rate**, use a subquery or recording rule:

```promql
max_over_time(
  (rate(http_requests_total{job="api"}[1m]))[1h:30s]
)
```

This returns the **maximum across rate estimates evaluated every 30s**, not the true 1-second peak. On sparse traffic with 1m scrapes, `[1m]` can be too narrow and return No data; verify sample density before adding subqueries.

### 3.7. Relationship Between Sample Count and Accuracy

Two samples yield a slope while telling **nothing about intermediate variations**. A window holding 20 samples catches resets cleanly and reduces noise compared to two samples, yet smooths short bursts more heavily. Window sizing always balances **responsiveness**, **stability**, **detection lag**, and **sample sufficiency**.

## 4. Window Boundaries and Extrapolation: Decimals, Boundary Drops, and Phase Skew

### 4.1. Range Vectors Exclude the Left Boundary

Per querying basics docs, `metric[W]` spans a **left-open, right-closed** interval. At evaluation timestamp `T`:

\[
(T-W,\;T]
\]

A sample timestamped exactly `T-W` is excluded, while one at `T` is included ([PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)).

For 60s scrapes queried at `12:05:00` with `[1m]`:
- Sample at `12:04:00` is **excluded** on the left boundary.
- Sample at `12:05:00` is included.
- Only **one** sample remains → `rate(metric[1m])` returns no output.

That is why windows equal to `scrape_interval` frequently turn blank despite targets staying `UP`.

### 4.2. Steady Example Without Resets

Suppose 60s scrapes increment a Counter by 60 each minute:

```text
12:00  0
12:01  60
12:02  120
12:03  180
12:04  240
12:05  300
```

At `12:05`, `rate(x[5m])` selects `12:01–12:05` (excluding `12:00`). Slope across samples is **60 requests / 60 seconds = 1 req/s**; extrapolating to the 5-minute edges holds steady at **~1 req/s**, matching `increase(x[5m]) ~300`.

This is a **simple regular case**; when samples lag or skip, algorithmic results can differ from naive subtraction.

### 4.3. Extrapolation Does Not Mean "Inventing Events"

Prometheus extrapolates toward window bounds to avoid hypersensitivity when scrapes misalign with evaluation timestamps. Thus:
- `increase()` rarely equals `last_sample - first_sample`.
- Integer Counters validly yield decimal `increase` outputs.
- Missing edge samples alter estimates.
- Wider windows reduce noise while smoothing short bursts.
- Resets are compensated from observed samples; unscraped events cannot be recovered.

Never treat `increase=37.4` as an instrumentation bug simply for being fractional ([PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)).

### 4.4. Scrape Interval vs Query Step

- `scrape_interval`: how often Prometheus polls the exporter (e.g., 15s).
- `evaluation_interval`: rule group schedule (e.g., 30s).
- `query_range step`: spacing between **evaluation timestamps** when plotting charts (e.g., 1m).
- `range selector [5m]`: historical data window inspected per `rate` evaluation.
- Grafana `$__interval`: computed from time range and panel resolution.
- Grafana `$__rate_interval`: computed from step and **Grafana-configured scrape interval**, tailored for `rate`.

A panel plotting points every 1 minute with `rate(x[5m])` **does not mean the exporter is scraped every 1 minute**. It runs instant `rate` every minute, each reading 5 minutes of samples.

### 4.5. Never Infer Resets from Graph Step Points

A chart stepping at `12:00` and `12:05` plots only those two evaluated instants and hides everything inside the 5-minute gap. To investigate spikes, inspect **raw scraped samples with real timestamps** and carefully tighten query step; smaller steps **never generate raw scrape samples** that were never collected.

### 4.6. Manual Formulas Are Sanity Checks Only

You can estimate roughly:

\[
r_{\mathrm{observed}} =
\frac{\text{reset-adjusted counter increase between two samples}}
{\text{seconds between those two samples}}.
\]

However, this **differs slightly** from Prometheus's multi-sample `rate` with edge extrapolation. Use hand math to verify order of magnitude and direction, then validate against the live PromQL engine/version rather than filing bugs over a few percent boundary extrapolation.

## 5. Too-Short `rate` Windows: Causes, Evidence, and Fixes

### 5.1. Two Samples Are a Minimum, Not a Reliable Baseline

`rate(counter[W])` needs **at least two samples on the same series**. A window holding barely two samples is brittle:
- One missed scrape drops it to one sample → output vanishes.
- One brief burst between scrapes inflates the slope into a giant spike.
- Timestamp jitter alters inter-sample spacing.
- A restart mid-pair hides all pre-reset traffic.
- Target scrape cadence differs from Grafana datasource "Scrape interval."

Always size windows to comfortably hold **multiple samples**, not barely two on paper.

### 5.2. Starting Heuristic: 4× Scrape Interval Window

For steady scrapes, a practical baseline is:

\[
W \geq 4 \times S
\]

where `S` is the target's **actual scrape interval**. This **heuristic** absorbs typical jitter and a single missed scrape, though **not** long exporter outages or heavy scrape delays.

| Actual scrape interval | Fragile narrow windows | Initial test window | Longer window for sparse traffic |
| --- | --- | --- | --- |
| 5s | `[5s]` or `[10s]` | `[20s]` | `[1m]` |
| 15s | `[15s]` or `[30s]` | `[1m]` | `[5m]` |
| 30s | `[30s]` or `[1m]` | `[2m]` | `[5m]`–`[10m]` |
| 60s | `[1m]` or `[2m]` | `[4m]` | `[10m]`–`[15m]` |
| 120s | `[2m]` or `[4m]` | `[8m]` | `[15m]`–`[30m]` |

Depending on metric and SLO, shorter or longer windows fit—grounded in **sample sufficiency, responsiveness, and noise budget**. Never hardcode `[1m]` across every recording rule just because one dashboard defaults to 1 hour.

### 5.3. Count Actual Samples Available in the Window

```promql
count_over_time(
  http_requests_total{job="api"}[1m]
)

count_over_time(
  http_requests_total{job="api"}[5m]
)
```

`count_over_time` counts **observed samples per series**, not HTTP requests. When `count_over_time(...[1m]) = 1`, `rate(...[1m])` returns **no output** for that series. Ten to twenty samples over 5m generally stabilize estimates, though resets, label collisions, and scrape errors must still be checked.

To catch series with fewer than two samples **while holding at least one**:

```promql
count_over_time(
  http_requests_total{job="api"}[2m]
) < 2
```

This **misses series absent altogether** during the query range, because absent series emit no row. Pair with expected target inventory/`up`/`absent_over_time` and dynamic label-churn checks.

### 5.4. Example: 1-Minute Scraping While Grafana Assumes 15 Seconds

- Prometheus target: `scrape_interval=1m`.
- Grafana datasource: `Scrape interval=15s`.
- Panel: `rate(http_requests_total[$__rate_interval])`.
- Panel step: `15s`.

Grafana computes:

\[
\max(15s+15s,\;4\times15s)=60s.
\]

Yet **60s equals the scrape interval**, often catching at most one sample due to left-open bounds and turning panels into No data. The bug is **Grafana's misconfigured scrape interval**, not `rate`. Fixing it to 60s raises `$__rate_interval` to at least 4 minutes.

Per [Grafana `$__rate_interval` docs](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/):
\[
\text{\$__rate_interval} = \max(\text{\$__interval}+S,\;4S).
\]

Here `S` is the configured datasource scrape interval or per-query Min step—it is **not** auto-discovered per Prometheus target.

### 5.5. `$__rate_interval` Is Substituted Solely by Grafana

In Grafana:

```promql
sum by (cluster, service) (
  rate(
    http_requests_total{
      environment="prod"
    }[$__rate_interval]
  )
)
```

Macro `$__rate_interval` belongs to the **Grafana query layer**. Prometheus server and `promtool test rules` reject it unexpanded. Inside recording/alerting rules, use an explicit **fixed window** like `[5m]` aligned across all instances.

### 5.6. `$__interval` Differs from `$__rate_interval`

`$__interval` scales from time range, panel width, and Min step; zooming in shrinks it below the scrape interval. Using:

```promql
rate(http_requests_total[$__interval])
```

breaks panels whenever zoomed in closely. Use `$__rate_interval` for `rate`/`increase` in dashboards after setting accurate `S`. Outside Grafana in recording rules, benchmark fixed windows like `[5m]`.

### 5.7. When Targets Have Different Scrape Intervals

Suppose one Grafana datasource fronts job A (15s scrape) and job B (60s scrape). With datasource `Scrape interval=15s`:
- Job A gets `~60s` `$__rate_interval`—fine.
- Job B needs `~4m` minimum—so Job B flickers No data or spiky.

Fixes:
1. Check `scrape_configs` and job-level overrides in live config.
2. Set datasource `S` for the majority tier or configure per-query **Min step** on slower jobs.
3. On remote backends, check whether downsampling/retention changes effective resolution.
4. Inspect Grafana Query Inspector to see whether macro expansion emitted `[1m]` or `[4m]`.

### 5.8. Do Not Shrink Scrape Intervals Recklessly to Fix Short Windows

Cutting 60s to 5s multiplies 12×:
- Scrape frequency, exporter network/CPU, and Prometheus ingestion load.
- Raw samples, TSDB/WAL/remote-write volume.
- Costs across thousands of targets and high cardinality.

Fix **query windows and datasource configuration** first. Only tighten scrape intervals when SLOs genuinely require finer resolution and capacity plans support it.

## 6. `rate` Shows No Data: Checking Scraping, Staleness, and Labels

### 6.1. Check `up` First, Yet Never Stop There

```promql
up{job="api"}

min_over_time(up{job="api"}[15m])

count_over_time(up{job="api"}[5m])
```

- `up=1`: target scrape succeeded for `job/instance`; **does not prove a specific metric has enough samples for `rate`**.
- `up=0`: target exists and scrape failed.
- **No `up` series**: target absent from discovery or stale/unscraped—not equivalent to `up=0`.
- `min_over_time(up[15m])` returns 0 if any failure was recorded inside the range.
- `count_over_time(up[5m])` counts `up` samples, **not `http_requests_total` samples**.

Check the raw metric too:

```promql
http_requests_total{job="api"}

count_over_time(
  http_requests_total{job="api"}[5m]
)
```

### 6.2. Check Scrape Duration/Timeouts

```promql
scrape_duration_seconds{job="api"}

scrape_samples_scraped{job="api"}

scrape_samples_post_metric_relabeling{job="api"}
```

Prometheus normally emits these per-target scrape metrics (verify exact availability/names per version and path). They uncover:
- Scrapes approaching timeout.
- Sudden drops in scraped sample counts.
- New `metric_relabel_configs` filtering out business samples.
- Discovery shifting endpoints.

If an exporter emitted the Counter yet relabeling stripped it, widening `rate` windows cannot fix it.

### 6.3. Check Sample Freshness

```promql
time() - timestamp(
  http_requests_total{job="api"}
)

present_over_time(
  http_requests_total{job="api"}[5m]
)

absent_over_time(
  http_requests_total{job="api",instance="api-0:8080"}[10m]
)
```

- `timestamp()` yields the timestamp of the instant-selected sample.
- `time() - timestamp(...)` gives sample age in seconds at evaluation time, spotting stale producers.
- `present_over_time` outputs 1 when at least one sample falls in range—**does not guarantee ≥2 samples for `rate`**.
- `absent_over_time` targets specific selectors; broad selectors stay quiet as long as one surviving instance emits samples.

Remember lookback delta and staleness make instant selectors drop out completely, taking `time()-timestamp(...)` with them. Independent target inventories and `up` checks remain essential.

### 6.4. Staleness and Lookback

Prometheus defaults to ~5 minutes lookback on **instant selectors** (`--query.lookback-delta`). Once marked stale, instant vectors stop returning samples at/after the stale marker (from vanished targets or stopped rule outputs). Exporters providing explicit timestamps follow distinct rules.

Range selectors differ:
- `counter[5m]` scans raw samples inside the 5m range directly, needing at least two for `rate`.
- Instant selectors may keep returning a minutes-old sample before staleness kicks in.
- A `rate()` query can vanish even while raw instant Counter queries still show a value (if only one fresh sample lies inside the range).
- Stale series are not float `0`.

Reference: [Prometheus querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).

### 6.5. A Missed Scrape Differs from a Stale Marker

Fixture:

```text
12:00  counter = 100
12:01  counter = 110
12:02  _ (missed scrape)
12:03  counter = 130
```

Under `[5m]` at `12:03`, three samples remain → `rate` computes cleanly with extrapolation. Only restarts, discovery drops, or changed labelsets emit stale markers or break continuity. In `promtool`, `_` marks a **missing sample at that tick**, not a stale marker.

### 6.6. Label Changes Turn Every Series "Brand New"

Before deploy:
```text
http_requests_total{job="api",pod="api-0",version="v1"}  10000
```

After deploy:
```text
http_requests_total{job="api",pod="api-0",version="v2"}     30
```

If queries keep `version`, the brand-new series starts with just 1 sample inside short windows → `rate` turns empty. Even when aggregating away `version` **after `rate`**, each underlying series still needs ≥2 samples first. Decide per instrumentation contracts which labels belong stably vs dynamically—never smash distinct apps into one labelset merely to smooth charts.

### 6.7. Never Hide Missing Series with `or vector(0)`

```promql
rate(http_requests_total[5m])
or vector(0)
```

`vector(0)` appends **one unlabeled zero series**, not per-`job/instance/service` zeros for missing targets. It makes dashboards read "healthy 0" while scraping fails. Zero-fill only when explicit **data contracts** authorize it with intact dimensional labels and separate missing-data alerts.

## 7. Data Spikes: Real Burst, Interpolation Artifact, or False Reset?

### 7.1. An `irate` Spike Can Be 100% Real

Suppose 15s scrapes:

```text
time      counter    delta from prior    interval rate
12:00:00  1000       -                   -
12:00:15  1000        0                  0/s
12:00:30  1060       60                  4/s
12:00:45  1060        0                  0/s
12:01:00  1060        0                  0/s
```

`irate` at `12:00:30` computes **4 req/s** from the latest two samples. `rate(x[1m])` spreads those 60 requests over roughly a minute, giving a **much lower average** (exact value depends on extrapolation/alignment). No contradiction exists: the two functions answer different questions.

Notice you **cannot tell** whether those 60 requests landed inside 1 second or evenly across 15 seconds when scraping every 15s.

### 7.2. Scrape Jitter Creates Rate Fluctuations

Suppose two adjacent scrapes land **8 seconds** apart instead of 15s and the Counter adds 24: `irate` computes **3/s**. Next pair lands 22 seconds apart adding 44: `irate` computes **2/s**. This may reflect shifting traffic or simply timing alignment relative to bursts—impossible to split solely from two points.

Check actual timestamps, `scrape_duration_seconds`, exporter latency, missed scrapes, and raw increments before calling a chart "fake."

### 7.3. Missed Scrapes Create Sawtooth Artifacts

If scrapes succeed at `t0`/`t15`, fail at `t30`, and succeed at `t45`:
- `irate` at `t45` spans `(t15, t45)`.
- It averages the increase across 30s instead of 15s.
- A 15s burst gets flattened or time-shifted.
- `rate[5m]` looks steadier while smoothing brief peaks.

Never shift data arbitrarily via `offset 15s` just to align two graphs visually without timing justification.

### 7.4. False Resets When Two Writers Share One Labelset

Classic relabeling/scrape collision bug:

```text
time      writer/target    Counter emitting identical output labels
12:00:00  exporter A       10000
12:00:15  exporter B          30
12:00:30  exporter A       10050
12:00:45  exporter B          80
```

When ingested into **one time series** via collapsed `job,instance,...` labels (or misconfigured backend dedup), PromQL reads:
- `10000 → 30`: reset!
- `30 → 10050`: +10020 spike!
- `10050 → 80`: reset!

`rate` shoots sky-high without any real traffic surge. **Fix writer identities** cleanly (stop collapsing distinct sources via relabeling) and configure proper HA dedup/partitioning. Never apply `clamp_max(rate,100)` to mask corrupted data.

### 7.5. Real Restarts Often Coincide with Real Traffic Bursts

When an app restarts during deployment, load balancers route remaining traffic onto fewer healthy replicas:
- The restarted Pod's Counter genuinely resets.
- Surviving Pods see real request-rate increases.
- Cluster totals spike from traffic shifts or dip while the new Pod still lacks two samples.
- Autoscaling, 5xx retries, and client retry storms may fire simultaneously.

Check **per-Pod Counters**, restart events, `up`, and load-balancer/ingress request totals together rather than guessing one single factor because timestamps align.

### 7.6. Different Time Scales Create Different Visual Impressions

| Calculation/view | Property | Behavior on a 15s burst |
| --- | --- | --- |
| `irate(x[5m])` at step 15s | Last two samples | Shows sharp peak if burst sits between pair |
| `rate(x[1m])` | 1-minute mean | Moderately smooths burst |
| `rate(x[5m])` | 5-minute mean | Heavily dilutes brief peak |
| `increase(x[5m])` | Estimated 5m increase | Shows magnitude, hides exact sub-window timing |
| `max_over_time((rate(x[1m]))[1h:15s])` | Max of evaluated subquery steps | Captures max only across evaluated ticks |
| 24h zoom dashboard at step 5m | Sparse evaluation points | Easily skips brief multi-second spikes |

**No PromQL interpolation can reconstruct a true 1-second peak from 60-second scrapes** when the entire burst began and ended between polls.

### 7.7. Spikes Can Come from Broken Queries Rather Than Data

Common anti-patterns:
- `rate(sum(counter)[5m:])`: aggregates before reset handling, breaking whenever any Pod restarts.
- Paging alerts on `sum(irate(...))` without `for`/noise budgets.
- Merging raw Counters across colliding labels from two versions/HA instances.
- Calling `delta(counter[5m])` and seeing confusing negative drops.
- Calling `max_over_time(raw_counter[1h])` "peak QPS."
- Calling `rate(counter[30s])` on 60s scrapes.
- Computing error ratios as `sum(rate(errors))/avg(rate(total))` across mismatched populations.

Fix queries and data models before bumping resources or tweaking alert thresholds.

## 8. Rapid PromQL Diagnostics: 12-Query Toolkit

### 8.1. Inspect Current Raw Counter

```promql
http_requests_total{job="api"}
```

Narrow to specific `cluster/namespace/instance`. A cumulative value like 1.5M says nothing about current requests/second.

### 8.2. Check Sample Counts Across Two Windows

```promql
count_over_time(http_requests_total{job="api"}[1m])

count_over_time(http_requests_total{job="api"}[5m])
```

Compare against real scrape interval; total absence of series requires checking `up`/inventory, not solely `count_over_time`.

### 8.3. Check Per-Instance Resets

```promql
resets(http_requests_total{job="api"}[1h])

sum by (job, instance) (
  resets(http_requests_total{job="api"}[1h])
)
```

If metrics fan out by `method`/`status` per instance, summing **adds reset counts across every series**, not Pod restart counts. One process restart can reset a hundred series—`sum(resets(...))=100` **never means 100 Pod restarts**.

### 8.4. Compare 5m vs 1m Average Rates

```promql
rate(http_requests_total{job="api"}[5m])

rate(http_requests_total{job="api"}[1m])
```

Under 1m scraping, `[1m]` frequently drops to No data; never interpret their difference as an error count.

### 8.5. Compare `rate` vs `irate`

```promql
irate(http_requests_total{job="api"}[5m])

rate(http_requests_total{job="api"}[5m])
```

Remember `irate[5m]` inspects the **last two samples**, whereas `rate[5m]` averages across the window.

### 8.6. Verify Proper Aggregation Order

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)
```

Never invert to `rate(sum by(cluster,service)(http_requests_total)[5m:])`.

### 8.7. Check Scraped Sample Counts

```promql
up{job="api"}

scrape_duration_seconds{job="api"}

scrape_samples_scraped{job="api"}
```

A target showing `up=1` yet `scrape_samples_scraped=1` may lack your application Counter entirely.

### 8.8. Cross-Check Process Restarts via Start Time Gauge

```promql
process_start_time_seconds{job="api"}

changes(process_start_time_seconds{job="api"}[1h])

time() - process_start_time_seconds{job="api"}
```

`process_start_time_seconds` is a Unix timestamp Gauge emitted by common client libraries/exporters (not all targets). `changes` counts **value updates within that series**, missing container restarts across label churn or missed scrapes. `time() - start_time` approximates process uptime, not necessarily Pod age.

### 8.9. Inspect Freshness and Presence

```promql
time() - timestamp(http_requests_total{job="api"})

present_over_time(http_requests_total{job="api"}[5m])
```

### 8.10. Count Raw Series Per Label Group

```promql
count by (cluster, service, job, instance, pod) (
  http_requests_total{job="api"}
)
```

Spot cardinality explosions and label identities cleanly—keeping in mind multiple HTTP methods/statuses normally make per-instance count > 1 rather than proving duplicates.

### 8.11. Check Ingested TSDB Cardinality

```promql
prometheus_tsdb_head_series
```

This is a **Prometheus Server self-metric**, not an application Counter. Churning dynamic labels and exploding series slow queries and break continuity without themselves causing Counter resets.

### 8.12. Cross-Check Independent External Signals

If an ingress/load balancer exposes `ingress_requests_total` or matching access logs exist:

```promql
sum by (service) (
  rate(ingress_requests_total[5m])
)
```

Compare trends against application `http_requests_total`. Remember boundaries differ (retries, internal fan-out, health checks), so compare proportionality and contracts rather than expecting identical counts.

## 9. Why `rate` Must Run Per Series Before Aggregation

### 9.1. The Golden Rule

Across multiple targets/instances, write:

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)
```

**Never** apply `rate` to a summed raw Counter via subquery:

```promql
# DO NOT USE for reliable totals when instances reset independently
rate(
  (
    sum by (cluster, service) (
      http_requests_total{job="api"}
    )
  )[5m:15s]
)
```

Because `rate` compensates resets **per individual time series**; summing raw Counters first erases which instance reset. This rule appears directly in [PromQL functions documentation](https://prometheus.io/docs/prometheus/latest/querying/functions/).

### 9.2. Worked Numerical Example: One Pod Resets While Another Climbs

Two series for service `checkout`:

| Timestamp | Pod A Counter | Pod B Counter | Raw Counter sum |
| --- | ---: | ---: | ---: |
| T0 | 100 | 1000 | 1100 |
| T1 | 120 | 1020 | 1140 |
| T2 | 5 (reset) | 1040 | 1045 |
| T3 | 25 | 1060 | 1085 |

On Pod A, `120 → 5` is clearly a reset; Pod B climbs steadily by 20 per step. Evaluating `rate(A)` and `rate(B)` tracks both accurately.

Computing `rate(sum(A+B))` sees the raw sum drop `1140 → 1045` (-95): Prometheus interprets **the entire service sum as resetting**, fabricating a massive wrong increase. Raw sums cease being valid Counters whenever components restart independently.

Therefore:
- **Right:** `sum(rate(A)) + sum(rate(B))` over distinct non-overlapping series.
- **Wrong:** `rate(sum(A+B))`.
- For HA replicas measuring the **exact same traffic**, **deduplicate** prior to aggregation per architecture; `sum(rate(...))` preserves ordering yet still **double-counts logical traffic** on un-deduplicated duplicates.

### 9.3. The Same Rule Applies to `increase` and `irate`

```promql
sum by (cluster, service) (
  increase(http_requests_total[5m])
)

sum by (cluster, service) (
  irate(http_requests_total[5m])
)
```

Always evaluate both **per Counter first**, then aggregate. Summing `increase` validly totals estimated events across disjoint shards; summing `irate` still magnifies noise poorly suited for paging alerts.

### 9.4. Aggregation Can Hide Missing Targets

Suppose a service runs 3 Pods; Pod C goes `UP=0` and loses samples:
- `sum(rate(...))` silently sums only surviving series with valid `rate` outputs.
- It **neither injects 0 for Pod C** nor throws errors.
- Falling total QPS may reflect shifting traffic or a missing telemetry source.

Cross-check expected Pod counts, `up`, and discovery rather than assuming smooth totals mean full coverage.

### 9.5. Preserve `cluster`/`tenant`/`region` Keys in Groupings

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{job="api"}[5m])
)
```

Do not write `sum without(instance,pod)(...)` blindly assuming sources retain `cluster`/`tenant`. Preserve domain boundaries to avoid:
- Blending traffic across distinct clusters when reporting one cluster.
- Mixing production error numerators with staging denominators.
- Hiding a regional scrape outage inside a fleet-wide sum.

Labels must reflect failure domains and ownership; high-cardinality dynamic labels like `request_id` must never be attached per request.

### 9.6. HA Dedup and "Two Sources Measuring One Logical Stream" Bugs

Two HA Prometheus replicas scraping one exporter remote-write two copies to a backend; without proper backend dedup, `sum(rate(http_requests_total[5m]))` doubles QPS. Never "fix" this via:
- `rate(sum(counter))`.
- `avg(rate(counter))` across real disjoint shards.
- Dropping one source randomly when redundancy matters.
- Stripping `cluster` and treating distinct streams as shared.

Verify **HA `replica` labels**, backend query/dedup config, and shard architecture before aggregating. Compare canonical instances against dual replicas at pinned timestamps—this is an identity/architecture issue, not a `rate` reset bug.

## 10. Histograms: Bucket Resets and Misleading Latency Spikes

### 10.1. Classic Histograms Consist of Multiple Counters

A classic histogram:

```text
http_request_duration_seconds_bucket{le="0.1",service="checkout"} 1000
http_request_duration_seconds_bucket{le="0.5",service="checkout"} 1600
http_request_duration_seconds_bucket{le="1",service="checkout"}   1750
http_request_duration_seconds_bucket{le="+Inf",service="checkout"} 1800
http_request_duration_seconds_count{service="checkout"} 1800
http_request_duration_seconds_sum{service="checkout"} 490
```

`_bucket` and `_count` behave as **Counters**; `_sum` also increases monotonically for non-negative durations. `_bucket` values are **cumulative counts up to `le`**, not independent per-bin counts. Process restarts reset every component Counter simultaneously.

### 10.2. Computing p95 Properly on Classic Histograms

```promql
histogram_quantile(
  0.95,
  sum by (le, cluster, service) (
    rate(
      http_request_duration_seconds_bucket{
        job="api"
      }[5m]
    )
  )
)
```

Meaning:
1. `rate(..._bucket[5m])` handles resets **per source series**.
2. `sum by(le,cluster,service)` combines non-overlapping instances cleanly per bound.
3. `histogram_quantile(0.95, ...)` estimates p95 from aggregated bucket rates.

This yields a **linearly interpolated bucket estimate**, not exact trace percentiles. With low traffic or coarse buckets, p95/p99 steps jump abruptly. Never call low-traffic quantization jumps "Counter reset bugs."

### 10.3. Computing Mean Duration from `_sum` and `_count`

```promql
sum by (cluster, service) (
  rate(http_request_duration_seconds_sum{job="api"}[5m])
)
/
sum by (cluster, service) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
```

Empty or zero denominators return empty/`NaN`/`+Inf`; verify traffic volume before alerting on mean latency. Only apply `rate` to `_sum` when observations are strictly non-negative—negative values shrink `_sum` **without resets**, corrupting `rate` ([Histograms and summaries](https://prometheus.io/docs/practices/histograms/)).

### 10.4. Investigating Abnormal Bucket Spikes

When p99 jumps suddenly:
- Inspect `resets(http_request_duration_seconds_bucket[1h])` by `le,instance`.
- Inspect `rate(http_request_duration_seconds_count[5m])` for **observation volume**.
- Inspect `up` and target restarts.
- Verify `le` cardinality and whether deploys shifted bucket schemas.
- Check for `NaN`, missing buckets, or duplicate scrape sources.
- Correlate traces/exemplars at identical UTC timestamps if instrumented.

Never average per-instance p99 values: `avg(p99_instance)` is **not** service p99. Aggregate bucket rates before calling `histogram_quantile`.

### 10.5. Native Histograms Are Single Histogram Samples, Not `_bucket` Series

For native histograms (on supporting Prometheus/backends):

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Key notes:
- `rate` operates directly per series on **native histogram Counter samples**, keeping bucket schemas bundled in one object.
- Native histogram `resets` checks bucket counts, zero buckets, and schema compatibility.
- Ranges mixing **float samples and native histogram samples** may drop series from `rate` output with warnings.
- Native `histogram_quantile` does not take `le` labels like classic `_bucket` series.
- Never guess classic vs native from metric names ending in `duration_seconds`; inspect `HELP/TYPE` exposition and API response types.

### 10.6. Low QPS and Tail Percentiles

With only **6 requests in 5 minutes**:
- `rate(_count[5m])` ≈ 0.02 req/s (ignoring scrapes/extrapolation).
- p99 rests on tiny observations across wide buckets; a single slow request drags p99 drastically.
- Narrow `[1m]` rate filters drop empty buckets or lose samples completely.
- Tail percentiles stay statistically meaningful only above sufficient observation volumes.

During incidents, plot **request count/QPS alongside p95/p99**, verifying boundaries and sample windows rather than screenshotting one p99 spike and claiming 99% of users suffered.

## 11. Error Ratios: Broken Denominators Create Spikes Too

### 11.1. Ratios Divide Two Rates Sharing One Population

Suppose `http_requests_total` carries label `code`:

```promql
sum by (cluster, service) (
  rate(
    http_requests_total{
      job="api",
      code=~"5.."
    }[5m]
  )
)
/
sum by (cluster, service) (
  rate(
    http_requests_total{
      job="api"
    }[5m]
  )
)
```

When labels use `status` instead of `code`, adjust selectors to the real schema. Both sides must align on:
- Identical counter family and measurement boundary.
- Identical `[5m]` window and evaluation timestamp.
- Identical cluster, service, and scrape coverage.
- Denominator covering **all requests**, numerator strictly 5xx or defined errors.
- Sound HA dedup rather than dividing summed numerators by averaged denominators.

### 11.2. Missing Numerator Series Does Not Equal Zero Errors

Exporters often lazily create `code="500"` series **only after the first error**. Prior to any 5xx, division produces **empty** instead of 0%; establish explicit data contracts:
- Pre-initialize bounded labeled Counter series at 0 where feasible.
- Or conditionally zero-fill **based on live valid denominators and healthy instrumentation**.
- While targets/exporters are down, **never** zero-fill as "error rate = 0."

Key-scoped conditional fallback example:

```promql
(
  sum by (cluster, service) (
    rate(http_requests_total{job="api",code=~"5.."}[5m])
  )
  or on (cluster, service)
  (
    0 *
    sum by (cluster, service) (
      rate(http_requests_total{job="api"}[5m])
    )
  )
)
/
(
  sum by (cluster, service) (
    rate(http_requests_total{job="api"}[5m])
  ) > 0
)
```

`>0` (without `bool`) **filters** to strictly positive denominators, dropping zero/negative ones. Whenever the numerator is missing while a positive denominator exists, `0 * denom` injects a key-matched 0; when both sides vanish, no fake row appears.

### 11.3. Near-Zero Traffic Amplifies Error Ratios Wildly

Over 5 minutes:
- 2 requests total with 1 error → **50%** error rate.
- 10,000 requests total with 1 error → **0.01%** error rate.
- Same single failure, vastly different operational urgency.

Error-ratio alerts typically need **minimum traffic or absolute error floors**, not raw percentages alone. Tune `for` windows carefully without silencing huge-traffic outages; consider SLO burn-rate alerts.

### 11.4. Compare Against Absolute Error Rates

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api",code=~"5.."}[5m])
)

sum by (cluster, service) (
  increase(http_requests_total{job="api",code=~"5.."}[5m])
)
```

A spiking error ratio can reflect a **plummeting denominator** rather than rising errors. Chart together:
- Errors/sec.
- Total requests/sec.
- Error ratio.
- Sample coverage / `up`.

A lone ratio line never tells whether failures rose or traffic collapsed.

### 11.5. Never Average Per-Pod Ratios for Cluster Ratios

Wrong:

```promql
avg by (cluster, service) (
  rate(errors_total[5m])
  /
  rate(requests_total[5m])
)
```

Suppose Pod A sees 1/2 errors (50%) and Pod B sees 1/998 errors (~0.1%). Averaging gives ~25%, wholly wrong for **request-weighted service error ratios**. Compute total errors / total requests (`2/1000 = 0.2%`) by summing numerators and denominators separately after per-series `rate`. When labels differ across error and total metrics, align keys with `on`/`ignoring` rather than averaging incomplete Pod fractions.

## 12. Grafana: Zoom, Step, Resolution, and Limits on "Seeing Peaks"

### 12.1. A Panel Is Simply Repeated Evaluations at Stepped Timestamps

When Grafana requests `/api/v1/query_range` with:
- Start `10:00`, End `11:00`, `step=60s`.
- Query `rate(http_requests_total[5m])`.

Prometheus evaluates `rate(...[5m])` at 61 timestamps spaced 60s apart (subject to step alignment) and returns **estimates**. Changing `step=10s` yields more points while keeping the sliding 5m average window stepping every 10s.

**Shrinking `step` increases query evaluations, never adding stored raw scrape samples.** Very small steps produce near-identical points at higher CPU/query cost.

### 12.2. Why Zooming Out Hides Spikes

A 20s burst sits cleanly inside 15s raw scrapes. Across a 24h view using `step=5m`, sparse evaluation points can:
- Dilute the burst inside `rate[5m]`.
- Miss `irate` peaks whenever peak pairs fall between 5m evaluation ticks.
- Hit downsampled backend blocks losing sub-minute granularity.

To investigate, zoom into a 10–20 minute window around the incident comparing **raw Counters**, `rate[1m]`, `rate[5m]`, and `irate[5m]` at matching steps rather than assuming spikes vanishing on zoom-out were fake.

### 12.3. Inspect Query Inspector, Not Just Panel Editor

In Grafana:
1. Open Panel > Inspect > Query (label varies by version).
2. Read the **macro-expanded query** (what did `$__rate_interval` expand to?).
3. Note `step`, time range, datasource, `maxDataPoints`/`Min step`, and raw HTTP response.
4. Re-run via `/api/v1/query_range` directly on the same datasource and timestamps.
5. Verify whether the datasource hits local Prometheus or remote downsampling/HA dedup.
6. Test `[1m]`/`[5m]` changes on a scratch panel rather than editing production dashboards blindly.

[Grafana Prometheus datasource troubleshooting docs](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/) detail `$__rate_interval` and scrape-interval mismatches.

### 12.4. Grafana Stat/Reduce Calculations Can Mislead

Panel reductions show:
- **Last**: final evaluated rate point.
- **Max**: highest among returned query points.
- **Mean**: arithmetic average of evaluated query points, not necessarily raw-event weighted.
- **Total**: sums evaluated rate points—**not request counts** unless properly integrated by step/units.

To answer "how many requests in one hour," never sum `rate` points with `sum_over_time(rate[1h])`. Use `increase(counter[1h])` or properly unit-aligned math.

### 12.5. Remote Backends and Downsampling Are Not Prometheus Bugs

Across Thanos/Mimir/Cortex/remote-read stores:
- Query frontends, caches, compaction, downsampled blocks, and HA dedup apply.
- Outputs, steps, and retention can differ from local Prometheus on identical queries.
- Misconfigured dedup across two remote-writers duplicates series.
- Spikes appearing solely in long-term storage require checking local raw scrapes, ingest paths, and read consistency.

Never tweak local `--query.lookback-delta` or scrape intervals because a remote backend downsamples zoomed-out charts. Identify the **query owner and datasource** first.

### 12.6. When Higher Time Resolution Is Genuinely Needed

If SLOs require catching **1-second peaks** while scraping Counters every 1 minute:
- 60s Counter scrapes physically lack sub-minute timing data.
- Higher scrape rates, custom in-app histograms, or tracing/sampling carry higher resource costs.
- You can instrument an in-app **rolling peak Gauge** with clear reset/window semantics and bounded cardinality.
- Logs, spans, or per-request audit traces also capture sub-scrape bursts precisely.

Never blame "PromQL math errors" for data that was **never sampled**.

## 13. Recording Rules and Alerting Rules: Avoid Amplifying Resets or Missing Coverage

### 13.1. Use Fixed Windows in Rules

In `prometheus.yml`, `evaluation_interval` schedules rule groups (unless overridden). Rules cannot use Grafana `$__rate_interval`; choose fixed windows like `[5m]` aligned to `scrape_interval` and SLO targets.

Example rules file:

```yaml
groups:
  - name: api-request-rate
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(
              http_requests_total{
                job="api"
              }[5m]
            )
          )
      - record: service:http_errors:rate5m
        expr: |
          sum by (cluster, service) (
            rate(
              http_requests_total{
                job="api",
                code=~"5.."
              }[5m]
            )
          )
```

`cluster`/`service` labels are illustrative; match your real data contract preserving failure domains. Name recording metrics consistently without colliding with raw metric names; `service:http_requests:rate5m` exists only after the rule deploys and evaluates.

### 13.2. Alert Detecting Resets Across a Counter Family

```yaml
groups:
  - name: api-counter-quality
    interval: 1m
    rules:
      - alert: APIObservedCounterReset
        expr: |
          max by (job, instance) (
            resets(http_requests_total{job="api"}[30m])
          ) > 0
        for: 2m
        labels:
          severity: info
          team: observability
        annotations:
          summary: "Observed Counter decrease: {{ $labels.instance }}"
          description: >-
            Measures observed resets on at least one Counter
            series; NOT total Pod restarts.
            Check process_start_time_seconds, kube restarts,
            relabeling, and writer collisions.
```

**Illustrative alert only—do not page on it blindly.** Rolling deployments reset Counters normally; correlate continuous firing against deploy timelines. `max by` reports peak resets per family rather than summing status/method fan-outs into bogus restart counts.

### 13.3. Alert: Target UP Yet Counter Lacks Samples

Assuming `http_requests_total` is pre-initialized per target:

```yaml
groups:
  - name: api-counter-coverage
    interval: 1m
    rules:
      - alert: APICounterRateMissingWhileTargetUp
        expr: |
          (
            up{job="api"} == 1
          )
          unless on (job, instance)
          rate(http_requests_total{job="api"}[5m])
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Target UP yet Counter rate missing: {{ $labels.instance }}"
          description: >-
            Inspect exporter metric family, relabeling,
            scrape timing, staleness, label churn, and 0-1 sample gaps.
```

**Limitation:** if a target exposes multiple series and at least one yields `rate`, `unless` treats the target as covered—**minimum presence**, not exhaustive label checks. If a target disappears completely (`up` gone), this stays silent; track target inventory independently.

### 13.4. Rate-Spike Alert Requiring Baseline and Traffic Floor

```yaml
groups:
  - name: api-traffic-anomaly
    interval: 1m
    rules:
      - alert: APIRequestRateSuddenIncrease
        expr: |
          (
            sum by (cluster, service) (
              rate(http_requests_total{job="api"}[2m])
            )
          )
          >
          3 * sum by (cluster, service) (
            rate(http_requests_total{job="api"}[15m])
          )
          and on (cluster, service)
          (
            sum by (cluster, service) (
              rate(http_requests_total{job="api"}[15m])
            ) > 10
          )
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Possible abnormal request rate spike"
          description: >-
            Compares 2m window against 15m baseline above traffic floor.
            Check restarts, scrape data, and per-instance rates
            before concluding a real traffic burst.
```

**Note:** thresholds **3×**, **10 req/s**, and `for: 5m` are purely illustrative and poorly fit sparse services or batch workloads. Always validate production rules with `promtool check rules` and real-label unit tests rather than copying snippets verbatim.

### 13.5. Guard Alerts Against "No Data" Silencing

When a Counter drops across every target, `rate > threshold` stops firing silently. Production alerting splits cleanly into five pillars:
1. **Inventory/availability:** expected targets present and `up`.
2. **Sample coverage:** Counters holding ≥2 samples for `rate`.
3. **Data integrity:** abnormal resets, duplicates, or label drift.
4. **Business SLIs:** QPS, error ratios, latency SLOs.
5. **Rule health:** `prometheus_rule_evaluation_failures_total`, `prometheus_rule_group_iterations_missed_total`.

Critical stacks monitor from an independent Prometheus or HA peer so self-crashes do not silence alerts.

### 13.6. Caution with `for` on `irate` Alerts

```promql
irate(http_requests_total[5m]) > 100
```

can flip true on one evaluation and false on the next pair of samples, continuously resetting `for: 5m`. Alert sustained throughput with appropriate `rate` windows; build burst detectors explicitly around traffic counts and short-window noise budgets.

### 13.7. Syntax Checks Do Not Prove Semantic Correctness

```bash
promtool check rules api-counter.rules.yml
promtool test rules api-counter.test.yml
```

Do not assume those filenames exist automatically; create them from adapted examples. `promtool check rules` checks syntax/structure only—never business math, duplicate samples, missing targets, or restarts.

## 14. Designing Unit Tests: Steady, Reset, Missing Samples, and Too-Short Windows

### 14.1. Test with `promtool` Before Editing Production

Official `promtool test rules` fields:
- `rule_files`: rule YAMLs under test.
- `evaluation_interval`: rule evaluation cadence.
- `tests[]`: independent fixture suites.
- `input_series[].series`: metric name and labels.
- `input_series[].values`: values per `interval`, supporting `_` (missing) and `stale` (stale marker).
- `promql_expr_test[].expr`, `eval_time`, `exp_samples`: verify sample labels and values.
- `alert_rule_test`: verify firing/pending alert state per schema.

Keep green test suites deterministic with concrete `exp_samples`; test empty/insufficient-sample cases using `exp_samples: []`. Never invent non-existent fields like `exp_error` expecting runtime errors to pass.

### 14.2. Isolate Test Rules from Production Rules

Example `rate.rules.yml`:

```yaml
groups:
  - name: rate-fixtures
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
```

This illustrates **unit-test structure**, not an existing file on disk. Production rules preserve `cluster/service/instance` labels per contract rather than collapsing solely to `job`.

### 14.3. Three-Case `rate.test.yml` Suite

```yaml
rule_files:
  - rate.rules.yml
evaluation_interval: 1m
tests:
  - name: steady-two-independent-instances
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",instance="a"}'
        values: '0+60x10'
      - series: 'http_requests_total{job="api",instance="b"}'
        values: '100+120x10'
    promql_expr_test:
      - expr: 'job:http_requests:rate5m'
        eval_time: 10m
        exp_samples:
          - labels: 'job:http_requests:rate5m{job="api"}'
            value: 3
      - expr: 'increase(http_requests_total{instance="a"}[5m])'
        eval_time: 10m
        exp_samples:
          - labels: '{job="api",instance="a"}'
            value: 300

  - name: observed-reset-not-a-process-restart-counter
    interval: 1m
    input_series:
      - series: 'ops_total{job="api",instance="restart"}'
        values: '10 20 30 40 5 15 25'
    promql_expr_test:
      - expr: 'sum(resets(ops_total[6m]))'
        eval_time: 6m
        exp_samples:
          - labels: '{}'
            value: 1
      - expr: 'sum(rate(ops_total[6m]) >= bool 0)'
        eval_time: 6m
        exp_samples:
          - labels: '{}'
            value: 1

  - name: one-sample-is-not-a-rate
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",instance="gap"}'
        values: '0 10 _ 30 _ _ 60'
    promql_expr_test:
      - expr: 'rate(http_requests_total{instance="gap"}[1m])'
        eval_time: 3m
        exp_samples: []
      - expr: 'sum(count_over_time(http_requests_total{instance="gap"}[1m]))'
        eval_time: 3m
        exp_samples:
          - labels: '{}'
            value: 1
```

**Explanation:**
- First test at 10m: Counter `a` climbs 60/min (1/s), `b` climbs 120/min (2/s), summing to 3/s. `increase(a[5m])` evaluates near/at 300 cleanly with steady extrapolation; run against your live `promtool` build to verify exact behavior.
- Reset test: `ops_total` drops once between t3 and t4 (`resets=1`). `rate >= bool 0` confirms non-negative output without overfitting brittle extrapolated decimals.
- Insufficient-sample test: at `t=3m`, `[1m]` catches strictly `t=3m` (since `t=2m` is missing—and even if present would drop at the left edge), leaving `rate` empty and `count_over_time=1`.

**These are expected outcomes for learners to run locally under matching Prometheus/`promtool` versions**—we make no claim to have executed them here. Check any floating-point deltas against your exact binary version rather than tweaking expectations blindly.

### 14.4. Running the Suite (Where Permitted)

```bash
promtool --version
promtool check rules rate.rules.yml
promtool test rules rate.test.yml
```

Place both files in the same directory or adjust `rule_files`. `promtool test rules` runs standalone without touching production servers.

### 14.5. Testing Missed Scrapes vs Stale Markers

```yaml
- name: gap-versus-stale
  interval: 1m
  input_series:
    - series: 'counter_total{instance="a"}'
      values: '1 2 _ 4 stale _ 7'
  promql_expr_test:
    - expr: 'sum(count_over_time(counter_total[2m]))'
      eval_time: 3m
      exp_samples:
        - labels: '{}'
          value: 1
```

This is an illustrative **test-case fragment**, not a standalone file. At `eval_time: 3m`, `[2m]` covers `(1m, 3m]`, excluding `t=1m` (2) on the left edge, skipping missing `t=2m`, and counting `t=3m` (`4`): **count=1**. At `t=4m` a `stale` marker breaks instant selectors; range selectors evaluate raw samples inside the window per their rules. Check timestamps against Prometheus range semantics rather than guessing assertions.

### 14.6. Unobserved Resets

Suppose samples read `100 → 120` between two scrapes even though the process restarted and passed 120 before the next poll:
- `resets(counter[...])` sees zero decreases.
- `process_start_time_seconds` signals the restart if scraped cleanly under unchanged labels.
- Event logs and Kubelet states confirm.
- **No test built from those two raw Counter values alone can reconstruct an unscraped reset.**

Document this sampling boundary inside acceptance criteria.

### 14.7. Testing HA Replica Failover Behavior

Additional test scenarios should cover:
- Two writers observing one logical stream vs two disjoint shards.
- One writer dropping out and later resuming.
- `sum(rate(...))` before/after policy-compliant HA dedup.
- Colliding labels across two sources vs properly separated labels.
- A target reporting UP while its Counter vanishes, firing coverage alerts.

Never treat a passing steady-state total QPS test as proof failover will not double-count.

## 15. Case Studies: From Puzzling Charts to Evidence-Backed Causes

### 15.1. Case A — Zooming In Makes Grafana QPS Vanish

**Hypothetical context:**
- Prometheus scrapes `job=api` every 60s.
- Grafana datasource still sets Scrape interval = 15s.
- Panel uses `rate(http_requests_total[$__rate_interval])`.
- Zooming to 15 minutes shrinks `$__interval`, expanding macro to roughly 60s.

**Symptom:** Panel turns to No data while raw `http_requests_total` and `up=1` stay alive.

**Evidence to collect:**
1. Query Inspector shows `rate(...[1m])`.
2. `count_over_time(http_requests_total[1m])` returns mostly 1 or empty.
3. `count_over_time(http_requests_total[4m])` shows 3–4 samples on steady scrapes.
4. `rate(...[4m])` restores curves cleanly; `resets(...[1h])` is 0.

**Conclusion:** Too few samples in the window, **not zero traffic**. Set Grafana datasource scrape interval to 60s (or configure per-query Min step). Never drop Prometheus scrape intervals to 5s merely to populate a panel without capacity approval.

### 15.2. Case B — Total Request Rate Jumps 100× After Restart

**Context:** Pod A holds a high Counter value and restarts; Pod B stays steady. Recording rule runs `rate((sum by(service)(http_requests_total))[5m:])`.

**Symptom:** Total QPS spikes steeply right after deployment. Raw Pod A drops while Pod B climbs smoothly.

**Diagnosis:**
- `resets(http_requests_total[30m])` confirms an observed decrease on Pod A.
- `sum(raw Counter)` also drops because total raw is not a monotonic Counter.
- `rate(sum(raw))` treats the composite sum as resetting to zero, fabricating huge artificial increments.
- `sum(rate(http_requests_total[5m]))` resolves Pod A's reset cleanly before summing.

**Fix:** Update the recording rule to `sum by(service)(rate(http_requests_total[5m]))`, keeping per-target identity intact prior to aggregation. Verify with restart fixtures and check HA dedup. Never wipe WAL/TSDB or slap `clamp_max` over calculation errors.

### 15.3. Case C — An `irate` Spike Is a Genuine Burst

**Context:** A batch job fires 900 requests in 15 seconds right between two scrapes. Zero restarts; `up=1`.

**Behavior:**
- Counter jumps +900 over one 15s step.
- `irate` across that pair reports ~**60 req/s**.
- `rate[5m]` spreads it over 5 minutes (~**3 req/s** baseline prior to boundary extrapolation).
- A 24h `step=5m` chart omits the spike visible in a 15-minute chart.

**Diagnosis:** Correlate raw sample deltas/timestamps with ingress logs, job schedules, queue depths, and error rates. Once verified against logs, do not dismiss `irate` spikes as bugs—choose the dashboard window matching the operational question.

### 15.4. Case D — False Resets from Two Exporters Sharing Labels

**Context:** Two distinct targets get relabeled onto identical `instance="api"` and matching labels, writing separate Counters into one series identity.

**Symptom:** Raw Counter bounces wildly high and low, `resets` climbs continuously, `rate` explodes impossibly, while actual app traffic stays flat.

**Diagnosis:** Audit target discovery, scrape jobs, `external_labels`, `cluster`/`replica`, and remote-write ingestion. Note some receivers/TSDB paths **reject duplicate or out-of-order samples** instead of interleaving—exact behavior varies by pipeline. Never assume samples always interleave silently.

**Fix:** Preserve unique per-source identities, enable proper HA dedup for redundant polls, or fix SD/relabeling/backend mapping rather than smoothing charts.

### 15.5. Case E — Histogram p99 Spikes Under Very Low Traffic

**Context:** Overnight traffic drops to 5–10 requests per 5m across coarse buckets. One slow request hits a high bucket.

**Diagnosis:** `rate(_count[5m])` confirms sparse samples; `histogram_quantile` outputs a coarse **bucket estimate**; check bucket resets, boundaries, and `NaN`.

**Fix:** Display request volume alongside p99, size windows for adequate observations, tune SLOs for low-QPS regimes, and inspect traces/exemplars per slow request. Never average Pod p99s to smooth statistics.

### 15.6. Case F — New Label Drops QPS to Zero Temporarily

**Context:** Deployment adds a `build_sha` label onto `http_requests_total`. Every release starts a brand-new series while old ones go stale holding only 1 fresh sample initially.

**Diagnosis:** `up=1` yet `rate(new_series[1m])` lacks two samples while `rate(old_series[1m])` ends. `sum(rate(...))` counts only series already holding ≥2 samples, looking like a dip despite steady user traffic (**metric series churn**).

**Fix:** Strip ephemeral/dynamic metadata like `build_sha` from high-frequency Counter labels per data model guidelines (move to an `info` metric), or size rate windows cleanly across rollouts. Never collapse distinct apps into one fake continuous identity.

### 15.7. Case G — `increase` Returns 31.6 Requests

**Context:** `increase(http_requests_total[5m])` returns 31.6 for integer requests without restarts; scrapes do not align on window boundaries and one scrape skipped.

**Explanation:** `increase` extrapolates to range bounds and is an **estimate**—fractional outputs are completely expected. Use durable logs/ledgers for exact billing; never round up with `ceil` and declare "32 requests happened" as exact fact.

### 15.8. Case H — Monthly Dashboard Looks Smooth Where Real-Time Spiked

**Context:** Long-term datasource serves downsampled data; `Last 30 days` queries with `step=10m`, hiding a 30-second QPS spike at `12:01` remembered by on-call engineers.

**Diagnosis:** Coarse steps and backend downsampling smooth brief spikes. Query raw local/backend series inside `11:55–12:10` with steps near scrape cadence. If raw local retention already expired, document data resolution limits rather than guessing whether spikes occurred.

### 15.9. Evidence-to-Cause Lookup Table

| Evidence | Strongest hypothesis | Not yet proven |
| --- | --- | --- |
| Counter drops, `process_start_time` changes | Process restart/reset | All spikes are false |
| Counter drops, source identities interleave | False reset / label collision | Exact count of lost events |
| `rate[1m]` empty, `count_over_time[1m]=1` | Insufficient samples in window | `up=0` |
| `rate[5m]` low, `irate` tall at burst | Short burst or sampling jitter | True 1s peak |
| `rate(sum(raw))` spikes after restart | Wrong aggregation order | Real ingress traffic surged |
| `sum(rate)` doubles via remote HA | Un-deduplicated duplicate streams | Averaging `avg` fixes it |
| p99 jumps on tiny QPS | Low-sample histogram estimation | 99% of users experienced slowness |
| Chart shifts solely on zoom | Step / macro / downsampling | Raw Counter is wrong |
| Fractional `increase` | Boundary extrapolation | App emitted decimal Counter increments |
| `up=1` yet Counter empty | Absent metric / relabel / churn / <2 samples | Target telemetry is wholly healthy |

## 16. 18-Step Runbook for Counter Resets, Rate Windows, and Spikes

### 16.1. Standard Execution Sequence

1. **Pin UTC time window:** capture incident window, exact query, datasource, panel ID, and alert context.
2. **Verify source owner:** local Prometheus, Grafana datasource, Thanos/Mimir/query frontend, or remote store.
3. **Confirm metric type:** Counter vs Gauge, classic vs native histogram, or Summary via exporter exposition.
4. **Capture raw series:** raw Counter values and **sample timestamps** before, during, and after the event.
5. **Inspect labels:** `job`, `instance`, `pod`, `cluster`, `replica`, `service`, and version labels.
6. **Audit scrape config:** real `scrape_interval`, `scrape_timeout`, SD/relabeling, and target inventory.
7. **Check target health:** `up`, `scrape_duration_seconds`, scraped sample counts, and relabel drops.
8. **Count samples:** `count_over_time(metric[W])` across 1m/5m/15m windows relative to actual `S`.
9. **Check Counter resets:** per-series `resets(metric[1h])`, never treating summed resets as Pod restarts.
10. **Correlate restarts:** `process_start_time_seconds`, Pod restarts, logs, deploys, and identity stability.
11. **Compare functions:** `rate[1m]`, `rate[5m]`, `irate[5m]`, `increase[5m]` at pinned timestamps.
12. **Verify aggregation order:** per-series `rate` prior to `sum`, plus HA dedup verification.
13. **Audit Step/Grafana:** `$__rate_interval` expansion, `query_range step`, zoom, `MaxDataPoints`/`Min step`.
14. **Audit ratios/histograms:** zero/missing denominators, bucket schemas, and `_count` traffic floors.
15. **Correlate external traffic:** ingress/LB logs, retry storms, batch jobs, autoscaling, and traces.
16. **Apply minimal targeted fix:** datasource `S`, rate window, relabel identity, exporter instrumentation, HA dedup, or rules.
17. **Canary and re-measure:** raw samples, rates, counts, alerts, TSDB ingestion, Grafana SLOs, and rule evals.
18. **Hand off cleanly:** document root cause, uncertainties, test proofs, rollback/owner, and capacity follow-ups.

### 16.2. Branch 1 — Genuine Counter Reset

**Signals:** same-label raw Counter decreases, `resets>0`, `process_start_time` changes or restart events match timestamps.

**Action:** Normal Counter reset behavior. Investigate why the process restarted (OOM, rollout, crash) and metric continuity rather than turning a Counter into a Gauge to hide resets. If rapid crash-looping leaves too few samples for `rate`, fix process stability and choose resilient windows.

### 16.3. Branch 2 — False Spike from Identity Collision

**Signals:** values alternate as if from two exporters, continuous resets without restarts, targets/relabeling collapsing labels.

**Action:** Restore unique per-writer labels/identities in scrape/remote-write config; inspect OOO/duplicate logs and backend dedup. Never delete TSDB blocks to "erase" bad labels without a data plan.

### 16.4. Branch 3 — No Data from Too-Short Window

**Signals:** `count_over_time(metric[1m])<=1`, `rate[1m]` empty, `up=1`, 1m scrape interval.

**Action:** Fix Grafana datasource scrape interval/Min step so `$__rate_interval` holds multiple samples, or use `≥4×S` windows aligned to `step`. Never report zero traffic.

### 16.5. Branch 4 — Missed Scrapes / Exporter Down

**Signals:** `up=0`, scrape timeouts, or dropping sample counts; raw metric stale/missing, `rate` vanishes.

**Action:** Troubleshoot network/TLS/auth/exporter health/service discovery/filters. Maintain dedicated target-down alerts instead of stretching `rate` windows indefinitely.

### 16.6. Branch 5 — Real Bursts Smoothed by `rate`

**Signals:** large raw Counter jumps, logs/ingress confirm batch/retry bursts, `irate` peaks sharply above `rate[5m]`.

**Action:** Align tool to question: alert sustained load via sound `rate`, inspect bursts via `irate`/logs; capture true 1s peaks only by increasing instrumentation/scrape resolution intentionally. Never mistake window smoothing for service recovery.

### 16.7. Branch 6 — Abnormal Histogram p99

**Signals:** p99 leaps while `_count` QPS is tiny or buckets reset/change schemas.

**Action:** Plot `_count` rates, bucket boundaries, per-`le` resets, native histogram versions, and exemplars/traces. Never average per-Pod quantiles.

### 16.8. Branch 7 — "Total QPS Spike" Caused by Broken Query

**Signals:** `rate(sum(raw))` spikes on Pod restart while `sum(rate(raw))` stays smooth.

**Action:** Fix the recording rule preserving per-instance labels before `sum`, verified with independent restart fixtures. Never swap in `avg(rate(...))` when true total traffic is needed.

### 16.9. Branch 8 — Empty Rate on New Pod Post-Deploy

**Signals:** new Pod shows `up=1` yet holds only 1 sample, changed `version` label, fresh Counter starting at 0.

**Action:** Size windows for sufficient samples and evaluate label churn; never zero-fill absent labels as healthy green metrics.

### 16.10. Branch 9 — Error Ratio Jumps on Tiny Denominator

**Signals:** 50% ratio from 2 requests with only 1 absolute failure.

**Action:** Graph numerator, denominator, and ratio together; add traffic floors and SLO burn-rate patterns. Flag missing denominators as data-quality gaps rather than 0%.

### 16.11. Branch 10 — Local vs Remote Backend Divergence

**Signals:** local raw Counters steady while remote backend queries show duplicates/dedup issues or downsampled shapes.

**Action:** Confirm query owner, HA replica labels, remote-write errors, and backend downsampling/compaction settings. Do not alter local scrape intervals to chase remote query-frontend behavior.

### 16.12. Actions to Avoid

- Deleting WAL/TSDB/PVCs or manually resetting Counters to silence spikes.
- Hiding unclassified spikes behind `clamp_max(rate(...), N)`.
- Zero-filling No Data without verifying target/exporter liveness.
- Summing raw Counters before `rate` when instances restart independently.
- Dropping HA replica labels carelessly, causing double-counting or blind spots.
- Running `delta` on true Counters.
- Pointing paging alerts at `irate` merely for fast reaction.
- Setting ultra-short scrape intervals everywhere without capacity plans.
- Assuming `resets>0` always means OOM/restart or `resets=0` proves zero restarts.
- Treating fractional `increase` outputs as rounding bugs.
- Claiming "1000 req/s" from a 60s Counter jump knowing only 1000 requests arrived within 60s.
- Taking a Grafana PNG without capturing raw labels, timestamps, and query steps.

## 17. Read-Only Staging Lab and Verification Matrix

### 17.1. Lab Environment and Safety Rules

Use an authorized **staging** Prometheus or test namespace. You never need to crash exporters, wipe TSDB, kill Pods, spam thousands of series, or flood millions of requests just to test formulas. **Authoring this lesson executes zero live commands against real environments**; learners/operators collect live evidence safely within permissions.

Preparation:
- Prometheus/`promtool` versions, URLs, and datasource IDs.
- A labeled test Counter `http_requests_total` or `ops_total` with known scrape cadence.
- Read-only Grafana Dashboard/Explore access.
- Access to targets, scrape config, and Pod restart history if on Kubernetes.
- Independent ingress logs/traces for corroboration where available.
- Policy-compliant HTTPS/auth (never pass `-k` skipping TLS checks or leak credentials in CLI flags).

### 17.2. Step 1 — Record Configs and Versions

```bash
prometheus --version
promtool --version
```

From authorized UI/APIs, record:
- **Job-level** `scrape_interval` and `scrape_timeout` (not just globals).
- `evaluation_interval` and rule group intervals.
- Grafana datasource **Scrape interval**, per-query Min step, and query type.
- Query `step`/time range, local vs remote backend, retention/downsampling.
- Labels separating instances/replicas/shards.

If config access is denied, record `INSUFFICIENT_DATA`; never assume 15s defaults everywhere.

### 17.3. Step 2 — Raw Counters and Timestamps

```promql
http_requests_total{job="api"}

timestamp(http_requests_total{job="api"})

time() - timestamp(http_requests_total{job="api"})
```

Pin a single suspect instance with full labels. Instant `timestamp()` inspects the selected sample at evaluation time rather than listing every raw sample; inspect short windows or authorized TSDB tools rather than mistaking stepped `query_range` repeats for raw scrape ticks.

### 17.4. Step 3 — Inspect Resets

```promql
resets(http_requests_total{job="api"}[1h])

process_start_time_seconds{job="api"}

changes(process_start_time_seconds{job="api"}[1h])
```

Expected interpretation:
- `resets>0` → observed decreases per Counter series.
- `process_start_time_seconds` shifts → process restart signal if monotonically exported.
- `resets=0` does not exclude unseen restarts between scrapes.
- Summed `resets()` across `status` labels does **not** equal Pod restarts.

### 17.5. Step 4 — Coverage and Scrape Health

```promql
up{job="api"}

scrape_duration_seconds{job="api"}

scrape_samples_scraped{job="api"}

count_over_time(http_requests_total{job="api"}[1m])

count_over_time(http_requests_total{job="api"}[5m])
```

If raw metrics vanish completely, diagnose presence/expected inventory rather than relying solely on `count_over_time` (which also goes blank). If raw metrics exist yet windows hold 1 sample, `rate` outputs nothing.

### 17.6. Step 5 — Compare Three Calculations on One Source

```promql
rate(http_requests_total{job="api"}[1m])

rate(http_requests_total{job="api"}[5m])

irate(http_requests_total{job="api"}[5m])

increase(http_requests_total{job="api"}[5m])
```

Display in **four distinct panels/series** with clear units:
- `rate` and `irate`: requests/s.
- `increase`: estimated requests/5m.
- `[1m]` fails on 60s scrapes; never call No data zero.
- Compare resets alongside identical windows.
- Check one instance before summing service-wide.

### 17.7. Step 6 — Query API at Fixed Timestamps

Read-only example (where local HTTP is authorized; adapt HTTPS/auth per deployment):

```bash
curl -sS -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode \
  'query=count_over_time(http_requests_total{job="api"}[5m])' \
  --data-urlencode 'time=2026-12-06T04:00:00Z'
```

Adjust the example timestamp to fall within live retention. Re-run `rate`, `resets`, and raw selectors at the identical timestamp so drifting clocks do not skew comparisons.

### 17.8. Step 7 — `query_range` and `step`

```bash
curl -sS -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=rate(http_requests_total{job="api"}[5m])' \
  --data-urlencode 'start=2026-12-06T04:00:00Z' \
  --data-urlencode 'end=2026-12-06T04:10:00Z' \
  --data-urlencode 'step=15s'
```

Repeat with `step=1m` over identical queries, ranges, and datasources:
- Short-lived peaks appearing solely at `step=15s` show **stepped evaluation sampling**.
- Never assume `step=15s` created new scrape samples.
- Neither step recovers missing raw samples.
- Note any downsampling if querying remote backends.

### 17.9. Step 8 — Inspect Grafana Macros

In Query Inspector, record expanded forms:
- Did `$__rate_interval` expand to `[1m]` or `[5m]`?
- What values took `$__interval` and `step`?
- Does any panel Min step override apply?
- Does datasource Scrape interval match actual target `S`?
- Does the datasource query local Prometheus or a central backend?
- Which query points feed Panel Reduce (`Max`/`Last`/`Mean`/`Total`)?

Never send raw `$__rate_interval` straight to Prometheus API expecting server-side substitution.

### 17.10. Step 9 — Verify Aggregation Ordering and HA

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)

sum by (cluster, service, instance) (
  rate(http_requests_total{job="api"}[5m])
)
```

Compare per-instance rates against totals, checking Pod restarts and HA duplicates. Distinct traffic shards should sum properly; doubled totals relative to ingress point to missing HA dedup or mismatched measurement boundaries.

### 17.11. Step 10 — Verify Histograms or Error Ratios

For classic histograms:

```promql
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)

histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Track request volume alongside p95. For status-labeled Counters, verify absolute error rates vs total rates before interpreting ratios.

### 17.12. Step 11 — Run Standalone `promtool` Fixtures

Learners author:
- `rate.rules.yml` and `rate.test.yml` per Section 14.
- Zero production secrets inside fixtures.
- Cases for steady growth, resets, and single-sample windows.
- `promtool test rules`, logging any version tolerances.
- Mark PASS strictly after executing on matching Prometheus/`promtool` versions.

Never run live fault injection on production just to observe resets.

### 17.13. Step 12 — Correlate External Traffic Logs

Compare UTC logs/ingress/traces:
- Any batch jobs, deploys, autoscaling, or retry storms?
- Do restart signals align with raw Counter resets?
- Does ingress request count cover the exact same population as the app Counter?
- Any simultaneous 5xx/latency/queue shifts during the spike?
- Without external traces/logs, mark uncertainty rather than guessing "real" or "fake."

### 17.14. Staging Verification Matrix

| Test | Condition | Expected |
| --- | --- | --- |
| T1 | Counter climbs steady 1/s | `rate[5m]` steady ~1/s |
| T2 | One observed reset | `resets` catches drop; rate never goes negative from reset |
| T3 | Unobserved restart | `resets` may read 0; logs/start time confirm separately |
| T4 | Single-sample window | `rate` emits no output |
| T5 | Missed scrape with ≥2 samples left | `rate` still evaluates with extrapolation |
| T6 | Stale / changed label | Old vs new series cleanly distinguished without zero-fill |
| T7 | `sum(rate())` across two disjoint instances | Sums workload accurately |
| T8 | `rate(sum(raw))` when one instance resets | Side-by-side demonstrates anti-pattern |
| T9 | Two HA writers on one logical metric | Dedup prevents double-counting |
| T10 | Batch burst | `irate` and `rate` diverge meaningfully matching raw deltas/logs |
| T11 | Misconfigured Grafana `S` | Macro expands too narrow; fixing `S` cures No data |
| T12 | Low-traffic histogram | p95/p99 interpreted alongside sample counts |
| T13 | Near-zero denominator error ratio | Error surge separated from traffic collapse |
| T14 | Backend downsampling / zoom | Datasource/step noted without claiming sub-resolution peaks |
| T15 | Vanished target / absent Counter | Health/inventory alerts catch loss without fake zero-fill |

Mark untested or unauthorized fault scenarios `NOT_RUN`. Never break networking or kill Pods in user-facing clusters.

### 17.15. Verification Report Template

```text
INCIDENT_OR_TEST_ID:
UTC_START/END:
PROMETHEUS_VERSION / MODE / DATASOURCE_BACKEND:
METRIC_NAME_AND_TYPE:
JOB / INSTANCE / POD / CLUSTER / SERVICE / REPLICA:
SCRAPE_INTERVAL / SCRAPE_TIMEOUT:
GRAFANA_INTERVAL / RATE_INTERVAL / STEP:
QUERY_EXPRESSION / UTC_EVAL_TIME:
RAW_COUNTER_VALUES_AND_SAMPLE_TIMESTAMPS:
COUNT_OVER_TIME_1M / 5M:
RESETS_1H / PROCESS_START_TIME:
RATE_1M / RATE_5M / IRATE / INCREASE:
UP / SCRAPE_DURATION / SAMPLES_SCRAPED:
RATE_BEFORE_SUM_VERIFIED:
HA_DEDUP_AND_IDENTITY:
INGRESS_LOGS / RETRIES / DEPLOY_EVENTS:
HISTOGRAM_BUCKET/COUNT_IF_RELEVANT:
MISSING_DATA_VS_ZERO:
PROMTOOL_TEST_OUTPUT (if executed):
UNCERTAINTIES / TESTS_NOT_RUN:
ROOT_CAUSE_CLASS:
REMEDIATION / ROLLBACK / OWNER:
VERDICT: PASS | NEEDS_FIX | INSUFFICIENT_DATA | NOT_RUN
```

Reserve **PASS** strictly for live data and tests genuinely executed within authorized scope. Authoring documentation does not substitute for running tests or performing Content QA.

## 18. Scenario Exercises with Answers

All numbers below are **hypothetical**. Answers emphasize proving causes rather than guessing from chart shapes.

### Exercise 1 — Can a Counter Decrease?

`http_requests_total` climbs 1000 → 1200 then drops to 30. Does this prove the application served "-1170 requests"?

**Answer:** No. Valid Counters reset on restarts; `rate` compensates observed drops and `resets` counts them. Check process restarts, exporters, and source identity before concluding root causes.

### Exercise 2 — Does `resets=1` Equal One Pod Restart?

`sum(resets(http_requests_total[1h]))=50` on a Pod emitting 50 status/method series. Did the Pod restart 50 times?

**Answer:** No. `resets` runs **per Counter series**. Summing resets across 50 series produces 50 from one process restart; check `process_start_time_seconds` and Kubernetes events.

### Exercise 3 — Does `resets=0` Guarantee Zero Restarts?

A Pod restarted twice between scrapes yet surpassed its prior count before the next poll. Can `resets` equal 0?

**Answer:** Yes. Resets unobserved across sample decreases cannot be detected from Counter series alone. Check logs and `process_start_time_seconds`.

### Exercise 4 — Is a Dropping Gauge a Counter Reset?

Open connections drop from 100 to 20. Should you wrap `rate(open_connections[5m])` to compensate?

**Answer:** No. That is a Gauge legitimately decreasing; `rate` expects monotonic Counters and misreads the drop as a reset. Use Gauge values/`delta`/`deriv` depending on the question.

### Exercise 5 — Window Matching Scrape Interval

60s scrapes, querying `rate(requests_total[1m])` right on a scrape tick—why No data?

**Answer:** Range `(T-1m, T]` **excludes the left-boundary sample**, leaving at most one sample, below `rate`'s two-sample minimum. Widen the window.

### Exercise 6 — Is the 4× Rule an Absolute Guarantee?

15s scrapes using `[1m]`; if an exporter dies for 3 minutes, is `rate` guaranteed to stay populated?

**Answer:** No. `≥4×S` absorbs normal jitter and single missed scrapes, not multi-minute outages. Monitor `up`/inventory and missing-data alerts separately.

### Exercise 7 — Using `$__interval` Instead of `$__rate_interval`

Zooming in makes `$__interval=5s` on a 30s-scraped target using `rate(x[$__interval])`. Outcome?

**Answer:** `rate(x[5s])` lacks two samples and drops out. Configure accurate datasource `S` and switch to `$__rate_interval`; never put Grafana macros into recording rules.

### Exercise 8 — Misconfigured Datasource Scrape Interval

Job scrapes every 1m while Grafana sets `S=15s` and `step=15s`. Roughly what does `$__rate_interval` expand to?

**Answer:** `max(15+15, 4×15) = 60s`, matching the real scrape interval and risking empty windows. Fix Grafana `S` to 1m or set per-query Min step.

### Exercise 9 — Is `rate` Exact Instantaneous QPS?

A Counter climbs by 100 over 60s; does `rate(x[1m])` prove 100 requests arrived smoothly throughout the minute?

**Answer:** No. It is a window estimate derived from samples and extrapolation. Traffic could have arrived inside 2 seconds; check timestamps/logs/traces to confirm distribution.

### Exercise 10 — How Many Samples Does `irate[5m]` Inspect?

20 samples exist inside `[5m]`. Does `irate` average all 20?

**Answer:** No. `irate` uses strictly the **last two samples** inside the lookback range, unlike `rate`.

### Exercise 11 — Alerting with `irate`

`irate(x[5m]) > 100 for: 5m` flaps despite sustained bursts. What should you inspect?

**Answer:** `irate` swings wildly on the latest sample pair, repeatedly resetting `for`. Switch sustained alerts to `rate` with suitable windows, or design dedicated burst detectors with noise budgets.

### Exercise 12 — Fractional `increase`

`increase(requests_total[5m]) = 12.7` while requests are integers. Is the metric broken?

**Answer:** No. It is an extrapolated estimate; never claim "0.7 requests" occurred. Use event logs/durable counters for exact integer billing totals.

### Exercise 13 — Is One Sample Enough for `rate`?

`count_over_time(x[2m]) = 1`. Should `rate(x[2m])` return 0?

**Answer:** No, it returns no output for that series because ≥2 samples are required; zero occurs when a Counter stays flat **across at least two samples**.

### Exercise 14 — Raw Counter Appears While `rate` Is Empty

Instant selector `x` returns a value while `rate(x[1m])` is empty. Contradiction?

**Answer:** No. Instant selectors match any recent sample inside lookback; 1m range vectors may catch only one sample.

### Exercise 15 — Two-Writer Collision

Two exporters interleave Counter readings `10000, 30, 10050, 80` carrying **identical labelsets**. `rate` skyrockets. Where is the fix?

**Answer:** Source identity, SD/relabeling, and ingestion HA dedup. Never clamp/round rates to cover up false resets.

### Exercise 16 — `sum(rate)` or `rate(sum)`?

Pod A restarts while Pod B climbs steadily. Proper total QPS formula?

**Answer:** `sum by(service)(rate(http_requests_total[5m]))`, running `rate` per series prior to aggregation. `rate(sum(raw))` confuses individual resets and fabricates spikes.

### Exercise 17 — Two HA Replicas vs Two Shards

One logical 100/s stream gets remote-written twice; a script computes `sum(rate(...)) = 200/s`. Sound?

**Answer:** Broken if those are HA duplicates—apply backend/canonical dedup. Sound only when two **disjoint traffic shards** carry distinct requests.

### Exercise 18 — One Pod Vanishes While Total Keeps Printing

A 3-Pod service loses Pod 3 (`up=0`, `rate` gone) while two Pods run. `sum(rate)` prints a number. Does that prove full coverage?

**Answer:** No. Sums only total surviving outputs. Monitor target inventory, `up`, and per-instance coverage independently.

### Exercise 19 — Does `or vector(0)` Restore Missing Per-Service Rows?

When billing request rate drops out, does `rate(...) or vector(0)` emit `service="billing" value=0`?

**Answer:** No. `vector(0)` emits an unlabeled 0; maintain dimensional inventory fallbacks and contracts rather than treating missing data as zero.

### Exercise 20 — Zero Numerator vs Missing Denominator

Error Counter sits at 0 while total requests hold ≥2 samples and positive rate. Error ratio?

**Answer:** 0. Yet when the denominator is missing or 0, never force the ratio to 0—diagnose telemetry presence and validity separately.

### Exercise 21 — Should a 50% Spike Always Page?

A service sees 2 requests in 5m with 1 error (50% ratio, 1 absolute failure).

**Answer:** Require traffic floors, SLO burn-rate policies, and business context. Tiny denominators swing wildly without indicating full outages.

### Exercise 22 — Histogram p99 Across Instances

Pod A shows p99=1s and Pod B shows p99=3s. Is service p99 = `average(1,3) = 2s`?

**Answer:** No. For classic histograms, aggregate `rate(_bucket)` by `le,service` **before** `histogram_quantile`. For native histograms, sum typed histogram rates first.

### Exercise 23 — Latency `_sum` Decreasing

A `_sum` metric records negative observations and drops. Will `rate(_sum)` break?

**Answer:** Yes. Classic histogram/summary `_sum` acts like a Counter only on non-negative observations; negative inputs trick `rate` into reset logic. Fix instrumentation/types.

### Exercise 24 — Zoomed-Out Dashboard Hides Peak

A 15m `step=15s` chart shows a spike absent on a 7d `step=10m` view. Does that prove the 15m spike was fake?

**Answer:** No. Coarse steps, window averaging, and downsampling smooth peaks. Compare raw sources across identical time windows at adequate resolution.

### Exercise 25 — Does `max_over_time(raw_counter)` Measure Peak QPS?

Counter peaks at 5 million at day's end. Can we report 5 million req/s peak?

**Answer:** No. That is the cumulative count, not a rate. Take the max over **evaluated rate estimates** via subquery or recording rules, noting step limits.

### Exercise 26 — Missed Scrape vs Stale Marker

Test values `'100 110 _ 130'`, no stale marker. Will `rate[5m]` definitely go blank at t3?

**Answer:** No. Two+ samples remain inside 5m, so `rate` evaluates with extrapolation. `_` is not `stale` or target removal.

### Exercise 27 — What Does `promtool` Verify?

Steady fixture with two instances at 1/s and 2/s under `sum by(job)(rate(...[5m]))`. Expected total rate?

**Answer:** 3/s when each series measures disjoint traffic and holds sufficient samples. Always assert both values and labels—remember `sum` over two HA copies remains semantically wrong even though unit math compiles.

### Exercise 28 — Verify Causes Before Declaring PASS

`resets>0`, `rate[5m]` spiked, and a deploy happened simultaneously, yet raw labels, scrape gaps, ingress traffic, and aggregation order went unchecked. Can you report "traffic flood caused restarts"?

**Answer:** No. That is mere correlation. Inspect raw values/timestamps, restart signals, HA identity, independent ingress QPS, and exact Grafana queries; report **INSUFFICIENT_DATA** until proven.

## 19. Acceptance Checklist for Counter Resets, Rate Windows, and Spikes

### 19.1. Metric Semantics and Data Sources

- [ ] Verified metric is genuinely a **Counter**; never apply `rate` to normally decreasing Gauges.
- [ ] Confirmed each Counter reflects one logical stream with unique identity labels (zero writer collisions).
- [ ] Distinguished genuine restarts/resets, false ingest resets, wrap-arounds/bugs, and label churn.
- [ ] Interpreted `resets(counter[W])` strictly as **observed decreases**, not Pod restart counts.
- [ ] Cross-checked `process_start_time_seconds` and Pod events before claiming process restarts.
- [ ] Avoided treating `resets=0` as proof zero restarts happened between scrapes.
- [ ] Inspected raw values and **timestamps**, never stopping at aggregated Grafana charts.
- [ ] Avoided treating extrapolated `increase` outputs as exact billing ledgers.

### 19.2. Windows, Steps, and Missing Data

- [ ] Confirmed actual target `scrape_interval`/timeout rather than assuming global defaults.
- [ ] Verified `rate`/`increase` windows hold at least **two samples** per series.
- [ ] Accounted for **`(T-W, T]`** left-open bounds excluding exact left-edge points.
- [ ] Evaluated `W ≥ 4×S` per workload without assuming it survives multi-minute outages.
- [ ] Aligned Grafana datasource Scrape interval and per-query Min step with real `S`.
- [ ] Kept `$__interval` distinct from `$__rate_interval`.
- [ ] Used fixed PromQL windows in recording/alerting rules rather than unexpanded Grafana macros.
- [ ] Checked `count_over_time(metric[W])` alongside `up`/target inventory for coverage.
- [ ] Kept single-sample gaps, zero values, and absent/stale series cleanly separated.
- [ ] Scoped `present_over_time` and `absent_over_time` explicitly against expected inventories.
- [ ] Treated empty `rate` outputs as data-quality gaps rather than silently filling 0.
- [ ] Checked scrape duration, timeouts, metric relabeling, and label churn whenever `up=1` yet rates vanish.

### 19.3. PromQL Execution and Mathematical Soundness

- [ ] Executed **`sum(rate(counter[W]))`**, never `rate(sum(raw counter))` when instances reset independently.
- [ ] Separated **disjoint shards to sum** from **HA replicas requiring dedup**.
- [ ] Preserved `cluster`/`service`/`namespace`/`tenant` failure-domain labels.
- [ ] Accepted fractional extrapolated `increase` results without rounding them into exact event claims.
- [ ] Recognized `irate` reflects the latest two samples rather than a 5m average.
- [ ] Restricted `irate` primarily to volatile debug panels; kept sustained alerts on `rate` with noise budgets.
- [ ] Never equated `max_over_time(raw Counter)` with peak QPS.
- [ ] Aligned numerator/denominator populations in error ratios and guarded against tiny denominators.
- [ ] Classic histograms: per-source `rate(_bucket)` → `sum by(le, key)` → `histogram_quantile`.
- [ ] Native histograms: per-source `rate` on native samples without classic `le` labels.
- [ ] Paired tail latency charts with observation traffic counts instead of averaging Pod p99s.
- [ ] Checked native/float sample mixing, bucket schema compatibility, and API warnings where relevant.

### 19.4. Operations, Testing, and Data Integrity

- [ ] Recorded Prometheus/Grafana datasource owners, `query_range` steps, target labels, and UTC windows.
- [ ] Classified spikes cleanly across real bursts, jitter/scrape-gap artifacts, restarts, HA collisions, and query bugs.
- [ ] Corroborated real traffic bursts against independent logs/ingress/traces.
- [ ] Planned canary, rollback, and ownership before updating scrape, relabel, or rule configs.
- [ ] Prepared `promtool` fixtures covering steady, reset, single-sample, stale/missing, and disjoint instances.
- [ ] Executed zero fault injections or load tests against production merely to complete training.
- [ ] Refrained from wiping TSDB/WAL/PVCs or clamping spikes to hide defects.
- [ ] Configured alerts separating unavailable sources, ratio anomalies, and genuine SLO breaches without calling missing data "healthy zero."
- [ ] Marked unexecuted/unauthorized checks honestly as `NOT_RUN` or `INSUFFICIENT_DATA`.
- [ ] Backed every **PASS / NEEDS_FIX / INSUFFICIENT_DATA** verdict with versions, bounds, and concrete evidence.
- [ ] Recognized documentation authoring does not imply unit/integration test runs or STEP 6 Content QA happened.

## 20. Official References

Consult references matching your **live Prometheus/Grafana versions**. Whenever sample types, native histograms, downsampling, or query backends vary, validate directly against your target binary/backend rather than copying expressions blindly.

- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `irate`, `increase`, `resets`, `count_over_time`, `present_over_time`, `absent_over_time`, extrapolation, and sample-type rules.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): left-open/right-closed range vectors, lookback delta, stale markers, range queries/subqueries, `offset`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant/range queries, `start/end/step`, response/error schemas, and parameters.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/): Counter vs Gauge semantics, raw Counter habits, avoiding absent labeled series.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic buckets, rates, mean/quantiles, negative-observation caveats.
- [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): histogram counter resets, bucket/schema compatibility, and float/histogram mixed ranges.
- [Prometheus — Recording rule best practices](https://prometheus.io/docs/practices/rules/): rate before aggregation, numerator/denominator summation, naming.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): YAML rule groups, evaluation intervals, syntax checking.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for` and alert expression semantics.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules`, `input_series`, expanding notation, `_`, `stale`, `exp_samples`.
- [Prometheus — Promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check rules`, `test rules`, and CLI help.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, scrape interval/timeout, metric relabeling, and `rule_files`.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): metric names and labels creating unique time-series identity.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__rate_interval`, max formula, Min step/Scrape interval.
- [Grafana — Troubleshoot Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): No data from scrape-interval mismatches, macro expansion, and Query Inspector.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): step/resolution, time range alignment, debugging post-restart counter spikes.
