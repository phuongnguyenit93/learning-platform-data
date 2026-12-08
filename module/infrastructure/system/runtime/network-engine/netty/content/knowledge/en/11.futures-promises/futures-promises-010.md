# Distinguishing Waiting Timeouts from Actual Task Cancellation

> **Chapter:** Futures and Promises  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous clients and servers with Netty using EventLoop, Channel, pipeline handlers, codecs, TCP/UDP; managing ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel testing, and avoiding blocking the EventLoop.

In Netty, **a Future wait timeout does not mean the task was cancelled**. When `future.await(100, TimeUnit.MILLISECONDS)` returns `false`, the only fact confirmed is that the caller waited up to 100 ms and the Future did not complete within that window. The socket may still be connecting, a worker may still be computing, a backend may still be committing a transaction, and a ByteBuf may still be inside the outbound pipeline.

Even `future.cancel(true)` is **not a forced stop command**: some Futures do not allow cancellation, some tasks are already running, and some side effects cannot be reversed. You must distinguish **caller wait timeout**, **Future/Promise outcome**, **cancellation request**, **resources actually stopped**, and **business response from the peer**.

Example: an API gateway waits on a backend for at most 200 ms, then returns a timeout to the client. The backend finishes after 800 ms and writes to the database. If the gateway automatically retries without an idempotency key, the same operation can execute twice. Wait expiration never proves the backend stopped.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish Netty's `Future<V>`, `Promise<V>`, `ChannelFuture`, and `ChannelPromise`.
2. Accurately understand `await(timeout)`, `get(timeout)`, `sync()`, listeners, and terminal states.
3. Explain the limits of `cancel(boolean)` and `setUncancellable()` on tasks, sockets, and side effects.
4. Design separate timeouts for connect, write, read, TLS handshake, and business outcomes.
5. Distinguish cancelling a timer, cooperatively cancelling a worker, aborting a Channel, and stopping waiting on a request.
6. Guarantee a single terminal outcome when timeout and completion happen concurrently.
7. Manage ByteBuf/reference counting, late responses, retries, backpressure, and keep the EventLoop unblocked.
8. Test timeout/cancellation cases in Java and `EmbeddedChannel`.

## 2. Five State Layers That Must Not Be Equated

| Layer | What Is Confirmed | What Is **Not** Confirmed |
| --- | --- | --- |
| **Wait timed out** | The caller stopped waiting after the deadline. | That the task or I/O stopped. |
| **Future completed** | Future is in success, failure, or cancelled state. | That the peer received and processed the request. |
| **Cancellation accepted** | Future transitioned to cancelled or cancel request was recorded. | That the worker stopped every step or bytes never hit the wire. |
| **Resources stopped** | Worker exited; timer no longer runs; Channel closed or stream reset. | That side effects were rolled back. |
| **Business outcome confirmed** | Protocol/application ACK or transaction has a clear final state. | That every downstream system synchronized immediately if the protocol does not guarantee it. |

~~~mermaid
sequenceDiagram
    participant Caller
    participant Future
    participant Task
    participant Backend
    Caller->>Task: Start request
    Caller->>Future: await(100 ms)
    Note over Caller,Future: 100 ms elapsed, Future still pending
    Future-->>Caller: false
    Note over Task,Backend: No automatic cancellation issued
    Task->>Backend: Continues processing
    Backend-->>Task: Completes
    Task->>Future: Complete success (if still pending)
~~~

**Principle:** **A thread stopping its wait** is different from **a task stopping execution**; a failed Future is different from **a closed connection**.

## 3. Future and Promise in Netty

| API | Who Uses It? | Key Methods |
| --- | --- | --- |
| `io.netty.util.concurrent.Future<V>` | Consumer observing async results. | `isDone()`, `isSuccess()`, `isCancelled()`, `cause()`, `getNow()`, `await(...)`, `sync()`, `addListener(...)`, `cancel(...)`. |
| `Promise<V>` | Producer completing the Future. | `setSuccess`, `trySuccess`, `setFailure`, `tryFailure`, `setUncancellable`. |
| `ChannelFuture` | Tracks the result of a Channel operation. | bind/connect/write/close outcomes, `channel()`, listeners. |
| `ChannelPromise` | Channel-bound Promise, normally forwarded by outbound handlers. | `trySuccess()`, `tryFailure(cause)`, `setUncancellable()`. |
| `io.netty.util.concurrent.ScheduledFuture<V>` | Tracks a task scheduled on an EventExecutor. | `cancel`, `isCancelled`, future completion. |

`Promise` is also a `Future`: the producer side gains completion methods, while the consumer side normally only needs a Future reference. A `ChannelFuture` from `ctx.writeAndFlush(msg)` reflects the write **managed by Netty**, not that the remote peer read, validated, or committed `msg`.

