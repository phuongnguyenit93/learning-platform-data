# IOPS, Throughput, Latency, and Instance-Side Limits on Alibaba Cloud

## 1. Context: Storage Performance Is Not Just Capacity

In the **Block and File Storage** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud using ECS, VPC, OSS, databases, containers, and other integrated services. When selecting a disk or file system, the first question is often **how many GiB/TiB are needed?** However, a volume with plenty of capacity can still slow an application down if it cannot meet **IOPS**, **throughput**, or **latency** requirements, or because the **ECS instance throttles I/O before the disk reaches its maximum**.

Typical scenarios include:

- A database on ECS performs thousands of small random reads, making IOPS or latency the primary bottleneck.
- An image-processing worker uploading to OSS and writing temporary files needs high throughput for sequential read/write streams.
- An ECS cluster sharing files over Apsara File Storage NAS must account for NAS service performance, network connectivity, and metadata operations.
- A Spring Boot application writing logs to a cloud disk sees latency spike when backups run concurrently.
- Operations purchases a high-spec cloud disk yet measures only a fraction of its speed because the ECS instance or OS does not generate sufficient load.

This lesson helps you:

1. Accurately distinguish **IOPS**, **throughput**, **latency**, **I/O size**, **queue depth**, and **concurrency**.
2. Explain why actual performance is constrained by multiple sequential limits: application, OS, instance, disk, network, or file system.
3. Calculate approximate relationships and recognize when IOPS cannot be extrapolated to throughput from a single number.
4. Read Alibaba Cloud **ESSD/cloud disk** specifications, choose performance tiers based on workload, and identify differences when using **NAS**.
5. Design safe **fio** benchmarks, interpret results, diagnose high latency, and plan scaling.
6. Balance SLOs, reliability, availability, cost, and scalability without misallocating resources.

**Scope:** This lesson prioritizes Alibaba Cloud block and file storage models used with ECS. Published figures depend on ESSD type, size, performance level, ECS family/size, region, AZ, and product configuration. All numeric examples here are **hypothetical numbers for calculation practice**, not official pricing, quotas, or performance SLAs. When deploying, verify documentation and parameters shown in the Console/API.

## 2. Diagram of an I/O Operation's Path

Before swapping disk categories, trace every stage a read or write passes through.

~~~mermaid
flowchart LR
    APP["Application / database / JVM"] --> FS["Filesystem or DB engine"]
    FS --> OS["Kernel page cache and I/O scheduler"]
    OS --> DEVICE["Block device / driver"]
    DEVICE --> ECS["ECS instance I/O limits"]
    ECS --> DISK["ESSD cloud disk"]
    DISK --> STORE["Alibaba Cloud storage infrastructure"]
~~~

This is a **logical diagram**, not an assertion about exact internal ordering or that every operation hits the cloud disk. If data is already in the OS **page cache**, a read can complete without reading from the cloud disk. If the application uses **NAS**, the I/O path differs:

~~~mermaid
flowchart LR
    APP["Application"] --> FS["NFS/SMB client and cache"]
    FS --> NET["ENI / ECS network limits"]
    NET --> VPC["VPC, vSwitch, route, security"]
    VPC --> NAS["Apsara File Storage NAS"]
    NAS --> SERVER["File/metadata/storage backend service"]
~~~

Consequently, the same application can be fast when reading from cache, slower when reading cold data from disk, and slower still when accessing a network file share. Identifying the right **measurement point** is the first step in performance evaluation.

## 3. IOPS: I/O Operations per Second

**IOPS (Input/Output Operations Per Second)** is the number of read/write I/O operations completed in one second at a specific measurement layer.

Examples:

- A disk handles 8,000 4 KiB read operations per second → benchmark result is around **8,000 IOPS** for that load pattern.
- A database generates 20,000 8 KiB I/O operations/second → workload IOPS demand is high, though this alone does not tell which disk type suffices.
- A large file copy generates 400 1 MiB I/O operations per second → IOPS is only 400, yet the data transfer volume is very large.

**IOPS must always be accompanied by test conditions**:

| Attribute | Examples and Impact |
| --- | --- |
| Read/write mix | 100% read, 100% write, or 70/30 |
| I/O size | 4 KiB, 16 KiB, 64 KiB, 1 MiB |
| Access pattern | Random, sequential, mixed |
| Queue depth | How many I/Os are queued/in-flight concurrently |
| Concurrency | How many threads/processes issue I/O |
| Cache | Cached vs. direct I/O |
| Data layout | Filesystem, raw device, filesystem metadata, database |
| Measurement duration | A few-second spike vs. multi-minute steady run |
| Observation point | Application, OS, cloud disk, or NAS IOPS |

### 3.1. Application IOPS does not always equal physical disk IOPS

A small write from an application may be coalesced into larger writes or split into multiple operations. Filesystem journals, copy-on-write, database write-ahead logs, page cache, RAID, and underlying mechanisms can cause physical operations to differ from application read/write calls.

For instance, an application writing 1,000 records per second does not necessarily issue exactly 1,000 I/Os to the cloud disk. The database may batch multiple records into pages and flush sequentially while also writing WAL entries.

When analyzing, distinguish:

- **Application logical operations:** transactions, queries, API calls.
- **OS block I/O:** operations reported by the kernel to the block device.
- **Cloud disk IOPS:** operations at the disk layer monitored by the service.
- **Backend physical I/O:** internal storage system operations, usually not directly visible.

### 3.2. Is high IOPS always better?

No. For sequential workloads needing throughput, high IOPS may not be the goal. A system achieving 100,000 IOPS with high p99 latency can still slow down payment transactions. A NAS system optimized for large-file access should be evaluated on throughput and metadata latency rather than using a single block IOPS figure.

## 4. Throughput: Data Transferred in One Second

**Throughput** is the amount of data read/written per unit of time, typically expressed in **MB/s, MiB/s, GB/s, or GiB/s**. For storage, throughput relates to the actual volume of data transferred, not the total size of the disk.

Approximate formulas when I/O sizes are relatively uniform:

\[
Throughput \approx IOPS \times AverageIOSize
\]

When size is in **KiB** and throughput in **MiB/s**:

\[
Throughput_{\text{MiB/s}}\approx\frac{IOPS\times IOSize_{\text{KiB}}}{1024}
\]

Example at the same **8,000 IOPS**:

| Size per I/O | Approximate Throughput |
| --- | ---: |
| 4 KiB | 31.25 MiB/s |
| 8 KiB | 62.5 MiB/s |
| 16 KiB | 125 MiB/s |
| 64 KiB | 500 MiB/s |
| 1 MiB | 8,000 MiB/s by multiplication, **does not mean the disk can achieve it** |

The final row deliberately illustrates the formula's boundary: if the cloud disk, ECS, network, or software only supports a **lower throughput level**, the system cannot sustain 8,000 IOPS when I/O size increases to 1 MiB.

### 4.1. MB and MiB are not identical

- **1 MB = 1,000,000 bytes**, commonly used in decimal bandwidth specs.
- **1 MiB = 1,048,576 bytes**, commonly shown in Linux tools.
- **1 GB = 1,000,000,000 bytes**, different from **1 GiB = 1,073,741,824 bytes**.

