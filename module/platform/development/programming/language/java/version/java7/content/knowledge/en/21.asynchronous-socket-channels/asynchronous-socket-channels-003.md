# Completing `connect`, `read`, and `write` with Asynchronous Network Channels in Java

## 1. The Problem and the Big Picture

A network application may need to connect to a server, send a request, receive a response, and then close the connection. If the thread serving other work has to **wait on every socket operation**, throughput across multiple connections can degrade. Java NIO.2 provides `java.nio.channels.AsynchronousSocketChannel` to **initiate connect, read, and write operations asynchronously** and receive outcomes through:

1. A `Future` representing an uncompleted result; the caller decides when to wait or check.
2. A `CompletionHandler` invoked by the API on its `completed` or `failed` branch when the operation finishes.

A server can use `AsynchronousServerSocketChannel` to receive incoming connections via `accept()`. This lesson focuses on **when `connect`, `read`, and `write` complete**, distinguishing success/failure outcomes, byte counts, EOF, and connection states.

~~~text
SERVER                                  CLIENT
AsynchronousServerSocketChannel         AsynchronousSocketChannel
    |                                         |
 bind(loopback, port=0)                       | open() -> OPEN, NOT CONNECTED
    |                                         |
 accept() -> Future<SocketChannel>            | connect(address)
    |                                         | -> Future<Void>
    |<========= TCP connection ==============|
    |                                         |
 accept completes                      connect completes
    |                                         |
    |                  write("ping") ->       |
    |<=======================================|
 read() -> count > 0                          |
    |                                         |
 write("pong!") ->                            |
    |=======================================>|
    |                                         | read() -> count > 0
    |                                         |
 shutdownOutput()                      read() -> -1 (EOF)
    |                                         |
close both sides after processing             |
~~~

This is a **conceptual diagram**, not a guarantee that one read will always return the entire `"ping"` string or that one write will always send all data. TCP sockets provide a **byte stream**, with no automatic message boundaries.

**Topic:** "Completing `connect`, `read`, and `write`" belongs to the "Asynchronous Network Channels" unit.

**Currency:** `AsynchronousSocketChannel`, `AsynchronousServerSocketChannel`, `AsynchronousChannelGroup`, `CompletionHandler`, and `Future` are Java NIO.2 APIs introduced in Java 7 and **remain supported in Java 17/21 and modern JDKs**. `CompletableFuture` was introduced later and remains the modern way to write callback adapters when composition is needed. This lesson uses only current, applicable knowledge and **does not use obsolete or legacy APIs**.

### What You Will Learn

- Channel states before/after connect and when calling read/write is allowed.
- Exact result types: `Future<Void>` for connect, `Future<Integer>` for read/write, and their corresponding callbacks.
- When connect/read/write complete, and when errors are delivered via `get()` or `failed(...)`.
- Why `read` returns `-1` at EOF and why both read and write can complete **partially**.
- Only one read and one write can be pending on an `AsynchronousSocketChannel`; they can occur **concurrently in opposite directions**, but you cannot initiate two reads in the same direction.
- Distinguishing the `Future.get(timeout)` wait duration from the actual timeout of the `read/write(..., timeout, ...)` overloads.
- Building a complete Java 21 **loopback** program with accept, connect callback, Future read/write, callback read/write, EOF, and resource cleanup.
- How to close, cancel, manage queues/buffers, TCP framing, backpressure, and common pitfalls.

## 2. Right Channel, Right Role

| Type | Role | Operations |
| --- | --- | --- |
| `AsynchronousServerSocketChannel` | Listens on a local address | `open()`, `bind()`, `accept()`, `close()` |
| `AsynchronousSocketChannel` | A stream connection to a peer | `open()`, `connect()`, `read()`, `write()`, `shutdownInput()`, `shutdownOutput()` |
| `AsynchronousChannelGroup` | Channel group and pool serving async operations | Resource management for specialized needs |
| `CompletionHandler<V,A>` | Completion callback | `completed(V result,A attachment)` and `failed(Throwable error,A attachment)` |
| `Future<V>` | Handle representing a pending operation | `get()`, `get(timeout,unit)`, `isDone()`, `cancel(...)` |
| `ByteBuffer` | Byte region for reading/writing | `wrap`, `allocate`, `position`, `limit`, `flip` |

**Server differs from connected socket:** `AsynchronousServerSocketChannel` only listens. `accept()` returns a **new, connected `AsynchronousSocketChannel`** to read/write with the client. You do not call `read/write` on the server listening channel.

**Newly opened client is not connected yet:** `AsynchronousSocketChannel.open()` creates an open, **unconnected** channel. Calling read or write before connect succeeds throws `NotYetConnectedException`. Wait for a successful connect result before submitting I/O for that session.

## 3. API Signatures: Future and CompletionHandler

### 3.1. Connect

~~~java
Future<Void> pendingConnect = client.connect(remoteAddress);
~~~

When `pendingConnect.get()` completes successfully, it **returns `null`**, because the type is `Void`. `null` is the normal outcome of a successful connect, **not** evidence that connect failed.

Callback form:

~~~java
client.connect(remoteAddress, attachment,
        new CompletionHandler<Void, Request>() {
            @Override
            public void completed(Void ignored, Request request) {
                // Connection succeeded: read/write can now begin.
            }
            @Override
            public void failed(Throwable error, Request request) {
                // Connection failed: report error and clean up request/channel.
            }
        });
~~~

The two snippets above are **separate illustrations**. `remoteAddress` is a valid `SocketAddress`; `client` is an unconnected channel; `attachment` has an application-defined type `Request`. The callback overload returns **`void`**, not `Future<Void>`.

### 3.2. Read

~~~java
Future<Integer> pendingRead = socket.read(destination);
socket.read(destination, attachment, readHandler);
~~~

These are **two independent options**, not executed simultaneously on the same buffer/connection as in the snippet. `destination` is a `ByteBuffer` with available space. The `Integer` received via `Future.get()` or callback means:

- `>0`: that many bytes were just read.
- `0`: no bytes were transferred in that operation; **not** EOF.
- `-1`: end-of-stream; the remote side has observably ended its sending stream.
- **No guarantee** that the returned byte count equals `destination.remaining()` initially.

