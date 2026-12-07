# Cumulative or delta semantics and conversion path compatibility

## Lesson objectives

OpenTelemetry (OTel) and Prometheus both measure systems using metrics, yet **not all data points carry the same temporal semantics**. In OTel, a `Sum` or `Histogram` can reflect the total since a fixed start time (**cumulative temporality**) or only reflect events within the latest measurement interval (**delta temporality**). Prometheus traditionally uses **cumulative counters** to compute `rate()` and `increase()`. Feeding a delta value straight into a cumulative stream without proper conversion may still produce numbers on a chart, but their meaning will be wrong.

This lesson belongs to the **OpenTelemetry** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module: operating Prometheus from time-series collection, scrape/discovery/relabeling to PromQL, recording/alerting rules, TSDB, Grafana, and performance/cardinality control.

After this lesson, learners can:

1. Read `AggregationTemporality=CUMULATIVE/DELTA` alongside `StartTimeUnixNano` and `TimeUnixNano` in OTLP metric points.
2. Compute delta values by hand from two cumulative points, and accumulate delta points into cumulative when **intervals are contiguous and belong to the same stream**.
3. Know why `Counter`, `UpDownCounter`, `Gauge`, `Histogram`, and `ExponentialHistogram` have different conversion capabilities.
4. Distinguish OTLP push, Prometheus pull exporter, OTel Collector `prometheus` receiver, and Prometheus native OTLP receiver.
5. Place conversion at the **right layer** and understand which processors retain state, require sticky routing, or risk losing state.
6. Recognize resets, gaps, overlapping intervals, duplicate points, out-of-order delivery, and identity collisions.
7. Understand limitations of histogram min/max, buckets, and exemplars when changing temporality.
8. Choose the right PromQL for **converted cumulative counters** versus **raw delta** if the backend actually supports it.
9. Operate and monitor stateful conversion when scaling Collector/Prometheus HA.
10. Verify conversion paths using hand calculations, queries, logs, and exercises/checklists.

**Version scope:** Prometheus OTLP delta conversion/native delta ingestion features use feature flags and are actively evolving; do not assume all versions support them. Example commands in this lesson are for labs and must be checked against `--help`, actual CRD/configs, and backend documentation before deployment.

## 1. Temporality is a property of the data point, not the protocol

### 1.1. Exact definitions

**Cumulative:** A point at `T2` represents the aggregated result across the entire interval `(T0, T2]`, where `T0` is the start time of the stream/epoch.

**Delta:** A point at `T2` represents the aggregated result for just the interval `(T1, T2]`, following the prior point `(T0, T1]` if one exists.

~~~mermaid
flowchart LR
  T0["T0: initialization"] --> T1["T1"] --> T2["T2"] --> T3["T3"]
  T0 -. "Cumulative (T0,T1]" .-> T1
  T0 -. "Cumulative (T0,T2]" .-> T2
  T0 -. "Cumulative (T0,T3]" .-> T3
  T1 -- "Delta (T1,T2]" --> T2
  T2 -- "Delta (T2,T3]" --> T3
~~~

Per the OTel data model, each interval is **open at start and closed at end**: `(StartTime, Time]`. Never look at numeric values alone to guess whether a metric is delta or cumulative.

### 1.2. OTLP timestamps carry meaning

An OTLP metric datapoint has relevant timestamps:

- `StartTimeUnixNano`: start boundary of the measurement window/accumulation period.
- `TimeUnixNano`: end timestamp when the data point is recorded.
- `AggregationTemporality`: property of **Sum, Histogram, ExponentialHistogram** (e.g., `AGGREGATION_TEMPORALITY_CUMULATIVE` or `AGGREGATION_TEMPORALITY_DELTA`).

With cumulative, `StartTimeUnixNano` typically stays fixed across exports in the same series/epoch. With delta, the start boundary advances to the previous end time. When a producer resets, the start time must mark a **new epoch**; never assume every point sharing a label set since day one belongs to one eternal counter.

OTLP is not Prometheus text exposition: it models resource, instrumentation scope, metric type, unit, attributes, timestamps, temporality, and datapoints. Converting to Prometheus may alter part of the representation/metadata.

### 1.3. Temporality differs from metric kind and transport

| Concept | Question answered | Example |
|---|---|---|
| Monotonic `Sum` | Does the quantity only increase within an epoch? | Request counter |
| Non-monotonic `Sum` | Does the quantity add/subtract over time? | UpDownCounter of in-flight tasks |
| `Histogram` | What is the distribution of observations over the interval? | Request durations |
| `CUMULATIVE`/`DELTA` | Over which time span is the point aggregated? | `(T0,Tn]` vs `(Tn-1,Tn]` |
| OTLP/gRPC, OTLP/HTTP | Over what transport does data travel? | Push from SDK to Collector |
| Prometheus text/OpenMetrics | In what format does the scraper read exposition? | `GET /metrics` |
| Prometheus Counter | How does TSDB/PromQL interpret cumulative values? | `rate(http_requests_total[5m])` |

“OTLP is always delta” is false: OTLP supports both temporalities. “Push is delta, pull is cumulative” is also not a protocol law; in practice **Prometheus exposition paths are usually cumulative**, whereas OTLP can be either depending on SDK/reader/exporter.

### 1.4. Why does the difference affect operations?

If a system writes a delta of `7` at minute 2 and `5` at minute 3 into a metric named `requests_total` that Prometheus treats as a cumulative counter:

~~~text
t=60s   value=7
t=120s  value=5
~~~

Prometheus interprets the drop as a **counter reset**. `rate()` will report incorrect actual throughput. Renaming the metric to `requests_delta` does not automatically alter function/backend semantics; you must align **data type/temporality and PromQL** across the path.

## 2. Number table: one phenomenon, two ways to export data

### 2.1. HTTP request Counter

A service processes requests over 1-minute intervals:

| Interval | New requests in interval | Cumulative counter at end of interval |
|---|---:|---:|
| `(00:00,00:01]` | 8 | 8 |
| `(00:01,00:02]` | 5 | 13 |
| `(00:02,00:03]` | 12 | 25 |
| `(00:03,00:04]` | 0 | 25 |
| `(00:04,00:05]` | 9 | 34 |

Cumulative points (same `StartTime=00:00`):

~~~text
Time    Start   Value
00:01   00:00       8
00:02   00:00      13
00:03   00:00      25
00:04   00:00      25
00:05   00:00      34
~~~

Delta points:

~~~text
Time    Start   Value
00:01   00:00       8
00:02   00:01       5
00:03   00:02      12
00:04   00:03       0
00:05   00:04       9
~~~

Total requests after 5 minutes = `8+5+12+0+9=34`, equal to the cumulative value at 00:05.

### 2.2. Converting cumulative → delta

Under conditions of **no reset**, identical identity, and two adjacent points:

\[
\Delta_i=C_i-C_{i-1}
\]

For example, from 00:02 to 00:03: `25−13=12` requests. Never take `C_i` alone as the delta; you need the **previous value, start time, and end time** to determine the difference and the interval it covers.

### 2.3. Converting delta → cumulative

Within the same stream/epoch, if all contiguous intervals are received, use:

\[
C_n=C_0+\sum_{i=1}^{n}\Delta_i
\]

with baseline `C0=0` when starting a new epoch cleanly from 0. At 00:03, `8+5+12=25`.

**Key requirement:** data for **one logical stream must arrive at one stateful owner**, without mixing deltas from two producers/replicas or re-applying the same delta after a retry and double-adding. If an interval is missing, the reconstructed cumulative undercounts reality.

### 2.4. Gaps: when a missing interval cannot be recovered automatically

Suppose the delta `12` for `(00:02,00:03]` is never received. The Collector only sees `8,5,0,9` and sums to **22** instead of 34. There is no mathematical way to deduce 12 solely from the remaining four deltas.

Conversely, if cumulative values `13` at 00:02 and `25` at 00:03 are received, even if a point at 00:02.5 was lost, subtracting the two cumulative points still yields the total increase over the **longer window**, assuming no reset/identity change.

Thus delta typically requires greater attention to **delivery completeness and stateful conversion**, whereas cumulative suits systems with occasional retries/gaps as long as later samples arrive. Do not turn this observation into a promise of exactly-once or zero data loss.

## 3. Which metric kinds have temporality, and which do not?

### 3.1. Monotonic and non-monotonic `Sum`

OTel `Sum` has an `is_monotonic` flag:

- **Monotonic Sum:** only increases within an epoch; typically comes from a `Counter` and can be converted to a Prometheus cumulative counter.
- **Non-monotonic Sum:** can increase or decrease; typically comes from an `UpDownCounter`, has additive semantics, yet **is not a Prometheus counter**.

Do not apply counter `rate()` to a non-monotonic Sum represented as a gauge under the assumption it “must be non-negative”. Some operators use `delta()`/`deriv()` depending on meaning, never as a default substitute for Counter event rates.

### 3.2. `Gauge`: instantaneous value, no aggregation temporality

An OTel `Gauge` is an observation of a value at a moment in time—such as temperature, heap usage, or queue depth. It **does not have** `AggregationTemporality` like Sum/Histogram.

Never “add delta gauges into a cumulative counter” merely because a pipeline contains a temporality processor. If you need a gauge's rate of change, design a separate derivative query; if you need event counts, instrument with a Counter.

### 3.3. `Histogram` and `ExponentialHistogram`

Both have temporality; `count`, `sum`, and bucket counts reflect **observation counts/totals** over an interval (delta) or since epoch start (cumulative).

Request histogram example:

~~~text
Cumulative buckets at T1: <=0.1s: 4, <=0.5s: 10, +Inf: 12
Cumulative buckets at T2: <=0.1s: 7, <=0.5s: 18, +Inf: 22

Delta for (T1,T2]: <=0.1s: 3, <=0.5s: 8, +Inf: 10
~~~

Bucket values in a Prometheus **classic histogram** are *cumulative across `le` bounds*, and under **cumulative temporality** they also accumulate over time. There are **two meanings of “cumulative”**:

1. Cumulative **temporality** over time.
2. Cumulative **bucket bounds** in a classic Prometheus histogram.

Do not subtract `le` buckets from each other to get per-bucket counts and mistake that for temporality conversion. Temporal conversion requires two histogram snapshots with compatible schemas, processing count/sum/buckets accordingly.

