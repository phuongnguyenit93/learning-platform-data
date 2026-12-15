# `Future` Results and `CompletionHandler` Callbacks When Using `AsynchronousFileChannel`

## 1. Two Models for Receiving Asynchronous Results

Reading or writing a file can take time due to storage speed, caching, permissions, network access, or other processes. With Java NIO.2, `AsynchronousFileChannel` lets you **initiate** a read/write operation at a specified file position and **receive the result after the operation completes**, using two models:

- **`Future<Integer>`:** the call returns an object representing the pending result. The caller uses `isDone()`, `get()`, or `get(timeout, unit)` to check/wait and obtain the number of bytes transferred.
- **`CompletionHandler<Integer, A>`:** the caller passes a callback; Java invokes `completed(Integer result, A attachment)` when I/O succeeds or `failed(Throwable error, A attachment)` when it fails.

~~~java
// Approach 1: returns Future<Integer>.
Future<Integer> pendingRead = channel.read(readBuffer, 0L);

// Approach 2: registers a callback, does not return a Future.
channel.read(readBuffer, 0L, attachment, handler);
~~~

These are **two independent API signature examples**: do not initiate them concurrently on the same `ByteBuffer`. You need an `AsynchronousFileChannel channel` open for reading, along with `ByteBuffer readBuffer`, `attachment`, and `handler` of appropriate types. **Both approaches are asynchronous at initiation time**, but the caller chooses different **ways to consume the result**.

**Topic:** "`Future` results and `CompletionHandler` callbacks", in the "Asynchronous File Channels" group. This lesson focuses on results, callbacks, execution threads, partial I/O, offsets, and buffers. The `AsynchronousFileChannel` operations used belong to the NIO.2 API introduced in Java 7 and **remain supported on Java 17/21 and modern JDKs**. `CompletableFuture` is used as an **adapter** in the Java 21 example, not as the default return type of `read`/`write`. Content adheres to the Special Note: presenting only still-applicable APIs/rules without recommending legacy knowledge.

### Objectives

1. Accurately distinguish Future-style and callback-style `read`/`write` overloads.
2. Understand the `Integer` result, `-1` on EOF read, and why a single I/O may transfer only part of the data.
3. Know that `Future.get` can block, timeouts do not cancel I/O, and exception categories.
4. Use `CompletionHandler.completed`/`failed` with `attachment` to handle multiple requests with individual contexts.
5. Control `ByteBuffer`, `position`, `limit`, `flip()`, and buffer lifetime in asynchronous I/O.
6. Understand thread pools, lack of guaranteed completion ordering, and safe closing/cancellation.
7. Run a Java 21 program writing/reading a file using both approaches, with verified stdout on a real filesystem.
8. Recognize common mistakes and appropriate designs for data durability, performance, and security.

## 2. Diagram of Future and CompletionHandler

~~~text
                 AsynchronousFileChannel
                           |
              read/write(ByteBuffer, offset)
                           |
             +-------------+------------------+
             |                                |
       Future<Integer>                 CompletionHandler<Integer,A>
             |                                |
      caller does other work          handler registered
             |                                |
        get()/isDone()               completed(count, attachment)
             |                      or failed(error, attachment)
             |                                |
      receives count or error         receives count or error
             +----------------+---------------+
                              |
            update offset, handle bytes/error,
               finish or submit next
~~~

| Criterion | `Future<Integer>` | `CompletionHandler<Integer,A>` |
| --- | --- | --- |
| Primary signature | `read(buffer, position)` / `write(buffer, position)` | `read(buffer, position, attachment, handler)` / `write(...)` |
| Return type | `Future<Integer>` | `void` |
| When is byte count available? | When future completes, retrieved via `get()` | Java calls `completed(Integer count, A attachment)` |
| Error when pending I/O fails | `ExecutionException.getCause()` after `get` | `failed(Throwable error, A attachment)` |
| Waiting with timeout | `get(timeout, unit)` | Must design own timeout/state lock if needed |
| Request context | Stored in caller's object/variables | `attachment` passed into callback |
| Thread consuming result | Thread calling `get()` or external coordination | Thread in the pool associated with the channel |
| Common pitfalls | `get()` blocks caller, assuming timeout cancelled I/O | Heavy work in callback, failing to handle `failed` or partial read/write |

**No `Future.get()` is automatically called in the handler overload.** When you want to combine callbacks and promises, you must create a `CompletableFuture` or another request-result construct in application code.

## 3. Opening a Channel and Open Options

~~~java
try (AsynchronousFileChannel channel = AsynchronousFileChannel.open(
        file,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE,
        StandardOpenOption.CREATE_NEW)) {
    // Initiate Future or callback within channel lifetime.
}
~~~

