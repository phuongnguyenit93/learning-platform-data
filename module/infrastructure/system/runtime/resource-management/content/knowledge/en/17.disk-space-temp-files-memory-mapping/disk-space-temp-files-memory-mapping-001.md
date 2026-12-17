# Disk Capacity, Inode, and I/O Speed Budgets

## Objectives

A disk can run out of resources in multiple different ways. A filesystem may still have plenty of free bytes while running out of inodes; a volume may still have capacity while I/O is bottlenecked by IOPS, bandwidth, or latency; a container may hit its ephemeral storage quota even when the host machine still has free space. Therefore, disk management requires a dedicated budget for capacity, file count, and read/write speed.

A sound budget helps the system know how much additional data it can write, how many concurrent files it can hold, how long it can absorb a burst, and when it must alert before a service fails to create files, write logs, or complete transactions.

After this lesson, you will be able to:

- Distinguish between byte capacity, inodes, quotas, and I/O capacity.
- Calculate headroom and estimated time-to-full.
- Estimate the inode count required for data files, logs, and temporary files.
- Budget IOPS, throughput, latency, and queue depth.
- Understand the impact of log retention, temp files, sparse files, and memory mapping.
- Set limits for workloads inside containers and on shared volumes.
- Monitor metrics and investigate disk-full or disk-contention conditions.

Command examples use Linux unless Windows is explicitly noted. Percentage thresholds in the examples are illustrative policies; replace them with actual measurements, SLAs, and limits of your filesystem, volume, or deployment platform.

## 1. Four Disk Limits to Manage

Do not collapse all disk issues into a single "disk usage" metric. A workload may be constrained by any of the following resources:

| Resource | Common Unit | When Exhausted or Saturated |
| --- | --- | --- |
| Storage capacity | byte, KiB, MiB, GiB | Cannot create or extend files; writes fail |
| Inode | free inode count | Cannot create new files or directories even with free bytes |
| IOPS | operations/second | Many small reads/writes slow down or queue up |
| Throughput | byte/second | Large file transfers or sequential writes are throttled |

Latency and queue depth are key operational indicators for understanding I/O:

- **Latency** is the time it takes for an I/O operation to complete.
- **Queue depth** is the number of operations waiting for or currently being processed by the device.
- **Utilization** reflects how busy the device is according to the platform's measurement method; 100% does not always mean the same thing across HDD, SSD, NVMe, or network storage.

In addition, quotas by user, project, container, or volume may constrain a workload before the filesystem or physical device runs out of resources.

## 2. Physical Capacity vs. Usable Capacity

A volume may advertise a total capacity larger than what the application is actually permitted to use. Distinguish between:

- **Capacity**: total capacity reported by the filesystem or volume.
- **Used**: capacity already allocated.
- **Available**: capacity currently available for allocation to the user or workload in question.
- **Reserved space**: portion reserved for the filesystem, administration, or privileged workloads.
- **Quota**: limit applied to a user, project, directory, or container.

On Linux, check capacity and inodes:

~~~bash
df -hT /data
df -B1 /data
df -i /data
~~~

`df -hT` displays the filesystem type along with human-readable capacity; `df -B1` displays capacity in bytes; `df -i` displays inode status. Use the exact mount point where the application actually writes data.

Do not use total capacity as the application's budget. If `df` shows 80 GiB Available, that is what remains to allocate for regular workloads at the time of measurement, before accounting for the operational headroom you want to keep.

### Reserved blocks

Some filesystems, such as the ext family, may reserve a portion of blocks for administrative purposes or privileged users. Consequently, the Available space seen by a regular user can be smaller than the unused portion calculated from Capacity minus Used.

When budgeting, use the Available space for the actual workload and explicitly identify applicable quotas/reserves. Do not subtract the same reserved space twice.

### Quota can be the earliest limit

If a directory sits on a volume with plenty of free space, but the user owning the directory has hit a quota, write operations can still fail. Similarly, a container may have its own ephemeral storage limit.

Check all of the following:

- Filesystem and mount point.
- User/project quota if enabled.
- Cloud platform volume limits.
- Container or pod ephemeral storage limits.
- Separate limits for data, log, or temp directories.

