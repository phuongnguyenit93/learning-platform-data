# Bounding Business Queues and In-Flight Work

> **Chapter:** Load Control  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous clients/servers with Netty using `EventLoop`, `Channel`, pipeline handlers, codecs, TCP/UDP, `ByteBuf`, backpressure, and lifecycle management.  
> **Focus:** Setting explicit limits on **executing tasks**, **queued tasks**, and **accepted-but-unfinished requests**. When load exceeds processing capacity, the system must slow down the sender or reject cleanly instead of accumulating unbounded work in memory.

## 1. Why Bound Both Queues and In-Flight Work?

Netty's `EventLoop` operates asynchronously, yet that does not give CPUs, databases, or downstream services infinite capacity. A `Channel` can receive data faster than business logic can process it. If the application immediately pushes every request into an unbounded `ExecutorService` queue, waiting work and wait times scale with load.

For example, an order-processing server has 8 workers. Each request averages 100 ms in a business operation. Under ideal conditions each worker handles roughly 10 requests/s, so total capacity is around **80 requests/s**. If clients continuously send 200 requests/s, the excess **120 requests/s** piles into the queue regardless of how fast Netty reads TCP.

A long queue causes multiple issues simultaneously:

- **Tail latency spikes:** requests sit in the queue for seconds before starting; SLAs may expire while still waiting.
- **Heap/native memory bloat:** every queued task retains a request, `ByteBuf`, object graph, callback, trace context, or related resources.
- **Cascading overload:** client retries and timeouts inject even more new work.
- **Masking overload:** CPU may stay below 100% while queue depth and wait times climb relentlessly.
- **Unfairness across clients:** one busy connection can monopolize shared slots, starving other clients.
- **Prolonged incidents:** even after traffic drops, a huge backlog takes a long time to drain.

The goal is managing **work in progress (WIP)**, including both running tasks and accepted-but-waiting requests. For a request that already produced a response not yet written because of a slow-reading peer, its resources should remain counted in the budget until released.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish inbound queues, business queues, active work, and Netty outbound buffers.
2. Design **global**, **per-Channel**, and **per-downstream-resource** limits.
3. Understand the difference between `setAutoRead(false)`, `Channel.isWritable()`, `WriteBufferWaterMark`, and `ThreadPoolExecutor` task bounds.
4. Assemble a Netty pipeline bounding tasks and queues with an on-full rejection policy without blocking the `EventLoop`.
5. Release permits and `ByteBuf` instances exactly once across success, error, close, and cancellation paths.
6. Measure queue wait, WIP, rejection rate, and test the system under overload.

## 2. Which Queues Exist?

Do not lump all pending data together as “the queue.” Each layer has its own bounds and bottleneck signals.

| Accumulation Point | Held Data | Primary Control | What to Measure |
| --- | --- | --- | --- |
| TCP receive buffer / `Channel` ingress | Bytes arrived at kernel or Netty | Pause reading, TCP receive window, frame limits | Inbound bytes, receive rate, connections |
| Protocol decoders | Bytes/messages not yet forming a complete frame | `LineBasedFrameDecoder`, `LengthFieldBasedFrameDecoder`, body limits | Frame size, decode errors, memory |
| **Business queue** | Tasks accepted but not yet running | `ArrayBlockingQueue` or equivalent bounded queue | Queue depth, wait time, rejections |
| **Active business work** | Tasks executing CPU/I/O | Worker count, semaphores, downstream concurrency limits | Active count, execution duration |
| Per-`Channel` pending requests | Client requests without final outcome | Per-channel WIP quota, `autoRead`, timeouts | Outstanding/channel, fairness |
| Outbound write buffer | Responses not yet written to socket | `Channel.isWritable()`, write buffer watermarks | Pending outbound bytes, writability |
| Downstream resources | DB queries, RPCs, connection-pool leases | Dedicated semaphores, bounded DB pools, timeouts | Active/queued downstream requests |

**No single Netty switch bounds all of these queues.** For example, `WriteBufferWaterMark` governs writable state based on pending outbound bytes in `ChannelOutboundBuffer`; it does **not** cap business queues or requests waiting on a database. Conversely, bounding `ThreadPoolExecutor` size does not stop Netty from decoding thousands more requests in a single read cycle.

### 2.1. Lifecycle States of a Request

