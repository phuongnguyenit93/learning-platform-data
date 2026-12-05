# Thread Starvation Deadlock from Interdependent Tasks

## 1. Why can tasks exhaust a thread pool?

`ThreadPoolExecutor` helps reuse worker threads and limit parallelism. However, a finite pool can enter a state where no idle workers remain to run new tasks, even though waiting tasks still need that very pool to complete.

A typical scenario:

1. A worker is running a parent task.
2. The parent task submits a child task to the same executor.
3. The parent task calls `Future.get()` or `join()` to wait for the child task.
4. The child task sits in the queue because all workers are held by parent tasks.
5. No worker is free to run the child task; nor can the parent task finish while the child task has not run.

This is a form of **thread-starvation deadlock**: currently running tasks hold all execution capacity needed for dependent tasks to run. It frequently appears when code submits nested tasks and blocks waiting for results on the same finite-worker pool.

Beyond nested submission, a thread pool can also run out of workers because all workers simultaneously wait on I/O, wait on locks, wait on semaphores, or wait on an external service. If the resources they wait on depend on another task needing that same pool, the system can stop making progress.

This lesson belongs to the **ThreadPoolExecutor** chapter of module `JAVA_VERSION_JAVA5`. The principles still apply in modern Java, including when using `CompletableFuture`, virtual threads, or newer executor APIs.

After this lesson, you can:

- Distinguish thread starvation, thread-starvation deadlock, and lock deadlock.
- Identify parent–child task dependency cycles within the same executor.
- Explain why increasing queue capacity or switching to an unbounded queue does not solve worker exhaustion by itself.
- Write asynchronous code that does not block workers waiting on child tasks.
- Choose ways to separate executors, limit resources, and handle timeouts/cancellation.
- Read thread dumps and metrics to locate blocked workers.
- Evaluate the limits of virtual threads and rejection policies.

## 2. How does thread-starvation deadlock form?

Suppose an executor has one worker:

```java
ExecutorService pool = Executors.newSingleThreadExecutor();

Future<String> parent = pool.submit(() -> {
    Future<String> child = pool.submit(() -> "child result");
    return child.get();
});
```

The single worker begins running the parent task. The parent task submits the child task; the child task is placed into the queue. Then the parent task calls `get()` and blocks the worker. The worker is occupied, so it cannot take the child task from the queue.

Diagram:

```mermaid
flowchart TD
    A["Worker duy nhất chạy Parent"] --> B["Parent submit Child"]
    B --> C["Child nằm trong queue"]
    C --> D["Parent gọi Future.get() và chờ"]
    D --> E["Worker vẫn bị Parent chiếm"]
    E --> F["Child không có worker để chạy"]
    F --> D
```

No step in this cycle releases the worker on its own. Parent waits for Child; Child waits for a worker; the worker is held by Parent.

### 2.1. Complete observable example with timeout

Saved in `StarvationDemo.java`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class StarvationDemo {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newSingleThreadExecutor();

        try {
            Future<String> parent = pool.submit(() -> {
                System.out.println("Parent started");

                Future<String> child = pool.submit(() -> {
                    System.out.println("Child started");
                    return "child result";
                });

                System.out.println("Parent waits for child");
                return child.get();
            });

            try {
                System.out.println(parent.get(500, TimeUnit.MILLISECONDS));
            } catch (TimeoutException timeout) {
                System.out.println("Parent did not finish in time");
            }
        } catch (Exception failure) {
            throw new RuntimeException(failure);
        } finally {
            pool.shutdownNow();
        }
    }
}
```

Typical output:

```text
Parent started
Parent waits for child
Parent did not finish in time
```

The line `Child started` does not appear because the sole worker is waiting inside the parent task. `shutdownNow()` in `finally` is used to end the example; it sends an interrupt to the running worker and returns unstarted tasks. This is a demo intentionally creating starvation, not a production implementation pattern.

**Note:** `parent.get(500, ...)` only limits how long the main thread waits. A timeout at the caller does not automatically cancel parent or child. The example calls `shutdownNow()` to clean up the executor; real applications must have an explicit cancellation policy.

### 2.2. Multiple workers can still starve in the same way

With a pool of N workers, if N parent tasks simultaneously occupy all N workers and each parent task submits a child task and waits, all child tasks sit in the queue. No worker remains idle to run them.

```text
Pool có 4 worker:

Worker 1: Parent A -> chờ Child A
Worker 2: Parent B -> chờ Child B
Worker 3: Parent C -> chờ Child C
Worker 4: Parent D -> chờ Child D

Queue: Child A, Child B, Child C, Child D
Worker rảnh: 0
```

A single worker is not required for the bug to occur. All it takes is all runnable workers being occupied by tasks waiting on other work within the same pool capacity.

## 3. Distinguishing starvation, deadlock, and queue backlog

The three phenomena are related yet not synonymous.

| Phenomenon | Description | Common symptoms |
| --- | --- | --- |
| Queue backlog | Tasks arrive faster than processing capacity, queue grows | Workers still make progress, completed count still rises |
| Thread starvation | No workers remain available for a group of tasks needing to run | Queue grows or tasks wait long, workers occupied by blocking tasks |
| Thread-starvation deadlock | Tasks hold workers waiting on other tasks needing that same pool | Workers may all be waiting on Future/lock; queue has dependent tasks with zero progress |
| Lock deadlock | Threads hold locks and wait for locks in a cycle | Thread dump shows monitor/ownable synchronizer cycle |
| Resource exhaustion | Exhausted connections, permits, file descriptors, or other resources | Workers wait on downstream resources even though pool still has workers |

A pool can experience starvation without a classic lock cycle. For instance, all workers are waiting on Futures of child tasks in the queue. This is an execution-capacity deadlock, even without two cross-held monitors.

Conversely, a queue backlog is not necessarily a deadlock: if workers keep completing tasks and processing speed suffices to drain the queue when load eases, the system still makes progress.

## 4. Dependency patterns prone to worker exhaustion

### 4.1. Submitting a child task and awaiting its Future in the same pool

Risky pattern:

```java
Result parentTask() throws Exception {
    Future<Result> child = executor.submit(this::childTask);
    return child.get(); // Worker hiện tại bị block.
}
```

If all workers run `parentTask()`, no worker remains to execute `childTask()`.

### 4.2. Using CompletableFuture yet calling join inside a worker

`CompletableFuture` does not automatically eliminate starvation if code still blocks:

```java
CompletableFuture<Result> parent =
        CompletableFuture.supplyAsync(this::load, executor)
                .thenApply(data -> {
                    CompletableFuture<Result> child =
                            CompletableFuture.supplyAsync(
                                    () -> enrich(data), executor);

                    return child.join(); // Vẫn chặn worker.
                });
```

Replacing `Future.get()` with `CompletableFuture.join()` does not change the essence: the worker executing the continuation is held while waiting for the child task to run.

### 4.3. Waiting on a task submitted from a callback

A callback running on the pool may submit a subsequent task and wait on it. This scenario is easily overlooked because the submit call and the wait call sit in two different layers. During review, trace **which thread executes the callback**, rather than looking only at API signatures.

### 4.4. Workers waiting on a resource another task must release

For example, workers acquire all permits of a semaphore, and then each worker waits on a task that releases a permit. If the releasing task also needs to run in the same pool, the pool may fail to progress.

Similarly, a worker may hold a connection or lock while waiting on another task needing that exact resource. When designing, consider both **worker capacity** and **downstream resources**.

### 4.5. Synchronous call looping back into the same executor

A task in the pool calls an internal service; that service submits a task to the same executor and waits for the result. The dependency is not in the same method yet still forms the same wait cycle. This is an architectural flaw that often appears when multiple service layers manage async independently without a unified executor model.

## 5. Why does changing the queue type not solve the problem?

`ThreadPoolExecutor` queue behavior affects when workers open up, yet cannot break dependency relationships by itself.

| Queue | Related behavior | Limitation |
| --- | --- | --- |
| Unbounded queue | Child tasks usually get enqueued after core size is reached | If all core workers are blocked, child tasks wait forever; `maximumPoolSize` usually unused |
| Bounded queue | When queue is full, executor can open workers beyond core up to maximum | Child tasks may have been enqueued before queue filled; if max workers are also occupied, still starves |
| `SynchronousQueue` | Stores no waiting tasks; if no worker receives, executor tries creating workers up to maximum | When maximum is reached, tasks are rejected; growing workers does not solve every dependency cycle |
| External queue | Can decouple admission and execution | Needs independent consumers, durability, and retry policy |

An unbounded queue can stop the pool from scaling beyond core because `offer()` keeps succeeding. Bounded queues and `SynchronousQueue` can trigger new worker creation earlier, yet **adding workers only delays or lowers the probability of starvation** if the workload can still occupy all workers waiting on other tasks.

If the dependency cycle is not resolved, even a larger pool can still run dry. For example, each parent task spawns two child tasks and waits on both; a finite worker count can still be completely occupied at one level of recursion.

## 6. Preferred solution: chain asynchronous pipelines instead of blocking waits

If a processing step depends on the result of another step, express the dependency in the pipeline. Do not hold a worker merely waiting for a child task to be scheduled.

### 6.1. Use thenCompose instead of join inside a continuation

Pattern to avoid:

```java
CompletableFuture<Data> loaded =
        CompletableFuture.supplyAsync(this::load, executor);

