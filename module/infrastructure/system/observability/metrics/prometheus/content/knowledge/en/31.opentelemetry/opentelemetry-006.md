# Histogram mapping and checking component-level support

An application emits an **OTLP Histogram** for HTTP request duration. The OpenTelemetry Collector receives it cleanly, Prometheus runs normally, yet the Grafana dashboard using **histogram_quantile** shows no data. Another pipeline receives **ExponentialHistogram** and exports via **Prometheus remote write**; the receiver returning HTTP 2xx does not guarantee every histogram sample traversed the entire pipeline, especially when one component only supports floats or rejects delta temporality.

This lesson belongs to the **OpenTelemetry** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. Across the entire Prometheus operational journey—from scrape, discovery, relabeling, label design, and PromQL to recording/alerting rules, TSDB, Grafana, performance, and cardinality—histograms are the data type most easily corrupted when crossing between the OpenTelemetry and Prometheus models.

**Learning objectives:**

1. Understand and distinguish **OTel Histogram (explicit bounds)**, **OTel ExponentialHistogram**, **Prometheus classic histogram**, **Prometheus native histogram**, and **NHCB (native histogram with custom buckets)**.
2. Manually map OTLP **non-cumulative `bucketCounts`** into cumulative classic Prometheus **`_bucket{le=...}`** series alongside **`_sum`** and **`_count`**.
3. State when **ExponentialHistogram** maps to a native histogram, scale/zero-threshold bounds, and why lost bucket precision cannot be restored later.
4. Distinguish **delta/cumulative temporality**, timestamps, resets, and stateful converter handling.
5. Verify every hop: **SDK → OTLP receiver → processors → exporter → Prometheus ingress/scrape → remote write → backend → PromQL/Grafana**.
6. Configure common pipelines with **OTLP/HTTP**, **Prometheus scrape exporter**, **Prometheus remote write exporter**, and **Prometheus receiver** in the Collector.
7. Write accurate PromQL for classic and native histograms, validating count/sum/rates/quantiles/SLOs instead of relying on similar-looking metric names.
8. Run compatibility checks, pinpoint which hop drops/converts samples, manage costs/labels, and follow an incident runbook.

## 1. Treating histograms as an end-to-end pipeline contract

### 1.1. One metric crossing multiple layers

~~~mermaid
flowchart LR
  App["Application + OTel SDK"] -->|"OTLP HTTP/gRPC"| Rec["Collector OTLP Receiver"]
  Rec --> Proc["Processors: batch/temporality/attributes"]
  Proc --> Exp["Exporter: OTLP, Prometheus, or remote write"]
  Exp --> In["Prometheus/remote backend ingestion"]
  In --> TSDB["TSDB: classic / native / NHCB"]
  TSDB --> Q["PromQL + Grafana"]
~~~

**Every arrow has its own contract**: accepted data types, protocol, temporality, metadata, labels, exemplars, and error handling. A Collector receiver may accept OTLP ExponentialHistogram while the downstream exporter drops or transforms the sample format. A Prometheus server ingesting native histograms does not guarantee a remote backend accepts them if the remote-write sender/receiver is incompatible.

### 1.2. “Do we have histograms?” is an incomplete question

You must answer **all six questions**:

1. Does the application emit **Histogram** or **ExponentialHistogram**, with valid Count, Sum, boundaries, and exemplars?
2. Do data points carry **aggregation temporality = CUMULATIVE** or **DELTA**?
3. Does the Collector include compatible receivers, processors, and exporters in the **exact binary/version/distribution**?
4. Is the egress **Prometheus text exposition**, **protobuf scrape**, **OTLP/HTTP**, or **Prometheus Remote Write protobuf**?
5. Does the server/backend store **classic float series**, **native histogram samples**, **NHCB samples**, or drop them?
6. Are PromQL/Grafana querying **`_bucket`** or **the unsuffixed metric name**, with accurate aggregation semantics?

An HTTP 200 at one hop merely confirms **that hop's protocol request succeeded**, not what sample type landed at the end.

### 1.3. Four common integration designs

~~~text
A. OTel SDK -> OTLP HTTP -> Prometheus built-in OTLP receiver
B. OTel SDK -> OTLP -> Collector prometheus exporter -> Prometheus scrape /metrics
C. OTel SDK -> OTLP -> Collector prometheus_remote_write exporter -> Remote backend
D. Prometheus exporter -> Collector prometheus receiver -> OTLP exporter -> Backend
~~~

A, B, C, and D **differ fundamentally** in receiver, transport, temporality, and histogram exposition. Never copy a config option from path B onto A expecting identical behavior.

### 1.4. Easily confused terminology

| Term | What it is | What not to mistake it for |
|---|---|---|
| OTel **Histogram** | OTLP data points with **explicitBounds + bucketCounts** | Not immediately Prometheus `_bucket` series |
| OTel **ExponentialHistogram** | OTLP buckets defined by **scale/offset/zeroCount** | Not classic histograms with `le` labels |
| Prometheus **classic histogram** | Separate float counter series **`_bucket/_sum/_count`** | Not a single native histogram sample |
| Prometheus **native histogram** | Single histogram sample storing bucket distribution, sum/count | Not separate `_bucket` float series |
| **NHCB** | Native histogram using **custom bucket boundaries** | Does not share precision/semantics with native exponential buckets |
| **Prometheus OTLP receiver** | Endpoint receiving OTLP/HTTP metrics | Not the Prometheus remote-write receiver |
| Collector **prometheus exporter** | Serves **`/metrics`** for Prometheus pull | Not a remote_write push exporter |
| Collector **prometheus_remote_write exporter** | Pushes remote write protobuf to backend | Not a `/metrics` server to scrape |
| Collector **prometheus receiver** | Actively scrapes Prometheus exposition | Not a server receiving Prometheus remote_write |

### 1.5. Verification rule

Claiming “histograms are supported” requires **proof that a data point carrying Count/Sum/Buckets** traveled from source to **final query** with accurate labels and timestamps. **Seeing the metric name in autocomplete** or **having a Grafana panel** does not prove all series and bucket distributions survived.

## 2. OTel Histogram: contents and temporality

### 2.1. Explicit-bucket data point

An OTLP Histogram data point carries fields such as:

~~~text
Metric name: http.server.request.duration
Unit: s
AggregationTemporality: CUMULATIVE
Attributes: http.route="/checkout", http.request.method="GET"
TimeUnixNano: ...
StartTimeUnixNano: ...
Count: 10
Sum: 3.40
ExplicitBounds: [0.1, 0.5, 1.0]
BucketCounts: [2, 3, 4, 1]
Min/Max: optional
Exemplars: optional
~~~

**All numbers here are hypothetical for lab study.** Given N explicit bounds, OTLP has **N+1 bucket counts**. These counts represent **observations inside each individual bucket range**, not cumulative totals.

### 2.2. Understanding bucket boundaries

With explicit bounds `[0.1, 0.5, 1.0]`, per OTel histogram convention:

| Bucket index | Value range (seconds) | Individual BucketCount |
|---|---|---:|
| 0 | x ≤ 0.1 | 2 |
| 1 | 0.1 < x ≤ 0.5 | 3 |
| 2 | 0.5 < x ≤ 1.0 | 4 |
| 3 | x > 1.0 | 1 |
| Total | All observations | **10** |

The bounds list omits `-Inf` or `+Inf` as explicit elements in `ExplicitBounds`. Classic Prometheus represents the final bucket implicitly via **`le="+Inf"`**.

### 2.3. Count and sum

**Count** is the number of observations; **Sum** is the total of observed values (in the same unit). Sum is optional in OTLP and has special rules for negative/NaN values. Do not assume every exporter/backend emits **`_sum`** or native histograms when the source omits sum; check conversion rules. Never reconstruct Sum by multiplying bucket midpoints by counts: that is only an **approximation** and can be wildly off.

### 2.4. Cumulative and delta

~~~text
CUMULATIVE:
  Interval 00:00..00:30 => count=10
  Interval 00:00..01:00 => count=18
  Interval 00:00..01:30 => count=25

DELTA:
  Interval 00:00..00:30 => count=10
  Interval 00:30..01:00 => count=8
  Interval 01:00..01:30 => count=7
~~~

Same events, yet the numbers in the two streams mean different things. **Prometheus classic buckets/count carry counter semantics**, increasing cumulatively so `rate()` and `increase()` work accurately. Injecting **deltas 10,8,7** into a cumulative counter stream causes PromQL to treat `10→8` as a **counter reset**, yielding wrong rates.

### 2.5. StartTimeUnixNano and TimeUnixNano

The OTel data model uses **TimeUnixNano** for when the data point was recorded and **StartTimeUnixNano** (start of the interval/accumulation epoch, potentially omitted on some streams). Start timestamp helps receivers interpret resets and continuity.

Exporter/collector restarts, start-time shifts, or dropped intervals cannot be handled properly merely by sorting points by `TimeUnixNano`. Delta→cumulative conversion generally requires **per-series state**.

### 2.6. Exemplars are not just another bucket count

An exemplar links a notable observation to trace context such as **`trace_id/span_id`** when supported by transport and storage. It does not change Count/Sum/BucketCounts statistically. If a pipeline drops exemplars, histogram counts remain intact. Test the exemplar path separately—never assume missing Grafana trace links mean the entire histogram was lost.

### 2.7. OTLP metric identity is more than a name

A metric stream also carries **Resource attributes**, instrumentation scope, data point attributes, name, unit, type, and temporality. Mapping to Prometheus turns resource attributes into **`job/instance`**, **`target_info`**, or promoted labels. Two OTel streams sharing a name with different units/types must never be merged blindly after name translation: doing so causes **series collisions**, mixed sample types, or wrong quantiles.

## 3. Explicit histogram → classic Prometheus histogram

### 3.1. Converting per-bucket counts to cumulative buckets

Given OTel **`[2,3,4,1]`**:

~~~text
OTel bucket 0 = 2    -> Prom le="0.1" = 2
OTel bucket 1 = 3    -> Prom le="0.5" = 2+3 = 5
OTel bucket 2 = 4    -> Prom le="1.0" = 2+3+4 = 9
OTel bucket 3 = 1    -> Prom le="+Inf" = 2+3+4+1 = 10
~~~

**Formula:** `CumulativeBucket(i) = sum(BucketCounts(0..i))`. This conversion is **lossless with respect to bucket counts** when all buckets, count, and metadata are preserved accurately.

### 3.2. Hypothetical classic exposition

Under common default normalization, OTel metric **`http.server.request.duration`** with unit `s` becomes **`http_server_request_duration_seconds`**; exact naming/suffixes depend on `translation_strategy` and version, not a fixed universal name.

~~~text
# HELP http_server_request_duration_seconds Request duration
# TYPE http_server_request_duration_seconds histogram
http_server_request_duration_seconds_bucket{http_route="/checkout",le="0.1"} 2
http_server_request_duration_seconds_bucket{http_route="/checkout",le="0.5"} 5
http_server_request_duration_seconds_bucket{http_route="/checkout",le="1.0"} 9
http_server_request_duration_seconds_bucket{http_route="/checkout",le="+Inf"} 10
http_server_request_duration_seconds_sum{http_route="/checkout"} 3.40
http_server_request_duration_seconds_count{http_route="/checkout"} 10
~~~

**This example only illustrates valid structure**: the OTel data point must be correspondingly **CUMULATIVE**. Never take 10 observations from a single delta window and repeatedly expose them across scrapes as a cumulative counter. Quotes/names/units must be checked against your real exporter.

### 3.3. Series count and cardinality

A classic histogram with **B explicit bounds** typically creates:

~~~text
B+1 bucket series (including +Inf)
+1 _sum
+1 _count
= B+3 float time series / labelset
~~~

With 10 explicit bounds and 12,000 labelsets:

~~~text
13 series × 12,000 = 156,000 active series
~~~

That excludes series churn, exemplars, `target_info`, and other metrics. Migrating to NHCB/native histograms lowers series count, yet **does not erase bucket storage costs, query CPU, or existing historical blocks**.

### 3.4. Classic validation invariants

- **`_bucket{le}`** values within one labelset must not decrease as `le` grows (monotonic cumulative buckets).
- **`_bucket{le="+Inf"}`** must match **`_count`** for the same identity/timestamp.
- **`_sum`** carries the measurement unit, while `_count` counts observations.
- For counter histograms tracking positive durations, **bucket counts** increase over time unless the counter resets.
- Histograms with negative values: do not assume `_sum` is monotonic; verify semantics before running `rate` on sum.

