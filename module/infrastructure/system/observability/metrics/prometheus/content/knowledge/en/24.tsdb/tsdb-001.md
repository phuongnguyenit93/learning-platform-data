# How the Local TSDB Stores Samples, Labels, and Indexes

An exporter exposes the `http_requests_total` metric with `job`, `instance`, `method`, and `route` labels. When Prometheus scrapes every 15 seconds, it does not write a full JSON line containing the metric name and all labels for **each** sample. Instead, Prometheus identifies a **time series** by its labelset, stores consecutive samples over time in **compressed chunks**, uses an **index** to look up series by labels, and relies on a **Head + Write-Ahead Log (WAL)** mechanism to ingest new data and recover after failures.

This is the foundation of the **local Time Series Database (TSDB)** in Prometheus. This design serves two seemingly conflicting requirements: continuously writing a huge number of samples per scrape cycle while enabling flexible queries such as `rate(http_requests_total{job="api"}[5m])`, `sum by(route)(...)`, or discovering labels via the HTTP API.

This lesson belongs to the **TSDB** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module: operating Prometheus from time series, scraping, discovery, and relabeling to PromQL, label design, recording/alerting rules, Grafana integration, and solving cardinality/performance issues. The focus here is the **storage model**: what is inside each sample, what defines a series identity, how the index leads to chunks, and why label design determines TSDB cost.

**Key takeaway:** **labels identify a series; samples are the values with timestamps for that series; the index maps label conditions to a set of series; chunks hold compressed sample data**. Head/WAL handles the active write window, while blocks on disk store and serve historical data efficiently.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Accurately represent a time series using `__name__` and a set of label pairs; distinguish metric name from labelset and sample.
2. Explain that a sample consists of **timestamp + value**, with the appropriate float or native histogram type, rather than an object repeating all labels on every scrape.
3. Trace the flow from exporter → scrape/relabel → append → Head/WAL → persistent block → PromQL.
4. Identify the components in the data directory: `wal/`, `chunks_head/`, block directories with IDs, `chunks/`, `index`, `meta.json`, and `tombstones`.
5. Explain what the WAL is, how recovery works, and why the WAL is **not a long-term historical store**.
6. Describe the role of the **symbol table**, **series entries**, **postings lists**, and **chunk references** in each block's index.
7. Trace an example query with multiple label matchers: selecting candidates via postings, locating chunks by time, decompressing samples, and evaluating PromQL.
8. Distinguish **head series**, **active/visible time series**, **sample ingestion rate**, **cardinality**, and **series churn**.
9. Understand compaction, tombstones, retention, and the durability limits of a local TSDB.
10. Use the appropriate API and observability tools to inspect labels/series/blocks without modifying running TSDB files.

## 2. Distinguishing Metric, Series, Sample, and Label

Consider a few exposition lines received from an exporter:

```text
# HELP http_requests_total Total HTTP requests.
# TYPE http_requests_total counter
http_requests_total{method="GET",route="/orders",code="200"} 120
http_requests_total{method="POST",route="/orders",code="201"} 32
http_requests_total{method="GET",route="/orders",code="500"} 3
```

After scraping, Prometheus typically adds target labels such as `job` and `instance` (according to configured target labels/relabeling). For example, the first series can be identified by:

```text
{__name__="http_requests_total",
 job="checkout",
 instance="checkout-a:8080",
 method="GET",
 route="/orders",
 code="200"}
```

A sample of that series at a point in time:

```text
timestamp: 2026-12-06T10:00:00Z
value:     120
```

The next scrape:

```text
timestamp: 2026-12-06T10:00:15Z
value:     124
```

**These two samples belong to the same series** because their labelsets are identical. The value can change over time (a Counter usually increases, and can reset on restart); **the value is not part of the series identity**.

| Concept | Example | Role |
|---|---|---|
| Metric name | `http_requests_total` | Name of the measured quantity; represented by the special `__name__` label in TSDB |
| Label name | `route` | Name of a classification dimension |
| Label value | `/orders` | Value of that classification dimension |
| Labelset | `{__name__="http_requests_total",job="checkout",instance="checkout-a:8080",route="/orders",method="GET",code="200"}` | **Unique identifier of a series** within the same dataset |
| Sample | `(timestamp, 120)` | Observation of a series at a point in time |
| Chunk | Multiple consecutive samples of **one series** | Compressed unit of data storage and retrieval |
| Index entry | Label pairs and references to chunks | Enables finding the right series and data addresses |

### 2.1. Metric Name Is the `__name__` Label

The following two selectors are equivalent in terms of the selected series for normal metric names:

```promql
http_requests_total
```

```promql
{__name__="http_requests_total"}
```

`__name__` is a **special label representing the metric name**, not an independent physical column that must be stored next to every value. Prometheus has specific rules for when PromQL operations preserve or drop the metric name; that belongs to **query results** and does not alter the underlying stored series.

### 2.2. Label Order Does Not Change Identity

These two representations:

```text
http_requests_total{job="checkout",route="/orders",code="200"} 120
http_requests_total{code="200",route="/orders",job="checkout"} 120
```

identify the **same series** if the remaining labels are also identical. TSDB normalizes/sorts labels for comparison and encoding; **the order of labels written in exposition does not create a new series**.

Conversely, even **one different label value** produces a different series:

```text
{__name__="http_requests_total",job="checkout",instance="a",code="200"}
{__name__="http_requests_total",job="checkout",instance="b",code="200"}
```

Two series can have the same timestamp and the same value, yet remain distinct because `instance` differs.

## 3. From Scrape to Local TSDB: The Write Path

```mermaid
flowchart TD
    EX["Exporter /metrics<br/>metric + labels + value"] --> SD["Target discovery & relabeling"]
    SD --> SC["Scrape & parse exposition"]
    SC --> MR["Metric relabeling / validation"]
    MR --> APP["TSDB append<br/>identify series + sample"]
    APP --> HEAD["Head: active index<br/>new chunks"]
    APP --> WAL["WAL: recovery log"]
    HEAD --> COMPACT["Write block / compaction"]
    WAL -. "Replay after restart" .-> HEAD
    COMPACT --> BLOCKS["Immutable blocks<br/>index + chunks + meta"]
    HEAD --> QUERY["PromQL Querier"]
    BLOCKS --> QUERY
```

A typical sequence of operations:

1. **Service discovery** identifies targets; target relabeling can keep/drop targets and transform labels.
2. Prometheus **scrapes** the endpoint, parses metric families, labels, and samples, and adds target labels according to configuration.
3. **Metric relabeling** can drop a sample or modify labels before local ingestion.
4. TSDB **appends** the sample to the series identified by the complete labelset. For a labelset not yet seen in the current Head, TSDB must create the appropriate series/index structures.
5. New data is handled in the **Head**, and the **WAL** mechanism supports recovery.
6. Periodically, the Head produces **persistent blocks**; compaction merges blocks to optimize storage and history.
7. PromQL queries data from the **Head and relevant blocks**, merging results by series and time range.

**Do not misunderstand:** `relabel_configs` before scraping and `metric_relabel_configs` after scraping can change the **ingested cardinality**, but they do not modify already stored historical blocks. `write_relabel_configs` for remote write operates on the path sending data to external storage; it does **not** automatically delete series from the local TSDB.

## 4. A Physical Layout: Components in the Data Directory

Prometheus Server uses the data path specified by `--storage.tsdb.path` (usually `data/` in default installations). An illustrative layout:

```text
data/
├── 01JH0000000000000000000001/
│   ├── chunks/
│   │   ├── 000001
│   │   └── 000002
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01JH0000000000000000000002/
│   ├── chunks/
│   │   └── 000001
│   ├── index
│   ├── meta.json
│   └── tombstones
├── chunks_head/
│   └── 000001
├── wal/
│   ├── 00000000
│   ├── 00000001
│   └── checkpoint.00000000/
└── lock
```