### 3.4. Cumulative min/max cannot derive delta min/max

If cumulative max is 20 at T1 and still 20 at T2, you cannot tell whether the maximum inside `(T1,T2]` was 1, 10, or 19—the observation producing 20 may belong to the older interval.

Per the OTel data model, **delta min/max → cumulative min/max** can be aggregated, whereas **cumulative min/max → delta min/max** cannot be accurately recovered in general. Processors may drop those fields or emit secondary representations per policy—never claim “lossless” across every histogram field.

### 3.5. Summary, exemplars, and other metadata

OTel includes `Summary` primarily for compatibility with legacy metric models; do not assume every temporality processor handles Summary identically to Histogram. Exemplars link observations to traces/spans, yet you must verify whether exporters/receivers preserve them across OTLP→Prometheus.

Metric identity also depends on `Resource`, `Scope`, metric name/unit/type, and point attributes; looking only at external `name+labels` can accidentally merge two distinct-source streams when a translator drops distinguishing attributes.

## 4. OpenTelemetry ↔ Prometheus conversion paths table

| Data path | Input temporality | Expected output form | Risks / conditions |
|---|---|---|---|
| OTel SDK → Prometheus exposition exporter → Prometheus scrape | SDK/reader must supply compatible cumulative | Cumulative counters/histograms on `/metrics` | Exporter may force cumulative reader; check SDK/exporter type |
| OTel SDK → OTLP → Collector → Prometheus `/api/v1/otlp` | Cumulative | Suitable TSDB counter/histogram | Receiver enabled, name/label translation, resets, resource attrs |
| OTel SDK → OTLP delta → Collector `delta_to_cumulative` → Prometheus OTLP | Delta | Cumulative after processor | Per-stream state, data loss/replay, HA routing |
| OTel SDK → OTLP delta → Prometheus OTLP with `otlp-deltatocumulative` | Delta | Cumulative in Prometheus | Experimental feature, in-memory state, counter reset on restart |
| OTel SDK → OTLP delta → Prometheus OTLP with `otlp-native-delta-ingestion` | Delta | Raw delta samples in TSDB | Early-stage, `rate()/increase()` lack standard counter semantics |
| Prometheus scrape → OTel Collector `prometheus` receiver | Prometheus cumulative metrics | Corresponding OTLP metrics | Prometheus→OTel mapping, resource/target labels |
| Prometheus/OTLP cumulative → Collector `cumulativetodelta` → OTLP backend | Cumulative | Delta | Must store last value, first sample/reset/gap policies |
| OTLP backend receiving delta directly | Delta | Backend-dependent | Backend must natively understand delta; distinct query syntax may be required |
| OTLP delta → Collector `prometheus` exporter (unconverted) | Delta | Should not be assumed valid | Prometheus pull exporter has a cumulative contract; needs converter/compatible SDK |

**Not every arrow is simply “renaming a field”.** Many paths require **state**, type/unit/attribute translation, bucket representation choices, and updated PromQL queries. What is supported depends on exact versions and distributions.


## 5. Delta → cumulative: accumulation is a stateful transformation

### 5.1. Minimal algorithm

To turn a delta stream into cumulative suitable for a Prometheus counter, the converter must store at least:

~~~text
Key:       stream identity (Resource + Scope + metric + datapoint attrs...)
State:     running_sum, output_start_time, last_end_time, schema/type...
Input:     delta value, start_time, end_time
Output:    cumulative value, common_start_time, end_time
~~~

When intervals are non-overlapping and contiguous:

~~~text
delta(00:00,00:01] = 8  -> cumulative(00:00,00:01] = 8
delta(00:01,00:02] = 5  -> cumulative(00:00,00:02] = 13
delta(00:02,00:03] = 12 -> cumulative(00:00,00:03] = 25
~~~

This explains the **mechanism**, not the exact code of a specific processor. Implementations may choose different start-time/reset markers, handle different metric kinds, and include their own guards.

### 5.2. Why do `max_stale`/`max_streams` matter?

A service with 10,000 active label combinations causes the converter to hold 10,000 state entries. If every request adds a distinct `request_id`, stream identities grow unboundedly, scaling memory with cardinality.

OTel Collector contrib's `delta_to_cumulative` processor documents these options:

~~~yaml
processors:
  delta_to_cumulative:
    max_stale: 5m
    max_streams: 100000
~~~

- `max_stale`: how long an idle stream's state is retained before eviction.
- `max_streams`: cap on tracked stream states; new streams beyond the cap may be **dropped**, not “auto-merged across labels”.
- The value 100,000 here is an **illustrative threshold**, not a recommended value. Check the README for actual defaults of your processor/version.

If state is evicted and the old stream reappears later, the converter starts a new epoch/cumulative baseline. A counter query must interpret that as a **reset** if the metric identity stays the same while the value drops.

### 5.3. Never send one stream's deltas to random converters

~~~mermaid
flowchart LR
  S["SDK emits Delta A1,A2,A3,A4"] --> L["Round-robin<br/>load balancer"]
  L --> C1["Collector 1<br/>state A1,A3"]
  L --> C2["Collector 2<br/>state A2,A4"]
  C1 --> B["Prometheus/backend"]
  C2 --> B
~~~

If two independent Collectors each sum half the deltas, they produce **two inconsistent cumulative histories** for the same identity. If outputs share Prometheus labels, this causes duplicate timestamps, out-of-order errors, bogus counter resets, or oscillating values. If outputs carry `collector_replica` labels, queries see two series **neither of which is a complete counter**.

You need **single-writer affinity**: every delta datapoint of the same logical stream must hit the same state owner via a stable partition key, convert early at the source/sidecar, or use a backend natively supporting delta. Sticky routing/consistent hashing does not prevent state loss when an owner crashes: define recovery/durability/RPO accordingly.

### 5.4. Add once, not on every retry

Suppose a Delta stream sends `+8` for `(T0,T1]`, the request times out after the destination accepted it, and the sender retries the same point.

If the converter **adds `+8` again**, cumulative jumps from 8 to 16 when only 8 events occurred. Safety requires idempotency/duplicate detection based on identity and interval, or matching upstream delivery semantics. The OTel protocol **does not promise exactly-once** across arbitrary collector/gateway/receiver chains.

A log trace can help spot this:

~~~text
(T0,T1] +8  accepted
(T0,T1] +8  replayed / duplicate
(T1,T2] +5  accepted
~~~

The logically accurate output is `8,13` if replays are handled properly. However, **never assume every processor version deduplicates overlaps/retries identically**; test your actual data path.

### 5.5. Resets when Collector/Prometheus restarts

When a converter holds state in memory and the process restarts, the old running sum is lost. New cumulative output starts at a fresh baseline and may show a **counter reset**. Prometheus's `otlp-deltatocumulative` docs explicitly state that in-memory state is lost on restart, resetting cumulative series.

Recording rules/alerts must accommodate this using `rate()` rather than raw `counter_now−counter_1h_ago`. Still, `rate()` only handles **validly represented** counter resets; it cannot recover deltas lost before the converter wrote them to storage.

### 5.6. Distinguishing lost state from lost raw deltas

Two different failures:

- **State lost, raw deltas complete from a new point:** converter opens a new epoch; from that time onward, cumulative accurately tracks new events.
- **Raw deltas permanently lost:** converter has no information about the missing events. Long-term totals stay skewed until the next reset/re-sync.

Do not just check that a PromQL line looks continuous. A monotonically non-decreasing cumulative counter can still **undercount** if deltas went missing without any gap marker.

## 6. Cumulative → delta: subtracting requires knowing the baseline

### 6.1. Basic transformation

Given two cumulative data points of the same stream:

~~~text
T1: cumulative=100, start=T0
T2: cumulative=125, start=T0
~~~

The converter can emit:

~~~text
(T1,T2]: delta = 125 - 100 = 25
~~~

If T3 has cumulative=145, the next delta is 20. This subtraction holds when timestamps advance and start time belongs to the same epoch.

Never emit the **current cumulative value as a delta** unless you know the producer just initialized: e.g., cumulative=100 may reflect hours of prior history before the Collector started watching; emitting delta=100 now double-counts old history in the backend.

### 6.2. The first-point problem

When a Collector first sees a stream at T1 with cumulative=100, it does not know whether 100 events happened in `(T0,T1]` or were already ingested by another backend.

OTel Collector contrib's `cumulative_to_delta` offers `initial_value`:

| Mode | Behavior | Risk |
|---|---|---|
| `auto` (default per current README) | Keeps/emits first point when start time suggests a counter newly started after process start; otherwise usually drops baseline | Heuristic, not guaranteed across all restarts/clocks |
| `keep` | Treats the first observed value as a delta | Can double-count prior history if gateway observes an existing stream |
| `drop` | Stores baseline without emitting a delta on the first point | Drops increments between true start and first observation |

Illustrative configuration snippet:

~~~yaml
processors:
  cumulative_to_delta:
    initial_value: auto
    max_staleness: 1h
    include:
      metric_types:
        - sum
        - histogram
        - exponentialhistogram
~~~

Use only if your actual Collector build includes this processor. Verify component names, options, `include/exclude`, and version; never assume an example config already runs on your cluster.

### 6.3. Source resets alter subtraction

~~~text
T1: cumulative=100, start=T0
T2: cumulative=125, start=T0
T3: cumulative=7,   start=T3_start (producer restarted)
~~~

At T2 delta=25. At T3 **do not** compute `7−125 = −118` and emit a negative delta for a monotonic Counter. Detect the new epoch via `StartTimeUnixNano` or reset semantics, then apply the first-point policy.

If a buggy source emits a decreased value without changing start time, the converter needs an appropriate policy: it may be a misreported counter reset or invalid data, not “negative requests”.

### 6.4. Missing data intervals

If T1 cumulative=100, T2=110 is missed, and then T3=145 arrives, subtracting `145−100=45` represents the **total increase over `(T1,T3]`**, not the delta of `(T2,T3]` alone.

For accurate semantics, the emitted delta covers `(T1,T3]`; never fabricate a “1-minute sample = 22.5” when T2 was never observed. If downstream requires fixed intervals, define an explicit resampling/aggregation policy and accept the approximation.

