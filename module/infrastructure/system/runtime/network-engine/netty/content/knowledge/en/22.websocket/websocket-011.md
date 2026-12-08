# Throttling Slow Clients When Broadcasting Messages to Many WebSocket Connections in Netty

## 1. Problem and Objectives

In WebSocket systems, a server frequently **broadcasts the same event to hundreds or thousands of connections**: price feeds, match state, real-time logs, notifications, or dashboard updates. Clients do not consume data at the same speed. A device on a weak network, a frozen browser tab, or a temporarily congested TCP connection can read slower than the server's broadcast rate.

If the application keeps calling `writeAndFlush()` without bounds, messages destined for slow clients pile up in outbound queues, raising memory usage, latency, and the risk of impacting other connections.

This lesson belongs to the **WebSocket** chapter of the **`RUNTIME_NETWORK_ENGINE_NETTY`** module: building asynchronous network clients/servers with Netty using `Channel`, `EventLoop`, `ByteBuf`, reference counting, backpressure, pipelines, and testing. After this lesson, you will be able to:

- Explain the data flow from one producer to many WebSocket connections and where backlogs form.
- Use `Channel.isWritable()`, `WriteBufferWaterMark`, and the `channelWritabilityChanged()` event for their intended purpose.
- Design a **per-client bounded queue** with an explicit policy when a client becomes too slow.
- Broadcast messages asynchronously while preserving per-connection order, avoiding blocking the `EventLoop`, and preventing `ByteBuf` leaks.
- Distinguish writing into Netty, writing to the socket, and the client application actually processing the message successfully.
- Test/monitor backpressure and compute service-wide memory budgets.

## 2. Why Can a Single Slow Client Cause Harm?

Suppose a server receives new updates 100 times/second and builds an 8 KiB WebSocket message each time to broadcast to 5,000 clients.

If one client can only consume 100 KiB/second while the server attempts to send ~800 KiB/second to it, the backlog growth rate is roughly:

```text
Backlog rate ≈ 800 KiB/s − 100 KiB/s = 700 KiB/s

After 60 seconds ≈ 42,000 KiB ≈ 41 MiB
```

That is just a single client. When many clients slow down together, total memory can climb rapidly. A server's `writeAndFlush()` succeeding **does not prove the client is keeping up**: asynchronous writes can be buffered locally before data ever leaves the host.

```mermaid
flowchart LR
    P[Event producer] --> F[Fanout/Broadcaster]
    F --> A[Channel A - fast]
    F --> B[Channel B - slow]
    F --> C[Channel C - disconnected]
    A --> OA[Low backlog]
    B --> OB[Growing backlog]
    C --> OC[Error/close detected]
    OB --> D[Queue cap & slow-client policy]
```

**Design principle:** each connection maintains its own outbound state and limits, so client B neither buffers data unboundedly nor forces client A to wait.

### 2.1. Distinct Buffer Layers

| Layer | What can it hold? | Who controls it? |
| --- | --- | --- |
| Event source | New events before fanout | Producer, broker, stream processor |
| Per-client application queue | Messages awaiting permission to write to `Channel` | Application; must enforce limits |
| Netty outbound buffer | Writes accepted yet not fully drained by transport | Netty; observed via writability/watermarks |
| TLS, encoder, and transport | Protocol-processed data, potentially with own buffers | Pipeline and transport |
| TCP send buffer / wire | Bytes awaiting OS and network transmission | TCP/OS |

A limit inside Netty **does not automatically bound** application-created queues, pending tasks queued on an `EventLoop`, or buffers outside Netty.

## 3. Netty's Outbound Backpressure Mechanism

Netty provides `WriteBufferWaterMark` with two thresholds: `low` and `high`. When pending bytes in the outbound buffer exceed the high mark, `Channel.isWritable()` can flip to `false`. When pending bytes drop below the low mark, the channel can return to `true`, and the pipeline receives a writability-changed event.

Example:

```java
import io.netty.channel.WriteBufferWaterMark;

channel.config().setWriteBufferWaterMark(
    new WriteBufferWaterMark(32 * 1024, 128 * 1024)
);
```

