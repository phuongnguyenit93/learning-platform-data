# ChannelOutboundBuffer and Pending Writes in Netty

## 1. Problem: The Application Generates Data Faster Than the Network Can Send

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, we build asynchronous network systems with Netty using `EventLoop`, `Channel`, pipeline handlers, TCP/UDP codecs, `ByteBuf`, reference counting, and load-control mechanisms. A server can handle thousands of concurrent connections, yet the application's data generation rate does not always match the rate at which the socket can deliver data to the peer.

For example: a WebSocket server pushes real-time price updates to 10,000 clients. Most clients receive quickly, while a few are on unstable mobile networks. If the server keeps calling `writeAndFlush()` continuously for each slow client without throttling the source, data can accumulate in the outbound queue. Memory rises, latency spikes, and eventually even healthy connections can be affected.

Netty provides `ChannelOutboundBuffer` to manage write operations that have been passed to the `Channel`'s transport layer but have not yet completed. It is a key piece for understanding **pending outbound writes**, the `Channel.isWritable()` state, and backpressure policies.

After this lesson, you will be able to:

- Explain the path of a message from `write()` to `flush()`, the socket, and the peer.
- Distinguish **unflushed** entries, **flushed** entries, and data that has only been accepted by the kernel.
- Understand `ChannelOutboundBuffer` from an internal perspective without depending on internal APIs in business code.
- Configure `WriteBufferWaterMark`, listen to `channelWritabilityChanged()`, and throttle producers.
- Build a bounded application queue, manage the `ByteBuf` lifecycle properly, and test when a connection slows down.

## 2. Which Layers Does Outbound Data Pass Through?

Suppose the application calls:

```java
channel.writeAndFlush(message);
```

The message passes through the outbound handlers in `ChannelPipeline`, may be encoded into a `ByteBuf` or multiple buffers, and reaches the transport's write path. On an NIO TCP channel, the operating system only accepts as many bytes as the socket send buffer has room for. If not all bytes can be written at once, Netty must keep the remainder to retry when the transport becomes writable.

```mermaid
flowchart LR
    P["Producer<br/>chat / price feed / RPC"] --> Q["Application queue<br/>(if any)"]
    Q --> W["Channel.write(...)"]
    W --> H["Outbound handlers<br/>encode / TLS"]
    H --> B["ChannelOutboundBuffer<br/>pending writes"]
    B --> F["Channel.flush()"]
    F --> O["Transport doWrite<br/>socket send"]
    O --> K["Kernel TCP send buffer"]
    K --> N["Network"]
    N --> C["Client/peer"]
```

The diagram is a conceptual model; in Netty, `flush()` marks entries already in the outbound buffer as ready for the transport to send, rather than necessarily allocating another queue. With TLS, `SslHandler` may retain and transform data before producing TLS records; different layers may have their own buffers.

**Distinguish four easily confused milestones:**

1. **Application creates the message:** the data may still sit in a publisher queue, scheduler, or handler; Netty has not seen it yet.
2. **Netty accepts the write request:** the message traverses the outbound pipeline and may sit in `ChannelOutboundBuffer`; it is not necessarily flushed yet.
3. **Write future succeeds:** the write operation managed by Netty has completed per transport/handler semantics; for TCP this does not prove the remote side has received or processed the bytes.
4. **Peer business processing:** can only be confirmed via an application-protocol response or acknowledgment if the application requires that guarantee.

Therefore, **“called write” does not mean “finished sending,”** and **“future succeeded” does not mean “peer received.”**

## 3. What Is ChannelOutboundBuffer?

`ChannelOutboundBuffer` belongs to Netty's internal infrastructure and is used by transports to track messages waiting for write completion. For many `Channel` types, each connection has its own outbound queue.

An entry typically tracks:

- **The message** submitted to write (e.g., a `ByteBuf` or an object accepted by the transport).
- **The promise** for the write operation to complete with success or failure.
- **Estimated size** counted toward pending bytes, including some bookkeeping overhead.
- **Write progress** for partially writable messages, such as a buffer with bytes not yet accepted by the socket.

