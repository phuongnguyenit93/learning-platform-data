# HDDs, SSDs, and Differences in Latency, Random Access, and Lifespan

When opening an application, booting an operating system, or querying a database, the CPU is not always the component that determines speed. Programs often have to wait for data to be read from storage devices. If data is scattered across many locations, the time required to locate and retrieve it can matter more than the maximum transfer rate printed on the product box.

Two common types of storage devices are **HDDs (Hard Disk Drives)** and **SSDs (Solid State Drives)**. HDDs store data on spinning magnetic platters and use mechanical read/write heads. SSDs store data in NAND flash memory, with no spinning platters or mechanical heads. These structural differences lead to major differences in latency, random-access performance, how data is written, and wear characteristics.

This lesson places both devices in the context of a computer system: data is stored persistently on the device, the operating system and filesystem organize access, and the CPU/RAM/cache determine which data needs to be read and when I/O must be waited on. Understanding these metrics accurately helps in selecting devices for a given workload and diagnosing performance and reliability issues.

## Learning Objectives

After this lesson, you will be able to:

- Explain the basic structure and read/write mechanisms of HDDs and SSDs.
- Distinguish between latency, IOPS, throughput, and application-level response time.
- Explain why random access is usually unfavorable for HDDs and why SSDs handle this access pattern better.
- Describe NAND, FTL, garbage collection, TRIM, and write amplification mechanisms in SSDs.
- Understand device lifespan, TBW, DWPD, and factors affecting endurance.
- Distinguish between SATA, NVMe, PCIe, and M.2 to avoid confusing interfaces with form factors.
- Propose ways to measure, select, and operate HDDs/SSDs suited to a specific workload.

## 1. Where Does Persistent Storage Sit in the System?

**Persistent storage** retains data across reboots and power loss under normal operating conditions. HDDs and SSDs are secondary storage devices commonly used to hold the operating system, applications, documents, images, videos, databases, and backups.

We can distinguish three common layers:

| Layer | Role | Characteristics |
| --- | --- | --- |
| **CPU registers and caches** | Hold operands, instructions, and data currently needed by the CPU | Very fast, small capacity, not a place for long-term file storage |
| **RAM** | Holds code and data of running processes | Faster access than storage devices; typically loses contents on power loss |
| **HDD/SSD** | Stores data and files long term | Large capacity, data persists across reboots; access is typically slower than RAM |

A file read operation typically passes through multiple layers: the application calls a read API, the operating system checks the *page cache*, and if the data is not already present, the request is passed down to the driver and storage device. Therefore, not every application file read produces a physical access to the HDD/SSD.

```text
Application
   │  read()/I/O API
   ▼
Operating system and filesystem
   │
   ├── Data in page cache? ── Yes ──> Return data from RAM
   │
   └── Not present
          │
          ▼
       Driver / controller
          │
          ▼
       HDD or SSD
          │
          ▼
       Data loaded into RAM
          │
          ▼
       Application continues
```

This is a high-level flow. DMA, I/O queues, device caches, and asynchronous mechanisms can make the actual path more complex. The key point is that **the time observed by the application is not necessarily equal to the time the device takes to execute a single read command**.

## 2. How Does an HDD Work?

### 2.1. Mechanical Structure

An HDD stores data by changing the magnetic state on the surface of spinning disks (*platters*). The platters rotate around a spindle at a specified speed, usually expressed in revolutions per minute (RPM). Read/write heads mounted on an actuator assembly move to the region containing the data.

Main components:

- **Platter:** rigid disk coated with magnetic material where data is recorded.
- **Spindle motor:** motor that spins the platters.
- **Read/write head:** head that reads/writes data on the platter surface.
- **Actuator arm:** arm that moves the read/write head to the target position.
- **Controller and cache:** controls the device, schedules commands, and may buffer data.

Data is organized into magnetic regions, typically managed by the system and firmware in terms of sectors and logical block addresses (LBAs). Applications usually do not need to know the physical location of a sector; they request reads/writes to a range of logical blocks, and the HDD controller handles internal positioning.

### 2.2. Why Does an HDD Have High Random-Access Latency?

To read a block of data, an HDD typically needs to perform these steps:

1. Move the read head to the track/region containing the data.
2. Wait for the platter to rotate so the target sector passes under the read head.
3. Read the data as the head passes over that region.
4. Transfer the data over the interface to the system.

