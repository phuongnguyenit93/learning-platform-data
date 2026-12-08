# Handling Slow Receivers Without Holding Unbounded Buffers in Netty

## 1. Problem: One Slow Client Can Drag Down the Entire Server

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, we build asynchronous network clients and servers with Netty, mastering `EventLoop`, `Channel`, pipeline handlers, TCP/UDP codecs, as well as `ByteBuf` management, reference counting, and backpressure. A very common real-world scenario occurs when the server produces data quickly while some clients receive or process data slowly.

For example, a WebSocket server streams live events to dashboards. Each second the server generates 4 MiB of data for a client, while that client's network link can only transfer 1 MiB/second. If every message is retained unboundedly:

```text
Generation rate          : 4 MiB/second
Network drain rate       : 1 MiB/second
Backlog growth rate      : 3 MiB/second
After ~60 seconds        : 180 MiB accumulated for a single client
With 10 similar clients  : ~1,800 MiB backlog, excluding overhead
```

These numbers are illustrative estimates under steady rates; in practice there is also overhead, multiple buffer layers, compression, framing, and throttling policies. Yet the conclusion holds: **if the production rate exceeds the consumption rate for long enough, an unbounded queue grows relentlessly**.

In Netty, calling `channel.writeAndFlush(msg)` does not mean the peer has read the message. A successful `ChannelFuture` normally reflects write completion under Netty pipeline/transport semantics, **not** a business acknowledgment from the client. Data can still sit in an application queue, encoding handler, `ChannelOutboundBuffer`, TLS buffers, or kernel TCP buffers.

After this lesson, learners will be able to:

- Identify slow receivers/slow consumers using signals available in Netty.
- Bound retained data at **every queue creation point** instead of trusting `isWritable()` to stop writes automatically.
- Design **pause, reject, coalesce, drop, or disconnect** policies matching message semantics.
- Build a WebSocket sender with a bounded queue, batched draining, and clean teardown.
- Understand how backpressure interacts with `ByteBuf` ownership, `EventLoop`, TCP flow control, and `EmbeddedChannel` testing.

## 2. What Is a Slow Receiver?

A **slow receiver** is a peer whose data consumption rate stays lower than the rate the application wants to send over a noticeable period. Slowness has many causes:

| Cause | Observable Signal | What to Keep in Mind? |
| --- | --- | --- |
| Weak mobile or Wi-Fi network | Slow TCP sends, pending outbound climbs | Not necessarily a client bug |
| Client stops reading socket | TCP receive window shrinks; Netty struggles to flush | TCP connection may still report active |
| Client app processes slowly | Application-level ACK lags while TCP still accepts bytes | `isWritable()` may stay `true` |
| Server emits large bursts | Outbound pending jumps suddenly | Could be short-term overload needing reasonable burst capacity |
| Blocked handler/`EventLoop` | Many channels slow simultaneously; event-loop lag rises | Problem is on the server, not all clients |
| Proxy/load balancer or TLS stall | Latency rises at an intermediate layer | Must measure across multiple layers |

**Distinguish two kinds of slowness:**

1. **Transport slow consumer:** bytes do not drain out of Netty/transport fast enough. `Channel.isWritable()` and write completion latency are useful signals.
2. **Application slow consumer:** TCP already accepted the bytes, yet the client application has not executed the task or sent an ACK. You need an application-layer protocol with sequence numbers, ACKs/windows, or demand to observe and throttle.

An active TCP connection passing Ping/Pong heartbeats with `isWritable() == true` **does not prove** the client UI finished processing business data.

## 3. Data Can Accumulate Across Multiple Layers

```mermaid
flowchart LR
    U["Publisher / Broker<br/>data source"] --> A["Application queue /<br/>task executor"]
    A --> B["Encoder / SSL / WS<br/>pipeline"]
    B --> C["ChannelOutboundBuffer<br/>Netty transport"]
    C --> D["Kernel TCP<br/>send buffer"]
    D --> E["Network"]
    E --> F["Kernel TCP<br/>receive buffer"]
    F --> G["Client app<br/>queue / logic"]
    X["Budgets, demand,<br/>queue limits"] -.-> A
    Y["WriteBufferWaterMark,<br/>isWritable"] -.-> C
    Z["Application-level<br/>ACK / sequence / window"] -.-> G
```

Observing `ChannelOutboundBuffer` alone is not enough. For example, a message may not even have reached `write()` yet because it sits in an application `ArrayDeque`, a thread pool queue, or callbacks scheduled via `eventLoop.execute(...)`.

