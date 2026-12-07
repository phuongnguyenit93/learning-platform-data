# Block Compression and Background Compaction

## Lesson Objectives

In the **TSDB** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus continuously ingests metric samples in a time-series model, serving PromQL/Grafana queries and alerting rules while reorganizing on-disk data so querying, storage, and recovery remain efficient. Two concepts often conflated are **compression** and **compaction**: they are related, yet not synonymous.

- **Chunk compression** stores samples of the same series in a compact binary representation, exploiting consecutive timestamps and values. For float samples, Prometheus traditionally uses XOR-style encoding; newer versions may support other encodings per configuration.
- **Block compaction** is the background process of reorganizing one or more TSDB blocks into a new block, rebuilding indexes/chunks, merging eligible time windows, and applying deletions (tombstones) when eligible.
- **Retention** keeps/removes old data by age or size; it does not turn 2 hours of data into 2 hours of "lower-detail" data.
- **WAL (write-ahead log)** and **Head** hold active write data and support restart recovery; they differ from finalized immutable blocks.

After this lesson, you will be able to:

1. Explain the flow **scrape → Head/WAL → ~2h block → multi-level compaction → retention**.
2. Read the TSDB directory layout, distinguishing `chunks`, `index`, `meta.json`, `tombstones`, `wal`, and `chunks_head`.
3. Understand the difference between **sample encoding/compression** and **block merging**, without confusing compaction with downsampling or remote storage.
4. Explain why a new block exists **concurrently** with source blocks and its capacity-planning consequences.
5. Calculate storage examples from sample rate, retention, bytes/sample, WAL/Head, and compaction headroom.
6. Analyze Prometheus self-monitoring metrics for compaction, reloads, block counts, Head/WAL, and failures.
7. Read block lists via `/api/v1/status/tsdb/blocks` and `promtool tsdb list`, interpreting `minTime`/`maxTime`/`level`/`sources`.
8. Design appropriate time/size retention policies, recognizing differences between current Prometheus configuration and legacy CLI flags.
9. Distinguish normal compaction from overlap/out-of-order, deletes/tombstones, and backfill scenarios.
10. Conduct a **read-only** observation lab in a test environment; never manually delete or edit block directories.
11. Troubleshoot issues: slow or failing compaction, disk spikes, insufficient headroom, block backlogs, slow queries, and long restarts.
12. Write monitoring, recovery, and operational handover checklists without promising that compaction guarantees durability or high availability.

**Lesson scope:** Files, commands, metric names, and configurations shown apply to **Prometheus server mode with local TSDB**. Grafana, Thanos, Mimir, remote write receivers, Prometheus Agent mode, or different Prometheus versions may run compaction and retention differently. Always verify any intervening command against the real version and on a copy/lab environment first.

## 1. Why Does Prometheus Need Compression and Compaction?

Prometheus collects massive amounts of structurally similar samples:

```text
http_requests_total{service="checkout",instance="a:8080"} 1000 @ 10:00:00
http_requests_total{service="checkout",instance="a:8080"} 1008 @ 10:00:15
http_requests_total{service="checkout",instance="a:8080"} 1020 @ 10:00:30
...
```

Timestamps are evenly spaced, labels repeat identically per series, and Counter/Gauge values often evolve smoothly. Storing every sample as full text would impose huge disk, index, and I/O costs.

Prometheus solves this with two layers:

1. **Chunk encoding:** stores a series' sample sequence inside one or more efficiently encoded chunks, avoiding repeating the full labelset per sample. For float samples, XOR encoding exploits matching bits across consecutive values; timestamps are also delta-encoded efficiently.
2. **Block layout and compaction:** data is eventually closed into time-windowed blocks containing an index for metric/label lookup, chunks for reading samples, and metadata defining the range. Background compaction merges smaller blocks into larger ones, reducing block management overhead and fragmented chunks.

**Compaction does not reduce sample count by default.** During normal compaction without deletions, logical sample counts are preserved; the system simply reorganizes and re-encodes them. It does not compute 5-minute averages or drop load spikes to save disk.

### 1.1. Three Distinct Efficiency Metrics

| Metric | What it describes | How compaction/compression may affect it |
| --- | --- | --- |
| Bytes/sample | Relative size of samples/chunks | Encoding and chunking can reduce overhead |
| Block count | How many TSDB data units must be managed | Compaction merges multiple blocks into fewer blocks |
| Query time | I/O, index/chunk reads, caching, series count | May improve due to fewer blocks, though still depends on query/cardinality |
| Ingestion time | Ability to append samples/WAL/Head | Compaction shares resources and can cause I/O/CPU contention |
| Retention age | How long old data is kept | Determined by retention policy, not compression ratio |
| Durability | Survival across disk/node failure | Local compaction **does not** create replication or backups |

### 1.2. Data Flow Diagram

```mermaid
flowchart LR
    A["Targets / exporters"] --> B["Scrape + sample validation"]
    B --> C["Head: recent samples and active series"]
    C --> D["WAL + chunks_head on disk"]
    C --> E["Head compaction / initial block cut"]
    E --> F["~2h block: chunks, index, meta"]
    F --> G["Background block compaction"]
    G --> H["Longer block: new chunks + index"]
    H --> I["Retention cleanup by time/size"]
    C --> Q["PromQL Query Engine"]
    F --> Q
    H --> Q
```

This diagram is a logical model: the WAL protects the write path and Head can use memory-mapped chunks; internal mechanics vary by version. Operators must never assume a newly scraped sample immediately sits inside a finalized two-hour immutable block.

## 2. TSDB Components Before Compaction

### 2.1. Head: The Active Write Region

The **Head** is the region actively accepting new series samples. Prometheus appends samples on scrape intervals or other ingest paths while maintaining structures for querying near real time. Head data is **not yet a finalized immutable block** on disk.

The Head may contain:
- Information about active series.
- Open chunks and closed chunks still belonging to the Head.
- In-memory metadata/index supporting appends and queries.
- Recovery and durability structures tied to WAL/Head chunks.

**Do not equate "Head in RAM" with "zero bytes on disk".** Prometheus uses `chunks_head` for memory-mapped Head chunks and `wal`; both consume real disk space.

### 2.2. WAL: Protecting the Append Path

The WAL records data so Prometheus can replay it on restart or crash before Head data compacts into blocks. Per official storage docs, the WAL uses roughly **128 MB** segment files; the server retains at least a minimum number of WAL files and can keep more to cover uncompacted data.

Keep three things in mind:

- **The WAL is not a backup of the whole TSDB.** Once blocks compact and corresponding WAL segments are safe to truncate/checkpoint, they can be cleaned up.
- **The WAL is normally larger than compacted blocks.** Never take WAL byte size to predict bytes/sample inside immutable blocks.
- **WAL replay after restart costs time, CPU, and RAM**, especially when cardinality, traffic, or WAL backlog is high.

### 2.3. `chunks_head`: Persisted/Mmapped Head Chunks

Prometheus can flush closed chunks belonging to the Head to memory-mapped files. They remain part of the Head/WAL lifecycle rather than immutable **ULID blocks** with full index/meta files.

Thanks to mmap, not every recent closed chunk stays on the Go heap, yet the files still reside on disk; `retention.size` is not a hard quota immediately trimming bytes from `chunks_head`.

### 2.4. Finalized Blocks: Operationally Immutable

A normal TSDB block is identified by a **ULID** and has a typical layout:

```text
data/
├── 01J2M6...ULID_A/
│   ├── chunks/
│   │   ├── 000001
│   │   └── 000002
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01J2M7...ULID_B/
│   ├── chunks/
│   │   └── 000001
│   ├── index
│   └── meta.json
├── chunks_head/
│   └── 000001
└── wal/
    ├── 000000123
    └── checkpoint.00000012/
        └── 000000000
```

ULID/filenames above are illustrative, with no guarantee every version has identical file counts or `tombstones` always present.

| Component | Role |
| --- | --- |
| ULID block directory | Identifies a finalized block for reading |
| `chunks/` | Segment files holding time-series data chunks |
| `index` | Maps metric/labelsets and postings to find series/chunks |
| `meta.json` | Min/max time, stats, compaction level, and sources |
| `tombstones` | Sample intervals marked deleted before necessarily being physically removed |
| `wal/` | Write-ahead log for the Head, enabling recovery |
| `chunks_head/` | Head chunks placed on disk/mmapped |

According to Prometheus docs, chunk segments inside blocks can reach up to **512 MB by default**. That is the **segment file** size, not "512 MB per block".

## 3. Reading `meta.json` to Understand a Block

An illustrative shortened metadata file:

```json
{
  "ulid": "01J2M7AK8D4H1CQXX6CZ9SP51P",
  "minTime": 1717200000000,
  "maxTime": 1717207200000,
  "stats": {
    "numSamples": 24000000,
    "numSeries": 100000,
    "numChunks": 150000
  },
  "compaction": {
    "level": 1,
    "sources": ["01J2M7AK8D4H1CQXX6CZ9SP51P"]
  },
  "version": 1
}
```

**This is illustrative JSON**, not metadata read from an actual TSDB. Timestamps are in **Unix milliseconds**, and `maxTime - minTime = 7,200,000 ms = 2 hours`. Some internal fields/versions may differ.

### 3.1. Field Meanings

- `ulid`: block identifier; do not treat it as a PromQL evaluation timestamp or series ID.
- `minTime`: start of the time range managed by the block.
- `maxTime`: upper boundary of the block. In common TSDB representation, a block covers **[minTime, maxTime)** (upper bound exclusive); read both.
- `stats.numSeries`: number of series stored in this block, not current active series.
- `stats.numSamples`: sample count in this block, not total TSDB or ingest samples/s.
- `stats.numChunks`: chunk count, not series count.
- `compaction.level`: compaction level; higher levels **usually** mean the block went through more compaction rounds, though you cannot derive byte savings from it alone.
- `compaction.sources`: source ULIDs recorded in metadata across compaction rounds; used for lineage checks, not to restore raw source files once cleaned up.

