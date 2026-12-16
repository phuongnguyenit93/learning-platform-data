# Limiting Running and Pending Tasks

## 1. Why Must Tasks Be Bounded?

In **DATAFLOW_PROGRAMMING**, data moves through a graph of processing nodes. When a node's inputs are ready, the scheduler can create an invocation to perform that computation. If sources emit data faster than the system can process it, the number of running and pending invocations can grow continuously. The system then consumes ever more threads, memory, connections, sockets, or external resources.

For instance, a service receives 5,000 events per second. Each event spawns a task calling an API taking 200 ms on average. Without bounding active tasks, many requests can simultaneously hold connections, memory, and workers; as the API slows down, waiting tasks keep piling up. Latency spikes, mass timeouts occur, or resources exhaust even though each task individually is correct.

Therefore, the scheduler needs two separate limits:

- **Concurrency limit:** maximum number of tasks allowed to execute simultaneously.
- **Pending limit:** maximum number of accepted tasks waiting for resources/workers.

```mermaid
flowchart LR
    I["Source / upstream"] --> A["Admission control"]
    A --> Q["Pending queue\ncapacity = K"]
    Q --> W["Worker pool\nmax concurrency = C"]
    W --> O["Results / downstream"]
    A -->|"overload"| R["Reject / backpressure"]
```

These two limits control both the amount of work holding execution resources and the amount of waiting work. They are central to scheduling in **DATAFLOW_PROGRAMMING**, where tasks are triggered by data streams and may be implemented using `CompletableFuture` or Reactive Streams.

After this lesson, you will be able to:

- Distinguish running, queued, in-flight, and rejected tasks.
- Select appropriate concurrency limits and pending queue capacities.
- Understand how `ThreadPoolExecutor`, `Semaphore`, `CompletableFuture`, and Reactive Streams enforce limits.
- Estimate backlog growth and time-to-full when arrival rate exceeds service rate.
- Choose overload policies: blocking, rejecting, caller-runs, backpressure, or durable spilling.
- Avoid deadlocks, starvation, and huge queues that mask overload.

## 2. Distinguishing Running, Queued, and In-Flight

A task in a pipeline can transition through these states:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Rejected: Not accepted
    Created --> Queued: Accepted, waiting for worker
    Created --> Running: Worker immediately available
    Queued --> Running: Worker picks up task
    Running --> Completed: Succeeded
    Running --> Failed: Error
    Running --> Cancelled: Cancelled
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
    Rejected --> [*]