| Where Data Is Held | Managed By | Counted in Netty Watermarks? |
| --- | --- | --- |
| Upstream broker or publisher | Data-producing service | No |
| Application's private queue | Business code | No |
| Pending tasks on EventLoop | Scheduler/EventLoop | Usually no, if task has not called write yet |
| Handlers/encoders holding private buffers | Pipeline components | Depends on position and timing; do not assume counted |
| `ChannelOutboundBuffer` | Netty transport | Yes, within its estimated pending bytes |
| Kernel socket send buffer | Operating system | No longer necessarily in Netty pending |
| Client queue after TCP receive | Receiving application | Cannot be inferred from Netty pending |

Thus limits at one layer may require additional controls at upstream layers. If the producer keeps spawning infinite pending objects on the EventLoop, Netty can still run out of memory even if transport watermarks work properly.

## 4. Backpressure in Netty: Signals and Limits

On a typical Channel, `WriteBufferWaterMark` configures two estimated pending-byte thresholds: **high** and **low**.

```java
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

// Set on TCP server child Channels.
bootstrap.childOption(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(32 * 1024, 64 * 1024));
// LOW = 32 KiB, HIGH = 64 KiB, illustrative learning values.
```

Normally, when pending bytes **exceed HIGH**, the Channel transitions to unwritable; when pending drops **below LOW**, it can return to writable. Netty can also apply other writability flags, so draining pending bytes alone is not always sufficient to return `true`.

```mermaid
stateDiagram-v2
    [*] --> WRITABLE
    WRITABLE --> UNWRITABLE: Pending exceeds HIGH
    UNWRITABLE --> WRITABLE: Pending drops below LOW<br/>and no other blocking flag remains
    WRITABLE --> WRITABLE: Pending remains in allowed range
    UNWRITABLE --> UNWRITABLE: Pending has not dropped below LOW
```

Key APIs:

| API | Practical Meaning |
| --- | --- |
| `channel.isWritable()` | Aggregate signal telling producers **whether to keep feeding data** into the outbound pipeline |
| `channelWritabilityChanged(ctx)` | Event to pause or wake up the producer when state changes |
| `channel.bytesBeforeUnwritable()` | Estimate of distance to unwritable threshold while writable |
| `channel.bytesBeforeWritable()` | Estimate of pending bytes that must drain to recover while unwritable |
| `ChannelFuture` | Outcome of an individual write operation; attach listeners for metrics and error handling |
| `channel.config().setAutoRead(false)` | Stop automatic reads from the inbound socket; helpful for some request-response flows, does not directly stop server push |

**Watermarks are not a hard cap.** When `channel.isWritable() == false`, an application can still call `write()`. If it ignores the signal and keeps writing, pending bytes keep climbing. Moreover, a single large message can push pending far past HIGH in one write.

For server push, `setAutoRead(false)` **does not stop** schedulers, Kafka consumers, callback futures, or event brokers generating data for the client. Apply backpressure directly at the data source or the queue receiving from that source.

## 5. Setting Memory Budgets, Not Just a Watermark

To avoid unbounded buffers, state your system invariants explicitly. Example for a WebSocket connection:

```text
MAX_MESSAGE_BYTES      = 64 KiB    (single-message limit)
MAX_APP_QUEUE_BYTES    = 256 KiB   (messages sitting in app queue)
MAX_APP_QUEUE_MESSAGES = 128       (item count limit)
WRITE_LOW_WATERMARK    = 32 KiB    (Netty signal)
WRITE_HIGH_WATERMARK   = 64 KiB    (Netty signal)
MAX_UNWRITABLE_TIME    = 30 seconds (illustrative operational threshold)
GLOBAL_QUEUE_BUDGET    = per node capacity
```

**Meaning:**

- `MAX_MESSAGE_BYTES` stops a huge message from consuming most of the budget or leaping past the watermark in one write.
- `MAX_APP_QUEUE_BYTES` caps queued payload waiting before `write`, while `MAX_APP_QUEUE_MESSAGES` stops millions of tiny messages from inflating object overhead.
- `WRITE_HIGH_WATERMARK` signals to pause draining, not an absolute heap cap.
- `MAX_UNWRITABLE_TIME` handles connections making zero progress over time, without disconnecting prematurely on brief unwritable blips.
- `GLOBAL_QUEUE_BUDGET` stops thousands of queues—each “under its own limit”—from jointly overloading the node.

For example, with 20,000 clients each capped at 256 KiB, max payload queue budget alone reaches roughly **4.9 GiB**, excluding Java objects, Netty outbound buffers, TLS, and other memory. Hence **per-client budgets and server-wide budgets must be designed together**.

A practical budget formula:

```text
Node-wide payload capacity
  ≤ min(globalBudget, sum of permitted connection quotas)

Actual total memory consumption
  = application queues
  + Netty/TLS/HTTP or WebSocket buffers
  + pending tasks, object overhead, allocator
  + other process components
```

