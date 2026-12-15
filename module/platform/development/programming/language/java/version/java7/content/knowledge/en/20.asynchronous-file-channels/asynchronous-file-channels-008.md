# Asynchronous File Channels in Java: Managing the Executor Alongside Channel Lifecycle

## 1. Why Must Executor and Channel Lifecycles Be Managed Together?

`AsynchronousFileChannel` is an NIO.2 API introduced in Java 7 and **still applicable in Java 17+**. It accepts read/write requests at specified positions in a file and returns results via `Future<Integer>` or `CompletionHandler<Integer,A>`. The channel is associated with a thread pool used for processing I/O events and dispatching completion callbacks.

When an application supplies its own `ExecutorService` to the channel, the questions are not just "how many bytes were read?" but also:

- Who **owns** the executor and has authority to shut it down?
- Can one pool be shared across multiple file channels?
- When can a channel be closed without breaking pending tasks?
- Can the pool be shut down while a channel is still open?
- When an operation times out or is cancelled, is the buffer safe to reuse yet?
- If opening a second channel fails, how are the first channel and pool cleaned up?
- How does `shutdown` differ from `shutdownNow` and `awaitTermination`?

**Most important rule:** Java SE 17 documentation for `AsynchronousFileChannel.open(Path, Set, ExecutorService, ...)` explicitly states: **shutting down the executor while a channel is still open leads to unspecified behavior**. Therefore, with an application-owned pool, the standard flow is:

```text
Create ExecutorService
      |
Open AsynchronousFileChannels sharing the pool
      |
Submit bounded I/O, collect results/exceptions
      |
Stop accepting new work; drain/abort per policy
      |
Close ALL channels still using the pool
      |
executor.shutdown()
      |
executor.awaitTermination(...)
      |
Verify, report status, and clean up
```

`channel.close()` and `executor.shutdown()` **are not a single operation**. Never let one small channel's callback shut down a pool shared across the service.

## 2. Opening a Channel With and Without a Passed Executor

### 2.1. Using the default thread pool

```java
import java.nio.channels.AsynchronousFileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path source = Path.of("source.bin");

try (AsynchronousFileChannel channel =
        AsynchronousFileChannel.open(
                source, StandardOpenOption.READ)) {
    // Receive Future or CompletionHandler and process completion.
}
```

This is an **illustrative in-method snippet** with `throws IOException`. `open(Path, OpenOption...)` uses the runtime/provider's default pool; this pool **may be shared**. The caller is only responsible for closing its own channel; **never shut down the default pool**.

### 2.2. Using an application-created executor

```java
import java.nio.channels.AsynchronousFileChannel;
import java.nio.file.*;
import java.util.Set;
import java.util.concurrent.*;

ExecutorService pool = Executors.newFixedThreadPool(3);

try {
    try (AsynchronousFileChannel channel =
            AsynchronousFileChannel.open(
                    source, Set.of(StandardOpenOption.READ), pool)) {
        // Submit and wait for logical I/O tasks requiring completion.
    } // Close channel first.
} finally {
    pool.shutdown();
    if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
        pool.shutdownNow();
    }
}
```

**This snippet illustrates ownership ordering**, without complete handling for `InterruptedException` or a second `awaitTermination` after `shutdownNow`. The standalone Java 17+ example in Section 9 includes full core cleanup handling.

Signature with executor:

```java
AsynchronousFileChannel.open(
        Path file,
        Set<? extends OpenOption> options,
        ExecutorService executor,
        FileAttribute<?>... attrs);
```

- `file`: path to a real file.
- `options`: e.g., `READ`, `WRITE`, `CREATE_NEW`, `CREATE`, `TRUNCATE_EXISTING`.
- `executor`: pool bound to the channel; `null` selects the default pool per contract.
- `attrs`: optional attributes when creating a file if supported by provider.

`CREATE_NEW` avoids overwriting existing files; `TRUNCATE_EXISTING` can erase old contents. Choose appropriately for the business logic.

### 2.3. Who shuts down?

| Case | Pool Owner | Shutdown Responsibility |
| --- | --- | --- |
| `open(path, READ)` | Runtime/provider | Caller **must not** shut down default pool |
| `open(path, opts, ownPool)` | Job/service that created pool | Shut down after channels are closed |
| Two channels sharing `ownPool` | Scope enclosing both | Do not shut down while either channel remains open |
| Pool dependency-injected from parent service | Parent service | Component closes only channels it owns |

