# In-Memory Series Index and Time Series Index

> **Chapter:** TSM Engine (1.x/2.x). **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson explains how InfluxDB OSS 1.x/2.x indexes measurements, tags, and series to query time-series data. The focus is on differences between the in-memory index (`inmem`) and Time Series Index (`tsi1`), SeriesFile/Partition/LogFile/IndexFile structure, write and read flows, compaction, effects of series cardinality, configuration, conversion, and version-specific inspection tools.

## 1. Objectives and Scope

InfluxDB stores time-series values in TSM, but to locate the right data, the engine also needs to know which measurements exist, which tag keys/values belong to a measurement, and which series match query predicates. The metadata describing those relationships is managed by the **index**.

In early TSM-based InfluxDB releases, the index lived primarily in RAM. When measurement/tag combinations grew rapidly, the index could consume most of the memory and slow down startup. **Time Series Index (TSI)** was developed to store most of the index structure on disk, using memory-mapped files and the operating system's page cache to keep hot portions in RAM.

After this lesson, learners can:

1. Explain why an index is necessary for locating series by measurement and tags.
2. Distinguish the in-memory index `inmem` from the disk-backed index `tsi1`.
3. Distinguish the role of TSI from TSM, WAL, and data cache.
4. Describe SeriesFile, Index, Partition, LogFile, IndexFile, MANIFEST, and FileSet.
5. Trace the series creation flow on write and series selection flow on query.
6. Explain how TSI uses bitmaps/iterators to union, intersect, and subtract series ID sets.
7. Understand TSI compaction and tombstones, and distinguish them from TSM compaction.
8. Identify how cardinality, tag design, and working sets impact RAM, disk I/O, and query latency.
9. Know key operational differences between InfluxDB 1.x and OSS 2.x, including configuration and rebuild/inspect tools.

**Version scope:** this content focuses on the TSM storage engine and `inmem`/TSI indexes of InfluxDB OSS 1.x and 2.x. Configuration names, defaults, paths, and CLI commands may differ by version. InfluxDB 3 uses a different storage architecture (Parquet/object store in Core), so do not apply the `tsi1` model to InfluxDB 3.

## 2. Why Does InfluxDB Need a Series Index?

### 2.1. Point, Measurement, Tag Set, and Series Key

An InfluxDB point typically has:

- Measurement: measurement group name, e.g., `cpu`, `temperature`.
- Tag set: key/value pairs describing source or analytical dimensions, e.g., `host=api-01,region=hn`.
- Field key/value: measurement name and value, e.g., `usage_idle=96.2`.
- Timestamp: point timestamp.

Line protocol example:

~~~text
cpu,host=api-01,region=hn usage_idle=96.2,usage_user=3.8 1796619600000000000
cpu,host=api-02,region=sg usage_idle=91.5,usage_user=8.5 1796619600000000000
~~~

The measurement and tag set identify the series group; in TSM storage keys, the field key also participates in identifying the value stream to read. You can picture a field's series key as:

~~~text
cpu,host=api-01,region=hn,usage_idle
~~~

Points with the same series key but different timestamps belong to the same value stream. The index helps the engine find series IDs matching measurement/tag predicates before reading value blocks in TSM.

### 2.2. Cardinality Is the Count of Series Combinations

Series cardinality grows as combinations of measurement and tag set grow. For example, measurement `http_request` has tags `service`, `region`, `status`:

| Tag | Value Count |
| --- | ---: |
| service | 20 |
| region | 5 |
| status | 6 |

If every combination appears, theoretical cardinality can reach:

\[
20 \times 5 \times 6 = 600
\]

This is only a simple upper bound; correlated tags can make the actual combination count lower.

Note when comparing cardinality numbers across versions: the InfluxDB 1 glossary describes cardinality as combinations of database, measurement, tag set, and field key; the InfluxDB 2 FAQ typically interprets series cardinality by measurement and tag set. Meanwhile, the storage key for a field stream in TSM includes the field key. Therefore, when comparing figures or estimating with formulas, use the exact definition of the cardinality command/API in the running version; do not compare two numbers if their counting scopes differ.

If you add a nearly unique `request_id` tag per request, each request can create a new series. A system with millions of containers, processes, sessions, or request IDs can create very high cardinality even when points per series are small.

### 2.3. Which Questions Does the Index Answer?

The index supports metadata queries and data queries:

- Which measurements exist?
- Which tag keys belong to a measurement?
- Which tag values belong to a tag key?
- Which series belong to measurement `cpu`?
- Which series have `region=hn`?
- Which set of series satisfies both `region=hn` and `host=api-01`?

The index is not where all temperature, CPU, or byte counter values are stored. Values and timestamps live in TSM; the index helps locate the right series so the engine reads TSM efficiently.

### 2.4. Tags Are Indexed; Field Values Are Not Indexed Like Tags

In the TSM/InfluxQL model:

- Tag keys and tag values are indexed for filtering/grouping series.
- Field keys appear in metadata/storage series keys for field streams.
- Field values lack an inverted index like tag values; filtering by field value typically requires scanning points matching the measurement, series, and time range.

For example, `WHERE host='api-01'` can use the tag index to narrow down series. `WHERE usage_idle < 10` does not mean TSI built an index of every `usage_idle` value; the engine still must read candidate data within the time range to evaluate the field predicate.

## 3. In-Memory Index (inmem)

### 3.1. How It Works

The `inmem` index keeps series metadata structures in the InfluxDB process memory. The index is shared to look up measurements, tags, and series across shards. When a new series appears, the engine updates structures in RAM; when the process restarts, the index is rebuilt from stored data.

Characteristics:

- Looks up hot metadata directly from RAM.
- Does not need to read many index pages from disk for every tag filter.
- Memory grows with series count and related metadata.
- Startup index build time increases when cardinality is large.
- If RAM is insufficient, the process can experience memory pressure or be terminated by the OS.

### 3.2. Why Does Cardinality Cause RAM Pressure?

Every new series adds metadata needed for measurement/tag/series lookups. As series count rises, maps, sets, and relationship structures in RAM grow too. Point count alone does not dictate index size: a series with a single point still needs metadata so the engine can find it.

Example:

- 10 million points sharing one tag set create few series.
- 1 million points with 1 million different tag sets can create very many series.

Thus, two workloads with the same point count can have vastly different RAM consumption.

### 3.3. Limits Are Not One Fixed Number for Every Machine

InfluxDB 1 documentation cites 1–4 million series as a historical reference range for typical limits of the in-memory index, depending on hardware. This is not a hard threshold applying to every release or every machine.

InfluxDB 1.x also has the `max-series-per-database` setting; current configuration docs list a default of 1,000,000, and when exceeded, points creating new series are rejected. This value is a configuration guardrail, not an exact measurement of required RAM. Check the actual configuration and running version.

### 3.4. When Does inmem Still Make Sense?

`inmem` can be suitable for:

- Development, testing, or ephemeral environments.
- Small datasets with low and stable cardinality.
- Ample-RAM environments needing the index completely hot in memory.
- Legacy systems needing to preserve default behavior for compatibility.

For high-cardinality production workloads—especially when tags contain dynamic container/process IDs—the in-memory index can become a bottleneck. This is why TSI was introduced.

## 4. What Is Time Series Index (TSI)?

### 4.1. Moving Most of the Index from Heap to Disk

TSI is an index based on a **log-structured merge tree (LSM)** structure. Compacted portions of the index are written to immutable files on disk and accessed via memory mapping. The operating system manages the page cache to keep frequently used index pages in RAM; less-used pages can remain on disk.

TSI does not mean "uses zero RAM." Components like new index logs, bitmaps, active metadata, series ID result caches, and the page cache still use memory. The difference is that the entire index does not have to stay inside the process heap like the `inmem` model.

### 4.2. Key Benefits

- Reduces RAM dependence on total cardinality.
- Supports datasets with larger series counts than heap-only indexes.
- Reduces how much index must be rebuilt completely in RAM on startup.
- Keeps cold index data on disk while pulling hot portions into page cache.
- Supports looking up series by measurement/tags using sorted, memory-mapped file structures.

### 4.3. TSI Does Not Make Cardinality Free

TSI resolves the in-memory index limit, not the cost imposed by cardinality:

- More series still require storage space for metadata.
- Queries returning hundreds of thousands of series still must union ID sets and read corresponding data.
- Working sets larger than RAM can increase page faults and disk I/O.
- Many tag values and complex filters still consume CPU.
- Metadata queries like listing all series can produce huge results.

TSI should be viewed as a more scalable index organization, not a reason to put every unique ID into tags.

## 5. What Components Make Up TSI?

### 5.1. Conceptual Diagram

~~~mermaid
flowchart TB
    W[Point written] --> SF[Database-wide shared SeriesFile]
    SF --> SID[Series ID]
    SID --> IDX[Shard Index]
    IDX --> P[Hash-based Partition]
    P --> LF[LogFile: WAL + in-memory index]
    LF --> IF[Immutable, memory-mapped IndexFile]
    IF --> MF[MANIFEST: file list and order]
    MF --> FS[FileSet snapshot for readers]
    FS --> Q[Iterators / bitmaps to filter series]
    Q --> TSM[Read values and timestamps from TSM]
~~~

The diagram depicts two related parts with distinct responsibilities: TSI locates series; TSM stores values by series/time.

### 5.2. Index and Partition

- **Index:** holds the entire index dataset for one shard.
- **Partition:** divides a shard's index into smaller pieces; series are hashed to route into the corresponding partition.

Partitions shard index data by key, limiting the working scope of each piece and allowing log/index files to be managed per partition.

### 5.3. SeriesFile

