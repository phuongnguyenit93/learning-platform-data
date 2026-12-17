# Enforcing Quotas and Backpressure for On-Disk Spool Areas

An on-disk spool area stores temporary data when producers generate data faster than consumers can process it, when payloads are too large to hold in heap, or when two pipeline stages must be rate-decoupled. Spools absorb short bursts, yet disk capacity is finite. If producers keep writing faster than data is read and deleted, the spool fills up; applications can then suffer write errors, request timeouts, inode exhaustion, or disruption to logs and other data sharing the same filesystem.

A safe spool requires byte and file-count quotas, pre-write reservations, bounded writers and backlogs, backpressure policies when capacity runs out, and cleanup/reconciliation after errors or restarts. Application-level quotas must align with filesystem capacity, container ephemeral-storage limits, and OS quotas.

## 1. What Problem Does a Spool Solve?

A spool is an intermediate storage area between producer and consumer. Producers write data into temp or queue files; consumers read and process them later. This reduces the need to keep full payloads in heap and allows two stages to run at different speeds temporarily.

Examples:
- APIs accepting large files and handing them off to a background pipeline.
- Services generating reports before delivering them to clients or object storage.
- Media transcoding systems storing intermediate chunks.
- Batch jobs writing partial outputs prior to merging.
- Message consumers decoupling ingestion from time-consuming processing.

~~~text
Producer
   |
   | stream/chunk
   v
Admission + disk quota
   |
   v
Spool directory (.part -> .ready)
   |
   | bounded consumer
   v
Process / upload / transform
   |
   v
Delete file + release reservation
~~~

A spool absorbs finite bursts. It does not increase consumer throughput. If producers sustain a rate higher than consumers can drain, backlogs grow until the quota is hit.

## 2. Sizing the Spool Budget

Never set a quota equal to total free disk space. The filesystem still needs room for logs, journals, metadata, application binaries, container layers, crash dumps, and operational tasks.

A budgeting model:

~~~text
spool_budget <= min(
    application_spool_quota,
    filesystem_usable_space - safety_reserve,
    container_ephemeral_storage_remaining
)
~~~

This is a conservative model for choosing limits; underlying numbers may overlap and must be measured against your actual deployment. If the application uses filesystem or project quotas, include those limits as well.

### 2.1. Limits to enforce

| Limit | What It Protects | Policy Example |
| --- | --- | --- |
| Maximum bytes | Total spool data volume | Never exceed the service byte budget |
| Maximum files | File count and inode consumption | Cap `.part`, `.ready`, and metadata files |
| Maximum file size | Prevents a single file from exhausting quota | Reject files exceeding business size limits |
| Maximum age | Prevents files from being held indefinitely | TTL or processing deadline |
| Maximum concurrent writers | Concurrent write operations | Bounded semaphore or worker pool |
| Maximum pending jobs | Prevents unbounded backlog growth | Bounded queue |
| Per-tenant quota | Prevents one tenant from consuming the entire spool | Dedicated byte/file budget |
| Safety reserve | Reserves room for system operations | Prevent spool from using the final slice of space |

Do not cap total bytes alone. Workloads creating millions of tiny files can exhaust inodes or degrade directory scans before bytes run out. Enforce both file-count limits and efficient cleanup.

### 2.2. Filesystem capacity and application quotas differ

`FileStore.getUsableSpace()` can estimate bytes usable by the JVM on a filesystem. However, this value is not a reservation and can change immediately after being read. It also does not necessarily reflect all user, container, or project quotas accurately.

You can check:

~~~java
FileStore store = Files.getFileStore(spoolDirectory);
long usable = store.getUsableSpace();
long total = store.getTotalSpace();
long unallocated = store.getUnallocatedSpace();
~~~

Use these values for monitoring and adjusting admission, not as a guarantee that the next write will succeed. Another process may write to the same filesystem between the check and the write.

Application byte counters typically measure reserved logical payloads. Physical consumption can differ due to block allocation, filesystem metadata, journals, sparse files, compression, or copy-on-write. Track both logical spool bytes and actual filesystem usage; hard filesystem/container quotas are required to protect against other co-located processes writing simultaneously.

### 2.3. Keeping a safety reserve

Never allow the spool to consume down to the last byte. Reserve capacity for:
- Essential logs and audit trails.
- Application state, lock, and metadata files.
- Temp files needed for atomic replacement operations.
- Shutdown, cleanup, and diagnostic artifacts.
- Other processes sharing the volume.

