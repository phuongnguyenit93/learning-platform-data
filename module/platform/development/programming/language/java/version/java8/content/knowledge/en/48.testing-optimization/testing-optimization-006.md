# Controllable Executors for CompletableFuture in Java 8

## 1. Why specify an Executor for CompletableFuture?

`CompletableFuture` lets you chain asynchronous processing steps into a pipeline. However, a pipeline that is correct with respect to data is not necessarily right regarding **where work executes**, **resource limits**, and **thread lifecycle**.

Example:

~~~java
CompletableFuture.supplyAsync(() -> loadOrder())
    .thenApplyAsync(order -> calculateTotal(order))
    .thenAcceptAsync(total -> publishResult(total));
~~~

The code above does not specify an executor. Async methods without an `Executor` parameter use `CompletableFuture`'s default asynchronous execution mechanism. For static methods such as `supplyAsync` and `runAsync`, that is `ForkJoinPool.commonPool()`. The common pool is a shared resource within the JVM. While convenient for short tasks, it is not always suitable for systems with heavy blocking I/O, workload isolation requirements, queue limits, or application lifecycle-bound shutdown needs.

Java 8 allows passing an executor directly to the async overloads:

~~~java
ExecutorService databaseExecutor = ...;

CompletableFuture.supplyAsync(
    () -> loadOrder(),
    databaseExecutor
);
~~~

Async continuations also provide overloads that accept an executor:

~~~java
CompletableFuture.supplyAsync(this::loadOrder, databaseExecutor)
    .thenApplyAsync(this::calculateTotal, calculationExecutor)
    .thenAcceptAsync(this::publishResult, notificationExecutor);
~~~

As a result, each step can be scheduled onto a thread group suited to its workload type. Applications can also proactively bound worker counts, queue capacity, thread names, task rejection policies, and when the executor is shut down.

This Knowledge article **"Controllable Executors for CompletableFuture"** belongs to **Testing and Optimization**, module **Java 8**. It covers choosing an executor per stage, differences between synchronous and async continuations, the common pool, creating bounded pools, queues and rejection, separating I/O and CPU workloads, error handling, shutdown, testing execution threads, and common operational pitfalls. The examples use APIs available since Java 8 and still supported on modern JDKs.

**Goal:** know precisely where each stage runs, prevent blocking tasks from unintentionally starving shared resources, establish clear load limits, and shut down executors properly according to lifecycle.

## 2. What is an Executor and what does it decide?

`java.util.concurrent.Executor` is an abstraction that accepts a `Runnable` and decides how to execute the task. It decouples **task submission** from **task execution mechanics**.

~~~java
Executor executor = ...;
executor.execute(() -> doWork());
~~~

An `Executor` may run tasks on pool threads, spawn new threads, enqueue tasks, or in the simplest case run directly on the thread calling `execute()`. Therefore, the `Executor` interface **does not by itself guarantee that tasks always run on another thread**. A direct executor such as:

~~~java
Executor direct = Runnable::run;
~~~

executes the task immediately on the calling thread. If thread isolation is required, choose an implementation that actually dispatches to worker threads, such as `ThreadPoolExecutor`.

### Executor vs. ExecutorService

| Type | Responsibility |
| --- | --- |
| `Executor` | Accepts and runs `Runnable` via `execute()` |
| `ExecutorService` | Extends `Executor` with `submit`, `shutdown`, `awaitTermination`, and lifecycle management |
| `ThreadPoolExecutor` | Thread-pool `ExecutorService` with configurable workers, queue, and rejection |
| `ForkJoinPool` | Pool for fork/join and parallel tasks; the common pool is used by default by `CompletableFuture` |

A `CompletableFuture` can accept any `Executor` implementation. In applications, `ExecutorService` is usually preferable because the component owning the pool needs to close it on shutdown.

**CompletableFuture does not own the executor passed to it.** When a future completes, it does not automatically call `shutdown()` on the pool. The component that created the pool is responsible for its lifecycle.

## 3. Three ways to attach work to a CompletionStage

Distinguish among three continuation styles.

### 3.1. Methods without the Async suffix

~~~java
CompletableFuture<String> result =
    source.thenApply(value -> transform(value));
~~~

`thenApply` does not require a new executor. The task may execute on the thread that completed the previous stage or another thread calling the completion method. If the stage is already complete when the continuation is attached, the continuation may also run immediately on the thread attaching it.

Therefore, do not assume `thenApply` always runs on a worker pool, request thread, or main thread. Execution location depends on how and when the stage completes.

### 3.2. Async methods without an Executor

~~~java
CompletableFuture<String> result =
    source.thenApplyAsync(value -> transform(value));
~~~

This method requests asynchronous execution via the stage's default asynchronous execution facility. For standard `CompletableFuture`, the default is the common pool (with the fallback described in Javadoc when the common pool does not support the required parallelism).

This is convenient when private pool control is not needed. However, unrelated workloads can still contend on the common pool.

### 3.3. Async methods with an Executor

~~~java
CompletableFuture<String> result =
    source.thenApplyAsync(
        value -> transform(value),
        calculationExecutor
    );
~~~

This gives the clearest control: the passed executor is where the async stage submits tasks for execution. Corresponding overloads in Java 8 include:

| Step | Without Executor | With Executor |
| --- | --- | --- |
| Produce async value | `supplyAsync(supplier)` | `supplyAsync(supplier, executor)` |
| Run async action | `runAsync(runnable)` | `runAsync(runnable, executor)` |
| Transform result | `thenApplyAsync(fn)` | `thenApplyAsync(fn, executor)` |
| Consume result | `thenAcceptAsync(action)` | `thenAcceptAsync(action, executor)` |
| Combine two results | `thenCombineAsync(other, fn)` | `thenCombineAsync(other, fn, executor)` |
| Chain stage | `thenComposeAsync(fn)` | `thenComposeAsync(fn, executor)` |
| Handle result/error | `handleAsync(fn)` | `handleAsync(fn, executor)` |
| React on completion | `whenCompleteAsync(fn)` | `whenCompleteAsync(fn, executor)` |

**Specifying an executor for one stage does not automatically attach that executor to subsequent stages.** To control the thread of each async continuation, pass the corresponding executor to each async overload you want to schedule.

## 4. Common pool: convenient, but not the application's private pool

Both calls below use the common pool when no executor is passed:

~~~java
CompletableFuture<User> user =
    CompletableFuture.supplyAsync(() -> repository.loadUser(id));

CompletableFuture<Void> audit =
    CompletableFuture.runAsync(() -> auditService.write(event));
~~~

Async continuations without an executor parameter also use the default asynchronous facility. For standard `CompletableFuture`, this is the common pool.

The common pool is useful for short, independent tasks that do not block for long. However, be cautious when a pipeline contains:

- synchronous database queries or HTTP calls that can wait for long periods;
- blocking file reads/writes;
- external service calls with unpredictable latency;
- large volumes of tasks with uneven execution times;
- requirements to isolate one workload from another;
- custom queue, thread naming, rejection, or shutdown needs.

If a worker in the shared pool blocks for a long time, execution capacity for other tasks decreases. Moving blocking I/O tasks to a dedicated executor limits blast radius and lets you configure concurrency to match downstream service capacity.

**There is no need to replace the common pool in every case.** If tasks are small, non-blocking, and have no special operational requirements, using the default executor can be completely reasonable. Create dedicated pools only when justified by workload, isolation, capacity, or lifecycle needs.

## 5. Do not confuse thenApply with thenApplyAsync

Example:

~~~java
CompletableFuture<Integer> source =
    new CompletableFuture<Integer>();

CompletableFuture<String> inline =
    source.thenApply(value ->
        Thread.currentThread().getName());

CompletableFuture<String> async =
    source.thenApplyAsync(value ->
        Thread.currentThread().getName(), executor);

source.complete(42);
~~~

If the `thenApply` continuation is attached before `source` completes, it can run directly on the thread calling `source.complete(42)`. The `thenApplyAsync` continuation is submitted to the specified executor.

This affects:

- latency of the thread completing the previous stage;
- which thread holds locks or is handling requests;
- thread context, `ThreadLocal`, and tracing;
- whether the callback might block the completing thread.

**Do not mechanically turn every `thenApply` into `thenApplyAsync`.** Synchronous continuations are very useful for small, fast, non-blocking transformations. Use async when offloading work to an executor or isolating heavy/blocking work.

## 6. Example 1 — controlling the executor per stage

File **`ExplicitExecutorDemo.java`** uses a `ThreadPoolExecutor` with one worker, a bounded queue, and custom thread names. Both `supplyAsync` and `thenApplyAsync` receive the same executor.

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class ExplicitExecutorDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static ThreadFactory namedFactory(final String prefix) {
        final AtomicInteger ids = new AtomicInteger();
        return task -> new Thread(
            task, prefix + "-" + ids.incrementAndGet());
    }

    public static void main(String[] args) throws Exception {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
            1, 1, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<Runnable>(8),
            namedFactory("cf-worker"),
            new ThreadPoolExecutor.AbortPolicy());

        try {
            String trace = CompletableFuture
                .supplyAsync(
                    () -> Thread.currentThread().getName(),
                    executor)
                .thenApplyAsync(
                    source -> source + "|"
                        + Thread.currentThread().getName(),
                    executor)
                .join();

            String[] threads = trace.split("\\\\|");
            check(threads.length == 2, "two stages");
            check(threads[0].startsWith("cf-worker-"),
                "supplier executor");
            check(threads[1].startsWith("cf-worker-"),
                "continuation executor");

            System.out.println("supplierThread=" + threads[0]);
            System.out.println("continuationThread=" + threads[1]);
            System.out.println("explicitExecutorUsed=true");
            System.out.println("PASS");
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "executor did not terminate");
                }
            }
        }
    }
}
~~~

Compile/run:

~~~bash
javac --release 8 -encoding UTF-8 ExplicitExecutorDemo.java
java ExplicitExecutorDemo
~~~

**Verified stdout:**

~~~text
supplierThread=cf-worker-1
continuationThread=cf-worker-1
explicitExecutorUsed=true
PASS
~~~

Because the pool has one worker, both stages run on thread `cf-worker-1`. Thread names confirm the task ran on the designated executor; they also help identify pools in logs and thread dumps.

## 7. Example 2 — observing threads of thenApply vs. thenApplyAsync