This is an illustrative example, with a safely chosen `Path file`; requires importing `java.nio.channels.AsynchronousFileChannel`, `Path`, `StandardOpenOption`, and handling `IOException`.

Commonly used options:

| Option | Meaning |
| --- | --- |
| `READ` | Opens channel allowing reads |
| `WRITE` | Opens channel allowing writes |
| `CREATE` | Creates file if missing; opens existing file if present |
| `CREATE_NEW` | Creates new file and fails if name already exists |
| `TRUNCATE_EXISTING` | Erases existing content when opening for write |
| `DELETE_ON_CLOSE` | Provider attempts deletion when channel closes |
| `SYNC` / `DSYNC` | Requests update synchronization per filesystem |
| `SPARSE` | Hints creation of a sparse file where supported |

Note that `CREATE` and `TRUNCATE_EXISTING` can affect existing files. The hands-on example uses `CREATE_NEW` inside a dedicated temporary directory. `AsynchronousFileChannel` **has no shared write position for automatic `APPEND`**; every read/write receives an explicit offset. Do not use `size()` plus `write(...)` and treat it as an atomic append across multiple writers.

### 3.1. Execution pool

Besides the simple varargs overload, Java offers a factory taking `Set<? extends OpenOption>`, `ExecutorService`, and optional file creation attributes:

~~~java
AsynchronousFileChannel channel = AsynchronousFileChannel.open(
        file,
        Set.of(StandardOpenOption.READ, StandardOpenOption.WRITE),
        executor);
~~~

This is an illustrative snippet with a prepared `ExecutorService executor`; code must manage `channel` and `executor` lifecycles separately. The pool associated with the channel supports I/O processing and invokes completion handlers. With the simple overload, the JDK selects an **implementation-dependent default pool**, which may be shared.

Per Java SE 21 Javadoc, **the channel's `CompletionHandler` is invoked on a thread from the pool associated with the channel**. If the request completes immediately and the initiating thread is already a thread in that pool, the callback may be invoked directly by that thread. Do not rely on callbacks always running on the `main` thread or callbacks of two operations running in initiation order.

Although the channel can be used from multiple threads, **`ByteBuffer` is not safe for concurrent use across multiple pending I/O operations**. Always allocate a separate buffer per request or serialize uses of a single buffer.

## 4. File Offset Is Not ByteBuffer Position

`AsynchronousFileChannel` **has no current file position**. Each operation requires a `long position`:

~~~java
Future<Integer> a = channel.read(bufferA, 0L);
Future<Integer> b = channel.read(bufferB, 4096L);
~~~

This is an illustrative snippet with two **distinct** buffers if both are pending simultaneously. `0L` is the first byte of the file, and `4096L` is the byte at index 4096.

For a write starting at offset 100 with 12 bytes in the buffer, if the first write transfers 5 bytes:

~~~text
Before write: fileOffset = 100, buffer.remaining = 12
After write:  count = 5
Next:         fileOffset = 105, buffer.remaining = 7
~~~

**Both positions must be handled accurately:**

- `fileOffset` is the byte position in the file passed to `read/write`.
- `buffer.position()` advances by the bytes transferred within the buffer.
- When a request completes partially, continue from `offset + count` with the same buffer **after completion of the previous request**.

Do not repeat the write at offset 100 with the already-advanced buffer, as that would overwrite already-written regions. Do not assume one successful operation means the entire buffer was transferred.

If writing at an offset beyond file size, the file may grow; bytes in the gap between the prior EOF and the newly written bytes have **values not guaranteed by the API**. Do not assume the gap is always zero bytes across all providers.

## 5. `Future<Integer>`: Receiving Results via get

Two overloads:

~~~java
Future<Integer> readFuture = channel.read(destination, filePosition);
Future<Integer> writeFuture = channel.write(source, filePosition);
~~~

`destination` and `source` are appropriate `ByteBuffer`s, `filePosition >= 0`, and the channel has corresponding permissions. These calls return Futures for pending operations. When calling:

~~~java
int count = readFuture.get();
~~~

`get()` **may block the calling thread** until I/O completes. The API is asynchronous, but code calling `get()` immediately can cause the caller to wait similarly to a synchronous operation.

### 5.1. Timeout

~~~java
int count = readFuture.get(5, TimeUnit.SECONDS);
~~~

If no result is available after 5 seconds, `get` throws `TimeoutException`. **It does not call `cancel` automatically and does not guarantee I/O has stopped.** Therefore, do not immediately reuse a pending `ByteBuffer` right after a timeout.

### 5.2. Exceptions when using Future

| Status | `get()` |
| --- | --- |
| Completed successfully | Returns `Integer` (byte count or `-1` on read) |
| Completed with failure | `ExecutionException` wrapping actual I/O cause |
| Waiting thread interrupted | `InterruptedException` |
| Timed wait expired | `TimeoutException` |
| Future was cancelled | `CancellationException` |

