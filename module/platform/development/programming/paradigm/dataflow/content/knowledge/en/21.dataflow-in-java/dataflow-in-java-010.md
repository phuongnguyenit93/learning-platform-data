# Managing Executors, Task Queues, and In-Flight Work

In a Java dataflow program, operators often run on multiple threads and may call external services asynchronously. If a source emits data faster than processing speed, tasks accumulate in queues or as incomplete requests. When work counts grow unbounded, the application can exhaust the heap, deplete connections, spike latency, and eventually stop accepting new data.

`Executor` decouples task submission from execution. `ExecutorService` manages worker lifecycles and provides shutdown, submission, and result tracking. `ThreadPoolExecutor` lets you control worker counts, queues, thread factories, and overload policies. However, limiting threads alone is not enough: tasks can pile up in queues or wait on I/O for a long time without occupying CPU.

This lesson addresses three operational questions:

1. How many tasks execute concurrently?
2. How many tasks may wait in queues or wait on dependencies?
3. When limits are reached, how does the system respond so upstream throttles, retries safely, or rejects data?

The goal is designing a pipeline with **bounded concurrency**, **bounded buffering**, and **explicit backpressure**. This provides the foundation for combining `CompletableFuture` or Reactive Streams without creating unbounded pending work.

## 1. Distinguishing Thread, Task, Queue, and In-Flight Work

These concepts are related, not synonymous:

| Concept | Meaning | Example |
| --- | --- | --- |
| Thread | JVM execution thread | Worker thread `dataflow-io-3` |
| Task | Unit of work submitted to an executor | Parse one event |
| Queue | Structure holding submitted tasks waiting for a worker | `ArrayBlockingQueue` |
| In-flight work | Work accepted but not yet completed | Running tasks, queued tasks, or calls awaiting service responses |
| Concurrency limit | Maximum operations allowed active simultaneously | Max 64 enrichment requests |
| Backpressure | Throttling signal when downstream cannot keep up | Lower demand or pause reading source |

One thread can execute many tasks sequentially over time. One task can launch multiple async requests. A request may have left its thread yet remain unfinished. Consequently, looking solely at active thread count fails to reveal total system load.

### A Pipeline Has Multiple Buffering Layers

```mermaid
flowchart LR
    S["Source"] --> Q1["Source / edge buffer"]
    Q1 --> E["Executor queue"]
    E --> W["Worker threads"]
    W --> R["Async requests in flight"]
    R --> D["Downstream service"]
```

If every layer keeps its own queue, total buffered work can far exceed the capacity of any single queue. For example, a source buffer holds 1,000 events, an executor queue holds 500 tasks, and an operator awaits 300 HTTP requests. Evaluate the pipeline's total admission budget rather than bounding just one queue.

### What Is In-Flight?

In this lesson, in-flight work refers to every unit of work admitted into a stage that has not yet reached a terminal state such as success, rejected, failed, or cancelled. Depending on architecture, it may include:

- Tasks waiting in an executor queue;
- Tasks actively executing on workers;
- I/O requests sent and awaiting responses;
- Completion stages waiting on another dependency;
- Messages received from a source not yet acknowledged/committed.

Define this explicitly per operator so metrics and limits neither undercount nor double-count.

## 2. Role of Executor and ExecutorService

`Executor` has a minimal contract: accept a `Runnable` to execute. Callers do not need to know whether the task runs on the current thread, a thread pool, or another mechanism.

```java
Executor executor = command -> new Thread(command).start();
executor.execute(() -> process(event));
```

This illustrates the abstraction, though it is unsuitable for production: each task spawns a new thread with no thread cap and no centralized lifecycle management.

`ExecutorService` extends the contract with:

- `submit`: submit a task and obtain a `Future`;
- `shutdown`: stop accepting new tasks while letting admitted tasks finish;
- `shutdownNow`: request termination and return unstarted tasks;
- `awaitTermination`: wait up to a timeout for termination;
- `invokeAll`/`invokeAny`: run task batches with corresponding semantics.

`ThreadPoolExecutor` is a configurable implementation:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    corePoolSize,
    maximumPoolSize,
    keepAliveTime,
    TimeUnit.SECONDS,
    workQueue,
    threadFactory,
    rejectionHandler
);
```

These parameters define minimum/maximum workers, idle reclaim time for excess workers, task queue, thread creation, and overload rejection behavior.

### Executors Are Lifecycle-Managed Resources

Executors are typically created at the application/composition root or at operator boundaries with clear lifecycles. Never create a new pool per event. Multiple operators can share a pool if they share load profiles and capacity cleanly; otherwise, separate pools so one workload cannot starve another.

## 3. In What Order Does ThreadPoolExecutor Admit Tasks?

With `ThreadPoolExecutor`, the standard task-admission sequence is:

1. If current worker count is below `corePoolSize` (even if workers are idle), attempt to start a new core worker for the task.
2. If core size is reached, attempt to insert the task into `workQueue`.
3. If the queue rejects the task, attempt to grow workers up to `maximumPoolSize`.
4. If no more workers can be created, invoke `RejectedExecutionHandler`.

```mermaid
flowchart TD
    A["execute(task)"] --> B{"workers < core?"}
    B -->|Yes| C["Start core worker"]
    B -->|No| D["Offer task to queue"]
    D --> E{"Queue accepted?"}
    E -->|Yes| F["Task waits in queue"]
    E -->|No| G{"workers < max?"}
    G -->|Yes| H["Start extra worker"]
    G -->|No| I["Reject task"]
