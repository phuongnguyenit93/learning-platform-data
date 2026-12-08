# Distinguishing TCP Flow Control from Application Load Control

> **Chapter:** Load Control  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous clients/servers with Netty, mastering `EventLoop`, `Channel`, pipeline handlers, codecs, TCP/UDP, `ByteBuf` management, reference counting, backpressure, TLS, and `EmbeddedChannel` testing without blocking the EventLoop.

An active TCP connection does not mean both applications can consume data at the same speed. A client may read slowly, a server may generate responses faster than the socket can transmit, a database may overload even while TCP receives bytes normally, or an application producer may allocate countless `ByteBuf` objects **before Netty even calls `write()`**.

When trying to fix this, learners often fall into one of two traps:

1. **“TCP already has flow control so the app needs no queue bounds.”** False: TCP only throttles byte flow between two TCP endpoints; it does not cap queues, tasks, or objects inside the application.
2. **“Just checking `Channel.isWritable()` tells me whether the client can handle more load.”** False: Netty evaluates Channel writability conditions (chiefly pending outbound bytes), which do not confirm the client read/processed requests or that the server has enough CPU/database capacity.

This topic distinguishes **TCP receive-window flow control**, **TCP congestion control**, **Netty I/O backpressure**, and **application-level admission/load control**, then combines them into a design with bounded memory, work, and time.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain TCP `rwnd` (receive window) and distinguish it from `cwnd` (congestion window).
2. Explain why TCP flow control protects socket receive buffers yet does not replace application queue and concurrency bounds.
3. Trace the chain: producer → application queue → Netty outbound queue → kernel send buffer → network → receive buffer → consumer.
4. Use `ChannelOption.AUTO_READ`, `ctx.read()`, and `channelReadComplete()` to throttle inbound demand without blocking the EventLoop.
5. Use `WriteBufferWaterMark`, `channel.isWritable()`, and `channelWritabilityChanged()` to pause/resume outbound producers.
6. Design byte-bounded queues, bounded task queues, concurrency caps, deadlines, and explicit overload policies.
7. Manage `ByteBuf` ownership accurately during pause, cancellation, drops, closes, and retries.
8. Distinguish write Future success, TCP ACKs, and application-level ACKs.
9. Test behavior under slow-reading peers, overloaded worker pools, and mid-flight disconnects.
10. Select per-layer metrics to avoid misdiagnosing bottleneck causes.

## 2. Four Distinct Mechanisms Coexisting on One Connection

| Mechanism | Question It Solves | Primary Signals | What It Does Not Cover |
| --- | --- | --- | --- |
| **TCP flow control** | *Does the receiver have enough receive-buffer space for more bytes?* | Advertised receive window (`rwnd`), ACK/window updates | Business app queues, DB pools, task executors; no guarantee client parsed data. |
| **TCP congestion control** | *How many in-flight bytes can the network path carry before congestion?* | Congestion window (`cwnd`), RTT, ACK/loss/ECN | DB/CPU and business requirements; application queue memory. |
| **Netty transport backpressure** | *Have local Channel outbound pending bytes or read demand crossed thresholds?* | `isWritable()`, `WriteBufferWaterMark`, `AUTO_READ`, `channelWritabilityChanged()` | All queues outside Netty, backend resources, remote app ACKs. |
| **Application-level load control** | *Does the app have CPU, workers, RAM, DB connections, and time for more work?* | Queue length/bytes, in-flight caps, token buckets, deadlines, rejections | Does not replace TCP retransmissions, receive windows, or congestion control. |

**These layers complement each other; they are not mutually exclusive.** A server with solid Netty watermarks can still OOM if producers allocate unbounded `byte[]`; conversely, strict task caps still face TCP slow-receiver issues on responses without outbound backpressure.

~~~mermaid
flowchart LR
    A["Client application"] --> B["Kernel TCP send buffer"]
    B --> C["TCP network<br/>rwnd + cwnd"]
    C --> D["Server kernel receive buffer"]
    D --> E["Netty Channel inbound"]
    E --> F["Application queue / worker pool"]
    F --> G["Response producer"]
    G --> H["Application outbound queue"]
    H --> I["Netty outbound buffer"]
    I --> J["Server kernel send buffer"]
    J --> K["Client TCP receiver"]
    K --> L["Client application"]
~~~

Flow control in **client → server** and **server → client** are two independent TCP streams inside one full-duplex connection. If one side reads slowly, it does not automatically stop the other side's CPU or worker pool from producing data.

## 3. How Does the TCP Receive Window (rwnd) Actually Work?

TCP sends **bytes**, unaware of request boundaries, protobuf messages, or Java objects. Each endpoint has a kernel receive buffer. The receiver advertises its *available receive window* in TCP headers so the sender knows how much unacknowledged data it may still send based on receiver buffer room.

~~~text
Client TCP sender                     Server TCP receiver
     | SEND DATA bytes 0..N                   |
     |--------------------------------------->|
     |                            receive buffer fills
     |<---- ACK + advertised window (rwnd) ---|
     | SEND within permitted window           |
     |--------------------------------------->|
     |                            application reads slowly
     |<---- ACK + smaller/zero rwnd ----------|
     | pause new data when window exhausted   |
     |<---- window update --------------------|
     | continue as permitted                  |
~~~

### What Happens When the Application Stops Reading?

If the server stops draining its kernel receive buffer, free space shrinks; TCP advertises a smaller or zero window. A compliant sender slows/pauses emitting **new bytes** via receiver-side flow control and probes the window when needed. This is an **indirect effect**: Netty reads less → kernel receive buffer drains slower → `rwnd` shrinks → TCP sender is throttled.

Yet you cannot claim “turning off `AUTO_READ` stops the peer immediately” because:

- Bytes are already in flight or sitting in send/receive buffers.
- Kernel and TCP window updates happen asynchronously.
- Network latency, ACKs, window scaling, and socket buffers delay feedback.
- Pipelines/decoders may already hold inbound bytes or have emitted multiple frames.
- Some transports prefetch, batch, or have already read frames that business logic has not processed yet.

**TCP flow control protects receive buffers under TCP rules**; it sets no hard cap on `ArrayDeque<Request>`, `ExecutorService` queues, pending `CompletableFuture`s, or application `ByteBuf`s.

### Does Zero Window Mean a Broken Connection?

No. Zero window can be a normal state while a receiver temporarily lacks room; TCP uses window probes to detect when the window reopens. However, a prolonged zero window can signal an application is hung, not reading, or unable to keep up. Inspect OS/TCP metrics and request processing rather than assuming every stall is packet loss.

## 4. Congestion Window (cwnd) Is About the Network, Not App Queues

TCP congestion control reacts to path conditions (RTT, loss, ECN, ACK pacing, and algorithms like CUBIC/BBR depending on OS). Senders are typically constrained by two limits simultaneously:

\[
\text{bytes in flight} \ \lesssim \ \min(\text{rwnd},\ \text{cwnd})
\]

Conceptually (actual implementations and algorithms are more intricate), **`rwnd` comes from the receiver**, whereas **`cwnd` is maintained by the sender to control congestion**. Neither equals active jobs in the application.

| Observation | Which Mechanism Might Apply? | What Not to Jump to Concluding |
| --- | --- | --- |
| Client reads slowly; kernel receive buffer fills | Small/zero `rwnd` | “The network has packet loss.” |
| Path suffers loss, RTT rises | `cwnd`/congestion control | “Client business code is slow.” |
| DB pool out of connections | Application overload | “TCP `rwnd` will protect the DB.” |
| `Channel.isWritable()==false` | Netty outbound pending bytes or user-defined writability | “TCP receiver advertised window 0.” |
| Write Future succeeds | Local outbound write completed per transport | “Peer processed the response in app logic.” |

### Bandwidth-Delay Product Example

An ideal 100 Mbit/s link with 100 ms RTT has a bandwidth-delay product of about 1.25 MB. That illustrates bytes in flight needed to fill the pipe, **not** a recommendation to set app queues to 1.25 MB or Netty watermarks equal to BDP.

In operations, memory and latency budgets must be computed from connection counts, message sizes, concurrent requests, TLS overhead, and consumer speed—never let a single TCP calculation dictate your entire load policy.

## 5. Queue Map: Where Are the Bytes Sitting?