File **`ContinuationThreadDemo.java`** completes the source future from a thread named `completion-thread`. The non-async continuation runs on the thread completing `source`; the async continuation runs on its dedicated executor.

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class ContinuationThreadDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static ThreadFactory namedFactory(final String prefix) {
        final AtomicInteger ids = new AtomicInteger();
        return task -> new Thread(
            task, prefix + "-" + ids.incrementAndGet());
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor =
            Executors.newSingleThreadExecutor(
                namedFactory("async-stage"));

        CompletableFuture<Integer> source =
            new CompletableFuture<Integer>();

        CompletableFuture<String> nonAsync =
            source.thenApply(
                value -> Thread.currentThread().getName());

        CompletableFuture<String> async =
            source.thenApplyAsync(
                value -> Thread.currentThread().getName(),
                executor);

        Thread completer = new Thread(
            () -> source.complete(42),
            "completion-thread");

        try {
            completer.start();
            completer.join();

            String inlineThread = nonAsync.join();
            String asyncThread = async.join();

            check("completion-thread".equals(inlineThread),
                "non-async continuation");
            check(asyncThread.startsWith("async-stage-"),
                "async continuation executor");

            System.out.println("thenApplyThread=" + inlineThread);
            System.out.println("thenApplyAsyncThread=" + asyncThread);
            System.out.println("differentExecutionContexts=true");
            System.out.println("PASS");
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "executor did not terminate");
                }
            }
        }
    }
}
~~~

~~~bash
javac --release 8 -encoding UTF-8 ContinuationThreadDemo.java
java ContinuationThreadDemo
~~~

**Verified stdout:**

~~~text
thenApplyThread=completion-thread
thenApplyAsyncThread=async-stage-1
differentExecutionContexts=true
PASS
~~~

This explains why heavy or blocking callbacks should not be placed in `thenApply` if the thread completing `source` needs to respond quickly. To offload work to a pool, use the async overload and pass a specific executor.

## 8. Designing a bounded ThreadPoolExecutor

`ThreadPoolExecutor` lets you control its parameters:

~~~java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    corePoolSize,
    maximumPoolSize,
    keepAliveTime,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<Runnable>(queueCapacity),
    threadFactory,
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

| Parameter | Meaning |
| --- | --- |
| `corePoolSize` | Core workers maintained by the pool per policy |
| `maximumPoolSize` | Maximum number of workers |
| `keepAliveTime` | Duration idle workers beyond core are kept alive |
| `workQueue` | Queue holding tasks waiting for a worker |
| `threadFactory` | Creates worker threads, sets names, or applies required configuration |
| `RejectedExecutionHandler` | Handles tasks that cannot be accepted due to shutdown or saturation |

### Task acceptance order

Under standard `ThreadPoolExecutor` configuration, task acceptance follows this order:

1. If running workers are fewer than `corePoolSize`, the pool prefers creating a new worker.
2. Once `corePoolSize` is reached, the pool prefers placing tasks in the queue.
3. If the queue cannot accept more tasks, the pool increases workers up to `maximumPoolSize`.
4. If the queue is full and `maximumPoolSize` is reached, the task is rejected via the rejection handler.

This clarifies a common misconception: **`maximumPoolSize` is not necessarily used immediately when core workers are busy**. As long as the queue accepts tasks, the pool prioritizes the queue first.

### Why use a bounded queue?

An unbounded queue can accumulate a massive backlog when submission rate exceeds processing rate. This increases memory, latency, and wait time; configuring `maximumPoolSize` also usually fails to scale workers beyond core if the queue always accepts tasks.

A bounded queue like `ArrayBlockingQueue` enforces an explicit capacity. When load exceeds capacity, the executor must reject or apply a chosen backpressure policy. Queue size should be based on acceptable latency, arrival rate, processing time, and memory; do not pick an arbitrary number and treat it as optimal.

## 9. Rejection policies and backpressure

When the executor is shut down or hits worker/queue limits, `RejectedExecutionHandler` determines how new tasks are handled.

| Policy | Behavior | When to consider |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Good default when you must know a task was not accepted |
| `CallerRunsPolicy` | Calling thread runs the task if pool is not shut down | Can create feedback/backpressure by slowing the caller |
| `DiscardPolicy` | Silently drops the task | Only appropriate when task loss is explicitly acceptable |
| `DiscardOldestPolicy` | Drops the oldest queued task and retries | Rarely appropriate; understand impact on dropped tasks |

With `CompletableFuture` pipelines, avoid policies that silently drop tasks if the rest of the system is awaiting future completion. If a task is discarded without completing the future, callers may wait forever. Rejection policies must be tested, monitored, and designed around the application contract.

`CallerRunsPolicy` can cause a task to execute directly on the submitting thread. When submitted from a thread completing a stage, the callback can run inline on that thread, extending completion time. This is intentional backpressure, though thread context and latency must be accounted for.

**Do not raise `maximumPoolSize` without bound to avoid rejection.** Threads are not free; spawning too many workers causes context switching, CPU contention, memory pressure, and overloads databases or downstream services.

## 10. Example 3 — AbortPolicy rejects tasks when the queue is full

File **`BoundedQueueRejectionDemo.java`** configures one worker and a queue holding one task. The first task is held with a latch, the second sits in the queue, and the third is rejected.

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class BoundedQueueRejectionDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static ThreadFactory namedFactory() {
        final AtomicInteger ids = new AtomicInteger();
        return task -> new Thread(
            task, "bounded-worker-" + ids.incrementAndGet());
    }

    public static void main(String[] args) throws Exception {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
            1, 1, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<Runnable>(1),
            namedFactory(),
            new ThreadPoolExecutor.AbortPolicy());

        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        boolean rejected = false;
        boolean firstStarted = false;
        int queued;

        try {
            executor.execute(() -> {
                started.countDown();
                try {
                    release.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            });

            firstStarted = started.await(2, TimeUnit.SECONDS);
            check(firstStarted, "first task started");

            executor.execute(() -> { });
            queued = executor.getQueue().size();

            try {
                executor.execute(() -> { });
            } catch (RejectedExecutionException expected) {
                rejected = true;
            }

            check(queued == 1, "one queued task");
            check(rejected, "third task rejected");

            System.out.println("firstTaskStarted=" + firstStarted);
            System.out.println("queuedTasks=" + queued);
            System.out.println("thirdTaskRejected=" + rejected);
            System.out.println("PASS");
        } finally {
            release.countDown();
            executor.shutdown();
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "executor did not terminate");
                }
            }
        }
    }
}
~~~