Two notable time components:

- **Seek time:** time to move the read head to the desired track.
- **Rotational latency:** time spent waiting for the target sector to rotate into position under the read head.

If the disk spins at \(R\) revolutions per minute, the time for one full revolution is \(60/R\) seconds. Assuming requests are uniformly distributed by angular position, the average rotational latency is approximately half a revolution:

\[
T_{\text{rotation, avg}} \approx \frac{60}{2R}\ \text{seconds}
\]

For example, with a 7,200 RPM HDD:

\[
T_{\text{rotation, avg}} \approx \frac{60}{2 \times 7200}
= 0.00417\ \text{seconds}
= 4.17\ \text{ms}
\]

This figure is only the **average rotational latency**, excluding seek time, data transfer, command queuing, firmware, and OS processing overhead. Seek time varies depending on the distance the head must travel and the device design. Therefore, a small random read request can take several milliseconds even when retrieving only a few kilobytes.

### 2.3. Sequential and Random Access

- **Sequential access:** blocks are read/written contiguously or close together. Once the head reaches the right region, the device can read large amounts of data continuously without seeking again for each block.
- **Random access:** requests are located at many non-contiguous positions. The head must move and wait for rotation repeatedly.

```text
Data on a disk region (illustrated in block order):

Sequential: [01][02][03][04][05][06][07][08]
               └────── continuous reading ──────>

Random:     [01][02][03][04][05][06][07][08]
              ↑           ↑     ↑        ↑
            req 1       req 2  ...     req 4
            (multiple mechanical positioning operations)
```

Examples:

- Playing a large video file typically reads data regions in order, so an HDD can achieve good sequential throughput.
- Booting an operating system or opening multiple applications can generate many small read requests across different files; the HDD must reposition continuously, and accumulated latency becomes noticeable.
- Databases with indexes and queries accessing scattered pages can generate random workloads, especially when the dataset does not fit in RAM.

HDDs have caches, firmware can reorder some requests to reduce head movement, and real-world workloads may exhibit locality. However, mechanical operation still imposes significant limits on random access.

## 3. How Does an SSD Work?

### 3.1. NAND Flash Memory

SSDs use NAND flash memory chips to store bits in semiconductor cells. Without spinning platters or moving read heads, SSDs avoid the seek time and rotational latency of HDDs.

NAND is typically organized into the following units:

- **Cell:** element that stores bits.
- **Page:** unit typically used to read or program (write) data.
- **Erase block:** group of multiple pages; the unit of erasure.
- **Die, plane, channel:** internal components enabling the controller to access multiple memory regions in parallel.

Page and erase block sizes vary by NAND generation and manufacturer. An important property is that **NAND cannot arbitrarily overwrite an already-written page like RAM**. Programming pages and erasing blocks follow specific rules; erasure must typically be performed at the block level across many pages.

### 3.2. Why Is an FTL Needed?

Applications and operating systems typically request reads/writes by logical block address (LBA), as if the device were a range of overwritable blocks. Because NAND has different write/erase characteristics, an SSD needs a translation layer called the **Flash Translation Layer (FTL)** to map logical addresses to physical locations on NAND.

The FTL and SSD controller perform many tasks:

- Maintain the mapping table between LBAs and physical pages.
- Write new data into free pages.
- Mark old data copies as invalid when an LBA is updated.
- Collect valid data and erase blocks for reuse.
- Distribute write/erase operations across blocks to reduce localized wear (*wear leveling*).
- Manage bad cells, spare capacity, and error correction via ECC.

A single logical data update may cause the SSD to write data to a different page and then update the mapping table. The old page becomes invalid data, but it cannot be erased individually; it is only reclaimed when the block containing it goes through an erase cycle.

### 3.3. Garbage Collection and TRIM

**Garbage collection (GC)** is the process by which an SSD reclaims blocks containing both valid pages and no-longer-needed pages. The controller can:

1. Select a block containing invalid data.
2. Copy the remaining valid pages to another block.
3. Erase the old block to free up pages for subsequent writes.

GC consumes internal resources and can increase write latency at certain times, especially when the drive is nearly full or must process large amounts of valid data.

