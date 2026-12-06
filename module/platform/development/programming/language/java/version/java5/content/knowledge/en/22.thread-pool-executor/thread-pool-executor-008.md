# AbortPolicy, CallerRunsPolicy, and Discard Policies

## 1. When does rejection occur?

`ThreadPoolExecutor` manages worker count, the work queue, and the thread pool lifecycle. When a task is submitted via `execute` or `submit` but the executor cannot accept that task, it triggers **rejection**.

Two groups of situations commonly lead to rejection:

- **Executor has shut down:** the pool does not accept new tasks after starting to close, even if the queue has space or workers are idle.
- **Pool has reached acceptance limits:** workers have reached `maximumPoolSize`, the work queue cannot accept more tasks, and the executor cannot create additional workers.

For example, a pool has two workers and a queue with capacity two. When both workers are busy and the queue is full, the next task has nowhere to run or wait. The executor invokes `RejectedExecutionHandler` to apply the configured policy.

Rejection does not necessarily mean the task is lost. The outcome depends on the handler:

- Report an error for the caller to decide.
- Run the task on the submitting thread itself.
- Drop the new task.
- Remove a waiting task and retry accepting the new task.
- Forward the task to another storage or coordination mechanism implemented by the application.

**The rejection policy is part of the load-handling contract.** Choosing poorly can lose work, increase latency, hang Futures, or cause the system to keep accepting load beyond capacity.

## 2. RejectedExecutionHandler and four built-in policies

`ThreadPoolExecutor` accepts an object implementing the `RejectedExecutionHandler` interface:

```java
public interface RejectedExecutionHandler {
    void rejectedExecution(
            Runnable task,
            ThreadPoolExecutor executor
    );
}
```

The handler receives two pieces of information:

- `task` is the work not accepted by the executor through the normal processing path.
- `executor` is the thread pool rejecting the task, allowing the handler to inspect state or the queue if needed.

Java provides four standard policies:

| Policy | Behavior on rejection | Main outcome |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Caller receives error immediately |
| `CallerRunsPolicy` | Runs task on calling thread if pool has not shut down | Caller executes task itself, creating backpressure |
| `DiscardPolicy` | Drops new task, no error reported | Task can be silently lost |
| `DiscardOldestPolicy` | Drops task at head of queue and retries submitting new task if pool has not shut down | Replaces waiting task with new task |

If no other handler is passed, `ThreadPoolExecutor` uses `AbortPolicy` as the default.

No policy is always right. The decision depends on whether tasks are allowed to be lost, whether the caller can tolerate executing directly, and how the application needs to report errors.

## 3. When does ThreadPoolExecutor call the handler?

The `execute(command)` algorithm coordinates core size, queue, and maximum size. General model:

```text
Task mới đến
    |
    v
Số worker < corePoolSize?
    | Có
    +------> Tạo worker chạy task
    |
    Không
    v
Thử đưa task vào work queue
    |
    +-- Thành công --> Task chờ worker xử lý
    |
    +-- Thất bại
          |
          v
      Số worker < maximumPoolSize?
          | Có
          +------> Tạo worker chạy task
          |
          Không
          v
      RejectedExecutionHandler
```

The executor must also check shutdown state and handle race conditions between inserting a task into the queue and closing the pool. Thus, a task can be rejected even though it just appeared the queue accepted it, if the pool transitioned to shutdown in the meantime.

Three queue configurations lead to different rejection points:

| Work queue | Behavior when core workers are busy | Condition typically leading to rejection |
| --- | --- | --- |
| Unbounded `LinkedBlockingQueue` | Queue keeps accepting tasks | Hard to hit full queue; backlog can grow very large |
| `ArrayBlockingQueue(capacity)` | Queue accepts up to capacity | Queue is full and workers have reached maximum |
| `SynchronousQueue` | Stores no waiting tasks; needs direct worker handoff or worker creation | Cannot hand off and maximum is reached |

Besides overload, tasks submitted after `shutdown()` or `shutdownNow()` are also rejected. The handler must therefore consider pool closure as well, not just worker count and queue.