```mermaid
flowchart LR
    A["TCP bytes"] --> B["Framing / decode"]
    B --> C{"Admission control"}
    C -->|"Budget available"| D["Business queue (bounded)"]
    D --> E["Worker processing"]
    E --> F["Response pending write"]
    F --> G["Complete / release slot"]
    C -->|"Out of budget"| H["Reject / close or pause"]
```

You can define these metrics:

- `active_work`: tasks actively executing business logic.
- `queued_work`: tasks accepted but not yet started.
- `outstanding_work`: accepted requests whose full lifecycle has not finished, potentially including responses pending write.
- `rejected_work`: requests rejected due to exceeding capacity.
- `queue_wait`: time from queue admission until a worker starts.
- `work_duration`: actual execution time excluding queue wait.

If `outstanding` is held until response write completion, typically **`outstanding >= active + queued`**; the difference reflects the response/cleanup phase. Document metric semantics clearly so numbers are not misinterpreted.

## 3. Sizing Load Budgets with Numbers

### 3.1. Choosing Limits Based on Real Capacity

Roughly, Little's Law for a steady-state system gives:

\[
L = \lambda W
\]

Where `L` is average work in the system, `λ` is average completion rate (requests/s), and `W` is average time a request spends in the system (seconds). This highlights the trend: whenever arrival rate exceeds completion rate over sustained periods, an unbounded queue grows indefinitely.

Choose limits using measured load, p95/p99 latency, SLA targets, and real DB/CPU capacity. Increasing queue length creates no extra processing throughput; it mainly trades rejection rate for wait time.

An illustrative configuration might set:

| Limit | Assumed Value | Meaning |
| --- | ---: | --- |
| Business workers | 4 | Max 4 concurrent tasks in the demo pool |
| Pool queue | 64 | Max 64 accepted tasks waiting for a worker |
| Server-wide admission slots | 68 | Global cap covering running, queued, and possibly writing responses |
| Per-`Channel` pause-read threshold | 16 | Pause reading more when pending reaches threshold |
| Per-`Channel` resume-read threshold | 8 | Resume only once pending drops enough to prevent flapping |
| Per-`Channel` hard cap | 24 | Guard against decoder bursts exceeding soft threshold |

These are **teaching values, not production defaults**. Using two thresholds `HIGH=16`, `LOW=8` creates hysteresis: a paused Channel resumes reading only after backlog falls significantly, avoiding oscillation on every completed task.

### 3.2. Multi-Tier Quotas

A practical system designs budgets across distinct layers:

```text
Global accepted requests <= GLOBAL_MAX
  ├── Per-channel accepted requests <= CHANNEL_HARD_LIMIT
  ├── Business workers running <= WORKER_COUNT
  ├── Business queued <= QUEUE_CAPACITY
  └── Downstream concurrency <= DB/RPC_LIMIT
```

Limits work together. A global semaphore alone cannot ensure fairness across clients; per-channel quotas curb single-connection monopolization; dedicated downstream limits stop workers from jointly overwhelming the DB.

**By count and by bytes:** a 10 KB request and a 10 MB request do not have equal memory cost. When payload sizes vary widely, add a `queued_bytes` budget, cap frame/body sizes, or segregate queues by task type.

### 3.3. Choosing What Happens When Full

Three common options, depending on the protocol:

1. **Pause reading** via `channel.config().setAutoRead(false)` to slow intake into the application. When pressure eases, re-enable under explicit conditions.
2. **Controlled rejection** at admission: HTTP can return 429 or 503 with `Retry-After` per policy; custom TCP protocols can send a short bounded error frame or close the channel.
3. **Throttle emission at the source**: in bidirectional protocols with credits/windows or ACKs, the receiver advertises remaining capacity and the sender caps in-flight work.

Never use an unbounded queue to avoid making a rejection decision. When outbound is already congested, writing too many “busy” responses can worsen congestion; you may need to close the channel instead of queuing error replies.

## 4. Coordinating `autoRead`, `isWritable`, and Business Queue Limits

### 4.1. What Does `setAutoRead(false)` Do?

When `AUTO_READ` is enabled, Netty automatically schedules inbound reads. Calling `channel.config().setAutoRead(false)` stops **continuing to automatically schedule transport reads**; it does not erase already-read bytes, cancel decoded frames, or drop requests already in the pipeline. Therefore, a **hard admission limit** is still required.

