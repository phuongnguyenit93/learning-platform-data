# Java 7 — Asynchronous Network Channels: Pending Read/Write States and Buffer Access Constraints

## 1. The Practical Problem

A Java server using `AsynchronousSocketChannel` may call `read(buffer)` and receive a `Future<Integer>` **before** any byte arrives from the client. At that moment, the read is **pending** (*outstanding/pending operation*). If the code immediately initiates a second read on the **same socket channel**, Java may throw:

```text
java.nio.channels.ReadPendingException
```

If the program submits a new write command while the previous write has not yet completed, the corresponding exception is:

```text
java.nio.channels.WritePendingException
```

This does **not** mean "only one thread can access the channel": `AsynchronousSocketChannel` is designed to be safe for concurrent use by multiple threads, yet its contract limits each channel to **at most one pending read and at most one pending write**. **One read and one write may be pending at the same time** — a useful *full-duplex* feature for TCP.

At the same time, the `ByteBuffer` passed to an asynchronous operation must be protected: **do not read/write/mutate that buffer's state until the I/O operation completes**. If the caller invokes `flip()`, `clear()`, `put()`, or reuses the buffer while a read/write is still pending, the program may observe corrupted data or suffer data races between threads.

This lesson belongs to **Asynchronous Network Channels** (Java NIO.2) and focuses specifically on two topics:

- **Pending read/write states**: the one-read + one-write rule, `ReadPendingException`, `WritePendingException`, plus `AcceptPendingException` on the listener and completion management.
- **Buffer access constraints**: ownership of `ByteBuffer` before, during, and after an operation; `position/limit`, partial transfers, timeouts/cancellation, integration with callbacks, pooling, and concurrency bugs.

These APIs have existed since Java 7 and **still apply in Java 17+**. The complete example compiles with `--release 17`; no internal JDK classes or legacy knowledge are used.

## 2. NIO.2 Components to Know

| API | Role |
| --- | --- |
| `AsynchronousServerSocketChannel` | Listens on TCP and accepts connections via asynchronous `accept` |
| `AsynchronousSocketChannel` | TCP connection, performs async `connect`, `read`, `write` |
| `AsynchronousByteChannel` | Interface standardizing asynchronous byte read/write |
| `Future<V>` | Represents an uncompleted/completed operation result; `get()` can block |
| `CompletionHandler<V,A>` | Callback `completed(result,attachment)` / `failed(error,attachment)` |
| `ByteBuffer` | Memory region receiving or supplying bytes; manages `position/limit` |
| `ReadPendingException` | Attempted to start a read while a **previous read is still pending** on the socket |
| `WritePendingException` | Attempted to start a write while a **previous write is still pending** on the socket |
| `AcceptPendingException` | Attempted to start an accept while a **previous accept is still pending** on the listener |
| `InterruptedByTimeoutException` | Error when an **API-internal** asynchronous socket read/write timeout expires |
| `AsynchronousChannelGroup` | Group of asynchronous channels with an associated thread pool / lifecycle |

**Note:** `AsynchronousSocketChannel` is **completion-based**. It is not `SocketChannel.configureBlocking(false)` with a `Selector`. A `Selector` reports *readiness*; `Future/CompletionHandler` reports *completion* of a requested operation.

## 3. What Does "Pending" Mean?

An operation is pending when it has been initiated but **has not yet completed** (either successfully or with failure).

```text
                  channel.read(buffer)
                         │
                         ▼
                   READ is pending
                    /           \
           data arrives      error/close/timeout
               │                       │
               ▼                       ▼
         read succeeds           read fails
               │                       │
               └────────┬──────────────┘
                        ▼
               prior read operation ends
                        │
             only now issue next read
```

While a read is pending:

- There can be **another write** pending on **the same socket**, per the contract.
- A **second read** must not be submitted on the same socket; doing so can throw `ReadPendingException`.
- The buffer assigned to the read **belongs to the operation** until the read completes; the caller must not touch that buffer.
- `Future.isDone() == false` indicates a Future has not yet completed. `isDone() == true` does not mean the operation succeeded: a Future can also complete due to an error or cancellation.
- When using callbacks, a read ends when the handler receives its corresponding `completed/failed` event. The next read can be initiated from the handler **after the prior operation has completed**.

**Do not equate a pending operation with "an HTTP/TCP application request waiting to complete."** TCP is a byte stream: a single logical message may require multiple sequential reads, while a single read may receive fewer bytes than the protocol requires.

## 4. Exact Limits of AsynchronousSocketChannel

The Java SE 17 Javadoc explicitly states:

> A socket channel supports concurrent reading and writing, though at most one read and one write operation may be outstanding at any given time.

Broken down into a matrix:

| Pending channel/operation | Next operation submitted | Result |
| --- | --- | --- |
| No read pending | `read(...)` | Read can start |
| Unfinished read already pending | `read(...)` | `ReadPendingException` |
| Unfinished read already pending | `write(...)` | **Allowed** to start a write |
| No write pending | `write(...)` | Write can start |
| Unfinished write already pending | `write(...)` | `WritePendingException` |
| Unfinished write already pending | `read(...)` | **Allowed** to start a read |
| Both read and write pending | Second read or second write | Rejected according to the corresponding pending type |

A connection has **two independent I/O "slots"**: one read slot and one write slot. These are not two system-wide counting semaphores; **each `AsynchronousSocketChannel` instance has its own limits**. Many different sockets can process separate reads/writes concurrently.

### 4.1. When Is ReadPendingException Thrown?

Illustrative example on a **connected** `AsynchronousSocketChannel channel`:

```java
ByteBuffer firstBuffer = ByteBuffer.allocate(1024);
Future<Integer> first = channel.read(firstBuffer);

// If first is still pending, this call will throw ReadPendingException:
Future<Integer> second = channel.read(ByteBuffer.allocate(1024));
```

This is an **illustrative snippet**, not a standalone test guaranteed to always produce the same result. If the first read **already completed** before the second read, the second call can succeed. To test `ReadPendingException` deterministically, ensure the peer **has not sent data yet** so the first read is genuinely pending.

### 4.2. When Is WritePendingException Thrown?

```java
ByteBuffer firstBuffer = ByteBuffer.wrap(bigPayload);
Future<Integer> first = channel.write(firstBuffer);

// If first is still pending, the second write will throw WritePendingException:
Future<Integer> second = channel.write(ByteBuffer.wrap(otherPayload));
```

