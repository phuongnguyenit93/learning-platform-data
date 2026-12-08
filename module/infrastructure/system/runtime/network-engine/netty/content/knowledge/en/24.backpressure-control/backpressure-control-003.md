# WriteBufferWaterMark with High and Low Thresholds

## 1. Context: When the Sender Is Faster Than the Receiver

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, we build asynchronous clients and servers with Netty over TCP/UDP using `EventLoop`, `Channel`, `ChannelPipeline`, codecs, `ByteBuf`, and reference counting. A system that sends data quickly is not necessarily running efficiently: if the receiver or network is slow, outbound data can accumulate in the sender's buffers.

For example, a chat server broadcasts events to 5,000 clients. Most clients read quickly, but some mobile connections have low bandwidth. If the application continuously calls `writeAndFlush(...)` for slow clients without throttling, pending data on each `Channel` grows, putting pressure on heap/direct memory, increasing latency, and potentially leading to `OutOfMemoryError`.

Netty provides **`WriteBufferWaterMark`** to signal that pending outbound write volume has crossed a desired threshold. This mechanism belongs to the **Load Control** chapter and is a key building block of backpressure. It helps the application decide to **pause, slow down, queue boundedly, or reject** new data.

After this lesson, learners will be able to:

1. Distinguish `WriteBufferWaterMark`, `ChannelOutboundBuffer`, kernel buffers, and the peer's consumption capacity.
2. Explain the exact transition conditions when pending bytes exceed the high watermark or drop below the low watermark.
3. Configure watermarks via `ChannelOption.WRITE_BUFFER_WATER_MARK` and listen to `channelWritabilityChanged(...)`.
4. Build a producer with a bounded queue, manage `ByteBuf`, and handle asynchronous writes.
5. Coordinate `isWritable()` with `AUTO_READ` in a proxy/relay model without creating overload loops.
6. Test state transitions, memory limits, and recovery once the socket becomes writable again.

## 2. What Problem Does WriteBufferWaterMark Solve?

**`WriteBufferWaterMark`** consists of two thresholds measured in bytes:

- **Low watermark:** the lower threshold below which the `Channel` can return to the writable state.
- **High watermark:** the upper threshold above which the `Channel` is marked unwritable to indicate too much outbound data is waiting to be processed.

Look at an example configuration:

```java
new WriteBufferWaterMark(32 * 1024, 64 * 1024);
```

This sets **low = 32 KiB** and **high = 64 KiB**. When pending outbound rises **above 64 KiB**, Netty reports `isWritable() == false`; only when pending drops **below 32 KiB** is the watermark-driven writable state restored. If pending lies between the two thresholds, Netty preserves the previous state.

Two thresholds create **hysteresis** (a hysteresis band). This prevents writable/unwritable state from oscillating rapidly around a single threshold.

### 2.1. What Do Watermarks Measure?

At the TCP `Channel` level, Netty tracks the number of write bytes currently **pending in the Channel's outbound buffer**. This value is based on estimated message sizes when entering the outbound pipeline and may include per-entry bookkeeping overhead.

Watermarks **do not directly measure**:

- Total bytes already accepted by the kernel into the socket send buffer.
- Total bytes in flight on the network or already received by the peer.
- Data the application holds in an `ArrayDeque`, broker, executor queue, or private cache.
- Aggregate data across all `Channel` instances in a server.
- Available capacity in the peer application.
- HTTP/2 flow-control metrics or the remote TCP window.

Therefore, `isWritable() == true` is **a signal about the outbound pipeline's ability to accept more data at the moment of observation**, not a guarantee that the receiver is keeping up or that a `write(...)` call will complete immediately.

### 2.2. Data Moving Through Buffers

```text
Application / producer
      │ (may have its own queue)
      ▼
Encoder / outbound handlers
      │
      ▼
ChannelOutboundBuffer   <── WriteBufferWaterMark tracks pending bytes
      │
      ▼
Socket send buffer (kernel)
      │
      ▼
TCP network / TLS records (if any)
      │
      ▼
Client-side socket receive buffer
      │
      ▼
Receiving application
```

