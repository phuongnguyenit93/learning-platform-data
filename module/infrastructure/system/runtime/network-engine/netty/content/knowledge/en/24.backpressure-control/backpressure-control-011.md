# Rate Limiting with Traffic Shaping Components

In Netty, `writeAndFlush()` does not mean data has reached the receiving device, and `Channel.isWritable()` is not a bandwidth limiter. If an application produces responses faster than the network or client consumes, outbound memory can grow; if a client sends faster than the application processes, decoders and work queues can overload. **Traffic shaping** proactively throttles *byte read/write rates* inside `ChannelPipeline`. However, it must accompany **backpressure, quotas, admission control, queue bounds, and timeouts**, rather than replacing them.

This lesson belongs to the **Load Control** chapter of service **RUNTIME_NETWORK_ENGINE_NETTY**. The service targets building asynchronous Netty clients/servers, understanding `EventLoop`, `Channel`, pipelines/codecs, TCP/UDP, managing `ByteBuf` and reference counting, backpressure, TLS, `EmbeddedChannel`, and never blocking the EventLoop. This lesson's topic is **“Rate Limiting with Traffic Shaping Components.”** There are no extra `SPECIAL_NOTE` rules. Examples use Netty 4.1.x and Java 11+; numeric limits shown are **lab values**, not production SLAs.

> **Core takeaway:** Traffic shaping delays writes or pauses reads to steer throughput near a target bytes/s. It does **not** enforce strict caps across every sliding window, does not delay every message by the exact same interval, does not limit requests/s, does not make unbounded producer writes safe, and does not replace `ByteBuf` ownership.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **bandwidth shaping**, **backpressure**, request-rate limiting, concurrency limiting, and admission control.
2. Choose properly between `ChannelTrafficShapingHandler`, `GlobalTrafficShapingHandler`, and `GlobalChannelTrafficShapingHandler`.
3. Understand `writeLimit`/`readLimit` units in bytes/s, `checkInterval` in milliseconds, and the effects of `maxTime`, `maxWriteDelay`, and `maxWriteSize`.
4. Place traffic handlers at the right pipeline position, including before/after frame encoders, TLS, and content compression.
5. Describe delayed outbound writes, inbound read suspension, and their impact on `Channel.isWritable()`.
6. Build a TCP server with length-field framing, global/per-channel shaping, and bounded application pending bytes.
7. Manage schedulers, shared handler `release()`, and shutdown order.
8. Update limits dynamically without assuming previously scheduled writes immediately shift execution time.
9. Read `TrafficCounter` and distinguish throughput at the handler position from NIC-level throughput.
10. Test with `EmbeddedChannel`, bandwidth integration tests, queue growth, fairness, slow readers, and cleanup.
11. Layer per-user/tenant quotas, timeouts, request/message rate limiting, and memory hard caps when needed.
12. Avoid blocking the EventLoop with `Thread.sleep` or retaining `ByteBuf` past auto-release.

## 2. Where Does Traffic Shaping Fit in Load Control?

Problems that look similar on the surface require different fixes.

| Problem | Primary Solution | What Not to Infer |
| --- | --- | --- |
| A client sends too many bytes/s | Inbound traffic shaping | Not a messages/s cap |
| Server sends too many bytes/s | Outbound traffic shaping | Not a hard pending-byte cap |
| Producer keeps writing despite slow socket | Backpressure + producer pause | Writability flag does not reject writes |
| Too many requests/second | Per-principal token bucket | Bytes/s shaping is insufficient |
| Too many concurrent requests | Semaphore/bounded queue | Bandwidth cap does not bound concurrency |
| Oversized payload | Frame/body max size | Waiting longer does not make oversized messages safe |
| OOM due to queues | Hard byte reservations + reject/pause | `setMaxWriteSize` is only best effort |
| Requests exceeding deadlines | Admission / timeouts / cancellation | Shaper `maxTime` is not an application deadline |

### 2.1. Both Directions of a Pipeline

```mermaid
flowchart LR
    A["TCP inbound bytes"] --> B["Read traffic shaping"]
    B --> C["Frame/protocol decoder"]
    C --> D{"Admission + quotas"}
    D -->|"Reject"| X["Release / error / close"]
    D -->|"Accept"| E["Business handler / bounded worker"]
    E --> F{"Hard pending-write byte budget"}
    F -->|"Over limit"| Y["Pause producer / reject / close"]
    F -->|"Allowed"| G["Write traffic shaping"]
    G --> H["Channel outbound buffer"]
    H --> I["TCP / peer"]
```

In Netty, **one** traffic shaping handler is a `ChannelDuplexHandler` capable of intercepting both inbound and outbound; the diagram separates the two directions for clarity.

### 2.2. Shaping Is Not TCP Congestion Control

TCP runs receive windows, congestion control, and retransmissions at the transport layer. Netty shaping operates in the pipeline, accounting message sizes traversing the handler and scheduling writes/reads. It does not control exact packet/NIC bursts, replace TCP congestion algorithms, or reserve QoS outside the process.

### 2.3. Shaping Is Not an Application Rate Limiter

One million empty messages carry very few bytes yet trigger one million callbacks, parsing/header overhead, and allocations. You need a separate message/request rate limiter. Conversely, a few huge file uploads can saturate bandwidth even at a tiny requests/s rate.

## 3. Three Main Traffic Shaping Handler Types

These classes live in `io.netty.handler.traffic` and differ in accounting scope.

| Handler | Limit Scope | Allocation Pattern |
| --- | --- | --- |
| `ChannelTrafficShapingHandler` | Individual `Channel` | **Create one instance per Channel** |
| `GlobalTrafficShapingHandler` | Total bytes across Channels sharing the handler | **Create one shared instance** |
| `GlobalChannelTrafficShapingHandler` | Both global **and** per-Channel simultaneously | **Create one shared instance** |
| `AbstractTrafficShapingHandler` | Base API | Not instantiated directly |
| `TrafficCounter` | Byte accounting and throughput | Attached to a handler, not a standalone limiter |

### 3.1. ChannelTrafficShapingHandler

```java
ChannelTrafficShapingHandler perChannel =
    new ChannelTrafficShapingHandler(
        64 * 1024L,  // writeLimit: bytes/s
        32 * 1024L,  // readLimit: bytes/s
        1000L);      // checkInterval: ms

ch.pipeline().addLast("traffic", perChannel);
```

Instantiate inside `ChannelInitializer.initChannel(...)`. **Never** add the same `ChannelTrafficShapingHandler` instance to multiple `ChannelPipeline`s. 100 connections at 64 KiB/s each can jointly consume many MiB/s; this handler does not cap server totals.

### 3.2. GlobalTrafficShapingHandler

```java
ScheduledExecutorService scheduler =
    Executors.newSingleThreadScheduledExecutor();

GlobalTrafficShapingHandler global =
    new GlobalTrafficShapingHandler(
        scheduler,
        512 * 1024L, // total write bytes/s
        256 * 1024L, // total read bytes/s
        1000L);

// Add the same global instance to every child pipeline.
ch.pipeline().addLast("traffic", global);
```

One shared instance aggregates traffic across Channels in the same server instance. “Global” does **not** mean shared limits across multiple pods/JVMs in a cluster. Cluster-wide caps require a distributed coordinator/quota or an appropriate ingress/egress layer.

### 3.3. GlobalChannelTrafficShapingHandler

```java
GlobalChannelTrafficShapingHandler shared =
    new GlobalChannelTrafficShapingHandler(
        scheduler,
        512 * 1024L, // writeGlobalLimit
        256 * 1024L, // readGlobalLimit
        64 * 1024L,  // writeChannelLimit
        32 * 1024L,  // readChannelLimit
        1000L);      // accounting interval

// Same shared instance for all Channels.
ch.pipeline().addLast("traffic", shared);
```

Use this when both server totals and individual clients need caps. Per Netty 4.1 documentation, **do not put `GlobalChannelTrafficShapingHandler` in the same pipeline with other traffic shaping handlers**. Their queues/counters and read/write suspension modes can interact unpredictably. Each pipeline should have a single clear shaping strategy.

### 3.4. Decision Table

```text
Each client at most X bytes/s?
    → ChannelTrafficShapingHandler

Whole server at most Y bytes/s?
    → GlobalTrafficShapingHandler

Each Channel ≤ X, whole server ≤ Y?
    → GlobalChannelTrafficShapingHandler

20 requests/s per user?
    → Application token bucket / rate limiter

100 MiB ceiling on in-flight app memory?
    → Hard byte reservations + bounded queues

Cluster-wide limit?
    → Gateway/distributed quota, not just a single-JVM handler
```

## 4. Parameters and Units

