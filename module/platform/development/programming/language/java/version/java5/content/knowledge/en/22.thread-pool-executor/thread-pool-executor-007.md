# RejectedExecutionHandler and Task Rejection Scenarios

## 1. Why does ThreadPoolExecutor reject a task?

`ThreadPoolExecutor` manages a group of workers to execute tasks submitted by the application. When load increases, the pool may have no idle workers left and the work queue may be full. At that point, the executor needs a policy defining what happens to the new task.

Besides overload scenarios, the executor also rejects tasks after shutting down. Therefore, **rejection is not solely synonymous with overload**; it can also reflect that the executor lifecycle has ended or the acceptance policy has closed.

Java provides the `RejectedExecutionHandler` interface to define behavior when `ThreadPoolExecutor` cannot accept a task. Built-in policies include `AbortPolicy`, `CallerRunsPolicy`, `DiscardPolicy`, and `DiscardOldestPolicy`.

These APIs belong to `java.util.concurrent`, introduced in Java 5 and still used in modern Java. They are particularly important when building services with fluctuating load, resource limits, and requirements for clear feedback when more work cannot be accepted.

This lesson belongs to the **ThreadPoolExecutor** chapter of module `JAVA_VERSION_JAVA5`. The focus is on conditions that trigger rejection, how to choose a handler, effects on `execute` and `submit`, the risk of incomplete Futures when dropping tasks, and how to observe and operate pools safely.

## 2. The RejectedExecutionHandler contract

`RejectedExecutionHandler` is a small interface:

```java
public interface RejectedExecutionHandler {
    void rejectedExecution(
        Runnable r,
        ThreadPoolExecutor executor
    );
}
```

When `ThreadPoolExecutor` cannot accept a `Runnable`, it calls `rejectedExecution` with:

- `r`: the rejected task. If the caller used `submit`, this object is usually a wrapper implementing `RunnableFuture`/`FutureTask`, not necessarily the original `Runnable`.
- `executor`: the pool that rejected the task, allowing the handler to inspect state or the queue as needed.

The handler can:

- Throw `RejectedExecutionException` to explicitly report that the task was not accepted.
- Run the task in the calling thread.
- Drop the task.
- Drop a waiting task and retry accepting the new task.
- Record the rejection or forward to another handling mechanism per application policy.

**The handler does not automatically decide retry, rollback, or guarantee task execution.** Each policy must make clear what signal the caller receives and the task's state after rejection.

### 2.1. Where does rejection occur in execute?

At a high level, `ThreadPoolExecutor.execute(command)` coordinates worker count, pool state, and the work queue in the following order:

```text
Nhận task
   |
   v
Worker count < corePoolSize?
   | Có
   v
Thử tạo worker chạy task
   |
   +---- thành công ----> Đã nhận task
   |
   +---- thất bại
   v
Pool còn RUNNING?
   | Có
   v
Thử đưa task vào work queue
   |
   +---- thành công ----> Kiểm tra lại trạng thái pool
   |                         |
   |                         +--> nếu đã shutdown: gỡ task và reject
   |                         |
   |                         +--> nếu worker count = 0: thử tạo worker
   |
   +---- queue không nhận được
   v
Thử tạo worker mới đến maxPoolSize
   |
   +---- thành công ----> Đã nhận task
   |
   +---- thất bại ----> Gọi RejectedExecutionHandler
```

This is a conceptual diagram; adding workers and checking state are coordinated by internal implementation operations. Points to remember:

1. If the worker count is still below `corePoolSize`, the pool usually prioritizes creating a worker to run the new task.
2. Once core is reached, the pool usually tries placing the task into the work queue.
3. Only when the queue cannot accept more does the pool try increasing workers beyond core, up to `maximumPoolSize`.
4. If the executor has shut down or cannot create more workers, the task is passed to the rejection handler.

This explains why **the queue directly affects when the pool grows workers and when rejection occurs**.

### 2.2. Queue configuration determines how the pool saturates