### 3.5. Classic conversion mistakes

| Mistake | Consequence |
|---|---|
| Putting `[2,3,4,1]` straight into `le` buckets | `le=0.5` bucket decreases? Invalid histogram |
| Missing `+Inf` bucket | `histogram_quantile` returns wrong/missing values; check count |
| Setting `_count=9` instead of 10 | Loses final observation and corrupts denominator |
| Converting `ms→s` inconsistently between bounds and sum | Quantiles off by 1000× |
| `_bucket` holds delta exposed as cumulative | `rate()` sees false counter resets, error budgets wrong |
| Labels differ across bucket/sum/count | Cannot combine into one histogram identity |
| Computing `avg(per-pod p95)` | Not the population p95 |

### 3.6. PromQL for classic

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

**`le`** must be retained in the aggregation so `histogram_quantile` sees boundaries. **`rate` before `sum`** handles per-series counter resets. For fraction of requests faster than an existing bucket threshold, divide that bucket's rate by the service's `_count` rate.

### 3.7. Raw observations cannot be recovered

Converted histograms retain **count/sum and bucket distributions**, not individual request latencies. From 10 observations grouped into buckets, exact p95 cannot be recovered if it falls inside a bucket; `histogram_quantile` **interpolates** within the bucket. Converting classic↔NHCB does not restore raw events already aggregated away.

## 4. ExponentialHistogram → Prometheus native histogram

### 4.1. Structure differs from explicit bounds

OpenTelemetry `ExponentialHistogram` defines bucket boundaries via a **scale**. Bucket growth factor:

~~~text
base = 2 ^ (2 ^ (-scale))
~~~

With `scale=0`, `base=2`. With `scale=3`, `base≈1.0905`, giving 8 buckets between 1 and 2. Higher scales yield finer resolution at the cost of more buckets/memory.

An OTLP `ExponentialHistogram` data point contains fields like:

~~~text
AggregationTemporality: CUMULATIVE
Count: 500
Sum: 104.5
Scale: 3
ZeroCount: 5
ZeroThreshold: 0
Positive: Offset, BucketCounts[]
Negative: Offset, BucketCounts[]
StartTimeUnixNano / TimeUnixNano
Min/Max: optional
Exemplars: optional
~~~

**Fields shown are illustrative**, not a complete payload whose bucket counts sum to `count=500`.

### 4.2. Buckets differ from classic

| Property | OTel explicit histogram | OTel exponential histogram |
|---|---|---|
| Boundaries | List of **ExplicitBounds** | Computed from **Scale, Offset**, zero bucket |
| BucketCounts | Count per bucket, non-cumulative | Count per bucket, non-cumulative |
| Negative and positive ranges | Defined by explicit boundaries | Separate Positive/Negative, plus ZeroCount |
| Bucket precision | Depends on chosen bounds | Relative error bounded by scale |
| Prometheus representation | Classic `_bucket/_sum/_count` or NHCB | Standard exponential native histogram |
| Query classic `_bucket` | Available when classic output | **Not automatically present** when native output |
| Count/sum in PromQL | `_count`/`_sum` | `histogram_count()`/`histogram_sum()` |

OTel `ExponentialHistogram` **has no `le` label** per bucket like classic Prometheus; using classic queries requires backend-supported conversion into approximated/selected explicit boundaries, losing part of the precision.

### 4.3. Scale compatibility and downscaling

Per the native histogram specification, Prometheus standardizes exponential schemas across **-4..8**:

- OTel scale **3** maps cleanly to native schema 3.
- OTel scale **>8** is **downscaled** to a compatible schema (typically 8), reducing resolution while preserving distribution totals by merging buckets.
- OTel scale **< -4** is rejected by certain converters/native schemas and may be **dropped/rejected**.
- Version-specific constraints may apply to zero threshold, bucket count, negative/positive buckets, and ingestion options.

Never try to “upscale after ingest” to regain merged precision. Forcing an ExponentialHistogram onto classic explicit boundaries requires evaluating bucket rounding errors—never promise exact equivalence.

### 4.4. Semantics-preserving conversion is more than renaming

OpenTelemetry scale/offset uses dense bucket arrays; Prometheus native uses sparse spans/deltas, different bucket index conventions, and counter reset hints. Converters must also handle ZeroCount, Sum, Count, timestamps, NaN, negative observations, and cumulative temporality.

In OTel→native, **never assume it is just a name change**. An exporter lacking a compatible conversion implementation effectively treats that histogram type as **unsupported**, even if it parses the OTLP message.

### 4.5. Native histograms use one primary metric name

A native histogram stream is typically queried by its base name:

~~~promql
http_server_request_duration_seconds
~~~

There are no automatic float series suffixed **`_bucket`, `_sum`, `_count`**. Functions extracting Count/Sum from native histograms are:

~~~promql
histogram_count(http_server_request_duration_seconds)
~~~

~~~promql
histogram_sum(http_server_request_duration_seconds)
~~~

And observation rate over time:

~~~promql
histogram_count(
  rate(http_server_request_duration_seconds[5m])
)
~~~

This is the single biggest difference when migrating classic→native: old dashboards querying **`_bucket`** return empty even while native data ingests cleanly.

### 4.6. Service-wide native p95 in PromQL

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_server_request_duration_seconds[5m])
  )
)
~~~

Omit **`le`** because native histograms do not use an `le` label like classic. Aggregation **`sum`** operates directly on native histogram samples, subject to compatible bucket schemas/boundaries. For mean latency:

~~~promql
sum by (service) (
  histogram_sum(rate(http_server_request_duration_seconds[5m]))
)
/
sum by (service) (
  histogram_count(rate(http_server_request_duration_seconds[5m]))
)
~~~

**Mean** is the average observation, not p95. Handle denominator=0 explicitly in dashboards/alerts rather than assuming 0ms.

### 4.7. Exponential histograms and negative observations

OTel `ExponentialHistogram` supports Positive, Negative, and Zero buckets. Not all older clients/backends support negative ranges fully; invalid conversion can drop portions/series, skewing **Count** and quantiles.

Latency is non-negative, yet metrics tracking signed deltas can go negative. Never apply an “all observations >=0” policy to every histogram simply because durations are common.

### 4.8. Exemplars on the native path

Even where the Collector **`prometheus` exporter** supports ExponentialHistogram→native, its current README notes **native histogram exemplars are not yet supported by that exporter**. Other paths may support exemplars at specific hops.

When verifying, separate conditions:

1. Native buckets/count/sum are preserved accurately.
2. Exemplars survive or are unsupported per component.
3. Trace context links cleanly in Grafana/backend.
4. Do not mark histogram data lost merely because exemplars are absent.

### 4.9. Native histogram stability does not turn on every ingest path automatically

Prometheus native histograms arrived experimentally in v2.40 and became **stable in v3.8**. Yet in 3.x releases, **scraping native histograms over `/metrics` still requires `scrape_native_histograms` and protocol support**; older feature flags may become no-ops in newer versions.

**OTLP/HTTP into the built-in receiver** is a separate ingress path and does not share that scrape config switch. Always verify the **actual ingress path**, not just server version.

## 5. NHCB: native histograms with custom buckets

### 5.1. What is NHCB?

NHCB (*Native Histogram with Custom Buckets*) stores the bucket layout of a **classic/OTel explicit histogram** inside a single **native histogram sample**. It avoids spawning B+3 float series per labelset when ingesting NHCB only, while querying via native histogram functions.

Conceptually:

~~~text
OTel explicit-bounds Histogram
  -> classic Prometheus histogram (traditional default)
  or
  -> NHCB native sample (when conversion is enabled/supported)
~~~

NHCB **does not** turn explicit boundaries into an exponential schema. Quantile error still depends on the **explicit bucket widths**, while storage/query efficiency mirrors native histograms.

### 5.2. Example converting an explicit histogram accurately

OTel:

~~~text
ExplicitBounds = [0.1, 0.5, 1.0]
BucketCounts   = [2, 3, 4, 1]
Count          = 10
Sum            = 3.40
~~~

Classic output:

~~~text
..._bucket{le="0.1"} = 2
..._bucket{le="0.5"} = 5
..._bucket{le="1.0"} = 9
..._bucket{le="+Inf"}= 10
..._sum              = 3.40
..._count            = 10
~~~

NHCB output (conceptual):

~~~text
NativeHistogramSample:
  custom boundaries: [0.1, 0.5, 1.0]
  bucket counts: [2, 3, 4, 1]
  sum: 3.40
  count: 10
~~~

**NHCB is not a 6-line Prometheus text exposition**; this depicts internal sample structure, not text format to paste onto `/metrics`.

### 5.3. Built-in Prometheus OTLP receiver config

On Prometheus versions supporting this option:

~~~yaml
otlp:
  convert_histograms_to_nhcb: true
~~~

This controls conversion of **OTLP explicit-bucket Histograms** when Prometheus ingests OTLP directly. Current docs default to **false** (classic); verify your exact server version.

**Do not confuse** with:

~~~yaml
scrape_configs:
  - job_name: legacy-apps
    convert_classic_histograms_to_nhcb: true
~~~

The second option converts **scraped classic histograms** from `/metrics` into NHCB on ingest, not the OTLP push receiver. These two settings sit in different places and govern different ingress paths.

### 5.4. Classic→NHCB migration can empty panels

If prior to migrating, queries used:

~~~promql
sum by (le, service) (
  rate(http_server_request_duration_seconds_bucket[5m])
)
~~~

then after enabling **`convert_histograms_to_nhcb`**, the base metric holds native histogram samples while **`_bucket`** float series stop updating or retain only pre-cutover history.

Migrate queries to:

~~~promql
sum by (service) (
  rate(http_server_request_duration_seconds[5m])
)
~~~

wrapped in `histogram_quantile()` for percentiles. Never conclude data was lost before inspecting the base metric in Query API and checking sample types.

### 5.5. Avoid keeping both representations and double-counting

During migration, collector/exporter or Prometheus scrape settings may keep **both classic and NHCB**. If a dashboard adds counts from both:

~~~text
classic count rate = 100 requests/s
NHCB histogram_count(rate(...)) = 100 requests/s
sum of both = 200 requests/s  (double count!)
~~~

Both representations reflect the **same observations**. Pick one as authoritative for SLOs, using dual representation strictly for time-bounded parity checks during rollout.

### 5.6. Custom bucket boundary mismatch

NHCB still relies on explicit boundaries; if two instances emit different boundaries, aggregation triggers compatibility issues, annotations, or degraded distribution estimates. Standardize a **uniform bucket schema** per service/team before summing across instances.

Standard exponential native schemas downscale more gracefully for merging, yet still require version and backend support. “Stored as native” does not mean arbitrary custom boundaries merge seamlessly.

### 5.7. When to choose NHCB?

- Existing explicit-bucket SDK histograms where reducing float series count while keeping exact boundaries is desired.
- Query/reporting layer, storage, and remote-write path have been verified for native/NHCB.
- Scheduled migration exists for dashboards moving from **`_bucket/_sum/_count`** to native histogram functions.
- Controls exist against double-counting during dual-write, along with a rollback plan.

Do not pick NHCB solely to cut cardinality if your final export backend only understands classic histogram floats.

## 6. DELTA/CUMULATIVE and histogram continuity

### 6.1. Prometheus Counter semantics require cumulative sequences

Example across four 5-second intervals:

| T | Requests in interval | OTel DELTA Count | OTel CUMULATIVE Count |
|---|---:|---:|---:|
| 00:05 | 10 | 10 | 10 |
| 00:10 | 8 | 8 | 18 |
| 00:15 | 7 | 7 | 25 |
| 00:20 | 15 | 15 | 40 |

Writing 10,8,7,15 directly into a `_count` counter causes `rate()` to mistake drops `10→8` and `8→7` for **resets**. To produce a valid cumulative stream, the converter must track per-identity **state**, sum delta windows, and handle resets/start timestamps.

### 6.2. Delta→cumulative is a stateful processor

~~~text
OTLP Histogram DELTA:
  T1: buckets A/B/C; count 10
  T2: buckets A/B/C; count 8

Stateful accumulator:
  T1: cumulative count 10
  T2: cumulative count 18

Prometheus classic _count:
  T1: 10
  T2: 18
~~~

When the Collector restarts or one stream splits across two Collector replicas lacking shared state, the accumulator **loses prior history**, failing to distinguish missed intervals from resets. Thus processor choice, persistence, stream-key routing, and replica topology are all part of the **conversion contract**.