An important point is that Netty tracks **both unflushed data and flushed-but-still-pending data**. Saying “the outbound buffer only holds flushed bytes” is incomplete.

### 3.1. Unflushed and Flushed

When `write()` reaches the transport, the entry is added to the **unflushed** region. Calling `flush()` moves eligible entries to the **flushed** state so the transport can attempt to write them. If the socket only accepts part of the bytes, the corresponding entry remains pending for the next write attempt.

```mermaid
stateDiagram-v2
    [*] --> UNFLUSHED: write(message)
    UNFLUSHED --> FLUSHED: flush()
    FLUSHED --> FLUSHED: Partial write
    FLUSHED --> DONE: Transport completes write
    UNFLUSHED --> FAILED: Channel closed / error
    FLUSHED --> FAILED: I/O error / Channel closed
    DONE --> [*]: Complete promise; release reference
    FAILED --> [*]: Fail promise; release reference
```

In practice, many entries exist concurrently. Netty uses them to coordinate progress, trigger `ChannelPromise` outcomes, and release message references once the owning transport no longer needs the data.

### 3.2. Pending Bytes Do Not Equal Bytes on the Wire

Netty estimates pending bytes to compute writability. This figure can include entry overhead and the size of messages after their respective encoding steps. It is **not** an exact measurement of total JVM memory, total bytes in the kernel TCP send buffer, bytes in flight on the network, or bytes unread by the peer.

For instance, a 64 KiB `ByteBuf` fully accepted by the kernel may no longer be in Netty's outbound buffer, even if the client has read nothing from the network yet. Conversely, a message sitting in an application queue before `channel.write()` is not counted toward outbound buffer watermarks.

Although internal classes/methods allow inspecting the structure, normal application code **should not access `Channel.unsafe()` to grab `ChannelOutboundBuffer`**. The proper public APIs are `Channel.isWritable()`, `Channel.bytesBeforeUnwritable()`, `Channel.bytesBeforeWritable()`, `ChannelFuture`, and pipeline events.

## 4. Why Data Is Not Written All at Once

You cannot assume an error just because a write does not finish immediately. Both normal and abnormal conditions can cause backlog:

| Cause | What Happens |
| --- | --- |
| TCP socket send buffer is full | A write attempt may accept few bytes, or temporarily zero bytes |
| Slow peer reader | TCP receive window may shrink, limiting sending rate |
| High-RTT or lossy network | Bytes awaiting ACK / send buffer release rate can throttle write throughput |
| Application writes in bursts | A large volume of messages enters the pending buffer before the socket can drain |
| `flush()` not called yet | Writes are recorded, but the transport has not been asked to push the new entries |
| TLS or codec processing | Data may sit in a pre-transport buffer/queue or be transformed into frames/records |
| Blocked EventLoop | The socket is ready, but the application has no time to process further write events |
| Channel disconnected | Unfinished writes will eventually fail; the application needs a policy for business-unconfirmed messages |

With NIO TCP, when a write cannot send everything in one pass, Netty normally monitors socket writability and resumes when notified by the system. **There is no need for a manual retry-write loop or busy-spin at the application layer.** Such loops easily bloat the pending buffer and block the EventLoop.

## 5. Why Are write and flush Different?

In Netty, `write()` records an outbound request; `flush()` asks to push pending writes onward. `writeAndFlush()` combines both operations.

```java
ctx.write(firstMessage);
ctx.write(secondMessage);
ctx.flush();

// Equivalent in intent to flushing per message, though with a different batching strategy:
ctx.writeAndFlush(thirdMessage);
```

Flushing on every byte or tiny message adds work in the pipeline, codecs, TLS, and syscalls. Delaying flush too long increases latency, and unflushed entries continue consuming resources.