### 6.5. State cardinality and HA apply in reverse too

`cumulative_to_delta` must remember the last cumulative value, last end, start time, and schema for every stream. Its README warns of statefulness: **each metric stream should continue routing to the same Collector instance**.

An auto-scaling round-robin gateway can send T1 to Collector A and T2 to B; both treat their point as a first observation and inconsistently drop/keep it. Scaling Collector replicas **does not automatically improve accuracy** of stateful conversion.

### 6.6. Do not convert non-monotonic Sums with simple counter math

An OTel `UpDownCounter` can go from cumulative 20→15: `delta=-5` means 5 more tasks finished than started in the interval, **not a reset**. However, current `cumulative_to_delta` README notes it **excludes non-monotonic sums from conversion**. Do not force it to behave like a monotonic Counter or expect negative deltas without checking version/semantics.

If a backend needs changes in an UpDownCounter, choose a tool/processor supporting it properly or instrument state and derived queries intentionally. Never use Prometheus counter `rate()` to “measure job queue shrinking by 5”.

## 7. Resets, gaps, overlaps, and identity changes

### 7.1. Anomaly detection table

| Input | Signal | What the converter must check |
|---|---|---|
| Steadily increasing timestamps, contiguous intervals | Normal | Update state |
| `StartTime` shifts to a new epoch | Producer reset/restart | Do not subtract across epochs |
| `StartTime > Time` | Invalid datapoint | Reject/log per implementation |
| Two deltas with overlapping intervals | Duplicate/overlap or two sources | Never add blindly; apply policy |
| Gap between previous end and next start | Missing interval / pause | Do not fabricate missing data |
| New datapoint has earlier end time | Out-of-order | Buffer/reorder/reject per backend |
| Cumulative value drops with same start time | Invalid reset or producer bug | Do not treat as negative requests |
| Labels/Resource/Scope change | New identity | Old state no longer applies |
| Histogram bucket boundaries change | New schema | Do not subtract mismatched bucket vectors arbitrarily |
| Collector state evicted | Baseline lost | Reset or apply initial policy |
| HA replicas mix points | Multi-writer | Partition/sticky routing to avoid double counting |

### 7.2. Why is `StartTimeUnixNano` so critical?

Example of same series attributes when the producer restarts:

~~~text
producer epoch 1:
  start=10:00, T=10:15, cumulative=540

producer epoch 2:
  start=10:16, T=10:17, cumulative=12
~~~

These two points reflect **two separate accumulation windows**. The converter must rely on start time/reset logic rather than computing `12−540`. If a downstream translator drops start time or omits reset markers, the backend still sees a value decrease in a Prometheus counter, yet much of the semantics about **reset cause and missing intervals** is lost.

### 7.3. Identical labels do not guarantee the same logical writer

Two Pods accidentally sharing `service.name` while lacking `service.instance.id` may both emit `http.server.request.count{method="GET"}`. If resource-to-target translation collapses them into **one** Prometheus series, deltas from both Pods mix before conversion understands identity.

Correct:

~~~text
Resource A: service.name=checkout, service.instance.id=pod-a
Resource B: service.name=checkout, service.instance.id=pod-b
~~~

Preserve attributes/names so the backend maintains two distinct streams, then aggregate via `sum by(service_name)` **after** each stream converts cleanly. Never drop `instance`/`service.instance.id` upstream of stateful conversion when needed for identity.

### 7.4. Units and schemas are also part of semantics

A `duration` histogram in `ms` cannot be directly subtracted/added to a histogram in `s` merely because labels match. An `ExponentialHistogram` changing scale or having incompatible schemas may need an appropriate downscale/merge algorithm.

If an exporter simultaneously emits Sum and Histogram under the same metric name (or two different units), the OTel data model treats this as a **semantic conflict** requiring an error or verified conversion, not picking one value at random.

### 7.5. Overlaps are not always network glitches

Two data sources might independently tally **the same population**. If a Collector receives two delta histograms with overlapping intervals for the same logical identity, summing them is not automatically right: part of the events will be double-counted.

Conversely, if **two shards of distinct populations** have distinct identities, they can be aggregated spatially given compatible schemas while preserving provenance so streams stay distinguishable. Use **natural merging** appropriate to the point kind and data model rather than stripping labels assuming points magically sum cleanly.


## 8. Histogram kinds: converting temporality without losing distribution structure

### 8.1. A histogram bundles multiple correlated fields

An OTel explicit Histogram contains:

- `count`: total number of observations.
- `sum`: sum of observed values (when recorded).
- `explicit_bounds` and `bucket_counts`: buckets for the chosen boundaries.
- Optional `min`/`max`.
- Optional `exemplars`.
- `start_time_unix_nano`, `time_unix_nano`, and `aggregation_temporality`.

Converting delta ↔ cumulative must preserve **consistency across count, sum, and bucket counts**, not convert `count` while neglecting buckets.

### 8.2. Explicit histogram example with fixed boundaries

Assume values in seconds, OTel boundaries `[0.1, 0.5]` (three non-overlapping buckets):

~~~text
T1 cumulative:
  count=10, sum=2.4
  bucket_counts=[4,5,1]   # <=0.1, (0.1,0.5], >0.5

T2 cumulative:
  count=16, sum=4.4
  bucket_counts=[6,8,2]

Delta (T1,T2]:
  count=6, sum=2.0
  bucket_counts=[2,3,1]
~~~

`[2,3,1]` is the vector of **deltas in each non-overlapping OTel bucket**. When exposing classic Prometheus `_bucket{le=...}`, the translator produces **cumulative bucket values across thresholds**: at T2 those are `6` (≤0.1), `14` (≤0.5), `16` (+Inf), with cumulative temporality.

Never confuse OTel explicit histogram `bucket_counts=[6,8,2]` with Prometheus `_bucket{le="0.5"}=8`. The true Prometheus value for ≤0.5 is **6+8=14**.

### 8.3. If boundaries change between two snapshots

T1 uses `[0.1,0.5]` while T2 uses `[0.2,1.0]`: element-wise subtraction by index is wrong because bucket 0 no longer covers the same upper bound.

You may need rebinning/downscaling with evaluated accuracy bounds, or treat it as a new/incompatible stream. Never write an ad-hoc processor subtracting arrays and claiming “delta is accurate”.

### 8.4. ExponentialHistogram and Prometheus native histogram

OTel `ExponentialHistogram` encodes buckets using an exponential scale plus positive/negative/zero ranges. Some exporters translate it to Prometheus **native histograms**, subject to content negotiation, client/exporter, receiver, version, and storage backend support.

Converting temporality on an ExponentialHistogram may require adjusting scale for compatibility during merge/subtraction. **Changing temporality** and **changing histogram representation** are two distinct steps mathematically and in feature support.

For example, Collector input may be `ExponentialHistogram + DELTA`; to run `histogram_quantile()` as expected on a cumulative Prometheus native histogram, the pipeline must ingest/merge data accurately and the query backend must support the corresponding native histogram.

### 8.5. `histogram_quantile()` and bucket rates

Once a histogram is converted to **cumulative temporality and classic Prometheus metrics**, a common query is:

~~~promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

This query expects **cumulative counter classic histograms**. If raw delta bucket values are stored instead, calling `rate(..._bucket[5m])` verbatim fails because series are not cumulative counters. Delta-native backends require their own query syntax and explicit handling of non-overlapping bucket counts.

### 8.6. Sums can be negative; histograms are not always simple counters

Duration measurements are non-negative, so `_sum` increases monotonically; however, a Histogram summing values that can be negative (such as temperature) can decrease even as `count` grows. Do not blindly apply `rate(_sum)` like a counter in every situation. Prometheus documentation notes quantile/histogram queries depend on sum and bucket semantics.

When converting Histogram temporality, verify **units, boundaries, count, sum, min/max**, and exact queries before approving SLOs.

## 9. Current Prometheus OTLP delta capabilities

### 9.1. OTLP ingestion must be explicitly enabled

Prometheus Server includes an OTLP HTTP receiver (distinct from the Prometheus Remote Write receiver). Per current guides:

~~~bash
./prometheus \
  --config.file=prometheus.yml \
  --web.listen-address=127.0.0.1:9090 \
  --web.enable-otlp-receiver
~~~

Actual OTLP metrics ingestion endpoint:

~~~text
POST http://127.0.0.1:9090/api/v1/otlp/v1/metrics
~~~

**Do not confuse** with:

~~~text
POST /api/v1/write          # Prometheus Remote Write receiver, separate flag
GET  /metrics              # Prometheus text exporter/scrape
POST /v1/metrics           # OTLP/HTTP endpoint of a Collector, per its own config
~~~

Never expose the OTLP receiver publicly without authentication/TLS/reverse proxy; the guide states it is **disabled by default** for security. Ports and hostnames are lab examples, not cluster defaults.

### 9.2. Cumulative OTLP is the steadier path for PromQL counters

When the SDK exports cumulative monotonic Sums and Histograms, the Prometheus OTLP receiver maps them into the TSDB model under type/label/name translation rules. After ingest, standard counter/histogram functions work:

~~~promql
rate(http_server_request_count_total[5m])
~~~

The final metric name is **illustrative**: OTel name/unit translation strategy and `_total` suffix may differ—check actual metrics in `/api/v1/label/__name__/values` or the Expression browser. Never claim a guessed name will always appear.

### 9.3. Delta → cumulative **inside Prometheus**: feature flag

Per current Prometheus Feature Flags docs:

~~~bash
./prometheus \
  --config.file=prometheus.yml \
  --web.enable-otlp-receiver \
  --enable-feature=otlp-deltatocumulative
~~~

When enabled, Prometheus uses the delta-to-cumulative processor from OTel Collector contrib with documented defaults. State resides in memory:

- Prometheus restart → state lost → cumulative output may reset.
- Stale state is evicted per policy.
- Incurs memory/locking/state contention overhead, requiring benchmarking.
- Not every schema or conflicting stream can be converted unconditionally.

Prometheus documentation marks this feature **experimental**; verify the flag exists in `prometheus --help` and release notes of your running version, rather than treating it as a production default across all releases.

### 9.4. Native delta ingestion: a **different** option, no cumulative conversion

A separate flag:

~~~bash
./prometheus \
  --config.file=prometheus.yml \
  --web.enable-otlp-receiver \
  --enable-feature=otlp-native-delta-ingestion
~~~

Per Feature Flags documentation, when enabled, Prometheus **stores raw OTLP delta values** without accumulating them. This flag and `otlp-deltatocumulative` **cannot be enabled together**.

Feature status in current docs is **early-stage/experimental**:

- `StartTimeUnixNano` of delta points is ignored on the documented native ingest path.
- Metric metadata types for deltas may not yet express full semantics.
- Ingestion/query behavior can change across releases.
- PromQL does not automatically distinguish delta from cumulative across arbitrary series.

Do not pitch native delta ingestion as a drop-in replacement for existing Prometheus Counter dashboards and recording rules.

### 9.5. PromQL when storing native raw deltas

With raw delta points, counter functions like:

~~~promql
rate(http_requests_delta[5m])
~~~

or

~~~promql
increase(http_requests_delta[5m])
~~~

**do not yield accurate event rates/increases like cumulative counters**, because they compute differences between sample values rather than summing measured increments.

Prometheus docs suggest testing:

~~~promql
sum_over_time(http_requests_delta[5m])
~~~

to sum **observed delta values** in the window, dividing by window duration in seconds for an average rate:

~~~promql
sum_over_time(http_requests_delta[5m]) / 300
~~~

This is an **approximation over points in the range**, vulnerable to interval/range mismatches, sample gaps/overlaps, query step alignment, multi-writers, and dropped deltas. Do not treat it as equivalent to `increase()` on a cumulative counter in all cases.

### 9.6. Feature matrix

| Backend state | Incoming OTLP delta | Familiar queries | Trade-offs |
|---|---|---|---|
| Prometheus OTLP receiver, no delta feature | May be dropped/not accepted properly | No delta series for counter queries | Convert upstream or switch producer temporality |
| `otlp-deltatocumulative` | Accumulated to cumulative | `rate()`, `increase()` on converted counter | In-memory state, resets on restart |
| `otlp-native-delta-ingestion` | Raw delta values | Experimental `sum_over_time`-based logic | Incomplete semantics/metadata |
| Collector `delta_to_cumulative` before OTLP receiver | Prometheus receives cumulative | Traditional Counter/histogram PromQL | State/HA/cardinality lives in Collector |
| Another backend supporting delta natively | Backend-dependent | Backend-specific API/queries | Verify product/version |

**Important:** There is no single flag that simultaneously converts delta to cumulative and keeps raw deltas on the same feature path. If comparing both paths, use **isolated test environments** with separate identity and storage.

## 10. Collector pipelines: three selectable architectures

### 10.1. Option A — Keep cumulative and send OTLP to Prometheus

~~~mermaid
flowchart LR
  SDK["OTel SDK<br/>cumulative"] --> C["Collector OTLP receiver"]
  C --> E["OTLP/HTTP exporter"]
  E --> P["Prometheus OTLP receiver<br/>cumulative"]
  P --> Q["PromQL rate/increase"]
~~~

Minimal Collector YAML example:

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

exporters:
  otlphttp/prometheus:
    endpoint: http://127.0.0.1:9090/api/v1/otlp

service:
  pipelines:
    metrics:
      receivers: [otlp]
      exporters: [otlphttp/prometheus]
~~~

Note `otlphttp` uses a base endpoint; the exporter **typically appends** `/v1/metrics` for the metrics signal when `endpoint` is set. If using `metrics_endpoint` (a different field), it is a full metrics URL per implementation. Verify your exact Collector build with `otelcol validate`; avoid accidentally producing `/v1/metrics/v1/metrics`.

Here both processes are assumed able to reach each other's `127.0.0.1` (e.g., lab sharing a network namespace). In separate Kubernetes Pods, `localhost` is the Pod itself; use Service DNS and appropriate TLS/auth.

### 10.2. Option B — Delta producer, Collector accumulates then pushes OTLP cumulative

~~~mermaid
flowchart LR
  SDK["OTel SDK<br/>delta"] --> R["OTLP receiver"]
  R --> P["delta_to_cumulative<br/>stateful"]
  P --> E["OTLP/HTTP exporter"]
  E --> TSDB["Prometheus OTLP receiver"]
~~~

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

processors:
  delta_to_cumulative:
    max_stale: 5m
    max_streams: 10000

exporters:
  otlphttp/prometheus:
    endpoint: http://127.0.0.1:9090/api/v1/otlp

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [delta_to_cumulative]
      exporters: [otlphttp/prometheus]
~~~

**Mandatory distribution check:** `delta_to_cumulative` is a **Collector contrib/k8s** processor, marked alpha in its README and not guaranteed in a core `otelcol` binary. Putting it in a config on an unsupported binary will fail validation/startup rather than silently converting data.

A stateful converter must see all deltas of **each stream**; use a per-producer sidecar or stable sticky routing. If the Collector runs multiple replicas behind a round-robin load balancer, do not copy this config to production expecting accurate results.

### 10.3. Option C — Cumulative feeding a backend that requires delta

~~~mermaid
flowchart LR
  S["OTLP cumulative"] --> R["Collector receiver"]
  R --> P["cumulative_to_delta<br/>stateful"]
  P --> E["OTLP exporter"]
  E --> B["Delta-capable backend"]
~~~

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

processors:
  cumulative_to_delta:
    initial_value: auto
    max_staleness: 1h
    include:
      metric_types:
        - sum
        - histogram
        - exponentialhistogram

exporters:
  otlphttp/delta_backend:
    endpoint: https://metrics.example.invalid/otlp

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [cumulative_to_delta]
      exporters: [otlphttp/delta_backend]
~~~

`metrics.example.invalid` is a placeholder, not a real backend. The backend must support delta temporality and the corresponding API; **never send this directly to a Prometheus Remote Write receiver** expecting it to understand deltas. The processor here is stateful; review first-point policy, stream affinity, and reset behavior before choosing `initial_value`.

### 10.4. Components must be **enabled in the pipeline**

In OTel Collector, merely declaring:

~~~yaml
processors:
  delta_to_cumulative:
    max_stale: 5m
~~~

**does not activate the processor**. Its name must appear in `service.pipelines.metrics.processors` in the right order. Pipelines sharing a receiver/processor name may have separate runtime instances depending on Collector semantics; do not assume “one YAML block means shared state across pipelines” when single-writer semantics are required.

### 10.5. A pipeline rarely needs two opposing converters

This chain is usually pointless:

~~~text
SDK delta → delta_to_cumulative → cumulative_to_delta → delta backend
~~~

It adds state, first-point drops, reset edge cases, and overhead without adding information. If the backend accepts delta directly, keep delta; if Prometheus needs cumulative, convert **once** in the right place instead of chaining converters “just to be safe”.

## 11. Prometheus exporter, Prometheus receiver, and Remote Write are not the same

### 11.1. OTel Collector's Prometheus pull exporter

`exporters.prometheus` opens HTTP `/metrics` for Prometheus Server to scrape:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317

exporters:
  prometheus:
    endpoint: 127.0.0.1:8889

service:
  pipelines:
    metrics:
      receivers: [otlp]
      exporters: [prometheus]
~~~

Corresponding Prometheus job:

~~~yaml
scrape_configs:
  - job_name: otel-collector
    static_configs:
      - targets: ["127.0.0.1:8889"]
~~~

OTel compatibility docs note the Prometheus exporter works with **cumulative temporality** and SDK exporters/readers may enforce cumulative. When OTLP delta arrives at the Collector from an external producer, **do not assume** the pull exporter will accumulate deltas properly. Check the exporter version and convert upstream if needed.

Additionally, the exporter has state/metric expiration, timestamp exposure, name translation, and resource attribute mapping like `job`/`instance`/`target_info`; inspect actual output from `GET /metrics` before declaring end-to-end success.

### 11.2. OTel Collector's Prometheus receiver

`receivers.prometheus` lets the Collector **scrape Prometheus exposition endpoints** using familiar `scrape_configs`:

~~~yaml
receivers:
  prometheus:
    config:
      scrape_configs:
        - job_name: demo-app
          scrape_interval: 15s
          static_configs:
            - targets: ["127.0.0.1:8080"]

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    metrics:
      receivers: [prometheus]
      exporters: [debug]
~~~

This converts **Prometheus exposition → OTLP metrics**, distinct from Prometheus Server receiving OTLP push. Scraped sources following Prometheus counter/histogram semantics are usually cumulative. This example is only for inspecting datapoints in a lab; the `debug` exporter can leak labels/metadata and should not run detailed logs in production.

### 11.3. OTel Collector's Prometheus Remote Write exporter

`exporters.prometheusremotewrite` sends the **Prometheus Remote Write protocol**, not OTLP HTTP. The component's current README warns **non-cumulative monotonic, histogram, and summary OTLP metrics are dropped** by the exporter.

More valid cumulative branch:

~~~text
OTLP cumulative
    → OTel Collector
    → prometheusremotewrite exporter
    → Remote Write compatible receiver
~~~

Invalid branch without conversion or other support:

~~~text
OTLP delta
    → prometheusremotewrite exporter
    → "hoping the receiver accumulates it as a counter"
~~~

Current RW exporter config uses its own schema (e.g., `http.endpoint`, TLS/queue); do not mix it with `otlphttp.endpoint`. Check the README for your exact version to avoid copying obsolete options.

### 11.4. Four distinct HTTP URLs

| Path | Protocol | Who sends → who receives |
|---|---|---|
| `GET /metrics` | Prometheus text/OpenMetrics | Prometheus scraper → exporter |
| `POST /api/v1/otlp/v1/metrics` | OTLP/HTTP metrics | OTel SDK/Collector → Prometheus OTLP receiver |
| `POST /api/v1/write` | Prometheus Remote Write | Remote write sender → enabled receiver |
| `POST /v1/metrics` | OTLP/HTTP metrics | SDK/Collector → Collector OTLP HTTP receiver (if using default route) |

**Do not confuse** enabling `--web.enable-otlp-receiver` with `--web.enable-remote-write-receiver`. They are separate routes and protocols; HTTP 404/415 may simply mean wrong protocol/URL rather than a temporality bug.