This is an **illustrative snippet** assuming a connected `channel` and two `byte[] bigPayload/otherPayload` arrays. It is not a test guaranteed to trigger `WritePendingException` on every system: TCP may accept a small write into the send buffer very quickly, causing the first write to complete immediately. **Do not allocate unbounded memory to force socket backlog congestion** just to provoke the exception; in unit tests, control scheduling or use a mock/abstraction with pending-write state.

### 4.3. Pending Is a Property of the Operation, Not of ByteBuffer

Using **two different buffers** for two reads **does not bypass** the one-outstanding-read limit:

```java
channel.read(bufferA);
channel.read(bufferB); // ReadPendingException if A has not finished.
```

The issue is that **the channel still has a pending read**, not that the two calls share a buffer. Conversely, using **two different channels** allows two concurrent reads — provided each channel respects its own pending limits and buffers are not improperly shared.

## 5. Limit of AsynchronousServerSocketChannel: One Accept

`AsynchronousServerSocketChannel` provides:

```java
Future<AsynchronousSocketChannel> pending = listener.accept();
```

If this accept has not yet completed and the code calls `listener.accept()` again, it throws `AcceptPendingException`. This is the **one pending accept per listener** rule, analogous to the read/write limits on a socket but for a different operation type.

**Example:**

```java
Future<AsynchronousSocketChannel> firstAccept = listener.accept();
try {
    listener.accept();
} catch (AcceptPendingException expected) {
    System.out.println("accept is already pending");
}
```

This is an in-method snippet with a bound `listener`. To guarantee the exception occurs, ensure no client connects before the second accept call. If `firstAccept` completes immediately because a client is waiting, you may validly start another accept.

**Do not use "one accept" to conclude a listener can only handle one client over its entire lifetime.** After an accept completes, you can initiate **the next accept** while handling the newly accepted client. Each returned client is its own `AsynchronousSocketChannel` with its own read/write limits.

## 6. Lifecycle of a ByteBuffer Before, During, and After Asynchronous I/O

A `ByteBuffer` has three important organizational phases:

| Phase | Who owns the buffer? | What can be done? |
| --- | --- | --- |
| Before calling read/write | Caller | `allocate/wrap`, `put`, `flip`, `clear`, configure `position/limit` |
| After initiation, before completion | Operation/provider holds the buffer | **Caller must not access or modify that buffer** |
| After completion is observed | Caller/handler | Read count/position, `flip`, decode, process, `clear/compact`, controlled reuse |

The `AsynchronousByteChannel`/`AsynchronousSocketChannel` Javadoc explicitly states that **ByteBuffers are not safe for concurrent access from multiple threads**; once a read/write has started, the application must avoid touching the buffer until the operation finishes.

### 6.1. Not Only put() Is Forbidden: flip(), clear(), and Changing position Are Also Wrong

Suppose:

```java
ByteBuffer dst = ByteBuffer.allocate(1024);
Future<Integer> pending = channel.read(dst);

// WRONG: read is still pending before completion:
dst.flip();
dst.clear();
dst.put((byte) 42);
```

This is an **anti-pattern**, not valid runnable code. Besides modifying bytes, reading state attributes such as `position/remaining` from another thread can also race with the provider updating the buffer. There is no portable guarantee when the caller touches a buffer while an operation is pending.

### 6.2. Read: Buffer Starts in Byte-Receiving Mode

```java
ByteBuffer destination = ByteBuffer.allocate(8);
Future<Integer> operation = channel.read(destination);

// DO NOT touch destination until operation completes.
int transferred = operation.get(5, TimeUnit.SECONDS);

if (transferred > 0) {
    destination.flip();
    byte[] data = new byte[transferred];
    destination.get(data);
}
```

This is an in-method snippet requiring `ByteBuffer`, `Future`, `TimeUnit` imports and checked exception handling. `get(timeout)` can block, yet once it returns normally it proves the operation has completed; only then may the caller access the buffer.

If `operation.get(...)` throws `TimeoutException`, **do not assume the operation stopped**; do not immediately `flip/clear/reuse` the buffer, as the operation may still be running.

### 6.3. Write: Source Must Be Prepared for Reading Bytes

```java
ByteBuffer source = ByteBuffer.allocate(8);
source.put("ping".getBytes(StandardCharsets.UTF_8));
source.flip();

Future<Integer> pendingWrite = channel.write(source);
int n = pendingWrite.get(5, TimeUnit.SECONDS);

// Check source.hasRemaining() only after completion.
if (source.hasRemaining()) {
    // Need to continue sending remaining bytes, per protocol order.
}
```

This is an in-method snippet on a connected `channel`. Forgetting `flip()` after `put` leaves the source positioned at the end, sending unintended bytes or an incorrect remaining slice.

### 6.4. How Much Does position Change After Completion?

According to the Java API:

- When read/write executes, the provider uses the `[position, limit)` range.
- If read/write transfers a **positive `n`** bytes, after completion `buffer.position() = initialPosition + n`.
- `limit()` does not automatically change upon completion.
- If `dst.remaining() == 0`, read may complete immediately with **0** without performing I/O.
- If `src.remaining() == 0`, write may likewise complete with **0**.
- EOF when reading a stream is represented by **-1**.

Consequence: **one completion does not mean the buffer is full or completely sent**. Use the returned count and `hasRemaining()` after completion to schedule the next operation.

## 7. Complete Java 17+ Example: Pending Accept, Pending Read, and Full-Duplex

The program **`PendingSocketDemo.java`** below requires no Internet access: it creates a listener on **loopback** with an OS-assigned port, a client connecting to the listener, and an accepted socket.

Tests performed:

1. Leave an `accept()` pending and try to accept a second time → `AcceptPendingException`.
2. Once connected, start a read on the accepted socket **before the client sends any byte**.
3. Attempt to start a second read → `ReadPendingException`.
4. While the first read is pending, the accepted socket **still writes** `pong` to the client.
5. The client receives all of `pong` and sends back `ping`. The server's first read completes; the buffer is only read/flipped **after `Future.get()`**.
6. The client calls `shutdownOutput()`; the server reads again and receives `-1` (EOF) after consuming the bytes.
7. All sockets/listener close automatically via try-with-resources.

**File: `PendingSocketDemo.java`**

