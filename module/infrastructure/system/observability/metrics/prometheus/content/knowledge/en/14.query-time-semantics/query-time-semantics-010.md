# Late-Arriving Data, Clock Skew, and Gaps Affecting Query Results

## 1. Operational problem: "no metrics shown" has multiple causes

Prometheus collects metrics using a **pull** model: the server periodically scrapes application/exporter endpoints, writes samples to TSDB, and PromQL then computes results at user-requested timestamps or chart steps. In the **OBSERVABILITY_METRICS_PROMETHEUS** module, we also use those results for recording rules, alerting rules, and Grafana.

A chart suddenly turning empty does not necessarily mean **the measured value is 0**. It may be:

1. **Late-arriving samples:** data exists at the source yet has not reached the query destination or was recorded with an old timestamp.
2. **Clock skew:** the exporter, client, or intermediate system assigns timestamps skewed relative to Prometheus's clock.
3. **Gaps:** one or more scrapes failed, a target was removed, a metric stopped being emitted, or a rule evaluation was missed.
4. **Wrong time selection:** the chart queries timestamps without qualifying data, the `rate()` window is too short, or the selector went stale.
5. **Data rejected at ingestion:** samples out-of-order, too old, too far in the future, or duplicate timestamps with conflicting values, depending on TSDB mechanism/version.

You cannot solve every case with `or vector(0)`, infinitely extending `[5m]`, or setting "null as zero" in Grafana. Those workarounds can make a system **look healthy while losing observability**.

### Objectives

After this lesson, learners can distinguish types of timestamps, calculate sample freshness, explain staleness/lookback, trace causes of gaps on Graph, recognize ingestion errors or clock skew, and design PromQL/rules that do not mask collection failures.

## 2. Five timestamps to distinguish

| Concept | Who decides? | Example | Impact |
| --- | --- | --- | --- |
| **Event time** | Business application/system | Job finished at 10:00:05 | Describes **when the event happened**, not automatically the sample timestamp |
| **Exposure time** | Application/exporter | `/metrics` returns response at 10:00:20 | Time when the value is exposed via HTTP |
| **Sample timestamp** | Usually Prometheus scrape; occasionally exporter-specified | Sample stored at 10:00:20 | Determines where the data sits on the TSDB time axis |
| **Ingestion/availability time** | Prometheus/receiver/backend | Data queryable at 10:00:23 | Indicates whether data has reached the query destination |
| **Evaluation time** | HTTP `time`, `start/end/step`, or rule schedule | PromQL evaluates at 10:00:30 | Determines which samples the selector picks and what `time()` returns |

These timestamps **do not have to coincide**. For example, a batch finishes at 10:00:05, the exporter exposes gauge `batch_last_success_timestamp_seconds=...` at the 10:00:20 scrape, and a user queries at 10:00:30. **The metric value** is the business time 10:00:05; **sample timestamp** may be 10:00:20; **evaluation time** is 10:00:30.

```mermaid
flowchart LR
    EV["Business event<br/>10:00:05"] --> EX["Exporter builds response<br/>10:00:20"]
    EX --> SCR["Prometheus scrapes / parses<br/>10:00:20"]
    SCR --> ING["TSDB accepts sample<br/>10:00:21"]
    ING --> Q["PromQL evaluates<br/>10:00:30"]
    CLK["Exporter clock<br/>may be skewed"] -. "If exporter attaches timestamp" .-> SCR
    U["time() / timestamp()"] --> Q
```

**Key question:** does "arriving late" mean *the HTTP scrape was delayed*, *the sample carried an old timestamp*, or *a remote backend received the sample after a long delay*? Three scenarios require three different diagnostic paths.

## 3. Practical example: event timestamp vs sample timestamp

Suppose a batch job first completes at **10:00:05 UTC**. The exporter exposes:

```text
# HELP batch_runs_total Number of completed batch runs
# TYPE batch_runs_total counter
batch_runs_total{result="success"} 1

# HELP batch_last_success_timestamp_seconds Unix time of last success
# TYPE batch_last_success_timestamp_seconds gauge
batch_last_success_timestamp_seconds 1765015205
```

These two metric lines **have no sample timestamp field** at the end. When Prometheus scrapes successfully at 10:00:20, the sample usually gets the scrape timestamp. Value `1765015205` is **a Gauge number carrying business time meaning**, not an instruction for TSDB to record the sample at that timestamp.

PromQL:

```promql
# Evaluation time, in Unix seconds
time()

# Timestamp of the sample picked by the selector, in Unix seconds
timestamp(batch_last_success_timestamp_seconds{job="batch"})

# Age of the business event relative to evaluation time
time() - batch_last_success_timestamp_seconds{job="batch"}

# Age of the sample being used, not event age
time() - timestamp(batch_last_success_timestamp_seconds{job="batch"})
```

**The last two subtractions are not equivalent.** An event may have occurred 8 hours ago while the gauge sample describing it is still freshly exposed every 15 seconds by the exporter. Then **event age ≈ 8 hours**, while **sample age ≈ a few seconds**.