```

This yields a crucial consequence: with an unbounded queue, the executor keeps enqueueing once core size is reached, never triggering growth toward `maximumPoolSize`. Setting a large `maximumPoolSize` does nothing to scale workers if the queue is unbounded.

### Core Pool and Maximum Pool

- `corePoolSize`: baseline workers maintained according to pool rules;
- `maximumPoolSize`: upper bound when the queue cannot accept tasks;
- `keepAliveTime`: duration excess workers above core size may remain idle before reclamation;
- `allowCoreThreadTimeOut(true)`: allows core workers to time out when idle, if appropriate.

`prestartAllCoreThreads()` eagerly starts core workers. This avoids thread creation latency on initial load bursts at the cost of consuming resources even when idle.

## 4. Sizing Pools by Workload Type

No single pool size suits every operator. Distinguish CPU-bound from I/O-bound workloads.

### CPU-Bound

CPU-bound tasks mainly compute, parse, encode, or transform. Having more threads than usable cores causes threads to compete for CPU and increases context switching.

A typical starting point is the number of cores allocated to the process, or close to it. You can test $N$ or $N+1$ depending on GC, brief blocking, and workload traits, then measure throughput and latency.

### I/O-Bound

I/O-bound tasks spend most of their time waiting on networks, databases, or files. Pools may need more workers than cores so one waiting task does not leave CPUs idle. A common heuristic:

\[
threads \approx cores \times \left(1 + \frac{wait\ time}{compute\ time}\right)
\]

This is only a starting point. If the database only sustains 40 concurrent requests, growing the pool to 500 threads will not speed up the database; it only increases queued requests and connection pressure.

### Separating Pools by Work Characteristics

| Pool | Workload | Limits to monitor |
| --- | --- | --- |
| CPU pool | Parse, validate, transform, aggregate | CPU utilization, task duration |
| Blocking I/O pool | JDBC, blocking SDKs, blocking file/network I/O | Connections, remote concurrency, queue wait |
| Scheduler | Timeouts, delayed retries, periodic tasks | Timer counts, task delays, scheduler saturation |
| Control-plane pool | Checkpoints, coordination, metadata | Prevent data tasks from starving control work |

You do not necessarily need a separate pool per operator. Split pools when workloads have differing profiles or SLAs and isolation yields clear benefits.

### Virtual Threads

Java 21 provides virtual threads and `Executors.newVirtualThreadPerTaskExecutor()` for blocking I/O workloads. Virtual threads reduce the cost of waiting threads compared to platform threads, yet do not grant external services extra capacity and do not automatically limit in-flight requests.

When using virtual threads, still enforce admission/concurrency limits matching databases, APIs, or target resources. Never treat large virtual-thread counts as a reason to drop bounded queues or bulkheads.

## 5. Queues: Bounded and Unbounded Buffers

A queue decouples submission rate from worker processing rate. It absorbs short bursts, yet cannot resolve sustained input rates exceeding output rates.

### Common Queue Types

| Queue | Characteristics | When to consider |
| --- | --- | --- |
| `ArrayBlockingQueue` | Fixed capacity, contiguous array | When bounded queue and predictable memory are needed |
| `LinkedBlockingQueue(capacity)` | Linked nodes, capacity-boundable | Bounded queue accepting per-node allocation overhead |
| `LinkedBlockingQueue()` | Huge default capacity (`Integer.MAX_VALUE`) | Avoid as an unbounded buffer in uncontrolled workloads |
| `SynchronousQueue` | Stores zero elements; direct handoff | `offer` fails if no consumer waits; executor spawns worker or rejects |
| `PriorityBlockingQueue` | Ordered by priority, no default finite bound | Priority scheduling, requires manual admission control |

### Why Unbounded Queues Are Dangerous

Suppose a source produces 2,000 tasks/second while the executor processes 1,200 tasks/second. The queue grows by about 800 tasks every second. After 10 minutes, nearly 480,000 tasks are queued. If each task retains 4 KB of payloads and closures on average, references and data alone exert substantial memory pressure.

Unbounded queues turn overload into rising latency and memory growth. Once heap fills, the system suffers continuous GC or OOM instead of signaling overload early.

### Sizing Capacity by Wait Time

Little's Law for a stable system:

\[
L = \lambda \times W
\]

For a queue, written as $L_q = \lambda \times W_q$: $L_q$ is average queued tasks, $\lambda$ is average throughput, and $W_q$ is average queue wait time. Targeting a 200 ms queue wait at 500 tasks/second corresponds to about 100 queued tasks on average. This is an initial estimate; factor in bursts, variance, and headroom.

Queue capacity should reflect maximum acceptable wait time, not merely available RAM. Huge queues let tasks wait so long that deadlines expire before workers even start.

### Count-Based Queues Do Not Guarantee Bounded Memory

If task payload sizes vary widely, a 1,000-task queue does not guarantee stable memory usage. For large payloads, consider:

- Bounding both task count and total retained bytes;
- Offloading payloads to durable storage and queueing only references;
- Capping event sizes;
- Avoiding capturing large object graphs in lambdas;
- Releasing buffers upon task completion/cancellation.

## 6. Policies When an Executor Is Overloaded

When the queue is full and the pool has reached maximum size, the executor invokes `RejectedExecutionHandler`.

| Policy | Behavior | Trade-off |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Caller learns immediately that the task was rejected |
| `CallerRunsPolicy` | Submitting thread executes the task itself | Can slow the producer, though the caller thread may block |
| `DiscardPolicy` | Drops new task silently | Easy to lose data without explicit accounting |
| `DiscardOldestPolicy` | Drops head of queue and retries submit | May discard important older tasks; retries may still fail |
| Custom handler | Runs custom logic | Can integrate backpressure, metrics, or durable handoff |

### Choosing Policies by Semantics

- For lossless events, prefer explicit rejection so callers can retry/throttle or persist to a durable queue.
- For telemetry data that may drop by policy, discarding can be valid if dropped counts are tracked and observable.
- `CallerRunsPolicy` provides feedback if the submitter is a producer that can safely slow down. Never use it carelessly on event loops, coordinator threads, or callback threads where blocking stalls critical work.
- `DiscardOldestPolicy` fits only when semantics permit dropping older items and such drops are metered/recorded.

Never let a rejection handler silently drop business events. If drops are permitted, make them part of the data contract with explicit metrics.

### Rejection Is Not Execution Failure

A rejected task means the executor never admitted it to run. It differs from a task that ran and failed. Callers must distinguish:

- Admission rejected: never admitted;
- Execution failed: ran and threw an exception;
- Timed out: caller's deadline expired, task may still be running;
- Cancelled: cancellation requested, actual stop depends on task/service;
- Completed: result is ready.

Distinguishing these states prevents retrying a task that actually succeeded while its response was lost.

## 7. Using Explicit Executors with CompletableFuture

`CompletableFuture` expresses asynchronous processing chains. Executors decide where async continuations run.

```java
CompletableFuture<ParsedEvent> parsed =
    CompletableFuture.supplyAsync(
        () -> parse(rawEvent),
        cpuExecutor
    );