### 3.2. `level` Is Not a "Lossy Compression Level"

Compaction level is **not a gzip level** or "sample resolution reduction". A level 2 block does not keep only half the samples of level 1 blocks. It is metadata tracking the block reorganization workflow.

### 3.3. Why Can Pre- and Post-Compaction Block Stats Differ?

When comparing source blocks with compacted output:

- Block count drops (e.g., 3 into 1).
- Chunk count can change due to re-encoding/merging.
- Index size and posting counts can change.
- Logical sample totals are generally preserved **unless** tombstones, policy-excluded ranges, or overlap/duplicate rules apply specific semantics.
- `numSeries` is not simply the sum of source `numSeries`, because the same series often appears in multiple blocks.

**Do not expect** `output.numSeries = sum(source.numSeries)` as an invariant. If a series appeared in all three blocks, the output typically holds one series identity representing the merged data across the output range.

## 4. How Does Chunk Compression Differ from Block Compaction?

### 4.1. Encoding Float Samples Inside Chunks

Samples in a series usually have nearly regular timestamps and float values. Prometheus traditionally uses delta-based timestamp encoding and **XOR of consecutive float bit patterns**; when many bits stay unchanged, bit count per sample can be much lower than a raw 64-bit double each time.

Logical example:

```text
t0: 1717200000  value: 100.0
t1: 1717200015  value: 100.5
t2: 1717200030  value: 101.0
t3: 1717200045  value: 100.5

No need to repeat long labelsets for each sample;
timestamps and float patterns are encoded relative to preceding values.
```

This illustrates the **principle**, not the exact XOR bitstream. Compression ratio varies by metric nature: a steady Counter differs from a noisy Gauge or histogram.

**Version note:** Current Prometheus config documentation describes `storage.tsdb.chunk_encoding.floats` with `xor`/`xor2` and compatibility constraints when using XOR2. Do not claim all Prometheus instances only write XOR, nor enable new encodings blindly when using Thanos/remote tools or needing rollback compatibility to older versions.

### 4.2. Histograms Do Not Use the Exact Same Float Path

A **classic histogram** consists of multiple float series (e.g., `_bucket{le="..."}`, `_count`, `_sum`) stored through standard float series mechanics.

A **native histogram** is a specialized sample type containing bucket/count/sum layouts encoded via histogram-specific mechanics. Consequently, bytes/sample, index cost, query speed, and compaction behavior differ from classic histograms. Use real measurements for capacity planning rather than assuming 1 byte/sample across all native histogram samples.

### 4.3. What Does Block Compaction Do?

When the compactor picks eligible blocks, it:
1. Reads metadata and selects the set of source blocks.
2. Opens index/chunk readers for the sources.
3. Merges series/chunks by identity and time range; resolves overlaps if present per compactor semantics.
4. Applies eligible tombstones so deleted data is excluded from the new block.
5. Writes index, chunks, and meta for the new output block.
6. Ensures the new block loads cleanly and replaces the source blocks properly.
7. Cleans up source blocks once the output is safe and managed by TSDB.

Compaction reduces the number of blocks queries must inspect and improves chunk/index layout. However, it also **consumes CPU, disk reads/writes, and I/O bandwidth**; while running, ingestion and queries share those resources.

### 4.4. Compaction Is Not Downsampling

| Task | Input → Output | Changes data resolution? |
| --- | --- | --- |
| Chunk encoding/compression | Samples → more compact bytes | Usually no |
| TSDB block compaction | Multiple blocks / blocks with tombstones → new block | Usually does not downsample |
| Retention | Old blocks → deleted upon expiry/quota | Causes **policy-based data loss**, not sampling |
| Recording rule | PromQL expression → new series on evaluation schedule | Creates **separate aggregated series** |
| Long-term backend downsampling | High-resolution data → lower-resolution rollups | Yes, depending on backend/policy |

Prometheus local block compaction **does not automatically convert** 15-second samples into 5-minute averages. Thanos or long-term storage systems may run their own downsamplers/compactors; do not apply those descriptions to standard local TSDB compaction.

## 5. From Head to an Initial ~2-Hour Block

Prometheus docs describe samples being grouped into initial blocks roughly **two hours** long. Near-real-time data stays in the Head, while finalized blocks are written to their own ULID directories.

### 5.1. Illustrative Timeline

```text
00:00 ────── 02:00 ────── 04:00 ────── 06:00 ────── 08:00
 |  Block A ~2h  |  Block B ~2h  |  Block C ~2h  |
                                      | Head receiving near-current samples ...

Once small blocks become eligible:
[ Block A ][ Block B ][ Block C ] → [ New longer block ]
```

This timeline is a **conceptual model**. Scrape schedules, WAL processing, Head compaction timing, restarts, and newer features can delay blocks or alter boundaries. Never assume the instant the clock hits 02:00 Prometheus has necessarily completed compaction.

### 5.2. Two Hours Is a **Time Window Size**, Not a Cron Schedule

There is no simple cron job "merge all blocks every 2 hours on the hour" that users toggle arbitrarily. TSDB runs an **internal** planner and compaction loop inspecting blocks, time spans, Head state, and runtime conditions.

Restarting right before an expected boundary does not force an immediate new block on startup; WAL/Head replay and compaction scheduling remain internal.

### 5.3. A New Block Is Not a WAL Checkpoint

**Head compaction** produces an immutable TSDB block for data old enough to close. **WAL checkpoint/truncation** manages the write log needed to replay the Head. They coordinate, yet remain distinct tasks.

Seeing many WAL segments while block count has not risen yet does not automatically prove the compactor is hung; it may simply reflect recent ingestion not yet reaching the boundary, a large Head, or internal scheduling. Inspect multiple metrics and logs before diagnosing.

### 5.4. New Data Is Queryable Before Entering a Block

Right after scraping, Prometheus can serve queries from the Head. Grafana users do not wait two hours. If a query "loses the last 2 hours of data", do not assume compaction caused it—check ingestion, WAL/Head replay, scrapes, staleness, and query range.

## 6. Multi-Level (Leveled) Compaction of Finalized Blocks

Once initial blocks exist, Prometheus runs **background compaction** to reorganize blocks into longer spans. Official storage documentation specifies a ceiling on compacted block time spans of **10% of retention time or 31 days, whichever is smaller**. This is an **upper bound** on block span, not a guarantee that on-disk blocks will hit that exact duration.

### 6.1. Why Merge Small Blocks?

Suppose retention is 30 days and everything remained in 2-hour blocks:

\[
N_{\text{block}} = \frac{30 \times 24}{2} = 360
\]

With large datasets, 360 blocks add overhead when:
- Loading block lists/metadata.
- Opening many index/chunk readers for long queries.
- Managing postings, symbol tables, chunks, and file descriptors.
- Running retention cleanup, backups, and consistency checks.

Merging adjacent blocks into larger ones reduces block-count overhead. Yet the goal is not **"as few blocks as possible"**: overly long blocks carry heavy compaction cost, lose retention-expiration granularity, and cause I/O spikes.

### 6.2. Leveled Compaction Illustration

```text
Initial blocks:
  [00:00-02:00] [02:00-04:00] [04:00-06:00] [06:00-08:00] ...
        low level            low level          low level

Eligible compaction:
  [       longer span block       ] [     remaining blocks     ]

Later round (when enough eligible blocks exist):
  [             even longer block                   ]
```

Actual level durations are decided by the TSDB planner based on version, configuration, and data. Never read a level diagram as "always exactly three 2-hour blocks into one 6-hour block"; that is merely an example of merging.

### 6.3. Calculating the Ceiling from Retention

When time retention is configured:

| Retention time | 10% of retention | Documented block span ceiling |
| --- | ---: | --- |
| 15 days | 1.5 days (36 hours) | Up to 36 hours |
| 30 days | 3 days | Up to 3 days |
| 90 days | 9 days | Up to 9 days |
| 400 days | 40 days | Up to 31 days |
| 7 days | 16.8 hours | Up to 16.8 hours |

**Note:** This table calculates only the **limit**, not an exact prediction of real block durations. Smaller blocks, backfill blocks, older blocks created under previous configs/versions, or policy-capped blocks can coexist.

If retention is primarily **size-based** rather than time-based, check how your Prometheus version determines compaction ranges; never infer "a block will grow to 10% of disk size".

### 6.4. Compaction Level Is Not a Retention Tier

A block with `compaction.level=3` does not mean data "is kept for three months" or "is three days old". Level describes compaction lineage, whereas retention dictates deletion criteria.

A block may stay longer than expected under time retention because **a whole block is deleted only once all of its data has expired**. If part of a block lies inside the retention window, deleting the whole block would lose unexpired data; Prometheus keeps the block until eligible under policy.

### 6.5. Overlapping Blocks Are a Special Case

Under normal monotonically increasing writes, TSDB maintains non-overlapping block time ranges. However, out-of-order ingestion (if enabled), backfills, or external tools can create overlapping ranges.

**Overlapping compaction** / vertical merging follows distinct rules for merging data across overlapping intervals. Do not apply the assumption "all source blocks are strictly adjacent with no overlapping timestamps" to this compaction mode.

Observing `prometheus_tsdb_vertical_compactions_total` (if present in your version) rising does not automatically prove data corruption; it indicates compactions involved overlaps. Check logs, out-of-order policy, and metadata before concluding.

## 7. Lifecycle of a Background Compaction Run

In local TSDB, compaction is scheduled and run in the background by Prometheus. It is an internal storage layout task, not something operators trigger hourly.

### 7.1. Logical Stages

