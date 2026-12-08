# Scheduling Tasks and Managing Cancellation Timing

## 1. The Problem: Scheduling Something for Later, While Possibly Needing to Cancel Before It Runs

A TCP gateway written in Netty accepts connections from thousands of devices. Each device must send data at least once every 30 seconds; otherwise, the server closes the connection. The server also sends commands to devices and waits at most 5 seconds for each response. When a device replies early, the corresponding timeout task **no longer needs to run**.

We must solve three things simultaneously:

1. **Scheduling:** execute an action after a delay or repeat it periodically.
2. **Cancellation:** stop an action that is no longer needed when conditions change, such as receiving a reply or closing the channel.
3. **Preserving correctness:** if a reply arrives right near the timeout deadline, processing must remain consistent; the same request must never both succeed and time out.

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, this is core knowledge when building asynchronous clients and servers based on `EventLoop`, `Channel`, and `ChannelPipeline`. Scheduling and cancelling timers interact with codecs, TCP/UDP, `ByteBuf` tracking, backpressure, TLS, and testing with `EmbeddedChannel`. A timer running on an event loop must also obey the rule of **not blocking the event loop**.

## 2. An EventLoop Both Processes I/O and Executes Scheduled Tasks

In Netty, an `EventLoop` is an `EventExecutor` capable of executing tasks in an event-driven model. Besides reading/writing sockets, it can run tasks submitted via `execute(...)` and timed tasks registered via `schedule(...)`.

```mermaid
flowchart TD
    C["TCP Channel / EventLoop"]
    R["I/O events<br/>channelRead, channelActive, write ..."]
    E["Regular tasks<br/>execute(...)"]
    T["Scheduled tasks<br/>schedule(...), scheduleWithFixedDelay(...)"]
    L["EventLoop thread"]
    A["Business handler / timeout / heartbeat"]
    R --> L
    E --> L
    T --> L
    L --> A
    C -.-> R
    C -.-> T
```

In a standard Netty configuration, a channel is assigned to one event loop for its registration lifetime, and I/O callbacks on the same event loop are dispatched sequentially. Therefore, if all state for a request is accessed only on **the same event loop**, response and timeout events can be handled as serialized work, reducing the need for shared-memory locks.

However, the following remain true:

- **A timer is not a separate thread.** Calling `schedule(runnable, 5, SECONDS)` does not spawn a dedicated thread for that runnable.
- **Timers do not have exact hard execution timing.** The event loop must have an opportunity to process the task; if a handler holds the thread for 2 seconds, a timer due during that window will run late.
- **Being due does not mean the task has already run.** A task may be eligible to run while still waiting in the queue.
- **Channel termination does not automatically guarantee all application timers are cancelled.** Applications must tie timer ownership to the lifecycle of the request, handler, or channel.
- If a handler uses a separate `EventExecutorGroup`, `ctx.executor()` may differ from `channel.eventLoop()`. When shared state exists, you must know which executor a task runs on.

### Time Semantics

When computing *elapsed durations* and deadlines, prefer a monotonic clock such as `System.nanoTime()` over wall-clock time `System.currentTimeMillis()`. Wall-clock time can jump due to clock adjustments/NTP; an elapsed duration must not jump with those changes.

Example:

```java
long startedNanos = System.nanoTime();
long elapsedNanos = System.nanoTime() - startedNanos;
if (elapsedNanos >= TimeUnit.SECONDS.toNanos(5)) {
    // More than 5 seconds have passed in elapsed time.
}
```

Netty's scheduling APIs take a **relative delay** with a `TimeUnit`; there is no need to compute against system wall-clock time to create a simple timeout.

## 3. Essential Scheduling APIs

| API | When does it run? | Result / usage |
| --- | --- | --- |
| `eventLoop.execute(task)` | As soon as the executor can process it | Submits work to the executor with no built-in delay |
| `eventLoop.submit(task)` | Like execute, but returns a future for the work | Observe completion/failure |
| `eventLoop.schedule(task, delay, unit)` | Once after at least the requested delay | Returns `ScheduledFuture<?>` for observation/cancellation |
| `eventLoop.scheduleAtFixedRate(task, initialDelay, period, unit)` | Repeats targeting expected start cadence marks | Returns future for periodic task; must cancel when unused |
| `eventLoop.scheduleWithFixedDelay(task, initialDelay, delay, unit)` | Waits a delay after the previous run finishes before running again | Returns future for periodic task |
| `future.cancel(false)` | Requests cancellation, especially if not yet started | Returns boolean indicating cancellation outcome per future state |