### 6.3. Appropriate Collector processor

Collector contrib offers the **`deltatocumulative` processor** to convert delta points to cumulative (alpha/beta status, exact config name, and version details must be verified against your binary). Conceptual config example:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "0.0.0.0:4317"

processors:
  delta_to_cumulative: {}

exporters:
  otlphttp/backend:
    endpoint: "https://otlp-backend.example.net"

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [delta_to_cumulative]
      exporters: [otlphttp/backend]
~~~

**Note:** Collector contrib's README uses **`delta_to_cumulative`** as the YAML component key. While the source folder is **`deltatocumulativeprocessor`**, that is not the YAML field name. Use **`delta_to_cumulative`** here and verify your Collector binary/distribution actually includes it before starting.

### 6.4. Processor config requires distribution verification

A Collector contrib build containing the processor can use:

~~~yaml
processors:
  delta_to_cumulative:
    max_stale: 5m
~~~

This is an isolated processor block; it only runs when listed under **`service.pipelines.metrics.processors`** and present in the binary. Minimal Collector distributions omit many contrib processors. Per component docs, it remains **alpha**; explicitly test state retention across restarts, late arrivals, and HA.

**Statefulness:** the accumulator keeps recent samples in memory and loses state on restart; `max_stale` evicts inactive streams. Test resets, duplicate intervals, and late arrivals in HA topologies.

### 6.5. Do not confuse with the reverse-direction processor

- **`deltatocumulative`**: accumulates DELTA into CUMULATIVE—for destinations expecting cumulative Counters.
- **`cumulativetodelta`**: subtracts consecutive CUMULATIVE points to produce DELTA—for delta-only backends, yet produces streams incompatible with downstream exporters requiring cumulative.

Having both processors in one pipeline without clear data justification invites state gaps and altered reset semantics. Identify **source temporality** and destination requirements first, then apply the minimal necessary conversion.

### 6.6. Collector `prometheus_remote_write` exporter and delta

Per current README, Collector's **Prometheus Remote Write Exporter** **drops non-cumulative monotonic, histogram, and summary OTLP metrics**. This boundary is very easy to miss.

Scenario:

~~~text
SDK sends DELTA Histogram
  -> OTLP receiver: OK
  -> batch processor: OK
  -> prometheus_remote_write exporter: DROPS non-cumulative
  -> remote backend: histogram missing
~~~

Adding a proper delta→cumulative processor preserves histogram data for export, **provided stream routing is sticky** and the version is tested. Never cite “HTTP receiver returned 200” as proof remote_write stored data.

### 6.7. Prometheus built-in OTLP receiver: a different case

Prometheus's OTLP receiver offers an **experimental** delta→cumulative path behind a feature flag per current guides. Never assume it is enabled or stable across all versions:

~~~text
--web.enable-otlp-receiver
--enable-feature=otlp-deltatocumulative
~~~

Often easier to operate is emitting **CUMULATIVE from the SDK** when feasible, or placing a tested stateful Collector converter in an appropriate topology. When using the experimental flag, test restarts, HA, and your exact version.

### 6.8. What does cumulative→delta conversion do?

If another backend only accepts delta, `cumulativetodelta` converts cumulative counters/histograms from previous values. It carries similar state, initial-value policies, and reorder/restart caveats.

Do not feed that delta output straight into `prometheus_remote_write` expecting valid classic `_bucket/_count` counters unless a proper delta→cumulative step follows—and avoid pointless round-trip conversions.

### 6.9. Resets vs missed intervals

Two cases:

~~~text
Case A: application restarts and new cumulative count begins at 0
Case B: Collector misses an OTLP interval while application continues
~~~

Case A requires reset detection; Case B is a gap and must not restart accumulation from 0. OTel **`StartTimeUnixNano`** encodes continuity, yet Collector/receiver implementations must respect temporal aggregation rules. Test restarts, missing intervals, and late points before enabling SLO alerts.

### 6.10. Out-of-order arrivals and multiple Collector replicas

Multiple Collector replicas pushing the same stream to Prometheus can deliver timestamps out of order. Prometheus docs describe **`storage.tsdb.out_of_order_time_window`** to accept some out-of-order samples during OTLP ingestion, though it is a **resource-intensive decision with data implications**, not a quick fix to crank up indefinitely.

Permitting out-of-order samples **does not recover** points dropped by an exporter for invalid temporality and does not solve HA deduplication in general.

## 7. Component-by-component support matrix

### 7.1. There is no single “supports histogram = yes” switch

| Component / data path | OTel explicit histogram | OTel ExponentialHistogram | Key condition |
|---|---|---|---|
| **OTel SDK** | Yes if instrument/reader/aggregator supports | Yes if SDK view/aggregator supports | Check default aggregation/temporality per SDK language |
| **Collector OTLP receiver** | Accepts OTLP point type | Accepts OTLP point type | Receiver acceptance does not guarantee exporter forwards |
| **Collector processors** | Can batch/filter/transform/convert temporality | Same | Wrong type, filters, or state resets can drop/alter |
| **Collector prometheus exporter** | Exposes classic exposition per translator | Can convert to native histogram | Native requires protobuf scrape and Prometheus support; native exemplars limited |
| **Collector prometheus_remote_write exporter** | Classic or NHCB per option/version | Native samples over RW if receiver supports | **Non-cumulative** OTLP histograms dropped per README; RW1/RW2 compatibility |
| **Collector prometheus receiver** | Scrapes classic → OTLP Histogram | Scrapes native → OTLP ExponentialHistogram | Requires `scrape_native_histograms` + `PrometheusProto`; gauge histograms limited |
| **Prometheus built-in OTLP receiver** | Classic default or NHCB with option | Native histogram | OTLP/HTTP flag; conditional delta handling |
| **Prometheus scrape manager** | Classic or converts to NHCB | Native if scrape protocol/config permits | `/metrics` scrape path differs from built-in OTLP receiver |
| **Prometheus TSDB + PromQL** | Classic float series or NHCB | Native histogram sample | Matching query functions, schema, labels, and version |
| **Prometheus remote_write sender** | Sends classic floats; NHCB per backend | Sends native histograms if supported/configured | Check `send_native_histograms`, RW message version |
| **Remote backend** | Usually classic; NHCB per backend | Per backend/version/schema | Verify ingest, retention, query, remote dedup |
| **Grafana datasource/panel** | Queries classic histogram via PromQL | Queries native histogram via backend | Panel/transform/query editor limitations; inspect raw queries |

This matrix is an **inspection framework, not a substitute for version-specific tables**. A component supporting OTLP Metrics may lack native histogram support in its exporter, keeping scalar metrics intact while dropping histograms.

### 7.2. “Receiving” and “exporting” are distinct roles

The **OTLP Receiver** parses incoming messages into internal metrics, whereas the **Prometheus Exporter** formats samples for HTTP `/metrics`. The **Prometheus Remote Write Exporter** packs protobuf requests and pushes to remote receivers.

Never assume “OTel Collector has a Prometheus receiver” means it also acts as a Prometheus remote-write receiver. Components have **separate IDs, binary inclusion, configs, and versions**.

### 7.3. Prometheus version is necessary but insufficient

A modern Prometheus server supports stable native histograms, yet:

- Native scraping over protobuf might be disabled.
- OTLP HTTP receiver flag might be missing.
- Collector exporter might be dropping deltas.
- Remote-write receiver might not understand NHCB/native.
- Grafana panel might still query old `_bucket` names.
- Query engine might hit mixed float/native samples in one range (PromQL `rate()` drops elements with warnings).
- Histogram schema changes might trigger aggregation warnings.

Test a **sample histogram at every hop**, rather than treating “Prometheus >= v3.x” as an end-to-end guarantee.

### 7.4. Checklist of facts to gather when checking compatibility

~~~text
Source:
  SDK language + version, instrument + aggregation/View
  Histogram type, unit, explicit bounds or scale
  Temporality + StartTimeUnixNano, resource/attributes, exemplars

Collector:
  binary distribution/version + component names/versions
  receivers, processors, exporters, feature gates
  Pipeline ordering, retries, sending queue, batch/dedup

Transport:
  OTLP/gRPC vs OTLP/HTTP; scrape protocol vs RW1/RW2
  TLS/auth, endpoint path, payload format

Prometheus/backend:
  version, flags, OTLP config, scrape config
  native/NHCB ingest, remote-write send/receive support
  retention, query API, TSDB warnings

Query:
  classic _bucket vs native sample
  dashboard query, aggregation, panel version
  data gaps, sample types, units, and result warnings
~~~

Only with these details can you separate **unsupported**, **disabled**, **misconfigured**, **dropped**, **label mismatch**, and **incompatible query**.

## 8. Pipeline A: OTLP/HTTP directly into Prometheus

### 8.1. Built-in OTLP receiver differs from remote-write receiver

Prometheus provides an **OTLP Metrics HTTP** ingest endpoint, disabled by default. When started with:

~~~text
--web.enable-otlp-receiver
~~~

it serves:

~~~text
POST /api/v1/otlp/v1/metrics
~~~

This is **not** Prometheus Remote Write `/api/v1/write` and **not OTLP/gRPC port 4317**. SDKs/Collectors must send OTLP/HTTP protobuf to that exact endpoint unless a gateway translates protocols.

### 8.2. Lab Prometheus configuration

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

otlp:
  translation_strategy: UnderscoreEscapingWithSuffixes
  promote_resource_attributes:
    - service.name
    - service.namespace
    - service.instance.id
    - deployment.environment.name
    - k8s.namespace.name
  convert_histograms_to_nhcb: false

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["localhost:9090"]
~~~

This illustrative YAML targets versions supporting these fields and is not a complete production deployment. Flag **`--web.enable-otlp-receiver`** is passed separately at startup.

- **`convert_histograms_to_nhcb: false`** converts OTLP explicit histograms into **classic histograms** (current default).
- Cumulative ExponentialHistograms become **native histograms** when ingestion/conversion succeeds.
- **`translation_strategy`** governs metric names, units, suffixes, and label key normalization.
- **`promote_resource_attributes`** aids service/namespace grouping while increasing cardinality for volatile IDs.

Flipping to **`convert_histograms_to_nhcb: true`** is a major representation change requiring query migration and backend compatibility verification.

### 8.3. SDK and base endpoint

Lab environment variables example:

~~~bash
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://localhost:9090/api/v1/otlp
export OTEL_METRIC_EXPORT_INTERVAL=15000
export OTEL_SERVICE_NAME=checkout
~~~

Per the Prometheus guide, this metrics endpoint acts as a **base path** to which the exporter appends **`/v1/metrics`** to call:

~~~text
http://localhost:9090/api/v1/otlp/v1/metrics
~~~

Path-joining behavior depends on the exact exporter/SDK, especially between per-signal and generic endpoints. Verify the actual URL in logs; never double-append the signal path or mistakenly use OTLP/gRPC.

### 8.4. Collector receives gRPC, exports OTLP/HTTP

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "0.0.0.0:4317"

processors:
  batch: {}

exporters:
  otlphttp/prometheus:
    endpoint: "http://prometheus-lab:9090/api/v1/otlp"

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlphttp/prometheus]
~~~

The **`otlphttp`** exporter takes the base endpoint, not the remote-write protobuf endpoint. Plaintext HTTP is strictly for network-isolated labs; production requires TLS, authz, and ingress limits.

**The `batch` processor does not convert DELTA to CUMULATIVE**. If the source emits delta, handle it appropriately in the Collector or via the receiver's experimental feature.

### 8.5. Verifying sample type

With **classic** OTLP explicit histograms:

~~~promql
http_server_request_duration_seconds_bucket
~~~

~~~promql
http_server_request_duration_seconds_count
~~~

With **NHCB** or **native exponential histograms**:

~~~promql
http_server_request_duration_seconds
~~~

~~~promql
histogram_count(http_server_request_duration_seconds)
~~~

When a metric migrates classic→native, **`_bucket`** queries return empty while base histogram samples exist. Verify sample types in the Query API/PromQL rather than relying on autocomplete.

### 8.6. Resource attributes and labels

Example OTel Resource:

~~~text
service.name=checkout
service.instance.id=pod-123
k8s.namespace.name=payments
deployment.environment.name=prod
~~~

There is no guarantee **`k8s_namespace_name`** appears on every histogram metric unless the receiver/exporter promotes the attribute. Prometheus uses **`target_info`** for OTel Resource metadata while normalizing identifying service attributes into `job`/`instance` per OTLP receiver policy.

