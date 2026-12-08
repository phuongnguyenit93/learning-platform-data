# Writability State and Outbound Backlog

## 1. Why Observe Channel Writability?

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, we use Netty to build asynchronous TCP/UDP clients and servers working with `EventLoop`, `Channel`, `ChannelPipeline`, codecs, `ByteBuf`, reference counting, TLS, and backpressure. When a server produces data faster than the network or peer read rate allows, unsent outbound data accumulates. Without observability, incidents are often noticed only when latency spikes, direct memory climbs, or connections drop.

For example, a streaming system holds 20,000 WebSocket connections. After clients switch from Wi-Fi to slow cellular networks, the server keeps writing continuously. Several `Channel` instances become **unwritable**; unsent messages retain memory and increase wait times. Operations teams need to know:

1. How many Channels are writable or unwritable?
2. How long do they stay unwritable, and do they recover on their own?
3. How much data is waiting in *application queues* compared to *Netty outbound*?
4. Is the bottleneck a slow network/client, a blocked EventLoop, heavy encoder/TLS CPU, or an over-fast producer?
5. When should we throttle, pause upstream reads, reject requests, or close slow clients?

The lesson **"Writability State and Outbound Backlog"** in the **Observability** chapter focuses on how to **measure, interpret, record metrics, and alert**. Configuring watermarks is only part of the work; proper observation identifies root causes and verifies backpressure policies.

### Expected Outcomes

After this lesson, you will be able to:

- Explain `Channel.isWritable()`, `channelWritabilityChanged(...)`, and the high/low watermark mechanism.
- Distinguish outbound data layers and the exact limitations of each metric.
- Design a metric set covering congested Channels, congestion duration, distance to thresholds, application backlogs, write failures, and event-loop lag.
- Write a writability-monitoring handler that never blocks the EventLoop, never retains `ByteBuf`, and preserves event flow.
- Combine observability with bounded sending policies and test with `EmbeddedChannel`.
- Avoid high-cardinality labels, sensitive payload logging, and mistaking write futures for business ACKs.

## 2. Outbound Data Path: Where Does Data Accumulate?

A message can wait in several places before the peer receives it:

```text
Producer / business service
          │
          ▼
Application queue (if any)     ← App queue bytes / messages
          │
          ▼
Outbound encoder / codec       ← May alter message size
          │
          ▼
ChannelOutboundBuffer          ← WriteBufferWaterMark / isWritable()
          │
          ▼
Transport / socket send buffer ← Kernel queue, TCP send window
          │
          ▼
TCP network / TLS records
          │
          ▼
Receive socket / client application
```

This path is conceptual: `SslHandler` and real outbound codecs may buffer data or perform additional encryption steps before data reaches the transport. Some protocols also maintain separate stream-level queues.

### 2.1. Application Queue

An application-managed `ArrayDeque` or message broker buffer can hold data before `channel.write(...)`. This backlog is **not automatically counted** toward the Channel's watermark. If that queue is unbounded, the Channel can report writable while the application holds gigabytes of data.

Explicitly track `app_queued_messages`, `app_queued_bytes`, and reject/drop/coalesce counts. Measure from **application data ownership**: add when the queue accepts a message, subtract when removed for writing, dropped, or released.

### 2.2. Netty ChannelOutboundBuffer

`ChannelOutboundBuffer` manages outbound messages queued for writing at the transport layer, including unflushed messages and flushed messages not yet completely written. `WriteBufferWaterMark` tracks Netty's estimated pending outbound volume here. Byte counts may include accounting overhead and depend on message/encoder size estimators.

Do not treat this number as:

- Total bytes across all application queues.
- Exact bytes accepted by the socket/kernel.
- Bytes currently in flight on the wire.
- Bytes read or acknowledged by the client application.

Public APIs such as `isWritable()` and `bytesBeforeUnwritable()`/`bytesBeforeWritable()` are valuable for monitoring **state and distance to thresholds**, not for measuring absolute backlog across every layer. Accessing internal structures via `channel.unsafe()` merely to read pending bytes couples instrumentation to implementation details; prefer stable APIs and application-owned metrics.

### 2.3. Socket Send Buffer, TCP, and Client

After Netty flushes bytes down to the socket, the kernel can still hold them awaiting transmission or TCP ACKs. Network conditions, RTT, congestion windows, and client read speed all affect delivery time. A successful write `ChannelFuture` **does not prove the peer application processed the data**.

With TLS, one application request may become multiple TLS records; with WebSocket/HTTP/2, framing and flow control add further layers. Never sum raw byte counts across layers and call it "bytes unreceived by the peer," as counters can refer to different stages of the same payload.

## 3. isWritable, High Watermark, and Low Watermark

### 3.1. Meaning of Channel.isWritable()

`channel.isWritable()` reports whether Netty currently marks the Channel as able to accept more outbound writes, per watermarks and other writability flags. It is an **instantaneous backpressure signal**, not a check that the peer is reading fast enough.

