# IOPS, Bandwidth, Device Latency, and I/O Queue

## 1. Why Can't Storage Performance Be Measured by Capacity Alone?

A database management system can have plenty of disk space and still be slow at reading or writing. Queries that need to read many random pages may be limited by the number of I/O operations per second; large table scans or backups may be limited by bandwidth; transaction commits may be slow while waiting for log flushes; and when too many requests wait on a device at once, latency rises sharply even if the storage's nominal IOPS remains high.

To analyze a storage bottleneck, four metrics must be examined together: **IOPS** (number of read/write operations per second), **throughput/bandwidth** (bytes transferred per second), **latency** (time to complete an I/O request), and **queue depth** (number of requests waiting or in flight). These four metrics are interrelated but not interchangeable. A volume with high IOPS will not necessarily achieve high bandwidth with small block sizes; a volume achieving large throughput on sequential reads will not necessarily handle random access well; and increasing queue depth can increase throughput within a load range while also increasing latency.

In database performance tuning, storage metrics must be connected to how the database accesses data: reading random pages from indexes, sequential scanning, writing transaction logs, checkpoints, sort/hash spills, backups, and replication. This lesson presents how to read these metrics, understand the mathematical relationships between them, identify saturated devices, and design measurements that match the actual workload.

## 2. The Four Core Metrics

### 2.1. IOPS — I/O Operations Per Second

IOPS (Input/Output Operations Per Second) is the number of read or write requests completed in one second. It can be broken down into:

- Read IOPS: number of read operations per second.
- Write IOPS: number of write operations per second.
- Total IOPS: combined reads and writes according to the counting method of the tool or provider.

IOPS describes the number of operations performed, not directly the amount of data. One 4 KiB I/O and one 1 MiB I/O can each be counted as one operation, even though the byte volume differs by 256x.

For example, a device completing 20,000 read requests per second with an 8 KiB block size has a read IOPS of 20,000. If the average block size is 64 KiB and IOPS remains 20,000, the amount of data transferred will be eight times larger.

IOPS is useful when the workload consists of many small operations, especially random access to indexes and data pages. However, IOPS must be considered alongside I/O size, read/write mix, latency, and queue depth. Two benchmark results cannot be compared using IOPS alone if block sizes or read/write ratios differ.

### 2.2. Throughput — Data Bandwidth

Throughput is the amount of data transferred per unit of time, usually expressed in MB/s or MiB/s. Approximate formula:

\[
\text{Throughput (bytes/s)} = \text{IOPS} \times \text{I/O size (bytes)}
\]

For example, with an average 8 KiB block:

\[
20,000 \times 8,192 = 163,840,000\text{ bytes/s}
\]

This is equivalent to roughly 163.84 MB/s in decimal or 156.25 MiB/s in binary. If tools display MB/s and MiB/s differently, check unit conventions before comparing.

Throughput matters for full table scans, sequential reads, backups, restores, bulk loads, checkpoints, and data transfers between storage tiers. A device may achieve high throughput with large blocks while not achieving high IOPS with small blocks.

### 2.3. Latency — Latency of a Request

Latency is the time from when an I/O request is submitted until it completes at the tool's measurement point. Latency may include time spent in the queue, time spent being processed by the device, and time spent traversing driver, hypervisor, or network storage layers.

Common metrics:

- Average latency: mean latency.
- p50: half of the requests complete within this time or faster.
- p95: 95% of requests complete within this time or faster.
- p99/p99.9: represents the slow tail of the distribution.
- Read latency and write latency: should be separated because devices and workloads may handle the two types differently.

A low average does not guarantee a good experience if p99 is very high. A small number of slow requests can cause synchronous queries, checkpoints, or commits to miss SLOs. When analyzing, measure histograms/percentiles within the same time window and for the same I/O type.

### 2.4. Queue Depth — Depth of the Queue

Queue depth is the number of outstanding I/O requests: submitted but not yet completed. Depending on the tool, this number may include requests waiting at the OS, driver, controller, or device layer. Some metrics report instantaneous queue depth; others report an average over the sampling interval.

Too low a queue depth may leave the device underutilized without exploiting its parallel processing capability. Too high a queue depth can cause requests to wait longer, raise latency, and cause head-of-line blocking. The right level depends on the device, I/O type, number of hardware queues, number of workers, and latency targets.

