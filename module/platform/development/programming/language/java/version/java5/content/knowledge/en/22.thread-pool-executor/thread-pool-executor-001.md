# Core Components of a Thread Pool

## 1. What does ThreadPoolExecutor consist of?

`ThreadPoolExecutor` is a common implementation of `ExecutorService`, introduced in Java 5 in `java.util.concurrent`. It manages a group of worker threads to execute multiple tasks, instead of creating a new thread for each work submission.

A thread pool is composed of components that work together:

- **Core pool size:** the number of core workers that the pool maintains according to policy.
- **Maximum pool size:** the upper limit on the number of workers.
- **Keep-alive time:** the time an excess worker can wait for a new task before being terminated.
- **Work queue:** the place that stores tasks waiting for workers to process.
- **Thread factory:** how worker threads are created.
- **Rejected execution handler:** how tasks are handled when the pool cannot accept more.
- **Lifecycle and hooks:** how to close the pool, wait for completion, and customize points before/after running a task.

You can visualize it as:

```text
Caller
  |
  | execute(task)
  v
ThreadPoolExecutor
  |
  +--> Worker threads ------> chạy task
  |
  +--> Work queue ----------> giữ task đang chờ
  |
  +--> ThreadFactory -------> tạo worker mới
  |
  +--> Rejection handler ---> xử lý task bị từ chối
```

Understanding these components helps configure the pool appropriately for the load, avoid creating too many threads, avoid unbounded queue growth, and clearly define behavior when the system is overloaded.

## 2. Constructors and core parameters

The commonly used full constructor:

```java
ThreadPoolExecutor(
    int corePoolSize,
    int maximumPoolSize,
    long keepAliveTime,
    TimeUnit unit,
    BlockingQueue<Runnable> workQueue,
    ThreadFactory threadFactory,
    RejectedExecutionHandler handler
)
```

Each parameter controls a different aspect:

| Parameter | Meaning |
| --- | --- |
| `corePoolSize` | Number of core workers |
| `maximumPoolSize` | Maximum number of workers |
| `keepAliveTime` | Wait time for excess workers |
| `unit` | Unit of keep-alive time |
| `workQueue` | Queue of tasks waiting to be processed |
| `threadFactory` | Creates threads for workers |
| `handler` | Handles rejected tasks |

The constructor requires valid values, for example `corePoolSize >= 0`, `maximumPoolSize > 0`, `maximumPoolSize >= corePoolSize`, `keepAliveTime >= 0`, and the queue, factory, and handler objects must not be null. Misconfiguration can cause the constructor to throw `IllegalArgumentException` or `NullPointerException`.

There are shorter overloaded constructors that omit `ThreadFactory` and the handler; in that case, the executor uses the default factory and the default rejection policy.

## 3. corePoolSize: number of core workers

`corePoolSize` determines the number of workers that the executor prioritizes maintaining. When a new task arrives and the number of running workers is lower than the core size, the executor usually creates a new worker to run that task, even if the work queue can accept the task.

Configuration example:

```java
int corePoolSize = 3;
int maximumPoolSize = 8;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        corePoolSize,
        maximumPoolSize,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<Runnable>(50)
);
```

With the configuration above, the pool will create a worker when the current number of workers is less than 3 and there is a task to execute. After reaching 3 workers, new tasks are usually placed in the queue if the queue has space.

Core size does not mean that exact number of threads always exists as soon as the constructor runs. By default, core workers are created when tasks arrive; you can request pre-creating them with `prestartCoreThread()` or `prestartAllCoreThreads()`.

### 3.1. Starting core workers before tasks arrive

```java
executor.prestartCoreThread();      // Khởi động tối đa một core worker nếu cần
executor.prestartAllCoreThreads();  // Khởi động tất cả core worker còn thiếu
```

These methods are useful when you want to reduce the startup latency of the first task. Prestarting is not necessary if the application wants the pool to consume resources only when there is actual work.

