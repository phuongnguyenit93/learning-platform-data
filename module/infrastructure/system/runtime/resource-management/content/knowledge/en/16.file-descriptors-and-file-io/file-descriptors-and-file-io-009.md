# Managing Many Open Files During Batch Processing

## 1. Why Can Batch Processing Exhaust File Descriptors?

A batch job may need to read thousands or millions of files: importing data, computing checksums, converting formats, compressing archives, indexing, or aggregating reports. A common mistake is opening all files at once, holding streams/channels in a list, and only then starting processing. This approach makes the number of file descriptors or handles grow with the total file count rather than the number of files actively being processed.

On Unix/Linux, every file, socket, pipe, and certain I/O resources opened by a process typically occupies a file descriptor (FD). On Windows, processes use handles for files, sockets, and OS objects; Java hides most of this difference behind streams/channels, yet handle limits and OS resource constraints still exist.

If a process hits the limit, opening a new file can fail with errors such as `Too many open files` or `EMFILE` on Unix-like OSes. The application may then be unable even to open log files, sockets, or temporary files, spreading the failure beyond the running batch.

The management principle is that **the number of open files must be bounded independently of the total number of files in the batch**. Open resources right when needed, close them immediately after completion, and run in parallel only within the calculated FD budget.

## 2. File Descriptors Are Part of the Process Budget

A file descriptor is a small integer that a process uses to reference a kernel-managed I/O object. Descriptors are typically created when opening a file, socket, pipe, or duplicating an existing descriptor. A descriptor persists until closed or until the process terminates.

A batch job does not consume FDs solely for data files. The process also needs descriptors for:

- Standard input, output, and error.
- Log files, configuration files, and temporary files.
- HTTP, database, message broker, and DNS sockets depending on the runtime.
- Inter-process pipes, internal sockets, and IPC.
- Directory streams while traversing directory trees.
- Archive files, index files, or output files being written.

Therefore, never allocate the entire FD limit to data files. Reserve headroom for normal service operation, logging, health checks, downstream connections, and error handling.

### 2.1. Operating System Limits

On Linux, a process's FD limit is typically controlled by `RLIMIT_NOFILE`, which has a soft limit and a hard limit. The soft limit is the limit enforced on the process; the hard limit is the ceiling a process cannot raise itself above without appropriate privileges.

Common inspection commands:

```bash
ulimit -n
cat /proc/<pid>/limits
```

`ulimit -n` shows the limit of the current shell and child processes spawned from that shell. `/proc/<pid>/limits` shows the limits of a running process. In containers, inspect the exact namespace and runtime/container configuration because host values are not necessarily the values inside the container process.

On macOS, you can use `ulimit -n` and `lsof -p <pid>` to view limits and open descriptors. On Windows, inspect process handle counts using OS tools such as Process Explorer or handle diagnostic tools; do not interpret `RLIMIT_NOFILE` in Unix terms.

### 2.2. EMFILE and ENFILE

On Unix-like OSes, two errors are frequently confused:

- `EMFILE`: the process has reached its own descriptor limit.
- `ENFILE`: the system-wide file handle table is exhausted or has hit the system limit.

`EMFILE` typically directs investigation toward a process with too many open FDs or too low a process limit. `ENFILE` can affect multiple processes and requires checking host/kernel resources and other workloads. Exact error names and Java exception mappings depend on the API and operating system.

## 3. Calculating the FD Budget Before Choosing Batch Size

Determine the FD limit, the baseline descriptors already used by the process, and the reserve to keep. You can estimate the batch budget as:

\[
FD_{batch} = FD_{limit} - FD_{baseline} - FD_{reserve}
\]

Where:

- `FD_limit`: soft limit or effective limit applied to the process/container.
- `FD_baseline`: descriptors the service uses when no batch is running.
- `FD_reserve`: headroom reserved for logs, new sockets, temporary files, health checks, and load fluctuations.

If each concurrent worker opens at most `FD_per_task` descriptors, the FD-based worker cap can be estimated as:

\[
workers_{FD} = \left\lfloor \frac{FD_{batch}}{FD_{per\_task}} \right\rfloor
\]

For example, suppose a process has a soft limit of 1,024 FDs, a baseline of 180 FDs, and a reserve of 220 FDs. The remaining budget for the batch is 624 FDs. If each task opens at most 2 data files and 1 auxiliary file, FD-based workers should not exceed 208. This is only the FD ceiling; CPU, heap, I/O throughput, databases, or storage may require a lower cap.

When a task can open a variable number of files, use a controlled maximum or cap the resources opened inside the task. Do not budget based on averages if certain code paths can open significantly more files.