**A batching pattern tied to inbound read cycles:** accumulate outbound writes while Netty processes a read batch, then flush in `channelReadComplete()`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class BatchedEchoHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // SimpleChannelInboundHandler autoRelease will release msg.
        // retain() grants a separate reference for the outbound write.
        ctx.write(msg.retain())
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) throws Exception {
        ctx.flush(); // Flush the echoes written during this read cycle.
        ctx.fireChannelReadComplete();
    }
}
```

This pattern demonstrates direct TCP echo with `ByteBuf`. For HTTP/WebSocket, use the appropriate frames and codecs rather than writing arbitrary raw bytes down a pipeline expecting another message type. If the application also produces proactive messages outside inbound read cycles, it needs another timer-based or batch-based flush mechanism; flushing only in `channelReadComplete` could leave those messages waiting indefinitely.

Do not call `future.sync()`, `await()`, or `Thread.sleep()` from the `EventLoop` to “wait for the socket to finish writing.” Use asynchronous listeners and writability signals.

## 6. WriteBufferWaterMark: Early Warning with High and Low Thresholds

`WriteBufferWaterMark` defines two thresholds based on **Netty-estimated pending outbound bytes**:

- **High watermark:** when pending exceeds the high threshold, the Channel may become **unwritable**.
- **Low watermark:** when pending drops below the low threshold, the Channel may become **writable** again.

Two thresholds create **hysteresis**: preventing the writable/unwritable state from flipping repeatedly when pending bytes hover near a single value.

```mermaid
flowchart LR
    A["Writability = true"] -->|"Pending rises above HIGH"| B["Writability = false"]
    B -->|"Pending drops below LOW"| A
    B -->|"Pending still ≥ LOW"| B
    A -->|"Pending still ≤ HIGH"| A
```

Configuration example:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

ServerBootstrap bootstrap = new ServerBootstrap();

bootstrap.childOption(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(32 * 1024, 64 * 1024));
// LOW = 32 KiB, HIGH = 64 KiB.
// Configure group, channel, childHandler, bind, etc. in the rest of the bootstrap.
```

Or configure directly on a Channel before entering the main processing flow:

```java
channel.config().setWriteBufferWaterMark(
        new WriteBufferWaterMark(32 * 1024, 64 * 1024));
```

**These two numbers are for learning only.** In production, choose watermarks based on data rate, frame size, per-client limits, total memory, TLS overhead, RTT, and latency SLAs. Watermark sizes do not necessarily correspond to one message; a very large write can push pending well past HIGH in a single call.

### 6.1. A Simple Timeline

Suppose LOW = 32 KiB, HIGH = 64 KiB. Consider the following **estimated** pending values:

| Time | Pending Bytes | Writability | Producer Decision |
| --- | ---: | --- | --- |
| T0 | 10 KiB | true | Can continue within quota |
| T1 | 50 KiB | true | Approaching threshold; consider reducing batch |
| T2 | 80 KiB | false | Stop or throttle the source |
| T3 | 45 KiB | false | Not writable yet because still above LOW |
| T4 | 20 KiB | true | Producer can be woken up to resume sending |

In Netty, `Channel.isWritable()` can also be affected by writability flags set by other components. Thus, the table illustrates the **basic watermark-driven case**; a Channel does not necessarily turn true merely because pending decreases if another reason keeps it unwritable.

**Watermarks are not a hard cap.** Netty does not automatically reject every `write()` after the Channel becomes unwritable. If the application keeps writing, the buffer can still grow. The producer itself must respect this signal and enforce quotas/bounded queues.

## 7. Public APIs to Use

| API | Purpose | Notes |
| --- | --- | --- |
| `channel.isWritable()` | Check whether the Channel can currently accept more outbound writes per writability state | Flow-control signal; does not guarantee writes go out immediately |
| `channel.bytesBeforeUnwritable()` | Estimate how many pending bytes remain before the Channel becomes unwritable | Most meaningful when currently writable |
| `channel.bytesBeforeWritable()` | Estimate how many pending bytes must drain before the Channel can become writable again | Most meaningful when currently unwritable; other writability flags can also affect state |
| `channel.config().setWriteBufferWaterMark(...)` | Set low/high watermarks | Sets policy per Channel |
| `channelWritabilityChanged(ctx)` | Receive notifications when writability state changes | Must forward the event if downstream handlers also need it |
| `ChannelFuture` / `ChannelPromise` | Know whether an individual write succeeded or failed | Does not prove the peer application processed it |
| `channel.config().setAutoRead(false)` | Stop automatic reading of new data from the socket | Only reduces inbound pressure; does not stop external publishers |

