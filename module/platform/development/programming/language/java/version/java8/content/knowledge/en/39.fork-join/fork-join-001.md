# ForkJoinPool.commonPool and Shared Resources in Java

## 1. The Big Picture: One Shared Pool in the JVM

`ForkJoinPool` belongs to `java.util.concurrent`; it runs `ForkJoinTask` instances using a **work-stealing** mechanism. Starting from Java 8, Java provides `ForkJoinPool.commonPool()`: a **shared pool created and managed by the runtime**, so Fork/Join tasks do not necessarily have to create their own thread pool for every call.

```java
ForkJoinPool shared = ForkJoinPool.commonPool();
ForkJoinPool same = ForkJoinPool.commonPool();

boolean reused = shared == same; // true
```

This is a snippet inside a method with `import java.util.concurrent.ForkJoinPool;`. Two calls within the same JVM return the **same common pool**, without creating two independent executors. This pool is typically used by Fork/Join tasks and several default parallel-processing APIs. Convenience comes with responsibility: **code in one library or module can occupy resources that code in another module is waiting for**.

Three levels must be distinguished:

- **`ForkJoinPool.commonPool()`:** a shared Fork/Join executor **within the JVM**; resources are finite, and workloads from different components can affect one another.
- **`new ForkJoinPool(n)`:** creates a **private** pool whose lifecycle is managed by the application; used when there is a reason to isolate and control the level of parallelism.
- **Other `ExecutorService` implementations** (e.g., `ThreadPoolExecutor`): often a more controllable choice for blocking I/O work with dedicated queues and load policies.

**Do not confuse the common pool with a distributed service.** Two different JVMs or two different pods do not share this executor object. However, within **the same JVM**, libraries using the default pool can create **contention for CPU, workers, queues, and latency**.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Explain why `commonPool` is shared and why its lifecycle is not owned by individual modules.
2. Distinguish Fork/Join, parallel streams, and `CompletableFuture` in scenarios where the common pool **may be used**.
3. Distinguish CPU-bound tasks from **blocking I/O**, and explain why starvation and nested waits occur.
4. Use `RecursiveTask`/`fork`/`join` in a structured way; choose a private pool when isolation is needed.
5. Avoid calling `shutdown` on the common pool, and manage `shutdown` for private pools.
6. Understand `ManagedBlocker`, metrics, common pool configuration, and JDK-version caveats.
7. Write Java 8 examples with deterministic results, independent of core count or worker thread names.

## 2. How Does `ForkJoinPool` Differ from a Regular Queue-Based Thread Pool?

`ForkJoinPool` is well designed for computations that **split into many independent tasks** and then **combine results**. A task can create child tasks; workers pull work from their own queues and **steal** work from other workers when idle, increasing CPU core utilization.

```text
Root task: SUM[1..100)
          |
       split in half
      /             \
 SUM[1..50)      SUM[50..100)
     |               |
 split further  split further
     |               |
 local queues / work-stealing between workers
     \               /
       join results
            |
           SUM
```

`RecursiveTask<V>` is suitable when returning a value, and `RecursiveAction` when a task returns no payload. `ForkJoinPool` is an `ExecutorService`, so it also provides `submit`/`execute`/`invoke` for many kinds of tasks. However, the goal of work-stealing is **work that can be decomposed and combined**; it is not meant to replace every executor in an application.

### 2.1. Proper Fork/Join Thinking

```java
protected Integer compute() {
    if (end - start <= THRESHOLD) {
        return calculateDirectly(start, end);
    }
    int middle = (start + end) / 2;
    SumTask left = new SumTask(start, middle);
    SumTask right = new SumTask(middle, end);

    left.fork();                      // schedule child task
    int rightValue = right.compute(); // compute one branch here
    int leftValue = left.join();      // wait for the forked branch
    return leftValue + rightValue;
}
```

This is a **method snippet**; it requires a `SumTask extends RecursiveTask<Integer>` class, `start`/`end` fields, `THRESHOLD`, and a `calculateDirectly` method defined by the example. The runnable section in Section 14 provides a complete version.

The pattern of **forking one branch, computing the other branch directly, and then joining** usually reduces unnecessary task creation compared to forking both branches in every case. `THRESHOLD` needs to be large enough to avoid task-splitting overhead exceeding the actual computation, yet not so large that only a few tasks run.

### 2.2. Overly Small Tasks Are Not Free

Creating and scheduling each task incurs overhead; when each task only adds a few numbers, fork/join can be **slower** than a sequential `for` loop. Conversely, splitting too little fails to leverage concurrency. Optimize the threshold based on workload and benchmarks rather than imposing a universal optimal number for all CPUs/JDKs.

## 3. `commonPool()`: Created Once and Widely Shared

Signature:

```java
public static ForkJoinPool commonPool()
```

`commonPool()` returns the shared pool object statically constructed by the Java runtime. This is a **Java 8 API and still applies on modern JDKs**.

```java
ForkJoinPool pool = ForkJoinPool.commonPool();
Future<Integer> answer = pool.submit(() -> 6 * 7);

// get() waits for the task to produce a result.
int value = answer.get(); // 42
```

This is a snippet inside a method with `throws Exception` or handling checked exceptions from `Future.get`; it requires importing `ForkJoinPool` and `Future`. `submit` does not require constructing `new ForkJoinPool`, but this task will share workers/queues with other code using the common pool.

### 3.1. Shared Does Not Mean Unlimited

The common pool has a **finite** number of workers, its ability to create compensating threads is subject to runtime limits, and CPU capacity is also finite. If one module submits thousands of long-running tasks, other modules may experience increased wait times even when their logic is completely correct.

Do not interpret `ForkJoinPool.commonPool()` as "there will be a dedicated thread for this request" or "it will never stall because Java spawns infinite workers."

### 3.2. One Common Pool Does Not Own All Threads in the JVM

Not every Java asynchronous API automatically runs on the common pool. `new Thread(...)` creates its own thread; `Executors.newFixedThreadPool(...)` has its own executor; HTTP/DB clients or frameworks may use an event loop or another managed pool.

Even in `CompletableFuture`, overloads taking an `Executor` can route tasks outside the common pool. Therefore, when debugging performance, inspect the **actual submission path** rather than guessing just because the code says "async."

### 3.3. ForkJoin Tasks Do Not Always Run on the Common Pool