| Name | Unit | Meaning |
| --- | --- | --- |
| `writeLimit` | bytes/second | Target outbound rate; **0 = unlimited** |
| `readLimit` | bytes/second | Target inbound rate; **0 = unlimited** |
| `checkInterval` | milliseconds | Throughput/accounting update interval, commonly 1000 ms |
| `maxTime`, `maxTimeToWait` | milliseconds | Cap on shaping wait duration, default typically 15 s |
| `maxWriteDelay` | milliseconds | Queued-write delay threshold triggering writability pressure |
| `maxWriteSize` | bytes | Queued write size threshold signaling handler pressure; **best effort** |
| `maxGlobalWriteSize` | bytes | Global handler queued write threshold; **best effort** |
| `queueSize()` | bytes | Pending write queue size on a per-channel handler |
| `queuesSize()` | bytes | Total queued bytes on a global handler |
| `TrafficCounter` | bytes, bytes/s | Counters and statistics at the pipeline position |

### 4.1. KiB/s Is Not Kilobits/s

```text
64 KiB/s = 64 × 1024 = 65_536 bytes/s
         = 524_288 bits/s ≈ 0.524 Mbit/s
```

If a link has 10 Mbit/s capacity, do not pass 10 million to `writeLimit` thinking you set 10 Mbit/s: Netty takes **bytes/s**. Convert units and leave headroom for TCP/IP/TLS/framing overhead.

### 4.2. Read/Write Direction Depends on Channel Perspective

On a Netty server, `read` is data **received** from clients and `write` is data **sent** to clients. On a Netty client, `read` receives responses and `write` sends requests. Avoid ambiguous names like “upload/download” in shared client/server code without stating perspective.

### 4.3. checkInterval Does Not Guarantee Strict Windows

`checkInterval=1000` does not lock every arbitrary one-second sliding window below the limit. Scheduler granularity, event-loop load, message sizes, and TCP batching can still cause bursts. If you need a strict sliding-window or token-bucket SLA, implement a contracted quota algorithm and dedicated tests.

### 4.4. checkInterval=0 and Wait Intervals

In Netty's API, `checkInterval=0` disables periodic accounting. Do not treat it as standard for smooth throughput monitoring; accuracy/smoothness depends on scheduling and check intervals. `maxTime` bounds shaping wait delays and is **not** an end-to-end request, TLS handshake, or business job timeout.

### 4.5. Limits Can Change at Runtime

```java
perChannel.configure(
    128 * 1024L, // new write bytes/s
    64 * 1024L,  // new read bytes/s
    1000L);      // new check interval

perChannel.setMaxWriteDelay(2_000L);
perChannel.setMaxWriteSize(256 * 1024L);
```

These changes apply **best effort**; previously scheduled writes/read delays are not automatically rewritten to match the new policy. Never change limits every millisecond trying to schedule individual packets precisely.

## 5. How the Algorithm Looks from the Application

The handler computes message sizes, updates counters, and determines wait times from the limits. Most throttling happens via **delayed scheduling**, without blocking threads.

```mermaid
sequenceDiagram
    participant App as Application
    participant Shape as TrafficShapingHandler
    participant Queue as Delayed queue
    participant Sock as TCP socket pipeline
    App->>Shape: write(ByteBuf, promise)
    Shape->>Shape: calculate size + delay
    alt Can proceed immediately
        Shape->>Sock: Forward write
    else Must wait
        Shape->>Queue: hold ByteBuf + promise
        Note over Queue: Memory remains occupied
        Queue-->>Shape: Scheduled time arrives
        Shape->>Sock: Forward write
    end
    Sock-->>App: Write future success/failure
```

### 5.1. Outbound Delayed Writes

When a write must wait, Netty holds the message and promise in a queue; the write future remains incomplete. `ctx.writeAndFlush(...)` returns a future **immediately**, which does not mean data was sent, let alone processed by the client. Never issue unbounded writes just because the API is asynchronous.

### 5.2. Inbound Read Suspension

The handler can pause/throttle Channel reads when read bytes exceed the rate. This operates at the read/Channel level, **not** by holding each application message inside a separate strict “read queue.” Bytes already in the kernel, TLS/decoders, or user buffers can still exist.

### 5.3. Chunk Size Affects Bursts

A 4 MiB buffer on a 32 KiB/s path can incur a huge delay and then forward as a large burst at buffer granularity; do not expect smooth millisecond-by-millisecond byte pacing. Use reasonably sized chunks and streaming for smooth rates, avoiding allocating a giant `ByteBuf` just for the traffic shaper to hold.

### 5.4. No Thread.sleep on the EventLoop

```java
// WRONG: blocks every Channel sharing the EventLoop.
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg)
        throws Exception {
    Thread.sleep(500);
    ctx.fireChannelRead(msg);
}
```

Traffic shaping handlers rely on schedulers/Netty event loops; never sleep-block the I/O loop. Any blocking database/file/network API in callbacks must still be offloaded with bounds.

## 6. How Does the Handler Measure Message Size?

`AbstractTrafficShapingHandler.calculateSize(Object)` handles `ByteBuf`, `ByteBufHolder`, and `FileRegion`. For an unsupported POJO or DTO, size may return `-1`, breaking byte shaping if the handler sits **before** the encoder.

### 6.1. Place Shaping Where ByteBuf Is Visible

```text
Pipeline in inbound order:
  TrafficShapingHandler
    → LengthFieldBasedFrameDecoder
    → LengthFieldPrepender
    → Application

Inbound:
  socket → shaper(raw ByteBuf bytes)
         → frameDecoder → application

Outbound:
  application → lengthPrepender
              → shaper(framed ByteBuf bytes)
              → socket
```

Outbound handlers execute in **reverse** `addLast` order. Placing the shaper after `lengthPrepender` in inbound order causes outbound messages to reach the shaper **before** the encoder builds bytes; accounting misses framing overhead or fails to size custom objects.

### 6.2. TLS Shifts Where Measurements Happen

```text
TLS server pipeline:
  SslHandler
    → TrafficShapingHandler
    → HttpServerCodec / frame decoder
    → Application

Inbound: encrypted bytes → SslHandler decrypts
  → shaper sees plaintext protocol bytes → codec

Outbound: app → HTTP/Frame encoder
  → shaper sees plaintext bytes → SslHandler encrypts
```

With this layout, shaping measures pre-encryption plaintext bytes, **excluding** TLS record overhead. Putting the shaper ahead of `SslHandler` can delay TLS handshakes, encrypted record scheduling, and timeouts; do so only with explicit layer evaluation and tailored design. With gzip/HTTP2, pipeline position also dictates whether counters see compressed bytes, decoded bytes, or connection bytes.

### 6.3. Message Size Differs Before and After Codecs

If a 1 MiB JSON string gzips down to 80 KiB, shaping **after the compressor** counts ~80 KiB + framing; placing it after decoding on read counts 1 MiB of decoded data. Never label a number “wire bytes” unless you verified the counter truly observes wire-level output.

### 6.4. Do Not Blindly Shape Custom POJOs

Putting `TrafficShapingHandler` between a business handler and an outbound custom encoder makes it see `MyMessage` instead of `ByteBuf`. Either implement a tested custom size policy or move the shaper ahead of the byte encoder on the outbound path. Never size messages via `toString().length()`: UTF-8, encodings, and framing bytes differ from character counts.

## 7. Relationship with Channel Writability and Backpressure

`Channel.isWritable()` reflects both Netty outbound watermarks and **user-defined writability** flags set by handlers (including traffic shaping). Shaping can mark a Channel unwritable when queues/delays exceed thresholds; producers must obey this flag.

### 7.1. setMaxWriteSize/setMaxWriteDelay Are Only Signals

```java
ChannelTrafficShapingHandler shape =
    new ChannelTrafficShapingHandler(64 * 1024L, 0, 1000L);

shape.setMaxWriteSize(256 * 1024L);
shape.setMaxWriteDelay(2_000L);
```

The API notes `setMaxWriteSize` is a **best-effort** writability signal, not a hard memory cap. If the application keeps calling `writeAndFlush`, queues can still grow unchecked.

### 7.2. Producers Must Pause and Resume

```java
@Override
public void channelWritabilityChanged(
        ChannelHandlerContext ctx) throws Exception {
    if (ctx.channel().isWritable()) {
        resumeBoundedProducer(ctx); // App API to implement.
    } else {
        pauseProducer(ctx);         // App API to implement.
    }
    ctx.fireChannelWritabilityChanged();
}
```

Pausing without resuming leaves streams stuck; resuming without capping pending bytes can still OOM. Remember `WriteBufferWaterMark` does not block `write` calls—it only toggles the signal.

### 7.3. `AUTO_READ` Can Have Multiple “Owners”

Traffic shaping can suspend Channel reads; the application can also disable `AUTO_READ` when business queues fill. Never unconditionally set `AUTO_READ=true` from one controller's callback while another still wants reads paused. Use a state coordinator of owned reasons or tested shaper integration to prevent bypassing read suspension or permanently stalling reads.

