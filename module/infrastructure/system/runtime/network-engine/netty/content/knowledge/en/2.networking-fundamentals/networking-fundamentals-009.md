# Slow Clients, Slow Networks, and Data Buildup

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, we build asynchronous clients/servers with Netty, working with `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; we also learn `ByteBuf` management, reference counting, backpressure, TLS, and testing with `EmbeddedChannel`. One issue cuts across all of these skills: **an application can produce data faster than the network link or the receiver can consume it**.

This lesson belongs to the **Networking Fundamentals** chapter. We will explain what happens when a client reads slowly, when network bandwidth drops, why buffers accumulate, and how to design a proper sending flow in Netty.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **data production rate**, **network transmission rate**, and **receiver processing rate**.
- Identify where data can queue up: application queues, Netty's outbound buffer, OS socket buffers, in-flight network data, and receiver buffers.
- Understand the relationship between TCP flow control, network congestion, slow clients, and server memory growth.
- Explain the meaning of `Channel.isWritable()`, `ChannelOption.WRITE_BUFFER_WATER_MARK`, and `channelWritabilityChanged()`.
- Build a bounded data producer in Netty; know when to pause production, pause reading from a source, throttle rates, drop data, or close the connection.
- Spot backpressure signals accurately and avoid blocking the `EventLoop`.

## 2. Rate Mismatch: Data Has to Wait Somewhere

Suppose a server pushes notifications to a client:

- The server produces data at **4 MiB/s**.
- The client and network link can only consume **1 MiB/s** over a period.
- The **3 MiB/s** difference must be buffered somewhere, throttled back, or dropped.

If the application keeps generating and queueing data without bounds, queue growth in a simple model is:

```text
Queue growth rate ≈ max(0, ingress rate - egress rate)

4 MiB/s - 1 MiB/s = 3 MiB/s
After 60 seconds: 3 MiB/s × 60 s = 180 MiB
```

With **100 connections** sharing the same rate mismatch, queued data in that model reaches roughly **17.6 GiB** after one minute. This is an illustrative calculation for an **unbounded queue**; in practice, TCP and buffer limits can stall or force the application to slow down earlier.

Stated generally:

```text
If production rate > consumption rate for a sustained period:
    queues grow continuously until a throttling mechanism acts or a limit breaks.
If production rate < consumption rate:
    queued data has an opportunity to drain.
```

Network speed fluctuates: a client may be downloading files, switching from Wi-Fi to cellular, CPU-starved, pausing socket reads, or facing high RTT and packet loss. Thus, an established connection **does not mean** it always has capacity to receive data.

## 3. Are "Slow Client" and "Slow Network" Different?

| Scenario | What happens | Typical symptoms |
|---|---|---|
| **Slow-reading client** | Client app fails to call read fast enough or processes messages too slowly | Client receive buffer fills; TCP restricts how much data server can send |
| **Slow link** | Bandwidth is below data emission rate | Server-side data waits longer; completed throughput stays low |
| **High RTT / packet loss** | ACKs arrive late; TCP retransmits or shrinks congestion window | Lots of data in flight; throughput can drop even with idle CPUs on both sides |
| **Overly fast server producer** | Producer/handler emits data faster than Channel outbound capacity | Application queue or Netty outbound buffer grows |
| **Many slow clients at once** | Each channel holds independent buffers and state | Total memory, file descriptors, and event loop load scale with connection count |

"Slow" must be viewed by **data direction**. For a server sending data to a client, a slow client is a **slow receiver**, causing backpressure on the **server's outbound channel**. For a server receiving data from a client, the analogous issue arises on **inbound** if the server cannot keep up.

### TCP Data Path Diagram

```mermaid
flowchart LR
    P["Application producer<br/>producer / handler"] --> A["Application queue<br/>(if present)"]
    A --> N["Netty outbound buffer<br/>write / flush"]
    N --> K["OS TCP send buffer"]
    K --> W["Network: bandwidth limits,<br/>RTT, packet loss"]
    W --> R["Client TCP receive buffer"]
    R --> C["Client application<br/>reads and processes"]
