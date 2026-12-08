# Stop Accepting Work and Wait for In-Flight Tasks

When a Netty process needs to stop for a new deployment, configuration change, or machine shutdown, closing sockets immediately can drop running requests. A request may have already left the EventLoop to run on a business executor, be waiting on an external service, or have produced a response not yet written to the socket. Therefore, the stop lifecycle needs a **drain** phase: stop accepting new work, allow accepted work to finish within a bounded time, and only then close network resources and executors.

In this lesson, you will build a graceful shutdown procedure for a Netty application, accurately track in-flight tasks, coordinate between the listener, child connections, EventLoop, and business executor, and handle drain deadline expiration.

After this lesson, you will be able to:

- Distinguish between stopping connection acceptance, stopping request acceptance, and completing in-flight requests.
- Design monotonic lifecycle states that are safe to call repeatedly.
- Track in-flight requests across both asynchronous work and response writes.
- Close listeners, drain current connections, and stop EventLoops in the right order.
- Set deadlines, cancel remaining work, and observe shutdown results.

## 1. Why Drain Before Stopping

A Netty server typically has multiple concurrent layers of work:

1. **Listening channel** accepts new TCP connections.
2. **Child channel** represents each accepted connection.
3. **Request or message** decoded from a child channel.
4. **Business task** possibly offloaded to a dedicated executor to avoid blocking the EventLoop.
5. **Outbound write** sends the response through the pipeline and writes data to the socket.

Closing the listening channel only stops the server from accepting additional connections. Already-created child channels can still remain alive. Closing a child channel also does not guarantee that a business task offloaded to an executor stops immediately; that task may keep running and attempt to write its result to a closed channel.

Conversely, counting open channels does not tell you how many requests are still in progress. A keep-alive connection may be idle, may carry multiple concurrent streams, or may have running tasks even after the client disconnected the channel.

Hence, at least three distinct concepts must be managed:

| Concept | Meaning | Used to Decide |
|---|---|---|
| Open connections | Number of active channels | When the channel group can be closed |
| In-flight requests | Application work accepted but not yet finished | When drain is complete |
| Queued tasks | Accepted work not yet executing | Whether to wait, reject, or cancel on expiration |

A request should only be considered complete once its execution path reaches the end point committed by the application. For a request/response server, this point is usually when the business operation completes and the response write future finishes. If the counter is decremented as soon as the business method returns, shutdown might close the channel before the response is written.

## 2. Lifecycle State Model

Represent the server lifecycle with explicit states:

```mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> READY
    READY --> DRAINING: readiness down and stop accepting work
    DRAINING --> STOPPING: no requests left or deadline expired
    STOPPING --> TERMINATED
    READY --> STOPPING: fatal error
    DRAINING --> STOPPING: fatal error
```

- `STARTING`: initializes EventLoopGroup, pipelines, listeners, and dependencies.
- `READY`: accepts new connections and requests.
- `DRAINING`: rejects new work, keeps accepted work so it has a chance to complete.
- `STOPPING`: closes remaining channels, stops executors and EventLoopGroups.
- `TERMINATED`: resources have terminated.

State transitions go strictly in one direction. Once in `DRAINING`, do not transition back to `READY`; to resume serving, create a new lifecycle or restart the instance. The shutdown command should be idempotent: calling it multiple times shares one stop sequence and does not double-close resources across competing execution paths.

This state should be managed by a server-level lifecycle component. Do not let individual handlers decide on their own to close the application's entire EventLoopGroup.

## 3. Graceful Shutdown Sequence

A typical sequence consists of the following steps.

### Step 1: Mark Instance No Longer Ready

Set instance readiness to false so load balancers or service discovery stop routing new traffic to the instance. If infrastructure needs time to propagate state, wait a short bounded interval before closing the listener.

Readiness is only a coordination signal. It does not replace application-layer admission control: requests can still arrive over existing connections, from internal clients, or from stale load balancers.

### Step 2: Block New Requests at the Application Layer

Switch the request admission gate to closed. Handlers check this gate before queuing requests or calling business services. Requests arriving after the state transition must receive an appropriate rejection response or be closed per protocol.