Normalize units before comparing `fio` benchmarks, CloudMonitor, and product spec sheets. Unit differences do not explain every discrepancy, but they cause confusion near quota boundaries.

### 4.2. Sequential throughput vs. random I/O

**Sequential read/write** accesses contiguous regions of data, typically efficient for copies, backups, scans, and media processing. **Random read/write** accesses scattered locations, common in databases/indexes and many small-file workloads.

Two workloads transferring the same GB/day do not necessarily need the same disk type:

- Copying a 100 GiB file prioritizes throughput and sustained transfer rate.
- A database randomly reading millions of 4 KiB pages prioritizes IOPS and latency.
- An ML pipeline reading many small files needs both metadata handling and read-ahead/caching.

### 4.3. Do not confuse storage throughput with network throughput

When copying files from ECS to OSS or NAS, results can be bounded by **network bandwidth** or protocol/SDK behavior. A 1 GiB/s cloud disk on paper does not guarantee 1 GiB/s uploads to OSS. Check ENI/network limits, connection counts, TLS, packet loss, congestion, and destination service limits.

## 5. Latency: Time to Complete an I/O Request

**Latency** is the elapsed time from when an I/O request is submitted at the measurement point until its result is received, typically expressed in **milliseconds (ms)** or **microseconds (µs)**.

- **Average latency:** mean value, useful yet can hide slow outliers.
- **p50:** median; 50% of requests have latency at or below this value.
- **p95/p99:** high-percentile latency, critical for latency-sensitive APIs.
- **Read/write latency:** often differs; `fsync` and durable writes can cost more than cached writes.

Example:

| Benchmark Metric | Illustrative Value |
| --- | ---: |
| Read latency p50 | 0.8 ms |
| Read latency p95 | 2.3 ms |
| Read latency p99 | 12.0 ms |
| Average latency | 1.4 ms |

Even though a 1.4 ms average looks healthy, a sequential chain of 20 dependent I/Os encountering tail latency can noticeably slow down an API request.

### 5.1. Total application latency consists of many components

A database request may spend time across:

\[
T_{\text{app}}=T_{\text{queue}}+T_{\text{CPU}}+T_{\text{network}}+T_{\text{storage}}+T_{\text{locks}}+\dots
\]

Therefore, **high query latency does not automatically mean high disk latency**. A query may suffer from lock waits, GC, network timeouts, missing indexes, or database connection pool saturation.

### 5.2. Latency spikes sharply when queues saturate

As I/O request rates approach maximum processing capacity, queues grow and tail latency can surge even while throughput barely increases. This explains why a high-throughput cloud disk may still struggle to keep p99 steady under random transactions.

Simple diagram:

~~~mermaid
flowchart LR
    A["I/O requests"] --> Q["Queue"]
    Q --> S["Disk / instance capacity"]
    S --> DONE["Completed I/O"]
    Q -. "When arrival rate exceeds service rate" .-> LAT["Queue time and p99 increase"]
~~~

### 5.3. Queue depth and Little's Law

**Queue depth (QD)** is the number of concurrent I/O operations waiting or in progress at the measurement point. It relates approximately to completed IOPS and latency:

\[
L=\lambda W
\]

Where:

- **L**: average number of I/Os in the system/queue within the measurement scope.
- **\(\lambda\)**: throughput in **completed I/Os per second**.
- **W**: average time an I/O spends within the measured scope, in seconds.

For example, if completing **10,000 IOPS** with an average latency of **2 ms = 0.002 s**, the average number of concurrent requests is:

\[
L\approx10,000\times0.002=20
\]

This is a **measurement relationship**, not advice to hardcode `QD=20`. `fio` QD, job count, parallelism, caching, and measurement duration all influence results. A QD that is too low may underutilize throughput; a QD that is too high can degrade p99 latency without increasing IOPS.

## 6. How Do the Three Metrics Relate?

**You cannot optimize IOPS, throughput, and latency with a single knob.** You must understand the workload and its corresponding limits.

Suppose a resource has:

- Conditional IOPS ceiling: 20,000 IOPS.
- Throughput ceiling: 250 MiB/s.
- Other ECS or application limits not yet factored in.

With 4 KiB I/O:

\[
20,000 \times 4/1024 \approx78.125\ \text{MiB/s}
\]

This is IOPS-ceiling-bound for small I/Os; the 250 MiB/s throughput ceiling is not reached.

With 64 KiB I/O:

\[
250\times1024/64=4,000\ \text{IOPS}
\]

At 64 KiB, 250 MiB/s corresponds to about 4,000 IOPS. If the throughput cap applies, you cannot simultaneously sustain 20,000 IOPS × 64 KiB.

### 6.1. Simple upper-bound model

For a relatively uniform I/O type:

\[
IOPS_{\text{effective}}\le
\min\left(IOPS_{\text{disk}},\frac{BW_{\text{disk}}}{IOSize},
IOPS_{\text{instance}},\frac{BW_{\text{instance}}}{IOSize},IOPS_{\text{workload}}\right)
\]

This expression assumes parameters share the **same units**, load pattern, and measurement window. It is an **upper-bound model**, not a guaranteed IOPS formula: latency, queue depth, CPU, cache, filesystem, network, and specific service features can make actual performance lower.

In other words, **buying a faster cloud disk only helps if the rest of the I/O path has enough capacity and the workload can utilize it**.

## 7. Alibaba Cloud Block Storage: Cloud Disk Types and Performance

Cloud disks are block storage attached to ECS and recognized by the OS as block devices. Alibaba Cloud offers multiple generations and categories, including the **ESSD** family and cost-optimized or auto-scaling performance variants; supported types depend on region, AZ, instance family, and service conditions.

Common concepts:

| Attribute | Meaning When Selecting a Cloud Disk |
| --- | --- |
| **Capacity (GiB)** | Logical capacity of the disk |
| **Disk category** | Cloud disk type, e.g., ESSD or variant |
| **Performance level (PL)** | Performance tier for PL-enabled ESSD categories |
| **Baseline IOPS** | Base operational capability by type/size/PL |
| **Baseline throughput** | Base transfer rate by type/size/PL |
| **Provisioned performance** | Additional configurable capacity when supported by the disk type |
| **Burst performance** | Ability to exceed baseline under allowed conditions/durations |
| **Instance-level limitation** | ECS-level ceiling applied in addition to the disk's own ceiling |
| **IOPS/throughput metrics** | Observed live performance, to compare against specifications |
| **Encryption / snapshots** | Data security and recovery controls |

**Do not assume every disk type shares the same IOPS formula or PL purchasing model.** Some ESSDs derive performance from capacity and PL; AutoPL/Entry variants differ in baseline calculation, provisioning, bursting, and pricing.

### 7.1. ESSD and performance levels

For **Enhanced SSD (ESSD)** disks using **Performance Levels (PL)**, levels such as **PL0, PL1, PL2, PL3** denote distinct performance tiers. IOPS/throughput limits may be determined by:

- Disk capacity.
- Performance level.
- Formula limits or spec tables for the disk type.
- Compatibility with the instance type.
- Product rules at the region and time of purchase.

A high-PL disk **does not guarantee** benchmarks will reach advertised specs if the workload lacks sufficient QD, uses an unfavorable I/O pattern, or the ECS instance has a lower ceiling.

