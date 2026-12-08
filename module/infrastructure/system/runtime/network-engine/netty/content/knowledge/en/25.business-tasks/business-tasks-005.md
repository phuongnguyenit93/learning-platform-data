# Preserving Message Ordering Under Parallel Processing in Netty

## 1. Problem: received in order, but responses arrive scrambled

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, we learn to build asynchronous network clients/servers with Netty, understand `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; while avoiding event-loop blocking and managing `ByteBuf`, reference counting, and backpressure. A practical problem emerges when offloading heavy business work to a worker pool: **messages are received in order, yet parallel execution can finish in a different order**.

Suppose a client sends three consecutive requests over a single TCP or WebSocket connection:

```text
Receive order:      A       B       C
Processing time:    80 ms   10 ms   25 ms
Completion order:   B       C       A
```

If each worker immediately calls `channel.writeAndFlush(...)` upon completion, the client may observe responses `B, C, A`. For independent lookup operations, this may be acceptable if the protocol supports correlation IDs. However, for protocols requiring **responses in exact request order**, or for interdependent state updates, this is a correctness bug.

Business task example: a client sends `setLimit(100)` followed by `increaseLimit(20)`. If both commands modify the same record in parallel and commit in reverse order, wrong results occur **even if the server reorders the responses before sending**. Thus, you must distinguish receive order, execution order, commit order, and emission order.

Lesson objectives:

- Understand the ordering guarantees of TCP, `EventLoop`, and `ChannelPipeline`, as well as what they **do not** guarantee.
- Distinguish sequential processing per connection/business key from parallel processing with ordered output emission.
- Design sequence numbering, bounded result buffers, timeouts, and backpressure.
- Safely manage `ByteBuf` lifecycles when handing off tasks to worker threads.
- Test out-of-order worker completion with `EmbeddedChannel` without relying on `Thread.sleep()`.

## 2. What kinds of "order" exist?

| Order type | Example | Who must guarantee it? |
| --- | --- | --- |
| **Byte order on a TCP stream** | Bytes of A precede bytes of B | TCP guarantees delivered byte order; codec defines message boundaries |
| **Inbound message order** | Decoder emits A, B, C | Same Channel's pipeline under sequential EventLoop model and correct codec |
| **Execution start order** | Workers pick up A then B | Dispatch mechanism; does not determine completion time |
| **Compute completion order** | B finishes before A | No guarantee when tasks run in parallel |
| **Side-effect/commit order** | Database writes A then B | Transactions, serial executors, key partitioning, or business protocol |
| **Outbound response order** | Client receives responses A, B, C | Outbound coordinator and outbound pipeline |
| **Cross-connection order** | Two clients update one account | Shared coordination per entity/key; a single EventLoop does not solve this |

**TCP is an ordered byte stream**, carrying no "message A" boundaries. When using a length-field protocol, HTTP, or WebSocket, decoders must reconstruct messages properly. Even after A/B/C are decoded in order, business code can scramble ordering if dispatched to a thread pool.

Simple example:

```java
// Illustrative idea; do not arbitrarily call write directly from workers.
workerPool.execute(() -> {
    Result result = calculate(request);
    channel.writeAndFlush(encode(result));
});
```

Worker B can reach `writeAndFlush` before worker A. Netty processes writes in the order they enter the pipeline, **with no way to infer original request order from independent tasks**.

## 3. What does EventLoop guarantee?

Normally, a `Channel` is bound to one `EventLoop`. I/O callbacks and non-offloaded handlers execute sequentially on that Channel's executor. In a standard inbound pipeline, when Netty decodes A then B, handlers receive callbacks for A before B.

This yields three benefits:

1. Channel-scoped state (such as `nextSequence`, counters, or result maps) can be mutated on the EventLoop without locks across callbacks on the same executor.
2. Writes **issued in a single order on the EventLoop** enter the outbound pipeline in a deterministic order.
3. Once workers complete, callbacks can return to `ctx.executor().execute(...)` to merge results in order in one place.

However, understand the limits:

- Having one `Channel` does not mean all application work runs on the EventLoop. `CompletableFuture`, thread pools, broker callbacks, or database callbacks may execute on other threads.
- Tasks submitted to the EventLoop by different workers run in **submission/scheduling order**, not original request ID order.
- Two different `Channel`s may sit on different EventLoops; cross-Channel order is not automatically preserved.
- When attaching an `EventExecutorGroup` to a handler, verify which executor actually runs callbacks and asynchronous handoffs. Never assume an arbitrary worker pool preserves completion order.
- In HTTP/2, each stream has its own order; do not assume messages across streams share a single global order. In UDP, datagrams can be lost or arrive out of order directly from the network.

Therefore, the right solution depends on **the ordering scope promised by the protocol**: per connection, per session, per stream, per room, per account, or per business entity.

## 4. Three design strategies

### 4.1. Strategy A: completely sequential processing on EventLoop

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, TextWebSocketFrame frame) {
    String request = frame.text();
    String response = fastNonBlockingLogic(request);
    ctx.writeAndFlush(new TextWebSocketFrame(response));
}
```