Checking the gate and incrementing the counter must be logically atomic. If checking `accepting` and incrementing `inFlight` are separate, shutdown could observe zero in-flight and complete while a new request just slipped past the check.

### Step 3: Close the Listening Channel

Call `serverChannel.close()` to stop accepting new TCP connections. `serverChannel` is the channel bound by `ServerBootstrap`; this operation does not automatically close already-accepted child channels.

Register child channels into a `ChannelGroup` right when they are created—for example, in `ChannelInitializer`. This enables the lifecycle manager to close remaining connections after the drain phase. Close the listener only after the admission gate has switched to rejecting so connections arriving during the transition window do not introduce new work into the system.

### Step 4: Wait for Accepted Requests to Complete

Wait for the in-flight counter to reach zero or hit the deadline. The counter must include requests already submitted to the business executor that have not started executing yet. Increment the counter before submitting the task, and decrement it exactly once when the request finishes, fails, or is canceled.

For request/response, decrement the counter after the response write future completes. If the client closed the connection earlier, the write future may fail; the future's listener must still release the lease so drain does not hang.

### Step 5: Close Child Channels and Stop Executors

Once drain completes, close any still-open child channels. Then stop the business executor, wait for it to terminate within a bounded time, and call `shutdownGracefully` on worker and boss EventLoopGroups.

If drain expires, cancel remaining work per application policy, close child channels, and proceed with a controlled shutdown. Do not keep the process alive indefinitely just because an external dependency has not returned.

## 4. Tracking In-Flight Requests with a Lease

A simple counter can be decremented twice if both a success callback and an error branch run. Use a lease with an idempotent `close()` operation: a request acquires a lease when accepted and releases the lease along every termination path.

The example below uses `CompletableFuture` to signal when no requests remain. Synchronization only protects state and the counter; completing the future occurs outside the lock so callbacks do not execute under lock.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.atomic.AtomicBoolean;

public final class RequestDrain {
    private final Object lock = new Object();
    private boolean accepting = true;
    private long inFlight;
    private final CompletableFuture<Void> drained = new CompletableFuture<>();

    public Lease tryAcquire() {
        synchronized (lock) {
            if (!accepting) {
                return null;
            }
            inFlight++;
            return new Lease(this);
        }
    }

    public CompletionStage<Void> stopAccepting() {
        boolean complete;
        synchronized (lock) {
            accepting = false;
            complete = inFlight == 0;
        }
        if (complete) {
            drained.complete(null);
        }
        return drained;
    }

    public long inFlight() {
        synchronized (lock) {
            return inFlight;
        }
    }

    private void release() {
        boolean complete;
        synchronized (lock) {
            if (inFlight == 0) {
                throw new IllegalStateException("No request lease to release");
            }
            inFlight--;
            complete = !accepting && inFlight == 0;
        }
        if (complete) {
            drained.complete(null);
        }
    }

    public static final class Lease implements AutoCloseable {
        private final RequestDrain owner;
        private final AtomicBoolean released = new AtomicBoolean();

        private Lease(RequestDrain owner) {
            this.owner = owner;
        }

        @Override
        public void close() {
            if (released.compareAndSet(false, true)) {
                owner.release();
            }
        }
    }
}
```

`tryAcquire()` both checks `accepting` and increments `inFlight` inside the same synchronized block. `stopAccepting()` closes the admission gate and completes the future immediately if no requests remain. If requests are still active, the final `Lease.close()` will complete the future.

The lease also guards against multiple branches attempting to release the same request. Even if the response write callback, a timeout callback, and an error handler all call `close()`, the counter decrements only once. In production code, still log lifecycle errors to catch execution paths that do not terminate properly.

## 5. Attaching Leases to Pipeline and Business Tasks

The handler must acquire a lease before dispatching work. If it cannot acquire a lease, the request arrived after the server started draining and must be rejected.

The following example illustrates a request/response handler. `Request`, `Response`, and `service` represent the application's domain model:

```java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;

