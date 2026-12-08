# Bounding Memory by Concurrent Load Rather Than Only Per Connection

> **Chapter:** Memory Allocation  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Focus:** Designing a **process-wide** memory budget when many Channels operate simultaneously, combining per-connection limits with admission control, backpressure, and asynchronous resource management.

A Netty server may run smoothly when tested with a single client, yet run out of memory as concurrent connections and in-flight requests climb. The reason is that limits like **"at most 64 KiB per request"** or **"at most 256 KiB retained per connection"** only protect **a single unit**, without bounding the **total amount of live data**. With 20,000 connections each retaining 64 KiB, that portion alone is roughly **1.22 GiB**, before counting Channels, pipelines, pooled memory, TLS, task queues, and outbound buffers.

This lesson belongs to **RUNTIME_NETWORK_ENGINE_NETTY**: building asynchronous network clients/servers with EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP; managing `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel` testing. The core issue is not merely choosing a heap or direct allocator, but **how long every byte is held, how many actors hold it concurrently, and what happens when the system fills up**.

**After this lesson, you will be able to:**

1. Estimate memory footprint from connection count, in-flight requests, payloads, queues, and processing duration.
2. Distinguish **frame-size limits, per-Channel limits, and global memory budgets**; understand why all three are required.
3. Apply a **single-release reservation/lease** when admitting a request and handing it off to workers/outbound pipelines.
4. Design policies when budgets fill up: reject, throttle, pause reads, time out, or close the Channel.
5. Identify memory regions unaccounted for by the application: decoder cumulation, TLS, allocator pools, native transports, and internal queues.
6. Test concurrency, backpressure, memory leaks, and shutdown behavior with Netty/`EmbeddedChannel`.

## 1. A Netty Server's Memory Is Not Just One ByteBuf per Request

In an asynchronous system, many resource groups can exist simultaneously:

| Component | Examples of Retained Memory | Factors Increasing It |
| --- | --- | --- |
| **Channel and `ChannelPipeline`** | Channel state, handler instances, attributes, pending events | Open connection count |
| **Socket / kernel TCP buffers** | Send/receive buffers, network backlogs | Socket count and network conditions |
| **Decoder cumulation** | `ByteBuf` holding incomplete frame fragments | Connections mid-frame, slow-sending clients |
| **In-processing payloads** | `ByteBuf`, `byte[]`, DTOs, `String`s | In-flight requests × size |
| **Executor queues** | `Runnable`s capturing requests/`ByteBuf`/closures | Arrival rate exceeding processing rate |
| **Outbound buffers** | `ByteBuf` not yet written to peer | Slow-reading peers, response production rate |
| **TLS** | Handshake state, encrypted/plaintext buffers | TLS session count and handshake state |
| **Pooled allocator** | Arenas, chunks/pages, thread caches, direct regions kept for reuse | Allocator type, thread count, peak load |
| **Native/runtime overhead** | Thread stacks, JNI/native allocations, JVM metaspace, and GC | Process settings and auxiliary resources |

Therefore, do not take **heap used** as total memory footprint. An application can still have free heap yet hit **direct/native memory** limits, cgroup/container limits, or socket limits. Conversely, raising direct memory limits will not solve an unbounded Java-heap queue of `Runnable`/`byte[]`.

**Frame limits** like **`LengthFieldBasedFrameDecoder(maxFrameLength, ...)`** only bound the size of **one frame**. They do not stop tens of thousands of Channels from each accumulating a near-maximum frame.

## 2. Mathematical Thinking: Summing by Concurrency

A rough estimate at time `t`:

\[
M_{\text{total}}(t)
\approx M_{\text{base}} + M_{\text{channels}}(t)
+ M_{\text{inbound}}(t) + M_{\text{processing}}(t)
+ M_{\text{outbound}}(t) + M_{\text{other}}(t)
\]

Where:

- **`M_base`** covers runtime/JVM and initialized pools.
- **`M_channels`** scales primarily with connection count.
- **`M_inbound`** includes bytes read that have not yet formed a complete frame, decoder buffers, and decoded messages not yet accepted for processing.
- **`M_processing`** includes data in worker queues, running tasks, copied/retained payloads, and accompanying metadata.
- **`M_outbound`** includes generated data not yet consumed fast enough by peers.
- **`M_other`** includes TLS/native resources, cached/pool memory, and other application components.

At the request level, with **C** connections, at most **R** concurrent requests per connection, and footprint **S** per request, in-flight data can reach:

\[
M_{\text{inflight}} \le C \times R \times S
\]

This is a **model-level bound**, not a physical RSS cap: if `C` and `R` are not genuinely bounded or `S` omits copies and auxiliary objects, the estimate does not hold.

### Example 1: Small Numbers Multiplied by High Concurrency

| Parameter | Value |
| --- | ---: |
| Concurrent Channels | 20,000 |
| Retained payload per Channel | 64 KiB |
| Minimum total payload | 20,000 × 64 KiB = **1,250 MiB ≈ 1.22 GiB** |
| Decoder/TLS/queues/outbound/kernel | **Not yet counted** |

Even if every Channel obeys a 64 KiB limit, total memory can still exceed server capacity.

### Example 2: Connections Do Not Grow, Yet Queues Do

Suppose **1,000 Channels**, each holding **8 requests queued for workers**, at 32 KiB per payload. Queue payloads alone can reach:

\[
1000 \times 8 \times 32\ \mathrm{KiB} = 250\ \mathrm{MiB}.
\]

If each request also holds a heap copy and an outbound `ByteBuf` simultaneously, instantaneous footprint can be substantially higher. **A thread pool with only four workers does not mean only four requests occupy RAM**: hundreds or thousands of `Runnable`s sitting in the queue still retain data.

### Example 3: Little's Law for Viewing Live Load

By Little's Law in approximate steady state:

\[
L = \lambda W
\]

Where **`L`** is average concurrent in-flight work, **`λ`** is accepted request arrival rate per second, and **`W`** is average time each request spends in the system.

At **2,000 requests/s** with an average **0.25 s** residence time, average in-flight count is roughly **500**. If downstream slows so `W` rises to **2 s** while ingress goes unthrottled, average in-flight work can climb to roughly **4,000**. That is why **timeouts, concurrency limits, and read pacing** directly govern memory.

**Assumption:** The formula guides near-steady-state systems; bursts and tail latency distributions can push peaks well above averages. Design for **realistic peaks and headroom**, not average `W` alone.

## 3. Three Complementary Limit Layers

### Layer A — Per-Message/Frame Limit

- Bound frame length in the decoder.
- Validate length prefixes against negatives, overflow, and out-of-bounds frames.
- Bound decoded `String`/JSON/DTO sizes; decompressed output can vastly exceed compressed input.
- Reject abnormal payloads **before** creating extra copies or object graphs.

Example with a 4-byte length field per application unsigned convention:

~~~java
// Frame consists of [4-byte length][N-byte payload].
// Netty LengthFieldBasedFrameDecoder, Netty 4.1.x.
int maxBodyBytes = 64 * 1024;
pipeline.addLast("frame", new LengthFieldBasedFrameDecoder(
    maxBodyBytes + 4, 0, 4, 0, 4));
~~~

This bounds a single complete frame, **not** the number of Channels accumulating incomplete frames.

### Layer B — Per-Channel Limit

- At most `N` in-flight requests per Channel.
- At most `X` pending bytes per Channel.
- Close or pause reads for clients sending too slowly.
- Cap new connections and active Channels; TLS Channels carry different baseline costs than plain TCP.

Per-Channel limits keep one client from monopolizing application memory, yet with per-Channel limits alone, many Channels still aggregate into overload.

### Layer C — Process-Wide / Service-Wide Budget

