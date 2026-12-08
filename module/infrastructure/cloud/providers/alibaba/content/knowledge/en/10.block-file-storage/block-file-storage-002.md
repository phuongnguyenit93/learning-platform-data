# Cloud Disks and Performance Selection Criteria

## 1. Why Is Choosing a Cloud Disk Not Just Choosing the Number of GiB?

An ECS server may have sufficient CPU and RAM while the application remains slow: database queries experience rising latency, log processing stalls, backups drag on, or requests wait on disk reads and writes. Adding capacity does not solve every case, because storage performance also depends on **IOPS, throughput, latency, I/O operation size, concurrency, disk category, and ECS limits**.

**Alibaba Cloud Elastic Block Storage (EBS)** provides **cloud disks** as block storage for ECS. The machine sees a block device, which can then be partitioned, formatted with a file system, mounted, and read/written by applications. Disk categories are designed for needs ranging from cost-effective system disks to high-I/O databases and data analytics workloads. Choosing the wrong category can lead to high latency or paying for performance that the workload never uses.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners explore building and operating Alibaba Cloud applications from accounts, RAM, VPC, ECS, OSS, and databases to containers, serverless, event integration, monitoring, and cost optimization. This lesson in the **Block and File Storage** chapter focuses on **Cloud disks and performance selection criteria**, with practical examples for ECS running Java/Spring Boot, databases, and file-processing tasks.

After this lesson, learners can:

- Distinguish **block storage**, **file storage**, **object storage**, and local disks; decide when to use a cloud disk.
- Explain IOPS, throughput, latency, p95/p99, I/O size, read/write ratio, queue depth, and burst performance.
- Identify **ESSD PL0/PL1/PL2/PL3**, **ESSD AutoPL**, **ESSD Entry**, and legacy options.
- Estimate ESSD performance based on capacity while also checking ECS I/O limits.
- Recommend a disk suited to a real workload, observe metrics, and benchmark with `fio` on a **test disk** without corrupting data.
- Prepare attachment/mounting, capacity expansion, snapshots, backups, availability, encryption, and budgeting.

## 2. A Cloud Disk Is Block Storage, Not OSS or NAS

| Storage Type | What Does the Application See? | Common Access Method | Use Cases |
|---|---|---|---|
**Cloud disk (EBS)** | Block device attached to ECS, e.g. `/dev/vdb` or an NVMe device | Block I/O through OS; file system managed by OS | OS disk, self-managed database on ECS, working directory, journals |
**File Storage NAS** | Network file system, shared mount path | File protocols supported by the product | Multiple machines needing to read/write a shared directory tree, shared-file apps |
**Object Storage Service (OSS)** | Objects in buckets and keys | HTTP/SDK APIs, object upload/download | Images/videos, documents, backup artifacts, static data, data lakes |
**Local disk / instance store** | Disk storage tied to the corresponding ECS hardware | Local I/O, performance depends on instance | Scratch, cache, regenerable data; must plan for instance loss |

**Cloud disks do not by default allow multiple ECS instances to mount the same filesystem for concurrent writes.** Most disks attach to one ECS instance at a time; some ESSDs support **multi-attach**, but require specific instance/zone conditions and a cluster file system or application write coordination. Using standard ext4/XFS in concurrent read-write mode across multiple machines can corrupt metadata and data.

**A cloud disk is also not object storage.** An ECS instance can mount XFS on an ESSD and open files like `/var/lib/mysql`; an application uploading images to OSS via SDK does not need to format or mount a cloud disk for those images. If multiple pods or ECS instances need the same directory tree, evaluate NAS or application architecture instead of trying to force it onto a single data disk.

## 3. Where Does the Cloud Disk Sit in the ECS I/O Path?

```mermaid
flowchart TB
    USER["Client / job / request"]
    APP["Application: Spring Boot, DB, worker"]
    OS["OS: page cache, filesystem, block I/O scheduler"]
    EC["ECS instance storage I/O limit"]
    DISK["Alibaba Cloud ESSD / AutoPL"]
    SNAP["Snapshot / backup policy"]
    USER --> APP --> OS --> EC --> DISK
    DISK -. "Scheduled point-in-time copies" .-> SNAP
```

A request may be served from **RAM/page cache** without touching the cloud disk. When disk reads/writes are required, the Linux file system, I/O scheduler, queues, and drivers issue commands down to the device. Commands reaching EBS must obey both the **disk limit** and the **instance type's storage I/O limit**. A disk advertising a high maximum does not guarantee a small ECS instance can achieve it.

Bottlenecks can occur at:

1. Application: locks, SQL queries, transactions, synchronous `fsync` writes.
2. Filesystem/OS: journaling, cache misses, I/O scheduler, too many small operations.
3. ECS host: IOPS/throughput limits of the instance family or number of attached disks.
4. Cloud disk: IOPS/throughput/latency limits of the disk category and capacity.
5. Workload: low queue depth, random access, bursts, or multiple tasks sharing the disk.

Therefore, before upgrading PL, find out whether **the disk is truly bottlenecked or simply waiting on the application/database**.

## 4. Performance Metrics That Must Be Viewed Together

| Metric | Unit | Meaning | Common Misconception |
|---|---|---|---|
**IOPS** | Operations/second | Number of read/write commands completed per second | Does not tell how many bytes each command carries or how many requests are slow |
**Throughput** | MiB/s or MB/s | Total data transferred per second | High throughput does not necessarily imply high IOPS |
**Latency** | ms or μs / I/O | Time to complete one operation | A good average can still hide a terrible p99 |
**I/O block size** | 4 KiB, 16 KiB, 128 KiB, 1 MiB… | Size of each I/O command | Max IOPS at 4 KiB does not predict large sequential throughput |
**Read/write ratio** | %, e.g. 70/30 | Ratio of read to write commands | Two workloads with the same IOPS exert different pressure |
**Random/sequential** | Access pattern | Scattered across blocks or contiguous on disk | Sequential benchmarks do not represent OLTP |
**Queue depth / concurrency** | Number of queued commands | Number of I/Os that can be pipelined concurrently | Pushing queue depth too high can inflate tail latency |
**p95/p99 latency** | ms | 95%/99% of I/Os fall below this threshold | A small number of slow I/Os can stall end-to-end requests |
**Utilization/await** | %, ms | OS signals for device activity and I/O wait | Must be interpreted with driver, kernel, and parallel queues in mind |

### 4.1. Relationship between IOPS, block size, and throughput

In an ideal scenario with a steady block size:

```text
Throughput (MiB/s) ≈ IOPS × I/O_size (KiB) / 1024

Example with 4 KiB:
  10,000 IOPS × 4 KiB / 1024 ≈ 39.1 MiB/s

Example with 128 KiB:
  10,000 IOPS × 128 KiB / 1024 ≈ 1,250 MiB/s
  However, actual results are still bounded by the disk/ECS throughput cap.
```