If the spool shares a volume with logs, filling the disk can strip the service of its ability to write logs or persist failure states. Isolating volumes or enforcing separate filesystem quotas improves fault isolation.

## 3. Estimating Quotas from Rate and Residence Time

One way to estimate average backlog is the byte form of Little's Law:

~~~text
spool_bytes ≈ incoming_bytes_per_second × average_residence_seconds
~~~

If producers generate an average of 8 MiB/second and each byte stays in the spool for an average of 30 seconds, average retained data is roughly 240 MiB. This represents steady-state averages; quotas need additional headroom for bursts, file-size variance, slow consumers, and cleanup lag.

### 3.1. When producers outpace consumers

If the sustained arrival rate exceeds the processing rate:

~~~text
backlog_growth_rate = incoming_rate - drain_rate
~~~

For example, producers write 12 MiB/second while consumers drain only 8 MiB/second. The backlog grows by roughly 4 MiB/second. A 1 GiB quota is consumed in roughly 256 seconds if conditions persist.

Raising the quota only delays hitting full. To stabilize the system, throttle producers, safely scale consumer capacity, reduce data needing spooling, or reject excess load.

### 3.2. Planning for bursts

Beyond average backlogs, model burst scenarios:
- Sudden producer spikes over several seconds.
- Consumer pauses due to downstream failures.
- Multiple tenants submitting large files concurrently.
- Rolling deployments temporarily reducing consumer worker counts.
- Retries duplicating work items.

Base quotas on acceptable peak load and recovery time rather than daily averages alone. If bursts cannot be absorbed while preserving the safety reserve, apply backpressure or reject early.

## 4. Reserving Capacity Before Writing

A common bug is writing a file first and checking space afterward. When multiple requests do this concurrently, all can observe free space and collectively write past the quota.

Reserve capacity before starting:
1. Identify the tenant/job and file limits.
2. Acquire a file slot and byte budget.
3. Create the temp file inside the spool directory.
4. As data streams in, reserve additional capacity matching actual bytes received.
5. Write the chunk only after reservation succeeds.
6. Upon commit, retain the reservation across the file's entire lifetime.
7. Once the file is deleted successfully, release the reservation.

If input size is trusted and bounded, reserve it upfront. If unknown, reserve chunk-by-chunk before each write and stop immediately when quota runs out.

### 4.1. Never trust Content-Length or caller metadata

Client-reported sizes may be missing, inaccurate, or spoofed. For unknown-length streams, count actual bytes while reading. Always enforce a maximum file size so one request cannot exhaust the entire quota.

Never allocate a byte array sized from a declared length just to write to a spool; doing so still causes heap pressure before disk quotas take effect. Stream through bounded buffers.

### 4.2. Reservations must be atomic

When multiple producers reserve concurrently, checking and updating quotas must be synchronized. An unsynchronized `if (used + requested <= max) used += requested` is unsafe under concurrent threads without locks or atomic compare-and-set.

Simple quota counter example:

~~~java
final class ByteBudget {
    private final long maximum;
    private long reserved;

    ByteBudget(long maximum) {
        if (maximum < 0) {
            throw new IllegalArgumentException("maximum must be non-negative");
        }
        this.maximum = maximum;
    }

    synchronized boolean tryReserve(long bytes) {
        if (bytes < 0 || bytes > maximum - reserved) {
            return false;
        }
        reserved += bytes;
        return true;
    }

    synchronized void release(long bytes) {
        if (bytes < 0 || bytes > reserved) {
            throw new IllegalArgumentException("invalid release");
        }
        reserved -= bytes;
    }

    synchronized long reservedBytes() {
        return reserved;
    }
}
~~~

This example uses `synchronized` to demonstrate atomic reservations within a single JVM. Production code needs file-count budgets, per-tenant budgets, idempotent reservation handles, and post-restart state recovery.

### 4.3. Releasing reservations at the right time

Do not release quota as soon as the producer finishes writing if the file remains in the spool awaiting a consumer. Disk space is still occupied.

Reservations may be released only after the file has been processed and deleted successfully, or after cleanup confirms the file no longer exists. If deletion fails, keep the reservation or mark cleanup pending; releasing early makes counters report spare capacity while files still occupy disk.

## 5. Managing Spool File Lifecycles