### 3.3. Write

~~~java
Future<Integer> pendingWrite = socket.write(source);
socket.write(source, attachment, writeHandler);
~~~

These are also **two independent options**. `source` holds bytes to send, and `Integer` indicates **the number of bytes written by the operation** to the socket stream. If the byte count is smaller than the desired payload and data remains in the buffer, continue writing after completion. Write completion **does not mean the peer has processed the message** or acknowledged the data at the application layer.

### 3.4. Accept to Obtain a Connected Peer

~~~java
Future<AsynchronousSocketChannel> nextPeer = server.accept();
AsynchronousSocketChannel accepted = nextPeer.get();
~~~

`server` is a bound `AsynchronousServerSocketChannel`. A callback overload also exists:

~~~java
server.accept(attachment,
        new CompletionHandler<AsynchronousSocketChannel, Context>() {
            @Override
            public void completed(AsynchronousSocketChannel peer,
                                  Context context) {
                // peer is the connected channel for the newly accepted client.
            }
            @Override
            public void failed(Throwable error, Context context) {
                // Accept error; recovery/close policy needed.
            }
        });
~~~

Both snippets are **signature illustrations**, where `attachment` has an application-defined `Context` type. Only **one accept may be pending on the same server channel**; calling accept again before it finishes can throw `AcceptPendingException`.

### Result Types Table

| Operation | Future overload | CompletionHandler overload |
| --- | --- | --- |
| `connect(remote)` | `Future<Void>`; on success `get() == null` | `CompletionHandler<Void,A>` |
| `read(dst)` | `Future<Integer>` | `CompletionHandler<Integer,A>` |
| `write(src)` | `Future<Integer>` | `CompletionHandler<Integer,A>` |
| `server.accept()` | `Future<AsynchronousSocketChannel>` | `CompletionHandler<AsynchronousSocketChannel,A>` |

**Do not confuse `Future<Void>` with `Future<Integer>`**: connect does not return a byte count, whereas read/write do.

## 4. Completing connect: Exactly When Can You Read/Write?

A client channel has the following conceptual states:

~~~text
AsynchronousSocketChannel.open()
            |
            v
      OPEN, UNCONNECTED
            |
      connect(remote) initiated
            |
            v
       CONNECT PENDING
          /       \\
         /         \\
    completed     failed
       |             |
       v             v
   CONNECTED       CLOSED
       |
   read/write allowed
       |
 close()
       v
     CLOSED
~~~

This is a conceptual model per the Java 21 Javadoc contract. When connect fails in a callback, the channel is **closed**. With a Future, `connect(remote).get()` reports the error via `ExecutionException` if the operation fails.

Important points:

- Calling `read/write` when not yet connected causes `NotYetConnectedException`.
- Calling `connect` while a connection is pending causes `ConnectionPendingException`.
- Calling `connect` when already connected causes `AlreadyConnectedException`.
- `getRemoteAddress()` identifies the remote endpoint once connected, but **checking state does not prevent races** if another thread is closing the channel.
- `Future<Void>.get()` returns `null` when connect succeeds; with a callback, `completed(null, attachment)` is normal.
- Connection refused, invalid address, network unavailable, or security errors can happen; never swallow errors and then attempt to read from a broken channel.
- Do not assume a successful socket connect means the application service is authenticated or ready for transactions. TCP handshake and application protocol handshake are two separate layers.

### 4.1. Simple Future Connect

~~~java
try (AsynchronousSocketChannel socket =
        AsynchronousSocketChannel.open()) {
    Future<Void> result = socket.connect(remote);
    result.get(5, TimeUnit.SECONDS); // Returns null on success.
    // Only start read/write from here.
}
~~~

This is an **illustrative snippet**; `SocketAddress remote` must be defined beforehand and `IOException`, `InterruptedException`, `ExecutionException`, and `TimeoutException` must be handled. **Note** that the timeout on `get` only limits how long the caller waits; it does not impose a uniform socket connect timeout across all providers. If time runs out while the connection is still pending, you must have an explicit stop/close/cancel policy.

### 4.2. Callback Connect and Attachment

~~~java
CompletableFuture<Void> connected = new CompletableFuture<>();

socket.connect(remote, connected,
        new CompletionHandler<Void, CompletableFuture<Void>>() {
            @Override
            public void completed(Void ignored,
                                  CompletableFuture<Void> promise) {
                promise.complete(null);
            }
            @Override
            public void failed(Throwable error,
                               CompletableFuture<Void> promise) {
                promise.completeExceptionally(error);
            }
        });
~~~

This is an **illustrative adapter**. `CompletionHandler` performs an essential job: reporting connection success/failure to the promise exactly once. `CompletableFuture` is **created by the application**; `connect` with a callback does not return a Future.

In a server implementation, after connect succeeds, transfer data or send the protocol handshake message; do not perform heavy work directly on the completion thread. Callbacks may run on the channel's thread pool, so blocking for long can impact other connections.

## 5. Completing read/write: TCP Is a Byte Stream, Not a Message Stream

TCP **does not automatically preserve message boundaries across `write` calls**. One sender call `write("ABCDEF")` may be observed on the receiving side as:

~~~text
read #1: "AB"
read #2: "CD"
read #3: "EF"
~~~

or all 6 bytes read in a single call, depending on buffers, network stack, and timing. Such splitting/coalescing is standard TCP behavior.

A callback `completed(2, request)` with a buffer capacity of 6 does not mean the message is only 2 bytes long. It tells you **the operation just received 2 bytes**; how many bytes belong to the message must be known by the protocol/application.

### 5.1. How Do You Know When You Have Read Enough?

There are three common strategies:

1. **Fixed length**: the body is known to be exactly 4 bytes; read until the buffer contains 4 bytes.
2. **Length-prefix protocol**: read a fixed-length header, parse `N`, validate `N` against limits, then read all `N` bytes. Must guard against oversized/malicious lengths.
3. **Delimiter protocol**: read until `\\n` or a defined delimiter, handling delimiters split across buffers and enforcing a size limit.

In the Section 10 demo, the test protocol is **fixed**: the client sends `ping` (4 bytes), and the server replies `pong!` (5 bytes). This gives `readFully` a clear termination point.