| Work queue type | Characteristics | Consequence for the pool |
| --- | --- | --- |
| `ArrayBlockingQueue` | Fixed capacity limit | When full, the pool can grow workers up to max and then reject |
| `LinkedBlockingQueue` without specified capacity | In practice often used as a very large/hard-to-fill queue | The pool usually queues after core; `maximumPoolSize` has little effect |
| `LinkedBlockingQueue` with capacity | Bounded queue | Can grow workers after the queue is full |
| `SynchronousQueue` | Stores no elements; requires a worker to receive directly | The pool can rapidly grow workers up to max; then reject if handoff is impossible |

A `ThreadPoolExecutor` with an unbounded queue usually does not grow workers beyond `corePoolSize` under normal conditions, because `offer` to the queue keeps succeeding. If submission rate exceeds processing rate, the queue can grow very large and create memory pressure even before any rejection appears.

Therefore, choosing a large `maximumPoolSize` is not enough to control load if the work queue is unbounded. Core, max, queue capacity, worker keep-alive time, and rejection policy must be designed together.

## 3. Four built-in rejection policies

`ThreadPoolExecutor` provides four standard handlers. They differ significantly in the signal returned to the caller and how they affect load.

| Handler | Behavior on rejection | Suitable when |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Clear error reporting is needed for the caller to decide |
| `CallerRunsPolicy` | Runs task in the calling thread if executor has not shut down | Slowing down the producer can serve as a form of load throttling |
| `DiscardPolicy` | Silently drops the new task | Suitable only when task loss is acceptable behavior and separate monitoring exists |
| `DiscardOldestPolicy` | Removes the element at the head of the work queue and retries executing the new task if the pool has not shut down | Suitable only when waiting work can be dropped under a clear policy |

### 3.1. AbortPolicy: explicit rejection

`AbortPolicy` is the default policy of `ThreadPoolExecutor`. When a task is rejected, it throws `RejectedExecutionException`:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    2,
    4,
    60L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<Runnable>(100),
    new ThreadPoolExecutor.AbortPolicy()
);
```

The caller can catch the exception at the task submission site:

```java
try {
    executor.execute(task);
} catch (RejectedExecutionException ex) {
    recordRejectedRequest();
    return serviceUnavailable();
}
```

Advantages:

- The caller clearly knows the task was not accepted on that call.
- Can return an error code, perform bounded retries, reduce submission rate, or switch to a fallback.
- Does not silently lose work.

The limitation is that the caller must have a rejection-handling strategy. If not caught or handled at the appropriate layer, the exception can propagate to the request handler or calling thread.

**Do not retry infinitely inside the handler.** If the pool is overloaded, continuous retries can worsen the situation and hold caller resources longer.

### 3.2. CallerRunsPolicy: running in the submitting thread

`CallerRunsPolicy` runs the rejected `Runnable` directly in the thread that called `execute`/`submit`, provided the executor has not shut down:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    2,
    4,
    60L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<Runnable>(50),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
```

If the pool is saturated yet still active, the caller must perform the work itself. This can slow down the producer, creating **natural feedback/backpressure**: submission rate drops because the submitting thread must spend time running the task.

However, there are consequences to anticipate:

- HTTP request handling threads, UI event loops, or coordinator threads can be tied up running background work.
- Latency of the `execute`/`submit` call increases.
- If the caller holds a lock that the task needs, deadlock can occur.
- If the task assumes it only runs in a worker with special context/thread-locals, running in the caller can alter behavior.
- When the executor has shut down, `CallerRunsPolicy` does not run the task; it ignores the task per built-in behavior.

`CallerRunsPolicy` is not a substitute for a bounded queue; it is a policy that shifts rejected work onto the submitting thread. Use it when the caller can afford running the task and slowing the producer is helpful.

### 3.3. DiscardPolicy: silently dropping new tasks

`DiscardPolicy` neither throws an exception nor runs the task:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    2,
    2,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<Runnable>(20),
    new ThreadPoolExecutor.DiscardPolicy()
);
```

The caller may proceed as if the submission succeeded, even though the task was not actually executed. This is only suitable for work that **can be lost** per business requirements, such as a best-effort telemetry update that already has another aggregation mechanism.

Do not use this policy for payments, order submission, critical data updates, or auditable work without compensating and loss-detection mechanisms.

#### Special risk when using submit

`ExecutorService.submit(task)` usually creates a `FutureTask` and calls `execute` with that wrapper. If `DiscardPolicy` silently drops the wrapper, the caller may still have received a `Future`, yet the task never runs and the Future may never transition to a completed state.

Result:

```java
Future<?> future = executor.submit(task);

