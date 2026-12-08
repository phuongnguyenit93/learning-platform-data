# Pausing and Resuming Reads with autoRead or On-Demand read

A Netty server can read data from TCP faster than business logic can process it. For example, clients send 20,000 requests/second while workers can only write 8,000 requests/second to the database. If the handler keeps accepting, copying, and enqueuing every request, queues grow until heap/direct memory runs out, GC stalls, or the server OOMs. Netty provides two primary mechanisms to throttle **issuing new read operations on a Channel**: toggling `ChannelConfig.isAutoRead()`, and explicitly requesting reads via `Channel.read()` or `ChannelHandlerContext.read()`.

Both mechanisms govern **inbound read demand**, yet coordinate differently. `autoRead=true` lets Netty automatically continue reading cycles. `autoRead=false` lets the application control when `read()` is invoked. They are tools for building **backpressure**, not tools for deleting packets already in the kernel, not substitutes for system-wide quotas, and not replacements for TCP/HTTP/2 flow control.

This lesson belongs to the **Load Control** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. The module targets building asynchronous network clients/servers with Netty, understanding EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; practicing `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel`, and avoiding blocking the EventLoop. Here we focus directly on **pausing and resuming reads with `autoRead` or on-demand `read`**, including resource models, Java/Netty 4.x examples, tests, and caveats across TCP, TLS, HTTP/2, WebSocket, and UDP.

## 1. Why Throttle Inbound Reads?

A TCP connection has two directionally independent data streams:

~~~text
               Inbound direction
Peer TCP  ---------------------------->  Netty Channel
                                          |
                                          v
                                     Frame decoder
                                          |
                                          v
                                     Business handler
                                          |
                                          v
                                   Bounded work queue
                                          |
                                          v
                                      Backend

               Outbound direction
Peer TCP  <----------------------------  Netty Channel
~~~

If the remote peer produces faster than the backend consumes:

~~~text
Ingress rate = 12,000 messages/s
Service rate =  5,000 messages/s

Queue growth ≈ 7,000 messages/s

One minute:
  ~420,000 backlogged messages

If each message holds 2 KiB:
  ~820 MiB pending payload
  (excluding objects, queues, TLS, allocator, and copies)
~~~

**Example for intuition only:** real message sizes, concurrency, server workloads, and latencies vary. No amount of RAM can save an **unboundedly growing** queue if ingress continuously exceeds processing capacity.

A practical backpressure workflow must do three things:

1. **Admission:** accept new work only when budget allows.
2. **Pause:** stop proactively pulling more from the Channel when approaching danger thresholds.
3. **Resume:** once backlog drains, re-enable reading without losing signals or hanging the Channel permanently.

Calling `setAutoRead(false)` without a resume path turns backpressure into an **operational deadlock**. Resuming immediately when backlog drops by a single byte causes **flapping**—rapid on/off oscillation.

## 2. Three Layers to Distinguish: Network, Netty, and Application

~~~text
Remote sender
     |
     | TCP congestion/flow control
     v
NIC / kernel receive buffer
     |
     | OS notifies socket readable
     v
Netty EventLoop + Channel.read demand
     |
     | fireChannelRead(msg), channelReadComplete()
     v
Pipeline decoders, handlers
     |
     | application admission
     v
Worker queue / business storage
~~~

When `autoRead=false`:

- Netty can **stop automatically issuing subsequent read requests** from the Channel.
- Bytes already sitting in the kernel socket receive buffer **do not vanish**.
- Data already read into `ByteBuf`, held in decoder cumulation, or traversing the pipeline **still exists**.
- An in-progress read loop may still emit several messages before the pause takes effect.
- With TCP, if the application stops draining, receive buffers and TCP receive-window/transport behavior may slow the peer down over time.
- With UDP, peers have **no** TCP-style end-to-end flow control; the kernel may simply drop datagrams.
- An application-created downstream executor queue **does not stop** simply because Netty paused socket reads.

**Pausing reads is not cancelling requests.** Once a request has been accepted and scheduled as a task, the app must still complete, time out, or cancel it; pausing inbound reads only curbs new work fetched from the socket.

## 3. What Is autoRead in Netty?

`ChannelConfig` exposes two common APIs:

~~~java
boolean enabled = channel.config().isAutoRead();

channel.config().setAutoRead(false); // Stop new automatic reads.
channel.config().setAutoRead(true);  // Restore automatic reads.
~~~

For many Netty 4.x transports, `AUTO_READ` defaults to **true**. When enabled, Netty proactively sustains inbound reading according to transport readiness and rules. When disabled, the application can issue demand manually via `Channel.read()`/`ctx.read()`.

Re-enabling `autoRead=true` usually triggers/re-registers automatic reading per Channel implementation; **you do not necessarily need an extra manual read** as part of the auto-read model. Specific details depend on transport and Netty version, so test against your actual runtime.

### Configuring at Bootstrap

For a TCP server, configure **accepted child Channels**:

~~~java
ServerBootstrap bootstrap = new ServerBootstrap()
        .group(bossGroup, workerGroup)
        .channel(NioServerSocketChannel.class)
        .childOption(ChannelOption.AUTO_READ, false);
~~~

`childOption(...)` applies to child `SocketChannel`s. `option(ChannelOption.AUTO_READ, ...)` configures the parent listening Channel and **does not substitute** for `childOption`. Accidentally disabling reads on the listening Channel can affect accepting connections rather than merely pausing request bytes.

For a TCP client:

~~~java
Bootstrap clientBootstrap = new Bootstrap()
        .group(group)
        .channel(NioSocketChannel.class)
        .option(ChannelOption.AUTO_READ, false);
~~~

Remember that `AUTO_READ=false` from bootstrap means **the handler must actively call `read` once the Channel becomes active**. Without initial demand, the Channel may connect successfully yet receive zero application data.

### Disabling autoRead at Runtime

~~~java
if (tooMuchOutstandingWork) {
    ctx.channel().config().setAutoRead(false);
}

if (workloadIsHealthy) {
    ctx.channel().config().setAutoRead(true);
}
~~~

This illustrates the concept, not a complete admission controller: you need high/low thresholds, a single owner deciding pause/resume, accurate in-flight accounting, and cleanup when the Channel closes.

## 4. On-Demand Read: channel.read() and ctx.read()

When coordinating inbound demand manually, use:

~~~java
channel.read(); // Starts an outbound read event from ChannelPipeline tail.

ctx.read();     // Starts an outbound read event from ctx's position,
                // traveling through outbound handlers before ctx.
~~~

Even though `read()` sounds like a blocking byte-read method, in Netty it is **an asynchronous request** asking the Channel to perform a read operation when appropriate. It does **not** return a `ByteBuf` directly and is not equivalent to calling `InputStream.read()`.

Bytes/messages enter the pipeline via `channelRead(...)`, potentially followed by `channelReadComplete()` at the end of the read cycle.

~~~text
Application requests read()
       |
       v
Outbound read event through pipeline
       |
       v
Transport schedules/executes read
       |
       v
