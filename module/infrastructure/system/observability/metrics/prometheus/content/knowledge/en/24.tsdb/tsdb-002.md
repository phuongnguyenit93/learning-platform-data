# Head Block, Chunks, WAL, and New Sample Ingestion

## 1. Problem: Where Does Prometheus Store a Sample from an Exporter?

You have just deployed an exporter for a payment service. The `/metrics` endpoint returns:

~~~text
# HELP checkout_requests_total Total checkout requests.
# TYPE checkout_requests_total counter
checkout_requests_total{route="/api/checkout",status="200"} 15807
checkout_requests_total{route="/api/checkout",status="500"} 42
~~~

Prometheus scrapes successfully, yet after the storage host restarts, Grafana dashboards still need to query most of the previously recorded samples. At another time, `wal/` grows large; someone considers deleting it thinking "the data is already in chunks". That action risks losing data waiting to be converted into a block.

To operate Prometheus safely, you must understand the roles of four components:

- **Head block (Head):** the recent data region still open for writes, consisting of in-memory index structures and new/active chunks.
- **Chunks:** a format grouping multiple samples of **one time series** for efficient compression and retrieval; exists both as Head chunks and chunks inside blocks on disk.
- **Write-ahead log (WAL):** a log for recovering recent appends after a crash/restart; not optimized for historical queries.
- **Persistent TSDB blocks:** largely immutable block directories containing chunks, index, and metadata for a time range; produced by flushing data from the Head and subsequent compactions.

This lesson belongs to the **TSDB** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module: operating Prometheus from time-series collection (scrape, discovery, relabeling), label design, and PromQL to rules, storage, Grafana, performance, and cardinality.

**Objectives:** After this lesson, you can explain the lifecycle of a new sample; know why Head, `chunks_head/`, and `wal/` coexist; inspect on-disk storage structures without corrupting data; analyze Counter resets, duplicate/out-of-order samples, memory/disk, and recovery; and practice with Docker Compose using persistent volumes.

## 2. From Metric to Time Series and Sample

Prometheus stores **time series**, not the entire `/metrics` text payload as a single document. A series is identified by **metric name + labelset**:

~~~text
checkout_requests_total{service="checkout",route="/api/checkout",status="200",instance="api-a:8000"}
checkout_requests_total{service="checkout",route="/api/checkout",status="500",instance="api-a:8000"}
checkout_requests_total{service="checkout",route="/api/checkout",status="200",instance="api-b:8000"}
~~~

These three lines represent **three distinct series**, even though the metric name is the same. Each series consists of samples of the form:

\[
(\text{timestamp},\ \text{value})
\]

Example of a Counter series:

~~~text
Series: checkout_requests_total{instance="api-a:8000",status="200",...}

timestamp UTC              value
2026-12-06T03:00:00Z       15100
2026-12-06T03:00:15Z       15137
2026-12-06T03:00:30Z       15189
2026-12-06T03:00:45Z       15215
~~~

If the exporter does not supply an explicit timestamp (the common case), Prometheus attaches a timestamp corresponding to the scrape. When an exporter provides timestamps and configuration trusts them, timestamp semantics may differ; inspect `honor_timestamps` and input data quality when investigating sample ordering errors.

In TSDB, what matters is **series identity**, **timestamp**, and **value**, not the text formatting emitted by the exporter. Native histograms also have a more complex sample type than ordinary floats; Head/WAL/chunk concepts still apply, though specific encodings differ.

### 2.1. A Quick Cardinality Calculation

Suppose a metric has 4 services, 10 instances per service, 20 route templates, 5 HTTP methods, and 4 status classes:

\[
4\times10\times20\times5\times4=16{,}000\ \text{series}
\]

**if every combination actually occurs**. With a 15-second scrape interval:

\[
16{,}000\times\frac{60}{15}=64{,}000\ \text{samples/minute}
\]

for that metric alone, excluding histogram buckets, metadata, and other metrics. Higher cardinality increases both the number of series the Head must manage and the workload for WAL ingestion, index/chunks, and query execution. Designing `route="/orders/{id}"` instead of `route="/orders/12345"` is a **storage** decision, not merely dashboard aesthetics.

## 3. Journey of a New Sample: Discovery → Scrape → Head/WAL → Block

~~~mermaid
flowchart TD
    SD["Target discovery + target relabeling"] --> SCR["Scrape /metrics from exporter"]
    SCR --> PARSE["Parse + check limits / timestamps"]
    PARSE --> MR["Metric relabeling / select kept samples"]
    MR --> ID["Identify series from metric name + labels"]
    ID --> APPEND["TSDB appender: check ordering / write transaction"]
    APPEND --> HEAD["Head: active series, index, chunks"]
    APPEND --> WAL["WAL: recovery records"]
    HEAD --> MCH["Old Head chunks memory-mapped / chunks_head"]
    HEAD --> COMPACT["Close Head data by time window"]
    MCH --> COMPACT
    COMPACT --> BLK["Persistent block: chunks + index + meta.json"]
    BLK --> BC["Compaction into larger blocks / retention"]
    HEAD --> Q["Query engine: recent data"]
    BLK --> Q
    Q --> GF["PromQL / recording/alerting / Grafana"]
~~~

This diagram shows the **logical flow**; it does not prescribe the exact internal write/`fsync` sequence or imply that every sample passes synchronously through every arrow. Implementation details depend on the Prometheus version.

### 3.1. Discovery and Relabeling Stage

Prometheus discovers targets via `static_configs`, Kubernetes SD, or other discovery mechanisms. `relabel_configs` processes target labels before scraping, while `metric_relabel_configs` can alter or drop samples after scraping and before ingestion.

Example:

~~~yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
        labels:
          service: checkout
          environment: prod
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
~~~

A `debug_*` metric dropped during metric relabeling **does not create new application samples in TSDB**. This differs from a sample that was ingested and later deleted by retention. If a metric query returns empty, check scrape output and relabeling before concluding a block/WAL error.

### 3.2. Scrape and Ingestion Validation

A single scrape can contain thousands of samples. Prometheus validates metric names, labels, sample types, timestamps, and constraints before writing to TSDB. Limits such as `sample_limit` or label limits can cause a scrape to be rejected by policy. Successful scrapes are usually indicated by `up=1`; when scraping fails, `up=0` for a still-managed target.

**Note:** `up` is a metric generated by Prometheus on scrape, not a line the exporter must emit. `up=1` indicates the metrics collection path succeeded, not that all business requests were measured or that the service is functioning properly.

### 3.3. TSDB Appender and Commit

After identifying valid series and samples, TSDB uses an appender to record the samples. Conceptually:

1. Identify or create the **series identity** based on metric name and labelset.
2. Check whether the timestamp is valid for the series and the Head's accepted time range.
3. Append samples into Head structures, creating or continuing chunks over time.
4. Write the WAL records required to **replay** recent data after a crash.
5. Commit a write batch, making data subject to TSDB persistence and visibility mechanisms.

Do not assume this always translates to **five sequential syscalls** or that each sample is `fsync`ed to disk before a scrape returns success. Power-loss durability and flush behavior depend on the storage environment, filesystem, and version.

### 3.4. Queries Read Both Recent and Historical Data

When Grafana runs:

~~~promql
sum by (service) (
  rate(checkout_requests_total{environment="prod"}[5m])
)
~~~

the engine can read data from both the **Head** (recent) and **persistent blocks** (older) to answer, depending on the time range. Dashboards do not explicitly specify "read WAL" or "read chunk"; selecting the data source is handled by TSDB and the query engine.

## 4. What Is the Head Block?

### 4.1. Head Is the Open Write Region

The Head manages relatively recent TSDB data, typically including:

