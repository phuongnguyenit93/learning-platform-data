# channelRead and channelReadComplete

When Netty receives data from a socket, two callbacks often appear side by side in a `ChannelInboundHandler`: **`channelRead(ctx, msg)`** and **`channelReadComplete(ctx)`**. They handle two different things. `channelRead` notifies that **a message has been passed to the handler**, whereas `channelReadComplete` notifies that **the current I/O read cycle has ended**. Most importantly: **the end of a read cycle does not mean a complete request or TCP frame has been received**.

This lesson belongs to the **Channel and Lifecycle** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. Clearly distinguishing these two callbacks helps build asynchronous network clients/servers, understand how `EventLoop` delivers data through `ChannelPipeline` and TCP/UDP codecs, design flushing/backpressure, manage `ByteBuf` lifecycle and reference counting, handle TLS, and test properly with `EmbeddedChannel`. These callbacks must return quickly so they do not block other Channels sharing the same EventLoop.

## 1. Learning Objectives

After this lesson, you can:

1. Describe the contracts of `channelRead` and `channelReadComplete` and explain why **one read cycle**, **one `channelRead` invocation**, **one frame**, and **one business request** are distinct concepts.
2. Trace how Netty moves data from a socket through a frame decoder, message decoder, and business handler.
3. Know when to call `ctx.fireChannelRead(msg)` and `ctx.fireChannelReadComplete()` to forward events in the pipeline.
4. Use `ctx.write(...)` in `channelRead` and `ctx.flush()` in `channelReadComplete` when coalescing responses for one read cycle.
5. Understand the relationship between `AUTO_READ`, `ctx.read()`, `channelReadComplete`, and load throttling.
6. Test split/coalesced frames, callback counts, and outbound messages using `EmbeddedChannel`.
7. Recognize common pitfalls: waiting for a complete request directly inside the callback, releasing a `ByteBuf` erroneously, treating `channelReadComplete` as EOF, flushing at the wrong time, and blocking the EventLoop.

**Prerequisites:** Java threads/executors, TCP as a byte stream, Netty `Channel`, `EventLoop`, `ChannelPipeline`, and inbound/outbound handler concepts. Examples use APIs from the Netty 4.x line.

## 2. What Do the Two Callbacks Mean?

In Netty, `ChannelInboundHandler` defines methods for receiving inbound events. The two central methods have the signatures:

~~~java
void channelRead(ChannelHandlerContext ctx, Object msg) throws Exception;

void channelReadComplete(ChannelHandlerContext ctx) throws Exception;
~~~

| Characteristic | `channelRead(ctx, msg)` | `channelReadComplete(ctx)` |
| --- | --- | --- |
| What is notified | A **message** has been delivered to this handler's position | The **current read cycle** of the Channel has ended at this event-processing point |
| Has a data argument? | Yes: `msg` | No |
| How many times can it be called? | 0, 1, or more times depending on incoming data and upstream handlers | Typically one completion event after a read cycle; not tied 1:1 to a single request |
| What is the message in the handler? | May be a raw `ByteBuf`, frame, `String`, business object, `DatagramPacket`, etc. | Carries no message; merely marks a milestone in the inbound flow |
| Guarantees a complete TCP request? | **No**, unless upstream handlers already guaranteed framing | **No** |
| Guarantees the peer has closed? | **No** | **No**; closing events are reflected via other lifecycle states/events |
| Typically used for | Inspecting, processing, or forwarding messages | Coalescing flushes, updating per-batch metrics, scheduling the next `read()` in manual-read mode |
| Needs forwarding when using adapter? | `ctx.fireChannelRead(msg)` if downstream handlers still need the message | `ctx.fireChannelReadComplete()` if downstream handlers need the completion event |

`ChannelInboundHandlerAdapter` forwards these callbacks by default, whereas when you **override** them, you must decide explicitly how to forward. Passing a message to a downstream handler normally means transferring ownership of a reference-counted message; do not also release that same reference.

### 2.1. "Message" Does Not Mean "Request"

Consider the following pipeline:

~~~text
TCP Socket
    |
    v
RawByteObserver          -> channelRead(msg = raw ByteBuf)
    |
    v
LineBasedFrameDecoder    -> accumulates bytes up to newline
    |
    v
StringDecoder            -> channelRead(msg = framed ByteBuf)
    |
    v
BusinessHandler          -> channelRead(msg = complete String)
~~~

From the exact same socket I/O event, each layer can **see different message types and counts**:

- `RawByteObserver` receives whatever `ByteBuf` instances the transport emits, not necessarily containing a complete line.
- `LineBasedFrameDecoder` may retain bytes in an accumulation buffer and **emit no new message** until a newline arrives; or emit multiple frames when sufficient data is present.
- `StringDecoder` converts each frame into a `String`.
- The business handler only receives Strings bounded by the decoder. It must still validate business content, access permissions, and allowed sizes.

Therefore, when asking "how many times does `channelRead` run?", specify **which handler and which message type** are being examined.

