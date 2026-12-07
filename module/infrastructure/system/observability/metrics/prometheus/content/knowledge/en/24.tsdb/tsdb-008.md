# Out-of-Order Data and the Configurable Late-Sample Ingestion Window

## 1. Problem: A Sample Arriving Later Does Not Always Carry a Newer Timestamp

In the **TSDB** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus collects time-series data from scrapes, service discovery, exporters, recording rules, and other ingestion paths. Each sample has a **labelset identifying the time series**, a **timestamp**, and a **value**. Normally, samples of a given series are written in **strictly increasing timestamp order**. However, network delays, OTLP queues, batch processing, multi-replica collectors, manually attached timestamps, or replays can deliver data **late and out of order**.

Suppose series:

```text
lab_temperature_celsius{cluster="lab",sensor="room-a"}
```

receives:

| Arrival order **at TSDB** | Sample timestamp | Value | Remark |
| ---: | --- | ---: | --- |
| 1 | 12:00:00 | 24.0 | Valid, initial sample |
| 2 | 12:00:30 | 25.0 | Valid, timestamp increases |
| 3 | **12:00:15** | 24.5 | **Arrived later**, yet timestamp sits between two already recorded samples |
| 4 | 12:00:45 | 26.0 | Continues in order |

The third sample is called **out-of-order (OOO)** because timestamp 12:00:15 is **smaller than the latest timestamp already recorded for that same series** (12:00:30), even though the data point itself may be business-valid. Under the default configuration disallowing out-of-order samples, TSDB rejects it. When an **out-of-order time window** is configured, TSDB can accept that third sample if it falls inside the allowed span and meets all other data constraints.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **ingestion time**, **sample timestamp**, **per-series latest timestamp**, and **TSDB maximum timestamp**.
2. Explain `storage.tsdb.out_of_order_time_window`, its `0s` default, and acceptance conditions for late samples.
3. Separate **out of order**, **out of bounds/too old**, and **duplicate timestamp with different value** errors.
4. Diagnose issues caused by **client-side timestamps**, NTP/clock skew, duplicate targets, relabeling collisions, batching/replays, OTLP/remote write, or recording rules.
5. Understand impacts on the head block, OOO storage, WBL, compaction, memory/disk, retention, queries, and PromQL `rate`.
6. Configure, validate, reload/roll out, and monitor the window using a safe runbook.
7. Run a Docker Compose lab comparing two Prometheus servers: **0s window** vs. **5m window**, with intentionally crafted late samples.
8. Design alerts and measurements for rejection rates, avoiding accepting bad data merely to silence log warnings.

## 2. What Does TSDB Store and Why Does Timestamp Ordering Matter?

Prometheus identifies a time series by **metric name and label name/value set**:

```text
http_requests_total{job="checkout",instance="pod-a",method="GET"}
http_requests_total{job="checkout",instance="pod-b",method="GET"}
```

These are **two distinct series** because `instance` differs. Two samples with identical timestamps across **different series** are completely normal; ordering rules apply per series alongside global TSDB bounds.

A sample follows the model:

```text
<metric name + labels>    <value>    <timestamp>
```

On OpenMetrics/Prometheus scrape paths, timestamps can be explicitly emitted by the exporter or assigned by Prometheus if omitted. In classic Prometheus text exposition format, an explicit trailing timestamp is in **Unix milliseconds**. In PromQL/HTTP API, timestamps appear in **Unix seconds**. Confusing milliseconds with seconds is a major source of badly skewed data.

### Why Does Append-Only Keep TSDB Efficient?

When data primarily arrives in order:

- Each series appends sequentially into chunks efficiently.
- WAL and head retain samples not yet compacted into on-disk blocks.
- Queries read chunks chronologically to compute `rate`, `increase`, `avg_over_time`, `histogram_quantile`, or recording rules.
- Compaction builds blocks and indexes serving retention, multi-day queries, and remote-read use cases.

Inserting older samples back into an already advanced timeline adds complexity: TSDB must store OOO data separately, merge accurately at query time, maintain durability, and eventually compact/merge along the timeline.

### Overview Diagram

```mermaid
flowchart LR
  S["Exporter / Collector / Receiver"] --> I["Ingestion pipeline"]
  I --> V{"Timestamp & identity valid?"}
  V -->|"In-order"| H["TSDB head / WAL"]
  V -->|"Late, within OOO window"| O["OOO head chunks / WBL"]
  V -->|"Too old / duplicate conflict"| R["Reject + metrics/logs"]
  H --> C["Compaction / persisted blocks"]
  O --> C
  H --> Q["PromQL range / instant queries"]
  O --> Q
  C --> Q
```

This diagram shows the **conceptual flow** and does not guarantee identical internal implementation, file layouts, or exposed metrics across all TSDB versions. When monitoring a specific Prometheus release, check its version-matched metrics and documentation.

## 3. Four Clocks Never to Confuse

| Timestamp | Symbol | Meaning |
| --- | --- | --- |
| **Sample timestamp** | `t_sample` | Event/measurement timestamp attached to the series value |
| **Ingestion/arrival time** | `t_arrival` | Moment Prometheus receives or processes the sample |
| **Per-series latest timestamp** | `last(series)` | Newest timestamp already recorded for that exact labelset |
| **TSDB maximum timestamp** | `TSDB.MaxTime` | Maximum timestamp TSDB uses in OOO/window cutoff checks |

If a sample reaches the server at **12:10** carrying timestamp **12:02**, then:

```text
t_arrival = 12:10
t_sample  = 12:02
```

**Arriving 8 minutes late relative to wall clock** alone does not guarantee acceptance. Acceptance depends on already recorded samples in the series, `TSDB.MaxTime`, window configuration, and other constraints. In standard Prometheus server TSDB, documentation defines the cutoff relative to **TSDB.MaxTime**, not simply `now() − window`.

### Synchronized Clocks Can Still Produce Out-of-Order Samples

Two OpenTelemetry Collector replicas can have perfectly synced NTP clocks yet ship batches over separate paths:

```text
Collector A: sample 12:00:30 -> receiver 12:00:31
Collector B: sample 12:00:15 -> receiver 12:00:32
```

Zero clock skew, yet **arrival order differs from timestamp order**. Conversely, an exporter whose clock steps backward can emit older timestamps on consecutive scrapes, turning an in-order series into out-of-order.

### Lag Measurement Rule

A useful reference metric:

\[
\text{arrival lag} = t_\text{arrival} - t_\text{sample}
\]

This measures **sample arrival delay**, helpful for observing batching yet not identical to the **distance from `TSDB.MaxTime`** used in official acceptance checks. If future-dated samples exist, TSDB max can sit far ahead of wall clock, shrinking the usable window even when `arrival lag` looks small.

## 4. Default `0s`: Disallowing Backward Timestamps Normally

Without OOO support enabled, in default Prometheus configuration:

```yaml
storage:
  tsdb:
    out_of_order_time_window: 0s
```

`0s` means **no window is allocated for accepting out-of-order samples** under this mechanism. Typically, once TSDB holds:

```text
series = lab_temperature_celsius{sensor="room-a"}
timestamp 12:00:30 -> value 25
```

a subsequent sample:

```text
timestamp 12:00:15 -> value 24.5
```

gets rejected as **out of order**, with exact `out-of-bounds`/`out-of-order` classification depending on head state and TSDB version.

### No Window Does Not Prevent Querying Historical Data

TSDB still stores and queries valid historical data within retention. `out_of_order_time_window` controls **ingesting new samples carrying older timestamps**, not `/api/v1/query_range` lookback. A PromQL query reading 7 days ago works fine even with OOO window at `0s`, provided the data resides in TSDB.

### Out-of-Order Differs from "Multiple Series"

Two series `instance=a` and `instance=b` can both submit samples at 12:00:15. They are not out of order merely because timestamps match **across two different labelsets**. Only when sources get relabeled into the **same labelset** or one series sends backward timestamps do same-identity conflicts occur.

## 5. Enabling the OOO Window: Exact Config and Cutoff Meaning

In a supporting Prometheus server TSDB, add to `prometheus.yml`:

```yaml
storage:
  tsdb:
    out_of_order_time_window: 30m
```

This is a **top-level `storage`** section, not a field inside `scrape_configs` or an exporter flag. Configuration hierarchy:

```text
prometheus.yml
└── storage
    └── tsdb
        └── out_of_order_time_window: 30m
```

Per Prometheus config docs, an OOO/out-of-bounds sample can be accepted if its timestamp is **not less than**:

\[
t_\text{sample}\ \ge\ \text{TSDB.MaxTime} - W
\]

where `W = out_of_order_time_window`. Beyond this check, the sample must still satisfy identity, timestamp validity, duplicate/conflict rules, and ingestion checks. **This is a TSDB ingestion window, not a timestamp-rewriting rule.**

### Easy Cutoff Example

Suppose at a given instant TSDB has:

```text
TSDB.MaxTime = 12:00:00
W            = 30 minutes
cutoff       = 11:30:00
```

| Incoming sample | Timestamp | Evaluation under window condition alone |
| --- | --- | --- |
| A | 11:59:00 | **Inside** window |
| B | 11:40:00 | **Inside** window |
| C | 11:30:00 | **On boundary**, not less than cutoff |
| D | 11:29:59 | **Outside** window, too old |
| E | 12:00:10 | Newer than MaxTime; normal in-order if valid |

"Inside window" **does not guarantee ingestion**: if sample B collides with an existing sample at the same timestamp with a different value, the duplicate timestamp conflict still fails; invalid labels/samples or other constraints can still reject it.

### Why Not Simply Write `now() - 30m`?

Suppose wall clock is 12:00, yet a sample stamped 12:20 arrived and set TSDB maximum. Then the 30-minute window measures back from **12:20**, putting cutoff at 11:50. A sample stamped 11:45 becomes too old under the TSDB cutoff even though it is only 15 minutes behind wall clock. **Future timestamps** jeopardize acceptance of other valid data; never widen the window to paper over future-clock bugs.

### Is a `30m` Window the Default?

**No.** The documented default is `0s`. `30m` is a practical example shown in Prometheus's OpenTelemetry guide, not a universal SLA for every topology. Choose `W` from real latency distributions, network/batching outages, storage costs, and query correctness needs.

## 6. Error Categories: OOO, Out of Bounds, Too Old, and Duplicate Timestamp

### 6.1. Out-of-Order Sample

A new sample for the **same labelset** carries a timestamp **less than** the latest timestamp already recorded in TSDB for that series. With OOO disabled, ingestion rejects it and records related metrics/logs. With the window enabled and a sufficiently recent timestamp, it can be accepted.

### 6.2. Out of Bounds

The sample falls outside the time bounds TSDB head/storage currently accepts. In default setups, an older sample may be classified as `out of bounds` or `out of order` depending on head/block state, not solely relative to `last(series)`. When the OOO window is enabled, ineligible samples outside the window unify under **too old** logic.

### 6.3. Too Old When the Window Is Enabled

If a sample is not valid in-order and satisfies:

\[
t_\text{sample} < \text{TSDB.MaxTime} - W,
\]

Prometheus rejects it as **too old**. Configuration docs explain that when `W > 0`, out-of-order/out-of-bounds errors past the window consolidate into too-old errors. This is unrelated to whether historical queries are purged by retention.

### 6.4. Duplicate Timestamp

Consider the same series:

```text
lab_temperature_celsius{sensor="room-a"} 24.0 @ 12:00:30
lab_temperature_celsius{sensor="room-a"} 25.0 @ 12:00:30
```