There is no single optimal queue depth across HDD, SATA SSD, NVMe, SAN, or cloud volumes. You need to measure throughput and latency across multiple queue levels under a representative workload, then choose the point that meets SLOs rather than the level yielding maximum IOPS.

## 3. Relationships Between IOPS, I/O Size, Throughput, and Latency

### 3.1. Same IOPS but Different Throughput

| IOPS | I/O Size | Approximate Throughput |
|---:|---:|---:|
| 20,000 | 4 KiB | 78.1 MiB/s |
| 20,000 | 8 KiB | 156.3 MiB/s |
| 20,000 | 16 KiB | 312.5 MiB/s |
| 20,000 | 64 KiB | 1,250 MiB/s |

The table assumes every I/O has the same size and IOPS is the number of operations completed per second. In real systems, I/O sizes vary, read/write mixes differ, and a single database request may be merged or split into multiple requests at the storage layer.

### 3.2. Same Throughput but Different IOPS

If throughput is 400 MiB/s:

- With 4 KiB blocks, about 102,400 IOPS are needed.
- With 8 KiB blocks, about 51,200 IOPS are needed.
- With 64 KiB blocks, about 6,400 IOPS are needed.

Therefore, a 1 MiB sequential benchmark cannot represent an 8 KiB random database workload. A high-throughput volume may still fail to serve many small operations with low latency.

### 3.3. Little's Law and Outstanding Requests

In a stable system, Little's Law describes the relationship between the average number of requests in the system, the completion rate, and the residence time:

\[
L = \lambda \times W
\]

Where:

- \(L\): average number of requests in the system, including waiting and in-service.
- \(\lambda\): throughput in requests per second.
- \(W\): average time each request spends in the system, in seconds.

For example, if a device completes 10,000 I/Os/s and the average response time is 2 ms (0.002 seconds):

\[
L = 10,000 \times 0.002 = 20\text{ requests}
\]

The value 20 is the average number of outstanding requests across the corresponding measurement boundary. It is not a recommendation to set queue depth to 20 for every workload. If latency is measured at the application side while IOPS is measured at the device side, the two numbers may not share the same boundary and the calculation no longer applies directly.

### 3.4. Increasing Queue Depth Does Not Make a Device Infinitely Faster

When queue depth increases from a very low level, the device gains more work to process in parallel, so throughput increases. Once resource limits are reached, additional requests mainly increase wait time. The curve typically looks like this:

```text
Throughput
   ^                    _____________
   |                ___/
   |            ___/
   |         __/
   |      __/
   |_____/
   +----------------------------------> Queue depth
             saturation region

Latency
   ^                              ____
   |                         ____/
   |                    ____/
   |               ____/
   |          ____/
   |_________/
   +----------------------------------> Queue depth
```

This is an illustrative diagram. Real devices may have multiple plateau regions, separate IOPS/throughput caps, or changes depending on the read/write mix. A good operating point usually lies before the region where latency rises steeply, not necessarily at the queue depth producing the highest throughput.

## 4. Block Size and Access Patterns

### 4.1. Random I/O and Sequential I/O

Random I/O accesses non-contiguous regions in the address space. It commonly occurs during index lookups, nested-loop lookups, or queries fetching a small number of rows scattered across many pages.

Sequential I/O accesses contiguous or ordered regions. It commonly occurs during full table scans, ordered index scans, backups, or streaming log file reads.

Random I/O tends to be limited by IOPS and latency; sequential I/O generally leverages throughput and read-ahead better. This is a tendency, not an absolute rule: SSDs/NVMe handle random I/O far better than HDDs, while SAN/cloud storage characteristics depend on the backend and service limits.

### 4.2. Database Page Size Does Not Always Match Storage Block Size

Databases typically manage data in pages, such as 8 KiB or 16 KiB pages depending on the engine. The operating system, filesystem, and device have their own sector, block, or request sizes. A single database page read may be served from the filesystem cache, merged with adjacent I/O, split into multiple requests, or transformed into a larger request.

Therefore:

- Do not assume one logical page read equals exactly one physical I/O.
- Do not infer device IOPS directly from database logical read counts.
- Distinguish between buffer cache hits, physical reads, read-ahead, and storage requests.
- When comparing benchmark block sizes, use sizes close to the database workload while also measuring large sequential streams.

### 4.3. Read-Ahead and Prefetch

When a database detects a query reading a sequence of pages, the engine may request read-ahead/prefetch. This reduces per-page waits and increases throughput. However, overly aggressive read-ahead can read unused data, putting pressure on caches and competing with random reads or log flushes.