Promoting all resource attributes triggers series churn as Pod/instance IDs rotate. Select only labels needed in PromQL and keep rarely queried attributes on `target_info`.

### 8.7. Conditional delta handling

Prometheus offers an experimental **`otlp-deltatocumulative`** feature for its OTLP receiver:

~~~text
--enable-feature=otlp-deltatocumulative
~~~

Do not assume **`--web.enable-otlp-receiver`** safely converts DELTA Histograms across all versions. When enabling stateful conversion, test restarts, replicas, late points, and resets.

### 8.8. Out-of-order ingestion is a separate problem

~~~yaml
storage:
  tsdb:
    out_of_order_time_window: 30m
~~~

Prometheus docs give 30 minutes as an example when Collector batching/multiple replicas scramble arrival order. This is a **resource-costly configuration** and will not fix wrong temporality, duplicate labels, or dropped data points.

### 8.9. Verify proper payload format

The OTLP/HTTP protobuf endpoint requires valid protobuf payloads, not Prometheus text exposition or arbitrary JSON. A `curl` POST of text returning 400/415 does not mean the receiver lacks histogram support. Use a properly configured SDK/Collector and inspect status, logs, and stored sample types. HTTP 2xx at the Collector does not prove the backend stored samples if an exporter retries or drops.

## 9. Pipeline B: Collector `prometheus` exporter → Prometheus scrape

### 9.1. This is a pull path

~~~mermaid
flowchart LR
  App["OTel SDK"] -->|"OTLP"| R["Collector OTLP receiver"]
  R --> P["Processors"]
  P --> E["Collector prometheus exporter<br>/metrics"]
  E -->|"Prometheus scrape"| PM["Prometheus TSDB"]
  PM --> Q["PromQL / Grafana"]
~~~

The Collector **exposes** `/metrics` while Prometheus actively **scrapes**. Neither Prometheus's built-in OTLP receiver nor remote-write receiver is involved unless separately configured.

### 9.2. Pull-based Collector exporter

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "0.0.0.0:4317"

processors:
  batch: {}

exporters:
  prometheus:
    endpoint: "0.0.0.0:9464"
    enable_open_metrics: true
    send_timestamps: false
    translation_strategy: UnderscoreEscapingWithSuffixes

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus]
~~~

Fields come from the Collector prometheus exporter README; confirm your binary includes the exporter and supports these option names for its version.

- **`enable_open_metrics: true`** enables OpenMetrics exposition and exemplars per docs; it **does not automatically enable native histogram scraping** in Prometheus.
- **`send_timestamps: false`** makes Prometheus apply scrape time when the exporter omits explicit sample timestamps.
- A Collector `prometheus` exporter caches recent metrics for scraping; if the source stops sending, inspect expiration/staleness behavior.
- Verify OTLP DELTA temporality; do not assume every SDK mode converts cleanly into valid cumulative classic histograms.

### 9.3. Prometheus scrape job for classic

~~~yaml
scrape_configs:
  - job_name: otel-collector-prometheus
    scrape_interval: 15s
    metrics_path: /metrics
    static_configs:
      - targets: ["otel-collector-lab:9464"]
~~~

Prometheus ingests classic **`_bucket/_sum/_count`** from valid exposition, queryable under translated names.

### 9.4. When scraping native histograms from the Collector

The Collector `prometheus` exporter supports **OTel ExponentialHistogram → Prometheus native histogram**. For Prometheus to scrape native samples (in versions requiring protobuf):

~~~yaml
scrape_configs:
  - job_name: otel-collector-native
    scrape_interval: 15s
    scrape_native_histograms: true
    scrape_protocols:
      - PrometheusProto
      - OpenMetricsText1.0.0
      - PrometheusText0.0.4
    static_configs:
      - targets: ["otel-collector-lab:9464"]
~~~

Verify **Collector exporter version**, content negotiation, and actual Prometheus scrape protocol. Never trust legacy text exposition to carry full native histograms merely because the metric name exists.

### 9.5. Native exemplars have specific limits

The Collector `prometheus` exporter README currently documents **no exemplar support for native histograms** on that exporter. Thus a pipeline may preserve native count/sum/buckets while losing exemplars/trace links.

Do not mistake missing exemplars for lost histograms. If trace exemplars are mandatory, pick a path supporting exemplars end-to-end and verify it independently.

### 9.6. Multiple Collector replicas can duplicate data

Two Collector replicas receive the same OTel metric and both expose `/metrics`:

~~~text
Collector A /metrics -> Prometheus target instance=A
Collector B /metrics -> Prometheus target instance=B
~~~

If Prometheus scrapes both while both observe the same workload, aggregate queries **double-count**. If requests load-balance across stateful collectors across intervals, streams split/break. Design sticky routing, sharding, or proven deduplication rather than assuming HA receiver replicas handle it.

### 9.7. When to use the pull path?

- Existing Prometheus scrape infrastructure wants OTel metrics exposed as a standard target.
- You want discovery, relabeling, scrape timeouts, and sample limits controlled from Prometheus.
- The Collector exporter supports and converts histograms cleanly.
- You accept that OTLP export cadence and Prometheus scrape cadence **are asynchronous**, meaning the exporter may re-expose the latest snapshot or miss intermediate points.

Avoid this path if you need **every OTLP sample timestamp** preserved without scrape resampling, or push ingest across many dynamic collectors without managing scrape targets.

## 10. Pipeline C: Collector `prometheus_remote_write` exporter

### 10.1. Pushing samples to a remote backend

~~~mermaid
flowchart LR
  App["OTel SDK"] -->|"OTLP"| R["Collector OTLP receiver"]
  R --> Proc["Batch / delta→cumulative if needed"]
  Proc --> PRW["prometheus_remote_write exporter"]
  PRW -->|"Remote Write protobuf HTTP"| Backend["Remote metrics backend"]
  Backend --> Query["PromQL API / Grafana"]
~~~

This exporter sends **Prometheus Remote Write requests** to a backend; it does not expose `/metrics` and is not a TSDB itself. The destination receiver must support the committed protocol version, sample types, labels, ingestion limits, and retention.

### 10.2. Basic Collector configuration

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "0.0.0.0:4317"

processors:
  batch: {}

exporters:
  prometheus_remote_write:
    http:
      endpoint: "https://metrics-backend.example.net/api/v1/write"
    translation_strategy: UnderscoreEscapingWithSuffixes
    convert_explicit_histograms_to_nhcb: false

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus_remote_write]
~~~

Address and path are illustrative; real endpoints depend on your backend (e.g., Cortex/Mimir). Configure HTTPS/auth/TLS/tenant headers per policy. Your Collector binary and component version must support **`prometheus_remote_write`** (underscored per current docs; older aliases may be deprecated).

### 10.3. DELTA data drop threshold

Collector `prometheus_remote_write` exporter README warns that **non-cumulative monotonic, histogram, and summary OTLP metrics are dropped**.

~~~text
SDK sends DELTA Histogram
  -> OTLP Receiver: success
  -> Batch: success
  -> PRW exporter: drops non-cumulative
  -> Receiver backend: no histogram series
~~~

Switch the source to CUMULATIVE or add a stateful **`delta_to_cumulative`** processor with sticky routing:

~~~yaml
processors:
  delta_to_cumulative:
    max_stale: 5m
  batch: {}

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [delta_to_cumulative, batch]
      exporters: [prometheus_remote_write]
~~~

This is an **extension snippet** to merge into section 10.2's config, not a standalone config. The processor remains alpha per docs; test Collector restarts, multiple replicas, and missing intervals.

### 10.4. Explicit histogram: classic or NHCB?

The exporter provides options:

~~~yaml
exporters:
  prometheus_remote_write:
    http:
      endpoint: "https://metrics-backend.example.net/api/v1/write"
    convert_explicit_histograms_to_nhcb: true
    keep_classic_histograms: false
~~~

When enabled, OTel explicit-bucket Histograms export as **NHCB** instead of classic `_bucket/_sum/_count`. If the backend only understands classic, keep **`false`**. **`keep_classic_histograms: true`** emits both classic and NHCB during migration, though you must avoid double-counting and verify backend acceptance of both.

If an OTLP histogram **lacks Sum**, exporter docs state certain NHCB conversions do not run; check dropped/failed data points instead of assuming count survived.

### 10.5. ExponentialHistogram → native over Remote Write

OpenTelemetry `ExponentialHistogram` can translate into Prometheus native histograms. Reaching the backend requires:

1. OTel exporter receives valid **cumulative** ExponentialHistogram.
2. Translator supports **scale/zeroCount/signed buckets**; out-of-range scales may downscale/drop.
3. Selected Remote Write protobuf message supports carrying native histograms.
4. Backend receiver enables native histogram schema/features.
5. Query frontend/storage preserves native samples and PromQL functions accurately.
6. Labels/units/timestamps do not collide.

With **Remote Write 1.0**, native histogram fields are extensions requiring backend support; with **Remote Write 2.0**, carrying histograms and metadata is part of the newer format, yet compatibility between collector exporter and receiver requires dedicated testing.

### 10.6. Do not guess Remote Write 1.0/2.0 support

Collector exporter README currently states default protobuf message is **`prometheus.WriteRequest`** (RW1). Option **`io.prometheus.write.v2.Request`** for RW2 still carries feature-gate/implementation maturity constraints and cannot be turned on unconditionally in every binary.

Never pick RW2 solely because its spec includes native histograms. If the receiver only accepts RW1 or the exporter's RW2 support is incomplete, switching message types causes rejections and data loss beyond queue/retry limits.

### 10.7. Do not copy Prometheus server flags by mistake

**Prometheus server** `remote_write` config has options like **`send_native_histograms`** depending on version. **Collector `prometheus_remote_write` exporter** is a separate component using **`convert_explicit_histograms_to_nhcb`**, **`keep_classic_histograms`**, queues, and `protobuf_message`.

Never put **`send_native_histograms`** into the Collector exporter expecting it to work unless your exact component schema defines it.

### 10.8. Queues/retries do not create a full backup

The Collector exporter provides queues, retries, and optional WAL, yet without persistence configured or if outages exceed limits, samples drop. HTTP 2xx from the backend confirms receipt per protocol contract, not a full backup of every interval.

A **histogram dropped due to temporality** will never be recovered by raising consumers, queue size, or retry backoff. Fix the semantic converter or input temporality.

### 10.9. Verifying backend ingestion of native/NHCB

A strong acceptance test:

~~~text
Input CUMULATIVE explicit histogram
  expect classic OR NHCB per chosen export option
Input CUMULATIVE exponential histogram
  expect native histogram sample
Input DELTA explicit histogram
  expect explicit conversion or documented drop
Input with exemplar
  expect documented exemplar path, not assumed
Input with unknown schema/scale
  expect documented error/reject/downscale behavior
~~~

Query the backend by **actual metric name, labels, timestamps** and compare Count/Sum/buckets. Never infer durable native histogram storage solely from Collector ingestion counters.

## 11. Pipeline D: Collector `prometheus` receiver → OTLP exporter

### 11.1. The reverse direction of OTLP push pipelines

~~~mermaid
flowchart LR
  M["Application /metrics"] -->|"Prometheus scrape"| R["Collector prometheus receiver"]
  R -->|"Internal OTel metrics"| E["OTLP exporter"]
  E -->|"OTLP HTTP/gRPC"| B["OTLP backend"]
~~~

The Collector `prometheus` receiver **scrapes Prometheus exposition** and builds OTLP data points. It is not a Prometheus remote-write receiver and does not run alert rules, recording rules, or `remote_read` like a full Prometheus server.

### 11.2. Collector receiver scraping classic and native

Lab example targeting an OTLP/HTTP backend:

~~~yaml
receivers:
  prometheus:
    config:
      global:
        scrape_interval: 15s
        scrape_native_histograms: true
        scrape_protocols:
          - PrometheusProto
          - OpenMetricsText1.0.0
          - PrometheusText0.0.4
      scrape_configs:
        - job_name: application
          static_configs:
            - targets: ["app-lab:9091"]

processors:
  batch: {}

exporters:
  otlphttp/backend:
    endpoint: "https://otlp-backend.example.net"

service:
  pipelines:
    metrics:
      receivers: [prometheus]
      processors: [batch]
      exporters: [otlphttp/backend]
~~~

This assumes the Collector distribution includes the **`prometheus` receiver**, `otlphttp` exporter, and a backend supporting OTLP/HTTP. Targets and TLS credentials are illustrative. Native scraping requires the right protobuf path/flags for your version.