In Netty 4.x, the commonly used future type is `io.netty.util.concurrent.ScheduledFuture<?>`, compatible with the `java.util.concurrent.ScheduledFuture` contract. With the `Callable<T>` overload, the future can represent a run's return value.

One-shot scheduling example:

```java
import io.netty.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

ScheduledFuture<?> timeout = channel.eventLoop().schedule(
    () -> {
        if (channel.isActive()) {
            channel.close();
        }
    },
    30,
    TimeUnit.SECONDS
);
```

This task will **attempt to run after roughly 30 seconds or later**, depending on how busy the event loop is. It does not close the channel immediately when `schedule()` returns.

### Schedules and Error Outcomes

For one-shot tasks, an uncaught exception causes the future to fail; do not ignore error codes or diagnostics. For periodic tasks, an unhandled exception can prevent subsequent executions under scheduler contracts. Operational tasks like heartbeats, metrics, or cleanup should catch appropriate exceptions, log them, and decide explicitly whether scheduling should continue.

When shutting down an executor or event loop group, new scheduling attempts may be rejected. Applications must manage lifecycles and stop creating timers once their owning components have stopped.

## 4. `ScheduledFuture`: Cancellation Authority and State

`ScheduledFuture` is a **handle to a scheduled task**, not an object representing a TCP connection, data frame, or I/O call.

A basic lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Scheduled: schedule()
    Scheduled --> Running: Due and executor begins execution
    Scheduled --> Cancelled: cancel() succeeds
    Running --> Completed: Runnable finishes
    Running --> Failed: Runnable throws error
    Running --> Running: Next periodic turn, if still valid
    Running --> Cancelled: Future runs cancelled (state-dependent)
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

The diagram depicts **conceptual states**. Individual future APIs report `isDone()`/`isCancelled()` per execution contract; do not use this diagram to assume a running task stops immediately upon `cancel()`.

### 4.1. What Does `cancel(false)` Mean?

```java
ScheduledFuture<?> task =
    channel.eventLoop().schedule(this::expireRequest, 5, TimeUnit.SECONDS);

// When a result arrives early:
boolean cancelled = task.cancel(false);
```

- If cancellation succeeds before the task starts, the scheduled callback will no longer run as planned.
- If the task has already finished, its side effects cannot be undone.
- If the task is **currently running**, do not assume `cancel()` stops it or rolls back state.
- The `mayInterruptIfRunning` parameter in `cancel(true)` **is not a reliable business mechanism** to force a running handler/event loop to stop. Never design systems around interrupting the event loop.
- For periodic tasks, cancelling the future is essential to prevent further turns from running.

The boolean returned by `cancel(false)` helps with diagnostics, yet **must not be used as the sole source of truth** for request state. Business state must be tracked independently: pending, completed successfully, timed out, user-cancelled, or channel closed.

### 4.2. Cancelling a Timeout Does Not Cancel In-Flight Network Operations

A request that times out after 5 seconds may still have been transmitted over TCP; calling `timeoutFuture.cancel(false)` affects only **the timer**, not retracting sent bytes or stopping the peer from processing the request.

Similarly:

- `ChannelFuture.cancel(...)` and `ScheduledFuture.cancel(...)` must not be conflated. One represents a channel operation, the other a scheduled task; cancellability and real effects differ.
- Closing a `Channel` can fail pending writes, but does not prove the peer application never received the data.
- If an RPC times out, the client may need request IDs, **application-layer protocol cancellation**, controlled retries, and idempotency to avoid duplicate side effects.

## 5. Race Condition: Reply Arriving Right Near the Timeout Deadline

Suppose a client sends request ID 42 at 10:00:00 and schedules a 5-second timeout.

```text
10:00:00.000  register request 42 + schedule timeout
10:00:04.999  Response 42 arrives near the deadline
10:00:05.000  Timeout task becomes eligible to run
                    |
       Which event does the EventLoop process first?
```