## 3. How Does an I/O Read Cycle Differ from a TCP Request?

In Java NIO, `Selector` signals when a socket is readable. Netty's `EventLoop` coordinates reading data and dispatching inbound events down the pipeline. During one read pass, Netty may read one or multiple chunks of bytes and fire multiple `channelRead` calls, then fire `channelReadComplete` to mark the read cycle's end.

~~~mermaid
sequenceDiagram
    autonumber
    participant OS as Kernel / TCP socket
    participant Loop as Netty EventLoop
    participant Frame as Frame decoder
    participant App as Business handler
    OS-->>Loop: Socket readable
    Loop->>Frame: channelRead(ByteBuf #1: "HE")
    Note over Frame: No newline yet,<br/>accumulate bytes
    Loop->>Frame: channelRead(ByteBuf #2: "LLO\n")
    Frame->>App: channelRead(String "HELLO")
    Loop->>Frame: channelReadComplete()
    Frame->>App: channelReadComplete()
    Note over App: End of read cycle,<br/>not end of TCP stream
~~~

This is **one illustrative scenario**, not a promise that Netty will split bytes into exactly two chunks or one cycle. The kernel, transport, receive buffer size, `RecvByteBufAllocator`, read configuration, and how decoders emit messages can all change invocation counts.

### 3.1. Four Non-Identical Milestones

| Milestone | Example | What can be concluded? |
| --- | --- | --- |
| **I/O readiness** | Selector reports socket is readable | Can attempt to read; unknown whether a full frame is present yet |
| **Netty `channelRead` at raw handler** | Receives `ByteBuf` containing `"HEL"` | Bytes arrived; unknown whether the application message is complete |
| **`channelReadComplete`** | Read cycle marked complete | No further messages are currently being emitted in that cycle; connection can keep reading |
| **Frame decoder emits message** | Received full `"HELLO\n"` | One protocol frame is complete; business validation happens downstream |

There is no 1:1 relationship among these milestones. One read cycle can:

- Emit **0 business messages**: only a partial frame was received.
- Emit **1 business message**: one frame completed.
- Emit **multiple business messages**: the buffer contained multiple frames.
- Complete while the connection **remains open** and will continue reading in future cycles.

### 3.2. Illustration: One Request Spanning Multiple readCompletes

A newline-terminated protocol; the client sends `HELLO\n` in pieces:

| Cycle | Newly arrived bytes | Decoder accumulation | `channelRead` at business handler | `channelReadComplete` |
| --- | --- | --- | --- | --- |
| 1 | `"HE"` | `"HE"` | None | May occur after read cycle 1 |
| 2 | `"LL"` | `"HELL"` | None | May occur after read cycle 2 |
| 3 | `"O\n"` | Complete line | `"HELLO"` (1 time) | May occur after read cycle 3 |

If a backend mistakenly equates "each `channelReadComplete` = one request," it will process three times, twice with incomplete data. The right approach is **letting the frame decoder decide when a message is complete**, while using `channelReadComplete` for work tied to I/O read boundaries.

### 3.3. Reverse Illustration: Multiple Requests in One Cycle

If a single `ByteBuf` contains `"ONE\nTWO\n"`, `LineBasedFrameDecoder` can emit two `String`s to the business handler:

~~~text
Transport:          channelRead(ByteBuf("ONE\nTWO\n"))
Frame decoder:      channelRead(String("ONE"))
                    channelRead(String("TWO"))
Read cycle end:     channelReadComplete()
~~~

The count of raw callbacks, decoded messages, and `channelReadComplete` events do not have to match. Do not use `channelReadComplete` event counts to measure request volume; count **complete messages at the business layer**.

## 4. Relationship to Channel Lifecycle

`channelRead` and `channelReadComplete` belong to the inbound events group, yet must be distinguished from lifecycle events:

| Event | Meaning |
| --- | --- |
| `channelRegistered` | Channel has been registered with an `EventLoop` |
| `channelActive` | Channel became active per transport |
| `channelRead` | Received a message at the handler's position |
| `channelReadComplete` | End of a read cycle; connection is not necessarily closed |
| `userEventTriggered` | Received an event emitted by a handler/application, e.g., an idle event |
| `exceptionCaught` | An exception propagated through the pipeline |
| `channelInactive` | Channel is no longer active |
| `channelUnregistered` | Channel has been deregistered from the EventLoop |

**EOF** or connection closing must not be inferred from `channelReadComplete`. When a peer closes the TCP write half, half-close vs. full-close behavior depends on Channel configuration and transport; in standard close mode, the application observes `channelInactive` when the Channel stops being active. If half-closure is enabled, Netty provides dedicated status events such as `ChannelInputShutdownEvent`, depending on API/configuration. Never attach "requests finished / stream closed" logic to `channelReadComplete`.

**TLS handshake** is also a separate process: TCP `channelActive` and `channelReadComplete` do not prove `SslHandler.handshakeFuture()` succeeded, do not prove complete plaintext has been received, and certainly do not prove business requests have finished processing.

## 5. Properly Forwarding Both Events in Pipeline

When writing a `ChannelInboundHandlerAdapter`, callbacks you override can prevent downstream handlers from receiving events unless forwarded.

### 5.1. Handler Observing Bytes Without Retaining Them

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class ReadCycleTrace extends ChannelInboundHandlerAdapter {
    // Per-Channel instance: holds metrics for one read cycle.
    private int rawMessagesInCycle;
    private int rawBytesInCycle;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        rawMessagesInCycle++;

        if (msg instanceof ByteBuf) {
            rawBytesInCycle += ((ByteBuf) msg).readableBytes();
        }

        // Hand off message to the next handler.
        ctx.fireChannelRead(msg);
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        System.out.printf(
            "channel=%s thread=%s rawMessages=%d rawBytes=%d%n",
            ctx.channel().id().asShortText(),
            Thread.currentThread().getName(),
            rawMessagesInCycle,
            rawBytesInCycle
        );

        rawMessagesInCycle = 0;
        rawBytesInCycle = 0;

        // Notify downstream handlers that the read cycle ended.
        ctx.fireChannelReadComplete();
    }
}
~~~

This handler is placed **before the frame decoder**, so `rawMessagesInCycle` counts raw transport `ByteBuf`s. It does not measure request count. If placed after the decoder, the same field name would measure a different message type, so rename the metric accordingly.

`ctx.fireChannelRead(msg)` **transfers ownership** of the reference-counted message downstream; do not add `msg.release()` afterward. If a handler completely consumes a `ByteBuf` without forwarding, it must release the reference properly, usually with `ReferenceCountUtil.release(msg)` in a `finally` block. Handlers receiving `String` do not release Strings like ByteBufs.

**Performance note:** `System.out.printf()` is synchronous logging, suitable only for demos. Under high load it can block the EventLoop and slow down other Channels on the same worker. Increment metrics using lightweight mechanisms and control log frequency.

### 5.2. What Happens If You Forget fireChannelReadComplete?

Suppose a handler early in the pipeline overrides `channelReadComplete` without calling `ctx.fireChannelReadComplete()`. Downstream handlers **will not see the completion event** via that path. Possible consequences include:

- Business handlers using `channelReadComplete` to `flush()` queued writes fail to flush, leaving responses stuck.
- Handlers counting per-read-cycle metrics fail to reset counters.
- Handlers using manual read are never triggered to continue reading.
- Lifecycle/telemetry monitoring handlers lose visibility into read progress.

You should only intentionally stop event propagation if the protocol and downstream handlers were explicitly designed for it. For ordinary observation or processing handlers, always **forward**.

### 5.3. Why Not Forward and Then Release?

The following example is wrong:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    // Wrong: downstream may still be using the same reference-counted message.
    ReferenceCountUtil.release(msg);
}
~~~

