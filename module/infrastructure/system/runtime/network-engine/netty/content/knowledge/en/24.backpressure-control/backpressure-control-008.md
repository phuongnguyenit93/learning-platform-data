# Throttling a Bridge or Proxy Between Two Channels in Netty

> **Chapter:** Load Control  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Scope:** Asynchronous Netty client/server, `Channel`, `EventLoop`, inbound/outbound pipeline, `ByteBuf`, and backpressure when one connection receives data and forwards it to another. Main examples use **TCP byte streams**; differences for TLS, HTTP/WebSocket, and UDP are explained separately.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe a **two-Channel bridge/proxy** and identify which side is the data source and which is the write target.
2. Explain how one side reading faster than the other can write causes data to accumulate in `ByteBuf`, outbound buffers, and `EventLoop` queues.
3. Throttle **A → B** based on **B**'s writability, while throttling **B → A** based on **A**'s writability.
4. Distinguish `Channel.isWritable()`, `channelWritabilityChanged()`, `ChannelConfig.setAutoRead(false)`, and `ChannelFuture`.
5. Design byte/message quotas **before** dispatching writes to another EventLoop, preserving accurate reference counts when transferring `ByteBuf`.
6. Handle connection failures, mid-stream disconnects, half-close, handshakes, and appropriate close policies.
7. Build tests for slow peers, both sides slow, asynchronous races, write errors, and memory leaks.

## 2. What Is a Bridge/Proxy?

A **bridge** or **TCP proxy** accepts data from one `Channel` and forwards it to another `Channel`. For example, a gateway accepts a connection from client A, opens a connection to upstream server B, and forwards data in both directions.

```text
Client A                  Netty Proxy                         Server B
   |                   +----------------+                        |
   | ---- TCP bytes -->| Channel A      |--- TCP bytes -------->|
   |                   |      A → B     |                        |
   | <-- TCP bytes ----| Channel B      |<-- TCP bytes ---------|
   |                   |      B → A     |                        |
   |                   +----------------+                        |
```

**Both directions are independent data streams for throttling:**

- **A → B:** receives from Channel A, writes to Channel B. If B writes slowly, slow down/pause **reading from A**.
- **B → A:** receives from Channel B, writes to Channel A. If A writes slowly, slow down/pause **reading from B**.

A TCP connection being reported *writable* by Netty's outbound buffer does not mean the remote application has read or processed those bytes.

A bridge differs from a standard request-handling server: data can pass through the proxy very fast, yet the proxy **must not use unbounded memory** to absorb speed mismatches between two networks.

### 2.1. Practical Example

Suppose A sends data to the proxy at 12 MiB/s while the path to B can only transmit 2 MiB/s.

```text
Ingress on A → B:         12 MiB/s
Egress on A → B:           2 MiB/s
Backlog grows roughly:    10 MiB/s

After 30 seconds without throttling:
30 × 10 MiB ≈ 300 MiB pending data
```

If the proxy serves 2,000 connection pairs concurrently, the impact is far worse. Adding RAM merely delays when the failure occurs. You must **propagate pressure back to reader A**.

## 3. Where Does Data Accumulate Along A → B?

```mermaid
flowchart LR
    A[OS receive buffer A] --> R[Channel A read]
    R --> I[Inbound ByteBuf / decoder]
    I --> T[Pending task on EventLoop B]
    T --> O[Channel B outbound buffer]
    O --> K[OS send buffer B]
    K --> S[Server B]
    W{B writable?} -. signal .-> P[Pause/resume reading A]
    O --> W
    P -. throttle .-> R
```

Accumulation can occur in multiple places:

| Location | Cause | Mitigation |
| --- | --- | --- |
| TCP receive buffer of A | Proxy stops reading A | TCP flow control slows sender A at the transport layer |
| Decoder/cumulation on A | Not enough bytes to form a frame or assembling a message | Frame/message limits, timeouts, connection caps |
| EventLoop B task queue | A schedules writes faster than B drains them | Enforce quota **before** scheduling forwarding |
| Netty outbound buffer of B | `write()` faster than socket B can push bytes out | `WriteBufferWaterMark`, inspect `B.isWritable()` |
| TLS/encoder and socket B | Encryption or slow network | In-flight limits, metrics, and timeout policies |
| Proxy-owned private queue | A keeps reading while B is unready | Bounded queue by both bytes **and** item count |

