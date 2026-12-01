# Sequential Reads, Random Reads, and SSD Device Characteristics

In the **Storage and Resources** chapter of the **DATABASE_PERFORMANCE** module, how data is read from a storage device directly affects query duration, throughput, and database stability. Sequential reads typically access contiguous or predictable data regions; random reads access scattered locations. These two access patterns produce different I/O characteristics, though the magnitude of the difference depends on the device, protocol, request size, queue depth, cache, and concurrent load.

SSDs eliminate the mechanical seek latency of spinning disks, making random reads significantly faster than on HDDs. Even so, SSDs do not make every type of I/O cost the same. Sequential reads still generally achieve higher throughput due to larger requests, read-ahead, and lower per-byte overhead; random reads can still generate many small requests, raising IOPS, metadata overhead, and tail latency. To optimize a database, you need to understand the path from a SQL query through the buffer pool, filesystem, block layer, driver, and device, and then measure the exact bottleneck.

## 1. Sequential Reads and Random Reads

### 1.1. Sequential Reads

A sequential read is an access pattern where requests typically fetch contiguous or adjacent data regions. Examples:

- Scanning an entire large table to compute an aggregate.
- Reading blocks of a time-based partition in order.
- Reading a backup file or large data file from start to finish.
- Reading consecutive pages during an index range scan with good locality.

When the OS or storage stack detects that an application is reading sequentially, it can perform read-ahead: reading the next region before the application requests it. A large request also reduces command submission counts and management overhead compared to many small requests.

Sequential reads fit large scans, backups, restores, ETL, and some maintenance tasks. However, sequential scans can still create heavy load if they read too much data or compete for bandwidth with online transactions.

### 1.2. Random Reads

A random read is an access pattern where requests target non-contiguous or hard-to-predict locations. Examples:

- Looking up a row via a B-tree index and reading the page containing that row.
- A nested-loop join performing many lookups into the inner table.
- A query fetching many scattered keys across a large table.
- An application reading small objects across different files or blocks.

On an HDD, the read head must move to another location on the platter, incurring seek time and rotational latency. An SSD has no mechanical head, so there is no mechanical seek. However, random requests still incur command processing, address mapping, queue management, NAND access, and metadata handling overhead. A high volume of small requests can hit IOPS limits or produce high tail latency.

### 1.3. High-Level Comparison

| Characteristic | Sequential Read | Random Read |
|---|---|---|
| Access pattern | Contiguous or predictable regions | Many scattered regions |
| Typical request size | Often larger and coalesced | Usually smaller, many individual requests |
| Read-ahead effectiveness | Generally good | Harder to predict |
| Throughput | Typically high when transferring large volumes | Can be limited by IOPS and request overhead |
| Per-request latency | Can be low with large requests and right queue depth | Depends on IOPS, queue, locality, and device |
| Database examples | Table scan, backup, sequential range | Point lookup, index lookup, random page fetch |

These are general trends, not absolute rules. Enterprise SSDs, NVMe, controllers, filesystems, RAID, cloud volumes, and block sizes can change results substantially. Benchmark using the I/O sizes and read/write ratios of your real workload.

## 2. Metrics to Understand When Evaluating Storage

### 2.1. Latency

Latency is the time to complete an I/O request. For databases, latency matters at both the average and high percentiles:

- **Average latency:** useful for tracking overall trends, but can mask a subset of very slow requests.
- **p50:** median latency; half of the requests complete in this time or less.
- **p95/p99:** reflects slow requests in the tail of the distribution, often directly affecting multi-I/O queries or SLA compliance.
- **Maximum latency:** useful for spotting spikes, though sensitive to outliers and measurement duration.

If a query must read hundreds of pages, even a few slow I/Os can stretch completion time. Therefore, storage p95/p99 can matter more than average latency when investigating timeouts or unstable latency.

### 2.2. IOPS

IOPS (*Input/Output Operations Per Second*) is the number of read/write operations completed per second. IOPS depends on:

- Request size, such as 4 KiB, 8 KiB, or 64 KiB.
- Read/write ratio.
- Random vs. sequential.
- Queue depth and worker count.
- Read/write caches, controller, and firmware.
- Device parallelism and storage-tier limits.

