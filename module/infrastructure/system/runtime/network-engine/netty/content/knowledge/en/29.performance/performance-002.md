# Distinguishing Throughput Benchmarks from Latency Benchmarks

## 1. The Problem: High Throughput Does Not Guarantee Fast Responses

Netty builds asynchronous clients/servers around `EventLoop`, `Channel`, pipeline handlers, codecs, `ByteBuf`, and TCP/UDP transports. A server can process a large number of requests per second while still forcing a portion of users to wait a long time. That is why you must distinguish **throughput benchmarks** from **latency benchmarks**.

Consider two server configurations handling the same 1 KiB request type:

| Configuration | Successful Responses/sec | p50 Latency | p99 Latency |
| --- | ---: | ---: | ---: |
| A: Moderate concurrency, short queue | 7,500 | 3 ms | 18 ms |
| B: High concurrency, long queue | 9,000 | 8 ms | 420 ms |

These are illustrative figures, not actual experimental results. Configuration B achieves higher throughput but may **violate the SLO** if 99% of requests must complete under 100 ms. Reporting only "Netty achieves 9,000 RPS" hides tail latency and timeout risk.

**After this lesson**, learners can define units and measurement boundaries, construct representative workloads, choose open-loop or closed-loop load generation, detect coordinated omission, compute and interpret p50/p95/p99, instrument a Netty pipeline properly, and report sustainable capacity alongside latency and error rates.

## 2. What Does Throughput Measure?

**Throughput** is the amount of *completed* work over a period of time. For request/response workloads:

\[
\text{Completed RPS}=\frac{\text{completed responses in window}}{\text{measurement duration (seconds)}}
\]

For example, 600,000 successful requests in 120 seconds gives an average successful throughput of 5,000 RPS. However, if the server also returns 30,000 errors, `responses/s` counting errors may look higher while **goodput** (useful work) does not increase.

| Unit | Appropriate When | Must Clarify |
| --- | --- | --- |
| RPS (requests/s) | RPC, HTTP, request/response protocols | What counts as a successful request; whether error responses are included |
| TPS (transactions/s) | Multi-step transactions | Which commit or ACK completes a transaction |
| Messages/s | Chat, telemetry, TCP/UDP messaging | Whether counted at receipt, processing, or peer acknowledgment |
| MiB/s, MB/s, Gbit/s | Large payloads, streaming, file transfer | Payload bytes vs. total wire bytes; MiB differs from MB |
| Goodput/s | Successful work meeting commitments | Deadlines, valid status, valid data, and loss rate |

Four numbers should be separated:

- **Offered rate:** the rate the load generator *intends* to send, e.g., 8,000 requests/second.
- **Attempted/admitted rate:** the rate actually sent or admitted by the server per the measurement definition.
- **Completed rate:** the rate of requests reaching an outcome (success or error) within the window.
- **Goodput:** the rate of requests completing *on time and validly* per the SLO definition.

A successful `writeAndFlush` in Netty only reflects the write result of the pipeline/transport; it does not mean the client has read it, the peer application has processed it, or the transaction has committed. For UDP, the number of datagrams sent also differs from datagrams received and usefully processed. Do not confuse these milestones with business throughput.

## 3. What Does Latency Measure?

The latency of request `i` is:

\[
L_i=t_{\mathrm{finish},i}-t_{\mathrm{start},i}
\]

The challenge lies in defining `start` and `finish`:

| Measurement | Start → Finish Boundary | Scope |
| --- | --- | --- |
| TCP connect | `Bootstrap.connect` → connect future succeeds/fails | TCP establishment only |
| TLS handshake | Handshake starts → `SslHandler.handshakeFuture` completes | Security handshake phase only |
| Server queue wait | Request received → worker starts | Waiting time before business logic |
| Business service time | Worker starts → business processing finishes | Excludes network and external queues |
| Write-promise latency | Calling `ctx.write` → `ChannelFuture` completes | Pipeline write; not a business ACK |
| Client round trip | Before sending request → complete corresponding response received | Network + queues + service + response |
| Scheduled-to-response | *Planned* send time → response received | Includes load generator scheduling delay |