> Unix timestamps in this lesson are illustrative examples; verify specific numbers against UTC clocks if running labs. Never take an arbitrary epoch number and interpret it directly as local time.

## 4. Where is the sample timestamp assigned?

In the standard scrape model, exporters emit only metric name, labels, and value; **Prometheus assigns the sample timestamp itself**. Most instrumentation for current-state Counters/Gauges does not need exporters to attach timestamps to say "when the value came from".

However, exposition formats can include an **explicit sample timestamp**. For example, traditional Prometheus text format:

```text
# Sample of a value with an explicit timestamp, in milliseconds.
example_temperature_celsius{sensor="rack-1"} 28.5 1765015205000
```

When a source attaches timestamps itself, do not assume Prometheus replaces them with scrape time. Behavior depends on the job's `honor_timestamps` setting.

### Configuring `honor_timestamps`

```yaml
scrape_configs:
  - job_name: sensors
    scrape_interval: 15s
    honor_timestamps: true
    static_configs:
      - targets: ["sensor-exporter:9105"]
```

Per current Prometheus configuration:

- `honor_timestamps: true` (**default**) allows using timestamps present in scraped samples.
- `honor_timestamps: false` tells Prometheus to **ignore explicit timestamps** and use scrape time.
- If the exporter supplies no explicit timestamp, `honor_timestamps` does not convert an "event timestamp" Gauge value into the sample's timestamp.

Changing `honor_timestamps` can alter the **time semantics** of incoming data. Do not use it to "patch" a system that failed to separate event timestamps from sample timestamps; first learn why the emitter intentionally attached timestamps.

### Do not confuse with `honor_labels`

`honor_labels` resolves **label conflicts** between exporter and target labels, not clock skew. The two field names look alike yet do completely different things.

## 5. Late-arriving data: three common paths

### A. Slow or interrupted scrapes

Prometheus schedules scrapes every 15 seconds, yet the exporter takes 8 seconds to respond or times out. Samples can become sparser than expected and scrape duration rises. Observe:

```promql
up{job="api"}
scrape_duration_seconds{job="api"}
scrape_samples_scraped{job="api"}
```

`up=1` means the HTTP scrape succeeded, not that business data **just occurred at scrape time**. If `up=0`, the scrape failed and the target's business series may go stale.

### B. Exporter reports a new value yet attaches an old timestamp

The exporter scrapes at 10:00:30 yet the sample has explicit timestamp 09:58:00. Even if accepted, it may not appear in an instant query at 10:00:30 because the sample is too old or a newer sample already exists for the same series. It can also be rejected as out-of-order or under other TSDB constraints.

**Do not fix by forcing PromQL to treat old samples as fresh.** Investigate exporter code, data sources, timezones, NTP, timestamp units, and why explicit timestamps are needed.

### C. Data arrives late at a remote receiver

Prometheus A scraped and stored locally, yet the remote write queue is backed up, network dropped, or the backend ingests slowly. Then:

- **Local Prometheus A** can still query fresh data.
- **Remote backend** may return charts missing the trailing segment or receive samples late.
- `up` on Prometheus A can equal 1; scraping is **not** the cause.

Inspect logs and metrics of the remote write sender/receiver, queue backlog, and lag; compare **same series, same timestamp** in both places. Do not use `--query.lookback-delta` on local Prometheus to fix a remote backend that has not ingested yet.

### Distinguishing "late" from "permanently lost"

Delayed data still sitting in a queue can arrive later. Data **rejected at ingestion or dropped** may never appear unless the source retries/replays. When investigating, cross-check logs and counts of emitted/received/stored samples rather than guessing from an empty chart.

## 6. Clock skew: exporter ahead/behind Prometheus

Multi-node/multi-cluster environments have multiple physical clocks. If NTP/chrony fails, VMs pause/resume, clocks are manually adjusted, or timestamp units are wrong, samples with explicit timestamps can drift relative to server clocks.

| Condition | Possible visible symptom | Inference |
| --- | --- | --- |
| Exporter clock **fast** | Explicit sample in the future, negative `time() - timestamp(metric)`, or rejected at ingestion | Check source clock and timestamps |
| Exporter clock **slow** | Explicit sample too old, instant query missing or showing stale values | Check NTP and sample freshness |
| Confused **seconds/milliseconds** | Timestamp off into the past or future by orders of magnitude | Check exposition/API format |
| Wrong **timezone on time input** | Graph shifted by hours even though samples are valid | Use UTC RFC3339 or explicit offsets |
| Prometheus clock wrong | `time()`/evaluation time and metadata timestamps are all skewed | Check NTP on Prometheus host and replicas |

### Diagnosing with host time metrics

Node Exporter on Linux typically exposes the Gauge:

```promql
node_time_seconds{job="node"}
```

Compare **the sample's** timestamp against the host clock value measured by the exporter:

```promql
timestamp(node_time_seconds{job="node"})
-
node_time_seconds{job="node"}
```

A positive value can indicate the exporter host is **behind** the scrape timestamp; negative can indicate the host is **ahead**. This is an **estimate**, subject to collector read timing, scrape timestamp, network, and processing variance. Do not treat one sample as an exact NTP measurement.