When observing state, a slow consumer can cause `bytesBeforeWritable()` to increase; that is a sign to reduce backlog. However, do not treat these values as total memory measurements because other application buffers are excluded from the estimate.

## 8. Reacting to channelWritabilityChanged

For echo/request-response applications, one backpressure approach is to **pause inbound reads** when outbound backs up. When pending drains, re-enable reads:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class AutoReadBackpressureHandler
        extends ChannelInboundHandlerAdapter {

    private boolean pausedByThisHandler;

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {

        if (!ctx.channel().isWritable()) {
            if (!pausedByThisHandler && ctx.channel().config().isAutoRead()) {
                pausedByThisHandler = true;
                ctx.channel().config().setAutoRead(false);
            }
        } else if (pausedByThisHandler) {
            pausedByThisHandler = false;
            ctx.channel().config().setAutoRead(true);
        }

        // Downstream handlers still get a chance to observe the event.
        ctx.fireChannelWritabilityChanged();
    }
}
```

This handler makes sense when it **owns the Channel's AUTO_READ toggle policy**. If multiple independent components can pause reading (e.g., unauthenticated, shutting down, quota reached), use a shared coordinator so one does not re-enable reads while another pause reason remains active.

**What happens when `AUTO_READ` is turned off?**

1. Netty stops automatically scheduling subsequent reads at the appropriate point, reducing new data entering the pipeline.
2. Data already read into buffers, data in flight through processing, and some already-scheduled reads may still be delivered to handlers; there is no instantaneous hard cutoff.
3. The peer does not see the stop immediately; TCP flow control acts via the receive window and OS once the receiver stops draining data.
4. **Other active publishers still run:** timers, message brokers, or other threads can keep calling `write()`. For true backpressure, those sources must also be throttled.

With WebSocket, consider Ping/Pong/Close and heartbeat intervals when pausing reads: keeping a Channel unread for too long can break liveness checks or close handshakes. The policy must fit the protocol and its timing limits.

## 9. An Active Producer Needs a Bounded Queue

Server push, chat fan-out, and price feeds cannot rely on `AUTO_READ` for throttling because the data source may be a broker or scheduler rather than inbound traffic on the same Channel. A proper producer needs:

1. **A per-connection pending data quota** at the application layer.
2. **Draining only when writable**, bounded per turn so it does not monopolize the EventLoop.
3. **Explicit decisions when over quota**: reject, coalesce, drop droppable updates, or close slow clients per business requirements.
4. **Queue cleanup when the Channel closes**.

The following example sends Text WebSocket frames from a bounded queue. It assumes the Channel has completed TLS/HTTP WebSocket handshakes and callers run only on **that Channel's EventLoop**.

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;

public final class BoundedTextSender {
    private static final long MAX_QUEUE_BYTES = 512L * 1024;
    private static final int MAX_MESSAGE_BYTES = 64 * 1024;
    private static final int MAX_BATCH_BYTES = 64 * 1024;
    private static final int MAX_FRAMES_PER_DRAIN = 64;

    private final Channel channel;
    private final ArrayDeque<byte[]> pending = new ArrayDeque<>();
    private long queuedBytes;
    private boolean drainScheduled;
    private boolean closed;

    public BoundedTextSender(Channel channel) {
        this.channel = channel;
    }

    // Returns false: caller must apply controlled reject/drop/retry policy.
    public boolean offerText(String message) {
        checkEventLoop();
        if (closed || !channel.isActive()) {
            return false;
        }

        byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
        if (bytes.length > MAX_MESSAGE_BYTES
                || queuedBytes > MAX_QUEUE_BYTES - bytes.length) {
            return false;
        }

        pending.addLast(bytes);
        queuedBytes += bytes.length;
        scheduleDrain();
        return true;
    }

    // Called from channelWritabilityChanged on the EventLoop.
    public void onWritabilityChanged() {
        checkEventLoop();
        if (channel.isWritable()) {
            scheduleDrain();
        }
    }

    public void close() {
        checkEventLoop();
        closed = true;
        pending.clear(); // Queue only holds byte[], no ByteBuf created yet.
        queuedBytes = 0;
    }

    private void scheduleDrain() {
        if (!closed && !drainScheduled && !pending.isEmpty()
                && channel.isWritable()) {
            drainScheduled = true;
            channel.eventLoop().execute(this::drain);
        }
    }

    private void drain() {
        drainScheduled = false;
        if (closed || !channel.isActive()) {
            close();
            return;
        }

        int batchBytes = 0;
        int frames = 0;
        while (channel.isWritable() && !pending.isEmpty()
                && batchBytes < MAX_BATCH_BYTES
                && frames < MAX_FRAMES_PER_DRAIN) {

            byte[] bytes = pending.removeFirst();
            queuedBytes -= bytes.length;
            batchBytes += bytes.length;
            frames++;

            // Allocate ByteBuf only when ready to write.
            // After write, the pipeline owns the frame and buffer.
            channel.write(new TextWebSocketFrame(Unpooled.wrappedBuffer(bytes)))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        if (frames > 0) {
            channel.flush();
        }

        // If data remains and still writable, yield the EventLoop for one turn.
        // If unwritable, wait for channelWritabilityChanged to wake us up.
        if (!pending.isEmpty() && channel.isWritable()) {
            scheduleDrain();
        }
    }

    private void checkEventLoop() {
        if (!channel.eventLoop().inEventLoop()) {
            throw new IllegalStateException("Must run on channel EventLoop");
        }
    }
}
```

