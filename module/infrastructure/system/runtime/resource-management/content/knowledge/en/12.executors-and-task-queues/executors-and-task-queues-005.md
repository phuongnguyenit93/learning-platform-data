# RejectedExecutionHandler and Overload Response Policies

## 1. Why Must an Executor Have a Rejection Policy?

A runtime application often receives requests, messages, or background jobs faster than workers can immediately process them. `ThreadPoolExecutor` uses threads to execute tasks and a queue to hold waiting tasks. Both worker count and queue capacity are finite resources that must be controlled.

When workers reach their limit and the queue cannot accept more tasks, the executor cannot keep accepting work indefinitely. It needs a rule to decide whether a new task is rejected, executed on the submitting thread, dropped, or handled by a custom mechanism. That rule is implemented via `RejectedExecutionHandler`.

A rejection policy is part of overload handling design, not merely a thread pool configuration detail. It affects:

- Latency of requests and submitting threads.
- Enforcement of heap, queue, and thread bounds.
- Whether tasks can be lost.
- Wait times and recovery behavior when dependencies are slow.
- How the system returns errors, retries, or applies backpressure.
- Behavior while the executor is shutting down.

An appropriate policy must reflect the semantics of the work. Sending an email, updating an account balance, processing a telemetry event, and generating a thumbnail do not share the same requirements for data loss, ordering, deadlines, or retries.

## 2. When Does ThreadPoolExecutor Reject a Task?

A `ThreadPoolExecutor` has key parameters:

- `corePoolSize`: core workers the executor tries to maintain.
- `maximumPoolSize`: maximum number of workers that can be created.
- `keepAliveTime`: duration excess non-core workers can wait for tasks before terminating.
- `workQueue`: queue holding tasks waiting for execution.
- `RejectedExecutionHandler`: how tasks are handled when the executor cannot accept them.

For an `execute(task)` call, the typical processing order is:

1. If current workers are fewer than `corePoolSize`, the executor tries to create a new worker to run the task.
2. Once enough core workers exist, the executor tries to put the task into the queue.
3. If the queue accepts the task, the executor re-checks running state to handle races with shutdown; if needed, the task is removed from the queue and rejected.
4. If the queue does not accept the task, the executor tries to create a new worker up to `maximumPoolSize`.
5. If no more workers can be created or the executor is shut down, the handler is invoked.

Therefore, rejection can occur for two primary reasons:

- **Overload (saturation):** workers have hit `maximumPoolSize` and the queue has no remaining space.
- **Lifecycle:** the executor has shut down or is in a state that no longer accepts new tasks.

Not every `RejectedExecutionException` means load is too high. When handling errors, inspect both the executor state and queue/worker metrics.

### 2.1. Bounded Queue Configuration Example

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        16,
        60,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy()
);
```

In this example, the executor has up to 16 workers and a queue holding up to 200 tasks. When all 8 core workers are busy, new tasks can be queued. Once the queue is full, the executor can expand workers from 8 to 16. If all workers are busy and the queue is full, the next task is rejected.

The numbers are illustrative. Pool sizing must be based on workload type, CPU quota, service time, dependency counts, and memory budgets. Each queued task can retain payloads, closures, request contexts, or substantial object graphs; queue capacity is not just a task count—it is also a heap budget.

### 2.2. Why Does an Unbounded Queue Change Behavior?

If you use an unbounded queue such as `LinkedBlockingQueue` without passing a capacity, the queue can usually keep accepting tasks once core workers are busy. As a result, the executor rarely needs to create workers beyond `corePoolSize`; `maximumPoolSize` becomes practically ineffective for load scaling. Rejection due to a full queue is also unlikely to happen before memory runs out.

If arrival rate exceeds processing rate over a sustained period, the queue can accumulate tasks and grow the heap until the application slows down or hits `OutOfMemoryError`. A bounded queue turns overload into an observable condition that can be handled deliberately.

## 3. The Four Built-In Handlers

`ThreadPoolExecutor` provides four built-in policies. They behave very differently; no single handler fits every task type.

### 3.1. AbortPolicy: Rejecting with an Exception

`AbortPolicy` is the default policy. When the executor cannot accept a task, the handler throws `RejectedExecutionException`.

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4, 8,
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.AbortPolicy()
);

try {
    executor.execute(task);
} catch (RejectedExecutionException rejected) {
    // Record overload or executor shutdown.
    respondOverloaded();
}
```