// Nếu chính sách âm thầm discard FutureTask,
// lời gọi này có thể chờ mãi:
future.get();
```

This is an important reason not to casually use discard policies with submitted tasks. If the system needs to drop tasks, ensure the dropped Future is marked cancelled or the caller receives a clear rejection signal.

### 3.4. DiscardOldestPolicy: dropping the queue head

`DiscardOldestPolicy` attempts to remove the element at the head of the work queue with `poll()`, then calls `execute` again for the new task if the executor has not shut down:

```java
new ThreadPoolExecutor.DiscardOldestPolicy()
```

The name "Oldest" can be misleading. More accurately, the handler drops **the element currently at the head of the queue**. With a FIFO `ArrayBlockingQueue`, the head element is usually the longest-waiting task. But with a priority-ordered queue, the head element may be the highest-priority task, not necessarily the oldest task in time.

Things to keep in mind:

- The task removed from the queue can be lost without notifying the original caller.
- If the dropped task is a `FutureTask` created by `submit`, the old task's Future may never complete unless cancelled.
- The handler retries submitting the new task; in a contended environment, the resubmission can still be rejected.
- If the executor has shut down, the policy does not run the new task.

Use only when business semantics accept dropping waiting work and clearly define **which tasks may be lost**. Do not treat the policy name as proof that the system always drops the chronologically oldest task.

## 4. Comparing execute and submit when rejection occurs

The same rejection handler can receive tasks submitted via `execute` or `submit`, but the passed object and how the caller observes the result differ.

| Scenario | `execute(Runnable)` | `submit(Runnable/Callable)` |
| --- | --- | --- |
| Task accepted | No handle returned | Returns `Future` |
| `AbortPolicy` rejects | `RejectedExecutionException` propagates out of the call | `RejectedExecutionException` propagates out of `submit`; no valid Future returned for the rejected submission |
| `CallerRunsPolicy` runs task | Task runs in the caller | FutureTask wrapper runs in the caller; Future may complete before `submit` returns |
| `DiscardPolicy` drops task | Caller gets no signal via return value | Can return a Future, yet the Future never completes |
| `DiscardOldestPolicy` drops queued task | Old task dropped, new task retried | Old task's Future can hang if wrapper is dropped without cancelling |

### 4.1. Rejection differs from task failure

Two points in time must be distinguished:

- **Rejection:** the executor did not accept the task. With `AbortPolicy`, the error occurs during the `execute`/`submit` call.
- **Task failure:** the executor accepted the task and it started running, yet its body threw an exception. With `submit`, the error is usually stored in the Future and read by the caller via `get()` as `ExecutionException`.

Do not merge these two error types into a single "task failed" metric. They require different operational actions: rejection usually relates to load or lifecycle; task failure usually relates to logic, data, or external dependencies.

### 4.2. Do not abandon Futures when policy can discard

If the application uses `submit`, explicitly determine whether the handler can silently drop `RunnableFuture`. For tasks that must be tracked, `AbortPolicy` or a custom handler throwing `RejectedExecutionException` is usually easier to manage.

If a task-dropping policy is needed, define a mechanism to complete/cancel the dropped Future and log the reason. Never leave a caller waiting on a Future that the system has no remaining path to complete.

## 5. Example reproducing rejection deterministically

The following example configures one worker and one queue slot. When the worker is busy and the queue already holds one task, the third task is rejected by `AbortPolicy`.

Create file `RejectionDemo.java`:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class RejectionDemo {

    public static void main(String[] args) throws InterruptedException {
        final CountDownLatch started = new CountDownLatch(1);
        final CountDownLatch release = new CountDownLatch(1);

        ThreadPoolExecutor executor = new ThreadPoolExecutor(
            1,
            1,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<Runnable>(1),
            new ThreadPoolExecutor.AbortPolicy()
        );

        Runnable blockingTask = new Runnable() {
            @Override
            public void run() {
                started.countDown();
                try {
                    release.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        };

        Runnable queuedTask = new Runnable() {
            @Override
            public void run() {
                System.out.println("queued task executed");
            }
        };

        try {
            executor.execute(blockingTask);
            started.await();              // Worker chắc chắn đang bận.
            executor.execute(queuedTask);  // Queue một phần tử đã đầy.

            try {
                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        System.out.println("third task");
                    }
                });
            } catch (RejectedExecutionException ex) {
                System.out.println("rejected=" + ex.getClass().getSimpleName());
            }
        } finally {
            release.countDown();           // Cho worker thoát.
            executor.shutdown();

            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Compile and run:

```bash
javac RejectionDemo.java
java RejectionDemo
```

Observed output:

```text
rejected=RejectedExecutionException
queued task executed
```

Print ordering can vary if the queued task executes very quickly after the gate opens in `finally`; however, the third task was deterministically rejected before releasing the worker.

Why does the example deterministically reach saturation?

1. `started.await()` guarantees the first task has started and the single worker is held at `release.await()`.
2. `ArrayBlockingQueue<Runnable>(1)` has only one slot; the second task occupies that slot.
3. The third task cannot create a second worker because `maximumPoolSize == 1`, nor enter the queue because the queue is full.
4. `AbortPolicy` throws `RejectedExecutionException` directly at the `execute` call.
5. `finally` always opens the gate and shuts down the pool to avoid keeping the worker alive if an error occurs.

The example does not use `Thread.sleep` to guess thread timing. `CountDownLatch` establishes clear coordination conditions.

## 6. Writing a custom RejectedExecutionHandler

Built-in policies are not always sufficient. A system may need to record metrics, structured logs, or attach business error codes before rejecting.

Example handler that records pool information and then throws an explicit exception:

```java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.RejectedExecutionHandler;
import java.util.concurrent.ThreadPoolExecutor;

