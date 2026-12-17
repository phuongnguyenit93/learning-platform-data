# Fixing Stream and Descriptor Leaks in Multi-File Processing Jobs

A job that scans a directory, reads thousands of files, and aggregates data may work fine with a few files yet fail in production. After several batches, the file descriptor count gradually climbs, the application hits a "Too many open files" error, opening new files fails, and unrelated operations can also be affected. The root cause is usually streams or handles not being closed on every execution branch, or the program opening too many files concurrently.

In Java, many APIs return a closeable object that does not close automatically when a terminal operation finishes. In particular, `Files.list`, `Files.walk`, `Files.find`, and `Files.lines` return a `Stream` backed by system resources; `close` must be called, typically via `try-with-resources`. Multi-file processing jobs must also bound concurrently open files, maintain clear ownership, and ensure cleanup on exceptions, cancellation, or task rejection.

This practical lab builds a file processor that reproduces the leak, fixes it with `try-with-resources`, scales to many files, and checks descriptor counts across multiple runs.

The code snippets are per-part examples, not a single complete class; combine helpers/imports according to your application. `Files.lines` and `Files.walk` exist since Java 8; `List.of`, `InputStream.transferTo`, and `try` with resource variables exist since Java 9; `String.isBlank` exists since Java 11; `Stream.toList` exists since Java 16. If using an older JDK, replace the corresponding APIs with `Arrays.asList`, a copy loop, `trim().isEmpty()`, or `collect(Collectors.toList())`.

## 1. Objectives and Lab Scenario

A job receives an input directory, reads each text file, counts valid lines, and writes the result. The job runs in batches and may process thousands of files.

Objectives:
- Identify APIs that hold file descriptors or directory handles.
- Reproduce failures caused by unclosed streams.
- Properly close every resource on both success and failure branches.
- Avoid opening all files before processing.
- Bound concurrency so descriptor counts stay within budget.
- Test cleanup on exceptions and cancellation.
- Measure descriptor counts before/after multiple batches to detect upward trends.

### 1.1. Resource Scope

| Resource | Example API | How to Close |
| --- | --- | --- |
| File stream | Files.newInputStream, Files.newOutputStream | close |
| Reader/writer | Files.newBufferedReader, Files.newBufferedWriter | close |
| File channel | FileChannel.open | close |
| Directory stream | Files.newDirectoryStream | close |
| Lazy file stream | Files.list, Files.walk, Files.find, Files.lines | Stream.close |
| Archive | ZipFile, JarFile | close |
| Random access file | RandomAccessFile | close |
| Socket/channel | Socket, SocketChannel | close |

Not every object named `Stream` holds a descriptor. Stream APIs created from in-memory collections usually do not own OS handles. Identify which APIs open external resources and who is responsible for closing them.

## 2. Distinguishing the Stream API from Resource-Backed Streams

Java `Stream` is an abstraction for processing a sequence of elements. A stream may simply read an in-memory collection, or it may hold a file/directory handle.

Example of a stream that does not hold a file descriptor:

~~~java
List<String> names = List.of("a", "b", "c");
long count = names.stream().count();
~~~

Example of a stream with a resource that must be closed:

~~~java
try (Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {
    long count = lines.count();
}
~~~

Terminal operations such as `count`, `forEach`, `collect`, or `findFirst` do not automatically invoke `close` on a resource-backed stream. The stream must be closed explicitly.

### 2.1. APIs Requiring Attention

| API | Resource That May Be Held |
| --- | --- |
| Files.lines(path) | File handle while the stream is consumed |
| Files.list(directory) | Directory stream |
| Files.walk(root) | Directory streams during traversal |
| Files.find(root, ...) | Directory streams during traversal |
| Files.newDirectoryStream(path) | Directory handle |
| ZipFile.stream() | Entry stream attached to ZipFile; ZipFile must still be closed |
| BufferedReader.lines() | Reader/file still owned by BufferedReader |
| Files.readAllLines(path) | Reads eagerly and closes file inside the call; does not return a resource-backed stream |

With `Files.readAllLines`, the file is read into a `List` and the method completes; this does not leave the caller holding a stream, though it can use significant heap if the file is large. With `Files.lines`, data is read lazily, so the stream must be closed.

### 2.2. File.listFiles Is Not a Stream Requiring close

`File.listFiles()` returns a `File` array. The array itself is not a resource-backed `Stream` for the caller to close. Descriptor leaks usually come from opening streams/readers/channels per file without closing them, or holding `DirectoryStream`/`Files.walk` longer than necessary.

`listFiles()` can create large arrays and increase heap pressure when a directory has very many entries; that is a memory issue separate from FD leaks. Do not attribute every directory-processing failure to file descriptors.

## 3. Reproducing the Bug: Forgetting to Close Files.lines

The following code has a bug:

~~~java
static long countLinesWrong(Path file) throws IOException {
    Stream<String> lines =
            Files.lines(file, StandardCharsets.UTF_8);
    return lines.filter(line -> !line.isBlank()).count();
}
~~~

The `count()` terminal operation completes, yet the stream is not closed. The file handle can remain open. If the function is called many times across many files, the descriptor count can grow with the number of calls.

A similar bug often appears in loops:

~~~java
for (Path file : files) {
    long count = Files.lines(file).count();
    totals.add(count);
}
~~~

Do not rely on the garbage collector to close streams. GC runs based on memory pressure at non-deterministic times; it is not a lifecycle management mechanism for file handles.

### 3.1. Why Does the Leak Only Appear After Some Time?

A small batch may not exceed the descriptor limit. After many batches:
- Each processing pass leaves one or more handles behind.
- FD count climbs steadily.
- The application hits the process soft limit.
- `open`/`accept`/`socket` calls may fail.
- Threads continue running but cannot open new resources.
- Retries can worsen the situation.

A common error on Linux is `IOException` or `FileSystemException` with the message "Too many open files" (`EMFILE`). `ENFILE` usually reflects the system-wide file table limit. Determine whether the limit is per-process or system-wide before raising limits.

## 4. Fixing with try-with-resources

The fix closes the stream on all paths:

~~~java
static long countLines(Path file) throws IOException {
    try (Stream<String> lines =
             Files.lines(file, StandardCharsets.UTF_8)) {
        return lines.filter(line -> !line.isBlank()).count();
    }
}
~~~

`try-with-resources` invokes `close` upon exiting the block, including when:
- The terminal operation completes normally.
- A predicate or mapper throws an exception.
- The method returns early.
- The thread is cancelled along an appropriate exception path.

The `Stream` returned by `Files.lines` implements `AutoCloseable`, so it can be used directly in `try-with-resources`.

### 4.1. Do Not Close Only on Success

Wrong approach:

~~~java
Stream<String> lines = Files.lines(file);
long count = lines.count();
lines.close();
return count;
~~~

If `count()` throws an exception, `close()` is never called. Manual `close` across multiple branches should also be avoided because it is easy to miss one.

Right approach:

~~~java
try (Stream<String> lines = Files.lines(file)) {
    return lines.count();
}
~~~

### 4.2. The Reader Owns the Stream

If using `BufferedReader.lines()`, closing `BufferedReader` closes the underlying reader/file:

~~~java
static long countNonBlank(Path file) throws IOException {
    try (BufferedReader reader =
             Files.newBufferedReader(
                 file, StandardCharsets.UTF_8)) {
        return reader.lines()
                .filter(line -> !line.isBlank())
                .count();
    }
}
~~~

There is no need for a nested `try-with-resources` just to close `reader.lines()` separately. The reader is the resource owner; closing the reader releases the file handle. Avoid creating unnecessary layers of ownership.

### 4.3. Do Not Return Resource-Backed Streams If Ownership Is Ambiguous

Example of an API prone to leaking:

~~~java
Stream<String> openLines(Path file) throws IOException {
    return Files.lines(file);
}
~~~

The caller must know it receives ownership and must close the stream. If the caller forgets, the file handle stays held. It is better to consume the resource inside the method and return data/results that no longer hold the file:

~~~java
long countLines(Path file) throws IOException {
    try (Stream<String> lines = Files.lines(file)) {
        return lines.count();
    }
}
~~~

If an API truly needs to return a stream, explicitly state the contract "caller must close," document ownership, and provide a `try-with-resources` example.

## 5. Processing Many Files While Opening Each File Only When Needed

Do not open all files upfront and then process them. Enumerate paths and open each file's contents in a short scope.

Example of sequential processing with `Files.walk`:

~~~java
static long countAllLines(Path root) throws IOException {
    long total = 0;

    try {
        try (Stream<Path> paths = Files.walk(root)) {
            Iterator<Path> iterator = paths
                    .filter(path -> Files.isRegularFile(
                            path, LinkOption.NOFOLLOW_LINKS))
                    .iterator();

            while (iterator.hasNext()) {
                Path file = iterator.next();

                try (BufferedReader reader =
                         Files.newBufferedReader(
                             file, StandardCharsets.UTF_8)) {
                    while (reader.readLine() != null) {
                        total++;
                    }
                }
            }
        }
    } catch (UncheckedIOException traversalError) {
        throw traversalError.getCause();
    }

    return total;
}
~~~

There are two ownership scopes:
1. The `paths` stream created by `Files.walk`, closed at the end of the entire traversal.
2. The `BufferedReader` for each file, closed immediately after that file finishes processing.

At any single point, the code keeps a reader open for only one file. `Files.walk` may still hold directory handles during traversal, so `paths` must be closed even if file processing errors out.

### 5.1. Why Not Collect All Paths When Unnecessary?

The following snippet materializes every path:

~~~java
List<Path> allFiles;
try (Stream<Path> paths = Files.walk(root)) {
    allFiles = paths
            .filter(Files::isRegularFile)
            .toList();
}
~~~

Once the block ends, the directory stream is closed. However, the list can consume significant heap for very large directory trees. If only sequential processing is needed, use an iterator inside `try-with-resources` to stream paths and process each file.

Do not confuse collecting paths with an FD leak: the list holds `Path` objects in heap, not file handles to file contents.

### 5.2. Using Files.walkFileTree When a Visitor Is Needed

`Files.walkFileTree` is suitable when you want per-file handling, control over access errors, and do not need to keep a `Stream<Path>` in the caller:

~~~java
Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
    @Override
    public FileVisitResult visitFile(
            Path file, BasicFileAttributes attrs)
            throws IOException {
        if (attrs.isRegularFile()) {
            processOneFile(file);
        }
        return FileVisitResult.CONTINUE;
    }

    @Override
    public FileVisitResult visitFileFailed(
            Path file, IOException error)
            throws IOException {
        logFailure(file, error);
        return FileVisitResult.CONTINUE;
    }
});
~~~

