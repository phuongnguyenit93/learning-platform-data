# isWritable and the channelWritabilityChanged Event

## 1. When Asynchronous Writes Outpace the Network

Netty lets you call `Channel.write(...)` or `Channel.writeAndFlush(...)` without waiting for the operating system to finish sending all bytes. This is the foundation of non-blocking servers and clients, but it also allows an application to **generate data faster than the peer can receive it**.

For example: a server emits telemetry at 5 MiB/s per client, while a mobile client can only read 100 KiB/s. If the producer keeps creating and writing data continuously, unsent bytes accumulate across buffer layers or application queues, causing direct memory pressure, GC pressure, high latency, or even `OutOfMemoryError`.

~~~text
Business producer
   | 5 MiB/s
   v
Channel.write(...) --> outbound pending writes
                             |
                             v
                        ChannelOutboundBuffer
                             |
                     Socket/TLS/network
                             | 100 KiB/s
                             v
                         Slow client

If the producer does not throttle:
  pending data grows over time.
~~~

In the **Load Control** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module, this lesson explains **`Channel.isWritable()` and the `channelWritabilityChanged()` event** to coordinate producers, avoid blocking the `EventLoop`, and properly combine `ChannelOption.WRITE_BUFFER_WATER_MARK`, `ByteBuf` reference counting, and per-Channel backpressure.

**Goal:** understand precisely what the writable signal means, how to receive events on state changes, write a pausable/resumable producer, avoid busy loops, manage bounded queues, and test state transitions.

## 2. What Question Does isWritable() Answer?

`Channel.isWritable()` reports the Channel's **writability** status according to Netty's outbound pending-byte management and other writability flags. In typical configurations, this signal is governed by **write buffer watermarks**.

~~~java
boolean canAcceptMoreWrites = channel.isWritable();
~~~

When `false`, the application should **reduce or pause emitting further data** to that Channel, rather than continuing to pump large volumes of messages into the outbound pipeline.

When `true`, the application can continue a bounded amount of work, though it must not treat this as an unlimited license to write.

### What Does isWritable() Not Mean?

| Misconception | Accurate Meaning |
| --- | --- |
| `true` means the socket sends all bytes immediately | Only a signal of capacity to accept more writes per Netty state |
| `true` means the peer has read the data | Write completion does not prove the peer application read it |
| `true` means the server is not overloaded | Inbound, CPU, database, and other queues can still be full |
| `false` means all write calls are forbidden | Writes may still be queued, but doing so indiscriminately increases pressure |
| `false` means the TCP connection is closed | The Channel can be active while its outbound buffer is overloaded |
| `true` guarantees the next write will succeed | The connection can close/error right after the check |
| `isWritable()` applies identically across all transports | Channels/codecs/flow-control layers have different mechanisms and costs |

**Key sentence:** `isWritable()` is a **throttling signal**, not an absolute memory limiter, not an acknowledgment, and not a substitute for application quotas.

## 3. Where Does Data Go After Channel.write()?

A typical pipeline:

~~~text
Application creates ByteBuf
          |
          v
ctx.write(payload) / channel.write(payload)
          |
          v
Outbound handlers (codec, TLS, ...)
          |
          v
Netty transport outbound buffer
          |
          v
Socket send buffer / operating system
          |
          v
TCP segments / network
          |
          v
Peer kernel -> peer application
~~~

Before bytes are transmitted, they may wait in the **outbound message queue**, during encoding, in the transport buffer, and possibly in an application-built queue.

In common Netty 4.x transports, **`ChannelOutboundBuffer`** manages messages passed to the outbound transport whose writes have not yet completed. Netty uses the estimated pending size to decide when watermarks are reached.

An important note: **not every byte in the system lives inside `ChannelOutboundBuffer`**. For example:

- An `ArrayDeque<ByteBuf>` held by the application for later sending.
- Outbound data being processed by an encoder/TLS at another layer.
- Request/response objects held by business workers.
- The operating system's TCP send buffer.
- Intermediate queues in proxies, HTTP/2 stream schedulers, or storage subsystems.

Hence `isWritable()` does not automatically account for memory held outside the components participating in this signal.

### write() and flush() Are Not Synonymous

- `write(msg)` places an outbound message into the pipeline and may accumulate writes before flushing.
- `flush()` asks to push pending writes through outbound handlers/transport.
- `writeAndFlush(msg)` combines both operations.

In some cases you should **batch** several writes and flush once to reduce syscall/callback overhead. However, never hold an unbounded batch: pending bytes still consume resources and can flip `isWritable()` to false before flushing.

## 4. High and Low Watermarks: Hysteresis

Netty provides `WriteBufferWaterMark` with two thresholds:

- **High watermark:** if total outbound pending size rises past the high threshold, the Channel becomes **unwritable** per the watermark mechanism.
- **Low watermark:** when pending size drops below the low threshold, the Channel can return to **writable** if no other unwritable reason applies.

Example:

~~~java
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024));
~~~

With this configuration, low = 32 KiB and high = 64 KiB. Hysteresis creates a buffer band so state does not flicker continuously when pending bytes hover near a single value.

~~~text
Outbound pending bytes
  ^
  |               high = 64 KiB
  |     WRITE ---------> UNWRITABLE
  |           _____________
  |          /             \
  |         /               \
  |        /                 \      (pending drops)
  |-------/-------------------\------- high
  |      /                     \
  |-----/-----------------------\----- low = 32 KiB
  |    /                         \____ -> WRITABLE
  +------------------------------------------> time
~~~

The diagram illustrates **state** behavior, not the exact waveform of a real buffer. In a standard Netty implementation, the comparison is exceeding high when adding pending, and dropping below low when draining pending; avoid logic relying on exact byte counts at the boundary given overhead and other flags.

### Why Two Thresholds?

With a single 64 KiB threshold, a small write could push pending to 65 KiB (pause), one socket write could drop it to 63 KiB (resume), and the producer would cross 64 KiB again (pause) repeatedly.

The high–low band makes state transitions more stable:

~~~text
Pending 20 KiB: writable
Pending 45 KiB: writable (if not previously paused)
Pending 70 KiB: unwritable
Pending 50 KiB: still unwritable (not yet down to low)
Pending 20 KiB: writable again
~~~

If another writability flag remains false, pending dropping below low does not necessarily make `Channel.isWritable()` true.

### Watermarks Are Not a Hard Memory Cap

If high = 64 KiB and the producer creates **a single** 4 MiB `ByteBuf`, the Channel may accept that message before flipping to unwritable. Watermarks do not slice payloads down to 64 KiB and do not roll back an oversized message already handed off.

Therefore, enforce **message size**, **max bytes per tick/burst**, **queue capacity**, and a **global memory budget** in addition to watermarks.

## 5. Configuring WRITE_BUFFER_WATER_MARK in Bootstrap

For a TCP server, configure watermarks on the **child Channel** created for each accepted client:

~~~java
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 128)
    .childOption(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(32 * 1024, 64 * 1024))
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast("app", new MyProducerHandler());
        }
    });