When multiple tenants share the service, add per-tenant quotas to stop one customer group or chat room from creating excessive backlog.

## 6. Choosing a Queue-Full Policy Based on Data Semantics

No single policy fits every message. Before writing code, decide **which messages may be lost**:

| Data Type | Policy When Client Is Slow | Preconditions |
| --- | --- | --- |
| Latest price / sensor reading / cursor position | **Coalesce**: replace old entry with new entry for the same key | Old values have no independent value |
| UI upload/sync progress | **Drop old / keep latest snapshot** | Client can resync from a snapshot |
| Transaction events, balance updates | **Pause source, persist durably, ACK and replay** | Must never silently drop events |
| Chat messages with history | **Bound in-flight + sequence + fetch missing from store** | Must define ordering, duplicates, and recovery |
| Sampleable telemetry | **Measured drop/sampling** | Explicit policy for non-mandatory data |
| RPC requests/responses | **Early reject/timeout**, cap pending requests | Caller handles errors cleanly |
| Unrecoverably slow long-term client | **Timed disconnect** | Proper reconnect/resync support |

For guaranteed data, **never automatically drop messages just because the queue is full**. Return `OVERLOADED` to the producer, reduce demand from the message broker, persist events durably so clients fetch by offset, or close the session and require resync.

For latest-value updates, coalescing avoids sending hundreds of obsolete intermediate states. Be clear on client semantics: does it receive snapshots or deltas? If a delta depends on the previous delta, dropping breaks client state consistency.

## 7. Bounded Sending Architecture

A server-push sender needs two clear boundaries:

1. **Admission:** check message size, queue item count, queue bytes, and node-wide budget before accepting more.
2. **Drain:** pull only a bounded amount while the Channel is writable; send in batches to yield turns to other Channels on the same EventLoop.

```mermaid
flowchart TD
    P["Producer wants to send message"] --> A{"Byte/message quota,<br/>global budget available?"}
    A -->|No| R["Reject / coalesce / drop<br/>per business policy"]
    A -->|Yes| Q["Enqueue into bounded queue"]
    Q --> W{"Channel.isWritable()?"}
    W -->|No| H["Wait for writability event<br/>and enforce slow-client deadline"]
    W -->|Yes| B["Drain bounded batch of<br/>bytes and messages"]
    B --> F["ctx.write... / ctx.flush"]
    F --> C{"More messages?"}
    C -->|Yes, writable| W
    C -->|No| D["Wait for new messages"]
    H -->|Writability recovers| W
    H -->|Deadline exceeded| X["Close session, clean queue,<br/>resync per protocol"]
```

**Yielding the EventLoop:** even while `isWritable()` stays `true`, never drain a massive queue inside a single callback. Cap frames/bytes per turn, then reschedule further work on the EventLoop so other Channels can service I/O.

## 8. Netty Example: WebSocket Sender with Bounded Queue

The example uses Netty 4.1 with complete UTF-8/JSON `TextWebSocketFrame` payloads, sent **only after the WebSocket handshake succeeds**. It is a sender for messages that may be rejected; callers decide whether to retry, coalesce, persist durably, or close the client.

To simplify ownership, the queue stores independent `byte[]` arrays, allocating a `ByteBuf` only when writing into the pipeline. Sender state belongs to **one Channel and one EventLoop**, never `@Sharable`.

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;

public final class BoundedWsSender extends ChannelDuplexHandler {

    private static final int MAX_MESSAGE_BYTES = 64 * 1024;
    private static final long MAX_QUEUE_BYTES = 256L * 1024;
    private static final int MAX_QUEUE_MESSAGES = 128;

    private static final int MAX_BATCH_BYTES = 64 * 1024;
    private static final int MAX_BATCH_MESSAGES = 16;

