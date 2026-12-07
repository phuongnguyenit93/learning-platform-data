# On-Disk Blocks, Metadata, and Series Lookup Index

## 1. Why Understand How Prometheus Stores and Looks Up Time Series?

Suppose Prometheus is collecting metrics from `checkout`, `payment`, node-exporter, and a Kubernetes cluster. Grafana runs the query:

~~~promql
sum by(service) (
  rate(http_requests_total{cluster="prod",job="checkout"}[5m])
)
~~~

When a new deployment accidentally uses `order_id` as a label, the number of time series surges. TSDB disk usage, memory pressure, and PromQL execution time all rise together. To diagnose this, we must answer:

- Where is new data written before it becomes an on-disk block?
- Which files does a block contain and what time range does it cover?
- How does `meta.json` differ from `index` and `chunks/`?
- Why can a query locate series by `job`/`service` without reading every sample on disk?
- How do label changes, compaction, retention, and series deletion affect the index?

This lesson belongs to the **TSDB** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. The content connects Prometheus operations from time series, scraping, discovery, and relabeling to PromQL, label design, recording/alerting rules, TSDB storage, Grafana integration, cardinality, and performance.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Head**, **WAL**, **m-mapped Head chunks**, and **persisted TSDB blocks**.
2. Read the structure of `meta.json`, `index`, `chunks/`, and `tombstones` inside a block.
3. Explain ULIDs, `minTime/maxTime`, `stats`, and `compaction` metadata.
4. Describe the symbol table, series entries, postings lists, and chunk references.
5. Explain how time bounds and label matchers select blocks, series, and samples.
6. Understand compaction, tombstones, retention, and conditions changing block counts.
7. Investigate disk usage/cardinality using `promtool tsdb list/analyze` and Prometheus self-metrics.
8. Avoid data-corrupting actions during backups, restores, or disk-full incidents.

## 2. Storage Architecture: Head and Blocks

Prometheus uses a local TSDB optimized for writing time-ordered metrics. Newly scraped data does not immediately reside inside a finalized ULID block.

~~~mermaid
flowchart TD
    A["Scrape / ingestion<br/>Time series samples"] --> H["Head<br/>Recent data"]
    H --> W["wal/<br/>Write-ahead log"]
    H --> MH["chunks_head/<br/>m-mapped chunks"]
    H --> C["Compactor<br/>Close data into block"]
    C --> B["Persisted ULID blocks"]
    B --> M["meta.json<br/>Time range + stats"]
    B --> I["index<br/>Symbols, series, postings"]
    B --> K["chunks/000001...<br/>Compressed samples"]
    B --> T["tombstones<br/>Logical deletion ranges"]
    B --> L["Subsequent compaction<br/>Larger blocks"]
~~~

| Component | Role | Common misconception |
| --- | --- | --- |
| **Head** | Recent series/samples, still mutable during ingest | Not a finalized ULID block |
| **WAL** | Write-ahead log to replay Head data after a crash | Not a historical block index |
| **`chunks_head`** | Head chunks memory-mapped to disk | Not the same as `chunks/` inside a ULID block |
| **Persisted block** | Stores data for a closed time interval | Can contain many metrics, not one metric/file |
| **Compactor** | Merges/rewrites blocks, building new index and chunks | A changing ULID does not mean data loss |
| **Retention** | Removes local data that is too old or exceeds limits | Typically deletes eligible **whole blocks** |

### 2.1. Newest Data Is Not Necessarily in a Persisted Block

If Prometheus scrapes `up{job="checkout"}` at 10:01 and the Head has not been compacted yet, a query at 10:02 still returns that sample. The query engine reads both the **Head** and **persisted blocks** as needed.

Consequently, do not check for the latest samples merely by listing ULID directories. Recent samples can still live in the Head, protected by the WAL, checkpoints, and Head chunks.

### 2.2. WAL Protects the Head Without Replacing Blocks

The WAL contains the information needed to recover data not yet fully persisted. After a restart, TSDB loads closed blocks and replays the WAL/checkpoints to rebuild the Head.

Deleting the WAL to free disk space can **lose samples not yet persisted in blocks** and jeopardize recovery. Never touch files of a live TSDB without verified backups and maintenance procedures.

## 3. On-Disk Block Directory Structure

Suppose Prometheus is started with:

~~~text
--storage.tsdb.path=/var/lib/prometheus
~~~

An example layout:

~~~text
/var/lib/prometheus/
├── 01JZ8JKZY6XSK3PTDP9ZKRWT60/
│   ├── chunks/
│   │   ├── 000001
│   │   └── 000002
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01JZ9CS9M8J1RAYT3CQXQ7RS5Q/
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
~~~

This is an **illustrative layout**, not a real database capture. Some files, chunk segments, or checkpoints may not exist at a given instant, and Prometheus versions may include additional files.

### 3.1. ULID Identifies a Block, Not a Service

The directory name `01JZ8JKZY6XSK3PTDP9ZKRWT60` is a **block's ULID**. It does not directly encode a metric name, `job`, or tenant. A block can contain series from thousands of targets, all bounded by the block's time window.

After compaction, the resulting block usually receives a **new ULID**. Do not hardcode a ULID path in dashboards or assume it remains unchanged across compactions.

### 3.2. Four Most Important Components

| Component | What it contains | Why it is needed |
| --- | --- | --- |
| `meta.json` | ULID, time bounds, stats, compaction provenance | Selects blocks by time and manages lifecycle |
| `index` | Labels/series and references to chunks | Looks up time series by label matchers |
| `chunks/000001` ... | Compressed chunks containing sample values and timestamps | Reads actual samples after series are identified |
| `tombstones` | Sample intervals marked for deletion | Prevents queries from returning deleted samples prior to physical rewrite |