### 7.4. Small Rate Limits Can Trigger Timeouts

For example, an 8 MiB response at 64 KiB/s takes roughly two minutes ideally before overhead/queueing. If the client deadline is 5 seconds, the system should **reject, switch service tiers, or offload to an async job** rather than raising timeouts endlessly and pinning memory forever.

### 7.5. Cancellation, Closing, and Reference Counts

If a Channel closes with queued writes, handlers/pipelines must release messages and complete promises per contract. Applications must handle failed futures, release reservations/cleanup, and never keep ownership-transferred `ByteBuf` instances in an unbounded side list. `SimpleChannelInboundHandler` normally auto-releases inbound; forwarding outbound requires proper `retain()`/copying.


## 8. Designing Global and Per-Channel Budgets

Suppose a demo server handles multiple TCP clients while keeping total traffic within learning bounds:

| Parameter | Lab Value | Purpose |
| --- | --- | --- |
| Global write | 512 KiB/s | Target total response bandwidth |
| Global read | 256 KiB/s | Target total inbound bandwidth |
| Channel write | 64 KiB/s | Prevent one client from hogging egress |
| Channel read | 32 KiB/s | Curb a single fast-sending client |
| checkInterval | 1000 ms | Obtain throughput samples |
| Max framed payload | 64 KiB | Reject oversized frames |
| Application pending writes | 128 KiB/Channel | **Hard** app-side reservation |
| Shaper max write size | 256 KiB | Writability pressure, not hard cap |
| Shaper max global queued | 2 MiB | Global pressure signal, not hard cap |
| Outbound watermark | Low 64 KiB / high 256 KiB | Netty socket write buffer signal |
| Concurrent business jobs | Bounded | Reduce unbounded queue risk |

### 8.1. Per-Channel and Global Are Not Equivalent

```text
Per-channel only:
  100 clients × 64 KiB/s = up to ~6.25 MiB/s total

Global + per-channel:
  100 clients, each capped at ~64 KiB/s
  Whole JVM/server instance targets ~512 KiB/s

Does not guarantee an even 512/100 KiB/s share
for every client or every 1-second window.
```

Do not treat traffic shaping as a guaranteed-minimum-share bandwidth scheduler. If one user opens many Channels, per-Channel limits **do not** cap total traffic per user. For tenant/user quotas, add identity-based grouping/limiters at the application or gateway layer.

### 8.2. Impact on Deadlines

A 128 KiB response at a 64 KiB/s write limit takes ~2 seconds ideally before scheduling, queues, TCP/TLS, and network latency. An 8 MiB response at the same rate needs ~128 seconds. Treat this as part of your SLO and timeout budget instead of blindly inflating timeouts to hide latency.

### 8.3. Real Byte Budgets, Not Just Writability

Applications should reserve bytes **before** allocating or transferring ownership of outbound messages:

```text
if size > (MAX_PENDING - pending):
    reject, pause, or close
else:
    pending += size
    write(message)
    onFutureDone:
        pending -= size  (including error/cancellation)
```

These pending reservations cover data the application **already agreed to emit**. Any queues outside Netty—like reactive subscriptions or worker results—must be accounted separately. `GlobalChannelTrafficShapingHandler.queuesSize()` sees only bytes queued **inside the handler**, excluding Java objects, TLS records, allocator caches, or kernel buffers.

## 9. Schedulers, Counters, and Shared Handler Lifecycle

`GlobalTrafficShapingHandler` and `GlobalChannelTrafficShapingHandler` need an executor/scheduler for `TrafficCounter`. You can pass an application-owned `ScheduledExecutorService`. Per Netty docs, when a shared handler is no longer needed, call `release()`, and **`release` does not shut down the supplied executor**.

### 9.1. Safe Shutdown Sequence

```text
1. Stop accepting new connections.
2. Stop producers, cancel jobs, and drain connections within deadline.
3. Close child Channels so queued writes fail/clean up cleanly.
4. Once no Channel uses the shared shaper anymore:
      shaper.release()
5. Shut down application-created scheduler.
6. Shut down EventLoopGroups, freeing remaining resources.
```

Never call `release()` inside `channelInactive()` of **one** client while other clients still share the shaper. Never create a separate `ScheduledExecutorService` per connection when one global shaper suffices: that spawns excessive threads.

### 9.2. Sharing State at the Right Scope

- `ChannelTrafficShapingHandler`: instantiate per Channel.
- `GlobalTrafficShapingHandler`: one instance across all Channels sharing the global limit.
- `GlobalChannelTrafficShapingHandler`: one instance across all Channels sharing global + per-Channel limits.
- `EchoHandler` with a `pendingBytes` field: instantiate per Channel; never mark `@Sharable`.
- With multiple worker threads, shared shapers support concurrency; applications must not share unsynchronized mutable per-client fields.

## 10. TCP Server Example: Bounding Total and Per-Connection Traffic

This complete example builds a **length-prefixed TCP echo server** listening on `127.0.0.1:9111`. Each frame starts with a 4-byte length header interpreted by `LengthFieldBasedFrameDecoder` with a capped maximum frame length. The application echoes the payload back and transfers outbound `ByteBuf` ownership cleanly.

Key design points:

- Uses **one** `GlobalChannelTrafficShapingHandler` shared across all child Channels.
- Places the traffic handler near head to observe raw inbound `ByteBuf` and framed outbound `ByteBuf`.
- Configures `LengthFieldBasedFrameDecoder`/`LengthFieldPrepender` with payload and decoder length bounds.
- Creates a dedicated `EchoHandler` per connection with a hard pending outbound bytes budget.
- When the Channel is unwritable or the hard pending cap is breached, the demo **closes the connection** instead of accepting unbounded data (production can pause upstream per policy).
- Uses `retainedDuplicate()` so the response shares inbound backing memory safely despite auto-release.
- Cleans up ChannelGroups, shared shaper, scheduler, and EventLoopGroups in `finally`.
- Never blocks the EventLoop with `sync()`; waiting in `main` is permitted.

### 10.1. Pipeline

```text
NioSocketChannel:
  GlobalChannelTrafficShapingHandler(shared)
     → LengthFieldBasedFrameDecoder
     → LengthFieldPrepender
     → EchoHandler(per-Channel)

Inbound:
  raw socket ByteBuf
    → traffic shaping
    → length-field decode
    → EchoHandler(ByteBuf payload)

Outbound:
  EchoHandler(ByteBuf payload)
    → length-field prepender
    → traffic shaping (ByteBuf with 4-byte header)
    → raw socket
```

### 10.2. ShapedFramedTcpServer.java Code

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.traffic.GlobalChannelTrafficShapingHandler;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;

public final class ShapedFramedTcpServer {
    private static final int PORT = 9111;
    private static final int MAX_PAYLOAD = 64 * 1024;
    private static final long MAX_PENDING = 128 * 1024L;

    public static void main(String[] args)
            throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        ScheduledExecutorService accounting =
            Executors.newSingleThreadScheduledExecutor(r -> {
                Thread t = new Thread(r, "netty-traffic-accounting");
                t.setDaemon(true);
                return t;
            });

        // One shared instance; never instantiate inside initChannel.
        GlobalChannelTrafficShapingHandler traffic =
            new GlobalChannelTrafficShapingHandler(
                accounting,
                512 * 1024L, // global write bytes/s
                256 * 1024L, // global read bytes/s
                64 * 1024L,  // channel write bytes/s
                32 * 1024L,  // channel read bytes/s
                1000L);      // check interval ms

        // Only writability thresholds, not hard caps.
        traffic.setMaxWriteSize(256 * 1024L);
        traffic.setMaxGlobalWriteSize(2 * 1024 * 1024L);
        traffic.setMaxWriteDelay(2_000L);

