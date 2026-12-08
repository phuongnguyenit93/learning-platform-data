# How Reactor and Proactor Differ in Notification Mechanism

> **Chapter:** Java I/O and Reactor  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients/servers with Netty, understanding EventLoop, Channel, pipelines/handlers, codecs, and TCP/UDP transports; managing ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel testing, and avoiding blocking the EventLoop.

When building servers with thousands of connections, we need to know **when a socket can read/write** and **when a read/write operation has completed**. These two questions lead to two important event-handling patterns: **Reactor** and **Proactor**. Their fundamental difference lies in **the content of the notification received from the I/O mechanism**, which determines who actively performs the I/O operation.

Within the scope of Netty and Java, understanding this clearly helps you choose the right APIs, structure EventLoops and pipelines, handle partial reads/writes, control backpressure, and avoid blocking threads serving multiple connections.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **readiness notification** in Reactor and **completion notification** in Proactor.
2. Draw the exact moment the application calls `read`/`write` in each model and identify who manages the I/O operation.
3. Relate **Java NIO `Selector`**, `SelectionKey`, and non-blocking `SocketChannel` to the Reactor model.
4. Relate the **Java NIO.2 `AsynchronousSocketChannel`** and `CompletionHandler` APIs to the Proactor style, while distinguishing an asynchronous API from the provider/OS's actual underlying implementation.
5. Explain the role of Netty's `EventLoop`, `Channel`, and `ChannelPipeline` in a Reactor-oriented architecture.
6. Properly handle partial read/write, buffer state, callback threads, backpressure, and resource lifecycles.
7. Choose testing methods to verify pipeline logic and real I/O behavior.

## 2. Context: Why Not Wait One Thread per Socket?

In a simple blocking model, code like this can pause waiting for data from one connection:

```java
Socket socket = serverSocket.accept();  // Wait for client.
InputStream input = socket.getInputStream();
int n = input.read(bytes);               // May wait for bytes to arrive.
```

If many rarely-sending connections must be served, having each thread wait on `read` can increase resource usage and scheduling overhead. The goal of event-driven I/O is to **separate waiting on socket activity from business processing work**.

There are at least two approaches:

- **Reactor:** The application registers interest in a socket's readiness state. The system notifies “ready to attempt read/write”; the application's handler **executes the read/write command**.
- **Proactor:** The application **initiates an asynchronous I/O operation** first. When that operation completes, the system notifies the result for the application to process.

Both can avoid the one-thread-per-connection model. Neither automatically guarantees that all operations are non-blocking across the entire application layer: callbacks can still contain blocking code, and an async API might be implemented by a provider using a thread pool.

## 3. Reactor: Notification That “I/O Is Ready”

**Reactor** relies on readiness events. The application monitors multiple I/O sources through an event demultiplexer, such as Java NIO `Selector`. When the system detects that a socket is ready to read, write, accept a connection, or finish connecting, the application is woken up and performs the next step.

```mermaid
sequenceDiagram
    participant App as Application / EventLoop
    participant Poller as Selector / epoll / kqueue
    participant OS as Kernel TCP socket
    App->>Poller: Register OP_READ interest
    App->>Poller: select() wait for events
    OS-->>Poller: Socket has data to read
    Poller-->>App: READ_READY
    App->>OS: read(buffer) on non-blocking socket
    OS-->>App: n bytes, 0, or -1
    App->>App: Decode, process; continue monitoring
```

### Three Key Points

1. **The notification only describes capability to perform I/O at the time observed.** It does not say the application has already read data.
2. **The application/transport actively calls I/O after the notification.** With Java NIO, we call `SocketChannel.read(ByteBuffer)` or `write(ByteBuffer)`.
3. **I/O calls must match non-blocking semantics.** An operation may return `0` when no bytes can be transferred yet; `read` returns `-1` at EOF. A single call does not necessarily read/write an entire message.

Java NIO event examples:

| `SelectionKey` | Readiness meaning | What the application typically does |
| --- | --- | --- |
| `OP_ACCEPT` | Server socket has a connection waiting to be accepted | `ServerSocketChannel.accept()` |
| `OP_CONNECT` | Non-blocking connection can be completed | `SocketChannel.finishConnect()` |
| `OP_READ` | Can try reading / has read state to handle | `SocketChannel.read(...)`, decode frame |
| `OP_WRITE` | Can try writing more to the socket | `SocketChannel.write(...)` for pending bytes |

**Note:** `OP_WRITE` is frequently ready whenever the socket has send buffer capacity. Always registering `OP_WRITE` interest even when the application has no pending data can wake up the event loop continuously and burn CPU. Enable `OP_WRITE` interest only while pending write data remains, and turn it off once finished.

### Readiness Does Not Mean Message Boundaries

TCP carries a **byte stream**. One send of `"HELLO\n"` may be read as `"HE"` and `"LLO\n"`; two sends may also arrive in a single read. Reactor only reports readability, without splitting messages itself. Thus, Netty requires framing decoders such as `LineBasedFrameDecoder` or `LengthFieldBasedFrameDecoder`.

### Level-Triggered and Edge-Triggered Readiness

Some poller mechanisms like Linux `epoll` support notification modes:

- **Level-triggered:** As long as the readiness condition holds, the poller may continue notifying across subsequent wait cycles.
- **Edge-triggered:** The poller notifies when readiness state transitions; to avoid missing remaining data, non-blocking code usually **reads/writes until the operation returns “would block”** (e.g., `EAGAIN`), then waits for a new event.

These are **two ways of triggering readiness**, and do not turn Reactor into Proactor. Java NIO `Selector` exposes a unified readiness API; how Netty uses epoll/kqueue internally depends on transport and version. Netty applications should not assume each `channelRead` corresponds to one kernel notification.

## 4. Proactor: Notification That “the I/O Operation Has Completed”

With **Proactor**, the application submits *a specific operation* such as “read data into this buffer” or “write these bytes,” then the I/O subsystem/provider executes the operation asynchronously and invokes a callback or completes a future when a result is ready.

```mermaid
sequenceDiagram
    participant App as Application
    participant API as Async I/O API / provider
    participant OS as Kernel / I/O subsystem
    App->>API: read(buffer, CompletionHandler)
    API->>OS: Initiate read operation
    Note over App,OS: Application continues other work
    OS-->>API: Read operation completes
    API-->>App: completed(n bytes, buffer)
    App->>App: Retrieve transferred data, process
    App->>API: Submit next read operation
```

Key points:

1. **The read/write request is submitted before the notification.** The completion callback is tied to an already-initiated I/O operation.
2. **The callback reports the operation's outcome**, such as byte count transferred, EOF, or error; the application does not issue another read call *for that same completed operation*.
3. **The application must still decide the next action**, such as reading more after a callback, sending a response, or closing the connection.
4. **Completing one read/write operation does not mean completing an application message.** One read may transfer fewer bytes than the required frame; one write may transfer fewer bytes than requested.
5. **Completion does not mean the peer has processed the data.** A successful write completion callback on the sender does not replace a business-layer ACK.

On some platforms, true I/O completion is supported by the OS, such as Windows I/O Completion Ports (IOCP). APIs like Java NIO.2 provide a **completion contract** to the program; **how the provider implements it underneath can vary**: native completion, readiness plus workers, or a thread pool. Therefore, do not assume every API with `CompletionHandler` has the kernel directly executing all asynchronous I/O.

## 5. Comparing the Two Models Through a Read Event

Suppose a client sends `PING\n` to the server:

| Question | Reactor | Proactor |
| --- | --- | --- |
| How does the application start? | Register interest in **readiness** | Submit an **async read request into a buffer** upfront |
| What is notified? | “Socket is readable” | “Read operation has completed” |
| After notification, who issues the read for this operation? | Application-side handler/transport calls `read` | No need to call again for **the completed operation**; data/result is already present |
| Is data in the application buffer when the callback runs? | Must read into buffer after notification | Typically already transferred into the buffer given in the async read request |
| Can the byte count be partial? | Yes | Yes |
| Must the next read request be arranged? | Keep readiness interest / read when ready | Typically must initiate the next async read |
| Example API | Java NIO `Selector` + non-blocking `SocketChannel` | Java NIO.2 `AsynchronousSocketChannel` + `CompletionHandler` |
| Can application code block inside the callback? | Yes, and it causes harm | Yes, and it harms completion/worker threads |
| Does a write outcome prove the peer finished processing? | No | No |

The two models are often summarized briefly as:

```text
Reactor:
    Watch READ_READY → receive event → call read() → process data

Proactor:
    Initiate async read(buffer) → receive READ_COMPLETED → process data
```

This is a **difference in the I/O coordination interface**. In real systems, components may mix mechanisms; never label an entire system solely based on whether it uses a callback or a future.

## 6. Java NIO Selector Example: Reading on Readiness

The example below builds a server observing received byte counts using Java NIO. It **only illustrates the Reactor mechanism**; bytes are read and discarded without a protocol/framing or client response.

This is a **complete, compilable example** using `java.util.Iterator` to traverse selected events:

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.util.Iterator;

public final class ReactorReadServer {
    public static void main(String[] args) throws IOException {
        try (Selector selector = Selector.open();
             ServerSocketChannel server = ServerSocketChannel.open()) {

            server.configureBlocking(false);
            server.bind(new InetSocketAddress(9000));
            server.register(selector, SelectionKey.OP_ACCEPT);

            while (true) {
                selector.select(); // Wait for readiness, do not spin continuously.
                Iterator<SelectionKey> it =
                    selector.selectedKeys().iterator();

                while (it.hasNext()) {
                    SelectionKey key = it.next();
                    it.remove();

                    if (!key.isValid()) {
                        continue;
                    }

                    try {
                        if (key.isAcceptable()) {
                            SocketChannel client = server.accept();
                            if (client != null) {
                                client.configureBlocking(false);
                                client.register(
                                    selector,
                                    SelectionKey.OP_READ,
                                    ByteBuffer.allocate(4096)
                                );
                            }
                        } else if (key.isReadable()) {
                            SocketChannel client = (SocketChannel) key.channel();
                            ByteBuffer buffer = (ByteBuffer) key.attachment();

                            buffer.clear();
                            int n = client.read(buffer); // Actual I/O after readiness.

                            if (n == -1) {
                                key.cancel();
                                client.close();
                            } else if (n > 0) {
                                System.out.println("Read " + n + " bytes");
                            }
                            // n == 0: no readable bytes yet, wait for next round.
                        }
                    } catch (IOException error) {
                        key.cancel();
                        key.channel().close();
                    }
                }
            }
        }
    }
}
```

**Observation:** `selector.select()` returns selection keys that have events. **Only afterward** does the code call `client.read(buffer)`. Even though the socket was marked readable, `read` can still return `0`; at EOF, it returns `-1`. Here, each received block of bytes prints its byte count and discards the contents. To decode messages, you must **accumulate data across reads** and handle frame boundaries—not `clear()` and drop incomplete frames as in this observation-only demo.

To build a bidirectional server, add write logic:

- Use an outbound `ByteBuffer` holding unsent bytes.
- When `SocketChannel.write(buffer)` consumes only part, preserve the buffer's `position`.
- Enable `OP_WRITE` when pending bytes remain; clear `OP_WRITE` when the queue is empty.
- Never use a busy `while` loop waiting for writes to finish inside a readiness handler.

In Java NIO, `Selector` can serve many `SocketChannel`s on one thread. If business processing on that thread takes too long, other connections suffer latency as well.

## 7. Java NIO.2 Example: Receiving Completion After Requesting a Read

The Java NIO.2 API allows initiating a read via `AsynchronousSocketChannel.read` and receiving results through `CompletionHandler`. The illustration below uses a TCP server listening on port 9001; each connection registers one read and then registers the next upon completion callback. Framing and responses are omitted to keep focus on completion.

```java
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousServerSocketChannel;
import java.nio.channels.AsynchronousSocketChannel;
import java.nio.channels.CompletionHandler;
import java.io.IOException;
import java.util.concurrent.CountDownLatch;

