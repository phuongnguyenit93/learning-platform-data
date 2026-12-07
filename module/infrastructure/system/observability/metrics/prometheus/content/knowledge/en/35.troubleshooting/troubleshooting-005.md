# Duplicate Timestamps, Out-of-Order Samples, and Label Collisions Across Multiple Sources

A Prometheus cluster begins logging **"Error on ingesting samples with different value but same timestamp"** right after deploying relabeling changes. Another cluster logs **"out of order sample"** when two Collector replicas send OTLP batches to the same receiver. An even trickier scenario: no errors appear in logs, yet CPU graphs or request Counters spike erratically because two exporters were assigned the **same metric name and identical label set**.

All three cases revolve around **time series identity and sample ingestion order**. Prometheus does not preserve "sender source name" as a hidden identity dimension; the **metric name and all label pairs after transformations** alone decide which series a sample belongs to. Two sources producing the same labelset may race to write into one series, get rejected, or silently interleave data when timestamps increase monotonically.

This lesson belongs to the **Troubleshooting** chapter of module **OBSERVABILITY_METRICS_PROMETHEUS**, part of the Prometheus operations track spanning scraping, service discovery, relabeling, and PromQL through recording/alerting rules, TSDB, remote storage, OpenTelemetry, Grafana, and cardinality management.

**Learning outcomes**

1. Distinguish duplicate timestamp, out-of-order, too-old/out-of-bounds, and label collisions causing identity conflicts.
2. Trace the same **series identity** across exporter → target/metric relabeling → TSDB; locate whichever label was dropped.
3. Distinguish scrape timestamp, explicit exporter timestamp, OTLP `TimeUnixNano`, Remote Write timestamp, and request arrival time.
4. Investigate using Prometheus logs, self-metrics, Targets/Service Discovery API, PromQL, and raw source exposition.
5. Properly understand `honor_labels`, `honor_timestamps`, `external_labels`, recording rules, HA dedup, and remote-write ordering.
6. Evaluate the limits and cost of `out_of_order_time_window`; never use it to mask identity bugs.
7. Build evidence-backed runbooks, alerts, remediation plans, and verification tests.

## 1. Fundamentals: Series Identity and Append Rules

### 1.1. What Identifies a Time Series?

Prometheus identifies series by **metric name** (representable as the `__name__` label) plus a set of **key=value labels**. Example:

~~~text
http_requests_total{
  job="checkout",
  instance="10.0.1.10:8080",
  method="GET",
  code="200"
}
~~~

If `instance` changes to `10.0.1.11`, that is a different series. If `job`/`instance`/`method`/`code` of two sources match completely, TSDB **has no way to know** they actually come from two separate processes.

### 1.2. Label Ordering Does Not Create a New Identity

~~~text
http_requests_total{job="checkout",instance="a",code="200"} 100
http_requests_total{code="200",instance="a",job="checkout"} 105
~~~

Both lines have the exact same series identity, because label order does not matter. You cannot resolve a collision by reordering labels, shifting line positions in `/metrics`, or reordering HTTP requests.

### 1.3. A Sample Has Three Key Dimensions

A simple float sample has the form:

~~~text
(series_identity, timestamp, value)
~~~

Example:

~~~text
S = {__name__="http_requests_total",job="checkout",instance="a"}
(S, timestamp=1000 ms, value=20)
(S, timestamp=2000 ms, value=25)
~~~

When samples arrive with strictly increasing timestamps, TSDB normally appends them smoothly. If a timestamp equals or precedes an already recorded sample, consider duplicate, out-of-order, and OOO mode.

### 1.4. Arrival Time Does Not Mean Sample Timestamp

~~~text
Arrival 12:05:15 → sample timestamp 12:05:10
Arrival 12:05:16 → sample timestamp 12:05:05
~~~

The second point **arrived later**, yet its observation timestamp is **older** than the recorded point. That is out-of-order, even though HTTP/TCP packets arrived cleanly in network order.

When analyzing, log separately **observation time**, **sample timestamp assigned by producer/receiver**, and **arrival/ingestion time**.

### 1.5. `job`/`instance` Normally Separate Scrape Targets

~~~text
Target A: job="checkout", instance="pod-a:9100"
Target B: job="checkout", instance="pod-b:9100"
~~~

Two sources do not collide solely for sharing a metric name. If target relabeling rewrites both instances to **checkout** with no other distinguishing label left, they merge into a single series.

### 1.6. Two Very Different Meanings of "Duplicate"

- **Duplicate target discovery:** one endpoint comes from multiple discovery sources. It may be deduplicated within a single scrape pool or scraped redundantly across distinct scrape jobs.
- **Duplicate time-series sample:** after all transformations, two samples share metric name/labels and timestamp; if their values differ, they risk rejection.
- **Duplicate monitoring workload:** two HA Prometheus replicas scrape the same service and send downstream two series carrying different `replica` labels. Not a TSDB collision, yet queries may **double-count** if not deduplicated.

Do not conclude "duplicate timestamp" merely because two targets point to the same hostname; check the **final labelset** and **timestamp/value**.

### 1.7. Write Paths into TSDB

~~~mermaid
flowchart LR
  A["Exporter A"] --> D["Discovery / target relabel"]
  B["Exporter B"] --> D
  D --> SCR["HTTP scrape"]
  SCR --> M["Metric relabel"]
  M --> TSDB["Prometheus TSDB"]
  OTLP["OTLP receiver"] --> TSDB
  RW["Remote Write receiver"] --> TSDB
  RULE["Recording rules"] --> TSDB
  TSDB --> G["PromQL / Grafana"]
~~~

OTLP/Remote Write receivers only exist in topologies configured to enable them; the diagram depicts data paths that can land in the **same TSDB series**. They emit different log messages, yet the identity rules remain foundational.

## 2. Classifying Timestamp Conflicts and Acceptance Rules

### 2.1. Float Sample Scenarios Table

Assume series S already accepted a sample at **T=2000ms**, **V=20**, with OOO support **disabled** by default:

| New sample | Relationship | Common behavior | Scenario name |
|---|---|---|---|
| (3000ms, 21) | Newer | Accepted | In-order |
| (2000ms, 20) | Equal T, equal V | May be ignored as no-op | Same timestamp, same value |
| (2000ms, 25) | Equal T, different V | Rejected | Duplicate timestamp, different value |
| (1500ms, 19) | Older | Rejected | Out-of-order |
| (1900ms, 19) with suitable OOO window | Older yet within window | May be accepted | OOO ingestion |
| Very old timestamp, outside TSDB bounds | Out of range | Rejected | Out-of-bounds / too-old |

This is the standard model for **float samples**. Native histograms, exemplars, start timestamps, head boundaries, and feature gates can introduce extra constraints or dedicated counters. Verify against your specific Prometheus and backend version.

### 2.2. Same-Time Same-Value Does Not Prove Sound Topology

~~~text
S @12:00:00 = 8
S @12:00:00 = 8  (repeated sample)
~~~

Normally Prometheus will not append the repeated point as a separate sample. Absence of "different value" errors **does not mean there are no duplicate sources**: HA replicas may send identical points, an exporter may retry, or two targets may expose identical data by mistake.

### 2.3. Same-Time Different-Value

~~~text
S @12:00:00 = 8
S @12:00:00 = 12
~~~

Same identity and timestamp with differing values triggers **duplicate sample for timestamp**. Scrape logs may record **Error on ingesting samples with different value but same timestamp**, while remote-write handlers log a rejection mentioning labelset/timestamp.

Prometheus **does not sum** them to 20, does not store two versions at the same timestamp, and does not pick a "winning source."

### 2.4. Out-of-Order Does Not Require Duplicate Timestamps

~~~text
S @12:00:10 = 10
S @12:00:15 = 15
S @12:00:12 = 12  (arrived late after t=15)
~~~

With the default 0s window, the 12s sample is normally rejected as out-of-order. Nothing ties value=12 to timestamp=12; TSDB cares about timestamp monotonicity for the **same series**.

### 2.5. Out-of-Bounds and Too-Old

Per current configuration behavior:

- When OOO window is **off**, samples can be classified out-of-order or out-of-bounds relative to the series and TSDB head/block ranges.
- When OOO window is **on**, non-in-order samples falling **before the window boundary** are classified as **too-old**.
- Seeing the error name shift from out-of-order to too-old after changing config does not mean data loss stopped.

Monitor accepted OOO, rejected too-old, and duplicates **simultaneously**; a single dropping counter may just indicate error reclassification.

### 2.6. Interleaved Writes from Two Sources May Log Zero Errors

~~~text
Source A: S @12:00:00 = 100
Source B: S @12:00:05 = 850
Source A: S @12:00:10 = 110
Source B: S @12:00:15 = 900
~~~

Timestamps strictly increase, so TSDB may **accept every point**, even though values bounce 100→850→110→900. Counter `rate()` treats A/B switching as Counter resets, corrupting metrics without logging duplicate or out-of-order errors.

**Therefore, finding no ingest errors is not proof there is no label collision.** Compare raw `/metrics` sources against final labelsets and result timestamps.

### 2.7. Duplicates Can Happen Inside One Exporter Too

~~~text
# TYPE worker_queue_depth gauge
worker_queue_depth{queue="main"} 12
worker_queue_depth{queue="main"} 17
~~~

Two samples sharing metric+labels inside a single exposition response can conflict at parse/ingest. You do not need two Targets to trigger this bug. Fix the exporter instrumentation or registry so each time series emits one representative value per scrape.

### 2.8. Duplicate Workload with Distinct Labels Only Causes Double-Counting

~~~text
requests_total{job="checkout",instance="a",replica="r1"} 100
requests_total{job="checkout",instance="a",replica="r2"} 100
~~~

These are two distinct series because of the `replica` label. Summing both gives 200, causing double-counting if both measured the same requests. Never blindly strip `replica` to "dedup," as that converts double-counting into an ingest collision.

### 2.9. Timestamp Units Are Another Common Failure Source

Text exposition uses **Unix milliseconds** for optional explicit timestamps, for example:

~~~text
temperature_celsius{sensor="a"} 22.4 1730000000000
~~~

