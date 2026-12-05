# Role of workQueue in Thread Creation Decisions

## 1. Why does the queue determine pool size?

`ThreadPoolExecutor` manages a group of worker threads to execute `Runnable` tasks. When receiving a new task, the executor must decide: create a new worker, put the task in a waiting queue, or reject the task. This decision does not depend solely on `corePoolSize` and `maximumPoolSize`; **`workQueue` is a direct part of the scheduling algorithm**.

A common misconception is thinking that when all core workers are busy, `ThreadPoolExecutor` will immediately create additional workers up to `maximumPoolSize`. In reality, the default order is:

1. Create a new worker if the current worker count is lower than `corePoolSize`.
2. If core size has been reached, try inserting the task into `workQueue`.
3. Only when queuing fails does the executor try creating workers beyond core size without exceeding maximum size.
4. If the task still cannot be accepted, the executor calls `RejectedExecutionHandler`.

Therefore, **queue type and queue capacity determine when the pool starts growing workers beyond core size**. An unbounded queue usually keeps the pool from needing to grow to maximum size; a bounded queue lets the pool expand when the queue is full; `SynchronousQueue` hands off tasks directly to workers and drives worker creation when no worker receives immediately.

`ThreadPoolExecutor`, `BlockingQueue`, and standard queues remain foundational APIs in modern Java. This lesson focuses on how they coordinate to control concurrency, latency, memory, and backpressure.

After this lesson, you can:

- Accurately describe the sequence `corePoolSize → workQueue → maximumPoolSize → rejection`.
- Distinguish unbounded queues, bounded queues, and non-storing handoff.
- Predict worker count and waiting task count in common configurations.
- Choose `LinkedBlockingQueue`, `ArrayBlockingQueue`, or `SynchronousQueue` according to workload.
- Design rejection policies, monitor queues, and avoid unbounded queue growth.

## 2. What components does ThreadPoolExecutor consist of?

The common constructor has the form:

```java
ThreadPoolExecutor(
        int corePoolSize,
        int maximumPoolSize,
        long keepAliveTime,
        TimeUnit unit,
        BlockingQueue<Runnable> workQueue,
        ThreadFactory threadFactory,
        RejectedExecutionHandler handler)
```

| Component | Role |
| --- | --- |
| `corePoolSize` | Number of core workers the pool tries to maintain under default policy |
| `maximumPoolSize` | Maximum limit on workers allowed to be created |
| `keepAliveTime` | Time a worker beyond core size can be idle before being removed |
| `workQueue` | Place holding waiting tasks once the executor has reached core size |
| `threadFactory` | How worker threads are created |
| `RejectedExecutionHandler` | How to handle when the executor cannot accept more tasks |

In the default configuration, core workers are not removed merely for being idle; `keepAliveTime` applies to workers beyond core size. You can call `allowCoreThreadTimeOut(true)` to allow core workers to also expire when idle, if application policy permits.

`workQueue` has type `BlockingQueue<Runnable>` because the executor stores tasks to be taken and executed by workers. `execute(Runnable)` does not wait for the caller until space opens in the queue; the algorithm uses `offer` to attempt queuing and then decides to expand the pool or reject.

## 3. The execute algorithm: core, queue, maximum, reject

When calling `execute(command)`, the main algorithm can be pictured as follows:

```text
Tác vụ mới
   |
   v
Số worker < corePoolSize?
   | Có                         | Không
   v                            v
Tạo worker chạy task       Executor đang RUNNING
                              và queue.offer(task) thành công?
                                  | Có              | Không
                                  v                 v
                         Đưa task vào queue     Tạo worker mới
                         kiểm tra lại trạng thái nếu worker < maximum?
                         và bảo đảm có worker       | Có       | Không
                                  |                 v          v
                                  v             Worker chạy   Reject
                              Worker lấy task       task
                              từ queue
```

This is a simplified diagram; the implementation also checks shutdown state and worker count after placing the task into the queue to handle race conditions.

### 3.1. Step-by-step explanation

**Step 1 — create workers up to core size.** If the number of running workers is less than `corePoolSize`, the executor tries to create a new worker with the newly received task as its first task.

**Step 2 — try the queue first.** When the worker count has reached core size, the executor checks that it is still active and calls `workQueue.offer(command)`. If offer succeeds, the task is queued and an existing worker will take it for processing when free.

