# Free Space, File Growth, and the Impact of Near-Full Disks

## Lesson Objectives

A database can slow down or stop accepting writes even while CPU and memory still have headroom. Sometimes the cause is straightforward: the volume holding data files, WAL/redo logs, temporary files, or backups is running out of space. When the engine must extend a file, write additional pages, build an index, spill temporary data, or retain WAL while the device has no room left, latency can jump abruptly and transactions can fail.

In the **Storage and Resources** chapter of the **DATABASE_PERFORMANCE** module, this lesson teaches how to manage free space, monitor file growth, and recognize the impact of near-full disks. The **DATABASE_PERFORMANCE** module builds a methodology for database performance tuning grounded in workload measurement, execution plans, statistics, and data access mechanics; its content covers index design, SQL improvement, identifying transaction contention, I/O bottlenecks, memory, and validating results after tuning. Consequently, capacity management must tie into workloads, maintenance plans, WAL, temporary I/O, recoverability, and growth forecasting.

After this lesson, you will be able to:

- Distinguish filesystem/volume free space from reusable space inside tables or tablespaces.
- Identify the file groups consuming space: data, indexes, WAL/redo, temporary, archive, backup, and logs.
- Explain why file growth or near-full disks can cause latency spikes and write failures.
- Forecast remaining runway before crossing safe capacity thresholds.
- Monitor database, tablespace, WAL, temp, and filesystem capacity using DBMS and OS tools.
- Plan autogrowth, preallocation, maintenance, and controlled storage expansion.
- Verify the impact of changes via latency, throughput, I/O, capacity, and recoverability.

## 1. Free Space Exists Across Multiple Layers

When someone says "the database has 100 GB free," clarify where that 100 GB sits. Databases span multiple storage layers, and they are not interchangeable.

| Capacity Layer | Meaning | Examples to Monitor |
|---|---|---|
| Filesystem/volume | Physical or logical capacity still available for allocation on the volume | Free bytes, quotas, inodes, thin-provisioned pools |
| Data file/tablespace | Capacity already allocated to tables, indexes, and metadata | File size, tablespace size, utilization inside the database |
| Intra-relation free space | Already-allocated pages or regions currently reusable | Dead tuples, free space, bloat, and reuse ability |
| WAL/redo log | Change logs supporting recovery and replication | WAL generation, retained segments, archive backlog, log usage |
| Temporary storage | Workspace for sort/hash spills, temporary tables, and intermediate ops | Temp files/bytes, temp tablespace, temp volume free space |
| Backup/archive | Backups, WAL archives, and data exports | Backup retention, archive backlog, growth rate, destination |

A table can contain plenty of internal free pages while the underlying volume still runs out of room to extend another relation. Conversely, ample free space on a volume does not mean a tablespace or database quota is allowed to consume all of it.

### 1.1. Free Space Inside a Table Is Not Disk Free Space

When deleting or updating rows, PostgreSQL can reuse portions of space inside a relation once `VACUUM` cleans up dead tuples. However, routine `VACUUM` primarily makes space reusable inside the table; it does not necessarily shrink files and return space to the filesystem.

Thus, this scenario often occurs:

- `DELETE` removes millions of rows.
- `VACUUM` cleans up old tuple versions.
- The table gains internal free space for future `INSERT`s to reuse.
- The file size on the filesystem barely shrinks.

`VACUUM FULL` can rewrite the table and return space to the filesystem, yet it takes a strong lock and requires extra temporary space to build the new copy. Never run `VACUUM FULL` on a large table when the volume is nearly full without accounting for peak space and blocking duration.

### 1.2. A Database Can Span Multiple Volumes

In production deployments, data files, WAL, temporary tablespaces, backups, and archives may reside on separate volumes. Each volume has its own IOPS, throughput, latency, quota, and expansion policy.

For example:

```text
Volume A: data files and indexes
Volume B: WAL / redo log
Volume C: temporary files / sort spills
Volume D: backups and WAL archives
```