OTLP uses **TimeUnixNano** (nanoseconds). Passing seconds into a milliseconds field or nanoseconds into a milliseconds field pushes samples into the distant past or far future. Separate **display timezone**, **epoch unit**, and **clock skew**; never arbitrarily add/divide timestamps to guess.

## 3. Label Collisions from Discovery to TSDB

### 3.1. Inspect the Labelset at the Final Stage

~~~text
Exporter:
  requests_total{method="GET"} 120

Target labels:
  job=checkout, instance=pod-a:9100, cluster=east

Final sample:
  requests_total{method="GET",job="checkout",instance="pod-a:9100",cluster="east"}
~~~

To distinguish two sources, compare **final series identity** after target relabeling, `honor_labels`, and metric relabeling. Two distinct source URLs do not guarantee distinct labelsets.

### 3.2. The Mistake of Overwriting `instance` with a Constant

A **dangerous** example when two targets are independent processes:

~~~yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-a:9100", "checkout-b:9100"]
    relabel_configs:
      - action: replace
        target_label: instance
        replacement: checkout
~~~

With no distinguishing label left, both generate identical labelsets like:

~~~text
requests_total{job="checkout",instance="checkout"}
~~~

When timestamps align they reject; when timestamps interleave they mix values. Tweaking `scrape_interval` to dodge exact-millisecond collisions only **hides the symptom**, leaving series identity broken.

### 3.3. Keep `service` Separate and Leave `instance` Independent

~~~yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-a:9100", "checkout-b:9100"]
        labels:
          service: checkout
~~~

Prometheus preserves distinct `instance` labels and adds `service` for grouping. To sum request rates:

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Aggregate **after storing each Counter individually**, rather than collapsing labelsets at ingestion.

### 3.4. Metric Relabeling Can Strip Distinguishing Labels

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: 'pod|instance'
~~~

If two sources originally differed only by `instance`/`pod`, this rule makes series collide. Prometheus docs explicitly warn to guarantee metrics remain unique after **`labeldrop`/`labelkeep`**. Metric relabeling does not apply to auto-generated **`up`**; thus `up=1` **does not prove** exporter business metrics were not merged.

### 3.5. Label Normalization Requires Understanding Semantics

~~~text
Source A: endpoint="/api/v1/orders"
Source B: endpoint="/api/v2/orders"
Normalized: endpoint="/api/orders"
~~~

If the version label vanishes, Counters for two distinct endpoints collapse into one series. To cut route cardinality without merging unrelated streams, aggregate meaningfully in instrumentation/exporter or preserve necessary dimensions rather than merging streams via string rewriting.

### 3.6. Same Endpoint in Two Scrape Jobs

~~~yaml
scrape_configs:
  - job_name: checkout-a
    static_configs:
      - targets: ["exporter:9100"]
  - job_name: checkout-b
    static_configs:
      - targets: ["exporter:9100"]
~~~

Two scrape pools with distinct `job` labels do not initially share identity because `job` differs. However, queries summing both **double-count**. If relabeling makes both `job` and `instance` match, a TSDB collision occurs. Within a single scrape pool, duplicate target entries may be deduplicated; inspect both service-discovery targets and active targets.

### 3.7. `honor_labels: false` (Default)

When an exporter exposes labels like **`job`** or **`instance`** colliding with target labels, Prometheus defaults to keeping target labels and renaming exporter labels to **`exported_job`**, **`exported_instance`**.

~~~yaml
honor_labels: false
~~~

This is not universal collision protection. If target labels already fail to distinguish targets, or subsequent relabeling removes `exported_*`/`instance`, samples can still collide.

### 3.8. `honor_labels: true` Must Be Deliberate

~~~yaml
scrape_configs:
  - job_name: federation
    honor_labels: true
    static_configs:
      - targets: ["upstream-prometheus:9090"]
~~~

When true, Prometheus keeps exporter labels on conflict, appropriate for federation/Pushgateway in specific designs. Yet if two sources both emit `instance="shared"`, this setting discards the target label distinguishing them. **Never set `honor_labels` globally to silence label issues** without understanding ownership.

### 3.9. Recording Rules Can Also Write Identical Identities

~~~yaml
groups:
  - name: derived-a
    rules:
      - record: service:requests:rate5m
        expr: vector(1)
  - name: derived-b
    rules:
      - record: service:requests:rate5m
        expr: vector(2)
~~~

Two rule groups produce the same metric name and labelset. If evaluated at identical timestamps they conflict; if evaluated staggered, the series alternates 1,2 **with zero rejection logs**. Assign one owner per recording metric name/label contract; use `promtool test rules` to guard output labels and values.

### 3.10. Do Not Generate Random Labels to Dodge Collisions

Adding `request_id`, `session_id`, or `current timestamp` as a label turns every sample into a brand-new series, breaking Counter continuity and causing cardinality explosions. Distinguishing labels must be **stable per real source**, such as managed `job`, `instance`, `cluster`, `workload`, or stream partition.

## 4. Timestamps from Scrape, Exporter, OTLP, and Remote Write

### 4.1. Scraping Attaches Collection Time by Default

When an exporter omits explicit timestamps, Prometheus tags samples with the scrape timestamp. When two active scrape targets share final labels, scrapes landing on the same millisecond cause duplicates; staggered scrapes interleave the series.

### 4.2. Explicit Timestamps Can Repeat or Go Backward

~~~text
sensor_temperature_celsius{sensor="a"} 24.1 1730000000000
~~~

Exporters may emit optional Unix **milliseconds** timestamps in text exposition. If an exporter freezes its timestamp while values fluctuate, same-timestamp different-value errors occur. If both timestamp and value freeze, new samples are ignored as no-ops and the metric goes stale.

### 4.3. `honor_timestamps=true` Is Default

~~~yaml
scrape_configs:
  - job_name: sensor
    honor_timestamps: true
    static_configs:
      - targets: ["sensor-exporter:9100"]
~~~

When true, explicit timestamps are honored. Source clock skew, cached timestamps, seconds/milliseconds mixups, or two batch jobs sharing timestamps trigger errors. Inspect emitted values before modifying config.

### 4.4. `honor_timestamps=false` Alters Semantics

~~~yaml
scrape_configs:
  - job_name: sensor
    honor_timestamps: false
    static_configs:
      - targets: ["sensor-exporter:9100"]
~~~

Prometheus ignores explicit timestamps and uses scrape time. Appropriate for live snapshot exporters emitting bad timestamps; however, it **does not** fix two sources sharing a final labelset and is **wrong** when historical batch observation times matter operationally. Test in staging and document impact.

### 4.5. `track_timestamps_staleness` Differs from OOO

~~~yaml
track_timestamps_staleness: true
~~~

This option controls staleness markers for metrics carrying explicit timestamps when they vanish or targets go down. It does not prevent duplicates, sort samples, or fix label identity. Verify version and staleness semantics before changing it.

### 4.6. OTLP `TimeUnixNano` Requires Accurate Unit Conversion

~~~text
Unix seconds:       1730000000
Unix milliseconds:  1730000000000
Unix nanoseconds:   1730000000000000000
~~~

OTLP uses **`TimeUnixNano`**, whereas Prometheus sample timestamps use milliseconds. A translator converting units wrongly pushes samples too far into the past or future. Never confuse display timezones with timestamp units.

### 4.7. OTLP Batching and Multiple Collector Replicas

A collector flushing after batching may transmit samples older than ones another replica already delivered. That is OOO by **sample time**, even though every HTTP request succeeds and app clocks match. Inspect receiver resource-to-label translation, per-series routing, and duplicate fan-in streams across replicas.

### 4.8. Remote Write and Concurrency

Remote Write senders shard queues and retry batches. One Prometheus sender normally preserves per-series ordering, yet **two independent senders** do not coordinate order. When both write to the same backend series with identical final labels, Sender B's batch containing T2 can beat Sender A's batch containing T1.

Monitor both **sender retries/rejects** and **receiver ingest errors**; HTTP 2xx at another layer does not guarantee all samples persisted.

### 4.9. Arrival Time and Observation Time Are Two Distinct Values

An event measured at 12:00 that a Collector only delivers at 12:05 still carries observation timestamp=12:00. Within an allowed window, ingestion accepts late data; overwriting every point to arrival time distorts history and PromQL rates/SLOs.

Handle **live scrape snapshots** differently from **batch historical data**. Never apply the same timestamp-rewriting trick everywhere.

### 4.10. Record Timestamps Explicitly in Incidents

~~~text
Original exporter/OTLP timestamp:
Unit and timezone:
Arrival timestamp at receiver:
Last accepted timestamp for series:
Rejected timestamp and error:
Labelset as seen by receiver:
Scrape interval and honor_timestamps:
Batch latency and retry:
OOO window and receiver version:
~~~

A `too-old` error can result from clock skew, wrong epoch units, stale batches, or collapsed labels. This timeline guides the right investigation branch.

## 5. Multiple Prometheus/Collector Replicas, `external_labels`, and HA Dedup

### 5.1. HA Prometheus Instances Do Not Share One Local TSDB

Suppose:

~~~text
Prometheus A scrapes exporter E → local TSDB A
Prometheus B scrapes exporter E → local TSDB B
Both remote_write to shared backend C
~~~

The two independent local TSDBs do not collide locally. Risk arises at **backend C** if streams from A/B collapse to identical final labelsets with incompatible timestamps, or if queries against C **double-count** across both replicas.

### 5.2. `external_labels` Apply When Communicating Externally

Example A:

~~~yaml
global:
  external_labels:
    cluster: production-east
    replica: prom-a
~~~

Example B:

~~~yaml
global:
  external_labels:
    cluster: production-east
    replica: prom-b
~~~

Per Prometheus docs, external labels are attached when communicating with external systems like remote write/Alertmanager **if the series does not already carry that label**. They **do not change local scrape series identity** inside TSDB A/B.

**Decision point:** each `replica` label must be unique whenever backends must separate streams; `cluster` labels must maintain stable semantics without colliding across unrelated clusters.

### 5.3. When Both Replicas Share Identical External Labels

~~~text
A remote series: cpu_usage{job="node",instance="n1",cluster="east",replica="same"}
B remote series: cpu_usage{job="node",instance="n1",cluster="east",replica="same"}
~~~

