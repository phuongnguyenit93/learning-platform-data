# Compaction, Tombstones, and Reclaiming Space After Deletion

> **Chapter:** TSM Engine (1.x/2.x). **Scope:** Explains how InfluxDB OSS 1.x and 2.x write data to WAL/cache/TSM, merge TSM files via compaction, mark deleted data using tombstones, and ultimately reclaim physical disk space. This article focuses on the data lifecycle after a DELETE operation, differences between point deletion and shard expiration, signs of stalled compaction, and version-specific operational settings. InfluxDB 1.x and 2.x both use TSM; InfluxDB 3.x has a different storage architecture and lies outside this scope.

## 1. Why Does Deleting Data Not Mean Free Disk Space Immediately?

InfluxDB TSM is optimized for write-heavy workloads, time-series reads, and mostly append-only data. Written TSM files are read-only; when a point is deleted, the engine does not modify blocks in the middle of a file in place. Instead, InfluxDB records the delete request, excludes the deleted data from query results, and waits for a compaction cycle to rewrite files without the deleted points.

Therefore, distinguish three milestones:

1. **Logical delete:** the delete command is accepted and queries no longer return deleted points.
2. **Physical rewrite:** compaction reads valid data, omits marked blocks/points, and creates new TSM files.
3. **Disk reclamation:** old TSM files and tombstone metadata are no longer referenced and are reclaimed by FileStore; only then can the OS view the corresponding space as free.

A successful DELETE is not a guarantee that disk usage will drop immediately when the response returns. If space must be freed urgently, account for compaction schedules, write load, disk speed, and temporary free space to build replacement files.

### Learning Objectives

After this lesson, you can:

- Describe the roles of WAL, cache, TSM, FileStore, and compactor.
- Distinguish snapshots from level/full compaction.
- Explain tombstones and why queries can skip data before bytes on disk are reclaimed.
- Distinguish DELETE, DROP SERIES, DROP MEASUREMENT, and retention/shard deletion.
- Recognize compaction backlog, disk pressure, and impact on read/write workloads.
- Read exact compaction configuration names for InfluxDB 1.x and 2.x.
- Plan data deletions and verify space after compaction without directly touching internal files.

## 2. TSM Storage Foundation in InfluxDB 1.x/2.x

### 2.1. Path of a Write

For InfluxDB OSS 1.x and 2.x using TSM, the general path is:

```mermaid
flowchart TD
    A["Write request / line protocol"] --> B["WAL: durable write"]
    B --> C["In-memory cache"]
    C --> D["Query: merge cache + TSM"]
    C --> E["Snapshot when threshold met / cold duration elapsed"]
    E --> F["New TSM files"]
    F --> G["Level / full compaction"]
    G --> H["Fewer TSM files, better-organized blocks"]
```

- **WAL (Write-Ahead Log):** sequentially logs writes/deletes for recovery after restarts.
- **Cache:** in-memory data built from the WAL; queries combine the cache with on-disk TSM.
- **TSM files:** data files sorted by series and time, compressed and read-only.
- **FileStore:** manages the active TSM file set, replaces files safely, and removes files no longer in use.
- **Compactor:** plans and executes snapshots, file merges, index optimization, and removal of deleted data.

Key point: a cache snapshot creates TSM files to move data out of WAL/cache; it does not mean all old TSM files have been merged or all tombstones have been processed.

### 2.2. TSM Files and Immutability

A TSM file is a read-only file, typically memory-mapped. File structure includes:

| Component | Role |
|---|---|
| Header | Magic number and version to identify file format |
| Blocks | Compressed series data; each block has a CRC32 checksum |
| Index | Maps keys/series and time intervals to blocks in the file |
| Footer | Index position information |

A data key is associated with measurement, tag set, and field. Values in each series/field are sorted by time. Block organization and series-based compression enable reading the right series/time range without scanning all data.

Because TSM files are not modified in place, deleting a subset of points in a file requires a marking and rewriting mechanism. Tombstones together with compaction solve that exact problem.

### 2.3. Shards Are the Scope of Compaction and Storage

InfluxDB partitions data by time intervals into shards. A shard contains many series and one or more TSM files. Each shard has its own write, snapshot, compaction, and deletion lifecycle.

- In InfluxDB 1.x, shards belong to a database and retention policy.
- In InfluxDB 2.x, shards belong to a bucket via shard groups.
- A shard receiving writes is typically called a **hot shard**.
- When there are no writes for long enough, a shard becomes a **cold shard** and can undergo full compaction or retention service processing.

