# Avoiding Blocking Tasks in an Unsuitable Executor

## Objectives

After this lesson, you will be able to:

- Explain why blocking tasks can exhaust an executor's workers.
- Distinguish synchronous and asynchronous continuations of `CompletableFuture`.
- Choose appropriate executors for CPU-bound work and blocking I/O.
- Avoid thread starvation and deadlocks caused by waiting on another future within the same pool.
- Use `thenCompose`, `thenCombine`, and `allOf` to compose pipelines without blocking workers.
- Understand the limits of `ForkJoinPool.ManagedBlocker`, timeouts, and cancellation.
- Evaluate when virtual threads are a suitable option on modern JDKs.

## 1. Why Must You Choose an Appropriate Executor?

`CompletableFuture` lets you describe asynchronous steps without writing all thread-coordination mechanics yourself. However, a future only describes a result and dependency relationships; the executor decides where tasks execute.

Two categories of work have very different characteristics:

- **CPU-bound:** computation, data transformation, encryption, or image processing. Workers continuously use the CPU.
- **Blocking I/O:** waiting on network, database, files, sockets, locks, or synchronous APIs. Workers may do no useful work while waiting.

If you put many blocking tasks into an executor designed for short, CPU-bound work, workers can be held for long durations. Other ready tasks end up with no worker to run on. This is thread starvation.

An unsuitable executor can also increase latency, grow queues, lower throughput, and stall the entire pipeline even while the CPU is underutilized.

## 2. Where Does CompletableFuture Execute Continuations?

Two groups of methods must be distinguished.

| Group | Examples | Where it executes |
|---|---|---|
| Without Async suffix | `thenApply`, `thenAccept`, `thenCompose`, `whenComplete` | May run on the thread completing the preceding stage or the thread calling the completion method |
| With Async suffix, no executor passed | `thenApplyAsync`, `thenComposeAsync`, `supplyAsync` | Uses the default asynchronous facility, typically `ForkJoinPool.commonPool()` |
| With Async suffix and executor passed | `thenApplyAsync(fn, executor)`, `supplyAsync(supplier, executor)` | Uses the passed executor |

There are three practical consequences:

1. A non-Async continuation does not mean it always runs on a separate thread. If the preceding stage has already completed, the continuation may run immediately on the calling thread.
2. A non-Async continuation can slow down the thread completing the preceding stage. If the callback performs blocking I/O or runs for a long time, it can hold a worker of the source executor.
3. Async without an executor still uses the default executor. Simply adding the Async suffix does not automatically move blocking work off the common pool.

Per `CompletableFuture`'s contract, async methods that do not specify an executor use the common pool unless the common pool does not support a parallelism level of at least two; in that case the JDK may create a new thread per task. Therefore, specify the executor explicitly when execution placement is an important part of the design.

## 3. Why Does Blocking in the Common Pool Easily Cause Starvation?

`ForkJoinPool.commonPool()` is a shared pool within the JVM. It typically serves short, splittable tasks that benefit from work-stealing. Many components may share this pool, including default async stages of `CompletableFuture` and several parallel processing APIs.

Suppose the common pool has a finite number of workers. If workers all run tasks such as:

```java
CompletableFuture.supplyAsync(() -> blockingDatabaseCall());
```

and each task waits on the database for a long time, workers are held in a waiting state. Other CPU-bound tasks or continuations may have to wait.

Especially dangerous is when a worker blocks waiting for another task sitting in the queue of that same pool. If all workers end up waiting this way, the task needed to unblock them never gets a chance to run. This is a form of thread-starvation deadlock.

Not every waiting operation in the common pool immediately causes deadlock. Impact depends on worker count, wait duration, task count, compensation mechanisms, and overall JVM load. Still, you should not rely on luck or current worker counts when designing a pipeline with unbounded blocking.

## 4. Choosing an Executor by Workload Type

A common breakdown:

| Workload type | Suitable executor | Notes |
|---|---|---|
| Short, CPU-bound computation | `ForkJoinPool.commonPool()` or dedicated CPU pool | Avoid blocking; size workers based on CPU and workload |
| Blocking I/O using platform threads | Dedicated I/O executor | Bound worker count, queue, and downstream connections |
| Blocking I/O on JDK 21+ | Virtual-thread-per-task executor | Scales easily for many waiting tasks; still must bound external resources |
| Tasks with ordering or special concurrency limits | Custom-configured executor | Clearly define queue, rejection, and lifecycle |