The receiver sees the exact same labelset. A/B lack perfectly synchronized scrape clocks; whenever an older sample arrives after a newer one, OOO rejections trigger. Matching timestamps with differing values cause duplicate conflicts. Even without rejections, interleaving scrambles the series.

### 5.4. When Replica Labels Differ

~~~text
cpu_usage{job="node",instance="n1",cluster="east",replica="prom-a"}
cpu_usage{job="node",instance="n1",cluster="east",replica="prom-b"}
~~~

There is no TSDB identity collision at the backend simply from measuring the same target. However, a query:

~~~promql
sum by (cluster) (cpu_usage)
~~~

sums **two measurements of the same source**, double-counting. Backends may provide HA deduplication at query/ingest time, yet that is a **backend-specific capability and configuration**, not automatic behavior of raw PromQL.

### 5.5. Never Drop `replica` Labels Before Backend Receipt

A dangerous write-relabel config:

~~~yaml
remote_write:
  - url: "https://metrics-backend.example.net/api/v1/write"
    write_relabel_configs:
      - action: labeldrop
        regex: replica
~~~

If both A and B apply this, streams hitting the receiver become indistinguishable. The backend rejects or mixes them. Unless the backend documents a specific **HA ingestion contract** resolving replicas via headers/metadata, dropping labels is not deduplication.

### 5.6. HA Dedup Must Define Authority

Common patterns include:

- **Query-time dedup**: ingest both series with replica labels; query layer selects/merges samples per policy.
- **Ingest-time HA tracker**: backend receives both yet keeps only one active replica per cluster/tenant via a dedicated mechanism.
- **Source-side sharding**: each series has one owning writer with controlled failover/routing.

No single configuration applies universally across backends. Document backend name/version, tenant, replica-label name, dedup mode, failover behavior, query semantics, and late-sample handling.

### 5.7. Distinguish HA Duplicates from Separate Workloads

Two Pods serving independent requests are not HA duplicates measuring the same workload. If misconfiguration assigns both the same `replica` or `instance`, never "pick one" and drop data: **keep two distinct series** and `sum` in PromQL as needed.

If two Prometheus replicas scrape one Pod, deduplicate by `replica`. If two app Pods A/B handle disjoint traffic, never HA-deduplicate them as one source.

### 5.8. OTLP Receiver Fan-In from Multiple Collector Replicas

~~~mermaid
flowchart LR
  SDK["OTel SDK"] --> CA["Collector A"]
  SDK --> CB["Collector B"]
  CA --> RX["Prometheus OTLP receiver"]
  CB --> RX
  RX --> DB["TSDB"]
~~~

If SDK points fan out to both A and B, the receiver gets duplicate samples. If streams split across paths or retry/reorder batches, OOO happens. If both paths map attributes differently, you get both **data duplication** and **label collisions**.

Proper solutions depend on topology: avoid unintended fan-out, use sticky per-series routing, preserve `service.instance.id`, unify stateful temporality conversion, and enable dedup where receivers/backends support it. Do not reflexively enlarge the OOO window to swallow duplicates.

### 5.9. Federation and Pushgateway

In federation, upstream metrics already carry `job`/`instance` labels requiring preservation during scrapes. `honor_labels=true` fits here, yet if two upstreams emit identical labelsets without a distinguishing `cluster`/`upstream` label, federation still collides.

Pushgateway handles batch/push jobs rather than replacing per-instance scraping; grouping keys and labels must prevent multiple producers from overwriting one series unintentionally.

### 5.10. HA Decision Matrix

| Scenario | TSDB collision? | Double-count risk? | Remediation direction |
|---|---|---|---|
| Two standalone local Prometheus servers | None between local TSDBs | Yes if querying/aggregating both | Explicit HA query design |
| Two remote-write streams sharing final labels | Possible | Possible mixing/rejections | Unique replica identity or ingest dedup |
| Two streams with distinct `replica` labels | No collision | Yes if summing both | Backend query-time HA dedup |
| Two Pods of different workloads assigned same `instance` | Possible | Data loss/corruption | Restore source identity |
| Two collector paths fan-out same SDK points | Possible | Yes | Fan-out policy/idempotency |
| Duplicate recording rule names/labels | Possible | Possible interleaving | Single owner per metric contract |

## 6. `out_of_order_time_window`: When to Enable and When Not To

### 6.1. Out-of-Order Is Rejected by Default

Prometheus configuration:

~~~yaml
storage:
  tsdb:
    out_of_order_time_window: 0s
~~~

**0s is default**. For regular series here, any sample timestamp earlier than the latest appended sample fails; out-of-bounds checks apply separately against TSDB block/head boundaries.

### 6.2. Conditional Late-Sample Window

Example where legitimate late data exists:

~~~yaml
storage:
  tsdb:
    out_of_order_time_window: 5m
~~~

Per TSDB documentation, the window is evaluated relative to **`TSDB.MaxTime`** in server mode. A non-in-order sample with timestamp **`>= MaxTime - window`** may be accepted if other constraints pass; older samples are **too-old**.

This is **not** a blanket guarantee to accept any sample up to 5 minutes behind a series's latest point across every backend, mode, or feature.

### 6.3. Quantitative Example

Assume `TSDB.MaxTime=12:00:00`, `window=5m`, and valid series identity:

| Sample timestamp | Offset from MaxTime | Likely outcome |
|---|---:|---|
| 12:00:01 | Newer | In-order; accepted subject to checks |
| 11:58:00 | -2m | Within OOO window |
| 11:55:00 | -5m | Exactly on boundary, potentially accepted |
| 11:54:59 | -5m01s | Too-old |
| 11:58:00 matching existing timestamp with differing value | -2m | Duplicate timestamp conflict remains rejected |

The window handles **late samples**, not conflicting values at identical timestamps.

### 6.4. Why OpenTelemetry Docs Show a 30m Example

Prometheus OTLP backend guides show:

~~~yaml
storage:
  tsdb:
    out_of_order_time_window: 30m
~~~

for batching and multiple Collector replicas without global ordering. **30m is an illustrative doc example**, not a default or universally optimal threshold. Size the window based on observed delay distribution (p99/max), freshness needs, retention, load tolerance, and TSDB budget.

### 6.5. What an OOO Window Cannot Fix

- **Same timestamp, different value**: writer conflict must still be resolved.
- **Identical labelsets from two distinct sources**: data remains interleaved.
- **Wrong timestamp units or massive clock drift**: samples remain too-old/future.
- **Counter resets from two alternating writers**: rates remain broken.
- **Remote backends lacking OOO support**: local Prometheus flags do not enable external receivers.
- **Scrape `metric_relabel` stripping labels**: identity still needs repair.
- **Collector emitting DELTA where receiver needs CUMULATIVE**: requires proper temporality conversion.

If the root cause is a label collision, enabling OOO window **quiets error logs while admitting unreliable data**.

### 6.6. Cost of OOO Ingestion

Beyond the fast in-order append path, TSDB requires extra **memory, write buffers/WAL or WBL, compaction work, and query overhead** to hold and merge late samples; cost scales with load and TSDB version. Unbounded windows increase latency, memory usage, and disk footprint.

Never claim a 30m window is free; measure real workloads, sample/bucket sizes, and compaction impact.

### 6.7. Acceptance Criteria Before Rollout

~~~text
Baseline 24h:
  total incoming samples/sec:
  rejected OOO/sec:
  rejected duplicate/sec:
  rejected too-old/sec:
  accepted OOO/sec:
  ingestion/query latency:
  WAL/disk/memory:
After limited rollout:
  same metrics, plus critical query correctness:
Rollback:
  exact config/version and action plan:
~~~

Promote the rollout only if **dropped legitimate late data** declines without introducing collisions/duplicates and TSDB SLOs hold.

### 6.8. Respect Sample-Type and Version Constraints

Native histograms, exemplars, start timestamp synthesis, and feature gates carry ordering constraints of their own. Some start-timestamp generation features require ordered samples and reject out-of-order points even with a TSDB window active. Consult **`feature_flags`** and TSDB docs for your exact version rather than generalizing from float samples.

### 6.9. Do Not Confuse Sender Flags with Receiver Policy

Local Prometheus `out_of_order_time_window` governs that instance's TSDB ingestion. A remote-write destination like Mimir/Thanos Receive/managed backends enforces its own window/mechanism, if supported. Never assume a sender setting **automatically governs receivers**.

### 6.10. Preserve Source Time When Operationally Meaningful

For valid batched data, accepting bounded late samples beats rewriting timestamps to arrival time whenever observation time matters. Yet real-time SLA alerting may need an explicit **lag/freshness** metric; ingesting a 5-minute-late point does not mean the pipeline met a 30-second freshness SLO.

## 7. Investigating with Self-Metrics, Logs, and APIs

### 7.1. Never Rely Solely on Grafana "No data"

An ingestion pipeline can silently drop partial samples while Grafana keeps rendering a line. A label collision can make Counters jump wildly with zero errors logged. Minimal evidence must pair **ingest counters**, **error source logs**, **final labelsets**, **sample timestamps**, **raw source data**, and **query output**.

### 7.2. Scrape Manager Error Counters

Prometheus scrape manager source includes:

~~~text
prometheus_target_scrapes_sample_duplicate_timestamp_total
prometheus_target_scrapes_sample_out_of_order_total
prometheus_target_scrapes_sample_out_of_bounds_total
~~~

These count samples rejected at scrape ingestion for same-timestamp differing-value, out-of-order, or out-of-bounds timestamps.

These Counters **do not carry offending target `job`/`instance` labels by default**. Query them on the **self-scraped Prometheus server** having issues, then inspect logs (`scrape_pool`, `target`, `num_dropped`) to isolate the specific exporter.

### 7.3. Query Rejected Samples Over 10 Minutes

~~~promql
increase(
  prometheus_target_scrapes_sample_duplicate_timestamp_total[10m]
)
~~~

~~~promql
increase(
  prometheus_target_scrapes_sample_out_of_order_total[10m]
)
~~~

~~~promql
increase(
  prometheus_target_scrapes_sample_out_of_bounds_total[10m]
)
~~~

When monitoring multiple Prometheus replicas, filter by the **Prometheus self-monitoring job/instance/cluster**, rather than mistaking these for per-exporter counters.