You cannot rely on socket arrival times to guess which event runs first. The due timeout may be waiting; the response may sit in the kernel buffer or have already been decoded into the pipeline. Outcomes must rest on **explicitly ordered state transitions**.

### Rule: Only One Branch May Complete the Request

```mermaid
flowchart TD
    P["PENDING request 42"]
    R{"First event processed<br/>on owning EventLoop"}
    OK["Valid response received<br/>remove pending, cancel timer"]
    TO["Timeout callback<br/>remove pending, report TimeoutException"]
    CL["Channel closed<br/>remove pending, cancel timer, report error"]
    D["TERMINAL: completes exactly once"]
    P --> R
    R -->|response| OK --> D
    R -->|timeout| TO --> D
    R -->|close| CL --> D
```

If all three actions update the same pending table on **one event loop**, they are serialized. Each branch must attempt to *claim* completion rights by removing the entry from the table. Any later branch that finds the entry gone does nothing.

If state is accessed from multiple independent threads, route all mutations back to the owning executor or use proper synchronization/atomic state. A standalone `cancel(false)` call does not replace this principle.

## 6. Example 1: Idle-Data Timeout and Cancellation on Channel Close

This handler implements a policy to **close the channel if no inbound event occurs for 30 seconds**. Every `channelRead` reschedules the timer. When data arrives, the old timer is cancelled; when the channel closes or the handler is removed, the held timer is cancelled.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.concurrent.TimeUnit;

public final class ReadIdleCloseHandler extends ChannelInboundHandlerAdapter {
    private final long idleNanos;

    // This state belongs to one handler instance of one channel.
    private ScheduledFuture<?> scheduled;
    private long generation;
    private boolean active;

    public ReadIdleCloseHandler(long idleTime, TimeUnit unit) {
        if (unit == null || idleTime <= 0) {
            throw new IllegalArgumentException("idleTime must be positive");
        }
        long nanos = unit.toNanos(idleTime);
        if (nanos <= 0) {
            throw new IllegalArgumentException("idleTime too small");
        }
        this.idleNanos = nanos;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        active = true;
        reschedule(ctx);
        ctx.fireChannelActive();
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Illustrative policy: every inbound event counts as activity.
        reschedule(ctx);
        ctx.fireChannelRead(msg); // Forward without swallowing the message.
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        stop();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        stop();
    }

    private void reschedule(ChannelHandlerContext ctx) {
        if (!active) {
            return;
        }

        long myGeneration = ++generation;

        if (scheduled != null) {
            scheduled.cancel(false);
        }

        scheduled = ctx.executor().schedule(() -> {
            if (active
                    && myGeneration == generation
                    && ctx.channel().isActive()) {
                ctx.close();
            }
        }, idleNanos, TimeUnit.NANOSECONDS);
    }