CompletableFuture<Result> result = loaded.thenApply(data -> {
    return CompletableFuture
            .supplyAsync(() -> enrich(data), executor)
            .join(); // Chặn worker.
});
```

Composition pattern:

```java
CompletableFuture<Data> loaded =
        CompletableFuture.supplyAsync(this::load, ioExecutor);

CompletableFuture<Result> result =
        loaded.thenCompose(data ->
                CompletableFuture.supplyAsync(
                        () -> enrich(data), ioExecutor));
```

`thenCompose` chains a stage returning a `CompletionStage` into the outer pipeline. The worker finishes the current stage and returns to the executor; the pipeline only marks the result complete when the next stage completes. There is no need to hold a worker blocked waiting on the child task.

### 6.2. Distinguish thenApply and thenApplyAsync

- `thenApply(fn)` runs the continuation per completion rules of the preceding stage; it may run on the thread completing the preceding stage.
- `thenApplyAsync(fn, executor)` schedules the continuation asynchronously on the specified executor.
- `thenCompose(fn)` flattens nested stages, avoiding results of type `CompletableFuture<CompletableFuture<T>>`.
- `thenComposeAsync(fn, executor)` schedules the function producing the next stage on the specified executor.

Explicitly choose executors for CPU-bound or blocking tasks. Do not default to the common pool for every workload without understanding its characteristics and limits.

### 6.3. Example pipeline separating I/O and CPU

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;

final class OrderPipeline {
    private final ExecutorService ioExecutor;
    private final ExecutorService cpuExecutor;

    OrderPipeline(
            ExecutorService ioExecutor,
            ExecutorService cpuExecutor) {
        this.ioExecutor = ioExecutor;
        this.cpuExecutor = cpuExecutor;
    }

    CompletableFuture<String> process(String orderId) {
        return CompletableFuture
                .supplyAsync(() -> loadOrder(orderId), ioExecutor)
                .thenCompose(order ->
                        CompletableFuture.supplyAsync(
                                () -> loadCustomer(order.customerId()),
                                ioExecutor)
                                .thenApplyAsync(
                                        customer -> render(order, customer),
                                        cpuExecutor));
    }

    private Order loadOrder(String id) {
        return new Order(id, "customer-1");
    }

    private Customer loadCustomer(String id) {
        return new Customer(id);
    }

    private String render(Order order, Customer customer) {
        return order.id() + ":" + customer.id();
    }

    record Order(String id, String customerId) {}
    record Customer(String id) {}
}
```

In the example, each stage returns a result or chains the next stage. No worker calls `get()` or `join()` to wait on a child task. I/O and CPU have separate executors so one group of tasks cannot easily consume all capacity of the other group.

This is an illustrative skeleton; the application owning the two executors must shut them down according to lifecycle. If `loadOrder` or `loadCustomer` calls a remote API, timeouts and downstream concurrency limits are still required.

## 7. Separating executors by work type and dependency domain

Another remedy is not sharing a single pool for every kind of task.

For example:

- `cpuExecutor` for CPU-bound computation.
- `ioExecutor` for blocking I/O tasks.
- `databaseExecutor` for database-dependent work, with limits matching the connection pool.
- `scheduler` for scheduled tasks, avoiding letting a long-blocking task tie up the scheduler thread.

Separating pools establishes execution capacity boundaries. If an I/O task blocks for long, it does not consume all workers dedicated to CPU computation. However, if pools call each other and block waiting in a cycle, starvation can still occur.

### 7.1. Pool configuration needs limits

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ExecutorService cpuExecutor =
        Executors.newFixedThreadPool(
                Runtime.getRuntime().availableProcessors());

