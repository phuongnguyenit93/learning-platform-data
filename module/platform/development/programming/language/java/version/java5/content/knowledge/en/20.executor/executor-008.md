# Queue and Thread Bounds When Choosing Pool Configurations

## 1. The Problem: Where Should Resources Be Bounded?

A Java service receives requests and submits background tasks to an `ExecutorService`. If the arrival rate exceeds the processing rate, waiting tasks accumulate. If too many threads are created, the program pays for stack, scheduling, context-switching, and OS resource costs. If the queue is set too small or the thread limit too low, tasks are rejected prematurely.

Therefore, when configuring an executor, two distinct questions must be answered:

- **Worker thread bound:** at most how many tasks can execute concurrently in the pool?
- **Waiting task bound:** how much work not yet processed by workers does the system allow to accumulate in the queue?

These two bounds interact with each other. Choosing a large queue does not by itself increase processing capacity; it usually lengthens wait times and delays when the pool creates additional workers. Choosing a large maximum pool size also does not guarantee the pool will use all those threads if the queue always accepts tasks.

In modern Java, `ThreadPoolExecutor` remains the key API for controlling platform thread pools. This lesson focuses on how to choose `corePoolSize`, `maximumPoolSize`, queue type, rejection policy, and executor lifecycle; at the end it distinguishes this pool model from virtual threads.

## 2. Main Configuration Components of ThreadPoolExecutor

Basic constructor:

```java
ThreadPoolExecutor(
    int corePoolSize,
    int maximumPoolSize,
    long keepAliveTime,
    TimeUnit unit,
    BlockingQueue<Runnable> workQueue
)
```

Parameters:

| Component | Meaning |
|---|---|
| `corePoolSize` | Number of core workers the pool tries to maintain per operational policy |
| `maximumPoolSize` | Upper bound on worker threads |
| `keepAliveTime` | Time workers exceeding core can remain idle before being reclaimed |
| `unit` | Unit of keep-alive time |
| `workQueue` | Place holding accepted tasks not yet executed by a worker |

There is an extended constructor allowing an additional `ThreadFactory` and `RejectedExecutionHandler`:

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

Two additional parameters very important in real applications:

- `ThreadFactory` controls how threads are created, such as naming, daemon status, or `UncaughtExceptionHandler`.
- `RejectedExecutionHandler` determines how to handle cases when the executor cannot accept more tasks.

Values must be valid: `corePoolSize >= 0`, `maximumPoolSize > 0`, and `maximumPoolSize >= corePoolSize`; keep-alive must be non-negative. The queue must also be a valid non-null object.

## 3. Task Acceptance Algorithm: Why Does the Queue Affect Thread Count?

To choose the right configuration, you need to understand the sequence of `ThreadPoolExecutor.execute(task)`. Conceptually, when the executor is running:

1. If the current worker count is less than `corePoolSize`, the executor tries to create a new worker to run the newly received task.
2. Once core size is reached, the executor tries placing the task into `workQueue`.
3. If the queue cannot accept the task (usually because the queue is full or is a `SynchronousQueue` with no worker ready to receive immediately), the executor tries creating new workers up to `maximumPoolSize`.
4. If the task can neither be placed in the queue nor have a worker created beyond maximum, the task is rejected via `RejectedExecutionHandler`.

When a task is successfully accepted by the queue, the executor re-checks the running state to handle concurrent shutdown scenarios. Thus, the actual algorithm includes additional state checks and ensures a worker processes the queue; the following diagram depicts the main path when the executor is running.

The executor also rejects tasks once shut down, even if the queue has room. If the queue accepts a task right as shutdown occurs, the state re-check can remove that task from the queue and pass it to the rejection handler. Therefore, "the queue still has capacity" does not guarantee the executor will accept the task.

```mermaid
flowchart TD
    A["execute(task)"] --> B{"worker count < core?"}
    B -->|"Có"| C["Tạo worker chạy task"]
    B -->|"Không"| D{"Queue nhận task?"}
    D -->|"Có"| E["Task chờ trong queue"]
    D -->|"Không"| F{"worker count < max?"}
    F -->|"Có"| G["Tạo worker vượt core"]
    F -->|"Không"| H["RejectedExecutionHandler"]
```

This is the decisive point:

> With a capacitated queue, ThreadPoolExecutor typically prioritizes **placing tasks into the queue once core size is reached**, and only grows workers above core when the queue no longer accepts more.