```mermaid
flowchart TD
    A["Scan/load block metadata"] --> B{"Eligible block group found?"}
    B -->|No| C["Leave unchanged; continue normal cycle"]
    B -->|Yes| D["Select source block set"]
    D --> E["Read index + chunks + tombstones"]
    E --> F["Merge series/chunks; write new block index/chunks"]
    F --> G{"Output write/verification succeeded?"}
    G -->|No| H["Log error, keep source data; alert"]
    G -->|Yes| I["Register new block in active set"]
    I --> J["Clean up source blocks when safe"]
    J --> K["Retention cleanup if eligible"]
```

This is a **conceptual** diagram, omitting low-level transaction/lock details. The key operational takeaway: **source blocks are not deleted until the output is safe**; the process requires temporary extra disk space.

### 7.2. Selecting Source Blocks (Planning)

The compactor inspects:
- `minTime`/`maxTime` of blocks.
- Duration, level, and provenance from metadata.
- Groups of blocks eligible to merge across valid spans.
- Prior compaction state and overlap cases.
- Eligible tombstones making a block rewrite worthwhile.
- Version-specific hints/flags such as out-of-order ingestion or long-term shipper integration.

Newer versions may also handle blocks from partial-view data, stale/selected series, or specialized feature flags; **do not infer grouping strictly from an older illustration** when running a modern Prometheus release.

### 7.3. Reading and Merging Data

To merge multiple sources, Prometheus reads indexes, postings, chunks, and tombstones to determine which series and values belong in the output block.

A series appearing across multiple blocks **remains the same series identity** if labelsets match. The compactor rebuilds chunks/indexes cleanly for the new span; queries then read from the unified block instead of multiple source blocks.

With overlaps/out-of-order data, sample merging conditions are more complex and follow implementation semantics. Never invent a simplistic "drop later sample" rule to describe all compaction.

### 7.4. Writing Output Block and Reloading

The compactor writes the new block's chunks/index/meta. During writes, **source blocks still remain**. Only once the output is registered into the active block set and properly verified are source blocks removed.

**Disk consequence:** If source blocks occupy 20 GiB and the compacted output takes 15 GiB, at some moment roughly **35 GiB** is needed to hold both sources and output—excluding WAL, Head, temp files, filesystem metadata, and other workloads. Do not assume disk won't fill simply because the final output is smaller.

This is an illustrative capacity sum, not a hard cap on peak disk usage; actual peak depends on file lifecycles and concurrent compactions.

### 7.5. Source Cleanup and Data Verification

After successful compaction, block count can drop. Logical sample counts remain queryable at the same timestamps (excluding tombstones, retention, and overlap resolution). Operators can check:

- `promtool tsdb list`: list blocks.
- `/api/v1/status/tsdb/blocks`: inspect loaded block metadata, if supported.
- Metrics `prometheus_tsdb_compactions_total` and `prometheus_tsdb_compactions_failed_total`.
- Baseline query on a stable series at fixed timestamps before and after.

**Never manually delete source directories** upon seeing an output block. TSDB manages transactions and lifecycles; manual deletion risks data loss or inconsistent state.

### 7.6. Background Work Can Contend for Resources

Compaction both reads many chunks/indexes and writes a new block, causing:
- Heavy disk I/O or latency spikes.
- CPU usage for merging/encoding.
- Page cache pressure.
- Temporary disk usage increases.
- Potential impact on query latency or ingestion in resource-constrained setups.

**Slow compaction does not automatically mean a broken compactor.** Compare input sample rate, cardinality, disk throughput, I/O errors, duration, and failures. On shared storage, I/O from neighbor workloads also affects speed.

## 8. Compaction and Tombstone Deletion

Deleting series via valid TSDB mechanisms does not immediately erase bytes from chunks. Prometheus can write **tombstones** recording time intervals excluded from queries.

### 8.1. Logical Delete First, Physical Cleanup Later

```text
Block B:
  chunks/ holds samples
  index maps labelsets → chunks
  tombstones records sample ranges to exclude

Queries:
  skip samples covered by tombstones

Eligible compaction:
  rewrites chunks/index, omitting deleted samples from new block
  removes source block when safe
```

Thus, if disk usage does not drop immediately after an authorized delete API call, **do not** assume the API failed. Check tombstones, compaction schedule, and retention cleanup.

### 8.2. Tombstones Do Not Wipe the Entire TSDB

Tombstones target specific series and time intervals; remaining samples stay intact. Blocks may be rewritten to purge tombstones per planner rules; exact thresholds depend on version and compaction conditions.

### 8.3. Avoid Arbitrary Deletion

Prometheus admin APIs for deleting series or cleaning tombstones are **destructive operations**, generally requiring `--web.enable-admin-api` and restricted access. This lesson **does not** instruct calling mutating endpoints in production.

For compliance or sensitive-data removal:
1. Require policy, ticket, and owner approval.
2. Confirm target series/time range using read-only queries first.
3. Back up/snapshot and understand replica/remote store limitations.
4. Execute following a version-specific runbook under change control.
5. Verify data presence/absence across both local Prometheus and remote systems.

**Never delete block directories or `tombstones` via file manager** to "free space"; that is unsupported and unsafe for TSDB integrity.

## 9. Compaction Differs from WAL Checkpointing and Retention Cleanup

Three related tasks with distinct goals:

| Task | Trigger / Input | Purpose | What it does NOT guarantee |
| --- | --- | --- | --- |
| Head compaction | Head data reaches block-closing age | Writes initial immutable block | Does not make the server HA |
| WAL checkpoint/truncation | WAL data safely covered by Head/block lifecycle | Shrinks replayable WAL while keeping recovery | Not a full historical backup |
| Block compaction | Multiple eligible blocks | Reorganizes data into longer blocks | Does not downsample or replace retention |
| Retention cleanup | Blocks past age/exceeding size policy | Removes old blocks | Not an instant hard quota for the whole disk |
| Tombstone cleanup | Data marked for deletion | Physically removes data on rewrite/cleanup | Does not guarantee immediate disk reclamation |

### 9.1. Independent Operation Example

Suppose Prometheus just finished a 2-hour block:
- Head compaction creates a new block.
- WAL may rotate/checkpoint and truncate safe portions.
- The background compactor might **not yet** merge the new block if no eligible group exists.
- Retention might **not yet** delete old blocks if they haven't expired.

Do not inspect a single indicator—such as block count or WAL size—and assume every maintenance task finished.

### 9.2. Why Does Disk Usage Rise and Fall Cyclically?

You may observe a cycle:
1. WAL and Head chunks grow during sample ingestion.
2. Head compaction writes a block, temporarily raising disk usage.
3. WAL checkpoint/truncation and Head cleanup free part of it.
4. Later, block compaction writes new output while sources still exist.
5. Retention cleanup removes eligible expired blocks.

The disk usage curve **need not drop smoothly every minute**. Distinguish normal sawtooth growth from sustained unbounded growth driven by cardinality, scrape volume, tombstone backlogs, or compaction failures.

## 10. Time/Size Retention and Its Relationship to Compaction

Retention is not compaction itself. However, retention settings influence the **maximum block span ceiling**, block deletion timing, and disk headroom needed for compaction.

### 10.1. Time Retention: Keeping by Age

Example configuration in **current Prometheus** `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s

storage:
  tsdb:
    retention:
      time: 15d
```

This is a **shortened snippet that can be merged** into an existing scrape/alerting config; do not overwrite an entire production file with it. Using `storage.tsdb.retention.time` on a supporting version, Prometheus removes blocks lying **completely** outside the retention window during cleanup cycles.

**Do not expect a sample turning exactly 15 days old to vanish at that exact second.** Data lives in blocks, and TSDB removes whole blocks when eligible. Storage docs note background cleanup can lag by up to roughly two hours; newer config docs also describe minute-level block reloads after retention changes. Behavior depends on version and conditions, not a per-sample deletion SLA.

### 10.2. Size Retention: Limiting Block Storage Budget

```yaml
storage:
  tsdb:
    retention:
      time: 15d
      size: 40GB
```

Under current schema, `size` accepts units like `B`, `KB`, `MB`, `GB`, `TB`; Prometheus interprets these units in **powers of 2** (e.g., 1KB = 1024 B, even though `KiB` is not written). Specify exact bytes clearly in capacity planning.

When **both time and size are configured**, whichever threshold is hit first dictates block removal. Setting 15 days **does not guarantee** retaining 15 days if the size quota forces earlier deletion of older blocks.

More importantly, `retention.size` **is not a hard disk quota protecting the whole data directory at all instants**:

- Temporary blocks during compaction can push usage above the limit.
- WAL, checkpoints, and `chunks_head` still require disk space.
- Only eligible **persistent blocks** are deleted to satisfy size retention.
- Filesystem overhead, logs, snapshots, OS, and co-located pods also consume space.

Never set `retention.size` equal to the full volume size expecting the compactor to keep the disk from filling up.

### 10.3. Legacy Documentation and Deprecated CLI Flags

Some deployments still start with:

```text
--storage.tsdb.retention.time=15d
--storage.tsdb.retention.size=40GB
```

However, **current Prometheus CLI documentation** marks both flags **[DEPRECATED]** and recommends `storage.tsdb.retention.time`/`storage.tsdb.retention.size` in YAML config.

What to do:
1. Check `prometheus --version`.
2. Read the exact docs/schema **for your running version**.
3. If your version supports `storage.tsdb.retention`, prefer the modern YAML method and test config.
4. If deploying via **Prometheus Operator**, use the corresponding Prometheus CRD fields; never hand-edit Operator-managed files/args only to have them reconciled away.
5. Never set conflicting YAML and CLI values without understanding **config precedence**.
6. If an older version lacks YAML support, do not copy new snippets that break startup.