~~~bash
javac --release 8 -encoding UTF-8 BoundedQueueRejectionDemo.java
java BoundedQueueRejectionDemo
~~~

**Verified stdout:**

~~~text
firstTaskStarted=true
queuedTasks=1
thirdTaskRejected=true
PASS
~~~

The test proves capacity enforcement: one task running, one waiting, and the next rejected. Latches ensure saturation is created deterministically without timing guesses via `Thread.sleep()`.

### Rejection when calling CompletableFuture

Async methods must submit tasks into the executor. If the executor rejects the task, the application must handle that condition as part of pipeline operations. Never assume the queue always has space or the pool is always running. `AbortPolicy` keeps rejections visible; write tests for the exact overload and runtime in use if application logic depends on how rejection surfaces through the future.

## 11. Separating executors by workload type

A common pattern uses separate pools for blocking I/O and CPU-bound work:

~~~java
CompletableFuture.supplyAsync(
    () -> repository.loadOrder(id),
    ioExecutor
).thenApplyAsync(
    order -> calculateTotals(order),
    cpuExecutor
).thenAcceptAsync(
    result -> notifyClient(result),
    notificationExecutor
);
~~~

Rationale:

- I/O can wait on sockets, databases, or external services; workers may remain tied up while waiting.
- CPU transformations consume CPU and must be scheduled so blocking tasks do not exhaust all workers.
- Notifications may have distinct throughput, rate limits, or latency profiles.
- Separate pools provide isolated limits and observability per workload class.

You do not necessarily need a separate pool for every stage. Too many pools increase complexity, thread count, and queues. Create pools along **meaningful workload boundaries**, such as database I/O, CPU transforms, and outbound callbacks.

### Pool sizing

There is no single thread-count formula valid for every application:

- CPU-bound work usually starts testing around available processor count, then measures throughput/latency.
- I/O-bound work may need more threads than cores because workers spend time waiting, while respecting connection limits, rate limits, and downstream capacity.
- Queues must balance burst absorption against maximum wait time.
- If tasks can exhibit long or unbounded latency, enforce timeouts, concurrency limits, and a rejection policy.

Track metrics such as active thread count, pool size, queue size, task count, completed count, rejection count, and latency. Use production/load-test metrics to tune rather than guessing from a sample figure.

## 12. Example 4 — I/O and CPU running on two separate executors

File **`WorkloadExecutorsDemo.java`** uses an `io-worker` pool to produce data and a `cpu-worker` pool to transform it. Both stages pass their executors explicitly.

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.Locale;

public class WorkloadExecutorsDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static ThreadFactory namedFactory(final String prefix) {
        final AtomicInteger ids = new AtomicInteger();
        return task -> new Thread(
            task, prefix + "-" + ids.incrementAndGet());
    }

    static ThreadPoolExecutor pool(String prefix) {
        return new ThreadPoolExecutor(
            1, 1, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<Runnable>(8),
            namedFactory(prefix),
            new ThreadPoolExecutor.AbortPolicy());
    }

    static void stop(ExecutorService executor)
            throws InterruptedException {
        executor.shutdown();
        if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "executor did not terminate");
            }
        }
    }

    public static void main(String[] args) throws Exception {
        ThreadPoolExecutor ioExecutor = pool("io-worker");
        ThreadPoolExecutor cpuExecutor = pool("cpu-worker");

        try {
            String trace = CompletableFuture
                .supplyAsync(
                    () -> Thread.currentThread().getName()
                        + "|payload",
                    ioExecutor)
                .thenApplyAsync(input ->
                    input.substring(0, input.indexOf('|')) + "|"
                    + Thread.currentThread().getName() + "|"
                    + input.substring(input.indexOf('|') + 1)
                        .toUpperCase(Locale.ROOT),
                    cpuExecutor)
                .join();

            String[] parts = trace.split("\\\\|");
            check(parts.length == 3, "trace shape");
            check(parts[0].startsWith("io-worker-"), "I/O stage");
            check(parts[1].startsWith("cpu-worker-"), "CPU stage");
            check("PAYLOAD".equals(parts[2]), "transformed result");

            System.out.println("ioThread=" + parts[0]);
            System.out.println("cpuThread=" + parts[1]);
            System.out.println("result=" + parts[2]);
            System.out.println("separateExecutors=true");
            System.out.println("PASS");
        } finally {
            stop(ioExecutor);
            stop(cpuExecutor);
        }
    }
}
~~~

~~~bash
javac --release 8 -encoding UTF-8 WorkloadExecutorsDemo.java
java WorkloadExecutorsDemo
~~~

**Verified stdout:**

~~~text
ioThread=io-worker-1
cpuThread=cpu-worker-1
result=PAYLOAD
separateExecutors=true
PASS
~~~

The example does not hit a real database; thread names demonstrate that the first and second stages were dispatched to two distinct executors. In applications, replace string creation with actual I/O and uppercasing with real CPU computation.

## 13. ThreadFactory: naming and configuring workers

`ThreadFactory` determines how the pool creates threads. Naming threads helps when reading thread dumps, logs, and metrics:

~~~java
AtomicInteger ids = new AtomicInteger();

