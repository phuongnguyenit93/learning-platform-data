# Slow Writes, Non-Writable Channel, and Growing Pending Data

When a Netty application produces data faster than the network or receiver can accept it, write requests pile up in the outbound queue. Process memory climbs steadily, send latency increases, and `Channel.isWritable()` may flip to `false`. This signals that the write path is under backpressure. The application must respond with backpressure: slow down or pause the data source, bound pending data, and resume once the channel becomes writable again.

This scenario commonly appears in TCP proxies, streaming servers, WebSockets, gateways forwarding data between two connections, or clients dispatching many concurrent tasks. Merely checking `isWritable()` to log a warning while continuing to produce and write data allows queues to grow until they cause memory pressure or degrade sibling connections.

## 1. Understanding the Outbound Write Path and Writable State

A write command travels through outbound handlers in the pipeline, is placed by Netty into `ChannelOutboundBuffer`, and then the transport attempts to flush data down to the socket. With TCP, the socket and OS continue processing bytes before the remote peer receives them.

```mermaid
flowchart LR
    P[Application produces data] --> H[Outbound handlers]
    H --> B[ChannelOutboundBuffer]
    B --> T[Transport and socket]
    T --> R[Peer receives data]
    R -. reads slowly or stops reading .-> T
```

`write(msg)` passes the message into the pipeline and may enqueue it in the outbound buffer. `flush()` instructs Netty to begin pushing written messages down to the transport. `writeAndFlush(msg)` performs both steps. Thus, calling `write()` repeatedly without flushing at proper times can also accumulate unsent data inside the outbound buffer.

`Channel.isWritable()` indicates whether Netty currently considers the channel able to accept more outbound data without crossing warning thresholds. This state is driven primarily by pending bytes in the outbound buffer and application-set writable flags. It is not a direct measurement of whether the remote application has read the data yet.

Netty uses two thresholds in `WriteBufferWaterMark`:

- **High watermark**: when pending outbound bytes cross the high threshold, the channel transitions to non-writable.
- **Low watermark**: once the queue drains below the low threshold, the channel can transition back to writable.

These two thresholds introduce hysteresis, preventing rapid oscillation back and forth around a single value. The low watermark must be smaller than the high watermark.

For example, with a 32 KiB low watermark and a 128 KiB high watermark, the channel reports non-writable once pending data exceeds 128 KiB. After data flushes out and the queue drops below 32 KiB, the channel reports writable again. These numbers are illustrative only; read your application's actual configuration and Netty version.

Useful APIs for observing state:

```java
Channel channel = ctx.channel();

boolean writable = channel.isWritable();
long bytesUntilUnwritable = channel.bytesBeforeUnwritable();
long bytesUntilWritable = channel.bytesBeforeWritable();
```

`bytesBeforeUnwritable()` indicates roughly how many estimated bytes remain before crossing the unwritable threshold. `bytesBeforeWritable()` indicates how much data must drain before the channel becomes writable again. These metrics serve observation and flow control, not guarantees of free socket buffer space. Pending size is estimated by Netty via `MessageSizeEstimator`, so it can differ from actual bytes on the wire.

**Non-writable does not mean the connection is closed.** A channel can remain `isActive()` while `isWritable()` is `false`. During diagnosis, check `isOpen()`, `isActive()`, writable state, and write `ChannelFuture` outcomes separately.

## 2. Why Writes Slow Down and Queues Grow

The general cause is data production outpacing data draining from the queue. Common situations include:

1. **Peer reads slowly or stops reading.** Under TCP, the receiver's receive window can shrink when the receiving application fails to consume data. Outbound data stays buffered longer, and pressure eventually propagates back into Netty's outbound queue.
2. **Network congestion or poor link quality.** High latency, packet loss, and retransmissions reduce transfer throughput. Meanwhile, an application producer may keep generating messages at the same rate.
3. **Producer lacks backpressure.** A loop, scheduler, or callback keeps calling `writeAndFlush()` even after the channel becomes non-writable. Netty still has to manage writes submitted into the pipeline; `false` by itself does not block callers from writing more.
4. **Application maintains an extra internal queue.** For example, a list of `ByteBuf`s, an event queue, or pending tasks grow without byte or item-count bounds.
5. **EventLoop is blocked or overloaded.** A handler executing synchronous I/O, `Future.sync()`, `await()`, `sleep()`, or heavy computation can keep the EventLoop from handling both reads and writes promptly. Delayed flushes also cause outbound data to accumulate.
6. **Writing oversized messages or flushing poorly.** A single huge write can cross the high watermark immediately. Conversely, writing many messages while delaying flushes too long keeps them buffered longer than expected.
7. **Processing steps throttle throughput.** TLS encryption, compression, application encoding, or CPU-heavy outbound handlers can run slower than the producer's rate.
8. **Incorrect `ByteBuf` management.** Retaining references longer than needed, retaining without releasing, or holding messages in queues too long can raise memory usage. This can co-occur with backpressure yet requires inspecting ownership separately.

With UDP, draw an even sharper distinction: UDP lacks TCP-style end-to-end flow control and delivery guarantees. `isWritable()` remains useful for observing Netty's local write queue, yet it does not reflect whether the receiver can keep up. UDP applications must enforce their own rate limits, drop policies, and application-layer feedback if business semantics require them.

## 3. Diagnostic Procedure

### Step 1: Identify the Exact Channel and Data Direction

Record which channel is non-writable, where data is generated, and which peer that channel sends to. In a bidirectional proxy, each channel has its own outbound queue. If channel B writes slowly, the data source to pause is usually inbound reads from channel A being forwarded to B.

Do not log only a generic message like "network slow." Correlate details with a connection ID or appropriate session identifier, direction, message type, and state transition timestamps. Avoid logging sensitive payloads.

### Step 2: Measure Writable State and Application Pending Data

Track at minimum these metrics:

| Metric | What to look for |
|---|---|
| Count of non-writable channels | Whether the issue affects one peer or many connections |
| Continuous duration in non-writable state | Brief congestion spike versus prolonged stall |
| `bytesBeforeUnwritable()` and `bytesBeforeWritable()` | Which threshold the channel is approaching |
| Bytes and messages in application queues | Whether data is backing up at Netty's layer or the application's layer |
| Write submission rate vs. write completion rate | Whether producer outpaces consumer throughput |
| Write failure rate and `ChannelFuture` causes | Closed connections, transport failures, or pipeline errors |

Avoid using high-cardinality labels like IP addresses, connection IDs, or user IDs for unbounded metrics. You can log per-connection details under controlled logging while aggregating metrics by service group, connection class, or suitable buckets.

### Step 3: Monitor State Transition Events and Write Outcomes

`channelWritabilityChanged()` fires whenever a channel's writable state flips. Log both directions of the transition to see whether the channel recovers or flaps continuously. For writes, attach listeners to `ChannelFuture` to record errors and local-transport completion latency.

```java
channel.writeAndFlush(message).addListener(future -> {
    if (!future.isSuccess()) {
        logger.warn("Write failed on channel {}",
                channel.id(), future.cause());
    }
});
```

A completed `ChannelFuture` does not prove the peer application read or processed the message. For TCP, it reflects write progress at the local transport layer; end-to-end business confirmation requires an application-layer ACK or response.

### Step 4: Inspect the EventLoop

If multiple channels sharing an EventLoop slow down together, look for long handlers, synchronous I/O, lock contention, GC pauses, and heavy CPU tasks. Measure EventLoop task lag and correlate against when channels turned non-writable.

Never call `sync()`, `await()`, or block waiting for network operations directly on the EventLoop serving that channel. Use asynchronous listeners. If heavy CPU processing is required, offload it to an appropriately bounded executor, then dispatch results back to the EventLoop to touch the channel in order.

### Step 5: Separate Network Congestion from Queue or Memory Bugs

- If the channel turns non-writable while the peer reads slowly and write completions lag, check TCP state, peer consumption rate, and network health.
- If the channel turns writable again while application queues keep growing, the bug lies in producer logic or queue draining.
- If queues shrink while heap continues rising, inspect `ByteBuf` references, auxiliary queues, caches, and retained objects.
- If the channel loses active state or write futures fail, handle connection lifecycle and transport errors before continuing to send.
- If multiple channels on the same EventLoop are affected together, inspect EventLoop load and shared handlers first.