Therefore, an unbounded queue can keep the pool from ever needing to scale from core to maximum under normal conditions.

## 4. Bounded Queue and Unbounded Queue Produce Very Different Behaviors

### 4.1. Bounded Queue: Has a Limit on Waiting Tasks

For example, `ArrayBlockingQueue` with fixed capacity:

```java
BlockingQueue<Runnable> queue = new ArrayBlockingQueue<>(500);

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        16,
        30,
        TimeUnit.SECONDS,
        queue
);
```

With the above configuration:

- The pool prioritizes creating up to 8 core workers.
- Once 8 workers exist, new tasks are queued up to 500 elements.
- When the queue is full, the executor can create additional workers from 9 to 16.
- When all 16 workers exist and the queue remains full, subsequent tasks are rejected.

A bounded queue sets a bound on **backlog**. This is a way to protect memory and provide an explicit overload signal.

### 4.2. Unbounded Queue: Backlog Can Keep Growing

`LinkedBlockingQueue`, when constructed without passing a capacity, has a very large theoretical capacity (`Integer.MAX_VALUE`):

```java
BlockingQueue<Runnable> queue = new LinkedBlockingQueue<>();

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        32,
        30,
        TimeUnit.SECONDS,
        queue
);
```

Even though `maximumPoolSize` is 32, under normal conditions the pool typically grows only to 8 workers. When all 8 workers are busy, new tasks keep entering the queue; the queue does not fill up, so the pool has no reason to grow workers beyond core.

Consequences:

- `maximumPoolSize = 32` does not automatically create 32 workers.
- Waiting tasks can accumulate massively when producers outpace consumers.
- Memory can grow steadily and eventually cause GC pressure or `OutOfMemoryError`.
- Queue wait latency can grow very high even though thread count stays unchanged.

**The name "unbounded" does not mean computer memory is infinite.** It simply means the queue does not enforce a small useful capacity to reject tasks early.

### 4.3. BlockingQueue Does Not Mean execute() Will Wait When the Queue Is Full

Even though the constructor takes a `BlockingQueue<Runnable>`, `ThreadPoolExecutor.execute(task)` inserts tasks into the queue in a way that **does not wait for capacity to free up**. If a bounded queue cannot accept the task, the executor tries creating a worker above core; if maximum is reached, it invokes the rejection handler.

Hence, a bounded queue by itself **limits the backlog**, but does not automatically make the submitting thread block like a `put()` call. To create backpressure, you must choose a suitable handler (such as `CallerRunsPolicy`), block/rate-limit at the submission layer, or use a dedicated admission control mechanism.

### 4.4. SynchronousQueue: Does Not Store Tasks to Wait

`SynchronousQueue` has no storage area holding elements. An `offer` succeeds only when a worker is ready to receive directly or an exchange mechanism matches.

```java
BlockingQueue<Runnable> queue = new SynchronousQueue<>();

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        0,
        100,
        60,
        TimeUnit.SECONDS,
        queue
);
```

This model prioritizes direct handoff:

- Does not accumulate a backlog in the queue.
- If no worker is ready to take the task, the executor can create new workers up to maximum.
- When maximum is reached and direct handoff fails, the task is rejected.
- If maximum is too large, traffic spikes can create very many platform threads.

`SynchronousQueue` suits certain direct handoff models and pools needing rapid expansion, but is not the default answer to every backlog problem.

## 5. Comparing Commonly Used Queue Types

| Queue | Waiting Limit | Characteristics | Use Case |
|---|---|---|---|
| `ArrayBlockingQueue(capacity)` | Bounded, fixed | Circular array, explicit capacity | Want to limit backlog and have predictable memory footprint |
| `LinkedBlockingQueue(capacity)` | Bounded if capacity passed | Linked list; nearly unbounded by default | Need a queue with configurable capacity |
| `SynchronousQueue` | Stores no elements | Direct handoff, capacity 0 | Want tasks handed directly to workers or to scale workers |
| `PriorityBlockingQueue` | Unbounded | Retrieves by priority, does not limit backlog | Need priority ordering; must control task volume yourself |
| `LinkedTransferQueue` | No fixed capacity | Concurrent queue supporting transfer | Specialized producer/consumer models, not a direct drop-in for bounded pool config |

