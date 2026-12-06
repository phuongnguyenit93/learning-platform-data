# corePoolSize, maximumPoolSize, and Task Acceptance Rules

## 1. Problem: in what order does the pool accept tasks?

`ThreadPoolExecutor` is an important implementation of `ExecutorService`, introduced in Java 5. It manages worker threads, the task queue, and behavior under overload. When configuring a pool, two commonly mentioned parameters are:

- `corePoolSize`: the core worker count threshold that the pool tries to maintain under default policy.
- `maximumPoolSize`: the upper limit on the number of workers the pool can create.

However, knowing only these two numbers is not enough to predict the number of workers created. **The queue type (`workQueue`) determines the next task-acceptance step after the pool has reached core size.**

For example, configuring `core = 4` and `max = 16` does not mean the pool will immediately create 16 workers. With an unbounded queue, the 5th task is usually placed in the queue and the pool may continue using only 4 workers. With a bounded-capacity queue, the pool queues waiting tasks first; when the queue is full, it then tries to increase workers from core to maximum.

This lesson focuses on the task-acceptance algorithm of `ThreadPoolExecutor`, the relationship among core, maximum, and queue, how to determine the limit of held work, and rejection scenarios. This is Java 5 knowledge that still applies in modern Java; extensions regarding virtual threads are placed in context to avoid confusing them with platform-thread pools.

## 2. Distinguishing workers, running tasks, and waiting tasks

A pool has three concepts to separate:

| Concept | Meaning |
|---|---|
| Worker thread | A thread managed by the executor, which may be running a task or idle waiting for a task |
| Active task | A task currently being executed by a worker at the time of observation |
| Queued task | A task that has been accepted into the work queue but not yet taken by a worker for execution |

`corePoolSize` and `maximumPoolSize` refer to the **number of worker threads**, not the number of running tasks and not the queue capacity.

Example `corePoolSize = 4`:

- There may be 4 workers, with only 1 worker busy and 3 workers idle.
- There may be 4 busy workers and 100 tasks waiting in the queue.
- A pool may have just been created and have no workers yet if no task has been submitted and core threads have not been prestarted.

By default, core workers are usually created **on demand**, when tasks are submitted; they do not necessarily exist as soon as the constructor runs. They can be proactively pre-created with `prestartCoreThread()` or `prestartAllCoreThreads()`.

## 3. Configuring ThreadPoolExecutor

Commonly used constructor:

```java
ThreadPoolExecutor(
    int corePoolSize,
    int maximumPoolSize,
    long keepAliveTime,
    TimeUnit unit,
    BlockingQueue<Runnable> workQueue
)
```

Example:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,                         // corePoolSize
        12,                        // maximumPoolSize
        30,                        // keepAliveTime
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200)
);
```

Meaning:

- The pool creates workers to run tasks until reaching 4 core workers.
- Once there are 4 workers, new tasks are placed into the queue if the queue can accept them.
- The queue can hold at most 200 waiting tasks.
- When the queue is full, the executor then tries to create the 5th worker, then the 6th... up to 12.
- If the queue is full and the pool already has 12 workers, new tasks are rejected.

Parameters must be valid:

- `corePoolSize >= 0`.
- `maximumPoolSize > 0`.
- `maximumPoolSize >= corePoolSize`.
- `keepAliveTime >= 0`; if timeout for core workers is enabled, keep-alive must be greater than 0.
- `unit` and `workQueue` must not be null.

The full constructor also allows supplying a `ThreadFactory` and a `RejectedExecutionHandler` to control worker creation and handle rejected tasks.

## 4. Task acceptance rules of execute()

When `execute(command)` is called while the executor is running, the main logic of `ThreadPoolExecutor` can be expressed as follows:

1. **If the current worker count is less than the core size:** try to create a new worker and hand that task directly to it.
2. **If the core size has been reached:** try to insert the task into `workQueue` using a non-blocking operation.
3. **If the queue does not accept the task:** try to create a new worker to run the task directly, provided the worker count has not reached maximum.
4. **If no more workers can be created:** invoke `RejectedExecutionHandler`.
5. **If the executor has shut down:** the task is rejected, even if the queue has space.

Diagram:

```mermaid
flowchart TD
    A["execute(task)"] --> B{"Executor đang RUNNING?"}
    B -->|"Không"| R["Reject task"]
    B -->|"Có"| C{"Worker count < core?"}
    C -->|"Có"| D["Thử tạo worker chạy task"]
    C -->|"Không"| E{"workQueue.offer(task) thành công?"}
    E -->|"Có"| F["Task được queue nhận"]
    E -->|"Không"| G{"Worker count < maximum?"}
    G -->|"Có"| H["Thử tạo worker vượt core"]
    G -->|"Không"| R
    D --> I["Worker xử lý task"]
    H --> I
    F --> J["Worker lấy task từ queue"]
    J --> I
    R --> K["RejectedExecutionHandler"]