**Regarding `--storage.tsdb.path`:** this remains an essential startup flag choosing the data directory in server mode. It is **not** equivalent to a retention policy.

### 10.4. Why Not Enable "More" Compaction to Keep Data Longer?

Compaction only reorganizes existing valid data. To retain data longer, you need:
- Increased time/size retention backed by real sizing.
- Adequate disk and query resources.
- Or a **long-term storage** architecture like Thanos/Mimir as required.

**Do not** abuse ultra-long block durations as a retention substitute. Overly large blocks reduce time-based deletion granularity and cause huge temporary disk spikes during compaction, especially with backfills.

### 10.5. Changing Retention Can Delete Real Data

Lowering `retention.time` or `retention.size` can cause older blocks to be deleted on the next cleanup cycle. It is a **data-retention policy change**, not just performance tuning.

Before reducing retention:
- Confirm SLO, legal, archival, and backup requirements.
- Check block ages, sizes, and how much data will be lost.
- Check whether remote storage independently retains data.
- Plan rollback knowing **deleted blocks cannot be restored simply by raising retention back up**.
- Deploy under change management.

## 11. Capacity Estimation: Why Must You Leave Headroom?

Prometheus documentation cites **roughly 1–2 bytes/sample** as an average rule of thumb for local data blocks; the basic formula is:

\[
\text{block bytes} \approx
\text{retention seconds}
\times \text{ingested samples/second}
\times \text{bytes/sample}
\]

This is an **approximation** excluding full WAL, Head chunks, workload-dependent index overhead, compaction temporary files, snapshots, filesystem overhead, and other tooling.

### 11.1. Example 1: Calculating Samples/Second

Suppose **50,000 active series**, each producing one float sample every **15 seconds**:

\[
R = \frac{50{,}000}{15}
  \approx 3{,}333.33\ \text{samples/s}
\]

With 30-day retention:

\[
T = 30 \times 24 \times 3600 = 2{,}592{,}000\ \text{s}
\]

Assuming a measured average of **1.5 bytes/sample** (illustrative only):

\[
D = 3{,}333.33 \times 2{,}592{,}000 \times 1.5
  \approx 12{,}960{,}000{,}000\ \text{bytes}
\]

That is roughly **12.96 decimal GB** or **12.07 GiB** of compressed sample storage under the simplified model.

**Never** provision a volume of just 12.07 GiB. You have not budgeted WAL/Head, compaction source+output coexistence, index, series churn, or ingestion spikes.

### 11.2. Example 2: Tripling Cardinality

If an instrumentation change attaches a user ID to every request path, raising active series from 50,000 to 150,000 at the same scrape interval:

\[
R' = \frac{150{,}000}{15} = 10{,}000\ \text{samples/s}
\]

At the same retention and bytes/sample assumption, block estimate:

\[
D' \approx 38.88\ \text{GB}
\]

Estimated block data triples, yet **resource usage does not merely triple**. Series churn can inflate index, Head, WAL, memory, GC, and compaction costs disproportionately.

**Prioritize eliminating unnecessary cardinality** over endlessly expanding disk or retention size. That is the sustainable fix when a dynamic label causes series explosion.

### 11.3. Example 3: Reserving Headroom for Compaction

Suppose Prometheus is allocated a **100 GiB** volume. Current Prometheus docs recommend capping size retention at **roughly 80–85% of allocated disk**, leaving **15–20%** free for compaction.

```text
Allocated volume:     100 GiB
Target block budget:   <= 80-85 GiB
Nominal free buffer:   >= 15-20 GiB
Additional risks:     WAL/Head peak, compaction temp, snapshots, OS logs
```

**80–85% is a guideline, not an absolute safety guarantee.** If WAL/Head peaks already take 18 GiB, a compaction needs 12 GiB temporary space, and logs take 2 GiB, a 15 GiB buffer is insufficient. Measure during peak traffic and choose a lower budget or larger volume.

### 11.4. Distinguishing Block Budget from Filesystem Budget

| Item | When can it grow? | Can `retention.size` cap it immediately? |
| --- | --- | --- |
| Completed blocks | Ingestion/Head compaction, block compaction | Only whole-block cleanup per policy |
| WAL + checkpoint | Appends, checkpoint/replay | Cannot be arbitrarily deleted to enforce a hard quota |
| `chunks_head` | Chunk closure / Head mmap | Cannot be treated as an old block to delete arbitrarily |
| Compaction output in progress | Writing new block | Coexists with source blocks |
| Snapshots/backups | Backups running inside data volume | Not managed by TSDB retention by default |
| OS/container logs | Workloads outside TSDB | Outside local TSDB retention |
| FS metadata/inodes | Many files/chunks/index entries | Must be accounted against the real filesystem |

### 11.5. Do Not Use Monotonically Decreasing Disk Usage as an SLO

TSDB disk usage naturally rises and falls with Head compaction, block merges, and retention. Alerting on "disk must not grow 1% in an hour" creates alert noise. Better monitoring tracks:
- Disk free/available space and exhaustion trends.
- `wal`, `chunks_head`, and block file usage over time.
- Compaction failures/latency.
- Scrape ingestion rate, active series, and churn.
- Verifying historical data remains queryable across the expected retention span.

## 12. Self-Metrics to Monitor for Compaction

Prometheus typically scrapes itself via `/metrics`. Names below come from current Prometheus source/monitoring mixins; **verify exact names, labels, and HELP/TYPE on your running version** before building recording or alerting rules.

### 12.1. Core Compaction Metrics

| Metric | Type | Interpretation |
| --- | --- | --- |
| `prometheus_tsdb_compactions_total` | Counter | Number of compactions executed |
| `prometheus_tsdb_compactions_triggered_total` | Counter | Number of compactions triggered/scheduled by TSDB logic |
| `prometheus_tsdb_compactions_failed_total` | Counter | Number of failed compactions |
| `prometheus_tsdb_compaction_duration_seconds` | Histogram | Duration distribution of compactions |
| `prometheus_tsdb_compaction_populating_block` | Gauge | Equals 1 while compactor is writing a block |
| `prometheus_tsdb_vertical_compactions_total` | Counter | Number of compactions handling overlapping blocks |
| `prometheus_tsdb_reloads_failures_total` | Counter | Number of failed block reloads from disk |
| `prometheus_tsdb_blocks_loaded` | Gauge | Number of completed blocks currently loaded |

Some metrics may carry `job`, `instance`, `partition`, or other labels depending on environment; never aggregate Prometheus HA replicas into one series when diagnosing individual servers.

### 12.2. Recent Compaction Count

```promql
increase(prometheus_tsdb_compactions_total[6h])

increase(prometheus_tsdb_compactions_triggered_total[6h])
```

An increasing counter means corresponding events occurred in the window. **Zero increase does not automatically prove the compactor is hung**: there may simply be too few blocks or no pending compaction work. Check `blocks_loaded`, uptime, ingestion, logs, and retention.

### 12.3. Alerting on Compaction Failures

```promql
increase(prometheus_tsdb_compactions_failed_total[3h]) > 0
```

This query detects **at least one failure** in the last three hours. In official Prometheus mixins, this matches the pattern of **PrometheusTSDBCompactionsFailing**; thresholds, windows, and `for` durations can be tuned to operational requirements.

**Do not guarantee every Prometheus-compatible backend exposes this metric.** Check `/metrics` first. Also distinguish a transient single failure that self-heals from sustained failures causing disk pressure.

### 12.4. Average Compaction Duration

From the histogram:

```promql
rate(prometheus_tsdb_compaction_duration_seconds_sum[6h])
/
rate(prometheus_tsdb_compaction_duration_seconds_count[6h])
```

The result is in **seconds per compaction** (average across events in the window), not HTTP request latency or elapsed seconds of a currently running compaction. When `_count` does not increase in the window, division produces empty/NaN; that means **no compactions occurred to average**, not duration = 0.

You can check histogram quantiles when enough samples exist:

```promql
histogram_quantile(
  0.95,
  sum by (le,job,instance) (
    rate(prometheus_tsdb_compaction_duration_seconds_bucket[24h])
  )
)
```

**p95 with very few compactions is noisy.** Measure actual compaction frequency and pick an appropriate window before putting it in production alerts; do not base decisions on one or two events.

### 12.5. Viewing Block-Writing State

```promql
prometheus_tsdb_compaction_populating_block
```

If 1, the compactor was writing a block at scrape time. If 0, it only tells you that phase wasn't active at that scrape timestamp—**not** that the compaction subsystem is permanently idle or has no work queued.

Do not take `populating_block=1` for a few minutes as proof of a hang. Check block write times, disk write throughput, source sizes, and logs.

### 12.6. Reload Errors and Block Count

```promql
prometheus_tsdb_blocks_loaded

increase(prometheus_tsdb_reloads_failures_total[1h])
```

- Sustained growth in `blocks_loaded` can result from high ingestion, compaction backlogs, retention policy, or backfilled blocks; no fixed threshold like "over 100 is an error" fits all systems.
- Rising `reloads_failures_total` warrants checking disk, permissions, block metadata, and logs. Failing to reload blocks risks missing historical query data.

### 12.7. Correlating with Ingestion and Head Metrics

```promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_samples_appended_total[5m])

process_resident_memory_bytes
```

`prometheus_tsdb_head_series` reports series tracked in the Head; it does not equal total series across the full retention span. `head_samples_appended_total` reveals Head ingestion throughput; in some versions it carries labels separating sample types, which must be handled properly.

**Rising Head series** alongside **rising compaction duration** can correlate with cardinality/churn, yet does not prove compaction is the sole cause of memory pressure. Analyze labels, scrape targets, and application changes.

### 12.8. Sample PromQL Dashboard

Build a minimal Prometheus self-monitoring dashboard:

| Panel | Query | Type |
| --- | --- | --- |
| Compactions 6h | `increase(prometheus_tsdb_compactions_total[6h])` | Stat/Instant |
| Failures 3h | `increase(prometheus_tsdb_compactions_failed_total[3h])` | Stat/Instant or Range |
| Loaded blocks | `prometheus_tsdb_blocks_loaded` | Time series/Range |
| Compaction duration p95 | `histogram_quantile(0.95,sum by(le)(rate(prometheus_tsdb_compaction_duration_seconds_bucket[24h])))` | Time series/Range, note low sample count |
| Head series | `prometheus_tsdb_head_series` | Time series/Range |
| Samples appended/s | `rate(prometheus_tsdb_head_samples_appended_total[5m])` | Time series/Range |
| Memory RSS | `process_resident_memory_bytes` | Time series/Range, bytes |
| Disk available | `node_filesystem_avail_bytes` | Time series/Range, exact mount/volume |

Do not aggregate across servers/replicas when identifying **which node failed compaction**. Preserve `instance`/`pod`/`cluster` labels accurately.

## 13. Inspecting Blocks via API and `promtool` — Prefer Read-Only Checks

You do not need to touch files inside `data` to check whether TSDB compacted. Prefer the HTTP API, self-metrics, logs, and TSDB tools **against a copy/snapshot**.

### 13.1. Checking Prometheus Version and Build Info

```bash
prometheus --version
promtool --version

curl -s 'http://127.0.0.1:9090/api/v1/status/buildinfo'
```

These commands are examples for environments with binaries/clients installed and server query access. Substitute your real endpoint URL and comply with TLS/auth requirements.

**Why check the version?** Block metadata APIs, retention flags, chunk encodings, and self-metric names evolve across releases. For instance, `/api/v1/status/tsdb/blocks` is documented as **new in v3.6.0 and experimental**.

### 13.2. API Listing Loaded Blocks

```bash
curl -s 'http://127.0.0.1:9090/api/v1/status/tsdb/blocks'
```

Example successful response (abbreviated illustration):

```json
{
  "status": "success",
  "data": {
    "blocks": [
      {
        "ulid": "01JZ8JKZY6XSK3PTDP9ZKRWT60",
        "minTime": 1750860620060,
        "maxTime": 1750867200000,
        "stats": {
          "numSamples": 13701,
          "numSeries": 716,
          "numChunks": 716
        },
        "compaction": {
          "level": 1,
          "sources": [
            "01JZ8JKZY6XSK3PTDP9ZKRWT60"
          ]
        },
        "version": 1
      }
    ]
  }
}
```

This structure follows **Prometheus HTTP API documentation**, not live output from the learner's environment.

Observations:
- `ulid` and `compaction.sources` reveal block lineage.
- `minTime` and `maxTime` are in **milliseconds**, not seconds.
- `maxTime - minTime` compares block durations.
- `compaction.level` and `stats` show merged blocks.
- Multiple blocks with close timestamps are normal; **overlaps** warrant inspecting out-of-order/backfill configs and block types.

**Limitation:** This endpoint is **experimental**; it can return HTTP 404 on older Prometheus releases or alternate implementations. Do not treat 404 as database corruption, and do not build critical monitoring tightly coupled to an unstable JSON schema.

### 13.3. TSDB Stats for Head and Cardinality

```bash
curl -G 'http://127.0.0.1:9090/api/v1/status/tsdb' \
  --data-urlencode 'limit=10'
```

This endpoint returns `headStats` and top metric names/label pairs by series count. Distinguish:
- `headStats.numSeries` describes the **Head** at snapshot time, not total retention.
- `seriesCountByMetricName` shows which metrics hold the most series.
- `labelValueCountByLabelName` identifies high-cardinality labels.
- `seriesCountByLabelValuePair` highlights dominant label-value pairs.

If slow compaction coincides with surging Head series, these stats aid **cardinality/churn** investigation, though always compare against historical baseline before assigning root cause.

### 13.4. `promtool tsdb list` on a Copy

Per current `promtool` CLI docs:

```bash
promtool tsdb list -r ./tsdb-snapshot
```

Lists block metadata, with `-r` formatting human-readable numbers. `./tsdb-snapshot` is an **illustrative path to a readable snapshot/copy**, not an existing directory created by this guide.

Avoid pointing heavy analysis workflows at a live data directory without verifying file locks, consistency, and concurrent access behavior. **Use a snapshot or consistent copy** when appropriate.

### 13.5. `promtool tsdb analyze` to Identify Cardinality/Churn

```bash
promtool tsdb analyze ./tsdb-snapshot
```

On compatible `promtool` versions, this inspects a block (defaulting to the latest block in the path) and reports label/value pairs generating many series, churn, or compaction efficiency. It complements self-metrics when storage pressure rises.

Check `promtool tsdb analyze --help` because flags and output vary across versions. Never take a "top 10 label pairs" result from one old block and assume it represents the entire current system.

### 13.6. Checking WAL Replay Status When Relevant

```bash
curl -s 'http://127.0.0.1:9090/api/v1/status/walreplay'
```

This endpoint shows WAL replay status/progress. It is especially helpful when Prometheus is unready after a restart and not yet queryable; avoid blaming compaction for slow startup if most time is spent replaying the WAL.

### 13.7. Do Not Mistake Metadata for a Per-Sample Trace

`minTime`/`maxTime`, `numSamples`, and `compaction.level` do not verify **every individual value** of a series inside a block. To confirm a metric survived compaction intact, run read-only PromQL over the **same labelset, same timestamp, and same range**, or dump on an authorized copy.

## 14. Safe Compaction Observation Lab Without Modifying TSDB

### 14.1. Goal

In a **staging Prometheus environment with existing block history**:
1. Inspect current block counts.
2. Compare blocks by time ranges and compaction levels.
3. Observe compaction and loaded-block self-metrics.
4. Compare query results before and after a natural compaction round.
5. Calculate safe disk headroom.

**The lab does not mandate waiting for a 2-hour cycle.** If staging already holds days of history, you can examine existing blocks and historical counters. Never trigger destructive actions or force compaction in production for an exercise.

### 14.2. Prerequisites

- Read access to the Prometheus API and TSDB self-monitoring dashboard.
- Knowledge of Prometheus version, `storage.tsdb.path`, and retention policy.
- A safe snapshot/copy if running `promtool tsdb list/analyze`.
- Read access to disk capacity metrics for the correct volume.
- Do not run the lab on a TSDB reporting severe I/O errors if operations risk adding load.
- Record UTC timestamps of observations for comparison.

### 14.3. Step 1 — Record Baseline

Run sequentially in the Prometheus expression browser:

```promql
prometheus_tsdb_blocks_loaded

prometheus_tsdb_head_series

prometheus_tsdb_compactions_total

prometheus_tsdb_compactions_failed_total

prometheus_tsdb_reloads_failures_total
```

Note `job`, `instance`, and `cluster`/`pod` labels if present. If Prometheus does not scrape itself, these metrics will be absent; that is an **incomplete lab setup**, not a broken compactor.

### 14.4. Step 2 — Read Block Metadata

Try:

```bash
curl -s 'http://127.0.0.1:9090/api/v1/status/tsdb/blocks'
```

If supported, record a table:

| ULID | Duration | Level | Samples | Sources |
| --- | --- | --- | ---: | --- |
| Block A | ~2h | 1 | e.g. 24M | 1 |
| Block B | ~2h | 1 | e.g. 23M | 1 |
| Block C | Longer | 2+ | e.g. 71M | Multiple |

This table is **purely illustrative**. Compute duration from the two millisecond timestamps, not the `ULID`. If the API is unavailable, use `promtool tsdb list` on a valid snapshot or rely on `blocks_loaded`/metrics.

### 14.5. Step 3 — Check for Recent Compactions

```promql
increase(prometheus_tsdb_compactions_total[6h])

increase(prometheus_tsdb_compactions_failed_total[6h])

rate(prometheus_tsdb_compaction_duration_seconds_count[6h])
```

**Interpreting correctly:**
- Compaction count 0: may simply mean no schedule triggered or too few blocks.
- Failure count > 0: inspect logs and disk I/O; it may have recovered afterward.
- Duration histogram count rising: compaction duration observations occurred in the window, not necessarily an error.

### 14.6. Step 4 — Before/After Query Check

Pick a stable metric/labelset in staging:

```promql
up{job="prometheus"}

process_cpu_seconds_total{job="prometheus"}

count_over_time(up{job="prometheus"}[1h])
```

Fix an **evaluation timestamp and labelset**. After a relevant block compacts naturally (if feasible in the lab), re-query at the **exact same timestamp** and compare sample values.

**Do not** compare "now" before compaction against "now" after compaction: those are two different timestamps. Also never conclude "data missing from Head" is data loss if querying outside retention.

### 14.7. Step 5 — Headroom Estimation

Example:
- Prometheus volume: 100 GiB.
- Planned `retention.size`: 80 GiB.
- Daily WAL+Head peak: 10 GiB.
- Other files/snapshots/logs: 4 GiB.
- Source block set being compacted: 6 GiB, temporary output: 5 GiB.

Rough formula:

```text
Potential extra during compaction: ~5 GiB output
Unmanaged by block retention:      ~10 GiB WAL+Head + 4 GiB others
Disk capacity headroom:            must cover all peaks and safety margin
```

With an 80 GiB block budget plus 10 GiB WAL+Head, 4 GiB others, and 5 GiB extra output, total reaches **99 GiB**, leaving only 1 GiB—**far too risky**. Lower the block budget or expand the volume based on measurements.

This exercise is not an exact quota calculation for every TSDB; it teaches that **retention.size ≠ total hard disk limit**.

### 14.8. Step 6 — Record PASS/NEEDS_REVIEW

