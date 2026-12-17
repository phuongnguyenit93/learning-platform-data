# TSM Structure and Timestamp, Value Compression

> **Chapter:** TSM Engine (1.x/2.x)  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Explains the Time-Structured Merge Tree (TSM) file structure in InfluxDB OSS 1.x and 2.x, how the index locates blocks by series/field/time, and the encoders compressing timestamps and each field type. The article connects file structure to the WAL, cache, compaction, and read path so operators understand why regular sampling schedules, appropriate precision, and repetitive data typically compress better.

## 1. What Problem Does TSM Solve?

Time-series data typically has a huge volume of points, written continuously over time and mostly appended. A host can emit CPU, RAM, network, and disk metrics every 10 seconds; thousands of devices generate billions of points quickly. Storing each point as an independent record with repeated metadata would incur massive storage and I/O overhead.

TSM is the specialized storage format of InfluxDB OSS 1.x/2.x. It sorts data by series/field key and time, then compresses timestamps and values using encoders suited to the data type and value pattern. TSM shares many similarities with SSTables in the LSM Tree family: immutable data files once created, read through an index, and periodically merged via compaction.

Three goals tied to this design:

- **Durable writes:** the WAL receives writes before data is converted into read-optimized files.
- **Selective reads:** the index locates files/blocks by series key and time range rather than decompressing the whole shard.
- **Time-series-aware compression:** regular timestamps, repeating numbers, and close consecutive values can use encodings smaller than raw representations.

TSM is not a universal data format across every InfluxDB generation. InfluxDB 3 Core uses a Parquet storage engine; do not apply the 1.x/2.x TSM file structure to InfluxDB 3.

## 2. Write Flow: From WAL and Cache to TSM

TSM is an organized, compressed on-disk format. New data typically passes through the WAL and cache before being snapshotted to TSM.

```mermaid
flowchart TD
    A["Write API receives line protocol"] --> B["Parse point and determine shard"]
    B --> C["Append WAL segment"]
    C --> D["fsync WAL"]
    D --> E["Update cache and index"]
    E --> F["Return write acknowledgement"]
    E --> G["Query can read cache"]
    G --> H["Merge cache results with TSM"]
    E --> I["Snapshot when threshold met or idle duration elapsed"]
    I --> J["Create TSM file and fsync"]
    J --> K["FileStore installs new file"]
    K --> L["Release snapshotted WAL segments"]
    L --> M["Compaction merges, sorts, and optimizes TSM"]
```

### 2.1. WAL Is a Speed-Prioritized Write Area

The Write Ahead Log (WAL) is an append-only log split into segments. In InfluxDB 1 OSS descriptions, segments are named like `_000001.wal` with increasing sequence numbers; writes are serialized, Snappy-compressed, and appended to the WAL. InfluxDB calls `fsync` to push contents to disk before acknowledging success. The WAL also holds entries for delete operations.

The WAL is optimized for sequential writes, not as the final format for efficient time-series querying. When the server restarts, the WAL is read back to reconstruct data remaining in the cache. Thus, the WAL is part of the durability path, not a replacement for TSM.

### 2.2. Cache Makes Recent Data Queryable

The cache is an in-memory representation of newly written points not yet completely moved into TSM. Data in the cache is not compressed like TSM blocks. The cache organizes points by measurement, tag set, and field; each field has its own time sequence.

When a query runs, the storage engine combines data in the cache with blocks stored in TSM. Therefore, a new point is queryable before the next TSM snapshot finishes.

The cache has memory limits. Upon exceeding the snapshot threshold, the engine flushes data to TSM and frees the corresponding WAL segments once the new file is durably written. If ingestion consistently outpaces snapshot/compaction capacity, the cache can approach its upper limit and trigger backpressure or write rejections.

### 2.3. Shards Partition Data by Time

In InfluxDB 1.x, each shard maps to a separate storage engine with its own WAL and TSM files. InfluxDB 2.x organizes data by buckets and shard groups; the storage engine still uses WAL, cache, and TSM.

Shards bound data scope by time and enforce retention. Shard group length depends on retention policy/bucket and configuration/version; do not treat the documentation example of one shard every seven days as a fixed rule for every deployment.