`index` and `chunks/` use **binary formats**, not YAML, CSV, or JSON editable in a text editor. Do not look for a dedicated file named `http_requests_total`: metrics are organized by **series, chunks, and time ranges**.

### 3.3. Chunks vs. Chunk Segments

A **chunk** contains a sequence of consecutive samples for **one series**. Many chunks across many series are written into a **chunk segment file** such as `000001`.

According to Prometheus docs, persisted block segment files can reach roughly **512 MB by default**. A large block can span multiple segments. The number of segment files **does not equal** the number of series, metric names, or chunks.

## 4. Block Time: `minTime`, `maxTime`, and Units

### 4.1. Half-Open Time Interval

Block metadata records two timestamps in **Unix milliseconds**:

~~~json
{
  "minTime": 1750860000000,
  "maxTime": 1750867200000
}
~~~

Semantically, the block covers the interval:

~~~text
[minTime, maxTime)
~~~

It is **inclusive of `minTime`** and **exclusive of `maxTime`**.

Example:

~~~text
Block A: [00:00, 02:00)
Block B: [02:00, 04:00)
~~~

A sample at exactly 02:00 does not belong to Block A. The half-open rule cleanly expresses adjacent blocks without double-counting boundaries.

### 4.2. Meta Time Is Not Always the First/Last Sample Timestamp

If Block A has `minTime=00:00`, a specific series might only begin having samples at 00:17. Likewise, `maxTime=02:00` does not mean a sample exists at 02:00; that upper bound is **exclusive**.

Chunk references in the index carry min/max metadata for **each individual chunk**, allowing chunks outside the query range to be skipped.

### 4.3. Initially Around Two Hours, Longer After Compaction

Prometheus usually groups incoming data into **roughly two-hour blocks**. Background compaction can create longer blocks; backfills, out-of-order ingestion, or config/version differences can create other cases.

Do not determine block duration by subtracting timestamps embedded in ULID names. Read `minTime/maxTime` from each block's metadata or run `promtool tsdb list`.

### 4.4. Filtering Blocks Before Reading Chunks

If you query `rate(metric[5m])` at 10:30, the engine needs data around 10:25–10:30, not samples from previous months. Block metadata allows skipping blocks that do not intersect the needed time range at all.

That is the **time-filtering layer**. Next, the index selects **series by labels** before decoding chunks.

## 5. `meta.json`: Metadata of a Block

A simplified example:

~~~json
{
  "ulid": "01JZ8JKZY6XSK3PTDP9ZKRWT60",
  "minTime": 1750860000000,
  "maxTime": 1750867200000,
  "stats": {
    "numSamples": 138000,
    "numSeries": 700,
    "numChunks": 710
  },
  "compaction": {
    "level": 1,
    "sources": ["01JZ8JKZY6XSK3PTDP9ZKRWT60"]
  },
  "version": 1
}
~~~

The numbers are **illustrative**, not live execution output. Newer Prometheus versions may include additional stat fields such as `numFloatSamples`, `numHistogramSamples`, `numTombstones`, and compaction hints/parents.

| Field | Meaning |
| --- | --- |
| `ulid` | Unique block identifier |
| `minTime` | Inclusive lower bound, **Unix milliseconds** |
| `maxTime` | Exclusive upper bound, **Unix milliseconds** |
| `stats.numSamples` | Sample count recorded for **this block** |
| `stats.numSeries` | Series count in this block, not the entire database |
| `stats.numChunks` | Chunk count, not segment file count |
| `compaction.level` | Compaction level |
| `compaction.sources` | Source block ULIDs for provenance |
| `version` | Metadata format version supported by the TSDB reader |

### 5.1. Do Not Sum `numSeries` Across Blocks to Call It Active Series

A labelset such as `up{job="checkout",instance="a"}` can exist across 50 consecutive blocks. Summing `stats.numSeries` across 50 blocks counts that labelset **50 times**. The **current Head series** count is also distinct from unique historical series.

To measure active cardinality, track Head metrics and appropriate time-range/series statistics rather than summing block stats.

### 5.2. Compaction Level and Sources

Example:

~~~text
Block A [00:00,02:00) level=1
Block B [02:00,04:00) level=1
Block C [04:00,06:00) level=1

       Compaction
           |
           v

Block D [00:00,06:00) level=2
~~~

Block D gets a new ULID along with its own index and chunks. `compaction.sources` helps trace merge lineage and block provenance. Do not treat `sources` as a list of files you must manually copy to query.

### 5.3. Reading Metadata Safely

Linux examples on a system where you have read access:

~~~bash
cat /var/lib/prometheus/01JZ8JKZY6XSK3PTDP9ZKRWT60/meta.json
~~~

Or:

~~~bash
jq '{ulid,minTime,maxTime,stats,compaction,version}' \
  /var/lib/prometheus/01JZ8JKZY6XSK3PTDP9ZKRWT60/meta.json
~~~

These commands are **read-only**. Never edit `meta.json` to "keep data longer" or alter timestamps. TSDB may refuse to load or misinterpret data when metadata conflicts with index/chunks.

### 5.4. Viewing Block Metadata via HTTP API

Prometheus provides the endpoint:

~~~http
GET /api/v1/status/tsdb/blocks
~~~

Example:

~~~bash
curl --fail --silent --show-error \
  'http://localhost:9090/api/v1/status/tsdb/blocks' \
  | jq '.data.blocks[] | {ulid,minTime,maxTime,stats,compaction}'