- Maps/indexes to identify active series and search by labels.
- Postings/symbols structures and metadata for querying.
- **Active chunks** currently receiving new samples.
- Recent chunks that are no longer active yet still belong to the Head, which may be **memory-mapped from files on disk** depending on design/version.
- Information related to timestamps, series references, and sample ordering.

In typical TSDB design, the Head holds recent data, usually around **a few hours**, and eligible time ranges are compacted into on-disk blocks. Do not interpret "Head ~2 hours" as a strict guarantee that every sample aged 2h00m01s has immediately moved into a block: scheduling/compaction, block duration, and ingestion can shift the boundary.

### 4.2. "Head Block" Is Not an Ordinary ULID Block Directory

On disk, you may see:

~~~text
/prometheus/
  wal/
  chunks_head/
  01XXXXXXXXXXXX.../
  01YYYYYYYYYYYY.../
~~~

`wal/` and `chunks_head/` serve the Head's recent data. ULID-named directories are **persistent blocks** already created. Do not call `chunks_head/` "a ULID block currently being written"; Head and persistent blocks play different roles.

### 4.3. Head Does Not Live Entirely in RAM

The mental shortcut "Head = RAM" helps quick recall but is imprecise. **Series index structures and active chunks** consume memory; older chunks belonging to the Head can be written to `chunks_head/` and memory-mapped. The WAL is also on-disk files.

Therefore:

- Increasing **active series** can raise RAM/CPU even if samples per series is low.
- Increasing samples/second grows WAL/chunk data and drives write/compaction work.
- `chunks_head/` disk usage does not mean all of its contents stay permanently in resident RAM simultaneously.
- RAM pressure cannot be explained solely by `du -sh /prometheus`; inspect Head metrics, process memory, and query workload.

### 4.4. A Series Vanishing from Scrapes Does Not Immediately Erase Its Identity

After a rollout, an old target may leave service discovery. Prometheus stops receiving new samples for the series with `instance="old-pod:8000"`, yet already written data remains in the Head or blocks until handled by retention/compaction. The old series can become stale for **instant queries**, while range queries can still read historical samples over certain intervals.

Do not equate the number of series returned by an instant query with the **total number of series still held in the TSDB Head**.

## 5. Chunks: How Many Samples Are Compressed Together

### 5.1. A Chunk Belongs to One Series, Not a Metric Family

Suppose:

~~~text
checkout_requests_total{instance="a",status="200"}:
  t0=100, t1=115, t2=120, t3=138, ...

checkout_requests_total{instance="a",status="500"}:
  t0=1, t1=1, t2=2, t3=2, ...
~~~

Each series has its own chunk progression. One chunk holds **many samples of one series**, never mixing 200/500 values or multiple instances into the same series stream. A `sum by(service)` query is an aggregation at query time or recording rule evaluation, **not chunks merging labels on write**.

### 5.2. Why Is Compression Needed?

Time series commonly exhibit:

- Relatively regular timestamps (e.g., every 15 seconds), enabling efficient delta encoding of timestamps.
- Float values changing in structured ways, allowing XOR/delta compression and related encodings.
- Many samples stored in a data unit that can be scanned/seeked by time range.

Classic float samples are stored by Prometheus using time-series-optimized chunk encodings, commonly referred to as **XOR encoding**. Native histogram samples have their own encoding and structure; do not assume every sample compresses to 8 bytes or that every chunk holds an exact fixed number of observations.

### 5.3. Active Chunk, Head Mmap Chunk, and Block Chunk

| Type / Location | Role | Operational characteristics |
| --- | --- | --- |
| **Active Head chunk** | Receives new samples for a series | Involves RAM and continuous writes |
| **Memory-mapped Head chunk** in `chunks_head/` | Holds older chunks still belonging to Head | Resides on disk and can be memory-mapped for reads |
| **Persistent block chunk** in `<ULID>/chunks/` | Holds data compacted into a block | Largely immutable, queried via index/chunks |

An important distinction: **the WAL is also on disk, yet it is not a chunk store for historical queries**. Chunks are optimized for storing compressed samples and range reads; the WAL is optimized as a recovery write log.

### 5.4. Chunk Size and Thresholds Are Not Data Contracts

You may see "a float chunk typically holds around 120 samples" in TSDB implementation notes. That is an **implementation detail/heuristic dependent on encoding, version, and sample type**, not a constraint that applications or exporters must satisfy. Chunks can close based on sample count, time span, encoding transitions, and other conditions.

Do not plan retention or estimate disk capacity using a formula like "every 120 samples is a fixed file", because real usage includes index, symbols, metadata, WAL, Head mmap chunks, checkpoints, and compaction overhead.

## 6. WAL: The Log for Recovering Active Write Data

### 6.1. What Is Inside the Write-Ahead Log?

The WAL stores the records TSDB needs to **restore Head state** after a restart. Logically, these include:

- Information about newly seen **series** and their labelsets.
- **Sample** records referencing series and timestamps.
- Other record types supporting sample types/TSDB behaviors by version.

The WAL is not a human-readable log file you can open in a text editor to inspect exposition lines. It is a **segmented binary structure**. Never edit, truncate, or delete it manually while Prometheus is running.

### 6.2. Why Does the WAL Exist When Chunks Already Exist?

Two different purposes:

| WAL | Chunks |
| --- | --- |
| Logs recent changes for recovery | Stores multiple compressed samples for querying |
| Supports replay after a crash when Head needs restoration | Serves as range-readable time-series data |
| Written in segments/checkpoints | Grouped/closed into chunks belonging to Head or persistent blocks |
| Write path for recent uncompacted data | Holds recent/historical data organized by series and time |

Chunks alone are not enough to reconstruct all recently committed series definitions and samples. The WAL alone is not an efficient format for querying long ranges. **Head, WAL, and chunks work together to provide fast writes, efficient reads, and crash recovery.**

### 6.3. Segments and Checkpoints

In many Prometheus versions, `wal/` contains sequentially numbered segments, for example:

~~~text
/prometheus/wal/
  000000000
  000000001
  000000002
  ...
  checkpoint.000000XYZ/
~~~

Exact naming, segment count, size per segment, and checkpoint creation depend on version/configuration. Documentation often describes segments of roughly **128 MiB by default** in traditional Prometheus versions; do not treat this number as a hard cap on the entire WAL directory.

Checkpoints store condensed state needed to reduce the log volume that must be replayed when older segments can be discarded. **Never manually delete segments that "look old"**: checkpointing and WAL truncation are part of the TSDB lifecycle tied to compaction and recovery safety.

### 6.4. The WAL Uses Disk Space Even with Very Short Retention

Suppose you configure:

~~~text
--storage.tsdb.retention.time=6h
~~~

This does not mean the data directory only needs bytes equal to "6 hours of compressed samples in blocks". The WAL, Head mmap chunks, blocks currently compacting, temporary data, and overhead can occupy significant space beyond that estimate.

Even with size-based retention, **headroom** is required so WAL/compaction can run and the filesystem does not fill up. Depending on the Prometheus version, size retention has specific accounting scope and enforcement rules, so do not treat it as a byte-exact cap on total disk usage.

### 6.5. Durability Does Not Mean "Impossible to Lose Any Sample"

The WAL reduces the risk of losing recent data if the process crashes, but it does not replace:

- Volumes/disks with proper flush and persistence guarantees.
- Appropriate backup/snapshot procedures.
- Prometheus HA configurations or shipping data to long-term storage when required.
- Monitoring for write errors, disk-full conditions, and corruption.

If physical disk failure, filesystem data loss, volume deletion, or direct manipulation of WAL/chunk files occurs, samples can still be lost. Do not describe the WAL as guaranteeing **exactly-once, zero-loss** behavior in all scenarios.

## 7. Crash, Restart, and Recovering Head via WAL

### 7.1. Conceptual Recovery Flow

