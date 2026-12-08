# Reading Device Statistics, I/O Latency, and Filesystem Capacity

## 1. Why Observe I/O and Storage Capacity?

A server can be slow even when CPU is not busy and RAM is still available. An application may be stalled waiting to read a block from disk, waiting to flush logs to a device, or waiting for the filesystem to allocate more blocks. When storage capacity nears exhaustion, file creation, data writes, and metadata updates can fail as well.

To diagnose accurately, observe at least three groups of signals:

- **Device activity**: read/write operation counts, data transfer rates, queue depth, and block device busyness.
- **I/O latency**: how long a read or write request waits and takes to complete.
- **Filesystem capacity**: blocks, inodes, quotas, and space truly available for allocation.

These three groups are related but do not replace one another. A device can show high throughput while latency stays high due to queuing; a filesystem can report many free bytes yet run out of inodes; a block device can still have capacity while the filesystem on top is full.

This topic belongs to the System Observability chapter of Computer Science System Foundations. It connects operating systems, storage devices, filesystems, containers, and application performance to help interpret metrics in context, locate bottlenecks, and avoid premature conclusions from a single number.

## 2. I/O Path Model

A file read or write typically passes through several layers before reaching a device:

~~~mermaid
flowchart TD
    A["Application: read / write / fsync"] --> B["Libraries and system calls"]
    B --> C["Page cache / filesystem"]
    C --> D["Block layer and I/O scheduler"]
    D --> E["Driver and controller"]
    E --> F["Device: SSD / HDD / SAN / virtual disk"]
    F --> G["Storage media"]
    C <--> H["RAM"]
~~~

Not every read hits the device. If data sits in the page cache, the kernel can serve it from RAM. Writes can also be buffered in the page cache and written back to the device later. Consequently, block device statistics do not reflect every I/O call an application makes.

A single write can be observed at several points:

1. The application passes data into the kernel.
2. The kernel marks page cache pages dirty.
3. The filesystem creates or updates metadata.
4. The block layer dispatches requests to the device.
5. The device completes requests according to its storage contract.

When reading metrics, know which layer you are observing. For instance, bytes written by the application can differ from bytes sent to the block device due to buffering, batching, metadata, journaling, compression, or write amplification.

## 3. Basic Block Device Metrics

### 3.1. IOPS

**IOPS (Input/Output Operations Per Second)** is the number of I/O requests completed or recorded per second as defined by the measurement tool. Verify which layer the tool counts at and whether requests are merged.

IOPS indicates operation frequency, not how large each operation is. A device can handle:

- Many small operations, such as 4 KiB per request.
- Fewer large operations, such as 1 MiB per request.

Two workloads with identical IOPS can generate vastly different throughput.

### 3.2. Throughput

**Throughput** is the volume of data read or written per unit time, commonly expressed in MB/s or MiB/s.

In the simple case:

\[
Throughput \approx IOPS \times Average\ I/O\ size
\]

For example, 5,000 IOPS with an average size of 16 KiB produces roughly:

~~~text
5,000 × 16 KiB = 80,000 KiB/s ≈ 78.1 MiB/s
~~~

This is an approximation. Tools may report decimal MB (1 MB = 1,000,000 bytes) or binary MiB (1 MiB = 1,048,576 bytes), and actual request sizes vary.

### 3.3. Read/Write Operations and Read/Write Bytes

Inspect separately:

- Read requests per second.
- Write requests per second.
- Bytes read per second.
- Bytes written per second.

Sequential read workloads typically have large requests and high throughput. Random access workloads can generate many small requests, yielding high IOPS but lower throughput. Synchronous writes are usually more sensitive to latency than asynchronous writes that can be batched.

### 3.4. Queue Depth

**Queue depth** is the number of I/O requests queued or in flight at a given instant at some layer of the I/O path. High queue depth can help devices execute in parallel and boost throughput, but if it exceeds service capacity, wait time increases.

Queue depth is not a “higher is always better” metric. An NVMe device can service many parallel requests; a spinning HDD has different mechanical properties. Compare queue depth alongside latency, throughput, and application requirements.