To check at the OS level, measure NTP/chrony on both Prometheus and exporters:

```bash
date -u
timedatectl status
chronyc tracking
```

`chronyc` is only present if chrony is installed; systems using `systemd-timesyncd` or another service need the matching tool. On Kubernetes, containers normally share the underlying node clock, so check the **node host**, not just the timezone displayed inside a container.

### Time units: a small mistake with big consequences

| Where used | Common unit |
| --- | --- |
| `*_timestamp_seconds` metric values | Unix **seconds** |
| `time()`, `timestamp(v)` in PromQL | Unix **seconds** |
| HTTP API `time` | RFC3339 or Unix **seconds** |
| Traditional Prometheus text exposition timestamps | Unix **milliseconds** |
| Many external JSON/JavaScript APIs | May use **milliseconds**; verify the contract |

Never feed `Date.now()` from JavaScript (milliseconds) directly into `time() - my_last_event_timestamp_seconds` without dividing by 1,000 when generating metric values.

## 7. Out-of-order, too-old, duplicate, and future samples

Each sample has an identity of **metric name + all labels** and a timestamp. Within the same series, TSDB must maintain consistent chronological order.

Suppose a receiver sees:

```text
Already ingested:
  api_requests_total{instance="a"} @ 10:00:30 = 150

Arriving later:
  api_requests_total{instance="a"} @ 10:00:10 = 148
```

The second sample carries a timestamp **older than the already recorded sample**. Under standard TSDB settings disallowing out-of-order data, that sample can be rejected. If the timestamp matches yet **the value differs**, it can also be rejected for conflict; it does not automatically "pick the newest number".

Ingestion error types to distinguish:

| Type | Example | Investigative action |
| --- | --- | --- |
| Out-of-order | New sample timestamp precedes the series' latest timestamp | Check explicit timestamps, multiple writers, queue/replay |
| Duplicate timestamp / conflicting sample | Same timestamp, same series, different value | Check two exporters emitting identical labels or duplicate senders |
| Too old/out of bounds | Timestamp lies outside TSDB's ingestible bounds | Check backfills, retention/blocks, and configuration |
| Too far in the future | Timestamp exceeds receiver time bounds | Check units, clock skew, event time logic |

**Ingestion errors do not necessarily set `up=0`.** An endpoint can return a valid HTTP response while some samples get rejected during append; check ingestion/TSDB logs and internal metrics. Likewise, partial data rejection does not mean the scrape succeeded functionally.

### Configuring out-of-order sample acceptance — only when needed

In supported Prometheus versions, a TSDB runtime setting can permit late samples within a window:

```yaml
storage:
  tsdb:
    out_of_order_time_window: 30m
```

Per current documentation, this window defaults to **`0s`**. When set to a positive duration, an out-of-order/out-of-bounds sample can be accepted if its timestamp lies within the **window relative to `TSDB.MaxTime`** per TSDB rules — not every historical sample is accepted.

**This is not a setting to enable casually for every scrape job.** Accepting late data incurs storage/compaction cost and operational risks; it does not fix wrong-unit timestamps, two distinct sources colliding on labels, future timestamps, or all duplicate cases. Fix timestamp sources, stabilize ingestion paths, and check version behavior first; only then consider a narrow window backed by measurements.

## 8. Lookback: why can an instant query use an old sample?

An instant selector picks a qualifying sample **at or before evaluation time**, within the **lookback period** and not yet stale. On standard Prometheus, default lookback is **5 minutes**; configurable via `--query.lookback-delta` or the HTTP query `lookback_delta` parameter.

Example:

```text
Samples of a gauge metric:
  10:00:00  backlog=12
  10:00:15  backlog=10
  10:00:30  backlog=9

No further new samples; assume no stale marker yet.

Instant query at 10:03:00:
  backlog may still return 9 because sample 10:00:30 is within lookback.

Instant query at 10:07:00:
  backlog normally returns empty because the last sample is too old.
```

**Important:** this example assumes **no stale marker**. For standard scrape jobs, Prometheus marks series stale when a target/metric vanishes, so an instant query can return empty **earlier than lookback expiration**. Do not conclude from "5-minute lookback" that a down exporter always keeps old data visible for a full five minutes.

### Distinguishing query timestamp from sample timestamp

```promql
# Timestamp PromQL is evaluating at, scalar
time()

# Timestamp of the sample used by the selector, instant vector
timestamp(node_memory_MemAvailable_bytes{job="node"})

# Sample age at evaluation time
time() - timestamp(node_memory_MemAvailable_bytes{job="node"})
```

If the instant selector still finds a sample, the last expression gives the distance in seconds. Yet if the metric is stale/absent, **the expression is also empty**, never emitting an "infinite age" value. Keep separate alerts for `up` and missing targets/series.

## 9. Staleness: a series ceasing to exist differs from value 0

When a successful scrape **stops returning a previously present metric**, or a target/rule stops returning a series, Prometheus marks it **stale**. For targets removed from service discovery, their series likewise expire; when the marker is written can depend on the situation and version.