Handling example:

~~~java
try {
    int count = readFuture.get(5, TimeUnit.SECONDS);
    // Process count.
} catch (TimeoutException ex) {
    // Waited too long; I/O may still be running.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Exit or propagate interruption.
} catch (ExecutionException ex) {
    Throwable cause = ex.getCause();
    // Handle actual error, e.g., IOException.
} catch (CancellationException ex) {
    // Future was cancelled.
}
~~~

This is an illustrative snippet; import the corresponding `java.util.concurrent` classes and apply application policy in each branch. **Do not silently catch exceptions and treat the file as empty**.

`Future.isDone()` does not exclusively mean "success": it is true when the result completed, failed, or was cancelled. `Future.isCancelled()` only reports cancellation state, not proof that no bytes were transferred in actual I/O.

### 5.3. EOF and 0 result

- `count > 0`: number of bytes transferred in that read/write.
- `count == 0`: no bytes transferred; must not be treated as EOF. Needs a retry/backoff or fail-fast policy if no progress occurs.
- `count == -1` on **read**: end of file reached at the position checked during that operation.
- `write` does not use `-1` as a normal EOF code.

A buffer with 100 bytes remaining may receive fewer than 100 bytes in **one** completion. This must be handled even though the Future completed normally.

### 5.4. Future is not inherently a CompletableFuture

`channel.read(buffer, offset)` only promises `Future<Integer>`. **Do not cast** the result to `CompletableFuture<Integer>` to call `thenApply`. For composition, use an appropriate executor/utility or **wrap the callback into a `CompletableFuture` yourself**. The complete program demonstrates doing this properly.

## 6. `CompletionHandler`: Results via completed and failed

Callback-accepting API:

~~~java
channel.read(destination, 0L, requestId,
        new CompletionHandler<Integer, String>() {
            @Override
            public void completed(Integer count, String attachment) {
                // Success: count is bytes read (or -1 on EOF).
            }

            @Override
            public void failed(Throwable error, String attachment) {
                // Report I/O error with requestId context.
            }
        });
~~~

This is an illustrative snippet with suitable `destination`, `requestId`, and channel. General signatures:

~~~java
<A> void read(ByteBuffer dst, long position,
              A attachment,
              CompletionHandler<Integer, ? super A> handler);

<A> void write(ByteBuffer src, long position,
               A attachment,
               CompletionHandler<Integer, ? super A> handler);
~~~

The `A attachment` parameter is context traveling with the operation, letting a shared handler identify each request: job ID, buffer, next file offset, total processed bytes, or promise. Here the generic `V` of `CompletionHandler<V,A>` is `Integer`, and `A` is chosen by the application.

### 6.1. Thinking rightly about callbacks

- `completed(result, attachment)` means **one operation succeeded**, not a promise that the entire logical file has been transferred.
- `failed(error, attachment)` means **the operation failed**; the error must be reported/stored so the caller does not wait forever.
- Callbacks execute on a pool thread, so they must **finish quickly** and not block long waiting on other Futures in the same pool.
- Do not predict callback order when multiple operations are pending.
- When a callback initiates the next operation on the same buffer, it must do so after the previous turn's completion, updating the file offset by `count`.
- A single handler shared across multiple requests must still manage mutable attachments/thread-safety.

### 6.2. Dedicated attachment example

~~~java
record Request(String id, long offset) {}

Request request = new Request("task-17", 0L);
channel.read(buffer, request.offset(), request, handler);
~~~

This is a modern Java illustration where `handler` has generic `CompletionHandler<Integer,Request>`. This record only holds metadata; when handling partial I/O, actual state may also need the `ByteBuffer`, counters, and final result. Attachment **does not automatically make code thread-safe**.

## 7. ByteBuffer Lifecycle

For writing:

~~~java
byte[] bytes = "Hello".getBytes(StandardCharsets.UTF_8);
ByteBuffer source = ByteBuffer.wrap(bytes);
Future<Integer> pending = channel.write(source, 0L);
~~~

`ByteBuffer.wrap` uses the byte array directly. After initiating, **do not modify the array, nor read/adjust the buffer's position or contents** until the operation completes.

For reading:

~~~java
ByteBuffer destination = ByteBuffer.allocate(5);
int count = channel.read(destination, 0L).get();
if (count >= 0) {
    destination.flip();
    String text = StandardCharsets.UTF_8.decode(destination).toString();
}
~~~

This is an illustration; must handle `get` exceptions, the case where read returns fewer than 5 bytes, and charset decoding. When reading:

1. `allocate(5)` gives capacity 5, initial position 0.
2. I/O places bytes into the buffer and advances position.
3. `flip()` switches to consumption mode: limit = old position, position = 0.
4. `decode` interprets bytes as text.

