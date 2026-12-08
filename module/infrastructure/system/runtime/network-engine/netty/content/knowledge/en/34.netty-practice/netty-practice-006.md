# Offloading Blocking Tasks from the EventLoop and Preserving Result Order

## Objectives

In a Netty application, each `Channel` is served by an `EventLoop`. The EventLoop processes I/O events and pipeline callbacks sequentially on a single thread. This design lets Netty serve many connections without needing a dedicated thread per connection, but it also establishes an important rule: **do not run slow or blocking work on the EventLoop**.

After this lesson, you can:

- Identify calls that can block the EventLoop and explain their consequences.
- Offload blocking work to an executor with bounded threads and a bounded queue.
- Return results to the proper EventLoop to safely update state and write data.
- Preserve response order matching request order even when tasks complete out of order.
- Apply backpressure when the number of in-flight tasks grows high.
- Handle executor task rejection, client disconnects, and reference-counted data.

The examples use immutable application-layer `Request`, `Response` types, and `BlockingService`. These types represent decoded DTOs, not `ByteBuf`.

## 1. Why Must You Not Block the EventLoop?

An EventLoop typically manages multiple Channels. In a single cycle, it may receive data from sockets, run decoders, invoke inbound handlers, execute scheduled tasks, and write data out to sockets. If a handler performs a blocking operation, the EventLoop cannot continue serving the other Channels assigned to it during that time.

Operations prone to blocking include:

- JDBC queries or waiting to acquire a connection from a connection pool.
- Synchronous file reads/writes.
- Calling HTTP or RPC using synchronous clients.
- Waiting on `Future.get()`, `CompletableFuture.join()`, `CountDownLatch.await()`, or `Thread.sleep()`.
- Calling legacy libraries with unpredictable execution times.
- Performing heavy CPU computations inside an I/O callback.

Suppose an EventLoop is serving 80 connections. One handler calls a synchronous storage service that takes 300 ms. During those 300 ms, the EventLoop cannot timely process other I/O events belonging to its Channels. Task queues grow, latency for unrelated connections rises, and several clients may time out even though their own requests are lightweight.

Increasing the number of EventLoops does not fix the root cause. If every EventLoop can be held up by blocking calls, the system merely shifts the problem onto more threads, increasing context switching and pressure on the database or downstream services.

CPU-bound work and blocking I/O must also be distinguished. Heavy CPU tasks do not necessarily wait on I/O, yet running long on the EventLoop still occupies the event-processing thread. Both types of work can be moved off the EventLoop, though appropriate pools and resource limits should be used for each.

## 2. Processing Flow After Offloading

Handlers on the EventLoop should perform short, predictable tasks: check state, extract necessary data, assign a sequence number, dispatch the task, and receive the result. Workers perform the blocking portion. Once a result is ready, the worker schedules a callback on the Channel's EventLoop to update state and write the response.

```mermaid
flowchart TD
    A["Channel receives Request"] --> B["EventLoop: decode, assign sequence"]
    B --> C["Submit task to bounded worker pool"]
    C --> D["Worker: call blocking service"]
    D --> E["Post Completion back to Channel EventLoop"]
    E --> F["Store Completion by sequence"]
    F --> G{"Next sequence available?"}
    G -- "Yes" --> H["Write Response in order"]
    H --> G
    G -- "No" --> I["Wait for missing Completion"]
```

Suppose three requests have sequence numbers `0`, `1`, `2`. Workers process them concurrently and complete in order `1`, `2`, `0`. If written immediately as each worker finishes, the client receives responses in order `1`, `2`, `0`. If the protocol requires FIFO responses, the EventLoop must buffer results `1` and `2`, wait for result `0`, and then write `0`, `1`, `2` in sequence.

TCP preserves byte order on a connection. However, TCP does not automatically guarantee completion order of application tasks. When an application runs multiple tasks concurrently, the application layer itself must enforce response ordering.

## 3. Choosing the Right Offloading Approach

### 3.1. Using DefaultEventExecutorGroup for Synchronous Handlers

If all callbacks of a handler can run sequentially and each callback merely performs one blocking operation and returns, you can attach the handler to a `DefaultEventExecutorGroup`:

```java
DefaultEventExecutorGroup blockingGroup =
        new DefaultEventExecutorGroup(8);

pipeline.addLast(blockingGroup, "legacyHandler",
        new LegacyBlockingHandler());
```