    private final ArrayDeque<byte[]> queue = new ArrayDeque<>();
    private ChannelHandlerContext ctx;
    private long queuedBytes;
    private boolean drainScheduled;
    private boolean closed;

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        this.ctx = ctx;
    }

    // Call only on Channel EventLoop and after WebSocket handshake.
    // false means rejected; caller must handle it.
    public boolean offerText(String text) {
        requireEventLoop();

        if (closed || !ctx.channel().isActive()) {
            return false;
        }

        // Pre-screen length before allocating a large UTF-8 array.
        if (text.length() > MAX_MESSAGE_BYTES) {
            return false;
        }
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        if (bytes.length > MAX_MESSAGE_BYTES
                || queue.size() >= MAX_QUEUE_MESSAGES
                || queuedBytes > MAX_QUEUE_BYTES - bytes.length) {
            return false;
        }

        queue.addLast(bytes);
        queuedBytes += bytes.length;
        scheduleDrain();
        return true;
    }

    private void scheduleDrain() {
        if (!closed && !drainScheduled && !queue.isEmpty()
                && ctx.channel().isWritable()) {
            drainScheduled = true;
            ctx.executor().execute(this::drain);
        }
    }

    private void drain() {
        drainScheduled = false;
        if (closed || !ctx.channel().isActive()) {
            discardPending();
            return;
        }

        int count = 0;
        int batchBytes = 0;

        while (ctx.channel().isWritable() && !queue.isEmpty()
                && count < MAX_BATCH_MESSAGES) {
            byte[] next = queue.peekFirst();
            if (count > 0 && batchBytes + next.length > MAX_BATCH_BYTES) {
                break;
            }

            queue.removeFirst();
            queuedBytes -= next.length;
            count++;
            batchBytes += next.length;

            // ctx.write transfers frame ownership to outbound pipeline.
            // Do not release frame here or in success listener.
            ctx.write(new TextWebSocketFrame(Unpooled.wrappedBuffer(next)))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        if (count > 0) {
            ctx.flush();  // Flush the entire batch.
        }

        // If still writable, process remaining items in another EventLoop turn.
        // If unwritable, wait for channelWritabilityChanged.
        scheduleDrain();
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        if (ctx.channel().isWritable()) {
            scheduleDrain();
        }
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        discardPending();
        super.channelInactive(ctx);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx)
            throws Exception {
        discardPending();
        this.ctx = null;
        super.handlerRemoved(ctx);
    }

    private void discardPending() {
        closed = true;
        queue.clear();    // Queue holds byte[] only, no ByteBuf refs.
        queuedBytes = 0;
    }

    private void requireEventLoop() {
        if (ctx == null || !ctx.executor().inEventLoop()) {
            throw new IllegalStateException("Use Channel EventLoop only");
        }
    }
}
```

### 8.1. Key Decisions in This Code

- **Dual queue quotas:** bytes and message count. Even tiny messages carry overhead; limiting only bytes could permit huge counts of empty messages.
- **Per-message size limit:** a 2 MiB message is rejected up front instead of pushing an abnormal burst into Netty.
- **No draining while unwritable:** `scheduleDrain()` schedules only while the Channel signals writable. If Netty crosses the watermark mid-batch, the loop halts before the next message.
- **Bounded batches:** up to 16 frames and 64 KiB per turn under normal flow, then yields the EventLoop. Numbers are illustrative.
- **Allocate `ByteBuf` only at write time:** when the queue clears on Channel close, no `release()` calls are needed on `byte[]`. Written frames belong to the pipeline.
- **Once handed to Netty, Netty manages the write:** never call `frame.release()` after `ctx.write(...)`. `CLOSE_ON_FAILURE` closes the Channel if writing fails; `channelInactive` cleans up unsubmitted items.
- **One instance per Channel:** `queue`, `ctx`, and `drainScheduled` hold per-connection state.

This sample teaches bounded memory organization, **not a complete production sender library**. Add global quotas, metrics, authorization, slow-peer closing, and handling for executor rejection during shutdown. In `drain()`, if using a different codec, construct the message type expected by the outbound pipeline.

A subtle detail: `queue` counts only messages **not yet passed** to `ctx.write()`. Once `write()` is called, the message enters the outbound pipeline and leaves `queuedBytes`. Thus total memory can exceed 256 KiB; combine it with watermarks and budgets at other layers. Never describe `MAX_QUEUE_BYTES` as an absolute Channel memory ceiling.

### 8.2. Integrating into a WSS Pipeline

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.handler.ssl.SslContext;

public final class WssInitializer extends ChannelInitializer<SocketChannel> {
    private final SslContext tlsContext;

    public WssInitializer(SslContext tlsContext) {
        this.tlsContext = tlsContext;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        BoundedWsSender sender = new BoundedWsSender();

        ch.pipeline()
                .addLast("tls", tlsContext.newHandler(ch.alloc()))
                .addLast("http", new HttpServerCodec())
                .addLast("aggregate", new HttpObjectAggregator(65536))
                .addLast("ws", new WebSocketServerProtocolHandler("/ws"))
                .addLast("boundedSender", sender);

        // Actual business handler is added after boundedSender.
        // Only start calling sender.offerText(...) after WS HandshakeComplete.
    }
}
```

When a handler after `sender` calls `ctx.write(...)`, outbound messages traverse preceding handlers—WebSocket encoder and TLS handler—according to pipeline order. Verify exact codec and protocol handler ordering in your application.

If the publisher runs on another thread, **never post millions of tasks** like:

```java
// WRONG if upstream can generate unbounded tasks:
channel.eventLoop().execute(() -> sender.offerText(payload));
```

Even with a quota inside `offerText()`, millions of callbacks can accumulate inside the EventLoop's task queue before the quota check ever runs. Enforce admission **before crossing the thread boundary** via a bounded mailbox, demand, or synchronized tokens/quotas. Only bounded tasks should transfer data onto the EventLoop.

## 9. Long-Term Slow Receivers: Wait or Disconnect?

A client may stall for a few seconds and recover; closing immediately on the first unwritable blip causes connection churn. Conversely, keeping non-progressing clients indefinitely bloats session state and backlogs.

A workable policy:

1. Upon turning **unwritable**, record the start timestamp and stop draining.
2. If state recovers within the grace window, resume in batches and clear the timestamp.
3. If **continuously unwritable past the deadline**, stop accepting new messages and close the session per protocol policy.
4. After closing, clear the app queue, cancel timers, and update metrics; for durable events, clients reconnect and replay from their last ACKed offset.

You can run a periodic monitor task on the EventLoop:

```java
// Logic snippet placed in a per-Channel state handler.
long unwritableSinceNanos = -1;

void onWritability(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        unwritableSinceNanos = -1; // Channel recovered.
    } else if (unwritableSinceNanos < 0) {
        unwritableSinceNanos = System.nanoTime();
    }
}

void checkSlowReceiver(ChannelHandlerContext ctx) {
    if (unwritableSinceNanos >= 0
            && !ctx.channel().isWritable()
            && System.nanoTime() - unwritableSinceNanos
               >= java.util.concurrent.TimeUnit.SECONDS.toNanos(30)) {
        ctx.close(); // Close per policy; cleanup runs in channelInactive.
    }
}
```

These two methods illustrate the idea, not a full handler. In real use, call `onWritability()` from `channelWritabilityChanged()`, schedule a timer invoking `checkSlowReceiver()`, and cancel the timer in `channelInactive()`/`handlerRemoved()`. Alternatively, schedule a **one-shot check per unwritable transition** with a generation counter so an old timer cannot close a recovered session.

Never read timestamps and state from another thread without synchronization; keep state on the Channel's EventLoop. Use monotonic `System.nanoTime()` for elapsed durations, never wall-clock deltas.

### 9.1. Closing WebSockets Protocol-Correctly

If the WSS session is still alive, the application may send a `CloseWebSocketFrame` with a policy-appropriate status (e.g., 1013 *Try Again Later* if it genuinely reflects a temporary condition), then close after a deadline. However, **if outbound is persistently congested**, the Close frame itself can get stuck in the queue; enforce a transport close deadline so you do not wait forever.

Never send arbitrary close codes or assume writing a Close frame guarantees the client received and processed the reason. For raw TCP, close cleanly per application protocol. For TLS, `SslHandler` connections also have `close_notify` and their own close timeout.

## 10. When Message Loss Is Forbidden: Throttle Upstream

Bounded queues **reject** when full. For critical messages, the right approach is stopping production or using durable storage. For example, a service consuming from a broker and pushing to WebSocket clients:

```text
Message broker / event log with offsets
            |
            v
Subscription with bounded demand / in-flight window
            |
            v
Per-client bounded queue
            |
            v
Netty write + transport feedback
            |
            v
Client sends ACK(sequenceId)
            |
            +--> Only after ACK confirm application-level consumption progress
```

If a client fails to ACK within the allowed window, stop expanding demand. If the client disconnects, resume from the acknowledged offset. This scheme must address:

- **At-least-once:** replay can produce duplicates, so clients need idempotency or deduplication.
- **Ordering:** preserve sequencing per stream/partition as needed.
- **Resource reclamation:** closing a session does not mean events were processed; define clearly when an event counts as complete.
- **TTL policies:** expired messages may need failure reporting rather than late delivery.

If the source is outside your control (e.g., live broadcasts from unpausable hardware), decide between snapshots/coalescing, quality degradation, measured dropping, or client disconnection. You cannot simultaneously keep **every** message, use **bounded memory**, and serve an **infinitely slow** peer.

### 10.1. Receiver Reads TCP Yet Processes Slowly in App Logic

TCP ACKs confirm transport receipt, not business ACKs. Thus `Channel.isWritable()` can look healthy while the client takes minutes to persist data.

To throttle business pace, an application can use:

```json
{"type":"event","sequence":42,"payload":{"status":"running"}}
```

and:

```json
{"type":"ack","sequence":42}
```

The server bounds unacknowledged events per session. If the client fails to ACK on time, the server pauses, sends an appropriate notice, or closes and requests resync. This is an application-layer mechanism, **distinct** from Netty write futures and TCP flow control.

