# Avoiding Blocking Execution Threads Needed to Complete Dependent Tasks

In a dataflow pipeline, a task may need a result from another task before continuing. If a running task calls `get()`, `join()`, `await()`, or a similar blocking operation, its execution thread must pause until the completion condition is met.

Waiting is not always wrong. The problem arises when the waiting task occupies **the very worker pool needed to execute the dependent task**. If all workers are held by waiting tasks, the tasks capable of unblocking them remain stuck in the queue unable to run. The system can stop making progress even when the dependency graph has no cycles.

This phenomenon is commonly called **thread starvation** or **thread-pool starvation**. If tasks wait on one another in a resource/dependency cycle, the system can fall into **deadlock**. The two issues are related but not identical.

This lesson belongs to the **Scheduling** chapter of the `DATAFLOW_PROGRAMMING` module. The focus is keeping workers available for tasks that advance the graph, structuring dependencies asynchronously, isolating blocking I/O, and setting appropriate resource limits.

## 1. A Small Example of Thread-Pool Starvation

Suppose an executor has only one worker. A parent task enters the pool first; while running, it spawns a child task on the same pool and waits for the child's result:

```mermaid
sequenceDiagram
    participant Q as Queue
    participant W as Single worker
    participant C as Child task
    Q->>W: Run Parent
    W->>Q: Submit Child
    Note over Q: Child waits in queue
    W->>W: Parent calls get() and blocks
    Note over W,C: No worker left to run Child
```

Sequence of events:

1. Parent occupies the sole worker.
2. Parent submits Child to the same executor.
3. Child is placed in the queue because the worker is busy.
4. Parent calls `child.get()` and holds the worker in a waiting state.
5. Child cannot run because no idle worker remains.
6. Parent cannot finish until Child runs.

This is a classic example of starvation caused by blocking a worker needed for a dependent task. In a pool with N workers, if N parent tasks simultaneously occupy all N workers and each waits on a child sitting in the queue, the exact same situation occurs.

**Key takeaway:** the logical graph may simply be Parent → Child, completely acyclic. Yet scheduling resources are exhausted by waiting tasks. Therefore, checking that a DAG is acyclic is insufficient; one must also examine the relationship between tasks, worker pools, and the resources they share.

## 2. Distinguishing Deadlock, Starvation, and Slow Tasks

| Phenomenon | Primary Cause | Typical Symptoms |
|---|---|---|
| **Deadlock** | A group of tasks hold resources and wait on each other in a cycle | Wait-for graph has a cycle; tasks cannot progress without intervention |
| **Thread-pool starvation** | Pool workers are all held by waiting tasks; tasks that could unblock them sit in the queue | Pool fully active, queue has pending tasks, workers mostly waiting |
| **Slow dependency** | External service, DB, or dependent task responds slowly | Some workers wait long; pool may still have idle workers and queue grows gradually |
| **CPU saturation** | CPU work exceeds processing capacity | Workers mostly RUNNABLE, high CPU, growing queue |
| **Resource exhaustion** | Connections, memory, file descriptors, or quotas exhausted | Rejections, timeouts, GC, allocation failures, or waits to acquire resources |

Thread-pool starvation can look like deadlock: the system stops processing without necessarily having a logical wait cycle. If a worker is freed or extra suitable workers are added, waiting tasks can resume.

Conversely, increasing worker counts is not a lasting fix for genuine deadlock. While a dependency cycle exists, growing the pool only postpones the stall.

## 3. Why Is Synchronous Waiting Inside a Worker Dangerous?

A worker is a finite resource. While executing a task, it cannot run another task on the same thread. When a task calls a blocking method, the thread remains occupied without doing useful work.

Anti-pattern example:

```java
ExecutorService pool = Executors.newFixedThreadPool(4);

Future<String> parent = pool.submit(() -> {
    Future<String> child = pool.submit(() -> loadData());
    return child.get(); // Parent holds the worker while waiting for Child.
});
```

If four Parents start first and each submits a Child and calls `get()`, all four workers can become tied up. The four Children stay in the queue and cannot start.

Blocking calls to watch out for:

- `Future.get()` and `CompletableFuture.get()`.
- `CompletableFuture.join()` when the result is not yet complete.
- `CountDownLatch.await()`, `Semaphore.acquire()`, and `BlockingQueue.take()`.
- `Thread.sleep()` used to wait for a condition or another task.
- Synchronous I/O, blocking HTTP/DB calls, or slow file reads.
- `synchronized` blocks or locks when another thread needs the lock to finish a dependency.

Not every call to these APIs causes a failure. The question to ask is: **does the waiting thread belong to the pool that the dependency needs in order to run?**

For instance, the main thread calling `future.join()` after launching a pipeline is usually acceptable in a simple CLI program. Placing that same `join()` inside a worker of a small pool, while the future depends on queued tasks in that very pool, can cause starvation.

## 4. Expressing Dependencies via Completion Instead of Blocking

With `CompletableFuture`, describe subsequent steps using chaining combinators. The runtime triggers callbacks only when dependencies finish; workers never need to stay blocked waiting for results.

```mermaid
flowchart LR
    A["Load customer"] --> C["Combine / Decide"]
    B["Check stock"] --> C
    C --> D["Return result"]
```

Instead of:

```java
Customer customer = customerFuture.get();
Stock stock = stockFuture.get();
return decide(customer, stock);
```

Write:

```java
CompletableFuture<String> decision =
        customerFuture.thenCombine(
                stockFuture,
                (customer, stock) -> decide(customer, stock)
        );
```

Commonly used APIs:

| API | Meaning | When to Use |
|---|---|---|
| `thenApply(fn)` | Transform one future's value into a new value | Short, synchronous next step |
| `thenApplyAsync(fn, executor)` | Run transformation on specified executor | CPU-bound callbacks or pool isolation |
| `thenCompose(fn)` | Chain a step returning another future, avoiding nested futures | Next step itself performs I/O or async work |
| `thenCombine(other, fn)` | Combine results of two independent futures | Two-branch fan-in |
| `allOf(futures...)` | Future completes when all input futures complete | Wait for a group of tasks before aggregation |
| `whenComplete(fn)` | Observe result or error without changing value | Logging, metrics, cleanup |
| `handle(fn)` | Transform both success and failure outcomes | Deliberate state mapping or recovery |

### thenApply and thenCompose Are Different

If the transformation function returns a regular value, use `thenApply`. If it returns another `CompletableFuture`, use `thenCompose` to chain the dependency:

```java
CompletableFuture<Profile> profile =
        userIdFuture.thenCompose(userId -> fetchProfileAsync(userId));
```

Using `thenApply` here produces a nested type:

```text
CompletableFuture<CompletableFuture<Profile>>
```

That is a nested future, usually not what we want when constructing a dependency pipeline.

## 5. Java 17 Example: Two Independent Branches and One Convergence Step

The following example executes two independent operations on an I/O executor, then combines the results on a CPU executor. Only the `main` thread waits for the final outcome; workers never block one another waiting on child tasks.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class NonBlockingDependencyDemo {
    record Customer(String id, boolean active) {}
    record Stock(String sku, int available) {}

    static Customer loadCustomer(String id) {
        pause(120);
        return new Customer(id, true);
    }

    static Stock checkStock(String sku) {
        pause(180);
        return new Stock(sku, 4);
    }

    static String decide(Customer customer, Stock stock) {
        if (!customer.active()) {
            return "Rejected: inactive customer";
        }
        return stock.available() > 0
                ? "Order accepted"
                : "Rejected: out of stock";
    }

    static void pause(long millis) {
        try {
            Thread.sleep(millis); // Only simulates blocking I/O.
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Task interrupted", ex);
        }
    }

    public static void main(String[] args) {
        ExecutorService ioPool = Executors.newFixedThreadPool(4);
        ExecutorService cpuPool = Executors.newFixedThreadPool(
                Math.max(1, Runtime.getRuntime().availableProcessors())
        );

        try {
            CompletableFuture<Customer> customer =
                    CompletableFuture.supplyAsync(
                            () -> loadCustomer("KH-42"), ioPool);

            CompletableFuture<Stock> stock =
                    CompletableFuture.supplyAsync(
                            () -> checkStock("SP-01"), ioPool);

            CompletableFuture<String> decision =
                    customer.thenCombineAsync(
                            stock,
                            NonBlockingDependencyDemo::decide,
                            cpuPool
                    );

            // Wait at program boundary without occupying workers of either pool.
            System.out.println(decision.join());
        } finally {
            ioPool.shutdown();
            cpuPool.shutdown();
        }
    }
}
```

Save as `NonBlockingDependencyDemo.java`, run `javac NonBlockingDependencyDemo.java` then `java NonBlockingDependencyDemo` (Java 17 or later). The output is:

```text
Order accepted
```

In this example:

- `loadCustomer` and `checkStock` are independent and can run concurrently on `ioPool`.
- `thenCombineAsync` runs only when both futures complete successfully.
- `decide` runs on `cpuPool`, avoiding holding I/O workers while waiting.
- `decision.join()` runs on the main thread. It does not occupy a worker needed by input futures to finish.

`pause()` uses `Thread.sleep` to simulate slow I/O, not as a pattern for real I/O. In production apps, prefer async clients where available; if a library only supports blocking I/O, isolate calls into a dedicated blocking pool and cap request counts.

## 6. Using thenCompose for Sequential Async Dependencies

Sometimes step B can start only after A returns a key or identifier. This is a sequential dependency, yet still needs no thread held waiting:

```java
CompletableFuture<Order> order =
        fetchOrderAsync(orderId);

