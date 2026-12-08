# Setting Per-Connection Memory and Work Limits

In the **TCP server** chapter of module **RUNTIME_NETWORK_ENGINE_NETTY**, an asynchronous server can serve thousands of `Channel`s using a small number of `EventLoop`s. This is Netty's strength, yet it also creates an operational problem: **no single connection may be allowed to hold unbounded memory or generate unbounded work**. A slow-reading peer, one flooding requests continuously, or one holding incomplete frames can cause total resource usage to spike even without any obvious "forgotten release" bug in the code.

For instance, suppose a server has 10,000 connections; if each holds 100 pending requests carrying 64 KiB payloads each, payload data alone reaches roughly 61 GiB. Moving all processing onto an executor with an unbounded queue merely shifts the bottleneck from the EventLoop to the queue. Checking `Channel.isWritable()` alone also fails to bound inbound cumulation, task payloads, or TLS memory.

The **goal** of this lesson is to design a two-dimensional bounding mechanism:

- **Per connection:** in-flight request count, total bytes currently held by the application, pending outbound response bytes, request rate, and completion time per request.
- **Server-wide:** open Channel count, total in-flight requests/bytes, worker count and business executor queue depth, total direct/heap memory, and headroom.

> **Key rule:** Measure bytes at allocation or ownership-transfer boundaries; bound both **counts** and **sizes**; return quotas precisely when work finishes; use backpressure instead of blocking the EventLoop. `maxFrameLength`, `WriteBufferWaterMark`, and `ReferenceCountUtil.release` are all necessary, yet **none of them alone is a hard cap on total memory**.

The lesson uses Java and Netty 4.1.x, explaining TCP framing, `ByteBuf`, reference counting, bounded executors, `ChannelPipeline`, write futures, and `EmbeddedChannel` testing. These are the building blocks required for a TCP server capable of operating under asynchronous load while avoiding direct memory hoarding and blocking EventLoop work.

## 1. Learning Objectives

After this lesson, you can:

1. List the memory consumers of a TCP connection, from codec cumulation to outbound write queues.
2. Distinguish `maxFrameLength`, in-flight byte limits, running task counts, and high/low write watermarks.
3. Design **per-Channel** and **global** quotas with a clear check ordering.
4. Avoid executors with unbounded queues and safely handle `RejectedExecutionException`.
5. Copy `ByteBuf` data into a snapshot only after admission; never access buffers after auto-release.
6. Pause/resume inbound reads using `setAutoRead(false/true)` without blocking the EventLoop.
7. Distinguish inbound backpressure from `isWritable()` for outbound backpressure.
8. Return quotas accurately on success, error, rejection, Channel closure, or late business task completion.
9. Write a TCP server with frame caps, per-connection job/byte limits, a global budget, and a bounded worker pool.
10. Test success, rejection, slow client, channel closure, and resource cleanup paths.

## 2. Resource Anatomy of a TCP Connection

A Netty `Channel` can traverse multiple layers before a response truly leaves the system:

```mermaid
flowchart LR
    SOCKET["TCP socket / kernel buffers"] --> TLS["TLS record buffers<br/>if SslHandler enabled"]
    TLS --> DEC["Framing decoder<br/>cumulation"]
    DEC --> APP["Business handler<br/>ByteBuf / DTO / snapshots"]
    APP --> QUEUE["Business executor<br/>bounded queue + running tasks"]
    QUEUE --> OUT["Outbound ByteBuf<br/>write buffer"]
    OUT --> SOCKET
    APP -. "admission/quota" .-> LIMIT["Per-Channel budget"]
    QUEUE -. "global reservation" .-> GLOBAL["Server-wide budget"]
    OUT -. "isWritable / watermarks" .-> FLOW["Read backpressure"]
```

Even when every handler eventually calls `release()`, memory can still climb because too many messages are **validly retained** waiting for work. The issue here is **retention and queue depth**, not strictly a memory leak.

### 2.1. Memory Sources to Distinguish

| Resource source | Measurement | Typical owner |
| --- | --- | --- |
| TCP/kernel receive/send buffers | Socket options, OS metrics | OS and transport configuration |
| TLS handshake/record buffers | Active TLS sessions, direct memory, RSS | `SslHandler` / TLS engine |
| Framing decoder cumulation | Inbound frame size, incomplete frames, hold duration | Decoder and connection timeout policy |
| Decoded inbound `ByteBuf` | `readableBytes()`, `refCnt()` | Handler currently owning the frame |
| Application snapshot/DTO | Total bytes held per Channel | Business admission/owner |
| Pending business tasks | Job count and bytes in queue + running | Business executor + application |
| Unfinished outbound data | Bytes submitted by handler to write, `isWritable()` | Outbound handler/Channel |
| Pooled allocator reserved memory | `PooledByteBufAllocatorMetric` | Netty allocator; may cache chunks for reuse |
| Observability/metadata | Map entries, timers, contexts, and requests | Session/application state |

A metric like `readableBytes() == 20` does not reveal whether the buffer has a 4 KiB capacity or holds a `retainedSlice` pinning a 4 MiB backing allocation. Conversely, an allocator pool keeping a released chunk for reuse is **not automatically** a leak.

### 2.2. Logical Memory Quotas Differ from Hard RSS Caps

Suppose you cap snapshots per Channel at 16 KiB. That is a limit on **application-owned in-flight bytes**. It excludes:

- Allocator memory rounded up by size classes.
- `ByteToMessageDecoder` cumulation or frames already entering the pipeline.
- Outbound messages written via other handlers.
- JDK thread stacks and native memory.
- TLS buffers and kernel buffers.
- Java heap holding queue entries, DTOs, and metadata.

Hence, application quotas are **one component** of the memory budget. Monitoring total RSS/container limits remains mandatory; per-connection thresholds must be chosen alongside server-wide admission limits.

## 3. Selecting Necessary Limits

A realistic server should combine **multiple types of limits**, not just a single `MAX_BYTES` variable.

| Limit | Illustrative example | Goal |
| --- | ---: | --- |
| Max Channels | Based on host memory/FD capacity | Prevent unbounded connections |
| Single frame size | 4 KiB payload | Prevent oversized individual requests |
| In-flight jobs per Channel | 4 | Prevent one peer from hogging workers |
| In-flight snapshots per Channel | 16 KiB | Prevent holding large aggregate payloads |
| Total server-wide in-flight jobs | 128 | Fair distribution across Channels |
| Total server-wide snapshot bytes | 1 MiB | Hard budget for application-reserved snapshots |
| Business executor threads | 4 | Avoid thread-per-connection allocation |
| Business executor queue | 64 | Bound waiting work |
| Pending response bytes per Channel | 64 KiB | Avoid unbounded outbound generation |
| Write buffer watermarks | Low 8 KiB / high 32 KiB | Drive `isWritable()` and inbound pauses |
| Request deadline | Per SLA, e.g., 2 seconds | Avoid holding slots indefinitely |
| Max malformed/overload violations | Per policy | Disconnect peers repeating invalid requests |

