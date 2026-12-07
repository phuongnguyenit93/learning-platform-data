# Mapping OTel Metrics, Histograms, and Temporality

A metric flowing from OpenTelemetry into Datadog carries more than a name and value. Data point type, unit, attributes, time window, and transformations along the delivery path all govern how it should be read. A chart with numbers can still be semantically wrong if it sums cumulative totals, averages percentiles, or divides two metrics with mismatched scopes.

This lesson walks through separating those layers, reading histograms, and choosing appropriate temporality. Examples use `orders-api` with known synthetic data. Actual mapping must be verified against the deployed SDK, Agent/Collector, exporter, and intake path.

## 1. Three data-type layers to separate

| Layer | Example | Question to answer |
| --- | --- | --- |
| Instrument in code | Counter, UpDownCounter, Gauge, Histogram | What kind of measurement does the app record? |
| Metric data stream in OTLP | Sum, Gauge, Histogram, ExponentialHistogram | How did the SDK aggregate and represent the data? |
| Type/aggregation in Datadog | Count, gauge, distribution, or histogram per supported ingest path | How does the backend store and query the numbers? |

A Counter instrument is not a promise that the backend stores an endlessly rising cumulative curve. Nor does a Histogram instrument automatically equal DogStatsD's HISTOGRAM metric type.

The OTel API records measurements; the SDK and Views can determine the metric stream's aggregation. Reading the instrument name is only the first step, insufficient to know the final payload. [OpenTelemetry Metrics documentation](https://opentelemetry.io/docs/concepts/signals/metrics/).

When reviewing an important metric, document the full contract:

```text
Name and purpose
Source instrument
OTLP data point type
Unit
Attributes/resource identity
Monotonicity if Sum
Temporality if applicable
Export interval and ingest path
Actual type/aggregation in Datadog
Queries/dashboards/monitors using it
```

## 2. The instrument must match the business question

Selection examples:

| Question | Suitable instrument | Mistake to avoid |
| --- | --- | --- |
| How many orders were processed? | Counter incremented per defined outcome | Writing running total since process start into an additive Counter each time |
| How many tasks are currently active? | UpDownCounter or suitable observable instrument | Incrementing without decrementing on error/cancel branches |
| What is the current temperature or value? | Gauge matching source semantics | Summing snapshots over time like an event count |
| What is the distribution of processing time? | Histogram recording duration of each operation | Recording only an average and expecting to recover p95 |

Instruments record differently: an `add(1)` call increments a counter differently from a callback reporting a current total. Choose based on language API and data source, not because the metric name contains `count`.

A metric counting "payment attempts" also differs from "orders with final payment failure." If each order retries three times, both can be right while having different denominators. Document definitions before using them in error rates.

## 3. Read OTLP Sum by monotonicity and temporality

Sum is additive according to its model. Two properties to inspect are:

| Property | Question |
| --- | --- |
| Monotonicity | Can the total measurement only increase semantically, or can it go up and down? |
| Temporality | Does the value cover a new interval or accumulate from a start point? |

In Datadog's OTLP mapping documentation, delta sums map to count; cumulative monotonic sums are differenced; cumulative non-monotonic sums are represented as gauge. Verify version and ingest path before applying rules to a specific metric. [OTLP Metric Types reference](https://docs.datadoghq.com/opentelemetry/reference/otlp_metric_types/).

These labels are not measures of application health. A monotonic counter reset from a new process is a lifecycle event, not negative requests. A non-monotonic value decreasing can be normal behavior, such as active tasks dropping as they complete.

Do not turn a current gauge value into a count just because you want a sum function on a dashboard. Preserve the source's meaning before choosing a representation.

## 4. Delta and cumulative express the same work two ways

Suppose a process starts at `t0`, with three consecutive 10-second windows:

| Window | New requests | Delta report | Cumulative report |
| --- | --- | --- | --- |
| (t0, t1] | 10 | 10 | 10 |
| (t1, t2] | 5 | 5 | 15 |
| (t2, t3] | 9 | 9 | 24 |