## 4. Reading I/O Latency

### 4.1. Average Latency

I/O latency is the elapsed time from when a request is issued at a measurement point until it completes at that point. Depending on the tool, measurements may include both queue wait time and device service time.

An average metric is useful for tracking trends, yet it can hide very slow requests. For example, most requests finishing in 2 ms while a few take 500 ms can still cause application timeouts.

### 4.2. Percentiles and Tail Latency

Observe percentiles:

- **p50**: half of requests have latency at or below this value.
- **p95**: 95% of requests have latency at or below this value.
- **p99**: 99% of requests have latency at or below this value.
- **p99.9**: shows the slower tail when sample counts are large enough.

Example:

| Metric | Latency |
|---|---:|
| p50 | 1.5 ms |
| p95 | 8 ms |
| p99 | 75 ms |
| p99.9 | 420 ms |

A low median paired with high p99 indicates a small fraction of operations suffer severe delays. For online request-serving applications, tail latency often determines user experience and timeouts.

System tools like `iostat` generally report per-request average latency or average wait times. Obtaining reliable p95/p99 usually requires application-level telemetry, tracing, or dedicated latency distribution tools.

### 4.3. `await` and `aqu-sz` in `iostat`

On Linux, `iostat` can display:

- **await**: average time for an I/O request to complete, typically including both queue wait time and service time as recorded by the kernel.
- **r_await / w_await**: average completion time for read and write requests respectively.
- **aqu-sz**: average queue length over the sampling interval.
- **svctm**: a field present in older `sysstat` versions; do not rely on it as a trustworthy device latency metric on modern systems.

High latency can stem from a slow device, queuing, IOPS/throughput throttling, virtualization layers, or contention from other workloads. Looking at `await` alone is insufficient to pinpoint the cause.

### 4.4. Little's Law and the Queue/Latency Relationship

In a stable system, Little's Law states:

\[
L = \lambda \times W
\]

Where:

- \(L\) is the average number of requests in the system or queue.
- \(\lambda\) is the average request rate (requests/second).
- \(W\) is the average time a request spends in the system.

For example, if the system processes 2,000 IOPS and has an average of 20 requests queued/in flight:

~~~text
W ≈ L / λ = 20 / 2,000 s = 0.01 s = 10 ms
~~~

This steady-state average relationship requires quantities measured over matching scopes. It explains why growing queues without matching throughput growth push latency upward.

## 5. `%util` and Limits of Reading Busyness

In `iostat`, `%util` indicates the percentage of time a device had at least one active I/O request during the sampling interval according to block device accounting.

For sequential devices like some HDDs, `%util` near 100% often indicates the device is continuously saturated. However, for SSDs, NVMe drives, or devices capable of high parallelism, 100% `%util` does not necessarily mean the device has reached its throughput or IOPS ceiling.

Do not conclude “disk at full capacity” from `%util` alone. Cross-check:

- Do IOPS and throughput continue rising when load increases?
- Are `await`/`r_await`/`w_await` increasing?
- Is `aqu-sz` growing continuously?
- Are application-level p95/p99 latencies degrading?
- Are there IOPS or throughput caps enforced by cloud volumes, hypervisors, or storage backends?

## 6. Using `iostat` to Observe Devices

`iostat` belongs to the `sysstat` package on many Linux distributions. The following command displays extended per-device statistics every second:

~~~bash
iostat -xz 1
~~~

Options:

- `-x`: display extended statistics.
- `-z`: omit devices with no activity during the interval.
- `1`: sample every second.

Let the command run long enough to observe trends instead of concluding from one line. The first output block in some display modes can be averages since boot; subsequent blocks reflect the latest sampling interval.

### 6.1. Common Columns

| Column | Meaning |
|---|---|
| `r/s`, `w/s` | Read/write requests per second |
| `rkB/s`, `wkB/s` | Data read/written per second |
| `r_await`, `w_await` | Average latency of read/write requests |
| `aqu-sz` | Average queue depth |
| `%util` | Percentage of time the device had active I/O |
| `rareq-sz`, `wareq-sz` | Average read/write request size in supported versions |