| Check | PASS when |
| --- | --- |
| Block metadata | Block ULID/range/level inspected via supported source |
| Metrics | Compaction/Head self-metrics exist with verified labels |
| Failures | No unhandled failures during observation window |
| Baseline | Fixed timestamp/selector recorded for verification |
| Storage | Headroom calculated from measured peaks, not `retention.size` alone |
| Safety | No live block/WAL/tombstone files modified |
| Handover | Version, API limits, metric definitions, and observed state documented |

If the environment's Prometheus version lacks the blocks API, mark that item **NOT_APPLICABLE** rather than FAIL; if staging or monitoring access is unavailable, record **INSUFFICIENT_DATA** instead of falsely reporting PASS.

## 15. Backfills, Overlapping Blocks, and Long-Term Integrations

### 15.1. Backfill Creates Historical Blocks, Not Daily Compaction

Prometheus supports `promtool tsdb create-blocks-from openmetrics` for importing historical OpenMetrics data. This creates **new blocks** subsequently handled by the server's compactor.

**Never copy backfilled blocks into a running data directory without checking overlaps.** Storage docs warn that backfilling near the live Head/WAL (e.g., the most recent few hours) can cause overlaps; follow official offline/import workflows and understand retention consequences.

### 15.2. Overly Long Blocks Are Not Always Better

`promtool` provides options to produce longer blocks when backfilling large datasets, with trade-offs:

- Time-based retention must keep the **entire block** if any sample inside remains unexpired.
- Size-based retention must delete the **entire block** even if slightly over threshold.
- Querying/compacting giant blocks can consume heavy resources.
- Long-term stores like Thanos/Mimir may expect specific block durations.

Prometheus documentation advises against arbitrarily using long block durations in production. Validate backfills in staging and verify compatibility.

### 15.3. Local Prometheus vs. Thanos/Mimir Compactor

| System | Compactor role | What must NOT be assumed |
| --- | --- | --- |
| Prometheus local TSDB | Merges/rewrites blocks on a single local server | Does not provide object-store LTS or replication |
| Thanos compactor | Manages blocks in object storage; may downsample/enforce retention | Do not assume Thanos compaction behaves identically to local TSDB |
| Mimir/Cortex compactor | Manages block data in distributed/tenanted architectures | Do not copy local Prometheus flags to distributed components |
| Agent mode | Primarily WAL shipping remotely, not a full local query TSDB | Do not expect full local blocks/compaction like server mode |

When a Thanos sidecar uploads blocks, some Prometheus versions support **delayed first-level compaction** tied to shipper metadata confirmation. That is a specialized integration feature; never guess and enable it merely to compact faster.

### 15.4. Out-of-Order Ingestion and Overlapping Compaction

A server accepting non-monotonic timestamps (when policy/version permits) uses dedicated structures and block compaction. Consequences:

- Blocks with overlapping time windows can appear.
- The compactor may run vertical merges rather than purely concatenating adjacent blocks.
- Query/merge cost and duplicate-sample rules become more complex.
- Backfills/remote systems can produce edge cases unexpected by new operators.

Monitor `prometheus_tsdb_vertical_compactions_total`, rejection metrics/logs, and the active out-of-order policy—**never delete an overlapping block** manually.

### 15.5. When Should You Take a Snapshot Before Investigating?

Prometheus recommends snapshots for consistent backups. The admin snapshot endpoint works when `--web.enable-admin-api` is enabled and may accept `skip_head`:

- **Without skipping Head:** snapshot includes recent Head data via supported mechanisms.
- **Skipping Head:** preserves only finalized blocks, potentially omitting the newest samples.
- Snapshots can consume extra space on the same filesystem; ensure headroom and cleanup policy.
- A backup serving disaster recovery must be **copied off-volume** to a safe location.

Never expose the admin API publicly or trigger production snapshots without authorization, a runbook, and free disk space. Hot-copying files while TSDB writes risks inconsistency, especially across Head/WAL; use snapshots or officially recommended backup methods.

## 16. When Compaction Fails: Is Data Lost Immediately?

A single compaction failure does not immediately erase stored data. Normally, source blocks remain intact during a failed compaction, yet:
- Subsequent compactions may keep failing.
- Disk usage can climb because blocks/WAL/temporary files are not cleaned up.
- Query latency and startup/reload times can degrade.
- If the disk fills up or the filesystem errors, new ingestion can fail and lose data.

An isolated failure can be transient, but **sustained failures combined with disk pressure** signal operational risk requiring runbook intervention. Never promise "compaction failures are always harmless" or "compaction failures always corrupt blocks".

## 17. TSDB Compaction Incident Runbook

### 17.1. Runbook Goals

Upon receiving a disk pressure or compaction failure alert, answer in order:
1. **Is Prometheus still serving queries and ingesting?**
2. **Has data been lost, or is the block layout simply unoptimized?**
3. **Is there enough disk left to complete the next compaction?**
4. **Is the root cause TSDB, filesystem, cardinality, retention config, or a neighbor workload?**
5. **What safe urgent steps are needed before modifying data?**

Never start by deleting blocks or the WAL, as those risk data loss.

### 17.2. Symptom Matrix

| Symptom | Possibilities to distinguish | First things to check |
| --- | --- | --- |
| `compactions_failed_total` rising | Disk I/O error, permissions, corruption, low space, bug | Logs at failure timestamp, free space, version |
| `compactions_total` flat for hours | No eligible blocks or compactor stalled | Loaded blocks/time ranges, ingestion, logs |
| `blocks_loaded` rising steadily | High ingest/backfill, slow compaction, pending retention cleanup | Block API metadata, compaction duration |
| Disk jumps sharply in minutes | Source+output coexistence, WAL/Head peak, snapshots | Per-directory usage, compaction phase |
| Disk stays full after lowering `retention.size` | WAL/Head excluded from block deletion, block-level cleanup, temp files | WAL/`chunks_head` sizes, block ages, headroom |
| Historical queries slower | Many blocks, high cardinality, disk I/O contention | Query stats, loaded blocks, compaction metrics |
| Missing newest data in queries | Scrape/ingest/Head/WAL issue, not necessarily compaction | `up`, Head append rate, readiness, logs |
| Slow restarts | Large WAL replay, high Head series/cardinality, slow disk | `/api/v1/status/walreplay`, startup logs |
| Block overlap detected | Out-of-order, backfill, vertical merge | Source/time metadata, out-of-order config |
| `tombstones` exist yet disk didn't shrink | Logical delete awaiting rewrite/cleanup | Compaction schedule, block ages, API |
| Retention deletes earlier than expected | Size policy beat time policy | Time+size config, disk/cardinality trend |
| Retention keeps blocks older than limit | Whole-block expiration and cleanup lag | `minTime`/`maxTime`, cleanup timing |
| NFS-mounted volume shows errors | Filesystem unsupported for local TSDB | Filesystem type, vendor support, migration plan |
| Unable to downgrade after chunk encoding change | Newer version/storage compatibility | Encoding feature and rollback plan |

### 17.3. Step 1 — Triage Impact

Check:
- Prometheus `/-/ready` and `/metrics` as permitted.
- `up{job="prometheus"}` if self-scraping is configured.
- Scrape target failures/`up` for critical workloads.
- One "now" PromQL query and one historical query within retention.
- Disk availability, errors, pod restarts, and container OOMs.

**Do not** declare "Prometheus DOWN" solely from a compaction failure alert. However, if disk approaches 100% or Prometheus loses readiness, prioritize preventing ingestion/data loss.

### 17.4. Step 2 — Verify Version and Retention Policy

Check:
- Version and relevant release notes.
- `storage.tsdb.path` (exact volume/persistent disk).
- `storage.tsdb.retention.time`/`size` in supported YAML or matching legacy CLI flags.
- Storage setup: local server mode, container volume, Operator, Thanos sidecar, remote storage.
- Latest snapshot/backup availability and recovery objectives.

If retention was just lowered, cleanup may be about to remove old blocks; confirm that change was approved.

### 17.5. Step 3 — Read Self-Metrics and Block Metadata

```promql
prometheus_tsdb_blocks_loaded

increase(prometheus_tsdb_compactions_failed_total[3h])

increase(prometheus_tsdb_reloads_failures_total[3h])

rate(prometheus_tsdb_head_samples_appended_total[5m])

prometheus_tsdb_head_series
```

Then inspect `/api/v1/status/tsdb/blocks` if available. Check:
- Are there too many level-1 blocks?
- Are very old blocks lingering unremoved?
- Do metadata ranges show explainable overlaps?
- Did `numSeries`/`numSamples` per block jump after a deploy?
- Did failures coincide with I/O errors or disk full?

### 17.6. Step 4 — Check Ingestion/Cardinality Sources

Because compaction cost scales with data volume and index/chunk complexity, investigate:
- How much did active series grow?
- Which metrics hold the most series?
- Which labels appeared after recent deployments?
- Were targets/exporters added or `scrape_interval` shortened?
- Did remote write/federation/backfill introduce unusual ingress?

Use `/api/v1/status/tsdb` to inspect cardinality by metric and label. A sudden `user_id`/`session_id` or raw path label is an **instrumentation** problem that expanding disk alone cannot permanently solve.

### 17.7. Step 5 — Disk Full: Do's and Don'ts

**Do:**
- Check filesystem, free space, inode usage, and I/O errors.
- Identify whether disk consumption comes from TSDB blocks, WAL, Head, snapshots, or logs.
- Compare disk headroom against needed compaction output.
- Check whether the volume can be safely expanded under platform change management.
- Check if unnecessary snapshots/backups sit on the **same volume** and can be moved off per policy.
- Reduce abnormal cardinality/ingestion at the application source if safely deployable.