public final class ReportingAbortPolicy
        implements RejectedExecutionHandler {

    @Override
    public void rejectedExecution(
            Runnable task,
            ThreadPoolExecutor executor) {

        // Chỉ ghi metric/trạng thái, tránh log payload nhạy cảm.
        System.err.println(
            "task rejected: shutdown=" + executor.isShutdown()
            + ", active=" + executor.getActiveCount()
            + ", poolSize=" + executor.getPoolSize()
            + ", queueSize=" + executor.getQueue().size()
        );

        throw new RejectedExecutionException(
            "Executor cannot accept the task"
        );
    }
}
```

This handler preserves explicit rejection behavior like `AbortPolicy` while adding an observation point. The numbers `getActiveCount()`, `getPoolSize()`, and `getQueue().size()` are approximate monitoring information at read time; state can change immediately afterward, so do not use them as atomic checks to decide whether to accept a task.

### 6.1. Principles when writing a handler

- **Fast and non-blocking:** the handler usually runs right on the thread calling `execute`/`submit`. If the handler waits indefinitely for space, it can stall requests or workers.
- **No infinite retries:** calling `executor.execute(task)` again inside the handler without a bound can cause rejection recursion or loops while the pool remains saturated.
- **Distinguish shutdown from saturation:** rejection from lifecycle closure needs different handling from load rejection.
- **Do not silently lose Futures:** if the handler drops a `FutureTask`, have a policy to mark it cancelled or report an error to the Future owner.
- **Do not log sensitive data:** `Runnable.toString()` or task contents may contain information that should not go into logs.
- **Keep the contract clear:** the caller needs to know whether the task ran, was queued, was rejected, or was dropped.

### 6.2. Can a custom handler forward tasks elsewhere?

You can build a handler that writes tasks to another system, but must consider:

- Is the handoff durable or only stored in memory?
- If the target system is also overloaded, what is the behavior?
- Is the caller notified that the task was redirected?
- Can duplicate execution occur if the handoff succeeds yet the caller does not receive confirmation?
- Who is responsible for retries, idempotency, and error observability?

Avoid calling a synchronous network service inside the handler without timeouts and an error policy. The handler is not the default place to implement a message broker.

## 7. CallerRunsPolicy and backpressure

`CallerRunsPolicy` is often mentioned as a way to create backpressure, yet its limitations must be understood.

Suppose a request thread continuously submits work to the pool. When the pool and queue are full, the request thread must run the task itself. During that time it cannot accept and submit more work at the old rate, thereby reducing the producer rate.

```text
Producer nhanh
     |
     v
