# Testing Scheduled Tasks, Idle Events, and Timeouts in Netty

## 1. Why must timers be tested as part of the network flow?

A Netty application does more than process bytes when read/write events arrive. It must also perform time-based work: sending periodic heartbeats, detecting inactive channels, canceling overdue requests, closing slow-responding connections, and cleaning up resources when a channel stops working.

These tasks are typically executed by the `EventLoop` scheduler. If tests only push messages into `EmbeddedChannel` and assert outputs, many timing bugs can slip through:

- Scheduled tasks never run because they were registered on the wrong executor or the channel had already closed.
- Timers still fire after a response arrives, causing false timeouts.
- Multiple requests share a key, causing an old timer to time out a new request by mistake.
- `IdleStateHandler` emits an event, yet a handler fails to forward it or handles the wrong idle type.
- Heartbeats are sent, but there is no logic checking for pongs.
- Timeouts close channels too early, or fail to clean up tasks when a channel goes inactive.
- Blocking work on the `EventLoop` delays timers and callbacks.

This lesson focuses on **testing scheduled tasks, idle events, and timeouts** in the `RUNTIME_NETWORK_ENGINE_NETTY` module. We combine unit tests for timing policies, pipeline integration tests using `EmbeddedChannel`, and real-network tests for TCP/kernel behaviors.

### Learning outcomes

After this lesson, you will be able to:

1. Distinguish scheduled tasks, idle events, read/write timeouts, and request deadlines.
2. Register, cancel, and manage timers via `EventLoop.schedule(...)`.
3. Test `IdleStateHandler` and related handlers using `EmbeddedChannel`.
4. Verify canceled tasks, closed channels, timely responses, and late responses.
5. Avoid flaky tests caused by uncontrolled real wall-clock time.
6. Recognize what can be verified with an embedded channel and what requires real sockets.

## 2. Distinguishing time-based mechanisms in Netty

The concepts below are often loosely grouped together as "timeouts", yet they have distinct meanings.

| Mechanism | Trigger condition | Scope | Example |
| --- | --- | --- | --- |
| Scheduled task | Scheduled execution time is reached | One task on an executor/event loop | Send heartbeat after 10 seconds |
| Reader idle | No inbound reads within configured window | One channel | Peer sends no data |
| Writer idle | No outbound writes within configured window | One channel | Connection emits no data |
| All idle | Neither reads nor writes within configured window | One channel | Connection is completely silent |
| Read timeout | No inbound read before deadline | One channel/handler | Server receives no data |
| Write timeout | A write operation does not finish within deadline | One write | Socket or peer reads too slowly |
| Request timeout | Specific request lacks a result before deadline | One request/correlation ID | RPC receives no response |
| Connect timeout | TCP connection fails to establish before deadline | One connect attempt | Target server unreachable |

One request can expire while the channel continues reading and writing other requests. Therefore, request timeouts usually need per-correlation-ID tracking; `ReadTimeoutHandler` cannot replace per-request deadlines.

### 2.1. The `EventLoop` scheduler

`EventLoop` is an `EventExecutor`, supporting operations such as:

- `execute(Runnable)`: enqueues work to run on the executor.
- `schedule(Runnable, delay, unit)`: schedules a one-shot task after a delay.
- `scheduleAtFixedRate(...)`: runs repeatedly on a fixed schedule.
- `scheduleWithFixedDelay(...)`: runs repeatedly with a pause measured after the previous run finishes.

Example:

~~~java
ScheduledFuture<?> future = channel.eventLoop().schedule(
    () -> sendHeartbeat(channel),
    10,
    TimeUnit.SECONDS
);
~~~

Tasks execute on the channel's event loop. This is helpful when updating pipeline or channel state because it avoids cross-thread synchronization. However, callbacks must be brief and non-blocking: a task taking several seconds can stall I/O, other tasks, and timeouts across every channel sharing that event loop.

`ScheduledFuture` lets you cancel tasks via `cancel(false)` and check status. Canceling a task cannot rewind it if the callback has already started; logic must still handle races between responses, timeouts, and channel close.

### 2.2. Periodic scheduling: fixed rate vs. fixed delay

| Mode | Scheduling calculation | When a callback runs long |
| --- | --- | --- |
| Fixed rate | Target times based on start time and period | Runs may occur back-to-back or drift depending on executor |
| Fixed delay | Pause measured after previous run completes | Preserves the gap after each callback |