**TRIM** is a command/notification from the operating system informing the device which logical blocks have been freed, such as after file deletion. The SSD can use this information to know that data at those LBAs no longer needs to be retained, helping GC and free-space management work more efficiently.

TRIM does not mean every data bit is immediately erased the instant a user deletes a file. Filesystems, controllers, firmware, and secure data erasure mechanisms each have their own rules. If sensitive data must be securely erased, a supported and verified method for the specific device type must be used.

### 3.4. Wear Leveling and Write Amplification

NAND has a finite number of program/erase cycles. If one group of blocks is repeatedly written and erased while other blocks are rarely used, wear becomes uneven. **Wear leveling** distributes write/erase activity to make better use of the NAND's overall lifespan.

Another concept is **write amplification (WA)** — the write amplification factor. It describes the ratio of data actually written to NAND relative to the amount of data the host requested to write:

\[
WA = \frac{\text{Bytes written to NAND}}{\text{Bytes requested by host}}
\]

For example, an application writes 10 GB of data, but due to moving valid pages and GC, the SSD has to program a total of 15 GB to NAND. Here WA is approximately 1.5. This is an illustrative example; WA varies with drive fullness, workload type, over-provisioning, firmware, and measurement methodology.

Large sequential batch writes are generally more favorable than certain small, scattered, continuously synchronous write patterns. However, WA cannot be inferred solely from a workload's name; the controller and how the application writes also have an impact.

## 4. Latency, IOPS, and Throughput: Reading Performance Metrics Correctly

A storage device cannot be evaluated by a single "speed" number. Three commonly used metrics answer different questions.

### 4.1. Latency

**Latency** is the time from when an I/O request is issued until a response is received at the chosen measurement point. Latency is usually measured in microseconds (µs) or milliseconds (ms).

- 1 ms = 1,000 µs.
- 1 second = 1,000 ms = 1,000,000 µs.

For interactive workloads, latency directly affects user-perceived responsiveness. One should observe not only the average but also percentiles:

- **p50:** 50% of requests complete within no more than this value.
- **p95:** 95% of requests complete within no more than this value.
- **p99:** 99% of requests complete within no more than this value.

If p50 is low but p99 is very high, most requests are fast while a small fraction experience significant delays. GC, queuing, background load, or errors can contribute to high latency tails.

Latency measured at the device can differ from latency measured at the application. The application also incurs system call overhead, CPU scheduling, locking, page cache, data processing, and waiting behind other requests.

### 4.2. IOPS

**IOPS (Input/Output Operations Per Second)** is the number of I/O read/write operations completed per second. IOPS depends on block size, read/write ratio, concurrency level, queue depth, and test conditions.

Examples:

- 100,000 IOPS with 4 KiB blocks corresponds to a theoretical data rate of about 390.6 MiB/s if every operation transfers a full 4 KiB.
- The same 100,000 IOPS with 64 KiB blocks corresponds to a much larger data volume, provided the device and workload can sustain that rate.

Therefore, an IOPS figure lacks full meaning without block size and workload type. A device with high IOPS on small random reads does not necessarily achieve the highest throughput on large sequential writes.

### 4.3. Throughput

**Throughput** is the amount of data transferred per unit of time, typically expressed in MB/s or GB/s. Throughput matters for copying large files, video editing, backups, and streaming data processing.

When a single request spans many contiguous blocks, positioning overhead is amortized over a larger amount of data. This is why an HDD can achieve hundreds of MB/s in sequential throughput even though its random-access latency remains in the millisecond range.

### 4.4. Queue Depth and Concurrency

**Queue depth (QD)** is the number of I/O requests pending or in flight in the system at a given time as defined by the measurement. Devices can exploit multiple concurrent requests to increase throughput.

- Low QD is usually closer to the behavior of an application sending one request at a time and waiting for a response.
- High QD can help an SSD utilize multiple channels/dies and controller queues, but can also increase latency due to queuing wait times.
- HDDs can reorder some requests to reduce head movement, yet random requests remain mechanically constrained.

A system with high IOPS at QD 32 will not necessarily feel more responsive to an application that only issues one request at a time. Always compare benchmarks against the application's actual concurrency.

### 4.5. Qualitative Comparison of HDDs and SSDs

