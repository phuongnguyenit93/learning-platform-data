# Batching Writes and Choosing Flush Timing

## 1. Why Does Write Batching Matter in Netty?

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, client/server applications are built on `Channel`, `EventLoop`, `ChannelPipeline`, TCP/UDP codecs, `ByteBuf`, and asynchronous `ChannelFuture`s. A seemingly simple operation—sending a message to a client—actually traverses outbound handlers, Netty buffers, the operating system, and the network. If every small message triggers an immediate flush, the system can waste CPU and I/O. Conversely, calling `write(...)` without `flush()` leaves data sitting inside Netty indefinitely.

**Write batching** means submitting multiple messages via `write(...)` before explicitly invoking `flush()`. **Choosing flush timing** balances throughput, latency, CPU utilization, and pending data volume (pending bytes).

This lesson belongs to the **Load Control** chapter and focuses on these questions:

1. How do `write()`, `flush()`, and `writeAndFlush()` differ?
2. Why can multiple `write` calls followed by a single `flush` reduce cost?
3. Should you flush by message count, byte count, time, events, or before session close?
4. How do you avoid holding messages indefinitely during low load or slow clients?
5. How do you coordinate batching with `isWritable()`, watermarks, TLS, HTTP/2, and `ByteBuf` lifecycles?
6. How do you test that data flushes on time, in order, and without leaks?

The goal is building a sending policy that is **bounded, non-blocking on the EventLoop, and capped by a maximum delay so data never gets stranded**.

## 2. Three Fundamental Outbound Calls

Netty provides three operations directly relevant to this topic:

| API | Practical Meaning | When to Use |
|---|---|---|
| `channel.write(msg)` or `ctx.write(msg)` | Submits a message into the outbound path without flushing yet | Accumulating messages into a batch |
| `channel.flush()` or `ctx.flush()` | Requests pushing unflushed writes through the outbound pipeline to the transport | End of a batch, timer deadline, or needing low-latency delivery |
| `channel.writeAndFlush(msg)` or `ctx.writeAndFlush(msg)` | Writes a message **and** triggers a flush signal | Final message of a batch, urgent ACK/control frames, or sparse traffic |

Example: an application sends three frames:

```java
// Assume ctx is in a WebSocket application handler
// and a WebSocket encoder precedes ctx in the pipeline.
ctx.write(new TextWebSocketFrame("A"));
ctx.write(new TextWebSocketFrame("B"));
ctx.writeAndFlush(new TextWebSocketFrame("C"));
```

The final call sends a flush signal down the same outbound path, so frames `A`, `B`, and `C` are all flushed together. **This does not mean the three frames merge into one WebSocket frame, one TLS record, or one TCP packet.** Each layer follows its own framing and buffering rules.

Conversely, writing:

```java
ctx.write(new TextWebSocketFrame("A"));
ctx.write(new TextWebSocketFrame("B"));
// Never calls flush.
```

does not guarantee those two frames leave for the socket on time. Unless another handler or event triggers a flush, the data can remain in the unflushed region until the Channel closes or pipeline activity flushes it.

### 2.1. write and flush Are Distinct Steps

Conceptually, the path of an outbound message is:

```text
Application
   |
   | write(message)
   v
Outbound encoders/handlers
   |
   v
ChannelOutboundBuffer: unflushed writes
   |
   | flush()
   v
Eligible data written to transport
   |
   v
OS socket send buffer
   |
   v
Network → peer
```

In Netty, `ChannelOutboundBuffer` holds both unflushed entries and flushed-but-incomplete entries. `flush()` makes previously unflushed entries eligible to be handed to the transport; it does **not** guarantee the OS accepts all bytes in one shot, and certainly does not guarantee the peer read or processed the message.

A write's `ChannelFuture` reports completion or failure of the write per Netty's model. It is **not a business ACK**. If you need confirmation that the peer processed an order or persisted an event, implement a separate protocol ACK.

### 2.2. Where write Is Called Affects Pipeline Traversal

Inbound events flow from head to tail. Outbound operations flow backward from the invocation point toward head:

```text
HEAD ← SslHandler ← FrameEncoder ← BatchingHandler ← BusinessHandler ← TAIL
          ^               ^                 ^
          |               |                 |
          +----- write/flush path from BusinessHandler
```