~~~text
APPLICATION (server)
  Producers / DB / file / scheduler
       |
       v
  [A] App queue: byte[], DTO, unwritten ByteBuf
       |  Bounded by APP_QUEUE_MAX_BYTES + task budget
       v
  ctx.write(...) / ctx.writeAndFlush(...)
       |
       v
  [B] Netty outbound pipeline / ChannelOutboundBuffer
       |  WriteBufferWaterMark, Channel.isWritable()
       v
  [C] Kernel socket send buffer
       |  TCP cwnd/rwnd + retransmission
       v
  [D] Network / remote kernel receive buffer
       |
       v
  [E] Remote app input queue / decoder / processing
~~~

| Region | Managed By | Related Signals | Application Responsibility |
| --- | --- | --- | --- |
| A | Application | Queue count/bytes, work admission, deadlines | Bound, cancel, and release buffers on drop/close. |
| B | Netty/Channel outbound | `WRITE_BUFFER_WATER_MARK`, `isWritable()`, write Future | Obey backpressure; **do not double-release** handed-off messages. |
| C | Kernel TCP | `SO_SNDBUF`, socket/TCP telemetry | Do not assume Netty pending bytes include bytes already accepted by kernel. |
| D | TCP/network | `rwnd`/`cwnd`, RTT, loss, retransmits | Observe via OS/network; not directly controlled by Java queues. |
| E | Remote app | Application ACKs or protocol feedback | Design explicit ACKs if processing confirmation is needed. |

When the application calls `ctx.writeAndFlush(buffer)`, it **transfers reference ownership** to the outbound pipeline, yet still cannot assume the peer received the bytes. When the write Future succeeds, Netty/transport finished its write step per contract; the peer might not have read the bytes yet, or might reset immediately after.

## 6. Backpressure Differs from Rate Limiting and Load Shedding

These terms are related yet distinct:

| Technique | Action | When Appropriate |
| --- | --- | --- |
| **Backpressure** | Producer slows/pauses to match downstream capacity, then resumes. | Demand protocols, bounded queues, writable/capacity signals exist. |
| **Admission control** | Prevents new work from starting when capacity is insufficient. | DB/worker pools reach thresholds; per-tenant quotas apply. |
| **Rate limiting** | Caps requests/bytes per unit time. | Fair use, tenant/API protection, preventing sustained bursts. |
| **Concurrency limiting** | Caps simultaneous in-flight requests. | High backend latency, large per-request memory. |
| **Load shedding** | Drops/rejects requests to keep the system alive. | Cannot wait; backlog reached its cap. |
| **Deadlines/timeouts** | Cancels overdue work. | Prevent hung tasks or prolonged retries. |
| **Circuit breaker** | Stops calling an erroring/overloaded dependency. | Protect backend and stop failure amplification. |

Setting `AUTO_READ=false` creates **inbound backpressure** by throttling TCP reads, yet if the application queue already holds too many requests, you still need admission, memory caps, and load shedding. Controls require transparent **overflow policies**: return `BUSY`/429/503 when protocol allows, send an app error, or close the Channel; never silently drop correctness-critical requests while pretending they succeeded.

## 7. Netty Inbound: AUTO_READ and read() Control Demand

`ChannelOption.AUTO_READ` specifies whether Netty keeps reading automatically when possible. Defaulting to `true`, I/O reads proceed automatically through the lifecycle. When set to `false`, the application invokes `ctx.read()` or `channel.read()` to request subsequent read turns.

~~~java
// Apply to child socket Channels, not just the listener:
server.childOption(ChannelOption.AUTO_READ, false);

// Or change at runtime on the Channel's EventLoop:
ctx.channel().config().setAutoRead(false);
ctx.read(); // Request one read cycle when capacity permits.
~~~

### One read() Does NOT Equal One Request

TCP is a byte stream. A single socket read may contain:

- Part of a frame needing further cumulation.
- One complete frame.
- Multiple complete frames back-to-back.

For example, one socket read feeding `"A\nB\nC\n"` into `LineBasedFrameDecoder` emits **three** inbound messages in the same `channelRead` cycle before `channelReadComplete()`. Therefore, an application must never write `AUTO_READ=false; ctx.read(); handle one request` without bounding the remaining queue.

### Controlling the Read Loop

~~~java
@Override
public void channelReadComplete(ChannelHandlerContext ctx) {
    if (hasInputCapacity()) {
        ctx.read(); // Continue reading while application has capacity.
    }
    ctx.fireChannelReadComplete();
}
~~~

`hasInputCapacity()` is an application check—queue bytes, in-flight tasks, deadlines, and global server limits—not just checking `isWritable()`. This snippet assumes `AUTO_READ=false` is set and all state mutations happen on the EventLoop.

**Note:** Disabling `AUTO_READ` on a parent Channel in HTTP/2 affects **every stream** on that connection, whereas HTTP/2 flow control has dedicated stream windows. Never blindly map a one-TCP-connection-one-request model onto multiplexing.

## 8. Netty Outbound: write() and flush() Do Not Send Immediately to the Peer

`ctx.write(msg)` submits an outbound message down the pipeline, typically into the pending outbound buffer **without flushing immediately**. `ctx.flush()` triggers flushing; `ctx.writeAndFlush(msg)` does both. Actual wire transmission depends on the EventLoop, kernel buffers, network, and TLS/codecs.

~~~java
ctx.write(responsePart1);
ctx.write(responsePart2);
ctx.flush(); // Send batch; avoid flushing per tiny byte/message.

// Or a single response:
ChannelFuture future = ctx.writeAndFlush(response);
future.addListener(done -> {
    if (!done.isSuccess()) {
        // Write error: classify, stop producer, clean app queue.
        ctx.close();
    }
});
~~~

Write Futures track the write operation, not **TCP ACKs from the peer** or application ACKs. Never wait with `future.sync()` or `future.await()` on the EventLoop; use listeners for async handling.

### WriteBufferWaterMark Is a Local Signal

`ChannelOption.WRITE_BUFFER_WATER_MARK` defines low/high thresholds:

~~~java
server.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024));
~~~

- Pending outbound bytes **exceed high watermark**: Channel can turn not writable.
- Pending bytes **drop below low watermark**: Channel can return to writable.
- The gap creates **hysteresis**, dampening rapid producer start/stop flapping.
- The metric is **Netty's estimated pending bytes**, not total process RAM, and does not fully include app queues or kernel send buffers.
- `isWritable()` can also be affected by user-defined writability flags/transports. Never assume “false always means high watermark.”

`channelWritabilityChanged()` signals state flips; producers should **stop emitting**, then **resume a bounded amount** when writable returns:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        resumeBoundedProducer(ctx);
    } else {
        pauseProducer(ctx);
    }
    ctx.fireChannelWritabilityChanged();
}
~~~

`resumeBoundedProducer` and `pauseProducer` are application logic, not built-in APIs. **Never treat `isWritable` as an atomic reservation:** it is a point-in-time state; right after checking, the Channel can close or turn unwritable.

## 9. Three Questions to Answer Before Limiting Load

Good backpressure design never starts by picking `64 KiB` or `AUTO_READ=false` by gut feel. Determine:

1. **Which resource is scarce?** Direct/off-heap RAM, CPU, DB connections, disk IOPS, outbound bandwidth, or downstream quotas?
2. **Which producer can slow down?** TCP peer, file reader, Kafka consumer, reactive Publisher, broadcast loop, or worker queue?
3. **What if it cannot slow down?** Reject requests, return retryable errors, drop per policy, cancel streams, close connections, or spill to durable backlogs?

A decision flow:

~~~mermaid
flowchart TD
    P["New data/work arrives"] --> C{"RAM quota + work capacity available?"}
    C -->|Yes| Q["Admit to bounded queue / process"]
    C -->|No| S{"Does producer support pause/demand?"}
    S -->|Yes| PAUSE["Pause producer; track resume point"]
    S -->|No| POL["Reject / shed / drop per protocol"]
    Q --> W{"Outbound Channel writable?"}
    W -->|Yes| WRITE["Write bounded batch + observe Future"]
    W -->|No| PAUSE
    WRITE --> END["Complete/cancel and return capacity"]
    PAUSE --> RESUME{"Capacity recovered?"}
    RESUME -->|Yes| Q
    RESUME -->|No| TIME{"Deadline/queue cap expired?"}
    TIME -->|Yes| POL
    TIME -->|No| RESUME
~~~

### Invariants to Maintain