Do not choose a queue solely by name. Consider **capacity, ordering, synchronization cost, fairness, and overload semantics**.

For a standard `ThreadPoolExecutor`, the queue must implement `BlockingQueue<Runnable>`. A priority queue requires elements with an appropriate comparator; `PriorityBlockingQueue` does not automatically limit task count.

## 6. Behavior Matrix of Core, Queue, and Maximum

Suppose configuration `core = 4`, `max = 10`:

| Queue Type | When All 4 Workers Are Busy | When Load Keeps Increasing | When Limits Are Reached |
|---|---|---|---|
| `ArrayBlockingQueue(100)` | Queues up to 100 waiting tasks | When queue is full, creates workers 5 through 10 | Queue full and 10 workers reached: reject |
| `LinkedBlockingQueue()` | Enqueues tasks into queue | Queue usually does not fill under practical conditions | Usually does not grow workers past 4; backlog grows |
| `SynchronousQueue` | No storage for tasks | Creates new workers up to 10 if no receiver | 10 workers reached and cannot hand off: reject |

Timeline diagram with a bounded queue:

```text
Tải tăng
   |
   v
worker: 1 -> 2 -> 3 -> 4       queue: 0
   |                           |
   | core đạt 4                |
   v                           v
worker: 4                      queue: 1 -> ... -> 100
   |                           |
   | queue đầy                 |
   v                           v
worker: 5 -> ... -> 10          queue vẫn đầy
   |
   | max đạt 10, queue đầy
   v
RejectedExecutionHandler
```

Therefore, if you want the pool to be able to expand up to maximum under high load, the queue must have finite capacity or use an appropriate handoff model. An unbounded queue often renders maximum size largely meaningless.

With a bounded queue of capacity `Q`, running tasks plus waiting tasks are typically upper-bounded by roughly `maximumPoolSize + Q` (excluding completed tasks). This is the configured limit on tasks held concurrently in the pool; it does not include requests/tasks still sitting in the calling layer before submission.

## 7. FixedThreadPool: Convenient, but Default Queue Is Unbounded

`Executors.newFixedThreadPool(n)` creates a pool with a fixed worker count and uses an unbounded queue to hold waiting tasks.

```java
ExecutorService executor = Executors.newFixedThreadPool(8);

for (int i = 0; i < 100_000; i++) {
    final int taskId = i;
    executor.submit(() -> process(taskId));
}
```

The pool does not create workers beyond 8, yet if producers submit tasks faster than processing speed, the queue can swell. This is a simple configuration, suited when task volume is controlled or backlog is bounded at another layer; it **does not provide backpressure on its own**.

If you need to limit the number of waiting tasks, construct `ThreadPoolExecutor` directly with a bounded queue and an explicit rejection policy.

## 8. SingleThreadExecutor: Serialized, Yet Can Still Build a Large Backlog

`Executors.newSingleThreadExecutor()` guarantees tasks execute sequentially by one worker. It is useful when a sequential event-processing lane or state updater is needed.

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

executor.submit(() -> updateIndex());
executor.submit(() -> publishEvent());
executor.submit(() -> persistCheckpoint());
```

However, this executor also uses an unbounded queue. If tasks arrive continuously while one task takes a long time, later tasks wait longer and the queue grows.

A single worker limits concurrency to 1; it **does not limit the number of accepted tasks**. If backlog limits are needed, use `ThreadPoolExecutor(1, 1, ..., boundedQueue, ...)` with an appropriate rejection policy.

## 9. CachedThreadPool: Direct Handoff and Ability to Create Many Threads

`Executors.newCachedThreadPool()` uses a model close to:

- `corePoolSize = 0`
- `maximumPoolSize = Integer.MAX_VALUE`
- `SynchronousQueue`
- Keep-alive around 60 seconds

Because there is no queue storing waiting tasks, when no worker receives directly, the pool can create a new worker. Idle threads are reused and can be reclaimed after keep-alive.

This configuration is convenient for certain short, independent workloads, but **is not a safe resource bound** when load can grow uncontrolled. Platform thread count can grow very large, exhausting OS resources or overloading downstream services.

If concurrency needs to be bounded, set a finite maximum and define an appropriate queue/rejection policy instead of defaulting to a cached pool for all I/O tasks.

## 10. Impact of keepAliveTime and allowCoreThreadTimeOut

`keepAliveTime` defines how long workers **above core** can remain idle before being reclaimed. By default, core workers are typically retained even when there are no tasks.

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        12,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200)
);
```