Data can stall at any point. Netty's watermarks help control part of **sender-side** memory pressure, but must be combined with queue policies, timeouts, source throttling, and global load limits.

> **Key point:** Watermarks are not a hard cap on how many bytes can be passed to `write`. Netty still lets application code keep writing when the `Channel` is unwritable; the application itself must react to the signal.

## 3. High and Low Watermark Mechanics

Let `P` be the outbound pending bytes Netty uses for watermark evaluation, `L` the low watermark, and `H` the high watermark, with `L < H`.

- When **`P > H`**, Netty sets the unwritable flag due to exceeding the high watermark.
- When **`P < L`**, Netty clears the watermark unwritable flag and the connection can become writable again.
- When **`L ≤ P ≤ H`**, Netty **preserves the previous watermark state**.
- At exact `P = H` or `P = L`, the strict conditions (`>` and `<`) have not yet triggered a transition.

Writability flags set by other handlers/application logic can still keep `Channel.isWritable()` returning `false` even after pending bytes drop. Do not infer state purely from byte counts while ignoring the actual Channel state.

### 3.1. Illustrative Progression Table

With `L = 32 KiB`, `H = 64 KiB`:

| Time | Pending Bytes (illustrative) | Watermark State | Interpretation |
|---|---:|---|---|
| t0 | 10 KiB | Writable | Buffer under no pressure |
| t1 | 60 KiB | Writable | Has not exceeded high |
| t2 | 70 KiB | **Unwritable** | Exceeded high = 64 KiB |
| t3 | 55 KiB | Unwritable | Although below high, not yet below low |
| t4 | 32 KiB | Unwritable | Equal to low; strict less-than not satisfied |
| t5 | 28 KiB | **Writable** | Dropped below low |
| t6 | 50 KiB | Writable | Inside hysteresis band; keeps state |

*The values above illustrate state logic; actual pending bytes depend on the estimator, message size, overhead, and flush/write timing.*

```mermaid
stateDiagram-v2
    [*] --> Writable: Low pending / new Channel
    Writable --> Unwritable: Pending > highWaterMark
    Unwritable --> Writable: Pending < lowWaterMark
    Writable --> Writable: Pending ≤ highWaterMark
    Unwritable --> Unwritable: Pending ≥ lowWaterMark
```

### 3.2. Why One Threshold Is Not Enough

If the system toggled writable/unwritable around the same 64 KiB mark, a series of small writes and drains could trigger rapid back-to-back state changes:

```text
63.9 KiB → writable
64.1 KiB → unwritable
63.8 KiB → writable
64.2 KiB → unwritable
...
```

With a `32–64 KiB` hysteresis band, the application is only prompted to resume once the buffer has drained significantly out of the pressure zone. This dampens rapid oscillation of the backpressure signal.

### 3.3. What Thresholds Are Appropriate?

No single pair fits every system. Consider:

- Concurrent `Channel` count: even a modest per-channel threshold multiplied across tens of thousands of Channels becomes substantial.
- Size of a single message or batch: if one message exceeds the high watermark, a single write immediately crosses the threshold.
- How long slow clients can be tolerated: real-time chat favors low latency; file transfer can tolerate deeper queues.
- Upstream generation capability and cost of retaining `ByteBuf`.
- TLS overhead, codecs, queues outside `ChannelOutboundBuffer`, and direct memory limits.

In Netty 4.1, defaults often correspond to **low 32 KiB / high 64 KiB**, though you should treat this as a reference point and verify your actual version/configuration. Start with operationally meaningful thresholds, measure latency, writability flip counts, and memory usage, then tune.

## 4. Configuring WriteBufferWaterMark in Netty

### 4.1. Configuring Accepted Server Channels

With `ServerBootstrap`, use `childOption(...)` to configure accepted TCP client connections:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.socket.nio.NioServerSocketChannel;

// Assume bossGroup, workerGroup, and childInitializer are already created.
WriteBufferWaterMark mark = new WriteBufferWaterMark(
        32 * 1024, // low = 32 KiB
        64 * 1024  // high = 64 KiB
);