channelRead(msg #1)
channelRead(msg #2)
...
channelReadComplete()
       |
       v
Handler decides whether to request another read()
~~~

### One read() Does Not Equal One Message

This is the single most common misconception.

- One socket read can fetch **many TCP bytes**.
- One read batch can trigger multiple `channelRead(...)` callbacks.
- A `ByteToMessageDecoder` can emit multiple frames from the same cumulation buffer.
- One application frame may require multiple socket reads to finish decoding.
- Depending on `RecvByteBufAllocator`/read loop settings, callback counts vary.
- `read()` may wait for socket readiness; there is no guarantee callbacks fire immediately.

Therefore, “each `read()` admits only one request” **is not a Netty guarantee**. If business rules allow only one in-flight request, enforce an independent admission/queue guard; never build security or resource policies on one-read-one-message assumptions.

### Difference Between Channel.read and ctx.read

In Netty, `read` is an **outbound operation**. It travels **backward** through the pipeline (from tail toward head) through any `ChannelOutboundHandler` intercepting `read(ctx)`.

~~~text
Pipeline:
head -> SSL -> outboundReadObserver -> business -> tail

channel.read()
  tail -> business -> outboundReadObserver -> SSL -> head

businessCtx.read()
  business ctx -> outboundReadObserver -> SSL -> head
~~~

If the application has outbound handlers placed **after** the current context that need to observe read events, `ctx.read()` will **bypass** them. `channel.read()` starts from tail. Both ultimately ask the Channel to read if the read event propagates properly.

Use `ctx.read()` inside a handler when that matches the pipeline's design contract. Use `channel.read()` when requesting a read from outside a handler or when traversing the full outbound chain; still assign a single owner for read demand to avoid duplicate requests.

### ChannelOutboundHandler Can Also Intercept read

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;

final class ReadDemandObserver extends ChannelOutboundHandlerAdapter {
    private long readRequests;

    @Override
    public void read(ChannelHandlerContext ctx) throws Exception {
        readRequests++;
        ctx.read(); // Forward; do not swallow the read event.
    }

    long readRequests() {
        return readRequests;
    }
}
~~~

This hook counts **read requests**, not bytes received. Never use `read` call counts as an accurate proxy for throughput or message count.

## 5. What Role Does channelReadComplete Play?

`channelReadComplete()` fires when a read cycle finishes in Netty. With manual reads, this is often a convenient place to decide whether to request the next turn:

~~~java
@Override
public void channelReadComplete(
        ChannelHandlerContext ctx) throws Exception {

    ctx.fireChannelReadComplete();

    if (readyForMoreInput()) {
        ctx.read();
    }
}
~~~

**Do not blindly call `ctx.read()` in every handler.** With `AUTO_READ=true`, automatic reading is already coordinated by the transport; injecting manual reads can issue unwanted read requests or mask the backpressure owner. With `AUTO_READ=false`, call `read` in `channelReadComplete` only when budget remains and the Channel actually wants more input.

### Handling a Pending Read Awaiting Data

A `ctx.read()` call can leave read demand pending while the socket has no bytes yet. Maintaining a `readPending`/`readRequested` flag in your state machine avoids sending duplicate demand as multiple worker callbacks finish. This flag is **application state**, not to be confused with internal flags inside Netty's Channel implementation.

### channelActive Is Where Initial Demand Starts

Manual-read handlers typically start with:

~~~java
@Override
public void channelActive(
        ChannelHandlerContext ctx) throws Exception {

    ctx.fireChannelActive();

    if (!ctx.channel().config().isAutoRead()) {
        ctx.read();
    }
}
~~~

If `channelActive` fires before the client sends data, the read waits until the socket becomes readable; that is normal behavior. With TLS, ensure read gating does not block required handshake records—see the TLS section below.

## 6. Two Strategies: Threshold-Based autoRead vs. Manual Demand

| Criterion | Adaptive AUTO_READ Toggling | Manual On-Demand Read |
|---|---|---|
| Initial state | Usually `autoRead=true` | `autoRead=false` |
| Normal operation | Netty reads automatically | Handler calls `read()` at controlled points |
| Under overload | `setAutoRead(false)` | Stop issuing new read demand |
| When load drops | `setAutoRead(true)` | Issue a new `read()` if needed |
| Typical use | Ingress/backpressure by pending bytes | Pull-based processing or strict demand control |
| Risks | Forgetting resume, flapping, multiple owners mutating config | Forgetting initial read, lost wakeup, one-read-one-message fallacy |
| Testing | `AutoRead` state and thresholds | Demand counts, `readComplete` cycles, worker wakeups |
| Shared limitation | Neither “freezes instantly” bytes already in decoder/transport |

Do not mix both strategies accidentally. One handler calling `ctx.read()` repeatedly while another tries to pause via `autoRead=false` keeps issuing demand so “backpressure seems to do nothing.” Establish one unified admission owner/coordination policy.

## 7. Hysteresis: High Watermark to Pause, Low Watermark to Resume

Pause and resume thresholds should **differ**:

~~~text
Pending work bytes:

  0        LOW=32 KiB       HIGH=96 KiB       CAP=128 KiB
  |-------------|------------------|------------------|
         RUN              PAUSE               REJECT
             <----- RESUME when <= LOW

autoRead=true:
   pending rises to HIGH -> setAutoRead(false)

autoRead=false:
   pending drops to LOW -> setAutoRead(true)

If incoming still exceeds CAP despite autoRead off:
   reject/close per policy; never enqueue unboundedly.
~~~

Using the same threshold for pause and resume leads to flapping:

~~~text
pending=100 -> pause
pending=99  -> resume
pending=100 -> pause
...
~~~

Hysteresis provides breathing room for in-flight work, producing steadier behavior. Choose thresholds using **bytes and task counts**, not object counts alone. Ten 10 MiB requests cost far more than ten 1 KiB requests.

### Two Different Groups of Watermarks

- **Inbound business watermarks:** the budget of **work accepted by the application but not yet finished**, managed by the application.
- **Outbound `WriteBufferWaterMark`:** Netty's `Channel.isWritable()` reflects pending outbound bytes on the Channel via watermarks.

These are **not the same counter**. To solve inbound overload, measure inbound pending work. Stopping inbound solely from outbound watermarks makes sense only for request→response or relay workloads where connection policy truly calls for it.

### Hard Cap Protects the Tail of the Read Loop

Even after the application calls `setAutoRead(false)` at HIGH, the current read cycle can still deliver additional decoded frames/messages. Therefore, enforce a **hard cap** or overload strategy:

- Check before copying/retaining the message.
- When exceeding the cap, send a protocol error if safe and valid.
- Or close the Channel/stream and release buffers.
- Never use an unbounded executor queue.
- Never spawn new tasks hoping pause will “reclaim” old tasks.

The high watermark is an early warning; the **hard cap is an invariant** your code must preserve.

## 8. Practical Example: AdaptiveAutoReadHandler

Let's write a Java 17/Netty 4.x handler receiving frames from `LengthFieldBasedFrameDecoder`. The handler:

- Starts with `autoRead=true`.
- Copies at most one frame into a `byte[]` and submits it to a shared executor.
- Tracks pending bytes and in-flight task counts.
- Pauses automatic reads when pending >= HIGH or tasks >= max.
- Resumes when pending <= LOW and tasks drop enough.
- If CAP is exceeded or the executor rejects, stops enqueuing and closes the connection per demo policy.
- Performs all Channel state/budget mutations on the **Channel EventLoop**.
- Relies on `SimpleChannelInboundHandler<ByteBuf>` to auto-release the inbound frame after the callback.

### 8.1. Java Handler

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class AdaptiveAutoReadHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private final Executor businessExecutor;
    private final long lowWaterBytes;
    private final long highWaterBytes;
    private final long hardCapBytes;
    private final int maxInFlight;

    // Per-Channel handler, never @Sharable.
    // Mutate these fields only on the Channel EventLoop.
    private long pendingBytes;
    private int inFlight;
    private boolean pausedByThisHandler;

    public AdaptiveAutoReadHandler(
            Executor businessExecutor,
            long lowWaterBytes,
            long highWaterBytes,
            long hardCapBytes,
            int maxInFlight) {

        if (businessExecutor == null
                || lowWaterBytes < 0
                || highWaterBytes <= lowWaterBytes
                || hardCapBytes < highWaterBytes
                || maxInFlight <= 0) {
            throw new IllegalArgumentException("invalid limits");
        }

        this.businessExecutor = businessExecutor;
        this.lowWaterBytes = lowWaterBytes;
        this.highWaterBytes = highWaterBytes;
        this.hardCapBytes = hardCapBytes;
        this.maxInFlight = maxInFlight;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf frame) {

        int size = frame.readableBytes();

        if (size > hardCapBytes - pendingBytes
                || inFlight >= maxInFlight) {
            // Read loop may still deliver extra frames after pause.
            // Never copy/retain data beyond hard cap.
            ctx.close();
            return;
        }

        // Copy data inside callback since inbound will auto-release.
        byte[] data = new byte[size];
        frame.getBytes(frame.readerIndex(), data);

        pendingBytes += size;
        inFlight++;

        if (!pausedByThisHandler &&
                (pendingBytes >= highWaterBytes
                        || inFlight >= maxInFlight)) {
            pausedByThisHandler = true;
            ctx.channel().config().setAutoRead(false);
        }

        try {
            businessExecutor.execute(() -> {
                try {
                    process(data); // Bounded/non-EventLoop work.
                } finally {
                    // Never mutate fields/channel state from worker thread.
                    ctx.executor().execute(() ->
                            onTaskFinished(ctx, size));
                }
            });
        } catch (RejectedExecutionException rejected) {
            // Worker rejected task; roll back admission.
            pendingBytes -= size;
            inFlight--;
            // Demo fails closed: no recovery attempt on the same Channel.
            ctx.close();
        }
    }

    private void onTaskFinished(
            ChannelHandlerContext ctx, int size) {

        pendingBytes -= size;
        inFlight--;

        if (pausedByThisHandler
                && ctx.channel().isActive()
                && pendingBytes <= lowWaterBytes
                && inFlight < maxInFlight) {

            pausedByThisHandler = false;
            ctx.channel().config().setAutoRead(true);
        }
    }

    private static void process(byte[] payload) {
        // Execute business logic on worker.
        // Production: bounded DB/file/CPU, timeout/cancel policy.
        // Do not call ctx.write(...) from this thread without
        // proper ordering and ownership guarantees.
        int observed = payload.length;
        if (observed < 0) {
            throw new AssertionError("unreachable");
        }
    }

    long pendingBytesForTest() { return pendingBytes; }
    int inFlightForTest() { return inFlight; }
}
~~~

### Analyzing the Invariants

1. **Hard cap is checked before allocating** `byte[]`, avoiding creating extra payloads over quota.
2. `frame.getBytes(frame.readerIndex(), data)` copies exact readable bytes without assuming `readerIndex=0`.
3. Does not retain `ByteBuf` past the callback; `SimpleChannelInboundHandler` auto-releases.
4. Pause triggers **after admitting** the frame that pushed pending to HIGH; that frame is still processed and counted in budget.
5. Worker operates on its own `byte[]` copy and never touches Channel state.
6. Completion dispatches back to `ctx.executor()` to update counters and `autoRead` on the EventLoop.
7. Resumes when `pending <= LOW` and task count is below max, creating hysteresis.
8. The executor's queue **must be bounded** at bootstrap. The handler alone cannot bound aggregate workload across all Channels if the executor is unbounded.
9. In the demo, breaching hard cap or executor rejection closes the Channel to fail closed. Production may send an appropriate protocol error/429/503, while handling framing and pending request lifecycles.
10. `pausedByThisHandler` ensures this handler recognizes its own pause. If another handler also controls `AUTO_READ`, use a shared coordinator; see the multiple-pause-reasons section.
11. `onTaskFinished` can run after the Channel becomes inactive; still update counters, but never re-enable reads on a closed Channel.
12. During EventLoop shutdown, scheduling callbacks can be rejected; the application needs policies for task cleanup, connection leases, and metrics. Because the demo copies into `byte[]`, workers hold no reference-counted `ByteBuf` to release in that branch.

**Exception note:** `process(...)` in the demo throws nothing. If business logic throws, `finally` still sends completion, though the worker executor may log errors. Production must catch errors, decide response/close behavior, avoid swallowed exceptions, and prevent task lease leaks.

### Why Not Synchronize pendingBytes?

Fields are read and updated **only on the EventLoop**: in `channelRead0` and `onTaskFinished` after dispatching to `ctx.executor()`. Never read those fields directly from admin or worker threads. If you need metrics outside the EventLoop, publish snapshots via atomics/metric aggregators; never slap a lock on the hot path and risk blocking the EventLoop.

### Why Not Call setAutoRead(true) from a Worker?

Workers completing on other threads could mutate Channel read config concurrently, racing with handler state. Scheduling back onto the EventLoop serializes state cleanly; callbacks should stay fast and non-blocking. Do not call `ctx.read()` alongside this handler because its strategy is **adaptive autoRead**.

## 9. Bootstrapping Hysteresis AutoRead

The server below uses TCP with a **4-byte length prefix**. `LengthFieldBasedFrameDecoder` decodes frames before passing payloads to `AdaptiveAutoReadHandler`, avoiding any assumption that one TCP read equals one request.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class AdaptiveAutoReadServer {

    public static void main(String[] args) throws Exception {
        ThreadPoolExecutor business = new ThreadPoolExecutor(
                4, 4,
                0, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(128),
                new ThreadPoolExecutor.AbortPolicy());

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            Channel listener = new ServerBootstrap()
                    .group(boss, workers)
                    .channel(NioServerSocketChannel.class)
                    .childOption(ChannelOption.AUTO_READ, true)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ch.pipeline().addLast(
                                    "frameDecoder",
                                    new LengthFieldBasedFrameDecoder(
                                            4096, 0, 4, 0, 4));

                            ch.pipeline().addLast(
                                    "adaptiveRead",
                                    new AdaptiveAutoReadHandler(
                                            business,
                                            32 * 1024,  // low bytes
                                            96 * 1024,  // high bytes
                                            128 * 1024, // hard cap bytes
                                            16));       // max in-flight
                        }
                    })
                    .bind("127.0.0.1", 9000)
                    .sync() // Wait only on main thread.
                    .channel();

            System.out.println("TCP demo on 127.0.0.1:9000");
            listener.closeFuture().sync();
        } finally {
            // Production: stop accepting, drain tasks, and close
            // child channels with deadlines before releasing.
            business.shutdown();
            business.awaitTermination(30, TimeUnit.SECONDS);
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

**Never use `CallerRunsPolicy`** for workers doing blocking I/O: when the queue fills, tasks run right inside `channelRead0` on the EventLoop. `AbortPolicy` fails fast so the handler can close the connection or return an appropriate error.

`LengthFieldBasedFrameDecoder(4096, 0, 4, 0, 4)` expects clients to send a 4-byte message length in the configured format and outputs the payload stripped of the length prefix. The 4096 cap applies per frame under the decoder contract, not to total in-flight bytes.

### Two Budget Layers

~~~text
                    Shared bounded executor
                     4 running + 128 queued
                              |
           +------------------+--------------------+
           |                  |                    |
        Channel A          Channel B            Channel C
        max 16 tasks        max 16 tasks        max 16 tasks
        hard cap 128 KiB    hard cap 128 KiB    hard cap 128 KiB
~~~

Per-Channel caps protect individual connections; global bounded queues protect aggregate workload. If a server allows millions of Channels to pause simultaneously with their own state and buffers, memory can still run out. Enforce global connection admission, frame-size limits, total in-flight budgets, timeouts, and load shedding.

### Decoder Cumulation Still Uses Memory While Paused

`ByteToMessageDecoder` may already hold a partial message in cumulation. Those held bytes are **excluded from `pendingBytes`** in the example, since the handler only counts completed, admitted frames. Production may need limits on raw TCP/TLS buffers, max decoded frame sizes, partial-upload timeouts, and the number of Channels holding partial frames.

When closing a Channel, already-accepted worker tasks may still be running. Those tasks must not re-enable `AutoRead` on an inactive Channel; the application needs clear cancel/drain policies, resource lease reclamation, and subscription teardown.

## 10. Manual Mode: AUTO_READ=false and On-Demand Reading

Some systems prefer reading proactively only after workers have sufficient capacity. In that mode:

~~~java
.childOption(ChannelOption.AUTO_READ, false)
~~~

and the handler calls `ctx.read()` when the Channel becomes active, when `channelReadComplete()` finishes, and when workers return budget.

**Never call `setAutoRead(true)` in this model.** Enabling AutoRead switches to automatic mode and forfeits the intended demand control.

### 10.1. Java ManualDemandHandler

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class ManualDemandHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private final Executor businessExecutor;
    private final int maxInFlight;
    private final long maxPendingBytes;

    // Per-Channel state. Mutate only on EventLoop.
    private int inFlight;
    private long pendingBytes;
    private boolean readRequested;

    public ManualDemandHandler(
            Executor businessExecutor,
            int maxInFlight,
            long maxPendingBytes) {

        if (businessExecutor == null || maxInFlight <= 0
                || maxPendingBytes <= 0) {
            throw new IllegalArgumentException("invalid limits");
        }

        this.businessExecutor = businessExecutor;
        this.maxInFlight = maxInFlight;
        this.maxPendingBytes = maxPendingBytes;
    }

    @Override
    public void channelActive(
            ChannelHandlerContext ctx) throws Exception {

        ctx.fireChannelActive();
        maybeRequestRead(ctx); // Initial read demand.
    }

    private void maybeRequestRead(ChannelHandlerContext ctx) {
        if (!ctx.channel().isActive()
                || ctx.channel().config().isAutoRead()
                || readRequested
                || inFlight >= maxInFlight
                || pendingBytes >= maxPendingBytes) {
            return;
        }

        readRequested = true;
        ctx.read();
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf frame) {

        int size = frame.readableBytes();

        if (inFlight >= maxInFlight
                || size > maxPendingBytes - pendingBytes) {
            // One read cycle can emit multiple frames.
            // Do not admit past the hard cap.
            ctx.close();
            return;
        }

        byte[] bytes = new byte[size];
        frame.getBytes(frame.readerIndex(), bytes);

        inFlight++;
        pendingBytes += size;

        try {
            businessExecutor.execute(() -> {
                try {
                    performWork(bytes);
                } finally {
                    ctx.executor().execute(
                            () -> onWorkFinished(ctx, size));
                }
            });
        } catch (RejectedExecutionException rejected) {
            inFlight--;
            pendingBytes -= size;
            ctx.close();
        }
    }

    private void onWorkFinished(
            ChannelHandlerContext ctx, int size) {

        inFlight--;
        pendingBytes -= size;

        // If no read is pending and budget exists,
        // worker completion wakes the Channel up.
        maybeRequestRead(ctx);
    }

    @Override
    public void channelReadComplete(
            ChannelHandlerContext ctx) throws Exception {

        readRequested = false;
        ctx.fireChannelReadComplete();

        // Read cycle finished; can proactively request next read.
        maybeRequestRead(ctx);
    }

    @Override
    public void channelInactive(
            ChannelHandlerContext ctx) throws Exception {

        readRequested = false;
        ctx.fireChannelInactive();
    }

    private static void performWork(byte[] data) {
        // Business execution on bounded worker executor.
        // Production needs timeouts/cancellation and error reporting.
        int observed = data.length;
        if (observed < 0) {
            throw new AssertionError("unreachable");
        }
    }

    int inFlightForTest() { return inFlight; }
    boolean readRequestedForTest() { return readRequested; }
}
~~~

