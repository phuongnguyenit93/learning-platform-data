# Open-File Limits and Channel Lifecycle Management

Whenever an application opens a file via `FileChannel`, `InputStream`, `DirectoryStream`, or similar APIs, the operating system must allocate a resource allowing the process to access the file. On Unix-like systems, this resource is typically represented by a file descriptor; on Windows, Java operates on native handles. These resources are finite. If an application opens too many files simultaneously or forgets to close channels, subsequent opens can fail with errors such as `Too many open files`.

Channel lifecycle management is part of performance and reliability engineering. The goal is not merely calling `close()`, but establishing who owns each channel, how long it should remain open, how many channels may be open concurrently, how errors or cancellations are handled, and how resource consumption is monitored. Controlled limits preserve headroom for logs, sockets, pipes, libraries, and system files.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, focusing on durable persistence using Java `Path`, `Files`, record formats, and directory organization. Learners practice atomic writes, `fsync`, inter-process locking, integrity verification, crash recovery, backups, and testing to safeguard data during failures. Examples target Java 11 and above.

## Objectives

After this lesson, you will be able to:

- Explain file descriptors/handles and process resource limits.
- Estimate channel budgets and reserve headroom for other resources.
- Manage `FileChannel`, streams, and directory streams using try-with-resources.
- Determine ownership when a channel is wrapped by streams or readers.
- Prevent channel leaks on exceptions, cancellations, or lazy stream processing.
- Bound concurrent open channels with semaphores or bounded worker pools.
- Decide when to open per operation, keep channels open briefly, or use a pool.
- Coordinate concurrent access without unguarded shared mutable channel positions.
- Monitor file descriptors/handles, detect leaks, and handle file-open errors.
- Test limits, lifecycles, and resource recovery.

## 1. What Resources Does an Open Channel Consume?

Calling `FileChannel.open(path, ...)` asks the provider to open the file. The provider and OS allocate a native resource so the process can read, write, lock, or query metadata. The Java channel object represents that resource.

On Linux and many Unix-like systems, each process maintains a file descriptor table. A descriptor can represent:

- A regular file.
- A directory.
- A network socket.
- A pipe or FIFO.
- Certain devices and other kernel resources.

Consequently, the descriptor limit is not reserved exclusively for this module's data files. Log files, sockets, pipes, JARs, native libraries, and other subsystems all draw from the same process budget. On Windows, the model uses handles rather than POSIX descriptors; process handle counts are likewise finite and span many kernel object types.

If an application opens files in a loop without closing channels, held resources grow with iteration count. Once the limit is hit, new opens fail even when plenty of disk space remains.

## 2. Common Resource Limits

On Unix-like systems, distinguish:

| Limit | Scope | Meaning |
|---|---|---|
| `RLIMIT_NOFILE` soft limit | Process | Normal maximum descriptors a process is permitted to use. |
| `RLIMIT_NOFILE` hard limit | Process/user policy | Ceiling to which the soft limit may be raised if permitted. |
| System-wide file table limit | Entire host | Maximum open file resources managed by the kernel across the machine. |
| Container/service limit | Runtime environment | Limits may differ from login shells or the host OS. |

Common errors:

- `EMFILE`: the process has exhausted its allowed descriptors.
- `ENFILE`: the system-wide file table is exhausted.
- `Too many open files`: typical message when file/socket opens exceed limits.
- `AccessDeniedException`, sharing violations, or other native errors: may stem from permissions or file-sharing locks rather than descriptor exhaustion.

Never assume development environment limits match production. Service managers, container runtimes, job schedulers, and OS configurations apply their own limits. On Windows, do not interpret `RLIMIT_NOFILE` using POSIX assumptions; monitor handles and sharing errors per platform rules.

## 3. Channel Budgeting

Do not let the application consume the entire OS limit. Reserve capacity for resources outside data-file I/O workloads.

~~~text
OS/process open-resource limit
        |
        +-- logging and diagnostics
        +-- network sockets
        +-- pipes, JARs and libraries
        +-- temporary files and directory scans
        +-- database/other connectors
        +-- safety headroom
        |
        +-- maximum channels for file workload
~~~

You can estimate:

\[
F_{budget} = F_{limit} - F_{reserved} - F_{headroom}
\]

Where:

- `F_limit`: effective limit of the process/runtime.
- `F_reserved`: resources needed for logs, sockets, libraries, and background tasks.
- `F_headroom`: safety margin for load spikes, temporary operations, and cleanup delays.
- `F_budget`: maximum budget allocated to controlled file workloads.

Never pick one hardcoded number for all systems. Measure baseline resources at startup, observe peaks under load, and size headroom for variance. If a task requires 500 files open concurrently, verify process limits, other open channels, and storage provider limits before approving the design.

Budgets should be partitioned by workload or service. For instance, a bulk import job must not exhaust channels and starve configuration reads or audit log writes. Dedicated permits can protect critical operations.

## 4. Basic Rule: Whoever Opens It, Closes It

The simplest ownership rule:

- The component that opens a channel is responsible for closing it.
- If ownership transfers to another component, document the handoff explicitly.
- Components that merely borrow a channel must not close it.
- Never return a channel from a helper after the helper has already released its permit or closed the channel.
- Channels must be closed on both normal and exception paths.

Standard pattern:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

long readFirstLong(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        if (channel.size() < Long.BYTES) {
            throw new IOException("File is shorter than one long");
        }

        ByteBuffer buffer = ByteBuffer.allocate(Long.BYTES);
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer);
            if (count < 0) {
                throw new IOException("Unexpected end of file");
            }
            if (count == 0) {
                throw new IOException("Read made no progress");
            }
        }
        buffer.flip();
        return buffer.getLong();
    }
}
~~~

Try-with-resources invokes `close()` even when the body throws an exception or returns early. If both the read and `close` fail, the body exception remains the primary exception and the close error is attached as a suppressed exception. This preserves cleanup failure details without masking the root error.

Never rely on the garbage collector to close channels. When a Java object becomes unreachable is not a contract for timely release of native resources.

## 5. Managing Multiple Resources with Try-With-Resources