| Scenario | `up` value | Application metric |
| --- | --- | --- |
| Target present, scrape succeeds, Counter at 0 | `up=1` | Counter series equals 0 if emitted |
| Target present, scrape fails | `up=0` | No new business samples; may go stale |
| Target removed from discovery | `up` may disappear from instant queries | Old series go stale |
| Metric emitted only after first event | `up=1` | Metric absent even though scrape succeeds |
| Exporter attaches explicit timestamps | `up` still reflects scrape | Marker/old-sample retention depends on staleness config |

Stale markers are an internal mechanism telling PromQL not to treat an earlier sample as current. **Standard range selectors ignore stale markers** when fetching samples; that creates a trap: `rate(metric[5m])` can still use **historical samples remaining in the window** briefly even when the instant selector `metric` no longer returns the series.

### Exporters with explicit timestamps: different behavior

Prometheus currently offers an option:

```yaml
scrape_configs:
  - job_name: legacy-explicit-timestamps
    honor_timestamps: true
    track_timestamps_staleness: true
    static_configs:
      - targets: ["legacy-exporter:9200"]
```

Per configuration docs:

- `track_timestamps_staleness` defaults to **`false`**.
- When set to `true`, Prometheus tracks staleness for samples with explicit timestamps; when a metric disappears or target goes down, stale markers are written per supported behavior.
- If left at default `false`, exporters attaching timestamps may retain old values over lookback differently from regular scraped metrics.

Do not enable this option merely to "clear Graphs faster" without confirming the exact exporter contract, server version, and how explicit samples are sent.

## 10. Data gaps on Graph: causes and shapes

| Shape/symptom | Possible cause | Initial check |
| --- | --- | --- |
| Flat line extending then vanishing | Selector holds old sample until lookback; no prior stale marker | `time()-timestamp(metric)`, timestamp config |
| Line breaks immediately after target down | Staleness or no sample at query timestamp | `up`, Targets, logs |
| Only scattered isolated points | Sparse scrapes, mismatched query step and range | `scrape_interval`, `step`, `count_over_time` |
| Counter chart drops abruptly | Process restart or two sources sharing labels; not necessarily missing | `resets()`, `process_start_time_seconds`, target identity |
| CPU/RAM unexpectedly 0 | Dashboard forces null to 0 or metric truly is 0 | Query Table, check raw series and Graph |
| One replica lost yet aggregate still has numbers | `sum` aggregates surviving replicas | Per-instance `up`, compare target count |
| Local Prometheus has data, remote backend lacks it | Remote write/receiver ingestion lag | Queue/lag, backend connectivity |
| Data shifted by hours | Wrong timezone or explicit timestamps | RFC3339 UTC, `timestamp(metric)`, NTP |

### Why can `sum(...)` hide a lost replica?

Suppose two replicas serve requests; one replica disappears. The expression:

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

can still return a number from the remaining replica, or even temporarily from old samples still inside the range. Nothing in the expression verifies replica count. Monitor **target availability** and **expected target count** independently of aggregate throughput.

## 11. How sensitive are `rate()` and `increase()` windows to missed scrapes?

Suppose a Counter grows steadily, and Prometheus plans to scrape every 15 seconds:

| Timestamp | Expected Counter value | Actual sample present? |
| --- | ---: | --- |
| 10:00:00 | 100 | Yes |
| 10:00:15 | 115 | Yes |
| 10:00:30 | 130 | **No** (scrape error) |
| 10:00:45 | 145 | Yes |
| 10:01:00 | 160 | Yes |

At query 10:01:00:

```promql
rate(http_requests_total{job="api"}[1m])
increase(http_requests_total{job="api"}[1m])
count_over_time(http_requests_total{job="api"}[1m])
```

The `[1m]` range selector at 10:01:00 grabs samples with timestamps in **`(10:00:00, 10:01:00]`**, so raw samples are typically 10:00:15, 10:00:45, and 10:01:00. The sample right at 10:00:00 is **not selected** by a standard range selector.

`rate()`:

- Takes a **range vector** and returns average rate in **units/second**.
- Handles counter resets across observed samples.
- Performs **extrapolation** to window boundaries per Prometheus's algorithm; therefore the result does not necessarily equal the difference of the last two values divided by exactly 60 seconds.
- With **one valid sample** in the window, there is generally insufficient data to compute a rate for that series.

`increase()` also accounts for counter resets and extrapolates across the window; even for integer-incrementing Counters, **the result can be fractional**. Do not use `increase()` for "exact request counting" if the source lost samples or did not span the full window.

### One missed scrape does not necessarily erase the whole trend

If enough samples exist before and after the gap, `rate()` can still return a value, though **confidence in short-term fluctuation decreases**. A spike starting and ending between two samples may not be fully visible.

If the entire window has only one or zero samples, the result can be empty; **never invent `rate=0`**.

### Sampling interval and evaluation interval are two different things

`scrape_interval=15s` does not mandate `query_range.step=15s`. If Grafana uses a 1-minute step, Prometheus still collects raw samples every 15 seconds yet evaluates PromQL once per minute. Too large a step can skip a 20-second fluctuation on the chart even though TSDB holds the raw samples.