**Two different values at the exact same timestamp/labelset** represent conflicting data. The OOO window **is not permission to overwrite an existing sample**. On relevant ingestion paths, Prometheus returns `duplicate sample for timestamp` or drops/rejects the conflicting sample. Resending the **exact same timestamp and exact same value** is typically treated as a non-conflicting duplicate and ignored/no-op depending on path—not stored as two separate points.

### Comparison Table

| Phenomenon | Same series? | Timestamp relation | Does enabling window fix it? |
| --- | --- | --- | --- |
| In-order sample | Yes | Newer than latest sample | Not needed |
| Valid late/OOO | Yes | Older than latest sample, within window | **Can allow** |
| Too old | Same or outside head bounds | Before window cutoff | **No** for current W |
| Duplicate timestamp, different value | Yes | Equal to existing timestamp | **No** |
| Two instances with distinct labels | No | May be equal | Not OOO |
| Label collision from relabeling | Merged into one series | Interleaved/colliding timestamps | Window does not fix **broken identity** |

## 7. Decision Tree for Incoming Samples

```mermaid
flowchart TD
    A["New sample: labels, t, value"] --> B{"Labels/sample valid?"}
    B -->|"No"| X["Reject: invalid sample"]
    B -->|"Yes"| C{"Timestamp matches existing sample on same series?"}
    C -->|"Yes, different value"| Y["Reject: duplicate timestamp"]
    C -->|"Identical value"| Z["May no-op/idempotent depending on ingest path"]
    C -->|"No"| D{"In-order and within head validity?"}
    D -->|"Yes"| E["Append in-order"]
    D -->|"No"| F{"W > 0 and t >= TSDB.MaxTime - W?"}
    F -->|"Yes"| G["Append out-of-order if no other constraint violated"]
    F -->|"No"| H["Reject: out-of-order / out-of-bounds / too-old"]
```

This diagram is a **teaching model**. TSDB may evaluate checks in a different internal order or return different internal error codes; a duplicate timestamp colliding with a **compacted OOO chunk** may not always behave identically to one still in the Head. Never rely on exact internal ordering without testing your running version.

## 8. Valid Late Data Differs from Rewriting History

A sample accepted inside the OOO window belongs to **its own original historical timestamp**. Prometheus **does not**:

- Rewrite the sample's timestamp to server arrival time.
- Replace an existing value at a conflicting timestamp.
- Promise every collector replay succeeds simply because an OOO window is configured.
- Fix labels accidentally collapsed into the same labelset by relabeling.
- Bypass other constraints on time bounds, validity, or retention.

Example:

```text
Server receives at 12:10:00
Sample carries timestamp 12:05:00
Out-of-order window = 30m
```

If valid and accepted, a PromQL range query from 12:04 to 12:06 will show the sample at **12:05**, not a new point at 12:10. However, queries or recording rules already evaluated at 12:07 **are not automatically recomputed**, unless re-evaluated via a dedicated workflow.

### Consequences for Dashboards and Alerting

A **historical** dashboard query can change once late samples arrive. An alerting rule evaluated minutes ago does not "go back in time" to fire a retroactive notification. Recording rules also do not automatically backfill previously written timestamps. Distinguish three things:

1. **Historical raw data updated by late samples**.
2. **Derived series running on independent evaluation schedules**.
3. **Incident notifications already dispatched in real time**.

For reporting/SLOs needing historical accuracy, design watermark delays, delayed evaluation, or post-settlement backfill/query workflows. Do not merely raise `W` assuming dashboards, alerts, and SLOs stay automatically consistent.

## 9. Sources of Out-of-Order Samples: From Scrape to Collector

Not every out-of-order warning comes from a valid late batch. Classify the source before enabling a window.

### 9.1. Exporter Attaching Stale Explicit Timestamps or Clock Stepping Back

An exporter emits explicit timestamps:

```text
# TYPE demo_queue_depth gauge
demo_queue_depth{service="checkout"} 14 1765000000000
```

The trailing integer is Unix **milliseconds** in Prometheus text exposition format, not seconds. If this timestamp stops advancing, or code converts units/timezones incorrectly, Prometheus receives OOO or duplicate-timestamp samples.

When an exporter has **no requirement to preserve an original event timestamp**, it is usually best to **omit explicit timestamps** so Prometheus stamps scrape time. That is standard instrumentation for gauges/counters reflecting current state.

### 9.2. Collector Batching or Replays

A telemetry pipeline buffers samples:

```text
batch A: 12:00:00, 12:00:10, 12:00:20
batch B: 12:00:30, 12:00:40, 12:00:50
```

yet due to retries/network:

```text
receives B first
receives A second
```

With the same labelset, timestamps in A are older than samples already ingested from B. This is a case where the **window helps**, provided business logic accepts the delay and the data contract is clear.

### 9.3. Multiple Collector Replicas Shipping the Same Logical Series

If replicas attach the **exact same labelset** to samples from one source and ship asynchronously, the receiver sees interleaved timestamps or identical timestamps with differing values.

In HA topologies, keep a replica-identifying label and use controlled deduplication at the right backend layer—never strip `replica` or `instance` at the receiver to force streams together. **The window performs no deduplication and cannot resolve conflicting values.**

### 9.4. Duplicate Scrape Targets or Relabel Collisions

Suppose two targets:

```text
checkout-a:9100
checkout-b:9100
```

both have `relabel_configs` rewriting `__address__`, `instance`, or source labels into the **exact same identity**. Both sample streams collapse into one series. Even if timestamps advance, values **oscillate between two distinct sources**. This is a **broken label contract**, not something to "fix" with an OOO window.

### 9.5. Recording Rules Writing Identical Names and Labels

Two rule groups both generating:

```text
service:http_requests:rate5m{service="checkout"}
```

from different expressions write into the same series. Colliding timestamps trigger duplicate/out-of-order errors; non-colliding timestamps yield a **corrupted derived series with mixed semantics**. Separate `record` names/labels or unify logic instead of widening the window.

### 9.6. OTLP Ingestion or Remote-Write Receiver

Prometheus provides guidance for ingesting OpenTelemetry via its receiver; collector batching and multi-replica shipping commonly motivate `out_of_order_time_window`. With **remote write**, senders, gateways, receivers, and storage backends each enforce their own limits and ordering contracts.

**Important:** do not conflate three roles:

1. Prometheus server **scraping** HTTP text exposition.
2. Prometheus or collector **sending** samples via remote write.
3. Prometheus/remote storage **receiving** samples via remote write or OTLP.

Setting a window on a **receiving Prometheus** does not change ordering limits on another remote storage backend; sender-side retries still depend on queues/shards and the remote receiver. Apply configuration on the **component actually performing the failing TSDB ingestion**.

## 10. Scrape Timestamps: When Can `honor_timestamps` Help?

In Prometheus `scrape_configs`, there is a setting:

```yaml
scrape_configs:
  - job_name: demo
    scrape_interval: 15s
    honor_timestamps: true
    static_configs:
      - targets: ["exporter:8000"]
```

When `honor_timestamps: true` (the familiar Prometheus default), the scraper uses explicit timestamps **emitted by the exporter**, if present. If the exporter **omits timestamps**, Prometheus assigns the scrape timestamp.

If a source emits bad explicit timestamps yet the data **should represent state at scrape time**, you can consider:

```yaml
scrape_configs:
  - job_name: demo
    honor_timestamps: false
    static_configs:
      - targets: ["exporter:8000"]
```

With `false`, Prometheus **ignores the exporter's explicit timestamps** and attaches scrape time. This eliminates a class of client-timestamp bugs, yet **loses original event-time semantics** for delayed samples. Thus:

- Better suited for **live gauges/counters** whose exporter timestamps are faulty or unnecessary.
- **Unsuitable** when preserving true historical event timestamps is required.
- Does not fix duplicate identities, label collisions, or remote-write receiver streams since it applies only on the scrape path.
- Does not fix NTP drift elsewhere in the pipeline.

### Remediation Selection Table

| Root cause | Try first | Why |
| --- | --- | --- |
| Real-time exporter emitting redundant timestamps | Drop timestamp or set `honor_timestamps: false` after checking semantics | Scrape time is more accurate |
| Exporter emitting historical event-time measurements | Controlled OOO window or dedicated batch pipeline | Must preserve event timestamps |
| Clock skew / backward clock | Fix NTP, clock sync, timestamp unit conversion | Window only masks symptoms |
| Two targets relabeled into one series | Fix relabeling/`instance`/`replica` labels | Series identity is broken |
| Collector batches arrive out of order with valid payloads | Consider OOO window sized to latency distribution | Valid use case |
| Same timestamp, different value | Find conflicting source / deduplicate | Window does not allow arbitrary overwrites |
| Data older than retention or multi-day backfill | Use supported backfill/import workflow | Small OOO window isn't a multi-day import tool |

## 11. Inside TSDB: WAL, Head, OOO Chunks, and WBL

### 11.1. Normal Write Path

For live real-time metrics, Prometheus ingests new samples into the **head** and writes WAL records for crash recovery; chunks/blocks are later compacted and managed by retention. Versions vary in memory-mapping, chunk compression, and compaction details.

```text
live ordered samples
        ↓
in-order append
        ↓
head chunks + WAL
        ↓
block compaction
        ↓
persistent TSDB blocks
```

### 11.2. OOO Write Path

When OOO support is enabled and valid late samples arrive, TSDB must handle history inserted into already active timelines. In OOO-supporting Prometheus versions, storage components include **out-of-order head chunks** and a **WBL (Write-Behind Log)** providing durability for OOO data, later merged during compaction cycles.

```text
late samples accepted inside window
        ↓
OOO append
        ↓
OOO head chunks + WBL
        ↓
query merge / compaction
        ↓
persistent blocks + retention
```

**The WBL is not identical to the standard WAL.** Never assume only `wal/` exists, and never delete or edit `wbl/` when ingestion errors occur. Read logs/version docs before diagnosing replay; arbitrary edits to TSDB files risk data loss and inconsistency.

### 11.3. Why Does OOO Incur Extra Cost?

1. **Memory:** additional structures and chunks holding non-sequential samples.
2. **Disk:** WBL/chunks/blocks storing OOO data and files rewritten during compaction.
3. **CPU:** inserting samples, merging at query time, and compacting consume extra cycles.
4. **I/O:** WAL/WBL replay and compaction show different I/O profiles than pure in-order ingestion.
5. **Queries:** reads must merge scattered fragments whenever a series contains OOO samples in range.
6. **Operational complexity:** requires tracking reject rates, accepted OOO rates, lag distributions, and disk utilization rather than watching `up` alone.

Actual overhead depends on cardinality, OOO frequency, `W` width, sample types, storage engine/version, and retention. **There is no rule like "doubling W always doubles disk"**; benchmark with realistic workloads.

## 12. OOO Does Not Replace Retention, Backfill, or Remote Storage

### OOO Window

`out_of_order_time_window: 30m` is a **policy for accepting late-arriving samples** relative to TSDB's latest time. It does not determine how long written data is retained.

### Retention

Time/size retention governs **how long persisted blocks and samples stay stored**. Changing the OOO window **does not extend retention** and does not authorize writing arbitrarily far back inside the retention span.

For instance, still having 10-day-old data queryable does not mean a new sample stamped 10 days ago will be accepted into the TSDB head when `W=30m`.

### Backfill

If you genuinely need to import **weeks of historical data** from files/backups or another system, evaluate a **controlled TSDB block import/backfill** workflow supported by your version. Avoid opening a multi-day OOO window just for a one-off backfill, as it burdens live ingestion for the entire time it stays enabled.

**Never run commands creating/deleting blocks directly inside a live TSDB directory** without verifying version concurrency support and backups. Never delete WAL/WBL files to clear out-of-order warnings.

