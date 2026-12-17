# Monitoring WAL, Cache, Compaction, and Disk Capacity in TSM

> **Chapter:** Operational Monitoring  
> **Scope:** Monitoring the health of the TSM storage engine in InfluxDB 1.x and 2.x across WAL, cache, snapshots, TSM file compaction, and filesystem capacity. This lesson focuses on reading the right metrics, detecting backlogs before writes are rejected, and building external monitoring so the database does not monitor only itself.
>
> **Learning Outcomes:** Describe the write path from WAL/cache to TSM; distinguish cache snapshots from level compaction; query TSM measurements in v1 `_internal`; read Prometheus storage metrics in v2; monitor data and WAL directories separately; use `influx_inspect report-disk` to analyze disk usage; and design trend-based alerts rather than single-value triggers.

## 1. Scoping TSM Correctly

TSM (Time-Structured Merge Tree) is the storage engine of InfluxDB 1.x and InfluxDB 2.x. Data is written to the WAL and cache first, then snapshotted into TSM files. TSM files are subsequently compacted into files further optimized for queries.

This lesson applies to:
- InfluxDB OSS 1.x and Enterprise 1.x using TSM.
- InfluxDB OSS 2.x using TSM.
- Self-hosted deployments with access to metrics endpoints and filesystems.

Do not apply TSM metrics verbatim to InfluxDB 3. InfluxDB 3 Core uses the Parquet storage engine; Enterprise also offers an upgraded storage engine. If your server is InfluxDB 3, consult the storage engine documentation and telemetry for that product.

### 1.1. Different Monitoring Surfaces Between v1 and v2

| Version | Storage Metric Source | Recommended Collection Method |
| --- | --- | --- |
| InfluxDB 1.x | _internal, /debug/vars, SHOW STATS | Telegraf inputs.influxdb reading /debug/vars; query _internal when investigating |
| InfluxDB 2.x | /metrics in Prometheus format | Prometheus scrape or Telegraf inputs.prometheus |
| InfluxDB 3.x | Separate storage telemetry, not TSM metrics | Do not use the tsm1_* queries in this lesson |

Do not confuse endpoints:
- InfluxDB 1.x uses `/debug/vars` to obtain TSM statistics exported via expvar.
- InfluxDB 1.x also exposes `/metrics` for Go runtime metrics; do not treat this endpoint as a complete replacement for TSM measurements in `/debug/vars`.
- InfluxDB 2.x exposes `/metrics` with Prometheus storage metrics such as `storage_wal_size` and `storage_compactions_active`.
- InfluxDB 2.x does not use the `_internal` database as v1's default internal metrics store.

### 1.2. Why Monitor Externally?

A database should never be the sole repository proving it is healthy. If the server stops, the filesystem fills up, or the WAL fails to write, dashboards hosted on that same instance may disappear as well.

~~~text
InfluxDB node (v1 / v2)        Host OS
       |                         |
       | /debug/vars or /metrics | disk, inode, CPU, memory, I/O
       +------------+------------+
                    |
                    v
            Telegraf / Prometheus
                    |
                    v
       External monitoring backend
                    |
                    v
        Dashboard + alerting + on-call
~~~

Store monitoring data in an independent system or at least in a separate failure domain. For v1, InfluxData recommends using Telegraf to read `/debug/vars` to avoid the overhead of storing all internal metrics inside the production database itself.

---

## 2. Understanding the Write Path: WAL, Cache, Snapshot, and TSM

These four components are linked yet represent distinct states of data.

~~~text
HTTP write request
       |
       v
Parse / validate Line Protocol
       |
       v
Append WAL segment + fsync
       |
       +------------------------------+
       |                              |
       v                              v
In-memory cache                 Durable WAL on disk
       |                              |
       +---------------+--------------+
                       |
                       v
               Cache snapshot
                       |
                       v
                  TSM Level 1
                       |
                       v
              Level 1 -> Level 2
                       |
                       v
              Level 2 -> Level 3
                       |
                       v
              Level 3 -> Level 4
                       |
                       v
          Full / index optimization compaction
~~~

### 2.1. WAL (Write-Ahead Log)

The WAL is a sequential append area that protects data if the process or host crashes.

Basic path:
1. InfluxDB receives and validates the write request.
2. Data is appended to a WAL segment.
3. Data is fsynced to disk.
4. The in-memory cache is updated.
5. The server returns success once the write is durably recorded per engine rules.

In InfluxDB 1.x, the WAL is organized into sequential segments; storage engine documentation notes a 10 MB segment closes and rolls to a new segment. Do not use this segment size as an alert threshold for total WAL size: total usage depends on shard count, ingest rate, and snapshot progress.

Short-term WAL growth is normal. Continuous WAL growth while the cache does not snapshot or TSM files are not created is a sign requiring investigation.

### 2.2. In-Memory Cache

The cache holds a copy of newly written data not yet fully snapshotted into TSM files. The cache allows queries to read recent data without waiting for compaction to finish.

Points to monitor:
- Current cache size.
- Rate of data entering the cache.
- Rate at which the cache is snapshotted and freed.
- Active snapshot count.
- Write errors or dropped writes.
- Time since the last snapshot.

The cache is bounded. If the cache hits `cache-max-memory-size` and snapshots cannot free space fast enough, the engine may reject new writes to protect memory.

### 2.3. Cache Snapshot Is Not Level Compaction

Snapshotting converts data from the cache/WAL into the first TSM file. Once the snapshot is written and installed, the corresponding WAL segments can be freed.

Level compaction processes existing TSM files:
- Level 1 compaction merges small files.
- Subsequent levels merge data into larger, more optimized files.
- Full compaction and index optimization may run once a shard qualifies or has stopped receiving writes for a period.