### 3.2. Allowing core workers to time out

By default, core workers are not removed just for being idle longer than the keep-alive time. You can enable it:

```java
executor.setKeepAliveTime(30, TimeUnit.SECONDS);
executor.allowCoreThreadTimeOut(true);
```

When enabled, core workers can also terminate if idle long enough; the keep-alive time must be greater than 0. This feature is useful for pools that are infrequently active in cycles, helping reduce idle resources.

## 4. maximumPoolSize: limit on the number of workers

`maximumPoolSize` is the maximum number of workers the executor can maintain. However, it **does not mean the pool will always grow to this number** when tasks arrive.

With a work queue capable of storing tasks, the processing order of `execute` is basically:

1. If the worker count is less than the core size, try to create a new worker to run the task.
2. If the core size has been reached, try to put the task into the queue.
3. If the queue cannot accept the task, try to create a new worker up to the maximum size.
4. If no more workers can be added, reject the task according to the rejection handler.

Therefore, the maximum size only takes effect when the queue cannot accept the task. If an unbounded queue is used, the pool usually does not grow past the core size just because the backlog grows.

Example:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2,                       // core
        6,                       // maximum
        20, TimeUnit.SECONDS,
        new ArrayBlockingQueue<Runnable>(3)
);
```

When two workers are busy:

- The next three tasks can sit in the queue.
- When the queue is full and a new task arrives, the pool can create additional third through sixth workers.
- When there are already six workers and the queue is still full, the next task is rejected.

This is the **workers + bounded queue + rejection** model. The number of workers and the queue capacity must be chosen together; simply increasing the maximum size does not guarantee the system processes faster if the CPU or downstream services are already saturated.

## 5. keepAliveTime and TimeUnit

`keepAliveTime` specifies how long a worker beyond the core size can wait for a new task before terminating due to idleness. The `unit` parameter specifies the time unit:

```java
new ThreadPoolExecutor(
        2,
        10,
        45,
        TimeUnit.SECONDS,
        new LinkedBlockingQueue<Runnable>(100)
);
```

Here an excess worker can wait 45 seconds before being removed if there is no new task and the pool still needs to shrink back to the core level.

Points to remember:

- By default, keep-alive applies to workers beyond the core size.
- If `allowCoreThreadTimeOut(true)` is enabled, it also applies to core workers.
- Changing the time with `setKeepAliveTime(...)` while the pool is running affects the worker wait policy.
- `keepAliveTime` is not a task timeout; a long-running task is not automatically stopped just because it exceeds this duration.

## 6. Work queue: where waiting tasks are held

The work queue has a major impact on how the pool scales, latency, and load control capability. `ThreadPoolExecutor` takes a `BlockingQueue<Runnable>`.

Three common strategies:

| Strategy | Typical queue | Characteristics |
| --- | --- | --- |
| Direct handoff | `SynchronousQueue` | Does not store tasks; requires a worker to receive immediately or creates a worker |
| Unbounded queue | `LinkedBlockingQueue` without capacity limit | Can accumulate a large backlog; maximum pool size usually has little effect |
| Bounded queue | `ArrayBlockingQueue` or `LinkedBlockingQueue(capacity)` | Limits backlog; when full, the pool adds workers or rejects tasks |

### 6.1. SynchronousQueue: direct handoff

`SynchronousQueue` does not have ordinary storage capacity. An `offer` only succeeds when a consumer is ready to receive; otherwise, `ThreadPoolExecutor` can create an additional worker (within the maximum limit) or reject.

```java
BlockingQueue<Runnable> handoff = new SynchronousQueue<Runnable>();
```

This strategy is suitable when you want to hand off tasks directly to workers and can scale workers on demand within configured limits. If the maximum is too high or has no appropriate limit, sudden load spikes can create very many threads.

### 6.2. Unbounded queue: easy to accumulate backlog

```java
BlockingQueue<Runnable> queue = new LinkedBlockingQueue<Runnable>();
```

If no capacity is passed, `LinkedBlockingQueue` has a very large theoretical capacity. When core workers are busy, new tasks can continue to queue up instead of causing the pool to create workers up to the maximum size.

Consequences:

- `maximumPoolSize` almost does not control scaling in this configuration.
- Backlog can grow rapidly when submission rate exceeds processing rate.
- Memory can grow with the number of waiting tasks.
- Latency from submission time to execution start time can increase significantly.

Do not choose an unbounded queue just to avoid `RejectedExecutionException`; delaying rejection can turn overload into backlog and memory exhaustion.

### 6.3. Bounded queue: limiting the number of waiting tasks

```java
BlockingQueue<Runnable> queue =
        new ArrayBlockingQueue<Runnable>(200);