A handler acting as a bridge for the sender:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class SenderWritabilityHandler
        extends ChannelInboundHandlerAdapter {

    private final BoundedTextSender sender;

    public SenderWritabilityHandler(BoundedTextSender sender) {
        this.sender = sender;
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        sender.onWritabilityChanged();
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        sender.close();
        super.channelInactive(ctx);
    }
}
```

In `initChannel`, you can create one `BoundedTextSender(ch)` and one `SenderWritabilityHandler(sender)` for that Channel, and let the session's business handler use that same sender. Do not share a single stateful instance of these two classes across all clients.

The example above demonstrates **application-level `byte[]` queue quotas**, not a complete production component. You also need handling for rejected task scheduling during EventLoop shutdown, error/close logging policy, server-wide quotas, and backpressure to the publisher before enqueuing. If an external thread submits millions of `eventLoop.execute(() -> sender.offerText(...))` tasks, the EventLoop task queue can still grow before `offerText()` checks the quota. You must bound ingress **before** the thread-handoff boundary or use a publish flow with explicit demand.

### 9.1. Why Store byte[] Instead of Pre-Creating WebSocketFrame?

In the queue above, pending items are independent `byte[]` arrays; `ByteBuf` is created only when ready to write. If the queue is discarded on Channel close, you only drop the held arrays without managing reference counting for unsent frames.

If a queue must hold pre-built `ByteBuf` or `WebSocketFrame` objects, **every queue element must have valid ownership**: `retain()` when receiving a reference from a party that will release it, and `release()` on eviction, timeout, cancellation, or shutdown branches. Once a frame is passed to `write()`, ownership transfers to the pipeline; the queue must not release that reference again.

Do not use `Channel.isWritable()` as the sole limit. A single large message can exceed the high watermark in one shot, and upstream can also keep filling the application queue while the Channel is unwritable.

## 10. Choosing a Policy When a Client Is Slow

Depending on the data, backlog handling differs:

| Data Type | Typically Appropriate Strategy | Notes |
| --- | --- | --- |
| Latest price/sensor updates | Coalesce by key; replace old value with new | Only valid when skipping intermediates preserves meaning |
| UI state / upload progress | Drop old updates, keep latest snapshot | Make snapshot semantics clear to the client |
| Ordered, durable chat | Persist in durable storage, use sequence/ack, bound window | Do not treat write future success as persisted/displayed |
| RPC responses | Backpressure from request producer, timeout, or cancel request | Must have in-flight limits and error policy |
| Non-critical logs/telemetry | Bounded queue + drop/sample per policy | Track drop count; avoid stalling the EventLoop |
| TLS/WebSocket control frames | Prioritize protocol path; close excessively slow sessions | Do not arbitrarily drop control frames to fake liveness |

For critical messages, “unable to write” usually requires **pausing the source, persisting durably, or returning an explicit error**. For latest-state data, coalescing can be better than accumulating stale backlog.

When a client remains slow for an extended period, controlled Channel closure is sometimes the right choice. Report an appropriate reason if the protocol allows, release pending items, update session state, and support client reconnect/resync. Do not let one client consume unbounded memory to preserve an unbounded queue.

## 11. WriteFuture and ByteBuf Lifecycle

Common code pattern:

```java
ByteBuf payload = ctx.alloc().buffer(1024);
payload.writeZero(1024);

