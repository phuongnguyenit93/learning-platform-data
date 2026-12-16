# Monitoring File Count, Storage Usage, and Growth Rate

A file-based store may run smoothly today yet gradually run into failures as file counts rise, storage approaches capacity, or write rates outpace cleanup. The application might run out of space while writing the journal, fail to create temporary files for atomic replacement, fail to complete snapshots, or spend excessive time scanning millions of directory entries. Therefore, monitoring file count, storage usage, and growth rate is part of reliability engineering, not merely checking how many GB remain on disk.

Three groups of signals must be tracked together:

- **File and directory counts:** indicate namespace scale, number of segments, temporary files, orphan files, and pressure on directory traversal.
- **Storage usage:** indicates logical data size, available filesystem capacity, and headroom before hitting limits.
- **Growth rate:** indicates whether storage usage is rising fast or slowly, which component drives the growth, and when capacity could run out if the trend continues.

This lesson belongs to module **DATA_PERSISTENCE_FILE_PERSISTENCE**: designing durable file-based data persistence in Java using `Path`, `Files`, record formats, and directory organization. It explains how to build an inventory, choose metrics, measure growth, forecast capacity, set up alerts, and handle incomplete data.

## 1. Why monitor file count, storage usage, and growth?

A file persistence system typically contains multiple types of artifacts:

- Data files containing records.
- Append-only journals or log segments.
- Indexes and metadata.
- Snapshots and manifests.
- Temporary files used for safe writes.
- Backup staging and committed backups.
- Quarantine files or files awaiting cleanup.

Each category has a distinct growth pattern and lifecycle. For example, segment count can grow even while total storage stays nearly flat; compaction can temporarily double disk usage; a cleanup bug can create millions of zero-byte files; or an error-looping log can grow faster than business data.

If you monitor only disk usage percentage, the following problems may go unnoticed:

- Too many small files slowing down directory scans or file opens.
- Exhausting filesystem inodes while free bytes remain.
- Staging directories accumulating uncleaned temporary files.
- Backups or snapshots growing faster than primary data.
- Small logical data files consuming large physical block allocations.
- Abnormal growth caused by retry loops or log storms.
- Enough free space for normal writes, but not enough temporary space for compaction.

Tracking all three signal groups helps distinguish scale issues, capacity issues, and data-generation rate issues.

## 2. Distinguishing file count, file size, and filesystem capacity

These three metrics are related but cannot substitute for one another.

| Metric | Meaning | How to obtain or source |
|---|---|---|
| File count | Number of directory entries that are files within scan scope | Inventory via `Files.walkFileTree` |
| Directory count | Number of directories within scan scope | Inventory via `FileVisitor` |
| Logical bytes | Total logical size of files | `BasicFileAttributes.size` or `Files.size` |
| Filesystem total | Total capacity reported by filesystem/provider | `FileStore.getTotalSpace` |
| Filesystem usable | Space usable by the JVM per provider | `FileStore.getUsableSpace` |
| Filesystem unallocated | Unallocated space per provider | `FileStore.getUnallocatedSpace` |
| Inode usage | Inode consumption if supported by the filesystem | OS exporter or OS tools |

For example, a sparse file may have a logical size of 10 GB while occupying only a fraction of physical blocks. Conversely, many small files can consume more metadata and block allocations than the sum of their contents.

Total logical bytes of files in a directory do not necessarily equal filesystem bytes used. Filesystem journals, metadata, reserved blocks, snapshots, compression, deduplication, hard links, and sparse files can all create discrepancies.

Therefore, monitor both application inventory and filesystem capacity simultaneously.

## 3. File counts must be classified

A single total count is usually insufficient for diagnosis. Classify files into operationally meaningful groups:

| Group | Examples | What to observe |
|---|---|---|
| Data | Record files, immutable segments | File count, logical bytes, creation rate |
| Journal | Append logs, WAL segments | Segment count, uncompacted segments, bytes |
| Index | Index pages, lookup tables | File count, size, rebuild backlog |
| Snapshot | Generations and manifests | Generation count, bytes, snapshot age |
| Temporary | Pending files, staging | Count, bytes, oldest age |
| Backup | Full/incremental backups | Generation count, bytes, retention |
| Quarantine | Corrupted or under-investigation files | File count, bytes, retention duration |
| Unknown | Files not matching any known type | Count and classification alert |