No single pool fits every type of work. Separating executors keeps one group of tasks from monopolizing another group's workers.

### 4.1. CPU-bound work

CPU-bound tasks should run on a pool with a worker count aligned to core count and real load. The common pool is often a sensible choice for short, non-blocking async stages.

If the application has a dedicated CPU pipeline, you can use a separate executor to control contention with other parallel tasks.

### 4.2. Blocking I/O

For synchronous APIs that can block, place the call on an executor dedicated to I/O:

~~~java
CompletableFuture.supplyAsync(
        () -> blockingRemoteCall(),
        ioExecutor);
~~~

While an I/O worker waits on the network or database, CPU workers can keep running their tasks.

An I/O executor should bound concurrency according to the actual capacity of downstream services. For instance, if a connection pool only allows 20 connections, creating hundreds of workers only increases the number of threads waiting on a connection.

In production, avoid defaulting to `Executors.newFixedThreadPool` without reviewing queuing: that factory uses an unbounded queue. A sudden burst of incoming load can build a huge backlog and retain many requests in memory. Use `ThreadPoolExecutor` with a bounded queue, rejection policy, timeouts, and appropriate admission control.

### 4.3. Virtual threads on JDK 21+

Virtual threads are the standard option for many workloads with heavy blocking I/O. You can use:

~~~java
ExecutorService ioExecutor =
        Executors.newVirtualThreadPerTaskExecutor();

CompletableFuture<String> result =
        CompletableFuture.supplyAsync(
                () -> blockingRemoteCall(),
                ioExecutor);
~~~

This executor creates a virtual thread per task; it should not be treated as a platform-thread pool to be reused. Virtual threads lower waiting overhead in many scenarios, though they do not make CPU-bound tasks run faster.

Virtual threads also do not create more database connections, API quota, or bandwidth. Bound concurrency at actual resources using connection pools, semaphores, or rate limiters. Do not use virtual threads to bypass downstream service load limits.

## 5. Do Not Wait on Child Futures with get or join Inside the Same Pool

A common mistake is submitting a child task to the same executor and blocking the current worker to wait for that child task:

~~~java
CompletableFuture<String> outer =
        CompletableFuture.supplyAsync(() -> {
            CompletableFuture<String> inner =
                    CompletableFuture.supplyAsync(
                            () -> loadChild(),
                            sameExecutor);

            return inner.join(); // Should not block the worker here
        }, sameExecutor);
~~~

If the pool has few workers and all workers are running outer tasks following this pattern, each worker may be waiting for a queued inner task. No workers remain to run the inner tasks. The result is starvation or deadlock.

Express the dependency using composition instead:

~~~java
CompletableFuture<String> outer =
        CompletableFuture.supplyAsync(
                () -> loadParent(),
                ioExecutor)
        .thenCompose(parent ->
                CompletableFuture.supplyAsync(
                        () -> loadChild(parent),
                        ioExecutor));
~~~

`thenCompose` connects the future returned from the next step into the same pipeline. The callback simply submits the child work and returns; the worker does not have to wait for the result via `get()` or `join()`.

Other useful composition tools:

- `thenCombine`: merges two independent futures when both complete.
- `allOf`: creates a future that completes when all input futures complete.
- `thenApply`: transforms a result synchronously, suitable for short, non-blocking callbacks.
- `thenApplyAsync(fn, executor)`: moves the transformation step onto the selected executor.

You can call `join()` or `get()` at synchronous application boundaries, such as in `main`, tests, or synchronous adapters. Avoid calling them inside a worker to wait for a task requiring that very same executor.

## 6. Keep Non-Async Continuations Short and Non-Blocking

Example:

~~~java
future.thenApply(value -> {
    return blockingDatabaseCall(value);
});
~~~

A non-Async callback may run on the thread completing the preceding future. If the callback waits on a database, it can hold the completing thread, slowing down other stages or prolonging the source's completion operation.

If the next step is I/O, specify an executor explicitly:

~~~java
future.thenApplyAsync(
        value -> blockingDatabaseCall(value),
        ioExecutor);
~~~