Splitting volumes can isolate I/O or simplify capacity management, yet it does not automatically create extra capacity. If Volume B fills up, the database may be unable to write WAL even with plenty of room on Volume A. If Volume C fills up, queries needing temp files can fail even when the data volume has free space.

## 2. Components That Consume Storage

### 2.1. Data and Indexes

Data file size grows as rows are added, tables expand, large values are stored, or new partitions are created. Indexes also grow with row counts, key width, index count, and fragmentation/bloat.

Factors driving rapid growth:

- Growth in users, orders, events, or transaction history.
- Storing JSON payloads, text, images, or binary blobs inside the database.
- Adding indexes to serve queries.
- Indexes with wide keys or many `INCLUDE` columns.
- Frequent updates/deletes creating tuple versions and bloat when maintenance falls behind.
- Daily/monthly partitions being created while old partitions are not archived or purged per policy.

Do not track only total database size. Rank the largest tables and indexes, per-object growth rates, and datasets eligible for cold archiving.

### 2.2. WAL and Transaction Logs

WAL grows with write activity, index maintenance, bulk loads, checkpoints/FPI, and maintenance operations. PostgreSQL recycles WAL segments once no longer needed, yet WAL can be retained by:

- Replication slots whose consumers have not caught up.
- Slow standbys or standbys stopped from receiving/applying WAL.
- Failing WAL archiving or a full archive destination.
- Backups or recovery processes requiring WAL retention.
- Misconfigured retention or replication settings.

`max_wal_size` is a soft target that can trigger checkpoints, not a hard cap on WAL directory size. If WAL is held back by a slot or archiving failure, `pg_wal` can still grow past that target. Never delete WAL segments manually to free space.

Other DBMSs have their own log mechanics. SQL Server uses a transaction log whose reuse depends on recovery model, log backups, and active transactions. MySQL InnoDB manages redo/undo and binary logs by configuration. Monitor the specific log types and truncation/reuse blockers for your engine.

### 2.3. Temporary Files and Intermediate Operations

Sorts, hash joins, hash aggregates, materializations, and other query operations can require substantial memory. When memory budgets are exceeded, the engine spills intermediate data to disk.

In PostgreSQL, temp files appear when sorts or hashes exceed allowed memory, or when applications create temporary tables. A single large reporting query can consume tens or hundreds of GB of temp space even when data files barely grow.

Temp usage is often bursty. Monitoring only total database size while ignoring the temp volume can leave the system out of disk as soon as a report or batch job runs.

### 2.4. Backups, Archives, and Application Logs

Full backups, incremental backups, snapshots, WAL archives, dumps, exports, and application logs may all write to the same volume. A new backup may temporarily need extra space before older backups age out per retention.

Distinguish:

- Backup space held per retention policy.
- Transient space needed while creating or compressing a backup.
- WAL archives queued for shipping or failing.
- Backups copied to staging before upload to object storage.
- Application logs, audit logs, and crash dumps.

Do not size backup capacity solely from raw database size. Compression, deduplication, copy-on-write snapshots, and retention alter actual usage; use metrics from the backup and storage systems.

## 3. File Growth and Autogrowth Events

When a table, index, log, or tablespace needs more space, the engine or filesystem must extend files or allocate additional storage regions. This triggers metadata updates, extent allocation, initializing new space, and I/O contention.

### 3.1. Small Increments vs. Large Increments

If files grow in tiny increments, the system must perform frequent extensions. Each event can add latency, metadata updates, and brief stalls on the write path depending on engine and storage.

If increments are too large, the system preallocates unused space, pressuring volumes, quotas, or thin-provisioned storage. A huge extension can also stall if the engine must zero or initialize the new region.

Aim to match allocation to growth rate and storage capability:

- Preallocate projected capacity for steady, critical workloads.
- Set growth increments large enough to avoid constant extensions without exceeding reserves.
- Track duration and latency during file extension events.
- Check file-initialization behavior for your specific DBMS and OS.
- Never treat autogrowth as your sole capacity plan.

### 3.2. Autogrowth Is Not Volume Expansion