Shards help the engine group data by time interval, optimize compaction, and are especially useful when retention expires an entire old data region.

## 3. How Do Snapshots and Compaction Differ?

### 3.1. Snapshot: Moving Cache/WAL to TSM

When the cache hits its memory threshold or receives no writes for the configured cold duration, InfluxDB snapshots the cache into a new TSM file. After the file is safely written and synced, the engine can release the corresponding WAL/cache portion.

Snapshots accomplish:

- Reducing data residing in the cache.
- Allowing old WAL segments to be reclaimed after safe snapshotting.
- Converting write-optimized data into directly queryable TSM format.

Snapshotting does not necessarily merge existing TSM files into an optimal file set. A shard can accumulate many TSM files after multiple snapshots.

### 3.2. Level Compaction: Merging TSM Files in Stages

Compaction periodically combines small TSM files into larger ones, reorganizing same-series blocks and improving read/compression efficiency. In InfluxDB 1.x TSM descriptions, level compaction tiers are referred to as L1 through L4:

| Level | General Meaning |
|---|---|
| Snapshot output / fresh data | New TSM files created from cache/WAL |
| L1 | Begins merging snapshot files |
| L2 | Combines multiple L1 files and blocks of the same series |
| L3 | Continues consolidating same-series blocks into less fragmented structures |
| L4 / full | Completes high-level compaction, producing a more optimal TSM set |

Lower levels typically prioritize consolidating files with lower CPU cost. Higher levels may read, decompress, and recombine more blocks, generally improving compression ratios and reducing data fragmentation.

Do not interpret L1–L4 as directories where administrators must manually move files. They are compaction states managed by the engine.

### 3.3. Full Compaction and Index Optimization

**Full compaction** can run when a shard has stayed cold for the configured duration or when deleted data needs removal from TSM. It rebuilds a more optimal set of TSM files, combining level compaction steps and processing tombstoned data.

**Index optimization compaction** addresses a different issue: many L4 TSM files can cause series indexes to repeat across multiple files. The engine can reorganize series/indexes to reduce duplicate index entries and place data of the same series closer together.

Two goals to distinguish:

- Level/full compaction primarily merges and reorganizes data blocks.
- Index optimization reduces index overhead and series key duplication across TSM files.

### 3.4. Do Not Confuse TSM Compaction with TSI Compaction

InfluxDB can use TSI (Time Series Index) to manage series cardinality. TSI has its own LogFiles and IndexFiles, as well as an index merging/compaction process. Some InfluxDB 2.x docs describe L0 LogFiles and L1 IndexFiles; that is terminology for the TSI index compaction path, not a reason to call a LogFile a TSM data file.

When reading logs or configurations, identify which task is running:

- **TSM data compaction:** merges data blocks/TSM files and processes data tombstones.
- **TSI index compaction:** merges series index logs/index files.

If both run concurrently, CPU and I/O can both rise. Do not diagnose every log entry containing the word compaction as a single task.

## 4. Tombstones: Marking Deletes on Immutable Files

### 4.1. What Is a Tombstone?

A tombstone is metadata marking a series, key, or data interval as deleted within a TSM file. It tells the engine which portions of old data must be skipped on startup, query reads, or file rewrites during compaction.

A tombstone is neither a copy of the deleted data nor a new TSM file containing empty data. It is a deletion marker attached to affected TSM files.

### 4.2. Lifecycle of Deleting a Data Subset

When receiving a delete request in the TSM engine, the general sequence is:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as InfluxDB engine
    participant W as WAL / Cache
    participant F as FileStore
    participant T as TSM files
    C->>E: DELETE by measurement/series/time
    E->>W: Write delete entry to WAL
    E->>W: Remove matching data from cache
    E->>F: Write tombstones for affected TSM files
    F->>T: Mark blocks/series to skip
    Note over E,T: Queries omit deleted data
    E->>F: Schedule compaction
    F->>T: Read valid portion, drop tombstoned data
    F->>T: Write new TSM files and swap references
    Note over F,T: Old files and tombstones reclaimed once unreferenced