```java
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.channels.AcceptPendingException;
import java.nio.channels.AsynchronousServerSocketChannel;
import java.nio.channels.AsynchronousSocketChannel;
import java.nio.channels.ReadPendingException;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class PendingSocketDemo {
    private static int readExactly(AsynchronousSocketChannel channel,
                                   ByteBuffer destination,
                                   Future<Integer> first) throws Exception {
        int total = 0;
        Future<Integer> pending = first;
        while (true) {
            int n = pending.get(5, TimeUnit.SECONDS);
            if (n < 0) throw new IOException("Unexpected EOF");
            total += n;
            if (!destination.hasRemaining()) return total;
            pending = channel.read(destination);
        }
    }

    private static void writeExactly(AsynchronousSocketChannel channel,
                                     ByteBuffer source) throws Exception {
        while (source.hasRemaining()) {
            int n = channel.write(source).get(5, TimeUnit.SECONDS);
            if (n < 0) throw new IOException("Unexpected write EOF");
        }
    }

    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel listener =
                 AsynchronousServerSocketChannel.open().bind(
                     new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel client = AsynchronousSocketChannel.open()) {

            Future<AsynchronousSocketChannel> accepting = listener.accept();
            boolean acceptPendingRejected = false;
            try {
                listener.accept();
            } catch (AcceptPendingException expected) {
                acceptPendingRejected = true;
            }

            client.connect(listener.getLocalAddress()).get(5, TimeUnit.SECONDS);
            try (AsynchronousSocketChannel peer =
                     accepting.get(5, TimeUnit.SECONDS)) {
                ByteBuffer request = ByteBuffer.allocate(4);
                Future<Integer> firstRead = peer.read(request);

                boolean secondReadRejected = false;
                try {
                    peer.read(ByteBuffer.allocate(1));
                } catch (ReadPendingException expected) {
                    secondReadRejected = true;
                }

                ByteBuffer reply = ByteBuffer.wrap(
                    "pong".getBytes(StandardCharsets.UTF_8));
                writeExactly(peer, reply);

                ByteBuffer receivedReply = ByteBuffer.allocate(4);
                int replyBytes = readExactly(client, receivedReply,
                                            client.read(receivedReply));
                receivedReply.flip();

                writeExactly(client, ByteBuffer.wrap(
                    "ping".getBytes(StandardCharsets.UTF_8)));
                int requestBytes = readExactly(peer, request, firstRead);
                request.flip();

                System.out.println("accept pending rejected = " + acceptPendingRejected);
                System.out.println("second read rejected = " + secondReadRejected);
                System.out.println("read and write overlap = " +
                    (replyBytes == 4 && requestBytes == 4));
                System.out.println("client received = " +
                    StandardCharsets.UTF_8.decode(receivedReply));
                System.out.println("server received = " +
                    StandardCharsets.UTF_8.decode(request));
                System.out.println("request total bytes = " + requestBytes);

                client.shutdownOutput();
                ByteBuffer eof = ByteBuffer.allocate(1);
                System.out.println("server EOF = " +
                    peer.read(eof).get(5, TimeUnit.SECONDS));
            }
        }
    }
}
```

Compile and run:

```bash
javac --release 17 PendingSocketDemo.java
java PendingSocketDemo
```

**Actual stdout verified on Windows, JDK 24, IPv4/IPv6 loopback per environment:**

```text
accept pending rejected = true
second read rejected = true
read and write overlap = true
client received = pong
server received = ping
request total bytes = 4
server EOF = -1
```

**Clear explanation of each result:**

- `accept pending rejected = true`: the listener still had a pending `accept()` when the code attempted a second accept.
- `second read rejected = true`: the server socket had already started a read without any request bytes arriving; the second read was rejected.
- `read and write overlap = true`: a read from the client and a write to the client executed **full-duplex** on the same server socket, with exact total bytes received.
- The client receives `pong` and the server receives `ping`. We do not rely on a single TCP read returning all 4 bytes; the `readExactly` helper loops based on **actual bytes received**.
- `request total bytes = 4`: after completion, the helper received 4 bytes before the caller invoked `flip()`/decoded the buffer.
- `server EOF = -1`: after the client shut down output and the server consumed all request data, the next read received end-of-stream.

**Key detail in `readExactly`:** it calls `pending.get(...)` **before** checking `destination.hasRemaining()`. This guarantees no other thread reads the `ByteBuffer`'s state while the first asynchronous read is pending. Only after the operation has completed does the program inspect state and decide to submit the next read. This is the core ownership discipline of this lesson.

**Limitations:** The example requires permissions to open local TCP loopback sockets and a provider supporting async channels. The 5-second timeouts are purely for demo safety, not an SLA across all OSes. On timeout, exceptions propagate and try-with-resources closes channels; no false success is reported. Do not use this demo for performance benchmarking. It intentionally avoids triggering `WritePendingException` by flooding large data into the socket, because small writes on loopback can finish very fast; the pending-write rule is illustrated separately below.

## 8. Why Is ReadPendingException Easier to Reproduce Than WritePendingException?

In the demo, the server calls read when **the client has not sent any bytes**, so a read stays waiting for data. The second read occurs immediately while no data exists and reliably catches `ReadPendingException`.

With write, the OS may accept bytes into the send buffer quickly, even before the client reads. Therefore:

```java
Future<Integer> first = channel.write(ByteBuffer.wrap(new byte[] {1, 2}));
Future<Integer> second = channel.write(ByteBuffer.wrap(new byte[] {3, 4}));
```

is not a portable test guaranteed to throw `WritePendingException`: the first write may complete **before** the second write runs. If `first` is still pending, `second` is rejected per contract. If `first` already finished, `second` is valid.

**Proper testing approach:** separate the send-queue management layer (which allows only one pending write) into logic that can be unit-tested with fake completions; use OS-specific integration tests to verify real execution without relying on TCP packet timing to produce deterministic errors. Never flood megabytes just to make socket writes block in normal tests.

### 8.1. Proper Structure When Multiple Messages Must Be Sent

An async socket should have an **outbound queue**:

```text
Queue(message1, message2, message3)
                  │
          writePending = false?
                  │
                  ▼
         submit write(message1)
                  │
           writePending = true
                  │
             completed(n)
                  │
       src.hasRemaining()?
          /               \
        yes                no
         │                  │
  write remaining      take message2
         │                  │
         └── wait for completion before next write
```

This is a *state-machine concept*, not thread-safe code by default. In a multi-threaded server, you need locks/actors/an event loop to ensure only **one component** coordinates writes and updates `writePending`/the queue. If multiple producers call `channel.write` directly in parallel, you will easily hit `WritePendingException` and struggle to preserve byte ordering on the TCP stream.

### 8.2. Similarly for Read

For reading, one connection component owns a **receive buffer** and parser state. On each read completion: inspect the count, feed new bytes through the parser, and decide whether to read again or pause for backpressure. Never allow multiple independent threads to initiate reads on the same socket "to increase throughput."