~~~

This endpoint is marked **experimental** in Prometheus documentation and its name/schema may change. It returns blocks currently loaded by TSDB and does not completely replace inspecting the filesystem.

## 6. `chunks/` Stores Each Series' Samples

A series:

~~~text
http_requests_total{job="checkout",instance="checkout-a",status="200"}
~~~

has samples:

~~~text
09:00:00  1200
09:00:15  1211
09:00:30  1224
09:00:45  1232
...
~~~

TSDB does not append a new text line to a metric-named file for every sample. It **encodes and compresses** multiple samples into chunks, then places chunks inside the block's segment files.

### 6.1. One Series May Need Multiple Chunks

Conceptual example:

~~~text
Series checkout/status=200
  Chunk A: 00:00..00:39
  Chunk B: 00:39..01:18
  Chunk C: 01:18..01:59
~~~

These intervals are not a fixed chunk duration rule. They depend on sample counts/types, encoding, ingestion patterns, and compaction.

### 6.2. Chunks Store Sample Values; Index Stores Labels

A chunk holds encoded timestamp/value data for a series. Labels such as `job`, `instance`, and `status` are managed via the **index** so the reader knows which chunk belongs to which series.

The index references a chunk via a **chunk reference**. The reference encodes the offset within a segment in an internal format—not a text filename an operator can read with `cat`.

### 6.3. Float and Native Histogram Samples

Prometheus supports float and native histogram sample types. Chunk encoding format depends on the data type. Never read binary `chunks/000001` with an arbitrary decoder assuming it contains only simple floats.

To inspect samples, use PromQL/HTTP API or a version-matched `promtool`. Chunks are not a storage medium for raw exporter exposition text.

### 6.4. Block Size

Simplified:

~~~text
block size ≈ chunks bytes + index bytes + metadata + tombstones + overhead
~~~

Two workloads with the same 10 million samples can consume very different storage if series counts, label lengths, churn, histogram types, and compressibility differ.

## 7. `index`: Finding Series by Labels

A block's index supports looking up:

- Label names/values used within the block.
- Series containing specific label pairs.
- Complete labelsets of each series.
- A series' list of chunks along with time bounds and references.

It is not simply a text file mapping `metric name → path`. According to the TSDB index format specification, key sections include:

| Component | Role |
| --- | --- |
| **Symbol table** | Stores deduplicated label strings for reuse |
| **Series entries** | Stores a series' labelset and chunk metadata/references |
| **Postings** | Maps a `labelName=labelValue` pair to series references |
| **Postings offset table** | Helps the reader locate postings inside the binary file |
| **TOC / checksum** | Section entry points and format integrity checks |

### 7.1. Symbol Table Deduplicates Repeated Strings

Suppose there are three series:

~~~text
http_requests_total{job="checkout",instance="a",status="200"}
http_requests_total{job="checkout",instance="a",status="500"}
http_requests_total{job="payment",instance="b",status="200"}
~~~

Strings like `job`, `instance`, `status`, `checkout`, and `200` appear multiple times. The symbol table holds deduplicated strings; series entries reference them instead of repeating full text everywhere.

The real index has specific sorting/encoding rules. The listing is conceptual, not a literal byte layout of the binary file.

### 7.2. Series Entry Links a Labelset to Chunk References

Conceptually:

~~~text
SeriesRef S2:
  __name__="http_requests_total"
  job="checkout"
  instance="a"
  status="500"

  chunks:
    min=00:00 max=00:39 ref=A
    min=00:39 max=01:18 ref=B
    min=01:18 max=01:59 ref=C
~~~

A **series reference** helps the reader locate the entry within **that block**. It is not a global series ID across all blocks. After compaction, indexes/offsets may be rewritten.

Chunk metadata lets the reader skip chunks that do not intersect the query's time window **before decoding any samples**.

### 7.3. Postings List: From Label Pair to Series References

Given four series:

| Illustrative SeriesRef | Metric | Job | Status |
| --- | --- | --- | --- |
| S1 | `http_requests_total` | checkout | 200 |
| S2 | `http_requests_total` | checkout | 500 |
| S3 | `http_requests_total` | payment | 200 |
| S4 | `process_cpu_seconds_total` | checkout | absent |

We can visualize postings as:

~~~text
__name__="http_requests_total" -> [S1,S2,S3]
job="checkout"                -> [S1,S2,S4]
status="500"                 -> [S2]
job="payment"                -> [S3]
~~~

Postings **do not hold sample values**. They hold references to series containing the corresponding label pair.

### 7.4. Intersecting Postings for Multiple Matchers

PromQL:

~~~promql
http_requests_total{job="checkout",status="500"}
~~~

Has three conditions:

~~~text
__name__="http_requests_total" -> [S1,S2,S3]
job="checkout"                -> [S1,S2,S4]
status="500"                 -> [S2]

Intersection = [S2]
~~~

The reader selects S2 and uses S2's chunk metadata to read samples in the query range. It never needs to decode chunks of S1/S3/S4 when those series fail the selector.

This is a **logical model**. The engine can optimize intersection order, use caches, and compress postings differently depending on version.

### 7.5. Regex and Negative Matchers

Example:

~~~promql
http_requests_total{job=~"checkout|payment",status!="200"}
~~~

- Regex matchers may need to scan multiple label values and combine postings.
- Negative matchers require appropriate set/complement semantics.
- Missing labels on a series can affect matchers capable of matching empty strings.
- Broad regexes on high-cardinality labels can select many series and make queries expensive.