## 12. Functions for investigating missing samples

| PromQL | Output | Meaning / limitation |
| --- | --- | --- |
| `up{job="api"}` | Instant vector | Scrape status currently tracked; 0 differs from absent |
| `timestamp(metric)` | Instant vector | Timestamp of selected sample; empty if series stale/absent |
| `time()-timestamp(metric)` | Instant vector | Freshness of still-selected sample |
| `count_over_time(metric[5m])` | Instant vector | Raw sample count in window **per series** |
| `present_over_time(metric[5m])` | Instant vector | 1 if series has a sample in window; **does not guarantee live** |
| `absent(metric)` | Instant vector / empty | 1 if selector has **zero elements** at evaluation timestamp |
| `absent_over_time(metric[10m])` | Instant vector / empty | 1 if **zero samples** exist across the whole window |
| `changes(metric[10m])` | Instant vector | Counts value changes; does not count failed scrapes |
| `resets(counter[30m])` | Instant vector | Counts observed Counter resets |
| `avg_over_time(up[15m])` | Instant vector | Fraction of scrape samples with `up=1` in window, not absolute SLA availability |

### Counting samples per replica

```promql
count_over_time(up{job="api"}[5m])
```

One target having 21 `up` samples in 5 minutes while another has only 17 can reflect scrape schedule, start/end timing, or missing data. **Sample count alone does not say how many scrapes succeeded**: `up=0` is still a sample of the `up` metric.

Count **observed** successful scrapes in the window:

```promql
sum_over_time(up{job="api"}[5m])
```

This sums recorded 0/1 values, without telling how many scrapes *ought* to have happened if the whole job or Prometheus itself stalled. Compare expected counts and target counts.

### Checking freshness of a required metric

```promql
time() - timestamp(api_requests_total{job="api"})
```

The expression returns age **per present series**; if the whole metric vanishes, the result is **empty**, so an alert comparing `> 60` may **fail to fire**. Pair it with a missing-metric check, such as `absent(...)` (whole job) or joining with `up` per target.

## 13. Separating three scenarios: scrape failure, absent metric, and vanished target

A reliable alerting pipeline cannot rely on a single expression alone.

### A. Managed target with scrape failure

```promql
up{job="api"} == 0
```

### B. Target scrapes cleanly yet lacks mandatory metric

Suppose the contract requires **every instance** to always emit at least one `api_requests_total` series:

```promql
(up{job="api"} == 1)
unless on (job, instance)
api_requests_total{job="api"}
```

This checks **metric existence** per target, not every specific `route,status` pair. Apply only if business logic genuinely pre-initializes the metric; if a Counter is created only upon the first request, a missing series is not necessarily an error.

### C. No `up` targets left for the job

```promql
absent(up{job="api"})
```

`absent` returns 1 if the **entire selector is empty**; if one of ten replicas remains present, it misses the nine lost replicas. With a fixed minimum replica count, you can check:

```promql
(count(up{job="api"}) or vector(0)) < 3
```

This example requires at least three **managed** targets, whether UP or DOWN. Use a fixed threshold only if the system truly has a static replica contract; with autoscaling, fetch desired replicas from the orchestrator.

## 14. Can rule evaluation "arrive before the data"?

Yes. Recording/alerting rules run periodically. If a scrape finishes right **after** the rule fires, or samples arrive from a receiver/collector in batches, the rule can evaluate **when new data is not yet present**.

```text
10:00:00  Rule evaluation starts
10:00:02  New scrape completes and sample ingests

Rule at 10:00:00 cannot see the sample ingested at 10:00:02.
```

Consequences:

- A recording rule may miss creating a sample on schedule or compute from older samples.
- An alerting rule may detect slowly, transition unexpectedly, or yield no output on one cycle.
- Charts backed by recording rules can show **gaps**, even though the source metric later received data.

### `query_offset` for rule groups

Prometheus supports shifting **rule evaluation time** into the past to leave time for data arrival:

```yaml
groups:
  - name: delayed-stream-data
    interval: 30s
    query_offset: 1m
    rules:
      - record: job:processed_events:rate5m
        expr: |
          sum by (job) (
            rate(processed_events_total{job="stream"}[5m])
          )
```

`query_offset: 1m` means the rule evaluates **one minute in the past**, giving delayed batch data extra time to arrive before the queried timestamp. You can configure a default `global.rule_query_offset` in supported versions.

**Trade-off:** rule results are **less real-time**; alerts may detect incidents later. Do not apply large offsets to "target currently down" alerts needing fast response. Design **separate rule groups** for slow-ingesting sources vs immediate scrape availability alerts, and verify actual behavior.

`query_offset` does not make rejected samples valid, fix clock skew, or magically materialize data from disconnected remote receivers.

### Slow rule groups also create gaps

If a rule evaluation runs past the time the next run should start, Prometheus may skip an iteration. Self-metric:

```promql
rule_group_iterations_missed_total
```

