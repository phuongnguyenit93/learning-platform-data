# Future Not Completing or EventLoop Blocked

In Netty, an I/O operation typically returns a Future to report its outcome upon completion. If a Future stays pending, callbacks never run, or multiple connections turn slow together, you must determine whether the operation genuinely has not finished, listeners are not being executed, or the EventLoop has no capacity left to process work.

This lesson focuses on two frequently confused situations: a Future not completing and an EventLoop being blocked or overloaded. Examples use common Netty 4.x APIs; verify against your actual library version when applying them.

After this lesson, you can:

- Distinguish between a pending Future, a failed Future, and a delayed listener.
- Determine whether an EventLoop is blocked, overloaded, or simply waiting normally for I/O.
- Identify root causes from thread dumps, logs, handler execution times, and Channel write states.
- Write asynchronous handlers, offload blocking tasks to appropriate executors, and set timeouts at the right layers.
- Check Promise completion paths to avoid creating Futures that never resolve.

## 1. Identifying the Symptom Accurately

Not every Future that has not returned a result indicates an EventLoop bug. First establish the observed state and blast radius.

| Symptom | Signs to check | Initial interpretation |
|---|---|---|
| Future still pending | `isDone()` returns `false` for a long time | Operation has not completed, Promise was never completed, or processing is delayed |
| Future completed with failure | `isDone()` is `true`, `isSuccess()` is `false`, `cause()` holds error | This is a failed outcome; handle the error rather than continuing to wait |
| Future finished yet listener ran late | Future state changed, listener logs appear late | Listener's executor may be busy or the task queue is backed up |
| Multiple Channels on same EventLoop slow | Latency rises across multiple connections simultaneously | Shared EventLoop may be blocked or overloaded |
| Only one write operation is waiting | Other Channels behave normally; outbound buffer grows or Channel is not writable | Check flushing, peer read speed, and backpressure |
| Connection not established | `connect()` Future has not completed | Check DNS, network, connect timeout, and EventLoop state |
| `closeFuture()` not completed | Channel is still open | Usually normal; this Future completes only when the Channel closes |

In Netty, `ChannelFuture` represents the outcome of an operation bound to a Channel. Once a Future completes, distinguish success from failure:

- `isDone()` indicates whether the Future has reached a result.
- `isSuccess()` indicates whether the operation succeeded.
- `cause()` provides the failure reason when the operation failed.
- `addListener()` registers a callback to handle the result without blocking the calling thread.

A Future completing at the I/O layer does not mean the remote application has read, processed, or persisted the data. When business confirmation is needed, the protocol must provide an application-layer response or acknowledgement.

## 2. How Does the EventLoop Relate to Futures?

An EventLoop both monitors I/O events for its registered Channels and executes tasks submitted to it. One EventLoop typically serves many Channels. Consequently, if a handler blocks the EventLoop thread, other Channels assigned to that EventLoop can experience delays in reading, writing, event handling, and listener execution.

Pipeline callbacks run on the Channel's EventLoop by default. A `ChannelFuture` listener also typically runs on the executor attached to that Future. Therefore, listeners must stay brief and never perform blocking work.

The following calls can block a thread:

- `ChannelFuture.sync()` and `await()` waiting for a Future to finish.
- `Future.get()` or `CompletableFuture.join()` waiting for a result.
- Synchronous JDBC, synchronous HTTP client calls, file I/O, or blocking network operations.
- `Thread.sleep()`, waiting on locks, semaphores, or another thread.
- Heavy computation loops or processing oversized messages directly inside a handler.

Netty includes detection for certain cases where blocking wait operations on a Netty Future are invoked directly on the EventLoop and may throw `BlockingOperationException` if the Future is not yet done. This safeguard does not cover all blocking APIs: for instance, `CompletableFuture.join()` or synchronous JDBC libraries can still stall the EventLoop thread.