This is the simplest option when logic is **fast and non-blocking**: there are no parallel workers to scramble ordering. Never call blocking JDBC, synchronous HTTP clients, sleep, disk I/O, or long CPU tasks inside this callback; those block all Channels sharing that EventLoop.

### 4.2. Strategy B: sequential per key or per connection on workers

If A and B mutate the same entity, route all tasks for the same business key into a **sequential processing queue** while executing different keys in parallel. For example:

```text
Key customer-17: A1 → A2 → A3 (sequential)
Key customer-42: B1 → B2 → B3 (sequential)

Two different key queues run in parallel.
```

The crucial point is that **only one task per key commits** at any given time. This can be implemented with actors, consistent key partitioning, one sequential executor per partition, or proper transactions/locking. Do not spawn unbounded threads/executors per connection or entity.

When tasks have order-dependent side effects, this is usually much safer than merely reordering responses.

### 4.3. Strategy C: parallel computation, ordered response emission

If each request is **independent computation without mutating shared state** (e.g., image conversion, parsing, independent search), workers can compute in parallel and buffer completed results until their turn to emit.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Channel EventLoop
    participant W as Worker pool
    C->>E: Request A
    C->>E: Request B
    C->>E: Request C
    E->>W: Task A (seq=1)
    E->>W: Task B (seq=2)
    E->>W: Task C (seq=3)
    W-->>E: Result B (seq=2)
    Note over E: Hold B waiting for seq=1
    W-->>E: Result C (seq=3)
    Note over E: Hold C waiting for seq=1
    W-->>E: Result A (seq=1)
    E-->>C: Response A
    E-->>C: Response B
    E-->>C: Response C
```

Core idea: **assign sequence on receive, execute in parallel, commit output sequentially**.

| Approach | Preserves response order? | Preserves side-effect order? | Trade-offs |
| --- | --- | --- | --- |
| Sequential processing | Yes | Yes, within the chosen pipeline scope | Throughput per flow is limited |
| Parallel then write immediately | No | No | Low latency for independent results; requires out-of-order protocol |
| Parallel + reorder buffer | Yes | **No**, if tasks commit side effects directly | Extra state, potential head-of-line blocking |
| Parallel compute + sequential commit | Possibly | Yes within commit coordinator scope | Commit step can become a bottleneck |

## 5. What invariants must a sequence coordinator maintain?

Design a reorderer **per Channel**:

```text
nextAssigned = 1    // Sequence assigned to each new request
nextToWrite = 1     // Next sequence allowed to emit response

Worker result(seq=3):  ready[3] = result3
Worker result(seq=2):  ready[2] = result2
Do not emit yet because seq=1 is missing.