**The block IDs above only illustrate the ULID format**, not real IDs. The actual number of files/entries and the presence of `tombstones`/`chunks_head`/`lock` depend on the version, data, and runtime state. Some versions include a `wbl/` directory for out-of-order support or other artifacts; do not treat the example as an invariant layout across every release.

| Path | Primary role | What to understand |
|---|---|---|
| `wal/` | Append log for recovering Head data | Not a long-term historical query store |
| `chunks_head/` | Head chunks memory-mapped to disk | Does not by itself replace all persistent blocks |
| `<ULID>/chunks/` | Compressed sample data of a persistent block | Chunks belong to individual series/time ranges |
| `<ULID>/index` | Symbol table, series entries, postings, and references | Looks up series by label matchers and chunk addresses |
| `<ULID>/meta.json` | Block metadata, time range, stats/compaction | Does not contain a copy of all samples |
| `<ULID>/tombstones` | Deletion markers for series/time intervals | Logical deletion before data is physically removed |
| `lock` (if present) | Controls exclusive opening of the data directory | Never run multiple Prometheus writers on the same TSDB path |

### 4.1. Why Do Blocks Have ULIDs Instead of Metric Names?

Each **block** holds data for **many series over a time range**, rather than a separate directory per metric. A ULID block ID distinguishes block generations; `meta.json` indicates the valid time range and compaction lineage. A query may read multiple historical blocks and the Head, selecting within each block the series/chunks matching the label matchers.

**Common mistake:** opening `data/` expecting to find `http_requests_total.csv`. TSDB uses a custom binary format, not "one CSV file per metric".

## 5. Head: The Mutable Active Data Region

The **Head** is the TSDB region responsible for receiving the latest samples. It maintains an active index/series structure, holding labels and chunks that have not yet become a finalized persistent block. The Head must simultaneously handle continuous appends and serve queries for recent timestamps.

An illustrative sequence of activity:

```text
t=10:00:00   {job="api",instance="a"} → value=100
t=10:00:15   {job="api",instance="a"} → value=108
t=10:00:30   {job="api",instance="a"} → value=116

Head index: series A ↔ labelset
Head chunks: [100,108,116,...] + timestamps (encoded)
WAL: records required for replay
```

**It is inaccurate to call the entire Head pure RAM.** Modern Prometheus versions use **memory-mapped Head chunks** in `chunks_head/`. Part of the Head/index state still requires memory, and the WAL assists recovery if the process stops unexpectedly. Head, Head chunks, and WAL serve different roles, not three identical copies of the same format.

### 5.1. Does Head Series Count Equal the Number of Visible Series?

`prometheus_tsdb_head_series` is commonly used to observe **the number of series tracked by the TSDB Head**, not necessarily the number of series currently returned by the instant selector `up` or all series that have ever existed on disk.

For example, a series that recently stopped being scraped may not yet be evicted from Head structures but is already **stale**, so an instant query no longer displays it. Conversely, historical queries can still find series in older blocks. Therefore:

- **Head series** refers to the set of series managed by the TSDB Head.
- **Series returned at timestamp T** depend on available data and **staleness/lookback** at T.
- **Total historical series** include labelsets that may have completely disappeared from the Head.

Do not use the single number `prometheus_tsdb_head_series` to claim exactly "how many targets are currently up".

## 6. How Does the WAL (Write-Ahead Log) Help Recovery?

The WAL is an ordered append-only log storing the records needed to rebuild state that has not yet been fully persisted into persistent blocks. When Prometheus restarts, TSDB can replay the WAL along with relevant Head components to recover recent data.

```mermaid
flowchart LR
    ING["Newly ingested samples"] --> APP["Append transaction"]
    APP --> W["WAL records: series / samples"]
    APP --> H["Head chunks + in-memory index"]
    STOP["Process crash / restart"] --> REPLAY["Open TSDB; replay WAL"]
    W --> REPLAY
    REPLAY --> H2["Restore usable Head"]
```

According to the format documentation, the WAL consists of **sequentially numbered segments**, with a typical default segment size of **128 MiB**, along with checkpoints for compaction/replay reduction. Note that "write-ahead" means a log for write-state recovery; it **does not mean every sample is safely replicated across a distributed cluster**.

### 6.1. What the WAL Does and Does Not Provide

| Statement | True? | Explanation |
|---|---|---|
| WAL supports Head recovery after a crash | **True** | Replays records not yet persisted into blocks |
| WAL is a replication mechanism to another Prometheus | **False** | Local TSDB does not automatically sync across nodes |
| WAL stores all 30-day retention history | **False** | Blocks hold history; WAL logs recent appends |
| WAL can always save data if the disk completely fails | **False** | WAL usually resides on the same local disk and can be lost with it |
| Deleting `wal/` while Prometheus is running is a safe disk cleanup | **False** | Can cause data loss and break recovery |
| Seeing many WAL files always means a leak | **False** | Churn/throughput/checkpoint/compaction affect WAL; measure specifically |

**Durability note:** WAL improves restart recovery, but data durability also depends on flush/sync, filesystem, storage medium, and failure timing. For consistent backups, use official snapshot/backup procedures; do not promise "zero sample loss" solely because WAL is enabled.

## 7. Chunks: Compressing a Series' Timestamp and Value Sequence

When a series has samples:

```text
(10:00:00, 100)
(10:00:15, 103)
(10:00:30, 108)
(10:00:45, 112)
(10:01:00, 114)
```

Prometheus stores consecutive samples in **chunks** instead of writing each sample as a full text record. Chunks are encoded/compressed in a format suited to the sample type. For many **float series**, TSDB compresses timestamps and values based on difference patterns, commonly described as XOR-based compression; for **native histograms**, there is a suitable format for count, sum, and buckets.

### 7.1. Why Is Compression Effective?

Periodically scraped metrics typically have:

- Relatively regular timestamps, so time deltas between samples are close.
- Counter values that increase steadily, or Gauges varying within a bounded range.
- Labels that **do not change between samples of the same series**.

TSDB exploits this structure. Even so, actual compression depends on sample types, rate of change, chunk counts, histogram schemas, and ingested data; do not assume every system is always exactly "2 bytes/sample".

### 7.2. Chunks Are Not a Label Lookup Tool

If you query:

```promql
http_requests_total{
  job="checkout",
  method="GET",
  route="/orders"
}
```

TSDB does not open all chunks and read every sample to check whether `job="checkout"` matches. Label conditions are resolved via the **index** first; chunks hold the timestamps and values to read after the matching series are identified.

**One chunk belongs to one series**, but a series can have **multiple chunks**, and chunks of the same series can reside across multiple blocks when querying long time ranges.

## 8. Immutable Blocks: Historical Data Over Time

After a write interval in the Head, Prometheus creates a **persistent block** from samples grouped by time range. Prometheus documentation describes initial blocks with a typical duration of about **two hours**; larger blocks can be formed via compaction.

A historical block contains:

```text
Block B (e.g., a two-hour window)
  ├── index:
  │     labelsets, postings, chunk metadata
  ├── chunks:
  │     compressed samples of many series
  ├── meta.json:
  │     block ID, min/max time, statistics, and compaction metadata
  └── tombstones:
        data ranges marked for deletion
```

**"Immutable" block** means the block's chunk/index files are not used to append new samples on every scrape. Operations like compaction or applying tombstones typically **create a replacement block** rather than mutating existing chunks in place.

### 8.1. Block Metadata

`meta.json` typically describes:

| Field/concept | Meaning |
|---|---|
| `ulid` | Block ID |
| `minTime` | Start timestamp of the block, Unix milliseconds |
| `maxTime` | Upper bound of the block range, Unix milliseconds |
| `stats.numSamples` | Number of samples recorded in the block |
| `stats.numSeries` | Number of series present in the block |
| `stats.numChunks` | Number of chunks in the block |
| `compaction.level` | Merge level when the block is compacted |
| `compaction.sources` | Associated source block IDs |

Exact fields can vary by version and block type; **do not write scripts that edit `meta.json` directly** to "change retention". Time ranges are usually represented as **half-open `[minTime, maxTime)`**; check the schema/version if building specialized tools, and do not arbitrarily add or subtract sample timestamps.

