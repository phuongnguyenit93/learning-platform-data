# Limitations of deleteOnExit for Long-Running Services

## 1. What Problem Does `deleteOnExit()` Solve?

Java provides `File.deleteOnExit()` to register a file or directory to be attempted for deletion when the Java Virtual Machine (JVM) exits normally. This API is convenient for short-lived programs such as a CLI command that creates a temporary file and wants it cleaned up when the process exits.

```java
File temp = File.createTempFile("report-", ".tmp");
temp.deleteOnExit();
```

Calling `deleteOnExit()` does not delete the file immediately. It only registers a deletion request for the JVM shutdown phase. The file remains on disk and consumes storage space for the entire remaining lifetime of the process unless deleted by another operation.

This matters especially for web servers, workers, schedulers, and batch daemons that run for days or months. If every request creates a unique temporary file and calls `deleteOnExit()`, files can accumulate throughout the process's lifetime. Disk usage, inodes, and memory used to track the registration list can all grow with the number of files created.

`deleteOnExit()` is an end-of-JVM-lifecycle cleanup mechanism. It is not a mechanism for managing temporary files scoped to requests, jobs, or transactions.

## 2. How It Works and Key Limitations

### 2.1. Deletion is attempted only on normal JVM exit

Registered deletions execute during normal JVM shutdown. For instance, they run when the application calls `System.exit()` or when the JVM terminates under normal shutdown conditions.

You cannot rely on this hook when a process terminates abruptly, such as:

- Process killed with `SIGKILL` on Unix/Linux.
- Container terminated by the kernel OOM killer.
- Host machine or container powered off unexpectedly.
- JVM crash or forcible process termination.
- Application calling `Runtime.halt()`.

In those cases, cleanup hooks may never run. Remaining temporary files on the filesystem must be handled by an independent recovery/cleanup mechanism.

Other shutdown hooks may also run concurrently; never assume your application's hook will close channels or unmap files before a pathname deletion hook executes. If deletion depends on resource closing order, close and clean up explicitly before JVM shutdown begins.

### 2.2. Does not delete immediately after use

If a request creates a temporary file at 09:00 and finishes at 09:01, `deleteOnExit()` leaves the file on disk until JVM shutdown. For long-running services, that interval can span weeks.

This increases:

- Disk space occupied by files that are no longer needed.
- Inodes consumed when many small files exist.
- Risk of exceeding filesystem or container ephemeral storage quotas.
- JVM shutdown duration if huge numbers of registrations exist.

### 2.3. Registrations cannot be cancelled

Once `deleteOnExit()` is called, Java provides no corresponding API to cancel that deletion request. If the file is deleted early via `Files.deleteIfExists()` and a new file is subsequently created at the exact same pathname before JVM exit, the registered request remains active and may delete that pathname on shutdown.

Therefore, never reuse a pathname for another file after registering `deleteOnExit()`. This is another reason to use this API only for single-use files in short-lived programs.

### 2.4. Each registered pathname increases retained state

The JVM must retain information about registered pathnames to process them at shutdown. In common implementations, this list stays in memory until the JVM exits; the more unique pathnames registered, the larger the retained registration state grows.

For example, suppose a service handles 20,000 requests per hour, each creating a uniquely named temp file and calling `deleteOnExit()`. After 24 hours, the service may have registered hundreds of thousands of pathnames, even though each request needed the file for only a few seconds.

This retention grows with total files ever created rather than files currently in use. Manually deleting the file does not remove its registration entry from the JVM.

### 2.5. Not a recursive deletion service

`deleteOnExit()` registers the pathname of a file or directory. A directory still containing child files usually cannot be deleted by a single directory-delete call. Although the API attempts deletions in reverse registration order, never rely on it as a general recursive cleanup solution.

To delete a directory tree, child files and subdirectories must be deleted first before deleting the parent directory. Traversing, handling errors, and ensuring no files remain in use are the application's responsibility.

## 3. Why Is `deleteOnExit()` Dangerous in Long-Running Services?

### 3.1. Temp files accumulate until restart