With this configuration:

- Four core workers are maintained under the default policy.
- Workers 5 through 12 can be reclaimed after 30 seconds of idleness.
- When load drops, the pool can shrink back to core size.

Core workers can also be allowed to time out:

```java
executor.allowCoreThreadTimeOut(true);
```

When enabled, core workers can terminate after keep-alive if idle; keep-alive must be greater than 0. When new tasks arrive, the pool can recreate workers.

Keep-alive governs **idle worker resources**, does not limit queue capacity, and does not decide how many tasks are accepted when the pool is busy.

## 11. Backpressure and RejectedExecutionHandler

When the queue is full and the pool has reached maximum, `ThreadPoolExecutor` calls `RejectedExecutionHandler`. The default policy is `AbortPolicy`, throwing `RejectedExecutionException`.

Four built-in handlers:

| Handler | Behavior on Rejection | Risks/Considerations |
|---|---|---|
| `AbortPolicy` | Throws `RejectedExecutionException` | Explicit; caller can return an error or retry in a controlled way |
| `CallerRunsPolicy` | If the executor is not shut down, runs the task immediately on the thread calling `execute` | Creates natural backpressure but slows down the producer |
| `DiscardPolicy` | Drops the new task without reporting an error | Can lose work silently |
| `DiscardOldestPolicy` | Drops the task at the head of the queue and retries submitting the new task | Can lose older tasks; not suitable for every priority order |

### 11.1. AbortPolicy: Explicit Rejection

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy()
);

try {
    executor.execute(this::process);
} catch (RejectedExecutionException ex) {
    // Trả lỗi quá tải, ghi metric hoặc áp dụng retry có giới hạn.
}
```

This is a good choice when the calling layer needs to know the task was not accepted. Do not immediately retry in an infinite loop because that can overload the system further.

### 11.2. CallerRunsPolicy: Slowing Down the Sender

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.CallerRunsPolicy()
);
```

Under saturation, the thread calling `execute` runs the task itself (if the executor is not shut down). The producer is therefore slowed down, reducing the rate of submitting new tasks.

However, this policy requires care:

- If the caller is a request-handling thread, that request may be prolonged.
- If the caller is an event loop or UI thread, running blocking work on the caller can break responsiveness.
- If the executor has shut down, `CallerRunsPolicy` does not run the task and drops it per the handler's behavior.

Do not use CallerRunsPolicy if the submitting thread has non-blocking requirements or must preserve very low latency.

### 11.3. Discard and DiscardOldest: Use Only When Task Loss Is Acceptable

Discard policies do not fit payment tasks, data writes, state updates, or work required to complete unless an external compensation/retry mechanism exists.

`DiscardOldestPolicy` especially requires caution with priority queues: the head element of the queue is the element retrieved first according to the comparator, which is not necessarily the "oldest" task chronologically or the least important task.

**Rule:** The rejection policy is part of the business contract. You must specify which tasks can be dropped, what the caller needs to know, and what recovery mechanism exists.

## 12. Queue Capacity Relates to Latency and Memory

A large queue is not free. If a task takes `S` seconds on average to process and there are `W` active workers steadily running, theoretical processing capacity is roughly `W / S` tasks per second (assuming independent tasks, continuously busy workers, and no downstream bottleneck).

If arrival rate `λ` exceeds processing throughput over a sustained period, the backlog grows. A bounded queue stops accepting more once capacity is reached, helping the system respond to overload instead of accumulating indefinitely.

Little's Law can be used to relate the number of tasks in the system, throughput, and residence time:

```text
L = λ × W

L: số task trung bình trong hệ thống (đang chạy + đang chờ)
λ: throughput thực tế (task/giây)
W: thời gian trung bình task ở trong hệ thống (giây)
```

If considering only the waiting queue, apply it to the queue component with the corresponding arrival/departure rates. The formula does not give an exact capacity when workloads fluctuate, but reminds us that larger queues mean longer wait times or larger backlogs at constant throughput.

**Estimation example:** If the system steadily processes 200 tasks/second and tolerates at most about 2 seconds of waiting, a rough target backlog is around 400 tasks. Verify with actual latency measurements, task duration distribution, traffic bursts, and behavior when downstream slows down.