Worker result(seq=1):  ready[1] = result1
Emit 1, then 2, then 3; advance nextToWrite to 4.
```

Invariants to uphold:

1. **Every accepted request has exactly one sequence** assigned in inbound order.
2. **Every sequence has exactly one outcome** (success, failure, or timeout). Late results must never write a second response.
3. **Only the EventLoop owns state**: result map, counters, deadlines, and outbound decisions.
4. **Only emit when sequence equals `nextToWrite`**; advance the cursor afterward.
5. **Accepted requests not yet emitted must be bounded**.
6. **Buffered result storage must be byte-bounded**, not just message-count-bounded.
7. **Never wait indefinitely on a sequence gap**: stalled tasks need timeouts/cancellation or a session-close policy.

Illustrative configuration:

```text
MAX_IN_FLIGHT_PER_CHANNEL = 32
RESUME_READ_AT           = 16
MAX_REQUEST_BYTES        = 8 KiB
MAX_REPLY_BYTES          = 8 KiB
MAX_READY_BYTES          = 256 KiB
MAX_WRITE_BATCH          = 16 responses
TASK_DEADLINE            = 3 seconds (example)
```

These are lesson examples; tune them based on real payloads, p99 latency, memory budgets, and connection counts. Even with per-channel quotas, enforce a node-wide limit and bounded worker executor queues.

## 6. Implementation example: parallel processing with ordered responses

The following code uses **Netty 4.1** and Java `CompletableFuture`. Each `OrderedReplyHandler` belongs to **one Channel**. Each text request is numbered inside the inbound callback, then computed on a worker pool. Workers only hand results back to the EventLoop; EventLoop code reconciles sequences, bounds buffered results, and writes responses in order.

To keep the example self-contained, the business task uppercases text. When replacing with real logic, parallelize only independent tasks with no order-dependent side effects; worker code **must not touch auto-released inbound buffers directly**.

### 6.1. Handler with reorder buffer, timeouts, and backpressure

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class OrderedReplyHandler
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {

    private static final int MAX_INPUT_BYTES = 8 * 1024;
    private static final int MAX_REPLY_BYTES = 8 * 1024;
    private static final long MAX_READY_BYTES = 256L * 1024;
    private static final int MAX_IN_FLIGHT = 32;
    private static final int RESUME_AT = 16;
    private static final int MAX_WRITE_BATCH = 16;
    private static final int TASK_TIMEOUT_SECONDS = 3;

    private final Executor workerPool;

    // All state below is accessed only on the Channel's EventLoop.
    private final Map<Long, CompletableFuture<String>> running =
            new HashMap<>();
    private final Map<Long, ScheduledFuture<?>> deadlines =
            new HashMap<>();
    private final TreeMap<Long, byte[]> ready = new TreeMap<>();

    private ChannelHandlerContext ctx;
    private long nextAssigned = 1;
    private long nextToWrite = 1;
    private long readyBytes;
    private int inFlight;
    private boolean readPaused;
    private boolean drainScheduled;
    private boolean stopped;

    public OrderedReplyHandler(Executor workerPool) {
        this.workerPool = workerPool;
    }

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        this.ctx = ctx;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {

        if (stopped || !ctx.channel().isActive()) {
            return;
        }
        if (frame.content().readableBytes() > MAX_INPUT_BYTES
                || inFlight >= MAX_IN_FLIGHT) {
            // Protocol/quota violation: close session or replay per policy.
            stopAndClose();
            return;
        }

        // Copy payload into String while inbound frame is still valid.
        // SimpleChannelInboundHandler auto-releases frame after callback.
        String request = frame.text();
        long sequence = nextAssigned++;
        inFlight++;

        CompletableFuture<String> work;
        try {
            work = CompletableFuture.supplyAsync(
                    () -> calculateIndependent(request), workerPool);
        } catch (RejectedExecutionException overloaded) {
            // Worker pool must also have bounded queue and overload policy.
            stopAndClose();
            return;
        }

        running.put(sequence, work);
        try {
            ScheduledFuture<?> timer = ctx.executor().schedule(
                    () -> settle(sequence, null, new TimeoutException()),
                    TASK_TIMEOUT_SECONDS, TimeUnit.SECONDS);
            deadlines.put(sequence, timer);
        } catch (RejectedExecutionException shuttingDown) {
            stopAndClose();
            return;
        }

        // whenComplete may run on any worker thread.
        // Never mutate ready/nextToWrite directly on a worker.
        work.whenComplete((result, failure) -> {
            try {
                ctx.executor().execute(
                        () -> settle(sequence, result, failure));
            } catch (RejectedExecutionException shuttingDown) {
                // EventLoop shutting down; handler cleanup runs in Channel lifecycle.
                // Do not retain any ByteBuf in this callback.
            }
        });

        if (inFlight >= MAX_IN_FLIGHT) {
            pauseReads();
        }
    }

    // Runs on EventLoop, regardless of whether work or timeout finishes first.
    private void settle(long sequence, String result, Throwable failure) {
        if (stopped) {
            return;
        }
        CompletableFuture<String> work = running.remove(sequence);
        if (work == null) {
            return; // Already settled by timeout/completion: discard late result.
        }

        ScheduledFuture<?> timer = deadlines.remove(sequence);
        if (timer != null) {
            timer.cancel(false);
        }
        if (failure instanceof TimeoutException) {
            work.cancel(true); // Best effort; does not guarantee interrupting CPU work.
        }

        String reply = failure == null
                ? "OK|" + sequence + "|" + result
                : "ERROR|" + sequence + "|task_failed";
        byte[] data = reply.getBytes(StandardCharsets.UTF_8);

        if (data.length > MAX_REPLY_BYTES) {
            data = ("ERROR|" + sequence + "|reply_too_large")
                    .getBytes(StandardCharsets.UTF_8);
        }
        if (readyBytes + data.length > MAX_READY_BYTES) {
            stopAndClose();
            return;
        }

        ready.put(sequence, data);
        readyBytes += data.length;
        scheduleDrain();
    }

    private static String calculateIndependent(String request) {
        // Illustrates business logic without order-dependent side effects.
        // Replace with independent CPU work; never run blocking I/O on EventLoop.
        return request.toUpperCase(Locale.ROOT);
    }

    // Schedule at most one drain task on the EventLoop at a time.
    private void scheduleDrain() {
        if (stopped || drainScheduled || ctx == null
                || !ctx.channel().isActive()
                || !ctx.channel().isWritable()
                || !ready.containsKey(nextToWrite)) {
            return;
        }

        drainScheduled = true;
        try {
            ctx.executor().execute(() -> {
                drainScheduled = false;
                drainOrdered();
            });
        } catch (RejectedExecutionException shuttingDown) {
            drainScheduled = false;
            stopAndClose();
        }
    }

    private void drainOrdered() {
        if (stopped || !ctx.channel().isActive()) {
            return;
        }

        int written = 0;
        while (written < MAX_WRITE_BATCH
                && ctx.channel().isWritable()) {
            byte[] data = ready.remove(nextToWrite);
            if (data == null) {
                break; // Still missing this sequence; wait for worker/timeout.
            }

            readyBytes -= data.length;
            nextToWrite++;
            inFlight--;

            // Transfer frame ownership to Netty outbound pipeline.
            ctx.write(new TextWebSocketFrame(Unpooled.wrappedBuffer(data)))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            written++;
        }
        if (written > 0) {
            ctx.flush(); // Flush batch, avoid flushing per response.
        }

        resumeReadsIfPossible();
        scheduleDrain(); // If contiguous responses remain, handle on next turn.
    }

    private void pauseReads() {
        if (!readPaused) {
            readPaused = true;
            ctx.channel().config().setAutoRead(false);
        }
    }

    private void resumeReadsIfPossible() {
        if (readPaused && !stopped
                && inFlight <= RESUME_AT
                && ctx.channel().isActive()
                && ctx.channel().isWritable()) {
            readPaused = false;
            ctx.channel().config().setAutoRead(true);
        }
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        if (!ctx.channel().isWritable()) {
            pauseReads();
        } else {
            scheduleDrain();
            resumeReadsIfPossible();
        }
        ctx.fireChannelWritabilityChanged();
    }

    private void stop() {
        if (stopped) {
            return;
        }
        stopped = true;
        for (ScheduledFuture<?> timer : deadlines.values()) {
            timer.cancel(false);
        }
        deadlines.clear();
        for (CompletableFuture<String> work : running.values()) {
            work.cancel(true); // Discard result; running task may continue.
        }
        running.clear();
        ready.clear(); // Holds only byte[] owned by handler.
        readyBytes = 0;
        inFlight = 0;
    }

    private void stopAndClose() {
        stop();
        if (ctx != null) {
            ctx.close();
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        stop();
        super.channelInactive(ctx);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx)
            throws Exception {
        stop();
        super.handlerRemoved(ctx);
    }
}
```