## 4. AbortPolicy: reporting errors to the caller immediately

`AbortPolicy` is the default handler. On rejection, it throws `RejectedExecutionException`:

```java
import java.util.concurrent.*;

public class AbortPolicyDemo {
    public static void main(String[] args) {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                1,
                1,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<Runnable>(1),
                new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            executor.execute(new Runnable() {
                @Override
                public void run() {
                    try {
                        Thread.sleep(1000);
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                    }
                }
            });

            executor.execute(new Runnable() {
                @Override
                public void run() {
                    System.out.println("Task đang chờ");
                }
            });

            // Worker bận và queue đã đầy; task tiếp theo bị từ chối.
            executor.execute(new Runnable() {
                @Override
                public void run() {
                    System.out.println("Task bị từ chối");
                }
            });
        } catch (RejectedExecutionException ex) {
            System.out.println("Không thể nhận task: " + ex.getMessage());
        } finally {
            executor.shutdownNow();
        }
    }
}
```

The example uses one worker and a queue holding one task. While the first task is still running, the second task sits in the queue, and the third task is rejected. The sleep duration only illustrates the busy state; in actual testing, coordinate with a latch instead of depending on timing.

Advantages:

- The caller clearly knows the task was not accepted.
- Does not silently lose work.
- The caller can return an error, perform bounded retry, record the event, or offload to a durable queue.
- Easy to detect overload via exceptions and metrics.

The drawback is that the caller must handle `RejectedExecutionException`. Without catching or translating errors at the right layer, overload can propagate into request errors. However, for critical tasks, explicit error reporting is usually safer than silently dropping work.

### 4.1. Distinguishing rejection from errors inside a task

`RejectedExecutionException` occurs at the moment the executor refuses the task. It differs from exceptions thrown by `Runnable.run()` or `Callable.call()` after the task has been accepted.

With `submit(Callable)`, an exception inside the task is usually stored in the `Future` and surfaces as `ExecutionException` when calling `get()`. By contrast, when `AbortPolicy` rejects a task, `submit` throws `RejectedExecutionException` immediately at the caller and returns no valid Future for that submission.

## 5. CallerRunsPolicy: caller runs the task itself

`CallerRunsPolicy` runs the rejected task directly on the thread that called `execute` or `submit`, provided the executor has not shut down.

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        1,
        1,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<Runnable>(1),
        new ThreadPoolExecutor.CallerRunsPolicy()
);

executor.execute(new Runnable() {
    @Override
    public void run() {
        System.out.println(
                "Task chạy trên: " + Thread.currentThread().getName()
        );
    }
});
```

The snippet above only shows configuration; to observe rejection, the worker must be made busy and the queue filled before submitting the next task.

When rejection occurs due to overload, the caller must execute the task itself rather than continuing to submit rapidly. This is a form of **backpressure**: submission speed can naturally slow down because the submitting thread must spend time processing work.

Advantages:

- Does not drop tasks merely because the pool is full.
- Does not create extra workers beyond maximum.
- Can slow down the producer, helping the system throttle load.
- For short tasks where the caller can execute safely, this is a simple way to handle overload.

Drawbacks:

- The submitting thread can be blocked for long, increasing request latency.
- The task runs in the caller's context, no longer guaranteed to run only on a pool worker.
- If the caller is an event loop, UI thread, or latency-sensitive request thread, running heavy tasks can stall the entire thread.
- The task may run while the caller holds locks or transactions; that can cause reentrancy, lock contention, or deadlock depending on design.
- When the executor has shut down, `CallerRunsPolicy` does not run the task; it ignores the task.

### 5.1. CallerRunsPolicy is not a guarantee that the task always runs

The policy's behavior is conditional: if the executor has not shut down, it calls `task.run()` on the caller; if the executor has shut down, it does not execute the task.

Therefore, if a task is submitted right as the application closes the pool, this policy can still drop the task. Do not use CallerRuns as a durability guarantee for critical work during shutdown.

## 6. DiscardPolicy: dropping new tasks

`DiscardPolicy` drops rejected tasks without throwing an exception and without running the task:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2,
        2,
        0L,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<Runnable>(10),
        new ThreadPoolExecutor.DiscardPolicy()
);
```

