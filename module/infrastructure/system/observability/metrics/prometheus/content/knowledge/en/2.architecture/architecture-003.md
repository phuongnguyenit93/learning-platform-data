# Relationship Between Scrape Intervals, Rule Evaluation, and Queries

## Lesson Objectives

After this lesson, learners will be able to:

1. Distinguish three independent time cadences in Prometheus: **scraping**, **rule evaluation**, and **PromQL queries**.
2. Explain which data samples a value displayed in Grafana or an alert is computed from, at what point in time, and why latency occurs.
3. Choose appropriate scrape intervals, evaluation intervals, PromQL windows, and query steps based on resolution, latency, load, and storage budget.
4. Identify the root causes of missing data, sawtooth/stepped graphs, delayed alerts, or missed rule evaluations.

This lesson belongs to the **Architecture** section of `OBSERVABILITY_METRICS_PROMETHEUS`. Prometheus operates a time-series metrics system: discovering targets via service discovery and relabeling, periodically scraping endpoints, attaching labels and storing samples in the TSDB, executing PromQL, recording rules, and alerting rules, and then serving Grafana or forwarding alerts to Alertmanager. Understanding the timing relationships among these operations is essential for designing accurate monitoring and controlling cardinality and performance.

## 1. Three Time Cadences in One Architecture

`scrape_interval`, `evaluation_interval`, and query timestamp/`step` answer three different questions:

| Activity | Driving Clock | Input | Output | Key Point to Remember |
| --- | --- | --- | --- | --- |
| **Scrape** | `scrape_interval` in global config or per `scrape_config` | `/metrics` endpoint of targets after discovery and relabeling | Samples with labels and timestamps written to TSDB; `up` status | Produces the **raw data** that downstream stages read |
| **Rule evaluation** | Global `evaluation_interval` or per-rule-group `interval` | PromQL queries reading data already in TSDB at evaluation time | Recording rules create **new time series**; alerting rules update alert state | Does not call `/metrics` directly and does not wait for a specific scrape to finish |
| **PromQL query** | Requested query timestamp; range queries also take `start`, `end`, and `step` | Raw series and recording rule series already stored in TSDB | Instant vectors, range graphs, scalars, etc. returned to API, Prometheus UI, Grafana | Can be queried at any time, independent of the two schedules above |

The three activities are coupled by **data**, not by a single shared clock. Changing the scrape interval does not automatically change rule group schedules or Grafana panel refresh rates.

```mermaid
flowchart LR
    A["Exporter / application<br/>/metrics"] -->|scrape_interval| B["Prometheus scrape manager"]
    D["Service discovery +<br/>relabeling"] --> B
    B -->|write samples| C[("TSDB + WAL")]
    C -->|read PromQL on schedule| E["Rule evaluator<br/>evaluation_interval / group interval"]
    E -->|recording rules write new samples| C
    E -->|alert pending / firing| F["Alertmanager"]
    C -->|/api/v1/query or /query_range| G["Query engine / API"]
    G --> H["Grafana / Prometheus UI"]
```

**Distinguishing two ways PromQL is queried:** the rule evaluator is a scheduled consumer of the query engine; users and dashboards invoke the engine on demand. The same PromQL expression can be evaluated at different timestamps and yield different results because the scraped samples available at those moments may differ.

## 2. Scrape Cycle: When Does a Value Actually Appear?

Prometheus collects metrics by calling target endpoints at scrape timestamps. When a scrape succeeds, samples carry timestamps and a label set identifying the series, for example:

```text
http_requests_total{job="demo-api",instance="localhost:8080",code="200"} 12035
```

With `scrape_interval: 15s`, the **configuration target** is to scrape roughly every 15 seconds for that target. Actual timestamps can drift due to scheduler execution, network latency, slow exporters, or scrape failures. You cannot assume a target always has samples at exact `:00`, `:15`, `:30`, `:45` marks.