```

This is the core order to remember:

**core → queue → maximum → reject.**

It explains why a pool with a large maximum may still not create additional workers: if the queue accepts the task, the executor does not need the worker-expansion step.

In the actual implementation, there is also a step that rechecks the state after putting the task into the queue. If shutdown occurs concurrently, the executor may remove the newly queued task and invoke the rejection handler. If the queue accepted the task but there are currently no workers, the executor also tries to create a worker to process the queue.

## 5. Numerical example: core 2, maximum 4, queue capacity 3

Suppose:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2,
        4,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(3),
        new ThreadPoolExecutor.AbortPolicy()
);
```

Suppose tasks run long enough that workers are not yet free while we submit consecutively:

| Submission | Workers before accepting task | Queue before accepting | Behavior |
|---:|---:|---:|---|
| 1 | 0 | 0 | Create worker 1 to run task 1 |
| 2 | 1 | 0 | Create worker 2 to run task 2 |
| 3 | 2 | 0 | Core reached, queue task 3 |
| 4 | 2 | 1 | Queue task 4 |
| 5 | 2 | 2 | Queue task 5, queue is full |
| 6 | 2 | 3 | Queue refuses; create worker 3 to run task 6 |
| 7 | 3 | 3 | Queue still full; create worker 4 to run task 7 |
| 8 | 4 | 3 | Queue full and maximum reached; task 8 is rejected |

In this saturated state:

- 4 tasks are running.
- 3 tasks are waiting.
- In total, the pool is holding 7 tasks.
- The 8th task is not accepted.

`corePoolSize = 2` does not mean at most two tasks run; `maximumPoolSize = 4` allows scaling up to four workers when the queue has no room left.

### 5.1. Controlled simulation with CountDownLatch