Two IOPS figures cannot be compared if workloads differ in block size, queue depth, and read/write mix. A device achieving high IOPS on 4 KiB random reads may behave differently under random writes or 64 KiB requests.

### 2.3. Throughput

Throughput is the amount of data transferred per unit of time, typically measured in MB/s or GB/s. It can be estimated as:

\[
Throughput \approx IOPS \times BlockSize
\]

For example, 50,000 IOPS with 8 KiB blocks corresponds to roughly 390 MiB/s by ideal multiplication. Actual results may be lower due to protocol overhead, queueing, filesystem overhead, device limits, and MB/MiB unit conversions.

Sequential reads often leverage larger requests and thus achieve high throughput without requiring very high IOPS. Small-request random reads can achieve high IOPS while delivering less throughput than a sequential stream.

### 2.4. Queue Depth and Wait Time

Queue depth is the number of I/O requests waiting or actively being processed at a given layer. Increasing queue depth can help devices exploit parallelism better, especially on NVMe. However, an overly deep queue makes requests wait longer, raises p95/p99, and causes contention with other workloads.

Little's Law helps visualize the relationship between in-flight requests, throughput, and latency:

\[
Q \approx IOPS \times Latency_{seconds}
\]

For example, if a workload completes 20,000 IOPS at an average latency of 1 ms, the average number of in-flight requests is roughly 20. This is only an estimate for a steady system at the same measurement boundary; do not use it mechanically to derive optimal queue depth.

### 2.5. I/O Size

Databases typically read and write in engine-defined pages, whereas filesystems and devices may process requests in different units. For example, an 8 KiB database page might be coalesced with adjacent pages into a larger request or split into multiple operations at lower layers.

Distinguish between:

- **Database page/block:** the engine's logical data management unit.
- **Filesystem block:** the filesystem's allocation or access unit.
- **Device logical/physical sector:** the addressing or physical write unit exposed by the device.
- **I/O request size:** the actual request size sent down the storage stack.

Do not assume one database page always corresponds to a single physical operation. Caching, read-ahead, coalescing, splitting, and controllers can reshape I/O.

## 3. SSD Characteristics

SSDs store data on NAND flash memory and use a controller to map logical addresses to physical locations. Unlike HDDs, SSDs have no spinning platters or mechanical read heads. This drastically reduces random access latency, but flash architecture introduces its own constraints.

### 3.1. Pages, Blocks, and NAND Program/Erase Cycles

NAND flash typically reads and programs data in pages, while erasing in larger erase blocks containing many pages. Once a page has been programmed, the device cannot arbitrarily overwrite it in place the way an application might imagine. The controller must manage a new location, mark old data as invalid, and potentially relocate remaining valid pages to another block before erasing the old block.

This leads to important differences:

- Reading NAND does not normally require erasing a block beforehand.
- Writing new data requires programming free pages according to flash rules.
- Erasing happens at the block level, which is larger than a page.
- Small updates can trigger internal work larger than the amount of data the application wrote.

Exact page/block sizes and controller behavior depend on NAND type, firmware, and device design.

### 3.2. Flash Translation Layer (FTL)

The FTL maps logical addresses used by the OS/database to physical locations in NAND. When an application writes to a logical address, the controller can write the data to a different flash location, update the mapping, and mark the old page invalid.

The FTL hides erase-before-write behavior and spreads writes across blocks. Because mappings change over time, a contiguous logical write sequence does not necessarily stay at fixed physical locations. The controller and firmware determine how blocks are grouped, allocated, and reclaimed.

### 3.3. Garbage Collection

When an erase block contains both valid and invalid pages, the controller may need to read and copy the valid pages elsewhere, then erase the block for reuse. This process is called garbage collection (GC).

GC can increase internal I/O and compete with host requests. When the device has little free space, faces heavy random write load, or has just undergone a large write workload, GC can contribute to higher write latency and tail latency.

Some SSDs reserve spare area and use background GC to reduce impact. However, short benchmarks on a fresh or freshly erased drive may not reflect performance after sustained writes. Run tests long enough for the device state to resemble production operation.