- `low = 32 KiB`: threshold to resume writability after being blocked.
- `high = 128 KiB`: warning threshold that outbound backlog is high.
- The two thresholds create **hysteresis**, preventing rapid state flapping when byte counts hover near one mark.

`WriteBufferWaterMark` is a **throttling signal**, not a hard cap on all memory. A single huge message or data sitting in other layers can still push actual usage beyond the watermark.

Key APIs to remember:

| API / event | Usage |
| --- | --- |
| `channel.isWritable()` | Should we continue pushing more data frames into the outbound buffer right now? |
| `channelWritabilityChanged(ctx)` | Signals that the channel is writable again so queue draining can resume |
| `channel.bytesBeforeUnwritable()` | Advisory remaining outbound capacity before hitting unwritable threshold |
| `channel.bytesBeforeWritable()` | Advisory bytes needing to drain before becoming writable again |
| `ChannelFuture` from `write()/writeAndFlush()` | Receives the asynchronous outcome of the Netty write operation |
| `channel.config().setAutoRead(false)` | Pauses inbound reads; does **not** solve outbound broadcast backlogs on its own |

When `isWritable() == false`, `write()` **is not automatically rejected**. If the application keeps writing anyway, buffers will continue growing. You must enforce your own throttling policy.

### 3.1. Do Not Wait Synchronously on ChannelFuture

Wrong inside an `EventLoop`:

```java
// DO NOT do this inside a Netty handler:
channel.writeAndFlush(frame).sync();
```

Blocking operations like `sync()`/`await()` on the EventLoop can deadlock or stall the thread serving many connections. Instead:

```java
channel.writeAndFlush(frame)
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
```

`ChannelFuture` completing successfully means the write succeeded at the corresponding Netty/transport layer. It **is not confirmation that the client application read, displayed, or persisted the message**. If business delivery guarantees are needed, design separate application-layer ACKs and replay mechanisms.

## 4. Choose a Slow-Client Policy Before Writing Code

Not every WebSocket stream requires the same delivery guarantees.

| Data | Appropriate policy | Rationale |
| --- | --- | --- |
| Market prices or dashboard state needing only latest value | Coalesce updates by key, replacing stale entries with newest | Avoids sending obsolete data |
| Best-effort real-time telemetry/charts | Drop older updates or sample, counting drops | Keeps latency low, bounds memory |
| Chat, order status, critical notifications | Bound queue; on overflow, close connection and require resync | Must not silently drop pieces of an ordered history |
| Mandatory guaranteed delivery | Durable storage, offset/sequence, ACK, reconnect/replay | WebSocket/TCP alone does not confirm app processing |

In the implementation example below, we choose the **close overly slow clients** policy when the queue hits its cap. This policy is easy to test, protects healthy clients, and avoids message-ordering ambiguity. Upon closure, the client can reconnect and fetch current state or replay per application design.

If choosing drop/coalesce, operate on **complete business messages**—never drop a random `ContinuationWebSocketFrame` mid-sequence. Dropping a middle fragment corrupts the WebSocket message.

## 5. Bounded Per-Connection Fanout Architecture

A reliable broadcaster should have three layers:

1. **Producer/fanout:** prepare the payload once and dispatch to subscribers without blocking I/O.
2. **Per-client queue:** buffer pending messages while counting **both bytes and message count**; reject overload before allocating more frames/`ByteBuf`s.
3. **Netty outbound:** `write` only while the channel is writable; `flush` in batches; resume on `channelWritabilityChanged`.

A subtle pitfall is that the producer may run on a thread **other than** the `EventLoop`. If you only check and enqueue after submitting `eventLoop().execute()`, millions of pending runnables can pile up **before** queue counters update. Solution: **reserve quota at message submission time**, then schedule the EventLoop task.

### 5.1. Managing One Client's Quota

The Netty 4.1 example below limits: max payload 32 KiB, max 256 KiB or 128 pending messages per client. Sizes and limits are illustrative and must be tuned against real traffic.

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

import java.util.ArrayDeque;
import java.util.concurrent.RejectedExecutionException;

final class ClientMailbox {
    static final int MAX_MESSAGE_BYTES = 32 * 1024;

    private static final long MAX_STAGED_BYTES = 256 * 1024;
    private static final int MAX_STAGED_MESSAGES = 128;
    private static final int MAX_WRITES_PER_DRAIN = 32;

