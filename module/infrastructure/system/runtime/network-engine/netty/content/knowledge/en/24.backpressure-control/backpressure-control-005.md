# Unwritable State Does Not Automatically Prevent Applications from Continuing to Write

> **Chapter:** Load Control  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Scope:** Java Netty 4.1.x, TCP Channel, EventLoop, outbound write buffer, watermarks, ByteBuf, and backpressure between data sources and network connections.

**An unwritable Channel can still have `write(...)` or `writeAndFlush(...)` called on it by the application.** In Netty, **`Channel.isWritable() == false`** is primarily **a pressure signal on the outbound buffer**, not an automatic kill switch rejecting every write call. If a producer keeps allocating ByteBufs and writing despite the signal, data can continue piling up in queues, growing direct/heap memory, causing severe latency, timeouts, or OOM.

This lesson directly supports the **RUNTIME_NETWORK_ENGINE_NETTY** module: building asynchronous clients/servers with EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP; managing ByteBuf/reference counting, backpressure, TLS, and `EmbeddedChannel` testing without blocking the EventLoop. The focus is not just reading a boolean, but **turning the writability signal into a bounded source-throttling policy with proper cleanup**.

**After this lesson, you will be able to:**

1. Explain what **isWritable()** reports and what it does **not** guarantee.
2. Distinguish **write**, **flush**, write Futures, and writable/unwritable signals.
3. Configure **WriteBufferWaterMark(low, high)** and understand hysteresis.
4. Use **channelWritabilityChanged** to **pause/resume the producer** instead of expecting Netty to stop the producer automatically.
5. Use demand-driven producers or bounded queues without accumulating ByteBufs unboundedly.
6. Separate inbound, outbound, EventLoop, executor, TLS, and network transport backpressure.
7. Test with `EmbeddedChannel` that **unwritable does not mean write is rejected**, and verify reclaim/ByteBuf ownership.
8. Design metrics, failure policies, and slow-consumer tests to catch backlog growth before running out of memory.

## 1. Understanding Channel.isWritable() Properly

Per Netty's contract, **Channel.isWritable()** reports the **write-readiness state managed by the Channel and outbound buffering**. When pending bytes exceed the high watermark, the Channel is marked **unwritable**. Once backlog drops below the low watermark, it can be reported **writable** again.

That **does not mean**:

- The **channel.write(...)** or **ctx.writeAndFlush(...)** API will always throw an exception or reject immediately when **isWritable()** is false.
- The kernel socket buffer has been drained when **isWritable()** is true.
- The peer has received, read, parsed, or processed the data when `ChannelFuture` succeeds.
- Every application queue (executor queue, pending RPC map, cache, message queue) is counted by Netty toward watermarks.
- All other Channels or the overall process still have sufficient memory.
- A closed/errored Channel will recover automatically via **isWritable()**.

**Key invariant:** **isWritable()** is a **backpressure coordination signal**, while the application is responsible for **stopping pulling/generating more data** or rejecting/dropping data per policy. Netty cannot automatically stop a database cursor, file reader, reactive source, timer, or application `while` loop.

### Incident-Causing Example

~~~java
// WRONG: unbounded source; every iteration allocates another ByteBuf.
while (hasMoreData()) {
    ByteBuf payload = encodeNext();
    ctx.writeAndFlush(payload);
}
~~~

If the remote peer reads slowly, each `writeAndFlush` can push more bytes into buffers/queues Netty must manage. Returning a `ChannelFuture` **does not mean waiting for the peer to consume**. That loop can also **monopolize the EventLoop for too long**, delaying flushing, timeouts, and writability events themselves.

### Correct Responsibility Model

~~~mermaid
flowchart LR
    A["Data source: file, DB, timer, subscription"] --> B{"Does app have demand / quota?"}
    B -- "No" --> P["Stop reading, keep source paused, or reject"]
    B -- "Yes" --> C["Encode message / ByteBuf"]
    C --> D["Channel.write / flush"]
    D --> E["Netty outbound pending bytes"]
    E --> F["OS socket / TLS / remote peer"]
    E --> G{"Watermark exceeded?"}
    G -- "Yes" --> H["isWritable=false + writabilityChanged"]
    H --> P
    G -- "Backlog drained" --> I["isWritable=true + writabilityChanged"]
    I --> B
~~~

A **bounded queue** is a fallback guard, not the sole solution. If the queue fills and the producer keeps generating data, the application must **reject, drop per policy, or propagate backpressure upstream**.

## 2. Distinguishing write, flush, and Send Completion

In Netty:

| Operation | Meaning | What Not to Infer |
| --- | --- | --- |
| **ctx.write(msg)** | Submits outbound message to pipeline / outbound buffer; does not force flush yet | Does not guarantee bytes left for the socket |
| **ctx.flush()** | Requests flushing pending writes | Does not mean the remote processed them |
| **ctx.writeAndFlush(msg)** | Writes and flushes in one call | Does not throttle message generation rate |
| **ChannelFuture** succeeded | Write operation completed per Netty/transport contract | Not a business ACK, not a commit |
| **ChannelFuture** failed | Write did not complete; cleanup/fail caller needed | Does not mean retry infinitely |
| **channel.isWritable()** | Signal of write capacity and watermarks | Does not reject new writes automatically |
| **channelWritabilityChanged** | Event when writability state flips | Does not pause the producer automatically |

Example:

~~~java
ChannelFuture f = ctx.writeAndFlush(message);
f.addListener(future -> {
    if (!future.isSuccess()) {
        // Fail pending request / metric, cleanup and close if needed.
        ctx.close();
    }
});
~~~

Do not call **f.sync()** inside an EventLoop callback. Netty needs the EventLoop to keep running to handle writes, flushes, I/O events, and completions. When you need to bound in-flight bytes/operations, use Future listeners and quotas instead of blocking the thread.

### Write Future Is Not Receipt Confirmation

For example, a successful TCP write still does not prove **the remote application server processed the request**. If the application requires delivery guarantees, define a **protocol ACK** (with `requestId`, timeout, duplicate policy) separate from the `Channel.writeAndFlush` Future.

## 3. What Is WriteBufferWaterMark?

Netty provides **WriteBufferWaterMark** with two levels:

- **High watermark:** when outbound pending bytes cross this threshold, the Channel can transition to **unwritable**.
- **Low watermark:** when backlog drops below the low threshold, the Channel can return to **writable**.

~~~text
Pending outbound bytes
      ^
high  |----------------------  isWritable may turn false
      |  UNWRITABLE ZONE
      |
low   |----------------------  isWritable may turn true
      |  WRITABLE ZONE
      +--------------------------------------------------> time
~~~

**Hysteresis** between high and low prevents rapid flickering when pending bytes oscillate near one threshold. Exact boundary comparisons and pending-byte calculation depend on Netty code/version, so test against your target runtime instead of hardcoding expectations at a single boundary byte.

### Configuration Example

~~~java
import io.netty.channel.WriteBufferWaterMark;

channel.config().setWriteBufferWaterMark(
    new WriteBufferWaterMark(
        32 * 1024, // low watermark = 32 KiB
        64 * 1024  // high watermark = 64 KiB
    )
);
~~~

Ensure **low <= high**, and pick thresholds based on message size, throughput, RTT, TLS/codec overhead, and concurrency. The 32/64 KiB example is illustrative only, **not an optimal config for every application**.

### High/Low Watermarks Are Not a Hard Memory Cap

If a single large new write jumps straight past the high watermark, Netty may record a large backlog before **isWritable()** turns false. The application can also keep calling write afterward. Hence:

**Pending bytes > high watermark can keep growing** if the producer does not stop. Watermarks mainly **report pressure**, do not split packets, and do not enforce an upper bound.

