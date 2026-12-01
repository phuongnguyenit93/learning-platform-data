# Data, Log, and Temp Placement by Workload Characteristics

Database performance depends substantially on how data is laid out across storage devices. Tables and indexes generate most reads; transaction logs or WAL serve durability and recovery; temporary space holds intermediate results from sorts, hashes, joins, and aggregations; backups and archives serve recovery and data lifecycle management. If these I/O streams compete on the same underlying resource, one workload can slow down another even when CPU still has headroom.

Within **DATABASE_PERFORMANCE**, database performance optimization must rely on workload measurement, execution plans, statistics, and data access mechanics. Storage layout is not merely picking fast disks. You must understand what I/O patterns the workload generates, its latency and durability requirements, how hot/cold data shifts, and how the DBMS uses buffers, logs, checkpoints, and temporary files.

This lesson covers the roles of data files, transaction logs/WAL, temporary space, and backups; how to interpret latency, IOPS, throughput, and queue depth; how to allocate storage resources by workload; key differences across PostgreSQL, MySQL InnoDB, and SQL Server; and a benchmarking and monitoring workflow to verify that data placement improves overall performance.

## 1. Data and I/O Types in a Database Engine

A database does not just write table rows. A live system can generate several distinct I/O streams:

- **Data files:** contain heap/table pages and primary data structures.
- **Index files:** contain B-tree, hash, bitmap, or other index structures.
- **Transaction log:** records changes for recovery and durability; e.g., WAL in PostgreSQL, redo log in InnoDB, transaction log in SQL Server.
- **Undo/version data:** supports rollbacks and consistent reads according to the engine's MVCC or locking model.
- **Temporary files / temp tablespace:** holds intermediate data during sorts, hashes, joins, materialization, or temp table creation.
- **System/catalog data:** metadata, schemas, transaction state, and administrative information.
- **Backup and archive:** recovery copies, archived logs, and historical data stored per retention policy.
- **Replication data:** change logs or streams shipped to and applied on replicas.

These groups exhibit distinct access characteristics. For example, transaction logs typically involve sequential writes and are sensitive to commit latency. Data files experience random reads from index lookups, sequential reads from scans, and writes from checkpoints. Temp files can produce large read/write bursts when sorts or hashes spill. Backups typically read large amounts of data sequentially and can compete for bandwidth with online workloads.

### Why Distinguish These I/O Streams?

If a server has ample aggregate bandwidth yet log flushes stall, commit latency still climbs. If temp spills exhaust throughput, sort/hash queries slow down and affect data reads. If backups run during peak hours, large sequential reads can raise queue depth and random I/O latency.

Storage analysis must therefore answer two questions:

1. Which I/O type is creating pressure?
2. Which components share the same device, controller, network path, or storage pool with that I/O type?

Directory names or mount points alone are never enough to conclude that two data groups have independent physical resources.

## 2. Workload Characteristics Drive Placement

Before choosing devices or separating data/log/temp, profile the workload.

### OLTP: Many Small Transactions

OLTP workloads typically feature:

- Frequent index lookups and random page accesses.
- Short transactions and frequent commits.
- Writes into hot tables and indexes.
- Requirements for low, consistent latency.
- Many concurrent sessions potentially contending on the same data.

For OLTP, low small-read/write latency and random I/O handling usually matter most. Transaction logs need steady write latency so commits do not stretch.

### OLAP and Reporting: Reading Large Data Volumes

Analytical workloads typically generate:

- Sequential scans over large tables or partitions.
- Sorts, hash joins, hash aggregates, and materializations.
- Temp I/O when intermediate data exceeds memory.
- Reading many columns and consecutive pages.
- Long-running queries, potentially executed in parallel.

For these workloads, sequential throughput and sustained bandwidth matter. Temp storage must also have sufficient speed and capacity to absorb spills.

### Bulk Load, ETL, and Maintenance

Bulk loads, index builds, vacuums, reorganizations, rebuilds, backups, and restores can produce massive I/O bursts. These tasks can often be scheduled off-peak or rate-limited to avoid competing with online transactions.

### Mixed Workloads

Many systems run both OLTP and reporting. A large analytical query can consume CPU, memory grants, and storage bandwidth, pushing up p99 for short transactions. You may need to offload workloads to replicas, read pools, warehouses, or separate storage tiers, weighing synchronization cost, data staleness, and operational overhead.

## 3. Latency, IOPS, Throughput, and Queue Depth

These four metrics are often cited together yet describe different dimensions.

- **Latency:** time to complete a single I/O request.
- **IOPS:** number of read/write operations completed per second.
- **Throughput:** bytes transferred per second, commonly in MB/s or GB/s.
- **Queue depth:** number of I/O requests waiting or actively being processed at a stack layer.

### Latency

Low latency is critical for small, synchronous operations on the critical path. For example, if commits wait for log flushes, log write latency directly affects when the application receives acknowledgment.

