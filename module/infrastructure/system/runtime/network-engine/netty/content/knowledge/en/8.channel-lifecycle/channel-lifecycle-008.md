# write, flush, and writeAndFlush

## 1. Why Has the Server Called write Yet the Client Still Receives No Reply?

A Netty TCP server receives a `PING` command. The handler executes:

```java
ctx.write("PONG\n");
```

There is no Java error and the call may return a `ChannelFuture`. Yet the client side is still waiting for data. Changing it to:

```java
ctx.writeAndFlush("PONG\n");
```

makes the client receive the reply. The reason is that **`write` and `flush` are two distinct operations** in Netty's outbound model.

- **`write(message)`:** passes the message into the outbound processing path and requests a write. The message may be encoded and placed into the channel's pending write buffer. Normally, without a flush request, bytes remain in the pending queue.
- **`flush()`:** requests pushing messages that were already `write`n but are awaiting flush down to the transport. Netty attempts to send data as capacity currently allows; if the socket cannot write it all, the remainder continues to be tracked.
- **`writeAndFlush(message)`:** performs the write operation and a flush request in a single convenience call. In intent, it is equivalent to `write(message)` followed by `flush()` at the same outbound point, convenient for sending a single message immediately.

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, distinguishing these three operations helps build asynchronous clients/servers with `EventLoop`, `Channel`, `ChannelPipeline`, codecs, and TCP/UDP. It also governs how you observe `ChannelFuture`, manage `ByteBuf` and reference counting, implement backpressure, coordinate TLS, and test via `EmbeddedChannel` without blocking the event loop.

**Lesson goal:** understand when a message is encoded, queued, requested to flush, written to the kernel, and potentially processed by the receiver; choose flush policies matching latency/throughput goals; and know how to check errors and clean up resources when the channel closes.

## 2. The Three APIs from the Perspective of Channel and ChannelHandlerContext

| API | Typical return value | Practical meaning |
| --- | --- | --- |
| `channel.write(msg)` | `ChannelFuture` | Starts outbound write from the tail of the pipeline; does not proactively flush yet |
| `channel.flush()` | `Channel` | Requests flushing already-written data via the channel; no separate future for the flush command itself |
| `channel.writeAndFlush(msg)` | `ChannelFuture` | Writes then flushes from the tail of the pipeline |
| `ctx.write(msg)` | `ChannelFuture` | Starts write from the current context's position, traversing outbound handlers ahead of it |
| `ctx.flush()` | `ChannelHandlerContext` | Flushes along the outbound path starting from the current context |
| `ctx.writeAndFlush(msg)` | `ChannelFuture` | Writes and flushes from the current context |

`write` methods have overloads accepting a `ChannelPromise` when the application wants to supply a specific promise. In most ordinary handlers, the overload returning `ChannelFuture` is enough to attach listeners.

A misconception to avoid: **`flush()` itself does not return a `ChannelFuture` for all pending data**. To track the result of individual written messages, retain the future returned by `write`/`writeAndFlush` and observe when flushing and writing finish.

### Three Basic Scenarios

```java
// Scenario A: send individual replies with an immediate flush request.
ChannelFuture f1 = ctx.writeAndFlush("ONE\n");

// Scenario B: batch two messages, then issue one flush request.
ChannelFuture f2 = ctx.write("TWO\n");
ChannelFuture f3 = ctx.write("THREE\n");
ctx.flush();

// Scenario C: written only, not flushed yet.
// Over TCP, do not expect the client to receive data right now.
ChannelFuture f4 = ctx.write("FOUR\n");

// At an appropriate later event:
ctx.flush();
```

Even though `f2`/`f3` were created before `flush()`, those futures can still complete when the actual write happens later. If `flush()` is called first and then `write("FOUR\n")`, the earlier flush **does not automatically flush** the newer message.

## 3. Which Layers Does Data Traverse?

To clearly see each layer's responsibility, suppose a handler writes the string `"PONG\n"` on a TCP channel with `StringEncoder`.

```mermaid
flowchart TB
    A["Business handler<br/>ctx.write('PONG\\n')"]
    B["Outbound handlers<br/>StringEncoder: String → ByteBuf"]
    Q["Netty outbound buffer<br/>queued write, not yet flushed"]
    F["ctx.flush()<br/>moves pending writes to flushed state"]
    T["Transport/EventLoop<br/>attempts to write bytes to socket"]
    K["Kernel TCP send buffer<br/>paced by socket and TCP"]
    N["Network and receiver TCP"]
    D["Client decoder + handler"]
    A --> B --> Q --> F --> T --> K --> N --> D
```