### 8.2. Multiple Blocks Can Share the Same Metric Name

A series `http_requests_total{job="checkout",instance="a"}` existing for 24 hours will have samples spanning multiple blocks. A 24-hour query must examine **each block overlapping the query range** plus the Head if extending to the present.

The metric name does not determine a single block. TSDB partitions by **time and block generation**, and within each block the index identifies the series.

## 9. Index: Storing Labels and Finding Series Quickly

This is the core of "how TSDB stores **labels and indexes**". Each persistent block's index is structured to:

1. Store frequently reused label strings without repeating them in full.
2. Store the list of series with normalized labelsets.
3. Build **postings lists** from `label name = label value` pairs to series references.
4. Store **chunk metadata** (min/max time and references) to read the exact slice of samples.

### 9.1. Symbol Table

Suppose there are three series:

```text
S1: {__name__="http_requests_total",job="api",instance="a",code="200"}
S2: {__name__="http_requests_total",job="api",instance="b",code="200"}
S3: {__name__="http_requests_total",job="api",instance="a",code="500"}
```

Strings like `__name__`, `http_requests_total`, `job`, `api`, `instance`, `code` appear repeatedly. The **symbol table** stores deduplicated strings for other entries to reference. Thus, each series entry can use references instead of naively storing every UTF-8 string.

*Note:* the examples below use labels S1/S2/S3 for learning; actual references/offsets in the binary index are **not** literal strings like "S1".

### 9.2. Series Entries

Each series entry records the set of **label pairs** and metadata about the chunks belonging to the series within the block. Label pairs are sorted by name; chunk metadata contains start/end times and a pointer to the chunk data in the segment.

```text
Series entry S1:
  labels: (__name__, http_requests_total), (code,200), (instance,a), (job,api)
  chunks:
    [t0..t1] -> chunk-ref C1
    [t2..t3] -> chunk-ref C2
```

**Result:** once the index identifies S1, the querier knows **which chunk to read** for the requested time range without decompressing every chunk of S1.

### 9.3. Postings Lists: Inverted Index by Label Pair

The index acts as an **inverted index**. For each common label pair:

```text
(__name__="http_requests_total") -> [S1, S2, S3]
(job="api")                    -> [S1, S2, S3]
(instance="a")                 -> [S1, S3]
(instance="b")                 -> [S2]
(code="200")                  -> [S1, S2]
(code="500")                  -> [S3]
```

This is a **logical illustration**, not the actual text content of the `index` file. Real lists contain binary-encoded references optimized for intersections and other operations.

#### Example Query Intersecting Postings

```promql
http_requests_total{job="api",instance="a",code="500"}
```

TSDB can process this along the lines of:

```text
P(__name__="http_requests_total") = {S1, S2, S3}
P(job="api")                     = {S1, S2, S3}
P(instance="a")                  = {S1, S3}
P(code="500")                    = {S3}

Set intersection = {S3}
Then retrieve S3's chunk metadata and read samples.
```

If a query selects `code=~"5.."`, the engine needs to determine matching label values for the regex and combine the corresponding postings. A regex on a label with **very many distinct values** can consume significant memory/CPU even if it ultimately returns few series.

### 9.4. The Index Does Not Precompute All PromQL Results

The index answers "**which series match the labels?**", and does not pre-store:

- `rate(http_requests_total[5m])` for every timestamp.
- `sum by(job)(...)` at every point in time.
- p95 from histogram buckets.
- Vector join results.

Operations like `rate`/`sum`/vector matching are still executed by the PromQL engine over retrieved samples. **Recording rules**, if configured, write **new series** into the TSDB; those are materialized via rule evaluation, not a built-in postings feature.

## 10. Read Path of a Query: From Matchers to Samples

Consider:

```promql
rate(
  http_requests_total{
    job="api",
    instance="a",
    code=~"5.."
  }[5m]
)
```

A simplified model of the query path:

```mermaid
flowchart TD
    Q["PromQL selector + time range"] --> RANGE["Select Head and blocks overlapping time"]
    RANGE --> POST["Index postings for name/job/instance/code"]
    POST --> SET["Matching series set"]
    SET --> REFS["Chunk metadata: minTime/maxTime + references"]
    REFS --> READ["Read/decode needed chunks"]
    READ --> SAMPLES["Samples by timestamp + series"]
    SAMPLES --> EVAL["PromQL rate, reset handling, filters"]
    EVAL --> RESULT["Result vector/matrix"]
```

Step-by-step interpretation:

1. At evaluation time `T`, `[5m]` requests samples within the relevant **five minutes prior to T**.
2. TSDB identifies the **persistent blocks and Head** with overlapping time ranges.
3. For each relevant block, the index finds series whose metric name/labels match `job`, `instance`, and `code`.
4. Each series entry provides **chunk references and time bounds**, allowing chunks outside the needed range to be skipped.
5. The querier reads and decompresses the needed chunks, collecting samples by timestamp.
6. The PromQL engine computes `rate` for the Counter: calculating the rate while handling resets and extrapolation according to PromQL semantics.

**Do not assert that every step always runs strictly sequentially in every version.** Prometheus has many optimizations for postings, caching, mmap, and query execution. The diagram shows **logical roles**: the index finds series, metadata selects chunks, chunks supply samples, and the engine evaluates the expression.

### 10.1. Label Matchers Differ from Time Range

Two distinct filters:

| Condition | Primary mechanism | Unit |
|---|---|---|
| `job="api"`, `code=~"5.."` | Label matchers via index/postings | **Series** |
| `[5m]`, `start/end`, `@`, `offset` | Time range and chunk bounds | **Samples/chunks over time** |

A query with a narrow selector but a very long range still has to read **many chunks across a few series**. Conversely, a query at a single timestamp with a very broad matcher may have to inspect **very many series** even though each series only yields one sample near that timestamp.

### 10.2. Range Queries Evaluated Repeatedly Over the Same Data

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=rate(http_requests_total{job="api"}[5m])' \
  --data-urlencode 'start=2026-12-06T08:00:00Z' \
  --data-urlencode 'end=2026-12-06T09:00:00Z' \
  --data-urlencode 'step=60s'