Inspect latency distributions such as p50, p95, p99, and p99.9. A low average can hide a small fraction of extremely slow requests that push application p99 upward.

### IOPS

IOPS measures operations per second without specifying how many bytes each operation moves. 100,000 IOPS with 4 KB blocks represents far less data than 100,000 IOPS with 256 KB blocks.

IOPS is most useful when evaluating small-block random I/O workloads, rather than using a single IOPS figure to describe every load profile.

### Throughput

Throughput matters for scans, backups, restores, bulk loads, and large temp spills. A device with high sequential throughput does not necessarily deliver low latency for small random writes.

### Queue Depth

Queue depth reflects request concurrency. As queue depth increases, a device can exploit internal parallelism up to a limit. Past processing capacity, wait times and latency rise sharply.

Low queue depth is not automatically good if a workload needs concurrency to reach throughput. High queue depth is not automatically bad if the device is built for high concurrency. Evaluate throughput and latency together.

### Little's Law in I/O Observation

In steady state, you can apply the general relationship:

~~~text
Average outstanding requests
    = request completion rate × average time per request
~~~

If a device completes 10,000 I/Os per second with an average time of 2 ms, average outstanding requests are roughly 20. This is simply a way to interpret the relationship between concurrency, throughput, and latency; actual measurements must come from the same stack layer.

## 4. Random I/O and Sequential I/O

### Random I/O

Random I/O accesses scattered block locations. Index lookups, updates across scattered rows, and heap fetches by row identifier generate this pattern.

SSDs/NVMe handle random I/O far better than HDDs, yet random access still carries latency, queueing, cache-miss, and metadata overhead. On networked storage, network round-trip latency can become significant.

### Sequential I/O

Sequential I/O reads or writes contiguous blocks. Table scans, backups, restores, and some bulk operations generate this pattern.

Sequential I/O leverages prefetching, read-ahead, and high bandwidth. A system with strong sequential throughput can finish scans quickly even if random IOPS is modest.

### A Single Query Can Generate Both Patterns

For instance, a query may use an index to find row identifiers and then fetch scattered heap pages. The index scan may exhibit decent locality, while heap fetches are random. If rows are grouped by page or accessed via bitmap scans, the engine can cut repeated page reads.

Thus, you cannot classify a workload purely as random or sequential from the SQL text alone. Inspect execution plans, buffers, and device statistics.

## 5. Placing Data Files, Transaction Logs, and Temp Space

A common design principle is separating I/O streams with differing characteristics when they contend significantly and independent resources can be provisioned.

~~~text
                 Database workload
                         |
          +--------------+--------------+
          |              |              |
          v              v              v
       Data files     Transaction log   Temp files
          |              |              |
     Random/scan      Small sync writes  Sort/hash spill
     mixed reads      Commit critical   Burst read/write
          |              |              |
          v              v              v
      Data storage    Log storage      Temp storage
~~~

### Data Storage

Holds tables and indexes. Depending on the workload, balance random reads, sequential scans, random writes, write amplification, and capacity.

### Log Storage

Transaction logs/WAL generally require steady write latency and durability. Separating logs from data can reduce contention when both streams are heavy. Still, gains only materialize when they have genuinely independent I/O paths or resource limits.

### Temp Storage

Temp files arise from sorts, hashes, joins, aggregates, or temp tables. Separating temp can ease contention with data/logs if temp I/O is substantial. However, if temp and data share a storage pool or throughput cap, placing them in different directories creates no extra physical capacity.

### Backup and Archive

Backups typically read large volumes sequentially and write to another target. If backups drive primary storage bandwidth or queue depth high, throttle backup rate, use appropriate snapshots, or route backups through a separate path/storage tier.

### Four Directories Do Not Equal Four Devices

In virtualized and cloud environments, multiple volumes can sit on the same storage pool or share a network path. Two distinct mount points do not prove independent IOPS, throughput, or failure domains.

Before separating data, understand the actual topology: physical devices, RAID groups, controllers, hypervisor datastores, cloud volumes, storage accounts, network paths, and quotas.

## 6. Transaction Logs/WAL Require Steady Write Latency

Transaction logs record information needed to recover a consistent state after a crash. When an application commits, the engine must ensure corresponding log records reach the configured durability level before acknowledging commit, unless an asynchronous mode was deliberately chosen.

### Logs Sit on the Commit Path

With synchronous durability, commits wait for log flushes. If log storage experiences rising latency or queueing, even short transactions slow down.

Signals to watch:

- Commit latency rising alongside log flush latency.
- Growing log write queues.
- Log throughput hitting device or volume limits.
- Rising wait events tied to log flushes/syncs.
- Prolonged replication acknowledgments when committing synchronously with replicas.

### Logs Have Different Write Patterns Than Data

Transaction logs are generally written along ascending LSNs or log positions. The write stream tends to be far more sequential than random data page updates. Therefore, log storage should prioritize steady latency, write throughput, and durability.