~~~mermaid
flowchart TD
    A["Prometheus restarts"] --> B["Open TSDB and persistent blocks"]
    B --> C["Read metadata / Head mmap chunks"]
    C --> D["Replay valid WAL/checkpoints"]
    D --> E["Restore series refs, timestamps, and Head"]
    E --> F["Resume scraping and evaluation"]
    F --> G["PromQL queries resume"]
~~~

Internal ordering can vary across versions; the diagram highlights component roles. When the WAL is large or there are very many active series, replay can consume substantial CPU, RAM, and I/O. This is one reason high-cardinality workloads increase **startup time**.

### 7.2. Three Frequently Confused Disruption Types

1. **Restarting the Prometheus container while preserving the TSDB volume:** validly stored data on the volume can be opened/replayed, though there will be a scrape gap during the process downtime.
2. **Restarting the application/exporter:** application Counters usually reset to 0; Prometheus retains samples from before and after the restart if scraping continues. `rate()` handles detectable resets—the WAL does not adjust Counter values.
3. **Deleting the TSDB volume and starting a fresh Prometheus:** old local data is genuinely gone; WAL/Head/blocks in the old volume are lost. Prometheus cannot reconstruct history from a currently running exporter.

### 7.3. WAL Replay Cannot Fill Samples Never Scraped

If Prometheus was down from 10:00 to 10:03, any Counter changes on the exporter during that interval **are not retroactively recorded as samples at the missed 15-second ticks**. When scraping resumes, it reads the current Counter value and writes a new sample.

If the Counter kept increasing monotonically, an `increase()` calculation over a wide-enough window can partially estimate the total change across the gap, but it cannot recover exact per-second behavior or burst timing while Prometheus was stopped.

### 7.4. Why Not Delete the WAL to Start Up Faster?

Deleting the WAL can lose Head data not yet persisted into blocks and cause consistency/recovery issues. **This is not a routine troubleshooting step.** When WAL corruption is suspected:

1. Record the Prometheus version, error logs, and volume capacity/health.
2. Preserve a copy/backup of critical data and halt risky mutations.
3. Consult official guidance specific to the error and version.
4. Create an approved recovery plan, testing on a copy if possible.

Learners should never use `rm -rf /prometheus/wal` or edit live blocks/chunks as a "quick test command".

## 8. How Do Persistent Blocks and Compaction Relate to Head?

### 8.1. What Does a Block Store?

An on-disk persistent block can have a layout like:

~~~text
/prometheus/
  01JEXAMPLEBLOCKULID00000001/
    meta.json
    index
    chunks/
      000001
      ...
    tombstones
  wal/
  chunks_head/
~~~

The ULID directory name above is **illustrative** (not a validated ULID). Actual files/names and the presence of `tombstones` can vary by block/version:

- `meta.json`: block metadata such as `minTime`/`maxTime` bounds, compaction information, and other fields.
- `index`: index linking labels/series to chunks for querying.
- `chunks/`: compressed chunk data files for series.
- `tombstones`: data marking logically deleted ranges when series/interval deletions occur via TSDB mechanisms.

A block is largely **immutable after creation**, with exceptions around tombstones/management mechanisms. Compaction typically writes a **new block** from input blocks and replaces them via engine coordination rather than mutating old chunks in place.

### 8.2. When Does Data Leave the Head?

Prometheus typically builds initial blocks covering roughly **2 hours under traditional default configuration**, and later merges them into larger blocks. This behavior is governed by **TSDB policy and version**, not a rigid timer that flushes the entire Head every two hours on the dot.

When Head persists a time range into a block:

1. Relevant chunks/series are read.
2. A new block with chunks, index, and metadata is written consistently.
3. Once the new block is ready, eligible older Head/WAL data is gradually freed/truncated according to the workflow.
4. Queries running during the transition receive a consistent view managed by the engine.

Never manually move `chunks_head` files into a ULID directory or delete WAL segments based on guessed timing.

### 8.3. Inter-Block Compaction

Over longer periods, TSDB can merge multiple small blocks into larger blocks to optimize query/index performance and storage efficiency. Compaction is also when certain changes like tombstones are applied, depending on design.

Operational consequences:

- Periodic CPU/I/O spikes during compaction runs.
- Disk headroom required because the new block can **temporarily coexist** with source blocks.
- When storage is full, compaction can fail, leading to data/backlog buildup and ingestion disruption risk.
- The number of block directories does not scale directly with current active series count.

### 8.4. Retention Is Not WAL Truncation

**Retention** is the policy removing old data after an age or size threshold is reached. **WAL truncation/checkpointing** manages the recovery log for the Head. The two relate through data age and compaction, yet they are not identical.

Example:

~~~text
retention.time = 15d
head/compaction typically processes recent data over a few hours
WAL keeps the log records required for Head recovery
blocks older than retention are removed per policy
~~~

You cannot set 15-day retention expecting all WAL segments to be kept for 15 days, nor set 6-hour retention expecting the WAL to shrink to an exact 6-hour disk footprint.

## 9. TSDB Directory Structure: Read Correctly and Never Edit by Mistake

Example after Prometheus has run long enough:

~~~text
/prometheus/
├── lock
├── queries.active
├── wal/
│   ├── 000000123
│   ├── 000000124
│   └── checkpoint.000000122/
├── chunks_head/
│   ├── 000001
│   └── 000002
├── 01J.../
│   ├── chunks/
│   ├── index
│   └── meta.json
└── 01K.../
    ├── chunks/
    ├── index
    └── meta.json
~~~

**This is an illustrative layout, not a snapshot of a live machine.** A freshly started directory may not yet have `chunks_head/` or ULID blocks, and filenames, locks, and WAL checkpoints change continuously.

| Path | Purpose | Can it be modified/deleted directly? |
| --- | --- | --- |
| `/prometheus/wal/` | Head recovery log | **No**, especially while the process is running |
| `/prometheus/chunks_head/` | Mmapped chunks belonging to Head | **No**, easily causes data loss/corruption |
| `/prometheus/<ULID>/` | Persistent blocks by time range | **No**; managed via TSDB/retention |
| `/prometheus/<ULID>/index` | Series/chunk index | No |
| `/prometheus/<ULID>/chunks/` | Compressed chunks | No |
| `/prometheus/<ULID>/meta.json` | Block metadata | Read-only inspection only; never edit manually |
| `/prometheus/lock` | Prevents multiple processes writing the same directory | Never delete to "force two Prometheus instances to run" |

**Never run two Prometheus processes writing directly to the same TSDB data directory.** For HA, run two instances with separate storage and place an appropriate query/deduplication layer above them.

## 10. Samples Rejected During Ingestion

### 10.1. Out-of-Order Samples

Consider the same series:

~~~text
t=100, value=42      already written
t=115, value=46      already written
t=110, value=44      arrives late
~~~

Under **default** ingestion behavior, a sample with a timestamp older than the latest sample of that series can be rejected as **out-of-order**. This commonly happens when:

- An exporter attaches faulty timestamps or its source clock drifts.
- Two sources emit the **exact same metric name + labels**, arriving out of timestamp order.
- Samples are replayed via remote write/custom integration with older timestamps.
- A job configures `honor_timestamps` when upstream timestamps are unreliable.

Some TSDB versions/configurations support a **bounded out-of-order ingestion window**; this is an **optional** capability, not a default allowing arbitrary old timestamps. If enabled, review limits, performance, and block/query impact; never treat enabling the option as a substitute for fixing clocks or duplicate sources.

### 10.2. Duplicate Sample for Timestamp

~~~text
t=100, value=42
t=100, value=43   (same timestamp, different value)
~~~

Two samples with the same identity and timestamp yet **different values** can be rejected due to conflict. With **identical** values at the same timestamp, TSDB may treat it as duplicate/no-op depending on the ingestion path, without creating a "newer" sample.