    private void stop() {
        active = false;
        generation++;
        if (scheduled != null) {
            scheduled.cancel(false);
            scheduled = null;
        }
    }
}
```

Applying it to each child channel:

```java
serverBootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(
            new ReadIdleCloseHandler(30, TimeUnit.SECONDS),
            new LineBasedFrameDecoder(8192),
            new StringDecoder(StandardCharsets.UTF_8),
            new BusinessHandler() // Application-defined handler.
        );
    }
});
```

**Four key points in the example:**

1. `ReadIdleCloseHandler` is instantiated **fresh for each channel** because it holds `scheduled`, `generation`, and `active`. Do not annotate this instance with `@Sharable`.
2. `ctx.executor().schedule(...)` uses the executor bound to the handler context; when not offloaded to a custom executor, that is the event loop handling the channel. Handler state transitions run sequentially on the context executor.
3. The `generation` field lets an old scheduled callback—if it already entered execution before cancellation was observed—know it is **stale**. Incrementing `generation` and checking `active`/`isActive()` complements `cancel(false)`; do not rely on cancellation as the sole state guard.
4. Both `channelInactive` and `handlerRemoved` clean up the timer. The close callback safely verifies the channel is still active.

### What Kind of Idle Does This Handler Measure?

If placed before the frame decoder, every received TCP byte chunk resets the timer, even incomplete frames. If the requirement is **"no valid message for 30 seconds,"** place the observer *after* appropriate framing/validation or refresh the clock from confirmed business events.

For standard idle policies, Netty already provides `IdleStateHandler`, `ReadTimeoutHandler`, and specialized timeout handlers. Prefer them when their semantics match; the custom snippet above illustrates **timer lifecycles and cancellation**, not a mandate to replace the standard library.

In pipelines carrying `ByteBuf`, calling `ctx.fireChannelRead(msg)` passes handling downstream **without releasing it itself**. Downstream handlers/decoders must manage ownership according to Netty conventions.

### What If the Handler Is Added Dynamically After the Channel Is Active?

The example initializes the handler in `ChannelInitializer` before the channel becomes active. When adding a handler to an **already active** channel, do not assume `channelActive()` will fire again as on initial connect. If that case must be supported, initialize the timer in `handlerAdded()` or add dedicated lifecycle logic. Avoid arbitrarily firing fake `channelActive` events that cause sibling handlers to receive the event twice.

## 7. Example 2: Managing Timeouts for Multiple Requests on One Channel

A single TCP connection can carry hundreds of concurrent pending requests. When each request has its own deadline, store state keyed by request ID and bind each timer to its entry.

Below is a simple per-channel manager. **All state-managing methods must be called on the same `EventExecutor` owning them**, enforced by `inEventLoop()`.

```java
import io.netty.util.concurrent.EventExecutor;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;

public final class PendingRequests {
    private final EventExecutor owner;
    private final Map<Long, Entry> pending = new HashMap<>();

    public PendingRequests(EventExecutor owner) {
        this.owner = owner;
    }

    public void register(
            long requestId,
            long timeout,
            TimeUnit unit,
            Runnable onTimeout) {
        requireOwner();
        if (timeout <= 0 || unit == null || onTimeout == null) {
            throw new IllegalArgumentException("Invalid timeout");
        }
        if (pending.containsKey(requestId)) {
            throw new IllegalStateException("Duplicate request ID");
        }

        Entry entry = new Entry(onTimeout);
        pending.put(requestId, entry);

        try {
            entry.timer = owner.schedule(() -> {
                // Only entries still genuinely pending may time out.
                if (pending.remove(requestId, entry)) {
                    entry.onTimeout.run();
                }
            }, timeout, unit);
        } catch (RejectedExecutionException e) {
            pending.remove(requestId, entry);
            throw e;
        }
    }

    // Called when decoder receives a response with a valid requestId.
    public boolean complete(long requestId) {
        requireOwner();
        Entry entry = pending.remove(requestId);
        if (entry == null) {
            return false; // Already timed out, cancelled, or unknown ID.
        }

        entry.timer.cancel(false);
        return true; // Caller owns completing the business promise.
    }

    // Called in channelInactive / teardown.
    public void cancelAll() {
        requireOwner();
        for (Entry entry : pending.values()) {
            entry.timer.cancel(false);
        }
        pending.clear();
        // Caller must also complete/fail all waiting promises.
    }

    private void requireOwner() {
        if (!owner.inEventLoop()) {
            throw new IllegalStateException("Must run on owner executor");
        }
    }

    private static final class Entry {
        final Runnable onTimeout;
        ScheduledFuture<?> timer;

        Entry(Runnable onTimeout) {
            this.onTimeout = onTimeout;
        }
    }
}
```

### Combining with `Promise`

Netty provides `Promise`/`Future` to represent asynchronous outcomes. When registering a request, the timeout callback can fail the promise:

```java
// These lines run on the event loop owning PendingRequests.
Promise<String> result = channel.eventLoop().newPromise();

pendingRequests.register(
    requestId,
    5,
    TimeUnit.SECONDS,
    () -> result.tryFailure(
        new TimeoutException("Request " + requestId + " timed out"))
);

// When decoding a response:
if (pendingRequests.complete(requestId)) {
    result.trySuccess(responsePayload);
}