With UTF-8, **byte count does not necessarily equal Java character count**. When decoding multiple chunks where a multi-byte character is split at a boundary, use a stateful `CharsetDecoder` or assemble sufficient bytes before decoding rather than forcing each chunk into an independent string.

### 7.1. Partial I/O is not rare by contract

For example, a write has 12 bytes remaining, but the callback reports count 5. You must write the remaining 7 bytes starting from old offset + 5. Do not call `ByteBuffer.clear()` between the two turns to restart from the beginning. The goal is to **complete one logical transfer** using multiple operations if necessary.

~~~java
long offset = 0L;
while (source.hasRemaining()) {
    int n = channel.write(source, offset).get(5, TimeUnit.SECONDS);
    if (n <= 0) {
        throw new IOException("No forward progress");
    }
    offset += n;
}
~~~

This is an illustrative helper with a **fail-fast on 0 bytes** policy; a larger application may design retry/backoff/deadlines without retrying infinitely. Crucially: each operation is awaited to completion before reusing the **same** source buffer.

## 8. Complete Java 21 Program Using Both Future and CompletionHandler

The test creates a new temporary directory and a `message.txt` file inside it. Sequence:

1. Open `AsynchronousFileChannel` with `READ`, `WRITE`, `CREATE_NEW`.
2. Use Future to write `"Future"` (6 bytes) at offset 0.
3. Use Future to read back 6 bytes, `flip()`, and decode UTF-8.
4. Use CompletionHandler to write `"|Callback"` (9 bytes) starting at offset 6. If written partially, the handler submits the continuation from the new offset.
5. Use CompletionHandler to read back 9 bytes from offset 6.
6. Check EOF using a Future read at offset 15.
7. Close the channel, read back the real file to verify `"Future|Callback"`, then clean up the temporary file/directory.

For `main` to wait for callbacks to complete **with a bounded timeout**, the code builds a **dedicated** `CompletableFuture<Integer>` adapter and completes it inside `completed`/`failed`. This is not the default return type of the handler overloads.

Create file `src/main/java/demo/FutureAndHandlerExample.java`:

~~~java
package demo;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.channels.CompletionHandler;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class FutureAndHandlerExample {
    private FutureAndHandlerExample() {}

    private static final class Transfer {
        final ByteBuffer buffer;
        final CompletableFuture<Integer> completion = new CompletableFuture<>();
        long offset;
        int transferred;
        int emptyCompletions;

        Transfer(ByteBuffer buffer, long offset) {
            this.buffer = buffer;
            this.offset = offset;
        }
    }

    static int writeAllFuture(AsynchronousFileChannel channel,
                              ByteBuffer source, long offset)
            throws Exception {
        int total = 0;
        while (source.hasRemaining()) {
            int count = channel.write(source, offset + total)
                    .get(5, TimeUnit.SECONDS);
            if (count <= 0) {
                throw new IOException("No progress while writing");
            }
            total += count;
        }
        return total;
    }

    static int readAllFuture(AsynchronousFileChannel channel,
                             ByteBuffer target, long offset)
            throws Exception {
        int total = 0;
        while (target.hasRemaining()) {
            int count = channel.read(target, offset + total)
                    .get(5, TimeUnit.SECONDS);
            if (count == -1) {
                return total == 0 ? -1 : total;
            }
            if (count == 0) {
                throw new IOException("No progress while reading");
            }
            total += count;
        }
        return total;
    }

    static CompletableFuture<Integer> transferWithHandler(
            AsynchronousFileChannel channel, ByteBuffer buffer,
            long offset, boolean writing) {
        Transfer state = new Transfer(buffer, offset);
        if (!buffer.hasRemaining()) {
            state.completion.complete(0);
            return state.completion;
        }

        final class Handler implements CompletionHandler<Integer, Transfer> {
            void submit(Transfer request) {
                try {
                    if (writing) {
                        channel.write(request.buffer, request.offset, request, this);
                    } else {
                        channel.read(request.buffer, request.offset, request, this);
                    }
                } catch (RuntimeException exc) {
                    failed(exc, request);
                }
            }

            @Override
            public void completed(Integer count, Transfer request) {
                if (count == -1 && !writing) {
                    request.completion.complete(
                            request.transferred == 0 ? -1 : request.transferred);
                    return;
                }
                if (count == null || count < 0) {
                    failed(new IOException("Unexpected transfer count"), request);
                    return;
                }
                if (count == 0) {
                    if (++request.emptyCompletions > 5) {
                        failed(new IOException("No I/O progress"), request);
                    } else {
                        submit(request);
                    }
                    return;
                }

                request.emptyCompletions = 0;
                request.transferred += count;
                request.offset += count;

                if (request.buffer.hasRemaining()) {
                    submit(request);
                } else {
                    request.completion.complete(request.transferred);
                }
            }

            @Override
            public void failed(Throwable error, Transfer request) {
                request.completion.completeExceptionally(error);
            }
        }

        new Handler().submit(state);
        return state.completion;
    }

    public static void main(String[] args) throws Exception {
        Path directory = Files.createTempDirectory("async-future-handler-");
        Path file = directory.resolve("message.txt");

        try {
            try (AsynchronousFileChannel channel = AsynchronousFileChannel.open(
                    file,
                    StandardOpenOption.READ,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.CREATE_NEW)) {

                byte[] futureBytes = "Future".getBytes(StandardCharsets.UTF_8);
                int futureWritten = writeAllFuture(
                        channel, ByteBuffer.wrap(futureBytes), 0);
                System.out.println("future-write=" + futureWritten);

                ByteBuffer first = ByteBuffer.allocate(futureBytes.length);
                int futureRead = readAllFuture(channel, first, 0);
                first.flip();
                System.out.println("future-read-bytes=" + futureRead);
                System.out.println("future-text="
                        + StandardCharsets.UTF_8.decode(first));

                byte[] callbackBytes = "|Callback".getBytes(StandardCharsets.UTF_8);
                int handlerWritten = transferWithHandler(channel,
                        ByteBuffer.wrap(callbackBytes), futureBytes.length, true)
                        .get(5, TimeUnit.SECONDS);
                System.out.println("handler-write=" + handlerWritten);

                ByteBuffer second = ByteBuffer.allocate(callbackBytes.length);
                int handlerRead = transferWithHandler(channel, second,
                        futureBytes.length, false).get(5, TimeUnit.SECONDS);
                second.flip();
                System.out.println("handler-read-bytes=" + handlerRead);
                System.out.println("handler-text="
                        + StandardCharsets.UTF_8.decode(second));

                int endOfFile = channel.read(ByteBuffer.allocate(4),
                        futureBytes.length + callbackBytes.length)
                        .get(5, TimeUnit.SECONDS);
                System.out.println("eof=" + endOfFile);
                System.out.println("channel-size=" + channel.size());
            }

            System.out.println("on-disk="
                    + Files.readString(file, StandardCharsets.UTF_8));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(directory);
        }
    }
}
~~~

