# Pre-Connect Send Queues and Backlog Limits

## 1. The Problem: Requests Arrive Faster Than Connections Establish

A Netty TCP client is used to send events to another service. During application startup, `Bootstrap.connect(...)` is performing its asynchronous connect, while business threads are already producing requests. If the client receives 5,000 messages/s and establishing the connection takes 3 seconds, the work waiting to be sent can reach **15,000 messages** before a single byte goes out.

Suppose each message carries an 8 KiB payload:

\[
15.000 \times 8\ \text{KiB} \approx 117{,}2\ \text{MiB}
\]

That covers only raw payloads—before counting `byte[]`, queue wrappers, `Promise`s, `ByteBuf`s, metadata, headers, TLS, or copies made in encoders. Without limits, a client can run out of memory **before TCP connect even finishes**.

The same situation also arises when:

- The server accepts slowly or unstable networks prolong connects.
- TCP is connected, yet the **TLS handshake** or **application handshake** hasn't completed.
- The client is retrying with exponential backoff while producers keep emitting data.
- The connection is active, yet the peer reads slowly; outbound buffers still accumulate.
- Many threads call the send API faster than the EventLoop can process.

The topic **"Pre-Connect Send Queues and Backlog Limits"** belongs to the **TCP client** chapter of module **`RUNTIME_NETWORK_ENGINE_NETTY`**. The module aims to build asynchronous network clients/servers with Netty, understanding **EventLoop, Channel, ChannelPipeline, codecs, and TCP/UDP transports**, while practicing **ByteBuf management, reference counting, backpressure, TLS, EmbeddedChannel**, and **never blocking the EventLoop**. This lesson focuses on designing an **admission control + bounded queue + readiness gate** mechanism for TCP clients, tying those Netty principles together.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish data **not yet admitted by the client**, data **awaiting connect**, data **submitted to the outbound pipeline**, and data **acknowledged by the peer at the application layer**.
2. Explain why **`connect()`'s `ChannelFuture`** and `writeFuture` do not inherently provide queue-bounding policies.
3. Design **limits on message count, byte count, single payload size, and wait duration**, even under concurrent producers.
4. Choose among **reject, drop, coalesce, persist, or retry** when a queue fills up, according to business needs.
5. Build a **bounded pre-connect sender** that drains only after connect succeeds, or after TLS/application readiness if the protocol demands it.
6. Combine `Channel.isWritable()`, `WriteBufferWaterMark`, and in-flight limits so backlogs do not pile blindly into Netty's outbound buffer.
7. Manage `ByteBuf` ownership, write failures, close, retries, and shutdown without blocking the EventLoop.
8. Test queue overflow, connect failures, buffer ownership, and real connections with JUnit 5.

## 2. Four Different Places Where Data Can Accumulate

When analyzing a TCP client's memory footprint, separate four layers:

~~~mermaid
flowchart LR
    A["Business producers"] --> B["Admission gate"]
    B --> C["Pre-connect / not-ready queue"]
    C --> D["Netty ChannelOutboundBuffer"]
    D --> E["OS TCP send buffer"]
    E --> F["Network / server"]
    B -. "Reject when full" .-> G["Caller receives backpressure"]
~~~

| Storage Location | Who Controls It? | What State Can Data Be In? |
| --- | --- | --- |
| **Producer / caller** | Business code | Requests not yet accepted by the client |
| **Application queue** | Our bounded sender | Accepted, waiting for connect/TLS/READY/writable |
| **Netty outbound buffer** | `Channel` and outbound handlers | Ownership transferred to Netty, awaiting write/flush |
| **Socket/kernel buffers** | OS TCP stack | Bytes accepted for transmission, not guaranteed processed by peer |

There is also the **EventLoop task queue**. If every `send()` call immediately allocates a `byte[]` and invokes `eventLoop.execute(...)` without prior admission control, millions of Runnables can pile up *before even reaching the bounded queue*. This is a critical trap: **bounding `ArrayDeque` alone fails if the path submitting work onto the EventLoop remains unbounded**.

### Do Not Confuse "Sent" with "Delivered"

A message passes through these milestones:

~~~text
CREATED
  -> ADMITTED            accepted into the client's budget
  -> QUEUED              waiting for connection or writability
  -> SUBMITTED           written into Netty outbound pipeline
  -> LOCAL_WRITE_DONE    writeFuture success
  -> REMOTE_ACKED        peer application acknowledged, if protocol has ACKs
~~~

**`LOCAL_WRITE_DONE` does not mean `REMOTE_ACKED`.** If the client disconnects after write success but before receiving a response, the client cannot know for sure whether the server processed the request. This requires **request IDs**, timeouts, idempotency, or idempotency keys depending on business semantics.

## 3. Should You Call `channel.writeAndFlush` Before Connect Finishes?

Unsafe example:

~~~java
ChannelFuture connecting = bootstrap.connect(host, port);
Channel channel = connecting.channel();

// Design bug: connect outcome hasn't been checked yet.
channel.writeAndFlush(request);
~~~

`connecting.channel()` retrieves the Channel associated with the connect attempt, yet **does not guarantee the Channel is active**. Internal Netty code paths may temporarily buffer or fail writes depending on Channel state and pipeline path; writes can fail with `NotYetConnectedException`, `ClosedChannelException`, or other timing-dependent errors. **Do not rely on internal queueing behavior of a specific Netty version** as a pre-connect send contract.

Simple pattern when no pre-connect queue is needed:

~~~java
ChannelFuture connecting = bootstrap.connect(host, port);

connecting.addListener((ChannelFutureListener) future -> {
    if (!future.isSuccess()) {
        failRequest(future.cause());
        return;
    }
    Channel ch = future.channel();
    ch.writeAndFlush(request)
      .addListener((ChannelFutureListener) written -> {
          if (!written.isSuccess()) {
              failRequest(written.cause());
          }
      });
});
~~~

`failRequest` and `request` above are hypothetical application pieces; if `request` is a `ByteBuf`, define ownership on the connect failure branch to release it properly. This pattern works for **a single request** or when the caller can await `connectFuture`. When hundreds of producers send while connect is pending, **a bounded queue** decouples producers from the Channel's lifecycle.

### Connection Readiness Can Have Multiple Layers

| State | What Can Be Done? | What Is Still Premature? |
| --- | --- | --- |
| `CONNECTING` | Admit requests into bounded queue if policy permits | Sending application messages |
| `TCP_CONNECTED` | Start TLS / application handshake | Sending sensitive data before TLS is verified |
| `TLS_READY` | Data now has a valid TLS channel | Skipping version/capability negotiation if protocol requires it |
| `APP_READY` | Drain valid messages into outbound pipeline | Treating write success as business ACK |
| `CLOSING/CLOSED/FAILED` | Fail or handle unsent data per policy | Continuing to build unbounded backlogs |

In the simple plaintext code example below, `TCP_CONNECTED` doubles as `APP_READY`. With TLS or an application handshake, **do not drain on connect success**; wait for `SslHandler.handshakeFuture()` and the corresponding application negotiation result.

## 4. What Must "Bounded" Constrain?

A sound policy requires more than just `queue.size()`.

### 4.1. Message Count

~~~text
MAX_MESSAGES = 128
~~~

Caps `Pending` / Future object counts and metadata overhead. However, if a single message can be 20 MiB, 128 messages is still far too much.

### 4.2. Total Admitted Bytes

~~~text
MAX_HELD_BYTES = 256 KiB
~~~

This total should encompass:

- Messages still waiting in the pre-connect queue.
- Messages already handed to Netty whose `writeFuture` hasn't settled yet.
- Predictable protocol overhead, such as a 4-byte length prefix.

If you decrement the counter immediately when moving an item into `ChannelOutboundBuffer`, producers can keep pushing new requests and drive total pending bytes past budget. Therefore, in the example, **a slot is released only when local write finishes, is rejected, or is failed during close lifecycle**.

### 4.3. Single Message Size

~~~text
MAX_PAYLOAD_BYTES = 4096
~~~

Validate before copying or allocating. A message several hundred MiB long should never be accepted simply because the queue happens to be empty.

### 4.4. Separate Budget for In-Flight Writes

~~~text
MAX_IN_FLIGHT_BYTES = 64 KiB
~~~

Even if the pre-connect queue holds 256 KiB, the client should not dump all 256 KiB down the Channel at once the instant connect succeeds. An **in-flight cap** paired with `isWritable()` paces the drain rate. Here "in-flight" means **write submitted whose Future has not completed**, not bytes currently on the wire under TCP congestion control.