```

A queue with capacity 200 accepts at most 200 waiting tasks. When full, the executor has the opportunity to grow workers beyond core up to maximum. If worker capacity is exhausted, the rejection handler is invoked.

A bounded queue helps clearly define the backlog limit, but capacity alone does not create backpressure if the rejection policy merely drops tasks or throws errors that the caller does not handle.

## 7. ThreadFactory: controlling how workers are created

`ThreadFactory` is the interface used to create new threads. `ThreadPoolExecutor` calls the factory when it needs a worker. The default factory creates threads with basic configuration; applications can provide a custom factory to set name, group, daemon status, or uncaught exception handling according to policy.

Example of naming workers:

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

final class NamedThreadFactory implements ThreadFactory {
    private final AtomicInteger sequence = new AtomicInteger();
    private final String prefix;

    NamedThreadFactory(String prefix) {
        this.prefix = prefix;
    }

    @Override
    public Thread newThread(Runnable task) {
        return new Thread(task, prefix + "-" + sequence.incrementAndGet());
    }
}
```

Using the factory:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2, 4,
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<Runnable>(50),
        new NamedThreadFactory("report-worker"),
        new ThreadPoolExecutor.AbortPolicy()
);
```

Thread names are meaningful in logs, thread dumps, and system observability tools. When there are multiple pools, distinct prefixes help identify which component a worker belongs to.

Notes:

- `ThreadFactory` should return a new thread appropriate for the task, not reuse the same `Thread` for multiple workers.
- If the factory returns `null`, the executor cannot create a worker as requested; tasks may not execute as expected.
- Only set daemon status when you understand its impact on application lifecycle. Daemon threads do not keep the JVM alive once non-daemon threads have finished, so unfinished tasks may be abandoned when the JVM exits.
- Avoid arbitrarily setting high priority; thread priority is not a scheduling mechanism that guarantees business ordering.

## 8. RejectedExecutionHandler: handling when no more tasks can be accepted

When the executor has shut down or cannot accept new tasks due to worker and queue limits, it calls `RejectedExecutionHandler`.

Four built-in policies:

| Policy | Behavior |
| --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException`; this is the default |
| `CallerRunsPolicy` | If the executor has not shut down, runs the task on the calling thread |
| `DiscardPolicy` | Drops the new task without reporting an error |
| `DiscardOldestPolicy` | Drops the task at the head of the queue and retries submitting the new task |

Custom policy example:

```java
RejectedExecutionHandler handler =
        new RejectedExecutionHandler() {
            @Override
            public void rejectedExecution(
                    Runnable task,
                    ThreadPoolExecutor executor) {
                System.err.println("Rejected: " + task);
                throw new RejectedExecutionException("Pool is full");
            }
        };
```

The policy should be based on business semantics:

- Payment tasks or critical data recording must generally not be silently lost; they need error reporting, bounded retry, or persistence to durable storage.
- Replaceable update tasks or telemetry data that can tolerate loss may consider a drop policy, but it must be clearly documented in the contract.
- `CallerRunsPolicy` creates a form of backpressure because the caller must run the task itself; however, it changes the latency of the submitting thread and can cause issues if the caller is holding a lock.
- When the executor has shut down, `CallerRunsPolicy` does not run the task; it ignores the task according to the policy behavior. Therefore, do not rely on this policy to guarantee that every task always runs.

## 9. The execute algorithm: the queue decides when the pool grows workers

To configure properly, you need to understand the interaction between core, queue, and maximum. The general flow of `execute(command)`:

```text
Task mới đến
    |
    v
workerCount < corePoolSize?
    | Có
    v
Tạo worker chạy task đầu tiên
    |
    +------------------------------> Kết thúc nhánh
    |
    Không
    v
Thử offer task vào workQueue
    |
    +-- Thành công --> Kiểm tra trạng thái pool và bảo đảm có worker
    |
    +-- Thất bại
          |
          v
      workerCount < maximumPoolSize?
          | Có
          v
      Tạo worker chạy task
          |
          Không
          v
      RejectedExecutionHandler
```

The diagram is a conceptual model. The actual implementation also checks shutdown state and races between enqueueing and closing the pool; if a task is queued after the pool has shut down, the executor can remove the task and reject it.

The most important point: **the queue is not just a waiting area**; the queue type and capacity determine whether the pool prioritizes queuing or creating new workers.

Example:

| Configuration | When core workers are busy and a new task arrives |
| --- | --- |
| `LinkedBlockingQueue()` | Usually the queue accepts the task; the pool rarely grows past core |
| `ArrayBlockingQueue(10)` | The queue accepts up to 10 tasks; after that, the pool can grow workers up to maximum |
| `SynchronousQueue()` | Does not hold tasks; requires a worker to receive directly or creates a new worker |

## 10. Hook methods: extending worker behavior

`ThreadPoolExecutor` provides hooks for subclasses to customize:

- `beforeExecute(Thread t, Runnable r)`: runs before each task on the worker.
- `afterExecute(Runnable r, Throwable t)`: runs after each task.
- `terminated()`: runs when the executor has completely terminated.

Example measuring task time:

```java
import java.util.concurrent.*;

class MeasuringExecutor extends ThreadPoolExecutor {
    private final ThreadLocal<Long> startTime = new ThreadLocal<Long>();

    MeasuringExecutor() {
        super(
            2, 4,
            30, TimeUnit.SECONDS,
            new ArrayBlockingQueue<Runnable>(100)
        );
    }

    @Override
    protected void beforeExecute(Thread thread, Runnable task) {
        super.beforeExecute(thread, task);
        startTime.set(System.nanoTime());
    }

    @Override
    protected void afterExecute(Runnable task, Throwable error) {
        try {
            long elapsed = System.nanoTime() - startTime.get();
            System.out.println("Task took " + elapsed + " ns");
        } finally {
            startTime.remove();
            super.afterExecute(task, error);
        }
    }

    @Override
    protected void terminated() {
        try {
            System.out.println("Executor terminated");
        } finally {
            super.terminated();
        }
    }
}
```

This is an example illustrating hooks, not a complete metrics system. It is necessary to handle failing tasks and clean up `ThreadLocal` on every execution path. For tasks submitted with `submit`, exceptions are usually stored in `FutureTask`, so the `Throwable` parameter of `afterExecute` may be `null`; to observe those errors, you need to inspect `FutureTask` safely.

Do not arbitrarily throw exceptions from hooks because it can affect the worker and subsequent tasks. Hooks should be short, not block for long, and not perform heavy I/O on workers.

## 11. Monitoring state and metrics

`ThreadPoolExecutor` provides observation methods:

| Method | Information |
| --- | --- |
| `getPoolSize()` | Current number of workers according to pool state |
| `getActiveCount()` | Approximate number of workers actively executing tasks |
| `getCorePoolSize()` | Current core size |
| `getMaximumPoolSize()` | Current maximum size |
| `getLargestPoolSize()` | Largest number of workers ever reached |
| `getTaskCount()` | Approximate total number of tasks scheduled for execution |
| `getCompletedTaskCount()` | Approximate number of tasks completed |
| `getQueue().size()` | Number of tasks currently waiting in the queue |

These metrics mainly serve monitoring and diagnostics. Some are **approximate** or can change immediately after being read; do not use them as a synchronization mechanism or an absolute true/false condition.

You should observe together:

- Active worker count and total workers.
- Queue length and backlog growth trend.
- Completed task count, wait time before running, and processing time.
- Number of rejected tasks.
- Error rate and timeouts.
- CPU, memory, and downstream resource usage.

Looking only at `getActiveCount()` is not enough to conclude the pool is overloaded. A pool with a low active count but a continuously growing queue may be bottlenecked by its configuration or workers unable to take tasks.

## 12. Example configuring a bounded pool

The following example combines core/max, a bounded queue, a naming thread factory, and a rejection policy:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class ConfiguredPoolDemo {
    static final class NamedFactory implements ThreadFactory {
        private final AtomicInteger sequence = new AtomicInteger();

        @Override
        public Thread newThread(Runnable task) {
            return new Thread(
                    task,
                    "invoice-worker-" + sequence.incrementAndGet()
            );
        }
    }

    public static void main(String[] args) {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                2,
                5,
                30,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<Runnable>(20),
                new NamedFactory(),
                new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            for (int i = 1; i <= 10; i++) {
                final int id = i;
                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        System.out.println(
                                Thread.currentThread().getName()
                                + " processing invoice-" + id
                        );
                    }
                });
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Configuration:

- Maintains a policy minimum of 2 core workers.
- Allows expanding up to a maximum of 5 workers if the queue is full.
- Stores at most 20 waiting tasks in the queue.
- Workers are named with the prefix `invoice-worker`.
- When the pool cannot accept more tasks, `AbortPolicy` reports `RejectedExecutionException`.

The example submits 10 tasks, which may not fill the queue; therefore, it does not necessarily create all 5 workers. The actual number of workers depends on submission rate, processing rate, and queue state at each point in time.

## 13. Choosing configuration by workload type

There is no set of core/max/queue values suitable for every system. Start from the type of work and resource limits:

| Workload type | Configuration direction | What to observe |
| --- | --- | --- |
| CPU-bound | Worker count close to available CPUs, bounded queue | CPU saturation, context switching |
| I/O-bound | May need more workers than CPUs, but bounded by downstream | DB connections, HTTP connections, wait time |
| Short tasks, steady load | Stable pool, moderate queue | Throughput and latency |
| Long tasks, bursty load | Bounded queue, clear maximum, rejection policy | Backlog, rejection rate, wait time |
| Droppable or replaceable tasks | Drop policy only when business permits | Dropped task count and data consistency |

A rough estimate for CPU-bound work is to start around the number of available processors and measure in practice. For I/O-bound work, the number of workers can be higher because workers often wait on I/O, but avoid creating too many concurrent requests to downstream services.

Do not use a fixed formula in place of benchmarking and production observation. Processing time, load distribution, dependency latency, memory footprint, and SLAs all influence the choice.

## 14. Related modern APIs: virtual threads are not ThreadPoolExecutor

Since Java 21, `Executors.newVirtualThreadPerTaskExecutor()` provides an executor that creates one virtual thread per task. This is a different execution strategy from the platform thread worker pool model of `ThreadPoolExecutor`.

```java
try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> future = executor.submit(() -> "done");
    System.out.println(future.get());
}
```

The example uses Java 21 syntax: `ExecutorService` supports `AutoCloseable`, so it can be closed with try-with-resources. Do not use this syntax if the project still targets Java 5/8 compatibility.

