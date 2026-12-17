# Spill-to-Disk When Data Exceeds the Heap Budget

A task may need to process datasets larger than the heap memory the application is permitted to use. Reading all data into a `List`, `Map`, byte array, or object graph before processing can spike heap usage, intensify GC activity, and eventually trigger `OutOfMemoryError`. Raising `-Xmx` does not solve every case: containers still impose memory limits, multiple requests may concurrently hold large datasets, and input data can grow unexpectedly.

**Spill-to-disk** is the strategy of moving a portion of intermediate data from the heap to temporary files once data exceeds a configured memory threshold. The application keeps a small working set in memory, writes the overflow to disk, and reads it back via streaming or chunked passes to finish the work. This trades heap pressure for I/O, disk space, and file management overhead; it does not make data free or unbounded.

Within **RUNTIME_RESOURCE_MANAGEMENT**, you need to know how to set memory thresholds and disk budgets, pick out-of-core processing algorithms, manage temp file lifecycles, handle disk full and cancellation, protect temporary data, and monitor resources across the JVM and container.

## Learning Objectives

After this lesson, you will be able to:

- Explain when spill-to-disk is needed instead of holding all data in heap.
- Distinguish between heap budget, memory threshold, disk budget, and per-task capacity limits.
- Choose streaming, chunking, external sort, or partitioned aggregation.
- Create temp files safely and manage ownership/cleanup.
- Read and write data via streaming so the entire file is never reloaded into heap.
- Handle disk limits, quotas, inode exhaustion, and `ENOSPC` errors.
- Coordinate disk budgets with concurrency limits, queues, and backpressure.
- Ensure temp files are cleaned up on success, failure, timeout, or cancellation.
- Understand the impact of `tmpfs`, ephemeral storage, and memory-mapped files in containers.
- Monitor heap, GC, disk usage, spill rates, I/O latency, and orphaned temp files.

## 1. Why Large Data Pressures the Heap

A 200 MB file does not occupy only 200 MB of heap when parsed into objects. Each record may allocate `String`s, collection nodes, wrappers, arrays, and references. Object headers, alignment padding, excess collection capacity, and temporary parsing structures multiply the footprint.

If an application concurrently processes 20 requests, each holding a 150 MB object graph, total memory retained by requests reaches roughly 3 GB before counting the rest of the heap, native memory, thread stacks, and page cache. Tasks can blow through budgets even when each individual request looks acceptable in isolation.

### 1.1. Distinguishing budgets

| Budget | Meaning | Question to Answer |
|---|---|---|
| Heap budget | Heap slice allocated to a workload or service | How much heap remains after baseline and headroom? |
| Per-task memory threshold | Cap on data a single task holds in heap | When does the task begin spilling? |
| Per-task max input | Maximum volume one task is allowed to process | When must oversized inputs be rejected? |
| Disk budget | Temporary disk space allowed | How much total temp data can be held? |
| Concurrency budget | Number of concurrent spilling tasks | How many tasks can read/write disk simultaneously? |

Do not set the memory threshold equal to all remaining free heap. Leave room for other object graphs, I/O buffers, GC headroom, request contexts, and variance across concurrent tasks.

### 1.2. Initial estimation formula

One budgeting approach:

**Heap available for spill workloads = heap budget - baseline - safety headroom - allocation for other workloads**

If N tasks run concurrently and each may retain up to M bytes in heap, total memory across accumulation buffers approaches N × M, excluding overhead and copies made during data transitions.

Therefore, per-task thresholds must be paired with concurrency limits. For instance, an 8 MiB threshold is unsafe if the service allows 1,000 tasks to hold those buffers simultaneously.

## 2. Choosing a Processing Strategy Before Spilling

Spill-to-disk should not be your first choice if the problem can be solved with streaming. Prefer approaches that never hold the full dataset in heap.

### 2.1. Streaming

Read a record, process it, and write the result immediately whenever possible. Memory needs scale with buffers and algorithm state rather than total input size.

Example:

~~~java
try (BufferedReader reader = Files.newBufferedReader(
        inputPath, StandardCharsets.UTF_8);
     BufferedWriter writer = Files.newBufferedWriter(
        outputPath, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        writer.write(transform(line));
        writer.newLine();
    }
}
~~~

Streaming fits per-record transformations, filtering, sequential parsing, and copying. If the algorithm must revisit earlier data or sort the entire dataset, another strategy is required.

