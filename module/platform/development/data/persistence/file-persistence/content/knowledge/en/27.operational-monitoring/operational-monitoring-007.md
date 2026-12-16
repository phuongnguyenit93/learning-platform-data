# Early Alerts for Low Storage Space and Open File Limits

## 1. Why alert before storage runs out?

A file store can stop accepting writes before the application loses the ability to read data. When a filesystem runs out of space, appending records, creating temporary files, writing manifests, or publishing new generations can fail. When file descriptor counts hit limits, the application may be unable to open new files, sockets, pipes, or channels even while ample disk space remains.

These two incidents usually emerge after a period of steady growth:

- Storage grows from business data, logs, backups, snapshots, or temporary files.
- Inodes run out despite remaining free bytes.
- Files are deleted while processes still hold open descriptors, preventing space from being reclaimed.
- Unclosed channels or streams cause descriptor counts to climb steadily.
- A downstream target stops accepting data, causing spools or outboxes to accumulate.
- Containers hit ephemeral storage quotas even when the host still has capacity.

Early alerts must detect trends before write operations fail. The goal is not merely reporting “disk is low”, but answering which filesystem or process is approaching limits, how fast exhaustion is happening, and which component requires action.

## 2. Distinguishing types of storage limits

No single free-space metric reflects every limit:

| Limit | Meaning | Symptom when reached |
| --- | --- | --- |
| Byte capacity | Total block capacity of filesystem/volume | File writes fail due to no free blocks |
| Inode capacity | Number of file/directory objects creatable | Cannot create files despite free bytes |
| User/project quota | Space or inodes allocated to user/project | Single application blocked before filesystem fills |
| Container ephemeral storage | Temporary storage cap of container/pod | Container warnings, eviction, or write failures |
| Process file descriptor limit | Number of descriptors one process may open | Process cannot open new files/sockets |
| System-wide file table | OS-wide file handle resource | Multiple processes may be affected simultaneously |
| Application pool limit | Channel/connection cap enforced by app | Pool exhausted even when OS has descriptors |

Monitor each limit at its proper boundary. Filesystem free space does not reveal remaining user quota; one process's descriptor count does not reveal remaining system-wide file table capacity.

## 3. Monitoring the exact filesystem hosting the data root

Do not measure only the drive containing the current working directory. A file store may reside on a separate mount, a container-attached volume, or a remounted path.

Principles:

- Read the data root path from the actual runtime configuration.
- Identify the filesystem/volume containing that path.
- Monitor data root, log root, temp root, backup staging, and quarantine root separately.
- Record mount identity, filesystem type, and sample timestamp.
- When mounts or volumes change, detect the new identity instead of continuing comparisons against old numbers.

A subdirectory may reside on a different filesystem from its parent. Therefore, measure every writable path, especially temporary directories used for atomic writes and compaction.

## 4. Usable space differs from unallocated space

In Java NIO, `FileStore` exposes:

- total space: total filesystem capacity.
- usable space: space currently usable by the JVM per provider.
- unallocated space: unallocated space on the filesystem.

Usable space can be lower than unallocated space due to permissions, reserved blocks, or provider restrictions. These values may not fully reflect per-user quotas, thin provisioning, or container limits.

Do not compute free space by subtracting application-managed directory size from total space. That ignores other files, filesystem metadata, reserved blocks, and unlinked files still held open.

## 5. Tracking inodes separately from byte capacity

On many Unix filesystems, every file or directory requires an inode. Workloads creating millions of small files can exhaust inodes before exhausting bytes.

Examples: caches, spools, tiny segments, temporary uploads, or one-file-per-record layouts can consume inodes rapidly.

On Linux:

~~~bash
df -hT /var/lib/app/data
df -i /var/lib/app/data
findmnt -T /var/lib/app/data
~~~

- `df -hT` shows capacity and filesystem type.
- `df -i` shows used and free inodes.
- `findmnt -T` identifies the mount hosting the path.

Inode semantics vary across filesystems. Windows does not typically expose a portable equivalent inode metric for applications. Use platform-appropriate monitoring tools.

## 6. Quotas and containers can enforce tighter limits than the filesystem

A volume may have hundreds of GB free while a process is capped by a small quota. Containers may also have ephemeral storage limits enforced by the runtime or orchestrator.

Monitor:

- User quotas and group quotas.
- Project quotas if supported by the filesystem.
- Persistent volume capacity and quotas.
- Container writable layers.
- Kubernetes `ephemeral-storage` requests/limits and pod/container usage.
- `emptyDir` usage, container logs, and image layers if they share limits.
- Storage quotas of external services or platforms.

Do not infer quotas from `FileStore.getUsableSpace()` in all environments. Inspect both filesystem metrics and quota/container metrics from the control plane or node agent.

## 7. Estimating time until storage exhaustion

A good alert combines current levels with consumption velocity.

Suppose:

- `usableBytes` is remaining usable capacity.
- `reserveBytes` is capacity reserved for recovery and emergency operations.
- `growthRateBytesPerSecond` is the smoothed rate of usage growth.

When growth rate is positive:

\[
timeToReserve = \frac{usableBytes - reserveBytes}{growthRateBytesPerSecond}
\]

Example: 40 GB remaining, 10 GB must be reserved, growing at 1 GB per hour. Time until reaching reserve is roughly 30 hours.

If growth rate is zero or negative, do not display an infinite ETA; report “cannot forecast” and keep monitoring. Calculate ETA separately per volume and include confidence bounds when growth rates fluctuate sharply.

## 8. Selecting alert thresholds by both percentage and byte count

Percentage alone can miss small volumes; fixed GB thresholds alone can fire too early on huge volumes.

An illustrative policy:

| Level | Example condition | Action |
| --- | --- | --- |
| Info | Free space falling faster than baseline | Monitor trend and growth source |
| Warning | Free below 20% or ETA to reserve under 24 hours | Investigate and plan cleanup/expansion |
| Critical | Free below 10%, below absolute reserve, or ETA under 4 hours | Incident and protect write path |
| Emergency | Insufficient headroom for commit/manifest/temp | Halt non-essential tasks per runbook |

These ratios are examples only. Actual thresholds must account for space needed for compaction, snapshots, atomic replacement, peak write rates, and volume provisioning lead times.

Use combined conditions to avoid false alarms on large volumes that still hold ample gigabytes, or small volumes with a high free percentage that still cannot accommodate one compaction pass.

## 9. Headroom must account for temporary writes and compaction

An atomic write typically creates a temporary file, forces it, and then renames/replaces. During that window, old and new files coexist.

Compaction may need to write new segments before old segments can be deleted. Snapshots and backup staging also cause temporary usage spikes.

Headroom should cover:

- Largest write batch size.
- New generation/segment size during compaction.
- Manifest and index staging.
- WAL growth during compaction.
- Log and audit buffers.
- Space for recovery or repair.
- Safety margin for load spikes.

Never pick a reserve number arbitrarily. Measure peak space amplification under realistic workloads and base capacity policies on it.

## 10. Deleted files can still occupy space

On Unix, when a process holds a file open and the file is unlinked, its directory entry disappears while its inode and blocks remain allocated until the final descriptor closes.

Consequently, `df` can report a nearly full filesystem while `du` cannot locate corresponding files.

Check unlinked-yet-open files with:

~~~bash
lsof +L1
~~~

If found, identify the process holding the descriptor, why the file was unlinked, and how to close the resource safely. Never kill a process arbitrarily if it is writing critical data; prefer graceful shutdown or protocol-compliant rotation.

This is another reason to monitor space and descriptor counts together.

## 11. What are file descriptors and why are they limited?

A file descriptor is a small handle a process uses to reference an open resource, commonly including:

- Files and directories.
- `FileChannel`, `InputStream`, `OutputStream`.
- Sockets and network channels.
- Pipes.
- Certain OS devices or kernel resources.

A process typically has its own descriptor limit. The operating system also enforces a global file table limit. Upon hitting either limit, `open` calls can fail even when disk space remains.

On Unix, common errors include:

- `EMFILE`: the process hit its own descriptor limit.
- `ENFILE`: the system-wide file table is exhausted.

Java typically surfaces these via `IOException` or channel/socket open failures depending on the provider. Do not rely solely on exception strings; collect OS metrics and error counters.

## 12. Distinguishing process limits from system-wide limits

On Linux, inspect:

~~~bash
ulimit -n
cat /proc/<pid>/limits
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
~~~

