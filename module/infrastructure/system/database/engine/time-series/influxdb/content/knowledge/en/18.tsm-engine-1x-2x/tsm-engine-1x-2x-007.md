# Read Path, Iterators, and Combining Cache with TSM Data

## Objective: Understand How a Query Travels from the Index to Data Points

In InfluxDB, a read query does not necessarily fetch all data from a single file. The same series may have data in the TSM engine's cache, in one or more flushed TSM files, and TSM files may hold overlapping time ranges due to late writes or multiple snapshots. The storage engine must select the right shards, locate the right series and blocks, read data from relevant sources, merge them by time rules, and handle overwritten or deleted records.

That read path can be understood through four questions:

1. **Where to read?** Which shards, measurements/series, fields, and time range does the query need?
2. **How to locate data?** How do the series index and TSM file indexes skip irrelevant files/blocks?
3. **How to merge sources?** How are cache, cache snapshots, and multiple TSM readers passed through iterators to produce a stream of data points?
4. **How to ensure correct results?** How are duplicate records, overwrites, tombstones, and chronological ordering handled?

This article belongs to the **TSM Engine (1.x/2.x)** chapter of the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module. Content focuses on the TSM storage engine used in InfluxDB OSS 1.x and InfluxDB OSS 2.x. InfluxDB 3 replaced TSM with the IOx storage engine; do not apply the cache/TSM iterator model in this article to InfluxDB 3.

After this lesson, you can:

- Trace the read flow from QueryExecutor to shards, indexes, TSM readers, and emitters.
- Distinguish WAL, cache, cache snapshot, and TSM files.
- Explain the roles of series index/TSI and internal indexes inside TSM files.
- Understand why the same series can be read from the cache and multiple TSM files.
- Distinguish `MergeIterator` from `SortedMergeIterator` in the InfluxQL query engine.
- Explain how duplicate points, newer writes, and tombstones are handled.
- Diagnose common issues related to cache, TSM files, compaction, and queries.

## 1. Version Scope and Terminology

### 1.1. Which Generations Use TSM?

| Generation | User Model | Storage Engine Covered in This Article |
|---|---|---|
| InfluxDB 1.x OSS | Database, retention policy, measurement, shard group | TSM1; InfluxQL is the primary query language |
| InfluxDB 2.x OSS | Organization, bucket, measurement; InfluxQL compatibility via DBRP mapping | Still uses TSM; Flux is the default query language |
| InfluxDB 3.x | Database/table, SQL and InfluxQL depending on edition | IOx, no longer TSM |

TSM was introduced in the InfluxDB 0.9.5 line and became the supported storage engine from 0.11 onward, including the entire 1.x branch. InfluxDB OSS 2.x continues using the TSM storage engine. Endpoint names, the database/bucket model, and the query language layer changed between 1.x and 2.x, yet WAL, cache, TSM files, shards, and compaction remain the foundation of the storage path.

### 1.2. Components to Distinguish

| Component | Role |
|---|---|
| Shard | Data unit for a time interval; each shard has its own storage engine |
| WAL (Write Ahead Log) | Durably records writes/deletes for recovery after restarts |
| Cache | In-RAM data corresponding to writes not yet snapshotted into TSM |
| Cache snapshot | Snapshot of the cache currently being flushed to TSM; remains queryable during flush |
| TSM file | Read-only data file sorted and compressed by series/field and time |
| Series index / TSI | Finds measurements, tags, and series keys matching query predicates |
| TSM index | Finds blocks inside a TSM file by series key and time interval |
| FileStore | Manages the set of TSM files currently used by a shard |
| Compactor | Snapshots and merges data to create easier-to-read TSM files |
| Iterator | Data-point processing interface/chain used by storage and query engines to read, merge, sort, or aggregate |
| Emitter | Reads from iterators and packages points into client-facing results |

The WAL and cache are often referred to together as "unflushed data," but they are not the same object. The WAL is an on-disk log for durability and replay; the cache is an in-RAM data structure serving queries and snapshots. The query runtime reads the cache alongside TSM files, rather than scanning WAL segments directly as a normal query source.

## 2. Big Picture of the Read Path

An InfluxQL query passes through major steps:

```mermaid
flowchart TD
    A["Client sends InfluxQL SELECT"] --> B["Tokenizer and parser build AST"]
    B --> C["QueryExecutor"]
    C --> D["Select shards with time range overlapping WHERE"]
    D --> E["Index locates matching series keys"]
    E --> F["Create iterators per field and shard"]
    F --> G["Storage engine reads sources"]
    G --> H["Cache / cache snapshot"]
    G --> I["TSM index locates blocks"]
    I --> J["TSM reader reads and decompresses blocks"]
    H --> K["Merge / sorted merge iterator"]
    J --> K
    K --> L["Aggregate, selector, fill, limit iterators..."]
    L --> M["Emitter packages points and returns results"]
```

This is a conceptual diagram for learning the read path. A specific version may combine or optimize steps, construct iterators at multiple levels (shard group, shard, engine), or use data-type-specialized cursors. Do not interpret the diagram as a fixed function call graph for every query.

### 2.1. QueryExecutor Selects Shards Before Reading Blocks

In InfluxDB 1.x, data is divided into shard groups by time and retention policy. Each shard group covers a time interval; shards in the group have their own storage engine. A query with a WHERE time clause only needs to examine shards whose intervals overlap the query window.

In InfluxDB 2.x, users work with buckets. At the storage layer, data is still divided into shards by time. InfluxQL compatibility uses DBRP mapping to map a query's database/retention policy to the corresponding bucket; that mapping is a query compatibility layer, not a different TSM index.

Example querying one hour of data:

```sql
SELECT "usage_system"
FROM "telegraf"."autogen"."cpu"
WHERE
    "host" = 'edge-01'
    AND time >= '2026-12-07T08:00:00Z'
    AND time <  '2026-12-07T09:00:00Z'
ORDER BY time ASC
LIMIT 1000;
```

The query does not need to open every shard in the database. The engine selects shards overlapping 08:00–09:00 UTC, then looks up relevant series and blocks. Explicit time conditions both bound logical data and let the engine eliminate unnecessary shards and blocks.

### 2.2. Iterators Are Constructed at Multiple Levels

In the InfluxQL query engine, an IteratorCreator interface can build iterators at levels such as Shards, Shard, and Engine. IteratorOptions carries information about selected fields, time range, and dimensions so each level can decide how to read efficiently.

Example:

- The shard group level coordinates relevant shards.
- The shard level creates iterators for fields in that shard.
- The engine level reads cache/TSM data and returns typed iterators.
- The query engine wraps source iterators with aggregate, transform, fill, or limit iterators.

Because iterators compose across levels, the engine can apply suitable optimizations. In some cases, it can compute COUNT at the shard level and sum shard results rather than passing every raw point upward.

## 3. Two Index Layers: Finding Series and Finding Blocks

A key aspect of the read path is that **the series index and TSM index solve two different problems**.

### 3.1. Series Key Identifies One Field in One Series

In the TSM storage engine, data keys are typically built from:

```text
measurement + tag set + field key
```

Example:

```text
cpu,host=edge-01,region=ap-southeast usage_system
```

This is the key for field usage_system of series cpu with tag set host=edge-01,region=ap-southeast. A line protocol point can contain multiple fields, but TSM organizes values per field key to read individual value streams by time separately.

Do not confuse:

- **Point identity** in line protocol: measurement + tag set + timestamp; field sets can be merged when writing duplicate points.
- **TSM series key**: measurement + tag set + field key; this is the key to locate a field's value sequence inside TSM.

### 3.2. Series Index / TSI Selects the Matching Series Set

The series index helps answer:

1. Which measurements, tag keys, tag values, and fields exist?
2. Given a measurement and tag/field predicates, which series keys match?

InfluxDB can use an in-memory index or TSI (Time Series Index) depending on configuration and version. TSI stores series information in on-disk structures and leverages the OS page cache; the goal is to avoid scanning all series in RAM when cardinality is large.

Predicate example:

```sql
SELECT "usage_system"
FROM "cpu"
WHERE
    "host" = 'edge-01'
    AND "region" = 'ap-southeast'
    AND time >= '2026-12-07T08:00:00Z'
    AND time <  '2026-12-07T09:00:00Z';
```

The series index uses measurement cpu and tag filters to narrow series keys. Field usage_system identifies the field stream to read. The time predicate narrows shards and blocks by time.