| Metric/Characteristic | HDD | SSD |
| --- | --- | --- |
| **Random latency** | Typically in milliseconds due to seek and rotational latency | Typically much lower, often microseconds to sub-millisecond depending on device and workload |
| **Random IOPS** | Lower, constrained by mechanical components | Significantly higher due to no moving parts and parallelism |
| **Sequential throughput** | Can be good, suitable for large data streams | Usually high; depends on NAND, controller, interface, and device state |
| **p99 latency** | Can spike when heads must move frequently or queues grow long | Can spike due to GC, sustained writes, heat, queuing, or background load |
| **Noise/vibration** | Has mechanical motion; can emit noise and vibration | No spinning platters; quieter operation |
| **Shock resistance while operating** | Sensitive to mechanical shock | No head/platter assembly, though still vulnerable to electrical surges, heat, or component failure |
| **Data writes** | Magnetic recording; regions can be rewritten per device mechanics | NAND must follow page-program/block-erase rules; controller manages FTL and wear |
| **Capacity/cost** | Often holds a cost-per-TB advantage at high capacities | Usually more expensive per TB, trading off for better latency and IOPS |
| **Wear characteristics** | Has mechanical parts and its own wear/lifespan mechanisms | NAND has finite write/erase cycle limits; controller manages wear leveling and spare blocks |

These descriptions represent general trends, not guarantees for every model. Enterprise HDDs, high-capacity HDDs, budget SATA SSDs, and high-performance NVMe SSDs have very different specifications.

## 5. Why Are SSDs Typically Faster for Random Access?

Let us compare a 4 KiB read request at a random location.

**With an HDD:**

1. The read head may have to move to another track.
2. The platter may have to rotate part of a revolution until the sector sits under the head.
3. Only then can the data block be read and transferred back to the system.

Seek time and rotational latency can be far larger than the time needed to transfer 4 KiB. With hundreds of small requests at scattered locations, repeated positioning overhead dominates total time.

**With an SSD:**

1. The controller receives the LBA and looks up the FTL mapping table.
2. NAND is accessed by page; the controller can distribute requests across multiple dies/channels.
3. Data is read and sent over the interface to the system.

SSDs still incur NAND read latency, controller processing, ECC, queuing, and data transfer overhead; an SSD is not RAM. However, because there is no mechanical seek or rotational wait, random access is usually markedly faster.

This is particularly beneficial for:

- Booting the operating system and loading application libraries.
- Databases reading many small pages via indexes.
- Virtual machines performing many random read/write operations.
- Development environments with many small files and metadata operations.
- Systems where many processes issue I/O requests concurrently.

If data is already in RAM/page cache, the difference between an HDD and an SSD may not show up for that read operation. Thus, upgrading to an SSD can dramatically improve boot times and application launches, but will not necessarily speed up pure computation residing entirely in CPU/RAM.

## 6. Lifespan and Endurance of HDDs and SSDs

### 6.1. HDDs: Mechanical Wear and Environment

HDDs contain a spindle motor, bearings, head actuator assembly, and precision mechanical parts. Factors affecting lifespan include:

- Operating hours, start/stop counts, and head load/unload cycles.
- Vibration, physical shock, temperature, and power quality.
- Magnetic surface defects, mechanical failures, or electronics faults.
- Manufacturing quality, device age, and operating conditions.

There is no universal operating-hour threshold guaranteed to cause HDD failure. Two drives of the same model with the same runtime can be in different condition. Power-on hours, start/stop counts, and SMART attributes are useful monitoring data, but they do not predict the exact day a device will fail.

### 6.2. SSDs: NAND Write/Erase Limits

Each NAND cell can endure only a finite number of program/erase cycles before its ability to retain and distinguish charge states degrades. The controller uses ECC, spare blocks, and wear leveling to maintain operation within design limits.

Common NAND types:

| Cell Type | Bits per Cell | General Trend |
| --- | ---: | --- |
| **SLC** | 1 | Fewer voltage levels to distinguish; typically better endurance and write performance, high cost per bit |
| **MLC** | 2 | Higher density than SLC; characteristics vary by generation and product |
| **TLC** | 3 | High density; widespread in consumer and enterprise SSDs |
| **QLC** | 4 | Higher density than TLC; typically lower write endurance and requires more careful write performance management |

These are general trends based on the number of state levels to distinguish, not an absolute ranking for every product. The controller, NAND type, manufacturing process, ECC, over-provisioning capacity, and workload strongly influence the final outcome.