// On channelInactive:
// pendingRequests.cancelAll();
// also fail any still-pending result promises per close policy.
```

This snippet assumes the application maps request IDs to Promises or holds the Promise in the entry; `responsePayload` and `requestId` come from the protocol. The code illustrates **connecting outcomes and timeouts**, not a full RPC client.

Notes:

- Both completion and timeout paths operate on **the same pending table**. Whichever removes the entry first wins completion rights. Using `trySuccess`/`tryFailure` avoids throwing when the promise is already terminal.
- `cancelAll()` only cancels timers and clears the table; in a real app, each pending request must be failed with a suitable cause such as `ClosedChannelException`. Never leave business futures hanging forever.
- If another worker thread wants to handle a response or cancel a request, it must dispatch the work to the owning executor, e.g., `channel.eventLoop().execute(() -> ...)`. Never read or write the `HashMap` directly from multiple threads.
- If request IDs are reused too soon, a late reply from an old request can be mistaken for a new one. Use sufficiently distinct request IDs, lifecycle tracking, and late-response policies.

### When to Start Counting a Timeout

An important design decision is when a timeout clock starts:

| Start point | Meaning | Impact |
| --- | --- | --- |
| Immediately upon queuing request | Bounds total latency including write wait time | Covers backpressure and queuing |
| When calling `writeAndFlush()` | Bounds from when write was requested | Socket may not have finished writing yet |
| When write future succeeds | Bounds response wait after local write finishes | Excludes upstream write wait time |
| Upon receiving business ACK | Deadline for next processing stage | Depends on protocol contract |

There is no single answer for every system. In RPCs, an **end-to-end deadline** is usually needed to cover queuing, network, and downstream work. Gateways may separate write timeouts, ACK timeouts, and total transaction timeouts.

## 8. Periodic Tasks: Fixed Rate and Fixed Delay

Besides one-shot timeouts, applications may need heartbeats, connection checks, or periodic metric updates.

```java
ScheduledFuture<?> fixedRate =
    channel.eventLoop().scheduleAtFixedRate(
        this::sendHeartbeat,
        1,
        5,
        TimeUnit.SECONDS
    );

ScheduledFuture<?> fixedDelay =
    channel.eventLoop().scheduleWithFixedDelay(
        this::collectStats,
        1,
        5,
        TimeUnit.SECONDS
    );
```

These two schedules differ:

| Property | `scheduleAtFixedRate` | `scheduleWithFixedDelay` |
| --- | --- | --- |
| Next turn calculation | From initial start schedule: initial + `n × period` | After previous execution ends + `delay` |
| When task runs long | Can fall behind; subsequent turns may become due back-to-back | Preserves gap after previous run completes |
| When suitable | Work needing a steady cadence and running very fast | Heartbeats/cleanup wanting breathing room between runs |
| Risk | Adds pressure if event loop is busy or task is slow | Actual cadence slows down when task runs long |

Turns of the same periodic task on one event loop **do not run concurrently on that event loop**. Still, a task that holds the thread too long affects sibling channels and other timers.

**Do not use periodic schedules to generate unbounded I/O.** Even if a heartbeat runs every 5 seconds, if the peer stops reading and the outbound queue grows, continuing `writeAndFlush()` still builds pressure. Check `channel.isActive()`, `channel.isWritable()`, and consider capping pending writes.

Sample heartbeat handler with explicit cancellation:

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.concurrent.ScheduledFuture;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

public final class HeartbeatHandler extends ChannelInboundHandlerAdapter {
    private ScheduledFuture<?> heartbeat;

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        heartbeat = ctx.executor().scheduleWithFixedDelay(() -> {
            if (!ctx.channel().isActive()) {
                cancelHeartbeat();
                return;
            }

            // Minimal backpressure: skip this turn if not writable yet.
            if (!ctx.channel().isWritable()) {
                return;
            }

            ctx.writeAndFlush(Unpooled.copiedBuffer(
                    "PING\n", StandardCharsets.US_ASCII))
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }, 5, 5, TimeUnit.SECONDS);

        ctx.fireChannelActive();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cancelHeartbeat();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        cancelHeartbeat();
    }

    private void cancelHeartbeat() {
        if (heartbeat != null) {
            heartbeat.cancel(false);
            heartbeat = null;
        }
    }
}
```