### 5.2. Partial Write and ByteBuffer

A single write returns the `count` of bytes transferred into the socket layer. If `buffer.hasRemaining()` is still true, submit the next write **after the current operation completes**.

~~~java
int total = 0;
while (source.hasRemaining()) {
    int count = socket.write(source).get(5, TimeUnit.SECONDS);
    if (count <= 0) {
        throw new IOException("Write made no progress");
    }
    total += count;
}
~~~

This is an **illustrative snippet**. With remaining data in the source buffer, a count of 0 is not inherently a protocol error, though the demo fails fast to avoid a busy loop. Production applications can retry with backoff, deadlines, and a no-progress limit.

### 5.3. Partial Read and End-of-Stream

~~~java
int total = 0;
while (target.hasRemaining()) {
    int count = socket.read(target).get(5, TimeUnit.SECONDS);
    if (count == -1) {
        throw new IOException("EOF before complete message");
    }
    if (count == 0) {
        throw new IOException("Read made no progress");
    }
    total += count;
}
~~~

This is an **illustrative snippet** for a protocol requiring exactly `N` bytes. If the peer half-closes its output before `N` bytes arrive, `-1` is EOF, **not a socket `IOException`**; the code explicitly converts it into a **protocol error: truncated message**. For protocols allowing read-until-EOF, handle `-1` as a valid end instead of throwing an error.

### 5.4. EOF Is Specifically `-1`, Not `0`

| Read result | Meaning |
| --- | --- |
| `count > 0` | Some bytes were received |
| `count == 0` | The operation transferred no bytes; do not conclude EOF |
| `count == -1` | No more data due to end-of-stream |
| Exception | I/O failure, cancelled operation, timeout, or invalid channel/connection |

**`ByteBuffer.allocate(0)`** or a buffer with no `remaining()` space can cause a read to complete immediately with `0`, because there is nowhere to put bytes. Do not use an empty buffer to check whether the remote peer has closed.

## 6. Only One Pending Read and One Pending Write Per Socket

A distinctive property of `AsynchronousSocketChannel` compared to many file I/O approaches:

- There can be **one pending read**.
- There can be **one pending write**.
- **One read and one write** are allowed to be pending concurrently on the same connected channel.
- Submitting a **second read** before the previous read completes → `ReadPendingException`.
- Submitting a **second write** before the previous write completes → `WritePendingException`.

~~~java
Future<Integer> reading = socket.read(readBuffer);
Future<Integer> writing = socket.write(writeBuffer);
~~~

This is a **valid illustration** when the socket is connected and uses two separate buffers; full-duplex TCP permits concurrent opposite-direction read/write.

~~~java
Future<Integer> first = socket.read(bufferA);
Future<Integer> second = socket.read(bufferB); // ReadPendingException if first is pending.
~~~

This is an **anti-pattern**: if `first` has not completed, do not submit the second. Since back-to-back read operations can complete extremely fast, do not use this snippet as a unit test expected to always throw—you must control the pending state. **The right approach is to wait for completion before issuing the next read.**

Never share a single `ByteBuffer` across two pending I/O operations, even one read and one write. The Javadoc warns that buffers are not safe for concurrent asynchronous operations; moreover, Java memory visibility and `position/limit` require clear ownership.

### 6.1. ByteBuffer Is a Byte Region, Not a String

To send:

~~~java
ByteBuffer send = ByteBuffer.wrap(
        "ping".getBytes(StandardCharsets.UTF_8));
~~~

To receive:

~~~java
ByteBuffer receive = ByteBuffer.allocate(4);
// After read is full and complete:
receive.flip();
String text = StandardCharsets.UTF_8.decode(receive).toString();
~~~

These are illustrative examples. `flip()` switches a buffer that just received bytes into reading mode: `limit` becomes the prior `position`, and `position` resets to 0. **Never flip/read/clear a buffer while I/O is pending.**

With Vietnamese or non-ASCII Unicode, a UTF-8 character can span multiple bytes; if reading a stream in chunks, use a `CharsetDecoder` or an appropriate accumulating buffer so you do not split a multi-byte character across chunk boundaries.

## 7. Future: Results, Errors, and When to Wait

| Operation | `Future` | Successful `get()` |
| --- | --- | --- |
| `connect(remote)` | `Future<Void>` | `null` |
| `read(dst)` | `Future<Integer>` | byte count, or `-1` EOF |
| `write(src)` | `Future<Integer>` | bytes written |
| `server.accept()` | `Future<AsynchronousSocketChannel>` | new connected socket |

`Future.get()` can **block** the caller, even though `connect/read/write` initiates asynchronously. To check with a deadline:

~~~java
try {
    int n = pendingRead.get(5, TimeUnit.SECONDS);
    // Success: n may be -1, 0, or positive.
} catch (TimeoutException ex) {
    // WAIT TIMEOUT EXPIRED; I/O MAY STILL BE PENDING.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
} catch (ExecutionException ex) {
    Throwable cause = ex.getCause();
    // Real I/O error, e.g., AsynchronousCloseException.
} catch (CancellationException ex) {
    // Future was cancelled.
}
~~~

This snippet requires importing the exception types. Do not catch `Exception` and silently assume the socket read/wrote all bytes.

**`isDone()` does not mean success**: it is also true when the Future was cancelled or failed. `isCancelled()` reports cancellation status and **does not guarantee the write made no network changes**. To determine the outcome, inspect `get()`/exceptions per contract.

### 7.1. Future Is Not Automatically a CompletableFuture

`connect(remote)` returns `Future<Void>`, and `read(dst)` and `write(src)` return `Future<Integer>`. **Do not cast** them to `CompletableFuture` assuming `thenCompose` is available, as the API interface makes no promise about the concrete type.

If the application wants callback-based composition, create a separate `CompletableFuture` adapter: the `completed` callback calls `complete`, and the `failed` callback calls `completeExceptionally`, as shown in Section 10.

## 8. CompletionHandler: Decoupling Results from the Caller

General signatures:

~~~java
<A> void connect(SocketAddress remote, A attachment,
                 CompletionHandler<Void, ? super A> handler);