```

Not every application creates all queues shown: a producer might write straight to Netty with no app queue. However, **pushing pressure into the next layer never eliminates a rate mismatch**.

Some bytes accepted by TCP may sit in the OS send buffer or in flight on the wire. Some bytes on the receiving side have already been accepted by the kernel while the client app has not read them yet. These layers are not measured by any single counter.

## 4. TCP Flow Control and Congestion Control Limit Transmission Rate

TCP solves two distinct problems:

**Flow control** protects the peer's receive buffer. In TCP, the receiver advertises a **receive window** showing how much unacknowledged data it can still accept under current TCP state. If the client stops reading and its receive buffer fills, the receive window can shrink, even down to **zero window**. At that point, the server's TCP stack cannot keep pushing new bytes onto the wire normally.

**Congestion control** adapts sending rates to network congestion signals—such as ACKs, packet loss, RTT, and the OS's TCP congestion algorithm. It can constrain unacknowledged in-flight data even when the client reads quickly.

Both mechanisms **prevent flooding the network or TCP buffers**, yet they do not decide what the application should do with queued higher-level data. If the server keeps calling `writeAndFlush()` millions of times on a congested connection, data accumulates inside **Netty's outbound buffer** or application-created queues.

> **Core takeaway:** TCP flow control is a transport-layer mechanism. **Application backpressure** is a program decision: stop generating, slow down, delay reading from the source, or drop/handle data per policy. Both layers must cooperate.

### "Write Succeeded" Does Not Mean "Client Processed"

In Netty, `channel.write(...)` queues data into the pipeline/outbound; `flush()` requests pushing pending writes to the transport. `writeAndFlush(msg)` combines both. All of these can run asynchronously.

A successful write `ChannelFuture` **is not proof that the client read, decoded, or processed the data**. In standard TCP, the data may merely have been handed off to the socket/send buffer within transport limits. You need an **application-layer ACK** if business logic requires proof that the client actually processed the message.

Conversely, an open TCP socket and error-free future **do not guarantee** sending will progress fast enough.

## 5. What Is Backpressure?

**Backpressure** is the mechanism allowing a slow consumer to make the data producer adjust its rate or pending volume. For a Netty server:

```text
Producer / upstream
       |
       v
  Netty TCP Channel -- outbound congested --> slow client
       |
       +-- Channel becomes unwritable
               |
               +-- Stop emitting more data
               +-- Wait for writable signal again
               +-- Resume with a bounded batch
```

Application responses to pressure include:

1. **Pausing a controllable producer:** stop reading more from disk, stop requesting records from a source, reduce reactive-stream demand.
2. **Throttling or batching:** send small batches, cap data per tick, flush only when appropriate.
3. **Bounded queues:** enforce maximum message/byte caps and define full-queue behavior.
4. **Dropping stale/new data or coalescing state:** suitable for progress updates, sensor readings, or replaceable snapshots; **unsuitable** for business records requiring guaranteed delivery.
5. **Closing persistently slow connections:** when SLAs or resource limits are exceeded, with clear rules and proper logging/notifications.

The exact choice depends on semantics: telemetry streams may tolerate dropped samples; money transfers, orders, or audit logs usually require durable storage, acknowledgments, and proper retry/idempotency mechanisms.

**Rate limiting** and **backpressure** are related yet distinct: rate limiting enforces a policy ceiling; backpressure reacts to downstream capacity. Real systems often use both.

## 6. How Does Netty Detect Outbound Pressure?

In Netty 4.1.x, key APIs on a TCP `Channel`:

| API | Meaning when used for throttling |
|---|---|
| `channel.isWritable()` | Indicates whether Netty currently deems the channel writable per writability state |
| `ChannelOption.WRITE_BUFFER_WATER_MARK` | Configures low/high thresholds for pending outbound data in the channel's buffer |
| `channelWritabilityChanged(ctx)` | Event notifying that the channel's writable state has changed |
| `channel.bytesBeforeUnwritable()` | Estimated bytes that can still be added before the channel turns unwritable per Netty |
| `channel.bytesBeforeWritable()` | When unwritable, estimated pending bytes that must drain before becoming writable again |
| `ChannelFuture` | Reports completion outcome of a specific write; does not replace consumer demand signals |

An example configuration for **each accepted TCP child channel**:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(
        32 * 1024, // low watermark: 32 KiB
        64 * 1024  // high watermark: 64 KiB
    )
);
```