Thus, two distinct situations require different diagnostics:

| Symptom | Area to Check First |
| --- | --- |
| WAL growing, cache growing, snapshots not progressing | WAL/cache snapshot path |
| WAL stable but TSM file count and compaction queue growing | Level compaction |
| TSM file count rising while queue stays flat and shard is ingesting | May be normal operation; check trends and file sizes |
| Disk nearly full, compaction failing | Filesystem capacity, temp space, and compaction throughput |
| Writes rejected due to cache maximum memory size | Per-shard cache limit, snapshot throughput, and ingest rate |

### 2.4. TSM File Store

TSM files are a read-optimized storage format compressed by series and time order. FileStore manages installing new files and removing obsolete files after compaction.

A shard can hold many TSM files. A high file count does not automatically indicate an error; what matters is:
- Whether the file count keeps growing rapidly.
- Whether the compaction queue drains.
- Whether file sizes show an abnormal distribution.
- Whether query latency and disk I/O degrade.
- Whether compaction or disk-full errors occur.

---

## 3. Core Metric Set to Monitor

You do not need to put every field on the primary dashboard. Start with metrics that directly reflect write health, snapshotting, compaction, and disk headroom.

| Area | v1 Metric | v2 Metric | Meaning |
| --- | --- | --- | --- |
| WAL size | tsm1_wal.currentSegmentDiskBytes, oldSegmentsDiskBytes | storage_wal_size | Data remaining in WAL |
| WAL errors | tsm1_wal.writeErr | storage_wal_writes_err | WAL write errors |
| Cache memory | tsm1_cache.memBytes | storage_cache_inuse_bytes | RAM currently used by cache |
| Snapshot | tsm1_cache.snapshotCount, cacheAgeMs, cachedBytes | storage_cache_latest_snapshot, storage_cache_disk_bytes | Snapshot activity |
| Cache write errors | tsm1_cache.writeErr, writeDropped | storage_cache_writes_err, storage_cache_writes_dropped | Failed or dropped writes |
| Compaction queue | tsm1_engine.*CompactionQueue | storage_compactions_queued | Pending compaction jobs |
| Compaction active | tsm1_engine.*CompactionsActive | storage_compactions_active | Running compactions |
| Compaction errors | tsm1_engine.*CompactionErr | storage_compactions_failed | Failed compactions |
| TSM file count | tsm1_filestore.numFiles | storage_tsm_files_total | Number of TSM files |
| TSM bytes | tsm1_filestore.diskBytes | storage_tsm_files_disk_bytes | Size of TSM files |
| Shard bytes | shard.diskBytes | storage_shard_disk_size | Size per shard |
| Filesystem free | Host OS / Telegraf disk | Host OS / node exporter | Remaining capacity and inodes |

Counters typically increase monotonically from process startup. When calculating error rates or throughput, use deltas/rates over a time interval; do not alert simply because a counter has a non-zero value accumulated days ago.

---

## 4. InfluxDB 1.x: Reading Internal Metrics

### 4.1. TSM Measurements in _internal

By default, InfluxDB 1.x writes internal runtime/performance metrics to the `_internal` database. The default retention policy `DEFAULT` for `_internal` is 7 days; the default monitor store interval is 10 seconds.

Main measurements:

| Measurement | Key Fields | Interpretation |
| --- | --- | --- |
| tsm1_cache | memBytes, diskBytes, cachedBytes, cacheAgeMs, snapshotCount, WALCompactionTimeMs, writeDropped, writeErr, writeOk | Cache RAM, snapshots, throughput, and errors |
| tsm1_wal | currentSegmentDiskBytes, oldSegmentsDiskBytes, writeErr, writeOk | WAL size and errors |
| tsm1_filestore | diskBytes, numFiles | TSM file store |
| tsm1_engine | tsmLevel1/2/3CompactionQueue, tsmFullCompactionQueue, tsmOptimizeCompactionQueue, Active, Err, Duration | Compaction queues, active jobs, errors, and duration |
| shard | diskBytes, path, walPath, database, retentionPolicy, id | Data + WAL size per shard |

Series appear only after the corresponding subsystem has run at least once. Thus, a measurement without data does not necessarily mean the metric is zero or the engine is idle.

### 4.2. Checking Cache and Snapshots

InfluxQL example:

~~~sql
SELECT
  last(memBytes) AS cache_mem_bytes,
  last(diskBytes) AS snapshot_disk_bytes,
  last(cacheAgeMs) AS cache_age_ms,
  last(snapshotCount) AS snapshot_count,
  last(writeDropped) AS writes_dropped,
  last(writeErr) AS write_errors,
  last(writeOk) AS writes_ok
FROM _internal.monitor.tsm1_cache
WHERE time > now() - 15m
GROUP BY host, path
~~~

How to read:
- `memBytes`: cache RAM usage at sample time.
- `diskBytes`: disk size of snapshots, not the total TSM file store.
- `cachedBytes`: cumulative counter of bytes written to snapshots.
- `cacheAgeMs`: time in milliseconds since the last snapshot at sample time.
- `snapshotCount`: active snapshots; documentation describes a healthy system as typically around 0–1.
- `writeDropped`: writes dropped due to timeout.
- `writeErr`: failed writes.
- `writeOk`: successful writes.

A large `cacheAgeMs` alone does not prove snapshots are stuck; the shard may simply receive few writes. Treat it as abnormal only when combined with rising `memBytes`, rising WAL, persistently high `snapshotCount`, or write errors.

`cachedBytes` is a cumulative counter updated when snapshots are created. Take the difference in `cachedBytes` between two samples and divide by the elapsed seconds to estimate snapshot throughput. Compare this rate against the rate of data entering the cache: if ingest persistently outpaces snapshot throughput over a long period, cache/WAL backlogs will grow.