If an ESSD has an IOPS cap of 10,000 and a throughput cap of 180 MB/s, calculating 1,250 MiB/s **does not mean** you will reach 1,250 MiB/s. The throughput cap blocks it first. Conversely, random 4 KiB accesses may hit the IOPS limit while MB/s remains low.

**Distinguish MB and MiB:** 1 MiB = 1,048,576 bytes; 1 decimal MB = 1,000,000 bytes. Product tables may list MB/s or GB/s; convert units accurately when comparing with `fio`/`iostat`.

### 4.2. Queue depth and latency

An estimate in a steady-state system based on Little's Law:

```text
Average in-flight I/Os ≈ IOPS × average latency (seconds)

Example:
  20,000 IOPS × 0.001 seconds ≈ 20 concurrent I/Os
```

This is a **mental model**, not a one-way formula that configuring concurrency yields IOPS. If a workload only allows one outstanding I/O, it may not reach the disk's max IOPS. Increasing `iodepth` or `numjobs` helps utilize full capacity in benchmarks, but can also push p99 upward. For databases requiring synchronous reads/writes, **p95/p99** is often just as critical as average throughput.

## 5. Available Cloud Disk Categories

ECS documentation from August–September 2026 distinguishes the newer ESSD family and several legacy series. The levels below are **product maximum limits**, not guarantees for every disk of any capacity:

| Category | Reference Capacity per Disk | Max IOPS/disk | Max Throughput/disk | Selection Guidance |
|---|---|---|---|---|
**ESSD Entry** | 10–32,768 GiB | 6,000 | 150 MB/s | Supported general-purpose/cost-effective ECS; light workloads |
**ESSD PL0** | 1–65,536 GiB | 10,000 | 180 MB/s | System disks and light/moderate applications |
**ESSD PL1** | 20–65,536 GiB | 50,000 | 350 MB/s | SMB databases/applications, steady workloads |
**ESSD PL2** | 461–65,536 GiB | 100,000 | 750 MB/s | Higher-load databases/log processing |
**ESSD PL3** | 1,261–65,536 GiB | 1,000,000 | 4,000 MB/s | Very high I/O workloads with capable ECS instances |
**ESSD AutoPL** | 1–65,536 GiB | Up to 1,000,000 with eligible burst | Up to ~4 GB/s with burst | Need to decouple capacity and performance, variable loads |
**ESSD zone-redundant (Regional ESSD)** | 10–65,536 GiB per support | 50,000 | 350 MB/s | Protect data against single-zone failure in supported regions |
**Standard SSD, Ultra, Basic** | Per legacy product limits | Depends on type | Depends on type | Previous-generation series; consider upgrading/migrating per procedure |

**Note the differences:** ESSD Entry is not supported on all instance families; it is typically meant for economy or eligible instance families. Regional/zone-redundant ESSD differs from single-zone ESSD in supported regions, zones, disk categories, and attachment conditions. Always re-verify limits at purchase time because capabilities vary by region, instance, and date.

### 5.1. ESSD PL0–PL3: capacity and performance are coupled

For traditional ESSDs, IOPS and throughput scale with capacity `C` (GiB), capped by PL:

| Level | Max IOPS by `C` | Max Throughput by `C` (MB/s) |
|---|---|---|
PL0 | `min(1800 + 12 × C, 10000)` | `min(100 + 0.25 × C, 180)` |
PL1 | `min(1800 + 50 × C, 50000)` | `min(120 + 0.5 × C, 350)` |
PL2 | `min(1800 + 50 × C, 100000)` | `min(120 + 0.5 × C, 750)` |
PL3 | `min(1800 + 50 × C, 1000000)` | `min(120 + 0.5 × C, 4000)` |

These formulas represent the **disk performance ceiling**, before factoring in ECS limits, target latency, QD, or read/write characteristics. PL2/PL3 also have **corresponding minimum capacities**, so you cannot simply pick a "40 GiB PL3" expecting 1 million IOPS.

Example **200 GiB PL0**:

```text
IOPS cap       = min(1,800 + 12 × 200, 10,000)
               = 4,200 IOPS
Throughput cap = min(100 + 0.25 × 200, 180)
               = 150 MB/s
```

Example **500 GiB PL1**:

```text
IOPS cap       = min(1,800 + 50 × 500, 50,000)
               = 26,800 IOPS
Throughput cap = min(120 + 0.5 × 500, 350)
               = 350 MB/s
```

Numbers must be read alongside requirements: if Spring Boot reads 700 IOPS with low p99, paying to upgrade PL1 → PL2 may not improve user experience. If a database needs 20,000 random write IOPS, a 200 GiB PL0 is clearly insufficient at the disk ceiling and another option is required.

### 5.2. ESSD AutoPL: decoupling performance from capacity

ESSD AutoPL has three components:

1. **Baseline performance:** included in the purchased capacity, scaling per GiB up to a limit.
2. **Provisioned performance:** purchase extra IOPS without increasing capacity, subject to disk type limits.
3. **Performance burst:** temporary performance increase during load spikes, which may incur usage-based fees.

According to August 2026 documentation, AutoPL baseline provides:

```text
Baseline IOPS
  = max(min(1,800 + 50 × C, 50,000), 3,000)

Baseline throughput (MB/s)
  = max(min(120 + 0.5 × C, 350), 125)

With C = 200 GiB:
  baseline IOPS       = 11,800
  baseline throughput = 220 MB/s
```

**Provisioned IOPS** increases steady responsiveness when capacity is relatively small, while **burst** handles short spikes—but consumption and billing must be monitored. Documentation notes each 1 provisioned IOPS provides throughput equivalent to 16 KiB; do not infer that every 128 KiB workload can sustain max IOPS. Limits on provisioning/bursting, IOPS/GiB density, and duration/volume fees must be checked on the actual instance/disk.

The key advantage of AutoPL is **not having to over-provision capacity wastefully just to get higher IOPS**. The trade-off is potential extra line items for provisioned performance and burst, so set budgets and monitor peaks.

## 6. ECS Limits Can Be Lower Than the Disk Ceiling

A cloud disk achieves its advertised cap only when:

- The ECS instance family has enough **storage IOPS/bandwidth**, compatible protocols, and quotas.
- The workload generates sufficient concurrent I/O with appropriate I/O sizes and no app/OS bottlenecks.
- Disk category, capacity, provisioned level/burst match the target.
- Other disks on the same ECS instance are not contending for instance I/O resources.

```mermaid
flowchart LR
    W["I/O Workload: size, concurrency, read/write"]
    FS["Filesystem, cache, block driver"]
    EC["ECS storage IOPS / bandwidth limit"]
    D["Disk IOPS / throughput limit"]
    REAL["Observed performance"]
    W --> FS --> EC --> D --> REAL
    NOTE["Effective limit: disk, ECS, and workload - whichever hits first"]
    EC -.-> NOTE
    D -.-> NOTE
```

For example: a disk has a 750 MB/s throughput cap, but the ECS instance only supports **400 MB/s storage I/O**—moving to a disk with a 4,000 MB/s cap **will not** raise actual throughput to 4,000. Conversely, if the instance is large enough but the workload issues 4 KiB QD1 I/O, throughput will still be low due to latency/queue depth.