## 9. Returned Byte Count Is Not Message Length

TCP is a **byte stream** that does not preserve application `write` boundaries. When a peer sends a 10 KiB string:

- One `read` may receive only a few bytes, a few KiB, or most of the data.
- Two `write` calls may be read together in a single read.
- One `write` call may arrive across multiple reads.
- A successful `read` returning **`n`** bytes (positive `n`) does not mean a complete application message arrived.
- `-1` indicates the remote output closed and all preceding data was received/consumed per stream semantics.

Therefore the application must implement **framing**. Two common approaches:

1. **Length-prefix:** send a 4-byte header recording length `N`, followed by exactly `N` payload bytes; the reader reads the header, validates `N`, and reads the full body.
2. **Delimiter:** e.g., each message ends with a newline, requiring escaping rules and a maximum message size limit.

Never treat `read completed` as `protocol request completed`. Completion only refers to **one I/O operation**.

### 9.1. Reading 0 Bytes

When `dst.remaining() == 0` at read time, an async read can complete immediately with `0` without performing I/O. This is not EOF. If the buffer is full and the parser has not consumed it, switch the buffer to read mode, parse/compact, and free capacity **after completion** rather than submitting infinite reads into a full buffer.

### 9.2. Writing 0 Bytes

Similarly, if `src.remaining() == 0`, a write can complete immediately with `0`. Never submit a buffer with the wrong `position/limit` and wonder why the peer received nothing.

### 9.3. EOF and Half-Close

`AsynchronousSocketChannel.shutdownOutput()` closes the socket's **write direction** without necessarily closing the entire connection. The peer can finish reading already-sent data and then observe EOF `-1`. Read and write directions are separate, matching TCP full-duplex semantics. Never assume read EOF means the write direction must also close immediately; connection closure rules belong to the application protocol.

## 10. ByteBuffer Operations: flip, clear, compact, slice, duplicate

### 10.1. Before Read: Reserve Free Space

```java
ByteBuffer inbound = ByteBuffer.allocate(8192);
Future<Integer> f = socket.read(inbound);
```

While `f` has not completed, **do not** call `inbound.position()`, `flip()`, `clear()`, `put()`, or run a decoder on that buffer. Once the read result is confirmed complete, you can call:

```java
int n = f.get();
if (n > 0) {
    inbound.flip();
    // Decode or parse the received data.
    inbound.compact();
}
```

This is an **in-method** snippet assuming `Future<Integer> f` and checked exception handling. `compact()` shifts unparsed bytes to the start of the buffer and resets `position` to continue receiving data. If the parser consumed everything, `clear()` may be more appropriate.

### 10.2. Before Write: Source Must Be in Byte-Reading Mode

```java
ByteBuffer outbound = ByteBuffer.allocate(16);
outbound.put("hello".getBytes(StandardCharsets.UTF_8));
outbound.flip();
Future<Integer> sending = socket.write(outbound);
```

Do not call `outbound.clear()` to "prepare the next message" while `sending` is still pending. The provider may still be reading bytes from the buffer. Once the Future finishes, check `outbound.hasRemaining()` to see whether any bytes remain to send.

### 10.3. duplicate() Is Not an Independent Copy

`ByteBuffer.duplicate()` and `slice()` create views with separate `position/limit`, yet they typically **share the same backing memory**. Creating a duplicate of a pending buffer and writing through the duplicate can still alter bytes the provider is reading/writing:

```java
ByteBuffer view = outbound.duplicate();
view.put(0, (byte) 'X'); // WRONG if outbound is still used by async write.
```

This is an **anti-pattern**. `asReadOnlyBuffer()` prevents writes via that specific view but does not freeze the backing data: the owner can still mutate bytes through the original buffer or another view.

If multiple operations need independent data, **copy bytes** to another buffer or establish immutable ownership for the duration of the async operation. Never treat `duplicate/slice` as a snapshot.

### 10.4. Heap vs. Direct ByteBuffer

`ByteBuffer.allocate(n)` creates a heap buffer; `ByteBuffer.allocateDirect(n)` creates a direct buffer. Both must obey **pending access constraints**. Direct buffers do not automatically make a buffer thread-safe for concurrent edits and do not eliminate lifecycle management overhead.

Do not assume direct buffers are mandatory for every message: decide based on size, frequency, allocation/GC cost, provider behavior, and benchmarks.

### 10.5. ByteBuffer Thread Safety and Java Memory Visibility

A `ByteBuffer` holds **mutable state** such as `position/limit`. An async operation may update the buffer on another thread. When the caller observes completion via `Future.get`/handler, only then is it valid to access the buffer per the API lifecycle.

Do not use ad-hoc volatile flags to bypass the pending contract and read a buffer before completion. When handing off a buffer from a callback to another worker, use proper synchronization such as a thread-safe queue, `CompletableFuture`, lock, or actor so ownership transfers only after the read finishes.

## 11. CompletionHandler: Keep Dedicated Buffers in Attachment/State

Callback form with timeout:

```java
socket.read(buffer, 5, TimeUnit.SECONDS, state,
        new CompletionHandler<Integer, SessionState>() {
    @Override
    public void completed(Integer n, SessionState session) {
        // Read completed: only now may we parse the buffer.
        // When needed, submit next read after processing n and state.
    }

    @Override
    public void failed(Throwable error, SessionState session) {
        // Report, close/cancel session per policy.
    }
});
```

This is an **in-method snippet**, where `SessionState` is a **hypothetical** business type holding request/session/byte counters; it is not a standalone runnable program. The callback is invoked upon async completion. You may keep buffers/state inside a session object, provided no other consumer touches the buffer while the operation is pending.

### 11.1. Why Submit the Next Read Only from the Completed Callback?

When the callback reports read completion with `n` bytes, the previous operation has left the pending state. At that moment you can:

1. Check `n` and handle EOF when `-1`.
2. Switch the `ByteBuffer` to read mode and parse received bytes.
3. Handle framing and preserve partial bytes.
4. Decide whether sufficient capacity remains and whether to read more.
5. Prepare the buffer, then **submit the next read**.

Never submit the next read from another thread merely because a timing heuristic predicts a packet arrived. Use a scheduler/state machine with explicit concurrency control.

### 11.2. CompletionHandler May Be Invoked on Another Thread

Success and failure are dispatched via the thread pool/group attached to the asynchronous channel. There is no guarantee a handler runs on the submitting thread. When completion happens immediately and the code runs on a pool thread, the handler may be invoked inline. Therefore:

- Do not update UI or non-thread-safe data from callbacks without dispatching.
- Do not perform long blocking I/O inside a completion handler, which starves the pool.
- Do not hold locks that the callback might need to acquire when submitting an operation if re-entrancy is possible.
- Do not assume two callbacks across two connections execute sequentially.

### 11.3. For Writes, the Callback Must Release the Queue Slot

A write handler receives `n` bytes transferred. If the buffer still has remaining bytes, the handler **resubmits the remaining portion of the same message** after the previous write completes. Once the buffer is drained, it can dequeue the next message from the outbound queue.

On error, the handler must fail the request, clean up buffers/state, and close the connection or retry per protocol. Never swallow `failed` and leave `writePending=true` forever, which permanently stalls sending on the connection.

## 12. Future: Two Different Types of Timeouts

### 12.1. Future.get Timeout Only Limits Caller Wait Time

```java
Future<Integer> pending = socket.read(dst);
try {
    int count = pending.get(3, TimeUnit.SECONDS);
} catch (TimeoutException waitExpired) {
    // Only means the caller did not receive completion within 3 seconds.
    // The read may still be pending.
}
```

This is an in-method snippet with `Future<Integer> pending`, `ByteBuffer dst`, `TimeUnit/TimeoutException` imports, and `InterruptedException`/`ExecutionException` handling. `Future.get(timeout)` **does not put a timeout on the socket operation itself**. If it throws `TimeoutException`, do not assume the read slot is free or the buffer can be reused.

### 12.2. Timeout Parameter on AsynchronousSocketChannel Is an Operation Timeout

The API also offers:

```java
socket.read(dst, 3, TimeUnit.SECONDS, attachment, handler);
socket.write(src, 3, TimeUnit.SECONDS, attachment, handler);
```

These are illustrative in-method signatures with matching buffer/attachment/handler types. If the operation timeout expires before completion, the operation completes with `InterruptedByTimeoutException` via the handler's `failed` method. This is a failure of the **I/O operation**, not merely the caller stopping its wait on a Future.

**Critical note in the Java SE 17 Javadoc:**

- After a read/write timeout, the state of the **associated `ByteBuffer` is undefined**.
- If the provider cannot be certain whether bytes were/are being transferred, the channel may enter an **implementation-specific error state**.
- Subsequent reads/writes in the same direction may throw an unspecified runtime exception.
- A timeout value **≤ 0** in timed overloads means the operation **has no timeout**.

**Conservative policy:** when encountering an operation timeout where data integrity matters, **do not try to reuse the old buffer on the still-open channel**; consider closing the connection, discarding the buffer, establishing a new session, and handling retries at the protocol level after verifying idempotency. Do not infer from `position()` after a timeout exactly which bytes reached the peer.

### 12.3. Why Not Test Timeout by Calling Read and Inspecting the Buffer?

Because the API documentation itself states that buffer state after an I/O timeout can be undefined. A unit test that inspects `buffer.position()` right when failure occurs does not prove your application can rely on that value across all providers. It is better to test that the handler transitions the session to an error/closed state and does not reuse the old buffer for the next message.

## 13. Cancellation Also Needs a Buffer Management Policy

`Future.cancel(...)` is a request to cancel the Future's result; it is not equivalent to a TCP transaction rollback. Bytes may already have been written into the buffer or transferred to the socket before cancellation is observed.

Do not assume by default:

```java
pending.cancel(true);
buffer.clear();  // Unsafe unless certain all I/O with buffer has stopped.
```

This is an **anti-pattern**. For a timed-out/cancelled socket, the safe policy when correctness matters may be to **close the connection and discard the buffer** rather than continuing the protocol in an unknown state. To retry reads/writes, the application must know whether the peer already received/processed the message; TCP does not provide business-level "exactly-once message delivery."

### 13.1. What Counts as "Completion Has Been Observed"?

- With a Future, once `get()` **returns normally**, you may use the buffer for the actual transferred byte count.
- With a `CompletionHandler`, inside `completed(...)` you may process the buffer of the finished operation.
- On operation error or cancellation, buffer reuse must follow the **specific error contract**; read/write timeouts carry a strong warning about undefined buffer state.
- On active shutdown, it is safer to stop accepting new work, complete/cancel in a controlled manner, and close channels without letting tasks retain references to buffers returned to a pool.

## 14. Connection State and Pending Operations Are Not Independent

### 14.1. Cannot Read/Write Before Connecting

A newly created `AsynchronousSocketChannel.open()` is not yet connected. Calling `read/write` before connecting can throw `NotYetConnectedException`. Wait for the result of:

```java
Future<Void> connected = client.connect(remoteAddress);
connected.get(5, TimeUnit.SECONDS);
```

before submitting reads/writes. While connect is pending, a second connect call can throw `ConnectionPendingException`. Do not treat `getRemoteAddress()` returning an address as proof that all future I/O will succeed: the peer may close or the network may fail right afterward.

### 14.2. shutdownInput, shutdownOutput, and Pending Operations

`shutdownInput()` causes new reads to return EOF `-1`; its effect on **already-outstanding reads** is **system-dependent** per the Javadoc. `shutdownOutput()` blocks new writes and may affect outstanding writes in an unspecified way.

Do not use `shutdownInput/Output` as a way to "cancel an operation guaranteed not to touch the buffer." When ending a session, use explicit state-machine logic and deliver error/EOF signals to the protocol layer.

### 14.3. Closing a Socket While Pending

`channel.close()` can cause Futures/handlers of pending operations to complete with `AsynchronousCloseException` or a related close error. All session buffers/states must be released according to a clean lifecycle; never leave tasks waiting indefinitely.

`ReadPendingException` differs from `ClosedChannelException` or EOF. One results from **violating the application's concurrency contract**, whereas closure/EOF is a lifecycle/network condition.

## 15. Scattering Reads and Gathering Writes Are Also Subject to Pending Limits

Besides single-`ByteBuffer` read/write, `AsynchronousSocketChannel` has overloads accepting **multiple buffers**:

```java
socket.read(dstBuffers, offset, length,
        timeout, TimeUnit.SECONDS, state, readHandler);

socket.write(srcBuffers, offset, length,
        timeout, TimeUnit.SECONDS, state, writeHandler);
```

This is an **API-illustrating snippet** with `ByteBuffer[] dstBuffers/srcBuffers`, `int offset/length`, `long timeout`, `state`, and matching `CompletionHandler<Long,A>`. The total transferred byte count is passed to the callback as **`Long`**, not `Integer` as in single-buffer overloads.

