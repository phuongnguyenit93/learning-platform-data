# Tail Latency, Slow Receivers, and Queue Buildup

> **Chapter:** Performance  
> **Scope:** Netty in asynchronous client/server systems, specifically TCP outbound data paths, `Channel`, `EventLoop`, `ByteBuf`, backpressure mechanisms, and stable operation when slow-reading connections exist.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish average latency from *tail latency* and explain why p99 can spike sharply while overall throughput still looks fine.
2. Describe the chain of data buildup when a receiver slows down: data producers, application queues, `ChannelOutboundBuffer`, OS socket buffers, and receiver buffers.
3. Use `Channel.isWritable()`, `WriteBufferWaterMark`, and `channelWritabilityChanged` signals to propagate backpressure to producers.
4. Choose memory-limiting, throttling, rejection, or drop policies suited to business requirements; handle `ByteBuf` ownership properly.
5. Design measurements and tests proving the system keeps latency and memory bounded under slow-reading clients or traffic bursts.

## 2. Real-World Problem: One Slow Client Affects the Whole System

Suppose a Netty server pushes device state updates to thousands of TCP clients. Most clients read data immediately, yet one client runs on a poor network or has a stalled processing thread. The server keeps receiving new updates and repeatedly calls `writeAndFlush` to that client.

Initially, write calls return quickly because Netty does not wait for the client to process them. Soon after, data piles up; the server consumes memory holding messages not yet drained to the socket. As the number of slow clients grows, the system can exhibit:

- p50 stays relatively flat while p99/p99.9 skyrockets;
- pending outbound data, heap/direct memory, and GC time climb;
- the `EventLoop` spends heavy cycles handling writes and callbacks, impacting healthy connections too;
- message latency at slow clients keeps growing even though the server still logs many write calls as succeeding.

This is a **producer-to-consumer speed mismatch**. Netty's asynchrony keeps threads from blocking on sockets, but does not conjure infinite memory or automatically force producers to slow down.

## 3. What Is Tail Latency?

**Latency** must be defined with explicit start and end points—for example, from when the server receives a complete request until it finishes writing the response to the transport, or from when the client sends a request until it receives the complete response. These two measurements answer different questions.

When collecting many samples over the same window:

| Metric | How to Interpret | What Is Easily Missed |
| --- | --- | --- |
| Average (mean) | Total latency divided by observation count | A few very slow requests are masked by many fast ones. |
| p50 | Roughly 50% of observations do not exceed this value | Reflects typical experience, not bad cases. |
| p95 | Roughly 95% of observations do not exceed this value | Reveals a slow fraction, though rare issues may remain hidden. |
| p99 | Roughly 99% of observations do not exceed this value | The slowest 1% of transactions often decides the SLO. |
| p99.9 | Roughly 99.9% of observations do not exceed this value | Especially sensitive to brief stalls, jitter, and long queues; requires sufficient samples. |

**Illustrative** example: out of 10,000 requests, 9,900 complete in ~10 ms while 100 take 900 ms. The average is roughly 18.9 ms—which sounds good—yet a cohort of users experiences nearly one second of latency. With tied values in datasets, exact p99 values depend on the tool's percentile interpolation method; standardize methods and inspect the full distribution rather than reading one number in isolation.

For sequential multi-service calls, delays at each hop add up. For parallel fan-out operations, total time is typically dominated by the slowest branch. Consequently, end-to-end system p99 can be much worse than any individual component's p99.

### 3.1. Processing Latency vs. Waiting Latency

A simplified model:

```text
T_total = T_queue_in + T_compute + T_queue_out + T_transport + T_client
          |<----- server ------>|<---- network and receiver ---->|
```

- `T_queue_in`: time a request waits to be processed, including waiting for the `EventLoop` to run.
- `T_compute`: time to decode, authenticate, execute business logic, and encode the result.
- `T_queue_out`: time the result sits in application queues or Netty's outbound write queue.
- `T_transport`: transmission time and waits imposed by TCP, OS, or network limits.
- `T_client`: client reading and processing time, included in end-to-end measurements only when the endpoint is at the client.

You cannot infer `T_transport` or `T_client` solely from a write `ChannelFuture` completion time. `ChannelFuture` reflects the write result on the Netty/transport side; it is **not** confirmation that the remote application received or processed the message.