### 3.4. Wear Leveling and Endurance

Each NAND cell has a finite number of program/erase cycles. Wear leveling distributes write activity across many blocks to avoid overusing any single region. Devices commonly use over-provisioning, ECC, and error-management mechanisms to maintain endurance and data integrity.

Endurance ratings are typically expressed as TBW (*Terabytes Written*) or DWPD (*Drive Writes Per Day*). DWPD describes how many times the device's full capacity can be written per day over its stated warranty period. These metrics guide device selection; real-world wear also depends on write amplification, temperature, firmware, and operating conditions.

Databases can generate far more writes than business data volume alone due to WAL/redo, checkpoints, indexes, temp files, vacuum/purge, and updates. When selecting SSDs for a database, estimate total host writes and monitor SMART/NVMe health metrics per vendor guidelines.

## 4. Why SSDs Still Differentiate Sequential and Random Reads

SSDs sharply cut mechanical positioning overhead, yet sequential and random I/O still differ at multiple layers:

1. **Request size:** sequential scans can often submit larger requests, while point lookups tend to generate many small requests.
2. **Read-ahead and coalescing:** the OS/database can merge or predict sequential requests; random requests are harder to coalesce.
3. **Queue depth:** multiple independent requests exploit parallelism, though deep queues also increase wait time.
4. **Controller and FTL:** logical mapping, ECC, metadata, and page allocation still consume work per request.
5. **Locality and cache:** adjacent data utilizes page cache and buffer pools better; random access can cause scattered cache misses.
6. **Software:** filesystems, drivers, protocols, and database engines incur per-request overhead.

Therefore, SSDs do not render indexes useless. Indexes still cut the number of pages read when queries are highly selective. Conversely, if a query needs most of a table, a sequential scan can beat many random lookups. Compare page counts, request sizes, IOPS, throughput, and CPU on real workloads.

## 5. NVMe and SSD Access Protocols

SATA SSDs and NVMe SSDs both use NAND flash, yet their protocols and parallelism differ.

| Characteristic | SATA/AHCI SSD | NVMe SSD |
|---|---|---|
| Common interface | SATA | PCI Express |
| Queue model | Fewer queues and shallower depth | Multiple submission/completion queues with high parallelism |
| Protocol overhead | AHCI/SATA | NVMe designed for non-volatile memory over PCIe |
| Potential throughput | Capped by SATA bandwidth | Can be higher via multiple PCIe lanes and generation |
| Workload profile | Fine for many general workloads | Useful for parallel I/O, high queue depth, and high throughput |

Do not judge by the NVMe label alone to conclude a device will speed up a database. Inspect the controller, NAND type, firmware, endurance, power-loss protection, low-queue-depth latency, sustained write performance, and platform limits. A consumer NVMe drive can have markedly different sustained write behavior than an enterprise SSD with power-loss protection and high endurance.

### 5.1. NVMe Parallel Queues

NVMe supports multiple queues so multiple CPU cores can submit requests concurrently. This reduces certain contention points along the I/O path and lets the device exploit internal parallelism. Still, the application must issue enough independent I/O to use that capability.

A query that depends sequentially on the result of the previous request may not build sufficient queue depth. Conversely, multiple scanning workers or many concurrent random queries can build deep queues, raising throughput while also raising p99. Find a balance based on SLOs and workload.

### 5.2. Latency at Low Queue Depth

OLTP databases often care about the latency of a few small requests and log flushes, especially when transaction commits wait for durability. A device with high sequential throughput at high queue depth does not necessarily deliver low latency at queue depth 1 or 2.

When choosing storage for OLTP, inspect random read/write latency at low queue depth, p99, flush/FUA behavior, power-loss protection, and stability after sustained writes. For a data warehouse, scan throughput and handling many large requests may matter more.

## 6. SSD Characteristics That Affect Databases

### 6.1. Read Latency and Random Reads

A B-tree lookup may require reading several index-level pages and a data page. On a cache miss, each read must traverse the storage stack. SSDs cut latency compared to HDDs, yet bursts of small lookups still consume IOPS and build queues.