- No unbounded queues just to “send later.”
- Hard cap on **app-owned bytes**, not just object counts.
- Service-wide cap on in-flight requests/jobs.
- Rejected/dropped/timed-out data gets a deterministic business outcome.
- Explicit **resume** signals so pausing never stalls reads/writes forever.
- Never block the EventLoop waiting for capacity.
- When a Channel closes, cancel work and release data **not yet handed off to Netty**.

## 10. Example 1: Inbound Demand Driven by Worker Pool Capacity

This example shows a line-based text TCP server. Each Channel has **at most one active business task**; decoders can emit multiple lines from one socket read, so the handler keeps an `ArrayDeque<String>` capped at 16 pending requests per Channel. `AUTO_READ=false` stops issuing **new** reads while busy without pretending it caps decoded messages to one.

The worker pool is a shared resource with a bounded queue. All state updates on `ChannelInboundHandler` run on the EventLoop; workers only compute a `String` result and post callbacks back to the EventLoop.

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;

final class DemandDrivenRequestHandler
        extends SimpleChannelInboundHandler<String> {
    private static final int MAX_QUEUED_REQUESTS = 16;
    private final ExecutorService workers; // Shared bounded pool.
    private final Deque<String> pending = new ArrayDeque<>();

    // These fields MUST ONLY be read/written on the Channel's EventLoop.
    private Future<?> currentTask;
    private boolean busy;
    private boolean closed;
    private boolean readOutstanding;

    DemandDrivenRequestHandler(ExecutorService workers) {
        this.workers = workers;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        requestReadIfReady(ctx); // Initial explicit read.
        ctx.fireChannelActive();
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        if (closed) {
            return;
        }
        if (pending.size() >= MAX_QUEUED_REQUESTS) {
            // One socket read can emit many lines even with
            // AUTO_READ=false. Never let the queue grow unboundedly.
            stopAndClose(ctx);
            return;
        }
        pending.addLast(request);
        pump(ctx);
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        // Previous socket read cycle finished; may issue new demand.
        readOutstanding = false;
        requestReadIfReady(ctx);
        ctx.fireChannelReadComplete();
    }

    private void pump(ChannelHandlerContext ctx) {
        if (closed || busy) return;
        String request = pending.pollFirst();
        if (request == null) {
            requestReadIfReady(ctx);
            return;
        }

        busy = true; // Covers both worker execution and response write Future.
        try {
            currentTask = workers.submit(() -> {
                String response;
                try {
                    response = doBusinessWork(request);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    postFailure(ctx);
                    return;
                } catch (RuntimeException failure) {
                    postFailure(ctx);
                    return;
                }

                try {
                    ctx.executor().execute(() -> {
                        if (closed || !ctx.channel().isActive()) {
                            return; // Drop late result; do not write.
                        }
                        ChannelFuture write = ctx.writeAndFlush(response);
                        write.addListener(done -> {
                            busy = false;
                            currentTask = null;
                            if (!done.isSuccess()) {
                                stopAndClose(ctx);
                            } else {
                                pump(ctx); // Next request or read again.
                            }
                        });
                    });
                } catch (RejectedExecutionException loopStopping) {
                    // EventLoop shut down: response is String, so GC handles it.
                }
            });
        } catch (RejectedExecutionException poolFull) {
            // Pool queue full: demo overload policy closes Channel.
            stopAndClose(ctx);
        }
    }

    private static String doBusinessWork(String request)
            throws InterruptedException {
        // Simulates blocking work strictly inside the worker pool.
        // Production: call backend with timeouts and cancellation.
        Thread.sleep(20);
        return "ACK:" + request + "\n";
    }

    private void postFailure(ChannelHandlerContext ctx) {
        try {
            ctx.executor().execute(() -> stopAndClose(ctx));
        } catch (RejectedExecutionException loopStopping) {
            // Channel/EventLoop shutting down; no Netty state left to update.
        }
    }

    private void requestReadIfReady(ChannelHandlerContext ctx) {
        if (!closed && ctx.channel().isActive()
                && !busy && pending.isEmpty() && !readOutstanding) {
            readOutstanding = true;
            ctx.read();
        }
    }

    private void cleanup() {
        if (closed) return;
        closed = true;
        readOutstanding = false;
        pending.clear(); // Strings are not reference-counted.
        Future<?> task = currentTask;
        currentTask = null;
        if (task != null) task.cancel(true);
    }

    private void stopAndClose(ChannelHandlerContext ctx) {
        cleanup();
        ctx.close();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cleanup();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        cleanup();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        stopAndClose(ctx);
    }
}
~~~

### Wiring the Pipeline and Shared Worker Pool (Netty 4.2)

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.nio.NioIoHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

// Create once for the server lifecycle, never per Channel.
ThreadPoolExecutor workers = new ThreadPoolExecutor(
    4, 4,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(128),
    new ThreadPoolExecutor.AbortPolicy());

EventLoopGroup bossGroup =
    new MultiThreadIoEventLoopGroup(1, NioIoHandler.newFactory());
EventLoopGroup workerGroup =
    new MultiThreadIoEventLoopGroup(NioIoHandler.newFactory());

ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childOption(ChannelOption.AUTO_READ, false)
    .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(32 * 1024, 64 * 1024))
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline()
                .addLast("framing", new LineBasedFrameDecoder(1024))
                .addLast("decode", new StringDecoder(StandardCharsets.UTF_8))
                .addLast("encode", new StringEncoder(StandardCharsets.UTF_8))
                .addLast("demand", new DemandDrivenRequestHandler(workers));
        }
    });

// Add bind + graceful shutdown of workers and both EventLoopGroups
// in server lifecycle. Never block EventLoop with sync()/await().
~~~

This snippet illustrates the **pipeline section**, not a full program with `main` and shutdown. Real applications hold `EventLoopGroup` references with clear lifecycles, close listening/child Channels, then call `shutdownGracefully()` on both groups and `workers.shutdown()` in `finally` or a lifecycle manager—never blocking inside an EventLoop.

### Analyzing Pros and Cons of the Example

- `MAX_QUEUED_REQUESTS=16` protects against a decoder emitting multiple lines in one read cycle; responses process sequentially per Channel.
- `ArrayBlockingQueue<>(128)` bounds **server-wide** worker backlog; `AbortPolicy` signals rejections cleanly.
- The handler never calls JDBC/blocking methods on the EventLoop, posting only Future completions to `ctx.executor()`.
- `busy` stays true until the write Future finishes, preventing a single Channel from emitting responses unchecked.
- `requestReadIfReady` issues new demand only when no task is active and the decoded queue is empty.
- On Channel close, task cancellation is requested; late `String` outputs are dropped without keeping `ByteBuf`s off-loop.
- Worker cancellation requires cooperation: `cancel(true)` does not guarantee immediately interrupting every blocking API; enforce deadlines/timeouts on DB/HTTP clients too.

**Limitations of the example:** Reading little on a Channel does not stop a client from sending buffered data; queue caps remain mandatory. A task with side effects cannot simply be rolled back as if never executed. When the pool is full, the demo closes; production may reply `BUSY` per protocol while avoiding creating new backlog just to send error responses.

## 11. Sizing Application Thresholds: Bytes, Not Just Message Counts

Bounding only message counts can fail if message sizes vary dramatically. For instance, 100 messages × 1 KiB is 100 KiB, whereas 100 messages × 2 MiB is 200 MiB. Especially with pooled/direct `ByteBuf`s, memory footprint may exceed readable bytes due to allocator overhead.

Sample application quotas:

| Quota | Illustrative Value | Why |
| --- | ---: | --- |
| Max request frame | 1 KiB | Bound decode size before business logic. |
| Per-Channel pending request count | 16 | Bound multiple frames emitted in one read. |
| Shared worker queue | 128 tasks | Protect when backend slows down. |
| Max concurrent workers | 4 | Protect CPU/DB connections. |
| Per-Channel outbound app queue | 256 KiB | Prevent slow-reading clients from pinning server RAM infinitely. |
| Netty outbound low/high watermark | 32/64 KiB | Local signal for outbound producers. |
| Request deadline | Per latency SLO | Prevent hung work or infinite retries. |
| Global active connections | Per capacity/OS | Bound per-connection resource usage. |

These figures are **illustrative guidance, not fixed defaults or recommendations**. Select numbers via load testing with realistic request/response sizes, measuring p95/p99 latency, GC/direct memory, EventLoop delay, worker saturation, and post-overload recovery.