ExecutorService ioExecutor =
        new ThreadPoolExecutor(
                8,
                32,
                30,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(200),
                new ThreadPoolExecutor.AbortPolicy());
```

Numbers are only examples. CPU worker counts typically tie to CPU capacity; I/O pools need to weigh latency, connection limits, and downstream requests. Do not choose counts solely based on how many threads the machine can create.

### 7.2. Avoiding cycles across executors

Separating executors does not help if:

- Tasks in pool A block waiting for tasks in pool B.
- Tasks in pool B in turn block waiting for tasks in pool A.
- All workers in both pools get held by cross-waiting tasks.

You still must draw the dependency graph and eliminate wait cycles. Asynchronous composition usually solves the problem better than merely adding more pools.

## 8. When synchronous waiting is unavoidable: bound and guard wait points

Some legacy APIs or libraries only provide synchronous results. If blocking is unavoidable, ensure the pool has independent execution capacity for the awaited work.

Principles:

1. Do not block a worker waiting for a child task needing the same pool if all workers can become occupied.
2. Set timeouts on wait operations, remembering that a timeout does not automatically cancel the task.
3. Limit concurrent parent tasks so they cannot occupy all workers.
4. Separate the executor for child tasks if dependencies and lifecycle allow.
5. Do not hold locks, semaphore permits, or connections while waiting on another task that may need that resource.
6. Define cancellation and cleanup on timeout.
7. Track which tasks are waiting and which tasks must run to release waits.

Timeouts help the system escape indefinite waiting if callers react properly; they do not fix dependency cycles on their own. If after timeout the parent task continues blocking elsewhere, or the child task keeps running and holding resources, the problem remains.

### 8.1. Is CallerRunsPolicy a cure?

`CallerRunsPolicy` can cause rejected tasks to run immediately in the submitting thread. In some nested-submission scenarios, this lets the child task be executed by the waiting worker itself rather than sitting in the queue.

However, do not treat this as a general solution:

- The caller may hold a lock that the child task needs.
- The child task may submit further tasks and continue blocking.
- CallerRuns can cause deep recursion or prolong request thread latency.
- When the executor shuts down, the standard policy does not run rejected tasks.
- It changes the executing thread and can break thread-affinity assumptions.

Only use CallerRuns when running tasks in the caller has been proven safe and compatible with the contract.

## 9. Blocking I/O and downstream resource limits

Even without nested tasks, a pool can run dry if all workers wait on an external system simultaneously.

For example:

- 32 workers all waiting for HTTP responses while upstream hangs.
- All workers holding database connections while queries wait on locks.
- Workers holding semaphore permits and then waiting on another task needing a permit.
- A slow dependent service causing worker hold time to spike sharply.

Measures:

- Set connect timeouts, request timeouts, and overall deadlines.
- Use connection pools with appropriate limits.
- Limit concurrency to downstream with semaphores or bulkheads.
- Isolate pools by resource domain so one slow dependency does not consume all system workers.
- Use circuit breakers/admission control if aligned with architecture.
- Release connections, permits, and locks as soon as possible.

**Increasing thread count does not create additional database connections or processing capacity for external services.** If downstream only allows 20 concurrent requests, raising workers to 500 can worsen contention and backlog.

## 10. Virtual threads: lowering thread-blocking cost, not erasing dependency deadlocks

Java 21 made virtual threads an official feature. For workloads with many blocking I/O operations, virtual thread-per-task can reduce the need to keep a large number of platform workers.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor()) {

    Future<String> future = executor.submit(() -> callRemoteService());
    String response = future.get();
}
```

A virtual thread can block without tying up a platform thread in the way a platform-thread pool does for many supported blocking operations. However, they do **not** solve all forms of resource exhaustion:

- Database connections remain finite.
- Downstream APIs still have quotas and latency.
- Locks or semaphores can still form dependency cycles.
- A task can wait indefinitely if the dependency fails to respond.
- Creating too many tasks still consumes heap, sockets, buffers, and other resources.

### 10.1. Nested submit on a virtual-thread-per-task executor

If each task has its own virtual thread, a parent blocking for a child does not necessarily exhaust a fixed set of platform workers. However, the parent still retains stack, objects, and may hold locks/connections/permits while waiting. If the child needs a resource held by the parent, a resource deadlock still occurs.

Virtual threads make waiting cheaper in many cases; they do not make dependency cycles valid. Composition or task structures with clear lifecycles should still be used.