### 4.3. Checking WAL

~~~sql
SELECT
  last(currentSegmentDiskBytes) AS current_wal_bytes,
  last(oldSegmentsDiskBytes) AS old_wal_bytes,
  last(writeErr) AS wal_write_errors,
  last(writeOk) AS wal_write_ok
FROM _internal.monitor.tsm1_wal
WHERE time > now() - 15m
GROUP BY host, path
~~~

`currentSegmentDiskBytes` is the size of the currently open segment; `oldSegmentsDiskBytes` is the size of older segments. These two values track WAL per shard path.

Do not sum across multiple hosts if a dashboard shows a cluster and metrics were collected from every node; distinguish node, shard, and path before aggregating.

### 4.4. Checking the TSM File Store

~~~sql
SELECT
  last(diskBytes) AS tsm_disk_bytes,
  last(numFiles) AS tsm_file_count
FROM _internal.monitor.tsm1_filestore
WHERE time > now() - 15m
GROUP BY host, path
~~~

`diskBytes` is the size of the TSM file store. `numFiles` is the total number of TSM files in that file store.

If `numFiles` rises steadily, correlate with the compaction queue. If `numFiles` drops after a major compaction pass, that is typically normal behavior.

### 4.5. Checking Compaction Queues and Errors

~~~sql
SELECT
  last(tsmLevel1CompactionQueue) AS level1_queue,
  last(tsmLevel1CompactionsActive) AS level1_active,
  last(tsmLevel1CompactionErr) AS level1_errors,
  last(tsmLevel2CompactionQueue) AS level2_queue,
  last(tsmLevel2CompactionsActive) AS level2_active,
  last(tsmLevel2CompactionErr) AS level2_errors,
  last(tsmLevel3CompactionQueue) AS level3_queue,
  last(tsmLevel3CompactionsActive) AS level3_active,
  last(tsmLevel3CompactionErr) AS level3_errors,
  last(tsmFullCompactionQueue) AS full_queue,
  last(tsmFullCompactionsActive) AS full_active,
  last(tsmFullCompactionErr) AS full_errors,
  last(tsmOptimizeCompactionQueue) AS optimize_queue,
  last(tsmOptimizeCompactionsActive) AS optimize_active,
  last(tsmOptimizeCompactionErr) AS optimize_errors
FROM _internal.monitor.tsm1_engine
WHERE time > now() - 15m
GROUP BY host, path
~~~

`Queue` fields show pending compactions; `Active` fields show running compactions; `Err` fields are cumulative error counters.

`Duration` fields in `tsm1_engine` are recorded in nanoseconds and represent cumulative wall-clock time spent on each compaction type. To assess trends, compare deltas between two timestamps instead of treating total duration as the latency of a single active compaction.

### 4.6. Size by Shard

The `shard` measurement has a `diskBytes` field. According to InfluxDB documentation, this size includes both the data directory and WAL directory of the shard.

~~~sql
SELECT last(diskBytes) AS shard_disk_bytes
FROM _internal.monitor.shard
WHERE time > now() - 15m
GROUP BY host, database, retentionPolicy, id, path, walPath
~~~

Do not add `shard.diskBytes` to `tsm1_filestore.diskBytes` and WAL bytes and call the sum total capacity; `shard.diskBytes` already encompasses data and WAL, whereas the other two measurements offer detailed views of each portion.

### 4.7. _internal Has Overhead

InfluxData recommends against using `_internal` as long-term metrics storage in busy production clusters because it adds extra writes and overhead to the very cluster being monitored.

v1 defaults:
- `monitor.store-enabled = true`.
- `monitor.store-database = _internal`.
- `monitor.store-interval = 10s`.
- `_internal` `DEFAULT` retention policy is 7 days.

In production, prefer Telegraf collecting `/debug/vars` and shipping to an independent monitoring backend. You can disable `store-enabled` after deploying and verifying external collection. Never disable `_internal` before external monitoring is live and persisting data.

---

## 5. InfluxDB 2.x: Reading Prometheus Storage Metrics

InfluxDB OSS 2.x uses the TSM storage engine and exposes:

~~~text
http://localhost:8086/metrics
~~~

The endpoint returns Prometheus text exposition format. Metrics can carry labels such as `bucket`, `engine`, `shard id`, `path`, and `walPath`. Metric names and labels must be verified from the running server itself; do not hard-code bucket/shard IDs from documentation examples.

### 5.1. WAL Metrics

| Metric | Type | Meaning |
| --- | --- | --- |
| storage_wal_size | Gauge | WAL size per shard |
| storage_wal_writes | Counter | Total WAL write attempts |
| storage_wal_writes_err | Counter | Total failed WAL writes |

PromQL examples:

~~~promql
sum by (bucket, id) (storage_wal_size)
~~~

WAL write errors over 5 minutes:

~~~promql
increase(storage_wal_writes_err[5m])
~~~

If WAL size grows persistently, correlate with cache snapshots, compaction, and write throughput. WAL size should not be interpreted in isolation: an ingest burst can temporarily swell the WAL before snapshots complete.

### 5.2. Cache Metrics

| Metric | Type | Meaning |
| --- | --- | --- |
| storage_cache_inuse_bytes | Gauge | RAM currently used by cache |
| storage_cache_disk_bytes | Gauge | Size of latest snapshot |
| storage_cache_latest_snapshot | Gauge | Unix timestamp of latest snapshot |
| storage_cache_writes_dropped | Counter | Writes with dropped points |
| storage_cache_writes_err | Counter | Failed cache writes, including writes with dropped points |
| storage_cache_writes_total | Counter | Total writes into cache |