### 2.2. Chunking

Split input into bounded chunks, process each chunk, and write intermediate results. For example, process 100,000 records per pass rather than parsing millions of records into a single `List`.

Chunking reduces peak heap but requires defining:

- Chunk size by byte count or estimated footprint.
- How to handle single records larger than the chunk budget.
- Format and ordering of intermediate data.
- How to resume or clean up if a chunk fails.

### 2.3. External merge sort

When sorting datasets larger than heap:

1. Read each chunk fitting within the memory budget.
2. Sort the chunk in heap.
3. Write each chunk as a sorted run to disk.
4. Open the runs and merge in order using a small priority queue.
5. Write output sequentially.

Memory is used primarily for the current chunk plus one record/buffer per run. Cap the number of simultaneously open files during merging; if thousands of runs exist, use multi-pass merging to avoid exceeding file descriptor limits.

~~~mermaid
flowchart TD
    A["Large input"] --> B["Read chunk within memory budget"]
    B --> C["Sort chunk"]
    C --> D["Write sorted run to disk"]
    D --> E{"More input?"}
    E -->|Yes| B
    E -->|No| F["Open runs in bounded groups"]
    F --> G["K-way merge with priority queue"]
    G --> H["Write sequential output"]
    H --> I["Delete temp runs"]
~~~

### 2.4. Partitioned aggregation

For keyed aggregation, partition records using `hash(key)`, write each partition to disk, and process partitions one at a time. Each partition must remain small enough for its aggregation state to fit inside the memory budget.

Hash skew can make one partition abnormally large. Enforce partition size caps, repartitioning strategies, and policies for hot keys.

## 3. Designing Spill Thresholds and Data Limits

### 3.1. Byte-based thresholds

Do not count only record counts. A single record could be a few bytes or many megabytes. Track actual byte counts during reads/writes and cap record lengths while parsing.

A typical policy specifies:

- Memory threshold: crossing this triggers spilling.
- Max bytes per task: crossing this rejects the input or routes to another workflow.
- Global temporary disk budget: total bytes permitted on disk.
- Max concurrent spill tasks: limits I/O load and file descriptors.

### 3.2. Thresholds must include overhead

Input bytes do not equal heap footprint. `ByteArrayOutputStream` can grow capacity exponentially, and `toByteArray()` allocates an extra copy. When parsing text, `String`s and object graphs can occupy far more memory than the raw input bytes.

Set conservative thresholds and measure heap histograms/GC under realistic workloads. For tighter bounds, manage buffers by byte capacity and avoid unnecessary copies.

### 3.3. Never allow unbounded input

Spilling only shifts pressure from heap to disk. Without a max input size, a single request can fill the temp volume. Always cap capacity per task and across the entire service.

## 4. Temp Files: Creation, Writing, and Ownership

Temp files are resources needing clear owners just like streams or sockets. The task creating a file is responsible for deleting it after results are consumed or the operation is cancelled.

### 4.1. Creating temp files safely

~~~java
Path tempFile = Files.createTempFile(
        tempDirectory,
        "spill-",
        ".bin");
~~~

Use unique-name generation APIs instead of building names from request IDs or timestamps. The temp directory should be service-managed, never writable by arbitrary users. On POSIX-capable systems, specify restrictive permissions at creation time via `PosixFilePermissions`.

Never concatenate user-supplied filenames directly. If partitioning by tenant, use validated internal IDs while still letting the API generate random filenames.

### 4.2. Streaming writes

~~~java
Path tempFile = Files.createTempFile(tempDirectory, "spill-", ".bin");
try (OutputStream output = new BufferedOutputStream(
        Files.newOutputStream(tempFile))) {
    input.transferTo(output);
}
~~~

This snippet writes via streaming without loading all input into heap. Production code must also enforce max bytes, disk budgets, and temp file deletion if writing fails.

### 4.3. Temp file ownership

An abstraction like `SpillResult` or `TempArtifact` can own the temp `Path` and expose `openInputStream()`. Callers consume the stream within a scope and then close the artifact to delete the file.

Rules:

- The owner creates the file.
- The owner closes the writer before opening a reader.
- Opened readers must close before the owner deletes the file.
- The owner deletes the file on both success and error paths.
- Never pass a `Path` to other code without specifying who is responsible for deleting it.