### 10.2. State Machine and Wakeup Conditions

~~~text
Channel active, AUTO_READ=false
      |
      v
maybeRequestRead()
      |
      +-- no capacity / already requested -> do nothing
      |
      v
readRequested = true
ctx.read()
      |
      v
channelRead(frame #1, frame #2, ...)
      |
      v
channelReadComplete()
readRequested = false
      |
      +-- enough capacity -> ctx.read()
      |
      +-- no capacity -> wait for worker
                               |
                               v
                         onWorkFinished()
                               |
                               v
                         maybeRequestRead()
~~~

One **read request can yield 0, 1, or many decoded frames** depending on socket readiness, buffered data, and decoders. Never build business quotas assuming callback count equals `read()` call count.

### 10.3. Avoiding Lost Wakeups

If you only call `read` in `channelReadComplete`, there will be times when the queue is full during that callback so no read is issued; later when the worker finishes without issuing a read, the Channel **hangs forever**.

Conversely, if a worker finishes before `channelReadComplete`, `readRequested=true` prevents issuing duplicate demand. When `readComplete` runs, the flag clears and capacity is checked again.

Both paths are needed:

- `channelReadComplete()` after a read cycle.
- `onWorkFinished()` after business capacity frees up.

And the `readRequested` flag ensures multiple manual read events are not issued concurrently by handler state. This flag is not the internal `readPending` flag of Netty's transport.

### 10.4. ServerBootstrap Configuration

~~~java
new ServerBootstrap()
        .group(bossGroup, workerGroup)
        .channel(NioServerSocketChannel.class)
        .childOption(ChannelOption.AUTO_READ, false)
        .childHandler(new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel ch) {
                ch.pipeline().addLast(
                        new LengthFieldBasedFrameDecoder(
                                4096, 0, 4, 0, 4));
                ch.pipeline().addLast(
                        new ManualDemandHandler(
                                sharedBoundedExecutor, 2, 64 * 1024));
            }
        });