```

The API evaluates the expression at timestamps spaced 60 seconds apart; each step computes `rate` over the corresponding 5-minute window. It does **not** convert stored chunks into "per-minute values" in storage. `step` belongs to the **evaluation/response** layer, not the original sample frequency in TSDB.

## 11. Label Matchers and Index/Cost Effects

PromQL supports:

```promql
http_requests_total{job="api",code="500"}
```

```promql
http_requests_total{job="api",code=~"5.."}
```

```promql
http_requests_total{job="api",code!="200"}
```

```promql
http_requests_total{job="api",route!~"/health|/metrics"}
```

Differences:

- **Equality matchers** like `job="api"` generally map directly to postings for a specific label pair.
- **Regex matchers** like `code=~"5.."` must inspect matching label values; for a low-cardinality label like `code`, the cost is usually manageable.
- **Negative matchers** like `code!="200"` describe a complement set and may have to examine more series; do not assume they are faster or cheaper than equality.
- **Very broad regexes** on `route`/`user_id` can produce large candidate sets or scan many label values.

### 11.1. Missing Labels and Empty Strings

A subtle PromQL detail that is easy to misinterpret: a matcher can match an empty value as well as **series missing that label**, according to empty-label matcher semantics.

```promql
# Can select series with environment="" or without the environment label.
http_requests_total{environment=""}
```

Therefore, you cannot assume every result for `environment=""` means the exporter emitted a literal `environment=""` label pair. Inspect actual labelsets via the API. TSDB stores normalized present labels; **missing labels** and empty values follow specific matching rules at the query layer.

### 11.2. The Index Is Not a Pre-Aggregated Table

`sum by(job)(http_requests_total)` still has to read the needed data for matching series; the index does not keep a precomputed "total by job" column.

```promql
sum by (job) (
  rate(http_requests_total{environment="production"}[5m])
)
```

In this expression:

1. The label selector identifies the series.
2. `rate` processes each Counter series.
3. `sum by(job)` aggregates the resulting series by job.

**Do not use `rate(sum(counter))` to optimize the index**: summing Counters first usually breaks reset semantics. TSDB cost and PromQL correctness are separate concerns; do not trade correctness to shorten an expression.

## 12. Multiple Sample Types Under the Same Series/Label Model

Modern Prometheus TSDB supports not only float samples but also **native histogram samples** and related data types. All still share **series identity via labels**, while the **payload of a sample** may differ.

| Sample type | Conceptual payload | What to remember |
|---|---|---|
| Float sample | Timestamp and a numeric value | Counters/Gauges are typically represented this way |
| Native histogram sample | Timestamp + histogram with count, sum, buckets/schema | A composite sample describing a distribution |
| Staleness marker | Marker indicating a series has gone stale, represented by a special marker | Not a numeric 0 or request count |

### 12.1. Classic Histograms Differ from Native Histograms in Storage

A Classic Histogram in traditional exposition format:

```text
http_request_duration_seconds_bucket{le="0.1",job="api"} 100
http_request_duration_seconds_bucket{le="0.3",job="api"} 170
http_request_duration_seconds_bucket{le="+Inf",job="api"} 200
http_request_duration_seconds_sum{job="api"} 21.2
http_request_duration_seconds_count{job="api"} 200
```

TSDB sees **multiple float time series**, with each `le` as a label distinguishing series, along with `_sum`/`_count`.

A Native Histogram on a compatible backend can store **one composite histogram sample** per labelset, without needing a separate float series for each bucket boundary. This can reduce series count compared to classic buckets, but a native histogram sample **has a different size/cost than a float**, so do not assume CPU/disk drops in the exact same proportion as series count.

### 12.2. Mixing Floats and Histograms in the Same Time Range

During migration from float metrics to native histograms, a series may contain different sample types over time. Some PromQL functions, when encountering **mixed float/histogram samples in the same range vector**, may drop elements and return `warnings`/`infos` via the HTTP API.

**TSDB supporting storage does not mean every PromQL operation validly mixes both sample types.** When upgrading instrumentation, verify sample types, recording rules, and dashboards.

## 13. Timestamps, Ordering, and Duplicate/Out-of-Order Handling

TSDB is optimized for a series' samples arriving **in increasing timestamp order**, typically corresponding to new scrapes.

```text
S1:
  (t0=10:00:00, v0=100)
  (t1=10:00:15, v1=105)
  (t2=10:00:30, v2=110)
```

If a sender submits a sample older than `t2`, acceptance or rejection depends on out-of-order ingestion configuration and version rules. Do not treat out-of-order samples as normal zero-cost behavior.

### 13.1. Three Errors to Distinguish

| Scenario | Example | Issue |
|---|---|---|
| Properly increasing timestamps | `t=0s,15s,30s` | Normal write path |
| Same timestamp, different value | `(30s,110)` then `(30s,120)` | Duplicate sample for the same series/timestamp; cannot be treated as two independent observations |
| Backward timestamp | `(30s,110)` then `(15s,100)` | Out-of-order; may be rejected unless configured to allow it |

Prometheus has mechanisms to accept out-of-order samples within a **configured window** in supported versions, but with limits and storage/query overhead. Requests sending overly old samples or conflicting values at the same timestamp can still be rejected. **Do not change out-of-order flags to mask exporter/clock bugs** without identifying the timestamp source.

### 13.2. Do Not Assume Scrape Timestamp = Exporter Timestamp

Prometheus can use the scrape time if the exporter **does not provide an explicit timestamp**; if the exporter attaches a timestamp, acceptance depends on the protocol and `honor_timestamps`. Therefore:

- Clock skew on the exporter can cause samples to arrive "late", "in the future", or with backward timestamps.
- Two exporters accidentally producing the **same labelset** can cause duplicate/out-of-order conflicts.
- Dropping distinguishing labels via relabeling can merge two independent sources into one series and trigger append errors.

Check post-relabeling labels, scrape timing, clock synchronization, and metric types before changing TSDB flags.

## 14. Staleness: A Series Can Stop Appearing Even While Data Remains on Disk

When a target or metric stops being scraped, Prometheus uses **staleness markers** to indicate the series no longer has current data. An instant selector does not fetch old samples indefinitely; queries have a default **lookback** of typically 5 minutes, and a stale marker can make a series disappear sooner.

```text
T=10:00:00   up{instance="a"} = 1
T=10:00:15   up{instance="a"} = 1
T=10:00:30   stale marker (illustrative)
T=10:00:45   instant query: does not return this series
```

**Stale is not a sample with value 0.** `up=0` is a meaningful value indicating "scrape failed" for a target still in the target set. When a target is removed from discovery, the `up` series may stop appearing in instant results. To detect missing targets, track expected inventory/discovery rather than only writing `up == 0`.

### 14.1. Range Queries Can Still Inspect History

A series that is currently stale can still have samples in older blocks. For example:

```promql
up{job="api"} @ 1796541600
```

`@` pins the evaluation timestamp (Unix seconds in this illustrative example). Querying a past timestamp can return the series when it was active; this **does not prove the target is currently online**. Check the specific timestamp and actual data.

### 14.2. Series Metadata API Differs from the Samples API

`GET /api/v1/series` returns a list of labelsets matching the queried time range, though per documentation it can return series metadata **without samples in the range** or data marked for deletion. Consequently, the series count from the metadata API does not necessarily equal `count(metric)` at a given timestamp.

## 15. Compaction: Merging Blocks, Not PromQL Aggregation

Compaction is the TSDB process of **merging smaller blocks into larger blocks** across time ranges, optimizing storage/index/chunks and applying applicable tombstones.

```mermaid
flowchart LR
    B1["Block 00:00–02:00"] --> C["TSDB compaction"]
    B2["Block 02:00–04:00"] --> C
    B3["Block 04:00–06:00"] --> C
    C --> OUT["Larger block, new index/chunks"]
```

The intervals above are just an example and do not guarantee the compactor always merges **exactly three blocks**. Actual compaction levels and durations vary by config, version, and data history.

### 15.1. What Compaction Does and Does Not Do

| Claim | True? |
|---|---|
| Can create a new block from older blocks | Yes |
| Can reduce block-count overhead and optimize chunks/index | Yes, depending on data |
| Can apply tombstones and remove data marked for deletion | Yes, depending on timing/compaction level |
| Automatically computes `rate` or `sum by(job)` and replaces raw samples | **No** |
| Downsamples all series to 5-minute points by default | **No** |
| Successful compaction eliminates the need for backups | **No** |

Systems like Thanos/Mimir have their own object storage and downsampling strategies; **do not project their behaviors onto Prometheus local TSDB**.

### 15.2. Why Does Compaction Affect Query Performance?

Historical queries must examine the index/chunks of blocks overlapping the time range. Too many small blocks, unintended overlaps, or slow compaction can increase overhead. Compaction also consumes CPU/I/O and can impact ingestion/queries if disk performance is weak.

However, **many blocks are not necessarily the root cause** of every slow query: high cardinality, overly broad regex matchers, and very long ranges can still be the primary culprits. Measure using TSDB metrics and query stats.

## 16. Tombstones and Logical Deletion

When an administrator uses the API to delete series over a time range, TSDB can create **tombstones** to mark those samples as logically deleted without immediately rewriting all chunks.

```text
Block contains S1 samples in [t0..t100]
Delete request for S1 in [t20..t40]