In this example, `PING\n` is an **illustrative application convention**; the peer must understand it. For binary protocols, replace the payload with the appropriate encoder. `Unpooled.copiedBuffer(...)` creates a fresh `ByteBuf`; when written through Netty, ownership transfers to the outbound path. If the app keeps the buffer for other tasks, apply separate `retain()/release()` rules.

This is also only a **minimal backpressure bound**. `isWritable() == true` does not promise space for an arbitrary burst of responses; systems also need byte quotas, pending message policies, timeouts, and memory bounds.

## 9. Cancelling at the Right Time in the Channel Lifecycle

Timers are often forgotten because authors think only about "when it runs" without defining "who owns it and when it expires."

| Timer | Typical owner | When must it be cancelled? |
| --- | --- | --- |
| Application-level connect timeout | A single connect attempt | Connect succeeds/fails, attempt cancelled, service stops |
| Read idle timeout | Handler or channel | New activity per policy; channel closes; handler removed |
| Request/response timeout | Entry keyed by request ID | Valid reply received, request fails/cancelled, channel closes |
| Periodic heartbeat | Channel/handler | Channel inactive, handler removed, shutdown |
| Auth / TLS handshake timeout | A handshake/session | Handshake succeeds/fails or channel closes |
| Retry timer | A workflow/operation | Success, max retries exhausted, user cancels, shutdown |

### Bug: Retaining References After Channel Close

A `Runnable` can capture `ChannelHandlerContext`, `Channel`, request objects, payloads, or `ByteBuf`s. While a periodic task stays in the scheduler, those references can keep resources alive after the socket closed.

Therefore, teardown must happen in order: mark the operation/channel inactive, cancel held futures, clear pending entries, complete/fail business promises, and release application-owned resources. From a resource-management perspective, **cancelling timers is part of cleanup**, not merely a CPU optimization.

### Avoiding Timers Rolling Back Already-Completed State

For instance, a request succeeds at 4.9 seconds, yet an old timeout callback already entered the queue. If the callback fails to verify current state, it could close a channel now serving other requests. Always check a **generation token** or confirm the request is still pending right before acting.

```text
schedule timeout A (generation=7)
   |
response arrives -> cancel(A), generation=8
   |
A may still have started in a racing window
   |
check generation==7? NO
   |
do not close channel, do not report timeout
```

If all state resides on one executor, event ordering is far more predictable. If multiple executors participate, tokens must typically be paired with coordination or atomic state rather than a plain unsynchronized shared `long`.

## 10. Timers Are Not a Way to Wait for Async Results

A common mistake:

```java
// WRONG: blocks the event loop hoping a response arrives soon.
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        Thread.sleep(5000);
    } catch (InterruptedException ignored) {
        Thread.currentThread().interrupt();
    }
    ctx.fireChannelRead(msg);
}
```

During that interval, the event loop could have serviced many other channels while instead stalling and delaying other timers on the loop.

The right way is **registering callbacks/futures and yielding control**:

```java
// Inside handler, non-blocking wait:
ctx.executor().schedule(() -> {
    if (ctx.channel().isActive()) {
        // Check request state before timing out.
    }
}, 5, TimeUnit.SECONDS);
```

Likewise, never call `future.sync()` or `future.await()` inside an event loop handler to wait on network I/O. Use `addListener(...)` or non-blocking future composition.

### Scheduled Callbacks Must Not Block Either

A `Runnable` invoked by the scheduler on the event loop must stay short: check state, complete a promise, close a channel, or emit a small message. Never run synchronous JDBC, sleeps, heavy CPU math, or loops scanning millions of requests inside the callback.

If heavy work is needed, offload to an appropriate execution group; when finished, route channel state mutations back to the owning executor. Also cap pending tasks to avoid shifting congestion from the event loop onto another queue.

## 11. Testing Timing and Cancellation with `EmbeddedChannel`

Testing timers by actually sleeping for 30 seconds makes tests slow and flaky. On Netty 4.x versions supporting `EmbeddedChannel`'s simulated clock, you can use:

- `advanceTimeBy(duration, unit)` to advance simulated time.
- `runScheduledPendingTasks()` to execute due scheduled tasks.
- `runPendingTasks()` to execute regular queued tasks when needed.
- `finishAndReleaseAll()` to close the test channel and release leftover messages.

