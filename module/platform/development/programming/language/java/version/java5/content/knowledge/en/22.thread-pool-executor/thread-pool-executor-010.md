# Resource Limits and Backpressure Control

## 1. Why does ThreadPoolExecutor need resource limits?

A thread pool helps reuse workers and limit the number of concurrently executing threads. However, **limiting the worker count is not synonymous with limiting total resources**. If a pool has a fixed number of workers yet an unbounded queue, the application can still accept millions of waiting tasks, retain many objects in the heap, increase latency, and eventually exhaust memory.

In a system with fluctuating load, the incoming task rate can exceed the rate workers process. If the executor keeps accepting work, backlog grows. A reliable design must simultaneously control:

- The number of workers allowed to run.
- The number of tasks allowed to wait.
- Behavior when both workers and the queue are full.
- Producer submission rate when consumers cannot keep up.
- Policies for handling rejected, timed-out, or retry-needed tasks.

**`ThreadPoolExecutor`** in `java.util.concurrent` provides the parameters to do this: `corePoolSize`, `maximumPoolSize`, `keepAliveTime`, `BlockingQueue`, and `RejectedExecutionHandler`. This API was introduced in Java 5 and remains the standard tool in modern Java when pools and backlogs need control.

This lesson belongs to the **ThreadPoolExecutor** chapter of module **JAVA_VERSION_JAVA5**. The focus is on resource limits and controlling work admission rate, without delving into obsolete mechanisms. After this lesson, readers can design an explicitly bounded pool, predict how the executor accepts tasks, and choose policies when the system saturates.

## 2. A thread pool has multiple distinct limits

Consider a pool with three workers and a queue holding at most one hundred tasks. At one point in time, the pool can hold:

- At most three tasks currently being executed by workers.
- At most one hundred tasks waiting in the queue.
- Subsequent tasks are accepted only if the executor can create additional workers within limits or the admission policy permits.

Therefore, **worker count and queue capacity are two separate limits**.

| Resource | Parameter/mechanism | What to control |
|---|---|---|
| Core workers | `corePoolSize` | Number of workers the pool maintains per core policy |
| Total workers | `maximumPoolSize` | Ceiling on worker count |
| Excess workers | `keepAliveTime` | Time workers beyond core can be idle before reclamation |
| Waiting tasks | `BlockingQueue` | Number of work items retained for later processing |
| Rejected tasks | `RejectedExecutionHandler` | How to react when no more can be accepted |
| Memory per task | Task and payload design | Size of data held inside the queue |
| Wait latency | Queue depth and processing rate | Time a task must wait before running |

If only `maximumPoolSize` is set while an unbounded queue is used, the pool usually does not grow workers beyond core while the queue can still accept tasks. The queue can swell before `maximumPoolSize` is ever used. Hence, to control both thread count and backlog, the queue must be designed together with the pool parameters.

## 3. How ThreadPoolExecutor accepts a task

With a typical configuration, when calling `execute(task)`, `ThreadPoolExecutor` processes in the following general order:

1. If the current worker count is less than `corePoolSize`, the executor tries creating a new worker to run the task.
2. Once enough core workers exist, the executor tries putting the task into `workQueue`.
3. If the queue cannot accept the task because it is full, the executor tries creating new workers up to `maximumPoolSize`.
4. If no more workers can be added or the executor has shut down, the task is rejected via `RejectedExecutionHandler`.

Diagram:

~~~text
                  execute(task)
                       |
                       v
           workers < corePoolSize?
                 /          \
               Có            Không
               |               |
               v               v
        Tạo worker mới     offer vào queue
                               |
                       +-------+-------+
                       |               |
                    Thành công       Queue đầy
                       |               |
                       v               v
                 Chờ worker       workers < max?
                                    /       \
                                  Có         Không
                                  |            |
                                  v            v
                             Tạo worker     RejectedExecutionHandler
                             vượt core
~~~

The important point is that **the executor prioritizes putting tasks into the queue after reaching core**, and only grows workers beyond core when the queue cannot accept the task. Therefore, `maximumPoolSize` does not mean the pool will immediately create the maximum number of workers when load rises.

### Reasoning example

Suppose:

- `corePoolSize = 2`
- `maximumPoolSize = 4`
- queue has capacity `3`

When continuously submitting slow tasks, state can progress as follows:

| Additional task submitted | Workers | Queue | Behavior |
|---:|---:|---:|---|
| 1 | 1 | 0 | Create first worker |
| 2 | 2 | 0 | Create second worker |
| 3 | 2 | 1 | Put into queue |
| 4 | 2 | 2 | Put into queue |
| 5 | 2 | 3 | Put into queue |
| 6 | 3 | 3 | Queue full, create worker beyond core |
| 7 | 4 | 3 | Create fourth worker |
| 8 | 4 | 3 | Reject per rejection policy |

The table illustrates a fast burst of submissions while workers have not yet finished tasks; if workers complete while the producer is submitting, actual state can differ.

## 4. Configuring ThreadPoolExecutor with a bounded queue

Commonly used constructor:

~~~java
ThreadPoolExecutor(
    int corePoolSize,
    int maximumPoolSize,
    long keepAliveTime,
    TimeUnit unit,
    BlockingQueue<Runnable> workQueue
)
~~~

Example:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor pool = new ThreadPoolExecutor(
    2,                          // corePoolSize
    4,                          // maximumPoolSize
    30L,                        // keepAliveTime
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<Runnable>(100)
);
~~~

This configuration means:

- The pool uses two core workers.
- When the queue has space, new tasks are queued after core has been reached.
- When the queue is full, the pool can increase worker count up to at most four.
- When the queue is full and four workers have been reached, new tasks are rejected under the default `AbortPolicy`.
- Workers exceeding `corePoolSize` can be reclaimed after idle time per `keepAliveTime`.

`100` is the queue capacity, not a limit on the total number of tasks ever submitted. In the configuration above, the number of running and waiting tasks can reach about `4 + 100` when the pool saturates, depending on actual state. The queue limits the number of waiting elements; it does not limit the payload size of each task.

### A bounded queue does not mean the whole system is bounded

If an application has multiple pools, each with its own queue, total waiting capacity is the sum of the queues. If the producer builds additional task lists before submitting, those lists also hold memory. If tasks reference large request bodies or large object graphs, the queue only limits the number of references rather than accurately bounding bytes.

Therefore, resource limits must consider the entire path:

- Number of running tasks.
- Number of waiting tasks in the executor.
- Buffers and queues at the upstream layer.
- Size of data retained by each task.
- Number of executors coexisting in the application.

## 5. Choosing an appropriate BlockingQueue

`ThreadPoolExecutor` takes a `BlockingQueue<Runnable>` to hold tasks not yet executed by workers. The queue type directly affects worker scaling behavior and backlog level.

### ArrayBlockingQueue

`ArrayBlockingQueue` is a queue with fixed bounded capacity:

~~~java
BlockingQueue<Runnable> queue =
    new ArrayBlockingQueue<Runnable>(200);
~~~

Characteristics:

- Has a defined capacity upon creation.
- Does not grow capacity beyond the declared limit.
- Easy to predict the limit on waiting tasks.
- Can select fairness in the constructor if a fair waiting policy is needed, though fairness can impact throughput.

Suitable when an explicit backlog limit is needed and the maximum waiting task count can be estimated.

### LinkedBlockingQueue

`LinkedBlockingQueue` can be created with bounded capacity:

~~~java
BlockingQueue<Runnable> queue =
    new LinkedBlockingQueue<Runnable>(500);
~~~

If using the no-argument constructor, the queue has a very large theoretical capacity up to the implementation limit, so in practice it is usually regarded as **effectively unbounded**. With `ThreadPoolExecutor`, pass an explicit capacity when memory control is needed.

Characteristics:

- Can choose finite capacity.
- Based on linked nodes so there is per-element memory overhead.
- Can be suitable when a larger queue or enqueue/dequeue behavior fits the workload.
- Do not choose the default constructor merely to avoid rejection; backlog can still accumulate until memory runs out.

### SynchronousQueue

`SynchronousQueue` does not store elements to wait in the way an ordinary queue does. Each insertion requires a worker receiving directly or a worker that can be created to receive:

~~~java
BlockingQueue<Runnable> handoff =
    new SynchronousQueue<Runnable>();
~~~

Characteristics:

- Has no stored backlog capacity.
- Creates a direct handoff mechanism between producer and consumer.
- If no worker receives and the pool has reached `maximumPoolSize`, tasks can be rejected.
- Can cause the pool to scale workers faster than configurations with buffered queues.