### 15.1. Not One Pending Slot Per Buffer

A scattering read over multiple buffers is **still one pending read operation** on the socket. While it has not completed, submitting another read causes `ReadPendingException`. Gathering writes behave identically with `WritePendingException`.

### 15.2. Do Not Touch Any Buffer in a Pending Operation

With scattering/gathering, **every `ByteBuffer` participating in the operation** must remain untouched until completion. Touching even a later buffer in the array can cause a race. Let one session/message frame own the entire array until the handler callback completes.

### 15.3. Operating System Limits

The Javadoc notes that the number of buffers transferable in a single operation may be bounded by OS limits; an implementation may use only up to the maximum allowed buffers in one I/O call. Do not assume a scattering read or gathering write always fills/sends every buffer in the array. After completion, inspect `position/remaining` of each buffer and schedule any remainder.

## 16. Differences Between Asynchronous Sockets and Asynchronous Files

Despite both carrying the word `Asynchronous`, they have different constraints:

| Characteristic | `AsynchronousSocketChannel` | `AsynchronousFileChannel` |
| --- | --- | --- |
| Data model | TCP byte stream | File by offset |
| Outstanding operations | **At most one read and one write** at a time per socket | Multiple reads/writes can be outstanding; must manage buffers and overlapping regions |
| Position | Based on TCP stream byte order; no explicit file offset | Every read/write takes a `long position` |
| EOF | Peer shuts down output / closes stream | Reading at/beyond file EOF |
| Handler overload timeouts | Has read/write timeouts with strong buffer/channel caveats | Basic file read/write APIs do not have the same timed socket overloads |
| Buffer ownership | Do not touch until completion | Do not touch until completion |
| Completion order | Do not treat callbacks as message boundaries | May complete out of submission order |

**Do not apply the rule "files allow multiple outstanding reads ⇒ sockets also allow multiple reads."** Sockets allow only one read and one write; to run multiple logical requests concurrently over one connection, the application must **multiplex at the protocol layer**, read bytes sequentially, and dispatch messages by ID once the parser identifies frame boundaries.

## 17. Multi-Threaded Coordination: Connection State Machine

An application may involve:

- A thread performing accept.
- Workers running business logic and enqueuing outbound messages.
- A read callback filling buffers and parsing messages.
- A write callback draining the pending outbound queue.
- A timer for connection idle/deadlines.
- A shutdown or cancellation thread.

Although the channel itself is thread-safe across threads, the **business state** around it is not automatically thread-safe. A suggested design:

```text
ConnectionSession
    ├── socket: AsynchronousSocketChannel
    ├── readState
    │     ├── readPending: boolean
    │     ├── inboundBuffer: ByteBuffer
    │     └── protocolDecoder
    ├── writeState
    │     ├── writePending: boolean
    │     ├── queue<OutboundMessage>
    │     └── activeWriteBuffer
    └── lifecycle: CONNECTED / CLOSING / CLOSED
```

Only **one owner/state machine** flips `readPending/writePending` from false to true and back. Multiple producers only **enqueue messages** without calling `channel.write` directly. Callbacks hand off data to workers or perform state transitions inside a synchronized/actor context.

### 17.1. Setting writePending Must Be Atomic with Submitting

If two workers both observe `writePending=false` and both call `write`, one worker can hit `WritePendingException` and corrupt queue ordering. Design safe transitions (e.g., via a lock or serialized event loop):

1. Under the lock, select a message and mark one write as active.
2. Release the lock if appropriate and then submit.
3. If submission **throws a synchronous exception**, roll back/close state per policy.
4. When the callback completes, update byte counts and decide whether to submit remaining bytes or the next message.
5. On close, disallow new submissions and fail unsent messages.

**Never rely solely on `volatile boolean writePending`** with non-atomic check-then-act if multiple threads can submit.

### 17.2. Should You Reset the Pending Flag Before Heavy Parsing?

Do not mark the read slot "free for another component to submit" while the receive buffer has not yet been processed by the parser, if doing so could cause the receive buffer to be reused improperly. Separate the concepts of **I/O operation completed** and **buffer/session safely handed off**.

### 17.3. Backpressure

A reader can receive data faster than business workers process it. A writer can enqueue messages faster than the network transmits them. Enforce **limits on queued bytes**, message count, connection count, timers, and queue-full policies. Otherwise the application can suffer OOM even though each socket has only one pending read/write.

For example, use a bounded outbound queue; when full, reject new requests or signal backpressure per protocol instead of allocating buffers unboundedly.

## 18. ByteBuffer Pools: An Optimization Where Returning Early Is Dangerous

Suppose you use a pool of 100 `ByteBuffer`s to reduce allocations. A very dangerous bug is:

```java
ByteBuffer buf = pool.borrow();
Future<Integer> sending = socket.write(buf);
pool.release(buf); // WRONG: write may still be using buf.
```

This is an **illustrative anti-pattern**, where `pool` is a hypothetical application API. Bytes in the buffer could be overwritten by another request while the provider is still sending the previous message.

**Correct lifetime rule:** only return a buffer to the pool once the last operation using it has finished and no callback/worker holds a reference to read unprocessed bytes. For reads, return it only after the parser has read/copied the needed data. For writes, return it only after the entire message has been sent or after an error has been safely handled.

### 18.1. Do Not Substitute duplicate/slice for Ownership

`duplicate()` and `slice()` create separate views that **share backing memory**. Even though each view has its own position, writing to memory through one view still mutates data for another view's operation. If you need an immutable outbound payload while multiple producers modify data, create an independent copy and retain ownership through completion.

### 18.2. Cleanup After Timeout

With timed socket read/write APIs, after `InterruptedByTimeoutException` the buffer state is undefined per the Javadoc. In systems prioritizing correctness, do not return that buffer to a pool for another session while the old channel remains open and the I/O status is uncertain. Consider closing the connection, discarding the buffer, and transitioning the session to an error state.

## 19. Errors and Proper Handling