Autogrowth extends database files or storage regions within the existing volume/quota. It creates no physical capacity if the volume is already full.

For instance, a database file configured to autogrow by 1 GB will fail or stall if the volume has only 200 MB free. Similarly, a cloud volume can be expanded on demand, yet the OS and filesystem may need an explicit resize step before the database can use the new space.

### 3.3. Engine-Specific Mechanics

| DBMS | Common Mechanics | What to Check |
|---|---|---|
| PostgreSQL | Relation and tablespace files extend on demand; WAL segments are created/recycled separately | Filesystem free space, tablespace placement, `pg_wal`, temp files, archiving, and replication slots |
| SQL Server | Database data/log files configured with MB or percentage autogrowth | Growth increment, max size, volume free space, log reuse waits, and zeroing/init time |
| MySQL InnoDB | System tablespace or file-per-table can autoextend per config; redo/undo and binary logs managed separately | `innodb_data_file_path`, tablespaces, redo/undo, temp, binary logs, and filesystem |

Parameter names and behaviors vary across versions. Do not apply SQL Server autogrowth practices directly to PostgreSQL or assume all InnoDB tablespaces expand identically.

### 3.4. Impact of File Growth on Latency

A file growth event can raise latency because:

- The OS must allocate blocks/extents and update filesystem metadata.
- Certain configurations must zero or initialize newly allocated regions before use.
- The storage backend must allocate capacity or expand thin-provisioned volumes.
- Allocation I/O competes with running workload reads/writes.
- Multiple files growing simultaneously trigger I/O bursts.

Impact varies by engine, filesystem, storage, and configuration. Some platforms support instant file initialization for data files under specific conditions, while log files may not benefit from it. Check platform documentation and measure actual growth duration.

## 4. What Happens When a Volume Nears Full Capacity?

Running low on disk is not just a capacity issue. It can turn into a performance or availability incident.

### 4.1. Inability to Extend Data Files

When a table or index needs more pages and the filesystem cannot allocate them, write statements fail with out-of-space errors. Transactions abort; applications must handle errors and retry safely. During maintenance, `CREATE INDEX`, `REINDEX`, or `VACUUM FULL` may fail to complete.

### 4.2. WAL or Transaction Log Cannot Continue Writing

If the volume holding WAL/redo/transaction logs fills up, the engine cannot record logs needed for transactions. Commits and writes fail, affecting the database far more severely than running out of space on a volume holding a single inactive table.

In PostgreSQL, WAL is mandatory for recovery and commits; if WAL cannot be written, normal write processing stops. In SQL Server, a full transaction log blocks logged operations until the log is backed up/truncated/reused or properly expanded after fixing the root cause. In InnoDB, redo logs and binary logs also play critical roles and must be monitored.

### 4.3. Insufficient Space for Temporary Operations

An active sort/hash query may need temp files. If the temp volume fills up, the query fails mid-flight even if the data volume has space. Concurrent queries writing temp together can drain space faster than standard alerts anticipate.

If workloads include heavy reporting queries, forecast peak temp demand during busy hours and consider concurrency caps, query tuning, partitioning, or a dedicated temp tablespace.

### 4.4. Maintenance Lacks Working Space

Operations that may require extra transient space during execution include:

- Creating new indexes or rebuilding indexes.
- `VACUUM FULL` or table-rewrite operations.
- `ALTER TABLE` statements requiring data rewrites.
- Large sorts/hashes in queries and materialized view refreshes.
- Backup staging, restores, or backup verification.
- Reorganization, compaction, or data migrations.

If a volume holds just enough room for existing files, maintenance can fail for lack of room for copies or temporary data. Capacity planning must include peak maintenance workspace, not just steady-state final size.

### 4.5. Performance Can Degrade Before Reaching 100% Full

Some storage backends exhibit rising latency when nearly full or when thin-provisioned pools come under pressure. A filesystem may report a few percent free yet lack headroom for growth bursts, metadata, copy-on-write snapshots, or temporary files.