## 3. Four Regions of a TSM File

A TSM file is read-only after creation and can be memory-mapped. Its logical structure has four regions:

```text
+-------------------+---------------------------+---------------------+----------+
| Header            | Blocks                    | Index               | Footer   |
+-------------------+---------------------------+---------------------+----------+
| Magic + version   | CRC32 + block data        | Key & block entries | Index offset
+-------------------+---------------------------+---------------------+----------+
       5 bytes              N bytes                 N bytes          fixed field
```

### 3.1. Header: Identifying Format

The header is 5 bytes in the format documented for InfluxDB 1 OSS:

- 4-byte magic number to identify a TSM file.
- 1-byte version to identify the file format version.

The header does not contain the entire schema or list of series; the index at the end of the file describes keys and blocks.

### 3.2. Blocks: Compressed Data Region

Blocks hold payloads for each data span. Each block has a 4-byte CRC32 checksum alongside the data section. The checksum detects corrupted blocks on read; it is not an error-correction, encryption, or business-validity mechanism.

A block payload contains the data type, encoded timestamps, and encoded values. The file format does not require decoding entire blocks to find which offset or time interval a block covers; that metadata lives in the index.

### 3.3. Index: Mapping Keys to Blocks

The index is sorted lexicographically by key, then by time. A TSM key represents measurement + tag set + one field key. Therefore, a multi-field point typically creates multiple separate keys/entries in TSM.

An index entry describes:

- Key length and key content.
- Block data type, such as float, integer, boolean, or string.
- Count of block entries per key.
- Minimum and maximum time of each block.
- Block offset within the file.
- Block size.

Conceptual structure example:

```text
Key: cpu,host=api-01,region=hn usage_idle
  Block 1: min_time=10:00:00, max_time=10:04:59, offset=..., size=...
  Block 2: min_time=10:05:00, max_time=10:09:59, offset=..., size=...

Key: cpu,host=api-01,region=hn usage_user
  Block 1: min_time=10:00:00, max_time=10:04:59, offset=..., size=...
```

This is a logical illustration, not an actual byte dump. Given a key and target timestamps, the engine can check whether the file holds matching blocks, where they sit, and how many bytes to read. Min/max time also eliminates blocks that do not overlap the query's time range.

### 3.4. Footer: Index Start Location

The footer stores an offset pointing to the start of the index. Knowing the index location from the end of the file lets the reader find block metadata without sequentially scanning the entire data region. Exact sizes and binary representations are internal format details; applications should never manually edit or construct TSM files by writing bytes.

## 4. TSM Key, Series Key, and Field Key

Distinguish two closely related concepts:

- **Series key:** measurement plus the complete tag key/value set; identifies a time series by tag set.
- **TSM key:** series key plus one field key; identifies the timestamp/value sequence of a specific field.

Line protocol example:

```text
cpu,host=api-01,region=hn usage_idle=78.6,usage_user=21.4 1735689600000000000
```

This point has one series key:

```text
cpu,host=api-01,region=hn
```

and two TSM keys:

```text
cpu,host=api-01,region=hn usage_idle
cpu,host=api-01,region=hn usage_user
```

TSM stores timestamps and values per field key. This layout enables queries to read only requested fields, avoiding decoding unselected fields. This is partly why TSM has column-oriented properties.

Do not mistakenly assume all fields of a point reside in the same value stream. When a measurement has multiple fields, each field's data is organized into a separate sequence by series key and time.

## 5. Inside a Block

A block stores timestamps and values for a single TSM key. These two parts are compressed independently:

```text
+----------+-------------+-----------------------+--------------------+
| Type     | Length      | Encoded timestamps    | Encoded values     |
+----------+-------------+-----------------------+--------------------+
| 1 byte   | variable    | N bytes               | N bytes            |
+----------+-------------+-----------------------+--------------------+
```

Separating timestamps and values lets the engine pick suitable encoders:

- Timestamps are typically sequential with repeating intervals.
- Floats often share close bit patterns between consecutive readings.
- Integers often have small or repeating values.
- Booleans have only two states.
- Strings may contain repeating substrings.