**Step 3 — recheck state.** After the queue accepts the task, the executor rechecks the running state. If the executor shut down in the meantime and can remove the newly added task from the queue, it rejects the task. If no workers remain, the executor tries creating a worker to avoid a queue having work with nobody to process it.

**Step 4 — only expand when the queue does not accept.** If the queue does not accept the task, the executor tries creating a new worker up to `maximumPoolSize`. If no more workers can be created, the task is rejected.

Therefore, in a configuration whose queue can accept tasks, the executor usually **queues before increasing worker count beyond core size**. This is the core behavior to understand when choosing a queue.

### 3.2. Simplified pseudocode

```java
if (workerCount < corePoolSize) {
    if (addWorker(command, true)) {
        return;
    }
}

if (isRunning() && workQueue.offer(command)) {
    // Recheck trạng thái sau khi enqueue.
    if (!isRunning() && remove(command)) {
        reject(command);
    } else if (workerCount == 0) {
        addWorker(null, false);
    }
} else if (!addWorker(command, false)) {
    reject(command);
}
```

This is pseudocode describing the scheduling logic, not replacement code for the JDK implementation. Internal functions such as `addWorker`, `remove`, and `reject` are used to explain the decision branches.

## 4. Numerical example: core = 2, max = 5, queue capacity = 3

Suppose configuration:

- `corePoolSize = 2`.
- `maximumPoolSize = 5`.
- `workQueue` has capacity 3.
- Current workers are busy when subsequent tasks are submitted.

When submitting tasks consecutively:

| Task submitted | Workers before acceptance | Queue before acceptance | Action |
| --- | ---: | ---: | --- |
| T1 | 0 | 0/3 | Create worker 1 (to core) |
| T2 | 1 | 0/3 | Create worker 2 (to core) |
| T3 | 2 | 0/3 | Queue accepts T3 |
| T4 | 2 | 1/3 | Queue accepts T4 |
| T5 | 2 | 2/3 | Queue accepts T5 |
| T6 | 2 | 3/3 | Queue full, create worker 3 |
| T7 | 3 | 3/3 | Queue full, create worker 4 |
| T8 | 4 | 3/3 | Queue full, create worker 5 |
| T9 | 5 | 3/3 | Max reached, queue full: reject |

`T6`, `T7`, and `T8` are not accepted by the queue, so they become the first tasks of the new workers. `T9` can neither enter the queue nor create a sixth worker, so it goes through the rejection handler.

The numbers above illustrate a scenario where workers are busy and do not take tasks from the queue during submission. In a real system, workers may finish or take tasks concurrently; therefore, the exact boundary shifts with timing.

## 5. Unbounded queue: why does maximumPoolSize usually have no effect?

Example:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        20,
        60,
        TimeUnit.SECONDS,
        new LinkedBlockingQueue<>());
```

`LinkedBlockingQueue` without a passed capacity has a very large default capacity (limited near `Integer.MAX_VALUE`), usually treated as an unbounded queue in application design.

When there are already 4 workers:

1. New tasks try to enter the queue.
2. The queue can almost always accept the task.
3. The branch for creating workers beyond core size is almost never triggered.
4. The pool usually operates with at most 4 workers, even though `maximumPoolSize` is set to 20.

This does not mean the executor has capped total work at a safe level. When producers submit faster than consumers process, the queue accumulates more and more tasks, increasing memory and latency. Tasks may wait a very long time before being executed.

**Use an unbounded queue when** the number of waiting tasks is controlled elsewhere, the input rate is steady, and latency growing with backlog is acceptable. Do not rely on `maximumPoolSize` to protect the system in this configuration.

## 6. Bounded queue: allowing the pool to scale when the queue is full

`ArrayBlockingQueue` has a fixed capacity:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        12,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200));
```

When there are 4 workers:

- New tasks are queued if space remains.
- When 200 slots are full, the next offer attempt fails.
- The executor tries creating a 5th worker, then continues growing up to a maximum of 12 if the queue stays full.
- When there are already 12 workers and the queue is still full, the next task is rejected.

Thus, a bounded queue creates two load-bearing zones: **processing workers** and **waiting tasks**. Both have clear limits.

### 6.1. Choosing capacity with justification

A large queue is not always better. Capacity should consider:

- The input burst level the system can accept.
- Average processing time and task variability.
- Memory limits per task and data referenced by tasks.
- Maximum latency acceptable to users/business logic.
- Capacity of downstream services such as database, HTTP service, or filesystem.

