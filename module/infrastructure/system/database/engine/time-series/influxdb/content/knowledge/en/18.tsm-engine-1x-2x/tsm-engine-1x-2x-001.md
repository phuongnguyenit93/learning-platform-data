# Data Path Through WAL, Cache, and TSM Files

> **Chapter:** TSM Engine (1.x/2.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — understand how time-series data is organized and queried for metrics, sensors, and events; distinguish tags, fields, timestamps, and InfluxDB generations; practice ingestion, retention, and operational optimization.

## 1. The Big Picture: Fast Writes, Efficient Reads

InfluxDB OSS 1.x and 2.x use a storage engine based on the **Time-Structured Merge Tree (TSM)**. This architecture shares characteristics with the LSM family: new data is written to a write-optimized area first, then gradually converted into read-optimized files for querying.

The three most critical components on the write path:

1. **WAL (Write-Ahead Log):** a log written sequentially to disk so data can be recovered after a process or server crash.
2. **Cache:** an in-memory copy of recent data, allowing newly written points to be queried before they reside in TSM.
3. **TSM files:** data files sorted by series and time, compressed and optimized for reads.

Afterward, **compaction** merges and reorganizes small TSM files into files better suited for querying. Only once data has been durably written to TSM can the corresponding WAL segments be safely released.

```mermaid
flowchart TD
    A["Write API / Line Protocol"] --> B["Parse and determine shard"]
    B --> C["WAL: append log to disk"]
    C --> D["Cache: hold recent points in RAM"]
    D --> E["Snapshot / flush"]
    E --> F["New TSM file"]
    F --> G["Compaction"]
    G --> H["Optimized TSM files"]
    D --> I["Query can read recent data"]
    H --> J["Query reads durable data"]
    I --> K["Merge Cache + TSM results"]
    J --> K
```

Goals of the design:

- WAL protects newly written data.
- Cache avoids waiting for compaction before data can be read.
- TSM stores compressed data sorted by time for efficient querying.
- Compaction controls file count and improves block scanning.

The scope of this article is InfluxDB OSS 1.x and 2.x using the TSM engine. InfluxDB 3 has a different storage architecture; do not apply this WAL/cache/TSM diagram to InfluxDB 3. <sup>[1], [2]</sup>

## 2. From Point to Shard

When a client sends Line Protocol through the HTTP write API, InfluxDB parses the measurement, tag set, field set, and timestamp. The point is routed to the shard whose time range covers that timestamp.

### 2.1. Series Key and Shard

In the TSM model, data is organized by series and field. A series is identified by the measurement together with the tag set; the field key distinguishes each value within the series. The timestamp determines the point's position in time.

Example:

```text
environment,site=hn,device=sensor-01 temperature_c=31.2,humidity_pct=72.0 1765101600000000000
```

The point above has:

- Measurement: `environment`.
- Tags: `site=hn`, `device=sensor-01`.
- Fields: `temperature_c`, `humidity_pct`.
- Timestamp: the epoch nanoseconds value at the end of the line.

A shard holds data for a time interval within a bucket/retention policy. Therefore, the same series can appear across multiple different shards if timestamps span multiple shard groups.

### 2.2. Conceptual Differences Between 1.x and 2.x

| InfluxDB OSS 1.x | InfluxDB OSS 2.x |
| --- | --- |
| Database contains measurements | Organization contains buckets |
| Retention policy defines data retention duration | Bucket has an attached retention duration |
| Shard group belongs to database/retention policy | Shard group belongs to bucket |
| Write API typically uses `/write` | Primary Write API is `/api/v2/write`; a 1.x compatibility endpoint can be enabled |

The concepts of shard, WAL, cache, and TSM still reside at the storage engine layer. The difference between database/retention policy and organization/bucket belongs to the data management/API model and does not mean 2.x replaces TSM with a different engine. <sup>[2], [3]</sup>

## 3. WAL: Logging First for Recovery

The WAL is a sequentially written area optimized for writes. Rather than immediately sorting every point into TSM files, the engine appends writes to a WAL segment.

### 3.1. Write Sequence

Conceptually, the write flow of the TSM engine is:

1. Receive a batch of points from the write API.
2. Determine the shard and serialize the data.
3. Append the data to the active WAL segment.
4. Sync WAL data to storage according to the version/configuration's fsync mechanism.
5. Update the in-memory cache.
6. Return a write success response once the engine's durability conditions are satisfied.

The WAL is the basis for crash recovery. If the process stops before the cache is snapshotted into TSM, the engine can replay the WAL to rebuild the unflushed portion of the cache.

### 3.2. WAL Segments

The WAL is divided into segments. When the current segment reaches its limit or is closed by engine mechanics, subsequent writes move to a new segment. Segments help manage the log lifecycle and allow portions already safely snapshotted to be released.

In the InfluxDB OSS 1.x storage engine documentation, a WAL segment is closed when it reaches 10 MB. This is an implementation detail documented for 1.x and should not be assumed as the same number for every 2.x build or every configuration. In operations, prioritize the actual configuration and behavior of the exact version in use.

The WAL is not an optimal query format. It is a write-optimized log; recent data is queried through the cache, while flushed data is read from TSM.

### 3.3. Durability and fsync

`fsync()` requests the operating system to flush pending writes to storage according to filesystem/device semantics. Syncing has I/O cost; InfluxDB has an option to delay fsync to batch multiple writes into a single sync.

In InfluxDB 1.x, the `wal-fsync-delay` setting controls the delay before fsyncing the WAL. In InfluxDB 2.x, the corresponding option belongs to `storage-wal-fsync-delay`. Actual values and behavior should be checked against the running version.

Increasing the fsync batching window can improve throughput on some storage devices, but it changes the window of data that can be lost if the host crashes before syncing. Do not change configuration based solely on a short benchmark; you must balance throughput, latency, and durability requirements. <sup>[4], [5]</sup>

## 4. Cache: Recent Data in Memory

The cache is an in-memory copy of points currently in the WAL that have not yet finished flushing to TSM. The cache is organized by keys corresponding to measurement, tag set, and field; each field keeps values in chronological order.

### 4.1. Why Is a Cache Needed?

If every write had to create or modify sorted TSM files, write costs would be high. The cache absorbs new writes in RAM; queries can read both the cache and TSM to see both recent and older data.

The cache stores uncompressed data in a form convenient for updates and recent queries. TSM files are the durable, compressed, scan-optimized storage layer.

### 4.2. The Cache Is Not the Only Storage Location

The cache resides in RAM and can be reconstructed by replaying the WAL when the engine starts. If a cache snapshot has not completed, the WAL retains the information needed for recovery.

Do not assume "visible in a query" means "already in TSM." A new point may be served from the cache and not yet flushed into a TSM file.

### 4.3. Cache Snapshot Thresholds

Snapshot thresholds help bound RAM and WAL usage:

- **Snapshot memory threshold:** when the cache exceeds the configured threshold, the engine can snapshot the cache and write it to TSM.
- **Maximum cache size:** upper bound; if the cache hits the limit and cannot flush fast enough, new writes may be rejected to apply backpressure.
- **Cold duration:** if a shard receives no writes/deletes for a configured duration, the cache can be snapshotted even if it has not reached the memory threshold.

Configuration names differ across generations:

| InfluxDB 1.x | InfluxDB 2.x |
| --- | --- |
| `cache-snapshot-memory-size` | `storage-cache-snapshot-memory-size` |
| `cache-max-memory-size` | `storage-cache-max-memory-size` |
| `cache-snapshot-write-cold-duration` | `storage-cache-snapshot-write-cold-duration` |

These are configuration options; default values, units, and how they are passed via config file/CLI/environment must be checked against the documentation for the exact version. Do not copy a 1.x configuration verbatim to 2.x. <sup>[4], [6]</sup>

## 5. Snapshotting and Flushing Cache to TSM

Snapshotting is the process of taking a stable portion of the cache and writing it to a TSM file. The engine needs to snapshot when the cache exceeds the threshold, when a shard has been cold long enough, or under other storage management conditions.

### 5.1. Flush Steps

1. Select the portion of cache data to snapshot.
2. Create a consistent snapshot so queries can still read while writing the file.
3. Sort the data by series key and timestamp.
4. Compress timestamps and values into blocks.
5. Write the new TSM file to the data directory.
6. Sync the file according to storage requirements and register the file in FileStore.
7. Once the TSM file is safely installed, release the corresponding cache/WAL segments.

If the snapshot fails, the WAL must still be retained so data can be recovered. Never delete the WAL just because creating a TSM file has started; only release it after the new file is finalized and recognized by the storage engine.

### 5.2. Snapshot Does Not Mean Full Compaction

Snapshots usually create initial TSM files from cache data. The new files may still be small and not yet optimally organized for long-term queries. Background compaction will later combine them into larger files, reduce file count, and improve data layout.

These are two related but distinct steps:

- Snapshot/flush: moves data from cache/WAL into durable TSM.
- Level/full compaction: merges and optimizes existing TSM files.

## 6. TSM File: Sorted and Compressed Storage Format

TSM stands for **Time-Structured Merge Tree**. A TSM file stores data by series key and field, with values organized by time. It is a read-optimized format, not a place where the engine randomly updates individual cells like an SQL table.

### 6.1. Blocks and Index

Conceptually, a TSM file contains:

- **Data blocks:** timestamp and value blocks for a series/field over a time range.
- **Index:** maps keys and time ranges to block locations in the file.
- **Metadata/checksum:** information needed to read and verify file contents.

A block groups timestamps and values of the same key, then compresses them. Timestamps can usually be compressed effectively via delta encoding because they typically increase steadily; values use encoders suited to the data type and series shape.

When a query needs a specific series and time range, the engine does not need to read the entire file. The index helps locate the relevant blocks, and the reader then reads and decompresses only the necessary blocks.

### 6.1.1. TSM File Layout

The InfluxDB 1.x TSM format documentation describes four main regions:

1. **Header:** magic number and version to identify the file format.
2. **Blocks:** data blocks; each block has a CRC32 checksum and payload.
3. **Index:** entries sorted by key then by time, containing data type, block count, min/max time, offset, and size.
4. **Footer:** offset pointing to the start of the index.

The index allows the engine to determine whether a file contains the requested key/time range, at what offset the block resides, and how many bytes to read. The reader can locate the index entry using binary search, then sequentially read the relevant blocks. Byte-level details are internal specifications of TSM 1.x; do not modify files manually or write format-editing tools without using the exact implementation/version. <sup>[1]</sup>

### 6.1.2. Compressing Timestamps and Values

Timestamps and values are compressed separately to select appropriate encoders:

- Timestamps can use delta encoding, scaling, run-length, or Simple8b depending on the time sequence structure.
- Floats can use XOR encoding between consecutive values.
- Integers can use ZigZag and Simple8b or run-length when appropriate.
- Booleans can be bit-packed.
- Strings are compressed per block.

The benefit is not only reduced disk usage. Smaller blocks also reduce the amount of data read from storage when a query only needs a subset of series/time ranges. Specific encoders are implementation details and may change across formats/versions; applications should only interact through the InfluxDB API. <sup>[1]</sup>

### 6.2. Why Is TSM Suitable for Time-Series Data?

- Data is typically written in chronological order and is monotonically increasing.
- A field within a series can be stored as sequences of values over timestamps.
- Type-specific compression reduces storage space and I/O.
- The index enables key/time range lookup and skipping irrelevant blocks.
- Immutable files help readers avoid handling random in-place updates within the same file.

### 6.3. A TSM File Is Not One File per Point

A TSM file contains many blocks and many keys/time ranges. Creating one file per point would incur massive metadata and open-file overhead. Snapshots group cache data into files; compaction continues merging small files.

## 7. Compaction: Reorganizing TSM for Efficient Reads

Compaction is a background task that moves data from small or suboptimally laid-out files into larger, better-compressed, and better-sorted TSM files. The compactor and compaction planner coordinate to select files, perform merges, and install the results.

### 7.1. Level Compaction

In the 1.x TSM engine, compaction is often described through levels:

1. **Snapshot files / level 1:** newly created files from cache snapshots.
2. **Level 2:** merges smaller files into larger files.
3. **Level 3:** continues merging and reducing file count.
4. **Level 4:** full compaction level, producing larger and more read-optimized files.

Levels are an internal model to understand compaction progress, not operations users must run manually after every write. Compaction schedules and conditions are managed by the engine; details may vary between versions.

### 7.2. What Does Compaction Do?

- Combines blocks belonging to the same series/field.
- Reduces the number of files and index entries to manage.
- Recompresses data using appropriate encoders.
- Processes tombstones and removes deleted data when eligible.
- Optimizes data scanning by key/time range.

### 7.2.1. Index Optimization and Full Compaction

Beyond snapshots and level compaction, InfluxDB 1.x documentation also describes:

- **Index optimization compaction:** when many level-4 TSM files accumulate large/duplicate indexes, the engine can reorganize series to reduce overlap between files and shrink the index to search.
- **Full compaction:** can run when a shard has been cold for a long time or after deletes; creates a more optimized set of TSM files and processes tombstones/deleted data.

These are internal operations orchestrated by the compaction planner. Operators should observe backlog and resources rather than trying to manually run or delete files. Scheduling details and trigger conditions may differ by version. <sup>[1]</sup>

### 7.3. Why Can Compaction Cause Resource Pressure?

Compaction reads old TSM files and writes new files. Meanwhile, storage may have to serve writes, queries, and compaction concurrently. If disk I/O or CPU is insufficient:

- Compaction backlog grows.
- Many small TSM files persist longer.
- Queries must check/read more files.
- Disk usage temporarily increases because old and new files coexist until safely replaced.

Do not manually delete TSM files managed by the engine to free disk space. FileStore is responsible for installing new files and removing old files once no readers reference them. <sup>[1], [7]</sup>

## 8. The Read Path: Index, Cache, and TSM Participating Together

New un-snapshotted data must still appear in queries; older compacted data must also be read. Therefore, the storage engine combines results from the cache and relevant TSM files.

### 8.1. Overview of the Read Flow

1. The query identifies the database/bucket, measurement, tag/field predicates, and time range.
2. The engine selects shards whose time intervals overlap the query.
3. The index finds series keys matching the measurement and tag predicates.
4. FileStore identifies TSM files with relevant keys and time ranges.
5. The TSM reader looks up blocks in the file index, reads, and decompresses the needed blocks.
6. The engine reads newer data from the cache.
7. Iterators merge cache and TSM data by key/time; newer values take precedence when the same point/field exists.
8. Results are returned to the query layer.

```mermaid
flowchart TD
    A["Query: measurement + tags + time range"] --> B["Select shards"]
    B --> C["Index: find series keys"]
    C --> D["FileStore / TSM indexes"]
    C --> E["Cache lookup"]
    D --> F["Read and decompress TSM blocks"]
    E --> G["Read recent data in RAM"]
    F --> H["Merge by key and timestamp"]
    G --> H
    H --> I["Query result"]
```

### 8.2. Why Must Queries Read the Cache Too?

Suppose a point was just successfully written but has not reached the snapshot threshold. If a query only read TSM, that point would not appear until the next flush. The cache ensures recent data can be read during that waiting period.

Queries operate on a snapshot/copy of the cache at processing time so subsequent writes do not alter results mid-query. This gives a single query a more consistent view while ingestion continues.

### 8.3. Index and TSI

The index helps the engine locate measurements, tag values, and series keys without scanning every point. InfluxDB 1.x/2.x can use an in-memory index or Time Series Index (TSI), depending on configuration and deployment.

TSI stores the series index on disk and is designed to support higher cardinality than keeping the entire index in RAM. TSI does not replace TSM: TSI helps find series keys; TSM stores data blocks by series/field/time.

Distinction:

| Component | Role |
| --- | --- |
| In-memory index / TSI | Locate measurements, tags, and series keys |
| WAL | Log writes/deletes for recovery |
| Cache | Serve recent unflushed data |
| TSM | Store compressed, time-sorted data blocks |
| FileStore | Manage the active set of TSM files |

## 9. Updates, Deletes, and Tombstones

### 9.1. Writing a Newer Point to the Same Series/Timestamp

Updates do not randomly overwrite bytes in old TSM files. The new write goes through the WAL and cache like a normal write. When a query merges the cache with TSM, the newer value takes precedence for fields with matching key/timestamp.

If the new write adds another field to the same point, the engine can merge the field set according to InfluxDB semantics. Distinguish a point (measurement + tag set + timestamp) from each individual field within that point.

### 9.2. Deletes and Tombstones

Data deletion also needs to be recorded durably:

1. A delete request creates a delete entry in the WAL.
2. The cache removes matching series/time range values.
3. FileStore writes a tombstone for TSM files containing the deleted data.
4. Queries skip tombstoned blocks or keys.
5. Later compaction rewrites TSM files without the deleted data and removes tombstones when appropriate.

A tombstone is a marker indicating data is no longer valid in a TSM file. Because TSM files are immutable, a delete does not necessarily reclaim all data bytes from disk immediately. Space is only physically reclaimed after appropriate compaction.

### 9.3. Why Can Queries After a Delete Still Consume I/O?

Before compaction removes deleted data, the engine may still have to read metadata/tombstones to know which blocks to skip. Many scattered deletes or accumulated tombstones can increase read and compaction overhead.

Do not directly edit or delete tombstone or TSM files. Use supported APIs/commands and let the engine manage file lifecycles. <sup>[1], [2]</sup>

## 10. Recovery After Restart

The WAL is a critical component for recovering recent un-snapshotted data:

1. The engine opens the shard and identifies remaining WAL segments.
2. Reads back valid WAL entries.
3. Replays writes/deletes into the cache and related index state.
4. Data in the cache becomes available for queries again.
5. Snapshot/compaction continues moving data to TSM on the engine's schedule.

If data was safely written to TSM and the corresponding WAL was released, the engine reads data from TSM at startup. If a cache snapshot was interrupted before an abrupt shutdown, the remaining WAL rebuilds the unflushed portion.

### 10.1. Replay Can Take Time

Restarting after a large WAL backlog can take time because the engine must read and apply the log entries. During replay, the shard may not yet be ready to serve full writes/queries as in steady state.

Do not delete the WAL to "speed up" startup. Doing so can discard un-snapshotted data. Monitor logs, disk health, and replay duration; if replay frequently takes too long, investigate why cache/compaction is not keeping up with writes.

## 11. Operating WAL, Cache, and Compaction

Do not monitor only CPU or total disk space. To understand whether the storage engine is keeping up with ingestion, inspect write rate, cache, WAL, snapshot, and compaction simultaneously.

### 11.1. Signs of Continuously Growing Cache

If the ingestion rate exceeds the snapshot/flush rate over a prolonged period:

- Cache keeps growing.
- More WAL segments accumulate.
- Snapshots may run continuously without catching up.
- Upon hitting cache maximum, the engine may reject writes to avoid exhausting RAM.

Investigation:

1. Check batch size and send rate from clients/Telegraf.
2. Check latency and throughput of the disk hosting WAL/TSM.
3. Check whether snapshot/compaction is CPU- or I/O-throttled.
4. Check cardinality and cache size per shard.
5. Only adjust cache thresholds after confirming sufficient RAM remains and the disk can flush faster.

Increasing the cache limit does not make storage write faster; it only allows holding more data in RAM before backpressure occurs. If the flush rate remains lower than the write rate long-term, increasing cache only delays the problem and increases memory pressure risk.

### 11.2. Signs of Compaction Backlog

- Many small TSM files in hot shards.
- Continuous snapshots while level compaction cannot keep up.
- Increased disk I/O and fluctuating query latency.
- Disk usage rising because new files are written before old files can be removed.

Check disk throughput, contention among queries/writes/compaction, and configured compaction limits. Do not disable compaction to "speed up writes" without understanding the consequences: small files and duplicate indexes can steadily drive up read costs.

### 11.3. fsync Delay and Write Batching

Batching multiple points into a single request reduces HTTP overhead and per-point WAL sync cost. `wal-fsync-delay` (1.x) and `storage-wal-fsync-delay` (2.x) control the fsync coalescing window by version.

When tuning:

- Measure p50/p95/p99 write latency and throughput before/after.
- Determine the acceptable data loss window on power loss or kernel crash.
- Do not use a large fsync delay solely to improve benchmark throughput.
- Ensure the WAL resides on storage with appropriate durability and latency.

### 11.4. Cardinality and Index Pressure

TSM stores data blocks; the index maintains the series lookup structure. If tag sets generate too many unique series, index memory and series lookup work can surge. TSI helps manage higher index cardinality by storing the index on disk, but it does not make high cardinality free.

Keep tag values stable and bound the number of unique values. Do not put request IDs, random UUIDs, or timestamps into tags if they create a new series for each event.

## 12. Storage Path and Configuration Differences Between 1.x/2.x

### 12.1. InfluxDB OSS 1.x

InfluxDB 1.x typically configures separately:

- `[data].dir`: TSM data directory.
- `[data].wal-dir`: WAL directory.
- `[data].wal-fsync-delay`: fsync delay duration.
- `[data].cache-snapshot-memory-size`, `cache-max-memory-size`, and `cache-snapshot-write-cold-duration`: control cache snapshots.

Database and retention policy determine which shard group holds a point. Each shard has its own storage state, so inspecting disk usage and compaction per shard helps isolate hot or anomalous shards.

### 12.2. InfluxDB OSS 2.x

InfluxDB 2.x organizes data by organization and bucket. On disk, the engine path contains TSM data and WAL regions; directory layout includes bucket ID and shard ID. Exact paths depend on OS, package, container, and engine path configuration.

Storage options carry the `storage-` prefix, for example:

- `storage-cache-snapshot-memory-size`
- `storage-cache-max-memory-size`
- `storage-cache-snapshot-write-cold-duration`
- `storage-wal-fsync-delay`
- `storage-max-concurrent-compactions`
- `storage-compact-throughput`

Configuration can be applied via `influxd` flags, environment variables, or a config file. When multiple methods set the same value, InfluxDB 2.x applies precedence: flags, environment variables, config file. Check runtime configuration to know the active values rather than only reading the config file. <sup>[5]</sup>

### 12.3. Do Not Use 1.x Paths for 2.x

1.x typically has separate data and WAL directories configured via `[data].dir` / `[data].wal-dir`. 2.x uses an engine path and bucket/shard layout under `engine/data` and `engine/wal`. Do not move or rename directories while the process is running; when storage needs to be migrated, use backup/restore procedures or version-specific migration guides.

## 13. Common Troubleshooting Matrix

| Symptom | Area to Check First | Possible Meaning |
| --- | --- | --- |
| Writes accepted but recent queries are slow | Cache and index | Large cache, expensive series lookup, or query reading too many series |
| WAL grows while cache does not shrink | Snapshot/flush | Snapshot cannot keep up or is blocked by disk/CPU |
| Cache hits maximum, writes rejected | Cache threshold and compactor | Ingest faster than persistence rate over an extended time |
| Restart takes a long time before ready | WAL replay | Many WAL entries must be replayed to rebuild the cache |
| Many small TSM files, high query I/O | Level compaction | Compaction backlog or continuously hot shard |
| Disk usage does not drop immediately after delete | Tombstones and compaction | Delete logically marked but physical data not yet compacted away |
| Single-tag query is slow at high cardinality | In-memory index/TSI | Many series keys to manage or filter |

Do not draw conclusions from a single metric alone. For example, WAL growth may accompany a normal ingest burst; it is only concerning when cache/compaction cannot keep up, disk is nearly full, or writes experience backpressure.

## 14. Self-Check Exercises with Answers

**Question 1.** What is the primary role of the WAL?  
**Answer:** Durably logging writes/deletes so data can be recovered after a restart or crash before the cache is flushed into TSM.

**Question 2.** Why does the cache need to exist if the WAL already exists?  
**Answer:** The WAL is a write-optimized format for recovery; the cache is an in-RAM structure so queries can quickly access recent data and merge it with TSM.

**Question 3.** Can a point just written but not yet snapshotted appear in a query?  
**Answer:** Yes. Storage engine queries merge cache data with TSM.

**Question 4.** When the cache successfully snapshots into TSM, what happens to the corresponding WAL segments?  
**Answer:** The segments can be released/truncated after the TSM file has been safely written and installed.

**Question 5.** How does snapshotting differ from level compaction?  
**Answer:** Snapshotting converts cache/WAL data into TSM files; level compaction merges existing TSM files into a more read-optimized layout.

**Question 6.** Does TSI replace TSM?  
**Answer:** No. TSI is an index for locating series keys; TSM is the format storing data blocks.

**Question 7.** Why do deletes not necessarily free disk space immediately?  
**Answer:** Tombstones mark data to be skipped; later compaction rewrites files without the deleted data.

**Question 8.** If the cache hits its maximum, will increasing cache size definitely solve the problem?  
**Answer:** No. If the persistence rate is lower than the write rate long-term, increasing cache only delays backpressure and increases RAM pressure.

**Question 9.** How do InfluxDB 1.x and 2.x differ in management model while still having TSM?  
**Answer:** 1.x uses database/retention policy; 2.x uses organization/bucket. Both still use WAL/cache/TSM in the OSS TSM engine.

**Question 10.** Should WAL or TSM files be manually deleted when disk is nearly full?  
**Answer:** No. Doing so can cause data loss or corrupt FileStore state. It must be handled through configuration, retention, backups, and supported administrative procedures.

## 15. TSM Operations Checklist

- [ ] WAL and TSM data reside on durable storage with adequate capacity and IOPS.
- [ ] Monitor WAL growth, cache usage, snapshots, and compaction backlog.
- [ ] Ensure cache snapshots can keep up with long-term ingestion rates.
- [ ] Set cache maximum to protect RAM and accept the backpressure mechanism.
- [ ] Measure the impact of fsync delay and batching on actual latency/durability.
- [ ] Monitor TSM file count and I/O per shard.
- [ ] Never manually delete WAL, TSM, or tombstone files.
- [ ] Check replay time after restarts and causes of WAL accumulation.
- [ ] Monitor cardinality and consider TSI if appropriate for the version/configuration.
- [ ] Use exact 1.x or 2.x config names; do not copy configuration prefixes between generations.
- [ ] Distinguish 1.x database/retention policy from 2.x organization/bucket.
- [ ] Do not apply the TSM diagram to InfluxDB 3.

### Official References

1. [InfluxDB 1 OSS — In-memory indexing and the TSM storage engine](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/): WAL, cache, TSM, FileStore, compaction, blocks/index, read/write path, updates, and tombstones.
2. [InfluxDB OSS 2 — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/): WAL/fsync/cache write steps, cache replay, TSM compaction, and TSI.
3. [InfluxDB 1 OSS — File system layout](https://docs.influxdata.com/influxdb/v1/concepts/file-system-layout/): data, WAL, and metastore directories.
4. [InfluxDB 1 OSS — Configuration](https://docs.influxdata.com/influxdb/v1/administration/config/): data directory, WAL directory, and wal-fsync-delay.
5. [InfluxDB OSS 2 — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/): storage-cache, storage-WAL, compaction, and runtime configuration.
6. [InfluxDB OSS 2 — File system layout](https://docs.influxdata.com/influxdb/v2/reference/internals/file-system-layout/): engine path, TSM data, WAL, bucket, and shard directories.

**Takeaway:** WAL protects writes; cache makes recent data queryable; snapshots move cache to TSM; compaction optimizes TSM files. Queries merge cache and TSM to see both recent and older data. Tombstones mark deletes until compaction physically removes them. Monitor cache/WAL/compaction together and always use version-appropriate configurations and paths for 1.x or 2.x.