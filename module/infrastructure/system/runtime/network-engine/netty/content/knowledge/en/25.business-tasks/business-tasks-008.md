# Cancelling Work on Timeout or Closed Connection

> **Chapter:** Business Tasks  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Focus:** Properly cancelling asynchronous task lifecycles on timeout or inactive Channel; without blocking EventLoop, emitting late responses, or leaking `ByteBuf`, `Future`, timers, or backend resources.

In a Netty server, finishing reading a request **does not mean the business task has completed**. The server may offload heavy work to an executor, call a database, upstream HTTP, another service, or await results from a queue. Meanwhile, the user might close the connection, the network might drop, the request might exceed its deadline, or the server might prepare to shut down. Without proper cancellation/detachment, tasks keep running, consuming CPU, holding `ByteBuf`/connections, mutating state, and attempting to write responses to a closed Channel.

This lesson belongs to the **RUNTIME_NETWORK_ENGINE_NETTY** module, covering building asynchronous TCP/UDP clients/servers with `EventLoop`, `ChannelPipeline`, handlers, codecs, `ByteBuf`/reference counting, backpressure, TLS, and `EmbeddedChannel`. This topic focuses on **managing business tasks**; transport timeouts, task cancellability, response ownership, and resource limits work together rather than replacing one another.

**After this lesson, you can:**

1. Distinguish **request timeout**, idle timeout, read/write timeout, business deadline, and disconnect.
2. Describe the difference among **stopping waiting for results**, **requesting work cancellation**, and **rolling back side effects**.
3. Maintain per-request state keyed by `requestId`, store `Future`/timers, and cancel idempotently from the EventLoop.
4. Combine `CancellationToken` with Java `Future.cancel(true)`, understanding the limits of `CompletableFuture.cancel`.
5. Route worker results back to the Channel EventLoop, preventing late/stale responses.
6. Clean up timeout tasks, worker queues, `ByteBuf`, pending promises, and resources on `channelInactive`/`handlerRemoved`.
7. Apply bounded executors, byte budgets, and backpressure before submitting work.
8. Use `EmbeddedChannel` to test deadlines, disconnects, completion races, cancellation, and exactly-one terminal response.
9. Understand **unknown** business outcomes when a timeout fires after an irreversible operation.
10. Build an operational checklist and observability metrics for cancelled or expired tasks.

## 1. Why cancel tasks when the client is no longer waiting?

Suppose a client sends a quote calculation command:

~~~text
Client              Netty EventLoop            Worker pool          Backend
  |-- REQ #42 ---------->|                          |                  |
  |                      |---- submit task #42 ---->|                  |
  |                      |                          |---- query ------->|
  |                      |                          |                  |
  X disconnected         |                          |                  |
  |                      | channelInactive          |                  |
  |                      |---- cancel #42 --------->|                  |
  |                      |                          |---- cancel? ---->|
  |                      |                          |                  |
  |                      |               worker result may arrive late |
  |                      |---- discard if stale -----------------------|
~~~

If the server ignores the disconnect event, the worker can continue querying and later call `writeAndFlush` on an inactive Channel. Repeated across thousands of connections, worker queues, memory, and backend queries grow without delivering value to clients.

Similarly, if a request has a two-second deadline while the backend takes 30 seconds, sending a `TIMEOUT` notice to the client **does not automatically cancel the backend call**. The server must actively send cancellation signals to cancellable work, cancel timers, reclaim quotas, and suppress late responses.

### Three levels of "cancellation" to distinguish

| Level | Meaning | Guarantees stopping CPU/IO? |
| --- | --- | --- |
| **Logical cancellation** | Stop accepting results, do not write late responses | No |
| **Cooperative cancellation** | Token/interrupt checked by worker to exit early | Only when worker and libraries cooperate |
| **External operation cancellation** | Cancel query/HTTP request/RPC on backend client | Depends on SDK/protocol/backend; not always immediate |

**Cancelling a `Future` is not a transaction rollback.** A task that already wrote to a database, published an event, or charged a payment can still leave side effects even if the request timed out or the client disconnected. Idempotency policies, transactions, reconciliation, and unknown-outcome states belong to business design.

## 2. Timeout is not just one single thing

| Timeout type | What it monitors | Primary handling |
| --- | --- | --- |
| **TCP connect timeout** | Time to establish a connection | Fail connect attempt, cancel dependent work |
| **TLS handshake timeout** | Time to finish TLS handshake | Fail handshake, close, do not submit business work |
| **Read idle timeout** | Interval with no inbound reads | May close Channel per policy |
| **Write timeout** | An outbound write making no progress within limit | Fail write, clean up or close |
| **Request deadline** | Total processing budget for a specific request | Cancel per-request, return `TIMEOUT` if still connected |
| **Upstream RPC/DB timeout** | Duration of backend operation | Fail/cancel corresponding operation |
| **Client disconnect** | Channel closed / session ended | Cancel all requests still tied to the Channel |
| **Shutdown deadline** | Max time to drain/cancel on server stop | Stop accepting, cancel in-flight once grace period expires |

**`ReadTimeoutHandler` is not a request timeout.** A client sending bytes steadily can avoid read-idle timeouts while still holding a business task too long. Conversely, an offloaded request can validly process while the Channel receives no new bytes. Use a deadline attached to the `requestId`, rather than "no reads" alone as a signal that work expired.

### When should the deadline start?

Depending on contract:
- **End-to-end request deadline:** starts when the request is accepted or from a caller-supplied deadline after bounding.
- **Execution timeout:** starts after a worker actually picks up the task; ignoring queue wait time makes callers wait longer than the SLA.
- **Upstream timeout:** remaining budget of the total deadline, not reset to full at every hop.

To bound user-facing latency, measure **from request receipt/acceptance**, including worker queue wait time, rather than only from when business code starts running.

## 3. Netty has two related yet distinct lifecycles

### Channel lifecycle

~~~text
REGISTERED -> ACTIVE -> [read/write events] -> INACTIVE -> UNREGISTERED
                         |
                         +-- may see exceptions, disconnect, shutdown
~~~

**`channelInactive`** reports the Channel is no longer active. This is a key signal to cancel tasks still attached to the client, though it does not guarantee every task has stopped by the time the callback returns.

**`handlerRemoved`** also needs cleanup if the handler owns per-channel state: a pipeline can be modified while the Channel stays open. **Never assume only `channelInactive` frees resources.**

### Request lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> Running: submit succeeded
    Accepted --> Rejected: queue full / quota
    Running --> Completed: worker result before deadline
    Running --> TimedOut: deadline fired
    Running --> Cancelled: disconnect / app cancellation
    Completed --> [*]: one final response, release state
    TimedOut --> [*]: one timeout response if Channel alive
    Cancelled --> [*]: do not write response to closed Channel
    Rejected --> [*]: overload response or close
~~~

The **Completed**, **TimedOut**, and **Cancelled** paths race against one another. A mechanism must admit **exactly one final outcome** per request. If a worker finishes concurrently with timeout, a callback arriving late on the EventLoop must be treated as stale.

### Invariants for code review

1. Every request has **one `requestId` and one unique terminal state**.
2. A request is removed from the pending map before cancelling the worker or emitting the final response.
3. Only the Channel's EventLoop mutates maps and protocol state.
4. The deadline timer is cancelled when the request finishes via another path.
5. Worker completion passes through the EventLoop before checking write eligibility.
6. When the Channel is inactive, **never write responses** for old requests.
7. Cancelled tasks must not hold `ByteBuf`s or reservations indefinitely.
8. When a worker ignores cancellation, late completion **still cannot resurrect the request**.

## 4. Why calling `Future.cancel(true)` alone is insufficient

With Java **`java.util.concurrent.Future`**, calling **`cancel(true)`** can:
- Prevent a still-queued task from starting.
- Request interrupting the running thread if the implementation supports interruption.
- Mark the `Future` as cancelled.

**Not guaranteed:** immediate termination of a running thread, aborting arbitrary blocking I/O, rolling back committed transactions, or undoing already-executed side effects. Code that swallows `InterruptedException` can keep running.

With **`CompletableFuture`**, **`cancel(...)` primarily transitions completion state to cancelled**; the `mayInterruptIfRunning` flag lacks the same worker-interrupting guarantee as `FutureTask` from `ExecutorService`. Keep **handles to the actual operation** and a cancellation token to request work cancellation.

~~~java
// Cancelling only a result CompletableFuture is NOT ENOUGH:
CompletableFuture<String> result = new CompletableFuture<>();
result.cancel(true);

// If an independent worker / RPC is running without being wired to
// cancellation, it can keep consuming CPU/IO.
~~~

### Cooperative cancellation is a contract with workers

A worker should regularly:
- Check the token before every expensive step.
- Check thread interruption at safe points.
- Exit upon `InterruptedException`, restoring the interrupt flag when appropriate.
- Cancel backend requests/statements if SDKs support it.
- Never catch `CancellationException` and treat it as success.
- Stop allocating output buffers when the caller is no longer waiting.

## 5. Why all terminal state transitions should go through EventLoop

Netty assigns each Channel to one EventLoop. Business workers can run on other threads; timeout callbacks are scheduled on the EventLoop; `channelInactive` also arrives through the pipeline. If workers mutate **`HashMap<Long, Pending>`** directly while the EventLoop processes timeouts, data races, duplicate responses, or `ConcurrentModificationException` easily happen.