However, logs can still face contention from log backups, archiving, replication, or checkpoints depending on architecture. Never assume the log has only one simple writer.

### Never Turn Off Durability to Mask Slow Storage

Disabling `fsync`, lowering durability, or altering commit modes can make benchmarks look faster while altering crash-recovery guarantees and risking data loss. Only adjust such settings when business requirements, architecture, and recovery policies explicitly allow it—never as a generic tuning trick.

## 7. Data Files, Buffer Pools, and Caches

Engines use memory to cache data/index pages. PostgreSQL has `shared_buffers`; InnoDB has the buffer pool; SQL Server has the buffer pool and memory manager.

### Cache Hits and Physical Reads

When a required page is already in the buffer pool, a query avoids reading storage. High cache hit ratios reduce physical I/O, yet storage still matters: cache misses, checkpoints, large scans, and cold workloads still require disk I/O.

Metrics to understand:

- Logical reads or buffer accesses.
- Buffer/cache hit ratio.
- Physical reads.
- Read-ahead/prefetch.
- Dirty pages and writeback/checkpoints.
- Page evictions and memory pressure.

A high hit ratio does not automatically prove system health. A query reading millions of cached buffers still burns CPU and memory bandwidth. Combine buffer accesses with execution time and rows returned.

### Database Buffer Pool vs. OS Page Cache

OS page cache usage varies by engine and configuration. Some engines rely heavily on their own buffer pool; certain I/O modes bypass or reduce page cache involvement. Understand whether your engine uses buffered I/O, direct I/O, or an equivalent mechanism.

Do not simply add database cache memory and OS cache memory together when both may cache the same blocks. Nor should you toggle page cache or direct I/O settings without measuring impact.

### Hot Data and Cold Data

Frequently accessed data benefits from staying cached; rarely accessed historical data can reside on slower storage tiers. Hot/cold tiering guides layout, though you must account for ad-hoc queries, period-end reports, and backfills.

## 8. Checkpoints and Writing Data Pages

Data pages are written to storage via checkpoints or background writers. Transaction logs/WAL enable recovery of changes not yet flushed to data files after a crash, per engine rules.

### Why Do Checkpoints Matter?

Checkpoints bound how much log must be replayed during recovery and drive dirty pages out to data storage. If checkpoints run too aggressively, write bursts can spike data I/O and hurt queries. If checkpoints are too infrequent, recovery must replay more log and log storage needs grow.

### Write Bursts and Checkpoint Smoothing

Some engines spread checkpoint writes over an interval rather than flushing all dirty pages at once. Checkpoint settings influence:

- Checkpoint frequency.
- WAL/log volume generated between checkpoints.
- Data page write rate.
- Recovery time.
- Storage write throughput and latency.

Never tune checkpoints solely to move a single metric. Evaluate write latency, checkpoint frequency, log generation, recovery objectives, and storage capability together.

### PostgreSQL

PostgreSQL uses WAL for durability and recovery. Checkpoints write dirty data pages to data files; WAL must be flushed before corresponding data pages under the write-ahead logging rule.

Parameters such as `checkpoint_timeout`, `max_wal_size`, and `checkpoint_completion_target` govern checkpoint scheduling and pacing depending on version. Raising `max_wal_size` can space checkpoints farther apart while requiring more WAL space and potentially longer recovery replay. Avoid universal defaults across all workloads.

Observe checkpoints and WAL via version-appropriate system views, such as `pg_stat_bgwriter`, `pg_stat_wal`, or newer I/O views.

### MySQL InnoDB

InnoDB uses the redo log and dirty-page flushing. Checkpoints advance as dirty pages flush to data files and older redo log space is reclaimed per engine mechanics. If dirty-page flushing falls behind, checkpoint age and redo pressure rise.

Monitor redo log capacity, dirty pages, flush rates, and version-appropriate InnoDB status metrics. Changes to redo capacity or flushing behavior must be benchmarked for both write workloads and crash recovery.

### SQL Server

SQL Server's transaction log and checkpoints coordinate to guarantee recovery. Checkpoints flush dirty pages from the buffer pool to data files and establish recovery points. Database recovery models, log backups, and log truncation govern transaction log size.

Monitor checkpoint activity, log flush waits, log growth, VLFs, and file I/O statistics. Distinguish whether a full transaction log stems from missing backups/truncation, long-running transactions, or slow storage; simply growing the file does not fix every root cause.

## 9. Temporary Space and Temp Spills

Sorts, hash joins, hash aggregates, `DISTINCT`, materializations, and other operations require workspace for intermediate data. When intermediate data exceeds granted memory, the engine writes part of it to temp storage.

### Common Causes