        ChannelGroup clients =
            new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);
        Channel listening = null;

        try {
            listening = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(
                        64 * 1024, 256 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        clients.add(ch);
                        ch.pipeline()
                            .addLast("traffic", traffic)
                            .addLast("frameDecoder",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_PAYLOAD + 4, 0, 4, 0, 4))
                            .addLast("frameEncoder",
                                new LengthFieldPrepender(4))
                            .addLast("echo", new EchoHandler());
                    }
                })
                .bind("127.0.0.1", PORT)
                .sync() // Main thread may block.
                .channel();

            System.out.println("Shaped TCP listening: 127.0.0.1:"
                + PORT);
            listening.closeFuture().sync();
        } finally {
            if (listening != null) {
                listening.close().syncUninterruptibly();
            }

            // Close all child Channels before releasing
            // shared handler holding queued writes/counters.
            clients.close().awaitUninterruptibly();
            traffic.release();

            // Handler.release() does not shut down executor.
            accounting.shutdown();

            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }

    static final class EchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        private long pendingBytes;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx,
                ByteBuf msg) {
            int size = msg.readableBytes();

            // Hard application reservation; close instead of
            // letting connection breach budget or write while unwritable.
            if (size > MAX_PAYLOAD
                    || size > MAX_PENDING - pendingBytes
                    || !ctx.channel().isWritable()) {
                ctx.close();
                return; // Inbound msg auto-releases.
            }

            pendingBytes += size;
            // retainedDuplicate creates a separate reference
            // for outbound; inbound msg will auto-release.
            ByteBuf response = msg.retainedDuplicate();

            ChannelFuture future = ctx.writeAndFlush(response);
            future.addListener(done -> {
                // Same Channel EventLoop runs callbacks.
                pendingBytes -= size;
                if (!done.isSuccess()) {
                    done.channel().close();
                }
            });
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            ctx.close();
        }
    }
}
```

### 10.3. Why Not Combine GlobalChannel + Channel Handler?

`GlobalChannelTrafficShapingHandler` already maintains both sets of limits and per-Channel tracking. Adding `ChannelTrafficShapingHandler` to the same pipeline makes two layers independently delay writes and toggle writability, complicating ordering and inflating queues. Netty documentation advises against stacking traffic shaping handlers like this in one pipeline.

### 10.4. Hard Budget Applied **Before** Write

`pendingBytes` counts response bytes accepted by the application whose write futures have not yet completed. It increments before `writeAndFlush`, and decrements in the listener on **both success and failure**. This works independently of whether the shaper has flipped `Channel.isWritable()`. When input is rejected, `SimpleChannelInboundHandler` releases the inbound `ByteBuf`.

The example closes the connection when unable to accept more. A production streaming server may pause the producer, return an overload status, or enqueue onto a bounded queue; the critical invariant is **never accepting unbounded work/bytes before securing quota**.

### 10.5. ByteBuf Ownership in Echo

In `channelRead0`, inbound `msg` auto-releases after the callback. `msg.retainedDuplicate()` creates an outbound view with an incremented reference count; it shares underlying memory while maintaining independent reader/writer indexes. Ownership transfers to Netty on write. Never call `response.release()` after `ctx.writeAndFlush(response)`.

A tiny retained view can pin a large backing allocation alive; in apps with heavy pending writes and pooled direct buffers, enforce quotas and consider copying when lifetime isolation matters. `queueSize()` does not count backing allocations or pooled allocator caches.

### 10.6. Proper Shutdown and Non-Blocking EventLoop

`sync()` in `main` keeps the server alive until the listening Channel closes. Inside handlers, writes use future listeners—never `sync()`, `get()`, or `sleep()`. On shutdown, the server closes child Channels before calling `traffic.release()`, then shuts down the `ScheduledExecutorService`.

### 10.7. Example Limitations

This is a lab: it omits authentication, tenant quotas, TLS handshakes, idle timeouts, schema parsing, and protocol versioning. Length framing merely makes `ByteBuf` throttling easy to see. Production requires a global connection admission cap, failure response policies, timeouts, resource monitoring, and transport/TLS security.

## 11. Netty Client Sending One Frame at a Time to Observe Speed

A simple client can send a new frame **only after** receiving the echo of the prior frame. This avoids generating thousands of in-flight writes while measuring bandwidth and highlights how shaping increases round-trip time.

### 11.1. ShapingLoadClient.java Code

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class ShapingLoadClient {
    private static final int PAYLOAD = 16 * 1024;
    private static final int COUNT = 20;

    public static void main(String[] args) throws Exception {
        EventLoopGroup group = new NioEventLoopGroup(1);
        CompletableFuture<Long> result =
            new CompletableFuture<>();
        Channel channel = null;

        try {
            channel = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frameDecoder",
                                new LengthFieldBasedFrameDecoder(
                                    PAYLOAD + 4, 0, 4, 0, 4))
                            .addLast("frameEncoder",
                                new LengthFieldPrepender(4))
                            .addLast("bench",
                                new SequentialEchoClient(result));
                    }
                })
                .connect("127.0.0.1", 9111)
                .sync() // Main thread.
                .channel();

            long elapsedNanos =
                result.get(60, TimeUnit.SECONDS);
            System.out.println("Echo count: " + COUNT);
            System.out.println("Elapsed seconds: "
                + elapsedNanos / 1_000_000_000.0);
        } finally {
            if (channel != null) {
                channel.close().syncUninterruptibly();
            }
            group.shutdownGracefully().syncUninterruptibly();
        }
    }

    static final class SequentialEchoClient
            extends SimpleChannelInboundHandler<ByteBuf> {
        private final CompletableFuture<Long> result;
        private long startedNanos;
        private int responses;

        SequentialEchoClient(CompletableFuture<Long> result) {
            this.result = result;
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            startedNanos = System.nanoTime();
            sendNext(ctx);
            ctx.fireChannelActive();
        }

        private void sendNext(ChannelHandlerContext ctx) {
            ByteBuf data = ctx.alloc().buffer(PAYLOAD);
            data.writeZero(PAYLOAD);

            ctx.writeAndFlush(data)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf response) {
            if (response.readableBytes() != PAYLOAD) {
                result.completeExceptionally(
                    new IllegalStateException(
                        "Unexpected echo payload size"));
                ctx.close();
                return;
            }

            responses++;
            if (responses >= COUNT) {
                result.complete(
                    System.nanoTime() - startedNanos);
                ctx.close();
            } else {
                sendNext(ctx);
            }
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            if (!result.isDone()) {
                result.completeExceptionally(
                    new java.nio.channels.ClosedChannelException());
            }
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            result.completeExceptionally(cause);
            ctx.close();
        }
    }
}
```

### 11.2. How to Experiment

1. Run `ShapedFramedTcpServer` on loopback.
2. Run `ShapingLoadClient` once; observe elapsed time and zero errors.
3. Run multiple client processes or Channels to watch the global cap kick in.
4. Vary limits **in the test environment** and measure throughput after warm-up.
5. Try larger/smaller payloads and record p95/p99 latency.
6. Test clients stopping reads or disconnecting mid-stream to observe write future failures/cleanup.
7. Test 100–1,000 connections **strictly in controlled environments**; never flood production services.

Because this client waits for each prior echo before sending the next frame, throughput reflects `readLimit`, `writeLimit`, and round-trip latency combined. To measure raw egress throughput, build a streaming benchmark with bounded in-flight bytes and fairness control while keeping the EventLoop non-blocking.

## 12. TrafficCounter: Measuring Throughput and Queue State

`TrafficCounter` lets you inspect byte rates accounted by the handler:

```java
TrafficCounter counter = traffic.trafficCounter();

if (counter != null) {
    long inboundBps = counter.lastReadThroughput();
    long outboundBps = counter.lastWriteThroughput();
    long readTotal = counter.cumulativeReadBytes();
    long writeTotal = counter.cumulativeWrittenBytes();

    // Export aggregated metrics only; never log continuously
    // on every channelRead/write inside the EventLoop.
}
long queued = traffic.queuesSize(); // GlobalChannel handler.
```

Imports in a Java class reading the counter:

```java
import io.netty.handler.traffic.TrafficCounter;
import io.netty.handler.traffic.GlobalChannelTrafficShapingHandler;
```

### 12.1. Throughput Is Computed per Interval, Not Measured on the NIC

`lastReadThroughput()` and `lastWriteThroughput()` are bytes/second estimated over `checkInterval`. They can differ from TCP packet counters, TLS on-wire bytes, retransmissions, and NIC throughput. In the server above, the shaper sits **before the framing decoder** inbound and **after length prepending** outbound, so counters reflect framed TCP payload bytes excluding TCP/IP overhead.

### 12.2. Written Bytes May Reflect Logical Accounting Rather Than Physical Socket Writes

`TrafficCounter` also provides measurements like `getRealWriteThroughput()` in supporting Netty versions. Understand the distinction between accounted/submitted bytes and actual written bytes per algorithm/position, and cross-check with OS/network metrics during testing. Never name a metric `wire_nic_bps` if it comes from the application shaper counter.

### 12.3. Large Queues Are the Crucial Signal

A service whose `lastWriteThroughput` equals its limit while `queuesSize()` climbs steadily is **generating data too fast**. Traffic shaping is doing its job throttling egress, yet the application lacks strong enough backpressure. That calls for producer throttling, admission limits, or cutting accepted data volume.

## 13. Changing Limits at Runtime

Netty offers setters and `configure(...)` to update limits and intervals. For global+channel:

```java
// These are two separate limit axes:
traffic.configure(
    256 * 1024L, // new global write, bytes/s
    128 * 1024L, // new global read, bytes/s
    1000L);      // new interval

traffic.configureChannel(
    48 * 1024L, // per-Channel write cap
    24 * 1024L  // per-Channel read cap
);
```

### 13.1. Do Not Reconfigure Too Frequently

