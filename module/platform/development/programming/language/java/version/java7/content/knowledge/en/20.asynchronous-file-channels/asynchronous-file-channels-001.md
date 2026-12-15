# Java 7 — Asynchronous File Channels: Distinguishing Blocking, Non-Blocking, and Asynchronous I/O

## 1. Objectives and Real-World Problem

In modern Java, a call to read a file, read a socket, or wait for data can be organized according to three models: **blocking I/O**, **non-blocking I/O**, and **asynchronous I/O**. These three terms are related but cannot be used interchangeably.

- **Blocking:** the calling thread may have to **wait** until the read/write method returns a result or an error.
- **Non-blocking:** a read/write call on a properly configured channel **does not wait for data to become ready**; if nothing can be read/written yet, it may return **0**, letting the application come back when readiness occurs.
- **Asynchronous:** the application **initiates an I/O request** and receives the **completion result** later, typically via `Future` or `CompletionHandler`.

This topic belongs to **Asynchronous File Channels** in NIO.2. It focuses on the differences between `FileChannel`, non-blocking `SelectableChannel` + `Selector`, and `AsynchronousFileChannel`. The concepts still apply on **Java 17+**; they do not rely on deprecated mechanisms.

After studying this lesson, you should be able to distinguish: which calls hold the thread waiting, which APIs only report *readiness* and which report *completion*; why `Future.get()` still blocks; why `FileChannel` does not have `configureBlocking(false)`; why `AsynchronousFileChannel` may use a thread pool; and how to manage `ByteBuffer`, timeouts, callbacks, and actual bytes read/written.

## 2. Blocking and Asynchronous Are Not Opposite Ends of a Single Scale

There are **two questions** to ask:

1. **Does the calling thread have to wait?** This is the *blocking/non-blocking* axis.
2. **When and how is the completion result received?** This is the *synchronous/asynchronous completion* axis.

An asynchronous API such as `AsynchronousFileChannel.read(...)` returns a Future; the initiating call does not need to wait for the file read to finish. However, if you immediately call `future.get()`, the caller thread is again **waiting for the result**. Conversely, a `SocketChannel.read(buffer)` with `configureBlocking(false)` can immediately return 0 bytes; that is a **synchronous result for that specific read call**, not a callback for a request running in the background.

| Model | Read/Write Call | How the Caller Receives the Result | Java Examples |
| --- | --- | --- | --- |
| Blocking synchronous | May hold the thread waiting for I/O | Returns byte count/data when the call finishes | `Files.readString`, `FileChannel.read` |
| Non-blocking synchronous | Does not wait for data to appear; may return 0 or partial | Receives the byte count of each call; checks readiness itself and calls again | `SocketChannel.configureBlocking(false)`, `Pipe.SourceChannel` |
| Asynchronous completion | Submits a request and receives a handle/callback | Receives the result later via Future/CompletionHandler | `AsynchronousFileChannel.read/write` |

**Do not assume that all async I/O is implemented directly using kernel-native features that do not consume worker threads.** Java SE 17 specifies that `AsynchronousFileChannel` is associated with a thread pool; the underlying I/O technique depends on the provider.

## 3. Three Timelines: Holding the Thread, Polling Readiness, Receiving Completion

### 3.1. Blocking: the call waits in place

```text
Thread:
    call read() ────────── wait for I/O ──────────► receive n bytes
        │                                                 │
        └───────── does not proceed ──────────────────────┘
```

Example:

```java
try (FileChannel channel =
        FileChannel.open(path, StandardOpenOption.READ)) {
    ByteBuffer dst = ByteBuffer.allocate(4096);
    int count = channel.read(dst);
    // This line executes only after read has returned a result.
}
```

This is an **in-method snippet**, with `Path path`, imports `FileChannel`, `StandardOpenOption`, `ByteBuffer`, and `IOException` handling. `read` is synchronous file I/O. Do not claim it will always be slow: data may already be in the OS cache.

### 3.2. Non-blocking: returns 0 if not ready

```text
Thread:
    read() -> 0 bytes ──► do other work / wait for readiness
                               │
                               ▼
                         read() -> n bytes
```

With a `SelectableChannel` configured as non-blocking, the `read` operation does not wait for data to appear. This is suitable when an application must manage many socket/pipe channels simultaneously. It requires maintaining remaining state, handling partial I/O, and avoiding tight hot loops continuously reading 0 bytes.

### 3.3. Asynchronous: the request completes at a later time

```text
Caller thread:
    channel.read(buffer, offset) ──► Future / register callback
           │
           ├──────── caller continues other work
           │
           └──────── provider processes I/O ──► completion
                                                │
                                                ├─ Future has result
                                                └─ handler.completed(...)
```

The core difference: **Selector reports that I/O can be performed; AsynchronousFileChannel reports that the I/O operation has finished**. Readiness does not replace read, and completion does not guarantee that the result is processed on the initiating thread.

## 4. Blocking I/O and FileChannel

`java.nio.channels.FileChannel` is a **synchronous** file channel commonly used in Java applications. It supports:

- `read(ByteBuffer)` and `write(ByteBuffer)`.
- `read(ByteBuffer, long position)` and `write(ByteBuffer, long position)`.
- `position()`, `size()`, `truncate()`, `force()`.
- `transferTo/transferFrom`, mapping, and file locking.

A positional read such as:

```java
int count = fileChannel.read(buffer, 8192L);
```

is still **synchronous**, even with offset 8192. The caller receives the result of that exact call. It does not return a Future and does not accept a CompletionHandler.

### 4.1. FileChannel is not a SelectableChannel

`FileChannel` implements `SeekableByteChannel`, **not** `SelectableChannel`. Therefore, it has no `configureBlocking(false)` and cannot be registered with a `Selector` like `SocketChannel`. Do not try to turn a regular file into non-blocking with a call on `FileChannel`.

**Design impact:** to read files in completion-style, use `AsynchronousFileChannel`; to multiplex readiness across selectable channels, use `SocketChannel`, `Pipe.SourceChannel`, or other appropriate `SelectableChannel` types.

### 4.2. Is FileChannel appropriate for new code?

**Yes.** Synchronous I/O is not obsolete technology. When a program only reads a small number of files, a direct flow is easy to understand, and performance meets requirements, `FileChannel` or `Files.readString` is completely reasonable. Do not rewrite code into callbacks just because you assume async is always faster.

## 5. Non-Blocking I/O and SelectableChannel

Commonly used `SelectableChannel` types on Java 17+:

| Channel | Purpose |
| --- | --- |
| `SocketChannel` | TCP connections, reading/writing data |
| `ServerSocketChannel` | Accepting TCP connections |
| `DatagramChannel` | Receiving/sending datagrams |
| `Pipe.SourceChannel` | Reading data from a pipe |
| `Pipe.SinkChannel` | Writing data to a pipe |

A newly created channel is typically in blocking mode. Switching to non-blocking:

```java
source.configureBlocking(false);
System.out.println(source.isBlocking()); // false
```

This is an in-method snippet with a valid `Pipe.SourceChannel source`, handling `IOException`.

### 5.1. Returning 0 does not mean EOF

```java
ByteBuffer dst = ByteBuffer.allocate(1024);
int n = source.read(dst);

if (n == 0) {
    // No bytes transferred yet; do not treat as end of stream.
} else if (n < 0) {
    // EOF.
} else {
    // n bytes were just transferred.
}
```

This is a snippet with `source` already configured as non-blocking. In read APIs such as Pipe/SocketChannel, **0** typically means no bytes are ready, while **-1** indicates EOF. Confusing 0 with -1 causes data loss on still-active connections.

### 5.2. Partial write and pending output

```java
int written = socket.write(buffer);
if (buffer.hasRemaining()) {
    // Keep remaining unwritten bytes; wait for OP_WRITE when appropriate.
}
```

This is a snippet with a non-blocking `SocketChannel socket` and a `ByteBuffer buffer` in read mode. A single write may transfer 0 or a portion of the bytes; the remainder must not be discarded. The application layer must manage queues, offsets, and connection state.

### 5.3. Non-blocking does not mean no thread ever waits

A practical non-blocking application typically uses `Selector.select()` to **wait for readiness efficiently**, instead of busy-spinning on 0-byte read attempts. `Selector.select()` may block the thread; only the **I/O operation on the non-blocking channel** itself does not wait for data. These are two different layers.

## 6. Selector: Observing Readiness, Not Performing the Read Itself

`Selector` allows a single thread to coordinate multiple `SelectableChannel`s:

1. `Selector.open()`.
2. `channel.configureBlocking(false)`.
3. `channel.register(selector, SelectionKey.OP_READ)`.
4. `selector.select()` or `select(timeout)`.
5. Iterate over `selectedKeys()`.
6. Call `read/write/accept/connect` on the appropriate channel type.
7. Manage `SelectionKey`, buffer state, and close resources.

`SelectionKey.isReadable()` means the channel **was detected as having readiness for READ**. It does not promise a complete record, a fixed number of bytes, or guarantee that read will always transfer the entire buffer. Readiness results may become stale due to other operations or concurrent changes.

### 6.1. Only wait for OP_WRITE when there is data

A common performance bug is keeping `OP_WRITE` registered for the entire lifetime of a socket, even when nothing needs to be sent. Many sockets are usually ready to write, causing the selector loop to wake up continuously. Only express interest in OP_WRITE when there is pending output, then remove it from the interest set after everything has been sent.

### 6.2. Selector readiness is not a completion callback

`Selector.select(2000)` waits **at most 2000 milliseconds** to detect readiness, whereas `AsynchronousFileChannel.read(...)` executes a read request and reports completion. A Selector's timeout **is not a timeout for a file read request**; these are different concepts.

## 7. AsynchronousFileChannel and Completion-Based I/O

`AsynchronousFileChannel` is the current NIO.2 API for working asynchronously with files. A channel can be opened via:

```java
AsynchronousFileChannel async =
        AsynchronousFileChannel.open(path, StandardOpenOption.READ);
```

This is a snippet with `Path path`, relevant imports, and `IOException` handling. In real usage, the channel must be closed with try-with-resources.

Key points:

- There is no **shared current file position**; every read/write supplies a `long position`.
- Multiple operations can be pending.
- Two operations submitted in order A then B **are not guaranteed to complete in order A then B**.
- Do not use the same `ByteBuffer` for multiple concurrently pending operations.
- The channel is associated with a **thread pool** to execute/dispatch completions.
- `AsynchronousFileChannel` is not a `SelectableChannel`; do not use `Selector.register` or `configureBlocking(false)` on it.

### 7.1. Overload returning Future

```java
try (AsynchronousFileChannel ch =
        AsynchronousFileChannel.open(path, StandardOpenOption.READ)) {
    ByteBuffer dst = ByteBuffer.allocate(4096);
    Future<Integer> pending = ch.read(dst, 0L);

    // Other work can be performed while I/O is pending.
    int n = pending.get(); // May block.
    dst.flip();
    System.out.println("Read bytes: " + n);
}
```

This is an in-method snippet requiring handling of `IOException`, `InterruptedException`, and `ExecutionException`.

`Future.get()` may wait until the file read finishes: the read API is **async**, but **a call site that immediately calls get** uses it in a blocking way. Therefore, do not call a long `get()` on a UI thread or event loop.

### 7.2. Overload accepting CompletionHandler

```java
ByteBuffer dst = ByteBuffer.allocate(4096);
ch.read(dst, 0L, "request-01",
        new CompletionHandler<Integer, String>() {
    @Override
    public void completed(Integer count, String requestId) {
        dst.flip();
        System.out.println(requestId + ": " + count);
    }
    @Override
    public void failed(Throwable error, String requestId) {
        System.err.println(requestId + " failed: " + error);
    }
});
```

This is an in-method snippet with a valid `AsynchronousFileChannel ch` variable; not a complete class. The handler is invoked **upon completion**, with no guarantee of running on the initiating thread. According to Java SE 17, callbacks run on a thread from the pool associated with the channel, and in cases where completion occurs immediately and the initiating thread is already a thread in that pool, the callback may be invoked directly.

### 7.3. Future and CompletionHandler do not produce results uniformly "immediately"

- Future holds the **status of a tracked operation**; `isDone()` indicates completion/cancellation, not proof of success.
- `get()` may block; if an error occurred, `ExecutionException` is thrown.
- CompletionHandler receives the result via `completed(result, attachment)` or the error via `failed(exc, attachment)`.
- Attachment helps associate request ID/offset/metadata with the callback.
- Do not assume callback A runs before callback B just because A was submitted first.

### 7.4. Is AsynchronousFileChannel native kernel AIO on every OS?

**There is no such guarantee.** Javadoc describes the thread pool associated with the async channel, while the internal I/O execution is implementation-specific. A provider may use workers to perform file I/O; do not infer "consumes no threads" or "async is always faster than blocking" from the class name.

## 8. Complete Example: Three Models in One Program

The program below requires no network server; it uses a **temporary file** for synchronous/async file I/O and a **Pipe** for non-blocking I/O. Results are easy to verify with ASCII.