`ForkJoinTask.fork()` on a worker currently executing inside a `ForkJoinPool` typically places subtasks into the **current pool**; when invoked from outside a fork/join worker, the forked task may use the common pool. If you **explicitly submit the root task** to a private pool, recursive tasks forked from that pool's workers will participate in that private pool.

Example:

```java
ForkJoinPool dedicated = new ForkJoinPool(2);
try {
    int sum = dedicated.invoke(new RangeSum(1, 11));
    // RangeSum is the RecursiveTask in the Section 14 program.
} finally {
    dedicated.shutdown();
}
```

This helps control where the **ForkJoinTask tree you directly write** executes. Do not assume that an arbitrary `parallelStream()` call inside a custom pool is always bound to that custom pool as a stable public API contract; such behavior may depend on the JDK implementation.

## 4. How a `RecursiveTask` Uses the Common Pool

Abbreviated code for a number-summation problem:

```java
final class RangeSum extends RecursiveTask<Integer> {
    private final int from, toExclusive;

    RangeSum(int from, int toExclusive) {
        this.from = from;
        this.toExclusive = toExclusive;
    }

    @Override
    protected Integer compute() {
        if (toExclusive - from <= 3) {
            int sum = 0;
            for (int i = from; i < toExclusive; i++) sum += i;
            return sum;
        }
        int mid = (from + toExclusive) / 2;
        RangeSum left = new RangeSum(from, mid);
        RangeSum right = new RangeSum(mid, toExclusive);
        left.fork();
        int rightSum = right.compute();
        return left.join() + rightSum;
    }
}
```

This is a **class snippet** requiring `import java.util.concurrent.RecursiveTask;`. It uses a small work split to show the structure; for this simple addition, there is no claim that parallel execution will be faster.

```java
ForkJoinPool pool = ForkJoinPool.commonPool();
int sum = pool.invoke(new RangeSum(1, 11)); // 1+...+10 = 55
```

`invoke` waits for the root task to finish and returns the result. Every `join` in `compute` is used to combine subtask results. With multi-level forked computations, **do not initiate blocking I/O** inside each leaf task without bounded control; see Section 8.

### 4.1. `fork`/`join` Is a Dependency Model

`fork` submits a subtask so it can run concurrently; `join` waits for the subtask to complete and retrieves the result. Never create a dependency cycle where **A waits for B and B waits for A**; no scheduler can turn a logical wait cycle into a valid algorithm.

If a task D exists that nobody `join`s, there is no guarantee it will complete before `main` exits. Completion timing must be expressed via `Future`, `ForkJoinTask`, or explicit dependency relationships.

## 5. `parallelStream()` and the Common Pool

Parallel stream operations in the standard stream library **typically use the common ForkJoinPool when initiated from a regular application thread**, executing the pipeline across multiple workers. This makes it concise to write parallel dataset processing:

```java
List<Integer> numbers = Arrays.asList(1, 2, 3, 4, 5);

int sum = numbers.parallelStream()
    .mapToInt(Integer::intValue)
    .sum(); // 15
```

This is a snippet with `java.util.List` and `java.util.Arrays`. The result `15` comes from an associative reduction, but **the number of threads and the order in which elements are processed are not fixed**. Do not write tests relying on `ForkJoinPool.commonPool-worker-...` thread names or assume each element uses its own thread.

### 5.1. Two Different Pipelines Can Compete for Workers

```text
Reporting module: parallelStream() ---> common pool -----\
                                                         +--> same workers/CPU
Analytics module: parallelStream() ---> common pool -----/
```

If the reporting module is running a heavy or blocking step, the analytics module's completion may slow down. One function's use of a parallel stream can cause **performance interference between unrelated modules** in the same JVM.

### 5.2. A Parallel Stream Can Partially Run on the Calling Thread

Do not assume "every lambda in `parallelStream` runs on a common worker." In some pipelines and runtimes, **the thread calling the terminal operation may also participate**. If a lambda relies on `ThreadLocal`, security context, or worker name, this is a trap.

Context reads/writes should be designed independently of thread identity/name. `parallel()` is not a guaranteed thread-switching command for every element.

### 5.3. Do Not Automatically Assume Parallel Is Faster

`parallelStream` adds overhead for splitting, merging, scheduling, and synchronization. For small datasets or very lightweight transformations, `stream()` is simpler and often faster. With `sorted()`, `distinct()`, encounter order, or non-concurrent collectors, overhead can rise significantly.

```java
int sequential = numbers.stream()
    .mapToInt(Integer::intValue)
    .sum();

int parallel = numbers.parallelStream()
    .mapToInt(Integer::intValue)
    .sum();
// Both equal 15; performance depends on the workload.
```

This is a snippet, not a benchmark with sufficient basis to conclude speedup. Measure with real workloads and JMH if optimization evaluation is needed.

## 6. Default `CompletableFuture` Can Also Use the Common Pool

In Java 8, `CompletableFuture.supplyAsync(supplier)`, `runAsync(runnable)`, and many `*Async` methods **without an `Executor` argument** use the default async facility based on `ForkJoinPool.commonPool()`, except that when the common pool does not support more than one parallel worker, the implementation falls back to creating a new thread per task.

```java
CompletableFuture<Integer> result =
    CompletableFuture.supplyAsync(() -> 21 * 2);

int value = result.join(); // 42
```

This is a snippet with `import java.util.concurrent.CompletableFuture;`. There is **no guarantee** that this `supplyAsync` always uses a common pool worker across every configuration/JDK; in particular, in low-parallelism environments, the fallback executor may differ.

### 6.1. Do Not Confuse `thenApply` and `thenApplyAsync`

```java
CompletableFuture<String> original =
    CompletableFuture.completedFuture("java");

CompletableFuture<String> sync =
    original.thenApply(String::toUpperCase);

CompletableFuture<String> async =
    original.thenApplyAsync(String::toUpperCase);
```

`thenApply` **without the Async suffix** may run on the thread completing the previous stage or on the thread registering the continuation if the stage is already done. `thenApplyAsync` without an executor requests the default async mechanism; it may dispatch work to the common pool or the fallback according to the corresponding policy.

Many developers think "using `CompletableFuture` always means a new thread," but `completedFuture` already has its result and `thenApply` does not force async execution.

### 6.2. Choose an Explicit Executor When Isolation Is Needed