### 7.2. ESSD AutoPL and automatic/provisioned performance

**ESSD AutoPL** allows flexible performance utilization through baseline, provisioned performance, and burst mechanisms supported by the product. When evaluating, understand:

- The disk's baseline performance by size/category.
- Ability to configure **provisioned IOPS** or extra performance per product policy.
- Conditions for using **burst** and associated costs.
- Whether observed performance is a brief burst or sustained.
- Whether the ECS instance can meet the disk's provisioned level.

Never interpret "AutoPL" as unlimited performance or always-free bursting. Check current pricing, provisioned/burst quotas, and live status in the Console.

### 7.3. Capacity and performance can be linked

Some cloud disk types use a formula where IOPS/throughput increases with capacity up to a ceiling. Thus increasing capacity **can** raise baseline performance on those disk types, though not all disk types and PLs behave identically.

**Hypothetical example illustrating a formula**—not an official ESSD formula:

~~~text
Suppose a disk type has:
  baseline IOPS = min(2,000 + 20 × capacity_GiB, 12,000)

When capacity = 100 GiB:
  min(2,000 + 20 × 100, 12,000) = 4,000 IOPS

When capacity = 600 GiB:
  min(2,000 + 20 × 600, 12,000) = 12,000 IOPS
~~~

In real design, **replace the entire formula above** with documentation/Console figures for the specific disk type being purchased. Do not inflate capacity solely for IOPS when direct IOPS provisioning is more suitable, or when the ECS instance itself is the bottleneck.

## 8. What Are ECS Instance-Side Limits?

This is the core focus of the lesson. An ECS instance has limits for **cloud disk I/O** and **network throughput**, independent of the disk's own specs. These limits depend on the **instance family, instance size, and features**.

General example:

~~~text
Cloud disk A: hypothetical max 50,000 IOPS
Cloud disk B: hypothetical max 50,000 IOPS

ECS instance: hypothetical aggregate cloud disk I/O capability 60,000 IOPS

Theoretical sum across two disks: 100,000 IOPS
Sustainable by ECS: max around 60,000 IOPS
Before considering workload, queue depth, CPU, and other limits
~~~

Numbers are solely for learning how to reason. Even if each disk advertises 50,000 IOPS, attaching two disks does not yield 100,000 IOPS if the ECS instance only allocates 60,000 IOPS to the storage I/O path.

### 8.1. Per-disk ceilings vs. instance aggregate ceilings

Distinguish between:

1. **Per-disk IOPS limit:** max operations per second for a single disk.
2. **Per-disk throughput limit:** max data per second for a single disk.
3. **Instance disk IOPS limit:** disks attached to the ECS compete for I/O capacity per ECS specs.
4. **Instance storage bandwidth/throughput limit:** total transfer rate supported by the ECS for cloud disks.
5. **Per-volume/per-device queues, drivers, and OS bottlenecks:** guest-side limits.
6. **Burst vs. baseline:** short-term ceilings can differ from sustained capacity.

A system can hit two limits simultaneously: a disk hitting its IOPS cap and ECS hitting its throughput cap. Base conclusions on **benchmark results and metrics collected over the same timeframe**.

### 8.2. Bottleneck model

~~~mermaid
flowchart TD
    APP["Workload and fio / app config"] --> OS["OS, filesystem, block queue"]
    OS --> INST{"Instance-level limits\nIOPS and storage bandwidth"}
    INST --> VOL{"Disk limits\nIOPS and throughput"}
    VOL --> RESULT["Observed performance"]
    INST -. "If lower" .-> CAP1["ECS caps first"]
    VOL -. "If lower" .-> CAP2["Disk caps first"]
~~~

A benchmark scoring below advertised specs does not prove a disk is faulty. If instance-level data is missing, check ECS performance details and inspect workload/queue-depth settings.

### 8.3. Instance size can change the I/O ceiling

Within the same family, **ecs.g\*.large** and **ecs.g\*.8xlarge** can have different cloud disk IOPS and bandwidth limits. More vCPU/RAM does not always scale I/O proportionally, yet instance size can affect networking, ENI count, queues, and storage I/O.

When sizing instances, cross-check all of:

- vCPU, RAM, and architecture.
- **Cloud disk baseline/burst IOPS and storage bandwidth.**
- Network bandwidth/PPS.
- Attachable disk/ENI/IP address counts.
- Supported ESSD categories and advanced ECS features.
- Type availability in the target region/AZ.

If an application hits the disk throughput ceiling at only 15% CPU, scaling up the instance can help **if the instance ceiling is currently lower than the disk ceiling**. If the disk is already the bottleneck, adding vCPU/RAM will not automatically make the disk faster.

### 8.4. Some ECS instances share/tilt network and storage budgets

Certain newer instance families/sizes include an option to adjust **network and storage bandwidth**, prioritizing network capacity or cloud disk capacity within a bounded resource budget. This depends on family/type; never assume every ECS instance offers it.

For applications simultaneously reading files from ESSD and uploading to OSS or sending traffic across a VPC, evaluate the **trade-off** between storage and network bandwidth. Optimizing storage at the expense of starving the network can worsen end-to-end performance.

### 8.5. Does attaching multiple cloud disks increase speed?

Total throughput/IOPS can increase if the application distributes I/O across multiple disks and the instance still has headroom. Consider:

- Running independent volumes vs. striping with RAID/LVM on Linux.
- Whether the workload can separate data, WAL, temp, and logs to reduce contention.
- Whether the ECS instance has already hit its aggregate I/O ceiling.
- RAID0 does not increase reliability; failure of one member can destroy the entire dataset.
- How backups/snapshots and consistency groups/recovery are designed.

**Multiple disks are not the default answer to every I/O bottleneck.** First establish per-volume and per-instance limits.

## 9. NAS/File Storage: IOPS Is Not the Whole Story

**Apsara File Storage NAS** provides network-shared file systems, typically over NFS and other protocols/features depending on product type. ECS instances across multiple vSwitches/AZs can access NAS under supported network, mount target, and service designs.

Unlike cloud disks, NAS involves additional layers:

- OS NFS/SMB client and network stack.
- Mount target, VPC routes, Security Groups/ACLs.
- ECS-side network bandwidth and latency.
- NAS service capacity and file/metadata distribution mechanisms.
- Concurrent clients, requests per file/directory, file locking.
- Caching, read-ahead, writeback, attribute caching, and consistency semantics.

### 9.1. Metrics to measure for NAS

| Metric | Meaning |
| --- | --- |
| Read/write throughput | MiB/s read/written as observed by the application |
| File operation latency | Duration of open/read/write/close or fsync by workload |
| Metadata operations | create, stat, lookup, rename, delete, directory listing |
| Concurrent clients/requests | How many ECS instances/processes access NAS simultaneously |
| NFS retransmissions/timeouts | Whether network or service issues cause stalls |
| Client network throughput | Whether the ECS ENI is the bottleneck |
| Cache hit/miss | Whether the client is measuring cache instead of NAS |
| Capacity/quota/file count | Limits on capacity, file counts, mount targets, and NAS type |