- `channel.write(...)` starts from pipeline tail, traversing all relevant outbound handlers.
- `ctx.write(...)` starts **just ahead of `ctx`** in the outbound direction. Calling it from a handler positioned before an encoder or `SslHandler` bypasses those handlers.
- `flush` also travels outbound and can be delayed or consolidated by downstream/outbound handlers.

In application code, invoke from a consistent position so every message traverses encoders, TLS, and flush-batching handlers as intended.

## 3. Why Can Batching Writes Improve Throughput?

Suppose a server produces 1,000 small messages for one Channel. Two approaches:

**Approach A — flush after every message:**

```java
for (ByteBuf msg : messages) {
    channel.writeAndFlush(msg);
}
```

**Approach B — write a bounded batch, then flush:**

```java
for (ByteBuf msg : messages) {
    channel.write(msg);
}
channel.flush();
```

Approach B cuts the number of flush traversals and lets Netty coalesce transport writes where supported. Across many workloads, this lowers processing overhead, state transitions, and syscall cost. Still, **a fixed 1,000-message batch is not automatically safe**: without size bounds, a batch can consume excessive memory or monopolize the EventLoop.

### 3.1. Three Cost Components to Distinguish

1. **Encode/write cost:** object allocation, encoder execution, size estimation, inserting into the outbound buffer. These costs **still happen** on every `write`.
2. **Flush/transport cost:** marking entries flushed, attempting socket writes, triggering write loops. Batching flushes reduces this share.
3. **Protocol/network cost:** TCP segmentation, TLS record encryption, TCP window control, and peer consumption speed. Flush does not dictate exact packet or record boundaries.

If messages are huge, the network is congested, or encoding dominates CPU, batching flushes may yield smaller gains than expected.

### 3.2. Trading Throughput for Latency

Time-based batching makes a message wait for subsequent messages or a timer expiration. For example:

| Strategy | When Data Flushes | Pros | Trade-offs |
|---|---|---|---|
| Per message | Almost immediately on `write` | Low app-side queuing delay | Higher flush cost under dense bursts |
| Every 32 messages | Once 32 messages accumulate | Good for heavy bursts | Sparse traffic can wait forever without a deadline |
| Every 64 KiB | Total bytes hit threshold | Caps batch size | Small slow messages can wait too long |
| At most every 2 ms | Timer expires | Caps max batching delay | Adds timer/scheduling; still adds up to deadline latency |
| On `channelReadComplete` | End of inbound read cycle | Great for request/response servers | Independent outbound pushes still need a flush policy |
| Hybrid | Hits message count, byte count, deadline, **or** urgent signal | Balances throughput and latency | More complex state logic |

**Good batching always has a clear stopping condition.** Counting only messages with no deadline leads to unbounded latency when source rates are low.

## 4. Choosing Flush Triggers by Scenario

### 4.1. Flushing by Message Count

Example setting: at most 32 messages per flush. Fits event streams of relatively uniform tiny messages. However, 32 messages might total 2 KiB or many megabytes if sizes vary widely.

Do not bound by item count alone.

### 4.2. Flushing by Byte Count

Example setting: flush when unflushed payload total exceeds 64 KiB. This limits byte accumulation, yet cannot be treated as a hard memory cap: codecs, TLS, and Netty buffers add overhead, and a single large message can breach the threshold in one `write`.

Check the max size of **each message** prior to admission and pair with `WriteBufferWaterMark` to bound pending outbound on the Channel.

### 4.3. Flushing by Deadline

If you want each message delayed in batching by at most ~2 ms under normal EventLoop load:

1. When a batch transitions from empty to non-empty, schedule a timer.
2. If message count or byte count hits the threshold, flush immediately and cancel the timer.
3. If thresholds are not reached before the timer fires, flush existing data.
4. If the batch already flushed for another reason, an older timer callback must not perform a redundant flush.

**Deadlines are not hard real-time guarantees.** If the EventLoop is blocked or CPU-saturated, timers fire late. This underscores why you must never block the EventLoop.

### 4.4. Flushing on Events and Control Operations

Certain events normally demand prompt flushing:

- Finishing a bounded application-generated batch.
- Finishing an inbound read batch after queuing its responses.
- Sending low-latency control messages such as application ACKs, WebSocket Pong/Close, or critical status frames.
- Discovering the Channel turned unwritable while **unflushed** data remains; flush what was accepted so the transport has a chance to drain pending bytes.
- Protocol session termination: flush final messages and observe the `ChannelFuture` before proceeding to close.

Never apply one blind flush delay to every message. An urgent ACK should not sit idle for milliseconds just to fill a batch threshold.

## 5. Combining write, flush, and Watermarks

`Channel.isWritable()` reflects Netty writability flags, including `WriteBufferWaterMark`. When pending outbound passes the high watermark, Netty can mark the Channel unwritable; once below the low watermark, it can turn writable again if no other flag blocks it.

**Key insight:** pending bytes include data written but **not yet flushed**, as well as flushed data not yet written by the transport. Thus calling `write` repeatedly without `flush` can itself flip the Channel unwritable due to the held data.

```mermaid
flowchart TD
    A[Producer has message] --> B{Channel active<br/>and writable?}
    B -- No --> C[Stop admitting; signal pause<br/>or reject per policy]
    B -- Yes --> D[write message]
    D --> E{Hit byte/count cap<br/>or Channel turned unwritable?}
    E -- Yes --> F[flush batch]
    E -- No --> G{Deadline reached?}
    G -- Yes --> F
    G -- Not yet --> H[Wait for next message / timer]
    F --> I[Track write future<br/>and writability]
    I --> A
```

### 5.1. Watermarks Are Not a Hard Quota

- `isWritable() == true` does not guarantee room for an oversized message.
- A single `write` can push past the high watermark before the application checks again.
- `isWritable() == false` does not cause `write()` to auto-reject or release messages.
- Flushing does not immediately shrink pending bytes if the socket remains congested.
- Application queues, executor queues, and upstream queues sit **outside** Channel watermark accounting.

The application must enforce admission control, bound queues at each layer, and define explicit overload handling. A frequent flush timer cannot cure a client that stops reading.

### 5.2. The channelWritabilityChanged Event

`channelWritabilityChanged(...)` signals writability transitions. If the Channel turns unwritable, producers must slow or pause supplying data. When writable returns, producers can resume supplying within quota.

Avoid this loop:

```java
// Never block the EventLoop waiting for writable.
while (!ctx.channel().isWritable()) {
    Thread.sleep(10);
}
```

Blocking the EventLoop stalls the very flush/write processing and callbacks needed for recovery.

## 6. Simple Example: Multiple Writes, One Flush

Consider a WebSocket handler emitting three consecutive frames:

```java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

static void sendSnapshot(ChannelHandlerContext ctx) {
    ChannelFuture first = ctx.write(
            new TextWebSocketFrame("{\"part\":1}"));
    ChannelFuture second = ctx.write(
            new TextWebSocketFrame("{\"part\":2}"));
    ChannelFuture third = ctx.writeAndFlush(
            new TextWebSocketFrame("{\"part\":3,\"done\":true}"));

    first.addListener(f -> {
        if (!f.isSuccess()) {
            // Record metric / close per policy.
            ctx.close();
        }
    });
    second.addListener(f -> {
        if (!f.isSuccess()) {
            ctx.close();
        }
    });
    third.addListener(f -> {
        if (!f.isSuccess()) {
            ctx.close();
        }
    });
}
```

There is **one explicit flush** after three write calls. Each frame has its own future for tracking write errors. The final frame's future **does not replace** observing earlier frame failures across all pipelines/transports.

Keep in mind:

- This pattern fits when all three frames are already prepared and the count is small and bounded.
- Ownership of `TextWebSocketFrame` transfers to the pipeline on write. Never manually `release()` right after `write(...)`.
- Ordering is preserved when operations are serialized on the same Channel and outbound path.
- For continuous streams, add deadline flushing and backpressure. Never wait indefinitely for three messages if only one arrives.

### 6.1. Do Not Build an Unbounded Batch on the EventLoop

A loop writing millions of messages inside one callback starves the EventLoop even if it flushes at the end. The EventLoop also serves other Channels, timeouts, and TLS handshakes.

Good practice splits work into finite batches and yields execution back to the EventLoop to handle other events. If upstream emits unboundedly, apply quotas before creating millions of objects.

## 7. Practical Example: Batcher with Count, Bytes, and Deadline