You can reproduce this with a controlled slow-reading peer or bandwidth throttling in a test environment. Compare producer rate, write completion rate, non-writable duration, and pending data before, during, and after inducing congestion.

## 4. Responding with Backpressure

Backpressure must propagate signals back from the congested point to the data producer. When the destination channel becomes non-writable, the producer should pause or throttle. Once the channel becomes writable again, the producer resumes. This prevents queues from growing unboundedly.

### Using `channelWritabilityChanged()` to Pause the Read Source

In a TCP proxy, you can pause auto-read on the source channel whenever the destination channel turns non-writable. Place the handler below in the destination channel's pipeline. `upstream` is the channel receiving inbound data to be forwarded to that destination channel.

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;

final class PauseUpstreamOnBackpressure extends ChannelDuplexHandler {
    private final Channel upstream;

    PauseUpstreamOnBackpressure(Channel upstream) {
        this.upstream = upstream;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        updateUpstreamRead(ctx.channel().isWritable());
        super.channelActive(ctx);
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        updateUpstreamRead(ctx.channel().isWritable());
        ctx.fireChannelWritabilityChanged();
    }

    private void updateUpstreamRead(boolean downstreamWritable) {
        upstream.eventLoop().execute(() -> {
            if (upstream.isActive()) {
                upstream.config().setAutoRead(downstreamWritable);
            }
        });
    }
}
```

When the destination channel turns non-writable, the handler sets `autoRead=false` on the source channel to curb new inbound data entering the proxy. When the destination becomes writable again, it re-enables auto-read. The update is dispatched to the source channel's EventLoop because the two channels may belong to different EventLoops. The handler still calls `ctx.fireChannelWritabilityChanged()` so downstream handlers continue observing the event.

This is a minimal example for a single proxy flow. In production applications, coordinate state with both channels' lifecycles and any other pause reasons. If another component also sets `autoRead=false`, this handler must not unconditionally re-enable reading while the other component still needs a pause. Use a shared read-state coordinator or reference-counted pause/resume reasons. When either channel closes, release queues still held at the application layer and apply the policy for closing or cancelling the peer stream.

`autoRead=false` stops automatic reading from continuously generating new data. It does not retract messages already read and dispatched into the pipeline, does not cancel manual `read()` calls, and does not empty application queues. Therefore, still bound in-flight data and data read before the pause takes effect.

If the data source is not a Netty channel, invoke the producer's pause/resume API, reduce publisher demand, or throttle fetch rates. The goal is halting further data generation at the source as early as possible.

### Bounding Application-Layer Queues

Not every producer can be paused. In those cases, the application needs queues explicitly bounded by both message count and total bytes. Bounding only item count is insufficient when individual items can be huge.

A queue policy should specify:

- Pause threshold and resume threshold to avoid rapid flapping.
- Maximum capacity in bytes and message count per connection.
- Overall service-wide budget, because many small queues still add up to large memory usage.
- Behavior when full: reject new requests, drop oldest or newest messages if business rules allow, coalesce state updates, persist durably, or disconnect fast-sending clients.
- Cleanup of every message remaining in the queue upon send failure or connection close.

Drop policies must match business semantics. Telemetry may need only the latest sample; transactional commands or durable events usually cannot be dropped and require rejection or durable persistence. Never allow a queue to grow without thresholds and full-queue behavior.

## 5. Configuring Watermarks and Flushing

You can configure watermarks individually for channels created by a bootstrap. For servers, use `childOption()` to apply to accepted client connections:

```java
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.bootstrap.ServerBootstrap;

WriteBufferWaterMark waterMark =
        new WriteBufferWaterMark(32 * 1024, 128 * 1024);

ServerBootstrap bootstrap = new ServerBootstrap()
        .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK, waterMark);