Conceptual state transitions:

```text
pending outbound bytes exceed high watermark
                      |
                      v
             isWritable() == false
                      |
                      | Netty continues flushing older data to transport
                      v
pending outbound bytes drop below low watermark
                      |
                      v
             isWritable() == true
```

**Two thresholds** create a hysteresis band to avoid rapid toggling when pending bytes hover near a single value. In practice, other factors can also make a channel unwritable (such as writability flags controlled by handlers/apps), so never assume every transition comes solely from watermarks.

Three things to remember:

- **`isWritable() == false` does not automatically reject `write` calls.** If your code keeps writing, the buffer still grows; **the application itself must stop generating data**.
- **The high watermark is not a hard memory cap.** One huge message can push pending bytes past it; other queues and per-message metadata also consume memory.
- **These thresholds do not measure total TCP, TLS, or application memory.** `SO_SNDBUF` governs the OS send buffer, unlike Netty's write-buffer watermark. Cranking both numbers way up usually only delays when pressure surfaces.

In a Netty server, `childOption(...)` applies to each accepted child; `option(...)` on the server bootstrap has a different scope. When throttling data sent to a client, check the **specific child channel serving that client**.

## 7. Netty Example: Producer Emitting Batches and Pausing When Unwritable

The example below creates a TCP server on `127.0.0.1:8080`. Each client gets a dedicated handler with a simulated producer:

- Emits at most **16 frames** per turn, **1024 bytes** per frame.
- Waits at least **20 ms** between turns under normal conditions, equivalent to a nominal ceiling of roughly **800 KiB/s** per client.
- When `isWritable() == false`, stops queueing frames; only schedules the next batch upon `channelWritabilityChanged` turning writable again.
- After **30 seconds**, the demo server shuts down.
- Simulated data uses **fixed 1024-byte frames**, with the first 8 bytes storing a sequence number. TCP only delivers a **byte stream**, so the receiver must handle frame boundaries to decode them.