The Java code below illustrates a **helper dedicated to one TCP Channel sending `ByteBuf`**, batching `write` calls and issuing `flush` when:

- 32 messages have entered the batch;
- Total batched payload reaches 64 KiB;
- The Channel flips unwritable after a write;
- Or the first message in the batch has waited ~2 ms.

The helper **holds no private queue**: if the Channel is unwritable, it rejects the message and leaves ownership with the caller. Upstream must decide whether to pause, reject, or use a bounded queue. This prevents silently creating an unbounded secondary queue.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;

import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

final class TimedWriteBatcher {
    private static final int MAX_MESSAGES_PER_BATCH = 32;
    private static final int MAX_BYTES_PER_BATCH = 64 * 1024;
    private static final int MAX_SINGLE_MESSAGE_BYTES = 16 * 1024;
    private static final long MAX_DELAY_MILLIS = 2;

    private final Channel channel;      // One instance per Channel.
    private ScheduledFuture<?> flushTimer;
    private int unflushedMessages;
    private int unflushedBytes;
    private boolean closed;

    TimedWriteBatcher(Channel channel) {
        this.channel = channel;

        channel.closeFuture().addListener(f -> {
            closed = true;
            cancelTimer();
        });
    }

    /**
     * Run on the channel's EventLoop.
     * true  => ByteBuf ownership transferred to Netty.
     * false => caller still owns ByteBuf and must release or handle it.
     */
    boolean offer(ByteBuf data) {
        assertEventLoop();

        int size = data.readableBytes();
        if (closed || !channel.isActive()
                || size > MAX_SINGLE_MESSAGE_BYTES) {
            return false;
        }

        if (!channel.isWritable()) {
            // If prior writes were queued unflushed, flush now
            // so those bytes have a chance to enter the transport.
            flushNow();
            return false;
        }

        // After write, Netty owns ByteBuf; do not release manually.
        channel.write(data).addListener((ChannelFutureListener) future -> {
            if (!future.isSuccess()) {
                // Production: metrics, filtered cause log, and retry policy.
                future.channel().close();
            }
        });

        unflushedMessages++;
        unflushedBytes += size;

        if (unflushedMessages >= MAX_MESSAGES_PER_BATCH
                || unflushedBytes >= MAX_BYTES_PER_BATCH
                || !channel.isWritable()) {
            flushNow();
        } else if (flushTimer == null) {
            // Timer created only when batch transitions from empty to non-empty.
            flushTimer = channel.eventLoop().schedule(
                    this::flushNow, MAX_DELAY_MILLIS, TimeUnit.MILLISECONDS);
        }

        return true;
    }

    void flushNow() {
        assertEventLoop();
        cancelTimer();

        if (unflushedMessages == 0) {
            return;
        }

        unflushedMessages = 0;
        unflushedBytes = 0;
        channel.flush();
    }

    private void cancelTimer() {
        if (flushTimer != null) {
            flushTimer.cancel(false);
            flushTimer = null;
        }
    }

    private void assertEventLoop() {
        if (!channel.eventLoop().inEventLoop()) {
            throw new IllegalStateException("Must run on Channel EventLoop");
        }
    }
}
```

Usage example from a per-Channel business handler:

```java
// Assume sender is the TimedWriteBatcher bound to ctx.channel().
ByteBuf data = ctx.alloc().buffer();
data.writeBytes(payload);