**Values in the table are illustrative only**, not universal recommendations. A real-time game backend requires different thresholds than file uploads or RPC. Measure payload distributions, concurrency, latency, and throughput before picking production thresholds.

### 3.1. Job Limits and Byte Limits Do Not Substitute for Each Other

Bounding only **job count** lets 4 jobs of 10 MiB each still hold 40 MiB/connection. Bounding only **bytes** lets 100,000 empty or tiny requests allocate hundreds of thousands of task objects and futures.

Therefore, admission must check both simultaneously:

```text
newJobCount      = currentJobs + 1
newSnapshotBytes = currentBytes + incomingPayloadBytes

ALLOW if:
    newJobCount <= MAX_JOBS_PER_CHANNEL
and newSnapshotBytes <= MAX_BYTES_PER_CHANNEL
and globalJobCount + 1 <= MAX_GLOBAL_JOBS
and globalBytes + incomingBytes <= MAX_GLOBAL_BYTES
and executor can accept work
```

Under concurrency, a naive "check-then-increment" across threads can race. Per-Channel fields should be owned by the respective EventLoop; server-wide counters need synchronization primitives or an explicit budget coordinator.

### 3.2. Use Subtraction to Avoid Integer Overflow

Instead of computing:

```java
if (usedBytes + incomingBytes > maxBytes) {
    reject();
}
```

with untrusted input and integer arithmetic, addition can overflow. Once `incomingBytes >= 0` and `0 <= usedBytes <= maxBytes` are verified, use:

```java
if (incomingBytes > maxBytes - usedBytes) {
    reject();
}
```

Counters must also be asserted non-negative in tests and released **exactly once** when a reservation completes.

## 4. Designing Staged Admission

A request intake path should follow this sequence:

```mermaid
flowchart TD
    A["Inbound bytes"] --> B{"Valid framing, under max?"}
    B -->|"No"| X["Reject/close per protocol"]
    B -->|"Yes"| C{"Channel has job & byte slots?"}
    C -->|"No"| R["BUSY / pause / close"]
    C -->|"Yes"| D{"Global budget available?"}
    D -->|"No"| R
    D -->|"Yes"| E["Reserve quota"]
    E --> F["Copy snapshot or retain with owner"]
    F --> G{"Bounded executor accepts?"}
    G -->|"No"| H["Rollback reservation + reject"]
    G -->|"Yes"| I["Worker processes"]
    I --> J["Completion on EventLoop"]
    J --> K["Return quota, check Channel, bounded write"]
```

This is **multi-layer** admission:

1. **Framing:** enforce limits right at the decoder before oversized messages reach handlers.
2. **Per-Channel:** one connection cannot exhaust business resources.
3. **Global:** 10,000 connections each hitting their local caps still cannot exceed the server-wide snapshot budget.
4. **Executor:** even with quota remaining, the pool/queue can still reject; must roll back.
5. **Completion:** return quota once, including on business errors or closed Channels.

### 4.1. Where to Place Quotas in the Pipeline?

A length-prefixed TCP pipeline can look like:

```text
NioSocketChannel
  ├─ Optional SslHandler
  ├─ LengthFieldBasedFrameDecoder(MAX_FRAME)
  ├─ Quota-aware inbound handler
  └─ Other application handlers (if any)
```

The decoder protects only **one frame**. The handler downstream of the decoder enforces admission on total in-flight work. If you need hard limits on cumulation even before a frame completes, add deadline/rate policies and potentially a custom decoder with its own accounting.

### 4.2. Reserve Before Allocating the Snapshot

If a payload is 4 KiB long, check budgets and reserve **before calling** `new byte[4096]` or `ByteBuf.copy()`. If copying fails, release the reservation. If the executor rejects, release the reservation. If the worker accepts, ownership of the reservation moves to a clearly defined completion/cancellation path.

Never follow "allocate all work first, check queue later" because spikes can hit right between those two steps.

## 5. Reference Counting and Ownership of Pending Work

In Netty, inbound `ByteBuf`s typically carry `refCnt()`. If a handler receives a frame and hands it off to a worker thread, understand its lifetime:

- `SimpleChannelInboundHandler<ByteBuf>` auto-releases after `channelRead0()` by default.
- Passing a `ByteBuf` directly into an async lambda without `retain()` or copying risks **use-after-release**.
- `retain()` keeps backing memory alive, but does not isolate data from concurrent mutations by other threads.
- `copy()` or a `byte[]` snapshot isolates byte storage and reduces race risks at the cost of allocation.
- `retainedSlice()` can pin a huge backing allocation just to keep a small payload.