This illustrates a Java project with **Netty 4.1.x** dependencies declared.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class SlowClientBackpressureDemo {
    private static final int FRAME_BYTES = 1024;
    private static final int FRAMES_PER_BATCH = 16;
    private static final int TICK_MILLIS = 20;

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
                )
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        // Each connection has its own producer and state.
                        child.pipeline().addLast(new BoundedProducer());
                    }
                });

            Channel listener = bootstrap.bind("127.0.0.1", 8080)
                .sync() // Wait only in main, never inside a handler.
                .channel();

            System.out.println("Server listening: " + listener.localAddress());

            listener.eventLoop().schedule(
                () -> listener.close(), 30, TimeUnit.SECONDS
            );
            listener.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class BoundedProducer
            extends ChannelInboundHandlerAdapter {
        private ScheduledFuture<?> nextBatch;
        private long sequence;

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            scheduleNext(ctx, 0);
            ctx.fireChannelActive();
        }

        private void scheduleNext(ChannelHandlerContext ctx, long delayMs) {
            Channel channel = ctx.channel();

            // Never schedule overlapping batches for the same channel.
            if (nextBatch != null || !channel.isActive()
                    || !channel.isWritable()) {
                return;
            }

            nextBatch = ctx.executor().schedule(() -> {
                nextBatch = null;
                produceBatch(ctx);
            }, delayMs, TimeUnit.MILLISECONDS);
        }

        private void produceBatch(ChannelHandlerContext ctx) {
            Channel channel = ctx.channel();
            if (!channel.isActive() || !channel.isWritable()) {
                return;
            }

            int produced = 0;

            // Cap frame count per EventLoop turn.
            while (produced < FRAMES_PER_BATCH && channel.isWritable()) {
                ByteBuf frame = ctx.alloc().buffer(FRAME_BYTES);
                frame.writeLong(sequence++);
                frame.writeZero(FRAME_BYTES - Long.BYTES);

                // After write, message ownership transfers to the pipeline.
                // Do not manually release this frame here.
                ctx.write(frame).addListener(
                    ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE
                );
                produced++;
            }

            // Flush once for the whole batch instead of per frame.
            if (produced > 0) {
                ctx.flush();
            }

            // Schedule next turn only if outbound can still accept data.
            scheduleNext(ctx, TICK_MILLIS);
        }

        @Override
        public void channelWritabilityChanged(ChannelHandlerContext ctx) {
            Channel channel = ctx.channel();
            System.out.printf(
                "client=%s writable=%s beforeUnwritable=%d beforeWritable=%d%n",
                channel.remoteAddress(),
                channel.isWritable(),
                channel.bytesBeforeUnwritable(),
                channel.bytesBeforeWritable()
            );

            if (channel.isWritable()) {
                // If paused, becoming writable wakes the producer up.
                scheduleNext(ctx, 0);
            }
            ctx.fireChannelWritabilityChanged();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            if (nextBatch != null) {
                nextBatch.cancel(false);
                nextBatch = null;
            }
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Connection failed: " + cause);
            ctx.close();
        }
    }
}
```

**Why does this structure avoid overflowing an internal producer?**

1. `produceBatch()` creates at most 16 frames while checking `isWritable()` after every `write`. It does not pre-generate thousands of messages before checking.
2. The producer **holds no unbounded queue**. When the channel is unwritable, it stops and waits for the change signal.
3. Only **one scheduled task is pending** per channel; the handler runs sequentially on the channel's `EventLoop` without spawning threads per connection.
4. When the connection closes, any pending periodic task is canceled. Asynchronous write errors are forwarded into the pipeline for handler cleanup.

The example intentionally generates small batches to illustrate the pattern. In real production systems, the data source might be a file, DB, Kafka, message queue, or HTTP upstream; **you must pause reading/producing at that source**, rather than stopping only the final write step while letting an upstream queue grow without bound.

**Rate note:** 800 KiB/s is a **nominal maximum generation rate**, not guaranteed network throughput. Logging via `System.out.printf` directly on the event loop is only for learning; production systems should use non-blocking metrics/logging to avoid stalling the event loop with console I/O.

## 8. Building a Slow-Reading Client to Observe

The snippet below is a plain Java socket program that intentionally reads at most 512 bytes every 200 ms. Run it in a **separate process** after starting the server from Section 7.

```java
import java.io.InputStream;
import java.net.Socket;
import java.util.concurrent.TimeUnit;