### 7.4. TSDB Head Counters

TSDB code exposes several counters (often carrying a **`type`** label):

~~~text
prometheus_tsdb_duplicate_samples_total
prometheus_tsdb_out_of_order_samples_total
prometheus_tsdb_out_of_bound_samples_total
prometheus_tsdb_too_old_samples_total
prometheus_tsdb_head_out_of_order_samples_appended_total
prometheus_tsdb_head_samples_appended_total
~~~

- **`duplicate_samples_total`:** rejected at Append or dropped at Commit due to existing timestamp.
- **`out_of_order_samples_total`:** ingest failures with OOO disabled.
- **`out_of_bound_samples_total`:** ingest failures due to bounds with OOO disabled.
- **`too_old_samples_total`:** samples outside the OOO window when OOO is enabled.
- **`head_out_of_order_samples_appended_total`:** OOO samples actually appended.
- **`head_samples_appended_total`:** total samples appended; not business observation count.

Availability and exact names vary by Prometheus version and TSDB build; verify against the server's live `/metrics`.

### 7.5. Read Accepted and Rejected Together

~~~promql
sum by (type) (
  rate(prometheus_tsdb_too_old_samples_total[5m])
)
~~~

~~~promql
sum by (type) (
  rate(prometheus_tsdb_head_out_of_order_samples_appended_total[5m])
)
~~~

If accepted OOO climbs yet `too_old` continues climbing, measure the delay distribution. If duplicates keep rising, enlarging the window will not fix timestamp conflicts. Ingest counters indicate intake health, not query Count/Rate accuracy.

### 7.6. Discover Metric Names After Version Upgrades

~~~promql
{__name__=~"prometheus_(target_scrapes_sample_.*|tsdb_.*(duplicate|out_of_order|out_of_bound|too_old).*)"}
~~~

This is an exploratory query for self-metrics, not a long-term alert. On large systems, filter to the Prometheus self-scrape target or read `/metrics` directly to avoid expensive regex scans.

### 7.7. Log Messages and Context to Collect

~~~text
Error on ingesting samples with different value but same timestamp
Error on ingesting out-of-order samples
duplicate sample for timestamp
out of order sample
sample timestamp outside of allowed range
~~~

Exact wording and log levels vary by version and ingestion path. Always capture **`scrape_pool`, `target`, series labelset, `timestamp`, component, `num_dropped`, or HTTP response** if logged. Never grep a single phrase and guess the root cause.

### 7.8. Targets and Service Discovery API

~~~bash
curl -fsS 'http://prometheus-lab:9090/api/v1/targets?state=any'
~~~

Compare **`activeTargets`**, **`droppedTargets`**, **`labels`**, **`discoveredLabels`**, **`scrapeUrl`**, **`health`**, **`lastError`**, and **`lastScrape`**. Differing URLs do not guarantee distinct final labelsets; two scrape pools can converge on identical output labels.

Dropped targets lists may be truncated by config limits; empty does not prove zero targets were dropped.

### 7.9. Series API Only Displays Observed Identities

~~~bash
curl -fsSG 'http://prometheus-lab:9090/api/v1/series' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}'
~~~

A series **mixed by two sources** still appears as **a single labelset** in this API. The Series API cannot reconstruct rejected samples or track per-sample provenance. Raw exporters/logs are required to identify writers.

### 7.10. Inspect Freshness and Counter Resets

~~~promql
timestamp(http_requests_total{job="checkout"})
~~~

~~~promql
time() - timestamp(http_requests_total{job="checkout"})
~~~

~~~promql
resets(http_requests_total{job="checkout"}[30m])
~~~

A spike in `resets()` right after relabeling edits suggests merged Counters, though real process restarts also increment resets. Cross-reference `process_start_time_seconds`, deploy timestamps, and raw `/metrics` before concluding.

### 7.11. TSDB Status Shows Stats, Not Provenance

~~~bash
curl -fsS 'http://prometheus-lab:9090/api/v1/status/tsdb'
~~~

Returns series counts and label cardinality stats depending on version. A sudden drop in series count after `labeldrop` is a strong clue, yet **this API alone cannot tell which two writers merged**.

### 7.12. Do Not Treat `up=1` as Proof Every Sample Appended

Depending on scrape error handling per version, partial samples can fail while a target stays active. Even when `up` looks healthy, rising duplicate/out-of-order self-counters demand inspecting **sample loss and data fidelity**. Conversely, `up=0` does not automatically implicate timestamps: inspect Targets `lastError`.

## 8. Runbook: From Ingest Error to Root Cause

### 8.1. Rapid Triage Matrix

| Symptom | Primary suspect | Evidence |
|---|---|---|
| Duplicate timestamps right after relabel | Two writers sharing final labelset | Target labels, config, series log |
| OOO only at remote backend | HA multi-senders, queues, write relabel | Sender/receiver logs, replica labels |
| Too-old after Collector outage | Batch delayed past window | Observation vs arrival time |
| Out-of-bounds after migration | Epoch unit or clock error | Timestamps, NTP, max time |
| Counters zigzag silently with no logs | Two writers interleaving over time | Both raw `/metrics`, TSDB query |
| Only one metric family fails | Duplicates inside one exposition | Raw sample labels + timestamps |
| HA rates doubled | Missing replica dedup | Query backend and replica labels |
| Recording metric flips back and forth | Two rule groups sharing output labels | Recording rules, eval timestamps |
| OOO enabled yet duplicates rise | Same-time different-value | Duplicate counter |
| `up=1` yet some metrics missing | Partial rejection/filtering/wrong query | Scrape counters, metric relabel |

### 8.2. Step 1 — Pinpoint Where Failures Occur

~~~text
Incident time range (UTC):
Component and version:
  local Prometheus / remote receiver / OTLP / recording
Affected metric + full labels:
One rejected sample timestamp/value:
Last accepted timestamp/value:
Error string + source log + num_dropped:
Scrape target or remote sender:
Expected source inventory:
Business/dashboard impact:
~~~

Never change local TSDB config if errors happen solely on a remote backend with independent timing and dedup rules.

### 8.3. Step 2 — Confirm Whether Errors Are Still Climbing

Track **`increase`/`rate`** of self-counters over 5–10 minutes on the affected Prometheus instance. If logs only reflect historical errors that stopped after a rollback, pivot to measuring sample loss and preventing recurrence rather than raising OOO window for stale logs.

### 8.4. Step 3 — Locate Candidate Writers

- Scrape path: Active Targets, Scrape URL, `discoveredLabels`, final target labels.
- OTLP path: `service.name`, `service.instance.id`, resource attributes, Collector fan-out/retries.
- Remote path: sender replicas, `external_labels`, `write_relabel_configs`, backend tenant.
- Recording path: identical `record` name and output labels across two rule groups.

Compare the **complete final labelset**, not merely metric name and `job`. Distinct `replica=prom-a`/`replica=prom-b` labels prevent identity collisions, though un-deduplicated sums still double-count.

### 8.5. Step 4 — Inspect Raw Source `/metrics`

In an authorized environment:

~~~bash
curl -fsS 'http://checkout-a:9100/metrics'
curl -fsS 'http://checkout-b:9100/metrics'
~~~

Compare lines sharing metric names, labels, values, and optional timestamps. If duplicates appear within **one response**, fix the exporter. If raw labels differ while TSDB labels match, audit target/metric relabeling.

### 8.6. Step 5 — Build a UTC Timeline

~~~text
Writer A:
  observation timestamp, emitted timestamp, arrival time
Writer B:
  observation timestamp, emitted timestamp, arrival time
Receiver:
  previous accepted timestamp, rejected timestamp, TSDB.MaxTime
Config:
  OOO window, honor_timestamps, target identity
~~~

If new `T < accepted T` within a single legitimate stream, investigate late data/OOO. If two streams share an identity, fix labels first.

### 8.7. Step 6 — Audit Relabeling

| Label | Writer A raw | Writer B raw | Final |
|---|---|---|---|
| `__name__` | `requests_total` | `requests_total` | `requests_total` |
| `job` | `checkout` | `checkout` | `checkout` |
| `instance` | `pod-a` | `pod-b` | `checkout` |
| `cluster` | `east` | `east` | `east` |

Overwriting `instance` with a constant forces a collision. Review every **`labeldrop`, `labelkeep`, `replace`, and `write_relabel_configs`** edit as an identity transform, not just cosmetic naming.

### 8.8. Step 7 — Isolate Recording Rule Writers

If exporter metrics are clean yet a recording metric collides/flips, check for two rules sharing **`record`**, **output labels**, and **evaluation timestamps**. Do not blame network scraping when raw sources are spotless.

### 8.9. Step 8 — Quantify Lost Samples

Rejected samples do not magically reappear after fixing labels or enabling OOO windows. Record:

~~~text
Affected metrics/series and time range:
Rejected samples count and counter coverage:
Potentially interleaved samples without errors:
Dependency: recording/alerting/SLO/Grafana:
Is source data still available for replay?
Approved backfill path and safeguards:
~~~

Do not state an exact lost-sample figure based purely on rejection counters while **ignoring silently interleaved series**.

### 8.10. Step 9 — Deploy a Rollback-Safe Fix

~~~text
Root cause:
  relabel overwrites instance with common value
Fix:
  retain unique per-target instance
  add shared service label for aggregation
Validation:
  two distinct series and correct rates
Risk:
  historical bad series remains until retention expires
Rollback:
  reviewed config changes, not blind revert to bad identity
~~~

Fixing labelsets creates new series; dashboard/rule selectors may require corresponding updates.

### 8.11. Step 10 — Verify Across Multiple Scrape Intervals

1. Both writers maintain stable, distinct final identities.
2. Duplicate/OOO/too-old rejection counters stop rising unexpectedly.
3. Samples query cleanly at expected timestamps/labels.
4. Counter rates and histogram Counts/Sums show no spurious jumps.
5. Backend HA dedup avoids double-counting.
6. TSDB head series/memory remain bounded after label edits.
7. Alerting/recording rules and Grafana dashboards evaluate accurately.
8. Remote-write queues and receiver errors clear independently.

### 8.12. Step 11 — Classify the Incident