Before choosing PL2/PL3, verify in the **ECS instance family specification**: max IOPS, storage bandwidth, allowed disk count, NVMe support, and limits configured by instance size. Do not use the "maximum across an entire family" in place of the specific instance size's specs.

## 7. Selecting a Disk by Workload Characteristics

| Workload | I/O Profile to Measure | Priority | Conditional Starting Suggestion |
|---|---|---|---|
OS disk for small API | Boot, libraries, light logs, small sequential reads | Cost/capacity, stability | ESSD PL0 or Entry if instance supports |
Spring Boot reading configs and writing logs | Many small I/Os, reading code from page cache | Latency, log bursts | PL0/PL1; prefer log rotation/shipping logs off-node |
Self-managed MySQL/PostgreSQL on ECS | Random reads/writes, fsync, WAL, p99 | IOPS and tail latency, data safety | PL1/AutoPL; PL2/PL3 after load testing |
In-memory Redis/cache with AOF | Mostly RAM, periodic flush/snapshot spikes | Periodic write latency | PL0/PL1 or AutoPL depending on persistence |
Elasticsearch, indexing/search | Random I/O, sequential segment writes, compaction | IOPS, throughput, disk capacity | PL1/PL2/AutoPL with sufficiently capable ECS |
Batch ETL / reading large files | Sequential I/O 128 KiB–1 MiB | Throughput MB/s and CPU | Disk with sufficient throughput; consider AutoPL for spikes |
Media transcoding / scratch | Large file reads/writes, regenerable | Throughput, capacity, cost | Cloud disk or local disk depending on data-loss tolerance |
Shared files across multiple ECS | File operations, locking, multiple writers | File semantics, concurrency | Prefer NAS; do not mount ext4 RW across multiple hosts |
Product images / public documents | Objects, HTTP GET, many clients | Distribution/CDN and storage cost | OSS instead of expanding ECS cloud disks |

**Separate workloads when needed:** sharing one disk among database, logs, temporary files, and backups can cause I/O contention. One design approach places data/WAL/logs on separate data disks or uses a managed database service. However, multiple disks **do not automatically help** if ECS has already hit its aggregate storage I/O limit.

Do not confuse ESSD used for **self-installed MySQL on ECS** with storage configuration in **ApsaraDB RDS**: managed database services have their own mechanisms, limits, and pricing; you do not create an ECS data disk and attach it directly to an RDS managed service.

## 8. An Explainable, Measurable Sizing Process

### 8.1. Gather data before purchasing

Record at minimum during normal and peak hours:

- Current used capacity and monthly data growth, retention/snapshots.
- Read/write IOPS, throughput, p50/p95/p99 latency, QD, and load percentiles.
- I/O size distribution: 4–16 KiB random vs. 128 KiB–1 MiB sequential.
- How long peaks last—whether campaign/sale-driven or steady 24/7.
- Other disks sharing the same ECS instance, CPU, RAM/page cache, and network utilization.
- Business targets: checkout p99, backup/restore duration, RTO/RPO, budget.

### 8.2. Small database sizing example

Assume a database running **on ECS** (not managed RDS):

```text
Current data size:                       280 GiB
Projected 12-month growth:               100 GiB
Reserved temp/maintenance space:          80 GiB
Initial recommended disk size:           500 GiB (rounded)

Measured load:
  peak random IOPS:                      15,000
  peak throughput:                       200 MB/s
  target p99 latency:                    set by SRE/DBA team per SLO
```

With **500 GiB PL1**, the calculated limits are roughly 26,800 IOPS and 350 MB/s, which **at the disk ceiling** is enough for the peak above. However, you still need an ECS instance with matching limits and must test p99 under real read/write workloads. A 500 GiB ESSD AutoPL is also a candidate if load has spikes or needs provisioned performance; do not assume it is cheaper than PL1 by default.

Conversely, a database requiring 15,000 IOPS during a 2-minute spike every hour while normally needing only 5,000 IOPS might consider AutoPL burst based on measured cost and stability. If the peak holds for 12 hours/day, paying continuous burst fees may not be optimal; look at provisioned performance or a disk type with sufficient baseline.

### 8.3. Capacity planning is not just adding file sizes

When calculating capacity, account for indexes, transaction logs, WAL/binlogs, compaction, temp sorts, temporary backups, replication, deleted data not yet reclaimed, and headroom. A disk at 99% full can break the file system or database even when plenty of IOPS remain. Define alert thresholds on **used% and growth rate**; expanding cloud disk capacity may subsequently require partition/filesystem expansion steps.

## 9. System Disk, Data Disk, and Resource Lifecycle

### 9.1. Roles and ECS association

| Attribute | System Disk | Data Disk |
|---|---|---|
Role | Operating system, boot, libraries, and system config | Databases, application files, logs, data |
Creation | Attached with ECS/image at instance creation | Created with ECS or created separately then attached |
Initialization | Usually pre-configured from image | Empty disk needs initialization; disk from snapshot already has data |
Changes | May involve reboot/OS, requires care | Usually detachable from ECS under allowed conditions |
ECS deletion | System disk release policy tied to ECS lifecycle | Data disk has a release-with-instance option that must be checked |
Snapshot | Can be snapshotted; restore affects OS | Data snapshot/restore; must consider application consistency |

**One data disk does not mean an HA database.** Running MySQL on a single ECS instance and a single data disk still exposes you to downtime from ECS failure, application bugs, or operator error. Disk durability and service recoverability are different properties.

### 9.2. Availability Zone and attachment conditions

Standard ESSD cloud disks have redundant data **within a single Availability Zone** (locally redundant); a disk can generally only attach to an ECS instance meeting same-zone and instance-type requirements. **Regional ESSD / zone-redundant ESSD** is a separate type storing data across multiple zones within supported scopes; do not assume every standard ESSD recovers from a zone outage without replication.

To make a service truly survive a zone loss, design all of the following:

- Compute across multiple zones; deploy the application in an HA architecture.
- Data replication/failover or supported zone-redundant storage.
- Proper networking, DNS/load balancers, authentication, secrets, and routing.
- Failover testing and RTO/RPO verification rather than merely reading disk SLAs.

### 9.3. Multi-attach is not for every filesystem

Per ECS documentation, multi-attach is a specific capability of supported ESSD/instance/NVMe combinations. **Attaching the same block device to multiple ECS instances does not provide distributed locking or a coherent filesystem.** Mounting ext4/XFS independently read-write on two ECS instances can corrupt data. Only deploy multi-attach when the application or filesystem is designed to coordinate writes with fencing and failover mechanisms. If the need is ordinary file sharing among ECS instances, NAS is usually clearer.

## 10. Measuring Performance Properly Before Upgrading

### 10.1. Three observability layers