Forwarding and releasing the same ownership can trigger `IllegalReferenceCountException` or corrupt data in decoders. If you need to use the message in an asynchronous task outside the callback, clarify ownership first; perform a **bounded copy** or call `retain()` before handing over an extra ownership stake, then release correspondingly when the task ends. Never use `channelReadComplete` as an excuse to release buffers you do not own.

## 6. Batching Writes in channelRead, Flushing in channelReadComplete

An application may need to generate multiple responses within the same read cycle. Calling `ctx.writeAndFlush(...)` for each message can produce multiple separate flushes. An alternative is:

1. Inside each decoded `channelRead`, call **`ctx.write(reply)`** to enqueue the response in the outbound pipeline without requesting an immediate flush.
2. Upon receiving `channelReadComplete`, call **`ctx.flush()`** to push pending writes from that context's position.
3. Forward `channelReadComplete` if downstream handlers still need the event.

~~~mermaid
sequenceDiagram
    participant Transport as Transport
    participant Decoder as Decoder
    participant Handler as Business handler
    participant Encoder as StringEncoder
    Transport->>Decoder: ByteBuf("A\nB\n")
    Decoder->>Handler: channelRead("A")
    Handler->>Encoder: ctx.write("ACK:A\n")
    Decoder->>Handler: channelRead("B")
    Handler->>Encoder: ctx.write("ACK:B\n")
    Transport->>Decoder: channelReadComplete()
    Decoder->>Handler: channelReadComplete()
    Handler->>Encoder: ctx.flush()
    Note over Encoder: Sends pending writes<br/>along outbound path
~~~

**Distinguishing `write`, `flush`, and `writeAndFlush`:**

| API | Meaning |
| --- | --- |
| `ctx.write(msg)` | Passes message through outbound handlers and queues the write request; does not flush immediately |
| `ctx.flush()` | Requests flushing pending writes on the corresponding outbound path |
| `ctx.writeAndFlush(msg)` | Equivalent to requesting write then flush from the same context |
| Write's `ChannelFuture` | Tracks the result of the write operation; an unflushed write may not complete yet, and success is not a business ACK |

A **single flush** does not guarantee a single syscall or a single TCP packet; Netty, the kernel, and TCP decide how bytes are split/coalesced when sent. The main goal is reducing unnecessary flush calls while ensuring the cycle's writes get pushed out.