```

Implementation details can vary across versions, but the operational principle holds: deletes are logged first; deleted data is no longer returned; later compaction rewrites TSM files to physically remove the data.

### 4.3. How Do Queries Handle Tombstones?

Between logical deletion and compaction:

- The query engine may still read old TSM files.
- Tombstones are applied to skip deleted blocks or points.
- Valid points in the same file are still returned.
- Deleted data disappears from query results even though its bytes may still reside in old TSM files.

This allows InfluxDB to acknowledge deletes without synchronously rewriting huge files inline during DELETE processing.

### 4.4. Compaction Reclaims Data and Tombstones

When compaction processes affected TSM files:

1. Reads blocks of relevant series.
2. Applies tombstones to identify parts to drop.
3. Retains non-deleted points.
4. Writes valid blocks into new TSM files.
5. Updates FileStore so queries use the new file set.
6. Reclaims old TSM files and tombstone metadata once safely unreferenced.

If part of a TSM file's data remains valid, compaction cannot simply delete the whole old file—it must rewrite the retained portion. If all data in a shard passes retention and the shard qualifies as cold, the retention service can drop the entire shard group along with its TSM files rather than rewriting point by point.

## 5. Deletion Types in InfluxDB 1.x and 2.x

### 5.1. InfluxDB 1.x: DELETE, DROP SERIES, and DROP MEASUREMENT

InfluxQL provides several deletion scopes:

| Command | Scope | Impact on Series Index |
|---|---|---|
| DELETE | Deletes matching points in measurement/time/tag predicate | Does not automatically remove series from index |
| DROP SERIES | Deletes all points of matching series and removes series from index | Yes |
| DROP MEASUREMENT | Deletes all series and data of the measurement | Yes |
| DROP SHARD | Drops shard and shard metadata | Drops entire shard |

Example deleting points for a host over an interval:

```sql
DELETE FROM "cpu"
WHERE
    "host" = 'server-01'
    AND time >= '2024-01-01T00:00:00Z'
    AND time < '2024-01-02T00:00:00Z'
```

Remove all series of a host from the index:

```sql
DROP SERIES FROM "cpu"
WHERE "host" = 'server-01'
```

Drop an entire measurement:

```sql
DROP MEASUREMENT "cpu"
```

DROP commands have broad impact. Verify database, retention policy, measurement, and tag predicates before executing. InfluxQL DELETE does not support filtering by field in WHERE; deletion conditions are normally based on measurement, tags, and time.

### 5.2. InfluxDB 2.x: Bucket Delete API/CLI

InfluxDB 2.x uses buckets instead of databases/retention policies in the default model. Data can be deleted via:

- CLI influx delete.
- HTTP API POST /api/v2/delete.

CLI example:

```bash
influx delete \
  --bucket telemetry \
  --start '2024-01-01T00:00:00Z' \
  --stop '2024-01-02T00:00:00Z' \
  --predicate '_measurement="cpu" AND host="server-01"'
```

HTTP request example:

```http
POST /api/v2/delete?org=example-org&bucket=telemetry
Authorization: Token YOUR_API_TOKEN
Content-Type: application/json