## 3. Building a Byte Budget

Capacity budgeting starts by dividing space across data groups that have different lifecycles:

| Group | Examples | Control Mechanism |
| --- | --- | --- |
| Primary data | records, blobs, indexes | Growth budget, retention, quota |
| Logs | application logs, audit logs | Rotation, retention, compression |
| Temp files | upload staging, export, sort spill | Concurrency limits, TTL, cleanup |
| Recovery data | checkpoints, journals, snapshots | Latest-copy retention policy |
| Mapped files | mmap'd database or index files | Track file size and page cache |
| Operational data | dumps, traces, diagnostic bundles | Size and retention time limits |

A budget should include:

1. Space already used by current data.
2. Expected growth during the planning cycle.
3. Peak generation from temp files, compaction, export, or backup.
4. Space dedicated to logs and recovery data.
5. Headroom kept unused under normal conditions.

Do not let all groups share a single "free space" number. When temp files or logs grow abnormally, you need to know which group is consuming the budget and who is responsible for shedding load.

### Example budget for a volume

Suppose a volume has 200 GiB Available at planning time. The operations team wants to keep 30 GiB as headroom. The remainder can be allocated as:

| Item | Illustrative Budget |
| --- | ---: |
| Primary data growth | 90 GiB |
| Logs within retention window | 25 GiB |
| Temp/export peak | 20 GiB |
| Checkpoints and recovery files | 15 GiB |
| Operational headroom | 30 GiB |
| Unallocated | 20 GiB |

This is an allocation plan, not a way to recalculate `df`. When a group grows beyond its budget, you must reduce retention, rate-limit writes, expand the volume, or migrate data according to policy.

## 4. Headroom and Time-to-Full Estimation

A filesystem should not be operated near 100% capacity. Headroom is needed to absorb bursts, log spikes, temp files, compaction, metadata updates, and recovery operations.

Definitions:

- A: current Available space from the workload's perspective.
- R: minimum space to retain as reserve/headroom.
- G: net growth rate of used space, in bytes per unit of time.

Estimated time to reach the reserve threshold:

\[
T_{\text{reserve}} = \frac{A - R}{G}
\]

This formula only makes sense when A is greater than R and G is positive. It is a linear projection; it does not predict bursts, retention changes, compaction, or nonlinear growth.

### Example

A volume currently has 120 GiB Available, and policy requires retaining 30 GiB. The observed net growth rate is 3 GiB/day:

\[
T_{\text{reserve}} = \frac{120 - 30}{3} = 30 \text{ days}
\]

If the procurement cycle for additional capacity or data cleanup takes 14 days, 30 days may be sufficient time, but you must account for uncertainty and bursts. Alerts should trigger before the remaining time drops below the remediation lead time.

### Use net growth rate, not a single sample

Measure space periodically and compute trends over multiple windows:

- Short-term to detect bursts.
- Medium-term to forecast retention and normal growth.
- Long-term for capacity planning.

If data grows periodically, such as end-of-day or end-of-month batches, compare corresponding points in time. A measurement taken right after cleanup may underestimate the peak required during the next cycle.

## 5. Inode Budgets

An inode is a filesystem metadata structure representing a file or directory. Inodes are not file bytes. A very small file typically still requires one inode; therefore, a workload creating millions of small files can exhaust inodes before running out of byte capacity.

Check:

~~~bash
df -i /data
~~~

Track used inodes, free inodes, and the inode growth rate. Do not infer inode usage from total byte capacity.

### Estimating inode demand

You can break down inodes by group:

- Persistent data files.
- Log files across rotations.
- Active temporary files.
- Temporary files left behind after crashes.
- Subdirectories and application-created metadata.
- Staging, multipart upload, or cache files.

Peak estimation:

\[
I_{\text{peak}} =
I_{\text{persistent}} +
I_{\text{logs}} +
I_{\text{temp peak}} +
I_{\text{directories}} +
I_{\text{reserve}}
\]

For temp files, you can estimate concurrent file count using Little's Law:

\[
N_{\text{temp}} \approx \lambda \times W
\]

Where λ is the file creation rate (files/second) and W is the average lifetime (seconds). Add bursts, batch-created files, and leftover files after errors.