Tombstone: S1 [t20..t40] logically deleted
Normal queries: do not return marked samples
Old chunks: bytes may remain on disk until cleanup/compaction
```

**Do not confuse logical deletion with immediate disk space reclamation.** Freeing bytes may require compaction or properly managed cleanup endpoints.

### 16.1. Risk of the Admin API

APIs such as `/api/v1/admin/tsdb/delete_series` and `clean_tombstones` are **administrative operations capable of data loss** and require enabling `--web.enable-admin-api` depending on version. In this lesson, we only explain semantics; **do not call delete APIs in production**.

If there is a compliance/sensitive-data deletion requirement, follow a process with backups, review of matchers/time ranges, and verification of replicas/remote storage; deleting from local TSDB **does not automatically delete** copies in remote write backends or backups.

## 17. Retention: Limiting Blocks by Time and Size

Prometheus has **time-based** and **size-based retention** policies. Documentation for current versions allows configuring retention under `storage.tsdb.retention` in the config file; command-line flags `--storage.tsdb.retention.time`/`.size` may still exist but are marked **deprecated** in newer versions.

Typical local TSDB parameters:

- **Time retention**: typically defaults to **15 days** if no other time/size retention is set, per current docs.
- **Size retention**: if configured, deletes older blocks when exceeding the policy's capacity limit.
- **Not "per-sample TTL down to the exact expiration second"**: retention is primarily enforced **at the block level** and via cleanup/compaction schedules.
- WAL and `chunks_head` can consume substantial space; do not plan disk capacity solely from the size of compacted persistent blocks.

### 17.1. Policy Example in the Config File

```yaml
# Illustrative storage config for Prometheus Server supporting current schema.
# Verify with prometheus --version and promtool check config before use.
storage:
  tsdb:
    retention:
      time: 15d
      size: 20GB
```

If both time and size are configured, retention can delete data based on **whichever limit is reached first**, though because deletion operates per block, disk usage is not guaranteed to stay strictly below an absolute threshold every second. Policy changes may also take effect on different cleanup schedules depending on version.

**Do not confuse retention with downsampling.** Retention decides when old data is no longer kept; local TSDB does not automatically "average to 1h" in place of older samples. Systems storing metrics for years generally require separate external storage, retention, and cost design.

## 18. Sizing: Samples/Second, Series, and Bytes/Sample Are Three Distinct Variables

A foundational estimate:

```text
samples_per_day ≈ active_series × (86,400 / scrape_interval_seconds)
```

Suppose **12,000 series sampled every 15 seconds**:

```text
Points/series/day = 86,400 / 15 = 5,760
Samples/day = 12,000 × 5,760 = 69,120,000
```

The **compressed sample payload** alone can be roughly estimated at 1–2 bytes/float sample under suitable conditions:

```text
~69–138 MB/day for sample payload alone under the simplified assumption.
```

**This is not total required disk allocation.** Realistic sizing must also account for:

- Metadata/index and strings/series references.
- WAL/checkpoints, `chunks_head`, head memory, and active ingestion state.
- Compaction workspace and peaks when old and new blocks coexist.
- Series churn creating metadata/index overhead.
- Native histograms with larger payloads than float samples.
- Disk filesystem overhead, storing backups/snapshots, and retention policy.

Prometheus documentation provides a sizing formula based on `retention_time_seconds × ingested_samples_per_second × bytes_per_sample`, but requires headroom factors for index/WAL/head/compaction and measuring real values. Do not treat 1–2 bytes/sample as a universal constant for every workload.

### 18.1. High Cardinality Is a **Labelset Count** Problem, Not Just Samples/Second

Suppose instrumentation generates labels:

```text
route   : 20 values
method  : 4 values
code    : 5 groups
instance: 30 replicas

Hypothetical maximum combinations:
20 × 4 × 5 × 30 = 12,000 series for one metric family
```

If you add `user_id` with **10,000 distinct values**, the **theoretical maximum combinations** can jump by a factor of 10,000. In practice not every combination occurs; the key point is that **each changing label creates a new labelset**, and observed labelsets require metadata/index, Head memory, and block storage.

**Do not put** request IDs, session tokens, emails, or raw URLs containing dynamic IDs into metric labels. They cause both high cardinality and potential exposure of sensitive data via the HTTP API/TSDB.

## 19. Series Churn: A Different Issue from "Current Series Count"

Two systems can have the same **Head series count at time T**, yet differ drastically in series creation/removal rate:

```text
System A: 100,000 series, stable labels all day.
System B: 100,000 active series, but creates tens of thousands of new
          labelsets every minute due to request_id or churning pod/job labels.
```

System B can cause:

- Increased new series metadata/chunks and postings to manage.
- Higher WAL/index/chunk overhead compared to a stable series set.
- Historical queries encountering massive numbers of short-lived labelsets.
- High CPU/RAM cost for handling appends/churn/compaction, even if "currently active" series count does not spike.

Measure series created/removed over time (when metrics are present):

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
```

```promql
rate(prometheus_tsdb_head_series_removed_total[5m])
```

**Unit:** series/s over the window. These are Head Counters, not necessarily equal to all metric labels ever created over Prometheus's lifetime; counters reset on restart, so use `rate`/`increase`.

**Effective churn reduction:** remove unnecessary dynamic labels at instrumentation; avoid trying to fix it with a 1-hour retention since index/Head/WAL still have to process newly created series.

## 20. TSDB Metrics to Check First

Prometheus exposes TSDB metrics at the Prometheus Server's own `/metrics` endpoint. Common names:

| Metric | Question |
|---|---|
| `prometheus_tsdb_head_series` | How many series is Head currently tracking? |
| `prometheus_tsdb_head_samples_appended_total` | What is the sample append rate into Head? |
| `prometheus_tsdb_head_series_created_total` | How many new series are being created? |
| `prometheus_tsdb_head_series_removed_total` | How many series are leaving Head structures? |
| `prometheus_tsdb_head_chunks` | Number of chunks in Head, if metric/version provides it |
| `prometheus_tsdb_compactions_total` | How many compactions have run? |
| `prometheus_tsdb_compactions_failed_total` | Are there compaction failures, if the metric/name exists? |
| `prometheus_tsdb_storage_blocks_bytes` | Size of persistent blocks reflected by metric, depending on version |

**Do not treat the table as a guarantee that every name exists in every version.** Check `/metrics`, `# HELP`, `# TYPE`, and labels on the running version; compaction/WAL metrics in particular can change names or structure across releases.

### 20.1. PromQL Examples for a TSDB Dashboard

```promql
# Number of series tracked by Head at evaluation time.
prometheus_tsdb_head_series
```

```promql
# Sample append rate (samples/s).
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

```promql
# New series/s over the last five minutes.
rate(prometheus_tsdb_head_series_created_total[5m])
```

```promql
# Series leaving Head/s over the last five minutes.
rate(prometheus_tsdb_head_series_removed_total[5m])
```

```promql
# Compaction failure rate, if the metric exists in the running Prometheus version.
rate(prometheus_tsdb_compactions_failed_total[1h])
```

Do not sum `prometheus_tsdb_head_series` across multiple Prometheus replicas and call it **system-wide** unique cardinality: replicas may scrape overlapping metric labels or partition scopes; determine topology and overlap first.

### 20.2. Important Signals Outside TSDB

```promql
# Scrape target status of Prometheus Server itself.
up{job="prometheus"}
```

```promql
# Total samples scraped after metric relabeling per target, if present.
scrape_samples_post_metric_relabeling
```

```promql
# RAM usage of the Prometheus process, if the metric is exported.
process_resident_memory_bytes{job="prometheus"}
```

These metrics explain part of the workload; for instance, `scrape_samples_post_metric_relabeling` is **samples in a single scrape**, not **unique series across the entire TSDB**. A target with many post-relabeling samples and many targets scraped frequently leads to a high ingestion rate, though duplicate/rejected/out-of-order samples can make the actual appended count differ from simple multiplication estimates.

## 21. HTTP API for Inspecting Labels and Series Without Opening Index Files

When Prometheus is running, the first way to explore series/index is the **read-only HTTP API**.

### 21.1. List Series Matching a Selector

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=http_requests_total{job="api"}' \
  --data-urlencode 'start=2026-12-06T08:00:00Z' \
  --data-urlencode 'end=2026-12-06T09:00:00Z'
```

The `data` response is a list of labelsets:

```json
{
  "status": "success",
  "data": [
    {
      "__name__": "http_requests_total",
      "job": "api",
      "instance": "a",
      "code": "200"
    },
    {
      "__name__": "http_requests_total",
      "job": "api",
      "instance": "a",
      "code": "500"
    },
    {
      "__name__": "http_requests_total",
      "job": "api",
      "instance": "b",
      "code": "200"
    }
  ]
}
```

**This is illustrative JSON.** The metadata API can return stale or logically deleted series, or even series **without samples** in the requested time range depending on implementation details; do not use `/series` as a complete substitute for querying samples.

### 21.2. Explore Label Names

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/labels' \
  --data-urlencode 'match[]=http_requests_total{job="api"}'
```

Example names: `__name__`, `job`, `instance`, `code`, `route`. This API inspects **label metadata**, not individual series samples.

### 21.3. Explore Label Values

```bash
curl -sS --get \
  'http://127.0.0.1:9090/api/v1/label/code/values' \
  --data-urlencode 'match[]=http_requests_total{job="api"}'
```

Example: `["200","201","500","503"]`. For a very high-cardinality label, this endpoint returns many values and can consume CPU/RAM/network; apply scoping and appropriate API limits. Do not attempt to list all production `user_id` values just to "inspect the index".

### 21.4. Compare Metadata with Instant Samples

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=http_requests_total{job="api"}'
```

An instant query returns series with matching samples at the evaluation timestamp under lookback/staleness semantics. A labelset appearing in `/api/v1/series` but absent from an instant query may be a historical/stale series, not necessarily an index storage error.

## 22. Viewing TSDB Statistics via API

The `/api/v1/status/tsdb` endpoint provides TSDB status/cardinality details, which depending on version include sections like:

- `headStats`: current Head statistics.
- `seriesCountByMetricName`: metric names with the most series.
- `labelValueCountByLabelName`: labels with many distinct values.
- `memoryInBytesByLabelName`: label/index-related memory cost as reported by the API.
- `seriesCountByLabelValuePair`: label name/value pairs with many series.

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/status/tsdb' \
  --data-urlencode 'limit=10'
```

**Note:** this is a **status endpoint**, not a sample query or a "raw index export" API. Fields and limits can vary by version; inspect the actual response before automating around it.

### 22.1. How to Use the Results

| Finding | Investigation hypothesis | Verification step |
|---|---|---|
| `http_requests_total` has very many series | Many route/status/method/instance combinations | Check actual labels and metric family design |
| `user_id` has hundreds of thousands of values | Misused high-cardinality label | Remove in instrumentation and consider privacy |
| `pod`/`instance` change rapidly | Ephemeral workload churn | Compare series created/removed rates and metadata labels |
| `route="/users/123"`, `"/users/124"`... | Unnormalized raw paths | Use route template `/users/{id}` |
| Head series high after deploy | New label or metric possibly added | Compare release diff + ingest/churn + retention |

**Use statistics to locate the source**, rather than guessing label fixes. Evaluate dashboard/alert correctness before dropping a label or introducing new aggregations.

## 23. `promtool tsdb`: Inspecting Blocks/Index on a Safe Copy

Prometheus distributes `promtool` with TSDB subcommands:

```bash
promtool --version
promtool tsdb --help
promtool tsdb analyze --help
promtool tsdb list --help
promtool tsdb dump --help
```

**Do not use `promtool tsdb` as an automatic repair tool on a production data directory.** If you want to analyze blocks/chunks in detail, use a **consistent snapshot/copy** in an authorized environment, kept separate from the TSDB directory actively written by Prometheus.

### 23.1. Listing Blocks

```bash
# Example path: read-only TSDB copy in a lab.
promtool tsdb list /lab/prometheus-tsdb-copy
```

Output shows block IDs, time ranges, and size/sample stats. Read timestamps in the unit displayed by the tool; do not convert Unix milliseconds to seconds without checking.

### 23.2. Analyzing Block Cardinality and Churn

```bash
promtool tsdb analyze --limit=20 /lab/prometheus-tsdb-copy
```

Per CLI documentation, `promtool tsdb analyze` analyzes label-pair cardinality, churn, and compaction efficiency; a specific block ID can be targeted. A block with many series but few samples per series suggests **high churn**, whereas a block with fewer series and dense samples reflects a different **ingestion rate**.

### 23.3. Dumping a Series Subset to Study Sample Structure

```bash
promtool tsdb dump \
  --match '{__name__="http_requests_total",job="api"}' \
  /lab/prometheus-tsdb-copy