PromQL examples:

~~~promql
storage_cache_inuse_bytes
~~~

Dropped writes in 5 minutes:

~~~promql
increase(storage_cache_writes_dropped[5m])
~~~

Write errors in 5 minutes:

~~~promql
increase(storage_cache_writes_err[5m])
~~~

`storage_cache_inuse_bytes` is current RAM usage per shard. Do not compare the sum across all shards against `cache-max-memory-size` as if it were an instance-wide cap; in TSM v1/v2 configuration, `cache-max-memory-size` is a per-shard cache limit.

### 5.3. Compaction Metrics

| Metric | Type | Meaning |
| --- | --- | --- |
| storage_compactions_active | Gauge | Active compactions by level |
| storage_compactions_queued | Gauge | Queued compactions by level |
| storage_compactions_duration_seconds | Histogram | Duration distribution of compactions recorded since process startup |
| storage_compactions_failed | Counter | Failed compactions by level |

PromQL examples:

~~~promql
sum by (bucket, id, level) (storage_compactions_active)
~~~

~~~promql
sum by (bucket, id, level) (storage_compactions_queued)
~~~

~~~promql
increase(storage_compactions_failed[15m])
~~~

Queue differs from active:
- Continuously growing queue: work is scheduled faster than it finishes.
- Active at 0 while queue keeps growing: the compactor may be resource-throttled, errored, or lacking available workers.
- High active count is not automatically an error; active compaction may simply reflect normal work.
- Rising failed counts signal the need to check logs, disk capacity, and I/O.

### 5.4. TSM File and Shard Metrics

| Metric | Type | Meaning |
| --- | --- | --- |
| storage_tsm_files_disk_bytes | Gauge | TSM file size per shard |
| storage_tsm_files_total | Gauge | TSM file count per shard |
| storage_shard_disk_size | Gauge | Shard size |
| storage_shard_write_count | Counter | Write requests into shard |
| storage_shard_write_dropped_sum | Counter | Dropped points count |
| storage_shard_write_err_count | Counter | Failed write requests count |
| storage_shard_write_err_sum | Counter | Points belonging to failed write requests |

PromQL:

~~~promql
sum by (bucket, id) (storage_tsm_files_disk_bytes)
~~~

~~~promql
sum by (bucket, id) (storage_tsm_files_total)
~~~

~~~promql
increase(storage_shard_write_dropped_sum[5m])
~~~

`storage_tsm_files_disk_bytes` does not include all filesystem consumption such as logs, backups, or temporary files. Monitor host filesystems separately.

### 5.5. Collecting InfluxDB 2 Metrics with Telegraf

Telegraf uses `inputs.prometheus` to scrape `/metrics`:

~~~toml
[[inputs.prometheus]]
  urls = ["http://127.0.0.1:8086/metrics"]
  metric_version = 1
~~~

You can add tags to identify the node:

~~~toml
[global_tags]
  service = "influxdb"
  environment = "production"
  node_role = "database"
~~~

Point the output to an independent monitoring backend. Protect `/metrics` with network policies, firewalls, and version-appropriate authentication; never expose debug/metrics endpoints to the public Internet.

---

## 6. Monitoring Filesystems: Data Directory, WAL Directory, and Inodes

Metrics inside InfluxDB report shard and file store sizes. They do not replace checking actual filesystem space.

### 6.1. Identifying the Correct Mount Points

InfluxDB 1.x defaults:
- Data directory: `/var/lib/influxdb/data`.
- WAL directory: `/var/lib/influxdb/wal`.

InfluxDB 2.x uses its own engine layout under the configured data and WAL paths of the instance. Do not assume every installation shares the same paths; check the active configuration or `path`/`walPath` labels in metrics.

If data and WAL reside on two separate filesystems:
- Track free bytes separately per mount.
- Track inodes separately per mount.
- Ensure both filesystems maintain adequate headroom.
- Alert if the WAL mount fills up even when the data mount has plenty of free space.

In InfluxDB Enterprise, hinted handoff (HH) may use a separate directory/disk queue outside shard data and WAL. If a cluster uses HH, include the HH queue path in capacity monitoring; Enterprise measurements such as `hh_node`, `hh_database`, and `hh_processor` provide `queueTotalSize` or `queueBytes` for tracking. Do not mistakenly add HH bytes to `tsm1_filestore` or `tsm1_wal`.

### 6.2. Inspecting with OS Tools

Linux:

~~~bash
df -h /var/lib/influxdb/data
df -h /var/lib/influxdb/wal
df -i /var/lib/influxdb/data
df -i /var/lib/influxdb/wal
~~~

Directory sizes:

~~~bash
du -sh /var/lib/influxdb/data
du -sh /var/lib/influxdb/wal
~~~

These commands help distinguish:
- Filesystem out of bytes.
- Filesystem out of inodes.
- Rapid data directory growth.
- Abnormal WAL directory bloat.

Do not use total directory size as a substitute for filesystem free bytes. A filesystem may be nearly full even when the data directory is small if logs, backups, or other apps share the mount.

### 6.3. Using influx_inspect report-disk

InfluxDB 1.x provides `influx_inspect` to analyze TSM files. `report-disk` summarizes:
- Total TSM size.
- Shard count.
- TSM file count.
- Size and file count per shard.
- With `-detailed`: usage by database, retention policy, and measurement.

Example:

~~~bash
influx_inspect report-disk /var/lib/influxdb/data
~~~

Detailed breakdown by measurement:

~~~bash
influx_inspect report-disk -detailed /var/lib/influxdb/data
~~~

The output highlights which database/retention policy/measurement accounts for most TSM storage, which is useful for capacity planning.