lets you observe missed rule group runs. Exact label names depend on version and rule group. Investigate CPU/query load, cardinality, `evaluation_interval`, and logs before simply stretching the interval.

## 15. Alerting: avoiding false alerts during missing data or high lag

Suppose an API with job `api` needs three separate alert types:

```yaml
groups:
  - name: api-observability-health
    interval: 30s
    rules:
      - alert: ApiScrapeDown
        expr: up{job="api"} == 0
        for: 3m
        labels:
          severity: critical
        annotations:
          summary: "Scrape failed: {{ $labels.instance }}"

      - alert: ApiNoDiscoveredTargets
        expr: absent(up{job="api"})
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "No targets left for job api"

      - alert: ApiRequiredMetricMissing
        expr: |
          (up{job="api"} == 1)
          unless on (job, instance)
          api_requests_total{job="api"}
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Mandatory Counter missing on {{ $labels.instance }}"
```

These alerts run only while **Prometheus and rule evaluation remain operational**. For complete Prometheus outages, maintain external monitoring or proper HA.

### Alerting on late business event data

Suppose a pipeline updates a gauge with the last successful processing time:

```promql
(time() - pipeline_last_success_timestamp_seconds{job="batch"}) > 900
```

This expression detects **last success was more than 15 minutes ago**. It does not check scrape freshness. If the pipeline has never succeeded and the gauge **does not exist**, the expression is empty. Establish a separate contract for "never succeeded yet", e.g., an initialized Counter `pipeline_runs_total{result="success"}=0` paired with startup/schedule conditions.

**Do not initialize timestamp 0 for unrun pipelines** and get "overdue since 1970"; explicitly represent the state of having had no events yet.

### `for` and gaps

An alert with `for: 5m` requires the expression to return qualifying elements **across evaluation cycles**. If missing samples make the expression **empty** mid-way, the pending state can be interrupted/reset; do not assume `for` always counts wall-clock time even when the expression returns no series.

To avoid flapping from brief gaps once firing, `keep_firing_for` (in supported versions) is a controlled option; it **does not replace** missing-data checks and can keep an alert firing after the condition clears. Evaluate alerting policies carefully before enabling it.

## 16. Grafana and Prometheus UI: choosing time settings that do not create self-inflicted gaps

### Instant queries vs range queries

- `/api/v1/query` evaluates an expression **at one timestamp**.
- `/api/v1/query_range` evaluates an expression at multiple timestamps `start + n × step`.
- `step` is **query result** resolution, not `scrape_interval` or raw data spacing.
- `metric[5m]` is a **PromQL range selector**, not synonymous with HTTP `query_range`.

With an expression:

```promql
rate(api_requests_total{job="api"}[5m])
```

an instant query computes the rate at one timestamp; a range query recomputes at multiple timestamps to plot a chart.

### When display step exceeds the missing-data span

A 20-second gap can be hard to spot on a 7-day chart with `step=10m`. That does not mean TSDB had no gap; operators can:

1. Narrow the time range around the incident time.
2. Reduce `step` to increase evaluation points.
3. Use raw `up` or `min_over_time(up[...])` with a suitable window to catch short failures.
4. Check target logs and scrape timestamps if the chart stays ambiguous.

**Careful:** `min_over_time(up[10m])` can return 0 if at least one `up=0` sample exists in the window, yet if the target vanished completely and has zero samples, it is **empty**, not 0.

### Do not fill null as zero unconditionally

| Metric | What to show on data loss | When a true 0 value exists |
| --- | --- | --- |
| Request rate | `No data`/gap, alongside `up` | When Counter is valid and rate truly equals 0 |
| CPU usage | `No data`/gap | When Gauge/computed metric genuinely drops to 0 |
| Queue length | `No data` if queue could not be measured | 0 if queue was measured and empty |
| Last success timestamp | Never had an event or metric missing | 0 is **not** a valid "not run yet" timestamp |
| `up` | Missing target or no series | 0 if target still exists yet scrape failed |

Grafana's "connect nulls", "null as zero", and "last non-null" options can help presentation in specific cases, yet must be **clearly documented**. Never use them to mask alerts for scrapes, staleness, or clock skew.

## 17. Repeatable investigation workflow

```mermaid
flowchart TD
    A["Grafana / PromQL empty or time-shifted"] --> B{"Target still in Targets?"}
    B -->|No| C["Check discovery, relabeling,<br/>expected replica count"]
    B -->|Yes| D{"up == 1?"}
    D -->|No| E["Scrape error: DNS, TLS, auth,<br/>timeout, exporter, network"]
    D -->|Yes| F{"Metric in /metrics?"}
    F -->|No| G["Check instrumentation,<br/>labels, and initialization"]
    F -->|Yes| H["Compare timestamp(metric),<br/>time(), explicit timestamp"]
    H --> I{"Sample timestamp reasonable?"}
    I -->|No| J["Check NTP, units, exporter,<br/>out-of-order/too-old logs"]
    I -->|Yes| K["Check range/step/lookback,<br/>staleness, remote lag, and rule delay"]
```

### Practical steps

**Step 1 — Scope the failure.** One instance, entire job, one metric, or all metrics? Local Prometheus or only remote backend/Grafana?

