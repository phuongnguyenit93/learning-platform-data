# Limiting Upload, Download, and Intermediate Data Capacity

## Why Limit Capacity Across Multiple Layers?

An upload request may consume very little heap if the application streams data in chunks, yet it can still fill a volume when many files are written concurrently. Downloads or archive generation can consume temporary disk space before sending a response. Decompression, format conversion, thumbnail generation, or batch processing can produce intermediate data many times larger than the original input.

Request size limits at the gateway are necessary but insufficient. Clients may omit `Content-Length`, use chunked transfer encoding, misreport sizes, or drop connections mid-transfer. A single task may create multiple temporary files, multiple copies, or multiple outputs. If you only check free space before starting, multiple concurrent uploads can observe the same free space snapshot and collectively write beyond remaining capacity.

A safe design coordinates **actual byte limits, pre-write capacity reservations, per-tenant/volume quotas, file-count and expansion limits, temp file lifecycles, failure cleanup, and backpressure when capacity runs out**. Heap buffers, disk space, inodes, file descriptors, and processing time are all resources that must be bounded.

## 1. Distinguishing Capacity Types and Limits

### 1.1. Free space is not the application's quota

An application may see 20 GiB free on a volume while the user's or container's quota has only 500 MiB left. Conversely, the application quota may still have plenty of room while a shared volume is nearly full due to logs, image layers, sidecars, or other processes.

| Concept | Meaning | How to Observe / Control |
|---|---|---|
| Filesystem free space | Space not currently used by the filesystem | `FileStore.getUsableSpace()`, volume metrics |
| Filesystem usable space | Space allocatable to the current process after certain limits/quotas | `FileStore.getUsableSpace()`; still only a snapshot |
| Application quota | Budget set by the application for a tenant, user, or data type | Quota ledger in database/service |
| Container ephemeral storage | Temporary write capacity on the container's writable layer or ephemeral volume | Kubernetes/container metrics and volume quotas |
| Inode/file count | Number of files/directories permitted by the filesystem or quota | `df -i`, filesystem and quota metrics |
| Memory-backed temp (`tmpfs`) | Temp files stored in a RAM/swap-backed filesystem | Mount limits and container memory |
| Object storage quota | Capacity/object limits per bucket or tenant | Provider quota APIs and storage metrics |

`FileStore.getUsableSpace()` is useful for quick checks, but does not lock capacity for the caller. The value can change immediately after being read because other processes or uploads are also writing to the volume. Therefore, never use a lone free-space check as admission control for concurrent requests.

### 1.2. Required limit layers

| Layer | Example Limit | Purpose |
|---|---|---|
| Request | Max bytes for a single upload/download | Block oversized requests |
| Record/chunk | Max bytes per part, frame, or record | Prevent abnormally large data units |
| Tenant/user | Total bytes, file count, concurrent uploads | Prevent one tenant from exhausting storage |
| Process/service | Total reservations and in-flight I/O count | Bound concurrent load |
| Volume | Minimum headroom and volume quota | Protect filesystem from filling |
| Intermediate | Max bytes after decompression/conversion, max entries | Prevent uncontrolled data expansion |
| Time | Upload/download deadlines and temp retention duration | Prevent tasks from holding resources indefinitely |
| File count | Max files/entries and inode budget | Prevent inode exhaustion while bytes remain |

A request is admitted only when it satisfies all applicable limits. A 100 MiB max upload does not mean a tenant may upload unlimited 100 MiB files; total quota and concurrency must still be checked.

## 2. Validating Uploads: Content-Length Is Only an Initial Hint

### 2.1. Reject early when Content-Length exceeds limits

If a request carries `Content-Length`, the gateway or application server can reject it immediately when the value exceeds the max upload size. This saves network, CPU, and storage.

However, not all requests include `Content-Length`. HTTP/1.1 can use chunked transfer encoding; HTTP/2 and HTTP/3 transmit data in frames. Clients are also untrustworthy sources for determining actual payload size. Consequently, the application must count bytes while reading.

### 2.2. Counting actual bytes while streaming

Example copying input into a temp file with a total byte limit:

```java
static long copyWithLimit(
        InputStream input,
        OutputStream output,
        long maxBytes) throws IOException {

    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be non-negative");
    }

    byte[] buffer = new byte[64 * 1024];
    long total = 0;
    int count;

    while ((count = input.read(buffer)) != -1) {
        if (count > maxBytes - total) {
            throw new IOException("Upload exceeds configured limit");
        }
        output.write(buffer, 0, count);
        total += count;
    }

    return total;
}
```

Comparing `count > maxBytes - total` avoids adding first and checking limits afterward. The caller must close input/output with `try-with-resources`, clean up incomplete temp files on exception, and never publish the file to consumers until the upload completes.

### 2.3. Multipart uploads

For `multipart/form-data`, impose separate limits on:

- Total bytes across the entire request.
- Maximum part count.
- Maximum size per part/file.
- Text field size and total metadata size.
- Number of files staged concurrently.

Do not inspect only individual files. A single request can contain thousands of tiny parts and exhaust inodes, metadata heap, or parser CPU. Multipart frameworks may spill large parts to disk automatically; configure thresholds, temp directories, max request sizes, and cleanup policies for your exact framework version.

## 3. Reserving Space Before Writing

### 3.1. Why are reservations needed?

Suppose a volume has 1 GiB remaining and a 200 MiB safety reserve. Two uploads both check and see 824 MiB usable after reserve, with each upload expected to write 600 MiB. Both are admitted because they read the same snapshot; when both write, the 1,200 MiB total exceeds the budget.

Reservations turn capacity checking into an atomic admission operation scoped to the service/quota ledger:

1. Compute admissible capacity at both the volume and application quota levels.
2. Reserve the maximum bytes the request may write upfront.
3. Allow the request to start writing only when reservation succeeds.
4. Upon completion, convert the reservation into actual committed usage.
5. When a request fails or is cancelled, delete the temp file before releasing the reservation.
6. When the file is later deleted, decrement committed usage in the quota ledger.

### 3.2. Computing admissible capacity

Evaluate two independent budgets:

\[
C_{volume}=U_{usable}-R_{safety}-R_{active}
\]

\[
C_{tenant}=Q_{tenant}-D_{committed}-R_{tenant}
\]

Where:

- `U_usable`: current usable bytes on the volume.
- `R_safety`: capacity that must be reserved for logs, metadata, cleanup, and system operations.
- `R_active`: active reservations currently held on the volume.
- `Q_tenant`: maximum quota for the tenant.
- `D_committed`: tenant bytes already committed as in use.
- `R_tenant`: active reservations currently held for the tenant.

Maximum capacity admissible for a new request cannot exceed the minimum of both budgets and any other quotas:

\[
C_{admit}=\max(0,\min(C_{volume},C_{tenant},C_{service}))
\]

Reservation variables must be updated atomically inside a ledger with a clear owner. `getUsableSpace()` remains only a snapshot; reservations protect against contention among requests within the same system, while the safety reserve absorbs changes caused by external processes or systems outside the ledger.

### 3.3. Reservations for known vs. unknown sizes

If a request has a validated size from a trusted source, reserve that exact size. If only an upper bound is known, reserve the max upload size to guarantee capacity before starting; this is safe, though it may over-hold space when uploads are typically small.

For unknown-length streams, use incremental block-based reservations—for example, requesting an additional 1 MiB of capacity before writing each additional 1 MiB. Ensure no block is written beyond reserved capacity. Upon completion, commit actual bytes and return the remainder.

Never rely on an untrusted `Content-Length` to reserve less than the limit while still allowing the stream to write past it. The actual byte counter is always the final barrier.

### 3.4. Reservations need leases and recovery

A reservation needs an owner/request ID, tenant, volume, byte count, creation timestamp, expiry/lease, and state. If the process crashes, in-memory reservations may disappear while temp files remain on disk. If the ledger is durable, reservations may stay stuck without recovery.

Design for:

- Lease timeouts or heartbeats for long uploads.
- States `RESERVED`, `WRITING`, `COMMITTED`, `RELEASED`.
- Idempotent commit/release keyed by reservation ID.
- Reconciliation between the ledger and actual files on disk.
- Startup/background cleanup for expired reservations.
- Never releasing a reservation solely because a client disconnected if the worker is still writing or cleanup has not finished.

## 4. Writing Uploads to Temp Files Before Publishing

Never write directly to the final destination path while an upload is incomplete. If the client disconnects mid-transfer, the target file could appear valid despite holding only partial data.

A safe workflow:

1. Validate user/tenant, logical name, max bytes, and quota.
2. Reserve capacity.
3. Generate a random temp filename inside a controlled staging directory.
4. Stream data into the temp file while counting actual bytes.
5. Verify checksum/format and required content limits.
6. Close output files and flush per durability requirements.
7. Move the temp file to the destination via atomic move if supported by the filesystem.
8. Commit quota/reservation and metadata under a recoverable protocol.
9. If any step fails, delete the temp file or any uncommitted published file, then release the reservation.

### 4.1. Example creating a temp file and enforcing byte limits

The example below assumes `stagingDirectory` and `target` reside on the same filesystem and `target` is a unique, nonexistent name. The method borrows the input stream; the caller remains responsible for closing it across all exit paths:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static long stageAndPublish(
        InputStream input,
        Path stagingDirectory,
        Path target,
        long maxBytes) throws IOException {

    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be non-negative");
    }

    Path temp = Files.createTempFile(stagingDirectory, "upload-", ".part");
    boolean published = false;
    long total = 0;

    try {
        try (OutputStream out = Files.newOutputStream(temp)) {
            byte[] buffer = new byte[64 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count > maxBytes - total) {
                    throw new IOException("Upload exceeds configured limit");
                }
                out.write(buffer, 0, count);
                total += count;
            }
        }

        // Atomic move requires the same filesystem and filesystem/provider support.
        Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
        published = true;
        return total;
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
```

If `ATOMIC_MOVE` is unsupported, `AtomicMoveNotSupportedException` is thrown and the temp file is cleaned up. Use a non-atomic fallback move only if business logic accepts consumers potentially observing intermediate states. Place the staging directory on the same filesystem as the target to avoid cross-device moves.

This example demonstrates byte limits and publishing; production code must pair it with reservations/quotas, checksums, format validation, timeouts/cancellation, and metadata commits. When replacing existing files, explicitly verify filesystem/provider overwrite and atomicity semantics rather than relying on cross-platform assumptions.

### 4.2. Filenames and staging directories

Never use client-supplied filenames directly as paths. Names may contain `..`, path separators, special characters, or collide with other files. Use server-generated IDs and store sanitized original names as metadata.

The staging directory needs:

- Least-privilege access for processes that must write.
- Restrictions preventing other users from listing or reading temp files unnecessarily.
- Placement outside any directly accessible web root.
- Dedicated quotas and monitoring.
- Cleanup policies keyed by owner and upload state.
- Symlink/path traversal controls during file creation and publishing.

## 5. Limiting Downloads

Downloads also consume resources even though data is not stored long-term on the server. A download request can hold file descriptors, buffers, sockets, and workers for the entire duration the client receives data.

### 5.1. Stream directly instead of buffering in full

For existing files, stream chunks from the file to the response output. Never call `readAllBytes()` to allocate a `byte[]` matching the file size when files can be large.

Limits to consider:

- Max bytes per download or data type.
- Max concurrent downloads per tenant/user/service.
- Max duration for holding file handles and sockets.
- Rate limits/bandwidth quotas if required.
- Number of range requests and total bytes served.
- Deadlines and cancellation when the client disconnects.

If the client disconnects, stop reading the file promptly and close streams/channels. Do not continue generating archives or reading the entire file when the response no longer has a consumer, unless the work is explicitly converted into a background job with a different owner.

### 5.2. Content-Length and Range

If the file size is known, send `Content-Length`; for range requests, validate start/end and cap bytes read. Never trust range headers without verifying:

- `start >= 0`.
- `end >= start`.
- `end < fileSize`.
- `end - start + 1` does not exceed max bytes per request.
- Number of ranges in a single request does not exceed limits.

Ranges must not allow a client to force the server to open many file descriptors or materialize unbounded intermediate segments. For multi-range requests, cap complexity or reject unsupported multi-range requests.

### 5.3. Dynamically generated downloads

If a download is an archive, report, or export generated from data, bound both input data and output:

- Max records exported.
- Max bytes after serialization/compression.
- Max entries in an archive.
- Max generation duration.
- Max concurrent running exports.
- Quotas for temp files and result retention time.

If a complete file must be built before sending, write to a temp file with a reservation and publish; once download finishes or TTL expires, delete the file and release quota. If streaming directly, still count output bytes and abort the pipeline when limits are exceeded.

## 6. Limiting Intermediate and Expanded Data

### 6.1. Small inputs can produce huge outputs

Many operations generate intermediate data:

- ZIP/GZIP decompression.
- Image/video/audio transcoding.
- PDF or report rendering.
- Data serialization/deserialization.
- Large dataset sorting/merging.
- Archiving multiple files.
- Import/export and ETL.

Never use input size as a proxy for output size. For instance, a 20 MiB compressed archive can decompress into multiple GiB. Enforce actual byte limits after each transform step.

### 6.2. Safe decompression

For untrusted or partially trusted archives, enforce limits on:

- Total decompressed bytes.
- Max bytes per entry.
- Max entry count.
- Max directory/nesting depth.
- Max expansion ratio if the format supplies enough information to compute it.
- Max CPU/I/O time.
- Max file count and per-tenant quota.

Never trust uncompressed size metadata in archive headers alone; count actual bytes while reading. An entry may misreport size or use specially crafted structures. When limits are exceeded, halt decompression, close streams, and delete all job staging outputs.

### 6.3. Preventing Zip Slip and path traversal

Archive entry names are untrusted. Never concatenate `outputDir.resolve(entry.getName())` and write without validation. Normalize the path and verify it stays inside the destination directory:

```java
Path root = outputDirectory.toAbsolutePath().normalize();
Path destination = root.resolve(entry.getName()).normalize();