Compile and run from the directory containing `src/` using JDK 21:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/FutureAndHandlerExample.java
java -cp out demo.FutureAndHandlerExample
~~~

**Exact stdout verified on the default Windows filesystem with Java 21:**

~~~text
future-write=6
future-read-bytes=6
future-text=Future
handler-write=9
handler-read-bytes=9
handler-text=|Callback
eof=-1
channel-size=15
on-disk=Future|Callback
~~~

### 8.1. Interpreting stdout

| Output | Explanation |
| --- | --- |
| `future-write=6` | Future write and loop helper write all 6 bytes at offset 0 |
| `future-read-bytes=6` | Future read retrieves all 6 bytes, not pre-read from `String` |
| `future-text=Future` | `flip()` then UTF-8 decode yields the first part |
| `handler-write=9` | Callback write completes 9 bytes of `"|Callback"` at offset 6 |
| `handler-read-bytes=9` | Callback read retrieves all 9 bytes at offset 6 |
| `handler-text=\|Callback` | Second part matches after decoding |
| `eof=-1` | Attempting read at offset 15 when file is unchanged returns EOF |
| `channel-size=15` | File has 15 bytes: 6 + 9 |
| `on-disk=Future\|Callback` | After closing channel, reading the real file confirms written content |

This is stdout **observed in the test environment**, not a guarantee of completion timing, callback invocation counts, or internal execution order across all providers. The adapter helpers keep the logical result correct when I/O experiences partial completion.

### 8.2. Reading the Future helpers

`writeAllFuture` does not assume one successful `Future.get()` wrote the whole buffer. Each time a positive count is returned, it increments `total`, updates the file offset for the next call, and only touches the buffer after completion. `readAllFuture` handles `-1` specially and returns the bytes read if EOF arrives after a partial read.

Both helpers in the example choose **fail-fast when count is 0** to avoid a non-progressing loop. For systems whose provider temporarily returns 0, retry/backoff and an overall deadline can be used; avoid spinning infinitely.

### 8.3. Reading the CompletionHandler helper

`Transfer` is the **attachment/state** of one logical request, holding:

- The buffer belonging exclusively to that request.
- File offset for the next operation.
- Total completed bytes.
- Count of zero-progress completions to avoid infinite retries.
- An **application-created** `CompletableFuture<Integer>` to pass the outcome to `main`.