The file visitor receives each entry. The API manages opening/closing directory traversal internally. If skipping errors, record which files were skipped and the error count; do not silently turn permission errors into success.

For very deep or very large directory trees, evaluate directory handles held by depth and apply an appropriate depth limit and symlink policy.

### 5.3. Symbolic Links and Directory Loops

`Files.walk` by default does not follow symbolic links during tree traversal. If `FOLLOW_LINKS` is enabled, you may encounter `FileSystemLoopException` or traverse outside the intended root.

Enable follow links only when business requirements explicitly call for it. When processing files in tenant areas or untrusted directories, validate path policies and avoid following symlinks outside allowed boundaries.

## 6. Closing Multiple Nested Resources

A task may open input, output, and channels simultaneously. Place all of them in `try-with-resources`:

~~~java
static void copyFile(Path source, Path target)
        throws IOException {
    try (InputStream input = Files.newInputStream(source);
         OutputStream output = Files.newOutputStream(target)) {
        input.transferTo(output);
    }
}
~~~

The example uses `transferTo`, which requires Java 9+. On Java 8, use a buffer and a read/write loop.

When the block exits, resources are closed in reverse order of declaration: `output` closes first, `input` closes second. If `close` throws an exception while the body also threw an exception, `try-with-resources` preserves the primary exception and attaches the close exception as a suppressed exception.

### 6.1. Do Not Ignore Close Exceptions

`close` may flush output or report a final write error. If `close` fails, data may not have been completely written. Record the exception and do not report the job as successful if output failed to close cleanly.

Do not swallow exceptions in `finally`:

~~~java
finally {
    try {
        stream.close();
    } catch (IOException ignored) {
    }
}
~~~