Spool files should have explicit states, using suffixes or metadata:
- `.part`: currently being written; consumers must not read.
- `.ready`: completely written and eligible for processing.
- `.processing`: claimed by a consumer.
- `.done` or deleted: work finished.
- `.failed`: requires bounded retries or dead-lettering.

~~~text
create .part
   |
   | write chunks + validate
   v
flush/close + optional force
   |
   | rename/atomic move
   v
.ready
   |
   | consumer claims
   v
.processing
   |
   +---- success ----> delete + release quota
   |
   +---- retryable ---> bounded retry / delayed retry
   |
   +---- permanent ---> dead-letter / alert
~~~

Filenames should not be the sole source of truth across multiple processes. Use metadata or a claim protocol to prevent two consumers from processing the same file.

### 5.1. Publish files only after writing completes

Never expose partially written files to consumers. Write to `.part`, close streams/channels, verify length/checksum if needed, and then transition to `.ready`. If the filesystem supports atomic moves on the same filesystem, renaming cleanly exposes complete states to consumers.

`ATOMIC_MOVE` depends on the filesystem/provider. If unsupported, use another protocol for consumers to confirm commit, such as writing a manifest/marker last. Never assume cross-filesystem moves are atomic.

### 5.2. Handling crashes between states

Processes can stop after creating `.part` or after moving to `.ready` but before updating metadata. Startup reconciliation must:
- Locate stale `.part` files and check whether an owner is still active.
- Verify `.ready` files have valid metadata/lengths.
- Locate `.processing` files abandoned by dead workers.
- Identify completed-but-undeleted files.
- Rebuild byte/file accounting from actual files on disk.
- Avoid deleting another instance's files without verifying ownership/leases.

Do not delete all `.part` files on startup when multiple replicas share a volume; another process may actively be writing them. Use instance-specific directories, leases/locks, or a minimum age exceeding maximum write duration.

### 5.3. Deletion and space reclamation

`Files.deleteIfExists(path)` can throw `IOException`. Release the corresponding reservation only after deletion succeeds or the file is confirmed absent.

On Unix-like systems, deleting a filename while descriptors remain open hides the entry from directories without freeing space until the last handle closes. On Windows, deleting open files typically has different semantics and can fail depending on share modes. Close all streams/channels/mappings before deleting.

## 6. Backpressure When the Spool Nears Full

Backpressure signals upstream producers when consumers or storage lack capacity. The goal is matching ingestion rate to processing capability, keeping backlogs bounded, and protecting system reserves.

Available responses:
- Reject new requests immediately when reservations fail.
- Wait for quota within a bounded timeout.
- Pause reading request bodies to leverage protocol flow control.
- Throttle producer rates or batch sizes.
- Reduce concurrency of data-generating jobs.
- Route optional tasks to a separate queue with its own quota.
- Return overload errors so callers retry later with backoff.

No single policy suits all workloads. Synchronous requests with tight deadlines should usually fail fast; internal batches can wait briefly; message consumers can pause/resume or nack so the broker holds the backlog.

### 6.1. Failing fast

When byte or file slots cannot be reserved, return a clear error before reading or writing the full payload. At the HTTP layer, `429` typically fits caller/tenant quotas; `503` fits transient service-wide capacity exhaustion. Pick status codes per your API contract and retry semantics.

Responses should include retry guidance where possible without promising when capacity will clear unless backed by real forecasts. Emit metrics by rejection reason: byte quota, file quota, writer limit, low filesystem space, or tenant quota.

### 6.2. Bounded waiting

Producers can wait briefly for a reservation. However, waiters hold request contexts and may hold sockets or payloads. Therefore:
- Cap the maximum number of waiters.
- Set wait timeouts shorter than the overall deadline.
- Avoid holding unnecessary connections or locks while waiting.
- Cancel waiters when callers disconnect or deadlines expire.
- Never let virtual threads wait indefinitely merely because thread overhead is low.

If waiter counts are unbounded, backpressure simply shifts the backlog from files into memory and thread state.

### 6.3. Network-layer flow control

For streamed request bodies, the application can pause reading when disk quotas near exhaustion. TCP receive windows or framework flow control can slow the sender down. In HTTP/2, frameworks adjust stream/window behavior; use server APIs rather than assuming skipping reads automatically produces clean backpressure.

If the server buffers the entire body into heap before invoking handlers, pausing reads inside the handler is too late. Configure body size limits and streaming at the ingress layer.

## 7. Bounding Queues and Writer Concurrency

