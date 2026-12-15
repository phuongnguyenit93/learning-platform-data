# Reading and Writing Files or Serving Connections with Asynchronous Channels in Java (NIO.2)

## 1. Objectives and Scope of Use

In Java applications, an I/O task often needs to wait for data from disk or a socket. The **asynchronous channels** API in `java.nio.channels` lets you **initiate an operation** and receive the result later, rather than forcing the calling thread to block directly inside `read`, `write`, or `accept`.

This practice combines two cases that remain relevant in modern Java:

- **Files:** `AsynchronousFileChannel` reads/writes a `Path` using **explicit byte positions**.
- **TCP connections:** `AsynchronousServerSocketChannel` accepts clients and `AsynchronousSocketChannel` connects and reads/writes streams using `CompletionHandler` or `Future`.

These are NIO.2 APIs available since Java 7 and still supported. Examples compile on **Java 17+** using only the JDK standard library. They demonstrate asynchronous mechanics, buffer control, partial I/O handling, resource closing, and data bounds; they do not promote this model as the sole approach or always faster than every other I/O solution.

**After this lesson, you will be able to:**

1. Distinguish *initiating asynchronous I/O* from calling `Future.get()` to **wait synchronously**.
2. Use `ByteBuffer` properly with `position`, `limit`, `flip`, and `hasRemaining()`.
3. Read/write files by offset, handling EOF and transfers returning fewer bytes than requested.
4. Build a single-client loopback TCP server with `accept`, `read`, `write`, and success/failure callbacks.
5. Use a **framed** TCP protocol (length + payload) rather than assuming every `read` delivers a complete message.
6. Evaluate cancellation, timeouts, backpressure, lifecycle, and virtual-thread alternatives.

## 2. Two Ways to Receive Results: Future and CompletionHandler

`AsynchronousChannel` offers two API patterns:

~~~java
// Pattern 1: returns a Future immediately; result arrives later.
Future<Integer> pending = channel.read(buffer, position);
int bytesRead = pending.get(); // Waits; calling thread blocks here.

// Pattern 2: completion or failure callback.
channel.read(buffer, position, buffer, new CompletionHandler<Integer, ByteBuffer>() {
    @Override
    public void completed(Integer count, ByteBuffer target) {
        // Use count and target once I/O completes.
    }

    @Override
    public void failed(Throwable error, ByteBuffer target) {
        // Handle or propagate error; release resources as needed.
    }
});
~~~

*The snippet above only illustrates the `AsynchronousFileChannel` API, assuming `channel` is an open file channel, `buffer` is a `ByteBuffer`, and `Future`/`CompletionHandler` are imported. The complete standalone program is in Section 6.*

| Approach | Strengths | Caveats |
| --- | --- | --- |
| `Future<V>` | Easy to integrate into sequential control flow, check `isDone()`, or wait with timeout | `get()` blocks the **calling thread**; calling it immediately after every operation negates async non-blocking benefits |
| `CompletionHandler<V,A>` | Callback invoked on completion without blocking the initiating thread | Requires managing state, buffers, errors, and channel closure; keep callbacks short and non-blocking |
| `CompletableFuture` wrapping callbacks | Useful for chaining `thenCompose`/`whenComplete` and centralizing error flow | NIO.2 does not natively return `CompletableFuture` across all APIs; needs a custom adapter or library |

**Two common misconceptions:**

- "Async API" does not mean "every step is non-blocking": `Future.get()` still blocks a thread waiting for completion, even though the operation started asynchronously.
- "Async file" does not guarantee the OS kernel provides native asynchronous disk I/O on every OS/provider. Implementations may use a thread pool to serve I/O; measure real throughput and latency before choosing.

A `CompletionHandler` receives an **attachment** object passed by the caller, useful for carrying context into the callback. For files, you can pass the `ByteBuffer` itself as shown above. Channel-group completions typically run on the group's thread pool; **never assume** callbacks run on the thread that initiated the operation.

## 3. Fundamentals to Understand Before Coding