### 3.2. Why Do Queues Cause Sudden p99 Spikes?

When arrival rates approach processing capacity, minor jitter in CPU, GC time, message size, or network speed can force many items to wait. Even when average CPU is below 100%, a single `EventLoop`, a single connection, or a dedicated queue can saturate.

Little's Law describes a **stable** system as `L = λ × W`, where `L` is average items in the system, `λ` is average arrival/completion rate, and `W` is average residence time. When arrival rate **exceeds** service rate over an extended period, the system is unstable; calculating backlog growth rate directly is more informative.

Suppose a producer emits 2,000 messages/sec while a client consumes only 1,700 messages/sec, averaging 4 KiB per message. Without throttling the source or dropping messages, after 5 minutes:

```text
Backlog growth rate = 2,000 - 1,700 = 300 messages/sec
Backlog after 300s  = 300 × 300 = 90,000 messages
Payload volume      = 90,000 × 4 KiB ≈ 352 MiB
```

352 MiB is only the **illustrative payload of one stream**, excluding object overhead, queue structures, allocators, TLS, and other connections. For those already-queued messages alone, draining 90,000 messages at 1,700 messages/sec takes roughly 53 seconds even with zero new arrivals. This is not a direct p99 calculation, but a clear warning that queuing delay has become unacceptable.

## 4. Where Do Backlogs Form?

```mermaid
flowchart LR
    A[Producer / data source] --> B[Application queue]
    B --> C[Netty outbound buffer]
    C --> D[OS socket send buffer]
    D --> E[Network / TCP flow control]
    E --> F[Socket receive buffer]
    F --> G[Client processes data]
    G -. Slow reading .-> F
    F -. Backpressure propagates .-> E
    E -. Socket writes stall .-> D
    D -. Data waits .-> C
    C -. Needs backpressure .-> A
```

### 4.1. Application Queues

An `ArrayDeque`, worker queue, per-client queue, Reactive Streams buffer, or list of results awaiting `write` can grow **before** Netty ever sees the data. `WriteBufferWaterMark` limits have no direct visibility into these queues. Each layer needs its own size cap, byte budget, or demand mechanism.

### 4.2. Netty's `ChannelOutboundBuffer`

`write(msg)` places data into the outbound write path; `flush()` asks Netty to push buffered writes toward the transport. `writeAndFlush(msg)` combines both. When the socket cannot keep up, pending outbound data accumulates. `Channel.isWritable()` provides a consolidated signal telling producers whether the channel is healthy enough to accept more output.

Netty provides `WriteBufferWaterMark` with **low** and **high** thresholds. When pending outbound bytes exceed the high watermark, the channel can transition to `isWritable() == false`; when drained below the low watermark, it becomes writable again. Two thresholds prevent rapid pause/resume oscillation around a single boundary.

**Distinction to keep in mind:** watermarks are backpressure signals, **not hard memory caps**. If the application keeps writing regardless of `isWritable()`, the queue still grows. Thresholds count pending bytes managed by Netty, not all bytes sitting in the kernel, network, TLS, or application memory.

### 4.3. OS Buffers, TCP, and the Receiver

When a client does not read fast enough, its receive buffer fills and the TCP receive window shrinks. The sender is then throttled on pushing more bytes; OS send buffers and Netty outbound buffers pile up. Slow reading is not always caused by the network: the client may have blocked threads, heavy GC, slow decoding, or intentionally read slowly.

With UDP, there is no equivalent TCP backpressure: datagrams can simply drop in buffers or on the wire. With HTTP/2, you must also account for connection/stream flow control and protocol-layer queues; TCP-level `Channel.isWritable()` does not replace stream-level flow control signals.

## 5. Three Principles for Preventing Buildup

**Principle 1 — Stop at the source.** When downstream cannot keep up, propagate a pause signal back to the data generator or upstream reader. Disabling `AUTO_READ` on a source `Channel` pauses subsequent read events on that channel. Over TCP, pressure gradually propagates via the receive window; data already read or inside the pipeline still needs processing.

**Principle 2 — Bound every queue.** Enforce quotas by bytes, message count, or maximum wait time. Define explicit overflow policies: bounded wait, reject, close connection, or business-valid drops. Never use unbounded queues to hold every message when a receiver stays slow indefinitely.