If large scans slow down random queries, check read-ahead, buffer cache, scan concurrency, and storage queues. Tuning queries to avoid unnecessary scans is usually more effective than simply adding IOPS.

## 5. Read/Write Mix and Database Workload Characteristics

### 5.1. Reading Data Pages and Indexes

Index lookups can generate many small random reads if pages are not in the buffer pool. A query reading a few rows via an index typically needs low latency more than peak throughput. If a query performs thousands of individual lookups, total execution time may be dominated by per-access latency and parallelism.

Covering indexes, appropriate clustering, partition pruning, and improved locality can reduce the number of pages that must be read. Before buying higher storage IOPS, determine whether a query reads too many pages because of its execution plan or because the data is not cached.

### 5.2. Transaction Log and Redo Log

Transaction logs typically involve sequential write streams and require low latency at the flush step during synchronous commits. A transaction may wait on log flush even though data pages have not yet been written out. Thus, write latency on the log volume can directly affect commit latency.

Measure log writes/flushes separately if possible. If log and data files share a saturated backend, checkpoints or bulk writes can increase the log queue. Separating logical volumes only helps if underlying resources such as devices, controllers, queues, or IOPS limits are actually separated.

### 5.3. Checkpoints and Dirty Page Writeback

Checkpoints and background writers flush dirty pages from the buffer pool to data files. This activity can cause write bursts or sustained writeback. If page write rates compete with log flushes, commit latency can increase.

Monitor checkpoint duration, pages written, dirty pages, log flush latency, and storage queues along the same timeline. A latency spike coinciding with a checkpoint is a clue worth investigating, though not sufficient proof that the checkpoint is the sole cause.

### 5.4. Temp I/O and Spills

Sorts, hash joins, hash aggregates, or large data-processing operations can exceed memory budgets and spill to temporary space. Temp I/O generates additional reads and writes, which may be sequential or multi-stream depending on the engine. If temp files share storage with data/log, they can raise queues and latency for other workloads.

Inspect memory grants, actual rows, sort/hash spills, temp file bytes, and related waits. Reducing intermediate data, improving statistics, or tuning queries can cut temp I/O and free up storage capacity.

### 5.5. Backup, Restore, and Replication

Backups and restores can generate large sequential throughput streams; replication can read/write logs and ship data over the network; CDC or ETL can scan multiple partitions. These background tasks compete for I/O with online queries.

Schedule backups, throttle their rate if the engine supports it, and allocate resources appropriately. Never evaluate storage only while the database is idle; measure when background workloads and online queries run together.

## 6. Storage Devices and Performance Limits

### 6.1. HDD

HDDs use mechanical components with seek time and rotational latency. Random I/O usually has much higher latency than sequential I/O. A single drive may achieve decent sequential throughput but low random IOPS.

RAID, caching, and multiple spindles can increase parallelism, but read/write penalties, parity updates, and rebuilds affect performance. When a database workload has heavy random read/write activity, examine IOPS, latency, and queues across the entire array rather than single-drive specs.

### 6.2. SATA SSD and NVMe

SSDs eliminate mechanical seek time and generally improve random IOPS and latency. SATA is limited by its interface and controller; NVMe supports multiple queues and outstanding commands, enabling better parallelism.

However, SSDs/NVMe still have limits from controllers, NAND, garbage collection, write amplification, endurance, thermal throttling, and caches. When a device heats up or endures sustained writes, latency can rise even if short initial benchmarks look great. Measure sustained workloads, not just burst IOPS.

### 6.3. SAN, NAS, and Network Storage

Networked storage adds latency from the network, switches, protocols, controllers, and backend arrays. A single request may traverse multiple queue layers. Network bandwidth, RTT, packet loss, congestion, and concurrent clients all affect results.

When running a database on SAN/NAS, correlate metrics across the host, fabric/network, and storage array. The host may report high queues because the array is busy; the array may report low cache latency while the host is still waiting on the network or multipath failover.

### 6.4. Cloud Block Volumes and Tier Limits

Cloud volumes typically impose IOPS, throughput, or burst credit limits based on volume type, provisioned capacity, and instance bandwidth. A volume may reach burst levels briefly and then drop once credits are exhausted; or throughput may be capped by the instance even when the volume has headroom.

When measuring cloud storage, check:

- Provisioned IOPS and throughput of the volume.
- IOPS/throughput limits of the instance or VM.
- Burst balance/credits if the service uses them.
- Queue depth, latency, and throttling metrics.
- Multi-attach or volume sharing with other workloads.
- Availability zone placement, network path, and cache type.

Do not rely solely on maximum numbers in pricing tables. Actual performance depends on block size, read/write mix, queue depth, instance limits, and how long load is sustained.

## 7. I/O Saturation and Common Symptoms

A device can saturate in several ways:

- Hitting the IOPS limit while throughput remains low due to small blocks.
- Hitting the throughput limit while IOPS is not yet high due to large blocks.
- Queue depth rising continuously with latency rising alongside it.
- Storage throttling from exceeding provisioned limits or exhausting burst credits.
- Write latency increasing due to checkpoints, log flushes, or cache destaging.
- A specific device or queue saturating while overall system metrics still show headroom.

Symptoms to read together:

| Metric | Notable Signal | Interpretation |
|---|---|---|
| IOPS | Hits provisioned ceiling or plateaus | May be capped by operations per second |
| Throughput | Approaches MB/s limit | May be bandwidth-bound or driven by large blocks |
| Latency | p95/p99 rises rapidly | Queueing, throttling, or slow backend |
| Queue depth | Sustains upward growth while throughput flattens | Requests piling up; device cannot keep pace |
| Read/write split | One side shows noticeably higher latency | Possible read/write imbalance or write penalty |
| Utilization | Continuously high | Suggests busy device, though calculation depends on device/driver |
| Throttling/credit | Throttle events occur or credits drop | Volume/instance hitting service limits |

Do not draw conclusions from a single metric. For example, `%util=100` on a traditional single-queue device may indicate a busy device, whereas on multi-queue NVMe, RAID, or virtual devices the interpretation differs. Conversely, low `%util` does not prove storage is not the bottleneck if requests are waiting on the network, hypervisor, or controller.

## 8. Measuring at the Operating System

### 8.1. Linux: iostat

`iostat -x 1` can display metrics such as `r/s`, `w/s`, `rkB/s`, `wkB/s`, `await`, `aqu-sz`, and `%util` depending on the sysstat version.

- `r/s`, `w/s`: read/write operations per second per device.
- `rkB/s`, `wkB/s`: read/write throughput.
- `await`: average time to complete a request, typically including queue wait and service time as defined by the tool.
- `aqu-sz`: average queue length.
- `%util`: percentage of time the device had at least one outstanding I/O as measured by the tool; not always the percentage of maximum capacity on highly parallel devices.

Example reading: if `w/s` is steady, `wkB/s` increases, and `await` climbs sharply, write size or write pressure may have grown. If `aqu-sz` stays high while throughput plateaus, investigate IOPS/throughput limits or the backend.

Sample over a long enough window to observe steady load, and record timestamps to correlate with database waits, checkpoints, backups, and batch jobs.

### 8.2. Linux: Distinguishing Devices and Filesystems

Measuring at the block device does not always reveal which file generates the I/O. You need to map filesystems, logical volumes, device mappers, multipathing, and the storage backend. Tools such as `lsblk`, `findmnt`, `dmsetup`, or vendor utilities help trace the path.

A database may place data, logs, and temp on different mounts that share the same physical pool. Verify the lowest layer before concluding that separating mounts has separated resources.

### 8.3. Windows: Performance Monitor

In Windows Performance Monitor, common counters include:

- `PhysicalDisk\Disk Reads/sec` and `Disk Writes/sec`.
- `PhysicalDisk\Disk Read Bytes/sec` and `Disk Write Bytes/sec`.
- `PhysicalDisk\Avg. Disk sec/Read` and `Avg. Disk sec/Write`.
- `PhysicalDisk\Current Disk Queue Length` or an appropriate queue counter.
- `PhysicalDisk\% Disk Time` and per-volume counters if needed.

Read counters for the exact disk/volume instance. `Avg. Disk sec/Read` and `Avg. Disk sec/Write` are typically in seconds; multiply by 1,000 to convert to milliseconds. Queue length represents waiting/in-progress requests as reported by Windows and drivers, and should not be compared directly to queue depth from another tool if measurement boundaries differ.

### 8.4. Benchmark Tools

`fio` on Linux and DiskSpd on Windows can generate workloads to test IOPS, throughput, latency, and queue depth. Run them only against test files or dedicated volumes with disposable data; never point write benchmarks directly at block devices holding an active database.