Beyond byte capacity, monitor inodes, quotas, file-count limits, storage pools, and parent volume usage. Base alert thresholds on free percentage, absolute bytes, and projected time to exhaustion.

## 5. Capacity Forecasting and Safe Thresholds

Effective capacity management answers two questions:

1. At current growth rates, how long until we cross safe thresholds?
2. How much reserve must we keep for growth, incidents, and maintenance?

### 5.1. Computing Growth Rate

For a given volume, estimate net growth rate:

\[
GrowthRate = \frac{Used_{t2} - Used_{t1}}{t2 - t1}
\]

For example, if used space grows from 1.20 TB to 1.27 TB over 7 days:

\[
GrowthRate = \frac{70\ GB}{7\ days} = 10\ GB/day
\]

If the volume has 300 GB remaining and requires a 100 GB reserve, estimated time before hitting the reserve is:

\[
Runway = \frac{300 - 100}{10} = 20\ days
\]

This is a linear projection. It can be thrown off by seasonal peaks, batch imports, retention cleanups, index builds, or WAL backlogs. Evaluate multiple windows (e.g., 7 days and 30 days) and inspect peak rates rather than relying solely on long-term averages.

### 5.2. Sizing the Operational Reserve

The reserve should cover:

- Expected growth during the time operations needs to approve and provision more storage.
- Peak temporary usage from queries or batch jobs.
- Extra space for planned index builds, table rewrites, `VACUUM FULL`, or restores.
- Potential WAL/redo/archive backlogs if a replica or archive lags.
- A safety margin for growth volatility and incidents.

A simple planning model:

\[
RequiredReserve = GrowthDuringResponseWindow + PeakTransientSpace + SafetyMargin
\]

No single free-space percentage fits every system. A volume growing 5 GB/day needs a very different reserve than one growing 500 GB/day or experiencing large temp spikes. Set alert thresholds from real runway and reserves.

### 5.3. Runway-Based Alert Thresholds

Rather than alerting only when free space drops below 10%, use operational tiers:

| State | Illustrative Condition | Action |
|---|---|---|
| Normal | Runway exceeds provisioning lead time plus reserve | Continue monitoring trends |
| Early Warning | Runway approaches time needed to approve/provision storage | Open capacity request; identify fastest-growing volumes |
| High Alert | Free space hits reserve or runway is shorter than expansion lead time | Pause non-essential workloads; prepare expansion or policy-based cleanup |
| Emergency | Growth ops or writes already failing; free space critically low | Trigger incident runbook; protect WAL/logs and prioritize restoring write capability |

These conditions are a reference framework. Actual thresholds must reflect growth velocity, storage provisioning lead times, RTO/RPO, transient peaks, and platform expansion mechanics.

## 6. Monitoring Capacity in PostgreSQL

No single view captures all capacity layers. Combine database/tablespace sizes, WAL, temporary files, replication, and OS filesystems.

### 6.1. Database Sizes

```sql
SELECT
    datname,
    pg_size_pretty(pg_database_size(datname)) AS database_size
FROM pg_database
WHERE datallowconn
ORDER BY pg_database_size(datname) DESC;
```

This ranks database sizes in the cluster. It does not report remaining filesystem space, nor does it include backups stored outside the data directory.

### 6.2. Table and Index Sizes

```sql
SELECT
    schemaname,
    relname,
    pg_size_pretty(pg_total_relation_size(relid)) AS total_size,
    pg_size_pretty(pg_relation_size(relid)) AS table_size,
    pg_size_pretty(pg_indexes_size(relid)) AS indexes_size
FROM pg_stat_user_tables
ORDER BY pg_total_relation_size(relid) DESC
LIMIT 20;
```

`pg_total_relation_size` includes the table, indexes, and associated TOAST data; `pg_relation_size` measures the main relation fork; `pg_indexes_size` sums the table's indexes. These are relation-level metrics, not tablespace or filesystem free space.

### 6.3. Tablespace Sizes

```sql
SELECT
    spcname,
    pg_size_pretty(pg_tablespace_size(oid)) AS tablespace_size
FROM pg_tablespace
ORDER BY pg_tablespace_size(oid) DESC;
```