## 11. ByteBuf, Reference Counting, and Overload Cleanup

Senders may hold different data types:

| Data Held in Queue | Cleanup Responsibility |
| --- | --- |
| Independent `String` or `byte[]` | Drop references on eviction; GC reclaims |
| Owned `ByteBuf` | Must call `release()` once per reference still owned by the queue |
| `WebSocketFrame` held for later send | Hold a valid reference; release on drop/cancel/close before write |
| Message handed off to `ctx.write(...)` | Do not release again in caller; pipeline handles completion/failure |
| Buffer `retain()`ed for async processing | Release on every success, error, cancel, and shutdown branch |

Example with a queue holding `ByteBuf`:

```java
// Queue owns these buffers, NOT yet passed to write.
ByteBuf item;
while ((item = pendingBuffers.poll()) != null) {
    item.release();
}
```

Once a buffer is passed to `ctx.write(item)`, **remove it from the application queue** and never release that reference again during cleanup. Structure the code so an entry can never be drained and cleaned up concurrently; keeping all queue operations on one EventLoop is the simplest way to uphold this invariant.

With default `SimpleChannelInboundHandler<ByteBuf>`, inbound frames auto-release after `channelRead0()`. When echoing an inbound buffer straight to outbound:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf inbound) {
    // Acquire dedicated reference before parent auto-releases inbound.
    ctx.writeAndFlush(inbound.retain())
            .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
}
```

If you need to hold this frame in a queue before writing, `retain()` at the right time and `release()` on every non-handoff branch. Never store borrowed buffers or `duplicate()` views without incrementing reference counts and using them past the callback; they may already be freed.

## 12. Avoiding Starvation and Protecting Concurrent Channels

Backpressure is part of EventLoop fairness. One connection's queue might stay below its watermark, yet if a handler processes millions of messages in one callback, all other connections suffer.

Safeguards:

1. **Per-turn drain quotas:** cap frames, bytes, and execution time per turn; Section 8 caps at 16 messages per turn.
2. **No blocking:** strictly avoid `sleep`, `Future.sync()`, file I/O, or blocking DB calls inside EventLoop callbacks.
3. **Per-client limits:** each Channel gets its own queue; slow clients cannot consume unbounded space.
4. **Global/per-tenant limits:** total payloads, unwritable channel counts, and pending tasks need action thresholds.
5. **Protect producers:** apply quotas before spawning huge EventLoop task backlogs; if other threads produce fast, use demand protocols or bounded mailboxes.
6. **Prioritization:** never let bulk data queues delay deadlines for control messages, heartbeats, or close frames; policies must preserve protocol correctness.

With fan-out, avoid letting **one slow Channel keep shared references to large payloads alive forever**. Although `retainedDuplicate()` saves copies, the backing allocation remains alive until the final reference releases. You may need compact snapshots, TTLs, or replay from storage instead of holding shared buffers in queues indefinitely.

## 13. Coordinating TLS, WebSocket, HTTP/2, and TCP

Backpressure shares one goal, while signals vary by layer:

| Layer | What to Watch |
| --- | --- |
| TCP | OS manages send/receive windows; unread peers restrict send throughput |
| Netty Channel | `ChannelOutboundBuffer`, writability, write completion, and handler queues |
| TLS | `SslHandler` emits TLS records with its own state/buffers; heartbeats/close need deadlines |
| WebSocket | Control frames, fragmentation, and `ByteBuf` lifetimes; slow clients keep frames alive longer |
| HTTP/2 | Connection and per-stream flow-control windows; a stream can stall even while TCP Channel stays writable |
| Broker / reactive stream | Demand, in-flight messages, acknowledgments, and retries |

With HTTP/2, **`channel.isWritable()` does not replace per-stream flow control**. With WebSocket over TLS, data frames pass through the WebSocket encoder and `SslHandler` before transport; evaluate memory at each layer when setting quotas.

Some applications try “disabling reads to relieve outbound overload.” While that can help simple TCP request-response flows, be careful with WSS: prolonged read pauses prevent the server from handling Ping/Pong, Close, or control messages, causing timeouts. When the source is a broker, upstream throttling is usually more appropriate.

## 14. Testing with EmbeddedChannel and Real Sockets

`EmbeddedChannel` lets you verify bounded queue logic, `channelWritabilityChanged` cycles, ownership, and cleanup. It **does not fully simulate** kernel TCP send buffers, congestion control, or real-network slow clients. Therefore combine unit tests with real-socket or network-emulated integration tests.

### 14.1. Testing Queue Quotas

JUnit 5 example assuming `BoundedWsSender` from Section 8:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class SlowConsumerTest {

    @Test
    void fullQueueRejectsUntilChannelBecomesWritable() {
        BoundedWsSender sender = new BoundedWsSender();
        EmbeddedChannel ch = new EmbeddedChannel(sender);

        // Force Channel unwritable via an unflushed write.
        ch.config().setWriteBufferWaterMark(
                new WriteBufferWaterMark(32, 64));
        ByteBuf blocker = Unpooled.buffer(1024).writeZero(1024);
        ch.write(blocker);
        assertFalse(ch.isWritable());

        for (int i = 0; i < 128; i++) {
            assertTrue(sender.offerText("message-" + i));
        }
        assertFalse(sender.offerText("overflow"));

        // Flush blocker, read outbound, and release test-owned buffer.
        ch.flush();
        ByteBuf flushed = ch.readOutbound();
        assertNotNull(flushed);
        flushed.release();

        // Sender wakes up when Channel becomes writable again.
        ch.runPendingTasks();
        int count = 0;
        TextWebSocketFrame frame;
        while ((frame = ch.readOutbound()) != null) {
            count++;
            frame.release();
        }
        assertEquals(128, count);
        ch.finishAndReleaseAll();
    }
}
```