**Principle 3 — Protect healthy connections.** Isolate resources per connection/tenant so one slow client cannot exhaust direct memory or monopolize the `EventLoop`. Adding `EventLoop`s or threads cannot cure a backlog when ingress rate remains above egress capacity.

## 6. Netty Practice: Detecting and Propagating Backpressure

### 6.1. Configuring Watermarks

Example configuration for child channels of a TCP server:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

// Option configuration snippet; add group/channel/childHandler before binding.
ServerBootstrap bootstrap = new ServerBootstrap();
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
```

Here high is 256 KiB and low is 64 KiB **per channel**. These are illustrative thresholds only: size them according to payload size, concurrent connections, memory limits, and client consumption rates. If 10,000 channels each hold 256 KiB of pending outbound data, those bytes alone total roughly 2.44 GiB; budget total resources and add admission control.

### 6.2. TCP Relay: Throttle Upstream Reads When Downstream Slows

Suppose an application bridges two connected `Channel`s: `upstream` receives `ByteBuf`s and `downstream` writes them to a client. Below are two minimal handlers showing the **data forwarding path** and the **backpressure feedback path**:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.SimpleChannelInboundHandler;

// Attached to the upstream pipeline.
final class ForwardToDownstream extends SimpleChannelInboundHandler<ByteBuf> {
    private final Channel downstream;

    ForwardToDownstream(Channel downstream) {
        this.downstream = downstream;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
        if (!downstream.isActive()) {
            ctx.close();
            return;
        }

        // Handler auto-releases input after channelRead0; retain ownership
        // for the outbound write, and Netty releases it once write completes.
        downstream.writeAndFlush(input.retain())
            .addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    ctx.close();
                }
            });
    }
}

// Attached to the downstream pipeline.
final class PauseUpstreamOnSlowReceiver extends ChannelInboundHandlerAdapter {
    private final Channel upstream;

    PauseUpstreamOnSlowReceiver(Channel upstream) {
        this.upstream = upstream;
    }

    private void syncReadDemand(ChannelHandlerContext ctx) {
        boolean allowRead = ctx.channel().isActive() && ctx.channel().isWritable();

        // Update configuration on the EventLoop owning upstream.
        upstream.eventLoop().execute(() -> {
            if (upstream.isActive()) {
                upstream.config().setAutoRead(allowRead);
            }
        });
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        syncReadDemand(ctx);
        ctx.fireChannelActive();
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        syncReadDemand(ctx);
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        syncReadDemand(ctx);
        ctx.fireChannelInactive();
    }
}
```

When `downstream.isWritable()` becomes `false`, the downstream handler disables automatic reading on `upstream`. Once pending bytes drop past the low watermark, it re-enables `AUTO_READ`. Dispatching onto `upstream.eventLoop()` keeps state mutations on the source channel's event loop, since the two channels may belong to different loops.

This is a **mechanism sketch**, not a production-complete TCP proxy: a real proxy also handles dual-channel lifecycle coordination, half-closes, deadlines, error paths, queue caps, message limits, and shutdown ordering. The forwarder calls `writeAndFlush` per message for readability; under heavy load, consider deliberate `write` batching and `flush` to cut syscalls while keeping wait times bounded.

**Note on `ByteBuf`:** `SimpleChannelInboundHandler<ByteBuf>` auto-releases inbound messages after `channelRead0` by default. Since we pass the same buffer to an outbound write, call `retain()` before transferring ownership; Netty releases the outbound reference when the write completes or fails. If using `ChannelInboundHandlerAdapter` and managing messages manually, follow matching ownership contracts to avoid both leaks and double releases.

### 6.3. What `isWritable()` Does Not Do for You

- It does not block `writeAndFlush` calls. Producers can still keep pushing data when a channel is unwritable.
- It does not bound queues sitting **ahead** of the Netty pipeline, such as `BlockingQueue`s or application event caches.
- It does not guarantee the client read application data; a succeeded write future is not an application ACK.
- It does not make pauses instantaneous: data already in the kernel, pipeline, or scheduled tasks can still continue through.
- It does not fully reflect pressure at HTTP/2 stream, internal TLS, or backend layers; each layer needs appropriate observability.

## 7. When Producers Cannot Be Paused

