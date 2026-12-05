# keepAliveTime and Idle Thread Lifecycle

`ThreadPoolExecutor` manages a group of worker threads to execute submitted tasks. When there is no task to process, a worker can wait for a new task for a period of time. The **`keepAliveTime`** parameter specifies the idle wait period before an eligible worker is terminated and removed from the pool.

By default, `keepAliveTime` applies to workers exceeding `corePoolSize`; core workers are kept even when idle. This behavior can be changed via `allowCoreThreadTimeOut(true)` so core workers are also allowed to terminate after the idle period. Understanding the relationship among `keepAliveTime`, `corePoolSize`, `maximumPoolSize`, and the work queue is necessary to configure the pool accurately for real load.

This lesson belongs to the **ThreadPoolExecutor** chapter of module `JAVA_VERSION_JAVA5`. These APIs are still used in modern Java. The content focuses on worker lifecycle, how to configure and observe the pool, and considerations when adjusting policy to load.

## 1. What is `keepAliveTime`?

`keepAliveTime` is the duration a worker **waits for a new task while idle** before it can be removed from the pool. It is passed together with `TimeUnit` when creating `ThreadPoolExecutor`, or changed after creation via `setKeepAliveTime(...)`.

Configuration example:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    2,                         // corePoolSize
    8,                         // maximumPoolSize
    45,                        // keepAliveTime
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(100)
);
```

The pool has:

- `corePoolSize = 2`: baseline worker level retained under default policy.
- `maximumPoolSize = 8`: maximum number of workers that can exist.
- `keepAliveTime = 45 seconds`: workers exceeding the core level, when there is no task to take, can terminate after this idle wait period.
- `ArrayBlockingQueue<>(100)`: task queue with maximum capacity of 100 elements.

**`keepAliveTime` is not a task execution time limit.** A task executing for 10 minutes is not terminated just because `keepAliveTime` is 45 seconds. This duration controls a worker waiting for new work, not the processing duration of current work.

## 2. Core workers and workers exceeding core

`ThreadPoolExecutor` distinguishes worker counts against the `corePoolSize` threshold:

| Group per pool policy | Default behavior when idle |
| --- | --- |
| Workers within `corePoolSize` | Retained, do not expire per `keepAliveTime` |
| Workers causing count to exceed `corePoolSize` | Eligible to terminate after waiting for tasks longer than `keepAliveTime` |

Example `corePoolSize = 2`, `maximumPoolSize = 6`:

```text
Số worker hiện có: 5

2 worker trong mức core
3 worker vượt mức core

Khi không còn task:
  - 2 worker core được giữ lại theo mặc định
  - 3 worker vượt core chờ theo keepAliveTime
  - worker vượt core có thể kết thúc khi hết thời gian chờ

Số worker còn lại theo mặc định: 2
```

This is an explanation based on pool policy; a specific thread should not be permanently tagged as "core" or "non-core". `ThreadPoolExecutor` decides which worker waits with a timeout based on the current worker count and configuration at the time of polling for a task.

If `corePoolSize` equals `maximumPoolSize`, there are no workers beyond the core threshold. In that case, `keepAliveTime` does not cause core workers to expire by default.

## 3. Why does a pool need to keep idle workers?

Retaining some workers allows the next incoming task to be processed without creating a new thread. In return, each idle worker still consumes resources such as a stack, a thread object, and some management overhead.

`keepAliveTime` establishes a trade-off:

- **Short duration:** the pool shrinks quickly when load drops, reducing idle workers; when load rises again, new workers may need to be created more frequently.
- **Long duration:** the pool retains workers longer, which can reduce thread creation cost under fluctuating load; in return, more workers may sit waiting unnecessarily.
- **Core timeout enabled:** the pool can shrink below `corePoolSize`, even down to 0 workers if no tasks remain.

There is no single `keepAliveTime` value suitable for every application. Choose based on load variability, worker creation cost, resource limits, and latency requirements when new tasks arrive.

## 4. How `keepAliveTime` interacts with `execute()` task acceptance

To understand why a pool creates additional workers, you need to understand the basic processing order of `ThreadPoolExecutor.execute(task)`:

1. If the running worker count is less than `corePoolSize`, the pool tries to create a new worker to run the task.
2. If core is reached, the pool tries placing the task into the work queue.
3. If the queue accepts the task, the task waits for a worker to process it.
4. If the queue cannot accept the task (for example, the queue is full), the pool can create workers beyond core up to `maximumPoolSize`.
5. If a worker cannot be added or the queue refuses the task, the task is rejected per `RejectedExecutionHandler`.

```text
Task mới
   |
   v