A system processing one million tiny files can bottleneck on **metadata** even with low total GiB read/written. A media system reading a few huge files typically depends on throughput; a system relying on shared locks may depend on latency and concurrency.

### 9.2. How cloud disks and NAS differ at the attachment layer

| Attribute | Cloud disk (ESSD) | NAS |
| --- | --- | --- |
| Model | Block device attached to an instance per capability | Shared filesystem over network |
| Filesystem | Created by the OS on the block device | Provided by the NAS service |
| Multi-machine sharing | Depends on attach support, cluster filesystem, and product rules; not concurrent RW by default | Primarily designed for multi-client file sharing |
| Performance limits | Disk + ECS instance I/O + OS | NAS service + client network + NFS/SMB + OS |
| Typical use cases | OS disk, database disk, single-machine temp/data | Shared file data, content served across multiple ECS |
| Consistency/locking | Per filesystem and disk model | Per protocol and client/server configuration |
| Risks | Data loss from touching wrong volume/partition; snapshots are not automatic backups | Route/mount/lock/retransmit errors or misconfigured permissions |

Never assume you can mount the same cloud disk read-write across multiple ECS instances using an ordinary filesystem. Multi-attach, cluster filesystems, and coherence require specialized support and dedicated design.

### 9.3. OSS is not a regular POSIX drive

**Object Storage Service (OSS)** stores objects via APIs with bucket/object permissions. It is not a POSIX network filesystem or drop-in replacement for cloud disks across every workload. Use OSS for images, backups, static content, data lakes, or artifacts where the object model fits.

A FUSE/gateway layer can present OSS as a directory, yet semantics around rename, append, locking, listing, consistency, and small-file performance differ from real filesystems. Databases requiring synchronous `fsync`/locking should not be placed directly onto a pseudo-POSIX OSS mount without an officially supported architecture.

## 10. Five Benchmark Scenarios and How to Interpret Them

Suppose an ECS instance has an attached disk and a NAS mount. Instead of asking "how many IOPS does the disk get?", ask application-aligned questions:

| Test | Pattern | Key Metrics | Why |
| --- | --- | --- | --- |
| Small random read | 4 KiB, random, multiple jobs/QD | Read IOPS, p95/p99 latency | DB index/OLTP-like |
| Small random write | 4–16 KiB, random, direct I/O | Write IOPS, p99 latency | WAL/temp or random-write apps |
| Sequential read/write | 1 MiB, sequential | Throughput MiB/s, latency | Backups, scans, media |
| NAS many small files | create/stat/open/close/rename | Metadata ops/s, latency | Artifact repositories, web assets |
| NAS large files | Parallel read/write of large files | Aggregate throughput and client network | Multi-ECS shared datasets |

Synthetic tests never completely replace real workloads. `fio` reveals storage I/O limits, whereas real databases are shaped by SQL, indexes, buffer caches, locks, and transaction commits.

### 10.1. When is a benchmark result meaningful?

Two options should only be compared when holding constant:

- ECS family/type and architecture (unless deliberately comparing them).
- Disk category, capacity/PL/provisioned settings, filesystem, mount options.
- Test file, I/O size, access pattern, read/write ratio, QD, job count.
- Load temperature: warmup, duration, caching, and background activity.
- Region/AZ, network path, time of test.
- CPU/RAM specs and application runtime/DB settings for application-level tests.

**Measuring once and drawing conclusions is usually unreliable.** Repeat runs and report average/p95/p99; note whether burst/credits made the start of a run look better than sustained throughput.

## 11. Checking Devices and Mounts on Linux ECS

The commands below are **read-only** or inspect statistics. They help identify the exact disk, filesystem, and I/O state before load testing.

~~~bash
# View block devices, sizes, filesystems, and mountpoints
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS

# Capacity and filesystem type
df -hT

# Check mount types and options (including NFS if present)
findmnt -o TARGET,SOURCE,FSTYPE,OPTIONS

# Instance CPU architecture and specs
lscpu

# I/O statistics if sysstat is installed
iostat -xz 1 5

# Memory, cache, and swap status
free -h

# Inspect processes
top -b -n 1
~~~

If the OS ships an older utility version, `MOUNTPOINTS` may not be supported by `lsblk`; use `MOUNTPOINT` or check command help. Never infer which cloud disk is a system or data disk solely from `/dev/vdb`; device names vary by image, driver, and instance type. Use disk ID/serial, Console mapping, and mountpoint to confirm.

### 11.1. What do the numbers in `iostat` tell us?

Common fields:

- **r/s, w/s:** read/write I/Os per second at the OS device layer.
- **rMB/s, wMB/s:** data transferred per second; column names vary by version.
- **r_await, w_await:** average I/O wait/completion latency from the OS perspective.
- **aqu-sz:** average queue depth (column name may vary).
- **%util:** fraction of time the device was observed busy; on modern parallel/NVMe devices, do not interpret `%util=100` as a guaranteed physical ceiling.

OS counters alone do not separate latency arising in the filesystem, driver, ECS, network, or cloud disk service. Combine them with cloud metrics and application traces.

## 12. Benchmarking with `fio` Without Corrupting Data

**fio (Flexible I/O Tester)** is a standard tool for generating controlled I/O patterns. However, `fio` **can overwrite data** if pointed at the wrong block device or file; heavy benchmarks can also slow down production. This lesson illustrates benchmarking strictly on a **dedicated test file** inside an authorized test filesystem.

**Mandatory safety rules:**

1. Test only in a **sandbox or on a dedicated data disk** where creating and deleting test data is permitted.
2. Check mountpoint, filesystem, free space, owner, and quotas before writing.
3. **Never run `fio` writes directly against `/dev/vda`, `/dev/vdb`, partitions, or devices holding valuable data.**
4. Never target a production root filesystem or active database directory.
5. Remember that benchmark files can consume many GiB, generate high IOPS/bandwidth, and incur charges.
6. Never launch excessive concurrent clients against NAS without confirming allowable load.
7. Record disk category, instance type, PL, provisioned performance, mount options, and test timestamp.

### 12.1. Pre-flight check before using `fio`

The commands below only inspect status and confirm the mountpoint:

~~~bash
findmnt /mnt/bench
df -h /mnt/bench
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT
command -v fio
~~~

If **`/mnt/bench`** is not a test filesystem or lacks sufficient free space, **do not run** the examples below. Replace it only with a verified, approved mountpoint. **Never create test files on the root disk if the test mountpoint does not exist.**

### 12.2. Preparing a dedicated test file

After confirming the test environment has space and supports direct I/O:

~~~bash
fio \
  --name=prepare \
  --filename=/mnt/bench/fixture.bin \
  --rw=write \
  --bs=1M \
  --size=2G \
  --ioengine=libaio \
  --direct=1 \
  --iodepth=4 \
  --group_reporting
~~~

This creates or writes **`fixture.bin`** inside the test area. **It will overwrite an existing file of the same name**: run only when that file belongs to test data and holds nothing worth preserving. The 2 GiB size here is an example and must be adjusted to free space and environment limits.

A test file too small relative to memory/cache or workload can yield unrepresentative results. **`direct=1`** attempts to bypass normal OS page caching, though it does not eliminate all caches or storage-infrastructure optimizations.