**Cloud disk product layer:** observe IOPS, throughput, latency, queues, or metrics supported by ECS/EBS/CloudMonitor. Pin the exact disk ID, instance ID, zone, and disk category on dashboards. Alibaba Cloud documents viewing IOPS/throughput/latency in the ECS console, EBS console, or CloudMonitor.

**OS/filesystem layer:** `iostat`, `lsblk`, `df`, `pidstat`, and Prometheus/node exporter metrics where available. High `await` reflects both queueing and service time; do not compare it 1:1 with a cloud latency metric measured differently.

**Application layer:** MySQL slow queries/WAL fsync, Elasticsearch search/index latency, Spring Boot request p95/p99, log backlogs, and batch runtimes. This is the layer that determines **user impact**.

| Situation | Symptom | What to Check |
|---|---|---|
Disk hits IOPS cap | IOPS near limit, throughput still low, latency rises | Small random I/O size, QD, disk category/PL |
Disk hits throughput cap | MB/s near ceiling, IOPS not high | Large sequential I/O, MB/s limit |
ECS hits host bandwidth | Multiple disks slow down, total throughput near instance limit | ECS family, storage bandwidth, contention |
Application low QD | Disk metrics below cap, slow responses | Synchronous I/O, blocking threads, query paths |
Cache skews measurements | Second run is fast from page cache, disk IOPS near 0 | Direct I/O, file size, cache behavior |
Disk nearly full | Write errors, ENOSPC app logs, compaction/backup failures | Filesystem capacity, inodes, temp space |
Unanticipated burst load | IOPS spikes during campaigns/backups, normal otherwise | AutoPL burst, billing, cron/backup scheduling |

### 10.2. Benchmarks must represent the workload

A claim like "the disk achieved 50,000 IOPS" is meaningful only with clear test conditions:

| Parameter | Example OLTP Profile | Example Batch Profile |
|---|---|---|
Read/write | 70% read / 30% write | 100% sequential read or write |
Block size | 4 KiB or 16 KiB | 128 KiB – 1 MiB |
Access pattern | Random | Sequential |
Concurrency | Multiple jobs / moderate queue depth | One or more streaming threads |
Test size | Larger than RAM cache if measuring real I/O | Large enough to sustain load |
Metrics | IOPS, p95/p99 latency, write stalls | MiB/s, CPU, completion time |
Test conditions | Disk and host steady, no extraneous load | Matching actual batch duration |

Do not choose a disk category based solely on a 4K random read benchmark when the main workload streams large files. And do not evaluate p99 write latency using a read-only test.

## 11. Using `fio` Safely in Test Environments

**fio (Flexible I/O Tester)** is a popular tool for simulating random/sequential I/O. Alibaba Cloud provides guides for measuring ESSD with `fio` on raw disks to minimize filesystem overhead. However, **`fio` can overwrite or destroy data**, especially when using `--filename=/dev/...` with `rw=write/randwrite`.

In this lesson, to reduce risk, only benchmark on a **test ECS instance with a separate empty data disk** and a **dedicated file created specifically for testing**—never in production and never on a block device containing live data. If raw-disk performance measurement is necessary, follow the provider's runbook on a completely empty device after confirming disk ID/serial; never run raw write examples in a shared environment.

### 11.1. Verify disk identification before testing

```bash
# Read-only information check; makes no data changes.
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINT,MODEL,SERIAL
blkid
findmnt
df -hT

# If sysstat is installed, inspect short-term device I/O.
iostat -x 1 5
```

**Never assume** a new disk is always `/dev/vdb`: names can be `/dev/vd*`, `/dev/xvd*`, or `/dev/nvme*n*` depending on instance/driver. Cross-check **disk ID in the console, serial, size, and file system layout**. Never format or create a new filesystem on a disk containing backups, snapshots, or real applications.

### 11.2. Benchmarking on a dedicated file

Assumptions:

- Test ECS has an initialized disk mounted separately at `/mnt/bench-disk`.
- This mount directory **contains no data worth keeping** and is not shared with a production disk.
- At least several GiB of free space remain; testing affects latency for all processes using the same disk.
- `fio` is installed from a trusted source.

```bash
# Run on a test ECS with verified separate mount.
mkdir -p /mnt/bench-disk/benchmark-only

# 1) Create a 2 GiB TEST file; this command WRITES data to the test file.
fio --name=prepare-file \
  --filename=/mnt/bench-disk/benchmark-only/fio-test.dat \
  --rw=write --bs=1m --size=2G \
  --ioengine=libaio --direct=1 \
  --group_reporting=1

# 2) Measure 4 KiB random read on the same test file.
fio --name=randread-4k \
  --filename=/mnt/bench-disk/benchmark-only/fio-test.dat \
  --rw=randread --bs=4k --size=2G \
  --ioengine=libaio --direct=1 \
  --iodepth=16 --numjobs=4 \
  --time_based=1 --runtime=60 \
  --group_reporting=1

# 3) Measure 1 MiB sequential read.
fio --name=seqread-1m \
  --filename=/mnt/bench-disk/benchmark-only/fio-test.dat \
  --rw=read --bs=1m --size=2G \
  --ioengine=libaio --direct=1 \
  --iodepth=8 --numjobs=1 \
  --time_based=1 --runtime=60 \
  --group_reporting=1
```

Results depend on disk category, instance size, driver, filesystem, and test size. Since a 2 GiB file may be smaller than system cache memory, `direct=1` helps limit OS page cache effects, though full test conditions must still be documented. Do not treat observed IOPS numbers as an SLA for all workloads.

### 11.3. Reading `fio` output

- `read: IOPS=...` or `write: IOPS=...`: I/O operations per second.
- `BW=...MiB/s`: bytes transferred per second.
- `clat`, percentiles: I/O completion latency; inspect p95/p99 alongside average.
- `IO depths`: actual concurrency maintained by `fio`.
- `Disk stats`: block device activity and related counters.

If high IOPS comes with sharply rising p99, the benchmark may not represent an application with strict SLOs. Continuously raising `iodepth` until IOPS looks impressive while response times degrade should not be considered optimization.

**After testing:** delete **only the specific test file and directory** once results are no longer needed; never run broad cleanup commands like `rm -rf /mnt` or reformat a wrongly attached disk. Record disk category, capacity, ECS instance type, zone, kernel, command, `fio` version, and test timestamp in the report.

## 12. Attaching a New Disk, Filesystem, and Mounting on Linux

After creating and attaching a data disk to ECS, an **empty disk** must be initialized before use as a file system. A disk created from a snapshot already containing data **does not need and must not be** reformatted if you want to keep the data. Disks used directly by databases/raw I/O may also not need a file system.

### 12.1. Safe procedure

1. Check disk ID/serial/size in the console and `lsblk`; confirm the device is **truly empty**.
2. Choose layout: a file system directly on the raw device or a GPT partition; for disks larger than 2 TiB, ECS documentation recommends **GPT** when partitioning.
3. Create XFS or ext4 as needed, strictly on a verified empty device/partition.
4. Mount to the application directory, check ownership/permissions, and avoid mounting over a directory holding important existing data.
5. Use **UUID** in `/etc/fstab` instead of hardcoding `/dev/vdb` or `/dev/nvme...`, because device names can change across detach/attach cycles.
6. Verify with `mount -a`, `findmnt`, a lab reboot test, and filesystem alerts.