Each block carries block type metadata and encoder information. The external CRC32 protects block integrity on disk. Block boundaries also bound decompression scope: queries can read blocks overlapping the selected series/time range rather than decoding the whole file.

## 6. Timestamp Compression: Delta, Scaling, RLE, and Simple8b

### 6.1. Why Do Timestamps Compress Well?

Unix timestamps at nanosecond resolution can require up to 8 bytes if stored as raw 64-bit values. However, time series typically increase monotonically with relatively stable periodicity.

Example of a device sending every 10 seconds:

| Sample | Illustrative Timestamp | Delta from Previous Sample |
|---|---|---:|
| 1 | 10:00:00 | — |
| 2 | 10:00:10 | 10 seconds |
| 3 | 10:00:20 | 10 seconds |
| 4 | 10:00:30 | 10 seconds |
| 5 | 10:00:40 | 10 seconds |

Instead of storing five large absolute timestamps, the encoder can store the first timestamp and small deltas. When deltas are regular, the timestamp sequence has a structure very favorable to compression.

### 6.2. Delta Encoding

Given an increasing sequence of timestamps \(t_0,t_1,\ldots,t_n\), the encoder computes:

\[
d_i = t_i - t_{i-1}
\]

The first timestamp is the base; subsequent timestamps are represented by differences from the previous value. Deltas are usually much smaller than absolute timestamps, especially when points are sampled regularly.

If spacing between points is irregular, deltas can still represent time, though they may require more bits. A very large outlier can also force the encoder to fall back to a less compressed representation.

### 6.3. Scaling Deltas with a Common Divisor

TSM can scale deltas using a suitable greatest common divisor that is also a power of 10. For instance, timestamps spaced exactly 10 seconds apart at nanosecond precision yield very large deltas in nanoseconds; dividing by a common unit reduces the delta sequence to smaller numbers.

Scaling does not alter the actual instant in time; the decoder restores the unit using encoder metadata. The goal is to keep post-delta integers small and easy to pack.

### 6.4. Run-Length Encoding for Repeating Deltas

If all deltas in a block are identical, Run-Length Encoding (RLE) can be used: storing the delta value alongside its repetition count instead of storing each delta individually.

Example:

```text
Raw deltas: 10s, 10s, 10s, 10s, 10s, 10s
RLE idea:   10s repeated 6 times
```

RLE fits sensors with fixed reporting intervals very well. If a collector has jitter or dropped samples that alter spacing, the delta sequence is no longer uniform and RLE may not be selected.

### 6.5. Simple8b for Small Integers

If RLE does not fit and scaled deltas fall within encoder limits, TSM can use Simple8b. This packs integers into 64-bit words: each word carries multiple small integers plus a selector describing bit widths.

InfluxDB 1 OSS docs note a delta threshold below \(2^{60}-1\) for the Simple8b branch. If any value exceeds the limit, the encoder can store uncompressed deltas at 8 bytes per value in the block. This is an intentional fallback: ensuring data can always be represented rather than risking unsafe decoding.

### 6.6. Timestamp Precision and Compression Impact

InfluxDB recommends using the coarsest precision that meets business needs. If a sensor measures only once per second, there is no need to send artificial nanosecond timestamps. Appropriate precision helps:

- Keep deltas smaller with more recognizable structure.
- Avoid meaningless nanosecond variations introduced by clocks/producers.
- Reduce the likelihood of samples landing on random timestamps.
- Reduce the risk of misinterpreting timestamps due to unit confusion.

Do not lower precision if the domain genuinely requires distinguishing two closely spaced events. When multiple events in the same series are rounded to the same timestamp, identities collide and merge points.

## 7. Compressing Field Values by Data Type

Timestamps are compressed independently from values. TSM selects encoders based on field type and data shape.

| Field Type | Compression Method Described in TSM | When Beneficial |
|---|---|---|
| Float | Gorilla-style XOR encoding | Consecutive values have close bit patterns |
| Integer | ZigZag then Simple8b; RLE if all values match | Small integers, or rarely changing counters/flags |
| Boolean | Bit packing, one bit per value | true/false states |
| String | Snappy across concatenated strings in a block | Strings with repeating patterns or similar content |