```

For a client bootstrap, configure the option on `Bootstrap` directly. Pick low smaller than high based on message sizes, concurrent connections, memory budget, and acceptable latency.

Watermarks are signaling thresholds, not hard memory caps. A single huge message can push pending bytes past the high watermark. If the producer keeps writing after seeing non-writable state, the queue keeps growing past that threshold. Raising the high watermark only delays the signal and buffers more data in memory; it never makes the peer read faster.

Flushing also needs balance. Flushing after every tiny message can raise syscall overhead and reduce batching efficiency. Yet batching too many messages before flushing raises latency and keeps more data buffered outbound. When batching, enforce limits by bytes, message count, or elapsed time while still respecting `isWritable()`.

## 6. Managing `ByteBuf` and `ChannelFuture` Under Congestion

Backpressure keeps messages alive longer in memory, so `ByteBuf` ownership must be crystal clear:

- While a `ByteBuf` sits in an application-managed queue prior to pipeline submission, the application is responsible for releasing it on eviction or queue teardown.
- Once passed to the outbound pipeline via `write()` or `writeAndFlush()`, ownership transfers to Netty's pipeline. Do not keep using or releasing that same reference as though the application still owned it.
- If sharing a buffer across multiple sites, manage `retain()` and `release()` separately for each ownership stake.
- When a channel closes or a queue is cancelled, release buffers still owned by the application queue. Never double-release buffers already handed to Netty.

Attach listeners to `ChannelFuture` to handle success or failure asynchronously. Avoid calling `sync()` or `await()` on the EventLoop. Listeners must also avoid heavy work that blocks the EventLoop.

When investigating memory leaks, enable Netty's leak detector in test environments or controlled windows. Combine its reports with application queue byte counts and heap dumps to locate where references stay retained. Leak detection catches certain reference-count bugs, yet it does not substitute for proper ownership design and bounded queues.

## 7. Testing Writable State with `EmbeddedChannel`

`EmbeddedChannel` lets you test outbound logic without opening real sockets. You can configure small watermarks, write a buffer larger than the high watermark without flushing, and assert the channel becomes non-writable. After flushing, the buffer leaves the outbound queue and the channel returns to writable.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ReferenceCountUtil;
import io.netty.buffer.Unpooled;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class WritabilityTest {
    @Test
    void pendingWriteCrossingHighWaterMarkMakesChannelUnwritable() {
        EmbeddedChannel channel = new EmbeddedChannel();
        channel.config().setWriteBufferWaterMark(
                new WriteBufferWaterMark(4, 8));

        ByteBuf payload = Unpooled.buffer(9).writeZero(9);
        channel.pipeline().write(payload);

        assertFalse(channel.isWritable());

        channel.flushOutbound();
        assertTrue(channel.isWritable());

        Object written = channel.readOutbound();
        ReferenceCountUtil.release(written);
        channel.finishAndReleaseAll();
    }
}
```

This test verifies watermark signaling and flush behavior in the pipeline. It does not simulate network latency, TCP receive windows, or a genuinely slow-reading peer. To verify end-to-end backpressure, add integration tests with real client/server sockets: deliberately throttle client reading, stream data continuously from the server, and assert the producer pauses, queues stay within limits, and streaming resumes when the client resumes reading.

## 8. Triage and Action Table

| Observation | Possibility to check | Appropriate action |
|---|---|---|
| A channel goes non-writable briefly then recovers | Data burst or temporary peer slowdown | Keep pause/resume flow and monitor congestion duration |
| A channel stays non-writable for long periods | Peer stopped reading, network congestion, or slow transport | Throttle producer, inspect peer/network, enforce timeouts/slow-client policies |
| Multiple channels on the same EventLoop slow down | EventLoop blocked or overloaded | Locate long handlers, synchronous I/O, and heavy CPU tasks |
| Channel is writable yet application queue keeps growing | Producer or queue-draining logic bug | Check resume conditions, drain rate, and queue bounds |
| Heap grows even after outbound queue shrinks | Auxiliary queues or `ByteBuf`s still retained | Check ownership, retain/release, caches, and heap dumps |
| Write future fails and channel turns inactive | Connection closed or transport failed | Halt producer, handle connection lifecycle, clean up app-owned queues |
| Channel stays always writable yet send latency is high | Watermark not hit, queue sits elsewhere, or peer processes slowly | Measure app queues, write completion, and application-layer ACK/responses |

When resolving a real incident, pinpoint where data is backing up, measure ingress versus egress rates, and wire writable signals back to the producer. Bound queues by bytes and define clear full-queue behavior. After recovery, verify queues drain, producers resume steadily, and memory returns to baseline.