Example **command template—DO NOT run verbatim without verifying the disk first**:

```bash
# Safe read-only commands to inspect before formatting:
lsblk -f
lsblk -o NAME,TYPE,SIZE,MOUNTPOINT,UUID,SERIAL
blkid

# The following write operations are POTENTIALLY DESTRUCTIVE examples.
# Only execute when <verified-empty-device> is a new, empty device whose
# disk ID/serial has been verified and initialization is authorized:
#
#   sudo mkfs.xfs /dev/<verified-empty-device>
#   sudo mkdir -p /srv/data
#   sudo mount /dev/<verified-empty-device> /srv/data
#   sudo blkid /dev/<verified-empty-device>
#
# Then put the real UUID into /etc/fstab and test:
#   UUID=<verified-uuid>  /srv/data  xfs  defaults,nofail  0  2
```

Do not grab a `mkfs` command from a tutorial and run it on a device just because the size looks right. If a disk from a snapshot carries data, the proper step is **detecting the filesystem and mounting it**, not re-initializing it.

### 12.2. NVMe, UUID, and device name stability

Some instances/disks attach via the **NVMe** protocol, where devices may be named `/dev/nvme1n1` instead of `/dev/vdb`. Names can change across boots or attachments. Use serial/ID, `/dev/disk/by-id`, or UUID per OS guidance. Incorrect `/etc/fstab` entries can hang boot or lose data mounts; always test after changes.

## 13. Expanding Capacity and Changing Disk Category

### 13.1. Capacity expansion has two layers

After purchasing additional cloud disk capacity:

```text
Cloud control plane:
  ResizeDisk / ECS console -> larger block device

Guest OS:
  detects new size -> extend partition if present
  -> extend filesystem -> application can use new space
```

Increasing cloud capacity **does not automatically** expand XFS/ext4/NTFS in all cases. Per ECS documentation, cloud disks cannot be shrunk directly; choose sizes and governance plans carefully. Before resizing, take a snapshot and confirm recoverability. Older kernels/filesystems/instances may have online resize constraints, so do not blindly apply modern Linux steps to every image.

| Scenario | What to Verify | Action |
|---|---|---|
Disk increased but `df -h` unchanged | Partition/file system not yet extended | Extend the right partition and filesystem |
Mounted XFS | Command to grow XFS on mountpoint | Verify device, run appropriate tool |
ext4 | Partition and `resize2fs`; online/offline support | Verify kernel/file system first |
MBR disk > 2 TiB | Partition layout limit | Plan GPT per documentation |
Disk attached from snapshot | Data/filesystem already exists | Do not reformat; mount/migrate properly |
Need to shrink capacity | Cloud disks cannot shrink directly | Create new disk / migrate data per runbook |

**Never run `growpart`/`xfs_growfs`/`resize2fs` on production volumes without being certain of the partition, mountpoint, and backup.** With multiple volumes, snapshot using a consistency group if write ordering must be preserved.

### 13.2. Changing disk category/PL is not always arbitrary

Alibaba Cloud supports changing disk category or upgrading PL directly under certain conditions, which differ by **subscription/pay-as-you-go**, legacy/new disk types, zone, minimum capacity, and attachment state. Some older-generation transitions require snapshotting and creating a new disk. Category changes can affect I/O during conversion; test during low-traffic windows with snapshots/rollback plans.

Examples:

- Moving from PL1 to PL2 with only a 100 GiB disk: **PL2 requires at least 461 GiB** in the current specification table; factor in both capacity increase and budget.
- Increasing AutoPL provisioned IOPS: performance can be adjusted independently within product limits without changing capacity, subject to change-frequency rules and fees.
- Adding zone redundancy: check **Regional ESSD** conditions and conversion steps; do not treat it as a simple label change.

**Performance after upgrading is still bounded by ECS.** Upgrading the disk may yield no benefit if the instance has hit its host I/O cap; in that case consider upgrading the instance type or splitting workloads.

## 14. Snapshots, Backups, and Data Consistency

Cloud disks have high storage durability by design, but that does not prevent **accidental file deletion, ransomware encryption, script bugs, faulty app writes, or logical corruption**. ECS does not automatically back up every disk simply because it is a cloud disk. You need a strategy for snapshots, retention, and recovery drills.

### 14.1. Crash-consistent vs. application-consistent

| Type | Main Guarantee | When Appropriate |
|---|---|---|
**Crash-consistent snapshot** | Block data written to disk at snapshot time; similar to sudden power loss | Workloads capable of crash recovery, already tested |
**Application-consistent snapshot** | Coordinates app/file system flush/quiesce to improve consistency | Databases, multiple files/WAL needing cross-file consistency |
**Snapshot consistency group** | Synchronizes snapshots across multiple disks via supported mechanism | Separate data and log volumes, RAID/LVM |
**Application-level backup** | Logical/physical DB backup with recovery workflow | Point-in-time recovery, per-DB/table restore, guaranteed consistency |

Per ECS documentation updated 10/2026, standard disk snapshots are **crash-consistent** by default and exclude data still residing in RAM. If a DB transaction was written to memory without `fsync`, the snapshot may miss it. For MySQL/PostgreSQL, review appropriate backup/flush tools and WAL/binlog strategies.

### 14.2. Practical availability strategy

1. Define **RPO** (maximum acceptable data loss) and **RTO** (recovery time) with business owners.
2. Configure scheduled automatic snapshots with appropriate retention; verify the policy is applied to the **right disks**.
3. For multiple data disks, use a consistency group or application backup as needed.
4. Protect delete permissions on snapshots and disks; separate backup governance duties where required.
5. Drill restores onto a test ECS instance, verify database/file contents, and measure duration.
6. Monitor snapshot fees, counts, and quotas; do not retain indefinitely without a retention policy.

**Snapshots do not replace replication/failover.** Having snapshots without standby machines or restore drills can still mean hours of downtime to recover an application. If very low RPO is required, consider transaction log shipping, database replication, or managed HA databases.

## 15. Durability, Availability, and Cloud Disk Limits

Across ESSD tiers, Alibaba Cloud publishes high data durability, yet **durability** is the probability of preserving data over time, while **availability** is the service's ability to read/write when needed. A disk with internal redundancy does not automatically make an application multi-zone, nor does it protect against application-level logical data errors.

```mermaid
flowchart TB
    USER["Users"]
    LB["ALB/NLB"]
    A["ECS Zone A + Cloud disk A"]
    B["ECS Zone B + Cloud disk B"]
    DATA["Replica/backup or managed DB with HA"]
    USER --> LB
    LB --> A
    LB --> B
    A --> DATA
    B --> DATA
```