### 7.1. Float: Gorilla-Style XOR

Floats are typically stored as IEEE-754 64-bit values. Instead of writing all 64 bits for every sample, the encoder XORs the current float's bit pattern with the previous bit pattern:

\[
x_i = bits(v_i) \oplus bits(v_{i-1})
\]

If two values are close, the XOR result usually contains many zero bits. The encoder stores control information about leading/trailing zero counts and only the differing significant bits, reducing written bits.

For example, a temperature sensor fluctuating gently around 25°C yields many similar bit patterns. A float sequence varying randomly across the full range benefits much less. Gorilla-style encoding in TSM applies to values; timestamps use the separate timestamp encoding mechanism.

### 7.2. Integer: ZigZag and Simple8b

Integers can be negative or positive. ZigZag maps signed integers to unsigned integers so values near 0 become small numbers:

| Original Integer | Illustrative ZigZag |
|---:|---:|
| -2 | 3 |
| -1 | 1 |
| 0 | 0 |
| 1 | 2 |

Small ZigZag numbers can be packed with Simple8b. If every value in a block is identical, RLE can represent them even more compactly. If values exceed encoder bounds, TSM can fall back to an uncompressed block form according to documented rules.

Do not confuse ZigZag encoding for integer values with delta encoding for timestamps. The two encoders solve different data types.

### 7.3. Boolean: Bit Packing

Booleans have only two states: true/false. Each value can be represented by a single bit instead of a full byte or word. The block stores the boolean count using variable-byte encoding at the start, followed by packed bits.

Information-theoretically, 1,000 boolean states need only 1,000 bits before overhead, rather than 1,000 bytes if stored one byte per state. This is a conceptual comparison, not a guaranteed file size.

### 7.4. String: Snappy

Strings are concatenated in a block and compressed with Snappy. Snappy prioritizes fast compression and decompression, suiting data with repeating substrings. If every string value is a distinct random UUID, the compression ratio will be much lower than repeating states like `"running"`, `"idle"`, or `"warning"`.

String fields are useful for event/label data, but storing many long payloads or random strings reduces compression benefits. If values are stable metadata for filtering/grouping, consider making them tags; if they are varying measurement content, keep them in fields.

## 8. Combined Example: Same Block, Two Different Data Types

Suppose a sensor series records temperature and operational status every 10 seconds:

```text
environment,device_id=s07,site=hn temp_c=25.1,active=true 1735689600000000000
environment,device_id=s07,site=hn temp_c=25.2,active=true 1735689610000000000
environment,device_id=s07,site=hn temp_c=25.2,active=true 1735689620000000000
environment,device_id=s07,site=hn temp_c=25.3,active=false 1735689630000000000
environment,device_id=s07,site=hn temp_c=25.2,active=false 1735689640000000000
```

Conceptually:

- Timestamps have regular 10-second deltas; they can be scaled and RLE-encoded.
- Float temperature varies slightly; XOR between consecutive bit patterns can be small.
- Boolean active repeats true then false; bit packing represents states compactly.
- Tag set device_id/site defines the series; each field creates a separate TSM key.

If you add a request_id field containing random UUID strings on every point, that string section may compress poorly. If timestamps suffer random jitter, the timestamp encoder cannot easily use RLE and may need Simple8b or another fallback. You cannot predict compression ratios solely from point count; measure on real workloads.

## 9. How the Index Prevents Decompressing the Entire File

When a query requests a measurement, tag set, field, and time range, the storage engine uses metadata to narrow the data:

1. Select shards whose time ranges overlap the query.
2. Identify TSM files that may contain the requested series/times.
3. Locate the TSM key in the index (e.g., via binary search).
4. Inspect min/max timestamps of each block entry.
5. Skip blocks not overlapping the time range.
6. Read matching blocks, verify CRC32, and decompress timestamps/values.
7. Merge data from multiple files/cache per storage engine rules.

An index sorted by key and time makes block lookup efficient. If multiple files have overlapping block times, the engine must handle ordering and precedence when merging data. Thus compaction serves both to optimize compression and to reduce overlapping files/blocks that must be examined.