No single counter measures all retained memory. `B.isWritable()` is a key signal, yet does not replace application quotas or node-wide memory caps.

## 4. Golden Rule: Check the *Target* Channel, Throttle the *Source* Channel

For direction **A → B**, the question is: “Can B still accept more writes from the proxy?” If not, pause reading further from A.

| Condition | Correct Reaction for A → B |
| --- | --- |
| `B.isWritable() == true`, quota remains | Allow reading more from A |
| `B.isWritable() == false` | Pause auto-read on A |
| B becomes writable again and quota dropped | Resume reading A |
| B closed or write to B failed | Release owned data; close pair or handle half-close per policy |
| Quota A → B exceeded | Reject/close per policy; stop accumulating |

For direction **B → A**, swap the roles of A and B accordingly. Each direction maintains its own quota, read state, and counters.

**Do not confuse signals:** `A.isWritable() == false` concerns **writing out to A** (direction B → A); it does not directly tell you to stop reading A for direction A → B. To throttle A → B, check **B.isWritable()**.

### 4.1. Two Complementary Mechanisms

1. **`WriteBufferWaterMark`** on B indicates when pending outbound bytes are high or have drained. Above the high watermark, Netty can mark B unwritable; below the low watermark, Netty can make it writable again.
2. **`AUTO_READ`** on A controls whether to keep automatically reading inbound from A. Disabling auto-read curbs further data entering handlers; upstream TCP may still retain bytes in the receive buffer.

`setAutoRead(false)` **does not discard** already-decoded data or bytes already read into memory. `setAutoRead(true)` does not guarantee reading only one new message; a single read loop can emit **multiple `channelRead()` calls**, especially when a codec decodes multiple frames from one read.

Thus hard limits are needed in addition to toggling auto-read.

## 5. Choosing a Throttling Strategy

Two common approaches exist depending on desired control granularity.

### 5.1. Auto-Read Driven by Writability

Easy to understand and well-suited to TCP relays:

```text
When B turns unwritable:
    A.config().setAutoRead(false)

When B becomes writable again:
    A.config().setAutoRead(true)
```

Add extra guards: read A only if B is connected, the application is not closing, and A → B's queue/in-flight bytes remain within thresholds.

### 5.2. Manual Read Driven by Completion Signals

You can set `AUTO_READ=false` from the start and call `A.read()` explicitly when granting read permission. After writes to B complete, continue reading A if B is writable.

```text
A.read() -> A receives bytes -> B.writeAndFlush(...)
                               |
                        write future done
                               |
                     if B still writable
                               |
                            A.read()
```

This can reduce concurrent writes, yet **one `read()` does not guarantee only one `channelRead()`**; decoders can emit multiple messages in one read cycle. If strict caps are required, you still need quotas and per-message sizing.

This lesson uses **auto-read + in-flight quotas** to illustrate both `isWritable` signaling and memory budgeting together.

## 6. Baseline Configuration: Watermarks and Channel Pairs

Netty 4.1 example: the server uses `ServerBootstrap` to accept connection A; each A opens an outbound client channel B via `Bootstrap`. Only once B connects successfully are the two linked and allowed to start reading business traffic.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

WriteBufferWaterMark marks =
    new WriteBufferWaterMark(64 * 1024, 256 * 1024);

// For accepted Channel A:
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK, marks);

// For outbound Channel B:
clientBootstrap.option(
    ChannelOption.WRITE_BUFFER_WATER_MARK, marks);