The diagram shows two instances serving the application—it does not mean the two disks automatically share data. If the application requires shared persistence, design an appropriate database/replication layer or NAS/OSS. When using Regional ESSD for zone redundancy, still verify constraints on attach, filesystems, ECS, and failover; do not assume a machine can immediately keep reading from another zone without an operational failover plan.

For a disk attached to a single ECS instance, hardware, zone, and attachment constraints mean recovering in another zone may require **snapshots/replication/data migration** and provisioning new resources. DR scenarios must be tested at the application level, not just the storage level.

## 16. Encryption and Authorization: Never Trade Safety for Performance

Cloud disks often store databases, tokens, or user data. Choosing an ESSD category does not replace designing **encryption at rest, RAM authorization, OS access control, and backups**.

| Layer | Measure | Note |
|---|---|---|
Data-at-rest | Enable supported cloud disk encryption | Check when it can be enabled, KMS keys, and disk/snapshot creation rules |
Key management | Use KMS / organization-managed keys as needed | Losing key access can render data unreadable |
In-transit | TLS to services/databases, product protection mechanisms | Disk encryption does not encrypt application network connections |
RAM/IAM | Only specific roles can create/attach/resize/delete disks and snapshots | App operators do not need permission to delete snapshots |
OS/file permissions | Dedicated database user, filesystem permissions | Cloud permissions do not replace OS permissions |
Audit | ActionTrail and logs of disk, KMS, and backup changes | Detect changes outside maintenance windows |
Backup | Snapshots/app-level backups with retention and restore tests | Encryption/durability does not protect against accidental deletion |

For sensitive data, distinguish permission to **read via a mounted ECS** from permission to **create a snapshot/clone a disk**. A principal without SSH read access could still exfiltrate data if allowed to snapshot a disk and attach the clone to another ECS instance. RAM configurations and snapshot policies must close this indirect path.

### 16.1. Controls on ECS

- Do not let all applications share the `root` user or the same filesystem unnecessarily.
- For self-managed MySQL/PostgreSQL, follow database/OS guidelines for users and mount options; avoid running random-write I/O benchmarks on live DB volumes.
- When backing up or exporting dumps, use encrypted channels, store secrets in a secret manager, and never pass passwords on shell command lines that can be logged.
- When a disk is retired, confirm deletion/retention policies and data sanitization requirements. Do not treat `umount` as data erasure.
- On containers/ACK, a **PersistentVolume (PV)** backed by a cloud disk has its own lifecycle, access mode, and zone affinity; never let test workloads bind production disks by mistake.

### 16.2. Data disks and risk of deletion with instance

When creating a data disk alongside an ECS instance, check the **Release with Instance** option. If enabled, deleting the ECS instance can release the disk too; if disabled, the disk may remain and keep incurring charges. Either way, enforce lifecycle policies, owner tags, snapshots/retention, and pre-release verification. Do not rely on a mountpoint name or Kubernetes PVC name to assume a disk will be retained.

## 17. Production Performance Observability and Alerting

On Alibaba Cloud, you can monitor storage IOPS, throughput, and latency via the ECS/EBS console or **CloudMonitor** within supported metrics. At the OS layer, use `iostat`/node exporter; at the application layer, use APM, DB metrics, and tracing. Read metrics over the **same time window**; avoid matching a "5-minute average IOPS" with a "1-second p99 latency" from different workloads.

### 17.1. Suggested dashboard

| Metric | Source | Action When Abnormal |
|---|---|---|
Read/write IOPS and read/write ratio | ECS/EBS/CloudMonitor | Identify random workloads or write spikes |
Read/write throughput | Cloud disk + OS | Check disk or instance MB/s ceiling |
p95/p99 disk latency | OS/fio/app and relevant cloud metrics | Correlate with request/transaction SLOs |
Queue depth, `await`, utilization | `iostat -x` / OS metrics | Detect queueing, throttling, or sync writes |
Filesystem used%, free bytes, inodes | `df -h`, `df -i` | Prevent ENOSPC, alert on growth thresholds |
Snapshot success, age, retention | ECS snapshot policy/CloudMonitor if supported | Backup failed or latest snapshot too old |
STS/RAM and disk configuration changes | ActionTrail | Unplanned disk category change, resize, detach/delete |
AutoPL provisioned/burst usage | EBS/CloudLens for EBS if supported | Continuous bursting, unexpected charges |
ECS storage utilization | ECS instance spec + host metrics | Identify host bottleneck vs. disk bottleneck |
DB query/WAL/fsync p99 | Database/APM | Separate I/O issues from query/application issues |

### 17.2. Behavior-based alerting, not single-threshold alerts

Illustrative examples to calibrate against baseline data:

- **Disk free below 15%** and growth rate projects full disk within 72 hours: prioritize expansion or controlled cleanup.
- **Disk p99 latency rises alongside DB transaction p99** while IOPS nears cap: review disk category/PL and queueing.
- **Burst IOPS accounts for most sustained load** over multiple days: review AutoPL provisioned performance and budget.
- **Latest snapshot older than RPO** or restore drill fails: alert on backup even while the app is still serving.
- **ECS storage cap near threshold** across multiple disks: consider upgrading ECS instance instead of individual disks.

Some cloud monitoring systems only provide average latency or minute-level granularity; to obtain real p99, add benchmark/workload telemetry or application-side tracking. Never infer p99 from an average.

## 18. Cost: Total Cost of Ownership Matters More Than Price/GiB

Cloud disk cost is not merely capacity × unit price. ESSD AutoPL can add provisioned performance and burst charges, snapshots bill for stored data, larger ECS instances to utilize disk performance cost more, and backups, logs, and standby data have separate fees.

| Component | Cost Driver | Control Measure |
|---|---|---|
Disk capacity | GiB, disk category, billing method, lifetime | Size for real growth; do not buy unused high PL |
PL0/1/2/3 | Price difference by performance level | Measure before upgrading; avoid PL2/3 just for headline IOPS |
AutoPL provisioned IOPS | Extra IOPS purchased and duration | Set baseline/provisioned for steady load |
AutoPL burst | Burst consumption and product billing rules | Track burst costs, test campaigns |
Snapshots | Actual snapshot data size and retention time | Retention policies, do not keep redundant snapshots |
ECS instance | CPU/RAM, storage bandwidth/IOPS, NVMe support | Choose an instance capable of driving the disk without overprovisioning |
Replication/HA | Second disk, other zone, DB replication, failover | Balance against RTO/RPO and business value |
Operations | Monitoring, fio labs, restore tests, config changes | Controlled automation and assigned owners |

### 18.1. Comparing two options using TCO

Assume two options for a 200 GiB data workload:

```text
Option A: ESSD PL1 with capacity meeting needs
  = capacity fee per disk type and billing period

Option B: ESSD AutoPL 200 GiB
  = capacity fee
  + provisioned performance fee (if enabled)
  + performance burst fee (per usage/rules)

Total TCO must include:
  ECS + disk + snapshots + observability + HA/DR + operational cost
```