Byte quotas limit reserved space, yet concurrent operations must also be capped. Too many writers cause I/O contention, inflate file descriptors, create many small files, and destabilize consumers.

A typical design includes:
- A bounded queue holding small descriptors rather than large payloads.
- A bounded number of writers.
- Byte and file-count budgets.
- Consumers bounded by I/O and CPU capacity.
- Rejection or producer pausing when the queue fills.

~~~java
ThreadPoolExecutor spoolWriters = new ThreadPoolExecutor(
        4,
        4,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.AbortPolicy());
~~~

This pool caps concurrency at four writers and 100 queued tasks. Queues should store small metadata/handles or streamable sources rather than hundreds of large byte arrays. If tasks capture entire payloads inside lambdas, queues still inflate heap even though data eventually lands on disk.

### 7.1. Avoid arbitrary CallerRuns for disk I/O

`CallerRunsPolicy` executes writes directly on the submitting thread when the pool is full. If the caller is an event loop, request worker, or thread holding locks/connections, blocking disk I/O can stall that layer.

Use explicit rejection, admission control, or producer pausing when callers cannot safely perform synchronous writes. Caller-runs is appropriate only when submitting threads can tolerate write latency and inline execution is intentional.

### 7.2. Bound by bytes, not just task count

A 100-task queue might hold 100 KiB or 10 GiB depending on payload size. If queued tasks carry data, bound total bytes captured in the queue. Better yet, stream data through fixed buffers so the queue holds only paths, IDs, or tiny metadata.

## 8. Per-Tenant Quotas and Fairness

When multiple tenants share a spool, a global quota does not stop one tenant from monopolizing capacity. Enforce per-tenant or workload-class quotas to protect fairness.

Example:
- Global spool budget: 20 GiB.
- Tenant A: max 5 GiB.
- Tenant B: max 3 GiB.
- Background batch: max 4 GiB.
- Remainder: shared capacity for smaller tenants and bursts.

Numbers are illustrative. Sub-quotas need not sum strictly to the global quota; a shared pool can absorb unused headroom.

### 8.1. Do not split rigidly

Tenants vary in traffic and SLAs. Quotas can align with tiers, contracts, priority, or business limits. Every tenant, however, remains subject to the global hard cap and maximum file size.

### 8.2. Preventing starvation

If a heavy tenant continuously drains shared capacity, smaller tenants can starve. Mitigation options include:
- Minimum reservations for priority workloads.
- Weighted fair scheduling.
- Per-tenant queues.
- Hard quotas plus shared overflow.
- Round-robin or bounded-priority admission.

Fairness adds complexity; apply only what is needed. Regardless of policy, never allow tenants to breach the global disk budget.

## 9. Cleanup, TTLs, and Orphaned Files

Spool files must have terminal lifecycles. Files must not sit indefinitely simply because a consumer died or metadata was lost.

Cleanup policies should define:
- Maximum age for `.part` files.
- Retry limits for `.failed` files.
- Retention for `.done` files if needed for auditing.
- Lease timeout for `.processing` files before expiration.
- Maximum dead-letter capacity.
- Cleanup batch size per cycle.
- Safeguards against deleting files actively used by other processes.

### 9.1. Age-based cleanup with ownership checks

Never delete files solely because they end in `.part`. Verify:
- The file resides inside the service-owned spool directory.
- The owner/lease has expired or the owning instance is dead.
- No other process holds a lock on the file.
- File age exceeds a safe threshold.
- No newer status metadata exists.

When multiple replicas share a volume, give each instance its own directory or use a reliable claim/lease protocol.

### 9.2. Failed cleanup must not decrement accounting

If deletion fails, the file may still occupy disk. Keep the reservation or mark cleanup pending and retry later. Releasing quota immediately causes the application to admit new data before actual space is reclaimed.

### 9.3. Post-restart reconciliation

In-memory counters vanish on restart while spool files remain on disk. On startup:
1. Block new admissions or allow only minimal traffic.
2. Scan only the service's spool directory.
3. Read metadata/sizes of surviving files.
4. Classify `.part`, `.ready`, `.processing`, and `.failed`.
5. Restore byte/file reservations.
6. Handle orphans per leases/TTLs.
7. Open normal admission only once accounting is consistent.

If scanning huge directories is slow, use a manifest/journal for fast recovery paired with periodic audits. Manifests must be crash-safe and handle partially written trailing records.

## 10. Disk Full and Write Errors