CompletableFuture<EnrichedEvent> enriched =
    parsed.thenCompose(event -> lookupAsync(event));

CompletableFuture<Output> output =
    enriched.thenApplyAsync(
        this::transformForSink,
        cpuExecutor
    );
```

Key rules:

- `supplyAsync`/`runAsync` without an executor use `CompletableFuture`'s default async facility, typically `ForkJoinPool.commonPool()`.
- `thenApply`, `thenCompose`, and continuations without the `Async` suffix may run on the thread completing the prior stage or the registering thread if already complete.
- `thenApplyAsync`/`thenComposeAsync` without an executor also use the default async facility.
- Passing explicit executors separates CPU work from blocking I/O and avoids accidentally tying up the common pool.

### Never Block Workers with join/get

Starvation-prone pattern:

```java
executor.submit(() -> {
    Result result = anotherFuture.join();
    write(result);
});
```

If all pool workers block awaiting futures whose continuations also need that same pool, no workers remain to run the continuations. This causes thread starvation/deadlock.

Prefer composing with `thenCompose`, `thenApply`, and `whenComplete` to chain stages. Block only at explicitly designed boundaries, such as main threads awaiting shutdown or test threads awaiting results.

### Never Run Blocking I/O on a CPU Pool

If a task calls blocking JDBC or HTTP clients on a CPU pool, CPU workers sit idle waiting on network I/O. Downstream transformations stall behind them. Use a dedicated pool for blocking I/O or an async I/O client, and bound concurrency to dependency capacity.

## 8. Bounding Total In-Flight Work

Executor queues bound tasks awaiting execution, yet an operator can dispatch async requests and return its thread immediately. Thus, unfinished requests can vastly outnumber workers.

A bulkhead/semaphore bounds the total number of operations permitted to exist in that stage:

```mermaid
flowchart TD
    I["Incoming event"] --> A{"Acquire permit?"}
    A -->|No| R["Reject / signal backpressure"]
    A -->|Yes| S["Submit request"]
    S --> W["Wait for actual completion"]
    W --> F["Release permit"]
    F --> O["Emit result"]
```

### Semaphores for Blocking Operations

The following example bounds total admitted lookups, including both running tasks and tasks waiting in the executor queue:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

record LookupInput(String id) {}
record LookupResult(String id, String value) {}

interface BlockingLookup {
    LookupResult fetch(LookupInput input) throws Exception;
}

final class BoundedLookup {
    private final BlockingLookup lookup;
    private final Executor ioExecutor;
    private final Semaphore permits;

    BoundedLookup(
        BlockingLookup lookup,
        Executor ioExecutor,
        int maxInFlight
    ) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.lookup = lookup;
        this.ioExecutor = ioExecutor;
        this.permits = new Semaphore(maxInFlight);
    }

    CompletionStage<LookupResult> submit(LookupInput input) {
        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                new RejectedExecutionException("lookup capacity is full")
            );
        }

        try {
            CompletableFuture<LookupResult> future =
                CompletableFuture.supplyAsync(() -> {
                    try {
                        return lookup.fetch(input);
                    } catch (Exception error) {
                        throw new CompletionException(error);
                    }
                }, ioExecutor);

            future.whenComplete((value, error) -> permits.release());
            return future.thenApply(value -> value);
        } catch (RejectedExecutionException rejected) {
            permits.release();
            return CompletableFuture.failedFuture(rejected);
        }
    }
}
```