### Example

A service creates an average of 8 temporary files per second; each file lives an average of 40 seconds:

\[
N_{\text{temp}} \approx 8 \times 40 = 320 \text{ files}
\]

If a large batch can create 2,000 additional files simultaneously, the temp budget must be sized for that peak rather than only the 320 average.

### Key points to remember

- A file typically consumes one inode, regardless of whether the file is small or large.
- A hard link creates an additional directory entry but still references the same inode.
- A directory also requires an inode and may require blocks to store directory entries.
- Different filesystems have different inode allocation policies; some allocate inodes dynamically.
- Quotas may impose separate inode limits per user or project.

Do not assume every filesystem has the same inode-to-byte ratio. Check `df -i`, the filesystem type, and actual quotas.

## 6. Detecting Inode Pressure and Abnormal Small Files

When inode usage rises rapidly, identify the file types and directories generating them:

~~~bash
find /data -xdev -type f | wc -l
find /data -xdev -type f -printf '%h\n' | sort | uniq -c | sort -nr | head
~~~

These commands count files and rank directories by entry count within accessible trees. For very large trees, they can generate additional metadata I/O and take a long time; run them with control and avoid continuous repetition in production.

Common causes include:

- Each request creates a separate cache file without eviction.
- Log rotation creates many small files while retention fails to delete them.
- Multipart uploads or staging generate many fragments.
- Retries create new files without cleaning up previous attempts.
- Jobs crash before deleting temporary files.
- A directory holds a massive number of one-entry-per-record files.

Solutions typically involve batching small data, capping file counts, enforcing retention/TTL, cleaning temp files by owner, and setting quotas. Deleting unneeded files must include ownership checks to avoid deleting another process's data.

## 7. Allocated Space vs. Logical File Size

A file's logical size can differ from the actual blocks allocated on disk.

Common cases include:

- Sparse files have unallocated regions despite large logical offsets.
- Compressed or deduplicated files have physical consumption different from logical size.
- Hard links have multiple names, yet data is allocated only once.
- Filesystem snapshots or copy-on-write may retain old blocks after files are modified or deleted.
- Metadata, journals, and reserved space also consume capacity.

On Linux:

~~~bash
du -sh /data
du -sh --apparent-size /data
df -h /data
~~~

`du` normally sums blocks allocated for files it can access; `--apparent-size` sums logical sizes. `df` reports filesystem usage. These numbers can differ due to sparse files, deleted-but-open files, hard links, snapshots, permissions, or nested mount points.

When investigating, do not conclude there is a disk leak from a single `du` vs. `df` comparison; check the causes above and verify the correct filesystem.

### Deleted-but-open files

A process can continue holding blocks of a file after the filename is deleted if an open file descriptor remains. `du` no longer sees that path, but `df` still counts the allocated space.

On Linux, you can find unlinked-but-open files:

~~~bash
lsof +L1
~~~

Close or restart the correct owner process per operational runbooks to release blocks. Do not delete random files to work around this condition.

## 8. Log and Retention Budgets

Logs can grow faster than business data, especially when debug logging is enabled or stack traces are logged repeatedly.

Log capacity estimation:

\[
S_{\text{logs}} \approx
R_{\text{bytes/sec}} \times T_{\text{retention}}
\]

If logs write an average of 200 KiB/second and are retained for 7 days:

\[
200 \times 1024 \times 60 \times 60 \times 24 \times 7
\approx 115.3 \text{ GiB}
\]

This estimate excludes compression, rotation overhead, and bursts. Measure actual daily log bytes and set limits per log category.

Log policy should clearly specify:

- Size-based or time-based rotation.
- Number of retained log files.
- Whether old files are compressed.
- Whether there is a total size cap.
- Which log types can lower verbosity when the volume nears full.
- Whether audit logs have separate retention requirements.

Do not delete audit or forensic data solely to free disk space if retention policies require keeping them. Distinguish regenerable logs from data that must be preserved.

## 9. Temp Files and Peak Budgets

Temporary files are often created during uploads, exports, sorting, compression, decompression, staging, or safe writes prior to rename. They can temporarily consume more space than the final data.