Column names and units may vary across `sysstat` versions. Run `man iostat` on the target machine to verify exact definitions.

### 6.2. Example Reading Metrics

Suppose a sampling interval shows:

~~~text
Device    r/s    w/s    rkB/s    wkB/s   r_await  w_await  aqu-sz  %util
nvme0n1  1200    800    48000    32000      2.1      3.5     6.2   100.0
~~~

We can observe:

- The device is handling significant read and write requests.
- Read throughput is roughly 48,000 kB/s and write throughput roughly 32,000 kB/s in the tool's reported units.
- Write latency exceeds read latency in this sample.
- Average queue depth is about 6.2 requests.
- `%util` is 100%, yet on NVMe this alone does not prove the device is out of capacity.

Next steps include checking whether latency climbs with load, checking volume caps, and measuring application-level p95/p99.

## 7. Complementary Tools on Linux

### 7.1. `vmstat`

`vmstat` gives an overview of processes, memory, swap, CPU, and I/O:

~~~bash
vmstat 1
~~~

Selected fields:

- `r`: runnable processes or processes waiting for CPU.
- `b`: blocked processes, typically waiting in uninterruptible I/O sleep.
- `si`, `so`: swap-in and swap-out rates per second.
- `bi`, `bo`: blocks received/sent per second in the tool's units.
- `wa`: fraction of CPU time idle with pending I/O per Linux accounting.

High `wa` often accompanies slow I/O, though it is not a direct latency measurement of a specific device. Cross-check with `iostat` and application metrics.

With `vmstat 1`, the first line typically reflects averages since boot; subsequent lines reflect each one-second interval. Keep this sampling boundary in mind during short incidents.

### 7.2. `sar`

`sar` can record and inspect historical statistics:

~~~bash
sar -d 1 5
~~~

This command collects device statistics at one-second intervals for five samples, depending on `sysstat` configuration. When `sysstat` is configured for periodic collection, `sar` also lets you inspect past I/O load to compare against the incident window.

### 7.3. `pidstat`

`pidstat` helps identify which process is generating I/O:

~~~bash
pidstat -d 1
~~~

Per-process output can show read/write rates and delay/accounting metrics depending on version. This bridges device-level symptoms to the responsible workload.

### 7.4. `lsblk`, `findmnt`, and `blkid`

~~~bash
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS
findmnt
blkid
~~~

- `lsblk` displays the block device tree, partitions, filesystem types, and mount points.
- `findmnt` displays mount relationships and filesystem sources.
- `blkid` identifies filesystem metadata on devices.

These commands prevent confusing physical device names with partitions, logical volumes, device mappers, or virtual volumes.

## 8. Reading Filesystem Capacity with `df`

`df` shows used and available space at the filesystem level:

~~~bash
df -hT
~~~

- `-h`: human-readable units.
- `-T`: display filesystem type.

Common columns include:

- `Size`: total filesystem capacity reported by the tool.
- `Used`: used space per filesystem accounting.
- `Avail`: space available to the invoking user, which can differ from total free space due to reserved blocks or quotas.
- `Use%`: usage percentage.
- `Mounted on`: mount point.

Do not rely solely on `Size - Used` to determine how much an application can still write. `Avail` is usually more practical for unprivileged users, though quotas and per-user limits can cause a process's writes to fail earlier.

### 8.1. Blocks and Capacity Units

Filesystems allocate space in blocks or extents. Even a tiny file may occupy at least one allocation unit, depending on the filesystem and metadata layout.

Units:

- `kB`/`MB`/`GB` usually use powers of 1,000 in decimal contexts.
- `KiB`/`MiB`/`GiB` use powers of 1,024.

`df -h` output is rounded, so displayed columns do not necessarily add up identically to raw byte calculations.

### 8.2. Reserved Blocks