Tag filters help because tags live in the series index. Field value comparisons like usage_system > 80 must read field value blocks to evaluate; field keys identify the field stream to read without turning field values into tag-index lookups. Avoid turning continuously varying measured values into tags just to filter; high cardinality enlarges the index and raises series-selection costs.

### 3.3. TSM Index Locates Blocks Inside Each File

Each TSM file has its own index. Index entries are sorted by key and time, providing:

- Series key (measurement, tag set, field key).
- Block data type (float, integer, boolean, or string).
- Number of blocks for that key in the file.
- Minimum and maximum time of each block.
- Block offset within the file and block size.

Using min/max time, the engine can skip blocks that do not overlap the query range. Using offset/size, the engine knows where to read and how much I/O is required. The TSM index does not need to decompress entire blocks to decide whether a block is relevant.

Index entries are sorted by key then by time. Readers can binary-search each TSM index to find entries for a series key, then inspect min/max time to select blocks. Once chosen, blocks are read from the blocks region, verified with CRC32, decompressed for timestamps/values, and scanned for points in the query window. If multiple files have overlapping blocks, the engine processes entries in proper order so newer writes take precedence on duplicate points.

### 3.4. How Is a TSM File Organized?

A TSM file has four main regions:

| Region | Contents | Purpose |
|---|---|---|
| Header | Magic number and version | Identify file format |
| Blocks | Data blocks with CRC32 | Store encoded/compressed timestamps and values |
| Index | Keys and block metadata | Locate blocks by key and time range |
| Footer | Index start position | Allow readers to locate the index at end of file |

TSM files are read-only and memory-mapped. Blocks store timestamps and values separately so suitable encoders can be chosen per data type. Depending on field type and data shape, timestamps can use delta encoding, scaling, run-length, or Simple8b; floats can use XOR encoding; integers can use ZigZag/Simple8b; booleans can be bit-packed; strings use Snappy.

There is no need to load the entire TSM file into RAM to query one field over a short interval. Readers check index entries first, identify blocks overlapping the time range, read those blocks, and decompress only what is needed.

## 4. Cache and TSM Both Participate in a Query

### 4.1. WAL Is Not the Cache

When receiving a write:

1. InfluxDB appends data to the WAL to ensure recoverability.
2. Data is durably written to disk per the WAL/fsync mechanism.
3. The storage engine updates the in-RAM cache.
4. The write is acknowledged once the engine's durability condition completes.

The cache organizes data by measurement + tag set + field key; each field holds a time-ordered value sequence. Data in the cache is not compressed like on-disk TSM blocks.

The WAL rebuilds the cache after restarts by replaying WAL segments. While the server is running, storage engine queries read from the cache and TSM files. Reading the WAL directly is not part of a normal SELECT read path.

### 4.2. Cache Snapshots Remain Queryable During Flush

When the cache hits its snapshot threshold or satisfies the idle cold duration, the compactor writes the cache to a TSM file. During the flush:

- The cache snapshot is retained so queries can keep reading it.
- The new TSM file is written, verified, and installed in FileStore.
- Once data is safely persisted in TSM, the corresponding WAL segments can be truncated and the corresponding cache freed.

Thus there is no data gap merely because a cache snapshot is underway. Queries can merge data from the active cache, cache snapshot, and TSM files managed by FileStore.

FileStore installs new TSM files atomically and drops references to old files once no longer in use. This is another reason never to touch TSM files directly in the data directory while the server is running.

### 4.3. Queries Use a Point-in-Time Snapshot of the Cache

When a query starts, the storage engine creates a stable snapshot/view of the cache for the query to process. New writes arriving while the query runs do not retroactively mutate data consumed by the query's iterators. This prevents a query stream from seeing cache changes mid-flight.

This is a storage-engine input stabilization mechanism, not a cross-shard, cross-metadata, cluster-wide transactional snapshot guarantee. Its purpose is giving query iterators a consistent cache dataset during execution.

### 4.4. Example of the Same Series Spanning Cache and TSM

Suppose field temperature_c of sensor-01 already has data up to 08:10 in a TSM file. Later, new writes enter the cache:

| Source | time | temperature_c |
|---|---|---:|
| TSM file A | 08:08 | 25.9 |
| TSM file A | 08:09 | 26.0 |
| TSM file A | 08:10 | 26.1 |
| Cache | 08:11 | 26.3 |
| Cache | 08:12 | 26.4 |