If an operation needs both a source and a target, declare both in the same try-with-resources block:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void copyBytes(Path source, Path target) throws IOException {
    try (FileChannel input = FileChannel.open(
                 source, StandardOpenOption.READ);
         FileChannel output = FileChannel.open(
                 target, StandardOpenOption.CREATE_NEW,
                 StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.allocate(64 * 1024);
        while (true) {
            int count = input.read(buffer);
            if (count < 0) {
                break;
            }
            if (count == 0) {
                throw new IOException("Read made no progress");
            }
            buffer.flip();
            while (buffer.hasRemaining()) {
                int written = output.write(buffer);
                if (written == 0) {
                    throw new IOException("Write made no progress");
                }
            }
            buffer.clear();
        }
        output.force(true);
    }
}
~~~

This example illustrates ownership and closing two channels. Production code should handle zero-byte reads to prevent stalled loops, validate source/target paths, and define failure cleanup policies (deleting temporary targets, keeping for recovery, or quarantining). When publishing files, write to a temporary target and atomically replace per protocol.

Resources close in reverse declaration order. Here `output` closes before `input`, which helps when one resource depends on another.

Do not open `target` before verifying target path and ownership. If `target` already exists, `CREATE_NEW` refuses to overwrite; this is typically the safest choice for uniquely named staging files.

## 6. Streams and Directory Streams Also Hold Resources

Not only `FileChannel` needs closing. These APIs also return resources that hold descriptors/handles:

- `Files.list(path)`.
- `Files.walk(path)`.
- `Files.find(path, ...)`.
- `Files.lines(path)`.
- `Files.newDirectoryStream(path)`.
- `Files.newInputStream(path)` and `Files.newOutputStream(path)`.
- `DirectoryStream`.
- `ZipFile` and archive reading APIs.
- `WatchService` and related watch keys/resources.

Streams from `Files.list`, `walk`, `find`, and `lines` are lazy; creating the stream may open underlying resources, while data reading runs during terminal operations. Always close the stream in the same scope:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

long countDataFiles(Path directory) throws IOException {
    try (Stream<Path> paths = Files.list(directory)) {
        return paths.filter(Files::isRegularFile).count();
    }
}
~~~

Never write:

~~~java
Stream<Path> paths = Files.list(directory);
return paths.filter(Files::isRegularFile);
~~~

If returning a stream to a caller, close ownership must be transferred explicitly, and the caller must close the stream after the terminal operation. Internal APIs are generally safer when terminal operations execute inside the helper.

For directory trees:

~~~java
try (Stream<Path> paths = Files.walk(root)) {
    var iterator = paths.filter(Files::isRegularFile).iterator();
    while (iterator.hasNext()) {
        Path file = iterator.next();
        inspectOneFile(file); // Opens and closes its own channel.
    }
}
~~~

Never casually call `parallelStream()` over hundreds of thousands of paths if each task opens a channel. It can launch excessive concurrent operations, spiking descriptor usage and I/O contention. Use a bounded executor with an explicit channel budget.

## 7. Stream Wrappers and Channel Ownership

A resource may be wrapped across multiple layers:

~~~text
FileChannel
   |
   +-- Channels.newInputStream(channel)
          |
          +-- InputStreamReader
                 |
                 +-- BufferedReader
~~~

Closing the outermost wrapper typically closes inner wrappers down the chain; for streams created with `Channels.newInputStream(channel)`, closing the stream closes the channel. Avoid closing the same resource from multiple uncoordinated owners.

Example:

~~~java
import java.nio.charset.StandardCharsets;

try (var reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
~~~

Here `BufferedReader` owns the underlying reader/stream and closes them upon exit. No separate `FileChannel` needs to be opened for the same text read.

If retrieving a channel from a stream via `FileInputStream.getChannel()`, understand their coupled lifecycle: closing either closes the underlying resource, so do not split them into independent owners. Prefer a single owner and a single clear try-with-resources block.

## 8. Avoid Opening One Channel Per Record

A common anti-pattern:

~~~java
for (Path file : files) {
    try (FileChannel channel = FileChannel.open(file, StandardOpenOption.READ)) {
        readOneRecord(channel);
    }
}
~~~

While this pattern does not leak resources when channels close properly, it creates repeated open/close overhead. If a file holds many records, opening one channel and reading multiple records is usually far more efficient:

~~~java
try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
    for (long index = 0; index < recordCount; index++) {
        readRecordAt(channel, index);
    }
}
~~~

If each record resides in its own file, process them sequentially or via a bounded worker pool. Do not keep all channels open at once merely because a list of paths was collected.

Reusing a channel within an operation cuts open/close overhead, though you must watch the channel's current position. When multiple tasks share a channel, use positional reads/writes with explicit offsets or serialize position-dependent operations.

## 9. Can FileChannel Be Used by Multiple Threads?

`FileChannel` is designed to be safe for concurrent access from multiple threads. However, operations that use or alter the channel's current position are serialized per API rules. Positional operations such as `read(buffer, position)` and `write(buffer, position)` leave the channel position untouched and fit independent tasks better.

Important caveats remain:

- A shared `ByteBuffer` is not automatically thread-safe.
- Two writers modifying overlapping byte regions still require locks and protocols.
- One thread closing the channel can cause another thread's active operations to fail.
- File locks carry specific semantics; overlapping locks within the same JVM can throw `OverlappingFileLockException`.
- Thread-safety does not make record updates or multi-file transactions atomic.

If multiple workers need to read different offsets:

1. Open one shared channel if lifetime and ownership are clear.
2. Give each worker its own buffer.
3. Use positional reads with validated offsets.
4. Keep the channel open until all workers finish.
5. If writers exist, use immutable generations or appropriate locks.

For simpler workloads, having each worker open and close a channel inside its task scope can be easier to reason about—just cap worker count to stay within the resource budget.

## 10. Limiting Concurrency with a Semaphore

A semaphore can bound how many channels a group of tasks in the same JVM may open concurrently. Acquire the permit before opening, and release it only after closing the channel.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.Semaphore;

@FunctionalInterface
interface ChannelOperation {
    void apply(FileChannel channel) throws IOException;
}

final class BoundedFileAccess {
    private final Semaphore permits;

    BoundedFileAccess(int maxOpenChannels) {
        if (maxOpenChannels <= 0) {
            throw new IllegalArgumentException(
                    "maxOpenChannels must be positive");
        }
        this.permits = new Semaphore(maxOpenChannels, true);
    }

    void withReadChannel(Path path, ChannelOperation operation)
            throws IOException {
        try {
            permits.acquire();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IOException(
                    "Interrupted while waiting for a file channel", interrupted);
        }

        try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.READ)) {
            operation.apply(channel);
        } finally {
            // Channel has already closed before releasing the permit.
            permits.release();
        }
    }
}
~~~