<A> void read(ByteBuffer dst, A attachment,
              CompletionHandler<Integer, ? super A> handler);

<A> void write(ByteBuffer src, A attachment,
               CompletionHandler<Integer, ? super A> handler);
~~~

These are **simplified signatures for learning**, not methods you define yourself. `A` is the *attachment* type—context passed back to the callback.

A result handler:

~~~java
socket.read(buffer, request,
        new CompletionHandler<Integer, Request>() {
            @Override
            public void completed(Integer count, Request req) {
                // count > 0: append bytes to protocol buffer.
                // count == -1: EOF.
                // If needed, submit the next read AFTER current completion.
            }

            @Override
            public void failed(Throwable error, Request req) {
                // Report error and clean up state/connection per policy.
            }
        });
~~~

This snippet requires `Request` as a custom context type; it is not a JDK class. **Do not submit the next I/O with the same buffer before the previous one finishes.** And do not block for long or wait on another Future inside an async pool handler if doing so could starve other completions.

### 8.1. What Should the Attachment Hold?

A state object typically holds:

- The `ByteBuffer` for that specific request.
- Expected logical message length and bytes received/written so far.
- Request ID, authentication/session state, and log correlation ID.
- The application result to notify the caller with.
- Deadline/cancellation state and a flag indicating whether the request has already completed.

Callbacks may run on a different thread from the caller. Mutable attachments are **not automatically thread-safe** merely because they are passed to `CompletionHandler`. For shared state, design proper synchronization/serial executors or use immutable messages.

### 8.2. Failed Handlers Must Be Observed

`failed(Throwable error,A attachment)` is not merely for calling `printStackTrace()` and leaving a pending business request stranded. It must deliver the outcome to the coordinator, clean up buffers, cancel dependent requests, and apply a close/retry policy.

In particular, **a failed connect closes the channel** per contract. Do not retry on the failed channel itself; if reconnecting, create a new channel and handle backoff/retry limits.

## 9. Two Very Different Kinds of Timeouts

### 9.1. Future.get Timeout

~~~java
int n = socket.read(buffer).get(5, TimeUnit.SECONDS);
~~~

After 5 seconds, `get` throws `TimeoutException` because **the caller stopped waiting**. It **does not automatically cancel the pending read**, nor does it allow arbitrary buffer reuse. Another read at this point can throw `ReadPendingException`.

### 9.2. Timeout of the read/write Operation Itself

`AsynchronousSocketChannel` also defines timed overloads:

~~~java
socket.read(buffer, 5L, TimeUnit.SECONDS, attachment, handler);
socket.write(buffer, 5L, TimeUnit.SECONDS, attachment, handler);
~~~

These are separate illustrative examples. If a real timeout occurs before completion, the handler's `failed` receives `InterruptedByTimeoutException`. Per the Java 21 Javadoc:

- A timeout may leave the channel or connection in an **inconsistent state**.
- If the provider cannot guarantee no bytes were read/written, subsequent reads/writes in that direction may throw an unspecified runtime exception.
- The state of the `ByteBuffer` associated with the operation is **undefined** after a timeout; discard that buffer or handle it with extreme care. Do not reset position and resend as if no bytes moved.
- Passing a timeout `<= 0` to this overload means **no timeout**, not "do not wait."

**Distinction:** `TimeoutException` from `Future.get` means **the caller's wait expired**; `InterruptedByTimeoutException` in `CompletionHandler.failed` means **an I/O operation timeout**. They are neither the same condition nor do they carry the same buffer guarantees.

### 9.3. Cancellation, Close, and Timeouts

The `AsynchronousChannel` Javadoc states that cancellation via `Future.cancel` is implementation-dependent for actual I/O. `cancel(true)` may cause the channel to be closed to interrupt the operation; buffers may be affected and bytes may have been partially transferred. Never treat cancel as a rollback.

`channel.close()` causes outstanding operations to terminate per contract, usually failing with `AsynchronousCloseException`. Once closed, new operations report `ClosedChannelException` or a corresponding error.

**Rule:** Upon timeout/cancel/close, never assume the stream is in its initial state. Re-evaluate connection and protocol state, clean up dependent requests, and open a new connection if needed.

## 10. Complete Java 21 Program — Loopback, Connect, Read, Write, EOF

To give the lesson verifiable stdout without **calling out to the Internet** or relying on external servers, the program creates both server and client in **the same process**:

1. The server calls `AsynchronousServerSocketChannel.open().bind(...)` on `InetAddress.getLoopbackAddress()`, port `0` (OS allocates a free port).
2. The server calls `accept()`, receiving `Future<AsynchronousSocketChannel>`.
3. The client calls `connect(...)` with `CompletionHandler<Void,CompletableFuture<Void>>`; `main` awaits the promise with a timeout and confirms connection success.
4. The server obtains the connected socket via `accepted.get(...)`.
5. The client sends `ping` using **Future write**; the server reads 4 bytes using **Future read**.
6. The server sends `pong!` using **CompletionHandler write**; the client reads 5 bytes using **CompletionHandler read**.
7. Both sides call `shutdownOutput()` in turn; the opposite side reads `-1` to demonstrate EOF on half-close.
8. The listener, client, and accepted peer are all closed with **try-with-resources**.

Each request uses its **own buffer**; full send/receive helpers handle **partial completion**. The program uses no sleeps/timing guesses, prints no random port numbers, and relies on no external Internet servers.

Create the file `src/main/java/demo/AsyncConnectReadWriteExample.java`:

~~~java
package demo;