**Important limitation:** If the application writes a response **outside the read cycle**—for example, a database callback finishing one second later—`channelReadComplete` may have happened long ago. In that case, call `writeAndFlush()` when the result is ready, or design another explicit flush mechanism; **do not wait for a future readComplete to send results**.

### 6.1. Business Handler Batching Replies per Cycle

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class BatchReplyHandler extends SimpleChannelInboundHandler<String> {
    private int messagesInCycle;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        messagesInCycle++;

        ctx.write("ACK:" + request + "\n")
            .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        if (messagesInCycle > 0) {
            // Replies were written during this read cycle.
            ctx.flush();
        }

        messagesInCycle = 0;
        ctx.fireChannelReadComplete();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Demo: use controlled logging in production.
        cause.printStackTrace();
        ctx.close();
    }
}
~~~

`SimpleChannelInboundHandler<String>` consumes decoded Strings. By default it supports auto-release for the message it processes; `String` is not a `ReferenceCounted` object so it has no reference count to release. If changed to `SimpleChannelInboundHandler<ByteBuf>` to echo the buffer itself, review `retain()` and ownership when writing outbound.

**Limitation of this batching approach:** If error/close/timeout handling triggers before reaching the flush event, pending writes might not have been sent yet. A policy is needed for early closes or halted events. Do not keep unbounded queues; control response sizes and backpressure.

## 7. Complete Example: TCP Line Server Observing Both Callbacks

The demonstration server below:

- Listens on `127.0.0.1:9000`.
- Creates a dedicated pipeline per connection via `ChannelInitializer`.
- Observes raw `channelRead` and `channelReadComplete` using `ReadCycleTrace`.
- Splits frames by newline, decodes UTF-8, and processes Strings.
- Calls `write` in the business handler, then `flush` when `channelReadComplete` arrives.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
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

public final class ReadCallbacksEchoServer {

    private static final class CycleTrace
            extends ChannelInboundHandlerAdapter {
        private int readEvents;
        private int byteCount;

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            readEvents++;
            if (msg instanceof ByteBuf) {
                byteCount += ((ByteBuf) msg).readableBytes();
            }
            ctx.fireChannelRead(msg); // Do not release transferred ownership.
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) {
            System.out.printf("channel=%s reads=%d bytes=%d thread=%s%n",
                ctx.channel().id().asShortText(),
                readEvents,
                byteCount,
                Thread.currentThread().getName());

            readEvents = 0;
            byteCount = 0;
            ctx.fireChannelReadComplete();
        }
    }

    private static final class ReplyHandler
            extends SimpleChannelInboundHandler<String> {
        private int messageCount;

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            messageCount++;
            ctx.write("ACK:" + line + "\n")
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) {
            if (messageCount > 0) {
                ctx.flush();
            }
            messageCount = 0;
            ctx.fireChannelReadComplete();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace(); // Demo only.
            ctx.close();
        }
    }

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
                        ch.pipeline()
                            .addLast("cycleTrace", new CycleTrace())
                            .addLast("frame", new LineBasedFrameDecoder(1024))
                            .addLast("decode", new StringDecoder(
                                StandardCharsets.UTF_8))
                            .addLast("encode", new StringEncoder(
                                StandardCharsets.UTF_8))
                            .addLast("reply", new ReplyHandler());
                    }
                });

            Channel server = bootstrap.bind("127.0.0.1", 9000)
                .sync().channel(); // Block main to wait for bind; do not block I/O.
            System.out.println("Listening at 127.0.0.1:9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### 7.1. Why This Handler Order?

| Position | Handler | What it sees or does |
| --- | --- | --- |
| 1 | `CycleTrace` | Reads `ByteBuf` emitted by transport, observes read cycle |
| 2 | `LineBasedFrameDecoder` | Accumulates bytes until complete line (max 1,024-byte frame) |
| 3 | `StringDecoder` | Converts frame `ByteBuf` to `String` |
| 4 | `StringEncoder` | Outbound handler encoding String replies to bytes; inbound passes past it untouched |
| 5 | `ReplyHandler` | Receives complete String, calls `ctx.write`, then `ctx.flush` at end of cycle |

`ReplyHandler` writes from its own context; outbound events travel backward toward head and therefore **pass through `StringEncoder` positioned ahead of the handler**. If `channel.writeAndFlush(...)` were called directly on the Channel instead, it would start from the tail of the pipeline. The outbound starting point is a key consideration when ordering handlers.

### 7.2. Observing with a TCP Client

In an environment with the Netty dependency, run the server. Use a line-capable TCP client, such as `nc 127.0.0.1 9000` if your OS has netcat.

Input:

~~~text
PING
ACK:PING
HELLO
ACK:HELLO
~~~

This is an **illustrative interactive session**, not measured output from a live run. Note that `CycleTrace` may record one or multiple read events for these lines depending on the kernel and typing speed; never expect two lines to always equal exactly two `channelReadComplete` events.

To observe fragmentation, use a custom client that sends `"HE"`, waits briefly, and then sends `"LLO\n"`. The business handler only replies `ACK:HELLO` once the frame is complete. The EventLoop may still emit `channelReadComplete` after the `"HE"` chunk, even though the decoder has not emitted a String yet.

**Do not rely on timing:** TCP can coalesce two chunks if they arrive close together. To reproduce splitting/coalescing deterministically, use `EmbeddedChannel` in the testing section.

## 8. channelReadComplete and Manual Read Mode

Netty normally enables **`AUTO_READ`**, meaning the Channel automatically continues reading per transport mechanics. If `AUTO_READ` is turned off, the application can request one read cycle with `ctx.read()` / `channel.read()`. At the end of that cycle, `channelReadComplete` is a useful place to decide whether to request another read or pause.

~~~mermaid
flowchart TD
    Start["AUTO_READ = false"] --> Read["Application calls ctx.read()"]
    Read --> IO["Netty performs one I/O read cycle"]
    IO --> Messages["0..N channelRead(...)"]
    Messages --> Complete["channelReadComplete()"]
    Complete --> Allowed{"Processing budget / read more?"}
    Allowed -->|"Yes"| Read
    Allowed -->|"Not yet"| Pause["Do not call read()<br/>wait for resume condition"]
    Pause --> Resume["Backend finishes or queue drains"]
    Resume --> Read
~~~

**Do not confuse `ctx.read()` with "read exactly one byte" or "read exactly one request."** It asks Netty to initiate a read pass per transport semantics; the number of emitted messages can vary. `channelReadComplete` also does not mean every peer "finished sending requests" at that moment.

### 8.1. ReadController Example (Illustrative Skeleton)

To self-throttle read cycles, configure `AUTO_READ` on child Channels:

~~~java
bootstrap.childOption(ChannelOption.AUTO_READ, false);

// Handler near the head of the child Channel's pipeline.
final class ReadController extends ChannelInboundHandlerAdapter {
    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        ctx.fireChannelActive();
        ctx.read(); // Start the first read pass.
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        ctx.fireChannelReadComplete();

        // canReadMore() is application-defined based on pending requests,
        // bounded queues, available resources, and overload policy.
        if (canReadMore(ctx)) {
            ctx.read(); // Request next read pass without blocking the thread.
        }
    }
}
~~~