Do not claim every regex is always slow. Selecting a small finite set of values can be optimized, though broad selectors generally examine more candidates than narrow equality selectors.

### 7.6. The Index Does Not Look Up by Sample Value

For:

~~~promql
http_requests_total{job="checkout"} > 100000
~~~

The index locates series with `job="checkout"`. The `>100000` filter runs **after the engine reads sample values**; there is no direct postings list for `sample_value > 100000`.

This is why label design matters: labels narrow down the data scope before arithmetic evaluation begins.

## 8. From a Query to Files on Disk

Example at evaluation time 10:30:

~~~promql
rate(http_requests_total{
  cluster="prod",
  job="checkout",
  status=~"5.."
}[5m])
~~~

~~~mermaid
flowchart TD
    Q["PromQL + evaluation time + [5m]"] --> T["Determine required time range"]
    T --> B["Select Head and blocks overlapping required range"]
    B --> I["Use index/postings to select series by labels"]
    I --> R["Read series entries and chunk references"]
    R --> C["Skip chunks outside time range"]
    C --> S["Read and decode needed samples"]
    S --> F["Apply tombstones/staleness and rate semantics"]
    F --> O["Return vector with labels and rate values"]
~~~

There are **two filtering layers** limiting how much data gets read:

1. **Time:** skips blocks and chunks not intersecting the required range.
2. **Labels:** postings select series matching label matchers.

Then the engine evaluates `rate`, `sum`, `histogram_quantile`, comparisons, or vector matching.

### 8.1. Queries Crossing Block Boundaries

Suppose:

~~~text
Block A: [08:00,10:00)
Block B: [10:00,12:00)
Query rate(metric[5m]) at 10:02
Window needs samples around 09:57..10:02
~~~

The engine may need data at the end of A **and** the start of B (or Head if B is not yet a block). Never inspect only the newest block and conclude the query had fewer than two samples.

### 8.2. Historical Series Do Not Always Appear in Current Queries

A series may exist in last week's block index yet not appear in a current instant query because the metric went stale or lookback finds no valid sample. PromQL performs **time-specific sample selection**, distinct from the physical presence of historical series.

### 8.3. Grafana Range Queries Do Not Return Raw Chunks

Grafana typically calls `/api/v1/query_range` with `start/end/step` asking the engine to evaluate the expression at multiple timestamps. The response is **PromQL result** time series, not a dump of raw TSDB segment files.

If `step` is too small, the number of evaluations rises; if the expression has a broad selector, each evaluation may touch many series/chunks. Query cost depends on time range, expression, and cardinality combined.

## 9. Cardinality, Churn, and Index Pressure

### 9.1. A Dynamic Label Spawns Massive Numbers of Series

Avoid instrumenting:

~~~text
http_requests_total{job="checkout",uri="/orders/10001",status="200"}
http_requests_total{job="checkout",uri="/orders/10002",status="200"}
http_requests_total{job="checkout",uri="/orders/10003",status="200"}
...
~~~

Each distinct `uri` value can create a new labelset and time series. The index must store extra symbols, series entries, and postings. Head, WAL, chunks, and queries also suffer rising costs.

Use a route template instead:

~~~text
uri="/orders/{orderId}"
~~~

and avoid labels such as `request_id`, `order_id`, `user_id`, or `trace_id` in metrics.

### 9.2. Same Sample Count, Very Different Costs

- Workload A: 10 million samples across 1,000 stable series.
- Workload B: 10 million samples across 1 million short-lived series.

Workload B incurs far higher index/Head overhead and churn; many short chunks also compress poorly. Never size TSDB purely from bytes/sample while ignoring series and label counts.

### 9.3. Head Series Differs from Block `numSeries`

A series that stops being scraped still sits in historical blocks until retention removes them. `prometheus_tsdb_head_series` measures part of Head state, while `stats.numSeries` counts series **within a specific block**.

### 9.4. Fix Cardinality at the Source

Good steps:

1. Normalize route labels into finite templates.
2. Never put random IDs into labels.
3. Audit metrics per target and histogram buckets.
4. Check for duplicate targets from misconfigured service discovery/relabeling.
5. Use metric relabeling only after understanding potential label collisions.
6. Choose recording rules for frequently repeated aggregations, remembering recording rules **create additional series**.

A fast index helps queries locate matching series; it cannot compensate for instrumentation generating millions of unnecessary series.

## 10. Compaction: Larger Blocks Replace Smaller Blocks

### 10.1. Why Is Compaction Needed?

Initial blocks typically cover about two hours. Later, Prometheus can **merge consecutive blocks** into a block spanning a longer time range to reduce management overhead and optimize historical queries.

Example:

~~~text
Block A [00:00,02:00)   level=1
Block B [02:00,04:00)   level=1
Block C [04:00,06:00)   level=1

          compaction
              |
              v

Block D [00:00,06:00)   level=2
~~~

Block D gets a **new ULID**, new `meta.json`, new `index`, and chunks matching the compacted data. Source blocks A/B/C can be removed once writing and activating the new block completes.

Prometheus documentation notes that large compacted block spans can reach **10% of retention time or 31 days, whichever is smaller**. Backfills, versions, and configs can alter details; do not force every block to match a single duration.

### 10.2. Compaction Does More Than Concatenate Index Files

If you saved a series reference from index A, you cannot reuse that reference to read index D. In Block D, entries and chunk offsets can be regenerated; the compactor can also merge chunks and apply tombstones.

Operationally:

- The new block's metadata time range spans the source data.
- Series labels are organized into a dedicated index.
- Chunk metadata/references must point accurately to data inside the new block.
- Data marked for deletion can be removed during rewrite.
- The new block's stats are recomputed and may differ from simply summing the sources.

### 10.3. Why Does Disk Usage Spike Temporarily?

During compaction, **source blocks and the output block** can coexist on disk:

~~~text
Before:  [A][B][C]
During:  [A][B][C] + [new D]
After:                   [D]
~~~

Thus disk usage graphs can rise temporarily without an exporter suddenly emitting twice as many samples. However, if compaction fails repeatedly, disk space may not be reclaimed as expected.

Reserve headroom instead of setting `retention.size` equal to the full volume capacity.

### 10.4. Block Overlap and Backfill

Blocks with overlapping time spans do not automatically indicate file corruption. Backfills and out-of-order ingestion can create special cases handled by TSDB's compaction logic.

When seeing overlaps:

1. Read `meta.json` of all involved blocks.
2. Check `compaction.level`, `sources`, and hints if present.
3. Inspect compactor logs, import/backfill schedules, and Prometheus version.
4. Use appropriate `promtool` commands to inspect.
5. **Never** delete a block manually merely because metadata time ranges overlap.

## 11. Tombstones: Logical Deletion First, Physical Deletion Later

### 11.1. Why Not Edit Chunks in Place?

Persisted chunk segments are encoded/compressed for querying and compaction, not arbitrary per-sample deletion. When series deletion is requested by matcher and time range, TSDB can write **tombstones**—time intervals of a series to be treated as deleted.

Conceptual example:

~~~text
Series S2
  Samples in chunks:  09:00..10:00
  Tombstone interval: 09:15..09:45

Queries must skip samples inside the deleted interval.
~~~

Tombstones reference series inside the block and logically deleted intervals. They are not text strings for operators to edit manually.

### 11.2. Tombstones Do Not Guarantee Immediate Byte Reclamation

After deletion:

- Queries stop returning samples marked deleted.
- Old chunks may **still remain physically** on disk.
- The block's index may still contain that series entry.
- Space is reclaimed only when rewritten/compacted or removed by retention.

Therefore, **never treat the delete API as an "instant free disk space" button** during a disk-full incident.

### 11.3. The Admin API Is a Dangerous Operation

Prometheus provides an administrative endpoint to delete series:

~~~http
POST /api/v1/admin/tsdb/delete_series
~~~

Depending on configuration, the admin API must be explicitly enabled and can be blocked at reverse proxies. This is a data-mutating operation, not a read-only query.

**Never run it in production just to practice.** An overly broad matcher can wipe history across many services. Require backups, approval, and scope verification before any deletion.

### 11.4. Tombstones vs. Retention

| Mechanism | Target affected | When space is reclaimed |
| --- | --- | --- |
| Tombstone | Sample intervals of specific series | After rewrite/compaction |
| Time retention | Completely expired blocks | When cleanup deletes the block |
| Size retention | Oldest persistent blocks removed to meet size limit | When cleanup deletes the block |
| Fix instrumentation | **Future** samples/series | Historical blocks stay until retention/cleanup |

After reducing cardinality at the source, do not expect historical block indexes to shrink immediately. That data is already persisted; it requires retention/compaction or controlled deletion.

## 12. Retention and Storage Capacity

### 12.1. Time-Based Retention

Flag:

~~~text
--storage.tsdb.retention.time=15d
~~~

limits local historical data. When neither time nor size retention is configured, Prometheus typically defaults to **15 days**.

Because management operates per block, cleanup only deletes **completely expired blocks**, not individual samples the instant they pass the age cutoff. Prometheus docs note background block cleanup can lag slightly.

### 12.2. Size-Based Retention

Flag:

~~~text
--storage.tsdb.retention.size=80GB
~~~

caps retained persistent blocks by size. If both time and size retention are set, **whichever condition triggers first** determines what gets removed.

An important caveat: size retention is not an **absolute ceiling** on the entire TSDB directory. WAL, checkpoints, `chunks_head`, and blocks being compacted also consume disk. When cleanup runs, only persistent blocks are removed to satisfy size retention.

### 12.3. Reserving Headroom

Suppose a 200 GiB volume. Setting `retention.size` to 200 GiB leaves no room for:

- WAL replay/checkpoints.
- M-mapped Head chunks.
- Source and output blocks coexisting during compaction.
- Metadata, filesystem overhead, and ingestion bursts.

Prometheus recommends starting with a size retention of roughly **80–85% of disk capacity**, leaving **15–20%** headroom. For a 200 GiB volume, 80% is **160 GiB**. This is a sizing guideline, not a guarantee disk usage stays below 160 GiB.

### 12.4. Raising Retention Does Not Restore Deleted Data

If blocks were removed under 15-day retention, changing to 30 days **cannot recreate** deleted samples. Restoring them requires snapshots/backups or a long-term storage system that retained them.

Before lowering retention, assess impacts on incident investigation, SLOs, data compliance, dashboards, and `offset` queries.

## 13. WAL, `chunks_head`, and Consistent Backups

### 13.1. WAL Segments

Prometheus documentation describes WAL segments as typically around **128 MB**. The WAL protects Head data not yet fully persisted and is replayed on process recovery.

The WAL can consume more space than blocks because it does not achieve the same historical compaction density. Do not assume a large WAL means a broken index; check ingest rate, Head, compaction, and retention.

### 13.2. Never Share One TSDB Path Across Multiple Writers

Two Prometheus processes writing to the same TSDB data directory risk corruption. HA deployments use **replicas with separate TSDBs** and handle deduplication/remote storage at another layer—never a shared multi-writer folder.