If the callback only transforms a small value without blocking, a non-Async continuation can avoid scheduling overhead:

~~~java
future.thenApply(String::trim);
~~~

There is no need to make every continuation Async. The goal is to choose an execution location suited to the callback's runtime and blocking behavior.

## 7. ManagedBlocker: Special Case for ForkJoinPool

Sometimes an algorithm must block inside a `ForkJoinPool` worker. The `ForkJoinPool.ManagedBlocker` and `ForkJoinPool.managedBlock(...)` APIs let you inform the pool that a worker is about to block or is blocking.

The pool may attempt to compensate with another worker to maintain target parallelism. This is support for declared blocking situations; it does not make blocking I/O free and does not guarantee unbounded compensation.

Consider ManagedBlocker only when:

- The task genuinely must wait inside a ForkJoinPool worker.
- Readiness can be accurately expressed via `isReleasable()`.
- The wait is performed in `block()` and interrupts are handled properly.
- Load has been measured and the impact of adding workers is understood.

If you can select a dedicated executor for blocking I/O, you should generally do that first. ManagedBlocker is not the default fix for a pipeline that has already overloaded the common pool with I/O.

## 8. Timeouts and Cancellation Do Not Replace Executor Management

Java 9 adds useful methods on `CompletableFuture`:

~~~java
future.orTimeout(2, TimeUnit.SECONDS);
~~~

`orTimeout` completes the future exceptionally with `TimeoutException` if the deadline is exceeded.

~~~java
future.completeOnTimeout(
        fallbackValue, 2, TimeUnit.SECONDS);
~~~

`completeOnTimeout` completes the future with a fallback value when the deadline expires.

Timeouts help bound result wait times at the future layer, yet do not themselves guarantee that the underlying I/O operation has stopped. For example, a JDBC call or synchronous library may keep running after the future has timed out.

Configure timeouts directly in the corresponding HTTP client, JDBC driver, socket, or I/O API. If work needs to be cancelled, use the cancellation handle of the underlying API and handle interrupts per its contract.

With `CompletableFuture`, `cancel(true)` does not guarantee interrupting a running task; the `mayInterruptIfRunning` parameter does not control execution in this implementation. A cancelled future represents an exceptionally completed result state, not that all external work has been halted.

## 9. Complete Example: Separating I/O and CPU, Non-Blocking Composition

Create the file **CompletableFutureExecutorDemo.java**:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.CompletionException;

public class CompletableFutureExecutorDemo {

    private static String readRemoteValue() {
        try {
            // Simulate a synchronous API that may block.
            Thread.sleep(50L);
            return "payload";
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new CompletionException(error);
        }
    }

    private static void stop(ExecutorService executor) {
        executor.shutdown();

        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException error) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) {
        ExecutorService ioExecutor = new ThreadPoolExecutor(
                2,
                2,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(16),
                new ThreadPoolExecutor.AbortPolicy());

        try {
            // Blocking I/O runs on a dedicated executor.
            // Short CPU transformation runs on the common pool.
            CompletableFuture<String> pipeline =
                    CompletableFuture.supplyAsync(
                            CompletableFutureExecutorDemo::readRemoteValue,
                            ioExecutor)
                    .thenApplyAsync(
                            String::toUpperCase,
                            ForkJoinPool.commonPool());

            // thenCompose chains the next async step
            // without blocking workers via get() or join().
            CompletableFuture<String> composed =
                    CompletableFuture.supplyAsync(
                            () -> "order-42",
                            ioExecutor)
                    .thenCompose(orderId ->
                            CompletableFuture.supplyAsync(
                                    () -> "loaded:" + orderId,
                                    ioExecutor));

            // orTimeout bounds completion time at the future layer.
            CompletableFuture<String> timed =
                    CompletableFuture.supplyAsync(
                            () -> "fast-response",
                            ioExecutor)
                    .orTimeout(2, TimeUnit.SECONDS);

            // join on the main thread, not inside a pool worker.
            System.out.println("pipeline = " + pipeline.join());
            System.out.println("composed = " + composed.join());
            System.out.println("timed = " + timed.join());
        } finally {
            stop(ioExecutor);
        }
    }
}
~~~

Compile and run with JDK 17:

~~~bash
javac --release 17 -Xlint:all -d out CompletableFutureExecutorDemo.java
java -cp out CompletableFutureExecutorDemo
~~~