Do not set the queue to a huge number merely because memory is available. A task waiting too long may expire in business terms before it ever runs.

## 13. Choosing Worker Count for CPU-Bound and I/O-Bound

No single formula fits every application. Workloads must be classified:

### 13.1. CPU-Bound

Tasks primarily compute, rarely waiting on I/O. Adding more threads than CPUs can increase context switching without increasing throughput.

A common starting point for experimentation is a worker count near available CPUs; sometimes adding one worker depending on workload. This is only a heuristic, not a law.

```java
int processors = Runtime.getRuntime().availableProcessors();

ThreadPoolExecutor cpuPool = new ThreadPoolExecutor(
        processors,
        processors,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(500)
);
```

### 13.2. I/O-Bound

Tasks frequently wait on databases, HTTP, filesystems, or other services. While one worker waits on I/O, another worker can use the CPU. The pool may need more workers than CPUs, but must respect connection limits, rate limits, and downstream capacity.

A traditional estimation model:

```text
N_threads ≈ N_cpu × (1 + W_wait / W_compute)

W_wait: thời gian chờ trung bình
W_compute: thời gian CPU trung bình
```

The formula is only a starting point. If increasing threads exceeds the connection pool limit or overloads a dependent service, overall system throughput can drop.

### 13.3. Separating Pools by Work Type

Do not let heavy CPU tasks, slow I/O requests, and logging tasks share one pool if they have very different timing characteristics and priority levels. Separating executors by workload allows setting bounds and measuring independently, while avoiding creating too many pools that push total threads past the system budget.

## 14. Example of an Operable Bounded Pool Configuration

An illustrative configuration for I/O tasks with relatively steady latency:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor ioExecutor = new ThreadPoolExecutor(
        8,                         // core
        16,                        // maximum
        30,                        // keep alive
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(500),
        runnable -> {
            Thread thread = new Thread(runnable);
            thread.setName("io-worker-" + thread.threadId());
            return thread;
        },
        new ThreadPoolExecutor.AbortPolicy()
);
```

`Thread.threadId()` exists since Java 19. If compatibility with older JDKs is required, use a separate thread-naming counter or `Thread.getId()` (deprecated in modern JDKs; should not be chosen for new code).

The example above is a starting point, not a universally optimal configuration. The numbers 8, 16, and 500 must be determined from actual load, target latency, memory budget, and downstream limits.

### 14.1. Thread Naming and Monitoring

In production environments, `ThreadFactory` should assign meaningful names, set daemon status according to application lifecycle, and configure uncaught error handling if appropriate. Do not use a thread factory to arbitrarily create daemon threads for work that must complete before the application exits.

Useful metrics from `ThreadPoolExecutor`:

```java
int poolSize = ioExecutor.getPoolSize();
int active = ioExecutor.getActiveCount();
int largest = ioExecutor.getLargestPoolSize();
long completed = ioExecutor.getCompletedTaskCount();
int queued = ioExecutor.getQueue().size();
int remaining = ioExecutor.getQueue().remainingCapacity();
```

These numbers are **point-in-time state estimates**, not a single atomic snapshot. You can monitor:

- Active workers / pool size.
- Queue depth and remaining capacity.
- Tasks completed and rejected.
- Queue wait time.
- Task execution time.
- Timeout rates, errors, and downstream load.

Do not use `getQueue()` to arbitrarily add/remove tasks in business code. This is an advanced observation/configuration API; direct manipulation can break pool state assumptions.

## 15. Shutdown: Resource Bounds Must Go Hand in Hand with Lifecycle

An executor must be closed properly so it does not keep threads alive indefinitely.

```java
ioExecutor.shutdown();

try {
    if (!ioExecutor.awaitTermination(30, TimeUnit.SECONDS)) {
        ioExecutor.shutdownNow();

        if (!ioExecutor.awaitTermination(30, TimeUnit.SECONDS)) {
            System.err.println("Executor did not terminate");
        }
    }
} catch (InterruptedException ex) {
    ioExecutor.shutdownNow();
    Thread.currentThread().interrupt();
}
```

- `shutdown()` stops accepting new tasks while letting accepted tasks continue to completion.
- `shutdownNow()` attempts to stop running tasks by interrupting workers and returns the list of unstarted waiting tasks; does not guarantee every running task stops immediately.
- `awaitTermination` waits for the executor to terminate within the specified duration.
- Tasks must cooperate with interrupts; blocking code should handle `InterruptedException` properly.

Do not treat `shutdownNow()` as a way to guarantee rolling back work. If a task writes data or calls external services, design idempotency and dedicated recovery mechanisms.

## 16. Prestarting Workers and Startup Control

By default, workers are typically created as tasks are submitted. If you want to pre-create core workers to reduce initialization latency on the first request:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        16,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(500)
);

executor.prestartAllCoreThreads();
```