Even when application quotas show room, the filesystem can still run out of space due to other processes, logs, inodes, or external quotas. Errors typically surface as `IOException`/`FileSystemException`; exact reason strings depend on the provider and OS.

When a write fails:
- Stop writing the current file.
- Close streams/channels.
- Never publish the `.ready` file.
- Clean up the `.part` file if possible.
- Retain accounting if the file could not be deleted.
- Alert and throttle admission.
- Return an error to the producer per contract.
- Avoid tight retry loops while the filesystem remains full.

There is no single standard `IOException` subtype for all `ENOSPC` cases across all providers. Log exception class, reason, path, and filesystem metrics instead of matching fixed message strings.

### 10.1. Temp files can raise peak disk above logical quota

When replacing files, the application may hold both the old copy and the new temp file simultaneously. Quotas must account for concurrent peaks rather than final file sizes alone.

If consumers generate new outputs from spooled inputs, total disk footprint can reach input + output + temp + retry copies. Each step needs clear budgets and ownership.

### 10.2. Stop admitting before hitting the hard limit

Use a high-water mark below the hard limit. For example, at 80–90% quota, throttle admissions or reject low-priority workloads, keeping the remainder as headroom for consumers to finish, clean up, and write logs. Tune exact percentages from bursts, drain rates, and safety reserves.

## 11. Disk Quotas in Containers and Multi-Process Setups

In containers, ephemeral storage can be shared across writable layers, logs, and temp volumes depending on the platform. A service may observe free space on the filesystem while the container nears its ephemeral-storage limit or volume quota.

Monitor:
- Filesystem free bytes and inodes.
- Container ephemeral-storage usage/limits.
- Volume/PVC capacity and quotas.
- Writable layer and log usage.
- Project/user quotas if configured.
- Consumption by other processes sharing the mount.

### 11.1. In-memory quotas apply only to one process

A synchronized `ByteBudget` coordinates threads only within one JVM. If two processes or multiple replicas write to a shared volume, each can reserve up to its local max and collectively exceed the volume limit.

Options:
- Partition fixed quotas per instance based on maximum replica count.
- Use filesystem/project quotas for hard enforcement.
- Use a shared coordinator/lease store for global reservations.
- Provision separate volumes per instance.
- Use database transactions or distributed locks if consistent reservations are required.

Distributed quotas must handle coordinator failures, lease expiration, and process crashes between reserve/write/release. Local hard caps remain useful to protect individual instances.

## 12. File Descriptors, Inodes, and Memory Mapping

Every open spool file can consume a file descriptor. Too many concurrent writers/readers can hit `nofile` limits even with ample disk bytes. Close streams/channels immediately when done; never hold handles open while files sit waiting for consumers.

File counts also consume inodes or metadata. Many tiny files can exhaust filesystem inodes before bytes run out. Use file rotation, batching, or segmented files when workloads produce excessive small files.

Memory-mapped files still occupy filesystem capacity and can retain mappings/native resources after mapping. Never treat mapping as a way to free disk space. Lifecycles for mappings, file handles, and file deletion vary by JDK/OS; confirm mappings are no longer used before cleanup. Avoid mapping entire unbounded spools into address space.

## 13. Spool Security

Spools may contain user or sensitive data. Enforce:
- Dedicated directories with least-privilege permissions.
- Unique-name file creation APIs such as `Files.createTempFile`.
- Never building paths directly from input filenames.
- Path normalization and validation to prevent traversal.
- Never following symlinks outside the spool during cleanup.
- Restricting read permissions from other users/processes.
- Encrypting data when required by security policies with proper key management.
- Enforcing TTLs and deleting data per retention rules.
- Never writing payloads or secrets into logs.

Cleanup jobs must operate strictly within the service-owned root directory. Avoid following symbolic links that could delete files outside the spool area.

## 14. Metrics and Alerting

Monitor application quotas alongside real filesystem metrics. Key metrics:

| Metric | Meaning | Alert When |
| --- | --- | --- |
| `spool_bytes_reserved` | Bytes reserved in the application | Sustained near hard quota |
| `spool_bytes_on_disk` | Actual file bytes on disk | Grows without matching accounting increases |
| `spool_files` | Number of spool files | Near file-count/inode budget |
| `spool_oldest_file_age` | Age of oldest file | Exceeds SLA/TTL |
| `spool_write_bytes_total` | Total bytes written | Incoming rate exceeds drain rate |
| `spool_read_delete_bytes_total` | Bytes processed/deleted | Drain rate drops |
| `spool_rejected_total` | Rejected requests | Spikes or remains elevated |
| `spool_reservation_wait_seconds` | Quota wait duration | p95/p99 rises |
| `spool_cleanup_failures_total` | File deletion errors | Increases or persists |
| `filesystem_usable_bytes` | Remaining usable space | Approaches safety reserve |
| `filesystem_free_inodes` | Remaining free inodes | Approaches 0 |
| `open_file_descriptors` | Currently open FDs | Approaches process limit |