**File: `IOModelDemo.java`**

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.channels.CompletionHandler;
import java.nio.channels.FileChannel;
import java.nio.channels.Pipe;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public class IOModelDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("io-model-", ".txt");
        try {
            Files.writeString(file, "abcdef", StandardCharsets.UTF_8);

            try (FileChannel channel =
                    FileChannel.open(file, StandardOpenOption.READ)) {
                ByteBuffer buffer = ByteBuffer.allocate(3);
                int count = channel.read(buffer, 0);
                buffer.flip();
                System.out.println("sync bytes = " + count);
                System.out.println("sync data = " +
                        StandardCharsets.UTF_8.decode(buffer));
            }

            Pipe pipe = Pipe.open();
            try (Pipe.SourceChannel source = pipe.source();
                 Pipe.SinkChannel sink = pipe.sink()) {
                source.configureBlocking(false);
                ByteBuffer target = ByteBuffer.allocate(8);
                System.out.println("nonblocking mode = " + !source.isBlocking());
                System.out.println("nonblocking empty = " + source.read(target));
                sink.write(ByteBuffer.wrap(
                        "ping".getBytes(StandardCharsets.UTF_8)));
                int count = source.read(target);
                target.flip();
                System.out.println("nonblocking bytes = " + count);
                System.out.println("nonblocking data = " +
                        StandardCharsets.UTF_8.decode(target));
            }

            try (AsynchronousFileChannel channel =
                    AsynchronousFileChannel.open(file, StandardOpenOption.READ)) {
                ByteBuffer buffer = ByteBuffer.allocate(4);
                Future<Integer> pending = channel.read(buffer, 2);
                int read = pending.get(5, TimeUnit.SECONDS);
                buffer.flip();
                System.out.println("async future bytes = " + read);
                System.out.println("async future data = " +
                        StandardCharsets.UTF_8.decode(buffer));

                ByteBuffer second = ByteBuffer.allocate(2);
                CountDownLatch complete = new CountDownLatch(1);
                AtomicReference<String> callbackData = new AtomicReference<>();
                AtomicReference<Throwable> error = new AtomicReference<>();
                channel.read(second, 0L, null, new CompletionHandler<Integer, Void>() {
                    @Override
                    public void completed(Integer count, Void ignored) {
                        try {
                            second.flip();
                            callbackData.set(StandardCharsets.UTF_8
                                    .decode(second).toString());
                        } catch (Throwable failure) {
                            error.set(failure);
                        } finally {
                            complete.countDown();
                        }
                    }
                    @Override
                    public void failed(Throwable failure, Void ignored) {
                        error.set(failure);
                        complete.countDown();
                    }
                });
                if (!complete.await(5, TimeUnit.SECONDS)) {
                    throw new IOException("Timed out waiting for callback");
                }
                if (error.get() != null) {
                    throw new IOException("Asynchronous read failed", error.get());
                }
                System.out.println("async callback data = " + callbackData.get());
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Run commands:

```bash
javac --release 17 IOModelDemo.java
java IOModelDemo
```

**Verified stdout on Windows/JDK 24:**

```text
sync bytes = 3
sync data = abc
nonblocking mode = true
nonblocking empty = 0
nonblocking bytes = 4
nonblocking data = ping
async future bytes = 4
async future data = cdef
async callback data = ab
```

**Output analysis:**

- `FileChannel.read(buffer, 0)` is a synchronous positional read: receives 3 bytes `abc`.
- `Pipe.SourceChannel` is in non-blocking mode; before the writer writes data, read returns **0**.
- After the sink sends `ping`, the source receives 4 bytes.
- `AsynchronousFileChannel.read(buffer, 2)` reads from byte offset 2, yielding 4 bytes `cdef`; `Future.get` retrieves the completion result.
- The callback reads 2 bytes at offset 0 as `ab`. `main` uses `CountDownLatch` to wait for the callback **only to produce deterministic stdout for the demo**; in a real async design, the callback can forward the result to an event queue or another pipeline.

The example uses `try-with-resources`/`finally` to close resources and delete the temporary file created by the program itself. If the filesystem/provider does not support the API or lacks permissions, exceptions may occur. Completion timing is not guaranteed in all situations; the five-second timeout is an example limit.

## 9. Complete Example: Selector Readiness

**File: `SelectorReadinessDemo.java`**

```java
import java.nio.ByteBuffer;
import java.nio.channels.Pipe;
import java.nio.channels.Selector;
import java.nio.channels.SelectionKey;

public class SelectorReadinessDemo {
    public static void main(String[] args) throws Exception {
        Pipe pipe = Pipe.open();
        try (Pipe.SourceChannel source = pipe.source();
             Pipe.SinkChannel sink = pipe.sink();
             Selector selector = Selector.open()) {
            source.configureBlocking(false);
            source.register(selector, SelectionKey.OP_READ);
            System.out.println("ready before write = " + selector.selectNow());
            sink.write(ByteBuffer.wrap(new byte[] { 7, 8 }));
            int ready = selector.select(2000);
            System.out.println("ready after write = " + (ready > 0));
            if (ready > 0) {
                for (SelectionKey key : selector.selectedKeys()) {
                    if (key.isValid() && key.isReadable()) {
                        ByteBuffer buffer = ByteBuffer.allocate(8);
                        System.out.println("read after readiness = " +
                                ((Pipe.SourceChannel) key.channel()).read(buffer));
                    }
                }
                selector.selectedKeys().clear();
            }
        }
    }
}
```

Run:

```bash
javac --release 17 SelectorReadinessDemo.java
java SelectorReadinessDemo
```

**Observed stdout with JDK 24 on local Pipe:**

```text
ready before write = 0
ready after write = true
read after readiness = 2
```

The first `selectNow()` sees no data; after the sink writes two bytes, `selector.select(2000)` receives a readiness indication. **Selector does not read the two bytes itself**; the code calling `source.read(buffer)` retrieves them.

Exact results may depend on timing/provider, especially when errors occur or a channel is closed. Do not treat a single trial as a promise that every `select(timeout)` will always notify within that exact timeframe. The key takeaway is **readiness first and then calling read**, not **completion of an already-submitted read**.

## 10. ByteBuffer: I/O Results Are Bytes, Not Strings

Both FileChannel and AsynchronousFileChannel use `ByteBuffer`:

- `capacity`: buffer capacity.
- `position`: current position being read/written.
- `limit`: limit allowed for reading/writing.
- `remaining()`: number of bytes remaining to traverse between position and limit.
- `flip()`: switches from receiving data into the buffer to reading the received data.
- `clear()`: resets positions so the buffer can receive new data; **does not erase physical bytes**, and must not be called while I/O is still pending.

Example:

```java
ByteBuffer dst = ByteBuffer.allocate(8);
Future<Integer> operation = channel.read(dst, 0L);
int n = operation.get();
if (n > 0) {
    dst.flip();
    String text = StandardCharsets.UTF_8.decode(dst).toString();
}
```

This is an in-method snippet with an open `AsynchronousFileChannel channel`; checked exceptions must be handled. Do not `flip` before the operation completes. Do not assume a read result always fills the buffer.

### 10.1. One buffer must not be shared across multiple pending operations

`AsynchronousFileChannel` Javadoc warns that buffers are not safe for multiple concurrent I/O operations. Submitting:

```java
channel.read(sameBuffer, 0L);
channel.read(sameBuffer, 4096L);
```

is an **anti-pattern**: both operations can concurrently modify the buffer's position/data. Use separate buffers, or serialize operations, and only return a buffer to a pool after explicit completion.

### 10.2. Partial read/write and EOF

A read may return fewer bytes than `remaining()`. For asynchronous file reads, Future/handler returns the byte count read or **-1** when offset is at or past EOF per contract. For non-blocking selectable reads, a result of **0** when no bytes can be transferred yet is not EOF. Reading a full 4096-byte record may require multiple attempts.

For asynchronous writes, you must also check the byte count written; if `buffer.hasRemaining()` is still true, continue writing from **fileOffset + bytesWritten**. Do not issue two writes using the same source buffer without waiting for the first operation's completion.

### 10.3. Unicode and chunk byte boundaries

When reading a UTF-8 file in chunks, a Vietnamese character or emoji can be split across two chunks. Do not decode each chunk independently and concatenate Strings if split mid-Unicode code point. For large data, use a stateful `CharsetDecoder` or a buffer accumulating valid bytes before decoding.

## 11. Future: Retrieving Results, Waiting, Timeouts, and Errors

The overload:

```java
Future<Integer> pending = channel.read(dst, position);
```

returns a handle to the operation. Methods:

| Method | Meaning |
| --- | --- |
| `isDone()` | Completed, failed, or cancelled; does not prove success |
| `get()` | Waits until completion; **may block** |
| `get(timeout, unit)` | Waits with a limit; may throw `TimeoutException` |
| `cancel(mayInterruptIfRunning)` | Requests cancellation of the Future; does not mean all OS-level I/O stops immediately |
| `isCancelled()` | Whether the Future is in a cancelled state |

When `get()` does not succeed:

- `ExecutionException`: the actual cause is in `getCause()`.
- `InterruptedException`: the waiting thread was interrupted; handle according to interrupt policy.
- `TimeoutException` (timeout overload): wait time expired; **does not automatically cancel the operation**.
- `CancellationException`: the Future was cancelled.

Do not catch all exceptions and default to returning 0 bytes; this conflates EOF, timeouts, permission errors, and I/O device errors.

### 11.1. Timeout is not transactional rollback

`future.get(5, SECONDS)` timing out means **the caller has not received completion within the time limit**. The I/O may still continue. If cancellation, resource closing, or retry is needed, you must have rules to avoid data duplication/overlapping writes and protect buffer ownership.

### 11.2. Do not call get in an event loop

An event-driven pipeline loses its benefit if every callback calls `Future.get` to wait for file/network I/O. If processing must wait, use worker threads or compose callbacks/Futures without blocking the thread responsible for handling other events.

## 12. CompletionHandler: Where Does the Callback Execute?

The callback has two branches:

```java
new CompletionHandler<Integer, String>() {
    @Override
    public void completed(Integer bytes, String requestId) {
        // Operation completed; process actual byte count.
    }
    @Override
    public void failed(Throwable error, String requestId) {
        // Operation failed; release request / report error.
    }
};
```

This is an **illustrative handler object declaration**, not a complete program. Attachment helps identify the request, offset, or business context.

Per Java SE 17 Javadoc, an AsynchronousFileChannel handler is executed by a thread from the **thread pool associated with the channel**. It is not guaranteed to run on the caller/UI thread. If the operation completes immediately and the caller is already a thread in that pool, the handler may be invoked directly by the caller.

**Best practice:** callbacks should be brief, pass results to the appropriate processing layer, avoid accessing non-thread-safe UI components, avoid blocking the entire completion-handling thread pool with long database/network calls, and never ignore `failed(Throwable, A)`.

### 12.1. Callback order is not guaranteed to match submission order

Two reads at different offsets:

```java
channel.read(bufferA, 0L, "A", handler);
channel.read(bufferB, 8192L, "B", handler);
```

are submitted A then B, but **B may complete before A**. Order results by **offset or sequence number**, not by callback order.

### 12.2. Thread-safety of results

Callbacks can run on different threads. When updating shared data, use appropriate concurrency structures/controls such as `ConcurrentHashMap`, `AtomicReference`, queues, or locks, and design clear ownership. Do not share an unsynchronized `StringBuilder` across multiple handlers assuming all completions are sequential.

## 13. AsynchronousFileChannel and Thread Pools

A channel has a system default pool or an application-provided pool.

```java
ExecutorService pool = Executors.newFixedThreadPool(4);
try {
    try (AsynchronousFileChannel channel = AsynchronousFileChannel.open(
            path, Set.of(StandardOpenOption.READ), pool)) {
        ByteBuffer dst = ByteBuffer.allocate(1024);
        Future<Integer> future = channel.read(dst, 0L);
        future.get();
    }
} finally {
    pool.shutdown();
}
```

This is a Java 17+ in-method snippet with imports `ExecutorService`, `Executors`, `Set`, `StandardOpenOption`, `AsynchronousFileChannel`, `ByteBuffer`, `Future`, and checked exception handling. The channel is closed **before** the owner shuts down the pool.

**Warning:** the tasks submitted by the provider to the pool are implementation-specific. Javadoc recommends an executor supporting an unbounded queue and not running tasks directly on the caller thread inside `execute()`. Shutting down the pool while the channel is still open leads to **unspecified behavior**. Even if the executor has an unbounded queue, the application still needs **backpressure** so it does not submit an unlimited number of pending operations/buffers.

A larger pool does not guarantee higher throughput; storage device, OS cache, queue depth, GC, memory, and scheduling determine the outcome.

## 14. Asynchronous File API vs "Running a Blocking Task in CompletableFuture"

Two snippets may both return a Future-like result yet have different semantics.

**A. NIO.2 async file API:**

```java
Future<Integer> pending = asyncChannel.read(dst, offset);
```

**B. Scheduling a blocking file read onto an executor:**

```java
CompletableFuture<String> pending = CompletableFuture.supplyAsync(
        () -> {
            try {
                return Files.readString(path, StandardCharsets.UTF_8);
            } catch (IOException ex) {
                throw new CompletionException(ex);
            }
        }, executor);
```

These are in-method snippets. In B, the caller receives an asynchronous CompletableFuture, but **the worker still runs blocking `Files.readString`**. It does not turn `FileChannel` into non-blocking or guarantee native AIO. Approach B is still useful when work must run off the UI/event thread, as long as you account for threads held while waiting on files.

### 14.1. Java 21+ and virtual threads

Virtual threads are a current feature as of **Java 21**, not present in Java 17. On Java 21+ runtimes, they are an option for keeping code in a sequential blocking style with lower scheduling cost across many workloads. Virtual threads **do not turn FileChannel into SelectableChannel**, do not change Future/get semantics, and do not guarantee every filesystem call is natively non-blocking.

Because the demos target **Java 17+**, do not use `Thread.ofVirtual()` or Java 21 APIs in code that must compile with `--release 17`.

## 15. Channel Lifecycle, Early Closing, and Operation Cancellation

Use try-with-resources for `FileChannel`, `AsynchronousFileChannel`, `Pipe.SourceChannel`, `Pipe.SinkChannel`, and `Selector`. With async, take special care not to close the channel while requests that must complete are still pending.

Per `AsynchronousFileChannel` Javadoc, when `close()` is called, outstanding operations complete with `AsynchronousCloseException`. Do not treat `read(...)` returning as proof that data has definitely been read. The caller must coordinate lifecycle until callbacks/Futures are resolved.

If multiple requests share a channel:

- Designate an **owner** responsible for closing.
- Borrowers must not unilaterally close it and break other requests.
- Shutdown protocol must wait for requests to complete or cancel with clear state.
- Do not reuse a ByteBuffer too early after cancellation.
- Do not mistake `channel.isOpen()` for a guarantee it will remain open after the check (another thread could close it immediately).

### 15.1. Not all methods are asynchronous

`AsynchronousFileChannel` provides async read/write/lock variants, but operations like `size()`, `truncate()`, and `force(boolean)` do not become non-blocking Future APIs just because of the class name. Read the Javadoc for each method; do not assign a single timing characteristic to every method of the class.

### 15.2. File I/O has its own consistency and durability semantics

Async does not mean write operations are transactional. If two writes to the same file region occur concurrently, the resulting order may be unpredictable. If durability is needed, use appropriate force/sync mechanisms and publish protocols; do not treat a completed callback as meaning the entire business transaction or file is durable across power loss on all systems.

## 16. Error Handling by Model

| Situation | Symptom | Handling |
| --- | --- | --- |
| Non-blocking source has no bytes yet | `read() == 0` | Wait for readiness, do not treat as EOF |
| EOF in read API | `read() == -1` | Close / handle end-of-input contract |
| Selector timeout | `select(timeout) == 0` | No readiness reported; do not assume whole system is dead |
| Future still pending | `isDone() == false` | Do not touch buffer, continue other work or wait |
| Future I/O error | `ExecutionException` | Inspect cause, report/cancel/retry appropriately |
| Waiting thread interrupted | `InterruptedException` | Follow interrupt policy, do not swallow error |
| Future waited too long | `TimeoutException` | Timeout does not auto-cancel I/O |
| Async callback failed | `CompletionHandler.failed` | Fail the request, cleanup |
| Channel closed while pending | `AsynchronousCloseException` | Distinguish intentional shutdown from storage failure |
| Read with negative position | `IllegalArgumentException` | Validate offset |
| Reading into read-only buffer | `IllegalArgumentException` / API error | Use a writable buffer |
| Channel opened with wrong options | `NonReadableChannelException` / `NonWritableChannelException` | Open with correct READ/WRITE options |
| Registering blocking channel | `IllegalBlockingModeException` | Configure non-blocking before registering |
| Provider does not support operation | `UnsupportedOperationException` or IOException | Design fallback upfront, do not assume all FileSystems are equivalent |

When handling `InterruptedException` in a worker thread, it is usually necessary to restore the interrupt flag if not propagating the checked exception upward:

```java
try {
    int n = future.get();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
```

This is a snippet placed in a method where `return` is valid and other checked exceptions such as `ExecutionException` are handled. Avoid catching generic `Exception` and returning an empty string, as that hides provider/permission/lifecycle errors.

## 17. Performance: Non-Blocking and Async Do Not Mean "Faster"

When choosing an API, you must know whether you are optimizing **per-request latency**, **throughput**, **number of concurrent operations**, **RAM**, or **CPU usage**.

**Blocking:** simple, very suitable for few files, low-latency/cached requests; with many concurrent operations, may need many threads or virtual threads (Java 21+).

**Selector non-blocking:** allows multiplexing many socket/pipe channels across few event-loop threads; suitable for many idle connections, but requires a state machine, partial reads/writes, and flow control.

**AsynchronousFileChannel:** suited for reading/writing files by offset with completion semantics and many independent operations; requires bounding inflight work, executors/buffers, and understanding provider-specific implementation. It cannot be evaluated by a blanket table saying "async is always faster".

### 17.1. Fair benchmarking

- Same actual byte count and storage type (local SSD, remote share, ZIP provider...).
- Same concurrency, buffer size, read chunk size, and warm-up level.
- Do not compare whole-file `Files.readString` against a 4 KiB async read.
- Measure throughput, p95/p99 latency, CPU, GC, pending buffer count, and queue length.
- Account for OS page cache — a second read may be faster regardless of API.
- Handle I/O errors/timeouts identically.
- Benchmark on the actual OS/filesystem where the system will be deployed.

It is easy to make the mistake of seeing an AsynchronousFileChannel Future complete quickly in a few-byte demo and inferring it holds an absolute advantage in production.

## 18. Tool Selection Scenarios

| Scenario | Usually Reasonable Choice | Reason |
| --- | --- | --- |
| CLI reading a few config files | `Files.readString` | Simple, low overhead |
| Reading file blocks by offset | `FileChannel` or `AsynchronousFileChannel` | Depends on concurrency and desired result API |
| Many idle TCP connections | `SocketChannel` + `Selector` | Multiplexes readiness |
| Reading multiple independent file regions | `AsynchronousFileChannel` + Future/handler | Offset-based completion, can be concurrently pending |
| Small file task needing to run off UI thread | Worker executor / CompletableFuture | Avoids freezing UI, even if worker uses blocking I/O |
| Java 21+ runtime needing readable blocking code across many tasks | Virtual threads can be considered | Different scheduling model, benchmark in practice |
| Needing a file transaction with rollback | Do not rely solely on NIO async | Design dedicated storage/commit/backup protocol |

**Final criteria:** program correctness, actual load, access permissions, provider, and latency requirements. Do not use the term "async" as an unconditional promise.

## 19. Common Mistakes

1. **"NIO is always non-blocking."** False; `FileChannel` is synchronous and can block.
2. **"AsynchronousFileChannel has configureBlocking(false)."** False; it is not a SelectableChannel.
3. **"FileChannel.read(buffer, offset) is async."** False; positional read is still synchronous.
4. **"Non-blocking read returning 0 means EOF."** False; EOF is usually -1.
5. **"Selector.select() does not block."** False; select itself can wait for readiness.
6. **"Selector already read the data from the socket."** False; the caller must still call read/write.
7. **"One readiness event means enough bytes for a full message."** False; framing and partial handling are needed.
8. **"A non-blocking write always writes the entire buffer."** False; it may return 0/partial.
9. **"Future.get() is non-blocking."** False; it can block.
10. **"Future timeout means I/O has stopped."** False; the operation may still be pending.
11. **"CompletionHandler runs on the caller thread."** Not guaranteed; the pool handles completions.
12. **"Submit A before B means callback A arrives before B."** Not guaranteed.
13. **"One ByteBuffer can be used for two concurrent async reads."** False; buffer race.
14. **"An async read always fills the buffer."** False; check byte count.
15. **"Closing an async channel does not affect pending operations."** False; `AsynchronousCloseException` may occur.
16. **"supplyAsync(Files.readString) makes OS file I/O non-blocking."** False; the worker calls blocking read.
17. **"Async means no thread pool is needed."** False; AsynchronousFileChannel is bound to a pool.
18. **"A bigger thread pool is always faster."** Uncertain; requires benchmarking and backpressure.
19. **"OP_WRITE should always be registered."** Can cause a busy loop when the socket is routinely ready.
20. **"No need to handle callback failed."** False; failing to report errors leaves logical requests hanging.
21. **"File offsets are shared like FileChannel.position()."** AsynchronousFileChannel has no shared current position.
22. **"Cancellation definitely rolls back file writes."** False; there is no default transaction.
23. **"Async is always native kernel AIO."** No portable guarantee.
24. **"Virtual threads are a Java 17 API."** False; virtual threads are a feature starting in Java 21.

## 20. Code Review Checklist

- [ ] Clearly distinguish blocking vs non-blocking vs async completion in the API being used?
- [ ] Not calling FileChannel a SelectableChannel?
- [ ] Avoided `configureBlocking(false)` on FileChannel?
- [ ] Non-blocking read handles 0 separately from -1?
- [ ] Partial read/write preserves remaining bytes/offset?
- [ ] Using Selector or an appropriate readiness mechanism instead of busy-spinning?
- [ ] Set selectable channel to non-blocking before registering?
- [ ] Avoided permanent OP_WRITE interest?
- [ ] Processing and clearing selected keys after each pass?
- [ ] Placed `Future.get` off UI/event-loop threads when I/O can be slow?
- [ ] Distinguished Future timeout from cancellation?
- [ ] Callback `failed` reports errors and completes the request?
- [ ] Aware callbacks run on a pool, not assuming caller thread?
- [ ] Separate buffer ownership when multiple asynchronous operations are pending?
- [ ] Waiting for completion before flipping/clearing/reusing ByteBuffer?
- [ ] File offset managed across each read/write?
- [ ] Callback completion order handled independently of submission order?
- [ ] Bounded in-flight requests, RAM, and thread pool queue?
- [ ] Avoided overlapping file-region writes without coordination?
- [ ] Closing channel/selector/pipe per lifecycle?
- [ ] If using a custom executor, closing channel before shutting down executor?
- [ ] Handled InterruptedException, ExecutionException, TimeoutException, AsynchronousCloseException?
- [ ] Handled charset/UTF-8 splits across chunks?
- [ ] Benchmarked with target provider, file type, and real workload?
- [ ] Checked Java 17 compatibility if using Java 21+ APIs on another runtime?

## 21. Self-Assessment Questions

**1.** What is blocking I/O? — A call that may hold the thread waiting until the operation produces a result.

**2.** What is non-blocking I/O? — A call on a non-blocking channel that does not wait for data readiness; it may return 0.

**3.** What is asynchronous I/O? — Submitting an operation and receiving completion later via Future/handler.

**4.** Are asynchronous and non-blocking the same? — No; completion differs from readiness.

**5.** Does FileChannel have `configureBlocking(false)`? — No.

**6.** Does SocketChannel have non-blocking mode? — Yes.

**7.** Is a non-blocking read returning 0 EOF? — No.

**8.** What does Selector notify? — Readiness of properly registered channels.

**9.** Does Selector read bytes on the application's behalf? — No.

**10.** Can `Selector.select()` block? — Yes.

**11.** At what position does AsynchronousFileChannel read a file? — The offset passed in each read/write.

**12.** Does AsynchronousFileChannel have a shared current file position? — No.

**13.** Can `Future.get` block? — Yes.

**14.** Does `Future.get(timeout)` timing out cancel the read? — Not automatically.

**15.** Does CompletionHandler run on the UI thread? — Not guaranteed; the channel's pool by contract.

**16.** Is callback completion order guaranteed to match submission order? — No.

**17.** Can one ByteBuffer be shared across two pending async reads? — Unsafe.

**18.** Must a read always fill the buffer? — No.

**19.** Why call flip after read? — To read the bytes just placed into the buffer.

**20.** When closing an async channel, what can happen to pending requests? — AsynchronousCloseException.

**21.** Does `supplyAsync(Files.readString)` use blocking I/O inside the worker? — Yes.

**22.** Must async file I/O use native kernel AIO? — No such portable guarantee.

**23.** Which scenario fits many idle TCP sockets? — Non-blocking SocketChannel + Selector.

**24.** Which scenario fits reading file blocks by offset with callbacks? — AsynchronousFileChannel.

**25.** Is async always faster than blocking? — No; depends on workload, provider, and benchmarks.

**26.** Are virtual threads available in Java 17? — No, starting in Java 21.

**27.** Why limit pending buffers? — To avoid memory pressure and queue overload.

**28.** When is blocking I/O appropriate? — Simple workloads, moderate concurrency, measured performance sufficient.

## Official Documentation — Java SE 17

- [AsynchronousFileChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousFileChannel.html): positional async read/write, Future, CompletionHandler, pool, close, and buffer lifecycle.
- [FileChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/FileChannel.html): synchronous file I/O, positional read/write, and file operations.
- [SelectableChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/SelectableChannel.html): blocking/non-blocking mode and Selector registration.
- [Selector](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/Selector.html): readiness, select/selectNow, selected keys.
- [SelectionKey](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/SelectionKey.html): interest/ready ops and readiness hint.
- [Pipe](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/Pipe.html): source/sink channels.
- [CompletionHandler](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/CompletionHandler.html): completed/failed.
- [Future](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): get, timeout, cancel.
- [ByteBuffer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html): position, limit, flip, and remaining.
- [java.nio.channels package](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/package-summary.html): overview of channel I/O on Java 17.

**Key takeaway:** **Blocking** may hold the thread waiting; **non-blocking** returns an immediate interim result, possibly **0 bytes**, and the caller relies on readiness; **asynchronous** reports **completion** of an initiated request. `Selector` does not perform reads on the caller's behalf. `AsynchronousFileChannel` uses Future/CompletionHandler, yet `Future.get()` can still block. You must manage buffers, offsets, partial results, pools, timeouts, and resource lifetimes before evaluating performance on a real system.