**Step 2 — Check targets.**

```promql
up{job="api"}
scrape_duration_seconds{job="api"}
scrape_samples_scraped{job="api"}
```

Open **Status → Targets**, note `lastScrape` and `lastError`; in container/Kubernetes environments, test DNS and ports from **where Prometheus runs**, not just your laptop.

**Step 3 — Check timestamps.**

```promql
time() - timestamp(api_requests_total{job="api"})
```

Compare with:

```promql
time() - timestamp(up{job="api"})
```

If `up` is fresh while the business metric is old, suspect exporter explicit timestamps, stale instrumentation updates, or dropped metric emission. If both are empty, suspect a missing target or wrong selector.

**Step 4 — Check sample sequence.**

```promql
count_over_time(api_requests_total{job="api"}[15m])
present_over_time(api_requests_total{job="api"}[15m])
resets(api_requests_total{job="api"}[15m])
```

Inspect Prometheus UI in **Table** and **Graph**, paying attention to time range and labels. `present_over_time=1` only means at least one sample existed in 15 minutes, not enough to conclude the endpoint is live.

**Step 5 — Check ingestion flow.** Review Prometheus/receiver logs, duplicate/out-of-order/too-old/future errors, scraped samples vs TSDB-appended samples, and remote write queue metrics if applicable.

**Step 6 — Check clocks and timestamp assignment.** Compare NTP, source clock, timestamp fields in exposition, second/millisecond units, `honor_timestamps`, and `track_timestamps_staleness`.

**Step 7 — Check queries/rules.** Verify `time`, `start/end/step`, `lookback_delta`, `offset`, `rule_query_offset`, and missed rule iterations. Change one factor at a time, recording before/after.

**Step 8 — Recover and monitor.** Fix the timestamp/network source, observe across multiple scrape and rule evaluation cycles, and confirm missing-data alerts clear per logic; avoid marking "fixed" merely because the dashboard stopped showing empty.

## 18. Hypothetical data reading lab: why can charts mislead?

Suppose an application exposes Counter `orders_processed_total{instance="worker-1"}`. Prometheus scrapes every 15 seconds and queries at 10:01:00.

```text
10:00:00  100  (scrape succeeded)
10:00:15  105  (scrape succeeded)
10:00:30   --  (scrape timeout)
10:00:45   --  (scrape timeout)
10:01:00  130  (scrape succeeded)
```

### Question A: what does `up` have?

If the target remains tracked by discovery, `up` usually has samples `1,1,0,0,1` for the corresponding scrapes. Thus Graph `up` can show two 0 points even though the Counter emitted no samples on the two failed runs.

### Question B: does `rate(counter[30s])` at 10:01:00 have data?

The span `(10:00:30, 10:01:00]` contains only the Counter sample at 10:01:00; **fewer than two samples**. `rate()` normally returns empty even though the Counter at 10:01:00 holds 130.

### Question C: can `rate(counter[2m])` have data?

Yes, if the window still holds samples 10:00:00, 10:00:15, and 10:01:00 and they are valid. `rate` can estimate the rate across the gap via extrapolation; accuracy for short-term fluctuations drops.

### Question D: can we assert zero orders were processed during the two failed scrapes?

**No.** The Counter rose from 105 to 130 once the exporter returned, yet we cannot know exactly how many events occurred in each missed 15-second interval. A missed scrape does not equal `traffic=0`.

### Question E: do all samples share the same source timestamp?

If the exporter attaches no explicit timestamp, each sample carries its corresponding scrape timestamp. If the exporter **sets the business event timestamp** on the Counter each time, it can trigger numerous out-of-order/staleness problems; separate **event timestamps** into a Gauge with dedicated semantics.

## 19. Scenario exercises with answers

### Exercise 1 — Sample age and event age

**Prompt:** A worker last succeeded at 09:00; the exporter still scrapes cleanly and exposes `job_last_success_timestamp_seconds=09:00` at 10:00. Roughly what are `time()-timestamp(metric)` and `time()-metric`?

**Answer:** **Sample** age is near a few seconds/negligible if freshly scraped; **event** age is around 1 hour. Do not mistake a Gauge timestamp for a sample timestamp.

### Exercise 2 — Why is `up=1` yet metric empty?

**Prompt:** Exporter returns HTTP 200 and `up=1`, yet a mandatory Counter does not appear.

**Answer:** The metric may be uninitialized, dropped before ingestion, renamed/relabeled, or carry explicit timestamps causing time skew/ingestion rejection. Inspect `/metrics`, timestamps, and metric relabeling rather than looking only at `up`.

### Exercise 3 — Clock 10 minutes fast

**Prompt:** An exporter attaches explicit sample timestamps 10 minutes ahead of Prometheus's clock.

**Answer:** Queries at "now" may not see future samples; receivers may reject them if beyond ingestion bounds. Check NTP and timestamp units, and fix at the source. Do not raise `lookback_delta`, as it only searches backward.

### Exercise 4 — Scrape failure and range query