void onRequest(ChannelHandlerContext ctx, Request request) {
    RequestDrain.Lease lease = drain.tryAcquire();
    if (lease == null) {
        ctx.writeAndFlush(serviceUnavailable());
        return;
    }

    final CompletionStage<Response> operation;
    try {
        operation = service.handle(request);
    } catch (RuntimeException error) {
        writeAndRelease(ctx, errorResponse(error), lease);
        return;
    }

    operation.whenComplete((response, error) -> {
        Runnable writeOnEventLoop = () -> {
            Response outgoing =
                    error == null ? response : errorResponse(error);
            writeAndRelease(ctx, outgoing, lease);
        };

        if (ctx.executor().inEventLoop()) {
            writeOnEventLoop.run();
        } else {
            try {
                ctx.executor().execute(writeOnEventLoop);
            } catch (RejectedExecutionException rejected) {
                lease.close();
                // Log: EventLoop can no longer accept the response write callback.
            }
        }
    });
}

void writeAndRelease(
        ChannelHandlerContext ctx,
        Response response,
        RequestDrain.Lease lease) {
    try {
        ChannelFuture write = ctx.writeAndFlush(response);
        write.addListener(future -> lease.close());
    } catch (RuntimeException writeError) {
        lease.close();
        ctx.fireExceptionCaught(writeError);
    }
}
```

In this example, the business operation callback can run on any thread. Writing the response is routed back to the channel's EventLoop to respect Netty's processing model. The lease is only released when the write future finishes, even if the write operation fails.

In production code, ensure `service.handle()` always returns a valid stage or throws a synchronous exception. If submitting the business task to an executor is rejected, release the lease and return an appropriate error. If the callback cannot be posted back to the EventLoop because the executor rejected the task, record the error and release the lease so drain does not stall.

If the handler extends `SimpleChannelInboundHandler`, the message is normally auto-released after `channelRead0` returns. Do not keep a released `ByteBuf` for asynchronous processing. Convert necessary data to an immutable DTO or explicitly pair `retain()` and `release()`. The drain counter manages request lifecycle, while reference counting manages memory; these two mechanisms solve different problems.

### Queued Tasks Are Also In-Flight

Suppose a handler receives a request and submits it to an executor:

```java
RequestDrain.Lease lease = drain.tryAcquire();
if (lease == null) {
    reject(ctx);
    return;
}