Optimize by reducing unnecessary data accesses:

- Choose indexes with the right column order and selectivity.
- Use covering indexes when benefits outweigh maintenance costs.
- Avoid excessive repeated nested-loop lookups when another join strategy fits better.
- Reduce the number of columns and rows read.
- Keep the active working set in the buffer pool when memory allows.

### 6.2. Sequential Scans and Read-Ahead

Large table or index scans can produce sequential read streams. The database engine may read ahead or use parallel workers to boost throughput. SSDs accelerate scans, yet full-table scans still consume bandwidth and can evict useful pages from caches.

Evaluate scans by total pages read, MB/s, filter CPU, worker count, and impact on other queries. A scan with low elapsed time that saturates storage bandwidth over an extended window can still slow down OLTP.

### 6.3. Random Writes and Write Amplification

Random writes at the database layer can update many distinct pages: heap/data pages, index pages, visibility metadata, undo, or WAL/redo. At the SSD layer, the FTL and GC may have to move data around to erase and reuse blocks.

Write amplification (*WAF*) is the ratio between the amount of data the device physically writes to NAND and the amount of data the host sends. For example, if the host sends 100 GB and the device writes 180 GB to NAND, WAF is roughly 1.8 over that measurement scope. WAF depends on workload, device state, over-provisioning, and firmware; do not assume one fixed number for all SSDs.

To reduce unnecessary writes:

- Avoid updating the same row multiple times when changes can be combined.
- Drop unused indexes that still impose maintenance overhead on writes.
- Choose reasonable batch sizes to cut overhead without creating oversized transactions.
- Avoid rewriting unchanged values when semantics permit.
- Separate temp/scratch workloads from devices handling critical commit loads when architecture allows.
- Monitor WAL/redo, log flushes, checkpoints, and actual write volume.

### 6.4. TRIM and Discard

When a database or filesystem deletes data, the SSD does not automatically know immediately that those logical blocks are no longer needed. TRIM/discard allows upper layers to notify the controller which logical blocks have been freed so it can manage space more efficiently.

TRIM does not erase data in a way applications can verify directly, nor is it an instant reclamation operation for every block. Support depends on the filesystem, driver, RAID/controller, hypervisor, and storage backend. Verify discard configuration per platform; do not enable it blindly on stacks that do not support it properly.

### 6.5. Power-Loss Protection and Durability

Databases rely on transaction logs and flush operations to guarantee committed data can recover after crashes. Enterprise SSDs often include capacitors or power-loss protection mechanisms to safeguard data sitting in device write caches during sudden power loss. Consumer SSDs may have different caching and protection policies.

Never disable `fsync`, write barriers, flushes, or durability settings merely to boost benchmark scores if the database requires durable commits. Devices and RAID/hypervisor layers must faithfully honor flush/FUA semantics issued by the OS. A device reporting write completion before data is safe can undermine durability guarantees.

## 7. Impact of SSDs on Database I/O Paths

Databases typically have several I/O types with distinct access patterns:

| Component | Common I/O Pattern | What to Observe |
|---|---|---|
| Data page lookup | Random read on cache miss | IOPS, latency, cache hits, lookup count |
| Table/index scan | Sequential or range read, possibly parallel | Throughput, read-ahead, page count, bandwidth contention |
| Transaction log/WAL/redo | Sequential write, flush per commit or group commit | Flush latency, fsync latency, log throughput |
| Checkpoint | Writing many dirty pages, possibly scattered | Write throughput, checkpoint duration, write bursts |
| Temp/sort/hash spill | Temp space reads/writes, often large | Temp I/O, spill size, memory grant/`work_mem` |
| Backup/restore | Large-volume sequential reads or writes | MB/s, compression CPU, impact on online workloads |
| Vacuum/purge/rebuild | Reading/writing and updating many pages/indexes | I/O mix, locks, maintenance duration, and bloat |

### 7.1. Separating Log and Data Across Devices

Some systems place transaction logs and data files on separate volumes to reduce contention. Logs are usually sensitive to sequential flush latency; data workloads can include heavy random reads/writes and scans. Separating volumes can help if the two workloads genuinely contend on the same device or queue.