### 4.5. Deadlines and Message Age

A request admitted while connect begins might sit for tens of seconds across retries. For time-sensitive data like **market quotes, live sensor readings, or user interactions**, stale messages are useless.

Each item should record:

- `acceptedAtNanos`.
- `deadlineNanos` or maximum time-in-queue.
- Message type or priority per contract.
- Completion promise so the caller learns its outcome.

If expired **before submission**, fail/drop it per policy. Once submitted, cancelling a local promise does not pull bytes back out of Netty. Keep send timeouts, response timeouts, and retry rules separate.

### 4.6. System-Wide Bounds

With 1,000 TCP destinations each allowed to retain 256 KiB, request snapshots alone could reach roughly 250 MiB. Therefore, beyond per-Channel/per-destination budgets, maintain a **global budget** or fair-share scheduler at the client service level.

## 5. Calculating Budgets: Useful Bounds, Not an RSS Promise

Suppose the server protocol uses a 4-byte length prefix plus UTF-8 or binary payload:

\[
\text{cost}_i = \text{payloadBytes}_i + 4
\]

\[
\text{heldBytes} = \sum_{i\in\text{accepted, not settled}} \text{cost}_i
\]

The application admits a new message only if:

\[
\begin{aligned}
&\text{payloadBytes} \le \text{MAX\_PAYLOAD}\\
&\text{heldMessages}+1 \le \text{MAX\_MESSAGES}\\
&\text{heldBytes}+\text{cost} \le \text{MAX\_HELD\_BYTES}
\end{aligned}
\]

For instance, with `MAX_HELD_BYTES = 256 KiB` and 4,096-byte payloads, each message consumes **4,100 logical budget bytes**. After admitting 63 messages, **258,300 bytes** are used. The next message needs 4,100 more, totaling **262,400 bytes**, exceeding 262,144 bytes (256 KiB); **it must be rejected**.

**Logical budgets are not real RSS.** Array headers, Futures, `ByteBuf` metadata, allocator pools, thread stacks, and TLS overhead push actual RSS higher. Leave **headroom** and monitor real memory usage rather than setting container memory limits equal to the logical budget.

### Avoid Integer Overflow in Additions

Wrong:

~~~java
if (heldBytes + nextBytes <= maxBytes) {
    // heldBytes + nextBytes can overflow if using int.
}
~~~

Safer for non-negative values:

~~~java
if (nextBytes <= maxBytes - heldBytes) {
    // No addition needed before comparison.
}
~~~

Maintain `heldBytes <= maxBytes` as an invariant and use `long` for byte totals.

## 6. Deciding What to Do When the Queue Is Full

No single policy fits every business domain.

| Policy | Fits When | Risk |
| --- | --- | --- |
| **Reject immediately** | RPC needs crisp latency, producer can retry/backpressure | Callers must handle rejections |
| **Drop newest** | High-rate telemetry where dropping fresh samples is okay | Loses latest information |
| **Drop oldest** | Only latest state matters | Unsuitable for ordered transactions |
| **Coalesce by key** | Account/device state only needs latest value | Must handle ordering and completion of superseded items |
| **Persist off-heap/disk** | Critical events needing durability | Costs disk/I/O; requires durability, replay, and idempotency |
| **Block caller off EventLoop** | Controlled batch jobs | Can stall thread pools or deadlock |
| **Push backpressure upstream** | Reactive/streaming protocols with demand | Requires end-to-end demand signaling |

Business RPCs typically **reject fast** when budgets fill up; producers receive `QueueFullException` (or a failed Future) and apply retries/circuit breakers. For "current temperature of sensor X", coalescing by sensor ID beats retaining 100 obsolete updates.

**Never block the EventLoop waiting for queue space** using `wait()`, `Thread.sleep()`, `BlockingQueue.put()`, `Future.get()`, or spin loops.

## 7. State Machine of a Bounded Pre-Connect Sender

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> CONNECTING: start()
    CONNECTING --> CONNECTED: connectFuture success
    CONNECTING --> FAILED: connectFuture failure / cancel
    CONNECTED --> READY: TCP-only protocol
    CONNECTED --> HANDSHAKING: TLS / application negotiation
    HANDSHAKING --> READY: handshake success
    HANDSHAKING --> FAILED: reject / timeout / close
    READY --> STOPPED: stop() / unexpected close
    FAILED --> STOPPED: fail queued and in-flight
    CONNECTING --> STOPPED: stop()
    NEW --> STOPPED: stop()
~~~

Controller rules:

1. **Admission before allocation/copy**: callers are admitted or rejected before copying bytes.
2. **Admission before EventLoop scheduling**: never let the Runnable queue breach the budget.
3. Each Channel accepts outbound application data only in state **READY**.
4. **FIFO** per queue for messages of equal priority.
5. When `!channel.isWritable()` or the in-flight budget is full, **pause draining**.
6. When write completion frees budget or `channelWritabilityChanged` fires, **resume draining**.
7. Connect failure, stop, or unexpected close must **settle all unfinished Futures** and drain/clear the queue.
8. Submitted messages must never be automatically resent on reconnect without an idempotency contract.

### Distinguishing Admission Future vs. Write Future

An API can return two kinds of outcomes:

~~~text
tryEnqueue(message) -> admission accepted/rejected
send(message)       -> Future completing when local write succeeds/fails
~~~

In the following implementation, `send(byte[])` **immediately returns a `CompletableFuture<Void>`**:

- If over budget, the Future fails immediately.
- If admitted, the Future remains pending while awaiting connect.
- When local write succeeds, the Future completes normally.
- When connect fails, the channel closes, or write fails, the Future fails.

Because `CompletableFuture` runs callbacks synchronously when attached without an `*Async` suffix (`thenApply`, `whenComplete`), **never run heavy work inside Future completion callbacks** on the EventLoop. Use `whenCompleteAsync(..., applicationExecutor)` for non-trivial work.

## 8. Thread-Safe Flow From Producer to EventLoop

A subtle bug:

~~~java
void send(byte[] payload) {
    // Wrong: clones and allocates Runnables unbounded before admission.
    byte[] copy = payload.clone();
    eventLoop.execute(() -> {
        if (pending.size() < 128) {
            pending.add(copy);
        }
    });
}
~~~

Even though `pending` holds at most 128 items, before the EventLoop catches up, hundreds of thousands of Runnables and `byte[]` copies can pile up. Instead:

1. Reserve budget on the **thread calling `send()`**, before copying.
2. Copy to ensure callers cannot mutate the payload after sending.
3. Schedule a task onto the EventLoop **only after reservation succeeds**.
4. If `eventLoop.execute(...)` rejects due to shutdown, release the reservation and fail the Future.
5. When an item settles, release the budget **exactly once**.

A short lock guarding **the two admission counters** makes consistency easy to prove. Socket, queue, draining, and lifecycle logic run on the **EventLoop**; never hold long locks inside handlers. With payloads capped at 4 KiB, copying inside the short critical section is brief; for extreme throughput, consider advanced lock-free admission while maintaining the exact same invariants.

## 9. Hands-On Example: `BoundedPreConnectSender`

This example uses **Netty 4.1.x**, Java 8+, and a simple binary protocol:

~~~text
TCP frame:
  4-byte big-endian length | N payload bytes

MAX_PAYLOAD_BYTES   = 4 KiB
MAX_HELD_MESSAGES   = 128
MAX_HELD_BYTES      = 256 KiB
MAX_IN_FLIGHT_BYTES = 64 KiB

send() before connect   -> bounded queue
connect success         -> READY if no TLS/app handshake needed
READY                   -> drain while writable and within in-flight quota
writeFuture completes   -> release reservation, try draining more
connect failure / close -> fail unsettled requests
~~~

Primary API:

~~~java
sender.start();                           // Initiate connect.
CompletableFuture<Void> sent = sender.send(payload);
sender.onWritabilityChanged();            // Signal from Channel.
sender.markProtocolReady();               // Only after handshake if used.
sender.stop();                            // Reject new input, clean Channel.
~~~

`send(byte[])` does not block waiting for connect. It returns a **failed Future immediately** if over budget or invalidly sized; the Future succeeds when the **local `writeFuture`** reports success. The code chooses FIFO and fail-fast, omitting per-item cancellation and business retries.

### 9.1. `BoundedPreConnectSender.java`

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.EventLoop;

import java.net.SocketAddress;
import java.nio.channels.ClosedChannelException;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;