When the queue is full and workers have reached maximum, new tasks are dropped. When the executor has shut down, additionally submitted tasks are also dropped.

This policy is only appropriate if business requirements **tolerate task loss**. Examples might be certain high-frequency telemetry measurements where newer data is more valuable and the system already has a metric counting dropped records.

Not suitable for:

- Payments or transaction recording.
- Mandatory email/notification delivery.
- Writing data requiring auditing.
- State-update tasks where skipping causes incorrect business results.
- Work for which the caller needs confirmation of acceptance.

### 6.1. Major risk when combining DiscardPolicy with submit

`submit` usually wraps the task in a `FutureTask` and sends that wrapper through `execute`. If `DiscardPolicy` silently drops the wrapper, the caller may have received a `Future`, yet that Future **never completes**.

```java
Future<Integer> future = executor.submit(new Callable<Integer>() {
    @Override
    public Integer call() {
        return 42;
    }
});

// Nếu FutureTask bị DiscardPolicy bỏ đi,
// future.get() có thể chờ mãi vì task chưa chạy và Future chưa được complete.
```

This is more dangerous than merely losing a result: calling code can block indefinitely on `get()` because the Future remains in an incomplete state. If using a drop policy with `submit`, an additional mechanism is needed to complete the Future, report an error, or record the discarded status.

## 7. DiscardOldestPolicy: dropping the queue head and retrying

`DiscardOldestPolicy`, when the executor has not shut down, removes the element at the head of the work queue with `poll()`, then retries submitting the new task:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        1,
        1,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<Runnable>(1),
        new ThreadPoolExecutor.DiscardOldestPolicy()
);
```

Suppose:

1. The worker is running task A.
2. The queue holds task B.
3. Task C arrives when the queue is full.
4. The policy removes B from the head of the queue.
5. The policy retries submitting C; C can be placed into the queue.

Result: the new task C is kept, the old waiting task B is dropped. Task A continues running.

Important distinction: this policy **does not stop the longest-running task**. It removes the element at the head of the work queue, meaning an unstarted task in the queue according to how the queue defines head.

### 7.1. "Oldest" depends on queue ordering

With a FIFO queue like `ArrayBlockingQueue`, the head is usually the longest-waiting task. However, `ThreadPoolExecutor` accepts many kinds of `BlockingQueue`; `poll()` always takes **the head per the queue's rule**, with no universal timestamp managed by the executor.

For example, if using a priority queue such as `PriorityBlockingQueue`, the head may be the highest-priority task per the comparator, rather than the earliest-submitted task. Thus, the name `DiscardOldestPolicy` does not guarantee dropping the chronologically oldest task for every queue type.

### 7.2. Risk with queues holding no waiting elements

With `SynchronousQueue`, the queue stores no waiting tasks; `poll()` typically retrieves no element. If the pool continues rejecting the task and the policy keeps calling `execute`, a chain of repeated rejections or deep recursion can occur. Do not apply `DiscardOldestPolicy` mechanically with a direct-handoff queue; choose an appropriate handler or write a custom policy with bounded retries.

### 7.3. Futures of dropped old tasks can also hang

If task B was submitted via `submit`, the queue may be holding B's `FutureTask`. When `DiscardOldestPolicy` calls `poll()` and discards that wrapper, B's Future may not be completed or cancelled. A caller holding Future B and calling `get()` may wait indefinitely.

Therefore, this policy must be used very cautiously if tasks have Futures whose results or terminal status callers expect.

## 8. Comparing the four policies by application semantics

| Criterion | AbortPolicy | CallerRunsPolicy | DiscardPolicy | DiscardOldestPolicy |
| --- | --- | --- | --- | --- |
| Newly rejected task | Reports exception | Caller runs task | Drops new task | Drops queue head and retries new task |
| Caller gets clear error signal | Yes | No while pool is active | No | No |
| Creates backpressure | Via exception if caller throttles | Yes, by caller running task | No | Not directly |
| Can lose tasks | Does not drop tasks itself | Can drop on shutdown | Yes | Yes, queued task is removed |
| Risk of incomplete Future | No if rejection is reported to caller | Possible on shutdown | Yes | Yes for task removed from queue |
| Fits critical tasks | Yes, if caller handles rejection | Conditionally, requires caller control | No | Usually no |
| Fits droppable tasks | Possible, though throws exception | Possible if caller can run | Yes | Conditionally, understanding queue order |

Do not evaluate a policy solely on whether it throws an exception. Also ask:

- Is task loss permitted?
- Can the caller run the task without violating latency or thread-affinity?
- Must Futures always reach a completed state?
- On shutdown, how are new and waiting tasks handled?
- Must tasks be persisted durably for retry after process restart?

## 9. Writing a custom RejectedExecutionHandler

When the four standard policies do not satisfy the business contract, a custom `RejectedExecutionHandler` can be implemented. Example handler that records a metric and then reports an error:

```java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.RejectedExecutionHandler;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.atomic.AtomicLong;