For streaming APIs, you also need **time-to-first-byte** and **time-to-last-byte**. Saying "10 ms latency" without specifying from where to where makes reports hard to compare.

### 3.1. Averages Are Not Enough to Describe Experience

- **p50:** 50% of samples do not exceed this threshold (median).
- **p95/p99/p99.9:** 95%, 99%, and 99.9% of samples respectively do not exceed the threshold.
- **Mean:** arithmetic average; useful for load analysis but easily hides rare failures.
- **Max:** maximum observed value, sensitive to sample count and noise.

For example, 990 requests take 10 ms and 10 requests take 2,000 ms: the mean is roughly 29.9 ms, yet 1% of requests take 2 seconds. A benchmark table listing only the mean hides the experience of the slowest users.

Reporting p99 must accompany **sample count, measurement duration, timeouts, and errors**. A p99.9 from a run of only 1,000 requests depends almost entirely on a single sample; repeat runs and use compatible histograms/statistics. Do not average two p99 values from separate nodes to claim a cluster p99; merge compatible samples or histograms and recompute.

### 3.2. Throughput Benchmarks vs. Latency Benchmarks

| Criterion | Throughput | Latency |
| --- | --- | --- |
| Question | How much useful work per second can be completed at peak? | How long must each unit of work wait at a given load? |
| Adjustment | Step up concurrency or offered RPS | Hold offered RPS/payload at target level, observe distribution |
| Core metrics | Goodput RPS, MiB/s, and resource utilization | p50/p95/p99/p99.9, deadlines, timeouts |
| Limit signals | Goodput stops rising; CPU/queues/errors climb | Tail latency and timeouts spike near saturation |
| Common pitfall | Counting errors as useful work | Counting only successful responses and dropping timeouts |

A good test always records **both throughput and latency**; the benchmark name only specifies the optimization target and decision criteria.

## 4. Closed-Loop and Open-Loop Load Generation

### 4.1. Closed-Loop: Wait for Completion Before Sending Next

A virtual user or concurrency slot sends a new request only after the previous request finishes:

```text
send request → wait response → optional think time → send next request
```

When the server slows down, the generator automatically slows down. This works well for simulating users dependent on prior responses or probing capacity at fixed concurrency. However, if the server stalls for 2 seconds, the client may stop sending for 2 seconds; the histogram will show very few slow requests.

### 4.2. Open-Loop: Schedule Independent of Results

A load source schedules, say, 5,000 requests/second without waiting for responses before scheduling new requests:

```text
planned send: 0 ms | 0.2 ms | 0.4 ms | 0.6 ms | ...
response:           |     req1      | req2 ... req3 ...
```

When the server slows down, in-flight requests accumulate and can cause queuing and timeouts/rejections, better reflecting external arrival rates. **Open-loop does not mean unbounded allocation**: the load generator must still enforce `maxInFlight`/memory limits and count delayed or skipped slots under overload. Report both target rate and actual send rate.

### 4.3. Coordinated Omission: Samples Lost Because the Sender Also Waited

Suppose a system is expected to receive a request every 10 ms and freezes for 1 second. Closed-loop records only one request stalled for one second, because it never emitted the ~100 requests that should have arrived during that interval. Results can create the illusion that only one request was affected.

With open-loop, if the load generator itself stalls, measuring from **actual send time** still hides the scheduling wait of delayed requests. Therefore:

1. Record each schedule's `plannedNanos`, `actualSendNanos`, and response receipt timestamp.
2. Record unemitted slots (`missed/skipped slots`), rejected requests, and timeouts.
3. Compute both `send-to-response` and `scheduled-to-response` distributions when appropriate.
4. Do not flush thousands of skipped slots as a sudden burst when the scheduler recovers unless burst testing is the goal.

Some histograms support coordinated omission correction assuming regular intervals, but correction does not replace proper workload design and reporting missed slots.

### 4.4. Relationship Between Concurrency, Throughput, and Latency

When the system is in steady state and measurement scopes match, Little's Law states:

\[
\overline N \approx \lambda \cdot \overline W
\]