### 12.3. Measuring 4 KiB random read

On the **prepared test file**, never on a live device:

~~~bash
fio \
  --name=randread-4k \
  --filename=/mnt/bench/fixture.bin \
  --rw=randread \
  --readonly \
  --bs=4k \
  --size=2G \
  --ioengine=libaio \
  --direct=1 \
  --iodepth=32 \
  --numjobs=4 \
  --runtime=60 \
  --time_based \
  --group_reporting
~~~

Meaning:

- **rw=randread:** random reads.
- **bs=4k:** 4 KiB per I/O.
- **readonly:** safeguard against accidental writes during a read test.
- **direct=1:** attempts to bypass standard page cache.
- **iodepth=32:** target queue depth per job; actual achieved depth depends on I/O engine and kernel.
- **numjobs=4:** four worker jobs generating load.
- **runtime=60, time_based:** run for a fixed duration.
- **group_reporting:** aggregate reporting across jobs.

With these settings, theoretical total concurrent I/O can exceed 32 because there are four jobs. Therefore **record both `iodepth` and `numjobs`** when comparing results; writing just "fio 4K random" is insufficient.

### 12.4. Measuring sequential read throughput

~~~bash
fio \
  --name=seqread-1m \
  --filename=/mnt/bench/fixture.bin \
  --rw=read \
  --readonly \
  --bs=1M \
  --size=2G \
  --ioengine=libaio \
  --direct=1 \
  --iodepth=8 \
  --runtime=60 \
  --time_based \
  --group_reporting
~~~

This test focuses on observing **read bandwidth (MiB/s)**. Compared to the 4 KiB random test, it may exhibit lower IOPS yet much higher throughput.

### 12.5. When do you need to measure writes?

Measure **write IOPS** or **sequential write throughput** only in an isolated test environment with write authorization. Use a dedicated benchmark file; never replace `filename` with a block device path. Check filesystem, quotas, snapshots/backups, impact on NAS/other clients, and billing. If test data is lost, it must be completely regenerable.

Never run **`randwrite`** against a live database file to "stress test" it. Random write traffic can break structures or cause corruption even if you did not intend to write application records.

### 12.6. Interpreting `fio` output properly

Output typically displays:

~~~text
read: IOPS=..., BW=...MiB/s
slat (usec): ...
clat (usec): ...
lat (usec): ...
percentile: 95.00th=..., 99.00th=...
iodepth distribution: ...
Disk stats: ...
~~~

- **IOPS:** operations completed per second.
- **BW:** bandwidth/throughput.
- **slat:** client-side I/O submission time.
- **clat:** completion latency after submission in `fio`'s context.
- **lat:** total latency observed by `fio` per its accounting.
- **Percentiles:** tail latency; vital for databases/APIs.
- **Iodepth distribution:** actual queue depth observed by `fio`, verifying whether the engine maintained sufficient concurrency.

Do not interpret **`clat`** as "physical disk latency alone." It can include waiting in layers below submission and does not reflect full application request time.

## 13. Benchmarking NAS: Large Files, Many Small Files, and Metadata

When measuring NAS, in addition to read/write bandwidth you must evaluate **metadata and networking**. An application creating thousands of small image files across directories has a completely different workload from one reading a large video file.

### 13.1. What to record before a NAS benchmark

- NAS type, filesystem, and mount target.
- ECS type, region/AZ/vSwitch, client count, and network path.
- NFS protocol version and mount options such as read/write size, cache, and timeouts per service documentation.
- File size, file count, directory depth, percentage of create/delete/rename/list ops.
- Cache temperature (warm/cold), local page cache, and directory metadata state.
- Total bytes, ops/s, p95 latency, retransmissions, and error rate.

Never arbitrarily change mount options like **sync/async**, caching, or timeouts on a production NAS, as this can impact consistency, data integrity, and stability.

### 13.2. Sequential I/O on NAS

`fio` can be run on a **test file** inside an authorized NAS mount directory, but clearly label it as an **NFS/client path** measurement rather than an ESSD cloud disk measurement. When multiple ECS instances benchmark NAS simultaneously, throughput is shared under service policies; both total NAS throughput and individual client network limits matter.

Hypothetical example:

~~~text
NAS service has high aggregate throughput.
Client A (small ECS): effective network 200 MiB/s.
Client B (large ECS): effective network 800 MiB/s.

Reading large files concurrently:
Client A may be capped by ECS networking around 200 MiB/s.
Client B can achieve higher rates if NAS and workload support it.
~~~

The 200/800 MiB/s figures only illustrate the limiting model, **not specifications of any specific ECS or NAS type**.

### 13.3. Metadata-heavy workloads

For millions of tiny files, a suitable test creates numerous files in a sandbox directory and measures **create/stat/open/read/close/rename/delete** alongside p95 latency. Tools like `fs_mark` or workload simulators can be used if permitted and test data is isolated.

A single `fio` test on a 2 GiB file **does not measure** metadata limits or NAS lock handling. If the application relies on file locking, add protocol-accurate concurrency/locking tests rather than extrapolating from bulk throughput.

### 13.4. Checking NFS errors from the client

Linux tools that can assist:

~~~bash
# List NFS mounts if nfs-utils is installed
mount -t nfs,nfs4

# Client-side NFS statistics when available
nfsstat -c

# Some systems provide nfsiostat
nfsiostat 1 5

# Check IP paths and network interfaces
ip addr
ip route
~~~

Exact commands depend on distro and installed packages. When NAS times out, inspect **routes, VPC, Security Groups, ports/protocols, mount targets, and the NAS service**—do not blindly upgrade the ECS cloud disk's PL.

## 14. Case Study 1: High Disk IOPS but Low Instance Limit

Suppose an ECS instance has two cloud disks:

| Component | Hypothetical Max IOPS | Hypothetical Max Throughput |
| --- | ---: | ---: |
| Disk A | 50,000 | 250 MiB/s |
| Disk B | 50,000 | 250 MiB/s |
| ECS instance (aggregate) | 65,000 | 300 MiB/s |

These are **purely hypothetical numbers**, not real instance types or quotas.

### 14.1. If I/O size is 4 KiB

The sum of both disks' individual max IOPS is **100,000**, yet the ECS ceiling is **65,000**. If the workload is well distributed with sufficient concurrency:

\[
IOPS_{\text{aggregate}}\leq\min(50,000+50,000,\ 65,000)=65,000
\]

Throughput at 65,000 IOPS × 4 KiB:

\[
65,000\times4/1024\approx253.9\ \text{MiB/s}
\]

This is below the hypothetical 300 MiB/s ECS throughput ceiling. With a 4 KiB pattern, **instance IOPS** can be the primary limit.

### 14.2. If I/O size is 1 MiB

The combined disk throughput ceiling is 500 MiB/s, while ECS allows only 300 MiB/s:

\[
BW_{\text{aggregate}}\leq\min(250+250,\ 300)=300\ \text{MiB/s}
\]

With 1 MiB I/O size, 300 MiB/s corresponds to at most roughly **300 IOPS**, ignoring overhead or other constraints. With large I/Os, **ECS storage bandwidth** can be decisive rather than IOPS.

### 14.3. Architectural implications