A `Channel` becomes unwritable when pending outbound bytes exceed `highWaterMark`, and returns to writable (due to watermark) only when pending drops below `lowWaterMark`. Having two thresholds creates **hysteresis**, preventing rapid state flapping.

Example:

```java
WriteBufferWaterMark mark =
        new WriteBufferWaterMark(32 * 1024, 64 * 1024);
```

With `low = 32 KiB` and `high = 64 KiB`:

| Illustrative Pending Bytes | Watermark State | Interpretation |
|---:|---|---|
| 12 KiB | Writable | No heavy pressure yet |
| 60 KiB | Writable | Still below high |
| 70 KiB | **Unwritable** | Exceeded high |
| 50 KiB | Unwritable | Not yet below low |
| 32 KiB | Unwritable | Equal to low, not strictly below low |
| 25 KiB | **Writable** | Dropped below low |

The transition conditions are **`pending > high`** and **`pending < low`**. Between the two thresholds, watermark state holds steady. Additionally, another component's writability flag can make `isWritable() == false` even when pending bytes are small.

### 3.2. Do Not Treat isWritable as a Hard Limit

When `isWritable() == false`, Netty **does not automatically reject writes**. If a producer keeps writing, the outbound buffer continues growing. A single oversized message can also push the buffer past the high watermark in one write.

Therefore, when monitoring unwritable Channels, verify that the application **actually throttles or pauses incoming work**, enforces bounded queues, and handles overload explicitly. Watching unwritable Channel counts without measuring producer reaction solves only half the problem.

### 3.3. isWritable Is Also Affected by Other Flags

Other handlers or application code can manage additional writability bits. Consequently:

- `channelWritabilityChanged(...)` announces that **writability state changed**, without guaranteeing high/low watermark was the cause.
- Never attribute every unwritable transition to "slow network" without further evidence.
- Avoid logging "pending exceeded high" solely because `isWritable() == false`.
- To classify causes, instrument layers that know their own policies: application queues, stream flow control, rate limiters, and downstream backpressure signals.

## 4. Two APIs Measuring Distance to Transition

Netty also provides:

- `channel.bytesBeforeUnwritable()`: estimates how many more bytes can be written outbound before the Channel turns unwritable; **returns 0 if already unwritable**.
- `channel.bytesBeforeWritable()`: estimates how many bytes must drain from outbound before the Channel can become writable; **returns 0 if already writable**.

These values support diagnostics and controlled sending, but **are not exact pending byte counts** and cannot substitute for message size limits.

```java
Channel channel = ctx.channel();

boolean writable = channel.isWritable();

long distanceToTransition = writable
        ? channel.bytesBeforeUnwritable()
        : channel.bytesBeforeWritable();

// Do not treat distanceToTransition as total pending bytes.
```

**Practical explanation:** suppose a Channel is writable and `bytesBeforeUnwritable()` is small; the next large burst of messages could flip it unwritable. However, this number can change immediately after observation due to concurrent writes/flushes and relies on size estimates. Never use it to "reserve guaranteed space" for unbounded concurrent writers.

If a Channel is unwritable due to another flag rather than just the watermark, `bytesBeforeWritable()` may not directly reflect the bytes needing to drain. Prefer displaying **current state alongside distance to transition**, rather than giving it misleading names like `pending_bytes_exact`.

## 5. Selecting a Minimal Observability Metric Set

A useful metric set must answer three questions: **extent** (how many Channels), **duration** (how long congested), and **impact** (which queues/latencies/errors are affected).

| Suggested Metric | Type | Meaning |
|---|---|---|
| `netty_channels_active` | Gauge | Active Channel count |
| `netty_channels_unwritable` | Gauge | Currently unwritable Channel count |
| `netty_writability_to_unwritable_total` | Counter | Transitions from writable → unwritable |
| `netty_writability_to_writable_total` | Counter | Recoveries back to writable |
| `netty_unwritable_duration_seconds` | Histogram | Duration of each continuous unwritable episode |
| `netty_bytes_before_unwritable` | Sampled histogram/aggregate gauge | Distance to threshold while writable |
| `netty_bytes_before_writable` | Sampled histogram/aggregate gauge | Distance to recovery while unwritable |
| `netty_app_outbound_queued_bytes` | Gauge | Bytes sitting in the **application's** queue |
| `netty_app_outbound_queued_messages` | Gauge | Messages sitting in the application's queue |
| `netty_outbound_rejected_total` | Counter | Messages rejected due to quotas/backpressure |
| `netty_outbound_dropped_total` | Counter | Messages intentionally dropped by policy |
| `netty_write_failures_total` | Counter | Failed write futures |
| `netty_write_completion_seconds` | Histogram | Duration from write call to future completion |
| `netty_eventloop_lag_seconds` | Histogram | Execution delay of EventLoop tasks/timers |
| `netty_connections_closed_slow_client_total` | Counter | Connections closed under slow-consumer policy |