CompletableFuture<Payment> payment =
        order.thenCompose(value ->
                fetchPaymentAsync(value.paymentId()));

CompletableFuture<Receipt> receipt =
        payment.thenCompose(value ->
                createReceiptAsync(value));
```

This chain represents:

```mermaid
flowchart LR
    A["Fetch order"] --> B["Fetch payment"]
    B --> C["Create receipt"]
```

B starts only when A completes and supplies `paymentId`; C starts only when B completes. No thread sits idle waiting while dependencies execute.

If a step fails, the error propagates downstream per `CompletableFuture` rules. `exceptionally`, `handle`, or `whenComplete` can recover or observe errors, without turning every error into a fake success value. Distinguish retryable errors, data errors, and business errors.

## 7. Separating Pools by Workload Type

A single pool shared across all tasks is easily monopolized by one workload type:

- CPU-bound tasks need CPU time and usually should not have far more workers than available cores.
- Blocking I/O can hold threads for a long time waiting on network or database responses.
- Schedulers/event loops must run short callbacks and never execute blocking calls.
- Partitioned stateful work may need affinity or per-key ordering.

A common architecture:

```mermaid
flowchart TD
    S["Incoming events"] --> E["Event loop / dispatcher"]
    E --> I["Bounded I/O executor"]
    E --> C["CPU executor"]
    I --> M["Completion stage"]
    C --> M
    M --> N["Next dataflow node"]