### Approximate Memory Budget

\[
M_{\text{app}} \approx
\sum_{\text{channels}} M_{\text{pending app-owned}} +
\sum_{\text{tasks}} M_{\text{task state}} +
M_{\text{shared caches}}
\]

With 10,000 connections each allowed 256 KiB of queued data, **the nominal queue max alone** approaches 2.5 GiB, excluding Netty/kernel/TLS/allocator/request overhead. Hence beyond per-Channel caps you need a **global budget**.

Maintain a global budget using semaphores/weighted permits or atomic byte accounting, returning capacity accurately on completion, rejection, timeout, or Channel close. Per-Channel quotas without an aggregate budget can still OOM as Channel count grows.

## 12. Example 2: Outbound Producer with Bounded ByteBuf Queue

Suppose a server pushes notifications to a TCP client while the client reads slowly. The producer must neither call `writeAndFlush` for every notification regardless of outbound state nor buffer `ByteBuf`s unboundedly when `isWritable()==false`.

The handler below supports two pause signals:

- **Netty not writable:** waits for `channelWritabilityChanged` before draining again.
- **Application paused:** e.g. downstream quota or tenant policy; can resume via an explicit control call.

The handler's queue has a 256 KiB quota and a 8 KiB max chunk cap. All queue operations execute **on the Channel's EventLoop**; the handler consumes `ByteBuf` ownership upon `offerOnEventLoop` (including on rejection).

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

import java.util.ArrayDeque;
import java.util.Deque;

final class BoundedOutboundHandler extends ChannelInboundHandlerAdapter {
    private static final int MAX_CHUNK_BYTES = 8 * 1024;
    private static final long MAX_PENDING_BYTES = 256L * 1024;
    private static final int MAX_PENDING_MESSAGES = 64;

    // Only the Channel's EventLoop reads/writes these fields.
    private final Deque<ByteBuf> pending = new ArrayDeque<>();
    private long pendingBytes;
    private boolean draining;
    private boolean applicationPaused;
    private boolean closed;

    // Contract: caller must be on the EventLoop.
    // Handler takes ownership of buf if thread contract holds.
    void offerOnEventLoop(ChannelHandlerContext ctx, ByteBuf buf) {
        ensureEventLoop(ctx);
        int bytes = buf.readableBytes();

        if (closed || !ctx.channel().isActive()
                || bytes > MAX_CHUNK_BYTES
                || pending.size() >= MAX_PENDING_MESSAGES
                || pendingBytes + bytes > MAX_PENDING_BYTES) {
            buf.release(); // Not handed off; handler owns and releases.
            stopAndClose(ctx); // Demo: close when unable to accept more.
            return;
        }

        pending.addLast(buf);
        pendingBytes += bytes;
        drain(ctx);
    }

    void setApplicationPaused(
            ChannelHandlerContext ctx, boolean pause) {
        ensureEventLoop(ctx);
        if (closed) return;
        applicationPaused = pause;
        if (!pause) drain(ctx);
    }

    long pendingApplicationBytes() {
        return pendingBytes;
    }

    private void drain(ChannelHandlerContext ctx) {
        if (closed || draining || applicationPaused
                || !ctx.channel().isActive()) {
            return;
        }
        draining = true;
        boolean wrote = false;
        try {
            while (!closed && !applicationPaused
                    && ctx.channel().isActive()
                    && ctx.channel().isWritable()) {
                ByteBuf next = pending.pollFirst();
                if (next == null) break;

                pendingBytes -= next.readableBytes();
                // After ctx.write: ownership passes to Netty outbound pipeline.
                ChannelFuture future = ctx.write(next);
                wrote = true;
                future.addListener(done -> {
                    if (!done.isSuccess()) {
                        // Do not call next.release(): already handed to Netty.
                        stopAndClose(ctx);
                    }
                });
            }
        } finally {
            draining = false;
            if (wrote) {
                // Coalesce flush for writes in this drain turn.
                ctx.flush();
            }
        }
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        if (ctx.channel().isWritable()) {
            drain(ctx);
        }
        ctx.fireChannelWritabilityChanged();
    }

    private static void ensureEventLoop(ChannelHandlerContext ctx) {
        if (!ctx.executor().inEventLoop()) {
            // Caller still owns ByteBuf if this contract is violated.
            throw new IllegalStateException("Call on Channel EventLoop");
        }
    }

    private void cleanup() {
        if (closed) return;
        closed = true;
        ByteBuf buf;
        while ((buf = pending.pollFirst()) != null) {
            buf.release(); // ONLY un-handed-off queue items.
        }
        pendingBytes = 0L;
    }

    private void stopAndClose(ChannelHandlerContext ctx) {
        cleanup();
        ctx.close();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cleanup();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        cleanup();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        stopAndClose(ctx);
    }
}
~~~

### Using the Handler per Ownership Contract

When another EventLoop handler produces an outbound notification:

~~~java
BoundedOutboundHandler limiter =
    (BoundedOutboundHandler) channel.pipeline().get("outbound-limiter");
ChannelHandlerContext limiterCtx =
    channel.pipeline().context(limiter);

ByteBuf payload = channel.alloc().buffer();
try {
    payload.writeCharSequence("notification\n",
        StandardCharsets.UTF_8);
} catch (RuntimeException | Error error) {
    payload.release(); // Ownership not yet handed off.
    throw error;
}
limiter.offerOnEventLoop(limiterCtx, payload);
// Do not release payload again; limiter accepted ownership.
~~~

This snippet uses `Channel`/`ByteBuf`/`StandardCharsets` and assumes the handler is attached under `"outbound-limiter"` and invoked on the **EventLoop**. If the producer is a worker thread, never push `ByteBuf` through an **unbounded** EventLoop task queue before enforcing quota: overload merely moves into the task queue. Bound tasks/bytes **before posting to the EventLoop**, or use a synchronized bounded mailbox; ideally, workers post small immutable results (bounded `byte[]`) and **allocate `ByteBuf` only on the EventLoop** once capacity is verified.

### Guarantees and Limitations

1. `pendingBytes` counts only bytes in the **application** queue, excluding messages already passed to Netty outbound.
2. `isWritable()` reduces subsequent writes when Netty's high watermark is crossed; it is not a hard memory cap.
3. When the Channel closes or the handler is removed, `cleanup()` releases only buffers still remaining in `pending`.
4. After `ctx.write(next)`, Netty manages the reference; the write listener does not release `next` even if the Future fails.
5. `setApplicationPaused` illustrates an **application capacity signal** independent of TCP flow control.
6. Worker callers must manage thread boundaries and overflow themselves; the snippet intentionally fails fast if `offerOnEventLoop` is called off-EventLoop.
7. The demo closes the connection when the queue breaches its cap; production systems can reject, degrade quality, or drop ordered notifications per protocol—**never silently drop critical data**.

### Do Not Rely Solely on Channel.isWritable

In some transports or setups, outbound writes flush rapidly into the kernel send buffer and the Channel becomes writable again before the peer processes anything. Conversely, the app can run out of DB connections while outbound remains completely writable. To manage **total memory**, enforce global byte caps, producer admission, and consistent permit-release rules.

## 13. ByteBuf Ownership Across Backpressure Boundaries

The deciding rule is **who currently owns the reference?**

| Moment | Owner | On Close/Drop/Overflow |
| --- | --- | --- |
| Called `alloc().buffer()`, not handed off | Caller | Caller calls `release()` if not sending. |
| Valid `offerOnEventLoop(ctx, buf)`, still in `pending` | Application handler | Handler releases on discard/close. |
| Handler polls from queue, calls `ctx.write(buf)` | Outbound pipeline | Never release again in app handler/listener. |
| Decoder holds `ByteBuf` cumulation | Decoder/framework | Do not access/release decoder internals. |
| Offloading inbound `ByteBuf` to worker | Worker if `retain()`ed/copied | Release extra reference on every branch, including cancel. |
| Message received in `SimpleChannelInboundHandler<ByteBuf>` | Handler auto-releases after callback (by config) | Never double-release; retain/copy if kept past callback. |

**Wrong** example:

~~~java
ChannelFuture f = ctx.writeAndFlush(buf);
f.addListener(done -> {
    if (!done.isSuccess()) {
        buf.release(); // WRONG: outbound pipeline already took ownership!
    }
});
~~~

**Right** example:

~~~java
ctx.writeAndFlush(buf).addListener(done -> {
    if (!done.isSuccess()) {
        recordWriteFailure(done.cause()); // Metrics/logs + policy.
        ctx.close(); // App queue cleanup runs in channelInactive.
    }
});
// Never release buf after write.
~~~

`recordWriteFailure` is an application hook. Never treat every write failure as a critical server bug: peer resets/disconnects are normal events. If you want retries, retain/copy a separate reference **before handoff** and manage it per protocol; never reuse Netty's reference after write.

## 14. Why Outbound Pressure and Inbound Pressure Are Asymmetric

Full-duplex TCP lets each side send and receive independently, yet application-level pipelines can couple them:

~~~text
Server reads inbound fast -> generates responses -> outbound grows
                           |
                           v
               outbound not writable
                           |
             May need to slow inbound reads
                           |
               Channel.config.setAutoRead(false)
                           |
             When outbound writable / capacity returns
                           |
               setAutoRead(true) or ctx.read()
~~~

Actually there are at least **two** independent limits:

- **Inbound overload:** requests arrive faster than workers/DB can process. Reduce read demand, bound queues, enforce concurrency limits, return 429/503/BUSY if protocol permits.
- **Outbound overload:** responses/notifications generate faster than network/clients consume. Pause producers, bound outbound queues, use write watermarks, enforce deadlines/cancellation.

A service can hit both at once. For instance, a client fires 100 fast requests while reading responses very slowly: capping worker count alone fails if responses are huge; capping outbound alone fails if the database already executed thousands of requests.

### Should You Tie AUTO_READ to isWritable?

That is **a heuristic**, not a universal rule for every protocol. A simple echo server can pause reading requests when outbound turns unwritable to avoid producing more responses:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean canRead = ctx.channel().isWritable()
        && applicationHasInputCapacity();
    ctx.channel().config().setAutoRead(canRead);
    ctx.fireChannelWritabilityChanged();
}
~~~

`applicationHasInputCapacity` is a service policy. If capacity recovers while **writability does not flip again**, you need an independent resume path from worker completion/timers/capacity callbacks—otherwise the Channel stays paused forever. If you manually drive `ctx.read()` with `AUTO_READ=false` as in Section 10, **do not toggle `autoRead` arbitrarily from another handler**; a Channel needs one clear read-demand coordinator.

### Avoiding Circular Backpressure Deadlocks

Some protocols must read control/ACK frames to clear outbound state. If you **stop reading the entire Channel** when outbound becomes unwritable, you may block the very ACKs/control messages needed to resume the producer. Protocols like HTTP/2 (`WINDOW_UPDATE`), WebSocket Ping/Pong, or custom credit protocols require dedicated control-traffic handling. Never apply `!isWritable ⇒ AUTO_READ=false` blindly across all protocols.

## 15. Throughput Example: Healthy TCP Yet Overloaded Application

Suppose:

- A server receives 5,000 requests/second over TCP connections.
- Each request averages 50 ms of DB/CPU work.
- The worker pool permits at most 100 in-flight requests.
- Clients send small requests; TCP `rwnd` and `cwnd` both have plenty of room.

With arrival rate `λ` and service time `W`, **Little's Law** estimates steady-state concurrency needed:

\[
L \approx \lambda W = 5{,}000 \times 0.050 = 250 \text{ requests in flight}
\]

If the system's true sustainable concurrency at that latency is ~100, **arrivals exceed service capacity**; TCP continuing to ACK bytes will not speed up the database. Work queues grow until memory exhausts or timeouts fire unless admission, backpressure, or load shedding kicks in.

The fix is not blindly raising `SO_RCVBUF`; larger receive buffers merely let peers push **even more bytes before blocking**, leaving the DB bottleneck unchanged. You must:

1. Cap work queues and concurrency to match DB capacity.
2. Start throttling inbound `ctx.read()` as queues fill.
3. Reject early when unable to wait, returning protocol-appropriate status/errors.
4. Enforce request deadlines and cancellation.
5. Monitor latency and queue wait times, not just network throughput.

Little's Law is a **steady-state average relationship**; it does not prove peak throughput or pick exact worker counts when service-time distributions, retries, and priorities are complex.

## 16. Slow Consumer: Server Generates Data Faster Than Client Reads

A server pushes events to 1,000 clients. If one client freezes its UI or sits on a slow link, the producer may keep generating notifications every second. TCP throttles bytes on the socket, yet the server faces:

~~~text
App producer:       10 MiB/s
Client reads:        100 KiB/s
Net growth:        ~9.9 MiB/s, if app queues unboundedly

After 60 seconds:
  > 500 MiB accumulated for ONE slow client in a bad design.
~~~

Even when `Channel.isWritable()` flips false, producers do not stop on their own. The application must tie writability to data generation, bounded queues, and disconnect deadlines.

### Strategy by Data Type

| Data | When Client Is Slow | What to Strictly Avoid |
| --- | --- | --- |
| Balances/financial ops, transactional commands | Preserve order, idempotency/replay; reject or cleanly terminate session. | Silently dropping mandatory messages. |
| Market quotes / latest-state telemetry | Coalesce “latest value” per key if protocol allows. | Queuing all stale versions unboundedly. |
| Checkpointed log streaming | Pause upstream or send checkpoint/offset resume. | Losing offsets and claiming delivered. |
| Video/live updates | Drop lower-priority frames / adapt bitrate. | Forcing every client to get every frame via unbounded queues. |
| File transfers | Pause file reads when outbound is unwritable; bound chunk window. | Reading entire file into RAM before sending. |
| WebSocket feeds | Per-session queue cap; close if persistently slow (e.g., 1008/1013 per policy). | Sending reserved close code 1006 on the wire or resetting sockets carelessly. |

**No single strategy fits all messages.** Define explicitly whether messages may be dropped, coalesced, retried, or delivered strictly, plus ACKs if peer-processing confirmation is required.

## 17. HTTP/2, WebSocket, TLS, and UDP: Same Principles, Different Signals

### HTTP/2 Adds Protocol-Layer Flow Control

HTTP/2 multiplexes many streams onto one TCP connection. Beyond TCP `rwnd/cwnd`, HTTP/2 has **stream- and connection-level flow-control windows** for DATA frames. `Http2StreamChannel.isWritable()` tracks Netty stream-level writability; it does not replace managing connection/global buffers.

~~~text
HTTP/2 Stream A DATA ── stream flow-control A ──┐
HTTP/2 Stream B DATA ── stream flow-control B ──┼─ connection window
HTTP/2 Stream C DATA ── stream flow-control C ──┘        |
                                                  TCP socket
                                            TCP rwnd/cwnd
~~~

If you pause `AUTO_READ` on the **parent TCP Channel**, you can block incoming `WINDOW_UPDATE`/HEADERS/control frames from reaching the decoder, causing unwanted stalls. For HTTP/2, rely on per-stream/connection flow control, queues, and quotas, handling `WINDOW_UPDATE` via the API and letting control traffic flow.

### WebSocket Runs Over One TCP Connection

WebSocket frames lack built-in reactive demand/credit signals. If a client reads slowly, the server still needs bounded per-session outbound queues. Stopping reads on the whole Channel can make the app miss Close/Ping/Pong or ACKs, requiring balanced fairness and timeouts. When closing an overloaded session, perform a WebSocket Close handshake if the transport is still usable rather than trying to write Close onto a broken socket.

### TLS Adds Buffering and Handshake State

`SslHandler` encrypts/decrypts and can retain pending handshake or encrypted bytes. Application `Channel.isWritable()` does not capture the entire memory footprint of `SslHandler`, OpenSSL/native allocators, or kernel send buffers.

During a TLS handshake, peers must exchange handshake records. Pausing inbound before the handshake completes due to a misapplied quota state causes unnecessary timeouts. Place `SslHandler` at pipeline head, manage handshake timeouts separately, and throttle application data **only after** TLS/session state is established.

### UDP Differs from TCP

UDP lacks TCP `rwnd`, retransmissions, and default stream ordering. If a UDP receiver falls behind, the OS can **drop datagrams** without generating TCP-style backpressure to the sender. With Netty `DatagramChannel`, build rate limiting, bounded queues, loss policies, or application-level feedback if reliability is required. Never copy `AUTO_READ=false ⇒ peer slows down` from TCP to UDP.

## 18. Per-Layer Bottlenecks and Diagnostic Questions