This snippet is a **callback-placement template**, not a standalone runnable class: `canReadMore(ctx)` is a policy function you must implement, possibly based on in-flight request count. Only resume reading when policy permits; if paused, you must have a mechanism to **resume via a later `read()` call** (when backend finishes, queue drains, or Channel becomes writable again), otherwise the connection can stall forever.

**Backpressure distinction:** `Channel.isWritable()` generally reflects outbound write capacity and queue depth; it is not a sufficient condition for deciding inbound workload limits. When using `AUTO_READ=false`, consider both pending requests and business processing capacity. You cannot replace a throttling policy with a `while(!isWritable())` loop inside the EventLoop.

### 8.2. Manual Read and Decoders

When a TCP frame is incomplete, `LineBasedFrameDecoder` may retain bytes without emitting a business message, while `channelReadComplete` still fires. If you decide to **call `ctx.read()` next only after processing a business message**, the connection can deadlock because the decoder never receives the remaining bytes to finish the message. Manual read policies must account for **incomplete frames**, timeouts, slow clients, and accumulated bytes. That is one reason to start with default `AUTO_READ` and only enable manual read once resume logic and observability are in place.

## 9. ByteBuf Ownership and Error Handling in Both Callbacks

### 9.1. When Receiving a ByteBuf

With `ChannelInboundHandlerAdapter`, you are responsible for the message if you consume it. Two basic choices:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Choice 1: forward to another handler.
    ctx.fireChannelRead(msg); // Do not release ownership that was transferred.
}
~~~