Advantages:

- Callers know the task was not accepted and can return an error, retry, or use a fallback.
- Does not silently drop tasks.
- Easy to observe via metrics and logs.
- Preserves a clear execution boundary between submitting threads and workers.

Limitations:

- Callers must catch and handle the exception properly.
- Retrying immediately without backoff or limits can trigger a retry storm.
- Ignoring the exception can still lose business work even though the handler signaled an error explicitly.

This is usually the safest choice when tasks must not be lost silently and callers can respond or route work to another durable mechanism.

### 3.2. CallerRunsPolicy: Running the Task on the Submitting Thread

`CallerRunsPolicy` makes the thread calling `execute()` run the task itself if the executor is not shut down. When workers/queues are overloaded, task submission slows down because submitting threads spend time executing tasks.

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4, 8,
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.CallerRunsPolicy()
);
```

Advantages:

- Exerts natural backpressure on producers: submission slows down when the executor is busy.
- Tasks are not dropped while the executor is active and the handler runs the task.
- Can curb backlog growth in simple pipelines.

Risks:

- The submitting thread is blocked for the task's execution duration, raising request latency.
- If the submitting thread is an HTTP event loop, Netty event loop, UI thread, or latency-sensitive dispatcher thread, running heavy tasks there can stall many other requests.
- If a task submits more work to the same executor or waits on results from other tasks in the same pool, it can deadlock or shrink capacity.
- Once the executor is shut down, `CallerRunsPolicy` does not run the task; the task is skipped without throwing an exception.

Use it only when submitting threads can safely run the task, without violating thread confinement or breaking request-path latency. If tasks must still be handled after shutdown, use another persistence or coordination mechanism.

### 3.3. DiscardPolicy: Silently Dropping New Tasks

`DiscardPolicy` drops the newly rejected task without throwing an exception.

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4, 8,
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.DiscardPolicy()
);
```

This policy is appropriate only when dropping tasks does not affect correctness—for example, telemetry updates that can be skipped under overload because data is aggregated elsewhere.

The biggest risk is losing tasks without the caller knowing. With `submit()`, the executor wraps the task in a `FutureTask` and passes it to `execute()`. When `DiscardPolicy` drops that `FutureTask`, `submit()` can still return an incomplete `Future`; a caller calling `get()` may block forever unless it uses a timeout or explicit cancellation.

Therefore, do not use `DiscardPolicy` for tasks whose results are awaited via `Future`, tasks updating business state, or work requiring completion confirmation, unless the handler explicitly completes/cancels the result.

When dropping tasks is acceptable, emit a counter metric for dropped tasks, record the work type, and sample logs. Do not log every dropped task under extreme load, as logging itself can become a bottleneck.

### 3.4. DiscardOldestPolicy: Dropping the Oldest Queued Task and Retrying