```

`ServerBootstrap.childOption(...)` applies to accepted child channels; `Bootstrap.option(...)` applies to outbound channels. Both channels need watermarks because **each channel is simultaneously the source of one direction and the target of the other**.

A TCP proxy using manual reads before pairing should disable auto-read on both channels **from initialization**, for instance:

```java
serverBootstrap.childOption(ChannelOption.AUTO_READ, false);
clientBootstrap.option(ChannelOption.AUTO_READ, false);
```

If the proxy **terminates TLS** on one or both sides, disabling reads before the TLS handshake can prevent the handshake from progressing. Manage the handshake phase separately, switching to relay throttling only after the required handshakes succeed.

**Safe pairing sequence:**

1. Server accepts A, sets up A's pipeline/handlers, and does not grant payload read permission yet.
2. Proxy initiates async TCP connect to B via `Bootstrap.connect(...)`. Never block the `EventLoop` with `sync()`.
3. Once B is active, attach relay handlers on both A and B; bind A ↔ B on their respective EventLoops.
4. Once both sides are ready, enable conditional reading per writability/quotas.
5. If connecting B fails or A disconnects mid-connect, close/clean up the other half.

## 7. Java Example: Bidirectional Relay with Byte and Message Quotas

The snippet below illustrates a **TCP byte-forwarding handler**. Each Channel gets **one `RelayHandler` instance** paired with its corresponding peer. Assume these handlers sit after any required codecs and receive `ByteBuf` chunks to relay.

Policy used in the example:

- When pending reaches **256 KiB or 64 items**, pause reading the source.
- Resume only after pending drops to **64 KiB and 16 items** or less, and the peer is writable.
- Hard cap per direction: **512 KiB and 128 items**. If exceeded, close the pair to protect memory.
- All `pendingBytes`, `pendingItems`, and `pausedForQuota` state per handler is updated exclusively on the **source channel's EventLoop**.
- Inbound buffers transfer ownership to `peer.writeAndFlush(...)`. When unable to forward, call `ReferenceCountUtil.release(...)`.

### 7.1. Relay Handler

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

final class RelayHandler extends ChannelInboundHandlerAdapter {

    private static final long MAX_PENDING_BYTES = 512L * 1024;
    private static final int MAX_PENDING_ITEMS = 128;

    private static final long PAUSE_BYTES = 256L * 1024;
    private static final int PAUSE_ITEMS = 64;

    private static final long RESUME_BYTES = 64L * 1024;
    private static final int RESUME_ITEMS = 16;

    private volatile ChannelHandlerContext localCtx;

    // Read/write these fields ONLY on the source channel's EventLoop.
    private Channel peer;
    private RelayHandler reverseRelay;
    private long pendingBytes;
    private int pendingItems;
    private boolean pausedForQuota;
    private boolean closed;

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        localCtx = ctx;
        // Target unknown until TCP connect and bind() complete.
        ctx.channel().config().setAutoRead(false);
    }

    // Called once target Channel exists. May be called from another EventLoop.
    void bind(Channel target, RelayHandler reverse) {
        ChannelHandlerContext ctx = localCtx;
        if (ctx == null) {
            throw new IllegalStateException("Handler not added");
        }
        ctx.executor().execute(() -> {
            if (closed) return;
            this.peer = target;
            this.reverseRelay = reverse;
            refreshReadPermission();
        });
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // This example forwards ByteBufs only.
        if (!(msg instanceof ByteBuf)) {
            ReferenceCountUtil.release(msg);
            closePair();
            return;
        }

        Channel target = peer;
        if (closed || target == null || !target.isActive()) {
            ReferenceCountUtil.release(msg);
            closePair();
            return;
        }

        int bytes = ((ByteBuf) msg).readableBytes();

        // Hard cap checked BEFORE scheduling write
        // on target's EventLoop, even if target uses another thread.
        if (pendingItems >= MAX_PENDING_ITEMS
                || bytes > MAX_PENDING_BYTES - pendingBytes) {
            ReferenceCountUtil.release(msg);
            closePair();
            return;
        }

        pendingItems++;
        pendingBytes += bytes;

        if (pendingBytes >= PAUSE_BYTES
                || pendingItems >= PAUSE_ITEMS) {
            pausedForQuota = true;
        }
        refreshReadPermission();

        // Transfer ownership of msg to target's Netty outbound pipeline.
        target.writeAndFlush(msg).addListener((ChannelFutureListener) f -> {
            Runnable completedOnSource = () -> {
                pendingItems--;
                pendingBytes -= bytes;

                if (!f.isSuccess()) {
                    closePair();
                    return;
                }
                refreshReadPermission();
            };

            // Write future may complete on target's EventLoop.
            // Counters belong to source's EventLoop.
            if (ctx.executor().inEventLoop()) {
                completedOnSource.run();
            } else {
                ctx.executor().execute(completedOnSource);
            }
        });
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        // This channel's writability affects reading on the
        // OPPOSITE channel, where this channel is the write target.
        if (reverseRelay != null) {
            reverseRelay.scheduleReadRefresh();
        }
        ctx.fireChannelWritabilityChanged();
    }

    // Called even when the two Channels are on different EventLoops.
    private void scheduleReadRefresh() {
        ChannelHandlerContext ctx = localCtx;
        if (ctx == null) return;
        if (ctx.executor().inEventLoop()) {
            refreshReadPermission();
        } else {
            ctx.executor().execute(this::refreshReadPermission);
        }
    }

    // Call only on source channel's EventLoop.
    private void refreshReadPermission() {
        if (pausedForQuota
                && pendingBytes <= RESUME_BYTES
                && pendingItems <= RESUME_ITEMS) {
            pausedForQuota = false;
        }

        Channel target = peer;
        boolean canRead = !closed
            && target != null
            && target.isActive()
            && target.isWritable()
            && !pausedForQuota;

        localCtx.channel().config().setAutoRead(canRead);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        closePair();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx)
            throws Exception {
        closePair();
    }

    private void closePair() {
        if (closed) return;
        closed = true;
        ChannelHandlerContext ctx = localCtx;
        if (ctx != null) {
            ctx.channel().config().setAutoRead(false);
            ctx.close();
        }
        Channel target = peer;
        if (target != null) target.close();
    }
}
```