~~~text
CLASS:
  DUPLICATE_SAME_TIME_DIFFERENT_VALUE
  OUT_OF_ORDER
  TOO_OLD_OR_OUT_OF_BOUNDS
  LABEL_COLLISION_WITHOUT_REJECTION
  HA_DOUBLE_COUNT

LAYER:
  exporter, discovery, target_relabel, metric_relabel,
  recording_rules, collector, remote_write, receiver

CHANGE:
  timestamp fix, preserve labels, routing, backend HA dedup,
  bounded OOO, rollback, approved backfill
~~~

### 8.13. Step 12 — Avoid Destructive Actions

Never wipe TSDB/WAL, tamper with block files, run `delete_series`, or call `clean_tombstones` just to make ingest errors vanish. None of those stops two writers from emitting identical identities and all risk data loss. Any replay/backfill must follow approved tooling with prior duplicate/ordering tests.

### 8.14. Evidence-Sufficient Conclusion Statement

**Pass:** "Target relabeling overwrote `instance` on `pod-a` and `pod-b` with `checkout`, merging two exporters into one series. Scrape logs reported duplicate timestamps at 10:02 UTC; restoring distinct `instance` labels halted the rejection counter and stabilized rates."

**Fail:** "Prometheus broke so we bumped `out_of_order_time_window` from 0s to 30m."

## 9. Layer-Matched Remediation Patterns

### 9.1. Pattern A: Preserve Source Identity Across Scraped Exporters

**Do not** overwrite `instance` across targets of a service with one constant. **Let** Prometheus assign `instance` per target address while adding a separate label for grouping:

~~~yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    static_configs:
      - targets:
          - "checkout-a:9100"
          - "checkout-b:9100"
        labels:
          service: checkout
          environment: staging
~~~

Expected series identities:

~~~text
requests_total{service="checkout",instance="checkout-a:9100",job="checkout"}
requests_total{service="checkout",instance="checkout-b:9100",job="checkout"}
~~~

Never hardcode identical static `instance` labels on both. Real series also carry exporter labels like `method`, `route`, and `status`.

### 9.2. Pattern B: Do Not Strip Identity Labels in Metric Relabeling

A rule like:

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: 'pod_uid|request_id'
~~~

is safe **only when** remaining labels preserve semantic uniqueness. If `pod_uid` is the sole label separating two writers, dropping it creates collisions; inspect the full labelset context.

To curb cardinality without merging separate streams, normalize route labels cleanly in instrumentation, keep label values bounded, and avoid dynamic per-request values directly at the SDK/exporter.

### 9.3. Pattern C: Use `honor_labels` Only Under Explicit Contracts

~~~yaml
scrape_configs:
  - job_name: external-federation
    honor_labels: true
    static_configs:
      - targets: ["upstream-prometheus:9090"]
~~~

Federation rightly preserves source labels. Still, before enabling it, verify upstream `cluster`/`instance` labels differentiate series; otherwise attach meaningful scoped source labels.

For normal application scraping, default `honor_labels: false` protects target identity cleanly. Never flip it merely to hide `exported_instance` on a chart.

### 9.4. Pattern D: Handle Broken Exporter Explicit Timestamps

If an exporter serves stale or non-advancing explicit timestamps on live snapshots, prioritize **patching the exporter** to emit actual observation times or omit explicit timestamps altogether.

Only configure:

~~~yaml
honor_timestamps: false
~~~

for that job after confirming **observation timestamps are unnecessary** and testing freshness/alerting effects. This changes data semantics without altering label-based source separation.

### 9.5. Pattern E: Separate Remote-Write HA Replicas

Prometheus replica A:

~~~yaml
global:
  external_labels:
    cluster: production-east
    replica: prometheus-a
~~~

Prometheus replica B:

~~~yaml
global:
  external_labels:
    cluster: production-east
    replica: prometheus-b
~~~

`replica` values must differ while `cluster` stays stable. Configure backend HA deduplication per **your backend's docs** and verify queries do not double-count. Outbound `external_labels` do not fix local scrape target collisions within one Prometheus.

### 9.6. Pattern F: Keep Write Relabeling from Stripping HA Identity

Before deploying:

~~~yaml
write_relabel_configs:
  - action: labeldrop
    regex: 'replica|cluster'
~~~

prove the backend provides another authoritative deduplication mechanism. Otherwise two senders collide at the remote receiver. Retain required labels rather than stripping them merely to make series counts look smaller.

### 9.7. Pattern G: OTLP Resource Attributes

When ingesting OTLP into Prometheus, service/resource names and instance identifiers must translate consistently. Illustrative config **for supporting versions only**:

~~~yaml
otlp:
  promote_resource_attributes:
    - service.name
    - service.instance.id
    - k8s.cluster.name
    - k8s.namespace.name
~~~

Promoting attributes increases cardinality. Verify **actual labels produced** post-OTel translation alongside job/instance mapping rules; do not assume all resource attributes promote automatically. If two collectors map identical telemetry to different labelsets, double-counting happens; if both lose `instance`, collisions happen.

### 9.8. Pattern H: Prevent Two Recording Rules Writing Identical Outputs

Instead of:

~~~yaml
groups:
  - name: group-a
    rules:
      - record: service:requests:rate5m
        expr: vector(1)
  - name: group-b
    rules:
      - record: service:requests:rate5m
        expr: vector(2)
~~~

define **two distinct metric names** when measuring two signals, or consolidate into **one single recording rule**. Run **`promtool check rules`** and **`promtool test rules`** to protect names, labels, and query behavior.

### 9.9. Pattern I: Bounded OOO at the Right Receiver

Only after ruling out identity collisions and confirming legitimate late data:

~~~yaml
storage:
  tsdb:
    out_of_order_time_window: 5m
~~~

Document in a change record why 5m was chosen, max observed delay, accepted/rejected metrics, TSDB CPU/RAM/disk budget, and rollback plan. Never enlarge windows indefinitely; never add this setting on a **remote-write sender** when the error happens on a **remote receiver**.

### 9.10. Match Remediation to Root Cause

| Root cause | Right fix | Common wrong fix |
|---|---|---|
| Two targets, identical labels | Restore distinct `instance`/source label | Increase timeout or offset scrapes |
| Exporter fixed timestamp | Fix timestamp in exporter | Add random label per sample |
| Legitimate late batches | Ordered routing + bounded window | Drop all timestamps unreviewed |
| Multiple OTLP collectors fan-in | Sticky routing/dedup/temporality policy | Blindly set 30m window and ignore |
| HA remote replica collision | Unique external `replica` labels + backend HA policy | Drop `replica` in write relabel |
| HA double-counting | Backend query/ingest dedup | Sum all replicas |
| Recording rules identical outputs | Single owner or distinct metric names | Stagger evaluation ticks to dodge overlap |
| Wrong epoch unit | Fix converter/source | Shift `time()` in Grafana |
| Too-old beyond retention | Evaluate authorized replay/backfill path | Wipe TSDB to "reset" |

## 10. Alerting on Ingest Errors and Monitoring Data Integrity

### 10.1. Illustrative Alert Rules Config

The Counters below are **Prometheus self-metrics**, applicable only when Prometheus scrapes its own metrics endpoint. `job`/`instance` labels in these rules identify the **Prometheus self target**, not the colliding exporter.

~~~yaml
groups:
  - name: prometheus-ingestion-integrity
    interval: 30s
    rules:
      - alert: PrometheusScrapeDuplicateTimestamps
        expr: |
          rate(
            prometheus_target_scrapes_sample_duplicate_timestamp_total[5m]
          ) > 0
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Prometheus is rejecting conflicting duplicate timestamps"
          description: "Inspect scrape manager logs and target labels; avoid blindly raising OOO window."

      - alert: PrometheusScrapeOutOfOrderSamples
        expr: |
          rate(
            prometheus_target_scrapes_sample_out_of_order_total[5m]
          ) > 0
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Prometheus scrape has out-of-order rejected samples"
          description: "Check exporter explicit timestamps, label collisions and current TSDB policy."

      - alert: PrometheusTsdbTooOldSamples
        expr: |
          rate(
            prometheus_tsdb_too_old_samples_total[5m]
          ) > 0
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "TSDB rejected samples older than its OOO window"
          description: "Inspect sample timestamps, batch age, receiver window and TSDB.MaxTime."
~~~

These example rules are **not pre-loaded into Prometheus**. Validate syntax and alert evaluation against your version, setting appropriate severity and routing. When TSDB OOO support is off, `too_old` counters may stay flat while out-of-order rejections climb.

### 10.2. Do Not Confuse Error Counters with Per-Target Alerts

~~~promql
rate(prometheus_target_scrapes_sample_duplicate_timestamp_total[5m])
~~~

tracks errors inside the scrape manager without carrying the offending target's labels. Annotations should report **server ingestion is rejecting samples** with links to runbooks/logs, avoiding displaying the Prometheus self target as the broken exporter.

### 10.3. Grafana Dashboard Panels for TSDB Ingestion Errors

| Panel | Query/signal | Limitation |
|---|---|---|
| Duplicate at scrape | `rate(prometheus_target_scrapes_sample_duplicate_timestamp_total[5m])` | Lacks per-source provenance |
| OOO rejected at scrape | `rate(prometheus_target_scrapes_sample_out_of_order_total[5m])` | Does not show accepted OOO |
| TSDB too old | `rate(prometheus_tsdb_too_old_samples_total[5m])` | Mostly relevant when OOO is enabled |
| Accepted OOO | `rate(prometheus_tsdb_head_out_of_order_samples_appended_total[5m])` | Acceptance does not prove semantic correctness |
| TSDB head series | `prometheus_tsdb_head_series` | Falling series count can signal collisions/drops |
| Latest sample age | `time() - timestamp(metric)` | Does not detect wholly missing series |
| Counter resets | `resets(counter[30m])` | Legitimate restarts increment too |
| Backend send failures | Remote write sender/receiver self-metrics | Names vary by backend/version |

### 10.4. Base Thresholds on Business Risk

One rejected sample in 5 minutes rarely warrants paging, yet drops on an SLO-critical Counter may matter deeply. Tune `for`, severity, and grouping by rate, error budget, and backup sources. Never page every shard identically on one global threshold.