```

**Warning:** `dump` can print massive amounts of samples and labels, including potentially sensitive data. Only use it on a small lab snapshot or with a narrow selector; never dump an entire production TSDB to stdout or CI logs. Syntax and flags vary by version; check `promtool tsdb dump --help`.

### 23.4. Why Not `grep` the `index` File Directly?

`index` is a **binary format** containing the symbol table, postings, series data, offset tables, and checksums. `grep`, `cat`, or manual byte edits do not yield reliable interpretations and can leak data; use the APIs and `promtool` for operational tasks. Studying it at the byte level requires the **version-matched format spec** and a safe copy.

## 24. Local Durability: Backups, Snapshots, and Replicas

**Local TSDB is not a self-replicating distributed system.** Each Prometheus Server writes its own dataset to local disk; losing that disk can lose local data even while targets remain running.

### 24.1. Snapshots Are the Recommended Backup Mechanism

Prometheus provides a **TSDB snapshot API** within the admin APIs when enabled, creating a consistent snapshot for backup. Enabling the admin API is a security decision because it also exposes mutating endpoints.

**A production procedure must include:**

1. Restricted access policies for the Admin API; never expose it to the public Internet.
2. Snapshot/copy procedures matching the corresponding version's documentation.
3. Copying snapshots to independent storage with access control and encryption.
4. Restore testing in an isolated environment.
5. Documented RPO/RTO and Head/WAL data boundaries at backup time.

**Do not hot-copy the entire `data/` directory with arbitrary file tools and assume consistency**: compaction may alter blocks during the copy while WAL/Head are continuously written. If using filesystem-level backups, use a storage-layer consistent snapshot or proper freeze procedure.

### 24.2. Retention Is Not a Backup

A 30-day retention policy only states that data **will not be expired by retention earlier than that rule**; it does not protect against disk failure, accidental deletion, ransomware, or volume loss. Conversely, snapshots/backups do not make a query system horizontally scalable or merge series across nodes.

### 24.3. HA Prometheus Still Requires Understanding the Data

Two Prometheus replicas can scrape the same targets to improve availability. However, each replica has its **own local TSDB**, with no default shared-disk replication. Querying one replica can differ from the other due to scrape jitter, downtime, or different external labels. For long-term HA querying/remote storage, use an appropriate distributed design and understand deduplication semantics.

**Never let two Prometheus processes write to the same `--storage.tsdb.path`**. That does not create a cluster; it risks file conflicts and data corruption.

## 25. Server Mode, Agent Mode, and Remote Write Differ from Local TSDB

In the Prometheus module you may encounter:

| Mode / Data path | Local storage and query |
|---|---|
| **Prometheus Server mode** | Local TSDB with Head/WAL/blocks, supports local PromQL |
| **Prometheus Agent mode** | Uses WAL/flow optimized for scraping and remote write; **does not run a queryable local TSDB like Server mode** |
| **Remote write** | Ships samples to an external backend; depending on config, Server's local TSDB still continues receiving data |
| **Thanos/Mimir/Cortex** | Separate distributed storage/query architectures, not identical to a single Server's local TSDB |

Therefore, opening an Agent-mode data path expecting full Server-mode blocks/indexes is a wrong mental model. Likewise, a remote write backend may store data in a completely different format; this lesson describes **Prometheus local TSDB**.

## 26. Misconceptions to Correct

| Misconception | Correct understanding |
|---|---|
| "Every sample stores the full labelset as JSON." | Labels identify the series, while chunks store encoded/compressed samples |
| "Each metric has its own file on disk." | Blocks store data for many series over time, not one file per metric |
| "`index` contains samples." | The index holds strings/series/postings/chunk references; chunks hold sample data |
| "`wal/` is the entire 30-day history." | WAL recovers recent Head data; persistent blocks hold history |
| "Head lives exclusively in RAM." | Head has both in-memory state and memory-mapped chunks on disk |
| "The same metric name is always one series." | Each distinct labelset creates a separate series |
| "Same labels in a different order make two series." | Label order does not alter series identity |
| "Postings lists contain timestamps." | Postings point to **series references**, not timestamp lists |
| "The index has `job`, so `sum by(job)` doesn't read samples." | Aggregation is still computed by the PromQL engine over samples |
| "`prometheus_tsdb_head_series` equals the number of up targets." | Head series and `up`/target inventory are different metrics |
| "Compaction automatically downsamples 15s data to 1m." | Local TSDB compaction does not perform query/downsampling by default |
| "15d retention deletes each sample at the exact 15d mark." | Retention is generally enforced per block |
| "Since TSDB has a WAL, losing a disk still guarantees recovery." | WAL usually lives on the same local volume and does not replace backups/replication |
| "Deleting tombstones brings deleted samples back." | Tombstones mark logically deleted data; they are not an undo switch |
| "Adding a `user_id` label has little impact if it's still one metric." | Increases labelsets/series and churn; metric family name does not bound cardinality |
| "Native histograms are multiple `_bucket` series like classic histograms." | Native histograms use composite histogram samples; classic uses float bucket series |

## 27. Practice Exercise A — Calculating Series Identity from Exposition

An exporter exposes:

```text
http_requests_total{method="GET",code="200"} 100
http_requests_total{method="GET",code="500"} 2
http_requests_total{method="POST",code="201"} 40
http_requests_total{method="GET",code="200"} 105
```

**Assumption:** the four lines are observed across **two different scrape timestamps** in proper order; the fourth line is a subsequent scrape of the first series, not two duplicate-timestamp samples within the same scrape. Prometheus consistently adds `job="api"`, `instance="a"`.

**Questions:**

1. How many distinct series are there? **3 series**: GET/200, GET/500, and POST/201.
2. How many sample observations are shown? **4 samples**, because GET/200 has two samples at two timestamps.
3. If `instance` changes from `a` to `b`, how many new series are created? Each labelset created with `instance="b"` will be a **new series** compared to `instance="a"`.
4. Can you take the Counter value 105 from one series and treat it as the series count? **No**: 105 is sample value data, not cardinality.
5. If `method` and `code` order is swapped in an exposition line, does it create a new series? **No**.

### Answer Table

| Series | Short identity | Samples from example |
|---|---|---|
| S1 | `api,a,GET,200` | 100 then 105 |
| S2 | `api,a,GET,500` | 2 |
| S3 | `api,a,POST,201` | 40 |

The result focuses on **identity by labels**, not line order or how many times the metric name appears.

## 28. Practice Exercise B — Simulating Postings and Chunk Selection

There are four series:

```text
S1 {__name__="http_requests_total",job="api",route="/orders",code="200"}
S2 {__name__="http_requests_total",job="api",route="/orders",code="500"}
S3 {__name__="http_requests_total",job="api",route="/payments",code="200"}
S4 {__name__="http_requests_total",job="worker",route="/orders",code="500"}
```

### Part 1: Build Postings

**Task:** write logical postings for:

- `(__name__="http_requests_total")`
- `(job="api")`
- `(route="/orders")`
- `(code="500")`

**Answer:**

```text
metric name -> {S1,S2,S3,S4}
job=api     -> {S1,S2,S3}
route=orders-> {S1,S2,S4}
code=500    -> {S2,S4}
```

### Part 2: Intersect Postings

Query:

```promql
http_requests_total{
  job="api",
  route="/orders",
  code="500"
}
```

Intersection `{S1,S2,S3} ∩ {S1,S2,S4} ∩ {S2,S4} = {S2}`. **Only S2 matches**. Then TSDB reads chunks whose time bounds overlap the needed query range, without reading values of S1/S3/S4 to know their labels do not match.

### Part 3: Select Chunks by Time

Suppose S2's metadata has:

```text
C1: [08:00, 08:20]
C2: [08:20, 08:40]
C3: [08:40, 09:00]
```

The query needs samples in `[08:45, 08:55]`. Which chunks need to be read? **C3** overlaps this window; C1/C2 are irrelevant. These bounds are a logical illustration of time ranges, not the byte-for-byte chunk metadata format.

## 29. Practice Exercise C — Inspecting a Lab Prometheus via API

**Prerequisite:** read-only query access to a lab Prometheus Server. Replace the address/metric/labels if `http_requests_total` does not exist. No access to the server's data directory is needed for this section.

### Part 1: Explore Metadata

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="prometheus"}'

curl -sS 'http://127.0.0.1:9090/api/v1/labels'

curl -sS 'http://127.0.0.1:9090/api/v1/label/job/values'
```

Record:

1. Which labelsets appear?
2. How many distinct labels exist for the `up` metric?
3. Are there series that only have historical metadata remaining?
4. Which selector helps narrow scope to avoid listing all high-cardinality labels?

### Part 2: Compare Series Metadata with Samples

```promql
up{job="prometheus"}
```

```promql
count(up{job="prometheus"})
```

Compare the result at a point in time against `/api/v1/series` over a time range. If they differ, explain possible reasons: unsynchronized timestamps, staleness, lookback, new series without samples at T, and metadata API semantics.