### 11.3. Classic→OTLP explicit histogram: must subtract buckets

Classic sample family:

~~~text
le="0.1" 2
le="0.5" 5
le="1.0" 9
le="+Inf" 10
_sum=3.40
_count=10
~~~

Receiver converts to OTLP Histogram:

~~~text
ExplicitBounds = [0.1,0.5,1.0]
BucketCounts = [2,3,4,1]
Count=10
Sum=3.40
~~~

That is, **subtract consecutive cumulative buckets** to recover per-bucket counts. Never copy `[2,5,9,10]` directly into OTLP `bucketCounts`, which inflates total Count to 26 and corrupts data.

### 11.4. Native→OTLP ExponentialHistogram: conditional

Current Collector `prometheus` receiver README describes native integer **counter** histograms converting to **OTLP ExponentialHistogram** when native scraping is enabled with a supported protobuf protocol. **Native gauge histograms** have limitations and may be dropped; when a source exposes both classic+native, the receiver applies a native-preference policy.

Options like **`always_scrape_classic_histograms`** alter the data path; run version-specific tests. Never claim every native sample flavor converts cleanly back to OTLP.

### 11.5. Not a full Prometheus server replacement

The Collector `prometheus` receiver supports scrape/discovery/relabeling, yet README notes advanced Prometheus configs like **`alerting`, `remote_read`, `remote_write`, `rule_files`** are not run as a full Prometheus server.

Furthermore, running multiple Collector replicas with identical scrape configs **scrapes targets multiple times** unless target allocation/sharding is configured. Pushing all outputs to the same OTLP backend with colliding target identities double-counts. Prove target partitioning or backend HA dedup.

### 11.6. Checking reverse translation hops

In order:

1. Source `/metrics` serves valid classic buckets/sum/count or native protobuf.
2. Collector `prometheus` receiver actually scrapes the target (not just process running).
3. Receiver emits expected **OTLP Histogram** or **ExponentialHistogram**.
4. Output delta/cumulative temporality makes semantic sense.
5. OTLP exporter and backend accept the point type.
6. Backend queries return accurate Count/Sum and histogram distributions.
7. Zero duplicates from Collector replicas or counter resets.

**Collector `prometheus` receiver having native support** does not prove the downstream OTLP backend accepts ExponentialHistograms; test both ends.

## 12. PromQL queries, SLOs, and classic/native migration

### 12.1. One histogram, two expression styles

**Classic float histogram:**

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

**Native histogram (including NHCB):**

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_server_request_duration_seconds[5m])
  )
)
~~~

Key difference: classic requires **`le`**, native has no **`le`**. Both are only valid when actual metric names/labels match and the stream is a cumulative **counter histogram** with enough samples in the 5-minute window.

### 12.2. Requests per second

Classic:

~~~promql
sum by (service) (
  rate(http_server_request_duration_seconds_count[5m])
)
~~~

Native:

~~~promql
sum by (service) (
  histogram_count(
    rate(http_server_request_duration_seconds[5m])
  )
)
~~~

These measure histogram **observations/s**; they equal requests/s only when every request records exactly one observation. Do not treat duration histograms as covering all requests if sampling or filtering captures only a subset.

### 12.3. Mean duration

Classic:

~~~promql
sum by (service) (
  rate(http_server_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_server_request_duration_seconds_count[5m])
)
~~~

Native:

~~~promql
sum by (service) (
  histogram_sum(
    rate(http_server_request_duration_seconds[5m])
  )
)
/
sum by (service) (
  histogram_count(
    rate(http_server_request_duration_seconds[5m])
  )
)
~~~

Unit is seconds/observation if the source unit is seconds. A mis-translated `ms` or `s` OTLP unit skews charts 1,000× even while all requests return HTTP 2xx.

### 12.4. Fraction of requests ≤ 0.5s

Assume a classic bucket **`le="0.5"`**:

~~~promql
sum by (service) (
  rate(http_server_request_duration_seconds_bucket{le="0.5"}[5m])
)
/
sum by (service) (
  rate(http_server_request_duration_seconds_count[5m])
)
~~~

This gives the fraction of observations with duration **≤ 0.5s** for the selected data and labels. If bucket 0.5 does not exist, an empty query does not mean all requests breached the SLO.

With native histograms, use:

~~~promql
histogram_fraction(
  -Inf, 0.5,
  sum by (service) (
    rate(http_server_request_duration_seconds[5m])
  )
)
~~~

Depending on bucket boundaries and schema, native fractions are **estimates** when the threshold does not fall on a boundary; do not expect precision to many decimal places.

### 12.5. Do not average p95s across two services

Suppose:

~~~text
Service A: 1000 requests, p95=0.2s
Service B:   10 requests, p95=2.0s
Mean p95: 1.1s
~~~

**1.1s is not the p95 of the combined 1,010 requests.** Histogram quantiles are not linearly additive. Aggregate bucket distributions/histogram samples **before** calling `histogram_quantile`, keeping proper service/region/tenant grouping.

For a service-wide SLO, sum histograms (after `rate`) across instances of the service, never average per-instance p95 floats.

### 12.6. Mixed float/native in the same range

During migration, you may encounter:

~~~text
12:00 metric abc is a float series
12:05 metric abc becomes a native histogram sample
12:10 query rate(abc[15m])
~~~

PromQL `rate()` over a range vector containing **both float and histogram samples** in one element may **drop that element** and emit a warn-level annotation. Thus an empty panel right after conversion does not always mean total data loss; inspect query annotations and separate migration phases.

Never reuse the exact same base metric name for a different sample type without a dashboard/rule transition strategy and annotation monitoring.

### 12.7. Aggregation rules for native histograms

Summing native histograms requires compatible bucket schemas. Standard exponential native histograms downscale to a shared schema when valid, yet custom-bucket NHCB histograms with differing boundaries may be incompatible. Incompatible merges drop samples/raise annotations or trade off resolution.

Never record a p95 number lacking error dialogs and assume all input histograms merged cleanly. Always inspect query warnings/annotations.

### 12.8. Recording rules for both representations

**Classic recording rule:**

~~~yaml
groups:
  - name: latency-classic
    rules:
      - record: service:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (service, le) (
            rate(http_server_request_duration_seconds_bucket[5m])
          )
~~~

**Native recording rule:**

~~~yaml
groups:
  - name: latency-native
    rules:
      - record: service:http_request_duration_seconds:rate5m
        expr: |
          sum by (service) (
            rate(http_server_request_duration_seconds[5m])
          )
~~~

Never create **two rules outputting the same recording metric name** for classic bucket floats and native histogram samples if labels could collide. Choose distinct names/types and verify your Prometheus rule evaluator version supports histogram outputs.

### 12.9. Grafana and backend type support

Grafana's Prometheus datasource queries Prometheus native histograms on supported versions, depending on backend, query editor, panel type, and transformations. Do not equate:

- **Grafana query returns a vector of histogram samples**;
- **Panel renders a p95 float from `histogram_quantile`**;
- **Heatmap supports histogram data representation**;
- **Exemplar trace link displays**.

Basic panels cannot render raw histogram samples directly; typically use PromQL **`histogram_quantile`**, **`histogram_count`**, or **`histogram_sum`** to emit meaningful float series.

### 12.10. Classic → NHCB/native migration plan

A workflow that avoids blind spots in alerting:

1. Inventory sources: OTLP explicit/exponential, temporality, unit, labels, boundaries.
2. Inventory consumers: Grafana dashboards, alerts, recording rules, downsampling/backfill, remote backends.
3. Verify native ingest/query in a test environment.
4. Pick migration mode: time-bounded dual representation or clean scheduled cutover.
5. Run classic and native queries to **compare Count/Sum/quantiles over identical population/time**.
6. Avoid summing classic and native together in any aggregate.
7. Watch for mixed float/native annotations and OOO/rejections.
8. Update dashboards/recording rules/alerts with verification.
9. Record migration start/end timestamps and historical retention.
10. Prepare config + query rollback; never promise lossless reverse conversion of already-stored data.

### 12.11. Compare Count/Sum before quantiles

Percentiles may vary slightly due to bucket interpolation, yet **Count/Sum rates** should align (within acceptable delay/temporal alignment) between classic and native pipelines on the same input.

If Count rate differs by 40% across paths, stop comparing p95: investigate drops/duplicates, temporality, label grouping, and sample timestamps. If Count/Sum match while p95 differs, inspect bucket schemas and quantile interpolation.

### 12.12. Quick-reference query comparison table

| Goal | Classic | Native/NHCB |
|---|---|---|
| Data exists | `base_bucket` | `base` |
| Count | `base_count` | `histogram_count(base)` |
| Sum | `base_sum` | `histogram_sum(base)` |
| Observation rate | `rate(base_count[5m])` | `histogram_count(rate(base[5m]))` |
| Mean | `rate(base_sum)/rate(base_count)` | `histogram_sum(rate(base))/histogram_count(rate(base))` |
| p95 | `histogram_quantile(.95, sum by(le,...)(rate(base_bucket[5m])))` | `histogram_quantile(.95, sum by(...)(rate(base[5m])))` |
| Fraction ≤ threshold | `bucket le=threshold / count` | `histogram_fraction(lower, upper, rate(base))` |
| Bucket count | Series count per `le` | Embedded inside histogram sample |
| Query warning to check | Non-monotonic bucket correction | Mixed type/incompatible histogram aggregation |

**`base`** is a placeholder for the actual metric name after OTel→Prometheus translation, not a literal metric name. Never paste this table into PromQL without substituting the real name.

## 13. Runbook: histogram missing, wrong type, or wrong values

### 13.1. Symptom matrix

| Symptom | Common cause | Evidence |
|---|---|---|
| OTLP receiver accepts, backend has nothing | Exporter drops DELTA or unsupported histogram type | Temporality, exporter logs, sent/failed |
| ExponentialHistogram missing after scrape | Native protobuf scrape disabled | `scrape_native_histograms`, `scrape_protocols` |
| Classic `_bucket` empty after enabling NHCB | Representation switched to native | Query base metric/`histogram_count` |
| Native base metric empty while classic exists | Converter emitting classic | Exposition and ingress settings |
| Backend `_count` lower than source | Drop/late/rejection/filter or duplicate identity | Count/Sum by T/labels |
| p95 off by 1,000× | `ms ↔ s`, unit/bounds mismatch | OTLP unit and metric suffix |
| p95 differs despite identical Count/Sum | Bucket layout/interpolation differs | Explicit bounds, native scale, NHCB |
| `rate()` empty during cutover | Float/native mixed range | Query annotations and migration timeline |
| Rate spikes abnormally after restart | Reset or delta→cumulative state lost | `StartTimeUnixNano` and processor state |
| Backend rejects samples | RW protobuf/schema, OOO, auth/quota | HTTP status, receiver logs |
| Exemplars missing, histogram intact | Exemplars unsupported at a hop | Exporter docs and exemplar API |
| Grafana shows No data, PromQL has data | Wrong panel query/type/transform | Grafana Query Inspector |
| Only one service missing | Label/OTel Resource collision or filter | Data post-translator |
| HTTP 2xx yet histogram empty | Receiver succeeded, downstream dropped | End-to-end Count/Sum audit |

### 13.2. Step 1 — capture one reference data point

Record:

~~~text
OTel metric name + unit:
Histogram type: explicit / exponential
Temporality: DELTA / CUMULATIVE
ExplicitBounds or Scale/ZeroCount/Offsets:
BucketCounts:
Count:
Sum present? value:
StartTimeUnixNano / TimeUnixNano:
Resource + data-point attributes:
Exemplars:
Sample timestamp T:
Expected final backend/datasource:
~~~

Use a **small, clear data point with known counts and bounds**—never debug by turning on detailed logs for millions of production datapoints.

### 13.3. Step 2 — inspect actual SDK output

OTel SDK Views/Aggregators/Readers may pick explicit or exponential histograms, aggregation temporality, and boundaries differing by language SDK. Verify SDK version, exporter protocol, and metric temporality preference if supported.

Never guess data layout from the Histogram instrument name alone. In labs, use the Collector **`debug` exporter**:

~~~yaml
exporters:
  debug:
    verbosity: detailed
~~~

Enable via `service.pipelines.metrics` only in authorized environments, since logs may expose sensitive attributes/identifiers and generate high volume.

### 13.4. Step 3 — verify transport path

