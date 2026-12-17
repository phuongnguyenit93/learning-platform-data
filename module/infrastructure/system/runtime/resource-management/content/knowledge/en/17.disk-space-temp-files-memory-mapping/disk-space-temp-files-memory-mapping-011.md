# Handling Disk Full and Slow I/O While Reclaiming Resources

An application can suffer write failures even when heap is plentiful and CPU is idle. A full volume, exhausted container quota, depleted inodes, a filesystem remounting read-only, or sluggish storage hardware can cause file operations to fail or stall abnormally. When that happens, temp and staging files may be left behind; workers continue holding file descriptors, buffers, request contexts, or connections; I/O queues back up and stall other parts of the runtime.

Handling this properly requires doing three things simultaneously: accurately identifying the storage failure class, throttling new work so backlogs stop growing, and reclaiming resources strictly according to the in-flight operation's lifetime. Never delete files while workers are still writing, never spin-retry out-of-space errors, and never treat timeouts or cancellations as proof that I/O has stopped.

This lesson belongs to the **RUNTIME_RESOURCE_MANAGEMENT** module: managing CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; controlling allocation/reclamation lifecycles, setting timeouts, bounding load, monitoring JVM/containers, and resolving bottlenecks or leaks. The focus here is responding to disk-full and slow-I/O conditions while closing handles, freeing buffers, cleaning temp files, and keeping the service within its resource budgets.

## 1. Identifying Storage Failure Modes

Not every write failure is a full disk. Classify the error before deciding to retry, shed load, or clean up.

| Situation | Common Symptoms | Impact |
|---|---|---|
| Out of blocks/space | `ENOSPC`, `No space left on device` | Cannot allocate additional blocks for data or metadata |
| Quota exceeded | `EDQUOT`, `Disk quota exceeded` | User/project/container hits limit even while overall filesystem has space |
| Out of inodes | Creating new files fails despite free bytes | Cannot create new directory entries or files |
| Read-only filesystem | `Read-only file system` | Writes, renames, and certain metadata operations fail |
| Device/filesystem error | I/O error, stale handle, filesystem unavailable | Reads/writes fail or outcomes become uncertain |
| High I/O latency | Writes/flushes/reads stall, queue depth rises | Workers, buffers, and requests are held longer |
| Storage throttling | Throughput capped or latency climbs with load | Increasing concurrency can worsen the condition |

In Java, many of these surface as `IOException` or subclasses. Never classify failures solely by matching exception message strings, since wording varies by OS, filesystem, and provider. Record exception type, operation, relative path, filesystem, job ID, and contemporaneous storage metrics.

### 1.1. Byte capacity and inodes are two separate budgets

A filesystem can have gigabytes free yet run out of inodes because the application created millions of small files. Conversely, inodes may remain while a few huge files fill block storage. Track all of:

- Used bytes, free bytes, and quotas applied to the process/container.
- Used/remaining inodes if exposed by the filesystem.
- File and directory counts owned by the application.
- Largest file size and oldest artifact age.
- Per-minute file/byte creation rates and cleanup rates.

Do not rely solely on logical file sizes. Sparse files, compression, copy-on-write, and filesystem snapshots can cause logical size to differ from physical allocation.

## 2. Checking Capacity Before Writing

Java NIO provides `FileStore` for observing filesystem capacity:

~~~java
FileStore store = Files.getFileStore(tempRoot);
long totalBytes = store.getTotalSpace();
long usableBytes = store.getUsableSpace();
long unallocatedBytes = store.getUnallocatedSpace();
~~~

`getUsableSpace` is usually most relevant to applications because it approximates space usable by the process, yet it remains only a snapshot. Another process may write immediately after measurement; container quotas or volume plugins may follow separate semantics; the call does not reserve space for subsequent writes.

Therefore, never rely on checks like "more than 100 MB free means writing will succeed." Use it for early admission control while still handling `IOException` during actual writes.

### 2.1. Preserving headroom

Never let normal workloads consume an entire volume. Keep headroom for:

- Staging and temporary files currently being created.
- Filesystem metadata, journals, and directory entries.
- Logs, checkpoints, and recovery state.
- Cleanup retries or quarantine storage.
- Load bursts and lag between metric sampling and writes.

Enforce per-job/per-tenant quotas and cap upload/export sizes. When storage approaches thresholds, reject new work or reduce concurrency before the volume fills. Do not wait until the entire system can no longer write logs or operational state.

### 2.2. Never confuse host capacity with container quotas