Do not put a shared resource into the `finally` block of a small component if that component does not own the pool.

## 3. Executor Requirements per Oracle Java SE 17

### 3.1. Minimum configuration

`AsynchronousFileChannel.open` documentation notes the executor must support tasks the provider uses for I/O events and completion handlers; task specifics are implementation-specific. At minimum, it **should support an unbounded work queue** and **must not run tasks directly on the caller thread of `execute`**.

`Executors.newFixedThreadPool(3)` is a convenient illustrative choice: fixed worker threads, unbounded queue. Conversely:

- An executor with a **bounded queue + rejection** may reject tasks the provider must submit.
- `CallerRunsPolicy` can run internal tasks directly on the caller thread, violating the API's warning.
- An `ExecutorService` implementation that executes tasks immediately inside `execute` is not necessarily suitable.

Do not wrap the provider's executor just to add metrics or throttling while violating these constraints.

### 3.2. Why an unbounded queue does not mean unlimited requests can be submitted

`newFixedThreadPool(3)` only bounds worker threads; the application could still allocate hundreds of thousands of pending `ByteBuffer`s and `CompletableFuture`s, causing memory exhaustion or backlog. Limits belong at the **dispatcher layer**:

```java
Semaphore permits = new Semaphore(8);

for (Chunk chunk : chunks) {
    permits.acquire(); // Coordinate on a thread outside the I/O pool.
    CompletableFuture<Result> f = submitAsync(chunk);

    f.whenComplete((value, error) -> {
        // Release only after logical I/O genuinely completes.
        permits.release();
    });
}
```

This is **pseudocode**: `Chunk`, `Result`, and `submitAsync` are application-defined. If `submitAsync` throws immediately, release the permit in the error path. If the wrapper future times out while underlying I/O is still running, do not release buffer/permit based solely on that timeout.

**Two separate layers:** the executor needs a queue meeting API requirements; the application needs a bounded number of in-flight logical requests and total buffer bytes.

### 3.3. Pool size, callback latency, and actual I/O capacity

Completion handlers run on a thread from the pool associated with the channel. When an operation completes immediately and the caller is already a thread of the pool, the handler may be invoked directly.

Do not run long parsing/compression/blocking network calls inside handlers; they can occupy workers the provider needs to dispatch other completions. Offload heavy work to a separate business executor. Do not assume asynchronous APIs always map to native non-blocking OS I/O; the provider may use threads for I/O.

Choose pool size by measuring throughput, latency, request counts, and storage characteristics; no single size is "always optimal" for every workload.

### 3.4. Distinguishing `AsynchronousChannelGroup`

`AsynchronousChannelGroup` is normally associated with asynchronous socket channels. `AsynchronousFileChannel.open(Path,Set,ExecutorService,...)` takes **`ExecutorService`** directly, not `AsynchronousChannelGroup`. Do not confuse socket groups and `group.shutdown` lifecycles with file channel management.

## 4. Lifecycle When Multiple Channels Share One Pool

Suppose source and output share a pool:

```text
FileIoService — owner
    |
    +--> ExecutorService pool
    |
    +--> Channel A: source.bin (read)
    |
    +--> Channel B: output.bin (write)
```

If channel B finishes before A, B can be closed, yet **the pool must stay alive** for A. Only the scope owning both A and B decides to shut down once both channels are closed.

Snippet clarifying ownership:

```java
ExecutorService pool = Executors.newFixedThreadPool(3);

try {
    try (AsynchronousFileChannel input =
            AsynchronousFileChannel.open(
                    source,
                    Set.of(StandardOpenOption.READ),
                    pool)) {

        try (AsynchronousFileChannel output =
                AsynchronousFileChannel.open(
                    destination,
                    Set.of(StandardOpenOption.WRITE,
                            StandardOpenOption.CREATE_NEW),
                    pool)) {

            // Wait for all required reads/writes to complete.
        }
    }
} finally {
    pool.shutdown();
}
```

This is an **illustration**, not a full pipeline with short-I/O handling and graceful waiting. If opening `output` fails, `try(input)` still closes `input` before `finally` runs, avoiding leaking the first channel.