- `scrape_timeout` limits how long a single scrape may wait and **must not exceed** the target's scrape interval.
- When a target scrape fails, the Prometheus-generated metric `up{job=...,instance=...}` takes the value `0` for that attempt; success is `1`. `up` does not prove all application metrics are valid.
- Application metric samples no longer returned can become **stale**; a target disappearing from discovery differs from a target still existing but failing to scrape.
- `relabel_configs` determines targets and labels **before** scraping; `metric_relabel_configs` filters/transforms certain samples **after** scraping before ingestion. Neither step creates a new collection schedule.
- Written samples are historical data: Prometheus does not retroactively update old numbers when an exporter changes between scrapes.

For example, if an exporter reports a counter increasing from `100` to `160` over 15 seconds, Prometheus only sees the samples at both ends of the interval. For counters, `rate(...[5m])` computes the average per-second rate across data points inside the window, handling counter resets and extrapolation; it does not observe each individual request occurring between scrapes.

## 3. Evaluation Cycle: Rules Read Samples Already Present

`evaluation_interval` sets the default cadence for evaluating **recording rules** and **alerting rules**. Individual rule groups can specify their own `interval` to override the default. Rules within the same group share a single evaluation timestamp; under normal behavior, they execute sequentially so a later rule can reference the output of an earlier recording rule. Separate groups can run independently. Some versions/configurations support concurrent execution of independent rules, though you should not assume that behavior by default.

At evaluation timestamp `t_eval`, a recording rule executes its PromQL expression at that timestamp and writes the result as a sample of a new metric. For example:

```promql
sum by (job) (rate(http_requests_total[5m]))
```

If saved by a recording rule named `job:http_requests:rate5m`, the new series gets samples at the **rule group cadence**, say every 30 seconds, even though the underlying `http_requests_total` series are scraped every 15 seconds. Querying this recording metric directly only sees results **already computed and written**; refreshing a dashboard faster does not force the recording rule to rerun.

Alerting rules also evaluate via PromQL, but update state transitions `inactive → pending → firing`:

- When the expression first returns a series satisfying the condition, the alert enters `pending` if `for` is configured.
- `for: 5m` requires the condition to continue holding across evaluations for at least that duration. The exact moment it becomes `firing` depends on the evaluation schedule, not millisecond-level precision.
- `keep_firing_for` (if configured) can keep an alert firing for a period after the condition stops holding, reducing alert flapping.
- Prometheus sends firing alerts to Alertmanager; grouping and notification delays in Alertmanager are a separate latency layer.

If a rule group takes too long to evaluate relative to its `interval`, the next evaluation of **that same group** may be skipped. Recording series will have gaps; alerts may react late. Therefore, monitor evaluation duration and missed evaluation iterations.

## 4. Query Cycle: Which Point in Time Does Data Reflect?

### 4.1 Instant Query

`/api/v1/query` evaluates an expression at a single **evaluation timestamp** `t_query`, defaulting to the time the query is received if `time` is not passed. For example:

```promql
http_requests_total{job="demo-api"}
```

For a normal instant vector selector, Prometheus uses **the latest sample whose timestamp does not exceed `t_query`**, within the valid lookback window (`lookback delta`). By default the lookback window is typically **5 minutes** and is configurable; if a series has been marked stale, Prometheus does not keep using old samples past that staleness marker. This explains why a query at 10:00:20 may show the value from a 10:00:15 sample, or return no series at all even though data existed earlier.

### 4.2 Range Query and `step`

`/api/v1/query_range` evaluates an expression repeatedly at timestamps from `start` to `end`, spaced by `step`. For example, `step=30s` requests graph points at 10:00:00, 10:00:30, 10:01:00... These timestamps are **PromQL result evaluation timestamps**, not commands to scrape targets at those exact times.

- `step=10s` over data scraped every 30 seconds can return repeated equal points for gauge/instant selectors; it increases the number of query points without creating new raw data.
- `step=5m` over data scraped every 15 seconds can hide short spikes on the graph; the raw samples remain in TSDB (within retention).
- Grafana has its own panel **refresh** schedule (for example 10 seconds) and automatically selects/adjusts `step` based on time range length, panel width, and Min step. A 10-second refresh does not mean Prometheus scrapes or evaluates rules every 10 seconds.
- A range selector such as `metric[5m]` is the **input data window** looking back 5 minutes at *each* evaluation step; it differs from `step=30s`, which is the **spacing between output steps**.