`tryAcquire()` avoids blocking callers when capacity is full; it returns an admission error for the graph to handle per policy. Permits are released when the operation actually completes. If the executor rejects the task on submission, the permit is returned as well.

In this example, the semaphore bounds both active tasks and queued tasks. For instance, 16 workers, queue capacity 48, and `maxInFlight=64` form a matching admission budget. If there is another queue at the source or edge, account for total capacity across all stages.

### With Asynchronous I/O Clients

If a client returns a `CompletionStage` instead of blocking threads, no I/O worker is held waiting. Permits are still needed:

```java
CompletionStage<Response> callWithPermit(
    Request request,
    AsyncClient client,
    Semaphore permits
) {
    if (!permits.tryAcquire()) {
        return CompletableFuture.failedFuture(
            new RejectedExecutionException("remote concurrency limit reached")
        );
    }

    try {
        CompletionStage<Response> response = client.send(request);
        response.whenComplete((value, error) -> permits.release());
        return response.thenApply(value -> value);
    } catch (RuntimeException error) {
        permits.release();
        return CompletableFuture.failedFuture(error);
    }
}
```

This is an illustrative snippet; `Request`, `Response`, and `AsyncClient` are defined by application adapters. Permits are released when the client's stage completes. Provided the client completes the stage only when the request genuinely stops, the count reflects active requests accurately.

### Timeouts Do Not Automatically Stop Work

Calling `orTimeout()` on a future wrapping a blocking task completes the future exceptionally upon expiration while the underlying callable keeps running. If permits are released on future timeout, the system admits more tasks while old operations still consume resources.

Release permits when the underlying operation genuinely ends or when the client confirms cancellation. Propagate deadlines/timeouts down to the service client so it can abort I/O if supported.

## 9. Backpressure: Throttling from Downstream to Upstream

Backpressure lets consumers inform producers of current capacity. When worker queues or in-flight limits approach capacity, upstream must slow down, stop pulling new data, or retain data at durable sources.

```mermaid
flowchart RL
    D["Downstream capacity"] -->|demand / permit| P["Operator"]
    P -->|request fewer events| S["Source"]
    S -->|bounded delivery| P
    P --> D
```

### Ways to Regulate Rate

- **Pull-based:** consumer requests $N$ more items once capacity opens.
- **Reactive demand:** subscriber calls `request(n)` to request at most $n$ items.
- **Pause/resume:** source connector pauses and resumes partition reads.
- **Bounded queue:** producer submits only while queue space exists; on full, rejects or waits per policy.
- **Rate limiting:** caps initiation rate over time, e.g., requests/second.
- **Concurrency limiting:** caps simultaneous incomplete operations.

Rate limits and concurrency limits solve different problems. Rate limits control how often requests start; concurrency limits control how many requests remain active. Both are needed if downstream imposes limits on both QPS and concurrent connections.

### Bounded Queues Are Only Part of Backpressure

Finite queues provide overload detection. Yet if callers keep submitting and ignore rejections, finite queues do not create backpressure. Callers must act on admission outcomes by lowering demand, pausing sources, retrying with backoff, or persisting to durable buffers.

### Multi-Stage Backpressure

When a sink slows down, pressure propagates backward across operators:

1. Sink completion rate drops.
2. In-flight requests hit their cap.
3. Operator stops accepting new events or signals zero demand.
4. Edge buffers gradually fill.
5. Source pauses or pulls fewer items.

If a source cannot pause, adopt a different policy such as a durable log, controlled dropping, or capacity scaling. True backpressure cannot exist if producers cannot throttle and no durable storage exists.

## 10. Reactive Streams and Demand

Reactive Streams standardizes backpressured async communication via `Publisher`, `Subscriber`, `Subscription`, and `Processor`.

- `Publisher` emits data;
- `Subscriber` receives `onSubscribe`, `onNext`, `onError`, `onComplete`;
- `Subscription.request(n)` requests up to $n$ more elements;
- `Subscription.cancel()` cancels the subscription;
- `Processor` acts as both subscriber and publisher.

### Demand Caps Emission, Not Thread Count

If a subscriber calls `request(32)`, the publisher may emit up to 32 items under current demand until further requests arrive. It does not mean 32 threads run in parallel. Actual parallel processing depends on operator concurrency and runtime scheduling.

### Conceptual Example

```text
subscriber requests 32 items
publisher emits at most 32 items
operator processes within its concurrency limit
when capacity is available:
  subscriber requests more items
```

In a reactive pipeline, per-operator prefetch/buffers must also be bounded. Operators often prefetch items to boost throughput; if every stage prefetches aggressively, total buffered items can grow sharply.

### When Sources Cannot Pause

A hot publisher or callback source may emit independently of demand. Adapters must enforce an explicit policy:

- Finite buffer capacity with overflow signaling;
- Dropping items per permitted semantics;
- Storing data in a durable broker/log;
- Temporarily detaching subscriptions or upstream callbacks if supported;
- Rejecting and signaling an error for callers to handle.

Never silently turn backpressure into an unbounded buffer.

## 11. Aligning Queue Capacity, In-Flight Limits, and Downstream Capacity

Limits should be designed together:

| Limit | What does it protect? | Example |
| --- | --- | --- |
| Executor workers | Active tasks on pool | 16 workers |
| Executor queue | Tasks waiting for workers | 48 tasks |
| In-flight permits | Admitted but incomplete requests/tasks | 64 operations |
| Connection pool | Concurrent connections | 32 connections |
| Reactive prefetch | Items requested ahead by an operator | 16 items |
| Source/edge buffer | Events held between stages | 128 events |