If the pool is provided by a parent service to multiple jobs, those jobs **must not shut down the pool when finishing their own work**; the parent owner must stop accepting jobs, drain, close all associated channels, and then shut down.

## 5. `close`, `shutdown`, `shutdownNow`, and `awaitTermination`

| Method | Target | Meaning | Not Guaranteed |
| --- | --- | --- | --- |
| `channel.close()` | Channel | Closes file channel; outstanding operations may complete with `AsynchronousCloseException` | Complete file written |
| `pool.shutdown()` | Executor | Rejects new tasks, allows already-submitted tasks to continue | Already terminated |
| `pool.shutdownNow()` | Executor | Best-effort attempt to stop/interrupt tasks | Stopping all tasks immediately |
| `pool.awaitTermination(timeout,unit)` | Executor | Waits for termination/timeout/interrupt | Exact byte output |
| `Future.get()` | I/O operation | Waits for one operation's result | Turning partial read into full read |
| `CompletableFuture.allOf` | Logical futures | Waits for specified futures | Logical completion correctness |
| `channel.force(false)` | File channel | Requests data flush per storage contract | Multi-write atomic transaction |

### 5.1. Order of closing channels when successful output is required

`AsynchronousFileChannel.close` can be called while I/O is pending; Java API specifies outstanding asynchronous operations complete with `AsynchronousCloseException` upon channel close. Thus, when a complete file is needed:

1. Stop submitting new requests.
2. Wait for full bytes or errors/EOF for logical requests.
3. Verify completions and data; call `force` if durability is needed.
4. Close channels.
5. Shut down the pool **afterward**.

In an abort path, closing channels can cause pending operations to terminate with errors; partially written files may still exist. Never publish such data as successful.

### 5.2. `shutdown()` does not wait for the pool to finish

`pool.isShutdown()` only indicates the pool received a shutdown request. `awaitTermination` is needed to wait for termination; `pool.isTerminated()` is the final state check.

### 5.3. `shutdownNow()` is not rollback

`shutdownNow()` only attempts to interrupt/discard unstarted tasks; it does not guarantee in-progress I/O is reverted. If storage has already written some bytes, they may remain. Do not use `shutdownNow()` as a substitute for file staging and I/O error handling.

### 5.4. Pattern for shutting down the executor after all channels are closed

```java
static void closeOwnedPool(ExecutorService pool)
        throws InterruptedException {

    pool.shutdown();

    try {
        if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
            pool.shutdownNow();

            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Executor did not terminate");
            }
        }
    } catch (InterruptedException interrupted) {
        pool.shutdownNow();
        Thread.currentThread().interrupt();
        throw interrupted;
    }
}
```

This is an illustrative helper requiring imports `ExecutorService`/`TimeUnit` and must be called **only after associated channels are closed**. The 5-second timeout is not a mandatory standard; use a suitable configurable value.

## 6. CompletionHandler and Future Constrain Channel Closing

### 6.1. One completion is not necessarily a finished logical task

`read`/`write` can return fewer bytes than `ByteBuffer.remaining()`. If a logical task needs 4 bytes, a callback receiving 2 bytes must continue processing the remaining two bytes before completing the logical future.

Conceptual example:

```java
channel.read(buffer, fileOffset, task,
        new CompletionHandler<Integer, Task>() {
            @Override
            public void completed(Integer n, Task t) {
                // Handle n, submit remainder if buffer.hasRemaining().
            }
            @Override
            public void failed(Throwable error, Task t) {
                // Complete future exceptionally.
            }
        });
```

This is illustrative code; `Task` and variables must be defined. Never omit the `failed` branch, or callers can wait forever on an uncompleted `CompletableFuture`.

### 6.2. `ByteBuffer` must not be reused while pending

```java
ByteBuffer shared = ByteBuffer.allocate(4096);
channel.read(shared, 0);
shared.clear(); // Wrong: I/O may still be using buffer.
channel.read(shared, 4096); // Wrong: two requests contend on buffer.
```

Only `flip/clear` or return a buffer to a pool once underlying I/O is known to be complete and nothing else uses that memory. `ByteBuffer.duplicate()`/`slice()` share storage; they are not independent byte copies.

### 6.3. `Future.get` timeout does not mean underlying I/O has stopped

`future.get(5, TimeUnit.SECONDS)` can throw `TimeoutException`, yet the operation may still be running. `CompletableFuture.orTimeout` also only changes wrapper state on deadline, without stopping provider I/O.