Suppose an endpoint creates a temporary file to transform data:

```java
void handleRequest(byte[] payload) throws IOException {
    File temp = File.createTempFile("upload-", ".bin");
    temp.deleteOnExit();

    Files.write(temp.toPath(), payload);
    process(temp.toPath());
}
```

The file is registered for deletion at JVM exit, so the request finishes while the file remains on disk. If the endpoint handles thousands of requests per hour, the temp directory can grow continuously until the service restarts or the filesystem runs out of space.

The problem persists even when `process()` no longer holds the file. A file becoming unused by the application does not cause `deleteOnExit()` to run early.

### 3.2. Registrations retain JVM memory

Beyond disk space, the JVM must retain metadata/registered pathnames. Long pathnames or large counts of pathnames add retained state.

This form of growth can appear even when heap dumps show no large business objects. If temp file creation scales with requests, heap usage tied to deletion registrations can also climb over time.

### 3.3. Shutdown does not always happen

Long-running services typically restart only for deployments, failures, or maintenance. A healthy process can run for months without shutting down, leaving registered files on disk consuming capacity the entire time.

If a container is OOMKilled or a node goes down, the deletion hook does not run. Relying solely on `deleteOnExit()` neither cleans up during normal operation nor guarantees cleanup on abnormal process termination.

### 3.4. Failed deletions have no application-level retry

At shutdown, a file may still be open, a directory may be non-empty, permissions may have changed, or the filesystem may error. On some OSes—especially while handles/mappings remain open—deletion can fail. `deleteOnExit()` provides no per-file retry mechanism with metrics and application-controlled recovery policies.

## 4. Comparing `deleteOnExit()` vs. Explicit Lifecycle Cleanup

| Criterion | `File.deleteOnExit()` | `Files.deleteIfExists()` in Lifecycle |
|---|---|---|
| Deletion timing | At normal JVM shutdown | Immediately when invoked by code |
| Suitable for short requests/jobs in long-running services | No | Yes |
| Local error handling | No per-registration return status | Can catch and handle `IOException` |
| Application-controlled retry policy | Not directly | Yes |
| Cancelling deletion request | No cancellation API | No registration; simply skip calling delete |
| Depends on JVM shutdown hook | Yes | No |
| Cleanup on abrupt process kill | Not guaranteed | Also won't run if process dies before cleanup; requires recovery janitor |
| Suitable for continuously created/deleted temp files | No | Yes |

For temp files with clear lifecycles, delete immediately after finishing the work. For files that must survive process restarts, use persistent storage with a dedicated retention policy instead of temp files plus `deleteOnExit()`.

## 5. Using try-with-resources to Close Streams and Delete Files Explicitly

Try-with-resources automatically closes streams/channels implementing `AutoCloseable`, but it does not delete files. To delete a temp file, call `Files.deleteIfExists()` after streams close.

```java
void processPayload(byte[] payload) throws IOException {
    Path temp = Files.createTempFile("payload-", ".tmp");

    try {
        try (OutputStream out = Files.newOutputStream(temp)) {
            out.write(payload);
        }

        processFile(temp);
    } finally {
        Files.deleteIfExists(temp);
    }
}
```

Here, the output stream closes before `processFile()` runs. The `finally` block deletes the pathname whether the operation completes normally or throws an exception.

Note: if the `try` body throws an exception and `deleteIfExists()` inside `finally` also throws `IOException`, the cleanup exception can mask the original exception. For critical cleanup, wrap the temp file in an `AutoCloseable` resource and use try-with-resources so Java preserves cleanup exceptions as suppressed exceptions.

## 6. Wrapping Temporary Files in an AutoCloseable Lease

A wrapper can own the pathname and take responsibility for deleting the file on close:

```java
final class TemporaryFile implements AutoCloseable {
    private final Path path;

    private TemporaryFile(Path path) {
        this.path = path;
    }

    static TemporaryFile create() throws IOException {
        return new TemporaryFile(Files.createTempFile("job-", ".tmp"));
    }

    Path path() {
        return path;
    }

    @Override
    public void close() throws IOException {
        Files.deleteIfExists(path);
    }
}
```