When conditions improve, `setAutoRead(true)` restores automatic reading; agree on a single owner for toggling this flag. If multiple handlers toggle `AUTO_READ` without coordination, one handler can re-enable reads while another remains overloaded.

### 4.2. What Does `Channel.isWritable()` Do?

`Channel.isWritable()` reflects Netty write-buffer state against configured thresholds plus any user-defined writability flags. Configure it via:

```java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024));
```

When pending outbound bytes rise past the high watermark, the channel usually becomes `!isWritable()`; once below the low watermark, it becomes writable again. Listen to `channelWritabilityChanged()` and throttle response generation when outbound backs up.

**Never treat `isWritable() == true` as proof you can generate infinite responses.** It is a flow-control signal for the outbound buffer, not a substitute for queue/permit limits. Write-buffer bytes do not necessarily equal kernel unsent bytes or application payloads held elsewhere.

### 4.3. A Coherent Strategy

When a request arrives, the handler checks per-channel and global quotas before submitting a task to the bounded worker pool. If pending hits the soft threshold, disable `autoRead`; once work completes and the channel is writable again, re-enable reading. If the hard cap is breached or no global slot remains, reject/close the connection. Write responses from the proper Netty context; never block the EventLoop waiting on workers.

```mermaid
flowchart TD
    R["Receive framed request"] --> Q{"Per-channel hard limit ok?"}
    Q -->|"No"| X["BUSY / close Channel"]
    Q -->|"Yes"| P{"Global permit available?"}
    P -->|"No"| X
    P -->|"Yes"| S["Increment pending; submit to bounded pool"]
    S --> T{"Executor accepts task?"}
    T -->|"No"| U["Return permit + pending; reject"]
    T -->|"Yes"| W["Worker processes"]
    W --> C["Dispatch callback to EventLoop"]
    C --> O["writeAndFlush response"]
    O --> F["WriteFuture done; release permit"]
    F --> V{"pending <= LOW and Channel writable?"}
    V -->|"Yes"| Y["Resume autoRead if paused by self"]
    V -->|"No"| Z["Keep backpressure active"]
```

## 5. Java Netty Example: Bounded Queue and Per-Channel Quota

The example uses **Netty 4.1.x** and **JDK 17**. The TCP server reads UTF-8 lines and replies `OK:<data>`. To simulate slow business logic, workers call `Thread.sleep(75)`—strictly inside the **bounded business pool**, never on the `EventLoop`. In production, if downstream supports true asynchronous APIs, prefer those to avoid tying up threads, while still keeping WIP caps until completion.

Create `BoundedWorkServer.java`:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.channel.WriteBufferWaterMark;