public final class CompletionReadServer {
    public static void main(String[] args) throws Exception {
        AsynchronousServerSocketChannel server =
            AsynchronousServerSocketChannel.open()
                .bind(new InetSocketAddress(9001));

        System.out.println("Listening on :9001");
        acceptNext(server);

        // Only keeps main thread alive; does not run in completion callback.
        new CountDownLatch(1).await();
    }

    private static void acceptNext(AsynchronousServerSocketChannel server) {
        server.accept(null,
            new CompletionHandler<AsynchronousSocketChannel, Void>() {
                @Override
                public void completed(AsynchronousSocketChannel client,
                                      Void ignored) {
                    acceptNext(server); // Continue accepting other connections.
                    readNext(client, ByteBuffer.allocate(4096));
                }

                @Override
                public void failed(Throwable error, Void ignored) {
                    // Minimal example: observe error; real systems need
                    // bounded retry, shutdown/resource cleanup.
                    error.printStackTrace();
                }
            });
    }

    private static void readNext(AsynchronousSocketChannel client,
                                 ByteBuffer buffer) {
        buffer.clear();
        client.read(buffer, buffer,
            new CompletionHandler<Integer, ByteBuffer>() {
                @Override
                public void completed(Integer n, ByteBuffer buf) {
                    if (n == -1) {
                        closeQuietly(client);
                        return;
                    }

                    if (n > 0) {
                        buf.flip();
                        System.out.println("Read " + n + " bytes");
                        // Observation only here, not parsing or storing bytes.
                    }

                    // Previous operation completed: register next async read.
                    readNext(client, buf);
                }

                @Override
                public void failed(Throwable error, ByteBuffer buf) {
                    error.printStackTrace();
                    closeQuietly(client);
                }
            });
    }

    private static void closeQuietly(AsynchronousSocketChannel client) {
        try {
            client.close();
        } catch (IOException ignored) {
            // No way to recover a closing connection.
        }
    }
}
```

In this model, **`client.read(buffer, buffer, handler)` is called before** the `completed` callback fires. When the callback receives `n > 0` bytes, they have already been placed into the operation's buffer, so no extra read call is needed for that exact chunk of bytes. Calling `readNext` **initiates the next read**, not re-reading data from the completed operation.

**Example limitations:** This is observation/lab code, not a production server. It lacks connection limits, framing, timeout/idle policies, safe accept retries, server shutdown mechanics, or separating blocking logging from callbacks. A provider may run callbacks on a thread pool and implement I/O differently per OS; the example only demonstrates **Java NIO.2's completion interface**.

### Buffer Safety When Using Completion

While an asynchronous read has not yet completed:

- **Do not modify or reuse** the operation's `ByteBuffer` from another thread.
- Read data from the buffer only after the callback/future signals completion (and run `flip()`/`compact()` according to your handling logic).
- With TCP, multiple callbacks may hold fragments of one frame, so keep an accumulation buffer or decoder.
- Avoid issuing overlapping reads disallowed by the API; `AsynchronousSocketChannel` can throw `ReadPendingException` if a read is already pending. Similarly, an overlapping write throws `WritePendingException`.
- Completion callbacks may arrive on provider-managed threads; if multiple callbacks/tasks share session state, define synchronization policies and object lifetimes.

One `read` completing with `n` bytes does not mean an HTTP request, text line, or long message is finished. Async writes can also complete with fewer bytes than remained in the buffer: check `hasRemaining()` and initiate the next write for the rest.

## 8. How Does Netty Apply Reactor?

In typical Netty 4.x deployments with NIO, epoll, or kqueue, the overall architecture is usually described as **Reactor**:

```mermaid
flowchart LR
    C["TCP clients"] --> K["Kernel socket readiness"]
    K --> E["Netty EventLoop"]
    E --> CH["Channel read/write"]
    CH --> P["ChannelPipeline"]
    P --> D["Frame / message decoder"]
    D --> H["Application handler"]
    H --> O["Outbound handlers"]
    O --> CH