However, if both volumes sit on the same physical SSD, RAID group, SAN pool, or cloud storage backend, splitting paths does not guarantee physical resource isolation. Verify physical/virtual topology and backend metrics. Splitting volumes also adds operational, capacity, and backup configuration overhead; do it when measurements show a benefit.

### 7.2. Log Flush and Group Commit

In OLTP workloads, transaction commits may have to wait until the log is durably flushed. If every transaction triggers a separate flush, log device latency directly governs commit latency. Group commit lets multiple transactions share a single flush where the engine supports it.

To optimize, inspect:

- Log flush latency and p95/p99.
- Flushes per committed transaction.
- Log record size and write throughput.
- Group commit, commit batching, and concurrency.
- Whether the device has power-loss protection and honors flush semantics properly.

Do not batch transactions arbitrarily if doing so alters commit timing or atomicity requirements of the application. Measure commit latency alongside throughput and durability behavior.

### 7.3. Checkpoints and Write Bursts

Checkpoints flush dirty pages to storage to bound crash recovery work. If too many dirty pages are written within a short window, storage can experience write bursts and other workloads' latency rises. An SSD with high peak write throughput but lower sustained write speed can show sharp differences once internal write caches fill up.

Observe checkpoint duration, dirty pages, write throughput, log generation, flush latency, and query p99 at the same timestamps. Checkpoint configuration must balance recovery time, write smoothing, and storage capacity.

## 8. Caches, Buffer Pools, and Limits of Device Measurements

A database query may not trigger physical I/O for every read. Data may already reside in the database buffer pool or the OS page cache. Thus, query time cannot be inferred directly from raw SSD speed.

### 8.1. Buffer Pool

Databases keep frequently accessed pages in memory. On a buffer pool hit, a query reads the page without sending a request to the device. A random-read workload can run quickly if the working set fits in RAM; once the working set exceeds memory, cache misses climb and random I/O appears.

Track buffer cache hits, physical reads, page read latency, and working set size. A high cache hit ratio does not always mean a healthy system if queries read excessive data or if hit metrics are aggregated over an unrepresentative workload.

### 8.2. OS Page Cache

Some engines use direct I/O or manage their own cache; others rely on the filesystem/page cache. A request counted as a physical read by the database engine may not correspond to a read from NAND because the data could be served from the OS page cache or controller cache.

To pinpoint bottlenecks, compare metrics across the database, OS, and storage layers. Do not sum counters across layers directly, as they may count the same request at different stages.

### 8.3. Cold Cache vs. Warm Cache

A warm-cache benchmark measures a workload once data is already loaded into cache; a cold-cache benchmark measures when most of the working set is not yet cached. The two scenarios answer different questions.

Never flush production caches to run a cold-cache test without a controlled plan. Use a test environment or a dataset larger than memory instead. Document cache state, warm-up duration, and reset procedures so results remain comparable.

## 9. Local Storage, SAN, and Cloud Block Storage

SSDs can be attached directly via SATA/NVMe, behind a RAID controller, via SAN, through a hypervisor, or via cloud block storage services. The more layers in the path, the more important it is to measure at the right spot.

### 9.1. Local SSD

Local NVMe SSDs can deliver low latency and high throughput, but check whether the device is shared with other workloads, and verify thermals, firmware, endurance, and power-loss protection. Some devices throttle when hot or after internal write caches fill.

### 9.2. SAN and Networked Storage

A SAN can introduce multiple cache layers, controllers, multipathing, and shared pools. Latency comes not only from backend SSDs, but also from networks, fabrics, controller queues, cache policies, and cross-host contention. When latency rises, correlate host metrics with array and network metrics.

### 9.3. Cloud Block Volumes

Cloud volumes may cap IOPS and throughput based on volume type, size, provisioned settings, or burst/credit mechanics. A workload can run fast initially and then drop when burst credits expire or throughput limits are hit. Some platforms also enforce limits at the instance, volume, or aggregate bandwidth level.

When benchmarking cloud storage, record volume type, size, provisioned IOPS/throughput, instance limits, caching, deployment zone, and run duration. Do not infer speed solely from a backend SSD or NVMe label.

