# What Is Backpressure and Where Data Can Accumulate in Netty

> **Chapter:** Load Control  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Context:** Building asynchronous network clients/servers with Netty using `Channel`, `EventLoop`, pipeline, codec, `ByteBuf`, and TCP/UDP, HTTP, WebSocket, or TLS protocols.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **backpressure** in terms of the relationship between data generation rate and data consumption rate.
2. Identify the places where data, tasks, or requests can **accumulate** along the entire path of a Netty system.
3. Distinguish between **backpressure**, **buffering**, **rate limiting**, **load shedding**, and **flow control**.
4. Use `Channel.isWritable()`, `WriteBufferWaterMark`, `channelWritabilityChanged()`, and `AUTO_READ` according to their exact semantics.
5. Design bounded load-control points, handle data when full, avoid blocking the `EventLoop`, and manage the `ByteBuf` lifecycle.
6. Define metrics and test scenarios to detect bottlenecks and verify that memory and latency do not grow unboundedly.

## 2. What Is Backpressure?

**Backpressure** is a mechanism for a slow consumer to signal back to a producer or upstream component that it **should not continue pushing data at the current pace**. The goal is to keep the amount of pending data within manageable limits.

For example: a server receives 1,000 events/second, while the downstream processing service can only complete 400 events/second. If all events continue to be placed into an unbounded queue, the backlog grows by about 600 events/second.

```text
Producer:      1,000 events/second ──────────┐
                                             ├── Queue grows
Consumer:        400 events/second ──────────┘

Backlog growth: 1,000 − 400 = 600 events/second

After 20 seconds, if rates stay constant and the queue starts empty:
600 × 20 = 12,000 pending events
```

If each event has a 2 KiB payload, the additional payload alone is around **23.4 MiB**, excluding Java object metadata, buffers, TLS, TCP, and other memory.

An approximate representation for a time interval `Δt` is:

\[
\Delta Q \approx (\lambda - \mu) \times \Delta t
\]

Where `Q` is the pending amount, `λ` is the arrival rate, and `μ` is the consumption rate. When `λ > μ` continuously, an unbounded queue grows forever. When rates fluctuate over time, you need to consider accumulation over each interval and the impact of bursts.

**Buffering** can absorb short bursts. **Backpressure** is the signal and action that helps the system *regulate how much data is admitted*, avoiding using buffers as unbounded storage.

### 2.1. Three States to Distinguish

| Scenario | Symptom | Appropriate Action |
| --- | --- | --- |
| Short burst | Queue grows then drains quickly | Use a **bounded** buffer to absorb |
| Sustained overload | Queue and latency grow continuously | Throttle the producer, reject load, or reduce data |
| Consumer completely stalled | No progress, data piling up | Timeout, close the connection, failover, or reroute processing |

If the producer cannot slow down, backpressure still needs to be paired with an **on-full** policy: rejecting, dropping non-critical data, coalescing updates, offloading to durable storage, or disconnecting according to business requirements.

## 3. Where Can Data Accumulate in a Netty Application?

Netty operates asynchronously, but asynchronous **does not mean bufferless**. Data can pile up across multiple layers, including places the application does not directly see.

```mermaid
flowchart TD
    A[Client / Producer] --> B[OS TCP receive buffer]
    B --> C[Netty inbound - ByteBuf / decoder cumulation]
    C --> D[Handler / EventLoop task queue]
    D --> E[Worker queue / DB / broker]
    E --> F[Application generates response]
    F --> G[Application outbound queue]
    G --> H[Netty ChannelOutboundBuffer]
    H --> I[TLS and TCP send buffer]
    I --> J[Consuming client]
    K[Overload at any stage] -. increases upstream pending .-> C
    K -. increases upstream latency .-> G
```

The diagram illustrates *possible* scenarios. Not every service has all of these queues, and TLS does not always create a separate queue; exact buffering locations depend on the pipeline, transport, and configuration.

### 3.1. Map of Accumulation Points