### Why totalPendingWriteBytes Does Not Equal All Bytes in the Process

The pending bytes figure a Channel uses for writability reflects outbound messages/estimated sizes under internal accounting; it does not necessarily include:
- ByteBufs/objects still sitting in application-created queues.
- Encoding tasks not yet executed in a worker pool.
- Payloads held by HTTP/WebSocket aggregators.
- TLS buffers/native memory outside outbound queue accounting.
- Remote TCP receive buffers.
- Data not yet read from files, databases, or message brokers.

Do not estimate total process footprint solely from **bytesBeforeWritable()**.

## 4. Why Can You Still Write When isWritable=false?

Consider a TCP server continuously pushing data while the client reads slowly:

~~~text
Time      App action                   Outbound state
 t0       write(A), write(B)           pending below low
 t1       write(C), write(D)           backlog exceeds high
 t2       isWritable() = false         signals producer should stop
 t3       app still calls write(E)     E can still be enqueued
 t4       app still calls write(F)     backlog keeps growing
 t5       app continues loop           memory pressure/latency
~~~

Netty manages when data can be flushed to the transport. It **does not know** whether your data source can pause or needs to drop certain telemetry packets. Thus, **Channel.isWritable()** is not designed as a thread-blocking guard or default exception thrower on every write.

### What Can Happen If You Keep Writing

- Writes are accepted into the pending queue and only complete later.
- Futures stay incomplete while bytes wait for flush/transport.
- Futures fail due to connection closure or encoder/transport errors.
- The Channel returns to writable once backlog drains.
- If you write too much, queues and memory still grow regardless of watermarks.

**Do not assume every write while isWritable=false will eventually succeed.** Channel state, handler errors, and transport failures can still fail the Future. The core point: **there is no default automatic rejection simply because of false.**

## 5. Writability Event: Signal to Pause and Resume the Source

An inbound handler can listen to **channelWritabilityChanged**:

~~~java
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;

public final class WritabilityObserver extends ChannelDuplexHandler {
    @Override
    public void channelWritabilityChanged(
            ChannelHandlerContext ctx) throws Exception {

        boolean writable = ctx.channel().isWritable();

        if (writable) {
            // Source is permitted to consider resuming, subject to other quotas.
        } else {
            // Stop requesting more data from upstream.
        }

        // Do not swallow the event; other handlers may need it.
        ctx.fireChannelWritabilityChanged();
    }
}
~~~

This is only an **observer**, not real backpressure by itself. Without calling the data source's pause/resume API, the producer keeps writing.

### What to Do in the Unwritable Branch

1. **Stop requesting more** items from reactive sources or brokers.
2. **Stop reading the next chunk** from file/disk while the pipeline is backed up.
3. **Do not pre-build** unbounded ByteBufs/JSON/protobuf into another queue.
4. Set `paused=true` or an equivalent state-machine transition for the source.
5. If the source cannot pause, apply a **bounded queue + drop/reject/coalesce policy**.
6. Measure paused duration and backlog to detect slow downstreams.

### What to Do When Writable Returns

1. Check the Channel is still active and not shut down/cancelled.
2. Also check in-flight request/byte limits and worker capacity.
3. Resume **boundedly**, avoiding an immediate write burst that trips the high watermark again.
4. Preserve message ordering and protocol constraints.
5. Update metrics and handle pending timers.

## 6. Hysteresis and bytesBeforeWritable / bytesBeforeUnwritable

Useful Channel APIs:

~~~java
boolean writable = channel.isWritable();

long beforeUnwritable = channel.bytesBeforeUnwritable();
long beforeWritable = channel.bytesBeforeWritable();
~~~

- When writable, **bytesBeforeUnwritable()** helps **estimate** how many bytes can still be enqueued before hitting the threshold.
- When unwritable, **bytesBeforeWritable()** indicates how much backlog must drain before the Channel can turn writable again.
- These methods reflect state **at read time**, not a reservation, and are not synchronized with sources outside the EventLoop.
- Some Netty mechanisms set **user-defined writability flags**; therefore false is not always explained solely by byte count at the high watermark. Inspect actual handlers/transports to find the cause.

**Never treat those values as an absolute guarantee** that an N-byte write will definitely leave state unchanged. Netty accounting has per-message overhead, encoders can alter byte counts, and other write operations may still be in progress.

~~~java
if (channel.isWritable()) {
    // Good signal to consider writing,
    // BUT still bound producer in-flight work and message size.
    channel.writeAndFlush(nextMessage);
}
~~~

This single check alone only **reduces pressure**; it gives no memory safety guarantee if the producer pre-built many messages or another source writes concurrently.

## 7. Backpressure Must Propagate Back to the Data Source

An effective design does not merely “see false and skip write”; it must **change how much data is produced**.

~~~mermaid
sequenceDiagram
    participant S as Source / Producer
    participant A as App Handler
    participant C as Netty Channel
    participant R as Slow Receiver
    S->>A: Emit chunks
    A->>C: writeAndFlush(batch)
    C->>R: Socket writes
    R-->>C: Reads slowly
    C-->>A: channelWritabilityChanged(false)
    A-->>S: PAUSE / stop requesting more
    Note over S,A: No unbounded prefetch
    R-->>C: Receiver reads; backlog drains
    C-->>A: channelWritabilityChanged(true)
    A-->>S: REQUEST bounded next chunk/batch
    S->>A: Emit only approved demand
~~~

If the source is a **Flow.Publisher / Reactive Streams**, downstream must adjust **subscription.request(n)** and manage demand/acknowledgments. If the source is a file, read the next chunk only when credit exists. If the source is a timer/telemetry feed, drop/coalesce stale data per policy. For critical RPCs, instead of dropping, fail backpressure explicitly or persist into bounded durable storage.

**Do not treat `ctx.channel().config().setAutoRead(false)` as a universal outbound fix.** `AUTO_READ` primarily controls whether Netty proactively reads **inbound** data from the transport; it does not stop a file reader or event source calling `writeAndFlush`.

## 8. Safe Pattern: Finite Producer, At Most One Write In-Flight

The first pattern **does not pre-allocate a pile of ByteBufs**. It creates the next chunk only when:
- The Channel is active.
- The Channel is writable.
- No previous write operation from this producer is pending completion.
- More data remains within the finite target.

Allowing one in-flight write trades some throughput for clarity and an easily provable bound. When optimizing later, you can widen it to a **bounded window** of in-flight bytes/messages, but never remove the bound.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

import java.util.concurrent.RejectedExecutionException;

public final class GatedFiniteSender extends ChannelInboundHandlerAdapter {
    private static final int CHUNK_BYTES = 1024;

    private final int totalChunks;
    private int nextChunk;
    private boolean writeInFlight;
    private boolean stopped;

    public GatedFiniteSender(int totalChunks) {
        if (totalChunks < 0) {
            throw new IllegalArgumentException("Negative chunk count");
        }
        this.totalChunks = totalChunks;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        ctx.fireChannelActive();
        pump(ctx);
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        if (ctx.channel().isWritable()) {
            pump(ctx);
        }
        ctx.fireChannelWritabilityChanged();
    }