`\overline N` is the average number of requests in the system, `\lambda` is the average completed throughput (requests/second), and `\overline W` is the **mean** time spent in the system (seconds). For example, 8,000 RPS with 20 ms mean latency corresponds to roughly 160 in-flight requests. Do not substitute p99 for the mean in this formula.

Once offered load exceeds sustainable capacity, queues grow continuously, the system is no longer stable, and the formula cannot simply predict long-term capacity.

```mermaid
flowchart TD
    A[Offered RPS increases] --> B{Service capacity remaining?}
    B -- Yes --> C[Goodput rises, p99 changes little]
    B -- Near saturation --> D[Queue wait and p99 rise rapidly]
    B -- No --> E[Timeouts / rejects / shedding]
    E --> F[Goodput stalls or drops]
```
## 5. Choosing the Right Measurement Points in a Netty Pipeline

A response traverses multiple processing layers; placing timestamps at different points yields different metrics:

```text
CLIENT                                         SERVER
planned send
    |
actual send: nanoTime()
    | (encode + client outbound)
    v
Channel.writeAndFlush
    |                                         TCP / TLS receive
    |                                                |
    |                                    frame decoder / codec
    |                                                |
    |                                      admission / queue
    |                                                |
    |                                         worker / DB
    |                                                |
    |                                          write response
    |<------------------- response -------------------|
receive COMPLETE response: nanoTime()
    |
match request-id, record success / timeout / reject
```

### 5.1. Using a Monotonic Clock and Request IDs

- Within the **same JVM**, use `System.nanoTime()` to take the difference between two timestamps. Do not use wall-clock time for elapsed durations because the clock can be adjusted.
- On the client, measure round trip from before `writeAndFlush` until after the decoder receives the **complete** corresponding response. Server timestamps only reveal internal server stages.
- When multiplexing multiple requests over one `Channel`, attach a `request-id` and correlate responses accurately; do not assume callback order always matches send order if the protocol allows concurrent execution.
- Completion of a write `ChannelFuture` does not mean the receiver has processed it. If an application ACK or commit is required, measure up to that milestone.
- Do not pass one machine's `System.nanoTime()` value to another machine and subtract directly: monotonic clocks are not shared across processes or hosts.

### 5.2. Collecting Queue, Business, and Outbound Times

Example timestamps inside a server:

```java
long acceptedAt = System.nanoTime();

// Executed on the actual worker, after leaving the queue:
long startedAt = System.nanoTime();
long queueWaitNanos = startedAt - acceptedAt;

// After completing business processing:
long finishedAt = System.nanoTime();
long businessNanos = finishedAt - startedAt;

// Record write-promise duration separately in the ChannelFuture listener.
// Do not call .sync() or .await() on the EventLoop.
```

Metrics to collect alongside throughput/latency: `inFlight`, `workerQueueDepth`, `workerActive`, backlog, `Channel.isWritable()`, pending outbound bytes, `EventLoop` scheduling lag, CPU, GC pauses, heap/direct memory, and unreleased `ByteBuf` counts. A server may log 3 ms business time while requests wait 250 ms in a queue or stall on writes to slow-reading clients.

`ReadTimeoutHandler` monitors intervals of **no inbound activity** seen by the handler; `WriteTimeoutHandler` monitors a write staying pending too long. They do not replace per-request deadlines; missing deadlines can cause latency recorders to omit hung requests indefinitely.

## 6. Netty 4.x Example: Echo Benchmark with Explicit Framing

The TCP server example below echoes back payloads with a 4-byte length prefix. Each payload is at most 4 KiB; the client should put a request-id in the first 8 bytes and correlate responses upon receipt. The server illustrates network/codec/scheduling costs and **does not include DB, authentication, or real business logic**.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