~~~

`bossGroup`, `workerGroup`, and `sharedBoundedExecutor` must be initialized and shut down according to lifecycle; this is a wiring snippet referencing the classes above, not a standalone `main` class.

### 10.5. Do Not Confuse Pending Workers with Pending Reads

`readRequested` awaits a read cycle; `inFlight` counts admitted business tasks. Both can be active simultaneously. If the Channel has budget yet has not received bytes yet, there is no need to repeatedly call `read()` while one read is already pending. Once workers finish and no demand is pending, issue a new read.

For high-PPS production workloads, monitoring pending frames and worker latency helps tune `maxInFlight`; manual read is not a substitute for queue quotas when handling millions of frames.

## 11. Multiple Pause Reasons: Need One Coordinating Owner

A Channel can be paused for several reasons at once:

- Business executor is full.
- Outbound backpressure from peer or proxy relay.
- Tenant/application quota exhausted.
- System is draining/shutting down.
- Application authentication has not been verified yet.

If each handler independently calls `setAutoRead(false/true)`, one handler resuming can **override another handler's pause**.

~~~text
T0: business overloaded -> AUTO_READ=false
T1: outbound congested  -> AUTO_READ=false
T2: business recovered  -> AUTO_READ=true   (WRONG)
T3: outbound still congested; data keeps flooding in
~~~