TLC/QLC SSDs may use a portion of NAND operating as an **SLC cache** to accelerate short-term writes. When continuous writes exceed the cache region or the drive must fold data into high-density storage, write speeds can drop. Consequently, advertised burst write speeds are not necessarily sustained write speeds when writing hundreds of gigabytes.

### 6.3. TBW and DWPD

SSD manufacturers typically publish metrics relating to the amount of data written within the warranty period:

- **TBW (Terabytes Written):** total amount of host-written data the device is rated/warranted for under published conditions.
- **DWPD (Drive Writes Per Day):** number of times the entire drive capacity can be written per day over the specified warranty period.

For example, a 1 TB SSD rated at 0.3 DWPD over 5 years:

\[
TBW \approx 1\ TB \times 0.3 \times 365 \times 5
= 547.5\ TB
\]

This is an illustrative conversion; actual manufacturer warranty ratings may be rounded or defined differently. Always read the manufacturer's terms and TB/TiB capacity definitions.

If a 1 TB drive has a 600 TB TBW rating, that does not mean it will definitely fail right at 600 TB written, nor that it is guaranteed safe before that threshold under all conditions. TBW is a **rated/warranty specification under published conditions**, not an exact countdown clock to failure. SSDs can also suffer controller, firmware, or other component failures before reaching their rated write limit.

To estimate actual write rate:

\[
\text{Estimated DWPD} =
\frac{\text{Host TB written per day}}{\text{SSD capacity}}
\]

For instance, writing 100 GB/day to a 1 TB drive corresponds to roughly 0.1 DWPD using decimal calculation. Use host-write counters from device monitoring tools when available and compare against the specifications for the exact model.

### 6.4. What SMART Can and Cannot Tell You

HDDs and SSDs typically expose health information via **SMART** (Self-Monitoring, Analysis and Reporting Technology) or equivalent management logs. Available data may include:

- Temperature and power-on hours.
- Remapped sector counts or uncorrectable errors (device-dependent).
- Power cycle counts and operating time.
- For SSDs: total data written, estimated percentage of life used, media error counts, and unsafe shutdown counts.

Attribute names, units, and interpretations vary by manufacturer. Do not compare raw SMART numbers directly across vendors or assume a device is guaranteed healthy simply because overall status reports "OK." Tracking trends and error alerts is more valuable than a single isolated reading.

### 6.5. Are SSDs More Durable Than HDDs?

The answer depends on how "durable" is defined:

- SSDs lack read/write heads and spinning platters, avoiding certain mechanical risks, especially in mobile devices.
- SSDs have NAND wear limits as well as risks from controller, firmware, thermal, and power issues.
- HDDs do not have NAND write/erase cycle limits, but have mechanical parts that can wear out or fail.
- Both can fail suddenly, corrupt data, or become inaccessible.

In addition, long-term unpowered data retention is a separate concern from write endurance. NAND retention characteristics depend on cell type, wear level, temperature, and storage conditions. An aged SSD should not be used as the sole medium for archiving important data long-term without verification and backups.

**Practical takeaway:** choose devices based on workload, environmental conditions, and redundancy policies; never treat either an HDD or an SSD as infallible.

## 7. Interfaces and Form Factors: SATA, NVMe, PCIe, M.2

These terms are often confused:

| Term | Nature | Examples |
| --- | --- | --- |
| **SATA** | Storage interface, commonly paired with the AHCI protocol on PCs | SATA HDD, 2.5-inch SATA SSD |
| **NVMe** | Storage access protocol designed for non-volatile memory, using queues and mechanisms suited to SSDs | NVMe SSD |
| **PCIe** | High-speed interconnect linking devices to the system | NVMe SSD using PCIe x4 |
| **M.2** | Form factor/connector and module layout standard | An M.2 module can be SATA or PCIe/NVMe depending on design |

An M.2 SSD is not automatically NVMe. There are M.2 SSDs that use SATA; you must check the motherboard and drive specifications to see which types the slot supports. Likewise, NVMe is a protocol, while PCIe is the common transport link for NVMe. Do not call every M.2 SSD a "PCIe SSD" without checking the model.