{
  "start": "2024-01-01T00:00:00Z",
  "stop": "2024-01-02T00:00:00Z",
  "predicate": "_measurement=\"cpu\" AND host=\"server-01\""
}
```

In InfluxDB OSS 2.10, delete predicates support time range, measurement, and tags; deleting by field is not supported. After a delete request succeeds, data is no longer queryable yet remains on disk until compaction processes it.

Do not use InfluxQL DROP SERIES/DROP MEASUREMENT syntax to infer bucket delete CLI behavior across every release. Use the API and documentation for the exact version in operation.

### 5.3. Retention Differs from Point-by-Point Deletion

Retention policies in 1.x and bucket retention in 2.x specify how long data is kept. Once data expires, the engine can drop cold-eligible shards/shard groups along with associated TSM files.

This differs from DELETE:

- DELETE marks a subset of points inside files that may still hold valid data.
- Retention drops a time-based storage unit once a shard group qualifies.
- Retention is usually far more efficient for aging time-series data because no remaining points in the same shard need to be preserved.

In InfluxDB OSS 2.x, retention enforcement drops only cold shard groups. If you backfill data into an interval past retention, the backfilled data may stay on disk until the shard returns to cold state and the retention service runs again.

## 6. When Is Disk Space Actually Reclaimed?

### 6.1. Distinguishing Query Visibility from File Size

After DELETE completes:

| Observation | Likely State |
|---|---|
| SELECT no longer returns deleted points | Logical delete achieved |
| Tombstones still exist | Normal before compaction |
| TSM size has not decreased | Normal if not yet rewritten |
| Compaction is running | New files created, old files not yet immediately reclaimed |
| Compaction finished | Deleted data omitted from new TSM; old files/tombstones can be reclaimed |
| Retention drops shard group | Entire corresponding shard/TSM set removed from storage |

Space reported by the filesystem, dashboards, and monitoring tools can update at different times. FileStore must swap files safely; old files may be retained while active queries still hold references to them.

### 6.2. Why Can Large Deletes Fail to Shrink Disk Usage?

Common causes:

1. **Compaction has not run yet:** tombstones filter queries, but old TSM files have not been rewritten.
2. **Shard is still hot:** shard keeps receiving writes, so full compaction may wait for the cold duration.
3. **High write rate:** compactor cannot keep up with snapshots and new data.
4. **CPU/I/O throttling:** compaction throughput or concurrency is capped.
5. **TSM still holds valid data:** files are rewritten only to strip deleted portions, so space saved is less than the raw byte count of marked points.
6. **Retention not yet eligible:** shard group is not cold yet or has not passed the next retention check.
7. **Looking at the wrong volume/path:** WAL, TSM, logs, backups, or other data still consume disk.

### 6.3. Compaction Can Require Temporary Disk Space

Compaction creates new TSM files before replacing old ones. Therefore, during rewrites, total used space can temporarily increase or remain unchanged. If the disk is already nearly full, compaction can struggle when trying to write replacement files.

Capacity planning must account for:

- Active writes and WAL/cache snapshots.
- Current TSM files.
- New files generated during compaction.
- Tombstones and logs.
- Headroom for write bursts, backfills, and recovery.

Do not wait until a volume runs out of space to run massive deletes. Deleting data can require extra I/O and temporary space before freeing old capacity.

## 7. Tuning Compaction and Version-Specific Operations

### 7.1. Key Configuration Settings

Configuration names differ between 1.x and 2.x. Always check the actual configuration of the running binary:

| Purpose | InfluxDB 1.x | InfluxDB 2.x |
|---|---|---|
| Shard cold duration before full compaction | compact-full-write-cold-duration | storage-compact-full-write-cold-duration |
| Compaction throughput | compact-throughput | storage-compact-throughput |
| Burst throughput | compact-throughput-burst | storage-compact-throughput-burst |
| Concurrent compactions | max-concurrent-compactions | storage-max-concurrent-compactions |
| Cache snapshot when cold | cache-snapshot-write-cold-duration | storage-cache-snapshot-write-cold-duration |

Do not copy flag names verbatim between the two major versions. In InfluxDB OSS 1.x, compact-full-write-cold-duration typically defaults to 4 hours; cache snapshot cold duration typically defaults to 10 minutes. These are two distinct mechanisms: one governs full TSM compaction, while the other governs cache snapshots.

In InfluxDB OSS 2.x, storage settings usually carry the storage- prefix. v2 docs note that from 2.10 onward, storage-compact-throughput sets sustained throughput and storage-compact-throughput-burst sets burst throughput; in earlier releases, the burst setting controlled both levels.

### 7.2. Increasing Concurrency Is Not Always Faster

More concurrent compactions can clear backlogs faster if CPU and storage have spare capacity. However, if the disk is saturated or queries/writes contend for I/O, raising concurrency can:

- Increase query latency.
- Increase write latency.
- Increase queues and memory pressure.
- Cause compaction to contend with snapshots and TSI compaction.

Adjust one parameter at a time during an observed maintenance window. Compare compaction throughput, CPU, disk utilization, query latency, write latency, and free space before and after changes.

### 7.3. Signs of Compaction Backlog

| Sign | What to Inspect |
|---|---|
| Many small TSM files in a shard | Snapshots create files faster than level compaction merges them |
| Tombstones accumulate, disk stays flat | Deletes finished, but full compaction has not processed them |
| Periodic CPU/I/O spikes | Snapshots, level/full compaction, or TSI compaction running |
| Slow writes or growing cache | Ingestion exceeds snapshot/compaction capacity |
| Slow queries after many deletes | Queries still must inspect data and tombstones prior to rewrite |
| Disk grows after deletes | Compaction creating new files while old files still exist |

Do not conclude the compactor is broken simply because disk usage does not drop immediately after DELETE. Check shard age, write activity, cold duration settings, compaction speed, and file state.

## 8. Controlled Data Deletion Procedure

Before a large deletion:

1. Verify exact version, database/bucket, retention policy, and shard groups.
2. Verify predicate, time range, and estimated affected series/points.
3. Check backups/restore capability and command permissions.
4. Test on a small interval or lab database.
5. Execute deletes in reasonable batches if needed; avoid piling huge deletes onto the same shard.
6. Re-query to verify deleted data no longer appears in results.
7. Monitor compaction, tombstones, disk I/O, and free space over the following period.
8. Only declare disk reclaimed once filesystem/volume metrics confirm it.

### Never Manipulate Internal Files Directly

- Never delete `.tsm`, `.wal`, `.tombstone`, TSI LogFile, or IndexFile files using filesystem commands.
- Never edit, rename, or move files managed by FileStore.
- Never delete tombstones to "clean up" a directory; tombstones remain necessary so queries do not re-read deleted data.
- Never kill the process or detach storage while compaction is swapping files.
- Never run repair/inspect tools against a live data directory if documentation requires stopping the service or operating on an offline copy.

Internal files are part of a consistent state. External interference outside the engine can resurrect deleted data, lose valid points, or render shards unopenable.

## 9. Lab: Observing Tombstones and Compaction in InfluxDB 1.8

The lab uses a dedicated database tsm_lab. Do not run on a production database. Commands are InfluxQL for InfluxDB OSS 1.8.

### 9.1. Creating Sample Data

In the Influx CLI:

```sql
CREATE DATABASE "tsm_lab"
USE "tsm_lab"
```

Write three points to the same series:

```sql
INSERT cpu,host=server-01,region=west usage_idle=80.0,usage_system=20.0 1704067200000000000
INSERT cpu,host=server-01,region=west usage_idle=78.0,usage_system=22.0 1704070800000000000
INSERT cpu,host=server-01,region=west usage_idle=75.0,usage_system=25.0 1704074400000000000
```

Timestamps correspond to 2024-01-01 00:00, 01:00, and 02:00 UTC. Verify:

```sql
SELECT * FROM "cpu"
WHERE time >= '2024-01-01T00:00:00Z'
  AND time < '2024-01-01T03:00:00Z'