Do not automatically reuse buffers or shut down the pool solely because a wrapper timed out. An explicit cancellation/quiescence policy is required.

### 6.4. Do not block inside completion callbacks

Completion handlers run on threads from the channel's pool. If a callback calls `Future.get()` waiting on another task that also needs that pool to finish, starvation/deadlock can occur. Callbacks should record count/error, submit any remainder, complete futures, and keep heavy business work on a separate executor.

## 7. From RUNNING to TERMINATED

A service can use a state machine:

```text
STARTING -- create executor, open channels, verify permissions
   |
RUNNING  -- submit bounded I/O, track futures/errors
   |
STOPPING -- reject new requests
   |
DRAINING -- wait/abort I/O per policy
   |
CLOSING  -- close all associated channels
   |
SHUTDOWN -- pool.shutdown/awaitTermination
   |
TERMINATED
```

Failure scenarios:

- **Open error:** clean up already-opened channels; shut down pool if owned by this job.
- **I/O error:** fail logical future, do not publish bad output; apply bounded retry/abort.
- **EOF or short write:** handle by actual byte count, never assume one completion equals a full chunk.
- **Timeout:** do not reuse buffer early; track whether underlying operation is still pending.
- **Interrupted dispatcher:** clean up, propagate, and typically restore the interrupt flag.
- **Shutdown timeout:** best-effort `shutdownNow`, wait again, and report incomplete if still not terminated.
- **Hard crash:** `finally` is not guaranteed to run; critical data requires staging/recovery.

### 7.1. `force(false)` does not make multiple writes atomic

Only after writes complete and before closing can `channel.force(false)` be called to request flushing content per contract. It is not an atomic transaction across multiple file offsets. When replacing a critical file, create staging, verify bytes/checksum, and publish via the filesystem's atomic move capabilities.

### 7.2. Multiple writes must define non-overlapping regions

Example:

```text
Write offset 0:  WXYZ  → [0,4)
Write offset 4:  1234  → [4,8)
Write offset 8:  mnop  → [8,12)
Result: WXYZ1234mnop
```

If writing overlaps the same byte range, completion order is not guaranteed; contents can depend on I/O scheduling. Partition file regions or use explicit synchronization/locking.

## 8. Tested Standalone Java 17+ Example

The program creates its own temporary workspace so it never touches user data. It:

1. Creates source file `ABCDEFGHIJKL`.
2. Creates a custom three-thread pool named `owned-file-io-N`.
3. Opens two `AsynchronousFileChannel`s sharing the pool, one for reading and one for writing.
4. Submits three 4-byte reads at offsets `0,4,8`; joins `ABCD|EFGH|IJKL`.
5. Submits three writes `WXYZ`, `1234`, `mnop` into disjoint regions; handles partial writes and awaits all completions.
6. Verifies callbacks belong to the custom executor.
7. Calls `target.force(false)` after writes complete; closes `target`/`input` before shutting down the pool.
8. Calls `shutdown`/`awaitTermination` and verifies `isTerminated`.
9. Reads back output `WXYZ1234mnop`; opens another channel using the default pool and reads `ABCD`.
10. Cleans up only the temporary workspace owned by the program.