An illustrative `fio` example for 8 KiB random reads on a dedicated test file:

```bash
fio --name=db-randread \
  --filename=/mnt/bench/fio-testfile \
  --size=10G --rw=randread --bs=8k \
  --ioengine=libaio --direct=1 \
  --iodepth=16 --numjobs=4 \
  --time_based --runtime=60 \
  --group_reporting
```

The path must be a prepared test file on a test volume; never use database files, log files, or raw devices. Replace `--rw=randread` with `randwrite` only when overwriting the test file contents is acceptable. The `ioengine` parameter must match your kernel and `fio` version; another engine may be used depending on the environment.

Short benchmarks may measure only caches or burst credits. Warm up, run long enough to reach steady state, record latency histograms, and avoid generating load that impacts production. A synthetic benchmark does not replace measuring real database workloads.

## 9. Measuring from Inside the Database Engine

### 9.1. Logical I/O and Physical I/O

A logical read occurs when the database requests a page from the buffer manager. The page may already reside in the buffer pool, requiring no storage read. A physical read is a read operation from the storage layer as defined by the engine; it may be affected by read-ahead, OS caches, and storage caches.

Thus, high logical reads do not necessarily mean high storage IOPS. If a query performs millions of logical reads with a near-100% buffer hit ratio, the bottleneck may be CPU, memory bandwidth, or buffer pool page access. If physical reads are high and latency increases, storage may be the limiting factor.

### 9.2. PostgreSQL

PostgreSQL views and statistics help separate database I/O from OS I/O:

- `pg_stat_database`: blocks read and cache hits per database.
- `pg_stat_io` (PostgreSQL 16+): I/O statistics by backend/object/context depending on version.
- `pg_stat_bgwriter` and version-specific checkpoint statistics: monitor background writer and checkpoint activity.
- `pg_stat_wal`: monitor WAL volume and WAL write/sync activity in supported versions.
- Wait events: identify backends waiting on I/O, WAL, or locks.

Counters are typically cumulative since last reset or server start. Take snapshots at the start and end of a measurement window, compute deltas, and correlate with `iostat` or storage metrics. Column names change across versions; consult the exact version documentation before building dashboards.

### 9.3. SQL Server

SQL Server provides `sys.dm_io_virtual_file_stats` to inspect read/write counts, bytes, and cumulative I/O time per database file. This DMV is typically used by taking two snapshots and computing deltas to derive average latency over the interval.

Wait statistics such as `PAGEIOLATCH_*` can show sessions waiting on page I/O; `WRITELOG` relates to waiting on log flushes. However, wait stats represent cumulative wait time and must be broken down by workload—they do not automatically prove disk is the root cause. Compare against file-level I/O latency, OS counters, and storage metrics.

### 9.4. MySQL/InnoDB

InnoDB status, Performance Schema, and summary tables in the `sys` schema provide metrics on the buffer pool, data file I/O, redo log, and file waits. `Innodb_buffer_pool_read_requests` tracks logical read requests; `Innodb_buffer_pool_reads` reflects reads that had to go to data files according to the engine's counting. Their ratio helps understand cache behavior, though it does not replace latency measured at storage.

Metrics to correlate include data file reads/writes, redo log writes/flushes, fsyncs, pending I/O, buffer pool dirty pages, and checkpoints. Metric names and reset behavior may vary between MySQL/MariaDB and across versions.

## 10. Separating Workloads by Data, Log, and Temp

A database server typically has at least three I/O groups:

| Group | Typical Characteristics | Priority Metrics |
|---|---|---|
| Data files | Random reads/writes, read-ahead, checkpoints | Read/write IOPS, throughput, latency, queue, cache hit |
| Transaction log | Sequential writes, synchronous flush on commit | Write latency, flush latency, throughput, queue, and p99 |
| Temp/scratch | Sort/hash spills, temp tables, work files | Throughput, IOPS, spill bytes, queue, and contention with data/log |

Separating files does not automatically separate resources. Verify whether they reside on the same physical device, RAID group, SAN pool, cloud volume backend, or shared instance bandwidth.

If log flushes slow down during data checkpoints, check whether the two groups share a backend. If temp spills slow down other queries, inspect memory grants and intermediate data sizes before increasing IOPS. If random data reads are slow, inspect the buffer cache, index access paths, and locality.

## 11. Reading Queue Depth Properly

### 11.1. Queues at Multiple Layers

An I/O request can pass through multiple queues:

1. Database I/O scheduler or worker queue.
2. Operating system and block layer.
3. Device driver or NVMe submission queue.
4. HBA/controller, RAID, or SAN queue.
5. Network queue when using remote storage.
6. Internal queue of the storage array or cloud service.

A queue metric at the host does not necessarily reflect total requests in the array. One layer can have a low queue while a downstream layer is congested, still producing high latency.

### 11.2. Low Queue Depth Is Not Always Good

If queue depth is near 0 and throughput is low, the device may lack enough requests to process in parallel. Causes can include a sequential workload with few outstanding requests, an application issuing synchronous I/O one step at a time, or a database constrained by workers.

Do not raise queue depth at all costs. Increasing application concurrency can cause more transactions to contend on locks, increase memory pressure, and worsen p99. Distinguish between an underfed device and a database unable to issue more I/O due to sequential dependencies.

### 11.3. High Queue Depth Does Not Always Mean the Device Is the Root Cause

High queues can result from the database sending excessive I/O due to large scans, insufficient cache, checkpoint bursts, or temp spills. Increasing provisioned IOPS may relieve symptoms without eliminating redundant work.

Locate the source generating the requests: query plans, physical read counts, read-ahead, checkpoints, backups, index rebuilds, ETL, and concurrency. Reducing unnecessary requests can improve latency across the entire workload.

## 12. The Latency Problem: Average, Percentiles, and Tail

### 12.1. Why Percentiles Matter

Suppose 99% of read requests finish in 2 ms, but 1% take 80 ms. The average may still appear low, yet a query waiting for all required pages can be impacted by that slow request. Transactions with many serial I/Os can also accumulate latency.

Collect histograms or percentiles separately for reads/writes, log/data/temp, and each volume. Do not rely only on averages over long windows, as they mask short spikes.

### 12.2. Latency at the Database Layer vs. Storage Layer

Database wait time can include waiting for workers, locks, schedulers, or I/O. Storage latency is usually measured from when a request reaches a device layer or provider until completion. The two numbers do not have to match.

For example, a query waiting 20 ms on `PAGEIOLATCH` includes page I/O wait time, but should not be equated directly with device-wide `Avg. Disk sec/Read`. Compare at the same timestamp, file, and workload; distinguish wait duration, request latency, and queueing.

### 12.3. Tail Latency and Queues

As a system approaches maximum capacity, requests arriving while the queue is already deep must wait longer. A spike in p99 can appear before overall throughput drops. This is an important signal to adjust concurrency, batch size, or capacity before users see widespread timeouts.

## 13. Benchmarking Storage to Match Database Workloads

### 13.1. Define the Workload Before Measuring

Before benchmarking, describe the target workload:

- Read/write ratio.
- Random vs. sequential.
- Block size distribution.
- Realistic queue depth/concurrency.
- Number of workers and files.
- Load duration and steady-state requirements.
- Target latency at p95/p99.
- Whether it runs concurrently with checkpoints, backups, replication, or temp I/O.

If a database mainly performs 8 KiB random reads, benchmarking only 1 MiB sequential reads will not expose the bottleneck. If backups read sequentially at hundreds of MiB/s, benchmarking only 4 KiB random I/O is also insufficient.

### 13.2. Benchmark Matrix

A minimal matrix might include:

| Test | Pattern | Block Size | Purpose |
|---|---|---:|---|
| Random read | 100% read, random | 8 KiB or near page size | Evaluate index/data lookups |
| Random write | 100% write, random | 8 KiB or near page size | Evaluate write IOPS and latency |
| Mixed OLTP | 70/30 or actual ratio | 8 KiB | Evaluate read/write mix and queueing |
| Sequential read | 100% read, sequential | 128 KiB–1 MiB | Evaluate scan/backup throughput |
| Sequential write | 100% write, sequential | 128 KiB–1 MiB | Evaluate bulk write/checkpoint |
| Log-like write | Sequential write, periodic flush | Size near actual log record/batch | Evaluate flush latency |

The ratios and block sizes in this table are illustrative starting points. Replace them with distributions measured from your real workload and engine/storage limits.

### 13.3. Warm-Up and Steady State

Benchmarks that are too short may measure only caches, burst credits, or an SSD's SLC cache rather than sustained capability. Warm up, sustain load long enough, observe when throughput and latency stabilize, and only then capture the measurement window. For cloud volumes with burst credits, measure both with credits available and after they drop under service policy.

