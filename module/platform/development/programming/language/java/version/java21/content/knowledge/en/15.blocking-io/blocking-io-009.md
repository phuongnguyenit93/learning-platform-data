# Avoiding accidental event-loop blocking when integrating asynchronous libraries

In Java 21 applications, an asynchronous library typically uses one or a small group of **event-loop threads** to receive I/O events, run callbacks, and forward results. These threads need to return to the scheduler quickly to keep serving other connections. If a callback accidentally calls a blocking API such as JDBC, synchronous file reads, `Future.get()`, or `Thread.sleep()`, the event loop can stall and slow down many unrelated requests.

The key rule is to reserve the event loop for short, non-blocking work; use asynchronous APIs when available; and offload unavoidable blocking work to a separate bounded executor or scheduler. Virtual threads make it practical to write blocking code in a thread-per-task style, but they do not turn a blocking call into a non-blocking one and do not permit blocking the event loop.

## 1. How does an event loop work?

An event loop is a common execution model in networking libraries and asynchronous frameworks. An event-loop thread typically handles receiving socket events, invoking handlers, running ready callbacks, and sending data. Some frameworks run multiple event-loop threads, each managing a subset of channels or connections.

An event loop normally needs to process quickly and return to wait for the next event:

```text
Event-loop thread:
  receive event A -> handler A -> return to scheduler
  receive event B -> handler B -> return to scheduler
  receive event C -> handler C -> return to scheduler

If handler B blocks:
  receive event A -> handler A -> return to scheduler
  receive event B -> waiting on database -------------------->
  event C and other events must wait for event loop to become free
```

One blocking callback can impact all connections managed by that same event loop. If a framework uses a group of event loops, only connections bound to the blocked thread may be affected directly, yet the blast radius can still be significant.

Event-loop naming and configuration depend on the library. Netty uses `EventLoop`/`EventLoopGroup`; reactive frameworks use internal schedulers and event loops. Read the exact framework documentation to know which thread runs a callback and which APIs switch schedulers.

## 2. Operations that accidentally block the event loop

Review the following operations carefully if called inside an event-loop handler or callback:

- Calling synchronous JDBC such as `Connection`, `PreparedStatement.executeQuery()`, or `executeUpdate()`.
- Using a synchronous HTTP client or calling an SDK that only exposes blocking APIs.
- Reading/writing files via synchronous APIs when files may be large or storage has high latency.
- Calling `Future.get()`, `CompletableFuture.join()`, `CountDownLatch.await()`, `Semaphore.acquire()`, or waiting on queues.
- Using `Thread.sleep()` to delay processing or retries.
- Waiting on a monitor/lock held by another thread for a long time.
- Calling native methods or external libraries that may wait on I/O.
- Performing heavy CPU work, large compression/decryption, or parsing oversized payloads directly inside a callback.
- Writing logs or accessing auxiliary systems synchronously in ways that can stall.

Not every CPU-intensive operation is blocking I/O, yet a long CPU task also occupies the event loop and prevents it from handling other events. Therefore, event loops must avoid both blocking waits and overly heavy synchronous computation.

## 3. Do not call get() or join() to wait inside callbacks

A common mistake is calling an asynchronous API and immediately waiting for its result:

```java
// Do not do this inside an event-loop callback.
void onRequest(Request request) {
    CompletableFuture<Response> future = remoteClient.sendAsync(request);
    Response response = future.join(); // Blocks the event loop if the result is not ready.
    writeResponse(response);
}
```

Calling an API with an `Async` suffix does not guarantee the subsequent code is asynchronous. `join()` still blocks the calling thread until the future completes. `get()` also blocks and additionally requires handling checked exceptions.

Chain computations using stages instead:

```java
CompletionStage<Response> responseStage = remoteClient.sendAsync(request);

responseStage.thenAccept(response -> writeResponse(response));
```

The handler registers a callback and returns control to the event loop. When the result is ready, the next stage runs according to the library/future's executor rules. If the callback needs to interact with a channel or context having thread affinity, switch back to the framework-designated executor/event loop before updating state or writing the response.

## 4. Prefer asynchronous APIs throughout the processing chain

If a library provides an asynchronous API, stay asynchronous throughout rather than switching to blocking mid-chain. Example using `java.net.http.HttpClient`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletionStage;

HttpClient client = HttpClient.newHttpClient();