import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class BoundedWorkServer {
    private static final int WORKERS = 4;
    private static final int QUEUE_LIMIT = 64;
    private static final int GLOBAL_LIMIT = WORKERS + QUEUE_LIMIT;

    // Shared pool and queue created once for the server.
    // AbortPolicy avoids running business work on EventLoop when queue is full.
    private static final ThreadPoolExecutor BUSINESS =
            new ThreadPoolExecutor(
                    WORKERS, WORKERS, 0, TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(QUEUE_LIMIT),
                    new ThreadPoolExecutor.AbortPolicy());

    // Tracks accepted but unfinished requests (including writing response).
    private static final Semaphore GLOBAL_SLOTS =
            new Semaphore(GLOBAL_LIMIT);

    public static void main(String[] args) throws Exception {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup io = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                    .group(boss, io)
                    .channel(NioServerSocketChannel.class)
                    .option(ChannelOption.SO_BACKLOG, 128)
                    .childOption(
                            ChannelOption.WRITE_BUFFER_WATER_MARK,
                            new WriteBufferWaterMark(
                                    32 * 1024, 64 * 1024))
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ch.pipeline()
                                    .addLast("frame",
                                            new LineBasedFrameDecoder(4096))
                                    .addLast("decoder",
                                            new StringDecoder(
                                                    StandardCharsets.UTF_8))
                                    .addLast("encoder",
                                            new StringEncoder(
                                                    StandardCharsets.UTF_8))
                                    .addLast("business",
                                            new BoundedBusinessHandler());
                        }
                    });

            Channel listener = bootstrap.bind(9000).sync().channel();
            System.out.println("Bounded Netty server on :9000");
            listener.closeFuture().sync();
        } finally {
            // Only main waits for shutdown; never block EventLoop.
            BUSINESS.shutdown();
            BUSINESS.awaitTermination(15, TimeUnit.SECONDS);
            boss.shutdownGracefully().syncUninterruptibly();
            io.shutdownGracefully().syncUninterruptibly();
        }
    }

    // Separate instance per Channel, never @Sharable.
    private static final class BoundedBusinessHandler
            extends SimpleChannelInboundHandler<String> {

        private static final int HIGH = 16;
        private static final int LOW = 8;
        private static final int HARD_LIMIT = 24;

        // Mutated only on the Channel's EventLoop.
        private int outstanding;
        private boolean pausedByThisHandler;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String line) {

            // Hard limit handles extra frames already delivered
            // after autoRead switched to false.
            if (outstanding >= HARD_LIMIT
                    || !GLOBAL_SLOTS.tryAcquire()) {
                overload(ctx);
                return;
            }

            outstanding++;
            pauseReadIfNeeded(ctx);

            // String is immutable; does not hold an auto-released ByteBuf.
            final String request = line;
            try {
                BUSINESS.execute(() -> {
                    String response;
                    try {
                        response = doBusinessWork(request);
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        response = "ERROR: interrupted\n";
                    } catch (RuntimeException failure) {
                        response = "ERROR: processing failed\n";
                    }

                    final String wireResponse = response;
                    try {
                        // Return to EventLoop before mutating
                        // outstanding, autoRead, and pipeline state.
                        ctx.executor().execute(
                                () -> deliverResponse(ctx, wireResponse));
                    } catch (RejectedExecutionException shuttingDown) {
                        // EventLoop stopped: Channel cannot serve callback,
                        // but global slot must still be returned.
                        GLOBAL_SLOTS.release();
                    }
                });
            } catch (RejectedExecutionException poolIsFull) {
                // Executor rejected, so task was not accepted.
                outstanding--;
                GLOBAL_SLOTS.release();
                overload(ctx);
            }
        }

        private static String doBusinessWork(String request)
                throws InterruptedException {
            // Simulates blocking I/O strictly on a business worker.
            Thread.sleep(75);
            return "OK:" + request.toUpperCase(Locale.ROOT) + "\n";
        }

        private void deliverResponse(
                ChannelHandlerContext ctx, String response) {
            if (!ctx.channel().isActive()) {
                completeOne(ctx);
                return;
            }

            ctx.writeAndFlush(response)
                    .addListener((ChannelFutureListener) future -> {
                        // Release slot only after write future completes.
                        // Under queue/window congestion, slot is held longer.
                        if (!future.isSuccess()) {
                            ctx.close();
                        }
                        completeOne(ctx);
                    });
        }

        private void completeOne(ChannelHandlerContext ctx) {
            outstanding--;
            GLOBAL_SLOTS.release();
            resumeReadIfAllowed(ctx);
        }

        private void pauseReadIfNeeded(ChannelHandlerContext ctx) {
            Channel ch = ctx.channel();
            if (outstanding >= HIGH || !ch.isWritable()) {
                if (!pausedByThisHandler
                        && ch.config().isAutoRead()) {
                    pausedByThisHandler = true;
                    ch.config().setAutoRead(false);
                }
            }
        }

        private void resumeReadIfAllowed(ChannelHandlerContext ctx) {
            Channel ch = ctx.channel();
            if (pausedByThisHandler
                    && ch.isActive()
                    && ch.isWritable()
                    && outstanding <= LOW) {
                pausedByThisHandler = false;
                ch.config().setAutoRead(true);
            }
        }

        @Override
        public void channelWritabilityChanged(ChannelHandlerContext ctx)
                throws Exception {
            if (!ctx.channel().isWritable()) {
                pauseReadIfNeeded(ctx);
            } else {
                resumeReadIfAllowed(ctx);
            }
            ctx.fireChannelWritabilityChanged();
        }

        private void overload(ChannelHandlerContext ctx) {
            // Demo protocol: short notice then close.
            // If outbound is already congested, do not enqueue more writes.
            if (ctx.channel().isWritable()) {
                ctx.writeAndFlush("BUSY\n")
                        .addListener(ChannelFutureListener.CLOSE);
            } else {
                ctx.close();
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Channel failure: " + cause);
            ctx.close();
        }
    }
}
```

### 5.1. Execution Flow of the Example

1. `LineBasedFrameDecoder(4096)` caps frame size before building a `String`; unbounded lines are rejected. `StringDecoder` yields a standard string so the handler retains no unreleased `ByteBuf`.
2. Per-`Channel` `outstanding` is tracked on the `EventLoop`. Hard limit 24 stops any single client from exceeding the unfinished request cap even if one read cycle decoded extra frames.
3. `GLOBAL_SLOTS.tryAcquire()` is non-blocking admission control. On failure, the handler rejects immediately instead of calling `acquire()` and stalling the `EventLoop`.
4. `BUSINESS.execute()` submits tasks to up to 4 workers and a queue of 64. `AbortPolicy` raises `RejectedExecutionException` when full; the catch branch returns the permits.
5. When `outstanding` reaches `HIGH` or outbound becomes unwritable, the handler disables auto-read. Once unfinished requests drop to `LOW` and the channel is writable, it re-enables reading.
6. Upon completion, the worker posts the result back to `ctx.executor()` before calling `writeAndFlush` and updating handler state. Permits are released only once the write future completes or the closed connection discards the response.
7. If the Channel closes while workers are busy, tasks may still finish and fire callbacks; callbacks detect `!isActive()` and return slots. Never release the same slot once in `channelInactive` and again in the callback.

**Distinguish the two thresholds:** `HARD_LIMIT=24` is the safety fence when the decoder already emitted extra frames; `HIGH=16` is the soft threshold to **pause new data** before hitting the hard limit. If the sender keeps pushing too fast, the application rejects once total budget runs out.

### 5.2. What Is Guaranteed vs. Not Yet Guaranteed

The example is deliberately kept simple to highlight backpressure, yet real deployments require further considerations:

- **Response ordering:** 4 workers may finish requests on the same Channel **out of arrival order**. Real protocols need request/correlation IDs, or a serial executor / outstanding cap of 1 if strict ordering is required.
- **Outbound memory:** by holding slots until write future completion, unfinished responses continue occupying budget. You still need limits on response size, queued bytes, connection count, and total native memory.
- **Connection close / task cancellation:** the example does not cancel running tasks when a client disconnects. Production needs cancellation, timeouts, idempotent release, and ensuring each permit is released once—even when cancelled in the queue.
- **Global fairness:** a shared semaphore caps total requests without guaranteeing fairness per tenant or IP. Add per-tenant quotas and class-based queues/schedulers.
- **Pool lifecycle:** a real server stops accepting traffic, drains active connections and tasks within a deadline, and then shuts down executors/EventLoops. If forcing executor shutdown drops queued tasks, reclaim held permits and resources accordingly.
- **Async workloads:** if business work is non-blocking RPC/DB, you do not need one waiting thread per request, but you still need a quota on unfinished `CompletionStage`/downstream operations.
- **Socket-level backpressure:** `setAutoRead(false)` does not instantaneously force the peer to stop sending; data may remain in kernel buffers and the pipeline. The TCP receive window reacts gradually; senders should also use credits/ACKs where appropriate.
- **`AUTO_READ` ownership:** the example assumes this handler exclusively owns toggling `AUTO_READ`. With multiple pause reasons, track independent pause flags and resume only when **all** reasons clear.

### 5.3. When Handling `ByteBuf` Instead of `String`

If `SimpleChannelInboundHandler<ByteBuf>` passes a buffer to another worker, remember Netty **auto-releases the inbound `ByteBuf`** once `channelRead0` returns. Never capture it directly like this:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf in) {
    workerPool.execute(() -> use(in)); // WRONG: in may already be released.
}
```