ServerBootstrap bootstrap = new ServerBootstrap()
        .group(bossGroup, workerGroup)
        .channel(NioServerSocketChannel.class)
        .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK, mark)
        .childHandler(childInitializer);
```

`childOption` applies to **accepted child Channels**; these are the connections actually sending data to each client. Do not confuse this with `option(...)` on the listening Channel (`ServerChannel`).

### 4.2. Configuring a Client Bootstrap

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

// Assume group, channelClass, and initializer are already created.
Bootstrap bootstrap = new Bootstrap()
        .group(group)
        .channel(channelClass)
        .option(ChannelOption.WRITE_BUFFER_WATER_MARK,
                new WriteBufferWaterMark(16 * 1024, 48 * 1024))
        .handler(initializer);
```

### 4.3. Configuring Directly per Channel

```java
import io.netty.channel.Channel;
import io.netty.channel.WriteBufferWaterMark;

Channel ch = /* Channel owning the connection */;

ch.config().setWriteBufferWaterMark(
        new WriteBufferWaterMark(32 * 1024, 64 * 1024));
```

Configure this when the Channel is created and before heavy writes occur. If you need dynamic adjustment by client tier, use the Channel's EventLoop to serialize decisions and business state.

**Watch parameter order:** the constructor takes `(low, high)`, not `(high, low)`. For hysteresis, choose `0 ≤ low < high`. Prefer the combined `WRITE_BUFFER_WATER_MARK` option to avoid invalid intermediate configuration states when updating high and low separately.

## 5. Observing State via isWritable and Events

The two most direct APIs:

- `channel.isWritable()`: quick check of whether writes are permitted according to the backpressure signal.
- `channelWritabilityChanged(ctx)`: callback invoked when writability state changes; suited for **pausing/resuming the producer**.

In addition, `channel.bytesBeforeUnwritable()` and `channel.bytesBeforeWritable()` help estimate distance to transition thresholds in suitable cases; these are diagnostic signals, **not hard write quotas**.