SATA SSDs still offer a massive improvement over HDDs for random access. NVMe SSDs generally provide higher bandwidth and greater concurrency, though real-world gains depend on the workload and limits from CPU, software, thermals, and free space.

## 8. Choosing HDD or SSD by Workload

There is no single best choice for every scenario. Start from the access pattern and operational goals.

| Requirement | Typical Suitable Choice | Reason |
| --- | --- | --- |
| OS, applications, development environments | SSD | Many small random reads; low latency improves responsiveness |
| Databases with many random queries | SSD, considering appropriate endurance and latency | IOPS and latency affect response time; write endurance must be checked |
| Video, photos, or large sequential reads, high capacity | HDD or SSD depending on requirements | HDDs can save cost/TB; SSDs help if high throughput/low latency is needed |
| Cold storage or large rarely accessed archives | HDD can be suitable, combined with multiple copies | Cost/TB is usually lower; requires environmental management and readability checks |
| Frequently moved laptops | SSD | No spinning platter/mechanical head assembly |
| Continuous logging, transactional databases | Endurance-rated SSD or dedicated storage system | Must account for write volume, p99 latency, power-loss protection, and warranty |
| Virtualization hosts with many concurrent VMs | SSD/NVMe usually beneficial | Many concurrent random I/O streams; must consider queue depth, QoS, and tail latency |

Examples for choosing devices in two scenarios:

**Scenario A – Personal computer boots slowly**

The machine uses an HDD, CPU is not heavily loaded, yet opening apps takes a long time. The OS frequently reads many small files and metadata. Moving the OS and applications to an SSD can reduce random positioning wait times. If insufficient RAM forces heavy swapping, upgrading to an SSD can make it less painful than an HDD, though the root fix may still be adding RAM.

**Scenario B – Video storage server**

The server primarily stores large files totaling tens of terabytes, with mostly sequential read requests. HDDs can meet cost and aggregate throughput goals if designed with enough drives, networking, and appropriate caching. SSDs can be used for metadata, indexes, or latency-sensitive data. Concurrent user count and availability requirements must be weighed before deciding.

## 9. Measuring Storage Performance Fairly

A benchmark result is meaningful only when the test methodology is clearly documented. Before comparing, record:

1. **Operation type:** read, write, or mixed; sequential or random.
2. **Block size:** 4 KiB, 16 KiB, 128 KiB, or other sizes.
3. **Concurrency:** number of threads and queue depth.
4. **Duration and data size:** short tests may measure only cache; long tests can hit sustained write limits and GC.
5. **Device state:** fullness, temperature, TRIM, cache, background load, and preconditioning/rest time.
6. **Measurement point:** measured at the application, OS, or device level.
7. **Latency distribution:** report p50/p95/p99 alongside IOPS and throughput where appropriate.

### 9.1. Tests That Should Be Separated

| Test | Target | Metrics to Observe |
| --- | --- | --- |
| Large-block sequential read | Large file copying, data streaming | MB/s or GB/s |
| Sustained sequential write | Video recording, backups, data ingest | Stability over time, p95/p99, temperature |
| 4 KiB random read | Loading small pages, metadata, some DB workloads | IOPS and latency |
| 4 KiB random write | Logging, data page updates | IOPS, latency, write endurance |
| Mixed read/write | Realistic server workloads | Throughput, percentile latency, stability |

Some SSDs exhibit very high write speeds briefly due to caching. Once the cache fills, speed can drop to direct-to-NAND levels. Thus, extended benchmarks are usually more informative when real workloads write continuously.

### 9.2. Avoiding Misleading Benchmark Conclusions

- Do not compare 4 KiB random read IOPS at QD 1 of drive A against QD 32 of drive B and conclude which is faster for an application.
- Do not compare the burst speed of an empty SSD against the sustained write speed of a full drive undergoing GC.
- Do not measure while the page cache holds the entire dataset and mistake it for device speed.
- Do not run destructive write benchmarks directly on devices holding important data.
- Do not treat peak sequential throughput as representative of random-access latency.

On Linux, tools like `fio` can generate controlled I/O workloads; `iostat` helps observe device activity; `smartctl` and vendor utilities can read device health. On Windows, Performance Monitor and vendor management/monitoring tools are available. Read tool documentation carefully and use dedicated test files; write benchmark parameters can alter target data.

## 10. Operations and Data Protection