## 4. Opening and Closing Files by Lifecycle

### 4.1. Using try-with-resources

Streams/channels implementing `AutoCloseable` should be managed with try-with-resources. Java calls `close()` upon exiting the block, even if code throws an exception.

```java
void processOne(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {
        String line;
        while ((line = reader.readLine()) != null) {
            processLine(line);
        }
    }
}
```

Each call to `processOne` opens the file before reading and closes it when the method finishes. If a batch has one million files, open/close operations may reach one million, yet concurrent FDs remain small when processed sequentially.

### 4.2. Closing All Related Resources

An operation may open multiple dependent resources, such as a reader and a writer. Place them all in the same try-with-resources:

```java
void convert(Path source, Path target) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(source);
         BufferedWriter writer = Files.newBufferedWriter(target)) {
        String line;
        while ((line = reader.readLine()) != null) {
            writer.write(transform(line));
            writer.newLine();
        }
    }
}
```

Java closes resources in reverse order of declaration. If closing one resource throws an exception while the block body also threw an exception, the cleanup exception may be recorded as a suppressed exception; preserve this information when logging.

### 4.3. Do Not Hold Streams in Collections

Avoid opening all streams and storing them to process later:

```java
// Avoid: FD count grows with the number of files in the list.
List<BufferedReader> readers = new ArrayList<>();
for (Path path : paths) {
    readers.add(Files.newBufferedReader(path));
}
```

If opening fails mid-loop, previously opened readers also must be closed. If the list is large, this approach also retains many buffers and objects on the heap. Instead, retain `Path` or small metadata, and open each file when the task starts processing it.

## 5. Traversing Directories Without Leaking Directory Streams

`Files.list()`, `Files.walk()`, and `Files.find()` return a `Stream` that can hold OS resources. Close the stream with try-with-resources:

```java
try (Stream<Path> files = Files.list(inputDirectory)) {
    files.filter(Files::isRegularFile)
         .forEach(this::submitOrProcess);
}
```

For deep directory trees:

```java
try (Stream<Path> paths = Files.walk(rootDirectory)) {
    paths.filter(Files::isRegularFile)
         .forEach(this::submitOrProcess);
}
```

Do not call `Files.walk(root).toList()` on an overly large tree unless retaining the entire path list on the heap is necessary. Process in streaming fashion or split into small metadata chunks.

`Files.walk()` traverses the tree lazily and retains directory streams during traversal. Close the stream when finished or when traversal fails. If a callback throws an exception, try-with-resources still closes the stream.

If using `DirectoryStream` directly, close it as well:

```java
try (DirectoryStream<Path> entries =
         Files.newDirectoryStream(inputDirectory, "*.csv")) {
    for (Path path : entries) {
        processOne(path);
    }
}
```

Do not let an iterator or stream escape the scope without an owner responsible for closing the resource. For nested traversals, avoid opening multiple directory streams and holding them on the callback stack longer than necessary.

## 6. Sequential, Chunked, and Batched Processing

### 6.1. Sequential Processing

This is the simplest and most controllable choice when throughput permits:

```java
void processDirectory(Path directory) throws IOException {
    try (DirectoryStream<Path> entries =
            Files.newDirectoryStream(directory, "*.dat")) {
        for (Path path : entries) {
            if (Files.isRegularFile(path)) {
                processOne(path); // File is closed before the next file.
            }
        }
    }
}
```

The advantage is very low data FD count, easy error tracing, and clear processing order. The limitation is not utilizing parallel I/O if storage can serve multiple concurrent requests.

### 6.2. Splitting Lists into Chunks

When batching is needed, take a small group of paths, process them completely, and then take the next group. Chunking bounds pending tasks and metadata in memory. Crucially, do not open every file in the chunk simultaneously unless necessary.

```java
for (List<Path> chunk : chunks(paths, 100)) {
    for (Path path : chunk) {
        processOne(path);
    }
}
```

The size `100` is merely an example. If the `Path` list is already in hand from a metadata source, chunking mainly bounds queued work. If the path list is huge, read metadata in pages or streams instead of materializing all of it.

### 6.3. Separating Metadata from Open Resources

A queued task should hold a `Path`, ID, or small metadata. Do not open an `InputStream` beforehand and then submit the task if the task may wait long in the queue. Doing so holds FDs while waiting, even before a worker begins reading.

Opening the file inside the task ties the FD lifecycle to actual execution time:

```java
executor.execute(() -> {
    try {
        processOne(path); // Open and close inside the task.
    } catch (IOException failure) {
        recordFailure(path, failure);
    }
});
```