Metric names are **illustrative conventions**; real systems may follow Micrometer/OpenTelemetry/Prometheus naming conventions. What matters is giving every metric a **clear definition**, unit, and scope.

### 5.1. Useful Grouping Dimensions (Labels)

Low-cardinality labels are generally suitable:

- `service` / `module`: e.g., `RUNTIME_NETWORK_ENGINE_NETTY`.
- `transport`: `tcp`, `websocket`, `http2`.
- `direction` or `operation` when the metric genuinely differs by direction.
- `endpoint_group` or `route_group` from a predefined route set.
- `result`: `success`, `failure`, `rejected`, `timeout`.
- `region` / `instance` when already provided by the observability stack.

**Avoid** `channelId`, `clientId`, IP addresses, correlation IDs, request IDs, or dynamic URIs/paths as Prometheus labels. Across tens of thousands of connections, they cause cardinality explosions. To trace a specific Channel, use **sampled structured logs** or traces with dedicated privacy controls rather than creating a new time series per connection.

### 5.2. Counters, Gauges, and Histograms Are Not Interchangeable

- **Counter:** counts event occurrences; monotonically increases within a process lifetime. Use for state transitions and write failures.
- **Gauge:** reflects current state; must decrement when Channels recover or close to avoid "ghost counts."
- **Histogram:** captures distributions, critical for unwritable durations and write completion; averages can hide tail latency.

If a dashboard only counts transitions to unwritable, a single Channel stuck unwritable for 30 minutes looks "quieter" than a Channel flapping repeatedly. Therefore, **current unwritable Channel count and time spent in that state** are just as important as transition counters.

## 6. Safely Tracking channelWritabilityChanged Events

`ChannelInboundHandlerAdapter.channelWritabilityChanged(...)` is the natural hook for receiving transitions. An observing handler must be **lightweight, nonblocking, and propagate the event** via `ctx.fireChannelWritabilityChanged()` so downstream backpressure handlers do not lose the signal.

### 6.1. Metric Collector Contract

```java
interface WritabilityMetrics {
    void enteredUnwritable();
    void leftUnwritable(long durationNanos);
    void sampledDistance(boolean writable, long bytesBeforeChange);
}
```

A real collector can update `LongAdder`/histograms or record via an observability library. Methods on this interface must be fast and never perform synchronous network calls inside an EventLoop callback.

### 6.2. Per-Channel Handler

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class WritabilityProbe extends ChannelInboundHandlerAdapter {
    private final WritabilityMetrics metrics;

    // Handler is created per Channel; state belongs to its EventLoop.
    private boolean inUnwritableState;
    private long unwritableSinceNanos;

    WritabilityProbe(WritabilityMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        sampleState(ctx.channel());
        ctx.fireChannelActive();
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        sampleState(ctx.channel());
        // Critical: downstream handlers also need this signal.
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        finishOutstandingInterval();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) throws Exception {
        // Guard in case the pipeline removes the handler before Channel close.
        finishOutstandingInterval();
        super.handlerRemoved(ctx);
    }

    private void sampleState(Channel channel) {
        boolean writable = channel.isWritable();
        long now = System.nanoTime();

        if (!writable && !inUnwritableState) {
            inUnwritableState = true;
            unwritableSinceNanos = now;
            metrics.enteredUnwritable();
        } else if (writable && inUnwritableState) {
            inUnwritableState = false;
            metrics.leftUnwritable(now - unwritableSinceNanos);
        }

        long distance = writable
                ? channel.bytesBeforeUnwritable()
                : channel.bytesBeforeWritable();

        metrics.sampledDistance(writable, distance);
    }

    private void finishOutstandingInterval() {
        if (inUnwritableState) {
            inUnwritableState = false;
            metrics.leftUnwritable(
                    System.nanoTime() - unwritableSinceNanos);
        }
    }
}
```

**Why store timestamps using `System.nanoTime()`?** It is suited for **elapsed durations**; avoid `System.currentTimeMillis()` for sub-second intervals because wall clocks can be adjusted. Use a separate wall clock when writing UTC timestamps to logs/audits.

**Why clean up in `channelInactive` and `handlerRemoved`?** A Channel can close while still unwritable without ever emitting a recovery event. Without decrementing the gauge and closing the interval, dashboards will report congested Channels that no longer exist.

**Correctness:** this example assumes the handler runs on the default EventLoop and is not mutated concurrently by another executor. With an `EventExecutorGroup`, keep all state mutations on one defined execution context.

### 6.3. Small Aggregate Collector for Illustration

```java
import java.util.concurrent.atomic.LongAdder;

final class InMemoryWritabilityMetrics implements WritabilityMetrics {
    private final LongAdder activeUnwritable = new LongAdder();
    private final LongAdder enteredTotal = new LongAdder();
    private final LongAdder completedTotal = new LongAdder();
    private final LongAdder completedUnwritableNanos = new LongAdder();