ThreadFactory factory = task ->
    new Thread(task, "orders-io-" + ids.incrementAndGet());
~~~

Names should reflect the workload or owning component, such as `orders-db-1` for database I/O, `image-cpu-1` for CPU image processing, and `notification-1` for sending notifications.

You can configure an uncaught exception handler, daemon status, or priority when clearly justified. Avoid arbitrary priority changes. Daemon threads allow the JVM to exit while workers are still alive, which can terminate incomplete tasks on process exit. For application-managed executors, prefer orderly shutdown rather than relying on daemon threads.

Thread names do not replace tracing context. `ThreadLocal` is not automatically copied across async stages. If request IDs, security context, or tracing spans are required, pass context explicitly or use a framework-supported context propagation mechanism.

## 14. Executor lifecycle: create once, reuse, and shut down properly

An executor belongs to the **lifecycle of the component that created it**, such as a service, application context, or subsystem. Do not create a new pool per request or per `CompletableFuture`; that multiplies threads, queues, and startup overhead while complicating shutdown.

Lifecycle model:

~~~text
Application/service start
       |
       v
Create executor and configure pool
       |
       v
Accept tasks / CompletableFuture pipelines
       |
       v
Stop accepting new work
       |
       v
executor.shutdown()
       |
       v
awaitTermination(timeout)
       |
       +---- completed -> service shutdown
       |
       +---- timeout -> shutdownNow() per policy
~~~

`shutdown()` stops accepting new tasks while allowing already-accepted tasks to finish. It **does not wait** for tasks to finish. Call `awaitTermination()` to wait up to a bounded deadline.

`shutdownNow()` attempts to stop running tasks, stops processing queued tasks, and returns the list of unstarted tasks. This is best-effort; tasks must cooperate with interruption to terminate cleanly.

### Two-phase shutdown helper

~~~java
static void shutdownAndAwaitTermination(
        ExecutorService executor) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException ex) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

The 30-second timeout is only an example; choose timeouts based on SLA and application shutdown constraints. If the waiting thread is interrupted, invoke `shutdownNow` per policy and restore the interrupt flag via `Thread.currentThread().interrupt()`.

**Never call shutdown on a shared executor after each future.** When multiple services share a pool, establish a clear owner/lifecycle coordinator so one component does not shut down the pool while others still need to submit tasks.

## 15. Example 5 — shutdown still allows accepted tasks to complete

File **`ExecutorShutdownDemo.java`** submits a task to an executor, calls `shutdown` right after the task is accepted, and confirms the task completes and the pool terminates. New tasks after shutdown are rejected.

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class ExecutorShutdownDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static ThreadFactory namedFactory() {
        final AtomicInteger ids = new AtomicInteger();
        return task -> new Thread(
            task, "shutdown-worker-" + ids.incrementAndGet());
    }

    public static void main(String[] args) throws Exception {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
            1, 1, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<Runnable>(4),
            namedFactory(),
            new ThreadPoolExecutor.AbortPolicy());

        try {
            CompletableFuture<String> accepted =
                CompletableFuture.supplyAsync(
                    () -> "completed@"
                        + Thread.currentThread().getName(),
                    executor);

            executor.shutdown();

            String result = accepted.join();
            boolean terminated =
                executor.awaitTermination(2, TimeUnit.SECONDS);

            boolean rejectedAfterShutdown = false;
            try {
                executor.execute(() -> { });
            } catch (RejectedExecutionException expected) {
                rejectedAfterShutdown = true;
            }

            check(result.startsWith("completed@shutdown-worker-"),
                "accepted task completed");
            check(terminated, "executor terminated");
            check(rejectedAfterShutdown,
                "new task rejected after shutdown");

            System.out.println("acceptedTask=" + result);
            System.out.println("terminated=" + terminated);
            System.out.println("newTaskRejectedAfterShutdown="
                + rejectedAfterShutdown);
            System.out.println("PASS");
        } finally {
            if (!executor.isShutdown()) executor.shutdown();
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "executor did not terminate");
                }
            }
        }
    }
}
~~~

~~~bash
javac --release 8 -encoding UTF-8 ExecutorShutdownDemo.java
java ExecutorShutdownDemo
~~~

**Verified stdout:**

~~~text
acceptedTask=completed@shutdown-worker-1
terminated=true
newTaskRejectedAfterShutdown=true
PASS
~~~

Tasks accepted before shutdown still run. After shutdown, the executor rejects new tasks. In real applications, stop incoming task producers before shutting down the executor to avoid rejections during shutdown.

## 16. Error handling across pipeline and executor

If a stage completes exceptionally, continuations expecting normal results such as `thenApply` do not run. The error propagates down the pipeline until a handling stage is reached.

Key APIs:

| API | When it runs | Purpose |
| --- | --- | --- |
| `exceptionally(fn)` | When upstream stage fails | Convert error into a fallback result |
| `handle(fn)` | Success or failure | Transform based on value/error |
| `whenComplete(action)` | Success or failure | Observe result/error, usually for side effects |
| `handleAsync(fn, executor)` | Success or failure, via executor | Recovery/transform with thread control |
| `whenCompleteAsync(action, executor)` | Success or failure, via executor | Observation callback on designated pool |

Recovery example:

~~~java
CompletableFuture<String> result =
    CompletableFuture.supplyAsync(
        () -> remoteService.fetch(),
        ioExecutor
    ).handleAsync((value, error) -> {
        if (error != null) {
            return "fallback";
        }
        return value;
    }, recoveryExecutor);
~~~