CompletionStage<String> fetchText(URI uri) {
    HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(3))
            .GET()
            .build();

    return client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
            .thenApply(HttpResponse::body);
}
```

`sendAsync(...)` returns a `CompletableFuture` so the caller can chain further work without waiting on the response inside the event loop. `HttpRequest.timeout(...)` sets a timeout for the HTTP request; this timeout is an HTTP client policy, not a general guarantee for every stage in the pipeline.

To call another API returning a `CompletionStage`, use `thenCompose` to chain stages without creating a nested `CompletionStage<CompletionStage<T>>`:

```java
CompletionStage<Order> loadOrder(String id) {
    return orderClient.fetch(id)
            .thenCompose(order -> inventoryClient.enrich(order));
}
```

`thenApply` suits fast, synchronous transformations on results. `thenCompose` suits transformations that return another asynchronous stage. Do not call `get()` or `join()` inside a lambda merely to flatten stages.

## 5. Understand which thread runs a callback

Not every callback automatically runs on the event loop, nor does every callback automatically shift to a worker thread. With `CompletableFuture`:

- Methods without an `Async` suffix, like `thenApply` or `thenAccept`, may execute on the thread that completed the previous stage or on the thread registering the callback if the stage is already complete.
- Methods with an `Async` suffix without an explicit executor typically use `ForkJoinPool.commonPool()` (per `CompletableFuture` rules).
- Methods with an `Async` suffix accepting an executor submit the callback to that executor.

Hence, never assume `thenApply(...)` always runs on a separate worker. If the previous stage completed directly on the event loop, the callback can run on the event loop. Keep default callbacks very short and non-blocking.

Example offloading a heavy CPU computation to a dedicated CPU executor:

```java
CompletionStage<Result> resultStage = responseStage
        .thenApplyAsync(this::expensiveParse, cpuExecutor);
```

`expensiveParse` no longer executes directly on the thread that completed the prior stage. Choose an executor suited to the workload; avoid defaulting to the common pool for blocking I/O or long CPU computations in services with explicit resource requirements.

## 6. Offloading blocking I/O to a separate bounded executor

If a library exposes only a blocking API, move that call off the event loop. For example, synchronous JDBC can be invoked inside `CompletableFuture.supplyAsync(...)` with a dedicated executor:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadFactory ioThreadFactory =
        Thread.ofPlatform().name("blocking-io-", 0).factory();

ThreadPoolExecutor blockingIoExecutor = new ThreadPoolExecutor(
        16,
        16,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        ioThreadFactory,
        new ThreadPoolExecutor.AbortPolicy());

CompletionStage<Order> loadOrderAsync(String id) {
    try {
        return CompletableFuture.supplyAsync(
                () -> repository.findOrder(id),
                blockingIoExecutor);
    } catch (java.util.concurrent.RejectedExecutionException e) {
        return CompletableFuture.failedFuture(e);
    }
}
```

When `loadOrderAsync(...)` is called from the event loop, `supplyAsync` simply schedules the work and returns a stage. `repository.findOrder(id)` runs on a worker thread of `blockingIoExecutor`, not on the event loop.

The executor in this example has a fixed worker count and a bounded queue. When both workers and queue are full, `AbortPolicy` rejects tasks with `RejectedExecutionException`. This failure can be mapped to an overload response or bounded retry according to application policy.

Do not use `CallerRunsPolicy` for this executor if submitted from an event loop: when the pool and queue are full, that policy executes the blocking task directly on the calling thread—meaning the event loop gets blocked again. An unbounded queue is also dangerous because rising load can grow the queue and latency indefinitely while consuming memory.

The executor must be managed with the application lifecycle and closed on shutdown. Worker and queue sizes should be tuned based on I/O duration, database limits, desired throughput, and load test results; 16 and 200 are illustrative values only.

## 7. Using virtual threads when APIs are blocking-only

Java 21 provides virtual threads as a standard feature. They are useful for keeping sequential code for blocking tasks without dedicating a platform thread per I/O wait. You can offload a blocking operation from the event loop to a virtual thread and continue with stages:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.CompletionStage;

ExecutorService virtualExecutor = Executors.newVirtualThreadPerTaskExecutor();