    private void pump(ChannelHandlerContext ctx) {
        // Handler instance belongs to one EventLoop/Channel, not @Sharable.
        if (stopped || writeInFlight
                || !ctx.channel().isActive()
                || !ctx.channel().isWritable()
                || nextChunk == totalChunks) {
            return;
        }

        // Allocate only when credit exists: no unbounded prefetch.
        ByteBuf message = ctx.alloc().buffer(CHUNK_BYTES);
        message.writeInt(nextChunk);
        message.writeZero(CHUNK_BYTES - Integer.BYTES);

        nextChunk++;
        writeInFlight = true;

        // When writeAndFlush accepts message, ownership transfers to Netty.
        ctx.writeAndFlush(message).addListener(future -> {
            writeInFlight = false;
            if (!future.isSuccess()) {
                stopped = true;
                ctx.close();
                return;
            }

            // Do not call pump recursively inside the listener if the Future
            // completes synchronously (as with EmbeddedChannel).
            if (!stopped && ctx.channel().isActive()
                    && nextChunk != totalChunks) {
                try {
                    ctx.executor().execute(() -> pump(ctx));
                } catch (RejectedExecutionException shuttingDown) {
                    stopped = true;
                    ctx.close();
                }
            }
        });
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        stopped = true;
        ctx.fireChannelInactive();
    }
}
~~~

### Attaching to the Pipeline

~~~java
channel.pipeline().addLast("sender", new GatedFiniteSender(100));
~~~

This is a **raw TCP** example: each chunk has a 4-byte sequence number followed by 1,020 zero bytes. It does not include length-prefix framing for the receiver to separate messages; real applications need an appropriate codec and framing. The handler is created **per Channel**, because `nextChunk`/`writeInFlight`/`stopped` hold per-connection state.

**Lifecycle explanation:**

1. Channel active → calls `pump`.
2. If writable and no write in flight → allocates exactly one 1 KiB `ByteBuf`.
3. Calls `writeAndFlush` and awaits the Future via an asynchronous listener.
4. When write succeeds → schedules the next `pump` turn on the EventLoop.
5. If the Channel turns unwritable in the middle → `pump` does not allocate a chunk; waits for `writabilityChanged` or write completion.
6. When the Channel closes or write fails → `stopped=true`; stops generating data.

**Limitations of the example:** Only one write operation from this producer is pending at a time; other handlers on the same Channel can still write and make the Channel unwritable. A successful write is not a business ACK. To send multiple messages efficiently, expand the window with bounds on **in-flight bytes and Futures**, rather than relying solely on `Channel.isWritable`.

### Why Not Run a Continuous while Loop?

Writing a `while` loop until the Channel turns false can hold the EventLoop too long when transport flushes fast; if Netty never builds enough backlog to cross the high watermark, the loop can generate massive work before other events are processed. Using callbacks and EventLoop tasks **yields turns**, preserving fairness across Channels.

## 9. When Upstream Has Demand: Request by Credit, No Unbounded Prefetch

Suppose the data source is a publisher or event stream supporting **request(n)**. To actually make the producer stop:
- Request new elements only when writable **and** internal credit remains.
- Never call `request(Long.MAX_VALUE)` without memory bounds.
- When the source emits an item, debit credit, encode, and write.
- When the Future completes or the Channel becomes writable again, issue **bounded** additional credit.
- When the source completes/errors/cancels, cancel pending credits and clean up.

Logic diagram:

~~~text
Producer demand window: max 4 messages / 32 KiB
    |
    +-- Channel writable, inFlight < window: request <= 1 more item
    +-- Channel unwritable: request 0 more
    +-- Source emits item: debit credit, write
    +-- Write Future success: release inFlight credit
    +-- Write Future failure: fail/cancel/close
    +-- Channel closed: subscription.cancel(), release outstanding
~~~

**Important for Reactive Streams:** An already-issued `request(n)` cannot simply be retracted; the source may still emit all granted items before the Channel flips `writable=false`. Thus you need **bounded outstanding demand** and a finite reserve buffer.

### Do Not Confuse Source Request Count with Network Write Futures

If a publisher sends a 5 MiB object when only 32 KiB of quota remains, `request(1)` still blows the byte budget. Message-count credit is only safe when **max message bytes are capped**. For variable payloads, use **byte-budget** credits or enforce item size limits before admission.

For Kafka, DB cursors, file readers, or RPC streams, pause/resume and replay semantics differ. If a source cannot pause within the required timeframe, decide explicitly: **bounded buffer, return backpressure error, drop/coalesce, or offload to durable storage**. Never silently grow a heap queue.

## 10. When the Source Cannot Pause: Bounded Application Outbox

Some sources like SDK callbacks, telemetry bursts, or other thread pools can still emit messages while the Channel is unwritable. In that case, you can use a **bounded outbox** capping total `ByteBuf` bytes and item count.

Note: this queue is **not part of `ChannelOutboundBuffer` accounting** until messages are handed to `ctx.write`. Hence `Channel.isWritable` may remain true even while the application queue is filling up.

### Ownership Principles

An **offer** method should have a clear contract:
- When returning true, **the outbox takes ownership** of the `ByteBuf`.
- When returning false, the outbox itself **releases the rejected message**; the caller must not double-release.
- Every message remaining in the queue must be released on `ChannelInactive` or `handlerRemoved`.
- Once the outbox calls `ctx.write(message)`, ownership has **transferred to Netty**; do not release again when the Future completes.
- Callers outside the EventLoop must submit via the Channel's executor with **bounded pending tasks**, otherwise the cross-thread task queue itself becomes unbounded.

### Netty Code: Outbox Bounded by Bytes and Item Count

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.util.ReferenceCountUtil;

import java.util.ArrayDeque;
import java.util.concurrent.RejectedExecutionException;

public final class BoundedOutbox extends ChannelDuplexHandler {
    private static final int MAX_ITEMS = 64;
    private static final int MAX_QUEUE_BYTES = 64 * 1024;
    private static final int MAX_DRAIN_BATCH = 16;

    private final ArrayDeque<ByteBuf> queue = new ArrayDeque<>();
    private long queuedBytes;
    private boolean draining;
    private boolean scheduled;
    private boolean closed;

    // Call only on the EventLoop, after the handler is added to the Channel.
    // Returns true if ownership accepted. On false, outbox releases buf.
    public boolean offer(ChannelHandlerContext ctx, ByteBuf buf) {
        if (!ctx.executor().inEventLoop()) {
            throw new IllegalStateException("EventLoop only");
        }

        int size = buf.readableBytes();
        if (closed || !ctx.channel().isActive()
                || queue.size() >= MAX_ITEMS
                || size > MAX_QUEUE_BYTES
                || queuedBytes > MAX_QUEUE_BYTES - size) {
            ReferenceCountUtil.release(buf);
            return false;
        }

        queue.addLast(buf);
        queuedBytes += size;
        drain(ctx);
        return true;
    }

    private void drain(ChannelHandlerContext ctx) {
        if (draining || closed || !ctx.channel().isActive()) {
            return;
        }
        draining = true;
        int sent = 0;
        try {
            while (sent < MAX_DRAIN_BATCH && !queue.isEmpty()
                    && ctx.channel().isWritable()
                    && ctx.channel().isActive()) {
                ByteBuf next = queue.removeFirst();
                queuedBytes -= next.readableBytes();

                // Netty owns next once passed to ctx.write.
                ctx.write(next).addListener(future -> {
                    if (!future.isSuccess()) {
                        ctx.close();
                    }
                });
                sent++;
            }
            if (sent > 0) {
                ctx.flush();
            }
        } finally {
            draining = false;
        }

        // If this turn stopped at batch cap while Channel is still writable,
        // yield the EventLoop and schedule next drain instead of spinning in one callback.
        if (!queue.isEmpty() && ctx.channel().isWritable()) {
            scheduleDrain(ctx);
        }
    }

    private void scheduleDrain(ChannelHandlerContext ctx) {
        if (scheduled || closed) {
            return;
        }
        scheduled = true;
        try {
            ctx.executor().execute(() -> {
                scheduled = false;
                drain(ctx);
            });
        } catch (RejectedExecutionException stopping) {
            scheduled = false;
            closeAndRelease(ctx);
        }
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        if (ctx.channel().isWritable()) {
            drain(ctx);
        }
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        releaseQueued();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        releaseQueued();
    }