### 9.1. TSM Index and TSI Are Not the Same Thing

- **TSM index:** lives inside each TSM file, mapping TSM keys and time ranges to block offsets/sizes in that specific file.
- **TSI (Time Series Index):** shard/bucket-level series index helping locate measurements, tags, fields, and series keys at high cardinality.
- **In-memory index:** an in-RAM index structure used by the engine; implementation depends on config/version.

TSI does not replace the TSM block index. A query generally determines series keys first, then locates corresponding data blocks inside TSM files.

## 10. Compaction: Why Are Many Small Files Merged?

Snapshots create TSM files from cache/WAL. Over time, many TSM files appear with potentially overlapping key and time ranges. Compaction merges files so data is better organized for reads and compression.

InfluxDB 1 OSS documentation describes these phases:

| Phase | Purpose |
|---|---|
| Snapshot | Move cache/WAL into TSM to free memory and WAL segments |
| Level compaction | Merge TSM files across levels, reducing small files and improving block organization |
| Index optimization | Distribute series/indexes to reduce duplicate indexes and group same-series data closer together |
| Full compaction | Produce an optimal file set, apply index/level optimizations, and remove deleted data |

At lower levels, compaction may avoid decompressing/re-merging blocks to save CPU. At higher stages, blocks can be recombined to improve compression ratio and reduce overlap. 1 OSS docs describe levels 1–4; scheduling details and thresholds are engine internals that can vary by version.

### 10.1. Tombstones and Deleted Data

When deleting a measurement/series/time range, the engine records deletion info and creates tombstones so readers skip deleted blocks. Physical data may remain in TSM files until compaction removes it completely.

Therefore, disk space does not necessarily drop immediately after a delete operation. Queries may already omit deleted data while old blocks wait for compaction.

### 10.2. How Does Compaction Affect Performance?

Compaction consumes CPU, I/O, and may need memory to read/write blocks. Under sustained high ingestion, snapshot/compaction falling behind can cause cache growth, longer WAL retention, and write backpressure. Conversely, too many small files and duplicate indexes force queries to inspect more files.

Monitor compaction status alongside write throughput, cache/WAL, disk I/O, and query latency; do not judge TSM health solely by final file size.

## 11. Factors Affecting Compression Ratio

### 11.1. Timestamp Periodicity

Regular timestamps create repeating deltas and help RLE or Simple8b work effectively. Timestamp jitter, clock drift, or overly fine precision can create large deltas that compress poorly.

Use the coarsest precision suited to actual measurement accuracy. Do not manufacture artificial nanosecond differences merely to avoid collisions if events lack that precision.

### 11.2. Repeating and Close Values

- Repeating booleans leverage bit packing.
- Constant integers can use RLE.
- Small integers leverage ZigZag/Simple8b.
- Gently changing floats leverage XOR.
- Repeating string content leverages Snappy.

Random or high-entropy data cannot be compressed significantly without losing information. TSM does not use lossy compression to round measured values.

### 11.3. Stable Field Types

A field should keep a consistent type. If the same field key is sent with different types, writes may hit type conflicts or behave differently depending on shard/version; that is a schema problem, not a way to dynamically pick encoders per point.

Do not convert numbers to strings just for "easy compression" or dump everything into one generic field. Clear field types let the engine select appropriate encoders and queries handle types correctly.

### 11.4. Tag Sorting and Line Protocol Structure

Line protocol documentation recommends sorting tag keys in proper order before sending to reduce processing overhead. While not a timestamp/value compression encoder, it keeps input data consistent and can improve ingestion efficiency.

Do not create tags whose values vary per point unless you need to filter on them. High cardinality increases series count and index overhead; TSM block compression does not eliminate series key management costs.

## 12. Inspecting TSM Files and Operational Diagnostics

### 12.1. Using influxd inspect report-tsm

InfluxDB OSS 2.x provides inspect commands to report TSM file info. Example:

```bash
influxd inspect report-tsm \
  --data-path /var/lib/influxdb/engine/data \
  --detailed
```