## 12. High availability and routing for stateful conversions

### 12.1. Stateful is not like batch/filter

A `batch` processor simply buffers points briefly to cut request overhead. By contrast, `delta_to_cumulative` must hold running totals and `cumulative_to_delta` must hold previous cumulative values, along with start/end/identity per stream. Scaling a Collector Gateway to three replicas **does not automatically create three consistent copies of state**.

~~~mermaid
flowchart LR
  S["SDK: deltas for stream X"] --> LB["Round-robin LB"]
  LB --> C1["Collector 1<br/>receives X1,X3"]
  LB --> C2["Collector 2<br/>receives X2,X4"]
  C1 --> B["Backend"]
  C2 --> B
~~~

Both collectors only see subsets of intervals and build **two incorrect cumulative streams**, or write identical label sets/timestamps causing duplicates, out-of-order errors, or bogus counter resets. Charts may look continuous while silently undercounting.

### 12.2. Placing the converter next to the producer

~~~mermaid
flowchart LR
  A["App A<br/>delta"] --> CA["Sidecar A<br/>delta_to_cumulative"]
  B["App B<br/>delta"] --> CB["Sidecar B<br/>delta_to_cumulative"]
  CA --> G["Gateway forwards cumulative only"]
  CB --> G
  G --> P["Prometheus OTLP"]
~~~

Pros: establishes a single state owner near the producer tied to its lifecycle. Cons: sidecar restarts still lose in-memory state; each Pod spends dedicated resources. Ensure producer instance identity does not collide with another Pod.

### 12.3. Gateway with stable partitioning

~~~mermaid
flowchart LR
  A["SDK A"] --> R["Router by stable stream key"]
  B["SDK B"] --> R
  R --> C1["Collector 1: stream subset 1"]
  R --> C2["Collector 2: stream subset 2"]
  C1 --> P["Backend"]
  C2 --> P
~~~

The routing key must incorporate `Resource` (like `service.instance.id`), Scope, metric name/attributes, and writer identity—not just metric name. If resharding/autoscaling changes the owner, state on the old worker is lost to the new worker, causing drops or a new epoch. Sticky routing reduces risk; **it is not durability or exactly-once**.

### 12.4. Failure modes table

| Failure | Possible consequence | Required control |
|---|---|---|
| Converter restart | Running/last state lost | Mark reset, choose first-point policy |
| Same delta retried | Double-add | Interval idempotency/dedup per implementation |
| Missing delta interval | Cumulative undercount | Buffering/RPO/gap monitoring |
| Gateway routing shifts | New owner lacks baseline | Sticky partitioning/resharding plan |
| Two SDKs share identity | Two streams merged | Preserve resource/instance labels |
| State evicted | Next point treated as initial | Capacity/TTL tuning and alerts |
| Points arrive out of order | Negative/invalid diff or reject | Ordering and backend ingest policy |
| Receiver slows down | Queue grows, points arrive late | Backpressure monitoring |
| Hist boundaries change | Bucket vectors cannot be subtracted as before | Schema validation/rebin policy |

### 12.5. Capacity, cost, and limits

A processor tracking 50,000 distinct streams holds 50,000 state entries plus metadata/indexes/locks. If each request attaches `request_id` as a stream attribute, memory/churn scales with requests; raising `max_streams` cannot fix a broken label contract.

Prometheus `otlp-deltatocumulative` holds in-memory state and incurs synchronization overhead per docs. Measure RSS, queues, retries, drops/evictions, ingest errors, CPU, and samples/s after enabling the flag. There is no free lunch: SDK cumulative pays state at the source, Collector conversion pays state in the middle, and delta-native backends pay in query semantics.

## 13. Stream identity, units, and naming when converting to Prometheus

### 13.1. Multi-layered OTLP identity

~~~text
Resource:
  service.name = checkout
  service.namespace = commerce
  service.instance.id = checkout-7f4
InstrumentationScope:
  name = example.http.instrumentation
Metric:
  name = http.server.request.count
  unit = {request}
  type = Sum; monotonic = true; temporality = cumulative
Datapoint attributes:
  http.request.method = GET
  http.response.status_code = 200
~~~

These lines are illustrative, not a full protobuf message. When converting to Prometheus, the translator may map resource attributes to `job`/`instance` or `target_info`, normalize metric names, and add unit suffixes. If `service.instance.id` is dropped across two Pods so their labels match, the backend suffers collisions or a mixed-writer counter.

### 13.2. Not just renaming metrics

OTel name `http.server.request.duration` contains dots. Depending on version, the translator converts them to underscores and appends `_seconds` or `_total` per type/unit and `translation_strategy`. Strategies such as `UnderscoreEscapingWithSuffixes`, `NoUTF8EscapingWithSuffixes`, or `NoTranslation` carry trade-offs; suffix-less modes risk name collisions across metrics with differing types/units.

Inspect actually ingested metrics before locking down names in Grafana/rules. Never change `http.server.request.duration` to `http_server_request_duration_seconds` by guessing without verifying the exporter and version.

### 13.3. Unit conversion must be consistent

~~~text
T1 cumulative duration sum = 1200 ms
T2 cumulative duration sum = 1700 ms
Difference                =  500 ms = 0.5 s
~~~

If the output carries the `_seconds` suffix, scale values and Histogram boundaries to the same unit. Renaming without dividing by 1000 skews latency SLOs by three orders of magnitude. Temporality conversion **does not perform unit conversion by default**.

### 13.4. Resource attributes and cardinality

Prometheus can promote selected OTLP resource attrs; the rest typically relate to `target_info` per guide and translation strategy. Keep bounded labels for grouping (service, namespace, region), while preserving instance identity required for single-writer integrity.

Never promote `request_id`, `session_id`, unbounded task IDs, or raw paths onto every time series for debugging: converter state and TSDB cardinality will blow past limits. Logs/traces are better suited for per-transaction inspection.

### 13.5. Migration is a metric contract change

Any of the following changes can cause the same PromQL to return different results:

- Name translation or `_total`/unit suffixes.
- Cumulative ↔ delta temporality.
- Histogram boundaries/schemas or native vs classic.
- Export intervals and timestamp alignment.
- Resource attributes/target labels/instance identity.
- First-point/reset behavior and data loss policies.

A dashboard showing a line does not prove two pipelines measure identically. Compare sample sums, error rates, stream counts, and alerts before and after migration.


## 14. PromQL must reflect the temporality **stored in TSDB**

### 14.1. With valid cumulative monotonic counters

For example, after cumulative OTLP ingestion or delta→cumulative:

~~~promql
rate(http_requests_total[5m])
~~~

Returns estimated requests/second; `rate()` handles counter resets across samples in the window. To sum by service, **run `rate` before `sum`**:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

To count events over 30 minutes:

~~~promql
sum by (service) (
  increase(http_requests_total[30m])
)
~~~

Names are examples; actual labels/names may vary after OTel translation. `increase()` performs extrapolation over samples/steps, so it is not always equal to raw `end - start`.

### 14.2. With raw delta under experimental native Prometheus ingestion

If `http_requests_delta` stores increments every 30 seconds:

~~~promql
sum_over_time(http_requests_delta[5m])
~~~

sums the **delta values selected in the window**. Approximate average rate:

~~~promql
sum_over_time(http_requests_delta[5m]) / 300
~~~

Per service:

~~~promql
sum by (service) (
  sum_over_time(http_requests_delta[5m])
) / 300
~~~

These calculations are only reliable when point intervals are complete, without overlaps/duplicates/dropped data, and query ranges/steps align with the export interval. In the current native delta feature, `StartTimeUnixNano` may not be used by TSDB at query time, so PromQL cannot correct misaligned delta coverage.

### 14.3. Do not run `rate` on raw deltas

Suppose per-minute raw deltas are:

~~~text
8, 5, 12, 0, 9
~~~

`rate()` assumes a cumulative counter, sees **drops 8→5**, rises `5→12`, and drops `12→0`, applying counter-reset math; that is not request throughput. The true total across 5 intervals is `8+5+12+0+9=34` events, averaging roughly `0.1133/s` over 300 seconds.

Only with corresponding cumulative points `8,13,25,25,34` do `rate()`/`increase()` carry proper counter semantics. Never slap `_total` onto raw deltas and reuse old alerts.

### 14.4. Cumulative Classic Histogram

When a histogram is converted into classic cumulative counter buckets:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

With cumulative native histograms you can use:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

These two queries target **two distinct representations**. Raw delta bucket points are directly incompatible with `rate(bucket_counter[5m])`. Histograms with negative/NaN sums or mixed native types also require checking backend/query version behavior.

### 14.5. SLIs and alerts before/after conversion

An error ratio from cumulative counters:

~~~promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

If the exporter/translator emits `http_response_status_code` instead of `code`, the query returns empty even though metrics exist. If the denominator has no-data or equals 0, apply an explicit policy; do not mask missing raw data with `or vector(0)`.

**A metric contract must specify temporality + name + unit + labels + query form**, not merely metric name.

## 15. Observing conversion paths to detect data loss

### 15.1. Four telemetry layers to monitor

| Layer | What to measure | When broken |
|---|---|---|
| SDK/producer | Exported datapoints, temporalities, start/end times, resource identity | Missing input or wrong resets |
| Receiver/Collector | Received/accepted/rejected points, processor drops, queue/retries | Samples lost before conversion |
| Conversion state | Tracked stream count, evictions, first-point drops, resets, memory | Under/overcount, counter resets |
| Exporter/backend | Sent/failed/retried points, TSDB ingestion errors, query freshness | Data fails to arrive or arrives OOO |

OTel Collector exposes internal telemetry; metric names vary across builds/distributions. In labs, check Collector `/metrics` (if enabled) and look up the exact schema rather than assuming specific `otelcol_...` names always exist.

### 15.2. Inspecting data points before and after

In labs, enable a **debug exporter** to inspect metrics in the pipeline before and after conversion. Use two **separate pipeline branches** with redacted logs, never logging real trace IDs/user info in detailed output.

Example debug target:

~~~text
Input:
  metric=jobs_completed
  type=Sum monotonic
  temporality=DELTA
  start=00:01 end=00:02 value=5

Output:
  metric=jobs_completed
  type=Sum monotonic
  temporality=CUMULATIVE
  start=00:00 end=00:02 value=13