Use a read-gate coordinator aggregating pause reasons:

~~~java
import io.netty.channel.ChannelHandlerContext;
import java.util.EnumSet;

enum PauseReason {
    BUSINESS_OVERLOADED,
    OUTBOUND_BACKLOG,
    SERVICE_DRAINING,
    AUTH_PENDING
}

final class AutoReadCoordinator {
    private final ChannelHandlerContext ctx;
    private final EnumSet<PauseReason> reasons =
            EnumSet.noneOf(PauseReason.class);

    AutoReadCoordinator(ChannelHandlerContext ctx) {
        this.ctx = ctx;
    }

    // Call only on Channel EventLoop.
    void pause(PauseReason reason) {
        reasons.add(reason);
        apply();
    }

    // Call only on Channel EventLoop.
    void resume(PauseReason reason) {
        reasons.remove(reason);
        apply();
    }

    private void apply() {
        if (ctx.channel().isActive()) {
            ctx.channel().config().setAutoRead(reasons.isEmpty());
        }
    }

    boolean isPaused() {
        return !reasons.isEmpty();
    }
}
~~~

The snippet assumes **`AutoReadCoordinator` is the sole owner of `AUTO_READ`** and the unpaused state corresponds to `true`. Do not attach the coordinator to a Channel while letting other components call `setAutoRead(true)` directly. If using manual demand, the gate owner must coordinate `read()` instead of enabling `AUTO_READ`.

All coordinator updates must happen on the Channel's EventLoop. From a worker:

~~~java
ctx.executor().execute(() -> {
    gate.resume(PauseReason.BUSINESS_OVERLOADED);
});
~~~

If the Channel is already inactive and the EventLoop is shutting down, worker completion should not re-enable reads; still clean up application-owned tasks or buffer references.

## 12. Outbound Writability Differs from Inbound Read Demand

`WriteBufferWaterMark` and `Channel.isWritable()` serve **outbound**:

~~~java
channel.config().setWriteBufferWaterMark(
        new WriteBufferWaterMark(32 * 1024, 64 * 1024));
~~~

If pending outbound bytes exceed the high watermark, the Channel can become non-writable; once below the low watermark, it becomes writable again. This is **not** the same counter as inbound `pendingBytes` in the business queue.

| Mechanism | Direction/Layer | What Does It Throttle? |
|---|---|---|
| `AUTO_READ=false` | Inbound, Channel | Reading more from the socket |
| `ctx.read()` | Outbound read event | Issuing demand for transport to read |
| `WriteBufferWaterMark` | Outbound, Channel | Pending outbound buffer thresholds |
| `Channel.isWritable()` | Outbound, Channel | Signal telling producers to pause |
| `ChannelFuture` | Outbound write | Netty write completion, not app ACK |
| TCP receive window | TCP transport | Bytes peer is permitted to send into receiver buffer |
| HTTP/2 WINDOW_UPDATE | HTTP/2 DATA | Per-stream/connection credit |
| App queue quota | Application | Unfinished bytes/tasks |

### Relay: When Destination Is Non-Writable, Stop Reading Source

In a TCP proxy, inbound on Channel A forwards to outbound on Channel B:

~~~text
Peer client       Channel A                 Channel B        Peer server
    |                  |                          |                |
    |---- inbound ---->|---- forward ByteBuf ---->|---- outbound -->|
    |                  |                          |                |
    |          A.autoRead=false <---- B non-writable             |
~~~

**Act on source Channel A**, not by disabling reads on B simply because B's write direction is non-writable. When B returns to writable, clear that pause reason on A.

Illustrative pseudo-code fragment, not a full relay:

~~~java
// Inside callback on destination B's EventLoop:
sourceChannel.eventLoop().execute(
    () -> sourceReadGate.pause(PauseReason.OUTBOUND_BACKLOG));

// When B becomes writable again:
sourceChannel.eventLoop().execute(
    () -> sourceReadGate.resume(PauseReason.OUTBOUND_BACKLOG));
~~~

`sourceReadGate` is A's coordinator, tied to Channel A's lifecycle. A and B may reside on different EventLoops, so schedule onto the proper owner. Handle write failures, half-close, timeouts, cancellation, outbound `ByteBuf` ownership, and cases where A or B already closed before the callback runs.

### channelWritabilityChanged

~~~java
@Override
public void channelWritabilityChanged(
        ChannelHandlerContext ctx) throws Exception {

    if (ctx.channel().isWritable()) {
        // Signal producer to generate the next small batch.
        // For TCP relay, resume the source's read gate.
    } else {
        // Pause producer or pause the source side.
    }

    ctx.fireChannelWritabilityChanged();
}
~~~

`isWritable()==true` does not mean the peer finished processing data. Likewise, `ChannelFuture` write success is not a business ACK. A bidirectional relay must coordinate both directions, avoid wait cycles between Channels, and never block the EventLoop.

## 13. TLS, HTTP/1.1, HTTP/2, WebSocket, and UDP

### TLS Handshake May Need Reads Before Business Logic

`SslHandler` sits ahead of application codecs. If you disable `AUTO_READ` as soon as the TCP connection activates without issuing manual demand, the server may **never receive the TLS ClientHello** and the handshake stalls. Therefore:

- Give handshakes a separate budget/timeout.
- Never let business queue overload block the handshake/control path without a recovery mechanism.
- Apply business read gates only after TLS is ready, or build a manual-read state machine that properly supports handshakes.
- Remember TLS may already have read/decrypted partial records before the application toggles `AUTO_READ` off.

### HTTP/1.1 Keep-Alive and Incomplete Bodies