This code forwards messages directly to the outbound pipeline without creating a third application-managed payload queue. `ByteBuf` instances accepted by `writeAndFlush` live within Netty's write lifecycle, while pending counters track data **already handed over whose write future has not yet completed**. When the write queue on the target EventLoop lags, quota is already accounted on the source EventLoop **before** the cross-thread task is enqueued.

**Known limitations of the example:** this is an educational skeleton, not a full production proxy. It closes the entire pair on overload/error; it omits connect timeouts, sophisticated half-close, retries, real metrics, node-wide limits, and TLS setup. If the application transforms data or maintains its own queue, account for memory retained in those components too.

### 7.2. Binding Two Handlers After Successful Connect

Suppose `front` is the accepted client Channel, `back` is the newly connected outbound Channel, and each pipeline has a `RelayHandler` attached:

```java
RelayHandler fromFront =
    front.pipeline().get(RelayHandler.class);
RelayHandler fromBack =
    back.pipeline().get(RelayHandler.class);

if (fromFront == null || fromBack == null) {
    front.close();
    back.close();
} else {
    fromFront.bind(back, fromBack);
    fromBack.bind(front, fromFront);
}
```

Calling `bind` dispatches state updates onto each channel's own EventLoop. Both sides verify peer readiness and enable reading when ready.

To minimize startup races, **track a “both ready” pairing state** before enabling reads in both directions, or assign the same EventLoop to both Channels when architecture permits. Even on the same EventLoop, quotas remain necessary because producer speed can outpace actual socket write throughput.

In a complete proxy implementation, connect logic must also handle A closing **while** B is still connecting, closing B promptly if B finishes connecting afterward.

## 8. Why Must Quota Be Enforced Before Crossing EventLoops?

A subtle bug when A and B use different EventLoops:

```java
// Easily builds backlog if A emits fast:
// Schedules task on B first, then checks quota on B.
target.eventLoop().execute(() -> {
    if (target.isWritable()) {
        target.writeAndFlush(msg);
    }
});
```