## 10. Measuring I/O at the OS and Device Layers

### 10.1. Linux: iostat

`iostat` from the sysstat package reports device activity metrics:

```bash
iostat -x 1
```

Common fields to inspect include:

- `r/s`, `w/s`: read/write requests per second.
- `rkB/s`, `wkB/s`: read/write throughput.
- `r_await`, `w_await`: average wait time for read/write requests, typically in milliseconds.
- `aqu-sz`: average queue length as defined by the tool.
- `%util`: percentage of time the device was considered busy during the interval.

On NVMe and highly parallel multi-queue devices, `%util` near 100% does not always prove the device has hit its throughput or IOPS ceiling. Read it alongside latency, queues, throughput, and device limits. On newer Linux kernels, field names or units may vary by sysstat version.

### 10.2. Linux: NVMe Information

For NVMe devices with `nvme-cli`, you can inspect the health log:

```bash
sudo nvme smart-log /dev/nvme0
```

Fields may include temperature, available spare, percentage used, data units read/written, media errors, and warnings. Verify the exact namespace/device name on the host. Do not run commands that update firmware or format namespaces when you only need to read metrics.

### 10.3. Windows: Performance Monitor

On Windows, you can monitor physical disk or logical disk counters:

- `Avg. Disk sec/Read` and `Avg. Disk sec/Write`: average I/O service time.
- `Disk Reads/sec` and `Disk Writes/sec`: operations per second.
- `Disk Read Bytes/sec` and `Disk Write Bytes/sec`: throughput.
- `Avg. Disk Queue Length`: average requests in queue.
- `Current Disk Queue Length`: requests waiting/being processed at sample time.

Read counters for the exact volume/device instance and within the same time window as database metrics. A virtual volume may map to a shared storage backend; guest OS counters do not always expose the backend's ultimate limits.

### 10.4. Measuring at the Database Layer

Correlate storage metrics with:

- Per-query logical reads and physical reads.
- Buffer pool hits/misses and page read latency.
- Wait events related to I/O, log flushes, checkpoints, and temp files.
- Pages scanned, lookup counts, and actual rows.
- Query p50/p95/p99 latency and transaction throughput.

If the OS shows the device is idle yet the database reports high I/O waits, the bottleneck may be on another volume, network storage, filesystem, queue mapping, or you may be observing the wrong device. If the device is busy yet database queries are not slow, the I/O may belong to another workload or caching is masking the impact.

## 11. Safe Sequential and Random I/O Benchmarking

Benchmarks should mirror real workloads. Never run tests directly against a block device holding live database data. Tools like `fio` can overwrite data if pointed at the wrong device or an active file.

### 11.1. Preparing the Test

- Use an isolated test host or volume; never run against a production volume serving a database.
- Create a scratch directory with sufficient capacity and permissions.
- Use disposable test files; never use real data file names.
- Specify block size, read/write mix, queue depth, job count, and duration.
- Run long enough to observe sustained performance rather than just burst caches.
- Measure before and after, recording firmware, volume type, filesystem, and cache state.

### 11.2. Sequential Read fio Example

The example below assumes a disposable test file containing non-critical data:

```bash
fio --name=seqread \
    --filename=/mnt/bench/disposable-test.dat \
    --size=4G \
    --rw=read \
    --bs=128k \
    --iodepth=16 \
    --numjobs=1 \
    --direct=1 \
    --runtime=60 \
    --time_based \
    --group_reporting
```

This test measures sequential reads with 128 KiB blocks and queue depth 16 for 60 seconds per the `fio` configuration. `direct=1` requests direct I/O where supported by the platform; it does not guarantee bypassing every device or storage-backend cache layer.

### 11.3. Random Read fio Example

```bash
fio --name=randread \
    --filename=/mnt/bench/disposable-test.dat \
    --size=4G \
    --rw=randread \
    --bs=4k \
    --iodepth=32 \
    --numjobs=4 \
    --direct=1 \
    --runtime=60 \
    --time_based \
    --group_reporting
```