### Remote Write / Federation

Remote write has its own sender queues, ordering, and receiver constraints. Federation primarily queries/scrapes aggregated data, not an automatic backfill tool. If a central backend stores long history, verify **how the receiver supports OOO and overlapping data**; the local Prometheus window does not automatically govern the remote backend.

## 13. How Many Minutes Should `W` Be?

Choose `W` from measurements of **valid sources**, not from a desire to "silence error logs".

### Quantities to Measure

- **p50/p95/p99 arrival lag** per source/tenant/cluster.
- **Max observed lag** during retries or network hiccups, excluding bad-clock data.
- **Percentage of late samples** and **rejection rate**.
- Number of **series** experiencing OOO and per-series frequency.
- Total samples/second, sample types, chunk footprint, and head memory.
- Durations of **compaction, WAL/WBL replay**, and read/query latency.
- Trade-off between **historical accuracy** and real-time alerting needs.

### Data-Driven Decision Example

An OTLP pipeline delivers valid batches with:

| Arrival lag | Estimated share |
| --- | ---: |
| 0–30 seconds | 94% |
| 30 seconds–2 minutes | 5% |
| 2–4 minutes | 0.9% |
| >4 minutes | 0.1% |

A reasonable initial candidate might be **5 minutes** if those delays are legitimate and capturing nearly all samples is desired, **plus** margin for advancing `TSDB.MaxTime`, retries, and minor clock skew. This is merely an example—not a rule that every system should use 5 minutes.

### Trade-Off Table

| Window | Pros | Trade-offs |
| --- | --- | --- |
| `0s` | Simple, zero OOO overhead | Valid late samples get rejected |
| `1m` | Absorbs minor jitter/short batches | Too tight for multi-minute retries |
| `5m` | Tolerates multi-minute delays | Adds footprint and query/compaction complexity |
| `30m` | Fits some slower collector pipelines | Keeps a wider past write surface; needs capacity testing |
| `several hours` | Can ingest very delayed batches | Heavy resource, validity, cost, and alerting-semantics risks |

### Rules Before Increasing `W`

1. Confirm errors are **not** caused by duplicate timestamps or label collisions.
2. Eliminate clock bugs and anomalous future-dated samples.
3. Target the right Prometheus receiver to configure—do not edit the wrong sender.
4. Load-test with near-production cardinality, samples/s, and lag distributions.
5. Identify dashboards/SLOs impacted by late historical updates.
6. Alert on **accepted OOO** and **rejected too old**, while tracking memory/disk/compaction.
7. Roll out environment by environment, verify queries, and prepare a rollback plan without manually deleting live TSDB files.

## 14. Lab Design: Comparing Two Prometheus Instances Without Complex Remote-Write

The lab uses **two separate Prometheus servers** and **two separate Python exporters**. Both exporters run **identical code** emitting one sample per scrape round, intentionally triggering four cases:

1. Initial **in-order** sample.
2. A **20-second OOO** sample inside a 5-minute window.
3. A **too-old** sample around 11 minutes behind.
4. A **same-timestamp, different-value** sample.

Each Prometheus scrapes its own exporter, uses its own TSDB volume, and configures:

```text
Prometheus OFF: out_of_order_time_window = 0s
Prometheus ON : out_of_order_time_window = 5m
```

**Do not** share a single exporter across both Prometheus instances in this lab, because the exporter's round counter increments whenever **either** scraper hits `/metrics`, giving the two Prometheus servers different test sequences and breaking comparison. Two separate exporter processes avoid this.

### Expected Outcomes

| Case | Server 0s | Server 5m |
| --- | --- | --- |
| Initial in-order | Accepted | Accepted |
| Timestamp stepping back ~20s | **Rejected OOO** | **Accepted if within cutoff** |
| Timestamp ~11m old | Rejected | **Too old**, rejected |
| Same timestamp/series, different value | Rejected duplicate/conflict | **Still rejected** |
| Subsequent newer samples | Accepted if valid | Accepted if valid |

This lets us compare not just "errors vs. no errors", but **accepted OOO counts** and **rejection counts by reason**.

### Four Safety Principles

- The entire lab runs on localhost/Compose, **never touching production TSDBs**.
- Does not enable the remote-write receiver or require protobuf/Snappy or network-wide ingest permissions.
- Uses no PII or high-cardinality labels.
- **Never deletes** an existing TSDB volume just to re-run tests; run in an isolated lab project and check ownership/backups before cleanup.

## 15. Creating Directories and Exporter Simulating Intentional Timestamps

On Linux/macOS or a POSIX terminal with Docker Compose:

```bash
mkdir -p prometheus-ooo-window-lab/config
mkdir -p prometheus-ooo-window-lab/exporter
cd prometheus-ooo-window-lab
```

Files **created by the learner**:

```text
prometheus-ooo-window-lab/
├── compose.yaml
├── config/
│   ├── prometheus-off.yml
│   └── prometheus-on.yml
└── exporter/
    └── exporter.py
```

These files are described **only inside this Markdown lesson**, not created or modified in the current repository.

### 15.1. Create `exporter/exporter.py`

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from time import time

lock = Lock()
scrape_round = 0
first_sample_ts_ms = None

MINUTE_MS = 60_000