if (!sender.offer(data)) {
    // Batcher did not accept ownership: caller must handle it.
    data.release();
    // Signal upstream to pause or return an overload error.
}
```

### 7.1. Explaining Each Design Choice

**Keep all state on the EventLoop.** `unflushedMessages`, `unflushedBytes`, and `flushTimer` have no locks; every call to `offer` and `flushNow` must execute on that Channel's EventLoop. Timers run on the same EventLoop.

**Cap individual messages.** A single `write` can breach the high watermark; thus the example caps each payload at 16 KiB. This 16 KiB cap is illustrative and does not replace codec or application limits.

**Create timers only when needed.** Once the batch flushes, the old timer is cancelled. Under sparse traffic, messages never wait indefinitely for 32 items. Timers can lag if the EventLoop is overloaded; measure in practice.

**Re-check writability after writing.** One write may push pending outbound past the high watermark. When that happens, `flushNow()` fires immediately so unflushed bytes do not keep stalling the Channel.

**Do not hide a queue.** When `offer` returns `false`, the caller retains `ByteBuf` ownership and must release, perform bounded retries, or signal an error. Never blindly schedule every message via `execute(...)` onto the EventLoop; that only shifts accumulation into the executor queue.

**Do not infer delivery from futures.** Listeners only observe write completion; applications needing exactly-once or durable delivery must implement acknowledgments, deduplication, and retries at the business layer.

### 7.2. Limitations and Production Hardening

The example demonstrates `write`/`flush` mechanics. Real systems also need:

- Producer bounded queue/credit policies before calling `offer`, plus aggregate byte limits across all Channels.
- Lifecycle handling for Channel closure, outbound handler errors, unexecuted timers, or multiple writers sharing a Channel.
- Explicit flushes before control messages or graceful shutdown, tracking write futures.
- Ensuring multiple concurrent application tasks never mutate batching state across threads.
- Creating separate timers across tens of thousands of Channels has overhead; benchmark it or consider read-loop flush consolidation below.

**Crucial distinction:** this batcher accepts `ByteBuf` already compatible with the outbound path. For HTTP/WebSocket, pass the proper protocol objects (e.g., `TextWebSocketFrame`) to the encoder, or design a generic ownership-safe batcher adapter rather than sending raw bytes that break framing.

## 8. Automatic Flush Consolidation with FlushConsolidationHandler

Netty 4.1 includes `FlushConsolidationHandler` in `io.netty.handler.flush`. It merges multiple `flush` signals in certain situations to reduce repeated flush overhead.

Example integration in a TCP server:

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.flush.FlushConsolidationHandler;

final class MyInitializer extends ChannelInitializer<SocketChannel> {
    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();

        // If connection uses TLS or outbound codecs,
        // install corresponding transport/codec handlers ahead of this.
        p.addLast("flushConsolidation",
                new FlushConsolidationHandler(256, true));
        p.addLast("business", new BusinessHandler());
    }
}
```

In this pipeline, outbound `flush` signals from `BusinessHandler` pass through `FlushConsolidationHandler`. The two illustrative arguments mean:

- `256`: maximum number of flushes consolidated before forcing an actual flush.
- `true`: enables flush consolidation even outside an inbound read loop using the handler's scheduling mechanism.

While inside an inbound read cycle, the handler can hold flushes and emit them at `channelReadComplete` unless the count threshold is reached first. Exact behavior depends on configuration and Netty version, so benchmark latency-sensitive paths.

### 8.1. When to Choose FlushConsolidationHandler

Useful when existing code frequently calls `writeAndFlush(...)` and one inbound processing pass generates many tiny flushes. Adding the handler reduces flush counts without rewriting every caller.

Do not treat it as a complete throttle:

- It consolidates **flush signals**, without limiting how many messages/bytes the application produces.
- If the producer is consistently faster than the network, you still need `isWritable()`, watermarks, and bounded queues.
- For urgent messages (control/ACK), a consolidating handler can add delay; design bypass paths or tailored policies.
- The handler must sit on the outbound path of `flush` calls. Callers invoking `flush` ahead of it bypass consolidation.
- Never assume one setting fits all Channel groups; measure throughput and tail latency before and after.

## 9. Choosing When to Flush Across Protocols

### 9.1. Custom TCP Protocols

A length-field-framed TCP protocol can batch many messages into one flush as long as ordering holds and the receiving decoder splits boundaries properly. TCP is a **byte stream** with no concept of “one flush equals one message on the wire.”

With codecs like `LengthFieldPrepender` and `LengthFieldBasedFrameDecoder`, frame boundaries depend on length fields inside the payload, not on `flush` calls or TCP packets. Never use flush as a message delimiter.

### 9.2. WebSocket

`TextWebSocketFrame` and `BinaryWebSocketFrame` remain separate frames even when flushed together. Batching frames fits broadcasts or multi-part snapshots; however, Ping/Pong, Close, and interactive signals need prompt flushing per protocol rules.

With `wss://`, data passes through `SslHandler` before leaving the socket. Emitted TLS record counts do not map 1:1 to frames or flush calls. On graceful close, preserve the close ordering of WebSocket then TLS/transport; closing the Channel too early loses the final frame.

### 9.3. HTTP/1.1