import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousServerSocketChannel;
import java.nio.channels.AsynchronousSocketChannel;
import java.nio.channels.CompletionHandler;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class AsyncConnectReadWriteExample {
    private AsyncConnectReadWriteExample() {}

    static int writeAllWithFuture(AsynchronousSocketChannel channel,
                                  ByteBuffer source) throws Exception {
        int total = 0;
        while (source.hasRemaining()) {
            int count = channel.write(source).get(5, TimeUnit.SECONDS);
            if (count <= 0) {
                throw new IOException("Write made no progress");
            }
            total += count;
        }
        return total;
    }

    static int readFullyWithFuture(AsynchronousSocketChannel channel,
                                   ByteBuffer target) throws Exception {
        int total = 0;
        while (target.hasRemaining()) {
            int count = channel.read(target).get(5, TimeUnit.SECONDS);
            if (count == -1) {
                throw new IOException("EOF before complete message");
            }
            if (count == 0) {
                throw new IOException("Read made no progress");
            }
            total += count;
        }
        return total;
    }

    private static final class Transfer {
        final ByteBuffer buffer;
        final CompletableFuture<Integer> completion = new CompletableFuture<>();
        int total;

        Transfer(ByteBuffer buffer) {
            this.buffer = buffer;
        }
    }

    static CompletableFuture<Integer> withHandler(
            AsynchronousSocketChannel channel, ByteBuffer buffer,
            boolean writing) {
        Transfer state = new Transfer(buffer);
        if (!buffer.hasRemaining()) {
            state.completion.complete(0);
            return state.completion;
        }

        final class Handler implements CompletionHandler<Integer, Transfer> {
            void submit(Transfer request) {
                try {
                    if (writing) {
                        channel.write(request.buffer, request, this);
                    } else {
                        channel.read(request.buffer, request, this);
                    }
                } catch (RuntimeException error) {
                    request.completion.completeExceptionally(error);
                }
            }

            @Override
            public void completed(Integer count, Transfer request) {
                if (count == null || count <= 0) {
                    failed(new IOException("EOF or no I/O progress"), request);
                    return;
                }
                request.total += count;
                if (request.buffer.hasRemaining()) {
                    submit(request);
                } else {
                    request.completion.complete(request.total);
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
        try (AsynchronousServerSocketChannel server =
                        AsynchronousServerSocketChannel.open().bind(
                                new InetSocketAddress(
                                        InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel client =
                        AsynchronousSocketChannel.open()) {

            Future<AsynchronousSocketChannel> accepted = server.accept();
            CompletableFuture<Void> connected = new CompletableFuture<>();

            client.connect(server.getLocalAddress(), connected,
                    new CompletionHandler<Void, CompletableFuture<Void>>() {
                        @Override
                        public void completed(Void value,
                                              CompletableFuture<Void> promise) {
                            promise.complete(null);
                        }

                        @Override
                        public void failed(Throwable error,
                                           CompletableFuture<Void> promise) {
                            promise.completeExceptionally(error);
                        }
                    });

            connected.get(5, TimeUnit.SECONDS);
            System.out.println("connect-callback-completed=true");

            try (AsynchronousSocketChannel peer =
                    accepted.get(5, TimeUnit.SECONDS)) {
                System.out.println("accepted-open=" + peer.isOpen());

                int futureWritten = writeAllWithFuture(client,
                        ByteBuffer.wrap("ping".getBytes(StandardCharsets.UTF_8)));
                System.out.println("future-written=" + futureWritten);

                ByteBuffer receivedOnServer = ByteBuffer.allocate(4);
                System.out.println("future-read=" +
                        readFullyWithFuture(peer, receivedOnServer));
                receivedOnServer.flip();
                System.out.println("server-received=" +
                        StandardCharsets.UTF_8.decode(receivedOnServer));

                int callbackWritten = withHandler(peer,
                        ByteBuffer.wrap("pong!".getBytes(StandardCharsets.UTF_8)),
                        true).get(5, TimeUnit.SECONDS);
                System.out.println("callback-written=" + callbackWritten);

                ByteBuffer receivedOnClient = ByteBuffer.allocate(5);
                int callbackRead = withHandler(client, receivedOnClient, false)
                        .get(5, TimeUnit.SECONDS);
                receivedOnClient.flip();
                System.out.println("callback-read=" + callbackRead);
                System.out.println("client-received=" +
                        StandardCharsets.UTF_8.decode(receivedOnClient));

                peer.shutdownOutput();
                int clientEof = client.read(ByteBuffer.allocate(1))
                        .get(5, TimeUnit.SECONDS);
                System.out.println("client-eof=" + clientEof);

                client.shutdownOutput();
                int serverEof = peer.read(ByteBuffer.allocate(1))
                        .get(5, TimeUnit.SECONDS);
                System.out.println("server-eof=" + serverEof);
            }
        }
    }
}
~~~

Compile and run with **JDK 21** from the directory containing `src/`:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/AsyncConnectReadWriteExample.java
java -cp out demo.AsyncConnectReadWriteExample
~~~

**Exact stdout verified on Windows with loopback TCP:**

~~~text
connect-callback-completed=true
accepted-open=true
future-written=4
future-read=4
server-received=ping
callback-written=5
callback-read=5
client-received=pong!
client-eof=-1
server-eof=-1
~~~

### 10.1. Explanation of Each Output Line

- `connect-callback-completed=true`: the connect handler called `complete(null)` on the promise; `main` only prints after `get(...)` succeeds.
- `accepted-open=true`: the server obtained the connected `AsynchronousSocketChannel` from the `accept` Future; `peer` is open at the time of checking.
- `future-written=4`: the client transferred all 4 bytes of `"ping"` via Future write, looping on partial writes.
- `future-read=4`: the server received all 4 bytes into a buffer before decoding.
- `server-received=ping`: the server observed the exact contents over the TCP stream.
- `callback-written=5`: the server-side callback write sent all 5 bytes of `"pong!"`.
- `callback-read=5`: the client-side callback read received all 5 bytes.
- `client-received=pong!`: after `flip()` and UTF-8 decoding, the received data is intact.
- `client-eof=-1`: after `peer.shutdownOutput()` and consuming the response, a subsequent client read receives EOF.
- `server-eof=-1`: after `client.shutdownOutput()`, an additional server read receives EOF.

These lines reflect **results observed in the test environment**, not a guarantee that TCP everywhere always completes a read/write within a fixed time. That is why the helpers use `Future.get(5,SECONDS)` or `promise.get` to terminate the test if the peer fails to respond.

### 10.2. Why Does the Future Helper Use a Loop?

`writeAllWithFuture` issues one write, awaits its Future, increments the total, and continues if the buffer still has bytes. It never submits two pending writes on the same socket, so it does not trigger `WritePendingException`.

`readFullyWithFuture` uses a buffer of capacity `N` defined by the test protocol, awaits each read, increments the total, and returns only when `N` bytes are collected. EOF prior to `N` bytes is converted into an `IOException` explicitly reporting an **incomplete message**. In TCP generally, you must have **a way to determine message length upfront** to know what "enough" means.

### 10.3. Why Does the CompletionHandler Helper Use `Transfer`?

`Transfer` holds a dedicated `ByteBuffer` and promise for **one logical transfer**. On each callback:

1. `completed(count, request)` receives the byte count of the operation that just finished.
2. If count is positive, update `total`.
3. If the buffer still has remaining data/space, call `submit(request)` **after completion** to send/receive the next portion.
4. Once the buffer has no remaining bytes, complete the promise with the total byte count.
5. On `failed` or no progress, fail the promise via `completeExceptionally`.

The program chooses a **fail-fast policy on `count == 0` or premature EOF** for known `N`-byte messages rather than implementing retry/backoff for a high-load server. This is an area **to distinguish demo code from production**.

`CompletableFuture` in `main` is an adapter to wait for results in a fixed sequence within a test. In reality, `AsynchronousSocketChannel` handler overloads still return `void`; the adapter is added by the application to simplify coordination.

### 10.4. Half-Close

`peer.shutdownOutput()` only stops **sending** in the direction from `peer` to `client`; it does not necessarily close the socket in both directions immediately. Once the receiving side consumes all sent bytes, subsequent reads return `-1` upon observing EOF.

`shutdownInput()` and `shutdownOutput()` differ from `close()`: they pertain to individual send/receive directions. The application must define in the protocol when to signal completion, when to process ACKs, and when to close. Do not use EOF as a message delimiter if you want to keep a long-lived connection serving multiple requests.

## 11. Timeouts and Cancellation in Real Operations

To avoid hanging indefinitely when a peer stops responding:

- Maintain an **overall deadline** for the request/session.
- Limit outstanding I/O count and memory/buffer budgets.
- Use `get(timeout)` when awaiting a Future, knowing that underlying I/O may still be pending.
- When using timed I/O overloads, handle `InterruptedByTimeoutException` and **do not blindly reuse buffers in an undefined state**.
- When callbacks/promises report failure, clean up or close the connection per policy; never retry on a failed connect socket.
- If retrying, know whether the request is **idempotent**; resending a payment or write when the prior outcome is unknown can cause duplicate side effects.
- Cancellation/close does not guarantee undoing already-sent bytes; request IDs and **protocol-layer** ACKs are needed to reconcile business state.

### 11.1. TCP Backpressure

Sending too fast can cause socket writes to complete partially or stall because the peer reads slowly. Never create **hundreds of pending writes simultaneously on one connection**; `AsynchronousSocketChannel` allows only one outstanding write. Maintain a **per-connection outbound queue**; submit the next write **after the previous write completes**, respecting backpressure.

Similarly, allow only one pending read; once a full frame arrives, pass the data to a processing worker and submit the next read when the memory budget permits. If workers fall behind, keep the queue bounded and fail/close per policy instead of accumulating unbounded messages.

### 11.2. Readiness Is Not TCP Completion

Asynchronous I/O completion represents **completion of an invoked operation**, not `Selector` readiness. A non-blocking `SocketChannel`'s `Selector` tells you "you may read/write now" so your code calls the operation; `AsynchronousSocketChannel`'s `CompletionHandler` reports how many bytes the operation transferred.

Do not mix completion callback style with `SelectionKey` select-loop code thinking they mean the same thing. Both are modern Java APIs, yet they follow different dispatch models.

## 12. Errors, Exceptions, and Lifecycle

| Situation | Symptom | Handling Approach |
| --- | --- | --- |
| Read/write before connect succeeds | `NotYetConnectedException` | Wait for connect completion |
| Reconnecting when already connected | `AlreadyConnectedException` | Do not re-open connection on the same channel |
| New connect while connect is pending | `ConnectionPendingException` | Wait for current outcome |
| Accept when server is not yet bound | `NotYetBoundException` | Call `bind()` first |
| Two outstanding accepts on same listener | `AcceptPendingException` | Submit next accept after prior one completes |
| Two outstanding reads on same socket | `ReadPendingException` | Wait for prior read to finish |
| Two outstanding writes on same socket | `WritePendingException` | Serialize via outbound queue |
| Unresolved address | `UnresolvedAddressException` | Verify DNS/address |
| Unsupported address type | `UnsupportedAddressTypeException` | Use matching `SocketAddress`/provider |
| Connection refused | I/O failure such as `ConnectException` in callback/`ExecutionException.getCause()` | Report error, close connection, retry with backoff if business permits |
| Socket closed while waiting | `AsynchronousCloseException` or corresponding channel error | Fail request, clean up |
| `Future.get` timeout | `TimeoutException` | Do not assume I/O auto-cancelled |
| Timed `read/write` overload timeout | `InterruptedByTimeoutException` in handler | Handle undefined buffer/channel state |
| Future cancelled | `CancellationException` from `get` | Do not assume no bytes were transferred |
| Waiting thread interrupted | `InterruptedException` | Propagate error or restore interrupt and stop |
| Read returns `-1` | EOF, not an exception | Handle closure or truncated message per protocol |
| Read/write returns `0` | No progress made | Avoid spin; enforce limit/backoff |
| Channel group already shut down | `ShutdownChannelGroupException` | Do not submit to a stopped group |
| Peer vanishes while app is writing | Possible I/O failure, EOF on read, or half-closed state | Cancel dependent requests and clean up socket |

Do not treat every error as "peer disconnected" because some errors are **coordination bugs** (two pending reads, buffer misuse, incomplete connect), while others are environmental (timeouts, refused connections).

### 12.1. Retry Only After Understanding the Previous Attempt's State

If a write times out, the application **cannot be sure** how many bytes the peer received and processed. Resending the entire logical request on a new connection may create duplicates. For critical protocols, use request IDs, deduplication/idempotency, ACKs, or application-layer transactions. `Future` and `CompletionHandler` only provide the **I/O outcome**, not the peer's business outcome.

### 12.2. Socket Options Do Not Replace Protocols

`AsynchronousSocketChannel.setOption(...)` supports socket options like `TCP_NODELAY`, `SO_KEEPALIVE`, `SO_SNDBUF`, and `SO_RCVBUF` when supported by the provider. They can influence transmission behavior or OS-level dead-connection detection, but **they do not provide message framing, reliable retries, or TLS security**.

If a connection traverses an untrusted network, you must use appropriate encryption/authentication (TLS or a secured protocol); async TCP itself **does not encrypt**. Do not treat loopback examples as proof of Internet readiness.

## 13. Scaling Up to a Multi-Connection Client/Server

An application design:

~~~text
Listener accept()
    |
    +-- accepted channel A --> Session A
    |                         read pending <= 1
    |                         write pending <= 1
    |                         inbound frame parser
    |                         bounded outbound queue
    |
    +-- accepted channel B --> Session B
                              ...

Session:
    CONNECTED
        |
        +-- read completed(count) -> decode frame -> enqueue work
        |
        +-- write completed(count) -> flush remaining -> next message
        |
        +-- failed(error)/EOF -> close and cleanup
~~~

When a server wants to accept multiple clients, after an `accept` completes, the listener can submit **the next accept** and concurrently handle the new peer. However, do not call two `accept()`s on the same listener while the first accept is still pending, or `AcceptPendingException` may occur.

### 13.1. A Session Should Have Explicit States

- `CONNECTING`: read/write not yet allowed.
- `CONNECTED`: at most one pending read and one pending write; protocol defines framing.
- `CLOSING`: stop accepting new jobs, resolve outstanding I/O per policy.
- `CLOSED`: close channel, notify incomplete requests.

A session should not rely on multiple unsynchronized loose booleans where a late callback might reopen a cancelled request. Use a single-threaded state machine/serial executor or proper thread-safe primitives.

### 13.2. Validation, Message Sizes, and Resource Limits

Before trusting a length-prefix received from the network, check that it lies within valid bounds to avoid calling `ByteBuffer.allocate(Integer.MAX_VALUE)` on peer-controlled input. Limit frame size, total bytes, connection count, worker queue depth, deadlines, and send/receive rates.

If a client fails to finish a header or sends data very slowly, use appropriate timeouts and quotas; never let each client hold a buffer/connection indefinitely. **Async sockets do not automatically solve DoS or memory growth.**

### 13.3. Do Not Infer an Application ACK from a Write Future

A positive Future write count means **the operation handed bytes to the transport layer** per contract; it does not prove the peer received all bytes, decoded them, or processed them. To confirm business processing succeeded, the peer must send a **protocol-defined ACK**, and the client must read/verify that ACK.

## 14. Common Mistakes

**Mistake 1 — "`Connect()` returns `Future<Integer>` just like read/write."**  
No. Connect returns `Future<Void>`, where successful `get()` returns `null`; callbacks use `CompletionHandler<Void,A>`.

**Mistake 2 — "Right after `connect(...)`, read/write will definitely work."**  
No. Connect is asynchronous; wait for successful completion or handle `completed`. Before that, `NotYetConnectedException` occurs.

**Mistake 3 — "Connect callback `completed(null)` means failure."**  
No. `Void` carries no meaningful value, so `null` is normal.

**Mistake 4 — "One write corresponds to one read of the same size."**  
No. TCP is a byte stream; framing must be defined by the application.

**Mistake 5 — "`read()` returning 0 means the socket closed."**  
No. EOF is `-1`. A read of 0 simply means no bytes were transferred.

**Mistake 6 — "`Future.get(timeout)` cancelled the I/O upon expiration."**  
No. Caller timeout and operation timeout are different.

**Mistake 7 — "You can issue two overlapping reads to go faster."**  
Not on `AsynchronousSocketChannel`; there is at most one outstanding read and one outstanding write.

**Mistake 8 — "Issue two simultaneous writes to increase throughput."**  
Not on the same async socket; `WritePendingException` can occur. Queue writes per session.

**Mistake 9 — "Sharing one `ByteBuffer` across multiple requests is fine."**  
No. Buffer ownership must be explicit in asynchronous code.

**Mistake 10 — "Write completed means the peer processed the request."**  
No. An application-layer ACK is required.

**Mistake 11 — "Reading EOF before `N` bytes can count as a complete message."**  
Not if the protocol requires all `N` bytes. The test throws `"EOF before complete message"`.

**Mistake 12 — "Async sockets encrypt data automatically."**  
No. TCP has no built-in TLS/application security.

**Mistake 13 — "Two callbacks always run in the exact order requests were submitted."**  
There is no global completion ordering guarantee; coordinate state explicitly.

**Mistake 14 — "A read/write operation timeout does not affect the buffer."**  
False. The Javadoc warns that buffer state after `InterruptedByTimeoutException` may be undefined and the channel may enter an error state.

**Mistake 15 — "`cancel(true)` undoes sent data."**  
No. Real I/O may already have transferred bytes partially; cancellation does not create a rollback.

**Mistake 16 — "Accept returns a boolean telling whether a connection arrived."**  
No. The accept Future returns a connected `AsynchronousSocketChannel`; the callback receives the socket.

**Mistake 17 — "Closing the listener takes care of all accepted connections too."**  
Accepted sockets have their own lifecycles; each peer must be owned and closed properly.

**Mistake 18 — "Upon a connect event, you can allocate message buffers of whatever size the client sends without limits."**  
No. Network data is untrusted; enforce size limits, connection caps, and queue bounds.

## 15. Self-Check Questions and Exercises

**Question 1.** What does `client.connect(addr)` return?  
**Answer:** `Future<Void>`; `get()` returns `null` when the connection succeeds.

**Question 2.** What does `client.connect(addr, request, handler)` return?  
**Answer:** `void`; the handler uses `CompletionHandler<Void,A>` to receive success or error.

**Question 3.** Why not call `client.read(...)` immediately after calling connect?  
**Answer:** Connect may still be pending; wait for connect to complete. Before then, `NotYetConnectedException` may be thrown.

**Question 4.** Does `server.accept()` return `Future<Boolean>` or `Future<AsynchronousSocketChannel>`?  
**Answer:** `Future<AsynchronousSocketChannel>`; the result is the connected peer channel.

**Question 5.** If the read buffer has 10 bytes of space but the operation completes with 4, does that mean the message is only 4 bytes?  
**Answer:** No. TCP does not preserve message boundaries; the application must know/continue reading according to the framing protocol.

**Question 6.** Is `read` returning `-1` a socket I/O error?  
**Answer:** No. It is EOF; it may be a valid end or a truncated message depending on the protocol.

**Question 7.** Are two pending reads allowed on the same `AsynchronousSocketChannel`?  
**Answer:** No; `ReadPendingException` occurs if the first read has not completed. One read and one write in opposite directions may be pending simultaneously.

**Question 8.** In the example, why does the client wait on `connected.get(5,SECONDS)`?  
**Answer:** The promise adapter only completes when the connect callback invokes `completed`, preventing read/write submission on an unconnected channel.

**Question 9.** Why does the server wait on `accepted.get` before reading?  
**Answer:** To obtain the new `AsynchronousSocketChannel` representing the accepted connection.

**Question 10.** Does `futureWrite.get()` returning 5 mean the peer received and processed a 5-byte request?  
**Answer:** No. It reports the number of bytes transferred by the I/O write; peer processing is a separate outcome requiring an ACK.

**Question 11.** What is the difference between `TimeoutException` and `InterruptedByTimeoutException`?  
**Answer:** `TimeoutException` from `Future.get(timeout)` only indicates the caller waited too long. `InterruptedByTimeoutException` in a timed read/write handler indicates an operation timeout and can leave channel/buffer state undefined.

**Question 12.** In a read callback with `count=0`, should you treat it as EOF?  
**Answer:** No. EOF is `-1`. A no-progress policy is needed to avoid infinite spinning.

**Question 13.** What is the role of `shutdownOutput()`?  
**Answer:** Closes the socket's sending direction; the peer can read to EOF after consuming remaining bytes, while the receiving direction remains usable if not shut down.

**Question 14.** Can a callback run on the `main` thread?  
**Answer:** Never assume so. Handlers execute via the group/pool; if the initiating thread belongs to the pool and the operation completes immediately, the callback may run directly on that thread.

**Question 15.** Why not use a single `ByteBuffer` for multiple parallel callbacks?  
**Answer:** Buffers have mutable `position/limit`/bytes, and the contract forbids concurrent access while I/O is pending.

**Question 16.** When connect fails, can you retry on the same failed channel?  
**Answer:** You should not: the Javadoc states a failed connect closes the channel. When retrying per business logic, open a new channel and use backoff.

**Question 17.** Why did `readFully` in the example need specific capacities of 4 or 5?  
**Answer:** Because the demo protocol defines messages of those exact lengths. Real protocols must use framing such as length-prefix or delimiter.

**Question 18.** When a write times out, is it safe to reset the buffer and immediately resend the whole message?  
**Answer:** No. `ByteBuffer` state and how many bytes were transferred are uncertain; handle the request via protocol/cancellation/reconnection and idempotency.

## 16. Practice Checklist

- [ ] Use `AsynchronousSocketChannel` for connected streams and `AsynchronousServerSocketChannel` for accepting.
- [ ] Do not call read/write before connect completes.
- [ ] Connect Future returns `Void`, read/write return `Integer`, accept returns the connected socket.
- [ ] Implement both `completed` and `failed` branches when using handlers.
- [ ] Understand `Future.get()` can block; `get` timeout is not an operation timeout.
- [ ] Have no more than one pending read and one pending write on the same async socket.
- [ ] Use a dedicated buffer per pending I/O; do not modify `position/limit` before completion.
- [ ] Handle partial reads/writes until the full frame arrives per protocol.
- [ ] Distinguish `-1` EOF from `0` no progress.
- [ ] Do not treat a TCP socket as a pre-framed message queue.
- [ ] Use length-prefix/delimiter/fixed-length framing and enforce message size limits.
- [ ] Monitor the outbound queue/backpressure; do not spawn unbounded pending writes.
- [ ] Do not treat write completion as an application ACK.
- [ ] If using timed I/O handlers, handle `InterruptedByTimeoutException` and consider discarding the buffer/channel.
- [ ] Handle cancel/close carefully while requests are pending; never promise byte rollback.
- [ ] Manage the listener and each accepted/client socket with separate lifecycles.
- [ ] Limit connections, payloads, queues, retries, and wait times.
- [ ] Do not assume async TCP is encrypted; add appropriate security over untrusted networks.
- [ ] Use try-with-resources and shut down custom groups when owned to preserve resources.
- [ ] Verify APIs on modern JDKs and target providers; avoid legacy knowledge.

## 17. Official Java SE 21 Sources

- [AsynchronousSocketChannel](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousSocketChannel.html): connect Future/handler, read/write, one outstanding read and write, timeouts, shutdown, channel states.
- [AsynchronousServerSocketChannel](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousServerSocketChannel.html): bind, accept Future/handler, accepted socket, AcceptPendingException.
- [AsynchronousByteChannel](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousByteChannel.html): counts, partial reads/writes, EOF, and ByteBuffer ownership.
- [AsynchronousChannel](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousChannel.html): Future/CompletionHandler, close, cancel, and pending operations.
- [CompletionHandler](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/CompletionHandler.html): `completed`, `failed`, and attachment.
- [Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html): `get`, `isDone`, `cancel`, `isCancelled`.
- [CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html): application promise used to adapt callbacks.
- [ByteBuffer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/ByteBuffer.html): `wrap`, `allocate`, `hasRemaining`, `flip`, `position`.
- [AsynchronousChannelGroup](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousChannelGroup.html): group/pool and shutdown when managed by the application.
- [InetSocketAddress](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/InetSocketAddress.html): IP/port addresses, OS-assigned `port=0` on bind.

**Conclusion:** Completing `connect`, `read`, and `write` in Java NIO.2 means receiving **the outcome of each specific operation**: `Void` for connect, `Integer` for read/write, or an error in the Future/callback. Because TCP is a **byte stream**, you must handle partial I/O, framing, EOF, buffers, callback state, and backpressure yourself. Asynchronous operations avoid forcing the calling thread to wait immediately, yet they do not replace error handling, timeouts, authentication, and resource management.