ThreadPoolExecutor
     |
     +---- còn chỗ ----> Worker xử lý
     |
     +---- bão hòa ----> CallerRunsPolicy
                           |
                           v
                    Producer tự chạy task
                           |
                           v
                    Tốc độ gửi giảm
```

However, this is backpressure by **caller thread**, not a load-throttling protocol with deadlines or quotas. Avoid it in contexts where:

- Request-receiving threads have strict latency limits.
- An event loop must always return to process events.
- The caller holds a lock that the task needs.
- The task can call back into the same pipeline and create a circular dependency.
- Tasks have long processing durations or block on I/O.

If clearer backpressure is needed, use a semaphore limiting outstanding tasks, admission control at the API layer, rate limiting, or bounded queue mechanisms with explicit rejection feedback.

## 8. Rejection during shutdown

A task can be rejected because the executor has stopped accepting work:

```java
executor.shutdown();

// Sau shutdown, task mới bị từ chối.
executor.execute(task);
```

Distinguish:

| State | Meaning |
| --- | --- |
| `shutdown()` | Stops accepting new tasks; already-accepted tasks are allowed to finish |
| `isShutdown()` | The executor has begun shutting down |
| `isTerminated()` | The executor has finished after shutdown and all tasks have completed |
| `shutdownNow()` | Attempts to interrupt workers and returns waiting tasks that have not started |

Do not use `isShutdown()` at the caller before calling `execute()` as a guarantee against rejection:

```java
if (!executor.isShutdown()) {
    executor.execute(task); // Vẫn có thể bị shutdown giữa hai lệnh.
}
```

This is a check-then-act race. If lifecycle can change concurrently, handle `RejectedExecutionException` at the task submission point and coordinate closing the executor with its owning component.

### 8.1. shutdownNow and pending Futures

`shutdownNow()` returns the list of unstarted `Runnable`s it drained from the work queue. If these items are `FutureTask`s created by `submit`, being removed from the queue does not automatically mean the Future has been marked cancelled.

If the application must ensure callers do not wait forever on Futures, the component managing shutdown should inspect the returned tasks and cancel objects implementing `Future` when appropriate:

```java
List<Runnable> neverStarted = executor.shutdownNow();