**Save file `AsyncChannelExecutorLifecycleDemo.java`:**

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.channels.CompletionHandler;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class AsyncChannelExecutorLifecycleDemo {
    static void check(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    static void markThread(AtomicBoolean valid) {
        if (!Thread.currentThread().getName()
                .startsWith("owned-file-io-")) {
            valid.set(false);
        }
    }

    static CompletableFuture<String> readExactly(
            AsynchronousFileChannel channel, long base, int length,
            AtomicBoolean correctExecutor) {
        ByteBuffer buffer = ByteBuffer.allocate(length);
        CompletableFuture<String> done = new CompletableFuture<>();
        CompletionHandler<Integer, Void> handler =
                new CompletionHandler<Integer, Void>() {
                    @Override public void completed(Integer count, Void none) {
                        markThread(correctExecutor);
                        if (count == null || count < 0) {
                            done.completeExceptionally(
                                    new EOFException("Unexpected EOF"));
                            return;
                        }
                        if (count == 0) {
                            done.completeExceptionally(
                                    new IOException("Read made no progress"));
                            return;
                        }
                        if (buffer.hasRemaining()) {
                            try {
                                channel.read(buffer, base + buffer.position(),
                                        null, this);
                            } catch (RuntimeException ex) {
                                done.completeExceptionally(ex);
                            }
                        } else {
                            buffer.flip();
                            byte[] data = new byte[buffer.remaining()];
                            buffer.get(data);
                            done.complete(new String(
                                    data, StandardCharsets.US_ASCII));
                        }
                    }
                    @Override public void failed(Throwable error, Void none) {
                        markThread(correctExecutor);
                        done.completeExceptionally(error);
                    }
                };
        try {
            channel.read(buffer, base, null, handler);
        } catch (RuntimeException ex) {
            done.completeExceptionally(ex);
        }
        return done;
    }

    static CompletableFuture<Void> writeExactly(
            AsynchronousFileChannel channel, long base, String text,
            AtomicBoolean correctExecutor) {
        ByteBuffer buffer = ByteBuffer.wrap(
                text.getBytes(StandardCharsets.US_ASCII));
        CompletableFuture<Void> done = new CompletableFuture<>();
        CompletionHandler<Integer, Void> handler =
                new CompletionHandler<Integer, Void>() {
                    @Override public void completed(Integer count, Void none) {
                        markThread(correctExecutor);
                        if (count == null || count <= 0) {
                            done.completeExceptionally(
                                    new IOException("Write made no progress"));
                            return;
                        }
                        if (buffer.hasRemaining()) {
                            try {
                                channel.write(buffer, base + buffer.position(),
                                        null, this);
                            } catch (RuntimeException ex) {
                                done.completeExceptionally(ex);
                            }
                        } else {
                            done.complete(null);
                        }
                    }
                    @Override public void failed(Throwable error, Void none) {
                        markThread(correctExecutor);
                        done.completeExceptionally(error);
                    }
                };
        try {
            channel.write(buffer, base, null, handler);
        } catch (RuntimeException ex) {
            done.completeExceptionally(ex);
        }
        return done;
    }

    static String defaultPoolRead(Path file) throws Exception {
        try (AsynchronousFileChannel channel =
                AsynchronousFileChannel.open(file, StandardOpenOption.READ)) {
            ByteBuffer buffer = ByteBuffer.allocate(4);
            while (buffer.hasRemaining()) {
                Future<Integer> future =
                        channel.read(buffer, buffer.position());
                int n = future.get(5, TimeUnit.SECONDS);
                if (n < 0) throw new EOFException("Default pool read EOF");
                if (n == 0) throw new IOException("No read progress");
            }
            buffer.flip();
            return StandardCharsets.US_ASCII.decode(buffer).toString();
        }
    }

    static void deleteTree(Path root) throws IOException {
        Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
            @Override public FileVisitResult visitFile(
                    Path file, BasicFileAttributes attrs) throws IOException {
                Files.delete(file);
                return FileVisitResult.CONTINUE;
            }
            @Override public FileVisitResult postVisitDirectory(
                    Path directory, IOException error) throws IOException {
                if (error != null) throw error;
                Files.delete(directory);
                return FileVisitResult.CONTINUE;
            }
        });
    }

    public static void main(String[] args) throws Exception {
        Path work = Files.createTempDirectory("owned-async-channel-");
        try {
            Path source = work.resolve("source.bin");
            Path output = work.resolve("output.bin");
            Files.writeString(
                    source, "ABCDEFGHIJKL", StandardCharsets.US_ASCII);

            AtomicInteger threadNumber = new AtomicInteger();
            ExecutorService ownedPool = Executors.newFixedThreadPool(
                    3, task -> new Thread(
                            task, "owned-file-io-" +
                                    threadNumber.incrementAndGet()));
            AtomicBoolean onOwnedExecutor = new AtomicBoolean(true);
            boolean channelsClosed;

            try {
                AsynchronousFileChannel input =
                        AsynchronousFileChannel.open(
                                source, Set.of(StandardOpenOption.READ),
                                ownedPool);
                boolean outputClosed = false;

                try (input) {
                    AsynchronousFileChannel target =
                            AsynchronousFileChannel.open(
                                    output,
                                    Set.of(StandardOpenOption.WRITE,
                                            StandardOpenOption.CREATE_NEW),
                                    ownedPool);
                    try (target) {
                        List<CompletableFuture<String>> reads = List.of(
                                readExactly(input, 0, 4, onOwnedExecutor),
                                readExactly(input, 4, 4, onOwnedExecutor),
                                readExactly(input, 8, 4, onOwnedExecutor));
                        CompletableFuture.allOf(reads.toArray(
                                new CompletableFuture<?>[0]))
                                .get(10, TimeUnit.SECONDS);
                        String blocks = String.join("|",
                                reads.stream().map(
                                        CompletableFuture::join).toList());
                        System.out.println("read.blocks=" + blocks);
                        check(blocks.equals("ABCD|EFGH|IJKL"),
                                "Wrong read result");

                        List<CompletableFuture<Void>> writes = List.of(
                                writeExactly(target, 0, "WXYZ",
                                        onOwnedExecutor),
                                writeExactly(target, 4, "1234",
                                        onOwnedExecutor),
                                writeExactly(target, 8, "mnop",
                                        onOwnedExecutor));
                        CompletableFuture.allOf(writes.toArray(
                                new CompletableFuture<?>[0]))
                                .get(10, TimeUnit.SECONDS);
                        target.force(false);
                        check(input.isOpen() && target.isOpen(),
                                "Unexpected early close");
                    }
                    outputClosed = !target.isOpen();
                }
                channelsClosed = !input.isOpen() && outputClosed;
                System.out.println(
                        "handlers.ownedExecutor=" +
                                onOwnedExecutor.get());
                System.out.println(
                        "channels.closedBeforePoolShutdown=" + channelsClosed);
                check(channelsClosed && onOwnedExecutor.get(),
                        "Resource ownership");
            } finally {
                ownedPool.shutdown();
                try {
                    if (!ownedPool.awaitTermination(5, TimeUnit.SECONDS)) {
                        ownedPool.shutdownNow();
                        if (!ownedPool.awaitTermination(
                                5, TimeUnit.SECONDS)) {
                            throw new IOException("Pool did not terminate");
                        }
                    }
                } catch (InterruptedException error) {
                    ownedPool.shutdownNow();
                    Thread.currentThread().interrupt();
                    throw error;
                }
            }

            System.out.println("executor.shutdown=" + ownedPool.isShutdown());
            System.out.println("executor.terminated=" +
                    ownedPool.isTerminated());

            String actual = Files.readString(
                    output, StandardCharsets.US_ASCII);
            System.out.println("write.result=" + actual);

            String fromDefault = defaultPoolRead(source);
            System.out.println("defaultPool.read=" + fromDefault);

            check(ownedPool.isShutdown()
                    && ownedPool.isTerminated()
                    && actual.equals("WXYZ1234mnop")
                    && fromDefault.equals("ABCD"),
                    "Final checks");
            System.out.println("checks=PASS");
        } finally {
            deleteTree(work);
        }
        System.out.println("workspace.cleaned=" +
                !Files.exists(work));
    }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 AsyncChannelExecutorLifecycleDemo.java
