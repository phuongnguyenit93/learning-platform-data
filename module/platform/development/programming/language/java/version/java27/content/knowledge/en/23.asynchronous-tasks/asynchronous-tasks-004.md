# Choosing an Executor and Avoiding Blocking the Common Pool in Java 27

**Executor** is the component that determines where a task executes and how it is scheduled. In Java, calling `CompletableFuture.supplyAsync(...)`, running `parallelStream()`, or submitting tasks to an `ExecutorService` all initiate asynchronous work, yet **not every executor choice suits every workload type**.

A common design mistake is submitting many **long-blocking** tasks (network reads, database waits, `Thread.sleep`, waiting on other futures) to `ForkJoinPool.commonPool()`. Because the common pool is a shared resource optimized primarily for work that makes progress with available workers, uncontrolled blocking can delay unrelated tasks or exhaust workers needed to make progress.

This lesson belongs to the **Asynchronous Tasks** chapter of the **Java 27 and Related Knowledge** module. It uses officially supported Java APIs, including `Executor`, `ExecutorService`, `Executors`, `ThreadPoolExecutor`, `ForkJoinPool`, `CompletableFuture`, and **virtual threads**. It does not rely on preview features or internal APIs to solve this problem.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **CPU-bound**, **blocking I/O-bound**, and **truly asynchronous / non-blocking-caller** workloads.
2. Explain the roles of `Executor`, `ExecutorService`, `ForkJoinPool`, and the common pool.
3. Know when `CompletableFuture` uses the default executor and when to pass an explicit executor.
4. Avoid calling `join()`/`get()` or unnecessary blocking APIs inside common-pool workers.
5. Choose fixed pools for CPU work, virtual-thread-per-task executors for suitable high-volume blocking tasks, and bounded thread pools when backpressure is needed.
6. Build `CompletableFuture` pipelines with `thenApply`, `thenCompose`, `thenCombine`, and appropriate `Async` variants.
7. Distinguish future timeout/completion/cancellation from **actually stopping** running work.
8. Design executor lifecycles, resource bounds, error handling, and system observability.
9. Apply these rules through self-contained Java examples and practice exercises.

## 2. Asynchronous does not mean parallel or non-blocking

Three concepts must be separated:

| Concept | Question | Example |
|---|---|---|
| **Asynchronous** | Must the caller wait for completion immediately at the call site? | `CompletableFuture.supplyAsync(...)` returns a future before work finishes |
| **Parallel** | Can multiple tasks execute simultaneously? | CPU tasks running across multiple cores |
| **Non-blocking** | Must the execution path hold a thread blocked while waiting for progress? | Async I/O APIs do not require keeping a thread waiting for data |

A `CompletableFuture` can be asynchronous to the caller while the task inside **blocks a worker thread**:

```java
CompletableFuture<String> future = CompletableFuture.supplyAsync(() -> {
    try {
        Thread.sleep(100); // Blocks the thread executing the task for this interval.
        return "done";
    } catch (InterruptedException exception) {
        Thread.currentThread().interrupt();
        throw new java.util.concurrent.CompletionException(exception);
    }
});
```

The `supplyAsync` call normally returns right away; yet `Thread.sleep` remains a blocking operation inside the lambda. Without an explicit executor, this task usually uses the common pool per `CompletableFuture` policy.

With virtual threads, many blocking operations support yielding the carrier thread, so waiting cost differs from platform threads. Still, **blocking APIs still wait** and do not inherently guarantee completion times or external resource availability.

## 3. Three common workload types

### 3.1. CPU-bound

Tasks spending most of their time computing: encryption, hashing, image analysis, heavy rule evaluation, or numerical algorithms over large datasets.

Characteristics:

- Effective concurrency is typically bounded by core count and CPU budget.
- Creating too many threads can increase context switching, contention, and reduce throughput.
- An executor with a reasonably bounded worker count is usually a good starting point.

Example:

```java
static long sumSquares(int start, int end) {
    long result = 0;
    for (int value = start; value < end; value++) {
        result += (long) value * value;
    }
    return result;
}
```

### 3.2. Blocking I/O-bound

Tasks spending substantial time **waiting** for results from a database, network, file, or external source.

Example:

```java
static String simulatedRemoteCall(String id) {
    try {
        Thread.sleep(100); // Simulates I/O wait, not real HTTP.
        return "data-" + id;
    } catch (InterruptedException exception) {
        Thread.currentThread().interrupt();
        throw new java.util.concurrent.CompletionException(exception);
    }
}
```

This workload does not continuously consume CPU, but when run on a small pool of **platform workers**, waiting still occupies workers.

### 3.3. I/O with truly asynchronous APIs

Some APIs return a future or accept a callback without requiring you to wrap a blocking call in `supplyAsync`. For example, `java.net.http.HttpClient.sendAsync`:

```java
// Illustrative idea; requires creating a real HttpClient/HttpRequest to run.
// CompletableFuture<HttpResponse<String>> response =
//         httpClient.sendAsync(request, BodyHandlers.ofString());
```

If a library already offers an appropriate async API, there is no need to allocate another thread solely to call `get()` on that API's own future. Usually it is better to **compose stages via callbacks/future composition** and designate an executor explicitly for heavy CPU processing steps.

## 4. Executor, ExecutorService, and ThreadFactory

### 4.1. Executor

`Executor` has only one core method:

```java
void execute(Runnable command);
```

This is a contract for submitting work to an execution mechanism; it does not mandate running on a different thread. An executor may run immediately on the caller thread, spawn a new thread, or use a worker pool.

### 4.2. ExecutorService

`ExecutorService` extends task and lifecycle management capabilities:

- `submit(Callable<T>)` returns `Future<T>`.
- `submit(Runnable)` returns a future representing completion.
- `shutdown()` stops accepting new tasks while allowing already-submitted tasks to continue per contract.
- `shutdownNow()` attempts to stop running tasks and returns the list of tasks that had not started.
- `awaitTermination(...)` supports waiting for executor termination up to a time limit.
- `close()` is supported by `ExecutorService` in current Java; use `try-with-resources` when you want to wait for tasks to complete and release the pool.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService executor = Executors.newSingleThreadExecutor()) {
    Future<Integer> result = executor.submit(() -> 40 + 2);
    System.out.println(result.get()); // 42
}
```

This snippet is syntactically complete when placed in a method declaring or catching the checked exceptions of `Future.get()`. `get()` **blocks the calling thread** until a result or exception is available.

### 4.3. ThreadFactory

`ThreadFactory` controls how threads are created for certain executors, such as assigning observable names or custom policies. It **does not** limit the number of queued tasks or automatically make an executor thread-safe in a new way.

For virtual threads, Java provides a purpose-built executor, so building a custom `ThreadFactory` solely for lifecycle management is rarely necessary.

## 5. ForkJoinPool and work stealing

`ForkJoinPool` is designed to execute work that can be split (*fork*) and then aggregated (*join*). Workers can perform **work stealing**: an idle worker takes eligible work from another worker's queue to maximize throughput.

Typical well-suited scenarios:

- Divide-and-conquer algorithms with many CPU computation branches.
- Many small independent tasks that can be processed in parallel.
- Computational steps free from uncontrolled slow I/O waits.

A fork/join task using `RecursiveTask<T>` can look like:

```java
import java.util.concurrent.RecursiveTask;

final class SumTask extends RecursiveTask<Long> {
    private static final int THRESHOLD = 1_000;

    private final int from;
    private final int to;

    SumTask(int from, int to) {
        this.from = from;
        this.to = to;
    }

    @Override
    protected Long compute() {
        if (to - from <= THRESHOLD) {
            long result = 0;
            for (int i = from; i < to; i++) {
                result += i;
            }
            return result;
        }

        int middle = (from + to) / 2;
        SumTask left = new SumTask(from, middle);
        SumTask right = new SumTask(middle, to);

        left.fork();
        long rightResult = right.compute();
        return left.join() + rightResult;
    }
}
```

The `left.join()` call here belongs to the fork/join coordination model **directly tied to the forked task**. Do not equate it with placing `future.join()` to wait on arbitrary I/O inside the common pool.

## 6. What is the common pool and why use caution?

`ForkJoinPool.commonPool()` is a JVM-wide shared pool for tasks selecting its default execution mechanism. Different libraries and application code may share this same resource.

```java
import java.util.concurrent.ForkJoinPool;

ForkJoinPool common = ForkJoinPool.commonPool();

System.out.println(common.getParallelism());
```

`getParallelism()` reports the configured target parallelism, **not a guarantee that exactly that many tasks run at every instant**. The value can be influenced by environment configuration and system properties; do not hardcode assumptions like "the common pool always has N cores - 1 workers."

### 6.1. APIs commonly associated with the common pool

- `CompletableFuture.runAsync(runnable)` and `supplyAsync(supplier)` **without an Executor** typically use `ForkJoinPool.commonPool()`.
- `Async` variants of `CompletableFuture` without an executor typically use the stage's **default asynchronous execution facility**; for a standard `CompletableFuture`, this is normally the common pool under typical conditions.
- `parallelStream()` and `stream.parallel()` typically use the fork/join mechanism, commonly the common pool when invoked from ordinary threads.

**Technical exception to know:** per the `CompletableFuture` specification, async methods without an executor use the common pool **unless** the common pool does not support parallelism of at least 2, in which case a new thread may be created per task. Therefore, do not assume every machine and configuration uses the same worker count or thread names.

### 6.2. The common pool does not belong to a single request

If request A uses the common pool for image processing, request B also uses the common pool for transformations, and library C runs a parallel stream, those tasks contend for the same pool.

When many long-blocking tasks occupy workers, other tasks can wait unpredictably long. The concern is **resource isolation and system-wide progress**, not just the outcome of a single method.

### 6.3. Do not shut down the common pool to "clean up"

Never call `ForkJoinPool.commonPool().shutdown()` as a way of managing lifecycle like an application-created pool. The common pool is a shared runtime-managed resource; `shutdown()`/`shutdownNow()` on the common pool has no stopping effect the way it does on private pools.

If lifecycle control is needed, **create a dedicated executor** and close it at a boundary with clear ownership.

## 7. Why does blocking the common pool degrade throughput?

Suppose the common pool has a finite number of workers and each worker executes:

```java
CompletableFuture<String> result = CompletableFuture.supplyAsync(() -> {
    return blockingServiceCall(); // An actual blocking call.
});
```

Here `blockingServiceCall()` is an illustrative method name, not a standard API. If the task waits seconds on the network, the worker remains occupied while waiting. When many such tasks arrive, even lightweight CPU tasks can be forced to queue.

A simple diagram:

```text
ForkJoinPool.commonPool
  worker-1 -> [waiting on database...........]
  worker-2 -> [waiting on HTTP...............]
  worker-3 -> [waiting on Future.get().......]
  worker-4 -> [waiting on file/lock..........]
  queue    -> [CPU stage] [callback] [other task] ...