### 10.5. Alerting When Self-Metrics Stop

A crashed Prometheus process stops exposing its ingest Counters. Rules evaluated solely inside that instance cannot reliably report its own failure. Use an **external monitor or Prometheus replica in an independent failure domain** and test notification routing.

### 10.6. Measuring Self-Monitoring Coverage

~~~promql
up{job="prometheus-self"}
~~~

~~~promql
absent(up{job="prometheus-self"})
~~~

These expressions work when another Prometheus evaluates them or local queries still run. A local self-alert inside a dead process never fires; never confuse **absence logic** with real HA.

### 10.7. Verify Data Quality After Fixes

Seeing "zero rejected samples" is insufficient. For a previously merged Counter, compare:

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

against the sum of rates across **two distinct per-instance series** and real traffic in logs/load tests. If double-counting persists, the backend may store un-deduplicated HA replicas. If rates still spike from false resets, watch for merged historical ranges spanning the label cutover.

### 10.8. Avoid Directly Summing HA Replica Counters

When two Prometheus replicas scrape one exporter, raw backend storage contains two copies. **`sum without(replica)`** double-counts instead of performing HA dedup. Rely on backend dedup or select a designated canonical replica.

Conversely, for **two app replicas handling distinct workloads**, summing their rates is required and must never be HA-deduplicated. Always verify whether two sources observe **the same events** or **disjoint events**.

### 10.9. Silent Collisions Cannot Be Caught by One Simple PromQL Rule

When two sources share labelsets at staggered timestamps, TSDB merges them into a single series. PromQL **has no provenance** to split A and B back apart. Alerts watching `resets`, variance, or abrupt jumps are merely **heuristics** requiring corroboration from source labels and configs.

Prevention demands reviewing relabel transforms and name/label contracts at deploy time, not relying purely on runtime counters.

### 10.10. Useful Validation Acceptance SLO

~~~text
For critical metrics:
  0 unexpected rejected duplicate samples during 30m validation
  0 unexpected OOO/too-old rejected samples during 30m validation
  Correct final identity for every expected writer
  Query population matches expected sources
  Rate/Histogram Count consistent with known traffic
  HA dedup verified at backend and Grafana
  No unbounded increase in TSDB head series
~~~

This is an **example checklist** for staging/validation; production targets vary with accepted lateness policies and business priorities. Never force one template onto every pipeline.

## 11. Lab: Simulating Collisions, Ordering, and Identifying Misconceptions

### 11.1. Lab Scope

All data and hostnames here are **hypothetical**. You can work through these problems manually without cluster access. If testing on live Prometheus, use only authorized lab environments; **never push duplicate, stale, or future-dated test samples into production** or open unauthenticated remote-write receivers just to experiment.

### 11.2. Dataset S for Basic Scenarios

~~~text
Series S:
  requests_total{job="checkout",instance="a"}

Samples arrive in order:
  1) T=1000ms, V=10
  2) T=2000ms, V=20
  3) T=2000ms, V=20
  4) T=2000ms, V=30
  5) T=1500ms, V=15
  6) T=3000ms, V=35

OOO window: disabled
~~~

### 11.3. Exercise A — Samples 1 and 2

**Question:** Are the first two samples valid?

**Answer:** Normally yes. Same identity, timestamps increase 1000→2000ms; Counter 10→20 is monotonic.

### 11.4. Exercise B — Sample 3

**Question:** Sample 3 has T=2000ms, V=20 matching sample 2 completely. Does it automatically trigger a conflicting-value error?

**Answer:** No. Same-time same-value can be treated as a benign no-op duplicate regarding value; no second point is added at that timestamp. Still investigate why retries/duplicates happen repeatedly.

### 11.5. Exercise C — Sample 4

**Question:** Sample 4 has T=2000ms, V=30, differing from accepted sample 2. Which error is this?

**Answer:** **Duplicate timestamp with different value**. TSDB neither sums 20+30 nor stores two distinct values at T=2000ms in the same series.

### 11.6. Exercise D — Sample 5

**Question:** T=1500ms arrives after T=2000ms. Which error is this with OOO disabled?

**Answer:** **Out-of-order**. Timestamps do not match, yet timestamp moves backward relative to already appended data.

### 11.7. Exercise E — Sample 6

**Question:** After those rejected points, can T=3000ms, V=35 append normally?

**Answer:** Yes, provided it passes remaining validations; its timestamp exceeds 2000ms. Prior rejected samples do not permanently block future valid timestamps.

### 11.8. Exercise F — Matching Log Message

**Question:** Logs show "Error on ingesting samples with different value but same timestamp". Does that point to sample 4 or sample 5?

**Answer:** Sample 4. Sample 5 is out-of-order, not same timestamp.

### 11.9. Exercise G — Two Sources Mixing Silently Without Errors

~~~text
Final labelset S is identical for A and B
A: T=00s, V=100
B: T=05s, V=800
A: T=10s, V=110
B: T=15s, V=810
~~~

**Question:** Will duplicate or out-of-order errors definitely appear?

**Answer:** No, because timestamps strictly increase. Yet two Counters merged; request rates and reset counts break completely. Fix labels/ownership even when rejection counters read zero.

### 11.10. Exercise H — `instance` Labels Protecting Two Sources

~~~text
A: requests_total{job="checkout",instance="pod-a"} 100
B: requests_total{job="checkout",instance="pod-b"} 800
~~~

**Answer:** Two distinct series; sum rates across instances for total traffic. If both are HA replicas mirroring the exact same workload, distinguish them from Pods serving independent traffic.

### 11.11. Exercise I — Target Relabeling Causing Collisions

~~~yaml
relabel_configs:
  - action: replace
    target_label: instance
    replacement: checkout
~~~

**Question:** Why is this risky for Pods A and B?

**Answer:** Collapses differing `instance` labels into one constant, potentially colliding all metrics post-relabeling. Fix: retain unique `instance` and add a shared `service` label.

### 11.12. Exercise J — `honor_labels=false`

Exporter exposes:

~~~text
requests_total{job="custom",instance="inside-app"} 10
~~~

Target carries `job="checkout"`, `instance="pod-a:9100"` with `honor_labels=false`.

**Answer:** Prometheus keeps target `job`/`instance`; exporter values become `exported_job`/`exported_instance` to preserve them, leaving target `job`/`instance` in final identity. Do not confuse these with labels added later in metric relabeling.

### 11.13. Exercise K — `honor_labels=true`

Same scenario as Exercise J with `honor_labels=true`:

**Answer:** On conflict, exporter `job`/`instance` win and conflicting target labels drop. If multiple exporters emit `job="custom", instance="inside-app"`, collisions occur. Enable only under clear contracts like federation after validating final identity.

### 11.14. Exercise L — Metric Relabeling Dropping Pod Labels

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: 'pod|instance'
~~~

**Answer:** Can merge series from multiple Pods that differed solely by `pod`/`instance`. `up` is unaffected by `metric_relabel_configs`, so `up=1` does not verify business metrics stayed unmerged.

### 11.15. Exercise M — Two Scrape Pools on One Exporter

~~~text
job=checkout-static, instance=exporter:9100
job=checkout-k8s,    instance=exporter:9100
~~~

**Answer:** Distinct `job` labels yield two separate series without TSDB collision. Still, summing all jobs double-counts one workload; normalizing both to the same `job` triggers collisions.

### 11.16. Exercise N — Local vs Remote External Labels

Prometheus A/B both scrape one exporter using `external_labels` `replica=prom-a`/`prom-b`.

**Answer:** External labels separate streams externally unless overridden/dropped, without separating local scrape targets inside one server. Backend HA dedup is needed if querying across A and B.

### 11.17. Exercise O — Remote Write Dropping `replica`

~~~yaml
write_relabel_configs:
  - action: labeldrop
    regex: replica
~~~

**Answer:** Merges two HA replica streams at the receiver, causing OOO/duplicates. Never treat this as safe deduplication.

### 11.18. Exercise P — Duplicate HA Aggregation

Two replicas record Counters showing 100 req/s from one exporter, carrying distinct `replica` labels.

**Answer:** Summing both without dedup reports 200 req/s. Apply contract-based backend dedup or pick a canonical replica; never drop labels arbitrarily pre-ingest.

### 11.19. Exercise Q — OOO Window Boundary

Assume `TSDB.MaxTime=12:00:00` and `window=5m`:

~~~text
Sample 11:58:00 → inside window
Sample 11:55:00 → exact boundary
Sample 11:54:59 → before window
~~~

**Answer:** The first two may be accepted if non-conflicting and valid; the last is too-old. Window evaluates against `MaxTime`, not merely query wall-clock time.

### 11.20. Exercise R — Duplicate Inside OOO Window

T=11:58 falls inside the window, yet TSDB already holds value 10 at that timestamp and the new sample has value 99.

**Answer:** **Same-timestamp conflicting duplicate** is still rejected. An OOO window does not permit storing multiple values at one timestamp.

### 11.21. Exercise S — Do Not Enable 30m Unconditionally

OTLP docs illustrate 30m, yet your Collector batching lag is only 20s. Must you pick 30m?

**Answer:** No. Size the window from observed delay distribution, risk, TSDB budget, and backend support; if source labels collide, fix identity first.

### 11.22. Exercise T — Timestamp Conversion

~~~text
Unix seconds = 1730000000
Milliseconds = 1730000000000
Nanoseconds  = 1730000000000000000
~~~

**Answer:** All represent roughly the same instant in different units; mixing up fields triggers out-of-bounds rejections. OTLP `TimeUnixNano` is not Prometheus text exposition milliseconds.

### 11.23. Exercise U — Delayed Collector Batch

Two points on the same labelset carry observation times 12:00:10 and 12:00:05; 12:00:10 reaches the receiver first.

**Answer:** Point 12:00:05 is late/out-of-order despite arriving monotonically. For valid historical data, use ordered routing or a bounded OOO window; do not rewrite it to t=12:00:11 just to append unless explicitly changing semantics.

### 11.24. Exercise V — Two Recording Rules Sharing One Metric

One group records `service:requests:rate5m=1`, another records the same name/labels as 2.