A Channel may carry large request bodies, chunked encoding, or HTTP pipelining. Pausing mid-body while a business handler waits for the complete body to free resources can deadlock. When rejecting mid-body while wanting to preserve keep-alive, the server must properly drain/discard the rest of the body or close; never let the decoder mistake leftover body bytes for a new request.

### HTTP/2 Multiple Streams Sharing a Parent TCP Channel

~~~text
HTTP/2 parent Channel
  |
  +-- stream 1: large upload, slow backend
  +-- stream 3: small API call needing fast response
  +-- stream 5: heartbeat/control
~~~

Disabling parent `AUTO_READ` affects **all** HTTP/2 streams and frames, including `WINDOW_UPDATE`, `PING`, and `HEADERS`. If only one stream is slow, prefer **HTTP/2 per-stream flow control** and application quotas. Disabling `AutoRead` on the parent Channel is blunt and can starve other streams.

### WebSocket Control Frames and Liveness

WebSockets are long-lived full-duplex connections. When pausing inbound, Ping/Pong/Close frames cannot be read normally either, affecting heartbeats and close handshakes. Enforce timeouts/slow-connection policies, cap inbound message rates and outbound queues, and never leave a WebSocket Channel paused indefinitely without monitoring.

### UDP Has No TCP-Style Backpressure

`DatagramChannel` can stop application reads when `AUTO_READ=false`, yet senders continue transmitting UDP datagrams. When the receive buffer fills, the kernel drops packets. You therefore need PPS/byte limits, bounded state, drop policies, and upstream protection; never rely on `AUTO_READ` to make remote UDP clients slow down.

## 14. ByteBuf Ownership and EventLoop Safety

With `SimpleChannelInboundHandler<ByteBuf>`, inbound frames auto-release after the callback by default:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf frame) {

    byte[] copy = new byte[frame.readableBytes()];
    frame.getBytes(frame.readerIndex(), copy);

    // Copy belongs to worker; inbound ByteBuf still auto-releases.
    submitBoundedWork(copy);
}
~~~

If you want to pass `ByteBuf` to a worker, call `retain()`/`retainedSlice()` and release on every success, exception, timeout, queue rejection, or cancellation path. Never copy unbounded messages to `byte[]`. If forwarding `ByteBuf` via `ctx.fireChannelRead(msg)`, ownership moves downstream and the handler must not release it again unless retained.

**Slow reading does not cure `ByteBuf` leaks.** Even if only one frame arrives per minute, an unreleased retained buffer is still a leak. Use tests and `ResourceLeakDetector` appropriately to verify.

### Never Use Thread.sleep or queue.put on the EventLoop

Wrong:

~~~java
// WRONG inside channelRead: blocks the entire EventLoop.
Thread.sleep(100);
blockingQueue.put(work);
databaseFuture.get();
completableFuture.join();
~~~

An EventLoop can serve many Channels. Blocking delays read readiness, write completions, scheduled timers, TLS/HTTP2 control frames, and task callbacks needed to resume. Use bounded non-blocking submission and overload responses.

### Inbound Budget Differs from Outbound/Decoder/TLS Budgets

Per-Channel pending bytes in the example only count **admitted business payloads**. They do not count `ByteToMessageDecoder` cumulation, TLS record buffers, kernel receive queues, pending outbound writes, or backend state. A production service needs **per-channel + global** budgets and metrics across all corresponding layers.

## 15. EmbeddedChannel: Testing AutoRead Pause/Resume

`EmbeddedChannel` lets you call `writeInbound(...)` to inject objects directly into the pipeline. This **bypasses kernel socket read scheduling**. Thus a unit test can keep calling `writeInbound` even when `AUTO_READ=false`; the goal is verifying the gate does not breach quotas on decoded inbound, not proving a TCP peer slowed down.

### 15.1. Fake Executor to Control Worker Completion

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.concurrent.Executor;

final class TestQueueingExecutor implements Executor {
    private final Deque<Runnable> tasks = new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        tasks.addLast(command);
    }

    int pendingTasks() { return tasks.size(); }

    void runOne() {
        tasks.removeFirst().run();
    }
}
~~~

This executor is for tests only—it has an unbounded queue and no dedicated threads; production must use a real bounded executor.