SeriesFile stores the database-wide set of series keys and maps them to series IDs. Shards within the same database share the SeriesFile.

When a series key already exists, a write can look up the existing series ID. When a new series key appears, SeriesFile allocates a new ID. IDs allow indexes and bitmaps to operate on series sets without repeating full measurement/tag strings at every step.

SeriesFile is a separate component from each shard's index files. Do not confuse the database-wide shared SeriesFile with each shard's own Index dataset.

### 5.4. LogFile (.tsl)

LogFile receives new index changes. It has two sides:

- Log entries are written sequentially to disk like a write-ahead log.
- An in-memory index tracks new measurements, tag keys/values, series, and tombstones.

Entry types documented in TSI include:

- `AddSeries`
- `DeleteSeries`
- `DeleteMeasurement`
- `DeleteTagKey`
- `DeleteTagValue`

LogFile is the new-write layer (L0). Upon reaching the configured compaction threshold, InfluxDB creates a new active LogFile and compacts the old file into an IndexFile. Exact thresholds depend on version and configuration.

### 5.5. IndexFile (.tsi)

IndexFile is an immutable file built from a LogFile or by merging consecutive IndexFiles. Files are memory-mapped to access sorted data directly from disk.

TSI documentation describes main regions:

- **TagBlocks:** indexes tag values for a tag key.
- **MeasurementBlock:** indexes measurements and tag keys belonging to measurements.
- **Trailer:** offset info and HyperLogLog sketches for cardinality estimation.

IndexFile is not a TSM file containing value blocks. It is a metadata file serving series lookup.

### 5.6. MANIFEST

MANIFEST resides in the index directory and lists files belonging to the index along with the read order. Whenever compaction changes the file set, MANIFEST is updated.

If a file exists on disk but is not yet listed in MANIFEST, it may be a new index file currently undergoing compaction and not yet part of the official snapshot.

### 5.7. FileSet

FileSet is an in-memory snapshot of MANIFEST at a point in time. Readers use this snapshot to see a consistent index set while compaction may be replacing files.

FileSet also uses reference counting so old files are not deleted while readers still use them. Thus compaction can build a new set of files while running queries safely read the old snapshot.

## 6. Write Flow: From Series Key to LogFile

When InfluxDB receives a new point, TSI processes series metadata through these general steps:

1. Construct/normalize the series key from measurement and tag set (plus field key in the corresponding storage key).
2. Look up SeriesFile; if it already exists get the series ID, otherwise allocate a new ID.
3. Pass the series ID to the shard's Index.
4. The Index uses bitmaps (docs describe Roaring bitmaps) to check whether the series ID has already been added, avoiding duplicate records.
5. Hash the series to select a Partition.
6. The Partition writes the new entry into LogFile.
7. LogFile appends the entry to its on-disk WAL and updates in-memory index structures.

This flow describes index metadata. Field values and timestamps of the point are handled by TSM's data write path: data WAL, cache, and later snapshot/compaction into TSM files. TSI's WAL and TSM's WAL serve different roles—not one shared log file for both functions.

### 6.1. Why Must There Be an In-Memory Index If TSI Stores on Disk?

New series must be queryable immediately after write. LogFile maintains an in-memory index for recent entries so queries do not have to wait for LogFile compaction into an IndexFile to see the series. When a query runs, the engine combines the recent log portion with immutable IndexFiles.

### 6.2. Series Creation Example

~~~text
cpu,host=api-01,region=hn usage_idle=96.2 1796619600000000000
cpu,host=api-01,region=hn usage_user=3.8 1796619610000000000
~~~

Same measurement and tag set, so they belong to the same series group. When writing `usage_idle` or `usage_user`, the engine still needs series metadata and the value stream's field key. The second point does not create a new tag set just because the timestamp differs.

If the next point changes to `host=api-02`, the tag set changes; that is a new series requiring a corresponding ID/index entry.

## 7. Read Flow: From Tag Predicates to Series ID Set

### 7.1. Querying Metadata via Iterators

TSI provides iterators to retrieve sorted lists:

| Iterator | Returned Data |
| --- | --- |
| `MeasurementIterator()` | Measurement names |
| `TagKeyIterator()` | Tag keys within a measurement |
| `TagValueIterator()` | Tag values for a tag key |
| `MeasurementSeriesIDIterator()` | Series IDs belonging to a measurement |
| `TagKeySeriesIDIterator()` | Series IDs related to a tag key |
| `TagValueSeriesIDIterator()` | Series IDs with a specific tag key/value |

These iterators can be combined to build the set of series matching query predicates.

### 7.2. Merge, Intersect, and Difference

TSI describes three primary iterator combination operations:

- **Merge:** union two sets and deduplicate elements.
- **Intersect:** keep only elements appearing in both sets.
- **Difference:** keep elements in the first set that are absent from the second set.

Query example:

~~~sql
SELECT mean("usage_idle")
FROM "cpu"
WHERE "region" = 'hn'
  AND "host" = 'api-01'
  AND time > now() - 1h
~~~

Conceptually, the engine can:

1. Obtain the series set belonging to measurement `cpu`.
2. Obtain the series set with `region=hn`.
3. Obtain the series set with `host=api-01`.
4. Intersect the series ID sets to retain series matching both tag predicates.
5. Use the selected series keys to read field `usage_idle` from shards/TSM files matching the time range.

For a negative predicate like `region != 'test'`, the engine can take the measurement's series set and subtract the series set with `region=test`. TSI docs illustrate querying across multiple shards by merging per-shard iterators first, then applying Difference.

### 7.3. TSI Does Not Replace the TSM Read Step

After the index identifies series IDs/series keys, the engine still must read data blocks in TSM:

- Select shards by database, retention policy, and time range.
- Use series key and field key to locate index entries inside TSM files.
- Identify blocks covering the timestamp range to read.
- Read, decompress, and process values.

TSI reduces the number of series to consider; TSM locates and reads values by series/time. If a query requires a field value scan across very many points, TSI cannot eliminate that data-reading cost.

### 7.4. Tag Predicates and Field Predicates Differ

| Predicate | Index Support | Consequence |
| --- | --- | --- |
| `host='api-01'` | Tag key/value index | Narrows series IDs before reading TSM |
| `region='hn'` | Tag key/value index | Narrows series IDs |
| `usage_idle < 10` | Field values lack an equivalent tag index | Must inspect values of candidate points within the time range |
| `time >= ...` | Shard/block selection via time metadata | Reduces time scope to read |

Therefore, tag/field schema directly affects how well the index filters series. Putting continuously changing values like request IDs into tags creates many series; putting attributes needed for equality filtering into fields can force queries to scan many more values.

## 8. Compaction, Tombstones, and Read Consistency

### 8.1. Two Types of Compaction to Distinguish

InfluxDB TSM has compaction for point data; TSI has compaction for index metadata:

| Compaction | Input | Output | Goal |
| --- | --- | --- | --- |
| TSM compaction | Cache/WAL and TSM files | Better sorted/compressed TSM files | Optimize storage and reading field values |
| TSI compaction | LogFile and IndexFile | New IndexFiles at higher levels | Reduce number of index files merged during queries |

Both mechanisms can generate CPU and disk I/O load concurrently, but they are not a single process. When profiling performance, determine which compaction is causing load.

### 8.2. From LogFile (L0) to IndexFile (L1)

LogFile is appended sequentially for new series. When exceeding the configured threshold, InfluxDB creates a new active LogFile and compacts the old LogFile into a level 1 (L1) IndexFile. LogFile is considered level 0 (L0).

IndexFiles at the same level can be merged further. For example, two adjacent L1 files can compact into an L2 file. The goal is to avoid reading and merging too many small files on every query.

TSI prioritizes compaction based on level and eligible file groups. Lower-level files are typically prioritized since they are less compacted; however, a higher level with enough candidates may still be chosen first.

### 8.3. Why You Should Not Hard-Code LogFile Thresholds

TSI architecture docs give an example of LogFile being roughly 5 MB before converting to IndexFile. Meanwhile, current InfluxDB OSS 1 configuration docs state a `max-index-log-file-size` default of `1m`; OSS 2.x CLI `influxd inspect build-tsi` also documents `--max-log-file-size` defaulting to 1,048,576 bytes.

These values depend on version and configuration. In operations, rely on the effective configuration of the running binary rather than treating an architectural example threshold as a universal default.

### 8.4. Tombstones for Delete Operations

When deleting series, measurements, tag keys, or tag values, TSI can record delete entries (tombstones) instead of immediately rewriting every immutable IndexFile. LogFile tracks tombstones in its in-memory structures and bitsets.

During reads, tombstones are applied to filter deleted data out of results. When compaction merges files, old metadata and tombstones can be processed to produce leaner IndexFiles.

Tombstones make logical deletes faster than rewriting all files at once, but delete metadata persists until compaction handles it. Bulk series deletion can cause CPU/I/O load and increase compaction work.

### 8.5. MANIFEST and FileSet Protect Readers

When compaction creates a new IndexFile:

1. The new file is created and verified.
2. MANIFEST is updated to describe the official index file set and read order.
3. New readers take a FileSet snapshot matching the updated MANIFEST.
4. Active readers retain references to the old FileSet.
5. Old files are released only after no readers reference them.

This mechanism lets queries read a consistent view while compaction replaces index files underneath.

## 9. Comparing inmem and tsi1

