# Controlling Log, Heap Dump, and Diagnostic Recording Disk Usage

## 1. Why Does Diagnostic Storage Need Its Own Budget?

Logs, heap dumps, thread dumps, JFR recordings, core dumps, and temp files are essential during operations. Yet they can grow rapidly—especially when the system hits an incident. A heap dump can roughly equal or exceed live heap size depending on contents and format; a core dump can reflect most of the process address space; retry logs or repeated stack traces can add gigabytes in minutes.

Without budgets and retention, diagnostics can fill the filesystem, preventing the application from writing business data, capturing subsequent dumps, or restarting. In containers, temp files and logs can compete for the same container/node ephemeral storage. On shared volumes, one service can exhaust disk space for another.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, disk capacity is a runtime resource that must be budgeted, monitored, and reclaimed. Manage all of these concurrently:

- Free bytes on each filesystem/volume.
- Remaining inodes or file counts available for creation.
- Size of active logs, archives, and files awaiting compression.
- Reserve space for writing heap dumps, JFR recordings, core dumps, or thread dumps.
- Size and age of temp files, uploads, exports, and caches.
- Write throughput, I/O latency, and impact on running workloads.

The goal is ensuring diagnostics can run when needed without turning an application issue into a storage outage.

## 2. Budgeting Disk Per Filesystem

Never establish one machine-wide number and assume all files share one pool of space. Logs, temporary directories, application data, container writable layers, and mounted volumes can sit on separate filesystems, each with its own quotas and limits.

A budgeting model:

\[
D_{required} =
D_{active\ logs} + D_{archives} + D_{temp} +
D_{heap\ dumps} + D_{JFR} + D_{core} +
D_{application} + D_{headroom}
\]

This is a planning model, not an OS accounting formula. Build a table per mount point and verify which filesystem hosts each file group.

| File Group | Growth Source | Required Policy |
|---|---|---|
| Active logs | Request, error, audit, and debug logs | Rotation, log-level caps, retention |
| Archived logs | Rotated and compressed files | `maxHistory`, `totalSizeCap`, offloading |
| Heap dumps | OOM or manual capture | Sized to heap, capped copy count |
| JFR recordings | Profiling, incident capture | Duration, max size, retention |
| Core dumps | Native/JVM or OS crashes | Core limits, quotas, access permissions |
| Thread dumps | Manual or automated capture | Capture count, size, retention |
| Temp files | Uploads, exports, sorts, caches | TTL, ownership, cleanup, and quotas |
| Application data | Business files, indexes, spools | Dedicated quotas and lifecycles |

### 2.1. Reserving for incident scenarios

Normal steady-state capacity is insufficient to judge filesystem safety. On OOM or crash, heap/core dumps can demand multiple gigabytes immediately. Estimate sizes from real configurations and workloads, and preserve enough headroom for the largest artifact you need to capture.

Illustrative budget:

| Item | Projected Capacity |
|---|---:|
| Active logs | 2 GiB |
| Compressed log archives | 8 GiB |
| Active temp/export files | 4 GiB |
| One heap dump | 6 GiB |
| JFR and thread dumps | 1 GiB |
| Operational headroom | 5 GiB |
| Reference total budget | 26 GiB |

These numbers merely illustrate how to sum budgets. Real heap dumps may exceed estimates, log compression temporarily needs space for both raw and compressed files, and temp files scale with concurrency. Verify real sizes in representative environments.

### 2.2. Headroom and time-to-full

Monitor not just percentage used, but consumption rate. A volume with 30% free space growing at 2 GiB/minute may fill before operators can respond.

Estimate:

\[
T_{to\ full} \approx
\frac{D_{available} - D_{reserve}}{R_{growth}}
\]

Where:

- \(D_{available}\) is currently available space.
- \(D_{reserve}\) is required operational headroom.
- \(R_{growth}\) is capacity growth rate in bytes/second or bytes/hour.

This estimate requires using an appropriate rolling window and accounting for bursts. If growth rate is zero or negative, never treat the output as a guarantee. Alert on absolute thresholds, percentages, and estimated time-to-full together.

## 3. Monitoring Capacity and Inodes