- A shared meter (global byte counter/semaphore) across all Channels.
- Every accepted unit of work must **reserve before copying, retaining, or enqueueing**.
- When quota runs out, do not spawn unchecked work: reject/close the Channel or throttle inbound.
- Return the reservation **exactly once**, after data is no longer held by that processing path.

~~~mermaid
flowchart TD
    A["Multiple Channels send requests"] --> B{"Complete & valid frame?"}
    B -- "No" --> X["Reject / close per protocol"]
    B -- "Yes" --> C{"Per-Channel budget left?"}
    C -- "No" --> P["Backpressure / reject"]
    C -- "Yes" --> D{"Global byte budget left?"}
    D -- "No" --> P
    D -- "Yes" --> E["Acquire lease"]
    E --> F["Copy/retain + enqueue work"]
    F --> G["Process and send response"]
    G --> H["Write Future completes / Channel closes"]
    H --> I["Release lease once"]
~~~

**Why are both per-Channel and global needed?** A global limit alone lets one client hog almost the whole quota. Per-Channel limits alone can exceed total capacity as client count grows. Combining both yields relative fairness and bounds total managed data.

## 4. Byte Budgets Differ from Task Count Limits

**A queue of 100 `Runnable`s** does not equal 100 units of memory. One task may hold 1 KiB, another 1 MiB, or a single `Runnable` may retain multiple `ByteBuf`s/DTOs/copies. Counting tasks alone can hide actual memory consumption.

| Limit Type | Unit | What It Protects |
| --- | --- | --- |
| **`maxFrameLength`** | Bytes in one frame | Prevents accepting an oversized single message |
| **`maxConnections`** | Channels/sockets | Bounds baseline per-connection overhead |
| **`maxInflightRequests/channel`** | Requests | Bounds concurrent work per client |
| **`maxPendingTasks`** | `Runnable`s | Prevents unbounded task buildup in executor |
| **`globalInflightBytes`** | Estimated bytes | Bounds total live application-controlled data |
| **Write buffer watermarks** | Pending outbound bytes per Channel | Signals Netty `Channel.isWritable` |
| **Timeouts / deadlines** | Time | Forces stalled work to terminate and return quota |

**A stable system usually needs several limits simultaneously.** Bounded queue lengths cap per-task overhead; byte budgets cap payloads; deadlines keep tasks from holding reservations forever. Connection/TLS/decoder limits protect regions outside admitted tasks.

### Reserve Headroom Before Admitting Load

If a container has a **1 GiB** RAM limit, do not allocate the entire 1 GiB to Netty payloads. Subtract JVM heap, metaspace, stacks, direct allocator pools, TLS, native/kernel, monitoring, and a safety margin before choosing application quotas.

An illustrative budget breakdown (numbers are hypothetical, **not** default configuration):

~~~text
Workload memory limit:                    1024 MiB
- Heap + metadata/runtime + thread stack:  400 MiB
- Native/direct pooled/TLS/other buffers:  320 MiB
- Burst/GC/fragmentation headroom:         144 MiB
----------------------------------------------------
App in-flight data budget:                 160 MiB
~~~

This is a **design allocation**. In reality, items can overlap in metrics (e.g., heap holds in-flight `byte[]`), so **never double-count the same bytes** when building RSS dashboards. Define the app's budget clearly and monitor remaining components separately; do not claim this as an exact RSS formula.

## 5. Defining "Bytes to Retain" Across the Full Request Lifecycle

A request does not occupy memory only when emitted by the decoder. It can sequentially or concurrently pass through:

~~~text
Socket/decoder ByteBuf
         |
         +--> byte[] copy to submit to worker queue
                    |
                    +--> running task/DTO/temp allocations
                              |
                              +--> outbound response
                                         |
                                         +--> ByteBuf until write completes
~~~

For memory-based admission, estimate **peak occupancy** per request instead of counting only **`readableBytes()`** at one instant.

Example with a 64 KiB payload:
- **64 KiB** live inbound frame in the callback.
- **64 KiB** heap copy alive inside the task.
- **64 KiB** outbound data potentially allocated temporarily.
- **Auxiliary objects** such as `Runnable`, promises, map entries, metadata, and allocator overhead.

A conservative design choice for our learning example is **reserving `3 × payloadBytes + 1 KiB`** per request, holding the lease from admission until the write Future finishes or error paths clean up. This is a **conservative estimate for the described scope**, not exact physical RAM across every Netty/TLS/allocator setup. If compression/decompression codecs, TLS, object graphs, or batching raise peak usage higher, increase the multiplier, measure separately, or add extra limits.

Do not release the lease merely when **a worker dequeues the task** if task data remains held in outbound buffers. Conversely, do not pin quota forever just because a `ChannelFuture` lacks timeout/cleanup on Channel close.

### Ownership Transfer and Returning Quota Are Related Yet Distinct

- **Reference counting** returns `ByteBuf` usage rights and frees backing memory when the final reference drops.
- **Byte budget** returns **the right to occupy part of the application quota** once that work item no longer retains the accounted data.
- A **`byte[]`** has no `refCnt`, yet still occupies heap; therefore it still requires quota despite having no `release()` call.
- A 1 KiB **`retainedSlice`** can still pin a large backing chunk/buffer; when needing a long-lived small snapshot, **`copy()`** can cut actual retention.

Treat reservations as a **lease that must close** across every success, failure, timeout, shutdown, and load-shedding path.

## 6. A Global ByteBudget and Single-Release Lease

**Admission control pattern:** each valid request bound for workers must acquire a **Lease**. The lease represents estimated bytes the request may hold until completion. If a lease cannot be acquired, **do not copy the payload**, retain extra `ByteBuf`s, or enqueue. Upon completion or failure, the owner closes the lease exactly once.

To work across multiple EventLoops, global counters must be thread-safe. **`AtomicLong + compareAndSet`** lets multiple threads reserve without breaching the ceiling; checking **`globalUsed.get() + charge <= limit`** separately before **`addAndGet`** is wrong due to races.

~~~text
GlobalBudget = 32 MiB
  |
  +-- Channel A: in-flight leases
  +-- Channel B: in-flight leases
  +-- Channel C: in-flight leases
  +-- ...
  |
  +-- totalReserved <= 32 MiB

Each Channel also enforces channelReserved <= 512 KiB
~~~

### Why Not Use Ordinary Check-Then-Increment?

Suppose 1 MiB quota remains and two EventLoops concurrently receive requests needing 768 KiB:

~~~text
Thread A reads 1 MiB left -> "enough"
Thread B reads 1 MiB left -> "enough"
Thread A +768 KiB
Thread B +768 KiB
Total rises 1.5 MiB > 1 MiB remaining quota
~~~

**Compare-and-set** places check and update inside a contention loop, so only one request claims the quota when the second would breach the ceiling.

### ByteBudget Algorithm

The snippet below leads into the full Java class in Section 7. Key principles:

~~~java
static boolean tryCharge(AtomicLong used, long limit, long charge) {
    if (charge < 0 || charge > limit) return false;

    while (true) {
        long current = used.get();
        // Also avoid overflow when computing current + charge.
        if (current > limit - charge) return false;
        if (used.compareAndSet(current, current + charge)) {
            return true;
        }
    }
}
~~~

Each request reserves **perChannel** first, then **global**:

- If perChannel fails: reject without incrementing either counter.
- If perChannel succeeds yet global fails: **roll back perChannel** immediately without creating a lease.
- If both succeed: create a lease holding **`charge`** and both counters.
- **`Lease.close()`** uses **`AtomicBoolean.compareAndSet(false, true)`** so any competing cleanup branch may attempt cleanup while only one actually decrements the counters.

