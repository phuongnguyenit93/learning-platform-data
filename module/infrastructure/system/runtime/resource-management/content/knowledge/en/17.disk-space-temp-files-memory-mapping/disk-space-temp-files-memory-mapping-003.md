# Cleaning Up Files on Failure, Task Cancellation, and Application Restart

Applications often create temporary files for uploads, decompression, data transformation, report generation, staging content before publishing, or processing large files without holding all data in the heap. These files consume disk space, inodes, file descriptors, and sometimes page cache or mapped memory. If cleanup runs only on the success path, an exception, timeout, client disconnect, cancellation, or process crash can leave behind thousands of orphaned files.

Deleting temporary files also carries risks if performed too early. A callback or worker may still be reading or writing a file after the owner has triggered cancellation. On some operating systems, an open or memory-mapped file cannot be deleted; on others, the filename disappears while space is not reclaimed until the final handle closes.

Therefore, cleanup must be tied to work ownership and lifecycle. The task creating a file must know who is responsible for deleting it; handles must be closed before deletion; cancellation is merely a request until the worker actually stops; and startup cleanup must distinguish stale artifacts from ongoing work.

This lesson belongs to the **RUNTIME_RESOURCE_MANAGEMENT** module: managing CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; controlling allocation/reclamation lifecycles, setting timeouts, bounding load, monitoring JVM/containers, and resolving bottlenecks or leaks. The focus here is safely cleaning up temporary files on errors, task cancellation, and application restarts.

## 1. Why Are Temporary Files Left Behind?

Situations that commonly leave files behind:

- Code creates a file and throws an exception before reaching the delete statement.
- A task is cancelled, yet the worker keeps writing because it ignores interrupts.
- A process is killed, a container is replaced, or a host loses power before `finally` runs.
- Shutdown hooks fail to run or lack enough time to complete.
- A late callback runs after the owner has already deleted the file or closed the stream.
- Retries create new files without deleting artifacts from prior attempts.
- An upload/download aborts mid-transfer and partial files lack distinguishing status.
- A memory-mapped file retains active mappings/handles, preventing the OS from reclaiming space.
- Multiple replicas share a temp directory and one instance accidentally deletes another instance's files.

`finally` and try-with-resources handle exceptions within a running process's lifecycle. They cannot guarantee cleanup when the JVM is forcibly killed, the host crashes, or storage disconnects. You need additional post-restart recovery mechanisms.

## 2. Defining File Ownership

Before creating a file, establish its owner and when ownership ends.

| File Type | Owner | When Eligible for Deletion |
|---|---|---|
| Temp file for a synchronous method | Method creating the file | After processing succeeds or fails |
| Temp file for a background task | Task or job manager | After the task truly terminates and no borrowers remain |
| Partial upload file | Upload session | When upload completes, is cancelled, or TTL expires |
| Staging file before publish | Publisher/job | After publish succeeds or fails |
| Regenerable cache file | Cache manager | Per eviction/TTL and once no readers remain |
| File shared across multiple requests | Owning component | When no leases/readers remain and the component closes |
| Memory-mapped file | Mapping owner | After the mapping is released via supported API and no readers remain |

Rule: the component that creates a file or receives ownership must have a clear cleanup path. A callback merely borrowing a file must not delete a shared file; conversely, the owner must not delete a file while a borrower is still reading or writing.

Create an isolated directory for each job or upload session. Use a UUID/random identifier for directory names instead of user-provided strings. This bounds cleanup scope and prevents collisions between tasks.

## 3. Creating Temp Files in an Application-Managed Directory

Java provides `Files.createTempFile` and `Files.createTempDirectory`. Specify a root directory managed by the application rather than letting every component pick arbitrary paths.

~~~java
Path tempRoot = Path.of("/var/lib/my-service/tmp");
Files.createDirectories(tempRoot);

Path tempFile = Files.createTempFile(
        tempRoot,
        "report-",
        ".part"
);
~~~

In production, paths must come from deployment configuration suitable for the OS/container; the path above is illustrative. Ensure the directory has least-privilege permissions, an appropriate quota, and is not shared with user data or critical system directories.

### 3.1. Never concatenate user-supplied filenames directly

Never use an uploaded filename or request parameter to construct a deletion path. Names can include `../`, separators, special characters, or point to symbolic links.