Two valid options depending on size and policy:

```java
// Option A: copy needed data into an independent object
byte[] payload = ByteBufUtil.getBytes(in);
workerPool.execute(() -> process(payload));

// Option B: retain if keeping ByteBuf, release exactly once
ByteBuf retained = in.retainedDuplicate();
try {
    workerPool.execute(() -> {
        try {
            process(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    retained.release(); // No worker took ownership.
    throw rejected;
}
```

This snippet illustrates **buffer ownership** alone; quotas, timeouts, and response flow must still be layered on as in the main example. Never call `retain()` to “fix” a leak without specifying who releases on task cancellation, timeout, or full queue.

## 6. Choosing Overload Policies by Protocol and SLA

The processor must decide **what happens to unaccepted requests**.

| Policy | When to Use | Notes |
| --- | --- | --- |
| Fail fast with structured error | HTTP/APIs with error codes and retry-aware clients | HTTP often uses 429 (sender limit) or 503 (server overload); consider `Retry-After` |
| Reply `BUSY` then close TCP | Simple line protocols, connections holding too much work | Cap response size; avoid writing when outbound is already congested |
| Pause inbound | Temporary backlog; clients can wait on TCP/credits | Requires high/low watermarks and hard limits; pause is not instantaneous |
| Reduce client send concurrency | Protocols controlled/designed by both sides | Credits/windows/tokens feed back real intake capacity |
| Drop messages per policy | Loss-tolerant best-effort telemetry | Never apply carelessly to transactions, audits, or payments |
| Dedicated priority/queues by group | Multiple tenants or service tiers | Prevent starvation; define priorities and reserved budgets |