The path above is just a Linux package installation example; substitute your deployment's actual data path. The command can report:

- TSM file names.
- Series cardinality per file.
- Count of series first appearing in the file.
- Minimum/maximum timestamps.
- Time taken to load TSM indexes and apply tombstones.
- Cardinality by organization/bucket/measurement, field keys, and tag values when using --detailed.

This command is for metadata inspection/reading; it is not a tool to repair TSM files or force arbitrary compaction.

### 12.2. Reading Anomaly Signals

| Signal | Potential Area to Check |
|---|---|
| Many small TSM files | Continuous snapshots/compaction, new shard, or heavy write workload |
| Rising index load time | Many series/index entries or many files to open |
| Rapidly growing cardinality | Uncontrolled tag value growth or dynamic IDs placed in tags |
| Disk grows despite query deletes | Tombstones not yet removed by compaction |
| Narrow time-range query reads many files | File/block overlap or query selecting too many series |
| Sustained cache/WAL growth | Snapshot/compaction not keeping up with write rate |
| Dropping compression ratio | Timestamp jitter, random values, long string fields, or changing data patterns |

Do not conclude root cause from a single metric. Cross-reference cardinality, TSM file count, time range, write rate, compaction, and query plans/logs.

### 12.3. Do Not Manipulate Live Running Files Directly

TSM files are internal storage engine components. Never manually edit bytes, rename, delete, or move TSM/WAL/tombstone files while the server is running. Use supported backup/restore, retention, delete APIs, and inspect/administration tools. Copying open data files without following backup procedures can yield inconsistent copies across WAL, TSM, indexes, and metadata.

## 13. Distinguishing 1.x/2.x TSM from InfluxDB 3

| Topic | InfluxDB OSS 1.x | InfluxDB OSS 2.x | InfluxDB 3 Core |
|---|---|---|---|
| Storage format | TSM | TSM | Parquet storage engine |
| Write durability path | WAL + cache then TSM snapshot | WAL + cache then TSM snapshot | WAL/buffer and persistence to Parquet via its own pipeline |
| File organization | TSM header, blocks, index, footer | TSM format and compaction | Parquet files/partitions, not TSM |
| Index | In-memory index; optional TSI | In-memory index/TSI | Catalog/table index and engine 3 mechanisms |
| Compression | TSM encoders per timestamp and field type | TSM compression; internal details by version | Parquet columnar encoding/compression |

InfluxDB OSS 2.x still uses TSM, even though APIs, bucket model, CLI, Flux, and some admin components differ from 1.x. 1 OSS docs detail the format and encoders; 2 OSS docs confirm TSM remains the storage format and emphasize organizing field values by series key/time.

InfluxDB 3 Core stores data using Parquet. Do not look for TSM files, do not run report-tsm to inspect Parquet, and do not apply the TSM header/blocks/index/footer layout to InfluxDB 3. Enterprise 3 has storage engine choices depending on version/deployment; read the docs for your exact edition rather than inferring from the name "InfluxDB 3."

## 14. Lab Exercise: Predicting the Suitable Encoder

### 14.1. Preparing Sample Data

Consider four fields sharing the same sampling cadence:

```text
sensor,device=s07 temperature=25.1 1735689600000000000
sensor,device=s07 temperature=25.2 1735689610000000000
sensor,device=s07 temperature=25.2 1735689620000000000
sensor,device=s07 temperature=25.3 1735689630000000000

sensor,device=s07 door_open=true 1735689600000000000
sensor,device=s07 door_open=true 1735689610000000000
sensor,device=s07 door_open=false 1735689620000000000
sensor,device=s07 door_open=false 1735689630000000000

sensor,device=s07 pulse_count=100i 1735689600000000000
sensor,device=s07 pulse_count=101i 1735689610000000000
sensor,device=s07 pulse_count=102i 1735689620000000000
sensor,device=s07 pulse_count=103i 1735689630000000000

sensor,device=s07 state="idle" 1735689600000000000
sensor,device=s07 state="idle" 1735689610000000000
sensor,device=s07 state="running" 1735689620000000000
sensor,device=s07 state="running" 1735689630000000000
```