Usage:

```java
void runJob(byte[] input) throws IOException {
    try (TemporaryFile temp = TemporaryFile.create()) {
        try (OutputStream out = Files.newOutputStream(temp.path())) {
            out.write(input);
        }

        transform(temp.path());
    }
}
```

Upon exiting the block, the output stream closes first, then `TemporaryFile.close()` deletes the file. If `transform()` throws and file deletion also fails, try-with-resources preserves the cleanup exception as suppressed rather than silently losing the root error.

This wrapper expresses ownership: the component creating `TemporaryFile` owns the pathname and must close the lease. Never pass `Path` to another component and leave both sides guessing who deletes it. If ownership transfer is required, define the transfer point and which party calls `close()`.

## 7. Managing Per-Job Temporary Directories

A single job may create many intermediate files. Instead of calling `deleteOnExit()` on every file, create a dedicated directory for the job and delete the entire directory when the job finishes.

```java
Path workDir = Files.createTempDirectory("batch-job-");
try {
    Path inputCopy = workDir.resolve("input.tmp");
    Path intermediate = workDir.resolve("stage-1.tmp");
    Path output = workDir.resolve("output.tmp");

    createInputCopy(inputCopy);
    transform(inputCopy, intermediate);
    buildOutput(intermediate, output);
    publish(output);
} finally {
    deleteTree(workDir);
}
```

`deleteTree()` must delete contents before deleting parent directories. You can use `Files.walkFileTree()`:

```java
static void deleteTree(Path root) throws IOException {
    if (!Files.exists(root, LinkOption.NOFOLLOW_LINKS)) {
        return;
    }

    Files.walkFileTree(root, new SimpleFileVisitor<>() {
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
```

`Files.walkFileTree()` does not follow symbolic links by default unless `FOLLOW_LINKS` is specified; thus the callback deletes the link rather than entering the link's target tree. This is valuable behavior when cleaning job directories. In production, verify `root` lies inside an application-managed temp root, never accept arbitrary paths from requests, and prevent other users from substituting paths with symlinks during cleanup.

If multiple workers share a job directory, delete only after all workers have stopped and closed their files. Cleaning up while subtasks are still writing can cause errors or recreate files after partial directory cleanup.

## 8. Close Files Before Deleting

Always close streams/channels before deleting pathnames for consistent behavior across operating systems.

On Windows, an open file may be undeletable depending on sharing modes and open handles. On Unix/Linux, a pathname can be unlinked while open; however, file contents can continue consuming space until the last descriptor closes. Thus, a vanishing pathname does not mean disk blocks are reclaimed immediately.

This also matters for memory-mapped files. `deleteOnExit()` only schedules pathname deletion at shutdown; it does not close `FileChannel`s and does not actively unmap `MappedByteBuffer`s. Live mappings can hold resources or cause deletion failures depending on the OS. Manage channels/mappings via APIs suited to your JDK, and never treat `deleteOnExit()` as a way to release off-heap memory.

## 9. Cleanup When Tasks Are Cancelled or Fail Submission

Temp files are often created in asynchronous pipelines. Define who owns the file at each stage:

| Stage | Owner | Responsibility |
|---|---|---|
| Before task submission | Caller | If submission fails, caller deletes created files |
| Task accepted and started | Task | Task closes streams and deletes files during cleanup |
| Task queued and cancelled before running | Caller/coordinator | Task body never runs; owner must delete prepared files |
| Running task receives interrupt | Task | Stop safely, close handles, then delete files |
| Task shares files with child tasks | Coordinator/job | Wait for all borrowers to stop before deleting directory |
| Abnormal process death | Startup/scheduled janitor | Detect and clean orphaned files per policy |

A common mistake is placing `deleteIfExists()` solely inside the task's `finally` block and assuming every task runs. Tasks cancelled while sitting in an executor queue may never enter the `Runnable` body, so that `finally` block never executes. Avoid creating files prior to submission when possible; if pre-creation is necessary, the caller retains ownership until confirming the task took ownership.