- `ulimit -n` shows the current shell's soft limit.
- `/proc/<pid>/limits` shows limits of the running process.
- `file-nr` and `file-max` reflect kernel system-wide file table state.

Shell values do not necessarily match processes launched by systemd, container runtimes, or service managers. Always inspect the application's actual PID.

Under systemd, `LimitNOFILE` affects service processes. Under Docker, inspect the container's `ulimit`. Never raise limits without checking memory/kernel capacity and actual open file/socket counts.

## 13. Counting open descriptors on Linux

A Linux process usually has a `/proc/<pid>/fd` directory containing symbolic links for currently open descriptors.

Example:

~~~bash
find /proc/<pid>/fd -mindepth 1 -maxdepth 1 -type l | wc -l
ls -l /proc/<pid>/fd
~~~

This count is a point-in-time snapshot and can change immediately after reading. Avoid scanning too frequently on processes holding hundreds of thousands of descriptors.

To find unlinked open files, run `lsof +L1`. To identify what opens descriptors, combine `lsof`, procfs, application metrics, and thread/heap diagnostics.

## 14. Windows handles are not equivalent to Unix file descriptors

On Windows, processes use kernel handles for many object types: files, processes, threads, events, registry keys, and more. Total handle count does not equal open file count.

Total handles can be observed via Performance Monitor, Process Explorer, or system tools. PowerShell can view general handle counts:

~~~powershell
Get-Process -Id 1234 | Select-Object Id, ProcessName, Handles
Get-Volume | Select-Object DriveLetter, FileSystemLabel, Size, SizeRemaining
~~~

To inspect specific file handles, use tools such as Process Explorer or Sysinternals Handle with appropriate privileges. Never apply Linux descriptor thresholds directly to Windows handle counts.

Cross-platform applications should export metrics under clear abstractions: application-managed open file channels, OS file descriptors on Unix, and OS handles on Windows.

## 15. Common causes of descriptor exhaustion

Frequent culprits:

- Failing to close `InputStream`, `OutputStream`, or `FileChannel`.
- Opening channels inside loops and closing only at process shutdown.
- Unbounded channel caches.
- Failing to close `WatchService` or directory watchers.
- Socket retries creating new connections while leaking old ones.
- Hung threads holding resources.
- Error paths throwing exceptions before `close`.
- File rotation creating new files while old writers retain unlinked files.
- A single request opening too many segments simultaneously.
- Pools lacking idle eviction or size bounds.

Tracking descriptors over time reveals leaks: open counts climbing steadily while throughput and concurrent requests stay flat.

## 16. Closing resources with try-with-resources

Java should use try-with-resources for types implementing `AutoCloseable`:

~~~java
import java.io.IOException;
import java.io.EOFException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class SegmentReader {
    static byte[] readHeader(Path path) throws IOException {
        ByteBuffer buffer = ByteBuffer.allocate(64);

        try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.READ)) {
            int zeroReads = 0;
            while (buffer.hasRemaining()) {
                int count = channel.read(buffer);
                if (count < 0) {
                    break;
                }
                if (count == 0) {
                    if (++zeroReads > 16) {
                        throw new IOException("No progress reading header");
                    }
                    Thread.yield();
                } else {
                    zeroReads = 0;
                }
            }
        }

        int length = buffer.position();
        if (length != 64) {
            throw new EOFException("Truncated header: expected 64 bytes, read " + length);
        }
        byte[] result = new byte[length];
        buffer.flip();
        buffer.get(result);
        return result;
    }
}
~~~

Try-with-resources ensures `close` runs whether the block finishes normally or throws an exception. If code must retain long-lived channels, ownership must be explicit: which component creates them, which closes them, and when channels are evicted from pools.

Do not swallow `IOException` on `close` without recording it. A close failure can signal a flush error or resource failure; handle it per durability contract.

## 17. Bounding open channels in the application

A file store may contain thousands of segments. Opening every segment simultaneously inflates descriptors, memory, and kernel state.

Control mechanisms:

- Open channels only when needed.
- Use bounded caches for hot segments.
- Enforce idle timeouts and eviction.
- Close channels when segments retire and no readers remain.
- Bound concurrent open files based on workload.
- Use semaphores or pools for backpressure.
- Avoid opening file descriptors in constructors of objects with unclear lifetimes.
- Track cache hits/misses, open/close rates, and active channel counts.