Record thermal throttling, cache hits, queue depth, latency histograms, and storage throttling. Never compare two results if one ran with a cold cache and the other with a warm cache without stating so explicitly.

### 13.4. Avoid Destructive Benchmarks on Production

Write benchmarks can overwrite data, fill volumes, generate large logs/WAL, and introduce latency to the database. Use only test files or isolated disposable volumes; verify paths before running. Never use raw devices or active database files as write-test targets.

If production measurement is needed, prefer observing the real workload or using approved test tools with bounded I/O, duration, and scope. Avoid running heavy index rebuilds, `fio` random writes, or DiskSpd writes during serving hours without a maintenance window and impact plan.

## 14. Diagnostic Example: High IOPS Yet Queries Remain Slow

Suppose a dashboard reports a volume reaching 90,000 IOPS, yet a query fetching a few records via an index still has high p99 latency. High IOPS is not enough to conclude the volume has spare capacity.

### 14.1. Check the I/O Type

First separate read and write IOPS, block size, throughput, and latency. The 90,000 IOPS might come mostly from 128 KiB read-ahead or small requests from another workload, while the target query waits on 8 KiB random reads on another volume.

### 14.2. Check Cache and Physical Reads

Measure the query's logical reads, buffer cache hits, and physical reads. If logical reads are high while physical reads are low, the issue may be CPU or buffer page access; if physical reads are high, examine storage latency and access paths.

### 14.3. Check Queues and Tail Latency

Inspect per-volume p95/p99 read latency and queue depth, not just total IOPS. If IOPS plateaus, queue rises, and p99 rises, the device or backend may be saturated. If queues are low while database waits are high, check the scheduler, network path, or queues at other layers.

### 14.4. Inspect the Query Plan

Read the execution plan, lookup counts, actual rows, index selectivity, and pages read. A query performing thousands of random lookups can often be improved via a covering index, a different join strategy, or filtering rows earlier before table access. Adding IOPS only absorbs storage cost without eliminating unnecessary reads.

## 15. Diagnostic Example: High Throughput Yet Slow Commits

A bulk load workload achieves 600 MiB/s write throughput, while OLTP transactions see commit p99 climb from 5 ms to 35 ms. The bulk load may be consuming bandwidth or inflating write queues; alternatively, checkpoints and log flushes may share a backend.

Investigation steps:

1. Separate throughput for data files, transaction logs, and temp volumes.
2. Measure write latency specifically for log flushes vs. data writes.
3. Inspect queue depth and p99 latency during the bulk load.
4. Correlate checkpoint write rates, dirty pages, and WAL/redo generation.
5. Check whether the bulk load triggers heavy index maintenance, sorts, or temp spills.
6. Throttle the bulk load or reschedule it, then compare commit p99.
7. Verify whether logs and data truly use separate backend resources.

If commit latency improves when bulk load is reduced, there is evidence of I/O contention. Still, analyze queues and waits to determine whether the bottleneck is bandwidth, IOPS, flush latency, or locks. Never rely solely on average throughput.

## 16. Ways to Reduce I/O Demand Before Upgrading Storage

1. **Improve access paths:** create appropriate indexes, avoid unnecessary scans, and reduce repeated lookups.
2. **Reduce row counts:** filter early, apply partition pruning, and shrink intermediate data before joins/sorts.
3. **Reduce row width:** select only needed columns, consider covering indexes, and avoid fetching unused LOB/JSON columns.
4. **Improve locality:** choose clustering or physical storage order aligned with common queries when supported by the engine.
5. **Control caching:** verify the buffer pool fits the working set and prevent large scans from polluting the cache.
6. **Reduce spills:** improve statistics, cardinality estimates, memory grants, and queries to cut temp I/O.
7. **Smooth checkpoints/backups:** avoid write bursts and contention with online workloads.
8. **Reduce write amplification:** review duplicate indexes, triggers, and unnecessary updates.
9. **Tune concurrency:** avoid issuing too many outstanding I/Os that bloat queues and p99.
10. **Isolate resources properly:** place log, data, and temp on separate backends when contention is proven and the storage architecture supports it.

After reducing I/O work, measure again to determine whether storage is still the bottleneck. Only upgrade provisioned IOPS/throughput or change storage tiers when metrics prove demand exceeds current capacity.

## 17. Workflow for Analyzing an I/O Bottleneck