    private final Channel channel;
    private final ArrayDeque<byte[]> queue = new ArrayDeque<>();
    private final Object quotaLock = new Object();

    // guarded by quotaLock
    private long stagedBytes;
    private int stagedMessages;

    private volatile boolean closed;

    ClientMailbox(Channel channel) {
        this.channel = channel;
    }

    // May be called from any producer thread.
    void offer(byte[] immutableUtf8) {
        if (immutableUtf8.length > MAX_MESSAGE_BYTES) {
            throw new IllegalArgumentException("Message exceeds limit");
        }

        boolean admitted;
        synchronized (quotaLock) {
            admitted = !closed
                && stagedMessages < MAX_STAGED_MESSAGES
                && stagedBytes + immutableUtf8.length <= MAX_STAGED_BYTES;

            if (admitted) {
                stagedMessages++;
                stagedBytes += immutableUtf8.length;
            }
        }

        if (!admitted) {
            if (!closed) closeSlowClient();
            return;
        }

        try {
            channel.eventLoop().execute(() -> {
                if (closed || !channel.isActive()) {
                    releaseQuota(immutableUtf8);
                    return;
                }

                // Only the EventLoop owns and mutates this queue.
                queue.addLast(immutableUtf8);
                drain();
            });
        } catch (RejectedExecutionException rejected) {
            releaseQuota(immutableUtf8);
            closeSlowClient();
        }
    }

    // Call only on the channel's EventLoop.
    void drain() {
        if (closed || !channel.isActive()) {
            clearQueue();
            return;
        }

        int writes = 0;
        while (channel.isWritable()
                && !queue.isEmpty()
                && writes < MAX_WRITES_PER_DRAIN) {

            byte[] payload = queue.removeFirst();

            // Each channel gets its own ByteBuf. Netty owns the frame
            // after write(); do not release a written frame manually.
            TextWebSocketFrame frame = new TextWebSocketFrame(
                true, 0, Unpooled.copiedBuffer(payload));

            channel.write(frame)
                   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

            // Message moved into Netty's outbound buffer.
            releaseQuota(payload);
            writes++;
        }

        if (writes > 0) channel.flush();

        // Yield EventLoop for other tasks after each batch.
        if (!queue.isEmpty() && channel.isWritable()) {
            channel.eventLoop().execute(this::drain);
        }
        // If unwritable, wait for channelWritabilityChanged().
    }

    void onWritable() {
        // Called from handler on the same EventLoop.
        if (channel.isWritable()) drain();
    }

    void onDisconnected() {
        // Called from handler on EventLoop; late offer tasks
        // will see closed and return their reserved quota.
        closed = true;
        clearQueue();
    }

    private void clearQueue() {
        byte[] payload;
        while ((payload = queue.pollFirst()) != null) {
            releaseQuota(payload);
        }
    }

    private void releaseQuota(byte[] payload) {
        synchronized (quotaLock) {
            stagedBytes -= payload.length;
            stagedMessages--;
        }
    }

    private void closeSlowClient() {
        closed = true;
        // close() is safe from non-EventLoop threads:
        // Netty marshals the operation onto the channel.
        channel.close();
    }
}
```

Design notes on the code:

- `quotaLock` guards only short counter increments/decrements; it never locks around network I/O. Checking **both bytes and message count** stops floods of empty or tiny messages from bypassing limits.
- `stagedBytes`/`stagedMessages` cover messages **admitted whose task has not yet run** as well as messages sitting in `queue`. Once handed to Netty via `write()`, quota is released; downstream bytes are then governed by outbound watermarks.
- All operations on `ArrayDeque` run on the **channel's own EventLoop**, needing no extra queue synchronization.
- `MAX_WRITES_PER_DRAIN` avoids writing thousands of messages in one callback. If the channel stays writable, the next drain batch is scheduled on the EventLoop.
- `channel.write()` calls are batched and flushed once via `channel.flush()`. Calling `writeAndFlush()` per message can create excessive flushes during dense broadcasts.
- `Unpooled.copiedBuffer(payload)` gives each client its own outbound data; the `immutableUtf8` array shared across subscribers is **read-only** and never mutated. Zero-copy optimizations require clear mastery of reference counting, `retainedDuplicate()`, and buffer ownership.
- `ChannelFutureListener.CLOSE_ON_FAILURE` closes the connection on write errors. Frames already handed to Netty are processed/released by the channel's outbound lifecycle. Payloads still in the app queue are cleared in `onDisconnected()`.

**Example limitations:** per-client queues protect only individual connections. Production systems also need node-wide global quotas, observability metrics, durable storage if replay is required, clear error/close policies, and tests for disconnect races. For very large payloads, throttle at the producer and consider message splitting or streaming designs.

### 5.2. Fanout and Pipeline Integration

A hub maintains the set of mailboxes for clients that completed the WebSocket handshake:

```java
import java.nio.charset.StandardCharsets;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