For example, an export job creates a new 15 GiB file while the old 15 GiB file is still serving users. During the cutover, peak demand can reach 30 GiB plus logs and metadata.

A temp budget must account for:

- Maximum size of a single temp file.
- Number of jobs that can run concurrently.
- Number of temp files created per job.
- Average and maximum file lifetime.
- Residual data left after crashes or cancellations.
- Space needed to complete cleanup and rename.

A simple formula:

\[
S_{\text{temp peak}} \approx
N_{\text{concurrent jobs}} \times
S_{\text{temp per job}}
\]

If a job has multiple stages and old/uncleaned files coexist, add them into the peak.

### Creating and deleting temp files in Java

~~~java
Path temp = Files.createTempFile(
    tempDirectory,
    "export-",
    ".part"
);

try {
    writeExport(temp);
    publishExport(temp, destination);
} finally {
    Files.deleteIfExists(temp);
}
~~~

`createTempFile()` generates a unique filename using the provider's mechanism and returns a `Path`. `finally` handles file cleanup on normal errors. If publishing succeeds by moving the file, the temp path may no longer exist; `deleteIfExists()` remains safe in that case.

If an application needs temp files to survive across multiple steps or workers, the owner must persist metadata and run a cleanup process when tasks time out, are cancelled, or processes restart.

### Why `deleteOnExit` is insufficient

`File.deleteOnExit()` only asks the JVM to attempt deleting the file when the JVM terminates normally. It does not clean up immediately after each task, does not handle crashes or `kill -9`, and registering many files can retain extra metadata in the heap for the lifetime of the process.

For long-running servers, prefer explicit cleanup using `try/finally`, `try-with-resources`, and an orphan-file sweeper job with age bounds, directory bounds, and ownership checks.

### Atomic move and filesystems

When writing a new file and publishing it to replace an old file, you typically create the temp file on the same filesystem as the destination and move it once writing finishes:

~~~java
Files.move(
    temp,
    destination,
    StandardCopyOption.ATOMIC_MOVE
);
~~~

`ATOMIC_MOVE` may not be supported by the filesystem/provider and can fail. When this option is used, other move options are ignored; if the destination already exists, whether it replaces or fails is implementation-dependent. Moving across different filesystems generally cannot guarantee atomicity; design an explicit fallback and handle partial copies. Putting temp files on the same filesystem also clarifies which volume must have sufficient peak capacity.

## 10. Temp Directories in Containers and tmpfs

Not all temp directories reside on persistent disk. Some containers or systems mount `/tmp` with `tmpfs`; `tmpfs` data consumes memory and can count against memory limits or mount-specific limits.

Check:

~~~bash
findmnt -T /tmp
df -hT /tmp
df -i /tmp
~~~

In Java, `java.io.tmpdir` determines the default temp directory for several APIs. Do not assume it is always a persistent volume or shares the same quota as the main data directory. Verify runtime configuration and actual mounts.

For containers:

- Ephemeral storage may include writable layers, logs, and `emptyDir` volumes depending on the platform.
- Pod/container ephemeral storage limits may differ from node capacity.
- `emptyDir` can be backed by disk or memory depending on configuration.
- Memory-backed `tmpfs`/`emptyDir` must be accounted for in the RAM budget.
- Abandoned temp files may persist until the pod or volume is deleted, depending on lifecycle.

Mount temp space in a location with clear quotas and cleanup policies. Avoid letting unexpectedly large temp files fill the container's writable layer.

## 11. I/O Speed Budgets: IOPS and Throughput

Two workloads with the same byte volume can create very different I/O pressure:

- Many random 4 KiB reads/writes consume IOPS.
- A large sequential write stream consumes throughput.
- Frequent `fsync` calls can increase latency and flush counts.
- Metadata-heavy traversal generates many small operations even when total bytes read are low.

### IOPS

IOPS is the number of I/O operations per second. It is especially critical for workloads with many small operations or random I/O.

### Throughput

Throughput is the amount of data transferred per second. It is commonly measured in MiB/s or GiB/s. Sequential workloads with large blocks may hit throughput limits before IOPS limits.

### Latency