public final class EchoBenchmarkServer {
    private static final int MAX_PAYLOAD = 4096;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline p = ch.pipeline();
                        p.addLast("frame",
                            new LengthFieldBasedFrameDecoder(
                                MAX_PAYLOAD + 4, 0, 4, 0, 4));
                        p.addLast("length",
                            new LengthFieldPrepender(4));
                        p.addLast("echo",
                            new SimpleChannelInboundHandler<ByteBuf>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, ByteBuf msg) {
                                    if (!ctx.channel().isWritable()) {
                                        ctx.close();
                                        return;
                                    }
                                    // auto-release input; retain 1 reference for write
                                    ctx.writeAndFlush(msg.retainedDuplicate())
                                        .addListener(
                                            ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    ctx.close();
                                }
                            });
                    }
                })
                .bind(9000).sync().channel();

            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
```

The handler runs on the `EventLoop` and performs no heavy work. `LengthFieldBasedFrameDecoder` reassembles TCP chunks into frames; `LengthFieldPrepender` prepends a 4-byte length to responses. `SimpleChannelInboundHandler<ByteBuf>` automatically releases the inbound message after `channelRead0`; `retainedDuplicate()` retains a reference for the outbound write, preventing `IllegalReferenceCountException` when the original message is released. Production systems must add error handling, authentication, rate limiting, and slow-client protection.

### 6.1. Client Latency Measurement Handler

The client can use the same `LengthFieldBasedFrameDecoder(MAX_PAYLOAD + 4, 0, 4, 0, 4)` and `LengthFieldPrepender(4)` pair before `ProbeHandler`. Each request contains an 8-byte request-id and a fixed payload. `Recorder` is an interface for a dedicated metric/histogram collector, since choosing a percentile recording library is separate from protocol logic.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.*;
import java.util.HashMap;
import java.util.Map;

interface Recorder {
    void sent();
    void skipped();
    void success(long sendToResponseNanos, long scheduledToResponseNanos);
    void failed();
    void unmatched();
}

final class ProbeHandler extends SimpleChannelInboundHandler<ByteBuf> {
    static final class Pending {
        final long actualSentNanos;
        final long plannedNanos;

        Pending(long actualSentNanos, long plannedNanos) {
            this.actualSentNanos = actualSentNanos;
            this.plannedNanos = plannedNanos;
        }
    }

    private final Map<Long, Pending> pending = new HashMap<>();
    private final Recorder recorder;
    private final int maxInflight;
    private ChannelHandlerContext ctx;

    ProbeHandler(Recorder recorder, int maxInflight) {
        if (maxInflight <= 0) {
            throw new IllegalArgumentException("maxInflight must be positive");
        }
        this.recorder = recorder;
        this.maxInflight = maxInflight;
    }

    @Override
    public void handlerAdded(ChannelHandlerContext context) {
        ctx = context;
    }

    // Sender must only be called from the EventLoop owning the Channel.
    void send(long id, long plannedNanos, int extraPayloadBytes) {
        if (!ctx.executor().inEventLoop()) {
            throw new IllegalStateException("Must run on EventLoop");
        }
        if (extraPayloadBytes < 0 || extraPayloadBytes > 4096 - 8) {
            throw new IllegalArgumentException("Invalid payload size");
        }
        if (!ctx.channel().isActive()
                || !ctx.channel().isWritable()
                || pending.size() >= maxInflight) {
            recorder.skipped(); // Count slots that could not be emitted.
            return;
        }
        if (pending.containsKey(id)) {
            throw new IllegalArgumentException("Duplicate request-id");
        }

        ByteBuf msg = ctx.alloc().buffer(8 + extraPayloadBytes);
        msg.writeLong(id).writeZero(extraPayloadBytes);

        long actual = System.nanoTime();
        pending.put(id, new Pending(actual, plannedNanos));
        recorder.sent();

        ctx.writeAndFlush(msg).addListener((ChannelFutureListener) f -> {
            if (!f.isSuccess() && pending.remove(id) != null) {
                recorder.failed();
            }
        });
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        if (msg.readableBytes() < 8) {
            recorder.unmatched();
            ctx.close();
            return;
        }
        long id = msg.readLong();
        Pending p = pending.remove(id);
        if (p == null) {
            recorder.unmatched();
            return;
        }
        long now = System.nanoTime();
        recorder.success(now - p.actualSentNanos, now - p.plannedNanos);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        for (int i = 0; i < pending.size(); i++) {
            recorder.failed();
        }
        pending.clear();
        super.channelInactive(ctx);
    }
}
```