**Do not conclude Option B is cheaper than Option A** just because AutoPL decouples capacity and performance. Under sustained high load, combined provisioned/burst fees can differ sharply from short spikes. Use the billing/pricing calculator and real observations tailored to **region, timeframe, billing method, instance, and quotas**.

### 18.2. Common sources of waste

- Large disks at only 10% utilization with no reclamation plan.
- Buying PL3 when a small ECS instance cannot exploit the I/O ceiling.
- Leaving AutoPL burst on a continuously high workload without monitoring the bill.
- Snapshots with no retention policy, keeping valueless copies.
- Data disks detached from ECS with no owner assigned, continuously accruing charges.
- Putting all product images onto ECS disks and serving them directly instead of considering OSS + CDN.
- Attaching multiple disks to boost total IOPS when the ECS host has already hit its limit.

## 19. Diagnosis and Tuning Runbook

| Symptom | Check | Action |
|---|---|---|
`df -h` does not increase after resize | Have disk device and partition grown? | Extend partition/filesystem of the right type |
`lsblk` shows new disk not mounted | Is disk empty or created from snapshot? | Only initialize truly empty disks; mount snapshot disks directly |
Database p99 increases | SQL queries, DB locks, fsync, disk latency, IOPS cap | Isolate bottleneck before upgrading PL |
Random IOPS lower than spec | Small disk capacity, low QD, ECS cap | Calculate capacity ceiling, test QD, check instance specs |
Low throughput on large files | Block size, sequential pattern, host bandwidth | Check MB/s cap, concurrent streams |
High `iostat await` during backups | Backups contending for I/O with app | Reschedule, throttle I/O, or separate disks |
Heavy AutoPL burst yet app still slow | Host cap, query bottleneck, tail latency | Track all three layers: cloud/OS/app |
Changing disk category shows no gain | ECS cap, restart/reattach requirement, workload | Check conversion guide and re-measure |
Lost mount after reboot | `fstab` used device name instead of UUID, wrong mount options | Restore mount and fix entry properly |
Snapshot exists but restore fails | Crash-consistent snapshot missing WAL or external dependencies | Use application-consistent/DB backups, run restore drills |
Two ECS mounting ext4 causes errors | Multi-attach without a clustered filesystem | Stop writes, recover from backup, design NAS/cluster FS |
Disk accidentally detached/deleted | Overly broad IAM permissions and release policies | Incident response, snapshot/backup, and least privilege |

### 19.1. Investigation order when the application is slow

```mermaid
flowchart TD
    START["Application p95/p99 increases"]
    APP{"Is CPU, lock, query, or network bottlenecked?"}
    IO["Inspect CloudMonitor/EBS + iostat"]
    CAP{"Hitting disk IOPS/throughput cap?"}
    HOST{"Hitting ECS storage I/O cap?"}
    WORK["Check block size, queue depth, read/write"]
    DISK["Upgrade disk type / AutoPL with measurement"]
    EC["Upgrade ECS or split workload"]
    TUNE["Tune SQL, filesystem, I/O schedule"]
    START --> APP
    APP -- "Yes" --> TUNE
    APP -- "Unclear / No" --> IO --> CAP
    CAP -- "Yes" --> HOST
    CAP -- "No" --> WORK --> TUNE
    HOST -- "Yes" --> EC
    HOST -- "No" --> DISK
```

Change one variable at a time in a controlled environment: disk category, provisioned IOPS, ECS family, file system layout, or application concurrency. Record before/after metrics under the **same workload** to avoid mistaking load changes or page cache warmth for real improvements.

## 20. Practical Exercise: Choosing Cloud Disks for Three ECS Workloads

### 20.1. Context

A team is deploying an e-commerce platform on Alibaba Cloud consisting of:

1. **Spring Boot API:** 2 ECS instances, primarily reading code/configs from RAM cache, moderate logging.
2. **Self-managed MySQL for test environment:** projected 300–500 GiB of data, simulated peak around 15,000 random IOPS and 200 MB/s.
3. **Nightly file-processing job:** sequential reads/writes of large files; throughput matters more than 4 KiB operation count.

This is a **test/lab** environment. For production, evaluate managed RDS/PolarDB, HA, real data, backups, access policies, and operations before choosing to self-manage a DB on ECS.

### 20.2. Preliminary design

| Component | Recommended Disk and Rationale | Mandatory Conditions |
|---|---|---|
Spring Boot API system disk | PL0 or ESSD Entry if ECS supports, capacity sized for image/logs | Check log volume, metrics, and snapshots |
Test MySQL 500 GiB data disk | ESSD PL1 candidate via formula 26,800 IOPS/350 MB/s; AutoPL as comparison option | ECS has sufficient storage I/O; test random write/fsync p99 |
Batch file processing | ESSD with adequate throughput or AutoPL for bursts | Measure sequential MB/s, duration, ECS cap, and TCO |
Product images/documents | OSS instead of ECS disks | Bucket policies, CDN, lifecycle |
Files shared across multiple ECS | File Storage NAS | Locking, latency, and access permissions |

### 20.3. Calculation exercises

**Exercise 1:** Calculate the formula-based maximum performance for a 200 GiB PL0 and a 500 GiB PL1; explain why those numbers do not equal actual speed on every ECS instance.

**Exercise 2:** A sequential 256 KiB file-write workload needs 250 MB/s. A 200 GiB PL0 has a 150 MB/s throughput cap; propose a different disk option and evaluate host bandwidth.

**Exercise 3:** A 200 GiB ESSD AutoPL has a formula baseline of 11,800 IOPS and 220 MB/s. When a 3-minute spike requires 20,000 IOPS, explain the cost benefits and risks of burst versus provisioned performance.

**Exercise 4:** A database has a 500 GiB data disk with daily automatic snapshots, yet the team requires a 15-minute RPO. Explain why daily snapshots **do not meet the RPO** without WAL/binlog shipping/replication or an equivalent solution.

### 20.4. Lab steps

1. Select a test ECS instance whose instance type clearly reveals storage I/O limits, create a **separate empty data disk** in the appropriate region/zone, and record its disk ID/serial.
2. Tag the ECS/disk group with `environment=test`, `owner=learning-team`, and set an appropriate budget.
3. Initialize/mount the empty data disk via console or cross-checked commands; never use a disk restored from a snapshot as a write benchmark target.
4. Run `fio` on a test file with 4 KiB random read and 1 MiB sequential read as in Section 11. Record IOPS, throughput, p95/p99 latency, and workload parameters.
5. View ECS/EBS/CloudMonitor and `iostat` during the same test window. Separate disk cap from instance cap in your notes.
6. Use the PL0/PL1/AutoPL estimation formulas to predict limits beforehand, then compare against measured results.
7. Create a test snapshot and restore it into another test disk; verify test files and checksums. Never restore over production data.
8. Simulate capacity expansion: document cloud resize and OS filesystem extension steps; perform only on an authorized lab disk.
9. Build a hypothetical one-month TCO table using your region's pricing, including disk/instance/snapshot/HA.
10. Clean up **only the lab resources** after saving results; verify whether unattached disks continue to accrue charges.