- Sorting millions of rows before `ORDER BY` or a merge join.
- Hash joins with an oversized build side or insufficient memory grant.
- Hash aggregates with too many distinct groups.
- `DISTINCT` or `GROUP BY` requiring large intermediate structures.
- Queries creating temporary tables.
- Window functions requiring partitioning/ordering sorts.
- Plans misestimating cardinality and under-allocating memory.

### Temp Spills Can Generate Massive I/O

A query may read its input table once while writing and reading intermediate data multiple times. Temp I/O raises latency, storage throughput, and queue depth. If temp shares a device with data/log, it can slow down all other streams.

### Distinguish Temp Spills from Explicit Temp Tables

Application-created temp tables may be an intentional query design choice. Temp spills occur when an operator cannot hold intermediate data in memory. Both may use the same temp storage depending on engine, yet their investigation and fixes differ.

### Fixing Temp I/O at the Root

Consider:

- Shrinking input rows with proper filters and pushing predicates early when semantics permit.
- Fixing cardinality estimates with accurate statistics.
- Designing indexes to provide pre-sorted order and avoid Sorts when net cost improves.
- Trimming intermediate row width by selecting only needed columns.
- Adjusting memory grants or work memory in a controlled manner.
- Breaking up queries or materializing intentionally when beneficial.
- Isolating temp storage if temp I/O causes significant contention and independent resources exist.

Not every Sort or Hash needs elimination. An in-memory operator that does not spill can be far cheaper than thousands of random index lookups.

## 10. Placing Temp Storage by Workload

Temp storage needs spare capacity and throughput for analytical queries, without letting temp monopolize shared storage resources.

### When to Separate Temp from Data/Log?

Consider separating when:

- Temp reads/writes represent a large share of total I/O.
- Sort/hash spills overlap with OLTP workloads.
- Data/log latency correlates with temp activity.
- Genuinely independent volumes or devices are available for temp.
- Storage and operational costs are lower than measured gains.

There is no need to separate if temp I/O is negligible, the storage pool already enforces independent QoS, or separation merely creates another mount point on the same underlying resource.

### Temp Capacity

Temp needs headroom for concurrent queries and large spill events. If temp fills up, queries fail or the system loses the ability to run operations requiring workspace.

Never size temp capacity from a single query alone. Account for concurrency, input sizes, spilling operators, and how long temp files persist.

### Limits and Monitoring

Monitor:

- Temp space used and free.
- Temp file creation rate.
- Temp bytes read/written.
- Number of spilling queries.
- Peak usage during busy hours.
- Which queries/sessions consume the most temp.
- Lifetime and cleanup of temporary objects.

Where supported by the engine, enforce quotas or limits per database/user/session, ensuring legitimate queries do not fail unexpectedly.

## 11. Tablespaces, Filegroups, and Storage Pools

Tablespaces or filegroups are logical mechanisms for mapping database objects to groups of files or storage locations. They help organize data, apply backup policies, manage permissions, migrate objects, and lay out storage.

### Tablespaces Do Not Create Performance by Themselves

Creating two tablespaces in two directories does not guarantee independent I/O. If both directories reside on the same volume or storage pool, they still share bandwidth and queues.

Verify the full mapping:

~~~text
Database object
      |
      v
Tablespace / Filegroup
      |
      v
File path / Volume
      |
      v
Storage pool / Controller / Network
      |
      v
Physical device or cloud service
~~~

### PostgreSQL Tablespaces

PostgreSQL tablespaces let you place relation files in different filesystem locations. You can use tablespaces to organize data/indexes or place groups of objects on suitable storage tiers. However, WAL has its own location and mechanism—you do not simply move WAL into a tablespace.

When using tablespaces, manage mount points, permissions, backup/restore paths across all nodes, and recoverability. If a mount disappears, the database may lose access to relations stored there.

### SQL Server Filegroups

SQL Server uses filegroups to group data files. You can place filegroups on different storage tiers, build partition schemes, or back up by file/filegroup where appropriate. Transaction logs are managed via separate log files outside data filegroups.

### MySQL InnoDB

InnoDB manages tablespaces such as the system tablespace, file-per-table tablespaces, general tablespaces, and temporary tablespaces depending on configuration. File placement and object movement depend on engine and version. Do not assume MySQL shares the exact same tablespace or log/temp separation model as PostgreSQL or SQL Server.

## 12. Placement Examples Across Three Workload Profiles

### Case A: Small-Transaction OLTP with Frequent Commits

Characteristics:

- Many short transactions.
- Frequent index lookups.
- Commit latency directly impacts requests.
- Scattered data page updates.
- Minimal temp spills.

Priorities:

- Log storage with consistent write latency and proper durability.
- Data storage with strong random I/O.
- Buffer pool sized for the active hot working set.
- Monitoring log flush waits, data read latency, and hot-page contention.
- Keeping backups or massive scans away from peak hours.

If independent volumes exist, separating log from data can reduce contention. Measure before and after under identical load.

### Case B: OLAP, Reporting, and Heavy Aggregation