### Terminal States of a Future

~~~text
                      PENDING
                    /    |    \
                   v     v     v
               SUCCESS FAILURE CANCELLED
                      (terminal)
~~~

Once a Future is terminal, it cannot transition to another outcome. In a race between timeout and completion, `trySuccess(...)` and `tryFailure(...)` return a boolean showing which branch won. By contrast, `setSuccess(...)` or `setFailure(...)` may throw if the Promise is already complete. Never write "if `!isDone()` then `setSuccess()`" without controlling races between those two actions.

**Specifically:** A Future marked cancelled is **the state of the Future object**. It does not prove side effects were cancelled in the kernel, a worker, a database, or a remote peer.

## 4. await(timeout), get(timeout), sync, and Listeners

| API | How It Works | On Expiration | Does It Cancel the Task? |
| --- | --- | --- | --- |
| `future.await(timeout, unit)` | Waits up to a duration for Future to be done; interruptible. | Returns `false` if not done yet. | **No**. |
| `future.awaitUninterruptibly(timeout, unit)` | Bounded wait without exiting on interrupt. | Returns `false` if not done yet. | **No**. |
| `future.get(timeout, unit)` | Waits for result per Java Future. | Throws `TimeoutException`; once done may throw `ExecutionException`/`CancellationException`. | **No**. |
| `future.await()` | Waits until done without rethrowing failure cause. | No timeout. | **No**. |
| `future.sync()` | Waits until done and rethrows failure cause. | No timeout. | **No**. |
| `future.addListener(...)` | Registers callback when done. | Does not block registrant. | **No**, unless the listener actively requests cancellation. |
| `future.isDone()` / `getNow()` | Non-blocking check. | Not applicable. | **No**. |

If `await(...)` returns `true`, the Future is only confirmed **done**, not necessarily successful; check `isSuccess()`, `isCancelled()`, or `cause()`. If `await(...)` returns `false`, the Future may complete right afterward because waiting and execution occur on separate threads.

### Standalone Example: Wait Expires, Task Continues

Example using Netty `DefaultEventExecutor`. All waits run on the **main thread**; never wait inside an EventLoop:

~~~java
import io.netty.util.concurrent.DefaultEventExecutor;
import io.netty.util.concurrent.Promise;
import java.util.concurrent.TimeUnit;