Suppose EventLoop A receives 10,000 `ByteBuf` instances/second while EventLoop B is busy. A can push thousands of tasks holding `ByteBuf` references onto B's queue **before** B runs them and flips `isWritable=false`. B's outbound watermarks do not necessarily reflect unexecuted tasks.

Correct rule:

1. On source A, check quota in **bytes and items**.
2. Transfer `ByteBuf` ownership to an async write on B only while quota remains.
3. When the write future completes, update quota back on EventLoop A.
4. On hitting the pause threshold, pause auto-read on A.
5. On hitting the hard cap from already-delivered reads/decodes, reject and close per policy.

In practice, per-direction quotas exclude kernel/TLS buffers. Add **proxy-node-wide** limits and decoder message/frame size caps.

### 8.1. Why Count Both Bytes and Items?

If each message is only a few bytes or even empty, a 512 KiB byte limit could still allow hundreds of thousands of tasks/objects. Conversely, one huge message can consume most of the budget in a single read.

Hence each direction needs at least:

- `pendingBytes`: payload bytes awaiting write futures.
- `pendingItems`: message/frame count awaiting completion.
- Pause/resume watermarks with **hysteresis**.
- A hard cap to stop a large decode batch from breaching pause thresholds.

## 9. ByteBuf Lifecycle and Ownership Rules

In Netty, inbound `ByteBuf` instances are normally owned by the pipeline. When received via `ChannelInboundHandlerAdapter`, the handler must forward or release properly.

| Scenario | Who Is Responsible? |
| --- | --- |
| A receives `ByteBuf` and calls `B.writeAndFlush(buf)` (enqueued cleanly) | Ownership transfers to B's outbound; handler A **must not** release again |
| B is no longer active before calling write | Handler A calls `ReferenceCountUtil.release(buf)` |
| Limiter rejects before calling write | Handler A releases the received buffer |
| Handler needs buffer after callback | Must `retain()` or copy, then release once |
| Passed through an application queue | Queue needs an owner, quotas, and cancel/close cleanup |
| Pair closes with pending writes | Netty handles/releases messages accepted into outbound; app cleans buffers it still owns |

The main code **does not** call `retain()` before `writeAndFlush` because it transfers ownership of **the entire `ByteBuf`** to Netty outbound. Use this pattern only when the buffer **is no longer used by the source handler** after the write call.

**Never send the same `ByteBuf` instance to multiple Channels** without dedicated reference counting. For multi-target fanout, create copies or `retainedDuplicate()` with proper per-outbound ownership.

### 9.1. Crucial Failure Path

Netty normally returns a `ChannelFuture` from `writeAndFlush` and reports failures asynchronously. A custom adapter layer might throw an exception *before* taking ownership. If you add custom wrappers, make clear the exact point where release responsibility transfers; never write a blind `catch` that releases a `ByteBuf` already passed into outbound, as that risks a **double release**.

## 10. Connection Close, Half-Close, and Write Failures

The relay example above uses a simple policy: if one side closes or fails, close the pair.

However, TCP supports **half-close**: A sends FIN (stops sending) while still wanting to receive data from B. In a half-close-aware proxy, you must:

1. Distinguish **input shutdown** from full channel closure where transport supports it.
2. After **all writes on A → B have completed**, shut down B's output instead of closing the whole socket immediately.
3. Keep direction B → A open to receive remaining responses.
4. Fully close both sides once both directions finish or encounter error/timeout.

Netty provides related APIs such as `ChannelInputShutdownEvent`, `ChannelOption.ALLOW_HALF_CLOSURE`, and `DuplexChannel.shutdownOutput()` on supporting transports. Do not enable half-close blindly across all protocols: HTTP request/response, WebSocket close handshakes, and application protocols have their own closure rules.

### 10.1. When Target B Fails

| Event | Action |
| --- | --- |
| `Bootstrap.connect(B)` fails | Close A; record upstream connect failure metric |
| `B.write(...)` future fails | Close pair, or retry only when protocol supports it |
| B stays unwritable for too long | Enforce timeout and slow-peer policy |
| A closes before B finishes connecting | Cancel/close B when connect completes or fails |
| Relay pair closes mid-flight across many writes | Reclaim quotas/references; stop scheduling new tasks |
| TLS handshake or cert verification fails | Do not forward application data; close and record error |