def generate_payload():
    global scrape_round, first_sample_ts_ms

    with lock:
        scrape_round += 1
        n = scrape_round
        now_ms = int(time() * 1000)

        if first_sample_ts_ms is None:
            # 20 s before the first scrape.
            first_sample_ts_ms = now_ms - 20_000

        if n == 1:
            samples = {
                "within_window": (10, first_sample_ts_ms),
                "too_old": (10, first_sample_ts_ms),
                "duplicate": (10, first_sample_ts_ms),
            }
        elif n == 2:
            samples = {
                # Older than this series' first sample, but inside 5m.
                "within_window": (20, first_sample_ts_ms - 20_000),

                # Older than TSDB.MaxTime - 5m for a healthy live TSDB.
                "too_old": (20, now_ms - 11 * MINUTE_MS),

                # Same timestamp as first sample, different value.
                "duplicate": (99, first_sample_ts_ms),
            }
        else:
            # From round 3 onward timestamps increase normally.
            current_ts_ms = now_ms - 2_000
            samples = {
                "within_window": (n * 10, current_ts_ms),
                "too_old": (n * 10, current_ts_ms),
                "duplicate": (n * 10, current_ts_ms),
            }

        lines = [
            "# HELP demo_late_value Synthetic values with explicit timestamps.",
            "# TYPE demo_late_value gauge",
            "# HELP demo_scrape_round Number of /metrics calls.",
            "# TYPE demo_scrape_round gauge",
            f"demo_scrape_round {n}",
        ]

        for case_name, (value, ts_ms) in samples.items():
            lines.append(
                f'demo_late_value{{case="{case_name}"}} {value} {ts_ms}'
            )

        return ("\n".join(lines) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is supported")
            return

        body = generate_payload()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### Why Is `lock` Needed?

`ThreadingHTTPServer` can serve concurrent requests. `lock` guarantees each `/metrics` request increments `scrape_round` once and builds samples sequentially inside **the same exporter process**. In the lab, each exporter has **one dedicated Prometheus scraper**; curling the exporter `/metrics` directly **also increments the round**, so avoid querying the exporter before the first scrape if you want clean reproducible results.

### Why Use `Gauge`?

`demo_late_value` is a Gauge because values follow `10 → 20 → 30` by round rather than monotonically increasing by timestamp. For the OOO case, once sample `20` lands at an **earlier** timestamp than sample `10`, chronological order becomes `20 → 10 → 30`. Using a Gauge keeps focus on **timestamp acceptance** without Counter reset semantics muddying the picture.

### Trailing Timestamps Are in Milliseconds

`time()` returns Unix seconds; multiplying by `1000` produces milliseconds. In text exposition:

```text
demo_late_value{case="within_window"} 20 1765000000000
```

has an explicit timestamp in **milliseconds**. That number is a format example, not a hardcoded timestamp emitted by the lab. Every live timestamp is computed dynamically from the exporter's clock.

### Watch Out for NTP/Clock Differences

Two exporter processes may differ in timing by a few seconds, and two Prometheus scrapers do not run in lockstep. Never compare exact timestamps across **the two TSDBs** expecting millisecond alignment. Compare **which samples were accepted/rejected within each TSDB** using self-monitoring counters and scrape rounds.

## 16. Configuring Prometheus Without the OOO Window

Create `config/prometheus-off.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

storage:
  tsdb:
    out_of_order_time_window: 0s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus-off:9090"]

  - job_name: late-lab
    scrape_interval: 10s
    metrics_path: /metrics
    honor_timestamps: true
    static_configs:
      - targets: ["exporter-off:8000"]
```

Explanation:

1. `out_of_order_time_window: 0s` demonstrates **no OOO window**.
2. `honor_timestamps: true` ensures Prometheus **honors timestamps emitted by the exporter**; if false, Prometheus would stamp scrape time and defeat the experiment.
3. Job `prometheus` scrapes self-monitoring metrics for the OFF server.
4. Job `late-lab` scrapes exporter OFF, attaching `job="late-lab"` and `instance="exporter-off:8000"`.

### Why Not Put the Window Inside the Job?

This is a **server-wide TSDB** setting at top level, not a per-target or per-job override. Placing `out_of_order_time_window` inside `scrape_configs[]` violates the schema; Prometheus will reject the config or fail to behave as intended.

## 17. Configuring Prometheus With a 5-Minute Window

Create `config/prometheus-on.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

storage:
  tsdb:
    out_of_order_time_window: 5m

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus-on:9090"]

  - job_name: late-lab
    scrape_interval: 10s
    metrics_path: /metrics
    honor_timestamps: true
    static_configs:
      - targets: ["exporter-on:8000"]
```

The key difference from OFF is:

```yaml
storage:
  tsdb:
    out_of_order_time_window: 5m
```

Because ON and OFF have **separate TSDBs**, separate `TSDB.MaxTime`, and separate exporters, the round-2 `within_window` sample is accepted on ON while rejected on OFF.

### Can Enabling the OOO Window Be Reloaded?

Modern Prometheus config docs classify `storage.tsdb` settings as **runtime-reloadable**. Even so, actual behavior depends on **server/Operator/chart version**, mount setup, and reload mechanism. In this lab we set **config at startup** to avoid dealing with mid-test TSDB reloads. When changing `W` in production, validate with `promtool`, plan rollback, and confirm effective config post-reload/rollout.

## 18. Docker Compose: Two Independent Storages, Two Independent Exporters

Create `compose.yaml`:

```yaml
services:
  exporter-off:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  exporter-on:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prometheus-off:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9091:9090"
    volumes:
      - ./config/prometheus-off.yml:/etc/prometheus/prometheus.yml:ro
      - tsdb-off:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - exporter-off

  prometheus-on:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus-on.yml:/etc/prometheus/prometheus.yml:ro
      - tsdb-on:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - exporter-on

volumes:
  tsdb-off:
  tsdb-on:
```

### Lab Ports

| Container | Host port | Window |
| --- | --- | --- |
| `prometheus-off` | `127.0.0.1:9091` | `0s` |
| `prometheus-on` | `127.0.0.1:9090` | `5m` |
| `exporter-off` | Not published to host | Scraped by `prometheus-off` |
| `exporter-on` | Not published to host | Scraped by `prometheus-on` |

We do not publish Python exporter ports outside the Docker network to avoid accidental `/metrics` hits advancing rounds. If 9090/9091 are already in use, change the **host port** in Compose and adjust the `curl` URLs below; **do not change the internal container port 9090**.

### Do Not Assume `depends_on` Guarantees Readiness

`depends_on` controls container creation order, not whether the exporter's HTTP server is listening before the first scrape. If startup incurs a couple of scrape errors, exporter round 1 is still **the first successful `/metrics` request**; inspect logs/metrics rather than assuming hard wall-clock timestamps.

### Practical Caveats

Pinned image tags illustrate a learning setup rather than claiming the latest release. Check release notes and security patches before using anything on real networks. Never treat this lab as a production Prometheus HA architecture: the two servers here intentionally ingest from **two separate exporters** to compare configurations, with no deduplication or failover.

## 19. Safely Validate and Run the Lab

In `prometheus-ooo-window-lab`:

```bash
docker compose config

# Check OFF config.
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus-off \
  check config /etc/prometheus/prometheus.yml

# Check ON config.
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus-on \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
```

Open:

- **OFF**: `http://127.0.0.1:9091`.
- **ON**: `http://127.0.0.1:9090`.

On both servers, open **Status → Targets** and confirm `job="late-lab"` is UP. If an exporter wasn't ready initially, a scrape or two might fail, which does not alter the window experiment.

### Check Effective Configuration

```bash
curl -fsS 'http://127.0.0.1:9091/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
```

Inspect `storage.tsdb.out_of_order_time_window` inside `data.yaml` of each JSON response. **Reading effective config** verifies the server loaded the setting rather than relying on host YAML files alone.

### Query Health

```promql
up{job="late-lab"}
```

```promql
demo_scrape_round{job="late-lab"}
```

`demo_scrape_round` increments on each successful `/metrics` call to its exporter. After a few scrapes, values climb. Across the two Prometheus instances, round numbers may **differ slightly** due to startup timing.

### If `promtool` Rejects the Config Field

That signals an incompatible version or invalid schema. **Stop**, check docs for your Prometheus version and the actual container image/tag running. Never "fix" it by inventing a nonexistent CLI flag or bypassing validation.

## 20. Exporter Timestamp Progression Table

Let `T1` denote the timestamp of the first scrape round, set by the exporter to roughly **20 seconds before receiving the first request**.

| Round | `case="within_window"` | `case="too_old"` | `case="duplicate"` |
| ---: | --- | --- | --- |
| 1 | value 10 @ `T1` | value 10 @ `T1` | value 10 @ `T1` |
| 2 | value 20 @ `T1−20s` | value 20 @ `now−11m` | value 99 @ `T1` |
| 3 | value 30 @ `now−2s` | value 30 @ `now−2s` | value 30 @ `now−2s` |
| 4+ | value rises & timestamp advances | value rises & timestamp advances | value rises & timestamp advances |

Once Prometheus stores the in-order sample from round 1, round 2 deliberately injects **three difficult cases**:

**Within window:** `T1−20s` is earlier than `T1`, hence out-of-order for that series. With `W=5m` and TSDB max near wall clock, it lies inside the window and is accepted; with `W=0s` it is rejected.

**Too old:** `now−11m` lies prior to cutoff `TSDB.MaxTime−5m` under normal clocks/TSDB. Even with `W=5m`, it is rejected.

**Duplicate timestamp:** sample 99 has the **same labelset and exact timestamp `T1`** that already holds value 10. Even with `W=5m`, it is a conflicting duplicate and cannot overwrite a late sample.

### Timing Caution

This scenario uses relative timestamps to avoid depending on hardcoded dates. If Prometheus stalls for a very long time between rounds 1 and 2, the `within_window` sample could fall past `TSDB.MaxTime - 5m`; in that event, **cutoff rejection is expected**, not an implementation bug. The lab assumes regular ~10s scrapes with no major clock jumps.

### Gauge Values Do Not Represent Arrival Order

On server ON, value 20 from round 2 has an **earlier** timestamp than value 10 from round 1. When queried chronologically, the series' values order as `20 → 10 → 30`. This is not "Prometheus scrambling data"; it is the consequence of preserving the **original timestamps**.

## 21. Verifying Outcomes via Self-Monitoring Metrics

Prometheus exposes counters distinguishing **accepted OOO samples** from **rejected samples**. On both ON and OFF, query:

```promql
prometheus_tsdb_head_out_of_order_samples_appended_total
```

This counts **OOO samples successfully appended** to the TSDB head on versions providing the metric. When the window is enabled and `within_window` is ingested, this counter increases.

### Counters for Rejection Reasons

```promql
prometheus_tsdb_out_of_order_samples_total
```

```promql
prometheus_tsdb_out_of_bound_samples_total
```

```promql
prometheus_tsdb_too_old_samples_total
```

```promql
prometheus_tsdb_duplicate_samples_total
```

Per naming/semantics in versions exposing these metrics:

- `prometheus_tsdb_out_of_order_samples_total`: attempts rejected when OOO support is disabled.
- `prometheus_tsdb_out_of_bound_samples_total`: attempts outside head bounds when OOO is disabled.
- `prometheus_tsdb_too_old_samples_total`: attempts too old when OOO support is enabled.
- `prometheus_tsdb_duplicate_samples_total`: duplicate-timestamp samples rejected or dropped on append/commit depending on path.

**Note:** these metrics can include a `type="float"` label or other sample-type labels depending on version. Inspect **actual raw metrics/labels** in the expression browser before aggregating.

### 5-Minute Error Totals

```promql
sum(increase(prometheus_tsdb_too_old_samples_total[5m]))
```

```promql
sum(increase(prometheus_tsdb_duplicate_samples_total[5m]))
```

```promql
sum(increase(prometheus_tsdb_out_of_order_samples_total[5m]))
```

```promql
sum(increase(prometheus_tsdb_head_out_of_order_samples_appended_total[5m]))
```

Right when the lab starts, metrics may lack **two scrape samples** for `increase`, or self-scraping hasn't captured the first bump yet. Check **raw Counter values** first, then evaluate `increase` once enough data exists.

### Checking Errors at the Scrape Layer

```promql
prometheus_target_scrapes_sample_out_of_order_total
```

```promql
prometheus_target_scrapes_sample_duplicate_timestamp_total
```

```promql
prometheus_target_scrapes_sample_out_of_bounds_total
```

Scrape-layer metrics track samples rejected during scraping. With the window enabled, an **accepted OOO sample** should not count as a **rejection** merely because its timestamp was older; check the TSDB accepted-OOO metric rather than assuming a flat scrape-error counter proves OOO acceptance.

### Why Not Compare the Two Servers' Counters by One Raw Number?

The two servers differ in self-scrapes, startup timing, and scrape rounds. Compare **before/after scenario deltas** per server, series logs, and **accepted/rejected classifications**. In a clean fresh lab, ON typically shows accepted-OOO while OFF shows rejected-OOO, though exact raw counters aren't guaranteed to stay 0 or 1 over prolonged uptime.

### Ingest Throughput and Head Memory Queries

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

These metrics add series and append-rate context, yet are **insufficient** to measure real OOO overhead in a tiny lab. In production, also monitor RSS/CPU, disk space, I/O, compaction duration, WBL replay, and query latency.

## 22. Directly Verifying Stored Samples

Self-monitoring metrics report accepted/rejected counts, whereas checking sample timestamps requires inspecting **samples over time**.

### 22.1. A Range-Vector Expression via the Instant Query API

In Prometheus HTTP API, you can pass a **range vector selector** such as:

```promql
demo_late_value{job="late-lab",case="within_window"}[5m]
```

to **`/api/v1/query`** at an evaluation timestamp. Because the expression yields a range vector, the response returns `resultType="matrix"` with the series' `values` in the window, including **raw sample timestamps**:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_late_value{job="late-lab",case="within_window"}[5m]' \
  'http://127.0.0.1:9090/api/v1/query'
```

That queries **Prometheus ON**. To compare **OFF**, switch the host port to `9091`:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_late_value{job="late-lab",case="within_window"}[5m]' \
  'http://127.0.0.1:9091/api/v1/query'
```

In a fresh lab while the initial rounds remain inside the 5-minute window:

- ON contains the extra sample **value 20** at a timestamp **earlier** than sample value 10.
- OFF lacks sample value 20 because OOO was rejected.
- Both contain the initial value 10 and values from round 3 onward if scrapes succeeded.

**Do not expect identical absolute timestamps across both servers**: they scrape separate exporter processes. Compare the presence/absence of value 20 and timestamp ordering **within each server**.

### 22.2. `count_over_time` Counts Real Samples in Range

```promql
count_over_time(
  demo_late_value{job="late-lab",case="within_window"}[5m]
)
```

Once both servers pass round 3 while rounds 1/2 stay inside the window, ON will hold **one more sample than OFF** for `within_window`, since only ON accepted round 2. Counts equalize later once the initial samples slide out of `[5m]`; that **does not negate** ON having accepted OOO earlier.

### 22.3. `timestamp()` Does Not Show All Historical Timestamps

```promql
timestamp(
  demo_late_value{job="late-lab",case="within_window"}
)
```

only reports the timestamp of the **sample picked by the instant selector** at query time. Once rounds 3+ keep appending newer points, this mostly sees the latest sample; it **does not list all accepted OOO samples**. To inspect individual samples, use a range selector like `metric[5m]` against the instant API, or a suitable range query reading JSON `values`.

### 22.4. Do Not Confuse `query_range` with a Raw Sample List

`/api/v1/query_range` evaluates an **instant-vector expression** over a `start/end/step` grid. If you pass `step=1s` while the exporter scrapes every 10s, the response repeats the same sample value across multiple steps. **The number of `values` in a `query_range` response is not the count of ingested raw samples**.

By contrast, a range selector `demo_late_value[5m]` on the instant query API returns actual stored samples in the window, ideal for verifying **sample timestamp chronology**—crucial when proving an OOO sample was stored.

### 22.5. Right After Both Prometheus Instances Start

Check:

```promql
demo_scrape_round{job="late-lab"}
```

and:

```promql
count_over_time(
  demo_late_value{case="within_window"}[2m]
)
```

If round is still 1, the round-2 OOO sample hasn't arrived yet. If round already passed 30 (after several minutes), samples from the first two rounds may have fallen outside `[2m]`. Inspect **cumulative self-monitoring counters** or re-run in a **clean, independent lab project** to observe a fresh cycle; never delete production TSDBs to reset counters to 0.

## 23. Comparing APIs and JSON Across Both Servers

On server ON:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_late_value{case="within_window"}[5m]' \
  'http://127.0.0.1:9090/api/v1/query'
```

On server OFF:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_late_value{case="within_window"}[5m]' \
  'http://127.0.0.1:9091/api/v1/query'
```

An **illustrative JSON response structure** (timestamps/values are examples, not live output):

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {
          "__name__": "demo_late_value",
          "case": "within_window",
          "job": "late-lab",
          "instance": "exporter-on:8000"
        },
        "values": [
          [1765000000, "20"],
          [1765000020, "10"],
          [1765000050, "30"]
        ]
      }
    ]
  }
}
```

Note that **timestamps in the JSON API are in Unix seconds**, whereas text exposition emits timestamps in **milliseconds**. In the example above, samples sort by increasing timestamp: value 20 at the **earlier timestamp**, value 10 at the **later timestamp**, and value 30 last.

### Do Not Equate HTTP Success with Ingest Success

A query API returning `status="success"` proves only **the query executed**, not that every sample was ingested. A scrape endpoint returning HTTP 200 does not prove TSDB accepted every sample if ingest rejections occurred. To be sure:

1. Verify the target was scraped and exposition text was valid.
2. Check accepted/rejected TSDB counters.
3. Query raw samples with their timestamps.
4. Inspect logs for errors or partial ingestion.

### Never Compare Two Differently Labeled Instances as One Series

Both lab servers have `instance="exporter-on:8000"` vs. `instance="exporter-off:8000"`. They are **two separate series in two separate TSDBs**. If federation/remote write later merges them into one backend while stripping `instance` and `replica`, collisions will result. Compare lab behavior by **case** and behavioral tables without assuming series deduplication.

## 24. Impact Analysis on Counters, `rate`, and Recording Rules

### 24.1. Gauges and Counters React Differently

In the lab, `demo_late_value` is a Gauge; inserting a late sample alters the **historical plot**, with no Counter reset rules involved.

For a Counter, particularly `http_requests_total`:

```text
Time       Value
12:00:00     100
12:00:30     130
12:01:00     160
```

if a sample stamped 12:00:15 with value 115 arrives after 12:01, a range query evaluated **after the late sample lands** sees the intermediate point between 100 and 130.

`rate`/`increase` rely on **samples ordered by timestamp**, handling counter resets and extrapolation. Inserting a late sample can alter sample counts and function outputs for windows spanning that timestamp, especially when samples are sparse or resets occur.

### 24.2. Example of a Misordered Reset

```text
Timestamp  Counter value
12:00:00      90
12:00:20     100
12:00:40       5   <- restart/reset
12:01:00      15
```

If the 12:00:40 sample arrives after 12:01:00 and gets rejected, queries may misinterpret when the reset occurred. If ingested via the OOO window, `rate` has the extra sample to detect the reset when evaluated **later**. Still, do not claim `rate` is "100% exact": reset detection depends on sample density, source data quality, native histogram compatibility, and function semantics.

### 24.3. Recording Rules Do Not Re-Run History

Suppose rule:

```yaml
groups:
  - name: checkout-rates
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total{job="checkout"}[5m])
          )