```java
ExecutorService isolated = Executors.newFixedThreadPool(4);

try {
    CompletableFuture<String> stage =
        CompletableFuture.supplyAsync(
            () -> fetchFromRemoteService(),
            isolated);
    String data = stage.join(); // for demo/test illustration only
} finally {
    isolated.shutdown();
}
```

This is an **architectural snippet** where `fetchFromRemoteService` is application-defined; it requires importing `ExecutorService`, `Executors`, and `CompletableFuture`. In production applications, **an executor is typically reused across the service lifecycle** rather than creating a pool and calling `join` per request. For I/O with wait times, client timeouts and concurrency/queue bounding policies are needed; a plain `newFixedThreadPool` does not place a bound on its default queue.

### 6.3. Contention Between `parallelStream` and `CompletableFuture`

```text
Request A: CompletableFuture.supplyAsync(CPU) ---> \
                                                  common pool
Request B: parallelStream(CPU) -----------------> /
Request C: CompletableFuture.runAsync(blocking) ->/
```

Within the same JVM, workloads can mutually affect **task execution capacity**. If Request C ties up a worker waiting on slow I/O, Requests A/B may experience unpredictable latency. Do not infer incorrect work semantics solely from slowness; inspect queues, active threads, and thread dumps before drawing conclusions.

## 7. Types of Shared Resources and Limits to Monitor

`commonPool` shares more than just **threads**. Within one JVM, tasks also contend for:

- **CPU time and cores:** compute-heavy tasks can make other tasks wait.
- **Worker availability:** blocked tasks occupy a worker without doing useful work.
- **Work queues:** many small tasks or tasks arriving faster than they are processed can increase backlog.
- **Memory:** tasks, closures, and data-holding objects remain on the heap while queued or running.
- **Cache, memory bandwidth, and GC:** many tasks can jointly put pressure on machine resources.
- **External resources:** all tasks may contend for DB connections, API rate limits, or disk I/O if sharing other clients/pools.

**A pool with CPU-appropriate parallelism does not limit concurrent network requests** and does not automatically enforce external service rate limits. Use a semaphore, client connection pool, bounded queue, or separate concurrency-control system when required.

### 7.1. One Library Can Affect the Entire Service

If a third-party dependency submits tasks into `commonPool` by default, usage changes in one module can affect another module. When deploying a service with strict SLAs, identify where `CompletableFuture.*Async` without an executor and `parallelStream` calls might consume shared resources.

### 7.2. `ThreadLocal` and Request Context Are Not Automatically Propagated

Common pool threads are **reused** across tasks; context stored in a request thread's `ThreadLocal` is not guaranteed to be copied to workers. Log tracing, security principals, MDC, and per-request data require **explicit** propagation (or a framework-defined mechanism).

Do not rely on `InheritableThreadLocal` as a reliable way to pass request context to an already-created thread pool. If code uses `ThreadLocal` on workers, clean it up properly to avoid leaking context into subsequent work.

## 8. CPU-Bound, Blocking I/O, and Starvation Risk

Work-stealing helps when workers are **computing** and subtasks are available to take. However, a worker blocked on:

- `Thread.sleep`,
- network/file I/O or JDBC queries,
- `CountDownLatch.await`/`BlockingQueue.take`/`Object.wait`,
- a blocking `Future.get` call outside the fork/join mechanism,
- or a misused lock,

cannot **perform other CPU tasks** while waiting. `ForkJoinPool` has coordination mechanisms for `ForkJoinTask.join` and `ManagedBlocker`, but it does not guarantee automatic worker compensation for all kinds of **unmanaged blocking**.

### 8.1. An Example of Slowdown from Shared Resources

```java
// NOT recommended for long-running I/O:
CompletableFuture<String> data =
    CompletableFuture.supplyAsync(() -> {
        return blockingHttpCall();
    });
```

This is an architectural snippet where `blockingHttpCall` is application-defined. Omitting an executor causes the task to typically use the default async mechanism, potentially competing for the common pool with CPU tasks from elsewhere. If call volume spikes, blocked threads can cause **starvation** or higher tail latency.

### 8.2. Nested Waiting Can Create Logical Wait Cycles

Conceptual example:

```text
Task A on the pool waits for B's result.
Task B is queued on the same pool or needs A to release a resource.
No eligible worker remains for B to complete.
=> A waits a very long time or deadlocks due to dependency.
```

Do not claim every `join/get` inside `ForkJoinPool` causes deadlock; the implementation has helping/compensation mechanisms for recognizable waits. Still, **business dependency cycles** or unmanaged blocking can cause liveness problems.

**Better:** express dependencies with `thenCompose`/`thenCombine` so workers are not occupied merely waiting; if blocking I/O must be called, move it to a dedicated load-bounded executor, or use a truly nonblocking API.

### 8.3. Java 21+ Virtual Threads Do Not Change the Common Pool Default

If an application runs on modern Java with virtual threads, a concurrency model suited for blocking I/O (along with concurrency/rate limits) can be considered. However, this is a **capability added after Java 8**; it does not mean `parallelStream` or `ForkJoinPool.commonPool()` automatically turns into a dedicated virtual-thread executor. This article keeps runnable examples within Java 8 scope.

## 9. `ForkJoinPool.ManagedBlocker`: Signaling Potentially Blocking Operations

Java 8 provides `ForkJoinPool.managedBlock(ForkJoinPool.ManagedBlocker)` so tasks that must wait can **notify the ForkJoinPool** about blocking. When called from a ForkJoinPool worker, the runtime **may** activate a compensating worker to maintain appropriate parallelism.

The `ManagedBlocker` interface has two methods:

- `isReleasable()`: checks whether **waiting is no longer needed**; should be cheap and non-blocking.
- `block()`: performs the wait or potentially blocking operation, returning a boolean indicating whether the blocking cycle may end.

`managedBlock` may call `isReleasable` and `block` repeatedly; the implementation **does not guarantee it will always create extra threads** in every configuration or when resource limits are reached.

### 9.1. Wrapper Example for `CountDownLatch`

```java
static final class LatchBlocker
        implements ForkJoinPool.ManagedBlocker {
    private final CountDownLatch latch;

    LatchBlocker(CountDownLatch latch) {
        this.latch = latch;
    }

    @Override
    public boolean isReleasable() {
        return latch.getCount() == 0L;
    }

    @Override
    public boolean block() throws InterruptedException {
        if (!isReleasable()) {
            latch.await();
        }
        return true;
    }
}

// Used inside a method permitted to propagate InterruptedException:
ForkJoinPool.managedBlock(new LatchBlocker(doneLatch));
```