Safe pattern:

~~~text
Worker thread:
    businessFuture.whenComplete(result, error)
             |
             v
    channel.eventLoop().execute(() -> onResultOnEventLoop(...))

EventLoop:
    pending.get(requestId) == same pending object ?
          |
          +-- Yes, Channel active → finalize + write response
          |
          +-- No → stale result, discard
~~~

When **all request state mutations serialize on the same EventLoop**, lock complexity drops dramatically. Handle the contract when an event-loop task is rejected during shutdown; cleanup must then already be handled by the Channel close/cancel path, and completion payloads must hold no unreleased buffers.

### Late results are normal

~~~text
t=0 ms    Request #42 accepted
t=150 ms  Worker calling backend
t=1000 ms Deadline fired -> remove #42 + request cancellation
t=1100 ms Worker returns "OK" because backend did not cancel immediately
t=1101 ms EventLoop gets stale callback -> pending lacks #42 -> DROP
~~~

The server must never send `OK 42` after `ERR 42 TIMEOUT`, and must never recreate pending entry #42 from a stale callback. If `requestId` values can be reused, check **identity of the pending object** rather than `requestId` alone so old completions cannot overwrite new requests.

## 6. Protocol model and limits of the example

To focus on cancellation, we use a **UTF-8 line protocol over TCP**:

~~~text
Client → Server:
REQ 42 calculate

Server → Client, one of these outcomes:
OK 42 DONE
ERR 42 TIMEOUT
ERR 42 OVERLOADED
ERR 42 FAILED
ERR 42 DUPLICATE
ERR 42 BUSY
~~~

Each line ends with a newline on the wire. **`LineBasedFrameDecoder`** bounds length and splits requests by line; **`StringDecoder`** converts `ByteBuf` to `String`; **`StringEncoder`** encodes response `String`s to bytes.

**Demo constraints:**
- `requestId` is a positive `long` integer.
- Each Channel permits at most **8 in-flight requests**.
- For clarity, `requestId` must not collide within the active pending set.
- Example default timeout is **2 seconds** from request acceptance.
- Worker pool has **bounded threads and queue**.
- Demo business result is a short fixed string `DONE`.
- Each `requestId` emits **at most one terminal response** while the Channel is alive.
- Closed connections never attempt response writes.

In production, protocols should define schemas/versions, verified length-prefix or framing, authentication/authorization checks, deadlines, idempotency, ACKs, and contract-defined response ordering. When parallel requests are allowed, responses can arrive **out of order**, requiring `requestId` for correlation.

## 7. `CancellationToken`: cancellation state propagated to business code

A lightweight token using `AtomicBoolean` observable by both worker threads and the EventLoop:

~~~java
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    public boolean cancel() {
        return cancelled.compareAndSet(false, true);
    }

    public boolean isCancelled() {
        return cancelled.get();
    }

    public void throwIfCancelled() {
        if (cancelled.get() || Thread.currentThread().isInterrupted()) {
            throw new CancellationException("Business work cancelled");
        }
    }
}
~~~

Tokens have the advantage of not depending on which executor created a `Future`. Each request **owns its own token**; never share one global token across the service. `cancel()` is idempotent, returning `false` if already cancelled.

**`CancellationToken` is only a signal**, not a mechanism that automatically aborts database queries or HTTP requests. The business service must actively check it and, where applicable, invoke the underlying I/O library's cancel API.

## 8. Contract of a cancellable job

Separate interfaces so the handler does not depend directly on `FutureTask`, thread pools, or backend SDKs:

~~~java
import java.util.concurrent.CompletionStage;

public interface BusinessJob {
    CompletionStage<String> result();

    // Non-blocking, idempotent, best-effort.
    void cancel();
}

public interface BusinessService {
    // Must return fast: submit to bounded executor or async SDK.
    // Never run blocking business logic on EventLoop.
    BusinessJob start(String payload);
}
~~~

**`BusinessJob.cancel()`** may call `Future.cancel(true)`, abort RPCs, flip tokens, or clean up resources. Even if an SDK cannot stop already-started work, the implementation must still guarantee **late completions cannot write responses** and resource cleanup is not skipped.

**Never define `cancel()` as a blocking call** waiting for workers via `Future.get()` or `Thread.join()`; timeout/`channelInactive` callbacks run on the EventLoop and must only signal cancellation quickly and return.

## 9. `BoundedWorkerBusinessService`: cancelling `Future` and checking the token

The sample service uses a `ThreadPoolExecutor` with **4 workers and a max queue of 32 tasks**. `start` only submits and returns fast; the simulated 500 ms wait runs on a worker, **never on the EventLoop**.

In real Java source layouts, place `CancellationToken`, `BusinessJob`, `BusinessService`, and subsequent classes in their own files.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class BoundedWorkerBusinessService implements BusinessService {
    private final ThreadPoolExecutor workers;

    public BoundedWorkerBusinessService(ThreadPoolExecutor workers) {
        this.workers = workers;
    }

    public static ThreadPoolExecutor newBoundedWorkers() {
        return new ThreadPoolExecutor(
            4, 4, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(32),
            new ThreadPoolExecutor.AbortPolicy());
    }

    @Override
    public BusinessJob start(String payload) {
        // Called from EventLoop: fast submit only, no business I/O.
        CancellationToken token = new CancellationToken();
        CompletableFuture<String> outcome = new CompletableFuture<>();

        // submit may throw RejectedExecutionException if pool is full.
        Future<?> task = workers.submit(() -> {
            try {
                // Simulates slow work on WORKER thread only.
                // Replace with DB/RPC having dedicated timeout/cancel in production.
                for (int step = 0; step < 10; step++) {
                    token.throwIfCancelled();
                    Thread.sleep(50);
                }
                token.throwIfCancelled();
                outcome.complete("DONE");
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                outcome.completeExceptionally(interrupted);
            } catch (CancellationException cancelled) {
                outcome.completeExceptionally(cancelled);
            } catch (RuntimeException failed) {
                outcome.completeExceptionally(failed);
            }
        });

        return new BusinessJob() {
            private final AtomicBoolean cancelled = new AtomicBoolean();

            @Override
            public CompletionStage<String> result() {
                return outcome;
            }

            @Override
            public void cancel() {
                if (!cancelled.compareAndSet(false, true)) {
                    return;
                }

                // 1. Signal cooperative cancellation.
                token.cancel();

                // 2. Prevent unstarted task / request worker interrupt.
                task.cancel(true);

                // 3. Try removing cancelled FutureTask from bounded queue.
                //    If already running, remove does not stop execution.
                if (task instanceof Runnable) {
                    workers.remove((Runnable) task);
                }

                // 4. Mark outcome cancelled for caller.
                //    CompletableFuture.cancel alone does NOT interrupt workers.
                outcome.cancel(false);
            }
        };
    }
}
~~~

### Analyzing each cancellation path

- When the task is **waiting in the worker queue**, `Future.cancel(true)` prevents it from starting; `workers.remove` helps purge the cancelled entry from the queue to free capacity if found.
- When the task is **already running**, interruption is merely a signal. `Thread.sleep` in the demo reacts with `InterruptedException`; blocking JDBC/other SDKs may behave differently.
- When the task is **already complete**, cancelling afterward neither undoes the result nor reverses side effects. The handler decides who won the completion/timeout race.
- The outcome `CompletableFuture` carries only a small immutable value (`String`), so late callbacks can be dropped without holding unreleased `ByteBuf`s.
- Worker pool shutdown belongs to the **server owner**, not per-Channel handlers; never call shutdown on individual disconnects.

**Note:** A bounded-queue pool does not guarantee bounded service memory if too many Channels keep large objects in application memory or allocate payloads before admission. Per-Channel request limits, input length limits, and service-wide byte budgets are also required.

### Do not confuse best-effort cancellation with confirmed task termination

After calling `BusinessJob.cancel()`, the caller only knows **cancellation was requested**, not that the backend stopped or transactions rolled back. If the application needs confirmed termination, model a dedicated job status/outcome rather than blocking the EventLoop waiting for it.

## 10. Per-request state: only one owner emits the terminal result

Each Channel stores in-flight requests in a map. All map accesses and response emissions are centralized on the **EventLoop**; workers only post completions back there.

~~~java
// Illustrative excerpt of fields needed per pending request:
final class PendingRequest {
    final long id;
    BusinessJob job;
    io.netty.util.concurrent.ScheduledFuture<?> deadlineTimer;

    PendingRequest(long id) {
        this.id = id;
    }
}
~~~

No separate terminal `AtomicBoolean` is needed if **map object identity** is the deciding condition: a request is considered still valid only if `pending.get(id)` references **the exact same `Pending` instance**.

### Why compare object identity?

~~~text
Request A: id=42, token A
   timeout -> removed from map

Request B: id=42, token B
   newly accepted and placed into map

Late completion of A arrives
   if only pending.containsKey(42): WRONG -> could send A's result for B
   if pending.get(42) == token A: false -> DROP
~~~

Bound ID reuse in the protocol/demo; in systems with correlation IDs across restarts or retries, use generations/epochs or truly unique IDs within an appropriate scope.

## 11. `CancelOnTimeoutHandler`: a Netty implementation with deadlines and cleanup