**Never blindly retry partially sent TCP payloads.** Write futures do not provide a business transaction boundary or guarantee the receiver did not already process earlier bytes. Retries/replays require application-level framing, sequencing, and semantics.

## 11. TLS, HTTP, WebSocket: Which Layer Should the Bridge Operate At?

Bridges can operate at different layers:

| Proxy Type | Data Forwarded by Handler | Specific Concerns |
| --- | --- | --- |
| **TCP passthrough** | Raw bytes from TCP A to TCP B without decoding app protocol | Byte throttling, half-close, timeouts |
| **TLS passthrough** | Encrypted TLS bytes; TLS terminates externally | Do not insert `SslHandler` to “decrypt” passthrough traffic |
| **TLS termination + re-encryption** | App bytes after A's `SslHandler`, re-encrypted through B's `SslHandler` | Two independent TLS handshakes, certs, timeouts, extra buffers |
| **HTTP reverse proxy** | HTTP requests/responses, bodies/chunks | Framing, request multiplexing, body size, timeouts, cancellation |
| **WebSocket proxy** | WebSocket frames or app messages | Fragmentation, control frames, Ping/Pong, Close, message sizes |
| **HTTP/2 proxy** | Multiplexed streams and frames | Per-stream/connection flow control, `WINDOW_UPDATE`, priority |

The `RelayHandler` in Section 7 forwards **`ByteBuf`**, fitting raw TCP. For HTTP/2 and WebSocket, preserve message boundaries, lifecycles, frame/control ordering, and protocol-specific policies. Never rely on `setAutoRead(false)` on an entire TCP channel as the sole fix for one slow HTTP/2 stream, because it blocks all other streams and control frames too.

When terminating TLS, read throttling must avoid blocking handshakes or required TLS control records. Separate the handshake phase from relay mode and measure TLS overhead rather than blindly reusing raw TCP thresholds.

### 11.1. Never Stall the Whole Proxy Because of One Slow Client

A node may host thousands of Channel pairs. Never share a global `paused` flag across all pairs, and never call `future.sync()` or `Thread.sleep()` on an EventLoop.

Each pair must maintain isolated limits and state. When many pairs slow down together, node-wide quotas or ingress admission must stop total allocated memory from exceeding service capacity.

## 12. Potential Logic Deadlocks

Bidirectional throttling can “hang” if signals are wired backwards or resume is forgotten.

### 12.1. Pausing the Wrong Channel

Wrong:

```java
// B is unwritable, yet reads on B are disabled.
// This throttles direction A → B backwards:
if (!back.isWritable()) {
    back.config().setAutoRead(false);
}
```

Correct data-flow rule: **B unwritable ⇒ slow reading A**. If A unwritable ⇒ slow reading B.

### 12.2. Missing the Writable-Recovery Event

If A pauses reading because B is unwritable without listening to B's `channelWritabilityChanged()`, A can stay paused forever even after B recovers.

B's handler must notify the **A → B** throttling state. When the two Channels sit on different EventLoops, dispatch the state update back to A's EventLoop.

### 12.3. Requiring Both Directions Writable Before Reading

A rule like “allow A and B to read only when **both `A.isWritable` and `B.isWritable`**” is overly conservative. It can stall B → A progress even when the bottleneck exists solely in A → B.

Evaluate each direction independently. If the protocol truly couples both directions causally (request/response or command protocols), add application-level coordination separately from raw TCP writability.

### 12.4. Forgetting In-Flight Data

`setAutoRead(false)` does not reclaim already-read messages, scheduled tasks, or `ByteBuf` instances sitting in outbound. Pausing reads alone without a hard limit/quota can still cause memory spikes when a decoder emits many messages in a single burst.

## 13. Optimizing High-Load Relays

### 13.1. Batching Write and Flush