Instead:

- Generate random filenames using NIO APIs.
- Store the user's original filename as separate metadata if business logic requires it.
- Normalize paths and verify they stay within the temp root before acting.
- Delete only files belonging to an application-owned namespace.
- Avoid following symbolic links when scanning and cleaning directories.

Example verifying a path stays inside the root:

~~~java
Path root = tempRoot.toAbsolutePath().normalize();
Path candidate = root.resolve(fileName).normalize();

if (!candidate.startsWith(root)) {
    throw new SecurityException("Path is outside temp root");
}
~~~

This prefix check is a defense-in-depth layer, not a substitute for controlling directory write permissions and symbolic links. Prevent other users from writing into the temp root; where possible, create a dedicated directory readable/writable only by the service account.

## 4. Cleanup on Method Success or Failure

For files scoped to a single method, create and delete them in `finally`. Use try-with-resources to close streams before deletion.

~~~java
Path temp = Files.createTempFile(tempRoot, "convert-", ".tmp");
try {
    try (InputStream input = Files.newInputStream(source);
         OutputStream output = Files.newOutputStream(temp)) {
        convert(input, output);
    }

    consumeConvertedFile(temp);
} finally {
    Files.deleteIfExists(temp);
}
~~~

`deleteIfExists` makes cleanup idempotent if the file was already removed. If conversion or consumption throws an exception, the `finally` block still executes as long as the JVM continues unwinding the stack.

If `deleteIfExists` also throws an exception, a cleanup error can mask the primary error when using a manual `finally`. With multiple resources, try-with-resources preserves the primary exception and attaches close errors as suppressed exceptions. When file cleanup can fail, log the full path/job ID, retain state for retry, and emit metrics; never swallow exceptions.

### 4.1. A logging cleanup helper

~~~java
static void deleteTempFile(Path path) {
    try {
        Files.deleteIfExists(path);
    } catch (IOException cleanupFailure) {
        logger.warn("Unable to delete temp file {}", path, cleanupFailure);
        cleanupFailureCounter.increment();
    }
}
~~~

This helper is illustrative. In production, inject the logger and counter; do not log sensitive data inside paths or filenames. If deletion fails, trigger a retry mechanism or startup scavenger rather than logging and forgetting.

## 5. Close Handles Before Deleting

A file may still be held open by an `InputStream`, `OutputStream`, `FileChannel`, `RandomAccessFile`, or a third-party library. Closing handles before calling delete produces more consistent behavior across operating systems.

~~~java
try (FileChannel channel = FileChannel.open(
        tempFile,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING)) {
    writeContent(channel);
    channel.force(true);
}

Files.deleteIfExists(tempFile);
~~~

`force(true)` requests that content and associated metadata be flushed to storage per the provider's contract; it does not turn every filesystem or storage device into a system completely immune to power loss. Invoke it only when durability is required, as forcing can increase latency.

On Unix-like systems, you can unlink an open file; processes can continue reading/writing through existing handles until the last handle closes, and space is reclaimed only afterward. On Windows, deleting an open file is often blocked depending on sharing modes and APIs. Do not rely on this difference; close handles before deleting for portability.

## 6. Cleaning Up Files When Async Tasks Are Cancelled

Cancellation does not mean the worker has stopped. `Future.cancel(true)` requests interrupting a running task if the implementation supports it, but the task may ignore interrupts or be blocked inside an API that does not react immediately. `CompletableFuture.cancel(true)` is likewise not a reliable mechanism to interrupt the thread running the underlying computation.

Never delete files immediately upon receiving a cancel signal if the worker might still write to them. Safe sequence:

1. Mark the job as `CANCEL_REQUESTED`.
2. Stop accepting additional data or subtasks.
3. Send cancellation/interrupt signals to the worker and supporting I/O APIs.
4. Wait for the worker to finish within a deadline.
5. Have the worker close streams/channels and delete files in `finally`.
6. Owner confirms termination before cleaning up any remaining artifacts if needed.
7. If the deadline expires, record the job as pending cleanup and rely on later recovery.

### 6.1. Worker cleans up files it owns

The pattern below creates the file inside the task so that if the task is cancelled before starting, no file is created:

~~~java
Callable<Result> work = () -> {
    Path temp = Files.createTempFile(tempRoot, "job-", ".part");
    try {
        try (OutputStream output = Files.newOutputStream(temp)) {
            produceData(output);
        }
        return process(temp);
    } finally {
        Files.deleteIfExists(temp);
    }
};

Future<Result> future = executor.submit(work);
~~~

In this pattern, the task owns the file from creation until completion. If `process` must retain the file after returning, explicitly transfer ownership to another component rather than deleting it in `finally`.

If `process` returns a lazy result or a stream reading directly from the file, the file must remain alive until the consumer finishes. Returning a `Path` or stream for a file already deleted in `finally` is a lifetime bug.

### 6.2. Wait for termination instead of just Future status

If the owner must clean up files after the task stops, use a completion signal reflecting that the worker has actually exited. A `Future`'s cancelled status can be published before executing code finishes.

A simple pattern has the worker count down a latch in `finally`:

~~~java
CountDownLatch workerTerminated = new CountDownLatch(1);

Future<?> future = executor.submit(() -> {
    try {
        writeTempArtifact();
    } finally {
        workerTerminated.countDown();
    }
});

// When cancellation is needed:
future.cancel(true);
boolean stopped = workerTerminated.await(5, TimeUnit.SECONDS);
if (!stopped) {
    reportCleanupPending();
}
~~~

This snippet works only when the task is guaranteed to have started before the owner awaits the latch. If the task is cancelled before the worker begins, `finally` never runs and the latch will not count down. Production code needs to manage `NOT_STARTED`, `RUNNING`, and `TERMINATED` states and transfer file ownership explicitly across submission, rejection, and cancel-before-start cases. Do not treat a lone latch as a complete abstraction for all races.

A simpler approach is letting the worker create and delete its own files; the owner tracks completion and cleans up leftover artifacts only after worker termination is confirmed.

## 7. Staging Files and Atomic Publishing

When generating reports or files for another consumer to read, never write directly to the final filename. Consumers might open the file while contents are incomplete.

Workflow:

1. Create a staging file in the same directory/filesystem as the target file.
2. Write the complete contents.
3. Close streams/channels; force data if durability is required.
4. Verify checksum/format/size.
5. Move the staging file to the target name using `ATOMIC_MOVE` if the filesystem supports it.
6. If prior steps fail, delete the staging file.

~~~java
Path staging = Files.createTempFile(targetDir, "export-", ".part");
Path target = targetDir.resolve("export-" + jobId + ".dat");

try {
    try (OutputStream output = Files.newOutputStream(staging)) {
        writeExport(output);
    }

    verifyExport(staging);
    Files.move(staging, target, StandardCopyOption.ATOMIC_MOVE);
} catch (IOException | RuntimeException failure) {
    try {
        Files.deleteIfExists(staging);
    } catch (IOException cleanupFailure) {
        failure.addSuppressed(cleanupFailure);
    }
    throw failure;
}
~~~

`ATOMIC_MOVE` is guaranteed only when supported by the filesystem/provider; moves across two filesystems are typically non-atomic. Create the staging file directly in the target directory to maximize the chance of sharing the same filesystem. If `AtomicMoveNotSupportedException` occurs, make an explicit choice: fail to preserve atomicity, or use another publishing protocol where consumers know to ignore incomplete files. Never silently copy byte-by-byte to the final name and treat it as atomic.

If the target file may already exist, define a dedicated overwrite/versioning policy. With `ATOMIC_MOVE`, behavior when the target exists can be provider-dependent; do not assume all filesystems replace targets identically.

## 8. Temp Files After Process Crashes or Container Restarts

`finally` does not execute when a process is forcibly killed, a host loses power, or a container terminates before cleanup completes. Therefore, temp directories need a startup or periodic scavenging strategy.

A baseline strategy:

- Each job gets its own directory with a random ID.
- Metadata records artifact type, creation/update timestamps, and job state.
- Running jobs hold a lease/lock or refresh a heartbeat.
- Cleaners delete artifacts only when past TTL and lacking an active lease.
- Cleanup is confined within the service-owned temp root.
- Files currently being processed or published are never deleted mid-flight.

### 8.1. Do not rely solely on PID

Recording the creating process's PID is insufficient to determine whether a file is still active. PIDs can be reused after restarts; container namespaces have different PIDs from the host; and a file may be shared across multiple processes.