### 5.1. Handler Logging and Updating the Producer

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class WritabilityObserver extends ChannelInboundHandlerAdapter {
    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        boolean writable = ctx.channel().isWritable();

        if (writable) {
            // Notify producer it can try resuming data emission.
            // Does not mean it can write unboundedly in a tight loop.
        } else {
            // Notify producer to stop generating more outbound data.
            // Or slow down / pause pulling data from the source.
        }

        // Let other handlers know writability changed.
        ctx.fireChannelWritabilityChanged();
    }
}
```

The callback runs on the Channel's event loop thread, so do not call `Thread.sleep(...)`, `Future.sync()`, synchronous database queries, or infinite loops to “wait for writable.” Any blocking work on the EventLoop impacts all connections sharing that EventLoop.

### 5.2. Checking the Flag Once Before a Send Loop Is Not Enough

This send loop has a logic bug:

```java
if (channel.isWritable()) {
    for (ByteBuf msg : batch) {
        channel.write(msg);
    }
    channel.flush();
}
```

Suppose the Channel starts writable, but `batch` contains thousands of messages. After a few `write` calls, pending bytes may exceed the high watermark; the code still keeps writing the entire batch because it only checked `isWritable()` at the start.

A better approach is to re-check after each message enters the outbound buffer, cap the number of messages/bytes per drain turn, and keep the remainder in an **application-managed queue with explicit limits**.

## 6. WriteBufferWaterMark Alone Does Not Provide System-Wide Backpressure

Watermarks are a **signal**, not a complete throttle. If the application keeps writing despite `isWritable() == false`, Netty does not automatically reject every new message. Pending writes can still grow.

Three layers need coordinated control:

| Layer | Examples | Responsibility |
|---|---|---|
| Data source | Kafka consumer, job scheduler, timer, HTTP request producer | Pause or reduce new work generation |
| Application queue | `ArrayDeque`, task queue, message buffer | Bound item count and total bytes; drop/reject per policy |
| Outbound Channel | `ChannelOutboundBuffer`, `isWritable()` | Signal when pending bytes are high and when drained |

Simply adding an unbounded `ArrayDeque` to “hold data until Netty becomes writable” merely moves the problem from the outbound buffer to heap/direct memory.

### 6.1. Policies When No More Data Can Be Accepted

- **Pause upstream:** pause reading/pulling from a source that supports flow control.
- **Bounded queue:** hold at most N messages or M bytes; when full, reject or apply a message drop policy.
- **Drop/coalesce:** for real-time updates carrying latest state, replace multiple stale events with one newer state if business rules allow.
- **Fail fast:** return an overload error or disconnect an overly slow client when SLAs are violated.
- **Credit/request-based:** producer sends only when the consumer has credits; suitable for streaming/reactive protocols.

The policy must match the nature of the data: financial transactions usually cannot be arbitrarily dropped; telemetry can be sampled; chat apps may prefer disconnecting slow clients to protect the system.

## 7. Example Producer with a Bounded Outbound Queue

Below is an illustrative handler for **outbound TCP `ByteBuf`**. It bounds the volume of `ByteBuf` held by the application, pushes to Netty only while `Channel.isWritable()`, and tries draining again when `channelWritabilityChanged` indicates writability.

The example targets a raw TCP pipeline or plaintext `ByteBuf` placed **after required transport/TLS handlers**. When using HTTP/WebSocket, substitute the appropriate message types and encoders; do not write raw `ByteBuf` bytes instead of protocol-valid WebSocket frames when the pipeline expects them.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.util.ReferenceCountUtil;

import java.util.ArrayDeque;
import java.util.Deque;

final class BoundedOutboundProducer extends ChannelDuplexHandler {
    private static final long MAX_PENDING_APP_BYTES = 512L * 1024;
    private static final int MAX_MESSAGE_BYTES = 32 * 1024;

    private final Deque<ByteBuf> queue = new ArrayDeque<>();
    private long queuedBytes;
    private ChannelHandlerContext ctx;
    private boolean draining;
    private boolean stopped;

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        this.ctx = ctx;
    }

    /**
     * Call from the Channel's EventLoop.
     * true: ownership of ByteBuf accepted.
     * false: caller still owns ByteBuf and must handle/release it.
     */
    public boolean offer(ByteBuf data) {
        if (ctx == null || !ctx.executor().inEventLoop()) {
            throw new IllegalStateException("offer must run on Channel EventLoop");
        }

        int bytes = data.readableBytes();
        if (stopped || !ctx.channel().isActive()
                || bytes > MAX_MESSAGE_BYTES
                || bytes > MAX_PENDING_APP_BYTES - queuedBytes) {
            return false;
        }

        // From here the queue owns data; caller must not release it.
        queue.addLast(data);
        queuedBytes += bytes;
        drain();
        return true;
    }

    private void drain() {
        if (stopped || draining || ctx == null) {
            return;
        }

        draining = true;
        boolean wrote = false;

        try {
            while (ctx.channel().isActive()
                    && ctx.channel().isWritable()
                    && !queue.isEmpty()) {

                ByteBuf data = queue.removeFirst();
                queuedBytes -= data.readableBytes();

                // Ownership of data transfers to Netty's outbound pipeline.
                ctx.write(data).addListener(
                        (ChannelFutureListener) future -> {
                            if (!future.isSuccess()) {
                                future.channel().close();
                            }
                        });
                wrote = true;
            }
        } finally {
            draining = false;
            if (wrote) {
                ctx.flush();
            }
        }
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        if (ctx.channel().isWritable()) {
            drain();
        }
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        stopped = true;
        while (!queue.isEmpty()) {
            ReferenceCountUtil.release(queue.removeFirst());
        }
        queuedBytes = 0;
        super.channelInactive(ctx);
    }
}
```

**How to call and handle rejection:**

```java
// Runs on EventLoop; producer is the instance bound to that Channel.
ByteBuf msg = ctx.alloc().buffer();
msg.writeBytes(payloadBytes);

if (!producer.offer(msg)) {
    // Producer did not take ownership of msg.
    msg.release();

    // Apply overload policy: pause source, report error, or disconnect.
}
```