final class CountingAbortPolicy implements RejectedExecutionHandler {
    private final AtomicLong rejectedCount = new AtomicLong();

    @Override
    public void rejectedExecution(
            Runnable task,
            ThreadPoolExecutor executor) {
        rejectedCount.incrementAndGet();

        throw new RejectedExecutionException(
                "Task rejected; poolShutdown=" + executor.isShutdown()
                + ", queueSize=" + executor.getQueue().size()
        );
    }

    public long getRejectedCount() {
        return rejectedCount.get();
    }
}
```

This example keeps the fail-fast semantics of `AbortPolicy` and adds a counter. In production, feed metrics into a monitoring system and avoid generating excessive logs when the pool is continuously overloaded.

A custom handler can:

- Increment a counter and emit metrics.
- Write the task to a durable queue or external broker.
- Return a clear business error to the caller.
- Apply bounded retry with backoff.
- Forward the task to another executor designed to take overflow load.

Things to avoid:

- **Infinite retry** by calling `executor.execute(task)` again inside the handler without changing acceptance conditions.
- Blocking indefinitely inside the handler, stalling the submitting thread.
- Throwing an inappropriate exception or swallowing errors so the caller mistakenly thinks the task was accepted.
- Writing data to a non-durable location and claiming the task is guaranteed.
- Invoking the handler on a thread holding a lock while the handler waits for a resource held by another thread needing that lock.

The handler must have a clear contract: whether the task was run, durably stored, handed off, or rejected for the caller to handle.

## 10. submit, Future, and rejection policies

The difference between `execute` and `submit` becomes especially critical with policies that silently drop tasks.

| Submission method | Object executor receives | When AbortPolicy rejects | When DiscardPolicy drops task |
| --- | --- | --- | --- |
| `execute(runnable)` | Original Runnable | Caller receives `RejectedExecutionException` | No signal unless handler reports one |
| `submit(runnable)` | FutureTask wrapping Runnable | Caller receives `RejectedExecutionException` immediately on submit | Future may never complete |
| `submit(callable)` | FutureTask wrapping Callable | Caller receives `RejectedExecutionException` immediately on submit | Future may never complete |

When `submit` succeeds, the Future lets the caller observe the task's result and error. Yet a handler that returns normally after dropping the task prevents the caller from inferring the task ran merely from `submit` not throwing an exception.

This creates an important design rule:

**If using Future, every path of a task must have an explicit terminal state** — success, failure, or cancelled. A handler should not silently discard a `FutureTask` without completing/cancelling it or notifying the caller.

With `DiscardOldestPolicy`, not only the new task, but also the Future of the old task evicted from the queue can hang. Avoid discard policies if the system needs to track individual outcomes for each submission.

## 11. Rejection during shutdown

Rejection does not only appear when the pool is full. After `shutdown()` is called, the executor accepts no new tasks. Previously accepted tasks still finish under normal shutdown policy.

Policy behavior when the pool is shut down:

| Policy | Behavior when executor has shut down |
| --- | --- |
| AbortPolicy | Throws `RejectedExecutionException` |
| CallerRunsPolicy | Does not run task |
| DiscardPolicy | Drops task |
| DiscardOldestPolicy | Does not dequeue and does not resubmit task |

Thus, CallerRuns is not a fallback for all situations. If the pool is closed, it does not execute the task on the caller.

Additionally, `shutdownNow()` requests stopping and returns the list of unstarted waiting tasks. Returned tasks do not automatically have a success result; if they are FutureTasks, the managing side may need to cancel or mark status per the application contract.

A clear shutdown sequence should be defined:

1. Stop accepting new requests or work at the application layer.
2. Call `shutdown()` so the executor stops accepting new tasks.
3. Wait for already-accepted tasks to complete within a deadline.
4. If timed out, call `shutdownNow()` per the stop policy.
5. Handle tasks rejected during closure and tasks returned from the queue.

## 12. Choosing a policy by task criticality

A practical guide:

| Task type | Selection direction | Reason |
| --- | --- | --- |
| Transactions or data updates that must not be lost | AbortPolicy + durable error/retry handling | Caller knows it was not accepted |
| Requests that can tolerate extra latency and tasks safe to run on caller | CallerRunsPolicy | Creates natural backpressure |
| Telemetry droppable under published policy | DiscardPolicy + dropped metric | Avoids blocking the main path |
| Newer task replaces older waiting task with clear priority rules | Consider DiscardOldestPolicy or specialized handler | Keeps newer task, yet requires understanding queue head |
| Work guaranteed to be processed after process restart | Durable queue/broker or state persistence before submit | In-memory rejection handler provides no durability |

Several concrete scenarios:

- **Sending order confirmation emails:** do not drop silently; report an error or route to a durable queue with retries.
- **Refreshing cache by key:** an older update can be dropped if a newer task completely supersedes it, but coalesce by key rather than arbitrarily dropping the queue head.
- **High-frequency metric collection:** partial data drops may be acceptable if a counter tracks drops and those metrics are not used as business data of record.
- **Request-handling API server:** CallerRuns can force request threads to execute heavy work, raising latency and reducing capacity to accept other requests. Measure load and consider returning overload errors instead of running tasks on callers.

## 13. Backpressure is not just CallerRunsPolicy

Backpressure is how producers are throttled when consumers or workers cannot keep up. CallerRuns is one simple approach, not the only one.

Other options:

- **Bounded queue:** limits waiting tasks, exposing overload early.
- **Semaphore:** limits concurrent operations before submitting into the executor.
- **Admission control:** rejects requests at the API layer before creating tasks.
- **Rate limiting:** limits submission rate over time.
- **Durable broker:** stores tasks for later processing, combined with retry and dead-letter policies.
- **Load shedding:** proactively drops less important work when the system is overloaded.

Example using `Semaphore` to limit the number of currently accepted work items:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

final class LimitedSubmitter {
    private final Executor executor;
    private final Semaphore permits;

    LimitedSubmitter(Executor executor, int maxInFlight) {
        this.executor = executor;
        this.permits = new Semaphore(maxInFlight);
    }

    public void submit(final Runnable task) {
        if (!permits.tryAcquire()) {
            throw new RejectedExecutionException("Too many in-flight tasks");
        }

        try {
            executor.execute(new Runnable() {
                @Override
                public void run() {
                    try {
                        task.run();
                    } finally {
                        permits.release();
                    }
                }
            });
        } catch (RuntimeException ex) {
            permits.release();
            throw ex;
        }
    }
}
```