**Answer:** Risk of same-time conflict or silent interleaving. Each recording metric requires one owner/definition; fix by consolidating or renaming cleanly per semantics.

### 11.25. Exercise W — Which Self-Metric Tracks Scrape Duplicates?

**Answer:** **`prometheus_target_scrapes_sample_duplicate_timestamp_total`**. It is a scrape-manager Counter without offending target labels by default. Check logs for `scrape_pool`/`target`.

### 11.26. Exercise X — Accepted OOO vs Rejected Too-Old

**Answer:** **`prometheus_tsdb_head_out_of_order_samples_appended_total`** counts appended OOO samples; **`prometheus_tsdb_too_old_samples_total`** counts samples rejected as too old under OOO mode. Inspect both alongside duplicate counters on your exact version.

### 11.27. Exercise Y — Querying Freshness

~~~promql
time() - timestamp(requests_total{job="checkout"})
~~~

**Answer:** Measures age of the selected sample at evaluation time, reveals nothing about which writer emitted it if merged, and goes empty once stale.

### 11.28. Exercise Z — Series API and Multiple Sources

**Question:** `/api/v1/series` returns one labelset. Does that prove only one exporter is emitting?

**Answer:** No. Two exporters sharing final labels still collapse to one series identity; check Targets, raw `/metrics`, logs, and label transforms to establish provenance.

### 11.29. Exercise AA — Counter Resets

**Question:** `resets(requests_total[30m])` jumped after relabeling edits. Is a collision guaranteed?

**Answer:** No. Real process restarts also raise resets. Correlate `process_start_time_seconds`, deployments, timestamp sequences, and raw metrics.

### 11.30. Exercise AB — Accepted Does Not Mean Correct Data

**Question:** After enabling OOO, rejected OOO dropped to 0, yet p95/request rates look wrong. Can we declare victory?

**Answer:** No. Widening the window may admit mislabeled sources; validate series identities, Count/Sum, aggregations, and dedup.

### 11.31. Exercise AC — Tracing Origin from HTTP 400

Remote-write receiver returns 400 `duplicate sample for timestamp` while the sender scrapes locally without error.

**Answer:** Inspect final remote labels, `write_relabel_configs`, `external_labels`, HA sender overlap, and receiver logs; local `up=1` does not guarantee backend ingest succeeds.

### 11.32. Exercise AD — When Is Replay/Backfill Allowed?

Samples were rejected during an incident while source history remains stored. Can you immediately push them straight to production?

**Answer:** No. Replay/backfill demands officially supported tooling accounting for retention, timestamps, collisions, and idempotency, with approvals, backups/rollback, and staging tests.

### 11.33. Lab Report Template

~~~text
LAB:
  Source identity A/B:
  Final labelset after transformations:
  Input timestamp/value sequence:
  OOO window and TSDB.MaxTime:
  Expected accepts, rejects and reason:
  Self metric and log evidence:
  Raw source comparison:
  Query result/Counter resets:
  Proposed fix and affected labels:
  Acceptance and rollback:
  PASS / CONDITIONAL / FAIL / NOT RUN:
~~~

Learners must pinpoint the **correct fault layer**, rather than reading an error string and blindly tuning one parameter.

## 12. Case Studies: Similar Symptoms, Different Fixes

### 12.1. Case A — Target Relabeling Forces Two Sources Into One Identity

**Context:** Applications `checkout-a` and `checkout-b` both expose `requests_total`. Initially they had separate `instance` labels, until a commit replaced all `instance` labels with constant `checkout` to shorten Grafana legends.

| Time UTC | Event | Sign |
|---|---|---|
| 09:00 | A/B have distinct instances | Two valid Counter series |
| 09:15 | Relabel config reloaded | Identical `instance="checkout"` |
| 09:16 | Two nearby scrapes | Duplicate timestamp conflicts |
| 09:17 | Two staggered scrapes | Counter zigzags without errors logged |
| 09:20 | Rate alert spikes | Spurious resets from mixed sources |
| 09:25 | Distinct instances restored | Clean new series created, errors stop |

**Root cause:** Final labels from two exporters collapsed into one TSDB identity. **Fix:** Preserve `instance` and add a `service` label for grouping. Previously mixed historical data remains until retention expires rather than auto-healing on label edits.

**Do not fix by:** Increasing OOO window or staggering scrape offsets to dodge timestamp alignment.

### 12.2. Case B — Delayed Batch with Valid Identity

An SDK emits proper resource identity and `TimeUnixNano`. A Collector retries one delayed batch:

~~~text
12:00:00 Receiver accepts S @12:00:00
12:04:00 Receiver accepts S @12:04:00
12:04:20 Old batch arrives with S @12:02:00
~~~

No competing writer exists; sample `T12:02` belongs to the same stream yet arrives after `T12:04`. With a 0s OOO window it fails. With a bounded window covering the lag, TSDB accepts it.

**Remediation:** Check routing/queues/retries first; if late delivery is legitimate, measure max delay to choose a minimal window, tracking accepted OOO/too-old and resource overhead.

### 12.3. Case C — HA Replicas Sharing External Labels Over `remote_write`

Two Prometheus replicas A/B both scrape exporter E and remote-write to backend C. Due to copy-paste, both stamp:

~~~text
cluster="east"
replica="same"
job="node"
instance="n1:9100"
~~~

Locally A and B never conflict since each owns its own TSDB. At backend C, both senders write one series; timestamps collide or arrive out of order. C rejects batches and dashboards break.

**Remediation:** Assign unique outbound `replica` labels and explicit backend HA dedup. Adding unique `replica` labels without query dedup leaves HA duplicates **double-counting** on aggregations.

### 12.4. Case D — Recording Rule Collisions Without Scraping

~~~yaml
groups:
  - name: frontend
    rules:
      - record: service:error_rate5m
        expr: vector(0.01)
  - name: backend
    rules:
      - record: service:error_rate5m
        expr: vector(0.15)
~~~

If the two groups evaluate at staggered ticks, one series flips 0.01→0.15 with zero rejections. **Fix:** Enforce single ownership per recording metric name/label contract, or rename semantically; unit-test rule outputs.

### 12.5. Comparing the Cases

| Case | Issue | Need OOO window? | Priority fix |
|---|---|---|---|
| A | Target label collision | No | Restore source identity |
| B | Legitimate late batch | Possibly | Ordered routing, bounded window |
| C | HA remote identity collision | Not primary fix | Unique replicas + HA dedup |
| D | Duplicate recording outputs | No | Owner/unique rule outputs |

Symptoms like "Grafana spikes and some samples rejected" never reveal the fault layer alone. Full labels, timestamps, and counters are needed to separate them.

## 13. Testing and Safe Rollout Plan

### 13.1. Config Validation Differs from Ingestion Validation

~~~bash
promtool check config prometheus.yml
promtool check rules rules.yml
promtool test rules rules_test.yml
~~~

These **illustrative** commands run in an authorized repo/test workspace. Syntax/rule unit tests do not catch identity collisions across scrape sources or actual TSDB append behavior.

### 13.2. Validate Lab Exporter Exposition

Where supported by `promtool` version:

~~~bash
curl -fsS 'http://exporter-lab:9100/metrics' | promtool check metrics
~~~

Spots exposition/metric design issues, yet **does not simulate target relabeling** or compare two endpoints for final labelset collisions. Run a separate final-label check.

### 13.3. Two-Source Contract

~~~text
Source A:
  job=checkout, instance=a, requests_total=100
Source B:
  job=checkout, instance=b, requests_total=200
Expected:
  two distinct TSDB series
  sum=300 only if A/B count disjoint events
~~~

If A and B are HA replicas observing identical events, summing to 300 is wrong; apply backend dedup or pick one canonical source per policy.

### 13.4. Test OOO Boundaries in Isolation

~~~text
TSDB.MaxTime=12:00:00, window=5m
T=11:58:00 → potentially accepted (within window)
T=11:54:59 → too old
T=11:58:00 already exists but new value differs → conflict
~~~

Never inject synthetic bad timestamps into production. Tests must verify counters, stored samples, and queries—not just HTTP status codes.

### 13.5. Test Collisions That Emit No Rejections

In dedicated staging, simulate two sources sharing identity with staggered monotonically increasing timestamps. Tooling/review must detect **non-unique final identities** via config/inventory audits rather than relying on duplicate rejection counters. This is the single most critical test against silent data corruption.

### 13.6. Automated Review for Risky Label Changes

- Does any action `replace` `instance` with a constant?
- Does any `labeldrop`/`labelkeep` touch `instance`, `pod`, `cluster`, `replica`, or `source`?
- Do two scrape jobs target the same endpoint unintentionally?
- Do two recording rules share an output name and label dimensions?
- Does the OTLP translator preserve complete source identity?
- Does `write_relabel_configs` strip HA dedup labels?
- Were final labelsets verified across at least two sources post-transform?

Static checks flag risks; reviewers still need to understand data semantics and ownership.

### 13.7. Post-Fix PASS Criteria

~~~text
SOURCES:
  Known expected writers and per-source identity
  Stable distinct final labelsets
  Bounded cardinality

INGEST:
  No unexpected duplicate/OOO/too-old rejects
  Legitimate late samples accepted within policy
  Correct timestamp units and observation times

QUERY:
  Rates/Count/Sum agree with source population
  No interleaving and no HA double-count
  Recording/alert rules still correct

OPERATIONS:
  Logs/counters monitored
  Version/config change documented
  Safe rollback available
  No unauthorized data deletion or replay
~~~

### 13.8. Canary Before Broad Rollout

Apply relabel edits in staging or a single shard first, watch multiple scrape intervals, and compare queries. For OTLP/remote-write changes, watch retry queues; rolling back can flush queued data carrying **old labels** after new series already appeared. Plan label cutovers and verify historical queries afterward.

### 13.9. Rollback Cannot Mean Returning to Broken Identity

When fixing a collision via unique `instance` labels, rolling back to the colliding config is unacceptable; maintain a safe fallback config instead. If an OOO window induces memory pressure and must return to 0, legitimate late data will fail again unless the upstream delay source is resolved simultaneously.

### 13.10. Define Explicit Ownership