1. **Define the scope:** query, database, file, volume, host, or entire cluster.
2. **Collect a baseline:** read/write IOPS, throughput, p50/p95/p99 latency, queue depth, and utilization.
3. **Classify sizes/patterns:** block size, random/sequential, read/write mix, and burst/steady state.
4. **Correlate database metrics:** logical/physical reads, writes, log flushes, checkpoints, temp spills, and wait events.
5. **Correlate OS/storage metrics:** volume mapping, per-layer queues, throttling, instance caps, network, and backend metrics.
6. **Find the source of I/O:** query plans, scans, index lookups, backups, ETL, checkpoints, rebuilds, or replication.
7. **Form a specific hypothesis:** IOPS cap, throughput cap, tail latency, queue saturation, cache miss, or backend contention.
8. **Change one variable:** reduce scans, throttle batches, separate workloads, change storage tier, or adjust concurrency.
9. **Re-measure the same workload:** same data, cache state, duration, concurrency, and load window.
10. **Verify SLOs:** latency percentiles, throughput, queues, error rates, and key query performance all meet targets.

## 18. Common Pitfalls

- **Looking only at IOPS:** ignoring block size, throughput, read/write mix, and latency.
- **Looking only at MB/s:** missing small random workloads hitting an IOPS ceiling.
- **Looking only at average latency:** masking p95/p99 and short spikes.
- **Increasing queue depth to boost IOPS:** often only inflates queues and latency once the device is saturated.
- **Comparing benchmarks with different block sizes:** drawing false conclusions about two volumes' capabilities.
- **Using sequential benchmarks to represent OLTP:** failing to reflect random lookups and log flushes.
- **Confusing logical reads with physical I/O:** cache hits can mean the database never hits storage.
- **Reading `%util` as absolute capacity percentage:** the calculation does not fully reflect multi-queue devices or virtualized storage.
- **Separating logical volumes on a shared backend:** failing to eliminate physical contention.
- **Running overly short benchmarks:** measuring only bursts/cache while missing sustained performance.
- **Running write benchmarks on production volumes:** risking data overwrite or workload disruption.
- **Buying IOPS before reading execution plans:** paying extra while keeping unnecessary reads intact.
- **Failing to separate data/log/temp:** unable to identify which I/O group drives p99 increases.

## 19. Self-Check Exercises

**Exercise 1.** A volume achieves 30,000 IOPS with 4 KiB blocks. Roughly what is the theoretical throughput in MiB/s if every request has the same size?

*Hint:* `30,000 × 4,096 / 1,048,576`, approximately 117.2 MiB/s.

**Exercise 2.** A device delivers 500 MiB/s throughput, yet OLTP queries remain slow. What additional measurements are needed?

*Hint:* Random read IOPS, block size, p95/p99 read/write latency, queue depth, physical reads, cache hits, and wait events; high throughput may come from unrelated sequential I/O.

**Exercise 3.** IOPS does not increase when queue depth rises from 32 to 128, but p99 latency triples. What do you conclude?

*Hint:* The device/backend is likely saturated; extra requests mostly wait. Reduce concurrency or redundant I/O, and check throttling and provisioned limits.

**Exercise 4.** The database reports high logical reads, but storage IOPS is low. Why are these numbers not contradictory?

*Hint:* Many logical reads may be served from the buffer pool; only a fraction becomes physical reads.

**Exercise 5.** Backups cause commit latency to spike. Which relationships should you inspect?

*Hint:* Backup throughput, read queues, shared data/log backend, checkpoints, storage bandwidth, log flush latency, and commit p99 over time.

**Exercise 6.** Why shouldn't the maximum queue depth from a benchmark be used as the default configuration for a database?

*Hint:* A benchmark maximizing one metric can push latency high. Real workloads have different concurrency, read/write mixes, and SLOs; choose a point balancing throughput and percentile latency.

## 20. Key Takeaways for Optimization

IOPS indicates operations per second; throughput indicates bytes per second; latency indicates completion time; queue depth indicates outstanding requests. I/O size and access pattern govern the relationships among these metrics. Small random I/O is typically sensitive to IOPS and latency; large sequential I/O is typically sensitive to throughput; queue depth enables parallelism, but pushing it too high can raise tail latency.

To diagnose a database, measure reads and writes separately, distinguish data/log/temp, correlate logical and physical I/O, and examine latency percentiles and queues across the database, OS, and storage backend. Inspect the workload generating requests before increasing capacity. A change is only validated when it reduces work or improves SLOs under a representative workload without introducing a new bottleneck.