Depending on Netty version, draining scheduled tasks in `EmbeddedChannel` may require extra `runPendingTasks()` calls at appropriate points for consecutive batches. The test deliberately uses 128 tiny messages—well under 64 KiB total—so it hits the **item count limit** before the byte limit.

This test runs only through the handler in `EmbeddedChannel`, without real WebSocket handshakes or TLS. Outbound `TextWebSocketFrame` objects read by the test must be `release()`d to avoid buffer leaks.

### 14.2. Test Case Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Producer emits within quota, channel writable | Messages drain in batches and write in order |
| Channel unwritable | Sender stops draining; queue stays within limits |
| Queue has byte room yet hits item count limit | New messages rejected |
| Queue has item room yet hits byte limit | New messages rejected |
| Single message exceeds `MAX_MESSAGE_BYTES` | Rejected before enqueue |
| Writability recovers | Sender resumes draining on subsequent EventLoop turn |
| Channel closes while queue holds data | All un-handed-over items cleaned up |
| Write fails | Future fails; Channel closes per policy |
| Sender removed from pipeline | Scheduled tasks never use an invalidated `ctx` |
| Non-EventLoop producer emits big burst | Bounded mailbox/admission stops task queue from growing unboundedly |
| Client skips business ACKs despite healthy TCP | App-level in-flight window blocks new emission |
| Multiple concurrent slow clients | Both per-client and global budgets honored |

Beyond unit tests, run integration tests: have a TCP client connect and read very slowly or pause reading. Observe `isWritable()`, unwritable duration, queue utilization, write latency, and recovery when the client resumes. Use network emulation or appropriate socket buffers; never use `Thread.sleep()` on the EventLoop to simulate weak networks, as that is a server blocking bug.

### 14.3. The Scheduled-Tasks Problem

If a producer uses `eventLoop.execute(...)`, testing only `offerText()` quotas is insufficient: thousands of tasks could queue up before any runs `offerText()`. In integration or load tests, measure executor queue depth and publish-to-admission latency, confirming producers stop/reject before queueing extra tasks.

## 15. Observing and Operating in Production

Logging a single “client slow” line is not enough. A proper telemetry set includes:

| Metric | Operational Meaning |
| --- | --- |
| `channel_unwritable_current` | Channels currently experiencing outbound pressure |
| `channel_unwritable_duration_seconds` | Histogram of blocked duration |
| `app_pending_messages` | Total items in bounded queues |
| `app_pending_bytes` | Total pending application-level payload |
| `messages_rejected_total{reason}` | Producer rejections by quota/overload |
| `messages_coalesced_total`, `messages_dropped_total` | Volume merged/dropped per policy |
| `slow_receiver_disconnect_total` | Connections closed due to prolonged slowness |
| `write_completion_latency_seconds` | Write latency observed by Netty |
| `event_loop_lag_seconds` | Detects EventLoop stalls and starvation |
| `application_ack_lag_seconds` | Peer business-processing lag |
| JVM direct memory, pooled allocator metrics | Memory pressure and leak visibility |

Group labels by service, cluster, client version, or network region with bounded cardinality. Avoid raw `connectionId`, private IPs, or user IDs in high-cardinality Prometheus labels. Use controlled IDs in sampled tracing/logs when investigating individual Channels.

**Combined analysis:** if many Channels turn unwritable while event-loop lag is low, the issue is likely network/clients. If nearly all Channels slow down together and event-loop lag spikes, inspect blocking handlers, downstream TLS, producer bursts, or server resources before mass-closing clients.