```

| Term | Meaning | Resources Occupied |
|---|---|---|
| **Created** | Task just created upstream | May already hold payload or metadata |
| **Queued / pending** | Accepted but not yet started | Queue slot, task memory, and attached data |
| **Running / active** | Worker is executing the task | Worker/thread, stack, CPU, or active I/O |
| **In-flight** | Accepted and not yet finished | Includes running and queued; sometimes also tasks awaiting downstream ack |
| **Completed** | Finished successfully | No longer holds an execution slot, though results may await consumption |
| **Failed / cancelled** | Ended with error or cancellation | Must release permits, queue slots, and reserved resources |
| **Rejected** | System refused the task due to overload or shutdown | Caller must handle rejection |

If a worker pool has max concurrency \(C\) and pending queue capacity \(K\), the number of tasks held concurrently by the executor is typically bounded by:

\[
N_{accepted}\le C+K.
\]

This bounds tasks held by the executor itself, not necessarily payloads sitting upstream, tasks executed synchronously on callers under `CallerRunsPolicy`, internal library tasks, or data waiting in a broker. When budgeting an entire pipeline, define the **counting boundary** clearly.

### 2.1. Concurrency Limit Is Not Queue Limit

A concurrency limit `C=8` means at most 8 tasks run concurrently in the pool. It does not limit waiting tasks if the queue is unbounded. A pending limit `K=100` bounds waiting tasks in the queue, without deciding how many workers execute simultaneously. Configure both according to resource and latency targets.

An unbounded queue can make a system appear to accept every request while wait times steadily climb. If tasks retain large payloads or open connections before running, memory and resources can exhaust well before CPU peaks.

## 3. What Happens Without Bounds?

Suppose upstream submits tasks at rate \(\lambda\) tasks/sec while the system completes \(\mu\) tasks/sec. When arrival rate persistently exceeds service rate:

\[
\lambda>\mu\quad\Rightarrow\quad backlog\ increases.
\]

Under steady rates with no limits, backlog growth rate is approximately:

\[
\frac{dQ}{dt}\approx\lambda-\mu.
\]

For example, upstream sends 1,500 tasks/sec and downstream finishes 1,000 tasks/sec. Backlog grows by roughly 500 tasks per second. After 60 seconds, around 30,000 tasks may be waiting, excluding bursts or processing variance.

### 3.1. Cascading Effects

- **Rising latency:** new tasks wait behind old tasks.
- **Growing memory:** each task retains closures, payloads, context, traces, and result objects.
- **Pool or connection exhaustion:** tasks may hold connections, file handles, or permits for extended periods.
- **Timeouts and retries:** timeouts trigger caller retries; retries add load while the system is already overloaded.
- **Throughput collapse:** GC, context switching, and contention consume resources meant for real work.
- **Cascading failure:** one slow node fills upstream queues, propagating backpressure across multiple sources.

A large queue does not increase processing capacity. It only lets the system hold more waiting work before surfacing overload.

## 4. Designing Concurrency Limits

Concurrency limits should reflect workload type and constrained resources.

### 4.1. CPU-Bound Work

For mostly CPU-bound tasks, parallel worker counts are usually chosen around available CPU cores and tuned via real measurements. Adding excessive workers can increase context switching and cache contention without raising throughput.

### 4.2. I/O-Bound Work

For tasks spending most time waiting on network or disk, active tasks can outnumber CPU cores. Still, concurrency must be bounded by connection pools, API quotas, file descriptors, memory, and target service capacity.

### 4.3. Limits per Specific Resource

A pipeline may enforce multiple simultaneous limits:

| Resource | Example Limit |
|---|---|
| Workers | Max 16 tasks running in the executor |
| Database connections | Max 8 concurrent queries |
| External API | Max 20 in-flight requests per quota |
| GPU | Max 2 active batches |
| Memory | Total retained payload within budget |
| Tenant | Max 5 active tasks per tenant |

An overall bound can be the minimum of relevant constraints, though if a task uses different resources in different phases, acquire permits right at each boundary and release them once that resource is done. Do not hold a database permit while waiting on an unrelated service.

## 5. Pending Queues: Bounding Waiting Tasks

The queue holds accepted tasks awaiting a worker. Capacity `K` determines how many tasks can wait at most. When full, the executor must apply an explicit policy.

```mermaid
flowchart LR
    P["Producer"] --> Q["Queue\n0 ≤ size ≤ K"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    Q --> W3["Worker C"]
    P -->|"queue full"| H["Overflow policy"]
```

Capacity should account for both item count and data size. A 1,000-task queue is tiny if each task holds only an ID, yet huge if each task holds a 5 MB payload. When payload sizes vary, consider byte-based limits, weighted semaphores, or storing references/IDs and loading payloads only when a worker is ready.

### 5.1. Sizing Capacity from a Wait-Time Budget

If consumers serve steadily at roughly \(\mu\) tasks/sec and the queue holds \(K\) tasks, approximate wait time without new bursts is:

\[
W_q\approx\frac{K}{\mu}.
\]

For instance, a consumer processes 500 tasks/sec. A 5,000-task queue corresponds to about 10 seconds of wait when full and serving steadily. If the SLA requires tasks to start within 2 seconds, 5,000 may be too large; a cap near 1,000 is a rough upper guide under this model.

This is only a simple approximation. Varying service times, heterogeneous task costs, multiple workers, and priorities affect the wait distribution. Measure percentile latency and oldest-task age under realistic load.

### 5.2. Large Queues Can Inflate Latency

A large queue absorbs short bursts, yet also lets stale tasks wait a long time before rejecting new load. If tasks have deadlines, expired tasks may still waste queue slots and workers. You may need:

- deadlines/TTL to drop expired tasks before execution;
- separate queues by priority or job type;
- per-tenant task limits;
- admission control based on queue depth and expected wait time.

Do not raise queue capacity merely to reduce rejections if the root cause is service rate lagging arrival rate over long periods.

## 6. Policies When the Queue Is Full

Once slots run out, the system must decide what happens next. Each policy has distinct semantics and risks:

| Policy | Behavior | When Appropriate | Risks |
|---|---|---|---|
| **Block / wait** | Caller waits until a slot opens | Caller is a worker that can safely block | Can deadlock if caller holds resources needed by consumer |
| **Reject / fail fast** | Immediately reject new tasks | APIs needing explicit overload feedback | Caller must retry or return an error to users |
| **Caller runs** | Caller executes the task when executor is full | Producer can slow down by doing the work itself | Can block event loops or latency-sensitive request threads |
| **Drop newest** | Discard newly arriving tasks | New data may be dropped per contract | Loses recent events |
| **Drop oldest** | Discard oldest queued tasks | Only latest state matters | Loses history and can break order |
| **Coalesce** | Merge multiple tasks with the same key | Telemetry or state that can fold | Unsuitable for transactions needing every event |
| **Spill / durable queue** | Write tasks to broker or disk | Must preserve data across bursts or restarts | Higher latency; requires retention/replay management |

Choose based on the data contract. Do not drop transactions, commands, or audit events if business requires full processing. For sensor state, coalescing updates into the latest reading may be reasonable if history per sample is unnecessary.

## 7. Bounding with `ThreadPoolExecutor` in Java

`ThreadPoolExecutor` lets you configure worker counts and the waiting queue independently. With a bounded queue, you can cap both running tasks in the pool and pending tasks.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class BoundedExecutorDemo {
    public static void main(String[] args) throws InterruptedException {
        int workers = 4;
        int pendingCapacity = 8;

        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                workers,
                workers,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(pendingCapacity),
                new ThreadPoolExecutor.AbortPolicy());

        AtomicInteger active = new AtomicInteger();
        AtomicInteger maxActive = new AtomicInteger();
        AtomicInteger accepted = new AtomicInteger();
        AtomicInteger rejected = new AtomicInteger();

        try {
            for (int id = 1; id <= 40; id++) {
                final int taskId = id;
                try {
                    executor.execute(() -> {
                        int now = active.incrementAndGet();
                        maxActive.accumulateAndGet(now, Math::max);
                        try {
                            // Simulate a short I/O or processing job.
                            Thread.sleep(100);
                            System.out.println("Completed task " + taskId);
                        } catch (InterruptedException ex) {
                            Thread.currentThread().interrupt();
                        } finally {
                            active.decrementAndGet();
                        }
                    });
                    accepted.incrementAndGet();
                } catch (RejectedExecutionException ex) {
                    rejected.incrementAndGet();
                    System.out.println("Rejected task " + taskId);
                }
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }

        System.out.println("Accepted: " + accepted.get());
        System.out.println("Rejected: " + rejected.get());
        System.out.println("Max active: " + maxActive.get());
        System.out.println("Largest queue capacity: " + pendingCapacity);
    }
}
```

Save as `BoundedExecutorDemo.java`, compile and run with JDK 17 or later:

```bash
javac BoundedExecutorDemo.java
java BoundedExecutorDemo
```

In this example:

- `workers=4` limits concurrent execution inside the executor to at most 4 tasks.
- `ArrayBlockingQueue<>(8)` bounds waiting tasks to at most 8.
- `AbortPolicy` throws `RejectedExecutionException` when the executor cannot accept more tasks.
- Tasks held by the executor at one time are at most 12, counting running and queued.
- Exact accepted/rejected counts can vary with scheduler speed and hardware; the program does not assume exactly 28 tasks are always rejected.

### 7.1. Task Acceptance Rules of `ThreadPoolExecutor`

When accepting a task, `ThreadPoolExecutor` generally proceeds in this order:

1. If current worker count is less than `corePoolSize`, spawn a new worker to run the task.
2. If core size is reached, try enqueuing the task into the queue.
3. If the queue is full, spawn another worker if worker count is still below `maximumPoolSize`.
4. If no more workers can be spawned, invoke `RejectedExecutionHandler`.

With `corePoolSize = maximumPoolSize = 4`, the executor never expands workers past 4; when 4 workers are busy and 8 tasks sit in the queue, new tasks are rejected. With an unbounded queue, enqueueing usually keeps succeeding, so `maximumPoolSize` rarely expands beyond core size.

### 7.2. Be Careful with `CallerRunsPolicy`

`CallerRunsPolicy` executes the task directly on the thread calling `execute()` if the executor has not shut down. It creates natural backpressure: the producer does the work itself instead of submitting more tasks. However, if the caller is an event loop, UI thread, or latency-sensitive request handler, this policy can stall that entire thread. Once the executor is shut down, this handler does not run tasks; tasks may be silently dropped per policy. If you need certainty about whether a task was accepted, pick an API/policy with explicit rejection feedback.

## 8. Bounding Total In-Flight Tasks with `Semaphore`

Sometimes queues and worker pools are not the only places holding tasks. For instance, a pipeline spawns `CompletableFuture` calls from multiple sources; tasks may wait on external APIs without occupying worker threads. Limiting worker counts alone does not bound total in-flight requests.

`Semaphore` can cap total accepted work at a boundary. The example below uses `tryAcquire()` to fail fast when permits are exhausted:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

public class InFlightLimiter {
    private final Semaphore permits = new Semaphore(20, true);
    private final Executor executor;

    public InFlightLimiter(Executor executor) {
        this.executor = executor;
    }

    public <T> CompletableFuture<T> submit(Supplier<T> operation) {
        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                    new RejectedExecutionException("Too many in-flight tasks"));
        }

        try {
            return CompletableFuture.supplyAsync(() -> {
                try {
                    return operation.get();
                } finally {
                    permits.release();
                }
            }, executor);
        } catch (RuntimeException ex) {
            // For example, executor rejects synchronously before task runs.
            permits.release();
            return CompletableFuture.failedFuture(ex);
        }
    }
}
```

Here, a permit is held from invocation acceptance until the computation finishes, including time spent waiting for a worker. If the executor rejects synchronously at submit time, `catch` releases the permit so limits do not leak. `finally` releases the permit when the task finishes normally or throws.

`CompletableFuture.failedFuture` was added in Java 9. On Java 8, create a failed future by manually completing a `CompletableFuture` exceptionally. The limit of 20 is illustrative; derive real limits from connection budgets, target services, and latency. The example focuses on normal/error completion and executor rejection; it does not yet handle safe cancellation of queued tasks. `CompletableFuture.cancel()` does not guarantee removing a task from an executor queue or interrupting running work. If cancellation is required, manage removing unstarted tasks and release permits exactly once; never release a permit early while work is still executing.

### 8.1. Permits Must Match the Proper Lifecycle

Releasing a permit right after creating the `CompletableFuture` only limits submission rate, not waiting or running time. Forgetting to release on error or cancellation gradually leaks permits until zero active tasks remain. If a task spawns subtasks, decide whether permits apply to the **parent task**, each subtask, or total work; avoid accidentally multiplying permits past the budget.

## 9. Combining `CompletableFuture` with Bounded Executors

`CompletableFuture` represents async results and dependency relations. The executor decides where callbacks run and enforces worker/queue limits. The two address orthogonal concerns.

```java
ExecutorService cpuPool = new ThreadPoolExecutor(
        4, 4, 0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(32),
        new ThreadPoolExecutor.AbortPolicy());