High performance cannot replace reliability. A sound storage system combines appropriate hardware, monitoring, backups, and recovery procedures.

### 10.1. Leave Free Space and Monitor Write Load

A nearly full SSD may have fewer free pages for new writes, forcing GC to relocate more valid data. Spare capacity (*over-provisioning*) gives the controller room to manage writes, though the optimal amount depends on workload and product. There is no single free-space percentage right for every SSD; follow manufacturer recommendations and monitor performance as the drive fills.

For very write-heavy workloads, estimate daily host writes, compare against DWPD/TBW, and select drives with appropriate endurance. Do not optimize cost by ignoring data protection requirements or pushing consumer drives far beyond their rated write workloads without evaluation.

### 10.2. Temperature, Power, and Power Loss

High-performance NVMe SSDs can throttle when hot (*thermal throttling*). HDDs also need to operate within specified temperature ranges. Systems require proper airflow and stable power.

For devices/applications requiring data protection during power loss, check whether the device has **power-loss protection (PLP)** and whether the system issues flushes properly. An SSD with a volatile write cache without adequate protection can lose pending writes when power is cut. PLP, firmware, controller, and system design jointly determine protection capability.

### 10.3. Flush, fsync, and Write Durability

An application may call `write` while data still resides in OS or device caches. If business requirements demand that data be pushed to persistent storage, the application/filesystem must use an appropriate synchronization mechanism such as `fsync` on Unix platforms or an equivalent API, and the device must honor flush commitments properly.

This is especially critical for databases and transaction logs. A "write call returned success" does not always mean data safely resides on physical storage media after a power failure. Understand the semantics of the APIs, device caches, controllers, and system configuration.

### 10.4. RAID Does Not Replace Backups

RAID can improve drive fault tolerance or throughput depending on configuration, but it does not protect against accidental deletion, ransomware encryption, application bugs, fire, or loss of the entire server. **Backups** require independent copies and tested restore procedures.

A common guideline is 3-2-1: keep at least three copies of data, on two different media types or systems, with one copy offsite. Implementation must match the criticality and cost of the data. A backup is only valuable when verified to be restorable.

## 11. Case Analysis Scenarios

### Scenario 1: An SSD Has High Advertised Read Speeds, Yet the App Feels Slow

**Observation:** sequential benchmarks show multiple GB/s, yet opening the application still takes several seconds.

**Analysis:**

- The application may be reading thousands of small files rather than one large file.
- Per-operation latency, access count, cache hits/misses, and process startup can matter more than peak throughput.
- The CPU may spend time decompressing, verifying signatures, compiling, or loading libraries.
- The drive may be overheating, nearly full, or experiencing background load.

**How to check:** measure actual I/O times, observe IOPS/latency and CPU; separate device read time from post-read processing time.

### Scenario 2: An HDD Has Good Throughput, Yet Database Queries Are Slow

**Observation:** reading large files achieves high speeds, yet keyed queries remain slow.

**Analysis:** queries may be reading small pages at scattered locations. Repeated seek and rotational latency make wait times large. Hundreds of MB/s of sequential read speed does not eliminate positioning overhead for many small reads.

**How to check:** inspect I/O sizes and patterns, cache hit rates, random access counts, and p95/p99 latency; consider SSDs for frequently accessed data/indexes.

### Scenario 3: An SSD Writes Fast Initially, Then Slows Sharply

**Observation:** copying a large file starts fast, then speed drops after a period of time.

**Possible analysis:** the SLC cache is exhausted; GC must free blocks; the device is hot and throttling; the drive is nearly full or the workload has high write amplification.

**How to check:** monitor speed over time, temperature, free space, and device status; check sustained write characteristics for the exact model. Do not conclude a drive is failing solely from this slowdown.

### Scenario 4: An SSD Reports Healthy, Yet Data Cannot Be Read

**Observation:** overall status tools report healthy, yet some files are corrupted.

**Analysis:** SMART is a monitoring source, not a certification that every byte is readable. Errors can lie in the filesystem, cables/interface, power, firmware, controller, or data regions. Devices can fail suddenly.

**How to handle:** stop unnecessary writes, preserve current state if recovery is needed, collect logs, and restore from verified backups. Never rely on a single SMART status to skip backups.

## 12. Self-Check Exercises

### Exercise 1: Calculating Average Rotational Latency