public final class BoundedPreConnectSender {
    public static final int MAX_PAYLOAD_BYTES = 4096;
    public static final int MAX_MESSAGES = 128;
    public static final int HEADER_BYTES = 4;
    public static final long MAX_HELD_BYTES = 256L * 1024;
    public static final long MAX_IN_FLIGHT_BYTES = 64L * 1024;

    private static final class Pending {
        final byte[] snapshot;
        final int cost;
        final CompletableFuture<Void> result;
        boolean settled;

        Pending(byte[] snapshot, int cost,
                CompletableFuture<Void> result) {
            this.snapshot = snapshot;
            this.cost = cost;
            this.result = result;
        }
    }

    private final Bootstrap bootstrap;
    private final EventLoop controlLoop;
    private final SocketAddress remote;
    private final boolean waitForExternalReady;

    // Collections below are accessed only on controlLoop.
    private final ArrayDeque<Pending> waiting = new ArrayDeque<>();
    private final Set<Pending> inFlight = new HashSet<>();

    // Admission across multiple producer threads uses one short lock.
    private final Object budgetLock = new Object();
    private int heldMessages;
    private long heldBytes;
    private boolean accepting = true;

    // State below is accessed only on controlLoop.
    private boolean started;
    private boolean terminal;
    private boolean ready;
    private boolean externalReadySignal;
    private long inFlightBytes;
    private Throwable terminalCause;
    private ChannelFuture connectFuture;
    private Channel channel;

    public BoundedPreConnectSender(
            Bootstrap bootstrap,
            EventLoop controlLoop,
            SocketAddress remote,
            boolean waitForExternalReady) {
        this.bootstrap = bootstrap;
        this.controlLoop = controlLoop;
        this.remote = remote;
        this.waitForExternalReady = waitForExternalReady;
    }

    // Admission must happen before both copy and execute().
    public CompletableFuture<Void> send(byte[] source) {
        CompletableFuture<Void> outcome = new CompletableFuture<>();
        if (source == null || source.length == 0
                || source.length > MAX_PAYLOAD_BYTES) {
            outcome.completeExceptionally(
                new IllegalArgumentException("Invalid payload size"));
            return outcome;
        }

        int cost = source.length + HEADER_BYTES;
        byte[] snapshot = null;
        Throwable rejection = null;

        synchronized (budgetLock) {
            if (!accepting) {
                rejection = new IllegalStateException(
                    "Sender stopped or failed");
            } else if (heldMessages >= MAX_MESSAGES
                    || cost > MAX_HELD_BYTES - heldBytes) {
                rejection = new RejectedExecutionException(
                    "Bounded outbound queue is full");
            } else {
                heldMessages++;
                heldBytes += cost;
                try {
                    // Snapshot: caller might mutate source after send().
                    snapshot = Arrays.copyOf(source, source.length);
                } catch (RuntimeException | Error failure) {
                    heldMessages--;
                    heldBytes -= cost;
                    throw failure;
                }
            }
        }

        if (rejection != null) {
            outcome.completeExceptionally(rejection);
            return outcome;
        }

        final Pending pending = new Pending(snapshot, cost, outcome);
        try {
            controlLoop.execute(() -> enqueue(pending));
        } catch (RejectedExecutionException rejected) {
            releaseReservation(pending);
            outcome.completeExceptionally(rejected);
        }
        return outcome;
    }

    // Can be called before or after send(); once per lifecycle.
    public void start() {
        controlLoop.execute(() -> {
            if (started || terminal) return;
            started = true;
            try {
                connectFuture = bootstrap.connect(remote);
            } catch (RuntimeException connectError) {
                failAll(connectError);
                return;
            }
            connectFuture.addListener((ChannelFutureListener) future ->
                controlLoop.execute(() -> onConnectResult(future)));
        });
    }

    private void onConnectResult(ChannelFuture future) {
        if (terminal) {
            future.channel().close();
            return;
        }
        if (!future.isSuccess()) {
            failAll(future.cause() != null
                ? future.cause()
                : new IllegalStateException("Connect cancelled"));
            return;
        }

        channel = future.channel();
        channel.closeFuture().addListener(
            (ChannelFutureListener) closed ->
                controlLoop.execute(() ->
                    failAll(new ClosedChannelException())));

        // TCP-only demo: connect success equals application readiness.
        // For TLS/app handshake: open only after the session owner
        // signals auth/handshake success.
        if (!waitForExternalReady || externalReadySignal) {
            ready = true;
            drain();
        }
    }

    public void markProtocolReady() {
        controlLoop.execute(() -> {
            if (terminal) return;
            // Latch signal: TLS callback might dispatch onto
            // controlLoop before connectFuture listener runs.
            externalReadySignal = true;
            if (channel != null && channel.isActive()) {
                ready = true;
                drain();
            }
        });
    }

    // Invoked from Channel's channelWritabilityChanged.
    public void onWritabilityChanged() {
        if (controlLoop.inEventLoop()) {
            drain();
        } else {
            controlLoop.execute(this::drain);
        }
    }

    private void enqueue(Pending pending) {
        if (terminal) {
            settle(pending, terminalCause);
            return;
        }
        waiting.addLast(pending);
        drain();
    }

    private void drain() {
        if (terminal || !ready || channel == null
                || !channel.isActive()) {
            return;
        }
        while (!waiting.isEmpty() && channel.isWritable()) {
            Pending next = waiting.peekFirst();
            if (next.cost > MAX_IN_FLIGHT_BYTES - inFlightBytes) {
                break;
            }
            waiting.removeFirst();
            inFlight.add(next);
            inFlightBytes += next.cost;

            ByteBuf msg = null;
            try {
                // Allocate only when connected/READY and within quota.
                msg = channel.alloc().ioBuffer(next.snapshot.length);
                msg.writeBytes(next.snapshot);
            } catch (RuntimeException allocationFailure) {
                // Before write: this code still owns msg.
                if (msg != null) msg.release();
                failAll(allocationFailure);
                return;
            }

            // writeAndFlush takes ownership of msg. Netty handles
            // release when outbound finishes or fails.
            ChannelFuture write = channel.writeAndFlush(msg);
            write.addListener((ChannelFutureListener) finished ->
                controlLoop.execute(() -> onWriteResult(next, finished)));
        }
    }

    private void onWriteResult(Pending pending, ChannelFuture future) {
        // When stop/close already settled the item, ignore late listener.
        if (!inFlight.remove(pending)) return;
        inFlightBytes -= pending.cost;

        if (future.isSuccess()) {
            settle(pending, null);
            drain();
        } else {
            Throwable error = future.cause() != null
                ? future.cause()
                : new IllegalStateException("Write cancelled");
            settle(pending, error);
            failAll(error);
        }
    }

    private void settle(Pending pending, Throwable failure) {
        if (pending.settled) return;
        pending.settled = true;
        releaseReservation(pending);
        if (failure == null) {
            pending.result.complete(null);
        } else {
            pending.result.completeExceptionally(failure);
        }
    }

    private void releaseReservation(Pending pending) {
        synchronized (budgetLock) {
            heldMessages--;
            heldBytes -= pending.cost;
        }
    }

    private void failAll(Throwable failure) {
        if (terminal) return;
        terminal = true;
        terminalCause = failure;
        ready = false;
        synchronized (budgetLock) {
            accepting = false;
        }

        if (channel != null) {
            channel.close();
        } else if (connectFuture != null) {
            connectFuture.channel().close();
        }
        while (!waiting.isEmpty()) {
            settle(waiting.removeFirst(), failure);
        }
        for (Pending pending : new ArrayList<>(inFlight)) {
            inFlight.remove(pending);
            inFlightBytes -= pending.cost;
            // Fail only app promise; DO NOT release already-written ByteBuf.
            settle(pending, failure);
        }
        // Any Runnable that reserved budget but hasn't enqueued yet
        // will see terminal in enqueue() and settle itself.
    }

    public void stop() {
        synchronized (budgetLock) {
            accepting = false;
        }
        controlLoop.execute(
            () -> failAll(new ClosedChannelException()));
    }
}
~~~

### 9.2. Why Does This Example Successfully Control Accumulation?