~~~text
OTLP/gRPC: Collector receiver typically uses 4317 when configured
OTLP/HTTP: Collector receiver typically uses 4318/v1/metrics
Prometheus OTLP/HTTP receiver: /api/v1/otlp/v1/metrics
Prometheus pull: GET /metrics
Prometheus Remote Write: backend-specific write URL
~~~

Ports are common defaults, not mandatory. HTTP 404/405/415 or gRPC `Unimplemented` points to wrong endpoint/protocol/Content-Type, unrelated to histogram bucket semantics.

### 13.5. Step 4 — verify pipeline components are actually active

A processor declared under `processors` yet **absent from `service.pipelines.metrics.processors`** will not run. Verify exact component IDs per distribution (especially **`delta_to_cumulative`**) and pipeline order.

~~~yaml
service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [delta_to_cumulative, batch]
      exporters: [prometheus_remote_write]
~~~

This is an illustrative pipeline snippet, not a complete standalone config. The converter must precede the exporter so histograms are cumulative when required by the destination.

### 13.6. Step 5 — check error counters in the Collector

Collector internal telemetry typically tracks **receiver accepted/refused metric points**, **exporter sent/failed metric points**, queue size/capacity, and processor dropped points. Exact names/labels vary by version and internal telemetry config; inspect `/metrics` of your actual Collector binary before writing alert expressions.

Rising receiver accepted does not prove histograms reached the exporter. Cross-check logs/metrics downstream of converters, exporters, and backends; use a debug branch only in a lab to inspect intermediate point types.

### 13.7. Step 6 — check `/metrics` if using the `prometheus` exporter

~~~bash
curl -fsS http://otel-collector-lab:9464/metrics
~~~

If classic, look for **`_bucket`, `_sum`, `_count`**, and `le=+Inf`. For native over protobuf, text curl output does not show full native representations: inspect negotiated scrape protocol, Prometheus query sample types, and Collector exporter version.

### 13.8. Step 7 — check Prometheus's exact ingress path

- **Built-in OTLP:** receiver flag, request path, `translation_strategy`, `convert_histograms_to_nhcb`.
- **Prometheus scrape:** Targets up, sample count, `scrape_native_histograms`, `scrape_protocols`.
- **Remote Write:** sender/receiver message versions, retries/rejections, native/NHCB support.
- **Collector Prometheus receiver:** native counter hist support, gauge histogram caveats, scrape protocol.

Similarly named options **live at different layers and are not interchangeable**—e.g., OTLP `convert_histograms_to_nhcb` vs scrape `convert_classic_histograms_to_nhcb`.

### 13.9. Step 8 — verify metric name, labels, unit, and timestamp

~~~text
Original OTLP name/unit:
Actual Prometheus metric name:
Original resource/data-point attributes:
Prometheus output labels/job/instance:
Histogram sample type:
First/last sample timestamps:
Frontend tenant/datasource:
~~~

An ingested OTLP histogram may lack a **`service`** label if the source only emitted `service.name`, which mapped to `job`/`target_info`. A query with a mismatched selector returns empty—not lost histograms. Never strip all labels and accidentally sum across tenants.

### 13.10. Step 9 — verify Count/Sum/Buckets math

For sample:

~~~text
ExplicitBounds: 0.1, 0.5, 1.0
OTLP BucketCounts: 2,3,4,1
OTLP Count: 10
OTLP Sum: 3.40
~~~

Expected classic:

~~~text
le=0.1 -> 2
le=0.5 -> 5
le=1.0 -> 9
le=+Inf -> 10
_count -> 10
_sum -> 3.40
~~~

NHCB/native requires **Count=10, Sum=3.40** and the matching distribution. Never copy cumulative `[2,5,9,10]` into OTLP `BucketCounts` (wrong sum 26).

### 13.11. Step 10 — inspect PromQL annotations and Grafana

When switching classic→native, check whether:

- Old dashboards still query **`_bucket`**.
- Range vectors mix float/native causing `rate()` to drop elements.
- Differing NHCB bucket schemas trigger aggregation warnings.
- Queries filter on wrong labels/units/tenants.
- Dual classic + NHCB is causing double-counting.
- Grafana panel cannot render raw histogram samples directly, whereas `histogram_quantile` floats render fine.

Never wipe TSDB to “fix No data” without first proving the fault actually lies in storage ingestion.

### 13.12. Step 11 — document conclusion and rollback

~~~text
Incident:
  Source SDK/temporality:
  OTLP payload type + sample values:
  Collector receiver/processor/exporter behavior:
  Prometheus ingress format/config:
  Remote backend type/schema support:
  Count/Sum/bucket comparison:
  Query expression, annotations:
  Grafana datasource and panel:
  Data gap or loss scope:
  Root cause:
  Change + regression test + rollback:
~~~

Well-evidenced conclusion: **“Source explicit Histogram still holds Count=10, Sum=3.40; pipeline converted to NHCB while dashboard queries `_bucket`, returning empty.”** Unsupported conclusion: **“Collector got HTTP 200 so Grafana must be broken.”**

## 14. Performance, cardinality, and security of histogram paths

### 14.1. Classic series count does not equal native bucket count

With a classic histogram having **B=15 explicit bounds** and **L=10,000 labelsets**:

~~~text
Classic float series ≈ (15+3) × 10,000 = 180,000 series
~~~

In native/NHCB, active time-series identities drop closer to **10,000**, yet each native sample encodes histogram buckets, Count/Sum, schema, and auxiliary fields. Never claim storage/CPU drops by **exactly 18×**: measure actual chunks/bytes, head memory, WAL, remote payloads, and query latency.

### 14.2. Cross-product of labels and bucket counts

Assume:

~~~text
100 instances
10 routes
4 HTTP methods
5 status classes
= 100 × 10 × 4 × 5 = 20,000 labelsets
~~~

With 12 explicit bounds and classic series:

~~~text
20,000 × (12+3) = 300,000 float series
~~~

This is a **hypothetical upper bound**, not real usage if not all combinations occur. Adding raw URL paths/user IDs/session IDs explodes cardinality much further. Use normalized route templates, never high-cardinality attributes as time-series labels.

### 14.3. Exp histogram scale is a trade-off

Higher OTel `ExponentialHistogram` scales boost precision at the cost of more buckets and larger native sample bytes. Prometheus converters may downscale scales >8. Unsupported overly coarse scales or negative/zero values risk drops or precision loss.

Never pick scale purely for a smooth-looking p95 curve: balance **SLO error tolerance**, latency span, bucket memory, max bucket count, receiver compatibility, and aggregation behavior.

### 14.4. Explicit bucket boundaries must align with SLOs

If your SLO is **95% of requests ≤ 300ms**, include a boundary at **0.3 seconds** in the explicit histogram (when unit is seconds) so you can compute the fraction directly from that bucket with minimal interpolation error.

If you only define bounds at 0.1 and 1.0, estimating the fraction at 0.3 incurs large error; switching classic→NHCB cannot restore precision already lost to overly coarse buckets.

### 14.5. Do not treat histograms as raw events

A histogram is a **population aggregate** and does not store individual request observations. It is not a trace store or event log; exemplars attach trace context to only selected observations, not all requests.

Never expect Count/Sum/buckets to reconstruct exact single latencies or p99.99 inside sparse buckets.

### 14.6. Impact of labels from OTel Resource

Options include:

- Prometheus built-in receiver **`promote_resource_attributes`**.
- Collector `prometheus` exporter **`resource_constant_labels`** or transform processor.
- Collector `prometheus_remote_write` exporter **`resource_constant_labels`** or `target_info`.
- Query-time joins against **`target_info`** for less frequent resource metadata.

Promoting `k8s.pod.uid`, `service.instance.id`, container IDs, or cloud instance IDs without a budget spikes series churn on deploys. Reducing series via classic→native does not eliminate cardinality risks.

### 14.7. Pipeline bottlenecks differ by path

| Path | Common bottleneck | How to observe |
|---|---|---|
| OTLP SDK → Collector | Export interval, payload/batch size, receiver throughput | Accepted/refused metric points, queue |
| Collector processors | Stateful conversion, memory, CPU | Dropped points, stream count, logs |
| Collector prometheus exporter | `/metrics` payload, scrape cadence | Target `up`, scrape duration, samples scraped |
| Collector prometheus_remote_write | Queue/backlog/retries, receiver rejections | Failed, pending, lag, HTTP status |
| Prometheus built-in OTLP receiver | Ingest CPU/TSDB/OOO, translated labels | Ingestion logs, TSDB series, queries |
| Remote backend | Native schema compatibility, per-tenant quota | Receiver errors, ingestion SLO |
| Grafana | Query/step/cardinality/panel transforms | Query Inspector, backend latency |

Never raise **`scrape_timeout`** to fix an exporter dropping DELTA Histograms, and never enlarge **`remote_write_queue`** to fix mis-translated resource labels.

### 14.8. Security of OTLP write endpoints

Both the built-in OTLP receiver and Collector OTLP receiver are **data write endpoints**. Left open publicly without controls, external callers can inject massive cardinality or sensitive label names. Enforce TLS, auth, network allowlists, tenant isolation, and policy limits.

Exemplar trace IDs/span IDs can also be sensitive across tracing systems; avoid long-term detailed payload logging. Never embed tokens/passwords in lessons or sample YAML.

### 14.9. Measure budgets instead of guessing

A practical daily telemetry budget sheet:

~~~text
SDK Histogram points/second:
Average explicit bounds or populated exponential buckets:
OTLP source dimensions and cardinality:
Collector processor drops/queue/restarts:
Scrape sample counts, scrape protocol:
Prometheus native vs classic time series count:
WAL/TSDB bytes per day:
Remote backend ingest accepted/rejected:
PromQL histogram_quantile query duration:
Grafana panel response latency:
Latest successful end-to-end Count/Sum audit:
~~~

The gap between **metrics accepted**, **histogram samples stored**, and **accurately queryable distributions** is why per-hop checks are essential whenever changing architecture.

## 15. Lab: reconciling histograms from source to PromQL

### 15.1. Scope and test data

Run labs only in authorized environments or as paper exercises; never edit production configs. Hypothetical input:

~~~text
Name: http.server.request.duration
Unit: s
Temporality: CUMULATIVE
ExplicitBounds: [0.1, 0.5, 1.0]
BucketCounts: [2,3,4,1]
Count: 10
Sum: 3.40
~~~

Expected classic:

~~~text
le=0.1 -> 2
le=0.5 -> 5
le=1.0 -> 9
le=+Inf -> 10
_count -> 10
_sum -> 3.40
~~~

Expected NHCB: native sample Count=10, Sum=3.40, and custom boundaries `[0.1,0.5,1.0]`.

### 15.2. Exercise A — convert classic to explicit OTLP

Given classic buckets `[2,5,9,10]`, OTLP `bucketCounts` are:

~~~text
[2, 5-2, 9-5, 10-9] = [2,3,4,1]
~~~

**Answer:** `[2,3,4,1]`; never copy cumulative counts verbatim, which would yield sum 26 instead of 10.

### 15.3. Exercise B — corrupted classic buckets

~~~text
le=0.1 -> 2
le=0.5 -> 5
le=1.0 -> 4
le=+Inf -> 10
~~~

**Answer:** Invalid because cumulative `le` buckets cannot decrease (`5→4`). Inspect translator, labelset aggregation, and timestamps before calling `histogram_quantile`.

### 15.4. Exercise C — Count and `+Inf` mismatch

~~~text
le=+Inf -> 9
_count -> 10
~~~

**Answer:** Inconsistent histogram at the same labelset/timestamp; inspect missing buckets/data points/merge logic rather than trusting percentiles.

### 15.5. Exercise D — switching OTLP `convert_histograms_to_nhcb`

~~~yaml
otlp:
  convert_histograms_to_nhcb: true
~~~

**Answer:** Explicit Histograms convert to NHCB if supported by Prometheus version; classic Grafana `_bucket` queries will return empty going forward. ExponentialHistogram follows its own native path and is not turned into classic by this flag.

### 15.6. Exercise E — confusing OTLP/gRPC with remote write

An SDK sends OTLP/gRPC to Prometheus `/api/v1/write`. **Answer:** Wrong protocol/endpoint. Prometheus's built-in OTLP receiver uses HTTP `/api/v1/otlp/v1/metrics` when enabled; OTLP/gRPC requires a Collector/gRPC server or gateway.

### 15.7. Exercise F — Delta Histogram dropped by Collector PRW exporter