Some filesystems, such as `ext4`, reserve a fraction of blocks for `root` or administrative needs. Consequently, `Avail` for ordinary users can be lower than total unused space.

Reserved blocks leave room for administrative tasks and help avoid certain catastrophic full-filesystem states. Percentages and configuration depend on the filesystem.

## 9. Inode Capacity: Free Bytes Left, Yet Unable to Create Files

Unix-style filesystems typically manage file metadata via inodes. An inode stores permissions, owner, timestamps, and pointers to data; filenames reside in directory entries referencing inodes.

A filesystem can have plenty of free blocks yet run out of inodes. When that happens, creating new files fails even though `df -h` still reports free space.

Check inodes:

~~~bash
df -i
~~~

Common columns include:

- `Inodes`: total number of inodes.
- `IUsed`: used inodes.
- `IFree`: free inodes.
- `IUse%`: percentage of inodes used.

Workloads creating vast numbers of tiny files, cache files, or session files can exhaust inodes before exhausting bytes.

## 10. Comparing `df` and `du`

`df` measures used capacity at the filesystem level. `du` sums the sizes of files it traverses within a directory tree.

~~~bash
du -xhd1 /var
~~~

- `-x`: do not cross into other filesystems.
- `-h`: human-readable units.
- `-d1`: limit depth to one directory level on GNU `du`.

The two results can legitimately differ because:

- A file was unlinked from its directory while a process still holds an open file descriptor. `df` counts those blocks until the last descriptor closes; `du` no longer sees a filename to count.
- Filesystems hold metadata, journals, reserved space, snapshots, or internal structures that `du` does not traverse as normal files.
- Permissions prevent `du` from descending into certain directories.
- `du` and `df` may observe different mount namespaces or points in time.
- Sparse files have larger logical sizes than physically allocated blocks; depending on options, `du` generally measures allocated blocks while `ls -l` shows logical size.

### 10.1. Finding Deleted Files Still Held Open

On Linux, you can use:

~~~bash
lsof +L1
~~~

This lists unlinked files whose link count is below 1 that are still held open by a process. If a large log file was deleted while a service never closed its file descriptor, filesystem space is not reclaimed.

Do not arbitrarily delete files or kill processes. Identify the service holding the file descriptor and use log rotation/reopening or controlled restarts according to operational procedures.

## 11. Mount Points, Filesystems, and Underlying Devices

A path in Linux belongs to the filesystem mounted at the closest ancestor in the directory tree. Multiple filesystems can be nested:

~~~text
/
├── var        -> filesystem A
│   └── log    -> filesystem B
└── data       -> filesystem C
~~~

`df -h /var/log` reports on the filesystem containing that path, not necessarily the root `/` filesystem. `findmnt -T /var/log` pinpoints the exact mount source of a path.

A filesystem can sit on:

- Physical partitions.
- Logical volumes (LVM).
- RAID devices.
- Device mapper or `dm-crypt`.
- iSCSI/SAN volumes.
- Virtual disks in VMs.
- Cloud-provisioned volumes.

When latency is high, trace the mapping from mount point down to the block device or storage backend. Device names shown by `iostat` may be just one layer in the stack.

## 12. Capacity in Containers and Virtualized Environments

Inside a container, `df` can show overlay filesystems or mounted volumes. Usable capacity visible to the container can be constrained by:

- Host filesystems.
- Container writable layers.
- Separately mounted volumes.
- Quotas or storage driver limits.
- Ephemeral storage limits managed by an orchestrator.

A container can report disk full even when the host has ample total capacity, because its writable layer or quota hit a ceiling. Conversely, the host can run out of space when many containers write to a shared filesystem.

In VMs or cloud volumes, the guest OS sees virtual block devices. Actual latency and IOPS also depend on the hypervisor, storage backend, volume tier, configured limits, and noisy-neighbor load from other tenants. In-guest metrics only reflect what the guest observes.

When diagnosing, compare in-guest metrics against hypervisor/cloud volume metrics when available. Do not assume raising queue depth or buffering inside the guest can bypass IOPS limits enforced by the backend.