A query for 08:08–08:12 needs results from both TSM and cache. The engine does not pick one source and ignore the other; it creates iterators for the relevant sources and merges points according to read rules.

```text
TSM reader:   08:08 -> 25.9, 08:09 -> 26.0, 08:10 -> 26.1
Cache reader:                                  08:11 -> 26.3, 08:12 -> 26.4
Merged stream: 08:08 -> 25.9, 08:09 -> 26.0, 08:10 -> 26.1,
               08:11 -> 26.3, 08:12 -> 26.4
```

When two sources contain the same series key and timestamp, the engine must resolve duplicates per InfluxDB write/overwrite semantics. It cannot simply concatenate two lists because the result could contain two values for the same field at the same timestamp.

## 5. Iterators: How the Query Engine Consumes Data Points

### 5.1. An Iterator Is a Sequential Read Interface

In the InfluxQL query engine, an iterator provides a sequential interface to fetch points by data type. Conceptual example:

```go
type FloatIterator interface {
    Next() (*FloatPoint, error)
}
```

This is an illustrative interface snippet from the InfluxQL iterator architecture, not application code to run. Next() returns the next point or ends the stream. Source iterators can read from shards/engines; outer wrapping iterators can sort, merge, aggregate, transform, or limit data.

Class and interface names in this section describe the **InfluxQL** query engine. InfluxDB 2.x uses Flux as its default query language; Flux has its own compiler, transformations, and execution pipeline. Both query languages pull data from the TSM storage engine, but do not assume Flux creates the exact InfluxQL-named MergeIterator or SortedMergeIterator classes.

### 5.2. Iterators Compose into a Pipeline

A query such as:

```sql
SELECT MEAN("usage_system")
FROM "cpu"
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY time(10m), "host";
```

can be implemented as a conceptual pipeline:

1. Source iterators read usage_system points for each shard/series.
2. Merge iterators combine matching sources.
3. Time-grouping iterators assign points to 10-minute buckets and group by host.
4. Mean/reduce iterators compute the average for each bucket.
5. Emitter consumes results and packages them into series/rows returned to the client.

The query engine can wrap storage iterators in a MeanIterator. For more complex aggregates, iterators can collect points within a window before computing. Iterator layers compose to avoid loading the entire result into one giant array.

### 5.3. MergeIterator and SortedMergeIterator Differ

This is an important distinction when reading InfluxQL query plans:

| Iterator | Ordering Guarantee | Benefit | Suitable Use Case |
|---|---|---|---|
| `MergeIterator` | Guarantees all points of one time window are emitted before moving to the next window; no ordering guarantee within the same window | Lower overhead | Time-windowed aggregates not requiring globally sorted raw points |
| `SortedMergeIterator` | Guarantees every point is emitted in chronological order | Explicit raw ordering | Queries returning raw data needing ORDER BY time |

SortedMergeIterator must maintain chronological ordering across source iterators, typically incurring extra work compared to merges that do not require ordering within a window. For aggregates, the engine can consume partially unordered inputs if the aggregate iterator still produces outputs ordered by bucket.

Some functions like MEDIAN() and PERCENTILE() require ordered input for accurate computation. The query engine can request source iterators with appropriate ordering for those functions.

### 5.4. Common Wrapping Iterators

| Iterator | Function |
|---|---|
| Merge / Sorted Merge | Combine multiple iterator streams |
| Limit Iterator | Apply per-group limits and offsets |
| Fill Iterator | Fill missing intervals per fill policy |
| Buffered Iterator | Allow peeking/pushing back points; supports look-ahead for windows |
| Reduce Iterator | Reduce each point in a window into an aggregate result |
| Reduce Slice Iterator | Collect all points in a window before passing to reducer function |
| Transform Iterator | Apply per-point transformations, e.g., arithmetic expressions |
| Dedupe Iterator | Deduplicate points in applicable query cases |

Not every query creates all of the iterators above. The query engine selects structures matching SELECT, fields, grouping, functions, sort order, and result limits.

### 5.5. Iterators and Emitter

Iterators operate on typed points. The emitter consumes iterators and formats points into the structured response received by the client, including measurement/series names, tags, timestamps, and field values.

Some selectors such as FIRST(), LAST(), MIN(), and MAX() need to return auxiliary tags/fields from the exact selected point. The query engine can carry auxiliary fields alongside points during processing and extract them when the emitter constructs output.