```

- `ServerBootstrap` configures the listening server channel; the boss EventLoop typically handles accepting connections.
- Worker `EventLoop`s bind to child `SocketChannel`s and handle read/write events across many connections.
- Netty's transport uses readiness to perform non-blocking I/O; after reading bytes, it pushes them through `ChannelPipeline` as events/messages.
- `ChannelInboundHandler` and `ChannelOutboundHandler` handle protocol layers, codecs, and business logic.
- APIs such as `channel.writeAndFlush(...)` return `ChannelFuture` to track the asynchronous Netty write process.

**Having futures/callbacks does not turn Netty into a Proactor.** `ChannelFutureListener` is a way to observe Netty operation completion; the underlying I/O driver in Netty's NIO transport remains readiness-based. The core distinction is **whether the OS/API notifies readiness conditions or notifies the result of already-initiated I/O**.

### Netty Pipeline Example in the Reactor Model

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class DemoInitializer
        extends ChannelInitializer<SocketChannel> {

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast(new LineBasedFrameDecoder(8192))
            .addLast(new StringDecoder(StandardCharsets.UTF_8))
            .addLast(new StringEncoder(StandardCharsets.UTF_8))
            .addLast(new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String line) {
                    // Once transport reads bytes and decoder produces a message,
                    // handler runs business logic without calling socket.read().
                    ctx.writeAndFlush("ACK: " + line + "\n");
                }

                @Override
                public void exceptionCaught(
                        ChannelHandlerContext ctx, Throwable cause) {
                    cause.printStackTrace();
                    ctx.close();
                }
            });
    }
}
```

Difference from the plain Java `Selector` example: Netty application code **does not directly** check `SelectionKey.OP_READ` or call the JDK's `SocketChannel.read(ByteBuffer)`. Netty hides those details behind Channels, EventLoops, and handler callbacks. However, at the transport level, Netty NIO/epoll/kqueue still operates mainly as **readiness → Netty reads/writes → pipeline callbacks**.

On the outbound path, `ctx.writeAndFlush(...)` travels backward through outbound handlers to encode the `String` before the transport sends bytes. Future completion does not prove the client processed the `ACK`; if the protocol needs business confirmation, use a dedicated application acknowledgment.

### One EventLoop Can Serve Many Channels

```text
Worker EventLoop #1
  ├─ Channel A: socket ready → read → decode → handler
  ├─ Channel B: pending write → retry when ready
  ├─ Channel C: run scheduled task
  └─ Wait for / receive new readiness events
```

Netty reduces thread counts compared to thread-per-connection, yet CPU is not free: if a handler runs `Thread.sleep()`, synchronous database queries, or heavy computation on the EventLoop, Channels sharing that EventLoop slow down too. When blocking work is required, use an executor outside the EventLoop, then dispatch results back to the right Channel/EventLoop.

## 9. Readiness and Completion Under Partial Read/Write

The two models differ in notification style, yet **both must handle partial I/O**.

### Partial Write Example

Suppose 10 KiB of data needs to be sent:

- **Reactor:** Socket is writable, application calls `write(buffer)`, and the kernel accepts 4 KiB. `ByteBuffer` still has 6 KiB. The application keeps the remainder and continues when writable again. Never reset `position` to rewrite the 4 KiB already sent.
- **Proactor:** Application submits an async write for 10 KiB. Completion reports 4 KiB transferred. The application checks `buffer.hasRemaining()` and initiates another async write for the remaining 6 KiB.

Similarly, for reads:

- A readiness event may lead to `read` returning `0`, some bytes, or `-1` on EOF.
- A completion callback may report fewer bytes than expected for a message, an error, or EOF; buffers and decoders must still reassemble complete frames.