Writes scheduled prior to a config change can keep their old schedules. Thus new limits **do not apply instantaneously** across the entire queue. Never call `configure` every 10 ms to chase per-packet QoS—that adds overhead and hurts testability.

### 13.2. Different Limits for Different User Tiers

`GlobalChannelTrafficShapingHandler` applies the same channel limit across all Channels sharing that handler. If free and premium tiers differ, never simply call `configureChannel(...)` after a premium user logs in: that mutates the limit for **every Channel** sharing the handler. Use separate per-principal limiters/policies or cleanly partitioned handlers/ports with proper release, concurrency, and cross-tenant isolation.

### 13.3. Operational Control Plane

When pushing new configs from an admin/control plane:

- Validate limits are non-negative, use proper units, and exceed minimums required for heartbeats.
- Maintain config versioning, audit trails, and feature flags.
- Apply on an appropriate thread/context; avoid racing with shutdown.
- Monitor effective delay and pre-existing queued writes.
- Roll back if timeouts, queue pressure, or latencies breach SLOs.
- Never allow unauthenticated users to alter global limits via arbitrary messages.

## 14. Traffic Types That Should Not Be Shaped Blindly

### 14.1. HTTP/1.1 and WebSocket

Placed near TCP head, a traffic handler sees raw HTTP/WebSocket bytes (or decrypted TLS plaintext when placed after `SslHandler`) without understanding individual requests, users, or message boundaries. Under HTTP keep-alive, one Channel may carry multiple requests from the same or different sessions depending on design. WebSockets stay open for hours. The application must still bound message rates, sizes, authorization, and per-user queues.

For WebSocket PING/PONG and Close handshakes, overly low bandwidth or long queues can trigger heartbeat timeouts. Prioritize control messages or isolate policies if the protocol demands it so large uploads never starve control frames.

### 14.2. HTTP/2 Multiplexing

HTTP/2 carries many streams over one TCP connection. Parent-connection-level shaping caps **aggregate bytes** across all streams without distinguishing individual HTTP/2 streams, tenants, or requests. You must combine HTTP/2 flow-control windows, `MAX_CONCURRENT_STREAMS`, per-stream quotas, and application demand.

```text
One TLS/TCP HTTP/2 connection:
  Stream 1: large file download
  Stream 3: latency-sensitive request
  Stream 5: gRPC messages
Parent Channel TrafficShapingHandler:
  sees aggregate bytes, unaware of per-stream SLAs.
```

Never force a single traffic-shaping layer to handle all per-stream fairness.

### 14.3. TLS Handshake

Placing a shaper **before** `SslHandler` can delay ClientHello/handshake records and trigger handshake timeouts. Placing it **after** `SslHandler` is usually preferable when throttling decrypted application protocol bytes. Still, physical TCP egress carries encryption overhead; measure physical egress limits at the appropriate network/OS layer.

### 14.4. UDP Is Not Streaming TCP

Netty supports datagram transports, yet generic read suspension and write scheduling behave differently: delaying packets too long risks network/OS drops, and there is no TCP receive window. To cap UDP packets/s or bytes/s, design queues/drop policies around datagram boundaries and real-time needs rather than assuming a TCP shaper handles loss and retransmission fairly.

### 14.5. FileRegion and Zero-Copy

`FileRegion` can be size-accounted, yet a huge file region can cause delays/bursts; furthermore, `SslHandler` and `FileRegion` involve trade-offs because data must be encrypted. Chunking/`ChunkedWriteHandler`, buffer ownership, streaming caps, and write completion still require management.

## 15. Combining with Application-Layer Rate Limiting

An organization often needs multiple concurrent budgets:

| Type | Example | Where Enforced |
| --- | --- | --- |
| Connection-level | Max 10 Channels/user | Admission/auth layer |
| Message-level | Max 30 messages/s/user | Application token bucket |
| Byte bandwidth | Max 64 KiB/s/Channel | Traffic shaping |
| Global bandwidth | Total 512 KiB/s/server | Shared global+channel shaper |
| In-flight bytes | Max 128 KiB pending write/Channel | Hard reservation |
| Concurrent jobs | Max 4 in-flight operations/user | Semaphore/bounded executor |

When a user opens ten Channels, 64 KiB/s per Channel allows 640 KiB/s total unless capped per user. Across multiple pods serving a user, a shared handler per pod does not enforce a cluster-wide quota. Define exact scope in product contracts.

### 15.1. Policy When Quotas Are Exceeded

- **Pause/backpressure:** suited to pausable streaming producers.
- **Reject/HTTP 429 or 503:** suited to rejecting requests before doing work; never write status codes after an HTTP stream closed.
- **Close connection:** suited to abuse and simple demos, mindful of other streams in HTTP/2.
- **Drop low priority:** only when allowed by application semantics (e.g., best-effort telemetry); never arbitrarily drop financial or command data.
- **Bounded retries:** clients retry with backoff/jitter while avoiding retry storms across throttled clients.


## 16. Testing Shaping with EmbeddedChannel

`EmbeddedChannel` builds a pipeline and runs scheduled tasks without opening TCP sockets. It works well for verifying **handler wiring, ownership, queues, and futures**, yet is **not** a benchmark for real NIC/TCP throughput. Never assert exact millisecond shaping precision across JVM/Netty versions.

### 16.1. Time-Controlled Tests Instead of Thread.sleep

Netty `EmbeddedChannel` provides `freezeTime()`, `advanceTimeBy(...)`, and `runScheduledPendingTasks()` to drive the embedded event loop's clock. For a per-Channel handler, you can verify a large buffered write gets delayed and arrives in the outbound queue after advancing time and running scheduled tasks.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.traffic.ChannelTrafficShapingHandler;

import java.util.concurrent.TimeUnit;