Small HTTP responses can use `writeAndFlush(response)` for minimal latency. For HTTP chunked/streaming responses, write multiple `HttpContent` chunks and flush in deadline-capped batches so clients receive data regularly per SLA.

Never delay the final `LastHttpContent` indefinitely. During long streamed responses, flushing by bytes/time lets clients start processing early instead of waiting for the entire body.

### 9.4. HTTP/2

HTTP/2 multiplexes many streams onto one TCP/TLS Channel. Batching on the parent Channel impacts **all streams**. Beyond Channel writability, HTTP/2 enforces stream-level and connection-level flow-control windows. One flow-controlled stream does not necessarily make the entire parent Channel unwritable.

Coordinate stream priority/fairness, buffer limits, and deadline flushes so a huge stream does not unfairly delay control frames or small streams. Never assume `Channel.isWritable()` captures all HTTP/2 flow-control state.

### 9.5. TLS

TLS wraps plaintext into ciphertext; one plaintext batch does not guarantee one TLS record. Delaying flushes can raise application data latency and sometimes interfere with handshake/shutdown progress if handlers are misordered.

Never hold back TLS control messages or urgent session transitions just to optimize batching. A batcher should bound wait time and flush explicitly on session state changes.

## 10. Flush Is Not TCP_NODELAY or TCP_CORK

Three easily confused concepts:

| Mechanism | Layer | Effect |
|---|---|---|
| Netty `write` / `flush` | User-space Netty pipeline | Decides when to request sending outbound messages to transport |
| `TCP_NODELAY` | TCP socket | Disables Nagle's algorithm when enabled; affects kernel coalescing of small segments |
| TCP packetization / send buffer | Kernel/network | Decides wire transmission and segmentation per TCP conditions |

Enabling `TCP_NODELAY` **does not replace** `flush()`. If the application calls `write` without `flush`, data stays in Netty regardless of `TCP_NODELAY`.

Netty configuration example:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelOption;

// Assume bootstrap already has EventLoopGroup, channel class, handler.
bootstrap.option(ChannelOption.TCP_NODELAY, true);
```

For servers, `TCP_NODELAY` is typically set via `childOption(...)` on accepted TCP Channels.

Enabling or disabling `TCP_NODELAY` depends on latency goals, message sizes, write patterns, and OS behavior. Never declare “`TCP_NODELAY=true` is always faster” without measuring your actual workload.

## 11. Managing ByteBuf and Write Futures When Batching

Write batching often keeps multiple `ByteBuf` instances inside the pipeline or application queues simultaneously. Establish a strict ownership contract:

| State | Who Owns `ByteBuf`? | Required Action |
|---|---|---|
| Newly allocated, not yet written | Caller / producer | Keep or release if unsent |
| Batcher **rejects** message | Caller / producer | Release or perform bounded retry |
| Passed into `Channel.write(...)` | Outbound pipeline/Netty | Do not manually release after write |
| Sitting in application's **private** queue | Application/queue | Release on eviction or Channel close |
| Write completed (success or failure) | Pipeline/Netty cleans owned resources | Observe future, update business state |

If a `ByteBuf` is also needed elsewhere, intentionally `retain()` and release matching times; never keep a raw reference to a buffer auto-released by `SimpleChannelInboundHandler` after the callback.

### 11.1. Attaching Listeners to Every Tracked Future

```java
ChannelFuture f1 = channel.write(buf1);
ChannelFuture f2 = channel.write(buf2);
ChannelFuture f3 = channel.write(buf3);

channel.flush();