### 5.1. Choice for the Main Example: Bounded Snapshot

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf frame) {
    int n = frame.readableBytes();

    // Already verified quotas before doing this.
    byte[] snapshot = new byte[n];
    frame.getBytes(frame.readerIndex(), snapshot);

    // After the callback, the base class may release frame.
    // The worker uses only snapshot, never frame.
    submitBounded(snapshot);
}
```

This snippet illustrates ownership, not a full handler; `submitBounded` must handle rejections and cleanup. Do not keep `frame` inside executor callbacks. If zero-copy is required, design reference ownership across every success, reject, cancel, timeout, and close branch.

### 5.2. Accounting Properly for the Snapshot Lifecycle

A snapshot can sit in one of several states:

| State | Memory still held? | Who returns the quota? |
| --- | --- | --- |
| Reserved, snapshot not yet allocated | Logical reservation only | Allocation path on failure |
| Snapshot allocated, not yet submitted | Yes | Submission path on rejection |
| In executor queue | Yes | Task/cancellation owner |
| Task currently running | Yes | Completion owner once task finishes using it |
| Completed, EventLoop callback pending | Result/state may remain | Completion callback or EventLoop shutdown fallback |
| Channel closed, task still running | Yes until worker finishes | Do not release early in `channelInactive` |
| Quota released and no references left | No valid application-owned snapshot | Must never release a second time |

**Closing a Channel does not automatically cancel a Runnable already accepted by a worker pool.** To cancel tasks, the application must manage both queued and running tasks; never release buffers while a task is still reading them.

### 5.3. Quota Release vs. Actual Memory

With `byte[]` snapshots, returning quota only means the application no longer counts the array as active work. Java heap is reclaimed depending on GC, not necessarily shrinking right away. With pooled `ByteBuf`s, `release()` returns the reference to the allocator, yet chunks may stay cached for reuse. Do not treat a zero counter as proof that RSS dropped to zero.

## 6. EventLoop as the Owner of Per-Channel State

A Netty `Channel` is bound to one `EventLoop`; I/O callbacks and tasks dispatched through the Channel's executor are normally serialized on that EventLoop.

The following state can live in a handler **instantiated separately for each Channel**:

```java
private int inflightJobs;
private long inflightBytes;
private long pendingResponseBytes;
private boolean closing;
private int rejections;
```

If all read callbacks, completion callbacks, and writability callbacks update these variables on the same `ctx.executor()`, `synchronized` is unnecessary for those fields in this model.

**Never share a single handler with mutable per-Channel fields across multiple Channels** unless using `Channel.attr(...)` or isolated state storage. Never annotate a handler with `@Sharable` when it holds per-connection counters. Global counters, in contrast, require synchronization because multiple EventLoops access them.

### 6.1. Worker Completions Must Return to the EventLoop

Incorrect:

```java
businessPool.execute(() -> {
    inflightJobs--;                  // Race: worker mutates Channel state.
    ctx.channel().config().setAutoRead(true);
});
```

Cleaner contract:

```java
businessPool.execute(() -> {
    String result = doBusinessWork(snapshot);

    ctx.executor().execute(() -> {
        inflightJobs--;
        inflightBytes -= snapshot.length;
        if (ctx.channel().isActive()) {
            ctx.writeAndFlush(result);
        }
        refreshReadState(ctx);
    });
});
```

The second snippet is a skeleton omitting error, rejection, and EventLoop shutdown branches; the complete example in Section 10 includes those paths.

## 7. Bounded Executor: Limit Both Threads and Queue

Moving blocking database/file/remote calls off the EventLoop is right, yet **offloading does not mean creating unbounded tasks**.

Do not use:

```java
ExecutorService pool = Executors.newCachedThreadPool();
```

for uncontrolled business work, as thread counts can explode. Similarly, `Executors.newFixedThreadPool(n)` uses an unbounded queue in standard JDK implementations, so bounding threads alone fails to protect memory.

A bounded pool:

```java
ThreadPoolExecutor pool = new ThreadPoolExecutor(
    4, 4,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<Runnable>(64),
    new ThreadPoolExecutor.AbortPolicy()
);
```

- At most 4 tasks run concurrently on the pool's 4 threads.
- The queue accepts at most 64 waiting tasks.
- When both workers and queue are full, `execute` throws `RejectedExecutionException`.
- Callers must roll back any reservations made before submission.
- Do not use `CallerRunsPolicy` from the EventLoop for potentially blocking work: that policy can run the business task directly on the EventLoop itself, adding latency to every Channel sharing that thread.

### 7.1. Executor Queues Must Pair with Byte Budgets

64 queued jobs of 1 KiB each differ drastically from 64 jobs of 10 MiB each. Therefore, the global budget must track **bytes** in addition to queue slots.

Also monitor queue age and task duration. A queue of 64 tasks can still breach SLAs if each task takes 2 seconds. When wait times exceed deadlines, retries/cancellations must stay consistent with operation idempotency.

### 7.2. CPU-Bound vs. Blocking I/O

For CPU-bound work, proper worker counts are benchmarked against CPU cores, per-task cost, and contention. For blocking I/O, size concurrency according to downstream dependencies (connection pools, QPS, timeouts), rather than blindly inflating threads to mask downstream latency.

The Netty EventLoop should only perform framing, lightweight validation, admission, and asynchronous response writes; never wait on `Future.get()`, `Thread.sleep()`, blocking JDBC, blocking disk I/O, or synchronous remote SDKs inside `channelRead0()`.

## 8. Outbound Backpressure and Response Limits

Inbound quotas do not protect against peers that **read slowly**. Netty maintains an outbound write buffer and `Channel.isWritable()`; when pending outbound bytes exceed the high watermark, the Channel becomes unwritable until bytes drain down to the low watermark.

Example configuration:

```java
.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(
        8 * 1024, 32 * 1024
    )
)
```

**Watermarks are not a hard cap.** Applications can still keep calling `writeAndFlush` while a Channel is unwritable, pushing pending bytes even higher. Therefore, you must:

1. Check `isWritable()` before generating more large responses.
2. Enforce a **pending outbound byte budget** per Channel.
3. Pause producers/inbound reads when outbound faces pressure.
4. Return outbound budget when the write Future completes.
5. Enforce deadlines and close policies for peers reading too slowly.

### 8.1. Self-Accounting Bytes Written Whose Futures Have Not Finished

```java
int responseBytes = 4 + body.length; // Header length + payload.
pendingResponseBytes += responseBytes;

ctx.writeAndFlush(encodedFrame)
    .addListener(future -> {
        pendingResponseBytes -= responseBytes;
        if (!future.isSuccess()) {
            ctx.close();
        }
        refreshReadState(ctx);
    });
```

Here `encodedFrame` is a `ByteBuf` holding the frame; after `writeAndFlush`, ownership moves to the outbound pipeline, so the caller never calls `release()` on it again. The byte count in the budget is an **application estimate** for messages written by this handler, not the exact bytes Netty/OS actually allocated or sent to the peer.

### 8.2. Why Not Use isWritable as the Sole Quota?

`isWritable()` reflects the Channel's write-buffer writability condition. It does not measure:

- ByteBufs waiting inside the business executor.
- Decoder cumulation.
- TLS memory.
- Data queued in other services.
- Number of in-flight requests.
- Cached pooled memory.

Even on outbound, remember watermarks signal pressure and aid throttling; they **cannot stop** callers from invoking write beyond budget unless the application checks explicitly.

## 9. AutoRead, Pause/Resume, and Fairness

`channel.config().setAutoRead(false)` is one way to curb new automatic read cycles when a connection is overloaded. Once capacity returns, `setAutoRead(true)` resumes reading.

```mermaid
stateDiagram-v2
    [*] --> READING
    READING --> PAUSED: inflight full / outbound unwritable
    PAUSED --> READING: completion + capacity restored
    READING --> CLOSING: fatal error / abuse threshold
    PAUSED --> CLOSING: timeout / transport failure
    CLOSING --> CLOSED: Channel close
    CLOSED --> [*]
```

### 9.1. AutoRead Does Not Erase Already-Arrived Data

Setting `autoRead=false` does not:

- Evict TCP bytes already sitting in the kernel socket receive buffer.
- Drop inbound messages already emitted by the decoder in the current batch.
- Immediately stop the peer from sending more bytes.
- Free snapshots and tasks already sitting in the executor.
- Replace protocol frame limits.

When multiple frames arrive in a single read, processing callbacks can keep receiving further frames even after disabling auto-read. Thus, **every frame** must still go through admission and reject/close policies.

### 9.2. Multiple Pause Reasons Must Have a Shared Owner

If handler A pauses due to business quota and handler B pauses due to outbound pressure, handler A must not re-enable `autoRead` merely because a business slot freed up while the Channel is still unwritable.

A single state function should combine all reasons:

```java
boolean allowRead =
    !closing
    && inflightJobs < maxJobs
    && inflightBytes < maxInflightBytes
    && pendingResponseBytes < lowOutboundThreshold
    && ctx.channel().isWritable();

ctx.channel().config().setAutoRead(allowRead);
```

This code only illustrates the case where **a single handler** owns `autoRead`. Production setups with multiple quotas/decoders need an explicit flow-control coordinator; never let multiple handlers toggle `autoRead` independently without shared state.

### 9.3. Avoiding Starvation

If one Channel sends floods of tiny requests and the server always prioritizes it, other Channels may starve. Per-Channel job and byte limits curb monopolization, while global scheduling also needs:

- Quotas per client/account/tenant.
- Rate limiters and controlled admission priority.
- Deadlines and caps on slot hold time.
- Fair queues or weighted scheduling if workloads demand it.
- Metrics to detect a small group of Channels consuming most capacity.

## 10. Complete Example: TCP Server with Per-Connection Quotas

The Netty 4.1 example below implements the protocol:

```text
Request:
[4-byte big-endian length][1..4096 byte payload]