Exact output:

~~~text
pipeline = PAYLOAD
composed = loaded:order-42
timed = fast-response
~~~

In the example:

- The simulated synchronous I/O call runs on a dedicated executor with two workers and a queue bounded to 16 tasks.
- The string transformation runs on the common pool because it is short CPU work.
- `thenCompose` submits the next step without blocking workers.
- `orTimeout` bounds the future's completion time.
- `join()` is called only from the main thread after the pipeline has been constructed.
- The application-created executor is shut down in `finally`; the common pool is a shared executor and is not shut down here.

The example illustrates orchestration structure. In real applications, replace `Thread.sleep` with real I/O APIs and configure timeouts on those APIs themselves.

## 10. Backpressure, Queues, and Lifecycle

Separating executors is only effective with clear load limits.

An I/O executor can use `ThreadPoolExecutor` with:

- Worker count aligned with downstream service limits.
- `ArrayBlockingQueue` or another bounded queue.
- A designed and observable rejection policy.
- Timeouts for I/O operations.
- Metrics for active workers, queue size, rejected tasks, and processing duration.

An unbounded queue can turn temporary overload into a long backlog and increased memory usage. Too small a queue can reject tasks frequently. Size it according to your latency budget and system capacity.

Do not create a new executor per request without clear lifecycle and resource bounds. Usually executors should be created at the application or service level, shared within an appropriate scope, and shut down when the service stops.

For shared executors, only the owning component is responsible for shutting them down. Do not shut down the common pool or executors managed by other frameworks.

## 11. Common Mistakes

### Putting blocking I/O onto the default common pool

Async methods without an executor argument typically use the common pool. Workers held while waiting on I/O can slow down other tasks. Pass a dedicated I/O executor or an appropriate virtual-thread executor.

### Thinking thenApply always runs on a separate thread

`thenApply` is a non-Async continuation. It may run on the thread completing the previous stage or on the caller. Keep callbacks short and non-blocking.

### Adding only the Async suffix without passing an executor

`thenApplyAsync(fn)` still uses the default async facility. If I/O isolation is needed, pass `thenApplyAsync(fn, ioExecutor)`.

### Calling join or get inside a worker to wait for a task in the same pool

When workers are held by parent tasks, child tasks may sit in the queue with no workers left to run them. Use `thenCompose`, `thenCombine`, or `allOf`.

### Using a pool with an unbounded queue for uncontrolled load

Backlogs can grow continuously, increasing latency and memory usage. Use a bounded queue and clear admission/rejection policies.

### Using too many workers compared to the database or remote service

More workers will not make downstream process faster if connections or quotas are already exhausted. Bound concurrency to real resources.

### Thinking a future's timeout stops I/O as well

`orTimeout` completes the future on deadline, yet does not automatically cancel sockets, queries, or blocking tasks. Configure timeouts and cancellation on the I/O API.

### Using virtual threads to speed up CPU computation

Virtual threads help manage many waiting tasks; they do not increase CPU capacity. For CPU-bound work, use an executor with appropriate parallelism.

### Shutting down a shared executor

Only shut down executors owned by the current component. Do not shut down the common pool or framework-managed pools.

## 12. Checklist

- [ ] Classified each step as CPU-bound or blocking.
- [ ] Understood that non-Async continuations may run on the completing or caller thread.
- [ ] Passed explicit executors to async stages where execution placement needs control.
- [ ] Separated blocking I/O from pools dedicated to CPU-bound work.
- [ ] Avoided waiting on child futures with `get()` or `join()` inside the same bounded executor.
- [ ] Used `thenCompose`, `thenCombine`, or `allOf` to express dependencies.
- [ ] Set queue and concurrency limits matching downstream resources.
- [ ] Configured timeouts at both the future layer and the I/O API layer.
- [ ] Understood ManagedBlocker as a conditional support mechanism, not a general fix.
- [ ] Considered virtual threads for blocking I/O on JDK 21+.
- [ ] Properly shut down application-owned executors.
- [ ] Measured queue wait, execution time, rejections, and end-to-end latency.

## 13. References

- [Java SE 25 API: CompletableFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Java SE 25 API: ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE 25 API: ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Java SE 25 API: ForkJoinPool](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html)
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444)