### 3.1. ByteBuffer holds state, not just a `byte[]`

A `ByteBuffer` has these properties:

- `capacity`: fixed maximum size.
- `position`: index where the next read or write occurs.
- `limit`: boundary of the active region.
- `remaining()` = `limit - position`: bytes left in the current state.

Common workflow:

~~~text
Reading data from channel into buffer:
  clear() or fresh buffer -> channel.read(buffer)
  -> wait or receive completion -> flip()
  -> decode, parse, or extract data

Writing data from buffer to channel:
  put(...) -> flip() -> channel.write(buffer)
  -> if hasRemaining(), continue writing remaining bytes
~~~

`flip()` switches a buffer from write mode to read mode: it sets `limit` to the current position and resets `position` to 0. `clear()`/`compact()` **do not erase bytes from memory**; they only adjust pointers, so never reuse buffers holding sensitive data without appropriate clearing policies.

**Never modify or reuse a buffer while an operation is pending.** Asynchronous read/write methods may mutate `position` and byte contents after the call returns. Only reuse a buffer upon receiving completion; never let two concurrent operations mutate the same buffer without explicit synchronization and disjoint regions.

### 3.2. One read/write does not equal one message

- `read` returns the actual bytes read; this can be fewer than `remaining()`.
- `write` returns the actual bytes written; if bytes remain in the buffer, continue writing until `!buffer.hasRemaining()`.
- Socket `read` returns **-1** when the peer closed its write side and no data remains; if a frame is incomplete, that is a protocol error.
- TCP is a **byte stream** and does not preserve message boundaries created by each `write`. One message may split across multiple `read` calls; multiple messages may also arrive in a single buffer.
- `accept` only accepts a **connection**; it does not transfer data or handle the entire session.

This example uses simple framing: **4 big-endian bytes specifying body length**, followed by that many UTF-8 bytes. `ByteBuffer` defaults to `ByteOrder.BIG_ENDIAN`; if changing protocols, specify byte order explicitly on both ends. Client and server must validate length before allocating buffers.

## 4. AsynchronousFileChannel: Byte Position Is a Mandatory Argument

Opening a file:

~~~java
try (AsynchronousFileChannel file = AsynchronousFileChannel.open(
        path,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE,
        StandardOpenOption.CREATE)) {
    // File channel closes automatically on exiting try.
}
~~~

*Illustrative snippet with `Path path` and imports `java.nio.file.StandardOpenOption`, `java.nio.channels.AsynchronousFileChannel`.*

Key characteristics:

1. **No shared file cursor.** Each `read(buffer, position)` / `write(buffer, position)` requires an explicit **long byte offset** starting at 0. Do not confuse the file offset with `ByteBuffer.position()`: one tracks position in the *file*, the other tracks position in the *buffer*.
2. **Advance offset by actual bytes transferred**, not by preset buffer size. If 100 bytes are written out of a 512-byte batch, use `filePosition + 100` next.
3. `read` can return `-1` at or past EOF; negative positions are invalid.
4. Multiple operations may be outstanding on a file channel, with **no completion-order guarantee**. Overlapping writes to the same region or concurrent buffer reuse easily corrupt data.
5. `AsynchronousFileChannel.open(path, options, executor, attrs...)` allows supplying an `ExecutorService`; unlike `AsynchronousChannelGroup` used by socket channels. If omitted, the implementation uses a system-dependent default pool.
6. `file.force(true)` can request syncing data/metadata to storage per the API contract, though it can block and add latency; not every async write is immediately durable on disk when the application receives completion.

**Updating files safely:** to replace an entire file, one option is writing to a temporary file, awaiting all pending writes, calling sync/force according to durability needs, closing the channel, and using `Files.move(...)` per system policy and atomic-move support. Do not overwrite production config files in place merely because the API is labeled "asynchronous".

## 5. AsynchronousServerSocketChannel and AsynchronousSocketChannel

A **server socket** starts unbound; call `bind` then `accept`:

~~~java
try (AsynchronousServerSocketChannel server = AsynchronousServerSocketChannel
        .open().bind(new InetSocketAddress(InetAddress.getLoopbackAddress(), 0))) {
    // Port 0: OS assigns an ephemeral port for loopback demo.
    Future<AsynchronousSocketChannel> accepted = server.accept();
    // accepted.get() waits if you choose the Future model.
}
~~~

*API illustration snippet assuming relevant imports. Not a complete server since there is no client and the accepted channel is not closed; the full example is in Section 6.*

**Distinguishing the two channel types:**

- `AsynchronousServerSocketChannel`: only `bind` and `accept`. A multi-client server must **re-arm** a new `accept` after each completion; **never** keep two `accept` calls outstanding on the same server, which triggers `AcceptPendingException`.
- `AsynchronousSocketChannel`: TCP connection (client or server-accepted peer), `read` and `write`. A channel normally permits **one pending read and one pending write** concurrently, but not two pending reads or two pending writes: doing so triggers `ReadPendingException` / `WritePendingException`.
- Asynchronous `connect` on the client; `Future<Void>` lets you wait for completion or receive failures. Never call read/write as if connected before `connect` succeeds.
- The `failed(Throwable, attachment)` callback handles failures including peer resets, closed channels, or failed pending operations; never assume only `completed` runs.
- Once finished, close accepted peer and client channels. Closing the server does not automatically close or finish already accepted client sessions.

**Threading:** socket channels can belong to an `AsynchronousChannelGroup`, which manages completion dispatch and its thread pool. For small demos, the default group suffices. In real systems, a dedicated group helps manage lifecycle and thread policies, though thread counts, CPU quotas, and callback durations should be benchmarked. Never run heavy tasks (large parsing, synchronous DB queries, CPU-bound crypto) inside completion handlers.

## 6. Complete Java 17+ Program: File + TCP Echo

The program below runs two exercises sequentially:

- **File section:** creates a temp file, writes a string via `AsynchronousFileChannel.write(...)`, waits on `Future` with timeout, then reads it back in chunks using exact offsets; cleans up the temp file.
- **TCP section:** opens a server on **loopback** with an ephemeral port, accepts exactly one client via callback; both sides exchange a 4-byte length-prefixed payload frame. Helpers `readFully`/`writeFully` use callbacks to resume partial transfers.
- Main/test client uses `get(5, TimeUnit.SECONDS)` so the demo runs sequentially and never hangs forever. **This is a blocking wait on the main thread**; the peer-handling callbacks operate via asynchronous completion. In a real application server, never call `get()` on a completion handler thread.