ctx.writeAndFlush(payload).addListener(future -> {
    if (!future.isSuccess()) {
        // Log/metrics per policy; the write already belongs to the pipeline.
        ctx.close();
    }
});

// Do not release(payload) again here:
// ownership has already transferred to Netty's outbound pipeline.
```

While a write has not completed, the data may still sit in Netty's outbound buffer, TLS handler, or transport. **Do not mutate the contents of a `ByteBuf` after handing it to write** unless you have very specific synchronization and ownership guarantees; a transport may read from the buffer asynchronously when you no longer control the timing.

If the callback is inside a default `SimpleChannelInboundHandler<ByteBuf>`, the inbound message will be auto-released. To echo directly:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf inbound) {
    ctx.writeAndFlush(inbound.retain())
            .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
}
```

`retain()` grants a reference for the outbound write before the parent class auto-releases the inbound reference. If you only call `ctx.writeAndFlush(inbound)`, the handler may release the buffer while outbound still needs to read it. If you manually call `release(inbound)` after write has taken over the reference, you risk a double-release.

When `ChannelOutboundBuffer` removes a transport-owned entry, Netty completes the promise and releases the reference along the corresponding path. Failure or Channel-close paths also clean up remaining entries. **However, Netty cannot automatically release `ByteBuf` instances that the application still holds in its own queue**; that is the application's responsibility.

### 11.1. Why Future Success Is Not Enough for Transactions

Suppose the server sends a `"payment-accepted"` message over WebSocket. A successful `ChannelFuture` indicates Netty's write step completed, yet the peer can still lose network connectivity afterward, or the client application may not have processed the message yet.

If the business logic needs proof of client receipt, design message IDs, ACKs, and a retry/idempotency workflow. That mechanism belongs to the application layer, **separate from `ChannelOutboundBuffer`**.

## 12. Coordinating with TLS, HTTP/2, and WebSocket

In a multi-layer pipeline, application-generated bytes may differ from the bytes the transport must write:

- **TLS:** plaintext is encrypted by `SslHandler` into TLS records; handshake and `close_notify` also generate traffic. The TLS handler/provider maintains its own state and buffers.
- **WebSocket:** data carries frame overhead; fragmentation, ping/pong, and close follow protocol rules. `TextWebSocketFrame` and `BinaryWebSocketFrame` contain reference-counted `ByteBuf` instances.
- **HTTP/2:** in addition to TCP writability, each stream is subject to HTTP/2 flow-control windows; `Channel.isWritable()` does not replace checking stream state or waiting for `WINDOW_UPDATE`.
- **Application:** message brokers, queues, coroutines/futures, pub-sub, or retry buffers can still accumulate data before `write()` is called.

Therefore, a proper backpressure policy usually throttles **from the lower layers back up to the producer**. Clearly design who is allowed to keep generating messages, who is responsible for holding data, and when to return errors or intentionally drop.

For example, in a chat system sending WebSocket frames through `SslHandler`: for slow clients, monitor Channel writability and session backlog; for healthy clients, do not let one huge broadcast task process hundreds of thousands of frames back-to-back on the same EventLoop. Split fan-out into batches and hand off sends appropriately across EventLoops.

## 13. Testing with EmbeddedChannel

`EmbeddedChannel` helps test handlers, writability events, and lifecycle without opening real sockets. However, it does not fully simulate a full kernel send buffer, congestion control, or a slow-reading client over a real network. Use real socket tests or network emulation when verifying transport-level backpressure.

### 13.1. Testing Watermarks with Unflushed Writes