These lines only illustrate data types and patterns; when writing in practice, ensure the API precision matches nanosecond timestamps.

### 14.2. Analyzing Each Field

| Field | Pattern | Likely Suitable Encoder | Reason |
|---|---|---|---|
| temperature | Slowly changing float | Gorilla-style XOR | Consecutive bit patterns can be close |
| door_open | Run-repeating boolean | Bit packing | Each value needs only one bit |
| pulse_count | Small, steadily rising integer | ZigZag + Simple8b | Small integers, easy to pack |
| state | Repeating string | Snappy | Repeating string content in block |

All fields use timestamps with 10-second deltas, so the timestamp portion can leverage delta/scaling and RLE if the block has a uniform delta sequence.

### 14.3. Varying Data to Observe Effectiveness

Create two test datasets:

- Group A: uniform 10-second timestamps, slightly fluctuating temperature, repeating boolean/string states.
- Group B: randomly jittered timestamps, random floats, distinct UUID strings on every point.

After ingesting enough data into an InfluxDB OSS 2.x lab environment, compare TSM size, block/file counts, and inspect reports. Do not assume a fixed compression ratio; results depend on point count, series cardinality, block boundaries, compaction, and engine version.

### 14.4. Practice Questions

1. Which timestamps produce deltas better suited to RLE: uniform 10 seconds or intervals of 9.8/10.4/9.9 seconds?
2. Which field benefits most from bit packing: float temperature or boolean door_open?
3. Why are random UUID strings harder to compress than repeating states?
4. If precision is reduced to seconds, what issue can arise for two events occurring within the same second?
5. If device_id is a tag, how does temperature's TSM key change when device changes?

**Hint:** Answer based on timestamp deltas, per-field-type encoders, and series keys. Never use "better compression" as an excuse to lose event accuracy.

## 15. Common Misconceptions About TSM Structure

| Misconception | Reality |
|---|---|
| One point corresponds to one block | A block contains a span of timestamps/values for one TSM key; many points can share a block |
| A TSM key is only the measurement | The key includes measurement, tag set, and field key |
| Series key and TSM key are identical | Series key is measurement + tag set; TSM key adds the field key |
| The index stores all values | The index stores keys and block metadata; values live in block data |
| CRC32 compresses data | CRC32 detects block corruption, not a compression encoder |
| All timestamps always use 8 bytes | Timestamps are delta/scaled and can use RLE/Simple8b; raw 8-byte is a fallback |
| Floats use Simple8b | Floats use Gorilla-style XOR; integers use ZigZag/Simple8b in TSM descriptions |
| Booleans store one byte per sample | Booleans can be bit-packed at one bit per value |
| Compaction only reduces size | Compaction also optimizes indexes, groups series, reduces overlap, and removes tombstoned data |
| Deletes shrink files immediately | Tombstones hide data before compaction physically removes it |
| TSM is InfluxDB 3's engine | InfluxDB 3 Core uses a Parquet storage engine |
| TSM can be edited with a text editor | It is an internal binary format; use supported tools |

## 16. Exercises and Solutions

### Exercise 1 — Identifying TSM Keys

A point has measurement disk, tag host=web01, fields used_pct and free_bytes.

**Answer:** There is one series key disk,host=web01; TSM has two separate keys, one for used_pct and one for free_bytes.

### Exercise 2 — Finding Block Region

The index entry for key cpu,host=api-01 usage_idle records min time 10:00, max time 10:05. A query requests 11:00–12:00.

**Answer:** The block does not overlap the time range, so the engine can skip it without decompressing the payload.

### Exercise 3 — Timestamp Deltas

Timestamps are spaced 15 seconds apart continuously. Which strategy can the encoder potentially use?

**Answer:** Delta encoding produces a repeating sequence of 15-second deltas; after scaling, if all deltas are equal, RLE can be selected.

### Exercise 4 — Float or Integer?

A field stores temperatures 23.1, 23.2, 23.1 as floats. Which encoder fits according to TSM descriptions?

**Answer:** Gorilla-style XOR for floats. Integer encoders ZigZag/Simple8b are not float encoders.

### Exercise 5 — Boolean Sequence