~~~

Verify identity, timestamps, and bucket structures, not just the numeric value. Outputting `13` with the wrong `start_time` may signal a different epoch to the backend.

### 15.3. Alerting when targets/metrics vanish

A completely dropped exporter can leave **zero metrics** in Prometheus; `up==0` only works if the endpoint is scraped directly by Prometheus. With OTLP push, add a **producer/collector heartbeat or canary** plus external health checks.

Example:

~~~promql
time() - timestamp(otel_conversion_canary_total)
~~~

gives the age of the sample picked by the instant selector, yet when the series is absent, the expression also turns empty. Use inventory/synthetic monitoring and `absent_over_time` tailored for known instances, not just an age query.

`otel_conversion_canary_total` is a hypothetical lab metric; **it does not mean** the Collector provides this metric by default.

### 15.4. Seeing resets in the backend is insufficient diagnosis

~~~promql
resets(http_requests_total[1h])
~~~

returns the estimated number of counter resets across samples. A reset can stem from app restart, stateful converter restart/eviction, identity collision, or a bug. Cross-check against `process_start_time_seconds`, Collector restarts, Kubernetes Pod lifecycle, and raw OTLP `StartTimeUnixNano`.

Never use `resets()` alone to pinpoint reset origin once OTLP metadata was stripped during translation.

### 15.5. Series exists yet total events are short

A converter can produce a **monotonically continuous** cumulative stream after dropping a delta interval; neither `rate()` nor `resets()` will flag it.

To test completeness:

- Generate a workload with a **known event count** in the lab.
- Capture raw delta/cumulative at the producer or a test receiver.
- Verify the final cumulative total matches expected events.
- Inject network gaps, batch retries, Collector restarts, and scale-outs.
- Compare received data and intervals/timestamps at every layer.
- Document RPO/duplicate policies; if exactly-once cannot be guaranteed, explicitly record the limits.

### 15.6. High cardinality also inflates Collector conversion state

Count distinct metric streams and labels before/after enabling conversion; if the SDK emits raw request paths, session IDs, or trace IDs as metric attrs, state caches grow with traffic. Fix name/attribute mappings before increasing `max_streams`. Per-request detailed telemetry belongs in logs/traces rather than metrics.

## 16. Runbook for troubleshooting cumulative/delta failures by symptom

### 16.1. Incident triage diagram

~~~mermaid
flowchart TD
  A["Metric query wrong/empty"] --> B{"OTLP datapoints<br/>at receiver?"}
  B -- "No" --> C["SDK/export interval, auth, endpoint, network"]
  B -- "Yes" --> D{"Point kind/temporality<br/>matches backend?"}
  D -- "No" --> E["Check processor, feature flag, exporter drop"]
  D -- "Yes" --> F{"State/identity/intervals<br/>contiguous?"}
  F -- "No" --> G["Reset/gap/overlap/round-robin/eviction"]
  F -- "Yes" --> H["Backend name/unit translation,<br/>TSDB ingest, PromQL"]
~~~

Fix only the offending layer. Never swap `rate()` to `sum_over_time()` hastily if input was already converted to cumulative; never insert a second converter if the exporter already enforces cumulative.

### 16.2. Step 1 — Capture the metric contract

Record:

~~~text
Environment / UTC timestamp:
Producer SDK language/version/exporter:
OTLP metric name/unit:
OTLP point kind (Sum/Histogram/ExponentialHistogram/Gauge):
Monotonic flag (if Sum):
AggregationTemporality:
StartTimeUnixNano / TimeUnixNano:
Resource + Scope + datapoint attributes:
Collector version/distribution and pipeline:
Conversion processor + config:
Prometheus version / enabled OTLP flags:
Backend metric name/labels/type:
PromQL query:
Baseline and symptom:
~~~

To compare semantics, you need **detailed inputs**, not merely a Grafana screenshot.

### 16.3. Step 2 — Verify receiver/protocol

If using the Prometheus OTLP receiver:

~~~bash
./prometheus --version
./prometheus --help | grep -E 'otlp|enable-feature'
~~~

Check `--web.enable-otlp-receiver` and URI `/api/v1/otlp/v1/metrics`. If using Collector OTLP HTTP receiver, verify the listener (commonly `:4318`) and `/v1/metrics` route; OTLP/gRPC uses a separate port/protocol—do not send HTTP JSON to a gRPC port.

HTTP 404/415/unsupported media type points to wrong URL/protocol, **unrelated** to temporality conversion.

### 16.4. Step 3 — Verify the processor is actually in the pipeline

~~~yaml
service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [delta_to_cumulative]
      exporters: [otlphttp/prometheus]
~~~

Seeing the processor declared under `processors:` **is not enough**. The exact build must contain that component and the pipeline must reference it.

In a lab with the Collector binary:

~~~bash
otelcol-contrib validate --config=collector.yaml
~~~

`otelcol-contrib` is a common example binary name, varying by environment. Validation checks config against supported components/schema; **it does not mathematically prove conversion output is right**.

### 16.5. Step 4 — Distinguish first-point / epoch resets

If the first datapoint disappears after every Collector restart, check `cumulative_to_delta.initial_value=auto/drop/keep` and start times. If a delta→cumulative counter resets after every Prometheus restart, check `otlp-deltatocumulative` and docs on in-memory state.

Do not blindly switch to `keep`; it may replay an entire cumulative baseline as a fresh delta and **double count** history.

### 16.6. Step 5 — Check HA routing

- Are multiple Collector replicas sitting behind round-robin?
- Is one producer/stream alternating between A and B?
- Is `service.instance.id` kept consistent?
- Did autoscaling/resharding coincide with the fault?
- Were Collector states/queues evicted or restarted?
- Are deltas arriving out-of-order or duplicated due to retries?

When stream ownership is unstable, tuning batching or raising `max_streams` will not fix semantics. Stabilize routing or relocate conversion.

### 16.7. Step 6 — Verify query type and intervals

- Cumulative Counter → `rate()/increase()`.
- Native raw delta → `sum_over_time()` and duration division per experimental guidance.
- Histogram → match classic/native and bucket schema.
- Gauge/non-monotonic Sum → do not blindly apply counter rates.
- Missing/out-of-order data → do not arbitrarily fill zeros.
- Resource labels/metric name/unit translation → align PromQL with the actual schema.

### 16.8. Step 7 — Verify after fixing

A fix is effective when:

1. Input OTLP points have accurate kind/temporality/interval/identity.
2. Converter output matches hand-calculated values and epoch timestamps.
3. Missing deltas are no longer silently ignored in known-event-count tests.
4. Backend stores series with accurate metric names/labels/units and zero ingest errors.
5. PromQL/SLIs/alerts preserve semantics across reset/gap/HA scenarios.
6. Receiver/exporter drops/retries/backpressure stay within bounds.
7. State cardinality/memory fits capacity.
8. Rollback exists and the metric contract is updated, with no stale queries left pointing at deltas.


## 17. Lab: proving conversion using data points with known values

### 17.1. Safety principles

Labs are strictly for **isolated test environments**, using synthetic metrics without personal data. Never open a production OTLP receiver to public networks for testing, delete WAL/TSDB, or emit unbounded-cardinality metrics against real traffic.

Complete the lab in one of two ways:

1. **Hand calculation/read-only:** work through the datapoint tables below and compare against your existing pipeline's output.
2. **Collector test:** run Collector contrib or a build containing the required processors in a disposable environment with a `debug` exporter or test receiver, then query lab Prometheus.

The illustrative commands **have not been run** on any learner system during authoring. Do not claim JSON/OTLP was auto-generated without a dedicated test producer.

### 17.2. Dataset 1 — Monotonic Sum

Suppose an OTLP monotonic Sum metric `checkout.completed`, one stream with constant Resource/Scope/attrs:

| Interval (UTC) | Delta input | Expected cumulative output |
|---|---:|---:|
| `(00:00,00:01]` | 8 | 8 |
| `(00:01,00:02]` | 5 | 13 |
| `(00:02,00:03]` | 12 | 25 |
| `(00:03,00:04]` | 0 | 25 |
| `(00:04,00:05]` | 9 | 34 |

**Proof:** `8+5+12+0+9=34`. Verify output `AggregationTemporality=CUMULATIVE`, `StartTime=00:00` across the same epoch, `Time=00:01..00:05` increasing, and no duplicate intervals.

If converter output reads `8,5,12,0,9` while tagged with cumulative counter labels/names, the pipeline **failed to convert**.

### 17.3. Dataset 2 — Cumulative to delta

Input:

~~~text
Cumulative:
(00:00,00:01] => 8
(00:00,00:02] => 13
(00:00,00:03] => 25
(00:00,00:04] => 25
(00:00,00:05] => 34
~~~

Once the initial baseline is established, subsequent deltas are:

~~~text
(00:01,00:02] => 5
(00:02,00:03] => 12
(00:03,00:04] => 0
(00:04,00:05] => 9
~~~

**The first point** may emit as delta=8 or be dropped depending on `initial_value=keep/drop/auto` and epoch detection. Document your test policy instead of treating a missing first point as an automatic regression.

### 17.4. Dataset 3 — Producer reset

~~~text
T1: start=T0, cumulative=40
T2: start=T0, cumulative=55
T3: start=T3_start, cumulative=6   # process restarted
T4: start=T3_start, cumulative=10
~~~

From T1→T2 delta=15. T3 must not emit `delta=-49`. This is a new epoch; first-point policy governs handling of 6. After T3, T4 delta=4.

A converter can emit cumulative output after reset with a new baseline while preserving counter reset semantics. Crucially, **never subtract across two start times**.

### 17.5. Dataset 4 — Missing delta

~~~text
Expected:
  (T0,T1] +8
  (T1,T2] +5
  (T2,T3] +12
  (T3,T4] +0

Actually delivered:
  (T0,T1] +8
  (T1,T2] +5
  (T3,T4] +0
~~~

If the converter blindly sums remaining points, T4 reports 13 instead of 25. Without a gap-marking mechanism, the cumulative chart stays smooth while **silently dropping 12 events**.

The lab goal is **detecting missing intervals via timestamps/expected event counts**, not “patching” by inventing a `+12` point that cannot be derived from lost data.