The following handler uses a per-Channel `HashMap`, at most 8 concurrent requests, and one deadline timer per request. It **never runs business work directly** on the EventLoop. Worker completion callbacks are marshaled back onto the same EventLoop before deciding any response.

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.util.concurrent.ScheduledFuture;

import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;

public final class CancelOnTimeoutHandler
        extends SimpleChannelInboundHandler<String> {

    static final int MAX_PENDING = 8;

    private final BusinessService service;
    private final long timeoutNanos;
    private final Map<Long, Pending> pending = new HashMap<>();
    private boolean stopped;

    private static final class Pending {
        final long id;
        BusinessJob job;
        ScheduledFuture<?> deadline;

        Pending(long id) {
            this.id = id;
        }
    }

    public CancelOnTimeoutHandler(
            BusinessService service, Duration timeout) {
        if (service == null || timeout == null
                || timeout.isZero() || timeout.isNegative()) {
            throw new IllegalArgumentException(
                "BusinessService and positive timeout required");
        }
        this.service = service;
        this.timeoutNanos = timeout.toNanos();
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String line) {

        if (stopped || !ctx.channel().isActive()) {
            return;
        }

        String[] parts = line.split(" ", 3);
        if (parts.length != 3
                || !"REQ".equals(parts[0])
                || parts[2].isEmpty()) {
            respond(ctx, "ERR 0 BAD_REQUEST");
            return;
        }

        final long id;
        try {
            id = Long.parseLong(parts[1]);
            if (id <= 0) {
                throw new NumberFormatException("Nonpositive ID");
            }
        } catch (NumberFormatException invalid) {
            respond(ctx, "ERR 0 BAD_REQUEST");
            return;
        }

        if (pending.containsKey(id)) {
            respond(ctx, "ERR " + id + " DUPLICATE");
            return;
        }
        if (pending.size() >= MAX_PENDING) {
            respond(ctx, "ERR " + id + " BUSY");
            return;
        }

        Pending request = new Pending(id);
        pending.put(id, request);

        try {
            // Measured from acceptance, including worker queue wait time.
            request.deadline = ctx.executor().schedule(
                () -> onTimeout(ctx, request),
                timeoutNanos, TimeUnit.NANOSECONDS);

            // Must submit fast; never block EventLoop.
            request.job = service.start(parts[2]);
            if (request.job == null || request.job.result() == null) {
                throw new IllegalStateException("Invalid BusinessJob");
            }

            request.job.result().whenComplete((value, error) -> {
                // Callback may run on a worker thread.
                // Never mutate map or write Channel directly here.
                try {
                    ctx.executor().execute(
                        () -> onCompleted(ctx, request, value, error));
                } catch (RejectedExecutionException eventLoopStopping) {
                    // EventLoop shutting down: do not emit late response.
                    // In demo, result holds only immutable String.
                }
            });
        } catch (RejectedExecutionException overloaded) {
            terminateWithError(ctx, request, "OVERLOADED");
        } catch (RuntimeException failed) {
            terminateWithError(ctx, request, "FAILED");
        }
    }

    // True only for the exact request instance still active in map.
    private boolean take(Pending request) {
        if (pending.get(request.id) != request) {
            return false;
        }
        pending.remove(request.id);
        if (request.deadline != null) {
            request.deadline.cancel(false);
        }
        return true;
    }

    private void onTimeout(
            ChannelHandlerContext ctx, Pending request) {
        if (!take(request)) {
            return; // Already completed or cancelled on another path.
        }

        // Remove from pending BEFORE requesting cancellation.
        requestCancel(request);

        // Emit TIMEOUT only if Channel is still alive.
        respond(ctx, "ERR " + request.id + " TIMEOUT");
    }

    private void onCompleted(
            ChannelHandlerContext ctx, Pending request,
            String value, Throwable error) {

        if (!take(request)) {
            return; // Timeout/disconnect won; discard stale completion.
        }
        if (!ctx.channel().isActive() || stopped) {
            return;
        }

        if (error != null || value == null) {
            respond(ctx, "ERR " + request.id + " FAILED");
        } else {
            // Demo protocol returns fixed result; avoids reflecting
            // arbitrary worker-generated strings into line protocol.
            respond(ctx, "OK " + request.id + " DONE");
        }
    }

    private void terminateWithError(
            ChannelHandlerContext ctx, Pending request, String code) {

        if (!take(request)) {
            return;
        }

        // Covers cases where service created a job and failed while
        // registering the completion callback.
        requestCancel(request);
        respond(ctx, "ERR " + request.id + " " + code);
    }

    private static void requestCancel(Pending request) {
        if (request.job != null) {
            try {
                // Contract: must be fast, idempotent, non-blocking.
                request.job.cancel();
            } catch (RuntimeException unexpected) {
                // Production: record metric and isolate cleanup.
                // Do not let one failing job prevent cancelling others.
            }
        }
    }

    // Called when Channel no longer uses this handler's state.
    private void stopAll() {
        if (stopped) {
            return;
        }
        stopped = true;

        // Clear map BEFORE cancelling: late callbacks become no-ops.
        List<Pending> previous = new ArrayList<>(pending.values());
        pending.clear();

        for (Pending request : previous) {
            if (request.deadline != null) {
                request.deadline.cancel(false);
            }
            requestCancel(request);
        }
    }

    private static void respond(
            ChannelHandlerContext ctx, String line) {
        if (!ctx.channel().isActive()) {
            return;
        }
        // StringEncoder ahead of handler encodes into ByteBuf.
        ctx.writeAndFlush(line + "\n")
            .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        stopAll();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        stopAll();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable error) {
        stopAll();
        ctx.close();
    }
}
~~~

### Analyzing the success path

~~~text
channelRead0
    -> pending.put
    -> schedule deadline
    -> service.start (non-blocking submit)
    -> completion arrives on worker
    -> EventLoop.execute(onCompleted)
    -> pending.get(id) == same object
    -> remove + cancel deadline
    -> Channel active?
         YES -> write OK
         NO  -> discard
~~~

### Analyzing the timeout path

~~~text
deadline event on Channel EventLoop
    -> take(request)
    -> remove map entry + cancel timer
    -> job.cancel(): token + Future interrupt + outcome cancellation
    -> write ERR TIMEOUT if Channel active

Late worker completion
    -> EventLoop callback
    -> take(request) = false
    -> no response
~~~

### Analyzing the Channel close path

~~~text
channelInactive or handlerRemoved
    -> stopped=true
    -> snapshot and clear pending
    -> cancel every deadline timer
    -> cancel each BusinessJob
    -> no write to inactive Channel
    -> late completions see missing request and are ignored
~~~

**Model constraints:** The handler assumes Netty invokes lifecycle callbacks on the Channel's executor. Any public API called by threads outside the EventLoop (such as an explicit cancel request) must marshal to the EventLoop before mutating the map. Never mark this handler `@Sharable` since each instance holds per-Channel state.

## 12. Why does the order remove → cancel → respond matter?

If `job.cancel()` runs **before** removing the pending entry, cancellation can immediately complete the `CompletableFuture` and trigger callbacks. An unmarshaled or reentrant callback could see the request still active and emit `FAILED` alongside `TIMEOUT`.

Pattern above:

1. Verify the request object is still the current owner.
2. Remove the entry from the map and cancel the timer.
3. Call `BusinessJob.cancel()`.
4. If the Channel is still active, emit one `TIMEOUT` response.

When the completion runs afterward, it is filtered out by the identity check. That turns unpredictable races into a **single** logical outcome.

### Timeout and success arrive simultaneously—who wins?

If both are queued to the EventLoop, whichever callback **executes and succeeds at `take(request)` first** decides the outcome. The other callback must no-op. Hence this guarantees **a single terminal outcome**, not that the worker stopped within the same microsecond.

If SLAs require never returning success past an **absolute deadline** even when the EventLoop is overloaded, store a monotonic deadline and check it right before finalizing, alongside `ScheduledFuture`. A delayed event-loop timer due to EventLoop starvation does not substitute for a monotonic clock check.

### Should timeout timers remain after success?

No. Every completed request must cancel its scheduled timer. Although the timer callback may still fire due to a race, the identity check rejects it. Without cancelling timers, thousands of unnecessary scheduled tasks occupy the timer queue and memory.

## 13. Cleanup must be idempotent on every exit path

**`channelInactive`** can fire after an exception; **`handlerRemoved`** can also occur when the pipeline removes handlers. Therefore `stopAll` must be **idempotent**; one request must never be cancelled/released twice across two paths.

| Event | Map | Timer | Worker | Response |
| --- | --- | --- | --- | --- |
| Worker succeeds first | Remove one | Cancel | Already completed | `OK` if active |
| Worker fails first | Remove one | Cancel | Already failed | `ERR FAILED` if active |
| Request times out first | Remove one | Cancel | Request cancellation | `ERR TIMEOUT` if active |
| Executor rejected | Remove one | Cancel | Not started or cancelled if any | `ERR OVERLOADED` |
| Channel inactive | Clear all | Cancel all | Cancel all | **Do not write** |
| Handler removed | Clear all | Cancel all | Cancel all | Do not write |
| Uncaught pipeline exception | Clear all | Cancel all | Cancel all | Close Channel |
| Late callback after cancel | Unchanged | Unchanged | Ignore result | **Do not write** |