~~~text
T1 DELTA Count 10
T2 DELTA Count 8
T3 DELTA Count 7
~~~

**Answer:** Non-cumulative Histograms may be dropped by the `prometheus_remote_write` exporter. Valid cumulative counts for the contiguous sequence are 10, 18, 25. Add `delta_to_cumulative` or change source temporality, and test restarts/multi-replicas.

### 15.8. Exercise G — native ExponentialHistogram scale

~~~text
Scale=3
Base=2^(2^(-3))=2^(1/8)≈1.0905
~~~

**Answer:** Maps to Prometheus standard native schema 3. Scale>8 may downscale; scale<-4 may be dropped by converters. Merged data cannot be accurately upscaled back.

### 15.9. Exercise H — calculating p95 from classic and native

Classic:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

Native:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_server_request_duration_seconds[5m])
  )
)
~~~

**Answer:** Classic must retain `le`; native omits it. Both require cumulative histogram data with `rate` before `sum`.

### 15.10. Exercise I — requests per second from native

~~~promql
sum by (service) (
  histogram_count(
    rate(http_server_request_duration_seconds[5m])
  )
)
~~~

**Answer:** Observation rate equals requests/s when every request creates one observation. This does not use a classic `_count` series.

### 15.11. Exercise J — double-counting dual representations

~~~text
Classic Count rate = 100 req/s
NHCB histogram_count(rate(...)) = 100 req/s
~~~

**Answer:** Do not add both streams to 200 req/s; they are two representations of the same requests used for migration parity checks.

### 15.12. Exercise K — Grafana No data after NHCB

Pre-cutover dashboards used **`rate(base_bucket[5m])`**; post-cutover only native samples exist. **Answer:** verify base native metric, `histogram_count(rate(base[5m]))`, `histogram_quantile`, and query warnings before assuming TSDB dropped samples.

### 15.13. Exercise L — native scrape not yet enabled

Collector prometheus exporter serves native histogram protobuf, yet Prometheus scrape lacks **`scrape_native_histograms: true`**. **Answer:** Native samples may not be scraped; enable the option and negotiate `PrometheusProto` per version, without confusing this with the OTLP HTTP receiver flag.

### 15.14. Exercise M — missing exemplars

Native Count/Sum are accurate, yet Grafana displays no trace exemplars. **Answer:** Collector prometheus exporter has limited native exemplar support; inspect the exemplar path separately before claiming histograms were lost.

### 15.15. Exercise N — computing cardinality

~~~text
B=12 explicit boundaries
L=20,000 labelsets
Classic = (12+3) × 20,000 = 300,000 float series
~~~

**Answer:** 300,000 series under the ideal model; do not claim byte/native storage cost drops by an exact factor of 15.

### 15.16. Exercise O — fraction below threshold

~~~text
Bucket rate le=0.5: 92 req/s
Count rate: 100 req/s
Fraction = 92/100 = 92%
~~~

**Answer:** 92% within the same window/population. For native, use `histogram_fraction(-Inf,0.5,rate(native))`, noting interpolation if the threshold falls between boundaries.

### 15.17. Exercise P — Count/Sum match yet p95 differs

Two paths both show Count=1000, Sum=250 seconds, while path A uses explicit boundaries `0.1,0.2,0.3,0.5,1.0` and path B uses exponential scale 3.

**Answer:** Estimated quantiles can differ due to bucket layouts and interpolation; check error against tolerance rather than immediately assuming lost observations.

### 15.18. Exercise Q — reverse Prometheus receiver

Classic buckets `[2,5,9,10]` need conversion to an OTLP Histogram. **Answer:** `explicitBounds [0.1,0.5,1.0]`, `bucketCounts [2,3,4,1]`. Native counter histograms convert to OTLP ExponentialHistograms if the receiver/protobuf path supports them.

### 15.19. Exercise R — OTel Histogram missing Sum

A Histogram has Count/BucketCounts without Sum. **Answer:** certain NHCB converters do not support Sum-less conversions and drop them; check logs/component docs and pick an appropriate fallback instead of fabricating Sum from bucket midpoints.

### 15.20. Test report template

~~~text
SDK/type/temporality:
Input Count/Sum/bounds/scale:
Collector receiver/processors/exporter:
Output protocol and representation:
Prometheus/backend version and flags:
Output Count/Sum/buckets:
PromQL expressions/warnings:
Grafana result/exemplars:
PASS / CONDITIONAL / FAIL:
Rollback and follow-up:
~~~

A lab passes only when results prove **histogram type, temporality, conversion, and queries** across hops, not merely a metric name.

## 16. Review questions with answers

### 16.1. Question 1 — distinguishing OTel histogram types
**Q:** How do `Histogram` and `ExponentialHistogram` differ?

**A:** `Histogram` uses `ExplicitBounds` + per-interval `BucketCounts`; `ExponentialHistogram` uses `Scale`/Offsets, Positive/Negative ranges, and `ZeroCount`.

### 16.2. Question 2 — forward mapping
**Q:** OTLP `BucketCounts [2,3,4,1]` with bounds `[0.1,0.5,1.0]` become what classic `le` values?

**A:** `[2,5,9,10]`, because each `le` stores the cumulative count ≤ the upper bound.

### 16.3. Question 3 — reverse mapping
**Q:** Classic `le` values `[4,6,11,15]` convert back to what OTLP counts?

**A:** `[4,2,5,4]`. Drop `+Inf` from `ExplicitBounds`; `Count=15`.

### 16.4. Question 4 — Sum from buckets
**Q:** Can a Histogram having only Count/BucketCounts compute exact Sum?

**A:** No. Bounds do not retain individual observations; midpoint estimates are not true Sums.

### 16.5. Question 5 — delta/cumulative
**Q:** DELTA Counts 5,7,3 over contiguous intervals become what CUMULATIVE sequence?

**A:** 5, 12, 15, assuming no resets or missing intervals. Never write deltas straight as Prometheus cumulative counters.

### 16.6. Question 6 — converter state
**Q:** Is Delta→cumulative stateless across Collector restarts and HA?

**A:** No. It requires per-series state, lifecycle/reset logic, and proper routing; test missing intervals, retries, and replicas.

### 16.7. Question 7 — Collector PRW exporter
**Q:** The OTLP receiver ingested a DELTA Histogram, yet the remote backend has nothing. Which hop is suspect?

**A:** Collector `prometheus_remote_write` exporter may drop non-cumulative Histograms per README; inspect temporality/processors/exporters.

### 16.8. Question 8 — exponential growth factor
**Q:** What is the base for exponential `scale=3`?

**A:** `2^(1/8)≈1.0905`, giving 8 buckets between consecutive powers of 2.

### 16.9. Question 9 — scale out of range
**Q:** Is OTel `scale=10` kept verbatim in Prometheus's standard native schema?

**A:** Not by default. Converters downscale to schema 8; `scale<-4` may be dropped/rejected.

### 16.10. Question 10 — negative observations
**Q:** Can Negative buckets be safely ignored on every ExponentialHistogram?

**A:** No. Histograms tracking signed measurements can contain negatives; ignoring them corrupts Count and distributions.

### 16.11. Question 11 — what does NHCB mean?
**Q:** Does NHCB necessarily use an exponential scale?

**A:** No. NHCB is a native histogram sample using custom boundaries derived from an explicit histogram; quantile error depends on the original boundaries.

### 16.12. Question 12 — classic series count
**Q:** How many classic series do 10 explicit bounds and 1,000 labelsets create ideally?

**A:** `(10+3)×1,000=13,000` float series.

### 16.13. Question 13 — native observation count
**Q:** Do native-only histograms automatically generate a float `_count` metric?

**A:** No. Use `histogram_count(base)` or `histogram_count(rate(base[5m]))` for count/observation rate.

### 16.14. Question 14 — classic p95
**Q:** Why must classic `histogram_quantile` keep the `le` label inside `sum`?

**A:** `le` identifies each bucket boundary; `sum by(service)` dropping `le` does not yield a valid classic histogram for quantile calculation.

### 16.15. Question 15 — native p95
**Q:** Does native `histogram_quantile` need an `le` label?

**A:** No. Native samples embed buckets directly; use `sum by(service)(rate(base[5m]))`.

### 16.16. Question 16 — system-wide p95
**Q:** Is averaging p95s across services equal to the global request p95?

**A:** No. Merge distributions (with proper grouping and no HA duplicates) before computing quantiles.

### 16.17. Question 17 — OTLP receiver disabled
**Q:** Prometheus lacks `--web.enable-otlp-receiver` while the SDK pushes OTLP/HTTP. Does it auto-ingest?

**A:** No. Enable the receiver and push to the proper OTLP/HTTP endpoint with matching protocol, auth, and network rules.

### 16.18. Question 18 — wrong endpoint
**Q:** Is Prometheus remote write URL `/api/v1/write` the same as the OTLP/HTTP receiver?

**A:** No. Built-in OTLP metrics HTTP sits at `/api/v1/otlp/v1/metrics` when enabled.

### 16.19. Question 19 — Collector prometheus exporter
**Q:** Does the Collector `prometheus` exporter push metrics into Prometheus TSDB?

**A:** No. It exposes `/metrics`; Prometheus actively scrapes it on its own scrape interval and protocol.

### 16.20. Question 20 — native scrape format
**Q:** Collector exporter holds native data while Prometheus uses legacy text scraping. Is native storage guaranteed?

**A:** No. Enable `scrape_native_histograms` and protobuf content negotiation matching your version.

### 16.21. Question 21 — native exemplars
**Q:** Native Count/Sum are right yet exemplars are missing. Were histograms lost?

**A:** No. Collector `prometheus` exporter has native exemplar limitations; verify both independently.

### 16.22. Question 22 — reverse Prometheus receiver
**Q:** What does the Collector `prometheus` receiver convert classic histograms into?

**A:** OTLP Explicit-bounds Histogram; cumulative `le` buckets are differenced into per-bucket counts.

### 16.23. Question 23 — native gauge histogram
**Q:** Does the Collector `prometheus` receiver guarantee converting gauge histograms to ExponentialHistogram?

**A:** No. The receiver has type limitations on native gauge histograms; check README and logs.

### 16.24. Question 24 — migration double-counting
**Q:** Classic Count rate=200/s and NHCB Count rate=200/s for the same workload—should you sum them to 400/s?

**A:** No. Both represent the same observations; pick one for SLOs.

### 16.25. Question 25 — mixed types
**Q:** Can `rate()` drop an element when a range mixes float and native samples?

**A:** Yes, accompanied by a warn-level PromQL annotation; check cutover timelines and sample types.

### 16.26. Question 26 — Resource labels
**Q:** Will OTel `k8s.namespace.name` definitely become `k8s_namespace_name` on every histogram metric?

**A:** No. Depends on promotion/`target_info`/translation; verify actual labelsets.

### 16.27. Question 27 — unit mismatch
**Q:** Source latency is in milliseconds while output boundaries are treated as seconds—what happens?

**A:** SLOs and quantiles skew 1000×; fix conversion consistently across Sum, boundaries, and metric unit.

### 16.28. Question 28 — RW2 interoperability
**Q:** Should you turn on RW2 in the Collector just because the spec supports native histograms when the receiver only speaks RW1?

**A:** No. Exporter feature gates and backend protocol compatibility must be verified together.

### 16.29. Question 29 — threshold interpolation
**Q:** Is `histogram_fraction` at 0.3s on native buckets lacking a 0.3 boundary exact?

**A:** No. The function interpolates inside buckets, producing an estimate within error bounds.

### 16.30. Question 30 — HTTP 2xx
**Q:** Does an OTLP receiver returning 2xx prove histograms are queryable in Grafana?

**A:** No. Verify type/temporality/labels/timestamps/Count/Sum/buckets at exporter, backend, and PromQL.

### 16.31. Question 31 — Count and p95
**Q:** Two paths have identical Count/Sum yet different p95s. Is data definitely lost?

**A:** No. Bucket schema/scale/interpolation differences alter quantiles; compare distributions and tolerances.

### 16.32. Question 32 — definition of PASS
**Q:** When can you conclude a pipeline supports histograms end-to-end?

**A:** Once you verify actual binaries/versions, sample types, temporality, buckets/Count/Sum, resource labels, transport, receivers, query functions, and warnings on the exact same data point/timestamp.

### 16.33. Passing criteria

Learners must demonstrate **bidirectional explicit↔classic mapping**, distinguish exponential/native/NHCB, handle DELTA statefully, pick the right protocol and queries, verify per-hop support, and avoid double-counting, mixed types, or runaway cardinality.