### 13.3. Supported Filesystems

Prometheus recommends a local filesystem supporting required POSIX semantics; **NFS/EFS is unsupported** for local TSDB due to corruption risks.

In Kubernetes, choose a PersistentVolume meeting durability, latency, and IOPS needs. Do not confuse "the volume can be mounted" with "supported by Prometheus for TSDB".

### 13.4. Why Can Copying a Live Data Directory Be Inconsistent?

During a copy:

- Head and WAL change continuously.
- Compaction can create new blocks.
- Source blocks can be deleted after compaction.
- Files within a block are read at different instants.

An uncoordinated copy can miss files or mix inconsistent state across blocks, WAL, and Head.

Use **Prometheus-supported snapshots**, consistent filesystem snapshots, or stop the process under a tested backup procedure.

### 13.5. Snapshot API Requires Admin Access

Prometheus provides the endpoint:

~~~http
POST /api/v1/admin/tsdb/snapshot
~~~

It requires enabling/configuring the admin API properly, and you must check snapshot options to know how Head/blocks are handled in your Prometheus version. **Never call this endpoint on production just to practice a lesson.**

After restoring, check both TSDB health **and** critical time/label queries; seeing the process running does not prove every historical sample recovered.

## 14. Inspecting Blocks with `promtool`

The commands below illustrate **reading** a Prometheus TSDB on Linux. Never run on live systems outside authorized admin scope. In sensitive environments, use a snapshot or read-only copy.

### 14.1. Listing Blocks

~~~bash
promtool tsdb list /var/lib/prometheus
~~~

For friendlier dates/units:

~~~bash
promtool tsdb list --human-readable /var/lib/prometheus
~~~

Output typically includes:

~~~text
BLOCK ULID    MIN TIME    MAX TIME    DURATION    NUM SAMPLES    NUM CHUNKS    NUM SERIES    SIZE
...
~~~

Do not assume a block existing on disk is definitely loaded: `/api/v1/status/tsdb/blocks` reflects blocks currently recognized by TSDB depending on version/API support.

### 14.2. Analyzing Series/Labels in a Block

~~~bash
promtool tsdb analyze /var/lib/prometheus
~~~

The tool typically analyzes the **newest block** if no ULID is given. To target a specific block:

~~~bash
promtool tsdb analyze --limit=10 \
  /var/lib/prometheus \
  01JZ8JKZY6XSK3PTDP9ZKRWT60
~~~

Depending on version, output helps investigate:

- Metrics consuming the most series.
- High-cardinality labels and label pairs.
- Label values contributing many series.
- Churn and compaction characteristics.

Verify exact syntax via `promtool tsdb analyze --help` for your version. Results for **one block** do not represent unique active series across the whole database.

### 14.3. Analyzing a Selector by Metric

Some versions support `--match`:

~~~bash
promtool tsdb analyze --match='{__name__="http_requests_total"}' \
  /var/lib/prometheus \
  01JZ8JKZY6XSK3PTDP9ZKRWT60
~~~

This is only an example matcher set, not an arbitrary PromQL query. If the command/version reports unsupported flags, check official help rather than altering TSDB files.

### 14.4. Reading Metadata with `jq`

~~~bash
find /var/lib/prometheus -maxdepth 2 -name meta.json -print
~~~

~~~bash
jq '{ulid,minTime,maxTime,stats,compaction}' \
  /var/lib/prometheus/01JZ8JKZY6XSK3PTDP9ZKRWT60/meta.json
~~~

These commands read text metadata; they **do not verify CRCs across index/chunks** and do not replace Prometheus loading the block cleanly.

### 14.5. Viewing Blocks via HTTP API

~~~bash
curl --fail --silent --show-error \
  'http://localhost:9090/api/v1/status/tsdb/blocks' \
  | jq '.data.blocks[] | {ulid,minTime,maxTime,stats,compaction}'
~~~

This endpoint is marked **experimental** in Prometheus documentation. Managed backends may not support it or may differ in schema; never hardcode its output in automation without version testing.

## 15. Prometheus TSDB Self-Monitoring

Prometheus typically exports self-metrics. Examples to cross-check against `/metrics` on your deployed version:

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
prometheus_tsdb_head_chunks
~~~

~~~promql
prometheus_tsdb_head_samples_appended_total
~~~

~~~promql
prometheus_tsdb_compactions_total
~~~

~~~promql
prometheus_tsdb_compactions_failed_total
~~~

Not every version shares identical metric names/labelsets; if a metric is absent, do not arbitrarily treat it as 0.

### 15.1. Rising Head Series

~~~promql
prometheus_tsdb_head_series
~~~

A sharp jump after a rollout can stem from:

- A dynamic label such as `order_id`.
- Added targets or scrape duplication.
- Changing `pod`/`instance` labels creating new series.
- Enabling many histogram buckets or metric families.
- Churn from short-lived workloads.

Combine current Head figures with persisted block analysis to pinpoint the source; never conflate the two statistics.

### 15.2. Ingestion Rate

If present:

~~~promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

Values are in **samples/second**. If series count rises while application traffic stays flat, inspect new metrics and label dimensions.

### 15.3. Compaction Failures

If present:

~~~promql
increase(prometheus_tsdb_compactions_failed_total[1h])
~~~

Rising values warrant investigating logs, disk capacity, filesystem errors, OOMs, and compaction behavior. Avoid restarting repeatedly before understanding the cause.

### 15.4. The Query Engine Must Also Be Monitored

A well-indexed TSDB does not make every PromQL query fast. Slow queries can stem from:

- Regex/negative matchers selecting too many series.
- Overly long query ranges.
- Range queries with too many steps.
- Histograms, recording rules, or joins with many inputs.
- CPU, page cache, and disk I/O pressure.
- Churn degrading compression and cache efficiency.

Use Query Inspector/Grafana and query stats APIs if supported, rather than counting ULID folders alone.

## 16. Runbook: Block Storage Grows After Rollout

### Step 1 — Verify the Symptom

Record:

~~~text
Time disk usage increased:
Any recent deployments?
Did Head series rise or only WAL/blocks?
Is compaction running or failing?
For which dashboards did query latency increase?
~~~

Do not assume every disk spike is a memory leak; compaction can require temporary disk space.

### Step 2 — Check Head and Ingestion

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

Compare before/after the rollout on the exact Prometheus replica/backend, verifying the metrics actually exist.

### Step 3 — Inspect Blocks Over Time

~~~bash
promtool tsdb list --human-readable /var/lib/prometheus
~~~

Look for blocks with unusually high size, `numSeries`, or `numChunks` compared to blocks of similar duration and traffic.

### Step 4 — Locate the Cardinality Source

~~~bash
promtool tsdb analyze --limit=20 /var/lib/prometheus
~~~

Inspect `uri`, `pod_uid`, `user_id`, `order_id`, and surging metric families. A label created per request usually needs to be fixed in instrumentation.

### Step 5 — Fix at the Source

- Normalize URL templates and remove dynamic IDs.
- Keep label values bounded.
- Fix scrape duplication or faulty discovery/relabeling.
- Prune unnecessary metric families/buckets.
- Use verified recording rules for repeated queries while accounting for newly created series.
- Optimize dashboard selectors, aggregations, time ranges, and steps.

**Never delete** `chunks/`, `index`, or edit `meta.json` on a running TSDB to reduce series count.

### Step 6 — Verify

- Head series/ingestion rate stabilizes.
- New blocks show reasonable stats/sizes.
- Compaction runs without errors.
- Grafana query performance improves.
- Label changes did not break dashboards/alerts.
- Historical data expires via retention, not instantly upon fixing the exporter.

## 17. When Suspecting Corruption or Lost History

| Symptom | Possibilities to investigate |
| --- | --- |
| Cannot read `meta.json` | Malformed JSON, format/version mismatch, or missing file |
| `index` reports checksum error | Corrupt index or I/O/filesystem fault |
| Chunk read failure | Damaged chunk segment or invalid reference |
| Disk full during compaction | Insufficient headroom for output block |
| Very slow restart | Large WAL replay or slow disk |
| Missing historical interval | Retention, deleted block, or corruption |
| Current data present, historical missing | Head works yet historical blocks have issues |
| No new ULID blocks | Head has not compacted yet or compaction is failing |
| Block overlap | Backfill/OOO or special lifecycle |
| Deleted series yet size unchanged | Tombstones awaiting rewrite/compaction |
| `numSeries` grows while traffic flat | Label churn/cardinality |
| Slow queries with broad matchers | Selecting/reading too many series/chunks |

### 17.1. Safe Procedure

1. Check disk, logs, filesystem, version, and retention.
2. Never delete or edit blocks while Prometheus is writing.
3. Create a consistent snapshot/backup via a supported procedure.
4. Use metadata-reading tools and inspect blocks on a snapshot/read-only copy.
5. If corruption is confirmed, prefer restoring blocks from a trusted backup.
6. Only consider deleting a corrupt block or WAL as a **last resort**, with accepted data loss and owner approval.
7. After recovery, query key time ranges and labels to verify integrity.

### 17.2. Why Not Edit JSON Metadata?

`meta.json` is easy to open in an editor, yet it is **part of the database format**. Changing `minTime` does not give chunks more data; instead it corrupts query bounds. Changing `stats.numSeries` does not reduce actual series. Changing `sources`/`level` breaks compaction bookkeeping.

### 17.3. Why Not Place Two Prometheus Instances on the Same NFS Path?

Local TSDB is not designed for shared multi-writer storage, and NFS/EFS is unsupported for local TSDB due to corruption/consistency risks. HA requires replicas with separate data directories and an appropriate remote/dedup solution.

## 18. Practice Exercises with Answers

### Exercise 1 — Block Filenames

Which files/directories make up a persisted block, and what role does each play?

**Answer:** `meta.json` defines metadata/time range; `index` maps labels/series/chunk refs; `chunks/` holds compressed samples; `tombstones` marks logically deleted ranges.

### Exercise 2 — Head and Block

Prometheus just scraped `up=1`, yet no new ULID block appears. Can the sample be queried?

**Answer:** Yes, because recent samples sit in the **Head** and the query engine reads the Head.

### Exercise 3 — Timestamp Units

Is `minTime=1704067200000` in seconds or milliseconds?

**Answer:** **Unix milliseconds**; never pass it directly to an HTTP API parameter expecting Unix seconds without converting units.

### Exercise 4 — Half-Open Time Range

A block covers `[00:00,02:00)`. Does a sample at exactly `02:00` belong to that block?

**Answer:** No, `maxTime` is an **exclusive** bound.

### Exercise 5 — Intersecting Postings

Given:

~~~text
__name__=http_requests_total -> S1,S2,S3
job=checkout                -> S1,S2,S4
status=500                 -> S2
~~~

What does `http_requests_total{job="checkout",status="500"}` select?

**Answer:** **S2**, as it is in the intersection of all three sets.

### Exercise 6 — Index by Sample Value?