Benefits:

- Open channels via this helper never exceed `maxOpenChannels`.
- If `FileChannel.open()` fails, the permit is still released.
- If `operation` throws an exception, try-with-resources closes the channel and `finally` releases the permit.
- A fair semaphore can reduce starvation among waiters at the cost of coordination overhead.

Key limitation: this semaphore controls only channels opened through this `BoundedFileAccess` instance within a single JVM. It does not restrict channels opened by other libraries, other instances, or other processes. Across multiple workload types, use a shared resource coordinator or deliberately partition budgets.

Never return the channel from the callback for the caller to retain after the helper exits. That releases the permit while the channel stays open, defeating the limit. If long-lived leases are needed, design a lease object owning both the channel and the permit, with an idempotent `close()` that always releases the permit after closing the channel.

## 11. Limiting Workers and Queues

Semaphores cap open resources; executors cap running tasks. Control both:

~~~text
Input paths
    |
    v
Bounded work queue
    |
    v
Fixed worker pool
    |
    v
Channel permit
    |
    v
Open -> process -> close -> release permit
~~~

Creating one future per file across a million files still consumes heap for a million queued tasks even with only 8 workers. Use producer/consumer execution with a bounded queue or page-sized batches. Each worker pulls one path, opens the channel, processes, closes, and then pulls the next path.

Never use the default `parallelStream()` as a file-bounding mechanism. The common `ForkJoinPool` worker count is not calibrated as an application file-descriptor budget, and blocking I/O can stall the shared pool.

When the queue fills, apply backpressure: block the producer, throttle submission, or reject tasks per policy. Do not accept unbounded work while file resources are saturated.

## 12. Should You Use a Channel Pool?

A channel pool retains a set of open channels for reuse. Pooling helps when the exact same files are accessed repeatedly at high frequency and open/close overhead is demonstrably significant. However, pooling keeps descriptors/handles open longer and introduces extra state management.

Compare before adopting a pool:

| Approach | Advantages | Risks / Costs |
|---|---|---|
| Open/close per task | Clear ownership, simple cleanup, no idle resources held | Open/close overhead at very high frequency. |
| One channel per operation/batch | Short-lived reuse | Requires position and concurrency management. |
| Bounded pool | Reuses channels for hot files | Holds resources, complex eviction, stale handles, harder ownership. |
| One global channel for all files | Unsuitable because a channel binds to one file | Cannot span multiple paths and creates severe contention. |

If using a pool, enforce at minimum:

- Limits on total channels and channels per file.
- Clear lease/borrow-return semantics.
- Closing channels on eviction, shutdown, or errors.
- Never handing an active channel to a second concurrent borrower.
- Explicit behavior when paths are replaced or files deleted.
- Timeouts, idle expiration, and retry rules.
- No uncoordinated sharing of mutable channel positions.
- Ensuring locks and transactions never outlive the lease.

### Stale Handles After File Replacement

On Unix, an open channel can continue pointing to the old file object even after the path is atomically replaced with a new file. Subsequent opens read the new file while pooled channels keep reading the old file. On Windows, sharing/deletion rules differ and replacement may fail while handles remain open.

Pools must therefore bind channels to file identities/generations or invalidate pool entries upon publishing a new generation. Never rely on the path string alone as proof that a channel points to current contents.

With immutable generations, a clean approach is pooling per generation and closing all channels of an old generation once all active leases finish.

## 13. Channel Pools and FileLock

`FileLock` is bound to a channel and managed by the OS/provider. Closing the channel releases associated locks according to channel lifecycle. Therefore:

- Never return a channel to a pool while a transaction still holds a lock.
- Never close a channel from an eviction thread while a borrower holds a lock.
- Never hold locks longer than needed simply because channels sit in a pool.
- Use a dedicated stable lock file if the protocol needs locks independent of replaced data files.
- Pair JVM locks with `FileLock` when multiple threads inside one JVM may request overlapping lock regions.

`FileLock` is typically advisory and relies on all writers/recovery paths honoring it. It does not replace transaction journals, generation publication, or checksums.

## 14. MappedByteBuffer and Channel Lifecycle

Mappings have a lifecycle distinct from channels:

- Closing a `FileChannel` does not guarantee immediate unmapping of a `MappedByteBuffer`.
- Mappings can continue holding address space and references to the backing file.
- On some platforms, live mappings can block deleting or replacing files.
- `MappedByteBuffer` in Java 11 has no portable public `close()`/`unmap()`.

Bounding channel counts therefore does not bound mapping counts. Track mapping counts, total mapped bytes, and reference lifetimes separately. Never create new mappings per record and store them in an unbounded cache.

With immutable generations, readers should pin the generation during operations while garbage collection deletes old generations only after all reader leases clear. Never truncate a mapped file.

## 15. AsynchronousFileChannel and Incomplete Operations

`AsynchronousFileChannel` also holds file resources while open. Never close the channel immediately after submitting I/O if operations still need to complete.

Lifecycle pattern:

1. Open the asynchronous channel.
2. Submit read/write operations.
3. Track the `Future` or completion handler.
4. Await completion or handle cancellation per policy.
5. Close the channel only after operations finish or are handled under close semantics.

Closing prematurely can fail pending operations with `AsynchronousCloseException`. Cancellation does not guarantee immediate disappearance of effects; handle callbacks/futures and release buffers/permits cleanly.

Never acquire a permit for an async task and release it immediately upon submission. Permits must span the real lifetime of the channel/operation, or pools must hold leases until completion.

## 16. Cancellation, Timeouts, and Shutdown

When tasks time out or the application shuts down:

- Stop accepting new tasks.
- Signal queues so producers stop pushing indefinitely.
- Wait a bounded period for active workers to finish.
- Cancel pending tasks per policy.
- Close service-owned channels once workers are no longer using them.
- Handle outstanding async operations.
- Release permits exactly once.
- Report channels that fail to close or workers that fail to stop.

Do not let shutdown hooks close channels actively used by workers unless a cancellation protocol exists. Closing an active channel causes in-flight I/O to fail. A coordinator should own lifecycles and close resources only after borrowers return leases or a shutdown deadline triggers forced cleanup.

## 17. Handling File Open and Close Errors

Not every `IOException` indicates descriptor exhaustion. Classify by root cause:

| Symptom | Likely Cause | Action |
|---|---|---|
| `Too many open files` / `EMFILE` | Process descriptor exhaustion | Check for leaks, lower concurrency, raise limit per policy. |
| `ENFILE` | System-wide file table exhausted | Inspect host-wide load and peer services; alert operations. |
| `AccessDeniedException` | Permissions or sharing restriction | Check ACLs, owner, file sharing, and file state. |
| `NoSuchFileException` | Path no longer exists | Check races, generations, and manifests. |
| `FileSystemException` | Filesystem/provider-specific failure | Log reason, relative path, and native cause if available. |
| Error during `close` | Cleanup or flush failed | Record failure; do not ignore just because the main operation succeeded. |

When opening fails due to resource exhaustion, never spin in a hot retry loop. Rapid retries add load and log noise. Slow down, apply bounded backoff, reject/queue work, and alert when usage approaches thresholds.

Do not attempt to raise OS limits programmatically from within the application. That belongs in service/container/host configuration and often requires privileges. Applications should constrain concurrency within configured budgets.

## 18. Observing Channel and File-Handle Counts

Monitor at minimum:

- Currently open application-managed channels.
- Active borrowed leases and remaining available permits.
- Successful and failed open/close counts.
- Resource exhaustion error counts.
- Permit wait times and queue depth.
- Channels open longer than expected thresholds.
- Mapping counts and total mapped bytes if memory mapping is used.
- OS-level process file descriptor/handle counts.

Application channel counts do not equal total process descriptors: libraries, sockets, logs, and runtimes open resources too. Compare application metrics against OS metrics to detect discrepancies.

### Linux/Unix Tools

Depending on the environment:

~~~bash
ulimit -n
ls /proc/<pid>/fd | wc -l
lsof -p <pid>
~~~

`ulimit -n` in an interactive shell may differ from the running service's limit; inspect service/container configs and live process limits. `/proc/<pid>/fd` is Linux-specific and may restrict permissions. `lsof` may not be pre-installed.

### Windows Tools

- Process Explorer inspects process handles.
- Sysinternals `handle.exe` queries handles by process or filename.
- Performance Monitor and operational tooling track handle counts.