Limits must not contradict one another. If in-flight permits allow 500 requests while the connection pool holds only 32 connections, hundreds of requests wait inside the client/connection pool. If that internal queue goes unobserved, latency and memory still climb.

### Locate the Bottleneck Before Increasing Capacity

When queues grow, check:

- Are workers CPU-busy or blocked?
- Are remote services experiencing higher latency or rate limiting?
- Is the connection pool exhausted?
- Is one partition/key skewed?
- Is the output operator slowed by serialization or the sink?
- Is a retry storm multiplying request volume?

Increasing threads or queue sizes when the bottleneck is a database or hot key usually worsens pressure. Bound admission first and locate the slowest stage.

## 12. Rejection, Retries, and Durable Handoff

When admission is rejected, retrying immediately on the same thread causes a hot spin loop: rejected, resubmitted, rejected again. This spikes CPU while downstream remains overloaded.

Choose behavior by source type:

| Source | When out of capacity | Appropriate action |
| --- | --- | --- |
| Pull source | Do not request more items | Wait for capacity then pull next |
| Offset-based broker | Do not ack/commit events | Pause partition or retry after backoff |
| Pausable callback source | Temporarily pause callbacks/registrations | Resume once queue drains |
| HTTP ingress | Cannot block long | Return overload/retry-after status per API contract |
| Lossy telemetry | Brief buffer then drop per policy | Count dropped events and emit alerts |
| Critical business events | Never drop silently | Durable queue/outbox or explicit rejection |

### Retries Need Budgets

Retries must enforce maximum attempts, deadlines, exponential backoff/jitter, and dedicated concurrency limits. Never let retry tasks consume the entire pool needed for fresh requests. Use a separate retry scheduler or a priority queue with quotas, while still bounding pending retries.

### Durable Handoff

If a source cannot pause long enough, write events to a durable broker/log or storage before acknowledging receipt. Durable handoff absorbs longer bursts than memory queues, though retention, disk capacity, consumer lag, and replay semantics still require management.

## 13. Cancellation, Timeouts, and Deadlines

A bounded pipeline must also discard work that is no longer useful. For example, a user's request passed its deadline while still queued; running it wastes capacity needed for fresh requests.

### Cancellation Is Cooperative

`Future.cancel(true)` requests cancellation and may interrupt a running thread. However, the task must check interrupts or call cancellation-aware APIs to stop promptly. With `CompletableFuture`, `cancel(true)` does not guarantee interrupting the underlying computation.

For I/O:

- Configure timeouts/deadlines on HTTP/JDBC clients;
- Use client cancellation APIs where available;
- Never merely time out an outer future and assume the request stopped;
- Hold permits until the operation truly terminates or the client confirms cancellation.

### End-to-End Deadlines Across Pipelines

An event can traverse multiple stages. If every stage applies a full independent timeout, total time can breach SLAs:

```text
End-to-end deadline: 2 seconds
  queue wait:          300 ms
  CPU transform:       100 ms
  remote lookup:       1,200 ms
  sink write:          700 ms
Total:                 2,300 ms  -> deadline exceeded
```

Propagate a deadline or remaining budget through stages. Before starting a queued task, check whether the deadline remains valid; if expired, skip execution and record timeout/rejection appropriately.

### Do Not Retry Expired Tasks

Once a deadline has passed, retrying only lengthens queues and adds load. Only retry when remaining time covers backoff, the attempt, and expected execution time.

## 14. ScheduledExecutorService and Delayed Retries

`ScheduledExecutorService` runs tasks after a delay or periodically. It suits timeouts, delayed retries, and small housekeeping jobs.

```java
ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(1);

ScheduledFuture<?> retry = scheduler.schedule(
    () -> submitAgain(event),
    500,
    TimeUnit.MILLISECONDS
);
```

Do not use a scheduler as an unbounded queue holding every retry. If hundreds of thousands of tasks schedule retries, the delayed queue retains many objects and retries can surge together.

### Exponential Backoff and Jitter

Wait intervals can grow exponentially:

\[
delay_n = \min(cap,\ base \times 2^{n-1}) + jitter
\]

Jitter spreads retry timestamps to prevent workers from stampeding a dependency after an outage.

### Keep Schedulers Lightweight

Scheduled tasks should only decide timing or signal resumption. Never run long blocking I/O directly on scheduler threads. Dispatch actual work to appropriate pools after checking admission capacity.

### Cancelling Scheduled Tasks

Keep `ScheduledFuture` references when obsolete retries must be cancelled. With `ScheduledThreadPoolExecutor`, consider `setRemoveOnCancelPolicy(true)` so cancelled tasks leave the delayed queue promptly. Still bound scheduled retry counts and monitor queue size.

## 15. Lifecycle Management and Shutdown

Executors are application resources. Failing to shut them down cleanly can keep the JVM alive or leave tasks unfinished during deployments.

### Graceful Shutdown

A common sequence:

1. Stop accepting new events or pause sources.
2. Stop scheduling new retries and cancel unneeded timers.
3. Wait for active stages/in-flight operations to finish within a deadline.
4. Call `shutdown()` so executors reject new tasks.
5. Call `awaitTermination()` with a timeout.
6. If expired, call `shutdownNow()` to request interrupting remaining work.
7. Restore interrupt status if the coordinating thread was interrupted.