Virtual threads fit many I/O-waiting tasks, but do not automatically limit database connections, downstream requests, or other resources. If you need to limit concurrency to external services, use a semaphore, connection pool, or dedicated limiting mechanism.

Do not try to apply `corePoolSize` and `maximumPoolSize` of `ThreadPoolExecutor` to a virtual-thread-per-task executor; the two models have different thread management policies.

## 15. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Increasing maximumPoolSize while using an unbounded queue | The pool usually queues instead of growing workers beyond core | Choose a bounded queue or direct handoff if appropriate |
| Using an overly large queue to avoid rejection | Backlog and latency grow, risking out-of-memory | Set capacity according to budget and SLA |
| Using SynchronousQueue with too high a maximum | Can create many workers under sudden load spikes | Limit maximum and monitor rejections |
| Choosing DiscardPolicy for critical tasks | Tasks can be silently lost | Use AbortPolicy or durable storage/retry mechanisms |
| Thinking CallerRunsPolicy always runs the task | When the executor shuts down, the policy does not run the task | Check lifecycle and handle rejection explicitly |
| Assuming keepAliveTime limits task runtime | Running tasks are not automatically stopped | Use task-level timeout/cancellation |
| Using ThreadFactory to create daemon threads without consideration | The JVM may exit before tasks complete | Choose daemon status according to application lifecycle |
| Hooks performing heavy I/O or throwing exceptions | Workers slow down or are disrupted | Keep hooks short, safe, and with error handling |
| Using approximate metrics as synchronization conditions | State changes between read and action | Use proper synchronization APIs |
| Forgetting to shut down the executor | Workers hold resources and can keep the JVM alive | Manage lifecycle in the component that owns the pool |

## 16. Practice exercises

**Exercise 1 — Observing core and maximum.** Create a pool with core 2, maximum 4, queue capacity 2. Submit multiple tasks with processing times long enough for the queue to fill. Observe the worker count increasing and when tasks get rejected.

**Exercise 2 — Comparing three queue types.** Try unbounded `LinkedBlockingQueue`, `ArrayBlockingQueue(5)`, and `SynchronousQueue` with the same core/max. Record differences in worker count and waiting task count.

**Exercise 3 — Customizing ThreadFactory.** Create a factory that names workers with a prefix and sequence number. Observe thread names in logs or thread dumps. Explain why readable names aid diagnostics.

**Exercise 4 — Rejection policy.** Make a small pool to induce overload. Compare `AbortPolicy` and `CallerRunsPolicy`; measure how much the submitting thread slows down. Do not use a drop policy for work that must not be lost.

**Exercise 5 — Monitoring metrics.** Print `getPoolSize()`, `getActiveCount()`, `getQueue().size()`, and `getCompletedTaskCount()` while the pool is running. Explain why these are observational values, not synchronization locks.

**Exercise 6 — Choosing configuration.** For a CPU-bound computation task and an I/O-bound HTTP service call task, propose core size, maximum size, queue, and rejection policy. State what data needs to be measured before finalizing the configuration.

## 17. Key takeaways

- `ThreadPoolExecutor` coordinates **workers, work queue, ThreadFactory, and rejection handler** to execute tasks in a controlled manner.
- `corePoolSize` controls the initial worker creation threshold; `maximumPoolSize` only takes effect when the queue cannot accept tasks.
- `keepAliveTime` controls idle workers beyond core; `allowCoreThreadTimeOut(true)` allows core workers to time out as well.
- **Queue type and capacity determine how the pool scales**: direct handoff, unbounded queue, and bounded queue produce different behaviors.
- `ThreadFactory` helps control worker creation; `RejectedExecutionHandler` defines behavior when overloaded or when the pool has shut down.
- `beforeExecute`, `afterExecute`, `terminated`, and metrics support customization/observation, but hooks should be short and metrics are only observational.
- Pool configuration must account for load, queue, downstream resources, latency, and rejection policy; do not choose based solely on CPU count or maximum size.