### 14.1. Monitoring ingress vs. drain rates

Record incoming bytes/sec and drained bytes/sec separately. When ingress exceeds drain over sustained periods, project time-to-full and engage backpressure early.

A useful indicator is estimated time until full:

~~~text
time_to_full ≈ remaining_spool_bytes / (incoming_rate - drain_rate)
~~~

Calculate this only when `incoming_rate` exceeds `drain_rate` and rates are relatively stable. This is an approximate projection, not a guarantee.

### 14.2. High-water and low-water marks

Use two thresholds:
- High-water: begin throttling admissions or rejecting low-priority workloads.
- Low-water: allow admissions to ramp back up once consumers free enough capacity.

Distinct thresholds prevent rapid oscillation around a single cutoff point. Tune them based on bursts and drain times rather than arbitrary percentages.

## 15. Example: Reservation-Backed Spool Write Flow

Quota counters must track both reserved bytes and existing file counts. Reservations are bound to a specific file and released only after the file is deleted.

~~~java
final class SpoolBudget {
    private final long maxBytes;
    private final long maxFileBytes;
    private final int maxFiles;
    private long reservedBytes;
    private int reservedFiles;

    SpoolBudget(long maxBytes, long maxFileBytes, int maxFiles) {
        if (maxBytes < 0 || maxFileBytes < 0 || maxFiles < 0) {
            throw new IllegalArgumentException("invalid spool limits");
        }
        this.maxBytes = maxBytes;
        this.maxFileBytes = maxFileBytes;
        this.maxFiles = maxFiles;
    }

    synchronized Reservation tryOpenFile() {
        if (reservedFiles >= maxFiles) {
            return null;
        }
        reservedFiles++;
        return new Reservation(this);
    }

    private synchronized boolean reserveMore(Reservation r, long bytes) {
        if (r.closed || bytes < 0
                || bytes > maxFileBytes - r.bytes
                || bytes > maxBytes - reservedBytes) {
            return false;
        }
        r.bytes += bytes;
        reservedBytes += bytes;
        return true;
    }

    private synchronized void release(Reservation r) {
        if (!r.closed) {
            reservedBytes -= r.bytes;
            reservedFiles--;
            r.closed = true;
        }
    }

    static final class Reservation implements AutoCloseable {
        private final SpoolBudget owner;
        private long bytes;
        private boolean closed;

        private Reservation(SpoolBudget owner) {
            this.owner = owner;
        }

        boolean tryReserve(long bytes) {
            return owner.reserveMore(this, bytes);
        }

        @Override
        public void close() {
            owner.release(this);
        }
    }
}
~~~

This example shows quota management inside a single JVM. All byte/file updates synchronize on the same budget. Reservation handles close idempotently so multiple cleanup paths cannot double-release. Production code should add per-tenant quotas, persistence/reconciliation, and metrics.

Chunked streaming can be implemented as follows:

~~~java
SpoolBudget.Reservation reservation = budget.tryOpenFile();
if (reservation == null) {
    throw new ServiceOverloadedException();
}

Path temp = null;

try {
    Files.createDirectories(spoolDirectory);
    temp = Files.createTempFile(spoolDirectory, "spool-", ".part");

    try (InputStream input = source;
         OutputStream output = Files.newOutputStream(
                 temp, StandardOpenOption.WRITE)) {
        byte[] buffer = new byte[64 * 1024];
        int count;

        while ((count = input.read(buffer)) != -1) {
            if (count == 0) {
                throw new IOException("input made no progress");
            }
            if (!reservation.tryReserve(count)) {
                throw new SpoolQuotaExceededException();
            }
            output.write(buffer, 0, count);
        }
    }

    Path ready = spoolDirectory.resolve(
            temp.getFileName().toString().replace(".part", ".ready"));
    Files.move(temp, ready, StandardCopyOption.ATOMIC_MOVE);
    temp = ready;
    return new SpoolEntry(ready, reservation);

} catch (IOException | RuntimeException failure) {
    if (temp == null) {
        reservation.close();
    } else {
        try {
            Files.deleteIfExists(temp);
            reservation.close();
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
            // Retain reservation; janitor/reconciliation must handle orphan.
        }
    }
    throw failure;
}
~~~