| Accumulation Point | Why It Appears | Signals/Limits to Check |
| --- | --- | --- |
| **OS TCP receive buffer** | Application reads from the socket slowly | Read rate, TCP receive window, socket buffer |
| **Inbound `ByteBuf`/decoder cumulation** | Not enough bytes to decode a frame yet, or consumer processes slowly | Cumulation capacity, frame/message size limits |
| **Aggregator** (HTTP/WebSocket) | Merging multiple chunks/frames into one message | `maxContentLength`; number of connections currently aggregating |
| **EventLoop task queue** | Tasks are submitted faster than the EventLoop executes them | Task latency, pending task count, EventLoop occupancy time |
| **Executor/worker queue** | Blocking/CPU-heavy work offloaded to a thread pool | Queue length, active threads, rejection count |
| **DB/broker/downstream service** | Downstream dependency completes requests slowly | In-flight requests, connection pool, timeouts, retry backlog |
| **Per-channel application queue** | Data waiting for permission to write | Byte count, item count, message age, drop/reject |
| **Netty outbound buffer** | Calling `write()` faster than the transport can send | `isWritable()`, `bytesBeforeWritable()`, high/low watermarks |
| **TLS/encoder buffer** | Data transformation may retain additional memory | Memory pressure, record size, handler configuration |
| **OS TCP send buffer** | Network or peer reads slowly | Socket buffer, throughput, retransmissions, RTT |
| **Downstream client** | Client renders, persists, or reads from the socket slowly | Client ACK, application lag, disconnect |

Some queues in the table are managed by **Netty**, while others are managed by the **application**, the operating system, or downstream dependencies. There is no single Netty switch that automatically bounds all of them.

### 3.2. Why Monitoring Heap Alone Is Not Enough

- `ByteBuf` can use **direct memory** outside the Java heap.
- `ChannelOutboundBuffer` can hold references to objects/`ByteBuf` instances already passed to `write()` but not yet completed.
- The SSL engine, allocator, socket buffers, worker queues, and dependency framework memory consume their own resources.
- Even before RAM spikes sharply, a system can degrade due to **queue latency** or thousands of waiting tasks.

Therefore, monitor **bytes, item counts, item age, and wait times** at every layer, not just requests/second.

## 4. Backpressure Mechanisms Across Different Layers

| Mechanism | Who Sends the Signal? | Who Needs to React? | What Happens If Ignored? |
| --- | --- | --- | --- |
| TCP flow control | TCP receiver advertises receive window | TCP sender | OS keeps limiting the window; the application may accumulate outbound data |
| Netty outbound writability | `Channel.isWritable()` changes state | Producer/handler writing to the channel | `write()` can still be called; Netty backlog grows |
| Netty inbound read control | Application toggles `AUTO_READ` or calls `read()` | Netty channel read loop | When reads slow down, bytes can still wait in TCP/OS and already-read buffers |
| Application demand | Consumer grants quota/credit/ACK | Upstream producer | Application queues or intermediary systems bloat |
| Queue bound + rejection | Application enforces byte/count limits | Request/message ingestion layer | Without an on-full policy, uncontrolled errors or data loss occur |

**Backpressure is end-to-end when the signal reaches the source generating the load.** If you only stop reading on one channel while an upstream producer keeps pushing messages into an unbounded executor, the data simply shifts to accumulate elsewhere.

### 4.1. Distinguishing Easily Confused Concepts

- **Backpressure:** throttling based on **current consumption capacity**. For example: pausing new message delivery when the queue is full.
- **Rate limiting:** enforcing a fixed or policy-based threshold, such as 200 requests/second per API key; protects against load but does not automatically track consumer lag.
- **Buffering:** holding data temporarily to smooth bursts; dangerous if unbounded.
- **Load shedding:** intentionally rejecting or dropping part of the load to protect the system when overwhelmed.
- **Flow control:** mechanisms managing in-flight or permitted data transmission, such as the TCP receive window or HTTP/2 flow-control window.