This is a **class and method snippet** requiring `ForkJoinPool`, `CountDownLatch`, and a declared `doneLatch` variable. Its purpose is to **illustrate the ManagedBlocker contract**, not to recommend waiting on latches this way across all applications.

### 9.2. Do Not Turn `ManagedBlocker` into a Solution for Unbounded I/O

`ManagedBlocker` enables worker-aware waiting in some situations, but it:

- Does not reduce the number of requests waiting on a database or network.
- Does not enforce connection limits, rate limits, or timeouts.
- Does not fix broken dependency cycles.
- Does not give a blocking library safe cancellation.
- Does not guarantee infinite worker compensation when many tasks block simultaneously.

If a design is genuinely dominated by blocking I/O, **isolation with an appropriate executor or a nonblocking API** is usually cleaner than wrapping every call in `managedBlock`.

## 10. Why and When Should You Create a Private `ForkJoinPool`?

When a heavy parallel CPU workload might occupy the common pool for too long or needs a dedicated parallelism level, `new ForkJoinPool(parallelism)` lets you create an **independent pool**.

```java
ForkJoinPool cpuPool = new ForkJoinPool(2);
try {
    int total = cpuPool.invoke(new RangeSum(1, 9));
    // total == 36
} finally {
    cpuPool.shutdown();
}
```

`RangeSum` is the `RecursiveTask` class defined in Section 4 and the full program in Section 14. Creating a private pool is a resource-management decision, so it needs an **owner**, one-time initialization, metrics, and a shutdown policy when the service stops.

### 10.1. Benefits and Costs

**Benefits:** a workload can be given its own thread budget, separate metrics are easier to observe, and your root `ForkJoinTask` is not submitted directly to the common pool.

**Costs:** additional worker threads, memory, CPU context switching, and an executor that must be closed properly. If 50 modules each create `new ForkJoinPool(32)`, total resource consumption can be worse than sharing one common pool.

A custom pool does not physically isolate CPU cores from the rest of the application; all threads still share the OS CPU, so **queue/worker isolation differs from absolute machine-resource isolation**.

### 10.2. Do Not Create a Pool per Item/Request

**Avoid:**

```java
for (Record record : records) {
    ForkJoinPool temporary = new ForkJoinPool(4);
    try {
        temporary.submit(() -> process(record)).join();
    } finally {
        temporary.shutdown();
    }
}
```

This is an anti-pattern snippet with application-defined `Record`/`records`/`process`. It creates, submits, waits on, and shuts down a pool for every record: very expensive and nearly sequential because each iteration immediately calls `join`.

**Recommended:** reuse a service-scoped pool or submit an effectively splittable task/reduction tree; when true concurrency is not needed, use a sequential loop.

### 10.3. Must Have `shutdown`/`awaitTermination` for Private Pools

A private `ForkJoinPool` is an executor owned by the application. At the end of its lifecycle, call `shutdown()`, handle wait timeouts, and have a `shutdownNow()`/cancellation policy if needed. Do not close a private pool while requests may still submit new tasks.

```java
cpuPool.shutdown();
try {
    if (!cpuPool.awaitTermination(10, TimeUnit.SECONDS)) {
        cpuPool.shutdownNow();
    }
} catch (InterruptedException ex) {
    cpuPool.shutdownNow();
    Thread.currentThread().interrupt();
}
```

This is a lifecycle snippet that should run **only when the service truly stops accepting work**, requiring `TimeUnit`. Do not treat `shutdownNow()` as a guarantee that every running task stops immediately: tasks can ignore interruption or remain in external operations.

## 11. Dedicated `ExecutorService` for Blocking I/O

A network/JDBC waiting workload generally does not benefit from CPU divide-and-conquer work-stealing. Choose a dedicated executor with **concurrency limits**, queue policies, timeouts, and a sensible connection pool.

```java
ExecutorService blockingPool = Executors.newFixedThreadPool(4);

try {
    CompletableFuture<String> response =
        CompletableFuture.supplyAsync(
            () -> "response-from-service",
            blockingPool);
    String text = response.join(); // "response-from-service"
} finally {
    blockingPool.shutdown();
}
```

This is a runnable snippet inside a method given imports for `ExecutorService`, `Executors`, and `CompletableFuture`. In production, do not create an executor per call; use a **service-level managed executor**, and do not call `join` in nonblocking handlers solely to retrieve a result.

**Important:** `Executors.newFixedThreadPool(n)` can use an unbounded task queue. It limits running workers but **does not bound the backlog**, so add admission control/a bounded queue or an appropriate executor setup if the service faces overload risk.

### 11.1. Split Pools by Work Type, Not Arbitrarily

Example separation:

| Work Type | Typically Suitable Execution Path | Why |
| --- | --- | --- |
| Small, splittable CPU computation | Common pool or custom ForkJoinPool | Work-stealing / parallel reductions |
| Very heavy CPU batch with separate SLA | Budgeted custom ForkJoinPool | Avoids starving shared workers |
| Blocking HTTP/JDBC | Bounded I/O executor or true async client | Worker budget matched to waiting work |
| Task with an already-known result | `CompletableFuture.completedFuture(value)` | No scheduling needed |
| Nonblocking event-loop work | Managed event loop/client mechanism | Does not tie up workers waiting |
| Ordered/exclusive tasks | Dedicated executor / explicit queue | ForkJoin does not preserve business ordering |
| Long-lived service-lifetime tasks | Dedicated executor / service worker mechanism | Avoids occupying common pool indefinitely |

There is no rigid formula like "CPU pool = N, I/O pool = 100N." Appropriate thread counts depend on wait times, memory, connection pools, latency SLOs, rate limits, and backpressure capabilities.

## 12. Common Pool Configuration and Parallelism Counting

In Java 8, commonly documented JVM system properties affecting common pool construction are:

- `java.util.concurrent.ForkJoinPool.common.parallelism` — target parallelism (non-negative value per the common pool contract).
- `java.util.concurrent.ForkJoinPool.common.threadFactory` — factory class name for worker threads.
- `java.util.concurrent.ForkJoinPool.common.exceptionHandler` — handler for uncaught worker exceptions.