Or:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Choice 2: consume the message here without forwarding.
    try {
        consumeMessage(msg);
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
~~~

In the second choice, `consumeMessage` is an application-defined function. Import `io.netty.util.ReferenceCountUtil` and also handle errors/Channel closes properly. With `SimpleChannelInboundHandler<ByteBuf>`, the handler auto-releases by default after `channelRead0()`; do not call `release()` again unless you explicitly changed the ownership mechanism.

### 9.2. channelReadComplete Carries No Buffer

There is no `msg` parameter in `channelReadComplete`. Thus **never use this callback to "release the last buffer Netty just read"** unless you explicitly own a reference. When a decoder accumulates a partial frame, the accumulated bytes belong to the decoder's lifecycle; seeing `channelReadComplete` does not entitle you to access or release them arbitrarily.

If a `ByteBuf` must be kept in a handler field or handed off to an executor for processing after the callback, design ownership and `release()` paths across completion, cancellation, timeout, exception, and Channel close. A stateful `ChannelHandler` per connection should be instantiated fresh in `ChannelInitializer`, avoiding unsafe sharing across multiple Channels.

### 9.3. When an Exception Occurs Before readComplete

If a handler throws an exception mid-cycle, or the Channel closes, the application must have proper write/flush, error, and cleanup handling; **do not rely unconditionally on the assumption that a successful callback is always followed by `channelReadComplete` as expected**. Sending an error response or closing the connection is a separate business policy; unflushed writes might never be transmitted.

A handler can use `exceptionCaught` to log the error, cancel remaining tasks, and close the Channel when appropriate. With `ChannelFuture`, use listeners to track asynchronous results; **never call `future.sync()` inside the EventLoop** to wait for a response.

## 10. Testing with EmbeddedChannel

`EmbeddedChannel` lets you push inbound events into the pipeline with `writeInbound(...)` and inspect outbound data with `readOutbound()` without real sockets. This gives clear verification of:

- One message split across multiple `writeInbound` calls generating multiple `channelReadComplete` events but **only one** business message when the frame completes.
- Two frames passed in **one `writeInbound` call with multiple inputs** generating two business messages and one simulated readComplete event.
- Whether a handler batching writes and flushing on readComplete actually emits the properly encoded replies.

Note: readComplete counts in `EmbeddedChannel` reflect **how the test injects events**, not actual kernel read counts or TCP packet counts.

### 10.1. Testing Callbacks and Flushing with JUnit 5

The complete example below uses a business handler counting messages and `channelReadComplete` passes. Each `EmbeddedChannel.writeInbound(...)` call simulates one event batch (all arguments are pushed through the pipeline before firing readComplete).

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ReadCallbacksTest {

    static final class CountingHandler
            extends SimpleChannelInboundHandler<String> {
        int messages;
        int completedReadCycles;
        int messagesInCycle;

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String msg) {
            messages++;
            messagesInCycle++;
            ctx.write("ACK:" + msg + "\n");
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) {
            completedReadCycles++;
            if (messagesInCycle > 0) {
                ctx.flush();
            }
            messagesInCycle = 0;
            ctx.fireChannelReadComplete();
        }
    }

    static EmbeddedChannel newChannel(CountingHandler handler) {
        return new EmbeddedChannel(
            new LineBasedFrameDecoder(128),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            handler
        );
    }

    static ByteBuf bytes(String value) {
        return Unpooled.copiedBuffer(value, StandardCharsets.UTF_8);
    }

    @Test
    void partialFrameCanHaveReadCompleteWithoutBusinessMessage() {
        CountingHandler h = new CountingHandler();
        EmbeddedChannel ch = newChannel(h);

        try {
            assertFalse(ch.writeInbound(bytes("HE")));
            assertEquals(0, h.messages);
            assertEquals(1, h.completedReadCycles);
            assertNull(ch.readOutbound());

            assertFalse(ch.writeInbound(bytes("LLO\n")));
            assertEquals(1, h.messages);
            assertEquals(2, h.completedReadCycles);

            ByteBuf reply = ch.readOutbound();
            assertNotNull(reply);
            try {
                assertEquals("ACK:HELLO\n",
                    reply.toString(StandardCharsets.UTF_8));
            } finally {
                reply.release();
            }
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void twoFramesCanBeProcessedInOneSimulatedReadCycle() {
        CountingHandler h = new CountingHandler();
        EmbeddedChannel ch = newChannel(h);

        try {
            assertFalse(ch.writeInbound(bytes("ONE\n"), bytes("TWO\n")));
            assertEquals(2, h.messages);
            assertEquals(1, h.completedReadCycles);

            ByteBuf first = ch.readOutbound();
            ByteBuf second = ch.readOutbound();
            assertNotNull(first);
            assertNotNull(second);

            try {
                assertEquals("ACK:ONE\n",
                    first.toString(StandardCharsets.UTF_8));
                assertEquals("ACK:TWO\n",
                    second.toString(StandardCharsets.UTF_8));
            } finally {
                first.release();
                second.release();
            }
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

**Explanation of assertions:**

- `writeInbound(...)` returns `false` here because no messages remain in the **EmbeddedChannel's inbound queue**: `CountingHandler` consumed every String. Returning `false` **does not mean no outbound replies were produced**.
- After `bytes("HE")`, the decoder holds the partial frame and the business handler has not received a String yet. Yet `completedReadCycles` increments from the completion event emitted by the test.
- After `bytes("LLO\n")`, the decoder emits a String and the handler writes a reply; `channelReadComplete` calls flush to emit outbound data.
- Passing two `ByteBuf`s in the **same** `writeInbound` call simulates emitting two raw messages before one readComplete; the business handler receives two Strings.
- `readOutbound()` returns `ByteBuf`s produced by the encoder. The test receives ownership and must `release()` them. `finishAndReleaseAll()` frees any remaining messages held in the simulated Channel.

In a real project, configure compatible Netty and JUnit 5 versions. This test snippet illustrates pipeline contracts; it is not a timing measurement of real I/O.

### 10.2. Extended Tests

| Scenario | What to verify |
| --- | --- |
| No newline across multiple `writeInbound` calls | Can receive readComplete without any business message |
| Two lines in one buffer `"A\nB\n"` | Produces two business messages; do not treat one read as one request |
| A line longer than `maxFrameLength` | Decoder reports an error or handles per policy, without unbounded accumulation |
| Upstream handler forgets `fireChannelReadComplete` | Downstream handlers miss readComplete; if they depend on it, flush/read break |
| `AUTO_READ=false` | No subsequent read occurs unless read is called; test resume for partial frames |
| Handler forwards ByteBuf | Does not release forwarded ownership again |
| Echoing ByteBuf in `SimpleChannelInboundHandler<ByteBuf>` | Retain when granting extra ownership to outbound; no double-release |
| Backend completes after readComplete | Reply is flushed in the result callback rather than waiting for a new read cycle |
| Client closes while async task runs | Does not write to closed Channel, no buffer leaks |
| Backpressure | Queues and producers throttle when `Channel.isWritable()==false` |

To demonstrate how Netty splits a **real read cycle on NIO transport**, you need an integration test with real sockets, inspecting logs before/after the decoder and verifying under various byte splits. `EmbeddedChannel` only tests events explicitly injected by the test.

## 11. channelReadComplete, UDP, and TLS: Easily Confused Contexts

### 11.1. UDP Datagrams

UDP **preserves datagram boundaries**. `NioDatagramChannel` can receive `DatagramPacket` instances, each holding a `ByteBuf` payload and sender/recipient addresses. Within one read cycle, Netty may pass one or multiple datagrams through the handler, then emit `channelReadComplete`.

Do not infer that `channelReadComplete` means "the peer's UDP session is finished": UDP has no connection session like TCP, and an application transaction may require multiple datagrams. Also, `DatagramPacket` is reference-counted; `SimpleChannelInboundHandler<DatagramPacket>` usually auto-releases the packet after the callback, while handlers forwarding it must hand off ownership properly.

### 11.2. TCP with TLS

In a pipeline containing `SslHandler`, raw bytes may be **TLS ciphertext**. `SslHandler` decrypts and passes plaintext to downstream handlers, after which frame decoders determine application messages. A `channelReadComplete` behind TLS still **does not prove** the TLS handshake or a business request has finished.

To verify TLS readiness, use `SslHandler.handshakeFuture()` or the corresponding handshake event. Never treat `channelReadComplete` as confirmation of security or authentication.

### 11.3. Channel Just Became Active or Just Became Inactive

A Channel can receive `channelActive` before any request arrives. A read cycle can carry very few bytes and produce no message at the business handler at all. When the Channel becomes inactive, any incomplete frame fragment is handled according to decoder logic and protocol policy; never use "readComplete occurred" as evidence of a valid frame.

## 12. Common Mistakes When Using Both Callbacks

| Symptom | Common cause | Fix |
| --- | --- | --- |
| TCP request partially lost | Each `channelRead` treated as a whole request | Place a framing decoder before the business handler |
| One request processed multiple times | `channelReadComplete` interpreted as request end | Count decoded messages, not read cycles |
| Client sees no reply despite `ctx.write` being called | Forgot flush or blocked `fireChannelReadComplete` in pipeline | Flush on the right outbound path; forward readComplete when needed |
| Callback writes after backend finishes but reply is never sent | Only flushing in a readComplete that already happened earlier | Use `writeAndFlush` when async result completes |
| `IllegalReferenceCountException` | Forward then release, or use buffer after auto-release | Define ownership; retain/release on the right branches |
| High CPU while waiting for complete frame | Spinning inside `channelRead` instead of waiting for next event | Let decoder accumulate bytes and return from callback to EventLoop |
| Other clients slow down despite tiny requests | Handler runs sync DB calls, `sleep`, or blocking logger | Bounded offload, async APIs, and monitor EventLoop lag |
| `AUTO_READ=false` stalls connection | Never called initial `read()` or never resumed after pause | Add read/resume policy at appropriate points |
| A handler "never receives readComplete" | Upstream handler overrode without forwarding | Check `ctx.fireChannelReadComplete()` |
| Logged read cycles do not match message counts | Counting at two different pipeline positions | Tie metrics to message type and handler position |
| Unusual timeouts reading requests | Waiting for complete request in EventLoop or slow client | Frame decoder, read timeout, frame/time limits |
| `channelReadComplete` arrives while TLS is still invalid | Confusing I/O boundaries with handshake status | Track `SslHandler.handshakeFuture()` |

## 13. Observability for Debugging and Optimization

On the same Channel, measure metrics **by pipeline position**, for example:

- `rawReadEvents` / `rawBytes`: in an observer handler **before the frame decoder**.
- `framesDecoded`: after the frame decoder.
- `businessMessages`: inside the business handler.
- `readCycles`: from `channelReadComplete` at the corresponding position.
- `outboundQueuedBytes`, `Channel.isWritable()`: write pressure.
- `eventLoopLag`, `handlerDuration`: wait time to run and time callbacks hold the thread.
- `invalidFrames`, `idleTimeouts`, `closedChannels`: errors and lifecycle.

`readCycles` is **not** request count or TCP packet count. `rawBytes` before `SslHandler` also does not equal plaintext bytes processed. In real applications, logs should include Channel ID and handler name when needed, while avoiding synchronous logging per byte on the EventLoop.

### 13.1. Backpressure Is Not Inside the Callback Name

`channelReadComplete` can be a **decision point** for continuing reads when using `AUTO_READ=false`, while `channelWritabilityChanged()` is an **important signal** about outbound queue status. The two mechanisms complement each other:

~~~text
              inbound                         business                outbound
TCP bytes -> frame decoder -> bounded request queue -> handler -> write/flush
                                  ^                                |
                                  |                                v
                           pause/resume read            Channel.isWritable()
                                  ^                                |
                                  +----------- policy -------------+
~~~

No single callback automatically keeps every queue bounded. The application must design work generation, per-Channel budgets, timeouts, pause mechanisms, and resume mechanisms.

## 14. Practice Exercises and Self-Assessment Questions

**Exercise A — Trace the Read Cycle.** A client sends `"AB"`, then `"CD\nEF\n"` over TCP. Draw the events at a handler before the frame decoder and a handler after `StringDecoder`. Name two valid possibilities for the number of read cycles. Why can you not predict them accurately from the client's `write` calls?

**Exercise B — Coalesce Replies.** Write a `SimpleChannelInboundHandler<String>` that calls `ctx.write` upon receiving a String and `ctx.flush` in `channelReadComplete`. Use `EmbeddedChannel` to send two lines in a single `writeInbound` call; verify two replies and only one simulated readComplete in that call.

**Exercise C — Dropped Event.** Insert a `ChannelInboundHandlerAdapter` overriding `channelReadComplete` but omitting `fireChannelReadComplete`. Put a handler counting readComplete right after it. Observe what happens and then fix it. Explain why replies can get stuck if the final handler only flushes on readComplete.

**Exercise D — Controlling Reads.** Disable `AUTO_READ`, call `ctx.read()` on active, and continue reading only while processing capacity remains. When the decoder has only received an incomplete frame prefix, what condition triggers the next read? When the queue is temporarily full, who calls read to resume and when?

**Exercise E — Asynchronous Callback.** A handler receives a request and dispatches an async database query. ReadComplete happens before the database responds. Show why you must call `writeAndFlush` when the result callback completes or use an independent flush mechanism, rather than waiting for the next readComplete.

**Exercise F — Track Ownership.** Place an observer handler for `ByteBuf` before the decoder, a String handler after the decoder, and a reply handler. Document who owns `ByteBuf` before/after `fireChannelRead(msg)`, and why `SimpleChannelInboundHandler<ByteBuf>` auto-release can cause errors when echoing without retaining.

Self-check answers:

1. Is `channelReadComplete` EOF or the end of a TCP request?
2. Can you receive multiple `channelRead` calls with only one `channelReadComplete`?
3. Can `channelReadComplete` fire at the business handler when no business message has been emitted?
4. What is the impact of forgetting `fireChannelReadComplete` if a downstream handler flushes in that callback?
5. How do `ctx.write` and `ctx.writeAndFlush` differ in write timing?
6. Why must `AUTO_READ=false` have a resume path when a frame is incomplete?
7. Are `ByteBuf.isReadable()` and "complete frame" equivalent?
8. What does a successful write `ChannelFuture` prove, and what does it not prove about what the client has done?
9. What can `EmbeddedChannel` simulate and what kinds of testing can it not replace?
10. Why can a slow `channelRead` callback slow down other Channels?

**Passing Criteria:** You can construct a pipeline with framing, prove by tests that partial frames and readComplete can occur together, write handlers that forward events properly, flush at the right moment, and design manual reads without stalling connections.

## 15. Official References

- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html) — overview of EventLoop, Channel, and pipeline.
- [`ChannelInboundHandler` API](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html) — contracts of `channelRead`, `channelReadComplete`, and lifecycle callbacks.
- [`ChannelInboundHandlerAdapter` API](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandlerAdapter.html) — mechanism for forwarding inbound events.
- [`ChannelHandlerContext` API](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html) — `fireChannelRead`, `fireChannelReadComplete`, `write`, `flush`, `read`.
- [`ChannelPipeline` API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html) — ordering and inbound/outbound propagation direction.
- [`ByteToMessageDecoder` API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html) — accumulating bytes and emitting complete frames.
- [`LineBasedFrameDecoder` API](https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html) — line-based framing with size limits.
- [`EmbeddedChannel` API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — unit testing pipelines and simulated events.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — `ByteBuf` ownership, retain/release.

*Scope note:* This lesson illustrates APIs from the Netty 4.x line. Actual ordering and counts of read events are affected by the transport, read allocator, pipeline, and Netty version; never build business logic on assumptions about `channelReadComplete` boundaries or TCP packet counts. In-depth Content QA and integration verification belong to the next step of the workflow.