- Adding a third disk is unlikely to speed things up if ECS has already hit its 65,000 IOPS or 300 MiB/s ceiling.
- Raising each disk's performance level may not help if the bottleneck sits on the ECS side.
- Switching to an ECS instance type with higher storage I/O limits can help **when disks/workloads have no other bottlenecks**.
- Measure read/write latency and p99 as well, not only the two numbers IOPS/throughput.

## 15. Case Study 2: Sizing Storage for a Database on ECS

An OLTP application runs roughly **2,000 transactions/second** at peak. Under a simplified assumption, each transaction averages:

- 4 random 8 KiB read I/Os actually hitting disk.
- 1 8 KiB log write I/O hitting disk.
- Excluding checkpoints, background compaction, replication, and other I/Os.

Calculated I/O count:

\[
IOPS_{\text{demand}}=2,000\times(4+1)=10,000
\]

Adding 30% design headroom:

\[
IOPS_{\text{planned}}\approx10,000\times1.30=13,000
\]

If all I/Os are 8 KiB, approximate throughput is:

\[
10,000\times8/1024\approx78.125\ \text{MiB/s}
\]

**These assumptions do not automatically match a real database**: buffer caches reduce physical read I/Os, WAL writes are sequential, checkpoints create write bursts, and replication/backups alter traffic. A single transaction may wait on multiple sequential I/Os; thus **p99 latency and `fsync` durability** can matter more than meeting 13,000 IOPS on paper.

### 15.1. Practical sizing workflow

1. Measure DB buffer hit ratio, read/write IOPS, transaction commit latency, and p95/p99 query latency.
2. Check storage IOPS/throughput specifications of the **ECS instance type** in use.
3. Check ESSD/PL specifications and capacity-dependent limits.
4. Inspect filesystem, database configuration, WAL logs, checkpoints, and queue depth.
5. Benchmark mixed random read/write along with realistic database load in a sandbox.
6. Choose a disk/type covering peak with headroom at appropriate cost, with a plan for capacity growth.
7. Verify HA, backups, snapshot consistency, and recovery.

For production databases, consider **ApsaraDB RDS** to reduce operational overhead for backups, HA, patching, and managed storage capacity. Never use benchmark results from an ECS cloud disk to extrapolate RDS specs.

## 16. Case Study 3: Sequential Data Transfer or Media Processing

A worker must read or write **600 GiB** within one hour. Ignoring overhead, minimum throughput is:

\[
BW_{\text{required}}=\frac{600\times1024}{3600}\approx170.7\ \text{MiB/s}
\]

However, a system sized strictly for 170.7 MiB/s on paper easily misses its deadline due to:

- File metadata, `fsync`, compression, checksums, and filesystem overhead.
- Concurrent load from other applications.
- File open/close startup overhead.
- Network bottlenecks when copying to OSS/NAS or another region.
- Differences between baseline and burst performance.

A test plan might target **250 MiB/s sustained** for buffer, though that is a **hypothetical engineering choice** requiring benchmark verification on real infrastructure.

### 16.1. When to split workloads across multiple ECS instances?

If the 600 GiB consists of many independent files, multiple ECS workers can read separate files from OSS/NAS, though aggregate throughput still depends on the source service, network, concurrent connections, data transfer costs, and synchronization. If there is only one huge file on a throughput-capped volume, adding workers will not make that single volume faster.

## 17. When Performance Is Low: Pinpointing Bottlenecks by Layer

A sound investigation starts from **symptoms and measured data** and narrows down to each boundary.

### 17.1. Symptom table

| Symptom | Hypothesis | How to Verify |
| --- | --- | --- |
| IOPS pinned near disk ceiling | Disk-level IOPS limit | Inspect disk metrics and exact ESSD type/PL specs |
| Aggregate IOPS across two disks caps low | Instance-level aggregate IOPS limit | Check ECS IOPS limit and observe both disks |
| Throughput stalls at a cap on large I/O | Disk or ECS bandwidth cap | Compare throughput specs and I/O size |
| High QD, rising p99, flat IOPS | Saturation, lock/driver limit, or storage bottleneck | `iostat`, `fio` distribution, latency histogram |
| High CPU, low storage IOPS | App/CPU cannot generate enough I/O | CPU profile, run queue, thread contention |
| `fio` fast yet DB slow | DB locks, cache, checkpoints, connection pool | Tracing, DB metrics, query plans, `fsync` |
| `fio` reads abnormally fast | Reading from cache or test file too small | Check direct I/O, file size, cold/warm test |
| NAS slow on one ECS, fast on another | ECS network, NFS client/mount, route, or cache | Compare instance types, network metrics, NFS stats |
| NAS slow creating many small files | Metadata/locking/namespace contention | Measure ops/s and p95 metadata latency |
| App slows during backups | I/O contention, snapshot/export load | Correlate backup schedule, disk metrics, and queues |
| Slow even after upgrading ECS | Disk-level limit or another bottleneck | Re-check the entire path |
| Failures in only one AZ | Capacity, network path, mount target, or config | Compare configs across AZs and regions |
| Intermittent high p99 latency | Burst limit, GC, noisy neighbor, queueing | Use time-series histograms correlated with events |

### 17.2. Investigation flowchart

~~~mermaid
flowchart TD
    START["App slow / I/O timeout"] --> MEASURE{"Measured app, OS, and cloud metrics?"}
    MEASURE -->|No| GET["Collect RPS/latency, iostat, disk/instance metrics"]
    MEASURE -->|Yes| TYPE{"Block disk or NAS?"}
    TYPE -->|ESSD| DISK{"Hitting disk IOPS/throughput?"}
    DISK -->|Yes| UPDISK["Evaluate disk PL, type, or provisioned IOPS"]
    DISK -->|No| INST{"Hitting ECS instance I/O limits?"}
    INST -->|Yes| UPINST["Evaluate ECS size/family or load splitting"]
    INST -->|No| APP["Check QD, cache, filesystem, CPU, DB, GC"]
    TYPE -->|NAS| NAS{"ECS network or NAS/mount/metadata?"}
    NAS --> NET["Measure ENI, NFS stats, client concurrency, file pattern"]
~~~

A system can hit **multiple limits concurrently**. For instance, ECS may saturate network bandwidth while the NAS service experiences metadata contention; address bottlenecks in order of impact on SLOs.

### 17.3. Test hypotheses one variable at a time

If suspecting an ECS instance limit:

1. Measure the same workload on the current disk and ECS instance.
2. Select an instance type with higher cloud disk I/O that remains compatible with the OS and disk.
3. Keep disk category, capacity, `fio` pattern, QD, and other variables as identical as possible.
4. Compare sustained results and latency, recording price as well.
5. If almost unchanged, re-examine disk-level limits, CPU/OS, network, or test methodology.

If suspecting a disk-level limit, keep a sufficiently strong ECS instance and compare two disk categories/PLs. **Never change ECS and disk at the same time and claim root cause** because variables are no longer isolated.

## 18. Storage Monitoring and SLOs

### 18.1. Metrics to include on dashboards

**Application layer:**
- p50/p95/p99 request/transaction latency.
- Business throughput, error rate, timeouts, retries.
- Database commit latency or job completion time.
- Queued requests, queue backlog.