**Never use `CallerRunsPolicy` carelessly in a Netty pipeline.** When the pool fills, it runs the business task directly on the thread calling `execute()`—which is the `EventLoop`—blocking every Channel sharing that EventLoop. Similarly, avoid `newFixedThreadPool(n)` unless you realize its default queue is a virtually unbounded `LinkedBlockingQueue` of `Integer.MAX_VALUE`.

For loss-intolerant workloads, build a durable ingestion layer: confirm requests are durably written to storage/queues before ACKing, throttle producers to consumption capacity, and enforce idempotency plus bounded retries. **In-memory worker queues do not replace durable message brokers.**

## 7. Measuring and Testing Overload

### 7.1. Minimum Metric Set

| Metric | Meaning | Alert Condition to Consider |
| --- | --- | --- |
| `business.queue.depth` | Tasks waiting in `ThreadPoolExecutor` | Rising steadily, hovering near limit |
| `business.active` | Actively executing workers | Consistently pinned at max workers |
| `business.outstanding.global` | Acquired permits, including pending responses | Sustained near cap |
| `business.outstanding.per_channel` | Unfinished requests on a connection | Specific Channels repeatedly hitting HIGH/HARD |
| `business.queue.wait.p95/p99` | Wait before worker starts | Exceeding latency budget |
| `business.exec.duration.p95/p99` | Business execution duration | Spiking due to slow downstream |
| `business.rejected.count` | Requests rejected on overload | Spikes or sustained elevated rate |
| `netty.channel.unwritable.time` | Time write buffer stayed congested | Slow-reading clients / outbound bottleneck |
| `event_loop.lag` and CPU | Whether EventLoop runs on schedule | Delayed callbacks, blocking code |
| `heap.used`, direct memory, GC | Actual memory and allocation pressure | Growing abnormally with queue size |

`BUSINESS.getQueue().size()` and `BUSINESS.getActiveCount()` are useful for observation, yet they are **point-in-time snapshots**, not atomic admission values. Admission must use bounded queues, permits, and race-safe `tryAcquire`/`execute` calls.

Add tags for service, request type, outcome, and tenant (within cardinality limits), and **never** attach user ID or request ID to every histogram. Keep traces/logs on sampled errors for debugging while avoiding logging sensitive payloads.

### 7.2. Test Scenarios

1. **Below-capacity load:** clients send light traffic; queue stays near 0, responses succeed, zero rejections.
2. **Short burst:** many clients send a brief spike; total outstanding never breaches the cap, queue stays <= 64, p99 rises briefly then recovers.
3. **Sustained overload:** queue fills; `BUSY`/channel-close rate rises cleanly; no unbounded heap growth.
4. **One greedy client:** one Channel sends many lines; verify per-Channel pending stays <= HARD while other clients still get served.
5. **Client stops reading responses:** outbound turns unwritable; reads pause; pending responses stay bounded.
6. **Abnormally slow business logic:** increase processing time; observe queue wait, saturation, timeouts, and downstream load.
7. **Mid-flight disconnect:** client closes socket while worker is busy; on completion, global permit returns without double-release.
8. **Executor rejects tasks:** configure a tiny pool to saturate easily; verify `RejectedExecutionException` is handled and no blocking runs on EventLoop.
9. **`ByteBuf` ownership:** for `ByteBuf` pipelines, run with appropriate leak detection and verify reject/timeout paths have zero leaks/refcount bugs.
10. **Recovery:** after burst ends, queue drains, `AUTO_READ` re-enables properly, and latency recovers.