Response:
[4-byte big-endian length][ASCII status payload]

Example responses:
OK bytes=5 checksum=532\n
ERR EMPTY\n
ERR BUSY\n
```

**Illustrative policies:**

- Each inbound frame is capped at 4096 payload bytes.
- Each connection allows at most 4 jobs and 16 KiB of in-flight snapshots.
- Server-wide limits allow at most 128 jobs and 1 MiB total of in-flight snapshots.
- Business executor has 4 workers and a queue of 64 jobs.
- Handler-generated outbound carries a 64 KiB pending budget per Channel.
- On temporary overload, reply `ERR BUSY`; after three rejections in one session, close after sending the final error.
- If outbound becomes non-writable or response budget is insufficient, close rather than queueing another response.
- Data passed to workers is a `byte[]` copy **allocated only after reservation succeeds**.
- Each child Channel gets **its own handler instance**, without `@Sharable`.
- The example business task merely computes a checksum so no JDBC/file/network is needed; in production, substitute a service with proper timeouts, bounded concurrency, and cancellation policies.

### 10.1. Netty 4.x Java Code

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
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

public final class BudgetedTcpServer {
    private static final int MAX_PAYLOAD = 4 * 1024;
    private static final int HEADER_BYTES = 4;
    private static final int MAX_FRAME = HEADER_BYTES + MAX_PAYLOAD;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        ThreadPoolExecutor business = new ThreadPoolExecutor(
            4, 4, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<Runnable>(64),
            new ThreadPoolExecutor.AbortPolicy()
        );

        GlobalReservations global =
            new GlobalReservations(128, 1024L * 1024);

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(
                        8 * 1024, 32 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_FRAME,
                                    0, HEADER_BYTES, 0, HEADER_BYTES,
                                    true))
                            .addLast("quota",
                                new ConnectionQuotaHandler(
                                    business, global));
                    }
                })
                .bind("127.0.0.1", 9103)
                .sync()  // Wait only on the main thread.
                .channel();

            System.out.println("Listening on 127.0.0.1:9103");
            server.closeFuture().sync();
        } finally {
            // Wait for accepted work to finish before shutting down EventLoops.
            // Production needs explicit deadlines and draining policies.
            business.shutdown();
            if (!business.awaitTermination(
                    30, TimeUnit.SECONDS)) {
                System.err.println(
                    "Business tasks still running during shutdown");
            }
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    // Thread-safe global quota across multiple EventLoops.
    static final class GlobalReservations {
        private final int maxJobs;
        private final long maxBytes;
        private final AtomicInteger jobs = new AtomicInteger();
        private final AtomicLong bytes = new AtomicLong();

        GlobalReservations(int maxJobs, long maxBytes) {
            this.maxJobs = maxJobs;
            this.maxBytes = maxBytes;
        }

        boolean tryReserve(int n) {
            if (n < 0 || n > maxBytes) {
                return false;
            }

            // Count jobs first to prevent unbounded tiny tasks.
            for (;;) {
                int current = jobs.get();
                if (current >= maxJobs) {
                    return false;
                }
                if (jobs.compareAndSet(current, current + 1)) {
                    break;
                }
            }

            for (;;) {
                long current = bytes.get();
                if (n > maxBytes - current) {
                    jobs.decrementAndGet(); // Roll back job slot.
                    return false;
                }
                if (bytes.compareAndSet(current, current + n)) {
                    return true;
                }
            }
        }

        void release(int n) {
            bytes.addAndGet(-n);
            jobs.decrementAndGet();
        }

        int activeJobs() {
            return jobs.get();
        }

        long activeBytes() {
            return bytes.get();
        }
    }

    // SEPARATE instance for each TCP child Channel.
    static final class ConnectionQuotaHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        private static final int MAX_JOBS_PER_CHANNEL = 4;
        private static final long MAX_JOB_BYTES = 16L * 1024;
        private static final long MAX_PENDING_OUT = 64L * 1024;
        private static final int MAX_REJECTIONS = 3;

        private final ThreadPoolExecutor business;
        private final GlobalReservations global;

        // Read/write only on this Channel's EventLoop.
        private int inflightJobs;
        private long inflightBytes;
        private long pendingOutBytes;
        private int rejections;
        private boolean closing;

        ConnectionQuotaHandler(
                ThreadPoolExecutor business,
                GlobalReservations global) {
            this.business = business;
            this.global = global;
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf frame) {
            if (closing || !ctx.channel().isActive()) {
                return; // Base handler auto-releases inbound frame.
            }

            int n = frame.readableBytes();
            if (n == 0) {
                send(ctx, "ERR EMPTY\n", false);
                return;
            }

            if (inflightJobs >= MAX_JOBS_PER_CHANNEL
                    || n > MAX_JOB_BYTES - inflightBytes) {
                rejectBusy(ctx);
                refreshRead(ctx);
                return;
            }

            if (!global.tryReserve(n)) {
                rejectBusy(ctx);
                refreshRead(ctx);
                return;
            }

            // Allocate snapshot only AFTER global reservation succeeds.
            byte[] snapshot;
            try {
                snapshot = new byte[n];
                frame.getBytes(frame.readerIndex(), snapshot);
            } catch (RuntimeException invalidRead) {
                global.release(n);
                throw invalidRead;
            }

            inflightJobs++;
            inflightBytes += n;

            try {
                // Once task is accepted, worker/completion owns
                // responsibility for releasing the reservation.
                business.execute(
                    () -> runBusiness(ctx, snapshot, n)
                );
            } catch (RejectedExecutionException fullQueue) {
                // Pool rejected task: roll back immediately.
                inflightJobs--;
                inflightBytes -= n;
                global.release(n);
                rejectBusy(ctx);
            }

            refreshRead(ctx);
            // Base class auto-releases frame when callback returns.
        }

        private void runBusiness(
                ChannelHandlerContext ctx,
                byte[] snapshot,
                int reservedBytes) {
            String result;
            try {
                // Replace with real business work having timeouts/bounds.
                int checksum = 0;
                for (byte b : snapshot) {
                    checksum = (checksum + (b & 0xff)) & 0xffff;
                }
                result = "OK bytes=" + snapshot.length
                    + " checksum=" + checksum + "\n";
            } catch (RuntimeException failure) {
                // Do not expose internal exceptions to the client.
                result = "ERR INTERNAL\n";
            }

            final String response = result;
            try {
                // Serialize back to EventLoop to update per-Channel
                // counters and decide whether to write.
                ctx.executor().execute(
                    () -> complete(ctx, reservedBytes, response)
                );
            } catch (RejectedExecutionException stopping) {
                // EventLoop shut down: no callback will run.
                // Global reservation must still be returned.
                global.release(reservedBytes);
            }
        }

        private void complete(
                ChannelHandlerContext ctx,
                int reservedBytes,
                String response) {
            try {
                if (!closing && ctx.channel().isActive()) {
                    send(ctx, response, false);
                }
            } finally {
                inflightJobs--;
                inflightBytes -= reservedBytes;
                global.release(reservedBytes);
                refreshRead(ctx);
            }
        }

        private void rejectBusy(ChannelHandlerContext ctx) {
            rejections++;
            boolean closeAfter =
                rejections >= MAX_REJECTIONS;
            send(ctx, "ERR BUSY\n", closeAfter);
        }

        private void send(
                ChannelHandlerContext ctx,
                String response,
                boolean closeAfterWrite) {
            if (!ctx.channel().isActive()) {
                return;
            }

            byte[] payload =
                response.getBytes(StandardCharsets.US_ASCII);
            int wireBytes = HEADER_BYTES + payload.length;

            // Do not queue another response when peer reads slowly.
            if (!ctx.channel().isWritable()
                    || wireBytes > MAX_PENDING_OUT - pendingOutBytes) {
                closing = true;
                ctx.close();
                return;
            }

            ByteBuf out = ctx.alloc().buffer(
                wireBytes, wireBytes);
            out.writeInt(payload.length);
            out.writeBytes(payload);

            pendingOutBytes += wireBytes;
            if (closeAfterWrite) {
                closing = true;
                ctx.channel().config().setAutoRead(false);
            }

            // Transfer ownership of out to Netty outbound pipeline.
            ChannelFuture future = ctx.writeAndFlush(out);
            future.addListener(done -> {
                pendingOutBytes -= wireBytes;

                if (closeAfterWrite || !done.isSuccess()) {
                    closing = true;
                    ctx.close();
                } else {
                    refreshRead(ctx);
                }
            });
            refreshRead(ctx);
        }

        private void refreshRead(ChannelHandlerContext ctx) {
            if (!ctx.channel().isActive()) {
                return;
            }

            // Only this handler coordinates autoRead in the demo.
            boolean allowed = !closing
                && inflightJobs < MAX_JOBS_PER_CHANNEL
                && inflightBytes < MAX_JOB_BYTES
                && pendingOutBytes < MAX_PENDING_OUT / 2
                && ctx.channel().isWritable();

            if (ctx.channel().config().isAutoRead() != allowed) {
                ctx.channel().config().setAutoRead(allowed);
            }
        }

        @Override
        public void channelWritabilityChanged(
                ChannelHandlerContext ctx) {
            refreshRead(ctx);
            ctx.fireChannelWritabilityChanged();
        }

        @Override
        public void channelInactive(
                ChannelHandlerContext ctx) {
            // Stop accepting new requests/responses.
            closing = true;
            // Tasks already in the pool still finish on their own,
            // or go through a designed cancellation owner.
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Framing/transport errors can render the stream
            // untrustworthy; demo chooses to close.
            System.err.println(
                "TCP connection error: "
                    + cause.getClass().getSimpleName());
            closing = true;
            ctx.close();
        }
    }
}
```