Explanation:

1. `offer` accepts the `ByteBuf` **only when** space remains in the application queue; on rejection, ownership stays with the caller.
2. Once accepted, the application queue holds the `ByteBuf`; `drain()` gradually transfers ownership to Netty via `ctx.write(...)`.
3. After each `write`, the loop **re-checks** `channel.isWritable()` on the next iteration.
4. `channelWritabilityChanged` calls `drain` again to resume when Netty reports recovered writability.
5. `draining` prevents re-entrant execution if a writability event fires synchronously during `write(...)`.
6. `channelInactive` releases all `ByteBuf` instances still in the **private queue**. Buffers already passed to the outbound pipeline are managed by the pipeline/Channel.
7. `MAX_MESSAGE_BYTES` caps single-write size; `MAX_PENDING_APP_BYTES` bounds the producer's queue. These are illustrative values, not a substitute for server-wide quotas.

**Limitations of the example:** `offer(...)` must run on the EventLoop. If data arrives from another thread, design a **bounded** queue/credit at the source and dispatch work onto the EventLoop in a controlled way. Unboundedly calling `ctx.executor().execute(...)` for every message creates an unbounded queue ahead of `offer` and defeats backpressure. Production also needs structured write-failure handling, metrics, admission control, and timeouts appropriate to the application.

### 7.1. Why write Then flush?

In the example, `drain()` issues multiple `ctx.write(...)` calls followed by one `ctx.flush()`. This is typically cheaper than `writeAndFlush(...)` on every small message. Even so:

- `write()` and `writeAndFlush()` return a `ChannelFuture`; they do not guarantee the peer received the data.
- Flush at the right time; without flushing, data stays in the outbound buffer.
- When the Channel is unwritable, **do not** busy-wait in a loop waiting for `isWritable()` to become true.
- If the application needs confirmation that a message was processed, use **application-layer** acknowledgments rather than inferring from a write future.

## 8. Coordinating Inbound Backpressure and AUTO_READ

In a TCP proxy/relay, data flows from **upstream Channel A** to **downstream Channel B**. When B cannot write quickly, if A keeps reading and forwarding every `ByteBuf` to B, pending data at B grows.

One approach is to pause **reading from A** when **B is not writable**, and resume reading A when B becomes writable again:

```text
A (upstream source)                       B (downstream target)
    |                                            |
    |---- read ByteBuf ----> write to B -------->|
    |                                            |
    |                             B.isWritable() == false
    |<-------- A.config().setAutoRead(false) -----|
    |                                            |
    |                           B pending drops below low
    |                             B.isWritable() == true
    |<-------- A.config().setAutoRead(true) ------|
    |---- resume reading ----------------------->|
```

Core idea:

```java
// Pseudocode on EventLoop, given source and target.
void updateReadPressure(Channel source, Channel target) {
    boolean shouldRead = target.isActive() && target.isWritable();

    // For apps with multiple pause reasons, do not overwrite other reasons.
    source.config().setAutoRead(shouldRead);
}
```

For a bidirectional relay, each side monitors the **target Channel's writability** and controls the source's reads. If the two Channels belong to different EventLoops, dispatch state changes through `source.eventLoop().execute(...)` to avoid races on application state.

### 8.1. Understanding setAutoRead(false) Correctly

`AUTO_READ=false` disables subsequent automatic read requests; it **does not**:

- Reclaim data already read, already in inbound handlers, or already being processed.
- Make pending data at the target vanish immediately.
- Force the peer to stop sending instantaneously; TCP flow control takes time to reflect pressure.
- Replace bounded queues, since already-scheduled messages or large frames can still create pressure.

When restoring `AUTO_READ=true`, Netty can resume reading. If the application uses `AUTO_READ=false` by design, it can explicitly call `ctx.read()` to grant individual read turns; clear rules are needed to avoid over-reading.

### 8.2. Caution with TLS and HTTP/2