Workers can be kept busy to observe the rule above:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class PoolAdmissionDemo {
    public static void main(String[] args) throws InterruptedException {
        CountDownLatch release = new CountDownLatch(1);

        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                2,
                4,
                30,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(3),
                new ThreadPoolExecutor.AbortPolicy()
        );

        Runnable blockedTask = () -> {
            try {
                release.await();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        };

        try {
            for (int i = 1; i <= 8; i++) {
                try {
                    executor.execute(blockedTask);
                    System.out.printf(
                            "accepted=%d, pool=%d, queue=%d%n",
                            i, executor.getPoolSize(), executor.getQueue().size());
                } catch (RejectedExecutionException ex) {
                    System.out.println("rejected task " + i);
                }
            }
        } finally {
            release.countDown();
            executor.shutdown();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

The observed numbers can change momentarily as workers are created and run; what needs to be verified is that **after workers are kept busy**, the first two tasks use core workers, the next three enter the queue, then the next two expand the pool to maximum, and the following task is rejected.

## 6. corePoolSize is a worker-creation threshold, not running task count

`corePoolSize` is often understood as the number of core workers the pool tries to retain. However, it does not mean there are always that exact number of workers at every moment:

- The pool may have fewer than core workers when not enough tasks have been received or workers have not been prestarted.
- Core workers may be idle, waiting for tasks in the queue.
- When `allowCoreThreadTimeOut(true)` is enabled, core workers can also be reclaimed after keep-alive.
- When a worker terminates abnormally, the pool may create a replacement worker to maintain the policy.

Example:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100)
);

// Mới tạo executor, thường chưa có 4 worker.
System.out.println(executor.getPoolSize());

// Tạo trước tất cả core workers.
int started = executor.prestartAllCoreThreads();
System.out.println("prestarted = " + started);
```

`prestartAllCoreThreads()` is useful if you want workers ready before the first request arrives, at the trade-off that the pool consumes resources earlier.

## 7. maximumPoolSize only takes effect when the queue refuses tasks

`maximumPoolSize` is the maximum worker limit the pool can create. It is not a target the pool always tries to reach.

Consider two configurations:

```java
// Cấu hình A: queue không giới hạn
ThreadPoolExecutor a = new ThreadPoolExecutor(
        4, 16, 30, TimeUnit.SECONDS,
        new LinkedBlockingQueue<>()
);

// Cấu hình B: queue có giới hạn
ThreadPoolExecutor b = new ThreadPoolExecutor(
        4, 16, 30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200)
);
```

With configuration A, `LinkedBlockingQueue` without passing a capacity is practically unbounded by configuration. When the four core workers are busy, the next task is usually accepted by the queue. Therefore, the pool normally does not expand to 16 workers under normal conditions.

With configuration B, after the queue is full, the offer operation fails; only then does the pool try creating workers beyond core up to 16.

**If you want maximum to be meaningful under overload conditions, you must choose a bounded-capacity queue or an appropriate handoff queue.** Increasing maximum while keeping an unbounded queue usually does not increase the actual number of workers.

## 8. Effects of each BlockingQueue type

### 8.1. Bounded queue

For example `ArrayBlockingQueue` or `LinkedBlockingQueue(capacity)`:

- The queue accepts tasks up to capacity.
- When full, `offer` returns `false`.
- `ThreadPoolExecutor` has the opportunity to expand workers beyond core.
- When maximum is reached, tasks are rejected.

A bounded queue helps control backlog and memory, but capacity needs to be based on task size, waiting latency, and throughput.

### 8.2. Unbounded queue

For example `new LinkedBlockingQueue<>()`:

- The queue usually continues accepting tasks.
- The executor does not reach the step of expanding workers beyond core.
- `maximumPoolSize` therefore usually has no effect under normal conditions.
- Backlog can accumulate and increase latency or memory pressure.

### 8.3. SynchronousQueue

`SynchronousQueue` does not hold waiting tasks. An offer operation only succeeds when a worker is ready to receive directly:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        0,
        50,
        60,
        TimeUnit.SECONDS,
        new SynchronousQueue<>()
);
```

If no worker receives immediately, offer fails and the pool tries creating a new worker up to maximum. This can provide fast scaling capability, but maximum must be finite and fit the resource budget.

**The name BlockingQueue does not mean execute() will call put() to wait for space in the queue.** `ThreadPoolExecutor` uses the non-blocking offer operation in its task-acceptance algorithm; when it cannot accept, it expands workers or rejects.

## 9. Limit on total tasks held by the pool

With a bounded queue of capacity `Q` and maximum workers `M`, under normal operation, the pool can hold approximately at most:

```text
Số task đang chạy tối đa = M
Số task đang chờ tối đa   = Q

Tổng task được giữ ≈ M + Q
```

For example, `maximumPoolSize = 12` and queue capacity `200` allow at most about 212 tasks to be held in the pool: 12 running tasks and 200 waiting tasks. The next task is rejected unless a task completes and frees space.

This is the limit of **tasks accepted and held by the pool**, excluding:

- Requests still at the HTTP/server layer before submission.
- Tasks held in memory by the producer but not yet sent to the executor.
- Work forwarded to another queue.
- Tasks that have completed and whose results are stored in a Future or elsewhere.

With an unbounded queue, there is no useful capacity `Q` to establish an equivalent backlog limit.

## 10. When does rejection occur?

A task can be rejected in two main situations:

1. The executor has shut down or is no longer in a state that accepts tasks.
2. The queue cannot accept the task, the worker count has reached maximum, and no new worker can be created.

Common handlers:

| Handler | Behavior |
|---|---|
| `AbortPolicy` | Throws `RejectedExecutionException` |
| `CallerRunsPolicy` | If the executor has not shut down, runs the task on the thread calling submit/execute |
| `DiscardPolicy` | Drops the new task without reporting an error |
| `DiscardOldestPolicy` | Drops the task at the head of the queue and retries submitting the new task |

Default policy example:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2,
        4,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(3),
        new ThreadPoolExecutor.AbortPolicy()
);

try {
    executor.execute(this::process);
} catch (RejectedExecutionException ex) {
    // Ghi nhận quá tải hoặc trả lỗi phù hợp cho caller.
}
```

`CallerRunsPolicy` can create backpressure because the submitting thread must execute the task itself, but it should be avoided if the caller is an event loop or a thread needing fast response. `DiscardPolicy` can silently lose tasks and is not suitable for mandatory work.

### 10.1. submit() and Future carry a risk when using discard

`submit(task)` usually wraps the task in a `FutureTask` and passes it through `execute`. If the rejection handler silently drops the task, the Future may never complete:

- `DiscardPolicy` drops the FutureTask without running or cancelling it.
- `CallerRunsPolicy` when the executor has shut down does not run the task; the FutureTask can remain in the pending state.
- A caller calling `future.get()` may wait indefinitely if no timeout is set and no other mechanism completes the Future.

Therefore, for tasks that must definitely be known as accepted or rejected, `AbortPolicy` is usually easier to control. If using a custom handler to discard, **cancel the discarded FutureTask** or report the rejection status through a clear channel.

## 11. The queue has space, yet executor shutdown can still reject

A race scenario to understand: thread A calls `execute(task)` while thread B calls `shutdown()`.

The executor may have already put the task into the queue, then rechecked the state and found the pool is no longer RUNNING. It then tries to remove the newly added task and invoke the rejection handler. Thus:

**The queue having remaining capacity does not guarantee the task will be accepted if the executor has shut down.**

Additionally, if a task has been accepted by the queue while the worker count is 0, the executor tries to create a worker to process the queue. If a worker cannot be created under the current state, the task may be rejected according to the implementation logic.

Applications should manage lifecycle clearly: stop accepting new requests before shutting down the executor, and do not treat queue capacity as proof that the pool is still active.

## 12. keepAliveTime and workers beyond core

`keepAliveTime` is the duration a worker beyond core can remain idle before being reclaimed. By default, core workers are retained even when idle.

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        12,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200)
);
```

Under high load, the pool can grow up to 12 workers. When load drops and workers beyond core have no tasks, they can be reclaimed after the keep-alive period.

`keepAliveTime` does not cause a running task to stop after 30 seconds; it only applies to idle workers waiting for tasks.

Core workers can also be allowed to time out:

```java
executor.allowCoreThreadTimeOut(true);
```

When enabled, core workers can be reclaimed after keep-alive. Keep-alive must be greater than 0. This suits pools that need to release resources during long idle periods, though it can increase worker-creation cost when load returns.

## 13. Changing core and maximum while the pool is running

`ThreadPoolExecutor` allows changing several parameters:

```java
executor.setCorePoolSize(6);
executor.setMaximumPoolSize(20);
executor.setKeepAliveTime(45, TimeUnit.SECONDS);
```

General effects:

- Increasing core size can cause the pool to create additional workers to process waiting tasks.
- Decreasing core size allows workers exceeding the new core level to be reclaimed when idle.
- Increasing maximum allows the pool to scale further when the queue does not accept tasks.
- Decreasing maximum can cause the worker count to gradually drop as excess workers become idle.
- Changing keep-alive affects how long idle workers are retained.

The setters must preserve the condition `maximumPoolSize >= corePoolSize`. If you want to change the capacity of `ArrayBlockingQueue`, you cannot simply change a number in an already-created queue; you usually must create a new executor/queue and hand off tasks under a safe lifecycle plan.

Configuration should not be changed continuously per request. Dynamic configuration needs thresholds, metrics, and adjustment rules to avoid worker/queue oscillation.

## 14. Worker count differs from active count

Commonly used observation APIs:

```java
int poolSize = executor.getPoolSize();
int activeCount = executor.getActiveCount();
int largestPoolSize = executor.getLargestPoolSize();
long completed = executor.getCompletedTaskCount();
int queued = executor.getQueue().size();
```