Notes:
- `report-disk` analyzes TSM files in the data directory; it does not replace measuring the WAL directory.
- On a new instance or with very little data, output may show no TSM usage until data flushes from WAL to TSM.
- Use an `influx_inspect` version compatible with your InfluxDB version and appropriate read permissions.
- Never manually edit/delete raw TSM files via filesystem operations to reclaim space.

### 6.4. Estimating Time Remaining Until Full

A simple estimate:

~~~text
runway_days =
  free_bytes / average_daily_growth_bytes
~~~

Example:
- Filesystem has 600 GB free.
- Average growth is 30 GB/day.
- Runway is roughly 20 days.

This is only a linear estimate. When planning, account for:
- Peak ingest and seasonality.
- Compaction needing temporary space to write new files before old files are deleted.
- Retention cleanup not always freeing disk space at the exact moment data expires.
- WAL backlog during slow snapshots.
- Backups, logs, and other workloads on the same mount.
- Inode growth when many small files exist.

Set alerts based on runway and the time required to expand volumes, not solely on a fixed utilization percentage.

---

## 7. TSM Parameters Affecting WAL, Cache, and Compaction

The following values are defaults documented for current InfluxDB OSS v1. Re-verify against your node's version and config before making changes.

| Parameter | Default | Effect |
| --- | --- | --- |
| cache-max-memory-size | 1g | RAM cache limit per shard before writes are rejected |
| cache-snapshot-memory-size | 25m | Memory threshold to snapshot cache into TSM |
| cache-snapshot-write-cold-duration | 10m | Snapshot cache when shard has no writes/deletes for this duration |
| compact-full-write-cold-duration | 4h | Full-compact shard when idle from writes/deletes long enough |
| max-concurrent-compactions | 0 | 0 uses 50% of CPU cores at runtime for full/level compactions |
| compact-throughput | 48m | Bytes/second limit written to disk by TSM compactions |
| compact-throughput-burst | 48m | Short-term burst throughput limit |
| wal-fsync-delay | 0s | Coalescing window for fsyncs; docs recommend 0–100ms for non-SSD disks |

### 7.1. Cache Memory Limit

`cache-max-memory-size` is a per-shard cache limit. Raising it from `1g` to `2g`:
- Allows a shard to hold a larger cache before rejecting writes.
- Increases potential total memory consumption according to active shard count.
- If snapshots remain slow, merely raising the limit delays failures rather than fixing the root cause.
- Can starve the node of RAM needed for queries, indexes, and other subsystems.

Increase it only after confirming snapshot throughput can keep up and host RAM has headroom.

### 7.2. Snapshot Threshold and Cold Duration

`cache-snapshot-memory-size` controls the memory threshold triggering a snapshot. Lowering it triggers more frequent snapshots and lowers cache memory usage, at the cost of more TSM writes and I/O.

`cache-snapshot-write-cold-duration` triggers a snapshot when a shard receives no writes/deletes for a set duration. This helps idle shards flush remaining cached data.

Do not tune these two values based on a single `snapshotCount` sample. Track `memBytes`, `cachedBytes`, `diskBytes`, WAL size, and write rate over time.

### 7.3. Compaction Concurrency and Throughput

`max-concurrent-compactions` controls how many full/level compactions run concurrently. `0` uses 50% of CPU cores at runtime; this parameter does not apply to cache snapshotting.

`compact-throughput` and `compact-throughput-burst` throttle how fast compaction writes to disk.

Increasing concurrency or throughput can:
- Drain compaction backlogs faster.
- Increase CPU and disk write pressure.
- Contend for I/O with queries and ingest.
- Raise latency for other workloads.

Lowering concurrency can protect queries/ingest during peak hours at the cost of longer backlogs. Tune based on benchmarks and disk I/O profiles rather than a single value across all nodes.

### 7.4. WAL fsync Delay

`wal-fsync-delay` allows batching multiple fsync calls. InfluxData documentation recommends 0–100ms for non-SSD disks experiencing WAL contention.

Increasing the delay can boost throughput on slower disks while adding latency before writes are fsynced. Do not change it on SSDs just to experiment; measure write latency and durability requirements first.

---

## 8. Correlation Analysis to Find Bottlenecks

Never diagnose a component in isolation. Combine at least two or three related signals.

| Simultaneous Observations | Likely Issue | Investigation Direction |
| --- | --- | --- |
| WAL growing + cache memBytes growing + snapshotCount persistent | Snapshots not draining cache/WAL fast enough | Disk latency, snapshot errors, write pressure |
| WAL growing + writeErr increasing | WAL disk or filesystem encountering errors | Disk free/inodes, permissions, I/O errors, logs |
| Cache writeDropped increasing | Cache hit limit or write timeout | Per-shard cache limit, snapshot throughput |
| Compaction queue growing + high active + busy CPU/disk | Compaction cannot keep pace with ingest | Throughput, concurrency, storage IOPS |
| Compaction queue growing + active at 0 | Compactor stuck or failing | Error counters, process logs, disk full |
| TSM numFiles growing + queue growing | File accumulation outpacing compaction | Compactor health, disk capacity, ingest rate |
| TSM bytes growing while WAL is stable | Data is snapshotting; growth may be normal ingest | Retention, compression, shard growth |
| Disk free dropping while shard diskBytes is stable | Space consumed by logs, backups, temp, or other processes | OS-level `du`, mount usage |
| High cacheAgeMs while cache is small and WAL is stable | Shard receives few writes; likely normal | Check write rate before alerting |
| Compaction errors rising + low disk free | Compaction lacks space or hits I/O errors | Safely free space, inspect filesystem |

### 8.1. Snapshot Backlog vs. Compaction Backlog