final class FanoutHub {
    private final Set<ClientMailbox> clients =
        ConcurrentHashMap.newKeySet();

    void subscribe(ClientMailbox mailbox) {
        clients.add(mailbox);
    }

    void unsubscribe(ClientMailbox mailbox) {
        clients.remove(mailbox);
    }

    void broadcast(String message) {
        byte[] utf8 = message.getBytes(StandardCharsets.UTF_8);

        if (utf8.length > ClientMailbox.MAX_MESSAGE_BYTES) {
            throw new IllegalArgumentException("Broadcast is too large");
        }

        for (ClientMailbox client : clients) {
            client.offer(utf8);
        }
    }
}
```

Each `broadcast()` encodes UTF-8 once. Each mailbox creates its own `TextWebSocketFrame` and `ByteBuf` only when permitted to send, saving memory on queued messages compared to pre-allocating all outbound frames upfront.

The server handler registers the client **only after the WebSocket handshake completes**; TCP `channelActive()` does not mean the connection has upgraded to WebSocket:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

final class SubscriberHandler extends ChannelInboundHandlerAdapter {
    private final FanoutHub hub;
    private ClientMailbox mailbox;

    SubscriberHandler(FanoutHub hub) {
        this.hub = hub;
    }

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt)
            throws Exception {
        if (evt instanceof WebSocketServerProtocolHandler.HandshakeComplete) {
            mailbox = new ClientMailbox(ctx.channel());
            hub.subscribe(mailbox);
        }
        super.userEventTriggered(ctx, evt);
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        if (mailbox != null) mailbox.onWritable();
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        cleanup();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) throws Exception {
        cleanup();
    }

    private void cleanup() {
        if (mailbox != null) {
            hub.unsubscribe(mailbox);
            mailbox.onDisconnected();
            mailbox = null;
        }
    }
}
```

Place this handler **after** `WebSocketServerProtocolHandler` so it receives the handshake event. Each `Channel` must receive **a separate `SubscriberHandler` instance**, since it holds the `mailbox` field; never use `@Sharable` on handlers like this.

Server pipeline initialization example:

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

final class WsInitializer extends ChannelInitializer<SocketChannel> {
    private final FanoutHub hub;

    WsInitializer(FanoutHub hub) {
        this.hub = hub;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.config().setWriteBufferWaterMark(
            new WriteBufferWaterMark(32 * 1024, 128 * 1024));

        ChannelPipeline p = ch.pipeline();
        p.addLast(new HttpServerCodec());
        p.addLast(new HttpObjectAggregator(64 * 1024));
        p.addLast(new WebSocketServerProtocolHandler("/ws"));
        p.addLast(new SubscriberHandler(hub));
    }
}
```

`HttpObjectAggregator` here only aggregates the **HTTP request before handshake**. If the application needs to reassemble inbound fragmented WebSocket data from clients, configure inbound handling accordingly; that is separate from outbound fanout throttling.

### 5.3. Timeline of a Slow Client

```text
t0: Channel writable=true
    → producer sends A, B, C; mailbox forwards to channel.write()

t1: outbound buffer exceeds high watermark
    → Netty fires channelWritabilityChanged; isWritable=false

t2: producer continues emitting D, E, F...
    → mailbox buffers messages in finite-quota queue
    → stops writing to the unwritable channel

t3: TCP/Netty drains outbound below low watermark
    → isWritable=true; channelWritabilityChanged
    → mailbox.drain() writes a batch, then flush()