public final class SlowReaderClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 8080);
             InputStream input = socket.getInputStream()) {

            byte[] chunk = new byte[512];
            long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(20);
            long totalRead = 0;

            while (System.nanoTime() < deadline) {
                int bytes = input.read(chunk);
                if (bytes == -1) {
                    break;
                }
                totalRead += bytes;
                Thread.sleep(200); // Only in test client, NEVER in a Netty EventLoop.
            }

            System.out.println("Client read bytes = " + totalRead);
        }
    }
}
```

The client application's read rate here is roughly **2.5 KiB/s** when reads return the full 512 bytes. However, the client's kernel can accept and buffer data **faster** than the application reads during an initial window. Consequently, when `writable=false` appears depends on socket buffer sizes, OS, and transfer progress; **do not expect state transitions at a fixed timestamp**.

What to observe:

- Right after connect, the channel is writable and the producer emits normally.
- Once receiver/path buffers fail to drain fast enough, Netty's pending outbound grows and flips to unwritable.
- While unwritable, the code **produces zero new frames** for that channel.
- Once existing data drains below the low watermark, the producer is allowed to resume.

Reading 512-byte chunks on the client **does not mean** the server sent "512-byte messages." TCP is a byte stream: `read` boundaries do not preserve `write` boundaries. To parse 1024-byte frames in a Netty client, use `FixedLengthFrameDecoder(1024)` or an equivalent decoder.

## 9. When the Source Is Another Channel: Propagate Backpressure Upstream

In a TCP proxy or gateway with two connections:

```text
upstream TCP Channel  -- reads data -->  Netty application
                                               |
                                               v
                                       downstream TCP Channel
                                               |
                                               v
                                          slow client
```

Merely checking `downstream.isWritable()` and storing every upstream message in an unbounded `ArrayDeque` **does not relieve pressure**. When downstream becomes unwritable, the application must **pause reading further from upstream** (or signal reduced demand to the source). With TCP, pausing reads gradually shrinks the upstream TCP receive window, pushing pressure back upstream.

Design sketch (pseudocode, not a complete Java handler):

```text
on_upstream_data(message):
    downstream.writeAndFlush(message)  // transfer message ownership
    if !downstream.isWritable():
        upstream.config().setAutoRead(false)

on_downstream_writability_changed():
    if downstream.isWritable():
        upstream.config().setAutoRead(true)

on_channel_closed_or_write_failed():
    close/release resources on both sides per policy