```

The issue is not that **every blocking operation causes a deadlock**, but that **introducing uncontrolled waiting into a resource shared across unrelated tasks** raises the risk of starvation, tail latency spikes, and cross-component coupling.

### 7.1. ForkJoinPool provides managed blocking support

`ForkJoinPool.ManagedBlocker` and `ForkJoinPool.managedBlock(...)` are supported APIs enabling the pool to recognize certain blocking operations and compensate with additional workers when needed.

However:

- Not every I/O operation or arbitrary `Future.get()` can be cleanly wrapped as managed blocking.
- Worker compensation has resource limits and does not guarantee freedom from starvation.
- For systems with many independent blocking calls, choosing a suitable executor from the start is usually simpler to reason about and operate.

Consequently, **ManagedBlocker is a conditional low-level tool**, not a general remedy for dumping all I/O tasks into the common pool.

## 8. Rules for choosing an executor by workload

| Work type | Starting choice | What to control |
|---|---|---|
| Independent, moderate-to-long CPU computation | `Executors.newFixedThreadPool(...)` | Worker count near CPU budget, queue depth |
| Divide-and-conquer algorithms | Dedicated `ForkJoinPool` or proper fork/join design | Parallelism, task granularity, avoid long blocking |
| Many independent blocking I/O calls | `Executors.newVirtualThreadPerTaskExecutor()` | Concurrent connections/requests, timeouts |
| Blocking I/O with bounded platform threads | Custom `ThreadPoolExecutor`, bounded queue | Backpressure, rejection policy, task cancellation |
| Work that must execute strictly sequentially | `Executors.newSingleThreadExecutor()` | Blocking tasks, lifecycle, deadlock if self-awaiting |
| Time-scheduled tasks | `ScheduledThreadPoolExecutor` / `newScheduledThreadPool` | Avoid blocking scheduler long, retry policy |
| I/O with truly async APIs | Async APIs and future composition | Callbacks, timeouts, error handling, CPU-heavy stages |
| Small CPU-bound steps not needing isolation | Intentional use of common pool possible | Impact on the rest of the JVM |

There is no single pool-size formula for every application. With only a few cores and dense CPU work, hundreds of platform workers generally will not run faster. For high-latency I/O, useful concurrency can exceed core count, yet still needs bounding by real external resources.

### 8.1. Choose based on resource ownership

A library module should not arbitrarily spawn dozens of pools and leave them alive forever. For APIs doing substantial work, consider **accepting an `Executor` or `ExecutorService` from the caller**:

```java
final class TaskService {
    private final java.util.concurrent.Executor executor;

    TaskService(java.util.concurrent.Executor executor) {
        this.executor = java.util.Objects.requireNonNull(executor);
    }

    java.util.concurrent.CompletableFuture<String> runTask() {
        return java.util.concurrent.CompletableFuture.supplyAsync(
                () -> "result",
                executor
        );
    }
}
```

This lets the application owner decide bounds, lifecycle, monitoring, and test environments. When accepting only `Executor`, this class **does not own permission to shut down** a potentially shared executor.

## 9. Fixed thread pool for CPU: pros and cons

`Executors.newFixedThreadPool(n)` creates an executor with a fixed or maximum number of platform workers per contract, reusing them across tasks.

```java
int cpuWorkers = Math.max(1,
        Runtime.getRuntime().availableProcessors() - 1);

try (var cpuExecutor =
        java.util.concurrent.Executors.newFixedThreadPool(cpuWorkers)) {

    var task = java.util.concurrent.CompletableFuture.supplyAsync(
            () -> 2 * 21,
            cpuExecutor
    );

    System.out.println(task.join()); // 42
}
```

`availableProcessors() - 1` here is an **illustrative heuristic**, not a hard rule: container environments, CPU quotas, reserving cores for other work, and workload characteristics may call for a different size.

### 9.1. Warning: fixed thread pools have an unbounded queue

`Executors.newFixedThreadPool` uses a queue without a bounded capacity directly configurable via that factory. If producers submit tasks faster than workers process them, the queue can grow and consume excessive memory.

When protection against request spikes is required, use:

- `ThreadPoolExecutor` configured with a bounded queue.
- A `Semaphore` or pre-submission backpressure layer.
- A controlled rejection mechanism that notifies callers.

**Limiting worker count does not by itself limit queued tasks.**

## 10. Virtual thread per task for blocking I/O

Since Java 21, virtual threads are a stable feature. `Executors.newVirtualThreadPerTaskExecutor()` creates a new virtual thread for each submitted task rather than reusing a small pool of platform workers for all work.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService io =
        Executors.newVirtualThreadPerTaskExecutor()) {

    Future<String> first = io.submit(() -> simulatedRemoteCall("A"));
    Future<String> second = io.submit(() -> simulatedRemoteCall("B"));

    System.out.println(first.get());
    System.out.println(second.get());
}
```

This snippet uses `simulatedRemoteCall` defined in section 3 and must be placed alongside that helper; `get()` sits at the coordination point on the caller thread.

### 10.1. Why does this suit many blocking tasks?

Virtual threads have lower creation and idle waiting overhead than platform threads in many cases. For JDK-supported blocking operations, a virtual thread can yield its carrier thread so the carrier serves other virtual threads.

This helps when you want readable sequential code (e.g., `httpClient.send(...)` or blocking JDBC) while handling many independent I/O-waiting operations.

### 10.2. Do not pool virtual threads like platform threads

The model of a virtual-thread-per-task executor is **one virtual thread per task**. Do not try to maintain a small fixed pool of virtual threads for reuse as you would with platform workers.

**Bounding concurrency at the protected resource**, such as database connections, in-flight HTTP requests, or partner rate limits, is usually the right approach.

### 10.3. Virtual threads do not make CPU computation faster

If 10,000 virtual threads all run continuous CPU computation, core count remains finite. Virtual threads help **many waiting tasks** scale better; they do not manufacture extra CPU capacity.

Likewise, do not assume every native or library blocking call behaves identically. Effectiveness depends on APIs and JDK behavior; **do not treat old pinning limitations from earlier releases as immutable rules in Java 27**.

## 11. Limiting I/O concurrency with Semaphore

A virtual-thread-per-task executor does not itself cap requests sent to an external service. Sending too many concurrently can trigger errors, rate limits, or connection exhaustion.

`Semaphore` lets you bound **how many tasks enter a finite-resource region**:

```java
import java.util.concurrent.Semaphore;

Semaphore permits = new Semaphore(8);

static String withPermit(Semaphore permits, String id) {
    boolean acquired = false;

    try {
        permits.acquire();
        acquired = true;
        return simulatedRemoteCall(id);
    } catch (InterruptedException exception) {
        Thread.currentThread().interrupt();
        throw new java.util.concurrent.CompletionException(exception);
    } finally {
        if (acquired) {
            permits.release();
        }
    }
}
```