How to read them:

- `getPoolSize()`: current number of workers in the pool.
- `getActiveCount()`: approximate number of workers executing tasks.
- `getLargestPoolSize()`: largest number of workers that ever existed simultaneously.
- `getCompletedTaskCount()`: number of completed tasks according to the pool counter.
- `getQueue().size()`: number of tasks waiting in the queue.

These are observational values, mostly approximate while the pool changes concurrently. Do not use them as an atomic snapshot to make absolute true/false business decisions.

A pool with `poolSize = 8` and `activeCount = 2` can have six idle workers. This does not contradict `corePoolSize = 4` or `maximumPoolSize = 12`.

## 15. Relation to Executors factory methods

Several factory methods preconfigure `ThreadPoolExecutor`:

| Factory | Main behavior | Things to watch out for |
|---|---|---|
| `newFixedThreadPool(n)` | Core and maximum are both `n` | Uses an unbounded queue; backlog can grow |
| `newSingleThreadExecutor()` | One sequential worker | Unbounded queue; no default backpressure |
| `newCachedThreadPool()` | Core 0, very large maximum, `SynchronousQueue` | Can create very many platform threads when load spikes |
| `newWorkStealingPool()` | Uses `ForkJoinPool` | Not a ThreadPoolExecutor; different worker/queue semantics |

These factories are convenient for simple cases, but do not always allow full control over queue capacity and rejection policy. When clear limits on workers and backlog are needed, instantiate `ThreadPoolExecutor` directly.

## 16. Sizing: choosing core and maximum by workload

No single number fits every application. Before choosing, classify the workload:

### 16.1. CPU-bound

Tasks primarily using CPU. A worker count near available CPUs is usually a starting point for benchmarking:

```java
int cpuCount = Runtime.getRuntime().availableProcessors();

ThreadPoolExecutor cpuPool = new ThreadPoolExecutor(
        cpuCount,
        cpuCount,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(500)
);
```

Increasing workers far beyond the CPU count can increase context switching without increasing throughput.

### 16.2. I/O-bound

Tasks often waiting on database, HTTP, or filesystem. More workers than CPUs may be needed, but connection pool limits, rate limits, and downstream capacity must be considered.

A traditional estimate:

```text
N_threads ≈ N_cpu × (1 + W_wait / W_compute)

W_wait: thời gian chờ trung bình
W_compute: thời gian xử lý CPU trung bình
```

This is only a starting point for experimentation. If increasing workers exhausts database connections or overloads dependent services, overall system performance can degrade.

### 16.3. Core and maximum should reflect two different load levels

- `corePoolSize` can be set near the worker level routinely needed to serve normal load.
- `maximumPoolSize` can allow scaling during short bursts.
- Queue capacity determines how much backlog is accepted before scaling.
- Rejection policy determines how the system reacts when capacity is exceeded.

Do not use a large maximum to mask a producer that is continuously faster than the consumer. Under sustained high load, slow down input, limit concurrency, or increase actual processing capacity.

## 17. ThreadPoolExecutor and virtual threads in modern Java

`ThreadPoolExecutor` manages **platform threads**, and worker count is bound by core/maximum. Java 21 made virtual threads an official feature; the executor that creates a virtual thread per task has a different model:

```java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> result =
            executor.submit(() -> callRemoteService());

    System.out.println(result.get());
}
```

`newVirtualThreadPerTaskExecutor()` is not a `ThreadPoolExecutor` and does not have `corePoolSize`/`maximumPoolSize` to limit the number of virtual threads. It reduces thread cost for many blocking tasks, but does not make databases, remote APIs, or memory infinite.

If you need to limit concurrent calls to a downstream service, use a semaphore, connection pool, or rate limiter. If you need to limit accepted tasks before creating more work, admission control at the submit layer is needed. Do not mechanically apply the "maximum worker count" mindset of platform-thread pools to virtual-thread-per-task.

## 18. Pre-deployment configuration verification checklist