```

Mandatory details for real implementations:

- `AUTO_READ=false` **does not discard** data already arrived or buffered; pausing reads takes time to affect the TCP receive window.
- In a **bidirectional** proxy, each read/write direction and each channel has independent state. Never mistakenly check upstream's `isWritable()` to decide whether downstream can send.
- If the two channels run on **different EventLoops**, state updates and channel control must be coordinated safely for their execution contexts—typically scheduled via `channel.eventLoop().execute(...)` to preserve ordering.
- Passing a `ByteBuf` to an async write requires exact **ownership/reference-count** discipline. Do not `release` too early; if keeping an extra reference, `retain` and balance with `release`.
- Handle `ChannelFuture` errors, half-closes, cancellations, timeouts, and peer disconnects; toggling `AUTO_READ` back on cannot revive a closed connection.
- If upstream is Kafka, a database cursor, a reactive stream, or an application source, you must control **that source's own read demand**; `AUTO_READ` only affects Netty's inbound socket.

In layered applications, backpressure works best with an **end-to-end signal path from consumer back to producer**. If a producer keeps pouring into a separate unbounded queue, the TCP channel's writability reflects only part of the risk.

## 10. Why `writeAndFlush` in an Infinite Loop Is Dangerous

Consider this code:

```java
// WRONG: unbounded production, ignoring isWritable.
while (channel.isActive()) {
    ByteBuf msg = createMessage();
    channel.writeAndFlush(msg);
}
```

If the peer cannot read fast enough, the loop keeps creating messages; `writeAndFlush` is not a call that "waits for the client to finish reading." Outcomes can include:

- Growing heap/direct memory, heavy GC, or `OutOfMemoryError`.
- Thousands of pending write futures and rising latency.
- If running directly on the `EventLoop`, the loop never yields to process I/O or other channels; flush/writability/close events can starve.
- If moved to a thread pool while still writing unboundedly, pressure merely shifts to the thread pool queue or outbound buffer.

Similar anti-patterns:

| Anti-pattern | Problem | Fix |
|---|---|---|
| Calling `writeAndFlush` continuously without bounds | Netty does not throttle the producer automatically | Check writability, emit small batches, manage demand |
| Calling `sync()` or `await()` on write futures in handlers | Can block or deadlock the event loop | Use `addListener(...)` / callbacks |
| `Thread.sleep(...)` inside handlers | Stalls every channel sharing that event loop | Use `ctx.executor().schedule(...)` or async tasks |
| Pushing `ByteBuf` into unbounded custom queues | Pressure builds outside Netty; hard to track releases | Bound queues and reference-count lifecycles |
| Only increasing `SO_SNDBUF`/watermarks | Delays overload visibility, increases max memory footprint | Budget total memory and define overload policies |
| Turning off `AUTO_READ` on outbound channel while producer runs | Wrong direction for read throttling | Throttle the producer or pause inbound source |
| Treating `writeFuture.isSuccess()` as "client processed it" | Wrong business guarantee | Use application-layer ACKs when required |

Specifically: **do not call `writeAndFlush` again with the same message after handing `ByteBuf` ownership to the pipeline**, unless reference counting is handled properly.

## 11. Bounded Queues and Choosing Overload Policies

Backpressure is more than a single `if (!channel.isWritable())`. At scale, every connection needs a **resource budget**, and the system needs a policy when a producer cannot stop immediately.

| Data type | Handling when client is slow | Caution |
|---|---|---|
| Latest state updates (e.g., position, progress) | Keep newest snapshot, drop older ones | Only valid if newer state supersedes older state |
| Sampleable real-time telemetry | Sampling, coalescing, rate limiting | Document what data can drop and analytics impact |
| File downloads | Pause reading next file/chunks when outbound backs up | Never load the whole file into RAM |
| Must-deliver business events | Bounded queue, durable persistence, or delivery/ACK protocol | Handle duplicates, retries, ordering, and idempotency |
| Persistently unresponsive client | Timeout/cap duration of `writable=false`, close connection | Avoid killing clients that are only briefly slow |

When budgeting quotas, sum **all layers holding data**, for example:

```text
Memory budget ≈
    application queues
  + Netty outbound pending data and metadata
  + TLS/codec buffers
  + other process allocations