In this example, each request occupies an `inFlight` slot until **its response is emitted in exact order**, rather than releasing the slot as soon as the worker finishes. This prevents the scenario where A hangs while B/C/D/... keep finishing and grow the reorder buffer unboundedly.

**Overload policy:** the example closes the Channel if a frame exceeds limits, the worker pool rejects, or additional results cannot be buffered. In applications requiring delivery guarantees, replace that choice with stopping demand, returning appropriate error codes, and/or replaying from durable storage. Closing the Channel does not guarantee business messages were processed.

### 6.2. Creating a bounded worker pool

Never use an executor with an unbounded queue for tens of thousands of Channels. Example shared pool created at application startup:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
        4, 4,
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(256),
        new ThreadPoolExecutor.AbortPolicy());

// Each Channel creates new OrderedReplyHandler(businessPool).
// Shut down pool controllably on server shutdown.
```

Two quota layers complement each other:

- `MAX_IN_FLIGHT` bounds pending work on **a single Channel**.
- The worker pool and bounded queue limit running/queued tasks for **the entire process**.

Do not push millions of `eventLoop.execute(...)` tasks from upstream and check quotas only inside the callback, because the EventLoop task queue swells before admission is checked. For producers outside the EventLoop, apply credits or a bounded mailbox right at the submission boundary.

### 6.3. WebSocket pipeline ordering

A WSS server can use this layout:

```java
channel.pipeline()
       .addLast("tls", sslContext.newHandler(channel.alloc()))
       .addLast("http", new HttpServerCodec())
       .addLast("httpAggregator", new HttpObjectAggregator(65536))
       .addLast("websocket", new WebSocketServerProtocolHandler("/ws"))
       .addLast("frameAggregator", new WebSocketFrameAggregator(8192))
       .addLast("orderedReply", new OrderedReplyHandler(businessPool));