### 10.2. Frame Processing Path in the Code

1. `LengthFieldBasedFrameDecoder` ensures frames do not exceed `MAX_FRAME`. The handler receives a `ByteBuf` containing only the payload.
2. `channelRead0` checks for empty data, per-Channel job count, and in-flight bytes.
3. `GlobalReservations.tryReserve` uses atomics to reserve both job count and total bytes. If either check fails, it rolls back what was acquired.
4. After reserving, the handler allocates a `byte[]` snapshot and submits it to `ThreadPoolExecutor`.
5. If the pool rejects, the handler decrements per-Channel counters, returns the global reservation, and sends `ERR BUSY` per policy.
6. The worker computes the checksum on the snapshot without touching the auto-released inbound `ByteBuf`.
7. The worker dispatches a small completion task back to `ctx.executor()`. If the EventLoop has stopped and rejects new tasks, the worker returns the global reservation on the fallback branch.
8. Completion decrements counters, returns the reservation, and sends the response only if the Channel is still open and not closing.
9. When outbound `writeAndFlush` completes, the listener returns the pending outbound byte budget; it does not re-release `out` handed over to Netty.
10. When the Channel closes, accepted tasks **do not have their snapshots freed early** in `channelInactive`. They complete/clean up independently, preventing use-after-release on inbound buffers.

For `byte[]` snapshots, workers do not need to call `ReferenceCountUtil.release`; Java GC reclaims the array once unreferenced. If using retained `ByteBuf`s instead of snapshots, ensure a single-release path across every success, reject, cancel, and shutdown branch.

### 10.3. Remaining Limitations of the Demo

This demo is for learning ownership and admission, **not a complete RSS hard-cap mechanism**:

- Decoder cumulation, allocator chunks, TLS, JVM, and kernel socket buffers sit outside `GlobalReservations` counters.
- Every payload byte is copied once; for large payloads, compare streaming/retained buffers and apply different budgets.
- The worker pool runs a fast checksum; if replaced with blocking I/O lacking deadlines, jobs can hold reservations for a long time.
- `refreshRead` assumes one handler owns `autoRead`. Pipelines with multiple flow-control owners need a shared coordinator.
- Error writes when outbound is congested choose to **close the Channel**, because queueing yet another response would worsen queue depth.
- Within one inbound batch, the decoder may have emitted extra frames before `autoRead` turned off; every frame must still go through admission.
- `ThreadPoolExecutor.shutdown()` in the example waits for accepted work, whereas production needs shutdown/drain/cancel with deadlines and monitoring of uncooperative tasks.
- If the runtime hits `OutOfMemoryError` or fatal JVM errors, recovery belongs at the operational layer; a snapshot quota cannot protect against all allocations.
- The code assumes standard asynchronous Netty operations succeed. With custom encoders/handlers, also test synchronous failures and error-path ownership.

## 11. Java Client to Test the Protocol

The client below uses blocking JDK sockets **only to illustrate the wire format**, never inside a Netty EventLoop. It writes big-endian length fields and reads responses in the same format.

```java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class BudgetedTcpClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9103);
             DataOutputStream out =
                 new DataOutputStream(socket.getOutputStream());
             DataInputStream in =
                 new DataInputStream(socket.getInputStream())) {

            socket.setSoTimeout(5000);

            for (String message : new String[]{
                    "hello", "world", "Netty"}) {
                byte[] body =
                    message.getBytes(StandardCharsets.US_ASCII);

                out.writeInt(body.length);
                out.write(body);
                out.flush();

                int n = in.readInt();
                if (n < 0 || n > 1024) {
                    throw new IllegalStateException(
                        "Invalid response length: " + n);
                }

                byte[] response = new byte[n];
                in.readFully(response);
                System.out.print(
                    new String(response, StandardCharsets.US_ASCII));
            }
        }
    }
}
```

Example output:

```text
OK bytes=5 checksum=532
OK bytes=5 checksum=552
OK bytes=5 checksum=532
```

Checksum values are the sum of ASCII bytes modulo 65536. The client validates response length before allocating the array. Because the client sends one request and awaits its response, it normally **does not hit the in-flight quota**; to test overload, add a client pipelining multiple frames without waiting, or use `EmbeddedChannel` with a rejecting executor.