t4: application queue hits limit before client recovers
    → rejects further data, closes client per policy
    → other clients continue receiving normally
```

## 6. Pitfalls During Parallel Fanout

### 6.1. Message Ordering per Connection

WebSocket/TCP preserves the order of **frames actually written into the same Channel**. However, if two producers concurrently invoke `broadcast(A)` and `broadcast(B)` from different threads, those calls do not automatically produce one globally consistent business order across all connections.

If every client must observe events in a deterministic order, assign a `sequenceId` at the source and serialize events through a dispatcher/broker ahead of fanout. Clients need deduplication, gap detection, and resync rules on reconnect.

### 6.2. Do Not Let Slow Clients Starve the EventLoop

Multiple channels share a single `EventLoop`. When a handler executes heavy computation or synchronous I/O, every channel bound to that EventLoop suffers. `drain()` should stay brief, run within a per-turn budget, and perform only asynchronous Netty operations.

Expensive tasks such as large JSON serialization, application compression, database queries, file writes, or blocking broker reads should happen ahead of fanout or on an appropriate executor. Still, offloading to an executor must also enforce **bounded queues** rather than shifting the backlog elsewhere.

### 6.3. Commonly Misunderstood APIs

- `ChannelGroup.writeAndFlush(...)` is convenient for broadcasting, yet if you need per-client queue quotas, coalescing, disconnect policies, and metrics, you still need custom coordination; a bare broadcast call provides no slow-client policy.
- `AUTO_READ=false` throttles **inbound data read from the socket**; it does not stop another broadcaster from pushing outbound writes to this client.
- `ChannelTrafficShapingHandler` paces traffic rate, yet does not replace queue budgets and policies when downstream falls severely behind.
- Calling `writeAndFlush()` without checking `isWritable()` will continue growing backlogs.
- `writeBufferWaterMark` tracks pending bytes via Netty accounting; it is neither a hard RAM cap nor a substitute for application-level quotas.

## 7. Memory Budgeting and System Load Calculation

Assume an illustrative configuration:

| Parameter | Value |
| --- | ---: |
| Max app queue per client | 256 KiB |
| High watermark per channel | 128 KiB |
| Max message per broadcast | 32 KiB |
| Concurrent connections | 10,000 |

If every client becomes slow at once, just the first two layers represent a theoretical scale around:

```text
10,000 × (256 + 128) KiB
= 3,840,000 KiB
≈ 3.66 GiB
```

This is **not a strict upper bound**: outbound buffers can overshoot the high watermark, and encoders/TLS/OS/Java objects consume additional resources. Crucially, per-client limits alone are **not enough**; you must also verify node-wide total budgets and deployment sizing.

Choose thresholds based on:

- Actual event sizes and rates, burst peaks, and acceptable latency.
- Connections per node and RAM budget.
- Replay policies / loss tolerance for each data stream.
- RTT profiles, bandwidth, TCP congestion, and fraction of weak-network clients.

For example, if a dashboard needs only the latest state, flushing 50 stale updates to a recovering client is usually worse than sending the **latest snapshot** and resuming deltas.

## 8. System Observability and Testing

A monitoring dashboard should track at minimum:

| Metric | Meaning |
| --- | --- |
| Connected channel count | Fanout scale |
| Channels with `isWritable()=false` | Fraction of clients experiencing backpressure |
| Per-client queued messages/bytes, p95/p99, and max | Backlog severity and outlier clients |
| Closes due to slow client | Impact of protective disconnect policy |
| Dropped/coalesced message count, if applicable | Best-effort data loss |
| Time from publish to outbound write submission | Application queue latency |
| `ChannelFuture` outcomes, write errors, and connection resets | Outbound path health |
| EventLoop task delay, node CPU, and RAM | Whether fanout is overloading shared resources |

When reading metrics, distinguish when `write` finishes from when the client processes the message. Never name a metric `deliveryLatency` if it actually only measures up to `ChannelFuture` completion.

### 8.1. Essential Test Cases

| Scenario | What must be verified |
| --- | --- |
| 10 fast clients, 1 slow client | Fast clients keep receiving; slow client backlog is bounded |
| Slow client recovers | Continues receiving remaining messages in order after writable event |
| Client never recovers | Queue hits quota, connection closes, memory is reclaimed |
| Producers sending concurrently across threads | Quotas stay accurate, no data corruption; business order clearly defined |
| 128 empty or tiny messages | Still caught by the **message count** limit |
| Message exceeding 32 KiB | Producer rejects size before fanout |
| Disconnect while EventLoop tasks are pending | No leaked reservations or buffers; late tasks do not write |
| Write failure | Listener closes channel and cleanup runs cleanly |
| Many channels cross watermark together | Total node RAM stays within budget |
| Sustained producer rate > network rate | Policy triggers without unbounded memory growth |

`EmbeddedChannel` is great for testing pipeline logic, writability, and message lifecycles within Netty. To test genuinely slow clients, add **real-socket integration/load tests** (optionally using network shaping to throttle bandwidth and raise RTT), because `EmbeddedChannel` does not faithfully model kernel TCP send buffers, TLS, or real network effects.

A useful load test: emit steadily at 100 messages/second, pause socket reads on a subset of clients for a period, and measure p99 queue depth, unwritable channels, memory, fast-client continuity, and time to disconnect slow clients.

## 9. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Unconditional `writeAndFlush()` to every client | Slow connections pile up outbound bytes | Check writability, add per-client queue quotas |
| Scheduling EventLoop task before checking quota | Task queue explodes while data queue looks small | Reserve quota **before** scheduling |
| Bounding bytes without bounding message count | Tiny/empty messages create huge object overhead | Bound both bytes and message count |
| Reusing one `WebSocketFrame` across multiple channels | Broken ownership/refcounts or double release | Create per-channel frames or use retain/duplicate properly |
| Calling `sync()` inside handlers | Blocks EventLoop, risks deadlocks | Use async listeners |
| Dropping arbitrary fragments | Corrupts WebSocket messages | Coalesce/drop by complete business messages |
| Treating write future as client ACK | Assumes delivery when client hasn't processed | Add sequences, ACKs, replay at application layer |
| Failing to clear queues on disconnect | Holds payloads and reservations too long | Clean up in `channelInactive()`/`handlerRemoved()` |
| Ignoring node-wide total budget | Thousands of "small" queues still consume GiBs | Enforce node-wide limits, scale, and load-test |

## 10. Implementation Checklist and Review Questions

Before taking WebSocket fanout into production, verify:

1. Payloads have a max size and an explicit data policy (lossless, best-effort, latest-state).
2. Each channel has an isolated queue bounded by both bytes **and** message count; producers cannot enqueue tasks unboundedly.
3. Watermarks align with RAM and connection count; `channelWritabilityChanged` triggers draining again.
4. Sending is asynchronous and never blocks the EventLoop; `write`/`flush` are batched sensibly.
5. Messages and `ByteBuf`s have clear ownership; disconnects and write errors clean up all resources.
6. Metrics and tests cover slow clients, disconnects, bursts, concurrent producers, races, and global limits.

Test yourself:

- Why does `isWritable() == false` not stop `channel.write()` from accepting more data?
- Why is checking quota inside `eventLoop().execute()` insufficient when producers emit very rapidly?
- How should a stock-quote feed behave differently from a chat server when a client is slow?
- Does closing an overly slow client guarantee earlier messages were processed by the client?
- Does setting `high=128 KiB` guarantee a client never consumes more than 128 KiB of RAM?
- Does `setAutoRead(false)` solve a subscriber reading outbound broadcasts slowly?

### References

- **Netty 4.1 API:** `Channel.isWritable()`, `Channel.bytesBeforeUnwritable()`, `Channel.bytesBeforeWritable()`, `ChannelInboundHandler.channelWritabilityChanged()`, `ChannelConfig.setWriteBufferWaterMark()`, `WriteBufferWaterMark`.
- **Netty 4.1 API:** `ChannelFuture`, `ChannelFutureListener`, `WebSocketServerProtocolHandler.HandshakeComplete`, `TextWebSocketFrame`, and `ByteBuf`.
- **RFC 6455:** WebSocket frames, fragmentation, control frames, close handshake.
- **Implementation note:** figures, limits, and policies in this lesson are learning examples; determine production parameters by measuring actual service load.