In real operations, configure dashboards and alerts for **total queue bytes, slow consumer count, pending age, and disconnect rate**, alongside requests/second. If every queue stays under its individual limit yet node total exceeds budget, global admission policies must begin rejecting or shedding load.

## 16. Mistakes to Avoid

| Mistake | Why Is It Dangerous? | Fix |
| --- | --- | --- |
| Calling `writeAndFlush()` repeatedly when `isWritable() == false` | Netty keeps retaining pending data | Respect writability; bound the source |
| Treating high watermark as a hard cap | One large message or continued writes keep growing buffer | Per-message limits and bounded queues |
| Bounding only the app queue, ignoring task queue | EventLoop pending tasks grow unboundedly | Enforce admission before scheduling |
| Bounding only per client | Thousands of clients combined exceed RAM | Global/per-tenant budgets |
| Dropping every event when queue fills | Loses transactions or breaks delta ordering | Follow message semantics and replay capability |
| Retaining `ByteBuf` in queue without releasing on drop | Leaks pooled/direct memory | Clear ownership rules |
| Writing then manually releasing the same frame | Double-release or corrupted outbound data | After write, pipeline owns it |
| Draining the queue completely in one callback | EventLoop monopolized, starving other Channels | Batch by frame/byte count and yield |
| Turning off `AUTO_READ` for every server push | Brokers/schedulers keep emitting; can break control frames | Bounded upstream backpressure |
| Equating write-future success with client processing | Breaks delivery guarantees | App-level ACKs/sequences |
| Closing on the very first unwritable signal | Connection churn on brief bursts | Deadlines and progress signals |
| Relying solely on `EmbeddedChannel` for real-network claims | No real TCP congestion | Add integration/network tests |

## 17. Hands-On Lab: Real-Time Notification System

**Context:** a Netty server pushes task status notifications to tens of thousands of WSS clients. Some clients read slowly, some background the app, and some lose connectivity for several minutes.

Design step by step:

1. Configure `WriteBufferWaterMark` and emit metrics on writable/unwritable transitions.
2. Give each client a `BoundedWsSender` limiting both bytes and message counts.
3. Progress statuses only need the latest version: add coalescing by `taskId` instead of queuing every stale snapshot.
4. Persist durable notifications (e.g., “task completed”) in an event store with sequence numbers; on reconnect, clients send their last ACKed offset to resync.
5. When a client stays unwritable past the deadline, stop emitting business messages and close the session.
6. Test at least three client profiles: fast, briefly slow then recovering, and continuously slow.
7. Observe total queue bytes, coalesced/dropped counts, unwritable duration, and latency impact on healthy clients.

### Self-Check Questions

1. Why does `isWritable()` returning `true` not prove the client processed every message?
2. Why can a 256 KiB per-client limit still OOM a node when connection counts are high?
3. When a queue holds unwritten `ByteBuf` instances, who must `release()` if the client closes?
4. For an ordered delta stream, why can't old deltas be deleted arbitrarily?
5. What is wrong with a publisher continuously calling `eventLoop.execute(...)` and checking quota only inside the callback?
6. When is coalescing better than disconnecting, and when are ACKs/replay needed?
7. Why cap messages per drain batch even while the Channel stays writable?

**Suggested answers:** (1) `isWritable()` only reflects transport/pipeline write capacity; (2) total budget is the sum of many quotas plus overhead; (3) the queue currently owns those references; (4) the client loses consistent state; (5) the task queue bloats before admission runs; (6) coalescing suits replaceable snapshots, while ACKs/replay protect mandatory data; (7) to yield the EventLoop and maintain fairness across Channels.

## 18. Conclusion

Handling slow receivers in Netty requires more than watching `ChannelOutboundBuffer`. `isWritable()` and `WriteBufferWaterMark` tell you when to slow down sending, yet **do not bound all memory automatically** and never guarantee the client application processed the data.

A stable system relies on **quota-checked admission**, **bounded queues**, **batched draining**, **overflow policies grounded in data semantics**, **deadlines for non-progressing clients**, and **clean lifecycle management for reference-counted buffers**. For critical events, propagate backpressure upstream and use controlled ACKs and replay. These practices protect heap/direct memory, keep the EventLoop unblocked, and prevent one slow client from cascading across the entire service.

### References

- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html).
- [Netty 4.1 API — ChannelOutboundBuffer](https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html).
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html).
- [Netty 4.1 API — ChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html).
- [Netty 4.1 API — ChannelDuplexHandler](https://netty.io/4.1/api/io/netty/channel/ChannelDuplexHandler.html).
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html).
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html).
- [Netty 4.1 API — ByteBuf](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html).
- [Netty 4.1 API — ReferenceCounted](https://netty.io/4.1/api/io/netty/util/ReferenceCounted.html).