```

Evaluated at 12:05, it records value X. At 12:07, the receiver ingests a late sample stamped 12:03. Running a raw query for 12:05 **afterward** returns Y, yet **the recorded sample already written at 12:05 does not automatically change to Y**. Recording rules do not "recompute all impacted timestamps" when late samples arrive.

This is a **temporal consistency** issue in systems with late data. Remedies may include:

- Querying raw series only after a **watermark stabilization delay** if SLAs permit.
- Using `query_offset`/delayed evaluation where supported by your Prometheus version, within known bounds.
- Recomputing derived series via a dedicated backfill workflow when strictly required by business logic.
- Separating real-time operational dashboards from settled historical reports.

### 24.4. Alerting Rules Have No "Retroactive Firing"

An alert `rate(http_requests_total[5m]) > 100` evaluated at 12:05 may **not fire** because samples were missing then. When a late sample stamped 12:03 arrives at 12:07, the alert engine does not go back to 12:05 to dispatch a historical page.

**Never** turn "enabling the OOO window" into a promise that SLO/alert histories auto-correct. Operations must decide whether alerts require real-time responsiveness or reporting can wait for late data to settle.

## 25. Clock Skew, Future Samples, and Window-Shrinking Effects

One of the most important diagnostics is: **why does `TSDB.MaxTime` differ from current wall clock?**

### Scenario A — Normal Timestamps

```text
Clock now      = 12:00
TSDB.MaxTime   ≈ 12:00
Window         = 30m
Cutoff         ≈ 11:30
```

A source sends an 11:45 sample 15 minutes late: under the window check alone, it is inside the window.

### Scenario B — A Source Pushes Future Timestamps

```text
Clock now      = 12:00
TSDB.MaxTime   = 12:20
Window         = 30m
Cutoff         = 11:50
```

That exact same 11:45 sample now lies **before the cutoff**. Widening `W` to 40m might let it in, yet **masks a future-clock/timestamp bug**. The proper fix is finding the source generating future timestamps, checking NTP, ms/s units, UTC/timezones, and rejecting future data on the ingest path.

### Scenario C — Scraping After a Long Outage

An exporter emits a batch from 6 hours ago; `W=30m`. Even though an outage is a legitimate business reason, the batch lies outside the OOO window if `TSDB.MaxTime` has advanced from other sources. This requires **backfill/import** or a remote backend built for historical ingestion—not widening `W` indefinitely.

### Clock Checklist

| Question | Why it matters |
| --- | --- |
| Where are exporter timestamps generated? | Catches ms/s conversion bugs |
| Is NTP/clock drift increasing? | Clocks can step backward or jump into the future |
| Does a collector modify or preserve event timestamps? | Explains arrival order vs. event time |
| Do multiple replicas have drifting clocks? | Causes strange interleaved timestamps on one series |
| Is Head `TSDB.MaxTime` pushed far ahead? | Cutoff tracks `MaxTime` |
| Are logged error timestamps UTC or local? | Avoids timezone miscalculations |
| Did another source jump far ahead in time? | One bad source shifts the cutoff for the whole TSDB |

## 26. Native Histograms and Exemplars: Do Not Equate All Sample Types

Prometheus can process:

- **Float samples** from Gauges, Counters, and classic histogram buckets.
- **Native histogram samples** carrying distribution structures inside one sample.
- **Exemplars** attaching metadata such as trace context via a separate path.

The OOO window helps resolve some out-of-order timestamp cases across **sample types supported by the engine/version**. However, do not assume:

1. A float sample can overwrite a native histogram sample at the same timestamp via the window.
2. All native histogram schema changes merge compatibly.
3. Exemplars obey **identical OOO/window rules** as float samples.
4. An OOO histogram Counter has zero impact on reset detection.

Consult the **native histogram specification** and your running TSDB/remote-write receiver version; check logs/annotations when querying mixed-type or overlapping histogram chunks.

### Histogram Counters and `rate`

When native histogram samples arrive out of order, detecting **counter resets** across samples/OOO chunks is more intricate. Do not assume that accepting timestamps automatically makes quantiles/`rate` exact. Test sample types, schemas/resolutions, window edges, and post-compaction query results.

### Never Put Exemplars into High-Cardinality Metric Labels

Exemplars carry trace pointers separately and avoid making `trace_id` a label on every time series. To investigate tail latency in Grafana alongside late samples, use proper tracing/exemplars—**never** add raw trace IDs to metric labels to look up history.

## 27. Connecting to Service Discovery, Relabeling, and the Data Model

A sample is OOO only relative to the **final labelset TSDB receives**. Labels can change at multiple stages:

```text
Service discovery meta labels
    ↓ target relabeling
Target labels: job, instance, cluster
    ↓ exporter metrics
Metric labels: route, method, status
    ↓ metric_relabel_configs (if any)
TSDB final labelset
```

### Series Collision Example

Before relabeling:

```text
request_count{instance="pod-a",cluster="prod-eu"} 100
request_count{instance="pod-b",cluster="prod-eu"} 250
```

After a bad config drops `instance` on both:

```text
request_count{cluster="prod-eu"} 100
request_count{cluster="prod-eu"} 250
```

They are no longer two distinct series in TSDB. Samples interleave, collide on timestamps, or miscount even if `W` admits some late samples. **The fix is correcting labels/relabeling**, preserving distinct identities or intentionally aggregating via PromQL **after ingestion**.

### Operational Labeling Rule

Keep labels distinguishing **independent measurement sources** at ingest time (e.g., cluster/namespace/instance/replica per topology). Drop dimensions only in **recording rules/queries** when genuinely aggregating—and apply `rate` per Counter series before `sum` so resets are handled independently.

### Never Inflate Cardinality to Dodge OOO

Adding an `arrival_timestamp` or `random_id` label so every sample becomes a new series avoids collisions yet **breaks the time-series model**, explodes cardinality, and renders PromQL meaningless. Fix ordering/identity at the source rather than turning every sample into its own series.

## 28. Alerting and Recording Rules Monitoring Ingest Errors

When monitoring ingesting Prometheus servers, separate **rejected samples** from **accepted OOO samples**. Accepted OOO samples still merit monitoring because they add cost and signal upstream batching/retries, yet they do not mean data loss.

### 28.1. Alert When OOO Samples Are Rejected (0s Window)

Example rule file for an environment loading `rule_files`; **not loaded in the lab** unless you add `rule_files` and mount it:

```yaml
groups:
  - name: prometheus-tsdb-ingestion
    interval: 30s
    rules:
      - alert: PrometheusOOOSamplesRejected
        expr: |
          sum by (job, instance) (
            increase(
              prometheus_tsdb_out_of_order_samples_total[10m]
            )
          ) > 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus rejected out-of-order samples"
          description: "Check exporter timestamps, relabeling, and ingestion sources."
```

This counter-based alert fits when **OOO is disabled** and the metric is exposed by your server version. When OOO is enabled, **too-old** rejections report under a different metric, so never rely solely on an OOO alert to conclude zero samples were lost.

### 28.2. Alert When Too-Old Samples Are Rejected (Window > 0)

```yaml
groups:
  - name: prometheus-tsdb-too-old
    interval: 30s
    rules:
      - alert: PrometheusTooOldSamplesRejected
        expr: |
          sum by (job, instance) (
            increase(
              prometheus_tsdb_too_old_samples_total[10m]
            )
          ) > 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus rejected samples before OOO cutoff"
          description: "Measure timestamp lag and TSDB.MaxTime; do not widen window blindly."
```

**Thresholds `>0` and `for:2m` are lab/starting-point suggestions.** Production carries higher volume and needs thresholds tuned to sample-loss budgets, workloads, batch schedules, and data criticality. Avoid paging on a handful of harmless samples while never hiding sustained rejections.

### 28.3. Alert on Duplicate Timestamp With Different Value

```yaml
groups:
  - name: prometheus-tsdb-duplicates
    interval: 30s
    rules:
      - alert: PrometheusConflictingDuplicateTimestamp
        expr: |
          sum by (job, instance) (
            increase(
              prometheus_target_scrapes_sample_duplicate_timestamp_total[10m]
            )
          ) > 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Exporter/scrape emitted duplicate timestamp with different value"