**Operating system layer:**
- read/write IOPS, MB/s, `await`, queue depth, `%util`.
- CPU, `iowait`, memory, page faults, and swap.
- Filesystem free space, inode usage, I/O errors.
- Kernel logs for disk resets, filesystem errors, or NFS timeouts.

**Alibaba Cloud layer:**
- Cloud disk IOPS/throughput metrics per resource type.
- ECS instance disk I/O and network bandwidth/PPS where provided.
- Disk/capacity/ESSD PL/provisioned/burst status.
- NAS throughput and NAS-type-specific metrics.
- CloudMonitor alarms, configuration-change audits, and backup/snapshot activity.

Metric names and granularity in the Console can vary by product/region. Check units (**ops/s**, **bytes/s**, **MB/s**, **ms**) before combining dashboards.

### 18.2. Choosing meaningful SLOs

Example targets for a transactional system:

~~~text
- Application commit p99 latency < 50 ms at design load.
- Commit error rate < 0.1% over the measurement window.
- Disk IOPS/throughput retains headroom at peak.
- No sustained queue depth that degrades p99.
- Alerts when free space drops below operational thresholds.
~~~

These thresholds are **academic examples**, not ESSD SLAs. A few milliseconds of disk latency cannot guarantee `<50 ms` commit p99 if network/locks/replication also contribute. Measure end-to-end and investigate breaches.

### 18.3. Alert on headroom, not just quota exhaustion

A system running at 95% of its storage IOPS limit may not throw errors yet, but has no margin left for spikes. Configure early alerts based on:

- Utilization ratio of disk/instance ceilings.
- Rising p95/p99 latency over multiple intervals.
- Sustained queue depth growth.
- Remaining capacity and inodes.
- Backup/replication failures or rising NFS retransmits.
- Unexpected increases in provisioned IOPS/burst costs.

A **high CPU iowait** alarm is only an investigation signal, not proof that ESSD lacks IOPS.

## 19. Reliability, Snapshots, Backups, and Data Safety

High performance means nothing if traded for data loss. When selecting disks/NAS, combine:

- **Durability** of the storage type and redundancy model published by the service.
- **Availability** of ECS, AZ, disk attachment, and network paths.
- **Backups** with verified restore tests.
- **Snapshots** per cloud disk/NAS capabilities; understand point-in-time and consistency guarantees.
- **Encryption at rest/in transit** per service capabilities and sound key management.
- **RAM/SG/NAS access control**, application authorization, and auditing.
- **RPO/RTO plans** matching system criticality.

### 19.1. Snapshots are not database-consistent by default

A block-level snapshot may not equal a transactionally consistent database backup if application buffers/caches and WAL are not handled properly. For databases, apply application-level techniques such as quiesce, flush, snapshot coordination, or an appropriate backup engine, and **test restores**.

### 19.2. Full disks and exhausted inodes

A high-throughput disk can still break a database/application if it runs out of space. On filesystems with many small files, **inodes** or quotas can run out before GiB capacity is exhausted. Monitor both free space and inode counts, and implement log rotation and lifecycle policies.

### 19.3. Local disks do not share cloud disk semantics

Some ECS instance families offer high-performance **local SSD/NVMe** storage, whose data lifecycle, detach/replace behavior, and durability differ from ESSD cloud disks. Never place unique critical data on local disks without replication/backups. Read local disk lifecycle policies covering instance failures, rebuilds, and type changes.

## 20. Cost and Trade-Offs When Scaling Performance

Cost line items may include:

| Item | Determining Factors |
| --- | --- |
| Cloud disk | Disk category, size, PL, provisioned performance/burst |
| ECS compute | Family, size, architecture, billing method |
| NAS | NAS type, capacity, throughput/performance tier, traffic, and service requirements |
| Snapshots/backups | Snapshot size, retention, and protection services |
| Network | Public bandwidth, NAT/CEN/cross-region, and egress if applicable |
| Monitoring/logging | Retention, sampling, metric/log volume |
| HA | Replicas, multi-AZ/region, and failover mechanisms |

### 20.1. "Buying a faster disk" may not be optimal

Suppose the current disk advertises 50,000 IOPS while the ECS instance only permits 30,000 IOPS. Paying extra to upgrade the disk to 100,000 IOPS without changing the ECS instance yields **very little benefit**. Conversely, upsizing ECS is expensive and pointless if the disk itself is capped at 15,000 IOPS.

Build a table of **useful performance per cost** rather than comparing disk unit prices in isolation.

### 20.2. Cost per workload

One way to measure:

\[
CostPerJob=\frac{Cost_{\text{ECS}}+Cost_{\text{disk}}+Cost_{\text{network}}+\dots}{SuccessfulJobs}
\]

Or:

\[
CostPerTiBProcessed=\frac{TotalCostInPeriod}{TiBProcessed}
\]

At the same time, latency SLOs, error rates, and durability must be satisfied. An option that is cheaper per hour yet runs slowly, retries heavily, or misses deadlines can cost more per completed unit of work.

### 20.3. Burst is neither infinite nor free

For disk categories offering **provisioned IOPS** or **burst**, check current pricing tables and metering rules. Load exceeding baseline may incur separate fees or product limits; never budget by multiplying max burst across the entire month as if it were a guaranteed baseline.

## 21. Practical Exercise: Identifying I/O Bottlenecks on ECS and NAS

### 21.1. Context

A team operates a Java Spring Boot application processing files and storing metadata in a database on ECS. The application uses:

- An **ESSD data disk** for temporary data and logs.
- **Apsara File Storage NAS** sharing output files between two ECS instances.
- **OSS** for storing final exports.
- **ALB** to receive web requests.
- CloudMonitor and logging systems for observability.

The team observes batch processing time rising from 5 minutes to 12 minutes as load grows. Your task is to isolate whether the bottleneck stems from IOPS, throughput, latency, ECS instance limits, NAS networking, or application logic.

### 21.2. Exercise data (hypothetical)

| Metric | Value |
| --- | ---: |
| Data disk advertised max IOPS | 60,000 |
| Data disk advertised throughput | 350 MiB/s |
| ECS instance max aggregate disk IOPS | 30,000 |
| ECS instance max storage bandwidth | 200 MiB/s |
| Average random read load | 4 KiB |
| Sequential write load | 1 MiB |
| Hypothetical NAS client effective network limit | 150 MiB/s |
| Batch file volume to process | 400 GiB |

These figures are **deliberately hypothetical** for reasoning practice; they do not correspond to specific Alibaba Cloud SKUs.

### 21.3. Part A — Calculating limits

1. For 4 KiB random reads, which limit hits first: disk IOPS or ECS instance IOPS?
2. What is the throughput at 30,000 IOPS × 4 KiB in MiB/s?
3. For 1 MiB sequential writes, which throughput limit hits first?
4. If NAS only delivers an effective 150 MiB/s to the client, will upgrading ESSD PL fix slow NAS reads?
5. If switching to an ECS instance with 400 MiB/s storage bandwidth while the disk remains capped at 350 MiB/s, what ceiling should be predicted?

**Reference answers:**