On Windows, deleting an open file typically fails. On Unix, unlinking may succeed while file descriptors remain open, yet space is reclaimed only when the last handle closes. Always close streams before cleanup for consistent behavior.

## 5. Bounded Hybrid Memory/Disk Example

The following example illustrates a `SpillResult`: data is kept in a byte array while below the threshold; once the threshold is exceeded, buffered data is flushed to a temp file and remaining bytes stream directly to disk. The API reads the source as a stream, enforces a total byte limit, does not close the caller-owned `InputStream`, and deletes the file when `SpillResult.close()` is called.

~~~java
final class SpillResult implements AutoCloseable {
    private final byte[] memory;
    private final Path tempFile;
    private boolean closed;

    private SpillResult(byte[] memory, Path tempFile) {
        this.memory = memory;
        this.tempFile = tempFile;
    }

    static SpillResult read(
            InputStream source,
            Path tempDirectory,
            long memoryThreshold,
            long maxBytes) throws IOException {

        if (memoryThreshold < 0
                || memoryThreshold > Integer.MAX_VALUE
                || maxBytes < memoryThreshold) {
            throw new IllegalArgumentException("Invalid spill limits");
        }

        ByteArrayOutputStream memory = new ByteArrayOutputStream(
                (int) Math.min(memoryThreshold, 8192));
        Path tempFile = null;
        OutputStream disk = null;
        long total = 0;
        byte[] buffer = new byte[8192];

        try {
            int count;
            while ((count = source.read(buffer)) != -1) {
                if (count == 0) {
                    continue;
                }
                if (count > maxBytes - total) {
                    throw new IOException("Input exceeds per-task limit");
                }

                if (disk == null && total + count > memoryThreshold) {
                    tempFile = Files.createTempFile(
                            tempDirectory, "spill-", ".bin");
                    disk = Files.newOutputStream(tempFile);
                    disk = new BufferedOutputStream(disk);
                    memory.writeTo(disk);
                    memory = null;
                }

                if (disk == null) {
                    memory.write(buffer, 0, count);
                } else {
                    disk.write(buffer, 0, count);
                }
                total += count;
            }

            if (disk != null) {
                OutputStream completed = disk;
                disk = null;
                completed.close();
            }

            return new SpillResult(
                    memory == null ? null : memory.toByteArray(),
                    tempFile);
        } catch (IOException | RuntimeException | Error failure) {
            if (disk != null) {
                try {
                    disk.close();
                } catch (IOException closeFailure) {
                    failure.addSuppressed(closeFailure);
                }
            }
            if (tempFile != null) {
                try {
                    Files.deleteIfExists(tempFile);
                } catch (IOException deleteFailure) {
                    failure.addSuppressed(deleteFailure);
                }
            }
            throw failure;
        }
    }

    InputStream openInputStream() throws IOException {
        if (closed) {
            throw new IllegalStateException("SpillResult is closed");
        }
        return tempFile == null
                ? new ByteArrayInputStream(memory)
                : Files.newInputStream(tempFile);
    }

    @Override
    public void close() throws IOException {
        if (closed) {
            return;
        }
        if (tempFile != null) {
            Files.deleteIfExists(tempFile);
        }
        closed = true;
    }
}
~~~

Usage:

~~~java
try (InputStream source = Files.newInputStream(inputPath);
     SpillResult result = SpillResult.read(
             source, tempDirectory,
             8L * 1024 * 1024,
             512L * 1024 * 1024)) {

    try (InputStream data = result.openInputStream()) {
        consumeStreaming(data);
    }
}
~~~

In this example:

- 8 MiB is the per-task memory threshold.
- 512 MiB is the maximum per-task input limit.
- The source `InputStream` is opened and closed by the caller.
- `SpillResult` owns the temp file and deletes it on close.
- The result reader stream is closed before `SpillResult`.

This is an illustrative pattern for lifecycle and bounds. A production implementation needs global disk reservations, permission policies, metrics, retry/cleanup handling on failed deletions, and guarantees against sharing a mutable `SpillResult` across threads. `ByteArrayOutputStream.toByteArray()` makes a copy, so actual peak heap can exceed the nominal threshold; factor this overhead into your budget.

## 6. Disk Budgets and Handling Exhaustion

### 6.1. Per-task and global budgets

Per-task max bytes prevent a single input from filling the volume. A global disk budget protects total service capacity when many tasks spill simultaneously.

Example:

- 512 MiB max per task.
- 20 GiB total service allocation for spilling.
- Max 16 concurrent spilling tasks.
- A reserve withheld on the volume for logs, crash dumps, and system operations.

Actual figures must reflect real volumes, replica counts, and workloads; these are examples only.

### 6.2. Byte-based reservations

If input size is known upfront, reserve space before spilling. If size is unknown, reserve incrementally before writing each chunk:

1. Compute bytes about to be written.
2. Request a reservation from the global disk budget.
3. Write only if the reservation succeeds.
4. If writing fails, return unused reservation capacity.
5. Once the temp file is deleted successfully, release the remaining reservation.

A `Semaphore` counts slots, not bytes. For variable-sized files, use a weighted byte budget or synchronized reservation manager; never assume one permit equals a fixed disk amount.

### 6.3. FileStore usable space is not a guarantee

You can inspect usable space:

~~~java
FileStore store = Files.getFileStore(tempDirectory);
long usableBytes = store.getUsableSpace();
~~~

This value is useful for preflight checks and metrics, yet can change immediately after being read due to other processes, containers, or quotas. Never substitute this check for reservations and write-time error handling.

### 6.4. ENOSPC, quotas, and inode exhaustion

File writes can fail because:

- The volume runs out of bytes.
- User/project/container quotas are exceeded.
- Inodes are exhausted despite free bytes remaining.
- The filesystem goes read-only or permissions change.
- The storage backend disconnects or returns I/O errors.

On write failure:

- Stop writing the current artifact.
- Close streams and delete incomplete files if possible.
- Return reservations corresponding to freed space.
- Record disk-full/quota errors separately from parse or business errors.
- Reject or backpressure new spill tasks.
- Never fall back to unbounded heap because the disk is full.

## 7. Temp Directories in Containers and tmpfs

The path `/tmp` is not necessarily a physical disk. Inside containers, it can be `tmpfs` or a mount with bounded ephemeral storage. If `tmpfs` is charged to memory budgets, spilling to it still consumes container memory and can raise cgroup memory pressure.

Before picking a temp directory, verify:

- Actual mount type and filesystem.
- Capacity/quota assigned to the container.
- Orchestrator ephemeral storage limits.
- Whether the temp directory is shared across replicas or other workloads.
- Whether temp data is wiped on container restart.
- Whether the volume has sufficient IOPS and throughput for spill workloads.

Never choose `/tmp` based solely on its name. Explicitly configure the temp directory per deployment and monitor that mount's capacity.

## 8. Cleanup, Cancellation, and Crash Recovery

### 8.1. Cleanup on success or failure

Temp files must be deleted after results are consumed. Use try-with-resources for both owner and reader:

~~~java
try (SpillResult result = createSpillResult()) {
    try (InputStream input = result.openInputStream()) {
        consumeStreaming(input);
    }
}
~~~

If `consumeStreaming()` throws an exception, the reader closes first and then `result` deletes the file. If deletion fails, log the path/operation ID at an appropriate level and emit cleanup-failure metrics for remediation.

### 8.2. Cancellation

When a task is cancelled:

- Stop reading the source if APIs support interruption.
- Close active output writers.
- Close consuming readers.
- Delete temp files.
- Release disk reservations after confirming the file is freed.

`Future.cancel(true)` does not guarantee that all file I/O or native calls stop immediately. The file owner retains cleanup responsibility until the worker actually exits. Never release reservations merely because the caller timed out if the file still exists.

### 8.3. Process crashes and orphaned temp files

`finally` and try-with-resources do not execute when a process receives `kill -9`, loses power, or has its container killed abruptly. Orphaned temp files may remain.

Recovery design:

- Use a service- or instance-specific directory.
- Apply prefixes/metadata to identify application-created files.
- Record operation IDs and creation timestamps in safe metadata.
- On startup, scan expired files while confirming they do not belong to active tasks.
- Run a periodic janitor bounded by file count and execution time.
- Never delete files based solely on name patterns if other users can write to the directory.

`deleteOnExit()` does not replace active cleanup in long-running services: files are deleted only on normal JVM shutdown, hooks accumulate, and they never run on abrupt kills.

## 9. Protecting Temporary Data

Temp files can contain sensitive data identical to the raw input. Apply protection policies commensurate with primary storage.