### 4.3 `rate` Needs a Sufficiently Long Window

`rate(counter[window])` needs at least two matching samples inside the window to calculate a rate; a window too short relative to the scrape interval easily leads to `No data`, frequent gaps, or unstable results.

A practical operational rule of thumb is using a rate window of at least roughly **4 times the scrape interval**, and often longer to tolerate delayed scrapes or missed samples. With `scrape_interval=15s`, `rate(http_requests_total[5m])` is typically much more resilient than `rate(...[15s])`. Longer windows smooth data and also make sudden changes show up more slowly. For alerts requiring fast detection, choose the window based on sensitivity and acceptable noise.

In Grafana, `$__rate_interval` is a **Grafana variable**, usually computed as `max($__interval + scrape_interval, 4 * scrape_interval)`. Configure the data source's scrape interval or Min step to match the real targets. **Do not copy this Grafana variable into recording/alerting rules files** run directly by Prometheus; use an explicit window such as `[5m]` there.

## 5. Timeline Example: Three Asynchronous Activities

Consider the **illustrative ideal** schedule below; timestamps are chosen to highlight phase offset rather than guarantee real scheduler behavior:

- Target scrape succeeds every 15 seconds at `10:00:00`, `10:00:15`, `10:00:30`, `10:00:45`.
- Rule group evaluates every 30 seconds at `10:00:05` and `10:00:35`.
- User executes instant queries at `10:00:22` and `10:00:42`.

| Timestamp | Event | Latest Readable Data Assuming No Errors/Delays |
| --- | --- | --- |
| 10:00:00 | First scrape | Raw sample at 10:00:00 |
| 10:00:05 | Rule evaluation #1 | Reads raw samples up to 10:00:00; recording output at evaluation #1 |
| 10:00:15 | Second scrape | Raw sample at 10:00:15 |
| 10:00:22 | User query | Raw query sees 10:00:15 sample; recording query sees result #1 |
| 10:00:30 | Third scrape | Raw sample at 10:00:30 |
| 10:00:35 | Rule evaluation #2 | Reads raw data up to 10:00:30; writes new recording output |
| 10:00:42 | User query | Raw query sees 10:00:30 sample; recording query sees result #2 |
| 10:00:45 | Fourth scrape | New raw sample continues to be written |

Two notable phenomena:

1. **Raw metric values change before recording metrics:** after the 10:00:15 scrape, a dashboard querying raw metrics directly shows new data, while a dashboard using the recording rule still sees the 10:00:05 result until the 10:00:35 evaluation.
2. **A query does not mean a scrape:** rerunning the query at 10:00:23 can return the same value as 10:00:22 because neither a new sample nor a new recording output exists yet.

```text
Time:           :00     :05     :15     :22     :30     :35     :42     :45
Raw scrape:      S               S               S                       S
Rule group:              E                               E
User query:                              Q                               Q
TSDB:            raw0    rec0    raw1            raw2    rec1            raw3

S = scrape; E = evaluation; Q = query; rec = recording rule output.
Illustrative timestamps are relative only and do not guarantee order if
scrape and evaluation occur closely together or experience execution latency.
```

## 6. Applicable Sample Configuration

Assume a demo application exposes `http_requests_total` at `http://localhost:8080/metrics` and Prometheus runs on a machine that can reach this address. This is an **example configuration**; adjust targets for your actual environment.

**`prometheus.yml`**

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

rule_files:
  - "rules/traffic.rules.yml"

scrape_configs:
  - job_name: demo-api
    static_configs:
      - targets: ["localhost:8080"]

  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