If submission is rejected, no file was ever opened in the task. If a resource had to be opened prior to submission for special reasons, the caller must close the resource when submission fails or the task is cancelled before starting.

## 7. Bounded Parallelism

Parallelism can boost throughput, yet each worker may hold one or more FDs throughout processing. Worker count must fit within FD, CPU, heap, and storage capacity budgets.

### 7.1. Bounding Active and Pending Tasks

The example below uses `CompletionService` to keep at most `parallelism` submitted tasks whose results have not yet been collected. Each task opens its file inside `processOne()` and closes it before finishing.

```java
void processFiles(List<Path> paths, int parallelism)
        throws InterruptedException, ExecutionException {
    if (parallelism <= 0) {
        throw new IllegalArgumentException("parallelism must be positive");
    }

    ExecutorService pool = Executors.newFixedThreadPool(parallelism);
    CompletionService<Void> completed =
            new ExecutorCompletionService<>(pool);
    int inFlight = 0;

    try {
        for (Path path : paths) {
            completed.submit(() -> {
                processOne(path);
                return null;
            });
            inFlight++;

            if (inFlight >= parallelism) {
                completed.take().get();
                inFlight--;
            }
        }

        while (inFlight > 0) {
            completed.take().get();
            inFlight--;
        }
    } catch (InterruptedException interrupted) {
        pool.shutdownNow();
        Thread.currentThread().interrupt();
        throw interrupted;
    } finally {
        pool.shutdown();
        if (Thread.currentThread().isInterrupted()) {
            pool.shutdownNow();
        } else {
            try {
                if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
                    pool.shutdownNow();
                    if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
                        recordPoolDidNotTerminate();
                    }
                }
            } catch (InterruptedException interrupted) {
                pool.shutdownNow();
                Thread.currentThread().interrupt();
                throw interrupted;
            }
        }
    }
}
```

This is a skeleton example for a batch with a known path list. `processOne()` must close the file via try-with-resources; `recordPoolDidNotTerminate()` is an application logging/metrics hook. In production, define the policy when a task throws `ExecutionException`: stop submitting remaining work, continue other files, or record per-file failures. If stopping early, the executor still must drain or cancel submitted tasks and await worker termination before closing shared dependencies.

`newFixedThreadPool()` has an unbounded internal queue, but the example bounds in-flight tasks by waiting for one completion after every `parallelism` submissions. Thus, submitted-but-uncollected tasks are capped at `parallelism`. Without this in-flight cap, submitting a million files at once can fill the queue with huge numbers of `Runnable`/path objects on the heap despite a fixed worker count.

### 7.2. Estimating Concurrency

Suppose each worker opens at most one input file and one output file. If the batch is allowed 100 FDs, the FD-based maximum worker count is 50. But if each worker also opens an auxiliary lookup file, the maximum drops to around 33. Add baseline FDs and reserves before choosing the worker count.

In practice, start with low concurrency, measure throughput, queue wait, peak FDs, and storage latency, then scale up gradually. Increasing workers too high can deepen storage queues, raise seek/metadata contention, and reduce overall throughput.

### 7.3. Avoid Parallel Streams Without an Explicit Budget

`parallelStream()` can use the common `ForkJoinPool` and tie concurrent file operations to the shared scheduler. If every element opens a file or performs blocking I/O, using a parallel stream does not automatically enforce an application-specific FD limit.

For batch I/O, an executor with explicit concurrency and queue capacity is usually easier to observe and control. If using a parallel stream, enforce internal admission/limiting and understand its impact on the common pool and other workloads.

## 8. Capping Open Files with a Semaphore

When worker count does not directly reflect how many files each task opens, place a semaphore in the file-management abstraction. On each resource open, the task acquires a permit; on resource close, the permit is released.

```java
final class OpenFileBudget {
    private final Semaphore permits;

    OpenFileBudget(int maxOpenFiles) {
        this.permits = new Semaphore(maxOpenFiles, true);
    }

    <T> T withInput(Path path, IOFunction<InputStream, T> action)
            throws IOException, InterruptedException {
        permits.acquire();
        try (InputStream input = Files.newInputStream(path)) {
            return action.apply(input);
        } finally {
            permits.release();
        }
    }
}
```

`IOFunction` in the example is an application-defined functional interface allowing the callback to throw `IOException`. You can use `tryAcquire(timeout, unit)` instead of `acquire()` to avoid tasks waiting indefinitely for a permit. When a permit cannot be acquired before the deadline, return an overload error or apply upstream backpressure.

The permit must be acquired before opening the file and released exactly once after the file has closed. If opening the file fails, `finally` still releases the permit. Never release the permit before `close()`, otherwise another task could open an extra file while the old descriptor is still open.