f1.addListener(f -> {
    if (!f.isSuccess()) {
        // Report error for buf1.
    }
});
f2.addListener(f -> {
    if (!f.isSuccess()) {
        // Report error for buf2.
    }
});
f3.addListener(f -> {
    if (!f.isSuccess()) {
        // Report error for buf3.
    }
});
```

In this snippet, each buffer is a separate object whose ownership passes on write. For large batches, aggregate outcomes into a counter or `PromiseCombiner` if the application needs to know when **the entire batch of writes** completes. `PromiseCombiner` aggregates future completion; it does not turn them into peer ACKs.

### 11.2. Flushing on Errors and Session Close

When a Channel closes while messages remain unflushed:

- Unfinished writes may fail upon Channel closure.
- Calling `close()` right after `write()` without flushing/waiting can lose data.
- For graceful shutdown, stop accepting new messages, flush pending ones, wait for futures or ACKs per SLA, then close according to protocol (WebSocket Close, TLS shutdown, etc.).
- Always enforce a timeout if the peer disconnects or stops responding. Never wait indefinitely.

Repeatedly calling `flush()` cannot fix a congested socket. Specifically, **do not spin-flush in a loop when the Channel is unwritable**; that only burns CPU.

## 12. Common Pitfalls and Fixes

| Symptom | Possible Cause | Fix |
|---|---|---|
| Small messages never reach peer | Only `write`, no flush deadline | Add timer, end-of-batch flush, or `writeAndFlush` |
| CPU spikes on dense bursts | `writeAndFlush` per message | Batch writes, consider `FlushConsolidationHandler` |
| P99 latency rises after optimization | Batch too large or timer too long | Shorten deadline; bypass for urgent control/ACKs |
| Channel unwritable before flushing | Unflushed pending bytes exceeded watermark | Flush current batch, pause producer, bound queues |
| Frequent flushes yet pending stays high | Slow peer/network or full socket send buffer | Backpressure, timeouts, queue bounds, check network |
| `IllegalReferenceCountException` | Double-releasing buffer handed to Netty | Clarify ownership across write/reject |
| Direct memory climbs | Unbounded private queue or task queue | Bound bytes/entries; release on cancel |
| HTTP/2 stream starved | Large batch flushes lacking fairness/flow control | Deadline flushes, per-stream limits |
| WebSocket Close delayed | Control frame stuck behind batcher | Flush on close-state transition |
| Too many timers | One timer per message/Channel | One timer per batch/Channel; try event-driven consolidation |
| Latency high even with `TCP_NODELAY=true` | App forgot to flush or EventLoop stalled | Inspect pipeline, timers, backpressure, and EventLoop |
| Outbound test reads null | Newly written data not flushed | Call `flush` in test to observe output |

## 13. Testing with EmbeddedChannel

`EmbeddedChannel` tests batching logic without opening real sockets—especially **the distinction between `write` and `flush`**. When timers and thresholds exist, test trigger conditions and lifecycle cleanup.

### 13.1. Baseline Test: Unflushed Means No Outbound Message Yet

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;

EmbeddedChannel ch = new EmbeddedChannel();

try {
    // Write into pipeline without flushing:
    ByteBuf one = Unpooled.wrappedBuffer(new byte[] {1, 2});
    ByteBuf two = Unpooled.wrappedBuffer(new byte[] {3, 4});

    ch.pipeline().write(one);
    ch.pipeline().write(two);

    assert ch.readOutbound() == null;

    ch.pipeline().flush();

    ByteBuf out1 = ch.readOutbound();
    ByteBuf out2 = ch.readOutbound();
    try {
        assert out1.readableBytes() == 2;
        assert out2.readableBytes() == 2;
    } finally {
        out1.release();
        out2.release();
    }
} finally {
    ch.finishAndReleaseAll();
}
```

This test shows `EmbeddedChannel` does not expose writes in the outbound queue until flushed. In JUnit projects, replace Java `assert` with test framework assertions so checks do not depend on the JVM `-ea` flag.

### 13.2. Testing the Batcher Policy

For `TimedWriteBatcher` in Section 7, verify these cases:

1. **Below all thresholds:** a single message does not appear outbound right away; after the deadline, it flushes and becomes observable.
2. **Count hit:** many small messages hit `MAX_MESSAGES_PER_BATCH`; flushes ahead of deadline.
3. **Bytes hit:** fewer large messages push total bytes to `MAX_BYTES_PER_BATCH`; flushes immediately.
4. **Unwritable connection:** `offer` rejects new messages; caller retains ownership and must release.
5. **Turning unwritable after write:** batcher issues a flush so held data has a chance to reach the transport.
6. **Stale timer cancelled:** flushing by count/bytes prevents stray actions when the old timer expires.
7. **Channel closed:** no timer emits data after Channel close; write futures complete/fail properly.
8. **Wrong EventLoop:** helper rejects calls violating serialization rules.
9. **Ownership:** no double-releases and no buffer leaks across rejected/accepted messages.
10. **Sparse traffic:** the first message never hangs forever waiting for count/bytes.