CompletableFuture<Result> result = fetchAsync(request)
        .thenApplyAsync(this::parse, cpuPool)
        .thenApplyAsync(this::calculate, cpuPool);
```

This snippet routes CPU-bound steps onto a dedicated executor. `fetchAsync` can use another executor or async non-blocking I/O client. If the CPU executor fills up, submitting callbacks can be rejected; the application must handle that error and avoid creating unbounded tasks upstream.

Key points:

- `thenApply` without `Async` may run on the thread that completed the previous future, or the calling thread if already complete. Heavy callbacks can occupy unexpected threads.
- `thenApplyAsync(fn, executor)` dispatches the callback to the given executor; that executor's queue and rejection policy still apply.
- `thenCompose` chains a subsequent future, without automatically capping live futures.
- Calling `join()` or `get()` inside a worker to wait for another task on the same pool can exhaust workers and cause thread starvation/deadlock.
- Retries create additional tasks; cap retry counts, add backoff/jitter, and count retry load in the concurrency budget.

## 10. Reactive Streams: Demand and In-Flight Elements

Reactive Streams use `Subscription.request(n)` for a subscriber to report how many items it is ready to receive. By contract, the publisher must not emit beyond cumulative demand. This is the **backpressure** mechanism throttling data flow.

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe()
    P-->>S: onSubscribe(subscription)
    S->>P: request(8)
    P-->>S: onNext(item 1..8)
    Note over S: Process elements
    S->>P: request(8)
    P-->>S: onNext(next items)
```