**Don't:**
- Manually delete an active ULID block, WAL segment, or `chunks_head`.
- Run multiple heavy analysis/compaction tools simultaneously on a nearly full disk.
- Expose admin delete/`clean_tombstones` openly as a "quick cleanup".
- Set `retention.size` equal to total disk capacity hoping Prometheus self-cleans.
- Assume changing retention frees blocks within seconds.

### 17.8. Step 6 — Compaction Fails Due to Disk/Permissions/Corruption

When logs indicate block write, `fsync`, rename, reload, or checksum errors:
1. Determine whether the fault lies in **disk/OS/filesystem/permissions** or block data.
2. Preserve info/backups/snapshots and halt destructive changes.
3. Verify mount permissions, file ownership, disk space, and I/O errors.
4. Record the Prometheus version and affected block ULID.
5. Follow vendor/official docs to consider restoring from backup.
6. Only with data-owner approval should you run destructive/recovery steps that may drop samples.

Prometheus docs note deleting corrupt files as a **last resort if no backup exists**, with corresponding data loss warnings. This lesson omits deletion commands to prevent accidental damage to live TSDBs.

### 17.9. Step 7 — Never Alert Solely on "Compaction Didn't Run"

Long stretches without compaction can be normal on low-volume servers or when no block groups qualify. An alert like:

```promql
increase(prometheus_tsdb_compactions_total[1h]) == 0
```

is **not** a reliable universal alert. It depends on cadence, runtime, retention, and ingestion. Prefer alerting on failures, disk pressure, reload errors, and backlogs relative to your actual baseline.

### 17.10. Step 8 — Record Pre/Post-Change Evidence

Template log:

```text
Incident timestamp UTC:
Prometheus version / mode:
Data directory / volume:
Retention time / size:
Disk total / free / inode state:
Loaded block count:
Block time ranges and compaction levels:
Compactions in last 3h / failures:
Reload failures:
Head series / samples appended per second:
WAL+chunks_head estimated peak:
Recent deploy / new labels / changed scrape interval:
Baseline PromQL query and fixed timestamp:
Backup/snapshot/recovery status:
Action authorized:
Post-action evidence:
Owner and follow-up:
```

Solid evidence distinguishes compaction issues from ingestion spikes or retention configuration mistakes, preventing harmful edits.

## 18. Practice Scenarios with Answers

### Scenario 1 — 360 Blocks in 30 Days

Suppose a 30-day retention consisted purely of two-hour blocks. Roughly how many blocks would exist?

**Answer:** `30 × 24 / 2 = 360`. Multi-level compaction reduces block counts. This is an idealized count excluding Head, backfill/historical blocks, retention, and actual planner rules.

### Scenario 2 — Does Compaction Sample One in Ten?

Three source blocks hold 10 million samples. After merging, block count drops from 3 to 1. A learner claims "only 1 million samples remain because compaction compressed 10:1."

**Answer:** False. Normal compaction **does not downsample** or drop nine out of ten samples. Bytes, chunks, indexes, and block count may shrink; logical sample totals are preserved barring tombstones or special handling.

### Scenario 3 — Will 15-Day Retention Always Produce 36-Hour Blocks?

Someone calculates 10% of 15 days = 36 hours and states the compactor "will always create 36-hour blocks."

**Answer:** 36 hours is the **documented ceiling**, not a fixed schedule or guaranteed duration. The planner picks eligible spans and can produce shorter blocks. Always inspect actual metadata.

### Scenario 4 — Disk Spikes During Compaction Even When Output Is Smaller

Three source blocks total 20 GiB, and output is 15 GiB. Why can disk temporarily need ~35 GiB when final storage needs only 15 GiB?

**Answer:** While writing the output, source blocks remain intact for safety. Temporary usage can reach **source + output**, plus WAL/Head/metadata. Space is freed only after the output is verified and sources are removed.

### Scenario 5 — Size Retention Set to 100% of Volume

Prometheus has a 100 GiB volume, and an admin sets `storage.tsdb.retention.size=100GB` thinking the limit protects the volume.

**Answer:** Unsafe. Size retention is not a hard quota covering WAL/Head/compaction temp, and it deletes only completed blocks. Official guidance suggests at most 80–85% of disk plus measuring actual Head/WAL/snapshot peaks; many systems require an even lower cap.

### Scenario 6 — Two Retention Policies

`retention.time=30d` and `retention.size=20GB`. Metrics were deleted after 12 days when the block size quota filled.

**Answer:** Expected per policy: **whichever of time or size triggers first** triggers old block deletion. Never guarantee 30 full days when a tight size cap is active.

### Scenario 7 — `prometheus_tsdb_compactions_total` Unchanged After an Hour

An on-call engineer concludes the compactor is broken.

**Answer:** Insufficient evidence. There may be no eligible block set yet, low workload, or a fresh TSDB startup. Check `blocks_loaded`, metadata ranges, ingestion, logs, failure counts, and version expectations.

### Scenario 8 — Failure Counter Increases

`increase(prometheus_tsdb_compactions_failed_total[3h])=2`.

**Answer:** Two compaction failures were recorded by the counter over three hours (subject to `increase` extrapolation); inspect logs at that timestamp, disk I/O/permissions/reloads—do not assume immediate data loss.

### Scenario 9 — `compaction_duration_seconds_count` Is Zero in One Hour

A dashboard computes average duration `rate(_sum)/rate(_count)` and displays `NaN`.

**Answer:** No compaction observations occurred in the window, making the denominator 0. That means "not enough events to compute an average duration", not an actual duration of 0 or a failed compactor.

### Scenario 10 — One Series Across Three Blocks

Each source block has `numSeries=1000` with identical labelsets. Can the compacted output have `numSeries=1000` instead of 3000?

**Answer:** Yes. Matching series identities across time merge cleanly. Output `numSeries` is not the naive sum of source block series counts.

### Scenario 11 — Tombstones and Disk Usage

After an approved series deletion, queries stop showing samples yet disk usage barely changes.

**Answer:** The system applied a **logical delete/tombstone** first, deferring physical rewrite/cleanup to eligible compaction. Never delete `tombstones` or block directories manually.

### Scenario 12 — WAL Larger Than Blocks

A WAL grows large while compacted blocks occupy relatively modest space.

**Answer:** The WAL stores uncompacted append records in a recovery format and typically uses far more bytes per sample than compressed blocks. Compare ingestion rate, Head lifecycle, checkpoints, replay, and WAL size peaks instead of assuming broken compression.

### Scenario 13 — Backup Copying Only ULID Directories

A learner copies completed blocks while skipping WAL/`chunks_head`, claiming the backup preserves every sample up to the copy timestamp.

**Answer:** Incorrect. Recent Head data not yet closed into blocks can be absent from the copy. Use supported snapshots/backups and account for `skip_head`; skipping WAL/Head implies accepting loss of uncompacted data, which must be reflected in RPO.

### Scenario 14 — Blocks API Returns 404

Prometheus 3.5 or a compatible backend returns 404 for `/api/v1/status/tsdb/blocks`.

**Answer:** The block metadata endpoint is documented as **new in v3.6.0, experimental**. A 404 may simply reflect an unsupported version/backend; use `promtool tsdb list` on a snapshot or self-metrics rather than assuming TSDB corruption.

### Scenario 15 — Block Compaction Level Greater Than 1

A block shows `compaction.level=3`. Does it retain data downsampled three times?

**Answer:** No. Level indicates compaction depth/history, not a downsampling factor or gzip level. Check `minTime/maxTime`, sources, chunk stats, and real queried data.

### Scenario 16 — Slow Queries During Compaction

While `prometheus_tsdb_compaction_populating_block=1`, query latency rises and disk write throughput spikes.

**Answer:** Compaction writes can cause I/O/CPU/page-cache contention, among other factors. Compare pre/post baselines, neighbor workloads, slow query logs, and disk performance; never disable compaction in production arbitrarily.

### Scenario 17 — Backfill Overlapping with Head

A team plans to import data from the most recent hour into a live ingesting TSDB using `promtool`.

**Answer:** Risk of overlapping with Head/WAL. Prometheus documentation warns against backfilling very recent intervals (e.g., the last three hours) under normal workflows; use staging/offline imports and verify block ranges.

### Scenario 18 — Cardinality Surge After Rollout

After adding a `user_id` label, `prometheus_tsdb_head_series` spikes, compaction writes heavily, and CPU rises.

**Answer:** Fix the cardinality/churn source in instrumentation first. Adding disk only delays pressure temporarily; it cannot stop continuously spawned series. Cross-check `/api/v1/status/tsdb` with the deployment.

### Scenario 19 — Measuring Retention by the Second

Retention is 15 days; a block has `minTime` 15 days 2 hours ago and `maxTime` 14 days 22 hours ago. Is it deleted immediately because `minTime` expired?

**Answer:** No. The block still holds unexpired data, so the whole block cannot be deleted merely because `minTime` passed the cutoff. Deletion requires the **entire block to expire** per policy and cleanup schedule.

### Scenario 20 — Should Thanos/Mimir Use Local Compactor Flags?

An operator copies `--storage.tsdb.retention.time` from local Prometheus to Thanos compactor.

**Answer:** Do not do that. Long-term systems use their own flags, structures, and retention models; consult documentation for that component and version. Local block compaction is not equivalent to Mimir/Thanos downsampling, object-store compaction, or retention.

### Scenario 21 — Does Better Compression Make the WAL Crash-Safe?

If a new chunk encoding is enabled, can the WAL be disabled because blocks compress more tightly?

**Answer:** No. Chunk encoding targets sample storage formats, whereas the WAL protects the write path before Head closes blocks. Better compression cannot replace the WAL; never disable or delete the WAL arbitrarily.

### Scenario 22 — When Can Compaction Be Certified Healthy?

A system has `compactions_failed_total=0`, yet disk sits at 98% full, has no backups, and shows rising cardinality.