### 5.6. Flux in InfluxDB 2.x and Its Boundary with TSM

In InfluxDB 2.x, a Flux query typically starts with a bucket, bounds the time range, and filters measurement/field/tags:

```flux
from(bucket: "factory_metrics")
    |> range(
        start: 2026-12-07T08:00:00Z,
        stop: 2026-12-07T09:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.device == "sensor-01"
    )
    |> sort(columns: ["_time"])
```

Flux represents results as a stream of tables and executes filters/sorts/aggregates via Flux transformations. At the storage layer, InfluxDB 2.x still must select shards/series and read TSM blocks along with cache data. Thus understanding cache, TSM index, shards, and compaction still helps diagnose Flux queries; however, InfluxQL iterator names and MergeIterator rules do not directly describe Flux execution plans.

In InfluxDB 1.x, the Flux endpoint is not enabled by default in all installations; availability depends on version and configuration. In 1.x, InfluxQL is the standard query path described by this article's internal iterator section.

## 6. Merging Duplicate Points and Overwrites

### 6.1. Duplicate Points Are Not Always Two Independent Rows

According to InfluxDB 1.x/2.x line protocol, a point is identified by measurement, tag set, and timestamp. When writing a new point with the same measurement, tag set, and timestamp:

- The new point's field set is merged with the old field set.
- Field keys present only in the new point are added.
- If the same field key appears in both, the newer write's value replaces the old value.

Example:

```text
Old write:
environment,device=sensor-01 temperature_c=26.1,humidity_pct=60.0 1796631000000000000

New write, same measurement/tag set/timestamp:
environment,device=sensor-01 temperature_c=26.4 1796631000000000000

Logical point after merge:
environment,device=sensor-01 temperature_c=26.4,humidity_pct=60.0
```

Field humidity_pct remains because the new write did not delete that field. Field temperature_c takes the newer value. These are the duplicate point semantics of InfluxDB 1.x/2.x; do not apply this overwrite rule to InfluxDB 3 Core, where current docs warn that duplicate overwrites are non-deterministic.

### 6.2. The Same Timestamp Can Exist in Multiple Physical Sources

Suppose a point was flushed to TSM file A. Later, another write arrives with the same series and timestamp and lands in the cache. A query may encounter:

| Source | series key | time | value |
|---|---|---|---:|
| TSM A | cpu,host=edge-01 usage_system | 08:10 | 12.5 |
| Cache | cpu,host=edge-01 usage_system | 08:10 | 13.2 |

The engine must merge records by write precedence so results reflect only the effective value for that field, rather than returning two independent logical points. If two TSM files have overlapping time blocks, readers/iterators must likewise apply proper precedence.

"Newer write" here refers to InfluxDB's update/ingestion order for the same point identity, not that a larger timestamp overwrites a smaller timestamp. Two different timestamps are two distinct data points.

### 6.3. Why Do Late Writes Matter?

Data can arrive late: a collector resends a 08:10 point after data up to 08:15 has already flushed. An old timestamp does not make a point disappear. If the point shares series and timestamp with an existing point, duplicate point semantics govern which fields merge/overwrite. If the timestamp differs, it is a distinct point, and queries must place it in proper chronological order when returning raw data.

This is why you cannot assume the cache always holds timestamps newer than all TSM files. The cache usually holds recently written data, yet backfill/late arrivals can put past timestamps into the cache.

## 7. Tombstones and Deleted Data

Deletes do not necessarily rewrite an entire TSM file immediately to physically remove blocks. In the TSM engine:

1. Deletes are recorded in the WAL.
2. The cache removes matching entries.
3. FileStore writes tombstones for TSM files containing deleted data.
4. Readers/query path skip blocks or values covered by tombstones.
5. Later compaction can remove deleted data from new TSM files.

Tombstones prevent queries from returning deleted data while old files remain on disk. Thus disk usage may not drop immediately after a delete; physical space is reclaimed only once appropriate compaction completes.

When investigating a query returning missing results, check both time/tag/field predicates and delete/tombstone status. Never manually delete TSM files to "fix" a query result; doing so can break FileStore and shard consistency.

## 8. How Does Compaction Improve the Read Path?

TSM files are created from cache snapshots and subsequently compacted across multiple levels. Compaction not only compresses data but also lowers read overhead:

| Operation | Impact on Read Path |
|---|---|
| Snapshot | Moves cache/WAL to TSM files to free corresponding cache and WAL |
| Level compaction | Merges small TSM files into larger ones; reduces files to open/check |
| Index optimization | Distributes series/indexes more efficiently across files; reduces duplicate indexes and makes a series' data more contiguous |
| Full compaction | Produces a better-optimized set of TSM files while removing tombstoned data when possible |

If a shard has too many small TSM files, queries may have to inspect many indexes and create many readers/cursors. Compaction merges files, improves locality and compression, and makes the read path less fragmented.

Compaction consumes CPU, RAM, and disk I/O. When the system experiences both heavy ingestion and heavy queries, inspect compaction logs/metrics and I/O levels instead of concluding all slow queries are caused by iterators.

## 9. Practice: Reading Data from Cache and TSM

### 9.1. Preparing Sample Data

Suppose database telemetry has retention policy autogen, measurement environment, tag device, field temperature_c.

Sample points:

```text
environment,device=sensor-01 temperature_c=25.8 1796630880000000000
environment,device=sensor-01 temperature_c=25.9 1796630940000000000
environment,device=sensor-01 temperature_c=26.0 1796631000000000000
environment,device=sensor-02 temperature_c=27.1 1796630880000000000
environment,device=sensor-02 temperature_c=27.3 1796630940000000000
```

This is illustrative line protocol. In a real system, data may span multiple shards depending on retention policy and shard group duration.

### 9.2. Reading Raw Points for One Series

```sql
SELECT "temperature_c"
FROM "telemetry"."autogen"."environment"
WHERE
    "device" = 'sensor-01'
    AND time >= '2026-12-07T08:00:00Z'
    AND time <  '2026-12-07T09:00:00Z'
ORDER BY time ASC;
```

Conceptual read path:

1. QueryExecutor identifies shards whose intervals overlap 08:00–09:00.
2. Series index locates keys for environment and tag device=sensor-01.
3. Engine creates iterators for field temperature_c in each shard.
4. TSM index locates blocks covering the time range; cache iterator supplies unflushed points.
5. Sorted merge produces an ascending timestamp sequence for raw results.
6. Emitter packages points and returns them to the client.

### 9.3. Reading Windowed Aggregates

```sql
SELECT MEAN("temperature_c")
FROM "telemetry"."autogen"."environment"
WHERE
    time >= '2026-12-07T08:00:00Z'
    AND time <  '2026-12-07T09:00:00Z'
GROUP BY time(10m), "device"
fill(null);
```

The query needs points in each 10-minute window and produces one mean value per device/window. The engine can use a merge iterator that does not guarantee ordering within the same window if the aggregate only needs all window points before advancing to the next window. Aggregate results are still emitted in bucket order.

Do not confuse a source iterator not sorting every point inside a window with the final query result being unordered. An aggregate iterator can produce window-ordered output even from globally unordered point inputs.

### 9.4. InfluxDB 2.x Using InfluxQL Compatibility

In InfluxDB 2.x, buckets are the storage unit and default queries typically use Flux. When using InfluxQL compatibility, the database/retention policy in the query must map to a bucket via DBRP mapping. Example query format:

```sql
SELECT "temperature_c"
FROM "telemetry"."autogen"."environment"
WHERE
    "device" = 'sensor-01'
    AND time >= '2026-12-07T08:00:00Z'
    AND time <  '2026-12-07T09:00:00Z'
ORDER BY time ASC;
```

DBRP mapping helps InfluxQL locate the right bucket; it does not alter the TSM storage principle of reading cache and TSM files. If a query finds no data, verify mapping, bucket, time interval, and tag filters before suspecting TSM files.

## 10. Optimizing Queries Based on the Read Path

### 10.1. Bound the Time Range

Always specify an explicit WHERE time for operational queries. Time bounds help:

- Select fewer shards.
- Eliminate blocks whose min/max time do not overlap the query.
- Reduce points to merge and feed through aggregates.
- Reduce memory used by iterators/windows.

Avoid unbounded time queries on large measurements when the goal is viewing recent data.

### 10.2. Filter Selectively with Tags

Tag filters help the series index narrow the series set. Example:

```sql
SELECT "usage_system"
FROM "cpu"
WHERE
    "host" = 'edge-01'
    AND "region" = 'ap-southeast'
    AND time >= now() - 1h;
```

If a query only needs one host, specify the host explicitly. Omitting tag filters can require creating iterators for very many series. On the other hand, do not add tags with unique values per point; high cardinality bloats the index and makes series selection expensive.

### 10.3. Select Only Needed Fields

SELECT * queries often read more fields than required. Each field has its own series key/blocks in TSM. Selecting exact fields reduces the readers and blocks to decompress:

```sql
-- Better when dashboard only needs one field
SELECT "usage_system"
FROM "cpu"
WHERE time >= now() - 1h;

-- May read many unnecessary fields
SELECT *
FROM "cpu"
WHERE time >= now() - 1h;
```

### 10.4. Match Iterator Strategy to Need

- Raw points needing chronological order: the query engine needs an ordered read path, typically using sorted merge.
- Time-bucketed aggregates: the engine can use merges with relaxed ordering inside windows.
- Order-dependent aggregates (e.g., median/percentile in InfluxQL): require appropriately ordered inputs.
- Queries with LIMIT/OFFSET: limit iterators can stop reading early when conditions permit.

Do not force raw queries into aggregates just to be "faster"; doing so can discard data granularity. Choose queries matching the question being answered.

### 10.5. Monitor TSM File Count and Compaction

When queries become unusually slow:

- Check whether shards have many small TSM files.
- Check snapshot/level compaction/index optimization/full compaction logs.
- Observe disk I/O and CPU when queries coincide with compaction.
- Check whether cache grows steadily because ingestion outpaces snapshots.
- Verify no backfill/late writes are causing overlapping blocks for the same keys/times.

Never disable compaction just because it uses CPU. Compaction is part of the strategy to sustain read performance; find why compaction cannot keep up and balance resources.

## 11. Symptom-Based Diagnostics

| Symptom | Possible Cause | Inspection Method |
|---|---|---|
| Raw query slow over long time range | Many shards, series, and blocks to read | Narrow time range, add tag filters, inspect shard layout |
| Slow queries after ingest burst | Large cache or many new TSM files from snapshots | Monitor cache snapshots, WAL, and compaction |
| Aggregate queries fast but raw queries slow | Aggregates can use merges not requiring point ordering within windows | Compare raw point volume, series count, and sort requirements |
| Same series has multiple TSM readers | Series/blocks span multiple TSM files due to snapshots/compaction | Check file count and compaction status |
| Query returns newer value instead of old value at same timestamp | Duplicate point; field conflicts use newer write | Inspect line protocol, tag set, and timestamp |
| Query returns missing data after delete | Tombstones, filters, or time range excluding points | Verify query predicates and delete actions; never manually delete files |
| Disk does not shrink after delete | Tombstones hid data, but compaction has not physically removed it | Monitor compaction |
| Query still sees unflushed data after restart | Cache was recovered via WAL replay | Check WAL replay and cache recovery |
| Query does not see newly written data | Wrong database/RP or DBRP mapping, wrong time precision, wrong tags | Verify write target, mapping, and time range |
| Queries many series despite needing one host | Missing tag filter or wrong tag key | Check WHERE predicates and series index |
| SELECT * query heavier than single-field query | Multiple field series/blocks must be read | Select only needed fields |
| Raw results not in expected order | Query/iterator path did not request sorted output or client reordered | Use ORDER BY time ASC/DESC and check query language/endpoint |

## 12. Practice Exercises and Answers

### Exercise A — Identifying Data Sources to Read

A shard has:

- TSM file A containing sensor-01 data from 08:00 to 08:20.
- TSM file B containing sensor-01 data from 08:15 to 08:30.
- Cache containing writes from 08:29 to 08:32.

Which sources does a query for 08:18–08:31 need?

**Answer:** The query can need TSM A, TSM B, and the cache because all three sources have time ranges overlapping the query window. The engine must merge sources and resolve overlapping timestamps if any. It cannot read only the latest TSM file or only the cache.

### Exercise B — Distinguishing Two Index Layers

| Question | Answering Component |
|---|---|
| Which series have tag host=edge-01? | Series index/TSI |
| In a TSM file, which block contains field usage_system from 08:00 to 09:00? | TSM index |
| At what byte offset does the block start and what is its size? | TSM index entry |
| Where does a newly written unflushed point reside? | Cache |
| Where is data recovered from after a crash? | WAL replay to rebuild cache |