### 10.2. Do not use virtual threads like a platform-thread pool

Virtual threads are designed on a thread-per-task model. Do not create a small pool of virtual threads and use it like reused platform workers. If resources need limiting, limit the actual resources with admission control or semaphores, rather than using virtual thread count as a substitute limit.

## 11. Timeout, cancellation, and shutdown

When tasks get stuck due to dependencies, timeouts are an important safeguard, yet must be used with their true meaning.

| Mechanism | What it does | What it does not guarantee |
| --- | --- | --- |
| `Future.get(timeout, unit)` | Limits how long the caller waits for a result | Does not auto-cancel the task |
| `Future.cancel(true)` | Requests cancellation and can interrupt the running thread | Does not forcibly terminate the task |
| `CompletableFuture.orTimeout(...)` | Completes the future exceptionally on expiration | Does not necessarily stop background computation |
| `ExecutorService.shutdown()` | Stops accepting new tasks, lets accepted tasks run | Does not interrupt running tasks |
| `ExecutorService.shutdownNow()` | Attempts to interrupt workers and returns unstarted tasks | Does not guarantee tasks ignoring interrupts stop |

If a parent task is cancelled, determine whether child tasks should be cancelled. Cancelling a parent Future does not automatically cancel child Futures submitted independently. The task-owning component must manage relationships and propagate cancellation by policy.

Do not hold workers indefinitely waiting on a dependency that may never finish. Every external wait point should have a deadline or recovery policy.

## 12. Diagnosing starvation in production

### 12.1. Signals from metrics

Useful metrics of `ThreadPoolExecutor`:

```java
int poolSize = executor.getPoolSize();
int active = executor.getActiveCount();
int queued = executor.getQueue().size();
long completed = executor.getCompletedTaskCount();
long submitted = executor.getTaskCount();
```

Signs requiring investigation:

- `active` near `poolSize` for an extended period.
- Queue depth and queue age rising continuously.
- `completedTaskCount` barely increasing while the queue holds many tasks.
- Low CPU yet workers all in WAITING/TIMED_WAITING.
- Rejections rising as the pool hits maximum and the queue fills.
- Latency spiking sharply even as throughput drops.

These values are observational figures and can change concurrently while being read. They do not prove deadlock by themselves; combine with thread dumps and traces.

### 12.2. Reading thread dumps

When suspecting starvation, capture a thread dump while the system is stuck and look for:

- Multiple workers of the same pool all at `Future.get()`, `CompletableFuture.join()`, or `LockSupport.park()`.
- Stack traces showing workers running parent tasks or callbacks waiting for results.
- Queue containing child tasks with no worker executing them.
- Workers all waiting on a semaphore, connection pool, or I/O endpoint.
- Lock cycles in the `Found one Java-level deadlock` section (if monitor deadlock is detected).

A worker in WAITING does not prove an error by itself; idle workers can also wait on the queue. Look at full stacks, queue state, active count, and task relationships.

### 12.3. Tracing parent-child relationships

Attach correlation IDs or task IDs to trace/log context to determine:

- Who submitted the parent task?
- Which child tasks did the parent task create?
- Which Future is the parent task waiting on?
- Which executor's queue or worker is holding the child task?
- Which resources are held during the wait?

Thread names only help identify workers. Tracing or structured logging lets you see the dependency graph among tasks.

## 13. Anti-patterns and fixes

| Anti-pattern | Risk | Fix direction |
| --- | --- | --- |
| Worker submits child to the same pool and calls `get()` | Thread-starvation deadlock | Use `thenCompose`, continuations, or a separate executor |
| Calling `join()` in a callback running on the same pool | Still blocks worker | Chain `CompletionStage` asynchronously |
| All workers wait on I/O without timeouts | Pool drains even without nested tasks | Timeouts, bulkheads, downstream limits |
| Increasing `maximumPoolSize` while keeping an unbounded queue | Pool usually still won't exceed core | Understand enqueue algorithm; also fix dependencies |
| Creating a new pool per request | Threads and queues grow uncontrollably | Reuse executors with clear lifecycles |
| Holding locks/connections while awaiting Future | Resource-based dependency cycle | Release resources before waiting or change flow |
| Using CallerRunsPolicy as a cure-all for starvation | Caller can block or hold locks | Use only when proven safe |
| Timing out and abandoning Future | Task keeps running and holding resources | Cancel appropriately, track termination and cleanup |
| Cancelling parent yet forgetting child | Child tasks continue running in background | Manage cancellation propagation |
| Monitoring only queue size | Misses blocked workers or task age | Track active, completed, queue age, stacks, and traces |