| Case | Signal / Exception | Practical Meaning |
| --- | --- | --- |
| Second read before first read finishes | `ReadPendingException` | Application logic violated the 1-outstanding-read rule |
| Second write before first write finishes | `WritePendingException` | Writes need to be queued/serialized |
| Second accept on listener with pending accept | `AcceptPendingException` | Wait for completion before accepting again |
| Second connect while first connect is pending | `ConnectionPendingException` | Manage connect lifecycle |
| Read/write on unconnected socket | `NotYetConnectedException` | Wait for connect completion |
| `Future.get(timeout)` expires | `TimeoutException` | Caller waited too long; I/O may still be pending |
| Timed async read/write overload expires | `InterruptedByTimeoutException` | I/O timeout; buffer state may be undefined |
| Future completion fails | `ExecutionException` | Real error is in `getCause()` |
| Waiting thread interrupted | `InterruptedException` | Handle interrupt policy |
| Callback error | `failed(Throwable,A)` | Report business failure and release session |
| Channel closed while pending | `AsynchronousCloseException`/close error | Do not treat connection as alive |
| Peer closes output | Read returns `-1` | EOF, not `ReadPendingException` |
| Read given a read-only buffer | `IllegalArgumentException` | Destination must be writable |
| Invalid scattering/gathering offset/length | `IndexOutOfBoundsException` | Validate slice within array |
| Async channel group already terminated | `ShutdownChannelGroupException` | Cannot open/submit on a shut-down group |

Do not catch broad `IllegalStateException` and retry blindly, because `ReadPendingException`, `WritePendingException`, and other state errors may share an unchecked superclass while having completely different causes. In production code, log with connection/request IDs and apply an explicit policy per error.

## 20. Monitoring, Testing, and Portability

### 20.1. What Can Be Tested from the API Contract

- On an accepted socket with no incoming data, start a read then attempt another read ⇒ `ReadPendingException`.
- On a listener with no incoming connection, start an accept then attempt another accept ⇒ `AcceptPendingException`.
- While a read is pending, a write on the same socket is permitted.
- After successful completion, `ByteBuffer.position()` advances by the number of transferred bytes.
- Read returns EOF `-1` when the peer shuts down output and all bytes are consumed.
- The buffer must not be mutated by the caller before completion.

### 20.2. What Should Never Be Asserted Unconditionally

- Writing 4 bytes over TCP produces a single read of 4 bytes.
- The first write always stays pending long enough to trigger `WritePendingException` on the second write.
- Callbacks always run on a specific thread.
- `Future.get` finishes within 10 ms on every machine.
- Every provider/OS has identical kernel-level timeout/cancellation semantics.
- If a write Future completes, the remote application has parsed and committed the message.

### 20.3. Testing Strategy

Test protocol framing and send queues with **unit tests** independent of network timing. Use loopback integration tests to verify Future/callback behavior, full-duplex I/O, pending exceptions, and EOF. Test stress/slow peers separately with bounded memory/time rather than pushing thousands of megabytes to fill queues.

Useful metrics include:

- Active connection count.
- Pending read/write counts (per state machine).
- Outbound queue length/bytes.
- Read/write completion latency, timeout/error counts.
- Partial transfer counts and messages awaiting framing.
- Buffer pool available/in-use counts and in-flight bytes.
- Slow or stalled callbacks/worker queues.

**Do not measure pending progress by polling `ByteBuffer.position()` continuously from another thread while I/O is running.** Update metrics from the synchronized state machine and callbacks.

## 21. Most Common Mistakes

**1. "`AsynchronousSocketChannel` can run multiple concurrent reads because it is thread-safe."** False. Thread-safe access does not remove the **one outstanding read** limit.

**2. "Only one operation total is allowed, so you cannot read and write simultaneously."** False. **One read and one write** can be pending concurrently.

**3. "Two different `ByteBuffer`s enable two pending reads on the same socket."** False. `ReadPendingException` tracks the **socket operation slot**, not buffer identity.

**4. "Writing two small messages back-to-back always triggers `WritePendingException`."** False; the first write can complete immediately.

**5. "Once `read` returns a `Future`, the buffer can be freely accessed."** False; returning the Future only means the operation was initiated.

**6. "Reading `position()` on a pending buffer is harmless."** There is no safety guarantee while the provider is updating the buffer.

**7. "You can call `clear()` and reuse the buffer right after submitting a write."** False; you can overwrite unsent message bytes.

**8. "`duplicate()` makes an independent copy of the bytes."** False; it normally shares backing storage.

**9. "After read completes, the buffer flips automatically."** No; the application must call `flip()` to parse bytes.

**10. "One read completion always holds a complete logical message."** False; TCP is a byte stream requiring framing.

**11. "Write completion means the peer application processed the data."** False; it is not a business ACK.

**12. "`read()` returning 0 means EOF."** False. If destination has zero remaining space, async read can complete with 0; EOF is `-1`.

**13. "`Future.get(timeout)` cancels I/O on expiration."** False. It only bounds wait time.

**14. "After a timed read fails, `buffer.position` is still trustworthy."** False; the Javadoc warns buffer state is undefined after timeout.

**15. "After an operation timeout, the channel is guaranteed usable as normal."** No; it may enter a provider-specific error state.

**16. "Cancelling a Future lets you return the `ByteBuffer` to the pool immediately."** You shouldn't, unless the state of the outstanding I/O is known.

**17. "Callbacks always run on the caller thread."** False; they run via the async group/thread pool.

**18. "`CompletionHandler.completed` is called once all protocol message bytes have arrived."** False; it only finishes **one read/write operation**.

**19. "Two concurrent writes preserve message order."** A socket does not allow two pending writes; you must **serialize writes** from a queue.

**20. "A scattering read gives each buffer its own pending read."** False; the whole array is **one operation**.

**21. "A listener can have multiple pending accepts just because there are multiple clients."** No; one pending accept per `AsynchronousServerSocketChannel`.

**22. "EOF definitely means the application must close both directions immediately."** No; half-close has its own semantics depending on the protocol.

**23. "`AsynchronousFileChannel` allows multiple pending reads, so sockets do too."** False; the API contracts differ.

**24. "A plain `volatile boolean` suffices for a multi-producer queue."** Insufficient for non-atomic check-then-submit races.

**25. "A huge thread pool is enough to avoid backpressure."** No. You must bound in-flight bytes and queued messages.

**26. "If a TCP write Future finishes, you can retry the same message without an ID."** No; protocol-level retries need idempotency/ACKs to avoid duplicates.

## 22. Checklist When Reviewing AsynchronousSocketChannel Code