A semaphore within one JVM limits only that process. If multiple instances open files concurrently on the same host or shared filesystem, aggregate load must be budgeted at the host/service or storage-system level. Also subtract baseline FDs not managed by the semaphore.

## 9. Do Not Keep Files Open While Waiting on Other Dependencies

A subtle bug is opening a file, reading a portion, and calling HTTP/database while keeping the stream open. If the dependency is slow, the file descriptor is held for a long time even though file I/O has paused.

Separate the phases:

1. Read the needed data and close the file.
2. Call the dependency or wait on a semaphore/connection pool.
3. Reopen a file if needed to write results, or write to a temporary file.

If the data is too large to keep on the heap, use streaming or temporary files with clear lifecycles. Do not solve FD usage by reading an entire file into `byte[]` if doing so pushes heap past its budget.

When processing an input/output pair, keeping both files open for the necessary duration is reasonable. However, do not hold hundreds of output files open merely to write results after finishing all inputs.

## 10. Writing Output Safely and Closing Files on Error

When a batch creates output files, write to a temporary file on the same filesystem and rename it to the target name after writing finishes. This prevents consumers from reading a partially written destination file.

```java
void writeAtomically(Path target, byte[] content) throws IOException {
    Path parent = target.toAbsolutePath().getParent();
    Path temp = Files.createTempFile(
            parent, target.getFileName().toString(), ".part");
    boolean moved = false;

    try {
        try (OutputStream out = Files.newOutputStream(temp)) {
            out.write(content);
        }

        try {
            Files.move(temp, target,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } catch (AtomicMoveNotSupportedException unsupported) {
            Files.move(temp, target, StandardCopyOption.REPLACE_EXISTING);
        }
        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
```

The snippet illustrates writing a temporary file and closing the stream before moving. `ATOMIC_MOVE` depends on the filesystem; falling back to `REPLACE_EXISTING` does not guarantee atomicity. For very large data, stream directly into the temp file instead of holding the full `byte[]` on the heap. In production, handle permissions, temp naming, durability/fsync if required, and process-crash cleanup of leftover `.part` files.

## 11. Closing Resources on Error and Cancellation Paths

Batches routinely encounter mid-run failures: missing files, permission denied, disk full, network filesystem timeouts, or task interruption. Every exit path must close streams/channels.

Try-with-resources ensures `close()` is called when exiting the block. However, if a blocking API does not respond to interrupts, the task may not exit the block immediately. Use appropriate timeouts or API-specific cancel/close mechanisms.

If a task is cancelled while still in the executor queue, the task body never runs, so try-with-resources inside the body never executes. Therefore, do not open files prior to submission. If forced to open beforehand, the caller remains responsible for closing the resource when submission fails or the task is cancelled before starting.

When `shutdownNow()` returns unstarted tasks, the coordinator must handle them per batch semantics and release any previously prepared resources. Do not assume the executor automatically invokes cleanup for discarded `Runnable` objects from the queue.

## 12. Diagnosing File Descriptor Exhaustion

### 12.1. Symptoms

- Opening new files fails with `Too many open files` or `EMFILE`.
- New sockets cannot be opened or logging cannot write to files.
- FD count rises over time even though active task counts do not increase.
- Longer-running batches become increasingly prone to errors, especially with exceptions or retries.
- Open files do not return to baseline after the job finishes.
- The container/service experiences failures creating pipes, sockets, or temp files outside the batch flow.

### 12.2. Inspecting Processes on Linux

```bash
cat /proc/<pid>/limits
ls -1 /proc/<pid>/fd | wc -l
ls -l /proc/<pid>/fd
lsof -p <pid>
```

`/proc/<pid>/fd` lists the process's open descriptors. `lsof -p` helps inspect file/socket types and paths if installed. Take snapshots across multiple timestamps to see which descriptors grow continuously.

Counting total FDs shows utilization only, not the owner in code. Group by descriptor type/path, correlate with active batch tasks, and locate code paths that open without closing.

### 12.3. Distinguishing Leaks from Legitimate High Concurrency

If FDs rise alongside active workers and drop when the batch completes, that may be legitimate usage. If FDs grow with total files processed and do not drop even after tasks finish, suspect a leak.

Compare:

- Active files being processed and in-flight task count.
- Streams/channels opened per task.
- FDs before, during, and after the batch.
- FDs by type: regular file, directory, socket, pipe.
- Rate of FD growth over time vs. completed file count.

A leaked descriptor may not show up among obvious Java objects if native/library code retains the handle. Inspect underlying libraries and APIs as well.