~~~

`MyProducerHandler` is the application handler built fully in a later section.

Distinguish:

| API | Applies To |
| --- | --- |
| `ServerBootstrap.option(...)` | Listening/parent Channel |
| `ServerBootstrap.childOption(...)` | Accepted child Channel |
| `Bootstrap.option(...)` | Client Channel |
| `channel.config().setWriteBufferWaterMark(...)` | Changing a specific Channel's config at runtime |

For a TCP client:

~~~java
Bootstrap client = new Bootstrap()
    .group(eventLoopGroup)
    .channel(NioSocketChannel.class)
    .option(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(32 * 1024, 64 * 1024));
~~~

The sizes above are **lab examples**. No single high/low pair fits every workload. Video streaming, chat, and a TCP control protocol differ in message size, rate, memory capacity, and SLA.

### Do Not Set It on the Listening Channel by Mistake

If you intend to throttle outbound data per connection and only set `ServerBootstrap.option(WRITE_BUFFER_WATER_MARK, ...)`, accepted SocketChannels may not receive the setting you expect. This is a common configuration mistake when porting from a TCP client to a TCP server.

## 6. When Is channelWritabilityChanged() Called?

`channelWritabilityChanged()` is an **inbound event** in `ChannelPipeline`, fired whenever the Channel's writability state changes.

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {

    if (ctx.channel().isWritable()) {
        resumeProducer();
    } else {
        pauseProducer();
    }

    ctx.fireChannelWritabilityChanged();
}
~~~

The snippet illustrates the idea; `resumeProducer()` and `pauseProducer()` are application-provided logic.

### Event Propagation Path

~~~text
Channel writability flips (true -> false or false -> true)
       |
       v
Pipeline HEAD
       |
       v
Handler A: channelWritabilityChanged()
       | ctx.fireChannelWritabilityChanged()
       v
Handler B: channelWritabilityChanged()
       | ctx.fireChannelWritabilityChanged()
       v
Business producer
       |
       v
Pipeline TAIL
~~~

This is an **inbound event** traveling from HEAD toward TAIL. Do not confuse it with outbound `write()` traveling in reverse from TAIL toward HEAD.

If a handler overrides the callback without calling `ctx.fireChannelWritabilityChanged()`, subsequent handlers will no longer receive the event. You may intentionally consume the event when a single handler holds exclusive responsibility, but make that an explicit choice and avoid hiding state changes from the layer responsible for throttling.

### Events Do Not Fire on Every Write

The callback fires only when **writability state transitions**, not every time pending bytes rise or fall. If a Channel is already unwritable and receives 100 more writes, there is no reason to emit 100 identical state events.

Therefore, a producer must check `isWritable()` at startup or resume as well; never wait solely for an event before starting initial work.

### Where Does the Callback Run?

In standard Netty setups, channel pipeline callbacks execute on the Channel's `EventLoop` (or an executor assigned to the handler). Inside that callback:

- Update producer state very quickly.
- Do not call `Thread.sleep()`.
- Do not busy-loop waiting for `isWritable()` to turn true.
- Do not call `future.sync()` or `await()`.
- Do not run heavy JSON/database/file processing.
- Do not create a huge queue before returning control to the EventLoop.

## 7. Companion APIs: bytesBeforeUnwritable and bytesBeforeWritable

Netty also offers:

~~~java
long beforeUnwritable = channel.bytesBeforeUnwritable();
long beforeWritable = channel.bytesBeforeWritable();
~~~

API-level semantics:

- `bytesBeforeUnwritable()`: approximate pending bytes that can still be added before the Channel becomes unwritable under current state. Most meaningful while the Channel is writable.
- `bytesBeforeWritable()`: approximate pending bytes that must be drained before the Channel can become writable again. Most meaningful while the Channel is unwritable.

They reflect instantaneous state and Netty's rules, **not a guaranteed reservation/permit**. Values can change after a write, flush, callback, or due to user-defined writability flags.

### Question: Can We Send Exactly beforeUnwritable Bytes?

Do not treat `bytesBeforeUnwritable()` as an absolute hard limit. When writing an object, Netty may include per-pending-message overhead, and an outbound encoder may produce multiple messages/buffers. Another producer on the same Channel may also send data.

A controlled usage pattern:

~~~java
if (channel.isActive() && channel.isWritable()) {
    long margin = channel.bytesBeforeUnwritable();

    // Use margin only for approximate throttling decisions.
    // Business maxChunkBytes and maxBurstBytes remain mandatory.
    int nextChunk = chooseBoundedChunkSize(margin);
    if (nextChunk > 0) {
        writeOneChunk(nextChunk);
    }
}
~~~

`chooseBoundedChunkSize` and `writeOneChunk` are application logic, not Netty functions. In practice, many systems prefer **fixed small chunks + re-checking the signal after finite work** instead of trying to calculate exact pending bytes.

### isWritable Can Be False for Reasons Other Than Watermarks

Some transports/handlers use user-defined writability flags to coordinate flow control. In those cases, looking only at pending bytes or `bytesBeforeWritable()` will not fully explain the reason. Never use internal APIs to clear another component's writability flag just to “force a send.”

## 8. Choosing a Proper Producer Policy: Pause, Resume, Bounded Work

A safe producer must:

1. **Not allocate new payloads while the Channel is unwritable**, except for separately designed, bounded control traffic.
2. Emit only a small, bounded amount per run, then yield the EventLoop.
3. Rely on `channelWritabilityChanged()` to resume once writable again.
4. On Channel close, cancel timers, stop the producer, and fail pending business tasks.
5. Never retain pre-built messages unboundedly in a queue while the peer is slow.
6. Have an explicit overload policy: drop, coalesce, reject, disconnect, or bounded backlog.
7. Use `ChannelFutureListener` to handle asynchronous write failures.
8. Respect ownership contracts: after writing, the outbound pipeline owns the `ByteBuf`.

~~~text
PRODUCING (writable)
       |
       +-- send one bounded chunk
       +-- schedule next finite tick
       |
       v
  isWritable() == false?
       |
       +-- yes --> PAUSED (stop generating payloads)
       |              |
       |         channelWritabilityChanged()
       |              |
       |         isWritable() == true
       |              |
       |              v
       |           PRODUCING
       |
       +-- no --> continue per pacing/quota

At any point: channelInactive -> STOPPED + cleanup.
~~~

The next section implements a complete TCP handler following this state machine. It intentionally uses a **no-backlog producer**: when the peer is slow, new data is not generated rather than pushed into an unbounded queue.

## 9. Complete Example: PacedSendHandler with Auto Pause/Resume

The example below builds a TCP producer for Netty 4.x. Each tick allocates a 1 KiB `ByteBuf` and sends it to the peer. If the Channel becomes unwritable, the handler **stops scheduling further sends**. When `channelWritabilityChanged()` reports writable again, the handler resumes with a new tick.