In production, if one job's `cancel()` throws `RuntimeException`, record metrics and continue cancelling **the remaining jobs**. Leaving `catch` empty in the example only keeps focus on flow; logging/metrics are mandatory in operations.

### Individual timeout and concurrent disconnect

Timeout and Channel close callbacks can happen close together. If timeout already removed a request, `stopAll` no longer sees it; `requestCancel` has already run. If Channel close wins, `pending` is cleared, so any subsequent timeout callback cannot produce a response. **Never write logic assuming a fixed ordering between network close and timer events.**

### Do not blindly close the entire Channel when one request times out

If the protocol supports **multiplexing via `requestId`**, one timed-out request need not close the entire Channel. The example handler returns `ERR TIMEOUT` for that request while other requests continue. When framing/connection state is corrupted or handshake fails, **closing the entire Channel** is appropriate. Decisions must follow the protocol contract rather than applying uniformly to all errors.

## 14. Assembling the TCP pipeline: frame first, offload business later

We use a simple TCP server with `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder`, and `CancelOnTimeoutHandler`:

~~~text
Client TCP bytes
  |
  v
LineBasedFrameDecoder(maxLineLength=4096)
  |
  v
StringDecoder(UTF-8)
  |
  v
CancelOnTimeoutHandler
  |
  +---- BusinessService.start(payload) ---- bounded worker queue
  |                                           |
  |                                           +-- completion/cancel
  |                                                   |
  +<------ EventLoop.execute(onCompleted) -------------+
  |
  v
StringEncoder(UTF-8) → TCP response bytes
~~~

This server code runs on Netty 4.1.x. The main thread only calls `sync()` to wait on bind/close; EventLoop handlers never call blocking APIs.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.ThreadPoolExecutor;

public final class CancelableBusinessTcpServer {
    public static void main(String[] args) throws Exception {
        ThreadPoolExecutor businessWorkers =
            BoundedWorkerBusinessService.newBoundedWorkers();
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup io = new NioEventLoopGroup();

        Channel server = null;
        try {
            BusinessService service =
                new BoundedWorkerBusinessService(businessWorkers);

            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, io)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        channel.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business",
                                new CancelOnTimeoutHandler(
                                    service, Duration.ofSeconds(2)));
                    }
                });

            server = bootstrap.bind("127.0.0.1", 9100)
                              .sync().channel();

            System.out.println(
                "Cancelable server on 127.0.0.1:9100");
            server.closeFuture().sync();
        } finally {
            if (server != null) {
                server.close().syncUninterruptibly();
            }
            // Close child Channels and let handlers clean up.
            io.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();

            // Worker pool owned at service/server level.
            businessWorkers.shutdownNow();
        }
    }
}
~~~

### Why enforce limits at decoder, handler, and worker layers?

| Layer | Limit | If missing |
| --- | --- | --- |
| TCP line decoder | Max 4096 bytes/line | Client can send huge lines |
| Per-Channel handler | Max 8 pending IDs | One client holds too many requests |
| Worker pool | 4 threads + 32 queue slots | Unbounded submit queue |
| Per-request timer | 2 seconds including queue wait | Requests sit in queue longer than SLA |
| `ByteBuf` / serialization | Bounded decoding | Buffer retention on cancellation |
| Global budget | Total memory/connections/in-flight | Multiple Channels can still exceed capacity |

Queue/thread limits are only part of the picture. A production service may need **a global byte budget, bounded connection count, per-client rate limits, per-endpoint request timeouts**, and deadline propagation to backends.

### Why not use an Executor with `CallerRunsPolicy`?

When the worker queue is full, `CallerRunsPolicy` runs the task on **the thread calling `submit`**. In this lesson's pattern, the caller is the **EventLoop**; this policy forces business work to run synchronously on the EventLoop, breaking the non-blocking I/O goal. Therefore choose **`AbortPolicy`** to fail fast and return `OVERLOADED`.

### Quick terminal test

A line-capable TCP client can send:

~~~text
REQ 42 calculate
~~~

With the simulated service finishing under the deadline, expect:

~~~text
OK 42 DONE
~~~

To test timeouts, lower the timeout below the simulated worker duration or use a test clock/controlled worker as shown in subsequent sections. Never run unbounded load tests against production.

## 15. `EmbeddedChannel`: `ManualService` without real sleeping

To test timeouts **deterministically**, avoid `Thread.sleep` waiting real milliseconds. `EmbeddedChannel` provides a simulated event-loop clock with `advanceTimeBy` and `runScheduledPendingTasks`. We use `ManualService`, whose completions/cancellations are driven directly by tests.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

final class ManualService implements BusinessService {
    final Map<String, ManualJob> jobs = new HashMap<>();

    @Override
    public BusinessJob start(String payload) {
        ManualJob job = new ManualJob();
        jobs.put(payload, job);
        return job;
    }

    ManualJob get(String payload) {
        return jobs.get(payload);
    }

    static final class ManualJob implements BusinessJob {
        final CompletableFuture<String> future = new CompletableFuture<>();
        boolean cancellationRequested;

        @Override
        public CompletionStage<String> result() {
            return future;
        }

        @Override
        public void cancel() {
            cancellationRequested = true;
            // INTENTIONALLY do not complete future: simulate backend ignoring cancel.
            // Test will complete LATE to confirm stale responses are dropped.
        }

        void succeed() {
            future.complete("DONE");
        }

        void fail() {
            future.completeExceptionally(
                new IllegalStateException("Simulated backend failure"));
        }
    }
}
~~~

**Fixture limitations:** `ManualService` uses no real threads, and `cancellationRequested` is read/written sequentially in tests. Across multiple threads, use `AtomicBoolean` or proper synchronization. In production, `BusinessJob.cancel` should cancel SDK `Future`/IO and complete/cancel outcomes where possible; the fixture deliberately ignores it to verify defensive handler behavior.

## 16. Testing timeout: never emit success after `TIMEOUT`

The JUnit 5 example below uses no real sockets, feeding `String` messages directly into the handler. Because **`StringEncoder` is not installed**, outbound messages in the test are newline-terminated `String`s rather than `ByteBuf`s.

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

class CancelOnTimeoutHandlerTest {

    private static EmbeddedChannel newChannel(ManualService service) {
        return new EmbeddedChannel(
            new CancelOnTimeoutHandler(
                service, Duration.ofSeconds(2)));
    }

    private static void expireDeadline(EmbeddedChannel channel) {
        channel.advanceTimeBy(3, TimeUnit.SECONDS);
        channel.runScheduledPendingTasks();
        channel.runPendingTasks();
    }