## 17. Acceptance checklists and references

### 17.1. OTel SDK and source checklist

- [ ] Identified the exact instrument, SDK language/version, MetricReader, and View/Aggregation?
- [ ] Confirmed whether source emits **Histogram** or **ExponentialHistogram**, not just by metric name?
- [ ] Recorded **unit**, count, sum (present or absent), explicit bounds or exponential scale, zero/negative buckets?
- [ ] Confirmed actual aggregation temporality: CUMULATIVE or DELTA?
- [ ] Verified `StartTimeUnixNano`, `TimeUnixNano`, and reset/missing interval handling per contract?
- [ ] Confirmed the same metric name is not emitted with differing types/units causing series collisions?
- [ ] Resource attributes and data-point attributes fit within cardinality budgets?
- [ ] Small test OTLP payload/data point available for acceptance comparison?
- [ ] If trace exemplars are required, source emits exemplars with valid trace/span context?

### 17.2. Collector checklist

- [ ] Actual Collector binary/distribution contains all declared receivers/processors/exporters?
- [ ] Every component is wired into **`service.pipelines.metrics`** in proper order?
- [ ] OTLP gRPC/HTTP receiver uses the right port/path/protocol/Content-Type?
- [ ] `batch` processor is not mistaken for a DELTA→CUMULATIVE converter?
- [ ] If destination requires cumulative, DELTA is converted via a tested stateful processor?
- [ ] `deltatocumulative` converter has stable per-stream routing and tested restart/multi-replica behavior?
- [ ] Collector `prometheus` exporter supports native histograms in the exact deployed version?
- [ ] If using `prometheus` exporter, native exemplar limitations are explicitly documented?
- [ ] Collector `prometheus_remote_write` exporter receives cumulative histograms; dropped non-cumulative points are monitored?
- [ ] `convert_explicit_histograms_to_nhcb` and `keep_classic_histograms` chosen intentionally?
- [ ] RW1/RW2 protobuf messages, feature gates, and backend receiver compatibility verified?
- [ ] Queue/retry/WAL/backlog and HTTP rejections monitored?
- [ ] If using Collector `prometheus` receiver, native protobuf scraping and unsupported gauge flavors checked?
- [ ] Not accidentally running multiple Collector `prometheus` receivers scraping identical targets?

### 17.3. Prometheus ingest checklist

- [ ] Explicitly specified whether ingress is **OTLP/HTTP**, **`/metrics` scrape**, or **Remote Write**?
- [ ] When receiving OTLP directly, server enables **`--web.enable-otlp-receiver`** on the proper path?
- [ ] Checked OTLP `translation_strategy`/metric names/unit suffixes?
- [ ] Resource attributes needed for grouping are promoted or validly joined via `target_info`?
- [ ] For explicit histograms, intentionally chose classic vs NHCB on the right ingress path?
- [ ] Did not confuse `otlp.convert_histograms_to_nhcb` with scrape `convert_classic_histograms_to_nhcb`?
- [ ] For native scraping, verified `scrape_native_histograms` and `PrometheusProto` negotiation?
- [ ] Prometheus server version/flags/ingest support required native histogram features?
- [ ] If using the experimental OTLP delta feature, tested startup/restart/HA/gaps?
- [ ] Not using `out_of_order_time_window` to mask exporter drops from wrong temporality?
- [ ] If remote-writing native histograms, sender/receiver support the histogram schema and message version?
- [ ] TSDB/queries have no unintended collisions/mixed types outside migration policy?
- [ ] Documented when classic `_bucket/_sum/_count` stop updating post-cutover?

### 17.4. Query/SLO/Grafana checklist

- [ ] Classic: cumulative buckets are non-decreasing with `le`, and `+Inf` matches `_count`?
- [ ] Native: Count/Sum and histogram sample types are queryable via `histogram_count/sum`?
- [ ] Classic PromQL p95 retains **`le`**, native p95 omits `le`?
- [ ] Applied `rate()` before `sum()` to handle per-series resets?
- [ ] Mean and p95 are not conflated?
- [ ] Not averaging per-service p95s into a population-wide p95?
- [ ] SLO thresholds align with explicit boundaries, or `histogram_fraction` interpolation error is documented?
- [ ] Count/Sum rates compared across classic and native over identical population/time?
- [ ] If dual representation exists, never summing both metric lines into a double count?
- [ ] Query warnings/annotations from mixed float/native or schema mismatches monitored?
- [ ] Grafana datasource/backend version and Query Inspector verified?
- [ ] Never claiming data loss simply because Grafana panels lack trace exemplars?

### 17.5. Performance and security checklist

- [ ] Accounted for `B+3` classic series per labelset and native/NHCB bucket overhead?
- [ ] Avoided raw URL/user ID/session ID labels causing unbounded cardinality?
- [ ] Budgeted scale/explicit bounds against SLO accuracy tolerances?
- [ ] Monitoring Collector receiver accepted/refused, exporter sent/failed, queue, and drops?
- [ ] Secured OTLP receiver ingress with auth, TLS, tenant isolation, and network policies?
- [ ] Restricted `/metrics` scrape clients and remote write credentials?
- [ ] Detailed debug logs used temporarily in labs only, never logging production secrets/PII?
- [ ] Measured sample loss/lag and time-range completeness during backend outages?
- [ ] Verified name translation and attributes do not collapse distinct OTel streams into colliding Prometheus labelsets?
- [ ] Query/config rollback ready, without touching production data for labs?

### 17.6. Quick decision matrix

| Input and goal | Primary approach | Key verification points |
|---|---|---|
| OTel explicit → Prometheus classic | OTLP receiver classic default or Collector prometheus exporter | Cumulative buckets, `_sum/_count`, units |
| OTel explicit → Prometheus NHCB | `otlp.convert_histograms_to_nhcb` or compatible exporter conversion | Backend/native support, query migration |
| OTel exponential → native | OTLP receiver/native translator | Scale `-4..8`, delta/cumulative, labels |
| OTel explicit DELTA → remote write | Stateful `delta_to_cumulative` before PRW exporter | Processor state, resets, zero drops |
| OTel → Collector `/metrics` → Prom scrape | Collector `prometheus` exporter + scrape job | Content negotiation, native scrape, freshness |
| OTel → Collector RW backend | `prometheus_remote_write` exporter | Receiver RW version/tenant, native/NHCB support |
| Prometheus classic → OTel | Collector `prometheus` receiver | Cumulative buckets differenced into per-bucket counts |
| Prometheus native counter → OTel exponential | Collector `prometheus` receiver | Protobuf/native enabled, gauge limitations |
| Classic p95 dashboard | `rate(_bucket)` + `sum by(le)` + `histogram_quantile` | `le` label and bucket schema |
| Native p95 dashboard | `rate(base)` + `sum(histograms)` + `histogram_quantile` | Native sample types and schema |
| Native observation rate | `histogram_count(rate(base))` | Do not query classic `_count` |
| Missing trace exemplars | Exemplar capability audit | Do not infer histogram data loss |
| Classic→NHCB migration | Dual-verify then cutover | No double counting, annotations, rollback |

### 17.7. Sample acceptance report

~~~text
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
TOPIC: Histogram mapping and checking component-level support

SOURCE:
  SDK and version:
  Original metric name/unit:
  OTel data type:
  Temporality:
  Explicit bounds or Scale/ZeroCount:
  Source Count/Sum/BucketCounts:
  Resource and point labels:
  Exemplars:

COLLECTOR:
  Binary/distribution/version:
  Receiver:
  Processor order and state:
  Exporter:
  OTLP/RW/scrape protocol:
  Dropped/failed/retried data:

PROMETHEUS/BACKEND:
  Ingest path/version/flags:
  Classic / native / NHCB:
  Native scrape and RW compatibility:
  Metric name and labels after translation:
  Count/Sum/Histogram at T:
  Backend ingest/query warnings:

QUERY/GRAFANA:
  Queries classic/native:
  p95/mean/fraction comparison:
  Grafana datasource/panel:
  Exemplars:
  Missing labels or time ranges:

DECISION:
  PASS / CONDITIONAL / FAIL:
  Known limitations:
  RPO/freshness/latency impacts:
  Change owner/rollback:
~~~

**Do not mark PASS** based solely on Receiver 2xx status without proving output Count/Sum/buckets in the backend and PromQL.

### 17.8. Official Prometheus documentation

1. [Prometheus — Native Histograms specification](https://prometheus.io/docs/specs/native_histograms/): native data model, stable version, OTLP/remote write, NHCB, scrape protocols, schema mapping.
2. [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic, native, and NHCB, quantile errors, migration, and observations.
3. [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `histogram_quantile`, `histogram_count`, `histogram_sum`, `histogram_fraction`, and mixed sample behavior.
4. [Prometheus — Configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `otlp.convert_histograms_to_nhcb`, `scrape_native_histograms`, `remote_write`, translation strategies.
5. [Prometheus — Using Prometheus as OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/): built-in OTLP HTTP receiver, endpoint, out-of-order ingestion, resource labels, experimental delta path.
6. [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): transport semantics and native histogram extensions.
7. [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): protobuf v2, metadata, created timestamps, and histograms.
8. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): time series labels/timestamps and sample identity.
9. [Prometheus — PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, range vectors, staleness, and float/native sample model.

### 17.9. OpenTelemetry specifications and Collector components

10. [OpenTelemetry — Metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): Histogram/ExponentialHistogram, bucket inclusivity, Count/Sum, Scale, temporality, and resets.
11. [OpenTelemetry — Prometheus and OpenMetrics compatibility](https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/): bidirectional explicit/classic and native/exponential mapping, delta requirements, and conversion.
12. [OpenTelemetry — Collector configuration](https://opentelemetry.io/docs/collector/configuration/): receivers/processors/exporters and pipeline wiring.
13. [Collector prometheus exporter README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusexporter/README.md): `/metrics` exposition, native conversion, translation strategy, and exemplar limitation.
14. [Collector prometheus_remote_write exporter README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusremotewriteexporter/README.md): cumulative requirements, RW1/RW2, explicit→NHCB, queue/WAL/retry.
15. [Collector prometheus receiver README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/receiver/prometheusreceiver/README.md): native protobuf scrape, native→exponential, limitations, duplicate scrapes.
16. [Collector Delta-to-Cumulative Processor README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/deltatocumulativeprocessor/README.md): stateful conversion, `max_stale`, and alpha status.
17. [Collector Cumulative-to-Delta Processor README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/cumulativetodeltaprocessor/README.md): reverse processor, statefulness, and initial value behavior.
18. [OpenTelemetry — OTLP exporter configuration](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/): endpoint/protocol and per-signal exporter environment variables.
19. [OpenTelemetry — Metrics semantic conventions](https://opentelemetry.io/docs/specs/semconv/general/metrics/): metric names/units/attributes and measurement semantics.
20. [OpenTelemetry — Metrics SDK specification](https://opentelemetry.io/docs/specs/otel/metrics/sdk/): Aggregation, View, MetricReader, and temporality selection.

### 17.10. Grafana and operations

21. [Grafana — Prometheus datasource configuration](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): version/backend capability and native histogram support.
22. [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): querying instant/range results.
23. [Grafana — Panel Inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): inspecting actual queries, frames, datasource responses.
24. [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): queues, WAL lag, and retries with external storage.

**Version note:** Prometheus native histograms reached stability in certain 3.x releases, yet scraping, OTLP receive, NHCB conversion, Remote Write, and Collector components may have differing defaults and feature gates. In Collector contrib, the `main` branch README reflects current state; before production, verify the **release tag and component registry of your actual binary**. Notably, the `delta_to_cumulative` processor and RW2 exporter have maturity constraints; never treat examples in this lesson as support guarantees across all versions.

**Conclusion:** Mapping histograms between OpenTelemetry and Prometheus is not merely renaming a metric. An **OTel explicit Histogram** carries per-bucket counts that must convert into classic **cumulative `le` buckets**, or NHCB when supported by the pipeline; an **OTel ExponentialHistogram** must convert into a native histogram per Scale/Offset/zero buckets. **CUMULATIVE/DELTA temporality** and stateful conversion decide whether Count/Sum/rates are accurate. Every **receiver, processor, exporter, transport, storage backend, and query frontend** must be verified using the same data point, identical labels/timestamps, Count/Sum/buckets, and matching PromQL queries. Only then can you confirm an OTel→Prometheus pipeline **supports histograms end-to-end**.