## 13. Symptom Patterns and Interpretation

| Symptom | Possibilities to Check | Cross-Check Data |
|---|---|---|
| Low throughput, low latency, low queue | Application generates little I/O or workload needs little data | `pidstat`, application metrics, request sizes |
| Queue and `await` grow persistently | Device/backend cannot keep up with load | `iostat`, cloud volume metrics, p95/p99 |
| 100% `%util` on HDD with rising `await` | Device may be saturated | IOPS, throughput, queue depth, workload type |
| 100% `%util` on NVMe with low latency | Device continuously busy yet serving in parallel | Throughput, IOPS, tail latency, volume caps |
| `df -h` near 100% | Filesystem nearly full or reserved space | `df -hT`, `du`, snapshots, deleted-open files |
| `df -h` shows free space yet file creation fails | Possible inode exhaustion or quota/permission limit | `df -i`, quotas, permissions, mount options |
| `df` much higher than `du` | Deleted-open files, metadata, snapshots, or other namespaces | `lsof +L1`, mounts, snapshots, traversal permissions |
| Guest sees high latency, host storage looks idle | Possible throttling at volume, hypervisor, or storage network layer | Backend metrics, throttling counters, volume config |

Rows in this table are investigative hypotheses, not automatic conclusions. Collect metrics over matching time windows and measurement scopes.

## 14. Workflow for Diagnosing Slow I/O

A practical workflow:

1. Identify which application, endpoint, or operation is slow; gather p50/p95/p99 latency if available.
2. Check CPU, memory pressure, and swap to rule out co-occurring bottlenecks.
3. Run `iostat -xz 1` to examine IOPS, throughput, `await`, `aqu-sz`, and `%util`.
4. Run `pidstat -d 1` to find processes generating I/O.
5. Run `vmstat 1` and `sar -d` to check blocked processes and trends over time.
6. Identify the mount point and underlying device via `findmnt -T` and `lsblk`.
7. Cross-check device, volume, hypervisor, or cloud storage limits.
8. Inspect request sizes, read/write ratios, synchronous writes, `fsync`, and batching behavior.
9. Change one factor at a time, re-measure, and compare under equivalent workloads.

### 14.1. Workflow for Checking a Nearly Full Filesystem

1. Run `df -hT` to identify the filesystem and block usage percentage.
2. Run `df -i` to check inodes.
3. Run `du -xhd1` at the mount point to locate space-consuming directories.
4. If `df` and `du` diverge sharply, check `lsof +L1`.
5. Check quotas, snapshots, reserved blocks, and nested mounts.
6. Identify data ownership before deleting, rotating, or moving files.
7. Re-verify `df` after space is freed.

## 15. Controlled I/O Benchmarking

When measuring device performance, `fio` can be used in a test environment:

~~~bash
fio --name=randread --filename=/mnt/testfile --size=2G \
    --rw=randread --bs=4k --ioengine=libaio --iodepth=16 --numjobs=1 \
    --runtime=60 --time_based --direct=1 --group_reporting
~~~

This example creates a 4 KiB random-read workload using the asynchronous `libaio` I/O engine with a target queue depth of 16 for 60 seconds. An `iodepth` greater than 1 does not behave identically across all I/O engines; if using another engine, verify support and actual effective queue depth in the output. Output can include IOPS, bandwidth, and latency distributions.

Notes:

- Run only against test files or devices authorized for testing; never target devices holding live production data by mistake.
- `--direct=1` requests direct I/O as supported by the platform, reducing page cache effects without bypassing all controller or device caches.
- Requested queue depth does not guarantee the device continuously maintains that exact depth.
- Results depend on filesystem, device, runtime, thermal state, caches, firmware, and concurrent load.
- Synthetic benchmarks do not replace real application workloads.

Do not run destructive write benchmarks on devices storing critical data. In production environments, prioritize existing metrics and carefully controlled test plans.

## 16. Common Misunderstandings and Observation Pitfalls