    @Override
    public void enteredUnwritable() {
        activeUnwritable.increment();
        enteredTotal.increment();
    }

    @Override
    public void leftUnwritable(long durationNanos) {
        activeUnwritable.decrement();
        completedTotal.increment();
        completedUnwritableNanos.add(Math.max(0L, durationNanos));
    }

    @Override
    public void sampledDistance(boolean writable, long bytesBeforeChange) {
        // Production: record into a histogram or bounded sampler.
        // Never create a distinct label per Channel.
    }

    long activeUnwritable() {
        return activeUnwritable.sum();
    }

    long transitionsToUnwritable() {
        return enteredTotal.sum();
    }

    long completedIntervals() {
        return completedTotal.sum();
    }

    long totalBlockedNanos() {
        return completedUnwritableNanos.sum();
    }
}
```

The collector is shared across Channels, whereas `WritabilityProbe` is **per Channel**. `LongAdder` handles frequent concurrent updates well, though snapshots across separate fields are not strictly atomic; observability dashboards normally tolerate eventual consistency. To inspect p95/p99 congestion durations, back this with a histogram rather than only total duration as shown here.

## 7. Where to Place the Probe in ChannelPipeline?

With TCP/TLS and a sample codec:

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.ssl.SslContext;

final class ObservedInitializer extends ChannelInitializer<SocketChannel> {
    private final SslContext tlsContext;
    private final WritabilityMetrics metrics;

    ObservedInitializer(SslContext tlsContext,
                        WritabilityMetrics metrics) {
        this.tlsContext = tlsContext;
        this.metrics = metrics;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();

        p.addLast("tls", tlsContext.newHandler(ch.alloc()));

        // Detect and record Channel writability changes.
        p.addLast("writabilityProbe", new WritabilityProbe(metrics));

        p.addLast("frameDecoder",
                new LengthFieldBasedFrameDecoder(
                        64 * 1024, 0, 4, 0, 4));
        p.addLast("frameEncoder", new LengthFieldPrepender(4));

        p.addLast("business", new BusinessHandler());
    }
}
```

`BusinessHandler` represents an application-supplied business handler omitted from the example. `SslContext` is pre-configured with certificates/trust and reused; `SslHandler` is instantiated per Channel.

`channelWritabilityChanged` is an inbound event propagating from head to tail; placing the probe after TLS and before the business handler ensures both the probe and business handler receive it. More important than exact placement is **never swallowing/blocking the event**, **never bypassing outbound encoders/TLS**, and **never letting monitoring handlers mutate business state**.

**Note:** the example uses length-field framing to reinforce that TCP is a byte stream; message boundaries do not depend on `flush()` or `isWritable()`.

## 8. Measuring Application Backlogs Honestly

`Channel.isWritable()` has no visibility into messages sitting in an application queue outside the Channel. You must instrument application-owned queues explicitly.

### 8.1. Byte-Counting Rules with ByteBuf

Assume a `Deque<ByteBuf>` queue:

- When admitting a buffer into the queue: increment `queuedMessages` and add `readableBytes()` to `queuedBytes`.
- When dequeuing a buffer for `ctx.write(...)`: decrement counters **at the moment ownership transfers**.
- On drop/timeout/Channel close: decrement counters and `release()` if the queue still owns the buffer.
- On rejection before queueing: **do not** increment queue gauges; the caller retains or releases the buffer per contract.

```java
// Pseudocode illustrating state running solely on the Channel EventLoop.
boolean enqueue(ByteBuf data) {
    int size = data.readableBytes();

    if (size > MAX_MESSAGE_BYTES ||
            size > MAX_QUEUE_BYTES - queuedBytes) {
        rejectedTotal++;
        return false; // Caller still owns data.
    }

    queue.addLast(data);
    queuedBytes += size;
    queuedMessages++;
    return true;
}

void handOffOne(ChannelHandlerContext ctx) {
    ByteBuf next = queue.removeFirst();
    queuedBytes -= next.readableBytes();
    queuedMessages--;

    // After write, the outbound pipeline owns ByteBuf.
    ctx.write(next);
}
```

This snippet **illustrates ownership**, not a complete queue class. `MAX_MESSAGE_BYTES`/`MAX_QUEUE_BYTES` and counter fields must be declared in a real implementation. Always check `channel.isWritable()`, bound items per drain pass, and call `flush()` at appropriate points.

### 8.2. Avoiding Double-Counting

When a queue pops a message to write it, that message moves from `app_queued_bytes` into Netty's outbound buffer. Summing both metrics into a single "total unsent" figure without clarifying timing and encoding overhead can miscount the same data at two adjacent stages.

Prefer displaying charts **by layer**:

```text
Application queue bytes ──► Netty writability/bytes-to-threshold
          │                           │
          │                           ▼
          └────────────► Transport write completion latency
                                      │
                                      ▼
                              Peer ACK/business latency
```

For every metric, document exactly "where counting starts, when it ends, and which object holds ownership."

## 9. Tracking Write Futures and Write Wait Time

`Channel.write(...)` and `writeAndFlush(...)` return a `ChannelFuture`. A listener records:

- Did the write fail?
- How long did the write take by Netty's definition?
- Do latency spikes coincide with the Channel being unwritable?

Helper example:

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;

static ChannelFuture observedWrite(
        Channel channel, Object response, WriteMetrics metrics) {

    long startedNanos = System.nanoTime();
    ChannelFuture future = channel.writeAndFlush(response);

    future.addListener((ChannelFutureListener) completed -> {
        long elapsed = Math.max(0L, System.nanoTime() - startedNanos);

        metrics.observeWriteCompletion(elapsed, completed.isSuccess());
        if (!completed.isSuccess()) {
            metrics.incrementWriteFailure();
        }
    });

    return future;
}

interface WriteMetrics {
    void observeWriteCompletion(long durationNanos, boolean success);
    void incrementWriteFailure();
}
```

*This snippet focuses on instrumentation; choose the write call site carefully so responses pass through protocol encoders and `SslHandler`. `response` must be a message type understood by the pipeline.*

**What you must not infer:** when a write future succeeds, Netty has completed the write per transport semantics, **not necessarily that the peer processed the data**. For delivery guarantees, implement application-layer ACKs, correlation IDs, and matching timeouts.

**Instrumentation cost:** attaching a listener to every tiny write can add significant overhead. Consider batching, sampling, or recording inside a shared outbound handler; measure the overhead of observability itself. Never log `ByteBuf` contents inside a write listener.

## 10. Distinguishing Socket Congestion from a Blocked EventLoop

A Channel staying unwritable for a long time does not alone prove the network is slow. The EventLoop might be starved for write processing time, codecs might be heavy, producer queues might be surging, or TLS encryption might be CPU-bound.

| Observed Symptom | Possibilities to Check |
|---|---|
| Unwritable rising, event-loop lag normal, slow peer | Network or slow client reader, outbound backlog |
| Unwritable rising **alongside** event-loop lag | EventLoop may be busy/blocked, preventing timely write progress |
| App queue growing while few Channels unwritable | Producer queue or drain logic stuck; not handing off to Channel |
| Write future latency up while outbound backlog low | Check executors, codecs, flush policy, and measurement points |
| Pending not dropping after flush | Congested network/socket, slow peer, or writes not making progress |
| Many Channels congested together on one EventLoop | Investigate blocking/CPU tasks on the EventLoop and shared bottlenecks |
| High rejections for only one tenant/route | Rate limit, burst, or per-tenant/route quota policy |
| HTTP/2 stream stalled while parent Channel writable | Stream/connection-level flow control; add protocol metrics |

### 10.1. Measuring Event-Loop Lag

One approach schedules a periodic task on the EventLoop and compares actual run time against expected deadline. If callbacks are delayed, event-loop lag climbs. Measure with a monotonic clock and bounded rescheduling; **never spawn an extra timer per packet or per write**.

Pseudocode:

```java
// Run via a controlled, nonblocking utility/handler.
long scheduledFor = System.nanoTime() + intervalNanos;