This is a minimal example for tasks submitted with `execute`. It releases the permit when the task finishes or when the executor throws a synchronous error on submission. If extending to `submit`, Future state, task cancellation, and discarded-task paths must also be designed so permits or Futures are never held forever.

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using DiscardPolicy for critical tasks | Tasks are lost without the caller knowing | Use AbortPolicy or durable persistence mechanisms |
| Using CallerRuns on an event loop | Event loop gets blocked by heavy tasks | Reject requests or throttle at the admission layer |
| Thinking CallerRuns always runs the task | When the executor shuts down, the task does not run | Handle shutdown/rejection separately |
| Thinking DiscardOldest drops the longest-running task | It drops the queue head, without touching running workers | Understand `BlockingQueue` ordering |
| Using DiscardOldest with a priority queue thinking it drops the oldest task | The head may be the highest-priority element | Use a FIFO queue or a business-specific handler |
| Using DiscardOldest with SynchronousQueue | Can cause repeated/recursive rejection retries | Choose another policy or a bounded handler |
| Dropping FutureTask while still awaiting Future.get | Future may never complete | Do not use silent discard with Future without explicit completion/cancellation |
| Measuring only exception count without counting dropped tasks | Silent data loss goes unseen when using DiscardPolicy | Separate metrics for dropped tasks and rejections |
| Retrying immediately infinitely inside the handler | Creates rejection loops, increases load, and risks recursion | Use bounded retry, backoff, and changed conditions |
| Failing to distinguish overload rejection from shutdown rejection | Mishandling task lifecycle | Check executor state and closure policy |
| Using CallerRuns as a substitute for capacity planning | Callers can overload, latency spikes sharply | Combine bounded queues, metrics, and admission control |