`DiscardOldestPolicy` polls and discards the task at the head of the queue, then tries submitting the new task once more if the executor is not shut down.

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4, 8,
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.DiscardOldestPolicy()
);
```

This policy can suit "latest matters more than stale" streams, such as transient status updates where only the latest value is needed. However, it breaks FIFO queue semantics by dropping a task that was already waiting.

Risks:

- Old tasks are dropped without notifying their producers.
- If the evicted task is a `FutureTask` created by `submit()`, that `Future` may never complete.
- The new task can still be rejected if concurrent producers keep the queue full; retry behavior must be understood.
- Can violate event ordering or drop required intermediate steps.
- Unsuitable for exactly-once tasks or tasks with non-skippable side effects.

Choose it only when dropping old tasks is permitted by business semantics and observable. If the goal is keeping "latest state," a key-based coalescing structure or latest-value mailbox expresses the semantics far more cleanly than arbitrarily dropping the queue head.

## 4. Comparing Handlers by Work Semantics

| Handler | On Overload | Does Caller Know Task Was Rejected? | Main Risks | When to Consider |
|---|---|---|---|---|
| `AbortPolicy` | Throws `RejectedExecutionException` | Yes | Caller fails to handle exception or retries endlessly | Tasks needing confirmation where callers can return errors/fallbacks |
| `CallerRunsPolicy` | Submitting thread runs task if pool is active | No rejection exception when executed | Blocks event loops/request threads; tasks skipped after shutdown | Producer threads that can accept backpressure and safely run tasks |
| `DiscardPolicy` | Drops new task | No | Silent task loss; `Future` may hang forever | Best-effort tasks where loss is allowed and metered |
| `DiscardOldestPolicy` | Drops head of queue and retries new task | Not directly | Loses old tasks, breaks ordering, leaves old `Future` incomplete | Stale data can be superseded by newer data |

Before choosing, determine whether tasks can be lost, whether ordering is required, whether callers can wait, whether tasks have non-repeatable side effects, and whether results are tracked with `Future`.

## 5. Distinguishing `execute()` and `submit()` on Rejection

`execute(Runnable)` submits a `Runnable` for execution and returns nothing. `submit()` wraps the task in a `FutureTask` and returns a `Future` for the caller to retrieve results or inspect status.

With `AbortPolicy`, rejection throws immediately from `execute()`/`submit()`, so callers can handle it. With silent discard handlers, callers may not realize a task was dropped. In particular, the returned `Future` can remain uncompleted if its `FutureTask` was discarded from the queue.

Example avoiding indefinite waiting:

```java
Future<Result> future = executor.submit(this::calculate);
try {
    Result result = future.get(500, TimeUnit.MILLISECONDS);
    consume(result);
} catch (TimeoutException timeout) {
    future.cancel(true);
    handleTimeout();
} catch (ExecutionException failed) {
    handleTaskFailure(failed.getCause());
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    handleInterruptedWait();
}
```

The timeout on `Future.get()` only bounds how long the caller waits. It does not guarantee the task has stopped. `cancel(true)` sends an interrupt request; the task must cooperate with interruption and release resources properly.

With discard handlers, provide a way to complete or cancel the corresponding `Future` if a task is dropped. If that cannot be guaranteed, use `AbortPolicy` or a custom handler with explicit semantics.

## 6. Designing a Custom RejectedExecutionHandler

Custom handlers fit when built-in policies do not match business needs—such as recording rejections by task type, routing to a fallback, or returning structured errors to the calling layer.

### 6.1. Observable Fail-Fast Rejection Handler

Here is a simple pattern preserving fail-fast semantics:

```java
final class ObservableAbortPolicy implements RejectedExecutionHandler {
    private final Counter rejectedCounter;

    ObservableAbortPolicy(Counter rejectedCounter) {
        this.rejectedCounter = rejectedCounter;
    }