- **Admission right at the caller:** reserves bytes and message count before `Arrays.copyOf(...)`; Runnables are never created when the budget is full.
- **Buffers not allocated before connect:** the queue holds bounded `byte[]` snapshots without occupying `ByteBuf` direct memory early.
- **Budget covers both waiting and in-flight:** never releases quota when moving a message out of `ArrayDeque`.
- **Two gates on drain:** Channel must be writable and `inFlightBytes` must have room.
- **EventLoop confinement:** queue, socket, in-flight, and lifecycle state are modified solely on `controlLoop`.
- **Future settled once:** connect failures, Channel closes, or stops fail pending entries; late write listeners never double-release budget.

Netty's `writeAndFlush()` returns a Future, though this illustrative code does not add custom recovery for rare synchronous exceptions when a pipeline is misconfigured. Production code should wrap write errors occurring **before ownership transfer** with explicit cleanup while avoiding double-releasing buffers already handed to Netty.

### 9.3. Scope and Limitations of the Demo

1. Caller `CompletableFuture.cancel()` **does not remove the request from the queue**. Per-item cancellation requires a cancellation API serialized on the EventLoop.
2. `stop()` must execute **before shutting down `EventLoopGroup`**; once the loop stops, no executor remains to clean up state normally. Never call `send` while the group is shutting down.
3. `markProtocolReady()` assumes the caller verified the TLS/app handshake. The latch handles callbacks arriving on `controlLoop` before connect completion, yet the caller must never fire it before the handshake actually succeeds. With `waitForExternalReady = true`, enforce a **handshake deadline** and fail/close on timeout instead of waiting forever.
4. `CompletableFuture.complete(...)` can run **non-async callbacks on the EventLoop**. Move heavy work to `whenCompleteAsync(..., applicationExecutor)`.
5. `ByteBuf`s are allocated from snapshots during drain, so **two payload copies** may briefly coexist. Logical budgets do not guarantee RSS never exceeds that byte count.
6. No **per-item TTL**, multi-connection global budget, coalescing, priority, persistence, or safe retries for non-idempotent requests.
7. Across multiple Channels, define explicit owners for `controlLoop`, `Bootstrap`, `EventLoopGroup`, and shared quotas.

Do not drop this demo straight into production as a battle-tested library; expand tests, audit every exception path, and measure under real workloads.

## 10. Wiring `Bootstrap` and Sending Before Connect

With a length-prefix protocol, the outbound pipeline installs **`LengthFieldPrepender(4)`** to frame payload ByteBufs into TCP frames. Another handler forwards writability events to the sender so draining resumes.

**PreConnectClientDemo.java**

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LengthFieldPrepender;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class PreConnectClientDemo {
    public static void main(String[] args) throws Exception {
        EventLoopGroup group = new NioEventLoopGroup(1);
        BoundedPreConnectSender sender = null;
        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
                .option(ChannelOption.TCP_NODELAY, true)
                .option(ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024));

            // false: plaintext demo, no TLS/app handshake.
            sender = new BoundedPreConnectSender(
                bootstrap, group.next(),
                new InetSocketAddress("127.0.0.1", 9000), false);

            final BoundedPreConnectSender activeSender = sender;
            bootstrap.handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    ch.pipeline().addLast("length",
                        new LengthFieldPrepender(4));
                    ch.pipeline().addLast("writableSignal",
                        new ChannelInboundHandlerAdapter() {
                            @Override
                            public void channelWritabilityChanged(
                                    ChannelHandlerContext ctx) {
                                activeSender.onWritabilityChanged();
                                ctx.fireChannelWritabilityChanged();
                            }

                            @Override
                            public void exceptionCaught(
                                    ChannelHandlerContext ctx,
                                    Throwable cause) {
                                ctx.close();
                            }
                        });
                }
            });

            byte[] ping = "PING".getBytes(StandardCharsets.UTF_8);
            // Intentionally send before start(): bounded admission works.
            CompletableFuture<Void> sent = sender.send(ping);

            sender.start();

            // Main thread may wait; EventLoop must never call get().
            sent.get(10, TimeUnit.SECONDS);
            System.out.println("Local write completed");
            // This is NOT a server ACK or response.
        } finally {
            if (sender != null) {
                sender.stop();
            }
            group.shutdownGracefully().sync();
        }
    }
}
~~~

### Execution Sequence Walkthrough

1. `send(ping)` validates size, reserves budget, and copies four bytes **before any Channel exists**.
2. `send` schedules `enqueue(pending)` onto `controlLoop`.
3. `start()` schedules the connect logic onto the same `controlLoop`.
4. When `bootstrap.connect(...)` finishes, the listener dispatches the outcome back to `controlLoop`.
5. If connect succeeded, the sender sets `ready = true` (since this demo is plaintext).
6. `drain()` dequeues FIFO, allocates a `ByteBuf`, and calls `writeAndFlush`.
7. `LengthFieldPrepender` prepends a 4-byte header; the client sends frame `00 00 00 04 | PING`.
8. `writeFuture` completes; the slot is returned, and `sent` completes with the local write outcome.
9. Main thread stops the sender and shuts down `EventLoopGroup`.

**Never consider `sent.get(...)` permissible on an EventLoop.** It is used only on the main/test thread in this demo. In long-running services, use `sent.whenCompleteAsync(..., applicationExecutor)` or build an end-to-end async API.

### When Using Multiple Connections

Never create a `NioEventLoopGroup` per message. One group can be shared across multiple TCP connections, though **each Channel keeps its own decoders and state**. When instantiating multiple `BoundedPreConnectSender`s, track the combined budget at the service level; per-sender quotas do not create a global cap automatically.

## 11. Small TCP Server to Observe Drained Data

This test server binds `127.0.0.1:9000`, decodes length-prefixed frames, and prints payloads. It performs no authentication and sends no business ACKs, so it is **suited only for learning and local integration tests**.

**PreConnectTestServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.nio.charset.StandardCharsets;

public final class PreConnectTestServer {
    static final class PayloadHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
            // Inbound ByteBuf is auto-released by SimpleChannelInboundHandler.
            String text = msg.toString(StandardCharsets.UTF_8);
            System.out.println("Received: " + text);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Server error: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);
        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline p = ch.pipeline();
                        p.addLast("frame",
                            new LengthFieldBasedFrameDecoder(
                                4 + 4096, 0, 4, 0, 4));
                        p.addLast("payload", new PayloadHandler());
                    }
                });

            Channel listening = server.bind("127.0.0.1", 9000)
                .sync() // Only main thread may wait.
                .channel();
            System.out.println("Listening on localhost:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### Trial Run

Start the server first, then run `PreConnectClientDemo`. Illustrative log:

~~~text
Server: Listening on localhost:9000
Server: Received: PING
Client: Local write completed
~~~

Exact log ordering across two processes is not guaranteed. These lines represent **illustrative expected output, not an observed run**. If the server is not running, `connectFuture` fails and the item's `CompletableFuture<Void>` fails; `sender.stop()` and `EventLoopGroup` still must be cleaned up.

### Limitations of the Demo Server

- No TLS, authentication, rate limiting, or inbound admission control.
- Sends no ACK, so the client cannot verify remote business completion.
- A connection can carry multiple frames, yet the server merely prints payloads without protocol versioning.
- In production, never log confidential payloads or run heavy work on the EventLoop.

## 12. WriteBufferWaterMark Does Not Replace Bounded Admission

Many mistake `ChannelOption.WRITE_BUFFER_WATER_MARK` for a hard cap on bytes a client can write:

~~~java
bootstrap.option(ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024));
~~~

**It is a high/low writability signal**, not a hard cap. When pending bytes tracked by Netty cross the high watermark, the Channel becomes **unwritable**; when pending bytes drop below the low watermark, it becomes writable again. Callers can still keep invoking `writeAndFlush(...)` despite `isWritable == false`, expanding the outbound buffer further.

### Two Complementary Protection Layers

| Layer | Signal | Responsibility |
| --- | --- | --- |
| Application admission | `heldBytes`, `heldMessages` | Reject new messages when total budget is exceeded |
| Drain controller | `inFlightBytes`, `channel.isWritable()` | Avoid flooding outbound when pressure is high |
| Netty outbound accounting | `WriteBufferWaterMark`, `channelWritabilityChanged()` | Reflect Channel's pending write pressure |
| Deadline/slow-client policy | Wait duration, write errors, connection status | Handle prolonged pressure and stalled peers |

Watermarks ignore objects sitting in application queues, while application byte budgets omit Netty's internal overhead. Monitor and tune both together.

### `isWritable()` Can Change Right After Checking

It is a **hint about capacity for more outbound data**, not a promise that future writes will succeed. Clients must still check each write's `ChannelFuture`. When unwritable, stop producers or pause draining—**never sleep/spin waiting**.