For heartbeats or periodic work, choose a clear policy. Never perform blocking work inside scheduled callbacks. If you need API calls, file reads, or database queries, offload them to a blocking-I/O executor; the event loop callback should only coordinate and handle asynchronous results.

Periodic tasks can be canceled when the channel closes or a handler is removed from the pipeline. Store the `ScheduledFuture` and clean it up properly with the lifecycle to avoid retaining references to the channel/handler longer than needed.

## 3. `IdleStateHandler` and idle event types

`io.netty.handler.timeout.IdleStateHandler` tracks time since the last read or write and fires an `IdleStateEvent` into the pipeline.

Example handler setup:

~~~java
pipeline.addLast(
    "idle",
    new IdleStateHandler(
        45,  // reader idle: 45 seconds without reads
        15,  // writer idle: 15 seconds without writes
        0,   // all idle: disabled
        TimeUnit.SECONDS
    )
);
~~~

A value of 0 disables the corresponding idle check. When the handler emits an event, downstream handlers can receive it in `userEventTriggered(...)`.

### 3.1. Reader, writer, and all idle

- `READER_IDLE`: no inbound reads observed within the configured duration.
- `WRITER_IDLE`: no outbound writes observed within the configured duration.
- `ALL_IDLE`: neither reads nor writes observed within the configured duration.

`IdleStateHandler` can emit the first event with `isFirst()` set and continue emitting events on subsequent intervals while the channel stays idle. Do not assume only a single event is emitted.

Example heartbeat handler:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;

public final class HeartbeatHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object evt) throws Exception {

        if (evt instanceof IdleStateEvent) {
            IdleStateEvent idle = (IdleStateEvent) evt;

            if (idle.state() == IdleState.WRITER_IDLE) {
                // PingMessage must be converted to wire format by an encoder.
                ctx.writeAndFlush(PingMessage.INSTANCE);
            } else if (idle.state() == IdleState.READER_IDLE) {
                // No data received within allowed threshold.
                ctx.close();
            }
        }

        // Allow downstream handlers to observe the event if needed.
        ctx.fireUserEventTriggered(evt);
    }
}
~~~

`PingMessage` in the example is an application message; a corresponding encoder must exist in the pipeline. Closing the channel immediately on reader idle is an illustrative policy. Production systems often send a ping first, wait for a pong within a short deadline, and only then close.

Illustrative pipeline:

~~~text
HEAD
  |
IdleStateHandler
  |
FrameDecoder
  |
FrameEncoder
  |
HeartbeatHandler
  |
BusinessHandler
  |
TAIL
~~~

Inbound events flow from head to tail. Outbound writes from `HeartbeatHandler` flow backward toward head, passing through `FrameEncoder` and `IdleStateHandler`. Actual ordering must match the codecs and application message types.

### 3.2. Idle does not mean the peer is dead

Idle only means the handler observed no qualifying activity within the configured window. It does not prove that:

- The socket was reset or closed.
- The peer no longer exists.
- The remote application stopped processing.
- A specific request timed out.

A connection can legitimately sit idle for a long time. Conversely, a peer may send periodic bytes while its business handler is wedged. If you need to verify application liveness, use protocol ping/pong and verify the pong arrives within a deadline.

### 3.3. `observeOutput` and writer idle semantics

One `IdleStateHandler` constructor accepts an `observeOutput` parameter to consider outbound buffer progress when detecting writer idle. This helps when data has been written to the outbound buffer but is not making progress out to the transport.

Do not enable this flag out of habit. Decide what you want to detect: whether no new write calls happened, or whether output is stalled and not draining. Those two conditions carry different operational meanings.

## 4. Read timeout, write timeout, and request deadlines

Netty provides handlers in the `io.netty.handler.timeout` package:

| Handler/option | Detects | Behavior to know |
| --- | --- | --- |
| `ReadTimeoutHandler` | No inbound read within specified duration | Fires `ReadTimeoutException` and closes channel |
| `WriteTimeoutHandler` | A write fails to finish within specified duration | Fires `WriteTimeoutException` and closes channel on overdue write |
| `IdleStateHandler` | Read/write/all idle | Fires `IdleStateEvent`; application decides action |
| `CONNECT_TIMEOUT_MILLIS` | Connection fails to establish within limit | Connect future fails with timeout |