If a subscriber calls `request(1)` only after finishing the current item, uncompleted requested items stay at 1. Requesting `request(100)` authorizes up to 100 items under demand, yet parallel processing still requires separate limits on running tasks and internal queues.

### 10.1. Demand Is Not Concurrency

Demand regulates how many elements a publisher may emit. It does not dictate how many threads run in parallel. A subscriber might receive 32 items and process them sequentially, or receive 32 items and submit 32 async tasks. In the latter case, bound concurrency separately and request more demand only as capacity frees up.

A helpful rule of thumb:

```text
available = maxInFlight - activeTasks - queuedTasks
request(min(available, prefetchLimit))

when a task completes:
    release its slot
    request more only if downstream still has capacity
```

Stream libraries commonly expose `concurrency` and `prefetch` options on operators like `flatMap` or `merge`; verify whether they bound inner publishers, buffered items, or active callbacks. Do not guess solely from parameter names.

## 11. Sizing Concurrency and Queue Capacity from Load

An initial estimate uses arrival rate, processing time, and worker count. Suppose each worker completes one task in \(S\) seconds on average; with \(C\) identical workers, ideal service rate is approximately:

\[
\mu\approx\frac{C}{S}\quad\text{tasks/sec}.
\]

For long-term stability, arrival rate \(\lambda\) must remain below service capacity:

\[
\lambda<\mu.
\]

For example, if each task occupies a worker for 0.1 seconds on average, 8 workers have an ideal capacity near 80 tasks/sec. If sources send 100 tasks/sec over an extended period, queues will grow regardless of initial capacity.

This is a rough estimate: wide task-duration variance, CPU contention, external service quotas, and queueing overhead reduce real throughput. Measure percentile service times under realistic loads.

### 11.1. Little's Law

In a stable system, Little's Law relates average count, throughput, and residence time:

\[
L=\lambda W,
\]

where `L` is average tasks in the system, `λ` is average throughput, and `W` is average time from entering to leaving the measurement boundary. If a system processes 200 tasks/sec and each task spends 0.5 seconds in the system on average, average tasks in the system are about 100.

Little's Law describes **steady-state averages**, not maximum queue capacity or percentile latency. It does not prove stability if long-term arrival rate exceeds capacity.

### 11.2. Sizing Capacity by Latency Budget

To keep queue wait within budget \(W_q\), approximate:

\[
K\lesssim\mu W_q.
\]

If service capacity is ~80 tasks/sec and target max queue wait is 2 seconds, estimated capacity should not exceed ~160 tasks to avoid queues exceeding budget. Also test bursts and mixed short/long tasks; this is not a hard latency guarantee.

## 12. Limits by Tenant, Task Type, and Fairness

A shared queue can be monopolized by a single tenant or job class. Even with bounded total concurrency, other requests can wait far too long. Separate quotas can help:

| Mechanism | Purpose |
|---|---|
| Per-tenant concurrency | Each tenant holds at most a fixed number of workers/permits |
| Weighted fair queue | Divide workers by weights or quotas |
| Bulkhead | Isolate pools across services/task classes |
| Priority queue | Let urgent tasks run first |
| Deadline-aware scheduling | Drop or prioritize tasks by deadline |
| Rate limiter | Limit submissions per unit of time |

Priorities must be paired with fairness. If high-priority tasks arrive nonstop, low-priority tasks can starve. Use aging to raise priority over wait time, or reserve capacity slices per group.

Bulkheads prevent a slow service from consuming all workers serving other services. However, too many tiny pools fragment workers, leaving one pool idle while another overloads. Align pool boundaries with dependencies and failure domains.

## 13. Cancellation, Deadlines, and Retries

Queue limits only work well when obsolete tasks are removed properly. A request with a 2-second deadline that already waited 5 seconds in a queue should not occupy a worker if its result is no longer useful.

When a task expires or is cancelled:

- If still queued, use scheduler mechanisms to remove it from the queue if possible, then release its permit once. Calling `CompletableFuture.cancel()` alone does not guarantee removal from an executor queue.
- If running, use cooperative cancellation; interrupts do not automatically stop every I/O call or library.
- If subtasks were spawned, propagate cancellation/deadlines to dependent steps.
- If side effects were written, check whether compensation or idempotency keys are needed.

Retries need backoff and attempt caps. Immediate retries against an overloaded target amplify \(\lambda\), accelerating backlog growth. Distinguish transient errors (network timeouts, 503) from deterministic data errors (bad schema, failed validation) where retrying does not help.

## 14. Testing and Observing Task Limits

Metrics to monitor:

| Metric | What to Detect |
|---|---|
| Active workers | How long the concurrency limit stays saturated |
| Queue depth / queue bytes | Whether backlog climbs steadily or hits capacity |
| Rejected task count | How much work admission control is turning away |
| Queue wait time | How long tasks wait before starting |
| Execution time | How long workers take to execute |
| In-flight count | Total accepted-but-unfinished tasks |
| Timeout/cancel/retry count | Obsolete or retried work |
| Per-tenant usage | Whether one source consumes most capacity |

Testing should cover:

1. **Sub-capacity load:** queues stay bounded long-term; tasks meet SLAs.
2. **Short bursts:** queues absorb bursts and drain back down afterward.
3. **Sustained overload:** queues do not exceed capacity; system rejects or backpressures per contract.
4. **Slow/stalled consumer:** no unbounded backlog or memory exhaustion.
5. **Failed and cancelled tasks:** permits/slots are released accurately.
6. **Retry storm:** retries do not drive exponential overload.
7. **Hot tenant:** other tenants still progress per fairness policy.
8. **Shutdown:** waiting tasks finish, cancel, or fail clearly per policy.

A useful invariant for an executor with a bounded queue and without `CallerRunsPolicy` is:

\[
active\le C,\qquad queued\le K,\qquad accepted\le C+K.
\]

With semaphore-based in-flight limits, also assert `permitsInUse ≤ limit` across all success, failure, rejection, and cancellation paths. Run tests concurrently to catch race conditions when two tasks finish and release permits simultaneously.

## 15. Practice Exercises

**Exercise 1 — Compute Service Capacity.** A worker handles one task in 80 ms on average. With 10 workers, what is the ideal service rate in tasks/sec? Is a sustained source rate of 150 tasks/sec stable long-term?

**Exercise 2 — Time to Fill Queue.** A queue currently holds 100 tasks with capacity 1,000. Arrival rate is 600 tasks/sec and service rate is 450 tasks/sec. Ignoring bursts and variance, how long until the queue fills?

**Exercise 3 — Choose Overflow Policy.** Consider a payment-command processor and a telemetry collector needing only latest state. For each, choose among reject, backpressure, spill, drop oldest, and coalesce; explain the business risks.

**Exercise 4 — Demand vs. Concurrency.** A subscriber calls `request(50)` and forwards every item to an executor with 4 workers and queue size 100. What is bounded by demand? What is bounded by the executor? How many tasks from this demand can sit in the executor under that configuration?

**Exercise 5 — Analyze `CallerRunsPolicy`.** An executor has 4 workers and a full queue. The caller is an event-loop thread serving many connections. Why can `CallerRunsPolicy` cause trouble even though it slows the producer?

**Exercise 6 — Permit Lifecycle.** A function acquires a semaphore permit and calls `CompletableFuture.supplyAsync`. Identify two paths where the permit must be released: task accepted and run; executor rejects before running. What happens if release is only inside the supplier's `finally`?

### Reference Hints

- **Exercise 1:** One worker has ideal capacity `1 / 0.08 = 12.5` tasks/sec. Ten workers provide ~125 tasks/sec. A 150 tasks/sec source exceeds capacity, so backlog grows long-term.
- **Exercise 2:** Backlog growth rate is `600 - 450 = 150` tasks/sec. 900 slots remain; queue fills in roughly `900 / 150 = 6 seconds`.
- **Exercise 3:** Payments require preservation: prefer backpressure, controlled rejection, or durable spill; drop/coalesce risk losing commands. Latest-state telemetry can coalesce/drop oldest if history is unnecessary, while documenting sample-loss semantics.
- **Exercise 4:** `request(50)` lets the publisher emit at most 50 additional items under unconsumed demand. The executor limits active running tasks to 4 and queued tasks to 100; here, 50 tasks from demand can sit in the executor—at most 4 running and up to 46 queued if all are submitted, excluding other tasks.
- **Exercise 5:** When full, the event loop runs the task itself and may block on I/O or heavy CPU, stalling all other connections on that event loop. Caller-runs fits only when the caller can safely run work synchronously.
- **Exercise 6:** If the task runs, release in the supplier's `finally` upon completion. If `supplyAsync` throws a synchronous rejection before running the supplier, release in `catch` at the submit site. Releasing only inside the supplier leaks permits on executor rejection.

## 16. Summary

Bounding running tasks and bounding pending tasks are two distinct mechanisms: **concurrency limits** protect workers and downstream resources; **pending limits** bound backlogs and wait times. An executor with `C` workers and queue capacity `K` normally holds at most `C+K` tasks, while semaphore or demand-based in-flight limits also control tasks waiting on I/O.

In **DATAFLOW_PROGRAMMING**, schedulers require explicit admission control, bounded queues, overflow policies aligned with data semantics, and observability over queue wait, active, in-flight, and rejected tasks. `CompletableFuture` does not bound future creation on its own, and Reactive Streams demand does not guarantee callback concurrency limits. Enforce bounds at the proper resource boundaries, release slots on every completion path, and test under overload so the pipeline stays stable.