A queue that is too small can cause rejections to occur frequently; a queue that is too large can mask overload and cause tasks to expire before being processed. Measure queue depth, wait time, and rejection rate under realistic load.

### 6.2. ArrayBlockingQueue and LinkedBlockingQueue with capacity

`ArrayBlockingQueue` is a FIFO queue with a fixed-capacity backing array. It can be created with a fairness option for threads waiting on queue operations; fairness can reduce throughput and is not a guarantee of task completion order in the executor.

`LinkedBlockingQueue(capacity)` uses a linked node structure and allows configuring a limit. Both queues support FIFO, but memory allocation characteristics, synchronization overhead, and performance behavior differ. Do not choose by name alone; benchmark with real task sizes and load.

## 7. SynchronousQueue: storing no waiting tasks

`SynchronousQueue` has zero capacity in the sense that it does not hold elements for later consumption. Each offer requires a corresponding receiving thread; if no worker receives immediately, `offer` fails.

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        0,
        100,
        60,
        TimeUnit.SECONDS,
        new SynchronousQueue<>());
```

With a direct-handoff queue:

- If a worker is ready to receive, the task is transferred directly.
- If no worker is available and the worker count is below maximum, the executor can create a new worker.
- If maximum is reached and no worker receives immediately, the task is rejected.

This is why `Executors.newCachedThreadPool()` uses `SynchronousQueue` together with a configuration that allows creating many workers: new tasks do not accumulate in the queue, but instead drive reusing idle workers or creating new ones. This configuration fits short, uneven loads, but risks creating many platform threads during sudden load spikes.

**SynchronousQueue is not a capacity-1 queue.** It is a direct exchange mechanism with no storage slot for waiting elements.

## 8. Comparing common workQueue types

| Queue | Capacity | Ordering | Common impact on pool |
| --- | --- | --- | --- |
| `LinkedBlockingQueue()` | Very large, nearly unbounded | FIFO | Tasks easily get queued after core size; max is rarely used |
| `LinkedBlockingQueue(capacity)` | Bounded by capacity | FIFO | Pool only expands beyond core when queue is full |
| `ArrayBlockingQueue(capacity)` | Fixed | FIFO | Clear backlog threshold; tries adding workers when full |
| `SynchronousQueue` | 0, direct handoff | Does not store backlog | Creates worker or rejects when no receiver is ready |
| `PriorityBlockingQueue` | Practically unbounded | By comparator/priority | Queue usually accepts tasks, so max rarely takes effect; not FIFO |
| `DelayQueue` | Practically unbounded | By delay expiration time | Suitable for delayed elements, but not a bounded queue for backpressure |

`PriorityBlockingQueue` and `DelayQueue` are specialized queues. Use them as `workQueue` only when priority-based or time-based task retrieval genuinely fits. They do not self-limit backlog; a separate input-limiting mechanism is needed.

Additionally, `ThreadPoolExecutor` treats `workQueue` as a `Runnable` queue. If `submit()` is used, tasks are usually wrapped into `FutureTask` and then placed into the queue. Therefore, the queue contents are not necessarily the original lambda object or task class created by the caller.

## 9. Impact of workQueue on latency and backpressure

The queue is a buffer between submission rate and processing rate. When input exceeds processing capacity:

```text
Producer rate > Worker processing rate
              |
              v
        Queue grows
              |
       +------+------+
       |             |
       v             v
  Waiting time    Memory usage
     grows           grows
       |             |
       +------+------+
              |
              v
   Queue full (bounded queue)
              |
       +------+------+
       |             |
       v             v
  Grow workers    Reject task
  until max       after max
```

Backpressure is a way to slow down, limit, or reject input when the system cannot process more. A bounded queue combined with a rejection policy helps establish a load boundary, but the policy must align with business requirements.

For example:

- An API can return an overload error or ask the client to retry after an appropriate interval.
- An internal pipeline can use `CallerRunsPolicy` to slow down the producer thread.
- Non-critical tasks can be dropped under a clear policy with metrics and alerts.
- Critical tasks need durable persistence or controlled retry instead of silent dropping.

## 10. Rejection handler when the queue is full or the executor has shut down

When the executor cannot accept a task, `RejectedExecutionHandler` is invoked. Four standard handlers:

| Handler | Behavior | When to consider |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Want the caller to know immediately the task was not accepted |
| `CallerRunsPolicy` | Caller runs the task itself if executor has not shut down | Creates simple backpressure on the producer |
| `DiscardPolicy` | Drops the new task without reporting an error | Only when task loss is acceptable |
| `DiscardOldestPolicy` | Drops the task at the head of the queue and retries submitting the new task | Only when dropping old tasks fits policy |

Example using `AbortPolicy` explicitly:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        Executors.defaultThreadFactory(),
        new ThreadPoolExecutor.AbortPolicy());

try {
    executor.execute(() -> processRequest());
} catch (RejectedExecutionException overloaded) {
    // Trả tín hiệu quá tải, ghi metric hoặc áp dụng retry có giới hạn.
}
```