Tablespace size shows total relation space inside each tablespace. To check remaining volume space, map tablespace paths to OS filesystems/volumes. Tablespaces may reside on separate mounts.

### 6.4. Temporary Files per Database

```sql
SELECT
    datname,
    temp_files,
    pg_size_pretty(temp_bytes) AS temp_written,
    stats_reset
FROM pg_stat_database
ORDER BY temp_bytes DESC;
```

`temp_files` and `temp_bytes` are cumulative counters since the last stats reset. To evaluate temp generation rates, take two snapshots across an interval and compute deltas. These identify which databases generate heavy temp files, though they do not report instantaneous temp space currently occupied.

### 6.5. WAL Directory

On PostgreSQL versions with `pg_ls_waldir()`, you can inspect file count and total size in the WAL directory:

```sql
SELECT
    count(*) AS wal_file_count,
    pg_size_pretty(sum(size)) AS wal_directory_size
FROM pg_ls_waldir();
```

This function requires appropriate privileges. Actual WAL directory size differs from `max_wal_size` and can grow due to replication slots, archiving, or standbys. When WAL grows large, inspect slots and archiving before even thinking about file removal.

### 6.6. Replication Slots and WAL Retention

```sql
SELECT
    slot_name,
    slot_type,
    active,
    restart_lsn,
    CASE
        WHEN restart_lsn IS NOT NULL THEN
            pg_size_pretty(
                pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)
            )
        ELSE NULL
    END AS retained_wal_estimate
FROM pg_replication_slots
ORDER BY slot_name;
```

`retained_wal_estimate` estimates WAL distance from current position back to `restart_lsn`, not an exact isolated file size per slot. Multiple slots may hold overlapping segments. Correlate with `pg_wal` size, replica status, archiving, and `max_slot_wal_keep_size` if supported by your version.

### 6.7. Archiving Status

```sql
SELECT
    archived_count,
    last_archived_wal,
    last_archived_time,
    failed_count,
    last_failed_wal,
    last_failed_time,
    stats_reset
FROM pg_stat_archiver;
```

If `failed_count` climbs or `last_archived_time` lags far behind WAL generation, check the archive command, write permissions, destination free space, and connectivity to the archive store. Archive backlogs hold WAL and expand the WAL volume.

### 6.8. Checking Filesystems at the OS Layer

On Linux:

```bash
df -hT
df -i
```

- `df -hT` shows capacity, filesystem type, and percentage used per mount.
- `df -i` shows remaining inodes; a volume can run out of inodes even with free bytes remaining.

On Windows PowerShell:

```powershell
Get-Volume | Select-Object DriveLetter, FileSystemLabel, Size, SizeRemaining
```

OS output is an essential source of truth for actual free space. In containers, Kubernetes, or cloud volumes, also inspect quotas, PVCs, node filesystems, thin-provisioned pools, and underlying physical storage capacity.

## 7. Managing Temporary Space and Maintenance Operations

### 7.1. Separating Temp from Data When Needed

PostgreSQL supports `temp_tablespaces` to direct temporary objects and certain temp files to designated tablespaces. Moving temp to its own volume isolates space and I/O from data volumes, provided the temp volume has adequate capacity and I/O throughput.

If the temp volume fills up, spilling queries still fail. Volume isolation does not replace tuning sorts/hashes, capping concurrency, or monitoring peak temp usage.

### 7.2. Sizing Before Building or Rebuilding Indexes

Building an index on a large table requires space for the new index, temporary sort data, and WAL. `CREATE INDEX CONCURRENTLY` reduces write blocking in PostgreSQL but generally requires more work and time—it is not a space-saving option.

Before building an index:

- Estimate index size from data, key types, and row count.
- Check free space on volumes holding the index and temp tablespaces.
- Check WAL generation, archive throughput, and replication lag.
- Evaluate whether an old index can be dropped after validating the new one.
- Prepare a rollback plan if the build fails or leaves an invalid index.

### 7.3. `VACUUM FULL` and Table Rewrites