if (!destination.startsWith(root)) {
    throw new IOException("Archive entry escapes output directory");
}
```

This example is a basic path check; when dealing with symlinks or filesystems subject to concurrent modification, add safe file-creation mechanisms within controlled directories, avoid following symlinks, and verify permissions. Never overwrite files outside the output area.

### 6.4. Multi-stage pipelines

If a pipeline runs download → decompress → transform → upload, each stage needs its own quota or an allocatable total budget. Limiting only initial input and final output allows intermediate files to fill the volume before the pipeline finishes.

Define:

- Number of copies existing simultaneously.
- Max bytes at each stage.
- When older intermediates can be deleted.
- Which stage owns each file and who cleans up on task cancellation.
- Whether reservations transfer across stages or require additional capacity.
- How to recover if the process crashes between two stages.

Where possible, stream from stage to stage via bounded buffers to minimize disk staging. When random access/retries or independent consumers are required, use intermediate files with capped total capacity and TTLs.

## 7. Temp Files: Ownership, Cleanup, and Crash Recovery

### 7.1. Every temp file must have an owner

A temp file should be associated with:

- Job/request ID.
- Owning tenant/user.
- Creation timestamp and expiry.
- State (`CREATING`, `READY`, `PROCESSING`, `COMPLETED`, `FAILED`).
- Server-managed staging path.
- Actual size and corresponding reservation.
- Owning worker/lease if processed asynchronously.

Never delete solely based on filename or age if another worker could still be writing. Cleanup must verify expired leases/owners and non-active states.

### 7.2. Cleanup on success and failure paths

`try-with-resources` closes streams/channels, yet does not delete temp files automatically. You need `finally` or a dedicated cleanup owner to remove unpublished files:

```java
Path temp = Files.createTempFile(stagingDirectory, "export-", ".part");
boolean completed = false;
try {
    writeExport(temp);
    validateExport(temp);
    publish(temp, finalPath);
    completed = true;
} finally {
    if (!completed) {
        Files.deleteIfExists(temp);
    }
}
```

If `publish()` moves the file so the temp path no longer exists, `deleteIfExists()` is safe on the cleanup path. In production, handle delete errors and emit metrics; never swallow cleanup failures silently without alerting.

### 7.3. Startup janitors and background cleanup

Processes can crash or containers can be killed before `finally` executes. Therefore, run a periodic janitor:

1. List only managed staging directories.
2. Select only files matching service-generated patterns/metadata.
3. Check expiry, owner leases, and job states.
4. Skip files that are active or recently heartbeated.
5. Delete expired files and update the quota ledger idempotently.
6. Record undeletable files for retry/alerting.

If multiple replicas run janitors simultaneously, use claims/leases or work partitioning to prevent two replicas from cleaning the same job. Deleting a file and updating a database ledger is not a single atomic filesystem/database transaction; reconciliation is needed to handle crashes between those two steps.

### 7.4. TTLs and quotas for temp storage

Configure TTLs by data type:

- Incomplete uploads: short TTL, renewed while progress continues.
- Export files awaiting download: TTL matching the allowed user download window.
- Job intermediates: deleted once downstream confirms completion.
- Files pending retry: finite TTL and bounded retry count.

Temp directories need separate quotas or total byte limits. Never let temp files compete for all capacity alongside persistent data, logs, and system files.

## 8. Memory Mapping and Disk Space

Memory mapping maps file contents into the process's address space, e.g., via `FileChannel.map()`. It can reduce copying in certain file-access workloads, yet does not eliminate file disk usage or memory costs.

### 8.1. Mappings are not regular heap buffers

A mapped region occupies virtual address space; accessed pages enter resident memory/page cache. The backing file still occupies space on the filesystem. Therefore, when using memory mapping, monitor:

- File size and total mapped bytes.
- Mapping count and file descriptor count.
- RSS/PSS and page faults.
- Filesystem free space.
- `MappedByteBuffer`/segment lifecycle and unmap capabilities by JDK/API.

Do not add virtual address size directly to RSS to calculate RAM usage. Do not assume mapping a huge file is free just because only a subset of pages is touched initially; workloads may touch the entire mapping and pressure page cache/RSS.

### 8.2. Mapping lifecycles

`MappedByteBuffer` is returned from `FileChannel.map()`, and mappings are typically tied to the buffer/JVM lifecycle. Traditional APIs do not provide a direct portable `close()` on `MappedByteBuffer` for immediate unmapping. Relying on GC to unmap can keep file handles/mappings alive longer than desired.

Newer JDKs provide Foreign Function & Memory/`MemorySegment` APIs with explicit scopes for certain mapping styles, though APIs must be chosen according to JDK version and contract. Never use reflection into internal APIs to force unmapping. Across operating systems, deleting or replacing a mapped file has differing semantics; on Windows, active mappings can block file deletion.

### 8.3. Bounding mappings

- Set a max mapped file size.
- Cap concurrent mappings/mapped files.
- Do not map a large file per request when streaming suffices.
- Close `FileChannel` according to ownership and never retain mappings indefinitely.
- Monitor page faults, RSS/PSS, and disk usage.
- Test delete/rename behavior on your exact target OS.

## 9. Container Ephemeral Storage and tmpfs

In containers, files written to the writable layer, `emptyDir`, or volumes can consume ephemeral storage. Default `emptyDir` typically resides on the node filesystem; if `medium: Memory` is set, data resides in `tmpfs` and counts toward memory usage per Kubernetes accounting.

Confirm when deploying:

- Container/pod ephemeral storage requests and limits.
- `emptyDir` size limits if configured.
- Actual volume mount used by the staging directory.
- Whether temp data is unexpectedly written to the writable layer.
- Whether logs and crash dumps share the same ephemeral storage.
- Whether `tmpfs` raises memory pressure and OOM risk.

Never assume `/tmp` is always a dedicated disk or always spacious. In some images/containers, `/tmp` sits on the writable layer or `tmpfs`. Verify actual mounts in the runtime environment.

## 10. Handling Out-of-Space or File Creation Failures

### 10.1. Common errors

| Error / Situation | Possible Cause | Appropriate Response |
|---|---|---|
| `No space left on device` (`ENOSPC`) | Out of blocks or inodes | Stop writing, clean up temp, report storage capacity exhausted |
| `FileSystemException: Disk quota exceeded` | Exceeded user/project/volume quota | Reject or retry after quota is freed |
| `Too many open files` | Exhausted FD limit | Close resources, check for leaks and concurrency |
| Permission denied | Incorrect directory/file permissions | Report configuration/permission error; do not retry infinitely |
| Read-only file system | Volume remounted read-only or mount error | Stop writing and alert operations |
| Atomic move unsupported | Filesystem/provider lacks support | Keep staging file or use an explicitly approved fallback |
| Client disconnect | Request cancelled mid-upload/download | Stop I/O, close resources, delete partial file, release reservation |
| Process/container crash | `finally` did not execute | Post-restart janitor and reconciliation |

### 10.2. Never retry writes infinitely on ENOSPC

Retrying immediately on the same volume when out of space usually generates only extra load and logs. On `ENOSPC`:

1. Stop writing new chunks.
2. Close streams/channels.
3. Delete incomplete temp files if possible.
4. Release reservations once cleanup completes.
5. Emit metrics/logs containing request ID and volume ID.
6. Return an appropriate error or transition the job to backoff retry if capacity may recover.

Never delete another user's data to free space unless governed by an explicit retention/eviction policy with proper authorization.

## 11. Measurement and Alerting

Track metrics per volume, tenant, and service:

| Metric | Purpose |
|---|---|
| Usable bytes/free bytes | Volume capacity still available |
| Safety reserve bytes | Capacity withheld from workloads |
| Reserved bytes | Capacity promised to active uploads/jobs |
| Committed bytes | Capacity recorded as used in the quota ledger |
| Temp bytes and temp file count | Scale of intermediate data |
| Oldest temp age | Detect orphaned files or slow cleanup |
| Inode available | Detect inode exhaustion while bytes remain |
| Upload/download bytes | Actual traffic and quota consumption |
| Rejected by size/quota | Requests rejected by limits |
| ENOSPC/quota errors | Storage capacity failures |
| Cleanup success/failure | Janitor effectiveness and deletion errors |
| I/O latency/throughput | Device and filesystem health |
| Active file descriptors | Open file/socket resources |

Alert before the volume hits 100%, based on growth rate and remediation/expansion lead time. Monitor both inodes and bytes; a workload creating millions of small files can exhaust inodes before bytes run out.

### 11.1. Calculating time remaining until full

If a volume has usable bytes `U` and an average capacity growth rate `r` bytes/second, estimate remaining time:

\[
T_{remaining}=\frac{U-R_{safety}}{r}
\]

This is a linear estimate; bursts or batch workloads can fill the volume faster. Use rolling windows and high percentiles of growth rates for alerting rather than long-term averages alone.

## 12. Example: Upload Quota and Concurrency Calculation

Suppose a staging volume has 12 GiB usable space. Operations retains a 2 GiB safety reserve for logs, metadata, and cleanup. The service currently holds 1 GiB in reservations for other uploads. A tenant has a 5 GiB quota, has committed 3.5 GiB, and holds 0.5 GiB in active reservations. A new upload has a 700 MiB max size.

Remaining admissible volume budget:

\[
C_{volume}=12-2-1=9\ GiB
\]

Remaining admissible tenant budget:

\[
C_{tenant}=5-3.5-0.5=1\ GiB
\]

The 700 MiB upload can be admitted under both budgets, provided service quotas and other limits also permit it. After reserving 700 MiB, another upload from the same tenant cannot reuse that capacity.

If the upload actually delivers only 420 MiB, commit converts 420 MiB into committed usage and returns the unused 280 MiB reservation. When the file is later deleted per retention, the quota ledger decrements committed usage after deletion succeeds or via a recoverable reconciliation protocol.

Figures are illustrative. In implementation, use integer byte counts (e.g., `long`) instead of floating-point GiB values; standardize MiB/GiB units and avoid rounding down when checking limits.

## 13. Testing Limits and Cleanup

A test suite should cover:

1. Uploads smaller than, equal to, and larger than max bytes.
2. Uploads with `Content-Length`, without `Content-Length`, and with chunked transfer.
3. Multipart requests with too many parts or an oversized part.
4. Concurrent uploads within the same tenant and across tenants.
5. Reservation failures when volume/quota approaches full.
6. Disk full mid-write and inode exhaustion.
7. Client disconnects/cancellations mid-chunk.
8. Process crashes after temp creation, after write completion, or between publish and quota commit.
9. Download client disconnects and invalid range headers.
10. Archives with high expansion ratios, excessive entry counts, or path traversal.
11. Cleanup janitor running concurrently with active workers.
12. Atomic move unsupported by the filesystem.
13. Temp files past TTL and expired reservation leases.
14. Active file mappings when attempting delete/rename on the target OS.

After tests, verify no unexpected temp files remain, the quota ledger matches actual files, no reservations leaked, FD counts return to baseline, and the volume retains its safety reserve.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Trusting Content-Length alone | Missing or falsified lengths bypass limits | Count actual bytes while streaming |
| Calling `getUsableSpace()` alone before writing | Multiple requests share one capacity snapshot | Atomic reservations and safety reserve |
| Limiting only individual files | Aggregate tenant/service quotas still exceeded | Aggregate quotas and in-flight reservations |
| Using `/tmp` without checking mounts | Unexpected writes to `tmpfs`/writable layer | Verify actual volume and limits |
| Writing directly to target file | Consumers see incomplete uploads | Stage to temp file, then publish after validation |
| Skipping cleanup on cancel/crash | Orphaned temp files fill the volume | `finally`, janitor, TTL, and reconciliation |
| Limiting only compressed input size | Decompression generates huge outputs | Count expanded bytes, entries, and ratios |
| Unbounded export queues | Multiple intermediate files fill disk | Bounded admission and export quotas |
| Cleaning strictly by file age | Deletes files active workers are using | Check lease/owner/state before deleting |
| Tracking only bytes, ignoring inodes | File creation fails despite free bytes | Monitor inodes and file counts |
| Mapping huge files per request | Increases mappings/page cache/RSS and FDs | Bound mappings, consider streaming |
| Retrying ENOSPC continuously | Adds load when volume is already full | Stop, clean up, back off, and alert |

## 15. Upload, Download, and Intermediate Capacity Checklist

Before shipping processing flows to production, verify:

1. Are max bytes defined for requests, files, parts, records, and outputs?
2. Are actual bytes counted while streaming?
3. Are aggregate quotas enforced per user/tenant/service/volume?
4. Are atomic reservations used for active uploads/jobs?
5. Do reservations have leases, owner IDs, idempotent commit/release, and recovery?
6. Is a safety reserve withheld for logs, metadata, and other processes?
7. Does the temp directory reside on a verified volume with an explicit quota?
8. Are uploaded files staged and published only after completion/validation?
9. Are unsupported atomic moves and crashes between publish/quota commit handled?
10. Are downloads/exports bounded in output size, concurrency, and retention time?
11. Do decompression/transforms cap expanded bytes, entries, and duration?
12. Does cleanup enforce ownership, TTLs, leases, and a safe janitor?
13. Are inodes, temp bytes, oldest temp age, ENOSPC, and cleanup failures monitored?
14. Do file descriptors, memory mappings, and direct buffers have clear lifecycles?
15. Have disk full, client disconnects, crashes, concurrency, and quota races been tested?

## Conclusion

Limiting upload, download, and intermediate data capacity cannot rely on a single max-request number. You must count actual bytes during streaming, reserve capacity before writing, enforce per-tenant/service/volume quotas, cap file counts and decompressed output, and preserve a safety reserve for the system.

Write uploads to temp files and publish upon completion; clean up files and reservations on every error path; run an ownership- and lease-aware janitor to recover from crashes; stream downloads in chunks; cap outputs and intermediates; and monitor bytes, inodes, file descriptors, and memory mappings. When capacity is exhausted, stop admitting new work and apply backpressure instead of retrying writes infinitely. These boundaries prevent a single request, tenant, or concurrent burst from exhausting storage.