```

**`rules/traffic.rules.yml`**

```yaml
groups:
  - name: api-traffic
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total{job="demo-api"}[5m]))

      - alert: HighRequestRate
        expr: job:http_requests:rate5m{job="demo-api"} > 100
        for: 5m
        keep_firing_for: 2m
        labels:
          severity: warning
        annotations:
          summary: "High request rate on job {{ $labels.job }}"
          description: "5-minute average throughput exceeded 100 req/s continuously for 5 minutes."

      - alert: DemoTargetDown
        expr: up{job="demo-api"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Unable to scrape target {{ $labels.instance }}"
```

**Reading the example accurately:**

- Each target is scraped roughly **every 15 seconds**; timeout is **10 seconds**.
- The `api-traffic` group runs roughly **every 30 seconds**; the recording rule `job:http_requests:rate5m` uses counter samples inside the **5-minute** window at evaluation time.
- The `HighRequestRate` alert only transitions to firing after the expression stays continuously true across evaluations for at least **5 minutes**. The 5-minute rate window and `for: 5m` are **two different mechanisms**: one smooths input data, while the other requires the condition to persist.
- `DemoTargetDown` only handles targets **still present in the scrape list whose scrape fails** (`up=0`). If a target is removed from discovery, the `up` series can disappear; add presence monitoring, such as `absent(up{job="demo-api"})`, when a job must always exist.
- If demo traffic does not actually emit `http_requests_total`, the recording rule produces no output series; that does not mean Prometheus creates application metrics automatically.

Test expressions yourself in the Prometheus UI or via the API:

```promql
up{job="demo-api"}
http_requests_total{job="demo-api"}
rate(http_requests_total{job="demo-api"}[5m])
job:http_requests:rate5m{job="demo-api"}
time() - timestamp(http_requests_total{job="demo-api"})
```

The last expression measures **the age of the latest application sample** at query time; values can vary across series and do not prove the exporter is healthy.

You can validate syntax using the tool bundled with Prometheus:

```bash
promtool check config prometheus.yml
promtool check rules rules/traffic.rules.yml
```

These commands are practical instructions to run in an environment with `promtool`; writing this lesson does not imply those commands were run against a live Prometheus instance.

## 7. Observation Latency and Alerting Latency

Consider an event occurring at time `t0`, such as a service starting to return HTTP errors. The detection path typically includes:

1. **Waiting for sample:** the event must update the metric exposed by the exporter; then Prometheus must scrape successfully and ingest the sample. If the event happened just after a scrape, you typically wait nearly one full scrape interval.
2. **Waiting for PromQL window to reflect the signal:** `rate(...[5m])` reads data from the past 5 minutes. The average error level can rise gradually, especially if many healthy requests preceded it.
3. **Waiting for rule evaluation:** alerting rules only check on the group schedule, so newly ingested data might not be evaluated immediately.
4. **Waiting for `for`** (if set): the condition must hold across evaluations for the required duration.
5. **Waiting for delivery and notification:** sending to Alertmanager and Alertmanager's grouping, wait, and repeat parameters can add further delay.

There is no exact formula like "delay is always `scrape_interval + evaluation_interval`". Under favorable conditions, that gives intuition for the **scheduling wait component** before accounting for window length, `for`, and notifications; actual latency also depends on trigger conditions, metric emission timing, failed scrapes, query speed, and scheduler timing.

With the configuration above, `DemoTargetDown` can need at least one failed scrape, then up to one evaluation interval to detect, and roughly `for: 1m` to become firing. If using a rule based on `rate(...[5m])`, detecting spikes can be slower even when all schedules are very fast.

### Balancing Three Dimensions

| Adjustment | Potential Benefit | Cost or Limitation |
| --- | --- | --- |
| Decrease `scrape_interval` (30s → 15s) | More raw points; faster change detection | Increases requests, ingestion, CPU, WAL, storage, and exporter load |
| Decrease `evaluation_interval` (1m → 30s) | Recording and alerting rules check more often | Increases rule queries; risk of overload with heavy expressions or high cardinality |
| Decrease query_range `step` (1m → 10s) | Graph has more evaluated points | Increases query load and returned payload size; does not increase raw sample resolution |
| Shorten `rate[window]` (5m → 1m) | More sensitive to brief fluctuations | Noisier, easier to lack samples if scrapes fail/lag |
| Increase `for` (1m → 10m) | Fewer false alarms from brief spikes | Sustained alerts arrive later |
| Increase Grafana refresh interval | Dashboard queries Prometheus less often | Viewers see metric updates more slowly |

## 8. Failure Scenarios Commonly Confused with One Another

| Symptom | Timing/Data Cause to Check | First Verification Step |
| --- | --- | --- |
| Dashboard refreshes but numbers don't change | No new scrape or recording evaluation yet; panel reads a recording metric | Compare `timestamp(raw_metric)` with `timestamp(recording_metric)` |
| `rate(...[30s])` is empty even though `metric` has values | Window too short, fewer than 2 counter samples | Try `rate(...[5m])`, compare against scrape interval and failed scrapes |
| Graph has repeated/stepped points | Query `step` is smaller than scrape resolution or recording interval; steps reuse latest sample | Check `step`/Min step config and actual metric interval |
| Target up but application metrics vanish | Exporter stopped emitting metric or labels changed; series may be stale | Query raw metric by `job, instance`, inspect `/metrics` endpoint |
| Target vanished from discovery | Corresponding `up` series is gone; `up == 0` may not catch it | Check Targets/Service Discovery page; check relabeling and `absent()` per business need |
| Recording rule lags or has gaps | Rule query takes too long, skipping evaluation turns | Check Rules page, duration metrics, evaluation failures, missed iterations |
| Alert arrives late despite fresh data | Evaluation cadence, PromQL window, `for`, Alertmanager grouping/delivery | Check Pending/Firing state and timestamps from scrape to rule |
| Raw query works but recording metric differs | Recording rule has its own interval, label grouping, or window; output hasn't rerun | Compare recording expression, label set, `interval`, and timestamps |
| Query keeps returning "stale" results for a while | Instant selector uses latest sample within lookback; or exporter supplies timestamps | Check timestamps, staleness, and lookback; avoid treating old values as fresh data |
| Prometheus resource usage spikes after lowering intervals | Ingestion, TSDB cardinality, rule queries, and dashboards increase | Measure active series, scrape count, and query/rule duration before and after |

Useful internal metrics to verify operation (depending on version and configuration):

```promql
# Healthy targets and scrape duration.
up
scrape_duration_seconds

# Actual measured scrape intervals.
prometheus_target_interval_length_seconds

# Were group evaluations missed because execution took too long?
increase(prometheus_rule_group_iterations_missed_total[15m])

# Number of failed rule evaluations.
increase(prometheus_rule_evaluation_failures_total[15m])

# Number of active series in TSDB.
prometheus_tsdb_head_series
```

If `scrape_duration_seconds` approaches `scrape_timeout`, investigate exporter/network causes before shortening the scrape interval further. If a rule group repeatedly misses iterations, setting an even smaller `evaluation_interval` usually worsens the problem.

## 9. How Performance, Labels, and Cardinality Interact

Every distinct set of label values creates a separate time series. For example, `http_requests_total{job,instance,method,code,route}` can produce many series if each dimension has many values. Adding `request_id` or URLs containing user IDs into labels causes series counts to explode, straining **all three cadences**:

- Scraping must receive and write more samples; TSDB/WAL consume more CPU, memory, and disk.
- Recording rules must read and aggregate more series; evaluation duration easily exceeds the interval.
- Dashboard queries must scan and transfer more results; lowering `step` multiplies the calculations further.

For example, with 20 instances, 5 methods, 6 HTTP codes, and 100 normalized routes, **a single metric** can create up to roughly `20 × 5 × 6 × 100 = 60,000` series if all combinations occur. This is an illustrative count, not a measurement of a real system.

Practical principles:

1. Use labels with finite, operationally meaningful value sets (`job`, `instance`, `method`, `code`, normalized route). Avoid per-request, session, or UUID values.
2. For grouped rates, **compute `rate` first and then `sum`**: `sum by(job) (rate(http_requests_total[5m]))` lets each series handle counter resets before aggregation.
3. Use recording rules for expensive expressions reused frequently, but record only necessary aggregation levels; recording rules also consume TSDB resources.
4. Re-evaluate `scrape_interval`, `evaluation_interval`, and `step` against observability SLOs, processing time, and series volume; speeding up everything simultaneously can trigger overload.
5. When data experiences ingestion delay (especially when receiving data from external sources), consider `query_offset` per rule group or global `rule_query_offset` on supported Prometheus versions, trading logical latency to evaluate on completed data.

## 10. Timing Analysis Lab Exercise

**Context:** A system scrapes every 30 seconds, a rule group evaluates every 1 minute, Grafana refreshes every 10 seconds with range query `step=15s`, and a recording rule computes `sum(rate(http_requests_total[2m]))`.

**Task 1 — data properties.** Within one minute, the panel may refresh 6 times; roughly 4 range query steps are plotted per minute of graph, yet each target only has roughly 2 scrapes and the recording rule produces roughly 1 new result. Explain why frequent refreshes do not create new data.

**Task 2 — fixing an empty query.** If `rate(http_requests_total[30s])` returns unstable or empty results, try `[2m]` or longer and check available sample counts. With a 30-second window and 30-second scrape interval, window boundaries plus phase drift can leave only one usable point.

**Task 3 — distinguishing incidents.** Suppose `up{job="demo-api"}` returns `1` while `job:http_requests:rate5m` is empty. Check sequentially: whether the app exposes `http_requests_total`, whether the counter has enough samples for `rate`, whether the rule file is loaded, whether the rule group has errors, and whether the `job` label was modified during relabeling.

**Task 4 — estimating load risk.** If scraping is tightened from 30 seconds to 10 seconds, scheduled scrapes increase roughly **3x** for the same number of targets. This does not guarantee 3x more accurate data; inspect exporter resources, scrape duration, series count, ingestion, and query load.

**Self-check questions:**

1. Why does a query with `step=5s` not mean there is a new metric sample every 5 seconds?
2. Is a recording rule recomputed by its rule group schedule or every time Grafana opens a panel?
3. How does `rate(counter[5m])` differ from `for: 5m` in temporal meaning?
4. If `up == 0` does not appear when a target vanishes from discovery, what should be checked?
5. When a rule group misses evaluations, should you default to lowering the interval to detect faster?

**Guided answers:** (1) `step` is the PromQL evaluation cadence; (2) by the rule group schedule; (3) input sample window versus how long an alert condition must persist; (4) discovery, staleness state, and target presence, potentially using `absent()`; (5) no—reduce expression/series cost or adjust capacity and evaluation cadence first.

## 11. Production Design Checklist

- [ ] Determine how quickly anomalies must be detected and how much alert noise is acceptable.
- [ ] Choose scrape interval and scrape timeout suited to exporter response times; verify scrape success.
- [ ] Use PromQL windows with sufficient samples, especially for counter rates; weigh window length against signal latency.
- [ ] Set rule group intervals based on actual evaluation duration and latency targets; monitor missed iterations.
- [ ] Keep Grafana refresh, `query_range` step, recording interval, and raw scrape interval clearly separated.
- [ ] Design alert `for` and Alertmanager routing/grouping for real operational response goals.
- [ ] Cap label cardinality; measure ingestion, TSDB, rule, and query cost before and after changes.
- [ ] Verify using timestamps, `up`, rule state, and internal metrics rather than relying solely on charts.

## References

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_interval`, `scrape_timeout`, `evaluation_interval`, rule query offset, scrape configuration.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule groups, intervals, execution, and missed evaluations.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, pending/firing, `keep_firing_for`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range queries, lookback, staleness.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/api/v1/query_range`, `step`.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__interval`, `$__rate_interval`.
- [Prometheus — Recording rule best practices](https://prometheus.io/docs/practices/rules/): naming conventions and aggregation.