Byte capacity and inodes are separate limits. A filesystem can have gigabytes free yet fail to create new files because inodes are exhausted—especially when applications create millions of small files or fail to clean up temp files.

On Linux, common diagnostic commands:

~~~bash
df -h
df -i
du -xhd1 /var/log
du -xhd1 /tmp
find /var/log -type f -printf '%s %p\n' | sort -nr | head
~~~

Meaning:

- **df -h** checks block usage by filesystem.
- **df -i** checks remaining inodes.
- **du** finds directories consuming space.
- Listing large files locates abnormal artifacts, though care is needed with mount points and permissions.

On Windows, inspect volumes with storage management tools or PowerShell:

~~~powershell
Get-Volume
Get-ChildItem -LiteralPath 'C:\app\logs' -File -Recurse |
    Sort-Object Length -Descending |
    Select-Object -First 20 FullName, Length
~~~

Commands are platform examples. In production, use tools with appropriate permissions, scope scans tightly, and avoid heavy filesystem traversals while the system is already overloaded.

### 3.1. Monitoring per mount point

Dashboards should have a dedicated row for each critical filesystem:

- Total bytes and available bytes.
- Used percentage and reserve/headroom.
- Inodes used/available.
- Growth rate over time.
- I/O throughput, latency, and queue depth where available.
- Top directories or file categories by size.

Do not sum capacities across mount points into one number while ignoring separate quotas. A full log filesystem cannot borrow space from a separate data filesystem.

### 3.2. Free space does not guarantee healthy I/O

A filesystem may have plenty of free space while storage latency is severe due to IOPS saturation, writeback, or failing hardware. Conversely, I/O can be fast while capacity approaches exhaustion.

Track capacity, inodes, and I/O latency together. With synchronous logging or large heap dumps, high write latency can stall requests or prolong OOM handling.

## 4. Log Rotation and Retention

Log files grow endlessly without rotation. Rotation splits logs by time or size to bound active files and enable retention.

A typical log policy specifies:

- Maximum active file size.
- Time-based rotation interval.
- Number of retained archives or retention days.
- Maximum total size of archives.
- Archive compression and limits on concurrent compression jobs.
- Rules for deleting or offloading old files.
- Behavior when the filesystem nears full or writes fail.

### 4.1. Size- and time-based rotation

Time-based rotation makes it easy to correlate events by date/hour. Size-based rotation stops a single file from growing unboundedly during traffic spikes. Combining both gives stronger control.

Illustrative Logback configuration:

~~~xml
<appender name="ROLLING" class="ch.qos.logback.core.rolling.RollingFileAppender">
    <file>/var/log/my-service/application.log</file>
    <rollingPolicy class="ch.qos.logback.core.rolling.SizeAndTimeBasedRollingPolicy">
        <fileNamePattern>/var/log/my-service/application.%d{yyyy-MM-dd}.%i.log.gz</fileNamePattern>
        <maxFileSize>100MB</maxFileSize>
        <maxHistory>14</maxHistory>
        <totalSizeCap>5GB</totalSizeCap>
    </rollingPolicy>
    <encoder>
        <pattern>%date %-5level [%thread] %logger - %msg%n</pattern>
    </encoder>
</appender>
~~~

Verify configurations against your exact Logback version and appender structure. **maxHistory** bounds history by rotation intervals, while **totalSizeCap** caps total archive size per the rolling policy contract. Archives undergoing compression and active files must still fit inside your disk budget.

Never set the archive cap equal to the headroom reserved for heap dumps. Both groups need independent quotas or reserves.

### 4.2. Application-managed vs. external rotation

Two common models exist:

- **Application-managed rotation:** the logging framework rotates files it owns.
- **External rotation:** the OS or an agent renames/rotates files, such as `logrotate`.

Avoid letting both mechanisms manage the same file without explicit coordination. External rotation on Unix can rename an open file; the process keeps writing to the old file descriptor until closed/reopened. The renamed file can continue growing while no longer visible under the active name. On Windows, renaming/deleting open files behaves differently and can be rejected depending on sharing modes.

When using external rotation, configure reopen signals or appropriate logger reopening. When the framework manages rotation, prevent external tools from deleting files held open by appenders.