**Save to `AsyncNioDemo.java`:**

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.channels.AsynchronousServerSocketChannel;
import java.nio.channels.AsynchronousSocketChannel;
import java.nio.channels.CompletionHandler;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class AsyncNioDemo {
    private static final int MAX_FRAME = 64 * 1024;
    private static final String MESSAGE = "Hello async NIO.2";

    public static void main(String[] args) throws Exception {
        demoFile();
        demoTcp();
    }

    private static void demoFile() throws Exception {
        Path path = Files.createTempFile("async-nio2-", ".txt");
        try {
            try (AsynchronousFileChannel file = AsynchronousFileChannel.open(
                    path, StandardOpenOption.READ, StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                byte[] data = MESSAGE.getBytes(StandardCharsets.UTF_8);
                ByteBuffer src = ByteBuffer.wrap(data);
                long position = 0L;
                while (src.hasRemaining()) {
                    int n = file.write(src, position).get(5, TimeUnit.SECONDS);
                    if (n <= 0) throw new IOException("File write made no progress");
                    position += n;
                }

                ByteBuffer dst = ByteBuffer.allocate(data.length);
                position = 0L;
                while (dst.hasRemaining()) {
                    int n = file.read(dst, position).get(5, TimeUnit.SECONDS);
                    if (n < 0) throw new EOFException("Unexpected file EOF");
                    if (n == 0) continue;
                    position += n;
                }
                dst.flip();
                System.out.println("File: " + StandardCharsets.UTF_8.decode(dst));
            }
        } finally {
            Files.deleteIfExists(path);
        }
    }

    private static CompletableFuture<Void> readFully(
            AsynchronousSocketChannel channel, ByteBuffer dst) {
        CompletableFuture<Void> done = new CompletableFuture<>();
        if (!dst.hasRemaining()) {
            done.complete(null);
            return done;
        }
        CompletionHandler<Integer, Void> callback = new CompletionHandler<>() {
            @Override
            public void completed(Integer n, Void unused) {
                if (n < 0) {
                    done.completeExceptionally(new EOFException("Socket closed mid-frame"));
                } else if (dst.hasRemaining()) {
                    channel.read(dst, null, this);
                } else {
                    done.complete(null);
                }
            }

            @Override
            public void failed(Throwable error, Void unused) {
                done.completeExceptionally(error);
            }
        };
        channel.read(dst, null, callback);
        return done;
    }

    private static CompletableFuture<Void> writeFully(
            AsynchronousSocketChannel channel, ByteBuffer src) {
        CompletableFuture<Void> done = new CompletableFuture<>();
        if (!src.hasRemaining()) {
            done.complete(null);
            return done;
        }
        CompletionHandler<Integer, Void> callback = new CompletionHandler<>() {
            @Override
            public void completed(Integer n, Void unused) {
                if (n < 0) {
                    done.completeExceptionally(new EOFException("Socket closed on write"));
                } else if (src.hasRemaining()) {
                    channel.write(src, null, this);
                } else {
                    done.complete(null);
                }
            }

            @Override
            public void failed(Throwable error, Void unused) {
                done.completeExceptionally(error);
            }
        };
        channel.write(src, null, callback);
        return done;
    }

    private static CompletableFuture<Void> echoOneFrame(AsynchronousSocketChannel peer) {
        ByteBuffer header = ByteBuffer.allocate(Integer.BYTES);
        return readFully(peer, header).thenCompose(unused -> {
            header.flip();
            int length = header.getInt();
            if (length < 0 || length > MAX_FRAME) {
                return CompletableFuture.failedFuture(new IOException("Invalid frame length"));
            }
            ByteBuffer payload = ByteBuffer.allocate(length);
            return readFully(peer, payload).thenCompose(ignored -> {
                payload.flip();
                ByteBuffer response = ByteBuffer.allocate(Integer.BYTES + length);
                response.putInt(length).put(payload).flip();
                return writeFully(peer, response);
            });
        });
    }

    private static void demoTcp() throws Exception {
        try (AsynchronousServerSocketChannel server = AsynchronousServerSocketChannel
                .open().bind(new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel client = AsynchronousSocketChannel.open()) {
            CompletableFuture<Void> served = new CompletableFuture<>();
            server.accept(null, new CompletionHandler<AsynchronousSocketChannel, Void>() {
                @Override
                public void completed(AsynchronousSocketChannel peer, Void unused) {
                    echoOneFrame(peer).whenComplete((ignored, error) -> {
                        try {
                            peer.close();
                        } catch (IOException closeError) {
                            if (error == null) {
                                served.completeExceptionally(closeError);
                                return;
                            }
                        }
                        if (error == null) served.complete(null);
                        else served.completeExceptionally(error);
                    });
                }

                @Override
                public void failed(Throwable error, Void unused) {
                    served.completeExceptionally(error);
                }
            });

            client.connect(server.getLocalAddress()).get(5, TimeUnit.SECONDS);
            byte[] data = MESSAGE.getBytes(StandardCharsets.UTF_8);
            ByteBuffer request = ByteBuffer.allocate(Integer.BYTES + data.length);
            request.putInt(data.length).put(data).flip();
            writeFully(client, request).get(5, TimeUnit.SECONDS);

            ByteBuffer replyHeader = ByteBuffer.allocate(Integer.BYTES);
            readFully(client, replyHeader).get(5, TimeUnit.SECONDS);
            replyHeader.flip();
            int replyLength = replyHeader.getInt();
            if (replyLength < 0 || replyLength > MAX_FRAME) {
                throw new IOException("Invalid reply frame length");
            }

            ByteBuffer reply = ByteBuffer.allocate(replyLength);
            readFully(client, reply).get(5, TimeUnit.SECONDS);
            reply.flip();
            System.out.println("TCP echo: " + StandardCharsets.UTF_8.decode(reply));
            served.get(5, TimeUnit.SECONDS);
        }
    }
}
~~~

### Compile and Run

Requires JDK 17+ and an environment permitting loopback TCP sockets:

~~~bash
javac -encoding UTF-8 --release 17 AsyncNioDemo.java
java AsyncNioDemo
~~~

**Stdout on successful run:**

~~~text
File: Hello async NIO.2
TCP echo: Hello async NIO.2
~~~

The program creates a temp file via `Files.createTempFile` and deletes it in `finally`, so you do not need to supply paths or ports. **The demo does not listen on the Internet**: the server binds only to loopback, selects a free ephemeral port, serves **exactly one** connection, and exits.

If run inside a sandbox or CI blocking sockets/networking, the TCP part may fail due to environment permissions; that does not mean NIO.2 was removed. In real applications, protect `server.getLocalAddress()`, bind policy, and socket permissions per deployment design.

### Reading the Program by Event Flow

~~~text
main
  |
  +--> demoFile: write Future -> get -> advance file offset
  |                 -> read Future -> get -> flip -> decode
  |
  +--> demoTcp: server.bind(loopback, ephemeral port)
                 |
                 +--> server.accept(..., handler)  [initiates, does not block]
                 |
                 +--> client.connect(...).get     [main awaits connection]
                 +--> writeFully(request).get     [main awaits response]
                 |
                 +--> server callback receives peer
                        -> readFully(4-byte header)
                        -> validate length <= MAX_FRAME
                        -> readFully(payload)
                        -> writeFully(header + payload)
                        -> close peer + complete served
                 |
                 +--> client reads header/payload -> decode
                 +--> served.get -> close client/server
~~~

**Why do helpers use `hasRemaining()`?** A socket can complete a single read/write with fewer bytes than requested, so helpers reissue the operation until the buffer fills/drains. When a peer closes mid-frame, `readFully` errors instead of decoding truncated data. A completed write **does not mean** the remote application already processed the data; it only reflects bytes accepted by the sending subsystem.

**Why a 64 KiB cap?** Prevents a client from sending an enormous length value that tricks the server into an out-of-memory `ByteBuffer.allocate(length)`. This cap suits the demo; production requires budgets tied to protocol, total connections, queues, and memory capacity.

## 7. Scaling from One Connection to a Real Server

The code above accepts one client for learning purposes. For a multi-client server, build an asynchronous `accept` loop:

1. Bind once; keep a `running` flag.
2. Call `accept` **once**.
3. On `completed(peer)`, check `running` and **register the next `accept`** before or according to load-limiting policy; then handle `peer` independently.
4. Each peer keeps isolated protocol state: header, payload, buffers, timeouts, socket, bytes read/written, close state.
5. On shutdown, stop accepting, close listener socket, finish or cancel sessions per grace period, and close all accepted channels plus application-owned group/executor resources.

**Never** have two `accept` calls outstanding simultaneously on one server channel. A re-arm strategy must ensure the previous accept completed when the callback runs before requesting the next one. When capping concurrent peers, pause issuing the next accept as backpressure and resume when capacity returns.

### 7.1. Never issue two concurrent reads on one socket

One pending read and one pending write per `AsynchronousSocketChannel` means:

- Finish reading the header before starting to read the body—never issue two concurrent reads on the same channel.
- When sending multiple responses, maintain a per-peer **write queue** to send sequentially and preserve frame order; two threads calling `write` in parallel can cause `WritePendingException`, interleaved bytes, or corrupted framing.
- One read and one write can remain pending simultaneously for full-duplex communication, with clear buffer and lifecycle ownership for each direction.
- In high-publish workloads, an unbounded queue is a **load-driven memory leak** even without classical object leaks. Cap bytes/connection or total connections, pause reads, throttle producers, or close sessions per policy when limits are exceeded.

### 7.2. Handling timeouts, cancellation, and shutdown

- `Future.get(timeout, unit)` only bounds **the caller's wait**. When `TimeoutException` is thrown, the underlying operation is not guaranteed to have stopped. Apply cancellation/close or API-level I/O timeouts and cleanup policies.
- `Future.cancel(...)` does not guarantee canceling an OS-level I/O operation. Javadoc allows channel state after cancellation to be implementation-specific; do not assume the channel remains reusable as before.
- `AsynchronousSocketChannel.read/write` also has overloads taking a timeout directly alongside a handler; choose deadlines per connection/phase. Timeout termination requires logging/cleanup rather than leaving peers dangling forever.
- When `close()` is called while operations are pending, they may fail with `AsynchronousCloseException` or related errors. During normal shutdown, distinguish intentional close errors from real network failures in logs.
- With a custom `AsynchronousChannelGroup`, `shutdown()` initiates an orderly stop without immediately closing open channels; the group terminates only after channels close and callbacks finish. `shutdownNow()` closes channels in the group. Call `awaitTermination` on a shutdown manager thread, **never block completion handlers**.
- Never tie up executor threads in a `while(true)`/`sleep` loop to "wait" for I/O; callbacks and provider readiness drive state transitions.

### 7.3. Never block completion handlers

Group callbacks usually run on the group's thread pool; some completions may even run inline on a pool thread if I/O finishes immediately. Consequence: **do not run blocking tasks, CPU-heavy work, or `get()` inside callbacks**. For heavy parsing, compression, DB queries, or cryptography, offload to a business-work executor and resume the state machine upon completion.

`CompletableFuture.thenCompose`/`whenComplete` may execute inline on the thread completing the future rather than always hopping to another worker. When post-completion work is heavy, use `thenApplyAsync`/`thenComposeAsync` with a managed executor and bounded work queues as needed. Avoid blindly using the common pool when capacity control and graceful shutdown matter.

## 8. Proper Error Handling: EOF, Partial I/O, Protocol, and Resource Cleanup

| Scenario | Observed behavior | Handling |
| --- | --- | --- |
| File read hits EOF | `read` returns `-1` | If expecting required bytes, throw `EOFException`; if reading to normal end of file, finish loop. |
| Partial file/socket write | Bytes written fewer than initial `remaining` | Keep buffer and advance file offset by actual bytes written, or reissue socket write until `!hasRemaining()`. |
| Socket peer closes mid-frame | `readFully` sees `-1` before buffer fills | Treat frame as invalid, close peer; do not decode truncated body. |
| Negative/oversized frame length | 4-byte header out of bounds | Reject request before allocating payload to prevent memory exhaustion. |
| Peer disconnects mid-write | `failed` callback or channel close error | Fail the session, release buffers/socket, do not retry infinitely on a broken connection. |
| Overlapping read/write on same socket | `ReadPendingException` / `WritePendingException` | Use a state machine or queue with at most one pending operation per direction. |
| Channel closed while pending | Pending operation completes with exception | Coordinate shutdown, check `isOpen()` where helpful while still handling races. |
| Timeout or task cancellation | Wait expires while operation may remain active | Enforce close/cancel policy so callbacks/futures do not leak resources. |
| Handler failure | Callback throws or fails | Fail the future/session, log with context, close with clear ownership; never let an exception break the accept loop. |

**Ownership note:** in the sample program, try-with-resources owns server/client and the callback closure owns the accepted peer; `Files.deleteIfExists` sits in `finally`. In production, extract a session object so success, error, timeout, and shutdown paths all pass through one idempotent cleanup function.

**Path-safety note:** never pass client-supplied filenames straight to `Path.of(...)` without enforcing root containment, traversal checks, symlink rules, and permissions. The demo only uses system-created temp files and accepts no paths from the network. Internet-facing servers also need concurrent client limits, TLS or protected endpoints, business authorization, timeouts, and payload limits.

## 9. Performance and When to Choose Another Approach

### 9.1. Async does not automatically guarantee faster than blocking

Non-blocking I/O initiation lets one thread coordinate many operations, especially across numerous sockets. However, it incurs overhead from callbacks, context switching, buffer lifecycles, queues, and pools; for small files or a single connection, synchronous code can be simpler and more efficient.

Practical options:

| Option | Appropriate when | Trade-offs |
| --- | --- | --- |
| `Files.readAllBytes`, `Files.writeString` | Small files, sequential processing, no need to overlap I/O | Blocks thread; `readAllBytes` holds whole file in RAM; file-size limits. |
| Synchronous `FileChannel` | Offset file I/O or controlled memory mapping | Caller thread may wait for I/O; clean and easy to test. |
| `AsynchronousFileChannel` | Multi-operation file pipelines with callbacks or overlapped work, backed by measurements | No implicit cursor; must manage offsets, buffers, completions, and executor. |
| `SocketChannel` + `Selector` | Controlled non-blocking NIO event loop | Manual readiness/interest-ops management; different model from completion handlers. |
| `AsynchronousSocketChannel` | Callback-driven server/client handling many async sessions | Complex state machines, partial I/O, backpressure, and lifecycles. |
| Blocking sockets on **virtual threads (Java 21+)** | Many sessions wanting readable sequential code in a virtual-thread runtime | Still needs framing, timeouts, resource caps; must check pinning, libraries, and real I/O profile. |

**Virtual threads** are a valid modern choice for many I/O-bound servers. They do not speed up CPU-bound computation and do not replace memory/connection governance. There is no rule mandating "use asynchronous channels because they sound newer"; prefer the model with appropriate complexity and measure real outcomes.

### 9.2. Metrics to Benchmark

- Throughput (messages/s or bytes/s), p95/p99 end-to-end latency, and concurrent connections.
- CPU across business work + worker/completion threads, thread counts, and context switches.
- Heap/RSS, retained/queued buffers, allocation rate, and GC pauses.
- Storage read/write rates and p95/p99 disk latency; warm vs. cold filesystem caches.
- Backpressure: pending writes, queue length, slow peers, timeout/EOF rates, disconnect rates.
- When comparing, hold workload, message sizes, concurrency, hardware, OS, JDK, memory limits, and warm-up constant.

A single loopback test with a tiny payload **is not an Internet server capacity benchmark**. It verifies correctness and API paths. Production architectures require load tests covering message size distributions, slow clients, malformed data, packet segmentation, and load limits.

## 10. Tiered Extension Exercises

1. **Multi-block file reading:** open a file read-only, fetch `size()`, split into non-overlapping byte ranges, write a callback per block, and reassemble results **by offset** rather than completion order. Bound the number of outstanding blocks.
2. **Transferring large files:** avoid `Files.readAllBytes` for large files; read chunks into a managed buffer, write to the socket with backpressure, and read the next chunk only after the previous write finishes.
3. **Multiple clients:** re-arm `accept`, create isolated sessions, bound connection counts and write queues; close all sessions cleanly on shutdown.
4. **Rejecting malformed frames:** send negative or huge header lengths; verify the server does not allocate a buffer of that size, closes the peer, and leaves other connections unaffected.
5. **Partial transfers:** send the header byte-by-byte and split the payload across multiple writes from a test client; verify the server still reassembles one frame. Never patch a server based on assuming `read` always fills the buffer.
6. **Timeouts/disconnects:** connect without sending a body, or close after sending 2 of 4 header bytes; verify the session fails cleanly without retaining queues/peers forever.
7. **Architecture comparison:** for the same protocol, try blocking sockets + virtual threads on JDK 21+, then compare p99 latency/throughput/RSS at equal concurrency. Never compare line counts alone.

## 11. Common Mistakes to Avoid

1. **Assuming `Future.get()` is non-blocking:** the operation may be async, yet `get` blocks the calling thread.
2. **Forgetting to advance file offset after a partial write:** loops overwrite or duplicate data.
3. **Decoding a buffer before `flip()`:** yields empty results, unwritten bytes, or wrong bounds.
4. **Closing/reusing a buffer while an operation is pending:** undefined data because I/O mutates the buffer after the call returns.
5. **Assuming one socket read equals one message:** TCP does not preserve message boundaries; framing is required.
6. **Ignoring `-1` / partial EOF:** hangs waiting or treats truncated payloads as valid messages.
7. **Skipping frame-length validation:** malicious clients can trigger massive allocations.
8. **Issuing two concurrent accepts/reads/writes in the same direction on one channel:** causes pending exceptions and hard-to-control state flow.
9. **Running heavy work inside completion handlers:** saturates the I/O pool and inflates latency.
10. **Leaving queues and client counts unbounded:** producer speed outpaces writes, growing memory without bound.
11. **Waiting with a timeout without cleaning up the operation:** caller stops waiting while channel/buffer stay pending.
12. **Forgetting to close accepted peers, server, or executor/group:** leaks resources and keeps threads alive.
13. **Assuming async file APIs always mean native kernel AIO:** implementation/provider differences must be measured.
14. **Overusing async for simple tasks:** blocking APIs or virtual threads are often clearer and easier to maintain.

## 12. Implementation Checklist

- [ ] Right channel chosen: file, client socket, or server socket.
- [ ] For files: every operation passes a valid byte offset; updated by **actual bytes transferred**.
- [ ] For sockets: framing in place, length validated, reads/writes loop until buffer completion.
- [ ] At most one pending read and one pending write per socket; `accept` re-armed safely.
- [ ] Buffers never reused while I/O is outstanding; UTF-8 decoded only after `flip()`.
- [ ] Success, failure, timeout, cancellation, EOF, and shutdown all lead to explicit cleanup.
- [ ] Callbacks stay short without `get()`/DB/heavy I/O; connection counts and queues are bounded.
- [ ] Tested on loopback, fragmented payloads, mid-frame peer close, and malformed data.
- [ ] For real servers: network protection, resource caps, observability, and graceful shutdown included.
- [ ] Blocking I/O / virtual threads evaluated if they meet the same SLO with lower complexity.

## 13. Official Reference APIs Still Applicable

- [Oracle JDK 25 — `AsynchronousChannel`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/AsynchronousChannel.html): `Future`, `CompletionHandler`, canceling/closing channels.
- [Oracle JDK 25 — `AsynchronousFileChannel`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/AsynchronousFileChannel.html): explicit file positions, read/write, force, thread pools.
- [Oracle JDK 25 — `AsynchronousServerSocketChannel`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/AsynchronousServerSocketChannel.html): bind, accept, single pending accept.
- [Oracle JDK 25 — `AsynchronousSocketChannel`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/AsynchronousSocketChannel.html): connect, read/write, pending operations, timeouts.
- [Oracle JDK 25 — `AsynchronousChannelGroup`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/AsynchronousChannelGroup.html): thread pools, completion handlers, shutdown/awaitTermination.
- [Oracle JDK 25 — `ByteBuffer`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html): position/limit/flip/compact.
- [Oracle — Virtual Threads (JDK 21+)](https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html): sequential-style synchronous execution option for high-concurrency I/O applications.

**Conclusion:** Asynchronous channels let you **initiate I/O and receive results later**; the hardest part is not calling `read` or `write`, but managing **actual bytes transferred, buffers, state machines, errors, and resource lifecycles**. For both files and sockets, always stay clear on what is a blocking future wait versus a completion handler, and choose the architecture based on workload characteristics rather than API names.