The handler invokes `completed` with a count; if bytes remain in the buffer, the handler submits the **next operation** after the prior completion, updating the offset. Once complete, it calls `completion.complete(total)`. On `failed`, it calls `completeExceptionally(error)`; if initiating the operation immediately throws a `RuntimeException`, the code also translates that into a failure so the promise never hangs.

The test program waits on `completion.get(5, TimeUnit.SECONDS)` in `main` to **ensure the write finishes before reading**. In a server that must not block request threads, callers can use `CompletableFuture.thenApply`/`thenCompose` or send messages when completion arrives. Having an adapter return `CompletableFuture` **does not turn the channel's overload signatures into `CompletableFuture`**.

## 9. Thread Pools and Completion Ordering

Java SE 21 `AsynchronousFileChannel` explicitly states:

- The channel is associated with a pool serving I/O and dispatching handlers.
- Handlers run on a thread in the pool associated with the channel.
- If the operation completes immediately and the initiating thread is also a thread of the pool, the callback may execute directly on that thread.
- Multiple reads/writes may be pending on a channel.
- **Neither I/O order nor callback order is guaranteed to match submission order**.
- ByteBuffers used for concurrent I/O are **not safe**; do not access a buffer while its request is pending.

**Anti-example:**

~~~java
ByteBuffer shared = ByteBuffer.allocate(1024);
Future<Integer> a = channel.read(shared, 0L);
Future<Integer> b = channel.read(shared, 4096L);
~~~

This is code **not to use**: two outstanding operations sharing one ByteBuffer. Even though the channel is thread-safe, the buffer does not become thread-safe as a result.

A handler that performs slow processing or calls `Future.get()` can tie up the thread pool and starve other handlers. Keep completion handling brief, then offload heavy work to a bounded/backpressured executor. If multiple threads update shared state, synchronize properly or give each request its own attachment/state.

### 9.1. Overlapping write positions

If two writes targeting the same byte range are concurrently pending, the final result may depend on scheduling; there is no guarantee that the earlier-initiated operation completes first. Design sequential writes or partition **non-overlapping** offset ranges, then aggregate results after each region completes.

### 9.2. Protecting resources

An application can create too many simultaneous Futures/buffers, increasing memory usage and outstanding I/O. Limit pending requests and memory budget. When using a custom executor, manage pool/handler shutdown; do not call `shutdownNow` indiscriminately while data remains to be written. Asynchronous I/O helps decouple work from the caller, **not guarantee higher throughput than sequential `FileChannel` on every filesystem**.

## 10. Timeouts, Cancellation, and Closing the Channel

### 10.1. Timeout is not cancel

`future.get(5, SECONDS)` timing out throws `TimeoutException`, yet I/O **may still be pending**. Do not immediately reuse the buffer or close/retry at the old offset without a state-verification policy. A write may have partially written bytes even though the caller's wait failed.

### 10.2. `Future.cancel(true)` does not guarantee rollback

`AsynchronousChannel` Javadoc warns:

- Cancelling the Future can cause `get()` to throw `CancellationException`.
- Whether the underlying I/O can actually be cancelled is **implementation-dependent**.
- `cancel(true)` **may close the channel** to interrupt; other pending I/O operations may fail with `AsynchronousCloseException`.
- If the implementation cannot guarantee a cancelled operation has not affected bytes, the channel may enter an error state disallowing similar operations.
- Buffers associated with cancelled operations must be handled cautiously; do not reuse them while there is still risk of I/O accessing them.

Do not treat cancellation as transactional rollback or proof that "no bytes were written".

### 10.3. `close()` while requests are pending

`channel.close()` can be called while I/O is outstanding, and the contract causes those operations to fail with `AsynchronousCloseException`. New operations on a closed channel cannot proceed normally.

**Anti-example:**

~~~java
Future<Integer> pending;
try (AsynchronousFileChannel channel =
        AsynchronousFileChannel.open(file, StandardOpenOption.READ)) {
    pending = channel.read(buffer, 0L);
}
int n = pending.get(); // Channel closed before ensuring read finished.
~~~

Do not write flows like this in real code. Keep the channel open until necessary operations produce results, then close it. `isOpen()` is only an observation, not a substitute for handling races if another thread is closing the channel.

### 10.4. `force(boolean)` and durability

`AsynchronousFileChannel.force(boolean metaData)` requests pushing updates to the storage device per filesystem capabilities and contract, but **does not return a Future**. Do not mistake `Future<Integer>.get()` for a guarantee that the file is fsynced/crash-safe. When data is critical, design the timing of `force` calls and appropriate storage/recovery procedures.

## 11. When to Use Future vs CompletionHandler?