### 4.3. Compression also consumes space

During archive compression, both the original file and the compressed file coexist temporarily. If multiple files compress concurrently, peak disk usage can exceed final archive sizes.

Bound concurrent compression tasks, keep staging in the same filesystem when atomic renames are needed, and delete the original file only after the compressed file completes, passes verification, and closes. If compression fails, keep or move the original file per policy; never delete the sole remaining copy.

### 4.4. Controlling log volume from the application

Rotation cannot fix an application logging excessively. Enforce:

- Appropriate log levels by environment and component.
- Avoiding logging full payloads or repeated stack traces inside retry loops.
- Rate-limiting or aggregating repeated logs when dependencies fail.
- Sampling high-frequency debug logs.
- Never dropping mandatory audit/security logs merely to save space.
- Avoiding recursive logging when an appender hits write failures.

When disk is full, a logger reporting write failures back through itself can trigger an infinite loop. Use a safe fallback such as `stderr` or external telemetry outside the failing volume, rate-limited and without blocking request threads indefinitely.

## 5. Heap Dumps: Large and Sensitive Artifacts

Heap dumps capture object graphs, retained sizes, memory leaks, and point-in-time heap state. They can be massive and contain sensitive data like tokens, sessions, emails, request payloads, or business data.

HotSpot can generate heap dumps automatically on `OutOfMemoryError`:

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/diagnostics/heap
~~~

Manual dumps can be triggered using JDK tooling:

~~~bash
jcmd <pid> GC.heap_dump /var/diagnostics/heap/heap-incident.hprof
~~~

Exact syntax and options depend on JDK vendor/version; check `jcmd` help on the running runtime. Heap dumps can cause significant pauses, heavy I/O, and require space nearly equal to dumped heap data. Never point dump paths at small filesystems or nearly full volumes.

### 5.1. Budgeting space for heap dumps

Before enabling automatic dumps in production, verify:

- `-Xmx` and typical heap occupancy.
- Actual dump sizes from representative workloads.
- How many JVMs/containers might dump simultaneously.
- Whether dumps land on local ephemeral storage or persistent volumes.
- Whether dumps must be copied/offloaded to dedicated storage.
- Retention limits and post-analysis deletion procedures.

If multiple replicas OOM simultaneously, all may try writing dumps to a shared volume. A single dump might fit while concurrent dumps fill the volume. Enforce quotas, dump caps, and incident coordination.

### 5.2. Heap dump paths and access control

Place heap dumps in a dedicated diagnostics directory with restricted permissions. Never store dumps in public directories, web roots, or widely shared volumes. Enforce encryption at rest and access auditing per organizational data policies.

Filenames should include service, instance, timestamp, and an incident ID free of personal data. Example:

~~~text
heap-checkout-api-pod-a1b2-2026-12-04T103000Z.hprof
~~~

Never write heap dumps to the same filesystem needed for database journals or critical state if running out of space can break core operations.

### 5.3. Failed or out-of-space dumps

If a dump aborts due to disk full, the file may be incomplete and unusable. Never retry automatically in a loop: retrying heap dumps burns CPU, I/O, and space while the JVM is already in OOM.

Record capture success/failure, remaining space, and errors explicitly. Retain only completed artifacts per policy; partial files must be flagged and cleaned up once confirmed no writer remains active.

## 6. JFR Recordings, Thread Dumps, and Core Dumps

### 6.1. Java Flight Recorder

JFR files are normally smaller than heap dumps, yet long recordings or high event volumes can still grow large. Cap recording duration and size.

Example:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=5m maxsize=256m filename=/var/diagnostics/jfr/incident.jfr
~~~

Or dump an active recording:

~~~bash
jcmd <pid> JFR.dump name=incident filename=/var/diagnostics/jfr/incident-snapshot.jfr
~~~

Commands and options depend on JDK version. Check `jcmd` JFR help and runtime documentation before use. For continuous recordings, configure max size, retention, or repository directories properly; never leave default recordings writing unboundedly into unmonitored filesystems.

### 6.2. Thread dumps