**Prompt:** Inside `[5m]` there are two samples prior to target downtime, while the current instant metric selector is empty. Must `rate(metric[5m])` be empty?

**Answer:** Not necessarily. Standard range selectors ignore stale markers and can still pick the two historical samples, allowing `rate()` to compute a rate over the window. That does not prove the target is serving at query time.

### Exercise 5 — Clock drift or timezone?

**Prompt:** Grafana displays data shifted by exactly 7 hours, yet `time()-timestamp(up)` is only a few seconds.

**Answer:** More likely a timezone/time-formatting display issue than lost scrapes; check UTC RFC3339, dashboard timezone, and Unix timestamp conversion. If the metric **value** itself is a wrong-timezone timestamp, check the exporter too.

### Exercise 6 — Remote backend lacks the trailing segment

**Prompt:** Local Prometheus has samples up to 10:00, while the remote backend only has up to 09:55. `up=1` locally.

**Answer:** Check remote write queue/lag, receiver ingestion, retries, and network/quota errors. There is not enough basis to blame the exporter; local scrapes appear functional.

### Exercise 7 — Does `out_of_order_time_window` solve everything?

**Prompt:** Enable `out_of_order_time_window: 30m` and expect to ingest every sample mistakenly stamped with last year's date.

**Answer:** No. The window has bounds relative to TSDB time; very old samples can still be rejected. Wrong clocks and wrong timestamp units must be fixed at the source.

### Exercise 8 — Recording rule lags behind

**Prompt:** Rule runs at 10:00:00; metrics normally ingest at 10:00:07 after scraping. The rule often reads stale data.

**Answer:** Check scrape/evaluation cadence and actual latency; consider `query_offset` for slow-ingesting rule groups, e.g., an offset above 7 seconds with margin, while accepting display/alert latency. Do not apply it blindly to alerts needing immediate downtime detection.

### Exercise 9 — Missing-metric alert fails when selector is empty

**Prompt:** Rule `time()-timestamp(api_requests_total)>60` does not fire when the metric disappears.

**Answer:** Because the entire left side becomes an empty vector. Combine `absent(...)` or `up unless metric` per target to detect missing metrics, alongside scrape alerts.

### Exercise 10 — Does increasing `step` "fix" gaps?

**Prompt:** A 7-day chart is missing several 1-minute segments. Raising `step` to 1 hour makes the Graph look continuous.

**Answer:** No. It merely lowers resolution so gaps become invisible. Inspect raw samples and `up` over a narrow time range; never use a large step to conclude the system suffered no interruptions.

## 20. Operational checklist when facing time discrepancies

1. Distinguished **event time, sample timestamp, ingestion time, and evaluation time**?
2. Are business Counters/Gauges unnecessarily **attaching explicit sample timestamps**?
3. Are `honor_timestamps` and `track_timestamps_staleness` aligned with the exporter contract and server version?
4. Are clocks on Prometheus, exporters, receivers, and nodes synchronized via NTP?
5. Any confusion between **Unix seconds and milliseconds**, or UTC and local timezones?
6. When samples are too old/future, checked logs for **out-of-order/too-old/future/duplicate** errors?
7. Understood that TSDB's out-of-order window is **not** a fix for all wrong timestamps?
8. Properly distinguished `up=0`, vanished targets, absent metrics, and Gauge samples equal to 0?
9. Checked **sample freshness** with `timestamp(metric)` and query time with `time()`?
10. Does `rate()` window retain enough samples after missed scrapes? Does `step` match plotting goals?
11. Is data present in local Prometheus yet **not yet reaching the remote backend**?
12. Are there separate alerts for scrape failures, missing targets, and mandatory metrics?
13. Defined which metrics must initialize at startup vs appear only after events?
14. Checked rule `query_offset`, evaluation timing, missed iterations, and alert latency trade-offs?
15. Is Grafana accidentally treating "null as zero", bridging gaps, or showing last non-null as current status?
16. Narrowed time range/step to investigate the **exact incident window**, rather than viewing only broad aggregate charts?
17. When altering timestamps/relabeling, assessed potential impact on **series identity, staleness, and retention**?
18. Fixed the **root source** (clocks, code, scrape, receiver) rather than masking symptoms in PromQL?

**Summary:** PromQL outcomes depend not only on metric values, but also on **when a sample is timestamped, when it is ingested, and which timestamp the query asks for**. Late-arriving data, clock skew, or scrape gaps can produce empty series, broken graphs, unstable `rate()` outputs, and missed alerts. To run Prometheus reliably, verify simultaneously **scrape/ingestion paths**, **series identity and timestamps**, **lookback/staleness**, and **time evaluation rules** across PromQL, Grafana, and Alertmanager.

### Official references

- [Prometheus – Querying basics: timestamps, lookback, and staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Querying functions: time, timestamp, rate, absent_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Configuration: honor_timestamps, track_timestamps_staleness, and TSDB](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Recording rules: query_offset and missed evaluations](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alerting rules: for and keep_firing_for](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – HTTP API: instant and range queries](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus – Storage and WAL](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus – Instrumentation: timestamps, not time since](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus – Using Prometheus as an OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/)