**Code scope:** this handler illustrates how to correlate responses by request-id, record timestamps, and bound `pending`; it is not a standalone runnable benchmark program. The sender must manage `Bootstrap`/connections, invoke `send` on the `EventLoop`, and initialize `Recorder`. Accurate measurement also requires **adding per-request deadlines**, timeout callbacks that remove from `pending` exactly once, accounting for late responses, and draining unfinished requests at the end of the window; verify response type/status before recording `success`. Do not store all latencies in an unbounded `ArrayList`; use a bounded-memory histogram with appropriate resolution, such as HDR Histogram.

When the client receives a response normally, `SimpleChannelInboundHandler` automatically releases the `ByteBuf`. When passing buffers asynchronously to a worker, call `retain()` or copy before leaving the handler and `release()` exactly once when finished. Do not let instrumentation code block the `EventLoop` with `System.out.println` per request.

### 6.2. Open-Loop Load Generation Pseudocode

```text
targetRate = 5_000 requests/second
intervalNanos = 1 second / targetRate
nextDue = nowMonotonic()

onTick():
    now = nowMonotonic()

    while nextDue + intervalNanos <= now:
        countMissedSlot(nextDue)
        nextDue += intervalNanos

    if inFlight >= maxInFlight or channelNotWritable:
        countSkippedSlot(nextDue)
    else:
        sendRequest(plannedTime=nextDue)
        // Store both actual-send and planned-send time.

    nextDue += intervalNanos
    scheduleNextTick(delay=max(0, nextDue - nowMonotonic()))
```

This pseudocode illustrates a generator with an independent schedule that does not coalesce all late slots into a burst. In an implementation, the scheduler should avoid long loops directly on the `EventLoop` if too many slots are missed (missed slots can be computed via division), and must report load generator errors when falling behind target. Do not record zero latency for skipped slots; track skipped load separately.
## 7. Throughput Benchmark Procedure

To find the meaningful capacity limit of a Netty server, proceed in order:

1. **Define the workload:** specify TCP vs. HTTP/WebSocket, payload size/mix, TLS or plaintext, codecs, read/write ratio, business work, channel count, worker count, and network environment. Distinguish a single connection carrying concurrent requests from many independent connections.
2. **Fix the environment:** JDK/Netty versions, CPU, RAM, heap/direct memory, GC flags, event loop threads, `TCP_NODELAY`, kernel tuning, and downstream configuration. Do not change multiple variables at once.
3. **Separate warm-up:** let JIT, class loading, allocator pools, and caches stabilize; exclude warm-up from result histograms.
4. **Step up the load:** e.g., targets of 2,000 → 4,000 → 6,000 → 8,000 → 10,000 RPS; hold each step long enough for backlog, p99, timeouts, and CPU to stabilize. Step counts and durations must be adjusted empirically.
5. **Measure simultaneously:** offered/attempted/admitted, completed, goodput, rejected, timeouts, latency percentiles, and resources. If the generator cannot keep up, mark the run invalid for that target.
6. **Finish with draining:** stop emitting, let pending work complete within a reasonable deadline; report the remainder as timeouts/canceled rather than omitting them from the denominator.
7. **Repeat:** run multiple times under identical conditions and report variance. Check whether the bottleneck lies in the server or the load generator.

A **peak** rate over a very short window is worth far less than the **sustainable rate with errors/latency within SLO**. For example, if a system reaches 12,000 RPS for 5 seconds while queues grow continuously, 12,000 RPS cannot be called stable capacity.

### 7.1. When Must You Use TPS or Byte Throughput?

One request may return 100 bytes or 10 MiB, or contain a batch of 100 commands. Thus 5,000 RPS with 100-byte payloads cannot be compared directly to 5,000 RPS with 1 MiB payloads. For file transfers, report MiB/s and first/last-byte latency; for batched operations, also report TPS/goodput by valid transactions.