```

### 9.2. Deleting a Time Range

Delete the point in the first hour:

```sql
DELETE FROM "cpu"
WHERE "host" = 'server-01'
  AND time >= '2024-01-01T00:00:00Z'
  AND time < '2024-01-01T01:00:00Z'
```

Re-query the same window:

```sql
SELECT * FROM "cpu"
WHERE time >= '2024-01-01T00:00:00Z'
  AND time < '2024-01-01T03:00:00Z'
```

Results omit the 00:00 point; the 01:00 and 02:00 points remain. This verifies logical delete.

### 9.3. Observing Storage State

To understand the difference between logical delete and physical reclamation:

- Record TSM file count and sizes before deleting if the database already has TSM files.
- Run DELETE and confirm queries no longer return deleted points.
- Monitor shard and compaction in instance logs/metrics.
- After compaction completes, inspect the TSM file set and data directory size.

In a small lab, data may still live in cache/WAL before a snapshot produces TSM files. In that case, a separate tombstone file for the deleted point may not exist yet. Generate enough data and wait for a snapshot before inspecting the TSM path; do not assume every DELETE immediately produces a visible tombstone file.

### 9.4. Testing Full Series and Measurement Deletion

In the lab database:

```sql
DROP SERIES FROM "cpu"
WHERE "host" = 'server-01'
```

Or recreate sample data and try:

```sql
DROP MEASUREMENT "cpu"
```

Observe the difference: DROP SERIES removes series from the index; DROP MEASUREMENT deletes all series/data of the measurement and measurement metadata. These are broad-scope commands—use only in a lab database.

### 9.5. Comparing with Retention

In another test database, create a short retention policy and write data into an older shard. Once points exceed retention and the shard becomes cold-eligible, the retention service can drop the whole shard rather than marking points individually via DELETE.

Do not use DROP SHARD as a substitute for retention in routine operations. Retention policy/bucket retention is the automated lifecycle mechanism; DROP SHARD is a direct administrative action on a shard.

## 10. Reinforcement Exercises

### Exercise 1 — Snapshot or Full Compaction?

The cache hits the snapshot threshold and creates a new TSM file, yet the shard still has many old TSM files. Has full compaction occurred?

**Answer:** No. A snapshot converts cache/WAL data into a TSM file; level/full compaction continues merging existing TSM files and processing tombstones.

### Exercise 2 — Why Are Points Gone from Queries While Disk Does Not Shrink?

DELETE returns success and SELECT no longer returns points. TSM files retain their old sizes. Explain.

**Answer:** Tombstones excluded the data from query results. Read-only TSM files have not yet been rewritten; compaction must run to build new files without deleted points and reclaim old files.

### Exercise 3 — DELETE and DROP SERIES

In InfluxDB 1.x, how do these two commands differ?

**Answer:** DELETE removes matching points without removing series from the index; DROP SERIES deletes points of the series and removes the series from the index.

### Exercise 4 — Constructing the Right Delete Scope in InfluxDB 2.x

You need to delete measurement cpu with tag host=server-01 over a time range from bucket telemetry. What components should the predicate include?

**Answer:** _measurement="cpu" AND host="server-01"; start/stop define the time range via CLI/API. InfluxDB OSS 2.10 does not support delete predicates by field.

### Exercise 5 — Retention or DELETE?

You want to automatically remove all data older than 30 days. Which mechanism fits better?

**Answer:** Retention policy in 1.x or bucket retention in 2.x. This mechanism can drop expired shards/shard groups when cold instead of deleting point by point.

### Exercise 6 — Temporary Disk Growth After Deletion

Why can disk usage rise during compaction?

**Answer:** The engine builds replacement TSM files before old files are reclaimed. Temporary free space is required for the rewrite process.

### Exercise 7 — Confusing TSI and TSM

Logs report compaction of LogFile/IndexFile. Can you conclude TSM files are being merged?

**Answer:** No. LogFile/IndexFile are TSI index components; determine which compaction type is running before diagnosing TSM data files.

## 11. Post-Deletion Operations Checklist

- [ ] Verified exact major version: InfluxDB 1.x or 2.x.
- [ ] Verified database/bucket, retention policy, measurement, and time range.
- [ ] Selected the right mechanism: DELETE, DROP SERIES, DROP MEASUREMENT, or retention.
- [ ] Confirmed queries no longer return deleted data.
- [ ] Understood tombstones may persist until compaction runs.
- [ ] Checked shard hot/cold state and cold duration.
- [ ] Monitored TSM compaction and TSI index compaction separately.
- [ ] Ensured adequate free space for file rewrites.
- [ ] Used version-appropriate configuration names.
- [ ] Monitored CPU, I/O, write/query latency, and disk usage during/after compaction.
- [ ] Never manually deleted or edited internal files.
- [ ] Verified filesystem usage dropped before reporting space reclamation complete.

## 12. Takeaways and References

- InfluxDB 1.x and 2.x use TSM with WAL, cache, TSM files, and FileStore; TSM files are read-only.
- Snapshots move cache/WAL to TSM; level/full compaction merges TSM files and can remove tombstoned data.
- Tombstones make deleted data unqueryable before physical bytes are stripped from TSM.
- Compaction creates replacement files; disk space is reclaimed only once old files and tombstones are unreferenced.
- DELETE, DROP SERIES, and DROP MEASUREMENT have different scopes in InfluxQL 1.x; InfluxDB 2.x uses delete CLI/API with bucket, time range, and predicate.
- Retention drops expired shards/shard groups when cold; this differs from point-by-point deletion.
- TSM data compaction and TSI index compaction are two separate tasks.
- Compaction settings differ in name between 1.x and 2.x; from InfluxDB OSS 2.10 onward, sustained and burst throughput are separated.
- Never manually delete TSM/WAL/tombstone files or interfere with FileStore on the filesystem.

Official documentation:

1. [InfluxDB 1 OSS — In-memory indexing and the TSM](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/) — WAL, cache, TSM files, FileStore, compaction, tombstones, and queries.
2. [InfluxDB 2 OSS — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/) — WAL/cache/TSM/TSI and write flow.
3. [InfluxDB 2 OSS — Shards and shard groups](https://docs.influxdata.com/influxdb/v2/reference/internals/shards/) — shard lifecycle, hot/cold, compaction, and shard deletion.
4. [InfluxDB 1 OSS — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/) — cold duration, compaction throughput, and concurrency.
5. [InfluxDB 1 OSS — Manage your database using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/database_management/) — DELETE, DROP SERIES, DROP MEASUREMENT, and DROP SHARD.
6. [InfluxDB 2 OSS — Delete data](https://docs.influxdata.com/influxdb/v2/write-data/delete-data/) — CLI/API delete, predicates, and data remaining on disk until compaction runs.
7. [InfluxDB 2 OSS — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/) — storage cache snapshots, full compaction cold duration, throughput, and concurrency by version.