Netty runs that handler on an `EventExecutor` from the group instead of the Channel EventLoop. For the same handler context of a Channel, events are processed sequentially on the executor bound to that context. This approach is simple and preserves handler invocation order.

In return, a blocking callback still occupies a worker thread for the duration of the wait. Channels assigned to the same worker may have to wait behind one another. This approach does not automatically solve completion ordering if the handler quickly dispatches multiple asynchronous tasks to another pool and receives callbacks in arbitrary order.

### 3.2. Using a Dedicated Worker Pool for Concurrent Processing

When you want multiple requests from the same Channel to be processed concurrently, keep the coordination handler on the Channel EventLoop and dispatch the blocking work to a separate executor. When a worker finishes, post the result back to the EventLoop using `channel.eventLoop().execute(...)`.

The executor is shared across Channels, with a fixed or clearly bounded worker count and a bounded queue. Do not create a separate pool per Channel: thread counts would grow with connection counts and become hard to control.

Example pool creation:

```java
int workerCount = 8;
int queueCapacity = 256;

ThreadPoolExecutor blockingWorkers = new ThreadPoolExecutor(
        workerCount,
        workerCount,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(queueCapacity),
        new DefaultThreadFactory("netty-blocking"),
        new ThreadPoolExecutor.AbortPolicy()
);
```

In `ChannelInitializer`, place the handler after the decoder and encoder:

```java
pipeline.addLast("frameDecoder", decoder);
pipeline.addLast("responseEncoder", encoder);
pipeline.addLast("orderedOffload",
        new OrderedOffloadHandler(blockingWorkers, service, 32));
```

Create an `OrderedOffloadHandler` per Channel. The sequence fields and reorder buffer belong to one connection, so this handler must not be annotated `@Sharable` or shared across multiple pipelines. The `blockingWorkers` executor is shared at the server level.

`ArrayBlockingQueue` bounds the number of queued tasks. When both workers and queue are full, `AbortPolicy` throws `RejectedExecutionException` so the application can handle overload. Avoid `CallerRunsPolicy` for this pool: when the pool is full, that policy can run the blocking task directly on the thread calling `execute()`, which is the EventLoop dispatching the request.

Pool sizing should be based on wait time, throughput, connection pool limits, and downstream service capacity. Adding workers will not make a database faster if the database only permits a small number of connections.

## 4. Preserving Response Order with Sequences and a Reorder Buffer

We need three pieces of state per Channel:

1. `nextSubmitted`: next sequence number to assign to a new request.
2. `nextToWrite`: next sequence number permitted to be written to the Channel.
3. `ready`: map holding completed results that may be waiting on earlier results.

These variables are accessed exclusively on the Channel EventLoop. The EventLoop assigns sequences when receiving requests; workers do not assign numbers themselves. When a worker finishes, it posts a `Completion` back to the EventLoop. The EventLoop stores the result in `ready`, then drains consecutively starting from `nextToWrite` until encountering a sequence that has not yet completed.

### 4.1. Illustrative Handler

The following snippet illustrates the coordination logic. `Request` must be an immutable DTO, `Response` is the application's reply type, and `BlockingService.process()` performs the potentially blocking work. The handler is added to the pipeline normally, without attaching it to `DefaultEventExecutorGroup`, so all handler state and callbacks always run on the Channel EventLoop.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.util.concurrent.DefaultThreadFactory;