With `SslHandler`, TCP bytes are decrypted into application data; handshakes and control messages may need I/O to make progress. Do not arbitrarily stop reads mid-TLS-handshake simply because a business queue is busy. Protocol and business layers need separate state handling.

HTTP/2 has **per-stream and connection-level flow control**, which differs from TCP Channel writability. A parent Channel may be writable while a stream has exhausted its flow-control window. Effective backpressure must coordinate HTTP/2 windows, stream demand, and Netty writability rather than relying solely on a shared `AUTO_READ`.

## 9. Interacting with ChannelPipeline, ByteBuf, and Future

### 9.1. Codecs Can Change Buffer Sizes

An application message may pass through decoders/encoders, compression, or TLS. Actual bytes accounted and placed into `ChannelOutboundBuffer` live at the outbound layer. Watermarks cannot be used to assert exact business message byte counts or TLS records sent.

For example, a 50 KiB JSON payload after encoding may become one or more buffers; TLS adds overhead. Do not use watermarks as message size limits. Size limits must be checked **before or at the corresponding codec/protocol layer**.

### 9.2. Reference Counting and Ownership

`ByteBuf` is a reference-counted object. When `ctx.write(buf)` succeeds under pipeline contract, ownership of the buffer transfers to the outbound pipeline. Do not manually `release()` right after writing, because Netty still needs the buffer to write.

If the application holds messages in a private queue:

- On **accept** into the queue, the queue is responsible for releasing on cancellation, or transferring ownership to Netty on `write`.
- On **reject**, the caller retains ownership and must release or handle per explicit rules.
- If you need to keep using a buffer after handing over ownership, call `retain()` or copy as appropriate.
- When the Channel closes, release all un-handed-over buffers from the private queue to prevent leaks.

Never clear a queue of held `ByteBuf` objects with `queue.clear()` while skipping `release()`.

### 9.3. WriteFuture Is Not Equivalent to Acknowledgment

A successful `ChannelFuture` generally means the write operation completed within Netty's transport model, not that the peer deserialized or processed the message. Specifically with TCP, data may be in kernel/network buffers; with TLS there is encryption/record framing; with HTTP/2 there is flow control. If the application needs “processed,” build a business ACK.

### 9.4. Avoid Blocking Operations on the EventLoop

The `channelWritabilityChanged` event can fire repeatedly during high load. Do not run synchronously:

```java
// DO NOT DO THIS inside an EventLoop callback:
while (!ctx.channel().isWritable()) {
    Thread.sleep(10);
}
```

This wait loop ties up the EventLoop, slowing down the very operations required for pending bytes to drain and writability to recover. Instead, when unwritable, **pause the producer**, buffer boundedly, and wait for the state-transition event.

## 10. Real-World Scenarios

### 10.1. Chat Server with a Slow Client

A server needs to deliver events to 20,000 clients. One slow client develops a sustained backlog:

1. That client's `ChannelOutboundBuffer` starts accumulating due to slow socket writes.
2. When crossing the high watermark, Netty marks the Channel unwritable.
3. The handler catches the event, stops writing more, and asks the data source to pause **for that client**.
4. If the private queue fills, the application can drop non-essential events or disconnect the overly slow client per policy.
5. Once pending drops below the low watermark, the producer wakes up and resumes sending gradually.

The key is that **backpressure is isolated per client/Channel**. One slow client must not pull the remaining 19,999 clients into a shared unbounded queue.

### 10.2. TCP Relay and Cascading Pressure Risk

An A→B relay must check **B.isWritable()**, not just **A.isWritable()**, because the bottleneck is the outbound path of destination B. If B is unwritable while A keeps reading and forwarding, the relay can consume huge memory buffering data.

When controlling A's `AUTO_READ`, account for other pause reasons (e.g., maintenance, rate limits, or missing auth) so B becoming writable again does not accidentally enable reads while another component still requires a pause.

### 10.3. Streaming Large Files

An API serving a 2 GiB file would be wrong to read the entire file into RAM and hand a giant `ByteBuf` to the Channel. Watermarks cannot make that safe streaming. You must read reasonably sized chunks, creating the next chunk only while the Channel is writable and application quota permits.