Does `http_requests_total{job="checkout"} > 10000` have postings for the number 10000?

**Answer:** No. The index selects series by labels; the engine reads samples and then evaluates the numeric comparison.

### Exercise 7 — Multiple Blocks

Three blocks each have `stats.numSeries=700`. Can you state there are currently 2100 unique active series?

**Answer:** No. The same series can appear in all three blocks; per-block stats are not unique active cardinality.

### Exercise 8 — Compaction Changes References

Blocks A/B are compacted into D. Can you keep a chunk offset from A to read D?

**Answer:** No. Block D has its own regenerated index/chunks and references.

### Exercise 9 — Tombstones

Series were deleted, yet the block did not shrink. Why?

**Answer:** Tombstones are logical deletions; reclaiming physical space requires rewrite/compaction or retention cleanup.

### Exercise 10 — Dynamic Labels

An exporter emits `uri="/orders/12345"`, `uri="/orders/12346"`, etc. What happens?

**Answer:** Each value creates a new labelset/series, increasing Head/index/WAL/chunk overhead. Use route template `/orders/{orderId}`.

### Exercise 11 — Queries Across Block Boundaries

Querying `rate(metric[5m])` at 10:02 where A ends at 10:00 and B starts at 10:00. Is A needed?

**Answer:** Yes, samples from 09:57..10:00 in A and 10:00..10:02 in B/Head may be needed.

### Exercise 12 — Size Retention

A 200 GiB volume has `retention.size = 200 GiB`. Is this safe?

**Answer:** Not yet. WAL/`chunks_head` and compaction need headroom, so set a lower limit with appropriate buffer.

### Exercise 13 — WAL Deleted

What happens if `wal/` is deleted before the Head compacts?

**Answer:** Newly ingested unpersisted samples can be lost and recovery compromised. Never do this without an approved recovery procedure.

### Exercise 14 — Backups

Why does copying a live TSDB directory not produce a consistent backup?

**Answer:** Files change mid-copy; use a supported snapshot/backup or consistency-preserving workflow.

### Exercise 15 — Cardinality

Which tool helps inspect series/label pairs of a persisted block?

**Answer:** `promtool tsdb analyze /var/lib/prometheus [blockULID]` using verified syntax on an appropriate snapshot/path.

### Exercise 16 — HA and NFS

Should two Prometheus replicas write to the same TSDB folder on NFS?

**Answer:** No. Local TSDB is not meant for shared multi-writer storage, and NFS/EFS is unsupported by Prometheus for local TSDB.

## 19. TSDB Block Operations Checklist

- [ ] Distinguish Head/WAL/`chunks_head` from ULID persisted blocks.
- [ ] Know the exact location of `--storage.tsdb.path`.
- [ ] Understand a block covers a time range and holds many metrics/series.
- [ ] Accurately identify `meta.json`, `index`, `chunks/`, and `tombstones`.
- [ ] Confirm `minTime/maxTime` are in milliseconds and represent `[min,max)`.
- [ ] Do not assume every block stays two hours long after compaction.
- [ ] Understand ULID identifies a block, not a series.
- [ ] Know `numSeries` is a single block's series count, not active unique series.
- [ ] Understand symbol table string deduplication.
- [ ] Understand series entries map labelsets to chunk references.
- [ ] Understand postings lists select series by label pairs.
- [ ] Never confuse label indexing with sample value filtering.
- [ ] Recognize regex/negative matchers can select more series than expected.
- [ ] Know chunks are encoded/compressed and store a series' samples.
- [ ] Understand queries can touch multiple blocks and Head across boundaries.
- [ ] Understand staleness/lookback can omit historical series at present timestamps.
- [ ] Know compaction builds a new block/index and temporarily increases disk usage.
- [ ] Never manually delete blocks when seeing overlaps or changing ULIDs.
- [ ] Understand tombstones are logical deletions; space drops on rewrite/cleanup.
- [ ] Understand time/size retention typically removes whole blocks.
- [ ] Reserve headroom for WAL, `chunks_head`, and compaction.
- [ ] Never manually edit `meta.json`/`index`/`chunks` in a running TSDB.
- [ ] Never delete WAL to resolve disk-full without understanding data loss.
- [ ] Never use NFS/EFS or a multi-writer TSDB path.
- [ ] Know `promtool tsdb list/analyze` and the blocks API can vary by version.
- [ ] Monitor Head series, ingest rate, compaction failures, and disk usage.
- [ ] Reduce label cardinality in instrumentation rather than merely expanding disks.
- [ ] Take consistent backups/restores and test queries after restoring.

**Remember:** `meta.json` tells **which block and what time range**; `index` tells **which labelsets exist and where their chunks live**; `chunks/` holds the **actual compressed samples**; `tombstones` marks **data to exclude from results**. Prometheus filters **by time and by labels** before reading/decoding samples, keeping queries practical even on large TSDBs. Nevertheless, excessive label cardinality still imposes heavy costs on Head, index, WAL, disk, and queries.

## References

- [Prometheus — Storage: on-disk layout, compaction, retention, WAL, and filesystem](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — TSDB index disk format: symbols, series, postings, and TOC](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/index.md)
- [Prometheus — Block metadata structure](https://github.com/prometheus/prometheus/blob/main/tsdb/block.go)
- [Prometheus — HTTP API: TSDB blocks](https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-blocks)
- [Prometheus — promtool tsdb list/analyze](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — TSDB chunk format](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/chunks.md)
- [Prometheus — TSDB WAL format](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/wal.md)
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus — PromQL querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Metric and label naming practices](https://prometheus.io/docs/practices/naming/)