public final class WaitTimeoutIsNotCancel {
    public static void main(String[] args) throws InterruptedException {
        DefaultEventExecutor executor = new DefaultEventExecutor();
        try {
            Promise<String> result = executor.newPromise();
            executor.schedule(
                () -> result.trySuccess("Late result"),
                250, TimeUnit.MILLISECONDS
            );

            boolean doneWithin30Ms = result.await(30, TimeUnit.MILLISECONDS);
            System.out.println("Done within 30 ms? " + doneWithin30Ms);
            System.out.println("Future pending? " + !result.isDone());

            // Wait again only on main thread to illustrate the late result.
            result.sync();
            System.out.println("Final result: " + result.getNow());
        } finally {
            executor.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

`await(30 ms)` normally returns `false` while completion is scheduled at 250 ms. Afterward, the Future still succeeds. This is a **wait timeout**—no `cancel()` was called. Scheduler precision depends on machine load; this illustrates **semantics**, not millisecond benchmarking.

## 5. cancel(boolean): Cancellation Request, Not a Kill Command

`cancel(boolean mayInterruptIfRunning)` returns an outcome per the Future's cancellation contract. It can transition the Future to cancelled if still allowed, yet **does not guarantee** stopping workers or rolling back I/O operations.

| Scenario | Likely Outcome |
| --- | --- |
| Future still pending and cancellable | `cancel(...)` may return `true`; listeners are notified of cancelled state. |
| Future already success/failure/cancelled | Cancel usually cannot alter terminal state; returns `false`. |
| Producer already called `setUncancellable()` | Cancel is rejected. |
| Scheduled task not yet started | Successful cancel can prevent the timer callback from running. |
| Worker already running | Worker must cooperate to stop; some side effects may have already occurred. |
| Connect/write already in transport | Cancelling Future does not guarantee retracting bytes or socket operations. |

`mayInterruptIfRunning=true` does not mean "kill thread." With `java.util.concurrent.FutureTask`, it may request an interrupt; application code must check interruption or a cancellation token to exit cleanly. With Netty Futures/Promises, behavior depends on the executor and I/O phase; **never assume an event loop handler is forcibly terminated**.

### Promise.setUncancellable

~~~java
// Illustrating inside a class with EventExecutor executor:
Promise<String> p = executor.newPromise();
boolean accepted = p.setUncancellable();
if (accepted) {
    p.trySuccess("OK");
}
~~~

`setUncancellable()` protects the **result state** against cancellation; it does not keep a worker running forever or create a deadline. Some I/O ChannelPromises become uncancellable once past the cancellable stage; never write code assuming `ChannelFuture.cancel(false)` always returns `true`.

## 6. Marking a Promise Failed Does Not Cancel the Underlying Work

~~~java
// Inside an asynchronous coordinator class:
boolean won = responsePromise.tryFailure(
    new java.util.concurrent.TimeoutException("Deadline expired")
);
if (won) {
    System.out.println("Published TIMEOUT outcome");
}
~~~

`won==true` only proves the timeout won authority to complete **responsePromise**. If a worker is still computing or a backend is still committing, they may continue. Depending on the application, emit a **separate cancellation signal**, cancel scheduled tasks, cancel worker Futures, or close the Channel.

**Never arbitrarily fail a real write's `ChannelPromise` just to represent a business timeout.** ChannelPromise is used by the transport and outbound handlers to coordinate ownership and message completion. If a deadline belongs to an HTTP/TCP request, use a **separate Promise or state for the request**, never hijack a Promise managed by the I/O pipeline.

### Timeout and Success Racing

~~~text
worker done --------------+
                         +--> trySuccess(result) / tryFailure(timeout)
deadline arrives --------+    only ONE branch gets completion authority
~~~

If the worker wins, cancel the timer so the timeout branch sends no extra response. If the timer wins, ignore the late completion and clean up associated resources. `isDone()` + `setSuccess()` cannot substitute for an atomic update when two callbacks run on two threads.

## 7. ScheduledFuture: Cancelling a Timer Differs from Cancelling a Worker

Netty lets you schedule tasks via `ctx.executor().schedule(...)`:

~~~java
import io.netty.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

// Inside a callback with ChannelHandlerContext ctx:
ScheduledFuture<?> timeoutTask = ctx.executor().schedule(() -> {
    System.err.println("Deadline reached");
}, 500, TimeUnit.MILLISECONDS);

// If request completes before deadline:
timeoutTask.cancel(false);
~~~

If cancel succeeds **before the task starts**, the timeout callback does not run. If the callback has already begun, cancel may arrive too late; never assume `cancel(true)` can interrupt a handler occupying the EventLoop without side effects.

~~~text
timeoutTask.cancel(false)     -> Requests cancelling the TIMER
workerFuture.cancel(true)     -> Requests cancelling the WORKER (best effort)
channel.close()               -> Requests closing the SOCKET / CHANNEL
future.await(100 ms)          -> Only a bounded wait in the CALLER
~~~

Timer and worker are **two independent resources**. Cancelling the timer after the worker finishes does not cancel the worker; cancelling the worker on timeout does not cancel the timer unless you explicitly do so.

## 8. Cancelling a Real Worker Requires Cooperative Mechanisms

When using an `ExecutorService` outside Netty, `Future.cancel(true)` can request interrupting the thread, yet the worker must cooperate and clean up resources on all branches.

~~~java
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

// Illustrating in a coordinator class with ExecutorService workerPool and ctx:
AtomicBoolean stopRequested = new AtomicBoolean(false);

Future<?> work = workerPool.submit(() -> {
    for (int part = 0; part < 1000; part++) {
        if (stopRequested.get() || Thread.currentThread().isInterrupted()) {
            return; // Cooperatively stop at checkpoint.
        }
        processSmallPart(part); // Application logic, must not block indefinitely.
    }
});

ctx.executor().schedule(() -> {
    stopRequested.set(true);
    boolean accepted = work.cancel(true);
    System.out.println("Future accepted cancel? " + accepted);
}, 500, TimeUnit.MILLISECONDS);
~~~

`workerPool` and `processSmallPart(...)` are supplied by the application. The snippet illustrates issuing a cancel signal and is **not** a standalone Java class. The task must check the token/interruption frequently enough; when using external blocking libraries, also understand **that library's own** timeout and cancel APIs.

A worker stopping after a database commit does not undo that row. For transactions, use idempotency keys, proper transaction boundaries, or compensation. **Never** call `workerPool.shutdownNow()` or `EventLoopGroup.shutdownGracefully()` just to cancel a single request, as they may serve many other Channels.

## 9. TCP Connect: Bounded Waiting Differs from Netty's Connect Timeout

~~~java
Bootstrap client = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
    .handler(new ClientInitializer());

ChannelFuture connectFuture = client.connect(remoteAddress);
connectFuture.addListener((ChannelFutureListener) f -> {
    if (f.isSuccess()) {
        System.out.println("TCP connected");
    } else {
        System.err.println("Connect failed/cancelled: " + f.cause());
        f.channel().close();
    }
});
~~~

This is a **configuration snippet**: `group`, `ClientInitializer`, and `remoteAddress` must be provided by the application. Distinguish:

- `CONNECT_TIMEOUT_MILLIS` is the **connect-operation timeout** managed by Netty, not a wait timeout on a thread calling `await(...)`.
- If a caller calls `connectFuture.await(100, MILLISECONDS)` and it expires, the connect **may still continue** and succeed later.
- `connectFuture.cancel(false)` succeeds only if I/O and Future state still allow it. Never infer from `true` that all side effects vanished.
- If the Channel exists solely for that connect attempt and you truly want to abort, **close the Channel** per policy and observe close future. Closing is asynchronous and does not roll back earlier data.
- TCP connect success **does not** prove TLS handshake success. Use `SslHandler.handshakeFuture()`/a separate handshake timeout before sending TLS-protected data.

Never call `connectFuture.sync()/await()/get()` inside an EventLoop callback. Use listeners and deadline tasks. Bounded waiting on `main`/lifecycle threads **can** be valid, though it is not the preferred async model.

## 10. Writing Data: Future Timeout Does Not Retract Bytes on the Wire

~~~java
// Inside handler:
ChannelFuture writeFuture = ctx.writeAndFlush(payload);
writeFuture.addListener((ChannelFutureListener) f -> {
    if (!f.isSuccess()) {
        System.err.println("Write error: " + f.cause());
    }
});
~~~

After `writeAndFlush`, data may already have moved to outbound handlers, the kernel, or the peer. If the caller's wait expires:

1. `writeFuture.await(50 ms)` returning `false` does not make the message disappear.
2. `writeFuture.cancel(false)` does not guarantee retracting sent bytes or cancelling partial I/O.
3. `ctx.close()` requests closing the Channel, yet the peer **may still have received** part or all of the message.
4. `writeFuture.isSuccess()` does not prove the peer decoded, authenticated, or committed the request.

**ByteBuf ownership:** once a reference-counted `payload` is passed to `ctx.writeAndFlush(...)`, the caller **must never `release()` that same reference** just because of a timeout. Ownership transferred to the outbound pipeline. If the application needs its own copy, copy or `retain()` **before handing it off**, then release your separate reference per rules.

Netty's `WriteTimeoutHandler` can watch writes taking too long and, per its implementation policy, fire `WriteTimeoutException` and close the Channel. That is **handler behavior**, not `await(timeout)` semantics. Likewise, `ReadTimeoutHandler` enforces read-timeout policy while `IdleStateHandler` primarily emits `IdleStateEvent`; do not treat every occurrence of the word "timeout" as the same kind of cancellation.

## 11. Async Pattern with Deadline: Response Times Out While Worker Is Not Yet Cancelled

Suppose a TCP server receives a `String` line and offloads computation to an `ExecutorService`. Requirement: respond within **300 ms**, never block the EventLoop, and never send **two responses** if the worker finishes right as the deadline hits.

The complete handler below intentionally simulates a slow 500 ms worker to demonstrate clearly: **the application can report timeout while the worker still runs to completion**.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

final class TimedLineHandler extends SimpleChannelInboundHandler<String> {
    private final ExecutorService workers;

    TimedLineHandler(ExecutorService workers) {
        this.workers = workers; // Shared executor owned by application.
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        AtomicBoolean completed = new AtomicBoolean(false);

        ScheduledFuture<?> timeout = ctx.executor().schedule(() -> {
            if (completed.compareAndSet(false, true)
                    && ctx.channel().isActive()) {
                ctx.writeAndFlush("ERR:TIMEOUT\n");
            }
        }, 300, TimeUnit.MILLISECONDS);

        try {
            workers.execute(() -> {
                final String response;
                try {
                    // Simulates slow I/O on WORKER only, never EventLoop.
                    Thread.sleep(500);
                    response = "OK:" + request.toUpperCase(Locale.ROOT) + "\n";
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    post(ctx, timeout, completed, "ERR:INTERRUPTED\n");
                    return;
                } catch (RuntimeException failure) {
                    post(ctx, timeout, completed, "ERR:WORKER\n");
                    return;
                }
                post(ctx, timeout, completed, response);
            });
        } catch (RejectedExecutionException rejected) {
            if (completed.compareAndSet(false, true)) {
                timeout.cancel(false);
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush("ERR:BUSY\n");
                }
            }
        }
    }

    private static void post(ChannelHandlerContext ctx,
                             ScheduledFuture<?> timeout,
                             AtomicBoolean completed,
                             String response) {
        try {
            ctx.executor().execute(() -> {
                if (completed.compareAndSet(false, true)) {
                    timeout.cancel(false);
                    if (ctx.channel().isActive()) {
                        ctx.writeAndFlush(response);
                    }
                }
                // Losing branch: late result => do not send another response.
            });
        } catch (RejectedExecutionException shuttingDown) {
            // EventLoop already stopped: cannot send response.
            // String needs no release; ByteBuf would require explicit cleanup.
        }
    }
}
~~~

To use this handler, create an application-owned `ExecutorService` **with bounded concurrency and queue**, and add `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder`, and **one `TimedLineHandler` per Channel** inside `ChannelInitializer`. When shutting down the application, stop accepting new requests, drain/cancel jobs, and shut down the executor and EventLoopGroups according to ownership.

**Intentional limitations of the example:**

- `completed` ensures either the timer or worker wins the right to reply; `ctx.channel().isActive()` avoids writing to a closed Channel.
- After 300 ms, timeout is sent yet `Thread.sleep(500)` **keeps running** in the worker. The code **does not cancel the worker Future** in order to highlight the difference.
- If the Channel closes before the deadline, the timer still fires without writing. Production should **track and cancel timers and workers** in `channelInactive` instead of holding thousands of useless tasks.
- If the worker pool uses an unbounded queue, timing out responses does not stop the queue from growing. Add admission control, backpressure, and metrics for workers still active after timeout.
- The code uses `String` only to avoid holding `ByteBuf` across callbacks; when doing async work with `ByteBuf`, copy/retain first and release on every branch.
- If one Channel receives multiple concurrent requests, async results may arrive **out of order**. Where the protocol requires ordered replies, add sequence/request IDs and ordering logic rather than relying solely on per-request terminal flags.

## 12. Upgrade: Real Cancellation Requires State and Cleanup

To actually reduce worker load after a deadline, each request also needs:

1. A **cancellation token** observable by the worker, such as `AtomicBoolean stopRequested`.
2. A `java.util.concurrent.Future<?>` returned by `ExecutorService.submit(...)`, so `cancel(true)` can be requested.
3. A terminal state for the response so late completions never emit extra replies.
4. A timeout `ScheduledFuture<?>` to cancel if the result arrives in time.
5. Cleanup on Channel close, handler removal, task rejection, or worker completion.

~~~java
// Illustrating upgrade in a request coordinator layer:
AtomicBoolean stopped = new AtomicBoolean(false);
AtomicBoolean completed = new AtomicBoolean(false);

java.util.concurrent.Future<?> worker = workers.submit(() -> {
    while (hasMoreWork()) {
        if (stopped.get() || Thread.currentThread().isInterrupted()) {
            return;
        }
        processSmallPart(); // Work must have cancellation checkpoints.
    }
    // Dispatch result to ctx.executor() and complete only if winning completed.
});

ScheduledFuture<?> timer = ctx.executor().schedule(() -> {
    if (completed.compareAndSet(false, true)) {
        stopped.set(true);
        worker.cancel(true); // Best effort.
        if (ctx.channel().isActive()) {
            ctx.writeAndFlush("ERR:TIMEOUT\n");
        }
    }
}, 300, TimeUnit.MILLISECONDS);
~~~

`hasMoreWork` and `processSmallPart` are application logic. This second snippet **is not a standalone handler**: you must still store `timer` in state so the success branch cancels it, handle submit-vs-schedule races, clean up on Channel close, and handle all exceptions. Both success and timeout outcomes must go through the same atomic/serialized state mechanism.

**Never call `workerPool.shutdownNow()` or `EventLoopGroup.shutdownGracefully()` to cancel one request.** Those are shared resources; doing so can break all other active connections.

### Why Is a Cancelled Future Still Not Enough?

With Java executors, `cancel(true)` can make the Future report `isCancelled()==true` even while the worker **has not yet exited**. The worker must check interruption/tokens and pass through `finally` before resources are reclaimed. With external databases/clients, know whether their APIs support cancelling queries or RPCs; Java cancellation does not automatically propagate across the whole dependency chain.

## 13. Overall Deadline and Per-Stage Timeouts

A network request may include:

~~~text
client → TCP connect → TLS handshake → encode/write
       → await backend → read/decode → business ACK
~~~

Do not give every stage and every retry a **full timeout** and add them up indefinitely. For a 1,000 ms overall SLA, consider budgeting 200 ms connect, 200 ms TLS, 500 ms response, and the remainder for cleanup; each stage's cap must fit the **remaining deadline**.

To measure elapsed time within the same process, prefer monotonic `System.nanoTime()` over wall-clock time:

~~~java
long startNanos = System.nanoTime();
long budgetNanos = TimeUnit.MILLISECONDS.toNanos(1000);

// Before each step (same process):
long elapsed = System.nanoTime() - startNanos;
long remaining = budgetNanos - elapsed;
if (remaining <= 0) {
    // Stop waiting; apply timeout and cancellation policy.
}
~~~

In distributed systems, account for clock skew across hosts when propagating deadlines. You can transmit the **remaining budget** and/or a protocol-compliant contract deadline. Even an accurate deadline never rolls back work the backend executed before receiving cancellation.

## 14. Closing the Channel Is Not Always the Right Way to Cancel One Request

| Architecture | Reaction to a Request Timeout |
| --- | --- |
| Dedicated TCP Channel serving **one** request | May close Channel to abort connection if policy allows; still does not undo already-sent side effects. |
| TCP connection with sequential/pipelined requests | Consider protocol state and other pending requests; close affects the entire connection. |
| HTTP/2 multiplexing multiple streams | Prefer cancelling/resetting **that specific stream** per protocol/API when feasible; closing Channel impacts other streams. |
| Shared UDP `DatagramChannel` for many requests | Cancel pending request and registry entry; no need to close the UDP socket. |
| Shared `EventLoopGroup` / `ExecutorService` | Cancel **the request's** token/Future; owner manages group/pool shutdown. |

For protocols lacking a cancel message, the right approach may be to **stop waiting and discard late results**, combining a timeout registry, request IDs, and idempotency. Never assume `ChannelFuture.cancel(...)` automatically emits a business-level cancel command understood by the peer.

### Late Responses and Request IDs

Suppose a request has ID `42`:

1. Client registers `42 → PendingRequest` with a deadline.
2. When timeout wins, the registry removes `42`, the request's Future terminates with TIMEOUT, and the worker is asked to stop (if supported).
3. The backend may still send `response(42)` afterward.
4. The handler receives the late response, finds no pending request, and must **safely ignore/record metric and release payload**, without completing the Future a second time.
5. On retry, use correlation IDs and idempotency keys to avoid mixing up responses or committing twice.

Never reuse IDs too early while an old response might still be in flight on the connection; size the ID scope and lifecycle appropriately.

## 15. ByteBuf: Timeouts Do Not Change Ownership

~~~text
Inbound ByteBuf enters pipeline
    |
    +-- forward -> next handler owns processing
    +-- consume -> consuming handler must release
    +-- async   -> copy or retain BEFORE callback returns
                  then release worker's reference on every branch

Outbound ByteBuf passed to ctx.writeAndFlush(...)
    |
    +-- outbound pipeline/transport receives ownership
    +-- caller await times out -> DO NOT release handed-off reference again
    +-- close Channel -> I/O resources handled per lifecycle;
                         application remains responsible for buffers it still holds
~~~

**Before requesting cancellation**, check clearly: was the task submitted yet, who holds the `ByteBuf` reference, which `finally` releases if the worker is interrupted, can a late result still carry a payload needing release, and is the Channel still open for writes?

`SimpleChannelInboundHandler<ByteBuf>` auto-releases inbound buffers after `channelRead0` by default. If a worker needs it after the callback returns, `retain()` or copy before returning. With `String` after a codec, there is no reference-counted ByteBuf to track, yet memory consumed by async task queues still must be bounded.

## 16. EmbeddedChannel: Failing a Promise Does Not Close the Channel

`EmbeddedChannel` lets you verify Future/Promise logic, pipelines, and scheduled tasks without real sockets. This example distinguishes **failing an application Promise** from **closing the Channel**, while proving an unstarted scheduled task can be cancelled:

~~~java
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class TimeoutVersusCancellationTest {
    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel();
        try {
            // Artificial promise describing an application request outcome,
            // NOT bound to an actual write managed by the transport.
            ChannelPromise result = channel.newPromise();
            if (result.isDone()) {
                throw new AssertionError("New Promise must be pending");
            }

            boolean changed = result.tryFailure(
                new TimeoutException("Application deadline"));
            if (!changed || result.isSuccess() || !result.isDone()) {
                throw new AssertionError("Future did not report timeout");
            }
            if (!channel.isOpen()) {
                throw new AssertionError(
                    "Failing a Promise must not auto-close Channel");
            }

            AtomicBoolean ran = new AtomicBoolean(false);
            ScheduledFuture<?> timer = channel.eventLoop().schedule(
                () -> ran.set(true), 1, TimeUnit.HOURS);
            boolean cancelled = timer.cancel(false);

            channel.runScheduledPendingTasks();
            if (!cancelled || !timer.isCancelled() || ran.get()) {
                throw new AssertionError("Timer cancellation failed");
            }
            System.out.println("Promise failure != Channel close: PASS");
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

The test intentionally **avoids blocking waits** from an EventLoop. `tryFailure` publishes an error on the application Promise with no I/O to cancel; `timer.cancel(false)` cancels a still-pending scheduled task. This **does not prove** you can abort kernel connect/write, interrupt blocking workers immediately, cancel database transactions, or roll back peers. Those require integration tests against real transports and backends.

### Additional Tests Worth Adding

1. Future wait times out, then later completes successfully.
2. Worker returns result before deadline: timer cancelled, single success response.
3. Deadline arrives before worker: single TIMEOUT response, late result ignored.
4. Timer and worker arrive nearly simultaneously: no double-completion or double-release.
5. Worker encounters `RejectedExecutionException` or EventLoop shuts down before callback runs.
6. Cancel task before/after start: measure actual freed resources, not merely `isCancelled()`.
7. Channel closes while outbound ByteBufs remain; check refCnt, leak detector, and pending requests.

## 17. Common Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Caller times out yet worker still burns CPU | Only `await/get` timed out or Promise failed without asking worker to stop. | Use cancellation token, bound pool/queue, monitor active workers after timeout. |
| `cancel(true)` returns `true` yet side effects still occurred | Task committed earlier, ignored interrupts, or I/O cannot roll back. | Cooperative cancellation, idempotency keys, and transaction policies. |
| `cancel(...)` returns `false` | Future already terminal or uncancellable. | Inspect `isDone/isCancelled/isSuccess/cause` and apply fallback policy. |
| Both timeout and success emit responses | Timer/worker completed independently without terminal state. | `trySuccess/tryFailure` or `AtomicBoolean.compareAndSet`. |
| `IllegalStateException` on Promise success | Used `setSuccess` after timeout called `setFailure`. | Use `try...` and clean up losing branch. |
| `BlockingOperationException` or EventLoop stalled | Called `await/sync/get` inside EventLoop callback. | Listeners, schedulers, and offloading blocking I/O. |
| `ByteBuf` leak when task cancelled | Retained buffer yet forgot release on exception/rejection. | Clear ownership, release in `finally`/cancellation cleanup. |
| `IllegalReferenceCountException` after write timeout | Caller released buffer already handed to `writeAndFlush`. | Never reclaim ownership arbitrarily; copy/retain before writing if needed. |
| One request timeout closes all connections | Handler closed shared Channel/group/pool at wrong scope. | Match cancellation scope to request, stream, connection, and owner. |
| Retries cause duplicate writes | Caller timed out while backend still committed. | Idempotency, deduplication, and correlation IDs. |
| Late response corrupts next request | Reused request IDs or failed to clean pending registry. | Scoped IDs, terminal states, and late-response handling. |
| Total timeout exceeds SLA | Reset full timeout per stage/retry. | End-to-end deadline with remaining budget. |
| TCP connect succeeds yet TLS times out | Conflated connect timeout with handshake timeout. | Separate deadlines for TCP and `SslHandler`. |
| Task rejected after shutdown | Completion posted to stopped EventLoop. | Track lifecycle, catch rejections, clean up responses/buffers. |

## 18. Design and Operations Checklist

Before implementing Future/Promise timeouts, determine:

1. **Whose deadline?** Caller, connect, TLS, write, or business request? Is there an overall deadline?
2. **Which producer completes the Promise?** How many completion sources can race, and who holds terminal authority?
3. **What does timeout announce?** Return error response, mark Promise failed, cancel task, or close socket?
4. **Can the underlying work stop?** Timers, workers, databases, HTTP/2 streams, and TCP sockets have different mechanisms.
5. **How far have side effects gone?** Bytes sent, committed, events published—can we retry idempotently?
6. **Who cleans up?** ScheduledFutures, worker tokens, pending registries, ByteBufs, Channels, and executors each have an owner.
7. **How are late results handled?** Never complete the Future twice; release payloads and measure late responses.
8. **What metrics are needed?** Timeout rate by stage, workers still running after timeout, pending queues, p99 latency, leak detector, and Channel state.

| Metric | Meaning |
| --- | --- |
| Timeout count by stage | Which stage is consuming the budget? |
| Workers still active after deadline | Does timeout only report error or actually stop tasks? |
| Late responses / double-completion attempts | Are there races or uncleaned registries? |
| p95/p99 connect, TLS, write, and response | Pinpoint bottlenecks and allocate deadlines. |
| `Channel.isWritable()`, pending outbound | Detect backpressure and queue growth on slow clients. |
| Direct memory / ByteBuf leak reports | Verify cleanup on timeout/rejection/close. |

## 19. Practice Exercises and Self-Check Questions

**Exercise A — Wait timeout does not cancel:** Run `WaitTimeoutIsNotCancel` and compare `await(30 ms)` vs. `await(500 ms)`. Register a listener to observe when the Promise actually succeeds.

**Exercise B — Cancelling a timer:** Schedule a task on `DefaultEventExecutor` or `EmbeddedChannel`, cancel before the deadline, and verify it never runs. Contrast with cancelling after the callback has started to explain cancellation limits.

**Exercise C — Cooperative worker:** Write a worker computing across many small chunks. When the deadline hits, set an `AtomicBoolean` and call `Future.cancel(true)`. Measure **how many chunks actually executed** rather than only `isCancelled()`.

**Exercise D — Completion race:** Simulate a worker finishing before, right near, and after the deadline. Use `trySuccess/tryFailure` or a terminal flag to prove exactly one outcome and full cleanup occur.

**Exercise E — Connect:** Set `CONNECT_TIMEOUT_MILLIS` larger than the caller's wait limit. Verify caller timeout does not automatically cancel connect; try closing the Channel dedicated to that attempt and observe its close future.

**Exercise F — ByteBuf write:** Using a slow-reading TCP client, hold the write Future on a thread **outside the EventLoop** with a bounded wait. Do not release the buffer already passed to write; observe the future, watermarks, and ByteBuf leak detector.

**Exercise G — Idempotent retry:** Backend commits after the gateway times out. Add correlation IDs and idempotency keys to ensure retries create no duplicate side effects; define a policy for late responses.

### Quick Check Questions

1. **Does `await(timeout)==false` mean the task was cancelled?** No, only the waiter timed out.
2. **Does `get(timeout)` automatically call `cancel` when throwing TimeoutException?** No.
3. **Does `cancel(true)` guarantee the worker stops immediately?** No; tasks must cooperate and confirm cleanup.
4. **Does `tryFailure(new TimeoutException())` cancel a backend RPC?** No, it only completes the corresponding Promise.
5. **When timer and worker race to complete, what should be used?** `trySuccess/tryFailure` or an atomic terminal state.
6. **Why not call `await/sync/get` inside an EventLoop?** It can block the I/O execution thread, causing deadlock or `BlockingOperationException`.
7. **Does cancelling a timer cancel the worker?** No, they are distinct Futures/resources.
8. **Does `ChannelFuture` write success mean the peer committed?** No, a business ACK is needed.
9. **When one HTTP/2 stream times out, should you always close the entire TCP Channel?** No, depends on protocol; prefer cancelling the individual stream where appropriate.
10. **If a write caller times out, may it manually release the ByteBuf already handed to Netty?** No.
11. **Does TCP connect success mean TLS handshake success?** No; observe `SslHandler` separately.
12. **If the backend already committed, how do you retry safely?** Idempotency keys/correlation and an appropriate retry policy.

**Completion criteria:** You can distinguish caller wait timeouts, Future cancellation, workers actually stopping, Channel closure, and business ACKs; you can write deadline mechanisms without blocking the EventLoop, avoid sending duplicate responses, and clean up ByteBufs/timers/workers on timeout, completion, and shutdown branches.

## 20. References

- [Netty 4.2 — `Future<V>`](https://netty.io/4.2/api/io/netty/util/concurrent/Future.html): `await`, `sync`, `addListener`, `cancel`, `isSuccess`, `isCancelled`, and `getNow`.
- [Netty 4.2 — `Promise<V>`](https://netty.io/4.2/api/io/netty/util/concurrent/Promise.html): `trySuccess/tryFailure`, `setUncancellable`.
- [Netty 4.2 — `ChannelFuture`](https://netty.io/4.2/api/io/netty/channel/ChannelFuture.html), [`ChannelPromise`](https://netty.io/4.2/api/io/netty/channel/ChannelPromise.html): I/O outcomes and listeners.
- [Netty 4.2 — `EventExecutor`](https://netty.io/4.2/api/io/netty/util/concurrent/EventExecutor.html) and [`ScheduledFuture`](https://netty.io/4.2/api/io/netty/util/concurrent/ScheduledFuture.html): scheduling/cancelling tasks.
- [Netty 4.2 — `ChannelOption`](https://netty.io/4.2/api/io/netty/channel/ChannelOption.html): `CONNECT_TIMEOUT_MILLIS`.
- [Netty 4.2 — `WriteTimeoutHandler`](https://netty.io/4.2/api/io/netty/handler/timeout/WriteTimeoutHandler.html), [`ReadTimeoutHandler`](https://netty.io/4.2/api/io/netty/handler/timeout/ReadTimeoutHandler.html), [`IdleStateHandler`](https://netty.io/4.2/api/io/netty/handler/timeout/IdleStateHandler.html): pipeline deadlines/timeouts.
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html): pipeline and scheduling tests.
- [Java 17 — `java.util.concurrent.Future`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): `get(timeout)`, `cancel`, `isCancelled`.

> **Principle to remember:** **A wait timeout does not cancel the task; a cancelled Future does not prove I/O or business work stopped.** When genuinely stopping work, pick the right mechanism for the target (timer, worker, Channel, stream, or request), coordinate terminal state, clean up ByteBufs, and ensure retries never produce duplicate side effects.