| Criterion | In-memory index (inmem) | Time Series Index (tsi1) |
| --- | --- | --- |
| Primary index storage | Process RAM | On-disk IndexFiles, accessed via memory mapping/page cache |
| New data | Updates in-memory index structures | LogFile WAL and new in-memory index |
| Cardinality | RAM grows with series count; easily becomes a limit | Less dependent on heap for the entire index |
| Startup | Rebuilds in-memory index from existing data | Opens metadata/index files and recovers active log portion |
| Read path | Looks up metadata directly in RAM | Combines in-memory log and memory-mapped IndexFiles |
| Primary cost | RAM and index build time | Disk I/O/page cache, compaction, and index cache |
| Small datasets | Can be simpler and fast enough | Can add unnecessary file/compaction overhead |
| High-cardinality datasets | Risk of RAM pressure/OOM | Generally more suitable |

TSI does not guarantee every query will be faster than inmem. If the entire index fits in RAM, queries are very hot, and the dataset is small, inmem can have an edge by avoiding page faults. TSI aims for scalability when the index outgrows RAM.

## 10. Differences Across InfluxDB Generations

### 10.1. InfluxDB 1.x

TSI was officially introduced in InfluxDB 1.3. In current OSS 1 configuration docs:

- `index-version` determines the index type used for new shards.
- Default is `inmem`.
- Set `index-version = "tsi1"` to use TSI for new shards.
- The corresponding environment variable is `INFLUXDB_DATA_INDEX_VERSION`.

InfluxDB 1.11.x supports both `inmem` and `tsi1`; upgrade docs recommend TSI for most production workloads, especially under high cardinality or RAM pressure.

Important point: changing configuration for new shards does not automatically convert existing shards. Existing shards using the in-memory index must be converted offline with `influx_inspect buildtsi` following version-exact instructions.

### 10.2. InfluxDB OSS 2.x

InfluxDB OSS 2.x still uses the TSM storage engine, and internal docs describe TSI as the index for locating series by measurement/tag/field. Admin tools use `influxd inspect`, for example:

- `influxd inspect build-tsi`: rebuilds the TSI index and, if needed, SeriesFile.
- `influxd inspect`: group of tools for inspecting data and indexes.

Do not copy a 1.x `influxdb.conf` verbatim into every 2.x release. Engine paths, CLI commands, flags, and rebuild procedures must follow documentation for the specific OSS 2.x binary.

### 10.3. InfluxDB 3.x Is Outside This TSI/TSM Model

InfluxDB 3 Core writes and stores data using the Parquet storage engine; InfluxDB 3's architecture includes components such as WAL, queryable buffer, object store, and catalog. This differs from the TSM + inmem/TSI architecture of InfluxDB 1.x/2.x.

Therefore:

- Do not use `index-version = "tsi1"` to configure InfluxDB 3.
- Do not use `influx_inspect buildtsi` or `influxd inspect build-tsi` for InfluxDB 3 data.
- When analyzing InfluxDB 3 indexes/catalogs, read internals docs for the exact edition rather than inferring from TSI.

## 11. Configuring and Monitoring TSI

### 11.1. index-version

In InfluxDB OSS 1.x, example configuration:

~~~toml
[data]
index-version = "tsi1"
~~~

This setting selects the index for new shards in InfluxDB 1.x. Current documented default is inmem; TSI must be explicitly enabled. After changing it, inspect existing shards and plan offline conversion if necessary.

### 11.2. max-index-log-file-size

This setting defines LogFile size before compacting into an IndexFile:

- Lower value: LogFiles compact more often, reducing heap holding index logs, but increases compaction work and may lower write throughput.
- Higher value: compacts less often, potentially improving write throughput, but keeps more new series in memory longer.

Current OSS 1 configuration docs list a default of `1m`. Verify default and environment variable name for your deployed release before adjusting.

### 11.3. series-id-set-cache-size

TSI has a cache for series ID sets computed from tag key/value predicates. When subsequent queries reuse similar predicates, the cache can return results faster instead of recomputing.

Current OSS 1 docs state:

- Default `100` entries.
- Setting `0` disables the cache and can slow down queries.
- Increase only when frequently used predicates exceed current cache size and workload evidence supports it.
- Increasing the cache can raise heap usage.

This cache caches series ID set results; it is not the size of the entire TSI index and not a cap on series count.

### 11.4. Adaptive Cache Sizing in Newer Releases

Newer OSS 1 configuration docs include options:

- `series-id-set-cache-max-size`
- `series-id-set-cache-target-hit-rate`
- `series-id-set-cache-shrink-conservatism`

Both max-size and target-hit-rate must be configured together to enable adaptive sizing; setting only one can prevent InfluxDB from starting. When enabled, the cache grows/shrinks within floor/ceiling bounds based on hit rate and evictions. This is a version-specific feature; do not assume it exists in every 1.x release.

### 11.5. Monitoring Cache with SHOW STATS

On supported versions, run:

~~~sql
SHOW STATS
~~~

Inspect measurement `tsi1_cache`, including fields such as:

- `hit`: times the cache served a result.
- `miss`: times recomputation was needed.
- `eviction`: entries evicted.
- `shrink_eviction`: entries evicted when the cache shrinks.
- `size`: current entry count.
- `capacity`: allocated cache entry capacity.

Interpret based on trends and workload:

- Continuously rising misses/evictions can indicate the predicate working set exceeds the cache.
- High hit rate indicates the cache is helping repetitive workloads.
- Increasing cache makes sense only if heap headroom remains and queries are genuinely impacted by misses.

Do not raise cache size just because misses are non-zero; caches always miss when queries use new predicates.

## 12. Converting and Rebuilding the Index

### 12.1. Converting InfluxDB 1.x Shards from inmem to TSI

General procedure for InfluxDB 1.x per upgrade docs:

1. Identify version, data directory, WAL directory, and the list of shards to convert.
2. Create an appropriate backup and verify restore capability.
3. Set `index-version = "tsi1"` in `[data]` config or the matching environment variable.
4. Stop InfluxDB following maintenance procedures.
5. Convert existing shard indexes with `influx_inspect buildtsi` per release-exact documentation; the tool can filter by database, retention policy, and shard.
6. Ensure file/directory ownership matches the user running InfluxDB.
7. Restart the service and verify logs, queries, writes, and index state.

1.11 upgrade docs describe deleting shard index directories then running `buildtsi`. This operates directly on stored data; never perform it manually without backups and verifying exact version instructions. Do not delete `_series` or `index` directories based on a guide for a different version.

### 12.2. Rebuilding TSI on InfluxDB OSS 2.x

OSS 2.x docs require stopping the `influxd` process before rebuilding. Tool:

~~~bash
influxd inspect build-tsi
~~~

The command reads TSM indexes and WAL entries in the data/WAL directories to rebuild TSI. If SeriesFile is missing, the tool can rebuild SeriesFile. If the TSI index directory already exists, the command may refuse to run.

OSS 2.x rebuild docs describe deleting `_series` and `index` directories before running the command. This is a destructive operation on the existing index, not a routine diagnostic step. Perform it only with the server stopped, backups taken, exact engine path verified, and per release-exact guidelines.

### 12.3. Performance Options of build-tsi

OSS 2.x CLI documents several flags:

| Flag | Meaning |
| --- | --- |
| `--max-log-file-size` | Limit on index kept in memory before compacting to a memory-mappable file |
| `--max-cache-size` | Cache limit when replaying WAL into TSM cache |
| `--batch-size` | Elements per index write batch; raising it can increase RAM |
| `--concurrency` | Number of index-building workers |
| `--data-path` | Path to TSM data |
| `--wal-path` | Path to WAL |
| `--bucket-id`, `--shard-id` | Limit index building scope by bucket/shard |

If `--max-cache-size` is too low for the WAL needing replay, the build can fail. If batch size or concurrency is too high, index building can require more RAM.

## 13. Inspect Tools and Investigation Methods

### 13.1. influx_inspect dumptsi on InfluxDB 1.x

`influx_inspect dumptsi` prints statistics or low-level contents of a TSI index. Example:

~~~bash
influx_inspect dumptsi <index_path>
~~~

Supported options may include:

- `-series-file <series_path>`: path to SeriesFile directory; required by docs for detailed dumps.
- `-series`: dump raw series.
- `-measurements`: dump measurements.
- `-tag-keys`: dump tag keys.
- `-tag-values`: dump tag values.
- `-tag-value-series`: dump series by tag value.
- `-measurement-filter`, `-tag-key-filter`, `-tag-value-filter`: limit dumped data with regexes.

This tool operates on one index at a time. It is a read/inspection tool, not a replacement for backups or rebuilds.

### 13.2. Reading Logs and Statistics

When investigating TSI, combine:

1. InfluxDB logs on shard open, manifest reads, and compaction runs.
2. `SHOW STATS` and measurement `tsi1_cache` if supported by the release.
3. `influx_inspect dumptsi` or matching inspect tools.
4. Cardinality by database/measurement and tag value counts.
5. Comparing metadata query latency against queries with explicit time/tag predicates.

Do not conclude the index is corrupted solely from one slow query. Slowness can stem from high cardinality, cache misses, page faults, many shards, TSM scans, running compaction, or storage hardware.

## 14. Cardinality, Schema, and Index Performance

### 14.1. Avoid Nearly Unique Tag Values

Tags commonly causing high cardinality:

- `request_id`, `trace_id`, `session_id`.
- Per-event generated UUIDs.
- Full URLs containing query strings or dynamic IDs.
- Continuously changing process IDs/container IDs in short-lived environments.
- Timestamps or random values written as tags.

If these values do not need database-side filtering/grouping, consider storing them as fields or handling them in another system. Field values are not indexed like tags, so choices must reflect query patterns rather than cardinality reduction alone.

### 14.2. Only Use Tags for Valuable Query Dimensions

Tags suit attributes that:

- Have a relatively bounded value set.
- Are frequently used in WHERE, GROUP BY, or distinguishing series.
- Carry stable meaning across the data lifecycle.

For example, `host`, `region`, `device_type`, and `service` are typically useful tags. `payload`, `message`, `stack_trace`, or per-event unique IDs are usually poor tags.

### 14.3. TSI Still Uses RAM for Hot Data

With TSI, cold index data can remain on disk, but frequently queried working sets still need page cache. A workload constantly querying millions of distinct series can force the OS to read many pages from disk and cause random I/O.

Monitor accordingly:

- InfluxDB heap and RSS.
- Available OS RAM/page cache.
- Disk latency, IOPS, and queue depth.
- TSI cache hits/misses/evictions.
- Ratio of queries using measurement/tag predicates.
- Number of series returned per query.

### 14.4. Broad Queries Can Turn the Index into a Bottleneck

`SHOW SERIES`, unbounded metadata queries, or predicates matching almost every series can produce huge ID sets. TSI finds series more efficiently than `inmem` at high cardinality, yet materializing and processing giant result sets still consumes CPU/RAM.

Narrow measurements, tag predicates, and time ranges whenever possible; avoid requesting all series when the goal is checking a single device group.

## 15. Common Errors and Troubleshooting

| Symptom | Possible Cause | Inspection Direction |
| --- | --- | --- |
| InfluxDB OOM as cardinality grows | Inmem index and series metadata consume excessive heap | Check index-version, cardinality, RAM, and series limits |
| Prolonged startup | In-memory index must rebuild extensive metadata | Check startup logs, consider TSI per release docs |
| Slow TSI queries after changing tag filters | Cache misses or index pages not in page cache | Monitor tsi1_cache, disk latency, and working set |
| Write throughput drops after reducing log size | LogFiles compact more frequently | Correlate max-index-log-file-size, CPU, and compaction I/O |
| Heap grows after raising series-id cache | Series ID result cache uses more RAM | Check hit rate; reduce if not beneficial |
| buildtsi fails to create index | Missing permissions, wrong data/WAL path, or unsuitable shard state | Check logs, paths, ownership, and version guide |
| OSS 2.x build-tsi reports index already exists | TSI index directory currently exists | Handle offline per release-exact rebuild guide only |
| Recently deleted series still appear in metadata | Tombstones not yet compacted or old query snapshot | Check delete/compaction status and re-run query |
| Field predicate queries still scan many points | Field values lack an equivalent tag index | Add time range/tag filters; review schema and query patterns |
| TSI does not speed up queries | Queries still read many series/fields or are I/O-bound | Separate index lookup from TSM scan when profiling |

## 16. Lab: Reading and Analyzing the Index

The lab below is read/observe only—do not delete indexes and do not rebuild data. Perform on a test InfluxDB 1.x or OSS 2.x environment with TSI.

### Step 1. Identify Version and Index Type

Record:

- InfluxDB version (`influxd version` or `influxd --version` depending on binary).
- Engine/data path and WAL path.
- Index type configuration if using InfluxDB 1.x.
- Shard/database/bucket being inspected.

Do not infer index type from version alone; verify actual configuration and files.

### Step 2. Observe Series Cardinality

For InfluxDB 1.x, use supported cardinality commands in the release or monitoring data. Record total cardinality and per-measurement cardinality if available.

For InfluxDB 2.x, use `SHOW SERIES CARDINALITY` via InfluxQL compatibility or the Flux cardinality function if supported by the version. Specify language and bucket/database scope.

### Step 3. Inspect TSI

For InfluxDB 1.x, locate the index directory of a test shard and run:

~~~bash
influx_inspect dumptsi <index_path>
~~~

Observe file count, levels, sizes, and statistics. Never edit or delete files in the index directory while the server is running.

### Step 4. Compare Tag and Field Predicates

Run two queries with the same time range:

~~~sql
SELECT mean("usage_idle")
FROM "cpu"
WHERE time > now() - 1h
  AND "host" = 'api-01'
~~~

~~~sql
SELECT mean("usage_idle")
FROM "cpu"
WHERE time > now() - 1h
  AND "usage_idle" < 10
~~~

Observe latency and series/point counts read if monitoring tools provide them. The first query has a tag predicate allowing the index to narrow series; the second filters a field value and must check candidate data within the time range.

### Step 5. Read TSI Cache Statistics

If your release has measurement `tsi1_cache`, run:

~~~sql
SHOW STATS
~~~

Record hit, miss, eviction, size, and capacity. Re-run the same tag-predicate query to observe cache hits rising as results are reused.

### Step 6. Completion Criteria

- Explain why inmem grows RAM with cardinality.
- Describe how TSI stores index files on disk and uses the page cache.
- Identify SeriesFile, LogFile, IndexFile, and MANIFEST.
- Distinguish index lookup from TSM value scanning.
- Explain why tag predicates and field predicates have different costs.
- Know the appropriate inspect tools for InfluxDB 1.x/2.x and understand rebuild is an offline operation.