import java.util.NavigableMap;
import java.util.TreeMap;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class OrderedOffloadHandler
        extends SimpleChannelInboundHandler<Request> {

    private final Executor workers;
    private final BlockingService service;
    private final int maxInFlight;

    // Read/write these fields only on the Channel EventLoop.
    private final NavigableMap<Long, Completion> ready = new TreeMap<>();
    private long nextSubmitted;
    private long nextToWrite;
    private int inFlight;
    private boolean pausedByThisHandler;

    public OrderedOffloadHandler(
            Executor workers,
            BlockingService service,
            int maxInFlight) {
        if (maxInFlight < 1) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.workers = workers;
        this.service = service;
        this.maxInFlight = maxInFlight;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            Request request) {

        // Enforce hard limit if another frame was already read in the same
        // cycle before autoRead=false took effect.
        if (inFlight >= maxInFlight) {
            ctx.close();
            return;
        }

        final long sequence = nextSubmitted++;
        final String requestId = request.getId();
        inFlight++;

        if (inFlight == maxInFlight
                && ctx.channel().config().isAutoRead()) {
            pausedByThisHandler = true;
            ctx.channel().config().setAutoRead(false);
        }

        try {
            workers.execute(() -> {
                final Completion result;
                try {
                    result = Completion.success(service.process(request));
                } catch (Exception cause) {
                    result = Completion.failure(requestId, cause);
                }

                // Worker does not write to Channel directly and does not mutate ready.
                try {
                    ctx.channel().eventLoop().execute(
                            () -> writeCompletedInOrder(ctx, sequence, result));
                } catch (RejectedExecutionException shuttingDown) {
                    // EventLoop has stopped; no safe place left to write the result.
                }
            });
        } catch (RejectedExecutionException overloaded) {
            // execute() rejected on the EventLoop: still complete this sequence
            // so no gap stalls subsequent responses.
            writeCompletedInOrder(
                    ctx, sequence, Completion.failure(requestId, overloaded));
        }
    }

    private void writeCompletedInOrder(
            ChannelHandlerContext ctx,
            long sequence,
            Completion completion) {

        // This method must only be called on the Channel EventLoop.
        if (!ctx.channel().isActive()) {
            return;
        }

        ready.put(sequence, completion);
        boolean wroteAny = false;

        for (;;) {
            Completion next = ready.remove(nextToWrite);
            if (next == null) {
                break;
            }

            Response response = next.failure == null
                    ? next.response
                    : Response.error(next.requestId, "INTERNAL_ERROR");

            ctx.write(response).addListener(writeFuture -> {
                if (!writeFuture.isSuccess()) {
                    ctx.close();
                }
            });

            nextToWrite++;
            inFlight--;
            wroteAny = true;
        }

        if (wroteAny) {
            ctx.flush();
        }

        if (pausedByThisHandler
                && inFlight < maxInFlight
                && ctx.channel().isActive()) {
            pausedByThisHandler = false;
            ctx.channel().config().setAutoRead(true);
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        ready.clear();
        inFlight = 0;
        super.channelInactive(ctx);
    }

    private static final class Completion {
        final String requestId;
        final Response response;
        final Throwable failure;

        private Completion(
                String requestId,
                Response response,
                Throwable failure) {
            this.requestId = requestId;
            this.response = response;
            this.failure = failure;
        }

        static Completion success(Response response) {
            return new Completion(response.getRequestId(), response, null);
        }

        static Completion failure(String requestId, Throwable cause) {
            return new Completion(requestId, null, cause);
        }
    }
}
```

`Response.error(...)` is an application-layer factory for creating safe error responses. Log `Completion.failure` on the server side with the request ID and appropriate diagnostics; do not send exception details, SQL statements, or internal details to the client.

### 4.2. Why Does This Code Preserve Order?

Suppose the EventLoop assigns `0`, `1`, `2`. A worker finishes `1` first, so the map holds `{1}`. `nextToWrite` is still `0`, so nothing is written yet. When `2` finishes, the map holds `{1, 2}` and still nothing is written. When `0` finishes, the EventLoop retrieves `0`, then continues retrieving `1` and `2` in the same loop. All `ctx.write()` calls are invoked on the EventLoop in that exact order.

The key point is that **order is restored at the write point**, not by forcing workers to finish sequentially. Workers can still process concurrently.

`inFlight` decreases when a response is drained in order for writing, not immediately when a worker finishes. Consequently, finished results waiting on an earlier sequence still count toward the quota. If the counter were decremented as soon as a worker finished, a slow request at the head of the line could allow the `ready` map to accumulate huge numbers of trailing results.

### 4.3. Scope of Ordering Guarantees

The sequence in this example is scoped to one Channel, because request order is defined along that connection's request stream. Do not use a global counter to force independent Channels to wait on one another.

Reordering responses is only necessary when the protocol requires FIFO responses. If the protocol uses request IDs and permits out-of-order responses, the server can write a response as soon as it is ready; the client uses the request ID to match the response to its corresponding request. In that case, there is no need to hold back later responses just because an earlier request is slow.

A reorder buffer introduces head-of-line blocking at the application layer: one slow request can hold back completed responses behind it. This is a cost that must be accepted when the protocol mandates FIFO. In-flight limits, timeouts, and processing time bounds help keep this cost under control.

## 5. Backpressure and Resource Limits

Offloading without bounding task counts merely moves the bottleneck from the EventLoop to the worker pool. If requests arrive faster than processing speed, queues grow, memory gets consumed, and latency rises.

In the example, `maxInFlight` bounds the number of a Channel's requests waiting to be written in order. When the threshold is reached, the handler disables `autoRead`; when the count drops below the threshold, the handler re-enables it. Pausing reads slows data intake from the socket and lets the TCP receive window participate in flow control.

Three layers of limits should be considered together:

| Layer | Limit | Purpose |
|---|---|---|
| Per Channel | `maxInFlight` | Prevent one client from occupying too many pending tasks or results |
| Whole server | Worker count and queue capacity | Bound total processing resources and queued memory |
| Dependent services | Connection pool, quota, timeout | Avoid sending more work than database or external service capacity |

Key considerations when introducing backpressure into a real system:

- `autoRead` is a Channel setting. If multiple handlers toggle it independently, they can overwrite each other's decisions. Establish a single owner for read policy or a shared coordination mechanism.
- Within a single read cycle, Netty may have already decoded extra frames before changing `autoRead` prevents the next read. The example closes the Channel if frames exceed a hard limit. An application can choose another policy, but must keep waiting queues bounded and still preserve sequences.
- Worker queues must be bounded. Unbounded queues hide overload and let latency grow without a clear stopping point.
- When the executor rejects a task, you must complete the corresponding sequence with an error result that can be written in order, or proactively close the Channel. Dropping a sequence without a fallback leaves `nextToWrite` waiting forever.
- Application-layer timeouts should bound both worker wait time and downstream service call time. A client disconnecting does not automatically cancel an in-progress JDBC or HTTP call.

The example uses `AbortPolicy`, so when the pool is full, the handler creates an error completion for the newly assigned sequence. If the system needs a specific overload error code, map `RejectedExecutionException` to a code such as `OVERLOADED` instead of `INTERNAL_ERROR`.

## 6. ByteBuf Ownership When Passing to Workers

`SimpleChannelInboundHandler` normally releases reference-counted messages automatically after `channelRead0()` finishes. Therefore, do not capture a `ByteBuf` or `ByteBufHolder` inside a worker lambda and access it after the handler has returned.

The safe approach is usually decoding and copying required data into an immutable DTO before submitting:

```java
protected void channelRead0(
        ChannelHandlerContext ctx,
        Request request) {
    // Request is an immutable DTO without any ByteBuf or buffer whose lifecycle
    // depends on the inbound message.
    workers.execute(() -> service.process(request));
}
```

If passing a buffer to a worker is unavoidable, clearly define who holds ownership and who releases it. For example, `retain()` before leaving the handler and `release()` in the worker's `finally`:

```java
ByteBuf retained = message.content().retain();
try {
    workers.execute(() -> {
        try {
            processBuffer(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    retained.release();
    // Complete the sequence or handle overload on the EventLoop.
}
```

This code is only valid when ownership transfers exclusively to the worker after `retain()`. Do not release the buffer in both the handler and the worker once ownership has transferred, and do not access the buffer after the final `release()`. For small payloads, immutable DTOs are usually simpler and easier to verify.

## 7. Lifecycle and Error Handling

Offloading creates a window during which the Channel may close before the worker finishes. Callbacks posted back to the EventLoop must check whether the Channel is still active before writing. `channelInactive()` clears the reorder buffer to avoid holding responses with no recipient left.

Closing the Channel does not necessarily stop in-progress work. If the downstream operation supports cancellation, you can store a `Future` or cancellation token per request and request cancellation on Channel close. For JDBC or HTTP clients, configure timeouts on the client or driver itself; calling `Future.cancel(true)` does not guarantee every library stops immediately.

During server shutdown, stop accepting new requests, close or drain Channels per application policy, and then shut down the worker pool from a lifecycle management thread. Do not call `awaitTermination()` on an EventLoop because waiting blocks the EventLoop.

For example, waiting for pool termination must run on the application's shutdown management thread:

```java
blockingWorkers.shutdown();
if (!blockingWorkers.awaitTermination(10, TimeUnit.SECONDS)) {
    blockingWorkers.shutdownNow();
}
```

Every path after assigning a sequence must have a deterministic outcome:

- Worker succeeds: post a success completion to the EventLoop.
- Worker throws a business or technical exception: post a failure completion.
- Executor rejects: create a failure completion directly on the EventLoop.
- Channel closes: discard results with no recipient and release held resources.
- EventLoop has shut down: cannot write completion; record this condition in logs/metrics if needed for diagnostics.

Do not convert every `Throwable` into a standard error response. Severe JVM errors should be handled according to the process's shutdown or recovery policy. For normal application errors, ensure every assigned sequence completes or the Channel is explicitly closed.

## 8. Testing with EmbeddedChannel

The primary goal of testing is proving results are written in order when workers finish out of order. A manually controlled executor can be used in tests to decide when each task runs:

1. Create an `EmbeddedChannel` with the encoder and `OrderedOffloadHandler`.
2. Send three requests with IDs `A`, `B`, `C` respectively.
3. Verify three tasks were submitted and the EventLoop did not wait for workers to run.
4. Run task `B`, then `C`; verify outbound has no responses while `A` is still incomplete.
5. Run task `A`, execute pending tasks on EmbeddedChannel, and verify outbound yields `A`, `B`, `C` in order.
6. Repeat with one failing task and one executor rejection; verify the sequence does not stall.

Scenarios to include in the test suite:

| Scenario | What to Verify |
|---|---|
| Workers complete in reverse order | Responses are still written in sequence order |
| First request takes very long | Subsequent results are bounded within the in-flight limit |
| Worker throws exception | Error response appears in the right spot in the sequence |
| Executor rejects task | No sequence gap is introduced |
| Reaching `maxInFlight` | Reads pause; reads resume once load drops |
| Channel closes before worker finishes | No response is written to the closed Channel |
| Buffer passed to worker | No use-after-release and no reference leak |
| Multiple active Channels | One Channel's sequences do not affect another Channel |

`EmbeddedChannel` is well suited for testing handler logic and callback ordering. It does not fully simulate TCP sockets, network pressure, or OS-level backpressure behavior; those properties require additional integration tests.

## 9. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `Future.get()` or `join()` on the EventLoop | Blocks I/O processing | Register callbacks and post results back to the EventLoop |
| Workers calling `writeAndFlush()` directly from multiple threads | Write order depends on thread scheduling races | Post completions to the EventLoop and write at one coordinator |
| Using a pool with an unbounded queue | Memory and latency grow under overload | Use a bounded queue, in-flight limits, and rejection policies |
| Using `CallerRunsPolicy` for blocking tasks | Tasks may run directly on the EventLoop | Use `AbortPolicy` or a rejection policy that does not run on the caller |
| Ordering responses only after writing | Client already received out-of-order data | Order completions before calling `write()` |
| Decrementing `inFlight` as soon as worker finishes | Results waiting on earlier sequences are excluded from the quota | Decrement when draining results in order for writing |
| Keeping `ByteBuf` after inbound handler returns | Risk of `IllegalReferenceCountException` or reading invalid data | Copy to a DTO or retain/release along the lifecycle |
| Enabling `autoRead` from multiple independent handlers | One handler can break another handler's backpressure state | Centralize read control in one place |

## 10. Adoption Checklist

Before deploying an offload handler to production, verify:

- The coordinator handler and all sequence state operations run on the Channel EventLoop.
- The worker pool has bounded threads, a bounded queue, and an explicit rejection policy.
- `CallerRunsPolicy` is not used for potentially blocking tasks.
- Requests sent to workers are immutable DTOs or follow explicit retain/release rules.
- Every sequence ends with a success completion, failure completion, or Channel closure.
- The reorder buffer and in-flight request count are bounded.
- FIFO policy fits the protocol; if request IDs are used and out-of-order is allowed, avoid unnecessary reordering.
- Timeouts exist for downstream operations and a policy exists for client disconnects.
- Metrics exist for active tasks, queue depth, rejection counts, processing duration, and reorder buffer wait time.
- Tests cover out-of-order completion, errors, overload, Channel closure, and multiple concurrent Channels.

When these conditions are met, the EventLoop performs only brief coordination, workers handle blocking work, and the response-writing layer preserves the exact ordering rules required by the protocol.