## 10. Handling Cleanup Errors Without Masking Original Errors

File deletion can fail due to permissions, open files, read-only filesystems, network storage errors, or non-empty directories. Never silently ignore all `IOException`s during cleanup.

An appropriate policy may include:

- Logging the pathname/job ID and failure cause.
- Incrementing `temp_cleanup_failures_total`.
- Transitioning the file to a pending-cleanup state in a durable registry if retries are required.
- Retrying with bounded backoff for transient errors.
- Attaching cleanup exceptions as suppressed exceptions if the primary operation already failed.
- Avoiding infinite retries on request threads.

If files contain sensitive data, handle cleanup failures according to data sensitivity and access controls. Restrict read permissions on temp directories, never log sensitive payloads, and maintain clear retention/incident procedures.

## 11. Cleaning Up Orphaned Files After Crashes Using a Janitor

Explicit cleanup handles normal exit paths well, yet processes can still die before `finally` runs. To recover, services can use a dedicated temp directory and a janitor running at startup or on a schedule.

A safe janitor design needs:

1. A dedicated temp root for the application or tenant with controlled permissions.
2. Subdirectories keyed by unique job IDs with minimal metadata for owner, creation time, and state.
3. Stale criteria based on file age exceeding maximum job duration plus a grace period.
4. Active-job verification before deletion using leases/heartbeats/lock files or an appropriate registry.
5. Directory-tree deletion ordered children-first, parents-after.
6. Recording undeletable files for bounded retries.
7. Never following symlinks outside the temp root.

Never delete all files in `/tmp` using a broad pattern. An old file might still belong to a running job on another instance or another process. When multiple replicas share a filesystem, registries/leases must coordinate across replicas; file age alone does not prove a file has no owner.

### 11.1. Example stale policy

Suppose normal jobs run for at most 2 hours. The janitor might consider only job directories older than 3 hours, and then verify no active lease/heartbeat remains before deleting. Three hours is purely illustrative; base thresholds on worst-case job runtime, clock behavior, and shutdown/restart grace windows.

Janitors should run with bounded concurrency and batch sizes to avoid generating I/O bursts or exhausting FDs when deleting tens of thousands of files. Cap total bytes and file counts cleaned per pass.

## 12. Monitoring Disk Space, Inodes, and Temp Directories

To detect whether `deleteOnExit()` or failed cleanups are causing accumulation, monitor:

| Metric | Meaning |
|---|---|
| `temp_files_created_total` | Total temp files created |
| `temp_files_deleted_total` | Total temp files successfully deleted |
| `temp_cleanup_failures_total` | Cleanup failure count |
| `temp_files_active` | Temp files currently owned by active jobs |
| `temp_bytes_active` | Size of temp files belonging to active jobs |
| `temp_bytes_stale` | Size of files classified as orphaned/stale by the janitor |
| `temp_cleanup_duration` | Cleanup duration |
| `filesystem_free_bytes` | Remaining free space |
| `filesystem_free_inodes` | Remaining free inodes on inode-based filesystems |
| `temp_directory_entries` | Entry count in the temp root |

Not all filesystems model inodes identically; object stores or some distributed filesystems have different quota models. Monitor the exact quotas/metrics exposed by your storage platform.

Alert when free space or inodes drop continuously, stale file counts rise, cleanup failures persist, or the delta between created and deleted files widens unexpectedly. Distinguish active temp files from orphaned ones before automatic deletion.

## 13. When Is `deleteOnExit()` Still Appropriate?

This API remains useful in simple scenarios:

- Short-lived CLI programs creating a handful of temp files.
- Development tools or tests creating an auxiliary file that only needs cleanup on normal process exit.
- A single temp file whose lifecycle truly matches the JVM's lifetime and never needs early deletion.

Even then, understand that cleanup does not run on abnormal termination and registrations cannot be cancelled. For tests, prefer per-test temp directories deleted in teardown so tests remain isolated without depending on test-JVM shutdown.

Avoid `deleteOnExit()` for:

- Every server request.
- Every message or task in long-running workers.
- Every chunk/file in large batches.
- Caches or spool files needing space/time eviction.
- Directories with multiple child files needing recursive cleanup.
- Files shared across tasks/instances with complex lifecycles.

## 14. Process for Replacing `deleteOnExit()` in a Service

1. **Find registrations:** locate every `deleteOnExit()` call and estimate unique pathnames registered.
2. **Classify lifecycles:** determine whether files belong to requests, jobs, the service, or require durable storage.
3. **Assign owners:** every file or temp directory must have one owner responsible for cleanup.
4. **Open and close explicitly:** use try-with-resources for streams/channels.
5. **Delete promptly:** call `Files.deleteIfExists()` once handles/mappings are no longer needed.
6. **Handle cancellations/rejections:** clean up resources if tasks never start or fail submission.
7. **Crash recovery:** operate a janitor with lease/age policies inside a dedicated temp root.
8. **Observe:** measure file counts, bytes, cleanup failures, free disk, and inodes/quotas.
9. **Test:** inject mid-flight errors, cancellations, shutdowns, and abnormal restarts to verify cleanup/recovery.

## 15. Common Mistakes

- **Calling `deleteOnExit()` per request:** files wait until JVM shutdown for deletion. Use per-request/job cleanup.
- **Assuming manual deletion cancels registration:** the registration persists. Avoid reusing that pathname for another file.
- **Assuming shutdown hooks always run:** `SIGKILL`, crashes, halts, and OOM kills bypass cleanup. Run a recovery janitor.
- **Using `deleteOnExit()` on non-empty directories:** directory deletion can fail. Delete contents first.
- **Forgetting to close streams before deleting:** behavior differs by OS and handle sharing. Close first, then delete.
- **Assuming a vanished pathname frees disk blocks immediately:** open descriptors/mappings can retain inodes and data on Unix.
- **Putting cleanup only in the task body:** tasks cancelled before running skip `finally`. Callers/coordinators must clean up unhanded resources.
- **Swallowing cleanup errors:** files can linger forever. Log, apply bounded retries, and alert.
- **Janitor deleting solely by age:** active jobs may still use old files. Verify leases/heartbeats and temp roots.
- **Reading entire files into heap to avoid temp files:** shifts disk problems onto heap. Use appropriate streaming/chunking.
- **Using `deleteOnExit()` to unmap files:** it only requests pathname deletion at shutdown; it does not immediately release mappings/off-heap memory.

## 16. Operational Checklist

- Does the service call `deleteOnExit()` per request, per job, or per batch file?
- Does the count of registered pathnames grow with uptime?
- Are temp files deleted immediately after jobs complete?
- Are streams/channels closed before deletion?
- Does directory cleanup delete child files before parent directories?
- Do tasks cancelled before starting have an owner to clean up prepared files?
- Are shared resources kept alive until the last borrower stops?
- Are cleanup failures logged, counted, and retried?
- Is there a dedicated temp root and janitor to clean orphaned files after crashes?
- Does the janitor check leases/heartbeats and avoid following symlinks outside the root?
- Are disk bytes, inodes/quotas, file counts, and cleanup failures monitored?
- Have `SIGKILL`/restarts or process deaths prior to `finally` been tested?
- Are file mappings managed separately from pathname deletion?

## 17. Conclusion

`File.deleteOnExit()` only schedules an attempted file or directory deletion when the JVM exits normally. It does not delete immediately, offers no cancellation API, is not guaranteed to run on abrupt process death, and is not a recursive deletion mechanism. In long-running services, calling it per request or per batch file causes temp files, disk usage, inodes, and registration metadata to accumulate until restart.

For short-lived temp files, use explicit ownership, try-with-resources to close streams, `Files.deleteIfExists()` to delete immediately after use, and children-first directory tree cleanup. For orphaned files left after crashes, operate a janitor inside a dedicated temp root with lease/age policies, bounded concurrency, and metrics. For memory-mapped files, manage mappings separately because requesting pathname deletion does not unmap or free off-heap memory. This approach keeps disk capacity and runtime state stable across service uptime.