For instance, two exporters both tagged `instance="api:8000"`, `job="app"`, and identical remaining labels even though they are actually two distinct processes. Both pushing samples to the same series at nearly identical timestamps can cause conflicts or erratic results. **Ensure each source's identity is unique and stable.**

### 10.3. Samples Too Old, Too New, or Outside Head Bounds

Prometheus may reject timestamps outside the TSDB's allowed write bounds. Related logs may mention **out of bounds** or **timestamp too far in future**, depending on version and scenario.

When encountering errors:

1. Compare OS clocks across Prometheus, exporters, nodes/VMs/containers, and NTP.
2. Check whether raw exposition includes explicit timestamps.
3. Review `honor_timestamps` and scrape/remote write integrations.
4. Inspect duplicate targets and post-relabeling labels.
5. Check whether the application is replaying old data into a real-time ingestion pipeline.

Do not delete the WAL or increase retention just to solve timestamp errors: the root cause may lie **upstream of TSDB**.

### 10.4. A Counter Reset Is Not a Duplicate Error

A Counter with the sequence:

~~~text
t=100, value=5000
t=115, value=5040
t=130, value=12      (process restart, Counter reset)
t=145, value=65
~~~

has a **decreasing value while timestamps still increase**. This is valid for a Counter after a restart. `rate(counter[5m])` and `increase(counter[1h])` normally handle detectable resets. TSDB **does not automatically recompute 5040+12 into 5052 before writing into Head**.

Do not confuse "decreasing Counter value" with an out-of-order sample error: timestamp ordering and Counter semantics are two distinct checks.

## 11. Measuring Head, WAL, and Storage State with Metrics

### 11.1. Head Active Series and Chunks

Prometheus exports its own TSDB observability metrics. Common names (verify against `/metrics` on your running version):

~~~promql
# Number of series currently managed by Head.
prometheus_tsdb_head_series

# Number of chunks currently managed by Head.
prometheus_tsdb_head_chunks

# Rate of samples appended into Head.
rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

**Read accurately:** `prometheus_tsdb_head_series` does not necessarily equal `count({__name__=~".+"})` or the number of series currently visible in an instant query. Instant queries depend on lookback/staleness and filters; Head also retains series/chunks covering the recent data window.

### 11.2. Scraped Samples Differ from Actually Ingested Samples

~~~promql
# Number of samples returned by the exporter in a scrape (per target).
scrape_samples_scraped{job="app-http"}

# Number of samples remaining after metric relabeling.
scrape_samples_post_metric_relabeling{job="app-http"}

# Whether the scrape succeeded.
up{job="app-http"}
~~~

If `scrape_samples_scraped` is high while `scrape_samples_post_metric_relabeling` is low, metric relabeling is dropping many samples (which may be intentional). If `up=0`, TSDB input from that target may be interrupted. These two metrics describe **a single scrape**, not total Head series or WAL bytes.

Because Prometheus also ingests its own administrative metrics, **do not expect** the sum of `scrape_samples_post_metric_relabeling` for a single job to exactly equal `rate(prometheus_tsdb_head_samples_appended_total) × S`.

### 11.3. WAL, Compaction, Disk, and Memory

Depending on version, metrics exist such as:

~~~promql
# Signal of recorded WAL corruptions.
prometheus_tsdb_wal_corruptions_total

# Number of failed compactions, if provided by the version.
prometheus_tsdb_compactions_failed_total

# Block storage size (if available in version).
prometheus_tsdb_storage_blocks_bytes

# Resident memory of the Prometheus process.
process_resident_memory_bytes{job="prometheus"}
~~~

**Do not copy all metric names into alert rules without verifying they exist.** TSDB self-monitoring metrics, naming, labels, and metric types can change. Where a metric does not exist, queries return empty; that **does not prove** the WAL or compaction is completely healthy.

In addition to TSDB metrics, monitor **filesystem available bytes**, disk I/O latency, filesystem errors, and volume mount status via node exporter/host monitoring. Prometheus cannot keep writing normally if storage runs out of space, becomes read-only, or disconnects.

### 11.4. Diagnosing Cardinality with PromQL

~~~promql
# Count series matching the metric name selector in an instant query.
count(checkout_requests_total)

# Count series by currently present label values.
count by (service, instance) (checkout_requests_total)

# Count over time counts samples in each series,
# NOT the number of requests.
count_over_time(checkout_requests_total[5m])
~~~

`count(checkout_requests_total)` is the **number of series with results at query time**, differing from `sum(checkout_requests_total)` (summing cumulative Counters) and `prometheus_tsdb_head_series` (Head series across the entire TSDB). When reporting cardinality, state precisely which set you are counting.

### 11.5. Estimating Ingestion Rate and Bounded Storage Capacity

Example: 100,000 active series scraped on average every 15 seconds:

\[
\frac{100{,}000}{15}\approx6{,}667\ \text{samples/second}.
\]

Approximate samples per day:

\[
100{,}000\times\frac{86{,}400}{15}
=576{,}000{,}000\ \text{samples/day}.
\]

Assuming **encoded sample chunks alone** cost 2 bytes/sample on average, that portion is roughly 1.152 GB/day (decimal). However, this is **only an illustrative assumption**, not actual total disk usage or a guaranteed bytes/sample rate. You must also account for:

- Labels/index/symbol tables and postings.
- WAL/checkpoints, Head chunks, and replay overhead.
- Compaction working space and tombstones.
- Filesystem metadata, retention, actual compression, and histogram samples.
- Recording rules, remote-write queues, and other metrics.

Therefore, measure **actual bytes on disk** rather than relying on a constant compression ratio to guarantee storage will not fill up.

## 12. Docker Compose Lab: Observing Head, WAL, and Persistence

Lab objectives:

1. Scrape synthetic Counters from **two exporters** into Prometheus.
2. Observe `prometheus_tsdb_head_series`, sample append rate, and `up`.
3. Open a **read-only volume inspector** to inspect `wal/` and `chunks_head/` without modifying data.
4. Restart **only Prometheus**, keeping the volume, then check raw metrics/historical samples.
5. Restart **one exporter** to observe a Counter reset and understand why it differs from WAL replay.
6. Understand the practical limit of persistent block creation: do not force learners to wait two hours for compaction before concluding the lab successfully.

The lab **does not generate real business traffic**; Counters increment on a synthetic schedule. Learners create the files below **in their own lab directory**, not files written into the documentation module.

### 12.1. Inputs and Mathematical Expectations

Every 5 seconds, the exporters increment:

| Exporter | Route | Status | Events/tick | Expected RPS |
| --- | --- | --- | ---: | ---: |
| `api-a` | `/api/checkout` | 200 | 40 | 8 |
| `api-a` | `/api/checkout` | 500 | 2 | 0.4 |
| `api-b` | `/api/checkout` | 200 | 60 | 12 |
| `api-b` | `/api/checkout` | 500 | 5 | 1 |
| **Total** | | | **107** | **21.4** |

Expected HTTP 5xx rate `(2+5)/5=1.4 RPS`; 5xx ratio `7/107≈6.54%`. With 5-second scraping, observed values may deviate slightly due to scrape schedules not aligning with ticks, Counter resets, and `rate()` extrapolation.

### 12.2. File `app.py` — Synthetic Exporter

~~~python
import os
import time
from prometheus_client import Counter, Gauge, start_http_server

PROFILE = os.getenv("PROFILE", "a")
PROFILES = {
    "a": {"200": 40, "500": 2},
    "b": {"200": 60, "500": 5},
}
if PROFILE not in PROFILES:
    raise ValueError("PROFILE must be a or b")

requests = Counter(
    "demo_http_requests",
    "Synthetic requests counted per tick.",
    ["route", "status"],
)
tick = Gauge(
    "demo_tick_number",
    "Synthetic tick count since exporter process start.",
)
ok = requests.labels(route="/api/checkout", status="200")
failed = requests.labels(route="/api/checkout", status="500")