Handle counts span many kernel object types, not just files. Cross-check handle names and types when investigating.

## 19. Detecting Resource Leaks

Warning signs:

- Open handle counts climb steadily over time under steady load.
- Borrowed channels exceed active running tasks.
- Every import/backup run raises the baseline descriptor count.
- Old files cannot be deleted or replaced due to open handles.
- New tasks begin failing after running for an extended period.
- Shutdown takes excessive time or leaves unclosed channels.

Investigation steps:

1. Log resource ID/relative path on open.
2. Record open timestamp and owner/task ID.
3. Record close timestamp or why close was skipped.
4. Compare app counters against OS handle listings.
5. Audit exception and cancellation paths that bypass cleanup.
6. Check for unclosed lazy streams.
7. Check for non-evicted pool entries.
8. Check mappings or async operations with independent lifecycles.

In production, avoid logging every open/close at high volume. Use sampling, counters, histograms, and alerts on long-lived resources. Never log sensitive payload data.

## 20. Batch Processing to Reduce Channel Churn

When scanning millions of files:

- Traverse directories with `Files.walk` or `DirectoryStream` inside closed scopes.
- Process one file or a small batch at a time.
- Open channels inside workers, read required metadata, and close promptly.
- Use bounded queues and worker pools.
- Avoid collecting all channels in a list.
- Avoid creating one future per file when counts are unbounded.
- Separate budgets for scans, backups, and latency-sensitive requests if needed.

For many records inside one file, keep one channel open for the batch instead of reopening per record. For many tiny files, opening/closing one by one can make sense because holding every channel open provides no value if they are not accessed concurrently.

## 21. Optimizing Open/Close While Respecting Limits

Strategies:

### Short-Scoped Reuse

Open one channel per request or batch, perform all related operations, and close it. This usually balances overhead and clear ownership well.

### Bounded Channel Pool

Use only when benchmarks prove open/close is a bottleneck. Bound the pool and manage leases, eviction, file replacement, and shutdown.

### Positional I/O

Use `read(buffer, position)`/`write(buffer, position)` so multiple workers access independent offsets without contending on channel position. Each worker keeps its own buffer.

### Sequential Scans

For sequential reads, one channel and a reusable buffer usually suffice. Do not map or reopen per record without measurable benefit.

### Cache Metadata, Not Unbounded Channels

Caching offsets, record IDs, or metadata can reduce file opens. Channel caches hold native resources and require strict budgets and eviction.

## 22. Example: Reading Many Files with a Bounded Worker Pool

This snippet illustrates a producer traversing paths and a fixed-size executor. Each worker opens and closes channels within its task:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.ThreadPoolExecutor;

void scanFiles(Iterable<Path> files) throws IOException {
    int workers = 8;
    ExecutorService executor = new ThreadPoolExecutor(
            workers, workers, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(256),
            new ThreadPoolExecutor.CallerRunsPolicy());

    try {
        for (Path path : files) {
            executor.execute(() -> {
                try (FileChannel channel = FileChannel.open(
                        path, StandardOpenOption.READ)) {
                    inspect(channel);
                } catch (IOException failure) {
                    reportFailure(path, failure);
                }
            });
        }
    } finally {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(60, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                    throw new IOException("File workers did not stop after cancellation");
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
            throw new IOException("Interrupted while stopping file workers",
                    interrupted);
        }
    }
}
~~~

This example caps workers and queues at 256 tasks; when full, `CallerRunsPolicy` executes the task on the producer thread to apply backpressure. By contrast, `Executors.newFixedThreadPool` uses an unbounded queue, making it unsuitable for submitting millions of file tasks. Production code must also define shutdown timeouts, cancellation handling, and per-file error reporting.

Choose worker counts based on channel budgets and I/O profiles. If each task opens two or three channels simultaneously, base worker limits on maximum concurrent channels per task, not thread count alone.

## 23. Testing Limits and Lifecycles

Tests should prove channels close on every exit path:

1. Successful read; open count returns to baseline.
2. Missing file; permit is released after open fails.
3. Operation throws exception; channel closes and permit is released.
4. Thread interrupted while waiting for permit; interrupt flag is preserved.
5. Full queue; producer receives backpressure or rejection per policy.
6. Worker cancelled; channel closes when task finishes per protocol.
7. `DirectoryStream`/`Files.walk` throws exception; stream closes properly.
8. `Files.lines` terminates early; stream closes properly.
9. Shutdown with queued tasks; no leaked channels remain.
10. Pool eviction; channel closes only after all borrowers finish.
11. File atomically replaced; pool never hands out stale channels for new generations.
12. Peak open channels never exceed budget under concurrent load.