## 17. Operations Checklist

- [ ] Confirmed exact InfluxDB OSS 1.x or OSS 2.x and specific release.
- [ ] Confirmed active index type without inferring from the TSM name.
- [ ] Monitored series cardinality by database/measurement.
- [ ] Evaluated which tags generate new series combinations.
- [ ] Distinguished field value scans from tag index lookups.
- [ ] Monitored heap, RSS, page cache, and disk latency.
- [ ] Monitored TSI cache hits/misses/evictions if available.
- [ ] Considered the impacts of TSI compaction and TSM compaction separately.
- [ ] Do not raise cache/log thresholds before measuring the workload.
- [ ] Have backups and an offline procedure before building/rebuilding TSI.
- [ ] Use exact CLIs (`influx_inspect` for v1, `influxd inspect` for v2).
- [ ] Do not apply TSI configurations or commands to InfluxDB 3.

## 18. Self-Check Questions

1. **What problem does the index solve?** Finding matching measurements/tags/series before reading values in TSM.
2. **Primary difference between inmem and TSI?** Inmem keeps the main index in RAM; TSI stores index files on disk and uses memory mapping/page cache.
3. **Does TSI use zero RAM?** No; LogFile indexes, bitmaps, caches, and page cache still use RAM.
4. **What is SeriesFile's scope?** Database-wide set of series keys; shards in the database share it.
5. **What is an Index's scope?** A single shard.
6. **What does a Partition do?** Splits a shard's index; series are hashed into their respective partition.
7. **How does LogFile differ from IndexFile?** LogFile receives new changes and holds an in-memory index; IndexFile is immutable and memory-mapped.
8. **What do MANIFEST and FileSet do?** MANIFEST records the file set/order; FileSet provides a consistent snapshot for readers.
9. **What do Merge, Intersect, and Difference mean?** Union, intersection, and set difference of iterator/series ID sets.
10. **Does TSI index field values?** Not the way tag values are indexed; field value predicates still need to check candidate points.
11. **How does TSI compaction differ from TSM compaction?** TSI merges index metadata; TSM optimizes files storing timestamps and field values.
12. **What is the default index-version in current InfluxDB OSS 1?** inmem; `tsi1` must be configured to use TSI for new shards.
13. **Does changing index-version automatically convert old shards?** No; existing shards must be converted offline per instructions.
14. **Why should you not delete the index directory while the server is running?** It can leave the index inconsistent or make data unqueryable; rebuilds require stopping the server per procedure.
15. **Does TSI eliminate cardinality cost?** No; it eases inmem heap limits, yet storage, I/O, and series-set processing costs remain.

## 19. Official Reference Documentation

- [InfluxDB 1 OSS — Time Series Index (TSI) details](https://docs.influxdata.com/influxdb/v1/concepts/tsi-details/): Index/Partition/LogFile/IndexFile structure, SeriesFile, write/read iterators, compaction, MANIFEST, and FileSet.
- [InfluxDB 1 OSS — Configure InfluxDB OSS](https://docs.influxdata.com/influxdb/v1/administration/config/): index-version, max-index-log-file-size, series-id-set-cache-size, and cardinality limits.
- [InfluxDB 1 OSS — Upgrade to InfluxDB 1.11.x](https://docs.influxdata.com/influxdb/v1/administration/upgrading/): choosing inmem/TSI and converting existing shards.
- [InfluxDB 1 OSS — influx_inspect](https://docs.influxdata.com/influxdb/v1/tools/influx_inspect/): dumptsi and buildtsi.
- [InfluxDB 1 OSS — Glossary](https://docs.influxdata.com/influxdb/v1/concepts/glossary/): series, series key, cardinality, tag, field, and shard.
- [InfluxDB OSS 2 — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/): WAL, cache, TSM, and TSI's role in locating series.
- [InfluxDB OSS 2 — Rebuild the TSI index](https://docs.influxdata.com/influxdb/v2/admin/internals/tsi/rebuild-index/): offline rebuild procedure.
- [InfluxDB OSS 2 — influxd inspect build-tsi](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/inspect/build-tsi/): building TSI from TSM indexes and WAL, tuning flags.
- [InfluxDB 3 Core — Storage engine](https://docs.influxdata.com/influxdb3/core/reference/internals/storage-engine/): InfluxDB 3 Core Parquet architecture to distinguish from TSM/TSI.

**Key Takeaways:** inmem keeps the index primarily in RAM, so high cardinality can cause memory and startup pressure. TSI moves compacted index portions to memory-mapped files, combining an in-memory new-log index and page cache to serve queries. TSI finds series; TSM stores and reads values by series/time. TSI scales cardinality capacity without eliminating the costs of high-series schemas, broad queries, or disk I/O.