Containers can have independent ephemeral storage limits or volume quotas. Free space on the host does not mean the container is allowed to write. Measure from inside the container and reconcile against orchestrator/runtime quotas.

On shared volumes, capacity is shared across replicas. Each replica observing free space does not mean cluster-wide concurrency stays within budget. Account for total writers, expected bytes, and aggregate write rates across all instances.

## 3. Writing Files Safely Under Out-of-Space Risk

File writes can fail after partial data has been written. Never treat a write sequence as an atomic transaction. Writing directly to the destination path can expose partial files or half-overwritten legacy files to consumers.

A safer workflow:

1. Create a staging file inside the target directory or same filesystem.
2. Write data into the staging file.
3. Handle partial writes properly per API contract.
4. Flush/force if durability is required.
5. Close channels/streams and check for close errors.
6. Verify checksum, size, or format.
7. Publish via atomic move if supported by the filesystem.
8. On failure, delete the staging file; if deletion fails, record cleanup pending.

### 3.1. FileChannel example

`FileChannel.write` may write fewer bytes than remain in the buffer. Loop until the buffer is exhausted:

~~~java
static Path writeAndPublish(
        Path targetDir, Path target, byte[] payload) throws IOException {
    Path staging = Files.createTempFile(targetDir, "export-", ".part");

    try {
        try (FileChannel channel = FileChannel.open(
                staging,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(payload);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(staging, target, StandardCopyOption.ATOMIC_MOVE);
        return target;
    } catch (IOException | RuntimeException | Error failure) {
        try {
            Files.deleteIfExists(staging);
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

This example assumes `targetDir` and `target` share the same filesystem, `target` has a defined overwrite policy, and `payload` is already size-bounded. `ATOMIC_MOVE` may not be supported by the provider; in that case `Files.move` throws `AtomicMoveNotSupportedException`. Decide explicitly whether to fail or use a different publish protocol; never silently copy to the final filename and call it atomic.

`force(true)` asks the provider to flush file content and metadata per its contract, yet does not protect all hardware or filesystems against every power-loss scenario. It can also add substantial latency. Use it only when durability demands it, and measure its cost.

### 3.2. Errors can surface on close or force

Some write errors surface only during `flush`, `force`, or `close` because filesystems/devices report errors asynchronously. Therefore, a write call returning normally is not enough to declare the file complete.

Try-with-resources closes the channel even if writing throws an exception; if closing also fails, Java preserves the primary exception and attaches close errors as suppressed exceptions. Log both primary and suppressed exceptions when diagnosing storage errors.

## 4. Cleaning Up Staging Files on Disk Full

When writing fails due to `ENOSPC` or quota exhaustion, the staging file may still exist and occupy whatever bytes were written. Cleanup must run immediately after the writer closes its handles.

Steps:

- Stop writing further data to the staging file.
- Close streams/channels.
- Delete the staging file if no longer needed for resuming.
- If the file must be kept to resume, transition job state to partial/retryable and enforce quotas/TTLs.
- If deletion fails, persist compact cleanup metadata elsewhere with available capacity or ship metrics/logs off the failing volume.

Deletion is itself a filesystem operation and can fail on severe storage errors, read-only mounts, or full metadata blocks. Never assume cleanup always succeeds during disk-full events. Design a startup scavenger to sweep leftover artifacts once storage recovers.

### 4.1. Never delete files actively used by workers

If a worker is still writing, deleting the file on request timeout can trigger errors or create orphaned files depending on the OS. Cancellation is only a request; wait for the worker to exit the file operation or use an API with explicit abort semantics.

The worker owning the staging file should close and clean it up in `finally`. External owners may delete artifacts only after confirming worker termination or acquiring cleanup ownership via a state machine.

### 4.2. Preserving ability to record cleanup state

If a volume hosting both temp files and logs/state fills up, the application may be unable to record pending cleanup state. Route operational logs to `stdout`/`stderr` or an external logging system; keep recovery metadata tiny and store it where capacity is reserved.

Some systems pre-provision a separate reserve area for recording error state or completing cleanup. Never rely on creating new reserve files once the volume is already full; reserves must be provisioned ahead of time and released in a controlled manner.

## 5. Handling Inode Exhaustion and Small Files

When inodes run out, deleting old files frees inodes for reuse, yet creating new marker/log files may fail beforehand. Avoid creating one file per event or request if metadata can be batched.

Mitigations:

- Cap concurrent files per job/tenant.
- Pack many small records into segment files.
- Use bounded queues and batch writers.
- Prune old files per TTL after confirming inactivity.
- Monitor inode usage and per-directory file counts.
- Avoid spin-retrying marker file creation after hitting inode exhaustion errors.

Never delete files blindly by age. An older file may still be read, mapped, or held by a long-running job. Use active leases/locks or job metadata to identify stale artifacts.

## 6. How Does Slow I/O Hold Resources?

When storage latency climbs, each worker spends longer inside read/write operations. At constant arrival rate, in-flight work grows according to Little's Law:

\[
L = \lambda \times W
\]

Where `L` is the average number of operations in the system, `λ` is the steady-state arrival/completion rate, and `W` is the average time spent in the system.

For example, if 100 write tasks arrive per second and average write latency rises from 50 ms to 1 second, average concurrent in-flight tasks rise from roughly 5 to 100. Those tasks can hold:

- File descriptors and `FileChannel`s.
- `ByteBuffer`/direct buffers or byte arrays.
- Request bodies and heap object graphs.
- Semaphore permits or executor workers.
- Connections or transactions if held open across file writes.
- Partial temp files and job metadata.

Adding more threads to mask latency increases device contention, raises queue depth, and worsens latency further. Virtual threads reduce platform thread overhead for certain blocking operations, yet neither increase disk throughput nor eliminate held heap, file descriptors, and buffers.

## 7. Bounding I/O Concurrency

Enforce limits per volume or workload class rather than letting every request issue unbounded I/O. A `Semaphore` can cap concurrency:

~~~java
final class DiskWriter {
    private final Semaphore permits = new Semaphore(8);

    void write(Path path, byte[] data) throws Exception {
        if (!permits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
            throw new RejectedExecutionException("Storage is overloaded");
        }
        try {
            Files.write(path, data);
        } finally {
            permits.release();
        }
    }
}
~~~

A limit of 8 is illustrative; calibrate from benchmarks, storage class, file size, and quotas. All writers targeting the same volume must share a common budget to bound aggregate load. A semaphore caps concurrent operations only; it does not cap total bytes or file counts. Pair it with max file sizes, per-job quotas, and total disk budgets.

### 7.1. Bounded executors for blocking I/O

To isolate file I/O from request threads, use an executor with bounded workers and a bounded queue:

~~~java
ThreadPoolExecutor ioExecutor = new ThreadPoolExecutor(
        4,
        4,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.AbortPolicy()
);
~~~

When the queue fills, `AbortPolicy` rejects tasks with `RejectedExecutionException` so callers can return 429/503 or record unaccepted work. Never use unbounded queues for slow I/O, as backlogs retain objects and payloads in heap.

`CallerRunsPolicy` applies backpressure, yet if callers are event-loops, HTTP acceptors, or threads holding locks/connections, it stalls request handling directly. Choose rejection policies matching the submitting thread and job semantics.

Executors must have clear owners and shutdown lifecycles. Never create a new pool per request. Size queue capacity around maximum wait times and per-task retained memory, not worker count alone.

### 7.2. Separating quotas by I/O class

Large uploads, log appends, report exports, cache spills, and small-file writes have distinct profiles. One wave of large exports can starve interactive uploads of permits. Separate bulkheads by workload class while ensuring aggregate quotas stay within volume capacity.

Never hold database connections or application locks while waiting for disk permits or writing files. Prepare data snapshots, release connections/locks, and execute file I/O in an isolated scope where business rules permit.

## 8. Timeouts, Cancellation, and I/O That Does Not Stop Immediately

An HTTP-layer timeout does not guarantee a file write has stopped. Cancelling a `Future` likewise does not always interrupt underlying I/O. Synchronous operations may return only when the syscall/provider completes; behavior varies by OS, filesystem, and handle type.

Design for:

1. End-to-end deadlines on requests/jobs.
2. Timeouts on queue admission and permit acquisition.
3. Checking cancellation before starting each subsequent chunk.
4. Using I/O APIs with clear close/cancellation semantics when aborting.
5. Never deleting staging files while the writer may still write.
6. Closing handles and releasing permits in `finally` once the operation ends.
7. Recording cleanup pending if the worker fails to exit within its deadline.

For file I/O, timeouts reliably bound waiting at queues and admission gates, yet not all filesystem operations support mid-syscall cancellation. Never promise callers a file is deleted merely because a future transitioned to cancelled.

## 9. Buffers and Memory-Mapped Files Under Slow Storage

Slow storage keeps buffers pinned longer. With direct `ByteBuffer`s or buffer pools, releasing a buffer early while I/O still uses it can corrupt written data or allow reuse during an unfinished operation.

Rules:

- Retain buffers until I/O completes per the API contract.
- Never return buffers to pools while callbacks/operations still read them.
- Cap total in-flight buffer bytes, not just task counts.
- Stream in bounded chunks instead of materializing full files in heap.
- Use leases/reference counts for shared buffers.
- Monitor direct memory, heap allocations, and bytes queued for writes.

With memory-mapped files, page faults or writebacks can trigger high latency. Closing `FileChannel` does not unmap mappings; active mappings can retain pages and block deletion/replacement on certain OSes. Stop issuing new mappings, wait for readers/writers to finish, and use JDK-appropriate lifetime APIs prior to cleanup.

Avoid calling `force` after every tiny byte/chunk unless strict durability demands it. Batch writes into chunks and choose force points according to acceptable data-loss windows.

## 10. Conditional Retries Without Amplifying Incidents

Retries help transient faults, yet retrying immediately on disk full adds zero space. Tight retry loops amplify log, CPU, queue, and I/O pressure.

| Error | Handling Strategy |
|---|---|
| `ENOSPC` | Stop admitting new writes, clean inactive artifacts, wait for capacity recovery |
| `EDQUOT` | Throttle/reject quota-bound workloads, notify quota owner or clean the specific tenant |
| Inode exhaustion | Clean stale files, cut down small files, consolidate into segments |
| Read-only filesystem | Stop writes, alert operations, avoid continuous retries |
| Transient I/O error | Bounded retries with exponential backoff and jitter if idempotent |
| Slow but succeeding I/O | Cut concurrency, apply backpressure, investigate storage saturation |
| Unknown I/O error | Log exception/cause, keep artifacts recoverable, avoid infinite retries |

Retries require idempotency. When uncertain whether a prior write published, use job IDs, checksums, and publish states to prevent duplicate files or overwriting newer valid data.

## 11. Reclaiming Resources in Order

When a write fails or is cancelled, clean up according to ownership:

1. Stop accepting new data for the job.
2. Signal the worker to stop at a safe checkpoint.
3. Wait for operations holding files/buffers to exit within a deadline.
4. Close `OutputStream`/`FileChannel`.
5. Release buffer/direct memory leases.
6. Delete staging files unless needed to resume.
7. Release semaphore permits and executor capacity.
8. Close other job-owned resources; return borrowed connections to pools.
9. Update job state to `FAILED`, `CANCELLED`, or `CLEANUP_PENDING`.

Avoid holding database connections while waiting for slow file cleanups when stages can be separated. Record failure status after releasing primary resources; if the database is also failing, store compact telemetry/retry state independently.

### 11.1. Idempotent cleanup

Cleanup can be invoked from `finally`, cancellation handlers, shutdown coordinators, and startup scavengers. Design for safe repeated execution:

- Use `deleteIfExists` inside owned namespaces.
- Transition job state via compare-and-set or transactions so only one owner cleans up.
- Never release the same semaphore permit twice.
- Never close shared resources from inside a borrower.
- Record cleanup failures for later retry.

Idempotent does not mean ignoring every exception. Permission errors, unavailable filesystems, or invalid paths must be distinguished and alerted.

## 12. Monitoring Slow I/O and Disk Pressure

Measure latency and queues, not throughput alone.

| Category | Metrics |
|---|---|
| Capacity | Used/usable bytes, quotas, inode usage |
| I/O latency | Read/write/flush/force latency p50/p95/p99 |
| Throughput | Bytes read/written per second |
| Queue | Pending I/O tasks, oldest task age, queue wait time |
| Concurrency | Active writers/readers, semaphore permits |
| Temp files | File count, bytes, partial files, oldest artifact |
| Handles | Open file descriptors, active channels |
| Memory | Heap, direct memory, in-flight buffer bytes |
| Errors | `ENOSPC`/`EDQUOT`/I/O errors, retries, cleanup failures |
| Container | Ephemeral storage usage, volume quotas, throttling |

Track latency per filesystem/volume and workload class. Averages may look normal while p99 climbs drastically. Alert when queue age or pending writers climb steadily, space nears quota, inodes near zero, or `CLEANUP_PENDING` stops draining.

### 12.1. OS tools

On Linux, common commands:

~~~bash
df -h
df -i
du -xhd1 /var/lib/my-service/tmp
iostat -xz 1
ls -l /proc/<pid>/fd | wc -l
~~~

`df -h` shows block usage; `df -i` shows inodes; `du` breaks down directory space; `iostat -xz` exposes device utilization/await/queues; FD count shows open files/sockets held by the process. Ensure proper permissions and interpret metrics per storage type.

On Windows, correlate volume free space, quotas, process handle counts, and disk read/write latency using Performance Monitor or platform monitoring. In containers/orchestrators, inspect both ephemeral storage requests/limits and volume metrics.

## 13. Runbook for Disk Full

1. Identify whether the full filesystem/volume hit bytes, quotas, or inodes.
2. Halt or throttle new uploads, exports, and write jobs.
3. Locate the directories and artifact categories consuming space.
4. Check active jobs, open handles, mappings, and ownership before deleting.
5. Stop non-essential tasks and wait for workers to exit cleanly.
6. Clean up inactive staging/partial files.
7. If deletions fail, record `CLEANUP_PENDING` for deferred retry.
8. Restore capacity/quotas or expand the volume per operational procedures.
9. Verify logs/state can be written and the filesystem is not read-only.
10. Gradually reopen admissions while watching write latency, queues, and capacity.
11. Confirm no partial files were published and no workers keep writing into cleaned artifacts.

Never delete logs, databases, or business data based solely on large size. Confirm ownership, retention, and recoverability first.

## 14. Runbook for Slow I/O

1. Measure read/write/force latency and queue depth per volume.
2. Check throughput, device await/utilization, and storage throttling.
3. Identify which workload class generates the heaviest I/O.
4. Reduce concurrency or shed low-priority workloads.
5. Verify queues are bounded and waiting tasks do not pin heap/connections/locks.
6. Decouple file I/O from request/event-loop threads and database transactions.
7. Tune buffer or batch sizes via benchmarks; avoid excessive flushes/forces.
8. Enforce timeouts on admission/queues and deadlines on jobs.
9. Never cancel/close files mid-operation; confirm termination before cleanup.
10. Ramp load back up gradually once latency and queues stabilize.

If storage is a network filesystem, object-store mount, or distributed volume, distinguish client, network, metadata-server, and backend issues. Adding workers often only deepens storage-side queues.

## 15. Common Mistakes

1. **Watching byte capacity alone:** misses inodes and quotas.
2. **Checking free space alone before writing:** treats snapshots as reservations.
3. **Writing directly to destination files:** exposes partial files to consumers.
4. **Ignoring partial writes:** assumes one `FileChannel.write` writes the entire buffer.
5. **Ignoring close/force errors:** misses deferred storage errors.
6. **Spin-retrying on `ENOSPC`:** creates no space and amplifies load.
7. **Deleting files while workers are writing:** introduces races or corrupted outputs.
8. **Using unbounded I/O queues:** swells heap and task backlogs.
9. **Adding threads to fix slow disks:** increases contention on the same device.
10. **Holding DB connections/locks across file writes:** stalls pools and critical sections.
11. **Releasing buffers immediately on cancel:** I/O may still read the buffer.
12. **Assuming timeouts stop syscalls:** file operations may still be executing.
13. **Watching only host free space:** misses container/volume quotas.
14. **Ignoring cleanup errors without retries/metrics:** orphaned artifacts accumulate silently.
15. **Wiping entire directories without checking ownership:** deletes active files from other jobs/replicas.

## 16. Checklist for Staying Within Resource Budgets

- Monitored bytes, inodes, quotas, and free space per actual volume/container.
- Enforced headroom, max file sizes, and per-job/tenant quotas.
- Written files to staging paths and published under explicit control.
- Handled partial writes, force/flush errors, and close errors.
- Workers close handles before deleting files.
- Distinguished cancellation from operation termination.
- Bounded I/O queues and concurrent writer counts.
- Budgeted buffers/direct memory and in-flight byte counts.
- Avoided holding locks or DB connections while waiting on disk I/O.
- Bounded retries with backoff and idempotency; avoided blind retries on `ENOSPC`/`EDQUOT`.
- Tracked `CLEANUP_PENDING` states, metrics, and startup recovery.
- Observed slow I/O via p95/p99 latency, queue age, and throughput.
- Load tested disk full, inode exhaustion, quotas, and elevated latency.
- Verified recovery without publishing partial files or deleting active artifacts.

Handling disk full and slow I/O safely requires more than adding storage or workers. When capacity is tracked per volume/quota/inode, I/O concurrency and queues are bounded, files publish via staging, and cleanup runs only after handles and workers stop using them, applications can recover without leaking file descriptors, buffers, heap, or disk space.