In integration tests, run repeated workloads and inspect OS descriptor/handle counts before, during, and after. Never exhaust resources on shared or production hosts; to test exhaustion, use an isolated process/container with low limits and test data.

## 24. Review Checklist

When reviewing file-opening code, ask:

- Where is the channel/stream opened?
- Who owns it and who closes it?
- Do all return, exception, and cancellation paths close it?
- Are there unclosed lazy streams or directory streams?
- Are channels opened unnecessarily inside loops?
- Are unbounded tasks or futures created?
- Are concurrent channels bounded with headroom?
- Are channels shared across threads; if so, how are buffers, positions, and locks managed?
- Can channels be closed while async operations or borrowers are active?
- Are mappings confused with channel lifecycles?
- Are pools bounded with leases and invalidation on file replacement?
- Are resource usage metrics and alerts in place?

## 25. Common Mistakes

### Relying on Garbage Collection to Close Channels

Cleanup timing is non-deterministic. Use try-with-resources or explicit ownership/leases.

### Closing Streams Too Late or Not at All

`Files.list`, `walk`, and `lines` hold resources. Close streams immediately after terminal operations.

### Returning a Channel After Releasing Its Permit

The channel stays open while the semaphore allows opening more. Never let channels escape managed scopes unless transferring both channel and permit inside a lease.

### Using parallelStream for Millions of Files

Concurrency and queues are decoupled from descriptor budgets. Use bounded worker pools and queues.

### Holding Channels in Unbounded Caches

The cache becomes a resource leak. Use bounded pools with closing eviction.

### Sharing Channels with Mutable Positions Across Workers

Operations contend over file positions. Use positional I/O, per-worker buffers, and locks on writes.

### Closing Channels Before Async Tasks Complete

Operations fail or callbacks remain incomplete. Tie channel lifecycle to completion.

### Counting Only Application Channels

Sockets, logs, and libraries also consume handles. Cross-check application metrics with OS metrics.

### Tight-Loop Retries Under Exhaustion

Immediate reopening fails to fix the root cause. Apply backoff, backpressure, reduce concurrency, and investigate leaks.

## 26. Implementation Workflow

1. Measure process resource limits in the deployment environment.
2. Measure baseline and peak descriptor/handle counts under workload.
3. Reserve budget for logs, sockets, libraries, background tasks, and headroom.
4. Assign ownership for every `FileChannel`, stream, and directory stream.
5. Apply try-with-resources at the right scope; close lazy streams after terminal operations.
6. Cut repeated open/close churn via batching or short-scoped reuse.
7. Bound concurrency with fixed worker pools, bounded queues, and semaphores.
8. Introduce channel pooling only when backed by measurements and complete with leases/eviction/invalidation.
9. Coordinate channels, locks, async operations, and mappings per their distinct lifecycles.
10. Emit open/close/failure/lease/queue metrics and alert near limits.
11. Test exceptions, cancellations, shutdowns, file replacements, and resource limits.
12. Verify handle counts return to baseline after workloads finish.

## Hands-On Exercise

Write a Java program that scans a data directory containing several thousand files. Use `Files.walk` inside try-with-resources and process each file with `FileChannel` inside try-with-resources. Measure scan time and peak open channels. Then implement a version using a fixed worker pool and bounded queue, ensuring concurrent open channels never exceed the configured budget.

Next, implement `BoundedFileAccess` using a `Semaphore`. Test cases where `FileChannel.open` fails, the operation throws an exception, and the waiting thread is interrupted. In all cases, the permit must be released exactly once and the channel must close before releasing the permit. Prevent callbacks from leaking channels outside the helper.

Finally, intentionally build a leaky version by omitting `close` on `Files.list` or `FileChannel`, run it inside a test process with a low resource limit, and observe the failure. Fix ownership, compare OS handle counts before and after, and write a report covering baseline, peak, headroom, and safe concurrency. Replace a file while an older channel remains open to observe OS/filesystem differences and determine how pool entries should be invalidated.