An easily missed detail is that `ctx.executor().execute(...)` typically submits the task back to the handler's own executor, which may be the current EventLoop itself. This is useful for serializing operations on the EventLoop, but it does not automatically offload blocking work to another thread.

## 3. Diagnostic Procedure

### Step 1: Identify Which Future Is Being Observed

Record the operation that created the Future and its expected completion condition. For example:

- A `connect()` Future completes when the connection attempt succeeds or fails.
- A `writeAndFlush()` Future reflects transport-level processing of the write and flush operations.
- `closeFuture()` completes when the Channel closes.
- An application-created Promise completes only when application code calls the corresponding completion method.

Do not use a single combined Future to represent multiple distinct phases. For a request, separate connection wait time, business processing time, write time, and application response wait time.

### Step 2: Log Start and Completion Timestamps

Logs should include Channel ID, peer address, thread name, operation type, elapsed duration, and failure cause. Use `System.nanoTime()` to measure intervals because it is a monotonic clock suited for elapsed time.

Example tracking a write operation:

~~~~java
long startedAt = System.nanoTime();

ChannelFuture writeFuture = ctx.writeAndFlush(response);
writeFuture.addListener((ChannelFutureListener) future -> {
    long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
        System.nanoTime() - startedAt
    );

    if (future.isSuccess()) {
        logger.debug(
            "write completed channel={} remote={} elapsedMs={} thread={}",
            ctx.channel().id().asShortText(),
            ctx.channel().remoteAddress(),
            elapsedMs,
            Thread.currentThread().getName()
        );
    } else {
        logger.warn(
            "write failed channel={} remote={} elapsedMs={}",
            ctx.channel().id().asShortText(),
            ctx.channel().remoteAddress(),
            elapsedMs,
            future.cause()
        );
    }
});
~~~~

The listener above only records the outcome and logs. Never call `sync()`, `await()`, `get()`, or perform long business work inside a listener. A success log for a write operation also does not replace an application protocol acknowledgement.

### Step 3: Trace the Operation's Execution Path

If the Future has not completed, trace from where the Future was created to where it must be completed:

- For `write()`, verify the pipeline called `flush()` or used `writeAndFlush()`. `write()` places messages in the outbound buffer; without flushing, the operation may keep waiting to be pushed down to the transport.
- For `connect()`, check DNS, target address, reachability, connect timeout, and logged errors.
- For custom Promises, locate every success, failure, cancellation, and exception branch. Every branch must make an explicit completion decision.
- For tasks submitted to another executor, check whether the executor was shut down, rejected tasks, or ran out of workers.
- For `closeFuture()`, confirm whether code is waiting for Channel closure while the Channel is intentionally designed to stay open.

Do not conclude the peer is not reading data solely because a write Future is pending. Check writable state, outbound buffer size, peer read speed, and backpressure mechanisms.

### Step 4: Capture Thread Dumps

Take thread dumps while the incident is occurring. On a JVM, you can run:

~~~~text
jcmd <pid> Thread.print
~~~~

Look for threads named like `nioEventLoopGroup-...` or the EventLoop names configured by the application. Capture at least two dumps a few seconds apart to see whether stack traces change.

Common patterns:

| Stack or state | Interpretation |
|---|---|
| EventLoop inside `Future.get()`, `CompletableFuture.join()`, or similar wait | Handler or listener is likely blocking to wait for a result |
| EventLoop inside JDBC, synchronous HTTP client, file read, or blocking socket | Synchronous I/O work is occupying Netty's I/O thread |
| EventLoop in `BLOCKED` state waiting on monitor | Lock contention; find the thread holding the lock |
| EventLoop in `RUNNABLE` state with identical computation stack across dumps | Likely running a tight loop or excessively heavy CPU work |
| EventLoop in `Selector.select`, `epollWait`, or equivalent polling | Usually normal idle I/O waiting when no work is ready |
| Stack changes continuously yet latency remains high | EventLoop may be overloaded by a high volume of messages or tasks |