Example configuration at **startup**, not set inside an already-running task:

```bash
java -Djava.util.concurrent.ForkJoinPool.common.parallelism=4 App
```

This is an **illustrative command** where `App` is an application-defined main class. Properties are evaluated when the **common pool initializes**; do not expect `System.setProperty` mid-lifecycle to adjust an already-created pool immediately.

Modern JDKs may add configuration/tuning capabilities and alter sizing policies. **Do not hardcode a single default assumed to apply across all JVM/container versions.** Check the APIs/flags for the deployed JDK. Tuning the common pool is an **application-wide decision**, not a per-method setting.

### 12.1. `getCommonPoolParallelism` and `getParallelism` Describe Targets, Not Exact Thread Counts

```java
int commonTarget = ForkJoinPool.getCommonPoolParallelism();
ForkJoinPool common = ForkJoinPool.commonPool();
int poolTarget = common.getParallelism();
int currentWorkers = common.getPoolSize();
```

This is a snippet; no concrete numbers are printed because they depend on configuration/JDK. A target parallelism does not mean each request owns that many threads or that `getPoolSize` always equals the target. During managed blocking, the pool can change worker counts according to active policies/limits.

### 12.2. Reducing Common Parallelism to 0 Is a Risky Change

Java 8 Javadoc notes that common workers can be restricted or disabled via very low parallelism or a custom factory; this **can leave unjoined tasks without workers to execute them**. `CompletableFuture` may use a fallback executor in some configurations; do not rely on that to fix every `ForkJoinTask` scenario.

Do not set parallelism = 0 as a "CPU optimization" in production without understanding all code/frameworks depending on the common pool. Prefer managing each workload with an explicitly owned executor and load-testing first.

### 12.3. Visible CPU Count Does Not Always Equal Actual Worker Count

`Runtime.getRuntime().availableProcessors()` reflects the CPU count perceived by the JVM/OS/container. Do not infer from the host's physical core count that the common pool has a fixed corresponding number of workers. In containers or with altered JVM flags, available counts may differ.

Therefore, **do not expect stdout like "parallelism=7"**, do not write tests assuming how many threads the scheduler creates, and do not compare runtimes of two tiny problems as a performance-improvement claim.

## 13. Lifecycle: Why Not Call `shutdown` on the Common Pool?

`ForkJoinPool.commonPool()` belongs to the runtime and is shared. According to Javadoc, calling `shutdown()` or `shutdownNow()` **does not change the run state of the common pool**. It makes no sense to think "module A owns this pool, so module A closes it when done."

```java
ForkJoinPool shared = ForkJoinPool.commonPool();

// Do NOT do this in a service's own lifecycle:
// shared.shutdown();
// shared.shutdownNow();
```

This snippet illustrates **what to avoid**, not code to execute shutdown. For custom pools **you create**, closing responsibility belongs to that pool's owner.

### 13.1. The Common Pool and JVM Exit

ForkJoinPool worker threads are typically **daemon** threads. Especially with the common pool, a program should not launch async tasks and let `main` exit without a mechanism to wait for results; when the JVM stops, remaining work has **no guarantee of completing**.

```java
CompletableFuture<Void> stored =
    CompletableFuture.runAsync(() -> writeImportantData());

// If the application needs to know data was written,
// it must wait per contract, e.g., stored.join(), or organize
// its own lifecycle/structured dependencies.
```

This is a snippet where `writeImportantData` is application-defined. `join` illustrates synchronization at a boundary; do not call `join` in every nonblocking request handler.

`awaitQuiescence(timeout, unit)` waits/helps execute until the pool is **quiescent**; for a common pool shared **across the entire JVM**, this is **not a reliable way to wait solely for your service's tasks** if other components keep submitting work. Holding and awaiting **the exact `Future`/`CompletableFuture` handles you own** has clearer semantics.

### 13.2. `awaitTermination` on the Common Pool Is Not a Normal Shutdown

Because the common pool is not terminated by caller `shutdown` calls, do not use `commonPool().awaitTermination(...)` as if it turns the common pool into a stopped executor. Pool-wide wait methods and waiting on a `Future` belong to two different levels of responsibility.

If the app must finish work before server shutdown, use the **service's own** graceful shutdown mechanism, dedicated task handles, and appropriate timeouts.

## 14. Complete Java 8 Program: Shared Pool and Private Pools

The program below uses **only still-supported Java 8 APIs** and does not alter common pool configuration. It demonstrates:

1. `ForkJoinPool.commonPool()` is the **same object** across multiple calls.
2. A root `RecursiveTask` running on the common pool and on a custom pool.
3. `CompletableFuture.supplyAsync` without an executor taking the default async path; checking only the **value**, not worker names.
4. Parallel stream producing a deterministic reduction result.
5. `completedFuture` having an immediate result without scheduling.
6. `supplyAsync`/`runAsync` with explicit executors running on dedicated resources.
7. Properly shutting down the custom pool and blocking executor while keeping the common pool active.