## 14. Self-assessment exercises

### Exercise 1. Single-worker pool

A `newSingleThreadExecutor()` runs a parent task. The parent task submits a child task to the same executor and calls `get()`. Why does the child task not run?

**Answer:** The sole worker is occupied by the parent task while waiting. The child task sits in the queue with no idle worker to execute it. This is thread-starvation deadlock.

### Exercise 2. Four-worker pool

Four parent tasks run concurrently on a four-worker pool. Each task submits a child task and waits. Can the system get stuck?

**Answer:** Yes. If all four workers are held by parent tasks and the child tasks need the same pool, all child tasks sit waiting in the queue. No idle worker remains.

### Exercise 3. Increasing queue capacity

Does replacing queue capacity 10 with an unbounded queue solve nested submit-and-wait?

**Answer:** No. A larger queue only holds more child tasks; it does not release waiting workers. With an unbounded queue, `ThreadPoolExecutor` usually does not grow workers beyond core because enqueueing always succeeds.

### Exercise 4. Switching get to join

A callback replaces `future.get()` with `future.join()`. Does starvation disappear?

**Answer:** No. Both block the current thread until the result completes (or fails). Asynchronous composition is needed instead of switching blocking wait APIs.

### Exercise 5. Separating executors

Parent tasks run on pool A, child tasks run on pool B. Can you assert deadlock is impossible?

**Answer:** No. This avoids parents occupying workers of the same pool as children, yet there can still be a cycle where A waits for B and B waits for A, or both wait for a shared lock/connection/permit.

### Exercise 6. Future timeout

Main calls `future.get(1, SECONDS)` and catches `TimeoutException`. Does the background task automatically stop?

**Answer:** No. The caller merely timed out waiting. You must decide whether to call cancel, propagate a deadline, or let the task continue per contract.

### Exercise 7. Virtual threads

Does using `newVirtualThreadPerTaskExecutor()` eliminate all deadlock risks?

**Answer:** No. It lowers the risk of exhausting platform workers from blocking, yet dependency cycles through locks, semaphores, connections, or task logic can still occur. Downstream resources still require limits.

## 15. Design and review checklist

Before putting an asynchronous pipeline into production:

1. Draw the dependency graph across parent tasks, child tasks, and executors.
2. Find every call to `Future.get()` or `CompletableFuture.join()` inside workers/callbacks.
3. Check whether a waiting task needs the current executor itself to run.
4. Do not hold locks, permits, or connections while waiting on a dependent task that may need that resource.
5. Prefer `thenCompose`/continuations over nested submit-and-wait.
6. Separate executors by CPU, I/O, or resource domain when isolation is needed.
7. Set timeouts/deadlines on I/O and external dependencies.
8. Set concurrency limits by downstream capacity, not by arbitrary maximum thread counts.
9. Define cancellation propagation from parent tasks to child tasks.
10. Measure active workers, queue depth, queue age, completed count, rejections, and wait times.
11. Capture thread dumps when symptoms appear and inspect stacks of blocked workers.
12. Test small pools, saturation, nested submission, shutdown, and slow dependencies.
13. When using virtual threads, still manage resources and dependency cycles.
14. Confirm all executors are shut down properly by lifecycle.

## 16. References

- [Java SE 25 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): task acceptance algorithm, workers, queue, and rejection.
- [Java SE 25 API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit, Future, shutdown, and lifecycle.
- [Java SE 25 API — CompletableFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html): composition, continuation, async execution, timeout, and cancellation.
- [Java SE 25 API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): waiting for results, timeout, and cancellation.
- [Java SE 25 API — Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html): executor factories, including virtual thread-per-task executor.
- [Java SE 25 API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): limiting resource access via permits.
- [Java SE 25 API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): platform threads, virtual threads, and interrupts.

**Takeaway:** A thread pool can exhaust workers when running tasks block waiting for other tasks needing that same pool. Increasing the queue or worker count can only delay the issue. Eliminate nested submit-and-wait with asynchronous composition, separate executors by work domain when needed, set timeouts and downstream resource limits, and use metrics/thread dumps to verify the system keeps making progress.