### 20.5. Grading rubric

| Criterion | Pass When |
|---|---|
Storage distinction | Correctly chooses ESSD/NAS/OSS/local disk per workload |
Parameter understanding | Calculates capacity-based IOPS and MB/s caps without mistaking caps for SLAs |
Host limits | Verifies instance family specifications rather than disk specs alone |
Benchmarking | Uses a dedicated test disk and file, never writing to devices with existing data |
Observability | Collects disk, OS, and application metrics from the same time window |
Data safety | Understands snapshot crash-consistency, backup/restore, and RPO/RTO |
Operations | Persists mounts via UUID, knows how to expand partitions/filesystems |
Cost | Provides TCO and evaluates provisioned/burst vs. price/GiB alone |
Conclusion | Justifies choices with measurements and business goals |

## 21. Common Mistakes

| Hasty Claim | Truth |
|---|---|
"A PL3 disk is definitely faster than PL1 on every ECS." | Host storage I/O caps and workload shape may block earlier. |
"Buying 1,000,000 IOPS gives that rate on a small disk." | PL3 has a minimum capacity; formulas scale with capacity and host caps. |
"High IOPS means high throughput." | Depends on I/O size and MB/s caps. |
"Low average latency means every request is fast." | Must inspect p95/p99 and business impact. |
"Increasing queue depth always speeds up the app." | High QD increases concurrency but can worsen tail latency. |
"AutoPL burst is free and unlimited for continuous use." | May incur fees and has burst limits; monitor sustained load. |
"Expanding a disk automatically grows the filesystem." | Must check partition/filesystem expansion. |
"A cloud disk is like an OSS bucket so any ECS can mount it directly." | Block storage and object storage have different interfaces. |
"Attaching one ESSD to two ECS instances with ext4 concurrently gives HA." | Multi-attach requires a clustered filesystem or write coordination; risks corruption. |
"Cloud disks have high durability so backups aren't needed." | Does not protect against accidental deletion/logic bugs; snapshots and restore drills are needed. |
"Snapshots guarantee consistent database transactions by default." | Crash-consistent by default; must consider application-consistency/WAL. |
"One snapshot equals multi-zone DR." | Requires compute, network, replication/restore, and RTO testing. |
"Device names in fstab never matter." | NVMe/virtio names can shift; use stable UUIDs/IDs. |
"fio raw write is the safest test." | Can wipe data; run only on verified completely empty disks. |
"Unmounted data disks cost nothing." | Purchased, unreleased disks may still be billed. |

## 22. Review Questions

1. How do cloud disks differ from File Storage NAS and OSS in access interface, sharing capability, and use cases?
2. Why should you not choose a disk based solely on capacity or advertised maximum IOPS?
3. For a 200 GiB PL0, how do you calculate the IOPS cap and throughput cap?
4. An ECS instance has lower storage bandwidth than the disk cap: is upgrading the disk or the ECS instance the more logical step?
5. When is AutoPL provisioned performance worth more than relying on burst alone?
6. Why must 4 KiB random IOPS and 1 MiB sequential throughput be benchmarked separately?
7. How does queue depth affect throughput and p99 latency?
8. Can `fio` run on a test file and `fio` run on a raw disk in use be considered equivalent tests?
9. How do you verify an attached disk is empty before creating a filesystem?
10. Why is using UUID in `/etc/fstab` safer than writing `/dev/vdb` directly?
11. After adding 200 GiB to a cloud disk, why might `df -h` remain unchanged?
12. How does a crash-consistent snapshot differ from an application-consistent snapshot for MySQL/PostgreSQL?
13. Does a disk with nine 9s of durability automatically guarantee application HA across two zones?
14. Why does multi-attach not allow arbitrary concurrent read-write ext4 mounting?
15. For a workload with a major 5-minute peak every hour, how should you measure and compare AutoPL burst vs. provisioned costs?
16. Which dashboards help distinguish bottlenecks at the ECS host, disk, or database layer?

## 23. Official References

The references below help verify configurations, capabilities, operational rules, and limits **by region, ECS instance family, disk category, and timeframe**:

- [Alibaba Cloud ECS — Block Storage performance metrics](https://www.alibabacloud.com/help/en/ecs/user-guide/block-storage-performance)
- [Alibaba Cloud ECS — ESSDs PL0/PL1/PL2/PL3](https://www.alibabacloud.com/help/en/ecs/user-guide/essds)
- [Alibaba Cloud ECS — ESSD AutoPL disks](https://www.alibabacloud.com/help/en/ecs/user-guide/essd-autopl-disks)
- [Alibaba Cloud ECS — Cloud disk selection and purchase FAQ](https://www.alibabacloud.com/help/en/ecs/cloud-disk-selection-and-purchase-faqs)
- [Alibaba Cloud ECS — Types of block storage](https://www.alibabacloud.com/help/en/ecs/user-guide/elastic-block-storage-devices)
- [Alibaba Cloud ECS — View cloud disk monitoring data](https://www.alibabacloud.com/help/en/ecs/user-guide/view-the-monitoring-data-of-a-disk)
- [Alibaba Cloud ECS — Test ESSD IOPS with fio](https://www.alibabacloud.com/help/en/ecs/user-guide/test-the-iops-performance-of-an-essd)
- [Alibaba Cloud ECS — Create and use data disks](https://www.alibabacloud.com/help/en/ecs/user-guide/create-and-use-a-data-disk)
- [Alibaba Cloud ECS — Attach a data disk](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-a-data-disk)
- [Alibaba Cloud ECS — Initialize a Linux data disk](https://www.alibabacloud.com/help/en/ecs/user-guide/initialize-a-data-disk-whose-size-does-not-exceed-2-tib-on-a-linux-instance)
- [Alibaba Cloud ECS — Resize Linux cloud disks](https://www.alibabacloud.com/help/en/ecs/user-guide/resize-linux-cloud-disks)
- [Alibaba Cloud ECS — Change disk category](https://www.alibabacloud.com/help/en/ecs/user-guide/change-the-category-of-a-disk)
- [Alibaba Cloud ECS — Create snapshots](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-snapshot)
- [Alibaba Cloud ECS — Snapshot overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview)
- [Alibaba Cloud ECS — Disk attachment and mount FAQ](https://www.alibabacloud.com/help/en/ecs/disk-attachment-initialization-and-release-faqs)

**Reference date:** November 2026. Performance tables state documented limits, not guaranteed rates on every machine. Before production deployment, always verify pricing, quotas, ECS instance types, specific disk parameters, OS/kernel behavior, and disk category conversion rules.

**Practical takeaway:** choosing the right cloud disk means selecting a **set of conditions** that fit the workload rather than picking the highest IOPS headline number. Measure real data and p99, estimate capacity-linked IOPS/throughput, check ECS ceilings, test safely, secure backups, and then optimize total cost. For critical application data, **disk performance, data protection, and recoverability** must be designed together.