Latency is the time for an I/O operation to complete. Track average alongside p95 and p99; averages can hide a subset of severely slow requests.

### Queue depth

Queue depth grows as operations wait for the device to process them. Larger queues can increase throughput up to a point, but once the device is saturated, deeper queues generally increase latency without improving completion rates.

Do not apply a single queue depth threshold across all device types. Benchmark realistic workloads and compare against baselines.

## 12. Calculating Workload I/O Budgets

First, determine the measured or provisioned capacity of the volume:

- Read and write IOPS.
- Read and write throughput.
- Target latency.
- Burst limits and burst sustain duration.
- Contention/sharing with other workloads.
- Quotas or throttles at the cgroup, container, or cloud volume level.

Then, allocate capacity across workload classes:

| Workload | Budget to Define |
| --- | --- |
| Primary read/write requests | IOPS, throughput, and p99 latency |
| Background compaction | Bandwidth and concurrency limits |
| Log writer | Throughput and burst allowance |
| Backup/restore | Execution window and maximum bandwidth |
| Temp/export/sort | Peak throughput and completion time |
| Memory-mapped files | Page fault and writeback load |

Do not operate continuously at nominal maximum limits. Reserve headroom for bursts, background activities, noisy neighbors, and performance degradation near device saturation.

### Illustrative example

Suppose a volume benchmarks at 4,000 sustained IOPS under a production-like workload. The operations team sets a target to allocate only 70% to normal load:

\[
IOPS_{\text{budget}} = 4000 \times 0.70 = 2800
\]

The remaining 1,200 IOPS serve as headroom for bursts and variance. With three workload groups, budgets might be allocated as 1,600, 800, and 400 IOPS. Numbers must be validated through measurement; 70% is not a fixed rule.

### Mixed read/write

Volumes may have separate read and write limits, or a combined total limit. Check your storage provider's model. If backups saturate write throughput, business requests can experience higher latency even when read IOPS are low.

Measure read/write IOPS and bandwidth separately if the platform provides them. When only aggregate metrics exist, use benchmarks and tracing to identify which workload generates the load.

## 13. Queue Depth, Latency, and Little's Law

In a stable system, Little's Law states:

\[
L = \lambda \times W
\]

Where:

- L is the average number of operations in the system.
- λ is the average completion rate (operations/second).
- W is the average time in the system (seconds).

For example, if a device completes 2,000 IOPS at an average latency of 5 ms:

\[
L \approx 2000 \times 0.005 = 10
\]

That means roughly 10 operations on average are in-flight or waiting within the measured scope. This is an observational relationship, not a directive to configure an optimal queue depth. Increasing queue depth can help devices parallelize, but it can also worsen latency if the device is already saturated.

When throughput stops increasing while latency and queue depth rise continuously, shed load, cap concurrency, or isolate workloads.

## 14. I/O Limits in Containers and Shared Environments

Containers can be I/O throttled even when the host still has spare capacity. Inspect the host, device, and cgroup levels.

On Linux cgroup v2, files like `io.max` and `io.stat` can expose I/O limits or statistics per device and cgroup. Exact names, permissions, and observability depend on kernel version and runtime configuration.

Points to verify:

- Which volume the container writes to.
- Whether the volume is a shared host device or network storage.
- Whether the volume has IOPS or throughput quotas.
- Whether `io.max` or an equivalent throttle is configured.
- Whether multiple containers contend for the same device.
- Whether container logs write to the writable layer or an external logging system.

If multiple services share one volume, establish a total volume budget and allocate shares per service. The sum of sub-quotas must not exceed the device's sustainable capacity.

## 15. Memory Mapping and Its Impact on Disk Budgets

Memory mapping maps file contents into a process's address space. It can reduce copies through application buffers, but the data remains tied to the file and filesystem.

Impacts to account for:

- Mapped files still consume filesystem capacity for allocated blocks.
- Accessing pages not yet in the page cache can trigger page faults and storage reads.
- Writing to a mapped region can dirty pages; the OS writes data back to storage asynchronously.
- `MappedByteBuffer.force()` requests flushing mapped region changes to storage; do not interpret it as an identical guarantee of physical durability across all devices.
- Multiple processes mapping the same file can share page cache, yet still exert memory and I/O pressure.