This is a **logical model**, not a guarantee that every implementation always copies data through the exact depicted memory regions. Netty may use heap/direct buffers, gathering writes, native transports, or other optimizations depending on circumstances.

States to distinguish:

1. **Written (`write`):** the message entered the outbound pipeline. An encoder may convert a `String` into a `ByteBuf`. At the transport layer, data may reside in unflushed entries.
2. **Flushed (`flush`):** Netty has been asked to promote pending flushed entries into the writable queue and perform I/O as appropriate.
3. **Write succeeded per `ChannelFuture`:** Netty reports the local write operation completed; **does not mean the client has read, decoded, or processed the message**.
4. **Processed by peer:** known only if the application protocol provides an appropriate acknowledgment mechanism, such as an ACK carrying a request ID.

In reality, part of the data may already sit in the kernel's send buffer yet still await TCP transmission, retransmission, or reading by the receiver. Therefore, `flush` is not a promise of "on the wire" or "reached the peer application."

### ChannelOutboundBuffer: A Concept Worth Knowing

Netty manages pending outbound write entries for a channel in its outbound infrastructure, often referred to via `ChannelOutboundBuffer`. Conceptually, one distinguishes **unflushed entries** from **flushed entries**:

```text
write(A), write(B)
    |
    v
[A, B] awaiting flush
    |
    | flush()
    v
[A, B] eligible for transport to attempt write
    |
    | socket accepts partial bytes
    v
[partial A remains, B unfinished] stays pending
    |
    | event loop continues writing when writable
    v
[A, B complete local write] -> futures complete
```

This is an internal model for understanding behavior, **not an API for applications to manipulate entries directly**. Handlers only need `ChannelFuture`, channel writability, and ownership rules.

## 4. Flush Does Not Create Message Boundaries on TCP

Suppose a server executes:

```java
ctx.writeAndFlush("HELLO");
ctx.writeAndFlush("WORLD");
```

The TCP client **is not guaranteed** to see exactly two `read()` calls yielding `"HELLO"` and `"WORLD"`. It may read `"HELLOWORLD"` in one call or split across multiple chunks in different calls.

TCP preserves the byte order of the connection stream, yet **does not preserve boundaries of `write`, `flush`, or `writeAndFlush`**. The OS may coalesce/split TCP segments, and the client reads whatever bytes are available in its buffer at the time of its call.

To obtain message boundaries, the application must use framing:

- `LineBasedFrameDecoder` with line delimiters and frame limits.
- `LengthFieldBasedFrameDecoder` with a length field agreed upon by both ends.
- Codecs suited for HTTP, WebSocket, or other binary protocols.

Example:

```java
ch.pipeline().addLast(
    new LineBasedFrameDecoder(8192),
    new StringDecoder(StandardCharsets.UTF_8),
    new StringEncoder(StandardCharsets.UTF_8),
    new LineCommandHandler()
);
```

If the handler wants to send two lines, it must include explicit delimiters:

```java
ctx.write("FIRST\n");
ctx.write("SECOND\n");
ctx.flush();
```

The client may read one buffer containing both lines, yet `LineBasedFrameDecoder` splits them into two logical messages. **Flush counts do not substitute for framing design.**

## 5. Outbound Path: Where Does Channel Differ from ChannelHandlerContext?

In Netty, inbound usually flows from **head to tail**, while outbound travels in the reverse direction through outbound handlers. The starting position determines which handlers process the write operation.

Consider the pipeline:

```text
HEAD
  -> MetricsOutboundHandler
  -> StringEncoder
  -> BusinessHandler
  -> AuditOutboundHandler
TAIL
```

If `BusinessHandler` executes:

```java
ctx.writeAndFlush("OK\n");
```

Netty starts the outbound event from **BusinessHandler's context** and traverses toward HEAD. It passes through `StringEncoder` and `MetricsOutboundHandler`, yet **does not pass through `AuditOutboundHandler` placed after BusinessHandler** in the pipeline.

Meanwhile:

```java
ctx.channel().writeAndFlush("OK\n");
```