Some sources cannot be paused, such as real-time external event feeds or broadcasts fanning out to many subscribers. Decisions must then happen at the **queue admission boundary**.

| Data Type | Suitable Behavior | Required Commitment |
| --- | --- | --- |
| Latest-state updates, e.g., device location | Coalesce, keeping latest version per key | Intermediate states may be dropped; attach sequence/version numbers. |
| Telemetry tolerating sample loss | Sample or drop with explicit counters | Distinguish dropped data from non-emitted data. |
| RPC with deadlines | Reject at admission, return explicit overload/timeout | Never wait indefinitely until results lose value. |
| Mandatory business events | Durable queue with quotas, retries, and offset/ack | Design idempotency, deduplication, and storage caps. |
| Real-time video/streams | Drop stale frames or step down bitrate per policy | Prioritize freshness over replaying every frame. |

For an application-managed queue, you can follow this logic:

```text
When a new message arrives:
    if expired -> drop/reject per contract
    if client/tenant quota full -> apply overflow policy
    if channel writable and no backlog -> send
    else -> enqueue into bounded queue (if quota permits)

When channel becomes writable:
    drain gradually from bounded queue, preserving required ordering
    stop draining if channel turns unwritable again or turn quota is exhausted

When dropping/canceling a ByteBuf not handed to Netty:
    release buffer per current ownership
```

When implementing application queues, ensure enqueue/drain operations run sequentially on one executor or under proper synchronization; enforce **byte limits** alongside message counts so large messages cannot bypass quotas. Also cap work per drain turn so one channel does not monopolize the `EventLoop`.

## 8. Observing Root Causes Instead of Only Watching CPU

Tail latency usually comes from multiple waiting periods compounding. A useful dashboard links latency to queues, send rates, and event loop health:

| Measurement Group | Suggested Signals | Diagnostic Meaning |
| --- | --- | --- |
| End-to-end latency | p50, p95, p99, p99.9 histograms by request type and window | Confirms user-facing slowdown; avoids reporting averages alone. |
| Per-stage latency | Queue wait, compute time, enqueue-to-write-complete | Pinpoints which hop contributes the delay. |
| Backpressure | Non-writable channel count, unwritable duration, pause/resume counts | Shows egress lagging behind ingress. |
| Queues | Bytes/messages in app queues, oldest message age, enqueue/dequeue rates | Detects buildup before RAM exhaustion. |
| Overload protection | Reject/drop/coalesce counts, slow-connection closes | Evaluates effectiveness and cost of limiting policies. |
| Resources | Heap/direct memory, GC pauses, event loop lag, per-thread CPU | Separates memory pressure, blocked event loops, and network congestion. |
| Socket / OS | Send queue, retransmissions, RTT, receive window where OS tools support | Confirms slow client/network consumption hypothesis. |

Use histograms that aggregate accurately across buckets/formats over aligned windows; **never average per-instance p99 values** to obtain a service-wide p99. Load tests that send the next request only after the previous finishes can suffer from *coordinated omission*: pausing during stalls omits requests that would have arrived. To evaluate SLOs under load, use independent-schedule generators or appropriate omission correction while also recording rejected/timed-out requests.

Avoid measuring `ChannelOutboundBuffer` by coupling directly to unstable internal APIs. Measure application-owned queues and observe `isWritable()` plus writability-change events; if estimating in-flight bytes, instrument enqueue/write and future completion consistently and document the exact scope.

## 9. Meaningful Test Scenarios

Do not expect `EmbeddedChannel` to fully simulate TCP sockets and OS buffers. It suits unit testing handler logic, state transitions, and `ByteBuf` ownership; testing real slow receivers requires integration tests over real sockets.

1. **Baseline:** healthy clients reading normally under steady load. Record p50/p95/p99, throughput, pending bytes, RSS/direct memory, and active connections.
2. **Single slow reader:** one client reads very little or stops reading for a controlled interval. Verify upstream pauses, queues remain bounded, and healthy clients do not suffer runaway p99.
3. **Many slow clients:** step up the ratio of slow clients. Verify per-connection and global memory quotas, reject/drop counts, and recovery behavior.
4. **Burst traffic:** emit a spike exceeding service rate, then return to normal. Inspect peak queue depth and drain time; a stable system must return to normal queue levels.
5. **Recovery from congestion:** let the slow client resume reading; verify `channelWritabilityChanged` triggers resumption, valid queued messages preserve order, and zero `ByteBuf`s leak.
6. **Processing noise:** test alongside CPU load, GC, large payloads, TLS, and slow-task EventLoop configs. Contrast server bottlenecks against network/client bottlenecks.