Characteristics:

- Multi-page scans.
- Large sorts/hashes.
- Potentially significant temp spills.
- Sequential throughput is critical.
- Some long-running queries.

Priorities:

- Data storage with strong sequential throughput.
- Temp storage with ample capacity and bandwidth.
- Memory grants/work memory aligned with concurrency.
- Possibly offloading to read replicas or warehouses.
- Scheduling heavy reports/backups or enforcing resource groups.

### Case C: Mixed OLTP + ETL System

Characteristics:

- OLTP requires steady latency.
- ETL generates bulk reads/writes and heavy logs.
- Backups/checkpoints may overlap with batch loads.
- Replicas must keep up with log generation.

Priorities:

- Define ETL windows and rate limits.
- Monitor log generation, checkpoints, replication lag, and data I/O.
- Consider staging storage for large ingest loads.
- Separate temp if ETL triggers heavy spills.
- Avoid running backups, index rebuilds, and bulk loads concurrently if they saturate the same storage pool.

## 13. Storage Devices and Platform Characteristics

### HDD

HDDs offer low cost per GB and decent sequential throughput for contiguous reads/writes, yet mechanical seeks yield high random I/O latency. Better suited for archives, backups, or cold data than latency-sensitive commit paths.

### SATA SSD

SATA SSDs outperform HDDs in latency and random I/O, though capped by the SATA interface and controller design. Suitable for many moderate database workloads depending on requirements.

### NVMe SSD

NVMe typically provides low latency, high queue concurrency, and strong throughput. Still, performance depends on drive class, endurance, firmware, thermal throttling, and platform limits. Not all NVMe drives offer equal durability or sustained write performance.

### Network Block Storage and Cloud Volumes

Cloud volumes impose limits on IOPS, throughput, capacity, and burst credits by service tier. A volume may reach maximum performance only when provisioned with sufficient size or IOPS. Multiple volumes attached to one instance can still hit instance-level network bandwidth or I/O caps.

Check:

- Provisioned IOPS and throughput.
- p95/p99 latency.
- Burst balance or credits if applicable.
- Queue length and throttling.
- Instance, volume, and storage-account limits.
- Durability, replication, and failure domains.
- Whether snapshot/backup traffic shares bandwidth.

Never rely on peak spec-sheet numbers while ignoring real instance and storage-path limits.

### RAID and Controller Caches

RAID can boost throughput, IOPS, or fault tolerance depending on RAID level, disk count, controller, and workload. Controller write caches can improve performance if backed by proper power-loss protection. Unprotected caches risk data loss during power or hardware failures.

Understand write-through vs. write-back policies, battery/flash-backed caches, rebuild behavior, and degraded-array impact. RAID is never a substitute for backups.

## 14. Capacity, Growth, and Headroom

Storage needs room for current data, growth, indexes, logs, temp, backups, and maintenance operations.

A rough sizing view:

~~~text
Required capacity
  = data files
  + index files
  + transaction log/WAL
  + temp headroom
  + backup/archive per retention
  + headroom for growth and maintenance
~~~

Components may reside on different storage tiers, so you do not necessarily sum them onto one volume. The aim is ensuring each resource keeps healthy headroom.

### Why Avoid Running Storage Near Full?

When a filesystem or volume nears full capacity:

- The database may fail to extend data/log/temp files.
- Checkpoints or log generation may fail.
- Queries needing temp may abort mid-execution.
- Backups or restores may run out of space.
- Index rebuilds or maintenance requiring temp workspace may fail.
- Some filesystems and storage layers degrade in performance near full capacity.

Alert on both absolute free space, growth rate, and projected time to exhaustion. A volume with 20% free can still be dangerous if growth fills it faster than operations can respond.

### File Growth and Preallocation

Autogrowth is convenient, yet frequent file extensions during peak hours can cause pauses or fragmentation depending on engine and filesystem. Pre-sizing files for projected growth reduces frequent growth events.

Do not over-allocate wildly without considering backup, restore, replication, and storage cost. Base initial sizing and growth increments on metrics.

### Log Growth

Transaction logs need room for normal load, backup/truncation cadence, and long-running transactions. A full log can halt writes. Enlarging the log only buys short-term relief if the underlying cause is an uncommitted transaction, stalled log backups, or lagging replicas.

## 15. Backup, Archive, and Cold Data

Backups and archives both move large data volumes yet serve distinct purposes.

- **Backup:** a copy used to restore a database or subset of data.
- **Log archive:** retains transaction logs/WAL for point-in-time recovery or replication.
- **Archive data:** infrequently accessed historical data moved to cheaper storage tiers.
- **Snapshot:** a point-in-time storage or database image via platform mechanisms.

### Keep Backups Off the Primary I/O Path

If backups read all data files during peak hours, they compete with queries. You can:

- Schedule backups off-peak.
- Take backups from a replica if architecture and consistency allow.
- Throttle backup throughput.
- Write backups to a separate destination storage.
- Use snapshots or backup tools with appropriate mechanics.

Replicating backups onto a replica still consumes resources on that replica and can affect read queries or replication. Measure instead of assuming it is free.

### Archiving and Retention

Cold data can be compressed, moved to object storage, or stored in dedicated tables/partitions. Ensure:

- It remains searchable and restorable as required.
- Retention and legal holds are respected.
- Data is encrypted with proper access controls.
- Archive backups follow clear policies.
- Retrieval latency of cold data fits RTO/RPO targets.

Never delete production data before verifying archives and restoration procedures.

## 16. Filesystems, I/O Schedulers, and Device Operations

Databases depend on both hardware and the filesystem/OS layer.

Factors to understand:

- Vendor-supported filesystems and mount options.
- Block size, alignment, and sector size.
- I/O schedulers and kernel request queueing.
- Direct I/O vs. buffered I/O.
- TRIM/discard for SSDs.
- Multipathing and failover on SANs.
- Device mappers, LVM, RAID, and virtualization layers.
- File permissions, ownership, and mount persistence.

Never copy a mount option or scheduler setting from a generic benchmark blog across every system. Misconfiguration can weaken durability, break recovery, or put the database in an unsupported state.

### Direct I/O vs. Buffered I/O

Buffered I/O uses the OS page cache; direct I/O can reduce double caching and alter I/O alignment and completion semantics. Engines handle these differently by platform and version.

Do not flip direct I/O merely chasing cache hit percentages. Review engine documentation, RAM sizing, buffer pools, page caches, and representative benchmarks.

### Device Monitoring

At the OS layer, tools such as `iostat`, `perfmon`, or cloud monitoring report:

- Read/write IOPS.
- Read/write throughput.
- Average and percentile latency if supported by the platform.
- Queue depth.
- Utilization and throttling.
- Await/service time.
- Errors, retries, and timeouts.
- Free space and growth rates.

Tools report metrics at different layers. For example, 100% utilization on one physical disk does not carry the same meaning as on a provisioned cloud volume; understand your platform's exact definitions.

## 17. Reading Storage Bottleneck Symptoms

Never conclude storage is the bottleneck merely because queries are slow or disk utilization is high. Combine database waits, execution plans, and device metrics.

### Slow Data Read Symptoms

- Rising buffer misses or physical reads.
- High read latency.
- Queue depth rising alongside query p95/p99 latency.
- Large scans or index lookups triggering heavy random reads.
- Low CPU while queries wait on I/O.
- High buffer cache churn.

Investigation steps:

1. Identify which queries and plan nodes read heavily.
2. Check indexes and cardinality.
3. Check for wide scans or random heap fetches.
4. Compare logical reads against physical reads.
5. Check storage latency and queues.
6. Inspect cache size, working set, and concurrent scans.

### Log Bottleneck Symptoms

- Rising commit latency.
- Rising log flush/sync wait events.
- High log write latency or queues.
- Slow synchronous replication acknowledgments.
- Falling transaction throughput despite fast statement execution.

Investigation steps:

1. Measure commit latency separately.
2. Check WAL/log write rates.
3. Inspect log storage and IOPS/throughput limits.
4. Check synchronous replication.
5. Inspect transaction sizes and group commit.
6. Compare with and without batch/backup workloads running.

### Temp Bottleneck Symptoms

- Rising temp bytes read/written.
- Sort/hash spills appearing in plans.
- Rising temp volume latency/queues.
- Queries with `GROUP BY`, `ORDER BY`, `DISTINCT`, or hash joins slowing down.
- Unrelated queries slowing down when large reports run.

Investigation steps:

1. Identify queries generating temp usage.
2. Check estimated/actual rows and memory grants.
3. Reduce input rows or row width if possible.
4. Improve statistics/indexes/sort order.
5. Tune memory in a controlled manner.
6. Consider isolating temp storage if independent resources exist.

### Checkpoint or Writeback Bottleneck Symptoms

- Data write latency spiking periodically.
- Checkpoints or dirty-page flushing creating bursts.
- WAL/log generation outpacing data flush rates.
- Growing write queues and worsening write transaction p99.

Inspect checkpoint frequency, dirty page counts, storage throughput, log capacity, and concurrent workloads. Increasing log size can lower checkpoint frequency but does not replace ensuring data storage can sustain writes.

## 18. Engine-Specific Metrics

View and counter names vary by version, though the following groups are good starting points.

### PostgreSQL

Common observation sources:

- **`pg_stat_activity`:** session states, queries, and wait events.
- **`pg_locks`:** locks and blocking relationships.
- **`pg_stat_io`** in supported versions: I/O stats by backend/object/context.
- **`pg_stat_bgwriter`** and related checkpoint stats: background writer/checkpoint activity per version.
- **`pg_stat_wal`:** WAL generation and write/sync stats.
- **`pg_stat_database`:** database-level metrics such as blocks read/hit and temp files/bytes.
- **`EXPLAIN (ANALYZE, BUFFERS)`:** per-query buffer access metrics.