Create **`CommonPoolSharedDemo.java`**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class CommonPoolSharedDemo {
    static final class RangeSum extends RecursiveTask<Integer> {
        private final int from;
        private final int toExclusive;

        RangeSum(int from, int toExclusive) {
            this.from = from;
            this.toExclusive = toExclusive;
        }

        @Override
        protected Integer compute() {
            if (toExclusive - from <= 3) {
                int total = 0;
                for (int i = from; i < toExclusive; i++) {
                    total += i;
                }
                return total;
            }
            int middle = (from + toExclusive) / 2;
            RangeSum left = new RangeSum(from, middle);
            RangeSum right = new RangeSum(middle, toExclusive);
            left.fork();
            int rightResult = right.compute();
            return left.join() + rightResult;
        }
    }

    public static void main(String[] args) throws Exception {
        ForkJoinPool common = ForkJoinPool.commonPool();
        System.out.println("Common instance reused: " +
            (common == ForkJoinPool.commonPool()));
        System.out.println("Shared pool sum 1..10: " +
            common.invoke(new RangeSum(1, 11)));

        CompletableFuture<Integer> defaultAsync =
            CompletableFuture.supplyAsync(() -> 21 * 2);
        System.out.println("Default async result: " +
            defaultAsync.join());

        List<Integer> numbers = Arrays.asList(1, 2, 3, 4, 5);
        System.out.println("Parallel stream sum: " +
            numbers.parallelStream().mapToInt(Integer::intValue).sum());

        CompletableFuture<Integer> immediate =
            CompletableFuture.completedFuture(99);
        System.out.println("CompletedFuture done: " +
            immediate.isDone());
        System.out.println("CompletedFuture value: " +
            immediate.join());

        ForkJoinPool privatePool = new ForkJoinPool(2);
        ExecutorService blockingPool = Executors.newFixedThreadPool(2);
        try {
            System.out.println("Private pool separate: " +
                (privatePool != common));
            System.out.println("Private fork/join sum 1..8: " +
                privatePool.invoke(new RangeSum(1, 9)));

            CompletableFuture<String> privateAsync =
                CompletableFuture.supplyAsync(
                    () -> "CPU_OK", privatePool);
            CompletableFuture<String> isolatedBlocking =
                CompletableFuture.supplyAsync(
                    () -> "IO_OK", blockingPool);

            System.out.println("Private async result: " +
                privateAsync.join());
            System.out.println("Explicit blocking pool result: " +
                isolatedBlocking.join());

            AtomicInteger invocations = new AtomicInteger();
            CompletableFuture<Void> signal =
                CompletableFuture.runAsync(
                    invocations::incrementAndGet, blockingPool);
            signal.join();
            System.out.println("Explicit runAsync count: " +
                invocations.get());
        } finally {
            privatePool.shutdown();
            blockingPool.shutdown();
        }
        System.out.println("Private pool shutdown: " +
            privatePool.isShutdown());
        System.out.println("Blocking pool shutdown: " +
            blockingPool.isShutdown());
        System.out.println("Common still handles tasks: " +
            common.submit(() -> 7).get(5, TimeUnit.SECONDS));
    }
}
```

Compile and run on a JDK supporting `--release`:

```bash
javac --release 8 -encoding UTF-8 CommonPoolSharedDemo.java
java CommonPoolSharedDemo
```

If compiling **directly on JDK 8**, omit `--release 8` from the `javac` command. **Exact stdout:**

```text
Common instance reused: true
Shared pool sum 1..10: 55
Default async result: 42
Parallel stream sum: 15
CompletedFuture done: true
CompletedFuture value: 99
Private pool separate: true
Private fork/join sum 1..8: 36
Private async result: CPU_OK
Explicit blocking pool result: IO_OK
Explicit runAsync count: 1
Private pool shutdown: true
Blocking pool shutdown: true
Common still handles tasks: 7
```

### 14.1. Explaining Why Output Does Not Depend on CPU Count

- `commonPool()` is a shared pool; two calls return the same object. We **do not print** `getParallelism` because that value depends on machine/JDK.
- `RangeSum(1,11)` sums 1 through 10 via fork/join, giving `55`. The private pool sums 1 through 8 to `36`. No assumption is made about task execution order.
- `supplyAsync(() -> 21*2)` yields `42` regardless of which worker executes it. No thread ID/name is printed because under low common parallelism configurations, `CompletableFuture` may use a fallback executor.
- Parallel stream reduces `1+2+3+4+5` to `15` regardless of element processing order.
- `completedFuture(99)` is immediately done; `join` retrieves `99` without needing a producer thread.
- `privatePool` is a distinct object from `common`. `privateAsync` and `isolatedBlocking` explicitly pass executors, keeping resource policies separate from common.
- `runAsync` increments `AtomicInteger` once; `signal.join()` ensures printing happens after completion without sleeping.
- The private pool and blocking pool are shut down in `finally`, whereas the common pool **is not shut down**. Finally, `common` still executes a new task and returns `7`.

**This is a mechanism demonstration, not a benchmark.** Do not cite speedup numbers without reliable measurement data.

## 15. Observing the Common Pool in Production

Useful `ForkJoinPool` methods:

| Method | Interpretation | Caveat |
| --- | --- | --- |
| `getCommonPoolParallelism()` | Target parallelism level of the common pool | Depends on configuration and JDK |
| `getParallelism()` | Pool's target parallelism level | Not an absolute maximum task count |
| `getPoolSize()` | Number of workers belonging to the pool | May vary |
| `getActiveThreadCount()` | Estimated number of active threads | Sampling estimate only |
| `getRunningThreadCount()` | Workers running tasks and not blocked as defined by API | Does not cover all implementation-specific waits |
| `getQueuedTaskCount()` | Estimated tasks in worker queues | Does not replace `getQueuedSubmissionCount()` |
| `getQueuedSubmissionCount()` | Estimated unexecuted submissions | Value changes under load |
| `getStealCount()` | Estimated number of stolen tasks | Not a standalone quality metric |
| `isQuiescent()` | Pool currently has no active tasks per API semantics | Not a service-specific termination condition |
| `toString()` | Status summary for debugging | Do not parse format as a stable contract |

```java
ForkJoinPool common = ForkJoinPool.commonPool();