These mechanisms complement each other: you can use rate limiting at ingress, backpressure in the pipeline, bounded queues, and load shedding when limits are reached.

## 5. Outbound Backpressure: Netty Writes Faster Than the Network

Suppose a `Channel` continuously calls `writeAndFlush()` to send data to a client on a weak network. Writes may be queued in Netty's outbound buffer; `ChannelFuture` represents the result of an asynchronous write, **not a business-level ACK from the client**.

Netty uses `WriteBufferWaterMark` to determine when a channel is considered writable. Two thresholds (high/low) create hysteresis:

```text
Pending bytes
    ^
256K|           /─────  Channel reports unwritable
    |          /
    |         /
 64K|         \__________  When dropping below low, writable again
    +----------------------------------------------> time

High watermark: signal to stop pushing more data
Low watermark: signal that data pushing may resume
```

The diagram only illustrates the direction of change, not every exact real-world transmission scenario.

### 5.1. Configuring Watermarks

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

// When configuring ServerBootstrap:
ServerBootstrap bootstrap = new ServerBootstrap();
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);

// Group/channel/childHandler components must be
// configured next in a complete server program.
```

`childOption` applies to child channels accepted by the server; do not confuse it with `option` on the listening/server channel. You can configure a specific `Channel` via `channel.config().setWriteBufferWaterMark(...)`.

Keep in mind:

1. `Channel.isWritable()` reflects the ability to write to the outbound buffer, also taking other configured writability flags into account.
2. When exceeding the **high watermark**, Netty can mark the channel **unwritable**; when pending bytes drop below the **low watermark**, it can become writable again.
3. **Watermarks are not a hard cap.** You can still call `write()` when a channel is unwritable; a single large write can also exceed the threshold.
4. Do not assume pending bytes measure **all** RAM of a connection: data in application queues, TLS, the kernel, or the client is not fully accounted for here.

### 5.2. Receiving the Signal and Throttling the Producer

Example of a handler signaling pause/resume to a message source dedicated to the channel:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

interface MessageSource {
    void pause();
    void resume();
}

final class OutboundPressureHandler extends ChannelInboundHandlerAdapter {
    private final MessageSource source;

    OutboundPressureHandler(MessageSource source) {
        this.source = source;
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        if (ctx.channel().isWritable()) {
            source.resume();
        } else {
            source.pause();
        }
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        source.pause();
        ctx.fireChannelInactive();
    }
}
```

The example focuses on **the signal**. `MessageSource.pause()/resume()` must be implemented non-blockingly, be able to bound already-accepted messages, and respect state-owning thread rules. One channel temporarily becoming unwritable **does not mean** all other clients must stop. If a source is shared across multiple channels, demand must be coordinated per subscriber.

An easily forgotten detail: when `pause()` is called, the producer may already have sent a few tasks/messages that are in flight toward the handler. The pause signal does not automatically cancel those messages. The application must enforce **quota at admission**, before enqueuing more tasks.

### 5.3. Application-Owned Queues Still Need Bounds

If the channel is unwritable, you can hold messages in a temporary application queue, while setting all of the following:

- **Byte limit:** prevents a few large messages from exhausting memory.
- **Item count limit:** prevents hundreds of thousands of small messages from creating object overhead.
- **Age/latency limit:** avoids sending stale information, especially for real-time state data.
- **On-full policy:** fail fast, close slow clients, drop or coalesce by **business message unit** if allowed, or offload processing to durable storage.

Do not place an unbounded queue *before* `EventLoop.execute(...)` and only check quota when the task runs: the EventLoop task queue can already bloat before the check code executes. When receiving from multiple threads, enforce the quota at admission **before scheduling**, and release the quota upon completion/cancellation.

## 6. Inbound Backpressure: The Application Processes Slower Than Data Is Read

Netty provides the `AUTO_READ` mode on `ChannelConfig`. When auto-read is enabled, Netty proactively continues reading data from the transport according to the channel's mechanism. When the application has no remaining capacity to process inbound data, auto-read can be paused.