```

Separating pools stops blocking I/O from stealing workers from CPU tasks or schedulers. However, each pool still needs bounded capacity and queues. Creating multiple pools with unbounded queues merely scatters where starvation or memory exhaustion occurs.

| Workload Group | Organization | What to Avoid |
|---|---|---|
| CPU-bound transforms | Pool sized near suitable core count | Spawning too many threads, increasing contention |
| Blocking I/O | Separate pool with concurrency limit and timeouts | Running on event loops or uncontrolled common pools |
| Event loop | Short, non-blocking callbacks | `get()`, `join()`, sync I/O, long locks |
| Scheduler timers | Short callbacks to trigger tasks | Running heavy work directly on timer threads |
| Stateful partitions | Clear worker/partition ownership | Unordered concurrent updates for the same key |

### Why Avoid Using the Common Pool by Default for Blocking I/O?

`CompletableFuture.supplyAsync(...)` without an executor argument typically uses `ForkJoinPool.commonPool()`. The common pool suits some async/CPU-bound work, but submitting many blocking calls there ties up workers and impairs other tasks.

Specify executors explicitly when workload characteristics and wait times are known. With `ForkJoinPool`, `ManagedBlocker` can notify the pool of blocking operations so the runtime considers compensating workers; however, this is not a license to block arbitrarily. Using async APIs or isolating blocking work remains better.

## 8. What If Synchronous Waiting Is Unavoidable?

Some legacy libraries or APIs offer only synchronous calls. In such cases, blocking cannot always be eliminated completely. Place it behind a dedicated, bounded resource boundary:

1. **Never wait on a child on the same small pool** that the child needs to execute.
2. Use a dedicated executor for blocking I/O or legacy tasks.
3. Set timeouts on I/O, connection acquisition, and queue waits.
4. Bound concurrency so database connections or external services are not exhausted.
5. Never block event loops, scheduler threads, or critical callback workers.
6. Propagate cancellation and interruption when callers no longer need results.
7. Measure wait times and blocked worker counts.

If `Future.get()` is unavoidable, ensure the dependency runs on an independent resource with adequate capacity and no wait cycles. Increasing pool size is only temporary pressure relief; it does not replace dependency analysis.

### Virtual Threads in Java 21+

Java 21 provides virtual threads and `Executors.newVirtualThreadPerTaskExecutor()`, letting many blocking tasks be written in sequential style with lower thread overhead in many scenarios. This is a helpful option when integrating blocking libraries.

However, virtual threads **do not create more CPUs, database connections, network capacity, or external API quotas**. Nor do they fix dependency cycles or queue bounds automatically. External resource limits and in-flight task counts must still be enforced. The Java 17 example in this lesson does not use virtual thread APIs.

## 9. ForkJoinPool and ManagedBlocker

`ForkJoinPool` uses work stealing to distribute small tasks across workers. It excels at decomposable computations with minimal blocking. If a worker blocks on an operation unknown to the pool, effective parallelism can drop.

Java provides `ForkJoinPool.ManagedBlocker` to describe potentially blocking operations. The pool may spawn or activate compensating workers under certain conditions to maintain target parallelism. Still:

- Compensation is bounded and depends on configuration/runtime.
- It does not resolve lock deadlocks or dependency cycles.
- It does not increase database/network capacity.
- It does not replace backpressure and in-flight limits.

Whenever possible, separate blocking I/O from fork/join compute pools. Use `ManagedBlocker` only when integrating blocking operations into fork/join workloads is genuinely necessary and its limits are understood.

## 10. Reactive Streams: Do Not Block Event Loops or Hide Queues

In Reactive Streams, publishers emit `onNext` according to subscriber demand granted via `request(n)`. Subscriber callbacks often execute on threads managed by the publisher or scheduler. If a callback runs blocking I/O or `future.join()`, the emitting thread can be held and stall the entire stream.

A safe design needs:

- Short, non-blocking callbacks.
- Offloading blocking I/O onto a separate bounded scheduler/executor.
- Requesting additional demand only when downstream has capacity.
- Bounding offloaded-but-incomplete tasks.
- Avoiding dumping every event into an unbounded queue and immediately calling `request(1)`.
- Preserving order if business rules require per-key ordering.

**Offloading is not backpressure.** If each `onNext` spawns a future pushed onto an unbounded executor queue, the event loop might not block, yet memory still grows. Combine offloading with bounded concurrency, bounded pending work, and demand tied to completion capacity.

## 11. Timeouts and Cancellation Do Not Free Every Resource Automatically

Setting a timeout on a future lets the caller stop waiting after a deadline, yet background work may keep running if the API or client lacks true cancellation support.

For example, a client-side HTTP timeout does not prove the server stopped processing. If the caller retries right away, two operations may execute concurrently. For commands with side effects, use idempotency keys or transactions to prevent duplicate execution.

When cancelling a pipeline, consider:

1. Stopping acceptance of new work.
2. Propagating cancellation to dependencies that support it.
3. Interrupting blocking tasks where appropriate.
4. Waiting for in-flight tasks to finish or stop within a timeout.
5. Releasing connections, buffers, and state.
6. Recording uncommitted outcomes for safe recovery/replay.

Do not use `Thread.stop()` to halt workers; it can leave shared state inconsistent.

## 12. Diagnosing Starvation from Metrics and Thread Dumps

Notable warning signs:

- `activeCount` stays at or near maximum pool size for extended periods.
- Pending task queues grow while throughput hovers near zero.
- Thread dumps show many workers in `WAITING` or `TIMED_WAITING`.
- Stack traces repeatedly pause at `Future.get`, `CompletableFuture.join`, `CountDownLatch.await`, or blocking I/O.
- Dependent tasks are submitted yet have no worker to run on.
- P95/P99 latency spikes even when CPU usage is low.

Investigation steps:

1. Capture thread dumps while the system is stalled.
2. Group workers by stack trace to spot common blocking calls.
3. Inspect executor queues and pending tasks.
4. Identify which future/lock/resource each worker is waiting on.
5. Locate the task that can complete that dependency and the executor it needs.
6. Determine whether a wait cycle exists or the pool is simply exhausted.
7. After fixing, load-test with more parent tasks than workers to confirm progress continues.

Never diagnose starvation from low CPU alone. Queue depths, worker states, stack traces, and executor relationships reveal the root cause.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Parent submits child to same pool and calls `get()` | Workers held; children have no worker to run | Chain dependencies via `thenCompose` or `thenCombine` |
| All workers wait on a latch decremented by a task on the same pool | Thread-pool starvation | Do not hold workers while waiting; separate coordinator and workers |
| Blocking I/O on event loop | Blocks handling of other events | Offload to a bounded I/O executor |
| Blocking I/O on common pool | Starves shared workers | Specify dedicated executors |
| Fixed pool with unbounded queue | Pending tasks grow until memory exhausts | Bounded queues and admission control |
| Growing pool size for every stall | Shifts bottleneck to DB/network or hides cycles | Identify the actual blocked resource |
| Offloading all events to an unbounded queue | Hidden queue grows even if callback does not block | Limit pending work and demand |
| Timing out without cancelling/idempotency | Old tasks keep running; retries duplicate side effects | Cancellation, idempotency, and background task tracking |
| Shrinking workers while tasks hold state | Lost progress or duplicate processing | Drain, checkpoint, and hand off state |

## 14. Process for Designing a Safe Scheduler

When designing a node or executor, answer:

1. Can this task wait synchronously? If so, on I/O, locks, queues, or dependent tasks?
2. Which executor will run the task needed to unblock it?
3. If all workers in this executor wait simultaneously, is there still a path for dependencies to run?
4. Can waiting relations be rewritten as `thenApply`, `thenCompose`, `thenCombine`, or callbacks?
5. If blocking is unavoidable, are there dedicated pools, timeouts, and concurrency limits?
6. What are the max pending queue and in-flight task limits?
7. When the queue is full, does the system wait, reject, backpressure, or spill durably?
8. Are there lock or dependency cycles? Can cancellation propagate to involved steps?
9. Do metrics and thread dumps suffice to identify what workers are waiting on?

A helpful rule: **workers should perform work that advances the graph, then return execution control to the scheduler**. If a worker simply sits waiting on another task in the same pool, rethink how the dependency is expressed.

## 15. Practice Exercise

A service has an `ExecutorService` with 4 workers. Each request runs a Parent task. Parent submits a Child task to the same executor and calls `child.get()`. During peak hours, 4 Parents run concurrently while Child tasks wait in the queue.

**Questions:**

1. Why can throughput drop to 0 even with tasks sitting in the queue?
2. Is this necessarily a deadlock caused by a logical dependency cycle?
3. What is the benefit of replacing `get()` with `thenApply` or `thenCompose`?
4. If Child performs blocking I/O, which executor should be used?
5. Why is resizing the pool from 4 to 16 workers not a fundamental fix?
6. In Reactive Streams, what is the risk if an `onNext` callback calls `join()` on a future that must run on the same event loop?

**Suggested Answers:**

1. All four workers are held waiting by Parents; Children remain in the queue with no idle worker to start them.
2. Not necessarily. The Parent → Child graph can be acyclic; this is thread-pool starvation caused by worker exhaustion. Deadlock may occur if an additional resource/dependency cycle exists.
3. Completion stages register the next step and return the worker to the executor; dependencies run when ready without Parents holding threads while waiting.
4. Use a dedicated I/O executor with concurrency limits, timeouts, and bounded queues; prefer async I/O APIs where available.
5. Adding workers merely delays starvation until concurrent Parents rise further; it can also raise DB/network load and queue memory. Eliminate synchronous waiting or separate resources properly.
6. The event loop blocks; callbacks or dependencies needing the same event loop cannot run, stalling the event stream. Offload with bounds and manage demand properly.

### Takeaways

**Never hold a worker while waiting for a dependent task that needs that same worker pool to run.** Express dependencies via completion stages, separate CPU and blocking I/O pools, bound queues and concurrency, and keep event loops unblocked. When blocking APIs must be used, isolate them inside dedicated pools with explicit timeouts and capacity bounds; inspect thread dumps, queues, and wait-for graphs to distinguish starvation from genuine deadlock.