### 11.1. Testing a Fast-Sending or Slow-Reading Peer

Two distinct load patterns need measurement:

- **Fast sender:** Client sends hundreds of pipelined frames. Observe that per-Channel job count stays at most 4, in-flight snapshots stay within 16 KiB, whether the executor rejects, and whether inbound `autoRead` pauses.
- **Slow receiver:** Client stops reading responses. Observe `isWritable`, pending response bytes, write Future durations, and Channels closed due to timeouts/policy.

To generate real pressure, use multiple connections and realistic rates; with tiny responses and ultra-fast checksums in the demo, loopback tests may rarely hit watermarks. Do not conclude "quotas don't work" merely because a single test run failed to build a backlog.

## 12. Processing Time and Per-Connection Deadlines

Quotas cap the **number** of active jobs, yet one task can hold a slot for a long time. If every Channel holds 4 hung jobs, the server can still pin thousands of valid snapshots without making progress.

Configure:

- Total deadline per request.
- Dedicated timeouts for database/remote dependencies.
- Limits on time spent waiting in the executor queue.
- Connection idle/read timeouts and limits on time to finish a frame.
- Drain deadlines during shutdown.

### 12.1. Timeouts Do Not Automatically Free Memory

Calling `Future.cancel(true)` may set the interrupt flag, yet does not guarantee arbitrary blocking I/O libraries stop immediately. If a task is reading a retained `ByteBuf`, releasing it directly inside a timeout handler causes use-after-release. Therefore:

1. Separate a request's timed-out state from the worker actually finishing.
2. Do not send a success response to the Channel after the deadline expires.
3. Keep the reservation/buffer until the consumer stops using it and completes cleanup.
4. If a pending task is evicted from the queue before running, an owner must return the quota; `finally` inside the Runnable **will not run**.
5. Use request IDs/idempotency when retries can cause side effects.

The demo does not cancel tasks inside `channelInactive`, so accepted tasks finish and return quota even after the connection closes. This is a simple, testable trade-off. Production should implement a cancellation state machine if jobs are heavy or long-running.

### 12.2. Do Not Rely Solely on ReadTimeoutHandler for Deadlines

A peer trickling a few bytes steadily can evade a "no read activity" timeout while keeping an incomplete frame open. If the protocol allows large uploads, enforce a **frame completion deadline** or minimum progress rate, not just idle timeouts. Only when both framing and quotas are bounded can memory residency be reasonably estimated.

## 13. Server-Wide Limits and Tenant Fairness

Per-Channel quotas are insufficient when an attacker can open many connections.

Suppose:

```text
MAX_JOBS_PER_CHANNEL = 4
MAX_JOB_BYTES_PER_CHANNEL = 16 KiB
ACTIVE_CHANNELS = 10,000

Worst-case per-Channel aggregate:
10,000 × 16 KiB = 156.25 MiB
```

If each Channel is also allowed 64 KiB outbound:

```text
10,000 × 64 KiB = 625 MiB
```

And roughly 4 KiB decoder cumulation per connection:

```text
10,000 × 4 KiB ≈ 39.1 MiB
```

The sum of these three logical portions under simultaneous load reaches roughly **820 MiB**, excluding allocator/heap/TLS/kernel overhead. In the demo, the 1 MiB global budget caps active snapshots so all 156 MiB of snapshots cannot coexist; however, it **does not shrink** the other sources.

### 13.1. Two Budget Tiers

A real system can enforce:

```text
Channel-level:
  maxFrameBytes
  maxJobsPerChannel
  maxInflightBytesPerChannel
  maxPendingOutboundBytesPerChannel

Server-level:
  maxConnections
  maxGlobalJobs
  maxGlobalInflightBytes
  maxExecutorQueueSize
  maxWorkerThreads
  maxGlobalOutboundBytes
  CPU / memory headroom
```

Add **account/tenant/IP** quotas if a user can open multiple Channels. Per-Channel limits alone do not stop an attacker from opening thousands of connections to consume the global pool.

### 13.2. Designing Global Quotas Without Bottlenecks

An `AtomicLong` or `AtomicInteger` fits small examples. Under extreme traffic, CAS contention can climb; sharded budgets, admission coordinators, or per-EventLoop token allocations can help. Before optimizing, however, prove the atomic counter is a bottleneck via profiling and preserve the no-overshoot invariant.

Do not pick `LongAdder` for check-then-reserve **hard limits**, as it is optimized for statistics rather than atomic conditional reservations.

## 14. Resources When a Connection Closes

Closing the socket does not magically vanish everything in the application. Remaining items may include:

- Tasks submitted but not yet started.
- Tasks currently running on the business executor.
- Retained `ByteBuf`s used by async tasks.
- Timers and scheduled retries.
- Outbound responses awaiting write.
- Session maps, pending request futures, and callbacks.
- Server-wide reservations.

A cleanup flow:

```mermaid
flowchart TD
    CLOSE["Channel inactive / close requested"] --> STOP["Stop admission"]
    STOP --> TIMERS["Cancel timers / mark requests cancelled"]
    TIMERS --> TASKS["Accepted business tasks finish or cancel safely"]
    TASKS --> RELEASE["Owner releases snapshots/ByteBuf and quotas"]
    RELEASE --> LATE["Drop late response, never write closed Channel"]
    LATE --> METRIC["Assert active jobs/bytes converge toward zero"]
```

### 14.1. Release Exactly Once, Never Early

If workers use `byte[]` snapshots, there is no `refCnt`, yet quotas must still be returned only when ownership ends. If workers hold `retainedDuplicate()`, release exactly once after the consumer stops using it. If a worker is canceled before running, provide an explicit cleanup path.

**Never call `global.release(n)` unconditionally in both `channelInactive` and the completion callback**, as doing so decrements the same reservation twice. Designate a single owner or use an idempotent state machine tested for races.

### 14.2. Close-After-Flush for Protocol Errors

For a final error response, you can write:

```java
ctx.writeAndFlush(errorFrame)
    .addListener(ChannelFutureListener.CLOSE);
```

The main example chooses to close immediately if outbound is already unwritable rather than stuffing an error frame into a congested queue. If framing or TLS is broken, also consider skipping application responses to avoid worsening the state.

### 14.3. Server Shutdown

Well-ordered shutdown stops accepting new connections, marks draining, rejects new admissions, awaits accepted work within a deadline, closes remaining Channels, and stops EventLoops/workers. If forced to stop abruptly, ensure cleanup paths exist for unstarted tasks and held resources. The demo shuts down the pool with `shutdown()` so accepted tasks get a chance to finish, rather than `shutdownNow()` wiping queues without a quota-returning owner.

## 15. Measurement and Invariant Verification

You need **application** metrics, not only JVM metrics:

| Metric | Purpose |
| --- | --- |
| Active Channels | Detect connection growth/leaks |
| In-flight jobs per Channel (histogram) | Verify fairness and job caps |
| In-flight bytes per Channel | Measure retained payload snapshots |
| Global active jobs/bytes | Verify total admission budgets |
| Executor active threads / queue depth | Identify worker bottlenecks |
| Executor rejected count | Measure overload and policy triggers |
| Pending outbound bytes | Detect slow-reading peers |
| Channel writability / pause duration | Measure time spent under backpressure |
| Frame too large / malformed count | Distinguish faulty traffic and abuse |
| Request queue wait / execution latency | Identify tail latency and deadlines |
| Late completions after close | Spot timeout and cleanup logic behavior |
| Direct/heap allocator memory | Assess real memory pressure |
| JVM RSS / native memory / GC | Observe whole-process footprint |

Key invariants:

```text
0 <= inflightJobs <= MAX_JOBS_PER_CHANNEL
0 <= inflightBytes <= MAX_JOB_BYTES_PER_CHANNEL
0 <= globalJobs <= MAX_GLOBAL_JOBS
0 <= globalBytes <= MAX_GLOBAL_BYTES
0 <= pendingOutBytes <= MAX_PENDING_OUT (for demo handler)

After all Channels/tasks drain:
  globalJobs == 0
  globalBytes == 0
```

These invariants apply to counters managed by your code. Do not claim `globalBytes == 0` means direct memory or RSS is zero.

### 15.1. Avoid High-Cardinality Telemetry

Do not use individual Channel IDs, request IDs, or user IDs as time-series metric labels. Store aggregates/histograms by service/operation/tenant class instead. When debugging specific incidents, use structured logs with controlled correlation IDs and never log raw sensitive payloads.

## 16. Testing with EmbeddedChannel

`EmbeddedChannel` is well-suited for testing handler admission, rejection, and ownership without opening real sockets. It does not reproduce exact kernel receive buffers, TCP congestion, TLS latency, or host direct memory fragmentation.

### 16.1. Testing Executor Task Rejection