If TLS is used, state clearly whether handshake cost, session reuse, encryption/decryption, and connection establishment are included in the benchmark. Loopback benchmarks on a single host do not represent production network RTT, packet loss, and congestion.

## 8. Latency Benchmark Procedure

Pick a **target load level**, e.g., 6,000 requests/second with an SLO of p99 ≤ 80 ms and timeouts ≤ 0.1%, then design measurements from the client's perspective:

1. Define `plannedSend` and `actualSend` timestamps clearly; measure until the **complete response** is received and request-id/status are verified.
2. Use an independent load source with representative arrival rate and distribution; if bursts are used, publish the burst profile.
3. Record p50/p95/p99/p99.9, mean, max, sample count, timeouts/rejects, and dropped/missed slots. Do not discard timeouts just to make the histogram look clean.
4. Probe multiple load levels, such as 30%, 50%, 70%, 90%, and 110% of estimated capacity, to locate where tail latency begins rising sharply.
5. Measure server-side queue wait, business execution, downstream, `ChannelFuture` write-pending, GC, EventLoop lag, and pending outbound bytes to explain latency spikes.
6. Run long enough, repeat, and report run-to-run variance. If a run lasts only 30 seconds while GC pauses occur every few minutes, tail latency conclusions will be unreliable.

Crucially: **p99 of successful responses does not prove the overall request p99 SLO**. If 100,000 requests have 2,000 timeouts, the rate failing the deadline is already 2% even if the 98,000 successes take only a few milliseconds.

### 8.1. Breaking Down Latency by Stage

Suppose p99 RTT is 300 ms while p99 business execution is only 8 ms. You cannot blame Netty networking yet: the remainder could be in the worker queue, TCP retransmissions, backpressured socket writes, client decoding, or GC. Inspect each stage to isolate the cause. **Do not sum the p99 percentiles of individual stages** to treat as end-to-end p99, because the slow samples in each stage may belong to different requests.

A useful latency benchmark includes time-series plots of p99 alongside queue depth, CPU, GC pauses, connection count, and outbound writability. When p99 rises together with queue wait and `inFlight`, examine admission control and worker limits. When p99 rises together with write pending bytes and non-writable channels, examine slow-reading clients or network limits.

## 9. Reading Results: Distinguishing Peak RPS from the SLO-Compliant Region

The following table contains **hypothetical numbers** for the same service, payload, and duration, not actual benchmark results:

| Offered RPS | Goodput RPS | Late / Rejected | p99 of Successful Responses | Assessment |
| ---: | ---: | ---: | ---: | --- |
| 3,000 | 3,000 | 0% | 12 ms | Headroom available |
| 6,000 | 6,000 | 0% | 26 ms | Meets SLO p99 ≤ 100 ms |
| 9,000 | 8,820 | 2% | 180 ms | Higher goodput but SLO violated |
| 12,000 | 8,400 | 30% | 700 ms | Overloaded, goodput drops |

In this example, the offered rate represents properly scheduled slots and all outcomes are classified; with real data, pending/draining requests or load generator errors must also be stated so ratios remain consistent. The optimal configuration for **peak throughput** is not necessarily optimal for the **latency SLO**. Publish sustainable goodput **where both tail latency and late/error ratios meet targets**.

Increasing queue size or `WRITE_BUFFER_WATER_MARK` can sometimes raise `completed RPS` during one window while also increasing wait time and memory. Concurrency limits, load shedding, and backpressure may reduce *accepted* RPS, yet protect timely goodput and prevent collapse under overload.

## 10. Biases That Make Netty Benchmarks Unreliable