    private void closeAndRelease(ChannelHandlerContext ctx) {
        releaseQueued();
        if (ctx.channel().isActive()) {
            ctx.close();
        }
    }

    private void releaseQueued() {
        closed = true;
        ByteBuf value;
        while ((value = queue.pollFirst()) != null) {
            ReferenceCountUtil.release(value);
        }
        queuedBytes = 0;
    }
}
~~~

**Scope:** The sample only illustrates an outbound queue holding **ByteBuf** operated on **one EventLoop**. It does not replace admission control prior to encoding, nor does it bound pending tasks on the EventLoop from other threads. Callers outside the EventLoop must not call `offer` directly; use a bridge with bounded pending tasks/bytes or apply backpressure at the source.

The sample accepts and immediately releases rejected messages as an API choice; for critical business messages, it is better **not to allocate a `ByteBuf` before checking slot availability**, or to return a backpressure error upstream without losing data. Define reject/cancel semantics for the sender.

### Note on drain and writabilityChanged

If the queue has no data to drain, no wakeup is needed. If the Channel is unwritable, the outbox retains **at most 64 items / 64 KiB** and waits for the writable event. If the Channel is writable but stops at the batch cap of 16, it schedules another EventLoop task instead of writing thousands of items in one shot.

**Do not promise ordering across multiple external producers without explicit serialization.** Queue insertion order reflects the order received by the EventLoop, not necessarily emission timestamps on other threads.

## 11. Inbound AUTO_READ Differs from Outbound Backpressure

Netty configurations often use **ChannelConfig.setAutoRead(false)**. This is an inbound throttling mechanism:
- When `autoRead=false`, Netty can stop proactively reading new data from the socket per transport behavior.
- It does **not** automatically stop an app producer generating outbound writes.
- It does **not** discard `ByteBuf` instances already held in memory by the application or codecs.
- It does not replace frame/message limits or slow-client deadlines.

Example:

~~~java
if (!ctx.channel().isWritable()) {
    // Use only if the application genuinely wants to reduce inbound load too.
    ctx.channel().config().setAutoRead(false);
}

// Once queue/quota conditions permit reading again:
if (ctx.channel().isActive() && canResumeInbound()) {
    ctx.channel().config().setAutoRead(true);
}
~~~

**`canResumeInbound()` is an application policy**, not a built-in Netty method. For an incoming HTTP request or a protocol needing Ping/Pong/ACK to progress, pausing inbound for too long can cause logic deadlocks or timeouts. Backpressure must be designed per protocol rather than blindly toggling `AUTO_READ` whenever output slows down.

## 12. Write Batching and Flush Policies to Reduce Overhead

Calling `writeAndFlush` for every tiny message can add syscall, TLS record/flush, and context processing overhead. When valid small batches exist:
1. Call **ctx.write(msg)** for several messages.
2. Call **ctx.flush()** once at the end of the batch.
3. Never build unbounded batches; cap message count and total bytes.
4. If the Channel turns unwritable mid-batch, stop pulling from the source and flush already-accepted messages.
5. Set a flush deadline so messages do not wait forever under sparse traffic.

~~~java
int sent = 0;
while (sent < MAX_BATCH && channel.isWritable() && hasNext()) {
    ByteBuf next = encodeNextBounded();
    ctx.write(next);
    sent++;
}
if (sent > 0) {
    ctx.flush();
}
~~~

This snippet is valid only when **hasNext()** and **encodeNextBounded()** do not block the EventLoop, each message size is capped, and the source does not prefetch unboundedly. For write futures, collect/combine completions per policy if callers need feedback rather than merely flushing.

**Do not use flush batching to mask an unbounded queue.** Reducing syscalls does not fix memory growth when the remote reads slowly. Regular flushing while the producer never stops can still cause overload.

## 13. EmbeddedChannel: Proving Unwritable Still Allows Write

The key point to **test directly**: when a Channel flips to false, another `write` call can still enqueue a message. Do not rely solely on conceptual descriptions.

With **EmbeddedChannel**, call **channel.write(message)** **without flushing** to accumulate pending outbound entries. If you immediately call **writeOutbound(...)** or `writeAndFlush` in a test, `EmbeddedChannel` may drain straight to the outbound test queue, clearing backlog too fast to observe the high watermark.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

class UnwritableStillAcceptsWriteTest {

    private static ByteBuf payload() {
        return Unpooled.buffer(128).writeZero(128);
    }