This test generates 4 KiB random reads with more jobs and higher queue depth. Results differ from the sequential read test because block size, queue depth, and job count all changed. For fair comparisons, vary one parameter at a time or build a controlled test matrix.

### 11.4. Avoid Destructive Benchmarks on Active Devices

Never set `--filename` to `/dev/nvme0n1`, a database data volume, or any file in use by an application. Write modes such as `write`, `randwrite`, or `rw` can overwrite data. When write benchmarks are required, use only a fresh scratch file on a test volume and double-check the path and permissions beforehand. Never run format, sanitize, secure erase, or firmware update commands as part of routine measurement.

## 12. Interpreting Benchmark Results

A benchmark report should include:

| Information | Why It Matters |
|---|---|
| Workload read/write mix | Random reads differ from random writes and mixed workloads |
| Block size | 4 KiB and 128 KiB produce different IOPS/throughput |
| Queue depth and job count | Reflects parallelism and load submitted to the device |
| Runtime and device state | Exposes burst caches, thermal throttling, and sustained behavior |
| IOPS and MB/s | Evaluates request rate and data volume |
| p50/p95/p99 latency | Evaluates user experience and tail latency |
| CPU utilization | Identifies whether drivers, protocols, or the generator are bottlenecks |
| Cache/direct I/O | Clarifies where data is actually served from |
| Device/backend limits | Cross-checks against specs and cloud/array/instance caps |

### 12.1. Compare Under Equal Conditions

Do not compare 128 KiB sequential at queue depth 16 with 4 KiB random at queue depth 1 and attribute the difference solely to sequential vs. random access. Keep block size, concurrency, and cache state identical when isolating a factor; then add workloads representative of the database.

### 12.2. Look at Tail Latency

A device with high average throughput but occasional very slow requests can push p99 up for multi-page queries. GC, checkpoints, cache flushes, thermal throttling, firmware, and backend contention can all trigger spikes. Benchmarks must run long enough and report latency distributions rather than just a single average.

### 12.3. Avoid Concluding from a Single Run

Repeat runs under identical conditions, record variance, and exclude runs disturbed by unrepresentative background tasks. If results vary widely across runs, investigate caches, temperature, background GC, cloud burst credits, and competing workloads before choosing a device.

## 13. Applying Insights to Database Tuning

### 13.1. Slow Point Lookup Queries

If a query looks up a row via an index yet physical read latency is high:

1. Check buffer pool hits and the number of pages that actually need to be read.
2. Verify whether the index matches the predicate and column ordering.
3. Check for repeated random lookups in nested loops or excessive key lookups.
4. Check whether the working set exceeds RAM or cache.
5. Correlate random read IOPS and p95/p99 storage latency.
6. Evaluate covering indexes, join strategies, or reducing rows accessed.

Do not add indexes immediately if the real bottleneck is CPU, locks, or network. A faster SSD reduces I/O time but will not fix a plan reading millions of pages unnecessarily.

### 13.2. Slow Table Scans

If large scans are storage-bound:

- Inspect page counts, read-ahead, request sizes, and throughput.
- Check whether partition pruning or early filtering can shrink the scan range.
- Check whether the query reads extra columns or triggers sort/hash spills.
- Evaluate parallel scans and their impact on OLTP workloads.
- Consider columnstore or summary tables if analytical queries repeat frequently.

High sequential throughput does not mean full scans are always appropriate. Reducing data read is usually more beneficial than simply upgrading device speed.

### 13.3. Slow Commits

If transaction commits are slow and the database waits on log flushes:

- Measure write latency of the log volume, especially p95/p99.
- Check log flush frequency, group commit, and log record size.
- Verify storage has power-loss protection and honors flush semantics.
- Check whether the volume shares a backend with scans, checkpoints, or other workloads.
- Measure replication and log shipping if they sit on the commit acknowledgment path.

Never turn off durability to reduce latency. Optimize batching/transactions and design appropriate log storage while preserving crash recovery guarantees.

### 13.4. Checkpoints or Batch Writes Causing Spikes

If latency spikes periodically with checkpoints or ETL:

- Correlate spike timestamps with write throughput and queues.
- Check SSD sustained write speed after write caches fill.
- Inspect checkpoint pacing, batch sizes, and ETL schedules.
- Reduce contention by adjusting schedules or separating storage when topology is genuinely independent.
- Monitor logs, dirty pages, I/O waits, and query p99 at the same time.

## 14. Storage Bottleneck Investigation Workflow

1. **Identify the symptom:** slow queries, slow commits, timeouts, throughput drops, or rising tail latency.
2. **Read execution plans:** identify queries causing random lookups, large scans, sort/hash spills, or heavy page writes.
3. **Measure at the database:** logical/physical reads, buffer hits, wait events, log flushes, checkpoints, and temp I/O.
4. **Measure at the OS:** IOPS, MB/s, request sizes, read/write await, queues, and device utilization.
5. **Measure at the backend:** NVMe health, SAN/controller queues, or cloud volume limits/credits.
6. **Classify the I/O pattern:** sequential/random, read/write, block size, and concurrency.
7. **Inspect caches:** buffer pool, OS page cache, controller cache, and warm/cold state.
8. **Check sustained behavior:** GC, thermal throttling, write caches, wear, and background tasks.
9. **Form a hypothesis:** reduce pages, reduce random lookups, raise scan throughput, improve log latency, or cut contention.
10. **Make one controlled change:** hold the workload steady and measure before/after.
11. **Verify overall workload:** p95/p99, throughput, durability, replication, and operational cost.

## 15. Common Pitfalls

- **Assuming SSDs make random I/O free:** small requests still consume IOPS and can create queueing/tail latency.
- **Looking only at MB/s:** OLTP may be bounded by latency and IOPS rather than sequential throughput.
- **Looking only at IOPS:** omitting block size, queue depth, and read/write mix prevents fair comparison.
- **Assuming higher queue depth is always better:** overly deep queues raise latency and hurt other requests.
- **Treating burst benchmarks as sustained capacity:** write caches, GC, and thermal throttling alter long-term results.
- **Equating database pages with physical I/O:** caches, coalescing, and filesystems reshape lower-layer requests.
- **Treating `%util` near 100% as sole proof of device saturation:** especially insufficient for NVMe and parallel storage.
- **Splitting log/data across two volumes on a shared backend:** separate paths do not guarantee independent physical resources.
- **Disabling fsync/flush for benchmarks:** results no longer reflect production durability.
- **Running write `fio` against real devices:** risks destroying data and disrupting the database.
- **Upgrading SSDs before checking query plans:** faster devices cannot compensate for queries reading millions of unnecessary pages.
- **Ignoring write endurance:** database workloads can drive far higher NAND writes than host writes due to write amplification.

## 16. Checklist for Evaluating SSDs and I/O Paths

- [ ] Identified whether the workload is predominantly sequential, random, or mixed.
- [ ] Recorded block size, read/write mix, IOPS, throughput, and queue depth.
- [ ] Measured p50/p95/p99 latency under representative load conditions.
- [ ] Distinguished database pages, filesystem blocks, device sectors, and request sizes.
- [ ] Inspected buffer pool, OS cache, and warm/cold cache state.
- [ ] Evaluated sustained writes, garbage collection, and thermal throttling.
- [ ] Checked TBW/DWPD endurance, health logs, and write amplification.
- [ ] Verified power-loss protection and flush semantics for workloads requiring durability.
- [ ] Checked queue/IOPS/throughput limits across host, controller, and cloud backend.
- [ ] Mapped logs, data, temp, checkpoints, and backups to actual storage volumes.
- [ ] Benchmarked on scratch files/volumes without writing directly to production devices.
- [ ] Measured the impact of changes on query latency, commit latency, throughput, and other workloads.
- [ ] Preserved durability, backup, and replication requirements throughout testing.

Sequential reads and random reads produce distinct I/O patterns even on SSDs. SSDs cut random-access costs compared to HDDs, yet IOPS, request size, queue depth, FTL, garbage collection, write amplification, and tail latency still govern database behavior. By measuring simultaneously across SQL, database, OS, and storage backend layers, operations teams can pinpoint true bottlenecks and choose effective optimizations instead of relying solely on advertised device specs.