    @Test
    void timeoutCancelsJobAndLateCompletionIsIgnored() {
        ManualService service = new ManualService();
        EmbeddedChannel channel = newChannel(service);

        try {
            channel.writeInbound("REQ 42 quote");
            assertNull(channel.readOutbound());

            ManualService.ManualJob job = service.get("quote");
            assertNotNull(job);
            assertFalse(job.cancellationRequested);

            expireDeadline(channel);

            assertTrue(job.cancellationRequested);
            assertEquals("ERR 42 TIMEOUT\n", channel.readOutbound());
            assertNull(channel.readOutbound());

            // Backend attempts to finish after deadline already won.
            job.succeed();
            channel.runPendingTasks();

            // Must NOT emit another OK 42 DONE.
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void successBeforeDeadlineCancelsTimer() {
        ManualService service = new ManualService();
        EmbeddedChannel channel = newChannel(service);

        try {
            channel.writeInbound("REQ 7 fast");
            ManualService.ManualJob job = service.get("fast");

            job.succeed();
            channel.runPendingTasks();
            assertEquals("OK 7 DONE\n", channel.readOutbound());

            expireDeadline(channel);
            assertFalse(job.cancellationRequested);
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void backendFailureProducesOneFailedResponse() {
        ManualService service = new ManualService();
        EmbeddedChannel channel = newChannel(service);

        try {
            channel.writeInbound("REQ 9 fails");
            service.get("fails").fail();
            channel.runPendingTasks();

            assertEquals("ERR 9 FAILED\n", channel.readOutbound());
            expireDeadline(channel);
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

### Why use `advanceTimeBy`?

`EmbeddedChannel` lets you advance **the test event-loop clock** without waiting two real seconds. After advancing, call `runScheduledPendingTasks` to execute due timers; `runPendingTasks` drains queued callbacks. Thus, tests are independent of machine CPU speed and OS scheduling.

This differs from production timeouts: `EventLoop.schedule` uses internal timekeeping, and callbacks run when the EventLoop next gets a turn to process tasks. If the EventLoop is blocked, timers also fire late; hence blocking business work must never run on the EventLoop.

## 17. Testing client disconnect: cancel all, emit no responses

This test simulates the Channel closing before workers finish. **`channelInactive`** must cancel jobs and any late completions must produce zero output.

Add the following methods to the same `CancelOnTimeoutHandlerTest` class in Section 16:

~~~java
@Test
void disconnectCancelsPendingJobWithoutWriting() {
    ManualService service = new ManualService();
    EmbeddedChannel channel = newChannel(service);

    try {
        channel.writeInbound("REQ 10 slow");
        ManualService.ManualJob job = service.get("slow");

        channel.close();
        assertTrue(job.cancellationRequested);

        // Simulate SDK ignoring cancel and returning late result.
        job.succeed();
        channel.runPendingTasks();

        assertNull(channel.readOutbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}

@Test
void disconnectCancelsAllConcurrentRequests() {
    ManualService service = new ManualService();
    EmbeddedChannel channel = newChannel(service);

    try {
        channel.writeInbound("REQ 101 alpha");
        channel.writeInbound("REQ 102 beta");
        channel.writeInbound("REQ 103 gamma");

        channel.close();

        assertTrue(service.get("alpha").cancellationRequested);
        assertTrue(service.get("beta").cancellationRequested);
        assertTrue(service.get("gamma").cancellationRequested);

        service.get("alpha").succeed();
        service.get("beta").succeed();
        service.get("gamma").succeed();
        channel.runPendingTasks();
        assertNull(channel.readOutbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}

@Test
void handlerRemovalAlsoCancelsOutstandingWork() {
    ManualService service = new ManualService();
    CancelOnTimeoutHandler handler = new CancelOnTimeoutHandler(
        service, Duration.ofSeconds(2));
    EmbeddedChannel channel = new EmbeddedChannel(handler);

    try {
        channel.writeInbound("REQ 22 waiting");
        channel.pipeline().remove(handler);

        assertTrue(service.get("waiting").cancellationRequested);
        service.get("waiting").succeed();
        channel.runPendingTasks();
        assertNull(channel.readOutbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

### Why does `handlerRemoved` also matter?

A Netty pipeline can change dynamically during HTTP→WebSocket upgrade, idle-handler replacement, route rebinding, or cleanup. If a handler holding maps/timers is removed while the Channel stays active, **handling `channelInactive` alone is insufficient**. Cleanup across both callbacks must be idempotent; `handlerRemoved` after close must not double-cancel or double-release.

## 18. Testing races: reused `requestId` and error completion

A subtle bug arises when an old request times out, the client sends a **new request with the same `requestId`**, and then the old worker completes. The handler must compare **`Pending` object identity** so it never returns the old result for the new request.

~~~java
@Test
void oldCompletionCannotCompleteNewRequestWithReusedId() {
    ManualService service = new ManualService();
    EmbeddedChannel channel = newChannel(service);

    try {
        channel.writeInbound("REQ 42 first");
        ManualService.ManualJob first = service.get("first");
        expireDeadline(channel);
        assertEquals("ERR 42 TIMEOUT\n", channel.readOutbound());

        // ID 42 reused after timeout in demo.
        channel.writeInbound("REQ 42 second");
        ManualService.ManualJob second = service.get("second");
        assertNotNull(second);

        // Old completion cannot hijack new request.
        first.succeed();
        channel.runPendingTasks();
        assertNull(channel.readOutbound());

        second.succeed();
        channel.runPendingTasks();
        assertEquals("OK 42 DONE\n", channel.readOutbound());
        assertNull(channel.readOutbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}

@Test
void duplicateActiveRequestIdIsRejectedWithoutCancellingOriginal() {
    ManualService service = new ManualService();
    EmbeddedChannel channel = newChannel(service);

    try {
        channel.writeInbound("REQ 7 original");
        channel.writeInbound("REQ 7 duplicate");
        assertEquals("ERR 7 DUPLICATE\n", channel.readOutbound());

        ManualService.ManualJob original = service.get("original");
        assertFalse(original.cancellationRequested);

        original.succeed();
        channel.runPendingTasks();
        assertEquals("OK 7 DONE\n", channel.readOutbound());
        assertNull(channel.readOutbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

**Note on contract:** A production server may require unique `requestId`s for an entire session or a replay-protection window. The demo permits reusing IDs once terminal solely to illustrate the race. That is an **application rule**, not a requirement imposed by Netty.

## 19. Testing overload: pool rejections must fail-fast

There are two distinct kinds of overload:
- **Per-Channel `MAX_PENDING`:** client already has 8 in-flight requests; return `BUSY` for new IDs.
- **Worker pool `RejectedExecutionException`:** service-wide pool/queue is full; return `OVERLOADED`, do not retain timers indefinitely.

~~~java
@Test
void perChannelPendingLimitRejectsNinthRequest() {
    ManualService service = new ManualService();
    EmbeddedChannel channel = newChannel(service);

    try {
        for (int id = 1; id <= 8; id++) {
            channel.writeInbound("REQ " + id + " work" + id);
        }

        channel.writeInbound("REQ 9 extra");
        assertEquals("ERR 9 BUSY\n", channel.readOutbound());

        for (int id = 1; id <= 8; id++) {
            assertNotNull(service.get("work" + id));
        }
        assertNull(service.get("extra"));
    } finally {
        channel.finishAndReleaseAll();
    }
}

@Test
void rejectedExecutorHasOneOverloadedResponse() {
    BusinessService rejectingService = payload -> {
        throw new java.util.concurrent.RejectedExecutionException(
            "Worker queue full");
    };

    EmbeddedChannel channel = new EmbeddedChannel(
        new CancelOnTimeoutHandler(
            rejectingService, Duration.ofSeconds(2)));

    try {
        channel.writeInbound("REQ 5 load");
        assertEquals("ERR 5 OVERLOADED\n", channel.readOutbound());

        expireDeadline(channel);
        assertNull(channel.readOutbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

These tests prove the handler does not keep pending requests when the service cannot accept work. **Never use `CallerRunsPolicy`**, because it can make the EventLoop itself run business code when the worker pool fills.

## 20. `EmbeddedChannel`: testing codecs and `ByteBuf` ownership

Earlier tests fed `String` directly into the handler. Realistic pipeline integration tests should send **raw `ByteBuf`**, letting `LineBasedFrameDecoder` and `StringDecoder` decode it; responses pass through `StringEncoder` to produce **outbound `ByteBuf`**.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.time.Duration;

import static org.junit.jupiter.api.Assertions.*;

class CancelableTcpPipelineTest {

    @Test
    void framedUtf8RequestProducesFramedResponse() {
        ManualService service = new ManualService();
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(4096),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new CancelOnTimeoutHandler(
                service, Duration.ofSeconds(2)));

        ByteBuf inbound = Unpooled.copiedBuffer(
            "REQ 123 sample\n", StandardCharsets.UTF_8);

        try {
            channel.writeInbound(inbound);

            service.get("sample").succeed();
            channel.runPendingTasks();

            ByteBuf outbound = channel.readOutbound();
            assertNotNull(outbound);
            try {
                assertEquals("OK 123 DONE\n",
                    outbound.toString(StandardCharsets.UTF_8));
            } finally {
                outbound.release();
            }

            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Ownership:** Once a message passes into the pipeline via `writeInbound`, the test does not release the inbound `ByteBuf` again; downstream decoders/handlers own and manage it. After `readOutbound`, the test owns the response `ByteBuf` and must release it in `finally`. This pattern prevents leaks and double-releases when testing Netty.

## 21. `ByteBuf` and cancellation: the big trap when a `Future` never ran

In the line-TCP example, **`StringDecoder` converts the inbound `ByteBuf` to a `String`** before dispatching to business workers. Workers hold only length-bounded `String`s. Thus, cancelling a worker before it starts **does not strand an unreleased reference-counted `ByteBuf`**.

For binary protocols or large payloads, this difference is critical.

### Anti-pattern: putting `retainedSlice` into a task queue

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {

    ByteBuf retained = input.retainedSlice();

    // WRONG example if there is no separate cleanup when cancelling a QUEUED task.
    Future<?> work = workers.submit(() -> {
        try {
            process(retained);
        } finally {
            retained.release();
        }
    });

    // If work.cancel(true) fires before the task runs,
    // Runnable never executes => finally never runs => retained leaks.
}
~~~

The snippet highlights the issue: **`finally` inside a `Runnable` runs only if the `Runnable` actually starts executing**. When a `Future` is cancelled while in the worker queue, the `Runnable` may never run. Retained `ByteBuf`s captured in the task closure can stay pinned long or leak unless an independent cleanup path exists for cancel-before-start.

### Simpler pattern: copy small data under a quota

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf frame) {

    if (frame.readableBytes() > MAX_PAYLOAD_BYTES) {
        ctx.close();
        return;
    }

    byte[] data = new byte[frame.readableBytes()];
    frame.getBytes(frame.readerIndex(), data);

    // Pass immutable or privately owned byte[] to bounded service.
    // submitOwnedBytes must enforce queue/cancel/deadline similar to handler.
    submitOwnedBytes(data);
}
~~~

This is an **illustrative fragment**, not a complete Java class: `MAX_PAYLOAD_BYTES` and `submitOwnedBytes` are application-defined. With `SimpleChannelInboundHandler<ByteBuf>` using default `autoRelease`, **never manually release `frame`** after `channelRead0`. Copying into small quota-bounded `byte[]` eliminates retain/release risk across tasks cancelled before running.

If zero-copy/retained views are required for large data:
1. Define an **explicit owner** for the buffer across queued, running, cancelled, and completed states.
2. On cancel before worker start, the queue owner must release.
3. Once the worker starts, the worker owns the view and releases in `finally` when stopping.
4. Use a state machine / atomic handoff so neither queue nor worker releases the same buffer twice.
5. When cancelling while a worker is still reading, **never release the buffer out from under the worker**; wait for the worker to acknowledge/stop safely.
6. Bound retained buffer count, total bytes, and retention duration process-wide.

**Logically cancelled work may still hold physical memory.** Account for quotas/metrics across active workers not yet exited, retained `ByteBuf`s, and completion results waiting on the EventLoop.

### Outbound `ByteBuf` has its own lifecycle

If a worker allocates a response `ByteBuf` on a worker thread:
- Before sending back to EventLoop, the response buffer belongs to the worker/request.
- If the Channel closed or request timed out before handoff, the response buffer must be released.
- Once `ctx.writeAndFlush(response)` is called, ownership transfers to Netty; never release a second time.
- If the EventLoop rejects scheduling the callback due to shutdown, the catch path must release any response buffer not yet handed over.

That is why the main example passes only **small immutable `String`s** back to the EventLoop, minimizing lifetime branches in the lesson.

## 22. Cancelling real business I/O: databases, upstream HTTP, and message brokers

Interrupting a worker thread does not automatically stop a database query or remote RPC. Connect cancellation directly to the target system's API.

| Backend | Available cancel/timeout | Limitations |
| --- | --- | --- |
| JDBC | `Statement.cancel()`, query timeout, connection/session timeout | Driver/server does not guarantee immediate stop or rollback |
| Async HTTP client | Request cancel handle, API timeout/deadline | Upstream server may already have executed side effects |
| Netty outbound RPC | `Promise`/`ChannelFuture`/correlation state and cancel protocol if supported | Cancelling a `Future` cannot retract bytes already sent |
| Reactive database driver | `Subscription.cancel()`, driver deadline | Depends on driver and already-committed operations |
| Kafka/message broker | Pause/stop consumption, cancel local processing, nack/requeue per policy | Message may already be acked/committed or published |
| CPU worker | `CancellationToken`, thread interruption | Loops must check the token periodically |
| File streaming | Cancel read request, close stream, bound chunk sizes | Blocking I/O or OS operations may not interrupt immediately |

### Conceptual JDBC example

~~~java
// Runs on bounded worker, NEVER on Netty EventLoop:
try (PreparedStatement statement =
         connection.prepareStatement("SELECT value FROM items WHERE id=?")) {

    statement.setQueryTimeout(2);
    statement.setString(1, itemId);

    // When request cancels, the job owner may call statement.cancel()
    // per driver contract; verify corresponding thread safety.
    try (ResultSet rs = statement.executeQuery()) {
        token.throwIfCancelled();
        // Read bounded results.
    }
}
~~~

This is an **illustrative fragment** showing the link between query timeout, token, and `Statement.cancel`. Never pass `Statement`/`Connection` across threads arbitrarily; drivers may have thread-safety and transaction-state constraints. If cancellation callbacks run on the EventLoop, a cancel API could block; dispatch via a separate bounded mechanism with a deadline instead of stalling the EventLoop.

### When upstream already executed side effects

A payment request timing out after sending a debit command does not mean the debit did not execute. Therefore:
- Return an **`UNKNOWN`/`PENDING`** status rather than promising "failed with no effect."
- Use idempotency keys to avoid duplicate debits when clients retry.
- Define a status-lookup or reconciliation API.
- Distinguish a client timeout (**unseen result**) from a backend **definitive rollback/failure**.
- Never abort a committing transaction in a way that leaves data in an unmonitored state.

## 23. Deadline propagation: share one budget instead of resetting timeouts

When business logic calls multiple upstreams sequentially, if each hop uses a 2-second timeout while the total request budget is only 2 seconds, resetting the timeout at each hop lets requests hang for 6–10 seconds.

Deadline pattern based on **`System.nanoTime()`** for calculations **within the same JVM**:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

long startedAt = System.nanoTime();
long deadlineAt = startedAt + Duration.ofSeconds(2).toNanos();

// Before another upstream call:
long remainingNanos = deadlineAt - System.nanoTime();
if (remainingNanos <= 0) {
    throw new java.util.concurrent.TimeoutException(
        "Request deadline expired");
}

long backendTimeoutMillis =
    Math.max(1L, TimeUnit.NANOSECONDS.toMillis(remainingNanos));
// Set client SDK timeout not exceeding remaining budget.
~~~

**Overflow/clock note:** For sensibly bounded finite deadline durations, standard `System.nanoTime` addition works within a single process; guard against overflow when accepting arbitrary or huge timeouts. Never serialize raw `nanoTime` values across servers, as each process has a different monotonic origin. Propagate **remaining timeout** or **clock-skew-aware wall-clock deadlines** per system contract.

### Admission and deadline when the worker queue is full

If a job spends 1.5 seconds in the queue out of a 2-second budget, the worker has only ~0.5 seconds left. Starting the timeout clock when the worker begins running violates the end-to-end SLA. The sample handler **schedules the deadline at acceptance**, so tasks still sitting in the queue can be cancelled cleanly.

## 24. Disconnects may be detected late

When a client calls `close()` or loses network connectivity, the server does not necessarily receive **`channelInactive`** the instant the user stops waiting. TCP can take time to detect half-open connections, abrupt network drops without FIN/RST, or middleboxes holding sockets open.

Thus, never rely on a single signal:

- **`channelInactive`:** immediate cleanup when the Channel actually closes.
- **Application request deadline:** caps task lifetime even while the Channel stays active.
- **Read/idle timeout:** catches inactive connections per protocol policy.
- **Ping/Pong or heartbeat:** monitors liveness if the protocol needs and supports it.
- **Explicit client cancellation:** if the protocol supports `CANCEL requestId`, handle it promptly.
- **Server shutdown:** cancels after a grace period even if network sockets have not signalled close.

### Example with `IdleStateHandler`

~~~java
pipeline.addLast("idle", new IdleStateHandler(
    30, 0, 0, TimeUnit.SECONDS));
pipeline.addLast("business",
    new CancelOnTimeoutHandler(service, Duration.ofSeconds(2)));
~~~

With `IdleStateHandler`, when no reads occur for the configured interval, it fires **`IdleStateEvent`**; the event itself does not cancel business tasks. A handler/lifecycle policy must decide whether to close the Channel or keep it open. In this lesson's raw TCP protocol, closing on reader idle triggers `channelInactive` on the business handler for cleanup.

**Never close a connection actively processing a long request simply due to no inbound bytes** if the protocol lets clients send one request and wait for results. Tune idle timeouts to the use case; never substitute them for business deadlines.

### Client sends `CANCEL requestId`

If the protocol supports a `CANCEL 42` command, process it on the EventLoop:

~~~text
Client → Server: CANCEL 42
EventLoop:
  lookup pending[id=42]
  if found:
    remove pending entry
    cancel deadline timer
    request job cancellation
    optionally send ACK_CANCEL 42
  else:
    return already-complete/not-found according to contract
~~~

Require **authentication/authorization** so one client cannot cancel another tenant's job. If the client sends `CANCEL` just as the result completes, `ACK_CANCEL` must not promise side effects rolled back; only confirm logical cancellation state per contract.

## 25. Graceful shutdown and draining/cancelling in-flight work

When deploying a new version or stopping a service, the goal is:
1. Stop accepting new connections/requests.
2. Give already-accepted short tasks a chance to complete within a grace period.
3. Once the grace period expires, request cancellation of remaining tasks.
4. Close Channels so `channelInactive`/`handlerRemoved` clean up per-Channel state.
5. Shut down worker pools and backend clients after handling active tasks.
6. Verify zero retained `ByteBuf`s, timers, or stuck worker queues remain.

~~~text
RUNNING
  |
  v
DRAINING: stop accepting / reject new work
  |
  +--> completed existing tasks -> final response
  |
  +--> deadline or grace elapsed
            |
            v
      CANCEL PENDING TASKS
            |
            v
      CLOSE CHANNELS
            |
            v
      TERMINATE WORKERS / CLEANUP
~~~

### Do not confuse closing the listening Channel with closing all client Channels

Closing the Channel bound by `ServerBootstrap` only stops the listener from accepting new connections. Active child Channels have independent lifecycles; use a `ChannelGroup`/tracking or `EventLoopGroup` shutdown per policy to ensure per-client cleanup.

One implementation pattern:

~~~java
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

ChannelGroup clients =
    new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

// Inside ChannelInitializer, add child Channel upon acceptance:
clients.add(childChannel);

// Once drain deadline expires, close remaining client Channels:
clients.close();

// Await ChannelGroupFuture on a dedicated shutdown thread if needed.
// Never call await()/sync() inside an EventLoop callback.
~~~

The snippet illustrates lifecycle tracking APIs, not a complete server `main`. The shutdown coordinator must **never block the EventLoop**, never shut down worker pools before deciding how to handle queued/running tasks, and enforce a max grace period so the process never hangs forever.

### Closing the Channel is not stopping durable side effects

If a job already persisted work into a durable system (queue/database batch), closing the Channel may cancel only **waiting for the client reply**, while durable work proceeds. Clearly separate **connection-tied** tasks from **durable/independent** tasks. Never cancel a durable payment by deleting records just because a socket closed.

## 26. Capacity and backpressure alongside cancellation

An application can cancel properly yet still overload if it admits new tasks faster than old tasks actually stop. Counting only the pending map misleads when workers ignore interruption.

| Resource type | How to bound |
| --- | --- |
| Per-Channel pending requests | `MAX_PENDING=8` in demo |
| Worker running threads | Finite core/maxPoolSize |
| Worker queued tasks | Bounded `ArrayBlockingQueue` |
| Per-message input bytes | `LineBasedFrameDecoder` / max payload |
| Global in-flight memory | Semaphore/byte-credit admission |
| Backend active calls | Dedicated pool/limiter for DB/RPC |
| Scheduled deadline tasks | Matches pending requests; cancelled at terminal state |
| Result/response buffers | Bounded per-Channel outbound pending |
| EventLoop task queue | Never schedule completions/tasks unboundedly |
| Retry attempts | Bounded retries + deadlines |

### Logical pending vs. physical running differ

After a timeout, the handler removes the pending entry and could immediately admit another request. Yet if the worker/backend ignored cancellation, old work still consumes CPU, connections, or memory. Therefore:
- **Logical pending count** measures requests still valid to callers.
- **Physical worker count** measures work still consuming resources.
- **Cancellation requested count** does not equal **cancellation acknowledged count**.
- Backend concurrency quotas should return when the backend genuinely finishes, not merely when logical pending state is removed.
- When a circuit breaker opens or the backend slows, reject early instead of creating doomed work certain to time out.

This is key to avoiding the death spiral: **request times out → quota released early → admit new request → old worker still running → worse overload**.

### Backpressure from Channel back to application

If a client stops reading responses, the Channel can become **unwritable**. This signals producers to slow/pause rather than blocking writes automatically. On request completion, responses must not enqueue unboundedly; coordinate `Channel.isWritable`, outbound queues/credits, and write `Future` failures. Responses are small in the demo, yet in production can be files, images, or multiple HTTP chunks.

Never use `channelWritabilityChanged` as a blanket trigger to cancel **all** business work; policy depends on use case: pause result streams, enforce timeouts, or offload to durable storage.

## 27. Protocol-accurate error mapping

This lesson uses a line protocol with **`ERR TIMEOUT`, `ERR OVERLOADED`, `ERR FAILED`, `ERR BUSY`**. When applying to other protocols, map semantics accurately:

| Scenario | Demo raw TCP | Suggested HTTP/1.1 | Suggested WebSocket |
| --- | --- | --- | --- |
| Business deadline expired | `ERR TIMEOUT` | 504 if gateway upstream timeout, or appropriate app code | Application error with `requestId` if connection alive |
| Worker pool full | `ERR OVERLOADED` | 503 Service Unavailable / 429 depending on cause | Application overload reply or close per policy |
| Client sent incomplete request | Incomplete frame | 408 on request read timeout per semantics | Message/framing timeout per protocol |
| Connection already closed | No response sent | Cannot send HTTP response | Never send data frames after Close |
| One task cancelled, connection alive | Remove ID, keep Channel | Per-request cancel if protocol allows | Per-message cancel |
| Server failure | `ERR FAILED` | 500 or specific status | Application error / Close 1011 depending on severity |

**408 and 504 are not synonymous:** HTTP 408 refers to the server waiting on the client's request; 504 typically indicates a gateway/proxy did not receive a timely upstream response. A standalone application endpoint may use 503/422 or an error schema for business timeouts per contract.

### HTTP/2, gRPC, and multiple streams per connection

In HTTP/2, one TCP/TLS Channel can carry many streams. If **one stream is reset or cancelled**, the connection may remain active. Hence **`channelInactive` alone is insufficient**: hook **per-stream** cancellation and index tasks by stream/request ID. gRPC provides its own deadline/cancellation context; bridge cancellation to backends and check completion before replying on closed streams.

### UDP has no equivalent TCP client Channel close

With UDP datagrams, a single server `DatagramChannel` serves many peers. You cannot rely on `channelInactive` of the UDP Channel to detect when a **specific client** stopped waiting. Track `requestId`, peer address, expiry, cancellation messages, and per-peer quotas; cancel when deadlines or session protocols expire.

## 28. Observability: proving cancellation actually works

| Suggested metric | Meaning |
| --- | --- |
| `business_requests_accepted_total` | Requests admitted |
| `business_requests_completed_total` | Completed before deadline |
| `business_requests_timed_out_total` | Expired requests |
| `business_requests_cancelled_disconnect_total` | Cancelled due to Channel inactive |
| `business_requests_cancelled_explicit_total` | Cancelled by app/client command |
| `business_worker_cancel_requested_total` | Cancellation requests sent to worker/backend |
| `business_worker_cancel_acknowledged_total` | Worker/backend actually confirmed stop |
| `business_late_completion_discarded_total` | Completions arriving after terminal state |
| `business_pending_requests` | Still-valid pending IDs |
| `business_worker_queue_depth` | Tasks waiting in worker queue |
| `business_worker_running` | Currently running tasks |
| `business_worker_rejections_total` | Bounded executor rejections |
| `business_time_to_cancel_ms` | Time from cancel request until worker stops |
| `business_request_duration_ms` | Request latency from accept to terminal |
| `business_backend_active_calls` | DB/RPC calls not yet exited |
| `business_pending_bytes` | Retained `ByteBuf`/immutable data still held |
| `business_write_failures_total` | Failed response writes |

Not every metric comes built into Netty; many must be instrumented by your service/workers on events. Never attach arbitrary `requestId`, user ID, or full client-sent URLs as metric labels: cardinality explodes and sensitive data leaks.

### Safe event logging

Log:
- Normalized request ID and controlled correlation/trace IDs.
- Terminal outcome: `COMPLETED` / `TIMEOUT` / `CANCELLED` / `REJECTED`.
- Queue wait, execution, cancel-requested, and cancel-confirmed durations.
- Sampled Channel/session IDs when debugging is needed.
- Exception class, backend service, and cancellation reason.

Never log full payloads, secret tokens, sensitive SQL parameters, or raw `ByteBuf`s. A client flooding malformed/timed-out requests can cause log floods; apply sampling/rate limits.

### Runbook when cancelled tasks rise yet CPU stays high

1. Inspect worker pool active count and queue depth.
2. Check whether workers swallow `InterruptedException` or ignore tokens.
3. Verify backend SDKs cancel handles, enforce timeouts, and release connections.
4. Separate falling logical pending counts from steady physical running counts.
5. Verify cancelled queued `FutureTask`s are purged from the queue.
6. Inspect pending `CompletableFuture` callbacks for retained Channels/`ByteBuf`s long after disconnect.
7. Check circuit breakers, admission control, and retry storms.
8. Run shutdown/disconnect/timeout load tests with deadlines and leak detectors.
9. Fix policies/SDKs instead of merely raising threads, heap, or timeouts.

## 29. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Timing out response only, skipping backend cancel | Tasks still consume resources | `BusinessJob.cancel` and upstream cancellation |
| Calling `CompletableFuture.cancel(true)` alone | Workers can keep running | Hold `FutureTask`/SDK handle + token |
| Calling `Future.get` or `sync` on EventLoop | Blocks I/O/timers, deadlock/tail latency | Non-blocking callbacks |
| Worker calls `ctx.writeAndFlush` directly on completion | Races with timeout/close, stale responses | Marshal to EventLoop and check `Pending` identity |
| Cancelling before removing pending entry | Reentrant completion may emit both `FAILED` and `TIMEOUT` | Remove terminal state before cancelling |
| Not cancelling deadline timer on success | Wasted timer tasks, racing callbacks | Cancel timer when `take()` succeeds |
| Cleaning up only on `channelInactive` | `handlerRemoved` still holds refs | Idempotent cleanup in `handlerRemoved` too |
| Keeping retained `ByteBuf` in queued `Future` | Cancel before start skips `finally` | Owned payload lifecycle or bounded copy |
| Releasing `ByteBuf` in both cancel and worker `finally` | Double-release / use-after-free | Ownership state machine and CAS handoff |
| Unlimited requests per Channel | Per-connection memory/callback explosion | `MAX_PENDING` + per-request deadline |
| Using `Executors.newFixedThreadPool` blindly | Default queue can be unbounded | `ThreadPoolExecutor` + `ArrayBlockingQueue` + `AbortPolicy` |
| Using `CallerRunsPolicy` from EventLoop | Blocking business runs on EventLoop | Abort/reject or safe async admission |
| Clearing pending map and freeing CPU quota immediately on cancel | Physical worker still running | Separate logical vs. physical resource quotas |
| Reusing `requestId` while checking only `containsKey` | Old completion hijacks new request | Compare `Pending` object identity |
| Resetting timeout at every upstream hop | Total request exceeds SLA | Propagate remaining deadline |
| Retrying immediately on timeout without idempotency | Duplicate side effects | Idempotency keys, status lookups |
| Sending `OK` after `ERR TIMEOUT` | Two conflicting final outcomes | Exactly-one-terminal-state check |
| Writing response to closed Channel | Write failures, retained pending data | Check active and clean up; never retry on old Channel |
| Using `ReadTimeoutHandler` as business timeout | Breaks valid long-running requests | Per-request scheduled deadline |
| Assuming client close is detected instantly | Work stays uncancelled on half-open sockets | Deadlines + heartbeats + disconnect cleanup |
| Not logging actual cancellation outcome | Hard to tell if cancels work | Metrics for requested vs. acknowledged |

### Illustrative buggy race example

~~~java
// WRONG: worker callback holds ctx directly with no request-state check.
backendFuture.whenComplete((value, error) -> {
    if (error == null) {
        ctx.writeAndFlush(value); // May already be TIMED OUT or Channel inactive.
    }
});

// WRONG: timeout sends error but never cancels business work.
ctx.executor().schedule(
    () -> ctx.writeAndFlush("ERR TIMEOUT\n"),
    2, TimeUnit.SECONDS);
~~~

Both snippets lack a terminal state owner, cancellation handles, and resource cleanup. **A timeout response is not a task-cancellation mechanism.**

## 30. Design checklist and practice exercises

### Code review checklist

1. Is there an explicit **`requestId` + pending owner** per task?
2. Does the deadline start at request acceptance, including queue wait?
3. Are **per-channel pending**, worker queue, and **global in-flight memory** bounded?
4. Is business logic guaranteed never to block the EventLoop?
5. Do workers expose a **`CancellableJob`/`BusinessJob` handle** rather than only a `CompletableFuture` outcome?
6. Is cancellation non-blocking, idempotent, and wired cooperatively to workers/upstream SDKs?
7. Does the timeout callback remove pending before calling cancel?
8. Are worker completions marshaled back to the Channel EventLoop?
9. Does completion verify **request object identity**, active Channel, and terminal state?
10. Do success/failure/timeout/close cancel the deadline timer exactly once?
11. Does `channelInactive` cancel all tasks still attached to the Channel?
12. Does `handlerRemoved` perform the same cleanup as `channelInactive` idempotently?
13. If EventLoop shuts down, do late callbacks discard results without leaking `ByteBuf`s?
14. If a job cancels before the worker starts, do queued retained `ByteBuf`s have a release path?
15. If a worker is reading a `ByteBuf`, is the cancel path prevented from releasing underneath it?
16. Is releasing physical resource quotas before workers/backends truly finish avoided?
17. Are duplicate side effects prevented when clients retry after timeouts?
18. Are timeouts distinguished from HTTP 408, 504, 503, or other protocol errors?
19. Are half-open Channels, idle/heartbeats, and shutdown grace periods considered?
20. Are there deterministic tests for timeout, late completion, disconnect, and reused `requestId`?
21. Are worker queue rejection, per-channel `BUSY`, and eventual cleanup tested?
22. Are logs/metrics protected from sensitive payloads and high cardinality?
23. If a backend cannot cancel, are there upper-bound deadlines and stale-response protection?
24. On shutdown, who stops accepting, who closes client Channels, and who shuts down worker pools?
25. Have slow-backend/slow-client tests verified memory, EventLoop latency, and worker metrics?

### Exercise A — Timeout wins over completion

Using `ManualService`, send `REQ 42` and advance the event-loop clock past the deadline. Verify:
- Exactly one `ERR 42 TIMEOUT` is received.
- `BusinessJob.cancel` was invoked.
- Late worker completion produces no second response.
- Timer was removed from request state.
- No pending entry lingers for the old request.

### Exercise B — Completion wins over timeout

Send another request and complete it before the deadline. Then advance the clock past timeout. Verify:
- Exactly one `OK` is received.
- No `TIMEOUT` follows `OK`.
- The completed job is not cancelled just because an old timer existed.
- The handler continues serving subsequent requests.

### Exercise C — Disconnect before worker runs

Create a single-threaded executor with a bounded queue; keep the worker busy so a new request sits in the queue. Close the Channel before the new request runs, and verify:
- The queued `FutureTask` is cancelled and removed where supported.
- Pending map and timers are cleaned up.
- Nothing is written to the closed Channel.
- If the task retained a `ByteBuf`, ownership cleanup still runs even though it **never executed**.

### Exercise D — Cancellation after backend created side effects

Simulate an operation that writes data and then blocks before returning ACK. Client times out and retries with the same idempotency key. Design:
- Result state allowing `UNKNOWN`.
- Idempotency key preventing double writes.
- A status API confirming final outcomes.
- Metrics separating cancel requested from backend operation confirmed.
- Never claiming rollback solely from `Future` cancellation.

### Exercise E — Multiple requests on one Channel

Send 8 distinct request IDs, complete them in reverse order, time out one request, and close the Channel while 3 remain. Verify:
- ID correlation works even with out-of-order completion.
- One timed-out ID does not tear down the whole Channel if contract permits.
- Channel close cancels all remaining pending requests.
- Zero late writes occur from timed-out/closed tasks.
- Pending maps, worker reservations, and buffers return to 0 per policy.

### Self-assessment questions

1. Why does client disconnect not necessarily stop workers automatically?
2. When `Future.cancel(true)` returns `true`, can you assert the database transaction rolled back?
3. How do `CompletableFuture.cancel` and `FutureTask.cancel(true)` differ?
4. Why must worker completions be routed back to the EventLoop?
5. How do `channelInactive` and `handlerRemoved` differ in cleanup responsibilities?
6. Why must timeout timers be cancelled on worker success?
7. Why does removing pending before calling `BusinessJob.cancel` prevent duplicate responses?
8. Why might a request ID need object identity or generation checks?
9. If a worker returns a result after `TIMEOUT`, what should be written to the Channel?
10. When a client disconnects mid-flight, should the server try sending `ERR CANCELLED` over that Channel?
11. When does stopping a business operation fail to undo side effects?
12. Why is a bounded executor queue alone not enough to prevent process-wide OOM?
13. If a `Future` is cancelled before its `Runnable` begins, does the `finally` block inside the `Runnable` execute?
14. When holding a `retainedSlice` of a `ByteBuf` across a worker, who releases it if the task never ran?
15. What is the difference between a read idle timeout and a per-request deadline?
16. Why should HTTP 408 and 504 not be collapsed into one error?
17. How do you detect half-open connections when a Channel has not yet reported inactive?
18. When an HTTP/2 stream is cancelled, should the entire TCP Channel be cancelled?
19. How must a UDP server manage per-peer timeouts without TCP disconnects?
20. What makes a cancellation test truly deterministic?
21. Which metrics distinguish logical cancellation from physical worker termination?
22. Why must `CallerRunsPolicy` not be used on the EventLoop?
23. When work is submitted via async RPC, what information must the cancel handle hold?
24. During system shutdown, what does the ordering of stop accept, drain, cancel, close, and worker shutdown affect?
25. When should requests be rejected before submission rather than relying solely on timeouts?

### Guiding answers

- **1–4:** Cancellation is a cooperative request; completions must return to the EventLoop to protect shared request state.
- **5–10:** Lifecycle hooks, timers, and exactly-one-terminal ownership guarantee no late responses.
- **11–14:** Side effects and retained `ByteBuf`s are not automatically undone/freed when a `Future` cancels.
- **15–19:** Business deadlines and transport/stream/peer lifecycles are distinct boundaries.
- **20–25:** Tests should deterministically control clocks/completions; bounded admission, cleanup, and physical resource metrics are essential.

## 31. References and conclusion

- [Netty 4.1 — ChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html): `channelInactive`, `exceptionCaught`, lifecycle, and inbound events.
- [Netty 4.1 — ChannelHandler](https://netty.io/4.1/api/io/netty/channel/ChannelHandler.html): `handlerAdded`/`handlerRemoved` and cleanup duties.
- [Netty 4.1 — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html): asynchronous I/O completion; never block EventLoop.
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html): `advanceTimeBy`, `runScheduledPendingTasks`, and pipeline testing.
- [Netty 4.1 — IdleStateHandler](https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html): idle events distinct from per-request deadlines.
- [Netty 4.1 — ReadTimeoutHandler](https://netty.io/4.1/api/io/netty/handler/timeout/ReadTimeoutHandler.html): read inactivity timeout and Channel close policy.
- [Netty 4.1 — LineBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html): TCP line framing and bounds.
- [Netty 4.1 — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html): inbound `autoRelease` semantics.
- [Netty — Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): `retain`/`release` and ownership across async boundaries.
- [Java 17 — Future](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): `cancel` and `mayInterruptIfRunning`.
- [Java 17 — CompletableFuture](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html): completion, callbacks, and cancellation semantics.
- [Java 17 — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): bounded queues, rejection, and shutdown.
- [Java 17 — ScheduledExecutorService](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html): deadline scheduling/cancel semantics.

**Illustrative scope limits:** Code snippets use Netty 4.1.x, Java 8+, and JUnit Jupiter APIs. `ManualService` deliberately skips real cancellation to test late completions. The example server omits authentication/authorization, idempotency storage, TLS, production logging, a full graceful shutdown coordinator, or a global admission budget. No Gradle build/tests were executed during authoring this Markdown lesson; verify and apply Content QA per module workflow.

**Remember:** **Timeout or Channel close must revoke the request's right to emit a response and must request cancellation of running work**, yet cancellation does not mean workers/backends stop immediately or side effects rolled back. In Netty, keep request state **on the EventLoop**, pair **deadline timers + cancellable work handles + bounded executors**, remove the request from pending before cancelling, and verify exact **object identity** before every final response. Clean up timers, workers, pending state, and `ByteBuf`s across **completion, timeout, `channelInactive`, `handlerRemoved`, and shutdown**; test late completions, unstarted queued tasks, reused `requestId`s, and resource limits so the system stays correct when networks or backends fail.