start_http_server(8000, addr="0.0.0.0")
ticks = 0
while True:
    ticks += 1
    ok.inc(PROFILES[PROFILE]["200"])
    failed.inc(PROFILES[PROFILE]["500"])
    tick.set(ticks)
    time.sleep(5)
~~~

Python `Counter("demo_http_requests")` is typically exported as `demo_http_requests_total`. On exporter restart, Counter and tick Gauge reinitialize; TSDB still retains older samples if the Prometheus volume remains intact.

### 12.3. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 5s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: app-http
    scrape_interval: 5s
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
        labels:
          service: checkout
          environment: lab
~~~

The `service` and `environment` labels come from Prometheus target metadata. `instance` differs by target address. Prometheus also scrapes **itself** for TSDB self-monitoring; if you omit this job, `prometheus_tsdb_head_series` is still exposed on Prometheus's endpoint but will not be stored in TSDB via the self-scrape job.

### 12.4. File `compose.yaml`

~~~yaml
services:
  api-a:
    image: python:3.12-slim
    environment:
      PROFILE: a
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  api-b:
    image: python:3.12-slim
    environment:
      PROFILE: b
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=12h
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - api-a
      - api-b

  inspector:
    image: busybox:1.36
    command: ["true"]
    volumes:
      - prometheus-data:/data:ro

volumes:
  prometheus-data:
~~~

**Lab setup:** Prometheus port 9090 binds only to `127.0.0.1` on the host; exporters publish no ports. The inspector mounts the volume **read-only**, allowing you to check filenames and sizes without running commands that modify TSDB.

**Do not copy as-is into production:** the `latest` image tag, installing packages on container startup, lack of resource limits/TLS/auth, 12h retention, and unhardened secrets/network are suitable only for a lab. For production, pin image digests and package versions, set retention/volumes from projections, secure APIs, and control operational access.

### 12.5. Run and Verify Scraping

In the directory containing the three files:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=40 api-a
docker compose logs --tail=40 api-b
docker compose logs --tail=40 prometheus

docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

Open:

~~~text
http://127.0.0.1:9090/targets
http://127.0.0.1:9090/
~~~

Verify in the Prometheus Table view:

~~~promql
up{job="app-http"}

demo_http_requests_total{job="app-http"}

sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Both targets should be UP to see a rate near **21.4 RPS**. Right after containers boot, there may not yet be two samples inside `[1m]`. If an exporter is still running `pip install`, inspect logs and scrape state; **do not treat No data as 0 RPS**.

### 12.6. Inspect Head Metrics and Write Rate

~~~promql
prometheus_tsdb_head_series

prometheus_tsdb_head_chunks

rate(prometheus_tsdb_head_samples_appended_total[5m])

scrape_samples_scraped{job="app-http"}

scrape_samples_post_metric_relabeling{job="app-http"}
~~~

Some metrics may have different names or not be exported depending on version; check raw `prometheus_tsdb_...` in Prometheus self-metrics if needed. **Do not expect `prometheus_tsdb_head_series=4`**: Head also holds many other series from the Python client (process metrics, GC, Python runtime) and Prometheus scraping itself.

### 12.7. Safely Inspect the Volume Using the Inspector

~~~bash
docker compose run --rm inspector sh -c \
  'ls -la /data; echo WAL; ls -la /data/wal; echo HEAD; if [ -d /data/chunks_head ]; then ls -la /data/chunks_head; else echo "chunks_head not present yet"; fi'
~~~

This command only **lists filenames**. You may see one or more WAL segments and the `chunks_head` directory. **Do not expect a ULID block immediately** after a few minutes of running: forming the first block by default requires data to reach sufficient age and the compaction cycle to run.

Check estimated disk usage:

~~~bash
docker compose run --rm inspector sh -c \
  'du -sh /data; du -sh /data/wal; if [ -d /data/chunks_head ]; then du -sh /data/chunks_head; fi'
~~~

`du` measures files residing on the volume at the time of inspection; it does not cleanly separate "Head RAM" from "compaction disk overhead", nor does it establish a hard retention limit.

**Never use `cat` or a text editor to modify a WAL segment.** It is binary data actively managed by TSDB. The inspector uses a read-only mount intentionally.

### 12.8. Restart Only Prometheus While Keeping the Volume

Before restarting, record Counter timestamps/sample values using a short range query:

~~~promql
demo_http_requests_total{instance="api-a:8000",status="200"}
~~~

Execute:

~~~bash
docker compose restart prometheus
docker compose logs --tail=80 prometheus
docker compose ps
~~~

Re-query the same series and a time range spanning the minutes before the restart. If the volume is persistent, validly saved samples remain queryable after TSDB finishes startup/replay. There may be a **scrape gap** while Prometheus was stopped. Do not expect every single pre-crash sample across every type of disk failure to be strictly preserved.

Run:

~~~promql
prometheus_tsdb_head_series

sum by (instance) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

This restarts **Prometheus**, not the exporters; application-side Counters continue incrementing. WAL replay restores Prometheus's Head, not Python variable state inside exporters.

### 12.9. Restart an Exporter to Observe a Counter Reset

~~~bash
docker compose restart api-b
~~~

Once the exporter returns UP:

~~~promql
# Raw Counter reset on the exporter; this is not corruption.
demo_http_requests_total{instance="api-b:8000"}

# Count detectable Counter resets per series.
resets(demo_http_requests_total{instance="api-b:8000"}[10m])

# Rate normally handles resets instead of producing negative RPS.
sum by (instance) (
  rate(demo_http_requests_total{job="app-http"}[5m])
)
~~~

Note that a very fast restart between two scrapes may not be clearly visible in samples (e.g., if the new Counter already exceeds the old value before the next scrape). `resets()` returns resets **observed in samples**, not a perfect counter of every process restart.

### 12.10. Inspecting Block Metadata If the Lab Runs Long Enough

After Prometheus has run long enough to produce persistent blocks, you can use the inspector to list `meta.json` files:

~~~bash
docker compose run --rm inspector sh -c \
  'for p in /data/01*; do if [ -f "$p/meta.json" ]; then echo "BLOCK $p"; cat "$p/meta.json"; fi; done'
~~~

Read metadata only; do not modify it. In `meta.json`, `minTime`/`maxTime` typically use milliseconds since Unix epoch to describe the block range; `compaction` holds information related to block creation/merging.

**Do not wait several hours just to answer WAL/Head questions.** Not seeing a ULID block yet is normal for a newly started lab; use the diagram/theory in Section 8 to understand the next stage. Do not tweak risky experimental TSDB flags just to force early compaction.

### 12.11. Safely Shutting Down the Lab

~~~bash
docker compose down
~~~

By default, this command **does not remove the named volume** `prometheus-data`, so TSDB data persists for the next run. Only delete the volume when you are certain it is disposable lab data; never apply data deletion commands to production.

## 13. Distinguishing Four Phenomena That Look Like "Data Loss"

### 13.1. No Data Due to Scrape or Ingestion

- Target disappeared from service discovery or `up=0`.
- Exporter stopped exposing the previous metric, or name/labels changed.
- Metric relabeling dropped the samples.
- Samples were rejected due to invalid timestamp, duplicate, or out-of-bounds.
- Scrape limit caused a scrape to fail.

**Investigation path:** `/targets` → raw `/metrics` → scrape sample metrics → ingestion logs → PromQL raw series. Do not rush to blame WAL/compaction bugs.

### 13.2. No Data Due to Query/Staleness

- Instant query no longer shows the series because samples went stale or lookback found no recent sample.
- `rate(v[W])` query lacks at least two samples in the window.
- Selector job/instance/route no longer matches after relabeling.
- Dashboard query is viewing a window before the metric existed.

**Investigation path:** same selector with raw instant/range, `count_over_time`, `up`, adjust time range, inspect actual labels.