If eviction closes a channel while a reader uses it, read failures occur. Use reference counting, leases, or lifecycle protocols to close only when zero borrowers remain.

## 18. Java example measuring capacity of a data root

Java NIO can look up the `FileStore` hosting a path:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

record DiskSnapshot(
        String root,
        String storeName,
        String storeType,
        long totalBytes,
        long usableBytes,
        long unallocatedBytes,
        Instant sampledAt) {

    static DiskSnapshot read(Path configuredRoot, Clock clock)
            throws IOException {

        Objects.requireNonNull(configuredRoot, "configuredRoot");
        Objects.requireNonNull(clock, "clock");

        if (!configuredRoot.isAbsolute()) {
            throw new IOException("Data root must be an absolute path");
        }

        Path realRoot = configuredRoot.toRealPath();
        FileStore store = Files.getFileStore(realRoot);

        return new DiskSnapshot(
                realRoot.toString(),
                store.name(),
                store.type(),
                store.getTotalSpace(),
                store.getUsableSpace(),
                store.getUnallocatedSpace(),
                Instant.now(clock));
    }

    double usableRatio() {
        if (totalBytes <= 0) {
            return Double.NaN;
        }
        return (double) usableBytes / (double) totalBytes;
    }
}
~~~

This example measures the filesystem containing an existing data root. Never use a relative path or an arbitrary temporary directory as a proxy for the data volume.

The `FileStore` API provides no portable inode metrics and does not replace quota/container checks. Supplement with OS or platform collectors.

## 19. Java example detecting low space

Absolute and ratio thresholds can be combined:

~~~java
record DiskThreshold(long criticalFreeBytes, double criticalFreeRatio) {
    DiskThreshold {
        if (criticalFreeBytes < 0
                || criticalFreeRatio < 0.0
                || criticalFreeRatio > 1.0) {
            throw new IllegalArgumentException("Invalid threshold");
        }
    }
}

final class DiskAlertPolicy {
    static boolean isCritical(
            DiskSnapshot snapshot,
            DiskThreshold threshold) {

        if (snapshot.usableBytes() <= threshold.criticalFreeBytes()) {
            return true;
        }

        double ratio = snapshot.usableRatio();
        return !Double.isNaN(ratio)
                && ratio <= threshold.criticalFreeRatio();
    }
}
~~~

This policy is illustrative. Production systems should define info/warning/critical levels, hysteresis to prevent flapping, and sustained durations before firing alerts.

Never delete data automatically just because free space is low. Runbooks must govern which data may be rotated, archived, compacted, or cleaned up.

## 20. Measuring file descriptors via Unix MXBean in Java

The JDK on Unix includes an extension for reading process descriptor counts:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.OperatingSystemMXBean;

import com.sun.management.UnixOperatingSystemMXBean;

record DescriptorSnapshot(long openCount, long maxCount) {
    double utilization() {
        if (maxCount <= 0) {
            return Double.NaN;
        }
        return (double) openCount / (double) maxCount;
    }
}

final class DescriptorMonitor {
    static DescriptorSnapshot readUnixProcessDescriptors() {
        OperatingSystemMXBean bean =
                ManagementFactory.getOperatingSystemMXBean();

        if (bean instanceof UnixOperatingSystemMXBean unixBean) {
            return new DescriptorSnapshot(
                    unixBean.getOpenFileDescriptorCount(),
                    unixBean.getMaxFileDescriptorCount());
        }

        throw new UnsupportedOperationException(
                "Unix file descriptor MXBean is not available on this platform");
    }
}
~~~

`UnixOperatingSystemMXBean` is a JDK extension, not a portable Java SE API across all operating systems. On Windows, use an OS collector/PerfMon or appropriate native integration and distinguish total handles from file handles.

When packaging custom Java runtime images, ensure the `jdk.management` module is included. Otherwise, the collector may fail even while the main application runs normally.

## 21. Monitoring the system-wide file table

A process may remain well below its own limit while the OS file table nears exhaustion.

On Linux:

- `file-nr` reports allocated file handles and related kernel fields.
- On Linux, `file-nr` has three fields: allocated handles, allocated-but-free handles, and maximum limit. Collectors can estimate handles in use as the first field minus the second; retain raw data for kernel-version-specific diagnosis.
- `file-max` is the system-wide file handle limit.
- `EMFILE` typically indicates the process limit.
- `ENFILE` typically indicates the system-wide limit.