Example A — snapshot backlog:
- `currentSegmentDiskBytes` and `oldSegmentsDiskBytes` rise.
- `memBytes` rises.
- `snapshotCount` stays elevated.
- `cachedBytes` does not rise proportionally.
- `writeDropped` begins climbing.

Inspect the cache snapshot path and disk write errors first.

Example B — level compaction backlog:
- WAL does not grow abnormally.
- TSM `numFiles` rises.
- `tsmLevel1/2/3CompactionQueue` rises.
- Active compactions may be high.
- Disk write throughput and CPU rise.

Inspect compaction throughput/concurrency and disk I/O. Do not raise `cache-max-memory-size` to treat a level compaction backlog.

### 8.2. Distinguishing Counters and Gauges

| Type | Examples | How to Read |
| --- | --- | --- |
| Gauge | memBytes, diskBytes, snapshotCount, compaction queue, active | Instantaneous value at measurement time |
| Counter | writeErr, writeOk, compactions, compaction errors, WAL writes | Cumulative increment; use delta/rate |
| Histogram | storage_compactions_duration_seconds | Time distribution across buckets |

Do not alert just because the `writeErr` counter is 1000; that total may have accumulated days earlier. Alert when the counter increases over a short window or when the rate crosses operational thresholds.

---

## 9. Building an Operational Dashboard

An effective dashboard should include four groups sharing the same time range and host/node/shard filters.

### 9.1. WAL Panel

Display:
- WAL bytes per shard.
- Current and old segment bytes for v1.
- WAL write errors.
- WAL growth rate.
- Filesystem free bytes on the WAL mount.

Plot WAL alongside write throughput. WAL growth during an ingest surge is not necessarily abnormal; sustained WAL growth after ingest drops is a notable warning sign.

### 9.2. Cache/Snapshot Panel

Display:
- Cache memory bytes.
- Snapshot disk bytes.
- Cache age.
- Snapshot count.
- Cache write errors/dropped writes.
- Timestamp of the latest snapshot for v2.

In v1, `cacheAgeMs` is in milliseconds. In v2, `storage_cache_latest_snapshot` is a Unix timestamp; the dashboard should format it into a readable time.

### 9.3. Compaction Panel

Display:
- Queue depth by level.
- Active compactions by level.
- Compaction errors.
- Compaction duration histogram.
- TSM file count.
- TSM disk bytes.
- CPU and disk write latency.

Do not merge all levels into one line if you need to see which level has a backlog. Keep the `level` label on the dashboard.

### 9.4. Capacity Panel

Display:
- Free bytes on the data mount.
- Free bytes on the WAL mount.
- Free inodes.
- TSM bytes.
- WAL bytes.
- Shard bytes.
- Daily disk growth rate.
- Estimated runway.

The capacity panel should have alerts independent of InfluxDB metrics. If the database stops, node exporter/Telegraf on the host can still report a full filesystem.

---

## 10. Configuring Collection with Telegraf

### 10.1. InfluxDB 1.x: inputs.influxdb

Telegraf `inputs.influxdb` reads JSON from `/debug/vars`:

~~~toml
[[inputs.influxdb]]
  urls = ["http://127.0.0.1:8086/debug/vars"]
  timeout = "5s"
~~~

The plugin emits measurements prefixed with `influxdb_`, such as:
- `influxdb_tsm1_cache`.
- `influxdb_tsm1_wal`.
- `influxdb_tsm1_filestore`.
- `influxdb_tsm1_engine`.
- `influxdb_shard`.

Corresponding fields retain the metric names from `/debug/vars`. Run `telegraf --test` to verify the plugin gathers data before enabling the service.

### 10.2. InfluxDB 2.x: inputs.prometheus

~~~toml
[[inputs.prometheus]]
  urls = ["http://127.0.0.1:8086/metrics"]
  metric_version = 1
~~~

You can add tags to identify the node:

~~~toml
[global_tags]
  service = "influxdb"
  environment = "production"
  node_role = "database"
~~~

Point the output to an independent monitoring backend. Protect `/metrics` with network policies, firewalls, and version-appropriate authentication; never expose debug/metrics endpoints to the public Internet.

### 10.3. Collecting Filesystems Separately

Telegraf example:

~~~toml
[[inputs.disk]]
  mount_points = [
    "/var/lib/influxdb/data",
    "/var/lib/influxdb/wal"
  ]
  ignore_fs = ["tmpfs", "devtmpfs", "overlay"]

[[inputs.diskio]]
  devices = ["sda", "nvme0n1"]
~~~

Device names are illustrative only. Identify exact block devices on the host before configuring. The `disk` input collects filesystem capacity; `diskio` monitors device throughput and I/O timing.

### 10.4. Sending to an Independent Monitoring Backend

Telegraf's output should target a monitoring backend separate from the monitored InfluxDB instance. If using InfluxDB as the backend, that database must run on an independent node/cluster or failure domain.

Ensure:
- TLS and authentication are configured.
- Tokens grant write permissions only to the monitoring database/bucket.
- Telegraf does not write monitoring metrics back into the measured instance itself if doing so adds appreciable load.
- Separate alerts fire if the Telegraf agent or metrics delivery pipeline stops.

---

## 11. Operational Alerting

Alert thresholds must reflect the node's baseline and growth rate. The following conditions are logic templates; calibrate them for your capacity, retention, ingest rate, and SLA.

### 11.1. WAL Backlog

Alert when:
- WAL bytes climb continuously across multiple intervals.
- Cache memory also climbs.
- Snapshot timestamp stops advancing or `snapshotCount` stays elevated.
- Write errors/dropped writes appear.

A static rule like `WAL > 1 GB` does not fit every shard. A high-ingest shard may legitimately hold more WAL than a small shard; prefer growth rate, runway, and correlation with snapshots.