eventLoop.schedule(() -> {
    long lag = Math.max(0L, System.nanoTime() - scheduledFor);
    metrics.observeEventLoopLag(lag);
    // Schedule next round if still running.
}, intervalNanos, TimeUnit.NANOSECONDS);
```

Lag shows scheduler delay, not its own cause. When suspecting a blocked EventLoop, inspect flame graphs, thread dumps, profiling/JFR, pending task counts, and code calling `sleep()`, `sync()`, blocking JDBC, or heavy CPU loops.

### 10.2. Flush Policy Affects Observation

`write(...)` enqueues messages outbound without necessarily requesting a flush; `flush()` lets Netty attempt writing to the transport. If an application batches writes **without a deadline**, pending bytes can grow even on a healthy network.

During diagnosis, collect **time from write to flush**, flush frequency, batch sizes, and write future latency. Do not try to fix outbound congestion by flushing in a busy loop while the Channel is unwritable.

## 11. Specifics of TLS, HTTP/2, WebSocket, and UDP

### 11.1. TLS

`SslHandler` encrypts plaintext into TLS records and manages handshake/shutdown state. TLS encryption alters data sizes and buffer counts. Never use application payload length as an exact estimate of ciphertext pending on the wire.

Track TLS handshake latency/failures, active-but-not-ready channels, and write latency along the TLS path. A TCP-active connection whose TLS handshake has not completed should not be grouped as "ready for business messages."

### 11.2. HTTP/2

HTTP/2 multiplexes many streams onto a single TCP/TLS Channel. `Channel.isWritable()` reflects the parent Channel; an individual stream can be throttled by an **HTTP/2 flow-control window** even when the parent remains writable.

Add visibility into:

- Active streams and stream write wait durations.
- Flow-control windows/pending bytes at stream and connection levels, aggregated.
- Per-stream response queues if the application maintains separate queues.
- Protocol/stream reset errors and response timeouts.

Never attach per-stream-ID metric labels due to extreme cardinality; use sampled tracing to debug individual requests.

### 11.3. WebSocket

Long-lived WebSocket connections are prone to slow consumers. After TLS and HTTP Upgrade complete, `TextWebSocketFrame`/`BinaryWebSocketFrame` frames flow through the outbound pipeline; writability is measured at the Channel level. One slow client can accumulate many pending frames.

Define clear policies:

- Bound outbound queues per client.
- Alert on sustained unwritable duration.
- For replaceable events, coalesce or drop according to business rules.
- For guaranteed-delivery messages, never drop silently; switch to durable queues/ACKs or close the connection with explicit status.
- Ensure control frames, Ping/Pong/Close, and graceful shutdown are not starved indefinitely behind business data queues.

### 11.4. UDP

UDP lacks TCP's stream model and identical kernel send-buffer semantics. `DatagramChannel` still exposes Netty's outbound APIs, yet **you must not interpret UDP writability identically to TCP slow-consumer detection**. UDP datagrams can be lost, reordered, or dropped by network/kernel; track send failures, datagram rates, packet sizes, and application retries/loss/ACKs (if supported by the protocol) instead of relying solely on `isWritable()`.

## 12. Meaningful Dashboards and Alerts

Suggested dashboard layout for a Netty server:

| Dashboard Row | Panels | Question |
|---|---|---|
| Connection overview | Active Channels; count/ratio unwritable | Is impact wide or localized? |
| Congestion duration | p50/p95/p99 duration; open episode count | Are stalls brief or sustained? |
| Application backlog | Queue bytes/messages, rejections/drops | Is an unbounded queue growing? |
| Transport writes | Write failures, completion latency, flush rate | Are writes making progress? |
| EventLoop | Lag, thread CPU, busy/blocking diagnostics | Is the bottleneck I/O or threads? |
| TLS & protocol | Handshake failures; HTTP/2 stream waits; WebSocket slow clients | Where are protocol-specific bottlenecks? |
| Resources | Heap/direct memory, GC, open connections | Is the system nearing resource budgets? |

Example alerting rules **for calibration reference**, not rigid thresholds:

1. Unwritable Channel ratio climbs alongside p99 write completion latency for several minutes.
2. `app_queued_bytes` grows steadily and rejection rate starts rising.
3. A significant percentage of Channels remain unwritable longer than the message delivery SLA.
4. Event-loop lag exceeds latency budget alongside growing outbound queues.
5. Direct memory climbs while processed message throughput does not increase proportionally.

When writing alerts, use **time windows** and minimum traffic thresholds to prevent noise. Never alert merely because one Channel flips unwritable for a few milliseconds: that is normal backpressure behavior.

### 12.1. Example Prometheus Queries

Assuming the exporter exposes the example metrics from Section 5, **illustrative** expressions:

```promql
# Total currently unwritable Channels
sum(netty_channels_unwritable)

# Unwritable Channel ratio, guarded against zero denominator
sum(netty_channels_unwritable)
/
clamp_min(sum(netty_channels_active), 1)

# Rate of transitions to unwritable over 5 minutes
sum(rate(netty_writability_to_unwritable_total[5m]))

# Write failure rate over 5 minutes
sum(rate(netty_write_failures_total[5m]))
```

If exporting unwritable duration as a Prometheus classic histogram:

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(netty_unwritable_duration_seconds_bucket[5m])
  )
)
```

Note that the histogram only reflects **completed congestion episodes**. A Channel stuck unwritable for 30 minutes has not finished its interval and will not appear in the completion histogram; pair it with an active-unwritable gauge and, if needed, track **age of currently open intervals**. If your tooling uses native histograms or different formats, adjust queries accordingly.

## 13. Security and Instrumentation Cost

Observability itself introduces risks:

- **Never log payloads:** outbound `ByteBuf` data can contain tokens, PII, or TLS-decrypted messages. Instrumentation should record only lengths, states, durations, and normalized error codes.
- **Never use synchronous logging on the EventLoop:** network calls, synchronous disk writes, or formatting stack traces on every write can stall the exact loop you are measuring.
- **Never retain Channels/`ByteBuf` indefinitely:** metric registries keyed by Channel objects without cleanup on close cause memory leaks.
- **Avoid high-cardinality metrics:** per-Channel labels bloat metric backend RAM and scrape cost.
- **Avoid severely biased sampling:** sampling only successful messages misses tail latencies and errors on slow clients.
- **Keep accounting idempotent:** when handlers are removed or Channels close, decrement gauges once; never go negative.
- **Isolate business logic from metrics:** metric exporter failures must not drop client responses unless an explicit mandatory audit requirement dictates otherwise.