This is a **test-data generator**: the payload consists of zero bytes and TCP is a byte stream without business framing. For a real protocol, replace `writeZero` with the appropriate encoder/protocol while keeping the quota discipline.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class PacedSendHandler
        extends ChannelInboundHandlerAdapter {

    private static final int CHUNK_BYTES = 1024;
    private static final long INTERVAL_MILLIS = 10;

    // Create a separate instance per Channel.
    // These fields are accessed on the Channel's EventLoop.
    private ScheduledFuture<?> scheduledTick;
    private boolean stopped;

    @Override
    public void channelActive(ChannelHandlerContext ctx)
            throws Exception {

        stopped = false;
        scheduleNext(ctx, 0);
        ctx.fireChannelActive();
    }

    private void scheduleNext(
            ChannelHandlerContext ctx, long delayMillis) {

        if (stopped ||
                scheduledTick != null ||
                !ctx.channel().isActive() ||
                !ctx.channel().isWritable()) {
            return;
        }

        scheduledTick = ctx.executor().schedule(() -> {
            scheduledTick = null;

            if (stopped ||
                    !ctx.channel().isActive() ||
                    !ctx.channel().isWritable()) {
                return;
            }

            ByteBuf content = ctx.alloc().buffer(CHUNK_BYTES);
            content.writeZero(CHUNK_BYTES);

            // After writeAndFlush, the outbound pipeline owns content.
            ctx.writeAndFlush(content)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

            // Schedule exactly one next tick; no while(true).
            scheduleNext(ctx, INTERVAL_MILLIS);

        }, delayMillis, TimeUnit.MILLISECONDS);
    }

    private void cancelTick() {
        ScheduledFuture<?> previous = scheduledTick;
        scheduledTick = null;

        if (previous != null) {
            previous.cancel(false);
        }
    }

    @Override
    public void channelWritabilityChanged(
            ChannelHandlerContext ctx) throws Exception {

        if (!ctx.channel().isWritable()) {
            // Out of capacity: stop generating new data.
            cancelTick();
        } else {
            // Resume once the buffer can accept writes again.
            scheduleNext(ctx, 0);
        }

        // Propagate event to downstream handlers.
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelRead(
            ChannelHandlerContext ctx, Object msg) {
        // Demo sender does not use inbound data.
        // Took ownership without forwarding -> release.
        ReferenceCountUtil.release(msg);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {

        stopped = true;
        cancelTick();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx)
            throws Exception {

        stopped = true;
        cancelTick();
        super.handlerRemoved(ctx);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {

        stopped = true;
        cancelTick();
        ctx.close();
    }
}
~~~

### Why Doesn't the Handler Keep a Queue<ByteBuf>?

The producer only allocates a new chunk when the Channel is writable and the tick fires. When the peer is slow, the producer **does not generate data**, so there is no backlog to store in memory. This fits data that can be downsampled, generated on demand, or have intermediate states skipped.

If the data consists of mandatory transaction events, you cannot arbitrarily drop them; you need a bounded queue, upstream backpressure, persistence, or a rejection policy. A later section presents those options.

### Why Not Write while(channel.isWritable())?

Even while `isWritable()` is true, emitting thousands of messages in one callback holds the EventLoop too long. The producer can burn CPU encoding/allocating before Netty updates state, delaying other Channels on the same EventLoop.

In the example, **each tick emits at most one chunk**. You can emit a bounded batch when throughput requires it, provided you cap bytes/messages/time and re-check writability after small increments of work.

### Events Can Fire Synchronously During Write

When `writeAndFlush(content)` changes pending bytes, Netty may emit a writability event synchronously during processing. Because `scheduledTick` was cleared to null at the start of the tick, `scheduleNext()` and `cancelTick()` branches do not spawn parallel timers under normal single-EventLoop execution.

If you switch to multithreading or multiple producers, the state machine must be serialized onto the EventLoop or managed by a coordinator with a clear concurrency contract.

### Two Things to Remember About the Sample Code

1. It emits **raw TCP bytes**, not a protocol allowing the peer to delimit individual chunks. `CHUNK_BYTES = 1024` is the emission per tick; TCP may still coalesce or split reads.
2. This is a continuous sender demo while the Channel is active. Production needs admission policies, business intent, authentication/TLS where appropriate, and a cap on total accepted Channels.

## 10. ServerBootstrap: Enabling Watermarks for Each Accepted Channel

The code below wires the handler from Section 9 into a runnable TCP server given an appropriate Netty 4.1.x dependency.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class WatermarkDemoServer {

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(
                        32 * 1024, 64 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            "paced-producer",
                            new PacedSendHandler());
                    }
                });

            Channel server = bootstrap.bind(9000)
                .sync().channel();

            System.out.println("Listening on TCP 9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### How to Observe the Example

A TCP client can connect, read slowly, and temporarily pause reading to create outbound pressure. However, the demo emits 1 KiB every 10 ms (~100 KiB/s), so on loopback or a fast network it may not hit the high watermark. That is normal behavior.

To run a controlled load test, you can:

- Use a test client that intentionally **stops reading** for a short period.
- Lower watermarks in a test environment or increase the emission rate within bounds.
- Observe the number of `writable → unwritable → writable` transitions.
- Inspect direct memory, pending bytes, and EventLoop latency.
- End the test by deadline and close sockets.

Never crank up send rates uncontrollably in production just to “force” events to occur.

### Why Does closeFuture.sync() Not Contradict the Non-Blocking Rule?

`main()` is a lifecycle management thread, not an I/O EventLoop. Blocking while waiting for the server to close on that thread is a standard pattern. Conversely, never call `sync()`/`await()` inside `channelActive()`, `channelWritabilityChanged()`, or write future callbacks.

## 11. Application Flow Control: Do Not Create Unbounded Queues

Not every producer can skip generating data. For chat, billing, CDC, or outbound RPC replies, data may already exist before the Channel becomes temporarily unwritable.

A practical architecture:

~~~text
Upstream event source
         |
         v
Admission / bounded queue
         |       |
         |       +-- overflow -> reject / drop / persist / retry policy
         v
Per-channel send scheduler
         |
         +-- channel.isWritable()?
                 |
                 +-- false -> pause, keep backlog under quota
                 |
                 +-- true  -> drain bounded count of messages/bytes
                                  |
                                  v
                              Channel.write(...)
                                  |
                                flush()
~~~

### Invariants to Enforce

- Both `maxQueuedMessages` and `maxQueuedBytes` are set simultaneously.
- A rejected/cancelled message is not retained indefinitely.
- If a queue stores `ByteBuf`/`ByteBufHolder`, the queue has clear release ownership.
- When the Channel becomes writable again, drain only a **bounded burst**; avoid monopolizing the EventLoop.
- When the Channel closes, fail or hand off unsent tasks per policy, and release queue-owned buffers.
- Do not run blocking user callbacks inside `channelWritabilityChanged()`.
- If upstream cannot pause, you need load shedding, a durable queue, or controlled disconnects.

### Backlog Control Pseudocode

~~~text
onOffer(message):
    if closing:
        rejectOrRelease(message)
        return
    if queuedBytes + messageSize > maxQueuedBytes:
        rejectOrRelease(message)
        return
    enqueueOwnedMessage(message)
    if channel.isWritable:
        scheduleDrain()

onChannelWritabilityChanged():
    if channel.isWritable:
        scheduleDrain()
    else:
        pauseDrain()
    propagateEvent()

drain():
    sentBytes = 0
    while channel.isWritable AND queue not empty:
        if sentBytes >= maxBurstBytes:
            scheduleLaterDrain()
            break

        message = dequeue()         // queue relinquishes ownership
        channel.write(message)      // outbound pipeline owns message
        sentBytes += messageSize

    channel.flush()

onChannelInactive():
    for message in queue:
        releaseOwnedMessage(message)
    failPendingApplicationFutures()
    cancelDrainTimer()
~~~

This is **pseudocode**, not Java API. Subtle point: with pre-existing data, pausing only means **stopping moving additional items from the application queue into the outbound buffer**; it does not automatically push already-written messages back to the producer.

### Avoiding Unbounded Drain Loops

The pseudocode uses `while`, bounded by `maxBurstBytes`. When translating to Java, also add a max message count and max processing time per run; do not let thousands of 0-byte messages slip past the byte budget and block the EventLoop.

## 12. Batching: Multiple Writes, One Flush

Calling `writeAndFlush()` on every tiny message can create significant overhead. For high-throughput data streams, you can batch several writes then flush once:

~~~java
int sentBytes = 0;
int sentMessages = 0;

while (channel.isActive() &&
        channel.isWritable() &&
        sentBytes < MAX_BURST_BYTES &&
        sentMessages < MAX_BURST_MESSAGES &&
        !pendingQueue.isEmpty()) {

    OutboundMessage next = pendingQueue.poll();

    // Queue relinquishes ownership; encoder/pipeline receives the object.
    channel.write(next.message());

    sentBytes += next.estimatedBytes();
    sentMessages++;
}

channel.flush();
~~~

This snippet belongs to a class defining `MAX_BURST_BYTES`, `MAX_BURST_MESSAGES`, `pendingQueue`, and `OutboundMessage` in the application. Add try/finally/rejection cleanup according to ownership in a real implementation.

### Limits of Batching

- Do not hold flush “until 1 MiB accumulates” when traffic is sparse; set a flush deadline.
- Do not create an unbounded queue to boost throughput.
- Do not use `ChannelFuture.sync()` waiting per write on the EventLoop.
- Do not assume `flush()` is a peer ACK; it merely pushes pipeline/transport writes.
- Do not use batching as an excuse to ignore `isWritable()` and per-message byte limits.

### Can Control Bytes Be Sent While the Channel Is Unwritable?

In some protocols, close/error/heartbeat/control messages still need a chance to traverse the pipeline while large data is pending. However, Netty watermarks do not automatically prioritize messages. If you want prioritization, design queue policies and limits for control traffic; writing unboundedly “because it's control” can still cause memory exhaustion.

## 13. Observability Metrics: Writability Is Not Exact Stuck Bytes

Watermarks rely on **outbound pending size accounting**, which can include per-message overhead and Netty estimates. It is not the total byte count across the entire socket/send path.

For example, if you enqueue 1,000 tiny `ByteBuf` instances, total pending size can be much larger than `1,000 × readableBytes` due to overhead. If an encoder turns one large object into multiple buffers, the pending count may shift during encoding/writing.

Therefore:

- Never write an assertion like “64,000 payload bytes → `isWritable()` must be false at byte 64,001.”
- Use high/low thresholds with adequate spacing and sizing matched to message sizes.
- Test state transitions using a write large enough to clearly cross high.
- If you need exact business byte quotas, maintain a separate counter with an explicit byte definition and release it with the lifecycle.

### Interaction with the Socket Send Buffer

The kernel socket send buffer is managed by the OS. A Channel may be writable according to Netty while the socket temporarily cannot flush all bytes; subsequent writes are handled asynchronously by the transport.

Conversely, the kernel buffer might have free space while a user-defined writability flag keeps `Channel.isWritable()` false.

`ChannelOption.SO_SNDBUF`, `WRITE_BUFFER_WATER_MARK`, and application queue bytes are **three distinct settings**; increasing one does not automatically scale all three safely.

## 14. ByteBuf Ownership When the Producer Is Paused

Backpressure does not change reference-counting rules.

### Allocate and Write Immediately

~~~java
ByteBuf bytes = ctx.alloc().buffer(1024);
bytes.writeZero(1024);

ctx.writeAndFlush(bytes);

// Do not call bytes.release() here:
// the outbound pipeline has taken ownership.
~~~

### Allocate Then Decide Not to Write

~~~java
ByteBuf bytes = ctx.alloc().buffer(1024);
bytes.writeZero(1024);

if (!ctx.channel().isActive() ||
        !ctx.channel().isWritable()) {

    bytes.release(); // Application has not handed off the message.
    return;
}

ctx.writeAndFlush(bytes); // Hand over ownership.
~~~

Even better is **checking the Channel before allocating**, as in `PacedSendHandler`. However, state can still change after the check, so all write failures must still be handled via Future/close policies.

### Allocate Then Store in a Queue

If a bounded queue holds a `ByteBuf` while the Channel is unwritable, **the queue owns that reference** until:

- The queue dequeues and passes it to `channel.write(...)`.
- The message is rejected/cancelled/expired → the queue releases it.
- The Channel closes / handler is removed → the queue cleans up all un-handed-over references.

Never place a `ByteBuf` into a queue while letting a `SimpleChannelInboundHandler` auto-release it at the end of the callback without retaining or copying. Also, `duplicate()` or `slice()` does not create an independent reference; use `retainedDuplicate()`, `retainedSlice()`, or `copy()` when retaining past the callback.

### An Unwritable Event Does Not Mean Releasing Outbound Bytes

Messages already passed to `channel.write()` belong to the outbound pipeline. The application **must not** manually release them just because it receives `isWritable() == false`; that causes double-release/use-after-release. The application only cleans up references still owned by its own queues/callbacks.

## 15. Inbound and Outbound Backpressure Are Two Different Problems

`isWritable()` primarily helps throttle **outbound**: data the application wants to send out of a Channel. For **inbound**, the application may need to reduce how much data the Channel reads in when it cannot keep up with processing.

In Netty, a related mechanism is:

~~~java
channel.config().setAutoRead(false); // Pause automatic reads.
channel.config().setAutoRead(true);  // Allow automatic reads to resume.
~~~

These two calls update the setting corresponding to `ChannelOption.AUTO_READ` on the Channel. However, **do not** default to “whenever outbound is unwritable, always `setAutoRead(false)`” on every server:

- Inbound may carry ACKs/heartbeats/commands needed to relieve pressure.
- `setAutoRead(false)` affects inbound transport reading; it does not clear queued outbound writes.
- Codecs may already hold partial inbound `ByteBuf`/HTTP bodies.
- Without a resume path, the Channel can hang indefinitely.
- Another handler may be pausing reads for quota or authorization; blindly re-enabling breaks that policy.
- Bytes already read or awaiting dispatch can still reach handlers after `setAutoRead(false)`.

### Reasonable Example: TCP Proxy Relay Between Two Channels

A TCP proxy has an upstream Channel (reading from the client) and a downstream Channel (sending to the backend). If downstream is unwritable, the proxy should pause reading **upstream** so it does not build unbounded data to forward:

~~~text
Client
   |
   v
Upstream Channel --read ByteBuf--> RelayHandler
                                      |
                                      v
                               Downstream Channel
                                      |
                                 isWritable?
                                /           \
                              true          false
                               |               |
                         continue reading  pause upstream reads
                                               |
                                  downstream becomes writable again
                                               |
                                          resume upstream
~~~

A callback sketch on the **downstream Channel**:

~~~java
@Override
public void channelWritabilityChanged(
        ChannelHandlerContext ctx) throws Exception {

    boolean downstreamWritable =
        ctx.channel().isActive() && ctx.channel().isWritable();

    // upstream may be on a different EventLoop.
    upstream.eventLoop().execute(() -> {
        if (!upstream.isActive()) {
            return;
        }

        // Only resume when all other conditions are also satisfied.
        boolean allowRead =
            downstreamWritable && applicationAllowsRead();

        upstream.config().setAutoRead(allowRead);
    });

    ctx.fireChannelWritabilityChanged();
}
~~~

This is an **illustrative method snippet**, not a complete relay class. `upstream` and `applicationAllowsRead()` are application-managed state; state updates must be synchronized onto upstream's EventLoop, queues/cancellations must be handled, and no other handler should toggle `AUTO_READ` inconsistently.

### Ownership During Relay

If the relay receives a `ByteBuf` and hands it over via `downstream.writeAndFlush(msg)`, the downstream outbound pipeline owns that reference. The relay does not release it again. If downstream has already closed and the message is dropped **before handoff**, the relay must call `ReferenceCountUtil.release(msg)`.

Even when inbound reads are paused, data may still arrive while the pause takes effect; bound pending transfers/buffers or close/reject per policy.

## 16. Protocol Layers Above TCP

Backpressure must be applied at the right boundary. `Channel.isWritable()` is very useful, but does not replace all flow-control mechanisms of higher-level protocols.

### TLS with SslHandler

~~~text
Business bytes
      |
      v
Application encoder
      |
      v
SslHandler (TLS records / encryption)
      |
      v
TCP outbound transport
~~~

TLS adds overhead, buffers, and handshake state. A 16 KiB app payload does not necessarily yield exactly 16 KiB of pending transport bytes. While the TLS connection has not finished handshaking, do not treat `isWritable() == true` as proof that sending secret data is safe. Wait for `SslHandler.handshakeFuture()` and proper authentication/authorization.

Additionally, a `ChannelFuture` reporting write success does not mean the peer has processed a request or persisted data to storage.

### HTTP/1.1 Streaming

A server returning a 100 MiB response should not build a 100 MiB `FullHttpResponse` and call `writeAndFlush` once just because the Channel is writable. Stream using `HttpContent` chunks with a max chunk size, write buffer watermarks, and a producer resume policy.

If using `ChunkedWriteHandler`/`ChunkedInput`, understand how the handler writes and resumes in your Netty version, and do not attach additional unbounded parallel producers.

### HTTP/2 Multiplexing

HTTP/2 has flow-control windows per **stream** and per **connection**. A writable parent TCP Channel does not prove every HTTP/2 stream has room in its flow-control window. If using `Http2MultiplexHandler` and child stream Channels, check the writability of the **Channel where stream data is written** and relevant flow-control signals; do not infer solely from the parent SocketChannel.

~~~text
Multiple HTTP/2 streams
  stream A -----\
  stream B ------> HTTP/2 connection flow control
  stream C -----/                |
                              TCP Channel outbound buffer
                                     |
                                  Network
~~~

Similarly, a non-writable stream can result from stream scheduling/window limits, not just TCP high watermarks. User-defined writability flags can make a Channel false without `bytesBeforeWritable()` fully explaining why.

### Long-Lived WebSockets

With WebSockets, the server can generate `TextWebSocketFrame`/`BinaryWebSocketFrame` very quickly. Use `isWritable()` to pause outbound producers or apply a slow-client policy. Also add:

- Max frame/message size, fragmentation policy, and compression limits.
- Per-Channel queued-message quota.
- RFC-compliant Ping/Pong/close behavior.
- Rate limits and deadlines.
- App-level ACK if message processing guarantees are required.

Do not treat watermarks as quotas for inbound WebSocket fragments; the two data directions are distinct.

### UDP and DatagramChannel

UDP does not provide a TCP-style reliable byte stream. Although a Netty Channel exposes transport writability signals, it does not provide reliable TCP-like acknowledgment throttling or a flow-controlled stream. When sending UDP datagrams, the application still needs rate limiting, queue budgets, loss handling, and retry/ACK policies if the application protocol requires them.

## 17. Relationship Between Writability Events and Write Futures

A producer often needs both **aggregate signals** and **per-write outcomes**:

| Component | Question Answered |
| --- | --- |
| `channel.isWritable()` | Should we generate more outbound load right now? |
| `channelWritabilityChanged()` | When should the producer adjust due to a state change? |
| `ChannelFuture` of `write()` | Did an individual write operation succeed or fail? |
| `Channel.closeFuture()` | Has the Channel closed? |
| Application ACK/response | Did the peer complete business processing? |

Write failure handling example:

~~~java
ctx.writeAndFlush(payload).addListener(
    (ChannelFutureListener) future -> {
        if (!future.isSuccess()) {
            recordWriteFailure(future.cause());
            ctx.close();
        }
    });
~~~

`recordWriteFailure(...)` is a non-blocking metrics/logging function provided by the application. If `payload` was already handed over to Netty, do not release it again in this listener.

### Write Futures Can Complete While the Socket Has Not Been Read by the Peer

For example, the kernel accepts bytes from Netty while the peer application has not read yet or fails afterward. Future success is not an **end-to-end delivery guarantee**.

If business semantics require “order recorded” or “event received,” you need explicit responses/ACKs, timeouts, idempotency, and replay/retry policies.

### Avoid Attaching Heavy Listeners Everywhere

Every write future runs its callback on the associated executor, usually the EventLoop. If a handler writes 1 million messages and attaches listeners doing JSON/logging/blocking I/O, the EventLoop can stall even while `isWritable()` throttles the outbound buffer. Aggregate metrics or offload heavy work instead.

## 18. EmbeddedChannel: Testing writable → unwritable → writable

A more deterministic test than “waiting for a slow client” uses `EmbeddedChannel` and **holds an unflushed write**. When outbound pending bytes exceed the high watermark, the Channel transitions to unwritable. Once flush is processed, pending bytes drop and the Channel returns to writable.

### Socket-Free Java Test

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.embedded.EmbeddedChannel;

import java.util.ArrayList;
import java.util.List;

public final class WritabilityTransitionEmbeddedTest {

    private static final class Probe
            extends ChannelInboundHandlerAdapter {

        final List<Boolean> changes = new ArrayList<>();

        @Override
        public void channelWritabilityChanged(
                ChannelHandlerContext ctx) throws Exception {

            changes.add(ctx.channel().isWritable());

            // Do not swallow the event; let downstream handlers see it.
            ctx.fireChannelWritabilityChanged();
        }
    }

    private static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Probe probe = new Probe();
        EmbeddedChannel channel = new EmbeddedChannel(probe);

        channel.config().setWriteBufferWaterMark(
            new WriteBufferWaterMark(256, 512));

        try {
            check(channel.isWritable(), "Initially writable");

            ByteBuf big = Unpooled.buffer(4096);
            big.writeZero(4096);

            // write WITHOUT flush: pending bytes are retained.
            channel.write(big);
            channel.runPendingTasks();

            check(!channel.isWritable(),
                "Expected unwritable after pending > high");
            check(probe.changes.contains(Boolean.FALSE),
                "Expected writability-changed(false) event");

            // EmbeddedChannel processes the outbound queue on flush.
            channel.flush();
            channel.runPendingTasks();

            check(channel.isWritable(),
                "Expected writable after pending drained");
            check(probe.changes.contains(Boolean.TRUE),
                "Expected writability-changed(true) event");

            // Test owns outbound bytes after readOutbound.
            Object sent;
            int buffers = 0;

            while ((sent = channel.readOutbound()) != null) {
                check(sent instanceof ByteBuf,
                    "Expected outbound ByteBuf");

                ByteBuf bytes = (ByteBuf) sent;
                try {
                    check(bytes.readableBytes() > 0,
                        "Empty outbound buffer");
                    buffers++;
                } finally {
                    bytes.release();
                }
            }

            check(buffers > 0, "Expected encoded output");
        } finally {
            channel.finishAndReleaseAll();
        }

        System.out.println(
            "PASS: writable -> unwritable -> writable");
    }
}
~~~

### What This Test Actually Proves

- Watermarks 256/512 cause an unflushed 4 KiB pending message to clearly exceed high.
- `Channel.isWritable()` transitions to false and the callback fires.
- Flushing on `EmbeddedChannel` processes pending outbound writes.
- `Channel.isWritable()` returns to true and the callback fires again.
- The test cleans up outbound `ByteBuf` instances after `readOutbound()`.

**Note:** This test relies on Netty 4.x `EmbeddedChannel` behavior when `write()` is called without `flush()`. Using only `writeOutbound(...)` (which may flush inside the helper) and checking afterward may miss the intermediate unwritable state because pending bytes are drained too quickly.

The test does not prove that a real TCP peer is congested or handles backpressure under load; separate integration/load tests are required.

### Do Not Assert Exact Pending Bytes from ByteBuf Payload

Netty may add overhead per pending message; the test intentionally sends 4 KiB against a 512-byte high watermark instead of counting exact boundary bytes. What matters is testing the **state transition** and callbacks, rather than assuming internal accounting stays identical across versions.

## 19. Other Boundary Tests Needed

The unit test in Section 18 is a starting point. To ensure the application reacts properly under overload, test the **producer state machine** and **queue lifecycle**, not just the flag.

| Case | Expectation |
| --- | --- |
| Channel initially writable | Producer emits at most one bounded tick as designed |
| Pending outbound exceeds high | `isWritable() == false`; producer stops generating data |
| Pending drops but stays above low | Does not resume merely because it dropped below high |
| Pending drops below low | Writable event returns; producer resumes |
| Event received by one handler | Downstream handler still receives it if propagated |
| Two consecutive writability callbacks | Does not spawn two parallel timers/worker loops |
| Channel inactive while timer scheduled | Timer is cancelled; no writes after close |
| Handler removed mid-callback | Cleanup does not leave the source running |
| Write future fails | Appropriate logs/metrics and close/retry policy |
| Channel writable but business queue full | Admission still rejects/throttles |
| Queue holds ByteBuf then Channel closes | Release all retained/owned un-handed-over ByteBufs |
| Queue holds already-written message | Do not double-release handed-over references |
| Client stops reading on real TCP | Pending app queue/direct memory does not grow unboundedly |
| Multiple slow connections | Global capacity/lifetime/rate policies stay in effect |
| HTTP/2 single stream congested | Do not equate child stream with parent TCP Channel |
| TLS handshake incomplete | Do not send secret data just because Channel is writable |
| AUTO_READ paused by another policy | Writability event does not re-enable reads violating that policy |

### Testing Hysteresis, Not Just a Single Flip

An advanced test can set low = 1 KiB, high = 4 KiB, then issue unflushed writes large enough to cross high. Next, step-control flushing/draining. Ensure the Channel does not oscillate abnormally while pending stays within the high–low band.

When testing Netty internals, avoid hardcoding exact pending byte counts if your version adds accounting overhead. With `EmbeddedChannel`, flush typically drains immediately, so detailed hysteresis tests may require a transport/test harness controlling partial writes rather than just `EmbeddedChannel.writeOutbound`.

### Testing Fairness Across Multiple Producers

If one Channel has multiple write sources:

- Producer A pauses on `isWritable`.
- Producer B keeps writing without bounds.
- The outcome can still be OOM or a permanently unwritable Channel.

Throttling must apply to **all outbound producers** or flow through a single shared outbound scheduler per Channel. Do not consider fixing one handler enough if another handler keeps pumping unboundedly.

## 20. Real-World Experiment with a Slow Consumer

Watermarks are best observed under a real slow-reading peer. A controlled experiment:

1. Run a TCP server with watermarks and metrics in a test environment.
2. Connect an authorized test client.
3. Have the client read steadily for a few seconds.
4. Temporarily have the client stop reading **without** closing the socket.
5. Observe `isWritable()` turn false once outbound pending exceeds high.
6. Verify the producer's payload generation rate/queue size drops or stops.
7. Have the client resume reading.
8. Observe the writable event return and the producer resume.
9. Verify pending memory drops and write futures/requests complete.
10. Close both ends and verify timers, retained buffers, and queues are cleaned up.

If loopback is too fast to build pressure, use a test-environment proxy/network emulator to cap bandwidth/RTT or a client with a constrained receive buffer. Do not infer production behavior from a near-zero-latency loopback test.

### Measurements to Capture

| Metric | Purpose |
| --- | --- |
| Writability transitions false/true | Are high/low actually being hit? |
| Total time Channel is unwritable | How long are clients slow? |
| App pending queue bytes/messages | Is backlog accumulating outside Netty buffers? |
| Bytes scheduled/sent per Channel | Did the producer actually slow down? |
| Write future latency/errors | How delayed or failed are writes? |
| Active Channel count | How many clients are generating load concurrently? |
| EventLoop lag | Are producers/handlers blocking the EventLoop? |
| Allocated direct/heap memory | Allocator pressure across the process |
| Dropped/coalesced/rejected messages | Are overload policies enforced? |
| Client disconnects/idle timeouts | Are slow consumers closed per policy? |

Do not put unbounded-cardinality payloads or tenant IDs into metric labels. Log controlled channel IDs or correlation IDs for incident investigation instead.

### Direct Memory Not Dropping Immediately After Release Is Not Always a Leak

Netty's pooled allocator may retain memory for reuse. Diagnosing leaks must rely on ownership/refcount, pending queue growth, the leak detector, and sustained runtime observation—not a single RSS/direct memory snapshot.

## 21. Backpressure, Rate Limiting, and Load Shedding: Three Distinct Defenses

**Backpressure** is the reaction when downstream currently lacks capacity to accept more data.

**Rate limiting** proactively caps rate, e.g. at most 100 messages/s, even while the Channel stays writable.

**Load shedding** actively rejects/drops load when the system exceeds capacity, e.g. too many connections or near-full worker queues.

| Protection | Signal | Example Action |
| --- | --- | --- |
| Outbound backpressure | `!channel.isWritable()` | Pause producer, stop draining backlog |
| Rate limit | Bytes/s or messages/s over quota | Delay/reject/coalesce messages |
| Queue admission | App queued bytes exceed cap | Reject/dead-letter/persist |
| Backend overload | Executor/database saturated | Shed load, return error, reduce concurrency |
| Global memory budget | Pending buffers across Channels too high | Cap connections/in-flight |
| Read-side backpressure | Consumer cannot keep up inbound | Bounded queue, coordinate `AUTO_READ` |

### Capacity Example by Connection Count

Suppose you have 10,000 client Channels and each sets a high watermark of **64 KiB**. Just multiplying 10,000 × 64 KiB equals roughly **625 MiB**. Yet watermarks are **not a hard cap**, so actual memory can be higher due to oversized messages, overhead, TLS, OS buffers, and application queues.

Thus a watermark that looks small per Channel can create huge aggregate pressure as client count scales. Calculate a **global budget** and measure under real workloads.

### Choosing Overflow Policies by Data Type

| Data | When Queue Is Full |
| --- | --- |
| Live telemetry | Can sample/drop/coalesce |
| Presence/typing | Keep latest state |
| Best-effort notifications | Drop with metrics |
| Mandatory transaction events | Durable queue or reject upstream |
| RPC responses | Fail/timeout request or close connection per policy |
| Audit/security events | Do not drop silently; use storage/channel with explicit capacity |

A transaction response must not simply be dropped just because the producer sees `isWritable() == false`. Throttling may mean slowing request intake, returning an overload error, or closing the connection when unable to serve, depending on SLA.

## 22. Common Mistakes with isWritable and writabilityChanged

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checking `isWritable()` only once at connect | Fails to react when pressure changes | Check every bounded tick and event callback |
| Waiting solely for the first writable event | No event fires if initially writable | Start producer on `channelActive`/READY |
| Forgetting `ctx.fireChannelWritabilityChanged()` | Downstream handlers miss the event | Propagate unless intentionally consuming |
| Using `while(!channel.isWritable()) {}` | Busy-spins the EventLoop | Pause and wait for callback |
| Using `Thread.sleep()` to wait for writable | Blocks all Channels sharing the EventLoop | Schedule async, return from callback |
| Calling `writeAndFlush()` unboundedly when false | Buffers/direct memory keep growing | Stop generating/draining, apply quotas |
| Thinking `isWritable() == true` means peer ACKed | Broken retry/commit logic | Separate application ACK/response |
| Thinking high watermark is a hard memory cap | One huge message still blows past cap | Max frame/message/burst/queue bytes |
| High and low equal or too close | State oscillates rapidly | Choose workload-appropriate hysteresis |
| Using exact `readableBytes` to measure internal pending | Brittle assertions due to overhead/codec | Test transitions, track private quotas |
| Setting `option(...)` on parent instead of `childOption(...)` | Accepted Channels miss intended config | Configure `childOption` |
| Setting watermarks too large for tens of thousands of peers | Excessive aggregate pending memory | Global memory budget and tuning |
| Setting `AUTO_READ=false` and forgetting to re-enable | Connection stalls forever | Explicit resume policy and tests |
| Setting `AUTO_READ=true` ignoring other policies | Bypasses auth/quota/inbound protection | Coordinate read conditions |
| Each handler holds its own unbounded queue | Memory grows despite false transport | Shared bounded scheduler/admission |
| Using `duplicate()` for async-stored buffers | Use-after-release | `copy`/`retainedDuplicate` |
| Releasing ByteBuf after `writeAndFlush` | Double release | Outbound pipeline owns it |
| Not cleaning queued ByteBufs on Channel close | Memory leak | Owner/lifecycle cleanup |
| Calling blocking backend in event callback | EventLoop lag | Async worker/DTO, bounded queue |
| Ignoring write future failures | Silently lost messages | Listener + error policy |
| Treating parent HTTP/2 writable as all streams writable | Ignores stream flow control | Check per-stream/connection signals |
| Measuring `EmbeddedChannel.writeOutbound` and always seeing true | Flushes too fast, misses state | Use unflushed writes or controlled transport |
| Sending raw ByteBuf without protocol framing | Peer cannot split messages | Design application decoder/encoder |
| Not measuring unwritable duration | Hard to distinguish slow clients from producer bugs | Emit transition/duration metrics |

## 23. Design Case Study: Multi-Client Live Dashboard Server

**Context:** a Netty service streams real-time metrics to 20,000 connections. LAN clients read fast while cellular clients often read very slowly. Each client displays the **latest state snapshot**, without needing every historical snapshot.

### Recommended Design

- Do not enqueue a new snapshot for every client regardless of `isWritable()`.
- Keep only the **latest unsent snapshot** per client, or store an ID to reconstruct the snapshot when capacity opens.
- Set low/high watermarks appropriate to frame/snapshot size.
- When unwritable, pause the producer for that client; other clients continue being served.
- When writable again, emit the latest snapshot within a bounded budget.
- Enforce maximum pending seconds; overly slow peers can be disconnected.
- Apply limits on global connections, encoding CPU, per-tenant bytes/s, and total outbound memory.
- If using WebSocket, also enforce max frame/message length and proper close/control handling.

### Why Not Store Full History in Channel Memory?

If each client receives 100 snapshots/s and buffers one minute's worth, that is 6,000 snapshots per Channel. Across 20,000 clients, the backlog could reach hundreds of millions of objects. Meanwhile, the dashboard only needs the **current value**; history belongs in a separate data store if the product requires it.

### What If the Data Is Loss-Intolerant Financial Data?

Then choose a different architecture: data needs a journal/durable queue and consumer offsets, while the Channel is only a delivery path. When the Channel is unwritable, the source can pause or disconnect; progress must be persisted so the client can reconnect/resume. Never mistake TCP write future success for a client-processed financial event.

## 24. Review Exercises

1. **Does `Channel.isWritable() == true` mean the peer has read every byte?** No. It is a signal of Netty's outbound writability, not a peer application ACK.
2. **Why do we need both high and low?** To create hysteresis, preventing pause/resume from oscillating rapidly near one threshold.
3. **A 4 MiB message is written when high watermark is 64 KiB. Is it automatically split to 64 KiB?** No. Watermarks are not a message size limit.
4. **When a Channel moves from writable to unwritable, which callback fires?** `channelWritabilityChanged()`; the handler should pause the producer and propagate the event when appropriate.
5. **What happens if a handler omits `ctx.fireChannelWritabilityChanged()`?** Downstream handlers may not be notified of the writability change.
6. **Why not wait for writable using `Thread.sleep`?** It blocks the EventLoop and stalls I/O on all other Channels sharing it.
7. **When a Channel is unwritable, should you release `ByteBuf` instances already written to the outbound pipeline?** No. They have already been handed over. Only clean up references still owned by the application/queue.
8. **A queue holds `ByteBuf` instances, and the Channel closes before dequeueing. Who releases them?** The application queue/owner must release them.
9. **A producer only starts running upon receiving an initial writable event. Is that wrong?** Potentially wrong: the initial state is already writable, so no transition event fires. Start in `channelActive`/READY.
10. **Is `bytesBeforeUnwritable()` the exact number of bytes safe to write?** No, it is only a snapshot/estimate related to the pending buffer and writability.
11. **Does `flush()` mean the peer processed the data?** No. Use application ACKs/responses if required.
12. **How do `childOption` and `option` differ?** `childOption` applies to accepted child Channels; `option` applies to the listening Channel.
13. **If a proxy downstream is unwritable, what should upstream do?** Pause/throttle upstream reads in a controlled way, bound pending messages, and resume when downstream has capacity.
14. **If a client stops reading while the server keeps pushing into an unbounded `LinkedList`, can watermarks save it?** No. Application queues are not automatically bounded by outbound watermarks.
15. **Does a writable HTTP/2 parent TCP Channel mean every stream can send?** No. HTTP/2 stream and connection flow control can still restrict sending.
16. **Can a slow WebSocket client receive every notification if the server just calls `writeAndFlush`?** Not guaranteed; you need a bounded outbound queue and a slow-client policy.
17. **An `EmbeddedChannel` test calls `writeOutbound` and always sees writable. Why?** That helper may flush and drain pending bytes before the check; use unflushed writes to observe the state.
18. **Are backpressure and rate limiting the same?** No. Backpressure reacts to downstream saturation; rate limiting enforces speed quotas.
19. **Is an active Channel with writability false already closed?** No. The Channel may just be waiting for pending writes to drain.
20. **If a write future succeeds, can you immediately delete a transaction from a durable queue?** Only if the business protocol/contract allows it; usually an application ACK/idempotency is required.

### Coding Exercises

**Exercise A:** modify `PacedSendHandler` into a producer sending 4-byte length-prefixed frames + payload. Keep max 1 chunk/tick, non-blocking, with timer cleanup.

**Exercise B:** add `writabilityTransitionsToFalse`, `writabilityTransitionsToTrue`, and `totalPausedNanos` metrics; ensure you do not log on every tick and slow down the EventLoop.

**Exercise C:** write an `EmbeddedChannel` test using unflushed writes to force the Channel unwritable and confirm two consecutive handlers both receive the event when the first propagates it.

**Exercise D:** implement a bounded queue with `maxQueuedBytes` and `maxQueuedMessages`. Test queue rejection, Channel close, and cancelling a message before writing to ensure zero `ByteBuf` leaks.

**Exercise E:** implement a proxy relay and verify upstream `AUTO_READ` resumes only when downstream is writable **and** application policy allows it.

## 25. Implementation Checklist for isWritable and channelWritabilityChanged

- [ ] Configure `WRITE_BUFFER_WATER_MARK` low/high appropriate to the workload.
- [ ] For servers, configure `childOption(...)` properly for accepted Channels.
- [ ] Understand high/low create hysteresis and watermarks are not a hard cap.
- [ ] Start the producer in READY state rather than only waiting for a first transition event.
- [ ] Before each bounded burst/tick, check `isActive()` and `isWritable()`.
- [ ] Pause the producer when `isWritable() == false`.
- [ ] Resume the producer when the writability event reports true and other policies allow.
- [ ] Propagate `ctx.fireChannelWritabilityChanged()` unless the handler exclusively consumes it.
- [ ] Never spin/sleep/await/sync on the EventLoop.
- [ ] Cap messages/bytes/time per drain burst.
- [ ] Use bounded queues with max bytes and max item count.
- [ ] Define reject/drop/coalesce/persist policies matching business semantics.
- [ ] Release unwritten `ByteBuf` instances on queue reject/cancel/close.
- [ ] Never release a `ByteBuf` already handed off into the write pipeline.
- [ ] Record write future failures and clean up pending app requests.
- [ ] Clean up timers and producers in `handlerRemoved`/`channelInactive`.
- [ ] Never substitute `isWritable()` for TLS handshake/authorization or peer ACKs.
- [ ] If using `AUTO_READ`, maintain a shared state controller and resume policy.
- [ ] Distinguish inbound flow control, outbound backpressure, and rate limiting.
- [ ] Check per-stream flow control if using HTTP/2.
- [ ] Configure separate WebSocket frame/message limits and outbound queue budgets.
- [ ] Monitor writability transitions, pause duration, queue bytes, and EventLoop lag.
- [ ] Test `EmbeddedChannel` unflushed write/flush and `ByteBuf` cleanup.
- [ ] Run slow-consumer integration tests, multi-client load tests, and shutdown tests.

## 26. Summary

`Channel.isWritable()` tells the application **at the current moment** whether the Channel can accept additional outbound writes under Netty's writability signaling. When pending outbound writes exceed the high watermark, the Channel can become unwritable. Once pending drops below the low watermark, the Channel can become writable again; `channelWritabilityChanged()` notifies the pipeline of that state transition.

Still, a safe application does not stop at checking a boolean. It must **stop generating more data under congestion**, resume via callbacks, bound bursts/queues, handle write futures, and manage the `ByteBuf` lifecycle. With multiple connections, TLS, HTTP/2, WebSocket, or TCP relays, you also need per-stream flow control, inbound admission, memory budgets, and business semantics.

**Takeaway:** **`isWritable()` is a backpressure signal, not proof of peer receipt and not a hard memory cap.** Use `WRITE_BUFFER_WATER_MARK` to set high/low, `channelWritabilityChanged()` to pause/resume producers, and bounded queues plus slow-consumer testing so a single slow connection cannot stall the `EventLoop` or exhaust memory across the entire Netty service.