These are illustrative snippets placed inside an appropriate class. `Semaphore(8)` allows at most 8 tasks to hold permits simultaneously; **it is not an 8 requests/second rate limiter**.

### 11.1. Avoid leaking permits on errors

If a permit was acquired and the task throws an exception, `finally` must release it. If `acquire` is interrupted before succeeding, never call `release` on an unacquired permit. The `acquired` flag in the example separates these two cases.

### 11.2. Queues waiting ahead of a semaphore can still grow

A semaphore limits the active I/O region, yet creating unbounded futures or virtual threads waiting on permits still consumes memory and scheduling resources. Under unbounded request arrival, add backpressure or admission limits upstream.

## 12. Where does CompletableFuture run without an Executor?

Example:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> future =
        CompletableFuture.supplyAsync(() -> "hello");
```

With a standard `CompletableFuture` and typical common pool settings, the supplier is scheduled on the common pool.

If a task may perform **long blocking**, specify an executor:

```java
CompletableFuture<String> future =
        CompletableFuture.supplyAsync(
                () -> simulatedRemoteCall("customer"),
                ioExecutor
        );
```

Here `ioExecutor` is a clearly owned `Executor` suited for blocking I/O. This is an illustrative snippet; the executor must be declared, managed, and closed in real usage.

### 12.1. Individual stages can use different executors

Methods to distinguish:

| Method | Has `Async` suffix? | Default thread behavior for executing action |
|---|---|---|
| `thenApply(fn)` | No | May run on the thread completing the prior stage or another participating thread |
| `thenApplyAsync(fn)` | Yes | Uses the stage's default async execution facility |
| `thenApplyAsync(fn, executor)` | Yes | Uses the supplied executor |
| `thenCompose(fn)` | No | Applies composition without requesting an executor hop |
| `thenComposeAsync(fn, executor)` | Yes | Runs the future-creating function via the supplied executor |
| `whenComplete(action)` | No | Callback may run on the completing thread |
| `whenCompleteAsync(action, executor)` | Yes | Runs callback via the supplied executor |

**Do not rely on thread names observed in a single run** to infer an invariant scheduling rule. For non-async dependent methods, `CompletableFuture` allows actions to execute on the thread completing the current future or another thread participating in completion.

### 12.2. An executor on the first stage does not automatically apply to all stages

Example:

```java
CompletableFuture<String> future =
        CompletableFuture.supplyAsync(
                () -> simulatedRemoteCall("A"),
                ioExecutor
        ).thenApplyAsync(
                value -> value.toUpperCase()
        );
```

On a standard `CompletableFuture`, `thenApplyAsync(...)` without an executor argument uses the stage's **default async executor**, usually the common pool — **it does not automatically inherit `ioExecutor`** from the supplier.

If the transformation step is CPU-intensive and needs resource isolation:

```java
CompletableFuture<String> future =
        CompletableFuture.supplyAsync(
                () -> simulatedRemoteCall("A"),
                ioExecutor
        ).thenApplyAsync(
                String::toUpperCase,
                cpuExecutor
        );
```

If the transformation is trivial, non-async `thenApply` can avoid executor-switching overhead; just recognize it may execute on the I/O-completing thread.

## 13. Avoid blocking inside CompletableFuture callbacks

A frequent anti-pattern:

```java
// AVOID: may block the worker executing the callback.
// CompletableFuture<String> result = CompletableFuture
//         .supplyAsync(() -> blockingCallA())
//         .thenApply(a -> {
//             return otherFuture.get(); // Blocking wait directly inside callback.
//         });
```

If a common-pool worker waits on a future whose producing task also needs the common pool, resources can be exhausted, throughput can drop, or a progress-blocking dependency cycle can form.

### 13.1. thenCompose instead of a future nested in a future

When a step already returns `CompletionStage<R>`, use `thenCompose` to chain it:

```java
CompletableFuture<String> result = CompletableFuture
        .supplyAsync(() -> "customer-42", ioExecutor)
        .thenCompose(customerId ->
                CompletableFuture.supplyAsync(
                        () -> simulatedRemoteCall(customerId),
                        ioExecutor
                )
        );
```

`thenCompose` produces a stage representing completion of the inner stage without requiring `join()` inside callbacks to "unwrap" the future.

By contrast, `thenApply` with a future-returning function produces a nested type:

```java
CompletableFuture<CompletableFuture<String>> nested =
        CompletableFuture.supplyAsync(
                () -> "customer-42",
                ioExecutor
        ).thenApply(id ->
                CompletableFuture.supplyAsync(
                        () -> simulatedRemoteCall(id),
                        ioExecutor
                )
        );
```

When the goal is the final `String` result, `thenCompose` is usually appropriate.

### 13.2. thenCombine for two independent results

`thenCombine` runs its combining function once **both stages complete normally**:

```java
CompletableFuture<String> left =
        CompletableFuture.supplyAsync(
                () -> simulatedRemoteCall("left"),
                ioExecutor
        );

CompletableFuture<String> right =
        CompletableFuture.supplyAsync(
                () -> simulatedRemoteCall("right"),
                ioExecutor
        );

CompletableFuture<String> combined =
        left.thenCombine(right, (a, b) -> a + "|" + b);