Example **hypothetical** test budget: a system targets p99 < 200 ms for healthy clients at target load, at most 1 MiB application queue per client, and zero drops for mandatory messages. These are **product-defined criteria**, not Netty defaults. If all cannot be met simultaneously, revise the protocol/architecture or adjust published SLOs rather than silently raising RAM limits.

## 10. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `writeAndFlush` and ignoring `isWritable()` | Pending bytes balloon toward slow clients | Propagate backpressure, bound producers and queues. |
| Using `Thread.sleep`, `Future.get()`, or blocking I/O on `EventLoop` | Every channel sharing that loop suffers high latency | Use async APIs; offload blocking work to a bounded executor. |
| Using unbounded queues to "buffer safely" | Heap/direct memory exhaustion, rising GC and p99 | Enforce byte budgets, TTLs, admission control, and overflow policies. |
| Treating write-future success as client processing | False delivery reporting, lost business data | Use app-layer ACKs/sequences when delivery guarantees are needed. |
| Tracking only p50 or mean | Completely misses a very slow request cohort | Track p95/p99/p99.9 histograms and deadlines/timeouts. |
| Forgetting `retain` or `release` when passing `ByteBuf` across queues/handlers | Memory leaks or reference count exceptions | Define ownership at every boundary, release on discard, transfer properly. |
| Pausing all clients because one client is slow | Unnecessary throughput drop, cascading failure | Isolate resources and throttle per connection/tenant. |
| Flushing after every tiny message in all cases | Heavy overhead under high load | Batch writes/flushes with bounded delay and size. |

## 11. Runbook When Production p99 Spikes

1. **Verify the measurement:** confirm latency definition, time window, deployed version, and sample count. Cross-check timeouts/rejects with histograms.
2. **Isolate the scope:** does p99 rise across all connections or one subset? Outbound only or inbound too? Only with large payloads, TLS, or high client counts?
3. **Check rate mismatch:** compare enqueue/dequeue rates, pending bytes, duration spent with `isWritable() == false`, message age, and socket send queues.
4. **Inspect `EventLoop`s:** look for blocking callbacks, heavy processing, long queue-drain loops, or overly frequent writes/flushes; check GC and direct memory.
5. **Halt backlog growth:** pause producers where possible, apply quotas/admission caps, and enforce business-appropriate overflow policies.
6. **Re-test with slow clients:** prove queues stay bounded, healthy-client p99 stays within SLO, and resumption preserves ordering and ownership.

## 12. Knowledge Self-Check

**Question 1.** Why can p50 stay low while p99 climbs to seconds?  
**Hint:** a small subset of requests sits in queues, hits slow sockets, or stalls behind `EventLoop` work; the median does not represent this tail.

**Question 2.** Does setting a 256 KiB high watermark guarantee each channel uses at most 256 KiB of RAM?  
**Hint:** no; watermarks control the writable signal for Netty-tracked pending bytes, do not cap other queues/buffers, and do not physically block the application from writing more.

**Question 3.** Why can disabling `AUTO_READ` upstream help shrink downstream backlogs?  
**Hint:** it slows new data entering the pipeline, letting pressure propagate back to the producer/peer; it does not immediately flush data already inside the system.

**Question 4.** Would you apply the same drop policy to real-time location updates and mandatory financial transactions?  
**Hint:** no; state updates can coalesce, whereas mandatory data requires bounded durable storage, confirmations, and retry/dedup handling.

**Question 5.** Does a succeeded write `ChannelFuture` prove the client finished processing the message?  
**Hint:** no; proof of processing requires an application-layer ACK.

## 13. Key Takeaways

Tail latency is a signal of **waiting work** at one or more layers, often surfaced when ingress outpaces service capacity or slow-reading clients appear. Netty offers writability events so producers can pace output, yet the application must still bound queues, pick overflow policies, manage `ByteBuf` ownership, and isolate healthy connections. Consider a solution effective only when slow-receiver tests confirm both **p99** and **memory/backlog** remain under control.