| Situation | Suitable Direction |
| --- | --- |
| Want to submit I/O, do independent work briefly, then wait for result | `Future<Integer>` |
| Want a standard timeout while waiting on an operation | `Future.get(timeout, unit)`, remembering I/O might not be cancelled |
| Want a callback to process immediately when I/O completes | `CompletionHandler` |
| Need to attach ID/file offset/buffer per request | `CompletionHandler` with attachment |
| Want `thenCompose`-style composition | Create a `CompletableFuture` adapter from handler |
| Multiple independent I/O operations needing business-order assembly | Separate buffers, coordinate dependencies and state |
| Need full read/write of a logical buffer | Loop Futures on completion or chain callbacks by count |
| Need clear error reporting API | Future via `ExecutionException`; handler via `failed` |
| Very large files, many concurrent operations | Bound concurrency, buffer budget, explicit offsets |
| File may be modified concurrently | Versioning/locking/snapshots beyond I/O results as needed |

**The choice is not "which one is definitely faster".** `Future` is convenient for code that can wait/coordinate; `CompletionHandler` is convenient for event-driven pipelines. Actual performance depends on provider, device, operation count, pool, buffers, and application processing.

## 12. EOF, Partial I/O, and Changing Filesystems

### 12.1. EOF

Read returns `-1` if the read position is **greater than or equal to the file size at the time the read is performed**. If another actor appends/truncates the same file, EOF at one instant does not mean the file will never have data at that offset.

### 12.2. Partial read/write

A successful read may read fewer bytes than the initial `buffer.remaining()`. Same for write. To transfer a full N bytes, you must manage offsets, counts, and buffers across consecutive operations.

Do not write an infinite retry loop when count is 0. In production, define an overall deadline and proper backoff; for example, the Future helper intentionally fails fast while the callback allows up to a few zero completions before failing.

### 12.3. Unicode and file size

`String.length()` counts UTF-16 code units, not bytes written in UTF-8. For Vietnamese, accented characters can take multiple bytes. To read complete UTF-8 content, determine the corresponding byte length rather than using Java string length as the file byte length.

### 12.4. File replacement and concurrent data reads

A file may be truncated, replaced, or written concurrently. A multi-turn read can observe different file states. A completed `Future` only guarantees the specific operation reported a result, **not a transactional snapshot**. If consistent data is required, add versioning, file identity, or provider-appropriate locking/snapshots.

## 13. Common Mistakes

| Mistake | What Is Wrong | Correct Approach |
| --- | --- | --- |
| Calling `get()` immediately and thinking caller doesn't block | `get()` waits for completion | Defer waiting or use handler |
| Assuming handler overload returns Future | It returns `void` | Handle inside callback or custom adapter |
| Casting channel's Future to CompletableFuture | API makes no such promise | Create own promise |
| Treating `completed(n)` as whole buffer transferred | I/O can be partial | Check `hasRemaining()` |
| Treating 0 as EOF | Read EOF is `-1` | Have a no-progress policy |
| Reading/writing buffer while operation pending | Can cause race conditions | Wait for completion before reuse |
| Sharing one buffer across two pending requests | Buffer is not safe | One buffer per request |
| Calling `flip` immediately after calling read | Mutates buffer while I/O unfinished | Only flip after completion |
| Forgetting to advance file offset by count | Duplicate/overwritten data | `offset += count` |
| Assuming two callbacks follow submission order | Not guaranteed | Coordinate business ordering |
| Long blocking inside callback | Starves pool | Keep callbacks short, offload |
| Ignoring `failed` | Outcome gets lost | Propagate errors and clean up |
| Reusing buffer after timeout | I/O might still be running | Manage completion/cancellation |
| Using `cancel(true)` as rollback | I/O may have modified bytes | No atomicity guarantee |
| Closing channel before Future/handler finishes | Pending operations fail | Keep channel open long enough |
| Treating Future write success as fsync | Not a durability contract | Review `force`/OS policy |
| Writing at `size()` offset for concurrent append | Not atomic | Serialize or use append with proper contract |
| Assuming every filesystem supports async I/O identically | Providers differ | Catch errors and test target OS/provider |
| Blindly opening `CREATE`/`TRUNCATE_EXISTING` on user files | Easily wipes existing data | Use `CREATE_NEW` or explicit policy |

## 14. Exercises with Answers

**Q1.** What type does `channel.read(buffer, 0L)` return?

**Answer:** `Future<Integer>`. `get()` yields the byte count read, or `-1` on EOF.

**Q2.** Does `channel.read(buffer, 0L, attachment, handler)` return a `Future`?

**Answer:** No. It returns `void`; the outcome is passed to `completed` or `failed`.

**Q3.** A write Future completed with count 4, but the original buffer had 10 bytes. Can you conclude 10 bytes were written?

**Answer:** Not yet. 6 bytes remain; if full write is required, continue at original file offset plus 4 after the previous operation completes.

**Q4.** Can `Future.get()` block?

**Answer:** Yes. The API initiates asynchronously, but `get()` waits for completion.