- 4 KiB random: the **ECS 30,000 IOPS** ceiling hits before the disk's 60,000 IOPS.
- Throughput approximately **30,000 × 4 / 1024 = 117.19 MiB/s**; this is a calculated upper bound, not a guaranteed benchmark number.
- 1 MiB sequential: ECS **200 MiB/s** is lower than the disk's 350 MiB/s, so ECS is the upper bound.
- NAS 150 MiB/s over network: upgrading ESSD PL will not directly resolve this; investigate NAS and client networking.
- When ECS is upgraded to 400 MiB/s, the disk's 350 MiB/s becomes the next ceiling, assuming no other limits intervene.

### 21.4. Part B — Designing benchmarks

Design at least three measurements in a **sandbox**:

| Test | Environment | Suggested Config | Metrics to Collect |
| --- | --- | --- | --- |
| B1 | ESSD test file | `fio randread`, 4 KiB, varying QD | IOPS, `clat` p95/p99, queue depth |
| B2 | ESSD test file | `fio` sequential read, 1 MiB | MiB/s, CPU, storage bandwidth |
| B3 | NAS test directory | Reading large files on one and multiple ECS | MiB/s, NFS stats, network, and latency |
| B4 | NAS test directory | Creating/reading many small files | Metadata ops/s, p95, retransmissions |

Explicitly specify test file paths, do not write to live DBs, do not use raw devices, obtain an approved test window, and confirm adequate free space.

### 21.5. Part C — Improvement proposals

Explain when to:

- Increase **ESSD PL/provisioned performance**.
- Switch to an **ECS instance type** with higher I/O limits.
- Separate WAL/data/temp across distinct disks.
- Move shared data to NAS or switch to a NAS tier suited to the workload.
- Move large objects to OSS using appropriate SDKs/lifecycle policies.
- Optimize batch chunk size, concurrency, caching, read-ahead, and parallel uploads.
- Reduce tail latency by lowering queue depth rather than endlessly increasing IOPS.

Each proposal must include a **hypothesis**, **verification metrics**, **cost estimate**, and **rollback plan**.

### 21.6. Completion criteria

The exercise passes when the learner:

- Uses units correctly: IOPS, KiB/MiB/s, ms.
- Computes bounds using `min(disk, instance, workload)` and I/O size.
- Separates the **ESSD block** path from the **NAS network file** path.
- Designs non-destructive benchmarks with explicitly documented patterns and queue depths.
- Distinguishes application, OS, and disk latencies and checks p99.
- Includes dashboards/alerts and backup/recovery plans.
- Draws evidence-based conclusions rather than simply "the disk looks slow so buy a higher PL."

## 22. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "A 100,000 IOPS disk delivers 100,000 IOPS to every app" | Depends on I/O size, QD, latency, read/write mix, ECS, and pattern |
| "High IOPS automatically means high throughput" | Throughput ≈ IOPS × I/O size, with independent caps |
| "Good average latency is enough" | p95/p99 can cause timeouts across multi-step requests |
| "Adding another disk doubles speed" | Can be bounded by ECS aggregate I/O limits or unsharded app I/O |
| "Adding vCPU/RAM infinitely scales disk I/O" | ECS has distinct I/O limits varying by family and size |
| "Upgrading ESSD PL solves every problem" | Useless if the limit is ECS, network, DB logic, or NAS |
| "NAS and ESSD share the same IOPS measurement mechanics" | NAS is subject to network, metadata, NFS, and service limits |
| "Fast `fio` means fast database" | Query plans, WAL, locks, caches, and transactions shape real DB load |
| "Identical throughput means identical latency" | QD, concurrency, and tail latency can differ completely |
| "Snapshots are instant database-consistent backups" | Requires application coordination and restore testing |
| "OSS can replace POSIX cloud disks for all software" | Object semantics differ from block/file filesystems |
| "Burst performance is continuous and free" | Bursting has conditions, quotas, and product-specific billing |

## 23. Pre-Production Operations Checklist

- [ ] Workload I/O characterized: random/sequential, block size, read/write mix, and concurrency.
- [ ] **IOPS, throughput, average, and p95/p99 latency** measured consistently.
- [ ] Cloud disk/NAS category, capacity, PL, and provisioned/burst settings identified.
- [ ] **Per-disk** and **per-ECS-instance** IOPS/throughput limits verified.
- [ ] Verified whether disk throughput/IOPS is **baseline or burst**, along with associated costs.
- [ ] NAS path verified: mount target, NFS version, ENI/network limits, metadata, and retransmits.
- [ ] Filesystem, caching, database settings, CPU, memory, and queue depth measured.
- [ ] Benchmarks run on **safe test files**, never on raw devices holding data.
- [ ] Checked whether multiple disks jointly hit the ECS aggregate ceiling.
- [ ] Disk free space, inodes, snapshots, backups, and restore procedures verified.
- [ ] Appropriate SG/RAM/encryption configured for storage and applications.
- [ ] Full cost calculated: ECS + disk + NAS + snapshots + network + monitoring.
- [ ] SLOs/latency and rollback verified after disk/instance type changes.
- [ ] Dashboards/alerts set up for saturation, capacity, tail latency, and I/O errors.
- [ ] Owner, config version, and next performance review date recorded.

## 24. References and How to Verify Official Specifications

When deploying on Alibaba Cloud, cross-check the **current documentation** for the following areas:

1. **Elastic Compute Service (ECS) — Instance families / instance type specifications:** vCPU, RAM, disk IOPS, disk bandwidth, network bandwidth, disk/ENI counts, per-instance quotas.
2. **Elastic Block Storage (EBS) — Cloud disk categories / ESSD performance:** ESSD characteristics, performance levels, baseline IOPS, throughput, capacity-performance relations by disk type.
3. **ESSD AutoPL — Baseline, provisioned IOPS, and burst:** configuring performance, limits, and separate billing.
4. **ECS — Storage I/O performance:** cloud disk I/O limits by instance family/size, especially with multiple attached disks.
5. **ECS — Network and storage bandwidth configuration:** bandwidth-sharing adjustment options on eligible instance types.
6. **Apsara File Storage NAS — Performance / file system types:** throughput, latency, metadata, and mount conditions; review specific features of the NAS type used.
7. **NAS — NFS mount best practices and troubleshooting:** mount options, network paths, retransmissions, concurrent clients, and access permissions.
8. **CloudMonitor — ECS/EBS/NAS metrics:** metric names, units, granularity, and alerting mechanisms.
9. **Snapshots, Backup, and Data Security:** consistency, encryption, lifecycle, and restore testing.
10. **Pricing Calculator and Billing:** cloud disk unit rates by capacity/PL/provisioned, NAS tiers, snapshots, ECS, and network by region.

Starting documentation portal: **https://www.alibabacloud.com/help/**. Select the exact product, region, and resource type rather than copying specs from another family. Illustrative values in this lesson are **not SLAs or guaranteed purchase specs**.

**Conclusion:** Storage performance is the product of the entire chain **application → filesystem/OS → ECS instance limits → cloud disk**, or **application → NFS/client/network → NAS**. IOPS measures operation rate, throughput measures data transfer rate, and latency measures completion time; they are related but not interchangeable. When selecting ESSD, NAS, and ECS, scale resources only after isolating the true bottleneck, test safely, preserve p99 latency headroom, and manage both reliability and cost.