Do not view `mmap` as a way to eliminate I/O costs. Monitor page faults, dirty pages, writeback, and volume latency alongside file sizes.

### Mapping files does not remove capacity planning needs

An 80 GiB index file still requires a corresponding space budget even if the process maps only part of that region at any given time. If the application creates a new file to rebuild the index while the old file remains mapped, peak capacity can approach the sum of both files plus other temp space.

When replacing a mapped file, verify filesystem behavior and mapping lifecycles. Deleting the filename does not necessarily free blocks immediately if the process retains the mapping or file handle.

## 16. Workloads That Cause I/O Bursts

Several normal operations can produce I/O spikes:

- Compaction or merging multiple segments.
- Backups, snapshots, or restores.
- Large data exports.
- Archive extraction.
- Reindexing or cache rebuilding.
- Bulk deletion of small files.
- Flushing buffered logs.
- Frequent synchronous writes using `fsync`.

Schedule background jobs off-peak when business requirements allow. Limit concurrent jobs, batch sizes, read/write rates, and execution durations. If a background workload must finish within a specific window, dedicate a separate I/O budget rather than letting it compete unrestricted with primary requests.

## 17. Monitoring Capacity, Inodes, and I/O

A dashboard should display both current state and trends:

| Category | Metrics |
| --- | --- |
| Capacity | Used bytes, available bytes, percent used |
| Forecasting | Net growth rate, time-to-reserve, peak usage |
| Inodes | Inodes used/free, inode growth rate |
| IOPS | Read IOPS, write IOPS, total IOPS |
| Throughput | Read bytes/sec, write bytes/sec |
| Latency | Read/write average, p95, p99 |
| Queue | Average queue depth, in-flight operations |
| Container | Ephemeral storage usage, quota, throttle |
| Application | Temp file count/bytes, log bytes, traversal count |

### Common Linux commands

~~~bash
df -hT
df -i
du -xhd1 /data
iostat -xz 1
pidstat -d 1
lsof +L1
~~~

- `df` shows filesystem usage.
- `du` helps find directories consuming blocks.
- `iostat -xz` displays periodic device activity and latency.
- `pidstat -d` helps observe per-process I/O when supported by tooling.
- `lsof +L1` locates unlinked-but-open files.

These tools may not be installed inside minimal containers. You may need to observe from the node or platform monitoring stack.

### Windows

On Windows, Performance Monitor provides counters such as:

- LogicalDisk or PhysicalDisk: Disk Bytes/sec.
- Disk Reads/sec and Disk Writes/sec.
- Avg. Disk sec/Read and Avg. Disk sec/Write.
- Current Disk Queue Length.
- Free Megabytes or percentage of free space on the volume.

Map logical volumes to underlying physical disks because multiple volumes may share the same device.

## 18. Threshold-Based and Rate-Based Alerting

Do not alert solely when disk usage exceeds 90%. A fast-growing volume can hit full before the next check even if it is currently at 65%.

Combine:

- Absolute free space thresholds.
- Percentage of space used.
- Estimated time to reach reserve.
- Free inodes and estimated time to inode exhaustion.
- IOPS/throughput relative to budget.
- p95/p99 latency breaching SLA.
- Queue depth rising while throughput stays flat.
- Abnormal growth in temp file count or log volume.

Example alerting policy:

| Level | Illustrative Condition | Action |
| --- | --- | --- |
| Warning | Available below 25% or time-to-reserve under 14 days | Check growth, retention, and forecast |
| Critical | Available below 10%, free inodes under 5%, or time-to-reserve under 3 days | Trigger capacity/cleanup runbook |
| I/O degraded | p99 latency continuously breaches SLA and queue grows | Throttle background load, inspect throttles and noisy neighbors |

Tune these thresholds per volume, filesystem, growth rate, and expansion lead time. A small volume may require alerts in absolute GiB; a large volume may require percentages and time-to-full.

## 19. Runbook for Near-Full Capacity or Inode Exhaustion

When alerted, follow this order:

1. Identify the exact mount point and filesystem where the application writes.
2. Check `df -hT` and `df -i`.
3. Identify user/project/container quotas or volume limits.
4. Use `du` to locate fast-growing directories; check sparse files and nested mounts.
5. Check for deleted-but-open files using appropriate tools.
6. Separate business data, logs, temp files, backups, and regenerable files.
7. Clean up according to approved retention and ownership; do not arbitrarily delete files in use.
8. Throttle jobs creating new files or reduce write rates if needed.
9. Expand the volume or migrate data per procedure.
10. Verify space and inodes were actually freed; update forecasts.

If inodes are exhausted while bytes remain, delete unneeded small files or reduce file counts via batching/compaction. If bytes are exhausted while inodes remain, look for large files, logs, temp files, snapshots, or deleted-but-open files.

## 20. Runbook for I/O Contention

When latency rises or throughput drops:

1. Identify the volume and underlying physical device or network storage.
2. Compare IOPS, throughput, latency, and queue depth against baselines.
3. Separate read and write metrics if supported.
4. Identify which processes or containers generate the load.
5. Check for concurrent backups, compaction, exports, log flushes, or reindexing.
6. Inspect volume, cgroup, and storage provider quotas/throttles.
7. Reduce background job concurrency or rate to protect primary requests.
8. Check for filesystem, device, network storage, or host errors.
9. Re-benchmark with a representative workload after tuning.

Do not rely solely on `%util` or queue depth in isolation. Read them alongside throughput and latency; a device can be highly utilized while still meeting SLA, or latency can rise due to network storage even with low host device utilization.

## 21. Service Budget Design Example

Suppose a Java service has:

- 500 GiB of primary data.
- Average logs of 1 GiB/day, 10-day retention.
- Up to 4 concurrent export jobs, each creating up to 8 GiB of temp data.
- Up to 20 GiB of checkpoints and recovery files.
- Required headroom of 15% of capacity.

Minimum capacity budget before accounting for data growth:

\[
S_{\text{known}} =
500 + (1 \times 10) + (4 \times 8) + 20
= 562 \text{ GiB}
\]

If 562 GiB corresponds to 85% capacity under a 15% headroom policy:

\[
C_{\text{planned}} = \frac{562}{0.85}
\approx 661.2 \text{ GiB}
\]

This figure excludes primary data growth during the planning window, filesystem metadata, snapshots, separate quotas, or other bursts. Add those factors before finalizing volume capacity.

For inodes, estimate primary files, rotated log files, peak temp files, and directories. For I/O, benchmark concurrent exports alongside read/write requests to verify whether the volume satisfies both peak throughput and p99 latency.

## 22. Disk Budget Checklist

- [ ] Identified the correct filesystem, mount point, volume, and quotas.
- [ ] Used actual Available space rather than total Capacity for budgeting.
- [ ] Identified reserved blocks and avoided subtracting them twice.
- [ ] Allocated byte budgets across data, logs, temp, backups, and headroom.
- [ ] Measured net growth rate and calculated time-to-reserve.
- [ ] Tracked inodes separately from byte capacity.
- [ ] Estimated peak counts for temp files and small files.
- [ ] Configured log rotation and retention.
- [ ] Implemented temp file cleanup on success, error, timeout, and restart.
- [ ] Verified whether the temp directory sits on disk, `tmpfs`, or ephemeral storage.
- [ ] Accounted for peak capacity during file replacement or index rebuilds.
- [ ] Budgeted IOPS, throughput, latency, and queue depth.
- [ ] Partitioned I/O between primary requests and background jobs.
- [ ] Verified quotas/throttles at container, cgroup, and storage provider levels.
- [ ] Monitored file descriptors, inodes, byte usage, and growth trends.
- [ ] Established early alerts and runbooks for disk full, inode exhaustion, and I/O saturation.

Disk budgets must manage byte capacity, inodes, and I/O capacity independently. Use actual Available space and quotas to calculate headroom, forecast time-to-reserve from net growth rates, estimate peak temp files and inodes, and allocate IOPS/throughput per SLA. Combining retention, ownership-aware cleanup, workload throttling, and latency monitoring prevents running out of file creation capacity while bytes remain, or having free space while I/O becomes the bottleneck.