Do not call `shutdown()` while continuations must still be submitted to that executor. Close sources/admission first, drain the pipeline, and then shut down pools in dependency order.

### Shutdown Example

```java
static void shutdownGracefully(
    ExecutorService executor,
    long timeout,
    TimeUnit unit
) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(timeout, unit)) {
            executor.shutdownNow();
            if (!executor.awaitTermination(timeout, unit)) {
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

`shutdownNow()` only requests stopping and interrupts workers; it cannot force a task ignoring interrupts or a non-cancellable blocking library to stop.

### Executor Ownership

Explicitly document who creates and closes each executor:

- Application owns shared pools: application closes them on shutdown;
- Operator owns dedicated pools: operator closes them in lifecycle close;
- Library receives executor from caller: library never shuts down caller's executor;
- Adapter creates private clients/pools: adapter closes only resources it owns.

Avoid multiple components assuming ownership and shutting down each other's executors.

## 16. Java 17 Example: Pipeline with CPU Pool, I/O Pool, and Bounded In-Flight Work

The following example builds a pipeline with bounded queues on two executors and a cap on incomplete lookups. The external service is passed via an interface; callers receive a `CompletionStage` to compose further without blocking workers.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

record RawEvent(String id, String customerId, long amount) {}
record NormalizedEvent(String id, String customerId, long amount) {}
record EnrichedEvent(String id, String customerId, long amount, String tier) {}

interface BlockingCustomerService {
    String findTier(String customerId) throws Exception;
}

final class DataflowRuntime implements AutoCloseable {
    private final ThreadPoolExecutor cpuExecutor;
    private final ThreadPoolExecutor ioExecutor;
    private final Semaphore inFlight;
    private final BlockingCustomerService customerService;

    DataflowRuntime(
        int cpuWorkers,
        int cpuQueueCapacity,
        int ioWorkers,
        int ioQueueCapacity,
        int maxInFlight,
        BlockingCustomerService customerService
    ) {
        if (cpuWorkers <= 0 || ioWorkers <= 0
                || cpuQueueCapacity <= 0 || ioQueueCapacity <= 0
                || maxInFlight <= 0) {
            throw new IllegalArgumentException("invalid capacity");
        }
        if (maxInFlight > ioWorkers + ioQueueCapacity) {
            throw new IllegalArgumentException(
                "maxInFlight must not exceed I/O workers plus queue capacity"
            );
        }
        this.customerService = java.util.Objects.requireNonNull(customerService);
        this.cpuExecutor = new ThreadPoolExecutor(
            cpuWorkers,
            cpuWorkers,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(cpuQueueCapacity),
            namedFactory("dataflow-cpu"),
            new ThreadPoolExecutor.AbortPolicy()
        );
        this.ioExecutor = new ThreadPoolExecutor(
            ioWorkers,
            ioWorkers,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(ioQueueCapacity),
            namedFactory("dataflow-io"),
            new ThreadPoolExecutor.AbortPolicy()
        );
        this.inFlight = new Semaphore(maxInFlight);
    }

    CompletionStage<EnrichedEvent> process(RawEvent raw) {
        CompletableFuture<NormalizedEvent> normalized;
        try {
            normalized = CompletableFuture.supplyAsync(
                () -> normalize(raw),
                cpuExecutor
            );
        } catch (RejectedExecutionException rejected) {
            return CompletableFuture.failedFuture(rejected);
        }

        return normalized.thenCompose(this::lookup);
    }

    private CompletionStage<EnrichedEvent> lookup(NormalizedEvent event) {
        if (!inFlight.tryAcquire()) {
            return CompletableFuture.failedFuture(
                new RejectedExecutionException("in-flight limit reached")
            );
        }

        try {
            CompletableFuture<EnrichedEvent> operation =
                CompletableFuture.supplyAsync(() -> {
                    try {
                        String tier = customerService.findTier(event.customerId());
                        return new EnrichedEvent(
                            event.id(), event.customerId(), event.amount(), tier
                        );
                    } catch (Exception error) {
                        throw new CompletionException(error);
                    }
                }, ioExecutor);

            operation.whenComplete((value, error) -> inFlight.release());
            // Return a dependent stage so caller cancellation does not release
            // the permit before the underlying blocking operation completes.
            return operation.thenApply(value -> value);
        } catch (RejectedExecutionException rejected) {
            inFlight.release();
            return CompletableFuture.failedFuture(rejected);
        }
    }

    private static NormalizedEvent normalize(RawEvent raw) {
        if (raw.id() == null || raw.customerId() == null) {
            throw new IllegalArgumentException("missing identity");
        }
        return new NormalizedEvent(
            raw.id().trim(),
            raw.customerId().trim().toUpperCase(java.util.Locale.ROOT),
            raw.amount()
        );
    }

    private static ThreadFactory namedFactory(String prefix) {
        AtomicInteger sequence = new AtomicInteger();
        return task -> new Thread(
            task,
            prefix + "-" + sequence.incrementAndGet()
        );
    }

    @Override
    public void close() {
        shutdownGracefully(cpuExecutor, 10, TimeUnit.SECONDS);
        shutdownGracefully(ioExecutor, 10, TimeUnit.SECONDS);
    }

    private static void shutdownGracefully(
        ExecutorService executor,
        long timeout,
        TimeUnit unit
    ) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(timeout, unit)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(timeout, unit)) {
                    System.err.println("Executor did not terminate");
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Usage example:

```java
BlockingCustomerService fakeService = customerId -> "GOLD";