**Q5.** `get(5, TimeUnit.SECONDS)` throwing `TimeoutException` means I/O was cancelled?

**Answer:** No. It only limits how long the caller waits.

**Q6.** When reading, what does `count == -1` mean?

**Answer:** EOF at the read position at the time that operation was performed; not an `IOException`.

**Q7.** Why not reuse a ByteBuffer for two pending read operations?

**Answer:** The contract does not guarantee buffer safety under concurrent I/O, and the buffer must not be accessed before completion.

**Q8.** What is the role of `attachment`?

**Answer:** Holds request-specific context, such as ID, offset, buffer, and promise, so a shared handler can still distinguish each operation.

**Q9.** Are callbacks of two reads/writes guaranteed to run in initiation order?

**Answer:** No. You must coordinate if dependencies exist.

**Q10.** If a Future is cancelled with `true`, is it certain no bytes were written to the file?

**Answer:** No. Cancelling underlying I/O is implementation-specific; the channel may close or error, and already-written bytes are not rolled back.

**Q11.** Does `AsynchronousFileChannel.force(true)` return a Future?

**Answer:** No. `force` is a synchronous operation with its own contract; do not confuse it with read/write results.

**Q12.** In the demo, why does the final file have size 15?

**Answer:** `"Future"` (6 UTF-8 bytes) plus `"|Callback"` (9 bytes) = 15. Not because any callback had to run 9 times.

**Q13.** How do you use `thenCompose` with callback I/O?

**Answer:** Create an application `CompletableFuture` adapter, completing it via `complete` or `completeExceptionally` inside the handler. Do not cast the channel's Future.

**Q14.** Why must the channel remain open while I/O is pending?

**Answer:** Closing can cause outstanding operations to fail with `AsynchronousCloseException`; buffer/result safety is not assured if the caller abandons it.

**Q15.** Is calling `channel.write(buffer, channel.size())` an atomic append?

**Answer:** No. Two writers can read the same size and overwrite each other's regions. You need serialization or an append API with the right contract.

## 15. Checklist Before Production Use

- [ ] Choose the right Future or CompletionHandler overload; do not guess return types.
- [ ] Every operation passes `filePosition >= 0`; the channel has no shared current position.
- [ ] Ensure the channel has `READ`/`WRITE` and open options do not accidentally erase files.
- [ ] Each pending I/O owns its own buffer; do not touch the buffer until completion.
- [ ] Handle partial I/O, `-1` EOF, and zero-progress count 0.
- [ ] Call `flip()` at the right time before decoding a read buffer.
- [ ] When using Future, understand `get` can block and timeout does not cancel the operation.
- [ ] Catch `InterruptedException`/`ExecutionException`/`TimeoutException`/`CancellationException`.
- [ ] When using handler, implement both `completed` and `failed`, with clear attachment.
- [ ] Do not rely on completion ordering of independent operations.
- [ ] Do not block long inside the completion pool; use a separate executor/backpressure when needed.
- [ ] Do not cast the default Future to CompletableFuture.
- [ ] Keep the channel open until critical operations have been handled.
- [ ] Exercise caution when cancelling/closing outstanding operations, especially regarding buffers and potentially modified data.
- [ ] Do not treat completed bytes as a durability guarantee; consider `force`.
- [ ] Test on the target provider; concurrently modified files may require snapshots/locking.
- [ ] Use only NIO.2 and APIs still supported on modern JDKs, adhering to the Special Note.

## 16. Official Documentation

- [Java SE 21 — AsynchronousFileChannel](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousFileChannel.html): Future or CompletionHandler `read`/`write`, file positions, pool, buffer safety, close/force/size.
- [Java SE 21 — AsynchronousChannel](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousChannel.html): cancellation, `AsynchronousCloseException`, two I/O models.
- [Java SE 21 — CompletionHandler](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/CompletionHandler.html): `completed` and `failed` callbacks, generics `V,A`.
- [Java SE 21 — Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html): `get`, `isDone`, `isCancelled`, and `cancel`.
- [Java SE 21 — CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html): application-built callback/composition adapter.
- [Java SE 21 — ByteBuffer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/ByteBuffer.html): position/limit/remaining/flip/wrap/allocate.
- [Java SE 21 — StandardOpenOption](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/StandardOpenOption.html): READ/WRITE/CREATE_NEW and file open options.

**Conclusion:** `AsynchronousFileChannel` offers two ways to consume results from the same kind of I/O: **Future** to check/wait for results when the caller decides, and **CompletionHandler** to receive callbacks with attachments. Whichever you choose, you must manage **offsets, ByteBuffers, actual bytes transferred, EOF, errors, cancellation, and channel lifecycle**. An asynchronous API only enables better coordination; correctness and performance still depend on how you orchestrate requests, the provider, and resource limits.