### 13.3. No Data Due to TSDB Retention

Prometheus local retention expired and old blocks were deleted per policy; without remote storage/backups, lost history cannot be re-queried. Do not increase `retention.time` after the fact expecting deleted blocks to reappear.

**Investigation path:** startup flags, volume, block `minTime`/`maxTime` metadata, retention cleanup schedule, and backup/remote storage.

### 13.4. No Data Due to Crash/Recovery Failure

Symptoms may include abnormally slow Prometheus startup, logs mentioning WAL replay/truncation/corruption, TSDB open errors, or read-only/full disk. Such cases require dedicated storage and recovery runbooks; **never try deleting the WAL**.

**Investigation path:** logs, disk filesystem, volume mounts, block/WAL status, permissions, and backup/HA. A single large `wal/` directory alone does not prove file corruption.

## 14. Detailed Timeline: A Sample's Life Across Stages

Suppose the checkout exporter runs continuously from 10:00, Prometheus scrapes every 15 seconds, and block duration uses typical configuration. This is a **conceptual example**, not a promise that each stage completes at the exact listed minute:

| Time | Input / State | TSDB Role |
| --- | --- | --- |
| 10:00:00 | Exporter returns new Counter | Scrape parser and appender receive sample |
| 10:00:00+ | Series identified, sample recorded | Head updated; WAL writes recovery info |
| 10:00:15 | Next sample with identical labels | Continues the series; active chunk grows |
| 10:30 | Many samples accumulated | Some Head chunks may close and become mmapped chunks |
| After sufficient interval | Head contains recent and aged data | Compaction can create a persistent block for the older range |
| After compaction | ULID block contains chunks/index/meta | Corresponding old WAL/Head data can be checkpointed/truncated when safe |
| After hours/days | Multiple blocks exist | Compaction merges blocks; retention removes sufficiently old blocks |
| Querying 30 minutes | May need Head and/or blocks | Engine selects data by time range |
| Querying 7 days | Multiple historical blocks | Engine reads relevant blocks; retention dictates how much history exists |

### 14.1. Difference Between "Sample Received" and "Block Formed"

**Do not** wait for a persistent block to appear before concluding ingestion succeeded. Samples in the Head can already appear in PromQL before compaction. Likewise, not seeing a ULID block after 10 minutes is not a sign of a broken WAL.

### 14.2. Recording and Alerting Rules Also Use TSDB

Example recording rule:

~~~yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: service:checkout_requests:rate5m
        expr: |
          sum by (service) (
            rate(checkout_requests_total[5m])
          )
~~~

The rule reads raw samples from TSDB, computes a result, and writes **new recorded samples** back into TSDB via the write path. This is a **separate metric**, sharing the same Head/WAL/chunks/blocks lifecycle as other series.

When you add a new rule, Prometheus does not automatically run backward 30 days to generate prehistory for the recorded metric. `[5m]` is only the input window per evaluation. This matters greatly when Grafana dashboards switch from raw PromQL to recording rules.

### 14.3. Alerting State Is Not the Counter's WAL Records

Alerting rules also read TSDB data and transition between pending/firing states. Alertmanager receives alert objects to route, group, silence, and inhibit. Do not call the WAL "the email-sending state store"; **TSDB WAL** exists for time-series storage and Head recovery, while Alertmanager maintains separate state/storage paths for notifications and silences.

## 15. Operations: Sizing Memory, Disk, and Recoverability

### 15.1. Minimum Sizing Metrics

Before extending retention or adding hundreds of exporters, record:

| Quantity | Approximate measurement | Impact |
| --- | --- | --- |
| Active Head series | `prometheus_tsdb_head_series` | Memory/series metadata, query cost, replay |
| Head chunks | `prometheus_tsdb_head_chunks` | Memory and mmap footprint |
| Append samples/s | `rate(prometheus_tsdb_head_samples_appended_total[5m])` | Ingestion/write throughput |
| Samples/scrape target | `scrape_samples_scraped` | Exporter quality & volume |
| Post-metric-relabeling | `scrape_samples_post_metric_relabeling` | Expected actual ingested sample volume |
| Process RSS | `process_resident_memory_bytes` | Memory pressure |
| Volume disk used/free | Node exporter / OS | Disk full, compaction headroom |
| WAL replay/startup duration | Logs and observed startup timing | Restart RTO |
| Compaction failures | TSDB self-metrics/logs | Block lifecycle health |
| Query duration/series touched | Prometheus engine metrics | Dashboard/alert latency |

Metrics absent in your running version must be replaced by equivalent signals; do not treat empty queries as zero.

### 15.2. Cardinality "Churn" Costs More Than Current Series Count

Suppose an application uses:

~~~text
checkout_requests_total{request_id="6ce09...",status="200"} 1
checkout_requests_total{request_id="df312...",status="200"} 1
...
~~~

Each request creates a new series. Even if only a few requests are active at a given instant, TSDB must create series identities and store metadata/index/WAL for huge numbers of series over the recent window. Head can grow sharply; restarts must replay a massive number of series.

Instead, measure/fix in instrumentation:

~~~text
checkout_requests_total{route="/api/checkout",status="200"} 90000
~~~

Use cumulative Counters over **bounded labels**, never creating per-request series. For specific request traces, use controlled logs/tracing rather than placing request IDs into metric labels.

### 15.3. Real-World Failure: 5 GiB Free Disk Yet Writes Still Fail

Under heavy workloads, TSDB may need temporary space to write a new block during compaction alongside source blocks and WAL/Head chunks. Never set `retention.size` near **100% of filesystem capacity**; reserve headroom based on actual measurements.

A sound capacity planning workflow:

1. Measure sample ingestion rate and series churn during peak hours.
2. Measure actual daily byte growth and compaction-cycle usage.
3. Set retention based on SLO/debugging needs and available storage.
4. Reserve space for WAL, Head mmap chunks, compaction, and cardinality spikes.
5. Alert early when free filesystem space drops or WAL/compaction errors rise.
6. Test restart recovery time on a dataset near production scale.

There is no single ratio like "WAL is always 10% of total storage" valid for all systems.

### 15.4. Retention Time and Retention Size

Common flag examples:

~~~text
--storage.tsdb.path=/prometheus
--storage.tsdb.retention.time=15d
--storage.tsdb.retention.size=80GB
~~~

These examples show **Prometheus server parameters**, not universal recommendations. When both time and size retention are configured, block deletion follows the running version's policy. Size under `retention.size` does not necessarily cover every WAL/`chunks_head` file, and the limit is not a hard quota for the whole disk.

**Do not abruptly lower retention in production** without confirming what historical data will be deleted, whether copies/remote backends exist, and whether 30-day or 90-day reports depend on it.

### 15.5. Backup/Restore Does Not Mean Copying Files While TSDB Writes

For recovery readiness:

- For consistent backups, prefer **vendor/officially supported** snapshot/backup mechanisms, coordinated with filesystem/storage snapshots per procedure.
- Some Prometheus versions provide TSDB snapshots via the administrative API when enabled under access control. This is a **sensitive API**; never expose it publicly just for backup convenience.
- Never arbitrarily copy `wal/` and `chunks_head/` files into another volume being written by a process and claim a consistent backup.
- Test restores on a **separate** Prometheus instance with its own data directory; measure how long it takes until data is queryable again.
- For HA, each replica maintains separate storage, using appropriate downstream query/dedup layers; never share a writable TSDB directory.

**Remote write does not automatically guarantee every sample is backed up**, especially when queues or networks experience issues. With long-term storage, monitor backlog, failed samples, and backend semantics, and perform planned restore drills.

## 16. Troubleshooting: From Empty Metrics to WAL and Compaction