    @Override
    public void rejectedExecution(Runnable task, ThreadPoolExecutor executor) {
        rejectedCounter.increment();
        throw new RejectedExecutionException(
                executor.isShutdown()
                        ? "Executor is shut down"
                        : "Executor capacity is exhausted");
    }
}
```

`Counter` here represents an application metric counter, not a JDK standard class. In production, avoid putting request IDs or high-cardinality values into metric labels. Separate rejection counts caused by shutdown from those caused by saturation for accurate diagnosis.

### 6.2. Bounded Fallback

A handler can route tasks to a durable queue or another service. However, any fallback must be bounded and have idempotent semantics:

- Only fall back for approved task types.
- Bound the capacity or quota of the fallback destination.
- Enforce timeouts and handle errors when the fallback is unavailable.
- Use idempotency keys if tasks may be re-sent.
- Record whether tasks were accepted, rejected, or successfully routed.
- Never loop a fallback back into the same overloaded executor.

If the fallback is a broker or database, treat it as a separate dependency with its own connections, latency, quotas, and failure modes. Never treat a fallback as infinite.

### 6.3. Avoid Unbounded Blocking Inside a Rejection Handler

Some systems try to wait until queue space opens before accepting a task. Bounded waiting can exert backpressure, but blocking indefinitely inside a handler is dangerous:

- The submitting thread may be a request thread or event loop that must continue handling I/O.
- A worker making nested `execute()` calls could block waiting on the queue while that very worker must finish its task to free space.
- Shutdown can happen while the handler is blocked.
- Many concurrently blocked producers retain request contexts and payloads on the heap.

If admission waiting is needed, build a dedicated admission control layer with a semaphore or quota, explicit timeouts, and shutdown checks. Only call `execute()` after acquiring admission; if a permit cannot be obtained before the deadline, reject or return an overload error. Permits must be released exactly once when tasks complete, are cancelled before starting, or are not accepted.

Avoid arbitrarily mutating `executor.getQueue()` directly from a handler. The internal queue is exposed primarily for monitoring and debugging; direct manipulation can bypass state checks and complicate shutdown races. If you genuinely must integrate at the queue level, understand the `ThreadPoolExecutor` contract thoroughly, test under contention, and manage all removed `Future`/task instances.

## 7. Combining Rejection with Application-Level Backpressure

A handler is only the last line of defense when the executor refuses tasks. A stable system should regulate load before hitting continuous rejections.

Common strategies:

- **Concurrency limits:** semaphores or bulkheads capping concurrent requests/tasks entering a processing region.
- **Rate limits:** rate limiters capping accepted work per unit time.
- **Bounded queues:** capping waiting task counts and pending payload bytes.
- **Timeouts/deadlines:** refusing to hold tasks if remaining time is insufficient to finish usefully.
- **Upstream backpressure:** asking producers to slow down, pausing consumers, or reducing message fetch batch sizes.
- **Load shedding:** rejecting low-priority requests or droppable work early.
- **Controlled retries:** backoff, jitter, retry caps, and idempotency.

For instance, an HTTP service can translate `RejectedExecutionException` into `503 Service Unavailable` or `429 Too Many Requests` depending on overload semantics and API policy. When a retry time is known, return `Retry-After`. Never return `200 OK` if an important task was neither accepted nor durably persisted.

For message consumers, when a worker pool is overloaded, reduce fetch counts or pause the consumer. If a message was already pulled but its task was not executed, keep ack/nack and retry semantics consistent so messages are neither lost nor unexpectedly duplicated.

## 8. Designing Queues and Pools for Meaningful Rejection

### 8.1. Queue Capacity Must Reflect Wait Time and Memory

A large queue absorbs short bursts but increases wait time and heap retention. A small queue surfaces overload early but may reject bursts the system could have handled with a modest buffer.

You can estimate average queued tasks via Little's Law:

\[
L_q = \lambda \times W_q
\]

Where `λ` is the steady-state task arrival rate entering the queue and `Wq` is the average wait time in the queue. This is an average value, not a capacity to configure directly. When choosing capacity, consider bursts, service-time distributions, deadlines, and heap limits.

For example, if a queue receives 100 tasks/second on average and average wait time is 0.2 seconds, average queued tasks are around 20. A capacity of 20 does not mean it suffices for every load; a short burst or slow task can fill the queue faster.

### 8.2. Estimating Queue Memory

Queued tasks can retain payloads, closures, `FutureTask` wrappers, request contexts, and references to many other objects. If each task retains 32 KiB on average and queue capacity is 1,000, retained payloads/object graphs can reach around 31.25 MiB, excluding queue node/wrapper overhead and task size variance.

Measure actual retained heap or budget by payload size/weight. A queue bounded only by element count can still consume too much memory if some tasks hold huge object graphs.

### 8.3. SynchronousQueue vs. Buffered Queues

`SynchronousQueue` stores no waiting tasks in the usual way; each handoff requires a worker ready to receive it directly. If no worker is ready, the executor can create extra workers up to `maximumPoolSize` and then reject. This fits workloads requiring direct handoff, provided max threads are carefully capped.

Buffered queues such as `ArrayBlockingQueue` or `LinkedBlockingQueue` with bounded capacity absorb bursts. Only once the queue fills does the executor try scaling workers beyond core up to max. Queue selection therefore completely changes how the pool scales workers and when rejection triggers.

## 9. Distinguishing Saturation from Shutdown

The handler receives both the task and the executor, so it can check `executor.isShutdown()`. Separate these two cases in metrics and logs:

- **Saturation:** the executor is still running, but workers and queue have reached capacity. Callers can shed load, return 429/503, or use a fallback.
- **Shutdown:** the executor no longer accepts new work because its lifecycle is terminating. This usually indicates a wiring/lifecycle bug if producers keep submitting after the service stops.

Do not keep retrying tasks when the executor is shut down. Retries only add load to a component that will not accept tasks anymore. During shutdown, stop producers first, then drain or cancel work per lifecycle policy.

Races between shutdown and submission are normal in concurrent systems. A task may be created while the producer thinks the service is still up just as the executor transitions to shutdown. Callers must handle rejection and ensure task-allocated resources are freed if the task is not accepted.

When calling `shutdownNow()`, the executor asks running workers to stop and returns tasks still sitting unstarted in the queue. Those tasks are not executed automatically; if an element is a `FutureTask`, its corresponding `Future` may remain incomplete unless the application cancels or completes it. The shutdown procedure must handle unstarted tasks per business semantics, free prepared resources, and notify callers if work was cancelled.

## 10. Metrics and Alerting

To understand rejections, monitor both the handler and pool state:

| Metric | Meaning |
|---|---|
| `pool_size` | Current number of workers |
| `active_threads` | Workers currently executing tasks |
| `core_pool_size` / `max_pool_size` | Worker bounds |
| `queue_depth` / `queue_remaining` | Waiting tasks and remaining capacity |
| `completed_task_count` | Completed tasks |
| `task_duration` | Task execution duration |
| `queue_wait_time` | Time from enqueue to start |
| `rejected_total` | Total tasks rejected or dropped by the handler |
| `caller_runs_total` | Tasks executed on the submitting thread if tracked separately |
| `fallback_total` | Tasks successfully routed to fallback |
| `task_cancelled_total` | Cancelled tasks |

Classify rejections by cause (saturation vs. shutdown) and low-cardinality task types. Never put user IDs, request IDs, or payloads into metric labels.

Warning signs:

- Queue depth stays near capacity and queue wait climbs.
- Active threads stay at max for prolonged periods.
- Rejections rise alongside latency or error rates.
- Caller-runs increases, slowing request threads.
- Task completion lags behind task arrival.
- Heap grows with queue depth or pending bytes.
- Executor is shut down while producers continue submitting.

Do not alert on a single full-queue event alone. A brief burst can be normal if the queue drains quickly and latency stays within SLOs. Look at trends, persistence, and user impact.

## 11. HTTP-Layer Rejection Handling Example

A service can use `AbortPolicy` to fail fast when the pool is overloaded:

```java
void handleRequest(HttpRequest request, HttpResponse response) {
    RequestData data = RequestData.from(request); // DTO independent of the original request.
    try {
        executor.execute(() -> process(data));
        response.accepted();
    } catch (RejectedExecutionException rejected) {
        if (executor.isShutdown()) {
            response.serviceUnavailable("Service is stopping");
        } else {
            response.serviceUnavailable("Service is overloaded");
        }
    }
}
```

This snippet illustrates the decision flow only; `RequestData` is an application DTO. In real applications, do not retain short-lived request/response objects for asynchronous use after the framework recycles or closes them. Extract required data into an immutable DTO before submitting, and send responses according to the framework's lifecycle. If `process(data)` fails after the task was accepted, record and handle the failure via a separate async result/error mechanism; `202 Accepted` does not mean the work succeeded.

If an API returns `202 Accepted`, it should only do so after the task has been successfully accepted by the executor or a durable storage system. If tasks reside solely in memory and are lost on process restart, the API must clearly document that guarantee or use an appropriate broker/database/outbox.

## 12. Testing Rejection Policies

Do not test a handler only by invoking `rejectedExecution()` directly. Test behavior through a real executor with controlled workers and queues.

Key test cases:

1. **Full queue:** block initial workers, fill the queue, exceed max workers, and verify subsequent tasks are handled per policy.
2. **Executor shutdown:** call `shutdown()`, submit a task, and verify behavior for both policy and caller.
3. **CallerRuns:** verify the task runs on the submitting thread without breaking event loop/thread confinement.
4. **Discard:** verify dropped tasks are counted and callers do not block forever on `Future`.
5. **DiscardOldest:** verify which task is dropped, ordering matches semantics, and the evicted `Future` is handled.
6. **Retry:** verify retries enforce backoff/jitter, deadlines, and attempt caps.
7. **Fallback:** verify fallback capacity, timeouts, and idempotency handling.
8. **Shutdown race:** submit concurrently with shutdown; verify tasks are accepted, rejected, or cancelled per contract without hanging.
9. **Task cleanup:** rejected tasks leave no leaked connections, buffers, permits, or request contexts.
10. **Sustained overload:** measure queue depth, rejections, heap, latency, and throughput to verify the system does not accumulate unbounded backlogs.

To fill a queue deterministically, use test tasks waiting on a `CountDownLatch`, a small queue, and a pool with fixed core/max sizes. Always release the latch in `finally` so tests do not hang if an assertion fails.

## 13. Common Mistakes

- **Using an unbounded queue to avoid rejections:** backlogs can consume heap and inflate latency indefinitely. Use a bounded queue and backpressure.
- **Choosing `CallerRuns` for every service:** request/event loops may end up running heavy tasks. Verify submitting threads are permitted to run that work.
- **Using `Discard` for tasks with `Future`s:** `Future`s may never complete. Use `AbortPolicy` or explicitly complete/cancel `Future`s.
- **Using `DiscardOldest` without checking ordering:** old tasks may be mandatory business steps. Use only when semantics allow superseding stale data.
- **Retrying immediately on rejection:** producers pile even more load onto the executor. Use backoff, jitter, deadlines, and retry limits.
- **Assuming every rejection is saturation:** the executor may be shut down. Distinguish lifecycle state.
- **Blocking indefinitely inside the handler:** ties up request threads, risks deadlock, and grows heap. Use timed admission control.
- **Not measuring rejections:** dropped tasks or caller-runs can happen unnoticed by operations. Add proper metrics and alerts.
- **Raising `maxPoolSize` to cure all overload:** extra threads add CPU contention, stack memory, and dependency pressure. Measure the bottleneck before scaling.

## 14. Policy Selection Checklist

- Can tasks be lost? If so, under what conditions does the business permit loss?
- Do tasks require ordering or exactly-once execution?
- Can callers catch exceptions and return 429/503 or fall back?
- Can submitting threads safely run tasks inline if `CallerRuns` is used?
- Do submitted tasks return a `Future` that callers wait on?
- Is the queue bounded by both task count and total payload bytes?
- Is executor shutdown distinguished from saturation?
- Do retries enforce backoff, jitter, deadlines, and idempotency?
- Do fallbacks have bounded capacity, timeouts, and separate metrics?
- Are rejections, caller-runs, discards, and queue wait measured?
- Do rejected tasks release resources prepared before submission?
- Has the policy been tested under full queues, shutdown, and sustained overload?

## 15. Conclusion

`RejectedExecutionHandler` governs how `ThreadPoolExecutor` responds when it cannot accept a new task due to saturation or shutdown. `AbortPolicy` rejects explicitly; `CallerRunsPolicy` applies backpressure by running tasks on the submitting thread; `DiscardPolicy` drops new tasks; `DiscardOldestPolicy` drops the head of the queue and retries submitting the new task. Each choice alters semantics around task loss, ordering, latency, and `Future` completion.

Choose a policy based on business requirements and submitting-thread characteristics. Keep queues bounded, make rejections observable, cap retries and fallbacks, and stop producers before shutting down the executor. Combining the handler with admission control, timeouts, backpressure, and metrics enables the application to respond to overload predictably instead of accumulating tasks until the heap is exhausted or the entire runtime destabilizes.