## 13. Metrics and Alerting

For file-processing batches, track:

| Metric | Meaning |
|---|---|
| `process_open_fds` | Process open descriptors/handles if exposed by runtime/agent |
| `open_fd_limit` | Limit applied to the process |
| `fd_utilization` | Ratio of used FDs to limit |
| `files_opened_total` | Total file opens |
| `files_closed_total` | Total file closes |
| `file_open_failures_total` | Count of failed file opens |
| `batch_in_flight` | Running or queued batch tasks |
| `batch_queue_depth` | Pending tasks waiting to process |
| `file_processing_duration` | Per-file processing duration or percentiles by group |
| `fd_peak_per_batch` | Peak FD level during a batch |

Not every JVM exposes process FD metrics via default JMX. Obtain them from an OS exporter, container metrics, or an appropriate agent. Distinguish the FD count from the number of `InputStream` objects on the heap: these two numbers are not necessarily equal.

Alert on utilization ratio and growth rate, leaving headroom for bursts. For example, alert when FD utilization stays above an operational threshold for several minutes or keeps rising after the batch completes. Exact thresholds depend on baseline and actual limits.

## 14. When Should You Raise the FD Limit?

Raising `RLIMIT_NOFILE` may be appropriate if:

- Legitimate workloads require more concurrent files/sockets.
- All resources have been verified to close properly in their lifecycle.
- Concurrency is bounded and derived from a budget.
- The host/container can support the new descriptor level.
- System, runtime, and orchestration limits are configured consistently.

Do not raise the limit to mask a leak. If the application opens one FD per processed file and never closes it, raising the limit only delays the failure. Also avoid setting a huge limit without checking memory/kernel overhead and system-wide limits.

In containers/Kubernetes, limits may be configured at the runtime, node, or security-context level depending on the environment. Verify the value inside the actual running process after deployment; host configuration does not guarantee the container inherits the same value.

## 15. Common Mistakes

- **Opening all files before processing:** FDs grow with total file count. Open one by one or use a finite in-flight window.
- **Closing streams only on the success branch:** exceptions leak FDs. Use try-with-resources.
- **Forgetting to close `Files.walk()`/`Files.list()`:** directory streams remain held. Close the `Stream` with try-with-resources.
- **Submitting tasks after opening files:** queued tasks hold FDs. Open files inside the task.
- **Using parallel streams for unbounded blocking I/O:** concurrency is hard to control. Use a budgeted executor/admission control.
- **Bounding workers while submitting millions of tasks at once:** queues retain many `Runnable`s and metadata on the heap. Bound in-flight tasks or queue capacity.
- **Releasing semaphore permits before closing the file:** actual open files can exceed the budget. Release permits after close.
- **Budgeting using average FDs:** an outlier task may open many files. Budget for a controlled worst case.
- **Raising ulimit before hunting leaks:** only postpones the outage. Measure FDs over time and resource lifecycles.
- **Reading entire files onto the heap to save FDs:** can turn FD exhaustion into heap exhaustion. Use streaming/chunking.
- **Closing connection pools while tasks still run:** tasks may be borrowing connections. Shut down in ownership order.

## 16. Batch I/O Design Checklist

- Do you know the soft/hard FD limit of the exact process/container?
- Have you measured baseline FDs during normal service operation?
- Have you reserved headroom for logs, sockets, pipes, health checks, and temp files?
- At most how many files/descriptors does each task open?
- Is the worker count within both the FD budget and storage throughput?
- Are queued/in-flight tasks bounded?
- Do tasks hold small `Path`/metadata instead of opening files prior to submission?
- Are streams, channels, `DirectoryStream`, `Files.list()`, and `Files.walk()` closed?
- Do all exception, timeout, cancellation, and shutdown paths clean up?
- Are semaphore permits released only after resources are closed?
- Are peak FDs, open failures, and post-batch FDs monitored?
- Have you tested with large file counts, permission errors, disk full, cancellation, and shutdown?
- If raising limits, have you proven workload need and host/container headroom?

## 17. Conclusion

Managing many open files is a resource budgeting problem, not merely an OS limit increase. File descriptors are shared across files, sockets, pipes, and many other I/O resources; a batch opening too many files can deprive the process of the ability to open even logs or required connections.

Open files close to processing time, close with try-with-resources, close directory traversal streams, keep queues and in-flight task counts finite, and derive concurrency from both the FD budget and storage capacity. Monitor FDs over time to distinguish legitimate usage from leaks. Increase limits only after verifying lifecycles and proving the workload needs more capacity. Doing so keeps open file counts stable even when total batch file counts are huge.