Combine:

- Unique job UUID.
- Instance ID/boot ID.
- Creation time and heartbeat.
- File lock or coordinator-managed lease.
- Job status stored in a database/queue if jobs require durability.

On a single instance, a sufficiently long TTL may suffice for non-critical temp files. With multiple replicas or shared volumes, you need coordinated leases/locks across processes; never delete a directory merely because it is older than a short duration.

### 8.2. File locks and their limitations

Java NIO offers `FileChannel.tryLock()` to coordinate processes on filesystems supporting file locking. File locks are usually advisory: every participating process must obey the protocol. Behavior on network filesystems and container volumes depends on the provider and mount options.

If using lock markers:

- Create a lock file with a stable name per job ID.
- Running processes hold the lock for the job's entire lifetime.
- Cleaners consider deleting a job only after acquiring an exclusive lock.
- Verify that the deployment filesystem has suitable locking semantics.
- Never arbitrarily delete/recreate lock files while another process may hold the old inode open.

For multi-zone or multi-host shared storage, a database lease or distributed coordination service is usually better suited than local file locks.

### 8.3. Graceful shutdown and shutdown hooks

Shutdown hooks can assist cleanup during normal JVM termination, but they are strictly best-effort. Hooks are not guaranteed to run on forcible kills, host crashes, or runtime stops that bypass shutdown sequences. Multiple hooks can also run concurrently with no guaranteed ordering.

A shutdown sequence should be coordinated at the application level:

1. Stop accepting new requests/jobs.
2. Transition the job manager to a closing state so no new artifacts are created.
3. Signal cancellation to running tasks and stop producers.
4. Wait for workers to finish within a shared deadline.
5. Let each worker close handles and clean up files it owns.
6. Close executors, clients, and shared resources after borrowers finish.
7. Record pending artifacts for the startup scavenger to handle on the next run.

Do not let a shutdown hook delete the temp root while workers may still be writing. Hooks should not wait indefinitely; when the deadline expires, log active jobs/files and leave recovery to post-restart cleanup. If the application uses a hook, have it invoke a single lifecycle coordinator rather than multiple independent hooks cleaning the same directory.

### 8.4. Per-instance directories on shared volumes

If multiple replicas share a volume, namespace paths by application/instance/job, e.g., `tmp/<service>/<instance-id>/<job-id>`. Each instance can clean its own namespace once it confirms the old process is no longer active. Cluster-wide cleaners need a coordinator/lease to determine ownership; never let all replicas scan and delete the entire root simultaneously.

Instance IDs must distinguish restarts rather than relying solely on hostname or PID. When an instance restarts, the old namespace can be marked stale after verifying lease/heartbeat expiration.

## 9. Startup Scavenger: Bounded Cleanup of Old Artifacts

A startup cleaner should scan only application-owned directories and delete only recognizable artifacts. Never run recursive deletion against an arbitrary configured directory.

Principles:

1. Verify the temp root is a dedicated directory.
2. Inspect only names/directories matching the application's format.
3. Skip symbolic links or treat links as individual entries; never follow links outside the root.
4. Check artifact age and active leases/locks.
5. Delete contents in files-first, directories-after order.
6. Bound file counts or execution duration per pass so startup does not hang.
7. Emit metrics for files/bytes deleted, skipped, and failed.
8. Retry failed cleanups on a schedule rather than spinning in a tight loop.

On shared volumes, scan only the namespace owned by the instance or use a coordinator to claim stale jobs. Never run a root-wide startup scavenger concurrently across all replicas.

Example deleting a job directory confirmed to be stale:

~~~java
static void deleteTree(Path jobDir) throws IOException {
    Files.walkFileTree(jobDir, new SimpleFileVisitor<>() {
        @Override
        public FileVisitResult visitFile(
                Path file, BasicFileAttributes attrs) throws IOException {
            Files.deleteIfExists(file);
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult postVisitDirectory(
                Path dir, IOException failure) throws IOException {
            if (failure != null) {
                throw failure;
            }
            Files.deleteIfExists(dir);
            return FileVisitResult.CONTINUE;
        }
    });
}
~~~

By default, `walkFileTree` does not follow symbolic links unless `FOLLOW_LINKS` is enabled; this is the safer choice for cleanup. Before calling, still verify `jobDir` resides under the temp root, is an application-created job directory, and has been marked stale via the proper protocol. Never call this function on the root or a user-supplied path.

### 9.1. Choosing TTLs and quotas

TTLs must exceed the maximum valid processing duration plus headroom for restarts/recovery. If jobs can run for hours, a short TTL will mistakenly delete active artifacts. If the TTL is too long, orphaned files occupy disk space longer.

Also track:

- Total artifact count.
- Total bytes by job/type.
- Age of the oldest file.
- Free space and filesystem/container quotas.
- Cleanup successes/failures.
- Active jobs and active leases/locks.

Apply quotas or size limits per job/tenant so a failed upload or export cannot fill the entire temp volume.

## 10. `deleteOnExit()` Is Not a Primary Cleanup Strategy

`File.deleteOnExit()` registers a file for the JVM to attempt deleting upon normal JVM exit. It has numerous limits:

- Does not run when the process is forcibly killed or the host crashes.
- Does not clean up immediately when a task finishes.
- Unsuitable for continuously created files in long-running processes because the registration list grows unboundedly.
- Does not handle open or memory-mapped files well.
- Does not replace a startup scavenger.

Use it only for a very small number of files with simple lifecycles in short-lived programs. For long-running servers, prefer explicit cleanup and stale-artifact scavenging.

## 11. Memory-Mapped Files and Deletion Timing

`FileChannel.map()` creates a mapping between a file and the process's address space. Data is accessed via `MappedByteBuffer`; pages may be faulted into RAM on demand. Memory-mapped files do not live on the Java heap like a `byte[]`, yet still consume virtual address space, page cache, and OS resources.

Closing `FileChannel` does not mean the mapping has been unmapped. `MappedByteBuffer` has no universal public `close()` API on older JDKs; mappings may persist until the JVM reclaims the object according to runtime mechanisms.

Consequences:

- On Windows, live file mappings can prevent deleting or replacing the file.
- On Unix-like systems, the filename can be unlinked, yet disk space is not reclaimed until the last mapping/handle is released.
- GC is not a deterministic deadline for unmapping.
- Using internal APIs/Unsafe to force unmapping can be implementation-dependent and lacks a portable contract.

When deleting a mapped file:

1. Stop issuing new mappings.
2. Wait for all readers/writers to finish.
3. Release mappings using an API supporting explicit lifetimes on the target JDK, if available.
4. Close associated channels and handles.
5. Delete the file; if the OS still refuses, record pending cleanup and retry later.

If using memory-mapped files in workloads requiring deterministic cleanup, choose an API and JDK with explicit lifetime management from the outset. Never assume `channel.close()` unmaps all mappings.

## 12. Disk Full and Cleanup Failures

Temp files can fill a volume even while heap and CPU remain healthy. When disk is full:

- `write()` can throw `IOException`.
- Creating new files can fail.
- Atomic moves can fail due to filesystem or metadata capacity.
- Logs, checkpoints, or local databases may also become unable to write.
- Cleanup can continue failing if the filesystem turns read-only or storage becomes unavailable.

Do not inspect only host total capacity. Containers may have separate ephemeral storage quotas or volume quotas. `FileStore.getUsableSpace()` is helpful for observation, yet does not always reflect the exact quota enforced on the workload.

Example reading capacity:

~~~java
FileStore store = Files.getFileStore(tempRoot);
long usable = store.getUsableSpace();
long total = store.getTotalSpace();
long unallocated = store.getUnallocatedSpace();
~~~

Set alert thresholds on free bytes, usage percentage, inodes if supported by the platform, and capacity growth rate. Reserve headroom for logs, staging files, and cleanup retries. When nearing exhaustion, reject new uploads/exports or reduce concurrency before the volume fills completely.

## 13. Cleanup Retries and Quarantine

Not every file can be deleted immediately. A file may be open, hold an unreleased mapping, encounter a transient filesystem error, or suffer permission changes.

A practical mechanism:

- When cleanup fails, transition the job to `CLEANUP_PENDING`.
- Persist relative path, job ID, error type, and last attempt timestamp.
- Retry with exponential backoff and jitter.
- Cap retry attempts or duration.
- After repeated failures, move metadata to a quarantine state for operator investigation.
- Never pass user-controlled absolute paths into deletion commands.

Quarantine should reside in a dedicated temp root with a quota; otherwise, quarantine itself can become an unbounded file dump.

## 14. Observability for Temp File Lifecycles

Recommended metrics:

| Category | Metrics |
|---|---|
| Allocation | Files created, bytes created, create failures |
| Lifecycle | Active temp jobs, files open, age of oldest active artifact |
| Cleanup | Delete success/failure, bytes deleted, retry count |
| Disk | Used/usable bytes, filesystem quota, inode usage if available |
| Async | Cancel requested, worker terminated, cleanup pending |
| Mapping | Active mappings/bytes if instrumented by the application |
| Restart recovery | Stale files discovered, reclaimed bytes, cleanup duration |

Logs should include job ID, instance ID, artifact type, and cleanup reason. Never log file contents or sensitive data. Keep metric label cardinality low; never use full paths or per-file UUIDs as metric labels.

## 15. Procedure for Handling Leftover Temp Files

1. Identify the temp root, filesystem/volume, and directory owner.
2. Measure file count, total bytes, file ages, and growth rate.
3. Categorize files by prefix/type/job ID.
4. Verify active jobs, leases/locks, owning processes, and heartbeats.
5. Inspect open handles, sockets/file channels, and mappings.
6. Verify whether task cancellation actually terminated workers or merely marked futures cancelled.
7. Close handles and release leases before deleting.
8. Use idempotent cleanup; record errors rather than ignoring them.
9. For stale post-restart artifacts, verify inactivity before cleaning by TTL/quota.
10. Add retry/quarantine for transient cleanup failures.
11. Add dashboards and alerts for capacity/file age.
12. Re-test exceptions, cancellations, timeouts, executor rejections, process restarts, and disk pressure.

Never wipe the entire temp root before establishing ownership. Files belonging to other jobs, replicas, or processes may be actively in use.

## 16. Common Mistakes

1. **Cleaning up only on the success path:** exceptions leak files.
2. **Using `deleteOnExit()` on long-running servers:** misses crashes and grows the registration list.
3. **Deleting files immediately on cancel:** workers may still be writing.
4. **Trusting `Future` cancelled to mean worker stopped:** cancellation is not termination.
5. **Deleting before closing streams/channels:** behavior varies by OS and provider.
6. **Returning a lazy `Path`/stream after deleting the file:** consumers read nonexistent artifacts.
7. **Writing directly to final filenames:** consumers can observe partial data.
8. **Assuming atomic move is always supported:** filesystems/providers may reject it.
9. **Relying on PID to identify stale files:** PIDs can be reused.
10. **Startup cleanup without active leases:** can delete files belonging to running instances.
11. **Recursively deleting arbitrary paths:** risks deleting data outside the temp root.
12. **Ignoring memory mappings:** files still consume space after channels close.
13. **Ignoring container quotas:** host has free space, yet container volume is full.
14. **Swallowing delete errors:** junk files accumulate silently.
15. **Unbounded retries:** generate extra I/O and log load while storage is failing.

## 17. Cleanup Design Checklist

- Dedicated temp root, least-privilege permissions, and explicit quotas.
- Unique ID and dedicated directory per job/upload.
- Defined file owner and ownership transfer points.
- Files deleted only after writers/readers/borrowers finish.
- Streams/channels/handles closed before deletion.
- Cleanup executes in `finally` or try-with-resources for normal errors.
- Cancellation is distinguished from worker termination.
- Tasks cancelled before starting either create no artifacts or have a dedicated cleanup path.
- Staging files published via atomic move where supported by the filesystem.
- Startup scavenger uses TTL plus active leases/locks, not PID alone.
- Cleaners never follow symlinks and delete only inside application-owned namespaces.
- Memory mappings have managed lifetimes and do not assume channel close unmaps them.
- Disk bytes, quotas, inodes, cleanup failures, and stale artifacts are monitored.
- Retries use backoff, bounds, and quarantine.
- Tested against exceptions, cancellations, restarts, disk full, and mapped/open files.

Reliable temp file cleanup combines clear ownership, explicit cleanup, and post-crash recovery. When tasks release their own files after truly stopping, owners delete only after no borrowers remain, staging files publish safely, and startup scavengers identify stale artifacts using TTLs alongside leases/locks, applications prevent junk accumulation without accidentally deleting active data.