Example configuration:

~~~java
pipeline.addLast("read-timeout",
    new ReadTimeoutHandler(30, TimeUnit.SECONDS));

pipeline.addLast("write-timeout",
    new WriteTimeoutHandler(10, TimeUnit.SECONDS));
~~~

Place handlers where they can observe the exact read/write operations to be measured. `ReadTimeoutHandler` usually fits when a channel must keep receiving data under a strict cadence. For WebSockets, streaming, or protocols with legitimate quiet intervals, configure timeouts accordingly so healthy channels are not closed prematurely.

`WriteTimeoutHandler` observes how long a write future takes to complete. A completed write does not mean the remote application processed the message. To confirm business responses, use request IDs and dedicated deadlines.

### 4.1. Per-request timeouts

An RPC client can have hundreds of in-flight requests on the same channel. A channel-wide timeout cannot replace individual per-request timeouts. Each request needs to:

1. Generate a correlation ID unique within an appropriate scope.
2. Register pending state and a scheduled deadline.
3. When the response arrives, locate the pending state and cancel the timer.
4. When the timer expires, time out only that request if it is still pending.
5. When the channel closes, cancel all timers and fail pending requests per error policy.

If a response and a timer fire close together, both callbacks execute sequentially on the channel's event loop. Use removing the pending state entry as the decision point: only whichever callback successfully removes the pending entry gets to complete the request.

Illustrative tracker structure (`Response`, `RequestTimedOut`, and correlation ID extraction are application types):

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;

public final class RequestDeadlineTracker extends ChannelInboundHandlerAdapter {
    private static final class Pending {
        ScheduledFuture<?> timeout;
    }

    private final Map<Long, Pending> pending = new HashMap<>();
    private final long timeoutMillis;

    public RequestDeadlineTracker(long timeoutMillis) {
        if (timeoutMillis <= 0) {
            throw new IllegalArgumentException("timeoutMillis must be positive");
        }
        this.timeoutMillis = timeoutMillis;
    }

    // Called on the channel's EventLoop.
    public void track(ChannelHandlerContext ctx, long requestId) {
        Pending state = new Pending();
        Pending old = pending.put(requestId, state);
        if (old != null && old.timeout != null) {
            old.timeout.cancel(false);
        }

        state.timeout = ctx.executor().schedule(() -> {
            // Only time out if the entry is still the request managed by this timer.
            if (pending.remove(requestId, state)) {
                ctx.fireUserEventTriggered(
                    new RequestTimedOut(requestId)
                );
            }
        }, timeoutMillis, TimeUnit.MILLISECONDS);
    }