for (Runnable task : neverStarted) {
    if (task instanceof Future<?>) {
        ((Future<?>) task).cancel(false);
    }
}
```

This is an application-side lifecycle management policy. Ensure cancellation fits business semantics; not every `Runnable` is a `Future`, and do not cast without checking.

## 9. Choosing a policy by work type

There is no single best rejection policy for every system. Base the choice on business consequences if a task is not executed.

| Work type | Selection direction | Reason |
| --- | --- | --- |
| Payments, data updates, critical commands | Usually prefer `AbortPolicy` or error-reporting custom handler | Tasks must not be silently lost; caller needs to know to handle |
| Requests eligible for bounded retry | `AbortPolicy` with caller-layer retry/backoff | Controlled retries, able to return overload errors |
| Best-effort droppable work | Can consider `DiscardPolicy` with clear metrics | Task loss is acceptable to business logic |
| Newer update replaces older waiting task | Can consider discard-oldest policy after defining semantics | Keep newer work only if dropping older work is genuinely valid |
| Producer can afford running tasks | Can use `CallerRunsPolicy` | Slows producer when pool saturates |
| Submitted tasks needing explicit Future completion | Prefer explicit rejection or custom handler managing Futures | Avoid hanging Futures from discard |

For tasks with side effects, the rejection policy is only part of the design. The system may need idempotency keys, state persistence, bounded retries, and a dead-letter mechanism at the appropriate layer. `ThreadPoolExecutor` does not by itself provide durability guarantees across JVM restarts.

## 10. Observing rejections and tuning the pool

A well-operated pool should have metrics and alerts to detect rejections before incidents spread.

Observable values from `ThreadPoolExecutor`:

| API | Information |
| --- | --- |
| `getPoolSize()` | Current number of workers |
| `getActiveCount()` | Approximate number of workers executing tasks |
| `getLargestPoolSize()` | Largest number of workers ever reached |
| `getTaskCount()` | Approximate total tasks scheduled for execution |
| `getCompletedTaskCount()` | Approximate completed tasks |
| `getQueue().size()` | Number of tasks waiting in the work queue |
| `isShutdown()` / `isTerminated()` | Lifecycle state |

These values primarily serve monitoring and are usually only approximate snapshots in concurrent environments. Do not use them instead of synchronization mechanisms or admission control.

Also measure:

- Rejection count per pool and cause.
- Submission rate and completion rate.
- Queue depth and wait time in queue.
- Task execution duration.
- Number of cancelled, timed-out, or retried tasks.
- Business error rate after task acceptance.

When rejections rise, check in order:

1. Is the executor shutting down unexpectedly?
2. Is the queue too small or does the pool lack workers?
3. Are tasks blocking on I/O or holding locks too long?
4. Does producer rate exceed processing capacity long-term?
5. Are hung tasks preventing workers from returning to the pool?
6. Can load be shed, input throttled, capacity increased, or the processing model changed?

Do not solve overload merely by growing the queue unboundedly. That can turn easily observable rejections into ever-growing latency and excessive memory consumption.

## 11. Combined example: using an observable rejection handler

The following example uses a bounded queue, a handler that records metrics, and throws rejection for the caller to decide. This is a suitable choice when work must not be silently lost.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.RejectedExecutionHandler;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class ReportingRejectionDemo {

    static final class CountingAbortPolicy
            implements RejectedExecutionHandler {

        private final AtomicInteger rejected = new AtomicInteger();

        @Override
        public void rejectedExecution(
                Runnable task,
                ThreadPoolExecutor executor) {

            rejected.incrementAndGet();

            System.err.println(
                "rejected: shutdown=" + executor.isShutdown()
                + ", active=" + executor.getActiveCount()
                + ", queued=" + executor.getQueue().size()
            );

            throw new RejectedExecutionException("Capacity unavailable");
        }

        int rejectedCount() {
            return rejected.get();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        final CountDownLatch started = new CountDownLatch(1);
        final CountDownLatch release = new CountDownLatch(1);
        final CountingAbortPolicy handler = new CountingAbortPolicy();

        ThreadPoolExecutor executor = new ThreadPoolExecutor(
            1,
            1,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<Runnable>(1),
            handler
        );

        try {
            executor.execute(new Runnable() {
                @Override
                public void run() {
                    started.countDown();
                    try {
                        release.await();
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                    }
                }
            });

            started.await();

            executor.execute(new Runnable() {
                @Override
                public void run() {
                    System.out.println("queued task completed");
                }
            });

            try {
                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        System.out.println("should be rejected");
                    }
                });
            } catch (RejectedExecutionException ex) {
                System.out.println("caller observed rejection");
            }

            System.out.println("rejectedCount=" + handler.rejectedCount());
        } finally {
            release.countDown();
            executor.shutdown();

            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Key output to observe:

```text
rejected: shutdown=false, active=1, queued=1
caller observed rejection
rejectedCount=1
queued task completed
```

Log lines from workers can appear at different times; what latch coordination guarantees is that when the third task is submitted, the worker is busy and the queue already has one element. The handler counts the rejection and throws an exception so the caller clearly knows the submission was not accepted.

## 12. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking rejection only happens when the queue is full | Misses the executor shutdown case | Distinguish lifecycle and saturation |
| Using an unbounded queue and only increasing maxPoolSize | Pool usually doesn't exceed core when queue always accepts; queue can balloon | Choose queue capacity intentionally and monitor latency |
| Using `DiscardPolicy` for critical submitted tasks | Future may never complete | Reject explicitly or cancel/mark dropped Futures |
| Using `DiscardOldestPolicy` thinking it always drops the chronologically oldest task | Only drops the queue head; queues with comparators can order differently from FIFO | Understand work queue structure and business policy |
| Using `CallerRunsPolicy` on an event loop | Coordinator thread gets tied up running tasks, raising latency | Choose a handler suited to the caller type |
| Handler calling execute again infinitely | Repeated rejection, recursion, or holding threads long | Bound retries and have a clear exit condition |
| Handler blocking waiting for queue space | Can deadlock if caller is a worker or holds needed resources | Use designed admission control/backpressure |
| Only checking isShutdown before execute | Race between check and submit | Handle rejection directly at the call site |
| Treating rejection as task failure | Conflates unaccepted errors with runtime errors | Track rejected and failed separately |
| Growing queue unboundedly to stop rejections | Latency and memory can grow to dangerous levels | Limit outstanding tasks, measure load, and adjust capacity |
| Assuming shutdownNow cancels every Future in the queue | Returned FutureTasks may not be in cancelled state | Inspect and cancel unstarted tasks if policy requires |

## 13. Self-check exercises

Assume pool configuration:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    2,
    4,
    30L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<Runnable>(10),
    new ThreadPoolExecutor.AbortPolicy()
);
```