Preferably classify based on directory structure or application-managed metadata rather than file extensions alone. A `.tmp` file could be a valid active temporary write or an orphan from a previous crash; transaction IDs and state are needed to distinguish them.

Do not lump active temporary files together with orphan files awaiting cleanup. If possible, report active pending files, stale files, and unknown files separately.

## 4. How does file count affect performance?

Large file counts can increase overhead across several layers:

- Traversing directories and building inventories takes longer.
- Filename lookups can slow down when directories grow too large or filesystem metadata fragments.
- Startup recovery must inspect many artifacts.
- Backups must process many small files, increasing metadata operations.
- Cleanup and retention jobs generate many `stat`/`unlink` calls.
- File watchers can become overloaded by high event volumes.
- Too many simultaneously open files can hit file descriptor/handle limits.

Distinguish **existing file count** from **open file descriptor count**. File count reflects namespace scale; open handle count reflects process runtime resources. The two metrics can vary independently.

If the format allows, packing multiple records into target-sized segments indexed by offset can reduce file count. However, overly large segments can increase compaction cost, recovery cost, and lock scope. Choose sizes based on workload and measurement.

## 5. Tracking logical vs. physical capacity

### 5.1. Logical size

Logical size is the size a file reports for its content. In Java, it can be obtained from `BasicFileAttributes.size` or `Files.size`.

Logical size is suitable for:
- Estimating application-managed data.
- Tracking segment and snapshot sizes.
- Comparing manifests against stored artifacts.
- Estimating bytes to copy during file-format-level backup.

### 5.2. Allocated size

Allocated size is the actual blocks or storage allocated for a file. Java NIO does not provide a portable API to read allocated size across all filesystems.

Allocated size can differ from logical size due to:
- Sparse files.
- Compression.
- Deduplication.
- Block size and metadata overhead.
- Copy-on-write.
- Hard links and reflinks.
- Snapshots or storage virtualization.

If allocated size is needed, gather it from an appropriate OS exporter or tool and clearly document units, filesystem, and calculation method.

### 5.3. Filesystem capacity

`FileStore` provides total capacity, usable space, and unallocated space according to the provider. This is the appropriate source for tracking headroom on the filesystem hosting the store directory.

Keep in mind that a subdirectory may reside on a different mount point. Do not assume the root's `FileStore` covers all subdirectories if the system uses nested mounts. Configure and monitor each critical storage root or mount separately.

## 6. File inventory with Java NIO

For medium-sized stores, `Files.walkFileTree` and `BasicFileAttributes` can count files, directories, and logical bytes. By default, `walkFileTree` does not follow symbolic links unless `FOLLOW_LINKS` is passed.

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.FileVisitOption;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.EnumSet;

record Inventory(
    long regularFiles,
    long directories,
    long logicalBytes,
    long symbolicLinks,
    long otherEntries,
    long scanErrors,
    boolean overflow,
    boolean complete
) {}

final class InventoryVisitor extends SimpleFileVisitor<Path> {
    private long files;
    private long directories;
    private long logicalBytes;
    private long symbolicLinks;
    private long otherEntries;
    private long scanErrors;
    private boolean overflow;

    private void addBytes(long value) {
        try {
            logicalBytes = Math.addExact(logicalBytes, value);
        } catch (ArithmeticException ex) {
            logicalBytes = Long.MAX_VALUE;
            overflow = true;
        }
    }

    @Override
    public FileVisitResult preVisitDirectory(
            Path dir, BasicFileAttributes attrs) {
        directories++;
        return FileVisitResult.CONTINUE;
    }

    @Override
    public FileVisitResult visitFile(
            Path file, BasicFileAttributes attrs) {
        if (attrs.isSymbolicLink()) {
            symbolicLinks++;
        } else if (attrs.isRegularFile()) {
            files++;
            addBytes(attrs.size());
        } else {
            otherEntries++;
        }
        return FileVisitResult.CONTINUE;
    }

    @Override
    public FileVisitResult visitFileFailed(Path file, IOException error) {
        scanErrors++;
        return FileVisitResult.CONTINUE;
    }

    @Override
    public FileVisitResult postVisitDirectory(
            Path dir, IOException error) {
        if (error != null) {
            scanErrors++;
        }
        return FileVisitResult.CONTINUE;
    }