Distinguish task execution failures from executor submission failures. A pool can reject tasks because it is shut down or saturated. Rejection policies must be explicit and observable; never treat a full queue as an impossible state.

When debugging, unwrap `CompletionException` or `ExecutionException` to inspect the root cause. Do not swallow exceptions and return a generic fallback without recording them if doing so hides operational failures.

## 17. Example 6 — recovery stage running on a specified executor

File **`CompletableFutureRecoveryDemo.java`** throws an error in the supplier, chains `thenApplyAsync` (which is skipped because the upstream stage failed), and uses `handleAsync` to recover the result on a dedicated executor.

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class CompletableFutureRecoveryDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static ThreadFactory namedFactory() {
        final AtomicInteger ids = new AtomicInteger();
        return task -> new Thread(
            task, "recovery-worker-" + ids.incrementAndGet());
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor =
            Executors.newSingleThreadExecutor(namedFactory());

        try {
            String result = CompletableFuture
                .supplyAsync(() -> {
                    throw new IllegalStateException(
                        "service unavailable");
                }, executor)
                .thenApplyAsync(
                    value -> "value=" + value,
                    executor)
                .handleAsync((value, error) -> {
                    if (error == null) return value;

                    Throwable cause = error;
                    while (cause instanceof CompletionException
                            && cause.getCause() != null) {
                        cause = cause.getCause();
                    }
                    return "recovered:" + cause.getMessage();
                }, executor)
                .join();

            check("recovered:service unavailable".equals(result),
                "exception recovery");

            System.out.println("result=" + result);
            System.out.println("recoveredOnExplicitExecutor=true");
            System.out.println("PASS");
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "executor did not terminate");
                }
            }
        }
    }
}
~~~

~~~bash
javac --release 8 -encoding UTF-8 CompletableFutureRecoveryDemo.java
java CompletableFutureRecoveryDemo
~~~

**Verified stdout:**

~~~text
result=recovered:service unavailable
recoveredOnExplicitExecutor=true
PASS
~~~

`handleAsync` receives both result and error. When an error is present, the example unwraps `CompletionException` and returns a fallback. In production, recovery must clearly define which errors are retryable, which must propagate, and what fallback has business validity.

## 18. join/get and the risk of self-starving a pool

`join()` and `get()` block awaiting results. Using them at synchronous boundaries such as `main`, tests, or adapters obligated to return synchronously can make sense. However, if a pool worker runs a stage that blocks waiting for another future requiring the same small pool, the system can deadlock itself.

Conceptual anti-pattern to avoid:

~~~java
// Anti-pattern when running inside a small pool's worker.
CompletableFuture.supplyAsync(() -> {
    return anotherFuture.join();
}, sameSmallExecutor);
~~~

If every worker blocks waiting on tasks queued in the very same pool, no free worker remains to execute the awaited tasks. This is thread starvation/deadlock caused by dependency design.

Prefer chaining pipelines with `thenCompose`, `thenCombine`, and appropriate continuations instead of blocking a worker to wait for another stage. If synchronous waiting is unavoidable, explicitly identify which pool runs the awaited task and which pool is blocking.

## 19. Cancellation and timeouts do not solve task lifecycles by themselves

`CompletableFuture.cancel(...)` completes the future in a cancelled/exceptional state. Because `CompletableFuture` does not directly own the underlying computation like a typical `FutureTask`, do not assume cancelling always interrupts the thread running the supplier.

Blocking tasks require dedicated timeouts in I/O APIs (such as client/database timeouts) or cooperative cancellation tokens/interruption checked by the task itself. Never hold a worker indefinitely in a call without a timeout.

In Java 8, `CompletableFuture` does not yet have the timeout helpers added in later Java versions; if code must run on Java 8, implement timeouts using Java 8-compatible APIs and schedulers. Do not copy APIs introduced in newer JDKs into a Java 8 module.

## 20. ThreadLocal and context propagation across executors

A request often carries context such as correlation ID, trace ID, tenant ID, or security context. `ThreadLocal` binds data to the current thread; when `CompletableFuture` switches to another worker, that data does not automatically transfer.

Do not assume:

~~~java
requestContext.set(context);
CompletableFuture.supplyAsync(this::work, executor);
~~~

will cause `requestContext.get()` inside the worker to return the same context.

Suitable approaches:

- pass context as explicit parameters to each stage;
- create an immutable context object and capture it before submission;
- use an executor wrapper or context propagation library supported by your framework;
- restore and clear context in `finally` when using a `ThreadLocal` wrapper.

In particular, pools reuse workers. If a `ThreadLocal` is set and not cleared promptly, subsequent requests can read data from earlier requests. Never use `ThreadLocal` to pass security data implicitly without a strict cleanup protocol.

## 21. Observing and testing executors

Naming threads aids log reading, while operating pools requires additional metrics:

| Metric | Question to answer |
| --- | --- |
| Pool size | How many workers currently exist? |
| Active count | How many workers are currently busy? |
| Queue size | How many tasks are waiting? |
| Completed task count | How many tasks has the pool finished? |
| Task count | Approximately how many total tasks have been scheduled? |
| Rejection count | How many tasks were refused? |
| Task latency | How long did tasks wait in the queue and execute? |
| Error rate | How many tasks completed exceptionally? |

`ThreadPoolExecutor` exposes approximate metrics like `getActiveCount()`, `getPoolSize()`, `getQueue().size()`, `getTaskCount()`, and `getCompletedTaskCount()`. These are observational gauges, not exact transactional measurements. You can wrap the executor or instrument tasks to measure queue wait and execution time.