An HDD spins at 5,400 RPM. Assuming requests arrive at random angular positions, estimate the average rotational latency.

**Hint:** use half the time of one revolution:

\[
T_{\text{avg}} = \frac{60}{2 \times 5400}\ \text{seconds}
\approx 5.56\ \text{ms}
\]

This is not total read latency because seek time, data transfer, and queuing still remain.

### Exercise 2: Distinguishing IOPS and Throughput

A device performs 50,000 IOPS with 8 KiB blocks. Approximately what theoretical data throughput in MiB/s does this represent if every I/O transfers a full block?

**Hint:**

\[
50,000 \times 8,192\ \text{bytes}
= 409,600,000\ \text{bytes/s}
\approx 390.6\ \text{MiB/s}
\]

This is a conversion from IOPS and block size, before accounting for overhead and practical limits.

### Exercise 3: Which Workload Needs an SSD?

A computer runs two tasks: (a) playing a large video file sequentially; (b) launching multiple applications simultaneously, each reading hundreds of small files. Which task typically shows a clearer SSD advantage and why?

**Hint:** (b) typically benefits noticeably because many small random reads suffer seek and rotational latency on an HDD. (a) is sequential reading, which an HDD can handle if throughput is sufficient.

### Exercise 4: Calculating DWPD

A 2 TB SSD is rated at 1 DWPD. Under a simple calculation, how many TB of equivalent host writes is that over 5 years?

**Hint:**

\[
2\ TB \times 1 \times 365 \times 5 = 3,650\ TB
\]

This is a rating conversion, not a guarantee that the drive will only fail after exactly this write volume.

### Exercise 5: Why Is TRIM Helpful?

A user deletes 200 GB of data on an SSD. Why can TRIM help subsequent write performance?

**Hint:** TRIM informs the SSD that the corresponding LBAs no longer hold data that needs to be retained. The controller can reclaim the associated pages during GC, freeing up blocks/pages. TRIM does not necessarily physically erase immediately.

### Exercise 6: Choosing a Drive for a Log Server

A server continuously writes 500 GB/day to logs, requires consistent latency, and data must survive power loss. What criteria should be evaluated beyond peak sequential speed?

**Hint:** calculate DWPD/TBW for capacity and warranty period, examine sustained write and p99 latency, PLP, flush behavior, thermals, warranty, fault tolerance, backups, and how the application performs synchronous writes.

## 13. Core Terminology

| Term | Meaning |
| --- | --- |
| **HDD** | Magnetic storage device with spinning platters and mechanical read/write heads |
| **SSD** | Solid-state storage device, typically using NAND flash |
| **Seek time** | Time for an HDD read head to move to the target region |
| **Rotational latency** | Time spent waiting for the sector to rotate under the read head |
| **Sequential / random I/O** | Accessing contiguous blocks / accessing non-contiguous locations |
| **Latency** | Response time for a request at a defined measurement point |
| **IOPS** | Number of I/O operations completed per second |
| **Throughput** | Amount of data transferred per unit of time |
| **Queue depth** | Number of I/O requests pending/in flight concurrently |
| **NAND page / erase block** | Typical read/write unit / erase unit in NAND flash |
| **FTL** | Layer translating logical addresses to physical NAND locations |
| **Garbage collection** | Collecting valid pages and erasing blocks for reuse |
| **TRIM** | Notification from OS reporting logical blocks no longer in use |
| **Wear leveling** | Distributing write/erase activity to avoid concentrated wear |
| **Write amplification** | Ratio of bytes written to NAND versus bytes requested by the host |
| **TBW / DWPD** | Rated total bytes written / drive writes per day |
| **SATA / NVMe / PCIe / M.2** | Interface / protocol / interconnect / module form factor and connector standard |
| **PLP** | Mechanism protecting in-flight writes when power is lost |

When evaluating a storage device, start with the question **what does the workload actually do**: reads or writes, sequential or random, large or small blocks, few or many concurrent requests, and does data need immediate persistent confirmation? HDDs hold a cost-per-TB advantage and can serve large-capacity, sequential workloads well. SSDs typically excel in latency and IOPS, especially for random access; in return, endurance, GC, thermals, and write conditions require attention. The right choice must be paired with real-world measurement, health monitoring, and verified backups.