To investigate a specific connection, log a bounded-retention **correlation ID** in sampled, access-controlled logs; avoid turning that ID into a global metric label.

## 14. Testing with EmbeddedChannel

`EmbeddedChannel` lets you verify handler logic and writability signals without real sockets. For watermark tests, queue unflushed outbound messages to push pending bytes above the threshold, then flush to observe recovery.

### 14.1. Testing State Transitions and Cleanup

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class WritabilityProbeTest {
    @Test
    void recordsUnwritableInterval() {
        InMemoryWritabilityMetrics metrics =
                new InMemoryWritabilityMetrics();
        EmbeddedChannel ch = new EmbeddedChannel(
                new WritabilityProbe(metrics));

        ch.config().setWriteBufferWaterMark(
                new WriteBufferWaterMark(128, 256));

        try {
            // Unflushed write: outbound pending exceeds high watermark.
            ByteBuf data = Unpooled.buffer(512).writeZero(512);
            ch.write(data);
            ch.runPendingTasks();

            assertFalse(ch.isWritable());
            assertEquals(1L, metrics.activeUnwritable());
            assertEquals(1L, metrics.transitionsToUnwritable());

            // Flush causes EmbeddedChannel to accept outbound, draining pending.
            ch.flush();
            ch.runPendingTasks();

            assertTrue(ch.isWritable());
            assertEquals(0L, metrics.activeUnwritable());
            assertEquals(1L, metrics.completedIntervals());

            ByteBuf outbound = ch.readOutbound();
            assertNotNull(outbound);
            outbound.release();
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

**Test limitation:** in `EmbeddedChannel`, the transport is simulated and usually consumes outbound buffers immediately on flush, unlike real sockets. These assertions prove event/state wiring in a minimal harness; they do not prove behavior under full kernel send buffers, TLS overhead, or real network jitter.

Netty's pending values also depend on size estimators and per-entry overhead. Choose payloads clearly larger than `high` to avoid sensitivity to a few odd bytes.

### 14.2. Testing Channel Close While Still Unwritable

Add tests that:

1. Write outbound data exceeding `high`.
2. Assert gauge `activeUnwritable == 1`.
3. Close the Channel before flushing (or remove the handler in another test case).
4. Assert the gauge returns to 0 and the interval finishes **once**.
5. Release remaining `ByteBuf` instances via `finishAndReleaseAll()`.

When calling `readOutbound()`, the test takes ownership of that `ByteBuf` and must `release()` it. Never release a buffer right after `ch.write(buf)` unless ownership has been returned to the test.

### 14.3. Observability Test Matrix

| Scenario | What to Verify |
|---|---|
| Initially writable | Unwritable gauge = 0 |
| Exceeds high watermark | Enter counter increments and unwritable gauge increments |
| Pending drops but not below low | Does not emit premature recovery |
| Pending drops below low | Recovery counter increments and duration is recorded |
| Channel closes while unwritable | No ghost gauge count; interval completes once |
| Handler removed while unwritable | Cleanup is idempotent, no double-decrement |
| Callback outside EventLoop | Appropriate scheduling/synchronization rules followed |
| App queue full | `queued_bytes` stays capped under quota; reject counter increments |
| Write future fails | `write_failures_total` increments; raw payload not logged |
| Write without flush | Not misclassified as network failure before flush occurs |
| HTTP/2 stream blocked | Stream-level metrics show congestion even while parent is writable |
| Many concurrent Channels | No per-client labels created; aggregate metrics accurate |

## 15. Integration Testing and Investigating a Slow Consumer

In an integration environment with real TCP sockets, run a Netty server emitting paced data and a very slow-reading client. Steps:

1. **Baseline:** fast peer, steady message rate; measure Channel writability, throughput, write completion latency, and app queue.
2. **Throttled client:** client deliberately reads slowly; ramp outbound load under limits until writability turns `false`.
3. **Backpressure activation:** once unwritable, producer pauses/throttles and the application stops enqueuing unbounded messages.
4. **Stable pressure:** observe pending and app queues stay within budget, event-loop lag stays controlled, and zero leaks occur.
5. **Recovery:** client resumes reading; Channel recovers writability, producer resumes within rate limits without duplicates or reordering.
6. **Timeout:** a client stops reading completely; verify slow-client close policy and metric/state cleanup.
7. **Concurrent load:** thousands of Channels with only a subset slow; verify fast clients are not degraded by shared resource exhaustion.

When an alert fires, follow this diagnostic tree:

```text
Unwritable Channels rising?
       │
       ├── Yes: does the app pause writes and bound queues?
       │          │
       │          ├── No: fix backpressure/admission
       │          └── Yes: check peer/network, flush, and EventLoop lag
       │
       └── No: is the app queue still growing?
                  │
                  ├── Yes: producer/queue/drain wiring is broken
                  └── No: investigate codecs, downstream/ACKs, and metrics
```

Never react reflexively by raising `highWaterMark`. Raising watermarks usually just allows buffering more data, increasing latency and direct memory usage. Identify the bottleneck first, then re-measure under a representative workload.

## 16. Common Misconceptions

| Misconception | Accurate Explanation |
|---|---|
| "`isWritable() == true` means the peer received everything" | Reflects only Channel writability, not an ACK |
| "Unwritable always means a slow network" | Can also stem from a busy EventLoop, encoder/TLS, other writability flags, or flush policy |
| "High watermark is a hard limit" | Netty can still accept writes past the threshold; producers must stop |
| "`bytesBeforeWritable()` is total absolute backlog" | It is distance to transition, not total pending data |
| "Watermarks include application queues" | Application-managed queues need their own metrics |
| "One write = one TCP packet" | TCP is a byte stream; flushes/packets/ACKs are not 1:1 |
| "Transition counter to unwritable suffices to measure stalls" | Also need current gauge and duration |
| "Interval histograms show all stuck Channels" | Unfinished intervals do not appear in completion histograms |
| "Every write should log byte payloads for debugging" | Exposes sensitive data and adds overhead |
| "Using channelId as a Prometheus label is convenient" | Cardinality explodes, inflating RAM and cost |
| "Closing the Channel auto-decrements custom gauges" | Instrumentation must clean up in the right lifecycle hooks |
| "Flushing repeatedly fixes outbound congestion" | If peer/network is slow, flushing creates no extra capacity |
| "HTTP/2 parent writable means all streams are writable" | HTTP/2 has independent per-stream flow control |

## 17. Practice Exercise

**Scenario:** a Netty gateway serves 15,000 WSS connections streaming telemetry. Each client has a bounded outbound queue, TLS is handled by `SslHandler`, and some mobile clients are slow. The service begins showing rising p99 latency and high direct memory. The existing dashboard only exposes `active_connections`, leaving the root cause unclear.

Design requirements:

1. Diagram the outbound path from the application queue to `SslHandler`, transport, and peer. Identify where data can wait and why counts across layers must not be summed blindly.
2. Define six to ten core metrics with names, units, types, increment/decrement points, and label cardinality limits.
3. Write a `ChannelInboundHandlerAdapter` tracking `channelWritabilityChanged` and durations; explain cleanup on Channel close.
4. Choose low/high watermarks suited to connection count and message sizes, while protecting the application queue with byte/message quotas.
5. When a client stays unwritable for too long, describe policies to pause the producer, drop/coalesce when permitted, or disconnect cleanly.
6. Propose how to measure write future latency and explain why it is not an application ACK.
7. Add event-loop lag and flush-frequency checks to distinguish network slow consumers from blocked handlers.
8. Write `EmbeddedChannel` tests for state transitions and closing while unwritable.
9. Design a load test with a slow reader, recovery, and disconnect, comparing metrics before and after tuning.
10. Sketch a dashboard with two alerts, explaining how to prevent noisy pages when Channels flip unwritable for only a few milliseconds.

**Passing criteria:** metrics have honest definitions; no per-client labels; no EventLoop blocking; no `ByteBuf` leaks; under slow clients, queues stay bounded and fast clients remain healthy; recovery is demonstrated via tests.

## 18. Summary

- `Channel.isWritable()` is the Channel's **current backpressure signal**; it does not mean the peer received or ACKed data.
- `channelWritabilityChanged(...)` instruments **state transitions**; track both a current gauge and **unwritable duration**, and clean up gauges when the Channel closes or the handler is removed.
- `bytesBeforeUnwritable()` and `bytesBeforeWritable()` measure **distance to state transition**, not absolute backlog bytes.
- Outbound data can queue in application queues, Netty outbound buffers, encoders/TLS, kernel buffers, or protocol streams; **measure each layer per its contract** and avoid double-counting.
- Combine Channel metrics with queue bytes, write future latency, flush policy, EventLoop lag, direct memory, and protocol flow control to find root causes.
- Watermarks do not enforce write limits automatically; pair bounded queues, admission control, producer throttling, and explicit slow-consumer policies.
- Keep instrumentation overhead and cardinality low; never log sensitive data or block the EventLoop.
- Use `EmbeddedChannel` to prove state/callback logic; use real TCP/TLS tests to prove load and network behavior.

### References

- [Netty 4.1 — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html)
- [Netty 4.1 — ChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html)
- [Netty 4.1 — ChannelOutboundBuffer](https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html)
- [Netty 4.1 — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html)
- [Netty 4.1 — ChannelConfig](https://netty.io/4.1/api/io/netty/channel/ChannelConfig.html)
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty 4.1 — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html)