| Symptom | What to Check First | Likely Appropriate Fix |
| --- | --- | --- |
| Kernel `rwnd` frequently 0 | Is app reading? Is EventLoop blocked? Receive buffers? | Remove blocking, read when capacity exists; investigate consumer rather than just enlarging buffers. |
| RTT/loss/retransmits climb | Network, `cwnd`, path congestion, NIC drops | Analyze TCP metrics/packet captures, congestion, routing. |
| Sustained `isWritable()==false` | Netty outbound pending bytes, slow peer, flush policy | Pause producer, cap queues, batch flushes, slow-client timeout. |
| `isWritable()==true` yet RAM climbs | Queues **before** Netty, workers, caches, large DTOs | Enforce byte-based app caps and global budgets. |
| Worker queue full | Slow service/backend or excessive arrivals | Admission/concurrency caps, scaling, trim work, shed load. |
| EventLoop CPU 100% | Blocking handler, heavy encode/decode, excessive callbacks | Profile EventLoop, bounded offload, remove busy loops. |
| `AUTO_READ=false` yet requests still fire | Frames already in decoder cumulation or multi-frame read | Bound queues/frames; drop 1-read = 1-message assumptions. |
| Connection hangs forever after pause | Missing resume event or control-plane deadlock | Ensure resume signals from workers/writability/timeouts. |
| TLS handshake timeouts spike | Wrong-layer read pause, TLS CPU, key exchange, transport | Never stall handshakes; tune timeouts and canary changes. |
| HTTP/2 streams stall | `WINDOW_UPDATE`/flow-control/exhausted windows | Inspect stream/connection windows and read policies. |
| Disconnects under backlog leak memory | App holding un-handed-off `ByteBuf`s | Clean up in `channelInactive`/`handlerRemoved`/cancellation. |
| Low CPU yet low throughput | Worker concurrency cap too tight, waiting on I/O/network | Measure queue wait, DB latency, socket metrics before tuning caps. |

### Do Not Assume “Lowest Watermark Is Best”

Watermarks set too low make producers toggle on/off frantically, hurting throughput and adding overhead; watermarks set too high raise latency, memory, and drain times. Tune empirically based on **active connection count, avg/p99 message size, bitrate, and memory budget**.

`SO_SNDBUF` and `SO_RCVBUF` configure OS-influenced socket buffers; enlarging them never substitutes for load shedding and can worsen latency/backlogs. `TCP_NODELAY` primarily affects Nagle/small-packet latency; `SO_KEEPALIVE` helps detect dead peers via the OS—**neither** replaces CPU/DB admission control.

## 19. Anti-Patterns Leading to Memory Leaks or High Latency

### Anti-Pattern 1 — Unbounded Queue When Not Writable

~~~java
if (!ctx.channel().isWritable()) {
    pending.add(response); // WRONG if ArrayDeque is uncapped.
}
~~~

Add `MAX_PENDING_BYTES`, a reject/coalesce/close policy, and cleanup on Channel inactive. If responses are `ByteBuf`, track buffer ownership until handoff or release.

### Anti-Pattern 2 — Waiting on TCP/Window via Thread.sleep on EventLoop

~~~java
while (!ctx.channel().isWritable()) {
    Thread.sleep(10); // WRONG: blocks EventLoop, stops I/O progress.
}
~~~

Correct approach: record pause state and resume inside `channelWritabilityChanged` or capacity callbacks; never spin or busy-wait.

### Anti-Pattern 3 — Leaving ThreadPoolExecutor with an Unbounded Queue

~~~java
ExecutorService workers = Executors.newFixedThreadPool(8);
// newFixedThreadPool uses an unbounded queue for waiting tasks.
~~~

Under uncontrolled arrival rates, task backlogs still grow. Use a bounded `ThreadPoolExecutor` or upstream semaphores/rate limiting and handle `RejectedExecutionException` explicitly.

### Anti-Pattern 4 — Only Setting AUTO_READ=false and Expecting Empty Queues

~~~java
ctx.channel().config().setAutoRead(false);
// WRONG if handler still accepts many decoded frames and pushes
// all of them into an unbounded application queue.
~~~

Correct approach: cap per-channel decoded messages, per-frame sizes, and global queue/task limits; guard inside the read loop itself.

### Anti-Pattern 5 — Re-Releasing ByteBuf After Write Failure

~~~java
ctx.writeAndFlush(buf).addListener(f -> {
    if (!f.isSuccess()) {
        buf.release(); // WRONG: ownership already passed to Netty.
    }
});
~~~

Correct approach: clean up **only app-owned pending buffers**; handed-off buffers are managed by the outbound pipeline.

### Anti-Pattern 6 — Locking Reads Across All HTTP/2 Streams

One slow stream forces parent `AUTO_READ=false`; other streams lose `WINDOW_UPDATE`/HEADERS and stall too. Fix: per-stream quotas, total connection budget, layered flow control, and prioritized control traffic.

### Anti-Pattern 7 — Treating Write Future Success as “Peer Processed”

TCP write Future success does not guarantee the client parsed or committed the response. If business semantics need confirmation, design application ACKs, sequence numbers, checkpoints/idempotency, and separate timeouts.

## 20. Testing Inbound: One Read Can Yield Multiple Messages

`EmbeddedChannel` lets you test decoder/handler logic without real sockets. This test deliberately packs three lines into a single inbound `ByteBuf`, proving you cannot rely on **one read = one request**.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

public final class MultipleFramesInOneReadTest {
    public static void main(String[] args) {
        List<String> seen = new ArrayList<>();
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(64),
            new StringDecoder(StandardCharsets.UTF_8),
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String message) {
                    seen.add(message);
                }
            });

        try {
            channel.config().setAutoRead(false);
            channel.writeInbound(Unpooled.copiedBuffer(
                "one\ntwo\nthree\n", StandardCharsets.UTF_8));

            if (!seen.equals(List.of("one", "two", "three"))) {
                throw new AssertionError("Expected 3 decoded frames: " + seen);
            }
        } finally {
            channel.finishAndReleaseAll();
        }
        System.out.println("Multiple frames from one buffer: PASS");
    }
}
~~~

**Testing limitation:** `EmbeddedChannel.writeInbound(...)` is **pipeline injection**, not an exact simulation of OS/Netty socket-read scheduling when `AUTO_READ=false`. This test confirms a decoder can emit multiple messages from **one input buffer**; demand mechanisms and TCP receive-window behavior must be verified via integration tests on real `NioSocketChannel`s.

## 21. Testing Outbound: Buffers Remaining in App Queue Must Release

The following test pauses **at the application layer** to guarantee a buffer remains in `pending`, then closes the Channel. It verifies ownership and cleanup without relying on OS timing or whether `EmbeddedChannel` flips writable false.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;
import java.nio.charset.StandardCharsets;