```

The snippet above illustrates pipeline setup inside an initializer; `sslContext`, `channel`, `businessPool`, and corresponding handler imports must be declared in your program. `WebSocketFrameAggregator` combines fragmented frames into complete messages within size limits. Without it, a message may arrive split into an initial `TextWebSocketFrame` and `ContinuationWebSocketFrame`s; a handler accepting only Text frames will **fail to process the full message**.

Emit WebSocket responses only after the HTTP Upgrade handshake succeeds. For custom TCP protocols, replace WebSocket codecs with a decoder defining message boundaries (such as length-field framing) and use the matching response type.

## 7. Why return to the EventLoop to merge results?

A parallel task can finish on any worker thread. If workers mutate `TreeMap`, `nextToWrite`, or `inFlight` directly, race conditions can drop results, emit duplicates, or emit out of order.

In the pattern above:

```text
Worker thread:
  compute(request)
  -> whenComplete(...)
  -> ctx.executor().execute(onCompletion)

EventLoop:
  onCompletion
  -> verify sequence is still valid
  -> insert result into ready
  -> drain contiguous responses starting at nextToWrite
```

Calling `ctx.executor().execute(...)` does not itself preserve order **across completions**. It simply serializes all mutations to a Channel's state onto one sequential executor. The `sequence == nextToWrite` check and the `ready` map are what restore request order.

**Note on Java memory visibility:** submitting tasks to an executor safely hands off result data between workers and the EventLoop under the executor's memory-visibility contract. Do not turn the handler's `HashMap` into a shared structure accessed by all threads; maintaining a single clear owner makes correctness far easier to prove.

## 8. Head-of-line blocking and bounding the reorder buffer

When A takes 10 seconds while B/C finish in 10 ms, a protocol requiring in-order responses must wait for A before sending B and C. This is **application-layer head-of-line blocking**.

```text
t = 0 ms      A, B, C received and dispatched.
t = 10 ms     B completes → ready[2].
t = 20 ms     C completes → ready[3].
t = 3,000 ms  A times out → ready[1] = ERROR.
t ≈ 3,000 ms  Emit ERROR(A), then B, then C.
```

Without a deadline, A can pin B/C in the buffer indefinitely. If requests keep arriving after B/C finish without an in-flight limit, memory grows with incoming traffic.

Combined safeguards:

| Safeguard | What it solves |
| --- | --- |
| `MAX_IN_FLIGHT` | Bounds accepted requests whose responses have not been emitted |
| `MAX_READY_BYTES` | Bounds memory of completed responses waiting on earlier sequences |
| `TASK_TIMEOUT` | Replaces hanging tasks with a terminal outcome or closes session per policy |
| `MAX_WRITE_BATCH` | Preserves EventLoop fairness across multiple Channels |
| `Channel.isWritable()` | Stops pushing results when outbound transport is under pressure |
| `AUTO_READ=false` | Slows inbound socket reads when too many results await emission |
| Bounded worker pool | Prevents process-wide task queue from growing unboundedly |

**A timeout does not mean side effects were cancelled.** `CompletableFuture.cancel(true)` does not guarantee interrupting a running supplier. Timeout-to-error works best for **side-effect-free** work, or work with cancellation tokens and explicit idempotency/transaction guarantees.

If protocol requirements permit out-of-order replies, sending correlation IDs/sequences and letting the client reassemble removes server-side head-of-line blocking. However, that is a **protocol contract change**; do not apply it unilaterally when clients expect ordered responses.

## 9. Response order and database update order are two different problems

Suppose a client sends:

```text
seq=10: setBalance(100)
seq=11: withdraw(30)
```

If two workers update the same record in parallel, this can happen:

1. Worker 11 reads the old balance and subtracts 30.
2. Worker 10 overwrites the balance to 100 afterward.
3. The server reorders output `response10` before `response11`.

The client sees responses "in order," yet the final balance is wrong or inconsistent. **A reorder buffer only controls response emission order; it does not coordinate transactions.**

Proper solutions depend on the data model:

- **Serial executor per entity key:** all commands touching the same account go through one actor/partition and commit sequentially; different accounts run in parallel.
- **Transactions and optimistic concurrency:** attach versions, check expected version, apply retry/conflict policies, prevent lost updates.
- **Parallel compute, sequential commit:** independent CPU work runs in parallel, then state changes are applied by one sequence-ordered coordinator. Never let workers commit directly before the coordinator.
- **Event sourcing:** append events to an ordered log per aggregate/partition; consumers process by offset with idempotency guarantees.

Example key-based routing layout:

```mermaid
flowchart TD
    I["Inbound commands"] --> K{"Business key?"}
    K -->|account-1| P1["Partition / Actor 1<br/>sequential processing"]
    K -->|account-2| P2["Partition / Actor 2<br/>sequential processing"]
    K -->|account-3| P3["Partition / Actor 3<br/>sequential processing"]
    P1 --> DB["State / transactional store"]
    P2 --> DB
    P3 --> DB