### 15.2. HIGH Pause, LOW Resume

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class AdaptiveAutoReadHandlerTest {

    @Test
    void pauseOHighVaResumeOLow() {
        TestQueueingExecutor work = new TestQueueingExecutor();

        AdaptiveAutoReadHandler gate =
                new AdaptiveAutoReadHandler(work, 4, 8, 32, 4);

        EmbeddedChannel ch = new EmbeddedChannel(gate);

        ByteBuf first = Unpooled.wrappedBuffer(
                new byte[] {1, 2, 3, 4, 5, 6});
        ByteBuf second = Unpooled.wrappedBuffer(
                new byte[] {7, 8, 9, 10, 11});

        try {
            assertTrue(ch.config().isAutoRead());

            ch.writeInbound(first);
            assertTrue(ch.config().isAutoRead());
            assertEquals(6L, gate.pendingBytesForTest());

            ch.writeInbound(second);
            assertEquals(11L, gate.pendingBytesForTest());
            assertFalse(ch.config().isAutoRead());
            assertEquals(2, gate.inFlightForTest());

            work.runOne();
            ch.runPendingTasks();

            // After first task: pending=5 is still > low=4.
            assertEquals(5L, gate.pendingBytesForTest());
            assertFalse(ch.config().isAutoRead());

            work.runOne();
            ch.runPendingTasks();

            assertEquals(0L, gate.pendingBytesForTest());
            assertEquals(0, gate.inFlightForTest());
            assertTrue(ch.config().isAutoRead());

            assertEquals(0, first.refCnt());
            assertEquals(0, second.refCnt());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

The test intentionally **does not** claim `AutoRead` blocks `EmbeddedChannel.writeInbound`. In production, `AUTO_READ` governs transport read scheduling, not a test-message injection gate.

### 15.3. Hard Cap Still Protects When Frames Exceed Budget

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class AutoReadHardCapTest {

    @Test
    void frameVuotBudgetBiDongChannel() {
        TestQueueingExecutor work = new TestQueueingExecutor();

        AdaptiveAutoReadHandler gate =
                new AdaptiveAutoReadHandler(work, 2, 4, 8, 10);
        EmbeddedChannel ch = new EmbeddedChannel(gate);

        try {
            ch.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {1, 2, 3, 4, 5, 6}));

            assertFalse(ch.config().isAutoRead());

            // Synthetic inbound regardless of AUTO_READ=false:
            ch.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {7, 8, 9}));

            assertFalse(ch.isActive());
            // Only the first task was admitted.
            assertEquals(1, work.pendingTasks());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Add tests for executor rejection, callbacks completing after close, and verifying the handler never resumes an inactive Channel. `TestQueueingExecutor` holds `byte[]` until tasks run or the executor is garbage-collected; production needs explicit cancel/drain policies.

## 16. Testing Manual Read Events

Because `read()` is an outbound pipeline event, you can attach an observer:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;

final class ReadCounter extends ChannelOutboundHandlerAdapter {
    private int requests;

    @Override
    public void read(ChannelHandlerContext ctx) throws Exception {
        requests++;
        ctx.read();
    }

    int requests() { return requests; }
}
~~~

Place `ReadCounter` **before** `ManualDemandHandler` in the pipeline so the business handler's `ctx.read()` passes through the observer. Use `EmbeddedChannel` to test the state machine, noting that `EmbeddedChannel` is typically already active upon construction, so the test fires a synthetic `channelActive` after setting `AUTO_READ=false` to isolate the logic:

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ManualDemandHandlerTest {

    @Test
    void workerCompletionCoTheDanhThucReadMoi() {
        TestQueueingExecutor work = new TestQueueingExecutor();
        ReadCounter counter = new ReadCounter();
        ManualDemandHandler gate =
                new ManualDemandHandler(work, 1, 64);

        EmbeddedChannel ch = new EmbeddedChannel(counter, gate);

        try {
            ch.config().setAutoRead(false);
            ch.pipeline().fireChannelActive(); // Synthetic test event.

            assertTrue(counter.requests() >= 1);

            ch.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {1, 2, 3}));

            assertEquals(1, gate.inFlightForTest());

            int beforeCompletion = counter.requests();
            work.runOne();
            ch.runPendingTasks();

            assertEquals(0, gate.inFlightForTest());
            assertTrue(counter.requests() >= beforeCompletion);
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

This test **does not** verify OS socket scheduling; it proves `read` flows through the outbound observer and task completion issues new demand. Full verification of no lost wakeups and no duplicate demand requires testing varied event orderings on the target Netty version.

## 17. Integration Testing with Real TCP Sockets

A loopback test using `NioSocketChannel`/`NioServerSocketChannel`, or epoll/kqueue transport in the target environment, should cover:

1. `AUTO_READ=false`, Channel active without initial read: no business bytes processed.
2. Issuing first `read()`: frame reaches handler once socket has data.
3. One TCP write carrying multiple length-prefixed messages: emits multiple decoded frames in one read cycle.
4. Workers held slow: read demand stops once budget fills.
5. Worker frees slot: manual read resumes without needing an unrelated packet to wake state.
6. Adaptive mode: HIGH triggers `AUTO_READ=false`, LOW triggers `AUTO_READ=true`.
7. Burst exceeding hard cap: never enqueues/copies past the limit.
8. Executor rejects, Channel closes: zero leaked retained buffers or stuck callbacks.
9. Peer disconnects while server is paused.
10. TLS handshake with read gate: does not deadlock TLS records.
11. HTTP/2 multiple streams: does pausing the parent Channel impact control frames?
12. TCP kernel receive buffer, peer send throughput, and write queues measured alongside app metrics.

Never flood public networks or unauthorized endpoints. Use bounded test environments and measure p95/p99 latency, RSS/heap/direct memory, EventLoop lag, queue depths, and error rates.

### Why Can't You Rely Only on App Inbound Counters?

When `AUTO_READ=false`, `channelRead` callbacks drop. Yet the peer may still be sending and bytes remain in the kernel receive buffer or the peer's TCP send queue. To pinpoint root cause, combine application metrics with TCP/socket/host metrics rather than inferring from a single handler counter that the network actually stopped.

## 18. Observing Backpressure

| Suggested Metric | Type | Meaning |
|---|---|---|
| `netty_active_channels` | Gauge | Active Channel count |
| `netty_auto_read_paused_channels` | Gauge | Paused Channel count |
| `netty_read_pause_total{reason}` | Counter | Pauses by bounded reason |
| `netty_read_resume_total{reason}` | Counter | Resumes by reason |
| `netty_read_pause_duration_seconds` | Histogram | Duration Channel stayed unread |
| `netty_read_requests_total` | Counter | Manual read demands |
| `netty_inbound_payload_bytes_total` | Counter | Bytes decoded at app layer |
| `netty_channel_inflight_tasks` | Gauge | Active tasks in processing |
| `netty_channel_pending_bytes` | Gauge | Accepted-but-unfinished payload bytes |
| `netty_global_pending_bytes` | Gauge | Process-wide total pending bytes |
| `netty_worker_queue_depth` | Gauge | Worker backlog |
| `netty_worker_rejected_total` | Counter | Executor rejections |
| `netty_channel_overload_close_total` | Counter | Channels closed on cap breach |
| `netty_outbound_pending_bytes` | Gauge | Outbound write backlog |
| `netty_eventloop_lag_seconds` | Histogram | EventLoop delay |
| `netty_direct_memory_used_bytes` | Gauge | Buffer-related direct memory |

Never put Channel IDs, raw IPs, or request IDs into unbounded metric labels. Use low-cardinality labels like listener, transport, and pause reason; debug specific Channels with sampled, properly access-controlled logging/tracing.

### Fault Diagnosis

| Symptom | What to Check |
|---|---|
| Channel stuck paused forever | Worker completion, low watermark, and resume callback |
| `read()` called repeatedly with no data | Socket not ready, read event intercepted/swallowed, peer silent |
| `PendingBytes` keeps growing | Wrong admission/copy quota, slow worker, or missing completion |
| `AutoRead` toggles rapidly | High/low too close; add hysteresis |
| Full read cycle still delivers frames after pause | Decoder cumulation, hard cap, read-loop behavior |
| EventLoop lags when queue fills | `CallerRunsPolicy`, `BlockingQueue.put`, blocking I/O |
| Outbound non-writable while still receiving infinitely | Outbound state not wired to inbound gate |
| All HTTP/2 streams stall | Parent `AUTO_READ` pause or connection flow window |
| UDP datagrams lost | Kernel drops / UDP receive buffer; no TCP backpressure |
| RSS climbs despite pause | Buffers/worker queues/TLS/native contexts or `ByteBuf` leaks |

Every pause must have a reason, timestamp, and resume/cancel path; every accepted task must complete or cancel and return budget **exactly once**.

## 19. Real-World Case Study: TCP Gateway Hangs After Overload Protection

A Netty gateway receives sensor frames, processes them, and writes to a DB. Initially the executor used an unbounded queue and heap spiked whenever the DB slowed. Ops then called `setAutoRead(false)` when the queue passed 1,000 items, yet after a DB incident some Channels never resumed receiving data even after the DB recovered.

Analysis:

1. Pause was implemented, yet **worker completion lacked a resume path**.
2. Active TCP reads still emitted extra frames after pausing.
3. Another handler kept calling `ctx.read()`, making pause policy inconsistent.
4. Executor used `CallerRunsPolicy`, so when full, JDBC ran on the EventLoop.
5. Global queue and per-channel state were conflated; one client impacted others.
6. No paused-duration metrics and no lost-wakeup tests existed.

Improvements:

- Set HIGH, LOW, and hard cap in **bytes + tasks**.
- Enforce admission before copying/retaining payloads.
- Use a bounded executor with an explicit reject policy.
- Return budget from worker completion on the Channel EventLoop.
- In adaptive mode, resume when `pending <= LOW`.
- In manual mode, issue a new read when slots exist and no demand is pending.
- Centralize pause reasons under one read-gate owner.
- Add timeouts/cancellation and resource cleanup for `ChannelInactive`.
- Measure both per-Channel and global pending, EventLoop lag, and worker rejects.
- Test logic with `EmbeddedChannel` and OS behavior with socket integration tests.

**Lesson:** “stopping reads” is only half of backpressure. The other half is **waking up at the right time**, while preserving resource invariants even as an in-flight read cycle wraps up.

## 20. Common Anti-Patterns

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| Calling only `setAutoRead(false)` | Channel stalls forever | Completion path to resume |
| High and Low equal | Flapping | Adequate hysteresis band |
| Assuming one `read()` yields one message | Over-admits frames | Hard cap and per-frame admission |
| Believing pause reclaims kernel/decoder buffers | Broken memory accounting | Track in-flight and cumulation |
| Setting `AUTO_READ` on parent listening Channel | Affects accepts | `childOption(AUTO_READ)` |
| Manual mode forgetting initial read | Zero inbound progress | `channelActive -> ctx.read` |
| Manual read only in `readComplete` | Lost wakeup when worker finishes late | Completion must also `maybeRead` |
| Workers arbitrarily calling `setAutoRead(true)` | Races, clears others' pause reasons | Dispatch to EventLoop/coordinator |
| Multiple handlers owning `AUTO_READ` | Inconsistent state | Single gate owner |
| Swallowing outbound `read(ctx)` | Transport never asked to read | Forward `ctx.read()` |
| Using `CallerRunsPolicy` for JDBC/files | Blocks EventLoop | Bounded executor + `AbortPolicy` |
| Calling `BlockingQueue.put` on EventLoop | Stalls entire loop | Non-blocking admission |
| Only per-Channel task caps | Global JVM still overloads | Global queue/connection budgets |
| Using outbound `isWritable` as inbound quota | Wrong signal direction | Count business pending separately |
| Pausing parent HTTP/2 for one stream | Starvation / control stalls | HTTP/2 stream flow control |
| Pausing UDP assuming peer slows down | Kernel drops packets | PPS/byte rate limits |
| Async retaining `ByteBuf` past auto-release | Use-after-release | Copy/retain + release |
| Running only `EmbeddedChannel` tests | Misses TCP readiness | Integration tests |
| Not releasing budgets on cancel | Logic leak and stuck Channel | Completion/cancellation ownership |

## 21. Release Checklist

- Identified the overload source: inbound frames, business workers, outbound, or transport?
- Chosen adaptive `AUTO_READ` or manual demand consistently?
- For TCP servers, properly used `childOption` for accepted Channels?
- Does manual mode issue an initial `read()` in `channelActive`?
- Accounted for the fact that one `read()` can produce multiple frames?
- Does manual mode handle both `channelReadComplete` and worker completion to avoid lost wakeups?
- Included a `readRequested` flag to avoid duplicate demands?
- Does adaptive mode have HIGH/LOW hysteresis and a hard cap?
- Do quotas account for both pending bytes and in-flight task counts?
- Is the executor bounded and fast-failing instead of blocking the EventLoop?
- Is admission checked before copying/retaining `ByteBuf`?
- Do completion and cancellation return budget exactly once?
- Are Channel state changes dispatched back to the EventLoop?
- Is there a coordinator when multiple pause reasons exist?
- Are `ChannelInactive`, timeouts, and shutdown handled?
- Are outbound watermarks distinguished from inbound `AutoRead`?
- Considered pausing the source side in TCP relays based on destination writability?
- Does the TLS handshake still receive sufficient read demand?
- Does HTTP/2 use stream flow control instead of arbitrarily pausing the parent?
- Are WebSocket heartbeats/closes prevented from stalling indefinitely?
- Does UDP have dedicated drop/rate limiting?
- Do metrics cover paused count/duration, pending bytes, rejects, and EventLoop lag?
- Tested both `EmbeddedChannel` state and real TCP socket behavior?
- Tested multiple messages per read cycle, executor rejection, and disconnects?
- Defined total memory/connection budgets and clear overload policies?

### Self-Check Questions

1. **What does `AUTO_READ=true` do?** Netty automatically coordinates new inbound read turns.
2. **Does `AUTO_READ=false` clear the kernel receive buffer?** No.
3. **Does `ctx.read()` return a `ByteBuf` directly?** No, it emits an asynchronous outbound read event.
4. **How do `channel.read()` and `ctx.read()` differ?** Where they start in the outbound pipeline.
5. **Does one `read()` always return one message?** No.
6. **What is `channelReadComplete` for?** Signals a read cycle ended; a good place to evaluate further demand.
7. **When does manual mode need an initial read?** When the Channel becomes active and budget allows.
8. **Why is a wakeup needed from worker completion?** Avoids hanging after `readComplete` when the queue was full.
9. **What does hysteresis solve?** Reduces rapid on/off flapping.
10. **Why is a hard cap still needed after pausing?** Read loops/decoders can still deliver already-buffered frames.
11. **Does `WriteBufferWaterMark` manage inbound?** No, outbound pending/writability.
12. **Does `isWritable()==true` prove the business queue has space?** No.
13. **Why combine global quotas with per-Channel quotas?** Many Channels combined can still overload the JVM.
14. **How can `CallerRunsPolicy` be dangerous?** Runs blocking worker logic on the EventLoop when the queue is full.
15. **Does `SimpleChannelInboundHandler<ByteBuf>` auto-release by default?** Yes.
16. **Should workers re-enable `AutoRead` directly?** No; dispatch back to the Channel EventLoop.
17. **Can disabling reads during a TLS handshake stall it?** Yes.
18. **Does parent HTTP/2 `AUTO_READ=false` affect only one stream?** No.
19. **Does a UDP sender stop automatically when server `AUTO_READ=false`?** No.
20. **Which direction does read demand travel in the pipeline?** Outbound, from the caller toward head.
21. **What happens if an outbound handler swallows the `read(ctx)` event?** No demand reaches the transport.
22. **Is write future success a peer ACK?** No.
23. **Does `EmbeddedChannel.writeInbound` obey socket `AUTO_READ=false`?** No; it injects objects directly into the pipeline.
24. **Should an inactive Channel ever be resumed?** No.
25. **Can `Thread.sleep` substitute for backpressure?** No, it blocks the EventLoop.
26. **Are already-accepted business requests cancelled on pause?** No; separate completion/cancellation logic is needed.
27. **What is the core difference between adaptive and manual?** Adaptive toggles automatic reads; manual explicitly issues read demand.
28. **What is the goal of pause reasons?** Prevents one component from clearing another component's pause.
29. **Can monitoring Java heap alone reveal the full backlog?** No, direct/native/kernel/decoder state exists too.
30. **What does a complete backpressure solution require?** Bounded budgets, pausing, wakeup/resume, overload handling, and observability.

**Takeaway:** `AUTO_READ=false` stops Netty from automatically scheduling new reads; `ctx.read()` or `channel.read()` explicitly issues **read demand**, without guaranteeing a one-to-one message ratio. For stability, combine high/low hysteresis, hard caps, bounded executors, a single read-state coordinator, completion callbacks returning budget, and exact `ByteBuf` ownership. Adaptive mode resumes via `setAutoRead(true)` once pending drops; manual mode resumes via `read()` in `channelReadComplete` or worker completion. Both must respect TCP/TLS/HTTP/2/WebSocket/UDP semantics, keep the EventLoop non-blocking, and be verified with real-socket integration tests.
