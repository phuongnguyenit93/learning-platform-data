# WAL Writes, Write Acknowledgements, and Crash Recovery

> **Chapter:** TSM Engine (1.x/2.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** How InfluxDB OSS 1.x and 2.x write to the WAL, when a write is acknowledged as successful, the roles of cache/snapshot/TSM in data durability, how WAL replay works upon restart, and post-crash diagnostic procedures. TSM architecture, shards, compaction, and TSI are covered to the extent needed to understand the WAL lifecycle. InfluxDB Cloud (TSM) has different write acknowledgement semantics than OSS; InfluxDB 3 uses a different engine and is outside this scope.

## 1. What Does the WAL Decide About Write Durability?

A monitoring system can receive millions of measurement points per minute from hosts, applications, and sensors. The data typically has these characteristics:

- Continuously written over time, mostly appends or overwriting recent points.
- Many queries read a time range of one or more series.
- Data is typically retained for a time window; old data expires according to a retention policy/bucket.
- The same series can receive new data while queries are reading older data.
- The number of series can grow rapidly if tags contain high-cardinality IDs.

A general-purpose storage engine must concurrently handle durable writes, key/time reads, compression, updates, and deletion of expired data. For InfluxDB OSS 1.x/2.x, the core operational question is: **when can the server return a write success response while still being able to recover the point if the process or host stops abruptly?** The WAL is the component that answers that question.

The related components coordinate as follows:

1. **WAL** writes sequentially to protect new data if the process or host crashes.
2. **Cache** holds new data in memory so queries can read it immediately.
3. **TSM files** store sorted and compressed field value blocks on disk.
4. **Compactor** snapshots the cache and merges TSM files across multiple levels to optimize reads, compression, and cleanup of deleted data.
5. **Index** locates matching measurements, tag sets, and series keys so queries do not have to scan all data.

TSM stands for *Time-Structured Merge Tree*. You can think of it as close to the Log-Structured Merge Tree (LSM) and SSTable family: new writes go to a write-optimized area first, then gradually move to immutable read-optimized files. In this article, TSM/cache/compaction explain where data goes after the WAL; the focus is on write acknowledgement conditions, risk windows when failures occur, and recovery methods.

## 2. Version Scope: InfluxDB 1.x, 2.x, and 3.x

### 2.1. TSM in InfluxDB 1.x

The TSM storage engine appeared in the 0.9.5 branch and became the supported storage engine from InfluxDB 0.11 onward, including the entire 1.x line. InfluxDB 1.x organizes data by database, retention policy, and shard. Time-series data resides in TSM files; the WAL is placed in a separate directory.

The series index can be `inmem` or `tsi1`, depending on version and configuration. `inmem` keeps the index in RAM; `tsi1` stores the index on disk and uses the operating system page cache. TSI was introduced in InfluxDB 1.3 and was not enabled by default in 1.3; check the actual configuration of each deployment.

### 2.2. TSM in InfluxDB 2.x

InfluxDB OSS 2.x continues to use TSM for time-series data, along with the WAL, cache, TSM files, compaction, and TSI components. The major change at the product layer is the management model:

- InfluxDB 1.x uses databases and retention policies.
- InfluxDB 2.x uses organizations and buckets; buckets have a retention period.
- InfluxDB 2.x metadata is stored separately, such as BoltDB for metadata like users, dashboards, and tasks; SQLite is used for certain other metadata such as notebooks and annotations.
- Time-series data still resides inside the engine path with `data` and `wal` directories.

Do not confuse switching from databases/retention policies to buckets with changing the storage engine. At the time-series data storage level, InfluxDB OSS 2.x is still the TSM generation.

### 2.3. InfluxDB 3.x No Longer Uses TSM

InfluxDB 3 transitions to the IOx storage engine. InfluxDB 3's IOx architecture and storage format differ from TSM; do not apply 1.x/2.x WAL/cache/TSM compaction assumptions to 3.x. When operating or upgrading to 3.x, read the storage engine documentation for the exact product.

| Generation | Time-Series Storage Engine | Product-Level Data Organization | Common Query Language |
| --- | --- | --- | --- |
| InfluxDB OSS 1.x | TSM | Database, retention policy, shard | InfluxQL; Flux added in later releases |
| InfluxDB OSS 2.x | TSM | Organization, bucket, shard | Flux; InfluxQL via compatibility API |
| InfluxDB 3.x | IOx | Database/table per InfluxDB 3 model | SQL and InfluxQL depending on product |

## 3. Data Concepts Organized by TSM

### 3.1. Point, Series Key, and Field Key

A point in InfluxDB has a measurement, tag set, field set, and timestamp. Line protocol example:

```text
sensor_readings,site=plant-a,device_id=pump-07 temperature_c=38.4,pressure_bar=2.1 1796630400000000000
```

In the example:

- Measurement: `sensor_readings`.
- Tag set: `site=plant-a`, `device_id=pump-07`.
- Field set: `temperature_c=38.4`, `pressure_bar=2.1`.
- Timestamp: Unix nanoseconds in the example.

The storage engine organizes values by series key. In TSM, a field's data key consists of measurement, tag set, and field key. Thus two fields of the same point are stored as two separate value sequences:

```text
sensor_readings,site=plant-a,device_id=pump-07 temperature_c
sensor_readings,site=plant-a,device_id=pump-07 pressure_bar
```

Each key has a sequence of timestamps/values sorted by time. This organization lets the engine read only the blocks of the needed field/series instead of decoding every field in the measurement.

### 3.2. TSM Is Not the Same as TSI

Two names that are easily confused:

| Component | Responsibility | Primary Content |
| --- | --- | --- |
| TSM | Store encoded/compressed time-series data | Timestamps and field values grouped by series key |
| TSI | Index series for fast measurement/tag/series lookup | Relationships among measurements, tags, fields, and series keys |

TSM answers "what values did this field have at which times?" TSI supports "given this measurement and tag predicate, which series exist?" Having TSI does not mean field data is stored in TSI; TSI and TSM solve two different parts of the storage engine.

## 4. Overall Architecture Picture

```mermaid
flowchart TD
    A["Write API / line protocol"] --> B["Shard selection"]
    B --> C["Series index: inmem or TSI"]
    B --> D["WAL: append + fsync"]
    D --> E["In-memory cache"]
    E --> F["Snapshot / flush"]
    F --> G["TSM files: L1"]
    G --> H["Level compaction: L2-L4"]
    H --> I["Read-optimized TSM files"]

    Q["Query"] --> R["Select shard by time range"]
    R --> S["Index finds series keys"]
    S --> T["Read blocks in TSM files"]
    E --> U["Read cache/snapshot"]
    T --> V["Merge by key/time"]
    U --> V
    I --> T
    V --> W["Query result"]

    X["Delete / retention"] --> Y["Tombstone or delete shard"]
    Y --> H
```

The diagram illustrates the logical data path, not the synchronous execution schedule of every goroutine. The WAL and cache receive new writes; snapshots create TSM files; compaction reorganizes files. Queries combine new data in the cache with flushed data in TSM to see a consistent dataset at query start time.

## 5. The Write Path: From API to WAL and Cache

### 5.1. Selecting a Shard Before Storing

Upon receiving points, InfluxDB determines the database/retention policy (1.x) or bucket (2.x), then selects the shard covering each point's timestamp. A shard is the on-disk time-series data unit for a time interval; each shard has its own WAL, cache, TSM files, and index.

Time-based shard selection has two effects:

- Queries only need to open shards overlapping the requested time range.
- Retention can drop entire expired shards/shard groups rather than deleting point by point.

When ingesting historical data (backfill), the engine may have to write into older shards that are already cold/compacted. Those shards may need to be reopened for writes and recompacted after backfill completes; throughput may be lower than writing to current shards.

### 5.2. WAL Protects New Data

The Write Ahead Log is a sequentially written log. When a write request reaches the storage engine, the basic sequence is:

1. Parse and validate points/fields/tags.
2. Select the shard and create/look up series keys.
3. Append write data to the current WAL segment.
4. Flush WAL data to disk using `fsync()` per the engine's mechanism.
5. Update the in-memory cache.
6. Return a success response once data has been durably written according to the WAL policy.

The WAL is called write-ahead because log records are saved before data is converted into read-optimized TSM files. The WAL prioritizes sequential writes and post-restart recovery; it is not the primary query format for scanning long histories.

When the process restarts, the engine reads remaining WAL files to rebuild the cache. Therefore, an un-snapshotted WAL does not mean data loss; the WAL is part of the recovery mechanism. However, the WAL does not replace backups and must never be deleted manually to "free space."

### 5.3. WAL Segments and Batch Writes

The WAL is split into segments with increasing names/sequences. When a segment reaches its threshold or is closed, the engine switches to a new segment. Segment size and format details depend on the version; do not rely on a single fixed number from an older release to estimate every deployment.

Writing in batches is usually more efficient than sending individual points because it reduces request count and sync overhead. A batch can contain multiple measurements, series, and tag sets. Batch size should be measured against payload size, latency, throughput, and application retry capability; avoid using one "optimal" number for every workload.

### 5.4. What Happens When the WAL Grows Continuously?

WAL growth is normal when new data arrives. Problems occur when the ingestion rate stays higher than the snapshot/compaction rate:

- Cache grows steadily because new data is not flushed fast enough.
- WAL segments are retained longer because the cache has not been safely snapshotted.
- Disk space used by the WAL increases.
- When the cache hits its maximum threshold, the engine may reject new writes to apply backpressure instead of consuming RAM unboundedly.

If the WAL balloons, inspect cache snapshots, compaction throughput, disk I/O, and ingestion rate. Manually deleting WAL files can lose data not yet written to TSM or prevent shards from starting.

### 5.5. fsync Delay: Trading Sync Count Against Acknowledgement Latency

InfluxDB can coalesce multiple WAL writes before calling `fsync()`:

| Generation | Setting | Documented Default | Meaning |
| --- | --- | --- | --- |
| 1.x | `wal-fsync-delay` in `[data]` | `0s` | Wait time before fsync; `0s` fsyncs every write |
| 2.x | `storage-wal-fsync-delay` | `0s` | Same purpose, prefixed with `storage-` |

A value greater than `0` allows multiple writes to share one fsync, reducing contention on slow disks. In return, requests may have to wait until the next fsync batch before receiving durable acknowledgement. InfluxDB 1.x Enterprise documentation mentions roughly `0–100ms` as a suggestion for non-SSD disks; this is not a default optimal value for all workloads. Measure write latency and durability requirements before changing it.

### 5.6. Write Acknowledgement Does Not Mean Compaction Is Complete

In InfluxDB OSS 1.x/2.x, a successful write is acknowledged after WAL data has been durably written per the fsync mechanism and the cache has been updated. At that moment:

- Data is queryable from the cache.
- Data may not yet appear in a TSM file.
- WAL segments still must be retained until the TSM snapshot completes safely.
- Multi-level compaction may happen later, outside the per-write acknowledgement path.

Therefore, do not use "a new `.tsm` file appeared" as the condition to decide whether a write succeeded. Conversely, do not delete the WAL just because the client received HTTP success; WAL reclamation is controlled by the storage engine.

## 5.7. Write API, HTTP Responses, and Partial Writes

InfluxDB OSS 1.x accepts line protocol via the `/write` compatible endpoint; InfluxDB OSS 2.x uses `/api/v2/write` (and has a 1.x compatibility endpoint). In OSS 2.x, `204 No Content` means the entire batch was ingested and is queryable; `422 Unprocessable Entity` may indicate some or all points were rejected while valid points were still ingested. `400 Bad Request` due to malformed line protocol can cause the entire request to be rejected.

Do not check only the HTTP status on the client side. Read the error body to learn whether the batch had a `partial write`, field type conflict, wrong timestamp precision, out-of-retention point, or schema error. On a partial write, do not blindly retry the whole batch if doing so could mask rejected lines; isolate the failing lines and fix the data before resending.

InfluxDB OSS 2.x processes writes synchronously: the response reflects the final state of the request and ingested data is immediately queryable. If write ordering matters, wait for the previous request's response before sending the next. Do not generalize this semantics to InfluxDB Cloud (TSM), where write acknowledgement may only confirm the data was validated and queued while persistence/query consistency is asynchronous.

## 6. Cache: The Immediately Queryable Recent Data Area

### 6.1. What Does the Cache Hold?

The cache is an in-RAM copy of recent data currently held in the WAL. The cache is not compressed like TSM; it organizes data by keys consisting of measurement, tag set, and field, while keeping values in chronological order.

The cache and WAL are two separate entities:

- The WAL is the durable on-disk record for recovery.
- The cache is the in-memory structure serving queries and preparing snapshots.
- The engine coordinates updating both on the write path.

On restart, the cache is rebuilt by replaying the WAL. When a query runs, the engine takes a consistent snapshot of the cache at query processing time and combines it with TSM files.

### 6.2. Cache Snapshots

Snapshotting is the process of writing part of the cache to a TSM file. Snapshotting helps:

- Free cache memory.
- Allow WAL segments safely persisted in TSM to be reclaimed.
- Move data from a write-optimized structure to a read-optimized one.

Snapshots can be triggered by a memory threshold or an inactivity duration without writes. While a cache snapshot is being written, data in the snapshot must remain queryable until the new TSM file is safely installed.

### 6.3. Two Cache Thresholds Do Not Have the Same Meaning

| Parameter | Meaning | When Exceeded |
| --- | --- | --- |
| `cache-snapshot-memory-size` (1.x) / `storage-cache-snapshot-memory-size` (2.x) | Snapshot trigger level | Engine begins flushing cache to TSM |
| `cache-max-memory-size` (1.x) / `storage-cache-max-memory-size` (2.x) | Maximum per-shard cache limit | Engine may reject new writes to prevent unbounded cache growth |
| `cache-snapshot-write-cold-duration` (1.x) / `storage-cache-snapshot-write-cold-duration` (2.x) | Inactivity duration without writes on a shard before snapshotting | Snapshot can run even before reaching the memory threshold |

In InfluxDB OSS 2.x, storage options typically use the `storage-` prefix and can be configured via TOML/YAML/JSON, environment variables, or `influxd` flags. In InfluxDB 1.x, the options live in the `[data]` section and use names without the `storage-` prefix. Do not copy configurations verbatim between the two generations.

Some default values published in InfluxDB OSS 2.x documentation (e.g., max cache 1 GiB, snapshot threshold 25 MiB, and cold duration 10 minutes) are reference baselines for the documented version. Inspect runtime configuration and docs for the exact version running before tuning; do not assume 2.x defaults apply to every 1.x release.

### 6.4. When the Cache Hits Its Limit

If cache snapshotting is slower than ingestion for an extended period, the cache can keep growing up to its maximum limit. Writes are then rejected or return errors related to cache/full storage. The proper fix is finding why snapshots are falling behind:

- Check free space and latency of the disk hosting WAL/TSM.
- Check CPU and the number of active compactions.
- Check write rate, batch size, and series cardinality.
- Verify whether old shards are being continuously backfilled.
- Only raise thresholds after confirming RAM, disk bandwidth, and compaction throughput are sufficient.

Increasing `cache-max-memory-size` without increasing flush capacity only delays when the limit is hit while increasing RAM pressure.

## 7. TSM Files: Compressed Data Structures on Disk

### 7.1. TSM Files Are Immutable, Read-Optimized Files

TSM files are read-only files, memory-mapped for efficient access. A file contains compressed data blocks and an index indicating which block holds a requested key/time range.

A TSM file has four main regions:

```text
+--------+------------------------------+-------------+----------+
| Header |            Blocks            |    Index    |  Footer  |
| 5 byte |           N bytes            |   N bytes   |  4 bytes |
+--------+------------------------------+-------------+----------+
```

- **Header:** magic number identifying the file format and version.
- **Blocks:** data blocks, each with a CRC32 checksum and encoded payload.
- **Index:** entries sorted by key and time, pointing to blocks.
- **Footer:** contains information needed to locate/read the index at the end of the file.

### 7.2. Keys in the Index

A TSM index key consists of measurement, tag set, and a single field key. A multi-field point creates multiple index entries, each field having its own data type. An index entry records:

- Key length and key bytes.
- Block type: float, integer, boolean, or string.
- Count of block index entries belonging to that key.
- Min time and max time of the block.
- Block offset in the file and block size.

Because the index stores min/max time and offset, the engine can skip files or blocks outside the query's time range. After finding the key, the engine sequentially reads the needed blocks, verifies checksums, and decodes the payloads.

### 7.3. Why Do Blocks and the Index Speed Up Queries?

Suppose a query requests `temperature_c` of `pump-07` over 10 minutes:

1. The index locates key `sensor_readings + tag set of pump-07 + temperature_c`.
2. Min/max time eliminates blocks that do not overlap the requested 10 minutes.
3. Offset/size tells the reader the location and byte count to read.
4. The engine reads only the relevant blocks and decompresses the needed values.

If a query selects only one field, the per-key/field layout avoids unnecessarily reading other fields. Even so, queries spanning many series or wide time ranges still must read and merge many blocks.

## 8. Compression: Compressing by Data Type and Series Shape

TSM stores timestamps and values using encoders suited to the data type and series structure. Not all fields are compressed with a single algorithm.

| Component | Commonly Used Encoding/Compression | Why It Fits |
| --- | --- | --- |
| Timestamp | Delta, scaling, run-length, and Simple8b depending on timestamp sequence | Timestamps typically increase steadily or have repeating intervals |
| Float | Gorilla-style XOR encoding between consecutive values | Consecutive metrics often have similar bit patterns |
| Integer | ZigZag, Simple8b, or run-length depending on values | Small, repeating, or regularly changing integers compress well |
| Boolean | Bit packing | Each true/false value can be represented by a single bit |
| String | Snappy per block | Groups multiple strings into a block to reduce overhead |

Encoder specifics are TSM implementation details and can vary by version. The key design insight is that TSM exploits monotonically increasing timestamps and correlated neighboring values to reduce read/write volume.

Good compression does more than save disk space. Smaller blocks reduce I/O, improve OS page cache efficiency, and let queries scan time ranges faster. However, some compactions require CPU to decompress and re-encode; therefore compression and compaction must still be balanced against write latency.

## 9. Compaction: Turning Fast Writes into Efficient Reads

### 9.1. Why Is Compaction Needed?

Snapshots can produce many small TSM files. If left unchanged indefinitely, a single series could span many files, indexes would repeat across files, and queries would have to open/check more files. Compaction merges files, groups blocks of the same series, and improves compression.

Compaction is not merely "zipping files." It is the process of reorganizing on-disk data to:

- Reduce file count and blocks with overlapping keys/times.
- Consolidate values of the same series into more contiguous spans.
- Optimize the index and reduce duplicate index sections.
- Remove deleted/tombstoned data when possible.
- Improve scan efficiency and reduce query I/O.

### 9.2. Snapshots and TSM Compaction Levels

Conceptually, the compaction flow while a shard is being written typically includes:

1. **Snapshot:** data in cache/WAL is converted into initial TSM files.
2. **Level 1:** snapshot files enter the low-level TSM set.
3. **Level 2:** multiple L1 files are merged; blocks of the same series are combined when appropriate.
4. **Level 3:** continues combining blocks from L2 files to reduce fragmentation.
5. **Level 4 / full compaction:** deeper merging to produce an optimized set of TSM files.

Lower levels prioritize moving data quickly with less CPU-heavy decompression/block merging. Higher levels consume more CPU/I/O but can produce larger blocks, less fragmentation, and better compression. Exact scheduling and thresholds depend on the version.

### 9.3. Index Optimization Compaction

When many high-level TSM files accumulate, internal indexes can grow large and repeat the same list of series across files. Index optimization compaction redistributes series/indexes across a new set of files:

- Each file contains fewer series.
- A given series tends to be grouped contiguously into fewer files.
- Per-file indexes are smaller and more specific, reducing overlap.
- Queries can skip more files when a key does not belong to a file.

Index optimization optimizes the index structure of TSM files. Do not confuse it with rebuilding the TSI index; those two operations act on two different structures.

### 9.4. Full Compaction When a Shard Becomes Cold

When a shard stops receiving writes for a duration, the engine can run full compaction to merge TSM files and perform deeper optimizations. Full compaction may also be needed after deletes to remove tombstoned data from actual blocks.

A cold shard does not mean data has passed retention; it only indicates the shard has not been written to recently. The retention service handles shard groups once they exceed the retention period, whereas compaction optimizes files in shards still being retained.

### 9.5. Compaction Is Background Work with a Cost

Compaction uses CPU, disk reads, and disk writes. If throughput limits are too low, compaction backlog grows, small files persist longer, and queries must open many files. If throughput/concurrency is set too high, compaction competes with ingestion and queries for I/O, increasing latency.

Common configuration groups:

| InfluxDB 1.x | InfluxDB 2.x | Purpose |
| --- | --- | --- |
| `compact-full-write-cold-duration` | `storage-compact-full-write-cold-duration` | Time a shard stays cold before full compaction |
| `compact-throughput` | `storage-compact-throughput` | Compaction write throughput limit |
| `compact-throughput-burst` | `storage-compact-throughput-burst` | Burst throughput limit |
| `max-concurrent-compactions` | `storage-max-concurrent-compactions` | Maximum concurrent compactions |

In InfluxDB OSS 2.10 and later, `storage-compact-throughput` sets sustained throughput and `storage-compact-throughput-burst` sets burst throughput. In earlier releases, the burst parameter had different semantics and could govern both levels. Read the exact release documentation before tuning.

If compaction continuously falls behind under steady load, the cause is usually insufficient CPU/disk resources for the workload or excessive ingestion; simply raising concurrency can worsen I/O contention.

## 10. The Read Path: Merging Cache with TSM Files

### 10.1. Selecting Shards and Series

Upon receiving a query, the engine identifies shards overlapping the time range. The index (in-memory or TSI) helps find series keys matching the measurement and tag predicates. FileStore then selects TSM files likely to contain the requested keys and time range.

### 10.2. Finding Blocks via the TSM Index

The TSM index is sorted by key and time. The engine can binary search key entries in each file and use min/max time to select blocks overlapping the query. Needed blocks are read from the blocks section, checksum-verified, decompressed, and fed into iterators.

### 10.3. Merging Cache and TSM Data

Queries do not read TSM files alone. New data may still reside in the cache or an in-progress cache snapshot. The engine merges sources by key/time:

- TSM files provide flushed history.
- The cache provides recent un-snapshotted data.
- When the same point is overwritten, newer values can take precedence during merging.
- Tombstones exclude deleted blocks/points from results.

Queries use a snapshot of the cache taken at processing start so data written while the query runs does not change results mid-flight.

### 10.4. Single-Series Read Diagram

```mermaid
flowchart LR
    A["Measurement + tag filter + time range"] --> B["Shard map"]
    B --> C["TSI / inmem index"]
    C --> D["Series key"]
    D --> E["TSM file index"]
    E --> F["Select blocks by min/max time"]
    F --> G["Read + checksum + decode"]
    H["Cache snapshot/live cache"] --> I["Merge by key and timestamp"]
    G --> I
    J["Tombstones"] --> I
    I --> K["Series iterator / query result"]
```

## 11. Updates, Deletes, and Tombstones

### 11.1. Rewriting an Existing Point

InfluxDB treats an update like a new write. If the point is still in the cache, the new value updates the corresponding entry. If the old point is already in a TSM file, the new data may reside in the cache/new TSM file; queries merge versions and apply precedence so the more recently written value is visible.

Thus, old TSM files do not need to be modified in place whenever an updating write arrives. The immutable-file approach keeps the write path simple while compaction handles merging later.

### 11.2. Tombstones Mark Deleted Data

Deletes in the TSM engine do not necessarily open and rewrite an entire TSM file immediately:

1. The engine writes a delete entry to the WAL.
2. The cache removes affected entries.
3. FileStore creates tombstones for TSM files containing relevant data.
4. Queries skip marked blocks/entries.
5. Later compaction removes deleted data from TSM files and cleans up tombstones when safe.

A tombstone is a deletion marker needed so queries do not return deleted data before physical compaction completes. Therefore, after a delete command, TSM file sizes may not decrease immediately.

### 11.3. Retention Differs from Point-by-Point Deletion

Retention operates on data by shard group/shard time range. When a shard group falls outside the retention period, InfluxDB can delete the entire shard and associated TSM files. That is why time-based shard organization is very effective for workloads requiring bulk data expiration.

In InfluxDB 1.x, a retention policy is attached to a database and governs retention duration. In InfluxDB 2.x, a bucket has a retention period. Enforcement details and shard group duration depend on version/configuration; do not assume shards always have a fixed 1-day or 7-day duration.

## 12. Shards, Shard Groups, and Retention

### 12.1. A Shard Is a Time-Based Data Unit

A shard holds series belonging to a time interval. A shard can contain multiple TSM files, its own WAL/cache, and index. A shard group is a group of shards defined by a time range and belonging to a database/retention policy (1.x) or bucket (2.x).

In InfluxDB OSS, a shard group typically has one shard. In an InfluxDB Enterprise 1.x cluster, a shard group can contain multiple shards distributed across data nodes.

### 12.2. Retention Policy in 1.x, Bucket Retention in 2.x

In InfluxDB 1.x, a retention policy defines retention duration, replication factor, and shard group duration. A database can have multiple retention policies with different resolutions or retention durations.

In InfluxDB 2.x, a bucket is the data scope and has a retention period. Shard group duration is determined by the retention period or a custom setting. Current OSS 2.x documentation describes these reference defaults:

| Bucket Retention | Default Shard Group Duration |
| --- | --- |
| Less than 2 days | 1 hour |
| 2 days to 6 months | 1 day |
| Over 6 months | 7 days |

These are documented defaults for InfluxDB OSS 2.x, not immutable rules for every 1.x/2.x or Enterprise release. Shard group duration must be shorter than the retention period. Bucket settings can be inspected via CLI and version-specific docs.

### 12.3. Shard Lifecycle

A shard can go through these operational states:

1. **Pre-created:** InfluxDB pre-creates shards for upcoming time ranges.
2. **Hot:** receiving new writes, WAL/cache active, and snapshots/compaction occurring.
3. **Cold:** no new writes for a period; the engine may run full compaction.
4. **Expired:** shard group falls outside retention; the retention service deletes the shard and associated TSM files.

Backfilling into an old shard can bring a cold shard back into a writable state; after backfill finishes, the engine can compact it again. Retention typically deletes only cold shards, so data backfilled into an expired time range may remain until the shard becomes cold again and retention enforcement runs.

## 13. TSI: On-Disk Series Index

### 13.1. The Problem with the In-Memory Index

To filter by tags, InfluxDB needs to know which series exist. The in-memory index keeps measurements/tags/series in RAM. As tag combinations grow, the index consumes more memory and startup must rebuild the index from stored data.

Series cardinality is the number of unique combinations of measurement and tag set. A tag such as `request_id`, `container_id`, or UUID generating continuously new values can cause series count to grow rapidly. TSM optimizes storing field values, but it does not by itself eliminate series index RAM pressure.

### 13.2. TSI Stores the Index on Disk

Time Series Index (TSI) moves most of the index into on-disk files and uses memory-mapped files/page cache. Hot index data can stay in RAM; less-used data can remain on disk. TSI organizes the index by measurement/tag/series, enabling queries to find series without keeping the entire index in heap.

TSI structural concepts:

- **SeriesFile:** database/bucket-wide set of series keys/IDs.
- **Partition:** an index partition of a shard.
- **LogFile:** receives new series and is durably written as a log.
- **IndexFile:** immutable, memory-mapped index file; built from LogFiles or by merging smaller IndexFiles.
- **TSI compaction:** merges log/index files so queries do not have to merge too many small structures.

TSI is an LSM-like index independent of TSM data files. When a new series appears, the index updates series metadata; TSM stores field values by key/time.

### 13.3. TSI Across InfluxDB Generations

| Version | Index |
| --- | --- |
| Early InfluxDB 1.x | In-memory index (`inmem`) |
| InfluxDB 1.3 and later | TSI available (`tsi1`), initially not enabled by default |
| InfluxDB 1.11.x | Supports both `inmem` and `tsi1`; docs recommend TSI for most production/high-cardinality workloads |
| InfluxDB OSS 2.x | TSI managed as index storage; `influxd inspect` tools available to inspect/rebuild |

In InfluxDB 1.x, configure TSI for new shards in the `[data]` section:

```toml
[data]
index-version = "tsi1"
```

Changing index type for existing data may require rebuilding the index from TSM/WAL; do not just change the config and expect old shards to convert automatically. Procedures and commands depend on version.

### 13.4. TSI Reduces RAM Pressure Without Eliminating Cardinality Cost

TSI avoids keeping the entire series index in heap, but high cardinality still has costs:

- More series keys make the on-disk index larger.
- New tag values generate additional index entries and writes to the TSI LogFile.
- Meta queries such as listing measurements/tags can be resource-intensive.
- Queries selecting millions of series still must open/read many series, even when the index is on disk.

TSI is not a reason to put every unique ID into tags. Tag/field design must still follow actual query patterns, cardinality, and filtering needs.

## 14. WAL Configuration and Write Durability

### 14.1. Monitor Three Storage Areas Separately

When diagnosing storage, do not look only at total data directory size. Monitor separately:

- **WAL:** recent data not yet fully snapshotted; sustained WAL growth may indicate snapshot/compaction cannot keep up.
- **TSM data:** flushed data, spanning multiple compaction generations and possibly containing tombstoned blocks.
- **Index:** TSI files, series files, and metadata indexes; growing cardinality can grow index size even when field value size changes little.

Beyond size, track write rate, rejected writes, cache usage, compaction throughput, active compactions, disk latency, CPU, and shard count. Specific internal metrics may vary by version; use the monitoring endpoints and docs for your exact deployment.

### 14.2. Write Design to Reduce Storage Pressure

Practices that typically keep TSM stable:

1. Send data in batches rather than individual single points.
2. Keep tag schemas stable; do not put per-event/request unique IDs into tags if you do not need to filter/group by them.
3. Choose consistent field types; avoid switching the same field between integer, float, and string.
4. Avoid rewriting the same point key/timestamp with different values unless your domain requires upserts.
5. Limit concurrent backfilling into many old shards; batch sequentially and monitor compaction afterward.
6. Ensure WAL and TSM reside on storage with adequate capacity, IOPS, and durability.

### 14.3. Tuning the Cache with Control

If write bursts increase cache size, inspect per-shard snapshot thresholds and max cache. Too low a snapshot threshold can create many small TSM files and compaction work; too high can hold more RAM and keep WAL longer. Too low a cache max can reject writes prematurely; too high can cause severe memory pressure.

Change one parameter at a time, record a baseline, and observe:

- Write latency and write error counts.
- Per-shard cache memory.
- WAL disk growth.
- TSM file count and snapshot speed.
- CPU, disk read/write latency, and compaction backlog.

Do not use increasing cache size as a cure for insufficient compaction throughput or an overly slow disk.

### 14.4. Tuning Compaction to Load

Compaction throughput and concurrency directly affect the ability to keep up with snapshots. For variable workloads, you can throttle compaction during peak hours and let it catch up during off-peak hours if your version supports the corresponding throughput parameters. However, if compaction continually falls behind under steady load, examine machine sizing, storage IOPS, and ingestion rate rather than merely raising concurrency.

InfluxDB OSS 2.10 and later separate sustained throughput (`storage-compact-throughput`) and burst throughput (`storage-compact-throughput-burst`). Earlier versions have different semantics; do not copy 2.10 configurations to older releases without checking the docs.

### 14.5. WAL Flush on Orderly Shutdown

Starting with InfluxDB OSS 2.7.12, the `storage-wal-flush-on-shutdown` option is available, defaulting to `false`. When enabled, `influxd` snapshots/flushes WAL files before shutdown completes; WAL data is written to TSM files and the corresponding WAL files are deleted. Documentation notes this option is useful in certain upgrade/downgrade scenarios to avoid WAL format compatibility differences.

This option applies to **graceful shutdown**, not as a rescue mechanism for power loss or forced process kills. When disabled, the WAL can still be replayed on the next startup. Thus, you do not need to force flushing all WAL before every normal restart to ensure durability; preserve the WAL and let the engine recover.

InfluxDB 1.x has `wal-fsync-delay` and `wal-dir` in `[data]`; do not apply the 2.x name `storage-wal-flush-on-shutdown` to 1.x if the version lacks an equivalent option.

## 15. Write Acknowledgements, Timeouts, and Retries

### 15.1. Conditions for the Server to Acknowledge a Successful Write

In InfluxDB OSS 1.x, the TSM write path appends writes to the WAL, fsyncs the WAL to disk, updates in-memory index/cache structures, and then returns a success response. In InfluxDB OSS 2.x, the storage engine documentation explicitly describes the order: append WAL, `fsync()`, update cache, and return success. The shared principle is that write acknowledgement on the local OSS path is returned only after the durable WAL step, not after waiting for full compaction of all data into TSM.

In InfluxDB OSS 2.x, the write endpoint returns `204 No Content` when the entire batch is ingested and queryable. If semantic errors cause partial point rejection, the server may return `422 Unprocessable Entity`; valid points were still ingested. `400 Bad Request` from invalid line protocol can cause the whole request to be rejected. Read the response body to identify the exact failing lines.

Do not generalize this semantics to InfluxDB Cloud (TSM): the Cloud service may acknowledge once a request is validated and queued while persistence and query consistency are asynchronous. This article focuses on InfluxDB OSS 1.x/2.x.

### 15.2. Timeout After Sending Does Not Mean Write Failure

There is an important window: the server has written the WAL and updated the cache, but the connection drops before the client receives the response. The client sees a timeout, yet the data may already be durably stored. This is an **indeterminate outcome on the client side**; you cannot conclude the server rolled back.

On retry, preserve the original point's measurement, tag set, and timestamp. In InfluxDB 1.x/2.x, a point is identified by measurement + tag set + timestamp; rewriting the same identity merges the field set, and newer values overwrite fields with matching names. Retrying with the same payload and timestamp therefore avoids creating a new logical point. If each retry generates a new timestamp, the system may write multiple distinct points.

If a batch has many points, inspect the response and retry with control. Do not resend an unchanged batch endlessly when the server returns schema/type errors; fix the rejected data first.

### 15.3. Handling Partial Writes and Retry-After

In OSS 2.x, `422` indicates the request had rejected points; the response body describes the cause and failing points. Valid points in the batch may still have been written. Therefore:

1. Log the status and response body.
2. Classify rejected lines: invalid line protocol, field type conflict, timestamp precision, retention violation, or schema issue.
3. Do not retry the entire batch without checking for duplicate write risk; fix the bad lines and resend only what is needed.
4. For `503 Service Unavailable`, respect `Retry-After` if present and retry with backoff.

### 15.4. Operational Symptoms and Inspection Paths

| Symptom | Possible Cause | Inspection Direction |
| --- | --- | --- |
| Write returns cache full/rejected error | Snapshots slower than ingest, busy disk, or cache max too low | Check cache usage, WAL growth, snapshot logs, disk latency, and batch rate |
| WAL grows continuously | Cache cannot flush fast enough, compaction backlog, or overloaded shard | Inspect snapshot/compaction logs, data/wal size, CPU, and I/O |
| Slow queries despite modest point growth | Many series, many small TSM files, large index, or query opening many shards | Check cardinality, TSM files/shard, time range, and index |
| Periodic CPU spikes | Compaction decompressing/merging blocks or running index optimization | Correlate compaction logs, throughput, and max concurrent compactions |
| Disk full after deletes | Tombstones written but TSM not yet compacted to remove data | Check compaction and shard cold timing; never manually delete files |
| Slow startup after abrupt stop | WAL replay, opening many shards, or rebuilding/recovering index | Check startup logs, WAL size, shard count, and TSI health |
| Slow meta queries, heap growing with series | In-memory index or high cardinality | Check index type, series cardinality, and tag design; consider TSI per procedure |
| Backfill slower than live writes | Writing to old shards requiring reopen/recompaction | Split backfill into smaller chunks, limit concurrency, and monitor old shards |
| Deleted points still occupy disk | Tombstones only hide data from queries initially; physical compaction incomplete | Check full compaction and shard status |

### 15.5. Distinguishing Data Errors from Index Errors

If a query is missing data, first check time range, retention, measurement/field, tag predicates, and whether the shard opened successfully. Only if data exists in TSM while meta queries or tag filters behave abnormally should you investigate TSI/in-memory index.

Rebuilding TSI is a maintenance operation, not the first step for every slow query. Before rebuilding, verify index type, version, backups, filesystem permissions, and applicable instructions. Rebuilding the index reads TSM/WAL and can consume significant time, CPU, RAM, and I/O.

## 16. Crash Recovery and Inspect Tools

### 16.1. Startup Replays WAL to Rebuild Cache

When `influxd` starts, the engine opens shards, loads existing TSM files and indexes, and then reads remaining WAL segments to rebuild the in-memory cache. The replayed cache allows queries to see points acknowledged prior to the crash that had not yet been snapshotted to TSM.

Logical recovery path:

1. Read metadata to determine database/retention policy (1.x) or bucket (2.x), shards, and storage paths.
2. Open valid TSM files and shard indexes.
3. Read remaining WAL segments, decode write/delete entries, and replay into the cache.
4. Finish opening shards; queries continue reading TSM plus cache.
5. Snapshots/compaction resume in the background when conditions apply.

Startup time can increase when the WAL is large, there are many shards, the index must be rebuilt, or storage is slow. Do not delete the WAL to shorten startup; doing so can discard un-snapshotted data.

### 16.2. What Happens If a Crash Occurs at Each Stage?

| Failure Timing | What Might the Client See? | Interpretation and Action |
| --- | --- | --- |
| Before request is validated/written to WAL | No success response | Inspect request error; resend after fixing cause |
| After WAL append but before fsync | No durable acknowledgement | On crash, do not assume entry survived; client retries with same point identity |
| After fsync but before response reaches client | Client may time out even though server saved WAL | Indeterminate outcome on client; retry with same timestamp/tags/fields to avoid creating a new point |
| After success response but before snapshot | Client received acknowledgement | WAL is durable; startup replays WAL to rebuild cache |
| While cache snapshot/TSM compaction is running | May restart mid-flush | Engine only reclaims WAL after TSM is safely written; keep WAL/TSM intact for engine recovery |
| After snapshot completes and WAL is reclaimed | Client received acknowledgement | TSM file is the primary store for that data; startup loads TSM normally |

`fsync()` ensures data is pushed through the kernel layer to the storage device per OS semantics. Actual durability still depends on the filesystem, controller, device cache, and whether they honor flush commands. Use storage with proper power-loss protection; do not treat a disk or controller that ignores flushes as equivalent to an fsync-compliant device.

### 16.3. Safe Recovery Procedure

When the server fails to start or data is missing after a restart:

1. Preserve `data/` and `wal/` directories; do not delete segments or shards to force startup.
2. Record InfluxDB version, `dir`/`wal-dir` (1.x) or `engine-path` (2.x) settings, startup logs, and free disk space.
3. Confirm the service is using the same volume/path as before the incident; mount errors or path changes can make the server see an empty data directory.
4. Create a consistent filesystem copy while the service is stopped or use the official backup procedure; keep the original intact for investigation.
5. Read logs to distinguish WAL replay errors, TSM open errors, index errors, and metadata errors.
6. Use version-matched verify/inspect tools on a copy if you need to check WAL/TSM.
7. If WAL/TSM is genuinely corrupted, restore from backup or follow official support guidance; do not manually truncate WAL segments, edit bytes, or delete tombstones.

If only TSI is corrupted, consider a separate TSI rebuild procedure after verifying TSM/WAL are intact. Rebuilding TSI will not fix lost WALs or corrupted TSM data.

### 16.4. Using TSM, WAL, and TSI Inspect Tools

InfluxDB provides inspect tools to read low-level storage structures. Run them only on copies or during appropriate maintenance windows if operations read large volumes of data; the verify/report/dump commands below are for inspection, not a substitute for backups.

### 16.5. InfluxDB 1.x

Common tools:

| Command | Purpose |
| --- | --- |
| `influx_inspect report` | Report shard metadata/cardinality |
| `influx_inspect dumptsm` | Dump low-level information from TSM files |
| `influx_inspect dumptsi` | Dump TSI index statistics/information |
| `influx_inspect buildtsi` | Build TSI from TSM data when migrating or recovering the index |
| `influx_inspect export` | Export TSM data as line protocol |

Viewing usage example:

```bash
influx_inspect dumptsm -help
influx_inspect report -help
```

Command names and flags may differ across 1.x releases; check `influx_inspect -help` on the exact binary. `buildtsi` modifies the on-disk index, so follow your version's exact maintenance procedure.

### 16.6. InfluxDB 2.x

Inspect commands are grouped under `influxd inspect`:

| Command | Purpose |
| --- | --- |
| `influxd inspect report-tsm` | Report TSM files, cardinality, and time ranges |
| `influxd inspect dump-tsm` | Dump low-level TSM structure |
| `influxd inspect verify-tsm` | Verify integrity of TSM/index/blocks |
| `influxd inspect dump-wal` | Dump WAL data for debugging |
| `influxd inspect verify-wal` | Verify WAL files |
| `influxd inspect report-tsi` | Report TSI file cardinality |
| `influxd inspect build-tsi` | Rebuild TSI and series files when needed |

Help-only example:

```bash
influxd inspect report-tsm --help
influxd inspect verify-tsm --help
```

Do not run `build-tsi` experimentally in production. This command reads TSM/WAL to rebuild the index and can require substantial resources; if the index directory already exists, it may require cleanup/rebuild steps per official docs. Never delete the index directory without a backup and recovery plan.

## 17. Lab: Write Acknowledgements and WAL Crash Recovery

This lab uses InfluxDB OSS 2.x in an isolated test environment. Assume bucket `factory` has measurement `sensor_readings`, tags `site`, `device_id`, and field `temperature_c`. Never test process kills or alter WAL files in production.

### Step 1 — Create a Batch with Fixed Timestamps

```text
sensor_readings,site=plant-a,device_id=pump-07 temperature_c=38.4 1796630400000000000
sensor_readings,site=plant-a,device_id=pump-07 temperature_c=38.8 1796630460000000000
sensor_readings,site=plant-a,device_id=pump-08 temperature_c=36.5 1796630400000000000
```

Save the lines to `batch.lp`. Send via `/api/v2/write` with `org`, `bucket`, `precision=ns`, and a test token. Record the HTTP status, response body, and response time. For a valid batch in OSS 2.x, expect `204 No Content`.

### Step 2 — Check Queryability Immediately After ACK

Query `sensor_readings` across a time range covering the timestamps above. Confirm all three points appear immediately after receiving `204`. Data may still reside in WAL/cache without a TSM snapshot yet; that does not invalidate the ACK.

### Step 3 — Observe WAL and Cache

Retrieve `engine-path`, bucket ID, and shard ID from runtime config. Observe the WAL directory before/after the batch and storage engine logs. Do not assume each HTTP request creates exactly one WAL file; a segment can hold many write/delete entries.

### Step 4 — Orderly Restart

Gracefully stop InfluxDB OSS 2.x, then restart it. Compare two settings in the test environment:

- `storage-wal-flush-on-shutdown: false`: remaining WAL can be replayed on startup.
- `storage-wal-flush-on-shutdown: true`: shutdown snapshots/flushes the WAL to TSM before exiting.

After restart, query the three points again and verify the data is intact. Record startup time and replay/snapshot logs.

### Step 5 — Simulate a Crash After ACK

Only in a disposable test instance, send a batch and wait for `204`, then simulate a process crash before the snapshot finishes. Restart and re-query. The goal is to observe WAL replay recovering ACKed points. Never simulate power loss on a machine holding important data.

### Step 6 — Simulate Timeout and Retry

Simulate the client losing the response after the server accepted the request. Resend the exact lines in `batch.lp` with the same measurement, tag set, field set, and timestamps. Verify point identity does not multiply into new points; InfluxDB 1.x/2.x merge field sets and matching field names receive the newer write's value. Try changing the timestamp on retry and observe that it becomes a separate point.

### Step 7 — Simulate Partial Write in OSS 2.x

In a separate test measurement, send a batch containing one line with a field type conflict. Read the HTTP status and body; identify which point was rejected and which valid points were written. Fix the bad line and resend only what is needed. Do not conclude the whole batch rolled back merely from a `422` response.

### Step 8 — Answer Questions

1. Why does `204` not require a TSM snapshot to be complete?
2. If the server already fsynced but the client timed out before receiving the response, what is the client-side outcome?
3. Why must retries preserve the original timestamp and tag set?
4. How does `wal-fsync-delay` help reduce contention and how does it affect write latency?
5. How does `storage-wal-flush-on-shutdown` differ from post-crash WAL replay?
6. Why must WAL segments never be deleted manually after a failed restart?

## 18. Operations and Design Checklist

- [ ] Confirm the exact InfluxDB OSS 1.x/2.x product and exact `data`/`wal` paths.
- [ ] Confirm `wal-fsync-delay` (1.x) or `storage-wal-fsync-delay` (2.x) aligns with durability and write latency requirements.
- [ ] Ensure the storage layer enforces fsync/flush properly; use disks/controllers with power-loss protection if high durability is required.
- [ ] Treat writes as successful only after checking the response; read the body on partial writes or schema errors.
- [ ] On client timeout, treat as an indeterminate outcome; retry with the same timestamp and point identity.
- [ ] Monitor WAL growth, cache pressure, write rejections, snapshot lag, and compaction backlog.
- [ ] Understand `storage-wal-flush-on-shutdown` (2.x) is a graceful shutdown option, not a replacement for post-crash WAL replay.
- [ ] After restart, check replay logs and query ACKed data before concluding data loss.
- [ ] Back up with official tools and test restores periodically; preserve WAL/TSM during incident investigation.
- [ ] Never manually delete or edit WAL, TSM, tombstone, TSI, or series files while the server is running.

## 19. Configuration and File Layout Differences Between 1.x and 2.x

### 19.1. Different Configuration Names

| Purpose | InfluxDB 1.x | InfluxDB 2.x |
| --- | --- | --- |
| Engine data directory | `[data].dir` | `engine-path` |
| WAL directory | `[data].wal-dir` | `engine-path/wal` |
| Delay before WAL fsync | `wal-fsync-delay` | `storage-wal-fsync-delay` |
| Flush WAL on graceful shutdown | Check running 1.x version options | `storage-wal-flush-on-shutdown` (2.7.12+) |
| Concurrent WAL writes | Varies across releases | `storage-wal-max-concurrent-writes` |
| Max wait when WAL write is queued | Varies across releases | `storage-wal-max-write-delay` |
| Cache max | `cache-max-memory-size` | `storage-cache-max-memory-size` |
| Cache snapshot threshold | `cache-snapshot-memory-size` | `storage-cache-snapshot-memory-size` |
| Snapshot when shard is cold | `cache-snapshot-write-cold-duration` | `storage-cache-snapshot-write-cold-duration` |
| Full compaction when cold | `compact-full-write-cold-duration` | `storage-compact-full-write-cold-duration` |
| Index type (1.x) | `index-version = "inmem"` or `"tsi1"` | TSI managed in 2.x storage engine |

In 2.x, runtime configuration can be viewed via `influx server-config` or the `/api/v2/config` API with appropriate permissions. In 1.x, `influxd config` displays default configuration and `influxdb.conf` can override it. Verify startup flags and environment variables because they can override the config file.

Not all WAL options share the same name or semantics across every 1.x/2.x release. In particular, `storage-wal-flush-on-shutdown` only exists from OSS 2.7.12 onward; do not add it to a 1.x config file or an older 2.x release if the binary does not support it.

### 19.2. InfluxDB 1.x File Layout

Paths depend on OS and configuration. For typical Linux package installations, you can expect:

```text
/var/lib/influxdb/
├── data/
│   └── <database>/
│       └── <retention-policy>/
│           └── <shard-id>/
│               ├── *.tsm
│               ├── *.tombstone
│               └── index/
└── wal/
    └── <database>/
        └── <retention-policy>/
            └── <shard-id>/
                └── *.wal
```

### 19.3. InfluxDB 2.x File Layout

In OSS 2.x, the engine path contains `data` and `wal`; bucket IDs and shard IDs form directory levels. Non-time-series metadata is stored separately:

```text
~/.influxdbv2/
├── engine/
│   ├── data/
│   │   └── <bucket-id>/
│   │       └── autogen/
│   │           └── <shard-id>/
│   │               ├── *.tsm
│   │               ├── *.tombstone
│   │               └── index/
│   └── wal/
│       └── <bucket-id>/
│           └── autogen/
│               └── <shard-id>/
│                   └── *.wal
├── influxd.bolt
└── influxd.sqlite
```

Actual paths vary by binary installation, package, Docker, Kubernetes, and Windows. For example, Windows defaults typically reside under `%USERPROFILE%\\.influxdbv2\\engine`; Docker images may use `/var/lib/influxdb2/engine`. Always obtain the engine path from runtime configuration rather than assuming a path.

### 19.4. Do Not Manipulate Storage Files Directly While the Server Is Running

TSM, WAL, tombstones, TSI, and series files maintain consistency relationships with each other. Do not manually delete, rename, move, or edit files inside `data/` or `wal/` while InfluxDB is running. Filesystem operations outside the engine can cause data loss, index corruption, or unopenable shards.

When inspecting structure, use official inspect tools. When rebuilding TSI, follow proper stop/flush procedures and version-specific instructions; never delete `index/` or `_series/` without a backup and recovery plan.

## 20. Official Verification References

1. [InfluxDB 1 OSS — TSM storage engine](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/): WAL, cache, TSM file format, compression, compaction, updates/deletes, and query path.
2. [InfluxDB 2 OSS — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/): write path, fsync, cache, TSM, and TSI.
3. [InfluxDB 2 OSS — Shards and shard groups](https://docs.influxdata.com/influxdb/v2/reference/internals/shards/): shard group duration, lifecycle, compaction levels, and retention enforcement.
4. [InfluxDB 1 OSS — TSI details](https://docs.influxdata.com/influxdb/v1/concepts/tsi-details/): index partitions, LogFile, IndexFile, SeriesFile, and compaction.
5. [InfluxDB 1 OSS — Configure](https://docs.influxdata.com/influxdb/v1/administration/config/): `index-version`, WAL, and data engine parameters.
6. [InfluxDB 2 OSS — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/): cache, snapshots, compaction throughput, and configuration limits.
7. [InfluxDB 2 OSS — File system layout](https://docs.influxdata.com/influxdb/v2/reference/internals/file-system-layout/): engine path, data, WAL, BoltDB, SQLite, and bucket/shard directories.
8. [InfluxDB 2 OSS — influxd inspect](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/inspect/): report, dump, verify, and build TSI.
9. [InfluxDB 2 OSS — Verify TSM](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/inspect/verify-tsm/): verifying integrity of TSM files.
10. [InfluxDB 2 OSS — Build TSI](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/inspect/build-tsi/): rebuilding TSI and series files from TSM/WAL.
11. [InfluxDB 1 OSS — WAL and TSM storage engine](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/): WAL segments, fsync, cache replay, snapshots, and TSM lifecycle.
12. [InfluxDB 1 OSS — WAL configuration](https://docs.influxdata.com/influxdb/v1/administration/config/): `wal-dir` and `wal-fsync-delay`.
13. [InfluxDB 2 OSS — WAL configuration](https://docs.influxdata.com/influxdb/v2/reference/config-options/): `storage-wal-fsync-delay`, `storage-wal-flush-on-shutdown`, and WAL write limits.
14. [InfluxDB 2 OSS — Troubleshoot write requests](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/): `204`, `422` responses, partial writes, and retry handling.
15. [InfluxDB 2 OSS — Line protocol and duplicate points](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/): point identity and merging field sets when retrying with the same timestamp/tag set.
16. [InfluxDB 3 Enterprise glossary — TSM](https://docs.influxdata.com/influxdb3/enterprise/reference/glossary/): TSM is the storage format of InfluxDB 1.x/2.x and has been replaced by IOx in InfluxDB 3.

**Takeaway:** In InfluxDB OSS 1.x/2.x, writes are acknowledged after WAL fsync and cache update; there is no need to wait for TSM compaction. If a crash occurs after ACK but before snapshot, startup replays the WAL to rebuild the cache. If a client times out after the server fsynced, retry with the same measurement, tag set, and timestamp to avoid creating a new logical point. The WAL is only reclaimed once data has been safely snapshotted; never manually delete segments. `wal-fsync-delay`/`storage-wal-fsync-delay` affects fsync batching and ACK latency; `storage-wal-flush-on-shutdown` only affects graceful shutdown. InfluxDB Cloud (TSM) and InfluxDB 3 have different semantics/storage engines; do not apply OSS 1.x/2.x conclusions verbatim.