```java
// When downstream is overloaded:
ctx.channel().config().setAutoRead(false);

// After downstream recovers:
ctx.channel().config().setAutoRead(true);
```

**Understand the limits of this operation:**

- `setAutoRead(false)` reduces or stops **new proactive reads initiated by Netty**; it does not discard `ByteBuf` instances or already-decoded messages sitting in the pipeline.
- Data can continue arriving and waiting in the OS **TCP receive buffer**; in-progress reads may also complete.
- Protocols with heartbeats, control frames, or timeouts still need an appropriate handling strategy, as pausing reads for too long can affect the connection.
- Toggling `AUTO_READ` for inbound **does not directly stop a producer writing outbound** on that connection.
- With UDP, there is no TCP receive window to automatically slow down the sender; the receiver must rate-limit traffic or apply application-protocol throttling where possible.

### 6.1. Illustration with a Work Queue

Suppose a handler receives requests and dispatches them to a worker pool for processing. When pending work exceeds a high threshold, pause reading. When it drops below a low threshold, resume:

```text
Inbound request
     |
     v
Check quota / bounded queue
     |
     +-- if pending >= HIGH -> setAutoRead(false)
     |
     v
Executor with bounded threads and queue
     |
     v
Work complete -> return quota
     |
     +-- if pending <= LOW -> setAutoRead(true)
```

High/low thresholds reduce frequent toggling. All channel state updates should be dispatched back to the channel's `EventLoop`:

```java
void resumeReads(ChannelHandlerContext ctx) {
    ctx.executor().execute(() -> {
        if (ctx.channel().isActive()) {
            ctx.channel().config().setAutoRead(true);
        }
    });
}
```

This is an example of **a single operation**, not a complete throttling controller. In a real system, only re-enable reading when pending work has decreased sufficiently and state is updated consistently. If using `ctx.read()` to actively pull in batches, maintain consistent read-permission logic to avoid calling it continuously when no quota remains.

### 6.2. Accumulation Inside Decoders and Aggregators

A single TCP read may contain only **part** of a frame. `ByteToMessageDecoder` and similar codecs can retain bytes that do not yet satisfy decoding conditions in a cumulation buffer. If a peer sends incomplete data or intentionally drags out a frame, this buffer and the number of waiting connections can become a burden.

Protocol-appropriate measures to consider:

- Bound **frame length**, message size, and maximum bytes before decoding completes.
- Set timeouts for handshakes/message reads if the protocol and requirements allow.
- For HTTP/WebSocket, distinguish **per-frame** limits from **post-aggregation message** limits.
- Never build a custom decoder that buffers bytes indefinitely just because no delimiter has arrived yet.
- Handle invalid framing errors, oversized data, and mid-stream connection closes; clean up retained buffers.

No single “max frame” value fits every service: 2 KiB control commands and 100 MiB file transfers need different policies.

## 7. EventLoop and Thread Pools: Where Backlog Is Easily Overlooked

An `EventLoop` typically serves multiple channels. If a handler performs blocking operations such as file reads, synchronous DB queries, `Thread.sleep()`, or waiting on `Future.sync()`, other channels sharing the same EventLoop are also slowed down.

```mermaid
flowchart LR
    A[Channel A] --> EL[EventLoop]
    B[Channel B] --> EL
    C[Channel C] --> EL
    EL --> H[Slow handler]
    H --> Q[New tasks must wait]
    Q --> L[Latency across multiple channels]
```

**Typical mistake:** “I offloaded heavy work to an executor so Netty is no longer blocked.” If the executor has an unbounded queue, the backlog simply moves from the EventLoop to the executor, continuing to grow RAM and latency.

For a worker pool, you need:

1. A reasonable maximum worker count and a **bounded queue**.
2. In-flight limits per channel, per tenant, or service-wide.
3. A `RejectedExecutionException` policy: return an overload response, pause reading, or reject requests according to the protocol.
4. Recording queue wait time, execution time, timeout rate, and rejected request count.
5. Returning completion signals to the `EventLoop` without accessing shared channel state in an unsynchronized manner.