### 11.2. Cache Pressure

Alert when:
- Cache memory approaches the per-shard cache limit.
- `writeDropped` or `writeErr` increases over 5 minutes.
- Cache grows while snapshot throughput lags behind.
- `snapshotCount` stays abnormally prolonged.

Rising `writeDropped` demands immediate attention because points are already being discarded. Do not wait for disk exhaustion before investigating.

### 11.3. Compaction Backlog

Alert when:
- Queue depth for a level climbs steadily.
- Queue fails to drain even while active compactions run.
- Compaction errors increase.
- TSM file count climbs rapidly alongside disk usage and query latency.

Compaction queues can rise temporarily during ingest bursts. Use sustained hold durations and trends instead of alerting the moment a queue becomes non-zero.

### 11.4. Disk Capacity

Alert on:
- Free bytes.
- Free inodes.
- Runway days.
- Growth rate.
- Headroom required for compaction and backups.

Example severity tiers:
- WARN when runway drops below the time needed to expand the volume and remediate.
- CRIT when the filesystem nears byte/inode exhaustion or the write path starts failing.

Do not enforce 80%/90% as rigid thresholds for every volume. A small fast-growing volume may require earlier warning; a large slow-growing volume may still have plenty of runway at high utilization percentages.

---

## 12. Troubleshooting Runbook

### 12.1. WAL Continuously Growing

1. Check WAL bytes per shard/path.
2. Check cache `memBytes`, `cacheAgeMs`, and `snapshotCount`.
3. Check `tsm1_cache.writeErr`/`writeDropped` or the corresponding v2 metrics.
4. Check disk free, inodes, and I/O latency on the WAL mount.
5. Check InfluxDB logs for snapshot/fsync errors.
6. Compare ingest rate against snapshot throughput.
7. If snapshots are stalled, resolve disk/permission/I/O issues before raising cache limits.

Never delete WAL files manually to free space. The WAL holds recovery data; deleting files can cause data loss or prevent shards from starting properly.

### 12.2. Cache Hitting Limit and Rejecting Writes

1. Identify which shard has rising cache usage.
2. Check whether cache snapshots are running or failing.
3. Check disk write latency and remaining free space.
4. Check whether ingest rate spiked unexpectedly.
5. Review `cache-snapshot-memory-size` and `cache-snapshot-write-cold-duration`.
6. Consider raising `cache-max-memory-size` only after verifying total host RAM headroom and a healthy snapshot path.

Raising the cache limit will not fix a full disk or broken snapshots. It only delays when writes begin failing.

### 12.3. Compaction Queue Not Draining

1. Check queue/active/error per level.
2. Check CPU and disk I/O.
3. Check free bytes so compaction can create new files.
4. Check logs for compaction errors.
5. Compare ingest rate against compaction throughput.
6. If needed, tune `max-concurrent-compactions` or `compact-throughput` in staging.
7. Monitor query latency and ingest latency after changes.

Do not trigger numerous manual compactions or delete TSM files to shrink the queue unless following a version-specific runbook.

### 12.4. Filesystem Nearly Full

1. Identify which mount is filling: data or WAL.
2. Check bytes and inodes.
3. Check TSM usage via `influx_inspect report-disk`.
4. Check WAL usage via metrics and OS `du`.
5. Check logs, backups, and temporary files.
6. Identify which retention policy/shard consumes the most space.
7. Expand the volume or clean up non-database files per administrative procedures.
8. Verify compaction/snapshots resume and write errors stop increasing.

Never delete `.tsm`, `.wal`, tombstone files, or shard directories directly to reclaim space. Use supported APIs, retention policies, and InfluxDB tools.

---

## 13. Practice Lab: Building a WAL/Cache/Compaction/Disk Dashboard

Assume an InfluxDB OSS 1.x node:
- Data directory at `/var/lib/influxdb/data`.
- WAL directory at `/var/lib/influxdb/wal`.
- Telegraf running on the same host.
- Monitoring backend on another node.

### Step 1 — Collect /debug/vars

~~~toml
[[inputs.influxdb]]
  urls = ["http://127.0.0.1:8086/debug/vars"]
  timeout = "5s"
~~~

Run an input test and verify measurements `influxdb_tsm1_cache`, `influxdb_tsm1_wal`, `influxdb_tsm1_filestore`, and `influxdb_tsm1_engine` appear.

### Step 2 — Collect Filesystems

~~~toml
[[inputs.disk]]
  mount_points = [
    "/var/lib/influxdb/data",
    "/var/lib/influxdb/wal"
  ]
~~~

Confirm metrics include `mountpoint`, free bytes, used percent, and inodes per filesystem.

### Step 3 — Build the Cache Panel

Query received monitoring data to display:
- `memBytes`.
- `diskBytes`.
- `cacheAgeMs`.
- `snapshotCount`.
- `writeDropped`.
- `writeErr`.

Filter by `host` and `path` so shards are not mixed together.

### Step 4 — Build the WAL and File Store Panel

Display:
- `currentSegmentDiskBytes`.
- `oldSegmentsDiskBytes`.
- `tsm1_filestore.diskBytes`.
- `tsm1_filestore.numFiles`.
- `shard.diskBytes`.

Do not sum overlapping metrics; use separate panels for WAL, TSM, and total shard usage.

### Step 5 — Build the Compaction Panel

Display queue, active, and error counts for levels 1, 2, 3, full, and optimize. Use time series to verify whether queues drain after active compactions run.

### Step 6 — Run report-disk

~~~bash
influx_inspect report-disk -detailed /var/lib/influxdb/data
~~~

Cross-check results by database, retention policy, and measurement against the TSM file store dashboard.

### Step 7 — Test Alerts