Total requests over the 30 seconds:

```text
Delta:      10 + 5 + 9 = 24
Cumulative: final value 24, given known start and proper coverage
Wrong:      10 + 15 + 24 = 49
```

With cumulative, points repeat prior history. With delta, consecutive windows are non-overlapping across a continuous stream. Start/end timestamps are essential data for identifying intervals and resets. [OTel Metrics Data Model documentation](https://opentelemetry.io/docs/specs/otel/metrics/data-model/).

In the delta example, per-window rates are 1, 0.5, and 0.9 requests/second. A total of 24 requests and an average rate of 0.8 requests/second are two different representations, not two metrics to add together.

Once Datadog converts the stream to count/rate along the pipeline, pick queries/aggregations matching the ingested type. Do not take an extra derivative just because the original instrument was a Counter.

## 5. Temporality is not export interval or rollup

Three independent concepts:

| Concept | Meaning |
| --- | --- |
| Temporality | Time span the aggregated value represents |
| Export/collection interval | Cadence at which the SDK collects and sends data |
| Query rollup | How the backend aggregates points for display/calculation |

An exporter can send cumulative every 10 seconds or every 60 seconds. A 5-minute dashboard rollup does not turn a cumulative payload into delta.

For instance, changing the export interval from 10 to 60 seconds can put more requests into each delta point because the window is longer. Do not conclude traffic jumped sixfold from point height on a count graph if the query is not time-normalized.

For gauges, clarify the desired time aggregation: last, average, or maximum mean different things. Summing queue-length snapshots does not yield the number of jobs that passed through the queue.

When comparing before and after, keep or account for changes in export interval, rollup, and aggregation. If all three change together, a differently shaped graph curve does not prove application behavior changed.

## 6. Resets, initial points, and state loss when converting cumulative to delta

Cumulative-to-delta conversion needs the prior point of the same stream. Given values:

```text
t1: 100
t2: 130
t3: 170
```

the differences between known points are 30 then 40. Yet when a consumer first starts at t1, it cannot assume 100 is new work in the current window. It may have accumulated for hours beforehand.

After an application restart:

```text
Before restart: 170 with old start time
After restart:    3 with new start time
```

This is not a delta of -167. The new lifecycle must be recognized rather than producing negative numbers and hiding them with arbitrary clamping.

Datadog recommends preferring delta for applicable types to reduce state dependency and startup gaps when converting cumulative. Cumulative conversion also requires points of the same series to reach the same stateful component. [Producing Delta Temporality Metrics guide](https://docs.datadoghq.com/opentelemetry/guide/otlp_delta_temporality/).

Do not treat "no data at the initial point" as proof the application processed zero requests. Check start timestamps, consumer state, and initial-point handling policy.

## 7. Scaling Collectors can alter measurements

Suppose a cumulative series arrives alternately at Collector A, B, then A:

```text
Source: 100 → 130 → 170
A sees: 100 →       170
B sees:       130
```

Each consumer holds a different fragment of history. If both compute deltas independently, results can miss intervals or diverge from the expected series depending on initial/reset policies.

The Collector cumulative-to-delta processor is stateful. Routing must keep points of the same stream hitting the right stateful processor consistently; restarts, resharding, or state eviction must all be evaluated. [Official cumulative-to-delta processor README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/cumulativetodeltaprocessor/README.md).

Where sources can emit delta with accurate semantics, consider doing so close to the source to simplify downstream pipelines. If converting in the Collector:

- Confirm component/name support in the distribution and version.
- Choose initial-point and state-lifetime policies deliberately.
- Preserve stream identity prior to the conversion step.
- Verify restarts and replica count changes with known data.

Placing the processor in YAML does not make it run; it must be wired into the metrics pipeline. Avoid adding a conversion step just from seeing it in another example without knowing whether the payload is already delta or cumulative.

## 8. Histograms capture a population of measurements

An OTLP histogram is not a list of every individual duration. It summarizes the population into count, sum, buckets, and optional fields depending on data type.

Example with four durations in seconds:

```text
0.05 ; 0.12 ; 0.20 ; 0.80
```

With explicit boundaries:

```text
0.1 ; 0.5 ; 1.0
```

the lesson's bucket table is:

| Range | Observations |
| --- | --- |
| (-∞, 0.1] | 1 |
| (0.1, 0.5] | 2 |
| (0.5, 1.0] | 1 |
| (1.0, +∞) | 0 |

Invariants checkable against raw data:

```text
Count = 1 + 2 + 1 + 0 = 4
Sum = 0.05 + 0.12 + 0.20 + 0.80 = 1.17 seconds
Mean = 1.17 / 4 = 0.2925 seconds
```

Do not confuse OTLP per-bucket counts in this example with cumulative `le` values commonly seen in Prometheus exposition formats. Converted to that representation, cumulative counts would be 1, 3, 4, 4; summing them would double count.

When ingesting data, verify representation before applying formulas; the word `bucket` alone does not distinguish the two formats.

## 9. Histograms have two "cumulative" dimensions easily confused

One dimension is bucket structure; the other is aggregation temporality over time.

| Dimension | Example |
| --- | --- |
| Count per bucket value range | How many observations fall in each range |
| Temporality over time | Whether the histogram covers a new interval or since start time |

An explicit histogram with per-bucket counts can still carry cumulative temporality. "Non-cumulative buckets by boundary" does not mean delta over time.

Example with the same boundaries, adding two durations of 0.08 and 0.30 seconds in the next window:

```text
Delta next window:
  bucket counts = [1, 1, 0, 0]
  count = 2
  sum = 0.38 seconds

Cumulative covering both windows:
  bucket counts = [2, 3, 1, 0]
  count = 6
  sum = 1.55 seconds
```

When start time and structure are compatible, differencing cumulative histograms can yield new count/sum/buckets. Never arbitrarily difference histograms across two processes, two boundary sets, or merged identities.

Cumulative min/max also cannot be turned into new-interval min/max simply by subtraction. Process-lifetime extrema do not contain enough history for that.

## 10. Explicit and exponential histograms

| Type | Design characteristics to understand |
| --- | --- |
| Explicit bucket histogram | Boundaries declared explicitly; convenient when specific thresholds matter |
| Exponential histogram | Buckets follow exponential/scale structure; fits wide value ranges with matching resolution |

Neither type reconstructs individual discarded observations. Once compressed into buckets, the backend derives statistics at the available resolution.

With explicit buckets, place boundaries around thresholds of interest. If targeting requests over 0.5 seconds, a 0.5 boundary clarifies the example's count. If a bucket spans 0.1 to 10 seconds, you cannot tell precisely how many observations in that bucket exceeded 0.5 from the bucket count alone.

Exponential histograms require pipeline scale/translation support. Converting between types or reducing resolution can change precision and representation. Keep SDK/View configs and pipeline details in the metric record to explain post-upgrade differences. [OTel Metrics SDK aggregation specification](https://opentelemetry.io/docs/specs/otel/metrics/sdk/).

Do not alter buckets just to make charts look smoother without assessing impact on monitors/SLOs and comparability with prior data.

## 11. Histogram mapping in Datadog depends on path and version

Avoid claiming every OTLP histogram is always stored as the same type across all configurations. Datadog has Agent OTLP, Collector/Datadog Exporter, and direct OTLP intake paths; translator history and versions can differ.

For current direct OTLP metrics intake, Datadog documentation requires delta and states explicit/exponential histograms are stored natively with bucket structure. Legacy histogram translation options on that path may no longer take effect per published changes. [Direct OTLP Metrics Intake documentation](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/metrics/).

For running Agents/Collectors, check the release/component and actual metric metadata. If histograms are translated into distributions or component series under older configs, queries and suffixes/aggregations must reflect that representation.

A mapping checklist for a histogram:

```text
Ingest path and translator version
OTLP histogram type + temporality + unit
Metric name after mapping
Storage type reported by Metrics Catalog/Explorer
How count/sum/min/max and percentiles can be queried
How tags/resources are kept or transformed
Whether legacy configs still apply
```

Do not look for `<name>.sum` and `<name>.count` and conclude data is missing if the current path supports direct aggregation on the histogram metric. Conversely, do not delete old suffix dashboards before checking which representation they query.

## 12. Aggregate count and sum before computing a mean

Suppose two instances in the same window:

| Instance | Observations | Mean duration | Total duration |
| --- | --- | --- | --- |
| A | 100 | 0.1 seconds | 10 seconds |
| B | 1 | 1 second | 1 second |

Mean across all observations:

```text
Global mean = (10 + 1) / (100 + 1)
            ≈ 0.10891 seconds
```

Averaging the two means `(0.1 + 1)/2 = 0.55` seconds weights each instance equally rather than each request.

When querying in Datadog, use population-level aggregation for the represented type instead of unintentionally averaging pre-aggregated values. Clarify whether you want "mean of all requests" or "mean across instances" before writing the query.

When a single request records a histogram multiple times, histogram count reflects measurements, not necessarily requests. If every retry records duration, the mean describes attempts; getting final request duration requires a different source or recording site.

## 13. Percentiles cannot be combined by averaging

`p95` of A and B is insufficient to recover the overall service p95. Each percentile is merely a statistic of its own population; it lacks the full distribution and weights.

Even a weighted average of p95 values is not the formula for overall p95. Compatible distributions must be merged first, then percentiles computed from the combined population per backend capabilities.

If the pipeline routes data into a Datadog distribution, use distribution aggregations for proper whole-set analysis rather than replacing it with a gauge named `latency.p95`. [Datadog Distributions documentation](https://docs.datadoghq.com/metrics/distributions/).

With bucketed histograms, percentile accuracy depends on bucket structure and backend algorithms; do not call it microsecond-exact raw p95 if the source does not supply that resolution.

Distinguish two questions:

```text
Below what value do 95% of all service measurements fall?

How many instances have their own p95 exceeding the threshold?
```

Both can be useful, yet require different sources and aggregations. Never label two such charts identically as "service p95."

## 14. Units and scale must stay consistent end to end

Suppose a source histogram records seconds:

```text
Value = 0.2
Unit = s
```

If a dashboard displays milliseconds, it can show 200 ms via appropriate metadata/display units. Do not both multiply values by 1,000 in a processor and let another layer convert seconds to milliseconds without checking.

Cases to watch:

| Symptom | Hypothesis |
| --- | --- |
| Latency off by ~1,000x | Seconds/milliseconds misinterpreted or converted twice |
| Sum grows with traffic yet mean looks wrong | Count/sum have mismatched scope or units |
| One version has same metric name but different type | Instrument registration or pipeline mapping changed |
| Histogram has count but no useful distribution | Buckets missing/coarse or representation differs from query expectation |

Keep unit, type, and meaning stable for a given metric name. Never emit the same name as a gauge in one process and a histogram in another to "stay dashboard-compatible." Plan a clear migration when a data contract must change. [Datadog Metric Types documentation](https://docs.datadoghq.com/metrics/types/).

## 15. Identity and cardinality affect correctness too

A stream is not just a metric name. Resource, instrumentation scope, and attributes all identify data in the OTel model. With stateful cumulative conversion, accidentally merging two processes into one stream can corrupt deltas.

For example, two independent replicas emit cumulative totals while losing identity before the conversion step. The consumer can see interleaved sequences from two sources instead of one continuous counter. Dropping tags must not break semantics and try to compensate with dashboard filters later.

Distinguish:

- Preserving sufficient source identity for accurate conversion.
- Intentionally aggregating dimensions after the appropriate step.
- Choosing indexed/queryable tags to manage cardinality per backend capabilities.

Use only attributes serving real analysis. Normalized and grouped `route` values are generally far easier to manage than raw URLs with IDs, order IDs, or user IDs. Rising series count is a cost/resource issue, yet arbitrarily stripping attributes needed for state is also a data-integrity risk.

When merging histograms across sources, check compatibility of population, unit, and bucket representation. Never merge response size with request duration just because two streams share a name by naming mistake.

## 16. Where to configure delta and how to verify

In SDKs/exporters supporting the environment preference, you can select:

```text
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=Delta
```

Support varies by language/version. This is a preference interpreted by the implementation per instrument type; it is not an instruction that turns gauges into delta counts or guarantees every scraped source changed. Inspect the payload or diagnostics for the specific metric.

If a source cannot emit delta as required, a Collector can perform conversion for supported types. Pick one layer to own responsibility and record that config in the metric contract. Do not tweak SDK, receiver, processor, and exporter simultaneously without knowing which layer actually alters the data.

With direct intake requiring delta, the criterion must be that the final sent payload carries the right temporality, not merely "set the Delta env var in the app." A scrape receiver or other processor along the path may generate/transform streams with different semantics.

Cross-check representation at three points when needed: source, before final export, and Datadog. For verbose diagnostics, restrict to synthetic test data to avoid logging large attribute sets or real values.

## 17. Verify with a known dataset

A lab suite should include at least:

| Case | Known input | What to prove |
| --- | --- | --- |
| Counter | 10, 5, 9 events across three windows | Total 24, matching rate, not summing cumulative to 49 |
| Gauge | Snapshots 4, 7, 3 | Snapshot sum is not treated as event count |
| Histogram | Four durations 0.05; 0.12; 0.20; 0.80 s | Count 4, sum 1.17, mean 0.2925, and accurate buckets |
| Restart | New process after cumulative sequence | No negative delta or unintended old-total spike |
| Consumer restart | Collector/Agent restart in lab | Initial-point policy and gap understood |
| Two replicas | Each replica has its own sequence | No mixed state or duplicate emission |
| Unit | Value 0.2 seconds | Displays 200 ms when converted accurately, not 0.2 ms |
| No observations | Empty window | Distinguish missing, zero count, and stale gauge |

Use a dedicated test metric namespace, log identity/timestamps, and wait for the exact export interval. Do not create type conflicts with existing production metrics.

After ingest, check metadata and queries before adding monitors. If totals mismatch, walk the chain instrumentation → aggregation → temporality → identity → export → mapping → query; do not tweak dashboard formulas to force-fit an upstream bug.

## 18. Mistakes to avoid and hands-on exercise

| Mistake | How to re-check |
| --- | --- |
| Counter in code is always a cumulative gauge in backend | Inspect OTLP type and actual mapping |
| Summing all cumulative points to get total | Apply differencing/resets and proper semantics |
| Delta means sending every second | Temporality and export interval are independent |
| Gauge decreasing is a reset bug | Gauges can legitimately decrease |
| Histogram count equals request count | Check how many measurements each request records |
| OTLP bucket counts always match Prometheus `le` | Distinguish per-bucket vs. cumulative-by-boundary |
| Averaging per-host p95 gives service p95 | Merge compatible distributions before computing percentiles |
| Subtracting cumulative max gives window max | Extrema cannot be derived like counter deltas |
| Every Datadog path stores histograms identically | Check intake/component/version |
| Same metric name implies same contract | Check type, unit, identity, and semantics |
| Scaling Collector has nothing to do with temporality | Conversion is stateful and needs stream continuity |
| Missing first point means zero traffic | Could be initial-point policy or missing state |

Hands-on exercise: choose one counter and one duration histogram in a test service, draft a metric contract, and emit known values. Trace the data through the active Agent/Collector/intake path, confirming temporality, mapping, and count/sum/mean invariants. Next, test a restart and two replicas in the lab, recording what is missing and why. Finally, write queries for total, rate, mean, and percentile matching the actual representation, explaining scope and precision for each result.