A boolean field has 10,000 true/false values. Why is bit packing effective?

**Answer:** Each value needs one bit in the packed data section rather than representing each value as a separate byte/word; the value count is stored so the decoder knows the length.

### Exercise 6 — Impact of Jitter

A sensor is supposed to send every second, but timestamps jitter randomly around the schedule. What can happen?

**Answer:** Timestamp deltas no longer repeat uniformly, making RLE unsuitable; the encoder may use Simple8b or a less compressed fallback. Check clocks and send schedules, but do not round timestamps if doing so loses business accuracy.

### Exercise 7 — Deleting Data Without Shrinking Disk

After a delete, queries no longer see old points, yet TSM files still occupy space.

**Answer:** Tombstones may have caused readers to skip the data; compaction later removes deleted blocks from files and reclaims space.

### Exercise 8 — InfluxDB 3 Has No TSM?

An operator looks for .tsm files in the data directory of InfluxDB 3 Core.

**Answer:** Core uses a Parquet storage engine. TSM is the format of OSS 1.x/2.x, not the storage file format of Core 3.

### Self-Check Questions

1. **What is TSM?** Time-Structured Merge Tree, the time-series storage format of InfluxDB OSS 1.x/2.x.
2. **How many main regions does a TSM file have?** Header, blocks, index, and footer.
3. **What is the header used for?** Identifying the file and version.
4. **Where does CRC32 live?** Attached to block data to detect corrupted blocks.
5. **How is the index sorted?** Lexicographically by key, then by time.
6. **What comprises a TSM key?** Measurement, tag set, and one field key.
7. **What does the footer contain?** An offset pointing to the start of the index.
8. **Why are timestamps delta-encoded?** Adjacent timestamps usually differ by far less than their absolute values.
9. **When deltas are identical, what can the encoder use?** Run-length encoding.
10. **What is Simple8b used for?** Packing multiple small integers into 64-bit words.
11. **Which encoder do floats use?** Gorilla-style XOR.
12. **Which strategies do integers use?** ZigZag, Simple8b, and RLE when appropriate.
13. **How are booleans encoded?** Bit packing, one bit per value.
14. **How are strings compressed?** Snappy over concatenated strings in a block.
15. **What does compaction do?** Merges files, optimizes indexes/blocks, improves compression, and removes tombstoned data.
16. **How does TSI differ from the TSM index?** TSI finds series keys at the shard level; the TSM index finds blocks inside a single TSM file.
17. **Why avoid using finer precision than needed?** Regular timestamps with fewer spurious deltas typically compress better; conversely, overly coarse precision can cause timestamp collisions.
18. **Does InfluxDB 3 Core use TSM?** No; Core stores data using a Parquet storage engine.

## 17. Official Reference Documentation

- [InfluxDB OSS 1.x — In-memory indexing and the Time-Structured Merge Tree (TSM)](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/).
- [InfluxDB OSS 2.x — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/).
- [InfluxDB OSS 2.x — File system layout](https://docs.influxdata.com/influxdb/v2/reference/internals/file-system-layout/).
- [InfluxDB OSS 2.x — influxd inspect report-tsm](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/inspect/report-tsm/).
- [InfluxDB OSS 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
- [InfluxDB OSS 2.x — Line protocol tutorial](https://docs.influxdata.com/influxdb/v2/write-data/get-started/).
- [InfluxDB 3 Core — Storage engine](https://docs.influxdata.com/influxdb3/core/reference/internals/storage-engine/).
- [InfluxDB 3 Core — Data durability and write path](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/).

**Takeaway:** TSM files group data by measurement + tag set + field, store blocks with CRC32 checksums, and use an index to locate blocks by time range. Timestamps undergo delta/scaling then pick RLE, Simple8b, or fallback; floats use Gorilla-style XOR, integers use ZigZag/Simple8b/RLE, booleans use bit packing, and strings use Snappy. WAL/cache ensure new writes are queryable before snapshotting; compaction turns multiple write-optimized files into more efficient read/compressed layouts. These details belong to InfluxDB OSS 1.x/2.x TSM, whereas InfluxDB 3 Core uses Parquet.