```

The combining function does not block waiting on each future: the framework runs it once both results exist. If combining is CPU-heavy, use `thenCombineAsync(right, fn, cpuExecutor)`.

## 14. Complete example: separate executors for I/O and CPU

Create `ExecutorChoiceDemo.java`. The program uses virtual threads to simulate blocking calls, then uses a dedicated CPU executor for a compute stage. `join()` is called only at the **main boundary** after building the graph, not inside suppliers or callbacks occupying workers.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ExecutorChoiceDemo {

    static String loadRemote(String id) {
        try {
            Thread.sleep(80); // Simulates blocking I/O.
            return "product-" + id;
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            throw new CompletionException(exception);
        }
    }

    static long computeScore(String text) {
        long score = 0;
        for (int i = 0; i < text.length(); i++) {
            score += text.charAt(i);
        }
        return score;
    }

    public static void main(String[] args) {
        int cpuThreads = Math.max(
                1,
                Runtime.getRuntime().availableProcessors() - 1
        );

        try (ExecutorService io =
                     Executors.newVirtualThreadPerTaskExecutor();
             ExecutorService cpu =
                     Executors.newFixedThreadPool(cpuThreads)) {

            CompletableFuture<String> a =
                    CompletableFuture.supplyAsync(
                            () -> loadRemote("A"), io
                    );

            CompletableFuture<String> b =
                    CompletableFuture.supplyAsync(
                            () -> loadRemote("B"), io
                    );

            CompletableFuture<Long> score =
                    a.thenCombineAsync(
                            b,
                            (first, second) ->
                                    computeScore(first + second),
                            cpu
                    );

            System.out.println("Score: " + score.join());
        }
    }
}
```

Compile and run with a JDK having official virtual threads (Java 21 or later):

```bash
javac ExecutorChoiceDemo.java
java ExecutorChoiceDemo
```

Deterministic output from string contents:

```text
Score: 1759
```

The value is the sum of UTF-16 code units of `"product-Aproduct-B"`. Execution order of `loadRemote("A")` and `loadRemote("B")` **is not guaranteed**, but `a.thenCombineAsync(b, ...)` preserves argument positions, making the result predictable.

> **Design note:** `computeScore` in this example is tiny for ease of verification. For such trivial math, dedicating a separate CPU executor might not be optimal; the purpose is to illustrate **stage routing**. In practice, offload to a CPU pool only when work is substantial or load isolation is required.

### 14.1. Why does this program avoid clogging the common pool?

- Both blocking suppliers run on `io`, not on the default common pool.
- The combining stage is explicitly placed on `cpu`.
- `main` is where `join()` waits for the final result.
- Both executors have clear ownership and are closed when exiting `try-with-resources`.

Do not misread this as "every `CompletableFuture` call inside the same method automatically avoids the common pool." Adding a `thenApplyAsync(fn)` without an executor still falls back to the default rule.

## 15. Complete example: virtual threads and a limit of 3 concurrent I/O calls

Create `BoundedIoDemo.java`. The program schedules multiple tasks on virtual threads while using a semaphore to ensure at most three tasks enter the simulated I/O section concurrently.

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.stream.IntStream;

public class BoundedIoDemo {

    static String callService(Semaphore permits, int jobId) {
        boolean acquired = false;

        try {
            permits.acquire();
            acquired = true;

            Thread.sleep(50); // Simulates blocking task.
            return "OK-" + jobId;
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            throw new CompletionException(exception);
        } finally {
            if (acquired) {
                permits.release();
            }
        }
    }

    public static void main(String[] args) {
        Semaphore permits = new Semaphore(3);

        try (ExecutorService io =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            List<CompletableFuture<String>> tasks =
                    IntStream.rangeClosed(1, 8)
                            .mapToObj(jobId ->
                                    CompletableFuture.supplyAsync(
                                            () -> callService(permits, jobId),
                                            io
                                    )
                            )
                            .toList();

            CompletableFuture<?>[] all =
                    tasks.toArray(new CompletableFuture<?>[0]);

            // Wait on the caller thread, not blocking the common pool.
            CompletableFuture.allOf(all).join();

            List<String> results =
                    tasks.stream()
                            .map(CompletableFuture::join)
                            .toList();

            System.out.println(results);
        }
    }
}
```

Run:

```bash
javac BoundedIoDemo.java
java BoundedIoDemo
```

Output:

```text
[OK-1, OK-2, OK-3, OK-4, OK-5, OK-6, OK-7, OK-8]
```

Tasks may complete **out of submission order**, yet iterating `tasks` in original order produces a stable ordered list. `Semaphore(3)` limits how many tasks hold permits concurrently; it does not cap how many futures were created.

### 15.1. allOf does not spawn extra threads to wait on each result

`CompletableFuture.allOf(...)` returns a future completing once all input futures complete. It does not require a worker running `join()` per element. In the example, `allOf(...).join()` is called in `main` when the program needs the final results.

`allOf` does not construct a typed list of results; thus, once all tasks are known to have completed normally, the program reads results from the original future list.

If any future terminates abnormally, `allOf` terminates abnormally per contract; code must define an error-aggregation policy and handle still-running tasks rather than assuming every task succeeded.

## 16. Starvation and deadlock from tasks awaiting the same executor

A dangerous scenario occurs when a **single-thread executor** runs task A, which waits on task B scheduled onto that very same executor.

```java
// DO NOT RUN: example may hang indefinitely.
//
// ExecutorService one = Executors.newSingleThreadExecutor();
//
// CompletableFuture<String> outer = CompletableFuture.supplyAsync(() -> {
//     CompletableFuture<String> inner =
//             CompletableFuture.supplyAsync(() -> "done", one);
//     return inner.join(); // Task A holds the worker, waiting for task B.
// }, one);
//
// outer.join(); // Task B has no worker available to start.
```

Sequence of events:

1. The single worker starts task A.
2. A submits task B to the same executor.
3. A calls `inner.join()` and waits.
4. B sits in the queue with no other worker available to run it.
5. A will not yield the worker until B finishes, and B cannot start: **thread-starvation deadlock**.

This bug is not unique to the common pool. It shows that any bounded executor can lose progress when a task **waits on work that depends on the very resource it is currently holding**.

### 16.1. Fix via composition

```java
CompletableFuture<String> result =
        CompletableFuture.supplyAsync(
                () -> "start",
                one
        ).thenCompose(text ->
                CompletableFuture.supplyAsync(
                        () -> text + "-done",
                        one
                )
        );