If multiple services open many files/sockets, errors can strike several processes simultaneously. In that case, raising `LimitNOFILE` for one service will not address the root problem.

Monitor both process utilization and system-wide utilization. Limits and semantics vary across kernels, containers, and platforms.

## 22. Recommended metrics to collect

A reference metric set:

| Metric | Type | Meaning |
| --- | --- | --- |
| storage_total_bytes | Gauge | Total volume capacity |
| storage_usable_bytes | Gauge | Usable capacity |
| storage_unallocated_bytes | Gauge | Unallocated capacity |
| storage_used_ratio | Gauge | Used space ratio |
| storage_inode_free | Gauge | Free inodes if supported by platform |
| storage_quota_remaining_bytes | Gauge | Remaining quota |
| storage_growth_bytes_per_second | Gauge | Usage growth rate |
| storage_time_to_reserve_seconds | Gauge | Time until reaching reserve |
| process_open_fds | Gauge | Open descriptors on Unix |
| process_max_fds | Gauge | Process descriptor limit |
| process_fd_utilization | Gauge | Descriptor utilization ratio |
| process_open_handles | Gauge | Total process handles on Windows |
| system_file_handles_in_use | Gauge | System-wide file handles in use; Linux collector computes from `file-nr` |
| system_file_handles_max | Gauge | System-wide file table limit if supported |
| file_open_failures_total | Counter | File/channel open failures |
| too_many_open_files_total | Counter | Classified `EMFILE`/`ENFILE` errors |
| app_active_file_channels | Gauge | Application-managed active channels |
| file_channel_open_total | Counter | Total channel opens |
| file_channel_close_total | Counter | Total channel closes |

Metrics unavailable on a given platform must be marked unsupported/absent rather than faked as zero. Document units, collector sources, scrape intervals, and precision limits.

## 23. Alerting on capacity and growth rate

Alert rules should combine:

- Free bytes below absolute reserve.
- Free percentage below threshold.
- Low free inodes.
- Low remaining quota.
- Short ETA to reserve.
- Sudden growth-rate spikes.
- Volume metrics frozen even while the application keeps writing.
- Mount switching read-only or filesystem reporting I/O errors.

Use hysteresis: for example, clear a warning only after free space rises above a recovery threshold sufficiently higher than the trigger threshold. This prevents constant flapping near boundaries.

Alerts must bind to specific mounts/paths. One full volume must not be masked by averaging across all volumes.

## 24. Alerting on file descriptors and handles

Key signals:

- `process_fd_utilization` exceeds threshold.
- Descriptor counts climbing steadily across multiple intervals.
- Open rate persistently exceeding close rate.
- `EMFILE` or `ENFILE` occurrences.
- `FileChannel`/connection pools reaching capacity.
- System-wide file table approaching limits.
- Windows handle count spiking abnormally or open-file collector nearing threshold.

Thresholds like 70% warning and 85% critical can serve as starting points, yet must factor in peak concurrency, bursts, and descriptors reserved for logging, metrics, networking, and recovery.

Do not wait until 100%. The application needs descriptors to write logs and report errors; complete exhaustion can cripple observability itself.

## 25. Diagnosing low storage space

When a capacity alert fires:

1. Identify the exact mount/volume hosting the affected path.
2. Compare total, usable, unallocated, and quotas.
3. Inspect inodes.
4. Review growth rate and ETA.
5. Identify fast-growing directories by data type.
6. Inspect logs, temp, backup staging, quarantine, and compaction outputs.
7. Check for unlinked-yet-open files.
8. Verify whether mounts turned read-only or threw I/O errors.
9. Estimate headroom required for upcoming commits/compaction.
10. Act according to retention and cleanup policies.

Never delete segment files simply because they are large or old. Always check manifests, reader pins, backups, and sync acknowledgements before cleanup.

## 26. Diagnosing rising file descriptors

When descriptor utilization climbs:

1. Identify the process and its soft/hard limits.
2. Measure descriptor counts over time.
3. List open descriptors and resource types.
4. Check for unlinked open files.
5. Inspect stuck threads/requests.
6. Verify streams/channels/sockets close properly.
7. Inspect channel caches and connection pools.
8. Compare open/close counters.
9. Check the system-wide file table.
10. Identify releases or load shifts coinciding with the trend.