    Inventory result() {
        boolean complete = scanErrors == 0 && !overflow;
        return new Inventory(
            files, directories, logicalBytes, symbolicLinks,
            otherEntries, scanErrors, overflow, complete
        );
    }
}

final class InventoryScanner {
    static Inventory scanInventory(Path root) throws IOException {
        Path normalized = root.toAbsolutePath().normalize();

        if (Files.isSymbolicLink(normalized)
                || !Files.isDirectory(normalized, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Storage root is not a valid directory");
        }

        InventoryVisitor visitor = new InventoryVisitor();
        Files.walkFileTree(
            normalized,
            EnumSet.noneOf(FileVisitOption.class),
            Integer.MAX_VALUE,
            visitor
        );
        return visitor.result();
    }
}
~~~

This example uses a `record`, requiring Java 16 or newer; on Java 11, replace `Inventory` with an immutable class. The visitor continues after per-entry errors and returns `scanErrors` so the caller knows whether the inventory is complete.

`directories` includes the storage root itself because `preVisitDirectory` is invoked for the root. File count is the number of regular-file entries, not open file descriptors.

This is a best-effort scan, not a consistent snapshot. Files may be created, deleted, or modified during the scan. If `scanErrors` is greater than 0 or `overflow` is true, do not publish the figures as a complete total. Retain the most recent complete scan and expose the current scan status separately.

## 7. Do not follow symbolic links during default inventory

Following symbolic links can cause an inventory to:
- Escape the storage root.
- Count data outside the managed scope.
- Loop infinitely through symlink cycles.
- Double-count the same data.
- Access unintended filesystems or mount points.

Therefore, standard inventory scans should count symbolic links as a separate entry type without following them. If business logic requires scanning targets, do so in a separate step with an explicit policy and root/permission checks.

Hard links are a different case: multiple filenames can point to the same underlying content. Directory-entry-based inventory will count multiple names and sum logical sizes multiple times. `BasicFileAttributes.fileKey` may help identify files on some providers, but it can be null, non-portable, and is not a persistent identifier. If you need unique object counts or allocated bytes, use specialized filesystem tools.

## 8. Measuring capacity with FileStore

Java can read the capacity of the filesystem containing the storage root:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.FileStore;

record CapacitySample(
    String storeName,
    String storeType,
    long totalBytes,
    long usableBytes,
    long unallocatedBytes,
    double usableRatio
) {}

final class CapacityReader {
    static CapacitySample readCapacity(Path root) throws IOException {
        FileStore store = Files.getFileStore(root);
        long total = store.getTotalSpace();
        long usable = store.getUsableSpace();
        long unallocated = store.getUnallocatedSpace();

        double ratio = total > 0
            ? (double) usable / (double) total
            : 0.0;

        return new CapacitySample(
            store.name(),
            store.type(),
            total,
            usable,
            unallocated,
            ratio
        );
    }
}
~~~

`usableBytes` reflects space usable by the JVM per the provider; `unallocatedBytes` is unallocated space per the provider. These two values can differ due to quotas, reserved space, or permissions, or they may be equal depending on the filesystem.

Do not subtract `logicalBytes` from `totalBytes` to infer physical space used. `LogicalBytes` is the total file size seen by the application; `total`/`usable` are filesystem metrics. They have different scopes and semantics.

## 9. Minimum required metrics

A baseline metric set for each storage root may include:

| Metric | Type | Meaning |
|---|---|---|
| storage_files | Gauge | Current number of regular files |
| storage_directories | Gauge | Number of directories |
| storage_logical_bytes | Gauge | Total logical bytes |
| storage_temp_files | Gauge | Number of temporary files |
| storage_orphan_files | Gauge | Number of files identified as orphans |
| storage_file_store_total_bytes | Gauge | Total filesystem capacity |
| storage_file_store_usable_bytes | Gauge | Remaining usable capacity |
| storage_file_store_unallocated_bytes | Gauge | Unallocated capacity |
| storage_file_create_total | Counter | Total file creations |
| storage_file_delete_total | Counter | Total file deletions |
| storage_bytes_written_total | Counter | Total bytes written by the application |
| storage_bytes_deleted_total | Counter | Total logical bytes deleted |
| storage_inventory_scan_seconds | Histogram | Scan duration distribution |
| storage_inventory_scan_errors_total | Counter | Errors across scans |
| storage_inventory_last_success_timestamp | Gauge | Timestamp of most recent complete scan |
| storage_growth_bytes_per_second | Gauge | Estimated growth rate |

These names are suggestions. When integrating with Micrometer, Prometheus, or another metrics system, standardize naming conventions, units, and semantics.

## 10. How gauges, counters, and histograms differ

- **Gauge:** a value that can go up or down, such as current file count, usable bytes, or logical bytes.
- **Counter:** only increases over time, such as total bytes written, total files created, or scan error count.
- **Histogram:** distribution of a measurement over multiple observations, such as scan duration or created file size.

Do not use a counter for current storage usage because cleanup can reduce usage. Do not use a gauge for total file creations if you want to compute rates across scrapes; a counter is more appropriate.

Counters may reset on process restart. The metrics system must handle resets according to counter semantics and not misinterpret a reset as negative growth. For `bytes_written_total`, increment only by bytes whose write has completed according to the metric's definition; if you need to measure confirmed durable data, create a separate metric at the point of successful force/commit.

## 11. Tracking growth rate

Storage growth rate over a time interval:

\[
GrowthRate = \frac{Size(t_2)-Size(t_1)}{t_2-t_1}
\]

If size is in bytes and time is in seconds, the result is bytes/second.

Example:
- At 08:00: 120 GB.
- At 12:00: 124 GB.
- Increased by 4 GB over 4 hours.
- Average rate is 1 GB/hour.

You can calculate per day or week to reduce noise. Track multiple windows:
- 5 minutes or 15 minutes to detect bursts.
- 1 hour to observe intraday load.
- 24 hours to see daily growth.
- 7 days or 30 days for capacity planning.

A short window can be skewed by compaction or cleanup. An overly long window can hide a newly started growth incident.

## 12. Net growth differs from gross write rate

Net growth is the change in stored capacity:

~~~text
Net growth = Current logical bytes - Previous logical bytes
~~~

Gross write rate is the total bytes the application writes during an interval, including data later deleted or overwritten.

Example:
- 100 GB appended.
- 80 GB of old segments compacted and deleted.
- Net storage grows by only 20 GB.
- Gross write remains 100 GB or higher depending on how it is measured.

The two metrics answer different questions:
- Net growth helps forecast when the store will fill up.
- Gross write helps estimate write workload, bandwidth, media wear, and backup volume.

Measure both the bytes-written counter and logical-bytes inventory if the system requires both capacity planning and workload diagnosis.

## 13. Computing growth rate from two inventory runs

Example computing growth rate from two samples:

~~~java
import java.time.Duration;
import java.time.Instant;

final class GrowthCalculator {
    static double growthBytesPerSecond(
            long previousBytes,
            Instant previousAt,
            long currentBytes,
            Instant currentAt) {

        if (previousBytes < 0 || currentBytes < 0) {
            throw new IllegalArgumentException("Storage size cannot be negative");
        }

        Duration elapsed = Duration.between(previousAt, currentAt);
        if (elapsed.isZero() || elapsed.isNegative()) {
            throw new IllegalArgumentException("Invalid time interval");
        }

        double seconds = elapsed.getSeconds()
            + elapsed.getNano() / 1_000_000_000.0;

        double deltaBytes = (double) currentBytes - (double) previousBytes;
        return deltaBytes / seconds;
    }
}
~~~

Negative values can occur when compaction, retention, or cleanup reduces logical bytes. Do not clamp negative values to zero in raw data, as that loses information. When forecasting filesystem time-to-reserve, use only positive and sufficiently stable rates of usable-space decrease.

Both samples must belong to the same storage root, classification scope, and unit. Never take logical bytes in the first sample and compare against allocated bytes in the second.

## 14. Smoothing growth data

A single scan can exhibit large swings due to:
- A backup just completed.
- Compaction replacing multiple segments.
- A retention job deleting old data.
- A temporary snapshot created and then released.
- Temporary files created during the scan.
- The previous scan being incomplete.

Do not forecast capacity based on a single pair of samples. You can use:
- Moving average.
- Exponential moving average.
- Median of daily growth rates.
- Peak-hour growth percentiles.
- Seasonal baselines by day of week.

Store both raw samples and smoothed rates so operators know what data produced the forecast. Do not over-smooth to the point of hiding a dangerous burst.

## 15. Forecasting time to capacity threshold

To forecast when the filesystem will reach a threshold, use the rate of decrease of usable space on the same `FileStore`. If current usable space is U, the required reserve is H, and usable space is decreasing at a positive rate R:

\[
TimeToReserve \approx \frac{U-H}{R}
\]

If only the application's logical-byte growth rate is available, the calculation is only a rough estimate: logical bytes exclude all metadata, snapshots, block allocations, and other processes' data. Do not mix logical growth rate with filesystem usable bytes and treat the result as an accurate forecast.

Example:
- Usable space remaining: 300 GB.
- Required reserve: 50 GB.
- Usable space decreasing at an average of 10 GB/day.
- Linear forecast: roughly 25 days until reaching reserve.

This is an estimate, not a guarantee. Forecasts must consider:
- Space reserved for compaction.
- Copy-on-write snapshots growing as the source changes.
- Backup staging needing additional space.
- Reserved blocks and quotas.
- Seasonal or peak-hour growth.
- Whether retention deletes old data on schedule.

Forecast time to an operational threshold, such as 15% remaining usable space, instead of waiting for zero.

## 16. Tracking headroom and reserve capacity

Headroom is the capacity that must remain for the system to keep operating while processing new data and background work.

Estimate separately for:
- Normal record writes.
- Journal appends until the next checkpoint.
- Atomic replacement requiring temporary file and old target to coexist briefly.
- Compaction reading old segments and writing new ones.
- Copy-on-write snapshots retaining old blocks.
- Backup staging needing room for unpublished artifacts.
- Recovery needing space to rebuild indexes or quarantine corrupted files.

A store with 10% free space may still be insufficient if compaction requires an additional 40% of the largest segment's size. Headroom should be calculated from the most space-intensive operation and maximum committed scale.

You can set an internal reserve for emergency operations, but do not assume filesystem reserved capacity is always dedicated to the application. Verify OS and quota semantics.

## 17. Tracking temporary and orphan file counts

Temporary files are a normal part of safe replacement, compaction, and backup staging. Risk arises when temporary files persist longer than their transaction state permits.

Recommended metrics:
- Current temporary file count.
- Total logical bytes of temporary files.
- Age of the oldest temporary file.
- Temporary file counts by pending/active/stale state.
- Successful and failed cleanup counts.
- Quarantined orphan file count.

Do not delete a file solely because its name ends in `.tmp` or its age exceeds a threshold. The file may belong to a long-running transaction. Cross-check transaction IDs, locks, journals, or manifests to confirm the file is no longer referenced.

An identified orphan file should go through a quarantine or audited cleanup workflow rather than immediate deletion if crash investigation is needed.

## 18. Tracking journal and segment backlog

For append-only logs, useful indicators include:
- Number of active segments.
- Number of sealed but uncompacted segments.
- Total bytes of uncheckpointed segments.
- Last committed sequence.
- Last snapshotted sequence.
- Age of the oldest unprocessed segment.
- Append rate in bytes/second.
- Compaction rate in bytes/second.
- Difference between append rate and compaction rate.

If the append rate exceeds the compaction rate over an extended period, backlog and storage usage will grow. Alert before the journal consumes all headroom.

Do not monitor only total journal bytes. A few very old segments can get stuck due to references, snapshots, or cleanup errors even when total bytes are still small.

## 19. Monitoring backups and snapshots separately

Do not combine backup size into primary logical bytes. Track separately:
- Snapshot count.
- Snapshot bytes or changed-block usage if provided.
- Snapshot age.
- Backup generation count.
- Full/incremental dependency chain.
- Daily backup bytes.
- Backup retention expiry.
- Backup staging bytes.
- Backup verification failures.
- Backup completion duration.
- Most recent restore test and outcome.

Copy-on-write snapshots can grow according to blocks modified since capture. An old snapshot with few changes may remain small; a recent snapshot under heavy write load can grow rapidly. Track both snapshot age and size.

## 20. Monitoring inodes and non-byte limits

A filesystem can run out of inodes before running out of bytes. This commonly happens when an application creates massive numbers of small files.

When inodes are exhausted, new file creation can fail even though `FileStore` still reports substantial usable bytes. Portable Java NIO has no standard API to read inode usage across all platforms.

Collect inode metrics from an OS exporter or filesystem tools where supported. On Windows, concepts and limits differ from POSIX; monitor equivalent volume, directory, and quota limits.

Beyond inodes, monitor:
- Open file descriptors/handles.
- User or project quotas.
- Volume capacity limits.
- File counts per directory if the workload is sensitive to directory size.
- Object storage or backup service limits.

## 21. Designing metrics without excessive cardinality

Do not create a time series per file or per record. If each file has its own label, series counts can scale with file counts and turn the monitoring system itself into a bottleneck.

Use labels with bounded value sets:
- `storage_root`: primary, journal, backup.
- `artifact_kind`: data, index, temp, snapshot.
- `environment`: dev, staging, production.
- `node` or `instance` within a bounded deployment count.

Avoid labels like:
- `full_path`.
- `file_name`.
- `record_id`.
- `request_id`.
- unbounded user-provided strings.

If you need to investigate a specific file, record the path or artifact ID in structured logs/audit events with appropriate sampling and retention, not in metric labels.

## 22. Scan cadence and inventory cost

Scanning the entire file tree every second is expensive and can add metadata load to the very store being monitored.

You can combine:
- Event counters updated when the application creates/deletes files.
- Periodic inventory scans to reconcile counters.
- Less frequent deep scans.
- Per-partition or per-generation scans.
- Separate inventory of temp, quarantine, and staging directories.
- OS exporters for filesystem capacity and inodes.

Event counters are fast but can drift if a process crashes after modifying files before updating metrics. Inventory scans reconcile drift but are costly and not strictly consistent while writers are active.

Choose cadence based on store scale, metadata cost, and growth rate. Record scan duration to know whether monitoring itself is becoming too heavy.

## 23. Ensuring scan metrics are not misinterpreted

An inventory result should include:
- Scan start time.
- Scan finish time.
- Scan duration.
- Scanned root.
- File and byte counts.
- Access error count.
- Overflow flag.
- `complete` status.
- Figures from the most recent complete scan.

If part of a directory cannot be read, the returned file count is only a partial count. Do not overwrite authoritative gauges with partial numbers without tagging status. If a scan is interrupted midway, operators must know the metrics are incomplete.

Scanning while writers are active may observe files at different points in time. For data needing exact per-generation counts, scan immutable generations or committed manifests instead of the entire mutating directory.

## 24. Capacity dashboards should answer operational questions

A useful dashboard should help operators answer:
- How many usable bytes remain on each storage root?
- How many files and logical bytes exist per artifact kind?
- What are the 1-hour, 24-hour, and 7-day growth rates?
- How much time-to-threshold remains?
- Are temp/orphan files growing abnormally?
- Is journal backlog growing faster than compaction?
- Are snapshots and backups consuming the majority of space?
- Was the latest inventory scan complete?
- Are scan duration and scan errors increasing?
- Are inodes or quotas approaching limits?

A dashboard layout can be organized into:
1. Capacity summary by filesystem.
2. File count and logical bytes by artifact kind.
3. Growth rate and forecast.
4. Temp/orphan/journal backlog.
5. Snapshot/backup retention.
6. Inventory health and scan errors.

Always display units clearly: bytes, KiB, MiB, GiB, or TiB. Do not mix decimal GB with binary GiB in the same chart without labeling.

## 25. Designing alerts by threshold and trend

Alerts based solely on percent-full can arrive too late under rapid growth. Combine:
- Absolute usable bytes.
- Usable percentage.
- Time-to-threshold.
- Growth anomalies.
- File count growth.
- Inode/quota usage.
- Scan completeness and age.

Illustrative threshold examples:

| Level | Example condition | Action |
|---|---|---|
| Warning | Usable below 25% or forecast hits reserve within 14 days | Inspect trends, retention, and capacity expansion plan |
| High | Usable below 15% or forecast hits reserve within 7 days | Inspect journals, backups, snapshots, and cleanup |
| Critical | Usable below 8% or forecast hits reserve within 24 hours | Trigger emergency capacity procedure |
| Monitoring failure | No complete scan for more than 2 cycles | Investigate permissions, scan timeouts, or exporter errors |

These thresholds are examples only. Calibrate them based on maximum capacity, storage provisioning lead time, compaction duration, and reserve needed for recovery.

Alerts should include hysteresis or a sustained duration to avoid flapping around thresholds. However, when facing disk exhaustion within minutes, do not delay alerts merely to reduce noise.

## 26. Detecting abnormal growth

Detectable patterns:
- File count spikes while bytes grow little: potentially creating too many small files.
- Bytes grow fast while file count stays steady: large logs or segments growing.
- Prolonged growth in temp bytes: stalled transactions or cleanup failure.
- Journal bytes growing while snapshots/checkpoints stall: backlog.
- Sudden jump in backup bytes: changes in retention, deduplication, or backup scope.
- Sharp drop in logical bytes: major cleanup/compaction or incomplete scan.
- Usable bytes dropping faster than logical bytes grow: snapshots, metadata, other files, or filesystem activity outside the store.

Set rate and baseline alerts suited to business cycles. Before concluding a leak, check scan completeness, mount boundaries, and retention configuration changes.

## 27. Capacity forecasting and expansion planning

Capacity planning needs to answer:
- When will reserve be reached?
- How long does provisioning more storage take?
- Can usage be reduced via retention/compaction?
- Can partitions be migrated to another volume?
- Are backups and snapshots consuming more than expected?
- After scaling capacity, are higher throughput or IOPS also needed?

Linear forecasting fits only relatively stable workloads. For seasonal or campaign-driven growth, use peak windows and load scenarios.

Establish at least three scenarios:
- Normal: average growth rate.
- Busy: high-percentile or peak-hour growth rate.
- Worst credible: observed burst or maximum committed load.

Do not wait until a filesystem is full to expand. Provisioning workflows have lead times and require testing mounts, permissions, backup paths, and new capacity before moving data.

## 28. Procedure for handling capacity alerts

When an alert fires:

1. Identify the storage root and actual filesystem.
2. Check usable bytes, total bytes, quotas, and inodes.
3. Verify whether the inventory scan is complete.
4. Compare file count and logical bytes against previous samples.
5. Break down by data, journal, index, temp, snapshot, and backup.
6. Review growth rate and time-to-reserve.
7. Check compaction, backup, retention, and cleanup jobs.
8. Determine whether files are active or orphaned before deleting.
9. Perform cleanup or expansion per approved runbooks.
10. Verify usable space and business operations afterward.
11. Document the incident, root cause, and preventive actions.

Do not delete journals, manifests, or snapshots solely because they occupy a lot of space. They may be required for recovery or be dependencies in a backup chain.

## 29. Testing the monitoring system

Monitoring must also be tested:

- Create files and verify file count increases.
- Write additional bytes and verify logical bytes increase.
- Delete files and verify metrics decrease on the next inventory run.
- Create a symlink and verify the scanner does not escape the root.
- Create an unreadable file and verify `scanErrors` increments and `complete=false`.
- Simulate overflow or counter limits.
- Create active and orphan temporary files to test classification.
- Run compaction and verify net growth can be negative.
- Fill a controlled test volume or quota to test alerts.
- Revoke read permission on a directory to verify the monitoring-failure alert.
- Test time-to-reserve with negative, zero, and positive usable-space consumption.
- Verify dashboards do not display partial scans as official metrics.

Never attempt to fill a production filesystem to test alerts. Use test volumes, quota tests, or metric injection.

## 30. Principles to uphold in source code

- Track file count, directory count, logical bytes, and filesystem capacity separately.
- Classify data, journal, index, temp, snapshot, backup, and quarantine.
- Do not treat logical bytes as allocated bytes.
- Do not follow symbolic links during default inventory scans.
- Attach `complete` status and scan error counts to every inventory result.
- Do not replace authoritative metrics with partial scans.
- Monitor usable space, unallocated space, inodes, and quotas where supported.
- Measure gross write rate alongside net growth.
- Compute time-to-reserve from sufficiently stable trends.
- Maintain headroom for atomic replacement, compaction, snapshots, and recovery.
- Monitor temp/orphan files and journal backlog separately.
- Do not create metric labels per file or per record.
- Use event counters combined with inventory reconciliation.
- Test scan duration, permission failures, and alert behavior.
- Clean up files only after verifying transaction state and dependencies.
- Periodically review capacity forecasts against actual growth.

Tracking file count reveals namespace scale and metadata pressure; tracking storage usage shows the headroom the filesystem still provides; tracking growth rate helps forecast when the system will hit operational thresholds. By combining completeness-aware inventories, per-artifact-type metrics, `FileStore`/OS capacity, growth trends, and time-to-reserve alerts, applications can detect file leaks, journal backlogs, snapshot bloat, and exhaustion risks early before writes or recovery fail.