**Do not blindly zero counters in `channelInactive`.** When a Channel closes, worker-accepted tasks may still hold **`byte[]`** or retained `ByteBuf`s. Resetting local/global counts to 0 on socket close allows new requests in before old request memory is freed. **Leases belong to requests**, released when request processing ends; Channel close only triggers cancellation/cleanup of associated requests.

## 7. Netty TCP Java Example: Service-Wide Byte Budget + Bounded Worker Queue

The server below uses Netty **4.1.x**, a **4-byte length-prefixed TCP framing** protocol, and echo responses. It enforces simultaneously:

- **`MAX_BODY = 64 KiB`** per frame.
- **`PER_CHANNEL_BUDGET = 512 KiB`** estimated in-flight per Channel.
- **`GLOBAL_BUDGET = 32 MiB`** estimated in-flight across all Channels.
- **`ThreadPoolExecutor`: 4 workers + max queue of 128 tasks**, rejecting when full.
- **Lease spanning from input copy until write Future completion**.
- **`SimpleChannelInboundHandler<ByteBuf>` auto-releases inbound frames**, while `byte[]` copies live through tasks and outbound.

This example illustrates **limiting payloads/tasks admitted by the application**, **not** a guarantee that total RSS or direct memory cannot exceed 32 MiB. Decoder cumulation, sockets/TLS, pools, and other resources must be protected separately, analyzed in Sections 8–11.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.bytes.ByteArrayEncoder;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

public final class GlobalByteBudgetEchoServer {
    static final int MAX_BODY = 64 * 1024;
    static final long GLOBAL_MAX = 32L * 1024 * 1024;
    static final long CHANNEL_MAX = 512L * 1024;

    // Only bounds app-layer data per this example's model.
    static final class ByteBudget {
        private final long globalLimit;
        private final long channelLimit;
        private final AtomicLong globalUsed = new AtomicLong();

        ByteBudget(long globalLimit, long channelLimit) {
            if (globalLimit <= 0 || channelLimit <= 0) {
                throw new IllegalArgumentException("Budget must be positive");
            }
            this.globalLimit = globalLimit;
            this.channelLimit = channelLimit;
        }

        static boolean tryCharge(
                AtomicLong used, long limit, long charge) {
            if (charge < 0 || charge > limit) return false;

            for (;;) {
                long current = used.get();
                if (current > limit - charge) return false;
                if (used.compareAndSet(current, current + charge)) {
                    return true;
                }
            }
        }

        Lease reserve(AtomicLong channelUsed, int payloadSize) {
            if (payloadSize < 0 || payloadSize > MAX_BODY) {
                return null;
            }

            // Inbound + heap copy + outbound peak + small overhead.
            // ONLY an estimate for this data model.
            long charge = 3L * payloadSize + 1024L;

            if (!tryCharge(channelUsed, channelLimit, charge)) {
                return null;
            }
            if (!tryCharge(globalUsed, globalLimit, charge)) {
                channelUsed.addAndGet(-charge);
                return null;
            }
            return new Lease(globalUsed, channelUsed, charge);
        }

        long usedBytes() {
            return globalUsed.get();
        }
    }

    static final class Lease implements AutoCloseable {
        private final AtomicLong globalUsed;
        private final AtomicLong channelUsed;
        private final long bytes;
        private final AtomicBoolean closed = new AtomicBoolean();

        Lease(AtomicLong globalUsed,
              AtomicLong channelUsed, long bytes) {
            this.globalUsed = globalUsed;
            this.channelUsed = channelUsed;
            this.bytes = bytes;
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                channelUsed.addAndGet(-bytes);
                globalUsed.addAndGet(-bytes);
            }
        }
    }

    static final class EchoTask implements Runnable {
        private final Channel channel;
        private final byte[] payload;
        private final Lease lease;
        private final AtomicLong checksumMetric;

        EchoTask(Channel channel, byte[] payload, Lease lease,
                 AtomicLong checksumMetric) {
            this.channel = channel;
            this.payload = payload;
            this.lease = lease;
            this.checksumMetric = checksumMetric;
        }

        // Used when executor shutdownNow returns UNSTARTED tasks.
        void cancelBeforeRun() {
            lease.close();
        }

        @Override
        public void run() {
            try {
                // Example CPU work; worker never touches ByteBuf
                // managed by the Netty EventLoop.
                long checksum = 0;
                for (byte value : payload) {
                    checksum += value & 0xff;
                }
                checksumMetric.addAndGet(checksum);

                // Route write back to the EventLoop bound to the Channel.
                channel.eventLoop().execute(() -> {
                    if (!channel.isActive()) {
                        lease.close();
                        return;
                    }
                    try {
                        // ByteArrayEncoder upstream turns byte[] into
                        // ByteBuf, then prepender adds length prefix.
                        channel.writeAndFlush(payload)
                               .addListener((ChannelFutureListener) future -> {
                                   lease.close();
                                   if (!future.isSuccess()) {
                                       future.channel().close();
                                   }
                               });
                    } catch (RuntimeException | Error failure) {
                        lease.close();
                        channel.close();
                        throw failure;
                    }
                });
            } catch (RuntimeException | Error failure) {
                // Covers cases where EventLoop rejects task
                // while process is shutting down.
                lease.close();
                channel.close();
                throw failure;
            }
        }
    }

    static final class AdmissionHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        private final ByteBudget budget;
        private final ThreadPoolExecutor workers;
        private final AtomicLong checksumMetric;
        private final AtomicLong channelUsed = new AtomicLong();

        AdmissionHandler(ByteBudget budget, ThreadPoolExecutor workers,
                         AtomicLong checksumMetric) {
            this.budget = budget;
            this.workers = workers;
            this.checksumMetric = checksumMetric;
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf frame) {
            int length = frame.readableBytes();
            Lease lease = budget.reserve(channelUsed, length);

            if (lease == null) {
                // Illustrative policy: reject by closing Channel.
                // Inbound frame is still auto-released.
                ctx.close();
                return;
            }

            final byte[] copy;
            try {
                copy = new byte[length];
                frame.getBytes(frame.readerIndex(), copy);
            } catch (RuntimeException | Error failure) {
                lease.close();
                throw failure;
            }

            EchoTask task = new EchoTask(
                ctx.channel(), copy, lease, checksumMetric);
            try {
                workers.execute(task);
                // Task now owns the lease.
            } catch (RejectedExecutionException rejected) {
                // Queue full or executor shutting down.
                // Task never ran so caller must still return quota.
                task.cancelBeforeRun();
                ctx.close();
            }

            // SimpleChannelInboundHandler auto-releases inbound frame.
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Inbound error: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ByteBudget budget = new ByteBudget(GLOBAL_MAX, CHANNEL_MAX);
        AtomicLong checksumMetric = new AtomicLong();

        ThreadPoolExecutor workers = new ThreadPoolExecutor(
            4, 4, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<Runnable>(128),
            new ThreadPoolExecutor.AbortPolicy());

        EventLoopGroup boss = null;
        EventLoopGroup io = null;
        Channel listening = null;
        ChannelGroup children =
            new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

        try {
            boss = new NioEventLoopGroup(1);
            io = new NioEventLoopGroup();

            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, io)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        children.add(child);
                        child.pipeline()
                            .addLast("frame", new LengthFieldBasedFrameDecoder(
                                MAX_BODY + 4, 0, 4, 0, 4))
                            .addLast("prefix", new LengthFieldPrepender(4))
                            .addLast("encode", new ByteArrayEncoder())
                            .addLast("admission", new AdmissionHandler(
                                budget, workers, checksumMetric));
                    }
                });

            ChannelFuture bind =
                bootstrap.bind("127.0.0.1", 9000);
            listening = bind.channel();
            bind.sync(); // Wait only on main, never on EventLoop.

            System.out.println("Listening on 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            // Stop accepting connections and close child Channels.
            if (listening != null) {
                listening.close().syncUninterruptibly();
            }
            children.close().awaitUninterruptibly(5, TimeUnit.SECONDS);

            // Stop admitting new tasks; running tasks must still
            // return leases upon completion or Channel close.
            workers.shutdown();
            try {
                if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
                    cancelQueued(workers.shutdownNow());
                    workers.awaitTermination(5, TimeUnit.SECONDS);
                }
            } catch (InterruptedException interrupted) {
                cancelQueued(workers.shutdownNow());
                Thread.currentThread().interrupt();
            }

            if (io != null) {
                io.shutdownGracefully().syncUninterruptibly();
            }
            if (boss != null) {
                boss.shutdownGracefully().syncUninterruptibly();
            }

            System.out.println(
                "Estimated in-flight bytes remaining="
                    + budget.usedBytes());
        }
    }

    private static void cancelQueued(List<Runnable> abandoned) {
        for (Runnable runnable : abandoned) {
            if (runnable instanceof EchoTask) {
                ((EchoTask) runnable).cancelBeforeRun();
            }
        }
    }
}
~~~