try (DataflowRuntime runtime = new DataflowRuntime(
        4, 128,
        16, 48,
        64,
        fakeService
)) {
    CompletionStage<EnrichedEvent> result =
        runtime.process(new RawEvent("E-1", "C-7", 2500));

    result.thenAccept(System.out::println);
}
```

The example targets Java 17. Key points to note:

- CPU pool has 4 workers and queue 128; I/O pool has 16 workers and queue 48.
- The semaphore caps admitted lookups at 64, matching 16 workers + 48 queue slots.
- Executors use `AbortPolicy`; rejections surface as failed stages for callers to handle.
- Permits release when the operation on the I/O executor finishes, not merely when a caller stops waiting.
- Callers must drain stages before closing the runtime in real applications; the `try` block only illustrates ownership/lifecycle and does not replace stopping sources and draining.
- `customerService` must enforce client timeouts so one request cannot hold a worker/permit indefinitely.
- Uppercasing customer ID assumes a case-insensitive domain; remove that normalization if IDs are case-sensitive.

This is a skeletal example, not a full dataflow runtime. It does not implement source pause/resume, checkpoints, retry schedulers, metrics registries, or durable handoff.

## 17. Tuning Pools and Queues by Measurement

Do not pick pool sizes and queue capacities by guesswork. Start from SLAs, representative loads, and dependency capacities, then tune parameters one at a time.

### Tuning Workflow

1. Measure baseline: throughput, p50/p95/p99 latency, CPU, memory, queue wait, and remote service latency.
2. Identify bottleneck: CPU, locks, connections, network, disk, or downstream services.
3. Size worker counts by workload type and real quotas.
4. Set queue capacities by maximum acceptable wait time, memory budget, and expected bursts.
5. Set in-flight limits within safe dependency capacity.
6. Choose rejection/backpressure policies matching data semantics.
7. Load-test with bursts, slow consumers, timeouts, and failures.
8. Verify queues return to normal after bursts instead of growing continuously.

### Illustrative Queue Budget Calculation

Suppose:

```text
Target service rate:        400 tasks/second
Maximum queue wait target:  250 ms
Average queued tasks:       400 x 0.25 = 100
Initial queue capacity:     150 tasks (headroom for bursts)
```

A capacity of 150 is only an initial trial value. If tasks carry large payloads, service times vary widely, or deadlines are tight, shrink capacity. If bursts routinely outlast drain capacity, scale workers/dependencies or add durable buffers.

### Do Not Optimize for Throughput Alone

Enlarging queues can make throughput look steady briefly while p99 latency spikes sharply. Adding threads can raise context switching or overload databases. The objective is stable throughput within latency, memory, and dependency capacity bounds.

## 18. Metrics and Observing Saturation

An executor should be monitored as a finite-capacity resource.

### ThreadPoolExecutor Metrics

| Metric | Meaning |
| --- | --- |
| `poolSize` | Current worker count |
| `activeCount` | Approximate workers executing tasks at sample time |
| `corePoolSize` / `maximumPoolSize` | Configured worker bounds |
| `queue.size()` / `remainingCapacity()` | Queued tasks and remaining queue capacity |
| `taskCount` | Total scheduled tasks per executor counter |
| `completedTaskCount` | Completed tasks per executor counter |
| Rejection count | Rejected tasks, tracked via custom metrics in handler |
| Queue wait duration | Time from submission until worker starts executing |
| Execution duration | Task execution duration |

`activeCount`, `queue.size()`, and executor counters are point-in-time approximations; they are not atomic pool snapshots.

### Pipeline Metrics

- In-flight operation count and permit utilization;
- Pending/active requests per dependency;
- Connection pool active, idle, pending, and timeout counts;
- Source lag, pause duration, and resume counts;
- Reactive demand, prefetch, buffer occupancy, and overflows;
- Admission rejections, scheduled retries, exhausted retries, and dropped events;
- End-to-end latency, queue wait, and service latency;
- Input/output throughput and events pending ack/commit.

### Interpreting Signals

| Symptom | Likely issue to investigate |
| --- | --- |
| Queue grows steadily, active workers near max | Arrival rate exceeds service rate |
| Small queue yet high latency | Tasks block for long periods or downstream is slow |
| Low CPU, high active I/O pool | Workers waiting on remote services/connections |
| High CPU, growing queue | CPU-bound stage under-provisioned or expensive transforms |
| Rising rejections while queue rarely stays full | Bursts exceed admission budget or queue drains in batches |
| One task/partition far slower than others | Hot key, skew, or specific slow dependency |
| Retries rising alongside timeouts | Retry storm worsening overload |
| Low in-flight count while client queues grow | Limits placed at wrong layer or hidden client buffering |

### Measuring Queue Wait and Execution Time Separately

Total latency splits into:

\[
total\ latency = queue\ wait + execution\ time + downstream\ wait
\]

Record timestamps on task submission and execution start to measure queue wait. Record timestamps around dependency calls and responses to separate CPU time from I/O wait time.

Do not log every individual event; use histograms/summaries tagged by operator, pool, dependency, partition, or workload class. Avoid event IDs as high-cardinality metric labels.

## 19. Testing Overload and Backpressure

The happy path does not prove a pool is configured properly. Test scenarios where sources outpace downstream and dependencies stop responding.

| Scenario | What to verify |
| --- | --- |
| Short producer burst | Queue absorbs burst and drains back to normal |
| Sustained fast producer | Queue stays within capacity; admission is throttled |
| Slow remote service | In-flight limit holds; memory does not grow unbounded |
| Full executor queue | Rejections are observed and handled cleanly by callers |
| Connection pool exhausted | Requests do not hang forever; timeouts and metrics fire |
| Task throws exception | Completion stage fails; permit still releases |
| Executor rejects after permit acquired | Permit is returned, no capacity leak |
| Caller cancels future | Underlying operation follows cancellation contract; permit does not release early |
| Deadline expires while task queued | Expired task skips consuming resources on start |
| Shutdown with active tasks | Source stops new work, tasks drain or cancel per deadline |
| One partition hits a hot key | Other tasks still make progress; skew is observable |
| Retries after outage | Backoff/jitter prevent slamming dependency |

### Checking Invariants

In tests, track peak concurrent operations:

```text
active = active + 1
maxObserved = max(maxObserved, active)
try:
    execute operation