Calling `writeAndFlush` per `ByteBuf` is readable and good for examples. For high throughput, issue multiple `write(...)` calls followed by one `flush()` in `channelReadComplete` to avoid excessive flushes.

Preserve **write and flush ordering on the target's EventLoop**, especially across EventLoops. Never assume cross-thread calls execute instantaneously or queue-free; watch scheduling so backlogs do not grow unchecked.

### 13.2. Using Manual Read When Tighter Control Is Needed

For protocols with clear message boundaries needing serialized writes, manual `read()` driven by write completion can be simpler. Still, if a decoder emits multiple messages from one read, you still need in-flight bounds. With TLS or HTTP/2, manual reads must coordinate with control traffic to avoid stalling the whole session.

### 13.3. Scaling Limits with Node Size

For example, if each direction holds up to 512 KiB and a node hosts 5,000 pairs:

```text
5,000 pairs × 2 directions × 512 KiB
= 5,120,000 KiB
≈ 4.88 GiB
```

This is merely the theoretical quota for app-measured pending bytes, **not an upper bound on RSS**. Outbound watermarks are not hard caps; TCP socket buffers, TLS, `ByteBuf` allocators, and object overhead are extra.

In production, set limits **per connection**, **per node**, and **per upstream/tenant** so one group of clients cannot starve others.

## 14. Testing a Bidirectional Relay

`EmbeddedChannel` helps test pipeline logic, reference counts, and synthetic writability events. To verify TCP flow control, cross-EventLoop scheduling, socket backlogs, and real TLS, run integration/load tests over real network connections.

### 14.1. Scenario Matrix

| Scenario | Expected Outcome |
| --- | --- |
| A sends while B is writable and quota remains | Bytes forward to B in exact order |
| B slow, outbound passes high watermark | Reading A pauses; B → A can still progress |
| B writable again below low watermark | A resumes once pending quota drains enough |
| A slow on direction B → A | Reading B pauses; A → B is not wrongly paused |
| Both A and B slow | Both directions enforce quotas independently; no unbounded queue |
| Single read decodes multiple messages | Hard cap prevents budget overrun without 1-read = 1-message assumption |
| A and B on different EventLoops | Counters and read decisions update on the right EventLoop |
| B closes right after A reads payload | ByteBuf is handed over or released cleanly; pair cleans up |
| Write future reports error | Closes per policy; no blind byte retries |
| Accepted A closes while B still connecting | B is cancelled/closed upon connect completion |
| Byte or item cap exceeded | Rejects/closes; stops scheduling unboundedly |
| Sustained load with non-reading peer | RAM and pending task counts stay bounded |
| TLS handshake incomplete | Application data relay does not start early |
| Half-close enabled | Appropriate write side shuts down only after flushing its pending data |

### 14.2. Checking Reference Counts

If an inbound `ByteBuf` is not forwarded because the peer is inactive, return the reference. If already handed over to outbound, do not double-release. With `EmbeddedChannel`, inject `ByteBuf` into the pipeline, read outbound from the peer, and release the buffer in the test; finish with `finishAndReleaseAll()` so no test buffers linger.

Never write a test asserting only that a `paused` boolean became true: verify that **the source actually stops reading**, **resumes once the peer recovers**, and payloads are never duplicated or reordered.

### 14.3. Measuring Real-World Metrics

| Metric | Purpose |
| --- | --- |
| Active proxy pair count | Scale |
| Unwritable A/B connection count | Outbound pressure |
| Paused duration per direction | Bottleneck duration |
| Pending bytes/items per direction, p95/p99 | In-flight data |
| Max pending write age | Detect “hung” peers |
| Quota-triggered closes | Slow-peer rate |
| Connect failures, timeouts, resets | Upstream health |
| EventLoop task latency | Task scheduling congestion |
| Heap, direct memory, RSS, GC | OOM risk |
| Bidirectional throughput and RTT | Pinpoint network/target bottlenecks |

Combine ingress/egress throughput with pending bytes to tell whether congestion comes from the network, application processing, or the EventLoop. Never look at a single `isWritable=false` event and conclude upstream is broken.