### Primary Data Path of the Example

~~~mermaid
sequenceDiagram
    participant C as TCP Client
    participant IO as Netty EventLoop
    participant B as Global ByteBudget
    participant W as Bounded Worker Pool
    C->>IO: [length][payload]
    IO->>IO: FrameDecoder has full frame?
    IO->>B: reserve(3 × size + overhead)
    alt No quota left
        B-->>IO: reject
        IO-->>C: close Channel
    else Quota available
        B-->>IO: Lease
        IO->>W: byte[] copy + EchoTask(Lease)
        Note over IO: ByteBuf frame auto-released
        W->>W: process/compute checksum
        W->>IO: schedule response
        IO-->>C: LengthFieldPrepender + ByteArrayEncoder
        IO->>B: release Lease when Future completes
    end
~~~

### Why Does This Example Bound Total Admitted Requests?

- **Cannot enter workers without both a global lease and a local lease.**
- **`ByteBudget.tryCharge`** uses CAS, preventing multiple EventLoops from breaching limits via races.
- Worker queue is capped at **128 tasks**, never silently piling up unbounded `Runnable`s.
- **Inbound `ByteBuf`** is auto-released by `SimpleChannelInboundHandler`, while the **`byte[]`** payload lives inside `Runnable` and then the outbound operation.
- **`Lease.close`** has an idempotent guard, preventing double-subtraction on failure/race paths.
- Tasks rejected by the executor return their leases immediately. Unstarted tasks evicted from the queue by `shutdownNow` also have a lease-return path.
- For running tasks, the lease remains held until the write finishes or close/rejection paths are handled.

**Important limitations of the demo:** The byte budget is an **estimate of data for admitted frames**. It does not separately track or cap `ByteBuf`s accumulating in the decoder **before** frame emission; it does not guarantee every outbound `ByteBuf`/pool region frees at the exact instant the counter decrements; and it does not budget per-socket overhead, TLS, socket buffers, or thread stacks. Copying to **`byte[]`** carries its own real Java heap cost; the 3× multiplier is illustrative and needs tuning via profiling. This is one defensive layer in an overall architecture, **not a hard RSS cap**.

### Do Not Adopt Sample Shutdown Without Tracking Pending Leases

In real operations, observe live lease counts after closing connections. If tasks fail to finish (e.g., hung workers or premature executor shutdown), remaining leases must surface in metrics/logs. For deadline-bounded shutdowns, a lifecycle manager may need to track/cancel all accepted tasks, not only queued ones. Using **`AtomicBoolean`** ensures racing completion/cancellation paths do not double-return a lease, yet **does not** stop a running task or drop `byte[]` references on its own.

Creating **a small queue** alone cannot block CPU overload or connection floods: combine it with request rate limits, connection caps, and reject/recovery policies when budgets run out.

## 8. Danger Zone: Incomplete Frames Bypass AdmissionHandler

In the example, **`ByteBudget.reserve(...)`** is called **after `LengthFieldBasedFrameDecoder`**, meaning once the decoder has enough bytes to emit a frame. Prior to that, **`ByteToMessageDecoder`** may hold a **cumulation `ByteBuf`** for that connection.

Suppose an attacker opens **10,000 connections** and sends 60 KiB of a 64 KiB frame on each without sending the final bytes:

~~~text
Connection #1      [length 65536][60 KiB sent][waiting for remainder]
Connection #2      [length 65536][60 KiB sent][waiting for remainder]
...
Connection #10000  [length 65536][60 KiB sent][waiting for remainder]

AdmissionHandler: has not seen a single complete frame yet
GlobalByteBudget: may still report used = 0
Decoder cumulation: ~600,000 KiB ~= 586 MiB payload
Excluding rounded capacities, pooled allocator, and other memory.
~~~

A proper **`maxFrameLength`** blocks **one huge frame**, yet fails to stop **many incomplete near-limit frames**. That is why global admission placed behind the decoder only protects **requests that exit the decoder**, not all inbound memory.

### Additional Defenses

1. **Limit concurrent connections/handshakes** both server-wide and per IP/source if the threat model requires it.
2. **Set the smallest `maxFrameLength` that serves the use case**; never pick 16 MiB for a few rare large requests when they can be streamed/chunked.
3. **Deadlines for incomplete frames:** from the first header/byte received, enforce frame completion within a deadline. This is an *absolute frame deadline*, distinct from idle timeouts.
4. **Minimum read-rate thresholds** for connections mid-frame, stopping trickle attacks that send one byte every few seconds to keep buffers alive.
5. **Pre-decoder byte quotas:** use an ingress accounting layer where bytes/chunks arrive, or choose a streaming parser with explicit backpressure and quotas.
6. **Close offending connections and release cumulation** via Channel lifecycle; never leave `ByteBuf`s in pending maps after socket close.

**`ReadTimeoutHandler`** can close a Channel if **no read activity occurs** for a set duration. However, it **is not** a complete defense against clients trickling one byte before each timeout: those connections still register read activity. For a policy like "a frame must finish within 5 seconds of its first byte," use a dedicated timer/deadline or a decoder managing progress across its lifecycle.

### Decisions for Very Large Payloads

When a protocol allows multi-hundred-MiB uploads, never buffer the whole payload into one `ByteBuf` waiting for a "complete frame" before reserving. Consider **chunked streaming**, validating size/rate/identity early and writing or processing incrementally with per-chunk and in-flight chunk byte budgets.

## 9. Backpressure: Slow Down Before Running Out of RAM

If arrival rate exceeds processing rate or network send rate, queues grow. **Memory limits** must pair with a **backpressure** policy rather than waiting until the JVM throws `OutOfMemoryError`.

A causal chain:

~~~mermaid
flowchart LR
    A["Fast-sending client"] --> B["Decoder emits frames"]
    B --> C["Slow worker processing"]
    C --> D["Pending tasks rise"]
    D --> E["In-flight bytes rise"]
    E --> F{"Hit budget?"}
    F -- "Yes" --> G["Pause read / reject / close"]
    F -- "No" --> H["Wait and release upon finish"]
    H --> B
~~~

### Inbound: AUTO_READ and Ingress Acceptance Policies

Netty can call **`channel.config().setAutoRead(false)`** to pause automatically requesting new reads from a Channel. This is a tool for inbound backpressure, yet must be **coordinated**:

- Pausing reads on a Channel does not erase requests **already accepted by decoders/handlers**; they still consume budget.
- When setting **`AUTO_READ=false`**, the application must have a **reliable signal and path to re-enable it** once quota/workers free up. Turning it off without turning it back on stalls the Channel forever.
- Pausing reads **does not clear bytes waiting in the kernel TCP receive buffer**, and allows TCP flow control to throttle the sender over time.
- When the whole server runs out of global quota, "waiting for global budget to drop and resuming every Channel" requires careful notifier/fairness design; **a single boolean toggle based on a global variable is insufficient** across multiple EventLoops.
- Add timeouts so connections do not remain paused indefinitely; exact rules depend on application semantics.

Sketch managing a Channel with resume signals from a quota manager:

~~~java
// Assumes execution on ctx.executor() of the handler owning read state.
void pauseIngress(ChannelHandlerContext ctx) {
    ctx.channel().config().setAutoRead(false);
}

void resumeIngress(ChannelHandlerContext ctx) {
    if (ctx.channel().isActive() && mayAcceptMore()) {
        ctx.channel().config().setAutoRead(true);
    }
}
~~~

**`mayAcceptMore()`** is a policy combining per-channel/global budgets, task counts, and shutdown state; these are two illustrative methods only. In a complete design, serialize read-state updates on the proper executor and avoid races among **Channel close, resume signals, and config updates**.

### Outbound: isWritable Does Not Measure Your Queues

**`Channel.isWritable()`** reflects write readiness based on Channel configuration and indicators, typically tied to **`ChannelOutboundBuffer`** and **`WriteBufferWaterMark`** thresholds. It does **not** fully reflect `byte[]` sitting in worker queues, application caches, or TLS memory outside accounted regions.

~~~java
// Inside ChannelInitializer or bootstrap child option:
child.config().setWriteBufferWaterMark(
    new WriteBufferWaterMark(64 * 1024, 128 * 1024));
~~~

This snippet requires importing **`io.netty.channel.WriteBufferWaterMark`**; it uses illustrative values **low=64 KiB, high=128 KiB**, not mandatory defaults.

You can observe transitions:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (!ctx.channel().isWritable()) {
        // Pause/throttle outbound response generation.
    } else {
        // Consider resuming per policy if other quotas allow.
    }
    ctx.fireChannelWritabilityChanged();
}
~~~

Never call **`writeAndFlush`** unboundedly simply because the call returns immediately. If the peer stops reading, Netty can queue outbound messages and hold many `ByteBuf`s. **Write Futures** and **user-defined byte budgets** must be tracked together; release leases right when data is no longer held by app or outbound.

### Choosing How to Handle a Full Quota

| Strategy | When Appropriate | What to Watch Out For |
| --- | --- | --- |
| **Reject with response** | Protocol defines clear overload/status codes and room remains to send error | Error responses themselves consume bytes and write buffers |
| **Close Channel** | Client breaches limits, simple protocol, suspected abuse | Can drop valid requests; needs metrics and retry policies |
| **Pause `AUTO_READ`** | Long-lived TCP streams with reliable resume mechanics | Never pause permanently; ensure fairness across Channels |
| **Cap in-flight per Channel** | Prevents one client dominating quota | Many clients still require a global quota |
| **Throttle accepts/connections** | Baseline Channel count is excessive | Monitor open connections and accept backlogs |
| **429/503 or equivalent** | App-layer protocol supports overload codes | Clear signaling, idempotency/retry/backoff |
| **Intentional drop** | Telemetry/UDP workloads permitting packet loss | Never report false success where delivery is mandatory |

A sound policy explicitly defines **retries**, **idempotency**, **fairness**, and **maximum wait times**, rather than routing rejected requests into another unbounded fallback queue.

## 10. Pooled Allocator and Direct Memory: Allocated Differs from Live Payload

Netty commonly uses **`PooledByteBufAllocator`** to reduce allocations and deallocations of native/heap buffers. Pools can retain **arenas/chunks/caches** for reuse even after application `ByteBuf`s release.

This produces three distinct numbers:

1. **Live request bytes** under application leases: data actively retained by application decisions.
2. **Allocator memory**: memory allocated/managed by the allocator and possibly kept for reuse, not necessarily equal to live request bytes.
3. **RSS/container memory**: physical memory used by the process/workload per OS and container accounting; includes JVM/runtime, direct, native, and many other items.

~~~text
Application leases -----+
                        | Workload causes
                        v
                Pooled ByteBuf allocation
                        |
                +-------+-------+
                |       |       |
              Live    Pool     Thread caches
             buffers retained  /arenas/chunks
                        |
                        v
                 Process/container memory
~~~

**Releasing `ByteBuf`** decrements reference counts and lets memory return to the pool, yet **does not guarantee RSS drops immediately**. Conversely, rising allocator metrics do not prove bytes are "leaking": the pool may retain reusable regions after high load.

### Metrics to Observe Together

| Metric | What Can It Tell You? | What Can It NOT Tell You? |
| --- | --- | --- |
| Application **`globalReservedBytes`** | Quota held by admitted requests | Bytes in decoders pre-framing, TLS, kernel |
| **`perChannelReservedBytes`** | Admitted data held for one Channel | Actual total per-Channel memory |
| **`workers.getQueue().size()`** | Tasks waiting for workers | Total byte size of queued tasks |
| **`workers.getActiveCount()`** | Running worker count | Memory held by queued tasks |
| **`PooledByteBufAllocatorMetric.usedDirectMemory()`** | Estimated direct memory tracked by pooled allocator | Whole-process RSS or live request data |
| **`PooledByteBufAllocatorMetric.usedHeapMemory()`** | Estimated heap memory tracked by pooled allocator | Total heap used or all app `byte[]` |
| **JVM heap usage** | JVM heap currently used | Native/direct and kernel sockets |
| **Process RSS / container working set** | Actual process/workload memory footprint | Specific owners of individual buffers |

Example reading metrics on a specific allocator in Netty 4.1.x:

~~~java
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

PooledByteBufAllocatorMetric metric =
    PooledByteBufAllocator.DEFAULT.metric();

long estimatedDirect = metric.usedDirectMemory();
long estimatedHeap = metric.usedHeapMemory();

System.out.println("allocator usedDirectMemory=" + estimatedDirect);
System.out.println("allocator usedHeapMemory=" + estimatedHeap);
~~~

If your application configures a custom allocator on `Bootstrap`/Channels or uses another allocator, observe **the exact allocator instance serving the workload**. This metric is an **allocator estimate**, not guaranteed to count every native byte or request; avoid comparing it directly with RSS to claim a leak from one snapshot.

### Memory Holders Easy to Overlook

- **Pooled direct buffers** never returned to the pool due to missing **`ByteBuf.release()`**.
- Small **`retainedSlice`** pinning large cumulation backing storage.
- **`String`/`byte[]`** copied to heap sitting in worker queues.
- **`ByteBufHolder`/`DatagramPacket`** kept after handler return without proper retain/release.
- **Channel attributes** holding large payloads without cleanup on Channel close.
- **TLS/application compression** keeping multiple buffers alive on both sides of transformation.
- **Direct buffer thread-local caches** across many EventLoops/workers per allocator config.

Active connections can drop while RSS stays high due to pool caching, old pending tasks, delayed GC, or leaks. Only **time-series charts and ownership audits** distinguish these causes.

## 11. TLS, Decompression, and Codecs Can Raise Peak Footprint

With TLS, the data path can keep alive simultaneously:

~~~text
TCP socket encrypted bytes
    -> SslHandler / TLS decode buffers
    -> plaintext ByteBuf
    -> frame decoder cumulation
    -> application DTO / byte[] copy
    -> outbound app message
    -> TLS encrypt buffers
    -> TCP send buffers
~~~

If your lease only charges **plaintext payload**, that budget **does not represent** all encrypted/handshake/native and outbound buffers. Across thousands of TLS connections, increasing concurrent sessions can raise baseline memory noticeably even for tiny payloads.