    @Test
    void writeAfterUnwritableIsNotAutomaticallyRejected() {
        AtomicInteger becameUnwritable = new AtomicInteger();
        AtomicInteger becameWritable = new AtomicInteger();

        EmbeddedChannel channel = new EmbeddedChannel(
            new ChannelInboundHandlerAdapter() {
                @Override
                public void channelWritabilityChanged(
                        ChannelHandlerContext ctx) {
                    if (ctx.channel().isWritable()) {
                        becameWritable.incrementAndGet();
                    } else {
                        becameUnwritable.incrementAndGet();
                    }
                    ctx.fireChannelWritabilityChanged();
                }
            });

        channel.config().setWriteBufferWaterMark(
            new WriteBufferWaterMark(128, 256));

        try {
            int writtenBeforeFalse = 0;
            while (channel.isWritable() && writtenBeforeFalse < 32) {
                // write WITHOUT flush; ChannelOutboundBuffer builds backlog.
                channel.write(payload());
                writtenBeforeFalse++;
            }

            assertFalse(channel.isWritable(),
                "Pending writes should pass high watermark");
            assertTrue(writtenBeforeFalse > 0);
            assertTrue(becameUnwritable.get() >= 1);

            // This is the core behavior of the lesson:
            // write is still callable and the message is not auto-rejected.
            ChannelFuture extra = channel.write(payload());
            assertFalse(extra.isDone(),
                "Unflushed write remains pending");

            // Flush both messages created before false and extra.
            channel.flush();
            assertTrue(extra.isSuccess());
            assertTrue(channel.isWritable());
            assertTrue(becameWritable.get() >= 1);

            int outboundCount = 0;
            ByteBuf next;
            while ((next = channel.readOutbound()) != null) {
                try {
                    assertEquals(128, next.readableBytes());
                    outboundCount++;
                } finally {
                    next.release();
                }
            }
            assertEquals(writtenBeforeFalse + 1, outboundCount);
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

### Why Not Hardcode the Exact Number of Writes to Flip False?

Netty can add per-message overhead and use **MessageSizeEstimator**; the exact number of messages needed to cross the high watermark may vary by version or message type. The test only asserts the state **eventually turns false within a finite bound**, rather than guessing exact pending bytes after each write.

### What the Test Proves and Does Not Prove

**Proves:** false does not automatically reject writes; pending writes can still be enqueued; after flushing, backlog drains and state can return to true.

**Does not prove:** a real remote peer received the bytes, the kernel TCP send buffer drained, TLS encrypted buffers cleared, or the application survives a long-lived slow client. Those require real-socket integration/load tests.

## 14. EmbeddedChannel: writeAndFlush Is Still Not an Auto-Throttle

An easy mistake is replacing `write(...)` with `writeAndFlush(...)`. **Flush does not drop or block the producer when unwritable**.

### Adding a Test for Calling writeAndFlush While False

~~~java
@Test
void writeAndFlushCanDrainEvenWhenPreviousStateWasUnwritable() {
    EmbeddedChannel channel = new EmbeddedChannel();
    channel.config().setWriteBufferWaterMark(
        new WriteBufferWaterMark(128, 256));

    try {
        int before = 0;
        while (channel.isWritable() && before < 32) {
            channel.write(Unpooled.buffer(128).writeZero(128));
            before++;
        }

        assertFalse(channel.isWritable());

        // No if (channel.isWritable()) guard here.
        ChannelFuture future = channel.writeAndFlush(
            Unpooled.buffer(128).writeZero(128));

        assertTrue(future.isSuccess());

        int count = 0;
        ByteBuf buf;
        while ((buf = channel.readOutbound()) != null) {
            buf.release();
            count++;
        }
        assertEquals(before + 1, count);
        assertTrue(channel.isWritable());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

This test uses the same JUnit/Netty imports as the class in Section 13; it can be placed as a method in the same class. **EmbeddedChannel simulates an in-memory transport**, so the Future can complete immediately. On a real socket, write Futures depend on transport send capacity and can stay pending or fail.

**Never use this test result as justification to keep writing when the Channel is false.** It demonstrates API behavior, not memory safety. Production policies must stop generating new work when false.

## 15. EmbeddedChannel: Finite Producer Does Not Generate Unbounded ByteBufs

With **GatedFiniteSender**, chunks have a fixed size and predetermined count. The test below verifies the exact chunk count is emitted and each outbound ByteBuf is released by the test.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class GatedFiniteSenderTest {

    @Test
    void producesFourSequentialChunksAndStops() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new GatedFiniteSender(4));

        try {
            // Next-chunk tasks are scheduled on EmbeddedEventLoop.
            channel.runPendingTasks();

            for (int index = 0; index < 4; index++) {
                ByteBuf outbound = channel.readOutbound();
                assertNotNull(outbound);
                try {
                    assertEquals(1024, outbound.readableBytes());
                    assertEquals(index, outbound.readInt());
                } finally {
                    outbound.release();
                }
            }
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

The pattern keeps only one pending write per producer: **writeInFlight** prevents allocating a new chunk until the Future completes. This makes proving the per-producer upper bound easy in the lesson; peak throughput may suffer if transport latency is high, in which case use a bounded byte/message window instead of one write.

## 16. EmbeddedChannel: Bounded Outbox Reject and Release

Testing an outbox requires deliberately making the Channel **unwritable first**, so the outbox cannot drain immediately and exposes its internal limit. You can build pending `ChannelOutboundBuffer` entries using unflushed writes, then submit 64 ByteBufs of 1 KiB to the outbox:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class BoundedOutboxTest {

    @Test
    void rejectsAndReleasesWhenQueueIsFull() {
        BoundedOutbox outbox = new BoundedOutbox();
        EmbeddedChannel channel = new EmbeddedChannel(outbox);

        channel.config().setWriteBufferWaterMark(
            new WriteBufferWaterMark(128, 256));

        try {
            // Create pending writes in ChannelOutboundBuffer; do not flush.
            for (int i = 0; i < 32 && channel.isWritable(); i++) {
                channel.write(Unpooled.buffer(128).writeZero(128));
            }
            assertFalse(channel.isWritable());

            ChannelHandlerContext ctx =
                channel.pipeline().context(outbox);
            assertNotNull(ctx);

            List<ByteBuf> accepted = new ArrayList<>();
            for (int i = 0; i < 64; i++) {
                ByteBuf oneKiB =
                    Unpooled.buffer(1024).writeZero(1024);
                assertTrue(outbox.offer(ctx, oneKiB));
                accepted.add(oneKiB);
            }

            ByteBuf rejected = Unpooled.buffer(1).writeByte(1);
            assertFalse(outbox.offer(ctx, rejected));
            assertEquals(0, rejected.refCnt(),
                "Rejected buffer is released by outbox");

            // Connection closes: outbox owns and releases 64 queued ByteBufs.
            channel.close();
            for (ByteBuf queued : accepted) {
                assertEquals(0, queued.refCnt());
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test proves **the app queue is bounded** and cleans up on inactive. It does not prove queues from worker threads are bounded, because `offer` is only allowed on the EventLoop and no external producer is in the test. When implementing a cross-thread bridge, test separately that **task queues, message sizes, and total outstanding bytes** also stay within budget.

### Invariants to Maintain

| Condition | Invariant |
| --- | --- |
| Outbox accepts message | Quota accounted for exactly once |
| Outbox rejects | ByteBuf is released; caller receives rejection signal |
| Outbox drains | App queue quota decremented; ownership transferred to Netty |
| Write Future fails | Fail/finalize request; do not re-release handed-over buffer |
| Channel inactive | Release entire remaining queue |
| Handler removed | Clean up remaining queue; no `refCnt` leak |
| EventLoop shutdown | Scheduled tasks stop generating new data |
| Multiple producers | Bounded bridge into EventLoop, not just a bounded outbox |

## 17. Checking isWritable Before Every Write Is Still Not Enough

A common snippet:

~~~java
if (ctx.channel().isWritable()) {
    ctx.writeAndFlush(makeNextMessage());
}
~~~

It helps, yet **is not full admission control**, because:

- A single message can exceed the entire high watermark.
- Several other producers can write concurrently to the same Channel.
- Previously scheduled EventLoop tasks may already hold huge payloads.
- A source may have prefetched thousands of messages before false.
- A callback will never be invoked again if you just return without a **resume path**.
- If the producer keeps buffering data without a quota, backlog merely **shifts** from Netty to a heap queue.

A sounder design ties together multiple conditions:

~~~text
Admit new work only if:
  Channel active
  AND Channel writable (or reserved control-message credit)
  AND application in-flight bytes/messages below bound
  AND upstream source can be paused / has bounded prefetch
  AND request/session deadline has not expired
~~~

**Two levels of backpressure are needed:** (1) pressure signals from the Netty outbound Channel and (2) application-level quotas **before creating or accepting a ByteBuf**. Having only level (1) can still OOM because app queues are invisible to watermarks.

## 18. Calling from Multiple Threads: Channel.writeAndFlush Does Not Auto-Backpressure

Netty lets you invoke write APIs from other threads; the necessary work is dispatched to the corresponding EventLoop. But if 100 threads each continuously post tasks, the EventLoop task queue can grow before Channel outbound accounting reflects the full load.

~~~text
Worker Thread 1 --\
Worker Thread 2 ---+--> EventLoop task queue --> Netty outbound buffer --> TCP
Worker Thread 3 --/
      |                        |
      +---- Bounded admission -+---- Watermark / isWritable
~~~

Requirements:
- A **bounded queue / semaphore / byte budget** on the sending-thread side.
- Reject or wait **outside the EventLoop**, with clear timeouts/cancellation.
- Never allocate or retain unbounded ByteBufs before receiving credit.
- Route completions back to caller logic on write Future success/failure.
- Pass data needing strict ordering across one serializing executor/boundary if the protocol requires it.
- Avoid reading **isWritable()** on a worker thread as an **atomic reservation**; state can change right after the check.

### Trap: Using a Queue to Mask Unwritable Errors

~~~java
// WRONG: unbounded app queue, does not stop upstream.
if (!channel.isWritable()) {
    pendingMessages.add(message); // unbounded ArrayDeque
    return;
}
channel.writeAndFlush(message);
~~~

This is not a solution; it only moves pressure from `ChannelOutboundBuffer` to `pendingMessages`. Replace it with a bounded queue capped by **count, byte length, and age/deadline**, an on-full policy, and stop/resume signaling to the source.

## 19. TLS, HTTP, WebSocket, and Codecs Can Add Extra Backlog

A Netty pipeline has multiple handlers. An outbound application `ByteBuf` may pass through encoders, compression, or TLS before becoming bytes written to the socket.

~~~text
App source
  -> App queue / pending Future
  -> HTTP / WS / binary frame encoder
  -> SslHandler (TLS records, crypto/native buffers)
  -> ChannelOutboundBuffer / OS socket
  -> Network
  -> Remote receive buffer
  -> Remote application
~~~

Therefore, if you measure only a single metric at the end of the pipeline:
- The app queue can be full while the Channel is still writable.
- Payloads can expand during encoding, compression, or TLS framing.
- A large response can be split into many ByteBufs/records.
- The remote application can stop reading while the Channel takes time to reflect pressure.
- Multiple flow-control layers exist with different semantics and policies.

### HTTP/1.1 Streaming Response

When a server sends a response body via **HttpContent** chunks:
- Do not read/allocate an entire 2 GiB file into memory before starting.
- Allocate/read one fixed-size chunk only while outbound credit remains.
- Pause the file source when the Channel is unwritable or in-flight limits are exhausted.
- Remember to send **LastHttpContent** when the body finishes normally.
- If the Channel closes mid-stream, cancel file reading, release ByteBufs, and fail completion promises.

**HTTP chunked transfer encoding is not an automatic backpressure mechanism.** It provides framing to stream unknown-length bodies; it does not bound how many `HttpContent` chunks the application can produce.

### WebSocket Push

WebSockets often stay open for minutes or hours. If a client reads slowly:
- Frame payload limits only cap **a single message**.
- The application can still generate infinite messages.
- Outbound queues can grow even though every message is valid.
- You need bounded outstanding messages/bytes and drop/coalesce policies for telemetry.
- Do not treat **Ping/Pong** as an application ACK.
- When the Channel is closing, stop generating data frames and release pending items.

### TLS and Handshake

When using **SslHandler**, avoid starting tasks that generate large application data before the handshake completes and server identity is verified. TLS may buffer/coordinate outbound data during the handshake, causing an eager source to pre-create too much payload.

~~~java
tls.handshakeFuture().addListener(future -> {
    if (!future.isSuccess()) {
        failPendingAndClose(ctx);
        return;
    }
    // Start the demand-gated producer here, not before TLS is ready.
    startBoundedProducer(ctx);
});
~~~

**failPendingAndClose** and **startBoundedProducer** are application-defined callbacks; the snippet only illustrates **when to enable the producer**. On handshake failure, never retry by disabling TLS or skipping hostname verification.

## 20. UDP and Other Transports Have Different Semantics from TCP

**DatagramChannel** sends UDP datagrams; UDP has no reliable byte stream, automatic ACKs, or TCP-equivalent congestion control. When a write Future succeeds, you cannot infer the remote peer received the datagram. Datagrams can still be dropped by the network, kernel, or receiver.

| Criterion | TCP | UDP |
| --- | --- | --- |
| Transport | Ordered byte stream | Packet-delimited datagrams |
| Delivery guarantee | TCP performs retransmissions while connection is active | No delivery guarantee |
| Slow remote reader | TCP receive window and socket buffers throttle throughput | Datagrams can be dropped |
| Write Future | Completes write operation per Netty/transport | Not a remote delivery ACK |
| isWritable/watermarks | Channel outbound buffer pressure | Depends on Channel/transport implementation |
| Application policy | Pause source/credit, timeouts, backpressure | Rate limiting, bounded queues, app-level drop/retry protocol per use case |

Do not use `isWritable` as **proof that datagrams reached the destination**. If a UDP application needs rate control, retries, deduplication, or congestion avoidance, design them at the application layer or pick an appropriate protocol.

### HTTP/2 Flow Control Differs from Channel.isWritable

HTTP/2 also has protocol-level **connection/stream flow-control windows**. A TCP Channel may be writable while an HTTP/2 stream has no window left to send DATA. Conversely, a stream window may have credit while TCP outbound has exceeded the high watermark. Thus combine **both protocol credit and Channel-level writability**; never let a single boolean stand in for all flow-control state.

## 21. Failure and Cancellation: Who Releases Pending Data?

Every queue needs lifecycle handling for success, failure, cancellation, and Channel closure.

| Event | Mandatory Action |
| --- | --- |
| Write Future succeeds | Decrement in-flight quota; optionally grant new credit |
| Write Future fails | Fail caller, apply retry/fail-fast decision, clean up |
| ChannelInactive | Cancel producer/subscription, release app queue |
| HandlerRemoved | Release retained data; do not hold stale references |
| Timeout | Cancel pending request/task, return quota, evict stale items |
| Upstream cancel | Stop source, release accepted-but-unsent items |
| EventLoop shutdown | Stop scheduling new work, clean up |
| Outbox reject | Release or return ownership per documented contract |
| Remote ACK timeout | Handle per business semantics; do not resend infinitely |

### ByteBuf Ownership Transfer Rules

~~~text
Producer allocates ByteBuf
     |
     +-- Not yet written/offered -> producer owns; must release if discarded
     |
     +-- Outbox.offer true       -> outbox owns
     |                              -> releases on abort/close
     |                              -> transfers to Netty on ctx.write
     |
     +-- Outbox.offer false      -> example policy: outbox releases
     |
     +-- ctx.write(msg)          -> Netty outbound owns message
     |                              -> caller must not release again
     |
     +-- Consumer readOutbound() from EmbeddedChannel
                                 -> test owns, must release
~~~

**Double release** and **use-after-release** typically occur when a callback both forwards and releases data, or when a worker keeps a `ByteBuf` after an autoRelease callback without retaining. **Leaks** occur when a queue keeps ByteBufs after `ChannelInactive`, or when a source allocates and forgets to release on the reject branch.

### No Unbounded Retries

If writes fail or the Channel stays unwritable too long, immediate infinite retries only amplify pressure. Use:
- Per-request/message deadlines.
- Bounded retry counts and exponential backoff outside EventLoop blocking.
- Circuit breakers/bulkheads when downstreams remain overloaded.
- Idempotency keys or deduplication where application replay could duplicate operations.
- Explicit drop/coalesce policies for loss-tolerant data.
- Task/Promise/ByteBuf cleanup on every exit path.

## 22. Timeouts and EventLoop Fairness

**Backpressure has two dimensions:** protecting memory and protecting **EventLoop execution time**. A producer could hold only 1 KiB in `ChannelOutboundBuffer` while running a CPU loop for hundreds of thousands of iterations, starving other Channels of service.

### Limits to Coordinate

| Limit | Goal |
| --- | --- |
| MAX_BATCH_ITEMS | Cap messages generated/written in one callback |
| MAX_BATCH_BYTES | Cap bytes encoded in one turn |
| MAX_IN_FLIGHT_WRITES | Prevent too many pending Futures |
| MAX_APP_QUEUE_BYTES | Bound ByteBufs not yet handed to Netty |
| PRODUCER_DEADLINE | Prevent holding requests/sources indefinitely |
| PER_CHANNEL_RATE | Prevent one Channel from monopolizing throughput |
| GLOBAL_IN_FLIGHT_BYTES | Prevent thousands of Channels from jointly exhausting memory |
| EVENTLOOP_TASK_BUDGET | Prevent one producer from hogging the EventLoop |
| WRITE_TIMEOUT / ACK_TIMEOUT | Distinguish stalled writes from missing business ACKs |

**`ctx.executor().execute(...)`** lets you yield turns, yet the **event loop task queue itself does not necessarily have a bound suited to your workload**. Do not post unbounded `execute` tasks to simulate backpressure. If encoding can block or run long, move blocking/CPU-heavy work to an executor with **bounded queue and concurrency**, then return results safely to the EventLoop.

### Avoiding Deadlocks When Pausing Inbound

If the application pauses `AUTO_READ` while needing to read **ACK/Pong/control messages** to free credit, a logic deadlock can happen. When designing:
- Identify which control messages must still make progress.
- Set connection close timeouts when no progress occurs.
- Never block the EventLoop waiting on write Futures or ACKs.
- Prefer throttling the **producer at the source** instead of blindly halting the entire protocol.

## 23. Slow Receiver Integration Test: Criteria Instead of Hard Timings

`EmbeddedChannel` proves Netty mechanics in memory, but does not simulate full TCP kernel buffers or a real slow-reading receiver. Add integration tests on loopback or a testbed:

~~~text
Server:
  - WriteBufferWaterMark(low=32 KiB, high=64 KiB)
  - Producer emits 1–4 KiB chunks under bounded demand
  - Metrics: isWritable transitions, appQueueBytes, inFlightBytes
  - No blocking the EventLoop

Client:
  - Connects via TCP but deliberately reads very slowly
  - After a period, speeds up reading again
  - Optionally tunes receive buffer if transport supports it

Expected:
  - When network slows, producer stops/pauses per policy
  - App queue/in-flight bytes stay within hard limits
  - Does not grow linearly with total intended messages
  - When client resumes reading, progress resumes and eventually completes
  - Channel close mid-stream -> cleanup, zero ByteBuf leaks
~~~

### Why Not Assert a Fixed Wall-Clock Time?

OS send/receive buffers, TCP autotuning, loopback speed, VM scheduling, TLS, and Netty transport all affect when a Channel turns unwritable. A test expecting “after exactly 3 writes, at exactly 10 ms `isWritable=false`” will be flaky.

**Instead, assert safety invariants:**
- Application backlog stays within quota regardless of network speed.
- No unbounded allocation.
- Progress once the receiver resumes.
- Pause duration has a bound/deadline.
- All ByteBufs and tasks are cleaned up on cancel/close.
- One slow Channel does not starve other Channels.

In production load tests, watch **RSS/direct memory, heap GC, pending write metrics, EventLoop latency, queue depth, and retransmits**. Never measure throughput alone while ignoring memory and tail latency.

## 24. Observability: Measuring the Right States and Queues

To verify the producer truly obeys backpressure, measure **both sides**: the Netty Channel and upstream.

| Suggested Metric | Meaning |
| --- | --- |
| netty_channel_unwritable_transitions_total | Count of Channel writable→false transitions |
| netty_channel_writable_transitions_total | Count of Channel returning to true |
| netty_channel_unwritable_duration_seconds | Duration producer stayed paused due to Channel |
| app_outbox_items | Items currently sitting in the outbox |
| app_outbox_bytes | Total readableBytes in the app queue |
| app_outbox_rejections_total | Requests/messages rejected because queue is full |
| app_producer_paused_total | Count of producer pauses |
| app_producer_resumed_total | Count of producer resumes |
| app_in_flight_write_bytes | Byte credits held by pending Futures |
| app_write_latency_seconds | Latency between write and Future completion |
| app_write_failures_total | Failed write count |
| eventloop_task_queue_depth | Task queue pressure where compatible metrics exist |
| eventloop_latency_seconds | EventLoop scheduling delay |
| process_direct_memory_bytes | Direct/native memory pressure from allocator/JVM |

Do not assume Netty public APIs expose every metric above out of the box. Several must be **counted by the application itself**, or pulled from allocator/JVM/transport instrumentation. Do not call internal `ChannelOutboundBuffer` APIs in production solely for metrics without a supported contract and version testing.

### Log State Transitions, Do Not Flood

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();

    // Metric counter / sampled trace; do not log every write or byte.
    recordWritabilityTransition(ctx.channel().id().asShortText(),
                                writable);

    ctx.fireChannelWritabilityChanged();
}
~~~

**`recordWritabilityTransition`** is an example application API. Using Channel IDs as labels for every connection causes rapid cardinality explosion; prefer aggregating by service/route/transport, reserving Channel IDs for sampled debugging.

### Key Warning Indicators

- **Prolonged unwritable** when the receiver is expected to be healthy.
- **App outbox bytes hovering near hard limit** frequently.
- **Outbox rejects** rising.
- **Pending write latency** climbing alongside RTT or peer read lag.
- **EventLoop latency** rising while a producer busy-loops.
- **Direct memory** climbing even after write traffic drops.
- **Channel close cleanup** failing to return ByteBuf/refCnt to expected levels.

## 25. Anti-Patterns That Cause OOM or EventLoop Stalls

| Anti-Pattern | Why It Is Wrong | Alternative |
| --- | --- | --- |
| Calling `writeAndFlush` in an unbounded `while` loop | Does not wait for peer; can fill outbound buffer | Demand-driven producer + bounded batching |
| Keeping writing when `isWritable=false` because no exception is thrown | Backlog grows past high watermark | Pause source, bound outstanding work |
| Dumping all messages into an unbounded `ArrayDeque` when false | Shifts backlog from Netty to heap | Queue bounded by count/bytes/time |
| Only high/low watermarks, no app quota | Only signals pressure; sets no hard cap | Global/per-Channel byte budgets |
| Setting `maxFrameLength` without capping frame count | Message stream remains unbounded | Message/request-level budgets |
| Using `isWritable` as an atomic reservation across threads | State can change before write executes | Admission semaphore / EventLoop serialization |
| Setting `AUTO_READ=false` assuming outbound producer stops | `AUTO_READ` governs inbound | Pause specific file/broker/publisher sources |
| Calling `Future.sync` on the EventLoop | Blocks the very thread doing I/O | Async listeners/Promises |
| Flushing every tiny message | Adds flush/record/syscall overhead | Capped batching with flush deadline |
| Batching millions of writes without yielding EventLoop | Starves other Channels | `MAX_BATCH` + schedule continuation |
| Ignoring Future failures | Leaks pending state/credits, bad retries | Fail pending, release reservations, close |
| Releasing ByteBuf after `ctx.write` | Double release / use-after-free | Single ownership transfer |
| Not releasing ByteBufs still in app queue on `ChannelInactive` | Direct memory leak | Idempotent cleanup |
| Measuring only Netty pending, ignoring app queues | Misses backlog outside watermarks | Instrument all queues/credits |
| Infinite retries on every failed write | Amplifies pressure and duplicates business ops | Bounded retries, deadlines/idempotency |
| Producer emitting before TLS handshake | Buffers large payloads before TLS is ready | Start only after handshake success |
| Treating TCP write success as business ACK | Can lose responses or duplicate work | Application-level correlation/ACK |

### Questions to Ask When Reviewing a Write Loop

Before approving an outbound write loop:
1. What is the per-iteration upper bound in bytes/messages?
2. How does the producer know when to stop?
3. When the Channel turns unwritable, what stops the file/DB/broker?
4. When writable returns, what signals resume?
5. If no resume event arrives, is there a valid timeout/retry path?
6. Are buffers sitting in Netty or another queue? Are both capped?
7. On failure/cancel, who releases ByteBufs and returns credits?
8. What does a successful write Future actually confirm?
9. Could many slow Channels jointly exhaust global memory?
10. Are slow-consumer, `ChannelInactive`, and queue-full tests in place?

## 26. Designing Policies by Data Type

Not every workload should handle backlog the same way:

| Workload | Policy Under Sustained Unwritable | Constraints |
| --- | --- | --- |
| Loss-tolerant dashboard telemetry | Drop old / coalesce by key | Ensure latest-state semantics |
| Mandatory event commands | Pause upstream or bounded durable queue | Application ACK, deadlines, dedup |
| File downloads | Stop reading next chunk | Backpressure I/O source, release buffers |
| HTTP response streaming | Pause body producer | Respect framing, timeouts |
| WebSocket live updates | Keep bounded latest snapshot | Do not queue old updates unboundedly |
| Real-time game snapshots | Drop stale snapshots per policy | Do not arbitrarily drop control messages |
| Audit logs needing durability | Write to quota/backoff-managed storage | Do not hold everything on heap |
| Message broker consumers | Pause partitions / lower prefetch | Broker commit/ack semantics |
| UDP real-time voice | Rate control / drop stale frames | Accept packet loss possibility |

### Rejection Policies Must Be Explicit to Callers

If `outbox.offer() == false`, callers must know:
- Was the message released, or does ownership stay with the caller?
- Should it retry? After which signal?
- Is there a retry/deadline cap?
- Can the data be dropped?
- If this is a request, what error response goes back to the user?
- If durability is required, who persists it to storage?

**Do not throw exceptions inside the EventLoop as a default backpressure mechanism** if that just makes an exception handler write another error response, flood logs, or crash connections outside policy. Prefer explicit admission results and accounting.

## 27. Hands-On Labs: Proving Right and Wrong with Numbers

### Lab A — Unwritable Channel Still Accepts Write

Create an `EmbeddedChannel`, configure small watermarks, call `channel.write` without flushing until the Channel turns false, then issue one more write. Verify:
- False **does not automatically reject**.
- The extra message's write Future is incomplete before flush.
- After flush, the outbound message appears and the test caller releases the ByteBuf.
- Once backlog drains, the Channel can return to writable.

### Lab B — Comparing Unbounded vs. Bounded Sources

Set up a raw TCP server on loopback with a slow-reading client. Run 1 uses an unthrottled `writeAndFlush` producer; Run 2 uses `GatedFiniteSender` or a 64 KiB producer window. Measure:
- Pending writes and app queue length.
- Heap/direct memory and EventLoop latency.
- Completion time once the client resumes reading.
- Actual bytes received and write failures.
- Cleanup behavior when the client disconnects.

**Never run unbounded stress tests against production.** Set max data volume, deadlines, and a kill switch in the test environment.

### Lab C — Outbox Reject and Release

Use `BoundedOutbox` in `EmbeddedChannel`, keep the Channel unwritable, enqueue 64 KiB, then try adding another message. Assert `offer=false` and `rejected.refCnt=0`; close the Channel and assert queued buffers have `refCnt=0`. Retry with a single message larger than `MAX_QUEUE_BYTES`.

### Lab D — Byte Budget Before Encoding

Instead of encoding first and checking `isWritable` afterward, design an API:
1. The source requests a ticket for at most N bytes.
2. The admission controller checks per-Channel and global quotas.
3. The source encodes only after receiving a ticket.
4. When the write Future completes, return the ticket.
5. If the Channel closes, unreturned tickets are reclaimed idempotently.
6. Test that a source continuously trying to exceed quota never pushes memory above bounds.

### Lab E — TLS and Multiple External Workers

Have 8 producer workers emit data to a Netty client via `SslHandler` while the handshake fails. Enforce:
- No worker generates unbounded data before TLS readiness.
- No sensitive payload is sent when hostname verification fails.
- Pending promises fail and ByteBufs/credits are cleaned up.
- No plaintext fallback or trust-all configuration.
- Queues outside the EventLoop also enforce hard limits.

## 28. Self-Check Questions

1. Why can **`Channel.isWritable()==false`** not be interpreted as “write will throw an exception”?
2. What roles do high watermark and low watermark play? Why is hysteresis needed?
3. Does a successful `writeAndFlush` Future prove the peer parsed the message?
4. When a Channel stays writable while an app queue holds millions of items, does the system have proper backpressure?
5. Why is **`bytesBeforeUnwritable()`** not an exact reservation?
6. Can a message larger than the high watermark be enqueued?
7. If a producer runs a `while` loop without ever yielding, what happens to the EventLoop?
8. Why is `MAX_BATCH_ITEMS` still needed even when the Channel is very fast?
9. What does `AUTO_READ=false` help with, and what does it not help with for outbound?
10. When using `WebSocketFrameAggregator`, why does max message length not bound outbound message count?
11. Why do we need **byte** quotas in addition to item-count quotas?
12. If an app wants to prioritize control frames, can it stop all writes on false?
13. How do you detect ByteBuf leaks in an app outbox?
14. Does Netty automatically count ByteBufs sitting in a worker queue toward write watermarks?
15. On `ChannelInactive`, which sources and resources need cleanup?
16. Why schedule an EventLoop task to continue pumping instead of recursing directly from a completed Future?
17. Why do HTTP/2 stream windows differ from Channel writability?
18. Is a UDP write Future an ACK that the datagram reached the peer?
19. While a TLS handshake is pending, when should the application producer start?
20. How should slow-receiver integration tests be designed to avoid flakiness?
21. Why can dropping stale telemetry be reasonable while arbitrarily dropping transaction commands is wrong?
22. If the outbox is full but the caller keeps allocating ByteBufs and retrying infinitely, is the bound effective?
23. If a bounded queue holds 64 items of arbitrary size, can it still OOM?
24. If many Channels each hold 64 KiB, what service-wide limit is needed?
25. Which metrics prove the producer **actually stopped generating** rather than moving backlog to another queue?

### Guidance Answers

- **1–6:** Writability is a **signal**, and watermarks are not a hard limit; writes can still be enqueued.
- **7–10:** Producers need batch budgets and real pause/resume; EventLoop and `AUTO_READ` do not handle every source automatically.
- **11–16:** Bounded byte admission and ByteBuf ownership/cleanup matter more than a single boolean check.
- **17–20:** Protocol/transport flow control, TLS readiness, and integration tests are distinct boundaries.
- **21–25:** Policies depend on business semantics; safety requires global quotas and instrumenting every queue.

## 29. References and Conclusion

- [Netty 4.1 — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html): `isWritable`, `bytesBeforeWritable`, `bytesBeforeUnwritable`, `write`, and `flush`.
- [Netty 4.1 — ChannelConfig](https://netty.io/4.1/api/io/netty/channel/ChannelConfig.html): write-buffer watermarks and `AUTO_READ`.
- [Netty 4.1 — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html): low/high pending write thresholds.
- [Netty 4.1 — ChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html): `channelWritabilityChanged`.
- [Netty 4.1 — ChannelOutboundBuffer](https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html): outbound message accounting in Netty.
- [Netty 4.1 — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html): asynchronous write completion.
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html): testing pending writes, write/flush, and ByteBuf ownership.
- [Netty 4.1 — ByteBuf](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html): reference counting and `readableBytes`.
- [Netty — Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): ownership, retain/release, and leak diagnosis.
- [Netty 4.1 — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html): TLS handshake and outbound pipeline.
- [Reactive Streams specification](https://www.reactive-streams.org/): demand, `request(n)`, cancellation, and asynchronous backpressure.

**Example limitations:** The illustrative Java snippets use Netty 4.1.x APIs and JUnit Jupiter. Tests in this lesson were not executed or verified with Gradle during the STEP 4 authoring pass; before applying them, run against your exact Netty/Java/transport versions and add integration/load tests and a dedicated Content QA review. Watermark/quota numbers are illustrative and must be benchmarked against your workload.

**Takeaway:** **An unwritable Channel does not mean Netty automatically blocks the application from writing.** False merely signals outbound Channel pressure; the application can still enqueue data and grow backlog further. For genuine load control, combine **WriteBufferWaterMark + channelWritabilityChanged + bounded in-flight bytes/messages + pause/resume at the source**, along with **failure/timeout/cancellation/ByteBuf ownership** and a **global memory budget**. A system avoids OOM only when data can no longer be produced unboundedly while a peer reads slowly—not merely because the code called `isWritable()`.