### Testing execution threads

A simple test can return the thread name from each stage, as in examples 1–4. For more complex logic:

- use latches/barriers to synchronize tests and avoid `sleep`;
- verify stages are submitted to the right executor;
- verify queue capacity and rejection;
- verify shutdown rejects new tasks while completing accepted tasks;
- verify exceptions propagate/recover properly;
- verify no workers remain after tests close the pool;
- do not assert specific worker thread ordering if the pool has multiple workers and order is not part of the contract.

Tests should not use `Thread.sleep()` hoping a task has executed. Use `CountDownLatch`, `CyclicBarrier`, or future completion to wait on concrete conditions.

## 22. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `supplyAsync` without executor for long blocking work | Ties up the shared common pool | Create dedicated executors by workload |
| Attaching an executor only on the first stage | Subsequent async continuations still use the default facility | Pass the executor to every async stage needing control |
| Assuming `thenApply` always runs on a pool | May run on the thread completing the source | Use `thenApplyAsync(fn, executor)` to switch threads |
| Assuming every `Executor` is asynchronous | Direct executors may run on the caller | Choose an executor with real worker threads |
| Using unbounded queues | Task backlog and memory can grow unchecked | Bounded queue and rejection policy |
| Assuming `maximumPoolSize` scales immediately when core is busy | Pool prioritizes the queue first | Understand `core → queue → max → reject` order |
| Using `DiscardPolicy` for pipelines needing results | Futures may never complete if tasks are dropped | Use explicit rejection and handle errors |
| Using `CallerRuns` without checking the calling thread | Callbacks can run inline and inflate latency | Evaluate backpressure and thread context |
| Creating a pool per request | Spawns excessive workers, hard to shut down | Pool owned by service/application |
| Expecting pool to auto-close when future finishes | Workers may live forever | Owner calls `shutdown`/`awaitTermination` |
| Calling `shutdown` after every future | Other requests lose the ability to submit tasks | Shut down pool per owner lifecycle |
| Blocking with `join` inside a small pool | Starvation or deadlock | Chain stages non-blockingly |
| Sharing one pool for I/O and CPU carelessly | Workloads interfere with each other | Separate pools when isolation helps |
| Omitting timeouts on I/O tasks | Workers held indefinitely | Client/downstream timeouts and cooperative cancellation |
| Relying on `ThreadLocal` across async stages | Context lost or leaked across requests | Pass context/propagate and clean up |
| Not handling `RejectedExecutionException` | Lost tasks or unobserved submit errors | Design for and test saturation/shutdown |
| Monitoring only pool size | Blind to backlog and latency | Monitor active count, queue size, rejections, and task latency |
| Using `sleep` in concurrency tests | Flaky tests | Latches/barriers/future completion |

## 23. Executor decision matrix

| Scenario | Choice |
| --- | --- |
| Short, non-blocking work, no isolation needed | Default common pool may suffice |
| Blocking database/JDBC work | Dedicated executor with concurrency bounded by connection pool |
| Blocking HTTP client calls | Dedicated pool with timeouts/rate limits per downstream |
| Heavy CPU transformations | CPU pool sized according to measured resources |
| Outbound notifications | Dedicated pool if rate limiting and isolation are needed |
| Small synchronous stage | `thenApply`/`thenAccept` if running on completing thread is acceptable |
| Heavy stage needing thread handoff | `thenApplyAsync(fn, executor)` |
| Task queue prone to spikes | Bounded queue and explicit rejection policy |
| Application shutdown | Stop submitting, `shutdown`, `await`, escalate per policy |

## 24. Practice exercises with answers

### Exercise 1 — default executor

**Prompt:** Which executor does `CompletableFuture.supplyAsync(() -> load())` use?

**Answer:** The static overload without an executor uses `ForkJoinPool.commonPool()` per Javadoc.

### Exercise 2 — specifying an executor

**Prompt:** Which overload runs a supplier on a dedicated pool?

**Answer:** `CompletableFuture.supplyAsync(supplier, executor)`.

### Exercise 3 — continuations

**Prompt:** Does `thenApply(fn)` guarantee running on a different thread?

**Answer:** No. It may run on the thread completing the upstream stage or the thread invoking completion. Use `thenApplyAsync(fn, executor)` when dispatching through an executor is needed.

### Exercise 4 — subsequent stages

**Prompt:** An executor was passed to `supplyAsync`. Does a subsequent `thenApplyAsync(fn)` automatically inherit that executor?

**Answer:** Do not assume so. Overloads without an executor use the default async facility; pass an executor to every stage requiring control.

### Exercise 5 — Direct Executor

**Prompt:** Can an `Executor` implementation calling `command.run()` in `execute()` cause an async stage to run on the caller?

**Answer:** Yes. The `Executor` interface does not require asynchronous execution; the implementation defines the execution policy.

### Exercise 6 — bounded queue

**Prompt:** A `ThreadPoolExecutor` has one worker and queue capacity one. The worker is busy and a second task is queued. What happens to a third task under `AbortPolicy`?

**Answer:** It is rejected with `RejectedExecutionException`.

### Exercise 7 — core and maximum

**Prompt:** When the core worker is busy but the queue still has capacity, does the pool immediately spawn workers up to maximum?

**Answer:** No. `ThreadPoolExecutor` prioritizes the queue first; it grows workers past core only when the queue cannot accept the task.

### Exercise 8 — CallerRunsPolicy

**Prompt:** When the pool is saturated, which thread can `CallerRunsPolicy` run a stage on?