`VACUUM FULL` rewrites the table to reclaim space to the filesystem, taking an `ACCESS EXCLUSIVE` lock and consuming extra space while writing the new copy. Similar table rewrites or migrations can also require substantial transient room.

Never run such operations on a near-full volume assuming they will "free space first." During execution, total usage can rise before old files are removed. Budget both peak space and blocking duration.

### 7.4. Backups and Restores

Backups can require significant staging space, especially when generating dumps, compressing, or retaining both old and new copies. Restores generally need a target volume large enough for the restored database before traffic can cut over. Verify free space on backup destinations and data destinations separately.

Test restores periodically to learn actual space, time, and operational steps. Having a backup file does not guarantee having enough room to restore it.

## 8. Responding When a Volume Nears Full Capacity

When free space drops below reserve, act in an order that minimizes risk.

### Step 1 — Identify the Growing Volume and Component

Record mount/drive, free bytes, inodes, quotas, and growth rate. Determine whether data, WAL/logs, temp, archives, backups, or application logs are consuming space. Never delete any file before knowing its owner and role.

### Step 2 — Check Processes Causing Sudden Spikes

Look for bulk loads, index builds, `VACUUM FULL`, backups, restores, batch jobs, heavy spilling queries, replication lag, and archive backlogs. If necessary, pause non-essential workloads per your runbook.

### Step 3 — Protect WAL and Transaction Logs

Never delete WAL/redo/transaction logs managed by the engine. Check replication slots, archive failures, long-running transactions, and backups. Fix the underlying reason logs are retained; manual deletion can destroy recoverability or break replication.

### Step 4 — Expand Storage or Move Data via Approved Procedures

If growth is legitimate and the volume lacks reserve, expand the volume/filesystem or add a tablespace per platform procedures. Confirm the OS sees the new space and the database can use it before resuming heavy workloads.

### Step 5 — Clean Up Data Strictly by Policy

Clean up backups past retention, archives safely verified as transferred, old application logs, or unneeded staging data. Confirm existing backups are valid and retention requirements are met before deleting anything.

### Step 6 — Resume Workloads Incrementally

Once reserves are restored, resume paused jobs in priority order. Monitor growth rates, WAL, temp, I/O, and latency to avoid recurring disk exhaustion.

## 9. Distinguishing Space Exhaustion from I/O Bottlenecks

Free space on a volume does not mean storage is fast. Conversely, a near-full volume is not necessarily slow if storage still serves the load, though exhaustion risk is high. Track both dimensions independently:

| Dimension | Metrics | Key Question |
|---|---|---|
| Capacity | Free bytes, free %, inodes, quotas, runway | How long until we hit reserve? |
| Performance | Read/write latency, IOPS, throughput, queue depth, utilization | Can the device serve current load? |
| Database write path | WAL bytes, checkpoints, log flushes, backend writes | Which component is driving database writes? |
| Temporary I/O | Temp bytes/files, spills, temp volume latency | Which queries are consuming temp space? |
| Growth events | File growth count, duration, size increment | Do file extensions coincide with latency spikes? |

If plenty of space remains yet latency is high, investigate I/O saturation, queue depth, storage tier, random/sequential patterns, and competing workloads. If latency spikes exactly during file growth, measure extension duration and how storage allocates blocks.

## 10. Capacity Planning Workflow

**Step 1 — Map storage.** List databases, tablespaces, data files, indexes, WAL/logs, temp, archives, backups, and their volumes. Document quotas, max sizes, and expansion mechanics.

**Step 2 — Capture a baseline.** Collect current sizes, free bytes, inodes, file growth, temp usage, WAL retention, and growth rates over time.

**Step 3 — Analyze fastest-growing components.** Rank tables/indexes, WAL, temp, backups, and logs. Spot workload shifts, new indexes, stalled retention jobs, or lagging replicas/archives.

**Step 4 — Forecast across multiple windows.** Compute 7-day, 30-day, and seasonal/batch peak growth. Project runway to reserve—not to 0% free.