In some cases, Netty supports `ChunkedWriteHandler` and chunked transfers, or `FileRegion`/zero-copy on non-TLS transports depending on the environment. With TLS, the zero-copy path has its own constraints; verify your specific policy and pipeline.

## 11. Common Misconceptions

| Misconception | Reality |
|---|---|
| “High watermark is a hard 64 KiB cap” | A single large write or code that keeps writing while unwritable can go far past high |
| “Once pending drops below high, Channel is immediately writable” | It must drop **below low** if it became unwritable due to watermark |
| “isWritable=true means the peer finished processing” | It is only an outbound buffer signal, not a peer ACK |
| “channelWritabilityChanged is only caused by high/low watermarks” | Writability can be affected by other flags; always inspect actual state |
| “Raising high watermark fixes slow clients” | It only increases buffering/latency and memory risk without speeding up the client |
| “writeAndFlush is always safer than write/flush” | Frequent tiny write/flushes increase overhead; bounded batching is needed |
| “AUTO_READ=false means the peer stops sending right away” | It only stops automatic read requests; data can still be in-flight or in the kernel |
| “Just queue more data when unwritable” | Private queues must have limits and overload policies |
| “ByteBuf auto-releases when removing from private queue” | The application must release buffers it still owns |
| “Just sleep-wait until writable returns” | Blocking the EventLoop hinders recovery and drops throughput |

## 12. Testing the Watermark Mechanism

Test across two distinct layers:

1. **Unit tests/`EmbeddedChannel`:** writability state, events, and queue logic as pending bytes rise and fall.
2. **Real TCP integration/load tests:** slow-reading peers, latency, high connection counts, TLS, upstream applications, and recovery.

### 12.1. Testing State with EmbeddedChannel

`EmbeddedChannel` can create pending outbound writes via `write(...)` before `flush()`, then verify writability signals. Illustrative example:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.embedded.EmbeddedChannel;

EmbeddedChannel ch = new EmbeddedChannel();
ch.config().setWriteBufferWaterMark(
        new WriteBufferWaterMark(256, 512));