`prestartAllCoreThreads()` creates core workers even when the queue has no tasks yet. This can reduce startup overhead on the first request thread, but also consumes resources early.

Use only when there is a measurable reason; not every pool needs prestarting.

## 17. ScheduledThreadPoolExecutor and Other Executor Types

Not every executor is configured with `corePoolSize`/`maximumPoolSize`/bounded work queue in the same way:

- `ScheduledThreadPoolExecutor` manages tasks by time/deadline and uses a specialized delay queue; do not replace its internal queue with an arbitrary queue.
- `ForkJoinPool` uses work-stealing and a different worker model; task queue and parallelism concepts have distinct semantics.
- `ThreadPoolExecutor` fits when explicit control over core/max, work queue, and rejection policy is needed.

If the problem is "run a task after a time interval" or "repeat periodically", `ScheduledExecutorService` is usually more suitable than placing timestamped tasks into a `PriorityQueue` and writing a manual scheduler.

## 18. Virtual Threads: Do Not Confuse with Thread Pool Bounds

Java 21 made virtual threads an official feature. `Executors.newVirtualThreadPerTaskExecutor()` creates one virtual thread for each submitted task; this is **not** a fixed-size pool with `corePoolSize` and `maximumPoolSize` to bound concurrency.

```java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> response = executor.submit(() -> callRemoteService());
    System.out.println(response.get());
}
```

Virtual threads help handle many blocking tasks at lower cost than platform threads across many I/O workloads. However, that does not make external resources infinite:

- Database connections remain limited.
- Remote APIs still have rate limits.
- File descriptors and memory remain finite.
- The system still needs to bound how many tasks use critical resources concurrently.

If using virtual threads, bound **business resources** with semaphores, connection pools, rate limiters, or bulkheads, rather than trying to turn a virtual thread executor into a fixed thread pool.

Example limiting concurrent calls to an external service:

```java
import java.util.concurrent.Semaphore;

Semaphore remotePermits = new Semaphore(100);

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> result = executor.submit(() -> {
        remotePermits.acquire();
        try {
            return callRemoteService();
        } finally {
            remotePermits.release();
        }
    });

    System.out.println(result.get());
}
```

The example limits at most 100 tasks holding a permit to call the remote service. However, if the application submits an unbounded number of tasks, it can still create very many virtual threads waiting for permits and consume memory. To bound **accepted tasks** as well, you need admission control at the submit layer (such as `tryAcquire` before submit and releasing the permit when the task finishes or submission fails), or input rate limiting.

## 19. Process for Choosing Configuration by Requirements

You can follow this sequence:

1. **Identify the workload:** CPU-bound, I/O-bound, blocking, or mixed.
2. **Set the worker budget:** consider CPUs, connection count, downstream limits, and OS limits.
3. **Set maximum backlog:** calculate from target latency and memory allocated for waiting tasks.
4. **Choose the queue:** bounded queue if backlog must be limited; handoff queue if workers should receive directly; avoid unbounded queues when producers are uncontrolled.
5. **Define saturation behavior:** reject, caller-runs, or intentional discard; do not lose tasks silently.
6. **Measure:** queue depth, active count, task latency, rejections, and downstream errors.
7. **Load test overload:** push submit rate past throughput, verify the queue does not exceed capacity, worker count does not exceed max, and rejections follow policy.
8. **Test shutdown:** ensure tasks finish or cancel per contract and interrupts are handled properly.

### 19.1. Quick Decision Table