Reading only `RUNNABLE`, `WAITING`, or thread names is insufficient to draw conclusions. Combine stack traces, CPU utilization, handler duration logs, and the count of affected Channels.

### Step 5: Correlate Blast Radius and Metrics

- If multiple Channels on the same EventLoop are slow, focus on that thread and the handlers running on it.
- If only a single Channel is slow, check connection state, outbound buffer, peer, and request-specific logic.
- Track per-handler execution duration, pending task counts, per-thread CPU, Channels per EventLoop, and Channel writable state.
- If listeners and timeout tasks also execute late, that is a strong sign the relevant executor is not being scheduled on time.

Tag metrics by EventLoop or Channel group when possible. An application-wide average can hide a single EventLoop that is severely congested.

## 4. Common Causes and Fixes

### 4.1. Waiting on a Future Directly Inside the EventLoop

A classic mistake is calling `sync()`, `await()`, or waiting on a business Future directly inside `channelRead()`:

~~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    CompletableFuture<Response> future = service.handleAsync(msg);

    // Wrong: join() holds the thread executing the handler until a result arrives.
    Response response = future.join();

    ctx.writeAndFlush(response);
}
~~~~

If the business task needs a callback to run on the same EventLoop to finish, waiting directly on the EventLoop creates a deadlock cycle: the EventLoop waits for the Future while the callback needs that EventLoop to execute. With Netty Futures, some cases are detected and throw `BlockingOperationException`; with other APIs, the thread can hang without an equivalent warning.

The fix is to chain via callbacks or offload blocking work to a business executor. When synchronous waiting is needed in tests or startup code outside the EventLoop, always set a timeout and handle timeout outcomes explicitly.

### 4.2. Running Blocking Business Logic Inside a Handler

If a handler must call a synchronous service, move that part to an executor with bounded workers and a bounded queue. When the result arrives, dispatch the write operation back onto the Channel's executor.

The example below assumes the decoder has already converted the message into a regular `Request` object, no longer a reference-counted `ByteBuf`:

~~~~java
public final class RequestHandler
        extends SimpleChannelInboundHandler<Request> {

    private final Executor businessExecutor;
    private final RequestService service;

    public RequestHandler(
            Executor businessExecutor,
            RequestService service) {
        this.businessExecutor = businessExecutor;
        this.service = service;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            Request request) {

        CompletableFuture
            .supplyAsync(() -> service.handle(request), businessExecutor)
            .whenComplete((response, error) -> {
                try {
                    ctx.executor().execute(() -> {
                        if (!ctx.channel().isActive()) {
                            return;
                        }

                        if (error != null) {
                            ctx.fireExceptionCaught(error);
                            return;
                        }

                        ctx.writeAndFlush(response)
                            .addListener((ChannelFutureListener) write -> {
                                if (!write.isSuccess()) {
                                    logger.warn(
                                        "Cannot write response for channel {}",
                                        ctx.channel().id().asShortText(),
                                        write.cause()
                                    );
                                }
                            });
                    });
                } catch (RejectedExecutionException rejected) {
                    logger.warn(
                        "EventLoop rejected response task for channel {}",
                        ctx.channel().id().asShortText(),
                        rejected
                    );
                }
            });
    }
}
~~~~

In this example:

- `businessExecutor` must be configured with bounded workers and a bounded queue. An unbounded queue can turn a transient bottleneck into sustained memory growth.
- `ctx.executor().execute()` routes response writing back to the handler's executor so the Channel is accessed on its proper execution context.
- Handle cases where the Channel has already closed and where the executor rejects the task.
- The write listener only logs failures; if retries are needed, implement proper retry policy, limits, and idempotency handling.
- If the message passed to another thread is a `ByteBuf` or another reference-counted object, define ownership clearly. You may need to retain before handing off and release exactly once after use; never hold onto a message that was auto-released by the handler.

Another option is attaching a blocking handler to a `DefaultEventExecutorGroup` when adding it to the pipeline:

~~~~java
EventExecutorGroup businessGroup = new DefaultEventExecutorGroup(8);

pipeline.addLast(
    businessGroup,
    "businessHandler",
    new BlockingBusinessHandler(service)
);
~~~~

This shifts handler execution to the executor group. Manage the group's lifecycle and shutdown alongside the application, size the workers appropriately, and monitor queues. If all workers in the group become blocked, handlers assigned to the group will still experience delays. Do not use an unbounded executor to mask a slow downstream service.

### 4.3. Writing Without Flushing

The following snippet leaves messages sitting in the outbound buffer:

~~~~java
ctx.write(response);
~~~~

Without a subsequent flush, the write may not be pushed down to the transport and its associated Future may stay pending. When immediate sending is desired, use:

~~~~java
ctx.writeAndFlush(response);
~~~~

If intentionally batching multiple messages to reduce flushes, define explicit flush points, bound pending data, and handle when the Channel becomes non-writable.

### 4.4. Custom Promise Not Completed on All Branches

When creating a Promise manually, the application is responsible for completing it. An early return, a swallowed exception, or an uninvoked callback can leave the Future waiting indefinitely.

Example of safer completion:

~~~~java
Promise<Result> promise = ctx.executor().newPromise();

try {
    Result result = calculate();
    promise.trySuccess(result);
} catch (Throwable cause) {
    promise.tryFailure(cause);
}
~~~~

In production code, avoid catching `Throwable` blindly without an appropriate error handling strategy. For asynchronous tasks, complete the Promise even when task submission fails, the executor rejects the task, the task is cancelled, or a timeout triggers. Use `trySuccess()` and `tryFailure()` when multiple paths may race to complete it; check the return value if you need to know whether the Promise was already completed earlier.

When using timeouts, handle the race between the real result and the timeout. Only one result should be accepted; a late-arriving task must not overwrite an already completed outcome.

### 4.5. Listeners Doing Too Much Work

Listeners execute when a Future completes, usually on the executor bound to the Future. If a listener runs database queries, synchronous HTTP calls, or heavy CPU work, it can block the EventLoop just like a blocking handler.

Keep listeners short: check `isSuccess()`, inspect `cause()`, update small state, or schedule follow-up work. Offload long processing to a business executor.

### 4.6. EventLoop Overloaded Without Explicit Blocking Calls

A handler may invoke zero blocking APIs yet still monopolize the EventLoop by:

- Parsing or serializing large payloads.
- Compressing, encrypting, hashing, or doing CPU work on large messages.
- Traversing large data structures or performing excessive allocations.
- Receiving messages faster than processing capacity.
- Submitting too many small tasks so the EventLoop task queue grows continuously.

Measure handler durations, message sizes, inbound/outbound message rates, and per-thread CPU. Offload CPU-heavy work to a bounded executor, limit request sizes, and apply backpressure when input rates exceed processing capacity.

## 5. Placing Timeouts at the Right Layers

Timeouts bound waiting operations, yet timeouts alone cannot fix a blocked EventLoop. If a timeout task must run on the very EventLoop being held hostage, the timeout callback will arrive late alongside all other tasks.

Choose timeouts by operation type:

| Need | Appropriate mechanism | Meaning |
|---|---|---|
| Bound TCP setup duration | `ChannelOption.CONNECT_TIMEOUT_MILLIS` | Limits connection establishment per Bootstrap config |
| Detect lack of read data for an interval | `ReadTimeoutHandler` | Tracks idle periods without incoming read data |
| Detect prolonged write operations | `WriteTimeoutHandler` | Tracks completion time of write operations |
| Detect inactive connections | `IdleStateHandler` | Fires events when read, write, or both are idle |
| Bound single request processing time | Application-layer deadline | Covers business processing time as defined by the protocol |

Example connect timeout configuration:

~~~~java
Bootstrap bootstrap = new Bootstrap()
    .group(eventLoopGroup)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000);
~~~~