A **deterministic** way to exercise the reject branch is passing an already shut-down `ThreadPoolExecutor`: `execute` throws `RejectedExecutionException`. The test below uses nested classes from `BudgetedTcpServer`; place it in the same package or adjust visibility for testing.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class BudgetedTcpEmbeddedTest {
    public static void main(String[] args) {
        ThreadPoolExecutor rejectedPool = new ThreadPoolExecutor(
            1, 1, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<Runnable>(1));
        rejectedPool.shutdown(); // Any new submission is rejected.

        BudgetedTcpServer.GlobalReservations global =
            new BudgetedTcpServer.GlobalReservations(
                8, 1024 * 1024);

        EmbeddedChannel ch = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                4 + 4096, 0, 4, 0, 4, true),
            new BudgetedTcpServer.ConnectionQuotaHandler(
                rejectedPool, global)
        );

        try {
            ByteBuf input = Unpooled.buffer(9);
            input.writeInt(5);
            input.writeBytes(
                "hello".getBytes(StandardCharsets.US_ASCII));

            ch.writeInbound(input);
            ch.runPendingTasks();

            ByteBuf output = ch.readOutbound();
            if (output == null) {
                throw new AssertionError("Missing BUSY response");
            }

            try {
                int length = output.readInt();
                String body = output.toString(
                    StandardCharsets.US_ASCII);
                if (length != body.length()
                        || !"ERR BUSY\n".equals(body)) {
                    throw new AssertionError(
                        "Unexpected response: " + body);
                }
            } finally {
                output.release();
            }

            if (global.activeJobs() != 0
                    || global.activeBytes() != 0) {
                throw new AssertionError(
                    "Reservation leak after executor reject");
            }
            if (!ch.isActive()) {
                throw new AssertionError(
                    "First BUSY rejection must keep Channel open");
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

**Why does this test matter?** The code path reserves quota and allocates a snapshot before the pool rejects. If rollback is forgotten, even though the request never ran, counters stay permanently elevated until the Channel or server reports false overload. The test also releases the outbound `ByteBuf` retrieved via `readOutbound()`.

### 16.2. Testing Per-Channel Limits

To test when 4 jobs are already in flight, use a controlled business executor that holds tasks unfinished. In production implementations, inject a fake `Executor` or scheduler that can be manually stepped. Never rely on arbitrary `Thread.sleep` calls that make tests flaky.

Tests should prove:

1. With 4 jobs holding slots, the fifth request is not submitted.
2. In-flight bytes never exceed `16 KiB`.
3. Global budget does not increase for rejected requests.
4. Once a completion runs, the slot returns and the Channel accepts new requests.
5. If the Channel closes before completion, the task still returns quota and does not write a response.

### 16.3. Testing Byte Totals

Give a small global budget and create multiple `EmbeddedChannel`s sharing `GlobalReservations`. Submit near-max frames and keep tasks pending, verifying a new Channel cannot exceed the global budget even while still having local quota left.

Exercise both paths:

- Insufficient global bytes.
- Sufficient global bytes, exhausted global job slots.

Both must reject without producing negative reservations or overshooting limits.

### 16.4. Testing Inbound Framing and ByteBuf Lifecycle

A test suite should verify:

| Test | Assertion |
| --- | --- |
| Incomplete header length | Decoder does not emit a frame prematurely |
| Incomplete body | Decoder holds cumulation within limits |
| Frame exceeds max | `TooLongFrameException` and close policy |
| Valid frame | Business handler receives exact payload |
| Inbound auto-release | `ByteBuf` not retained past callback |
| Business snapshot | Worker never reads a released buffer |
| Executor rejection | Both local/global reservations roll back |
| Worker completion | Quota returned exactly once |
| Close before completion | Late result dropped, global quota returns to 0 |
| Outbound full/unwritable | Responses not queued infinitely |
| `autoRead` paused | No new read cycles until resumed |
| Multiple Channels | Local quotas independent, global quota shared |
| Scheduler shutdown | Completion does not leak global reservations |
| Double completion/cancel | Quota never returned twice |

With `EmbeddedChannel`, call `finishAndReleaseAll()` after every case, and explicitly release any outbound/inbound `ByteBuf` pulled out by the test. Never rely on a passing leak detector run alone as proof that all ownership paths are correct.

### 16.5. Integration Tests and Real Load

After unit tests, run loopback integration tests with multiple clients:

- One client sends max-sized valid frames; another sends oversized headers.
- One client sends very slowly without completing a frame.
- Multiple clients pipeline requests continuously.
- Several clients stop reading responses.
- Clients disconnect while tasks are running.
- Simulate sudden dependency latency spikes.
- Trigger shutdown while tasks are queued.
- Enable TLS and repeat to measure TLS-specific memory.

Measure p95/p99 latency, worker queue age, RSS/direct memory, rejections, active Channels, and pause durations. Tests should impose realistic resource caps; never trigger memory exhaustion on a production host.

## 17. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Bounding only frame size | Many frames/tasks still accumulate | Add per-Channel and global in-flight byte/job caps |
| Bounding only task count | A few tasks hold huge payloads | Combine per-job count and aggregate byte quotas |
| Bounding only bytes | Floods of tiny/empty requests fill queues | Add job count limits |
| Executor with unbounded queue | OOM and unpredictable latency | Bounded queue + rejection policy |
| `CallerRunsPolicy` running blocking work on EventLoop | All Channels on that EventLoop stall | Use AbortPolicy/rejection control |
| Copying payload before reserving | Memory spike prior to admission | Reserve before allocation |
| Retaining `ByteBuf` and forgetting release on cancel | Direct memory retention/leak | Explicit owner and cleanup on all states |
| Releasing `ByteBuf` in `channelInactive` while worker uses it | Use-after-release | Wait for consumer completion or use snapshots |
| Non-atomic global counter | Two Channels overshoot quota together | Synchronized CAS/reservations |
| Using `LongAdder.sum()` as a hard-limit reservation | Race overshooting the limit | CAS/atomic permit acquisition |
| Subtracting quota in both close and completion | Negative counters, invalid admissions | Single completion owner or idempotent state machine |
| Skipping rollback on pool rejection | Capacity leaked with no running task | Roll back local + global reservations |
| Calling `sync()` in handler to wait for worker | Blocks EventLoop | Asynchronous callbacks/Futures |
| Checking only `isWritable()` | Inbound/task memory still grows | Bound each layer |
| Treating watermarks as a hard cap | Still possible to over-write | Pending response budget and producer control |
| Toggling `autoRead` independently in multiple handlers | Premature resume, leaking pressure | Single flow-control owner |
| Not capping connection counts | Many idle Channels consume memory/FDs | Server-level admission control |
| Relying only on idle timeouts | Slow senders keep frames alive with trickle bytes | Overall frame deadlines / minimum rate floor |
| Testing only success paths | Hidden leaks on reject/cancel/shutdown | Test fault paths and invariants |
| Reading pool metrics as absolute "in-use" direct memory | Misdiagnosing fragmentation | Combine allocator, application, and OS metrics |

## 18. Practical Exercises

**Exercise 1 — Budget design.** With 20,000 Channels, each allowing 8 KiB decoder cumulation, 32 KiB in-flight business snapshots, and 64 KiB pending outbound, calculate worst-case logical memory. Add headroom for TLS, allocator, JVM, and kernel.

**Exercise 2 — Job limit.** Write a per-Channel counter capped at 4 incomplete requests. When the fifth arrives, return BUSY or pause per policy. Ensure job count never goes negative.

**Exercise 3 — Byte limit.** Cap snapshots at 16 KiB per Channel. Send four 4 KiB frames followed by one 1 KiB frame while tasks remain unfinished. Verify which frames are accepted and which are rejected.

**Exercise 4 — Global quota.** Use an `AtomicLong` with CAS to reserve/release total snapshot bytes. Simulate multiple EventLoops/Channels and verify the total never exceeds the cap.

**Exercise 5 — Executor rejection.** Swap the pool for an executor with queue size 1 and a deliberately slow worker. Verify `RejectedExecutionException` leaves no leaked slots or byte reservations.

**Exercise 6 — Copy vs. retain.** Replace `byte[]` snapshots with `retainedDuplicate()`. Build an ownership matrix for success, rejection, Channel close, timeout, and shutdown. When does zero-copy retain direct memory longer?

**Exercise 7 — Outbound backpressure.** Create a client that stops reading responses. Log `isWritable()`, `pendingOutboundBytes`, write Future durations, and `autoRead` pause/resume transitions.

**Exercise 8 — Inbound backpressure.** Have one handler pause for job quota and another pause for outbound pressure. Design a coordinator that resumes only when **both** conditions clear.

**Exercise 9 — Slow sender.** Client sends a 4-byte header declaring 4096 bytes, then trickles one byte per second. Add a frame deadline so connections cannot pin cumulation forever.

**Exercise 10 — Mid-flight Channel close.** Close the Channel immediately after the executor accepts a task. Verify no late response is sent and global reservation returns to 0 after the task finishes.

**Exercise 11 — Multi-tenant fairness.** One tenant opens 1,000 Channels while another opens 10. Design per-tenant quotas alongside per-Channel quotas to prevent monopolizing the global worker pool.

**Exercise 12 — Shutdown.** Trigger shutdown while 64 tasks sit in the worker queue. Explain why `shutdownNow()` discarding unstarted Runnables can leak reservations unless the application has a cancellation owner.

**Exercise 13 — Fault injection.** Make a worker throw an exception; make the EventLoop reject completion during shutdown; verify counters never go negative and bytes never leak.

**Exercise 14 — Metrics.** Build a simple dashboard tracking active channels, in-flight jobs/bytes, queue depth, rejections, channel pause time, direct memory, RSS, and p99 latency. Explain which signals distinguish a leak from overload.

**Exercise 15 — Production budget.** Pick limits matching a realistic learning-system throughput, explaining how to measure max connections, frame sizes, tail latency, and memory headroom instead of copying numbers from a blog post.

### Self-Check Questions

1. Why does a single-frame cap fail to bound total TCP server memory?
2. Why must both task count and aggregate bytes held by tasks be bounded?
3. Should quota be reserved before or after copying the payload?
4. In Netty, what is the difference between inbound buffer ownership and a `byte[]` snapshot?
5. When does `SimpleChannelInboundHandler<ByteBuf>` perform auto-release?
6. If the executor rejects, which counters must roll back?
7. Why is `CallerRunsPolicy` dangerous on an EventLoop when tasks may block?
8. Which resources does `isWritable()` reflect, and which does it not reflect?
9. Does `WriteBufferWaterMark` block subsequent `writeAndFlush()` calls?
10. Does setting `autoRead=false` discard inbound frames already inside the decoder?
11. Why can per-Channel counters rely on EventLoop serialization, whereas global counters need synchronization?
12. If a Channel closes while a task is running, should the buffer used by that task be released immediately?
13. Why is `LongAdder` unsuitable as a hard-limit quota allocator?
14. What happens if a queue is bounded yet task latency spikes?
15. How does a deadline differ from a read-idle timeout?
16. Why do global quotas not replace per-tenant quotas?
17. When a worker completes after the EventLoop has shut down, how must reservations be handled?
18. What are the limitations of `EmbeddedChannel` when testing real TCP backpressure?
19. Why can `PooledByteBufAllocator` still hold memory after `release()`?
20. When shutting down with queued work, why can you not just call `shutdownNow()` and assume all resources are cleaned up?

**Conclusion:** A reliable Netty TCP server must manage **memory and work along the connection lifecycle**, not rely solely on calling `ByteBuf.release()` correctly. Per-frame caps, job counts, snapshot bytes, outbound pending bytes, and processing deadlines must work together with server-wide quotas, bounded executor queues, backpressure, and explicit-ownership cleanup. Servers should keep admission lightweight on the EventLoop, offload slow work to workers, dispatch results via asynchronous callbacks, and check connection liveness before replying. Measure application counters, allocator metrics, and RSS to tell overload, legitimate retention, and actual leaks apart.

## References

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — ServerBootstrap](https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html)
- [Netty 4.1 API — ChannelConfig](https://netty.io/4.1/api/io/netty/channel/ChannelConfig.html)
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html)
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html)
- [Netty 4.1 API — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html)
- [Netty 4.1 API — ByteBuf](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html)
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html)
- [Netty 4.1 API — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [Java SE 21 — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Java SE 21 — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html)