### 17.6. Dataset 5 — Duplicate delivery

~~~text
(T0,T1] +8
(T0,T1] +8   # retry of same interval
(T1,T2] +5
~~~

The true sum is `13` when the second `+8` is a duplicate retry, **not 21**. Test whether the collector/backend detects duplicate intervals/identities properly. OTLP transport does not guarantee exactly-once across all topologies; document how duplicates are accepted or rejected.

### 17.7. Dataset 6 — Histogram

With OTel explicit Histogram boundaries `[0.1,0.5]`:

~~~text
T1 cumulative:
  count=10; sum=2.4
  bucket_counts=[4,5,1]

T2 cumulative:
  count=16; sum=4.4
  bucket_counts=[6,8,2]

Expected delta (T1,T2]:
  count=6; sum=2.0
  bucket_counts=[2,3,1]
~~~

If output gives `bucket_counts=[2,3,1]` with count=7, data is inconsistent; if a translator emits final classic buckets at T2 as `[6,14,16]`, that is properly **cumulative across `le`**, not the raw OTel bucket vector.

If boundaries change between T1/T2, the test must flag **direct incompatibility** and require a rebin/schema policy rather than blindly subtracting arrays.

### 17.8. Checking lab runtime/config

On a Collector build containing the processors:

~~~bash
otelcol-contrib validate --config=collector.yaml
~~~

On a lab Prometheus OTLP receiver:

~~~bash
./prometheus --version
./prometheus --help | grep -E 'otlp-deltatocumulative|otlp-native-delta-ingestion'
~~~

Verify **only one** delta flag is chosen if needed (or neither if input is cumulative), `--web.enable-otlp-receiver` is enabled, and collector endpoints/TLS/network match.

To query data after ingest:

~~~bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=rate(checkout_completed_total[5m])'
~~~

`checkout_completed_total` and `service` labels are examples; real translated metric names may differ. Never use a curl query as an OTLP ingestion test; that endpoint **reads PromQL**, it does not ingest datapoints.

### 17.9. Verifying PromQL, not just output points

| Backend storage | Check | Expectation |
|---|---|---|
| Valid Cumulative Counter | `increase(metric_total[5m])` | Close to events in window, subject to extrapolation |
| Native raw delta | `sum_over_time(metric_delta[5m])` | Sum of observed increments given complete intervals |
| Cumulative Histogram | `rate(..._bucket[5m])` | Valid bucket rates when classic |
| Cumulative Native Histogram | `histogram_count(rate(metric[5m]))` | Count rate when supported by backend |
| Gauge | Read value/`delta()` per intent | Do not infer event counts |
| Absent source | Freshness/absence check | Do not turn into default zero |

Compare inputs and outputs in UTC, noting restart timestamps and pipeline edits. To verify exact counts, align test windows with collection intervals rather than arbitrarily querying 5m over only a couple of exports.

### 17.10. Lab report

~~~text
Producer/SDK/version:
Collector distribution/version:
Input point kind/temporality:
Output point kind/temporality:
Input start/end timestamps:
Output start/end timestamps:
Input point values:
Expected output by hand:
Observed output:
Metric name/unit/labels after translation:
Collector state/processor options:
Prometheus OTLP feature flags:
PromQL used:
Loss/duplicate/reset/gap results:
Evidence of RPO/stream affinity:
Conclusion: PASS/FAIL/UNKNOWN
~~~

A lab passes when **calculations + metadata + queries all agree**, not merely when a process returns HTTP 200.

## 18. Exercises with answers

### Exercise A — Identify temporality from intervals

Three points have `StartTime=T0` and `Time=T1,T2,T3`, values `8,13,25`. What is this?

**Answer:** **Cumulative**, because the points retain the same start timestamp across an epoch and represent `(T0,Tn]`.

### Exercise B — How does Delta advance start time?

Three points cover intervals `(T0,T1]`, `(T1,T2]`, `(T2,T3]`. What temporality?

**Answer:** **Delta**. Start timestamp advances to the previous interval's end timestamp.

### Exercise C — Calculate delta from cumulative

Cumulative at T1 is 120, at T2 is 149, sharing start time. What is delta `(T1,T2]`?

**Answer:** `149−120=29`, assuming no reset and the same logical stream.

### Exercise D — Accumulate deltas

Deltas of a stream are 3, 0, 7, 5. Starting from baseline 0, what is final cumulative?

**Answer:** `3+0+7+5=15`.

### Exercise E — Missing interval

Expected deltas 4, 9, 6, yet delta 9 is lost. Can it be deduced from 4 and 6?

**Answer:** No. A converter may only sum to 10 instead of 19; you need detection or another authoritative source.

### Exercise F — Can cumulative mask a missed sample?

Cumulative Counter T1=100, T2=110 missed, T3=140 arrives with same start time. Total difference T1→T3?

**Answer:** `40`. You know the total growth from T1 to T3 if no reset occurred, yet **you lose the exact distribution at T2**.

### Exercise G — Producer restart

T1 cumulative=200 start=T0; T2 cumulative=8 start=T2_new. Should delta=-192 be emitted?

**Answer:** No. Two different epochs; first-point/reset policy determines how 8 is handled.

### Exercise H — Does Gauge have temporality?

Can an OTel Gauge for temperature 28°C carry `AggregationTemporality=DELTA` like a Counter?

**Answer:** No per the OTel Metrics data model. Gauge is an instantaneous observation and has no aggregation temporality field like Sum/Histogram.

### Exercise I — Monotonic vs UpDownCounter

An UpDownCounter for running jobs drops 20→13. Can `rate()` on a Prometheus Counter interpret “−7 jobs in interval”?

**Answer:** No. UpDownCounter is non-monotonic, unlike counter event rates. Use gauge mapping/derivatives or instrument started/completed event counters separately.

### Exercise J — Cumulative histogram bucket counts

OTel histogram boundaries `[0.1,0.5]`, `bucket_counts=[4,5,1]`. Translated to classic Prometheus `le` buckets, what are the values?

**Answer:** ≤0.1=4; ≤0.5=`4+5=9`; +Inf=`4+5+1=10`.

### Exercise K — Delta histogram

T1 cumulative `bucket_counts=[4,5,1]`, T2=`[7,8,2]` (same boundaries). Delta `bucket_counts`?

**Answer:** `[3,3,1]`, count increased by 7. Do not subtract if boundaries changed incompatibly.

### Exercise L — Unrecoverable min/max

Cumulative max T1=20 and T2=20. Do you know the max for `(T1,T2]` alone is 20?

**Answer:** No. The event causing max 20 could have occurred in the older interval; cumulative max→delta max cannot be generally recovered.

### Exercise M — What does a Delta→cumulative processor store?

What must the converter retain between two points?

**Answer:** Running sum, identity, start/end/last timestamps, and relevant schema info. Looking at the current delta alone cannot build valid cumulative history.

### Exercise N — Cumulative→delta first point

A Collector Gateway starts mid-life of a counter and sees cumulative=5,000. What is the risk of `initial_value=keep`?

**Answer:** It may emit 5,000 as a new delta, **double-counting prior history** before the Collector started. `drop/auto` carry their own trade-offs to evaluate.

### Exercise O — Stateful processor behind round-robin

Deltas of the same stream alternate across two Collector replicas. Is accurate accumulation guaranteed?

**Answer:** No. You need stream affinity/single-writer ownership, conversion at producer/sidecar, or a raw-delta-capable backend.

### Exercise P — Collector/Prometheus restart

Prometheus uses `otlp-deltatocumulative`, the process restarts, and memory state is lost. What appears on the counter chart?

**Answer:** A **counter reset** in the cumulative series. Check process restarts/feature flags rather than assuming the app restarted.

### Exercise Q — Prometheus OTLP endpoint

Which protocol does `/api/v1/otlp/v1/metrics` belong to? Is it the same as `/api/v1/write`?

**Answer:** It is Prometheus's **OTLP HTTP metrics receiver**, enabled with `--web.enable-otlp-receiver`. `/api/v1/write` is the **Prometheus Remote Write** protocol with a different flag.

### Exercise R — Two OTLP delta flags

Can both `otlp-deltatocumulative` and `otlp-native-delta-ingestion` be enabled together?

**Answer:** No; per current Prometheus docs, these two feature flags are mutually exclusive.

### Exercise S — `rate` on raw delta

Raw delta values 8, 5, 12, 0, 9 are stored directly. Does `rate()` accurately represent request throughput?

**Answer:** No, because `rate()` expects cumulative counters. The native delta guide suggests `sum_over_time()` divided by window duration, subject to interval-completeness caveats.

### Exercise T — Collector remote write exporter

An OTLP delta monotonic Sum is sent straight through the `prometheusremotewrite` exporter. Is it guaranteed to convert into a cumulative counter?

**Answer:** No. Current README warns non-cumulative monotonic/histogram/summary metrics are dropped. Change temporality upstream or insert an appropriate processor, checking version.

### Exercise U — Prometheus pull exporter

Does the OTel Collector `prometheus` exporter send OTLP/gRPC POSTs into Prometheus?

**Answer:** No. It **exposes an HTTP `/metrics` exposition endpoint** for Prometheus Server to scrape, expecting an appropriate cumulative contract.

### Exercise V — Duplicate identity across Pods

Pods A/B share name/labels and the translator drops `service.instance.id`, merging both deltas before conversion. What goes wrong?

**Answer:** Loss of single-writer identity; the converter mixes two streams, causing duplicate/overlapping intervals, corrupted state, and broken PromQL. Preserve identity at producer/translation layers.

### Exercise W — Retention and state cache

`delta_to_cumulative.max_streams` hits its limit and drops new streams. Does increasing Prometheus TSDB retention fix it?

**Answer:** No. The limit is in Collector conversion state, not TSDB retention. Fix cardinality, partition sensibly, and tune capacity/policy at the right layer.

### Exercise X — Is declaring in YAML enough?

Collector YAML defines `processors.delta_to_cumulative`, yet `service.pipelines.metrics.processors` is empty. Does conversion happen?

**Answer:** No. Components must be **referenced in the metrics pipeline** and included in the Collector distribution to execute.


## 19. Production checklist: preserving semantics during conversion