Asynchronous calls to a database, cache, or another HTTP service can also build up unbounded **in-flight requests** if continuously initiated while downstream has not replied. “Async” only avoids blocking a thread; it does not automatically cap the number of in-flight requests.

## 8. ByteBuf Ownership When Data Must Wait

Netty's `ByteBuf` typically uses **reference counting**. Backpressure causes messages to live longer, making memory ownership bugs easier to surface.

For example, with `SimpleChannelInboundHandler<ByteBuf>` (default auto-release mode), the inbound buffer is automatically released when `channelRead0()` returns. If you want to pass the data to an asynchronous task, you must copy or **retain** it properly:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

final class AsyncByteBufHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private final Executor workerPool;

    AsyncByteBufHandler(Executor workerPool) {
        this.workerPool = workerPool;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf buf) {
        ByteBuf retained = buf.retainedDuplicate();

        try {
            workerPool.execute(() -> {
                try {
                    // Consume data without modifying channel state directly.
                    process(retained);
                } finally {
                    retained.release();
                }
            });
        } catch (RejectedExecutionException rejected) {
            // If the task was not accepted, release this reference.
            retained.release();
            throw rejected;
        }
    }

    private static void process(ByteBuf bytes) {
        // Illustrative data processing; production requires queue bounds.
        int n = bytes.readableBytes();
        if (n < 0) throw new AssertionError();
    }
}
```

The code above only illustrates the principle of **retaining before handoff and releasing exactly once when the recipient finishes**. For a `ByteBuf` sharing underlying memory, `retainedDuplicate()` still shares physical data: do not mutate the original data after handoff. Furthermore, the example does not yet implement an executor quota; bounded admission is required before production use. Avoid `CallerRunsPolicy` when heavy work could end up running directly on the EventLoop.

If replaced with `ByteBuf.copy()` or a copied byte array, the recipient holds an independent copy at an extra memory cost. When sending a `ByteBuf` outbound, ownership transfers to Netty after `write()`; do not manually `release()` an object you handed over if Netty now owns it.

## 9. From Local Backpressure to End-to-End Throttling

A service chain typically spans multiple tiers:

```text
IoT Devices → Netty Gateway → Message Broker → Consumer → Database
                            └──────────────→ WebSocket clients