starts at the **tail of the pipeline**, so outbound passes through `AuditOutboundHandler`, then `StringEncoder`, and then `MetricsOutboundHandler`.

```mermaid
flowchart RL
    T["TAIL / channel.writeAndFlush"]
    AU["AuditOutboundHandler"]
    BU["BusinessHandler context"]
    EN["StringEncoder"]
    ME["MetricsOutboundHandler"]
    H["HEAD / transport"]
    T --> AU --> BU --> EN --> ME --> H
```

With `ctx.writeAndFlush` called **inside BusinessHandler**, the path starts at `BU` and goes to `EN`; handlers toward the tail are bypassed.

**Practical impact:**

- Placing an encoder on the wrong side relative to the handler calling `ctx.write(...)` can leave a `String` message unconverted into a `ByteBuf`, causing an outbound error.
- When audit, compression, metrics, TLS, or transform handlers exist, verify carefully whether they sit on the actual path of `write` and `flush`.
- Do not use `ctx.channel().write(...)` just "to be safe" while ignoring pipeline design. Both ways are valid, yet have **different starting points**.
- `write` and `flush` are themselves outbound events; an outbound handler can alter logic or timing of how they are forwarded.

### Example Outbound Handler Counting Messages

```java
public final class WriteCountHandler
        extends ChannelOutboundHandlerAdapter {

    private final AtomicLong writes = new AtomicLong();

    @Override
    public void write(
            ChannelHandlerContext ctx,
            Object msg,
            ChannelPromise promise) throws Exception {
        writes.incrementAndGet();
        ctx.write(msg, promise); // Continue write to preceding outbound handler.
    }

    public long totalWrites() {
        return writes.get();
    }
}
```

Corresponding imports are `io.netty.channel.ChannelOutboundHandlerAdapter`, `ChannelHandlerContext`, `ChannelPromise`, and `java.util.concurrent.atomic.AtomicLong`. When adding this handler across multiple pipelines, decide explicitly between one instance per channel or shared state; never annotate `@Sharable` without understanding its semantics and thread safety.

If a custom handler **takes ownership of the message** without calling `ctx.write(msg, promise)`, it must complete/fail the promise itself and release/dispose of the message per contract; forgetting to forward can leave futures incomplete and cause memory leaks.

## 6. Example TCP Server Batching by Read Cycle