In a test environment:
- Generate an ingest burst to observe temporary cache/WAL growth.
- Stop the monitoring agent to confirm telemetry-gap alerts fire.
- Run heavy queries to observe CPU/I/O impact.
- Verify the dashboard distinguishes a snapshot backlog from a level compaction backlog.
- Test disk alerts for both free bytes and inodes.

Never deliberately fill a production disk or delete WAL/TSM files to test alerts.

### Completion Criteria

- [ ] Distinguished WAL, cache, snapshots, and TSM file store.
- [ ] Distinguished cache snapshots from level compaction.
- [ ] Familiar with `tsm1_cache`, `tsm1_wal`, `tsm1_filestore`, and `tsm1_engine` metrics.
- [ ] Understood that `shard.diskBytes` includes both data and WAL.
- [ ] Understood that v1 `_internal` defaults to 7-day retention and a 10-second store interval.
- [ ] Configured Telegraf `inputs.influxdb` for v1 `/debug/vars`.
- [ ] Configured Prometheus `/metrics` scraping for v2.
- [ ] Read `storage_wal_size` and `storage_wal_writes_err`.
- [ ] Read cache, compaction, and TSM file metrics.
- [ ] Checked free bytes and inodes for both data/WAL mounts.
- [ ] Used `influx_inspect report-disk -detailed` on the data directory.
- [ ] Avoided confusing counters with gauges.
- [ ] Configured alerts for WAL backlogs, cache write drops, compaction errors, and disk runway.
- [ ] Avoided applying TSM metrics to InfluxDB 3.

---

## 14. Production Checklist

### WAL and Write Path

- [ ] WAL directory clearly identified.
- [ ] Monitoring current/old WAL bytes per shard.
- [ ] Monitoring WAL write errors.
- [ ] Alert configured when WAL grows steadily while snapshots stall.
- [ ] No manual deletion of WAL files.
- [ ] WAL mount maintains free bytes and inode headroom.

### Cache and Snapshots

- [ ] Monitoring cache memory per shard.
- [ ] Monitoring snapshot count and time of latest snapshot.
- [ ] Monitoring `writeDropped`/`writeErr`.
- [ ] Accounted for `cache-max-memory-size` as a per-shard limit.
- [ ] Snapshot thresholds and cold duration tuned based on metrics.
- [ ] Never raising cache limits while snapshots/disks are failing.

### Compaction and TSM Files

- [ ] Monitoring queue, active, duration, and errors by level.
- [ ] Monitoring TSM file count and disk bytes.
- [ ] Correlating queues with CPU/disk I/O.
- [ ] Adequate disk headroom available for compaction.
- [ ] `max-concurrent-compactions` and `compact-throughput` not modified arbitrarily.
- [ ] Runbook established for investigating compaction backlogs.

### Disk and Capacity

- [ ] Data directory and WAL directory monitored separately.
- [ ] Free bytes and free inodes monitored.
- [ ] Runway estimates calculated from growth rate.
- [ ] `report-disk` run periodically when analyzing usage by shard/measurement.
- [ ] Temporary space for compaction and backups factored in.
- [ ] No raw TSM/WAL/shard files deleted manually.

### Monitoring Architecture

- [ ] v1 collected via `/debug/vars` or external monitor.
- [ ] v2 scraped via Prometheus `/metrics`.
- [ ] Not relying solely on `_internal` in production.
- [ ] Monitoring backend placed in an independent failure domain.
- [ ] Alert configured when Telegraf/Prometheus scraping stalls.
- [ ] Dashboards retain necessary `host`, `path`, `shard`, `bucket`, and `level` labels.
- [ ] Counters evaluated via delta/rate; gauges read as current values.
- [ ] Documented exact version and configuration of every node.

**Remember:** WAL shows new data waiting to be snapshotted; cache shows how much data shard memory holds; compaction shows whether TSM files are being merged in time; disk metrics show whether the node has room for ongoing writes and compactions. Combine these signals per shard and filesystem, monitor externally, and adjust parameters only after pinpointing the true bottleneck.

## Official References

1. [InfluxDB OSS v1 — TSM storage engine](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/) — WAL, cache, FileStore, TSM files, and compaction levels.
2. [InfluxDB OSS v1 — _internal measurements and fields](https://docs.influxdata.com/influxdb/v1/administration/monitor/measurements-internal/) — `tsm1_cache`, `tsm1_wal`, `tsm1_filestore`, `tsm1_engine`, and `shard` metrics.
3. [InfluxDB OSS v1 — Monitor InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/monitor/) — `SHOW STATS`, `SHOW DIAGNOSTICS`, internal/external monitoring.
4. [InfluxDB OSS v1 — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/) — data dir, wal-dir, cache limits, snapshots, compaction throughput, and monitor settings.
5. [InfluxDB OSS v1 — Influx Inspect](https://docs.influxdata.com/influxdb/v1/tools/influx_inspect/) — `report-disk`, disk usage by shard/database/retention policy/measurement.
6. [InfluxDB OSS v1 — Watcher of watchers](https://docs.influxdata.com/influxdb/v1/administration/monitor/external-monitor-setup/) — Telegraf collecting `/debug/vars` and shipping to an external monitor.
7. [Telegraf — InfluxDB input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/influxdb/) — collecting InfluxDB v1 `/debug/vars`.
8. [InfluxDB OSS v2 — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/) — WAL, cache, TSM, and write path in v2.
9. [InfluxDB OSS v2 — Metrics](https://docs.influxdata.com/influxdb/v2/reference/internals/metrics/) — `/metrics`, `storage_wal_size`, cache, compaction, shard, and TSM metrics.
10. [Telegraf — Prometheus input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/prometheus/) — scraping InfluxDB v2 `/metrics`.