```

Routing by key alone is insufficient if multiple processes write to the same object without consistent coordination/transactions. Establish **one authoritative commit ordering point** or storage-level concurrency control.

## 10. Preserving order across reconnects and multiple Channels

Sequence numbers `1, 2, 3...` in the example handler are valid only within **one Channel's lifetime**. When TCP/WSS reconnects, the new Channel gets a new handler and new counters. If the protocol requires order across reconnects, sequences must live at the session or business-event layer.

Example protocol:

```json
{"session":"s-42","sequence":105,"command":"increase","amount":20}
```

Server acknowledgment:

```json
{"session":"s-42","sequence":105,"status":"committed"}
```

Edge cases to design for:

- **Duplicates:** client retries the same sequence due to lost ACK; server must not execute side effects twice if already committed.
- **Gaps:** received seq=107 without 106; server must wait within bounds, request retransmission, or reject per protocol.
- **Reconnect:** client reports last acknowledged offset/sequence; server recovers from durable state.
- **Multiple devices/connections:** define whether there is one shared order or independent per-stream orders.
- **Cross-node failover:** critical sequences and commit outcomes must live in recoverable storage, not only in an old EventLoop's memory.

Never use client machine timestamps as an absolute ordering key: clocks skew, can be altered, and cannot break ties between simultaneous events. Use sequences/offsets issued by an authoritative coordinator or log when total order is needed.

## 11. Outbound ordering with multiple producers

Even when a request-response handler reorders properly, a system may have **notification producers**, heartbeats, schedulers, or admin commands concurrently calling `channel.writeAndFlush()`. If these sources do not share the same coordinator, the ordering between responses and notifications is not governed by the request counter.

Example:

```text
Request response stream : response(seq=1), response(seq=2)
Notification stream     : notification(state=updated)

If the notification goes straight to the Channel from another callback,
the client may receive it interleaved between two responses.
```

If the contract only requires same-type responses to follow sequence order, interleaving notifications may be fine. If **a single total order** across all outbound messages is required, every producer must feed messages into **one outbound sequencer** or shared ordered log, with admission quotas and a flush policy.

Merely "calling `writeAndFlush()` from the EventLoop" is not enough to determine order across independent sources if they submit tasks to the EventLoop without a designed happens-before relationship.

## 12. ByteBuf management and reference counting under parallel processing

`TextWebSocketFrame`, `BinaryWebSocketFrame`, and other `WebSocketFrame` subclasses hold reference-counted `ByteBuf`s. `SimpleChannelInboundHandler` by default **auto-releases the processed message** after `channelRead0()` returns.

**Simplest approach:** extract data into an independent object before dispatching:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, TextWebSocketFrame frame) {

    String command = frame.text(); // Independent of original ByteBuf.
    workerPool.execute(() -> {
        String result = calculate(command);
        ctx.executor().execute(() -> publish(result));
    });

    // Inbound frame is auto-released by SimpleChannelInboundHandler.
}
```

`calculate` and `publish` illustrate application-defined business APIs; production code must handle overload, shutdown, and sequencing as shown earlier.

**If you truly must retain the frame/buffer across callbacks:**

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, BinaryWebSocketFrame frame) {

    frame.retain(); // Separate reference for async task.
    try {
        workerPool.execute(() -> {
            try {
                consumeBytes(frame.content());
            } finally {
                frame.release(); // Release task's reference.
            }
        });
    } catch (RejectedExecutionException rejected) {
        frame.release(); // Task did not take ownership.
        throw rejected;
    }

    // Superclass still auto-releases initial inbound reference.
}
```

With the second approach, the worker must know exact ownership; `ByteBuf`'s lack of thread safety for concurrent writes must also be respected. If a task can be cancelled before running, reference cleanup cannot rely solely on `finally` inside the task: a cancellation hook must ensure exactly-once release. For large payloads, `retain()` can pin underlying memory for a long time; consider copying needed regions or using bounded streaming/chunking.

**Do not do this:**

```java
// WRONG inside SimpleChannelInboundHandler.channelRead0:
workerPool.execute(() -> parse(frame.content()));
// Callback may return and auto-release frame before worker reads it.
```

After passing an outbound frame to `ctx.write(...)`, frame ownership transfers to the pipeline; do not call `release()` again in the listener. If frames sit waiting in an application queue, release them on timeout/close/cancellation before handoff.

## 13. Testing ordering with EmbeddedChannel without sleep

The most valuable test scenario is **explicitly controlling worker completion order**. Use a manual executor collecting tasks in a deque; the test can run the second task before the first deterministically.

### 13.1. Progress-controlled executor

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.concurrent.Executor;

final class ManualExecutor implements Executor {
    private final Deque<Runnable> pending = new ArrayDeque<>();

    @Override
    public void execute(Runnable task) {
        pending.addLast(task);
    }

    void runFirst() {
        pending.removeFirst().run();
    }

    void runLast() {
        pending.removeLast().run();
    }

    int pendingTasks() {
        return pending.size();
    }
}
```