- [ ] Does each socket have at most **one pending read and one pending write** per the state machine?
- [ ] Are `ReadPendingException` and `WritePendingException` distinguished?
- [ ] Are multiple producers prevented from calling `write` concurrently on the same socket without a queue?
- [ ] Are `writePending/readPending` transitions guaranteed atomic across threads?
- [ ] Does the listener start the next accept only after accept completion when still needed?
- [ ] Are reads/writes prevented before connect completion?
- [ ] Does the caller avoid touching `ByteBuffer` until Future success or handler completion?
- [ ] Are `clear/flip/put/get/position` avoided on buffers of pending operations?
- [ ] Does the `ByteBuffer` pool guarantee a buffer is not reallocated while still in use?
- [ ] Is the team aware that `duplicate/slice` share backing memory?
- [ ] Are `flip/compact/clear` used in the right state, after completion?
- [ ] Are partial reads/writes handled using the byte count and `hasRemaining()`?
- [ ] Are TCP messages framed rather than assuming one read equals one message?
- [ ] Are `-1` EOF and half-close handled separately from 0 bytes?
- [ ] Are message sizes, outbound queue bytes, and in-flight operations bounded?
- [ ] Are `Future.get(timeout)` and timed async read/write distinguished?
- [ ] After `InterruptedByTimeoutException`, is the buffer discarded and channel closure considered instead of reading undefined state?
- [ ] Are `ExecutionException`, `InterruptedException`, and `failed` callbacks handled?
- [ ] When cancelling, are buffer/resource lifetimes clearly established?
- [ ] Are callbacks concise and free from long blocking on the completion thread pool?
- [ ] Does the send queue preserve order and avoid dropping partial writes?
- [ ] Are connection/group shutdown and pending operation failures handled?
- [ ] Do integration tests verify `ReadPending`, `AcceptPending`, full-duplex, and EOF?
- [ ] Do tests avoid requiring `WritePendingException` when sending small messages over loopback?
- [ ] Do metrics avoid reading mutable pending buffers from another thread?
- [ ] Do retry mechanisms include protocol IDs/ACKs/idempotency where correctness requires it?
- [ ] Does the demo run on Java 17+ without internal/legacy classes?

## 23. Self-Check Questions

**1.** What is pending I/O? — An operation that has started but has not yet completed or failed.

**2.** How many pending reads does one `AsynchronousSocketChannel` allow? — **One**.

**3.** How many pending writes does one `AsynchronousSocketChannel` allow? — **One**.

**4.** Can one read and one write on the same socket be pending simultaneously? — **Yes**, supporting full-duplex.

**5.** What does a second read throw while the first read is unfinished? — `ReadPendingException`.

**6.** What does a second write throw while the first write is unfinished? — `WritePendingException`.

**7.** Will two consecutive small writes always throw `WritePendingException`? — **No**, the first write may already have completed.

**8.** Can a listener have two pending accepts simultaneously? — **No**, `AcceptPendingException`.

**9.** What if two reads use two different buffers on the same socket? — Still violates the single pending read limit.

**10.** Can you call `buffer.flip()` while an async read is still pending? — **No**.

**11.** When can you read a buffer after an async read? — **After** the operation completes and its result is observed.

**12.** Can `Future.get()` block? — **Yes**.

**13.** Does a `Future.get(timeout)` timeout automatically cancel the read? — **No**.

**14.** What error does a timed asynchronous read report when it expires? — `InterruptedByTimeoutException` via the `failed` callback.

**15.** After a timed read times out, can you trust `buffer.position`? — **No**, buffer state may be undefined.

**16.** Can a channel enter an error state after a timeout? — **Yes**, depending on the provider.

**17.** Does `duplicate()` make buffer data an independent copy? — **No**, it shares backing bytes.

**18.** Can a read receive fewer bytes than expected? — **Yes**, TCP does not preserve message boundaries.

**19.** What does `read() == -1` mean? — EOF from the stream/peer output.

**20.** If buffer remaining is 0 and read returns 0, is that EOF? — **No**.

**21.** Does write completion mean the peer processed the business message? — **No**, a protocol-level ACK is required when needed.

**22.** Must callbacks run on the caller thread? — **No**.

**23.** Does a scattering read with three buffers create three pending reads? — **No**, one read operation.

**24.** What type does a scattering/gathering callback receive for byte count? — `Long`.

**25.** Why is an outbound queue needed? — To serialize writes, retain partial bytes, and prevent `WritePendingException`.

**26.** Why is buffer pool ownership needed? — To avoid sending data overwritten by another request while a write is pending.

**27.** Why not use a plain boolean for multi-thread submissions? — Check-then-submit races; serialization/atomicity is required.

**28.** Why is it possible to get `ReadPendingException` while still sending `pong` at the same time? — Read and write slots are independent.

**29.** Does the async file model have the same socket limits? — No; `AsynchronousFileChannel` has a different contract and allows multiple outstanding I/O operations.

**30.** When prioritizing correctness after an ambiguous timeout, what is the standard solution? — Close the connection, discard the indeterminate buffer, and recover via an idempotent protocol.

## Official Documentation Still Applicable

- [Java SE 17 — AsynchronousSocketChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousSocketChannel.html): one outstanding read + one outstanding write, timeout semantics, EOF, and Future/CompletionHandler overloads.
- [Java SE 17 — AsynchronousByteChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousByteChannel.html): buffer ownership during pending I/O, position/limit, read/write counts.
- [Java SE 17 — AsynchronousServerSocketChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousServerSocketChannel.html): accept lifecycle and `AcceptPendingException`.
- [Java SE 17 — ReadPendingException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/ReadPendingException.html): second read while previous read has not completed.
- [Java SE 17 — WritePendingException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/WritePendingException.html): second write while previous write has not completed.
- [Java SE 17 — AcceptPendingException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AcceptPendingException.html): second accept on listener while previous accept is pending.
- [Java SE 17 — InterruptedByTimeoutException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/InterruptedByTimeoutException.html): I/O operation timed out.
- [Java SE 17 — CompletionHandler](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/CompletionHandler.html): `completed`/`failed`, attachment.
- [Java SE 17 — ByteBuffer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html): position/limit/flip/compact/duplicate/slice.
- [Java SE 17 — Future](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): get/cancel/isDone and timeouts.
- [Java SE 17 — AsynchronousChannelGroup](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousChannelGroup.html): groups, thread pools, and shutdown lifecycle.

**Key takeaway:** `AsynchronousSocketChannel` allows **one pending read and one pending write**, with both directions permitted concurrently. A second read while the first is unfinished throws `ReadPendingException`; a second write similarly throws `WritePendingException`. An operation's `ByteBuffer` **must not be accessed or reused by the caller before completion**; after completion, use the byte count/`position` and handle partial bytes properly. In particular, **`Future.get` timeout differs from async read/write timeout**, and timed I/O may leave buffers in an undefined state. When a server has multiple producers, coordinate via state machines/queues, manage buffer ownership, and handle errors/lifecycles explicitly.