**Compressed protocols** are a special hazard: 1 KiB of compressed input can expand to many MiB upon decompression. Bounding frame size **before** decompression does not protect downstream stages. Enforce **maximum decompressed bytes**, sensible expansion ratios for the use case, aggregate quotas, and CPU/time limits on codec paths.

**Protocol headers** also need separate limits (header count, total header bytes, JSON nesting depth...). For HTTP or RPC, account for **decoded object graphs** rather than wire byte counts alone. A 10 KiB UTF-8 string can create numerous objects or `String`/`char` buffers on the heap during parsing.

### Should You Pick Heap Over Direct to Avoid OOM?

There is no single answer. **Direct `ByteBuf`** often suits I/O/native paths and cuts some copies in specific cases, yet faces direct/native memory bounds. **Heap `ByteBuf`/`byte[]`** uses JVM heap and faces GC pressure when queues grow. Moving everything onto the heap **does not solve unbounded concurrency**; it merely shifts pressure to another memory region.

Pick allocators via benchmarks, workloads, and containers; set dedicated limits and metrics per region. Whether heap or direct, you still need **admission control, framing, timeouts, backpressure, and owner-accurate releases**.

## 12. Balancing Throughput, Latency, and Memory in Capacity Planning

Lower budgets tend to raise paused/rejected request counts; higher budgets absorb bursts yet inflate memory footprint when downstream stalls. Designs must meet application goals rather than naively "making quotas as huge as possible."

Suppose a workload has:
- Typical request size 16 KiB, p99 64 KiB.
- Service handling 3,000 requests/s at target load.
- Time from admission to write completion averaging 100 ms, though growing when peers read slowly.
- App in-flight nominal budget 96 MiB, estimated at `3 × payload + 1 KiB`.

At average conditions, live requests via Little's Law are roughly **300**, estimated at **300 × (3 × 16 KiB + 1 KiB) = 14,700 KiB ≈ 14.36 MiB**. However, if tail latency spikes, 64 KiB requests arrive together, or traffic bursts, actual bytes can surge far higher. Hence designs must plan around **percentile distributions, burst factors, and peak measurements**, not merely multiplying averages.

### Three Problems to Solve Together

**Resource problem:** Payload quotas must leave headroom for Channels/TLS/allocators/runtime; concurrency and frame limits must align consistently.

**Latency problem:** Moving requests into yet another queue as soon as global budget fills swells wait queues and causes cascading deadline expirations. Controlled early rejection is usually healthier for an exhausted system.

**Fairness problem:** One client holding many connections should not exhaust the entire quota. Add per-Channel and authenticated per-client/per-tenant limits when multi-tenancy applies.

No single 3× multiplier or 32 MiB ceiling fits every application. Use **realistic profiling**—especially with TLS, JSON/HTTP, compression, large responses, or response streaming—to calibrate charges and global budgets.

## 13. Testing Counters and Admission with JUnit 5 / EmbeddedChannel

Concurrent byte budgets must be tested **at the logic layer** before load testing. Critical tests include:

- Reservations succeeding and rejecting accurately when quota is available vs. exhausted.
- Local and global layers never drifting out of sync if global rejects.
- Calling **`Lease.close()`** twice never making counters negative.
- A rejected inbound frame retaining zero `ByteBuf` references after callback.
- Incomplete frames may bypass budgets behind decoders: separate protections are required.

The tests below use **JUnit Jupiter 5** alongside **`GlobalByteBudgetEchoServer`** from Section 7. Place them in the same package to access package-private nested classes.

### Test 1 — Global Quota, Rollback, and Idempotent Cleanup

~~~java
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicLong;

import static org.junit.jupiter.api.Assertions.*;

class ByteBudgetTest {

    @Test
    void globalQuotaRejectsSecondLeaseAndRollsBackLocalCounter() {
        GlobalByteBudgetEchoServer.ByteBudget budget =
            new GlobalByteBudgetEchoServer.ByteBudget(3000, 2500);

        AtomicLong channelA = new AtomicLong();
        AtomicLong channelB = new AtomicLong();

        // Charge for 200 bytes = 3 * 200 + 1024 = 1624.
        GlobalByteBudgetEchoServer.Lease first =
            budget.reserve(channelA, 200);
        assertNotNull(first);
        assertEquals(1624L, budget.usedBytes());
        assertEquals(1624L, channelA.get());

        // Global only has 1376 left, so second request is rejected,
        // even though B's local budget allows 2500 bytes.
        GlobalByteBudgetEchoServer.Lease rejected =
            budget.reserve(channelB, 200);
        assertNull(rejected);
        assertEquals(0L, channelB.get()); // Local rolled back.
        assertEquals(1624L, budget.usedBytes());

        first.close();
        first.close(); // Does not subtract a second time.
        assertEquals(0L, channelA.get());
        assertEquals(0L, budget.usedBytes());

        // After quota is returned, a new request can be admitted.
        GlobalByteBudgetEchoServer.Lease next =
            budget.reserve(channelB, 200);
        assertNotNull(next);
        next.close();
        assertEquals(0L, budget.usedBytes());
    }

    @Test
    void perChannelQuotaPreventsOneClientFromMonopolizingBudget() {
        GlobalByteBudgetEchoServer.ByteBudget budget =
            new GlobalByteBudgetEchoServer.ByteBudget(10_000, 2000);

        AtomicLong busyChannel = new AtomicLong();
        AtomicLong otherChannel = new AtomicLong();

        GlobalByteBudgetEchoServer.Lease busy =
            budget.reserve(busyChannel, 200);
        assertNotNull(busy);
        assertNull(budget.reserve(busyChannel, 200));

        // Another Channel is still admitted because global quota remains.
        GlobalByteBudgetEchoServer.Lease other =
            budget.reserve(otherChannel, 200);
        assertNotNull(other);

        busy.close();
        other.close();
        assertEquals(0L, budget.usedBytes());
        assertEquals(0L, busyChannel.get());
        assertEquals(0L, otherChannel.get());
    }
}
~~~

**Why is this test useful?** If code checks the global limit and then increments unsynchronized, racing threads can breach the budget. If code increments local, fails on global, and forgets to roll back, a Channel silently "leaks quota" despite admitting zero requests. Repeated `close()` tests catch double-release bugs in the reservation layer.

### Test 2 — EmbeddedChannel Rejects Frames Without Retaining Leases

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import static org.junit.jupiter.api.Assertions.*;

class AdmissionHandlerTest {

    @Test
    void rejectedFrameIsAutoReleasedWithoutRetainingLease() {
        // Example formula: 3*4+1024 = 1036 > budget 1024.
        GlobalByteBudgetEchoServer.ByteBudget budget =
            new GlobalByteBudgetEchoServer.ByteBudget(1024, 1024);

        ThreadPoolExecutor workers = new ThreadPoolExecutor(
            1, 1, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<Runnable>(1),
            new ThreadPoolExecutor.AbortPolicy());

        EmbeddedChannel channel = new EmbeddedChannel(
            new GlobalByteBudgetEchoServer.AdmissionHandler(
                budget, workers, new AtomicLong()));

        ByteBuf frame = Unpooled.wrappedBuffer(
            new byte[] {1, 2, 3, 4});

        try {
            assertFalse(channel.writeInbound(frame));
            channel.runPendingTasks();

            assertEquals(0L, budget.usedBytes());
            assertEquals(0, frame.refCnt());
            assertFalse(channel.isActive());
        } finally {
            channel.finishAndReleaseAll();
            workers.shutdownNow();
        }
    }
}
~~~