public final class BoundedOutboundCleanupTest {
    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static void closesAndReleasesUnsent() {
        BoundedOutboundHandler writer = new BoundedOutboundHandler();
        EmbeddedChannel channel = new EmbeddedChannel(writer);
        try {
            ChannelHandlerContext ctx = channel.pipeline().context(writer);
            writer.setApplicationPaused(ctx, true);

            ByteBuf queued = Unpooled.copiedBuffer(
                "pending\n", StandardCharsets.UTF_8);
            writer.offerOnEventLoop(ctx, queued);
            check(writer.pendingApplicationBytes() == 8,
                "Expected 8 bytes remaining in app queue");
            check(queued.refCnt() == 1, "Handler still owns queued buffer");

            channel.close();
            channel.runPendingTasks();
            check(writer.pendingApplicationBytes() == 0,
                "App queue must drop to 0 when Channel closes");
            check(queued.refCnt() == 0,
                "Un-handed-off buffer must be released");
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    static void resumesAndHandsOff() {
        BoundedOutboundHandler writer = new BoundedOutboundHandler();
        EmbeddedChannel channel = new EmbeddedChannel(writer);
        try {
            ChannelHandlerContext ctx = channel.pipeline().context(writer);
            writer.setApplicationPaused(ctx, true);
            ByteBuf queued = Unpooled.copiedBuffer(
                "ready\n", StandardCharsets.UTF_8);
            writer.offerOnEventLoop(ctx, queued);
            writer.setApplicationPaused(ctx, false);
            channel.runPendingTasks();

            Object sent = channel.readOutbound();
            try {
                check(sent instanceof ByteBuf, "Expected outbound ByteBuf");
                check(((ByteBuf) sent).toString(StandardCharsets.UTF_8)
                    .equals("ready\n"), "Unexpected payload");
            } finally {
                ReferenceCountUtil.release(sent);
            }
            check(writer.pendingApplicationBytes() == 0,
                "Queue must be empty after handoff");
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        closesAndReleasesUnsent();
        resumesAndHandsOff();
        System.out.println("Bounded outbound ownership: PASS");
    }
}
~~~

In the second test, once `readOutbound()` returns the `ByteBuf`, **the test** becomes owner and must release it in `finally`. Never release that buffer inside the handler's write listener. `finishAndReleaseAll()` cleans up any inbound/outbound messages still sitting in `EmbeddedChannel`.

### If You Want to Test Real Watermarks

An `EmbeddedChannel` can move outbound messages straight into its internal test queue without traversing real NIO socket send buffers, so never write tests assuming setting high watermark = 1 byte guarantees `isWritable()` turns false on every run. Run separate tests with real NIO servers/clients and a slow-reading client, paired with **deadlines** and metrics.

## 22. Integration Tests: Fast Senders, Slow Readers

Set up an NIO server and client on loopback, then run two scenarios:

### Scenario A — Inbound Flood with Slow Workers

1. Start the server with `LineBasedFrameDecoder`, `AUTO_READ=false`, a bounded worker pool, and the Section 10 handler.
2. Client sends many short lines back-to-back without waiting for responses.
3. Observe queue/worker utilization, rejected requests, and latency.
4. Confirm the app never holds unbounded messages: per-channel queues stay within caps, worker queue stays within configured bounds.
5. Once workers free capacity, the server resumes reading and processing if the connection remains open.
6. If overflow occurs, outcome matches close/error policy with zero OOM.

### Scenario B — Slow Reader During Server Push

1. Server pushes bounded chunks into `BoundedOutboundHandler`.
2. Client deliberately **skips `read()`** or reads very slowly for a deadline-bounded window.
3. Observe `Channel.isWritable()` and `channelWritabilityChanged()` events over time.
4. Confirm app `pendingBytes` stays within quota; if the queue fills, reject/close policy executes.
5. Client resumes reading; verify the queue drains gradually if the Channel stays active.
6. Disconnect client abruptly; confirm pending buffers/worker state clean up.
7. Repeat across many connections to verify the global memory budget, not just per-Channel bounds.

**Watch for non-determinism:** Large loopback kernel buffers can absorb small responses completely even when the client stops reading, so a test might **never observe `writable=false`** if total data is too small. Do not assert a fixed number of write failures or exact TCP zero-window timing. Measure backlogs, bytes, and RTT/windows via OS tools and use fixtures large enough to build real pressure.

### Observing TCP with OS Tools

In authorized environments, use `ss -tin` (Linux), `netstat`/OS tools, or `tcpdump`/Wireshark to inspect receive windows, send queues, retransmissions, and RTT. Those metrics live at a **different layer** from `Channel.isWritable()` or `pendingApplicationBytes()`. If captured traffic uses TLS, never try to guess plaintext DATA solely from TCP captures.

## 23. Metrics: Pinpointing the Real Bottleneck

Suggested per-layer dashboard:

| Group | Metrics | Operational Question |
| --- | --- | --- |
| TCP receiver | Advertised receive window, zero-window events, receive buffer | Has the receiver stopped draining its kernel buffer? |
| TCP sender/network | RTT, retransmits, `cwnd`, send queue | Does the path have congestion or loss? |
| Netty inbound | `AUTO_READ` state, read demand rate, decoder over-limit errors | Are we reading faster than we can process? |
| Netty outbound | `isWritable` state, outbound pending bytes, time not-writable | Are clients/network stalling pending writes? |
| Application per Channel | Pending app bytes, pending request count, oldest queued age | Are slow clients growing queues? |
| Application global | Total queued bytes, worker queue depth, active tasks, rejected tasks | Is the server exceeding memory/CPU/DB budgets? |
| Latency | Queue wait p95/p99, processing p95/p99, response latency | Which stage is adding overload latency? |
| Cancellation | Task cancels, deadline exceeded, buffer releases, channel closes | Is cleanup/cancellation completing? |
| Correctness | Retry counts, application ACK/sequence gaps | Are messages dropping, duplicating, or reordering? |

### Alerts Should Combine Multiple Signals

`isWritable=false` for a few milliseconds can be normal during bursts; do not page ERROR on every flip. Conversely, if app queues climb steadily, p99 latency spikes, and worker queues stay full, the system is overloaded **even while Netty reports `writable=true`**.

Improve accuracy by correlating TCP stats, Netty pending bytes, worker pools, and request latency. Never put request IDs, raw SNI/URIs, user IDs, or free-form exception messages into metric labels causing cardinality explosions.

## 24. Production Congestion Runbook

### Step 1 — Classify Before Tweaking Configs

Form one of these hypotheses:

- **Network congestion:** RTT/retransmits/`cwnd` show path slowness.
- **Slow receiver:** TCP `rwnd` shrinks, client stops reading, outbound backlog grows.
- **Application backend overload:** worker/DB queues full, request wait times climbing.
- **EventLoop starvation:** blocking callbacks/handlers, heavy decoders, EventLoop lag rising.
- **Pre-Netty memory pressure:** DTOs/ByteBufs/tasks piling up in app queues.
- **Protocol-level flow-control blockage:** HTTP/2 stream/connection windows or custom credits stalled.

Never crank up all socket buffers and watermarks as a default cure; that can **mask the bottleneck** and simply push OOM slightly later.

### Step 2 — Shed Ingress Load Quickly Without Blocking EventLoop

1. Lower ingress concurrency via admission/semaphores under overload.
2. Enforce request deadlines; cancel queued/expired work.
3. Pause/batch outbound producers via writability; halt large broadcasts to slow consumers.
4. For rejectable requests, return consistent errors paired with retry/backoff and idempotency policies.
5. For long-lived connections, shrink batch sizes or enforce quotas; terminate chronically slow clients per protocol.
6. Keep critical control traffic flowing where possible to avoid deadlocks.

### Step 3 — Preserve Memory and Ownership

Inspect **all three** backlog pools: app pending bytes, Netty pending outbound bytes, and worker task queues. Confirm every queue is capped, every buffer releases once, cancelled tasks drop heavy references quickly, and global budgets stay enforced as connections rise.

### Step 4 — Controlled Recovery

Once queues drop to safe levels, resume producers in batches rather than opening the floodgates all at once. Across multiple tenants/channels, use fair scheduling or per-tenant quotas so one fast client does not seize all capacity. Watch throughput and p99 latency **after** resuming, not just alive connection counts.

### Step 5 — Prevent Recurrence

Find root cause: buggy/non-reading clients, backend timeouts, retry storms, data bursts, uncapped frame sizes, arbitrary socket buffer tuning, or EventLoop blocking bugs. Add regression tests and alerts targeting that scenario.

## 25. Practice Exercises

1. **Distinguish `rwnd` and `cwnd`:** describe who maintains each window and what causes each to shrink, using a client → server diagram.
2. **Queue budget:** with 5,000 connections, each holding a 128 KiB queue plus 2,000 shared tasks × 32 KiB, estimate memory for **just those two queue pools**, excluding TLS/Netty/OS.
3. **`AUTO_READ`:** build a Netty line server with `AUTO_READ=false`, calling `ctx.read()` when queues empty and measuring read cycles.
4. **One read, many requests:** run `MultipleFramesInOneReadTest` and explain why request queue caps remain necessary.
5. **Bounded worker pool:** artificially inject 200 ms/task backend latency; cap at 4 workers and 128 waiting tasks, observing overload policy behavior.
6. **Rate limiting vs. backpressure:** enforce a per-tenant token bucket alongside bounded queues; explain why both are required.
7. **Slow reader:** write a client that pauses reading responses temporarily; track `isWritable`, app pending bytes, and TCP send queue where OS supports it.
8. **Ownership:** run `BoundedOutboundCleanupTest`; remove `cleanup()` temporarily and observe leaks with leak detection, then restore it.
9. **Application pause:** call `setApplicationPaused(ctx, true)` in the outbound handler; verify un-handed-off buffers and clean resume.
10. **Global quota:** open thousands of concurrent connections; add a global byte semaphore so aggregate pending memory never breaches budget.
11. **Cancellation:** close a Channel mid-worker execution; verify cancellation is requested and late output is never sent.
12. **HTTP/2:** open two streams on one TCP connection; stall one stream and verify flow control/windows/worker quotas for the other stream.
13. **WebSocket:** broadcast 10,000 messages/second, cap per-session queues, and design coalesce/drop/close policies.
14. **UDP:** compare slow-receiver behavior between TCP and UDP; propose an appropriate feedback mechanism if message loss is disallowed.
15. **Incident drill:** saturate workers, then progressively throttle arrivals, tune quotas, and resume; record before/after dashboards and trade-offs.

## 26. Self-Check Questions

1. **What does TCP `rwnd` protect?** The TCP receiver's byte intake capacity, mainly kernel buffer room.
2. **Who manages TCP `cwnd`?** The sender/congestion-control algorithm based on network path conditions.
3. **Does a small `rwnd` prove the DB server is overloaded?** No; dedicated app/backend metrics are needed.
4. **Why doesn't TCP flow control protect app queues?** TCP knows nothing about allocated Java objects, app queues, or DB caps.
5. **Does `AUTO_READ=false` guarantee each `ctx.read()` emits only one message?** No; one read can produce many decoded frames.
6. **Why do you still need queue caps with `AUTO_READ` disabled?** Frames may already sit in the kernel/decoder or multiple frames may emit in one read cycle.
7. **What does `Channel.isWritable()` reflect?** Local Netty/transport writability state, notably outbound pending buffers and user-defined flags.
8. **Does `WriteBufferWaterMark` hard-cap all process memory?** No; it excludes app queues, worker objects, and kernel buffers.
9. **Why set different low and high watermarks?** To create hysteresis, avoiding rapid producer start/stop oscillation.
10. **Does write Future success mean the peer application processed it?** No; processing confirmation requires application ACKs.
11. **May you call `Future.sync()` inside the EventLoop?** No; it blocks the EventLoop and risks deadlocks/high latency.
12. **When does the application release outbound `ByteBuf`?** Before handoff on reject/drop/close; after `ctx.write`, Netty owns the handed-off reference.
13. **Why is capping message count alone insufficient?** Message sizes vary and single buffers can be huge.
14. **Why combine per-Channel and global budgets?** Many Channels × queue cap can still exceed server RAM.
15. **What separates backpressure from load shedding?** Backpressure asks producers to slow down; shedding drops/rejects work when overloaded.
16. **What should happen when the worker pool queue fills?** Reject per policy, curb ingress/read demand, and never add an unbounded fallback queue.
17. **Why can toggling reads on `isWritable` deadlock?** It may block control/ACK frames needed to resume sending, especially in HTTP/2.
18. **Does HTTP/2 have its own flow control?** Yes, for DATA per stream and connection, separate from TCP flow control.
19. **Does WebSocket automatically ensure clients process messages on time?** No; per-session queue caps and app policies are required.
20. **Does a slow UDP receiver produce a TCP-style `rwnd`?** No; OS can drop datagrams, so reliability requires an app feedback protocol.
21. **What should you inspect when `isWritable=true` yet heap grows?** App queues, worker payloads, caches, allocations, and global budgets.
22. **Why is `Thread.sleep()` inside `channelRead` wrong?** It blocks the EventLoop serving multiple Channels, stalling I/O and raising latency.
23. **Which flow control solves an overloaded DB service?** TCP `rwnd` is not enough; you need app admission, concurrency caps, and bounded queues.
24. **Where do resume signals come from?** `channelWritabilityChanged`, worker completions, quota releases, timers/credit updates, or appropriate protocol signals.

## 27. Netty System Implementation Checklist

- [ ] Clearly distinguish `rwnd`, `cwnd`, Netty writability, and app capacity.
- [ ] Identify the primary bottleneck: network, remote reader, EventLoop, DB/CPU, or application queue.
- [ ] Configure sensible max frame/message sizes on decoders.
- [ ] Bound inbound queues by **count and bytes**; never assume 1 read = 1 message.
- [ ] Bound outbound application queues by **bytes and count**.
- [ ] Enforce global queued-bytes and in-flight-request budgets, not just per-Channel.
- [ ] Ensure worker executors have bounded queues and rejection/cancellation policies.
- [ ] Eliminate blocking I/O, busy-waits, and `Future.sync()` from EventLoops.
- [ ] Coordinate `AUTO_READ`/`ctx.read()` in one owner; never let two handlers fight over toggling.
- [ ] Pair every pause with a clean non-spinning resume signal.
- [ ] Ensure control/ACK traffic can progress in protocols that depend on it.
- [ ] Tune `WRITE_BUFFER_WATER_MARK` via load testing and telemetry, not blind copy-paste.
- [ ] Use `isWritable()` as a scheduling hint, not proof of remote processing.
- [ ] Distinguish `write`, `flush`, and successful write Futures.
- [ ] Release un-handed-off `ByteBuf` on reject/drop/cancel/close.
- [ ] Never double-release handed-off `ByteBuf` inside write listeners.
- [ ] Enforce deadlines and cancellation for backend tasks.
- [ ] Choose overload status/close/drop policies preserving protocol correctness.
- [ ] Instrument TCP, Netty, and app metrics at each respective layer.
- [ ] Include slow-reader and inbound-flood integration tests, not just `EmbeddedChannel`.
- [ ] Verify stability as connection counts climb and peers disconnect abruptly.

## 28. Official References

- [Netty 4.2 — `ChannelConfig`](https://netty.io/4.2/api/io/netty/channel/ChannelConfig.html): `setAutoRead`, `isAutoRead`, buffer/watermark settings.
- [Netty 4.2 — `ChannelOption`](https://netty.io/4.2/api/io/netty/channel/ChannelOption.html): `AUTO_READ`, `WRITE_BUFFER_WATER_MARK`, socket buffer options.
- [Netty 4.2 — `Channel`](https://netty.io/4.2/api/io/netty/channel/Channel.html): `read`, `isWritable`, `bytesBeforeUnwritable`, `bytesBeforeWritable`, and lifecycle.
- [Netty 4.2 — `ChannelOutboundBuffer`](https://netty.io/4.2/api/io/netty/channel/ChannelOutboundBuffer.html): pending outbound messages and writability (internal transport component; do not access directly in business code).
- [Netty 4.2 — `WriteBufferWaterMark`](https://netty.io/4.2/api/io/netty/channel/WriteBufferWaterMark.html): low/high watermark semantics.
- [Netty 4.2 — `ChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelInboundHandler.html) and [`ChannelHandlerContext`](https://netty.io/4.2/api/io/netty/channel/ChannelHandlerContext.html): `channelRead`, `channelReadComplete`, `read`, and pipeline events.
- [Netty 4.2 — `ChannelFuture`](https://netty.io/4.2/api/io/netty/channel/ChannelFuture.html): asynchronous write results, listeners, and avoiding blocking.
- [Netty 4.2 — `ByteBuf`](https://netty.io/4.2/api/io/netty/buffer/ByteBuf.html) and [`ReferenceCounted`](https://netty.io/4.2/api/io/netty/util/ReferenceCounted.html): retain, release, and ownership.
- [Netty 4.2 — `LineBasedFrameDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/LineBasedFrameDecoder.html): TCP framing and max frame size.
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html): in-memory pipeline unit testing.
- [RFC 9293 — Transmission Control Protocol (TCP)](https://www.rfc-editor.org/rfc/rfc9293): receive window, flow control, and TCP behavior.
- [RFC 5681 — TCP Congestion Control](https://www.rfc-editor.org/rfc/rfc5681): congestion window and classic congestion control; actual OS algorithms vary.
- [RFC 7323 — TCP Extensions for High Performance](https://www.rfc-editor.org/rfc/rfc7323): window scaling and TCP timestamps.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): stream/connection flow control and `WINDOW_UPDATE`.

> **Takeaway:** **TCP `rwnd` bounds bytes to protect receiver buffers; TCP `cwnd` bounds sending to match network conditions; Netty writability reflects local outbound queues; application backpressure/admission manages RAM, CPU, backends, and deadlines.** None of these layers replaces the others. For a Netty server to survive slow consumers and traffic bursts, use **bounded** queues, signaled pause/resume, clear `ByteBuf` ownership, and non-blocking EventLoop control flow throughout.