Answer:

1. When two workers are running and the queue has space, how is a new task usually handled?
2. When two core workers are busy and the queue is full, what else can the pool do before rejecting?
3. If the pool has shut down, how does `AbortPolicy` handle a new task?
4. In which thread does `CallerRunsPolicy` run a task when the pool has not shut down and is saturated?
5. When using `CallerRunsPolicy` after `shutdown()`, is a new task executed?
6. Why can `DiscardPolicy` make `Future.get()` wait forever for a task submitted via `submit`?
7. Which element does `DiscardOldestPolicy` remove from the queue?
8. With `PriorityBlockingQueue` as the work queue, is "oldest" necessarily the task submitted earliest?
9. If rejection needs to be observed while still notifying the caller, how should a custom handler be designed?
10. Why shouldn't you call `executor.isShutdown()` and then `execute()` without catching rejection?
11. `shutdownNow()` returns unstarted tasks. Why might the caller need to inspect them if they are `Future`s?
12. Beyond the queue being too small, what operational issues can continuously rising rejections reflect?

**Answers:**

1. The pool usually puts the task into the work queue if the executor is still running and the queue accepts it.
2. The pool tries creating additional workers up to `maximumPoolSize`; if none can be created, it calls the rejection handler.
3. `AbortPolicy` throws `RejectedExecutionException`.
4. The thread that called `execute`/`submit`.
5. No. The built-in handler ignores the task if the executor has shut down.
6. `FutureTask` was created, yet neither runs nor is marked cancelled; the Future state never completes.
7. The element at the head of the work queue via `poll()`.
8. No. With a priority-ordered queue, the queue head is determined by the comparator, not necessarily submission time.
9. Safely record metrics/logs and then throw `RejectedExecutionException` so the caller knows the task was not accepted.
10. The pool can shut down between the two calls; this is a check-then-act race.
11. The FutureTasks removed from the queue may not have been run or cancelled; they need to be cancelled if callers must be notified of completion.
12. The executor may be shutting down, workers may be blocked, tasks may be running too long, the producer may exceed processing capacity, or queue/pool configuration may be mismatched.

## 14. References

- [Java SE API — RejectedExecutionHandler](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/RejectedExecutionHandler.html): callback contract for handling rejected tasks.
- [Java SE API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): execution algorithm, pool configuration, queue, shutdown, and four built-in handlers.
- [Java SE API — RejectedExecutionException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/RejectedExecutionException.html): exception signaling a task cannot be accepted by the executor.
- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): Future state, results, and cancellation.
- [Java SE API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): bounded-capacity queue used in examples.

**Takeaway:** `RejectedExecutionHandler` decides what happens when `ThreadPoolExecutor` cannot accept a task because the pool has shut down or lacks acceptance capacity per worker/queue configuration. `AbortPolicy` reports errors explicitly; `CallerRunsPolicy` shifts load onto the caller; `DiscardPolicy` and `DiscardOldestPolicy` can lose work and leave Futures hanging if unmanaged. Choose a policy based on business impact, load limits, and how callers observe rejection; measure queue, workers, latency, and rejections rather than merely increasing capacity.