### 13.2. Testing result 2 completing before result 1

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class OrderedReplyHandlerTest {

    @Test
    void workerFinishesOutOfOrderButResponsesRemainOrdered() {
        ManualExecutor workers = new ManualExecutor();
        EmbeddedChannel ch =
                new EmbeddedChannel(new OrderedReplyHandler(workers));

        ch.writeInbound(new TextWebSocketFrame("first"));
        ch.writeInbound(new TextWebSocketFrame("second"));
        assertEquals(2, workers.pendingTasks());

        // Worker for second request finishes first.
        workers.runLast();
        ch.runPendingTasks();
        assertNull(ch.readOutbound()); // seq=2 is waiting on seq=1.

        workers.runFirst();
        ch.runPendingTasks();

        TextWebSocketFrame one = ch.readOutbound();
        TextWebSocketFrame two = ch.readOutbound();
        assertNotNull(one);
        assertNotNull(two);
        assertEquals("OK|1|FIRST", one.text());
        assertEquals("OK|2|SECOND", two.text());

        one.release(); // Test owns outbound messages read out.
        two.release();
        ch.finishAndReleaseAll();
    }
}
```

This test verifies **handler ordering logic**, not TCP, WebSocket handshake, or TLS. `EmbeddedChannel` has a built-in event loop and task queue; call `runPendingTasks()` at completion points so scheduled callbacks run. Depending on the Netty version, if chained tasks are scheduled during draining, you may need to drain pending tasks until quiescent. Never use real-time delays hoping "worker 2 finishes faster," as that causes flaky tests.

### 13.3. Mandatory test scenarios

| Scenario | Expected behavior |
| --- | --- |
| A/B/C finish in order | Emit responses A/B/C |
| B/C finish before A | Hold B/C; once A finishes emit A/B/C |
| A times out, B succeeds | Emit error for A then result for B; discard late A result |
| Worker throws error | Produce one error outcome for that sequence, cursor does not stall |
| `MAX_IN_FLIGHT` reached | Pause auto-read; if excess still arrives, follow overload policy |
| Channel becomes unwritable | Stop pushing responses; wait for writable event |
| Channel closes while tasks run | Cancel timers, discard late callbacks, clean up state/buffers |
| Worker pool rejects task | Controlled fail/close; no reference leaks |
| Result exceeds `MAX_REPLY_BYTES` | Do not hold unbounded data; return size-limit error |
| Multiple Channels | Each handler has independent state and sequences |
| Two requests mutate same entity | Test transaction/serial executor separately; response reordering is insufficient |
| Reconnect/duplicate sequence | Test protocol idempotency and replay outside Channel counters |

Another valuable test is using `EmbeddedChannel.advanceTimeBy(...)` or the corresponding virtual clock mechanism **if supported by your Netty version**, running scheduled tasks, and verifying timeout of a stalled sequence. With real sockets, add integration tests for codecs/framing, pipelined requests, WebSocket fragmentation, and backpressure.

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "TCP is ordered so worker pool is ordered" | Scrambled responses | Assign sequences and coordinate completions |
| Calling `writeAndFlush` directly from workers | Write order depends on worker completion | Return to EventLoop, use ordered drain |
| Using `synchronized` around inserting result then writing immediately | Does not solve sequence gaps | Emit only `nextToWrite`, buffer early completions |
| Unbounded map waiting for A | OOM when A is slow/hung | Bound in-flight, bytes, and deadlines |
| Decrementing in-flight as soon as task finishes | Keep accepting unbounded B/C while A is stuck | Hold slot until response is emitted in order |
| Reordering responses only, ignoring DB commits | Side effects reorder / lost updates | Serialize per key or use controlled transactions |
| Sharing one sequencer across all Channels unintentionally | Clients block one another | Scope sequences per contract |
| Assuming `cancel(true)` reliably stops tasks | Late side effects can still occur | Idempotency, transactions, cooperative cancellation |
| Holding `ByteBuf` past callback without `retain` | Use-after-release | Copy data or `retain`/`release` explicitly |
| Failing to clean timers/`ready` on Channel close | Memory leak, late callbacks write to old Channel | Clean up in `channelInactive`/`handlerRemoved` |
| Draining continuously when Channel unwritable | Outbound buffer grows | Combine `isWritable()` with bounded batches |
| Calling blocking `Future.get()` on EventLoop to "wait in order" | Blocks I/O across Channels, deadlock risk | Use callbacks, reorder buffer, timeouts |

## 15. Operational observability and tuning

If a protocol requires strict per-session ordering, measure at least:

| Metric | Meaning |
| --- | --- |
| `business_inflight_per_channel` | Accepted requests not yet emitted |
| `business_reorder_ready_bytes` | Volume of results waiting on missing sequences |
| `business_reorder_gap_age_seconds` | Age of the head-of-line missing sequence |
| `business_task_duration_seconds` | Worker latency, preferably in percentiles |
| `business_task_timeout_total` | Requests failing to complete before deadline |
| `business_worker_rejected_total` | Shared pool/queue overloaded |
| `business_ordered_response_delay_seconds` | Delay waiting on earlier results after task finished |
| `channel_unwritable_duration_seconds` | Outbound pressure slowing ordered drain |
| `event_loop_lag_seconds` | Detect EventLoop blocking/starvation |
| `business_duplicate_or_late_result_total` | Late callbacks dropped after timeout/close |

Separate two sources of slowness: **slow worker execution** and **transport unable to write fast enough**. If results are finished yet cannot emit because `nextToWrite` is missing, inspect gap age and deadlines. If all contiguous results are ready yet the Channel is unwritable, inspect outbound pending bytes and client backpressure.

To avoid overloading monitoring systems, use low-cardinality labels (service, task type, error status) and track connection/request IDs in controlled traces; never turn every sequence number into a Prometheus label.

## 16. Practice exercises

**Exercise 1 — Request/response ordering.** Client sends A/B/C, workers complete C/A/B. Fill in `ready` and `nextToWrite` after each completion. Explain why final responses remain A/B/C.

**Exercise 2 — Sequence gap.** Task seq=1 hangs, seq=2..50 complete. Design per-Channel quotas, timeouts, and overflow policies so data is not retained unboundedly; specify which messages may be replayed.

**Exercise 3 — Side effects.** Two requests `setQuantity(10)` and `decreaseQuantity(3)` arrive on the same session. Sketch two designs: a serial executor per SKU and a transaction/version approach. Prove why response reordering alone is insufficient.

**Exercise 4 — Multiple connections.** Two clients update the same account over two Channels on different EventLoops. Identify where commit order must be decided and define duplicate handling.

**Exercise 5 — Permutation testing.** Using `ManualExecutor` from Section 13, simulate all completion permutations of three requests, plus error/timeout outcomes. Assert invariants: no duplicate emission, no quota violation, and monotonically advancing outbound sequence.

**Exercise 6 — Memory safety.** Replace `String request = frame.text()` with retaining `frame.content()` in the worker. Explain when `retain()` is needed, who calls `release()`, and consequences of cancelling a task before its callback runs.

### Key answer hints

- Exercise 1: `ready` stores C, then A; when A arrives A emits, then waits for B; when B arrives B then C emit.
- Exercise 2: Both in-flight and ready bytes are bounded; task 1 needs timeout or session close; replay uses protocol-acknowledged sequences, not merely Netty write futures.
- Exercise 3: Order-dependent data requires a sequential commit point or concurrency control; stitching responses after commit cannot fix corrupted state.
- Exercise 4: Choose a coordinator/partition by account key or storage transactions; separate EventLoops provide no global order.
- Exercise 5: Verify each message receives exactly one outcome; never send messages ahead of the emission cursor.
- Exercise 6: Keeping borrowed buffers past callback risks use-after-release; `retain` requires matching `release` across success, error, cancellation, and shutdown.

## 17. Conclusion

Netty can preserve **callback execution order on one EventLoop**, but offloading business tasks to a worker pool **decouples completion order from inbound order**. The solution must follow the data's contract: process sequentially per connection or entity when side-effect order matters; for independent computations, execute in parallel and emit responses in sequence using a bounded reorder buffer with deadlines.

A sound design combines **sequences, EventLoop-owned state, error/timeout outcomes, backpressure, memory quotas, `ByteBuf` cleanup, and out-of-order completion tests**. When ordering scope extends beyond one Channel (multiple clients, reconnects, multiple nodes), move sequencing and idempotency into the protocol or an authoritative commit store rather than expecting a thread pool or TCP to supply business order automatically.

### References

- [Netty 4.1 API — EventLoop](https://netty.io/4.1/api/io/netty/channel/EventLoop.html).
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html).
- [Netty 4.1 API — ChannelPipeline](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html).
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html).
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html).
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html).
- [Netty 4.1 API — ReferenceCounted](https://netty.io/4.1/api/io/netty/util/ReferenceCounted.html).
- [Java SE — CompletableFuture](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html).
- [Java SE — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html).