### Head-of-Line Blocking and Fairness

Suppose a FIFO queue has a 4 KiB item at its head while only 2 KiB of in-flight budget remains. It waits until 4 KiB becomes available; smaller items behind it do not jump ahead. This is intentional **FIFO head-of-line blocking** to preserve order.

If an application uses multiple priority tiers, you can adopt weighted queues, provided you:

- Preserve ordering among mutually dependent messages.
- Prevent low-priority messages from starving.
- Enforce a shared byte budget across all priorities.
- Define explicitly when reordering is protocol-legal.

## 13. TLS and Application Handshake: Do Not Drain Too Early

TCP connect success does not permit sending application payloads. With TLS, wait for `SslHandler.handshakeFuture()`. With custom protocols, you may also need `HELLO`/`WELCOME`/`READY` exchanges and session authentication.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Bounded queue
    participant C as TCP Channel
    participant T as TLS / App handshake
    P->>Q: send(payload) - reserve slot
    C->>C: connectFuture success
    C->>T: start TLS / app handshake
    Note over Q,C: Queue not drained yet
    T-->>Q: handshake success, markProtocolReady
    Q->>C: writeAndFlush(payload)
    C-->>Q: writeFuture complete, release budget
~~~

**Extending the demo:** instantiate the sender with `waitForExternalReady = true`. After `connectFuture` succeeds, the session owner awaits TLS and/or application handshake completion before calling:

~~~java
sender.markProtocolReady();
~~~

Never call this from `channelActive()` if a mandatory handshake remains. If the handshake fails or times out, the session owner must **close the Channel**, causing the sender to fail the queue. Also enforce a handshake deadline to avoid waiting indefinitely in TCP-connected state without `ProtocolReady`.

### Do Not Mix Control Messages and Application Payloads

HELLO/TLS handshakes must send bytes **before** the application gate opens. If every outbound write were blocked, the client could never finish handshaking. Separate:

- **Control path:** TLS and handshake messages managed by pipeline/session handlers under their own contract.
- **Application path:** business messages routed through the bounded sender after readiness.

If sharing a single queue for both, reserve dedicated budget and priority for control messages to prevent deadlocks.

### TLS Verification

Never equate `TCP_CONNECTED` with `TLS_AUTHENTICATED`. When building a TLS client, configure proper certificate-chain and hostname verification. **Never disable certificate checks** just to make the queue drain sooner.

## 14. What Must Happen to the Queue and Futures When Connect Fails?

`Bootstrap.connect(...)` can fail due to `ConnectException`, connect timeout, DNS errors, or bad configuration. Waiting items must reach a **deterministic outcome**, never hanging indefinitely.

| Event | Pending Queue | In-Flight | Handling |
| --- | --- | --- | --- |
| Connect success, plaintext | Keep FIFO and drain | Starts at 0 | Write only when writable and within budget |
| Connect success, TLS incomplete | Keep bounded | No business writes | Await readiness/timeout |
| Connect failure | Fail all unsent items | Normally empty | Release reservations, no blind retries |
| Connect cancelled | Fail queue | Normally empty | Close Channel if needed, clean up |
| TLS/app handshake failure | Fail queue | No business writes per policy | Close Channel, release budget |
| Write success | Matching item settles locally | Decrement in-flight | Release slot, continue draining |
| Write failure | Fail or fail-all per policy | Possibly present | Close/fail; no auto-resend |
| Unexpected remote close | Fail waiting and pending writes | Possibly present | Clean up; report uncertain outcomes |
| `stop()` | Reject new; fail waiting | Fail pending app futures | Close Channel, clean up after Netty handles |
| EventLoopGroup shutdown | Cannot schedule more | Per cleanup | Stop sender **before** shutting down group |

### Distinguish Unsubmitted vs. Submitted Messages

An item that **never entered the Channel** was definitely never sent by this client over the current Channel. However, an item passed to `writeAndFlush` has an *uncertain* outcome if the connection drops right then. Track metadata:

~~~text
queueState = WAITING       -> not yet submitted outbound
queueState = SUBMITTED     -> handed to Netty
writeFuture = SUCCESS      -> local write finished
businessAck = RECEIVED     -> peer confirmed business processing
~~~

Retry policies should only auto-resend items with proper guarantees:

- **Idempotent operations:** repeating produces acceptable results.
- **Idempotency keys:** server deduplicates using a stable key.
- **Sequence/request IDs:** client correlates ACKs and queries prior status.
- **Transactional/outbox protocols:** durability and exactly-once business effects handled at the application layer.

**TCP does not provide exactly-once application processing.** Any single Future success, failure, or timeout cannot solve duplicate delivery or lost ACKs by itself.

## 15. Retries and Queues: Two Problems to Design Together

If the client retries connects after 200 ms, 400 ms, 800 ms…, producers keep generating requests. Two choices exist:

1. **Fail the entire queue on connect failure** and let callers decide whether to resubmit (the demo's choice).
2. **Retain unsubmitted items** across reconnect attempts, if business semantics allow and budgets/TTLs remain valid.

Option 2 is harder because you must answer:

- Are old messages still valid after several seconds?
- Should queues remain in RAM if the server stays unreachable for 30 minutes?
- Can submitted-but-unACKed messages be safely resent?
- If the endpoint changes IPs, can sequence numbers collide?
- Must ordering per key or partition be preserved?
- On stop, where does durable data go?

### Bounded Retry Policy

A common approach is **exponential backoff + jitter + max attempts/deadline**:

\[
\text{delay}_n =
\min(\text{maxDelay},\ \text{baseDelay}\cdot 2^{n-1})
\]

Then apply jitter so thousands of clients do not retry simultaneously. For example, `baseDelay = 200 ms`, `maxDelay = 5 s`, max 5 attempts. These parameters are illustrative; production chooses based on SLOs and real traffic.

**Never spawn a new connect for every message** when a queue starts filling. Each endpoint needs a single connection state machine coordinating bounded in-flight connect attempts. Prevent retry storms when servers recover.

### TTL for Unsent Items

Suppose each item stores `acceptedAtNanos` and `queueTimeoutNanos`. When an item reaches the head of the queue:

~~~java
if (System.nanoTime() - pending.acceptedAtNanos
        >= queueTimeoutNanos) {
    // Do not submit to Channel.
    // Fail app promise and return reservation.
    expirePending(pending);
    return;
}
~~~

This is pseudocode: `pending` and `expirePending` belong to an extended sender. **Checking TTL only during drain is insufficient** if connect never succeeds; you also need scheduled expiry timers to evict expired items promptly even with zero I/O events.

Never subtract `System.currentTimeMillis` timestamps to measure elapsed time when wall clocks can shift. Use `System.nanoTime()` for elapsed intervals, taking care to stay within valid ranges and never persisting monotonic ticks across restarts.

## 16. Testing Admission and Overflow with JUnit 5

The first test requires no TCP sockets. We create the sender **without calling `start()`**, then submit consecutive max-sized payloads. Because no connect runs, every accepted item sits in the bounded queue.

### 16.1. Testing Pre-Connect Byte Budget Limits

**PreConnectQueueAdmissionTest.java**

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioSocketChannel;
import org.junit.jupiter.api.Test;

import java.net.InetSocketAddress;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.*;

class PreConnectQueueAdmissionTest {
    @Test
    void rejectsWhenByteBudgetWouldBeExceededBeforeConnect() {
        EventLoopGroup group = new NioEventLoopGroup(1);
        BoundedPreConnectSender sender = new BoundedPreConnectSender(
            new Bootstrap().group(group).channel(NioSocketChannel.class),
            group.next(), new InetSocketAddress("127.0.0.1", 9000),
            false);

        List<CompletableFuture<Void>> admitted = new ArrayList<>();
        try {
            // Each item: 4096 payload + 4 length-prefix = 4100 bytes.
            // 63 * 4100 = 258300 <= 262144.
            for (int i = 0; i < 63; i++) {
                CompletableFuture<Void> f = sender.send(new byte[4096]);
                assertFalse(f.isCompletedExceptionally());
                admitted.add(f);
            }

            // 64 * 4100 = 262400 > 262144; reject immediately.
            CompletableFuture<Void> overflow =
                sender.send(new byte[4096]);
            assertTrue(overflow.isCompletedExceptionally());
        } finally {
            sender.stop();
            group.shutdownGracefully().syncUninterruptibly();
        }

        // Since start/connect never ran, all admitted items
        // must fail on stop; no bogus writes occurred.
        for (CompletableFuture<Void> f : admitted) {
            assertTrue(f.isCompletedExceptionally());
        }
    }
}
~~~

**Important note:** Using `new byte[4096]` per call means the test allocates input arrays itself; the sender only bounds the **copies owned by the sender**. Production apps wanting to bound upstream memory too must push backpressure to producers rather than allocating unbounded payloads before sending.

### 16.2. Testing Message Count Limits

Suppose each payload is only 1 byte. The 256 KiB byte cap is barely touched, yet hundreds of thousands of Futures' metadata would overwhelm memory without `MAX_MESSAGES`.

~~~java
@Test
void rejectsByMessageCountEvenWhenPayloadsAreTiny() {
    EventLoopGroup group = new NioEventLoopGroup(1);
    BoundedPreConnectSender sender = new BoundedPreConnectSender(
        new Bootstrap().group(group).channel(NioSocketChannel.class),
        group.next(), new InetSocketAddress("127.0.0.1", 9000),
        false);
    try {
        for (int i = 0; i < BoundedPreConnectSender.MAX_MESSAGES; i++) {
            assertFalse(sender.send(new byte[]{1})
                .isCompletedExceptionally());
        }
        assertTrue(sender.send(new byte[]{1})
            .isCompletedExceptionally());
    } finally {
        sender.stop();
        group.shutdownGracefully().syncUninterruptibly();
    }
}
~~~

This test method belongs **inside the same test class from Section 16.1**, reusing its imports. Calling `start()` is unnecessary since the goal is solely testing admission.

### 16.3. Testing Concurrent Producers

An additional test to write:

1. Use an `ExecutorService` with 8 producer threads.
2. Have each thread call `sender.send(new byte[]{42})` repeatedly.
3. Count Futures admitted before connect; the count must not exceed `MAX_MESSAGES`.
4. Verify rejected Futures completed exceptionally.
5. Call `stop()` and verify remaining pending Futures fail.

This test is especially valuable for catching bugs where **queue size is checked only after scheduling multiple Runnables**. Both counter checks must stay consistent under concurrent callers.

## 17. Real Integration Test: Connect Succeeds Then Backlog Flushes

Only a **TCP integration test** proves `Bootstrap.connect(...)` works over a real socket. The test below binds a Netty server on loopback port 0 (OS picks a free port), receives a PING frame, and checks:

- `sender.send("PING")` is admitted **before `sender.start()`**.
- Once the server listens, `start()` establishes a TCP connection.
- `send`'s `CompletableFuture` succeeds after local write.
- The server actually decodes `PING`, confirmed via `CountDownLatch`.
- `EventLoopGroup`, Channel, and sender are cleaned up at test end.

**PreConnectQueueIntegrationTest.java**

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import org.junit.jupiter.api.Test;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

class PreConnectQueueIntegrationTest {
    @Test
    void queuedPayloadIsWrittenAfterConnectAndReceivedByServer()
            throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);
        EventLoopGroup clientGroup = new NioEventLoopGroup(1);

        CountDownLatch received = new CountDownLatch(1);
        Channel listening = null;
        BoundedPreConnectSender sender = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LengthFieldBasedFrameDecoder(
                                4100, 0, 4, 0, 4));
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<ByteBuf>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        ByteBuf msg) {
                                    String value = msg.toString(
                                        StandardCharsets.UTF_8);
                                    if ("PING".equals(value)) {
                                        received.countDown();
                                    }
                                }
                            });
                    }
                });

            listening = server.bind("127.0.0.1", 0)
                .sync() // Only JUnit test thread waits.
                .channel();

            InetSocketAddress remote =
                (InetSocketAddress) listening.localAddress();

            Bootstrap client = new Bootstrap()
                .group(clientGroup)
                .channel(NioSocketChannel.class);
            sender = new BoundedPreConnectSender(
                client, clientGroup.next(), remote, false);

            final BoundedPreConnectSender boundedSender = sender;
            client.handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    ch.pipeline().addLast(
                        new LengthFieldPrepender(4));
                    ch.pipeline().addLast(
                        new io.netty.channel.ChannelInboundHandlerAdapter() {
                            @Override
                            public void channelWritabilityChanged(
                                    ChannelHandlerContext ctx) {
                                boundedSender.onWritabilityChanged();
                                ctx.fireChannelWritabilityChanged();
                            }
                        });
                }
            });

            CompletableFuture<Void> sent = sender.send(
                "PING".getBytes(StandardCharsets.UTF_8));
            assertFalse(sent.isDone());

            sender.start();
            sent.get(5, TimeUnit.SECONDS);

            // This is the proof the remote decoder saw PING;
            // writeFuture success alone is not enough.
            assertTrue(received.await(5, TimeUnit.SECONDS));
        } finally {
            if (sender != null) sender.stop();
            if (listening != null) {
                listening.close().syncUninterruptibly();
            }
            clientGroup.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### Why Check Both `sent.get(...)` and `received.await(...)`?

- `sent.get(...)` confirms the sender drained and the **local `writeFuture`** succeeded.
- `received.await(...)` proves the server actually received and decoded `PING` in the test.

A production client needing business replies relies on **response frames and request IDs**, rather than a test latch.

### Limitations of the Integration Test

- Requires a working localhost socket/network stack; cannot run using `EmbeddedChannel` alone.
- Does not simulate very slow connects, packet loss, DNS failures, or TLS validation.
- Sends only one message; does not verify queue caps under heavy load.
- Waits on Future and latch on the **JUnit thread**, without blocking Netty's EventLoop.
- Do not extrapolate throughput/p99 from a brief test run.

## 18. EmbeddedChannel: Tests Codecs and Ownership, Not Connect

A small test with **`LengthFieldPrepender`** proves outbound bytes match the wire format. In Netty 4.1, the prepender can emit **two separate outbound ByteBufs**: one for the header and one for the payload.

**PreConnectFramingTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldPrepender;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class PreConnectFramingTest {
    @Test
    void outboundPayloadGetsFourByteLengthPrefix() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldPrepender(4));
        ByteBuf header = null;
        ByteBuf payload = null;
        try {
            channel.writeOutbound(Unpooled.copiedBuffer(
                "PING", StandardCharsets.UTF_8));

            header = channel.readOutbound();
            payload = channel.readOutbound();
            assertNotNull(header);
            assertNotNull(payload);
            assertEquals(4, header.readInt());
            assertEquals("PING",
                payload.toString(StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());
        } finally {
            if (header != null) header.release();
            if (payload != null) payload.release();
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Ownership rule:** The test owns ByteBufs obtained via `readOutbound()` and must release them. `channel.writeOutbound(...)` transfers ownership of the input to the pipeline; never release the input again.

### What Does EmbeddedChannel Not Simulate?

It does not make real TCP connects, nor simulate kernel send buffers, congestion control, DNS, real TLS handshakes, or sustained load. Never conclude "the pre-connect queue is safe on real networks" solely from codec unit tests; run separate integration, load, and soak tests.

### Recommended Test Matrix

| Test | Level | Purpose |
| --- | --- | --- |
| Empty or oversized (> MAX_PAYLOAD) payload | Unit admission | Reject before copy |
| 63 payloads of 4096 bytes; 64th rejected | Unit admission | Byte budget enforced |
| 128 tiny payloads; 129th rejected | Unit admission | Message count cap enforced |
| 8 producer threads sending concurrently | Concurrency unit | Never oversubscribes budget |
| `send()` called before `start()` | Unit + TCP integration | Held pending then drained |
| Connect success | TCP integration | Drains and `writeFuture` succeeds |
| Connect failure | Controlled TCP integration | Fails queue, releases reservations |
| Incomplete TLS handshake | TLS integration | Queue stays bounded, timeout/close works |
| Channel closes before local write completes | Lifecycle test | Fails pending once, zero leaks |
| `isWritable = false` | Controlled transport/load | Drain pauses and resumes cleanly |
| Server receives multiple coalesced frames | Decoder unit/integration | Proper framing; no lost ordering |
| Sender stopped with queued items | Lifecycle unit | Rejects new items, pending Futures fail |
| EventLoop shutdown | Lifecycle test | No retained Runnables or data |
| Retries while queue full | Fault/load test | No runaway memory |
| Slow receiver | Load/soak | Memory/queue/p99 remain controlled |

## 19. Observing Queues in Production

When a TCP client buffers data before connecting, **connect success rate** alone is insufficient. You need visibility into how much data the queue holds, how long items wait, and how local writes complete.

### Suggested Metrics

| Suggested Metric | Type | Question Answered |
| --- | --- | --- |
| `client_preconnect_queued_messages` | Gauge | How many items are not yet submitted? |
| `client_preconnect_queued_bytes` | Gauge | How many bytes sit in the waiting queue? |
| `client_outbound_reserved_messages` | Gauge | How many items are accepted but unsettled? |
| `client_outbound_reserved_bytes` | Gauge | How many logical bytes are waiting + in-flight? |
| `client_outbound_inflight_bytes` | Gauge | How many bytes are submitted with unsettled Futures? |
| `client_outbound_rejected_total{reason}` | Counter | Rejected for byte limit, item limit, or stopped? |
| `client_queue_wait_seconds` | Histogram | How long do items wait from admission to submission? |
| `client_write_completion_seconds` | Histogram | How long from submission to local write completion? |
| `client_tcp_connect_duration_seconds` | Histogram | How long did connect take? |
| `client_connect_failures_total{type}` | Counter | Which connect failure types occurred? |
| `client_channel_writability_changes_total` | Counter | Is the Channel flipping writable/unwritable often? |
| `client_queue_expired_total` | Counter | How many messages expired before sending? |
| `client_channel_closes_total{reason}` | Counter | Closed by remote, timeout, stop, or write error? |

These are **suggested metric names**, not built-in Netty APIs. Implement them with Micrometer, OpenTelemetry Metrics, or your project's metrics stack. Watch **label cardinality**: never put request IDs, unique Channel IDs, or ephemeral ports into time-series labels.

### Graphs to Correlate Together

- Connect latency and connect failure rate.
- Queued messages/bytes over time.
- In-flight bytes and `Channel.isWritable()` / pending outbound bytes.
- Local write completion p95/p99.
- Heap, direct memory, process RSS, and GC pauses.
- Application response timeout / ACK latency.
- Producer request rate and rejection rate.

When connect failures rise alongside backlogs and RSS, distinguish **application queues** holding data from **Netty allocator memory** and **socket memory**. A high `usedDirectMemory()` metric after load does not automatically prove a ByteBuf leak, since pooled allocators retain arenas for reuse.

### Example Incident Walkthrough

~~~text
T0: Client starts connect, queue=0.
T1: Server unresponsive, connect stays pending.
T2: Producers push 500 req/s, queue grows.
T3: Queue hits MAX_HELD_BYTES.
T4: New send() calls are rejected; sender memory stops growing unbounded.
T5: Connect times out; all pending Futures fail.
T6: Caller or supervisor decides retry with backoff.
~~~

If at T4 the queue keeps growing endlessly, admission is likely checked **too late** (e.g., after copying and `eventLoop.execute`), bypassed by another code path, or sitting behind another unbounded external queue.

## 20. Bounding Memory: Do Not Optimize at the Wrong Layer

### PooledByteBufAllocator Does Not Fix Unbounded Queues

Netty provides `PooledByteBufAllocator` to reuse ByteBuf memory. Yet if producers keep generating live messages and a queue retains references to them, pooling **cannot free** memory that is still validly owned.

Likewise, switching from direct to heap ByteBufs does not eliminate unbounded queue growth; it only shifts where memory pressure surfaces.

### ByteBuf Ownership of Unsent Items

If a pre-connect queue stores `ByteBuf`s directly:

~~~text
Caller allocates ByteBuf
       |
       v
Bounded queue takes ownership  <- must be defined at admission
       |
       +-- rejected before transfer -> caller still owns, must release
       |
       +-- accepted but connect fails -> queue must release
       |
       +-- submitted via write -> outbound pipeline owns
~~~

This is why the example uses **`byte[]` copies** instead of accepting ByteBufs directly. Copying decouples caller lifetimes from the queue and avoids retain/release bookkeeping across pre-connect waits. The trade-off is heap/CPU copy overhead. High-throughput workloads can design zero-copy ownership handoffs, provided the contract answers cleanly:

1. Can the caller mutate the buffer after admission?
2. Who releases a rejected item?
3. Who releases an item whose TTL expires or whose connect fails?
4. If a submitted buffer's `writeFuture` fails, must the caller release it again? **No**, if outbound took ownership.
5. Do both the encoder and queue retain extra references?
6. Do derived buffers (`slice`/`duplicate`) need `retain`?

### Never Reset readerIndex to "Resend the Same Buffer" Unsafely

A `ByteBuf` handed to Netty may already be released and its backing slab reused by the pool. Never retain that object for retries and simply call `readerIndex(0)`. To retry, keep **application-owned source data** or create a valid copy while respecting idempotency.

### Direct Limits vs. Indirect Limits

| Budget | Needed To |
| --- | --- |
| Queue bytes | Bound payload memory waiting for connect |
| Queue item count | Bound object/Future overhead |
| In-flight bytes | Smooth out sudden bursts pushed to outbound |
| Channel writability | Adapt to actual write throughput |
| Max frame/payload | Block single oversized requests |
| TTL/deadline | Avoid holding stale messages forever |
| Per-destination/global quota | Prevent per-Channel budgets from multiplying dangerously |
| Process/container memory | Safeguard total memory beyond what the sender owns |

## 21. Anti-Patterns to Avoid

| Anti-pattern | What Can Go Wrong? | Replacement |
| --- | --- | --- |
| Calling `connect()` then `writeAndFlush()` immediately without checking Future | Writes while Channel is inactive or connect already failed | Gate on connect success and protocol readiness |
| Cloning payload before checking budget | Heap spikes even when queue is full | Reserve before copying |
| `eventLoop.execute` before admission | Runnable queue can grow without limit | Admit at producer before scheduling |
| Bounding only message count | A few giant messages still cause OOM | Enforce max payload and total bytes |
| Bounding only byte count | Millions of tiny messages inflate metadata | Enforce max message count |
| Releasing quota right on submit | Netty outbound still holds data while producers push more | Hold quota until local write completes |
| Treating `WriteBufferWaterMark` as a hard cap | Callers can still keep enqueueing | Check `isWritable` and cap app queue/in-flight |
| Draining entire queue at once on connect success | Memory/latency bursts, overloaded peer | Drain per writability and in-flight budget |
| Draining right on TCP connect when TLS isn't finished | Sends data in wrong phase or before auth | Wait for TLS/application readiness |
| Not separating handshake control from app queue | Handshake blocked by app gate | Dedicated control path/budget |
| Blocking EventLoop when queue is full | Latency jumps across all Channels, deadlocks | Fail-fast or async flow control |
| Storing `ByteBuf`s waiting without clear ownership | Leaks / double releases | Snapshot copies or explicit ownership contract |
| Releasing ByteBuf right after `writeAndFlush` | Double release / use-after-release | Outbound assumes ownership |
| Retrying every message on disconnect | Duplicate business execution | Request IDs/idempotency/ACKs |
| Spawning parallel connect attempts as backlog grows | Connection storms, extra resource drain | Single connection state machine per endpoint |
| Stopping without failing pending futures | Callers wait forever | Fail-all / terminal cleanup |
| Shutting down group before stopping sender | Cleanup tasks rejected | Stop and drain/fail state before shutdown |
| Calling `CompletableFuture.get()` on EventLoop | Blocks event loop, deadlocks | `whenCompleteAsync` or lightweight callbacks |
| Measuring only heap while ignoring direct memory | Misses source of RSS growth | Monitor heap, direct, RSS, and OS metrics |
| Thinking `writeFuture` success means remote ACK | Lost or duplicated business requests | Explicit response/ACK |

## 22. Pre-Deployment Review Checklist

A reliable pre-connect queue must clearly answer:

1. **Owner:** which component holds requests before connect?
2. **Admission:** is budget reserved before or after copying, allocating, and scheduling?
3. **Count:** are both message count and unsettled total bytes bounded?
4. **Single message:** is `MAX_PAYLOAD` enforced and validated before allocation?
5. **Threading:** is queue state confined to one EventLoop or properly synchronized?
6. **Connect:** does draining begin only after `connectFuture` succeeds?
7. **TLS/app handshake:** if present, does draining wait for proper readiness?
8. **Control path:** are handshake messages shielded from being blocked by the app queue?
9. **Backpressure:** are writability checks and in-flight limits enforced?
10. **Ordering:** does FIFO match the protocol and business requirements?
11. **Failure:** do connect failure/cancellation, write failure, and close fail all pending items?
12. **Cancellation:** if the public API allows cancelling, are semantics sound?
13. **TTL:** are expired items purged even when no I/O occurs?
14. **Retries:** are items with uncertain outcomes prevented from auto-resending without idempotency?
15. **Shutdown:** is the sender stopped before `EventLoopGroup`, leaving no stray threads/timers?
16. **Metrics:** are gauges, rejection counters, queue age, and p99 tracked?
17. **Global budget:** can many Channels aggregate budgets past the memory limit?
18. **Tests:** are pre-connect overflow, connect success/failure, slow receivers, and lifecycles tested?
19. **Security:** are credentials unlogged and app data withheld before TLS/authentication?
20. **Ownership:** are outbound ByteBufs never double-released and dropped buffers never leaked?

## 23. Hands-on Exercises

### Exercise A — Sizing a Queue

A client receives 1,500 messages/s for 4 seconds before connect succeeds. Each payload is 2 KiB with a 4-byte length prefix.

1. How many messages are produced before connect?
2. What are total payload bytes and total `cost_i`?
3. If `MAX_MESSAGES = 2,000` and `MAX_HELD_BYTES = 2 MiB`, which limit is hit first?
4. How should callers receive backpressure when the queue fills up?

### Exercise B — Spot the "Already Bounded Queue" Bug

Code:

~~~java
void send(byte[] payload) {
    ByteBuf copy = Unpooled.copiedBuffer(payload);
    eventLoop.execute(() -> {
        if (queue.size() < 100) {
            queue.addLast(copy);
        } else {
            copy.release();
        }
    });
}
~~~

Explain why memory can still grow before `queue.size() == 100`. Fix it with message and byte admission **before copying and before `eventLoop.execute`**. If `execute` rejects, who is responsible for releasing?

### Exercise C — Concurrent Admission

Spawn 16 producer threads calling `send` simultaneously before `start`. Verify total accepted never exceeds the limit, even under heavy thread races. Compare one lock guarding two counters against two independent atomic counters.

### Exercise D — Never Drain Prematurely

A client enables TLS and validates certificates. Right after TCP connect success, the code drains the queue. Find the bug. Gate on `markProtocolReady()` only after TLS handshake and application `HELLO/WELCOME/READY`, with a handshake timeout.

### Exercise E — Slow Server

A server accepts connections yet reads very slowly. The client has a 256 KiB queue and a 64 KiB in-flight cap. Track `channel.isWritable`, pending writes, queued bytes, and local write latency. Show why **watermarks are not hard caps** and how to avoid generating extra bytes while unwritable.

### Exercise F — Cancelling Queued Requests

Extend `Pending` with states `WAITING/SUBMITTED/SETTLED`. When a caller cancels a `WAITING` message, remove it from the queue on the EventLoop, return quota, and fail its promise. Once `SUBMITTED`, explain why cancelling the caller Future **does not recall bytes from TCP**.

### Exercise G — TTL and Deadlines

A telemetry message is useful for only 2 seconds. The client takes 10 seconds to connect. Design a timer that evicts expired items prior to sending even while connect stays pending. Verify reservations are always returned exactly once.

### Exercise H — Reconnect and Idempotency

A client submits an invoice-creation command; `writeFuture` succeeds, then the connection drops before ACK. May it auto-resend? Design request IDs, idempotency keys, retry policies, and status lookup mechanisms. Distinguish "not yet submitted" from "submitted with uncertain outcome".

### Exercise I — Global Budget

A process connects to 200 endpoints, each allowed up to 256 KiB. Calculate the aggregate budget. Design a global limiter capping total pending accepted data at 16 MiB, and describe how to handle fairness across endpoints.

### Exercise J — Testing Two Types of Futures

Write a test submitting a message before connect. Verify `sendFuture` stays pending, then completes after connect and local write. Then add a real server ACK to prove `writeFuture` and `businessAck` are distinct outcomes.

### Exercise K — Fixing a Double Release

Given code:

~~~java
ByteBuf bytes = ctx.alloc().ioBuffer(128);
bytes.writeBytes(payload);
ctx.writeAndFlush(bytes)
   .addListener(f -> bytes.release());
~~~

Identify the ownership bug. Rewrite it so Netty manages the submitted buffer, and if a validation error occurs **before** `writeAndFlush`, release the buffer on that branch.

### Exercise L — Sizing by SLO

A service has a 100 ms p99 latency SLO and a producer rate of 20,000 req/s. Connects can take 5 seconds during failover. Should you hold all 100,000 requests in RAM? Compare fast rejection, durable queues, batching, coalescing, and idempotency. Explain why sizing cannot rely solely on available free RAM.

## 24. Self-Assessment Questions

1. Why doesn't `Bootstrap.connect()` returning a Future mean the Channel is ready?
2. What kinds of data can sit in an application queue before connect?
3. How does `ChannelOutboundBuffer` differ from a pre-connect queue?
4. Why is admission required before `eventLoop.execute()`?
5. Why is checking `queue.size()` alone insufficient against OOM?
6. Should `MAX_HELD_BYTES` count in-flight messages too?
7. If `writeFuture` succeeds, has the peer processed the message?
8. Is `WriteBufferWaterMark` a hard cap or a writability signal?
9. Does `isWritable = false` prevent callers from invoking `writeAndFlush`?
10. Why shouldn't you push the entire backlog into the Channel right on connect?
11. When TLS is enabled, when should application messages start draining?
12. How can control handshakes deadlock against the application queue?
13. How do `byte[]` snapshots simplify ownership in a pre-connect queue?
14. If queued items are `ByteBuf`s, who releases them on connect failure?
15. Why can calling `release` after `writeAndFlush` cause a double release?
16. How does a queued item's deadline differ from a request response timeout?
17. Why doesn't `CompletableFuture.cancel` automatically recall already-submitted data?
18. Why must reconnects pair with idempotency semantics?
19. Does a client with many Channels need a global budget limit?
20. Why doesn't `EmbeddedChannel` prove TCP connect?
21. When stopping the sender, how should pending futures and the EventLoop be handled?
22. Which metrics help distinguish producer overload from a slow receiver?
23. When should state updates be coalesced instead of preserving every FIFO entry?
24. If the server is unreachable for minutes, when must you switch to a durable queue?

**Completion criteria:** Learners can explain and implement the flow **pre-connect admission → bounded waiting queue → readiness gate → writable/in-flight-controlled drain → writeFuture settlement**, enforcing message/byte bounds right at the producer, preventing unbounded accumulation before the EventLoop runs, distinguishing local write outcomes from business ACKs, and testing both overflow and real TCP connects.

## 25. References

- **Netty 4.1 — Bootstrap:** https://netty.io/4.1/api/io/netty/bootstrap/Bootstrap.html — starting TCP clients and `connect()`.
- **Netty 4.1 — ChannelFuture:** https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html — asynchronous results of connect/write/close.
- **Netty 4.1 — ChannelFutureListener:** https://netty.io/4.1/api/io/netty/channel/ChannelFutureListener.html — non-blocking callbacks on Future completion.
- **Netty 4.1 — Channel:** https://netty.io/4.1/api/io/netty/channel/Channel.html — `writeAndFlush`, `isActive`, `isWritable`, and `closeFuture`.
- **Netty 4.1 — ChannelOutboundBuffer:** https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html — pending outbound writes and memory accounting.
- **Netty 4.1 — ChannelOption:** https://netty.io/4.1/api/io/netty/channel/ChannelOption.html — `CONNECT_TIMEOUT_MILLIS`, `WRITE_BUFFER_WATER_MARK`.
- **Netty 4.1 — WriteBufferWaterMark:** https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html — low/high watermarks and writability.
- **Netty 4.1 — EventLoop:** https://netty.io/4.1/api/io/netty/channel/EventLoop.html — executing tasks per EventLoop.
- **Netty 4.1 — NioSocketChannel:** https://netty.io/4.1/api/io/netty/channel/socket/nio/NioSocketChannel.html — NIO TCP client Channel.
- **Netty 4.1 — LengthFieldPrepender:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldPrepender.html — prepending length prefixes to outbound messages.
- **Netty 4.1 — LengthFieldBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html — splitting TCP frames on the server.
- **Netty 4.1 — SimpleChannelInboundHandler:** https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html — auto-releasing inbound ByteBufs.
- **Netty 4.1 — SslHandler:** https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html — TLS handshake and readiness.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — testing pipelines in memory.
- **Netty — Reference counted objects:** https://netty.io/wiki/reference-counted-objects.html — ByteBuf ownership and `retain`/`release`.