**Step 5 — Budget transient peaks.** Estimate extra space needed for index builds, table rewrites, backup staging, temp spills, WAL backlogs, and recovery.

**Step 6 — Choose capacity actions.** Consider expanding volumes, adding tablespaces, isolating temp/WAL, archiving old data, or adjusting retention. Evaluate latency and I/O capacity of new storage.

**Step 7 — Schedule and govern growth.** Pre-size critical files where appropriate; align growth increments and max sizes with reserves; avoid multiple files autogrowing during peak hours.

**Step 8 — Verify recovery and maintenance.** Ensure space exists for restores, reindexes, vacuum/rewrites, and archiving; test procedures instead of relying solely on estimates.

**Step 9 — Alert on runway.** Combine free %, free bytes, growth rate, expansion lead time, and reserve thresholds. Alert when runway drops below response lead time.

**Step 10 — Re-evaluate post-change.** Compare latency, throughput, I/O, growth events, WAL/temp, and storage cost before and after. Update forecasts when workloads or retention change.

## 11. Common Misconceptions

- **"Database free space means disk free space."** Intra-relation free space, tablespaces, and filesystems are distinct layers.
- **"Deleting rows shrinks files."** `VACUUM` primarily frees space inside relations for reuse; files do not automatically shrink.
- **"Autogrowth solves capacity automatically."** Autogrowth still needs free volume space and can trigger latency spikes.
- **"`max_wal_size` is a hard cap on the WAL directory."** WAL can exceed it due to slots, archiving, or write load; inspect retention causes.
- **"Only a full data volume breaks the database."** Full WAL, temp, archive, or backup volumes can also fail workloads.
- **"5% free is always safe."** Absolute bytes, growth rate, transient peaks, and expansion lead time dictate the true safe reserve.
- **"Expanding a volume fixes every storage problem."** Adding capacity does not automatically raise IOPS, throughput, or lower latency.
- **"Old WAL files can be deleted manually."** Never delete engine-managed log files; resolve slots, archiving, and retention via official mechanisms.
- **"`VACUUM FULL` is the right cleanup when disk is almost full."** It demands extra space and heavy locks during the rewrite.
- **"Having a backup means we can definitely restore."** Restores need sufficient target space, staging space, and required WAL.
- **"Free percentage alone is enough."** Monitor absolute bytes, inodes, quotas, thin provisioning, and runway.

## 12. Checklist for Managing Capacity and Growth

- [ ] Mapped data, indexes, WAL/logs, temp, archives, backups, and their volumes.
- [ ] Distinguished filesystem free space from reusable space inside tables.
- [ ] Monitored free bytes, free %, inodes, quotas, and storage pools.
- [ ] Measured growth rates across multiple windows and projected runway to reserve.
- [ ] Budgeted transient space for index builds, table rewrites, temp spills, backups, and restores.
- [ ] Checked autogrowth increments, max sizes, growth duration, and file-initialization mechanics.
- [ ] Monitored WAL/redo retention, replication slots, archive backlogs, and long-running transactions.
- [ ] Tracked temp files/bytes and queries with heavy sort/hash spills.
- [ ] Defined retention policies for data, backups, archives, and application logs.
- [ ] Prepared capacity and runbooks for maintenance, expansion, and recovery.
- [ ] Configured alerts based on runway and reserves rather than free percentage alone.
- [ ] Verified storage and database performance after expansions or configuration changes.

## Conclusion

Free space must be managed across volumes, filesystems, tablespaces, data/indexes, WAL/logs, and temporary storage. File growth adds allocation work and I/O; when a volume nears full capacity, the database can fail to extend data files, write logs, create temp files, or finish maintenance tasks. Every system needs reserves covering both normal growth and transient bursts during backups, index builds, table rewrites, and recovery.

Measure growth velocity, forecast runway to safe thresholds, monitor whatever holds back WAL and temp, and plan expansions before space runs out. Separate capacity from I/O performance: adding space does not automatically make storage faster. Validate every change through latency, throughput, I/O, growth behavior, and restore readiness under representative load.