### 19.1. Metric contract before wiring pipelines

- [ ] Each metric has documented **name, unit, kind, `is_monotonic` (for Sum), and temporality**.
- [ ] Input `StartTimeUnixNano`/`TimeUnixNano` inspected on real samples.
- [ ] Clear understanding of when producer/SDK resets streams or alters instance identity.
- [ ] Distinguished **temporal** cumulative from classic histogram **`le` boundary** cumulative.
- [ ] Not assuming Gauges have temporality or non-monotonic UpDownCounters behave as Prometheus counters.
- [ ] Input cumulative Sums/Histograms match downstream Prometheus counter/histogram expectations.
- [ ] Explicit decision when receiving raw deltas: convert upstream/backend vs query delta-native.
- [ ] Not renaming metric suffixes/names to mask temporality differences.
- [ ] Histogram schemas/units/bounds preserved or converted with verification.
- [ ] Accounted for min/max fields that cannot be recovered losslessly from cumulative to delta.
- [ ] Resource, instrumentation scope, and datapoint attributes preserve writer identity.
- [ ] Budgets set for label cardinality, sampling interval, and stream count.

### 19.2. Selecting the right conversion path

- [ ] Distinguished **OTLP/HTTP**, **OTLP/gRPC**, **Prometheus scrape/OpenMetrics**, and **Remote Write**.
- [ ] Prometheus OTLP receiver intentionally enabled via `--web.enable-otlp-receiver` if used.
- [ ] Senders use exact `/api/v1/otlp/v1/metrics` (when sending full signal URL) or the appropriate exporter base URL.
- [ ] Not sending OTLP payloads to `/api/v1/write` or Remote Write protobuf to OTLP endpoints.
- [ ] When using Collector `prometheus` exporter, actual output satisfies cumulative contract semantics.
- [ ] When using Collector `prometheus` receiver, understood it **scrapes** Prometheus text rather than accepting OTLP push.
- [ ] When using `prometheusremotewrite` exporter, addressed non-cumulative metrics that would otherwise be dropped.
- [ ] Prometheus OTLP delta feature enablement matches the exact server version.
- [ ] `otlp-deltatocumulative` and `otlp-native-delta-ingestion` **are not enabled simultaneously**.
- [ ] Native delta ingestion treated as experimental with dedicated test/query semantics.
- [ ] Each metric stream converts only where necessary, without pointless round-trip converters.

### 19.3. Stateful processors, resets, and HA

- [ ] Converter exists in the Collector distribution, not just in YAML text.
- [ ] Converter is enabled in `service.pipelines.metrics.processors` in the proper order.
- [ ] Cumulative→delta `initial_value=auto/keep/drop` policy discussed and tested.
- [ ] Delta→cumulative `max_stale`/`max_streams` sized to observed cardinality.
- [ ] Tested producer restarts and `StartTimeUnixNano` changes without subtracting across epochs.
- [ ] Tested Collector/Prometheus restarts causing conversion state loss.
- [ ] Tested missing intervals, duplicate retries, overlaps, and out-of-order arrivals.
- [ ] Not treating stateful converters as stateless services safe for arbitrary round-robin load balancing.
- [ ] Stream affinity, producer-colocated converter, or another single-writer policy enforced.
- [ ] Scale-up/scale-down/resharding has a reset/handoff and monitoring plan.
- [ ] Two producers/replicas are not merged into one identity before conversion.
- [ ] Retries of a delta cannot cause downstream double-addition without verification.
- [ ] Clear distinction between lost state, missed intervals, and lost raw metrics.

### 19.4. Histograms, units, and labels

- [ ] Explicit Histogram counts/bounds/sum/count match before and after conversion.
- [ ] Checked difference between OTel **non-overlapping `bucket_counts`** and Prometheus classic `le` cumulative counts.
- [ ] When boundaries/schemas change, arrays are not subtracted by index without a rebin/compatibility policy.
- [ ] When using native histograms, backend/exporter/query engine feature support verified.
- [ ] Cumulative min/max not misread as exact delta min/max.
- [ ] `ms`↔`s` unit changes scale both values and histogram bounds where needed.
- [ ] Metric name translation strategy locked/audited for type/unit suffix collisions.
- [ ] `service.instance.id`/`job`/`instance` preserved cleanly to keep streams distinct.
- [ ] Resource attributes promoted to labels passed cardinality review.
- [ ] Metrics do not attach request IDs/session IDs/trace IDs as unbounded labels.

### 19.5. PromQL, SLOs, and post-change verification

- [ ] True cumulative Counters use `rate()/increase()`.
- [ ] Raw deltas in delta-native backends use matching queries rather than counter `rate()`.
- [ ] Window/interval coverage verified before applying `sum_over_time()/duration` to deltas.
- [ ] Classic vs native histogram queries match the stored representation.
- [ ] Error ratios/latency SLIs and alerting rules compared before/after migration.
- [ ] No-data queries are not auto-filled with zeros and misread as 0 errors.
- [ ] Canary/known-event-count check exists to detect undercounting/overcounting.
- [ ] Resets and cross-collector routing verified in HA environments.
- [ ] Telemetry pipeline dashboards track accepted/rejected/sent/failed/retried points.
- [ ] Memory/state eviction/drops, queue backpressure, and data freshness monitored.
- [ ] OTLP receiver security reviewed (TLS/auth/network restrictions).
- [ ] Rollback, version matrix, and metric contract documentation accompany every change.

### 19.6. Final decision table

| If the goal is… | Option to consider | What must be verified |
|---|---|---|
| Keep existing PromQL counter dashboards | Producer/Collector exports cumulative | Counter resets and name/label mapping |
| SDK only emits delta, Prometheus needs cumulative | `delta_to_cumulative` or Prometheus OTLP conversion feature | State ownership and restart behavior |
| Backend only accepts delta | `cumulative_to_delta` when suitable | First-point/gap/reset policy |
| Avoid state in Collector Gateway | Emit cumulative from SDK or use delta-native backend | Producer memory/labels or query features |
| Feed Prometheus scrape | Cumulative `prometheus` exporter | HTTP endpoint, translation, expiry |
| Bring Prometheus scrape into OTel pipeline | `prometheus` receiver | Scrape configs, source semantics |
| Use Prometheus Remote Write backend | `prometheusremotewrite` with cumulative metrics | Delta-drop warning, receiver protocol |
| Try Prometheus native delta ingestion | `otlp-native-delta-ingestion` in lab | Early-stage, PromQL differs from counters |
| HA across multiple Collectors | Stable partitioning, sidecar converter, or state-aware design | Single writer, resharding/evictions |
| Preserve histogram quantiles | Matching type/schema/temporality/unit | Classic/native buckets, min/max caveats |

**Key takeaway:** **Cumulative** is the sum since an epoch's start time; **delta** is the aggregation over a single interval. The two forms can convert for certain point kinds, yet conversion **is not renaming a metric**: it requires state, accurate identity/timestamps, handling resets/gaps/duplicates, checking histogram boundaries/units, and backend support. With traditional Prometheus, Counter `rate()` assumes cumulative; with experimental raw delta-native Prometheus, queries and data completeness must be evaluated separately. Always verify **input → conversion → output → TSDB → PromQL** using test data with a known total.

## References

1. [OpenTelemetry Specification — Metrics Data Model: cumulative/delta, time windows, and conversions](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)
2. [OpenTelemetry Specification — Metrics SDK: MetricReader temporality and start timestamps](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)
3. [OpenTelemetry — Metrics supplementary guidelines: synchronous/asynchronous cumulative and delta examples](https://opentelemetry.io/docs/specs/otel/metrics/supplementary-guidelines/)
4. [OpenTelemetry — Prometheus and OpenMetrics Compatibility](https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/)
5. [OpenTelemetry — Prometheus client libraries vs OTel: cumulative exporter semantics](https://opentelemetry.io/docs/compatibility/prometheus/client-libraries/)
6. [OpenTelemetry Collector — Configuration: receivers, processors, exporters, pipelines, validate](https://opentelemetry.io/docs/collector/configuration/)
7. [OTel Collector Contrib — Delta to Cumulative Processor README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/deltatocumulativeprocessor/README.md)
8. [OTel Collector Contrib — Cumulative to Delta Processor README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/cumulativetodeltaprocessor/README.md)
9. [OTel Collector Contrib — Prometheus Exporter README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusexporter/README.md)
10. [OTel Collector Contrib — Prometheus Remote Write Exporter README and delta drop caveat](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusremotewriteexporter/README.md)
11. [Prometheus — Using Prometheus as an OpenTelemetry Backend: receiver and delta conversion](https://prometheus.io/docs/guides/opentelemetry/)
12. [Prometheus — Feature Flags: OTLP Delta Conversion vs Native Delta Ingestion](https://prometheus.io/docs/prometheus/latest/feature_flags/)
13. [Prometheus — HTTP API: OTLP receiver, Remote Write receiver, and Query API](https://prometheus.io/docs/prometheus/latest/querying/api/)
14. [Prometheus — Configuration: otlp resource promotion, storage, and labels](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
15. [Prometheus — Query functions: rate, increase, sum_over_time, resets](https://prometheus.io/docs/prometheus/latest/querying/functions/)
16. [Prometheus — Querying basics: selectors, lookback, staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
17. [Prometheus — Operators: aggregation and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
18. [Prometheus — Histograms and summaries: rate and histogram_quantile](https://prometheus.io/docs/practices/histograms/)
19. [Prometheus — Remote Write tuning: queue, WAL, retries](https://prometheus.io/docs/practices/remote_write/)
20. [Prometheus — Data model: metric identity and series labels](https://prometheus.io/docs/concepts/data_model/)

**Version note:** This lesson is based on OpenTelemetry Metrics Data Model/Collector and Prometheus documentation checked as of December 6, 2026. `delta_to_cumulative` is currently documented as alpha in Collector contrib's README, and `cumulative_to_delta` as beta, both carrying statefulness warnings. Prometheus feature flags for delta conversion and native delta ingestion may change across releases. In production, verify **exact version/distribution, enabled flags, per-backend semantics, and actual metric schemas**, never treating example thresholds/numbers in this lesson as accuracy or durability guarantees. No Collector/Prometheus services were started or reconfigured while authoring this lesson.