For time-based tests, use `EmbeddedChannel`'s scheduled-task controls suited to your Netty version or a fake clock/test scheduler. To test real delays to the kernel/peer, use real-TCP integration tests.

### 13.3. Integration Tests and Benchmarks

A meaningful benchmark runs each mode under **the exact same workload**:

| Policy | Key Measurements |
|---|---|
| `writeAndFlush` per message | Low latency on sparse traffic, CPU under bursts |
| Batch count=32, deadline=2 ms | Throughput, p50/p95/p99 latency, flush count |
| Batch bytes=64 KiB, deadline=2 ms | Efficiency under heterogeneous message sizes |
| `FlushConsolidationHandler` | Impact when one read loop emits multiple responses |
| Uncontrolled pending | Demonstrates queue/memory risk on slow peers—strictly in load-limited test environments |

Measure against both fast peers **and** slow-reading peers, many concurrent Channels, and both plain TCP and TLS if applicable. Collect: throughput (msg/s, bytes/s), p50/p95/p99 latency, CPU, GC, direct memory, flush count, pending bytes, unwritable duration, write errors, queue bytes, and future completion time.

Separate latency from **app message creation to `flush`**, write future latency, and actual peer-side ACK latency. These three metrics answer different questions.

## 14. Design Exercise

**Scenario:** a Netty server receives telemetry from 4,000 sensors, processes it, and pushes aggregated events to 2,000 dashboards over TCP or WebSocket. Each dashboard normally gets 5–10 messages/s, jumping to 500 messages/s during major events. Some dashboards are on slow mobile networks. The team wants to cut CPU spent on frequent `writeAndFlush` calls without letting critical notifications' p99 latency spike too high.

Requirements:

1. Design a hybrid flush policy using **count + bytes + deadline**; explain why a deadline is mandatory during low traffic.
2. Pick boundaries requiring immediate flush for critical alerts, WebSocket Ping/Pong/Close, or graceful shutdown.
3. Use `WriteBufferWaterMark` and `channelWritabilityChanged` to pause producers for slow dashboards; specify how a private queue handles fullness.
4. Trace `ByteBuf` ownership when a message is accepted, rejected, or passed to the outbound pipeline.
5. Compare using a `TimedWriteBatcher` helper vs. `FlushConsolidationHandler` given source traffic patterns.
6. Design `EmbeddedChannel` tests for unflushed `write`, count/byte thresholds, deadlines, and Channel close.
7. Plan a benchmark measuring p99 latency, throughput, flush frequency, direct memory, and unwritable Channel counts.
8. Explain why `TCP_NODELAY` cannot substitute for `flush`, and why one flush does not equal one TCP packet.

**Passing criteria:** no messages held indefinitely; explicit message and byte limits; stops when Channel is unwritable; non-blocking EventLoop; accurate future and ownership handling; never sacrifices tail latency or slow-client resource safety purely for peak throughput.

## 15. Summary

- `write(msg)` submits data into the outbound pipeline; `flush()` requests sending unflushed writes to the transport; `writeAndFlush(msg)` combines both.
- **Multiple writes + one flush** can cut overhead, yet oversized batches or missing deadlines raise latency and memory pressure.
- Combining **count + bytes + deadline + urgent signals** gives a balanced policy across many workloads.
- `isWritable()`/`WriteBufferWaterMark` provide backpressure signals; flushing does not cure network congestion or replace application queue bounds.
- Keep batch counters and timers on the **Channel's EventLoop**, avoiding synchronous waits and unbounded queues/tasks.
- Invoke `write`/`flush` at the proper pipeline position so encoders and `SslHandler` are not bypassed.
- `FlushConsolidationHandler` can merge flushes across callers, though you still need overload policies, `ByteBuf` ownership, and tail-latency tracking.
- Test with both `EmbeddedChannel` and real TCP/TLS loads; a `write future` is not a peer acknowledgment.

### References

- [Netty 4.1 API — ChannelOutboundInvoker](https://netty.io/4.1/api/io/netty/channel/ChannelOutboundInvoker.html)
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html)
- [Netty 4.1 API — ChannelOutboundBuffer](https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html)
- [Netty 4.1 API — FlushConsolidationHandler](https://netty.io/4.1/api/io/netty/handler/flush/FlushConsolidationHandler.html)
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty 4.1 API — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html)