- Use a dedicated directory with restricted permissions.
- Create files using safe unique-name APIs, avoiding predictable names.
- Never feed unvalidated user paths into file creation/deletion calls.
- Never follow symlinks blindly during cleanup.
- Avoid logging secrets or sensitive payloads.
- Use encryption at rest if required by data security policies.
- Delete files promptly when no longer needed; do not treat standard deletion as secure erasure on SSDs or copy-on-write filesystems.

If temp files can hold data from multiple tenants, consider separating directories/quotas and enforcing authorization before reopening files.

## 10. Writing Final Output and Atomic Publishing

If spilling produces a final output file, never write directly to the path consumers read. Write to a temp file on the same filesystem, close and verify it, and only then publish:

~~~java
Path temp = Files.createTempFile(outputDirectory, "result-", ".tmp");
boolean published = false;
try {
    try (OutputStream output = new BufferedOutputStream(
            Files.newOutputStream(temp))) {
        writeFinalResult(output);
    }

    Files.move(temp, finalPath, StandardCopyOption.ATOMIC_MOVE);
    published = true;
} finally {
    if (!published) {
        Files.deleteIfExists(temp);
    }
}
~~~

This example assumes `finalPath` does not yet exist. When the destination already exists, replacement behavior with `ATOMIC_MOVE` is provider-dependent; define overwrite/versioning semantics upfront before deploying. `ATOMIC_MOVE` is supported only when the filesystem/provider satisfies requirements. If unsupported, `Files.move()` can throw `AtomicMoveNotSupportedException`; fallback choices must reflect application consistency requirements rather than silently assuming atomicity.

If survival across power loss is required, closing a stream does not equate to durable persistence on the device. Evaluate `FileChannel.force()` and filesystem/storage-backend semantics per durability requirements.

## 11. Spill-to-Disk and Memory-Mapped Files

Memory-mapped files map file regions into the address space for access via `MappedByteBuffer` or related APIs. They can help with random access or large data structures, yet are not a way to turn disk into free heap.

Mapped pages consume resident memory/page cache, count against virtual address space limits, and carry separate mapping lifecycles. Unmapping and file deletion depend on JDK/API support; never assume closing an arbitrary stream releases the mapping.

Choose:

- Streaming/sequential file I/O for sequential read-write pipelines.
- External sort or partitioned processing when algorithms require multiple passes.
- Memory mapping when random-access workloads clearly benefit and the team understands mapping limits, page cache, unmapping, and file lifecycles.

Never use memory mapping merely to avoid designing a spill budget.

## 12. Performance and I/O Cost

Spill-to-disk can increase latency significantly. To keep it controlled:

- Read/write in adequately sized chunks to avoid tiny syscalls.
- Use buffered streams or `FileChannel` suited to the workload.
- Prefer sequential I/O whenever the algorithm allows.
- Minimize serialization/deserialization passes and buffer copies.
- Consider compression when disk savings outweigh CPU cost.
- Cap concurrent spill tasks based on volume throughput.
- Avoid opening too many files simultaneously; merge in bounded groups if needed.
- Measure p95/p99 I/O latency and disk-reservation wait times.

Fast SSDs still have IOPS, bandwidth, and write-endurance limits. Workloads writing temp files and rereading them across multiple passes can saturate volumes and degrade logs, databases, or co-located services on the same node.

## 13. Observability and Alerting

Monitor both heap and disk to verify spilling protects memory rather than merely shifting failures to the volume.

| Metric | Meaning |
|---|---|
| Spill task count | Number of tasks currently spilling |
| Spill bytes total | Total bytes written to disk |
| Spill rate | Bytes/second written and read |
| Memory threshold hit count | Times tasks crossed the heap threshold |
| In-memory vs spilled task ratio | Ratio of in-memory to spilled tasks |
| Temp files count/bytes | Active temp file count and size |
| Disk budget available | Remaining reservation capacity |
| FileStore usable space | Observed volume capacity |
| Spill write/read latency | I/O duration |
| ENOSPC/quota errors | Out-of-space or quota failures |
| Cleanup failure/orphan count | Undeleted or leftover files |
| Heap/GC metrics | Peak heap reduction and GC impact |

### 13.1. Signs of spilling too late

- Heap climbs sharply or GC pauses lengthen before temp files start writing.
- Many tasks cross the threshold within a short window.
- Buffer copies push peak heap beyond the nominal threshold.
- OOM occurs while materializing data prior to spilling.

Lower the threshold, reduce concurrency, or switch to streaming earlier.

### 13.2. Signs that disk has become the bottleneck