| Bias | How to Detect / Fix |
| --- | --- |
| Load generator out of CPU or scheduler lag | Record target, actual attempts, missed slots, generator CPU; add load generator hosts if needed |
| Measuring successes only, ignoring timeouts | Count success, failed, rejected, timed-out, late, and pending separately |
| Stopping test while backlog remains | Define a drain policy, deadline, and pending accounting |
| Different payloads or business logic | Publish size mix, compression, auth, downstream, TLS, and connection details |
| Server/driver competing for CPU on same host | Separate hosts or analyze CPU contention and bandwidth |
| Missing JVM, GC, JIT warm-up | Run warm-up, check pauses and allocations; publish JDK/GC settings |
| Logging every request on the EventLoop | Record only lightweight counters/histograms, export/log off-loop |
| `ByteBuf` retained but not released | Monitor direct memory, reference leaks, soak tests |
| `CallerRunsPolicy` running business work on EventLoop | Use bounded-queue executors with explicit rejection; do not block I/O |
| Averaging p99 across nodes | Merge compatible histograms/samples and recompute |
| Focusing on RPS while ignoring slow clients | Measure `isWritable`, pending write bytes, `WriteTimeoutHandler`, and ACK latency |
| Changing multiple parameters at once | Record config and vary one parameter deliberately; repeat runs |

### 10.1. JMH and End-to-End Benchmarks Have Different Roles

**JMH** measures small JVM code snippets, such as encoding/decoding a frame, computing a checksum, or copying a `ByteBuf`. It provides warm-up, measurement, and safeguards against microbenchmark optimization pitfalls. JMH **does not** measure the full TCP/TLS path, EventLoop, kernel, scheduling, queues, downstream, or client RTT.

End-to-end benchmarks capture user behavior and SLOs, but make root-cause analysis difficult without per-layer metrics. Use JMH when optimizing a codec, then re-measure end-to-end to verify whether that optimization actually improves business throughput or latency.

### 10.2. Reproducibility Checklist

Before accepting a claim that "Netty achieves X RPS and Y ms," ask:

- What is the request content, payload size, TLS vs. plaintext, and number of connections/streams?
- Is `Y ms` server execution, write promise, client RTT, or scheduled-to-response?
- Do target offered rate and actual attempts match; did the load generator drop slots?
- How are goodput, timeouts, rejections, failed responses, and incomplete requests accounted for?
- Are p50/p95/p99 histograms, sample count, measurement duration, warm-up, drain, and repeat counts clear?
- Do both generator and server report CPU, heap/direct memory, GC, event loop lag, queue depth, and network metrics to explain bottlenecks?
- Is the reported figure a momentary peak or sustainable capacity meeting the SLO?

## 11. Practice Exercise

A Netty gateway receives TLS-encrypted TCP requests with a 2 KiB average payload, uses 16 business workers, and calls a downstream service that can suddenly slow down. System SLO: **client round-trip p99 ≤ 100 ms**, **no more than 0.1% of requests late** at a target load of **7,000 RPS**.

Design two programs:

1. **Throughput benchmark:** step up offered rate to find maximum sustainable goodput, identify the SLO-compliant region, and report errors/timeouts at each step.
2. **Latency benchmark:** hold offered rate at 3,000, 5,000, 7,000, and 9,000 RPS and record p50/p95/p99, `scheduled-to-response`, queue wait, downstream wait, write pending, and GC/EventLoop lag.
3. Explain why closed-loop with 100 connections can hide a 2-second downstream stall, and how an open-loop generator reports missed slots.
4. If `WRITE_BUFFER_WATER_MARK` is increased while many clients stop reading responses, predict the trajectory of memory, p99, goodput, and when the server starts rejecting.
5. If p99 of *successful responses* is 40 ms but 3% of requests time out, has the gateway met its SLO? Which metrics must be added so the report is not misleading?

An acceptable solution defines clear measurement boundaries, keeps test conditions consistent, includes all requests in the denominator, separates load generator errors from server errors, and reports the **SLO-compliant goodput region**. Only then can benchmarks inform EventLoop/worker sizing, backpressure policies, and system capacity.

## References

- [Netty 4.1 — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html): completion of asynchronous I/O operations.
- [Netty 4.1 — ByteBuf](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html): buffer model and reference counting.
- [Netty 4.1 — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html): Channel write-pressure signaling.
- [OpenJDK — Java Microbenchmark Harness (JMH)](https://openjdk.org/projects/code-tools/jmh/): microbenchmarking JVM code snippets.
- [Gil Tene — How NOT to Measure Latency](https://www.youtube.com/watch?v=lJ8ydIuPFeU): explains latency measurement biases, including coordinated omission.