JUnit 5 example testing `ReadIdleCloseHandler`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

class ReadIdleCloseHandlerTest {
    @Test
    void resetsDeadlineOnReadAndClosesOnlyAfterIdleTime() {
        EmbeddedChannel channel =
            new EmbeddedChannel(
                new ReadIdleCloseHandler(10, TimeUnit.SECONDS));

        try {
            channel.advanceTimeBy(9, TimeUnit.SECONDS);
            channel.runScheduledPendingTasks();
            assertTrue(channel.isActive());

            channel.writeInbound(Unpooled.copiedBuffer(
                "some bytes", StandardCharsets.UTF_8));

            // Handler forwards inbound ByteBuf; test must release it.
            ByteBuf inbound = channel.readInbound();
            if (inbound != null) {
                inbound.release();
            }

            // 9 seconds elapsed since the latest read.
            channel.advanceTimeBy(9, TimeUnit.SECONDS);
            channel.runScheduledPendingTasks();
            assertTrue(channel.isActive());

            // Full 10 seconds elapsed since the latest read.
            channel.advanceTimeBy(1, TimeUnit.SECONDS);
            channel.runScheduledPendingTasks();
            assertFalse(channel.isActive());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

The test code assumes the Netty version in use provides `advanceTimeBy` and timers are registered on `EmbeddedChannel`'s executor. If a different version exposes another API, adjust time control in tests accordingly; never replace it with `Thread.sleep()` on an event loop. This test verifies **callbacks and lifecycles**, not full TCP/TLS networking or real kernel delays.

### Suite of Scenarios to Include

| Scenario | Expectation |
| --- | --- |
| Delay not yet reached | Timer has not fired; channel stays active |
| Delay reached with no new activity | Timeout executes the configured action |
| Inbound activity right before timeout | Old timer becomes obsolete; new deadline calculated |
| Reply right at deadline | Only one success/timeout branch completes the request |
| Cancelled timer reaches its old deadline | No business side effect from the old timer |
| Channel goes inactive before deadline | Timer cancelled; callback never acts on closed channel |
| Handler removed while channel is active | Handler timer cleaned up and never fires later |
| Two requests on same channel have different deadlines | Cancelling one request's timer never cancels the other's |
| Periodic heartbeat running then channel closes | No more heartbeats scheduled after teardown |
| Event loop occupied by slow callback | Timer drift observable; no hard real-time promise |

To test race conditions deterministically, design state transitions where callback ordering can be driven explicitly rather than hoping the OS reproduces exact timing. For instance, run response-before-timeout and timeout-before-response sequentially and assert the Promise completes once in both scenarios.

## 12. Observing in Production

When incidents occur, distinguish **late-firing timers**, **cancelled timers whose old effect still ran**, and **timers that were never cancelled**.

| Symptom | Common cause | How to inspect |
| --- | --- | --- |
| 5-second timeout actually takes 7 seconds | Busy event loop or blocking handler | Track event loop occupancy and drift `actual - deadline` |
| One request both succeeds and times out | Race completing request state | Inspect request IDs, state transitions, and pending removal |
| Heartbeats keep appearing after client closes | Forgot `cancel()` or missing `channelInactive`/`handlerRemoved` cleanup | Track periodic task counts per channel |
| Heap/direct memory climbs after connections close | Timer captures context/request/`ByteBuf` and holds references | Audit ownership/lifetimes and retain/release |
| Many timers created yet never fire | Executor shut down, tasks rejected, or starved of turns | Log scheduling failures and event loop starvation |
| High CPU despite low traffic | Periodic tasks too frequent or CPU-heavy callbacks | Measure task counts, frequency, and execution duration |
| Pending writes grow despite successful heartbeats | Slow-reading client, missing backpressure | Monitor `isWritable()`, pending bytes, write rates |
| After reconnect, timeout closes the new connection | Old session's callback hits wrong channel/session | Attach generation/session IDs and verify ownership |

Useful metrics: pending request count, timers created/cancelled, actual timeouts fired, timer drift, active periodic tasks per channel, callback duration, event loop latency, and schedule/cancel failures. In logs, record request IDs/channel IDs; avoid retaining or logging sensitive payloads just to debug timers.

### High Timer Volumes

Creating an individual timer per request can work well at moderate scale, yet millions of short deadlines can pressure scheduler queues, memory, and cleanup. Before optimizing, measure pending timer counts and timeout distributions. You can consider deadline buckets, centralized deadline management, or a timer wheel at very large scale, though alternatives still need clear accuracy, ownership, and cancellation semantics. Do not complicate the architecture based merely on assuming every timer is expensive.

## 13. Misconceptions to Avoid

**Misconception 1 — `schedule()` runs on its own thread.** Scheduled tasks on an event loop still share time with I/O. Callbacks must remain short and non-blocking.

**Misconception 2 — `cancel(false)` guarantees erasing all consequences.** Cancellation is a request on the future. An already-executed task cannot be "undone" by cancel; guard business state explicitly.

**Misconception 3 — Closing a channel makes all tasks vanish automatically.** Not all application timers are automatically tied to channel close. Cancel in `channelInactive`/`handlerRemoved`/teardown.

**Misconception 4 — Setting a 5-second timer guarantees timing out at exactly 5 seconds.** Schedulers do not provide hard real-time guarantees; a busy event loop delays callbacks.

**Misconception 5 — A request timer is the same as a connection timeout.** Connect timeout, read idle, write timeout, and request deadline measure **different phases**. Pick the right start point and cancellation condition.

**Misconception 6 — A 1-second heartbeat is always safe.** If the network or client is slow, heartbeats can pile up in outbound queues. Combine with writability checks and quotas.

**Misconception 7 — Using `System.currentTimeMillis()` for durations.** If the system clock adjusts, logical deadlines shift. Use a monotonic clock for elapsed time.

**Misconception 8 — One `ScheduledFuture` shared across all connections.** Per-channel tasks need dedicated ownership; sharing a future/field across channels risks cancelling the wrong task and mixing state.

## 14. Self-Check Questions

1. When calling `channel.eventLoop().schedule(task, 5, SECONDS)`, does the task run on a new thread? If another handler blocks the event loop for 2 seconds, how is the deadline affected?
2. A timeout task becomes due right when the response is decoded. Why is `cancel(false)` alone insufficient to ensure the request completes only once?
3. Between `scheduleAtFixedRate` and `scheduleWithFixedDelay`, which preserves a gap after a task finishes? Which fits heartbeats whose logic needs load bounding better?
4. When a channel closes, which timers need cleanup? If a timer captures a `ByteBuf`, what memory issue can arise?
5. Are `ctx.executor()` and `ctx.channel().eventLoop()` always the same executor? What happens if a handler is bound to a separate executor?
6. Why is a successful write `ChannelFuture` not proof that an RPC received a reply? From what point should a request timeout start counting?
7. To test resetting an idle timeout at second 9, how would you drive `EmbeddedChannel`?
8. If a deadline is 5 seconds yet the callback actually runs at second 8, what metrics must you check to find the cause?
9. Why must you remove the entry from the pending table before invoking success/timeout completion logic?
10. When a request times out while the remote server might still be processing it, what consequence can retrying cause if the operation is not idempotent?

**Hands-on lab:** build `ReadIdleCloseHandler`, and write `EmbeddedChannel` tests for three cases: no activity, timer reset on inbound data, and channel close before the deadline. Next, build a simulated RPC client with two distinct request IDs and independent `Promise`s. Have one request's reply arrive before the deadline and the other time out, then invert event order right at the deadline to prove each request has a single final outcome. Finally, add a periodic heartbeat and verify the timer cancels when the channel goes inactive.

## 15. Takeaways

Netty lets you schedule work directly on an `EventLoop` via `schedule()`, `scheduleAtFixedRate()`, and `scheduleWithFixedDelay()`. These tasks share execution time with I/O, so they must remain **short and non-blocking**. `ScheduledFuture.cancel(false)` cancels work that no longer needs to run, yet correctness must rest on **request/channel state**, task ownership, and stale-callback guards. Every timer must have clear creation points, cancellation conditions, and teardown actions. Use `EmbeddedChannel` to test timeouts and callback order deterministically; in real deployments, continue measuring latency, backlog, backpressure, and resource lifecycles.