- Temp bytes climb steadily without dropping after tasks finish.
- Disk reservations run out even when new tasks lack abnormally large data.
- Write latency and queue wait times increase.
- `ENOSPC` or quota errors appear.
- Cleanup failures or orphaned file counts rise.

Inspect owner/lifecycles, disk budgets, volume capacity, and janitors. Never raise heap thresholds to dodge disk-full conditions if the heap budget cannot accommodate it.

## 14. Common Mistakes

- **Raising `-Xmx` alone:** fails to address concurrency and container memory limits.
- **Spilling after materializing the entire input:** heap is already consumed before moving to disk.
- **Omitting max input size:** a single task can fill the volume.
- **Missing global disk budgets:** concurrent tasks collectively exceed capacity.
- **Unknowingly using `tmpfs` for `/tmp`:** spilling still consumes container memory.
- **Checking `getUsableSpace()` alone:** other processes can claim space immediately afterward.
- **Forgetting to close output before reading:** buffers remain unflushed and data incomplete.
- **Failing to delete files on exception/cancel:** temp files accumulate.
- **Relying on `deleteOnExit()`:** misses crashes/kills and fails on long-running services.
- **Releasing disk reservations before deleting files:** budget reports free space while files remain on disk.
- **Using predictable temp filenames:** increases path/symlink attack risk.
- **Reloading entire temp files into heap:** defeats the purpose of spilling.
- **Opening all sorted runs simultaneously:** can exceed file descriptor limits.
- **Treating memory mappings as a second heap:** page cache and mappings still consume resources.
- **Treating close as a durability guarantee:** explicit force/sync is needed per durability requirements.

## 15. Spill-to-Disk Design Process

**1. Define the problem.** Check whether streaming or chunking solves it without spilling.

**2. Measure footprint.** Measure real heap usage of records/object graphs, buffers, and concurrent tasks.

**3. Set memory thresholds.** Leave headroom for GC, request contexts, and other workloads.

**4. Set max bytes per task.** Reject or route inputs to another workflow if they exceed limits.

**5. Set a global disk budget.** Use byte-based reservations accounting for replicas and volume quotas.

**6. Pick out-of-core algorithms.** External merge sort, partitioned aggregation, or chunked pipelines.

**7. Define temp ownership.** Owners create, close, reopen, and delete temp files; enforce explicit ownership handoffs.

**8. Handle I/O failures.** Cover `ENOSPC`, quotas, permissions, cancellation, and close failures.

**9. Protect data.** Dedicated directories, restricted permissions, encryption when needed, and safe cleanup.

**10. Load test.** Include concurrent spill tasks, disk full, process crashes, cancellations, and restarts.

**11. Monitor operations.** Correlate heap/GC with disk usage, I/O latency, reservations, and orphaned files.

## 16. Operational Checklist

- [ ] Prioritized streaming/chunking before retaining full datasets in heap.
- [ ] Set byte-based memory thresholds aligned with heap headroom.
- [ ] Factored concurrency into per-task memory budgets.
- [ ] Enforced max bytes per input/task.
- [ ] Implemented a global disk budget and byte-based reservations.
- [ ] Verified temp directories are not unexpectedly backed by `tmpfs`.
- [ ] Checked volume quotas, inodes, and ephemeral storage limits.
- [ ] Created temp files using safe APIs inside dedicated directories.
- [ ] Owners close streams before opening readers or deleting files.
- [ ] Files are deleted on success, failure, and cancellation.
- [ ] Disk reservations are released only after space is freed.
- [ ] Handled `ENOSPC`, quotas, and cleanup failures.
- [ ] Implemented recovery for orphaned temp files after process crashes.
- [ ] Protected temp data according to access-control and encryption policies.
- [ ] Never reloaded entire files into heap after spilling.
- [ ] Bounded concurrently open files/runs.
- [ ] Monitored spill bytes, temp file counts, I/O latency, heap/GC, and disk budgets.
- [ ] Tested disk full, cancellations, crashes, and restarts.

Spill-to-disk keeps heap usage bounded by moving intermediate data to temporary files once a memory threshold is crossed. A safe design caps bytes both per task and service-wide, processes data via streaming, assigns clear temp file ownership, cleans up across every lifecycle path, and tracks real volume capacity. Disk is a finite runtime budget; without reservations, backpressure, and cleanup, spilling merely trades OOM risk for disk full.