Illustrative test verifying that a large unflushed write can make the Channel unwritable:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ChannelBackpressureTest {

    @Test
    void pendingUnflushedWriteChangesWritability() {
        EmbeddedChannel ch = new EmbeddedChannel();
        ch.config().setWriteBufferWaterMark(
                new WriteBufferWaterMark(128, 256));

        assertTrue(ch.isWritable());

        ByteBuf payload = Unpooled.buffer(1024).writeZero(1024);
        ch.write(payload); // Not flushed yet.
        ch.runPendingTasks();
        assertFalse(ch.isWritable());

        ch.flush();
        ByteBuf outbound = ch.readOutbound();
        assertNotNull(outbound);
        assertEquals(1024, outbound.readableBytes());
        assertTrue(ch.isWritable());

        outbound.release(); // Test took ownership of outbound.
        ch.finishAndReleaseAll();
    }
}
```

In Netty, pending byte counts use an estimator and overhead, so do not write unit tests asserting exact byte-for-byte values in internal counters. The test above uses a message much larger than the watermark to verify the **state transition**, independent of a specific overhead formula.

### 13.2. Scenarios to Cover

| Scenario | Expected Behavior |
| --- | --- |
| Multiple unflushed writes | Pending accumulates; Channel can become unwritable |
| Flush and drain complete | Writability recovers once below low watermark |
| Handler observes `channelWritabilityChanged` | Producer pauses and is woken up again |
| Application queue reaches limit | `offerText()` rejects cleanly; queue does not grow unboundedly |
| Channel closes while app queue has data | Queue is cleared; no buffers remain held by the application |
| Outbound write fails | Listener receives failure; no double-release |
| `SimpleChannelInboundHandler` echoes data | No leak or use of already-released ByteBuf |
| Fan-out with one slow client | Slow client does not cause all other Channels to build matching backlogs |
| Producer runs on non-EventLoop thread | Does not create an unbounded task queue ahead of the quota |
| TLS or HTTP/2 enabled | Deadlines, flow control, and per-layer writes are tested |

When integrating with real sockets, you can make a peer temporarily stop reading to pressure the TCP send buffer, then observe pending counts, write future latency, and writability events. Loopback may be too fast to build pressure easily; in test environments, throttle read rates or use controlled network emulation. Never block the `EventLoop` with `Thread.sleep()` to simulate a slow network: that creates a completely different kind of bottleneck.

## 14. Observing the System in Production

Monitor all three layers: application, Netty, and transport.

| Metric/Condition | Meaning |
| --- | --- |
| Number of currently unwritable Channels | Prevalence of outbound pressure |
| Duration a Channel stays unwritable | Transiently slow client vs. long-term stall |
| Bytes and items in application queues | Detecting backlog outside Netty |
| Rejected/dropped/coalesced message count | Confirming shedding policies are active |
| Write future latency | May reflect congestion or pipeline overload |
| Failed writes, overload closes | Detecting network/transport errors and disconnect policies |
| Direct memory, pooled allocator, leak detector | Observing `ByteBuf` leaks and memory pressure |
| EventLoop lag, GC pauses | Distinguishing slow clients from a blocked server |
| Total backlog per node and per tenant | Preventing many small queues from adding up to machine-wide pressure |

Record metrics on Channel **state transitions** rather than incrementing counters on every `isWritable()` check. Keep labels low-cardinality (service, cluster, client tier) and use appropriate sampling when debugging individual connections.

Investigation example: if 15% of Channels are unwritable while EventLoop lag is low and write futures grow slowly, a subset of clients or network paths may be slow. If nearly all Channels become unwritable simultaneously with high EventLoop lag and rising CPU, inspect the server/proxy, publish volume, and any blocking handlers. Never conclude root cause from a single metric.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `writeAndFlush()` as immediately sent | Producer emits without bounds | Monitor writability, futures, and queues |
| Treating HIGH watermark as a hard limit | Memory still grows if the app keeps writing | Design quotas and overload decisions |
| Only disabling `AUTO_READ` | External publishers keep writing as before | Throttle data sources, bounded queues, demand |
| Never calling `flush()` | Messages sit waiting even when socket can write | Set flush policy suited to latency/throughput |
| Flushing every tiny message | Higher overhead, lower throughput | Bounded batching and flush deadlines |
| Calling `future.sync()` on EventLoop | Blocks multiple Channels; deadlock risk | Use asynchronous listeners |
| Accessing `Channel.unsafe().outboundBuffer()` in business code | Depends on fragile internal details | Use public writability APIs |
| Holding frames/ByteBuf in a queue and forgetting release | Leaks pooled/direct memory | Define ownership rules per branch |
| Releasing a frame after handing it to write | Double release and ref-count errors | Transfer ownership once |
| Relying on `isWritable()` for business ACK | Confuses write completion with peer processing | Add application-layer ACK/idempotency |
| Draining a queue in an unbounded loop | EventLoop gets monopolized | Cap frames/bytes per turn |
| Ignoring other writability flags | Resuming producer while Channel is still unwritable | Resume only when aggregate state returns true |

## 16. Practice Exercises

**Exercise 1 — State Analysis.** Given watermarks LOW = 48 KiB, HIGH = 96 KiB, and pending data of 20, 120, 80, and 40 KiB sequentially, indicate when the Channel transitions from writable to unwritable and when it recovers. Explain why 80 KiB can still be unwritable.

**Exercise 2 — Echo with Backpressure.** Write a Netty TCP server using `SimpleChannelInboundHandler<ByteBuf>`, batched flushing in `channelReadComplete()`, and `AutoReadBackpressureHandler`. Test with a slow-reading client, observe `channelWritabilityChanged()`, and verify reference counts.

**Exercise 3 — WSS Fan-out.** A status source emits 100 messages/second, 2 KiB each, to 2,000 clients. Design per-channel and node-wide queue policies; decide between coalescing and dropping for clients on weak networks. Explain why relying on HIGH watermark alone is insufficient.

**Exercise 4 — Failure Test.** Simulate Channel closure while the application queue still holds data. Verify the queue is cleared, no futures hang forever, and outbound messages are not released twice.

**Exercise 5 — Comparing Completion Milestones.** Distinguish three states: `write()` called, `ChannelFuture` succeeded, and client application recorded an ACK. Propose an appropriate retry policy if the server sends messages requiring at-least-once delivery and clients can reconnect.

### Key Answer Hints

- Exercise 1: exceeding HIGH at 120 KiB makes it unwritable; 80 KiB has not dropped below LOW; 40 KiB qualifies for recovery in a watermark-only scenario.
- Exercise 2: `SimpleChannelInboundHandler` auto-releases inbound; call `retain()` before forwarding the same buffer outbound.
- Exercise 3: enforce per-client and node limits, throttle the producer, and use coalescing if messages carry only latest snapshots.
- Exercise 4: the application queue cleans up what it still owns; already-written entries are handled by Netty's completion/cleanup path.
- Exercise 5: the three milestones carry different semantics; ID-based ACKs, bounded retries, and idempotency prevent duplicate processing.

## 17. Conclusion

`ChannelOutboundBuffer` is Netty's mechanism for tracking outbound messages **not yet finished writing**, including both unflushed entries and flushed entries still awaiting transport processing. It ties directly into `WriteBufferWaterMark` and `Channel.isWritable()`, though watermarks themselves only **signal pressure** and do not prevent the application from generating more data.

A solid backpressure design reacts to writability signals, bounds application queues, chunks work per EventLoop turn, handles overflow according to message semantics, and respects `ByteBuf` ownership. When TLS, HTTP/2, or WebSocket are involved, observe their corresponding buffer layers and flow controls as well. These principles keep Netty systems within bounded latency and prevent one slow connection from overloading the entire server.

### References

- [Netty 4.1 API — ChannelOutboundBuffer](https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html).
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html).
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html).
- [Netty 4.1 API — ChannelConfig](https://netty.io/4.1/api/io/netty/channel/ChannelConfig.html).
- [Netty 4.1 API — ChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html).
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html).
- [Netty 4.1 API — ReferenceCounted](https://netty.io/4.1/api/io/netty/util/ReferenceCounted.html).