Kernel socket send/receive buffers also consume system resources,
even though they may not show up in JVM heap/direct memory.
```

Watermarks alone **do not replace** global caps: max connections, max message size, max in-flight requests, timeouts, and per-client quotas.

## 12. TLS, Codecs, and `ByteBuf` Add Extra Layers

In a Netty pipeline with `SslHandler`, encoders, compressors, or aggregators:

- One application message may expand into multiple network chunks, or multiple messages may merge into one frame.
- TLS/codecs may hold internal buffers or change the byte count written relative to the original payload.
- `WriteBufferWaterMark` measures the channel's outbound state per Netty's accounting, **not all bytes waiting inside every handler or external system**.
- When keeping a `ByteBuf` pending, every reference needs an explicit lifecycle. Handlers like `SimpleChannelInboundHandler` auto-release inbound messages after the callback by default; holding data for async work requires intentional `retain` or copy and timely release.

When applying `Channel.isWritable()` behind TLS/codec pipelines, treat it as an **important signal**, while still monitoring application queues, handler execution times, and backlogs at other layers.

## 13. TCP and UDP React Differently to Slow Clients

Netty supports both TCP (`NioSocketChannel`) and UDP (`NioDatagramChannel`), yet their throttling characteristics differ.

| Property | TCP | UDP |
|---|---|---|
| Connection | Connection-oriented byte stream | Datagrams, no connection required |
| Flow control to peer | TCP receive window | No equivalent guaranteed by UDP |
| Congestion/retransmission | Built-in congestion control and retransmission | Raw UDP does not retransmit or guarantee delivery |
| Sender emits too fast | Causes pending writes/buffers and backpressure | Can overflow socket buffers and drop datagrams on network/receiver |
| Application handling | Monitor writability, throttle producer, pause upstream | Implement pacing/rate limits, bound queues, measure loss; add app ACK/congestion control if needed |

Never mechanically transfer TCP's "peer will eventually read it all if we wait" assumption to UDP. With UDP, a successful send **does not prove** the datagram arrived, and there is no TCP receive window forcing a producer to slow down. If business logic needs reliability, pick an application protocol with those guarantees or use TCP/an appropriate transport.

## 14. Observing and Testing Backpressure

Measure **behavior over time**, not just connection status:

- **Ingress/egress rates**: bytes/s generated by producer, bytes/s completed at write layer, and where possible bytes/s acknowledged by peer.
- **Writability state**: count of transitions to unwritable, total time unwritable, write future wait times.
- **Resources**: heap, direct memory, GC, connection count, length and byte size of custom app queues.
- **Network quality**: RTT, retransmissions, send/receive socket buffers, packet loss, relevant OS stats.
- **Load behavior**: abnormal client disconnects, timeouts, recovery speed once the client resumes reading.

Testing can be split into three scenarios:

**Scenario A — Normal-reading client.** Producer emits steadily. Observe stable throughput, writable mostly true, no sustained large queues.

**Scenario B — Very slow or paused client.** Producer can initially still emit while kernel buffers have room. Then writable flips false. Verify the producer stops queueing new data for that channel; memory does not grow unboundedly in the producer's own queues.

**Scenario C — Client resumes reading.** Once outbound drains below the low watermark, writable returns to true. Verify the producer resumes cleanly without corrupting sequence numbers or payloads.

With Netty, `EmbeddedChannel` is useful to **deterministically test handler logic, codecs, and `ByteBuf` lifecycles**. However, it does not simulate kernel TCP send buffers, RTT, or a real client's receive window. Therefore:

- Use unit tests/`EmbeddedChannel` to check state machines, verifying no new batches are produced on unwritable signals, channel close handling, and reference-count management.
- Use integration tests over real TCP with a slow-reading client to observe real backlogs, network/OS buffers, and writability transitions under real conditions.
- Avoid asserting on exact timestamps when `isWritable()` must flip; timing depends on OS and network configuration.

## 15. Reinforcement Exercises

1. **Calculate backlog:** A server generates 6 MiB/s while a client consumes 2 MiB/s for 45 seconds. Under an unbounded model, how much extra data queues up? (**Answer:** 180 MiB.)
2. **Read state:** Does `isWritable() == false` cause subsequent `writeAndFlush()` calls to be automatically rejected? (**No.** The application must proactively throttle or stop writing.)
3. **Separate layers:** Why isn't a successful write future enough to confirm a client processed an order? (**Because the write future reflects the transport write operation, not a business ACK from the client.**)
4. **Trace code:** If you remove the `channel.isWritable()` check and `FRAMES_PER_BATCH` cap in the example, what can happen when a client stops reading? (**Pending writes/memory grow; the event loop risks being hogged too long.**)
5. **Proxy design:** Downstream of a TCP proxy becomes unwritable. Why won't merely raising `SO_SNDBUF` solve the root problem? (**The source still emits faster than consumption; you must propagate backpressure or limit data.**)
6. **Evaluate correctness:** Telemetry can drop old readings, whereas transaction logs must never be lost. Choose distinct queue/ACK/retry policies for each and explain why.
7. **Experiment:** Run the demo with both a fast reader and a slow reader, recording writability states, pending/timeouts, and recovery times; explain why exact numbers vary across machines.

When building Netty systems, **data production rate must be tied to actual consumption capacity**. Asynchronous events, `ChannelFuture`, and event loops prevent blocking threads, but they do not automatically keep memory bounded. Sound design requires managing pending data, propagating backpressure back to the source, maintaining exact `ByteBuf` lifecycles, and testing slow-consumer cases.