| Misunderstanding | Why It Is Wrong | Better Approach |
|---|---|---|
| 100% `%util` always means the device is saturated | SSDs/NVMe drives handle many parallel requests | Combine latency, queue depth, throughput, and backend limits |
| High throughput means the application is fast | Tail latency can still be high despite high throughput | Check application-level p95/p99 |
| `df` and `du` must match | The two tools measure at different scopes and accounting rules | Check deleted-open files, metadata, snapshots, and mount namespaces |
| Free bytes guarantee file creation succeeds | Inodes or quotas may be exhausted | Check `df -i`, quotas, and permissions |
| `iostat` identifies the process causing load | `iostat` primarily reports per-device stats | Combine `pidstat`, tracing, and application metrics |
| `await` is latency across all layers | `await` is measured at the block layer | Clarify measurement points and compare against app latency |
| Larger buffers always fix slow I/O | May just increase queuing and RAM usage | Identify the bottleneck and measure before/after |
| Guest devices equal physical devices | VMs/containers have multiple mapping layers | Trace down to volumes, hypervisors, and storage backends |

## 17. Periodic Monitoring Checklist

For a server or storage-heavy workload, monitor:

- Read and write IOPS.
- Read and write throughput.
- Average request size.
- Read/write `await` and queue depth.
- `%util` alongside device type.
- Application or storage-service p50/p95/p99 latencies.
- Filesystem capacity and usage percentage.
- Used and free inodes.
- Quotas, snapshots, and volume limits.
- Deleted-open files when `df`/`du` discrepancies appear.
- I/O errors, timeouts, device resets, and retransmissions for networked storage.

Set alerts on both thresholds and rates of change. For instance, a filesystem at 85% may be normal for a planned growth volume, whereas jumping from 60% to 90% in an hour demands investigation. For latency, sustained p99 alerts are usually more actionable than a single brief spike.

## 18. Self-Check

1. How do IOPS and throughput differ?
2. Why can two workloads with identical IOPS have very different throughput?
3. What do `await` and `aqu-sz` in `iostat` indicate?
4. Why is 100% `%util` on NVMe insufficient to conclude the device is saturated?
5. Why are p95/p99 needed instead of relying only on average latency?
6. How does Little's Law relate queue depth, throughput, and latency?
7. Which two resource types do `df -hT` and `df -i` inspect?
8. Why can a filesystem run out of inodes while plenty of free bytes remain?
9. Why can `df` report higher usage than `du`?
10. How do you find deleted files still held open by a process?
11. Why use `findmnt -T` when investigating a path?
12. Which limits can cause a container to run out of space even when the host has free capacity?
13. When should you use `iostat`, `vmstat`, `sar`, and `pidstat`?
14. Why must `fio` benchmarks run in a controlled environment?

**Suggested Answers:** IOPS counts requests while throughput measures bytes per second; request size changes bytes transferred per I/O; `await` measures average request completion time while `aqu-sz` measures queue depth; NVMe supports parallelism so `%util` does not directly indicate saturation; percentiles expose tail latency; Little's Law is \(L = \lambda \times W\); `df -hT` checks blocks while `df -i` checks inodes; running out of inodes blocks new file creation; `df` accounts for unlinked open files, metadata, and snapshots while `du` walks visible files; `lsof +L1` finds unlinked open files; `findmnt` identifies the filesystem backing a path; containers have separate writable layers, volumes, and quotas; each tool observes a different layer; `fio` generates heavy load and can modify data so it requires control.

## 19. Conclusion

Storage observability requires combining device activity, I/O latency, and filesystem capacity. IOPS indicates request frequency, throughput indicates data volume, and `await`, queue depth, and percentile latencies expose queuing costs across layers. `%util` must be interpreted in light of device type and parallelism. `df`, `du`, and `df -i` answer distinct questions about blocks, files, and inodes; discrepancies between them can arise from deleted-open files, metadata, snapshots, or mount namespaces. A sound diagnostic workflow follows the path from application through filesystem to device and storage backend, measuring signals in the same time window and verifying causes before changing configuration.