If manual cleanup is required because a resource cannot be used in `try-with-resources`, preserve the primary exception and log suppressed/close failures.

### 6.2. Archives and Entry Streams

`ZipFile` holds the archive's file handle; streams obtained from entries must also be closed once processed:

~~~java
static void readZip(Path archive) throws IOException {
    try (ZipFile zip = new ZipFile(archive.toFile())) {
        Enumeration<? extends ZipEntry> entries =
                zip.entries();

        while (entries.hasMoreElements()) {
            ZipEntry entry = entries.nextElement();
            if (entry.isDirectory()) {
                continue;
            }

            try (InputStream input =
                     zip.getInputStream(entry)) {
                consume(input);
            }
        }
    }
}
~~~

Close each entry stream after consuming it and close `ZipFile` last. Do not keep `ZipFile` open across multiple batches or return entry streams outside the scope without explicit ownership transfer.

### 6.3. FileChannel

~~~java
try (FileChannel channel =
         FileChannel.open(path, StandardOpenOption.READ)) {
    ByteBuffer buffer = ByteBuffer.allocate(8192);
    while (channel.read(buffer) >= 0) {
        buffer.flip();
        consume(buffer);
        buffer.clear();
    }
}
~~~

`FileChannel` is a resource that must be closed. If using an asynchronous channel, completion handlers may still run after the submit method returns; the owner must keep the channel open until the operation completes or is fully cancelled.

## 7. Do Not Hold Resources in Long-Lived Collections or Fields

A common mistake is storing streams/readers in a list for later processing:

~~~java
List<Stream<String>> opened = new ArrayList<>();

for (Path file : files) {
    opened.add(Files.lines(file));
}
~~~

The descriptor count grows with the number of files. With 10,000 files, the program may attempt to hold thousands of handles simultaneously.

Instead, store `Path` or metadata, and open the resource when the worker starts processing:

~~~java
for (Path file : files) {
    processFile(file);
}
~~~

If parallel processing is needed, the queue should hold only lightweight `Path`/metadata. Each worker opens the file inside the task and closes it before the task completes.

Do not hold `BufferedReader`, `InputStream`, `DirectoryStream`, or `FileChannel` in singleton fields unless the component genuinely owns a long-lived lifecycle with explicit close/shutdown.

## 8. Bounding Concurrency in Parallel Processing

Splitting tasks across multiple workers can increase throughput, but concurrently open files also increase. If each task opens one input and one output, 100 workers may need at least 200 FDs just for files, excluding logs, sockets, directory traversal, and other libraries.

Budget estimate:

~~~text
open FD peak
    ≈ process baseline FD
      + concurrent file tasks × FD per task
      + traversal/temporary FD
      + safety headroom
~~~

Example:
- Process baseline: 80 FDs.
- 12 concurrent file tasks.
- Each task opens 2 file handles.
- Traversal and temp files: 20 FDs.
- Safety headroom: 40 FDs.

Estimated peak: 80 + 12×2 + 20 + 40 = 164 FDs.

This is a planning estimate, not an exact limit. Measure the actual peak and reserve headroom for sockets, logs, metrics, runtime, and other workloads.

### 8.1. Do Not Submit Millions of Tasks at Once

An executor with an unbounded queue can hold millions of `Path`/task objects in heap. Even before tasks open files, the queue creates memory pressure and shutdown backlog.

Bound:
- Worker count.
- In-flight task count.
- Queue capacity or producer window.
- Concurrently open files.
- Bytes of payloads being processed.

Apply backpressure to the producer when in-flight tasks reach the limit.

### 8.2. Bounded In-Flight Example with CompletionService

The following example bounds total tasks awaiting completion collection. Workers open files only inside `processFile`; the queue holds only `Path`:

~~~java
static void processTreeParallel(Path root, int workers)
        throws IOException, InterruptedException {
    if (workers <= 0) {
        throw new IllegalArgumentException("workers must be positive");
    }

    int maxInFlight = workers * 2;
    ExecutorService executor =
            Executors.newFixedThreadPool(workers);
    CompletionService<Void> completed =
            new ExecutorCompletionService<>(executor);
    Set<Future<Void>> outstanding = new HashSet<>();
    boolean drained = false;

    try {
        try (Stream<Path> paths = Files.walk(root)) {
            Iterator<Path> iterator = paths
                    .filter(path -> Files.isRegularFile(
                            path, LinkOption.NOFOLLOW_LINKS))
                    .iterator();

            while (iterator.hasNext()) {
                Path file = iterator.next();

                Future<Void> future = completed.submit(() -> {
                    processOneFile(file);
                    return null;
                });
                outstanding.add(future);

                if (outstanding.size() >= maxInFlight) {
                    Future<Void> finished = completed.take();
                    outstanding.remove(finished);
                    getResult(finished);
                }
            }
        }

        while (!outstanding.isEmpty()) {
            Future<Void> finished = completed.take();
            outstanding.remove(finished);
            getResult(finished);
        }

        drained = true;
    } catch (UncheckedIOException traversalError) {
        throw traversalError.getCause();
    } finally {
        if (drained) {
            executor.shutdown();
        } else {
            for (Future<?> future : outstanding) {
                future.cancel(true);
            }
            executor.shutdownNow();
        }

        try {
            if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                List<Runnable> neverStarted = executor.shutdownNow();
                logNotStartedTasks(neverStarted.size());
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    logWorkersStillRunning();
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }
}

static void getResult(Future<Void> future)
        throws IOException, InterruptedException {
    try {
        future.get();
    } catch (ExecutionException error) {
        Throwable cause = error.getCause();
        if (cause instanceof IOException) {
            throw (IOException) cause;
        }
        throw new IOException("File processing failed", cause);
    }
}
~~~

This illustrates a producer window pattern. `maxInFlight` bounds submitted tasks whose completions have not yet been collected; thus, even if the internal queue implementation is unbounded, it accepts only a finite number of tasks within this window. If additional protection at the executor layer is desired, use `ThreadPoolExecutor` with `ArrayBlockingQueue` and handle `RejectedExecutionException` with an explicit policy.

In this example, tasks only capture `Path` and open readers only once running. Therefore, queued tasks returned by `shutdownNow` do not yet own file handles needing closing. If your application's tasks capture streams, channels, permits, or byte reservations before submission, the owner must provide a cleanup hook for unstarted tasks. `logNotStartedTasks` and `logWorkersStillRunning` are application-supplied logging helpers; while workers have not stopped, do not close shared resources that workers still access.

### 8.3. Opening Files Inside Workers

~~~java
static void processOneFile(Path file) throws IOException {
    try (BufferedReader reader =
             Files.newBufferedReader(
                 file, StandardCharsets.UTF_8)) {
        for (String line; (line = reader.readLine()) != null; ) {
            if (Thread.currentThread().isInterrupted()) {
                throw new CancellationException(
                        "File task cancelled");
            }
            processLine(line);
        }
    }
}
~~~

The task opens the reader only after the worker begins executing. When an unstarted task is cancelled, it holds only `Path`, so there is no file handle to close. When a running task is cancelled, the reader is closed as code exits `try-with-resources`.

Note: interrupting does not guarantee every filesystem operation stops immediately. Do not close the reader from another thread while the worker is still reading. If a worker fails to finish, record the still-running task and do not close shared resources the worker still needs.

### 8.4. Do Not Use CallerRuns Arbitrarily

`CallerRunsPolicy` can cause the producer thread to execute file tasks itself when the queue is full. This can act as backpressure in a batch CLI, but can block an event loop or request thread if the executor is shared with a server.

Choose a rejection policy suited to the submitting thread type and ensure rejected tasks have not opened resources. If a task has already acquired ownership of a handle prior to submission, the caller must clean up when rejection occurs.

## 9. Cleanup on Exceptions and Cancellation

Every resource must have one clear owner:
- The method that opens a resource is responsible for closing it.
- If ownership is transferred to another component, the transfer must be explicit.
- Caller timeout alone does not prove the worker has stopped.
- Cancelling a task before it runs cleans up resources the task reserved.
- Cancelling a running task has the worker clean up after the operation truly stops.

### 9.1. Exceptions While Reading

~~~java
try (InputStream input = Files.newInputStream(path)) {
    parse(input); // May throw IOException or RuntimeException
}
~~~

Even if `parse` throws an error, `input` is still closed. Do not catch an exception and return before closing the resource; `try-with-resources` keeps cleanup structure clear.

### 9.2. Task Rejected Before Running

If the task holds only `Path`, no FD is opened so no file close is needed. If the task already opened a file before submission, it must close it if the executor rejects:

~~~java
InputStream input = Files.newInputStream(path);
try {
    executor.execute(() -> {
        try (input) {
            consume(input);
        } catch (IOException error) {
            recordFailure(error);
        }
    });
} catch (RejectedExecutionException rejected) {
    input.close();
    throw rejected;
}
~~~

The pattern above illustrates ownership transfer: before submission, the caller owns `input`; upon successful submission, the task owns `input`; upon rejection, ownership remains with the caller and the caller must close it. In production code, handle close exceptions and ensure there is no race causing both caller and worker to close a resource with a non-idempotent contract.

A better design is usually to submit only `Path` and open the resource inside the worker, avoiding transferring file handles across queues.

### 9.3. Running Task Interrupted

Tasks must respond to cancellation:
- Check interrupt inside processing loops.
- Use timeouts on operations that support timeouts.
- Cancel requests/queries/channels via dedicated APIs if available.
- Close resources in `finally`/`try-with-resources` once no longer in use.
- Preserve interrupt status if catching `InterruptedException` and unable to propagate it.

Do not swallow `InterruptedException` and keep reading indefinitely.

### 9.4. Cleanup Must Happen Exactly Once

If a success callback and cancellation can race, use a state/lease with atomic state transitions so only one branch performs cleanup. Closing a resource twice is supported as a no-op by many streams, but do not rely on that for every native handle or custom resource.

## 10. Distinguishing FD Leaks from Legitimate FD Peaks

A rising descriptor count is not always a leak. Observe over time and by descriptor type.

| Symptom | Possibility |
| --- | --- |
| FD grows after each batch and does not drop when idle | Leak or cache/owner holding handles long-term |
| FD rises during parallel runs then drops after batch | Legitimate concurrency peak |
| Sockets rise while files do not | Connection/socket lifecycle |
| Directory FDs rise with traversal depth | Directory streams held during walk |
| FD count stable yet EMFILE still appears | Burst exceeding headroom or low process limit |
| FD grows alongside queue depth and task count | Task backlog holding resources or tasks opening files too early |

Counting total FDs is only the first step. Inspect symlink targets under `/proc` to classify files, sockets, pipes, and `anon_inode`.

## 11. Verifying on Linux

### 11.1. Viewing Actual Process Limits

~~~bash
cat /proc/<pid>/limits
~~~

Look for the `Max open files` line to see the soft/hard limits applied to the process. `ulimit -n` in the current shell is not necessarily the limit of an already-running JVM or a process in another namespace.

### 11.2. Counting Open Descriptors

~~~bash
ls /proc/<pid>/fd | wc -l
~~~

Inspect where descriptors point:

~~~bash
ls -l /proc/<pid>/fd
~~~

If `lsof` is available:

~~~bash
lsof -p <pid>
lsof -p <pid> | grep -E 'log|csv|json|deleted'
~~~

Run commands in the exact PID namespace/container or use a verified host PID. Some containers lack `lsof`; `/proc` is usually enough for basic inspection.

### 11.3. Distinguishing Process Limits from System Limits

- `EMFILE` usually means the process has hit its own descriptor limit.
- `ENFILE` usually relates to the system-wide file table.
- Inspect `/proc/<pid>/limits` for the process.
- Inspect system and node metrics when suspecting system-wide exhaustion.
- Do not raise `ulimit` immediately before finding ownership leaks.

Raising the limit may temporarily reduce errors, but only delays an outage if the application keeps growing descriptors unboundedly.

### 11.4. Windows

On Windows, file handles are process handles and are not exposed via `/proc`. Use Process Explorer or process handle-count monitoring tools to observe trends. Ownership principles and `try-with-resources` in Java remain the same.

## 12. Checking Descriptors in Java on Linux

You can count the current process's descriptors via `/proc/self/fd`:

~~~java
static long openFdCount() throws IOException {
    Path fdDirectory = Paths.get("/proc/self/fd");
    try (Stream<Path> descriptors = Files.list(fdDirectory)) {
        return descriptors.count();
    }
}
~~~

This is a Linux-specific measurement. The directory stream used to count temporarily opens one descriptor during `count`, but it is closed by `try-with-resources`. Therefore, use the same method across all measurements and compare trends rather than expecting the absolute number to equal the application's exact resource count.

### 12.1. Measuring Before and After Multiple Batches

Procedure:
1. Start the JVM and wait for the runtime to stabilize.
2. Measure the baseline FD count while the application is idle.
3. Run a batch with a fixed number of files.
4. Wait for workers to complete and clean up.
5. Measure again after the batch finishes.
6. Repeat for multiple batches.
7. Compare counts and classify descriptors if counts climb.

Do not expect the count to return to the exact initial baseline because logging, metrics, JIT, or the runtime may open background resources. What matters is that after warm-up, the count stabilizes around a level rather than growing linearly with processed files.

### 12.2. Testing When Exceptions Occur

Create a file whose encoding or content causes the parser to throw midway. Run the batch multiple times and verify:
- The failing file's reader is still closed.
- Subsequent files are processed according to policy.
- The batch does not leave FDs growing after each failure.
- Primary and close exceptions are recorded.

### 12.3. Testing on Cancellation

Cancel an in-progress batch:
- Unstarted tasks must not open files.
- Running tasks exit through `try-with-resources`.
- Remaining queued tasks are cancelled per policy.
- Workers finish before the owner closes shared resources.
- FD count stabilizes after cancellation completes.

If a worker is stuck in a non-interruptible operation, record it as still alive and do not declare cleanup complete.

## 13. Metrics and Alerting for FD Leaks

Monitor per process/container:
- Open file descriptor count.
- Soft/hard FD limits.
- FD utilization ratio.
- FD growth rate.
- File/socket/pipe breakdown if available.
- Open/close rates if instrumentation supports it.
- `EMFILE`/`ENFILE` error counts.
- Running batch count.
- In-flight file task count.
- Active application streams/readers if measurable.

Utilization ratio:

~~~text
FD utilization = open FD count / process soft limit
~~~

Do not alert only at 100%. Alert on sustained high utilization or a positive growth slope continuing after the workload finishes. Specific thresholds should be based on the service's baseline and headroom.

### 13.1. Correlating with Workload

If FDs rise alongside concurrency and drop after the batch, it may be a legitimate peak. If FDs rise across batches while in-flight tasks drop to 0, look for owners failing to close resources or caches holding handles.

Also monitor:
- Executor queue depth/age.
- Active file tasks.
- Connection pool active/pending.
- Socket count.
- Process RSS.
- Container memory.
- Batch duration and error rate.

Do not lump socket leaks and file stream leaks into a single hypothesis.

## 14. Common Mistakes When Fixing

| Wrong Practice | Why It Is Insufficient | Fix |
| --- | --- | --- |
| Waiting for GC to reclaim streams | GC timing is non-deterministic | `try-with-resources` |
| Closing only on success | Exceptions bypass `close` | Put resources in `try-with-resources` |
| Closing `Files.lines` but forgetting `Files.walk` | Directory streams stay open | Close every resource-backed stream |
| Collecting millions of `Path`s | Increases heap, unnecessary for sequential work | Traverse lazily inside a closed scope |
| Opening files before submitting tasks | Queue holds many FDs | Open inside worker when task starts |
| Increasing workers to process faster | FD peak and dependency pressure rise | Bound concurrency per FD budget |
| Using an unbounded queue | Task backlog grows heap | Bound in-flight tasks and queues |
| Cancelling `Future` then closing stream from caller | Worker may still be reading | Worker cleans up once operation stops |
| Raising `ulimit` to hide leaks | Only delays descriptor exhaustion | Fix ownership and measure growth |
| Seeing `File.listFiles` and concluding an FD leak | `File` array is primarily heap data | Identify the API actually holding handles |
| Swallowing close exceptions | Can lose flush/write errors | Record suppressed/close failures |
| Tracking total FDs without classification | Unclear whether files or sockets grew | Inspect `/proc/<pid>/fd` and OS tools |

## 15. Lab: Step-by-Step Fix Walkthrough

### Step 1: Create a Multi-File Fixture

Create a test directory containing:
- Several thousand small text files.
- Several large files.
- A multi-level subdirectory tree.
- An unreadable file via test permissions if the environment supports it.
- A file that makes the parser throw a controlled exception.

Record file count, total bytes, directory depth, and encoding. Use the same fixture for both the buggy and fixed versions.

### Step 2: Reproduce the Leak

Run the `countLinesWrong` version repeatedly in a test environment with a limited FD budget. Record the FD count after each batch. Stop if FDs grow rapidly and approach the limit; do not run destructive experiments in production.

### Step 3: Fix Ownership

- Use `try-with-resources` for `Files.lines` or `BufferedReader`.
- Close `Files.walk`/`Files.list`/`Files.find`.
- Close `DirectoryStream`, `ZipFile`, and `FileChannel`.
- Open resources right before use.
- Close immediately after each file completes.
- Do not store streams in collections or long-lived fields.

### Step 4: Run Sequentially First

Use `Files.walk` inside `try-with-resources` and open each reader inside the loop. Verify:
- Total line/file counts are accurate.
- FD count does not grow linearly with file count.
- Exceptions do not bypass cleanup.
- Subsequent batches still run.

### Step 5: Add Bounded Concurrency

If parallelism is needed:
- Choose worker count based on CPU and FD budgets.
- Submit only `Path`/metadata.
- Bound in-flight tasks.
- Open files inside workers.
- Close files before task completion.
- Cancel tasks per policy when a batch fails.
- Wait for workers to stop before closing shared resources.

Measure peak FDs while running at the highest configured concurrency. Do not measure only after the batch ends.

### Step 6: Test Exceptions and Cancellation

Inject errors during reading, writing, or parsing. Cancel a batch while many tasks are running and many are queued. Verify running tasks close resources, unstarted tasks own no file handles, and the queue is drained/released.

### Step 7: Compare Before and After

| Metric | Buggy Version | Expected Fixed Version |
| --- | --- | --- |
| FD count after each batch | Grows with file count | Stable around baseline |
| Concurrently open readers | Can grow uncontrolled | Does not exceed worker limit |
| Batches after multiple runs | Prone to `EMFILE` | Continues running stably |
| Exception paths | May miss `close` | Resources are closed |
| Cancel paths | Handles may remain held | Workers clean up upon stopping |
| Heap queue | Can grow if submitting all tasks | In-flight tasks are bounded |

## 16. Acceptance Checklist

- [ ] Every `Files.lines` stream is closed.
- [ ] Every `Files.list`/`walk`/`find` stream is closed.
- [ ] `DirectoryStream` is closed.
- [ ] Readers/writers/input/output streams are closed.
- [ ] `FileChannel`, `ZipFile`, `JarFile`, and `RandomAccessFile` are closed.
- [ ] Ownership is explicitly documented when resources transfer between components.
- [ ] Files are not opened before a task is picked up by a worker unless necessary.
- [ ] Concurrently open files are bounded.
- [ ] In-flight tasks and queues are bounded.
- [ ] Exception paths still clean up.
- [ ] Cancellation does not release resources while a worker still uses them.
- [ ] Tasks rejected before running leave no handles behind.
- [ ] FD count is measured before/after multiple batches.
- [ ] FD growth does not increase linearly after the workload finishes.
- [ ] `EMFILE`/`ENFILE` are distinguished from socket/dependency errors.
- [ ] Production alerts cover FD limits, utilization, and growth trends.
- [ ] Test fixtures include many files, nested directories, read errors, and cancellation.

Stream and descriptor leaks usually stem from unclear ownership or unclosed resource-backed streams. Fix them thoroughly by placing resources in `try-with-resources`, keeping open scopes short, opening files inside workers, bounding concurrent tasks/files, and verifying FD counts across multiple batches. When exceptions, rejections, or cancellations occur, the final owner must still perform cleanup. Do not rely on GC or raising `ulimit` to mask bugs; prove that after the workload finishes, descriptor counts stabilize and subsequent batches still process all data cleanly.