### Exercise C — Choosing an Iterator

| Requirement | Suitable Choice | Reason |
|---|---|---|
| Return all raw points in ascending timestamp order | `SortedMergeIterator` | Requires per-point ordering |
| Compute mean over 10-minute windows | `MergeIterator` can fit | Does not need ordering among points inside the same window |
| Compute median/percentile | Appropriately ordered iterator | Function requires ordered input |
| Fill empty intervals per fill policy | Fill Iterator | Generates points for missing intervals |
| Take only the first N points per group | Limit Iterator | Enforces limit |

### Exercise D — Explaining Duplicate Points

First write:

```text
cpu,host=edge-01 usage=12.5,temperature=41.0 1796631000000000000
```

Subsequent write with the same measurement, tag set, and timestamp:

```text
cpu,host=edge-01 usage=13.0 1796631000000000000
```

Logical result:

```text
cpu,host=edge-01 usage=13.0,temperature=41.0 1796631000000000000
```

Field usage receives the new value; temperature is preserved because the new write did not supply that field.

### Exercise E — Optimizing a Query

Original query:

```sql
SELECT *
FROM "cpu"
WHERE time >= now() - 30d;
```

Dashboard only needs usage_system for one host over 2 hours:

```sql
SELECT "usage_system"
FROM "cpu"
WHERE
    "host" = 'edge-01'
    AND time >= now() - 2h;
```

The revised query bounds shard/time range, narrows series via tag, and reads only the needed field.

## 13. Checklist for Investigating the TSM Read Path

- [ ] Identified version as InfluxDB 1.x or 2.x OSS TSM.
- [ ] Identified database/retention policy or bucket/DBRP mapping.
- [ ] Query has an explicit time range within retention.
- [ ] Identified measurement, tag set, and field keys to read.
- [ ] Distinguished series index/TSI from TSM file internal indexes.
- [ ] Checked count of shards and TSM files overlapping the query time range.
- [ ] Accounted for both active cache and cache snapshots when analyzing unflushed data.
- [ ] Do not treat the WAL as a normal runtime query source.
- [ ] Understood whether iterators need sorted merge or window-based merge.
- [ ] Checked duplicate point and field conflict rules.
- [ ] Considered tombstones if data was deleted while files await compaction.
- [ ] Checked compaction state and I/O if many small TSM files exist.
- [ ] Never manually delete or edit TSM/WAL files to fix queries.
- [ ] Do not apply these TSM semantics to InfluxDB 3 IOx.

## 14. Official Reference Documentation

1. [InfluxDB 1 OSS — In-memory indexing and the Time-Structured Merge Tree](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/) — storage engine components, WAL, cache, TSM structure, compaction, updates, deletes, and queries.
2. [InfluxDB OSS v2 — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/) — how InfluxDB 2.x writes WAL, updates cache, queries cache with TSM, and uses TSI.
3. [InfluxDB OSS v2 — File system layout](https://docs.influxdata.com/influxdb/v2/reference/internals/file-system-layout/) — engine path, data, WAL, bucket, and shard layout.
4. [InfluxQL — Query engine internals](https://github.com/influxdata/influxql) — QueryExecutor, IteratorCreator, MergeIterator, SortedMergeIterator, Fill/Limit/Reduce/Transform iterators, and ordering.
5. [InfluxDB 1 OSS — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — point identity and duplicate point merge rules.
6. [InfluxDB 2 OSS — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/) — field set union and field conflicts taking newer values in TSM generations.
7. [InfluxDB 1 OSS — TSI details](https://docs.influxdata.com/influxdb/v1/concepts/tsi-details/) — TSI iterators and merging/intersecting/differencing series IDs.

**Takeaway:** The TSM read path starts by selecting shards and series, then uses the TSM index to locate blocks by key/time. The storage engine merges data from cache and TSM files; the WAL mainly serves durability and cache recovery. Iterators turn multiple readers into point streams or aggregate results. SortedMergeIterator guarantees per-point ordering; MergeIterator can be faster when aggregates only require window-level grouping. Duplicate points, tombstones, and compaction are inseparable parts of explaining why a query returns current values and why deleted data can continue occupying physical space for a while.