**Meaning:** Inbound `ByteBuf`s processed by `SimpleChannelInboundHandler` are auto-released even when the handler closes the Channel upon quota failure. No worker task is accepted, so the global counter stays at 0.

### Test 3 — Exposing the Gap Ahead of the Frame Decoder

~~~java
// Additional test snippet, with corresponding Netty/JUnit imports.
GlobalByteBudgetEchoServer.ByteBudget budget =
    new GlobalByteBudgetEchoServer.ByteBudget(1024, 1024);

EmbeddedChannel channel = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(
        GlobalByteBudgetEchoServer.MAX_BODY + 4, 0, 4, 0, 4),
    new GlobalByteBudgetEchoServer.AdmissionHandler(
        budget, workers, new AtomicLong())
);

try {
    ByteBuf partial = Unpooled.buffer(8);
    partial.writeInt(8); // Header declares 8-byte payload.
    partial.writeBytes(new byte[] {1, 2, 3, 4}); // Only 4 arrived.
    assertFalse(channel.writeInbound(partial));
    assertEquals(0L, budget.usedBytes());
    // No complete frame -> AdmissionHandler has not run yet.
    // Yet ByteToMessageDecoder may still retain cumulation.
} finally {
    channel.finishAndReleaseAll();
}
~~~

This is a **test snippet**, where **`workers`** is an executor created in the fixture and shut down afterward. It does not prove how many bytes the allocator holds, yet makes clear that **0 admitted bytes does not mean 0 bytes held by decoders**.

### Testing Concurrency Across Multiple EventLoops

An additional test should launch multiple threads concurrently calling **`budget.reserve`** against a very small quota, using **`CountDownLatch`** to start simultaneously and holding successful leases until every thread has attempted admission. Assert:

- **`budget.usedBytes() <= GLOBAL_LIMIT`** at every observation point.
- No Channel exceeds **`CHANNEL_LIMIT`**.
- The sum of charges across successful leases equals the counter.
- After closing all leases, all counters return to 0.

If each thread closes its lease immediately before other threads call reserve, the test only verifies quota reuse rather than simulating concurrent requests holding memory. Hold leases alive long enough to expose races.

## 14. Integration/Load Test Matrix for Concurrency-Based Memory

`EmbeddedChannel` is a great tool for testing handlers, `ByteBuf` ownership, and policies. Yet it does not simulate real TCP sockets, kernel backlogs, native transports, direct pools, TLS, and real-system contention. You must test **many concurrent Channels**, not just one Channel sending many requests.

| Scenario | Load Pattern | What to Observe |
| --- | --- | --- |
| Few Channels, small requests | 1–10 clients, frames under threshold | Baseline latency, metrics, zero leaks |
| Many Channels, 1 request each | Ramp connection count low to high | Total bytes/global admissions, RSS, socket cost |
| Single Channel flooding requests | One client pipelining many frames | Per-channel reject/pause triggers properly |
| Many Channels bursting concurrently | 100–1,000 Channels bursting | Global budget never exceeded, worker queue bounded |
| Clients sending near-max frames | Frames near 64 KiB across many connections | Memory charges near `3× + overhead` per model |
| Clients sending incomplete frames | Many sockets sending headers + partial payloads | Decoder cumulation and connection/deadline bounds |
| Slow workers | Deliberate worker delay **in test env only** | Queue full, rejections, clean lease releases |
| Very slow-reading peers | Clients stop reading or throttle read rate | `ChannelOutboundBuffer`, `isWritable`, memory pressure |
| Client disconnects mid-flight | Drop TCP while task queued/running | Lease returned after cleanup; never use freed `ByteBuf` |
| Shutdown mid-burst | Close listening/child Channels and stop workers | Queued tasks evicted/cancelled cleanly, zero dangling leases |
| TLS handshake storm | Many clients handshaking concurrently | TLS/native memory, handshake deadlines |
| High-expansion compressed payloads | Valid inputs with large decompression ratios | Decompressed byte limits, no OOM |
| Direct pooled allocator | Ramp load then drop near 0 | Separate pool reuse from live leases/leaks |
| Low cgroup limit | Run under tight container memory cap | Overload policies engage before OOM killer strikes |

### Metrics to Record Over Time

- **Active Channel count**, new connections/sec, Channels closed due to overload.
- **Admitted/rejected requests** broken down by reason: per-channel bytes, global bytes, queue full, bad frame, timeout.
- **Global used/reserved bytes**, sum of per-channel counters, max/percentile in-flight bytes.
- **Worker queue depth**, active workers, queue wait time, and p50/p95/p99 processing time.
- **Channel pending outbound bytes**, writability transitions, write Future latency/failures.
- **JVM heap, direct allocator used memory, process RSS, cgroup memory**, GC pressure, and thread counts.
- **Decoder incomplete-frame count/age**, TLS handshake durations, paused slow clients.
- **`ByteBuf` leak warnings** in appropriately configured test runs.

Never declare "memory is fine" simply because **`budget.usedBytes()`** sits below its ceiling. Also verify whether **RSS/direct allocator grows**, uncleaned Channels linger, or unbudgeted regions like cumulation expand.

### What Does Passing a Limit Test Mean?

A passing test is not "survived 30 seconds without OOM." Reliable results show:
1. Live requests/bytes at every layer remain bounded or have cleanup deadlines.
2. Upon hitting quota, the system sheds/rejects load with observable behavior.
3. Once clients disconnect and workers drain/cancel, leases and owner-tracked resources release.
4. Process/allocator memory stabilizes at a level suited to the pool and workload instead of climbing unchecked across load cycles.
5. Zero data races when signaling resume, completing Futures, or shutting down.

## 15. Common Mistakes

| Seemingly Safe Practice | Why Is It Insufficient or Wrong? | Remedy |
| --- | --- | --- |
| Limiting 64 KiB per request | Thousands of concurrent requests still add up to GiB | Global in-flight byte budget |
| Limiting 256 KiB per Channel | Many Channels still exceed total RAM | Both per-channel **and** global budgets |
| Limiting only worker thread count | Queues still hold payloads | Bounded queue + byte-weighted admission |
| Limiting only `Runnable` count | Tasks vary wildly in size | Estimate bytes per task |
| Relying solely on decoder `maxFrameLength` | Incomplete frames still hold cumulation | Connection limits + frame deadlines/ingress quotas |
| Relying solely on `Channel.isWritable()` | Does not measure app queues or decoders | Combine app quotas with outbound metrics |
| Reserving after copying payload | Already allocated too much before checking quota | Reserve **before** copy/retain/enqueue |
| Decrementing quota as soon as worker dequeues | Task/outbound still retains data | Lease ends only once data is actually released |
| Zeroing all Channel quota on Channel close | In-flight worker tasks still retain memory | Clean up per request owner |
| Not rolling back local quota on global reject | Invisible per-Channel "quota leak" | Two-tier reserve with rollback on failure |
| Non-CAS / non-atomic admission | Two EventLoops both see free room | Atomic CAS or equivalent synchronization |
| Using `byte[]` and thinking memory management is unnecessary | `byte[]` still consumes heap despite no `refCnt` | Charge + deadlines + bounded tasks |
| Thinking a small `retainedSlice` costs 1 KiB RAM | May pin a huge backing buffer | Copy small long-lived data |
| Expecting RSS to drop right after `ByteBuf.release()` | Pooled allocator may retain regions for reuse | Track allocator/RSS trends over time |
| Overflowing full queues into another unbounded queue | Merely delays OOM | Transparent reject/backpressure |
| Setting `AUTO_READ=false` without a resume path | Channel hangs forever | Resume signals + timeouts + state machine |
| Calling `Future.sync()` on EventLoop | Blocks thread serving many Channels | Listeners/async; wait only on main/lifecycle threads |
| Ignoring `shutdownNow` return list | Unstarted queued tasks never release leases | Reclaim abandoned tasks via owner |
| Monitoring only heap used | Direct/TLS/native/sockets go unobserved | Heap + direct + RSS/cgroup metrics |
| Bounding compressed bytes only | Decompressed payloads can explode | Separate caps on decompressed output |
| Treating write success as peer processing | Only indicates Netty write status | Application-level ACKs/correlation IDs if needed |
| Testing only one connection | Misses cross-Channel peak concurrency | Load test many connections and concurrent in-flight work |