1. Record core size, maximum size, queue type, and capacity.
2. Create a workload that keeps workers busy to verify tasks are accepted in the order core → queue → maximum.
3. Submit beyond `maximumPoolSize + queue capacity` to verify rejection.
4. Measure pool size, active count, queue depth, task wait time, and task execution time.
5. Check the handler when the executor shuts down.
6. Verify rejected tasks are not silently lost and Futures do not remain pending indefinitely.
7. Test burst load and sustained high load.
8. Test shutdown, interrupt, and tasks with cleanup.
9. Adjust core/maximum/capacity based on latency and downstream capacity, not solely on CPU count.

## 19. Practice lab

**Context:** A report-processing service has a normal load of 4 concurrent tasks and can burst higher. The goal is to keep backlog bounded and return clear errors on overload.

### Exercise A — Predicting task acceptance rules

Create an executor with:

- `corePoolSize = 2`
- `maximumPoolSize = 4`
- `ArrayBlockingQueue<>(3)`
- `AbortPolicy`

Keep tasks running using `CountDownLatch`. Submit eight consecutive tasks and predict:

1. Which two tasks run on core?
2. Which three tasks enter the queue?
3. Which tasks cause the pool to grow workers beyond core?
4. Which task gets rejected?
5. Why is the total number of accepted tasks 7 in the saturated state?

### Exercise B — Changing queue types

Keep core/maximum unchanged and try:

- `LinkedBlockingQueue<>()`.
- `LinkedBlockingQueue<>(3)`.
- `SynchronousQueue<>()`.

Record worker count, queue size, and rejected task count. Explain why an unbounded queue usually leaves maximum unused, while `SynchronousQueue` can make the pool grow workers early.

### Exercise C — Changing core and maximum at runtime

1. Start with core 2, max 4.
2. Submit waiting tasks so the pool has workers and queued tasks.
3. Increase core to 3, observe workers.
4. Increase maximum to 6, apply more pressure so the queue fills.
5. Decrease maximum while the pool has many workers; observe worker reclamation when idle.

### Exercise D — Checking rejection handlers

Try `AbortPolicy` and `CallerRunsPolicy` when the pool is saturated. Measure submission time and check which thread tasks run on. Try `DiscardPolicy` with `submit` and explain the risk of Futures not completing.

### Exercise E — Comparing with virtual threads

Create a virtual-thread-per-task executor, limiting 20 concurrent calls to a simulated service with `Semaphore`. Explain why a semaphore limits downstream resources but does not automatically limit submitted tasks waiting for a permit; propose additional admission control.

**Completion criteria:** correctly explain the task acceptance order, the queue's role in worker scaling, distinguish workers from tasks, calculate the held-task limit, and choose a rejection policy according to business requirements.

## 20. Core takeaways

- `corePoolSize` and `maximumPoolSize` are worker thresholds, not queue capacity or maximum task count.
- The task acceptance algorithm when the pool is running follows the order: **create workers up to core → try queue.offer → create workers up to maximum → reject**.
- `maximumPoolSize` only takes effect when the queue stops accepting tasks; an unbounded queue usually keeps the pool at core size.
- Bounded queues help limit backlog; with capacity `Q` and maximum `M`, the pool usually holds at most about `M + Q` running and waiting tasks.
- `SynchronousQueue` does not store tasks; if no worker receives directly, the pool tries creating a worker or rejects.
- `BlockingQueue` does not mean `execute()` waits for capacity; `ThreadPoolExecutor` uses non-blocking offer.
- `keepAliveTime` manages idle workers; `allowCoreThreadTimeOut` allows core workers to be reclaimed as well.
- The rejection handler is part of the overload contract; discard can leave tasks/Futures lost or pending if not handled explicitly.
- `shutdown` can cause tasks to be rejected even when the queue has space; lifecycle management is required.
- Virtual-thread-per-task has no core/max pool size; limit downstream and admission control according to actual resources.

### Standard reference documentation

- [Java SE API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Java SE API — Executor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executor.html)
- [Java SE API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html)
- [Java SE API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html)
- [Java SE API — LinkedBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html)
- [Java SE API — SynchronousQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/SynchronousQueue.html)
- [Java SE API — Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html)