long queuedTasks = common.getQueuedTaskCount();
long queuedSubmissions = common.getQueuedSubmissionCount();
int activeThreads = common.getActiveThreadCount();
long stolen = common.getStealCount();
```

This is a **sampling-only** snippet; do not use `queuedTasks == 0` as a synchronization barrier for business correctness. Between getter calls, the pool state may already have changed.

### 15.1. Measure What Matters Instead of Vanity Metrics

To tell whether the common pool is overloaded, track a combination of:

- Task **latency**, especially p95/p99.
- Queue/wait time before execution begins, if infrastructure permits measuring it.
- Ratio and duration of **blocking** (I/O, locks, latches, joins).
- CPU saturation, GC, memory, and thread counts.
- Active/running/queued submissions and steal rate over time windows.
- Status of **external resources** (DB connection pools, HTTP rate limits).

An increasing `getStealCount` is not an error: work-stealing is normal behavior. A `getQueuedTaskCount` of `0` also does not prove everything is finished, because tasks may be running or callers may still be submitting.

### 15.2. Thread Dumps and JFR

When suspecting starvation, use thread dumps and Java Flight Recorder (if supported by the JDK/deployment) to see whether workers are **RUNNABLE**, **WAITING**, **BLOCKED**, or waiting on I/O. Inspect stack traces, queues/backlogs, critical sections, and task call paths instead of guessing the culprit from thread names.

Do not log full request payloads or sensitive objects just to analyze a thread pool; use correlation IDs and safe metadata.

## 16. Common Design Mistakes

### 16.1. Using the Common Pool for All Blocking I/O

**Wrong:** putting thousands of network-waiting JDBC calls into default `supplyAsync` and assuming the runtime spawns unlimited workers.  
**Right:** use an appropriate I/O executor/async client, cap concurrent requests, and configure I/O-layer timeouts.

### 16.2. Adding `parallel()` and Assuming Results Will Be Faster

**Wrong:** switching every `stream()` to `parallelStream()` without measuring.  
**Right:** choose based on data volume, per-element cost, independence, split/merge overhead, and contention.

### 16.3. Depending on Core Count or Thread Names in Tests

**Wrong:** asserting `getCommonPoolParallelism() == 7` or that worker names always contain a specific string.  
**Right:** assert **results and contracts**, independent of environment.

### 16.4. Calling `shutdown()` on the Common Pool Inside a Module

**Wrong:** treating the shared executor as a component's private property.  
**Right:** do not close the common pool; only shut down executors explicitly owned and created by the service.

### 16.5. Creating a Custom Pool per Request

**Wrong:** creating `ForkJoinPool(16)` for every incoming request and forgetting cleanup.  
**Right:** reuse a service-lifecycle-managed pool with proper sizing and admission control.

### 16.6. Using a Custom `ForkJoinPool` Without Lifecycle Management

**Wrong:** creating a private pool and leaving workers/tasks alive indefinitely.  
**Right:** graceful shutdown with timeout, handling cancellation/interruption per contract.

### 16.7. Assuming Custom Pools Completely Isolate CPU

**Wrong:** two pools in the same JVM "cannot compete for CPU."  
**Right:** separating queues/workers only reduces certain scheduling interference; machine-wide CPU/memory remain shared.

### 16.8. Using `Future.get`/`join` in a Nested Wait Cycle on a Small Pool

**Wrong:** task A blocks waiting for task B when only A can trigger B, or B needs a resource held by A.  
**Right:** express structured dependencies, avoid wait cycles, and use async composition when appropriate.

### 16.9. Thinking `ManagedBlocker` Guarantees Replacement Threads

**Wrong:** every blocking I/O call gets compensated precisely and infinitely.  
**Right:** it is a hint enabling the pool to **potentially** adjust, subject to limits and conditions.

### 16.10. Using `ThreadLocal` as Automatic Request Context Across Pools

**Wrong:** the caller sets `ThreadLocal`, and `supplyAsync` lambdas are guaranteed to see that value.  
**Right:** pass context explicitly or use framework propagation mechanisms; clean up `ThreadLocal` on workers when used.

### 16.11. Failing to Manage Side Effects in Parallel Streams

**Wrong:** multiple tasks concurrently calling `list.add(x)` on an unsynchronized `ArrayList`.  
**Right:** use proper reductions/collectors and avoid unprotected mutable shared state.

### 16.12. Confusing a Parallel Pool with Transactions

**Wrong:** a `join` returning means every email/DB commit succeeded exactly once system-wide.  
**Right:** Fork/Join only manages task completion; idempotency/transactions belong in the business layer.

### 16.13. Expecting `commonPool().awaitQuiescence` to Wait Only for Your Workflow

**Wrong:** because the pool is shared, tasks from elsewhere may prevent quiescence, or the service may not have expressed its own dependencies.  
**Right:** retain your workflow's `Future`/`CompletionStage` handles and wait on **that workflow's own results**.

### 16.14. Using `supplyAsync` to Wrap an Already-Available Value Instead of `completedFuture`

**Wrong:** already having a cache hit but calling `supplyAsync(() -> cached)` just to build a `Future`.  
**Right:** `CompletableFuture.completedFuture(cached)` avoids unnecessary scheduling.

### 16.15. Changing a System Property at Runtime and Expecting the Common Pool to Update

**Wrong:** calling `System.setProperty("...common.parallelism","4")` after the pool has initialized and expecting the target to update automatically.  
**Right:** configure at startup per JDK version; for custom pools, use appropriate management APIs for your version.

### 16.16. Interpreting `parallelism` as "Maximum Threads in All Scenarios"

**Wrong:** target count always equals actual workers and workers never change.  
**Right:** it is a scheduling target, while pool state/compensation depend on the JDK and workload.

### 16.17. Using `Thread.sleep` Instead of Synchronized Testing

**Wrong:** tests sleep 50ms and assume a task definitely ran.  
**Right:** use `Future.get(timeout,unit)`, `CountDownLatch`, `Phaser`, and completion-based assertions; avoid random timing.

### 16.18. Splitting Tasks Too Small

**Wrong:** creating a separate `RecursiveTask` for every single addition so task overhead exceeds computation.  
**Right:** pick a sufficiently large threshold and split only when real work warrants it.

## 17. Practical Scenario Designs

### 17.1. CPU-Heavy Reporting Service Alongside Low-Latency APIs

**Problem:** a reporting module uses `parallelStream` to analyze large datasets; another API uses `CompletableFuture.supplyAsync` without an executor. Both may contend for the common pool, spiking p99 latency during peak hours.

**Viable solution:** move the CPU-heavy analytics workload onto a **custom `ForkJoinPool`** or separate service worker with concurrency limits so critical API paths do not depend directly on that backlog. Consider custom `RecursiveTask`/explicit `Executor` rather than assuming running a `parallelStream` inside a custom worker will always isolate all tasks.

### 17.2. Pipeline Calling Multiple Network Endpoints

**Problem:** each request calls multiple endpoints via default `supplyAsync`, but inside the lambda is a **blocking** HTTP client. Under high concurrency, shared workers stay occupied for a long time.

**Solution:** use a truly async/nonblocking client when possible, or a **dedicated executor for blocking I/O** with concurrency bounds and timeouts. Separate CPU parsing/aggregation logic from I/O waiting. Do not use a CPU pool as a resource manager for thousands of sockets.

### 17.3. CLI Application Exiting `main` While Async Tasks Remain

**Problem:** a CLI calls `CompletableFuture.runAsync` and exits `main`, assuming daemon workers will automatically finish exporting the file.

**Solution:** hold the future and call `join()/get()` before the application exits, or design a shutdown lifecycle. Future errors must be handled/logged intentionally; do not simply wait and ignore exceptional completion.

### 17.4. Libraries Wanting to Retain Common Pool Benefits

A private pool is not always needed. For short compute tasks with minimal blocking and no strict isolation SLA, `commonPool` avoids executor creation/teardown costs and reuses existing workers. Choosing shared vs. private should be based on **load metrics and operational requirements**, not a blanket rule that "common pool is always bad."

## 18. Checklist Before Using the Common Pool in Production

- [ ] Is the work **CPU-bound and splittable**, or primarily waiting on I/O?
- [ ] How many other modules/frameworks are using the common pool?
- [ ] Do any tasks hold workers for long periods, sleep, or wait on latches, JDBC, or network?
- [ ] Are there `CompletableFuture.*Async` calls missing an executor?
- [ ] Do any `parallelStream()` pipelines use side effects or non-thread-safe state?
- [ ] Is per-task execution time large enough to offset fork/merge overhead?
- [ ] Do tasks have `join/get` dependency cycles or need other workers in the same pool?
- [ ] Are there real work timeouts and external resource cleanup?
- [ ] Are private executors created at the **service lifecycle**, not per request?
- [ ] Are private pools shut down with timeouts and clear cancellation policies?
- [ ] Are `shutdown`/`shutdownNow` calls avoided on `commonPool`?
- [ ] Do `ThreadLocal`/MDC/security contexts have safe propagation and cleanup?
- [ ] Are p95/p99 latency, queued submissions, CPU, GC, and waiting I/O counts measured?
- [ ] Are unit tests independent of scheduling order, core count, or thread names?
- [ ] Is Java 8 scope clearly distinguished from newer async/virtual-thread features?

## 19. Self-Study Questions and Answers

**1. Does `ForkJoinPool.commonPool()` create a new pool on each call?**  
No. It is a shared common pool within the JVM.

**2. Does using `commonPool()` guarantee a dedicated thread per request?**  
No. Workers/CPU/queues are shared resources with no per-request ownership.

**3. What workload suits `RecursiveTask`?**  
Work that can be decomposed into independent parts, computed, and combined into a result.

**4. How does `fork` differ from `join`?**  
`fork` allows a subtask to be scheduled for execution; `join` waits for and retrieves the subtask's result.

**5. Is `parallelStream()` always faster than `stream()`?**  
No. Overhead, data size, ordering, and contention determine performance.

**6. Does `CompletableFuture.supplyAsync(supplier)` always create a new thread?**  
No. It typically uses the common pool on Java 8, with a fallback executor under certain low-parallelism configurations.

**7. How do you explicitly choose an executor for `CompletableFuture`?**  
Use the `supplyAsync(supplier, executor)` or `runAsync(runnable, executor)` overload.

**8. Why should you not send thousands of blocking JDBC calls to the common pool?**  
They hold workers waiting on I/O, increasing backlog and starving other tasks.

**9. Does `ManagedBlocker` automatically spawn infinite new workers?**  
No. It lets the pool recognize blocking and potentially compensate with workers within policies/limits.

**10. Should you call `commonPool().shutdown()` when a module finishes?**  
No. The common pool belongs to the runtime with no module owner; Javadoc states `shutdown` does not alter its run state.

**11. Does `new ForkJoinPool(4)` guarantee using only four dedicated CPU cores?**  
No. It sets the target parallelism for the private pool, while physical CPUs remain shared with other threads/pools.

**12. Does `awaitQuiescence` on the common pool wait solely for my tasks?**  
No. It observes/waits for quiescence of the entire shared pool.

**13. If `completedFuture(10)` already has the value, do you need `supplyAsync(() -> 10)`?**  
No; the pre-completed factory avoids scheduling.

**14. Is an HTTP request thread's `ThreadLocal` automatically propagated to common workers?**  
Not guaranteed; explicit propagation or framework-supported mechanisms are required.

**15. Why should unit tests not assert worker names?**  
Worker names and execution locations depend on environment/JDK, not business-result contracts.

**16. When should you create a custom pool?**  
When parallel CPU workloads are substantial, require dedicated resource allocation, SLAs/observability, or avoidance of common-pool contention; lifecycle management is still required.

**17. Does `newFixedThreadPool(4)` cap the backlog at four tasks?**  
No. It caps running workers, while the factory's queue can grow if too many tasks are submitted.

**18. Why does a CLI need to wait for futures before exiting?**  
Daemon/common-pool workers do not guarantee async jobs finish once the JVM exits.

**19. Can a parallel stream task run on the thread calling the terminal operation?**  
Yes; do not assume every lambda always runs on a common worker.

**20. Can one module changing common pool configuration affect other modules?**  
Yes. It is a **JVM-wide** setting that must be evaluated across the entire application and runtime version.

## 20. Official API Sources and Currently Applicable Knowledge

The references below cover actively maintained APIs. This guide clearly distinguishes Java 8 knowledge compatible with modern JDKs without relying on legacy ForkJoin mechanisms/algorithms.

- [`ForkJoinPool` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): `commonPool`, work-stealing, shared pool shutdown, `ManagedBlocker`, configuration, monitoring, and lifecycle.
- [`ForkJoinPool` — Java 8](https://docs.oracle.com/javase/8/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): Java 8 API reference, `common.parallelism`, and shared pool.
- [`ForkJoinTask` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinTask.html): `fork`, `join`, and task execution rules.
- [`RecursiveTask` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/RecursiveTask.html): result-bearing task decomposition pattern.
- [`CompletableFuture` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html): `supplyAsync`, `runAsync`, async continuations, default executor, and executor overloads.
- [`java.util.stream` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html): parallel streams, pipelines, ordering, and reduction.
- [`ExecutorService` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): executor lifecycle, `shutdown`/`awaitTermination`, and resource management.
- [`CountDownLatch` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): testing task concurrency with coordination points instead of sleep.
- [JMH — OpenJDK Microbenchmark Harness](https://openjdk.org/projects/code-tools/jmh/): benchmarking Java workloads with warm-up/forks/measurement.

**Summary:** `commonPool()` uses concurrency resources efficiently for short, splittable tasks without prolonged blocking. Because this pool is **shared**, you must manage load and cross-module interference; if a workload needs isolation or waits on I/O, pick an appropriate dedicated executor and manage its lifecycle. These principles remain valid on modern Java.