```

If the database is slow, the worker queue grows. If you only pause the broker consumer while the gateway keeps publishing at the old rate, the broker may accumulate data. If you only set `AUTO_READ=false` at the gateway, TCP devices may be throttled via TCP, whereas UDP or devices without retry support may drop data.

To achieve end-to-end backpressure, determine:

- **Who can reduce load?** TCP clients, internal producers, broker consumers, or an external data source?
- **What signal propagates backward?** `isWritable`, queue quota, credits, HTTP `429/503`, application ACK, consumer pause, or TCP flow control.
- **At what scope is the limit enforced?** Per connection, per user, per queue partition, per node, or cluster-wide.
- **What if the source cannot slow down?** Use bounded buffers, shedding, durable storage, or close according to business requirements.
- **What happens when the system recovers?** Define a low threshold, resume mechanism, ordering/duplicate checks, and avoid rebounding into a new burst.

For application protocols with ACKs and sequence numbers, a producer can be allowed to keep at most `N` unacknowledged messages. However, business ACKs must be clearly defined: confirming **received** does not necessarily mean **durably processed**.

### 9.1. Backpressure Differs Between TCP and UDP

| TCP | UDP |
| --- | --- |
| Has receive-window-based flow control | No equivalent transport-level flow control |
| Sender can be slowed down by peer/network | Datagrams can be dropped when receiver/OS is overloaded |
| Must bound application outbound buffers | Requires rate limiting; application designs ACK/credit if needed |
| Continuous byte stream; requires framing codec | Packet-delimited datagrams, but subject to size limits and packet loss risk |

A UDP server should not assume that calling `setAutoRead(false)` will make the sender “slow down automatically”; the sender may keep transmitting and datagrams will be dropped.

## 10. Choosing Policies by Data Type

| Workload Type | Can Data Be Dropped? | Policy Under Congestion |
| --- | --- | --- |
| Chat, transactions, state-mutating operations | Usually must not be silently lost | Bounded queue, explicit rejection, durable storage/ACK/replay if needed |
| Stock quotes, latest-state dashboards | Old versions can be merged | Coalesce by key, send the latest state |
| Best-effort telemetry | Can be sampled per SLA | Sample/drop with metrics; do not exhaust RAM |
| File transfer, lossless streaming | Must preserve bytes/order | Throttle chunks, cap in-flight data and timeouts |
| API requests | Can be rejected when overloaded | Bounded queue, return `429` or `503` per policy |

Do not arbitrarily **drop a WebSocket continuation fragment** inside a fragmented message: doing so can corrupt the message. Only drop/coalesce at the application message level according to protocol rules.

## 11. Observing Where Data Is Piling Up

Metrics must answer three questions: **which queue is growing, for how long, and which component is the bottleneck?**

| Metric Group | Examples |
| --- | --- |
| Rates | inbound and outbound messages/sec, bytes/sec |
| Queues | pending count, pending bytes, oldest item age, p95/p99 queue wait |
| Netty outbound | unwritable channel count, time spent unwritable, bytesBeforeWritable |
| Inbound/decoder | oversized frames/messages, channels paused on auto-read, read latency |
| EventLoop | task execution delay, task duration, CPU, event loop stall |
| Thread pool | active threads, queue length, rejection count |
| Dependencies | in-flight requests, timeouts, retry volume, connection pool saturation |
| System | Java heap, direct memory, GC, RSS, TCP retransmissions/RTT |
| Throttling actions | pause/resume, drop/coalesce, slow-client disconnects, `429/503` |

Instead of logging continuously on every message, aggregate metrics by service, transport type, or appropriate client group so you do not create excessive label cardinality.

### 11.1. Reading Symptoms to Find the Real Bottleneck

| Observation | Likely Area to Investigate |
| --- | --- |
| Unwritable channels increasing, outbound queue growing | Slow network/peer or too many writes |
| EventLoop delay increasing, throughput dropping | Blocking handlers, heavy CPU, too many tasks |
| Long worker queue, EventLoop normal | Slow worker pool or dependency |
| Large decoder cumulation, no messages emitted | Incomplete frames, frame length config, slow sender |
| Broker queue growing, Netty ingress normal | Slow downstream consumer or database |
| Heap normal but RSS/direct memory growing | Direct `ByteBuf`, native TLS/allocator, or resource leak |

A single metric is not enough to conclude root cause. Combine ingress/egress rates, queue depth, and processing times to distinguish cause from effect.

## 12. Testing Backpressure

`EmbeddedChannel` is suitable for testing handler logic, messages, `ByteBuf` ownership, and writability signals in unit tests. However, effects of TCP, socket send/receive buffers, TLS, and real network paths require integration tests with real sockets.

| Scenario | What to Verify |
| --- | --- |
| Fast consumer | No unexpected pauses; queue quickly returns to 0 |
| Continuously slow consumer | Queue hits its limit and policy is triggered |
| Short input burst | Bounded buffer absorbs then drains after the burst |
| Channel transitions `writable→unwritable→writable` | Producer pauses/resumes properly without growing backlog unboundedly |
| `AUTO_READ=false` when queue is high | Application stops actively reading more; previously received data is still processed/cleaned up |
| Tasks pending when connection closes | Cancelled or completed cleanly with no `ByteBuf` leaks |
| Executor rejects task | References/quotas released; appropriate error or load shedding returned |
| Multiple channels sharing one EventLoop | One slow client does not stall progress for all other channels |
| Network drop or peer stops reading | Outbound buffer/queue is bounded by policy with timeout/cleanup |
| Producer faster than consumer for minutes | Heap/direct memory and latency do not grow unboundedly |

Tests should include at least one **sustained overload** case; running only a short burst often fails to expose unbounded queues.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| “It's async so it won't clog” | Async queues still bloat | Enforce in-flight quotas and measure pending work |
| Calling `writeAndFlush()` regardless of `isWritable()` | Netty backlog grows | Check writability, pause producer, bound queues |
| Setting only `WriteBufferWaterMark` | App queue remains unbounded | Add limits at admission |
| Disabling `AUTO_READ` to solve outbound pressure | Does not directly reduce writes from other producers | Throttle the actual outbound source |
| Offloading heavy work to an unbounded thread pool | Backlog moves from EventLoop to worker queue | Bounded queue, rejection policy |
| Unbounded decoder/aggregator | Malicious client or huge frame consumes excessive RAM | Frame/message limits, timeouts |
| Retaining `ByteBuf` without `retain()` | Use-after-release, reference count errors | Clear ownership, retain/copy when needed |
| Calling `retain()` without `release()` | Direct memory leak | Release on every completion/cancellation branch |
| Using unbounded per-client queues | One slow client consumes the entire node's RAM | Per-client and global limits; drop/close/replay per policy |
| Treating write future as business ACK | False sense of reliable delivery | Application-level sequencing and ACKs when needed |

## 14. Practical Backpressure Design Workflow

1. **Map the data path:** from transport, decoder, handler, worker, and dependencies to outbound. Document every queue and its owner.
2. **Measure rates and latency:** ingress, egress, per-item sizes, bursts, and maximum acceptable latency.
3. **Place bounds at every admission point:** bytes, items, in-flight request count, and, if needed, message age.
4. **Define the on-full response:** pause, return error, drop/coalesce, store-and-forward, or close; ensure it matches data semantics.
5. **Propagate signals back as far as possible:** from consumer to producer; use `isWritable`/`AUTO_READ` in the right direction.
6. **Protect the EventLoop and memory:** no blocking; handle `ByteBuf`, task cancellation, and cleanup cleanly across the lifecycle.
7. **Test overload and recovery:** verify no unbounded accumulation, critical data is not silently lost, and the system recovers normally.

A quick budget calculation: if 10,000 connections each have a 256 KiB maximum application outbound queue, the theoretical quota alone is roughly **2.44 GiB**. That is not yet the ceiling for total memory, because there are still Netty pending writes, object overhead, TLS, TCP, and other buffers. Therefore, you must set limits **per connection** and **node-wide**.

## 15. Review Questions

1. If a producer generates 900 messages/second while a consumer processes 500 messages/second, by how many messages will the queue grow after 30 seconds without throttling?
2. Why does bounding outbound with `WriteBufferWaterMark` not bound the application queue?
3. Does `Channel.isWritable() == false` automatically cause every `write()` call to be rejected?
4. Why does disabling `AUTO_READ` not stop another producer from continuously writing outbound?
5. When passing a `ByteBuf` from `channelRead0()` to an executor, what ownership rule must be followed?
6. When the EventLoop is idle but the worker queue is growing, which components should you inspect?
7. For a dashboard that only needs the latest state, what policy can you use that differs from a transactional system?
8. Why must you test **sustained overload** in addition to short burst tests?

## 16. References

- **Netty 4.1 API:** `Channel`, `ChannelConfig`, `ChannelOption`, `WriteBufferWaterMark`, `ChannelInboundHandler.channelWritabilityChanged`.
- **Netty 4.1 API:** `ByteBuf`, `ReferenceCountUtil`, `ByteToMessageDecoder`, `SimpleChannelInboundHandler`, `EmbeddedChannel`.
- **Reactive Streams specification:** how consumers request the number of elements they can receive via demand.
- **TCP flow control:** the receive window mechanism in TCP; distinguish transport limits from application queue limits.

> **Takeaway:** Backpressure is not “a bigger queue.” It is a design that keeps **every accumulation point bounded**, propagates load-shedding/throttling signals back upstream, and provides deterministic handling when consumers remain slower than producers over time.