    // Called when the matching response is decoded.
    public void complete(long requestId) {
        Pending state = pending.remove(requestId);
        if (state != null && state.timeout != null) {
            state.timeout.cancel(false);
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        cancelAll();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) throws Exception {
        cancelAll();
    }

    private void cancelAll() {
        for (Pending state : pending.values()) {
            if (state.timeout != null) {
                state.timeout.cancel(false);
            }
        }
        pending.clear();
    }
}
~~~

Notes for adopting this pattern in an application:

- `track` and `complete` must run on the same event loop so `HashMap` is never accessed concurrently. If called from another thread, dispatch via `ctx.executor().execute(...)`.
- Upon receiving a response, the business/response handler must call `complete(requestId)` before forwarding or completing the request.
- The `RequestTimedOut` event needs a downstream handler to act on it: fail the corresponding promise/request, record metrics, or apply a retry policy.
- Do not blindly retry every timeout. Retries are only safe when operations have idempotent semantics or deduplication mechanisms.
- If the same ID is reused, the `state` entry object prevents an old timer from timing out a newer request. Ideally, correlation IDs remain unique throughout the pending lifetime.
- When the channel goes inactive, pending requests must also be failed/canceled; canceling timers while forgetting to complete promises can leave callers waiting forever.

## 5. Designing tests across three layers

Never rely on a single kind of test to prove all timing behaviors. Split testing into three layers:

| Layer | Tooling | Verifies well | Does not fully verify |
| --- | --- | --- | --- |
| Deadline logic unit test | Fake clock/scheduler or scheduler abstraction | Expiration policy, cancellation, races, retry decisions | Pipeline events and OS sockets |
| Pipeline test | `EmbeddedChannel`, `runScheduledPendingTasks()` | Event handlers, propagation, task scheduling/cancellation in channel | TCP keepalive, kernel buffers, real packet timing |
| Integration test | Real socket client/server, controlled network | Connect/read/write timeouts, connection close, transport behavior | Absolute determinism on every host |

A good test identifies **which clock is being controlled**. Application clocks, Netty timers, and kernel time are not necessarily a single time source that can be mocked by one tool.

## 6. Using `EmbeddedChannel` to test scheduled tasks

`EmbeddedChannel` runs a pipeline in memory and provides useful methods:

- `runPendingTasks()` executes queued tasks in the embedded event loop.
- `runScheduledPendingTasks()` executes scheduled tasks that have become due.
- `writeInbound(...)` feeds messages into the inbound pipeline.
- `writeOutbound(...)` sends messages through the outbound pipeline.
- `readInbound()` / `readOutbound()` retrieves forwarded messages.
- `finishAndReleaseAll()` finishes the channel and releases messages remaining in queues.

**Important:** `runScheduledPendingTasks()` is not a virtual clock and does not advance time by itself. It runs tasks already due according to the clock used by the embedded event loop. If a task has a 100 ms delay, the test must wait the corresponding wall time or use a separate clock/scheduler abstraction for business logic.

### 6.1. Testing executed tasks and canceled tasks

JUnit 5 example:

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.concurrent.ScheduledFuture;
import org.junit.jupiter.api.Test;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.BooleanSupplier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ScheduledTaskTest {
    @Test
    void scheduledTaskRunsAfterDeadline() throws Exception {
        EmbeddedChannel channel = new EmbeddedChannel();
        AtomicInteger calls = new AtomicInteger();

        try {
            channel.eventLoop().schedule(
                calls::incrementAndGet, 20, TimeUnit.MILLISECONDS);

            waitAndRunScheduled(channel, () -> calls.get() == 1, 1000);

            assertEquals(1, calls.get());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void cancelledTaskDoesNotRun() throws Exception {
        EmbeddedChannel channel = new EmbeddedChannel();
        AtomicInteger calls = new AtomicInteger();

        try {
            ScheduledFuture<?> future = channel.eventLoop().schedule(
                calls::incrementAndGet, 40, TimeUnit.MILLISECONDS);

            assertTrue(future.cancel(false));

            Thread.sleep(60);
            channel.runScheduledPendingTasks();
            channel.runPendingTasks();

            assertEquals(0, calls.get());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    private static void waitAndRunScheduled(
            EmbeddedChannel channel, BooleanSupplier done,
            long timeoutMillis) throws Exception {
        long deadline = System.nanoTime()
            + TimeUnit.MILLISECONDS.toNanos(timeoutMillis);

        while (!done.getAsBoolean() && System.nanoTime() < deadline) {
            channel.runScheduledPendingTasks();
            channel.runPendingTasks();
            channel.checkException();

            // Short sleep for integration-style waiting; never use inside EventLoop.
            Thread.sleep(2);
        }

        channel.runScheduledPendingTasks();
        channel.runPendingTasks();
        channel.checkException();
    }
}
~~~

This pattern illustrates the principle. In the first test, the helper exits early once the condition is met rather than always waiting out the full timeout; passing a completion predicate keeps suite execution fast. The second test waits past the deadline and verifies the task did not execute.

For large test suites, avoid multi-second delays per test case. Extract deadline logic into components accepting a replaceable scheduler/clock, test logic with simulated time, and keep only a small set of integration tests using real timers to verify Netty wiring.

## 7. Testing idle events with `EmbeddedChannel`

A small probe helps observe events:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;

import java.util.ArrayList;
import java.util.List;

final class IdleEventProbe extends ChannelInboundHandlerAdapter {
    final List<IdleState> events = new ArrayList<>();

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object evt) throws Exception {
        if (evt instanceof IdleStateEvent) {
            events.add(((IdleStateEvent) evt).state());
        }
        ctx.fireUserEventTriggered(evt);
    }
}
~~~

Reader idle test:

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateHandler;
import org.junit.jupiter.api.Test;

import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertTrue;

class IdleStateHandlerTest {
    @Test
    void emitsReaderIdleEvent() throws Exception {
        IdleEventProbe probe = new IdleEventProbe();
        EmbeddedChannel channel = new EmbeddedChannel(
            new IdleStateHandler(30, 0, 0, TimeUnit.MILLISECONDS),
            probe
        );

        try {
            long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(1);

            while (!probe.events.contains(IdleState.READER_IDLE)
                    && System.nanoTime() < deadline) {
                channel.runScheduledPendingTasks();
                channel.runPendingTasks();
                channel.checkException();
                Thread.sleep(2);
            }

            channel.runScheduledPendingTasks();
            channel.runPendingTasks();

            assertTrue(probe.events.contains(IdleState.READER_IDLE));
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test verifies real event propagation through the pipeline. It uses real time with a short idle interval; avoid this technique for testing hundreds of cycles or long deadlines, as tests can become slow and sensitive to CI host scheduling.

### 7.1. Testing that reader activity resets idle timers

To verify that reads reset the counter:

1. Wait for the first `READER_IDLE` event.
2. Record the timestamp and send an inbound `ByteBuf` via `writeInbound`.
3. Read the message from the inbound queue and release its reference count properly.
4. Confirm the next event only appears after a fresh idle interval measured from that read.

Buffer handling example:

~~~java
ByteBuf inbound = Unpooled.buffer(1).writeByte(0x01);
channel.writeInbound(inbound);

ByteBuf received = channel.readInbound();
ReferenceCountUtil.release(received);
~~~

Never skip releasing messages in tests. `EmbeddedChannel` retains messages in its queues until read out or cleaned via `finishAndReleaseAll()`; forgetting to release buffers can leak reference-counted objects and pollute subsequent tests.

When asserting the timestamp of the second event, use a deadline with reasonable margin rather than asserting exact milliseconds. OS and CI timers have jitter; the goal is proving that the read reset the idle timer, not microsecond precision.

## 8. Testing read timeouts and request timeouts

### 8.1. Read timeout

`ReadTimeoutHandler` can be tested with `EmbeddedChannel` and a tail probe handler capturing exceptions:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class ExceptionProbe extends ChannelInboundHandlerAdapter {
    Throwable cause;

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        this.cause = cause;
        // Keep inside the probe for test assertions; do not propagate further.
    }
}
~~~

A test can place `new ReadTimeoutHandler(30, MILLISECONDS)` ahead of the probe, wait for the scheduled task to expire, run due tasks, and verify the exception is `ReadTimeoutException`. Also verify the channel closed per the handler's contract. In tests, do not call `channel.checkException()` before the probe captures the exception if the goal is keeping the exception on the probe for assertions.

### 8.2. Request timeout: testing both branches

A test suite for `RequestDeadlineTracker` should cover at least:

| Case | Action | Expected outcome |
| --- | --- | --- |
| Response before deadline | `track(id)` then `complete(id)` | Timer canceled, no timeout emitted |
| No response | `track(id)` then wait past deadline | Times out the matching ID |
| Response right at deadline | Run both response and timer in different orders | Request completes at most once |
| Same ID re-registered | Create new timer after old timer | Old timer does not time out new entry |
| Channel inactive | Close channel with pending requests | All timers canceled, pending items handled |
| Handler removed | Remove tracker from pipeline | No task continues retaining handler/channel |

For response/timeout races, tests must assert **at-most-once completion**. Do not assert which callback always wins when two events are close in time; what must be guaranteed is that the result is emitted only once and the pending map ends up empty.

### 8.3. Preventing late responses from completing new requests

If request IDs are reused too soon, a stale response can mistakenly match a new request. This is a protocol-level correlation bug that cannot be solved solely by canceling timers. Use sufficiently wide unique IDs, track generations/versions, and validate pending state when responses arrive.

## 9. Testing write and connect timeouts

### 9.1. Write timeout

A write timeout does not mean "the peer failed to process the request." It measures how long a write operation takes to complete at the Netty/transport layer. Causes of stalled writes include:

- Socket send buffers filling up because the peer reads slowly.
- Network or transport congestion.
- An application's outbound queue growing continuously.
- A write promise never completed due to a buggy custom handler breaking the pipeline.

Use `WriteTimeoutHandler` to test timeout handling paths, while real-socket integration tests with slow readers verify transport behavior. Monitor `Channel.isWritable()`, pending outbound bytes, and `ChannelPromise` completion to understand backpressure.

### 9.2. Connect timeout

Client configuration:

~~~java
Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
    .handler(clientInitializer);
~~~

The connect outcome is represented by a `ChannelFuture`. Tests must distinguish:

- Connect succeeded: channel becomes active.
- Connect refused immediately: future fails early.
- Connect failed to complete before deadline: future fails due to timeout.
- DNS resolution timeout (if using hostnames): may be a separate phase from TCP connect depending on the resolver.

`EmbeddedChannel` does not create TCP sockets, so it cannot prove `CONNECT_TIMEOUT_MILLIS` works with the OS kernel. Use a test server, controlled addresses/routes, or network fault injection in integration tests.

## 10. Timer lifecycle and cleanup

Timers can hold references to channels, handlers, requests, or payloads. Failing to cancel them on time can retain memory longer than needed or execute callbacks after business logic has finished.

Points to audit:

- **Response arrives:** cancel the request deadline.
- **Request canceled:** cancel the timer and complete pending state per contract.
- **Channel inactive:** fail/cancel all pending requests, cancel heartbeats and channel timers.
- **Handler removed:** cancel tasks owned by the handler.
- **Reconnect:** prevent tasks from an old channel from affecting a new channel.
- **Periodic scheduled tasks:** retain the future and cancel on stop; if a callback throws, define whether to stop or continue.
- **Payloads:** timers usually only need minimal ID/state; avoid capturing large messages inside lambdas unnecessarily.

Never call `cancel(false)` and assume the callback cannot run. If the callback has already begun, cancellation cannot recall in-flight work. Use pending/generation state so the callback verifies it still holds authority before completing a request or closing a channel.

## 11. Avoiding flaky tests and blocked EventLoop bugs

### 11.1. Why are timing tests flaky?

- CI runners under high CPU load cause delayed task execution.
- Using overly short deadlines right near timer resolution.
- Sleeping for the exact timeout duration and asserting immediately without running the scheduler.
- Failing to pump tasks with `runScheduledPendingTasks()`/`runPendingTasks()`.
- Prior tests leaving lingering tasks or unclosed channels.
- Sharing a stateful handler across multiple `EmbeddedChannel` instances.
- Assuming fixed callback ordering when responses and timeouts race.

How to improve stability:

1. Use a fake clock/scheduler for pure deadline logic.
2. Keep real Netty timer tests brief, but give polling waits and deadlines margins many times wider than the interval.
3. Poll on a completion condition rather than sleeping a fixed duration and assuming a callback ran.
4. Call `checkException()` to surface pipeline errors.
5. Close channels and release messages in `finally`.
6. Never share stateful handlers; create fresh instances per channel.
7. Avoid asserting exact timestamps; assert ordering relationships and reasonable bounds.

### 11.2. Delayed timers due to blocked EventLoops

If a handler calls `Thread.sleep`, `Future.get()`, synchronous DB queries, or heavy CPU work on the event loop, the scheduler cannot fire on schedule. Read idle, write idle, and request timeouts will all be delayed together.

A useful test is intentionally introducing a slow handler in an isolated test environment, observing event loop lag, and confirming timers must not be treated as hard real-time clocks. Then move blocking work to another executor and marshal results back onto the event loop via `ctx.executor().execute(...)`.

Never "fix" delayed timers by repeatedly shrinking timeout values. Find out why the scheduler is starved: blocked event loops, CPU saturation, oversized task queues, or an overloaded host.

## 12. Recommended test matrix

| Component | Minimum tests | Evidence to retain |
| --- | --- | --- |
| Scheduled task | Runs after deadline; canceled task does not run | Callback count, future status |
| Periodic task | Runs across multiple cycles; cancel stops future cycles | Execution count, channel state |
| IdleStateHandler | Reader/writer/all idle emit expected events | Event types, order, first/subsequent |
| Idle reset | Read/write activity refreshes idle timer | Intervals between events |
| ReadTimeoutHandler | Times out without reads; reads reset deadline | Exception, channel state |
| WriteTimeoutHandler | Write fails to complete within deadline | Promise, exception, channel state |
| Request deadline | Response cancels timer; correct ID times out | Pending count, callback count |
| Channel cleanup | Close/remove cancels tasks | No callbacks after cleanup |
| Connect timeout | Slow connect fails within deadline | Connect future and elapsed time |
| EventLoop responsiveness | Short callbacks do not delay other tasks | Event loop lag, task delay |

In CI, tag tests using real timers and monitor their execution time separately. Deadline logic tests using a fake clock can run much faster and more reliably.

## 13. Common mistakes and fixes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Timeout fires after response arrives | Forgot to cancel future or response failed to match correlation ID | Remove pending entry and cancel timer when matching response |
| Old timer times out new request | Reused ID and callback checked only the key | Capture pending state/generation; remove only matching entry |
| Idle event never reaches handler | Wrong pipeline order or handler fails to propagate user event | Order handlers properly; call `fireUserEventTriggered` |
| Unstable idle tests | Overly short timeouts, forgot to pump scheduled tasks | Increase margin, poll condition, clean up channel |
| Mass timer delays | EventLoop blocked or overloaded | Offload blocking work from event loop; measure event loop lag |
| Channel closed but tasks retain objects | Forgot to cancel futures in `channelInactive`/`handlerRemoved` | Clean up all handler-owned futures |
| Using `ReadTimeoutHandler` for RPC deadlines | Read timeout is per-channel, not per-request | Track individual timers per correlation ID |
| Using `EmbeddedChannel` to test TCP keepalive | `EmbeddedChannel` does not create OS sockets | Run integration tests on real sockets and target OS |

## 14. Practice exercises

### Exercise 1 — Scheduled tasks and cancellation

Create an `EmbeddedChannel`, schedule a task incrementing a counter after 50 ms. Write a test waiting for the task to run and verify the counter is 1. Create a second task and cancel it before the deadline; after running scheduled tasks, verify the counter does not increment. Ensure the channel is cleaned up in `finally`.

### Exercise 2 — Reader idle and reset

Attach `IdleStateHandler` with 100 ms reader idle and `IdleEventProbe`. Wait for the first event, send a simulated inbound buffer, and release the buffer after reading it from the inbound queue. Verify the next event is timed from the new read. Run the test repeatedly to evaluate CI stability.

### Exercise 3 — Ping/pong heartbeat

Build a handler that sends a ping on writer idle. Write tests with inbound pongs updating liveness state. Test three cases: timely pong, late pong, and missing pong. Verify only the missed-deadline case closes the channel, and events propagate properly if downstream pipeline handlers observe them.

### Exercise 4 — Request timeout race

Create a tracker for two requests with distinct IDs. Deliver a timely response for the first request and let the second expire. Re-register an ID in a separate test and prove the old timer callback cannot time out the new entry. Verify each request completes at most once.

### Exercise 5 — Blocked EventLoop

In an isolated test, create an intentionally slow callback and measure the delay incurred by another scheduled task on the same event loop. Move the slow work to a separate executor and compare. Do not run this blocking experiment inside normal parallel test suites if it disturbs other tests.

## 15. Takeaways

- Scheduled tasks run on the registered executor/event loop; callbacks must be short and non-blocking.
- `IdleStateHandler` emits reader, writer, or all idle events; events reflect only activity observed at that pipeline position.
- `ReadTimeoutHandler` is a channel-wide read timeout; request deadlines require separate timers per correlation ID.
- Responses, timeouts, cancellations, channel inactivity, and handler removal must all follow cleanup rules.
- `EmbeddedChannel` tests pipeline logic and due scheduled tasks; it does not replace real-socket TCP/kernel tests.
- `runScheduledPendingTasks()` does not advance simulated time; real timer tests must wait with forgiving deadlines.
- Races between responses and timeouts must guarantee at-most-once request completion.
- Blocked EventLoops delay timers; measure and address root causes in callbacks, queues, and executors.

## References

- Netty 4.1 API — `EventLoop`: https://netty.io/4.1/api/io/netty/channel/EventLoop.html
- Netty 4.1 API — `EmbeddedChannel`: https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html
- Netty 4.1 API — `IdleStateHandler`: https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html
- Netty 4.1 API — `IdleStateEvent`: https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateEvent.html
- Netty 4.1 API — `ReadTimeoutHandler`: https://netty.io/4.1/api/io/netty/handler/timeout/ReadTimeoutHandler.html
- Netty 4.1 API — `WriteTimeoutHandler`: https://netty.io/4.1/api/io/netty/handler/timeout/WriteTimeoutHandler.html