```

This monitors **duplicate rejections on the scrape path**; if conflicts arise on a remote-write receiver or recording rules, monitor the corresponding metrics/logs rather than relying solely on target-scrape counters.

### 28.4. Monitoring Accepted OOO as a Separate Operational Signal

```promql
sum by (job, instance) (
  increase(
    prometheus_tsdb_head_out_of_order_samples_appended_total[10m]
  )
)
```

Useful for a dashboard panel "OOO accepted in 10 minutes". Steady growth warrants measuring **late-data share** and checking collectors/retries/queues, even with zero rejected samples. Accepted-OOO is a **workload signal**, not a direct data-loss detector.

### 28.5. The Alert Engine Must Also Be Healthy

If Prometheus monitors its own ingest errors, also watch the **alert evaluation path**:

```promql
increase(prometheus_rule_evaluation_failures_total[10m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[10m])
```

When overloaded by TSDB/OOO compaction, rule evaluation can lag or fail. Never treat "no active alerts" as proof the pipeline is error-free.

### 28.6. Different Metrics Cover Different Layers

| Metric | Tracks | Typically useful at |
| --- | --- | --- |
| `prometheus_tsdb_head_out_of_order_samples_appended_total` | Accepted OOO samples | TSDB head |
| `prometheus_tsdb_out_of_order_samples_total` | OOO rejects when disabled | TSDB |
| `prometheus_tsdb_out_of_bound_samples_total` | Out-of-bounds rejects when disabled | TSDB |
| `prometheus_tsdb_too_old_samples_total` | Too-old rejects when enabled | TSDB |
| `prometheus_tsdb_duplicate_samples_total` | Duplicate samples rejected/dropped | TSDB |
| `prometheus_target_scrapes_sample_out_of_order_total` | OOO rejects on scrape path | Scrape |
| `prometheus_target_scrapes_sample_duplicate_timestamp_total` | Duplicate timestamp rejects on scrape | Scrape |
| `prometheus_rule_evaluation_failures_total` | Recording/alerting rule evaluation errors | Rule engine |
| `prometheus_remote_storage_samples_failed_total` | Remote-write sender failures in versions exposing metric | Remote-write sender |

Names, labels, and semantics can vary by version; an absent metric **does not equal 0**. In particular, a remote-write **sender failure** does not tell you whether the receiver rejected due to OOO or network/auth; inspect receiver logs and HTTP status codes.

## 29. Production Rollout Plan for the Window

Changing TSDB to ingest historical samples impacts memory, disk I/O, compaction, and historical query outputs. Treat it as a **storage configuration change**, not an arbitrary knob tweak.

### Pre-Change: Gather Evidence

1. Record Prometheus version, storage backend, HA replicas, retention, and TSDB disk usage.
2. Identify the ingest path: scrapes with explicit timestamps, OTLP receiver, remote write, or recording rules.
3. Capture log samples showing **metric identity, timestamp, and error type** while masking secrets/PII.
4. Measure current reject and accepted-OOO counters; separate duplicate-timestamp conflicts.
5. Verify clock synchronization across exporters/collectors and check for future timestamps.
6. Measure **ingestion lag distributions** from reliable sources.
7. Clarify business needs: required historical accuracy, tolerable delay, and real-time alerting needs.
8. Evaluate capacity: CPU, RAM, free disk, WAL/WBL, compaction, query latency, and remote-write queues.

### During Change: Validate and Roll Out

Reviewed config fragment:

```yaml
storage:
  tsdb:
    out_of_order_time_window: 5m
```

This is a **top-level fragment**; never create a second `storage` key in the same YAML if other storage settings exist. Merge cleanly under schema rules.

In an authorized environment:

```bash
promtool check config /etc/prometheus/prometheus.yml
```

Apply according to deployment method. On servers supporting config reload:

- Send `SIGHUP` to Prometheus per operational policy.
- HTTP POST `/-/reload` **only when** `--web.enable-lifecycle` is enabled and secured.
- Controlled restart/rollout via systemd/Docker Compose/Prometheus Operator when required.

**Never expose `--web.enable-lifecycle` publicly just for convenience.** Production requires access control, logging, audits, and HA awareness—unlike a lab.

### Post-Change: Real Verification

```text
1. Did the new config load cleanly?
2. Is Prometheus ready and scraping targets normally?
3. Are valid late samples now accepted?
4. Do too-old rejects trigger accurately past the cutoff?
5. Are duplicate timestamp conflicts still caught?
6. Do raw sample queries return exact timestamps and values?
7. Are memory/disk/compaction/query latency within budget?
8. Are recording/alerting rules evaluating on schedule?
9. Do HA/remote-write paths preserve labels and ordering contracts?
10. Is a rollback ready if head/WBL/CPU exceeds budget?
```

### When Shrinking or Disabling the Window

Lowering `W` back to `0s` makes **future late samples** get rejected under the new policy. It **must not be thought of** as "deleting previously accepted OOO samples". Already ingested data remains subject to TSDB compaction/retention. Verify queries and head status post-reload; never manually delete WBL/block files to "complete rollback".

### Minimum Change Log

| Item to record | Example |
| --- | --- |
| Reason | Collector batches regularly arrive 1–3 minutes late |
| Old → new window | `0s → 5m` |
| Ingest paths | OTLP receiver from `monitoring` namespace |
| Source lag distribution | p95 45s, p99 2m, max spike 4m |
| Verification metrics | accepted OOO, too-old rejects, duplicate conflicts |
| Capacity guardrails | Head memory, TSDB free disk, compaction duration |
| Accuracy checks | Pre/post raw sample queries, historical/SLO dashboards |
| Rollback | Config revision, reload/rollout steps, post-check alerts |

Numbers are illustrative change-log examples; never copy thresholds without measuring your workload.

## 30. Runbook: Samples Rejected or Dashboards Missing Historical Data

| Symptom | Likely cause | Immediate check |
| --- | --- | --- |
| Log `out of order sample` on OFF server | Backward exporter explicit timestamps, batch/replay | Identify series labelset and timestamps |
| ON server still logs `too old` | Sample earlier than `TSDB.MaxTime−W` | Measure lag, `MaxTime`, future timestamps, active `W` |
| Two samples at same timestamp, differing values | Duplicate conflict | Find duplicate sources or timestamp bug |
| Late samples sent yet absent from range | Rejected, query window too short, not yet ingested | Check TSDB counters, raw range selector |
| Accepted OOO rises while `up=1` | Valid late ingestion, scrapes healthy | Watch lag/capacity; never treat `up` as ingest quality |
| Historical Counter `rate` shifts | OOO sample accepted retroactively | Compare raw samples and `rate` window |
| Older recording metric unchanged | Rules do not backfill history | Separate raw queries from derived series |
| Alert didn't fire when old data arrived | Alert engine runs real-time, not retroactively | Design delayed evaluation/reporting separately |
| One collector replica drives many OOO | Batching/retries or duplicate series across replicas | Check `instance`/`replica` labels and send order |
| Exporter sends future timestamps | Clock skew or ms/s unit bug | Check NTP and library timestamp conversion |
| `honor_timestamps: false` stops errors yet distorts history | Prometheus stamps scrape time | Restore data contract, pick right policy |
| Raising `W` increases CPU/RAM/IO | Head OOO chunks/WBL/compaction overhead | Monitor TSDB head, disk, replay, query metrics |
| Metric/labels collapsed post-relabel | Series identity collision | Inspect `target/metric_relabel_configs` |
| Two recording rules write same output | TSDB identity collision | Check `record` names, group schedules/labels |
| Remote-write sender receives HTTP 400 | Receiver rejects OOO/duplicate or malformed request | Receiver logs, payload timestamps, HTTP errors |
| Remote-write sender receives 5xx | Receiver overloaded or network/server issue | Check retry/backoff/queues and resource usage |
| `query_count` differs from expected | Query range, staleness, sample timestamps | `metric[W]` on instant API, `count_over_time` |
| `promtool check config` fails | Wrong schema or version lacks field | Verify top-level `storage` indentation and version docs |
| `W` unchanged after reload | Container mount or reload failed | `/status/config` API, logs, effective version |
| Duplicate rejects persist after raising `W` | Window never overwrites conflicting same-timestamp values | Fix upstream identity/timestamps |
| Too-old rejects spike after future timestamp | `TSDB.MaxTime` jumped ahead | Find future-timestamp source and fix it |
| Only one Prometheus HA replica fails | Differing configs, scrape/receiver routing, clocks | Compare effective configs, labels, head/counters per replica |

### Step 1 — Target the Exact Failing TSDB

Errors can occur at local Prometheus, a remote receiver, another storage backend, or the rule engine. Record **hostname/instance/version** and ingest path; never fix the wrong Prometheus sender when the receiver is rejecting.

### Step 2 — Identify the Labelset

Inspect logs/metric identities safely, capturing `job`, `instance`, `cluster`, and metric labels. If multiple sources collapsed to the same identity via relabeling, fix the collision before considering a window.

### Step 3 — Compare Timestamps

Record:

```text
Sample timestamp of the rejected sample
Maximum timestamp already recorded for that exact series (if observable)
Server's TSDB.MaxTime / cutoff
Arrival time
Actual active window W
```

If past the cutoff, do not expect the current window to save it. If timestamps match with differing values, it is a duplicate conflict rather than simple late data.

### Step 4 — Check Exporter/Receiver Status

```promql
up{job="late-lab"}
```

`up=1` does not guarantee every sample ingested. Also check `prometheus_tsdb_*` counters, scrape reject metrics, application logs, and receiver status. `up=0` points to a separate scrape failure.

### Step 5 — Confirm Effective Configuration

On local lab Prometheus:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
```

Verify `storage.tsdb.out_of_order_time_window` inside `data.yaml`, confirming the right revision reloaded without validation errors.

### Step 6 — Query Raw Samples

```promql
demo_late_value{case="within_window"}[5m]
```

Via the instant API, inspect timestamps in `data.result[].values` (adjust the selector for production). If older samples are missing, compare against the window, retention, TSDB counters, and ingestion logs.

### Step 7 — Investigate Clocks, Labels, and Batching

Inspect explicit source timestamps, NTP, wall-clock jumps, ms/s units, collector queue ordering, retries, and HA duplicate sources. Never raise `W` before ruling out timestamp/identity bugs.

### Step 8 — Monitor Capacity and Query Accuracy

Track accepted OOO samples, too-old rejects, free disk, head memory, WBL replay, compaction, query latency, and rule health. If historical raw queries shift while derived series stay unchanged, inform dashboard/SLO users and establish delayed recomputation workflows where needed.

### Step 9 — Choose the Remedy

| Diagnosis | Preferred action |
| --- | --- |
| Faulty exporter timestamp on real-time metric | Drop explicit timestamp or consider `honor_timestamps:false` |
| Wrong NTP/timezone/units | Fix clocks/unit conversions at the source |
| Valid OOO batches within resource budget | Enable/tune `W` with monitoring |
| Data routinely exceeds `W` | Raise `W` only after benchmarking, or adopt backfill/appropriate ingestion |
| Same timestamp, different value | Fix collision/deduplication; do not widen `W` |
| Relabeling overwrites identity | Fix relabeling/labels |
| Accepted OOO spikes TSDB load | Optimize upstream batching/ordering and capacity/rollouts |
| Late data breaks recording/alerting expectations | Adopt delayed evaluation/reporting semantics |

### Step 10 — Add a Regression Test

Every root cause deserves verification proving:

- Valid sample at latest timestamp is accepted.
- Backward sample within `W` is accepted.
- Sample prior to cutoff is rejected.
- Duplicate timestamp with different value is rejected.
- Metric names/labels do not collide post-relabeling.
- Historical queries reflect accepted late data without assuming recording rules auto-backfill.

Never close an incident merely because OOO log lines stopped; verify **data correctness and any remaining error sources**.

## 31. Calculations and Thought Experiments Before Operations

### 31.1. Cutoff Calculation Does Not Depend on Arrival Time

Suppose:

```text
TSDB.MaxTime = 2026-12-06 10:00:00 UTC
W = 15m
cutoff = 2026-12-06 09:45:00 UTC
```

A sample arrives at **10:10 UTC** carrying timestamp 09:50 UTC. Under the window condition alone, **09:50 ≥ 09:45**, so it **lies inside the window**. Even though arrival lag is 20 minutes, it still satisfies the current cutoff because the formula uses **TSDB.MaxTime**, not arrival time.

**Example caveat:** if between 10:00 and 10:10 TSDB kept ingesting newer samples, `TSDB.MaxTime` will have advanced and the cutoff at append time will be later. Here we assume `TSDB.MaxTime` fixed at 10:00 solely to illustrate the formula—**not** predicting real server progression over 10 idle minutes.

### 31.2. Two Different Series With Reversed Timestamps Between Them

```text
service_latency_seconds{instance="a"} 0.1 @ 10:00:30
service_latency_seconds{instance="b"} 0.2 @ 10:00:15
```

This is not an OOO error merely because `b`'s timestamp is earlier than `a`'s: they have **two distinct labelsets**. An error arises only if global time/head bounds are violated or **the same series** breaks timestamp policy. If the server's `TSDB.MaxTime` sits far ahead, even a brand-new series carrying a very old timestamp can hit out-of-bounds/too-old despite having no prior samples of its own.

### 31.3. Accepting OOO Does Not Put the Sample at the End of the Timeline

```text
Arrival order:
  10:00:00 value=100
  10:00:30 value=130
  10:00:15 value=115  <- arrives last

Timeline when queried:
  10:00:00 value=100
  10:00:15 value=115
  10:00:30 value=130
```

PromQL range queries read by **timestamp**, not arrival order. For a Gauge, values can rise or fall arbitrarily; for a Counter, `rate` handles resets if applicable.

### 31.4. Large Window Still Rejects Duplicates

```text
{job="api"} @10:00:30 value=100
{job="api"} @10:00:30 value=200
```

Whether `W` is 5 minutes or 5 hours, two values at the same series/timestamp conflict. Never widen `W` hoping to overwrite or deduplicate.

### 31.5. Shrinking the Window Does Not Purge Previously Accepted Points

Late samples validly ingested while `W=30m` remain after `W` is lowered to `5m`. Changing `W` governs **future sample acceptance**, not deleting already written points. Stored points remain governed by TSDB compaction, retention, and storage admin operations.

### 31.6. OOO Lag Can Be Negative

If `t_sample > t_arrival`, `arrival − sample` is negative—pointing to clock skew or future-dated samples. Never fold these into a "batch delay" histogram concluding the pipeline is ultra-fast; treat clock/future samples separately.

## 32. Designing an Ingestion Health Dashboard

A TSDB dashboard should show **ingest success**, **valid latency**, and **storage cost**. Panels below are suggestions; not every metric exists in every version or architecture.

| Panel | Query / Basis | Meaning |
| --- | --- | --- |
| Incoming scrapes | `up`, `scrape_samples_scraped`, `scrape_duration_seconds` | Scrape health and exporter sample volume |
| Accepted OOO rate | `rate(prometheus_tsdb_head_out_of_order_samples_appended_total[5m])` | Accepted OOO samples/sec |
| Rejected OOO rate | `rate(prometheus_tsdb_out_of_order_samples_total[5m])` | OOO rejects when support disabled |
| Too-old rate | `rate(prometheus_tsdb_too_old_samples_total[5m])` | Samples rejected past configured cutoff |
| Duplicate rate | `rate(prometheus_tsdb_duplicate_samples_total[5m])` | Duplicate rejects/drops |
| Scrape duplicate/reject | `prometheus_target_scrapes_sample_*` | Scrape-path failures |
| Head series | `prometheus_tsdb_head_series` | Series count in head; cardinality context |
| Ingest samples/s | `rate(prometheus_tsdb_head_samples_appended_total[5m])` | Append throughput |
| WAL/WBL replay | Version-specific replay metrics and logs | Startup/durability impact |
| Disk capacity | Node/container filesystem metrics | Guards against disk exhaustion from blocks/logs |
| Rule health | `prometheus_rule_evaluation_failures_total` | Derived outputs/alerts failing |
| Query latency | Engine/HTTP query metrics and user-facing dashboards | Whether OOO slows queries |

### Mind Labels When Comparing Prometheus HA Replicas

Keep `cluster`/`instance` or appropriate external labels so errors from replicas scraping identical targets are **not double-counted**. When viewing **cluster-wide total workload**, clearly distinguish whether summing two TSDB replicas doubles HA-scraped samples or represents partitioned targets.

### Set Thresholds From Baselines

Twenty OOO samples over 10 minutes may not warrant paging in a cluster ingesting millions of samples/sec where all are accepted. Conversely, 20 too-old rejects may be critical if they represent **all observations** of a key service. Therefore:

1. Alert on reject counts over time and **ratio** relative to throughput.
2. Pinpoint affected sources/teams rather than alerting generically on the whole TSDB.
3. Keep at least one separate signal for **accepted OOO** to track cost trends.
4. Pair with missing-target/missing-metric alerts so complete source loss isn't hidden.

### "Zero Errors" Is Not Proof the Whole System Is Healthy

`increase(prometheus_tsdb_too_old_samples_total[10m])==0` indicates zero rejects **recorded by that metric** in the window, yet if self-scraping stopped, the metric disappeared, or the Counter lacks two samples, the expression returns an **empty vector**. Alerting and dashboards must distinguish **zero** from **No data**.

## 33. Practice Exercises and Answers

### Exercise 1 — Definition of OOO

Series `temp{sensor="a"}` already has a sample at 12:00:30. A new sample arrives with timestamp 12:00:15. Why is it called OOO?

**Answer:** because **the incoming sample's timestamp is earlier than the latest timestamp already recorded for the exact same labelset**. Arrival time does not change the fact that the sample belongs to an earlier historical point.

### Exercise 2 — Default Window

If `storage.tsdb.out_of_order_time_window` is omitted, is the default `30m` or `0s`?

**Answer:** **`0s`** per upstream Prometheus configuration docs, meaning no OOO acceptance window is enabled.

### Exercise 3 — Configuration Syntax

Write the top-level YAML enabling a 30-minute OOO window.

**Answer:**

```yaml
storage:
  tsdb:
    out_of_order_time_window: 30m
```

Do not place this field under `scrape_configs`.

### Exercise 4 — Cutoff Formula

`TSDB.MaxTime` is 12:00:00, and `W=30` minutes. What is the cutoff?

**Answer:** **11:30:00**; the window condition alone is `t_sample >= 11:30:00`.

### Exercise 5 — Sample Exactly on the Boundary

With cutoff 11:30:00, does a sample stamped exactly 11:30:00 lie within the window?

**Answer:** **Yes**, under `>=` comparison, though it still must have no duplicate conflict and pass all other ingestion checks.

### Exercise 6 — Sample One Second Earlier Than Boundary

With cutoff 11:30:00, will 11:29:59 be accepted because it is only one second off?

**Answer:** **No** under the window policy: 11:29:59 is strictly earlier than the cutoff. There is no guaranteed "automatic 1-second grace margin".

### Exercise 7 — Arrival Time vs. Cutoff

`TSDB.MaxTime` remains 12:00, `W=30m`. A sample arrives at 12:10 carrying timestamp 11:40. Under the window condition alone, is it eligible?

**Answer:** **Yes**, because 11:40 is after cutoff 11:30. Assuming `TSDB.MaxTime` stays at 12:00, the check uses `TSDB.MaxTime`, not `arrival_time − 30m`.

### Exercise 8 — Future Timestamp

Wall clock is 12:00, yet a sample pushed `TSDB.MaxTime` to 12:20. With `W=30m`, is a sample stamped 11:45 inside the window?

**Answer:** **No**. Cutoff is `12:20 − 30m = 11:50`, putting 11:45 before the cutoff. Find and fix the source emitting future timestamps instead of merely raising `W`.

### Exercise 9 — Two Series With Equal Timestamps

Samples `req{instance="a"}` and `req{instance="b"}` both carry timestamp 12:00:00 with different values. Is this a duplicate timestamp conflict?

**Answer:** **No**, because their labelsets differ. Collisions occur only if ingestion/relabeling merges them into the **same metric name + labels**.

### Exercise 10 — Same Labelset, Same Timestamp, Different Value

`req{instance="a"} 100 @12:00:00` is stored. A sample `req{instance="a"} 200 @12:00:00` arrives with `W=5m`. Can it overwrite?

**Answer:** **No**. That is a duplicate timestamp conflict. The window permits **older samples with different timestamps**, never overwriting an existing timestamp's value.

### Exercise 11 — Same Timestamp, Same Value

If you resend the same labelset, same timestamp, and same value, will TSDB store two separate samples at that timestamp?

**Answer:** Do not assume so. Depending on ingestion path/version, it is treated as idempotent/no-op or ignored; time series have no semantics for storing "two identical points at the exact same timestamp" as two events.

### Exercise 12 — `honor_timestamps: false`

A real-time exporter emits buggy explicit timestamps. What does setting `honor_timestamps:false` do?

**Answer:** On the **scrape path**, Prometheus ignores explicit exporter timestamps and assigns scrape time. This works well for current-state metrics, yet loses original event-time semantics when sources emit historical measurements.

### Exercise 13 — Remote Write

A Prometheus sender receives HTTP 400 `out of order` from a remote receiver. Does changing the window on the **sender TSDB** fix it?

**Answer:** **No**. Identify which **receiver** is rejecting samples and check that backend's contract. A sender's window does not configure a separate receiver.

### Exercise 14 — Batches Arriving Out of Order

Batch A has timestamps 12:00:00..12:00:20; batch B has 12:00:30..12:00:50. B arrives before A for the same series with no duplicates. Can the window help?

**Answer:** **Yes**, provided A's samples lie within the configured cutoff and the receiver supports OOO. This is a valid late-data use case, unlike clock bugs or duplicate conflicts.

### Exercise 15 — WAL and WBL

Why shouldn't you delete `wbl/` to "fix" OOO warnings?

**Answer:** The WBL provides durability/logging for OOO data in supporting releases; deleting it manually can break recovery and lose samples. Fix the data source/config using version-appropriate backup/recovery workflows.

### Exercise 16 — Does OOO Change Past `query_range` Results?

An older sample was just validly ingested. Can re-running a historical query yield a different result?

**Answer:** **Yes**. Queries evaluate over samples by timestamp, so newly arrived late data alters range outputs, `rate`, and derived calculations **when queried afterward**.

### Exercise 17 — Prior Recording Rule

A recording rule produced a p95 sample at 12:05. At 12:07, a raw sample stamped 12:03 arrives. Is the recorded p95 sample at 12:05 automatically overwritten?

**Answer:** **No**. Recording rules run on schedule and do not recompute all past evaluations when raw data arrives late. Use delayed evaluation, reporting delays, or a dedicated backfill if business requirements demand it.

### Exercise 18 — Real-Time Alerting

A threshold alert at 12:05 did not fire due to missing data. A past sample arrives at 12:07. Does Prometheus send a retroactive notification for 12:05?

**Answer:** **No**. Alerting rules do not re-evaluate past timestamps to issue retroactive pages. The OOO window is an ingestion policy, not a "retroactive alert engine".

### Exercise 19 — `query_range` With `step=1s`

An exporter scrapes every 10 seconds. `query_range` with `step=1s` returns 100 points for a series. Did TSDB ingest 100 raw samples?

**Answer:** **No**. Range queries evaluate expressions at each step and repeat identical samples across steps. Use an **instant query with a range-vector selector `metric[W]`** or `count_over_time(metric[W])` to check raw sample counts in the window.

### Exercise 20 — Inspecting Raw Sample Timestamps

To view original Gauge samples over 5 minutes, which expression should you send to `/api/v1/query`?

**Answer:**

```promql
demo_late_value{case="within_window"}[5m]
```

The API returns `resultType="matrix"` with `data.result[].values` listing raw sample timestamps and values in range.

### Exercise 21 — Sample Timestamp Units

In classic exposition, what unit is timestamp `1765000000000`? How does the Prometheus JSON API represent timestamps?

**Answer:** Exposition timestamps are **Unix milliseconds**; the Prometheus API/PromQL represents time in **Unix seconds** (potentially fractional).

### Exercise 22 — Two-Prometheus Lab

Why does the lab use two exporters rather than one shared exporter counting `scrape_round` for both Prometheus servers?

**Answer:** With a shared exporter, scrapes from either server increment the same round counter, giving the two servers **different rounds** and breaking direct comparison. Two isolated processes make comparing `0s` vs. `5m` meaningful.

### Exercise 23 — Reading TSDB Counters

A Prometheus shows accepted-OOO rising while rejected-OOO stays flat. Can you assume zero late samples exist?

**Answer:** **No**. Valid late data that **got accepted** raises the accepted counter without raising rejections. Monitor both.

### Exercise 24 — Too Old When Window Enabled

`W=5m` and valid data consistently arrives 11m late. Is raising `W` to 12m guaranteed to solve everything?

**Answer:** **No**. Cutoff depends on `TSDB.MaxTime` (which future timestamps can push forward); you must also benchmark head memory, WBL, compaction/query costs, data contracts, and recording/alerting consistency. An import/backfill or suitable remote backend may be needed.

### Exercise 25 — Retention

TSDB still holds 7-day-old data; `W=5m`. Can you append a new sample stamped 7 days ago simply because retention still covers 7 days?

**Answer:** **No**. Retention governs how long already stored data stays; the OOO window governs whether an **incoming** sample with an old timestamp can be appended.

### Exercise 26 — Dynamic Labels to Dodge Conflicts

Someone proposes adding `arrival_timestamp` as a label on every sample so samples never share a series. Should you do it?

**Answer:** **No**. It turns nearly every sample into a distinct time series, exploding cardinality and breaking PromQL semantics. Fix ordering/labels at the source.

### Exercise 27 — Metric `prometheus_tsdb_too_old_samples_total`

When is this metric particularly useful?

**Answer:** When the **OOO window is enabled**, yet incoming samples fall prior to the cutoff and get rejected. With the window disabled, errors increment out-of-order or out-of-bounds counters instead.

### Exercise 28 — `promtool check config` Passes

After validation passes and reload succeeds, can you declare late data is now properly ingested?

**Answer:** Not yet. Verify effective config via `/api/v1/status/config`, accepted/rejected counters, raw samples with timestamps, logs, and resource impact. `promtool` checks syntax/schema, not data business semantics.

### Exercise 29 — Comparing Two Prometheus HA Replicas

Replica A has `W=30m` and replica B has `W=0s`; both scrape the same OOO-emitting source. Can data across the two replicas diverge?

**Answer:** **Yes**. A ingests late samples B rejects, causing queries, alerts, and remote write to differ. Keep HA configs uniform or document intentional differences, and check backend deduplication.

### Exercise 30 — Choosing the Optimal Fix

OOO errors stem from a Java exporter bug passing `System.currentTimeMillis()/1000` into text exposition **where Prometheus expects milliseconds**. What is the top-priority fix?

**Answer:** Fix the **timestamp unit at the exporter**, or drop explicit timestamps if data is real-time. Enabling an OOO window will not cure a timestamp unit bug, which puts samples back near 1970 or corrupts timelines completely.

## 34. Configuration, Observability, and TSDB Protection Checklist

### A. Time and Series Identity

- [ ] Identify exact **metric name + final labelset** of failing series; never conflate targets with distinct labels.
- [ ] Distinguish **sample timestamp**, arrival time, per-series latest timestamp, and **TSDB.MaxTime**.
- [ ] Verify exposition timestamps in **Unix milliseconds** and API timestamps in **Unix seconds**.
- [ ] Understand OOO means timestamp earlier than the latest recorded timestamp **for that same series**, not merely arriving late at the server.
- [ ] Never confuse same-timestamp samples **across different labelsets** with duplicate conflicts.
- [ ] Never treat a same-timestamp **different-value** sample as an allowed historical overwrite.
- [ ] Know that when `W > 0`, `t_sample >= TSDB.MaxTime − W` still requires passing all other validations.
- [ ] Remember default `W` is `0s`, not `30m`.
- [ ] Check for future-dated samples, NTP sync, timezones, and ms/s conversion bugs.
- [ ] Distinguish out-of-order, out-of-bounds, too-old, and duplicate timestamp in logs/metrics.

### B. Upstream and Ingest Path

- [ ] Identify whether scrapes with explicit timestamps, OTLP receiver, or remote-write receiver perform the append.
- [ ] If an exporter emits explicit timestamps for real-time metrics, consider omitting them or scoped `honor_timestamps:false`.
- [ ] Never use `honor_timestamps:false` when preserving historical event timestamps is mandatory.
- [ ] Check collector batching, reordering, retries, parallel senders, and HA replica labels.
- [ ] Check duplicate scrape targets, target/metric relabeling, and recording rules colliding on labelsets.
- [ ] Never add arrival timestamps or request IDs as labels to bypass OOO; avoid cardinality explosions.
- [ ] Never change a sender's window expecting a remote receiver's policy to change.
- [ ] Fix clock, timestamp unit, label collision, and duplicate conflict bugs **before widening `W`**.

### C. Storage and Rollout

- [ ] Place `storage.tsdb.out_of_order_time_window` under **top-level `storage`**.
- [ ] Size `W` from **valid** latency distributions, noting `TSDB.MaxTime` vs. wall clock.
- [ ] Verify `promtool check config` on the target version/image and effective config via `/api/v1/status/config`.
- [ ] Document reload/rollout steps, authorization, and safe rollback.
- [ ] Remember OOO window **does not alter retention** and does not replace multi-day backfills.
- [ ] Assess head memory, WBL/WAL, disk, compaction, replay, query latency, and quotas.
- [ ] Never delete WAL/WBL/TSDB blocks to "silence" OOO warnings.
- [ ] Ensure HA replica policies align with topology, ownership, and query/dedup semantics.

### D. Monitoring and Query Correctness

- [ ] Monitor `prometheus_tsdb_head_out_of_order_samples_appended_total` for **accepted** late samples.
- [ ] Monitor `prometheus_tsdb_too_old_samples_total` for samples past cutoff when enabled.
- [ ] Monitor `prometheus_tsdb_out_of_order_samples_total` and `prometheus_tsdb_out_of_bound_samples_total` when disabled.
- [ ] Monitor `prometheus_tsdb_duplicate_samples_total` and scrape-path duplicate counters.
- [ ] Distinguish **missing metrics** from genuine 0 counters or `increase` lacking samples.
- [ ] Check `up`, target inventory, exporter logs, and receiver HTTP errors alongside TSDB metrics.
- [ ] Use instant queries with `metric[5m]` to inspect **raw sample timestamps** rather than treating `query_range` points as ingested raw samples.
- [ ] Remember raw historical queries can shift once late samples arrive.
- [ ] Remember recording rules **do not automatically recompute history** and alerting rules **do not fire retroactively**.
- [ ] Use delayed evaluation/reporting policies when finalizing SLOs/history after late data settles.
- [ ] For native histograms, test schemas/counter-reset/OOO semantics for your exact version without equating them to exemplars.
- [ ] Maintain regression tests/alerts for rejects, accepted OOO, rule evaluation health, and disk usage.

### E. Testing the 0s vs. 5m Lab

- [ ] Use two **separate** TSDB volumes and two **separate** exporter processes.
- [ ] Keep `honor_timestamps:true` and avoid manually curling exporters and skewing `scrape_round`.
- [ ] Observe round-1 in-order samples accepted on both servers.
- [ ] Observe 20s-back OOO sample accepted **on ON** and rejected **on OFF** while inside the window.
- [ ] Observe too-old and same-timestamp different-value samples still rejected even at `W=5m`.
- [ ] Compare **accepted/rejected counters**, labels, and raw timestamped samples—not just `up` or log warnings.
- [ ] Never expect identical millisecond sample timestamps across two asynchronous exporters/scrapers.
- [ ] Remember after 5 minutes, initial samples slide out of the `[5m]` range selector.
- [ ] Never point synthetic timestamp experiments at production volumes or endpoints.

## 35. Stopping the Lab, References, and Conclusion

### Stop Containers While Keeping Volumes for Comparison

Inside `prometheus-ooo-window-lab`:

```bash
docker compose down
```

This stops and removes the Compose project's containers/network while **preserving named volumes by default**. Consequently, if you restart exporters, in-process `scrape_round` resets to 1 while older samples and labels remain in TSDB volumes—you will **not** get a clean-slate experiment. To re-run cleanly in isolation, create a **new Compose project/volumes**, adjust host ports if needed, or follow cleanup policies strictly for **verified lab volumes**. Never run `docker compose down --volumes` on production or unverified projects.

### Quick-Reference Case Cards

| Case | Takeaway |
| --- | --- |
| Default config without `W` | `out_of_order_time_window = 0s` |
| Enabling `W=5m` | Permits eligible OOO/out-of-bounds samples **within cutoff** |
| Cutoff | `t_sample >= TSDB.MaxTime − W` |
| Sample earlier than cutoff | Rejected as too old under OOO-enabled semantics |
| Same timestamp + different value, same series | Duplicate conflict; window never overwrites |
| Two samples, same timestamp, different labels | Two separate series; not a duplicate conflict |
| Exporter timestamps in wrong unit | Fix at source or drop if event time unneeded |
| Collector batches/retries reorder samples | Consider window after verifying valid payloads |
| Future timestamp pushes `TSDB.MaxTime` ahead | Shifts cutoff forward and increases rejects |
| Scrape `honor_timestamps:false` | Stamps scrape time, losing original event time |
| Accepted OOO rises | Late samples ingested; does not mean data loss |
| Too-old/duplicate rejects rise | Samples rejected; root-cause investigation needed |
| Raw historical query shifts | Late data updated past timestamps |
| Previously written recording rule | Does not backfill/recompute past timestamps |
| Previously evaluated alerting rule | Does not dispatch retroactive notifications |
| 15-day retention and `W=5m` | Does not allow appending samples 15 days in the past |
| Very wide `W` | Must benchmark memory/disk/WBL/compaction; never free |

### Official Documentation for Version Verification

- **Prometheus Configuration — `storage.tsdb.out_of_order_time_window`:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Prometheus — Using Prometheus as an OpenTelemetry backend:** https://prometheus.io/docs/guides/opentelemetry/
- **Prometheus Storage:** https://prometheus.io/docs/prometheus/latest/storage/
- **Prometheus Data Model:** https://prometheus.io/docs/concepts/data_model/
- **PromQL Querying Basics:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **PromQL Functions: `rate`, `increase`, `timestamp`, `count_over_time`:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus HTTP API — `query`, `query_range`, `status/config`:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Prometheus Native Histogram specification:** https://prometheus.io/docs/specs/native_histograms/
- **Prometheus Remote Write 2.0 specification:** https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/
- **PromLabs — Understanding duplicate and out-of-order timestamp errors:** https://promlabs.com/blog/2022/12/15/understanding-duplicate-samples-and-out-of-order-timestamp-errors-in-prometheus/

The Prometheus, OTLP, remote write, native histogram, and TSDB ecosystems continue evolving across releases. Never assume every self-monitoring metric, field name, histogram feature, or file layout matches across all versions/backends. Always verify your **running Prometheus version**, effective config, live logs/metrics, and receiver support before applying `latest` guidance.

**Conclusion:** Prometheus TSDB is optimized for monotonically increasing sample writes. When valid telemetry arrives late due to batching, retries, or multi-collector shipping, `storage.tsdb.out_of_order_time_window` enables ingesting eligible out-of-order samples within a threshold relative to **TSDB.MaxTime**, preserving **original event timestamps** rather than shifting them to arrival time. This setting never authorizes overwriting conflicting values at the same timestamp, never fixes collapsed labels, never extends retention, never backfills recording rules, and never fires retroactive alerts. Safe rollout requires verifying **sources and labelsets**, the cutoff formula, clocks/units, accepted-OOO and reject counters, measuring head/WBL/compaction costs, verifying raw PromQL samples, and keeping a rollback plan. Only by clearly separating **valid late data**, **too-old data**, and **conflicting data** can Prometheus preserve reliable history without masking ingestion bugs in your observability pipeline.