## 15. Practice exercises

**Exercise 1 — Observing AbortPolicy.** Create a one-worker pool with queue capacity one. Use a latch to hold the worker busy, submit one task into the queue, and then submit a third task. Catch `RejectedExecutionException` and record which task runs, which waits, and which gets rejected.

**Exercise 2 — CallerRuns.** Keep the pool full and submit the next task using `CallerRunsPolicy`. Print the thread name inside the task to confirm it runs on the caller thread. Then shut down the pool and submit a new task; observe that the task does not run.

**Exercise 3 — Dropped Future.** Submit a Callable via `submit` into an executor using `DiscardPolicy` while full. Observe that the Future does not complete. Explain why `get()` can wait indefinitely and propose how to avoid it.

**Exercise 4 — DiscardOldest.** Use a small-capacity FIFO queue. Hold the worker busy, put two tasks in the queue, then submit a third task. Mark task order to identify that the task at the queue head is dropped. Repeat with a priority queue and explain the difference.

**Exercise 5 — Custom handler.** Write a handler that increments an `AtomicLong` counter, logs metrics, and throws `RejectedExecutionException`. Verify the counter increments properly both when the pool is full and when the executor has shut down.

**Exercise 6 — Choosing a policy.** For three workloads—recording transactions, sending non-critical metrics, and refreshing replaceable caches—choose an appropriate policy or admission architecture. Explain how to guarantee no data loss for the critical workload.

## 16. Key takeaways

- `RejectedExecutionHandler` is invoked when `ThreadPoolExecutor` cannot accept a task, usually due to pool shutdown or reaching worker and queue limits.
- `AbortPolicy` reports errors via `RejectedExecutionException`; it is the default policy and lets callers know the task was not accepted.
- `CallerRunsPolicy` runs tasks on the caller when the pool has not shut down, creating backpressure while risking higher latency or blocking event loops; when shut down, it ignores tasks.
- `DiscardPolicy` silently drops the new task; `DiscardOldestPolicy` drops the queue head and retries submitting the new task, which is not necessarily the chronologically oldest task for every queue type.
- Silent discard can leave a dropped `FutureTask` never completing; `Future.get()` can wait indefinitely without a separate completion/cancellation mechanism.
- Choose a policy based on task criticality, ability to execute on the caller, queue ordering, shutdown behavior, and error observability requirements.
- Backpressure must be designed across queues, admission control, semaphores, rate limits, and durable queues; a rejection handler does not replace capacity planning.