~~~text
Metric name and semantic:
Source process/exporter/SDK:
Labels required for series identity:
Labels used only for aggregation:
Scrape job and target relabel:
Metric/write relabel:
Remote backend tenant + HA dedup policy:
Maximum expected lateness:
Owner and runbook link:
~~~

Store this contract in change workflows so one team cannot strip an identity label to trim cardinality while another team depends on that metric for SLOs.

## 14. Acceptance Checklists and References

### 14.1. Series Identity Verification Checklist

- [ ] Recorded complete **`__name__` and all label pairs** of an affected sample?
- [ ] Determined the actual number of emitting sources, not only series counts in TSDB?
- [ ] Compared labels before/after **target relabeling**?
- [ ] Compared labels before/after **metric relabeling**?
- [ ] If using remote write, compared labels after **`external_labels`** and **`write_relabel_configs`**?
- [ ] Audited exporter **`job`/`instance`** labels under `honor_labels`?
- [ ] Confirmed no action overwrites `instance` across multiple targets with a constant?
- [ ] Confirmed no `labeldrop`/`labelkeep` strips mandatory identity?
- [ ] Distinguished HA replicas with **shared observations** from app replicas with **disjoint observations**?
- [ ] Avoided adding `request_id`/random/timestamp labels to dodge duplicates (preventing cardinality explosion)?
- [ ] Assigned unique name/label/owner contracts to recording metrics?
- [ ] Checked for staggered multi-writer interleaving occurring **without rejection logs**?

### 14.2. Timestamps Checklist

- [ ] Recorded sample timestamp, arrival time, and TSDB last accepted/`MaxTime`?
- [ ] Verified UTC timestamps and exact protocol units (seconds/milliseconds/nanoseconds)?
- [ ] Evaluated whether live-scrape exporters truly need explicit timestamps?
- [ ] Set `honor_timestamps` intentionally rather than toggling `false` to mask collisions?
- [ ] Verified clock/NTP/TSDB retention on out-of-bounds failures?
- [ ] Distinguished same-timestamp same-value from differing-value conflicts?
- [ ] Distinguished out-of-order from too-old/out-of-bounds?
- [ ] Measured batch/queue/retry delay in OTLP/remote-write flows?
- [ ] Evaluated impact of `start_timestamp`, native histograms, or feature gates where relevant?
- [ ] Sized the OOO window from observed delay rather than copying 30m blindly?
- [ ] Avoided treating OOO window as a fix for same-timestamp conflicts?

### 14.3. Prometheus and Remote Storage Checklist

- [ ] Isolated the fault to **local TSDB**, OTLP receiver, or **remote receiver backend**?
- [ ] Read scrape-manager duplicate/out-of-order/out-of-bounds counters on Prometheus self targets?
- [ ] Read TSDB duplicate/OOO/too-old and accepted OOO counters where available?
- [ ] Captured `scrape_pool`, `target`, timestamp, series labels, or sender IDs from logs?
- [ ] Checked Targets API/Service Discovery including post-relabel labelsets?
- [ ] Avoided inferring source provenance solely from `/api/v1/series`?
- [ ] Inspected remote-write sender/receiver 4xx/retries/backlogs?
- [ ] Verified HA Prometheus pairs carry distinct outbound `replica` labels when needed?
- [ ] Confirmed backend dedup configuration and query semantics per vendor/version?
- [ ] Confirmed `replica`/`cluster` are not dropped in `write_relabel` without an authoritative backend dedup contract?
- [ ] Verified multi-replica queries do not double-count?
- [ ] Avoided mistaking zero rejected samples for zero label collisions?

### 14.4. Data Quality and Safety Checklist

- [ ] Verified Counter rates/resets pre/post-fix match source semantics?
- [ ] Confirmed Histogram Counts/Sums/bucket distributions are unmixed across sources?
- [ ] Verified Grafana/query selectors preserve critical labels and avoid cross-tenant sums?
- [ ] Measured cardinality, TSDB head series, and memory after adding distinguishing labels?
- [ ] Quantified prior merged/rejected windows and real business impact?
- [ ] Avoided assuming rejected samples auto-recover on config reload?
- [ ] Maintained an approved backfill/replay plan if historical recovery is required?
- [ ] Verified behavior over multiple scrape intervals rather than one `up=1` tick?
- [ ] Confirmed alert rules query the affected Prometheus instance's self-metrics properly?
- [ ] Maintained independent monitoring if Prometheus fails to self-evaluate alerts?
- [ ] Refrained from wiping TSDB/WAL or invoking admin delete APIs to hide errors?
- [ ] Prepared safe rollback/canary plans and change records?

### 14.5. Quick Disambiguation Reference Table

| Observation | Valid conclusion | Still unproven |
|---|---|---|
| Duplicate timestamp rejected | Same series+timestamp has conflict | Which two sources caused it |
| OOO rejected | Sample timestamp moved backward on same series | Every late sample is invalid data |
| Too-old rejected | Outside allowed OOO window/bounds | Window should be raised to 30m |
| Zero ingest errors | No rejections logged | No silent label collision exists |
| `up=1` | Scrape currently succeeds | All business metrics are accurate |
| Two distinct `replica` labels | Two separate remote series | Backend deduplicates queries |
| Head series dropped | Active series count decreased | Cardinality fell legitimately |
| Counter resets climbed | Decreases detected on Counter | Definitely a label collision |
| Accepted OOO climbed | TSDB accepts more late samples | Source/identity is valid |
| Fresh sample age looks good | At least one recent sample exists | Every source stream is persisted |

### 14.6. Investigation Report Template

~~~text
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
TOPIC: Duplicate Timestamps, Out-of-Order Samples, and Label Collisions Across Multiple Sources

INCIDENT:
  Start/end UTC:
  Local Prometheus or remote backend:
  Component/version:
  Scrape job/target or sender:
  Metric name, full labelset:
  Original source count and ownership:

SAMPLES:
  Last accepted timestamp/value:
  Rejected timestamp/value:
  Timestamp units:
  Arrival time / batch lag:
  OOO window and TSDB.MaxTime:
  Error class and log line:

LABEL TRANSFORMATIONS:
  Target labels before/after:
  honor_labels / honor_timestamps:
  Metric relabel:
  External labels/write relabel:
  OTLP resource mapping:
  HA dedup policy:

EVIDENCE:
  Scrape manager error counters:
  TSDB accepted/rejected counters:
  Raw source exposition:
  Targets API:
  Query and rate/reset behavior:
  Affected labels/time ranges:
  Business impact:

ACTION:
  Root cause:
  Fix:
  Validation window:
  Before/after comparison:
  Rollback and owner:
  Remaining historical gaps:
  PASS / CONDITIONAL / FAIL:
~~~

**Only conclude PASS** with evidence proving per-writer labelsets, timestamp behavior, ingestion acceptance, and query accuracy. If rejections dropped to zero without ruling out silent collisions/double-counting, mark **CONDITIONAL**.

### 14.7. Official Prometheus Documentation

1. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): metric names, label pairs, and time-series identity.
2. [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `job`/`instance` labels on scrape targets.
3. [Prometheus — Configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `honor_labels`, `honor_timestamps`, relabeling, `external_labels`, `write_relabel`, and `out_of_order_time_window`.
4. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): Targets API, Series API, TSDB status, query/query_range, and read-only diagnostics.
5. [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB, WAL, retention, and remote storage integration.
6. [Prometheus — OpenTelemetry guide](https://prometheus.io/docs/guides/opentelemetry/): Collector batching, multiple replicas, OTLP receiver, OOO ingestion, and resource labels.
7. [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): sample ordering, sharding, and transport.
8. [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): protocol evolution and receiver capability.
9. [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL queues, retries, and backlogs.
10. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): series selectors, timestamps, staleness, and lookback.
11. [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `timestamp`, `time`, `rate`, `resets`, and aggregation diagnostics.
12. [Prometheus — Relabeling documentation](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): `labeldrop`/`labelkeep`/`replace` semantics and special labels.
13. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule group intervals, recording metric names, and labels.
14. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert expressions, `for`, labels, and annotations.
15. [Prometheus — Rule unit testing](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): deterministic test cases for recording/alerting outputs.
16. [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): TSDB/start-timestamp features carrying ordering requirements.
17. [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/): preserving source metric labels when scraping upstream Prometheus.

### 14.8. Prometheus Source Code and Deep-Dive Analyses

18. [Prometheus source — scrape/metrics.go](https://github.com/prometheus/prometheus/blob/main/scrape/metrics.go): rejected-sample Counter names in scrape manager.
19. [Prometheus source — tsdb/head.go](https://github.com/prometheus/prometheus/blob/main/tsdb/head.go): head-series, duplicate, out-of-order, too-old, and accepted OOO self-metrics.
20. [Prometheus source — remote write handler](https://github.com/prometheus/prometheus/blob/main/storage/remote/write_handler.go): Append error handling on remote-write receivers.
21. [PromLabs — Understanding duplicate samples and out-of-order timestamp errors](https://promlabs.com/blog/2022/12/15/understanding-duplicate-samples-and-out-of-order-timestamp-errors-in-prometheus/): Julius Volz's analysis of conflicts across targets, recording rules, same timestamps, and silent interleaving.
22. [OpenTelemetry — Metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): `TimeUnixNano`, source identity/resource attributes, and temporality.
23. [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): backend/datasource querying in Grafana deployments.

**Version note:** Self-metric names, TSDB error categories, OOO window implementation, and Remote Write/native histogram details vary across versions and backends. Links to **`main`** source reflect current code rather than older releases. When investigating live incidents, inspect the running server/receiver version, verify `/metrics` on that exact process, and consult matching version tags.

**Conclusion:** Duplicate timestamps, out-of-order samples, and label collisions can only be solved accurately by establishing **who the writer is, what the final time-series identity is, which timestamp is used, and which rule made TSDB accept or reject the sample**. Enabling `out_of_order_time_window` helps legitimate late data yet **never resolves same-timestamp conflicting values or two sources missing distinguishing labels**. Conversely, preserving `replica` labels stops backend collisions while still needing HA dedup to prevent double-counting. Strong operational discipline combines **logs, scrape/TSDB counters, Targets and APIs, raw source samples, and PromQL sanity checks**, fixing the exact layer and verifying across multiple cycles with explicit rollback plans.