## 15. Common Mistakes When Writing a Netty Proxy

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Throttling source based on `source.isWritable()` | Pauses/resumes the wrong direction | Check **`destination.isWritable()`** |
| Calling `writeAndFlush()` unboundedly while unwritable | Buffer bloat, OOM | Pause source, quota before enqueue |
| Watermarks only, no hard cap | Cross-EventLoop task queue builds up | Count bytes/items before scheduling |
| Forgetting `channelWritabilityChanged` | Connection stays paused forever | Peer signals event to resume source |
| Sharing one `RelayHandler` across Channels | Pair state corrupted | Dedicated instance per Channel, never `@Sharable` |
| `sync()/await()` on EventLoop | Blocks many connections; deadlock risk | Asynchronous listeners |
| Forwarding `ByteBuf` then releasing again | Double release | Single ownership transfer |
| Not releasing when peer inactive | Direct memory leak | Release in reject path |
| Disabling auto-read before TLS handshake | Handshake stalls | Separate handshake phase |
| Closing whole pair on every TCP FIN | Breaks half-close where needed | Separate input/output shutdown |
| Blindly retrying on write error | Duplicates / unclear byte offset | Retry only with app-layer semantics |
| No node-wide quota | Many “small” pairs still eat gigabytes | Global quota and per-tenant admission |

## 16. Reliable Implementation Workflow

1. Identify the bridge layer: TCP passthrough, TLS termination, or application-protocol proxy.
2. Draw **both directions A → B and B → A**, listing every potential accumulation point.
3. Configure `WriteBufferWaterMark` per Channel and pick byte/item quotas sized for bursts, RTT, and connection counts.
4. Initialize both handlers/pairs, enabling payload reads only after upstream is active and required handshakes succeed.
5. Wire `destination.isWritable()` to the **source**'s read permission, ensuring a resume path.
6. Enforce quotas **before** every cross-EventLoop handoff; keep `ByteBuf` ownership unambiguous.
7. Define handling for slow/failed peers, half-close, timeouts, quota breaches, and resource cleanup.
8. Test bursts, sustained congestion, cross-EventLoop pairs, disconnects, and verify memory does not grow unboundedly.

## 17. Self-Check Questions

1. When B is unwritable in direction A → B, should you pause reading on A or B? Why?
2. Why is A's `isWritable()` insufficient to throttle data flowing from A to B?
3. When A and B use different EventLoops, why does counting pending **after** posting a task onto EventLoop B easily lead to backlog?
4. Why does `AUTO_READ=false` not guarantee zero additional `channelRead()` calls or staying under thresholds within the same read cycle?
5. Must handler A call `release()` on a `ByteBuf` whose ownership was transferred to `B.writeAndFlush(buf)`?
6. How can a bridge support TCP half-close without losing already-received data?
7. If a proxy terminates TLS, why should it not immediately enforce “pause all reads” before the handshake completes?
8. If both directions slow down, do both directions necessarily have to stop at the exact same moment?
9. Why measure both pending count and pending bytes together?
10. What must be added to turn the illustrative relay into a reliable production proxy?

## 18. References

- **Netty 4.1 API:** `Channel`, `ChannelConfig`, `ChannelOption.AUTO_READ`, `WriteBufferWaterMark`, `ChannelInboundHandler.channelWritabilityChanged`, `ChannelFuture`.
- **Netty 4.1 API:** `ChannelInboundHandlerAdapter`, `ByteBuf`, `ReferenceCountUtil`, `Bootstrap`, `ServerBootstrap`, `EmbeddedChannel`.
- **Netty 4.1 API:** `ChannelInputShutdownEvent`, `DuplexChannel`, and `SslHandler` for half-close and TLS.
- **TCP flow control:** understanding receive windows, send buffers, read/write progression, and slow-reading peers.

> **Takeaway:** In an A ↔ B bridge, a *slow write target* must trigger throttling on the *corresponding read source*. Protect memory with quotas before scheduling tasks, manage the `ByteBuf` lifecycle carefully, and keep progress in both directions independent.