CompletionStage<Order> loadOrder(String id) {
    return CompletableFuture.supplyAsync(
            () -> blockingRepository.findOrder(id),
            virtualExecutor);
}
```

`virtualExecutor` is an application-level resource; close it from the application's lifecycle/shutdown hook, not after every request and never call `close()` on the event loop. `ExecutorService.close()` waits for submitted tasks to finish, so closing an executor on the event loop can also block.

The event loop does not wait for `loadOrder(...)`; it receives a stage and continues handling other events. The virtual thread executes the blocking call. This approach is helpful when a library lacks an asynchronous API and its blocking operations are virtual-thread compatible.

Virtual threads do not turn JDBC or file calls into non-blocking operations. Nor do they increase database connection limits, HTTP quotas, or memory capacity. If many requests wait on the database concurrently, you must still bound concurrency at the truly scarce resource, such as a connection pool or semaphore. Never call `join()` immediately after submitting a virtual task from the event loop; doing so still blocks the event loop.

When a virtual thread waits on a JVM-supported blocking API, it can normally unmount from its carrier. However, native calls or certain pinning conditions can still hold the carrier; inspect native library characteristics and JDK version if bottlenecks appear.

## 8. Resource limits and backpressure

Offloading work off the event loop does not mean unlimited work can be accepted. If requests arrive faster than the database or external services can handle them, queues will grow. Put load-control mechanisms in place:

- Use bounded queues and handle executor rejections.
- Respect the reactive framework's backpressure if provided.
- Limit concurrent calls to databases or external services with connection pools, semaphores, or matching quotas.
- Set timeouts for each I/O API and deadlines for overall requests.
- Avoid unbounded retries, as retries can worsen downstream load.
- Monitor queue depth, active tasks, worker wait time, timeouts, and rejections.

Never place a blocking semaphore `acquire()` directly on the event loop. If a semaphore is needed to constrain resources, wait on a worker/virtual thread or use a framework-compatible asynchronous permit mechanism. If the event loop blocks waiting for a permit via `acquire()`, the original blocking problem remains.

Example bounding downstream calls inside the blocking worker portion:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

Semaphore permits = new Semaphore(30);

CompletionStage<Response> callDownstreamAsync(Request request) {
    return CompletableFuture.supplyAsync(() -> {
        boolean acquired = false;
        try {
            if (!permits.tryAcquire(500, TimeUnit.MILLISECONDS)) {
                throw new java.util.concurrent.CompletionException(
                        new java.util.concurrent.TimeoutException("Downstream is overloaded"));
            }
            acquired = true;
            return blockingClient.call(request);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new java.util.concurrent.CompletionException(e);
        } finally {
            if (acquired) {
                permits.release();
            }
        }
    }, blockingIoExecutor);
}
```

The semaphore here waits on a worker thread, not the event loop. The limit of 30 should match the downstream quota. In real systems, prefer existing limits in connection pools/clients if they serve the same purpose to avoid stacking multiple queues.

## 9. Error handling, timeouts, and cancellation in pipelines

An asynchronous pipeline must clearly define how errors propagate. `CompletionStage` supports handling errors without calling `get()`:

```java
CompletionStage<Response> responseStage = client.sendAsync(request)
        .thenApply(this::mapResponse)
        .exceptionally(error -> fallbackResponse(error));
```

`exceptionally(...)` produces a fallback result when the preceding stage completes exceptionally. To handle both success and failure, use `handle(...)` or `whenComplete(...)` as needed. Do not mask all errors with a fake success response if callers need to distinguish timeouts, business errors, and system errors.

Configure timeouts at the proper layers:

- Set timeouts in the HTTP client, JDBC driver, socket, or I/O API being invoked.
- `orTimeout(...)` or `completeOnTimeout(...)` on `CompletableFuture` can bound stage completion time.
- Future timeouts do not necessarily stop background work or cancel I/O requests; check the library's cancellation contract.
- If a client disconnects, consider canceling downstream stages/tasks when cancellation is safe and supported.

For a `Future` obtained from `ExecutorService.submit(...)`, `cancel(true)` requests interrupting the thread running the task. Blocking or native libraries do not necessarily respond to interrupts, so I/O API timeouts remain essential. With `CompletableFuture`, note the following specific limitation:

Specific note on `CompletableFuture`: `cancel(true)` does not guarantee interrupting the thread executing the supplier; the `mayInterruptIfRunning` parameter is unused for controlling execution in this implementation. If you need cancellation capable of interrupting the worker, manage the task with a `Future` returned from `ExecutorService.submit(...)` or use a dedicated cancellation mechanism provided by the I/O library. Even then, interrupts remain cooperative requests; the I/O API still needs its own timeouts.

## 10. Preserving framework thread affinity

Some objects may only be accessed from a framework-designated event loop or executor. When offloading work, do not assume every channel, session, UI, or transaction context API is thread-safe.

For example, with Netty, if you need to write a response after worker-thread processing, dispatch the write back to the channel's event loop:

```java
ctx.executor().execute(() -> {
    ctx.writeAndFlush(response);
});
```

Switch threads only through official framework APIs. Avoid holding locks or shared mutable state across stages whenever possible; passing immutable data between stages is far easier to manage.

Contexts such as transactions, security identity, tracing spans, or request metadata might not automatically propagate across all executors. Use context propagation mechanisms supported by your framework or tracing library rather than assuming `ThreadLocal` retains the same value on another worker. With virtual threads, each virtual thread has its own thread-local context per standard rules, yet handing off from a callback to another executor still requires explicit design.

## 11. Combined example: event loop calling async API and offloading JDBC

Suppose a handler receives a request, calls an asynchronous HTTP service, and then needs supplementary data from synchronous JDBC. The HTTP call stays async; JDBC is offloaded to a dedicated blocking executor:

```java
CompletionStage<ApiResponse> handle(Request request) {
    return httpClient.fetchAsync(request.id())
            .thenCompose(remote ->
                    loadOrderAsync(remote.orderId())
                            .thenApply(order -> combine(remote, order)))
            .thenApply(this::toApiResponse)
            .exceptionally(this::mapFailure);
}
```

In this design:

1. `fetchAsync(...)` returns a stage without forcing the handler to wait for the response.
2. `loadOrderAsync(...)` submits the blocking JDBC call to `blockingIoExecutor` and immediately returns a stage.
3. `thenCompose(...)` chains the two stages without calling `get()` or `join()`.
4. `thenApply(...)` should contain only brief transformations. If `combine(...)` or `toApiResponse(...)` is CPU-heavy, offload it to a CPU executor via `thenApplyAsync(..., cpuExecutor)`.
5. `exceptionally(...)` maps failures into results per the API contract; preserve logging and cause classification for observability.

This snippet shows the structural pattern; `httpClient`, repository, and data types belong to the application. The core principle is never calling JDBC directly in an event-loop callback and never blocking to wait for a stage to complete.

## 12. Observing and diagnosing a blocked event loop

When suspecting event-loop blocking, monitor both application symptoms and external resources:

- Measure execution duration of callbacks/handlers on the event loop; abnormally long callbacks warrant investigation.
- Track event-loop lag or event processing times if the framework exposes metrics.
- Inspect thread dumps for event-loop threads inside `SocketRead`, JDBC, file I/O, `Future.get`, `CompletableFuture.join`, `LockSupport.park`, or other blocking stack traces.
- Monitor queue depth, executor wait times, busy workers, and rejected task counts.
- Correlate p95/p99 latency, throughput, timeouts, and error rates.
- Use a profiler or JFR to spot CPU-bound callbacks or blocking paths; for native libraries, use appropriate native observability tools.

A thread dump is a point-in-time snapshot. One dump showing no blocking does not prove callbacks never block. When issues appear under load, collect multiple samples and time-series metrics.

## 13. Common mistakes and fixes

| Mistake | Why it causes problems | Fix |
|---|---|---|
| Calling `Future.get()` or `join()` on event loop | Event-processing thread must block waiting for result | Chain with `CompletionStage` or move waiting to a worker |
| Calling synchronous JDBC/HTTP client in callback | Waiting on I/O holds the event loop | Use async API or offload to a separate executor |
| Using `thenApply(...)` for blocking work | Callback may run on the thread completing the stage, including the event loop | Use `thenApplyAsync(..., executor)` or offload blocking calls to an executor |
| Using default `supplyAsync(...)` for blocking I/O | Common pool is not designed as a dedicated blocking I/O pool | Pass an executor configured for the workload |
| Using `CallerRunsPolicy` on offload executor | Under overload, tasks may run directly on the submitting event loop | Use a rejection policy and handle overload at the calling layer |
| Using unbounded queues | Rising load grows queues, memory, and latency | Use bounded queues, backpressure, and rejection handling |
| Blocking event loop while waiting on semaphore | Event loop stays held even though work was partially offloaded | Wait for permits on workers or use an async permit API |
| Assuming virtual threads make JDBC async | Virtual thread still executes a blocking call | Offload off the event loop and bound connections/resources separately |
| Updating channel/context from wrong worker thread | Framework may require thread affinity | Dispatch operation back to event loop using framework API |
| Setting timeout only on CompletableFuture | Background tasks or I/O may keep running | Configure timeouts/cancellation at the I/O API and manage task lifecycles |

## 14. Pre-deployment checklist

- Identify the exact threads running handlers and callbacks of your asynchronous library.
- Keep event-loop callbacks short; avoid blocking APIs, long lock waits, or heavy CPU work there.
- Prefer asynchronous APIs and chain with `CompletionStage`/framework reactive APIs.
- Check whether callbacks without the `Async` suffix may run on the thread completing the prior stage.
- Pass an explicit executor for CPU-heavy or blocking work.
- Use a blocking executor with bounded workers/queues and an overload policy that never runs tasks on the event loop.
- Configure timeouts/cancellation at the actual HTTP, JDBC, socket, or I/O library.
- Constrain downstream resources and respect backpressure; avoid blocking acquires on the event loop.
- Use virtual threads as an option for structuring offloaded blocking work, not as non-blocking I/O.
- Preserve framework thread affinity and context propagation.
- Monitor event-loop lag, queues, throughput, latency, timeouts, and rejections under realistic load.

When integrating asynchronous libraries with blocking APIs, the most important rule is knowing where callbacks run. Keep the event loop unblocked, offload blocking work to an appropriately bounded executor, and enforce timeouts/backpressure at the truly constrained resources. This structure lets Java 21 applications retain the benefits of asynchronous I/O while integrating existing synchronous libraries.