Thread dumps are typically smaller than heap dumps, yet taking them too frequently—especially with many virtual threads—can generate large files. Capture intentional snapshots spaced far enough apart to compare progress.

Example on supporting JDKs:

~~~bash
jcmd <pid> Thread.dump_to_file -format=plain /var/diagnostics/threads/threads-01.txt
~~~

To analyze virtual threads at scale, use JDK-appropriate dump formats rather than assuming traditional thread dumps capture all virtual threads. Cap retained snapshots and prune per retention.

### 6.3. Core dumps

Core dumps can be enormous because they capture process memory state at crash time. Size depends on address space size, core limits, OS, and dump filtering.

Determine:

- Where core dumps write and which process handles them.
- Core size limits and volume capacity caps.
- Naming, retention, and upload policies.
- Whether mappings or memory regions are excluded via OS configuration.
- Access permissions, encryption, and retention periods.
- Behavior when insufficient space exists for writing cores.

Never enable unbounded core dumps on nodes/containers with small ephemeral storage. Core dumps can hold secrets just like heap dumps.

## 7. Temp Files and Cleanup Lifecycles

Temp files are commonly created for uploads, exports, sorts, unpacking, compilation, report generation, or safe replacement writes. Without ownership and cleanup policies, temp files linger after requests finish, crashes occur, or pods terminate.

Every temp file needs:

- Owning component/creator.
- Creation time and purpose.
- Containing directory and quota.
- State (writing, complete, awaiting publish).
- TTL/retention.
- Cleanup rules across success, failure, cancellation, and process restart.

### 7.1. Creating temp files with Java NIO

Use temp-file creation APIs rather than constructing collision-prone names from timestamps or counters:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path createTemp(Path tempDirectory) throws IOException {
    return Files.createTempFile(
        tempDirectory,
        "checkout-export-",
        ".tmp");
}
~~~

Temp directories should be configured explicitly per service or workload. Never assume `java.io.tmpdir` has ample capacity or resides on an isolated filesystem. In containers, it may live on the writable layer or an ephemeral volume.

Create temp files in directories accessible only to the service. File/directory permissions should follow least privilege; if explicit POSIX permissions are needed, supply `FileAttribute` at creation time and check filesystem/provider support.

### 7.2. Cleanup with try/finally

If a file is needed only for a single operation, delete it in `finally`:

~~~java
Path temp = Files.createTempFile(tempDirectory, "export-", ".tmp");

try {
    generateExport(temp);
    uploadOrConsume(temp);
} finally {
    Files.deleteIfExists(temp);
}
~~~

This works only when all consumers finish before `finally` runs. If the file is handed off to another async task, transfer ownership explicitly and delete only after the final consumer finishes.

If cleanup fails, emit bounded metrics/logs and let a janitor handle it later. Never swallow cleanup errors silently.

### 7.3. Why deleteOnExit is insufficient

**File.deleteOnExit()** registers deletion only for normal JVM shutdown via shutdown hooks. It does not guarantee cleanup when processes are killed with `kill -9`, crash, lose node power, or have containers evicted abruptly.

In long-lived servers, registering millions of files with `deleteOnExit` retains registration metadata inside JVM memory until process exit. Never use it as the temp file lifecycle strategy for request or heavy batch workloads.

### 7.4. Cleanup on process restart

Shutdown cleanup is insufficient because shutdown hooks may not execute. Run a janitor on startup or on a schedule, taking care not to delete files actively used by other processes.

A safe policy can rely on:

- Component-specific prefixes.
- Dedicated directories per instance or job.
- Metadata/manifest files recording owner, creation time, and state.
- TTLs exceeding maximum valid execution durations.
- Locks/leases or active state checks to distinguish live files.
- Rate-limited batch deletion instead of scanning/wiping everything at once.

Never delete files solely because they end in `.tmp`. Active uploads or business files may use that suffix.

## 8. Staging Temp Files Before Publishing

A standard pattern writes to a temp file and moves it to the final name after completion. This prevents readers from seeing partially written destination files when the filesystem supports atomic moves.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