`ReadTimeoutHandler` measures periods with no read data; it does not automatically know which request is awaiting a response. `IdleStateHandler` detects idleness; it does not replace business deadlines. If the protocol requires every request to receive a response within a given window, track deadlines per request ID and complete or cancel pending state upon expiration.

Do not set overly short timeouts to mask an overloaded EventLoop or downstream service. Log the timeout type, start timestamp, actual elapsed time, Channel, and request ID so network timeouts can be separated from processing timeouts.

## 6. Quick Troubleshooting Reference Table

| Symptom | Next evidence | Action to take |
|---|---|---|
| Write `ChannelFuture` waits long, Channel still active | Check whether `flush()` ran, `isWritable()`, outbound buffer, and write timeout | Add flush at proper points, throttle send rate, handle backpressure and write failures |
| Multiple connections on same EventLoop slow | Thread dump shows EventLoop inside blocking calls or sustained CPU stack | Move blocking/CPU-heavy work off the EventLoop; shorten handler execution |
| Future is done yet callback logs are missing | Check listener executor, task queue, and logs before/after callback | Check busy executor, logging failures, or delayed callbacks |
| Custom Future never finishes | Trace all success, failure, cancel, timeout, and task submission branches | Complete the Promise on every path, including rejected submissions |
| Timeout handler also triggers late | Compare thread dumps and EventLoop task lag | Fix EventLoop congestion before tuning timeouts |
| Only one peer's requests are slow | Check remote address, read rate, writable state, and peer response time | Investigate peer, network, and backpressure on that connection |
| Connect Future waits very long | Check DNS, target address, connect timeout, and network errors | Configure timeouts, verify resolver, and handle connection failures |

## 7. Production Remediation Procedure

When alerts fire for pending Futures or rising EventLoop lag, proceed in this order:

1. **Isolate:** identify start time, affected Channels, corresponding EventLoop, and type of pending Future.
2. **Confirm state:** check `isDone()`, `isSuccess()`, and `cause()`; record wait duration and the operation creating the Future.
3. **Gather evidence:** take repeated thread dumps, per-thread CPU, handler durations, task queue metrics if available, and Channel writable state.
4. **Find blocking points:** look for `sync()`, `await()`, `get()`, `join()`, synchronous I/O, locks, sleep, or long loops in handlers and listeners.
5. **Check completion paths:** verify flushes, Promises, callbacks, executor rejections, shutdown, and exception branches.
6. **Shed load safely:** limit requests, throttle sending, apply backpressure, or pause accepting new work if supported.
7. **Fix root cause:** offload blocking or CPU-heavy tasks to bounded executors; keep EventLoop callbacks short; complete Promises on every branch; set deadlines at the proper layers.
8. **Verify after fix:** re-observe handler durations, pending Futures, listener latency, task queues, CPU, and timeout rates under comparable load.

Do not merely increase EventLoop counts or timeouts to handle a blocking handler. If a thread remains blocked on synchronous I/O, adding threads only delays when exhaustion occurs while raising resource overhead.

## 8. Principles to Maintain

- Never wait on an incomplete Future on the EventLoop.
- Never call blocking services inside handlers or listeners running on the EventLoop.
- Use listeners or asynchronous composition to chain I/O operations.
- Offload blocking and CPU-intensive tasks to bounded executors with metrics and clear lifecycles.
- Call `flush()` at the right points; monitor writable state and cap pending outbound data.
- Complete Promises on every branch, including submission failure, timeout, and cancellation.
- Use thread dumps together with per-EventLoop metrics to pinpoint root causes; never conclude from a single thread state.
- Separate connection timeouts, read/write timeouts, and request-processing deadlines.
- Keep listeners short and preserve `ByteBuf` ownership when handing messages across threads.

When a Future has not completed, the first question is which operation is responsible for completing it. When an EventLoop is blocked, the first question is what work is holding that thread. Answering both questions with logs, thread dumps, and Future states narrows down issues rapidly and guides fixes to the right layer.