`SpoolEntry` owns both the file path and the reservation. When the consumer finishes, it closes streams/channels first and deletes the file; only after deletion succeeds does it call `reservation.close()`. If deletion fails, keep the reservation and schedule cleanup retry. If atomic move is unsupported, never publish the ready file with an operation failing consistency requirements; choose a verified fallback protocol.

This illustrative snippet should be integrated with service error APIs, deadlines, cancellation, metadata, and a janitor. Once the file is committed, the producer must not release the reservation; ownership transfers to `SpoolEntry`/consumer.

## 16. Operational Runbook When Spool Nears Full

1. Check `spool_bytes_reserved`, actual bytes on disk, and file counts.
2. Compare incoming rates against drain rates.
3. Inspect oldest file age and consumer health.
4. Check filesystem usable bytes, inodes, and container storage limits.
5. Identify which tenant/job is consuming quota.
6. Temporarily throttle or reject producers by priority.
7. Recover consumers or downstream dependencies if failing.
8. Clean up orphaned files only after verifying ownership/leases.
9. Inspect delete failures and open file descriptors.
10. Restore admission only once capacity drops below the low-water mark.
11. Post-incident, reconcile accounting against actual files and tune quotas.

Never delete `.processing` spool files just to free disk space without knowing whether a consumer is actively reading them. Forcible deletion can corrupt jobs or trigger uncontrolled consumer retries.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checking free space alone before writing | Concurrent writers exceed quota | Atomic reservations prior to writing |
| Limiting bytes only | Inode exhaustion from tiny files | Cap file counts as well |
| Limiting task count only | Queues hold massive payloads and bloat heap | Bound by bytes and stream data |
| Releasing quota right after writing finishes | Files still occupy disk while awaiting consumers | Release only after successful deletion |
| Releasing quota despite delete error | Accounting underreports actual usage | Keep reservation and retry cleanup |
| Deleting all `.part` files on startup | Deletes files actively written by other processes | Verify ownership/leases and safe TTLs |
| Using in-memory quotas across multiple replicas | Aggregate disk usage breaches global limit | OS quotas or shared coordinator |
| Retrying continuously on disk full | Adds I/O and log load without freeing space | Back off and halt admissions |
| Queuing tasks with huge byte arrays | Heap climbs despite using a spool | Queue small metadata, stream via bounded buffers |
| Using CallerRuns on event loops | Disk I/O blocks the event loop | Reject/pause producers or use dedicated workers |
| Omitting a safety reserve | Spool fills logs and filesystem | High-water marks and reserved capacity |
| Ignoring inode metrics | File creation fails despite free bytes | Monitor inodes and file counts |

## 18. Design Checklist

- [ ] Hard quotas configured for both bytes and file count.
- [ ] Maximum file size and maximum age enforced.
- [ ] Safety reserve withheld for logs and system operations.
- [ ] Reservations updated atomically prior to writing.
- [ ] Chunked streaming used instead of buffering whole payloads in heap.
- [ ] Queues and writer concurrency bounded.
- [ ] Queues avoid holding large payloads unnecessarily.
- [ ] Backpressure/rejection engaged when capacity runs out.
- [ ] Per-tenant or workload-class quotas enforced when fairness is needed.
- [ ] `.part` files blocked from consumer reads prior to commit.
- [ ] Cleanup deletes only files with verified ownership.
- [ ] Reservations released only after files are deleted.
- [ ] Startup reconciliation restores accounting after crashes.
- [ ] Filesystem bytes, inodes, container limits, and FDs monitored.
- [ ] Retries bounded and non-idempotent writes avoided.
- [ ] Runbooks ready for spool high-water and disk-full states.

A spool absorbs bursts only within a finite budget. Byte/file quotas stop one workload from consuming the disk; pre-write reservations prevent concurrent producers from overshooting limits; bounded queues and backpressure align ingestion rate with consumer capacity; and cleanup plus reconciliation keep accounting consistent with actual files. When paired with filesystem/container quotas, safety reserves, and ingress/drain rate metrics, spools protect heaps and pipelines without turning disk into an unbounded queue.