**Answer:** It cannot be called healthy merely because failure count is 0. Consider disk headroom, ingestion, block age/loaded count, query/backup integrity, retention, failure/reload counters, and series growth. The assessment should be **NEEDS_ACTION** due to disk/data-loss risk.

## 19. Designing Alerting and Dashboards for TSDB Compaction

### 19.1. Alert on Error Events, Not Merely "Slow Compaction"

A reference rule:

```yaml
groups:
  - name: prometheus-tsdb-health
    interval: 30s
    rules:
      - alert: PrometheusTSDBCompactionFailures
        expr: |
          increase(
            prometheus_tsdb_compactions_failed_total[3h]
          ) > 0
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Prometheus TSDB compaction failed on {{ $labels.instance }}'
          description: >-
            Compaction failures occurred in the last 3 hours.
            Check disk availability, I/O errors,
            permissions, block reloads, and server logs.
          runbook_url: 'https://runbooks.example.org/prometheus/tsdb-compaction'
```

This is an **illustrative rule**. Real Prometheus mixins may use `[3h]`/`for:4h` or other tuning; each team must pick sensitivity to avoid paging on transient self-recovering hiccups. `$labels.instance` exists only if the self-metric query preserves it.

`increase` extrapolates Counters and can return non-integers. Annotations should not claim "exactly N files corrupted" from a failure counter alone.

### 19.2. Monitor Reload Failures Separately

```yaml
- alert: PrometheusTSDBReloadFailures
  expr: |
    increase(prometheus_tsdb_reloads_failures_total[3h]) > 0
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: 'Prometheus TSDB block reload error on {{ $labels.instance }}'
    description: 'Check block metadata, disk/permissions, and server logs.'
```

This is a **fragment of a `rules:` list**, not a full YAML file. Failing to reload blocks can break historical queries, so keep this distinct from a generic "compaction slow" alert.

### 19.3. Disk Space Alerts Must Target the Right Volume

PromQL example assuming Node Exporter exports metrics for the exact filesystem holding Prometheus data:

```promql
(
  node_filesystem_avail_bytes{
    instance="node-a:9100",
    mountpoint="/prometheus-data"
  }
  /
  node_filesystem_size_bytes{
    instance="node-a:9100",
    mountpoint="/prometheus-data"
  }
) < 0.15
```

This fires when available ratio drops below 15% on the **selected filesystem**. Do not blindly copy `instance="node-a:9100"` or `mountpoint="/prometheus-data"` if your real volume mounts elsewhere or runs on a Kubernetes PVC.

**Verify alongside:** filesystem size/available, WAL+Head peaks, non-TSDB disk users, and compaction temp space. A 15% alert is an **example threshold**, not a guarantee enough space remains for a large compaction.

### 19.4. Four-Perspective Dashboard

| Perspective | Example metric/query | Question |
| --- | --- | --- |
| Data flow | `rate(prometheus_tsdb_head_samples_appended_total[5m])` | Is ingestion running and surging unusually? |
| Block state | `prometheus_tsdb_blocks_loaded` | Is block count behaving normally vs. baseline? |
| Compaction quality | `increase(prometheus_tsdb_compactions_failed_total[3h])`, duration histogram | Are there failures or rising processing times? |
| Capacity / Host health | `node_filesystem_avail_bytes`, `process_resident_memory_bytes` | Are resources and disk headroom sufficient? |

Some servers omit certain metrics depending on version/mode. Never blindly wrap all panels in `or vector(0)`: **No data differs from a 0 sample** and may indicate broken self-scraping.

### 19.5. Validating Alerts

Before production:
- Run `promtool check rules` on the complete rules file.
- Verify selector labels target Prometheus self-scraping accurately, without hitting the wrong server.
- Test Counter increase, flat Counter, missing data, and server restart cases.
- Verify `for` duration and annotations match actual windows/minutes.
- Protect Alertmanager routing/inhibition and `runbook_url`.
- Monitor compaction failures alongside disk pressure—never substitute one for the other.

## 20. Compaction Operations Acceptance Checklist

- [ ] Understand local TSDB uses **Head, WAL, `chunks_head`, and completed blocks** for distinct tasks.
- [ ] Distinguish **chunk compression** from **block compaction**; never call compaction downsampling.
- [ ] Understand recent samples are queryable from Head before block creation.
- [ ] Understand initial ~2h blocks and that block closing is not a rigid cron schedule.
- [ ] Know ULID blocks contain `chunks`, `index`, `meta.json`, and `tombstones` when applicable.
- [ ] Know block `minTime/maxTime` are in milliseconds and `[min,max)` excludes the upper bound.
- [ ] Understand source block `numSeries` do not add linearly into output `numSeries`.
- [ ] Read `compaction.level` and `sources` as lineage metadata, not compression ratios.
- [ ] Understand the compactor merges blocks via **leveled compaction** and planner rules.
- [ ] Know block span cap is **10% of retention time or 31 days, whichever is smaller**, not a forced exact duration.
- [ ] Distinguish normal compaction from overlap/out-of-order/backfill cases.
- [ ] Know compaction writes output while source blocks remain, raising disk temporarily.
- [ ] Never manually delete ULID directories, `wal`, `chunks_head`, or tombstone files.
- [ ] Understand tombstones are logical deletes; physical cleanup happens later.
- [ ] Distinguish WAL checkpoint/truncation from block compaction and retention cleanup.
- [ ] Understand time retention deletes whole blocks when eligible, not per-sample at exact expiration seconds.
- [ ] Know time/size retention can apply together, and **whichever triggers first** deletes old blocks.
- [ ] Understand size retention is not a hard cap for WAL/Head/compaction/backups.
- [ ] Check Prometheus version and use matching YAML/CLI retention config; avoid deprecated flags out of habit.
- [ ] Budget disk for blocks, WAL/Head peak, compaction output, snapshots, logs, and filesystem overhead.
- [ ] Compare the 80–85% guideline against actual peaks; lower quota if headroom is tight.
- [ ] Monitor compaction total/triggered/failed/duration self-metrics and loaded blocks.
- [ ] Monitor Head series, samples appended/s, memory, and disk to catch cardinality spikes.
- [ ] Never declare the compactor broken merely because one hour saw zero compactions.
- [ ] Never treat a single failure counter bump as immediate data loss, yet follow a runbook.
- [ ] Know `/api/v1/status/tsdb/blocks` is **experimental, from v3.6**, and not guaranteed on all versions.
- [ ] Can inspect block metadata with `promtool tsdb list` on an appropriate snapshot/copy.
- [ ] Know how to use `promtool tsdb analyze` to find cardinality/churn on a block.
- [ ] Record Prometheus version, time range, and cluster/instance when comparing self-metrics.
- [ ] Have at least one **fixed-timestamp** PromQL baseline query to verify post-compaction data.
- [ ] Have a consistent backup strategy knowing raw block copies omit Head/WAL.
- [ ] Never assume local compaction provides HA, backups, or long-term storage.
- [ ] Never copy Thanos/Mimir flags/retention/downsampling onto local Prometheus.
- [ ] Restrict admin API permissions and guard delete/snapshot actions.
- [ ] Maintain procedures for disk full, I/O errors, corruption, and authorized recovery approval.
- [ ] Tested the scenario checklist in staging or marked unverified items **INSUFFICIENT_DATA**.
- [ ] Maintain dashboards, alerts, and runbooks for compaction failures, reload failures, disk headroom, and ingestion.
- [ ] Record clear operational verdicts: **PASS / NEEDS_ACTION / INSUFFICIENT_DATA**, never calling "no visible errors" PASS.

## 21. Official References

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB layout, Head/WAL, 2h blocks, compaction up to 10% retention/31d, WAL/Head disk overhead, size-retention budget, and snapshot/corruption guidance.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `storage.tsdb.retention.time`, `storage.tsdb.retention.size`, `stale_series_compaction_threshold`, and `chunk_encoding.floats` in supporting versions.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--storage.tsdb.path`, deprecated retention flags in current releases, admin API, and server options.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/status/tsdb`, `/api/v1/status/tsdb/blocks`, `/api/v1/status/walreplay`, and admin snapshots; notes experimental blocks endpoint from v3.6.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool tsdb list`, `tsdb analyze`, OpenMetrics backfill, and inspection tools.
- [Prometheus — TSDB format specification](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/README.md): TSDB file structure, chunks, index, meta, and tombstones; verify matching commit/version.
- [Prometheus — TSDB compactor source](https://github.com/prometheus/prometheus/blob/main/tsdb/compact.go): compaction levels, overlap behavior, and `prometheus_tsdb_compactions_total`/`duration_seconds` names.
- [Prometheus — TSDB DB source](https://github.com/prometheus/prometheus/blob/main/tsdb/db.go): `prometheus_tsdb_compactions_failed_total`, `blocks_loaded`, `reloads_failures_total`, and block management metrics.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): experimental features affecting Head/compaction such as delayed compaction.
- [Prometheus — Migration guide](https://prometheus.io/docs/prometheus/latest/migration/): TSDB format differences and downgrade compatibility across versions.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): principles for series design and avoiding unnecessary cardinality.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): label cardinality, units, and metric structure.
- [Prometheus Operator — TSDB compaction runbook](https://runbooks.prometheus-operator.dev/runbooks/prometheus/prometheustsdbcompactionsfailing/): example steps for checking failing compactions in Operator environments.
- [Prometheus Operator — TSDB reload runbook](https://runbooks.prometheus-operator.dev/runbooks/prometheus/prometheustsdbreloadsfailing/): meaning of reload failures and remediation steps.
- [Thanos — Compactor](https://thanos.io/tip/components/compact.md/): contrast with long-term storage compactors; do not confuse with Prometheus local TSDB.