`CallerRunsPolicy` can slow down the producer because the caller must execute the task itself. However, if the executor has shut down, this handler does not run the task. Do not treat it as a guarantee that all tasks will always run.

`DiscardOldestPolicy` removes the element at the head of the queue and tries submitting again. With a FIFO queue, the head element is usually the task that has waited the longest; dropping it can break business ordering or lose work that has already waited. Weigh carefully before using.

## 11. Complete example: configuring a bounded queue and observing pool state

The following example uses Java 8+ to configure workers, queue, rejection, and monitor operational metrics:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.Executors;

public class WorkQueuePolicyDemo {
    public static void main(String[] args) {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                2,
                4,
                20,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(3),
                Executors.defaultThreadFactory(),
                new ThreadPoolExecutor.AbortPolicy());

        try {
            for (int i = 1; i <= 20; i++) {
                final int taskId = i;
                try {
                    executor.execute(() -> {
                        try {
                            Thread.sleep(500);
                            System.out.println("Finished " + taskId);
                        } catch (InterruptedException e) {
                            Thread.currentThread().interrupt();
                        }
                    });
                    printStats(executor, "accepted " + taskId);
                } catch (RejectedExecutionException e) {
                    System.out.println("Rejected " + taskId);
                    printStats(executor, "rejected " + taskId);
                }
            }
        } finally {
            executor.shutdown();
            try {
                if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                    executor.shutdownNow();
                }
            } catch (InterruptedException e) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }

    private static void printStats(
            ThreadPoolExecutor executor, String event) {
        System.out.printf(
                "%s: pool=%d, active~=%d, queued=%d, remaining=%d%n",
                event,
                executor.getPoolSize(),
                executor.getActiveCount(),
                executor.getQueue().size(),
                executor.getQueue().remainingCapacity());
    }
}
```

This import provides `defaultThreadFactory()` used to create workers:

```java
import java.util.concurrent.Executors;
```

With core 2, max 4, and queue 3, when two workers are busy, the next three tasks can queue up; only then does the pool have the opportunity to add the third and fourth workers. When both workers and queue reach their limits, the next task is rejected by `AbortPolicy`.

The printed figures are not fixed because workers may finish tasks while the submission loop is running. `getActiveCount()` is an approximate value; metrics are used to observe trends, not as synchronization conditions or correctness checks.

In real applications, avoid calling `getQueue().remove` or manipulating the queue manually to control normal logic. Let the executor manage the queue; use metrics for observation and use APIs like `remove(task)` or `purge()` only when there is a clear task-management reason.

## 12. How to choose workQueue by workload

| Situation | Starting choice | Reason and what to monitor |
| --- | --- | --- |
| Steady-load tasks, backlog controlled externally | `LinkedBlockingQueue(capacity)` or another bounded queue | Limits waiting tasks and avoids unbounded backlog |
| Need an exact limit on tasks waiting in memory | `ArrayBlockingQueue(capacity)` | Fixed capacity, predictable |
| Want direct handoff, no waiting task accumulation | `SynchronousQueue` | Creates workers or rejects instead of holding backlog |
| Tasks need retrieval by priority | `PriorityBlockingQueue` | Must have a valid comparator and separate input-limiting mechanism |
| Tasks have delay expiration times | `DelayQueue` or a dedicated scheduler | Do not use as an ordinary bounded queue |
| Need FIFO and sequential processing by one worker | FIFO queue with appropriate core/max | Still need to control backlog and overload policy |

No queue is optimal for every case. Test with load close to reality and observe:

- `queue.size()`, `remainingCapacity()`, and average/p95/p99 wait time.
- `getPoolSize()`, `getActiveCount()`, `getLargestPoolSize()`.
- `getTaskCount()` and `getCompletedTaskCount()`.
- Number of tasks rejected, cancelled, or expired before running.
- Memory held by tasks, downstream latency, and CPU usage.

In particular, if the queue is frequently full, simply increasing capacity may prolong the problem and increase latency. Find the root cause: slow workers, congested downstream, tasks that are too large, or an input rate that is too high.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking the pool grows to max as soon as core workers are busy | Mispredicting worker count | Remember the executor tries the queue first |
| Using an unbounded queue and setting a very high max | Max is usually unused; backlog grows memory | Use a bounded queue or limit input |
| Thinking a full `ArrayBlockingQueue` blocks the caller | `execute` uses `offer` and can grow workers or reject | Design explicit rejection/backpressure |
| Treating `SynchronousQueue` as a single-slot queue | Misunderstanding direct handoff | Remember capacity is 0 |
| Using `PriorityBlockingQueue` to limit backlog | This queue has no finite capacity with normal constructors | Add input limits or use another structure |
| Using `CallerRunsPolicy` without accounting for caller time | Request-receiving threads can get tied up running tasks | Evaluate latency and only use when backpressure fits |
| Dropping critical tasks with a discard policy | Unreported loss of work | Choose Abort/durable storage/controlled retry |
| Treating active count metric as exact at every moment | Race as workers change state | Use metrics only for monitoring |
| Increasing queue capacity to hide a slow downstream | Tasks wait longer and consume more memory | Optimize consumers, limit load, set deadlines |

## 14. Self-check exercises

### Exercise 1: Predicting when workers increase

A pool has `corePoolSize = 3`, `maximumPoolSize = 10`, and the queue has space. There are 3 busy workers. When a new task is submitted, what does the executor do first?

**Answer:** Try `workQueue.offer(task)` first. If the queue accepts the task, there is no need yet to create workers beyond core size.

### Exercise 2: Unbounded queue

A pool has core 4, max 16, and uses `new LinkedBlockingQueue<>()`. Under sustained high load, why might the pool still have only 4 workers?

**Answer:** After reaching core size, the queue almost always accepts tasks. The branch to create workers beyond core only runs when the queue does not accept the task, so maximum usually has no effect.

### Exercise 3: Bounded queue

A pool has core 2, max 5, queue capacity 3. Suppose the two workers are always busy and do not take tasks from the queue during submission. After submitting T1 through T8, what is the worker/queue state?

**Answer:** T1/T2 create two core workers; T3/T4/T5 enter the queue; T6/T7/T8 trigger creating workers 3/4/5. The state is 5 workers, queue has 3 tasks. The next task is rejected if both workers and queue remain full.

### Exercise 4: Choosing SynchronousQueue

An application does not want to hold backlog in memory; if no worker receives immediately, the system accepts creating workers up to the limit or rejecting. Which queue fits?

**Answer:** `SynchronousQueue`. It does not store waiting elements; offer requires direct handoff.

### Exercise 5: Rejection policy

A financial order processing system uses a bounded queue. When the pool is full, should `DiscardPolicy` be chosen so requests do not receive exceptions?

**Answer:** No, if orders must not be lost. Use an error-reporting policy or backpressure and let the calling layer handle bounded retry/idempotency.

### Exercise 6: Measurement

`getActiveCount()` returns 4 at one moment. Can you conclude with certainty that no worker has just finished or just picked up a task while reading the metric?

**Answer:** No. This is an approximate figure at observation time; workers can change state concurrently. Use metrics for monitoring, not for synchronization.

## 15. Reference documentation

- [Java SE 25 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): worker creation algorithm, queue, core/max, and rejection handler.
- [Java SE 25 API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): queue contract used in concurrent environments.
- [Java SE 25 API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): fixed-capacity FIFO queue.
- [Java SE 25 API — LinkedBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html): linked queue that can limit capacity.
- [Java SE 25 API — SynchronousQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/SynchronousQueue.html): direct-exchange mechanism without storing elements.
- [Java SE 25 API — PriorityBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html): priority queue and capacity limitations.

**Takeaway:** `ThreadPoolExecutor` creates workers up to `corePoolSize` first, then prioritizes putting tasks into `workQueue`. Only when the queue cannot accept new tasks does the pool grow workers up to `maximumPoolSize`; if both limits are reached, the task is rejected. Therefore, choosing the queue means choosing when the pool scales, how much backlog is allowed, and how the system reacts under overload.