## 16. Pre-Production Design Checklist

A Netty memory admission design should briefly document **units, owners, callback threads, and quota-release points**. Use this checklist during code review:

1. **Process memory ceiling:** know container/host limits and budget heap, direct/native, sockets/TLS, thread stacks, pools, GC, and safety margins.
2. **Limit units:** separate frame size, per-channel bytes, global bytes, queue length, max connections, and request deadlines. Never substitute one number for all.
3. **Reservation point:** perform admission **before** operations that hold payloads long-term (copy, retain, enqueue).
4. **True cost:** does the charge cover temporary copies, responses, decoder, JSON/DTOs, and per-task overhead? Which parts fall under other quotas?
5. **Race conditions:** can multiple EventLoops reserve concurrently without breaching the budget? Never use non-atomic check-then-add.
6. **Rollback:** if a per-channel reservation succeeds and global fails, is local quota rolled back immediately?
7. **Lease owner:** as work moves from EventLoop to worker to outbound, who is responsible for releasing at each step?
8. **Task rejection:** full executor queues, shutdown, or pre-handoff errors must release both owned payloads and the lease.
9. **Channel close:** pending requests/workers/timers still in progress have explicit cleanup rather than simply zeroing counters.
10. **Backpressure:** are reject/pause/resume policies clear when quota fills? Do resume notifications run after budget returns?
11. **Incomplete frames:** are max connections, frame deadlines, and slow-reader/slow-sender policies protecting un-admitted cumulation?
12. **Outbound:** are pending peer reads bounded, with `Channel.isWritable` and write futures tracked?
13. **Codecs/TLS:** are decompressed bytes, concurrent handshakes, and encryption/decryption peak buffers bounded?
14. **Observability:** are global/local quotas, worker queues, direct allocator, RSS, heap, rejections, pending frames, and leak detection monitored?
15. **Testing:** do unit concurrency tests, `EmbeddedChannel`, real-socket integration, slow peers, mid-load shutdown, and multi-Channel load tests exist?

### Quick Sizing Calculation for the Configuration in Section 7

With maximum payload **64 KiB**, the estimated admission charge is:

\[
3 \times 65\,536 + 1\,024 = 197\,632\ \mathrm{bytes}.
\]

With **`GLOBAL_MAX = 32 MiB = 33,554,432 bytes`**, assuming every request carries the max payload, the global counter theoretically cannot hold more than **169 concurrent leases** at that charge. **`PER_CHANNEL_MAX = 512 KiB`** suffices for at most **two** max-sized requests on a single Channel under this model. However, the worker pool also has **4 workers and 128 queue slots**; at a given instant, queued/running tasks may hit queue bounds first, while already-sent outbound responses can still hold leases.

**This is not a 169-TCP-connection limit, and certainly not a 32 MiB RSS cap.** Connections without complete frames still consume decoder/TLS/socket memory; leases vary in size; and the counter permits many more smaller requests. Those aspects require their own quotas and monitoring.

## 17. Self-Assessment Questions and Exercises

1. Why does **`maxFrameLength = 64 KiB`** not prove total direct memory across 10,000 Channels stays under 64 KiB?
2. A server has 5,000 Channels, each holding up to 128 KiB. Compute the maximum payload that group of Channels can retain before other overheads.
3. A **`ThreadPoolExecutor`** has 4 workers yet a queue of 200 `Runnable`s, each holding a 128 KiB `ByteBuf`. Why does counting workers alone produce the wrong RAM estimate?
4. If Little's Law shows request latency quadruples while throughput holds steady, how can average in-flight request count change?
5. Distinguish **global byte budget**, **per-channel byte budget**, **`maxFrameLength`**, and **`Channel.isWritable()`**.
6. Design a thread-safe, overflow-resistant **`tryCharge`** function. Why is calling **`used.get()`** before **`used.addAndGet()`** insufficient?
7. If you increment `localUsed` and then fail to acquire global quota, what happens if you forget to roll back `localUsed`?
8. A Channel closes while workers hold `byte[]` for three requests. Should `globalUsed` be zeroed immediately? Who actually returns the quota?
9. Explain why a heap `byte[]` copy still needs a lease despite having no `refCnt`.
10. Suggest one way to defend against **slowloris-like incomplete-frame memory pressure** that post-decoder limits fail to catch.
11. When setting **`AUTO_READ=false`**, what condition forces the system to provide a clear resume path? Is timeout monitoring also needed?
12. Why does **`WriteBufferWaterMark`** fail to measure memory retained by worker queues and decoder cumulation?
13. With **`retainedSlice(1024)`** taken from a 16 MiB parent buffer, why can keeping a small slice cause large retention? When should you copy?
14. Design three tests: full worker queue, very slow-reading response client, and server shutdown with pending requests. In each test, which counters must return to baseline?
15. With TLS and compressed data, why is charging by wire frame size insufficient? Where must extra limits sit?
16. Explain how to distinguish **pooled allocator retaining memory for reuse** from an **actual leaked `ReferenceCounted` `ByteBuf`** when RSS does not drop right after load ends.
17. If one service shares a 64 MiB global budget across multiple tenants, how would you add fairness and per-tenant limits?
18. Modify the server example to record **admitted/rejected request** metrics by reason without adding blocking logging to every EventLoop callback.
19. Write a concurrency test using 100 threads racing to reserve against a quota holding only 10 leases; hold successful leases before checking total reserved and closing all.
20. Recompute the charge for a system where each request also builds large JSON DTOs, compressed responses, and TLS encryption. How would you calibrate from profiling rather than picking a fixed multiplier?

## 18. References and Summary

- [Netty 4.1 — ByteBuf API](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html): capacity, reference counting, `slice`/`copy`, and managed data regions.
- [Netty 4.1 — PooledByteBufAllocatorMetric](https://netty.io/4.1/api/io/netty/buffer/PooledByteBufAllocatorMetric.html): heap/direct memory metrics of the pooled allocator.
- [Netty 4.1 — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html): framing, `maxFrameLength`, and length fields.
- [Netty 4.1 — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html): low/high thresholds for outbound writability.
- [Netty 4.1 — ChannelConfig](https://netty.io/4.1/api/io/netty/channel/ChannelConfig.html): `AUTO_READ` and Channel options.
- [Netty — Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): ownership, retain/release, and leak detection.
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html): testing pipelines without opening real sockets.

Code snippets use Netty **4.1.x** APIs for educational purposes. Before deploying to production, verify dependency versions, measure workloads, and run quantitative tests before finalizing estimation multipliers, global limits, timeouts, and overload policies. This lesson does not replace specialized Content QA review.

**Key takeaway:** **Bounding one frame or one connection does not bound total memory when concurrent load climbs.** Protect servers in **multiple layers**: max frame sizes, connection/decoder deadlines, per-channel quotas, **global byte-weighted admission**, bounded queues, outbound backpressure, and timeouts. Reserve before retaining/copying data; release leases **exactly once when the final owner no longer holds the data**, including errors, cancellations, and shutdown. Monitor **heap, direct allocator, TLS/native, and RSS** to account for regions outside the application byte budget. Only when **concurrency**, **data size**, and **lifetime** are bounded together can a Netty system maintain stable memory under real-world load.