**Neither model automatically fixes protocol framing.** Over TCP, the system must locate message boundaries via delimiters, length prefixes, fixed lengths, or stateful parsers.

### Why Calling `read` Multiple Times Is Not Busy Waiting

In Reactor, a non-blocking read loop can continue as long as the operation keeps returning bytes. Once `read` returns `0`/would-block, you must go back to waiting for readiness rather than looping endlessly. In Proactor, a callback typically initiates a new async read; the new operation is completed by the provider when a result arrives, rather than having the callback sleep in a `while` loop.

Avoid "reading until a full message arrives" using a `while` loop on an EventLoop if any step might block; use an accumulating decoder and yield control back to the I/O scheduler.

## 10. Which Choice Is Appropriate?

There is no single answer saying “Proactor is always faster” or “Reactor is always easier” for every system. Both models scale well given appropriate design, runtime, kernel, and application structure.

| Selection criterion | Reactor / readiness | Proactor / completion |
| --- | --- | --- |
| Familiar Java API | `Selector`, non-blocking `SocketChannel` | `AsynchronousSocketChannel`, `CompletionHandler` |
| Observation workflow | Wait for socket ready, call read/write yourself | Submit async request, wait for completion result |
| Handling many sockets | One or more event loops multiplex many Channels | Provider/completion executor serves many async requests |
| Managing partial I/O | Track unread/unwritten bytes and readiness interest | Track each operation's result and initiate next operation |
| Threading control | Loop/handler threads are usually clear | Must understand which executor/provider invokes completion callbacks |
| Common pitfalls | `OP_WRITE` spin, incomplete drain in edge-triggered mode, blocking EventLoop | Overlapping pending reads/writes, mutating buffer before completion, blocking callbacks |
| Integration in traditional Netty 4.x | Aligns directly with NIO/epoll/kqueue Channel/EventLoop design | Check specific API/transport; callbacks or futures alone do not imply Proactor |

When studying the Netty module, a practical approach is:

1. Understand `Selector`/readiness to see what signals Netty receives from the OS.
2. Understand completion to read Java NIO.2 docs accurately and avoid misinterpreting futures.
3. Master Netty `ChannelPipeline`, `ByteBuf`, codecs, TLS, and backpressure before tuning EventLoop counts or transports.
4. Choose mechanisms based on real library and transport capabilities, **measuring performance** rather than guessing from pattern names.

## 11. Impact on ByteBuf, Backpressure, and TLS

### ByteBuf and Reference Counting

In Netty, inbound data often passes through reference-counted `ByteBuf`s. If a handler keeps a buffer for asynchronous processing, decide who is responsible for `retain()`/`release()` or copying into independent data. `SimpleChannelInboundHandler` by default auto-releases reference-counted messages it consumes after the callback; never retain such a `ByteBuf` without managing its lifecycle.

In Java NIO.2, `ByteBuffer` does not use Netty-style reference counting, yet has a similar **memory-lifetime constraint**: never reuse, `clear()`, or mutate a buffer's contents while an async operation is still pending.

### Backpressure

Both Reactor and Proactor face situations where a producer emits data faster than the peer consumes it. Application queues, Netty's outbound queue, and kernel send buffers can accumulate.

- In Netty, `Channel.isWritable()` and `channelWritabilityChanged` are typically used to pause/resume data sources according to `WRITE_BUFFER_WATER_MARK`.
- In Proactor, applications still need to bound in-flight operations, pending bytes, emission rates, and when to start the next write.
- A completion signal does not mean "send endlessly"; bound both buffers and concurrent async operations to avoid memory overload.
- Never use a completed `ChannelFuture` or async write completion as confirmation that the peer has processed the data.

### TLS and UDP

With TLS, `SslHandler` adds TLS decryption/encryption to Netty's pipeline. Handshake and record processing are asynchronous protocol/application states; they **do not determine Reactor vs. Proactor** at the transport layer.

With UDP, readiness can notify when a datagram socket has data, while completion APIs can notify when a datagram receive finishes. **UDP preserves datagram boundaries**, unlike TCP's byte stream, yet the distinction between "ready" and "completed" still applies. UDP lacks TCP-style flow control and ACKs; the application protocol must handle packet loss, duplication, or reordering if reliability is required.