| Symptom | Possible cause | Safe verification step |
| --- | --- | --- |
| Metric disappears right after relabeling | `metric_relabel_configs` dropped or renamed labels | Raw `/metrics`, scrape config, `scrape_samples_post_metric_relabeling` |
| `up=0` after deploy | Scrape endpoint error/network/auth | Targets UI, scrape logs, exporter health |
| `up=1` yet Counter missing | Not instrumented, different metric name, relabel drop | Raw exposition, instant query, labels |
| `rate` query empty right after startup | Fewer than 2 samples in window | `count_over_time`, scrape interval, window W |
| Counter drops suddenly | Exporter process restart/reset | `resets(counter[W])`, exporter start logs |
| Out-of-order sample logs | Non-increasing timestamp, duplicate source | Explicit timestamps, NTP, relabel identity |
| Duplicate timestamp conflict logs | Two different values at same timestamp/labels | Check exporter/remote source and label uniqueness |
| Large WAL directory | High ingestion rate, series churn, pending checkpoint/compaction | Usage, Head cardinality, TSDB logs, disk trend |
| Slow Prometheus restart | Large WAL/Head replay, slow disk I/O | Startup logs, RAM, disk throughput, cardinality |
| Prometheus restart loses local history | Volume not persistently mounted / wrong data path | Compose/Kubernetes mounts, `--storage.tsdb.path`, backups |
| Mid-dashboard gaps while raw source healthy | Scrape/query gaps or rule evaluator skipped ticks | `up`, `count_over_time`, query step, rule logs |
| Disk full despite `retention.size` configured | WAL/`chunks_head`/compaction overhead | `df`/node exporter, read-only disk tree, retention docs |
| No ULID directory after a few minutes | Head has not reached block creation cycle | Check runtime, wait for normal compaction window |
| Frequent compaction failures | Insufficient disk space/filesystem permissions/I/O | Prometheus logs, TSDB compaction metrics, free space |
| Head series climbs continuously after deploy | Dynamic labels from user/request/pod churn | Inspect label schema, `head_series`, ingestion |
| 30-day query slow | Many blocks/chunks, high cardinality | Scope PromQL, sensible step, recording rules |
| Grafana missing old data | Retention expired or newly created recording rule | Inspect raw series, rule creation time, retention |
| Large `chunks_head` after sample spike | Head holding recent/mmapped chunks | Measure Head chunks, sample rate, compaction logs |
| WAL corruption in logs | Data corruption/storage issue | Backups, logs, official recovery procedure; **never delete WAL blindly** |
| Data differs between two HA Prometheus instances | Each replica scrapes and stores independently, possible gaps | Compare `up` and separate storage; dedup/query layer |
| Queries from remote backend are stale | Remote write lag/failure | Queue/backlog, remote receiver health, ingest source |

### 16.1. Ten-Step Runbook

1. **Define scope:** which metric, service/instance, since when, and on which Prometheus?
2. **Read raw exposition:** metric name, labels, timestamp, and actual value from the exporter.
3. **Check scraping:** `/targets`, `up`, scrape interval, errors, sample limits, and relabeling.
4. **Check sample ordering:** timestamps, duplicate series identities, Counter resets, and out-of-order errors.
5. **Query source in TSDB:** raw series, `count_over_time`, `rate` with an appropriate window; distinguish no-data from zero.
6. **Measure Head:** `head_series`, `head_chunks`, samples appended, and process RSS.
7. **Safely measure storage:** free filesystem space, `wal/`, and `chunks_head/` via read-only tools and logs.
8. **Check lifecycle:** block dirs/metadata, compaction errors, retention, and restart/replay logs.
9. **Check downstream:** recording/alerting rules, Grafana time range, query step, and remote backend.
10. **Controlled recovery:** preserve backups before editing data, address root cause, verify queries post-change, and document any observation gaps.

**Safe stop point:** if WAL corruption or block errors appear, stop and do not delete files manually. Assess impact, preserve data, and switch to a version-specific recovery runbook.

## 17. Advanced Questions on Head/WAL and the Metrics Ecosystem

### 17.1. How Do Native Histograms Differ from Classic Float Samples?

A classic histogram in Prometheus uses multiple `*_bucket{le="..."}`, `*_sum`, and `*_count` series. Each classic series actually holds float samples. Native histograms use multi-component **histogram samples** in a single series, requiring Head/WAL/chunk encodings that support that sample type.

Consequences:

- Storage size/encoding and query behavior can differ from float Counters.
- Older tools/PromQL versions may not understand the new sample type.
- Mixing float and histogram samples within the same range can cause some queries to drop series or emit warnings/infos.
- Cardinality decreases in some cases compared to dozens of classic bucket series, yet each histogram sample may be larger than a float sample.

Do not treat "every sample = 8 bytes" as a universal technical rule once native histograms are enabled.

### 17.2. Is an Exemplar Another Counter Time Series?

Exemplars link an observation with metadata like a trace ID to jump from metrics to traces. They have their own storage and lifecycle depending on version/config, and should not be mistaken for an ordinary Counter series just because they associate with histograms. Never put raw trace/user IDs into primary request Counter labels as a substitute for exemplars.

### 17.3. Where Does Remote Write Read Data?

Prometheus can forward samples to remote storage via remote write and associated queue/WAL components depending on version. Key operational points:

- **Local scrape/ingestion** and **remote shipping** are two processes that can have different health states.
- Remote write lag does not mean the local Head lacks data; local queries can still see recent samples.
- The remote backend may be slow, drop data, or have different retention.
- When remote write queue backlog grows, inspect remote write metrics and disk—never delete the WAL to "clear the queue".

In remote write 1.x/2.x or Agent mode deployments, temporary storage components may differ from local Server TSDB; this lesson focuses on **Prometheus server-mode local TSDB**.

### 17.4. PromQL Queries Reading Head and Block Data

Consider:

~~~promql
# Raw Counter series (may reside in Head or blocks depending on time).
checkout_requests_total{service="checkout"}

# RPS by service; TSDB reads historical samples across the range.
sum by (service) (
  rate(checkout_requests_total[5m])
)

# Total Counter increase over 1 hour.
sum by (service) (
  increase(checkout_requests_total[1h])
)

# 7-day window requires sufficient history/retention.
sum by (service) (
  increase(checkout_requests_total[7d])
)
~~~

`increase(...[7d])` uses **available samples** and does not verify that every target was scraped continuously for all 7 days. When computing SLOs/error budgets, account for coverage, source-of-truth, missing cohorts, and retention.

### 17.5. Grafana UI Does Not Reveal Which File Stores the Data

Grafana sends PromQL to Prometheus or a remote query backend; the response contains evaluated results, not chunk/WAL filenames. Two panels querying the same metric with different time ranges/`step` values may display differently due to query resolution, even while TSDB holds identical underlying samples.

Do not try to fix a Grafana `$__rate_interval`/query-step issue by touching the WAL directory. Investigate from the **query request** and source data first.

## 18. Self-Check Questions and Exercises