try {
    ByteBuf payload = Unpooled.buffer(1024).writeZero(1024);

    ch.write(payload); // Not flushed yet; pending bytes exceed high.
    assert !ch.isWritable();

    ch.flush();
    ch.runPendingTasks();

    // EmbeddedChannel consumes outbound immediately; pending drops below low.
    assert ch.isWritable();

    ByteBuf outbound = ch.readOutbound();
    if (outbound != null) {
        outbound.release();
    }
} finally {
    ch.finishAndReleaseAll();
}
```

In a pipeline with encoders, timers, or multiple handlers, pending bytes may be accounted for at different points. The assertions above verify the concept in a minimal pipeline; real tests must account for estimated sizes, event delivery, and releasing every message read from `readOutbound()`.

### 12.2. Test Case Matrix

| Test Case | Action | What to Verify |
|---|---|---|
| Pending below low | Write small data | Channel stays writable |
| Pending exceeds high | Multiple `write` calls before `flush` | Channel turns unwritable; event fires |
| Pending drops but still ≥ low | Partial drain | Channel stays unwritable |
| Pending drops below low | Flush/drain enough data | Channel becomes writable again; producer resumes |
| Single message larger than high | Write large message | Watermark does not enforce a hard cap; producer logic must bound |
| Application queue full | Repeated `offer` calls | Reject/drop occurs; rejected ByteBuf is properly released |
| Channel closes with ByteBuf in queue | Close before drain finishes | Queue releases all; no direct memory leak |
| Write failure | Simulate socket close or encoder error | Future failure handled, resources released |
| Producer from another thread | Sudden message spike | No unbounded task scheduling; source has quota/credit |
| Two clients, one slow | Peer A reads slowly, B reads fast | Pressure from A does not starve B |

### 12.3. Integration Testing with a Slow-Reading Peer

In a real test:

1. Start a TCP server and multiple clients on loopback or a controlled test environment.
2. Make one client deliberately read very slowly; have the server emit messages at a high enough rate.
3. Measure `channel.isWritable()`, `channelWritabilityChanged` count, private queue depth, write future latency, and closed connections.
4. Ensure the system **throttles/pauses the producer** when the client is slow and recovers automatically once the client reads again.
5. Monitor heap, direct memory, GC, throughput, tail latency, and concurrent Channel count.

Do not use “didn't OOM in a few seconds” as proof of complete backpressure. Test bursts, long silent clients, sudden recovery, network jitter, and multi-connection load.

## 13. Metrics and Choosing Operational Policies

Metrics to collect per Channel and system-wide:

- Rate/frequency of Channels turning `unwritable` and returning `writable`.
- Duration a Channel stays `unwritable`.
- Message/byte counts in each connection's **private queue** and total queue bytes.
- Counts of rejects/drops/coalesces and reasons for closing slow clients.
- Write future completion latency, write error counts, and connections closed before draining.
- Direct memory, heap, GC pauses, total active Channels, and actual throughput.
- If using HTTP/2: stream-level flow control, queue sizes per stream and connection.

Simple example policy for real-time chat:

| Condition | Recommended Behavior |
|---|---|
| Channel writable, small queue | Allow writes in moderate batches |
| Channel just turned unwritable | Pause producer for that client |
| Queue at warning level | Coalesce status updates, reduce frequency of non-essential messages |
| Queue hits limit | Reject new messages or disconnect slow client per policy |
| Channel writable again | Drain boundedly, resume production gradually |
| Protracted unwritable state | Timeout or operational alert |

Do not simply raise high/low watermarks to silence dashboard warnings. Identify why outbound is slow: network, peer, heavy codecs, blocking EventLoop, TLS, traffic bursts, or kernel limits.

## 14. Practice Exercise

**Scenario:** you are writing a Netty server streaming telemetry to 10,000 devices. Each device has its own `Channel`. One device has a weak cellular connection causing slow server writes. The telemetry source can generate 100 messages/second, up to 8 KiB each. The system must keep total memory stable and prevent one slow client from affecting others.

**Requirements:**

1. Choose a `WriteBufferWaterMark` with `low < high` and explain the role of the hysteresis band.
2. Design logic receiving `channelWritabilityChanged` to pause/resume the data source.
3. Propose private queue limits by **bytes** and **message count**, along with the on-full policy.
4. Explain who is responsible for `release()` when a `ByteBuf` is rejected, sitting in the queue, or already passed to `write(...)`.
5. Write logic preventing a large batch from writing far past the high watermark before re-checking `isWritable()`.
6. Design a test scenario with one slow client and one fast client, plus metrics to detect cascading pressure.
7. Analyze required adjustments if data flows over TLS or multiple HTTP/2 streams.

**Passing criteria:** no unbounded writes while Channel is unwritable; no unbounded queues ahead of the EventLoop; no `ByteBuf` leaks; no busy-wait; accurate distinction between high and low watermarks; and an overload strategy observable via metrics.

## 15. Takeaways

- `WriteBufferWaterMark(low, high)` creates a hysteresis band: **exceeding high → unwritable**, **dropping below low → can become writable again**.
- `Channel.isWritable()` and `channelWritabilityChanged(...)` are signals **for the application to throttle writes**.
- Watermarks track **pending outbound bytes on the Channel**, not total queue sizes, kernel capacity, or peer speed.
- When a Channel is unwritable, **pause or throttle the producer**, keep queues bounded, and handle overload intentionally.
- For relays, control **reading from the source** based on **target** writability, handling EventLoop affinity and independent pause reasons.
- Always manage the `ByteBuf` lifecycle, handle `ChannelFuture` errors, avoid blocking the EventLoop, and test with slow-reading clients.
- Pick watermarks to match workload characteristics; the goal is bounding memory pressure and latency system-wide.

### References

- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html)
- [Netty 4.1 API — ChannelConfig](https://netty.io/4.1/api/io/netty/channel/ChannelConfig.html)
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html)
- [Netty 4.1 API — ChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html)
- [Netty 4.1 API — ChannelOutboundBuffer](https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