**Invariants to assert:**

```text
0 <= global_outstanding <= GLOBAL_LIMIT
0 <= channel_outstanding <= HARD_LIMIT
0 <= executor_queue_depth <= QUEUE_LIMIT
active_workers <= WORKERS
rejected_request => never enters business processing
accepted_request => permit released exactly once at end of lifecycle
blocked_channel => resumes only when all pause causes clear
```

Where retries exist, also measure retry/duplicate rates, queue wait, and deadlines. Never let expired requests occupy workers for seconds when they carry zero business value.

## 8. Common Mistakes and Fixes

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Heap grows while CPU is low | Unbounded queue, large payloads, or long-held callbacks | Bounded queue + byte budget + frame limits |
| Once pool fills, all TCP connections stall | `CallerRunsPolicy` runs blocking work on EventLoop | Use abort policy and proper worker pool |
| `channelRead0` still fires after `setAutoRead(false)` | Frames/bytes already entered pipeline before pause | Add hard admission limit |
| `isWritable()` is always true yet DB overloads | Write buffer is unrelated to DB concurrency | Add downstream semaphore and timeouts |
| Reading pauses and never recovers | Missing low watermark/resume callback or wrong pause flag | Synchronize pause causes and resume conditions |
| One tenant consumes all capacity | Only global limit exists, no fairness | Per-tenant quotas, tiering, or fair scheduler |
| Responses arrive out of request order | Multiple workers execute concurrently per Channel | Request IDs or serial processing |
| Direct memory leaks under overload | `ByteBuf.retain()` not released on reject/cancel | Clear ownership, single release |
| Many responses written and queued endlessly | Outbound congested without monitoring writability | Stop emitting/reading via watermarks and pending cap |
| Traffic dropped yet p99 stays high | Old backlog still draining | Queue time budget, early reject, deadline-aware queue |
| `Semaphore.acquire()` freezes EventLoop | Blocking wait for permit inside handler | Use `tryAcquire()` and reject/pause |
| Duplicate request execution after retries | Client retries without idempotency | Request IDs, deduplication, and retry budgets |

## 9. Practice Exercises

### Exercise 1: Bounding Work in Progress

A server handles up to 5,000 connections, each capable of sending 100 consecutive requests. Business logic uses 16 workers and a 20-connection DB pool. Propose `GLOBAL_LIMIT`, `QUEUE_LIMIT`, per-channel `HIGH/LOW/HARD`, and DB concurrency limits, and state what **load-test evidence** is required to validate your choices. Do not size limits solely from max connection count.

### Exercise 2: Tuning Policy for a Slow-Reading Client

Have a client send 50 lines without reading responses. Measure `Channel.isWritable()`, pending outbound bytes, `outstanding`, and queue depth. Determine when to pause inbound and when to resume. Explain why business quotas and outbound watermarks must work together.

### Exercise 3: Fixing a Resource Leak

Suppose a handler retains a `ByteBuf` via `retainedDuplicate()` for a worker, but the `RejectedExecutionException` catch block forgets to release it. Describe the exact buffer lifecycle across three cases: task succeeds, task is rejected, and task is cancelled when the channel closes.

### Exercise 4: Guaranteeing Response Ordering

Modify the sample design so responses return in strict arrival order per Channel despite varying worker execution times. Compare two options: allowing only one active request per Channel vs. using request IDs with a bounded reorder buffer. Explain why the reorder buffer needs its own cap.

### Self-Check Questions

- Why does increasing queue capacity fail to increase sustained throughput?
- Why is `Channel.isWritable()` insufficient to bound a business queue?
- When can `setAutoRead(false)` still allow several `channelRead0` calls afterward?
- Why is `CallerRunsPolicy` especially dangerous on an `EventLoop`?
- At which termination paths must permits and `ByteBuf` instances be released?
- Does a single shared bounded queue guarantee fairness across clients?

**Core takeaway:** Backpressure in Netty must bound **work already accepted but not yet finished**. Cap worker counts and queues, enforce global/per-channel quotas, pause reads by thresholds, watch outbound writability, release resources accurately, and reject early when capacity is gone. This is how servers preserve latency and stability when load exceeds capacity.