```

In the fixed version, the first stage does not block a worker waiting on the second stage; it only creates and links futures. `one` is an executor created in an appropriate caller context; await `result.join()` from a caller outside that executor, not inside one of `one`'s workers.

**If there is a logical dependency cycle among futures**, merely replacing `join` with `thenCompose` may not fix it; you still need to analyze and eliminate dependency cycles.

## 17. Bounded ThreadPoolExecutor and backpressure

When using platform threads for I/O or explicitly bounding workers and queue size, configure `ThreadPoolExecutor`:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

try (ExecutorService limited = new ThreadPoolExecutor(
        4,
        4,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.CallerRunsPolicy()
)) {
    // Submit caller work here.
}
```

Example configuration:

- 4 platform worker threads.
- Queue holds at most 100 waiting tasks.
- When the queue is full and workers are saturated, `CallerRunsPolicy` can **run the task on the submitting thread** to slow the producer.

### 17.1. CallerRunsPolicy is a choice with trade-offs

Advantage: under overload, the caller may end up running the task itself, slowing submission rate.

Risks:

- If the caller is an event loop or latency-sensitive request thread, forcing it to run blocking tasks can stall the caller itself.
- Once the executor has shut down, this policy behaves differently; do not rely on it to guarantee every task executes in all states.
- It does not provide deadlines, retries, isolation, or external service protection on its own.

Depending on your contract, you can use `AbortPolicy` to reject with `RejectedExecutionException` and return an overload signal to the ingress layer.

### 17.2. Queue bounds and I/O bounds are two separate concerns

A thread pool may bound **worker count**, yet each task could open multiple sub-connections if it fans out further. Conversely, a semaphore can bound connections while too many tasks wait for permits. Large systems may require both or an explicit admission-control layer.

## 18. CompletableFuture: handling exceptions at the right layer

Async tasks can fail due to timeouts, HTTP errors, database errors, parse errors, or logic bugs.

Common methods:

| Method | When it runs | Result |
|---|---|---|
| `exceptionally(fn)` | When prior stage completes abnormally | Can return a fallback value |
| `handle((value, error) -> ...)` | When prior stage completes (success or error) | Can transform result or recover from error |
| `whenComplete((value, error) -> ...)` | When prior stage completes | For observation/side effects; preserves original outcome if callback succeeds |
| `thenApply(fn)` | When prior stage completes normally | Transforms value |
| `thenCompose(fn)` | When prior stage completes normally | Chains another stage |

Fallback example:

```java
CompletableFuture<String> result =
        CompletableFuture.supplyAsync(
                () -> simulatedRemoteCall("A"),
                ioExecutor
        ).exceptionally(error -> "fallback");
```

`exceptionally` is not invoked if the task succeeds. Returning `"fallback"` is a business decision; **never mask all errors with a fake value** if callers need to know the result is unreliable.

### 18.1. join and get report errors differently

- `CompletableFuture.join()` waits and may throw an unchecked `CompletionException`.
- `CompletableFuture.get()` waits and may throw `InterruptedException` and `ExecutionException`; it also has timeout overloads.

**Both can block the caller.** The fact that `join` requires no checked-exception declaration does not make it non-blocking.

Place `join` at deliberate waiting boundaries (such as `main` or an integration boundary) rather than inside callbacks holding workers on a bounded executor.

### 18.2. whenComplete is not a retry mechanism

`whenComplete` is an observation stage suited for logging/metrics; it does not rerun a failed task. If retry is needed, explicitly design retry count, delay, idempotency, and error-classification policies.

## 19. Future timeouts do not guarantee stopping the underlying task

`CompletableFuture` offers:

- `orTimeout(timeout, unit)`: completes the future abnormally with `TimeoutException` if not done in time.
- `completeOnTimeout(value, timeout, unit)`: completes the future with a fallback value if not done in time.

Example:

```java
CompletableFuture<String> future =
        CompletableFuture.supplyAsync(
                () -> simulatedRemoteCall("slow"),
                ioExecutor
        ).orTimeout(200, java.util.concurrent.TimeUnit.MILLISECONDS);
```

**Crucial point:** a `CompletableFuture` timeout completes the future early, yet **does not guarantee blocking or cancelling the underlying task**. If the original task is waiting on the network, it may continue running and even produce side effects after the caller receives a timeout.

### 19.1. Cancellation of CompletableFuture

`CompletableFuture.cancel(true)` is not equivalent to forcibly interrupting the thread running the supplier. Per the `CompletableFuture` contract, the `mayInterruptIfRunning` argument **has no effect controlling interruption** the way some `FutureTask` implementations do. Cancelling is a form of abnormal completion with `CancellationException`.

When real activity cancellation is required:

- Use HTTP/database/client timeouts where supported.
- Use actual cancellation mechanisms supported by the underlying library.
- Build tasks that cooperate with `interrupt` or a stop token if appropriate.
- Track resource lifecycles to close connections or release permits properly.
- Ensure late results are not committed once a request has expired, if the contract requires it.

### 19.2. Multi-layer timeouts

It may be necessary to distinguish:

1. **Connection timeout:** how long establishing a connection may take.
2. **Read/request timeout:** duration allowed for the I/O operation.
3. **Workflow deadline:** the entire multi-step chain must finish before expiration.
4. **Queue timeout:** a task waited too long in an executor queue before starting.

Setting a timeout only on the outer aggregate future does not replace these limits.

## 20. Executor lifecycle and closing resources

### 20.1. Whoever creates an executor usually owns its lifecycle

A service injected with an application-owned `Executor` should not shut it down arbitrarily after a single request completes. One executor may be shared across multiple services.

Example where the application creates its own:

```java
try (var executor =
        java.util.concurrent.Executors.newVirtualThreadPerTaskExecutor()) {

    // Create tasks and await results per contract.
}
```