Example inspecting database-level overview columns:

~~~sql
SELECT
    datname,
    blks_read,
    blks_hit,
    temp_files,
    temp_bytes
FROM pg_stat_database
WHERE datname = current_database();
~~~

These are cumulative counters since the last stats reset; sample at two timestamps to compute rates of change. Never draw conclusions about current load from a single cumulative total.

### MySQL InnoDB

Starting points:

- **`SHOW ENGINE INNODB STATUS`:** InnoDB state, deadlocks, buffer pool, and I/O.
- **Performance Schema:** file I/O, waits, lock waits, and statement metrics.
- **`sys` schema:** easier-to-read summary views.
- InnoDB buffer pool statistics.
- Redo log, checkpoint age, and dirty-page metrics per version.
- Temporary table and sort metrics.

Distinguish server-wide counters from per-session or per-statement counters. Where possible, correlate query digests with file I/O and wait events.

### SQL Server

Inspect:

- **`sys.dm_io_virtual_file_stats`:** per-database-file I/O metrics.
- Wait statistics such as **`PAGEIOLATCH`**, **`WRITELOG`**, and `tempdb`-related waits.
- **`sys.dm_db_file_space_usage`** and `tempdb` info.
- Buffer cache and memory grants.
- Extended Events for file I/O, spills, deadlocks, or waits.
- Actual execution plans with sort/hash spill warnings.

DMVs are typically cumulative since startup or reset; take deltas over time intervals. Never compare two servers directly if uptimes or workloads differ.

## 19. Example Analysis of an OLTP System Running Reports

An order-management system runs on a single storage pool. During peak hours:

- Order-creation API commit latency rises from 8 ms to 70 ms.
- Order listing queries also slow down.
- A daily aggregation report runs at the same time.
- The report's execution plan shows `HashAggregate` and `Sort` spills.
- Storage metrics show rising temp write throughput and queue depth.
- Log flush latency also climbs, yet log volume barely changed.

### Hypothesis

The report generates heavy temp I/O and contends for storage bandwidth/queues with data and logs. Slow log flushes may stem from contention on the shared storage pool rather than higher log volume.

### Verification Steps

1. Collect aligned timelines: query latency, temp bytes, log flush latency, data I/O, and queues.
2. Run the report alone in a test environment to measure its temp footprint.
3. Check cardinality and memory grants to see why spills occur.
4. Test controlled query/index fixes or memory grant tuning.
5. Test placing temp on a volume with independent resources if the platform supports it.
6. Re-run the mixed workload and compare p95/p99 for both the API and the report.
7. Assess cost and failure modes of the new storage layout.

If isolating temp stops the report from inflating log/data latency, the hypothesis is supported. If all three volumes still hit the same backend cap, splitting directories will not help.

## 20. Storage Layout Design Workflow

A practical workflow:

1. **Classify workloads:** OLTP, OLAP, ETL, backups, replication, and retention.
2. **Classify I/O streams:** random read/write, sequential scan, synchronous log write, temp spill, and backup streams.
3. **Measure baseline:** latency, IOPS, throughput, queue depth, CPU, memory, and waits.
4. **Map storage:** trace which volumes, pools, and devices hold data files, logs, temp, and backups.
5. **Identify contention:** find which I/O streams contend and when.
6. **Define targets:** commit latency, query p95/p99, scan throughput, temp capacity, recovery time.
7. **Propose layout:** place data/log/temp/backup according to resource independence and failure domains.
8. **Verify durability:** confirm write caches, replication, backups, and recovery still meet requirements.
9. **Benchmark one change at a time:** isolate each change or related group.
10. **Run mixed workloads:** do not measure each load type solely in isolation.
11. **Test peak scenarios:** concurrent backups, checkpoints, ETL, and queries.
12. **Document baseline and operations:** dashboards, alerts, capacity, and growth plans.

### Make One Measurable Change at a Time

If you move logs, move temp, tune memory, change checkpoints, and add indexes all at once, it is nearly impossible to tell which change helped. Whenever possible, change one variable at a time or use controlled experiments.

## 21. Appropriate Storage Benchmarking

Benchmarks should mirror database I/O sizes, read/write ratios, queue depth, concurrency, and durability.

### Do Not Run Only Sequential Throughput Tests

A large sequential write test can achieve high MB/s while failing to model small synchronous commits. Conversely, a 4 KB random test does not model backups or table scans.

Build dedicated profiles:

| Profile | I/O Pattern to Simulate | Target |
|---|---|---|
| Transaction log | Small sequential writes, synchronous, latency-sensitive | Commit latency |
| OLTP data | Random reads/writes, small blocks, concurrent | IOPS and latency |
| Analytics scan | Sequential reads, large blocks | Throughput |
| Temp spill | Mixed reads/writes, large files, bursts | Temp latency/throughput |
| Backup | Sequential read source and write destination | Backup duration, contention |
| Restore | Sequential writes/redo followed by random access | RTO and recovery |

### Control Test Conditions

- Keep data, query mix, and concurrency consistent.
- Measure both warm-cache and cold/controlled-cache where appropriate.
- Never run destructive write benchmarks on production volumes.
- Run long enough to observe steady state, not just short bursts.
- Record latency percentiles, IOPS, MB/s, and queue depth.
- Check throttling, burst credits, and instance limits.
- Measure while mixed workloads are active.
- Run backup/restore tests to confirm recovery.

### Evaluate Durability

A write benchmark that runs fast by skipping flushes or using unprotected caches does not reflect durable write capability. Use production-equivalent durability settings and verify storage/controller caches have proper protection.

## 22. Capacity and Operational Alerting

A storage dashboard should track each file group or volume separately.

Useful alerts:

- Free space below threshold and projected time to full.
- Abnormal data/log/temp growth.
- IOPS or throughput hitting quotas.
- Sustained increases in p95/p99 latency.
- Queue depth rising alongside latency.
- Falling cloud burst credits or volume throttling.
- Temp space nearing full.
- Rapidly growing transaction logs/WAL or stalled truncation/archiving.
- Growing checkpoint backlogs or dirty pages.
- Rising replication lag.
- Backups exceeding their window.
- Storage errors, timeouts, or retries.

Combine static thresholds with trends. For example, a volume at 30% free growing 5% per hour demands faster action than one at 10% free that is barely growing.

## 23. Common Pitfalls

- **Separating directories on a shared storage pool:** fails to create independent I/O resources.
- **Looking only at MB/s:** overlooks latency and IOPS for logs or OLTP.
- **Looking only at IOPS:** overlooks block size, throughput, and queueing.
- **Using one benchmark for every file type:** logs, data, temp, and backups have different I/O patterns.
- **Placing logs on fast storage without durability:** unprotected caches risk data loss on failure.
- **Letting temp and data contend unmonitored:** heavy spills can slow OLTP queries.
- **Raising memory solely to avoid spills:** risks memory pressure under high concurrency.
- **Expanding log size without finding the root cause:** long transactions or replication lag will still fill the log.
- **Running backups, ETL, and index rebuilds during peak hours:** triggers competing I/O bursts.
- **Ignoring checkpoints:** write bursts can cause periodic latency spikes.
- **Checking only cache hit ratios:** high logical reads still burn CPU and memory bandwidth.
- **Treating RAID as backup:** RAID does not protect against accidental deletes, logic bugs, or site disasters.
- **Leaving temp and backups out of capacity planning:** volumes can fill during peak workloads.
- **Comparing cloud volumes on spec-sheet maximums alone:** ignores instance, network, and quota limits.
- **Changing multiple settings simultaneously:** obscures what caused improvement or regression.

## 24. Checklist for Data, Log, and Temp Placement

Before deploying or altering a storage layout, answer:

1. Is the primary workload OLTP, OLAP, ETL, or mixed?
2. Which volumes/storage pools currently hold data, indexes, logs, temp, backups, and archives?
3. Which I/O streams are random, sequential, or synchronous?
4. What are current p50/p95/p99 latency, IOPS, throughput, and queue depth?
5. Does commit latency correlate with log flush latency?
6. Which queries cause temp spills and how much temp I/O do they generate?
7. Do data scans, backups, or checkpoints contend with logs?
8. Are separated volumes genuinely independent across devices, pools, and network paths?
9. Are buffer pool/cache hits, physical reads, and working sets measured?
10. Are checkpoints and log generation balanced with data write throughput?
11. Do data/log/temp/backup volumes have headroom and growth alerts?
12. Are durability, replication, backup, and recovery requirements preserved?
13. Do benchmarks model real I/O patterns and concurrency?
14. Have mixed workloads been measured before and after changes?
15. Are runbooks ready for full volumes, throttling, log backlogs, temp exhaustion, and storage failures?

## Conclusion

Data, log, and temp placement should reflect workload I/O characteristics. Data files serve table and index reads/writes; transaction logs/WAL sit on the commit durability path; temp storage absorbs intermediate data from sort/hash spills; backups and archives drive periodic heavy streams. Each has distinct demands for latency, IOPS, throughput, queue depth, capacity, and durability.

Separating data, logs, and temp only helps when it reduces contention on genuinely independent resources. Separate tablespaces or directories add no I/O capacity if they share the same storage pool. Measure from execution plans down through database waits to hardware devices, understand checkpoints/caches/temp spills, budget headroom for growth and recovery, and benchmark mixed workloads with production-grade durability. Good placement is whatever reduces measured bottlenecks while preserving data safety and operability.