1. For the line `checkout_requests_total{status="200"} 100`, what components are missing before it becomes a stored TSDB sample?
2. What do a metric name and a labelset together form?
3. Why are `status="200"` and `status="500"` two separate series?
4. List the main stages from service discovery to a persistent block.
5. Distinguish `relabel_configs` from `metric_relabel_configs` by where they take effect.
6. If a metric is dropped by metric relabeling, does it still create samples in TSDB?
7. What does `up=1` confirm and what does it not confirm?
8. Why can the Head not be called purely RAM?
9. How does an active Head chunk differ from an mmapped Head chunk and a block chunk?
10. Do chunks contain samples of a single series, or can they mix all series of a metric family?
11. Why does the WAL exist if chunks already exist?
12. Is a WAL segment a text file you can edit manually?
13. How does a checkpoint assist WAL replay and cleanup?
14. When restarting Prometheus while preserving the volume, which components participate in recovery?
15. Restarting an exporter resets its Counter. Why is that not WAL corruption?
16. If Prometheus stops scraping for three minutes, will WAL replay recreate the 12 scrape samples that would have occurred?
17. When can a persistent block be created from Head data?
18. What are `meta.json`, `index`, and `chunks/` in a block used for?
19. Why can inter-block compaction require extra disk headroom?
20. How does retention deleting old data differ from WAL truncation?
21. Why does `retention.time=6h` not mean the WAL takes exactly six hours of disk space?
22. What is an out-of-order sample? Why can explicit timestamps cause errors?
23. What issue arises with two samples having the same timestamp/identity but different values?
24. Does a decreasing Counter value imply a decreasing timestamp?
25. Does `prometheus_tsdb_head_series` equal the count of `up=1` targets?
26. How does `scrape_samples_scraped` differ from `scrape_samples_post_metric_relabeling`?
27. How do counting series per service and summing requests per service differ in PromQL?
28. In the lab, calculate RPS for `api-a`, `api-b`, total RPS, and 5xx ratio.
29. Why is `prometheus_tsdb_head_series` in the lab usually greater than four?
30. Why is not seeing a ULID block directory after 10 minutes still normal?
31. How can you list files in a named volume without accidentally modifying them?
32. Why should two Prometheus instances never write to the same data directory?
33. How do you detect an exporter restart via Counter samples, and what are the limits of `resets()`?
34. Why might a Grafana graph show No data even when TSDB is healthy?
35. How many maximum series does a metric with 4 services × 10 instances × 20 routes × 5 methods × 4 status classes produce if all combinations exist?
36. With 100,000 series every 15 seconds, roughly how many samples/day are ingested?
37. Why do dynamic `request_id` labels burden WAL/replay/Head memory?
38. How does a native histogram differ from a classic histogram in organizing time series/chunks?
39. Why is a consistent snapshot backup more reliable than arbitrarily copying a live WAL directory?
40. What dangerous actions should a disk-full/WAL-corruption runbook avoid?

**Reference Answers:**

- (1) Final timestamp and labels after scrape/relabeling. (2) Identity of a time series. (3) Different labelsets.
- (4) Discovery → target relabel → scrape → parse/limits → metric relabel → appender → Head/WAL/chunks → compact block.
- (5) Before target scrape vs. after scrape before ingestion. (6) No. (7) Scrape endpoint succeeded, does not prove business availability.
- (8) Head has mmapped chunks and WAL files on disk. (9) Actively written / older chunks still in Head / chunks in persistent blocks.
- (10) One series per chunk. (11) Recovering recent Head state after a crash. (12) No; binary.
- (13) Reduces replay data needed and allows safe management of older segments. (14) Persistent blocks, Head mmap chunks, WAL/checkpoints.
- (15) Valid application value reset under increasing timestamps. (16) No. (17) When eligible under block/compaction policy.
- (18) Metadata/index/encoded samples. (19) Writes new block alongside source blocks. (20) Purging old history vs. managing Head recovery logs.
- (21) WAL/Head/compaction overhead is independent of exact retention window. (22) Late-arriving timestamp older than already written sample for the series; faulty source clock.
- (23) Duplicate sample conflict. (24) No; decreasing value is a Counter reset. (25) No, it tracks Head series across the whole TSDB.
- (26) Samples received from scrape vs. remaining after metric relabeling. (27) `count by(service)(metric)` vs. `sum by(service)(metric)`; for RPS, `sum by(service)(rate(counter[W]))`.
- (28) `8.4 RPS`, `13.0 RPS`, total `21.4 RPS`; 5xx `7/107≈6.54%`.
- (29) Other process/runtime/self metrics. (30) Head has not reached compaction cycle yet. (31) Read-only volume mount/inspector.
- (32) TSDB data directory is designed for a single writer; risk of locking/corruption. (33) `resets(counter[W])`, though it misses resets if scrapes miss the transition.
- (34) Scrape gaps, selectors, lookback/staleness, `rate` lacking samples, time range, or retention. (35) `16,000 series`.
- (36) `576,000,000 samples/day`. (37) Each request creates a new identity, causing index/WAL/replay churn.
- (38) Classic buckets use multiple float series; native histograms store structured histogram samples in one series. (39) Ensures consistency while files are changing.
- (40) Never manually delete/modify WAL, `chunks_head/`, blocks, or lock files; prioritize backups, logs, and version-appropriate recovery.

## 19. Checklist Before Managing a Production Prometheus TSDB

### 19.1. Source Design and Ingestion

- [ ] Metric names, labels, and sample types are stably defined; no raw IDs/PII/secrets in labels.
- [ ] Scrape intervals, `sample_limit`/label limits, and `up` status are known.
- [ ] Target relabeling and metric relabeling are clearly distinguished, with dropped metrics documented.
- [ ] Timestamps are controlled; no duplicate identities or out-of-order samples created.
- [ ] Counter resets are handled in queries using `rate()`/`increase()` appropriately.
- [ ] Series cardinality and churn are tracked across new application releases.

### 19.2. Head, WAL, Chunks, and Blocks

- [ ] Understand Head as the active write region with both RAM structures and mmapped Head chunks.
- [ ] Understand WAL is for recovery, not a query store or plain-text log.
- [ ] Never manually delete/edit `wal/`, `chunks_head/`, or ULID block directories.
- [ ] Recognize block creation/compaction follows a lifecycle, not happening immediately after one scrape.
- [ ] Monitor Head series/chunks, append rate, compaction, and startup replay.
- [ ] Reserve disk headroom for WAL, Head chunks, and compaction beyond retention data.
- [ ] Each Prometheus writer has its own data directory/volume.

### 19.3. Recoverability and Observability

- [ ] Retention is chosen based on SLO/debugging needs and measured capacity, not guesses.
- [ ] Supported consistent backups/snapshots exist and restores have been practiced on a copy.
- [ ] Restarts with persistent volumes have been tested and scrape gaps documented.
- [ ] Monitoring exists for read-only/full filesystems, disk I/O, WAL corruption, and compaction failures.
- [ ] Distinguish sample loss from scrape/query issues versus storage/retention.
- [ ] If using remote write/long-term storage, monitor shipping lag and verify data at destination.
- [ ] Recording/alerting rules and Grafana never equate no data with a rate of 0.
- [ ] Concrete runbooks exist for slow Prometheus restarts or WAL/block corruption, avoiding arbitrary file deletion.

## 20. Official References and Conclusion

Storage behavior and self-monitoring metric names can change across versions; consult documentation for the **Prometheus version you run**:

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — TSDB blocks, WAL, retention, snapshots, and local storage.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — scrape intervals, relabeling, and sample limits.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/) — metric names, labels, and samples.
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/) — Counter, Gauge, and Histogram.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range queries and staleness.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `resets`, `count_over_time`.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/) — `check config` and version-specific TSDB inspection/analysis features.
- [Prometheus — Remote write](https://prometheus.io/docs/practices/remote_write/) — backlog, resource planning, and local vs. remote ingestion differences.
- [Prometheus TSDB source code](https://github.com/prometheus/prometheus/tree/main/tsdb) — implementation of Head, WAL, chunks, blocks, and compaction for deep version-specific behavior.

**Conclusion:** A new sample travels from an exporter through scrape/relabeling into the TSDB appender, is managed in the **Head**, and has recovery metadata written to the **WAL**. Samples of each series are grouped into **chunks**, comprising active/memory-mapped Head chunks and chunks inside **persistent blocks** formed through compaction. The WAL **does not replace chunks**, the Head **is not just RAM**, and a reload/restart **cannot recreate samples that were never scraped**. Safe operation requires managing labels/cardinality, checking timestamps, monitoring Head/WAL/compaction and filesystems, designing retention/backups/HA properly, and **never treating manual deletion of WAL or block files as a default cleanup method**.