The server below uses Netty 4.x with Java NIO. Each line sent by the client yields an `ACK: ...` reply. Rather than flushing immediately for each message, the handler calls `ctx.write(...)` inside `channelRead0` and flushes once in `channelReadComplete()`.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class BatchingLineServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(8192),
                            new StringDecoder(StandardCharsets.UTF_8),
                            new StringEncoder(StandardCharsets.UTF_8),
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, String line) {
                                    // Do not flush individually per line yet.
                                    ChannelFuture write =
                                        ctx.write("ACK: " + line + "\n");
                                    write.addListener(
                                        ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                public void channelReadComplete(
                                        ChannelHandlerContext ctx) {
                                    // Push all pending writes from current read cycle.
                                    ctx.flush();
                                    ctx.fireChannelReadComplete();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            Channel listener = bootstrap.bind(9000).sync().channel();
            System.out.println("Listening on 9000");
            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
```

### Why Does This Code Make Sense?

1. `LineBasedFrameDecoder` splits TCP lines, preserving message boundaries at the protocol layer.
2. `StringDecoder` converts inbound frames to `String`; `StringEncoder` converts `String` replies to outbound bytes.
3. Each `channelRead0` calls `write`, creating a future to monitor errors, **without forcing an immediate flush**.
4. `channelReadComplete` is Netty's notification that a read-processing batch finished, making it convenient to **coalesce the read cycle's writes** into one flush request.
5. The handler forwards `channelReadComplete` via `ctx.fireChannelReadComplete()` so downstream inbound handlers still receive the event.

**Important:** `channelReadComplete` **is not a TCP message boundary**. Message boundaries were already determined by the decoder earlier. One read cycle may contain one, many, or zero complete frames.

### Risks When Using This Batching Pattern

The batching pattern assumes inbound processing finishes with `channelReadComplete` as usual. If other code proactively creates responses **outside** the read cycle (such as async query results, scheduled tasks, or notifications), never simply call `ctx.write(...)` and wait for a `channelReadComplete` that may never arrive. For those responses, call `writeAndFlush(...)` or design a batch with explicit flush conditions and timeouts.

When an exception/close occurs before flush, pending writes may fail or be discarded per channel lifecycle. **Never design a protocol around the belief that closing a channel automatically flushes all data.**

## 7. ChannelFuture: When Is a write Complete?

Asynchronous write APIs return `ChannelFuture`. When doing:

```java
ChannelFuture future = ctx.writeAndFlush(response);

future.addListener(f -> {
    if (f.isSuccess()) {
        // Local write operation completed per Netty.
    } else {
        Throwable cause = f.cause();
        // Log appropriately and handle error.
        ctx.close();
    }
});
```

The callback is invoked when the future completes. Calling `writeAndFlush()` **does not mean the future has already succeeded when the method returns**.

Outcomes:

| Observation | Can infer | Cannot infer |
| --- | --- | --- |
| `write(...)` returns future | An outbound operation has started | That the message has been flushed |
| `flush()` called | Requested pushing pending writes | That all bytes reached the peer |
| `future.isSuccess() == true` | Netty finished the local write operation | That the peer read, decoded, or committed business work |
| `future.cause() != null` | The write operation failed | That the peer definitely received **none** of the message's bytes |
| Peer sends valid business ACK | Can confirm event per protocol contract | That all other side effects finished unless ACK contract defines them |

### Why Not Use sync Inside Handlers?

`ChannelFuture.sync()` and `await()` are **blocking waits**. Inside callbacks running on an event loop, using them can stall or deadlock because the event loop itself must process the pending I/O.

**Wrong:**

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String message)
        throws InterruptedException {
    ctx.writeAndFlush("ACK\n").sync(); // Do not block the event loop.
}
```

**Right:**

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String message) {
    ctx.writeAndFlush("ACK\n")
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
}
```

On the `main` thread coordinating startup/shutdown, calls like `bootstrap.bind(9000).sync()` are acceptable because they do not run inside the I/O event loop.

### Note on Multiple Futures in a Batch

```java
ChannelFuture first = ctx.write("A\n");
ChannelFuture second = ctx.write("B\n");
ctx.flush();

first.addListener(...);
second.addListener(...);
```

Each future represents **its corresponding write**, not an aggregate future for the whole batch. If you need to know when all writes have completed, track every future or use an appropriate promise-combining mechanism instead of observing only one future and assuming the rest of the batch succeeded.

## 8. Flush and Partial Writes at the Socket Layer

After `flush()`, there is no guarantee the kernel can accept all bytes immediately. A non-blocking TCP socket may accept only a partial write, or temporarily accept no more.

```text
Netty flushes a buffer containing 20 KB
             |
             v
Transport attempts write: 8 KB accepted
             |
             v
12 KB remains pending in Netty
             |
             v
EventLoop monitors socket writability
             |
             v
Next write completes the remainder
             |
             v
Write's ChannelFuture completes successfully
```

Netty handles most partial-write logic in the transport; handlers do not have to write manual `SocketChannel.write(ByteBuffer)` loops. However, the application must still bound pending data if the receiver cannot keep up.

**Do not confuse operations:**

- `write` is not an immediate `SocketChannel.write` at the handler; encoders, thread handoffs, and queues may sit in between.
- `flush` does not equal a single `send` system call.
- `writeAndFlush` does not equal a single TCP segment; TCP can still coalesce, split, or retransmit data.
- The kernel's TCP send buffer differs from Netty's pending outbound buffer.

### The UDP Case

With UDP, an application normally writes a `DatagramPacket` through `DatagramChannel`:

```java
DatagramPacket packet = new DatagramPacket(
    Unpooled.copiedBuffer("PING", StandardCharsets.US_ASCII),
    new InetSocketAddress("192.0.2.10", 9001)
);
channel.writeAndFlush(packet);
```

Calling `writeAndFlush` asks the transport to send the datagram, yet **creates no ACK and no guarantee the UDP datagram reached the peer**. UDP preserves datagram boundaries at the transport protocol layer, unlike TCP's byte stream; even so, the application must still check write errors and manage buffer ownership properly.

## 9. When Should You Coalesce Multiple Writes and Flush Once?

Flushing every tiny message can increase overhead in the outbound pipeline and I/O operations, especially at high message rates. Batching writes lets Netty/transport leverage batching, though **at the cost of higher latency if data is held too long**.

| Scenario | Typically sensible policy | Reason |
| --- | --- | --- |
| Small low-latency RPC replies | `writeAndFlush(response)` | Requests flush immediately once response is ready |
| Multiple replies generated in one read cycle | `write(...)` per response, `flush()` in `channelReadComplete` | Reduces flush requests without relying on long timers |
| Pushing multiple messages in a known batch | Multiple `write(...)`, one `flush()` after batch | Performs explicit flush at batch boundary |
| High-volume streaming | Rely on chunking, quotas, writability, and proper flush policy | Avoids piling up unbounded unflushed bytes |
| Notifications with no inbound trigger | `writeAndFlush(...)` or timer-flushed batch | Avoids holding writes forever with no readComplete |
| Shutdown with pending data | Drain/flush workflow with timeout and future observation | Immediate channel close does not guarantee peer receives data |

Example sending a batch:

```java
for (String line : lines) {
    ctx.write(line + "\n");
}
ctx.flush();
```

If the list is huge, this loop can spike pending bytes and monopolize the event loop for a long time. Split into bounded chunks, check backpressure, and give other channels a turn to run. **Batching is no excuse to skip memory control.**

### Timer-Based Flushing

A system can flush every few milliseconds or once a byte threshold is reached. Such a policy must have a **guaranteed flush condition**, handle channel closure, and cancel timers cleanly per lifecycle. If the timer runs on the event loop, callbacks must be brief and non-blocking.

Netty also offers `FlushConsolidationHandler`, which can help coalesce flush requests in the pipeline depending on configuration and workload. It **does not replace** pending message limits or application latency contracts; benchmark before adopting.

## 10. Backpressure: Already Written Yet Channel Cannot Keep Up Writing

Suppose a server pushes data faster than the client reads. Even while calling `writeAndFlush()` continuously, data can accumulate in the pending outbound queue.

```mermaid
flowchart LR
    P["Producer / business"]
    Q["App queue<br/>bounded by quota?"]
    N["Netty pending writes<br/>isWritable / watermarks"]
    K["Kernel TCP send buffer"]
    C["Slow-reading client"]
    P --> Q --> N --> K --> C
```

Netty provides:

- `channel.isWritable()`: signal indicating whether the channel can currently keep accepting writes under writability rules.
- `channelWritabilityChanged(...)`: event fired when writability state changes.
- `ChannelOption.WRITE_BUFFER_WATER_MARK`: high/low thresholds reflecting pending-byte pressure on the Netty side.
- `channel.bytesBeforeUnwritable()` / `bytesBeforeWritable()` on supported APIs: estimated bytes until state change, not a promise that the kernel will accept that amount.

Example configuration:

```java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
```

A handler can observe changes to pause/resume producers:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        // Let upstream producer resume within defined quota.
        resumeProducing();
    } else {
        // Pause or throttle producer; do not accumulate unboundedly.
        pauseProducing();
    }
    ctx.fireChannelWritabilityChanged();
}
```

`resumeProducing()` and `pauseProducing()` in the snippet are illustrative application-defined functions. They are not built-in Netty APIs.

**Do not treat `flush()` as a way to clear backpressure.** It only requests pushing data; if the receiver is not consuming or the network is congested, bytes remain pending. Conversely, calling `write` repeatedly without `flush` keeps unflushed entries, which also consume resources.

Netty's writability **differs** from the kernel's `SO_SNDBUF` send buffer size; quotas in the application, Netty, and socket must be managed at each layer. A writable channel also does not mean you can write indefinitely without hitting backpressure immediately afterward.

## 11. ByteBuf, Reference Counting, and Ownership on Write

A `ByteBuf` can use heap or direct memory and normally follows **reference counting**. When passing a `ByteBuf` onto the outbound path, the application must know clearly who owns it.

### 11.1. Sending a Newly Allocated Buffer

```java
ByteBuf payload = ctx.alloc().buffer();
payload.writeBytes(new byte[] {0x01, 0x02, 0x03});

// Transfer ownership of payload to the outbound path.
// Do not manually release payload right after writeAndFlush.
ChannelFuture f = ctx.writeAndFlush(payload);
f.addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
```

Immediately calling `payload.release()` after handing the buffer to Netty can cause the transport to access a freed buffer, throwing `IllegalReferenceCountException` or corrupting data. On normal write paths, Netty is responsible for releasing the message once written successfully or discarded on error.

Do not hold the buffer in a separate queue after handing over ownership unless you explicitly called `retain()` or made an appropriate copy.

### 11.2. Echoing an Inbound ByteBuf in SimpleChannelInboundHandler

`SimpleChannelInboundHandler<ByteBuf>` can auto-release inbound messages after `channelRead0` under default settings. To reuse the data asynchronously as an outbound message, retain an extra reference.

```java
public final class ByteEchoHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf incoming) {
        // retainedDuplicate holds an appropriate reference for outbound.
        ByteBuf response = incoming.retainedDuplicate();

        ctx.writeAndFlush(response)
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
```

In this example:

- Inbound `incoming` is auto-released by the handler after the callback.
- Outbound `response` has been retained to remain valid past the callback; Netty takes ownership on write.
- A slice/duplicate can **share the backing bytes** with the original buffer. Do not mutate content awaiting transmission if you want stable data; use `copy()` when an independent copy is required.
- Never retain indefinitely or double-release. Understand how each handler/decoder transfers ownership.

### 11.3. Writing the Same Message Twice?

Sending the same `ByteBuf` twice to outbound without retaining an extra reference or creating a copy lets both write paths consume one reference-counted object, causing double-release or corrupted data.

**Safe approach:** create a separate buffer per write or use `retainedDuplicate()`/`copy()` per the ownership contract. Also consider whether data gets mutated between the two writes. With encoders that can mutate the reader index, sharing the same instance requires extra caution.

## 12. Codecs, TLS, and Flush: More Than Just One Buffer

In a pipeline with TLS, writing a message can pass through multiple steps:

```text
Business handler
   |
   | write(response)
   v
Application encoder (String / JSON / protobuf → bytes)
   |
   v
SslHandler (TLS encryption)
   |
   v
Netty transport / ChannelOutboundBuffer
   |
   v
Kernel TCP socket
```

In practice, `SslHandler` manages encryption and its own TLS handshake/flush state. Calling `writeAndFlush` on an outbound business message asks it to traverse the appropriate outbound path; yet **you cannot infer that one message equals exactly one TLS record or one TCP segment**.

The TLS handshake also has its own control messages. Do not conclude "write future success" means the peer verified certificates or understood application content. Observe the handshake future, verify certificates/hostnames when acting as client, and place framing/codecs after the TLS decryption layer.

### Handler Order Affects Outbound

Suppose a pipeline adds:

```java
ch.pipeline().addLast(
    sslContext.newHandler(ch.alloc()),
    new LineBasedFrameDecoder(8192),
    new StringDecoder(StandardCharsets.UTF_8),
    new StringEncoder(StandardCharsets.UTF_8),
    new BusinessHandler()
);
```

When `BusinessHandler` calls `ctx.writeAndFlush(String)`, outbound flows backward through `StringEncoder` and `SslHandler` ahead of it, so data is encoded and encrypted. Placing the encoder **after BusinessHandler** while still using `ctx.write...` causes outbound writes to bypass the encoder.

## 13. Channel Closing, Failed Writes, and Pending Data

Calling `channel.close()` can cause unfinished pending outbound operations to fail or be discarded. Therefore, never rely on patterns like:

```java
ctx.write("GOODBYE\n");
ctx.close();  // Does not guarantee "GOODBYE" was written successfully.
```

If you need to attempt sending a final message before closing, you can use:

```java
ctx.writeAndFlush("GOODBYE\n")
   .addListener(ChannelFutureListener.CLOSE);
```

The listener closes the channel once the write completes **successfully or with failure**, per the close listener's contract. This improves local write-before-close ordering, yet **still does not guarantee** the peer received or processed `GOODBYE`. For business confirmation, await an appropriate ACK and set a timeout for the shutdown workflow.

### Decisions Needed During Teardown

- Should new messages from producers still be accepted?
- Is there a time limit for draining pending writes before closing?
- If the peer is slow and the write future never finishes, how are requests canceled/removed and resources freed?
- With TLS, is a corresponding TLS session-close procedure needed before closing the socket?
- Which scheduled tasks, retries, heartbeats, and business promises must be canceled/completed?
- Do custom ByteBufs/handlers still retain buffer ownership outside the outbound queue?

When draining cannot finish within the deadline, forced closing can be reasonable, provided the application handles remaining pending requests under an explicit policy.

## 14. Testing write and flush with EmbeddedChannel

`EmbeddedChannel` lets you run the outbound pipeline in memory to observe `write` and `flush` behavior without opening TCP sockets.

**Note when writing tests:** the helper method `EmbeddedChannel.writeOutbound(...)` may perform both write and flush per its helper behavior. When testing **the difference between write and flush**, call `channel.write(...)` / `channel.flush()` directly.

JUnit 5 example:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class WriteFlushTest {
    @Test
    void writeWaitsForFlushButWriteAndFlushExposesOutbound() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new StringEncoder(StandardCharsets.UTF_8));

        try {
            channel.write("A");
            channel.write("B");

            // Not flushed yet, so no completed outbound message.
            assertNull(channel.readOutbound());

            channel.flush();
            channel.runPendingTasks();

            ByteBuf a = channel.readOutbound();
            ByteBuf b = channel.readOutbound();
            try {
                assertNotNull(a);
                assertNotNull(b);
                assertEquals("A", a.toString(StandardCharsets.UTF_8));
                assertEquals("B", b.toString(StandardCharsets.UTF_8));
                assertNull(channel.readOutbound());
            } finally {
                if (a != null) a.release();
                if (b != null) b.release();
            }

            // With writeAndFlush, no separate flush call is needed.
            channel.writeAndFlush("C");
            channel.runPendingTasks();

            ByteBuf c = channel.readOutbound();
            try {
                assertNotNull(c);
                assertEquals("C", c.toString(StandardCharsets.UTF_8));
            } finally {
                if (c != null) c.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

This test verifies outbound pipeline consistency and API semantics inside `EmbeddedChannel`. It **does not prove** the number of TCP packets emitted, kernel syscalls, production batching efficiency, or peer delivery latency. Those require real TCP integration tests and benchmarks.

### Additional Scenarios to Test

| Scenario | Expectation |
| --- | --- |
| Call `write` twice then `flush` | Both messages pass through outbound in order |
| `write` without `flush` | Data is not observed as completed transport output by default |
| `writeAndFlush` one message | Outbound is immediately requested to flush |
| Outbound encoder on wrong side of `ctx.write` | Unencoded error detected or handler skipped |
| Write future fails | Listener receives cause; app handles close/retry appropriately |
| `ByteBuf` sent from `SimpleChannelInboundHandler` | Balanced retain/release; no `IllegalReferenceCountException` |
| Two pending writes then channel closes | Do not treat every future as succeeded if not flushed/completed |
| Slow-reading client | Pending bytes bounded by quota; channel writability handled |
| Repeated `writeAndFlush` with large payloads | Event loop not blocked; measure latency/CPU/queues |
| Pipeline with TLS and codecs | Outbound traverses encoder and encryption in the right order |

## 15. Choosing a Flush Policy Based on System Goals

There is no single best choice across all situations.

### 15.1. Low-Latency RPC Service

An RPC server typically produces a response and calls `writeAndFlush(response)` to minimize response latency. Even so, the response needs proper encoding/framing, and `ChannelFuture` only reports local write completion. End-to-end deadlines are confirmed by a response/ACK on the caller side, not by flush.

### 15.2. Steady-Traffic Device Gateway

A gateway can receive multiple messages in one read pass, compute quick ACKs, use `write` for each ACK, and `flush` in `channelReadComplete`. This saves flush overhead within a cycle while still pushing ACKs promptly once the read cycle ends. Avoid synchronous database calls on the event loop and bound queues when devices read slowly.

### 15.3. High-Volume Streaming

Streaming large volumes requires chunking and progress control. Never loop creating millions of `ByteBuf`s with `write` and flush only at the end; that can spike pending memory excessively. Tie the producer to channel writability, limit uncompleted bytes, cancel tasks on channel close, and monitor write failures.

### 15.4. TLS or Connections Over Slow Networks

With TLS, flushing too frequently can increase record/outbound path overhead, whereas overly large batches can increase latency. Measure on actual workloads and configurations instead of guessing that one `flush` equals one TLS record or one TCP packet.

## 16. Common Mistakes to Avoid

**Mistake 1 — Calling `write` and forgetting `flush`.** Messages can stay queued indefinitely. Solution: define an explicit flush event, or use `writeAndFlush` when immediate sending is needed.

**Mistake 2 — Thinking `flush()` finishes sending and the peer received it.** Flush only requests pushing data through transport; await the write future for local completion and use business ACKs for peer confirmation.

**Mistake 3 — Calling `flush` per byte to avoid partial writes.** Partial writes are inherent to non-blocking I/O and handled by Netty in transport. Constant flushing does not eliminate them.

**Mistake 4 — Treating one `writeAndFlush` as one TCP message at the receiver.** TCP does not preserve boundaries. Framing/codecs are required.

**Mistake 5 — Calling `ctx.writeAndFlush` with the encoder on the wrong side.** Outbound starts at the context and walks toward HEAD; check handler ordering.

**Mistake 6 — Ignoring ChannelFuture.** When sockets close or writes fail, failing to inspect `cause()` silently loses data or leaves requests uncleaned.

**Mistake 7 — Calling `future.sync()` inside the event loop.** Can cause blocking/deadlocks; use listeners.

**Mistake 8 — Releasing a ByteBuf after handing it to outbound.** Can cause transport to use freed buffers. Respect ownership and retain when sharing.

**Mistake 9 — Calling `writeAndFlush` without limits on slow clients.** Pending outbound memory can still grow; apply backpressure, quotas, and reject/close policies.

**Mistake 10 — Closing a channel right after an unflushed `write`.** There is no guarantee pending data was sent; use observed drain/close strategies.

**Mistake 11 — Batching without a guaranteed flush point.** For responses produced by schedulers or async callbacks, no `channelReadComplete` may ever occur to trigger flush; use explicit flushes or valid timers.

**Mistake 12 — Drawing conclusions about TCP packets from EmbeddedChannel tests.** EmbeddedChannel tests API/pipeline logic; real networks require integration tests and dedicated measurements.

## 17. Self-Check Questions

1. How do `ctx.write(msg)` and `ctx.writeAndFlush(msg)` differ in operation?
2. Does `ctx.flush()` return a `ChannelFuture` for the entire batch? How then do you observe errors on individual writes?
3. Why can `ctx.channel().writeAndFlush(msg)` traverse different outbound handlers than `ctx.writeAndFlush(msg)`?
4. A pipeline has `StringEncoder` **after** the business handler. Why might calling `ctx.writeAndFlush(String)` from the handler fail?
5. Why do two `writeAndFlush` calls on TCP not guarantee the peer gets two `read` calls?
6. Can a successful `ChannelFuture` guarantee the peer processed the message? If not, what else is needed?
7. In a batch of three `write`s and one `flush`, which future represents the aggregate result of the whole batch?
8. Why can flushing in `channelReadComplete` reduce overhead? When is relying solely on `channelReadComplete` wrong?
9. What must a `SimpleChannelInboundHandler<ByteBuf>` keep in mind regarding reference counting when echoing an inbound buffer?
10. Why does `flush` not solve a slow-reading client causing Netty's outbound queue to grow?
11. When needing to send a final message and close the channel, what pattern should be used to observe local write completion order?
12. Does `writeAndFlush` for UDP mean the datagram reached the peer? If not, what confirmation mechanism does the protocol need?

**Practice Exercise:** Create an `EmbeddedChannel` with `StringEncoder` and prove `write("A")`/`write("B")` appear in outbound only after `flush()`, whereas `writeAndFlush("C")` needs no separate flush call. Next, build a line-based TCP server using `channelReadComplete` to batch ACKs; test with multiple consecutive lines. Add write errors caused by channel closure and verify listeners, try misplacing the encoder to understand outbound traversal, and finally measure pending bytes with a slow-reading client and apply write buffer watermarks.

## 18. Takeaways

**`write` adds a message to the write path, `flush` requests pushing pending writes, and `writeAndFlush` combines both**. These operations are asynchronous and traverse `ChannelPipeline` in the outbound direction; calling from `Channel` vs. `ChannelHandlerContext` determines which handlers are visited. Data may take multiple non-blocking writes before the future completes; flushing creates no TCP message boundaries and does not confirm peer processing. The application must manage framing, `ByteBuf` ownership, backpressure, future failures, and channel lifecycle. Use `writeAndFlush` when prioritizing latency, use multiple `write`s followed by one `flush` at clear batch boundaries, and always measure/test actual behavior on appropriate workloads.