public final class TrafficShapingEmbeddedTest {
    public static void main(String[] args) {
        ChannelTrafficShapingHandler shape =
            new ChannelTrafficShapingHandler(
                1024L, // write 1 KiB/s
                0L,    // inbound unlimited
                1000L);

        EmbeddedChannel ch = new EmbeddedChannel(shape);
        try {
            ch.freezeTime();

            ByteBuf input = Unpooled.buffer(8 * 1024);
            input.writeZero(8 * 1024);

            // Future may stay pending due to shaper delay.
            ChannelFuture future = ch.writeAndFlush(input);

            // Never sleep on the EventLoop. Drive EmbeddedChannel's
            // clock directly for testing.
            ch.advanceTimeBy(20, TimeUnit.SECONDS);
            ch.runScheduledPendingTasks();
            ch.runPendingTasks();

            ByteBuf delivered = ch.readOutbound();
            if (delivered == null) {
                throw new AssertionError(
                    "Expected shaped outbound buffer");
            }
            try {
                if (delivered.readableBytes() != 8 * 1024) {
                    throw new AssertionError("Payload corrupted");
                }
            } finally {
                // readOutbound transfers ownership to the test.
                delivered.release();
            }

            if (!future.isDone() || !future.isSuccess()) {
                throw new AssertionError("Write future not completed");
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

**Limitation:** This illustrates controlling `EmbeddedChannel`'s clock; exact scheduling algorithms can change across Netty versions, and tasks may require multiple cycles of `runScheduledPendingTasks`/`runPendingTasks` depending on the scenario. Do not assert an exact 8,000 ms delay; actual emission timing depends on `maxTime`, burst handling, and event-loop scheduling.

### 16.2. Testing Release When Channel Closes Early

Add a test case: send a large `ByteBuf` so the shaper queues it, close `EmbeddedChannel` **before** the scheduled write runs, then call `finishAndReleaseAll`; assert future failure/completion and zero lingering retained buffers. Never double-release `input` after `ch.writeAndFlush(input)`: ownership transferred to the pipeline.

### 16.3. Never Share One ChannelTrafficShapingHandler Across Two EmbeddedChannels

This is a misuse:

```java
ChannelTrafficShapingHandler perChannel =
    new ChannelTrafficShapingHandler(1024L, 1024L, 1000L);

// WRONG: perChannel keeps per-Channel state.
EmbeddedChannel a = new EmbeddedChannel(perChannel);
EmbeddedChannel b = new EmbeddedChannel(perChannel);
```

Properly create **two handler instances** or use a sharable global handler. Protect this convention with factory/initializer tests instead of discovering corrupted state/counters in production.

### 16.4. Testing Zero Limits

```java
EmbeddedChannel channel = new EmbeddedChannel(
    new ChannelTrafficShapingHandler(
        0L, 0L, 1000L));
```

Verify reads/writes still forward intact. Zero read/write limit means **unlimited**, not “allow 0 bytes.” This is a vital configuration test to ensure disabling shaping never accidentally blocks all traffic.

### 16.5. Server-Total Test: Multiple Channels Sharing One Handler

With `GlobalChannelTrafficShapingHandler`, create **one shared instance** and attach it to multiple `EmbeddedChannel`s; create/clean up the global counter scheduler separately. Verify counters/queues and close lifecycles, yet **never** extrapolate virtual `EmbeddedChannel` clocks into real-network aggregate bandwidth. Integration tests still require real sockets, concurrent loads, and wall clocks.

## 17. Testing Speed Over Real Sockets

To evaluate bytes/s, measure over **TCP loopback or a real network environment**. `EmbeddedChannel` does not simulate congestion windows, kernel buffers, TLS records, or slow readers.

### 17.1. Measurement Setup

1. Clarify the layer measured: app payload, Netty shaper bytes, TCP payload, or NIC bytes.
2. Use consistent, bounded payload sizes like 16 KiB, 64 KiB, 256 KiB.
3. Run one client first, then many concurrent clients; record connection count, memory, CPU, and latency.
4. Warm up JVM/allocators and measure long enough; the initial second can exhibit bursts.
5. Test `readLimit`, `writeLimit`, global caps, channel caps, and disabled mode.
6. Scale timeouts reasonably against bandwidth limits so measurements do not abort prematurely.
7. Measure actual bytes received by the **peer**, not just `writeAndFlush` calls.
8. Run tests in authorized, quota-bounded environments—never flood production.

### 17.2. Measurement Formulas

```text
throughputBytesPerSec =
    bytesReceivedByPeer / elapsedSeconds

throughputBitsPerSec =
    throughputBytesPerSec * 8

shaperQueueGrowth =
    queuedBytesAtEnd - queuedBytesAtStart
```

If 64 KiB/s per-Channel is configured yet the peer sees brief higher bursts, the handler is not necessarily broken: check measurement window, buffer size, `maxTime`, scheduling, and bytes already queued in Netty/OS. Average over multiple seconds alongside memory caps rather than a single instant.

### 17.3. Load Matrix

| Scenario | What to Verify |
| --- | --- |
| 1 Channel, tiny payloads | No excessive overhead/latency |
| 1 Channel, 64 KiB payloads | Per-channel write cap engages |
| 10 Channels, steady small payloads | Global cap engages |
| 100 Channels, mix of fast/slow clients | Fairness, memory, queue growth |
| Read-only limit enabled | Inbound slows down; business logic remains correct |
| Write-only limit enabled | Outbound slows down; pending bytes stay capped |
| Limit = 0 | Corresponding direction is unshaped |
| Runtime config change | Old schedules best effort; new traffic tracks new limit |
| Producer ignores `isWritable` | Queue can climb; hard cap must hold |
| Client closes mid-delayed write | Futures fail/clean up; zero leaks |
| TLS and gzip | Counter measures chosen layer, not confused with wire bytes |
| Max frame and tiny packets | Decoder/CPU/rate limiting are not bypassed |

### 17.4. Measurements Depend on the Environment

Linux native Epoll, Java NIO, TLS providers, OS TCP buffers, JVM GC, allocators, and MTU all shift throughput and latency. Never eyeball a limit and call it “passing” from one loopback run. Establish before/after baselines and explicit SLO targets.

## 18. Abnormal Scenarios to Handle

### 18.1. Slow Receiver

A client stops reading while the server keeps writing. Traffic shaping delays writes while kernel/TCP buffers also fill. If the producer keeps allocating `ByteBuf` and calling `writeAndFlush`, memory pressure climbs. Stop at a **hard pending-byte cap**, combining `isWritable()`/`channelWritabilityChanged` and deadlines. When exceeding policy, close/halt the stream, release data, and avoid infinite retries.

### 18.2. Slow Sender

A client sends the first byte of a length field and stalls. Read shaping does not stop slowloris/slow senders from pinning connections; add read timeouts, max frame sizes, header/body deadlines, and connection caps. If rate limits are set too low, the server can create slow-client timeouts **on itself**; align timeouts with bandwidth tiers.

### 18.3. Bursts After Idle Periods

After idling, counter/time-delta math can let an initial write pass faster than subsequent writes. Never claim traffic shaping enforces strict per-millisecond smoothing. If steady pacing is mandatory, split chunks and drive production demand via schedules and hard budgets.

### 18.4. Queues Holding Thousands of Promises

Each pending write typically holds a message plus future/listener metadata. Even when total payload bytes look modest, thousands of tiny objects create GC pressure. Cap both **pending message count** and **pending bytes**. Request-rate limiters remain essential when payloads are tiny.

### 18.5. Executor Shut Down Before the Handler

If the scheduler shuts down while a shared global shaper is active, periodic counters stop updating and scheduled tasks/cleanup may behave unexpectedly. Close Channels, release the handler, then shut down your application-owned scheduler, and test shutdown/timeout paths.

### 18.6. Two Controllers Pausing Reads Together

A traffic shaper may suspend reads while a business queue also requests `AUTO_READ=false`. If business code flips `AUTO_READ=true` when its queue empties while the shaper still needs to pause, it can bypass quotas or cause erratic reads. Design a coordinator for pause reasons and test concurrency/ordering.

### 18.7. HTTP/2 or WebSocket Multiplexing/Streams

A single TLS/TCP connection can carry many logical requests/streams. Per-Channel shaping limits total parent Channel bytes rather than guaranteeing per-HTTP/2-stream fairness. With WebSockets, one user can open many Channels to multiply per-channel limits. Add per-principal/stream traffic policies and cap connection counts.

## 19. Security and Resource Abuse Prevention

Traffic shaping can become a DoS vector **if enabled without memory/deadline limits**: attackers trigger low-value writes, causing the server to queue large writes and retain `ByteBuf`s far longer than usual.

### 19.1. Defense in Depth

```text
Admission controls:
  max connections + max handshakes + rate limit
        ↓
Protocol validation:
  frame/header/body max + content checks
        ↓
Application quotas:
  principal/tenant requests per second
  bounded concurrent jobs
        ↓
Traffic shaping:
  read/write bytes per second
        ↓
Output memory:
  per-Channel pending bytes + global hard budget
        ↓
Deadlines and cancellation:
  close/release/hard timeout
```

### 19.2. Read Shaping Does Not Replace Max Decoded Size

Compressed wire data may be tiny yet decompress hugely. If the shaper measures compressed bytes, it cannot stop JSON gzip bombs or HTTP decompression CPU exhaustion. Enforce decoded body size caps, compression ratio/time budgets, and parser limits at the application layer.

### 19.3. Never Use Raw Channel IDs or User Input as Metric Labels

An attacker opening many connections can explode per-Channel metric label cardinality indefinitely. Collect histograms/aggregates by service, protocol, and traffic tier/tenant class (low cardinality); avoid per-connection ID, IP, request ID, or raw URL labels. Measure message-size distributions and queue pressure without logging sensitive payloads or credentials.

### 19.4. Fairness Across Different Users

If user A opens 20 Channels while user B has 1, 64 KiB/s per Channel does not enforce per-user fairness. Cap connection counts per user, set user/tenant quotas, and use priority policies. Never expose unauthenticated config messages letting clients adjust shared global caps.

## 20. Metrics and Observability

| Metric | Meaning |
| --- | --- |
| `traffic_shaping_read_bytes_total` | Inbound bytes accounted at shaper |
| `traffic_shaping_write_bytes_total` | Outbound bytes accounted at shaper |
| `traffic_shaping_read_throughput_bytes_per_second` | Read rate from counter |
| `traffic_shaping_write_throughput_bytes_per_second` | Write rate from counter |
| `traffic_shaping_queued_bytes` | Bytes waiting inside shaper |
| `traffic_shaping_writable_channels` | Writable Channel count |
| `traffic_shaping_unwritable_duration_seconds` | Duration spent in pressure state |
| `app_pending_write_bytes` | Application-managed hard pending bytes |
| `app_pending_messages` | Queued business message count |
| `netty_write_future_latency_seconds` | Pending duration of write futures |
| `netty_direct_memory_bytes` | Direct memory/allocator pressure |
| `eventloop_task_delay_seconds` | EventLoop lag |
| `server_connections_active` | Active Channel count |
| `requests_rejected_total{reason=...}` | Admission/limit rejections |
| `response_latency_seconds` | p95/p99 response latency |
| `traffic_config_version` | Applied policy version |

These metric names are **suggested telemetry**, not auto-exported by Netty. `TrafficCounter` exposes `lastReadThroughput()`, `lastWriteThroughput()`, `cumulativeReadBytes()`, and `cumulativeWrittenBytes()`; export to Prometheus/Micrometer yourself.

### 20.1. Hitting the bytes/s Limit Does Not Mean Healthy

```text
lastWriteThroughput ≈ configuredLimit
queuesSize() climbing steadily
appPendingBytes climbing steadily
responseLatency p99 climbing
→ traffic shaping is working,
  but producer/admission is pushing faster than capacity.
```

A healthy system stays stable across **all** of throughput, queue size, memory, latency, error rate, and resource cleanup. Lowering bandwidth limits during CPU/network overload does not solve every kind of overload.

### 20.2. Alert on Queue Growth and Unwritable Duration

If queues grow over consecutive intervals, alert or trigger admission controls before breaching hard caps. An abnormally long unwritable Channel indicates a slow client or blocked network. Never wait for OOM to discover a producer lacks backpressure.

### 20.3. Measuring the Gap Between Counter and NIC

A `TrafficCounter` at a pipeline position may exclude TLS record overhead, retransmissions, TCP ACKs, and Ethernet framing. To size physical link limits, compare against kernel/socket metrics or network monitoring. Never treat `lastWriteThroughput()` as exact NIC throughput.

## 21. Optimization and Fairness Balancing

### 21.1. Chunk Size

- Too small: callback/object/scheduler overhead and TCP overhead rise.
- Too large: big delays, post-wait bursts, memory retention, higher tail latency.
- Balanced: pick chunks suited to latency targets and bytes/s; benchmark 4 KiB, 16 KiB, 64 KiB, 256 KiB under representative workloads.

### 21.2. checkInterval

Intervals too short create frequent accounting updates; too long yields coarse samples and choppy pacing in some workloads. Pick a positive interval and measure on real releases/transports; 1000 ms is simply an easy-to-read baseline.

### 21.3. Global Cap vs. Channel Cap

If the global cap is too low relative to active channels, clients wait long even below individual ceilings. If per-channel caps are too high, one client can hog most of the global budget. Tune both from concurrency/workload measurements without assuming strict fairness.

### 21.4. Do Not Optimize Solely for Aggregate Mbps

Latency-sensitive small RPCs suffer if queued behind huge file downloads. Use traffic classes/priorities or separate Channels/endpoints, avoiding stacking multiple shaping handlers in one pipeline without clear semantics. Measure p95/p99 per request class.

### 21.5. CPU and GC Impact

Per-Channel shaping allocates counters/tasks/queue state per Channel; global shaping maintains shared accounting. At high connection counts, track scheduling overhead, heap/direct memory, GC pauses, and EventLoop lag. Never let concurrent connections grow unboundedly just because byte throughput is capped.


## 22. Troubleshooting Common Issues

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Set 64 KiB/s limit yet observe 64 MiB/s | Unit mistake / handler not sizing `ByteBuf` | bytes/s, pipeline order, size accounting |
| Per-Channel limit works yet server total soars | Used `ChannelTrafficShapingHandler` only | Switch to shared Global/GlobalChannel |
| “Global” has no cross-channel effect | Created a new Global handler per Channel | Single sharable instance across Channels |
| Handler share errors or cross-client state leaks | Reused `ChannelTrafficShapingHandler` | New handler per Channel |
| Stacked GlobalChannel with ChannelTraffic | Multiple shaping layers interfering | One strategy per pipeline |
| Shaping ignores DTOs | Handler sees unencoded type, size=-1 | Place after outbound byte encoder |
| TrafficCounter lower than NIC | TLS/TCP overhead/retransmissions | Identify measurement layer and OS metrics |
| High counter yet client receives little | Write queue, kernel/socket, or disconnect | Peer throughput, queues, failed writes |
| Measured rate shows brief bursts | Large chunks/check interval/maxTime | Benchmark longer windows, chunk smaller |
| P99 latency spikes after enabling shaping | Intentional queueing/delay or overload | Queue wait, response SLA, bandwidth tier |
| OOM despite low writeLimit | Producer keeps writing unboundedly | Hard quota + `isWritable`/resume |
| Channel permanently unwritable | Huge queue, shaper delay, or watermarks | Outstanding writes, `queueSize`, futures |
| Channel stops reading | `AUTO_READ` pause stuck | Coordinate pause reasons/resume |
| Client times out despite zero server errors | Bandwidth too low for deadline | Compute transfer time, adjust SLA |
| ByteBuf leaks after client disconnects | Retained buffer unreleased / cancel failure | Future cleanup, leak detector |
| Huge `FileRegion` causes bursts | Coarse granularity | Chunked streaming and size budget |
| Shaping bypassed by gzip/HTTP2 | Shaped at wrong layer | Pipeline order / codec composition |
| 429/503 fails to stop flood | Capped bytes only, not request rate | Per-principal request limiter |
| One user eats global cap via many Channels | Per-Channel != per-user | Admission/identity quotas |
| Executor keeps running after shutdown | Forgot `scheduler.shutdown()` | Shared handler lifecycle |
| Changed limit at runtime yet old queue still slow | Existing scheduled tasks are best effort | Observe drain/effective delay |
| CPU spikes due to accounting | Interval too short, too many channels | Profile scheduler/task overhead |
| Other HTTP/2 streams lag together | Parent connection shaping, shared queue | Per-stream flow control/priority |
| Slow clients hold connections forever | Missing idle/deadline timeout | End-to-end timeouts |
| `EmbeddedChannel` tests PASS yet real network FAILS | Missing TCP/TLS/kernel/peer | Integration tests, real timing |

### 22.1. Grouping Root Causes into Three Buckets

```text
Fails to shape:
  wrong handler scope, wrong pipeline position,
  msg size unknown, zero limit, wrong units

Shapes yet system overloads:
  unbounded producer, queues, pending writes,
  missing admission/timeout, too many connections

Shapes yet latency too high:
  bandwidth too low, chunks too large,
  checkInterval/maxTime, fairness/queueing
```

Do not “fix” low throughput by ripping out traffic shaping immediately if the real cause was an overly tight user quota. Conversely, never just bump `setMaxWriteSize` when queues overflow because producers ignore backpressure; that merely postpones OOM.

## 23. Pre-Production Checklist

Use the table below as a review template filled with concrete config and test evidence.

| Check | PASS Criteria | Evidence |
| --- | --- | --- |
| Traffic scope | Clear per-Channel / global / per-user scope | ADR/config |
| Units | bytes/s and milliseconds converted accurately | Unit tests / config validation |
| Handler instances | Per-channel created fresh; global shared | Pipeline inspection |
| Pipeline order | Shaper sees bytes at intended layer | ByteBuf tests |
| TLS/compression | Counter layer accurately documented | Integration metrics |
| Memory hard cap | Admission/reservation enforced before enqueue | Load/overload tests |
| Writability | Producers pause/resume properly | `channelWritabilityChanged` test |
| AUTO_READ | No controller re-enables reads against policy | Pause reason tests |
| Read/Write limits | Both directions independent and disable-able | Functional tests |
| Chunk sizes | Do not cause excessive bursts/latency | Benchmark |
| Global fairness | Many connections do not break SLO | Multi-client test |
| User fairness | One user with many Channels cannot bypass | Per-user quota test |
| Frame/body limits | Reject oversized input | Negative tests |
| CPU | Non-blocking EventLoop; bounded accounting | Profiling |
| Scheduler lifecycle | `release` then `shutdown` executor properly | Shutdown test |
| ByteBuf ownership | No leaks/double-releases | Leak detector / `EmbeddedChannel` |
| Timeouts | SLA compatible with shaping duration | Latency tests |
| Retries/cancellation | No retry storms/queue leaks | Fault injection |
| Observability | Measure queues, bytes/s, p99, memory, errors | Dashboards/alerts |
| Rollback | Feature flag and rollback plan ready | Canary drill |

### 23.1. Reviewable Configuration Example

```yaml
# DOCUMENTATION EXAMPLE: not a built-in Netty config file.
trafficShaping:
  mode: GLOBAL_CHANNEL
  writeGlobalBytesPerSecond: 524288
  readGlobalBytesPerSecond: 262144
  writeChannelBytesPerSecond: 65536
  readChannelBytesPerSecond: 32768
  checkIntervalMillis: 1000
  maxWriteDelayMillis: 2000
  maxQueuedWriteSignalBytes: 262144
  maxGlobalQueuedWriteSignalBytes: 2097152

applicationLimits:
  maxFrameBytes: 65536
  maxPendingOutboundBytesPerChannel: 131072
  maxInflightJobsPerChannel: 4
  maxConcurrentChannels: 1000
  requestDeadlineMillis: 30000
```

These YAML keys are **application-defined names**, not Netty config keys. Write code to parse, validate, and apply them to handlers; never assume creating this file automatically enables Netty shaping.

### 23.2. Rollout and Rollback

1. Measure baseline before enabling: throughput, latency, queues, direct memory.
2. Enable first in staging and a small canary.
3. Verify single-client, multi-client, slow reader, and mid-delayed-write disconnect.
4. Watch p99 latency and request deadlines, not just aggregate bytes/s.
5. Alert on sustained queue growth, writability pressure, and write future delays.
6. Ramp traffic gradually if memory/CPU show no regression.
7. To roll back, update config per policy; remember previously scheduled writes still carry delays—never drop queues/buffers unconditionally.
8. On service shutdown, drain/close Channels, then release shared handlers and shut down executors.

## 24. Hands-On Exercises

**Exercise 1 — Distinguishing Mechanisms.** Given four requirements: 20 requests/s/user, 64 KiB/s/connection, 10 connections/user, and 128 KiB pending output. Match each to rate limiter, traffic shaping, admission, or byte reservation.

**Exercise 2 — Choosing a Handler.** A TCP server has 100 clients wanting total ≤ 1 MiB/s and each client ≤ 128 KiB/s. Choose the appropriate Netty traffic shaping handler and explain why you must not instantiate a hundred global handlers.

**Exercise 3 — Units.** Convert 10 Mbit/s to bytes/s and MiB/s, explaining how TCP/TLS overhead makes NIC throughput differ from Netty payload counters.

**Exercise 4 — Zero Limit.** Use `ChannelTrafficShapingHandler(writeLimit=0, readLimit=0)` and verify there is no throttling while framing/echo still works.

**Exercise 5 — Pipeline Order.** Diagram inbound/outbound paths of `LengthFieldBasedFrameDecoder`, `LengthFieldPrepender`, and the shaper to count framed ByteBuf bytes. Explain why outbound handler order is the reverse of inbound.

**Exercise 6 — Netty Server.** Run `ShapedFramedTcpServer`, add `traffic.queuesSize()` and `lastWriteThroughput()` metrics, and observe while clients send sequentially.

**Exercise 7 — Multi-Client.** Run 2, 10, and 100 clients against the server; compare per-channel throughput, total throughput, queues, and latency.

**Exercise 8 — Slow Receiver.** Have a client read slowly or pause reading; confirm the producer never breaches the hard pending byte cap and write futures fail/clean up on Channel close.

**Exercise 9 — TrafficCounter.** Compare `lastWriteThroughput()` against actual bytes received by the peer; explain discrepancies due to TCP/TLS/framing and `checkInterval`.

**Exercise 10 — Best-Effort Config.** While writes are queued, call `configure(...)` and `configureChannel(...)`. Observe effective timing and prove previously scheduled writes can retain earlier delays.

**Exercise 11 — Buffer Size.** Compare shaping for 1 KiB, 16 KiB, 256 KiB, and 4 MiB messages at the same bytes/s. Measure bursts, queue delays, and p99.

**Exercise 12 — ByteBuf Ownership.** Replace `msg.retainedDuplicate()` with unretained `msg` inside `SimpleChannelInboundHandler`, catch the bug using tests/leak detector, then fix it.

**Exercise 13 — Overload Policy.** When Channel is unwritable, compare three responses: pause producer, return error/close, drop best-effort telemetry. Use only semantics-preserving approaches.

**Exercise 14 — AUTO_READ.** Write a coordinator for two reasons: traffic shaping read suspension and full application queue. Ensure reading never resumes while either reason remains active.

**Exercise 15 — HTTP/2.** One connection carries three HTTP/2 streams with different deadlines; explain why parent-channel bandwidth caps cannot ensure fairness and how to add stream-level policies.

**Exercise 16 — WebSocket.** One user opens many connections sending tiny messages rapidly. Prove per-Channel bytes/s is insufficient against a message-rate flood.

**Exercise 17 — TLS and Compression.** Place the shaper before/after `SslHandler` in a lab; analyze what data the counter sees and handshake-delay risks. Test gzip responses and compare compressed byte counts.

**Exercise 18 — Global Across Pods.** Three server instances each have a 1 MiB/s global cap. Design a server- or gateway-wide quota when the entire cluster total must stay at 1 MiB/s.

**Exercise 19 — Cleanup.** Close a Channel mid-delayed-write; verify future completion, ByteBuf release, and zero task leaks. Shut down the global handler and scheduler in proper order.

**Exercise 20 — SLA Service.** With a 2 MiB response, 64 KiB/s per-Channel limit, and 10-second deadline, explain why the SLA is mathematically unreachable and propose an alternative policy.

**Exercise 21 — Security.** Design limits for tiny-message floods, compressed body expansion, many-connections attacks, and slow clients; identify which parts shaping solves.

**Exercise 22 — Dashboard.** Collect throughput, queues, pending bytes, active channels, unwritable duration, memory, p99 latency, and rejects; define queue-growth alerts before OOM.

## 25. Self-Check Questions

1. How does traffic shaping differ from backpressure?
2. Is `Channel.isWritable()` a hard bandwidth limiter?
3. Are `writeLimit` and `readLimit` measured in bytes/s or bits/s?
4. Is `checkInterval` an accounting period or a hard sliding-window limit?
5. Is `maxTime` the same as an application request timeout?
6. Does `writeLimit=0` stop all writes completely?
7. When do you choose `ChannelTrafficShapingHandler`?
8. Why must a single `ChannelTrafficShapingHandler` never be shared across Channels?
9. Does `GlobalTrafficShapingHandler` cap one JVM or the whole cluster?
10. When should you use `GlobalChannelTrafficShapingHandler`?
11. Why avoid stacking another per-Channel handler in a GlobalChannel pipeline?
12. Why must the shaper see `ByteBuf` instead of an unencoded POJO?
13. Are `ByteBufHolder` and `FileRegion` size-accounted?
14. Does `LengthFieldPrepender` sit before or after the shaper on outbound to count frame header bytes?
15. Why do TCP payload bytes differ from TLS on-wire bytes?
16. Does `setMaxWriteSize` strictly prevent the application from writing more?
17. Why can a server still OOM despite a small `writeLimit`?
18. What should `channelWritabilityChanged` do for a streaming producer?
19. What happens if a producer forgets to resume when the Channel turns writable again?
20. Why must toggling `AUTO_READ` be coordinated across controllers?
21. Why doesn't read shaping replace frame/body size limits?
22. Does a successful write future prove the peer processed the message?
23. Why retain an inbound `ByteBuf` before forwarding outbound via an async pipeline?
24. When do you call `release()` on a global shaping handler?
25. Does handler `release()` shut down the scheduler automatically?
26. Which exact bytes does `TrafficCounter.lastWriteThroughput()` measure?
27. Why measure queued bytes, pending messages, and memory alongside throughput?
28. Why might two clients with identical per-channel caps still not experience equal fairness?
29. How can a user with 20 Channels bypass a per-user quota?
30. Can `EmbeddedChannel` prove bandwidth hits exactly 64 KiB/s on the NIC?
31. When should you return errors/reject instead of delaying data further?
32. How does HTTP/2 stream flow control differ from parent Channel shaping?
33. What risks arise from placing a shaper before the TLS handshake?
34. With an 8 MiB response and 64 KiB/s limit, is a 5-second timeout feasible?
35. Which cleanup tests must PASS before enabling in production?

**Conclusion:** `ChannelTrafficShapingHandler`, `GlobalTrafficShapingHandler`, and `GlobalChannelTrafficShapingHandler` enable Netty to throttle **byte read/write rates** at connection or global scope. Pick the right handler and pipeline placement, use bytes/s units, budget for delays/bursts, and monitor `TrafficCounter`. More importantly, combine **hard application pending-byte budgets**, `isWritable()`, read pause/resume, request/message rate limiting, concurrency caps, timeouts, and `ByteBuf` ownership. A system that obeys its throughput limit while queues, memory, and latency grow unboundedly is still overloaded. Test wiring, timers, and ownership with `EmbeddedChannel`, then validate with real TCP/TLS integration tests and benchmarks.

## References

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — Traffic shaping package](https://netty.io/4.1/api/io/netty/handler/traffic/package-summary.html)
- [Netty 4.1 API — AbstractTrafficShapingHandler](https://netty.io/4.1/api/io/netty/handler/traffic/AbstractTrafficShapingHandler.html)
- [Netty 4.1 API — ChannelTrafficShapingHandler](https://netty.io/4.1/api/io/netty/handler/traffic/ChannelTrafficShapingHandler.html)
- [Netty 4.1 API — GlobalTrafficShapingHandler](https://netty.io/4.1/api/io/netty/handler/traffic/GlobalTrafficShapingHandler.html)
- [Netty 4.1 API — GlobalChannelTrafficShapingHandler](https://netty.io/4.1/api/io/netty/handler/traffic/GlobalChannelTrafficShapingHandler.html)
- [Netty 4.1 API — TrafficCounter](https://netty.io/4.1/api/io/netty/handler/traffic/TrafficCounter.html)
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html)
- [Netty 4.1 API — ChannelOutboundBuffer](https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html)
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty 4.1 API — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html)
- [Netty 4.1 API — LengthFieldPrepender](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldPrepender.html)
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [Netty — New and noteworthy in 4.0](https://netty.io/wiki/new-and-noteworthy-in-4.0.html)