java AsyncChannelExecutorLifecycleDemo
```

**Actually verified stdout on JDK 17+:**

```text
read.blocks=ABCD|EFGH|IJKL
handlers.ownedExecutor=true
channels.closedBeforePoolShutdown=true
executor.shutdown=true
executor.terminated=true
write.result=WXYZ1234mnop
defaultPool.read=ABCD
checks=PASS
workspace.cleaned=true
```

### 8.1. Explaining the output

- `read.blocks=ABCD|EFGH|IJKL`: three source blocks read at right offsets; results joined by index order instead of callback order.
- `handlers.ownedExecutor=true`: in the test run, handlers ran on threads named by the custom pool's `ThreadFactory`.
- `channels.closedBeforePoolShutdown=true`: both read and write channels closed before reaching the `finally` block shutting down the pool.
- `executor.shutdown=true`: shutdown command issued.
- `executor.terminated=true`: `awaitTermination` confirmed the pool genuinely terminated.
- `write.result=WXYZ1234mnop`: target file has the exact 12 bytes after writes completed and channels closed.
- `defaultPool.read=ABCD`: another channel used the default pool; the program only closed that channel, never shutting down the default executor.
- `checks=PASS`: assertions checking resource ownership and contents passed.
- `workspace.cleaned=true`: only the program-owned temporary workspace was deleted.

### 8.2. Example limitations

The program does not simulate provider failures, mid-flight I/O cancellation, or thousands of concurrent requests. It treats a 0-byte completion as a no-progress error rather than busy-looping. The 5- and 10-second timeouts are solely for small test bounds, not mandatory configurations.

`force(false)` requests flushing content to storage yet does not turn a group of writes into an atomic transaction. In production, define appropriate durability and publish/recovery policies.

## 9. Shutdown Pattern for Real Services

A service can use these states:

```text
STARTING
   |