Upon leaving `try`, `ExecutorService.close()` performs shutdown and waits for tasks per contract. If a task hangs indefinitely due to I/O without timeouts, **closing can also block indefinitely**. Set time limits and shutdown plans accordingly.

### 20.2. shutdown vs. shutdownNow

`shutdown()` stops accepting new tasks while allowing already-submitted tasks to finish.

`shutdownNow()` attempts to stop running tasks (typically via interruption) and returns queued unstarted tasks, though it cannot guarantee running tasks stop if they do not cooperate.

### 20.3. awaitTermination

`awaitTermination(duration, unit)` waits up to the specified time to confirm pool termination; it does not initiate shutdown itself. For bounded shutdowns, typically call `shutdown` first, then wait, check status, and escalate per contract.

Never ignore `InterruptedException`: if it cannot be rethrown, restore the interrupt flag via `Thread.currentThread().interrupt()` and ensure proper cleanup.

## 21. Observability and operations

When multiple executors exist, you need visibility into how they behave.

### 21.1. Useful metrics

| Metric | Meaning |
|---|---|
| Active task count | Worker/permit utilization |
| Queued task count | Sign that producers outpace consumers |
| Queue wait time | Delay from submission to execution start |
| Execution time | Task execution duration |
| Completion/error/timeout rate | Pipeline reliability |
| Rejection count | Executor rejections from overload or shutdown |
| In-flight I/O requests | Pressure on external dependencies |
| CPU utilization | Alignment with CPU worker sizing |
| Tail latency (p95/p99) | Worst-case impact on slow requests |

### 21.2. Do not rely solely on thread names

A log showing `ForkJoinPool.commonPool-worker-*` suggests work ran on the common pool, yet thread names can be customized. Trust **executor configuration and API semantics** rather than guessing from thread names.

### 21.3. Tracing across callbacks

Because a pipeline can hop across multiple executors, logging/tracing context stored in `ThreadLocal` does not automatically follow every thread. Virtual threads also maintain their own `ThreadLocal` values; never assume a caller's `ThreadLocal` appears in every async task.

Where frameworks support context propagation, use their standard mechanisms or pass context explicitly while ensuring no data leaks across requests.

## 22. Parallel streams and avoiding blocking I/O

`parallelStream()` is convenient for independent element transformations:

```java
int total = java.util.stream.IntStream.range(0, 1_000)
        .parallel()
        .map(n -> n * n)
        .sum();
```

This fits parallelizable computations without shared side effects and with enough work to amortize overhead.

Pattern to reconsider:

```java
// AVOID automatically using for heavy blocking I/O:
// List<Result> results = urls.parallelStream()
//         .map(url -> blockingHttpCall(url))
//         .toList();
```

In common calling contexts, parallel streams use the common pool; if every element waits long on the network, the pool can clog and impact other parallel computations.

If the input is independent network requests, consider:

- Truly async HTTP APIs.
- Virtual threads with bounded concurrent requests.
- Dedicated executors with task limits and overload policies.

### 22.1. Parallel does not automatically mean faster

If per-element work is tiny, splitting and merging overhead can exceed any speedup. With ordered pipelines, side effects, or shared mutable updates, parallelization can make code both harder to get right and slower.

## 23. Avoid heavy callbacks on I/O completion threads

With non-async `thenApply`, the function may run on the thread completing the prior stage. If the prior stage was an I/O task, that function can tie up the completion thread with long CPU work:

```java
CompletableFuture<Report> report = fetchAsync()
        .thenApply(data -> expensiveCpuTransform(data));
```

This is **conceptual code**, where `fetchAsync` and `expensiveCpuTransform` are application-defined methods.

When CPU work must be isolated:

```java
CompletableFuture<Report> report = fetchAsync()
        .thenApplyAsync(
                data -> expensiveCpuTransform(data),
                cpuExecutor
        );
```

This clarifies intent: the data source completes when ready, while CPU processing runs on dedicated resources. Still, if the transformation is cheap, pool-switching overhead may not pay off. Decide based on workload and isolation goals.

## 24. Checklist for reviewing asynchronous code

### 24.1. Executor selection

- Is the task mainly CPU-bound or waiting on I/O?
- Is `CompletableFuture.supplyAsync` called without an executor for blocking work?
- Are `thenApplyAsync`, `thenComposeAsync`, or `whenCompleteAsync` missing an executor on critical stages?
- Does every custom executor have clear ownership and lifecycle?
- Are worker counts, queues, and in-flight connections appropriately bounded?
- Have you avoided shutting down the common pool and creating unnecessary short-lived pools?

### 24.2. Progress

- Are there `join()`/`get()` calls inside callbacks or tasks on a bounded executor?
- Does task A wait on task B submitted to the same pool while A holds the sole worker or all workers are busy waiting?
- Are there dependency cycles or mutual waits across futures?
- Are timeouts placed at the right I/O and workflow layers?
- Is there an actual interruption/cancellation path?

### 24.3. Data and operations

- Do lambdas mutate non-thread-safe shared state?
- Can side effects still execute after a timeout or cancellation?
- Are external dependencies bounded via semaphores or connection pools?
- If a task is rejected, does the calling layer return a clear overload response?
- Are there metrics for queue wait, task duration, saturation, timeouts, and errors?
- Does the program close owned executors on shutdown?

## 25. Common mistakes