### Part 3: Inspect Head Metrics

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
```

Note clearly:

- Units of each query: **series**, **samples/s**, **series/s**.
- Why they are not interchangeable.
- What happens if Pod churn introduces many new `instance` labels.

If metrics are missing, verify the actual version/metric names in `/metrics`; **do not force a result of 0** for an unexported metric.

## 30. Practice Exercise D — Blocks, Retention, and Cardinality Design

### Part 1: Read Block Metadata on a Snapshot

On an **authorized, consistent** TSDB copy:

```bash
promtool tsdb list /lab/prometheus-tsdb-copy
promtool tsdb analyze --limit=10 /lab/prometheus-tsdb-copy
```

**Tasks:**

1. Record block IDs, min/max times, and sample/series/chunk counts if reported by the tool.
2. Pick one block and explain why it contains many metric names rather than a single metric.
3. Find the highest-cardinality label pair; if it is a route/raw ID, propose an instrumentation fix.
4. Explain why a newly compacted block can have a different size/time range than the initial blocks.
5. Do not edit/delete binary files or `meta.json`, and do not run two writers on the same data path.

### Part 2: Storage Sizing Estimate

Suppose **50,000 stable series**, scrape interval **30 seconds**, retention **7 days**:

```text
samples/series/day = 86,400 / 30 = 2,880
samples/day = 50,000 × 2,880 = 144,000,000
samples/7 days = 144,000,000 × 7 = 1,008,000,000
```

Taking **1.5 bytes/float sample** just to estimate payload:

```text
1,008,000,000 × 1.5 bytes ≈ 1.512 GB (decimal)
```

**Do not allocate only a 1.512 GB volume.** You must add index, WAL, Head chunks, compaction workspace, churn, snapshots, filesystem overhead, native histograms, and operational buffer. Scrape failures or target churn can also make real ingestion lower or higher than assumed.

### Part 3: Choosing Labels

A team proposes two metric designs:

```text
A: http_requests_total{route="/users/43219",method="GET",code="200"}
B: http_requests_total{route="/users/{id}",method="GET",code="200"}
```

**Answer:** B is better suited for aggregated metrics; A creates a new label value per user ID, inflating series/churn and potentially exposing identifying data. If you need per-request tracing, use logs/traces and bounded exemplars rather than turning user IDs into a high-cardinality label dimension.

## 31. Troubleshooting Runbook for Abnormal TSDB Signals

### Scenario A — RAM Increases After Deploy

1. Check `process_resident_memory_bytes` and memory limits; verify whether growth is real or due to traffic/container limit changes.
2. Inspect `prometheus_tsdb_head_series` before/after deploy, along with `created_total` and `removed_total` rates.
3. Compare `scrape_samples_post_metric_relabeling` and new target counts.
4. Use `/api/v1/status/tsdb` to identify metrics/label pairs with rising cardinality.
5. If dynamic labels exist, fix instrumentation or apply controlled metric relabeling; review dependent dashboards/alerts.
6. Do not reduce retention first if the cause is **Head churn**; retention mainly affects historical blocks.

### Scenario B — Disk Growing Rapidly / Large WAL

1. Check free disk, quotas/inodes, and volume health; ensure Prometheus can still write.
2. Compare sample ingestion rate and series churn against the time WAL began growing.
3. Check compaction failures/logs; a backlog can keep blocks/WAL/chunks_head holding space longer.
4. Review retention policy and sizes of blocks, Head chunks, and WAL; **do not manually delete directories**.
5. If I/O is insufficient, optimize storage and cardinality; check backup consistency.
6. If disk is truly nearly full, follow the storage incident runbook and approved escalation; never arbitrarily wipe `wal/`.

### Scenario C — Very Slow Queries

1. Inspect selectors, label cardinality, and query range/step.
2. Check `/api/v1/status/tsdb` and high-cardinality labels; overly broad regexes can generate huge postings candidate sets.
3. Compare narrow-selector instant queries with long range queries; separate **series count** cost from **chunk/sample count** cost.
4. Check Prometheus query stats/logs if enabled.
5. Increase `step` or narrow the time range per business needs; do not treat API `limit` as a way to reduce engine cost.
6. Consider recording rules for repeated expressions while controlling the cardinality of newly created series.
7. Check TSDB compaction/disk I/O if many historical queries are slow simultaneously.

### Scenario D — A Series Disappears

1. Query `up` and Service Discovery to see if the target is still being scraped.
2. Check labelsets after target/metric relabeling.
3. Inspect the exporter's exposition to verify the metric is still emitted.
4. Compare instant vs. historical queries, staleness/lookback, and timestamps.
5. If the series appears in `/api/v1/series` without a current sample, do not assume index corruption.
6. If you need to detect completely missing targets, use expected inventory/absent logic with the right scope.

## 32. Self-Check Questions

1. **What defines a time series identity?** Metric name represented by `__name__` and the labelset; sample values do not participate in identity.
2. **Does changing label order create a new series?** No.
3. **Does a series have multiple samples?** Yes; each sample is a timestamped observation.
4. **What do chunks contain?** Encoded/compressed samples of a series, not matcher lists.
5. **What does the symbol table do?** Reuses label strings/values inside a block index instead of repeating them.
6. **What do postings lists map from and to?** From a label name/value pair to a set of series references.
7. **How are series matching three matchers found?** Intersect/combine candidate postings and evaluate labels according to matcher semantics.
8. **What is chunk metadata used for?** Determining time ranges and locating chunks to read.
9. **Is the WAL a 30-day retention historical store?** No; it mainly supports Head recovery.
10. **Does the Head live entirely in RAM?** No; modern versions use memory-mapped Head chunks on disk.
11. **Does compaction precompute `rate`/`sum` for queries?** No.
12. **Why does one metric create thousands of series?** Many distinct labelsets, not because the metric name is scraped many times.
13. **Does `prometheus_tsdb_head_series` equal `count(up)`?** No; Head series and instant visible targets are different quantities.
14. **Does a classic histogram store a single series for all buckets?** No; classic histograms use multiple `_bucket{le}`, `_sum`, and `_count` series.
15. **What is a native histogram sample's structure?** A composite histogram sample, not necessarily one float series per bucket.
16. **Can a stale series still exist in historical blocks?** Yes.
17. **Does time-based retention delete samples at the exact moment they expire?** Usually no; it operates per block.
18. **Does deleting series via the Admin API reclaim disk immediately?** Not necessarily; tombstones and compaction/cleanup are involved.
19. **If you add `user_id` with 100,000 values, how is the index affected?** Many more labelsets/postings/metadata, higher cardinality/churn, and increased cost.
20. **Can WAL safely act as a backup if the entire volume is lost?** No; independent snapshots/backups and an appropriate HA design are required.
21. **Why can a query with a very narrow label matcher still be heavy?** It may have to read a very long time range with many samples/chunks per series.
22. **Why can `/api/v1/series` return more results than an instant query?** Metadata does not equal currently active samples; stale/historical series can appear.
23. **Should two Prometheus Servers share `--storage.tsdb.path` for HA?** No; use a separate TSDB per process.
24. **Does remote write's `write_relabel_configs` delete local samples?** No; it operates on the path shipping to the remote backend.
25. **If local disk fills up, is deleting `wal/` a safe default action?** Absolutely not.

## 33. Local TSDB Operations Checklist

| Item | Acceptance criteria |
|---|---|
| Data model | Distinguish metric name, labelset, sample, and type |
| Label semantics | No raw IDs/secrets/dynamic URLs; labels stable for business needs |
| Scrape | Intervals and target labels controlled; no unintended duplicate targets |
| Head | Measure `head_series`, sample append rate, and churn |
| WAL | Stored on suitable disk, monitored for write/replay errors; never manually deleted |
| Chunks | Understand float/native histogram encodings and differing costs |
| Block | Know data path, ULID blocks, and `index`/`chunks`/`meta.json` |
| Index | Understand symbols/postings/series/chunk references; label-based queries clear |
| Query | Avoid overly broad regexes or unnecessarily long ranges; measure query cost |
| Retention | Version-appropriate time/size policy; aware of block-level cleanup |
| Compaction | Monitor failures, disk I/O, and space headroom |
| Tombstones | Delete data via controlled procedures; never edit binary files directly |
| Time | Synchronize clocks; manage out-of-order/duplicate/staleness |
| Cardinality | Dashboards for label-value/series counts and practical thresholds |
| Churn | Track series created/removed; fix dynamic label sources |
| Backups | Consistent snapshots stored independently, with tested restores |
| HA | Each Prometheus Server has its own TSDB; local durability limits understood |
| Remote | Do not confuse remote write/Agent mode with local Server TSDB |
| Observability | TSDB status API, `promtool tsdb`, and Prometheus internal metrics |
| Incident response | Runbooks for RAM/disk/query/churn/staleness |
| Security | Protect APIs, local disk, snapshots, and metadata labels |

## 34. Official References

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB, Head/WAL/chunks/index/tombstones layout, block duration, retention, snapshots, and sizing. Primary reference for layout.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): time series identified by metric name and labels; timestamped samples.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): label selectors, instant/range vectors, lookback, `offset`, `@`, and staleness.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/series`, `/api/v1/labels`, `/api/v1/label/<name>/values`, `/api/v1/status/tsdb`, and query endpoints.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool tsdb list`, `analyze`, `dump` with version-specific flags.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `storage.tsdb.retention`, scrape, and relabeling configuration.
- [Prometheus — Prometheus command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--storage.tsdb.path`, WAL/TSDB flags, retention, and version-specific options.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): sample types and histogram encoding/schemas in storage/query.
- [Prometheus source — TSDB index disk format](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/index.md): symbol table, series entries, postings, and chunk references.
- [Prometheus source — TSDB chunk disk format](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/chunks.md): chunk segment files, offsets, and encoding.
- [Prometheus source — WAL disk format](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/wal.md): records, pages, segment names, and checkpoints.

**Remember:** The local TSDB does not store "each sample = metric name + labels + number" as text records. **Each labelset forms a series**, and each series has **timestamped samples** encoded in chunks. The **index** uses symbols, series entries, and postings to locate matching labelsets; metadata in the index points to the chunks to read for a time range. **Head + WAL** ingest and recover new data, **blocks** store historical data, and compaction/retention manage block lifecycle. Performance and durability depend on cardinality, churn, sample volume, query patterns, disk, and backups; **never manually edit TSDB files** to treat an unverified symptom.