**Answer:** The thread calling `execute()` may run the task, provided the pool is not shut down. This applies backpressure, though it can affect latency and thread context.

### Exercise 9 — shutdown

**Prompt:** Does `shutdown()` wait for tasks to finish?

**Answer:** No. It stops accepting new tasks and lets accepted tasks continue. Use `awaitTermination()` to wait.

### Exercise 10 — shutdownNow

**Prompt:** Does `shutdownNow()` guarantee running tasks stop immediately?

**Answer:** No. It attempts to interrupt running tasks and drains queued tasks; tasks must cooperate with interruption.

### Exercise 11 — pool ownership

**Prompt:** A `CompletableFuture` uses a service's executor. When the future finishes, who closes the executor?

**Answer:** The component owning the executor according to service/application lifecycle; `CompletableFuture` never shuts down the pool itself.

### Exercise 12 — common pool and I/O

**Prompt:** A stage calls a long blocking API. Should it be sent to the common pool by default?

**Answer:** Be cautious. A dedicated executor isolates blocking tasks and limits concurrency per downstream service.

### Exercise 13 — unbounded queues

**Prompt:** What issues can an unbounded queue cause?

**Answer:** Backlogs and memory can grow large; `maximumPoolSize` typically never spawns workers past core while the queue accepts tasks.

### Exercise 14 — exceptions

**Prompt:** Which API runs a recovery stage on a dedicated executor?

**Answer:** `handleAsync(fn, executor)` or `exceptionally`/appropriate handling; Java 8 provides `handleAsync` accepting an executor.

### Exercise 15 — ThreadLocal

**Prompt:** Does a request's `ThreadLocal` automatically transfer to workers in `CompletableFuture`?

**Answer:** No. Pass context explicitly or use an appropriate propagation and cleanup mechanism.

### Exercise 16 — testing concurrency

**Prompt:** Why is using `Thread.sleep()` to test a full queue unreliable?

**Answer:** Timing depends on hardware and the scheduler. Use a latch to verify the worker is busy before filling the queue and testing rejection.

## 25. Self-assessment questions

**1.** Which package is `Executor` in? — `java.util.concurrent`.

**2.** What is `Executor`'s core method? — `execute(Runnable)`.

**3.** Must an `Executor` always run tasks on another thread? — No.

**4.** What does `CompletableFuture.supplyAsync` without an executor use? — The common pool.

**5.** What is the overload with an executor? — `supplyAsync(supplier, executor)`.

**6.** How do `thenApply` and `thenApplyAsync` differ? — `thenApply` does not request an async executor; `thenApplyAsync` uses the default facility or supplied executor.

**7.** Does the first stage's executor apply automatically to all later stages? — No.

**8.** What are `ThreadPoolExecutor`'s main bounding parameters? — `core`, `maximum`, queue, `keepAlive`, `ThreadFactory`, and rejection handler.

**9.** Why should queues be bounded? — To control backlog, latency, and memory.

**10.** What does `AbortPolicy` do? — Throws `RejectedExecutionException`.

**11.** What effect can `CallerRunsPolicy` create? — Backpressure by having the caller run the task.

**12.** What risk does `DiscardPolicy` pose for `CompletableFuture`? — Tasks may be silently dropped, leaving the future waiting forever.

**13.** Why separate I/O and CPU executors? — To isolate workloads with different blocking behaviors and resource profiles.

**14.** Does `shutdown` wait for tasks to complete? — No.

**15.** How do you wait for a pool to finish? — `awaitTermination`.

**16.** Does `CompletableFuture` automatically close the passed executor? — No.

**17.** Why avoid calling `join` inside a small worker pool? — It can exhaust workers and cause starvation/deadlock.

**18.** Does `ThreadLocal` automatically propagate across async stages? — No.

**19.** What should be used to confirm a task started before filling a queue in tests? — `CountDownLatch` or an appropriate synchronization primitive.

**20.** Which metrics should be monitored besides pool size? — Active count, queue size, rejections, task count, completed count, and latency.

## Official documentation

- [Java SE 8 — CompletableFuture](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletableFuture.html) — `supplyAsync`, `runAsync`, async continuations, and `Executor`-taking overloads.
- [Java SE 26 — CompletableFuture](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html) — default asynchronous facility, common pool, and current APIs.
- [Java SE 8 — Executor](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/Executor.html) — execution policies and `execute` contract.
- [Java SE 8 — ExecutorService](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ExecutorService.html) — `submit`, `shutdown`, `awaitTermination`, and lifecycle.
- [Java SE 8 — ThreadPoolExecutor](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ThreadPoolExecutor.html) — core/max, queues, `ThreadFactory`, and rejection policies.
- [Java SE 26 — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) — queue strategies, saturation, rejection, and shutdown.
- [Java SE 8 — RejectedExecutionHandler](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/RejectedExecutionHandler.html) — handling unaccepted tasks.
- [Java SE 8 — ThreadFactory](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ThreadFactory.html) — creating worker threads.
- [Java SE 8 — CompletionStage](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletionStage.html) — semantics of continuations and exceptional completion.

**Takeaway:** `CompletableFuture` describes the flow of results; `Executor` decides how tasks are scheduled. Use async overloads with an explicit executor whenever stage threads must be controlled. `thenApply` can run on the thread completing the prior stage, while async overloads without an executor use the default facility. Dedicated pools need bounded queues, appropriate rejection policies, and an owner responsible for shutdown. Separate blocking I/O from CPU work when isolation matters; compose stages instead of blocking workers with `join`; and test queues, threads, and lifecycle using latches/futures rather than arbitrary timing.