try {
    businessExecutor.execute(() -> processAndReply(ctx, request, lease));
} catch (RejectedExecutionException rejected) {
    lease.close();
    reject(ctx);
}
```

The lease is acquired before `execute()`, so requests sitting in the queue are also counted. When shutdown starts, the admission gate closes; already-submitted tasks remain in the in-flight count and are awaited until they finish or get canceled.

If you only increment the counter when the task starts executing, the queue may still hold requests while drain reports completion. Then the executor or EventLoop gets stopped before the queued task gets a chance to run.

## 6. Coordinating Listener, Child Channels, and EventLoopGroup

The lifecycle manager must retain references to the created resources:

- `serverChannel`: bound listening channel.
- `childChannels`: `ChannelGroup` containing connections accepted by the server.
- `RequestDrain`: admission gate and drain signal.
- `businessExecutor`: executor running business logic if the application offloads work.
- `workerGroup` and `bossGroup`: the server's EventLoopGroups.
- `shutdownCoordinator`: dedicated executor to coordinate shutdown without blocking the EventLoop.

The example below focuses on API call ordering. Readiness, cancellation, and logging functions are provided by the application:

```java
void beginShutdown() {
    markReadinessDown();
    CompletionStage<Void> drained = requestDrain.stopAccepting();

    serverChannel.close().addListener(listenerClosed -> {
        if (!listenerClosed.isSuccess()) {
            logListenerCloseFailure(listenerClosed.cause());
        }

        drained.toCompletableFuture()
                .orTimeout(30, TimeUnit.SECONDS)
                .whenCompleteAsync((ignored, error) -> {
                    if (error != null) {
                        cancelOutstandingRequests();
                    }

                    childChannels.close().addListener(childrenClosed ->
                            shutdownCoordinator.execute(() -> {
                                if (error == null) {
                                    businessExecutor.shutdown();
                                } else {
                                    businessExecutor.shutdownNow();
                                }

                                try {
                                    if (!businessExecutor.awaitTermination(
                                            5, TimeUnit.SECONDS)) {
                                        businessExecutor.shutdownNow();
                                    }
                                } catch (InterruptedException interrupted) {
                                    businessExecutor.shutdownNow();
                                    Thread.currentThread().interrupt();
                                }

                                workerGroup.shutdownGracefully(
                                        0, 5, TimeUnit.SECONDS);
                                bossGroup.shutdownGracefully(
                                        0, 5, TimeUnit.SECONDS);
                            }));
                }, shutdownCoordinator);
    });
}
```

This snippet uses `CompletableFuture.orTimeout`, available since Java 9. For Java 8, you can use `ScheduledExecutorService` to complete a timeout future or use an equivalent deadline mechanism. Ensure `shutdownCoordinator` is a separate executor, not the `businessExecutor` being shut down.

Points to note:

- Close the listener after the admission gate is closed. Closing the listener does not automatically close child channels.
- Wait for drain on the coordinating executor. `ChannelFuture` callbacks typically run on the EventLoop; do not call `awaitTermination()`, `sync()`, or potentially long-blocking `get()` from those callbacks.
- Close child channels only after drain completes or the deadline expires. Upon expiration, clients may not receive responses; client retry policy must account for the possibility that the request was processed even though the result never arrived.
- Wait for child channels to close before shutting down the worker EventLoopGroup, because channel closing still requires the EventLoop to execute.
- `shutdownGracefully(quietPeriod, timeout, unit)` returns a future. If you need to confirm the process has terminated, wait on `terminationFuture()` from a coordinating or external management thread, not directly on the EventLoop.

In applications with multiple server listeners or multiple EventLoopGroups, the lifecycle manager must close all listeners, drain corresponding request groups, and only stop groups no longer used by any other resource.

## 7. Handling Deadlines and Tasks That Cannot Finish

Drain should not wait forever. Set an overall deadline based on normal processing times, dependency timeouts, and time needed for resource cleanup.

When the deadline expires:

1. Record the number of remaining in-flight requests and the age of the oldest request.
2. Request cancellation of cancelable tasks via `Future.cancel(true)`, cancellation tokens, or dependency APIs.
3. Stop submitting new work and close remaining child channels.
4. Stop the business executor; use `shutdownNow()` once wait time expires.
5. Continue stopping EventLoopGroups and record any incomplete steps.

`cancel(true)` only sends an interrupt signal. Business tasks must cooperate by checking interrupts or cancellation tokens; I/O calls to external services also need their own timeouts. There is no mechanism guaranteeing safe forced termination of arbitrary running Java code.

Distinguish per-request timeouts from the shutdown deadline. An individual request can have a shorter timeout to terminate itself before the entire server hits its limit. The shutdown deadline is the final cap for the entire drain process, not an excuse to stretch individual request timeouts indefinitely.

If a request has already produced side effects yet the response never reached the client, the client may resend after the connection closes. For non-idempotent operations such as order creation or charging funds, application-layer idempotency keys or deduplication mechanisms are required. Graceful shutdown reduces the likelihood of lost responses but cannot guarantee clients always know the exact outcome of a request if the connection drops.

## 8. Protocol-Specific Drain

Admission control and termination signals depend on the application protocol:

| Protocol | How to Stop Accepting New Work | How to Handle In-Flight Work |
|---|---|---|
| HTTP/1.1 | Mark server draining; return rejection response or request connection close for new requests | Finish current response, send `Connection: close` when appropriate, then close keep-alive |
| HTTP/2 | Send `GOAWAY` per HTTP/2 rules so peer stops opening new streams | Let allowed streams finish within the deadline |
| WebSocket | Reject new business messages or send a server-stopping notice | Finish in-progress messages, perform close handshake if time remains |
| Custom TCP | Use admission state at the message or frame layer | May define a control frame signaling stop; TCP has no application-level drain message |
| UDP | Stop pushing new datagrams onto the business queue | Track accepted datagrams and process the queue up to the deadline |

Do not apply the exact same connection-closing approach to every protocol. For example, closing an HTTP/2 connection immediately cuts many active streams; with HTTP/2, `GOAWAY` provides a better drain signal. For custom TCP, if the protocol lacks a control frame, the server must rely on the admission gate and socket closing policy.

## 9. Observing Drain Progress

The following metrics and logs help identify which step the server is stopping at:

| Signal | Interpretation |
|---|---|
| Lifecycle state | Whether the instance is `READY`, `DRAINING`, or `STOPPING` |
| In-flight requests | Number of requests accepted but not yet finished |
| Active child channels | Number of connections still open after listener close |
| Business queue depth | Accepted work not yet picked up for processing |
| Rejected during drain | Number of requests rejected after admission closed |
| Drain duration | Time from drain start until completion |
| Drain timeout count | Number of times forced shutdown was triggered |
| Cancelled task count | Number of tasks that received cancellation signals |
| Failed outbound writes | Responses that failed to write before channel closure |

Attach correlation IDs or request IDs to logs to trace request receipt, business task submission, processing completion, and write future completion. Avoid logging sensitive payloads. When drain drags on, signals such as non-decreasing in-flight counts, rising queue depth, or timeouts on a dependency group help narrow down the root cause.

Do not rely solely on active channel count as the drain-completion criterion. An open channel may have no work; a closed channel can still leave a business task running.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Closing all child channels right on stop signal | Running requests lose connections and responses | Close admission, wait for drain, then close child channels |
| Closing only the listening channel | Existing connections keep sending new requests | Enforce admission checks at the request or stream layer |
| Counting requests when the business task starts running | Misses tasks sitting in the queue | Increment counter before submitting task |
| Decrementing counter as soon as business method returns | Response may not have finished writing | Release lease when write future finishes |
| Releasing lease on multiple branches without idempotency | Incorrect or negative counter | Use a lease whose `close()` decrements only once |
| Blocking EventLoop with `await()` or `sync()` | EventLoop cannot process writes, closes, or callbacks | Coordinate shutdown on a dedicated thread |
| No deadline | One hung task keeps the process alive indefinitely | Enforce an overall deadline and cancellation policy |
| Stopping EventLoopGroup before closing channels | Remaining close/write operations are not handled properly | Close listener and child channels first, then stop the group |
| Retaining auto-released `ByteBuf` in async tasks | Reference count error or invalid memory read | Copy data or manage `retain()`/`release()` properly |

## 11. Verifying the Procedure

Drain can be verified using a test server and a business operation that can be intentionally held via a latch or future.

1. Open a client connection and send request A. Hold A's business operation incomplete.
2. Send the shutdown signal. Confirm readiness goes down, listener closes, and the admission gate rejects request B.
3. Confirm request A continues processing and its response is written before the child channel closes.
4. Release operation A. Confirm in-flight drops to zero, the child channel closes, and the EventLoopGroup reaches termination.
5. Re-run the test while holding A past the deadline. Confirm timeout is recorded, cancellation is requested, the channel closes, and the process proceeds with shutdown.
6. Call shutdown twice almost simultaneously. Confirm only one drain sequence runs and no lease is released twice.
7. Force the business executor to reject task submission. Confirm the lease is released and the request receives an appropriate error.

These verifications focus on lifecycle ordering and completeness. For asynchronous handlers, test success paths, synchronous exceptions, stage exceptions, write failures, executor rejections, and channel closes while a request is in flight.

## 12. Implementation Checklist

When introducing graceful shutdown to a Netty server, proceed in order:

1. Define the exact unit of work to drain: request, stream, message, or operation.
2. Create lifecycle state and an admission gate shared across relevant handlers.
3. Register child channels into `ChannelGroup` right when each channel is created.
4. Issue a lease before processing or queuing a request; release the lease exactly once across all exit paths.
5. Lower readiness, close the admission gate, and close the listening channel.
6. Wait for drain until the counter hits zero or the deadline expires.
7. On expiration, cancel remaining work where possible, then close child channels.
8. Stop the business executor and EventLoopGroups in resource-dependency order.
9. Record drain duration, remaining task count, cancellations, and resource close errors.

A solid stop procedure guarantees that every accepted request reaches an observable terminal state: completed, failed, or canceled by deadline. This makes deploying and operating Netty servers more reliable, while clarifying the bounds for requests that may be interrupted when the process is forced to stop.