RUNNING: accept bounded I/O
   |
STOPPING: stop accepting new requests
   |
DRAINING: wait/abort logical operations
   |
CLOSING: close all associated channels
   |
SHUTDOWN: pool.shutdown(), awaitTermination()
   |
TERMINATED
```

**Graceful shutdown:** stop accepting new jobs, wait for all required operations to complete or explicitly fail, verify bytes, close channels, then shut down the pool and wait for termination.

**Abort:** close channels, handle `AsynchronousCloseException` and partial output; only after channels close do you shut down the pool; never report output as successful just because threads stopped.

**Interrupted dispatcher:** clean up in the owner scope, typically restore the interrupt flag via `Thread.currentThread().interrupt()`, avoiding swallowing the signal and looping indefinitely.

**Initialization failure:** when opening the output channel fails, the `try(input)` scope must close `input`; `finally` shuts down the job-created pool. Do not let a secondary cleanup exception mask the primary error without proper logging/suppressed tracking.

## 10. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `pool.shutdown` while channel is open | Unspecified behavior | Close all associated channels first |
| Forgetting to shut down custom pool | Thread leak | Owner shuts down and calls `awaitTermination` |
| Helper shutting down a shared pool | Breaks other channels | Higher-level owner manages lifecycle |
| Using `CallerRunsPolicy` | Violates channel executor constraint | Proper executor; throttle at app layer |
| Submitting unbounded pending requests | Exhausts buffers/futures/queues | Bounded in-flight |
| Callback blocking on a future in the same pool | Starvation/deadlock | Keep callbacks short |
| Not handling `failed` | Caller waits forever | Complete exceptionally |
| Treating one `read/write` as a full chunk | Missing bytes | Handle partial/EOF |
| Reusing `ByteBuffer` while pending | Race condition | Reuse after genuine completion |
| Treating `Future.get(timeout)` as having cancelled I/O | I/O may still be running | Quiescence/cancellation policy |
| Closing channel before writes finish | Incomplete output and pending errors | Drain before closing |
| Treating `shutdown()==true` as terminated | Pool may still have active tasks | Call `awaitTermination` |
| Assuming `shutdownNow` guarantees immediate stop | Best-effort only | Wait further and report timeout |
| Ignoring `InterruptedException` | Fails to respect cancellation | Re-interrupt, clean up |
| Passing `AsynchronousChannelGroup` to file channel overload | Wrong API | Manage `ExecutorService` directly |
| Treating `force(false)` as atomic commit | Not transactional | Staging/verify/publish |
| Error opening channel B leaks A | Resource leak | Nested try-with-resources |
| Cleanup deleting data outside the job | Data loss | Delete only job-owned staging |

## 11. Lifecycle Testing

Minimum cases:

1. Self-created pool + single channel, shut down after close.
2. Two channels sharing pool; do not shut down when only one closes.
3. Callback threads belong to the supplied custom pool.
4. Multiple reads/writes transfer exact bytes in non-overlapping regions.
5. Channel using default pool; do not shut down default pool.
6. `shutdown()`, `awaitTermination`, and `isTerminated` report accurate states.
7. Output channel open fails after input opens; input still closes.
8. `CREATE_NEW` does not overwrite an existing file.
9. Short I/O, EOF, and failure callbacks.
10. Timeout/cancel while buffer is still pending.
11. Thread interrupted while waiting; clean up properly.
12. Pending operation during close; handle `AsynchronousCloseException`.
13. Pool fails to terminate after `shutdownNow`; must report non-terminated status.
14. Invalid paths, file permissions, or unsupported provider.

Do not write tests asserting "shutting down pool before close definitely throws exception X": the API specifies that scenario as unspecified behavior. Verify **ownership ordering** with fakes/instrumented resources rather than trying to rely on undefined behavior.

## 12. Review Questions

**Q1.** Which executor does `AsynchronousFileChannel.open(file, READ)` use?  
**Answer:** The default pool managed by the runtime/provider.

**Q2.** Who shuts down a pool passed to `open(path, opts, pool)`?  
**Answer:** The owner of the pool, once all associated channels are closed.

**Q3.** Why not shut down the pool while a channel is still open?  
**Answer:** Javadoc specifies unspecified behavior; the pool may be needed for I/O and callbacks.

**Q4.** Does `channel.close()` imply `pool.shutdown()`?  
**Answer:** No, these are two separate resources.

**Q5.** Two channels share a pool; when one finishes, can you shut down the pool?  
**Answer:** Not while the other channel remains open.

**Q6.** Does `shutdown()` wait for the pool to terminate?  
**Answer:** No; use `awaitTermination` and `isTerminated`.

**Q7.** Does `shutdownNow()` guarantee immediately stopping all tasks?  
**Answer:** No, best-effort only.

**Q8.** Why avoid `CallerRunsPolicy`?  
**Answer:** The provider requires the executor not to run tasks directly on the caller thread of `execute`.

**Q9.** Does a fixed pool automatically bound pending I/O count?  
**Answer:** No; the application needs a bounded dispatcher.

**Q10.** Does `Future.get(timeout)` timing out mean background I/O stopped?  
**Answer:** No. Do not reuse the buffer solely because the wrapper timed out.

**Q11.** What happens when closing a channel that has pending writes?  
**Answer:** Outstanding operations may complete with `AsynchronousCloseException`, and output may be partial.

**Q12.** Is `force(false)` an atomic transaction across multiple writes?  
**Answer:** No; it only requests flushing per storage contract.

**Q13.** Why use nested try-with-resources?  
**Answer:** Ensures that if opening output fails, input is still closed before shutting down the pool.

**Q14.** Which thread does CompletionHandler run on?  
**Answer:** A thread from the pool associated with the channel; callback ordering is not guaranteed.

## 13. Implementation Checklist

- [ ] Distinguish default executor from application-owned pools.
- [ ] Identify the owner of the pool and each file channel.
- [ ] Never shut down a pool while any attached channel remains open.
- [ ] Never shut down a shared pool inside a callback or small helper.
- [ ] Use the right `open` overload and file options.
- [ ] Pool meets JDK queue and caller-thread constraints.
- [ ] Bound logical requests and buffer memory at the application layer.
- [ ] Keep callbacks lightweight, avoiding cross-blocking on the same pool.
- [ ] Manage buffers until I/O genuinely completes.
- [ ] Handle partial reads/writes, EOF, and errors.
- [ ] Never treat a future timeout as meaning underlying I/O stopped.
- [ ] Stop submitting before draining/aborting.
- [ ] Await required operations rather than substituting `Thread.sleep`.
- [ ] Close all channels before shutting down the pool.
- [ ] `shutdown`/`awaitTermination`, handling timeouts and interruption.
- [ ] Verify bytes; use staging/atomic publish if needed.
- [ ] Clean up only owned resources.
- [ ] Test success, failure, shared pool, and pending operations.

## 14. Conclusion and Official Documentation

**Managing the executor alongside channel lifecycle** truly means managing three forms of ownership: executor, file channel, and each I/O request/`ByteBuffer`. With a custom executor: **submit I/O → receive all completions → close all channels → shut down and await executor**. With the default pool: **close only the channel** and never shut down the default pool yourself.

These rules remain valid in Java 17+ and must be paired with exception handling, pending-operation control, timeouts, forced aborts, and output verification.

Official Java SE 17 Documentation:

- [Oracle `AsynchronousFileChannel`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousFileChannel.html): open overloads, executor rules, close, and I/O.
- [Oracle `ExecutorService`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): `shutdown`, `shutdownNow`, and `awaitTermination`.
- [Oracle `CompletionHandler`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/CompletionHandler.html): `completed`/`failed` callbacks.
- [Oracle `Future`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): `get`, timeout, `cancel`.
- [Oracle `CompletableFuture`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html): aggregation and exceptional completion.
- [Oracle `ByteBuffer`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html): buffer state and ownership.
- [Oracle `Executors`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Executors.html): pool factories.
- [Oracle `AsynchronousChannelGroup`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousChannelGroup.html): distinguishing socket channel groups from file channel executors.