| Misconception | Risk | Fix |
|---|---|---|
| Every `supplyAsync` is non-blocking | Lambda may wait on I/O and occupy workers | Pass a suitable executor or use true async I/O |
| Common pool is private to the application | Contention with libraries and other tasks | Isolate critical workloads |
| `thenApplyAsync` inherits the first stage's executor | May revert to default async facility | Pass executor explicitly on controlled stages |
| `thenApply` always runs on the calling thread | May run on the stage-completing thread | Do not rely on thread identity |
| Calling `get()` in async callbacks is fine | Can starve pools and deadlock | Use `thenCompose`/`thenCombine` |
| Creating a fixed pool bounds the queue | Fixed-pool factory uses an unbounded queue | Bounded queue / backpressure |
| Virtual threads increase CPU capacity | CPU remains bounded by core count | Use for blocking I/O; limit resources |
| Having a semaphore eliminates overload | Tasks waiting on permits can still pile up | Admission control and queue limits |
| `CompletableFuture.cancel(true)` always interrupts supplier | Argument does not control interrupt in CF | Cooperative cancellation / real API timeouts |
| `orTimeout` stops HTTP/database requests | Only completes the future on deadline | Timeouts/cancellation at client and source |
| `allOf` returns `List<T>` directly | Returns `CompletableFuture<Void>` | Gather results from original futures |
| `CallerRunsPolicy` has no side effects | Caller thread can get blocked by tasks | Choose overload policy matching latency needs |
| `ForkJoinPool.ManagedBlocker` solves all blocking | Supports only specific blocking mechanisms | Proper executors and I/O limits |
| Virtual threads eliminate the need for timeouts | Blocking tasks can still hang | Timeouts and resource budgets |
| `shutdownNow()` guarantees stopping all tasks | Stopping relies on cooperative interruption | Close resources and monitor progress |
| Parallel streams always beat sequential | Overhead, ordering, shared state, and common pool | Benchmark and match workload |

## 26. Practice exercises

### Exercise 1. Classify workloads

Given tasks: hashing 100,000 strings, calling 500 HTTP endpoints, averaging 10 million numbers, waiting on database results, lightweight logging, parsing large JSON. Classify each as CPU-bound, blocking I/O-bound, or mixed, and propose an executor for each.

### Exercise 2. Spot hidden common-pool usage

Write `CompletableFuture.supplyAsync(() -> "A")`, followed by `thenApplyAsync` and `thenApply`. Predict which stage may use the common pool and which may run on the preceding completion thread. Update all critical steps to specify executors explicitly.

### Exercise 3. Fix a future-blocking pipeline

Given two independent async tasks chained sequentially, rewrite a callback calling `join()` on the second future into `thenCombine`. Explain why this avoids blocking a worker merely to wait for data already represented as a future.

### Exercise 4. Deadlock in a single-thread pool

Analyze task A submitting task B to the same `newSingleThreadExecutor` and then calling `B.join()`. Draw the dependency diagram, explain why the system hangs, and rewrite it using `thenCompose`.

### Exercise 5. Virtual threads for blocking I/O

Write an example submitting 20 simulated I/O tasks to `newVirtualThreadPerTaskExecutor`. Use `Semaphore(4)` to limit concurrent I/O execution. Verify that 20 results are returned and no permits leak when exceptions are thrown.

### Exercise 6. ThreadPoolExecutor with backpressure

Create a `ThreadPoolExecutor` with 3 workers and a queue of 10 tasks. Test `AbortPolicy` or `CallerRunsPolicy` when submitting more work than capacity. Describe what happens to the calling thread and how to return overload errors for requests.

### Exercise 7. Timeouts and cancellation

Create a supplier simulating 2 seconds of blocking and call `orTimeout(100, MILLISECONDS)`. Observe how the future finishes. Explain why you cannot conclude the supplier stopped, and propose how to enforce timeouts directly inside I/O.

### Exercise 8. Lifecycle management

Create an executor inside a method, submit a few tasks, and close it with `try-with-resources`. Compare that with a service receiving an `Executor` externally. Who has authority to call `shutdown` in each case?

### Exercise 9. CPU stage after I/O

Build a pipeline reading data via an I/O executor, running heavy computation on a CPU executor, and returning the final result via a future. Compare `thenApply` against `thenApplyAsync(fn, cpuExecutor)`, verifying results without blocking between stages.

### Exercise 10. Real-world system design

An API gateway receives 1,000 requests/second; each request may call two external services and perform a CPU calculation. Sketch an architecture covering executors, in-flight request limits, deadlines, error fallbacks, overload handling, and metrics. Explain why you should neither send everything to the common pool nor create unbounded virtual threads without resource controls.

## 27. Summary

**Choosing an executor based on work characteristics** is crucial for stable asynchronous pipelines:

- **CPU-bound:** size worker counts to the CPU budget; use a fixed pool or suitable fork/join pool while controlling queue growth.
- **Blocking I/O-bound:** use a dedicated executor; in modern Java, virtual-thread-per-task is helpful for many blocking tasks, yet timeouts and external resource bounds remain essential.
- **Truly async I/O:** prefer async APIs and compose futures with `thenCompose`/`thenCombine`, avoiding extra threads solely to wait on results.

**`ForkJoinPool.commonPool()` is a shared resource**. Calls to `supplyAsync` or `thenApplyAsync` without an executor can use it. Putting long-blocking work on the common pool causes worker contention and raises starvation risks. **Do not confuse asynchronous with non-blocking**, do not assume downstream stages inherit the first stage's executor, and do not call `join()`/`get()` in callbacks on bounded pools when composition works.

Finally, **CompletableFuture timeouts or cancellations do not guarantee stopping underlying operations**. Well-operated systems define executor ownership, bounded queues and in-flight resources, error cleanup paths, contention/tail-latency monitoring, and cooperative shutdown policies. The goal is not "avoiding all blocking," but **placing work on the right resources and avoiding blocking where it threatens system progress**.

## References

- [Java SE 27 API — java.util.concurrent.Executor](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executor.html)
- [Java SE 27 API — java.util.concurrent.ExecutorService](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE 27 API — java.util.concurrent.Executors](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html)
- [Java SE 27 API — ForkJoinPool](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ForkJoinPool.html)
- [Java SE 27 API — CompletableFuture](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Java SE 27 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Java SE 27 API — Semaphore](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Semaphore.html)
- [Java SE 27 API — Future](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html)
- [Java SE 27 API — Thread](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html)
- [JEP 444 — Virtual Threads (finalized in Java 21)](https://openjdk.org/jeps/444)