| Requirement | Configuration/Executor Type to Consider |
|---|---|
| Tightly bound backlog and workers | `ThreadPoolExecutor` + bounded queue + clear rejection |
| CPU-bound, relatively uniform workload | Pool with workers close to CPU count, latency-bounded queue |
| I/O-bound with connection limits | Pool with concurrency matching downstream and bounded queue |
| Sequential FIFO | Single worker with bounded queue if backlog control is needed |
| Direct handoff, no waiting queue wanted | `SynchronousQueue` and finite maximum |
| Heavy blocking I/O with virtual threads | Virtual-thread-per-task + semaphore/rate limit/admission control |
| Scheduled tasks | `ScheduledExecutorService` |
| Splittable parallel tasks, work-stealing | `ForkJoinPool` suited to workload |

## 20. Practice Lab

**Context:** A service receives report-generation requests. Each report queries data and writes a file. Normal load is around 20 tasks/second, but bursts can reach 200 tasks/second. The goal is to avoid an unbounded backlog and respond clearly under overload.

### Exercise A — Replacing an Unbounded Queue with a Bounded Queue

1. Create a `ThreadPoolExecutor` with core 4, max 8, keep-alive 30 seconds, and `LinkedBlockingQueue<>(100)`.
2. Submit multiple tasks simulating blocking using `CountDownLatch`.
3. Observe worker count and queue depth when submitting more than 100 tasks.
4. Explain why the pool only creates workers above core after the queue stops accepting more.

### Exercise B — Comparing Three Queue Types

Keep core/max unchanged and try in turn:

- `ArrayBlockingQueue<>(100)`.
- `LinkedBlockingQueue<>(100)`.
- `SynchronousQueue<>()`.

Record waiting task count, created worker count, and rejection count. Explain the difference among 0 capacity, finite capacity, and an unbounded queue.

### Exercise C — Choosing a Rejection Policy

1. Use `AbortPolicy` and catch `RejectedExecutionException` to return an overload status.
2. Use `CallerRunsPolicy` and measure how long the submitting thread is prolonged.
3. Use `DiscardPolicy` in a separate experiment and count lost tasks.
4. Recommend an appropriate policy for reports that must be saved.

### Exercise D — Estimating Workers and Queue

Assume average processing time is 200 ms, I/O-bound workload, target wait latency 2 seconds. Do the following:

1. Estimate throughput with 8 workers if they stay busy.
2. Estimate initial backlog via Little's Law.
3. Choose an experimental queue capacity.
4. List metrics to measure for tuning.

Do not treat rough calculation results as final production configuration.

### Exercise E — Virtual Threads and Downstream Limits

Create `newVirtualThreadPerTaskExecutor`, using a `Semaphore` to limit 50 concurrent calls to an external service. Explain why the number of waiting virtual threads can still grow large and where admission control is needed.

**Completion criteria:** accurately explain ThreadPoolExecutor's admission algorithm, predict behavior when the queue is full, choose a bounded queue and suitable rejection, distinguish thread limits from task limits, and know virtual threads do not create backpressure automatically.

## 21. Key Takeaways

- `corePoolSize` determines core worker count; `maximumPoolSize` only takes scaling effect when the queue does not accept additional tasks.
- With a bounded queue, the executor typically creates workers up to core, then queues tasks, and only scales workers up to maximum when the queue is full.
- With an unbounded queue, backlog can grow configurationally without bound and the pool usually does not scale past core; maximum may go almost unused.
- `SynchronousQueue` does not store waiting tasks; it requires direct handoff and can cause the pool to create additional workers.
- A bounded queue helps limit memory and wait latency, though capacity must be chosen based on throughput, latency, and task size.
- Rejection policy is the overload contract: `AbortPolicy` signals errors explicitly, `CallerRunsPolicy` creates backpressure but can block the caller, and discard risks losing work.
- `keepAliveTime` manages idle workers; it does not limit the queue. `allowCoreThreadTimeOut` allows core workers to be reclaimed as well.
- `Executors.newFixedThreadPool` and `newSingleThreadExecutor` use unbounded queues; convenience does not equal backpressure.
- A virtual-thread-per-task executor is not a fixed-size pool; bound downstream resources and admission rate.
- Measure queue depth, active workers, latency, rejections, and shutdown behavior; configurations must be tested under load exceeding capacity.

### Standard References

- [Java SE API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html)
- [Java SE API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html)
- [Java SE API — LinkedBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html)
- [Java SE API — SynchronousQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/SynchronousQueue.html)
- [Java SE API — Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html)
- [Java SE API — ThreadFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadFactory.html)
- [Java SE API — RejectedExecutionHandler](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/RejectedExecutionHandler.html)