void publish(Path target, String content) throws IOException {
    Path directory = target.toAbsolutePath().getParent();
    Path temp = Files.createTempFile(directory, ".publish-", ".tmp");
    boolean moved = false;

    try {
        byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

        try (FileChannel channel = FileChannel.open(
                temp, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Key points:

- The temp file is created in the same directory to maximize the likelihood of sharing a filesystem.
- Writes loop until the `ByteBuffer` has no remaining bytes.
- `force` requests syncing temp file content and metadata.
- `ATOMIC_MOVE` requests an atomic namespace update if supported by the provider.
- If atomic move is unsupported, the call throws `AtomicMoveNotSupportedException`; never silently drop the atomic option while claiming identical guarantees.
- If `target` already exists, replacement semantics under `ATOMIC_MOVE` depend on the provider; this example targets a fresh nonexistent name. Design explicitly if atomically replacing existing files.
- Forcing the file does not automatically guarantee directory entry durability across power loss; that may require native/platform-specific mechanisms.
- `finally` deletes `temp` if publishing fails, yet a janitor is still needed for leftover files if the process is killed.

This is an illustrative file-publish pattern. Critical data requires recovery protocols and testing on the actual deployment filesystem.

## 9. Temp Capacity in Uploads, Exports, and Archive Processing

Temp storage scales with concurrency and data size, not request count alone.

Initial estimate:

\[
D_{temp,peak} \approx
N_{concurrent} \times S_{temp,per\ task} + D_{stale}
\]

Where \(N_{concurrent}\) is concurrent task count, \(S_{temp,per\ task}\) is peak temp capacity per task, and \(D_{stale}\) is leftover files from failed tasks or prior processes.

For example, 20 concurrent exports each needing 500 MiB of staging require roughly 10 GiB before headroom and stale files. When compressing or decompressing, account for input, output, and staging coexisting simultaneously.

### 9.1. Limiting uploads before writing temp files

Inspect `Content-Length` when present, yet never trust headers alone because streaming/chunked requests may omit or misstate them. Count actual bytes received and abort when limits are breached.

Enforce limits across layers:

- Max upload size per request.
- Max concurrent uploads.
- Max total staging capacity.
- Max upload duration and idle timeout.
- Max file and archive entry counts.
- Max decompressed size to block archive bombs.
- Per-tenant or per-user quotas where appropriate.

When limits are exceeded, abort the request, close streams, and delete temp files per ownership. Never keep writing to the filesystem only to check space after exhaustion.

### 9.2. Limiting exports and batch jobs

Large exports should write via streaming/chunking rather than buffering everything in heap. However, streaming to temp files still consumes disk. Cap concurrent exports, result TTLs, max file size, and total staging capacity.

If users download files asynchronously after completion, define artifact retention and deletion rules after download or expiration. Never keep files indefinitely simply because download completion is unknown.

## 10. Logs and Temp Files in Containers

Inside containers, locations like `/tmp`, application working directories, and `stdout`/`stderr` can carry distinct storage semantics.

- Writing files to the writable layer consumes container/node ephemeral storage.
- **`emptyDir`** provides Pod-scoped temporary storage; its medium and size limits govern space accounting.
- **`emptyDir`** backed by memory consumes the memory budget rather than regular disk budgets.
- Persistent volumes have separate quotas, capacities, and lifecycles.
- `stdout`/`stderr` logs may be collected and stored at the node level by runtimes/agents; applications do not directly manage retention of those node log files.
- Heap dumps inside containers need mounted volumes with sufficient capacity and write permissions.

In Kubernetes, you can set `ephemeral-storage` requests/limits and temp volume size caps where supported. Exceeding limits or triggering node disk pressure can cause container/Pod eviction. Exact accounting depends on runtime, filesystem layout, and Kubernetes version; never infer limits solely from visible container filesystem capacity.

### 10.1. Choosing where to store diagnostics

Prefer a dedicated mounted diagnostics path with its own quota and retention. Never place heap dumps next to database data or critical files if filling that shared volume would break operations.

When offloading dumps to object storage, cap concurrent uploads, timeouts, retries, and local staging. Delete local artifacts only after upload confirmation and checksum/metadata verification per policy.

### 10.2. Logs to stdout or files?

In containerized environments, logging to `stdout`/`stderr` lets runtimes or log agents manage collection and rotation. However, space is still consumed on the node or logging backend; coordinate retention and quotas at the platform level.

If logging to files inside containers, clarify who rotates, who collects, who deletes, and which filesystem hosts the files. Avoid duplicating full log volumes to both files and `stdout` unless clearly justified, as doing so doubles consumption.

## 11. Memory-Mapped Files and Disk Space

Memory mapping maps a file region into a process's address space. Calling `map` does not create a duplicate file copy on disk. Filesystem usage reflects the file's size; file-backed pages load into RAM/page cache on access.

Distinguish between:

- **Disk usage:** file size and allocated filesystem blocks.
- **Virtual address space:** address range reserved for the mapping.
- **Resident pages/page cache:** file-backed pages currently in RAM.
- **Temporary mapped files:** temp files still consuming disk until deleted and reclaimed by the filesystem.
- **Deleted-but-open files:** files unlinked from directories whose descriptors/mappings remain open; blocks can stay allocated until the final handle closes.

Thus, deleting a filename does not always free disk space immediately if a process retains file descriptors or mappings. On Linux, `lsof +L1` or inspecting `/proc/<pid>/fd` reveals deleted-but-open files; equivalent tools vary by OS.

### 11.1. Mapped files and page cache

A 10 GiB file can be mapped without making all 10 GiB resident immediately. Yet the file still occupies disk blocks, and the accessed working set grows page cache/RSS.

Do not double-count mapped files in disk budgets simply because they are mapped, and do not ignore the backing file's disk usage. If creating temporary mapped files, clean them up once all mappings/handles are no longer used.

### 11.2. Deleting mapped files

On Unix-like systems, unlinking an open file removes its directory entry while data persists until all related descriptors/mappings are released. On Windows, deleting or renaming open files can be blocked depending on sharing modes.

Never rely on `unlink` as a portable way to immediately free mapped temp files. Close/unmap per API lifecycles, then delete files per platform semantics. Traditional `MappedByteBuffer` lacks a clear portable unmap API; `MemorySegment`/`Arena` on modern JDKs provides explicit scope closing for clearer lifecycle control.

## 12. Handling Near-Full or Full Filesystems

Applications need controlled behavior when writes fail due to exhausted space. Not every write failure is `ENOSPC`; you may hit `quota exceeded`, inode exhaustion, permission errors, or I/O errors.

An application response sequence:

1. Pause or reject non-essential file-creating tasks.
2. Preserve capacity for critical data and minimal alert logs if writable storage remains.
3. Avoid tight write-retry loops.
4. Stop repeating heap dumps/JFR captures if the filesystem is out of space; record capture failure.
5. Clean up temp files owned exclusively by the component and confirmed inactive.
6. Offload or prune archives according to approved retention.
7. Alert over channels independent of the full filesystem.
8. Restore admission once capacity and inodes return to safe levels.

Never delete audit logs or business data solely to free space without policy approval. Never delete files actively written by other processes or undergoing analysis. Log which files were deleted, why, and how much space was reclaimed.

### 12.1. Avoiding logging failure loops

When an appender fails to write logs, some configurations repeatedly emit errors through the logger itself. If appender errors route back into the same failing appender, they can loop and burn CPU.

Design bounded fallbacks:

- Report errors to `stderr` or an independent channel.
- Rate-limit repeated error notices.
- Avoid printing full stack traces on every write failure.
- Track metrics for appender failures and dropped logs.
- Distinguish droppable logs from logs needing an isolated durable audit path.

### 12.2. Never rely on pre-write free-space checks alone

APIs like **FileStore.getUsableSpace()** help telemetry and admission heuristics, yet values can change immediately after reading. Concurrent threads/processes can observe free space and collectively exceed quotas.

Always handle real errors from `write`/`flush`/`force`. If reserving space for dumps or transactions is necessary, build quota/reservation logic at the application or storage layer instead of relying on a single `getUsableSpace()` check.

## 13. Retention, Cleanup, and Offloading

Base retention on artifact type and purpose. Audit logs, application logs, heap dumps, JFR files, and temp exports should not share one default retention window.

| Artifact | Policy-Guided Retention | Deletion Condition |
|---|---|---|
| Debug logs | Short | Past investigation window |
| Application logs | Per operational requirements | Collected/backed up if needed |
| Audit/security logs | Per organizational policy | Eligible under compliance rules |
| Heap dumps | Per incident and access policy | Analyzed/offloaded, retention expired |
| JFR recordings | Per profiling needs | Results saved or expired |
| Thread dumps | Short, incident-scoped | Investigation complete |
| Temp uploads/exports | Short TTL | Consumer finished or job expired |
| Core dumps | Per incident/security policy | Analyzed and safely offloaded |

### 13.1. Offloading artifacts

Uploading dumps or log archives to object storage frees local disk, yet can introduce temp files and I/O. Require:

- Bounded concurrent uploads.
- Backoff retries and deadlines.
- Checksum or size verification.
- Encryption in transit and at rest.
- Least-privilege access controls.
- Deleting local files only after confirmed upload success.
- Retention policies both locally and remotely.

Never delete local files merely because an upload request returned "accepted" before the backend confirms durable object storage per contract.

### 13.2. Ownership-safe cleanup

Janitors must delete only files within namespaces they own. Check canonical/normalized paths to avoid escaping the root directory via path traversal or symlinks. Never follow symlinks unconditionally.

For active jobs, use locks/leases or manifests to protect active files. When leases expire, confirm the owner/process is no longer active per system mechanisms before deleting.

## 14. Diagnostic Storage Observability

Group metrics by volume and artifact category:

| Metric | Meaning |
|---|---|
| `filesystem_available_bytes` | Remaining usable bytes |
| `filesystem_used_ratio` | Fraction of blocks used |
| `filesystem_inode_available` | Remaining free inodes |
| `directory_size_bytes` | Directory usage by category |
| `active_log_bytes` | Size of active logs |
| `archived_log_bytes` | Total archive size |
| `temp_file_count` | Temp file count |
| `temp_file_bytes` | Total temp file bytes |
| `temp_file_oldest_age` | Age of oldest temp file |
| `diagnostic_dump_bytes` | Heap/JFR/core/thread dump size |
| `diagnostic_capture_failures` | Capture failure count |
| `log_write_failures` | Log write error count |
| `cleanup_deleted_bytes` | Space reclaimed by cleanup |
| `disk_io_latency` | Volume I/O latency |

Use bounded labels like service, volume, artifact type, and instance group. Never create distinct metric series per file path or request ID.

### 14.1. Multi-level alerting

Example policy:

- **Warning:** filesystem crosses usage threshold or headroom drops below reserve.
- **Critical:** estimated time-to-full drops below operational response lead time.
- **Emergency:** writes start failing, inodes exhaust, or critical volumes become unwritable.

Base thresholds on growth rates and the largest possible artifact. If a heap dump needs 8 GiB, firing a critical alert with 1 GiB left is too late.

### 14.2. Dashboard and log correlation

During incidents, correlate:

- OOM/crash timestamps and heap dump creation.
- Log rotation and archive compression.
- Temp file creation and cleanup.
- Filesystem usage and inode trends.
- JFR recording start/stop events.
- Pod/container restarts or evictions.
- Storage I/O latency and write failures.

Keep timestamps, instance IDs, and incident IDs consistent across logs, metrics, and artifact metadata.

## 15. Testing Disk Pressure and Cleanup

Do not wait for production to fill disks to discover whether cleanup works. Use isolated filesystems/quotas in tests to simulate near-full and full conditions without affecting other hosts.

Scenarios:

1. Logs hitting max size and rotating continuously.
2. Archive compression running concurrently with multiple rotations.
3. Heap dumps requiring more space than remains available.
4. JFR recordings hitting max size or expiring duration.
5. Core dumps constrained by quotas.
6. Temp uploads cancelled mid-transfer.
7. Process crashes prior to `finally` cleanup.
8. Janitor running while a temp file remains active.
9. Inodes exhausting while bytes remain free.
10. Volume turning read-only or returning I/O errors.
11. Object storage offload failures and retries.
12. Multiple replicas generating diagnostics simultaneously during an incident.

Verify the application never retries infinitely, never deletes active files, never reports partial dumps as successful, and still emits alerts over an independent channel.

## 16. Common Mistakes

- **Tracking disk percentage alone:** misses inode exhaustion and growth rates.
- **Leaving logs unrotated:** a single active file can grow unboundedly.
- **Setting `maxHistory` without `totalSizeCap`:** large archives still exceed budgets.
- **Compressing many archives concurrently:** originals and compressed copies coexist, spiking usage.
- **Writing heap dumps to small volumes:** OOM dumps fill the volume.
- **Letting all replicas dump simultaneously:** one incident triggers a disk storm.
- **Leaving dumps unprotected:** heap/core dumps contain secrets and personal data.
- **Using `deleteOnExit` as primary cleanup:** misses crashes/kills and retains registries in heap.
- **Deleting all `.tmp` files by age:** deletes active files or files owned by other components.
- **Assuming close/unlink frees mapped files immediately:** live handles/mappings retain blocks.
- **Treating `getUsableSpace()` as a reservation:** space can change before writing.
- **Ignoring container ephemeral storage:** pods get evicted even with free space on other host volumes.
- **Testing process kill alone to prove durability:** the kernel can still flush page cache after process death.
- **Logging appender errors through the failing appender:** creates failure loops.
- **Omitting retention/offloading:** diagnostics accumulate long-term.
- **Not measuring time-to-full:** alerts arrive too late.

## 17. Checklist for Managing Logs, Dumps, and Temp Files

- [ ] Budgeted disk separately per filesystem/volume.
- [ ] Reserved space for the largest heap dump, core dump, and JFR recording.
- [ ] Monitored free bytes, inodes, growth rates, and I/O latency.
- [ ] Configured size/time-based log rotation and total archive caps.
- [ ] Selected one clear rotation owner: application or external agent.
- [ ] Accounted for peak capacity during archive compression.
- [ ] Bounded frequency and replica concurrency for diagnostic captures.
- [ ] Placed heap dumps/JFR/cores on dedicated diagnostic volumes with quotas and permissions.
- [ ] Protected dumps with encryption, access control, and retention.
- [ ] Used temp directories with explicit ownership, quotas, TTLs, and cleanup policies.
- [ ] Cleaned up by namespace/lease; never deleted active files.
- [ ] Never relied on `deleteOnExit` or `getUsableSpace()` as guarantees.
- [ ] Bounded upload/export concurrency and actual sizes.
- [ ] Verified container ephemeral storage and eviction behavior.
- [ ] Handled disk full, inode exhaustion, and log appender failures.
- [ ] Offloaded with checksums; deleted local files only after confirmation.
- [ ] Tested crashes, cancellations, quotas, and cleanup on isolated volumes.

## 18. Implementation Principles

- Disk space, inodes, and I/O capacity are distinct limits requiring separate monitoring.
- Budget active logs, archives, temp files, heap dumps, JFR, core dumps, and headroom per volume.
- Log rotation must enforce size/time limits, retention, and total size caps.
- Compression budgeting must include original files, compressed outputs, and concurrency.
- Heap dumps and core dumps can be huge and sensitive, needing dedicated quota-bounded storage.
- JFR/thread dumps also require duration, size, and retention limits.
- Temp files need ownership, TTLs, cleanup on success/failure/cancellation, and crash janitors.
- Temp files published via atomic move require the same filesystem and verified provider semantics.
- Memory mapping creates no duplicate file copy, yet backing files still consume disk; unlinking may not free blocks while handles/mappings remain open.
- Container ephemeral storage can trigger eviction independently of persistent volume capacity.
- When disks near full, halt non-essential work, avoid retry loops, and preserve independent alert channels.
- Test disk pressure, inode exhaustion, dump failures, and cleanup before deploying.

Controlling log, heap dump, and diagnostic recording disk usage is an integral part of runtime resource management. With per-volume disk budgets, rotation/retention, temp file ownership, and bounded capture procedures, applications still gather evidence during incidents without exhausting the filesystem or causing an additional outage from diagnostic activities themselves.