## 12. Testing and Practical Observation

### What Does EmbeddedChannel Test?

`EmbeddedChannel` is suited for testing a `ChannelPipeline`/handler/codec **without opening network sockets**. For example, it verifies that two fragments `"PI"` and `"NG\n"` passing through `LineBasedFrameDecoder` become a single `"PING"` message.

It **does not faithfully simulate** `Selector` reporting `OP_READ`, how the kernel marks sockets writable, Java NIO.2 completion mechanics, congestion control, RTT, or kernel buffers. Hence a green `EmbeddedChannel` test does not prove a Reactor/Proactor transport behaves properly in real environments.

### Lab A — Observing Selector

Use `ReactorReadServer` on port 9000. Send data from a TCP client in two batches:

```text
Batch 1: PI
Batch 2: NG\n
```

Investigate why the byte counts printed in the terminal may split/merge differently from the send calls. Extend the code to accumulate bytes up to `\n`, extract frames, and handle `PING`. Then add a response queue and `OP_WRITE`; compare CPU usage when `OP_WRITE` is always enabled versus enabled only when bytes are pending.

### Lab B — Observing Completion

Use `CompletionReadServer` on port 9001. Place breakpoints at:

```java
client.read(buffer, buffer, completionHandler);
```

and inside `completed(Integer n, ByteBuffer buf)`. Identify two milestones:

1. **Read initiation:** the operation has been requested; bytes are not necessarily present yet.
2. **Read completion:** the callback receives the number of bytes already transferred into the buffer.

Extend the example with a `\n`-terminated line protocol. Accumulate bytes across multiple callbacks and ensure pending buffers are never reused prematurely. Also test abrupt client disconnects.

### Lab C — Observing Netty EventLoop

Create a Netty TCP server with pipeline: `LineBasedFrameDecoder → StringDecoder → StringEncoder → business handler` (with `ctx.writeAndFlush(...)` in the business handler, outbound travels backward through the preceding `StringEncoder`). Log `Thread.currentThread().getName()` in `channelActive` and `channelRead0` in a test environment. Send data from multiple connections and answer:

- Does every connection get its own dedicated thread?
- Why doesn't the handler call the JDK's `SocketChannel.read(ByteBuffer)` directly?
- When a handler performs a blocking operation, why can other Channels sharing the EventLoop slow down?
- Why doesn't `ChannelFutureListener` prove the transport is using Proactor?

### Self-Check Questions

1. A socket is reported **READ_READY**. Are bytes already in the application's `ByteBuffer`? Who performs the next step?
2. A callback receives **READ_COMPLETED(128)**. What does “128” prove and what does it not prove?
3. In Reactor, why register `OP_WRITE` only when pending data exists?
4. If an async write requests 4096 bytes and the callback returns 1024, what must be done?
5. Does Java NIO.2 `CompletionHandler` guarantee the kernel directly invokes the callback via a native completion queue?
6. Netty uses `ChannelFuture`/listeners, so why can it still be described as a Reactor architecture?
7. When TCP delivers a partial message, do the two models differ in principle regarding framing?
8. A Netty handler holds a `ByteBuf` to hand off to another executor: what can cause a use-after-release error?

## 13. Knowledge Summary

**Reactor notifies “I/O is ready” and then the application executes I/O. Proactor accepts an I/O request first and notifies “I/O completed” afterward.** The difference lies in **the timing and meaning of the notification**, not in whether both use callbacks, futures, or thread pools. Java NIO `Selector` embodies readiness-based operation; Java NIO.2 `AsynchronousSocketChannel` exposes a completion interface; Netty 4.x with NIO/epoll/kqueue typically structures I/O as Reactor via `EventLoop` and `ChannelPipeline`. Regardless of model, applications must still handle partial I/O, message boundaries, backpressure, buffer lifetimes, and bounding work inside callbacks.