finally:
    active = active - 1

assert maxObserved <= configuredLimit
assert active == 0 after all work completes
```

Test counters must be thread-safe, e.g., `AtomicInteger`. Test successes, exceptions, rejections, and cancellations to catch permit leaks or double-releases.

## 20. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using unbounded queues | Latency and heap grow unbounded | Bounded queues and admission policies |
| Limiting threads only | Async requests still grow unbounded | In-flight limits/bulkheads |
| Setting large maxPoolSize with unbounded queue | Pool never grows past core size | Bounded queues or matching pool design |
| Using `newFixedThreadPool`/`newSingleThreadExecutor` without queue control | Default queue lacks practical finite capacity | Construct `ThreadPoolExecutor` with bounded queue |
| Using `newCachedThreadPool` for uncontrolled load | Platform threads can explode | Bound workers/admission or virtual threads with bulkheads |
| Running blocking I/O on CPU pool | CPU workers tie up and starve other stages | Separate pools or async clients |
| Calling `join()` inside worker awaiting same-pool stage | Thread starvation/deadlock | Compose stages asynchronously |
| Retrying immediately on rejection | Busy spin loop and worse overload | Backoff, demand control, and retry budgets |
| Using `CallerRunsPolicy` on event loops | Blocks coordinator threads | Reject or signal non-blocking backpressure |
| Timing out future and releasing permit early | Underlying request keeps running outside budget | Release only when operation truly finishes |
| Cancelling without handling interrupts | Tasks keep occupying workers | Cancellation-aware clients and cooperative tasks |
| Shutting down pool before draining graph | Continuations rejected, output lost | Stop source, drain, then shut down by dependency |
| Using scheduler as unbounded retry queue | Delayed tasks accumulate | Bound retries and durable handoff |
| Not measuring queue wait | Cannot tell queueing from slow execution | Measure queue wait and service time separately |

## 21. Self-Check Exercises

**Question 1.** Why doesn't `maximumPoolSize=100` grow a pool to 100 workers when using an unbounded queue?

*Answer:* Once `corePoolSize` is reached, the executor keeps enqueueing tasks. Because the queue never rejects, the condition to spawn extra workers up to maximum never triggers.

**Question 2.** An operator uses `CompletableFuture` to dispatch 10,000 requests and returns threads immediately. Why is a 16-worker pool insufficient to protect the system?

*Answer:* Threads only execute submission; 10,000 requests can still remain in-flight. Explicit concurrency/permit bounds and queue admission controls are required.

**Question 3.** When can `CallerRunsPolicy` generate backpressure and when is it dangerous?

*Answer:* It slows producers if the submitter can safely execute tasks. It is dangerous on event loops/control threads because tasks can block critical threads.

**Question 4.** Why doesn't a rate limit replace a concurrency limit?

*Answer:* Rate limits cap how many requests start per time unit; concurrency limits cap how many remain incomplete. Slow requests can accumulate even at modest QPS.

**Question 5.** `CompletableFuture.orTimeout()` completes with a timeout. Can you assume the underlying blocking call stopped and release the permit?

*Answer:* No. The future can time out while the callable keeps running. Client/task cancellation is required, releasing capacity only when the operation truly stops.

**Question 6.** During shutdown, why must sources stop and stages drain before shutting down executors?

*Answer:* Active stages may still need to submit continuations to executors. Shutting down too early rejects continuations and drops partially processed data.

## Key Takeaways

`Executor` decides where tasks run; worker count bounds tasks holding threads; bounded queues bound queued tasks; in-flight limits bound total incomplete operations; backpressure throttles upstream when downstream lacks capacity. These limits must align with connection pools, service quotas, source buffers, and SLAs.

In Java, choose `ThreadPoolExecutor` with bounded queues matching workload types, pass explicit executors to `CompletableFuture`, avoid blocking workers with `join/get`, cap requests via semaphores/bulkheads, and use Reactive Streams demand for streaming backpressure. Under overload, reject or pause per contract; during shutdown, stop admission and drain. Measure queue wait, execution time, in-flight counts, rejections, and downstream latency to tune with data rather than blindly raising thread or queue counts.