It suits models that want to hand work directly to workers and do not want to retain backlog in a queue, yet reasonable worker limits must be set to avoid creating too many threads.

### Comparing choices

| Queue | Capacity | Behavior when workers are busy | When suitable |
|---|---|---|---|
| `ArrayBlockingQueue(capacity)` | Finite, fixed | Holds up to configured task count then reports queue full | Need explicit backlog limit |
| `LinkedBlockingQueue(capacity)` | Finite if capacity passed | Holds tasks up to capacity then full | Need bounded linked queue |
| `LinkedBlockingQueue()` | Very large in practice | Can continue accepting for a long time | Avoid if memory bounds are needed |
| `SynchronousQueue` | Does not store waiting tasks | Requires a worker to receive directly or creates new worker | Direct handoff, no backlog wanted |
| `PriorityBlockingQueue` | No useful default bound | Holds tasks in priority order | Use only when priority matters and load is bounded elsewhere |

There is no single best queue for every system. Choose according to acceptable backlog level, priority requirements, latency, memory, and saturation policy.

## 6. Why are unbounded queues dangerous?

Suppose each task holds a request, parsed data, several business objects, and callbacks. If the producer submits faster than processing speed over a long duration, an unbounded queue retains more and more references.

Consequences can include:

- Heap grows steadily and GC must work harder.
- Task wait time rises even though worker count stays unchanged.
- Old requests wait too long, making results no longer useful.
- As memory nears exhaustion, the system can throw `OutOfMemoryError`.
- Upstream components continue sending work and worsen the situation.

Example:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);
~~~

This factory creates a pool with four workers yet uses an unbounded queue. It limits executing threads, **not waiting tasks**.

If the service needs a backlog limit, configure `ThreadPoolExecutor` directly with a specific-capacity queue and an appropriate rejection policy.

### Long-waiting tasks may already be expired

A task with a two-second deadline that sits in a queue for ten seconds before running may no longer have value. A large queue does not make the system healthier if it only holds already-expired work.

Determine:

- Maximum duration a task is allowed to wait.
- Whether expired tasks can be dropped or rejected.
- Whether the producer can retry at another layer.
- Whether retries create additional load while the system is saturated.

Do not retry immediately in an unbounded loop upon receiving rejection; that behavior can turn backpressure into an even larger load surge.

## 7. RejectedExecutionHandler: policy when the pool saturates

When the executor cannot accept a new task, `RejectedExecutionHandler` decides how to respond. Four common standard policies:

| Policy | Behavior | Risk/usage |
|---|---|---|
| `AbortPolicy` | Throws `RejectedExecutionException` | Default; caller clearly knows acceptance failed |
| `CallerRunsPolicy` | Runs task in calling thread if executor has not shut down | Slows producer, creates backpressure; can affect request-serving threads |
| `DiscardPolicy` | Drops rejected task | Silent work loss; use only if tasks are droppable |
| `DiscardOldestPolicy` | Drops queue head task then retries submitting new task | Loses old task; use only if policy favoring new tasks is approved |

### AbortPolicy: explicit rejection

This is the default choice of common constructors:

~~~java
ThreadPoolExecutor pool = new ThreadPoolExecutor(
    2,
    4,
    30L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<Runnable>(100),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

The caller can catch the exception:

~~~java
try {
    pool.execute(task);
} catch (RejectedExecutionException e) {
    recordRejectedTask(task);
}
~~~

`recordRejectedTask` is business logic: it can record metrics, return an error to the caller, persist to durable storage, or route to controlled retry. Do not merely log and treat the task as handled.

### CallerRunsPolicy: creating backpressure at the producer

~~~java
ThreadPoolExecutor pool = new ThreadPoolExecutor(
    2,
    4,
    30L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<Runnable>(100),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
~~~

When saturated, the thread calling `execute` can run the task itself. Because the producer must spend time performing the work, the rate of submitting new work naturally drops.

This mechanism can be useful in simple producer-consumer pipelines, yet requires consideration:

- If the producer is an HTTP request handling thread, that request will be held longer.
- If the producer holds a lock, a task running in the caller may call back into code needing that lock and cause deadlock.
- If the caller is an event loop or a single-purpose thread, running heavy tasks in the caller can stall the entire event loop.
- When the executor has shut down, `CallerRunsPolicy` does not run the task; the task is dropped per handler behavior.

Do not use `CallerRunsPolicy` as an unconditional backpressure solution. It shifts work onto the submitting thread, so you must understand which thread bears that cost.

### DiscardPolicy and DiscardOldestPolicy

These two policies can lose work. They are only suitable when:

- Tasks are transient updates that can be superseded.
- Older tasks expire and newer tasks carry higher value.
- The system already has metrics and monitoring for dropped tasks.
- Business semantics explicitly accept potential data loss.

For payments, transaction recording, mandatory notifications, or critical data updates, do not drop tasks without durable storage and recovery mechanisms.

## 8. Writing a business-aligned RejectedExecutionHandler

You can supply a custom handler when tasks need to be recorded or routed to another handling mechanism:

~~~java
RejectedExecutionHandler handler =
    new RejectedExecutionHandler() {
        public void rejectedExecution(
                Runnable task,
                ThreadPoolExecutor executor) {

            if (executor.isShutdown()) {
                throw new RejectedExecutionException(
                    "Executor đã đóng"
                );
            }

            recordRejectedTask(task);
        }
    };
~~~

The example only illustrates the extension point; `recordRejectedTask` must be implemented for the real system. The handler should not block indefinitely or resubmit back into the same saturated executor.

A good handler needs to determine:

1. Can the task be retried?
2. Where is retry performed and is there a count limit?
3. Is there a deadline or expiration time?
4. Must an error be returned to the producer immediately?
5. Has the task been durably persisted before acknowledging acceptance?
6. When the executor shuts down, how is the task handled?

**Rejection is a business outcome that must be observed**, not merely an internal detail of the thread pool.

## 9. Backpressure: slowing the submission source when the system cannot keep up

**Backpressure** is how the work-generating source is throttled based on the acceptance or processing capacity of downstream layers. The goal is to prevent unbounded backlog growth.

Common approaches:

- **Caller runs:** producer processes the task itself when the pool is full, if the caller thread can do so safely.
- **Fast rejection:** return an error or overload signal so upstream slows down.
- **Upstream concurrency limits:** allow only a limited number of concurrent requests/tasks to enter.
- **Semaphore:** limit the number of running and waiting tasks within a processing region; the producer must acquire a permit before taking work and release it upon completion.
- **Durable queue:** store work in a broker or storage with limits/retention policies when load needs decoupling from the process.
- **Rate throttling:** limit the number of tasks emitted per unit time if the target system has quotas.

Not all backpressure lives inside `ThreadPoolExecutor`. A bounded queue and rejection policy are control points at the pool; applications often need to propagate overload signals back up to the request-accepting layer.

### Example limiting running and waiting work with Semaphore

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.ExecutorService;

final class BoundedSubmitter {
    private final ExecutorService executor;
    private final Semaphore permits;

    BoundedSubmitter(ExecutorService executor, int maxOutstanding) {
        this.executor = executor;
        this.permits = new Semaphore(maxOutstanding);
    }

    void submit(final Runnable task) throws InterruptedException {
        permits.acquire();

        try {
            executor.execute(new Runnable() {
                public void run() {
                    try {
                        task.run();
                    } finally {
                        permits.release();
                    }
                }
            });
        } catch (RuntimeException e) {
            permits.release();
            throw e;
        }
    }
}
~~~

`Semaphore` limits the total number of tasks accepted through `BoundedSubmitter` that have not yet completed, including both running and waiting tasks. The example assumes every task is wrapped and submission can fail synchronously; the permit must be returned when the task cannot be handed off to the executor.

Notes:

- `submit()` can block at `acquire()`, so callers need to choose a timeout or rejection policy if they cannot wait indefinitely.
- When the executor is shut down, `execute()` can throw `RejectedExecutionException`; catching `RuntimeException` in the example returns the permit before propagating the error.
- If the task itself throws an exception, the `finally` block still releases the permit.
- Do not call `permits.release()` twice for the same acquisition.
- The lifecycles of `BoundedSubmitter` and the executor must be managed consistently.

For large systems, a bounded queue can be used directly in `ThreadPoolExecutor`; a semaphore is useful when limiting outstanding work across multiple steps or multiple executors.

## 10. Sizing the pool by work type

No single worker count fits every load. Consider the nature of the tasks:

### CPU-bound

Tasks primarily use CPU with little I/O wait. Creating too many workers can increase context switching and CPU contention without proportional throughput gains.

A common starting point is a worker count near available CPUs, then measuring and tuning:

~~~java
int cpuCount = Runtime.getRuntime().availableProcessors();
~~~

Do not treat this number as a mandatory cap. Containers, CPU quotas, GC, and other tasks in the process also affect actual resources.

### I/O-bound

Tasks frequently wait on network, database, or files. While one worker waits on I/O, the CPU can process another task; hence worker count can exceed CPU count. However, raising workers excessively can cause:

- Too many concurrent database connections.
- Exceeding connection pools or quotas of external services.
- Increased stack memory and context-switching overhead.
- Heavy pressure on downstream systems.

Limit concurrency according to dependency capacity, not solely by CPU.

### Initial estimation formula

A rule-of-thumb formula often used to visualize worker levels:

\[
N_{\text{threads}} \approx N_{\text{cpu}} \times U_{\text{target}} \times \left(1 + \frac{W}{C}\right)
\]

Where:

- `N_cpu`: number of available CPUs.
- `U_target`: target CPU utilization, from 0 to 1.
- `W`: average wait time of a task.
- `C`: actual CPU processing time of a task.

This is only an **initial estimate**, not a formula guaranteeing throughput or latency. Wait time can change with load; dependencies have their own limits; tasks have varying processing time distributions. Always measure under representative load and tune accordingly.

## 11. Sizing queue capacity by latency and memory

Queue capacity should not be picked just because of a nice round number. Ask:

- How long is a task allowed to wait at most?
- How much data does each task hold?
- How long does a worker take to process on average?
- What is the task arrival rate during peak hours?
- How many concurrent requests can downstream systems handle?
- When the queue is full, can tasks be rejected or stored elsewhere?

### Little's Law for thinking about backlog

In a stable system, Little's Law expresses:

\[
L = \lambda \times W
\]

Where:

- `L` is the average number of work items in the system.
- `λ` is the average completion rate (items/second).
- `W` is the average time an item spends in the system.

For example, if the system completes an average of 40 tasks/second and a task spends an average of 0.5 seconds in the system, the average number of tasks in the system is about 20.

This formula helps relate throughput, existing work items, and wait time. It does not let you derive a single optimal queue capacity when the system experiences bursts, variable task durations, or unstable load.

### Estimating queue wait

If there are `N` workers and each worker completes an average of `μ` tasks/second under representative load, approximate total throughput when the pool is continuously busy is `N × μ`. A queue holding `Q` tasks can produce a wait time around:

\[
W_{\text{queue}} \approx \frac{Q}{N \times \mu}
\]

This is a rough estimate to check whether a backlog level fits deadlines. It does not fully account for service-time distributions, priority tasks, uneven workers, GC pauses, or bottlenecked dependencies.

**A large queue does not increase processing capacity.** Once workers are saturated, a large queue mainly holds more work and increases wait time.

## 12. Measuring pool health

`ThreadPoolExecutor` provides several useful figures:

| Method | Meaning | Interpretation |
|---|---|---|
| `getPoolSize()` | Current worker count | Approximate snapshot at read time |
| `getActiveCount()` | Approximate number of workers executing tasks | Not an exact absolute metric |
| `getCorePoolSize()` | Configured core worker count | Configuration parameter |
| `getMaximumPoolSize()` | Maximum worker limit | Configuration parameter |
| `getLargestPoolSize()` | Largest worker count ever reached | Useful to see if pool ever scaled up |
| `getTaskCount()` | Approximate total tasks scheduled for execution | Estimated metric |
| `getCompletedTaskCount()` | Approximate completed tasks | Used for tracking trends |
| `getQueue().size()` | Number of tasks currently waiting | Queue depth at read time |

Metrics can be recorded periodically:

~~~java
int active = pool.getActiveCount();
int poolSize = pool.getPoolSize();
int queueSize = pool.getQueue().size();
long completed = pool.getCompletedTaskCount();

recordPoolMetrics(active, poolSize, queueSize, completed);
~~~

The values above are not atomic snapshots of the entire pool; state can change immediately after reading. Use them to track trends and alerts, not to build strict-synchronization true/false decisions.

### Metrics to monitor beyond counts

A well-operated system should track:

- Submitted task count and rejected task count.
- Queue depth and time tasks spend in the queue.
- Task execution time and latency percentiles.
- Active workers relative to maximum.
- Timeout, cancellation, and task failure counts.
- Heap memory, GC pauses, and downstream connection counts.
- Retry rate and retries per task.

If the queue is frequently near full, that is a sign to examine throughput, dependencies, pool sizing, producer limits, or overload policies. Growing the queue should only be a decision backed by evidence on deadlines and memory.

## 13. Complete example: bounded pool and explicit rejection

The following example creates a pool with two core workers, at most three workers, and a queue holding at most four tasks. When total capacity is exhausted, `AbortPolicy` rejects tasks and the caller records the outcome.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class BoundedThreadPoolDemo {

    public static void main(String[] args) {
        ThreadPoolExecutor pool = new ThreadPoolExecutor(
            2,
            3,
            30L,
            TimeUnit.SECONDS,
            new ArrayBlockingQueue<Runnable>(4),
            new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            for (int i = 1; i <= 20; i++) {
                final int taskId = i;

                try {
                    pool.execute(new Runnable() {
                        public void run() {
                            try {
                                System.out.println(
                                    "Start task " + taskId
                                );
                                Thread.sleep(200);
                                System.out.println(
                                    "Done task " + taskId
                                );
                            } catch (InterruptedException e) {
                                Thread.currentThread().interrupt();
                            }
                        }
                    });
                } catch (RejectedExecutionException e) {
                    System.out.println(
                        "Rejected task " + taskId
                    );
                }
            }
        } finally {
            pool.shutdown();

            try {
                if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                    pool.shutdownNow();

                    if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                        System.err.println("Pool chưa kết thúc");
                    }
                }
            } catch (InterruptedException e) {
                pool.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
~~~

Because workers can finish while the submission loop runs, the rejected task count and log order are not fixed. What the configuration guarantees is that the pool does not accept unbounded backlog: worker count is capped at three, the queue holds at most four waiting elements, and when no more can be accepted, `AbortPolicy` throws `RejectedExecutionException`.

In real applications, instead of only printing logs, return an overload signal to the caller or save the task into a retry mechanism with appropriate limits, deadlines, and idempotency.

## 14. Avoiding usages that defeat limits

| Practice | Problem | Remedy |
|---|---|---|
| Using fixed pool with default unbounded queue | Workers are bounded, yet backlog has no useful limit | Use `ThreadPoolExecutor` with a bounded queue |
| Setting a very large `maximumPoolSize` | Can create too many workers when the queue fills | Cap according to CPU, I/O, and dependencies |
| Growing queue to stop rejections | Increases wait time and memory without raising throughput | Define deadlines and capacity from measurements |
| Using `DiscardPolicy` for critical tasks | Work is lost without the caller necessarily knowing | Use `AbortPolicy` or durable persistence |
| Retrying immediately on rejection | Creates load loops and saturates the pool further | Backoff, bound retries, return error upstream |
| Running CallerRuns on an event loop | Stalls the coordinator thread | Choose a policy suited to the caller's role |
| Measuring queue size once and concluding | Metric can change immediately after reading | Track trends and queue wait time |
| Holding large payloads inside Runnable | Even a small queue can hold many bytes | Shrink payloads, pass IDs, or store data off-heap |
| Creating multiple unbounded pools | Total workers and queues exceed process budget | Manage application-wide concurrency budgets |

### Do not mutate the internal queue to force task ordering

`ThreadPoolExecutor.getQueue()` allows observing the queue and certain administrative operations described in the API documentation, yet arbitrarily adding, deleting, or reordering queue elements can break assumptions about task state and Future lifecycle. Submit tasks via `execute`/`submit`, adjust configuration through supported APIs, and use a rejection handler for admission policy.

## 15. Scenarios requiring policy decisions

### Droppable tasks

For example, UI state updates where newer state supersedes older state. Dropping some intermediate updates can be acceptable if the system ensures the latest state will be sent. Drop policies must align with data semantics, not be applied blindly to every task.

### Tasks that must not be lost

For example, recording payments or issuing business commands. When the pool is full, reject explicitly so the calling layer knows it was not accepted, or persist the task into a durable system before acknowledging. Retries require idempotency to avoid duplicate processing.

### Expired tasks

For example, refreshing cache or querying for a request that has already timed out. If a task expires before a worker runs it, continuing to process can waste resources. Carry a deadline or expiration timestamp inside the task and check it before creating side effects.

### Tasks depending on external services

If a database can only sustain 20 concurrent queries, do not raise workers to 100 merely because the server has many CPUs. Limit concurrency per dependency, with timeouts, circuit breaking, or appropriate throttling at the integration layer.

## 16. Self-check exercises

### Exercise 1 — Calculating capacity

A pool has `corePoolSize = 2`, `maximumPoolSize = 5`, queue capacity equal to 10. When all workers are busy and the queue is full, how many additional running or waiting tasks can the pool hold before rejecting?

**Answer:** at most five running tasks and ten waiting tasks, totaling fifteen tasks in the saturated state under this configuration. Workers must actually be busy for that state to hold.

### Exercise 2 — Why doesn't maximumPoolSize increase immediately?

A pool has core equal to 4, max equal to 8, and uses an unbounded queue. When submitting 100 more tasks, why might the pool still use only four workers?

**Answer:** after reaching core, the executor prioritizes inserting tasks into the queue. The unbounded queue still accepts them, so the condition for creating workers beyond core never arises. Therefore max equal to 8 does not automatically grow the pool to eight workers.

### Exercise 3 — Choosing a queue

A service needs an explicit cap of 200 waiting tasks. Which queue can directly express this requirement?

**Answer:** `new ArrayBlockingQueue<Runnable>(200)` or `new LinkedBlockingQueue<Runnable>(200)`. Do not use the no-argument constructor of `LinkedBlockingQueue` if finite capacity is needed.

### Exercise 4 — When is SynchronousQueue useful?

A pool uses `SynchronousQueue` and has no idle workers. What happens when a new task is submitted?

**Answer:** the queue does not store tasks to wait. The executor can create a new worker if below maximum; if maximum has been reached or a worker cannot be created, the task is rejected according to the handler.

### Exercise 5 — Choosing a rejection policy

A request-handling API must not silently drop tasks. Which policy is an easily observable starting point?

**Answer:** `AbortPolicy`, because it throws `RejectedExecutionException` so the calling layer can respond with overload. The system can add durable storage or bounded retry depending on business logic.

### Exercise 6 — What problems can CallerRunsPolicy cause?

An event-loop thread calls `execute()` and when the pool is full must run a heavy task itself. What is the consequence?

**Answer:** the event loop is blocked by the heavy work, delaying or halting processing of other events. Only use `CallerRunsPolicy` if the submitting thread can safely execute the task and tolerate that latency.

### Exercise 7 — Does a large queue increase throughput?

The pool's workers are all occupied and the downstream dependency is saturated. Does increasing the queue from 100 to 10,000 make the system process faster?

**Answer:** it does not increase the processing capacity of workers or dependencies. It primarily holds more backlog, increasing memory and wait time. Increase the queue only if there is evidence that short bursts must be absorbed and deadlines are still met.

### Exercise 8 — What does Semaphore limit?

A wrapper uses `Semaphore(50)` acquiring before submit and releasing when the task finishes. What does the number 50 limit?

**Answer:** the number of outstanding tasks submitted through the wrapper, including running tasks and waiting tasks, provided all submission paths go through the wrapper and each permit is returned exactly once. It does not automatically limit tasks submitted directly to another executor.

## 17. Key points when applying in modern Java

**To limit thread pool resources, both workers and the queue must be controlled.** `corePoolSize` determines the core worker threshold, `maximumPoolSize` sets the worker ceiling, the queue determines how much backlog is retained, and `RejectedExecutionHandler` defines the response when the pool saturates. `ArrayBlockingQueue` and `LinkedBlockingQueue(capacity)` give explicit waiting limits; `SynchronousQueue` hands work off directly without storing backlog.

Backpressure must be designed end-to-end from producer to downstream dependencies. You can fail fast, use `CallerRunsPolicy` when caller threads are suitable, limit outstanding tasks with a semaphore, or offload critical work to durable storage. Monitor queue depth, wait time, rejected task count, active workers, latency, and memory; choose pool/queue sizes from measured load and deadlines. A large queue creates no extra processing capacity, whereas a clearly bounded pool helps the system respond in a controlled manner when demand exceeds capacity.