If descriptors scale with requests and fail to drop after completion, suspect a leak. If descriptors hold steady near the limit, capacity planning may be insufficient.

## 27. Operating across Linux, Windows, and containers

Linux:

~~~bash
df -hT /var/lib/app/data
df -i /var/lib/app/data
findmnt -T /var/lib/app/data
ulimit -n
cat /proc/<pid>/limits
find /proc/<pid>/fd -mindepth 1 -maxdepth 1 -type l | wc -l
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
lsof +L1
~~~

Windows PowerShell:

~~~powershell
Get-Volume | Select-Object DriveLetter, FileSystemLabel, Size, SizeRemaining
Get-Process -Id 1234 | Select-Object Id, ProcessName, Handles
~~~

Containers:

- Verify actual volume mounts from inside the container.
- Inspect ephemeral storage quotas and writable layers.
- Check limits enforced by the runtime/orchestrator.
- Cross-check in-container numbers against node metrics.
- Never assume `df` inside a container reflects dedicated quotas.

Commands and fields differ across operating systems. Always inspect the right PID, container, and mount namespace.

## 28. Is raising limits always the answer?

Expanding storage or raising `nofile` limits can restore service, yet does not fix leaks or broken file lifecycles.

Before raising limits, determine:

- Which resource is growing and why.
- Expected peak usage under higher load.
- Whether kernel/process memory and resources are sufficient.
- Whether other services will be impacted.
- Whether open files/channels can be reduced via pooling or lazy opening.
- Whether rotation/compaction/archival can run per policy.
- Whether quotas need raising or actual volumes need expanding.

If raising `nofile`, update the right boundary: systemd service, container runtime, or process manager. Afterward, restart/reload properly and verify the limit on the live PID.

Never raise limits merely to mask an unresolved descriptor leak.

## 29. Alert handling runbook

An operational runbook may include:

1. Identify whether the alert covers byte capacity, inodes, quotas, descriptors, or the system-wide file table.
2. Identify service, PID, mount, container, and data root.
3. Check current level, trend, and ETA.
4. Assess operations soon needing headroom such as compaction, snapshots, and atomic publishing.
5. If disk is low, pause non-essential tasks per policy; preserve live data.
6. If descriptors are high, locate resource owners and handle gracefully.
7. Clean up only data eligible under manifest, retention, backup, and sync policies.
8. If expanding volumes or limits, execute via change-management procedures.
9. Monitor metrics afterward and verify headroom returns.
10. Document root cause, space/descriptors reclaimed, and preventive measures.

Never delete open files or kill data-writing processes merely to silence an alert. Never disable logging or integrity checks when storage is running low without an approved alternative.

## 30. Production readiness checklist for alerts

| Question | Required evidence |
| --- | --- |
| Is the data root's exact filesystem measured? | Mount/store identity |
| Are usable and unallocated space measured? | `FileStore`/OS metrics |
| Are inodes monitored? | Per-filesystem collector |
| Are quotas/container limits monitored? | Quota and orchestrator metrics |
| Is headroom reserved for atomic writes/compaction? | Peak space amplification |
| Are growth rate and ETA tracked? | Stable time series |
| Are unlinked-yet-open files covered? | Diagnostic runbook |
| Are process descriptors measured? | JMX/procfs/OS collector |
| Is the system-wide file table monitored? | Kernel metrics |
| Are Windows file handles distinguished? | Appropriate OS collector |
| Are open/close and active channel metrics tracked? | Application instrumentation |
| Do alerts fire before 100%? | Warning/critical headroom |
| Are hysteresis and per-volume alerting configured? | Alert rules |
| Have descriptor leaks and disk-full been tested? | Failure tests |
| Does the runbook protect live data? | Cleanup/retention checks |
| Were limits verified after deployment? | PID/container runtime evidence |

Early alerts for low storage space and open file limits must track the exact resources a file store consumes: byte capacity, inodes, quotas, container storage, process descriptors, and the system-wide file table. By additionally tracking growth rates, time-to-reserve, open/close rates, and `EMFILE`/`ENFILE` errors; setting thresholds based on headroom needed for atomic writes, compaction, and recovery; and pairing alerts with runbooks checking retention and ownership, systems can respond early before storage or file handle exhaustion disrupts the write path and recoverability.