workerCount < corePoolSize?
   | Có                         | Không
   v                            v
Tạo core worker             Thử đưa vào queue
                                  |
                         Queue nhận được?
                           | Có       | Không
                           v          v
                       Chờ xử lý   workerCount < max?
                                      | Có       | Không
                                      v          v
                                  Tạo worker  RejectedExecutionHandler
```

Consequences for `keepAliveTime`:

- An unbounded queue usually accepts tasks before the pool needs to create workers beyond core; `maximumPoolSize` may therefore not take effect as expected.
- A bounded queue can fill up, causing the pool to create workers beyond core; these additional workers are the group affected by `keepAliveTime` by default.
- `SynchronousQueue` does not store tasks for waiting; it hands off directly to a worker. When no worker receives immediately, the pool can create additional workers up to the limit.

`keepAliveTime` only determines how long a worker waiting for new work stays alive; it does not directly decide whether the queue is full.

## 5. Queue configuration changes the practical meaning of keep-alive

Common queue types:

| Queue | Characteristics | Impact on worker count |
| --- | --- | --- |
| `LinkedBlockingQueue` without specified capacity | Practically very large capacity up to implementation limit | Usually the queue accepts tasks after reaching core; pool rarely scales beyond core |
| `ArrayBlockingQueue<>(capacity)` | Fixed capacity | When the queue is full, pool can scale workers up to maximum |
| `SynchronousQueue` | Stores no elements; requires a worker to receive directly | Can create workers beyond core faster as concurrent load increases |

For example, a fixed pool is typically created with `corePoolSize` equal to `maximumPoolSize`. If an unbounded queue is used, the pool may queue more tasks instead of creating workers beyond core. In this case, changing `maximumPoolSize` or `keepAliveTime` may not produce the effect the configurator expects.

When both worker count and waiting task count need control, choose an appropriately bounded queue and define a rejection/backpressure policy. Do not simply increase `maximumPoolSize` while ignoring queue size.

## 6. Allowing core workers to expire with `allowCoreThreadTimeOut`

By default, core workers do not expire merely from being idle. Core workers can be allowed to terminate after the wait time using:

```java
executor.allowCoreThreadTimeOut(true);
```

When enabled:

- Both workers within core and workers beyond core can expire after being idle for `keepAliveTime`.
- The pool can reduce worker count below `corePoolSize`.
- When a new task arrives, the executor will create a worker if needed to execute the task.
- `keepAliveTime` must be **greater than 0** when core thread timeout is enabled.

Example:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    2,
    8,
    30,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(100)
);

executor.allowCoreThreadTimeOut(true);
```

After a period without tasks, core workers can also terminate. If a new task is submitted afterward, the pool creates a new worker according to the task acceptance algorithm.

This is a useful option for components with long idle periods or pools that do not need to keep permanent workers. However, if tasks arrive sparsely yet require low latency, repeatedly creating workers can increase latency when load returns.

## 7. Why does core timeout require positive keep-alive?

When core timeout is enabled, `ThreadPoolExecutor` needs a positive wait duration to decide when an idle core worker is allowed to terminate. If `keepAliveTime` is 0 or negative, there is no valid wait interval for this policy.

Rules to remember:

- The constructor allows `keepAliveTime` of 0 in normal configuration.
- `allowCoreThreadTimeOut(true)` requires `keepAliveTime > 0`.
- If core timeout is enabled, setting keep-alive to 0 or a negative value is invalid.
- `setKeepAliveTime(...)` accepts a non-negative duration; a value of 0 means workers beyond core can terminate immediately upon becoming idle.

Example:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    2, 4, 10, TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(20)
);

executor.allowCoreThreadTimeOut(true);

// Không hợp lệ khi core timeout đang bật:
// executor.setKeepAliveTime(0, TimeUnit.SECONDS);
```

If the configuration is invalid, the API throws `IllegalArgumentException`. Validate and manage configuration when initializing the pool instead of waiting until load changes to discover it.

## 8. Changing keep-alive after the pool is running

The value can be read and modified:

```java
long current = executor.getKeepAliveTime(TimeUnit.SECONDS);

executor.setKeepAliveTime(60, TimeUnit.SECONDS);
```

`setKeepAliveTime(value, unit)` changes the idle time used in the worker waiting policy. When reducing the duration, the implementation may wake waiting workers so they re-evaluate the timeout condition sooner. Do not use this API as a way to immediately terminate a worker currently executing a task.

Notes:

- The value only affects how long workers wait for tasks; running tasks are not interrupted because keep-alive changes.
- If core timeout is enabled, the new value must still be positive.
- The time unit is converted to internal units; use `TimeUnit` rather than manually multiplying/dividing numbers to avoid unit mistakes.
- Changing configuration under high load should be observed through metrics to confirm the actual effect.

Example switching by load mode:

```java
void useLowTrafficPolicy(ThreadPoolExecutor executor) {
    executor.setKeepAliveTime(20, TimeUnit.SECONDS);
    executor.allowCoreThreadTimeOut(true);
}

void useSteadyTrafficPolicy(ThreadPoolExecutor executor) {
    executor.setKeepAliveTime(60, TimeUnit.SECONDS);
    executor.allowCoreThreadTimeOut(false);
}
```

This only illustrates encapsulating policy; real systems should avoid multiple components simultaneously mutating pool configuration without clear ownership conventions.

## 9. Starting core workers before tasks arrive

Normally, `ThreadPoolExecutor` creates workers when tasks need to run. To start some or all core workers ahead of time, you can use:

```java
int started = executor.prestartAllCoreThreads();
```

Or:

```java
boolean started = executor.prestartCoreThread();
```

These methods are useful when you want to prepare workers ahead of an expected load increase. They do not make core workers permanent threads: if `allowCoreThreadTimeOut(true)` is enabled, prestarted workers can still terminate after the idle period.

Prestarting can reduce worker creation cost at the time of receiving the first task, but it also makes the pool consume resources earlier. Use it only when latency requirements or load patterns provide clear justification.

## 10. Example configuring a pool and observing behavior

The example below creates a pool with two core workers, up to six workers, a bounded queue of 50 tasks, and a 20-second keep-alive:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class KeepAliveDemo {
    public static void main(String[] args) throws InterruptedException {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
            2,
            6,
            20,
            TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(50),
            new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            for (int i = 0; i < 10; i++) {
                final int taskId = i;
                executor.execute(() -> {
                    System.out.println(
                        Thread.currentThread().getName()
                            + " xử lý task " + taskId
                    );
                    try {
                        Thread.sleep(500);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                });
            }

            System.out.println("Pool size: " + executor.getPoolSize());
            System.out.println("Active: " + executor.getActiveCount());
            System.out.println("Queue size: " + executor.getQueue().size());
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

In this example, tasks can be processed by core workers; if the queue fills while load keeps arriving, only then does the pool need to expand beyond core. Because the queue has capacity 50 and the example submits only 10 tasks, one cannot assume the pool will create all six workers. This is why the interaction between queue and pool size must be understood when evaluating keep-alive.

Do not write tests based on the assumption that a thread will terminate at the exact 20th millisecond. OS scheduling, worker wakeup timing, and machine load make observed timing vary. Verify trends and states with metrics over sufficiently wide wait windows.

## 11. Tracking worker lifecycle with metrics

`ThreadPoolExecutor` provides useful observation methods:

| API | Meaning |
| --- | --- |
| `getPoolSize()` | Current worker count, an observational value at call time |
| `getActiveCount()` | Approximate number of workers executing tasks |
| `getLargestPoolSize()` | Largest number of workers the pool ever reached |
| `getTaskCount()` | Approximate total number of tasks scheduled for execution |
| `getCompletedTaskCount()` | Approximate number of completed tasks |
| `getQueue().size()` | Number of tasks waiting in the queue at observation time |
| `isShutdown()` | Whether the pool has started shutting down |
| `isTerminated()` | Whether the pool has completely terminated |

These metrics are primarily observational; several values are estimates and can change immediately after being read. Do not use a single snapshot to conclude exact execution history.

To evaluate `keepAliveTime`, monitor over time:

- Pool size after load drops.
- Active count and queue size during idle periods.
- Frequency of creating new workers when load returns.
- Task latency at the start of load.
- Number of rejected tasks.

If the pool shrinks quickly yet latency rises when load returns, keep-alive may be too short or core timeout may be inappropriate. If the pool holds many workers for a long time during low load, consider shortening keep-alive or enabling core timeout.

## 12. Distinguishing keep-alive from other time limits

| Concept | What does it control? |
| --- | --- |
| `ThreadPoolExecutor.keepAliveTime` | Time an idle worker waits for a new task before it can be removed |
| `Future.get(timeout, unit)` | Time a calling thread waits for a future's result |
| HTTP/socket timeout | Wait time for network operations |
| Task deadline | Business deadline a task must meet |
| Scheduled task delay | Time point at which a task is allowed to start running |

These concepts do not substitute for one another. For example, a task waiting on an HTTP response is still a running task to the worker; `keepAliveTime` does not terminate it. To limit I/O duration, timeouts must be configured on the HTTP client or network API.

Similarly, `Future.get(5, TimeUnit.SECONDS)` expiring only means the caller stops waiting after five seconds; it does not automatically alter keep-alive or stop the worker running the task.

## 13. Relation to other executor types

`keepAliveTime` is a configuration of `ThreadPoolExecutor`, but the same reasoning should not be applied to every executor:

- `Executors.newFixedThreadPool(n)` uses equal core and maximum counts; by default core workers are retained when idle, so keep-alive does not shrink the pool.
- `Executors.newCachedThreadPool()` uses an expandable pool policy and idle workers have a limited lifetime; suitable for short tasks and fluctuating load, though potential thread growth must be considered.
- `ScheduledThreadPoolExecutor` has its own core worker model and delayed task queue. Do not treat `keepAliveTime` as an expiration time for scheduled tasks; task execution timing is determined by delay/period and scheduler policy. The API documentation also recommends avoiding setting `corePoolSize` to 0 or enabling `allowCoreThreadTimeOut` for this executor type, because the pool may have no workers left to process tasks when they come due.
- Executors using virtual threads on JDKs supporting virtual threads have a different management model from traditional platform-thread pools; do not carry over platform-thread retention assumptions unmodified.

When using `Executors` factory methods, understand the queue policy and pool sizing the factory creates. When fine control over `keepAliveTime`, core timeout, queue, and rejection policy is needed, configuring `ThreadPoolExecutor` directly is usually clearer.

## 14. Common mistakes and fixes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Thinking `keepAliveTime` limits task runtime | Confusing worker wait time with task runtime | Set timeouts on I/O operations or task deadlines |
| Thinking core workers automatically expire per keep-alive | Core timeout is disabled by default | Call `allowCoreThreadTimeOut(true)` if genuinely needed |
| Enabling core timeout with keep-alive equal to 0 | Core timeout requires a positive duration | Configure positive keep-alive before enabling |
| Increasing `maximumPoolSize` without pool growing workers | Unbounded queue accepts tasks first | Choose an appropriately bounded queue and design backpressure |
| Setting a very long keep-alive for sparse load | Idle workers hold resources long | Measure load and consider shortening duration or enabling core timeout |
| Setting keep-alive too short | Workers get created/destroyed frequently under fluctuating load | Observe task arrivals and latency to choose a reasonable duration |
| Thinking prestart keeps workers forever | Core workers can still expire if core timeout is enabled | Treat prestart as early startup, not a guarantee of permanence |
| Expecting workers to terminate at an exact timestamp | Thread scheduling and machine load are non-deterministic | Check trends with metrics and sufficiently wide timeouts |
| Using keep-alive to handle hung tasks | An executing worker is not an idle worker | Put timeouts/cancellation inside tasks and I/O operations |

## 15. Practice exercises

### Exercise 1: Predicting worker lifecycle

A pool has `corePoolSize = 3`, `maximumPoolSize = 7`, `keepAliveTime = 15 seconds`, core timeout disabled. After a load burst, the pool has created seven workers and afterward no tasks remain.

**Question:** Under the default policy, which group of workers can terminate after the idle period?

**Answer:** The four workers exceeding core can terminate after waiting past keep-alive; the three workers within core are retained by default.

### Exercise 2: Enabling core timeout

Keep the configuration above and call `allowCoreThreadTimeOut(true)`.

**Question:** After no tasks remain, how many workers can remain in the pool?

**Answer:** Core workers can also expire. When no tasks remain, the pool can shrink to 0 workers. New arriving tasks will cause the executor to create workers to process them.

### Exercise 3: Why does maximumPoolSize have no effect?

A pool has `corePoolSize = 4`, `maximumPoolSize = 20`, and an unbounded queue. Rising load keeps four workers busy, and many tasks continue to be submitted.

**Question:** Why does the pool usually not grow to 20 workers?

**Answer:** After reaching core, the unbounded queue keeps accepting tasks, so the `execute()` algorithm does not need to create workers beyond core. A bounded queue or handoff mechanism changes scaling behavior.

### Exercise 4: Choosing a policy

A service receives load only in bursts, sometimes idle for many minutes. Each task is short and there is a requirement to reduce platform thread count when idle.

**Hint:** consider `allowCoreThreadTimeOut(true)` with a positive `keepAliveTime`; measure latency when load returns and resources saved. If tasks arrive continuously or require very low latency, retaining core workers may be more suitable.

## 16. Application rules in modern Java

1. Understand `keepAliveTime` as the time a worker **waits idly for a task**, not a task timeout.
2. By default, keep-alive applies to workers exceeding `corePoolSize`; core workers are retained.
3. Only enable `allowCoreThreadTimeOut(true)` when you want core workers to also terminate; when enabled, `keepAliveTime` must be greater than 0.
4. Consider the queue together with `corePoolSize` and `maximumPoolSize`: an unbounded queue can prevent the pool from scaling beyond core.
5. Use `setKeepAliveTime` and `setAllowCoreThreadTimeOut` to change policy when needed, but do not treat them as mechanisms to stop running tasks.
6. Use prestart when workers need to be prepared ahead of load; remember core timeout can still cause prestarted workers to terminate.
7. Monitor pool size, active count, queue size, task latency, and rejections to evaluate configuration against real load.
8. Distinguish keep-alive from I/O timeouts, Future wait timeouts, and business deadlines.
9. Understand each executor type's policy; do not mechanically apply `ThreadPoolExecutor` assumptions to scheduled executors or virtual-thread executors.

`keepAliveTime` is part of the worker scaling policy in `ThreadPoolExecutor`. Proper configuration requires looking simultaneously at **core size, maximum size, queue, and load characteristics**. When these factors are designed together, the pool can reduce resources while idle yet still meet processing demand when work returns.
